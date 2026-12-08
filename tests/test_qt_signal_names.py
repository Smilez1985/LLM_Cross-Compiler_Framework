"""
No window or dialog of the GUI hides one of Qt's signals under an attribute of the same name (DESIGN round 140: the
type checker found ClaimQuestionDialog and ExpertDialog keeping their accepted entry in `self.accepted`, the name of
QDialog's signal; anything connecting to `dialog.accepted` then got a tuple or None instead of the signal).

Every class of orchestrator/gui that derives from QObject is read for assignments `self.<name> = ...`; none may name
a signal the class inherits from Qt.
"""

import ast
import importlib
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, Signal  # noqa: E402

from conftest import REPO_ROOT  # noqa: E402

GUI = REPO_ROOT / "orchestrator" / "gui"


def _assigned(cls_node: ast.ClassDef):
    """(name, line) of every `self.<name> = ...` (also annotated, and in tuple targets) in the class's methods."""
    for node in ast.walk(cls_node):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            for part in (target.elts if isinstance(target, ast.Tuple) else [target]):
                if isinstance(part, ast.Attribute) and isinstance(part.value, ast.Name) and part.value.id == "self":
                    yield part.attr, part.lineno


def _qt_signal(cls: type, name: str) -> bool:
    """`name` is a signal `cls` inherits from a Qt class (not one the framework declares itself)."""
    for base in cls.__mro__:
        if name in vars(base):
            return base.__module__.startswith("PySide6") and isinstance(vars(base)[name], Signal)
    return False


def _hidden_signals():
    found = []
    for path in sorted(GUI.rglob("*.py")):
        module_name = ".".join(path.relative_to(REPO_ROOT).with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
        if not classes:
            continue
        module = importlib.import_module(module_name)
        for node in classes:
            cls = getattr(module, node.name, None)
            if not isinstance(cls, type) or not issubclass(cls, QObject):
                continue
            for name, line in _assigned(node):
                if _qt_signal(cls, name):
                    found.append(f"{Path(path).relative_to(REPO_ROOT)}:{line} {node.name}.{name}")
    return found


def test_no_gui_class_hides_a_qt_signal_under_an_attribute(qapp):
    assert _hidden_signals() == []


def test_the_rule_sees_a_hidden_signal():
    from PySide6.QtWidgets import QDialog
    assert _qt_signal(QDialog, "accepted") and _qt_signal(QDialog, "finished")
    assert not _qt_signal(QDialog, "accepted_entry")
    tree = ast.parse("class D:\n    def f(self):\n        self.accepted, self.x = None, 1\n")
    cls = tree.body[0]
    assert isinstance(cls, ast.ClassDef)
    assert [name for name, _ in _assigned(cls)] == ["accepted", "x"]
