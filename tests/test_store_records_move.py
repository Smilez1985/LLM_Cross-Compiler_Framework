"""The move of the person's earlier records into the store service llmcf-store, part (4e-1) of step 4 of the account
llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): everything an AI reads moves, checked by
number and sha256, marked as from before the service and only then counted; the earlier audit log keeps its entries and
its finding beside the service's chain; nothing in the person's own account changes, and nothing written meanwhile is
lost."""

import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone

import pytest

from orchestrator.Core import build_records, client_proposals, request_store
from orchestrator.Core.build_logs import BuildLog
from orchestrator.Core.job_service import JobService
from orchestrator.store_service import log_store, records_move, records_move_client, run_store
from orchestrator.store_service.entries_client import ServiceBenchmarks, ServiceJobs, ServiceProposals
from orchestrator.store_service.log_client import ServiceLog
from orchestrator.store_service.record_store import RecordHost
from orchestrator.store_service.records_client import ServiceAudit
from orchestrator.store_service.records_move_client import OwnRecords, RecordsMoveFailed, ServiceRecordsMove
from orchestrator.store_service.runs_client import ServiceRuns
from orchestrator.tools.audit import AuditLog
from orchestrator.utils import framework_log
from tests.test_store_runs import TOKEN, Service

GRANT = "g_" + "1" * 16
KEY = b"k" * 32


class Own:
    """The person's own records on a disk of their own."""

    def __init__(self, root):
        self.state, self.cache, self.logs = root / "state", root / "cache", root / "logs"
        self.audit = AuditLog(self.state / "audit.db", key=KEY)
        self.records = OwnRecords(self.state, self.cache, self.logs, self.audit)
        self.logs.mkdir(parents=True)

    def request(self, name, **fields):
        folder = request_store.requests_dir(self.state)
        folder.mkdir(parents=True, exist_ok=True)
        record = {"request_id": name, "status": "completed", "owner": "gui", "label": "qwen", "summary": {"model": "q"},
                  "program": "gui", "started": "2026-12-01T10:00:00", "ended": "2026-12-01T11:00:00",
                  "end_reason": "done", "pid": 2 ** 22 + 7, "process_started": 1.0, **fields}
        (folder / f"{name}.json").write_text(json.dumps(record))

    def build(self, name, *lines, record=True, **fields):
        facts = {"build_id": name, "request_id": "req_1", "model": "qwen", "target": "Rockchip", "format": "gguf",
                 "quantization": "Q4_K_M", "board": "rk3588", "output_dir": "out", "started": "2026-12-01T10:00:00"}
        if record:
            build_records.write_record(build_records.records_dir(self.cache), {
                **facts, "status": "completed", "end_reason": "done", "pid": 2 ** 22 + 7, "process_started": 1.0,
                "ended": "2026-12-01T11:00:00", **fields})
        if lines:
            log = BuildLog(self.state / "build_logs", facts)
            for line in lines:
                log.append(line)
            log.finish()

    def job(self, result):
        service = JobService(self.state / "jobs")
        job = service.start("deploy", "gui", lambda handle: result)
        service.wait(job.job_id, 20)
        deadline = time.monotonic() + 20
        while not service.records() and time.monotonic() < deadline:
            time.sleep(0.01)
        return job.job_id

    def proposal(self, name="hp_1"):
        store = client_proposals.ClientProposalStore(self.state)
        return store.add(client_proposals.ClientProposal(name, "req_1", "The disk is full", "no space",
                                                         "Free some space on the disk", 0.5, "HOST", "mcp"))

    def benchmark(self, name="bench_0123456789ab"):
        runs = self.state / "benchmarks" / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        (runs / f"{name}.json").write_text(json.dumps({"run_id": name, "gen_ts": 12.5, "at": "2026-12-01T10:00:00Z"}))

    def line(self, message, **fields):
        with open(self.logs / framework_log.FRAMEWORK_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"timestamp": datetime.now().isoformat(), "level": "INFO", "logger_name": "A",
                                "message": message, **fields}) + "\n")

    def files(self):
        """What the person has, byte for byte, without the lock files and SQLite's own."""
        roots = (self.state, self.cache, self.logs)
        return {str(p): p.read_bytes() for root in roots if root.is_dir() for p in root.rglob("*")
                if p.is_file() and p.suffix != ".lock" and not p.name.endswith(("-wal", "-shm"))}


@pytest.fixture
def own(tmp_path):
    return Own(tmp_path / "own")


@pytest.fixture
def service(tmp_path):
    return Service(tmp_path / "data")


@pytest.fixture
def move(own, service):
    return ServiceRecordsMove(own.records, call=service)


@pytest.fixture
def runs(service, tmp_path):
    return ServiceRuns(tmp_path / "new-state", call=service)


@pytest.fixture
def audit(service, tmp_path):
    return ServiceAudit(tmp_path / "new-state", actor="gui", call=service)


def used(log, outcome="ok"):
    return log.record("ditto", "deploy", "change", "allow", outcome, extra={"confirm_channel": f"grant:{GRANT}"})


# --- everything moves ---------------------------------------------------------------------------------------------------

def test_every_record_is_in_the_service_marked_as_moved(own, move, runs, service, tmp_path):
    own.request("req_1", healed=None, errors=["x"])
    own.build("req_1_001", "[t] first", "last")
    own.build("req_0_001", "old", record=False)
    job = own.job({"answer": 42})
    own.proposal()
    own.benchmark()
    own.line("hello")
    seen = own.files()
    done = move.run()
    assert done["refused"] == [] and done["marker"]["refused"] == {}
    assert done["marker"]["counts"] == {"benchmark": 1, "build": 2, "framework": 1, "job": 1, "proposal": 1,
                                        "request": 1}
    assert own.files() == seen, "nothing of the person's own changed"

    request = runs.run("request", "req_1")
    assert request["moved"] and not request["running"] and request["state"]["status"] == "completed"
    assert request["facts"]["label"] == "qwen" and request["state"]["errors"] == ["x"] and "pid" not in request["state"]
    assert datetime.fromisoformat(request["ended"]) == datetime(2026, 12, 1, 11).astimezone(timezone.utc)
    build = runs.run("build", "req_1_001")
    assert build["moved"] and build["facts"]["board"] == "rk3588" and build["state"]["end_reason"] == "done"
    assert runs.log_lines("req_1_001", 1) == ["[t] first", "last"]
    unknown = runs.run("build", "req_0_001")
    assert unknown["state"] == {"status": run_store.UNKNOWN} and unknown["facts"]["model"] == "qwen"
    assert runs.log_lines("req_0_001", 1) == ["old"]
    ended = ServiceJobs(runs).read(job)
    assert ended is not None and ended.result == {"answer": 42}
    assert [p.proposal_id for p in ServiceProposals(runs).list("req_1")] == ["hp_1"]
    assert ServiceBenchmarks(tmp_path / "new-state", runs).latest()[0]["gen_ts"] == 12.5
    (line,) = ServiceLog(tmp_path / "new-state", call=service).entries()
    assert line["message"] == "hello" and line["moved"] is True and line["received_at"]


def test_a_person_without_records_has_moved_too(move, service):
    assert move.run()["marker"]["counts"] == {} and move.state()["moved"]["audit"] is None
    assert not (service.folder / records_move.STAGED).exists()
    with pytest.raises(RecordsMoveFailed, match="already") as failed:
        move.run()
    assert failed.value.code == "already_moved"


def test_a_moved_record_teaches_the_archive_nothing_and_is_never_continued(own, move, service):
    own.request("req_1")
    own.build("req_1_001", "x")
    move.run()
    store = service.host.runs(service.folder)
    assert list(store.ended("build")) == [] == list(store.ended("request", "req_1"))
    again = ServiceRuns(own.state / "x", call=service).open("build", "req_1_001", {"target": "t"},
                                                           {"status": "building"})
    assert again.run == 2, "the same build continued is a new run beside the moved one"


def test_a_job_without_an_end_is_no_record_yet(own, move):
    folder = own.state / "jobs"
    folder.mkdir(parents=True)
    (folder / "job_0123456789abcdef.json").write_text(json.dumps({"job_id": "job_0123456789abcdef", "state": "running"}))
    assert move.run()["marker"]["counts"] == {}


def test_large_logs_move_in_parts_and_whole(own, move, runs, service, monkeypatch):
    monkeypatch.setattr(records_move_client, "PART_BYTES", 4000)
    monkeypatch.setattr(records_move_client, "MAX_LOG_PART", 1500)
    lines = [f"line {n} \u00e4\u20ac" + "x" * (n % 90) for n in range(400)]
    own.build("req_1_001", *lines)
    for n in range(100):
        own.line(f"m{n}")
    seen = []
    move.run(seen.append)
    assert runs.log_lines("req_1_001", 1) == lines and service.sent.count("records.move_part") > 5
    assert seen[-1] == {"phase": "framework", "done": seen[-1]["done"], "total": 0} and seen[-1]["done"] > 1


# --- the audit log --------------------------------------------------------------------------------------------------------

def test_the_earlier_audit_log_is_read_behind_the_service_s_chain(own, move, audit):
    used(own.audit)
    used(own.audit, "error")
    before = own.audit.entries()
    marker = move.run()["marker"]
    assert marker["audit"] == {"problem": "", "entry": None, "keyed": True} and marker["counts"]["audit"] == 2
    used(audit)
    entries = audit.entries()
    assert [e["id"] for e in entries] == [2, 1, -1, -2]
    assert [e.get("earlier", False) for e in entries] == [False, False, True, True]
    for new, old in zip(entries[2:], before):
        assert {k: v for k, v in new.items() if k not in ("id", "earlier")} == {k: v for k, v in old.items() if k != "id"}
    assert "nothing wrong" in entries[1]["detail"] and entries[1]["tool"] == "records_move"
    assert audit.count() == 4 and audit.check().intact and audit.grant_uses(GRANT) == (3, entries[0]["ts"])
    assert [e["id"] for e in audit.entries(2, offset=1)] == [1, -1]
    assert [e["id"] for e in audit.entries(2, offset=3)] == [-2]
    assert [e["id"] for e in audit.entries_after(0)] == [1, 2], "a watcher gets only new entries"


def test_the_pages_of_a_long_earlier_log_follow_each_other(own, move, audit, monkeypatch):
    monkeypatch.setattr("orchestrator.store_service.records_client.PAGE", 3)
    monkeypatch.setattr(records_move_client, "ROWS", 4)
    for n in range(10):
        own.audit.record("ditto", f"t{n}", "read", "allow", "ok")
    move.run()
    assert [e["tool"] for e in audit.entries(50)] == ["records_move", *(f"t{n}" for n in reversed(range(10)))]


def test_a_broken_chain_moves_with_its_finding(own, move, audit):
    for _n in range(3):
        used(own.audit)
    with sqlite3.connect(own.audit.path) as db:
        db.execute("UPDATE events SET tool = 'other' WHERE id = 2")
    db.close()
    assert move.run()["marker"]["audit"] == {"problem": "modified", "entry": 2, "keyed": True}
    assert "modified" in audit.entries(1)[0]["detail"] and audit.count() == 4 and audit.check().intact


def test_an_audit_log_that_cannot_be_read_holds_nothing_up(own, move):
    own.state.mkdir(parents=True)
    own.audit.path.write_bytes(b"no database" * 200)
    own.benchmark()
    marker = move.run()["marker"]
    assert marker["audit"]["problem"] == "unreadable" and marker["counts"] == {"benchmark": 1}


def test_a_writer_of_the_own_audit_log_waits_until_the_move_is_done(own, move, service):
    used(own.audit)
    order = []
    writer = threading.Thread(target=lambda: (used(own.audit), order.append("written")))
    real = service.host._moves._finish

    def finish(*args):
        writer.start()
        time.sleep(0.3)
        order.append("moved")
        return real(*args)
    service.host._moves._finish = finish
    move.run()
    writer.join(20)
    assert order == ["moved", "written"]


# --- what goes wrong ------------------------------------------------------------------------------------------------------

def test_a_build_that_runs_holds_the_move_back(own, move, service):
    own.request("req_1", status="building", ended=None, **build_records.this_process())
    with pytest.raises(RecordsMoveFailed, match="still runs \\(req_1\\)"):
        move.run()
    assert "records.move_begin" not in service.sent


def test_what_was_written_meanwhile_moves_too(own, move, service, runs):
    own.request("req_1")
    real, calls = service.host._moves._part, []

    def part(staged, request):
        if not calls:
            own.request("req_2")
        calls.append(1)
        return real(staged, request)
    service.host._moves._part = part
    assert move.run()["marker"]["counts"] == {"request": 2}
    assert [r["id"] for r in runs.runs("request")] and len(runs.runs("request")) == 2


def test_records_written_all_the_time_are_not_moved(own, move, service):
    own.request("req_0")
    real, calls = service.host._moves._part, []

    def part(staged, request):
        calls.append(1)
        own.request(f"req_{len(calls)}")
        return real(staged, request)
    service.host._moves._part = part
    with pytest.raises(RecordsMoveFailed, match="again and again"):
        move.run()
    assert move.state()["moved"] is None


@pytest.mark.parametrize("rotated", [False, True])
def test_lines_written_during_the_move_are_handed_in_after_it(own, move, service, tmp_path, rotated):
    own.line("before")
    real = service.host._moves._finish

    def finish(*args):
        own.line("during")
        if rotated:
            path = own.logs / framework_log.FRAMEWORK_LOG
            os.replace(path, path.with_name(path.name + ".1"))
            own.line("x")
        return real(*args)
    service.host._moves._finish = finish
    move.run()
    entries = ServiceLog(tmp_path / "new-state", call=service).entries()
    assert [e["message"] for e in entries] == ["before", "during", *(["x"] if rotated else [])]
    assert [e.get("moved", False) for e in entries][:2] == [True, False] and entries[1]["handed_in_late"]


def test_an_entry_the_service_does_not_take_stays_behind_and_is_named(own, move, runs):
    own.request("req_1")
    own.request("req_2", status="sideways", **build_records.this_process())
    own.records.__class__.running, real = lambda self: [], own.records.__class__.running
    try:
        own.line("good")
        with open(own.logs / framework_log.FRAMEWORK_LOG, "a", encoding="utf-8") as f:
            f.write("no entry\n")
        done = move.run()
    finally:
        own.records.__class__.running = real
    assert done["marker"]["counts"] == {"framework": 1, "request": 1}
    assert done["marker"]["refused"] == {"framework": 1, "request": 1}
    assert {(r["kind"], r["id"]) for r in done["refused"]} == {("framework", ""), ("request", "req_2")}


def test_secrets_are_redacted_again(own, move, service):
    own.request("req_1", stage=TOKEN)
    own.build("req_1_001", "x")
    log = own.state / "build_logs" / "req_1_001.log"
    log.write_text(log.read_text() + TOKEN + "\n")
    own.line(TOKEN)
    move.run()
    found = b"".join(p.read_bytes() for p in service.folder.rglob("*") if p.is_file())
    assert TOKEN.encode() not in found


def test_a_move_that_broke_off_counts_for_nothing_and_a_new_one_replaces_it(own, service, runs, audit, monkeypatch):
    own.request("req_1")
    own.build("req_1_001", "x")
    own.line("hello")
    used(own.audit)
    move = ServiceRecordsMove(own.records, call=service)
    monkeypatch.setattr("orchestrator.utils.atomic.write_file", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    with pytest.raises(RecordsMoveFailed):
        move.run()
    monkeypatch.undo()
    assert move.state() == {"moved": None, "staged": None} and audit.count() == 1, "the earlier log does not count yet"
    service.host = RecordHost(service.host.data_root)   # the service started again
    move.run()
    assert len(runs.runs("request")) == len(runs.runs("build")) == 1 and runs.log_lines("req_1_001", 1) == ["x"]
    assert [e["message"] for e in ServiceLog(own.state / "x", call=service).entries()] == ["hello"]
    assert audit.count() == 3


def test_nothing_is_moved_while_the_service_is_down_or_loses_the_move(own, move, service):
    own.request("req_1")
    service.down = True
    with pytest.raises(RecordsMoveFailed):
        move.run()
    service.down = False
    real = service.host._moves._part

    def part(staged, request):
        service.host = RecordHost(service.host.data_root)
        return real(staged, request)
    service.host._moves._part = part
    with pytest.raises(RecordsMoveFailed, match="no such move"):
        move.run()
    assert move.state()["moved"] is None


def test_what_a_broken_off_move_left_never_counts_in_the_new_one(service, monkeypatch):
    from orchestrator.store_service import records_move
    from orchestrator.store_service.client import StoreRefused
    service("records.move_begin")
    monkeypatch.setattr(records_move, "remove_tree", lambda path, *, label="": [path])   # a file another program holds
    with pytest.raises(StoreRefused, match="could not be cleared away"):
        service("records.move_begin")
    assert service("records.move_state")["staged"] is None
    monkeypatch.undo()
    assert service("records.move_begin")["move"]


def test_a_part_that_waited_does_not_write_into_the_move_that_replaced_it(service):
    from orchestrator.store_service.client import StoreRefused
    moves, refused = service.host._moves, []
    first = service("records.move_begin")["move"]
    earlier = next(iter(moves._staged.values()))

    def late():
        try:
            service("records.move_part", move=first, entries=[{"kind": "framework", "text": "x\n"}])
        except StoreRefused as e:
            refused.append(str(e))
    waiting = threading.Thread(target=late)
    with earlier.lock:
        waiting.start()
        time.sleep(0.3)   # it knows its move and waits for the lock
        moves._staged.clear()
    waiting.join(20)
    assert len(refused) == 1 and "no such move" in refused[0] and earlier.received == 0


def test_what_arrived_differently_is_not_moved(own, move, service):
    own.request("req_1")
    real = service.host._moves._part

    def part(staged, request):
        request["entries"][0]["facts"]["label"] = "other"
        return real(staged, request)
    service.host._moves._part = part
    with pytest.raises(RecordsMoveFailed, match="something else"):
        move.run()
    assert move.state()["moved"] is None


@pytest.mark.parametrize("change, reason", [({"count": 7}, "received 1 entries"), ({"sha256": "0" * 64}, "sha256"),
                                            ({"audit": {"problem": "loud"}}, "audit"), ({"move": "x"}, "no such move")])
def test_the_service_compares_before_it_takes_anything_over(service, change, reason):
    move = service("records.move_begin")["move"]
    entry = {"kind": "framework", "text": "x\n"}
    told = service("records.move_part", move=move, entries=[entry])
    fields = {"move": move, "count": 1, "sha256": told["sha256"], "audit": None, **change}
    from orchestrator.store_service.client import StoreRefused
    with pytest.raises(StoreRefused, match=reason):
        service("records.move_finish", **fields)
    assert service("records.move_state")["moved"] is None and service.audit() == []


@pytest.mark.parametrize("entry", [
    {"kind": "other"}, {"kind": "log", "id": "req_1_001", "text": "x"}, {"kind": "audit", "row": {"id": 1}},
    {"kind": "framework", "text": "no end"}, {"kind": "request", "id": "../x", "facts": {}, "state": {}},
    {"kind": "job", "id": "job_1", "facts": {}, "state": {"status": "running"}, "opened": "x", "ended": "x"},
    {"kind": "job", "id": "job_1", "facts": {}, "state": {"status": run_store.UNKNOWN}, "opened": "x", "ended": "x"},
    {"kind": "request", "id": "r", "facts": {}, "state": {"status": "completed"}, "opened": "soon", "ended": "later"},
    {"kind": "benchmark", "id": "b", "facts": {"source": "moon"}, "opened": "2026-12-01T10:00:00+00:00"}])
def test_an_entry_that_is_none_is_refused(service, entry):
    move = service("records.move_begin")["move"]
    told = service("records.move_part", move=move, entries=[entry])
    done = service("records.move_finish", move=move, count=1, sha256=told["sha256"], audit=None)
    assert sum(done["marker"]["refused"].values()) == 1 and not any(done["marker"]["counts"].values())


def test_only_one_move_of_a_person_goes_on(own, move, service):
    first = service("records.move_begin")["move"]
    assert service("records.move_state")["staged"] == {"move": first, "received": 0}
    service("records.move_begin")
    from orchestrator.store_service.client import StoreRefused
    with pytest.raises(StoreRefused, match="no such move"):
        service("records.move_part", move=first, entries=[])
    from orchestrator.utils.file_lock import file_lock
    with file_lock(own.state / records_move_client.LOCK), pytest.raises(RecordsMoveFailed, match="already"):
        move.run()


def test_the_framework_log_of_the_service_is_the_moved_one(service, tmp_path):
    store, staged = log_store.FrameworkLogStore(tmp_path / "a"), log_store.FrameworkLogStore(tmp_path / "b")
    store.take_folder(staged)
    assert store.entries({})["entries"] == []
    staged.take_moved(json.dumps({"timestamp": "2026-12-01T10:00:00", "level": "INFO", "logger_name": "A",
                                  "message": "m"}) + "\n")
    store.take_folder(staged)
    assert [e["moved"] for e in store.entries({})["entries"]] == [True]
