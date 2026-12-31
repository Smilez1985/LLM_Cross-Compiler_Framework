#!/usr/bin/env python3
"""
What a file of Ditto's archive would do here, before the person decides (DESIGN, Ditto, the archive's rows; decision
round 173): `llm-cli ditto archive import` by mouse, opened by Import File... in Ditto > Ditto's Archive....

The dialog shows who signed the file, what that means for its entries, how many of them do what, and each entry with
what it does and why one finds no place (Core/archive_import.FileLook). Import takes them in, Cancel (the default,
also Escape and closing the window) changes nothing. Every text is plain text; an entry's sentence is a stranger's.
"""

from typing import Any, List, Optional

from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from orchestrator.Core.archive_import import ACTIONS
from orchestrator.gui.plain import button_text, one_line, plain_label
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language

COLUMNS = ("action", "key", "text", "why")


def signer_text(look: Any, lang: str) -> str:
    """Who signed the file and what that means for its entries."""
    return ui_text(f"archive.file.{look.signature}", lang, signer=look.signer)


def count_lines(look: Any, lang: str) -> List[str]:
    """How many entries of the file do what, a line each; the copies a foreign file does not bring."""
    lines = [ui_text("archive.file.count", lang, action=ui_text(f"archive.file.action.{a}", lang), count=look.count(a))
             for a in ACTIONS if look.count(a)]
    if look.confirmed:
        lines.append(ui_text("archive.file.confirmed", lang, count=look.confirmed))
    if look.copies_left_out:
        lines.append(ui_text("archive.file.copies", lang, count=look.copies_left_out))
    return lines


class ArchiveImportDialog(QDialog):
    """The person's decision about a file; exec() is Accepted when they take it in."""

    def __init__(self, look: Any, parent: Optional[QWidget] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.lang = lang or current_language()
        self.setObjectName("dlg_archive_import")
        self.setWindowTitle(ui_text("archive.file.title", self.lang))
        self.resize(900, 560)
        layout = QVBoxLayout(self)
        head = [ui_text("archive.file.head", self.lang, name=look.name, created=look.created,
                        version=one_line(look.llmcf)),
                signer_text(look, self.lang), "", *count_lines(look, self.lang)]
        self.lbl_look = plain_label("\n".join(head), self)
        self.lbl_look.setObjectName("lbl_archive_import")
        layout.addWidget(self.lbl_look)
        self.table = QTableWidget(len(look.steps), len(COLUMNS), self)
        self.table.setObjectName("tbl_archive_import")
        self.table.setHorizontalHeaderLabels([ui_text(f"archive.file.col.{c}", self.lang) for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for row, step in enumerate(look.steps):
            cells = (ui_text(f"archive.file.action.{step.action}", self.lang), step.key, step.text,
                     in_language(step.why, self.lang))
            for column, text in enumerate(cells):
                self.table.setItem(row, column, QTableWidgetItem(one_line(text)))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        for column, width in enumerate((150, 210, 270)):
            self.table.setColumnWidth(column, width)
        self.table.resizeRowsToContents()   # a long sentence or reason wraps instead of being cut
        layout.addWidget(self.table, stretch=1)
        layout.addWidget(plain_label(ui_text("archive.file.ask" if look.changes else "archive.file.nothing", self.lang),
                                     self))
        buttons = QDialogButtonBox(self)
        self.btn_import = buttons.addButton(button_text(ui_text("archive.file.take", self.lang)),
                                            QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_import.setObjectName("btn_archive_import_take")
        self.btn_import.setAutoDefault(False)
        self.btn_import.setEnabled(look.changes)
        self.btn_cancel = buttons.addButton(button_text(ui_text("archive.file.cancel", self.lang)),
                                            QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_cancel.setObjectName("btn_archive_import_cancel")
        self.btn_cancel.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


__all__ = ["ArchiveImportDialog", "count_lines", "signer_text"]
