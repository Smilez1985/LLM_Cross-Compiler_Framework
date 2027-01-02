"""The computer's own programs in a PATH of a test's own (the tests of the shell scripts, where everything else is a
fake or missing on purpose).

The program found first on the caller's PATH may be a wrapper that runs the next one of its name on the PATH (a guard
around rm, ccache, a version manager's shim). A PATH that holds only the first one breaks every such wrapper: the script
under test then fails with "command not found" on a computer where the program works. So every program of the name comes
along, in the caller's order, and a wrapper keeps doing its work in the test too."""

import os
import shutil
from pathlib import Path
from typing import Iterable, List


def programs(name: str) -> List[Path]:
    """Every program `name` on the caller's PATH, in its order, each file once."""
    found: List[Path] = []
    seen = set()
    for folder in os.environ.get("PATH", os.defpath).split(os.pathsep):
        program = shutil.which(name, path=folder) if folder else None
        if program and os.path.realpath(program) not in seen:
            seen.add(os.path.realpath(program))
            found.append(Path(program))
    return found


def link_tools(folder: Path, names: Iterable[str]) -> str:
    """Links the programs `names` into `folder`, the next one of a name into a folder beside it, and gives the PATH of
    these folders. A name that `folder` has already (a fake) is left alone, one the computer does not have is missing."""
    folder.mkdir(parents=True, exist_ok=True)
    path = [folder]
    for name in names:
        if (folder / name).exists():
            continue
        for number, program in enumerate(programs(name)):
            if number == len(path):
                path.append(folder.with_name(f"{folder.name}-next-{number}"))
                path[-1].mkdir(exist_ok=True)
            (path[number] / name).symlink_to(program)
    return os.pathsep.join(map(str, path))


def write_program(path: Path, text: str) -> None:
    """Writes the fake program `path`. A link of `link_tools` in its place goes first: writing through it would replace
    the computer's own program."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        path.unlink()
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
