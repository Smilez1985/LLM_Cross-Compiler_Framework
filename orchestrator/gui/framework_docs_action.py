#!/usr/bin/env python3
"""
Tools > Index the Framework's Documentation... (DESIGN round 8, N12).

The person adds the framework's own documentation (README, CONTRIBUTING, docs) to the knowledge base, and with the
box ticked also its code and configuration, so Ditto can search the framework's internals. The question says how many
files it reads, that a snapshot is taken first and whether the disk has room for it ("No" is the default); without room
nothing is asked or indexed. The index runs in a worker thread and reports through the one WorkerRelay. Every text is
plain text.
"""

import threading
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QCheckBox, QMessageBox

from orchestrator.gui.plain import plain_box
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language, joined



def title() -> str:
    return ui_text("fwdocs.title")


def _size(paths: List[Any]) -> str:
    total = 0
    for path in paths:
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return f"{total / 1000 ** 2:.1f} MB" if total >= 10 ** 5 else f"{max(1, total // 1000)} kB"


def question_text(docs: List[Any], code: List[Any], disk: str = "") -> str:
    text = ui_text("fwdocs.question", docs=len(docs), docs_size=_size(docs), code=len(code), code_size=_size(code))
    return f"{text}\n\n{ui_text('fwdocs.disk', disk=disk)}" if disk else text


class FrameworkDocsAction(QObject):
    """The action of the Tools menu; one index at a time."""

    def __init__(self, window: Any, framework: Any):
        super().__init__(window)
        self.window, self.framework = window, framework
        self._token: Optional[object] = None
        worker_relay().done.connect(self._finished, Qt.ConnectionType.QueuedConnection)

    @property
    def running(self) -> bool:
        return self._token is not None

    def run(self) -> bool:
        """Asks, then starts the index in a worker thread; False when nothing was started."""
        if self.running:
            plain_box(self.window, "information", title(), ui_text("fwdocs.running"))
            return False
        ensure = getattr(self.framework, "ensure_rag_manager", None)
        rag = ensure() if callable(ensure) else None
        if rag is None:
            plain_box(self.window, "warning", title(), ui_text("fwdocs.off"))
            return False
        from orchestrator.Core.rag_manager import framework_documents
        from orchestrator.Core.knowledge_snapshots import snapshot_space
        docs, code = framework_documents(rag.app_root, True)
        service = getattr(self.framework, "build_service", None)
        checks = snapshot_space(rag, getattr(service, "disk_usage", None))
        short = [c for c in checks if not c.fits]
        if short:  # no snapshot, no index: never "continue anyway"
            plain_box(self.window, "warning", title(),
                      ui_text("fwdocs.no_space",
                              why=in_language(joined([c.sentence() for c in short], "semicolon"), None)))
            return False
        box = QMessageBox(QMessageBox.Icon.Question, title(), "", QMessageBox.StandardButton.Yes
                          | QMessageBox.StandardButton.No, self.window)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(question_text(docs, code, in_language(joined([c.sentence() for c in checks], "semicolon"), None)))
        check = QCheckBox(ui_text("fwdocs.code"), box)
        box.setCheckBox(check)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        box.setEscapeButton(QMessageBox.StandardButton.No)
        if box.exec() != QMessageBox.StandardButton.Yes:
            return False
        self.start(rag, check.isChecked())
        return True

    def start(self, rag: Any, include_code: bool) -> None:
        token, relay = object(), worker_relay()
        self._token = token

        def work():
            try:
                result: Dict[str, Any] = rag.ingest_codebase(include_code=include_code)
            except Exception as e:  # noqa: BLE001 - reported to the person, the window keeps running
                result = {"success": False, "message": ui_text("fwdocs.failed", reason=type(e).__name__)}
            relay.done.emit(token, result)

        threading.Thread(target=work, name="framework-docs-index", daemon=True).start()
        status = getattr(self.window, "status", None)
        if status is not None:
            status.showMessage(ui_text("fwdocs.started"), 10000)

    def _finished(self, token: object, result: Any) -> None:
        if token is not self._token:
            return
        self._token = None
        result = result if isinstance(result, dict) else {}
        text = in_language(result.get("message") or ui_text("fwdocs.no_result"), None)
        if result.get("snapshot"):
            text += "\n\n" + ui_text("fwdocs.snapshot", name=result["snapshot"])
        plain_box(self.window, "information" if result.get("success") else "warning", title(), text)


__all__ = ["FrameworkDocsAction", "question_text", "title"]
