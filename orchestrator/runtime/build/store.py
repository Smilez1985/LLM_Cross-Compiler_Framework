#!/usr/bin/env python3
"""
The store of self-built (and imported) llama.cpp builds (design 3.7, 3.9).

    <state dir>/runtime/llama.cpp/
      src/<commit>/                  the verified source (source.py)
      builds/<build_id[:16]>/
        bin/                         the programs (and shared libraries of multi-variant builds)
        build.json                   inputs: the plan, the profile's perf_key, purpose, commit
        manifest.json                outputs: sha256 per file, duration, build host, time, verification results
        logs/                        configure and build logs (never exported: they hold local paths)
      builds/.staging-<id16>-<rand>/ a build in progress
      logs/failed-<id16>-<time>/     the logs of a build that failed
      ccache/                        compiler cache of native builds that use ccache
      active.json                    shared with llama_server.py: build_id and fallback_build_id (the CPU build)

A build ID that is already stored is reused and never stamped again. Only a build whose verification passed on this
machine can be activated. The framework deletes no build by itself (round 5 f): the person picks old builds from a list
(removable(), `llm-cli ditto runtime prune`), which never offers the active build, the CPU fallback, a build another
caller references, or the build a running server was started from.

Imported builds (built on another machine of the user) come as a tar.gz of build.json, manifest.json and bin/. They
carry no signature, so the import extracts them safely, checks every file against the manifest, the build ID against
the hash of the plan, the plan against the download and subprocess rules and the commit against the pin, asks the
user to confirm before any of their programs runs, and then verifies them like a local build, with the version
expected from this framework's pin (not from the archive) and every program in bin/ checked.
"""

import json
import os
import re
import secrets
import shutil
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Set, Tuple, Union

from orchestrator import __version__
from orchestrator.runtime.build.executor import BuildError, BuildExecutor, BuildResult
from orchestrator.runtime.build.recipe import BuildPlan, PlanError, build_id_of, check_download_options
from orchestrator.utils.atomic import remove_tree
from orchestrator.runtime.build.toolchain import DetectedToolchain
from orchestrator.runtime.build.verify import SmokeModelFile, Verifier, VerifyReport, binary_path, sha256_file
from orchestrator.runtime.catalog import LlamaCppSource
from orchestrator.utils.download import FileLock
from orchestrator.utils.helpers import safe_extract_archive
from orchestrator.utils.said import Said, joined, pack, said_of, say, unpack

STORE_FORMAT = 1
MAX_STAMP_BYTES = 1024 * 1024
MAX_IMPORT_BYTES = 4 * 1024 ** 3   # packed and unpacked
MAX_IMPORT_MEMBERS = 1024
LAST_INSTALL_MAX = 10        # problems of the last install kept in active.json
LAST_INSTALL_LENGTH = 500

_RE_ID = re.compile(r"^[0-9a-f]{64}$", re.ASCII)
_RE_ID16 = re.compile(r"^[0-9a-f]{16}$", re.ASCII)
_RE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$", re.ASCII)


class StoreError(RuntimeError):
    """A build cannot be stored, found, imported or activated; the message says why."""


class BuildFailed(StoreError):
    """The build ran but failed its verification (report) or did not complete (log)."""

    def __init__(self, message: str, report: Optional[VerifyReport] = None, log: Optional[Path] = None):
        super().__init__(message)
        self.report = report
        self.log = log


class _StoreLock(FileLock):
    error = StoreError
    busy = "Another llama.cpp build or runtime change is running ({path}); try again when it has finished."


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_stamp(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_STAMP_BYTES + 1)
    except OSError:
        return None
    if len(raw) > MAX_STAMP_BYTES:
        return None
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) and data.get("format") == STORE_FORMAT else None


def _write_json(path: Path, data: Mapping[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@dataclass(frozen=True)
class StoredBuild:
    path: Path
    build: Mapping[str, Any]
    manifest: Mapping[str, Any]

    @property
    def build_id(self) -> str:
        return str(self.build["build_id"])

    @property
    def bin_dir(self) -> Path:
        return self.path / "bin"

    @property
    def plan(self) -> Mapping[str, Any]:
        return self.build.get("plan") or {}

    @property
    def commit(self) -> str:
        return str((self.plan.get("source") or {}).get("commit", ""))

    @property
    def backend(self) -> str:
        return str(self.plan.get("backend", ""))

    @property
    def purpose(self) -> str:
        return str(self.plan.get("purpose", ""))

    @property
    def origin(self) -> str:
        return str(self.manifest.get("origin", "self-built"))

    @property
    def built_at(self) -> str:
        return str(self.manifest.get("built_at", ""))

    @property
    def verified_in(self) -> str:
        """Where the programs ran for the verification: "native" (on this machine itself; every build before Ditto's
        container mode) or "container" (in Ditto's runtime container: the build of a Docker-mode image)."""
        return "container" if self.manifest.get("verified_in") == "container" else "native"

    @property
    def verified(self) -> bool:
        """The verification passed and ran the programs on this machine itself (not only in Ditto's container): only
        then may the framework start them here."""
        return self.verified_anywhere and self.verified_in == "native"

    @property
    def verified_anywhere(self) -> bool:
        """The verification passed and ran the programs, on this machine or in Ditto's runtime container."""
        report = self.manifest.get("verification") or {}
        return bool(report.get("ok")) and bool(report.get("ran_binaries"))

    def binary(self, name: str) -> Path:
        return binary_path(self.bin_dir, name)


class BuildStore:
    """The stored builds of one project of the self-build path (projects.py; None: llama.cpp, the folder above):
    another project's builds live the same way in <state dir>/runtime/<its folder>/."""

    def __init__(self, state_dir: Union[str, Path], project: Optional[str] = None):
        from orchestrator.runtime.build.projects import project as _project
        self.project = _project(project).name
        self.root = Path(state_dir) / "runtime" / _project(project).folder
        self.builds_dir = self.root / "builds"
        self.logs_dir = self.root / "logs"
        self.active_file = self.root / "active.json"

    # --- reading ---
    def path_for(self, build_id: str) -> Path:
        if not (_RE_ID.fullmatch(build_id or "") or _RE_ID16.fullmatch(build_id or "")):
            raise StoreError(say("hostbuild.store.id_form"))
        return self.builds_dir / build_id[:16]

    def get(self, build_id: str) -> Optional[StoredBuild]:
        """The stored build with this ID (or 16-character prefix) when its stamps are complete, else None."""
        path = self.path_for(build_id)
        build = _read_stamp(path / "build.json")
        manifest = _read_stamp(path / "manifest.json")
        if build is None or manifest is None:
            return None
        bid = build.get("build_id")
        if not isinstance(bid, str) or not _RE_ID.fullmatch(bid) or bid[:16] != path.name \
                or manifest.get("build_id") != bid or not bid.startswith(build_id):
            return None
        if not isinstance(manifest.get("files"), dict):
            return None
        return StoredBuild(path=path, build=build, manifest=manifest)

    def list_builds(self) -> List[StoredBuild]:
        if not self.builds_dir.is_dir():
            return []
        found = [self.get(p.name) for p in self.builds_dir.iterdir() if _RE_ID16.fullmatch(p.name) and p.is_dir()]
        return sorted((b for b in found if b is not None), key=lambda b: b.built_at, reverse=True)

    def check_files(self, build: StoredBuild) -> List[str]:
        """What does not match the manifest: changed, missing or added files and links in bin/."""
        problems: List[str] = []
        files: Mapping[str, str] = build.manifest.get("files") or {}
        links: Mapping[str, str] = build.manifest.get("links") or {}
        present = {p.name: p for p in build.bin_dir.iterdir()} if build.bin_dir.is_dir() else {}
        for name, digest in files.items():
            path = present.get(name)
            if path is None or path.is_symlink() or not path.is_file():
                problems.append(say("hostbuild.file.missing", name=name))
            elif sha256_file(path) != digest:
                problems.append(say("hostbuild.file.changed", name=name))
        for name, target in links.items():
            path = present.get(name)
            if path is None or not path.is_symlink() or os.readlink(path) != target:
                problems.append(say("hostbuild.file.link", name=name))
        for name in sorted(set(present) - set(files) - set(links)):
            problems.append(say("hostbuild.file.foreign", name=name))
        return problems

    def find(self, plan: BuildPlan) -> Optional[StoredBuild]:
        """The stored build of this plan when it is intact (a build is reused, never built or stamped again)."""
        build = self.get(plan.build_id)
        if build is None or build.build_id != plan.build_id or self.check_files(build):
            return None
        return build

    # --- building ---
    def _lock(self, name: str = ".build.lock", timeout: float = 5) -> _StoreLock:
        return _StoreLock(self.root / name, timeout=timeout)

    def _keep_failed_logs(self, staging: Path, build_id: str) -> Optional[Path]:
        logs = staging / "logs"
        if not logs.is_dir():
            return None
        dest = self.logs_dir / f"failed-{build_id[:16]}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(logs, dest, symlinks=True)  # a link is copied as a link, never followed
        except OSError:
            return None
        return dest

    def build(self, plan: BuildPlan, *, source: Path, executor: BuildExecutor, verifier: Verifier,
              jobs: Optional[int] = None,
              toolchain: Optional[DetectedToolchain] = None, smoke_model: Optional[SmokeModelFile] = None,
              perf_key: Optional[str] = None, host: Optional[Tuple[str, str]] = None,
              verified_in: str = "native") -> StoredBuild:
        """Builds the plan (or returns the stored build of the same ID), verifies it and stores it. A build that fails
        is not stored; its logs are kept in logs/failed-<id>-<time>/. `verified_in`: "native" when `verifier` runs the
        programs on this machine, "container" when it runs them in Ditto's runtime container (Docker mode). A stored
        build that was verified only in the container is verified on this machine first when a native build is asked
        for (verify_here)."""
        if verified_in not in ("native", "container"):
            raise StoreError(say("hostbuild.store.verified_in"))
        existing = self.find(plan)
        if existing is not None and (verified_in == "container" or existing.verified_in == "native"):
            return existing
        self.builds_dir.mkdir(parents=True, exist_ok=True)
        with self._lock():
            existing = self.find(plan)
            if existing is not None:
                if verified_in == "native" and existing.verified_in == "container":
                    return self._verify_here_locked(existing, verifier, smoke_model=smoke_model, host=host or (
                        (toolchain.info.host_os, toolchain.info.host_arch) if toolchain else None))
                return existing
            staging = self.builds_dir / f".staging-{plan.build_id[:16]}-{secrets.token_hex(4)}"
            try:
                try:
                    result = executor.build(plan, source=source, work=staging, jobs=jobs, toolchain=toolchain,
                                            ccache_dir=self.root / "ccache")
                except BuildError as e:
                    kept = self._keep_failed_logs(staging, plan.build_id)
                    raise BuildFailed(said_of(e), log=kept) from None
                host_arch = host[1] if host else (toolchain.info.host_arch if toolchain else None)
                report = verifier.verify(plan, result.bin_dir, smoke_model=smoke_model, host_arch=host_arch)
                if not report.ok:
                    kept = self._keep_failed_logs(staging, plan.build_id)
                    raise BuildFailed(say("hostbuild.store.failed", why=report.summary()), report=report,
                                      log=kept)
                return self._commit(plan, result, report, staging, perf_key=perf_key, host=host or (
                    (toolchain.info.host_os, toolchain.info.host_arch) if toolchain else None),
                    verified_in=verified_in)
            finally:
                if staging.exists():
                    remove_tree(staging)

    def verify_here(self, build_id: str, verifier: Verifier, *, smoke_model: Optional[SmokeModelFile] = None,
                    host: Optional[Tuple[str, str]] = None) -> StoredBuild:
        """Verifies a stored build on this machine itself (`verifier` runs its programs here) and records that in its
        manifest, so it may be started here: the build of a Docker-mode image becomes Ditto's bare-metal build without
        being built again. Raises BuildFailed when the programs do not pass here (the manifest stays as it was)."""
        with self._lock():
            build = self.get(build_id)
            if build is None or self.check_files(build):
                raise StoreError(say("hostbuild.store.not_intact", build=build_id[:16]))
            return self._verify_here_locked(build, verifier, smoke_model=smoke_model, host=host)

    def _verify_here_locked(self, build: StoredBuild, verifier: Verifier, *, smoke_model: Optional[SmokeModelFile],
                            host: Optional[Tuple[str, str]]) -> StoredBuild:
        report = verifier.verify(build.plan, build.bin_dir, smoke_model=smoke_model,
                                 host_arch=host[1] if host else None)
        if not report.ok or not report.ran_binaries:
            raise BuildFailed(say("hostbuild.store.not_passed", build=build.build_id[:16],
                                  why=report.summary()), report=report)
        manifest = dict(build.manifest)
        manifest.update({"verification": report.as_dict(), "verified_at": _now(), "verified_in": "native"})
        _write_json(build.path / "manifest.json", manifest)
        stored = self.get(build.build_id)
        if stored is None:  # pragma: no cover - just written
            raise StoreError(say("hostbuild.store.unread", path=build.path))
        return stored

    def _commit(self, plan: BuildPlan, result: BuildResult, report: VerifyReport, staging: Path, *,
                perf_key: Optional[str], host: Optional[Tuple[str, str]],
                verified_in: str = "native") -> StoredBuild:
        for scratch in ("build", "home", "tmp", "config"):
            remove_tree(staging / scratch)  # never follows a link the build left there
        build = {"format": STORE_FORMAT, "build_id": plan.build_id, "plan": plan.as_dict(), "perf_key": perf_key,
                 "framework_version": __version__}
        manifest = {"format": STORE_FORMAT, "build_id": plan.build_id, "origin": "self-built",
                    "files": dict(result.files), "links": dict(result.links), "duration_s": result.duration_s,
                    "jobs": result.jobs, "placement": result.placement, "builder_image": result.builder_image,
                    "build_host": {"os": host[0], "arch": host[1]} if host else None, "built_at": _now(),
                    "verification": report.as_dict(), "verified_at": _now()}
        if verified_in != "native":
            manifest["verified_in"] = verified_in
        _write_json(staging / "build.json", build)
        _write_json(staging / "manifest.json", manifest)
        target = self.path_for(plan.build_id)
        if target.exists():
            remove_tree(target)  # incomplete or damaged (find() said so)
        os.replace(staging, target)
        stored = self.get(plan.build_id)
        if stored is None:  # pragma: no cover - just written
            raise StoreError(say("hostbuild.store.unread", path=target))
        return stored

    # --- active build and references ---
    def _read_active(self) -> Dict[str, Any]:
        try:
            data = json.loads(self.active_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def references(self) -> Dict[str, str]:
        """{role: build_id} of active.json (active, fallback, and docker: the build Ditto's Docker-mode image was made
        from, kept for a quick switch back)."""
        data = self._read_active()
        refs = {}
        for role, key in (("active", "build_id"), ("fallback", "fallback_build_id"), ("docker", "docker_build_id")):
            value = data.get(key)
            if isinstance(value, str) and _RE_ID.fullmatch(value):
                refs[role] = value
        return refs

    def note_install(self, problems: List[str]) -> None:
        """Records what the last install named as problems (a GPU build not built or failed, the CPU build active
        instead) in active.json beside the build it made active, with the time (UTC): the runtime's status shows it
        until the next install replaces it; an install without problems clears it (DESIGN round 145, item 3: what only
        the job record held is kept with the work where it is useful)."""
        from orchestrator.utils.atomic import write_private_exclusive as _write_private
        named = [p for p in problems if str(p).strip()][:LAST_INSTALL_MAX]
        kept = [str(p)[:LAST_INSTALL_LENGTH] for p in named]
        said = [pack(p) if isinstance(p, Said) and len(p) <= LAST_INSTALL_LENGTH else "" for p in named]
        with self._lock(".lock", timeout=60):
            data = self._read_active()
            data["last_install"] = {"at": _now(), "problems": kept, "said": said}
            _write_private(self.active_file, json.dumps(data))

    def last_install(self) -> Dict[str, Any]:
        """{"at": time, "problems": [...]} of the last install (note_install); {} when none was recorded. A problem kept
        with its key is a sentence for either language again (utils/said.py), as long as it says the same."""
        found = self._read_active().get("last_install")
        if not isinstance(found, dict):
            return {}
        problems = found.get("problems")
        texts = ([str(p)[:LAST_INSTALL_LENGTH] for p in problems[:LAST_INSTALL_MAX]]
                 if isinstance(problems, list) else [])
        packed = found.get("said")
        said = [unpack(p) for p in packed] if isinstance(packed, list) else []
        return {"at": str(found.get("at") or ""),
                "problems": [said[i] if i < len(said) and said[i] == text else text for i, text in enumerate(texts)]}

    def activate(self, build_id: str, *, role: str = "active") -> StoredBuild:
        """Makes a verified build the active one (or the CPU fallback). Unverified, changed or damaged builds are
        refused."""
        if role not in ("active", "fallback"):
            raise StoreError(say("hostbuild.store.role"))
        build = self.get(build_id)
        if build is None:
            raise StoreError(say("hostbuild.store.unknown", build=build_id[:16]))
        if not build.verified:
            raise StoreError(say("hostbuild.store.unverified", build=build.build_id[:16]))
        problems = self.check_files(build)
        if problems:
            raise StoreError(say("hostbuild.store.manifest", build=build.build_id[:16],
                                 problems=joined(problems[:3], by="semicolon")))
        from orchestrator.utils.atomic import write_private_exclusive as _write_private
        with self._lock(".lock", timeout=60):
            data = self._read_active()
            data["build_id" if role == "active" else "fallback_build_id"] = build.build_id
            _write_private(self.active_file, json.dumps(data))
        return build

    def keep_for_docker(self, build_id: Optional[str]) -> None:
        """Records the build Ditto's Docker-mode image was made from (active.json docker_build_id; None forgets it).
        Retention keeps it, so switching back to bare metal or making the image again needs no new build. It never
        becomes the active build by this: a build verified only in the container is not started on this machine."""
        if build_id is not None and self.get(build_id) is None:
            raise StoreError(say("hostbuild.store.unknown", build=build_id[:16]))
        from orchestrator.utils.atomic import write_private_exclusive as _write_private
        with self._lock(".lock", timeout=60):
            data = self._read_active()
            if build_id is None:
                data.pop("docker_build_id", None)
            else:
                stored = self.get(build_id)
                if stored is None:   # removed since the check above
                    raise StoreError(say("hostbuild.store.unknown", build=build_id[:16]))
                data["docker_build_id"] = stored.build_id
            _write_private(self.active_file, json.dumps(data))

    def forget(self, build_id: str) -> List[str]:
        """Removes the references of active.json to a build (its ID or the 16-character folder name) whose folder the
        person removed; returns the roles it had."""
        keys = {"active": "build_id", "fallback": "fallback_build_id", "docker": "docker_build_id"}
        from orchestrator.utils.atomic import write_private_exclusive as _write_private
        with self._lock(".lock", timeout=60):
            data = self._read_active()
            gone = [role for role, key in keys.items()
                    if isinstance(data.get(key), str) and data[key][:16] == build_id[:16]]
            for role in gone:
                data.pop(keys[role], None)
            if gone:
                _write_private(self.active_file, json.dumps(data))
        return gone

    def running_build_ids(self) -> Set[str]:
        """IDs of stored builds the managed server runs from (pid, start time and executable checked)."""
        from orchestrator.runtime.llama_server import LocalLLMRuntime, _read_json, owned_process
        proc = owned_process(_read_json(self.root / "server.json"))
        if proc is None:
            return set()
        return {b.build_id for b in self.list_builds() if LocalLLMRuntime._uses(proc, b.path)}

    def removable(self, keep: Iterable[str] = (), *, purpose: Optional[str] = None) -> List[StoredBuild]:
        """The builds the person may delete, newest first: every stored build but the active build, the CPU fallback,
        the builds in `keep` and the build a running server uses. With `purpose`, only builds of that purpose:
        Ditto's list ("host-runtime") never offers the cross builds of the device runtime, which share this store.
        Reads only: the framework deletes no build by itself (round 5 f); the person picks from this list."""
        protected = set(self.references().values()) | set(keep) | self.running_build_ids()
        return [b for b in self.list_builds()
                if b.build_id not in protected and (purpose is None or b.purpose == purpose)]

    def remove(self, build_ids: Iterable[str], *, purpose: Optional[str] = None,
               move: Optional[Callable[[StoredBuild], Any]] = None) -> Tuple[List[str], List[Tuple[str, str]]]:
        """Deletes exactly the builds `build_ids` the person chose from removable() and confirmed (callers hold the
        person's accepted deletion plan), or hands each to `move` (the trash) instead. Each is checked again under the
        store's lock: one that became the active build, the fallback or the running one meanwhile, or is gone, is
        kept. Returns the IDs done and those kept with the reason."""
        done: List[str] = []
        kept: List[Tuple[str, str]] = []
        with self._lock(".lock", timeout=60):
            allowed = {b.build_id: b for b in self.removable(purpose=purpose)}
            for build_id in build_ids:
                build = allowed.get(build_id)
                if build is None:
                    kept.append((build_id, "it is in use now or no longer there, so it was kept"))
                    continue
                try:
                    move(build) if move is not None else remove_tree(build.path)
                except Exception as e:  # noqa: BLE001 - a refused move (TrashError) or an OSError: kept and reported
                    kept.append((build_id, type(e).__name__ if isinstance(e, OSError) else str(e)))
                    continue
                done.append(build_id)
        return done, kept

    def sweep_leftovers(self) -> None:
        """Removes the staging folders of interrupted builds (the framework's own half-written folders, never a
        build), only while no build runs."""
        try:
            with self._lock(timeout=0):  # no build is running: its staging folders are leftovers
                for leftover in self.builds_dir.glob(".staging-*"):
                    remove_tree(leftover)
        except StoreError:
            pass

    # --- moving builds between machines ---
    def export_build(self, build_id: str, out: Path) -> Path:
        """Writes a tar.gz of build.json, manifest.json and bin/ (no logs: they hold local paths)."""
        build = self.get(build_id)
        if build is None:
            raise StoreError(say("hostbuild.store.unknown", build=build_id[:16]))
        problems = self.check_files(build)
        if problems:
            raise StoreError(say("hostbuild.store.manifest", build=build.build_id[:16],
                                 problems=joined(problems[:3], by="semicolon")))
        out = Path(out).absolute()
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(f".{out.name}.{secrets.token_hex(4)}.tmp")
        try:
            with tarfile.open(tmp, "w:gz") as tar:
                for name in ("build.json", "manifest.json"):
                    tar.add(build.path / name, arcname=name, recursive=False)
                tar.add(build.bin_dir, arcname="bin", recursive=False)
                for item in sorted(build.bin_dir.iterdir()):
                    tar.add(item, arcname=f"bin/{item.name}", recursive=False)
            os.replace(tmp, out)
        finally:
            tmp.unlink(missing_ok=True)
        return out

    def import_build(self, archive: Path, *, pin: LlamaCppSource, verifier: Verifier,
                     confirm: Callable[[Mapping[str, Any]], bool], host: Tuple[str, str],
                     smoke_model: Optional[SmokeModelFile] = None) -> StoredBuild:
        """Imports a build made on another machine (design 3.9). confirm() gets what the user is asked about (origin,
        commit, build host, files) and must return True before any program of the build runs."""
        archive = Path(archive)
        try:
            size = archive.stat().st_size
        except OSError as e:
            raise StoreError(say("hostbuild.import.unread", name=archive.name, why=e.strerror or e)) from None
        if size == 0 or size > MAX_IMPORT_BYTES or not archive.name.endswith((".tar.gz", ".tgz")):
            raise StoreError(say("hostbuild.import.no_archive", name=archive.name))
        _check_unpacked_size(archive)
        self.builds_dir.mkdir(parents=True, exist_ok=True)
        with self._lock():
            staging = self.builds_dir / f".staging-import-{secrets.token_hex(4)}"
            try:
                staging.mkdir()
                try:
                    safe_extract_archive(archive, staging)
                except Exception as e:
                    raise StoreError(say("hostbuild.import.damaged", name=archive.name, why=said_of(e))) from None
                build, manifest = self._check_import(staging, pin, host)
                existing = self.get(build["build_id"])
                if existing is not None and not self.check_files(existing):
                    return existing
                info = {"origin": "imported", "build_id": build["build_id"], "commit": pin.commit, "tag": pin.tag,
                        "built_on": manifest.get("build_host"), "built_at": manifest.get("built_at"),
                        "built_by_origin": manifest.get("origin"), "files": sorted(manifest["files"]),
                        "plan": build["plan"]}  # checked above (its hash is the build ID); for the caller's checks
                if not confirm(info):
                    raise StoreError(say("hostbuild.import.declined"))
                report = verifier.verify(_import_checks(build["plan"], pin), staging / "bin", run_binaries=True,
                                         smoke_model=smoke_model, host_arch=host[1])
                if not report.ok:
                    raise StoreError(say("hostbuild.import.failed", why=report.summary()))
                manifest = dict(manifest)
                manifest.update({"origin": "imported", "verification": report.as_dict(), "verified_at": _now(),
                                 "imported": {"at": _now(), "built_on": manifest.get("build_host"),
                                              "built_by_origin": manifest.get("origin"), "confirmed": True}})
                _write_json(staging / "manifest.json", manifest)
                target = self.path_for(build["build_id"])
                if target.exists():
                    remove_tree(target)
                os.replace(staging, target)
                stored = self.get(build["build_id"])
                if stored is None:  # pragma: no cover - just written
                    raise StoreError(say("hostbuild.store.unread", path=target))
                return stored
            finally:
                if staging.exists():
                    remove_tree(staging)

    @staticmethod
    def _check_import(staging: Path, pin: LlamaCppSource,
                      host: Tuple[str, str]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        build = _read_stamp(staging / "build.json")
        manifest = _read_stamp(staging / "manifest.json")
        if build is None or manifest is None:
            raise StoreError(say("hostbuild.import.no_manifest"))
        bid = build.get("build_id")
        if not isinstance(bid, str) or not _RE_ID.fullmatch(bid) or manifest.get("build_id") != bid:
            raise StoreError(say("hostbuild.import.id"))
        plan = build.get("plan")
        if not isinstance(plan, dict):
            raise StoreError(say("hostbuild.import.no_plan"))
        try:
            parsed = BuildPlan.from_dict(plan)
        except PlanError as e:
            raise StoreError(say("hostbuild.import.bad_plan", why=said_of(e))) from None
        source = plan.get("source") or {}
        if source.get("commit") != pin.commit:
            raise StoreError(say("hostbuild.import.commit", commit=str(source.get('commit'))[:12],
                                 pinned=pin.commit[:12]))
        target = plan.get("target") or {}
        if (target.get("os"), target.get("arch")) != tuple(host):
            raise StoreError(say("hostbuild.import.machine", os=target.get('os'), arch=target.get('arch'),
                                 host_os=host[0], host_arch=host[1]))
        # The archive is unsigned, so what it says about itself is checked, not believed: the build ID must be the
        # hash of its plan (find() hands a stored build out by that ID), and the plan must be one this framework
        # makes (no download option, no subprocess support).
        if build_id_of(parsed.id_inputs()) != bid:
            raise StoreError(say("hostbuild.import.id_hash"))
        try:
            for index in range(len(parsed.steps)):
                check_download_options(parsed.options(index))
        except PlanError as e:
            raise StoreError(say("hostbuild.import.foreign_plan", why=said_of(e))) from None
        files = manifest.get("files")
        links = manifest.get("links") or {}
        if not isinstance(files, dict) or not files or not isinstance(links, dict):
            raise StoreError(say("hostbuild.import.no_files"))
        allowed = {"build.json", "manifest.json", "bin"}
        top = {p.name for p in staging.iterdir()}
        if top - allowed:
            raise StoreError(say("hostbuild.import.more", names=', '.join(sorted(top - allowed))))
        bin_dir = staging / "bin"
        present = {p.name: p for p in bin_dir.iterdir()} if bin_dir.is_dir() else {}
        for name in list(files) + list(links):
            if not isinstance(name, str) or not _RE_FILE.fullmatch(name):
                raise StoreError(say("hostbuild.import.unsafe_name", name=repr(str(name)[:40])))
        if set(present) != set(files) | set(links):
            raise StoreError(say("hostbuild.import.bin"))
        for name, digest in files.items():
            path = present[name]
            if path.is_symlink() or not path.is_file() or not isinstance(digest, str) or sha256_file(path) != digest:
                raise StoreError(say("hostbuild.import.hash", name=name))
        for name, target_name in links.items():
            path = present[name]
            if not path.is_symlink() or os.readlink(path) != target_name or target_name not in files:
                raise StoreError(say("hostbuild.import.link", name=name))
        for name in plan.get("verify", {}).get("binaries") or []:
            if name not in files:
                raise StoreError(say("hostbuild.import.lacks", name=name))
        return build, manifest


def _check_unpacked_size(archive: Path) -> None:
    """A build archive is unsigned data: what it unpacks to is limited before anything is extracted (a small archive
    of zeros could otherwise fill the disk)."""
    total = 0
    try:
        with tarfile.open(archive, "r:gz") as tar:
            for count, member in enumerate(tar, start=1):
                total += max(0, member.size)
                if count > MAX_IMPORT_MEMBERS or total > MAX_IMPORT_BYTES:
                    raise StoreError(say("hostbuild.import.too_big", name=archive.name, files=MAX_IMPORT_MEMBERS,
                                         mib=MAX_IMPORT_BYTES // 1024 ** 2))
    except (tarfile.TarError, OSError, EOFError) as e:
        raise StoreError(say("hostbuild.import.damaged", name=archive.name, why=said_of(e))) from None


def _import_checks(plan: Mapping[str, Any], pin: LlamaCppSource) -> Dict[str, Any]:
    """The plan an imported build is verified with: the version it must report comes from this framework's pin, not
    from the archive (the verifier also checks every program the folder holds, not only the ones the archive lists)."""
    checked = dict(plan)
    checked["verify"] = {**(plan.get("verify") or {}),
                         "version": {"build_number": pin.build_number, "commit": pin.short_commit}}
    return checked


def smoke_model_file(catalog_model: Any, models_dir: Path) -> Optional[SmokeModelFile]:
    """The downloaded smoke-test model of the catalog when it is there and matches its size (sha256 is checked by
    the verification); None when none is pinned or it is not downloaded."""
    if catalog_model is None:
        return None
    path = Path(models_dir) / catalog_model.file
    try:
        if path.stat().st_size != catalog_model.size:
            return None
    except OSError:
        return None
    return SmokeModelFile(path=path, sha256=catalog_model.sha256)


def describe(build: StoredBuild) -> str:
    """One line for status output: origin, ID, backend, commit, verification."""
    state = "verified" if build.verified else "not verified on this machine"
    return (f"{build.origin} build {build.build_id[:16]} ({build.backend}, {build.purpose}, commit "
            f"{build.commit[:8]}), {state}")


__all__ = ["BuildFailed", "BuildStore", "StoreError", "StoredBuild", "describe", "smoke_model_file"]
