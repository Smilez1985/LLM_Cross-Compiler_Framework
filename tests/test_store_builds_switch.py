"""The build requests and the builds with their logs after the person's records moved into the store service
llmcf-store, part (4e-2) of step 4 of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): the
framework's readers find there what its own stores held; a build whose record is not opened does not start; what the
service did not take is handed in; and only the person deletes a log, for good."""

import asyncio
import json
import threading
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import build_log_deletion
from orchestrator.Core.build_history import read_history
from orchestrator.Core.build_logs import joined_lines
from orchestrator.Core.orchestrator import OrchestrationStatus, WorkflowState
from orchestrator.store_service import builds_switch, marker, runs_client
from orchestrator.store_service.build_client import ServiceBuilds, ServiceRequests
from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where
from orchestrator.store_service.runs_client import RunsNotReached, ServiceRuns
from orchestrator.utils.logging import get_logger
from tests.test_build_logs import accept
from tests.test_store_runs import Clock, Service

BUILDING, DONE = OrchestrationStatus.BUILDING, OrchestrationStatus.COMPLETED


class Person:
    """A person whose records are where `place` says, with the service in this process."""

    def __init__(self, root, monkeypatch):
        self.state, self.cache, self.service = root / "state", root / "cache", Service(root / "data")
        self.place, self.clock = SERVICE, Clock()
        monkeypatch.setattr(marker.client, "call", self.service)
        monkeypatch.setattr(runs_client.client, "call", self.service)
        monkeypatch.setattr(runs_client.time, "sleep", self.clock.sleep)
        monkeypatch.setattr(builds_switch, "records_where", lambda: Where(self.place, "for the test"))
        self.config = SimpleNamespace(user_state_dir=self.state, get=lambda key, default=None: str(
            self.cache) if key == "cache_dir" else default)

    @property
    def runs(self):
        return ServiceRuns(self.state, call=self.service, clock=self.clock, sleep=self.clock.sleep)

    def requests(self):
        return ServiceRequests(self.runs)

    def builds(self):
        return ServiceBuilds(self.runs)

    def history(self):
        return read_history(self.config, Path)


@pytest.fixture
def person(tmp_path, monkeypatch):
    return Person(tmp_path, monkeypatch)


def request(name="req_1", **fields):
    return WorkflowState(request_id=name, status=fields.pop("status", OrchestrationStatus.QUEUED),
                         start_time=datetime.now(), summary={"model": "org/m", "target": "Rockchip"}, **fields)


def record(name="req_1_001", **fields):
    return {"build_id": name, "request_id": name.rsplit("_", 1)[0], "model": "org/m", "target": "Rockchip",
            "format": "gguf", "quantization": "Q4_K_M", "board": None, "output_dir": "out", "pid": 1,
            "process_started": 1.0, "started": "2026-12-01T10:00:00", "status": "building", "stage": "x",
            "progress": 5, "end_reason": None, **fields}


def built(person, name="req_1_001", *lines, **fields):
    run = person.builds().open(record(name, **fields))
    for line in lines:
        run.log.append(line)
    run.log.finish()
    run.end(record(name, status="completed", progress=100, end_reason="done", **fields))
    return run


def test_a_request_is_read_as_from_the_own_store(person):
    store, state = person.requests(), request()
    store.begin(state)
    assert [r["request_id"] for r in person.requests().running()] == ["req_1"]
    state.status = BUILDING
    assert store.save(state) and person.requests().get("req_1")["status"] == "building"
    state.status = DONE
    assert not store.save(state), "its end comes once, with everything that belongs to it"
    assert person.requests().get("req_1")["status"] == "building"
    state.end_reason, state.end_time = "done", datetime.now()
    assert store.finish(state) and not store.finish(state) and person.requests().running() == []
    (found,) = person.requests().read()
    assert (found["status"], found["end_reason"], found["summary"]["model"]) == ("completed", "done", "org/m")
    for key in ("started", "ended"):   # local and without a zone, as the framework's own records
        assert abs((datetime.fromisoformat(found[key]) - datetime.now()).total_seconds()) < 60


def test_a_request_whose_program_is_gone_was_interrupted(person):
    person.requests().begin(request())
    (journal,) = person.runs.folder.glob("*.json")
    journal.write_text(json.dumps({**json.loads(journal.read_text()), "pid": 2 ** 22 + 7, "process_started": 1.0}))
    assert person.requests().running() == []
    assert person.requests().read()[0]["status"] == "interrupted"


def test_a_build_whose_record_is_not_opened_does_not_start(person):
    person.service.down = True
    with pytest.raises(RunsNotReached):
        person.builds().open(record())
    from orchestrator.Core.orchestrator import BuildNotRecorded, LLMOrchestrator
    orch = object.__new__(LLMOrchestrator)
    orch.request_store = person.requests()
    with pytest.raises(BuildNotRecorded, match="was not queued"):
        asyncio.run(orch._begin_record(request()))


def test_the_history_shows_the_builds_of_the_service_and_says_when_it_is_away(person):
    store, state = person.requests(), request(status=OrchestrationStatus.QUEUED)
    store.begin(state)
    built(person, "req_1_001", "compiling")
    built(person, "req_2_001")
    history = person.history()
    assert history.place == "llmcf-store" and not history.problem
    assert {r.build_id for r in history.rows()} == {"req_1_001", "req_2_001"}
    details = history.details("req_1")
    assert details is not None and details.request is not None and details.attempts[0]["output_dir"] == "out"
    person.service.down = True
    history = person.history()
    assert "cannot be read now" in history.problem and history.rows() == []


def test_a_continued_build_is_one_line_of_the_history_with_a_log_per_run(person):
    built(person, "req_1_001", "first")
    built(person, "req_1_001", "second", request_id="req_3")
    assert [r["request_id"] for r in person.builds().records()] == ["req_3"]
    assert joined_lines(person.builds().logs_of("req_1_001")) == ["===== req_1_001 =====", "first",
                                                                 "===== req_1_001 =====", "second"]
    assert joined_lines(person.builds().logs_of("req_3")) == ["second"] and person.builds().logs_of("req_9") == []


def test_what_runs_is_known_without_the_service(person):
    run = person.builds().open(record(output_dir="here"))
    person.service.down = True
    assert [(r["build_id"], r["output_dir"]) for r in person.builds().running()] == [("req_1_001", "here")]
    run.end(record(status="failed", end_reason="failed"))
    assert person.builds().running() == []
    person.service.down = False
    assert person.builds().records()[0]["status"] == "failed", "a reader hands in what waited"


def test_a_cancelled_build_ends_when_its_worker_does(person):
    run = person.builds().open(record())
    run.save(record(status="cancelled"))
    run.log.append("the container stops")
    assert person.builds().records()[0]["status"] == "building"
    run.end(record(status="cancelled", end_reason="cancelled"))
    assert person.builds().records()[0]["end_reason"] == "cancelled"
    assert person.builds().logs_of("req_1")[0].lines() == ["the container stops"]


def test_the_service_and_an_ai_read_the_log_of_a_build_of_another_process(person):
    from orchestrator.Core.build_service import BuildService, BuildServiceError
    built(person, "req_1_001", "\x1b[31mred\x1b[0m", f"{Path.home()}/x.gguf")
    service = BuildService(SimpleNamespace(config=person.config, resolve_path=Path, orchestrator=SimpleNamespace(
        _workflows={}, build_engine=SimpleNamespace(get_build_status=lambda b: None))))
    tail = service.log_tail("req_1")
    assert tail.lines[0] == "red" and str(Path.home()) not in tail.lines[1]
    assert service.get_status("req_1").status == "completed"
    person.service.down = True
    for ask in (lambda: service.log_tail("req_1"), lambda: service.get_status("req_1"), service.list_requests):
        with pytest.raises(BuildServiceError, match="cannot be read now"):
            ask()


def engine_of(person, root, submit):
    """A build engine without its set-up, whose records are the person's; `submit` stands for its thread pool."""
    from orchestrator.Core.builder import BuildEngine
    engine = object.__new__(BuildEngine)
    engine.__dict__.update(
        logger=get_logger("t"), _lock=threading.Lock(), _running=set(), _builds={}, _build_targets={}, _records={},
        _settled=set(), max_concurrent_builds=1, _runs={}, builds=person.builds(), cache_dir=root,
        _executor=SimpleNamespace(submit=submit), _validate_build_config=lambda config: None)
    return engine


def test_a_build_that_could_not_start_leaves_none_queued_and_its_opened_record_ends(person, tmp_path):
    from orchestrator.Core.builder import BuildConfiguration, ModelFormat
    config = BuildConfiguration(build_id="req_7_001", timestamp="", model_source="org/m", target_arch="t",
                                target_format=ModelFormat.GGUF, output_dir=str(tmp_path), request_id="req_7")

    def closed(run, config):
        raise RuntimeError("the pool is closed")
    engine = engine_of(person, tmp_path, closed)
    person.service.down = True
    with pytest.raises(RunsNotReached):
        engine.build_model(config)
    assert engine.get_build_status("req_7_001") is None and engine.targets_in_use() == set()
    person.service.down = False
    with pytest.raises(RuntimeError, match="the pool is closed"):
        engine.build_model(config)
    assert engine.get_build_status("req_7_001") is None and engine._runs == {}
    (kept,) = person.builds().records()
    assert kept["status"] == "failed" and "did not start" in kept["error"] and person.builds().running() == []


def test_the_person_deletes_a_log_of_the_service_for_good(person):
    built(person, "req_1_001", "one")
    built(person, "req_2_001", "two")
    person.builds().open(record("req_3_001")).log.append("runs")
    plan = build_log_deletion.deletion_plan(person.config, Path, ["req_1_001"])
    assert plan is not None and tuple(plan.mode_offered) == ("permanent",) and "goes with it" in plan.items[0].what
    with pytest.raises(PermissionError):
        build_log_deletion.delete(person.config, Path, accept(plan, "ditto", "permanent"))
    result = build_log_deletion.delete(person.config, Path, accept(plan, "cli", "permanent"))
    assert result.done == ["Build log req_1_001"] and result.freed_bytes and not result.failed
    assert [log.build_id for log in build_log_deletion.ended_logs(person.config, Path)] == ["req_2_001"]
    assert person.service.audit()[0]["actor"] == "cli"


def test_a_request_stays_with_the_store_that_began_it(person):
    person.place = OWN
    store, state = builds_switch.requests_of(person.config), request()
    store.begin(state)
    person.place = UNKNOWN
    state.status = DONE
    assert store.save(state)
    state.end_reason = "done"
    assert store.finish(state)
    person.place = OWN
    assert store.read()[0]["status"] == "completed" and person.requests().read() == []
