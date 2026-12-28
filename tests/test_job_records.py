"""The records of ended jobs are kept until the person deletes them by hand (DESIGN round 145, "alle hybrid"): in the
CLI (`llm-cli jobs list|delete`) and the GUI (Help > Job Records...), by id, older than N days or all ended ones, the
size shown first, through the rule of deletion and the trash (Core/deletion.py). A running job's record is never
offered, and only the person deletes.
"""

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from orchestrator.Core import job_records
from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.Core.job_service import OUTCOMES, JobError, JobService
from orchestrator.schemas.job_kinds import JobKind, JobState
from orchestrator.tools.spec import DeletionPlan
from tests.audit_double import taken


class Audit:
    def __init__(self):
        self.rows = []

    def record(self, *args, **kwargs):
        taken(*args, **kwargs)
        self.rows.append((args, kwargs))


def _ended(service: JobService, state: JobState = "done", kind: JobKind = "crawl") -> str:
    """A job that ran to its end (`state`), its record written as the service writes it."""
    job = service.create(kind, "cli")
    service.update(job.job_id, state="running")
    service.update(job.job_id, state=state, result={"pages": 3} if state == "done" else None)
    return job.job_id


def _age(service: JobService, job_id: str, days: float) -> None:
    """Makes the record say the job ended `days` ago."""
    assert service.folder is not None
    path = service.folder / OUTCOMES / f"{job_id}.json"
    data = json.loads(path.read_text())
    data["updated"] = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    path.write_text(json.dumps(data))


def _plan(service: JobService, *args, **kwargs) -> DeletionPlan:
    """The deletion list of the picked records, which the test expects to hold some."""
    plan = job_records.deletion_plan(service, *args, **kwargs)
    assert plan is not None
    return plan


@pytest.fixture
def service(tmp_path):
    return JobService(tmp_path / "state" / "jobs")


def test_the_records_list_ended_jobs_with_their_size_and_never_a_running_one(service):
    done, failed = _ended(service), _ended(service, "failed", "hf_download")
    running = service.create("deploy", "cli", state="running").job_id
    records = {r.job_id: r for r in service.records()}
    assert set(records) == {done, failed} and running not in records
    assert records[failed].state == "failed" and records[failed].kind == "hf_download"
    on_disk = sum((folder / f"{done}.json").stat().st_size for folder in (service.folder / OUTCOMES, service.folder))
    assert records[done].size_bytes == on_disk, "the record and its job list entry together"
    with pytest.raises(JobError):
        service.pick_records([running])   # a running job's record is never offered


def test_a_record_whose_summary_says_it_runs_elsewhere_is_not_offered(service):
    job_id = _ended(service)
    summary = service.folder / f"{job_id}.json"
    data = json.loads(summary.read_text())
    data["state"] = "running"
    summary.write_text(json.dumps(data))
    assert service.records() == []


def test_records_are_picked_by_id_older_than_n_days_or_all_ended(service):
    old, new = _ended(service), _ended(service)
    _age(service, old, 40)
    assert [r.job_id for r in service.pick_records([new])] == [new]
    assert [r.job_id for r in service.pick_records(older_than_days=30)] == [old]
    assert {r.job_id for r in service.pick_records()} == {old, new}
    assert service.pick_records([new], older_than_days=30) == []
    with pytest.raises(JobError):
        service.pick_records(["job_0000000000000000"])
    with pytest.raises(JobError):
        service.pick_records(older_than_days=-1)
    plan = _plan(service, older_than_days=30)
    assert [i.kind for i in plan.items] == ["job_record"] and plan.mode_offered == ("trash", "permanent")
    assert plan.total_bytes == service.pick_records([old])[0].size_bytes and old in plan.items[0].speaking_name
    assert job_records.deletion_plan(service, older_than_days=100) is None


def test_only_the_person_deletes_and_only_the_accepted_list(service):
    job_id = _ended(service)
    plan = _plan(service)
    with pytest.raises(PermissionError):
        job_records.delete(service, plan, audit=Audit())
    with pytest.raises(PermissionError):
        job_records.delete(service, accept(plan, "mcp", "permanent"), audit=Audit())   # never an AI
    with pytest.raises(RuntimeError):
        job_records.delete(service, accept(plan, "cli", "permanent"), audit=None)      # audited first, or nothing
    path = service.folder / OUTCOMES / f"{job_id}.json"
    path.write_text(path.read_text() + " ")    # changed since the person saw the list
    with pytest.raises(PlanChanged):
        job_records.delete(service, accept(plan, "cli", "permanent"), audit=Audit())
    assert path.exists()


def test_deleting_for_good_removes_the_record_its_entry_and_the_job_in_memory(service):
    keep, gone = _ended(service), _ended(service)
    plan = _plan(service, [gone])
    audit = Audit()
    result = job_records.delete(service, accept(plan, "cli", "permanent"), audit=audit)
    assert result.done == [plan.items[0].speaking_name] and result.freed_bytes == plan.total_bytes
    assert not (service.folder / OUTCOMES / f"{gone}.json").exists()
    assert not (service.folder / f"{gone}.json").exists()
    assert [r.job_id for r in service.records()] == [keep] and audit.rows
    with pytest.raises(JobError):
        service.get(gone)              # no answer from memory for a deleted record
    assert service.get(keep).state == "done"


def test_the_trash_takes_a_record_and_gives_it_back(service, tmp_path):
    from orchestrator.Core.trash import Trash
    job_id = _ended(service)
    state = tmp_path / "state"
    trash = Trash(state, audit=Audit())
    plan = _plan(service, [job_id])
    result = job_records.delete(service, accept(plan, "gui", "trash"), trash=trash, audit=Audit())
    assert result.trash_ids and service.records() == []
    (entry,) = trash.entries()
    assert entry.kind == "job_record" and entry.label == plan.items[0].speaking_name


# --- the CLI ----------------------------------------------------------------------------------------------------------

def _cli(service, monkeypatch, tmp_path, *args, interactive=False, answers=""):
    from click.testing import CliRunner

    from orchestrator import cli as cli_module
    config = SimpleNamespace(user_state_dir=tmp_path / "state", get=lambda k, d=None: d)
    framework = SimpleNamespace(job_service=service, config=config,
                                tool_registry=SimpleNamespace(audit=Audit(), policy_store=None))
    monkeypatch.setattr(cli_module.FrameworkContext, "require_framework",
                        lambda self: setattr(self, "framework_manager", framework))
    monkeypatch.setattr(cli_module, "_interactive", lambda: interactive)
    monkeypatch.setattr(cli_module, "_person_trash", lambda ctx, state: (None, framework.tool_registry.audit))
    return CliRunner().invoke(cli_module.cli, ["jobs", *args], input=answers, catch_exceptions=False)


def test_the_cli_lists_the_records_with_the_total_size(service, monkeypatch, tmp_path):
    empty = _cli(service, monkeypatch, tmp_path, "list")
    assert "No record of an ended job is kept." in empty.output
    job_id = _ended(service)
    listed = _cli(service, monkeypatch, tmp_path, "list")
    assert listed.exit_code == 0 and job_id in listed.output and "Job records (1," in listed.output


def test_the_cli_deletes_only_after_the_answer_at_a_terminal(service, monkeypatch, tmp_path):
    job_id = _ended(service)
    assert _cli(service, monkeypatch, tmp_path, "delete").exit_code == 2      # name the records
    assert _cli(service, monkeypatch, tmp_path, "delete", "--all-ended", job_id).exit_code == 2
    unknown = _cli(service, monkeypatch, tmp_path, "delete", "job_0000000000000000")
    assert unknown.exit_code == 1 and "No record of an ended job" in unknown.output
    none_old = _cli(service, monkeypatch, tmp_path, "delete", "--older-than", "30")
    assert "No record of an ended job matches." in none_old.output
    no_terminal = _cli(service, monkeypatch, tmp_path, "delete", "--all-ended")
    assert "Nothing was deleted" in no_terminal.output and service.records()
    said_no = _cli(service, monkeypatch, tmp_path, "delete", job_id, interactive=True, answers="1\npermanent\nn\n")
    assert "Nothing was deleted." in said_no.output and service.records()
    done = _cli(service, monkeypatch, tmp_path, "delete", job_id, interactive=True, answers="1\npermanent\ny\n")
    assert "Deleted: Job record" in done.output and service.records() == []


# --- the GUI ----------------------------------------------------------------------------------------------------------

def test_the_window_lists_the_records_and_deletes_by_selection_age_or_all(qapp, service, tmp_path, monkeypatch):
    from orchestrator.gui import deletion_dialog
    from orchestrator.gui import job_records_window as window
    old, new = _ended(service), _ended(service, "cancelled", "deploy")
    _age(service, old, 40)
    told, shown = [], []
    monkeypatch.setattr(window, "plain_box", lambda parent, kind, title, text, **kw: told.append(text))

    def answer(parent, plan, **kw):
        shown.append(plan)
        return accept(plan, "gui", "permanent")
    monkeypatch.setattr(deletion_dialog, "ask_deletion", answer)
    audit = Audit()
    framework = SimpleNamespace(job_service=service, audit=audit,
                                config=SimpleNamespace(user_state_dir=tmp_path / "state", get=lambda k, d=None: d),
                                tool_registry=SimpleNamespace(audit=audit, policy_store=None))
    dialog = window.JobRecordsDialog(framework)
    try:
        assert dialog.table.rowCount() == 2 and "2 records" in dialog.status.text()
        dialog.delete_selected()
        assert told[-1] == "Select the records to delete in the list first." and not shown
        dialog.spin_older.setValue(30)
        dialog.delete_older()
        assert [i.full_path for i in shown[-1].items] == [str(service.folder / OUTCOMES / f"{old}.json")]
        first = dialog.table.item(0, 0)
        assert dialog.table.rowCount() == 1 and first is not None and first.text() == new
        dialog.table.selectRow(0)
        dialog.delete_selected()
        assert dialog.table.rowCount() == 0 and dialog.status.text().startswith("1 records")
        assert not dialog.btn_all.isEnabled()
    finally:
        dialog.close()


def test_the_window_needs_the_job_folder(qapp):
    from orchestrator.gui.job_records_window import JobRecordsDialog
    with pytest.raises(RuntimeError):
        JobRecordsDialog(SimpleNamespace(job_service=JobService()))
