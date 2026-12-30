#!/usr/bin/env python3
"""
Confirmation of Ditto's tool calls in the GUI.

Ditto's tool loop runs in a worker thread, but dialogs belong to the GUI thread. ToolConfirmation.confirm()
can be called from any thread: the question is shown as a modal dialog on the GUI thread while the calling
thread waits. Closing the owner answers every open and later question with "no", so a worker never hangs.
"""

import threading
from typing import Any, Optional

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from orchestrator.tools.confirmation import MAX_FRAMEWORK, CallTooLong, describe_call, in_window, title_text
from orchestrator.tools.confirm_channel import asks_through
from orchestrator.tools.registry import current_grant_offer, current_question
from orchestrator.utils.localization import ui_text
from orchestrator.utils.logging import get_logger

logger = get_logger("ToolConfirmation")

LONG_QUESTION = 1500  # characters: a longer question (up to 16,000) is shown in a scrollable dialog, whole
ALWAYS = 2            # the long dialog's result code for "Allow and do not ask again..."


class QuestionDialog(QDialog):
    """The dialog of a long question; `always_button` is its "Allow and do not ask again..." (None without an offer)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.always_button: Optional[QPushButton] = None


def long_question_dialog(parent: Optional[QWidget], title: str, text: str, offer=None):
    """(dialog, allow button) for a long question: the whole text read-only and scrollable (plain text, never rich
    text), "Deny" the default and the Escape answer. With an offer the dialog also has "Allow and do not ask
    again..." (dialog.always_button), which ends it with the result code ALWAYS."""
    dialog = QuestionDialog(parent)
    dialog.setWindowTitle(ui_text("ask_tool.title", title=title))
    layout = QVBoxLayout(dialog)
    view = QPlainTextEdit(dialog)
    view.setReadOnly(True)
    view.setPlainText(text)
    view.setMinimumSize(640, 420)
    layout.addWidget(view)
    layout.addWidget(QLabel(ui_text("ask_tool.ask"), dialog))
    buttons = QDialogButtonBox(dialog)
    allow = QPushButton(ui_text("ask_tool.allow"), dialog)
    deny = QPushButton(ui_text("ask_tool.deny"), dialog)
    buttons.addButton(allow, QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.addButton(deny, QDialogButtonBox.ButtonRole.RejectRole)
    allow.setAutoDefault(False)
    deny.setDefault(True)
    if offer is not None:
        always = QPushButton(ui_text("ask_tool.always"), dialog)
        always.setAutoDefault(False)
        buttons.addButton(always, QDialogButtonBox.ButtonRole.ActionRole)
        always.clicked.connect(lambda: dialog.done(ALWAYS))
        dialog.always_button = always
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return dialog, allow


class _Question:
    def __init__(self, title: str, text: str, offer=None):
        self.title = title
        self.text = text
        self.offer = offer  # "do not ask again" the framework may offer for this call (grants.GrantOffer)
        self.answer = False
        self.done = threading.Event()


class ToolConfirmation(QObject):
    """Create it on the GUI thread; pass its confirm method as the ToolContext's confirm callback."""

    _asked = Signal(object)

    def __init__(self, parent: Optional[QObject] = None, actor: str = "Ditto"):
        super().__init__(parent)
        self.actor = actor
        self._gui_thread = threading.get_ident()
        self._closed = threading.Event()
        self._asked.connect(self._show, Qt.ConnectionType.QueuedConnection)

    @asks_through("framework-gui")   # the audit log records which channel a confirmation came from
    def confirm(self, spec: Any, inp: Any):
        """The user's answer for one tool call: title and every argument are shown. Blocks until answered. True,
        False, or grants.GrantChoice for "allow and do not ask again" (offered where the framework can)."""
        if self._closed.is_set():
            return False
        try:
            # The registry's question (with repaired values marked) when it asks; it is what the audit log hashes.
            text = in_window(current_question()) or describe_call(spec, inp.model_dump(mode="json"), actor=self.actor,
                                                                  limit=MAX_FRAMEWORK)
        except CallTooLong as e:
            logger.warning(str(e))
            return False
        offer = current_grant_offer()
        title = title_text(spec.name, spec.title)
        if threading.get_ident() == self._gui_thread:
            return self.ask_user(title, text, offer) if offer is not None else self.ask_user(title, text)
        question = _Question(title, text, offer)
        self._asked.emit(question)
        while not question.done.wait(0.1):
            if self._closed.is_set():
                return False
        return question.answer

    def _show(self, question: _Question) -> None:  # GUI thread
        try:
            if not self._closed.is_set():
                question.answer = (self.ask_user(question.title, question.text, question.offer)
                                   if question.offer is not None else self.ask_user(question.title, question.text))
        except Exception as e:
            logger.error(f"Confirmation dialog failed: {e}")
            question.answer = False
        finally:
            question.done.set()

    def ask_user(self, title: str, text: str, offer=None):
        """The modal question; "Deny" is the default and the Escape answer. A long question is shown whole in a
        scrollable dialog. With an offer, "Allow and do not ask again..." shows its warning and asks how wide and
        for how long."""
        owner = self.parent()
        parent = owner if isinstance(owner, QWidget) else None
        if len(text) > LONG_QUESTION:
            dialog, _ = long_question_dialog(parent, title, text, offer)
            result = dialog.exec()
            if offer is not None and result == ALWAYS:
                return self._always(title, text, offer)
            return result == QDialog.DialogCode.Accepted
        box = QMessageBox(parent)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(ui_text("ask_tool.title", title=title))
        box.setTextFormat(Qt.TextFormat.PlainText)  # arguments come from the model: never rich text
        box.setText(f"{text}\n\n{ui_text('ask_tool.ask')}")
        box.addButton(ui_text("ask_tool.allow"), QMessageBox.ButtonRole.AcceptRole)
        always = box.addButton(ui_text("ask_tool.always"),
                               QMessageBox.ButtonRole.YesRole) if offer is not None else None
        deny = box.addButton(ui_text("ask_tool.deny"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(deny)
        box.setEscapeButton(deny)
        box.exec()
        clicked = box.clickedButton()
        if always is not None and clicked is always:
            return self._always(title, text, offer)
        return clicked is not None and box.buttonRole(clicked) == QMessageBox.ButtonRole.AcceptRole

    def _always(self, title: str, text: str, offer):
        """"Allow and do not ask again...": the width and duration with the warning; backing out asks once more,
        without the offer."""
        from orchestrator.gui.approvals_window import choose_grant
        from orchestrator.tools.grants import GrantChoice
        owner = self.parent()
        parent = owner if isinstance(owner, QWidget) else None
        choice = choose_grant(offer, parent)
        return GrantChoice(*choice) if choice else self.ask_user(title, text, None)

    def close(self) -> None:
        """Answers open and later questions with "no" (e.g. when the window closes)."""
        self._closed.set()

