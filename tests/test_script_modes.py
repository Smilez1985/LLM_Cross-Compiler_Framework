"""A script that a person starts as './name.sh' is executable in git: a checkout on Linux takes the mode from there."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# './install.sh' and 'sudo ./scripts/uninstall.sh', not 'bash ./x.sh', which needs no mode
STARTED = re.compile(r"(?<![\w./])(bash |sh )?\./((?:[\w-]+/)*[\w-]+\.sh)\b")


def modes():
    if not shutil.which("git"):
        pytest.skip("needs git")
    listed = subprocess.run(["git", "ls-files", "-s", "-z"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if listed.returncode != 0 or not listed.stdout:
        pytest.skip("not a git checkout")
    found = {}
    for entry in listed.stdout.rstrip("\0").split("\0"):
        info, _, path = entry.partition("\t")
        found[path] = info.split()[0]
    return found


def test_every_script_the_texts_start_directly_is_executable_in_git():
    tracked = modes()
    texts = [path for path in tracked
             if path.endswith((".md", ".sh")) and not path.startswith(("CHANGELOG", "targets/"))]
    started = set()
    for path in texts:
        for shell, script in STARTED.findall((ROOT / path).read_text(encoding="utf-8")):
            if not shell and script in tracked:
                started.add(script)
    assert {"install.sh", "preload.sh", "scripts/uninstall.sh"} <= started
    assert sorted(script for script in started if tracked[script] != "100755") == []
