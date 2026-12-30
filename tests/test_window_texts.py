#!/usr/bin/env python3
"""
Every text of a window comes from the language tables (DESIGN, decision round 170), so it is there in English and in
German: no window hands a sentence written in the code to a widget or a message box, and every key a window asks for has
a text. What stays as written is named here with its reason.
"""

import ast
import re
from pathlib import Path

import pytest

from orchestrator.utils.localization import text_tables

GUI = Path(__file__).resolve().parents[1] / "orchestrator" / "gui"

# The calls that put a text in front of the person (Qt's setters, widgets and dialogs, and the windows' own helpers).
SHOWS = frozenset("""
setText setWindowTitle setToolTip setPlaceholderText setTitle setAccessibleName setAccessibleDescription setStatusTip
setLabelText addAction addMenu addButton addRow addTab addItem addItems insertItem setItemText addToolBar
setHorizontalHeaderLabels setVerticalHeaderLabels setHeaderLabels setTabText setTabToolTip showMessage
setInformativeText setDetailedText setPlainText appendPlainText setSuffix setPrefix setSpecialValueText setHtml
setWhatsThis setButtonText QLabel QPushButton QCheckBox QRadioButton QGroupBox QAction QToolBar QDockWidget QMenu
QTableWidgetItem QListWidgetItem QTreeWidgetItem QToolButton QMessageBox QProgressDialog plain_label plain_box
button_text plain_tooltip ask EmptyState warning information critical question about getText getItem getInt
getOpenFileName getOpenFileNames getSaveFileName getExistingDirectory notify _warn _box emit
""".split())
# Two words, or one that starts a sentence: a person's text. File names, addresses, ids and object names are neither.
PROSE = re.compile(r"[A-Za-z]{2,}[^A-Za-z{}/._-]*\s+[^A-Za-z{}/]*[A-Za-z]{2,}"
                   r"|(?:^|[^A-Za-z./_-])[A-Z][a-z]{2,}(?![A-Za-z_./-])")
# The same words in every language, or a window that shows both languages at once.
STAYS = {
    "boards_window.py": ("llmcf-preload-packages-*.tar.gz (*.tar.gz)",),                      # a file's name
    "community_hub.py": ("Community Hub",),                                                    # a product name
    "dialogs.py": ("Language Selection / Sprachauswahl", "Please select your language:\nBitte wählen Sie Ihre Sprache:",
                   "English", "Deutsch"),                                                      # both languages at once
    "main_window.py": ("LLM Cross-Compiler Framework v{} (Enterprise)", "LLM Cross-Compiler Framework"),
    "wizards.py": ("Ditto",),
}


def _called(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")


def _written(node: ast.AST):
    """(line, text) of every text written in an argument; a call inside it brings its own."""
    if isinstance(node, (ast.Call, ast.Lambda, ast.Subscript, ast.Compare)):
        return
    if isinstance(node, ast.JoinedStr):
        yield node.lineno, "".join(str(v.value) if isinstance(v, ast.Constant) else "{}" for v in node.values)
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            yield node.lineno, node.value
    elif isinstance(node, ast.IfExp):
        yield from _written(node.body)
        yield from _written(node.orelse)
    elif isinstance(node, (ast.ListComp, ast.GeneratorExp)):
        yield from _written(node.elt)
    else:
        for child in ast.iter_child_nodes(node):
            yield from _written(child)


def written_texts(source: str):
    """(line, call, text) of every person's text in `source` that is written in the code."""
    for call in ast.walk(ast.parse(source)):
        if not isinstance(call, ast.Call) or _called(call) not in SHOWS:
            continue
        if re.search(r"\blog(ger)?\b|logging", ast.unparse(call.func)):
            continue
        for argument in [*call.args, *(k.value for k in call.keywords)]:
            for line, text in _written(argument):
                if PROSE.search(re.sub(r"<[^<>]*>", "", text)):   # markup is no text of its own
                    yield line, _called(call), text


FILES = sorted(GUI.rglob("*.py"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(GUI)))
def test_a_window_takes_its_texts_from_the_tables(path):
    stays = STAYS.get(path.name, ())
    found = [f"{path.name}:{line} {call}: {text!r}" for line, call, text in
             written_texts(path.read_text(encoding="utf-8")) if text not in stays]
    assert not found, "put the text into an l10n module and show it with ui_text:\n" + "\n".join(found)


def test_what_stays_is_still_there():
    for name, texts in STAYS.items():
        (path,) = [p for p in FILES if p.name == name]
        there = {text for _line, _call, text in written_texts(path.read_text(encoding="utf-8"))}
        assert set(texts) <= there, f"{name}: no longer written: {set(texts) - there}"


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(GUI)))
def test_every_key_a_window_names_has_a_text(path):
    english, german = text_tables()["en"], text_tables()["de"]
    missing = []
    for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(call, ast.Call) and _called(call) in ("ui_text", "tr") and call.args \
                and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
            key = call.args[0].value
            if key not in english or key not in german:
                missing.append(f"{path.name}:{call.lineno} {key}")
    assert not missing, "a key without a text shows the key itself, or English in every language:\n" + \
        "\n".join(missing)


@pytest.mark.parametrize("source, found", [
    ('label.setText("Please wait")', ["Please wait"]),
    ('QMessageBox.warning(self, "Error", str(e))', ["Error"]),
    ('box.addItem("All kinds" if wide else ui_text("x"), "all")', ["All kinds"]),
    ('label.setText(f"Found {n} models")', ["Found {} models"]),
    ('table.setHorizontalHeaderLabels(["Name", "Kind"])', ["Name", "Kind"]),
    ('label.setText(ui_text("hub.close"))', []),
    ('field.setPlaceholderText("https://.../v1")', []),
    ('logger.warning("Could not read it")', []),
])
def test_the_check_finds_a_written_text(source, found):
    assert [text for _line, _call, text in written_texts(source)] == found


# --- the windows as they open ---------------------------------------------------------------------------------------

def _shown(window):
    """(widget, text) of every text a window shows, its tables, lists, tabs and tool tips included."""
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QTableWidget, QTabWidget,
                                   QWidget)
    for widget in [window, *window.findChildren(QWidget)]:
        texts = [widget.windowTitle(), widget.toolTip(), widget.accessibleName()]
        if isinstance(widget, (QLabel, QAbstractButton)):
            texts.append(widget.text())
        elif isinstance(widget, QGroupBox):
            texts.append(widget.title())
        elif isinstance(widget, QComboBox):
            texts += [widget.itemText(n) for n in range(widget.count())]
        elif isinstance(widget, QLineEdit):
            texts.append(widget.placeholderText())
        elif isinstance(widget, QTabWidget):
            texts += [widget.tabText(n) for n in range(widget.count())]
        elif isinstance(widget, QTableWidget):
            heads = [widget.horizontalHeaderItem(c) for c in range(widget.columnCount())]
            cells = [widget.item(r, c) for r in range(widget.rowCount()) for c in range(widget.columnCount())]
            texts += [item.text() for item in heads + cells if item is not None]
        for text in texts:
            if text:
                yield widget.objectName() or type(widget).__name__, text


@pytest.fixture
def framework(qapp, tmp_path, monkeypatch, memory_keyring):
    from orchestrator.Core.framework import FrameworkManager
    monkeypatch.chdir(tmp_path)
    (tmp_path / "configs").mkdir()
    manager = FrameworkManager(str(tmp_path / "configs"))
    assert manager.initialize()
    return manager


def _open(name, framework):
    from orchestrator.gui import approvals_window, community_hub, dialogs, huggingface_window, wizards
    registry = framework.tool_registry
    return {
        "ai settings": lambda: dialogs.AIConfigurationDialog(framework),
        "deep ingest": lambda: dialogs.URLInputDialog(),
        "tool permissions": lambda: dialogs.ToolPermissionsDialog(registry),
        "ai folders": lambda: dialogs.AIFoldersDialog(framework, registry),
        "approvals": lambda: approvals_window.ApprovalsDialog(registry),
        "community hub": lambda: community_hub.CommunityHubWindow(framework),
        "export": lambda: community_hub.CommunityExportDialog(framework, "target", None),
        "hugging face": lambda: huggingface_window.HuggingFaceWindow(framework),
        "hugging face files": lambda: huggingface_window.FileSelectionDialog("owner/name", ["model.gguf"]),
        "module wizard": lambda: wizards.ModuleCreationWizard(Path("targets")),
    }[name]()


@pytest.mark.parametrize("lang", ["en", "de"])
@pytest.mark.parametrize("name", ["ai settings", "deep ingest", "tool permissions", "ai folders", "approvals",
                                  "community hub", "export", "hugging face", "hugging face files", "module wizard"])
def test_an_open_window_shows_no_text_key(name, lang, framework, monkeypatch):
    """A key put together while the window is built (f"tool_perms.tier.{tier}") is only seen when it opens."""
    from orchestrator.utils.localization import current_language, get_instance
    monkeypatch.setattr(get_instance(), "current_lang", lang)
    assert current_language() == lang
    families = {key.split(".")[0] for key in text_tables()["en"]}
    window = _open(name, framework)
    try:
        keys = [(where, text) for where, text in _shown(window)
                for word in re.findall(r"[a-z_0-9]+(?:\.[A-Za-z_0-9]+)+", text) if word.split(".")[0] in families]
    finally:
        window.close()
        window.deleteLater()
    assert not keys, f"text keys instead of texts: {keys}"
