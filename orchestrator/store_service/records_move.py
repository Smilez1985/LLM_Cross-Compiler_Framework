#!/usr/bin/env python3
"""
The move of a person's earlier records into the store service `llmcf-store`, part (4e-1) of step 4 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). The service's side; the person's side is
records_move_client.py.

The person's process reads its own records and hands them over in parts. The service checks each entry as it would a new
one, redacts it again and keeps the parts apart on its disk (STAGED in the person's folder). Only when their number and
their sha256 are what the person's process says it sent, it takes them over, each marked as moved, and writes the marker
that the records moved (run_store.RECORDS_MARKER). Until the marker is there nothing counts: a move that broke off is
begun again, and what it had taken over is replaced. An entry the service does not take holds nothing up: it stays in
the person's own copy, is counted in the marker and named in the answer.

Requests (each for the caller only; RecordHost routes them):

- `records.move_state`: {moved: the marker or None, staged: {move, received} of the move under way or None}.
- `records.move_begin`: a move starts (one staged before is let go of); `already_moved` when the marker is there.
  {move}: its token.
- `records.move_part` {move, entries}: entries in the order they are taken over; {received, sha256}: how many the
  service has and their running sha256 (next_digest). An entry has a `kind`:
  - `request`, `build`, `job` {id, facts, state, opened, ended}: an ended run; a build whose record is gone has the
    status UNKNOWN. `log` {id, text}: the next part of the log file of a build of this move.
  - `proposal`, `benchmark` {id, facts, opened}.
  - `framework` {text}: lines of framework.log, the oldest first.
  - `audit` {row}: an entry of the audit log with all its columns, the oldest first.
- `records.move_finish` {move, count, sha256, audit}: the comparison, the taking over and the marker; `audit` is what
  the check of the earlier audit log found in the person's account (None without one). {marker, refused};
  `move_failed` with what did not match.

The earlier audit log is no part of the service's chain: it is a file of its own (EARLIER_AUDIT), only read, and an
entry of the chain names its number of entries, the move's sha256 and the finding. Its entries are numbered below 0, in
their order, so no number means two entries (record_store.py reads both).
"""

import contextlib
import json
import os
import secrets as random
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

from orchestrator.store_service import log_store, protocol, run_store
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.vault_move import E_MOVE, E_MOVED, MoveFailed
from orchestrator.utils.atomic import remove_tree
from orchestrator.utils.helpers import digest_matches, hash_stream, redact_secrets

OPS = ("records.move_state", "records.move_begin", "records.move_part", "records.move_finish")
STAGED = "records_staged"
EARLIER_AUDIT = "tool-audit-earlier.sqlite"
MAX_NAMED = 50           # refused entries the answer names
_RUNS = "runs.jsonl"     # the staged runs
_LOGS = "logs"           # the staged build logs
_WITH_RUNS = (*run_store.KINDS, *run_store.WHOLE)
_FINDINGS = ("", "modified", "removed", "key_mismatch", "anchor_missing", "unreadable")   # AuditCheck.problem


def entry_line(entry: Dict[str, Any]) -> str:
    """The canonical line of one entry: what the person's process and the service both hash."""
    return json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n"


def next_digest(digest: str, entries: Iterable[Dict[str, Any]]) -> str:
    """The running sha256 of a move after one more part ("" before the first)."""
    return hash_stream([digest.encode("ascii"), *(entry_line(entry).encode("ascii") for entry in entries)])


def read_marker(folder: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads((Path(folder) / run_store.RECORDS_MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _finding(value: Any) -> Optional[Dict[str, Any]]:
    """What the check of the earlier audit log found, as the person's process tells it."""
    if value is None:
        return None
    entry = value.get("entry") if isinstance(value, dict) else None
    if not isinstance(value, dict) or value.get("problem") not in _FINDINGS or not (
            entry is None or (isinstance(entry, int) and not isinstance(entry, bool))):
        raise MoveFailed(E_MOVE, "audit must say what the check of the earlier audit log found")
    return {"problem": value["problem"], "entry": entry, "keyed": value.get("keyed") is True}


class _Staged:
    """One move under way: its token, what it has received and its files."""

    def __init__(self, folder: Path):
        from orchestrator.tools.audit import EarlierRows
        self.token = random.token_hex(16)
        self.folder = Path(folder) / STAGED
        if remove_tree(self.folder, label="the staging of an earlier move"):   # what it left would count twice
            raise MoveFailed(E_MOVE, "what an earlier move staged could not be cleared away; nothing was moved. The "
                                     "service's log names what stays")
        (self.folder / _LOGS).mkdir(mode=0o700, parents=True)
        self.received = 0
        self.digest = ""
        self.counts: Dict[str, int] = {}
        self.refused: Dict[str, int] = {}
        self.named: List[Dict[str, str]] = []
        self.builds: Set[str] = set()
        self.framework_log = log_store.FrameworkLogStore(self.folder)
        self.audit = EarlierRows(self.folder / EARLIER_AUDIT)
        self.lock = threading.Lock()

    def _refuse(self, kind: str, name: str, reason: str, count: int = 1) -> None:
        self.refused[kind] = self.refused.get(kind, 0) + count
        if len(self.named) < MAX_NAMED:
            self.named.append({"kind": kind, "id": name[:128], "reason": reason[:300]})

    def take(self, entries: List[Dict[str, Any]]) -> None:
        from orchestrator.store_service.record_store import BadRequest
        runs: List[str] = []
        rows: List[Dict[str, Any]] = []
        for entry in entries:
            kind, name = str(entry.get("kind"))[:40], str(entry.get("id") or "")
            try:
                if kind in _WITH_RUNS:
                    runs.append(entry_line(run_store.moved_run(entry)))
                    if kind == "build":
                        self.builds.add(name)
                elif kind == "log":
                    self._log(name, entry.get("text"))
                    continue
                elif kind == "framework":
                    lines, dropped = self.framework_log.take_moved(entry.get("text"))
                    self.counts[kind] = self.counts.get(kind, 0) + lines - dropped
                    if dropped:
                        self._refuse(kind, "", "a line that is no entry", dropped)
                    continue
                elif kind == "audit":
                    rows.append(_audit_row(entry.get("row")))
                else:
                    raise BadRequest("no such kind of record")
            except BadRequest as e:
                self._refuse(kind, name, str(e))
                continue
            self.counts[kind] = self.counts.get(kind, 0) + 1
        if runs:
            with open(self.folder / _RUNS, "a", encoding="ascii", newline="") as f:
                f.writelines(runs)
        for number in self.audit.add(rows):
            self.counts["audit"] -= 1
            self._refuse("audit", str(number), "its number is taken")
        self.received += len(entries)
        self.digest = next_digest(self.digest, entries)

    def _log(self, name: str, text: Any) -> None:
        from orchestrator.Core.build_logs import MAX_FILE
        from orchestrator.store_service.record_store import BadRequest
        if name not in self.builds:
            raise BadRequest("a log belongs to a build of this move")
        if not isinstance(text, str):
            raise BadRequest("text must be a text")
        data = redact_secrets(text).encode("utf-8", "replace")
        with open(self.folder / _LOGS / f"{name}.log", "ab") as f:
            if f.tell() + len(data) > MAX_FILE:
                raise BadRequest("the log is larger than a build log may be; the rest stays in the old copy")
            f.write(data)

    def runs(self) -> Iterable[Dict[str, Any]]:
        try:
            with open(self.folder / _RUNS, encoding="ascii") as f:
                for line in f:
                    yield json.loads(line)
        except FileNotFoundError:
            return

    def drop(self) -> None:
        remove_tree(self.folder, label="the staging of the records move")   # it warns of what stays


_AUDIT_TEXTS = {"ts": 64, "actor": 256, "tool": 256, "tier": 64, "decision": 64, "args_sha256": 64,
                "args_preview": 1000, "outcome": 64, "detail": 2000, "prev_hash": 64, "hash": 64, "key_id": 64, "extra": 4000}


def _audit_row(row: Any) -> Dict[str, Any]:
    """An earlier audit entry, checked and redacted again."""
    from orchestrator.store_service.record_store import BadRequest
    if not isinstance(row, dict) or set(row) != {*_AUDIT_TEXTS, "id", "approved"}:
        raise BadRequest("row must be an audit entry with exactly its columns")
    number = row["id"]
    if isinstance(number, bool) or not isinstance(number, int) or not 0 < number < 2 ** 62:
        raise BadRequest("row.id must be the entry's number")
    if row["approved"] is not None and row["approved"] not in (0, 1):
        raise BadRequest("row.approved must be 0, 1 or null")
    checked: Dict[str, Any] = {"id": number, "approved": row["approved"]}
    for key, limit in _AUDIT_TEXTS.items():
        value = row[key]
        if value is None and key in ("key_id", "extra"):
            checked[key] = None
        elif not isinstance(value, str) or len(value) > limit:
            raise BadRequest(f"row.{key} must be a text of at most {limit} characters")
        else:
            checked[key] = redact_secrets(value)
    return checked


class RecordMoves:
    """The moves under way, one per person (module text)."""

    def __init__(self) -> None:
        self._staged: Dict[str, _Staged] = {}
        self._lock = threading.Lock()
        self._beginning = threading.Lock()

    def _begin(self, folder: Path) -> _Staged:
        """A new move in place of one under way, whose part or finish that runs is waited for: both use one folder."""
        person = str(folder)
        with self._beginning:
            with self._lock:
                earlier = self._staged.pop(person, None)
            with earlier.lock if earlier is not None else contextlib.nullcontext():
                if read_marker(folder) is not None:
                    raise MoveFailed(E_MOVED, "your records moved into the store service already")
                staged = _Staged(folder)
            with self._lock:
                self._staged[person] = staged
        return staged

    def _known(self, person: str, token: Any) -> _Staged:
        with self._lock:
            known = self._staged.get(person)
        if known is None or token != known.token:
            raise MoveFailed(E_MOVE, "no such move is under way; begin it again")
        return known

    def handle(self, caller: Caller, folder: Path, request: Dict[str, Any], host: Any) -> Dict[str, Any]:
        """The answer to one of OPS; `host` is the RecordHost."""
        op, person = str(request.get("op")), str(folder)
        if op == "records.move_state":
            with self._lock:
                staged = self._staged.get(person)
            return protocol.answer(moved=read_marker(folder),
                                   staged={"move": staged.token, "received": staged.received} if staged else None)
        if op == "records.move_begin":
            return protocol.answer(move=self._begin(folder).token)
        known = self._known(person, request.get("move"))
        with known.lock:
            self._known(person, known.token)   # a new move may have begun while this waited
            try:
                return self._part(known, request) if op == "records.move_part" else self._finish(
                    caller, folder, known, request, host)
            except (OSError, sqlite3.Error):
                self._forget(person, known)   # what is staged may be half written: only a new move goes on
                raise

    def _forget(self, person: str, staged: _Staged) -> None:
        with self._lock:
            if self._staged.get(person) is staged:
                del self._staged[person]
                staged.drop()

    @staticmethod
    def _part(staged: _Staged, request: Dict[str, Any]) -> Dict[str, Any]:
        entries = request.get("entries")
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise MoveFailed(E_MOVE, "entries must be a list of objects")
        staged.take(entries)
        return protocol.answer(received=staged.received, sha256=staged.digest)

    def _finish(self, caller: Caller, folder: Path, staged: _Staged, request: Dict[str, Any],
                host: Any) -> Dict[str, Any]:
        from orchestrator.utils.atomic import write_file
        if request.get("count") != staged.received:
            raise MoveFailed(E_MOVE, f"the service received {staged.received} entries, not {request.get('count')}")
        if staged.digest and not digest_matches(staged.digest, request.get("sha256")):
            raise MoveFailed(E_MOVE, "the entries the service received do not match their sha256")
        finding = _finding(request.get("audit"))
        chain = host.audit(caller, folder)   # before anything is taken over: the move is an entry of the chain
        host.runs(folder).take_moved(staged.runs(), staged.folder / _LOGS)
        host.framework_log(folder).take_folder(staged.framework_log)
        kept = staged.audit.close()
        if kept:
            os.replace(staged.audit.path, Path(folder) / EARLIER_AUDIT)
        marker = {"moved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sha256": staged.digest,
                  "counts": dict(sorted(staged.counts.items())), "refused": dict(sorted(staged.refused.items())),
                  "audit": finding}
        chain.record(caller.name, "records_move", "framework", "person", "ok",
                     arguments={"counts": marker["counts"], "sha256": staged.digest, "audit": finding},
                     detail=f"{caller.name}'s earlier records moved into the service; the earlier audit log has {kept} "
                            f"entries, its check found: {(finding or {}).get('problem') or 'nothing wrong'}")
        write_file(Path(folder) / run_store.RECORDS_MARKER, json.dumps(marker, indent=1, sort_keys=True))
        self._forget(str(folder), staged)
        return protocol.answer(marker=marker, refused=staged.named)


__all__ = ["EARLIER_AUDIT", "OPS", "RecordMoves", "STAGED", "entry_line", "next_digest", "read_marker"]
