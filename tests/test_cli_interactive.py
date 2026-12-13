"""
The command line's one check whether a person can answer a question (orchestrator/cli.py _interactive; DESIGN, No
dead code and no second system: the two definitions of 2026-11-28 merged on the maintainer's yes of 2026-11-29). A
standard input that is gone, closed or replaced asks nothing; every question of the command line goes through it, so
a test that sets it reaches them all.
"""

import ast
import sys
from types import SimpleNamespace

from conftest import REPO_ROOT

from orchestrator import cli

CLI = REPO_ROOT / "orchestrator" / "cli.py"


def test_a_terminal_counts_and_nothing_else(monkeypatch):
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    assert cli._interactive() is True
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: 1))
    assert cli._interactive() is True, "a stand-in's answer is made a plain bool"
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: False))
    assert cli._interactive() is False
    monkeypatch.setattr(sys, "stdin", None)
    assert cli._interactive() is False

    def closed():
        raise ValueError("I/O operation on closed file")
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=closed))
    assert cli._interactive() is False
    monkeypatch.setattr(sys, "stdin", object())
    assert cli._interactive() is False


def test_the_command_line_has_one_check():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    defined = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_interactive"]
    assert len(defined) == 1, defined
    direct = [n.lineno for n in ast.walk(tree)
              if isinstance(n, ast.Attribute) and n.attr == "isatty" and isinstance(n.value, ast.Attribute)
              and n.value.attr == "stdin"]
    check = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_interactive")
    assert check.end_lineno is not None
    assert all(check.lineno <= line <= check.end_lineno for line in direct), \
        f"standard input is asked directly at {direct}: use _interactive()"
