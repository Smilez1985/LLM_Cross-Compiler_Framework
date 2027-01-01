"""Rockchip's RKLLM runtime, delivered to the board together with the model (DESIGN round 175).

Four things of Rockchip's carry similar names and are kept apart here and everywhere else: RKLLM-Toolkit converts a
language model on the build computer, the RKLLM runtime (librkllmrt) runs it on the board's NPU; RKNN-Toolkit2 and the
RKNN runtime (librknnrt) are the same pair for vision and audio models. This module is about the RKLLM runtime only.

A package with a `.rkllm` model carries the runtime of the model's own line, pinned below by commit, size and sha256.
Its licence allows passing the unchanged library on together with the licence text (unlike librknnrt's, which the board
fetches itself), so both go into the package. The library is downloaded when the first package needs it and kept in
the person's state folder: later packages, offline ones too, use that copy after checking it again.

deploy.sh installs it into a folder of its own beside the models, one folder per version. The board's own library
folders are never written, so a 1.x and a 2.x model run side by side, each program with the runtime it is started with.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

from orchestrator.Core.rkllm_models import LIBRARY, RUNTIME_FOLDER, RUNTIME_KEY, RkllmModel
from orchestrator.Core.rkllm_models import deploy_sh_lines as board_check_lines
from orchestrator.utils.said import say

REPOSITORY = "https://raw.githubusercontent.com/airockchip/rknn-llm"
LICENCE = "LICENSE"
LICENCE_SIZE = 3310
LICENCE_SHA256 = "8d670a646eb8cf28fb7c63a5c9126c224a3a3f8124b00a3b9184df9a2ed298b8"
# The loader every 64-bit ARM program with glibc starts through: without it the library cannot be loaded at all.
LOADER = "/lib/ld-linux-aarch64.so.1"


class RuntimeOffline(ValueError):
    """The runtime is not on this computer yet, and offline mode keeps it from being downloaded."""


@dataclass(frozen=True)
class PinnedRuntime:
    """One released librkllmrt.so for 64-bit ARM Linux, named by the commit of its release."""
    version: str
    commit: str
    size: int
    sha256: str

    @property
    def library_url(self) -> str:
        return f"{REPOSITORY}/{self.commit}/rkllm-runtime/Linux/librkllm_api/aarch64/{LIBRARY}"

    @property
    def licence_url(self) -> str:
        return f"{REPOSITORY}/{self.commit}/{LICENCE}"

    def folder(self, state_dir: Any) -> Path:
        """Where this computer keeps its verified copy."""
        return Path(state_dir) / "vendor-runtimes" / "rkllm" / self.version


# The line of a model -> the newest runtime of that line. The versions are the ones the Rockchip target converts with
# (targets/Rockchip/target.yml, sdk); a test holds the two together.
RUNTIMES = {
    "1.x": PinnedRuntime("1.3.1", "f7390530443bf84f0394255a449d7cbe81e69d1c", 7674816,
                         "f25e9b099db08aaacd0a3ac62b4697d3951d6ae61ae41ea09f6702cfa89eb32c"),
    "2.x": PinnedRuntime("2.0.0", "fb810a5e1233222602a9e54611b9897cfb98de5b", 5070800,
                         "44cb7e2b8b426601446eae183629c01a25d975bf0d64b587370b931c676d2aa1"),
}


def for_model(model: Optional[RkllmModel]) -> Optional[PinnedRuntime]:
    """The runtime a package brings for `model`; None for no RKLLM model and for one of an unknown line."""
    return RUNTIMES.get(str(model.line)) if model is not None else None


def for_toolkit(version: Any) -> Optional[PinnedRuntime]:
    """The runtime a package brings for a model converted with this version of RKLLM-Toolkit, or None."""
    return next((r for r in RUNTIMES.values() if r.version == str(version or "")), None)


def _kept(path: Path, size: int, sha256: str) -> bool:
    from orchestrator.utils.helpers import sha256_file
    try:
        return path.stat().st_size == size and sha256_file(path) == sha256
    except OSError:
        return False


def fetch(runtime: PinnedRuntime, state_dir: Any, *, offline: bool = False, stop: Any = None,
          downloader: Any = None) -> Path:
    """The folder with `runtime`'s library and licence text, downloaded into the person's state folder unless verified
    copies are there. RuntimeOffline when offline mode forbids the download, else the download's own errors
    (utils/download.py; a set `stop` ends it with DownloadStopped)."""
    folder = runtime.folder(state_dir)
    files = ((runtime.licence_url, folder / LICENCE, LICENCE_SIZE, LICENCE_SHA256),
             (runtime.library_url, folder / LIBRARY, runtime.size, runtime.sha256))
    missing = [entry for entry in files if not _kept(*entry[1:])]
    if missing and offline:
        raise RuntimeOffline(say("core.rkllm.offline", version=runtime.version))
    if missing and downloader is None:
        from orchestrator.utils.download import PinnedDownloader
        downloader = PinnedDownloader()
    for url, path, size, sha256 in missing:
        downloader.fetch(url, path, size, sha256, stop=stop)
    return folder


def deploy_sh_lines(model: RkllmModel) -> List[str]:
    """The lines of deploy.sh before the model is installed. With a runtime in the package (`model.runtime`) a 64-bit
    board gets it in its own folder beside the models, only when the copy there is not the same already; the runtimes
    of the board are left alone. A board that cannot load it, a person who names another library (RKLLM_RUNTIME) and a
    package without a runtime get the look at the board's own libraries (Core/rkllm_models.py)."""
    check = board_check_lines(model)
    runtime = for_toolkit(model.runtime)
    if runtime is None:
        return ["rkllm_own=''", *check]
    packed = f"{RUNTIME_FOLDER}/{runtime.version}"
    return [
        "rkllm_own=''",
        f'if [ -z "${{RKLLM_RUNTIME:-}}" ] && [ -e {LOADER} ]; then',
        f'  rkllm_own="${{MODEL_DIR:-$HOME/models}}/rkllm-runtime-{runtime.version}"',
        "else",
        *(f"  {line}" for line in check),
        "fi",
        'if [ -n "$rkllm_own" ]; then',
        f"  have=$(sha256sum \"$rkllm_own/{LIBRARY}\" 2>/dev/null | cut -d ' ' -f 1)",
        f'  if [ "$have" = "{runtime.sha256}" ]; then',
        f'    echo "RKLLM runtime {runtime.version} already in place (same sha256): $rkllm_own"',
        "  else",
        '    (umask 022',
        '     mkdir -p "$rkllm_own"',
        f'     cp {packed}/{LICENCE} "$rkllm_own/{LICENCE}"',
        f'     cp {packed}/{LIBRARY} "$rkllm_own/{LIBRARY}.llmcf-part"',
        f'     chmod 644 "$rkllm_own/{LICENCE}" "$rkllm_own/{LIBRARY}.llmcf-part"',
        f'     mv -f "$rkllm_own/{LIBRARY}.llmcf-part" "$rkllm_own/{LIBRARY}")',
        f'    echo "RKLLM runtime {runtime.version} installed: $rkllm_own (the runtimes this board had stay as they '
        'are)"',
        "  fi",
        f"  missing=$(ldd \"$rkllm_own/{LIBRARY}\" 2>/dev/null | "
        "sed -n 's/^[[:space:]]*\\([^ ]*\\) => not found.*$/\\1/p' | tr '\\n' ' ')",
        '  [ -z "$missing" ] || echo "Note: the RKLLM runtime needs libraries this board does not have: $missing"',
        "fi",
    ]


def run_hint_lines(model: RkllmModel, quoted: str) -> List[str]:
    """The lines of deploy.sh that say how the installed model (`quoted`: its shell-quoted name) is run."""
    needs = f"an RKLLM runtime {model.line}" if model.line else "the RKLLM runtime"
    return [
        'if [ -n "$rkllm_own" ]; then',
        f"  echo 'Run it with a program made for {needs} (rkllm_server_demo, RKLLama). Started like this, the program "
        "uses the runtime of this package, and no other program does:'",
        f'  echo "  LD_LIBRARY_PATH=$rkllm_own PROGRAM $MODEL_DIR/"{quoted}',
        "else",
        f"  echo 'Run it with {needs} (librkllmrt, rkllm_server_demo or RKLLama) on a board with an RK3588, RK3576, "
        "RK3562 or RV1126B.'",
        "fi",
    ]


__all__ = ["LICENCE", "LICENCE_SHA256", "LICENCE_SIZE", "LIBRARY", "LOADER", "PinnedRuntime", "RUNTIMES", "RUNTIME_KEY",
           "RuntimeOffline", "deploy_sh_lines", "fetch", "for_model", "for_toolkit", "run_hint_lines"]
