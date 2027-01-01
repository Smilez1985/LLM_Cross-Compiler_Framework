#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Deployment Manager (v2.3.1)

Features:
- Package Generation (the model, its provenance and deploy.sh; optionally the inference container image).
- Air-Gap Image Export (Docker Tarballs).
- Centralized Security Validation.

The knowledge base stays on this computer, where it serves Ditto: a package carries no vector database and no Qdrant
sidecar (nothing on the device used one).
"""

import os
import re
import shlex
import time
import shutil
import tempfile
import json
import zipfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.remote.transport import PARAMIKO_AVAILABLE   # true while paramiko imports (tested on first use)
from orchestrator.remote import session as remote_session
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.remote import gate
from orchestrator.runtime.device import board_ops
from orchestrator.utils.logging import get_logger

from orchestrator.Core.builder import BUILD_MANIFEST, MODEL_FILE_SUFFIXES, is_staging_folder
from orchestrator.remote.address import USER_PATTERN, valid_host, valid_user
from orchestrator.remote.text import LINE_CHARS, OUTPUT_LINES, keep_tail
from orchestrator.Core import rkllm_runtime
from orchestrator.Core.build_formats import NPU_FORMATS
from orchestrator.Core.npu_fit import package_refusal, stored_refusal
from orchestrator.Core.rkllm_models import RUNTIME_FOLDER, RkllmModel, file_model
from orchestrator.utils.helpers import sha256_fileobj, write_sha256sums
from orchestrator.utils.helpers import sha256_file  # deployment_manager.sha256_file, a public name
from orchestrator.utils.next_steps import WithSteps
from orchestrator.utils.modes import SHARED_RUN
from orchestrator.utils.said import said_of, say

# A local image name: a package takes it only once it was built on this computer (image_problem); no framework image
# is published or pulled.
DEFAULT_INFERENCE_IMAGE = "llm-framework/inference:local"
# The device runtime's start script, relative to the device user's home (orchestrator/runtime/device/launcher.py).
DEVICE_START_SCRIPT = ".local/share/llm-framework/llama.cpp/current/llama-server.sh"
SSH_USER_PATTERN = USER_PATTERN   # the one account check (orchestrator/remote/address.py), kept under its old name
MODEL_SUFFIXES = MODEL_FILE_SUFFIXES
# An image reference pinned by its content digest (name@sha256:<64 hex>): the only form pulled for a package.
DIGEST_REFERENCE = re.compile(r"^[a-z0-9][a-z0-9._/:-]{0,254}@sha256:[0-9a-f]{64}$", re.ASCII)
# Lines of the device's output kept for the result (the rest is in the log), and their length (remote/text.py).
REMOTE_OUTPUT_LINES = OUTPUT_LINES
REMOTE_LINE_CHARS = LINE_CHARS
# A deploy whose network drops (a Wi-Fi board) waits this long for the board to answer again (N5), trying every
# WAIT_INTERVAL seconds, and continues at most MAX_RESUMES times: the numbers of the one board session
# (orchestrator/remote/session.py), under the names the deploy has always had.
DEPLOY_WAIT_SECONDS = remote_session.WAIT_SECONDS
WAIT_INTERVAL = remote_session.WAIT_INTERVAL
MAX_RESUMES = remote_session.MAX_RESUMES
UPLOAD_CHUNK = remote_session.UPLOAD_CHUNK
INSTALL_TIMEOUT = remote_session.JOB_TIMEOUT   # seconds deploy.sh may run on the board
INSTALL_POLL = remote_session.JOB_POLL
# Files of an installation that runs on the board on its own, in the deploy's private folder there.
INSTALL_STARTED = remote_session.JOB_STARTED
INSTALL_STATUS = remote_session.JOB_STATUS
INSTALL_LOG = remote_session.JOB_LOG
# Packages with Docker images from earlier versions started a Qdrant sidecar on the board (`docker run --name
# qdrant-sidecar --restart unless-stopped`). Nothing uses it any more; after a deploy the framework looks whether it is
# still there and tells the person, and never removes it (round 5 f: the person removes what they can see).
# The look and its names are llmcf's board operation old-sidecar (runtime/device/board_ops.py, every board command).
OLD_SIDECAR = board_ops.OLD_SIDECAR
OLD_SIDECAR_SECONDS = board_ops.OLD_SIDECAR_SECONDS   # a Docker that does not answer never holds the look
old_sidecar_check = board_ops.old_sidecar_check
OLD_SIDECAR_CHECK = old_sidecar_check()
# What the OpenSSH fallback (no paramiko) says when it was given a password: it logs in with the framework key only.
NO_PASSWORD_NOTE = ("The password was not used: OpenSSH runs in BatchMode and never asks for one, and logging in "
                    "with a password or pairing (installing the framework's key on the board) needs the 'paramiko' "
                    "package. The deploy logged in with the framework's key only.")
OLD_SIDECAR_NOTE = ("The board still has the container {name} ({state}) from an earlier package with Docker images. "
                    "Nothing uses it any more: the knowledge base stays on this computer. The framework does not "
                    "remove it. To remove it, run on the board: docker rm -f {name} (the data folder data/qdrant of "
                    "that old package stays until you delete it).")


def _op(verb: str, plain: str, *args: str) -> str:
    """llmcf's board operation `verb` with `args`, or `plain` (the same command as a script) for a value that is none
    of llmcf's places (a stand-in's folder)."""
    try:
        return gate.script(verb, *args)
    except gate.GateRefused:
        return plain


def old_sidecar_state(answer: str) -> str:
    """'running' or 'stopped' when the board's `docker ps` answer (OLD_SIDECAR_CHECK) lists the old Qdrant sidecar by
    its exact name, else "" (no Docker, no access to it, or no such container)."""
    for line in str(answer or "").splitlines()[:50]:
        name, _, status = line.strip().partition("|")
        if name == OLD_SIDECAR:
            return "running" if status.startswith("Up") else "stopped"
    return ""


class DeployError(WithSteps, ValueError):
    """A package or a deployment that cannot be made; the message says why (for the person or the calling AI), `code`
    is a reason code of the tool registry and `next` the step that helps."""

    def __init__(self, message: str, code: str = "failed", next: str = ""):
        super().__init__(message)
        self.code, self.next = code, next


@dataclass
class DeployResult:
    """What a deployment did: success, the exit status of deploy.sh on the device (None when it did not run to its
    end), the last lines the device printed (device text: untrusted), what state the device is in afterwards and,
    when it failed, the reason."""
    success: bool
    exit_status: Optional[int] = None
    output: List[str] = field(default_factory=list)
    device_state: str = "unknown"   # ok | failed | unknown
    reason: str = ""
    code: str = ""                  # the SSH reason code when the board could not be reached or logged in to (N6)
    resumed: int = 0                # how often the deploy continued after the network dropped (N5)
    waited_s: float = 0.0           # seconds it waited for the board
    notes: List[str] = field(default_factory=list)   # the framework's own sentences for the person (no device text)
    old_sidecar: str = ""           # "running" | "stopped": the old Qdrant sidecar is still on the board


# What a running deploy reports (deploy_package's on_event): "uploading" (bytes on the board of the package's total),
# "waiting" (the network dropped: seconds waited of the limit, and whether the upload or the installation waits),
# "back" (the board answers again: the upload continues at `done`, or with step "install" the installation is followed
# again), "installing". It is the board session's event (orchestrator/remote/session.py RemoteEvent).
DeployEvent = remote_session.RemoteEvent


# The container a package's deploy.sh starts on the Docker opt-in, and the label that marks it as the package's own:
# deploy.sh run again replaces only a container with this label (DESIGN round 145).
CONTAINER_NAME = "llm-node"
CONTAINER_LABEL = "org.llmcf.package"

# deploy.sh: each packed image is loaded only when the board's Docker does not hold its id yet. The id is the one the
# tarball's own manifest.json names ("Config": "<id>.json" of docker save, "blobs/sha256/<id>" of its OCI layout); a
# tarball whose id cannot be read is loaded, as before.
_LOAD_MISSING_IMAGES = (
    "image_id() { tar -xOf \"$1\" manifest.json 2>/dev/null | tr ',' '\\n' | sed -n "
    "'s/.*\"Config\": *\"\\(blobs\\/sha256\\/\\)\\{0,1\\}\\([0-9a-f]\\{64\\}\\)\\(\\.json\\)\\{0,1\\}\".*/\\2/p' "
    "| head -n 1; }",
    "for img in images/*.tar; do",
    "  [ -e \"$img\" ] || continue",
    "  id=$(image_id \"$img\")",
    "  if [ -n \"$id\" ] && docker image inspect \"sha256:$id\" >/dev/null 2>&1; then",
    "    echo \"Image already loaded: $img\"",
    "  else",
    "    docker load -i \"$img\"",
    "  fi",
    "done",
)


def _install_model_lines(quoted: str, sha256: Optional[str], installed: str) -> List[str]:
    """deploy.sh's lines that put the model (`quoted`, shell-quoted) into $MODEL_DIR (default ~/models) only when the
    board's copy has another sha256 than the package's (`sha256`; None: hashed from the package's copy there), under a
    temporary name first; `installed` starts the line said after a copy."""
    want = sha256 if sha256 is not None else f"$(sha256sum {quoted} | cut -d ' ' -f 1)"
    return [
        'MODEL_DIR="${MODEL_DIR:-$HOME/models}"',
        'mkdir -p "$MODEL_DIR"',
        f'want="{want}"',
        f'have=$(sha256sum "$MODEL_DIR/"{quoted} 2>/dev/null | cut -d \' \' -f 1)',
        'if [ "$have" = "$want" ]; then',
        f'  echo "Model already in place (same sha256): $MODEL_DIR/"{quoted}',
        "else",
        f'  cp {quoted} "$MODEL_DIR/"{quoted}.llmcf-part',
        f'  mv -f "$MODEL_DIR/"{quoted}.llmcf-part "$MODEL_DIR/"{quoted}',
        f'  echo "{installed}$MODEL_DIR/"{quoted}',
        "fi",
    ]


def _replace_own_container_lines() -> List[str]:
    """deploy.sh's lines before `docker run`: the package's own container from an earlier run is removed (it carries
    CONTAINER_LABEL); a container of that name without the label is the person's, and deploy.sh stops and says so."""
    name, label = CONTAINER_NAME, CONTAINER_LABEL
    return [
        f"if docker container inspect {name} >/dev/null 2>&1; then",
        f"  owner=$(docker container inspect --format '{{{{index .Config.Labels \"{label}\"}}}}' {name} "
        "2>/dev/null || true)",
        f'  if [ "$owner" = "{name}" ]; then',
        f"    docker rm -f {name} >/dev/null",
        f"    echo 'Replaced the container {name} an earlier run of this deploy started.'",
        "  else",
        f"    echo 'A container named {name} is on this board, but not one a package of the framework started. "
        f"Nothing was removed: rename or remove it yourself (docker rm -f {name}), then run deploy.sh again.' >&2",
        "    exit 1",
        "  fi",
        "fi",
    ]


def image_problem(image: str, client: Any) -> Optional[str]:
    """Why `image` cannot go into a deployment package (None: it can). An image is taken only when it is pinned by its
    digest (name@sha256:...), or when it was built on this computer: it exists locally and no registry digest is
    recorded for it, so it was never pulled. A tag alone names whatever the registry serves today."""
    if DIGEST_REFERENCE.fullmatch(image or ""):
        return None
    if client is not None:
        try:
            local = client.images.get(image)
        except Exception:  # noqa: BLE001 - not here (or no Docker): not built here either
            local = None
        if local is not None:
            digests = (getattr(local, "attrs", None) or {}).get("RepoDigests")
            if isinstance(digests, list) and not digests:
                return None
    return say("core.deploy.image", image=image)


def _primary_name(info: Dict[str, Any]) -> Optional[str]:
    primary = info.get("primary")
    return primary if isinstance(primary, str) and primary and primary == Path(primary).name else None


def list_builds(output_dir: Path) -> List[Dict[str, Any]]:
    """Finished builds below output_dir, found through their build manifest (newest first).
    Symlinked subfolders are followed (output trees moved to another disk), loops are skipped.
    The build engine's staging folders are skipped: a build is staged there until it has completed. So is the output
    folder's trash: a built model moved there is no build any more until the person restores it."""
    from orchestrator.Core.trash import TRASH_FOLDER
    builds, seen = [], set()
    for root, dirs, files in os.walk(output_dir, followlinks=True):
        real = os.path.realpath(root)
        if real in seen:
            dirs[:] = []
            continue
        seen.add(real)
        dirs[:] = [d for d in dirs if not is_staging_folder(d) and d != TRASH_FOLDER]
        if BUILD_MANIFEST not in files:
            continue
        try:
            info = json.loads((Path(root) / BUILD_MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(info, dict):
            info["primary"] = _primary_name(info)
            info["path"] = str(root)
            builds.append(info)
    return sorted(builds, key=lambda b: str(b.get("created", "")), reverse=True)


def resolve_model_artifact(artifact_path: Path) -> Path:
    """The model file to deploy: the file itself, or the primary model of a build directory.
    Archives are refused; the build directory next to them holds the same files plus the manifest."""
    path = Path(artifact_path)
    if path.is_file():
        if not path.name.lower().endswith(MODEL_SUFFIXES):
            raise ValueError(say("core.deploy.no_model_file", name=path.name, known=', '.join(MODEL_SUFFIXES)))
        return path
    if not path.is_dir():
        raise FileNotFoundError(say("core.deploy.missing", path=path))
    manifest = path / BUILD_MANIFEST
    if manifest.is_file():
        try:
            info = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = {}
        info = info if isinstance(info, dict) else {}
        if info.get("multi_file"):
            raise ValueError(say("core.deploy.multi"))
        primary = _primary_name(info)
        if primary:
            candidate = (path / primary).resolve()
            if candidate.parent == path.resolve() and candidate.is_file():
                return candidate
    models = [f for f in path.iterdir() if f.is_file() and f.name.lower().endswith(MODEL_SUFFIXES)]
    if not models:
        raise ValueError(say("core.deploy.no_model", path=path))
    return max(models, key=lambda f: f.stat().st_size)


# --- a package without a board (`llmcf deploy package`, the Deployment tab's "Create package only...") -------------

# The containers a package with Docker images can carry, by their component key (package_containers lists them).
INFERENCE = "inference"
CONTAINER_KEYS = (INFERENCE,)


@dataclass(frozen=True)
class PackageContainer:
    """One container a package with Docker images carries (the Deployment tab's container table, `llmcf deploy
    package --docker`): its component key, the image the package packs (from the settings) and the hardware access
    the target profile gives it on the board (the `docker run` options deploy.sh starts it with)."""
    key: str
    image: str
    flags: tuple = ()


def package_containers(framework: Any, profile: str) -> List[PackageContainer]:
    """The containers a package for the target `profile` carries with Docker images, as create_package packs them:
    today the inference engine, the image image_inference_runtime of the settings, started with the device access of
    the profile's target (TargetManager.get_docker_flags_for_profile: an NPU or GPU passed into the container; none
    for a CPU-only target). The one list the CLI's --docker and the Deployment tab's container table both use."""
    config = getattr(framework, "config", None)
    get = getattr(config, "get", None)
    image = get("image_inference_runtime", DEFAULT_INFERENCE_IMAGE) if callable(get) else DEFAULT_INFERENCE_IMAGE
    get_component = getattr(framework, "get_component", None)
    target_mgr = get_component("target_manager") if callable(get_component) else None
    flags = target_mgr.get_docker_flags_for_profile(profile) if target_mgr and profile else []
    return [PackageContainer(INFERENCE, str(image or DEFAULT_INFERENCE_IMAGE), tuple(flags or ()))]


def package_docker_config(docker: bool, containers: Optional[Any] = None) -> Dict[str, Any]:
    """The Docker part of a package: whether the container images go into it (air-gap use) and, then, the image the
    package names (the package itself takes image_inference_runtime from the settings). `containers`: the component
    keys the person chose in the Deployment tab's container table (None: every container, as `llmcf deploy package
    --docker` packs them); a choice of none is a package without Docker images, and a choice of only some is named
    under "containers" (create_package packs exactly those)."""
    config: Dict[str, Any] = {"use_docker": bool(docker)}
    if docker and containers is not None:
        wanted = {str(c) for c in containers}
        chosen = [key for key in CONTAINER_KEYS if key in wanted]
        if not chosen:
            return {"use_docker": False}
        if chosen != list(CONTAINER_KEYS):
            config["containers"] = chosen
    if config["use_docker"]:
        config["image_name"] = DEFAULT_INFERENCE_IMAGE
    return config


def package_folder(framework: Any) -> Path:
    """The folder a package is written to when the caller names none: the configured output folder (setting output_dir,
    relative paths below the installation), as `llmcf deploy package` and the Deployment tab use it."""
    from orchestrator.Core.build_plan import folder
    return folder(framework, "output_dir", "output")


def resolve_package_source(framework: Any, artifact: Any, output_dir: Path) -> Path:
    """The build or model file a package is made from: an absolute path or one relative to the working folder as it
    is, else a folder as `llmcf deploy list-artifacts` names it (relative to the output folder, then to the
    framework's build folder, where builds wait to be saved). A path that exists nowhere is returned as below the
    output folder, so the refusal names it."""
    given = Path(str(artifact)).expanduser()
    path = given.resolve() if given.is_absolute() or given.exists() else Path(output_dir) / str(artifact)
    if not path.exists():
        from orchestrator.Core.artifact_output import build_folder
        waiting = build_folder(framework) / str(artifact)
        path = waiting if waiting.exists() else path
    return path


def make_package(manager: Any, framework: Any, artifact: Any, profile: str, docker: bool, output_dir: Path, *,
                 kv_cache: Optional[str] = None, cancelled: Optional[Callable[[], bool]] = None,
                 containers: Optional[Any] = None, runtime: bool = True) -> Path:
    """The deployment ZIP for a board this computer need not reach (`llmcf deploy package` and the GUI's "Create
    package only..."): the model, its provenance, deploy.sh and checksums, with `docker` also the container images
    (air-gap; `containers`: the ones the person chose in the Deployment tab, None: every one, package_docker_config).
    A `.rkllm` model takes the RKLLM runtime of its line along unless `runtime` is off. Written to `output_dir`;
    raises DeployError with the reason and the next step."""
    extra: Dict[str, Any] = {}
    if cancelled is not None:
        extra["cancelled"] = cancelled
    if kv_cache:
        extra["kv_cache"] = kv_cache
    if not runtime:
        extra["runtime"] = False
    return manager.create_package(resolve_package_source(framework, artifact, output_dir), profile,
                                  package_docker_config(docker, containers), Path(output_dir), **extra)


def package_model_name(package: Path) -> Optional[str]:
    """The GGUF model a package's deploy.sh copies to models/ on the board (for the benchmark there): the model file at
    the package's top level, None when the package carries Docker images (the model then goes into the container),
    has no GGUF model or cannot be read. Reads only the ZIP's list of names."""
    names = _package_names(package)
    if names is None or _carries_images(names):
        return None
    models = [name for name in names if "/" not in name and name.lower().endswith(".gguf")]
    return models[0] if len(models) == 1 else None


def package_carries_images(package: Path) -> bool:
    """Whether a package carries Docker images (its deploy.sh then runs the model in a container). Reads only the
    ZIP's list of names; a package that cannot be read counts as none (its deploy fails on its own)."""
    names = _package_names(package)
    return names is not None and _carries_images(names)


def _package_names(package: Path) -> Optional[List[str]]:
    try:
        with zipfile.ZipFile(package) as zf:
            return zf.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        return None


def _carries_images(names: List[str]) -> bool:
    return any(name.startswith("images/") for name in names)


class DeploymentManager:
    def __init__(self, framework_manager=None):
        self.logger = get_logger("DeploymentManager")
        self.framework = framework_manager
        self._clock, self._sleep = time.monotonic, time.sleep  # the waiting for a board (tests replace them)

    def _docker_client(self):
        """The framework's Docker client (None without a framework or without Docker)."""
        return self.framework.get_component("docker_client") if self.framework is not None else None

    # --- PACKAGE GENERATION ---

    def create_package(self, artifact_path: Path, profile_name: str, docker_config: Dict, output_dir: Path, *,
                       cancelled: Optional[Callable[[], bool]] = None, kv_cache: Optional[str] = None,
                       runtime: bool = True) -> Path:
        """
        Creates the ZIP package for the device: the model file (and the build's manifest and model card), the static
        user configs, the generated deploy.sh and checksums; with docker_config["use_docker"] also the Docker images
        (air-gap), each pinned by its digest or built on this computer (image_problem). Raises DeployError with the
        reason. `cancelled()` is checked between the steps; the zip is written under a temporary name and renamed
        when complete, so a cancelled or failed package leaves no file. `kv_cache`: the KV-cache type of the board's
        deploy settings (eighth round N7), named in the start command deploy.sh prints for a GGUF model.
        `runtime`: an RKLLM model takes the runtime of its line along (Core/rkllm_runtime.py), except with Docker
        images, where the container has its own.
        """
        stop = cancelled or (lambda: False)
        build_dir = Path(artifact_path) if Path(artifact_path).is_dir() else None
        try:
            artifact_path = resolve_model_artifact(Path(artifact_path))
            rkllm = file_model(artifact_path)
        except (OSError, ValueError) as e:
            raise DeployError(said_of(e), code="invalid_value") from None

        # The containers of the profile (package_containers: the image from the central config, the hardware flags
        # of the target profile) and the ones chosen (docker_config["containers"]; none named: every one), checked
        # before anything is copied
        containers = package_containers(self.framework, profile_name)
        inference = next(c for c in containers if c.key == INFERENCE)
        flags_str = " ".join(inference.flags)
        inference_image = inference.image
        chosen = docker_config.get("containers")
        packed = [c for c in containers if chosen is None or c.key in chosen]
        use_docker = bool(docker_config.get("use_docker", False)) and bool(packed)
        images = [c.image for c in packed] if use_docker else []
        client = self._docker_client() if images else None
        for image in images:
            problem = image_problem(image, client)
            if problem:
                raise DeployError(problem, code="not_supported",
                                  next=say("core.deploy.next_image"))

        def check_stop():
            if stop():
                raise DeployError(say("core.deploy.cancelled"), code="failed")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # A. Model file, plus the build's provenance (manifest, model card) when deploying a build
            shutil.copy2(artifact_path, temp_path / artifact_path.name)
            if build_dir:
                for extra in (BUILD_MANIFEST, "Model_Card.md"):
                    if (build_dir / extra).is_file():
                        shutil.copy2(build_dir / extra, temp_path / extra)
            check_stop()
            if rkllm is not None and runtime and not use_docker:
                rkllm = self._pack_rkllm_runtime(rkllm, temp_path, stop)
                check_stop()

            # B. Configs (User Profiles, Prompts)
            self._bundle_user_configs(temp_path / "data" / "configs")

            # C. Docker Images
            if use_docker:
                load_names = self._export_docker_images(images, temp_path / "images", client)
                check_stop()
            else:
                load_names = {}

            # D. Script Generation (Deploy + Compose Logic)
            try:
                script_content = self._generate_deploy_script(
                    artifact_path.name, flags_str, use_docker, inference_image, load_names, kv_cache=kv_cache,
                    model_sha256=sha256_file(artifact_path), rkllm=rkllm)
            except ValueError as e:
                raise DeployError(str(e), code="not_supported") from None

            deploy_script_path = temp_path / "deploy.sh"
            with open(deploy_script_path, "w", newline='\n') as f:
                f.write(script_content)
            # deploy.sh is run on the board and holds no secret.
            os.chmod(deploy_script_path, SHARED_RUN)  # nosec B103

            # E. Checksums & Zip
            self._generate_checksums(temp_path, temp_path / "checksums.sha256")
            check_stop()

            timestamp = int(time.time())
            pkg_name = f"deploy_{artifact_path.stem}_{timestamp}.zip"
            pkg_path = output_dir / pkg_name

            # Output Directory sicherstellen
            output_dir.mkdir(parents=True, exist_ok=True)

            partial = output_dir / f".{pkg_name}.part"
            try:
                with zipfile.ZipFile(partial, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for root, _, files in os.walk(temp_path):
                        for file in files:
                            check_stop()
                            p = Path(root) / file
                            zipf.write(p, p.relative_to(temp_path))
                os.replace(partial, pkg_path)
            except BaseException:
                try:
                    partial.unlink()
                except OSError:
                    pass
                raise

            self.logger.info(f"Deployment Package created: {pkg_path}")
            return pkg_path

    def _pack_rkllm_runtime(self, model: RkllmModel, folder: Path, stop: Callable[[], bool]) -> RkllmModel:
        """Puts the runtime `model` needs, with its licence text, into the package folder and returns the model with its
        version (the model as it is when its line is not known). A runtime that cannot be had stops the package: the
        person then knows, and can leave it out."""
        from orchestrator.utils.download import DownloadError, DownloadStopped
        from orchestrator.utils.locality import offline_mode
        wanted = rkllm_runtime.for_model(model)
        if wanted is None:
            return model
        try:
            kept = rkllm_runtime.fetch(wanted, self._state_dir(), stop=SimpleNamespace(is_set=stop),
                                       offline=offline_mode(getattr(self.framework, "config", None)))
        except DownloadStopped:
            raise DeployError(say("core.deploy.cancelled"), code="failed") from None
        except rkllm_runtime.RuntimeOffline as e:
            raise DeployError(said_of(e), code="not_supported",
                              next=say("core.rkllm.next_runtime")).with_steps("settings.offline_off") from None
        except (DownloadError, OSError) as e:
            raise DeployError(say("core.rkllm.not_loaded", version=wanted.version, why=said_of(e)),
                              next=say("core.rkllm.next_runtime")) from None
        place = folder / RUNTIME_FOLDER / wanted.version
        place.mkdir(parents=True)
        for path in sorted(p for p in kept.iterdir() if p.name in (rkllm_runtime.LICENCE, rkllm_runtime.LIBRARY)):
            shutil.copyfile(path, place / path.name)
        return replace(model, runtime=wanted.version)

    def _bundle_user_configs(self, dest_dir: Path):
        """Kopiert statische Konfigurationen, aber KEINE Datenbanken."""
        # The resolved config folder (LLM_FRAMEWORK_CONFIG_DIR, the installation's configs/ or the per-user
        # folder); never a folder relative to the working directory, which may be any project.
        src_dir = getattr(getattr(self.framework, "config", None), "config_dir", None)
        if src_dir is None or not Path(src_dir).is_dir():
            self.logger.info("No config folder to bundle user profiles, voice templates or prompts from.")
            return
        src_dir = Path(src_dir)

        # Nur diese Ordner sind für das Target sicher/relevant
        safe_folders = ["user_profiles", "voice_templates", "prompts"]
        
        for folder in safe_folders:
            src = src_dir / folder
            if src.exists():
                shutil.copytree(src, dest_dir / folder, dirs_exist_ok=True)

    @staticmethod
    def _load_name(image: str) -> str:
        """The name a packed image carries in its tarball, so `docker load` restores it on the device: the image's own
        tag, or for a digest-pinned image (docker keeps no tag for an image pulled by its digest, and `docker load`
        does not restore registry digests) its repository with the tag lcf-<first 12 hex characters of the digest>."""
        if not DIGEST_REFERENCE.fullmatch(image):
            return image
        name, digest = image.split("@sha256:", 1)
        repo = name.rsplit(":", 1)[0] if ":" in name.rsplit("/", 1)[-1] else name
        return f"{repo}:lcf-{digest[:12]}"

    def _export_docker_images(self, images: List[str], dest_dir: Path, client: Any = None) -> Dict[str, str]:
        """Saves each image into the package under the name deploy.sh starts it by (_load_name) and returns
        {image: that name}. A digest-pinned image that is not here is pulled by its digest; an image is never pulled
        by a tag. In offline mode only images already on this computer are used, or one pulled from a registry the
        one locality rule counts as local (image_ref.offline_pull_refusal); otherwise the package stops naming the
        image and what to do while online. Any failure stops the package (DeployError): a package without its images
        would fail on the air-gapped device."""
        dest_dir.mkdir(parents=True, exist_ok=True)
        client = client or self._docker_client()
        if not client:
            raise DeployError(say("core.deploy.no_docker"),
                              code="needs_person", next=say("core.deploy.next_docker"))

        names: Dict[str, str] = {}
        for img_name in images:
            sanitized = img_name.replace("/", "_").replace(":", "_").replace("@", "_")
            tar_path = dest_dir / f"{sanitized}.tar"

            self.logger.info(f"Exporting Docker Image: {img_name}...")
            try:
                try:
                    img = client.images.get(img_name)
                except Exception:  # noqa: BLE001 - not here: only a digest-pinned image is fetched
                    if not DIGEST_REFERENCE.fullmatch(img_name):
                        raise
                    from orchestrator.utils.image_ref import offline_pull_refusal
                    refused = offline_pull_refusal(img_name, getattr(self.framework, "config", None))
                    if refused:   # offline mode: no pull from outside the own network (DESIGN round 24 L-NET)
                        raise DeployError(refused, code="needs_person",
                                          next=say("core.deploy.next_offline"))
                    client.images.pull(img_name)
                    img = client.images.get(img_name)
                name = self._load_name(img_name)
                if name != img_name:  # digest-pinned: the content is the digest's; the local tag only names it
                    repo, tag = name.rsplit(":", 1)
                    img.tag(repo, tag=tag)
                    img.reload()
                from orchestrator.utils.docker_engine import save_image
                save_image(img, tar_path, named=name)   # the one docker save of the framework
                names[img_name] = name
            except DeployError:
                raise
            except Exception as e:
                raise DeployError(say("core.deploy.image_failed", image=img_name, why=said_of(e)), code="failed",
                                  next=say("core.deploy.next_check")) from None
        return names

    def _generate_checksums(self, directory: Path, output_file: Path):
        # LF line endings: sha256sum < coreutils 9.0 (Debian 11, Ubuntu 22.04, Git for Windows) treats CR as part of the name.
        # POSIX separators: the file is verified with sha256sum on the Linux target, also when built on Windows. Both
        # come from write_sha256sums; the checksum file itself (created first, in the same folder) is left out.
        def entries():
            for root, _, files in os.walk(directory):
                for file in files:
                    p = Path(root) / file
                    if p.name == output_file.name: continue
                    yield sha256_file(p), p.relative_to(directory)
        write_sha256sums(entries(), output_file)

    def _generate_deploy_script(self, artifact, flags, use_docker,
                                inference_image: str = DEFAULT_INFERENCE_IMAGE,
                                load_names: Optional[Dict[str, str]] = None, *,
                                kv_cache: Optional[str] = None, model_sha256: Optional[str] = None,
                                rkllm: Optional[RkllmModel] = None) -> str:
        """deploy.sh of a package. The packed images are started by the names their tarballs carry (`load_names`,
        from _export_docker_images) with `--pull never`: the device runs exactly what the package holds, and a device
        where an image is missing fails instead of pulling a look-alike from a registry.

        Running it again writes only what changed (DESIGN round 145): the model is copied only when the board's copy
        has another sha256 (`model_sha256`, the package's model; without it deploy.sh hashes the package's copy), an
        image is loaded only when the board's Docker does not hold its id yet, and the package's own container
        (labelled CONTAINER_LABEL) is replaced; a container of that name the framework did not start is never
        removed: deploy.sh stops and says so. Before it loads an image, deploy.sh measures the board's memory and stops
        below 2 GB, with a note from 2 to under 4 GB (Core/docker_offer.py deploy_sh_lines). Before it installs an
        RKLLM model (`rkllm`), it installs the runtime the package brings, or without one stops when the board has only
        a runtime of the other line (Core/rkllm_runtime.py)."""
        names = load_names or {}
        q = shlex.quote(str(artifact))
        if model_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", model_sha256):
            raise ValueError("the model's sha256 is not 64 lower-case hex characters")
        script = [
            "#!/bin/sh",
            "set -e",
            "echo '[1/3] Checking Integrity...'",
            "sha256sum -c checksums.sha256",
            ""
        ]

        if use_docker:
            # The model goes where the native branch puts it ($MODEL_DIR, default ~/models), and the container reads it
            # there through a read-only mount of that folder at /models (as Ditto's container server mounts its
            # models: runtime/container_server.py MODELS_MOUNT), named by MODEL_FILE; the package folder is temporary.
            from orchestrator.Core.docker_offer import deploy_sh_lines
            from orchestrator.runtime.container_server import MODELS_MOUNT as CONTAINER_MODELS
            script.extend([
                # the board's own memory decides before any image is loaded (DESIGN round 145, Core/docker_offer.py)
                *deploy_sh_lines(),
                "echo '[2/3] Loading Images (Air-Gap Support)...'",
                *_LOAD_MISSING_IMAGES,
                *[f"# {pinned} is packed as {name}" for pinned, name in sorted(names.items()) if pinned != name],
                *_install_model_lines(q, model_sha256, "Model installed: "),
                "",
                "echo '[3/3] Starting Stack...'",
                "docker network create llm-net >/dev/null 2>&1 || true",
                *_replace_own_container_lines(),
                ""
            ])
            node = [
                "# Inference Node (with Hardware Access)",
                f"docker run -d --name {CONTAINER_NAME} \\",
                f"  --label {CONTAINER_LABEL}={CONTAINER_NAME} \\",
                "  --network llm-net \\",
            ]
            if flags:
                node.append(f"  {flags} \\")  # Hardware Flags (NPU/GPU) from the target profile
            node.extend([
                f"  -v \"$MODEL_DIR:{CONTAINER_MODELS}:ro\" \\",
                f"  -e MODEL_FILE={CONTAINER_MODELS}/{q} \\",
                "  -v \"$(pwd)/data:/app/data\" \\",
                "  --restart unless-stopped \\",
                "  --pull never \\",
                f"  {shlex.quote(names.get(inference_image, inference_image))}",
                ""
            ])
            script.extend(node)
        elif str(artifact).lower().endswith(MODEL_SUFFIXES):
            # A model file is data, not a program: install it and say how to run it.
            script.extend([
                *(rkllm_runtime.deploy_sh_lines(rkllm) if rkllm is not None else []),
                "echo '[2/3] Installing model...'",
                *_install_model_lines(q, model_sha256, "[3/3] Model installed: "),
            ])
            if str(artifact).lower().endswith(".gguf"):
                from orchestrator.runtime.server_policy import kv_cache_args
                # The framework's self-built runtime (llm-cli device runtime deploy), never a llama-server found on
                # PATH: its start script keeps the server on 127.0.0.1 with the key file and a cleared environment.
                # The KV-cache options are checked words of the shared policy (f16, q8_0, q4_0).
                kv = " ".join(kv_cache_args(kv_cache))
                script.extend([
                    f'RUNTIME="$HOME/{DEVICE_START_SCRIPT}"',
                    'if [ -f "$RUNTIME" ]; then',
                    f'  echo "Start it with: sh $RUNTIME start $MODEL_DIR/"{q}' + (f'" {kv}"' if kv else ""),
                    "  echo '(llama-server -m <model> --host 127.0.0.1 --port 8080 --api-key-file "
                    "~/.config/llm-framework/llama-server.key: loopback only, every request needs that key)'",
                    "else",
                    "  echo 'No self-built llama-server on this board yet: deploy it from your computer with "
                    "llm-cli device runtime build <device> and llm-cli device runtime deploy <device>.'",
                    "fi",
                ])
            elif rkllm is not None:
                script.extend(rkllm_runtime.run_hint_lines(rkllm, q))
        else:
            # Only model files are deployed without Docker; never make an arbitrary artifact executable.
            raise ValueError(say("core.deploy.refused", name=artifact, known=', '.join(MODEL_SUFFIXES)))

        script.append("echo 'Deployment Complete. System is ready.'")
        return "\n".join(script)

    # --- EXECUTION (SSH / SCP) ---
    def _state_dir(self) -> Path:
        config = getattr(self.framework, "config", None)
        return Path(getattr(config, "user_state_dir", None) or Path.home() / ".llm-framework")

    def trust_store(self):
        """The framework's known_hosts this deploy logs in with (remote/trust.py TrustStore, read-only)."""
        from orchestrator.remote.trust import TrustStore
        return TrustStore(self._state_dir())

    def host_key_status(self, target_ip: str, port: int = 22):
        """('known'|'unknown'|'changed', key) of the board at target_ip:port: the deploy's one read of a host key
        before its trust step (`llmcf deploy run`, the Deployment tab), shown to the person before trusting it. One
        connection to the SSH port, no login: remote/trust.py TrustStore.check, the reader under
        person_steps.read_host_key too (this module stays importable where an AI can reach it, so it names no person
        step). Raises what the connection raised (the caller names its reason code)."""
        from orchestrator.remote.address import Endpoint
        check = self.trust_store().check(Endpoint(target_ip, port))
        return check.status, check.key

    def trust_host(self, target_ip: str, key, port: int = 22, *, person: Any = None, pinned: bool = False) -> None:
        """The deploy's trust step stores a key the person confirmed (`llmcf deploy run` and the Deployment tab hand
        it to pairing.first_use as its writer): it goes to orchestrator/remote/pairing.py trust_presented_key, the
        one writer of a confirmed host key, which stores it in this deploy's known_hosts under its lock and writes
        the trust's audit row in the same step (`pinned`: a completed pairing pinned it). Only the person's: `person`
        is the pairing.PersonChannel of the calling channel (the CLI or the GUI, with its audit log). No module an AI
        can reach imports pairing (tests/test_remote_trust.py) or names this method (tests/test_deploy_flow.py), so
        nothing an AI runs holds one. Without it nothing is trusted (PermissionError)."""
        from orchestrator.remote.address import Endpoint, valid_port
        trust = getattr(person, "trust_presented_key", None)
        if not callable(trust):
            raise PermissionError("Only the person trusts a board's host key, in the GUI or the CLI: pass the "
                                  "channel's orchestrator.remote.pairing.PersonChannel; nothing was trusted.")
        if not valid_host(target_ip) or not valid_port(port):
            raise ValueError(say("core.deploy.address"))
        trust(self.trust_store(), Endpoint(target_ip, port), key, pinned=pinned)

    def deploy_package(self, package: Path, host: str, user: str, *, port: int = 22, **options: Any) -> DeployResult:
        """Uploads the package and runs its deploy.sh on the device (_deploy_package says how), and records for Mojo
        what this contact with the board found (W1): a failure with an SSH reason code is kept with the trusted board
        at this address; a deploy that reached the board and logged in (it succeeded, or deploy.sh ran there and
        failed) ends a recorded problem. Mojo reads that record instead of contacting the board itself."""
        result = self._deploy_package(package, host, user, port=port, **options)
        self._note_reach(host, port, result)
        return result

    def _note_reach(self, host: str, port: int, result: DeployResult) -> None:
        from orchestrator.remote import reasons
        from orchestrator.remote.address import Endpoint
        from orchestrator.runtime.device.trusted import record_reach
        # deploy.sh ran on the board and ended with its own exit status: the board was reached and logged in to (255 is
        # also what the ssh command itself returns when it cannot connect, so it says nothing)
        ran_there = result.exit_status is not None and result.exit_status != 255
        code = result.code if result.code in reasons.REASONS else ("" if result.success or ran_there else None)
        if code is None:
            return  # a failure before the board was reached (the package, a refused address): nothing to record
        record_reach(self._state_dir(), "deploy", code, endpoint=Endpoint(host, port))

    def _deploy_package(self, package: Path, host: str, user: str, *, port: int = 22, password: Optional[str] = None,
                        pair: bool = True, expect_fingerprint: Optional[str] = None,
                        expect_sha256: Optional[str] = None, on_client: Optional[Callable[[Any], None]] = None,
                        cancelled: Optional[Callable[[], bool]] = None, wait_seconds: float = DEPLOY_WAIT_SECONDS,
                        on_event: Optional[Callable[[DeployEvent], None]] = None,
                        pairer: Optional[Callable[..., Any]] = None) -> DeployResult:
        """
        Uploads the package and runs its deploy.sh on the device; returns what happened with the reason instead of a
        bare bool. `host` is the board's address or host name. The device's host key must be trusted already. With
        `expect_fingerprint` the key the device presents now must be exactly that one (the fingerprint a person was
        shown), with `expect_sha256` the package must still have that hash (re-hashed right before the upload, from
        the same open file that is uploaded). `on_client` gets each SSH session (an object with close()) so a cancel
        can close it; `cancelled()` is checked between the steps and while waiting. Child processes never inherit this
        process's stdin (over MCP stdio that is the protocol stream).

        A board that cannot be reached or logged in to at the start fails at once with its SSH reason code (N6:
        result.code). When the network drops later (a Wi-Fi board), the deploy waits up to `wait_seconds` for the board
        to answer on its SSH port again (`on_event` gets a "waiting" event about every WAIT_INTERVAL seconds), logs in
        again with the same host key check and continues: the upload resumes where it stopped once the sha256 of what
        arrived matches, and deploy.sh, which runs on the board on its own, is started once and never again.

        The framework mode of this manager's framework (Core/config_manager.py framework_mode) holds for the deploy:
        in enterprise mode a board whose framework key sits on the Dropbear tier or the home gate is refused after the
        login, before anything is uploaded (runtime/device/trusted.py tier_refusal). `pairer` is the person's pairing
        for a one-time password (RemoteSession.pair: the person's choice of a key tier, given only by the person's
        channels through person_steps.deploy_build); without it the root-owned key line or a plain refusal.
        """
        stop = cancelled or (lambda: False)
        # A leading '-' would be parsed by ssh/scp as an option (e.g. -oProxyCommand=...).
        if not valid_host(host):
            return DeployResult(False, reason=f"Security/Format Error: Invalid address or host name: "
                                              f"{str(host)[:64]!r} (an IPv6 address is written without brackets, "
                                              "e.g. fe80::1)")
        if not valid_user(user, allow_root=True):
            return DeployResult(False, reason=f"Security/Format Error: Invalid SSH user name: {user!r}")
        if not Path(package).is_file():
            return DeployResult(False, reason=f"The package {Path(package).name} does not exist.")
        from orchestrator.remote.own_account import ACCOUNT
        if user == ACCOUNT and package_carries_images(Path(package)):
            return DeployResult(False, device_state="ok", reason=NO_DOCKER_TEXT.format(account=ACCOUNT))
        refused = stored_refusal(Path(package), self._state_dir(), host, port)
        if refused:   # an NPU model this board's stored probe speaks against, or no model at all
            return DeployResult(False, device_state="ok", reason=refused)

        from orchestrator.remote.ssh_config import needs_proxy
        # A board reached through a ProxyJump or ProxyCommand of the framework's own settings answers only through the
        # jump host, so its SSH port is not checked from here: OpenSSH's login through the jump tells.
        proxied = needs_proxy(self._state_dir(), host)
        if not proxied and not self._check_conn(host, port):
            from orchestrator.remote import reasons
            down = reasons.check_port(host, port) or reasons.HOST_DOWN
            return DeployResult(False, code=down, reason=f"Target {host} not reachable on port {port} ({down}).")

        self.logger.info(f"Deploying to {host}...")
        # paramiko reads no SSH settings file: a board reached through a ProxyJump or ProxyCommand of the framework's
        # own settings goes through OpenSSH (the session refuses plainly what OpenSSH cannot do there).
        if PARAMIKO_AVAILABLE and not proxied:
            return self._deploy_paramiko(Path(package), host, user, password, port, pair, expect_fingerprint,
                                         expect_sha256, on_client, stop, wait_seconds, on_event, pairer=pairer)
        if expect_fingerprint and proxied:
            return DeployResult(False, reason=f"The framework's SSH settings reach {host} through a jump host or a "
                                              "proxy command, which only the OpenSSH client can do, and OpenSSH "
                                              "checks the host key against the framework's known_hosts only, so a "
                                              "deploy bound to the fingerprint shown cannot go through it; nothing "
                                              "was deployed.")
        if expect_fingerprint:
            # OpenSSH checks the key against known_hosts only; the fingerprint shown cannot be compared without
            # paramiko, so a deploy bound to one is refused rather than sent unchecked.
            return DeployResult(False, reason="Checking the device's host key against the fingerprint shown needs the "
                                              "'paramiko' package; nothing was deployed.")
        return self._deploy_system(Path(package), host, user, port, expect_sha256, stop, password=password,
                                   on_client=on_client, wait_seconds=wait_seconds, on_event=on_event)

    def _check_conn(self, ip, port=22) -> bool:
        """Whether the board's SSH port opens (reasons.check_port says why not)."""
        from orchestrator.remote import reasons
        return reasons.check_port(ip, port, timeout=2) is None

    @staticmethod
    def _install_job(package_name: str) -> str:
        """The installation as a job on the board: unzip and deploy.sh (read by sh, never run from /tmp, which many boards mount
        noexec; deploy.sh is plain POSIX sh, so boards without bash run it too) write
        into INSTALL_LOG."""
        try:   # llmcf's job `install` (runtime/device/board_ops.py): a gated board starts it as start-install
            return gate.job("install", package_name)
        except gate.GateRefused:   # a package name that is no plain word: the same command as a script
            pkg = shlex.quote(package_name)
            return f"unzip -o {pkg} > {INSTALL_LOG} 2>&1 && sh deploy.sh >> {INSTALL_LOG} 2>&1"

    # A private, unpredictable folder on the device (a fixed /tmp path could be pre-created by another user).
    REMOTE_MKTEMP = "mktemp -d /tmp/llm_deploy.XXXXXXXX"

    @staticmethod
    def _keep(lines: List[str], line: str) -> None:
        keep_tail(lines, line, max_lines=REMOTE_OUTPUT_LINES, max_chars=REMOTE_LINE_CHARS)

    @staticmethod
    def _run(ssh, command: str) -> tuple:
        """(exit status, stdout, stderr) of a command on the board: one `sh -c '...'` with a time limit and an output
        cap (remote/transport.py ParamikoTransport.run)."""
        result = ParamikoTransport(ssh).run(command)
        return result.status, result.out, result.err

    def _old_sidecar(self, answer: str, fingerprint: str = "") -> Dict[str, Any]:
        """What a successful deploy reports about the old Qdrant sidecar on the board (OLD_SIDECAR_CHECK's answer):
        a note for the person and its state, kept with the board's last deploy for Mojo (by the device ID of the host
        key it presented). The container is never stopped or removed here."""
        state = old_sidecar_state(answer)
        if fingerprint:
            try:
                from orchestrator.runtime.device.trusted import TrustedDevices
                from orchestrator.runtime.profile import device_id_for_host_key
                TrustedDevices(self._state_dir()).note_board(device_id_for_host_key(fingerprint), old_sidecar=state)
            except Exception:  # noqa: BLE001 - bookkeeping never fails a deploy
                pass
        if not state:
            return {}
        return {"old_sidecar": state, "notes": [OLD_SIDECAR_NOTE.format(name=OLD_SIDECAR, state=state)]}

    def _deploy_paramiko(self, artifact: Path, ip: str, user: str, pw: Optional[str], port: int, pair: bool,
                         expect_fingerprint: Optional[str] = None, expect_sha256: Optional[str] = None,
                         on_client: Optional[Callable[[Any], None]] = None,
                         stop: Callable[[], bool] = lambda: False, wait_seconds: float = DEPLOY_WAIT_SECONDS,
                         on_event: Optional[Callable[[DeployEvent], None]] = None,
                         pairer: Optional[Callable[..., Any]] = None) -> DeployResult:
        # The package is opened once: the bytes hashed are the bytes uploaded, and a changed package is refused before
        # anything reaches the device.
        with open(artifact, "rb") as fh:
            digest = sha256_fileobj(fh)
            if expect_sha256 and digest != expect_sha256:
                return DeployResult(False, reason=f"The package {artifact.name} changed after it was shown (its "
                                                  "sha256 differs); nothing was deployed.")
            size = fh.tell()
            fh.seek(0)
            session = _BoardSession(self, ip, user, pw, port, expect_fingerprint, on_client, stop, wait_seconds,
                                    on_event, pairer=pairer)
            return session.deploy(fh, artifact.name, size, digest, pair)

    def _deploy_system(self, artifact: Path, ip: str, user: str, port: int = 22,
                       expect_sha256: Optional[str] = None, stop: Callable[[], bool] = lambda: False, *,
                       password: Optional[str] = None, on_client: Optional[Callable[[Any], None]] = None,
                       wait_seconds: float = DEPLOY_WAIT_SECONDS,
                       on_event: Optional[Callable[[DeployEvent], None]] = None) -> DeployResult:
        """Fallback to OpenSSH where paramiko cannot be imported: the same board session as the paramiko deploy
        (_BoardSession over remote/session.py RemoteSession), over the second transport, this computer's OpenSSH
        client (remote/transport.py SystemSshTransport, decision A5). So it waits for a board whose network dropped
        (`wait_seconds`, `on_event`), resumes the upload, starts deploy.sh once on the board on its own and follows it
        again after a drop, and hands each session to `on_client` (its close() ends the running OpenSSH call). Every
        OpenSSH call takes the framework key and known_hosts only, never asks and never takes a new key, and never
        gets this process's stdin (over MCP stdio it is the protocol stream). The package is opened once: the bytes
        hashed are the bytes uploaded, and the board checks their sha256 before they are installed. OpenSSH in
        BatchMode never asks for a password, so a one-time password (and pairing with it) needs paramiko: the deploy
        logs in with the framework key only and its result says so (NO_PASSWORD_NOTE) instead of dropping it."""
        with open(artifact, "rb") as fh:
            digest = sha256_fileobj(fh)
            if expect_sha256 and digest != expect_sha256:
                return DeployResult(False, reason=f"The package {artifact.name} changed after it was shown (its "
                                                  "sha256 differs); nothing was deployed.")
            size = fh.tell()
            fh.seek(0)
            session = _BoardSession(self, ip, user, None, port, None, on_client, stop, wait_seconds, on_event,
                                    openssh=self._openssh_transport)
            result = session.deploy(fh, artifact.name, size, digest, pair=False)
        if password:
            result.notes.append(NO_PASSWORD_NOTE)
            if not result.success:
                result.reason = f"{result.reason} {NO_PASSWORD_NOTE}".strip()
        return result

    @staticmethod
    def _openssh_transport(endpoint, user: str, state_dir: Path):
        """The OpenSSH transport of one login (a seam: tests replace it)."""
        from orchestrator.remote.transport import SystemSshTransport
        return SystemSshTransport(endpoint, user, state_dir)


# A password deploy whose pairing switched the board to OpenSSH (remote/openssh_switch.py): the session ran over
# Dropbear, the board is reached at its new sshd from now on, so the person deploys again there.
SWITCHED_TEXT = ("The board now runs OpenSSH on port {port} with the root-owned key line, and the framework reaches it "
                 "there from now on; nothing was deployed in this session (it ran over Dropbear). Deploy again to "
                 "port {port}.")
# The deploy whose pairing gave the framework its own account (person_steps.deploy_build deploys as that one then).
OWN_ACCOUNT_TEXT = ("The framework signs in to this board as its own account from now on; nothing was deployed in this "
                    "session (it was yours). Deploy again.")
NO_DOCKER_TEXT = ("The framework signs in to this board as its own account {account}, which may not use Docker, and "
                  "this package carries Docker images; nothing was uploaded. Deploy it with your own board account and "
                  "its password, or make the package without the images.")


class _BoardSession:
    """One deploy (DeploymentManager.deploy_package): the package and deploy.sh's job on a board session
    (orchestrator/remote/session.py RemoteSession), which logs in (every login checks the host key as the first one
    did), makes the private folder, uploads with resume, waits for the board (N5) and follows the installation that
    runs on the board on its own; over paramiko, or with `openssh` (the fallback without paramiko) over this
    computer's OpenSSH client. This adapter keeps the deploy's results as they were: the reasons, the device state
    and the device's output lines (its words, never in a reason)."""

    def __init__(self, manager: DeploymentManager, host: str, user: str, password: Optional[str], port: int,
                 expect_fingerprint: Optional[str], on_client: Optional[Callable[[Any], None]],
                 stop: Callable[[], bool], wait_seconds: float, on_event: Optional[Callable[[DeployEvent], None]],
                 openssh: Optional[Callable[..., Any]] = None, pairer: Optional[Callable[..., Any]] = None):
        self.manager, self.logger = manager, manager.logger
        self.pairer = pairer     # the person's pairing with their choice of a key tier (RemoteSession.pair)
        self.openssh = openssh   # the OpenSSH transport's factory (the fallback without paramiko), else paramiko
        self.host, self.user, self.password, self.port = host, user, password, port
        self.expect_fingerprint, self.on_client, self.wait_seconds = expect_fingerprint, on_client, wait_seconds
        self.lines: List[str] = []
        self.on_event = on_event or (lambda _e: None)
        self.cancel = remote_session.CancelToken(stop)
        self.session: Optional[remote_session.RemoteSession] = None
        # the board, the upload folder of this deploy (folder, package name, sha256) and whether it was removed: a
        # folder left before the installation began is recorded for the next deploy of the same package (rest_upload)
        self.device_id = ""
        self.upload: Optional[Tuple[str, str, str]] = None
        self.upload_removed = False

    def _session(self, pair: bool) -> remote_session.RemoteSession:
        """The board session of this deploy: the person's one-time password when one was given (pairing installs the
        framework key with it), else the framework key only. manager._clock, manager._sleep and manager._check_conn
        are read at each use (tests set and patch them)."""
        from orchestrator.remote.address import Endpoint
        manager = self.manager
        credentials = (remote_session.OneTimePassword(self.password, install_key=pair) if self.password else
                       remote_session.KeyOnly())
        return remote_session.RemoteSession(
            Endpoint(self.host, self.port), self.user, manager._state_dir(), credentials=credentials,
            expect_fingerprint=self.expect_fingerprint, cancel=self.cancel, clock=lambda: manager._clock(),
            sleep=lambda seconds: manager._sleep(seconds), reachable=lambda h, p: manager._check_conn(h, p),
            on_event=self.on_event, on_client=self.on_client, wait_seconds=self.wait_seconds, logger=manager.logger,
            openssh=self.openssh)

    def _live(self) -> remote_session.RemoteSession:
        """The session `deploy` opened; the steps run only inside it."""
        if self.session is None:
            raise RuntimeError("The deploy's board session is not open (deploy() opens it).")
        return self.session

    @property
    def state_after_stop(self) -> str:
        """"unknown" once deploy.sh's start command is on its way to the board, else "ok"."""
        session = self.session
        return "unknown" if session is not None and session.detached_sent else "ok"

    def result(self, success: bool, **values: Any) -> DeployResult:
        values.setdefault("output", self.lines)
        session = self.session
        resumed, waited = (session.resumed, session.waited) if session is not None else (False, 0.0)
        return DeployResult(success, resumed=resumed, waited_s=round(waited, 1), **values)

    def stopped(self) -> DeployResult:
        return self.result(False, device_state=self.state_after_stop,
                           reason=("The deploy was cancelled; deploy.sh runs on the board on its own and is never "
                                   "stopped halfway, so the device state is unknown."
                                   if self.state_after_stop == "unknown" else
                                   "The deploy was cancelled before deploy.sh ran; nothing was installed."))

    def failed(self, failure: remote_session.SessionFailure) -> DeployResult:
        """The deploy's result of a session step that could not be done, in the words the deploy has always used."""
        kind = failure.kind
        for line in failure.output:
            if kind == "private_dir":
                self.logger.error(f"[REMOTE] {line.strip()}")
            DeploymentManager._keep(self.lines, line)
        if kind in ("key_read", "not_trusted", "key_changed", "login", "needs_paramiko"):
            return self.result(False, code=failure.reason, reason=str(failure))
        if kind == "other_key":
            return self.result(False, code=failure.reason, reason=f"{failure}; nothing was deployed.")
        if kind == "wait":
            return self.result(False, code=failure.reason, device_state=failure.state,
                               reason=f"{failure}; " + ("the installation on the board may still have finished."
                                                        if failure.step == "install" else "deploy.sh did not run."))
        texts = {
            "private_dir": ("ok", "Could not create a folder on the device (its answer is in the device output)."),
            "rename": ("ok", "The package arrived, but could not be renamed on the device."),
            "upload_damaged": ("ok", "The package arrived damaged twice (its sha256 on the device differs); "
                                     "deploy.sh did not run."),
            "upload_failed": ("ok", str(failure)),
            "folder_gone": ("ok", "The board answers again, but the upload folder is gone (the board restarted); "
                                  "deploy.sh did not run. Deploy again."),
            "not_started": ("ok", "The installation could not be started on the device (its answer is in the device "
                                  "output)."),
            "cannot_follow": ("unknown", "The board answers again, but the installation cannot be followed (its answer "
                                         "is in the device output). It may have started before the connection "
                                         "dropped, so the device state is unknown."),
            "job_gone": ("unknown", "The board restarted during the installation (its upload folder is gone), so the "
                                    "device state is unknown. Deploy again."),
            "job_timeout": ("unknown", f"deploy.sh did not finish on the device within {INSTALL_TIMEOUT} s."),
            "job_lost": (failure.state, f"The installation on {self.host} could not be followed: {failure.error}"),
        }
        state, reason = texts[kind]
        return self.result(False, device_state=state, reason=reason)

    # --- the steps ---

    def deploy(self, fh, name: str, size: int, sha256: str, pair: bool) -> DeployResult:
        session = self.session = self._session(pair)
        try:
            return self._deploy(fh, name, size, sha256)
        except remote_session.Stopped:
            return self.stopped()
        except remote_session.SessionFailure as failure:
            return self.failed(failure)
        except Exception as e:  # noqa: BLE001 - a step that failed in a way no step expected
            if self.cancel.cancelled:
                return self.stopped()
            return self.result(False, device_state=self.state_after_stop, reason=f"SSH Deployment Error: {e}")
        finally:
            self.rest_upload()
            session.close()

    def rest_upload(self) -> None:
        """At the end of the deploy: an upload folder it leaves on the board before its installation began (a cancel
        after the upload, a connection given up, an error) is recorded with the board's last deploy, so the next deploy
        of the same package continues in it and any other deploy removes it at once (DESIGN round 144). A folder in
        which the installation started is never recorded: a deploy that continued there would only follow that
        installation (its start marker), so it waits for the sweep of stale folders. Never fails the deploy."""
        session = self.session
        if self.upload is None or self.upload_removed or not self.device_id or session is None \
                or session.detached_sent:
            return
        try:
            from orchestrator.runtime.device.trusted import TrustedDevices
            TrustedDevices(self.manager._state_dir()).note_upload(self.device_id, *self.upload)
        except Exception as e:  # noqa: BLE001 - bookkeeping never fails a deploy
            self.logger.debug(f"The resting upload folder was not recorded: {type(e).__name__}")

    def _upload_folder(self, session: remote_session.RemoteSession, name: str, sha256: str) -> Tuple[str, bool]:
        """The upload folder of this deploy and whether it continues in one an earlier deploy left: the resting folder
        recorded for this board when it holds the same package (name and sha256) and no installation began in it;
        else a new private folder. Before that, what earlier runs left on the board goes (board_ops.sweep_leftovers:
        the stale folders of every run, and at once the recorded resting folder of another package)."""
        resting: Dict[str, str] = {}
        if self.device_id:
            try:
                from orchestrator.runtime.device.trusted import TrustedDevices
                resting = TrustedDevices(self.manager._state_dir()).take_upload(self.device_id)
            except Exception:  # noqa: BLE001 - bookkeeping never fails a deploy: a new folder then
                resting = {}
        folder = resting.get("folder", "")
        same = bool(folder) and resting.get("package") == name and resting.get("sha256") == sha256 \
            and self._unstarted(session, folder)
        try:
            board_ops.sweep_leftovers(session.run, keep=(folder,) if same else (),
                                      ended=(folder,) if folder and not same else ())
        except remote_session.Stopped:
            raise
        except Exception as e:  # noqa: BLE001 - the sweep never fails the deploy; its own steps say what is wrong
            self.logger.debug(f"What earlier runs left on the board was not removed: {type(e).__name__}")
        if same:
            self.logger.info("Continuing in the upload folder the last deploy of this package left on the board...")
            return folder, True
        return session.private_dir(), False

    @staticmethod
    def _unstarted(session: remote_session.RemoteSession, folder: str) -> bool:
        """The folder is still on the board and no installation began in it (no start marker)."""
        try:
            if session.run(gate.script("dir-exists", folder)).status != 0:
                return False
            marker = session.run(gate.script("file-size", f"{folder}/{INSTALL_STARTED}"))
        except remote_session.Stopped:
            raise
        except Exception:  # noqa: BLE001 - a folder that cannot be looked at is not continued in
            return False
        return marker.status == 0 and marker.out.strip() == "none"

    @staticmethod
    def _arrived(session: remote_session.RemoteSession, remote: str, size: int, sha256: str) -> bool:
        """The whole package is in the folder already, with its sha256 (the upload ended before the installation)."""
        try:
            result = session.run(gate.script("file-sha256", remote), timeout=remote_session.hash_timeout(size))
        except remote_session.Stopped:
            raise
        except Exception:  # noqa: BLE001 - not known to be there: it is uploaded (and resumed) as always
            return False
        return result.status == 0 and result.out.split()[:1] == [sha256]

    def _deploy(self, fh, name: str, size: int, sha256: str) -> DeployResult:
        session = self._live()
        session.open()
        # the framework's board signer: the package is signed with it, and the root step of pairing installs its
        # public key on the board, which then runs only packages it signed. Its framework's store only; the state
        # folder's store only for a DeploymentManager without a framework, which says plainly when that cannot give it
        framework = self.manager.framework
        signer, missing = board_ops.resolve_signer(
            (lambda: board_ops.framework_signer(framework)) if framework is not None else None,
            self.manager._state_dir())
        if missing == board_ops.NO_FRAMEWORK_STORE:
            from orchestrator.remote.gate import reason_text
            self.logger.warning(f"The package cannot be signed: {reason_text(missing)}.")
        from orchestrator.Core.config_manager import framework_mode
        from orchestrator.runtime.device.trusted import record_key_tier, tier_refusal
        from orchestrator.runtime.profile import device_id_for_host_key
        mode = framework_mode(getattr(framework, "config", None))
        device_id = device_id_for_host_key(session.fingerprint) if session.fingerprint else ""
        paired = session.pair(board_ops.bundle(signer, missing=missing), mode=mode, pairer=self.pairer)
        if paired:
            record_key_tier(self.manager._state_dir(), device_id, getattr(paired, "tier", "") or
                            {"restricted": "root"}.get(str(paired), str(paired)))
            if str(paired) != "password":
                self.logger.info("Framework SSH key installed; later deployments need no password.")
            moved = getattr(paired, "endpoint", None)
            if moved is not None:   # the switch to OpenSSH: the board answers on its new sshd from now on
                return self.result(False, device_state="ok", reason=SWITCHED_TEXT.format(port=moved.port))
            if getattr(paired, "made", False):   # the framework's own account: the caller deploys again as it
                return self.result(False, device_state="ok", reason=OWN_ACCOUNT_TEXT)
        # enterprise mode refuses a board whose framework key sits on a weaker tier, at every use
        refusal = tier_refusal(self.manager._state_dir(), device_id, mode, session)
        if refusal:
            return self.result(False, device_state="ok", reason=refusal)
        # what every contact does: the clock (set only with the person's standing yes) and the framework's accounts
        from orchestrator.runtime.device import contact
        clock = contact.on_contact(session, self.manager._state_dir(), device_id, via="deploy")
        if clock is not None and clock.warning:
            self.lines.append(clock.warning)
        self.device_id = device_id
        refusal = self._probe_refusal(fh, device_id)
        if refusal:
            return self.result(False, device_state="ok", reason=refusal)
        target_dir, continued = self._upload_folder(session, name, sha256)
        self.upload = (target_dir, name, sha256)
        if self.cancel.cancelled:
            raise remote_session.Stopped()
        signature = signer.sign_stream(fh) if signer is not None else ""
        if continued and self._arrived(session, f"{target_dir}/{name}", size, sha256):
            self.logger.info("The package is on the board already (its sha256 matches); it is not uploaded again.")
        else:
            session.upload(fh, f"{target_dir}/{name}", size, sha256)
        if signature:   # next to the package: the board's install job checks it before anything is unpacked
            import hashlib
            import io
            data = signature.encode("ascii")
            session.upload(io.BytesIO(data), f"{target_dir}/{name}.sig", len(data), hashlib.sha256(data).hexdigest())
        if self.cancel.cancelled:
            return self.result(False, reason="The deploy was cancelled after the upload; deploy.sh did not run.",
                               device_state="ok")
        self.logger.info("Installing on target...")
        self.on_event(DeployEvent("installing", done=size, total=size))
        return self._install(name, target_dir)

    def _probe_refusal(self, fh, device_id: str) -> Optional[str]:
        """Why the package's NPU model cannot run on this board, by a hardware probe taken now, before anything is
        uploaded; None for a model that fits or needs no NPU. The probe only reads; its result is stored as the board's
        probe, so every later choice (the format, the quantization, the board's own llama.cpp) goes by what the board
        is today. A probe that fails stops nothing: deploy.sh looks at the board itself."""
        from orchestrator.Core.npu_fit import package_format
        if package_format(fh) not in NPU_FORMATS:
            fh.seek(0)
            return None
        from orchestrator.runtime.profile import ProfileStore
        from orchestrator.runtime.remote_probe import RemoteProbeError, probe_over_ssh, store_address
        self.logger.info("Probing the board's hardware for a model that runs on the NPU...")
        try:
            profile = probe_over_ssh(self._live()).profile
        except RemoteProbeError as e:
            self.logger.warning(f"The board's hardware could not be probed before the deploy: {said_of(e)}")
            fh.seek(0)
            return None
        if device_id:
            try:
                ProfileStore(self.manager._state_dir()).save_device(device_id, profile,
                                                                    address=store_address(self.host, self.port))
            except (OSError, ValueError) as e:
                self.logger.warning(f"The board's probe could not be stored: {said_of(e)}")
        refusal = package_refusal(fh, profile)
        fh.seek(0)   # the upload sends the file from its start
        return refusal

    def _install(self, name: str, target_dir: str) -> DeployResult:
        """Starts the installation once (RemoteSession.run_detached with _install_job: on its own, nohup, nothing
        attached to the SSH session, the marker first so it never starts twice) and waits for its exit status; after a
        network drop the session waits for the board, logs in again and keeps waiting for the same installation. Once
        the start command is on its way, the installation may run on the board even when its answer is lost: from then
        on the device state is unknown until the board says how deploy.sh ended."""
        session = self._live()
        d = shlex.quote(target_dir)
        code = session.run_detached(target_dir, DeploymentManager._install_job(name), timeout=INSTALL_TIMEOUT,
                                    poll=INSTALL_POLL)
        log = session.run(_op("install-log", f"tail -n {REMOTE_OUTPUT_LINES} {d}/{INSTALL_LOG}", target_dir,
                              str(REMOTE_OUTPUT_LINES))).out
        for line in log.splitlines():
            self.logger.info(f"[REMOTE] {line.strip()}")
            DeploymentManager._keep(self.lines, line)
        session.run(_op("dir-remove", f"rm -rf {d}", target_dir))
        self.upload_removed = True
        if code == 0:
            self.logger.info("Remote deployment successful.")
            try:
                answer = session.run(gate.script("old-sidecar")).out
            except Exception:  # noqa: BLE001 - only a look; the deploy itself succeeded
                answer = ""
            return self.result(True, exit_status=0, device_state="ok",
                               **self.manager._old_sidecar(answer, session.fingerprint))
        return self.result(False, exit_status=code, device_state="failed",
                           reason=f"deploy.sh failed on the device (exit {code}).")
