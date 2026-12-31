#!/usr/bin/env python3
"""
The records of builds, jobs, fix proposals and benchmarks in the store service `llmcf-store` (step (4) of the account
llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). Part (4b-2): the build requests, the build
attempts with their full logs, and the proof the archive asks for. Part (4c): the jobs, which run like builds, and the
fix proposals of AI apps and the benchmark results, which are kept whole at once.

A record is one *run* of a kind (KINDS: `request`, `build`, `job`; WHOLE: `proposal`, `benchmark`) and an id, in the person's folder in the service's data
(RUNS_FILE; the logs in LOGS_FOLDER), so no program of the person's account can write it. The program that opens a run
gets a ticket, and only with it is the run continued and ended; an ended run never changes. The same id opened again (an
interrupted build that is continued) is a new run beside the earlier one. Every time is the service's own; what was
handed in late says so (`reported_at`: the time its program named). Opening and ending a run are entries of the
person's audit log. Requests:

- `records.run_open` {kind, id, facts, state}: {run, ticket}. `facts` say what it is and never change; `state` is its
  progress, with a `status`.
- `records.run_add` {kind, id, facts, reported_at?}: {run}. A record of WHOLE, ended as it is kept. Added again with
  the same facts (its answer was lost), it changes nothing; an id is never used for other facts. A proposal passes the
  checks of the framework again (its form, the dangerous-command filter), and a build request has at most
  client_proposals.MAX_PER_REQUEST of them (E_LIMIT). A benchmark says its `source` (SOURCES).
- `records.run_update` {kind, id, run, ticket, state}: the new state (not an end).
- `records.run_log` {id, run, ticket, offset, text}: {received}: whole lines of a build's log. `offset` counts the bytes
  its program sent before; what the service holds already is not written twice, and a gap is refused. The lines are
  redacted again; the file keeps the first 4 and the last 12 MiB (Core/build_logs.py).
- `records.run_end` {kind, id, run, ticket, state, reported_at?}: the end; its status is one of ENDS of its kind. Asked again
  after a lost answer, it changes nothing.
- `records.run_list` {kind, limit, before?, about?}: {runs}, newest first, at most MAX_RUNS; `about` picks the
  proposals of a request or the benchmarks of a source. A job is listed without its result. `records.run_get` {kind, id,
  run?}: {found} (the newest run without `run`), whole. A run says whether its program still runs (`running`) and how
  many bytes its record has (`size`).
- `records.run_log_read` {id, run, offset}: {text, next, size}: a part of a log, from a byte offset.
- `records.run_delete` {actor, runs}: {deleted, freed}: only the person, only runs that do not run, for good; written to
  the audit log before anything goes.

What this cannot do: a program of the person's account can hand in a build, a job or a benchmark that never happened. It is a new,
visible and audited record; what is there it cannot change.

`unproved` answers the archive (archive.py): an offer with the ground `tested` is taken only when an ended run here
teaches exactly it. The service makes the lesson again from its own record with the archive's own extractors
(Core/archive_extractors.py) and compares the key, the sentence and the value, so neither a changed manifest nor a
changed request file in the person's account teaches anything. A fact about a variant that names a build for its page
needs that build's record the same way. It is asked once the person's records moved into the
service (RECORDS_MARKER; records_switch.py); until then the framework's records are the person's own.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.marker import RECORDS_MARKER
from orchestrator.store_service.run_limits import (E_LIMIT, MAX_FIELDS, MAX_LOG_PART, MAX_RUNS, RUNS_FILE, UNKNOWN,
                                                   max_state)
from orchestrator.utils import process_identity
from orchestrator.utils.actors import is_person
from orchestrator.utils.helpers import redact_secrets

OPS = ("records.run_open", "records.run_update", "records.run_log", "records.run_end", "records.run_list",
       "records.run_get", "records.run_log_read", "records.run_delete", "records.run_add")
LOGS_FOLDER = "build_logs"
KINDS = ("request", "build", "job")     # opened, continued with their ticket, ended
WHOLE = ("proposal", "benchmark")       # kept whole at once
_BUILD_ENDS = ("completed", "failed", "error", "cancelled", "interrupted")
ENDS = {"request": _BUILD_ENDS, "build": _BUILD_ENDS,
        "job": ("done", "failed", "cancelled", "expired", "interrupted")}   # job_service.TERMINAL_STATES and the last
_ANY_END = frozenset(end for ends in ENDS.values() for end in ends)
SOURCES = ("computer", "board")         # where a benchmark was measured
_ABOUT = {"proposal": "request_id", "benchmark": "source"}   # the fact a list can pick by
MAX_DEPTH = 16
MAX_DELETE = 2000
_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
_STATUS = re.compile(r"[a-z_]{1,40}")
_ARTIFACT = re.compile(r"a_[0-9a-f]{16}")
_TABLE = """CREATE TABLE IF NOT EXISTS runs (
    n INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, id TEXT NOT NULL, run INTEGER NOT NULL,
    ticket TEXT NOT NULL, facts TEXT NOT NULL, state TEXT NOT NULL, opened TEXT NOT NULL, updated TEXT NOT NULL,
    ended TEXT, reported_at TEXT, moved INTEGER NOT NULL DEFAULT 0, pid INTEGER NOT NULL, process_started REAL,
    log_bytes INTEGER NOT NULL DEFAULT 0, about TEXT NOT NULL DEFAULT '', UNIQUE (kind, id, run))"""


def _refuse(reason: str) -> Exception:
    from orchestrator.store_service.record_store import BadRequest
    return BadRequest(reason)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _digest(ticket: str) -> str:
    return hashlib.sha256(ticket.encode("utf-8", "surrogatepass")).hexdigest()


def _clean(value: Any, depth: int = 0) -> Any:
    """A JSON value with the secrets of its texts redacted."""
    if depth > MAX_DEPTH:
        raise _refuse(f"the fields are nested deeper than {MAX_DEPTH} levels")
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, list):
        return [_clean(item, depth + 1) for item in value]
    if isinstance(value, dict):
        return {redact_secrets(str(key)): _clean(item, depth + 1) for key, item in value.items()}
    return value


def _fields(request: Dict[str, Any], key: str, limit: int = MAX_FIELDS) -> Dict[str, Any]:
    value = request.get(key)
    if not isinstance(value, dict):
        raise _refuse(f"{key} must be an object")
    value = _clean(value)
    if len(json.dumps(value, ensure_ascii=False).encode("utf-8", "surrogatepass")) > limit:
        raise _refuse(f"{key} must be at most {limit} bytes")
    return value


def _state(request: Dict[str, Any], *, ends: bool) -> Dict[str, Any]:
    kind = str(request.get("kind"))
    state, allowed = _fields(request, "state", max_state(kind)), ENDS.get(kind, ())
    status = state.get("status")
    if not isinstance(status, str) or not _STATUS.fullmatch(status):
        raise _refuse("state.status must be one word")
    if (status in allowed) != ends or (not ends and status in _ANY_END):
        raise _refuse(f"state.status must {'be' if ends else 'not be'} an end ({', '.join(allowed)})")
    return state


def _whole(value: Any, name: str, least: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not least <= value < 2 ** 63:
        raise _refuse(f"{name} must be a whole number from {least}")
    return value


def _kind(fields: Dict[str, Any], kinds: Tuple[str, ...]) -> str:
    kind = fields.get("kind")
    if kind not in kinds:
        raise _refuse(f"kind must be one of {', '.join(kinds)}")
    return str(kind)


def _named(fields: Dict[str, Any], kinds: Tuple[str, ...] = KINDS + WHOLE) -> Tuple[str, str]:
    kind, name = _kind(fields, kinds), fields.get("id")
    if not isinstance(name, str) or not _ID.fullmatch(name):
        raise _refuse(f"id must be the id of a {kind}")
    return kind, name


def _checked_proposal(facts: Dict[str, Any]) -> None:
    """The checks BuildService.propose_fix makes, again: a program can hand a proposal in without them."""
    from orchestrator.Core.client_proposals import ClientProposal
    from orchestrator.Core.ditto_manager import HealingAnalysis, dangerous_command
    if set(facts) != set(ClientProposal.__dataclass_fields__):
        raise _refuse("facts must be a fix proposal with exactly its fields")
    if any(not isinstance(value, str) for key, value in facts.items() if key != "confidence"):
        raise _refuse("the fields of a fix proposal must be texts")
    if not _ID.fullmatch(facts["request_id"]):
        raise _refuse("facts.request_id must be the id of a request")
    try:
        HealingAnalysis.model_validate({"summary": facts["summary"], "root_cause": facts["root_cause"],
                                        "fix_command": facts["manual_step"], "confidence": facts["confidence"],
                                        "target": facts["where"]})
    except ValueError:
        raise _refuse("the fix proposal is not valid") from None
    if dangerous_command(facts["manual_step"], facts["root_cause"], facts["summary"]):
        raise _refuse("the fix proposal contains a dangerous command")


def moved_run(entry: Dict[str, Any]) -> Dict[str, Any]:
    """An ended record from before the service (records_move.py), checked and redacted as a new one: its fields as
    RunStore.take_moved takes them. `opened` and `ended` are the times its program named."""
    kind, name = _named(entry)
    facts = _fields(entry, "facts")
    if kind == "proposal":
        _checked_proposal(facts)
    elif kind == "benchmark" and facts.get("source") not in SOURCES:
        raise _refuse(f"facts.source must be one of {', '.join(SOURCES)}")
    state: Dict[str, Any] = {}
    if kind in KINDS:
        gone = kind == "build" and entry.get("state") == {"status": UNKNOWN}
        state = {"status": UNKNOWN} if gone else _state(entry, ends=True)
    times = [entry.get(key) for key in ("opened", "ended")]
    if kind in WHOLE:
        times[1] = times[0]
    if not all(_is_time(value) for value in times):
        raise _refuse("opened and ended must be ISO times with their zone")
    return {"kind": kind, "id": name, "facts": facts, "state": state, "opened": _utc(times[0]), "ended": _utc(times[1]),
            "about": str(facts[_ABOUT[kind]]) if kind in _ABOUT else ""}


class RunStore:
    """The runs of one person: `folder` is their folder in the service's data."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._lock = threading.Lock()

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.folder / RUNS_FILE, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute(_TABLE)
        return db

    def _log_path(self, name: str, run: int) -> Path:
        return self.folder / LOGS_FOLDER / f"{name}.{run}.log"

    # --- writing ----------------------------------------------------------------------------------------------------

    def open(self, caller: Caller, request: Dict[str, Any], audit: Any) -> Dict[str, Any]:
        kind, name = _named(request, KINDS)
        facts, state = _fields(request, "facts"), _state(request, ends=False)
        ticket = secrets.token_urlsafe(32)
        with self._lock, closing(self._db()) as db:
            last = db.execute("SELECT MAX(run) FROM runs WHERE kind = ? AND id = ?", (kind, name)).fetchone()[0]
            run = int(last or 0) + 1
            audit.record(caller.name, "run_record", "framework", "person", "ok",
                         arguments={"kind": kind, "id": name, "run": run}, detail=f"opened {kind} {name}, run {run}")
            now = _now()
            with db:
                db.execute("INSERT INTO runs (kind, id, run, ticket, facts, state, opened, updated, pid, "
                           "process_started) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (kind, name, run, _digest(ticket), _json(facts), _json(state), now, now, int(caller.pid),
                            process_identity.started_at(caller.pid) if caller.pid else None))
        return protocol.answer(run=run, ticket=ticket)

    def add(self, caller: Caller, request: Dict[str, Any], audit: Any) -> Dict[str, Any]:
        """Keeps a record of WHOLE (module text)."""
        from orchestrator.Core.client_proposals import MAX_PER_REQUEST
        from orchestrator.store_service.record_store import LimitReached
        kind, name = _named(request, WHOLE)
        facts, reported_at = _fields(request, "facts"), _reported(request)
        if kind == "proposal":
            _checked_proposal(facts)
        elif facts.get("source") not in SOURCES:
            raise _refuse(f"facts.source must be one of {', '.join(SOURCES)}")
        text, about = _json(facts), str(facts[_ABOUT[kind]])
        with self._lock, closing(self._db()) as db:
            known = db.execute("SELECT facts FROM runs WHERE kind = ? AND id = ?", (kind, name)).fetchone()
            if known is not None:
                if known["facts"] != text:
                    raise _refuse(f"{kind} {name} is kept with other facts; a record never changes")
                return protocol.answer(run=1)
            if kind == "proposal" and db.execute("SELECT COUNT(*) FROM runs WHERE kind = ? AND about = ?",
                                                 (kind, about)).fetchone()[0] >= MAX_PER_REQUEST:
                raise LimitReached(f"build request {about} already has {MAX_PER_REQUEST} proposals from AI clients")
            audit.record(caller.name, "run_record", "framework", "person", "ok", arguments={"kind": kind, "id": name},
                         detail=f"kept {kind} {name}" + (" (handed in late)" if reported_at else ""))
            now = _now()
            with db:
                db.execute("INSERT INTO runs (kind, id, run, ticket, facts, state, opened, updated, ended, reported_at, "
                           "pid, about) VALUES (?, ?, 1, '', ?, '{}', ?, ?, ?, ?, ?, ?)",
                           (kind, name, text, now, now, now, reported_at, int(caller.pid), about))
        return protocol.answer(run=1)

    def _mine(self, db: sqlite3.Connection, request: Dict[str, Any]) -> sqlite3.Row:
        """The run the request's ticket was given for."""
        kind, name = _named(request, KINDS)
        row = db.execute("SELECT * FROM runs WHERE kind = ? AND id = ? AND run = ?",
                         (kind, name, _whole(request.get("run"), "run", 1))).fetchone()
        ticket = request.get("ticket")
        if row is None or not isinstance(ticket, str) or not hmac.compare_digest(row["ticket"], _digest(ticket)):
            raise _refuse("no run is kept for this ticket")
        return row

    def update(self, request: Dict[str, Any]) -> Dict[str, Any]:
        state = _state(request, ends=False)
        with self._lock, closing(self._db()) as db:
            row = self._mine(db, request)
            if row["ended"]:
                raise _refuse("this run has ended; an ended run never changes")
            with db:
                db.execute("UPDATE runs SET state = ?, updated = ? WHERE n = ?", (_json(state), _now(), row["n"]))
        return protocol.answer()

    def log(self, request: Dict[str, Any]) -> Dict[str, Any]:
        from orchestrator.store_service.record_store import RecordsFailed
        offset, text = _whole(request.get("offset"), "offset"), request.get("text")
        if not isinstance(text, str) or not text.endswith("\n"):
            raise _refuse("text must be whole lines")
        data = text.encode("utf-8", "replace")
        if len(data) > MAX_LOG_PART:
            raise _refuse(f"text must be at most {MAX_LOG_PART} bytes")
        with self._lock, closing(self._db()) as db:
            row = self._mine(db, request)
            if row["kind"] != "build":
                raise _refuse("only a build has a log")
            received = int(row["log_bytes"])
            if row["ended"] or offset + len(data) <= received:
                return protocol.answer(received=received)
            if offset > received:
                raise _refuse(f"the log holds {received} bytes; the part starts at {offset}")
            log = self._log(row)
            log.append(data[received - offset:].decode("utf-8", "replace")[:-1])
            log.close()
            if log.failed:
                raise RecordsFailed("the build's log cannot be written")
            received = offset + len(data)
            with db:
                db.execute("UPDATE runs SET log_bytes = ?, updated = ? WHERE n = ?", (received, _now(), row["n"]))
        return protocol.answer(received=received)

    def _log(self, row: sqlite3.Row) -> Any:
        from orchestrator.Core.build_logs import BuildLog
        path = self._log_path(row["id"], row["run"])
        header = dict(json.loads(row["facts"]), build_id=row["id"], started=row["opened"])
        return BuildLog(path.parent, header, path.name[:-len(".log")])

    def end(self, caller: Caller, request: Dict[str, Any], audit: Any) -> Dict[str, Any]:
        state, reported_at = _state(request, ends=True), _reported(request)
        with self._lock, closing(self._db()) as db:
            row = self._mine(db, request)
            if row["ended"]:
                return protocol.answer(ended=row["ended"])
            audit.record(caller.name, "run_record", "framework", "person", "ok",
                         arguments={"kind": row["kind"], "id": row["id"], "run": row["run"]},
                         detail=f"ended {row['kind']} {row['id']}, run {row['run']}: {state['status']}"
                                + (" (handed in late)" if reported_at else ""))
            if row["kind"] == "build":
                self._log(row).finish()
            now = _now()
            with db:
                db.execute("UPDATE runs SET state = ?, updated = ?, ended = ?, reported_at = ? WHERE n = ?",
                           (_json(state), now, now, reported_at, row["n"]))
        return protocol.answer(ended=now)

    def take_moved(self, runs: Iterable[Dict[str, Any]], logs: Path) -> None:
        """Keeps the runs of moved_run() marked as moved, in their order, each build with its log from `logs`. What a
        move that broke off had kept is replaced."""
        with self._lock, closing(self._db()) as db, db:
            db.execute("DELETE FROM runs WHERE moved = 1")
            for item in runs:
                kind, name = item["kind"], item["id"]
                run = 1 + int(db.execute("SELECT MAX(run) FROM runs WHERE kind = ? AND id = ?",
                                         (kind, name)).fetchone()[0] or 0)
                db.execute("INSERT INTO runs (kind, id, run, ticket, facts, state, opened, updated, ended, moved, pid, "
                           "about) VALUES (?, ?, ?, '', ?, ?, ?, ?, ?, 1, 0, ?)",
                           (kind, name, run, _json(item["facts"]), _json(item["state"]), item["opened"], item["ended"],
                            item["ended"], item["about"]))
                log = Path(logs) / f"{name}.log"
                if kind == "build" and log.is_file():
                    path = self._log_path(name, run)
                    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    os.replace(log, path)

    # --- reading ----------------------------------------------------------------------------------------------------

    def _told(self, row: sqlite3.Row) -> Dict[str, Any]:
        """A run as the service answers it: everything but its ticket."""
        told = {key: row[key] for key in ("n", "kind", "id", "run", "opened", "updated", "ended", "reported_at")}
        told.update(facts=json.loads(row["facts"]), state=json.loads(row["state"]), moved=bool(row["moved"]),
                    running=_runs(row), log_size=0,
                    size=len(row["facts"].encode("utf-8", "replace")) + len(row["state"].encode("utf-8", "replace")))
        if row["kind"] == "build":
            try:
                told["log_size"] = self._log_path(row["id"], row["run"]).stat().st_size
            except OSError:
                pass
        return told

    def list(self, request: Dict[str, Any]) -> Dict[str, Any]:
        kind, about = _kind(request, KINDS + WHOLE), request.get("about")
        if about is not None and (kind not in _ABOUT or not isinstance(about, str)):
            raise _refuse("about picks proposals by their request and benchmarks by their source")
        limit = min(_whole(request.get("limit", MAX_RUNS), "limit"), MAX_RUNS)
        before = _whole(request["before"], "before") if request.get("before") is not None else 2 ** 63 - 1
        with closing(self._db()) as db:
            rows = db.execute("SELECT * FROM runs WHERE kind = ? AND n < ? AND (? IS NULL OR about = ?) "
                              "ORDER BY n DESC LIMIT ?", (kind, before, about, about, limit)).fetchall()
        runs = [self._told(row) for row in rows]
        for run in runs:
            if kind == "job":
                run["state"].pop("result", None)   # `records.run_get` answers it
        return protocol.answer(runs=runs)

    def get(self, request: Dict[str, Any]) -> Dict[str, Any]:
        kind, name = _named(request)
        run = _whole(request["run"], "run", 1) if request.get("run") is not None else None
        with closing(self._db()) as db:
            row = db.execute("SELECT * FROM runs WHERE kind = ? AND id = ? AND (? IS NULL OR run = ?) "
                             "ORDER BY run DESC LIMIT 1", (kind, name, run, run)).fetchone()
        return protocol.answer(found=self._told(row) if row is not None else None)

    def log_read(self, request: Dict[str, Any]) -> Dict[str, Any]:
        _kind, name = _named(dict(request, kind="build"))
        path = self._log_path(name, _whole(request.get("run"), "run", 1))
        offset = _whole(request.get("offset", 0), "offset")
        try:
            with open(path, "rb") as f:
                size = f.seek(0, 2)
                f.seek(min(offset, size))
                data = f.read(MAX_LOG_PART)
        except FileNotFoundError:
            return protocol.answer(text="", next=0, size=0)
        if offset + len(data) < size:   # a part ends with a whole character
            while data and data[-1] & 0xC0 == 0x80:
                data = data[:-1]
            if data and data[-1] >= 0xC0:
                data = data[:-1]
        return protocol.answer(text=data.decode("utf-8", "replace"), next=min(offset, size) + len(data), size=size)

    # --- deleting (the person's) ------------------------------------------------------------------------------------

    def delete(self, request: Dict[str, Any], audit: Any) -> Dict[str, Any]:
        """Removes the runs the person chose, with their logs (module text)."""
        actor, asked = request.get("actor"), request.get("runs")
        if not is_person(actor):
            raise _refuse("only the person deletes records, in the GUI or at a terminal")
        if not isinstance(asked, list) or not 0 < len(asked) <= MAX_DELETE or not all(
                isinstance(item, dict) for item in asked):
            raise _refuse(f"runs must name 1 to {MAX_DELETE} runs")
        wanted = [(*_named(item), _whole(item.get("run"), "run", 1)) for item in asked]
        with self._lock, closing(self._db()) as db:
            rows = [db.execute("SELECT * FROM runs WHERE kind = ? AND id = ? AND run = ?", one).fetchone()
                    for one in wanted]
            for (kind, name, run), row in zip(wanted, rows):
                if row is None:
                    raise _refuse(f"no run {run} of {kind} {name} is kept; nothing was deleted")
                if _runs(row):
                    raise _refuse(f"{kind} {name} still runs; nothing was deleted")
            audit.record(str(actor), "run_record", "framework", "person", "started", approved=True,
                         arguments={"runs": [f"{kind}:{name}:{run}" for kind, name, run in wanted]},
                         detail=f"{len(wanted)} records deleted for good")
            deleted, freed = 0, 0
            for (kind, name, run), row in zip(wanted, rows):
                if kind == "build":
                    path = self._log_path(name, run)
                    size = path.stat().st_size if path.is_file() else 0
                    path.unlink(missing_ok=True)
                    freed += size
                with db:
                    deleted += db.execute("DELETE FROM runs WHERE n = ?", (row["n"],)).rowcount
        return protocol.answer(deleted=deleted, freed=freed)

    # --- what an ended run proves -----------------------------------------------------------------------------------

    def ended(self, kind: str, name: Optional[str] = None) -> Iterator[Tuple[Dict[str, Any], Dict[str, Any]]]:
        """(facts, state) of the ended runs, newest first, without the ones from before the service."""
        with closing(self._db()) as db:
            for row in db.execute("SELECT facts, state FROM runs WHERE kind = ? AND (? IS NULL OR id = ?) AND ended "
                                  "IS NOT NULL AND moved = 0 ORDER BY n DESC", (kind, name, name)):
                yield json.loads(row["facts"]), json.loads(row["state"])


def _json(value: Dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _is_time(value: Any) -> bool:
    try:
        return isinstance(value, str) and len(value) <= 40 and datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _utc(value: Any) -> str:
    return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat(timespec="milliseconds")


def _reported(request: Dict[str, Any]) -> Optional[str]:
    """When its program says it happened, for what is handed in late."""
    value = request.get("reported_at")
    if value is not None and not _is_time(value):
        raise _refuse("reported_at must be an ISO time with its zone")
    return value


def _runs(row: sqlite3.Row) -> bool:
    return not row["ended"] and process_identity.is_running(row["pid"], row["process_started"])


def answer(store: RunStore, caller: Caller, op: str, request: Dict[str, Any], audit: Any) -> Dict[str, Any]:
    """The answer to one of OPS; `audit` is the person's audit log."""
    if op == "records.run_open":
        return store.open(caller, request, audit)
    if op == "records.run_add":
        return store.add(caller, request, audit)
    if op == "records.run_update":
        return store.update(request)
    if op == "records.run_log":
        return store.log(request)
    if op == "records.run_end":
        return store.end(caller, request, audit)
    if op == "records.run_list":
        return store.list(request)
    if op == "records.run_get":
        return store.get(request)
    if op == "records.run_log_read":
        return store.log_read(request)
    return store.delete(request, audit)


# --- the archive's question -----------------------------------------------------------------------------------------------

class _AnyTarget:
    """Declares exactly what the service's record says, so the extractors test the record and not a target's file (a
    target of the person's own is not known to the service)."""

    def __init__(self, facts: Dict[str, Any], quantization: Any):
        quant = str(quantization or "")
        self.formats = {str(facts.get("format") or ""): SimpleNamespace(default_quantization=quant,
                                                                        quantizations=[quant])}
        self.boards = {str(facts.get("board") or ""): True}


def _lessons_of_builds(store: RunStore, label: str) -> Iterator[Any]:
    """What each completed build of the records teaches; `label` is the offer's name of the built model (its place in
    the person's folders, which the service cannot know; what counts is the build)."""
    from orchestrator.Core.archive_extractors import ExtractContext, from_artifact
    for facts, state in store.ended("build"):
        result = state.get("result")
        if state["status"] != "completed" or not isinstance(result, dict):
            continue
        quant = result.get("quantization") or facts.get("quantization")
        manifest = {"target": facts.get("target"), "board": result.get("board") or facts.get("board"),
                    "format": facts.get("format"), "quantization": quant,
                    "conversion": {"functional_test": result.get("functional_test")}}
        context = ExtractContext({}, lambda _target, f=manifest, q=quant: _AnyTarget(f, q))
        yield from from_artifact(SimpleNamespace(artifact_id=label, manifest=manifest), context)


def _lessons_of_request(store: RunStore, name: str) -> Iterator[Any]:
    from orchestrator.Core.archive_extractors import ExtractContext, from_build_status
    context = ExtractContext({}, lambda _target: _AnyTarget({}, ""))
    for _facts, state in store.ended("request", name):
        yield from from_build_status(SimpleNamespace(
            request_id=name, end_reason=state.get("end_reason"), healed=state.get("healed"),
            failed_with=state.get("failed_with")), context)


def _unbuilt(folder: Path, offer: Any) -> str:
    """`unproved` for a fact about a variant: one that rests on a build needs that build's record, completed with this
    variant's changes in its board programs (archive_variants.built)."""
    from orchestrator.Core.archive_variants import built
    if not str(offer.address).startswith("build:") or not (Path(folder) / RECORDS_MARKER).is_file():
        return ""
    name = str(offer.address).partition(":")[2]
    for facts, state in RunStore(folder).ended("build", name) if _ID.fullmatch(name) else ():
        result = state.get("result")
        ports = result.get("ports") if state["status"] == "completed" and isinstance(result, dict) else None
        if any(isinstance(p, dict) and built(p, str(facts.get("target") or ""), name) == offer for p in ports or []):
            return ""
    return "the store service's own build records do not show this"


def unproved(folder: Path, offer: Any) -> str:
    """Why the archive does not take the offer (an archive Candidate), or "": an offer with the ground `tested` needs
    an ended run of the service's records that teaches exactly it, for each of its labels (module text)."""
    from orchestrator.Core.archive_variants import FactOffer
    if isinstance(offer, FactOffer):
        return _unbuilt(folder, offer)
    from orchestrator.Core.ditto_archive import normalized
    if offer.ground != "tested" or not (Path(folder) / RECORDS_MARKER).is_file():
        return ""
    store = RunStore(folder)
    if not offer.evidence:
        return "the ground 'tested' needs the label of the build"
    for label in offer.evidence:
        kind, _, name = str(label).partition(":")
        if kind != "build" or not _ID.fullmatch(name):
            return "the store service keeps no record of this test"
        lessons = _lessons_of_builds(store, name) if _ARTIFACT.fullmatch(name) else _lessons_of_request(store, name)
        if not any((lesson.key, normalized(lesson.text), lesson.value_type, lesson.value)
                   == (offer.key, normalized(offer.text), offer.value_type, offer.value) for lesson in lessons):
            return "the store service's own build records do not show this"
    return ""


__all__: List[str] = ["ENDS", "E_LIMIT", "KINDS", "LOGS_FOLDER", "MAX_FIELDS", "MAX_LOG_PART", "MAX_RUNS", "OPS",
                      "RECORDS_MARKER", "RUNS_FILE", "RunStore", "SOURCES", "UNKNOWN", "WHOLE", "answer", "max_state",
                      "moved_run", "unproved"]
