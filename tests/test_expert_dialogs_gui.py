"""
Ask the Expert... by mouse (orchestrator/gui/expert_dialog.py; DESIGN, Ditto as the pilot in the module wizard, step
3c-4c, decision round 130): the numbers have no default and the plan is built off the GUI thread once they stand, the
click on Ask the Expert is the yes, the verdict comes with its cost, Accept and Accept the Corrected Value run off the
GUI thread; the question before an unconfirmed claim opens it and, after an acceptance, is asked again with the
verdict shown and the entry as accepted; the archive window opens it for a selected unconfirmed entry.
"""

import threading
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from orchestrator.Core import archive_expert, archive_expert_call as expert_call  # noqa: E402
from orchestrator.llm.model_prices import Cost  # noqa: E402
from test_ditto_archive_gui import FakeArchive, make_entry, make_window, select, wait_until  # noqa: E402,F401
from test_expert_dialogs import VERDICT, check, confirmed, plan_of  # noqa: E402
from test_pilot_claims import entry  # noqa: E402
from test_pilot_claims_gui import answers, pending_proposal  # noqa: E402
from test_format_form_gui import tab_of  # noqa: E402
from test_gui_build import MODULE, wizard  # noqa: E402,F401


@pytest.fixture
def expert(monkeypatch):
    """The expert usable; plan, ask and accept recorded with the thread they ran on."""
    calls = []
    gui = threading.get_ident()
    state = SimpleNamespace(web=expert_call.WEB_NONE, calls=calls, coverage="covers")

    def note(*what):
        calls.append((*what, threading.get_ident() == gui))
    monkeypatch.setattr(archive_expert, "check_for", lambda fw, *a, **k: check())
    monkeypatch.setattr(expert_call, "web_mode", lambda fw, c: state.web)

    def plan(fw, the_entry, max_output, max_searches=0, expert_check=None, actor=None, refresh_balance=False):
        note("plan", max_output, max_searches)
        the_plan = plan_of(the_entry, state.web)
        the_plan.coverage = state.coverage
        return the_plan

    def ask(fw, the_plan, actor, execute_tool=None, cancelled=None, without_balance=False):
        note("ask", actor, execute_tool is not None)
        state.without_balance = without_balance
        return expert_call.ExpertResult(VERDICT, Cost(0.01, ["Cost: $0.0100."]))

    def accept(fw, entry_id, result, actor, use_corrected=False):
        note("accept", actor, use_corrected)
        return confirmed(entry())
    monkeypatch.setattr(expert_call, "plan", plan)
    monkeypatch.setattr(expert_call, "ask", ask)
    monkeypatch.setattr(expert_call, "accept", accept)
    return state


def dialog_of(qapp, framework=None, lang="en"):
    from orchestrator.gui.expert_dialog import ExpertDialog
    dialog = ExpertDialog(framework or SimpleNamespace(), entry(), None, lang)
    wait_until(qapp, lambda: dialog.check is not None)
    return dialog


class TestTheDialog:

    def test_no_number_no_plan_and_the_plan_is_built_off_the_gui_thread(self, qapp, expert):
        dialog = dialog_of(qapp)
        try:
            assert "hailo:hailo8/quantizations" in dialog.lbl_entry.text()
            assert "The expert: anthropic:claude-opus-5-5" in dialog.lbl_check.text()
            assert dialog.spin_output.value() == 0 and dialog.spin_output.text() == "not set"
            assert not dialog.spin_searches.isVisibleTo(dialog), "no search: no second number"
            dialog.build_plan()
            assert "Enter the numbers" in dialog.lbl_plan.text() and not dialog.btn_ask.isEnabled()
            assert not any(c[0] == "plan" for c in expert.calls)
            dialog.spin_output.setValue(2_000)
            wait_until(qapp, lambda: dialog.btn_ask.isEnabled())
            assert ("plan", 2_000, 0, False) in expert.calls
            assert "SENT TEXT" in dialog.lbl_plan.text() and "at most $0.0200" in dialog.lbl_plan.text()
        finally:
            dialog.close()

    def test_a_searching_expert_needs_the_second_number_too(self, qapp, expert):
        expert.web = expert_call.WEB_PROVIDER
        dialog = dialog_of(qapp)
        try:
            assert dialog.spin_searches.isVisibleTo(dialog)
            dialog.spin_output.setValue(1_000)
            dialog.build_plan()
            assert not any(c[0] == "plan" for c in expert.calls) and not dialog.btn_ask.isEnabled()
            dialog.spin_searches.setValue(3)
            wait_until(qapp, lambda: dialog.btn_ask.isEnabled())
            assert ("plan", 1_000, 3, False) in expert.calls
        finally:
            dialog.close()

    def test_ask_then_accept_the_corrected_value_off_the_gui_thread(self, qapp, expert):
        dialog = dialog_of(qapp)
        try:
            dialog.spin_output.setValue(1_000)
            wait_until(qapp, lambda: dialog.btn_ask.isEnabled())
            dialog.btn_ask.click()
            wait_until(qapp, lambda: dialog.expert_result is not None)
            assert ("ask", "gui", False, False) in expert.calls
            assert "Verdict: doubtful" in dialog.lbl_result.text() and "Cost: $0.0100" in dialog.lbl_result.text()
            assert dialog.btn_accept.isEnabled() and dialog.btn_accept_corrected.isEnabled()
            assert not dialog.btn_ask.isEnabled() and not dialog.spin_output.isEnabled()
            dialog.btn_accept_corrected.click()
            wait_until(qapp, lambda: dialog.accepted_entry is not None)
            assert ("accept", "gui", True, False) in expert.calls
            accepted_entry, value = dialog.accepted_entry
            assert accepted_entry.status == "confirmed" and value == "int8"
            assert "Accepted: hailo:hailo8/quantizations" in dialog.lbl_result.text()
        finally:
            dialog.close()

    def test_the_framework_s_search_gets_the_expert_s_searcher(self, qapp, expert, monkeypatch):
        expert.web = expert_call.WEB_FRAMEWORK
        made = []
        monkeypatch.setattr(expert_call, "framework_searcher", lambda fw, confirm: made.append(confirm) or object())
        dialog = dialog_of(qapp)
        try:
            dialog.spin_output.setValue(1_000)
            dialog.spin_searches.setValue(2)
            wait_until(qapp, lambda: dialog.btn_ask.isEnabled())
            dialog.btn_ask.click()
            wait_until(qapp, lambda: dialog.expert_result is not None)
            assert made == [dialog._confirmation.confirm] and ("ask", "gui", True, False) in expert.calls
        finally:
            dialog.close()

    def test_without_a_confirmed_balance_the_person_ticks_it_first(self, qapp, expert):
        expert.coverage = "unknown"
        dialog = dialog_of(qapp)
        try:
            dialog.spin_output.setValue(1_000)
            wait_until(qapp, lambda: dialog.plan is not None)
            assert dialog.chk_without_balance.isVisibleTo(dialog) and not dialog.btn_ask.isEnabled()
            assert "needs your yes to ask without a confirmed balance" in dialog.lbl_plan.text()
            dialog.chk_without_balance.setChecked(True)
            assert dialog.btn_ask.isEnabled()
            dialog.btn_ask.click()
            wait_until(qapp, lambda: dialog.expert_result is not None)
            assert expert.without_balance is True
        finally:
            dialog.close()

    def test_the_dialog_comes_in_german_too(self, qapp, expert):
        dialog = dialog_of(qapp, lang="de")
        try:
            assert dialog.windowTitle() == "Den Experten fragen" and dialog.spin_output.text() == "nicht gesetzt"
        finally:
            dialog.close()


class TestTheQuestion:

    def test_ask_the_expert_ends_the_question_with_the_accepted_entry(self, qapp, monkeypatch):
        from orchestrator.gui import claim_question, expert_dialog
        (pending,) = pending_proposal().pending()
        opened = []

        def ask_expert(parent, framework, the_entry, lang=None):
            opened.append(the_entry.key)
            return SimpleNamespace(accepted_entry=(confirmed(entry()), "int8"), verdict_lines=["Verdict: doubtful"])
        monkeypatch.setattr(expert_dialog, "ask_expert", ask_expert)
        without = claim_question.ClaimQuestionDialog(pending, lang="en")
        try:
            assert not without.btn_expert.isEnabled(), "no framework: nobody to ask"
        finally:
            without.close()
        dialog = claim_question.ClaimQuestionDialog(pending, lang="en", framework=object())
        try:
            assert dialog.btn_expert.isEnabled() and dialog.btn_skip.isDefault()
            dialog.btn_expert.click()
            assert opened == [pending.entry.key] and dialog.decision == "expert"
            assert dialog.accepted_entry is not None
            assert dialog.accepted_entry[1] == "int8" and dialog.verdict_lines == ["Verdict: doubtful"]
        finally:
            dialog.close()

    def test_asked_again_it_shows_the_verdict_and_needs_no_second_confirmation(self, qapp):
        from orchestrator.gui.claim_question import ClaimQuestionDialog
        proposal = pending_proposal()
        (pending,) = proposal.pending()
        proposal.accept_expert(pending, confirmed(entry()), ["int8"])
        dialog = ClaimQuestionDialog(pending, lang="en", framework=object(), verdict=["Verdict: doubtful"])
        try:
            assert dialog.lbl_claim.text().startswith("The expert's verdict, accepted by you:\nVerdict: doubtful")
            assert not dialog.btn_confirm.isEnabled() and not dialog.btn_expert.isEnabled()
            assert dialog.btn_use.isEnabled()
        finally:
            dialog.close()

    def test_the_wizard_asks_again_after_an_acceptance(self, wizard, monkeypatch):  # noqa: F811
        accepted = SimpleNamespace(decision="expert", accepted_entry=(confirmed(entry()), ["int8"]),
                                   verdict_lines=["Verdict: doubtful"])
        wizard.framework_manager = SimpleNamespace(ditto_archive=SimpleNamespace(confirm=lambda entry_id: None))
        asked = answers(monkeypatch, accepted, "use")
        wizard.on_formats_proposed(pending_proposal())
        assert asked == [("quantizations", True), ("quantizations", True)]
        row = tab_of(wizard.formats_form).rows["quantizations"]
        assert row.value() == ["int8"] and "confirmed by you" in row.note.text()


def test_the_archive_window_opens_it_for_an_unconfirmed_entry(qapp, make_window, monkeypatch):  # noqa: F811
    from orchestrator.gui import expert_dialog
    opened = []

    def ask_expert(parent, framework, the_entry, lang=None):
        opened.append(the_entry.id)
        return SimpleNamespace(accepted_entry=(the_entry, None), verdict_lines=[])
    monkeypatch.setattr(expert_dialog, "ask_expert", ask_expert)
    archive = FakeArchive([make_entry(1), make_entry(2, status="confirmed", confirmed_by="person")])
    window = make_window(archive)
    by_id = {e.id: e for e in window.entries}
    unconfirmed = next(i for i, e in enumerate(window.entries) if e.status != "confirmed")
    select(qapp, window, unconfirmed)
    assert window.btn_ask_expert.isEnabled()
    reads = sum(1 for c in archive.calls if c[0] == "entries")
    window.btn_ask_expert.click()
    wait_until(qapp, lambda: sum(1 for c in archive.calls if c[0] == "entries") > reads)
    assert opened and by_id[opened[0]].status == "unconfirmed", "read again after the acceptance"
    select(qapp, window, 1 - unconfirmed)
    assert not window.btn_ask_expert.isEnabled(), "a confirmed entry needs no expert"


def test_the_archive_window_shows_the_balance_and_refreshes_it_off_the_gui_thread(qapp, make_window,  # noqa: F811
                                                                                 monkeypatch):
    from orchestrator.Core import account_balance
    asked = []
    gui = threading.get_ident()

    def balances_for(fw, actor, refresh=False, **_):
        asked.append((actor, refresh, threading.get_ident() == gui))
        return [account_balance.Balance("no_endpoint", "Anthropic", docs="https://platform.claude.com/docs/x",
                                        reason="Anthropic offers no balance over its API.")]
    monkeypatch.setattr(account_balance, "balances_for", balances_for)
    window = make_window(FakeArchive([make_entry(1)]))
    wait_until(qapp, lambda: "offers no balance" in window.lbl_balance.text())
    assert asked[0] == ("gui", False, False) and "Source: https://platform.claude.com" in window.lbl_balance.text()
    window.btn_balance_refresh.click()
    wait_until(qapp, lambda: len(asked) == 2 and window.btn_balance_refresh.isEnabled())
    assert asked[1] == ("gui", True, False)
