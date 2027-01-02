"""The shell scripts' tests run with a PATH of their own; a wrapper that is first on the caller's PATH and runs the next
program of its name works there as on the computer (system_tools.py)."""

import os
import subprocess
from pathlib import Path

import pytest

from system_tools import link_tools, programs, write_program

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the shell scripts run on Linux and macOS")

# As ccache, a version manager's shim or a guard around rm: it runs the next program of its name on the PATH
WRAPPER = """#!/bin/sh
name=${0##*/} own=${0%/*} past=
IFS=:
for folder in $PATH; do
  [ -n "$past" ] && [ -x "$folder/$name" ] && { echo wrapped; exec "$folder/$name" "$@"; }
  [ "$folder" = "$own" ] && past=1
done
echo "$name: command not found" >&2
exit 127
"""


@pytest.fixture
def wrapped(tmp_path, monkeypatch) -> Path:
    first, second = tmp_path / "first", tmp_path / "second"
    for folder, text in ((first, WRAPPER), (second, "#!/bin/sh\necho real\n")):
        folder.mkdir()
        (folder / "tool").write_text(text)
        (folder / "tool").chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, (first, second, second))))
    return tmp_path


def test_a_wrapper_finds_the_program_it_wraps(wrapped):
    path = link_tools(wrapped / "bin", ("tool", "missing"))
    run = subprocess.run(["/bin/sh", "-c", "tool"], env={"PATH": path}, capture_output=True, text=True, timeout=30)
    assert (run.returncode, run.stdout) == (0, "wrapped\nreal\n"), run.stderr
    assert not (wrapped / "bin" / "missing").exists()


def test_every_program_comes_once_and_a_fake_stays(wrapped):
    assert programs("tool") == [wrapped / "first" / "tool", wrapped / "second" / "tool"]
    fake = wrapped / "bin" / "tool"
    fake.parent.mkdir()
    fake.write_text("a fake")
    assert link_tools(fake.parent, ("tool",)) == str(fake.parent) and fake.read_text() == "a fake"


def test_a_fake_written_in_place_of_a_link_leaves_the_program_alone(wrapped):
    link_tools(wrapped / "bin", ("tool",))
    write_program(wrapped / "bin" / "tool", "#!/bin/sh\necho fake\n")
    assert (wrapped / "first" / "tool").read_text() == WRAPPER
    run = subprocess.run([str(wrapped / "bin" / "tool")], capture_output=True, text=True, timeout=30)
    assert run.stdout == "fake\n"
