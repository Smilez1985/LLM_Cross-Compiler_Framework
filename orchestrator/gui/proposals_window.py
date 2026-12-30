#!/usr/bin/env python3
"""
The fix proposals AI clients made for failed builds (Tools > Fix Proposals from AI Clients..., MCP design T4).

Each proposal says who proposed it (the caller as the framework knows it, and the client's own name marked as
self-reported) and that it is AI-generated. Its texts are the AI's: they are shown as plain text with invisible
characters removed, never as rich text, and nothing here runs them. The person does the manual step themselves.
"""

from typing import List

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout

from orchestrator.gui.plain import error_text
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language
from orchestrator.utils.untrusted import sanitize_untrusted


def proposal_text(proposals: List) -> str:
    """The proposals as plain text for the person, newest first."""
    if not proposals:
        return ui_text("props.none")
    blocks = []
    for p in reversed(proposals):
        def clean(value) -> str:
            return sanitize_untrusted(in_language(value, None), 2000)
        lines = [ui_text("props.build", id=p.request_id) + (f": {clean(p.request)}" if p.request else ""),
                 ui_text("props.by", who=clean(p.who())) + (f", {p.created}" if p.created else ""),
                 ui_text("props.summary", text=clean(p.summary))]
        if p.root_cause:
            lines.append(ui_text("props.cause", text=clean(p.root_cause)))
        lines += [ui_text(f"props.manual.{'device' if p.where == 'DEVICE' else 'host'}", text=clean(p.manual_step)),
                  ui_text("props.confidence", percent=f"{p.confidence:.0%}")]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def proposal_notice(p) -> str:
    """The status bar line for a new proposal: the build by its speaking name, who proposed it (the client's own name
    cleaned and on one line), marked as AI-generated."""
    def line(value) -> str:
        return " ".join(sanitize_untrusted(in_language(value, None), 200).split())
    build = line(p.request) if getattr(p, "request", "") else p.request_id
    return ui_text("props.notice", build=build, who=line(p.who()))


class ClientProposalsDialog(QDialog):
    """Read-only list of the kept proposals."""

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.setWindowTitle(ui_text("props.title"))
        self.resize(760, 520)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(ui_text("props.intro")))
        self.text = QPlainTextEdit(self)  # plain text: an AI's text can never become markup or a link
        self.text.setReadOnly(True)
        try:
            proposals = store.list()
        except Exception as e:  # noqa: BLE001 - a damaged file is reported, never a crash
            proposals = []
            self.text.setPlainText(ui_text("props.unreadable", reason=error_text(e)))
        else:
            self.text.setPlainText(proposal_text(proposals))
        layout.addWidget(self.text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
