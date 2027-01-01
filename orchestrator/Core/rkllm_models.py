"""Which RKLLM runtime a `.rkllm` model needs, and whether a board has it (DESIGN round 175).

A model runs only with a runtime of its own major version: the runtime of 2.0.0 loads no model of a 1.x toolkit and
the other way round. The major version stands in the first eight bytes of the file (the magic, then a little-endian
number: 3 for 1.x, 4 for 2.x; docs/recherche/RKLLM_Versions.md), so it is known for the framework's own builds and for
files of others. Rockchip does not document the number: an unknown one is reported as unknown, never guessed.

The same rule runs in three places, as Docker's does (Core/docker_offer.py): a build is refused before it is packaged
and a package before anything is uploaded when the board's stored probe names a runtime of the other line
(Core/npu_fit.py), and deploy.sh looks at the board's libraries itself before it installs the model (deploy_sh_lines, so
a package carried to an air-gapped board is checked too). None of them stops a package that brings the runtime of the
model's line itself (Core/rkllm_runtime.py). A board whose runtime is not known is not refused: a program
such as RKLLama brings its own library, in a folder nobody else knows.
"""

from __future__ import annotations

import struct
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import IO, Any, List, Optional, Union

from orchestrator.utils.said import say

SUFFIX = ".rkllm"
MAGIC = b"\xda\xee\xb3\x36"
HEAD_BYTES = 8
LINES = {3: "1.x", 4: "2.x"}   # the number behind the magic: the line of the toolkit that made the file
RUNTIME_KEY = "RKLLM_RUNTIME_VERSION"
LIBRARY = "librkllmrt.so"
RUNTIME_FOLDER = "runtime/rkllm"   # in a package: this folder, then the version, then the library and its licence
# Where a board's loader finds the library, in its order (the probe looks in the same folders: scripts/hardware_probe).
LIBRARY_FOLDERS = ("/usr/local/lib", "/usr/local/lib/aarch64-linux-gnu", "/lib/aarch64-linux-gnu",
                   "/usr/lib/aarch64-linux-gnu", "/lib/arm-linux-gnueabihf", "/usr/lib/arm-linux-gnueabihf",
                   "/lib64", "/usr/lib64", "/lib", "/usr/lib", "/vendor/lib64", "/system/lib64")


class NotRkllm(ValueError):
    """A file that ends in .rkllm and is no RKLLM model; the message says so for the person."""


@dataclass(frozen=True)
class RkllmModel:
    """One `.rkllm` file: its name, the number in its head, the line of the runtime it needs ("1.x", "2.x"; None for a
    number nobody here knows), and the version of the runtime its package brings (None: none)."""
    name: str
    number: int
    line: Optional[str]
    runtime: Optional[str] = None


def is_rkllm(name: Any) -> bool:
    return str(name).lower().endswith(SUFFIX)


def read_model(stream: IO[bytes], name: str) -> RkllmModel:
    """The model whose file `stream` starts; NotRkllm when it does not start like one."""
    head = stream.read(HEAD_BYTES)
    if len(head) < HEAD_BYTES or not head.startswith(MAGIC):
        raise NotRkllm(say("core.rkllm.no_model", name=name))
    (number,) = struct.unpack("<I", head[len(MAGIC):])
    return RkllmModel(name, number, LINES.get(number))


def file_model(path: Path) -> Optional[RkllmModel]:
    """The RKLLM model in a file; None for a file of another kind. NotRkllm, OSError."""
    if not is_rkllm(path):
        return None
    with open(path, "rb") as f:
        return read_model(f, Path(path).name)


def _packed_runtime(names: List[str]) -> Optional[str]:
    """The version of the runtime a package with these files brings (Core/rkllm_runtime.py), or None."""
    for name in names:
        parts = name.split("/")
        if len(parts) == 4 and "/".join(parts[:2]) == RUNTIME_FOLDER and parts[3] == LIBRARY:
            return parts[2]
    return None


def package_model(package: Union[Path, IO[bytes]]) -> Optional[RkllmModel]:
    """The RKLLM model a deployment package installs on the board: the model file at its top level. None for a package
    without one, with Docker images (the model then runs in the container's own runtime) or that cannot be read (its
    deploy says that on its own). NotRkllm for a file that is no RKLLM model."""
    try:
        with zipfile.ZipFile(package) as zf:
            names = zf.namelist()
            models = [n for n in names if "/" not in n and is_rkllm(n)]
            if len(models) != 1 or any(n.startswith("images/") for n in names):
                return None
            with zf.open(models[0]) as f:
                return replace(read_model(f, models[0]), runtime=_packed_runtime(names))
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return None


def line_of(version: Any) -> Optional[str]:
    """The line of a runtime's version ("1.3.1": "1.x"); None for no version."""
    major = str(version or "").split(".", 1)[0]
    return f"{int(major)}.x" if major.isdecimal() and major.isascii() else None


def runtime_refusal(model: RkllmModel, runtime: Any) -> Optional[str]:
    """Why `model` may not go to a board with the runtime version its probe names, or None: the lines are the same, or
    one of the two is not known, or the package brings the runtime the model needs."""
    have = line_of(runtime)
    if model.line is None or have is None or have == model.line or line_of(model.runtime) == model.line:
        return None
    return say("core.rkllm.other_line", name=model.name, line=model.line, runtime=str(runtime))


def deploy_sh_lines(model: RkllmModel) -> List[str]:
    """The lines of deploy.sh that look at the board's own runtimes before the model is installed. With a runtime of
    the other line and none that fits, deploy.sh stops and changes nothing; with no runtime, or one whose version
    cannot be read (1.0.x names none), it goes on and says so. RKLLM_RUNTIME names a library in another folder."""
    if model.line is None:
        return [f"echo 'Note: the RKLLM version of this model is not known (number {model.number}); whether the "
                "runtime of this board can load it was not checked.'"]
    places = " ".join(f"{folder}/{LIBRARY}" for folder in LIBRARY_FOLDERS)
    return [
        "rkllm_fits='' rkllm_other='' rkllm_unknown=''",
        f'for lib in "${{RKLLM_RUNTIME:-}}" {places}; do',
        '  [ -f "$lib" ] || continue',
        "  have=$(tr -c ' -~' '\\n' < \"$lib\" | sed -n "
        "'s/^.*RKLLM SDK (version: \\([0-9][0-9.]*\\).*$/\\1/p' | head -n 1)",
        '  case "$have" in',
        f"    {model.line[:-1]}*) rkllm_fits=\"$have, $lib\"; break ;;",
        "    '') rkllm_unknown=\"$lib\" ;;",
        '    *) rkllm_other="$have, $lib" ;;',
        "  esac",
        "done",
        'if [ -n "$rkllm_fits" ]; then',
        '  echo "RKLLM runtime of this board: $rkllm_fits"',
        'elif [ -n "$rkllm_unknown" ]; then',
        f'  echo "Note: this model needs an RKLLM runtime {model.line}; the version of $rkllm_unknown cannot be read."',
        'elif [ -n "$rkllm_other" ]; then',
        f'  echo "This model needs an RKLLM runtime {model.line}, and this board has $rkllm_other, which cannot load '
        'it. Nothing was changed." >&2',
        f"  echo 'Build the model again with the toolkit of the runtime this board has, or name a runtime "
        f"{model.line} in another folder: RKLLM_RUNTIME=/folder/{LIBRARY} sh deploy.sh' >&2",
        "  exit 1",
        "else",
        f"  echo 'Note: this model needs an RKLLM runtime {model.line}; none was found in the library folders of this "
        "board.'",
        "fi",
    ]


__all__ = ["HEAD_BYTES", "LIBRARY", "LIBRARY_FOLDERS", "LINES", "MAGIC", "NotRkllm", "RUNTIME_FOLDER", "RUNTIME_KEY",
           "RkllmModel", "deploy_sh_lines", "file_model", "is_rkllm", "line_of", "package_model", "read_model",
           "runtime_refusal"]
