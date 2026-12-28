"""The jobs, the fix proposals of AI apps and the benchmark results in the store service llmcf-store, part (4c) of step 4
of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): a job is read back whole; a
proposal passes the framework's checks again and is never changed; a measured result survives an outage."""

import json
from dataclasses import asdict, replace

import pytest

from orchestrator.Core.client_proposals import MAX_PER_REQUEST, ClientProposal, ClientProposalStore, ProposalLimit
from orchestrator.Core.job_service import TERMINAL_STATES, JobService, outcome_of
from orchestrator.runtime.bench import BenchRun
from orchestrator.store_service import client, protocol, run_limits, run_store
from orchestrator.store_service.entries_client import ServiceBenchmarks, ServiceJobs, ServiceProposals
from orchestrator.store_service.runs_client import RunsNotReached, ServiceRuns, fitting
from tests.test_store_runs import TOKEN, Clock, Service

PROPOSAL = ClientProposal("hp_" + "1" * 16, "req_1", "The SDK is missing.", "The image has no SDK.",
                          "Install the SDK again.", 0.7, "HOST", "mcp", client="app 1.0", request="a model",
                          created="2026-12-28T01:00:00+00:00")


@pytest.fixture
def service(tmp_path):
    return Service(tmp_path / "data")


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def runs(service, clock, tmp_path):
    return ServiceRuns(tmp_path / "state", call=service, clock=clock, sleep=clock.sleep)


@pytest.fixture
def jobs(runs):
    return ServiceJobs(runs)


@pytest.fixture
def benchmarks(runs, tmp_path):
    return ServiceBenchmarks(tmp_path / "state", runs)


# --- jobs -------------------------------------------------------------------------------------------------------------

def test_the_service_knows_every_end_of_a_job():
    assert set(run_store.ENDS["job"]) == TERMINAL_STATES | {"interrupted"}


def test_an_ended_job_is_read_back_whole(jobs, runs):
    memory = JobService()
    job = memory.create("deploy", "mcp#session-1", state="running")
    jobs.opened(job)
    assert jobs.read(job.job_id) is None, "it runs"
    memory.update(job.job_id, state="waiting_for_approval", note="asks")
    jobs.changed(job)
    record = runs.run("job", job.job_id)
    assert record is not None and record["state"]["status"] == "waiting_for_approval" and record["running"]
    memory.update(job.job_id, progress=(3, 4, "copying"))
    memory.update(job.job_id, state="failed", result={"external_text": ["a device's words"], "deep": {"a": [{"b": 1}]}},
                  error={"code": "failed", "message": "no room", "notes": ["n"]})
    jobs.changed(job)
    back = jobs.read(job.job_id)
    assert outcome_of(back) == outcome_of(job) and back.stored and back.owner == "mcp#session-1"
    jobs.changed(job)
    assert len(runs.runs("job")) == 1 and not jobs._open


def test_the_job_list_names_no_result_and_no_session(jobs, runs):
    memory = JobService()
    job = memory.create("runtime_build", "mcp#session-1", state="running")
    jobs.opened(job)
    job.end_reason = "done"
    memory.update(job.job_id, state="done", result={"text": "the whole result"})
    jobs.changed(job)
    assert jobs.summaries() == [job.summary()] and "session-1" not in json.dumps(jobs.summaries())
    (listed,) = runs.runs("job")
    assert "result" not in listed["state"] and listed["size"] > 0
    assert jobs.read(job.job_id).result == {"text": "the whole result"}


def test_a_job_whose_program_is_gone_failed_and_says_so(jobs, runs):
    memory = JobService()
    job = memory.create("crawl", "gui", state="running")
    jobs.opened(job)
    path = next(runs.folder.glob("job-*.json"))
    path.write_text(json.dumps(dict(json.loads(path.read_text()), pid=2 ** 22 + 7)))
    assert runs.hand_in() == 1
    back = jobs.read(job.job_id)
    assert back.state == "failed" and "ended before the job did" in back.error["message"]
    assert jobs.summaries()[0]["state"] == "failed" and jobs.summaries()[0]["error"] == "failed"


def test_a_job_never_waits_for_the_service_once_it_runs(jobs, runs, service, clock):
    memory = JobService()
    job = memory.create("crawl", "gui", state="running")
    jobs.opened(job)
    service.down = True
    memory.update(job.job_id, state="done", result={"pages": 3})
    jobs.changed(job)
    assert clock.now == 0
    with pytest.raises(RunsNotReached):
        jobs.opened(memory.create("crawl", "gui"))
    service.down = False
    assert runs.hand_in() == 1 and jobs.read(job.job_id).result == {"pages": 3}


def test_a_result_too_large_never_costs_the_end_of_the_job(jobs, runs):
    memory = JobService()
    job = memory.create("crawl", "gui", state="running")
    jobs.opened(job)
    memory.update(job.job_id, state="done", result={"text": "x" * run_limits.MAX_JOB_STATE}, note="kept")
    jobs.changed(job)
    back = jobs.read(job.job_id)
    assert back.state == "done" and back.result is None and back.note == "kept"
    assert runs.run("job", job.job_id)["state"]["left_out"] == ["result"]
    assert fitting({"status": "x" * 100, "a": 1}, 50) == {"status": "x" * 100, "left_out": ["a"]}
    assert fitting({"status": "ok", "path": runs.folder}, 1000)["path"] == str(runs.folder)


@pytest.mark.parametrize("status", ["completed", "error"])
def test_an_end_of_another_kind_is_no_state_of_a_job(service, status):
    with pytest.raises(client.StoreRefused, match="not be an end"):
        service("records.run_open", kind="job", id="job_1", facts={}, state={"status": status})


def test_a_foreign_job_id_is_not_asked_for(jobs, service):
    service.sent.clear()
    assert jobs.read("../x") is None and service.sent == [] and jobs.read("job_" + "a" * 16) is None


# --- fix proposals ------------------------------------------------------------------------------------------------------

def test_the_proposals_answer_as_the_framework_s_own_store(runs, tmp_path):
    kept, own = ServiceProposals(runs), ClientProposalStore(tmp_path)
    for store in (kept, own):
        for n in range(3):
            store.add(replace(PROPOSAL, proposal_id=f"hp_{n:016d}", request_id=f"req_{n % 2}"))
    assert kept.list() == own.list() and kept.list("req_0") == own.list("req_0") and len(kept.list("req_0")) == 2
    assert kept.count("req_1") == own.count("req_1") == 1 and kept.list("none") == []
    assert kept.add(replace(PROPOSAL, created="")).created


def test_a_build_request_has_a_limit_of_proposals(runs):
    kept = ServiceProposals(runs)
    for n in range(MAX_PER_REQUEST):
        kept.add(replace(PROPOSAL, proposal_id=f"hp_{n:016d}"))
    with pytest.raises(ProposalLimit, match=str(MAX_PER_REQUEST)):
        kept.add(replace(PROPOSAL, proposal_id="hp_x"))
    kept.add(replace(PROPOSAL, proposal_id="hp_x", request_id="req_2"))


def test_a_kept_proposal_never_changes(runs, service):
    kept = ServiceProposals(runs)
    kept.add(PROPOSAL)
    kept.add(PROPOSAL)   # its answer was lost: asked again
    assert kept.list() == [PROPOSAL] and [e["detail"] for e in service.audit()] == [f"kept proposal {PROPOSAL.proposal_id}"]
    with pytest.raises(RunsNotReached, match="never changes"):
        kept.add(replace(PROPOSAL, manual_step="Do something else."))
    for op, fields in (("records.run_update", {"state": {"status": "x"}}), ("records.run_open", {"facts": {}, "state": {}})):
        with pytest.raises(client.StoreRefused, match="kind must be"):
            service(op, kind="proposal", id=PROPOSAL.proposal_id, run=1, ticket="", **fields)
    assert kept.list() == [PROPOSAL]


@pytest.mark.parametrize("changes, reason", [
    ({"manual_step": "sudo rm -rf /"}, "dangerous command"), ({"confidence": 7}, "not valid"),
    ({"summary": ""}, "not valid"), ({"where": "MOON"}, "not valid"), ({"proposed_by": 3}, "must be texts"),
    ({"request_id": "../x"}, "request_id"), ({"more": "x"}, "exactly its fields")])
def test_a_proposal_is_checked_again_in_the_service(service, changes, reason):
    with pytest.raises(client.StoreRefused, match=reason):
        service("records.run_add", kind="proposal", id="hp_1", facts={**asdict(PROPOSAL), **changes})


def test_a_proposal_waits_for_the_service_and_is_never_kept_beside_it(runs, service, clock):
    service.down = True
    with pytest.raises(RunsNotReached, match="did not keep proposal"):
        ServiceProposals(runs).add(PROPOSAL)
    assert clock.now >= client.RESTART_WAIT_SECONDS and not runs.folder.exists()


# --- benchmarks ---------------------------------------------------------------------------------------------------------

def measured(n):
    return asdict(BenchRun(f"bench_{n:012d}", "tier_speed", "a model", "a" * 64, True, "native", "b1", "cpu",
                           prompt_ts=10.5, gen_ts=float(n), at="2026-12-28T01:00:00Z", records=[{"n_gen": 128}]))


def test_the_results_of_the_computer_and_of_boards_are_kept_apart(benchmarks):
    for n in range(7):
        assert benchmarks.keep(measured(n), run_id=f"bench_{n:012d}")
    assert benchmarks.keep({"device_id": "d1", "gen_ts": 3.0}, source="board")
    assert [row["gen_ts"] for row in benchmarks.latest()] == [6.0, 5.0, 4.0, 3.0, 2.0]
    (board,) = benchmarks.latest(source="board")
    assert board["device_id"] == "d1" and benchmarks.run_record(board["run_id"]) == board
    assert benchmarks.run_record("bench_000000000003") == {**measured(3), "source": "computer"}
    assert benchmarks.run_record("bench_none") is None


def test_a_result_measured_during_an_outage_is_handed_in_late(benchmarks, runs, service, clock):
    service.down = True
    assert not benchmarks.keep(measured(1), run_id="bench_000000000001") and clock.now == 0
    assert benchmarks.waiting.count() == 1
    service.down, service.broken = False, True   # the service takes it, but its answer is lost
    benchmarks.hand_in()
    assert benchmarks.waiting.count() == 1
    service.broken = False
    assert benchmarks.keep(measured(2), run_id="bench_000000000002") and benchmarks.waiting.count() == 0
    assert [row["gen_ts"] for row in benchmarks.latest()] == [2.0, 1.0]
    late = runs.run("benchmark", "bench_000000000001")
    assert late["reported_at"] and late["ended"] and not late["running"]


def test_a_waiting_result_the_service_refuses_is_set_aside(benchmarks, service):
    service.down = True
    benchmarks.keep({"gen_ts": 1}, source="moon")
    service.down = False
    assert benchmarks.hand_in().unreadable == 1 and benchmarks.waiting.count() == 0


# --- all of them --------------------------------------------------------------------------------------------------------

def test_the_person_deletes_them_like_every_record(runs, benchmarks):
    ServiceProposals(runs).add(PROPOSAL)
    benchmarks.keep(measured(1), run_id="bench_000000000001")
    assert runs.delete([("proposal", PROPOSAL.proposal_id, 1), ("benchmark", "bench_000000000001", 1)])["deleted"] == 2
    assert ServiceProposals(runs).list() == [] and benchmarks.latest() == []


def test_secrets_are_redacted(runs, benchmarks, service):
    ServiceProposals(runs).add(replace(PROPOSAL, root_cause=f"The token {TOKEN} is wrong."))
    benchmarks.keep({"model": TOKEN})
    assert TOKEN.encode() not in (service.folder / run_store.RUNS_FILE).read_bytes()


def test_only_known_kinds_can_be_picked_by_what_they_are_about(service):
    for fields in ({"kind": "job", "about": "x"}, {"kind": "proposal", "about": 3}, {"kind": "moon"}):
        with pytest.raises(client.StoreRefused, match="about picks|kind must be"):
            service("records.run_list", **fields)
    assert service("records.run_list", kind="proposal", about=None) == protocol.answer(runs=[])
