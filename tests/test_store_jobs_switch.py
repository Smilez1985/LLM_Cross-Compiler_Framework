"""The jobs' records after the person's records moved into the store service llmcf-store, part (4e-2) of step 4 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): a job whose record is not opened does
not start, an ended one answers the same again from there, one that ran while the records moved keeps its outcome, and
only the person deletes a record, for good."""

import asyncio
import json
import time

import pytest

from orchestrator.Core import job_records, job_service
from orchestrator.Core.job_service import JobError, JobService
from orchestrator.Core.job_store import OwnJobs
from orchestrator.store_service.jobs_switch import person_jobs
from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where
from orchestrator.store_service.runs_client import RunsNotReached
from tests.test_build_logs import accept
from tests.test_store_builds_switch import Person


@pytest.fixture
def person(tmp_path, monkeypatch):
    return Person(tmp_path, monkeypatch)


def jobs(person):
    return JobService(person.state / "jobs", store=person_jobs(person.state, where=lambda: Where(person.place, "test")))


def ended(service, result=None):
    job = service.start("crawl", "mcp#session-1", lambda handle: result or {"pages": 3})
    deadline = time.monotonic() + 20
    while not (job.finished and job.stored) and time.monotonic() < deadline:
        time.sleep(0.005)
    assert job.stored
    return job


def let_go(service, monkeypatch):
    monkeypatch.setattr(service, "_clock", lambda: time.monotonic() + 2 * job_service.HOLD_SECONDS)
    with service._lock:
        service._let_go_finished()
    assert service.list() == []


def test_an_ended_job_answers_the_same_from_the_service(person, monkeypatch):
    service = jobs(person)
    job = ended(service)
    let_go(service, monkeypatch)
    for answer in (service.get(job.job_id), service.wait(job.job_id, 0), asyncio.run(service.wait_async(job.job_id, 0)),
                   service.cancel(job.job_id), jobs(person).get(job.job_id)):
        assert answer.state == "done" and answer.result == {"pages": 3}
    assert service.owner_of(job.job_id) == "mcp#session-1" and not (person.state / "jobs").exists()
    assert [s["job_id"] for s in service.summaries()] == [job.job_id]


def test_a_job_whose_record_is_not_opened_does_not_start(person):
    person.service.down = True
    service, ran = jobs(person), []
    with pytest.raises(JobError, match="was not started") as error:
        service.start("crawl", "gui", lambda handle: ran.append(1) or {})
    assert error.value.code == "failed" and not ran and service.list() == []


def test_an_unknown_job_and_one_that_cannot_be_read_now_are_told_apart(person, monkeypatch):
    service = jobs(person)
    job = ended(service)
    let_go(service, monkeypatch)
    with pytest.raises(JobError) as unknown:
        service.get("job_" + "0" * 16)
    assert unknown.value.code == "unknown_id"
    person.service.down = True
    with pytest.raises(JobError, match="cannot be read now") as away:
        service.get(job.job_id)
    assert away.value.code == "failed"


def test_the_end_of_a_job_waits_on_the_disk_while_the_service_is_away(person, monkeypatch):
    service = jobs(person)
    job = service.create("crawl", "gui", state="running")
    person.service.down = True
    service.update(job.job_id, state="done", result={"pages": 4})
    assert job.stored
    let_go(service, monkeypatch)
    person.service.down = False
    person.clock.now += 3600
    assert service.get(job.job_id).result == {"pages": 4}


def test_a_job_that_ran_while_the_records_moved_keeps_its_outcome(person):
    person.place = OWN
    service = jobs(person)
    job, lost = service.create("deploy", "gui", state="running"), service.create("deploy", "gui", state="running")
    assert (person.state / "jobs" / f"{job.job_id}.json").is_file()
    person.place = SERVICE
    service.update(job.job_id, state="waiting_for_approval")
    service.update(job.job_id, state="done", result={"files": 2})
    assert job.stored and OwnJobs(person.state / "jobs").read(job.job_id) is None
    assert jobs(person).get(job.job_id).result == {"files": 2}
    person.service.down = True
    service.update(lost.job_id, state="failed", error={"code": "failed", "message": "no"})
    assert not lost.stored and service.get(lost.job_id).state == "failed", "it stays in memory"


def test_a_place_that_is_not_known_never_writes_into_the_old_copy(person):
    person.place, person.service.down = UNKNOWN, True
    with pytest.raises(JobError):
        jobs(person).create("crawl", "gui")
    assert not (person.state / "jobs").exists()


def test_the_person_deletes_job_records_of_the_service_for_good(person):
    service = jobs(person)
    first, second = ended(service), ended(service)
    running = service.create("crawl", "gui", state="running")
    assert {r.job_id for r in service.records()} == {first.job_id, second.job_id}
    with pytest.raises(JobError):
        job_records.deletion_plan(service, [running.job_id])
    plan = job_records.deletion_plan(service, [first.job_id])
    assert plan is not None and tuple(plan.mode_offered) == ("permanent",)
    with pytest.raises(PermissionError):
        job_records.delete(service, accept(plan, "ditto", "permanent"))
    result = job_records.delete(service, accept(plan, "gui", "permanent"))
    assert len(result.done) == 1 and result.freed_bytes and not result.failed
    assert [r.job_id for r in service.records()] == [second.job_id]
    with pytest.raises(JobError):
        service.get(first.job_id)
    row = next(r for r in person.service.audit() if r["actor"] == "gui")
    assert first.job_id in json.dumps(dict(row))
    person.service.down = True
    with pytest.raises(RunsNotReached):
        service.records()


def test_the_command_line_says_when_the_records_cannot_be_read(person, monkeypatch, tmp_path):
    from tests.test_job_records import _cli
    service = jobs(person)
    job = ended(service)
    listed = _cli(service, monkeypatch, tmp_path, "list")
    assert listed.exit_code == 0 and job.job_id in listed.output
    person.service.down = True
    for args in (("list",), ("delete", "--all-ended")):
        away = _cli(service, monkeypatch, tmp_path, *args)
        assert away.exit_code == 1 and "could not be reached" in " ".join(away.output.split())


def test_the_window_says_when_the_records_cannot_be_read(person, qapp):
    from types import SimpleNamespace

    from orchestrator.gui.job_records_window import JobRecordsDialog
    service = jobs(person)
    job = ended(service)
    window = JobRecordsDialog(SimpleNamespace(job_service=service))
    try:
        first = window.table.item(0, 0)
        assert first is not None and first.text() == job.job_id
        person.service.down = True
        window.reload()
        assert "cannot be read now" in window.status.text() and window.table.rowCount() == 0
    finally:
        window.close()
