#!/usr/bin/env python3
"""
Ask the Expert...: the person asks the expert of Ditto's archive about one entry (`llm-cli ditto archive ask-expert`;
DESIGN, Ditto as the pilot in the module wizard, step 3c-4c, decision round 130). Reached from the question before an
unconfirmed claim (gui/claim_question.py) and from Ditto's archive window for a selected unconfirmed entry.

The dialog shows the entry and the expert's check, then two numbers the person types (the most output tokens, and
where the expert can search the most web searches; no default: the person decides per call). As they change, the plan
is built off the GUI thread (Core/archive_expert_call.plan): what leaves this computer after the privacy filter, the
search and the most the call can cost. *Ask the Expert* is the yes; it is enabled only while the plan of the numbers
shown stands. The verdict comes with its cost; *Accept* confirms the entry with the expert's new sources and *Accept
the Corrected Value* replaces its value (DittoArchive.accept_expert), each off the GUI thread. The framework's web
search for the expert runs under the tool permissions of the caller `expert`, its questions through the GUI's tool
confirmation naming the archive's expert. Every text is plain text.
"""

import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QPushButton, QSpinBox, QVBoxLayout, QWidget

from orchestrator.gui.archive_variant_text import evidence_line
from orchestrator.gui.plain import button_text, one_line, plain_label
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language, joined

PLAN_DELAY_MS = 400   # the plan is built this long after the last change of a number


def entry_text(entry: Any, lang: str) -> str:
    """The entry as the dialog shows it."""
    evidence = "\n".join(f"- {evidence_line(entry, e, lang)}" for e in entry.evidence)
    evidence = evidence or ui_text("pilot.claim.no_evidence", lang)
    return ui_text("expert.entry", lang, entry=one_line(entry.key), text=one_line(entry.text),
                   value=one_line(entry.value or "-"), evidence=evidence)


class ExpertDialog(QDialog):
    """One entry, one call. After an acceptance `accepted_entry` holds (the accepted entry, the corrected value or None) and
    `verdict_lines` the verdict as shown."""

    def __init__(self, framework: Any, entry: Any, parent: Optional[QWidget] = None, lang: Optional[str] = None):
        super().__init__(parent)
        from orchestrator.Core import archive_expert_call as expert_call
        from orchestrator.gui.tool_confirmation import ToolConfirmation
        self._call = expert_call
        self.framework = framework
        self.entry = entry
        self.lang = lang or current_language()
        self.check: Any = None
        self.web = expert_call.WEB_NONE
        self.plan: Any = None
        self.expert_result: Any = None
        # not `accepted`: that name is QDialog's signal, which an attribute would hide
        self.accepted_entry: Optional[Tuple[Any, Optional[str]]] = None
        self.verdict_lines: List[str] = []
        self._plan_generation = 0
        self._searching = False   # whether the expert can search (the second number is asked)
        self._jobs: Dict[object, Callable[[bool, Any], None]] = {}
        self._confirmation = ToolConfirmation(self, actor="The archive's expert")
        self.setObjectName("dlg_archive_expert")
        self.setWindowTitle(self._t("expert.title"))
        self.resize(760, 680)

        layout = QVBoxLayout(self)
        self.lbl_entry = plain_label(entry_text(entry, self.lang), self)
        self.lbl_entry.setObjectName("lbl_expert_entry")
        layout.addWidget(self.lbl_entry)
        self.lbl_check = plain_label(self._t("expert.checking"), self)
        self.lbl_check.setObjectName("lbl_expert_check")
        layout.addWidget(self.lbl_check)

        numbers = QHBoxLayout()
        numbers.addWidget(plain_label(self._t("expert.max_output"), self, wrap=False))
        self.spin_output = self._spin("spin_expert_max_output", expert_call.MAX_OUTPUT_LIMIT, "expert.max_output")
        numbers.addWidget(self.spin_output)
        self.lbl_searches = plain_label(self._t("expert.max_searches"), self, wrap=False)
        numbers.addWidget(self.lbl_searches)
        self.spin_searches = self._spin("spin_expert_max_searches", expert_call.MAX_SEARCHES, "expert.max_searches")
        numbers.addWidget(self.spin_searches)
        numbers.addStretch(1)
        layout.addLayout(numbers)
        self.lbl_searches.setVisible(False)
        self.spin_searches.setVisible(False)

        self.lbl_plan = plain_label(self._t("expert.plan.waiting"), self)
        self.lbl_plan.setObjectName("lbl_expert_plan")
        layout.addWidget(self.lbl_plan, stretch=1)
        # a balance that does not cover the call, or is not known: the person's explicit yes (step 3d)
        self.chk_without_balance = QCheckBox(button_text(self._t("expert.without_balance")), self)
        self.chk_without_balance.setObjectName("chk_expert_without_balance")
        self.chk_without_balance.setVisible(False)
        self.chk_without_balance.toggled.connect(lambda _=False: self._ask_allowed())
        layout.addWidget(self.chk_without_balance)
        self.lbl_result = plain_label("", self)
        self.lbl_result.setObjectName("lbl_expert_result")
        layout.addWidget(self.lbl_result, stretch=1)

        row = QHBoxLayout()
        self.btn_ask = self._button("expert.ask", "btn_expert_ask", self.ask)
        self.btn_accept = self._button("expert.accept", "btn_expert_accept", lambda: self.accept_verdict(False))
        self.btn_accept_corrected = self._button("expert.accept_corrected", "btn_expert_accept_corrected",
                                                 lambda: self.accept_verdict(True))
        self.btn_close = self._button("expert.close", "btn_expert_close", self.close)
        for button in (self.btn_ask, self.btn_accept, self.btn_accept_corrected):
            row.addWidget(button)
            button.setEnabled(False)
        row.addStretch(1)
        row.addWidget(self.btn_close)
        layout.addLayout(row)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(PLAN_DELAY_MS)
        self._timer.timeout.connect(self.build_plan)
        self.spin_output.valueChanged.connect(lambda _=0: self._numbers_changed())
        self.spin_searches.valueChanged.connect(lambda _=0: self._numbers_changed())
        worker_relay().done.connect(self._on_relay, Qt.ConnectionType.QueuedConnection)
        self._start(self._load_check, self._checked)   # after the relay is connected: its answer comes through it

    # --- building blocks ----------------------------------------------------------------------------------------------

    def _t(self, key: str, **values: Any) -> str:
        return ui_text(key, self.lang, **values)

    def _spin(self, name: str, maximum: int, label_key: str) -> QSpinBox:
        """A number the person types; 0 is "not set" (no default: the person decides per call)."""
        spin = QSpinBox(self)
        spin.setObjectName(name)
        spin.setRange(0, maximum)
        spin.setSpecialValueText(self._t("expert.not_set"))
        spin.setAccessibleName(self._t(label_key))
        return spin

    def _button(self, key: str, name: str, slot: Callable[[], Any]) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: slot())
        return button

    def _start(self, work: Callable[[], Any], then: Callable[[bool, Any], None]) -> None:
        """Runs `work` in a worker thread; `then(ok, value_or_error)` runs in the GUI thread with its result."""
        token, relay = object(), worker_relay()
        self._jobs[token] = then

        def run() -> None:
            try:
                result: Any = (True, work())
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                result = (False, e)
            relay.done.emit(token, result)

        threading.Thread(target=run, name="archive-expert", daemon=True).start()

    def _on_relay(self, token: object, result: Any) -> None:
        then = self._jobs.pop(token, None)
        if then is not None:
            ok, value = result
            then(ok, value)

    # --- the check, the numbers and the plan --------------------------------------------------------------------------

    def _load_check(self) -> Tuple[Any, str]:
        from orchestrator.Core import archive_expert
        check = archive_expert.check_for(self.framework)
        return check, self._call.web_mode(self.framework, check) if check.usable else self._call.WEB_NONE

    def _checked(self, ok: bool, value: Any) -> None:
        if not ok:
            self.lbl_check.setText(self._t("expert.plan.failed", reason=one_line(value, self.lang)))
            return
        self.check, self.web = value
        self.lbl_check.setText("\n".join(self.check.lines(self.lang)))
        self._searching = self.check.usable and self.web != self._call.WEB_NONE
        self.lbl_searches.setVisible(self._searching)
        self.spin_searches.setVisible(self._searching)
        self._numbers_changed()

    def _numbers_changed(self) -> None:
        self.plan = None
        self.btn_ask.setEnabled(False)
        self.chk_without_balance.setVisible(False)
        self._plan_generation += 1
        self._timer.start()

    def _numbers(self) -> Optional[Tuple[int, int]]:
        output = self.spin_output.value()
        searches = self.spin_searches.value() if self._searching else 0
        if not output or (self._searching and not searches):
            return None
        return output, searches

    def build_plan(self) -> None:
        """The plan of the numbers shown (off the GUI thread); a plan of numbers changed since is dropped."""
        numbers = self._numbers()
        if self.check is None or self.expert_result is not None:
            return
        if not self.check.usable:
            why = in_language(joined(self.check.notes), self.lang)
            self.lbl_plan.setText(self._t("expert.plan.failed", reason=why or "-"))
            return
        if numbers is None:
            self.lbl_plan.setText(self._t("expert.plan.waiting"))
            return
        generation = self._plan_generation
        self.lbl_plan.setText(self._t("expert.plan.building"))

        def done(ok: bool, value: Any) -> None:
            if generation != self._plan_generation or self.expert_result is not None:
                return   # the numbers changed since, or the expert has answered
            if not ok:
                self.lbl_plan.setText(self._t("expert.plan.failed", reason=one_line(value, self.lang)))
                return
            self.plan = value
            self.lbl_plan.setText("\n".join(value.preview_lines(self.lang)))
            self.chk_without_balance.setChecked(False)
            self.chk_without_balance.setVisible(value.needs_consent)
            self._ask_allowed()
        self._start(lambda: self._call.plan(self.framework, self.entry, numbers[0], numbers[1],
                                            expert_check=self.check, actor="gui"), done)

    def _ask_allowed(self) -> None:
        """Ask the Expert is enabled while a plan stands and, where its balance does not cover the call or is not
        known, the person ticked Ask without a confirmed balance."""
        plan = self.plan
        self.btn_ask.setEnabled(plan is not None and self.expert_result is None
                                and (not plan.needs_consent or self.chk_without_balance.isChecked()))

    # --- the call and the verdict -------------------------------------------------------------------------------------

    def ask(self) -> None:
        """Ask the Expert: the plan shown is sent (this click is the person's yes), off the GUI thread."""
        plan = self.plan
        if plan is None:
            return
        without_balance = self.chk_without_balance.isChecked()
        for widget in (self.btn_ask, self.spin_output, self.spin_searches, self.chk_without_balance):
            widget.setEnabled(False)
        self.lbl_result.setText(self._t("expert.asking"))
        searcher = (self._call.framework_searcher(self.framework, self._confirmation.confirm)
                    if plan.web == self._call.WEB_FRAMEWORK else None)

        def done(ok: bool, value: Any) -> None:
            if not ok:
                self.lbl_result.setText(self._t("expert.failed", reason=one_line(value, self.lang)))
                for widget in (self.btn_ask, self.spin_output, self.spin_searches, self.chk_without_balance):
                    widget.setEnabled(True)
                self._ask_allowed()
                return
            self.expert_result = value
            self.verdict_lines = list(value.lines(self.lang))
            self.lbl_result.setText("\n".join(self.verdict_lines))
            verdict = value.verdict
            self.btn_accept.setEnabled(verdict is not None)
            self.btn_accept_corrected.setEnabled(verdict is not None and bool(verdict.corrected_value))
        self._start(lambda: self._call.ask(self.framework, plan, "gui", execute_tool=searcher,
                                           without_balance=without_balance), done)

    def accept_verdict(self, corrected: bool) -> None:
        """Accept (the entry confirmed with the expert's new sources) or Accept the Corrected Value (off the GUI
        thread, the person's own action)."""
        result = self.expert_result
        if result is None or result.verdict is None:
            return
        self.btn_accept.setEnabled(False)
        self.btn_accept_corrected.setEnabled(False)

        def done(ok: bool, value: Any) -> None:
            if not ok:
                failed = self._t("expert.accept_failed", reason=one_line(value, self.lang))
                self.lbl_result.setText("\n".join(self.verdict_lines + ["", failed]))
                self.btn_accept.setEnabled(True)
                self.btn_accept_corrected.setEnabled(bool(result.verdict.corrected_value))
                return
            self.accepted_entry = (value, result.verdict.corrected_value if corrected else None)
            self.lbl_result.setText("\n".join(self.verdict_lines + ["", self._t("expert.accepted",
                                                                                entry=one_line(value.key))]))
        self._start(lambda: self._call.accept(self.framework, self.entry.id, result, "gui", use_corrected=corrected),
                    done)

    def done(self, code: int) -> None:   # closing: open questions of the framework's search are answered "no"
        self._confirmation.close()
        super().done(code)


def ask_expert(parent: Any, framework: Any, entry: Any, lang: Optional[str] = None) -> ExpertDialog:
    """Opens the dialog for `entry` and returns it once closed (its `accepted_entry` and `verdict_lines`)."""
    dialog = ExpertDialog(framework, entry, parent, lang)
    dialog.exec()
    return dialog


__all__ = ["ExpertDialog", "ask_expert", "entry_text"]
