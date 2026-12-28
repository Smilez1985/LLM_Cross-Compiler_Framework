#!/usr/bin/env python3
"""
The person's side of the move of their earlier records into the store service `llmcf-store`, part (4e-1) of step 4 of
the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). The service's side, with what it
checks, is records_move.py.

`OwnRecords` reads the records in the person's own account: the build requests, the build records with their full logs
(also a log whose record is gone), the ended jobs, the fix proposals, the benchmark results of this computer, the audit
log and framework.log. ServiceRecordsMove hands them over in parts of about PART_BYTES and compares the running sha256
after each. Nothing of the person's own is changed or deleted.

- A build that still runs holds the move back (RecordsMoveFailed names it); a job without an end is no record yet and is
  left out.
- The audit log goes last and is held for the end of the move: its writers wait until the marker is there. A log whose
  chain is broken moves with that finding, one that cannot be read moves as that finding alone.
- What was written to the other records meanwhile is seen at the end, and the move is made again, at most TRIES times;
  from that look on their writers wait too (records_switch.own_change).
- Lines of framework.log written meanwhile are handed in after the marker.

The person begins it (records_move_flow.py); every reader and writer follows it (records_switch.py and its siblings).
"""

import json
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Generator, Iterator, List, Optional, Tuple

from orchestrator.store_service import client
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.store_service.records_move import entry_line, next_digest
from orchestrator.store_service.records_switch import WRITERS
from orchestrator.store_service.run_limits import MAX_FIELDS, MAX_LOG_PART, UNKNOWN, max_state
from orchestrator.store_service.runs_client import fitting

PART_BYTES = 512 * 1024   # the entries of one part, well under the protocol's frame (protocol.MAX_MESSAGE)
ROWS = 1000               # audit entries read at once
TRIES = 3
FINISH_SECONDS = 600.0    # the service takes everything over in this one request
LOCK = ".records_move.lock"   # in the person's state folder: one move at a time
_REQUEST_FACTS = ("owner", "label", "summary", "program")
_BUILD_FACTS = ("request_id", "model", "target", "format", "quantization", "board", "output_dir")
_PROCESS = ("pid", "process_started", "updated", "started", "ended")
Call = Callable[..., Dict[str, Any]]
Progress = Callable[[Dict[str, Any]], Any]
Entry = Dict[str, Any]


class RecordsMoveFailed(Exception):
    """The move did not happen (`code`: the service's error code, "" when it was not reached), with the reason."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


class _Changed(Exception):
    """A record was written while they were sent."""


def _time(*values: Any) -> str:
    """The first of `values` that is a time, with its zone (the framework's records are written in local time); the
    epoch when none is one."""
    for value in values:
        try:
            return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat(timespec="milliseconds")
        except (TypeError, ValueError, OverflowError, OSError):
            continue
    return datetime.fromtimestamp(0, timezone.utc).isoformat(timespec="milliseconds")


def _run(kind: str, name: str, facts: Entry, state: Entry, opened: str, ended: str) -> Entry:
    return {"kind": kind, "id": name, "facts": fitting(facts, MAX_FIELDS), "state": fitting(state, max_state(kind)),
            "opened": opened, "ended": ended}


@dataclass(frozen=True)
class OwnRecords:
    """The records in the person's own account (module text). `state_dir`: the person's state folder; `cache_dir`: the
    framework's cache folder (the build records); `log_folder`: framework.log's; `audit`: the AuditLog."""
    state_dir: Path
    cache_dir: Path
    log_folder: Path
    audit: Any

    def _requests(self) -> List[Entry]:
        from orchestrator.Core.request_store import read_requests, requests_dir
        return read_requests(requests_dir(self.state_dir))

    def _builds(self) -> List[Entry]:
        from orchestrator.Core.build_records import read_records, records_dir
        return read_records(records_dir(self.cache_dir))

    def running(self) -> List[str]:
        """The builds and build requests that still run, in whichever process; also a cancelled one whose program
        still stops it (it has no end reason yet)."""
        from orchestrator.Core import build_records, request_store

        def runs(record: Entry, finished: Tuple[str, ...]) -> bool:
            if record.get("status") in finished:
                return record.get("end_reason") is None and build_records.is_alive(record)
            return record.get("status") != "interrupted"
        return [str(r["request_id"]) for r in self._requests() if runs(r, request_store.FINISHED)] + [
                str(r["build_id"]) for r in self._builds() if runs(r, build_records.FINISHED)]

    def written(self) -> List[Tuple[str, int, int]]:
        """The files of the records but the logs' and the audit log's, with size and time: what changed meanwhile."""
        from orchestrator.Core.build_logs import LOGS_FOLDER
        from orchestrator.Core.build_records import records_dir
        from orchestrator.Core.client_proposals import FILE_NAME
        from orchestrator.Core.request_store import requests_dir
        jobs = self.state_dir / "jobs"
        found = [self.state_dir / FILE_NAME]
        for folder, pattern in ((requests_dir(self.state_dir), "*.json"), (records_dir(self.cache_dir), "*.json"),
                                (self.state_dir / LOGS_FOLDER, "*.log"), (jobs / "outcomes", "job_*.json"),
                                (self.state_dir / "benchmarks" / "runs", "*.json")):
            found.extend(folder.glob(pattern))
        facts = []
        for path in found:
            try:
                told = path.stat()
            except OSError:
                continue
            facts.append((str(path), told.st_size, told.st_mtime_ns))
        return sorted(facts)

    # --- what is handed over, the oldest first ----------------------------------------------------------------------

    def requests(self) -> Iterator[Entry]:
        for record in reversed(self._requests()):
            state = {k: v for k, v in record.items() if k not in (*_REQUEST_FACTS, *_PROCESS, "request_id")}
            yield _run("request", str(record["request_id"]), {k: record.get(k) for k in _REQUEST_FACTS}, state,
                       _time(record.get("started"), record.get("updated")),
                       _time(record.get("ended"), record.get("updated"), record.get("started")))

    def builds(self) -> Iterator[Entry]:
        """Each build, followed by its log; first the logs whose record is gone (only the newest records are kept)."""
        from orchestrator.Core.build_logs import LOGS_FOLDER, kept_logs
        logs = {log.build_id: log for log in kept_logs(self.state_dir / LOGS_FOLDER)}
        records = list(reversed(self._builds()))
        known = {str(record["build_id"]) for record in records}
        for log in sorted((log for name, log in logs.items() if name not in known), key=lambda log: log.changed):
            facts = {key: getattr(log, key, "") for key in _BUILD_FACTS}
            ended = log.changed.isoformat()
            yield {"kind": "build", "id": log.build_id, "facts": fitting(facts, MAX_FIELDS),
                   "state": {"status": UNKNOWN}, "opened": _time(log.started, ended), "ended": _time(ended)}
            yield from _log_parts(log.build_id, log.path)
        for record in records:
            name = str(record["build_id"])
            state = {k: v for k, v in record.items() if k not in (*_BUILD_FACTS, *_PROCESS, "build_id")}
            yield _run("build", name, {k: record.get(k) for k in _BUILD_FACTS}, state,
                       _time(record.get("started"), record.get("updated")),
                       _time(record.get("ended"), record.get("updated"), record.get("started")))
            if name in logs:
                yield from _log_parts(name, logs[name].path)

    def jobs(self) -> Iterator[Entry]:
        from orchestrator.Core.job_model import job_from_outcome
        from orchestrator.Core.job_store import OwnJobs
        from orchestrator.store_service.entries_client import job_record
        for record in reversed(OwnJobs(self.state_dir / "jobs").records()):
            job = job_from_outcome(_json(record.path), record.job_id)
            if job is not None:
                facts, state = job_record(job)
                yield _run("job", record.job_id, facts, state, _time(job.created), _time(job.updated, job.created))

    def proposals(self) -> Iterator[Entry]:
        from orchestrator.Core.client_proposals import ClientProposalStore
        for proposal in ClientProposalStore(self.state_dir).list():
            yield {"kind": "proposal", "id": proposal.proposal_id, "facts": asdict(proposal),
                   "opened": _time(proposal.created)}

    def benchmarks(self) -> Iterator[Entry]:
        found = [_json(path) for path in (self.state_dir / "benchmarks" / "runs").glob("*.json")]
        runs = [run for run in found if isinstance(run, dict) and run.get("run_id")]
        for run in sorted(runs, key=lambda run: _time(run.get("at"))):
            yield {"kind": "benchmark", "id": str(run["run_id"]), "opened": _time(run.get("at")),
                   "facts": fitting({**run, "source": "computer"}, MAX_FIELDS)}

    def framework_log(self) -> Iterator[Entry]:
        from orchestrator.utils.framework_log import log_files
        for path in log_files(self.log_folder):
            for text in _texts(path):
                yield {"kind": "framework", "text": text}

    def audit_rows(self, after: int) -> Iterator[Entry]:
        while rows := self.audit.rows_after(after, ROWS):
            for row in rows:   # an edited log may hold anything: it is handed over as text, and the check says so
                yield {"kind": "audit", "row": {k: v if v is None or isinstance(v, (int, str)) else str(v)
                                                for k, v in row.items()}}
            after = int(rows[-1]["id"])


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _texts(path: Path) -> Iterator[str]:
    """The whole lines of a file in texts of at most MAX_LOG_PART bytes (a longer line alone)."""
    lines: List[bytes] = []
    size = 0
    with open(path, "rb") as f:
        for line in f:
            if lines and size + len(line) > MAX_LOG_PART:
                yield b"".join(lines).decode("utf-8", "replace")
                lines, size = [], 0
            lines.append(line if line.endswith(b"\n") else line + b"\n")
            size += len(line)
    if lines:
        yield b"".join(lines).decode("utf-8", "replace")


def _log_parts(name: str, path: Path) -> Iterator[Entry]:
    for text in _texts(path):
        yield {"kind": "log", "id": name, "text": text}


class ServiceRecordsMove:
    """The move of the person's records (module text). `call` is client.call (the tests give their own)."""

    def __init__(self, own: OwnRecords, *, call: Optional[Call] = None):
        self.own = own
        self._call: Call = call or client.call

    def _ask(self, op: str, **fields: Any) -> Dict[str, Any]:
        try:
            return self._call(op, **fields)
        except client.StoreRefused as e:
            raise RecordsMoveFailed(str(e), e.code) from None
        except (StoreUnavailable, ChannelError) as e:
            raise RecordsMoveFailed(str(e)) from None

    def state(self) -> Dict[str, Any]:
        """{moved, staged} as the service tells it."""
        reply = self._ask("records.move_state")
        return {"moved": reply.get("moved"), "staged": reply.get("staged")}

    def run(self, on_progress: Optional[Progress] = None) -> Dict[str, Any]:
        """The move: {marker, refused: [{kind, id, reason}]}. RecordsMoveFailed when it did not happen."""
        from orchestrator.utils.file_lock import LockTimeout, file_lock
        try:
            with file_lock(self.own.state_dir / LOCK, timeout=5):
                for _try in range(TRIES):
                    try:
                        return self._once(on_progress)
                    except _Changed:
                        continue
        except LockTimeout:
            raise RecordsMoveFailed("Your records are being moved by another window or command already.") from None
        except (OSError, sqlite3.Error) as e:
            raise RecordsMoveFailed(f"Your records cannot be read ({type(e).__name__}); nothing counts as moved.") \
                from None
        raise RecordsMoveFailed("Your records were written to again and again while they moved; nothing counts as "
                                "moved. Try again when nothing works in the framework.")

    def _once(self, on_progress: Optional[Progress]) -> Dict[str, Any]:
        from orchestrator.utils.file_lock import file_lock
        running = self.own.running()
        if running:
            raise RecordsMoveFailed(f"A build still runs ({', '.join(running[:3])}); your records move after its end.")
        before, lines = self.own.written(), _Tail(self.own.log_folder)
        sending = _Sending(self, on_progress)
        for kind, entries in (("request", self.own.requests()), ("build", self.own.builds()), ("job", self.own.jobs()),
                              ("proposal", self.own.proposals()), ("benchmark", self.own.benchmarks()),
                              ("framework", self.own.framework_log())):
            sending.send(kind, entries)
        with file_lock(self.own.state_dir / WRITERS), self._audit(sending) as finding:
            if self.own.running() or self.own.written() != before:
                raise _Changed()
            reply = self._ask("records.move_finish", move=sending.move, count=sending.count, sha256=sending.digest,
                              audit=finding, timeout=FINISH_SECONDS)
        self._hand_in(lines)
        return {"marker": reply.get("marker"), "refused": reply.get("refused") or []}

    @contextmanager
    def _audit(self, sending: "_Sending") -> Generator[Optional[Dict[str, Any]], None, None]:
        """Sends the audit log and holds its writers back for the block; what its check found (None without a log)."""
        audit = self.own.audit
        if audit is None or not audit.path.is_file():
            yield None
            return
        try:
            sending.send("audit", self.own.audit_rows(sending.last_audit))
            held = audit.held()
            found = held.__enter__()
        except sqlite3.DatabaseError as e:
            if isinstance(e, sqlite3.OperationalError):
                raise   # busy or a disk that refuses: not the log's state
            yield {"problem": "unreadable", "entry": None, "keyed": False}
            return
        try:
            sending.send("audit", self.own.audit_rows(sending.last_audit))   # what was written meanwhile
            yield {"problem": found.problem, "entry": found.entry, "keyed": found.keyed}
        finally:
            held.__exit__(None, None, None)

    def _hand_in(self, lines: "_Tail") -> None:
        """Lines of framework.log written during the move; they are in the old copy too, so a failure loses nothing."""
        source, offset = f"log-{secrets.token_hex(8)}", 0
        try:
            for text in lines.texts():
                offset = int(self._ask("records.log_append", source=source, offset=offset, text=text,
                                       late=True)["received"])
        except (RecordsMoveFailed, OSError):
            return


class _Sending:
    """The parts of one move on their way: what was sent, compared with what the service has."""

    def __init__(self, move: ServiceRecordsMove, on_progress: Optional[Progress]):
        self._ask, self._report = move._ask, on_progress
        self.move = self._ask("records.move_begin")["move"]
        self.count, self.digest, self.last_audit = 0, "", 0

    def send(self, kind: str, entries: Iterator[Entry]) -> None:
        part: List[Entry] = []
        size = done = 0
        for entry in entries:
            length = len(entry_line(entry))
            if part and size + length > PART_BYTES:
                done = self._part(kind, part, done)
                part, size = [], 0
            part.append(entry)
            size += length
            if kind == "audit":
                self.last_audit = int(entry["row"]["id"])
        if part:
            self._part(kind, part, done)

    def _part(self, kind: str, part: List[Entry], done: int) -> int:
        self.count += len(part)
        self.digest = next_digest(self.digest, part)
        reply = self._ask("records.move_part", move=self.move, entries=part)
        if (reply.get("received"), reply.get("sha256")) != (self.count, self.digest):
            raise RecordsMoveFailed("The service received something else than was sent; nothing counts as moved.")
        if self._report is not None:
            self._report({"phase": kind, "done": done + len(part), "total": 0})
        return done + len(part)


class _Tail:
    """Where framework.log ended when the move began; `texts` gives what was written after it."""

    def __init__(self, folder: Path):
        from orchestrator.utils.framework_log import FRAMEWORK_LOG
        self.path = Path(folder) / FRAMEWORK_LOG
        self.size = self._size(self.path)

    @staticmethod
    def _size(path: Path) -> int:
        try:
            return path.stat().st_size
        except OSError:
            return 0

    def texts(self) -> Iterator[str]:
        older = self.path.with_name(f"{self.path.name}.1")
        rotated = self._size(self.path) < self.size   # a program that started meanwhile put the file aside
        for path, start in ([(older, self.size), (self.path, 0)] if rotated else [(self.path, self.size)]):
            if self._size(path) <= start:
                continue
            with open(path, "rb") as f:
                f.seek(start)
                while lines := f.readlines(MAX_LOG_PART // 2):
                    whole = b"".join(line for line in lines if line.endswith(b"\n"))
                    if whole:
                        yield whole.decode("utf-8", "replace")


__all__ = ["OwnRecords", "RecordsMoveFailed", "ServiceRecordsMove"]
