#!/usr/bin/env python3
"""
The GUI's questions for a board that cannot take the root-owned key line (remote/pairing.py TierChooser): asked from
the scan's worker thread in the GUI thread through the one worker relay (gui/worker_relay.py ask_from_worker), each a
plain yes/no question with "No" as the default. The choices come in the order of the offer (key_tiers.offer): the
switch to OpenSSH first, then the weaker tier this board could take (with its warning), then nothing: the board keeps
being reached with its password. The question for the framework's own account on the board (runtime/device/
own_pairing.py) goes the same way, with the person's password asked in a hidden field and the new account's password
shown once with a Copy button. The windows answer every question of this chooser with answer(). The CLI
asks the same choices at the terminal (cli.py _tier_chooser).
"""

from typing import Any, Callable, Optional, Sequence, Tuple

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QInputDialog, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from orchestrator.gui.plain import ask, plain_label
from orchestrator.gui.worker_relay import WorkerQuestion, ask_from_worker, put_to_person
from orchestrator.remote import key_tiers
from orchestrator.remote.pairing import TierChooser
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language


def show_password(parent: Optional[QWidget], title: str, text: str, password: str) -> bool:
    """A password in a read-only field with a Copy button; it goes nowhere else."""
    dialog = QDialog(parent)
    dialog.setObjectName("dlg_own_password")
    dialog.setWindowTitle(title)
    layout, row = QVBoxLayout(dialog), QHBoxLayout()
    layout.addWidget(plain_label(text, dialog))
    field = QLineEdit(password, dialog)
    field.setObjectName("txt_own_password")
    field.setReadOnly(True)
    copy = QPushButton(ui_text("pairing.own.copy"), dialog)
    copy.setObjectName("btn_own_password_copy")
    copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(password))
    row.addWidget(plain_label(ui_text("pairing.own.password_label"), dialog, wrap=False))
    row.addWidget(field, 1)
    row.addWidget(copy)
    layout.addLayout(row)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, dialog)
    buttons.accepted.connect(dialog.accept)
    layout.addWidget(buttons)
    dialog.setMinimumWidth(520)
    try:
        _exec(dialog)
    finally:
        field.clear()
        dialog.deleteLater()
    return True


def choose_one(parent: Optional[QWidget], title: str, text: str, options: Sequence[Tuple[str, str]]) -> str:
    """The word of the option the person takes, the first one the default; "" when they close the question."""
    dialog = QDialog(parent)
    dialog.setObjectName("dlg_choose_one")
    dialog.setWindowTitle(title)
    layout, box = QVBoxLayout(dialog), QComboBox(dialog)
    box.setObjectName("cmb_choose_one")
    for word, label in options:
        box.addItem(label, word)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, dialog)
    buttons.accepted.connect(dialog.accept)
    layout.addWidget(plain_label(text, dialog))
    layout.addWidget(box)
    layout.addWidget(buttons)
    dialog.setMinimumWidth(520)
    try:
        return str(box.currentData()) if _exec(dialog) else ""
    finally:
        dialog.deleteLater()


def _exec(dialog: QDialog) -> int:
    """Shows the dialog modally (tests replace this to answer without a window)."""
    return dialog.exec()


def answer(parent: Optional[QWidget], question: WorkerQuestion) -> None:
    """Asks a question of a worker's GuiTierChooser in the GUI thread, "No" (or no password) the default."""
    def asking() -> Any:
        if question.kind == "show":
            return show_password(parent, question.title, question.text, question.secret)
        if question.kind == "choice":
            return choose_one(parent, question.title, question.text, question.options)
        if question.kind == "secret":
            text, ok = QInputDialog.getText(parent, question.title, question.text, QLineEdit.EchoMode.Password)
            return text if ok else ""
        return ask(parent, question.title, question.text)
    question.reply(asking)


class GuiTierChooser(TierChooser):
    """The person's answers in the GUI; `token` is the receiver's relay token, `stop` ends a wait (Cancel)."""

    def __init__(self, token: object, stop: Optional[Callable[[], Any]] = None,
                 tell: Optional[Callable[[str], None]] = None):
        self.token, self.stop, self._tell = token, stop, tell

    def _ask(self, key: str, **values: Any) -> bool:
        return ask_from_worker(self.token, ui_text("deploy.tier.title"), ui_text(key, **values), stop=self.stop)

    def choose(self, offer: Any) -> str:
        from orchestrator.remote.gate import reason_text
        reason = reason_text(offer.reason)
        if offer.refused:
            self.tell([ui_text("deploy.tier.enterprise")])
        if getattr(offer, "note", ""):
            self.tell([ui_text("deploy.tier.probe_disagrees")])
        # the stored probe's proposal is asked first (still with "No" as the default)
        for choice in (offer.in_order() if hasattr(offer, "in_order") else offer.choices):
            if choice == key_tiers.TIER_PLAIN_LOGIN:
                break
            if self._ask(f"deploy.tier.ask.{choice}", reason=reason):
                return choice
        return key_tiers.TIER_PLAIN_LOGIN

    def confirm(self, title: str, lines: Any) -> bool:
        return self._ask("deploy.tier.ask.plan", plan="\n".join(in_language(line, None) for line in lines))

    def old_server(self, text: str, choices: Any) -> str:
        question = WorkerQuestion(ui_text("boards.sshd.old_title"), in_language(text, None), "choice",
                                  options=[(word, in_language(label, None)) for word, label in choices])
        # no `stop` here: the switch is done, and a Cancel only leaves the old server running
        return put_to_person(self.token, question) or "keep"

    def trust_key(self, check: Any) -> bool:
        return self._ask("deploy.tier.ask.host_key", key_type=check.key_type, fingerprint=check.fingerprint)

    def tell(self, lines: Any) -> None:
        if self._tell is not None:
            for line in lines:
                self._tell(in_language(line, None))

    def agree(self, text: str) -> bool:
        return ask_from_worker(self.token, ui_text("pairing.own.title"), text, stop=self.stop)

    def board_password(self, text: str) -> str:
        return put_to_person(self.token, WorkerQuestion(ui_text("pairing.own.title"), text, "secret"),
                             stop=self.stop) or ""

    def show_password(self, text: str, password: str) -> None:
        # no `stop` here: the account is made, and a Cancel must not swallow its password
        put_to_person(self.token, WorkerQuestion(ui_text("pairing.own.title"), text, "show", password))


__all__ = ["GuiTierChooser", "answer"]
