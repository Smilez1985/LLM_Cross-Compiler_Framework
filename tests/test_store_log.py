"""The framework's log in the store service llmcf-store, part (4d) of step 4 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 162): every entry lies on this disk before it is sent, none is written
twice, logging never waits, and what a crash left the next program hands in."""

import json
import logging
import os
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from orchestrator.store_service import client, log_client, spool
from orchestrator.store_service.log_client import LogNotReached, ServiceLog, ServiceLogHandler, hand_in, waiting_folder
from orchestrator.store_service.log_store import LOG_FOLDER, SOURCES_FILE
from orchestrator.utils import framework_log
from orchestrator.utils.logging import LogFormat, StructuredFormatter
from tests.test_store_runs import TOKEN, Service


@pytest.fixture
def service(tmp_path):
    return Service(tmp_path / "data")


@pytest.fixture
def state(tmp_path):
    return tmp_path / "state"


@pytest.fixture
def program(service, state):
    """Makes programs that log: (handler, logger) each, closed at the end."""
    made = []

    def make(**options):
        handler = ServiceLogHandler(state, call=service, **{"sender": False, **options})
        handler.setFormatter(StructuredFormatter(LogFormat.JSON))
        logger = logging.Logger(f"Part{len(made)}", logging.DEBUG)
        logger.addHandler(handler)
        made.append(handler)
        return handler, logger
    yield make
    service.down = True
    for handler in made:
        handler.close()


@pytest.fixture
def log(state, service):
    return ServiceLog(state, call=service)


def words(entries):
    return [entry["message"] for entry in entries]


def files(state):
    folder = waiting_folder(state)
    return sorted(p.name for p in folder.iterdir() if p.name != ".lock") if folder.is_dir() else []


def gone(handler):
    """The handler's program crashed: its files stay, its process is no more."""
    handler._spool.close()
    handler._ended = True
    path = handler._journal()
    path.write_text(json.dumps(dict(json.loads(path.read_text()), pid=2 ** 22 + 7)))


def entry(**changes):
    return {"timestamp": "2026-12-28T03:00:00.5", "level": "INFO", "logger_name": "A", "message": "m", **changes}


def append(service, *entries, offset=0, source="log-0123456789abcdef", **more):
    text = "".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in entries)
    return service("records.log_append", source=source, offset=offset, text=text, **more)


# --- writing ------------------------------------------------------------------------------------------------------------

def test_the_entries_of_every_program_are_in_the_service_in_the_order_of_their_time(program, log):
    (one, first), (two, second) = program(), program()
    first.info("a")
    second.warning("b")
    first.error("c")
    assert one.send() and two.send()
    assert words(log.entries()) == ["a", "b", "c"], "the batches came as a, c, b"
    assert words(log.entries(level="warning")) == ["b", "c"] and words(log.entries(limit=1)) == ["c"]
    assert words(log.entries(part="part1")) == ["b"]
    now = datetime.now()
    assert log.entries(since=now + timedelta(minutes=1)) == [] == log.entries(until=now - timedelta(minutes=1))
    newest = log.entries()[-1]
    assert newest["received_at"] and "handed_in_late" not in newest and framework_log.entry_text(newest)


def test_an_entry_lies_on_the_disk_before_it_is_sent_and_nowhere_after_the_end(program, state, service, log):
    handler, logger = program()
    logger.info("x")
    assert service.sent == [] and words(log.waiting()) == ["x"] and len(files(state)) == 2
    if os.name == "posix":
        folder = waiting_folder(state)
        assert folder.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in folder.iterdir())
    handler.close()
    assert files(state) == [] and words(log.entries()) == ["x"]
    logger.info("after the end")
    assert files(state) == []


def test_a_program_that_logs_nothing_leaves_nothing(program, state):
    handler, _logger = program()
    handler.close()
    assert files(state) == []


def test_logging_never_waits_and_never_raises(program, service, state, log, monkeypatch):
    handler, logger = program()
    service.down = True
    logger.info("kept")
    assert not handler.send() and words(log.waiting()) == ["kept"]
    monkeypatch.setattr(spool.LineSpool, "_write", lambda *a: (_ for _ in ()).throw(OSError("full")))
    logger.info("lost")
    monkeypatch.undo()
    service.down = False
    logger.info("later")
    assert handler.send() and words(log.entries()) == ["kept", "later"]


def test_a_batch_whose_answer_was_lost_is_written_once(program, service, log):
    handler, logger = program()
    logger.info("one")
    service.broken = True
    assert not handler.send()
    logger.info("two")
    service.broken = False
    assert handler.send() and words(log.entries()) == ["one", "two"]


def test_secrets_never_reach_the_disk_or_the_service(program, state, service, log):
    handler, logger = program()
    logger.info("token %s", TOKEN, extra={"deep": {"list": [TOKEN]}})
    assert TOKEN not in "".join(p.read_text() for p in waiting_folder(state).iterdir())
    handler.send()
    append(service, entry(message=TOKEN, extra_fields={"a": [TOKEN]}))
    assert TOKEN not in (service.folder / LOG_FOLDER / framework_log.FRAMEWORK_LOG).read_text()
    assert len(log.entries()) == 2


def test_a_long_entry_is_shortened_and_not_lost(program, log):
    handler, logger = program()
    try:
        raise ValueError("\U0001F600" * 40000)
    except ValueError:
        logger.exception("long", extra={"much": "x" * 90000, "program": "cli"})
    handler.send()
    (found,) = log.entries()
    assert found["message"] == "long" and found["extra_fields"] == {"program": "cli", "shortened": True}
    assert found["exception_type"] == "ValueError" and found["stack_trace"].startswith("[...] ")
    assert framework_log.shortened(entry()) == entry()


def test_what_had_no_room_is_counted(program, service, log, monkeypatch):
    handler, logger = program()
    monkeypatch.setattr(spool, "MAX_SPOOL", 500)
    service.down = True
    for n in range(20):
        logger.info("n%d", n)
    service.down = False
    handler.send()
    logger.info("again")
    handler.send()
    found = words(log.entries())
    kept = [w for w in found if w.startswith("n")]
    assert kept and len(found) == len(kept) + 2 and "again" in found
    assert any(w.startswith(f"{20 - len(kept)} entries were not kept") for w in found)


def test_the_sender_hands_in_by_itself_and_an_error_at_once(program, log, monkeypatch):
    monkeypatch.setattr(log_client, "SEND_SECONDS", 60)
    handler, logger = program(sender=True)
    logger.error("now")
    deadline = time.monotonic() + 20
    while not log.entries() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert words(log.entries()) == ["now"]
    logger.info("at the end")
    handler.close()
    assert words(log.entries()) == ["now", "at the end"] and not handler._sender.is_alive()


def test_the_sender_s_own_words_are_not_logged(program, service, log):
    handler, logger = program(sender=True)
    real = handler._call

    def talking(op, **fields):
        logger.warning("I am sending")
        return real(op, **fields)
    handler._call = talking
    logger.error("one")
    handler.close()
    assert "one" in words(log.entries()) and threading.current_thread() is not handler._sender
    assert words(log.entries()).count("I am sending") <= 1, "only the main thread's last sending may say it"


@pytest.mark.skipif(not hasattr(os, "fork"), reason="no fork on this system")
def test_a_forked_process_has_a_file_of_its_own(tmp_path):
    code = f"""
import json, logging, os
from orchestrator.store_service.log_client import ServiceLogHandler, waiting_folder
from orchestrator.store_service.channel import StoreUnavailable
from orchestrator.utils.logging import LogFormat, StructuredFormatter
def call(op, **fields): raise StoreUnavailable("x")
state = {str(tmp_path)!r}
handler = ServiceLogHandler(state, call=call)
handler.setFormatter(StructuredFormatter(LogFormat.JSON))
logger = logging.Logger("P"); logger.addHandler(handler)
logger.info("parent")
pid = os.fork()
if pid == 0:
    logger.info("child"); os._exit(0)
os.waitpid(pid, 0)
logger.info("parent again")
print(json.dumps(sorted([json.loads(l)["message"] for l in p.read_text().splitlines()]
                        for p in waiting_folder(state).glob("*.lines"))))
"""
    run = subprocess.run([sys.executable, "-W", "ignore", "-c", code], capture_output=True, text=True, timeout=60,
                         cwd=Path(__file__).resolve().parents[1])   # the package need not be installed
    assert run.returncode == 0 and json.loads(run.stdout) == [["child"], ["parent", "parent again"]], run.stderr


# --- what others left ---------------------------------------------------------------------------------------------------

def test_the_next_program_hands_in_what_a_crash_left(program, service, state, log):
    crashed, logger = program()
    logger.info("one")
    crashed.send()
    logger.critical("the last words")
    gone(crashed)
    running, other = program()
    other.info("mine")
    service.down = True
    assert hand_in(waiting_folder(state), service) == 0
    service.down = False
    assert hand_in(waiting_folder(state), service) == 1
    assert words(log.entries()) == ["one", "the last words"] and words(log.waiting()) == ["mine"]
    assert log.entries()[-1]["handed_in_late"] is True and "handed_in_late" not in log.entries()[0]
    assert hand_in(waiting_folder(state), service) == 0 and len(files(state)) == 2


def test_what_is_refused_or_no_journal_is_set_aside(program, service, state, log):
    handler, logger = program()
    logger.info("x")
    real, handler._call = handler._call, lambda op, **f: service(op, **{**f, "source": "?"})
    assert not handler.send() and all(name.endswith(".unreadable") for name in files(state))
    handler._call = real
    logger.info("y")
    assert handler.send() and words(log.entries()) == ["y"]
    (waiting_folder(state) / "log-x.json").write_text("{")
    assert hand_in(waiting_folder(state), service) == 0 and "log-x.json.unreadable" in files(state)


# --- the service --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", ["no json", "[]", json.dumps(entry(level="LOUD")), json.dumps(entry(message=3)),
                                  json.dumps(entry(timestamp="soon")), json.dumps(entry(timestamp="2026-12-28T03:00:00+00:00")),
                                  '{"timestamp": "2026-12-28T03:00:00"}', json.dumps(entry(extra=json.loads("[" * 40 + "]" * 40)))])
def test_a_line_that_is_no_entry_is_dropped_and_counted(service, log, line):
    assert append(service, line, entry(message="good"))["dropped"] == 1 and words(log.entries()) == ["good"]


def test_only_the_service_says_when_it_came(service, log):
    append(service, entry(received_at="1999", handed_in_late=True))
    (found,) = log.entries()
    assert found["received_at"] > "2026" and "handed_in_late" not in found


@pytest.mark.parametrize("fields, reason", [
    ({"source": "../x"}, "source"), ({"offset": -1}, "offset"), ({"offset": True}, "offset"), ({"text": "x"}, "whole lines"),
    ({"text": "x" * 200000 + "\n"}, "at most")])
def test_a_request_that_is_none_is_refused(service, fields, reason):
    with pytest.raises(client.StoreRefused, match=reason):
        service("records.log_append", **{"source": "log-01234567", "offset": 0, "text": "x\n", **fields})


@pytest.mark.parametrize("fields", [{"level": "LOUD"}, {"part": 3}, {"limit": 0}, {"since": "soon"},
                                    {"until": "2026-12-28T03:00:00+00:00"}])
def test_a_question_that_is_none_is_refused(service, fields):
    with pytest.raises(client.StoreRefused):
        service("records.log_entries", **fields)


def test_the_log_is_limited_and_only_the_service_moves_its_files(service, log, monkeypatch):
    monkeypatch.setattr(framework_log, "FRAMEWORK_LOG_BYTES", 300)
    offset = 0
    for n in range(30):
        offset = append(service, entry(message=f"n{n}", timestamp=f"2026-12-28T03:00:{n:02d}"), offset=offset)["received"]
    kept = words(log.entries())
    assert kept == [f"n{n}" for n in range(30 - len(kept), 30)] and 4 <= len(kept) < 20
    assert len(framework_log.log_files(service.folder / LOG_FOLDER)) == 4


def test_how_much_a_source_sent_is_remembered_after_a_restart(tmp_path, log):
    first = Service(tmp_path / "data")
    append(first, entry(message="one"))
    again = Service(tmp_path / "data")
    assert append(again, entry(message="one"))["dropped"] == 0
    assert words(ServiceLog(tmp_path, call=again).entries()) == ["one"]
    with sqlite3.connect(again.folder / LOG_FOLDER / SOURCES_FILE) as db:
        db.execute("UPDATE sources SET updated = '2020'")
    db.close()
    append(again, entry(message="two"), source="log-other-program")
    with sqlite3.connect(again.folder / LOG_FOLDER / SOURCES_FILE) as db:
        assert db.execute("SELECT source FROM sources").fetchall() == [("log-other-program",)]
    db.close()


def test_the_log_works_while_the_audit_log_does_not(service, log, monkeypatch):
    monkeypatch.setattr(service.host, "audit", lambda *a: (_ for _ in ()).throw(OSError("gone")))
    append(service, entry())
    assert words(log.entries()) == ["m"]


def test_a_reader_is_told_that_the_log_is_not_reached_and_sees_what_waits(program, service, state):
    handler, logger = program()
    log = ServiceLog(state, call=service, handler=handler)
    logger.info("mine")
    assert words(log.entries()) == ["mine"], "its own newest entries are sent first"
    service.down = True
    logger.error("why it is down")
    with pytest.raises(LogNotReached, match="could not be reached"):
        log.entries()
    assert words(log.waiting(level="ERROR")) == ["why it is down"]
