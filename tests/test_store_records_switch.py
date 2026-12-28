"""The switch of the records an AI reads to the store service llmcf-store, part (4e-2) of step 4 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): one object per kind of record, which uses the
person's own store until the move's marker is there and the service from then on, also in a process that runs
meanwhile; the own store takes nothing any more, and a place that is not known is never the old copy."""

import hashlib
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core.client_proposals import ClientProposal, ClientProposalStore
from orchestrator.runtime.bench_records import OwnBenchmarks
from orchestrator.store_service import marker, records_client, records_switch
from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where
from orchestrator.store_service.records_client import AuditNotReached, ServiceAudit
from orchestrator.store_service.records_move_client import OwnRecords, ServiceRecordsMove
from orchestrator.store_service.entries_client import ServiceBenchmarks, ServiceProposals
from orchestrator.store_service.records_switch import (FollowingAudit, FollowingStore, RecordsMoved, own_change,
                                                       person_audit, person_benchmarks, person_proposals)
from orchestrator.store_service.runs_client import ServiceRuns
from orchestrator.tools.audit import AuditLog, AuditMoved
from tests.test_store_runs import Service

KEY = b"k" * 32


class Person:
    """One person's state folder, a service, and where the records are by the service's marker."""

    def __init__(self, root):
        self.state = root / "state"
        self.service = Service(root / "data")
        self.unknown = False

    def where(self):
        if self.unknown:
            return Where(UNKNOWN, "the service does not answer")
        moved = self.service("records.move_state")["moved"]
        return Where(SERVICE, "moved", moved) if moved else Where(OWN, "not moved")

    def own(self, key=KEY):
        return AuditLog(self.state / "audit.db", key=key)

    def audit(self, key=KEY):
        return FollowingAudit(lambda: self.own(key), lambda: ServiceAudit(self.state, call=self.service), self.where)

    def move(self):
        own = OwnRecords(self.state, self.state / "cache", self.state / "logs", self.own())
        return ServiceRecordsMove(own, call=self.service).run()


@pytest.fixture
def person(tmp_path):
    return Person(tmp_path)


def note(audit, tool="t"):
    return audit.record("gui", tool, "read", "allow", "ok")


def test_the_own_log_is_used_until_the_records_moved_and_the_service_s_from_then_on(person):
    audit = person.audit()
    note(audit, "before")
    assert audit.path == person.state / "audit.db" and [e["tool"] for e in person.own().entries()] == ["before"]
    person.move()
    old = (person.state / "audit.db").read_bytes()
    note(audit, "after")
    assert [e["tool"] for e in audit.entries()] == ["after", "records_move", "before"]
    assert audit.check().intact and audit.present() and audit.path.name == "tool-audit.sqlite"
    assert (person.state / "audit.db").read_bytes() == old


def test_a_new_process_after_the_move_never_opens_the_old_copy(person):
    note(person.audit())
    person.move()
    (person.state / "audit.db").unlink()
    note(person.audit())
    assert not (person.state / "audit.db").exists()


def test_a_writer_that_waited_for_the_move_writes_into_the_service(person):
    audit = person.audit()
    note(audit, "before")
    real, found = person.service.host._moves._finish, []
    writer = threading.Thread(target=lambda: found.append(note(audit, "during")))

    def finish(*args):
        writer.start()
        time.sleep(0.3)
        return real(*args)
    person.service.host._moves._finish = finish
    person.move()
    writer.join(20)
    assert found == [2] and [e["tool"] for e in person.own().entries()] == ["before"]
    assert audit.entries(1)[0]["tool"] == "during"


def test_the_own_log_refuses_a_change_once_the_records_moved(person):
    audit = person.audit()
    note(audit)
    own = audit._own
    person.move()
    with pytest.raises(AuditMoved, match="moved into the store service"):
        note(own)
    with pytest.raises(AuditMoved):
        own.archive()
    assert own.count() == 1


def test_a_place_that_is_not_known_is_never_the_old_copy(person, monkeypatch):
    audit = person.audit()
    note(audit)
    person.unknown = person.service.down = True
    monkeypatch.setattr(records_client.client, "RESTART_WAIT_SECONDS", 0)
    with pytest.raises(AuditNotReached):   # what it announces does not run
        audit.record("gui", "t", "change", "allow", "started")
    assert note(audit) == 0, "an end waits on the disk"
    assert person.own().count() == 1
    person.unknown = person.service.down = False
    assert audit.count() == 1, "known again: the records did not move"


def test_the_service_down_after_the_move_does_not_bring_the_old_copy_back(person):
    audit = person.audit()
    note(audit)
    person.move()
    audit.count()
    person.service.down = True
    with pytest.raises(AuditNotReached):
        audit.entries()


@pytest.mark.parametrize("key, entry, kept", [(KEY, True, True), (None, True, False), (KEY, False, False)])
def test_whether_the_own_log_was_kept_with_a_key_is_known_after_the_move(person, key, entry, kept):
    if entry:
        note(person.own(key))
    audit = person.audit(None)
    assert audit.kept_with_key() is kept
    person.move()
    (person.state / "audit.db").unlink(missing_ok=True)
    assert audit.kept_with_key() is kept
    person.unknown = True
    assert audit.kept_with_key() is True


def test_the_key_is_only_fetched_for_the_own_log(person):
    asked = []
    audit = person_audit(person.state, lambda: asked.append(1) or KEY, where=lambda: Where(SERVICE, "moved", {}))
    assert audit.path.name == "tool-audit.sqlite" and asked == []
    own = person_audit(person.state, lambda: asked.append(1) or KEY, where=lambda: Where(OWN, "not moved"))
    note(own)
    note(own)
    assert asked == [1] and person.own().check().intact


def test_the_marker_in_the_person_s_folder_decides(tmp_path, monkeypatch):
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(marker, "own_name", lambda: "alice")
    monkeypatch.setattr(marker.client, "supported_here", lambda: True)
    folder = tmp_path / "alice"

    def decided(answer=None):
        return marker.records_where(root=tmp_path, ask=lambda: answer, set_up=lambda: True)
    assert decided().place == OWN
    folder.mkdir()
    assert decided().place == OWN and decided().reason == marker.RECORDS_NOT_MOVED
    (folder / marker.RECORDS_MARKER).write_text('{"counts": {}}')
    assert decided().place == SERVICE and decided().marker == {"counts": {}}
    (folder / marker.RECORDS_MARKER).write_text("{")
    assert decided().place == UNKNOWN


# --- the fix proposals and the benchmark results --------------------------------------------------------------------

def proposal(name):
    return ClientProposal(name, "req_1", "The disk is full", "no space", "Free some space", 0.5, "HOST", "mcp")


def proposals(person):
    return FollowingStore(lambda: ClientProposalStore(person.state),
                          lambda: ServiceProposals(ServiceRuns(person.state, call=person.service)), person.state,
                          ("add",), person.where)


def benchmarks(person):
    return FollowingStore(lambda: OwnBenchmarks(person.state),
                          lambda: ServiceBenchmarks(person.state, ServiceRuns(person.state, call=person.service)),
                          person.state, ("keep",), person.where)


def result(name):
    return {"run_id": name, "kind": "tier_speed", "model": "q", "sha256": "a" * 64, "build_id": "b", "where": "native",
            "prompt_ts": 1.0, "gen_ts": 12.5, "at": "2026-12-01T10:00:00Z"}


def test_proposals_and_results_follow_the_move(person):
    fixes, results = proposals(person), benchmarks(person)
    fixes.add(proposal("hp_1"))
    assert results.keep(result("bench_000000000001"))
    person.move()
    fixes.add(proposal("hp_2"))
    assert results.keep(result("bench_000000000002"))
    assert [p.proposal_id for p in fixes.list("req_1")] == ["hp_1", "hp_2"] and fixes.count("req_1") == 2
    assert {r["run_id"] for r in results.latest()} == {"bench_000000000001", "bench_000000000002"}
    assert results.run_record("bench_000000000001")["gen_ts"] == 12.5
    assert ClientProposalStore(person.state).count("req_1") == 1
    assert len(OwnBenchmarks(person.state).latest()) == 1


def test_a_change_that_waited_for_the_end_of_the_move_is_made_in_the_service(person):
    fixes = proposals(person)
    fixes.add(proposal("hp_1"))
    real = person.service.host._moves._finish
    writer = threading.Thread(target=lambda: fixes.add(proposal("hp_2")))

    def finish(*args):
        writer.start()
        time.sleep(0.3)
        return real(*args)
    person.service.host._moves._finish = finish
    assert person.move()["marker"]["counts"] == {"proposal": 1}
    writer.join(20)
    assert fixes.count("req_1") == 2 and ClientProposalStore(person.state).count("req_1") == 1


def test_the_own_store_takes_nothing_after_the_move_or_when_the_place_is_not_known(person):
    with own_change(person.state, person.where):
        pass
    person.unknown = True
    with pytest.raises(RecordsMoved, match="cannot be told"), own_change(person.state, person.where):
        pytest.fail("the change was made")
    person.unknown = False
    person.move()
    with pytest.raises(RecordsMoved, match="moved"), own_change(person.state, person.where):
        pytest.fail("the change was made")


def test_without_the_service_everything_stays_the_person_s_own(tmp_path):
    def own():
        return Where(OWN, "not set up")
    person_proposals(tmp_path, where=own).add(proposal("hp_1"))
    person_benchmarks(tmp_path, where=own).keep(result("bench_000000000001"))
    assert ClientProposalStore(tmp_path).count("req_1") == 1 and len(OwnBenchmarks(tmp_path).latest()) == 1


def test_every_measurement_keeps_its_result_where_the_records_are():
    """BenchRunner keeps in the person's own folder unless it is told where; each caller that measures tells it."""
    for name in ("cli.py", "gui/benchmark_window.py", "tools/tools_runtime.py"):
        text = (Path(marker.__file__).parents[1] / name).read_text(encoding="utf-8")
        assert re.search(r"BenchRunner\([^\n]*(\n[^\n]*)?results=person_benchmarks\(", text), name


def test_a_benchmark_on_a_board_is_kept_in_the_service_only_after_the_move(tmp_path, monkeypatch):
    """Before the move its place is device_tests.json with the builds of its model (runtime/device/tested.py), which
    stays; after it an AI's reader finds it at the service as well."""
    from orchestrator.runtime.device.service import record_board_test
    from tests.test_store_builds_switch import Person as BuildsPerson
    from tests.test_board_kv_and_proof import BOARD, DEVICE, a_build, report
    build, digest = a_build(tmp_path / "output", "build-a", b"GGUF"), hashlib.sha256(b"GGUF").hexdigest()
    pinned = SimpleNamespace(build_number=1, commit="abcdef1234567890")
    person = BuildsPerson(tmp_path, monkeypatch)

    def measure():
        return record_board_test([tmp_path / "output"], DEVICE, BOARD, report(), digest, "b" * 64, pinned,
                                 state_dir=person.state)
    monkeypatch.setattr(records_switch, "records_where", lambda: Where(person.place, "test"))
    person.place = OWN
    assert measure() == [build] and not (person.state / "benchmarks").exists()
    person.place = SERVICE
    assert measure() == [build]
    kept = ServiceBenchmarks(person.state, ServiceRuns(person.state, call=person.service))
    (found,) = kept.latest(source="board")
    assert found["device_id"] == DEVICE.device_id and found["model_sha256"] == digest and kept.latest() == []
