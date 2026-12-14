#!/usr/bin/env python3
"""
The corrections the person accepted (the section Corrections of Tools > Knowledge Sources...; DESIGN, the archive's
row: Correcting with Ditto).

Ditto or an AI client proposes a correction with `propose_knowledge_correction`; the person accepts or declines it in
the framework's own question. This section lists every correction the person accepted, newest first, with its state:
applied, undone, or outdated (the excerpt no longer carries it: its source's text changed with a new crawl or pack
version, or the source was removed). "Undo Correction..." gives an excerpt its source's own words back, or puts an
archive entry back as it was, after a question (No by default), recorded in the audit log. The same list and the same
undo as `llm-cli knowledge corrections` and `llm-cli knowledge corrections undo ID`. The list and the undo open the
knowledge base, so they run in a worker thread that reports through the one WorkerRelay. Every word in the list comes
from a page or from an AI's proposal: shown as plain text only.
"""

import threading
from typing import Any, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QGroupBox, QHBoxLayout, QHeaderView, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from orchestrator.gui.plain import ask, button_text, one_line, plain_box, plain_label, plain_tooltip
from orchestrator.utils.localization import current_language, ui_text

COLUMNS = ("corrections.col.id", "corrections.col.state", "corrections.col.where", "corrections.col.wrong",
           "corrections.col.corrected", "corrections.col.ground", "corrections.col.decided")
STATES = ("applied", "undone", "outdated")


class KnowledgeCorrectionsPanel(QGroupBox):
    """Lists the corrections (Core/knowledge_corrections.KnowledgeCorrections.records) and undoes the selected one."""

    def __init__(self, framework: Any, parent: Optional[QWidget] = None, lang: Optional[str] = None):
        self.lang = lang or current_language()
        super().__init__(ui_text("corrections.title", self.lang), parent)
        self.framework = framework
        self.setObjectName("grp_knowledge_corrections")
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self._t("corrections.intro")))
        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setObjectName("tbl_knowledge_corrections")
        self.table.setHorizontalHeaderLabels([self._t(c) for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(110)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.status = plain_label("")
        layout.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch()
        self.btn_refresh = QPushButton(button_text(self._t("corrections.refresh")), self)
        self.btn_refresh.setObjectName("btn_knowledge_corrections_refresh")
        self.btn_refresh.setAutoDefault(False)
        self.btn_refresh.clicked.connect(self.reload)
        row.addWidget(self.btn_refresh)
        self.btn_undo = QPushButton(button_text(self._t("corrections.undo")), self)
        self.btn_undo.setObjectName("btn_knowledge_correction_undo")
        self.btn_undo.setAutoDefault(False)
        self.btn_undo.clicked.connect(self.undo_selected)
        row.addWidget(self.btn_undo)
        layout.addLayout(row)
        self.records: List[dict] = []
        self._note = ""
        self._jobs: dict = {}
        self._token: Optional[object] = None
        from orchestrator.gui.worker_relay import worker_relay
        worker_relay().done.connect(self._done, Qt.ConnectionType.QueuedConnection)
        self.reload()

    def _t(self, text_id: str, **values) -> str:
        return ui_text(text_id, self.lang, **values)

    def _corrections(self) -> Any:
        from orchestrator.Core.knowledge_corrections import KnowledgeCorrections
        return KnowledgeCorrections.for_framework(self.framework)

    def _run(self, work: Any, then: Any) -> object:
        """Runs `work` in a worker thread; `then(ok, value)` runs in the GUI thread with its result or error."""
        from orchestrator.gui.worker_relay import worker_relay
        token, relay = object(), worker_relay()
        self._jobs[token] = then

        def run() -> None:
            try:
                result: Any = (True, work())
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                result = (False, e)
            relay.done.emit(token, result)

        threading.Thread(target=run, name="knowledge-corrections", daemon=True).start()
        return token

    def _done(self, token: object, payload: Any) -> None:
        then = self._jobs.pop(token, None)
        if then is not None:
            then(*payload)

    def reload(self) -> None:
        """Reads the list again (the state of each excerpt's correction is read from the knowledge base)."""
        self.status.setText(self._t("corrections.loading"))
        self.btn_refresh.setEnabled(False)

        def then(ok: bool, value: Any) -> None:
            self.btn_refresh.setEnabled(True)
            if not ok:
                self.records = []
                self.status.setText(self._t("corrections.unreadable", reason=one_line(value)))
            else:
                self.records = list(value)
                self.status.setText(self._note or ("" if self.records else self._t("corrections.empty")))
            self._note = ""
            self._fill()
        self._token = self._run(lambda: self._corrections().records(), then)

    def _where(self, record: dict) -> str:
        if record.get("kind") == "archive":
            return self._t("corrections.where.archive", key=str(record.get("key") or ""))
        return self._t("corrections.where.excerpt", source=str(record.get("source") or ""),
                       index=int(record.get("chunk_index") or 0))

    def _corrected(self, record: dict) -> str:
        if record.get("kind") == "archive" and record.get("action") == "delete":
            return self._t("corrections.deleted")
        return str(record.get("corrected") or "")

    def _fill(self) -> None:
        self.table.setRowCount(len(self.records))
        for row, record in enumerate(self.records):
            state = str(record.get("state") or "")
            values = (str(record.get("id") or ""),
                      self._t(f"corrections.state.{state}") if state in STATES else state, self._where(record),
                      str(record.get("wrong") or ""), self._corrected(record), str(record.get("ground") or ""),
                      str(record.get("decided_at") or "")[:19].replace("T", " "))
            for column, value in enumerate(values):
                cell = QTableWidgetItem(one_line(value))   # plain text, never rich text
                if column in (3, 4, 5) and value:
                    cell.setToolTip(plain_tooltip(value))
                self.table.setItem(row, column, cell)
        self.btn_undo.setEnabled(any(r.get("state") == "applied" for r in self.records))

    def selected(self) -> Optional[dict]:
        row = self.table.currentRow()
        return self.records[row] if 0 <= row < len(self.records) else None

    def undo_selected(self) -> None:
        """Undoes the selected correction after a question (No by default), recorded in the audit log first."""
        record = self.selected()
        if record is None or record.get("state") != "applied":
            plain_box(self, "information", self._t("corrections.title"), self._t("corrections.select"))
            return
        if not ask(self, self._t("corrections.title"), self._t("corrections.undo.ask", where=self._where(record),
                                                                  corrected=self._corrected(record),
                                                                  wrong=str(record.get("wrong") or ""))):
            return
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        correction_id = str(record.get("id") or "")

        def then(ok: bool, value: Any) -> None:
            if ok:
                self._note = self._t("corrections.undone", id=correction_id)
                self.reload()
            else:
                plain_box(self, "warning", self._t("corrections.title"),
                          self._t("corrections.failed", reason=one_line(value)))
        self._run(lambda: self._corrections().undo(correction_id, "gui", audit), then)


__all__ = ["COLUMNS", "KnowledgeCorrectionsPanel", "STATES"]
