"""
Qt's enums are written with their full names (QMessageBox.StandardButton.Yes, Qt.ItemDataRole.UserRole), never with
the short names PySide6 still accepts at run time (QMessageBox.Yes, Qt.UserRole) or as numbers (256 for UserRole):
a type checker (ty, DESIGN round 140) knows only the full names, so a short one hides every check of its line. ty
does not see a short name reached through a module attribute (dialogs.QMessageBox.Yes); this scan of the source does,
asking PySide6 itself which name is an enum member. Strings and comments are not code and are left alone.
"""

import enum
import functools
import io
import re
import subprocess
import tokenize

import pytest

from conftest import REPO_ROOT

QtCore = pytest.importorskip("PySide6.QtCore")
QtGui = pytest.importorskip("PySide6.QtGui")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

USE = re.compile(r"\b(Q[A-Za-z]+|Qt)\.([A-Za-z_]\w*)\b")


@functools.lru_cache(maxsize=None)
def enums_holding(class_name: str, member: str) -> tuple:
    """The enums of the Qt class `class_name` (with its bases) that have `member`; () when it is no enum member."""
    for module in (QtWidgets, QtGui, QtCore):
        cls = getattr(module, class_name, None)
        if not isinstance(cls, type):
            continue
        if isinstance(getattr(cls, member, None), type):
            return ()   # a nested class: the enum itself (QMessageBox.StandardButton)
        return tuple(sorted({name for klass in cls.__mro__ for name, value in vars(klass).items()
                             if isinstance(value, type) and issubclass(value, enum.Enum)
                             and member in value.__members__}))
    return ()


def code_lines(text: str) -> list:
    """The file's lines with its strings and comments blanked out."""
    lines = text.split("\n")
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type not in (tokenize.STRING, tokenize.COMMENT):
            continue
        for row in range(token.start[0], token.end[0] + 1):
            line = lines[row - 1]
            start = token.start[1] if row == token.start[0] else 0
            end = token.end[1] if row == token.end[0] else len(line)
            lines[row - 1] = line[:start] + " " * (end - start) + line[end:]
    return lines


def python_files() -> list:
    listed = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    return [REPO_ROOT / name for name in listed.stdout.split() if (REPO_ROOT / name).is_file()]


def test_every_qt_enum_is_written_with_its_full_name():
    short = []
    for path in python_files():
        text = path.read_text(encoding="utf-8")
        if "Q" not in text:
            continue
        for number, line in enumerate(code_lines(text), 1):
            for use in USE.finditer(line):
                held = enums_holding(use[1], use[2])
                if held:
                    short.append(f"{path.relative_to(REPO_ROOT)}:{number}: {use[0]} -> "
                                 f"{use[1]}.{'|'.join(held)}.{use[2]}")
    assert short == [], "write Qt's enums with their full names:\n" + "\n".join(short)


def test_the_scan_finds_a_short_name_and_passes_the_full_one():
    assert enums_holding("QMessageBox", "Yes") == ("StandardButton",)
    assert enums_holding("Qt", "UserRole") == ("ItemDataRole",)
    assert enums_holding("QTableWidget", "NoEditTriggers") == ("EditTrigger",), "an enum of a base class counts"
    assert enums_holding("QMessageBox", "StandardButton") == ()
    assert enums_holding("QMessageBox", "question") == ()
    blanked = code_lines('x = "QMessageBox.Yes"  # Qt.UserRole\ny = QMessageBox.Yes\n')
    assert [use[0] for line in blanked for use in USE.finditer(line)] == ["QMessageBox.Yes"]


def test_no_item_role_is_written_as_a_number():
    numbered = re.compile(r"\.(?:set)?[dD]ata\((?:[^()]*,\s*)?(?:256|0x0100)\b")
    found = [f"{path.relative_to(REPO_ROOT)}:{number}"
             for path in python_files() if "orchestrator/gui" in path.as_posix() or path.parent.name == "tests"
             for number, line in enumerate(code_lines(path.read_text(encoding="utf-8")), 1)
             if numbered.search(line)]
    assert found == [], "write Qt.ItemDataRole.UserRole, not its number: " + ", ".join(found)
