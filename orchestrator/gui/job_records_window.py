#!/usr/bin/env python3
"""
Help > Job Records...: the records of ended jobs (orchestrator/Core/job_service.py, job_records.py) by mouse, as `llm-cli jobs
list | delete` (DESIGN round 145, "alle hybrid"). Every record with its job id, kind, how and when it ended and its
size, the total above the buttons; Delete Selected... (by id), Delete Older... (older than the days set) and Delete
All Ended... each open the deletion dialog with the full list (Core/deletion.py: nothing ticked, No is the default),
into the trash or for good. A running job's record is never listed.
"""

from typing import Any, List, Optional

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from orchestrator.gui.plain import error_text, one_line, plain_box
from orchestrator.utils.localization import ui_text


class JobRecordsDialog(QDialog):
    def __init__(self, framework: Any, parent: Optional[Any] = None):
        super().__init__(parent)
        self.framework = framework
        service = getattr(framework, "job_service", None)
        if service is None or getattr(service, "folder", None) is None:
            raise RuntimeError("The job records of this user are not available here.")
        self.service: Any = service
        self.setWindowTitle(ui_text("jobs.title"))
        self.setObjectName("dlg_job_records")
        layout = QVBoxLayout(self)
        intro = QLabel(ui_text("jobs.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.table = QTableWidget(0, 5)
        self.table.setObjectName("tbl_job_records")
        self.table.setHorizontalHeaderLabels([ui_text(f"jobs.col.{c}") for c in
                                              ("job", "kind", "state", "when", "size")])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)
        self.status = QLabel("")
        self.status.setObjectName("lbl_job_records_status")
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        self.btn_selected = QPushButton(ui_text("jobs.delete_selected"))
        self.btn_selected.setObjectName("btn_jobs_delete_selected")
        self.btn_selected.clicked.connect(self.delete_selected)
        buttons.addWidget(self.btn_selected)
        buttons.addWidget(QLabel(ui_text("jobs.older")))
        self.spin_older = QSpinBox()
        self.spin_older.setObjectName("spin_jobs_older")
        self.spin_older.setRange(0, 3650)
        self.spin_older.setValue(30)
        self.spin_older.setSuffix(ui_text("jobs.older.suffix"))
        buttons.addWidget(self.spin_older)
        self.btn_older = QPushButton(ui_text("jobs.delete_older"))
        self.btn_older.setObjectName("btn_jobs_delete_older")
        self.btn_older.clicked.connect(self.delete_older)
        buttons.addWidget(self.btn_older)
        self.btn_all = QPushButton(ui_text("jobs.delete_all"))
        self.btn_all.setObjectName("btn_jobs_delete_all")
        self.btn_all.clicked.connect(self.delete_all)
        buttons.addWidget(self.btn_all)
        buttons.addStretch(1)
        close = QPushButton(ui_text("jobs.close"))
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.resize(900, 360)
        self.reload()

    def reload(self) -> None:
        from orchestrator.Core.deletion import size_text
        from orchestrator.store_service.runs_client import RunsNotReached
        problem = ""
        try:
            records = self.service.records()
        except RunsNotReached as e:
            records, problem = [], ui_text("jobs.unreachable", reason=error_text(e))
        self.table.setRowCount(len(records))
        for row, r in enumerate(records):
            values = (r.job_id, r.kind, r.state, r.ended[:16].replace("T", " "), size_text(r.size_bytes, None))
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()
        self.status.setText(ui_text("jobs.total", count=len(records),
                                    size=size_text(sum(r.size_bytes for r in records), None))
                            if records else one_line(problem) or ui_text("jobs.none"))
        for button in (self.btn_selected, self.btn_older, self.btn_all):
            button.setEnabled(bool(records))

    def selected_ids(self) -> List[str]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [item.text() for item in (self.table.item(row, 0) for row in rows) if item is not None]

    def delete_selected(self) -> Optional[Any]:
        """Delete Selected...: the records selected in the list (`jobs delete JOB_ID...`)."""
        ids = self.selected_ids()
        if not ids:
            plain_box(self, "information", ui_text("jobs.title"), ui_text("jobs.select_first"))
            return None
        return self._delete(job_ids=ids)

    def delete_older(self) -> Optional[Any]:
        """Delete Older...: the records of jobs that ended more than the days set ago (`jobs delete --older-than`)."""
        return self._delete(older_than=float(self.spin_older.value()))

    def delete_all(self) -> Optional[Any]:
        """Delete All Ended...: every ended job's record (`jobs delete --all-ended`)."""
        return self._delete()

    def _delete(self, job_ids: Optional[List[str]] = None, older_than: Optional[float] = None) -> Optional[Any]:
        from orchestrator.Core import job_records
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.job_service import JobError
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.store_service.runs_client import RunsNotReached
        try:
            plan = job_records.deletion_plan(self.service, job_ids or (), older_than)
        except (JobError, RunsNotReached) as e:
            plain_box(self, "warning", ui_text("jobs.title"), error_text(e))
            self.reload()
            return None
        if plan is None:
            plain_box(self, "information", ui_text("jobs.title"),
                      ui_text("jobs.none_matching" if older_than is not None else "jobs.none"))
            return None
        accepted = ask_deletion(self, plan, multiple=True, title=ui_text("jobs.title"))
        if accepted is None:
            return None
        try:
            result = job_records.delete(
                self.service, accepted, trash=Trash.for_framework(self.framework),
                audit=getattr(self.framework, "audit", None)
                or getattr(getattr(self.framework, "tool_registry", None), "audit", None))
        except (PlanChanged, PermissionError, RuntimeError) as e:
            plain_box(self, "warning", ui_text("jobs.title"), error_text(e))
            return None
        self.reload()
        self.status.setText(ui_text("jobs.deleted", count=len(result.done)))
        return result


__all__ = ["JobRecordsDialog"]
