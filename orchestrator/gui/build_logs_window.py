#!/usr/bin/env python3
"""
Build > Build History... > Logs...: the kept logs of ended builds (Core/build_logs.py) by mouse, as `llm-cli build logs list |
show | delete`. Every log with its build, model, type, when it was last written and its size, the total above the
buttons; Show Log (or a double click) opens the whole log as plain text; Delete Selected..., Delete Older... (older
than the days set) and Delete All... each open the deletion dialog with the full list (Core/deletion.py: nothing
ticked, No is the default), into the trash or for good. The log of a build that still runs is shown in the Builder and
never listed here.
"""

from typing import Any, List, Optional

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from orchestrator.gui.plain import button_text, display_text, error_text, one_line, plain_box, plain_label
from orchestrator.utils.localization import current_language, ui_text

COLUMNS = ("build", "request", "model", "quantization", "when", "size")


class BuildLogsDialog(QDialog):
    def __init__(self, framework: Any, parent: Optional[Any] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.framework = framework
        self.lang = lang or current_language()
        self.logs: List[Any] = []
        self.setWindowTitle(self._t("bld.logs.title"))
        self.setObjectName("dlg_build_logs")
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self._t("bld.logs.intro")))
        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setObjectName("tbl_build_logs")
        self.table.setHorizontalHeaderLabels([self._t(f"bld.logs.col.{c}") for c in COLUMNS])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(lambda _index: self.show_log())
        layout.addWidget(self.table)
        self.status = plain_label("")
        self.status.setObjectName("lbl_build_logs_status")
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        self.btn_show = self._button("btn_build_logs_show", "bld.logs.show", self.show_log)
        self.btn_selected = self._button("btn_build_logs_delete", "bld.logs.delete_selected", self.delete_selected)
        self.spin_older = QSpinBox(self)
        self.spin_older.setObjectName("spin_build_logs_older")
        self.spin_older.setRange(0, 3650)
        self.spin_older.setValue(90)
        self.spin_older.setSuffix(self._t("bld.logs.older.suffix"))
        self.btn_older = self._button("btn_build_logs_delete_older", "bld.logs.delete_older", self.delete_older)
        self.btn_all = self._button("btn_build_logs_delete_all", "bld.logs.delete_all", self.delete_all)
        for widget in (self.btn_show, self.btn_selected, QLabel(self._t("bld.logs.older"), self), self.spin_older,
                       self.btn_older, self.btn_all):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        buttons.addWidget(self._button("btn_build_logs_close", "bld.logs.close", self.accept))
        layout.addLayout(buttons)
        self.resize(1000, 420)
        self.reload()

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _button(self, name: str, key: str, slot: Any) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    def reload(self) -> None:
        from orchestrator.Core.build_log_deletion import ended_logs
        from orchestrator.store_service.runs_client import RunsNotReached
        from orchestrator.Core.deletion import size_text
        from orchestrator.gui.build_history_window import framework_settings
        problem = ""
        try:
            self.logs = ended_logs(*framework_settings(self.framework))
        except RunsNotReached as e:
            self.logs, problem = [], error_text(e)
        self.table.setRowCount(len(self.logs))
        for row, log in enumerate(self.logs):
            values = (log.build_id, log.request_id, log.model, log.quantization, f"{log.changed:%Y-%m-%d %H:%M}",
                      size_text(log.size_bytes, None))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(one_line(value)))
        self.table.resizeColumnsToContents()
        self.status.setText(self._t("bld.logs.total", count=len(self.logs),
                                    size=size_text(sum(log.size_bytes for log in self.logs), None))
                            if self.logs else self._t("bld.logs.unreachable", reason=one_line(problem)) if problem
                            else self._t("bld.logs.none"))
        for button in (self.btn_show, self.btn_selected, self.btn_older, self.btn_all):
            button.setEnabled(bool(self.logs))

    def select(self, build_id: Optional[str]) -> None:
        """Selects the build's row, when its log is kept."""
        for row, log in enumerate(self.logs):
            if log.build_id == build_id:
                self.table.selectRow(row)

    def selected(self) -> List[Any]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self.logs[row] for row in rows if row < len(self.logs)]

    def show_log(self) -> Optional[Any]:
        """Show Log: the first selected log, whole (`build logs show BUILD_ID --all`), its colour codes left out."""
        from orchestrator.gui.build_history_window import BuildDetailsDialog
        from orchestrator.store_service.runs_client import RunsNotReached
        from orchestrator.utils.logtext import strip_escapes
        chosen = self.selected()
        if not chosen:
            plain_box(self, "information", self._t("bld.logs.title"), self._t("bld.logs.select_first"))
            return None
        try:
            text = "\n".join(display_text(strip_escapes(line)) for line in chosen[0].lines())
        except RunsNotReached as e:
            plain_box(self, "warning", self._t("bld.logs.title"), self._t("bld.logs.unreachable", reason=error_text(e)))
            return None
        dialog = BuildDetailsDialog(self._t("bld.logs.show_title", id=one_line(chosen[0].build_id)), text, self)
        dialog.exec()
        return dialog

    def delete_selected(self) -> Optional[Any]:
        """Delete Selected...: the logs selected in the list (`build logs delete BUILD_ID...`)."""
        chosen = [log.build_id for log in self.selected()]
        if not chosen:
            plain_box(self, "information", self._t("bld.logs.title"), self._t("bld.logs.select_first"))
            return None
        return self._delete(chosen)

    def delete_older(self) -> Optional[Any]:
        """Delete Older...: the logs last written more than the days set ago (`build logs delete --older-than`)."""
        return self._delete(older_than=float(self.spin_older.value()))

    def delete_all(self) -> Optional[Any]:
        """Delete All...: the log of every ended build (`build logs delete --all-ended`)."""
        return self._delete()

    def _delete(self, build_ids: Optional[List[str]] = None, older_than: Optional[float] = None) -> Optional[Any]:
        from orchestrator.Core import build_log_deletion
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.build_history_window import framework_settings
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.store_service.runs_client import RunsNotReached
        config, resolve = framework_settings(self.framework)
        title = self._t("bld.logs.title")
        try:
            plan = build_log_deletion.deletion_plan(config, resolve, build_ids or (), older_than)
        except (build_log_deletion.UnknownBuildLog, RunsNotReached) as e:
            plain_box(self, "warning", title, error_text(e))
            self.reload()
            return None
        if plan is None:
            plain_box(self, "information", title,
                      self._t("bld.logs.none_matching" if older_than is not None else "bld.logs.none"))
            return None
        accepted = ask_deletion(self, plan, multiple=True, title=title)
        if accepted is None:
            return None
        try:
            result = build_log_deletion.delete(
                config, resolve, accepted, trash=Trash.for_framework(self.framework),
                audit=getattr(self.framework, "audit", None)
                or getattr(getattr(self.framework, "tool_registry", None), "audit", None))
        except (PlanChanged, PermissionError, RuntimeError) as e:
            plain_box(self, "warning", title, error_text(e))
            return None
        self.reload()
        self.status.setText(self._t("bld.logs.deleted", count=len(result.done)))
        return result


__all__ = ["BuildLogsDialog", "COLUMNS"]
