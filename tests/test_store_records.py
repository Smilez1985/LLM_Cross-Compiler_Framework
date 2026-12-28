"""The audit log of the tool calls in the store service llmcf-store, part (4a) of step 4 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): entries are only added, checked and redacted again
by the service, with its own time and in a chain whose key only the service has; the framework's client has AuditLog's
methods; while the service does not answer, what must be recorded first raises, and what only reports an end is kept
and handed in later, marked and written once.

The service is a RecordHost reached in this process, or a running service behind its real channel."""

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import pytest

from orchestrator.store_service import client, protocol, waiting
from orchestrator.store_service.channel import Caller, ChannelError, ChannelServer, StoreUnavailable
from orchestrator.store_service.record_store import AUDIT_FILE, E_RECORDS, OPS, RecordHost, checked_entry
from orchestrator.store_service.record_store import BadRequest
from orchestrator.store_service.records_client import PAGE, AuditNotReached, ServiceAudit, reports_an_end
from orchestrator.store_service.service_key import KEYS_FOLDER, ServiceKeyHolder
from orchestrator.tools.audit import AuditLog

ALICE = Caller("alice", "4242", "uid")
BOB = Caller("bob", "4243", "uid")
TOKEN = "hf_" + "a" * 34   # made by concatenation: nothing key-shaped stands in the repository
GRANT = "g_" + "1" * 16


class Service:
    """The host in this process, the way the channel reaches it, behind a switch: `down` (nobody listens) or `broken`
    (the request is served, the answer lost)."""

    def __init__(self, root, caller=ALICE):
        self.root, self.caller = root, caller
        self.host = RecordHost(root)
        self.folder = root / caller.name
        self.folder.mkdir(parents=True, exist_ok=True)
        self.down = self.broken = False
        self.sent = []

    def __call__(self, op, *, address=None, timeout=None, on_progress=None, **fields):
        self.sent.append((op, fields))
        if self.down:
            raise StoreUnavailable("nobody listens")
        request = json.loads(json.dumps(protocol.request(op, **fields)))
        reply = json.loads(json.dumps(self.host.handle(self.caller, self.folder, request)))
        if self.broken:
            raise ChannelError("the call broke off")
        if not reply.get("ok"):
            raise client.StoreRefused(str(reply.get("error")), str(reply.get("message")))
        return reply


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
def audit(service, tmp_path):
    clock = Clock()
    log = ServiceAudit(tmp_path / "state", actor="gui", call=service, clock=clock, sleep=clock.sleep)
    setattr(log, "test_clock", clock)   # read by the tests through now()
    return log


def now(audit):
    return getattr(audit, "test_clock").now


def start(audit, **more):
    return audit.record("mcp", "start_build", "local_write", "ask", "started", arguments={"model": "m"}, **more)


def end(audit, links, outcome="ok", **more):
    return audit.record("mcp", "start_build", "local_write", "ask", outcome, extra={"links": links}, **more)


def entry(**changes):
    return dict(AuditLog.prepared("mcp", "start_build", "local_write", "ask", "started", {"a": 1}), **changes)


# --- the log in the service --------------------------------------------------------------------------------------------

def test_entries_are_added_read_and_checked_like_the_framework_s_own_log(audit, service):
    first = start(audit)
    second = end(audit, [first], detail="done")
    assert (first, second) == (1, 2) and audit.count() == 2
    newest, oldest = audit.entries(10)
    assert newest["outcome"] == "ok" and newest["links"] == [1] and newest["detail"] == "done"
    assert oldest["tool"] == "start_build" and oldest["args_preview"] == '{"model": "m"}'
    assert [e["id"] for e in audit.entries_after(1)] == [2]
    check = audit.check()
    assert check.intact and check.keyed and check.entries == 2 and audit.verify() is None
    assert (service.folder / AUDIT_FILE).is_file()


def test_the_answers_are_those_of_the_framework_s_own_log(audit, tmp_path):
    own = AuditLog(tmp_path / "own.db", key=b"k" * 32)
    for log in (audit, own):
        log.record("mcp", "start_build", "local_write", "ask", "ok", {"a": 1}, extra={"confirm_channel": f"grant:{GRANT}"})
        log.record("mcp", "start_build", "local_write", "ask", "grant_lapsed", extra={"confirm_channel": f"grant:{GRANT}"})

    def told(rows):
        own_words = ("ts", "hash", "prev_hash", "key_id", "extra", "uid")
        return [{k: v for k, v in row.items() if k not in own_words} for row in rows]
    assert told(audit.entries(5)) == told(own.entries(5))
    assert audit.grant_uses(GRANT)[0] == own.grant_uses(GRANT)[0] == 1 and audit.grant_uses(GRANT)[1]
    assert audit.delegation_uses("d_" + "0" * 16) == own.delegation_uses("d_" + "0" * 16) == (0, None)


def test_the_chain_s_key_lies_only_in_the_service_s_folder_and_the_person_s_programs_cannot_continue_it(audit, service):
    start(audit)
    keys = service.root / KEYS_FOLDER
    key_file = keys / "alice.records"
    assert [p.name for p in keys.iterdir()] == ["alice.records"]
    if os.name == "posix":
        assert key_file.stat().st_mode & 0o777 == 0o600 and keys.stat().st_mode & 0o777 == 0o700
        key = json.loads(key_file.read_text(encoding="utf-8"))["current"]
        assert all(key not in p.read_bytes().decode("latin-1") for p in service.folder.iterdir())
    with pytest.raises(RuntimeError, match="different key"):
        AuditLog(service.folder / AUDIT_FILE, key=b"another key").record("x", "y", "read", "allow", "ok")
    changed = sqlite3.connect(service.folder / AUDIT_FILE)
    with changed:
        changed.execute("UPDATE events SET tool = 'forged' WHERE id = 1")
    changed.close()
    assert audit.check().problem == "modified" and audit.verify() == 1


def test_a_key_that_is_gone_is_never_replaced_while_its_log_is_there(audit, service):
    start(audit)
    (service.root / KEYS_FOLDER / "alice.records").unlink()
    service.host = RecordHost(service.root)   # the service started again
    with pytest.raises(AuditNotReached, match="key of this audit log is gone"):
        start(audit)
    assert not (service.root / KEYS_FOLDER / "alice.records").exists()


def test_a_key_file_that_cannot_be_opened_is_named_as_the_audit_log_s(service, tmp_path):
    holder = ServiceKeyHolder.for_records(service.root, "alice")
    holder.path.write_text("no key", encoding="utf-8")
    reply = service.host.handle(ALICE, service.folder, protocol.request("records.audit_count"))
    assert reply["error"] == E_RECORDS and "key file of this audit log cannot be opened" in reply["message"]
    assert holder.path.read_text(encoding="utf-8") == "no key"


def test_each_person_has_a_log_and_a_key_of_their_own(tmp_path):
    alice, bob = Service(tmp_path / "data"), Service(tmp_path / "data", BOB)
    bob.host = alice.host
    start(ServiceAudit(tmp_path / "a", call=alice))
    assert ServiceAudit(tmp_path / "b", call=bob).count() == 0
    start(ServiceAudit(tmp_path / "b", call=bob))
    keys = [ServiceKeyHolder.for_records(tmp_path / "data", n).get() for n in ("alice", "bob")]
    assert all(keys) and keys[0] != keys[1]


def test_no_request_changes_or_deletes_an_entry():
    assert {op for op in OPS if op.startswith("records.audit_")} == {
        "records.audit_append", "records.audit_entries", "records.audit_after", "records.audit_count",
        "records.audit_check", "records.audit_uses", "records.audit_archive"}


# --- what the service takes ----------------------------------------------------------------------------------------------

def test_the_arguments_stay_in_the_program_and_a_secret_is_redacted_on_both_sides(audit, service):
    audit.record("mcp", "tool", "local_write", "ask", "started", {"token": TOKEN, "chunk": "D" * 900},
                 detail=f"with {TOKEN}", omit=("chunk",))
    sent = json.dumps(service.sent)
    assert TOKEN not in sent and "DDDD" not in sent and "not recorded: 900 characters" in sent
    row = checked_entry(entry(args_preview=f"x {TOKEN}", detail=f"y {TOKEN}", tool=TOKEN))
    assert TOKEN not in json.dumps(row)


@pytest.mark.parametrize("changes, reason", [
    ({"ts": "2020-01-01T00:00:00+00:00"}, "exactly its fields"), ({"actor": 5}, "entry.actor"),
    ({"tool": "t" * 257}, "entry.tool"), ({"args_preview": "p" * 501}, "entry.args_preview"),
    ({"approved": 2}, "entry.approved"), ({"approved": "yes"}, "entry.approved"),
    ({"args_sha256": "0" * 63}, "sha256"), ({"outcome": "happened"}, "unknown audit outcome"),
    ({"extra": "{"}, "must be JSON"), ({"extra": "[]"}, "must be an object"), ({"extra": "x" * 2001}, "entry.extra"),
    ({"extra": '{"made_up":1}'}, "unknown audit fields"), ({"extra": '{"uid":"short"}'}, "uid must be"),
    ({"extra": '{"reported_at":"2026-01-01T00:00:00+00:00"}'}, "only the service marks"),
    ({"extra": '{"truncated":5}'}, "list of names"),
])
def test_an_entry_that_is_none_is_refused(service, changes, reason):
    with pytest.raises(BadRequest, match=reason):
        checked_entry(entry(**changes))
    with pytest.raises(client.StoreRefused) as refused:
        service("records.audit_append", entry=entry(**changes))
    assert refused.value.code == protocol.E_REFUSED
    assert service("records.audit_count")["count"] == 0


def test_an_entry_s_own_note_of_fields_it_left_out_is_kept(audit):
    audit.record("mcp", "tool", "read", "allow", "ok", extra={"client": "c" * 3000, "reason_code": "failed"})
    (row,) = audit.entries(1)
    assert row["truncated"] == ["client", "reason_code", "uid"] and row["reason_code"] == "failed" and audit.check().intact


@pytest.mark.parametrize("fields", [{"limit": -1}, {"limit": "5"}, {"limit": True}, {"before": "5"}, {"offset": 2 ** 70}])
def test_a_page_is_asked_with_whole_numbers(service, fields):
    with pytest.raises(client.StoreRefused, match="whole number"):
        service("records.audit_entries", **fields)


def test_a_page_starts_at_an_entry_or_after_a_number_of_them(service):
    with pytest.raises(client.StoreRefused, match="do not go together"):
        service("records.audit_entries", before=5, offset=1)
    assert service("records.audit_entries", before=-2)["entries"] == [], "without an earlier log nothing is below 0"


def test_many_entries_are_read_in_pages_that_new_entries_do_not_shift(audit, service, monkeypatch):
    from orchestrator.store_service import record_store, records_client
    assert PAGE == record_store.MAX_PAGE
    monkeypatch.setattr(records_client, "PAGE", 3)
    monkeypatch.setattr(record_store, "MAX_PAGE", 3)
    for _ in range(8):
        start(audit)
    ask = service.host.handle

    def handle(caller, folder, request):   # another program writes between two pages
        reply = ask(caller, folder, request)
        if request["op"] == "records.audit_entries":
            ask(caller, folder, protocol.request("records.audit_append", entry=entry()))
        return reply
    monkeypatch.setattr(service.host, "handle", handle)
    assert [e["id"] for e in audit.entries(7, 1)] == [7, 6, 5, 4, 3, 2, 1]
    assert len(audit.entries_after(0, 50)) == 3


# --- while the service does not answer ------------------------------------------------------------------------------------

def test_what_must_be_recorded_first_waits_for_the_service_and_then_raises(audit, service):
    service.down = True
    for outcome, tier in (("started", "local_write"), ("confirmation_requested", "local_write"),
                          ("trash_emptied", "framework"), ("ok", "framework")):
        before = now(audit)
        with pytest.raises(AuditNotReached, match="did not take the audit entry"):
            audit.record("gui", "trash", tier, "person", outcome)
        assert now(audit) - before >= client.RESTART_WAIT_SECONDS
    assert audit.waiting.count() == 0


def test_a_service_that_starts_again_takes_the_entry_that_waited(audit, service):
    service.down = True
    pause = audit._pauses["sleep"]

    def sleep(seconds):
        pause(seconds)
        service.down = now(audit) < 3
    audit._pauses["sleep"] = sleep
    assert start(audit) == 1 and now(audit) < client.RESTART_WAIT_SECONDS


def test_the_end_of_a_call_is_kept_and_handed_in_marked_as_late(audit, service):
    started = start(audit)
    service.down = True
    assert end(audit, [started]) == 0 and now(audit) == 0, "the caller is not held up"
    assert audit.record("mcp", "search", "read", "allow", "ok") == 0
    assert audit.record("mcp", "start_build", "local_write", "deny", "denied") == 0
    assert audit.waiting.count() == 3
    service.down = False
    assert start(audit) == 5, "the kept ones went first"
    rows = {e["id"]: e for e in audit.entries(10)}
    assert [rows[i]["outcome"] for i in (2, 3, 4)] == ["ok", "ok", "denied"] and rows[2]["links"] == [1]
    assert all("reported_at" in rows[i] for i in (2, 3, 4)) and "reported_at" not in rows[1] and "reported_at" not in rows[5]
    assert audit.waiting.count() == 0 and audit.check().intact


def test_the_service_s_own_time_stands_beside_the_reported_one(service):
    long_ago = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    late = AuditLog.prepared("mcp", "t", "read", "allow", "ok", extra={"uid": "a" * 32})
    service("records.audit_append", entry=late, reported_at=long_ago)
    (row,) = service("records.audit_entries")["entries"]
    assert row["reported_at"] == long_ago
    assert datetime.now(timezone.utc) - datetime.fromisoformat(row["ts"]) < timedelta(minutes=5)
    for wrong in ("yesterday", "2026-01-01T00:00:00", 5):
        with pytest.raises(client.StoreRefused, match="ISO time"):
            service("records.audit_append", entry=late, reported_at=wrong)
    with pytest.raises(client.StoreRefused, match="needs its uid"):
        service("records.audit_append", entry=entry(), reported_at=long_ago)


def test_an_entry_whose_answer_was_lost_is_written_once(audit, service):
    started = start(audit)
    service.broken = True
    assert end(audit, [started]) == 0 and audit.waiting.count() == 1, "written, but the answer never came"
    service.broken = False
    audit.hand_in()
    assert audit.waiting.count() == 0 and audit.count() == 2
    service.broken = True
    with pytest.raises(AuditNotReached):   # it may stand there, but what it announces does not run
        start(audit)


def test_a_kept_entry_the_service_refuses_is_set_aside_and_blocks_nothing(audit, service):
    audit.waiting.keep({"entry": entry(outcome="forged"), "reported_at": "2026-01-01T00:00:00+00:00"})
    audit.waiting.keep({"something": "else"})
    assert start(audit) == 1
    assert audit.waiting.count() == 0 and audit.waiting.unreadable() == 2


def test_a_log_the_service_cannot_write_keeps_the_kept_entries(audit, service, monkeypatch):
    started = start(audit)
    service.down = True
    end(audit, [started])
    service.down = False
    monkeypatch.setattr(AuditLog, "append", lambda self, row: (_ for _ in ()).throw(sqlite3.OperationalError("locked")))
    with pytest.raises(AuditNotReached, match="cannot be used"):
        start(audit)
    assert audit.waiting.count() == 1 and audit.waiting.unreadable() == 0


def test_a_full_waiting_folder_is_said(audit, service, monkeypatch):
    monkeypatch.setattr(waiting, "MAX_WAITING", 1)
    service.down = True
    assert end(audit, [1]) == 0
    with pytest.raises(AuditNotReached):
        end(audit, [1])


def test_the_kept_entries_lie_beside_ditto_s_offers_private_to_the_person(audit, service, tmp_path):
    service.down = True
    end(audit, [1])
    (kept,) = audit.waiting.files()
    assert kept.parent == tmp_path / "state" / waiting.FOLDER / waiting.AUDIT != waiting.offers_folder(tmp_path / "state")
    if os.name == "posix":
        assert kept.stat().st_mode & 0o777 == 0o600 and kept.parent.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize("outcome, tier, links, only_reports", [
    ("ok", "local_write", [3], True), ("ok", "read", None, True), ("denied", "local_write", None, True),
    ("ok", "local_write", None, False), ("error", "framework", None, False), ("started", "read", None, False),
    ("grant_lapsed", "read", [1], False), ("policy_changed", "framework", None, False)])
def test_what_only_reports_an_end(outcome, tier, links, only_reports):
    assert reports_an_end(AuditLog.prepared("mcp", "t", tier, "allow", outcome,
                                            extra={"links": links})) is only_reports


def test_a_reader_is_told_at_once_that_the_log_is_not_reached(audit, service):
    service.down = True
    for read in (audit.entries, audit.count, audit.check, audit.verify, lambda: audit.entries_after(0),
                 lambda: audit.grant_uses(GRANT)):
        with pytest.raises(AuditNotReached, match="could not be reached"):
            read()
    assert now(audit) == 0


# --- the log put aside ----------------------------------------------------------------------------------------------------

def test_only_the_person_puts_the_log_aside_and_the_new_one_names_the_old(audit, service, tmp_path):
    assert audit.archive() is None and audit.count() == 0
    start(audit)
    with pytest.raises(AuditNotReached, match="only the person"):
        ServiceAudit(tmp_path / "state", actor="mcp", call=service).archive()
    old = audit.archive()
    assert old.parent == service.folder and old.is_file()
    (first,) = audit.entries(5)
    assert first["tool"] == "audit_log" and old.name in first["detail"] and audit.check().intact
    key = ServiceKeyHolder.for_records(service.root, "alice").get()
    assert key is not None
    assert AuditLog(old, key=key.encode()).check().entries == 1


# --- the tool registry on it, and the real channel -------------------------------------------------------------------------

def test_the_registry_refuses_a_change_and_still_serves_a_read_without_the_service(audit, service, tmp_path):
    from pydantic import BaseModel
    from orchestrator.tools.policy import PolicyStore
    from orchestrator.tools.registry import AuditUnavailable, ToolContext, ToolRegistry, ToolSpec, ToolTier

    class Nothing(BaseModel):
        pass

    class Done(BaseModel):
        done: bool = True
    ran = []
    registry = ToolRegistry(PolicyStore(tmp_path / "state"), audit)
    registry.register(ToolSpec("probe_read", "Read", "Reads.", ToolTier.READ, Nothing, Done,
                               lambda inp: ran.append("read") or Done()))
    registry.register(ToolSpec("probe_write", "Write", "Writes.", ToolTier.LOCAL_WRITE, Nothing, Done,
                               lambda inp: ran.append("write") or Done()))
    who = ToolContext(actor="cli", confirm=lambda *a, **k: True)
    registry.call("probe_write", {}, who)
    assert ran == ["write"] and [e["outcome"] for e in audit.entries(5)][0] == "ok"
    service.down = True
    with pytest.raises(AuditUnavailable, match="was not run"):
        registry.call("probe_write", {}, who)
    registry.call("probe_read", {}, who)
    assert ran == ["write", "read"] and audit.waiting.count() >= 1


@pytest.mark.skipif(os.name != "posix", reason="a socket address of the test's own")
def test_two_programs_write_one_chain_through_the_real_channel(tmp_path, monkeypatch):
    from orchestrator.store_service import service as service_module
    from orchestrator.store_service.folders import FolderState
    served = service_module.StoreService(tmp_path / "data")
    (tmp_path / "data" / "me").mkdir(parents=True)
    monkeypatch.setattr(served, "_folder", lambda caller: FolderState(tmp_path / "data" / "me"))
    monkeypatch.setattr("orchestrator.store_service.record_store.folder_name", lambda caller: "me")
    import tempfile
    with tempfile.TemporaryDirectory() as short:   # a socket's path is at most about 100 characters
        address = os.path.join(short, "s")
        server = ChannelServer(address, served.handle)
        server.start()
        running = threading.Thread(target=server.serve_forever, daemon=True)
        running.start()

        def call(op, **fields):
            return client.call(op, address=address, **fields)
        try:
            logs = [ServiceAudit(tmp_path / str(n), call=call) for n in range(2)]
            threads = [threading.Thread(target=lambda log=log: [start(log) for _ in range(15)]) for log in logs]
            for t in threads:
                t.start()
            for t in threads:
                t.join(30)
            check = logs[0].check()
            assert check.intact and check.entries == 30 and len({e["uid"] for e in logs[1].entries(50)}) == 30
        finally:
            server.stop()
            running.join(10)
