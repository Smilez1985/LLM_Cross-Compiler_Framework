#!/usr/bin/env python3
"""
A fork of llama.cpp built on llmcf's version of it (DESIGN, Ditto, the row "Ditto's archive keeps the origin of every
source", part 5; decision round 138, step 3e).

A variant of Ditto's archive that comes from a fork carries how the fork differs from its upstream
(Core/upstream_forks.py). When the person wants that variant on llmcf's version, `port` brings the fork's changes there:

- it reads the fork again (GitHubReader.differences) and, for each file the fork changed, the upstream's text at the
  commit the fork was made on and at llmcf's pinned commit;
- git merges the two sides (`git merge-file`, the three-way merge of `git merge`): what the fork changed and the
  upstream did not is taken over as it is;
- where both changed the same lines, Ditto writes the lines (`DittoManager.solve_port_conflict`), from both sides, the
  text they come from and the lines around them. Without Ditto the port says which files need it;
- the result is one patch against the pinned commit, checked to give exactly the merged files.

It is only a proposal: `ModuleEdit.add_port` puts it into the module's edit step as a patch of llama.cpp
(Core/source_patches.py), marked with the lines Ditto wrote, and only the person's save writes it. The module's record
keeps which variant the patch brings (Core/module_test.py), so that a passed build can speak for it.

A fork that cannot be brought over whole is refused with the reason, never brought over in part; what no build of
llama.cpp uses (documentation, workflows, files that are no text) is left out and named.
"""

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.Core.source_patches import patch_name
from orchestrator.schemas.archive import CompetingClaim, ForkDifferences
from orchestrator.utils import unified_diff
from orchestrator.utils.said import said_of, say

MAX_FILES = 100                # files a port reads; each takes two calls to GitHub
MAX_CONFLICTS = 20             # places Ditto is asked about in one port
AROUND = 30                    # lines before and after a conflict that Ditto sees
PLACE_CHARS = 8000             # one side of a conflict; a longer one is no question for a model
_MARK = 23                     # the length of git's conflict marks, longer than any line of a source file uses
_UNUSED = (".github/", ".devops/", "docs/", "media/")       # folders no build of llama.cpp reads
_GIT_SECONDS = 60


class PortError(ValueError):
    """The fork's changes cannot be brought to llmcf's version; the message says why."""


@dataclass(frozen=True)
class ForkVariant:
    """A variant of the archive that comes from a fork of llama.cpp."""
    key: str
    claim: CompetingClaim
    differences: ForkDifferences

    @property
    def label(self) -> str:
        d = self.differences
        return f"{self.key} = {self.claim.value} ({d.repository}, {d.branch})"


@dataclass(frozen=True)
class Conflict:
    """A place both the upstream and the fork changed: its lines at llmcf's version, at the commit the fork was made on
    and in the fork, with the lines around it as far as they are merged."""
    path: str
    ours: str
    base: str
    theirs: str
    before: str
    after: str


@dataclass(frozen=True)
class Port:
    """A fork's changes as a patch against llmcf's version."""
    name: str                                  # the patch's file name
    patch: str
    version: str
    variant: Dict[str, str]                    # key, value_type and value of the archive's variant
    fork: str
    files: Tuple[str, ...]
    left_out: Tuple[str, ...]                  # files of the fork no build of llama.cpp uses
    solved: Tuple[Tuple[str, str], ...]        # (file, Ditto's sentence) of each place Ditto wrote


def _pin() -> Any:
    from orchestrator.runtime.catalog import load_catalog
    return load_catalog().llama_cpp.source


def _upstream(pin: Any) -> str:
    from orchestrator.Core.archive_origins import github_repository
    return github_repository(pin.repo[:-4] if pin.repo.endswith(".git") else pin.repo)


def variants(archive: Any) -> List[ForkVariant]:
    """The archive's variants that come from a fork of llama.cpp, the only source a module carries patches of."""
    upstream = _upstream(_pin())
    return [ForkVariant(e.key, c, c.differences) for e in archive.entries() for c in e.competing
            if c.differences is not None and c.differences.upstream.lower() == upstream]


def choose(archive: Any, key: str, value: str = "") -> ForkVariant:
    """The variant of `key` that comes from a fork, by its value when there are several; PortError without one."""
    from orchestrator.schemas.archive import normalize_value
    found = [v for v in variants(archive) if v.key == key and (
        not value or v.claim.value in (value, normalize_value(v.claim.value_type, value)))]
    if len(found) == 1:
        return found[0]
    if not found:
        raise PortError(say("module.port.no_variant", entry=key))
    raise PortError(say("module.port.which", entry=key, values=", ".join(v.claim.value for v in found)))


# --- the merge ------------------------------------------------------------------------------------------------------

def _git() -> str:
    found = shutil.which("git")
    if not found:
        raise PortError(say("module.port.no_git"))
    return found


def merge(path: str, ours: str, base: str, theirs: str) -> List[Any]:
    """The three texts merged by git: parts of the result in order, each a text or a Conflict."""
    with tempfile.TemporaryDirectory(prefix="llmcf-port-") as folder:
        names = []
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            (Path(folder) / name).write_bytes(text.encode("utf-8"))
            names.append(name)
        try:
            done = subprocess.run([_git(), "merge-file", "-p", "-q", "--diff3", f"--marker-size={_MARK}", *names],
                                  cwd=folder, capture_output=True, timeout=_GIT_SECONDS, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise PortError(say("module.port.merge", path=path)) from None
    if done.returncode < 0 or done.returncode > 127:      # up to 127: the number of conflicts
        raise PortError(say("module.port.merge", path=path))
    return _parts(path, done.stdout.decode("utf-8"), done.returncode)


def _parts(path: str, text: str, conflicts: int) -> List[Any]:
    marks = {c * _MARK: i for i, c in enumerate("<|=>")}
    sides: List[List[str]] = [[], [], []]
    parts: List[Any] = [""]
    side = -1                                             # 0 ours, 1 base, 2 theirs, -1 outside a conflict
    for line in text.splitlines(keepends=True):
        mark = marks.get(line[:_MARK]) if conflicts and line[_MARK:_MARK + 1] in ("", " ", "\n", "\r") else None
        if mark == side + 1:
            side += 1
            if side == 3:
                parts += [Conflict(path, *("".join(s) for s in sides), "", ""), ""]
                sides, side = [[], [], []], -1
        elif side < 0:
            parts[-1] += line
        else:
            sides[side].append(line)
    if side >= 0 or (len(parts) - 1) // 2 != conflicts:
        raise PortError(say("module.port.merge", path=path))
    return parts


def _around(parts: List[Any], at: int) -> Conflict:
    """The conflict `at` with the lines around it: a later conflict shows llmcf's version there."""
    def shown(some: List[Any]) -> List[str]:
        return "".join(p.ours if isinstance(p, Conflict) else p for p in some).splitlines(keepends=True)
    c = parts[at]
    return Conflict(c.path, c.ours, c.base, c.theirs, "".join(shown(parts[:at])[-AROUND:]),
                    "".join(shown(parts[at + 1:])[:AROUND]))


# --- the fork's files -----------------------------------------------------------------------------------------------

def _unused(path: str) -> bool:
    return path.startswith(_UNUSED) or path.lower().endswith((".md", ".rst"))


def _changed(path: str, before: str, patch: str) -> str:
    """The fork's text of a file: the text it was made on with the fork's hunks."""
    try:
        (_old, _new, hunks), = unified_diff.parse(f"--- a/{path}\n+++ b/{path}\n{patch}\n")
        return unified_diff.apply_hunks(path, before, hunks)
    except ValueError:
        raise PortError(say("module.port.unreadable", path=path)) from None


@dataclass
class _File:
    """One file of the result: its text at llmcf's version (None: not there) and the merged parts (None: deleted)."""
    old: Optional[str]
    parts: Optional[List[Any]]


def _read(reader: Any, fork: Any, pin: Any) -> Tuple[Dict[str, _File], List[str]]:
    """({path: the merged file}, the files left out). PortError for a file that cannot be brought over."""
    files: Dict[str, _File] = {}
    left_out: List[str] = []
    wanted = []
    for f in fork.files:
        if _unused(f.name) or (not f.patch and not f.additions and not f.deletions and f.status != "renamed"):
            left_out.append(f.name)                       # a file that is no text, or only another mode
        elif not f.patch and f.status != "renamed":
            raise PortError(say("module.port.too_large", path=f.name))
        else:
            wanted.append(f)
    if fork.files_cut or len(wanted) > MAX_FILES:
        raise PortError(say("module.port.many", count=MAX_FILES))
    for f in wanted:
        came_from = f.old if f.status == "renamed" and f.old else f.name
        if f.status in ("added", "copied"):
            ours, base = reader.file_at(fork.upstream, f.name, pin.commit), ""
            if f.status == "copied":
                base = reader.file_at(fork.upstream, f.old, fork.base) or ""
            theirs = _changed(f.name, base, f.patch) if f.patch else base
            files[f.name] = _File(ours, [theirs] if ours is None else merge(f.name, ours, "", theirs))
            continue
        base = reader.file_at(fork.upstream, came_from, fork.base)
        ours = reader.file_at(fork.upstream, came_from, pin.commit)
        if base is None:
            raise PortError(say("module.port.unreadable", path=came_from))
        if f.status == "removed":
            if ours is not None and ours != base:
                raise PortError(say("module.port.removed", path=f.name, version=pin.tag))
            if ours is not None:
                files[f.name] = _File(ours, None)
            continue
        if ours is None:
            raise PortError(say("module.port.gone", path=came_from, version=pin.tag))
        merged = merge(f.name, ours, base, _changed(came_from, base, f.patch) if f.patch else base)
        if came_from == f.name:
            files[f.name] = _File(ours, merged)
            continue
        if reader.file_at(fork.upstream, f.name, pin.commit) is not None:
            raise PortError(say("module.port.taken", path=f.name, version=pin.tag))
        files[came_from], files[f.name] = _File(ours, None), _File(None, merged)
    return files, left_out


def _solve(ditto: Any, files: Dict[str, _File], fork: Any, version: str) -> List[Tuple[str, str]]:
    """Ditto writes the lines of every conflict; PortError when nobody can. Returns (file, Ditto's sentence)."""
    places = [(path, i) for path, f in files.items() for i, part in enumerate(f.parts or [])
              if isinstance(part, Conflict)]
    if not places:
        return []
    named = ", ".join(dict.fromkeys(path for path, _i in places))
    if len(places) > MAX_CONFLICTS:
        raise PortError(say("module.port.conflicts_many", count=len(places), files=named, max=MAX_CONFLICTS))
    if ditto is None or not hasattr(ditto, "solve_port_conflict"):
        raise PortError(say("module.port.no_ditto", count=len(places), files=named))
    from orchestrator.Core.ditto_manager import DittoError
    solved = []
    context = (f"The fork {fork.repository} of {fork.upstream}, made on {fork.tag or fork.base[:12]}, is brought to "
               f"{version}.")
    for path, i in places:
        parts = files[path].parts or []
        place = _around(parts, i)
        if max(len(place.ours), len(place.base), len(place.theirs)) > PLACE_CHARS:
            raise PortError(say("module.port.conflict_large", path=path))
        try:
            answer = ditto.solve_port_conflict(place, context)
        except DittoError as e:
            raise PortError(say("module.port.no_answer", path=path, why=said_of(e))) from None
        parts[i] = answer.lines + ("\n" if answer.lines and not answer.lines.endswith("\n") else "")
        solved.append((path, " ".join(answer.reason.split())))
    return solved


def _line(text: object) -> str:
    return " ".join(str(text or "").split())


def _patch(files: Dict[str, _File], head: List[str]) -> Tuple[str, List[str]]:
    """(the patch with its head, the files it changes). A file that is already as the fork has it changes nothing."""
    diffs, changed = [], []
    for path, f in sorted(files.items()):
        new = None if f.parts is None else "".join(f.parts)
        old = f.old
        if new == old or not (new or old):                # an empty new file has no lines a diff could hold
            continue
        kind = "new file mode 100644\n" if old is None else "deleted file mode 100644\n" if new is None else ""
        diff = unified_diff.make(old or "", new or "", unified_diff.DEV_NULL if old is None else f"a/{path}",
                                 unified_diff.DEV_NULL if new is None else f"b/{path}")
        (_old, _new, hunks), = unified_diff.parse(diff)
        if unified_diff.apply_hunks(path, old or "", hunks) != (new or ""):
            raise PortError(say("module.port.merge", path=path))
        diffs.append(f"diff --git a/{path} b/{path}\n{kind}{diff}")
        changed.append(path)
    return "\n".join([*head, ""]) + "\n" + "".join(diffs), changed


def port(framework: Any, variant: ForkVariant) -> Port:
    """The fork's changes as a patch against llmcf's llama.cpp (module text). PortError with the reason, UpstreamError
    when GitHub does not answer; nothing is written."""
    from orchestrator.Core.archive_origins import GitHubFork
    from orchestrator.Core.github_upstream import reader_for
    from orchestrator.Core.upstream_pages import read_fork
    d, pin = variant.differences, _pin()
    _git()                                                # said before anything is read
    reader = reader_for(framework)
    fork = read_fork(reader, GitHubFork(d.repository.lower(), d.branch))
    if fork.upstream.lower() != _upstream(pin):
        raise PortError(say("module.port.other", fork=fork.repository, upstream=fork.upstream))
    files, left_out = _read(reader, fork, pin)
    get = getattr(framework, "get_component", None)
    ditto = get("ditto_manager") if callable(get) else getattr(framework, "ditto_manager", None)
    solved = _solve(ditto, files, fork, f"llama.cpp {pin.tag}")
    head = [f"The changes of the fork {_line(fork.repository)}, branch {_line(fork.branch)}, brought to llama.cpp "
            f"{pin.tag} ({pin.commit[:12]}).",
            f"The fork was made on the commit {fork.base[:12]} and has {fork.ahead} commits of its own."]
    head += [f"Written by Ditto, check it: {path}: {_line(why)}" for path, why in solved]
    head += [f"Left out: {_line(path)}" for path in left_out]
    patch, changed = _patch(files, head)
    if not changed:
        raise PortError(say("module.port.nothing", fork=fork.repository, version=pin.tag))
    claim = variant.claim
    return Port(patch_name(PurePath(f"fork-{fork.repository.replace('/', '-')}-{fork.branch.replace('/', '-')}.patch")),
                patch, pin.tag, {"key": variant.key, "value_type": claim.value_type, "value": claim.value},
                fork.repository, tuple(changed), tuple(left_out), tuple(solved))


__all__ = ["Conflict", "ForkVariant", "MAX_CONFLICTS", "MAX_FILES", "Port", "PortError", "choose", "merge", "port",
           "variants"]
