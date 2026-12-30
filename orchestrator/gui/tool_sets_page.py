#!/usr/bin/env python3
"""
File > Settings..., page Ditto, tab Tool sets (reached with Ditto > Tool Permissions...): `llm-cli tools sets
list|show|create|edit|delete` and `llm-cli mcp token set NAME --tool-set SET [--follow-window]` by mouse (GUI parity;
DESIGN, MCP server, tools and permissions, DESIGN round 137).

The table shows the framework's sets and the person's own, with their tools, windows and the tokens that chose each;
the text below it lists the selected set's tools. New set..., Edit... and Delete... change only the person's own sets
(the framework's are read only: Edit... on one starts a new set from it). The box below chooses a token's set and
whether its app follows the open window. Every change goes through orchestrator.tools.tool_sets and
orchestrator.tools.mcp_tokens (the CLI's functions) and is audited with actor gui. Every text is plain text.
"""

from typing import Any, List, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from orchestrator.gui.plain import ask, button_text, error_text, one_line, plain_box, plain_label
from orchestrator.tools.confirmation import title_text
from orchestrator.utils.localization import current_language, ui_text

COLUMNS = ("name", "kind", "title", "tools", "windows", "tokens")


class ToolSetEditDialog(QDialog):
    """One of the person's own sets: name (fixed when editing), title, description, its tools and windows."""

    def __init__(self, tools: Sequence[Any], windows: Sequence[str], parent: Optional[QWidget] = None,
                 current: Any = None, editing: bool = False, lang: Optional[str] = None):
        super().__init__(parent)
        self.setObjectName("dlg_tool_set_edit")
        self.lang = lang or current_language()
        self.setWindowTitle(ui_text("tsets.edit.title", self.lang))
        self.resize(560, 640)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.edt_name = QLineEdit(self)
        self.edt_name.setObjectName("edt_tool_set_name")
        self.edt_title = QLineEdit(self)
        self.edt_title.setObjectName("edt_tool_set_title")
        self.edt_description = QLineEdit(self)
        self.edt_description.setObjectName("edt_tool_set_description")
        form.addRow(ui_text("tsets.edit.name", self.lang), self.edt_name)
        form.addRow(ui_text("tsets.edit.set_title", self.lang), self.edt_title)
        form.addRow(ui_text("tsets.edit.description", self.lang), self.edt_description)
        layout.addLayout(form)
        layout.addWidget(plain_label(ui_text("tsets.edit.tools", self.lang), self))
        self.lst_tools = QListWidget(self)
        self.lst_tools.setObjectName("lst_tool_set_tools")
        held = None if current is None else current.tools
        for spec in tools:
            item = QListWidgetItem(f"{spec.name} - {title_text(spec.name, spec.title, self.lang)}")
            item.setData(Qt.ItemDataRole.UserRole, spec.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if held is None and current is not None or held
                               and spec.name in held
                               else Qt.CheckState.Unchecked)
            self.lst_tools.addItem(item)
        layout.addWidget(self.lst_tools, 1)
        layout.addWidget(plain_label(ui_text("tsets.edit.windows", self.lang), self))
        self.lst_windows = QListWidget(self)
        self.lst_windows.setObjectName("lst_tool_set_windows")
        shown_windows = set(current.windows) if current is not None else set()
        for window in windows:
            item = QListWidgetItem(window)
            item.setData(Qt.ItemDataRole.UserRole, window)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if window in shown_windows else Qt.CheckState.Unchecked)
            self.lst_windows.addItem(item)
        self.lst_windows.setMaximumHeight(140)
        layout.addWidget(self.lst_windows)
        if current is not None:
            self.edt_title.setText(current.title)
            self.edt_description.setText(current.description)
            if editing:
                self.edt_name.setText(current.name)
                self.edt_name.setReadOnly(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
                                   parent=self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _checked(widget: QListWidget) -> List[str]:
        return [widget.item(i).data(Qt.ItemDataRole.UserRole) for i in range(widget.count())
                if widget.item(i).checkState() == Qt.CheckState.Checked]

    def tools(self) -> List[str]:
        return self._checked(self.lst_tools)

    def windows(self) -> List[str]:
        return self._checked(self.lst_windows)


class ToolSetsPage(QWidget):
    """The tool sets and each token's choice (see the module text)."""

    def __init__(self, registry: Any, parent: Optional[QWidget] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.setObjectName("page_tool_sets")
        self.registry = registry
        self.lang = lang or current_language()
        self.sets: List[Any] = []
        layout = QVBoxLayout(self)
        from orchestrator.tools.framework_tools import MAX_LISTED_TOOLS
        layout.addWidget(plain_label(self._t("tsets.intro"), self))
        layout.addWidget(plain_label(self._t("tsets.cursor", n=MAX_LISTED_TOOLS), self))
        self.lbl_problem = plain_label("", self)
        self.lbl_problem.setObjectName("lbl_tool_sets_problem")
        self.lbl_problem.setStyleSheet("color: #b00020;")
        layout.addWidget(self.lbl_problem)

        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setObjectName("tbl_tool_sets")
        self.table.setHorizontalHeaderLabels([self._t(f"tsets.col.{c}") for c in COLUMNS])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.itemSelectionChanged.connect(self._show_selected)
        layout.addWidget(self.table, 1)
        self.txt_tools = QPlainTextEdit(self)
        self.txt_tools.setObjectName("txt_tool_set_tools")
        self.txt_tools.setReadOnly(True)
        self.txt_tools.setMaximumHeight(110)
        layout.addWidget(self.txt_tools)
        row = QHBoxLayout()
        self.buttons = {}
        for key, slot in (("new", self._new), ("edit", self._edit), ("delete", self._delete)):
            button = QPushButton(button_text(self._t(f"tsets.{key}")), self)
            button.setObjectName(f"btn_tool_sets_{key}")
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            row.addWidget(button)
            self.buttons[key] = button
        row.addStretch()
        layout.addLayout(row)

        box = QGroupBox(self._t("tsets.choice.box"), self)
        form = QFormLayout(box)
        self.cb_token = QComboBox(box)
        self.cb_token.setObjectName("cb_tool_sets_token")
        self.cb_token.currentIndexChanged.connect(self._token_chosen)
        self.cb_set = QComboBox(box)
        self.cb_set.setObjectName("cb_tool_sets_choice")
        self.chk_follow = QCheckBox(self._t("tsets.choice.follow"), box)
        self.chk_follow.setObjectName("chk_tool_sets_follow")
        self.btn_apply = QPushButton(button_text(self._t("tsets.choice.apply")), box)
        self.btn_apply.setObjectName("btn_tool_sets_apply")
        self.btn_apply.setAutoDefault(False)
        self.btn_apply.clicked.connect(self._apply)
        form.addRow(self._t("tsets.choice.token"), self.cb_token)
        form.addRow(self._t("tsets.choice.set"), self.cb_set)
        form.addRow(self.chk_follow)
        form.addRow(self.btn_apply)
        self.lbl_choice = plain_label("", box)
        self.lbl_choice.setObjectName("lbl_tool_sets_choice")
        form.addRow(self.lbl_choice)
        layout.addWidget(box)
        self.reload()

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _store(self):
        from orchestrator.tools.tool_sets import store_of
        return store_of(self.registry)

    def _records(self) -> List[Any]:
        tokens = getattr(self.registry, "tokens", None)
        try:
            return tokens.list() if tokens is not None else []
        except Exception:  # noqa: BLE001 - an unusable token store offers no token here
            return []

    # --- the list ---------------------------------------------------------------------------------------------------

    def reload(self) -> None:
        from orchestrator.tools.tool_sets import tokens_using
        try:
            store = self._store()
            self.sets = list(store.all().values())
            problem = store.own_problem()
        except Exception as e:  # noqa: BLE001 - shown, never hidden
            self.sets, problem = [], error_text(e)
        self.lbl_problem.setText(self._t("tsets.problem", reason=one_line(problem)) if problem else "")
        self.lbl_problem.setVisible(bool(problem))
        self.table.setRowCount(len(self.sets))
        for i, s in enumerate(self.sets):
            values = (s.name, self._t("tsets.kind.framework" if s.builtin else "tsets.kind.own"), s.title,
                      self._t("tsets.all") if s.tools is None else str(len(s.listing())),
                      ", ".join(s.windows) or self._t("tsets.none"),
                      ", ".join(tokens_using(self.registry, s.name)) or self._t("tsets.none"))
            for col, text in enumerate(values):
                self.table.setItem(i, col, QTableWidgetItem(text))
        self._fill_choice()
        if self.sets and self.table.currentRow() < 0:
            self.table.selectRow(0)
        self._show_selected()

    def selected(self) -> Optional[Any]:
        row = self.table.currentRow()
        return self.sets[row] if 0 <= row < len(self.sets) else None

    def select(self, name: str) -> None:
        for i, s in enumerate(self.sets):
            if s.name == name:
                self.table.selectRow(i)
                return

    def _show_selected(self) -> None:
        current = self.selected()
        if current is None:
            self.txt_tools.setPlainText("")
            self.buttons["delete"].setEnabled(False)
            return
        tools = self._t("tsets.all") if current.tools is None else ", ".join(current.listing())
        text = self._t("tsets.details", title=current.title, name=current.name, tools=tools)
        if current.description:
            text += "\n" + current.description
        self.txt_tools.setPlainText(text)
        self.buttons["delete"].setEnabled(not current.builtin)

    # --- the person's own sets --------------------------------------------------------------------------------------

    def _editor(self, current: Any = None, editing: bool = False) -> ToolSetEditDialog:
        from orchestrator.tools.tool_windows import WINDOW_IDS
        tools = [spec for spec in self.registry.list() if spec.model_facing]
        return ToolSetEditDialog(tools, WINDOW_IDS, self, current=current, editing=editing, lang=self.lang)

    def save_set(self, name: str, tools: Sequence[str], title: str = "", description: str = "",
                 windows: Sequence[str] = (), create: bool = True) -> bool:
        """Creates or replaces one of the person's own sets (as `tools sets create` / `edit`), audited with gui."""
        from orchestrator.tools.tool_sets import save_own_set
        try:
            _, problem = save_own_set(self.registry, name, list(tools), "gui", title=title, description=description,
                                      windows=list(windows), create=create, via="gui")
        except Exception as e:  # noqa: BLE001 - plain text
            plain_box(self, "warning", self._t("tsets.edit.title"), self._t("tsets.failed", reason=one_line(e)))
            return False
        self.reload()
        self.select(name)
        self._audit_warning(problem)
        return True

    def _run_editor(self, dialog: ToolSetEditDialog, create: bool) -> None:
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.save_set(dialog.edt_name.text().strip(), dialog.tools(), dialog.edt_title.text().strip(),
                      dialog.edt_description.text().strip(), dialog.windows(), create=create)

    def _new(self) -> None:
        self._run_editor(self._editor(self.selected()), create=True)

    def _edit(self) -> None:
        current = self.selected()
        if current is None:
            return
        if current.builtin:
            plain_box(self, "information", self._t("tsets.edit.title"), self._t("tsets.edit.builtin"))
            self._run_editor(self._editor(current), create=True)
            return
        self._run_editor(self._editor(current, editing=True), create=False)

    def delete_set(self, name: str) -> bool:
        """Deletes one of the person's own sets after the question ("No" is the default), as `tools sets delete`."""
        from orchestrator.tools.tool_sets import delete_own_set, tokens_using
        users = tokens_using(self.registry, name)
        question = (self._t("tsets.delete.tokens", name=one_line(name), tokens=", ".join(users)) if users
                    else self._t("tsets.delete.question", name=one_line(name)))
        if not ask(self, self._t("tsets.edit.title"), question):
            return False
        try:
            _, problem = delete_own_set(self.registry, name, "gui", via="gui")
        except Exception as e:  # noqa: BLE001 - plain text
            plain_box(self, "warning", self._t("tsets.edit.title"), self._t("tsets.failed", reason=one_line(e)))
            return False
        self.reload()
        self._audit_warning(problem)
        return True

    def _delete(self) -> None:
        current = self.selected()
        if current is not None and not current.builtin:
            self.delete_set(current.name)

    def _audit_warning(self, problem: Optional[str]) -> None:
        if problem:
            plain_box(self, "warning", self._t("tsets.edit.title"),
                      self._t("tsets.audit_problem", reason=one_line(problem)))

    # --- a token's choice -------------------------------------------------------------------------------------------

    def _fill_choice(self) -> None:
        records = self._records()
        chosen = self.cb_token.currentData()
        self.cb_token.blockSignals(True)
        self.cb_token.clear()
        for record in records:
            self.cb_token.addItem(record.name, record.name)
        index = self.cb_token.findData(chosen)
        self.cb_token.setCurrentIndex(index if index >= 0 else (0 if records else -1))
        self.cb_token.blockSignals(False)
        self.cb_set.clear()
        for s in self.sets:
            self.cb_set.addItem(f"{s.name} - {s.title}", s.name)
        enabled = bool(records)
        for widget in (self.cb_token, self.cb_set, self.chk_follow, self.btn_apply):
            widget.setEnabled(enabled)
        self.lbl_choice.setText("" if records else self._t("tsets.choice.none"))
        self._token_chosen()

    def _token_chosen(self) -> None:
        record = next((r for r in self._records() if r.name == self.cb_token.currentData()), None)
        if record is None:
            return
        index = self.cb_set.findData(record.tool_set or "all")
        self.cb_set.setCurrentIndex(index if index >= 0 else 0)
        self.chk_follow.setChecked(bool(record.follow_window))

    def choose(self, token: str, tool_set: str, follow_window: bool) -> bool:
        """`mcp token set NAME --tool-set SET --[no-]follow-window`, audited with gui."""
        from orchestrator.tools.mcp_tokens import set_token_tool_set
        try:
            problem = set_token_tool_set(self.registry, token, tool_set, "gui", follow_window=follow_window, via="gui")
        except Exception as e:  # noqa: BLE001 - plain text
            plain_box(self, "warning", self._t("tsets.choice.box"),
                      self._t("tsets.choice.failed", reason=one_line(e)))
            return False
        self.reload()
        index = self.cb_token.findData(token)
        if index >= 0:
            self.cb_token.setCurrentIndex(index)
        self.lbl_choice.setText(self._t("tsets.choice.done", name=one_line(token), set=one_line(tool_set)))
        self._audit_warning(problem)
        return True

    def _apply(self) -> None:
        token, tool_set = self.cb_token.currentData(), self.cb_set.currentData()
        if token and tool_set:
            self.choose(token, tool_set, self.chk_follow.isChecked())


__all__ = ["ToolSetEditDialog", "ToolSetsPage"]
