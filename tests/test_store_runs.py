"""The records of builds in the store service llmcf-store, part (4b-2) of step 4 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 162): a run is continued only with its ticket and never changes once it
ended; a build's log is kept whole up to its limit; what the service did not take waits on the disk and is handed in
later, also by another program; and Ditto's archive takes the ground `tested` only for what these records show."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import build_logs
from orchestrator.Core.ditto_archive import Candidate
from orchestrator.store_service import client, protocol, run_store, runs_client, spool
from orchestrator.store_service.channel import Caller, ChannelError, StoreUnavailable
from orchestrator.store_service.record_store import AUDIT_FILE, RecordHost
from orchestrator.store_service.run_store import RECORDS_MARKER, unproved
from orchestrator.store_service.runs_client import RunsNotReached, ServiceRuns

TOKEN = "hf_" + "a" * 34   # made by concatenation: nothing key-shaped stands in the repository
BUILD = {"target": "Rockchip", "board": "rk3588", "format": "gguf", "quantization": "Q4_K_M"}


class Service:
    """The host in this process behind a switch: `down` (nobody listens) or `broken` (served, the answer lost)."""

    def __init__(self, root, name="alice"):
        self.host, self.folder = RecordHost(root), root / name
        self.caller = Caller(name, "4242", "uid", os.getpid())
        self.folder.mkdir(parents=True, exist_ok=True)
        self.down = self.broken = False
        self.sent = []

    def __call__(self, op, *, timeout=None, **fields):
        self.sent.append(op)
        if self.down:
            raise StoreUnavailable("nobody listens")
        request = json.loads(json.dumps(protocol.request(op, **fields)))
        reply = json.loads(json.dumps(self.host.handle(self.caller, self.folder, request)))
        if self.broken:
            raise ChannelError("the call broke off")
        if not reply.get("ok"):
            raise client.refused(reply)
        return reply

    def audit(self):
        return self.host.audit(self.caller, self.folder).entries(50)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def service(tmp_path):
    return Service(tmp_path / "data")


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def runs(service, clock, tmp_path):
    return ServiceRuns(tmp_path / "state", call=service, clock=clock, sleep=clock.sleep)


def opened(runs, name="req_1_001", kind="build", facts=None):
    return runs.open(kind, name, dict(facts or BUILD), {"status": "building", "progress": 0})


def done(run, **state):
    return run.end({"status": "completed", "end_reason": "done", **state})


def found(runs, name="req_1_001", kind="build", run=None):
    record = runs.run(kind, name, run)
    assert record is not None
    return record


def waiting(runs):
    return sorted(p.name for p in runs.folder.iterdir() if p.name != ".lock")


# --- one run ----------------------------------------------------------------------------------------------------------

def test_a_build_is_opened_continued_and_ended_with_its_log(runs, service, clock):
    run = opened(runs)
    run.log("[t] [INFO] first")
    run.update({"status": "building", "progress": 40})
    record = found(runs)
    assert record["state"]["progress"] == 40 and record["facts"] == BUILD and record["running"] and not record["ended"]
    assert runs.log_lines("req_1_001", 1) == ["[t] [INFO] first"], "readable while the build runs"
    run.log("last")
    assert done(run)
    record = found(runs)
    assert record["ended"] and not record["running"] and record["reported_at"] is None and record["log_size"] > 0
    assert runs.log_lines("req_1_001", 1) == ["[t] [INFO] first", "last"] and waiting(runs) == []
    assert [e["detail"] for e in service.audit()] == ["ended build req_1_001, run 1: completed",
                                                      "opened build req_1_001, run 1"]


def test_an_ended_run_never_changes(runs, service):
    run = opened(runs)
    named = run._named()
    done(run)
    before = found(runs)
    with pytest.raises(client.StoreRefused, match="never changes"):
        service("records.run_update", state={"status": "building"}, **named)
    service("records.run_end", state={"status": "failed"}, **named)          # asked again: the first end stands
    assert service("records.run_log", offset=0, text="late\n", **named) == {**protocol.answer(received=0)}
    run.log("more")
    run.update({"status": "building"})
    assert run.end({"status": "failed"}) and found(runs) == before and runs.log_lines("req_1_001", 1) == []


def test_only_the_ticket_s_holder_continues_a_run(runs, service):
    named = opened(runs)._named()
    for wrong in ({"ticket": "x"}, {"ticket": None}, {"run": 2}, {"id": "other"}, {"kind": "request"}):
        with pytest.raises(client.StoreRefused, match="no run is kept for this ticket"):
            service("records.run_end", state={"status": "failed"}, **{**named, **wrong})
    record = found(runs)
    assert "ticket" not in record and not record["ended"]
    assert named["ticket"].encode() not in (service.folder / run_store.RUNS_FILE).read_bytes()


def test_a_continued_build_is_a_new_run_beside_the_old_one(runs):
    first = opened(runs)
    first.log("one")
    first.end({"status": "cancelled"})
    second = opened(runs)
    second.log("two")
    assert second.run == 2 and found(runs)["run"] == 2 and found(runs, run=1)["state"]["status"] == "cancelled"
    second.flush()
    assert runs.log_lines("req_1_001", 1) == ["one"] and runs.log_lines("req_1_001", 2) == ["two"]


@pytest.mark.parametrize("fields, reason", [
    ({"kind": "proposal"}, "kind must be"), ({"id": "../x"}, "id must be"), ({"facts": []}, "facts must be"),
    ({"facts": {"a": "x" * 40000}}, "at most"), ({"state": {}}, "one word"), ({"state": {"status": "completed"}}, "not be an end"),
    ({"facts": {"a": json.loads("[" * 20 + "]" * 20)}}, "nested deeper")])
def test_a_run_that_is_none_is_refused(service, fields, reason):
    with pytest.raises(client.StoreRefused, match=reason):
        service("records.run_open", **{"kind": "build", "id": "b", "facts": {}, "state": {"status": "queued"}, **fields})


def test_secrets_are_redacted_in_the_program_and_again_in_the_service(runs, service):
    run = opened(runs, facts={"model": TOKEN})
    service.down = True
    run.log(f"token {TOKEN}")
    assert all(TOKEN not in p.read_text() for p in runs.folder.iterdir())
    service.down = False
    service("records.run_log", offset=0, text=f"raw {TOKEN}\n", **run._named())
    assert TOKEN not in json.dumps(found(runs)) and TOKEN not in "".join(runs.log_lines("req_1_001", 1))


def test_a_long_log_is_cut_in_the_service_and_read_in_parts(runs, monkeypatch, clock):
    monkeypatch.setattr(build_logs, "HEAD_BYTES", 4000)
    monkeypatch.setattr(build_logs, "TAIL_BYTES", 12000)
    monkeypatch.setattr(build_logs, "SLACK_BYTES", 4000)
    monkeypatch.setattr(run_store, "MAX_LOG_PART", 5001)
    monkeypatch.setattr(spool, "MAX_LOG_PART", 5000)
    run = opened(runs)
    for n in range(4000):
        run.log(f"line {n:05d} \u00e4\u20ac")
    done(run)
    lines = runs.log_lines("req_1_001", 1)
    (at,) = [i for i, line in enumerate(lines) if "lines left out here" in line]
    assert lines[0].startswith("line 00000") and lines[-1] == "line 03999 \u00e4\u20ac" and "\ufffd" not in "".join(lines)
    assert int(lines[at].split()[1]) + len(lines) - 1 == 4000 and found(runs)["log_size"] < 17000


# --- while the service does not answer ----------------------------------------------------------------------------------

def test_a_build_whose_record_cannot_be_opened_does_not_start(runs, service, clock):
    service.down = True
    with pytest.raises(RunsNotReached, match="did not open the record of build req_1_001"):
        opened(runs)
    assert clock.now >= client.RESTART_WAIT_SECONDS


def test_an_outage_never_holds_a_build_up_and_loses_nothing(runs, service, clock):
    run = opened(runs)
    service.down = True
    service.sent.clear()
    for n in range(100):
        run.log(f"line {n}")
        clock.now += 0.1
    run.update({"status": "building", "progress": 70})
    assert len(service.sent) <= 4, "asked again only every few seconds"
    service.down = False
    clock.now += runs_client.RETRY_SECONDS
    run.log("line 100")
    assert runs.log_lines("req_1_001", 1) == [f"line {n}" for n in range(101)]
    assert found(runs)["state"]["progress"] == 70


def test_a_part_whose_answer_was_lost_is_written_once(runs, service, clock):
    run = opened(runs)
    service.broken = True
    run.log("one")
    clock.now += 2
    run.log("two")
    service.broken = False
    clock.now += 10
    run.log("three")
    assert runs.log_lines("req_1_001", 1) == ["one", "two", "three"]
    with pytest.raises(client.StoreRefused, match="the part starts at"):
        service("records.run_log", offset=10 ** 6, text="gap\n", **run._named())


def test_an_end_the_service_did_not_hear_is_handed_in_late(runs, service, clock, tmp_path):
    run = opened(runs)
    service.down = True
    run.log("the last line")
    assert not done(run) and len(waiting(runs)) == 2 and not found_down(service, runs)
    assert run._spool._fd is None, "the next program can remove the file, on Windows too"
    other = ServiceRuns(tmp_path / "state", call=service, clock=clock, sleep=clock.sleep)   # the next program
    assert other.hand_in() == 0
    service.down = False
    assert other.hand_in() == 1 and waiting(runs) == []
    record = found(runs)
    assert record["state"]["status"] == "completed" and record["reported_at"] and record["ended"]
    assert runs.log_lines("req_1_001", 1) == ["the last line"] and other.hand_in() == 0


def found_down(service, runs):
    service.down = False
    try:
        return found(runs)["ended"]
    finally:
        service.down = True


def test_a_program_that_is_gone_leaves_an_interrupted_build(runs, service):
    run = opened(runs)
    service.down = True
    run.log("before the crash")
    service.down = False
    assert runs.hand_in() == 0, "its program still runs"
    journal = json.loads(run.path.read_text())
    journal["pid"] = 2 ** 22 + 7
    run._spool.close()   # the system closes the files of a program that is gone
    run.path.write_text(json.dumps(journal))
    assert runs.hand_in() == 1
    record = found(runs)
    assert record["state"]["status"] == "interrupted" and record["reported_at"]
    assert runs.log_lines("req_1_001", 1) == ["before the crash"]


def test_what_the_service_refuses_or_cannot_be_read_is_set_aside(runs, service):
    run = opened(runs)
    run._journal["ticket"] = "wrong"
    assert not done(run) and waiting(runs) == ["build-req_1_001.1.json.unreadable"]
    (runs.folder / "build-x.1.json").write_text("{")
    assert runs.hand_in() == 0 and "build-x.1.json.unreadable" in waiting(runs)


def test_the_waiting_lines_have_a_limit_and_say_what_is_missing(runs, service, clock, monkeypatch):
    monkeypatch.setattr(spool, "MAX_SPOOL", 100)
    run = opened(runs)
    service.down = True
    for n in range(50):
        run.log(f"line {n:04d}")
    service.down = False
    run.flush()
    run.log("after")
    run.flush()
    lines = runs.log_lines("req_1_001", 1)
    kept = [line for line in lines if line.startswith("line")]
    assert lines[-1] == "after" and lines[-2].startswith(f"[{50 - len(kept)} lines were not kept") and len(kept) == 11


def test_a_file_whose_lines_were_taken_is_replaced(runs, monkeypatch, clock):
    monkeypatch.setattr(spool, "ROTATE_BYTES", 50)
    run = opened(runs)
    for n in range(30):
        run.log(f"line {n:04d}")
        clock.now += 2
    assert sum(p.stat().st_size for p in runs.folder.glob("*.lines")) <= 60
    done(run)
    assert runs.log_lines("req_1_001", 1) == [f"line {n:04d}" for n in range(30)]


def test_the_waiting_files_are_the_person_s_own(runs, service):
    run = opened(runs)
    service.down = True
    run.log("x")
    if os.name == "posix":
        assert runs.folder.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in runs.folder.iterdir())


# --- reading and deleting ---------------------------------------------------------------------------------------------

def test_the_runs_are_listed_newest_first_in_pages(runs, monkeypatch):
    monkeypatch.setattr(run_store, "MAX_RUNS", 3)
    monkeypatch.setattr(runs_client, "MAX_RUNS", 3)
    for n in range(8):
        opened(runs, f"b{n}")
    opened(runs, "req_1", "request")
    assert [r["id"] for r in runs.runs("build", 7)] == [f"b{n}" for n in range(7, 0, -1)]
    assert [r["id"] for r in runs.runs("request")] == ["req_1"] and runs.run("build", "none") is None


def test_a_reader_is_told_at_once_that_the_records_are_not_reached(runs, service, clock):
    service.down = True
    for read in (lambda: runs.runs("build"), lambda: runs.run("build", "b"), lambda: runs.log_lines("b", 1),
                 lambda: runs.delete([("build", "b", 1)])):
        with pytest.raises(RunsNotReached, match="could not be reached"):
            read()
    assert clock.now == 0


def test_only_the_person_deletes_and_never_a_running_build(runs, service, tmp_path):
    kept, gone, running = opened(runs, "b1"), opened(runs, "b2"), opened(runs, "b3")
    for run in (kept, gone):
        run.log("x")
        done(run)
    with pytest.raises(RunsNotReached, match="only the person"):
        ServiceRuns(tmp_path / "state", actor="mcp", call=service).delete([("build", "b2", 1)])
    with pytest.raises(RunsNotReached, match="b3 still runs; nothing was deleted"):
        runs.delete([("build", "b2", 1), ("build", "b3", 1)])
    with pytest.raises(RunsNotReached, match="nothing was deleted"):
        runs.delete([("build", "b2", 1), ("build", "b9", 1)])
    assert len(runs.runs("build")) == 3
    result = runs.delete([("build", "b2", 1)])
    assert result["deleted"] == 1 and result["freed"] > 0 and runs.run("build", "b2") is None
    assert runs.log_lines("b2", 1) == [] and runs.log_lines("b1", 1) == ["x"] and running.run == 1
    newest = service.audit()[0]
    assert newest["outcome"] == "started" and newest["actor"] == "cli" and "build:b2:1" in newest["args_preview"]


def test_nothing_is_deleted_or_opened_without_the_audit_log(runs, service, monkeypatch):
    from orchestrator.tools.audit import AuditLog
    done(opened(runs))
    monkeypatch.setattr(AuditLog, "record", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    with pytest.raises(RunsNotReached):
        runs.delete([("build", "req_1_001", 1)])
    with pytest.raises(RunsNotReached):
        opened(runs, "b2")
    assert [r["id"] for r in runs.runs("build")] == ["req_1_001"]


def test_each_person_has_records_of_their_own(tmp_path):
    alice, bob = Service(tmp_path / "data"), Service(tmp_path / "data", "bob")
    opened(ServiceRuns(tmp_path / "a", call=alice))
    assert ServiceRuns(tmp_path / "b", call=bob).runs("build") == []
    assert {p.name for p in alice.folder.iterdir()} >= {run_store.RUNS_FILE, AUDIT_FILE}


# --- the archive's question -------------------------------------------------------------------------------------------

def artifact_offer(**changes):
    from orchestrator.Core.archive_extractors import ExtractContext, from_artifact
    facts = {**BUILD, "conversion": {"functional_test": "passed (3 tokens)"}, **changes}
    caps = SimpleNamespace(formats={facts["format"]: SimpleNamespace(default_quantization="Q4_K_M",
                                                                     quantizations=[facts["quantization"]])},
                           boards={facts["board"]: True})
    (offer,) = from_artifact(SimpleNamespace(artifact_id="a_" + "1" * 16, manifest=facts),
                             ExtractContext({}, lambda target: caps))
    return offer


@pytest.fixture
def moved(service):
    (service.folder / RECORDS_MARKER).write_text("{}")
    return service.folder


PASSED = {"functional_test": "passed (3 tokens)", "quantization": "Q4_K_M"}


def test_a_built_model_teaches_only_what_an_ended_build_of_the_records_shows(runs, moved):
    offer = artifact_offer()
    assert "do not show this" in unproved(moved, offer), "no build at all"
    run = opened(runs)
    assert unproved(moved, offer), "it still runs"
    done(run, result=PASSED)
    assert unproved(moved, offer) == ""
    for other in (artifact_offer(target="Other"), artifact_offer(board="rk3576"), artifact_offer(quantization="Q8_0"),
                  Candidate(offer.key, offer.text + " It is fast.", "tested", offer.evidence, "flag", "true"),
                  Candidate(offer.key, offer.text, "tested", offer.evidence, "flag", "false")):
        assert unproved(moved, other), other


def test_a_variant_works_only_by_an_ended_build_that_built_it(runs, moved):
    from orchestrator.Core.archive_variants import FactOffer, built
    port = {"key": "chip:rk3588/npu_tops", "value_type": "number", "value": "8 tops", "version": "b11429"}
    offer = built(port, BUILD["target"], "req_1_001")
    assert "do not show this" in unproved(moved, offer), "no build at all"
    run = opened(runs)
    assert unproved(moved, offer), "it still runs"
    done(run, result={**PASSED, "ports": [port]})
    assert unproved(moved, offer) == ""
    done(opened(runs, "req_1_002"), result=PASSED)
    opened(runs, "req_1_003").end({"status": "failed", "result": {"ports": [port]}})
    for other in (built(port, "Other", "req_1_001"), built({**port, "version": "b11430"}, BUILD["target"], "req_1_001"),
                  built({**port, "value": "9 tops"}, BUILD["target"], "req_1_001"),
                  built(port, BUILD["target"], "req_1_002"), built(port, BUILD["target"], "req_1_003"),
                  built(port, BUILD["target"], "../x")):
        assert "do not show this" in unproved(moved, other), other
    page = FactOffer(port["key"], "number", "8 tops", "reason", "x", "x", "x", "https://example.org/x")
    assert unproved(moved, page) == "", "a page's fact rests on no build"


@pytest.mark.parametrize("end", [{"status": "failed", "result": PASSED}, {"status": "completed"},
                                 {"status": "completed", "result": {**PASSED, "functional_test": "failed"}}])
def test_a_build_that_did_not_pass_proves_nothing(runs, moved, end):
    opened(runs).end(end)
    assert unproved(moved, artifact_offer())


def test_a_request_teaches_its_cause_and_its_healing_only_from_the_records(runs, moved):
    from orchestrator.Core.archive_extractors import ExtractContext, from_build_status
    from orchestrator.Core.self_healing_manager import KNOWN_ISSUES
    cause = KNOWN_ISSUES[0][1]
    state = {"end_reason": "done", "healed": {"target": "Rockchip", "cause": cause, "how": "person"},
             "failed_with": {"target": "Rockchip", "format": "gguf", "quantization": "Q4_K_M", "pins": "a" * 12,
                             "cause": cause}}
    offers = from_build_status(SimpleNamespace(request_id="req_1", **state),
                               ExtractContext({}, lambda target: SimpleNamespace()))
    assert len(offers) == 2 and all(unproved(moved, offer) for offer in offers)
    opened(runs, "req_1", "request", {"target": "Rockchip"}).end({"status": "completed", **state})
    assert [unproved(moved, offer) for offer in offers] == ["", ""]
    for offer in offers:
        offer.evidence = ["build:req_2"]
        assert unproved(moved, offer), "another request's label"
        offer.evidence = ["test:abc"]
        assert "no record of this test" in unproved(moved, offer)
        offer.evidence = []
        assert unproved(moved, offer)


def test_a_record_from_before_the_service_is_no_ground(runs, moved, service):
    import sqlite3
    done(opened(runs), result=PASSED)
    db = sqlite3.connect(service.folder / run_store.RUNS_FILE)
    with db:
        db.execute("UPDATE runs SET moved = 1")
    db.close()
    assert found(runs)["moved"] and unproved(moved, artifact_offer())


def test_the_question_waits_for_the_move_of_the_records_and_leaves_other_grounds_alone(service, moved):
    vendor = Candidate("vendor_page:x/1", "A page.", "vendor", ["https://example.com/"])
    assert unproved(moved, vendor) == ""
    (moved / RECORDS_MARKER).unlink()
    assert unproved(moved, artifact_offer()) == ""


def test_the_archive_drops_an_offer_the_records_do_not_show():
    from orchestrator.store_service import archive
    offer = artifact_offer()
    fields = {"key": offer.key, "text": offer.text, "ground": "tested", "evidence": offer.evidence,
              "value_type": "flag", "value": "true"}
    taken = []
    store = SimpleNamespace(record=lambda o: taken.append(o) or SimpleNamespace(outcome="created", reason="", entry=None))
    _arguments, run = archive.prepare(store, "archive.record", fields, lambda a: None, lambda o: "not shown")
    assert run()["result"] == {"outcome": "dropped", "reason": "not shown", "entry": None} and not taken
    _arguments, run = archive.prepare(store, "archive.record", fields, lambda a: None, lambda o: "")
    assert run()["result"]["outcome"] == "created" and len(taken) == 1


def test_the_service_routes_the_requests(tmp_path, monkeypatch):
    from orchestrator.store_service.folders import FolderState
    from orchestrator.store_service.service import StoreService
    served = StoreService(tmp_path)
    folder = Path(tmp_path / "alice")
    folder.mkdir()
    monkeypatch.setattr(served, "_folder", lambda caller: FolderState(folder))
    reply = served.handle(Caller("alice", "1", "uid"), protocol.request("records.run_list", kind="build"))
    assert reply["ok"] and reply["runs"] == []
