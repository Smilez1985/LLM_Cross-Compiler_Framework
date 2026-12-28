"""The person's way through the move of their records into the store service llmcf-store, part (4e-3) of step 4 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): the move is offered only where it can
happen, begins by itself until the person answers no, a running process follows it, the old copy goes only with the
person's yes to its deletion plan, and Mojo says where the records are and what still waits.

The person's own records on a disk of their own and a RecordHost reached in this process, with the real marker in the
person's folder at it."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.store_service import client, marker, move_flow, records_move_flow, vault_move_flow
from orchestrator.store_service.records_switch import WRITERS, person_audit
from tests.test_doctor_fixes import run_cli
from tests.test_store_move_flow import _cli_at_start, _until
from tests.test_store_records_move import KEY, Own
from tests.test_store_runs import Service

AT_START = "Your records can move into the store service llmcf-store now"


class Config(dict):
    def __init__(self, own):
        super().__init__(cache_dir=str(own.cache), logs_dir=str(own.logs))
        self.user_state_dir, self.config_dir = str(own.state), None


@pytest.fixture
def here(tmp_path, memory_keyring, monkeypatch):
    """The service set up and answering on this computer; the person's folder at it is data/alice."""
    from orchestrator.Core.secrets_manager import SecretsManager
    from orchestrator.Core.vault_key import AUDIT_KEY_ID
    memory_keyring.store[(SecretsManager.SERVICE_ID, AUDIT_KEY_ID)] = KEY.decode()
    own, service = Own(tmp_path / "own"), Service(tmp_path / "data")
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(own.state))
    monkeypatch.setattr(client, "supported_here", lambda: True)
    monkeypatch.setattr(client, "account_present", lambda: True)
    monkeypatch.setattr(client, "call", service)
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(marker, "own_name", lambda: "alice")
    monkeypatch.setattr(marker.protocol, "default_data_root", lambda: tmp_path / "data")
    for other in (move_flow, vault_move_flow):   # only the records' move is due
        monkeypatch.setattr(other, "why_not", lambda framework: "not in this test")
    config = Config(own)
    audit = person_audit(own.state, lambda: KEY, actor="gui")
    framework = SimpleNamespace(config=config, secrets_manager=None, logger=None, rag_manager=None,
                                resolve_path=lambda value: Path(value), tool_registry=SimpleNamespace(audit=audit))
    return SimpleNamespace(fw=framework, own=own, service=service, audit=audit)


@pytest.fixture
def filled(here):
    """The same with a record of every kind."""
    own = here.own
    own.request("req_1")
    own.build("req_1_001", "compiling", "done")
    own.job({"answer": 42})
    own.proposal()
    own.benchmark()
    own.line("the framework started")
    here.audit.record("gui", "deploy", "change", "allow", "ok")
    return here


def trash_of(here):
    from orchestrator.Core.trash import Trash
    return Trash(here.own.state)


def test_the_move_is_offered_only_where_it_can_happen(filled, monkeypatch):
    fw, own = filled.fw, filled.own
    offered = records_move_flow.offer(fw)
    assert offered is not None and offered.own_bytes > 0
    assert records_move_flow.old_copy_plan(fw) is None, "nothing is offered for deletion before the move"
    filled.service.down = True
    assert records_move_flow.offer(fw) is None and "does not answer" in records_move_flow.why_not(fw)
    filled.service.down = False
    from orchestrator.utils import process_identity
    pid, started = process_identity.this_process()
    own.request("req_2", status="building", end_reason=None, ended=None, pid=pid, process_started=started)
    assert "after its end" in records_move_flow.why_not(fw) and not records_move_flow.due_at_start(fw)
    assert not records_move_flow.declined_at_start(), "a build that holds it back is no answer"
    monkeypatch.setattr(client, "account_present", lambda: False)
    with pytest.raises(records_move_flow.NoMove, match="not set up"):
        records_move_flow.run_move(fw)


def test_the_records_move_and_a_running_process_follows(filled):
    phases = []
    marker_ = records_move_flow.run_move(filled.fw, lambda phase, done, total: phases.append(phase))
    assert set(phases) == set(records_move_flow.KINDS) and records_move_flow.moved(filled.fw)
    assert records_move_flow.moved_count(marker_) >= 7 and records_move_flow.not_taken_text(marker_) == ""
    before = filled.own.files()
    filled.audit.record("gui", "deploy", "change", "allow", "ok", detail="after the move")
    assert filled.service.audit()[0]["detail"] == "after the move" and filled.own.files() == before
    assert "already" in records_move_flow.why_not(filled.fw)


def test_a_failed_move_is_no_answer(filled, monkeypatch):
    def broken(op, **fields):
        if op == "records.move_finish":
            raise client.StoreRefused("move_failed", "the disk is full")
        return filled.service(op, **fields)
    monkeypatch.setattr(client, "call", broken)
    with pytest.raises(records_move_flow.RecordsMoveFailed, match="disk is full"):
        records_move_flow.run_move(filled.fw)
    assert not records_move_flow.moved(filled.fw) and records_move_flow.due_at_start(filled.fw)


def test_what_the_service_did_not_take_is_named_to_the_person():
    told = records_move_flow.not_taken_text(
        {"refused": {"benchmark": 2}, "not_taken": [{"id": "b1", "reason": "no id"}]})
    assert told == "your benchmark results: 2 [b1 (no id)]"
    assert records_move_flow.phase_text("build", 3, 0) == "Handing over your builds with their logs: 3"


# --- the old copy -----------------------------------------------------------------------------------------------------

def test_the_old_copy_goes_only_with_the_persons_yes_and_its_audit(filled):
    fw, own = filled.fw, filled.own
    records_move_flow.run_move(fw)
    plan = records_move_flow.old_copy_plan(fw)
    assert plan is not None and all(item.kind == records_move_flow.KIND for item in plan.items)
    names = {item.file_name for item in plan.items}
    assert {"build_requests", "build_records", "build_logs", "outcomes", "client_proposals.json", "benchmarks",
            "audit.db", "audit.db.anchor", "framework.log"} <= names
    with pytest.raises(PermissionError):
        records_move_flow.delete_old_copy(fw, plan, audit=filled.audit)
    with pytest.raises(PermissionError):   # Ditto's window is no person's deletion of the records
        records_move_flow.delete_old_copy(fw, accept(plan, "framework"), trash=trash_of(filled), audit=filled.audit)
    filled.service.down = True
    with pytest.raises(RuntimeError, match="nothing was deleted"):   # the service keeps the audit log
        records_move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=filled.audit)
    filled.service.down = False
    own.line("a line more")
    with pytest.raises(PlanChanged):
        records_move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=filled.audit)
    plan = records_move_flow.old_copy_plan(fw)
    result = records_move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=filled.audit)
    assert result.done and result.freed_bytes and records_move_flow.old_copy_plan(fw) is None
    assert filled.service.audit()[0]["outcome"] == "old_copy_deleted"
    from orchestrator.store_service.builds_switch import builds_of
    assert builds_of(fw.config, own.cache).records()[0]["build_id"] == "req_1_001", "the service has them"


def test_the_old_copy_can_be_restored_from_the_trash(filled):
    fw, own = filled.fw, filled.own
    records_move_flow.run_move(fw)
    before, trash = own.files(), trash_of(filled)
    plan = records_move_flow.old_copy_plan(fw)
    result = records_move_flow.delete_old_copy(fw, accept(plan, "gui", "trash"), trash=trash, audit=filled.audit)
    assert result.done and len(result.trash_ids) == len(plan.items) and records_move_flow.old_copy_plan(fw) is None
    for entry in result.trash_ids:
        trash.restore(entry, "gui")
    after = own.files()
    assert {name: after.get(name) for name in before} == before


def test_the_plan_says_which_records_are_only_there(filled, monkeypatch):
    records_move_flow.run_move(filled.fw)
    path = filled.service.folder / marker.RECORDS_MARKER
    path.write_text(json.dumps({**json.loads(path.read_text()), "refused": {"benchmark": 1}}))
    plan = records_move_flow.old_copy_plan(filled.fw)
    (told,) = [item.what for item in plan.items if "only here" in item.what]
    assert told.startswith("your benchmark results") and "1 of them" in told


def test_the_old_copy_stays_while_another_program_changes_it(filled):
    from orchestrator.utils.file_lock import file_lock
    records_move_flow.run_move(filled.fw)
    plan = records_move_flow.old_copy_plan(filled.fw)
    with file_lock(filled.own.state / WRITERS):
        with pytest.raises(RuntimeError, match="still in use"):
            records_move_flow.delete_old_copy(filled.fw, accept(plan, "cli", "permanent"), audit=filled.audit,
                                              lock_wait=0.1)
    assert (filled.own.state / "audit.db").is_file()


# --- the command line -------------------------------------------------------------------------------------------------

def test_the_command_line_moves_with_the_persons_answers(filled, monkeypatch):
    fw = filled.fw
    _, out = run_cli(fw, monkeypatch, "logs", "delete-old")
    assert "records did not move" in out
    _, out = run_cli(fw, monkeypatch, "logs", "move")
    assert "Nothing was moved" in out and not records_move_flow.moved(fw), "without a terminal nothing is asked"
    _, out = run_cli(fw, monkeypatch, "logs", "move", terminal=True, answer="n\n")
    assert "Nothing was moved" in out and records_move_flow.declined_at_start()
    _, out = run_cli(fw, monkeypatch, "logs", "move", terminal=True, answer="y\ny\npermanent\ny\n")
    assert "entries compared" in out and "Deleted: audit.db (old copy)" in out
    assert records_move_flow.moved(fw) and not (filled.own.state / "audit.db").exists()
    _, out = run_cli(fw, monkeypatch, "logs", "delete-old")
    assert "no old copy of your records" in out
    result, out = run_cli(fw, monkeypatch, "logs", "move")
    assert "already" in out and result.exit_code == 0


def test_the_move_begins_at_a_terminal_until_the_person_answers_no(filled, monkeypatch):
    fw = filled.fw
    _, out = _cli_at_start(fw, monkeypatch, "logs", "delete-old")
    assert AT_START not in out, "a script, Ditto or a pipe is never asked"
    _, out = _cli_at_start(fw, monkeypatch, "logs", "move", terminal=True, answer="n\n")
    assert AT_START not in out, "the command that moves asks itself"
    (filled.own.state / records_move_flow.START_RECORD).unlink()
    _, out = _cli_at_start(fw, monkeypatch, "logs", "delete-old", terminal=True, answer="n\n")
    assert AT_START in out and records_move_flow.declined_at_start() and not vault_move_flow.declined_at_start()
    _, out = _cli_at_start(fw, monkeypatch, "logs", "delete-old", terminal=True)
    assert AT_START not in out


# --- the windows ------------------------------------------------------------------------------------------------------

def start_and_wait(qapp):
    def run(self):
        self.btn_start.click()
        _until(qapp, lambda: self._token is None and bool(self.result_label.text()))
        return 0
    return run


def test_one_window_offers_every_move_that_is_due(qapp, filled, monkeypatch):
    from PySide6.QtWidgets import QWidget

    from orchestrator.gui.knowledge_move_dialog import KNOWLEDGE, RECORDS, VAULT, KnowledgeMoveDialog
    from orchestrator.gui.knowledge_move_dialog import offer_move_at_start
    monkeypatch.setattr(vault_move_flow, "why_not", lambda framework: "")
    monkeypatch.setattr(vault_move_flow, "offer", lambda framework: vault_move_flow.VaultOffer(2, "secrets.store"))

    def failing(framework, progress=None):
        raise vault_move_flow.VaultMoveFailed("the vault is locked")
    monkeypatch.setattr(vault_move_flow, "run_move", failing)

    class Window(QWidget):
        framework = filled.fw
    window, seen = Window(), []

    def both(self):
        seen.append(self)
        assert self.shown() == [VAULT, RECORDS]
        assert self.ticks[KNOWLEDGE].isHidden() and not self.ticks[RECORDS].isHidden()
        assert "what is ticked below" in self.at_start.text() and "your build requests" in self.intros[RECORDS].text()
        start_and_wait(qapp)(self)
        text = self.result_label.text()
        assert "vault is locked" in text and "your records are kept in llmcf-store now" in text
        assert not self.old_buttons[RECORDS].isHidden() and self.old_buttons[VAULT].isHidden()
        assert self.btn_start.isEnabled() and not self.ticks[RECORDS].isEnabled(), "the vault can be tried again"
        return 0
    monkeypatch.setattr(KnowledgeMoveDialog, "exec", both)
    offer_move_at_start(window, lang="en")
    assert seen and records_move_flow.moved(filled.fw) and not vault_move_flow.declined_at_start()


def test_the_log_window_offers_the_move_and_after_it_the_old_copy(qapp, filled, monkeypatch):
    from orchestrator.gui.knowledge_move_dialog import KnowledgeMoveDialog
    from orchestrator.gui.log_window import FrameworkLogWindow
    from orchestrator.store_service.log_switch import person_log
    from tests.test_deletion_dialog import answer_dialog, boxes
    told = boxes(monkeypatch)
    window = FrameworkLogWindow(person_log(filled.fw.config), lang="en", config=filled.fw.config, framework=filled.fw)

    def settled():
        _until(qapp, lambda: window._ways_token is None and not window.reading)
    try:
        settled()
        assert not window.btn_logs_move.isHidden() and window.btn_logs_delete_old.isHidden()
        monkeypatch.setattr(KnowledgeMoveDialog, "exec", start_and_wait(qapp))
        window.btn_logs_move.click()
        settled()
        assert window.btn_logs_move.isHidden() and not window.btn_logs_delete_old.isHidden()
        assert "llmcf-store" in window.lbl_log_intro.text() and "the framework started" in str(window.entries)
        shown = answer_dialog(monkeypatch, mode="permanent")
        window.btn_logs_delete_old.click()
        settled()
        assert shown and "audit.db" in shown[0] and "Deleted" in told[-1] and window.btn_logs_delete_old.isHidden()
    finally:
        window.close()


# --- Mojo -------------------------------------------------------------------------------------------------------------

def test_mojo_says_where_the_records_are(filled):
    from orchestrator.Core.mojo.checks.store_service import _records_findings
    before, = _records_findings()
    assert "still in your own account" in before.message and before.steps == ("records.move",)
    assert before.fix_hint.endswith("logs move"), "the command line's text names the command"
    records_move_flow.run_move(filled.fw)
    after, = _records_findings()
    assert "Your records moved into llmcf-store" in after.message and "earlier audit log" not in after.message
    filled.service.down = True
    assert _records_findings() == []


def test_mojo_says_what_still_waits_to_be_handed_in(filled):
    from orchestrator.Core.mojo.checks.store_service import waiting_record_findings
    from orchestrator.store_service.runs_client import RUNS, ServiceRuns
    from orchestrator.store_service.waiting import FOLDER, WaitingBenchmarks
    state = filled.own.state
    assert waiting_record_findings(filled.fw) == []
    run = ServiceRuns(state, call=filled.service).open("job", "job_1", {"kind": "deploy"}, {"status": "running"})
    assert waiting_record_findings(filled.fw) == [], "a job that runs is not left behind"
    filled.service.down = True
    run.end({"status": "completed"})
    assert WaitingBenchmarks(state).keep({"id": "b"})
    (state / FOLDER / RUNS / "x.json.unreadable").write_text("?")
    info, warn = waiting_record_findings(filled.fw)
    assert "1 record(s) of builds" in info.message and "1 benchmark result(s)" in info.message
    assert "audit" not in info.message and "1 for record(s) of builds" in warn.message
