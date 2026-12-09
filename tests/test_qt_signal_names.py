"""
No window or dialog of the GUI hides one of Qt's signals or methods under an attribute of the same name (DESIGN round
140: the type checker found ClaimQuestionDialog and ExpertDialog keeping their accepted entry in `self.accepted`, the
name of QDialog's signal; anything connecting to `dialog.accepted` then got a tuple or None instead of the signal).

Methods count the same (DESIGN round 140, step 4b): Qt calls some of them itself, QObject.event() for every event
delivered to an object, QObject.thread() when an object moves between threads; QDialog.result() is the dialog's code
and QWidget.window() its top-level window. `self.thread = ...` or a signal `event = Signal(...)` makes the name
something else for every caller, Qt's own included.

Every class of orchestrator/gui that derives from QObject is read for assignments `self.<name> = ...` and for names
it sets in its own body (signals among them); none may name a signal or a method the class inherits from Qt. A
signal declared again under a Qt signal's name counts too (DESIGN round 140): the workers' own `finished = Signal(...)`
hid QThread.finished, the end of the thread itself, so `worker.finished.connect(...)` got the worker's result signal
instead, with other arguments; each worker's result signal now has a name of its own (`scanned`, `deployed`, ...).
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


def _qt_signal(cls: type, name: str, *, own: bool = False) -> bool:
    """`name` is a signal `cls` inherits from a Qt class (not one the framework declares itself; `own`: the class's
    own body sets the name, so the search starts at its bases)."""
    for base in cls.__mro__[1:] if own else cls.__mro__:
        if name in vars(base):
            return base.__module__.startswith("PySide6") and isinstance(vars(base)[name], Signal)
    return False


def _class_level(cls_node: ast.ClassDef):
    """(name, line) of every name the class body itself sets (`name = ...`, a signal among them)."""
    for node in cls_node.body:
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, ast.AnnAssign) else []
        for target in targets:
            for part in (target.elts if isinstance(target, ast.Tuple) else [target]):
                if isinstance(part, ast.Name):
                    yield part.id, part.lineno


def _qt_method(cls: type, name: str, *, own: bool = False) -> bool:
    """`name` is a method `cls` inherits from a Qt class (`own`: the class's own body sets the name, so the search
    starts at its bases)."""
    if name.startswith("__"):
        return False
    for base in cls.__mro__[1:] if own else cls.__mro__:
        if name in vars(base):
            value = vars(base)[name]
            return base.__module__.startswith("PySide6") and callable(value) and not isinstance(value, Signal)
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
                if _qt_signal(cls, name) or _qt_method(cls, name):
                    found.append(f"{Path(path).relative_to(REPO_ROOT)}:{line} {node.name}.{name}")
            for name, line in _class_level(node):
                if _qt_signal(cls, name, own=True) or _qt_method(cls, name, own=True):
                    found.append(f"{Path(path).relative_to(REPO_ROOT)}:{line} {node.name}.{name}")
    return found


def test_no_gui_class_hides_a_qt_signal_or_method_under_an_attribute(qapp):
    assert _hidden_signals() == []


def test_the_rule_sees_a_hidden_signal():
    from PySide6.QtWidgets import QDialog
    assert _qt_signal(QDialog, "accepted") and _qt_signal(QDialog, "finished")
    assert not _qt_signal(QDialog, "accepted_entry")
    from PySide6.QtCore import QThread

    class Worker(QThread):
        finished = Signal(bool, str)   # declared again: hides the end of the thread
        scanned = Signal(bool, str)
    assert _qt_signal(Worker, "finished", own=True) and not _qt_signal(Worker, "finished")
    assert not _qt_signal(Worker, "scanned", own=True)
    tree = ast.parse("class D:\n    def f(self):\n        self.accepted, self.x = None, 1\n")
    cls = tree.body[0]
    assert isinstance(cls, ast.ClassDef)
    assert [name for name, _ in _assigned(cls)] == ["accepted", "x"]


def test_the_rule_sees_a_hidden_method():
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QDialog
    assert _qt_method(QDialog, "result") and _qt_method(QDialog, "thread") and _qt_method(QDialog, "window")
    assert not _qt_method(QDialog, "finished") and not _qt_method(QDialog, "run_result")
    assert not _qt_method(QThread, "finished", own=True)   # a signal declared again under a Qt signal's name
    tree = ast.parse("class D:\n    event = 1\n    other: int = 2\n    def f(self):\n        pass\n")
    cls = tree.body[0]
    assert isinstance(cls, ast.ClassDef)
    assert [name for name, _ in _class_level(cls)] == ["event", "other"]


def test_the_qt_methods_stay_callable_on_the_classes_that_hid_them(qapp):
    from PySide6.QtCore import QThread

    from orchestrator.gui.chat_panel.agent_chat import _Bridge
    from orchestrator.gui.model_compare import ModelCompareDialog
    bridge = _Bridge()
    assert isinstance(bridge.thread(), QThread) and hasattr(bridge, "agent_event")
    dialog = ModelCompareDialog(None, [], lang="en", compare=lambda base, models: {})
    try:
        assert dialog.result() == 0 and dialog.report is None
    finally:
        dialog.close()
