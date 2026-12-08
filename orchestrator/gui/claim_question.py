#!/usr/bin/env python3
"""
The question before a value of an unconfirmed entry of Ditto's archive is used (DESIGN, Targets, hardware and
templates: Ditto as the pilot in the module wizard, step 3a). The framework, not the model, opens it: the module
wizard asks once per pending value of Ditto's proposal of the format values (Core/format_proposal.PendingValue) before
it fills the form, so no value of an unconfirmed claim reaches the form without the person.

The dialog shows the field, the value, the entry's sentence, its sources and how many independent domains say it of
how many the archive's security level needs; the answers are FormatProposal.decide's: "use" (the entry stays
unconfirmed), "confirm" (the person checked it: DittoArchive.confirm, then used) and "skip" (the field stays empty;
also the answer of Escape and of closing the window). With the framework given, *Ask the Expert...* opens the
expert's dialog (gui/expert_dialog.py, step 3c-4c): after an acceptance the answer is "expert" with the accepted entry
and value in `accepted_entry`, and the caller asks again with the verdict shown (decision round 130); nothing is filled by
the acceptance itself. Every text is plain text.
"""

from typing import Any, List, Optional, Tuple

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPushButton, QVBoxLayout

from orchestrator.gui.plain import button_text, plain_label
from orchestrator.utils.localization import current_language, ui_text


def question_text(pending: Any, lang: str, verdict: Optional[List[str]] = None) -> str:
    """The question's text for a PendingValue; `verdict`: the lines of the expert's verdict the person accepted."""
    entry = pending.entry
    evidence = "\n".join(f"- {address}" for address in entry.evidence) or ui_text("pilot.claim.no_evidence", lang)
    competing = ui_text("pilot.claim.competing", lang, count=len(entry.competing)) if entry.competing else ""
    text = ui_text("pilot.claim.text", lang, field=pending.path, format=pending.format_id, value=pending.shown_value,
                   have=entry.independent_sources, needed=pending.needed, competing=competing, entry=entry.key,
                   text=entry.text, evidence=evidence)
    if verdict:
        text = ui_text("pilot.claim.after_expert", lang, verdict="\n".join(verdict)) + text
    return text


class ClaimQuestionDialog(QDialog):
    """One pending value: the person's answer is in `decision` ("use", "confirm" or "skip") once it is closed."""

    def __init__(self, pending: Any, parent: Any = None, lang: Optional[str] = None, *, can_confirm: bool = True,
                 framework: Any = None, verdict: Optional[List[str]] = None):
        super().__init__(parent)
        self.lang = lang or current_language()
        self.decision = "skip"
        self.pending = pending
        self.framework = framework
        self.accepted_entry: Optional[Tuple[Any, Optional[str]]] = None   # not `accepted` (QDialog's signal); after "expert": (entry, corrected value or None)
        self.verdict_lines: List[str] = []
        self.setObjectName("claim_question_dialog")
        self.setWindowTitle(ui_text("pilot.claim.title", self.lang))
        layout = QVBoxLayout(self)
        self.lbl_claim = plain_label(question_text(pending, self.lang, verdict), self)
        self.lbl_claim.setObjectName("lbl_claim_question")
        layout.addWidget(self.lbl_claim)
        buttons = QDialogButtonBox(self)
        self.btn_use = self._button(buttons, "btn_claim_use", "pilot.claim.use", "use")
        self.btn_confirm = self._button(buttons, "btn_claim_confirm", "pilot.claim.confirm", "confirm")
        self.btn_skip = self._button(buttons, "btn_claim_skip", "pilot.claim.skip", "skip")
        confirmed = getattr(pending.entry, "status", "") == "confirmed"
        # without the archive there is nothing to confirm in; an entry confirmed after the expert needs no second one
        self.btn_confirm.setEnabled(can_confirm and not confirmed)
        self.btn_expert = QPushButton(button_text(ui_text("pilot.claim.expert", self.lang)), self)
        self.btn_expert.setObjectName("btn_claim_expert")
        self.btn_expert.setAutoDefault(False)
        self.btn_expert.clicked.connect(lambda _=False: self.ask_expert())
        self.btn_expert.setEnabled(can_confirm and framework is not None and not confirmed)
        buttons.addButton(self.btn_expert, QDialogButtonBox.ButtonRole.ActionRole)
        self.btn_skip.setDefault(True)   # "No" by default: nothing of an unconfirmed claim without a choice
        layout.addWidget(buttons)

    def _button(self, box: QDialogButtonBox, name: str, key: str, decision: str) -> QPushButton:
        button = QPushButton(button_text(ui_text(key, self.lang)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False, d=decision: self._answer(d))
        box.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        return button

    def ask_expert(self) -> None:
        """Ask the Expert...: the expert's dialog; after an acceptance the question ends with "expert" so the caller
        asks again with the entry as accepted and the verdict shown."""
        from orchestrator.gui.expert_dialog import ask_expert
        dialog = ask_expert(self, self.framework, self.pending.entry, self.lang)
        if dialog.accepted_entry is not None:
            self.accepted_entry, self.verdict_lines = dialog.accepted_entry, list(dialog.verdict_lines)
            self._answer("expert")

    def _answer(self, decision: str) -> None:
        self.decision = decision
        self.accept()

    def reject(self) -> None:   # Escape or closing the window: the field stays empty
        self.decision = "skip"
        super().reject()


def ask_claim(parent: Any, pending: Any, lang: Optional[str] = None, *, can_confirm: bool = True) -> str:
    """The person's answer to one pending value ("use", "confirm" or "skip") without *Ask the Expert...*;
    `can_confirm` False: Ditto's archive is not open, so the entry cannot be confirmed from here. The module wizard
    asks through claim_answer since step 3c-4c."""
    return claim_answer(parent, pending, None, lang, can_confirm=can_confirm).decision


def claim_answer(parent: Any, pending: Any, framework: Any, lang: Optional[str] = None, *, can_confirm: bool = True,
                 verdict: Optional[List[str]] = None) -> ClaimQuestionDialog:
    """The question with *Ask the Expert...* (`framework` given); the closed dialog holds `decision` ("use",
    "confirm", "skip" or "expert"), and after "expert" `accepted_entry` and `verdict_lines`."""
    dialog = ClaimQuestionDialog(pending, parent, lang, can_confirm=can_confirm, framework=framework, verdict=verdict)
    dialog.exec()
    return dialog


__all__ = ["ClaimQuestionDialog", "ask_claim", "claim_answer", "question_text"]
