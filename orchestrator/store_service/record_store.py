#!/usr/bin/env python3
"""
The records an AI reads and learns from, in the store service `llmcf-store` (step (4) of the account llmcf,
docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). Part (4a): the audit log of the tool calls. Part
(4b-2), the records of builds, and part (4c), the jobs, fix proposals and benchmarks, are run_store.py; part (4d), the
framework's log, is log_store.py; part (4e-1), the move of the earlier records, is
records_move.py. Their requests come through RecordHost too.

The log is the framework's one audit log (tools/audit.AuditLog, a hash chain with an anchor), in the person's folder
in the service's data (AUDIT_FILE), so no program of the person's account can write it. Its chain is an HMAC chain
whose key only the service has (service_key.ServiceKeyHolder.for_records, outside every person's folder). An entry is
only added; no request changes or deletes one. Requests:

- `records.audit_append` {entry, reported_at?}: {id}. `entry` is one entry as AuditLog.prepared makes it in the
  person's program: checked, redacted and cut there, so the full arguments never leave that program. The service
  checks and redacts it again and gives it its own time. `reported_at` marks an entry handed in late (its program
  kept it while the service did not answer): the time that program says it happened, beside the service's time. An
  entry carries a `uid` its program drew; one handed in late whose uid the log holds already is not written twice.
- `records.audit_entries` {limit, offset, before?}: {entries}, newest first, at most MAX_PAGE.
- `records.audit_after` {last_id, limit}: {entries}, oldest first, at most MAX_PAGE.
- `records.audit_count`: {count}. `records.audit_check`: {check}, AuditCheck's fields.
- `records.audit_uses` {of, id}: {count, last}: how often a standing approval (`grant`) or a delegation
  (`delegation`) was used.
- `records.audit_archive` {actor}: {archived}: only the person (utils/actors.py) puts the log aside, e.g. a damaged
  one. The old log stays in the folder, and the new one begins with an entry that names it.

What this cannot do: the entries come from programs of the person's account, so such a program can add an entry of a
call that never ran. It cannot change or remove what is there.

A key that is gone while a log kept with it is there is never replaced: the service answers that the log cannot be
continued. The framework uses this log once the person's records moved (records_switch.py); until then it keeps its own.
"""

import json
import logging
import re
import secrets
import sqlite3
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.store_service import log_store, protocol, records_move, run_store
from orchestrator.store_service.channel import Caller
from orchestrator.store_service.marker import AUDIT_FILE
from orchestrator.store_service.folders import folder_name
from orchestrator.store_service.vault_move import MoveFailed
from orchestrator.utils.actors import is_person
from orchestrator.utils.helpers import redact_secrets

logger = logging.getLogger("llmcf-store")

OPS = ("records.audit_append", "records.audit_entries", "records.audit_after", "records.audit_count",
       "records.audit_check", "records.audit_uses", "records.audit_archive") + run_store.OPS + log_store.OPS \
    + records_move.OPS
MAX_PAGE = 2000
E_RECORDS = "records"     # the log cannot be used (its reason)
_ENTRY_TEXTS = {"actor": 256, "tool": 256, "tier": 64, "decision": 64, "outcome": 64, "args_preview": 500,
                "detail": 1000}
_ENTRY_KEYS = frozenset(_ENTRY_TEXTS) | {"approved", "args_sha256", "extra"}
_MAX_EXTRA = 2000
_SHA256 = re.compile(r"[0-9a-f]{64}")


class BadRequest(Exception):
    """A request whose fields the service does not take (answered as refused, with the reason)."""


class LimitReached(Exception):
    """There are as many records of this kind as there may be (answered as run_limits.E_LIMIT, with the reason)."""


class RecordsFailed(Exception):
    """The log cannot be read or written (its reason)."""


def _number(request: Dict[str, Any], key: str, default: Optional[int] = None) -> int:
    value = request.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 2 ** 63:
        raise BadRequest(f"{key} must be a whole number from 0")
    return value


def checked_entry(entry: Any, reported_at: Any = None) -> Dict[str, Any]:
    """An entry a program handed in, checked and redacted again (BadRequest names what is wrong), with `reported_at`
    among its extra fields when it is handed in late."""
    from orchestrator.tools.audit import AuditLog
    if not isinstance(entry, dict) or set(entry) != _ENTRY_KEYS:
        raise BadRequest("entry must be an audit entry with exactly its fields")
    row: Dict[str, Any] = {}
    for key, limit in _ENTRY_TEXTS.items():
        value = entry[key]
        if not isinstance(value, str) or len(value) > limit:
            raise BadRequest(f"entry.{key} must be a text of at most {limit} characters")
        row[key] = redact_secrets(value)[:limit]
    if entry["approved"] is not None and entry["approved"] not in (0, 1):
        raise BadRequest("entry.approved must be 0, 1 or null")
    row["approved"] = None if entry["approved"] is None else int(entry["approved"])
    if not isinstance(entry["args_sha256"], str) or not _SHA256.fullmatch(entry["args_sha256"]):
        raise BadRequest("entry.args_sha256 must be a sha256 in hex")
    row["args_sha256"] = entry["args_sha256"]
    extra: Dict[str, Any] = {}
    if entry["extra"] is not None:
        if not isinstance(entry["extra"], str) or len(entry["extra"]) > _MAX_EXTRA:
            raise BadRequest(f"entry.extra must be a text of at most {_MAX_EXTRA} characters")
        try:
            extra = json.loads(entry["extra"])
        except (ValueError, RecursionError):
            raise BadRequest("entry.extra must be JSON") from None
        if not isinstance(extra, dict):
            raise BadRequest("entry.extra must be an object")
    if "reported_at" in extra:
        raise BadRequest("only the service marks an entry as handed in late")
    if reported_at is not None:
        extra["reported_at"] = reported_at
        if not extra.get("uid"):
            raise BadRequest("an entry handed in late needs its uid")
    cut = extra.pop("truncated", None)   # AuditLog._extra's own note of the fields it left out
    if cut is not None and not (isinstance(cut, list) and all(isinstance(k, str) for k in cut)):
        raise BadRequest("entry.extra.truncated must be a list of names")
    try:
        # prepared() checks the outcome and the extra fields, redacts and cuts them as every entry's
        checked = AuditLog.prepared(row["actor"], row["tool"], row["tier"], row["decision"], row["outcome"],
                                    detail=row["detail"], extra=extra)
    except ValueError as e:
        raise BadRequest(str(e)) from None
    row["detail"], row["extra"] = checked["detail"], checked["extra"]
    if cut is not None and row["extra"] is not None:
        kept = json.loads(row["extra"])
        kept.setdefault("truncated", cut)
        row["extra"] = json.dumps(kept, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return row


def _earlier(folder: Path) -> Any:
    """The audit log from before the service (records_move.py), None without one or before its move is done."""
    from orchestrator.tools.audit import AuditLog
    path = Path(folder) / records_move.EARLIER_AUDIT
    return AuditLog(path) if path.is_file() and records_move.read_marker(folder) is not None else None


def _entries(log: Any, earlier: Any, request: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The entries newest first: the chain's, then the earlier log's (numbers below 0, marked `earlier`)."""
    limit, offset, before = min(_number(request, "limit", 100), MAX_PAGE), _number(request, "offset", 0), \
        request.get("before")
    if before is not None and (isinstance(before, bool) or not isinstance(before, int) or abs(before) >= 2 ** 63):
        raise BadRequest("before must be a whole number, the number of an entry")
    if before is not None and offset:
        raise BadRequest("before and offset do not go together")
    found = log.entries(limit, offset, before) if before is None or before > 0 else []
    if earlier is not None and len(found) < limit:
        skip = max(0, offset - log.count()) if offset else 0
        found += [{**row, "earlier": True} for row in earlier.entries(limit - len(found), skip, before)]
    return found


class RecordHost:
    """The records of the persons the service serves (module text). `key_wrap` (protect, unprotect) is for the
    tests; the service uses its own (service_key.ServiceKeyHolder)."""

    def __init__(self, data_root: Path, *, key_wrap: Optional[Dict[str, Any]] = None):
        self.data_root = Path(data_root)
        self._key_wrap = dict(key_wrap or {})
        self._logs: Dict[str, Any] = {}
        self._runs: Dict[str, run_store.RunStore] = {}
        self._framework_logs: Dict[str, log_store.FrameworkLogStore] = {}
        self._moves = records_move.RecordMoves()
        self._lock = threading.Lock()
        self._late = threading.Lock()   # the look for a late entry's uid and its writing are one step

    def audit(self, caller: Caller, folder: Path) -> Any:
        """The person's audit log, opened with the service's key (RecordsFailed when the key cannot be used)."""
        from orchestrator.Core.vault_key import StorageError
        from orchestrator.store_service.service_key import ServiceKeyHolder
        from orchestrator.tools.audit import AuditLog
        path = Path(folder) / AUDIT_FILE
        with self._lock:
            known = self._logs.get(str(path))
            if known is None:
                holder = ServiceKeyHolder.for_records(self.data_root, folder_name(caller), **self._key_wrap)
                try:
                    key = holder.get()
                    if key is None:
                        if AuditLog(path).kept_with_key():
                            raise RecordsFailed("the service's key of this audit log is gone, so the log cannot be "
                                                "continued; it was not changed")
                        holder.set(secrets.token_hex(32))
                        key = holder.get()
                except StorageError as e:
                    raise RecordsFailed(e.message) from None
                if not key:
                    raise RecordsFailed("the service cannot keep a key for this audit log")
                known = self._logs[str(path)] = AuditLog(path, key=key.encode("ascii"))
            return known

    def runs(self, folder: Path) -> run_store.RunStore:
        """The person's records of builds, jobs, fix proposals and benchmarks."""
        with self._lock:
            return self._runs.setdefault(str(folder), run_store.RunStore(folder))

    def framework_log(self, folder: Path) -> log_store.FrameworkLogStore:
        """The framework's log of the person's programs."""
        with self._lock:
            return self._framework_logs.setdefault(str(folder), log_store.FrameworkLogStore(folder))

    def handle(self, caller: Caller, folder: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        op = str(request.get("op"))
        try:
            if op in log_store.OPS:   # it stays usable while the audit log is not
                return log_store.answer(self.framework_log(folder), op, request)
            if op in records_move.OPS:
                return self._moves.handle(caller, folder, request, self)
            log = self.audit(caller, folder)
            if op in run_store.OPS:
                return run_store.answer(self.runs(folder), caller, op, request, log)
            return self._answer(caller, log, op, request, _earlier(folder))
        except BadRequest as e:
            return protocol.failure(protocol.E_REFUSED, str(e))
        except MoveFailed as e:
            return protocol.failure(e.code, str(e))
        except LimitReached as e:
            return protocol.failure(run_store.E_LIMIT, str(e))
        except RecordsFailed as e:
            return protocol.failure(E_RECORDS, str(e))
        except (sqlite3.Error, OSError, RuntimeError) as e:   # RuntimeError: AuditKeyMismatch
            logger.warning(f"{op} for {caller.name} failed ({type(e).__name__}).")
            return protocol.failure(E_RECORDS, f"the records cannot be used ({type(e).__name__})")

    def _answer(self, caller: Caller, log: Any, op: str, request: Dict[str, Any], earlier: Any) -> Dict[str, Any]:
        if op == "records.audit_append":
            return protocol.answer(id=self._append(log, request))
        if op == "records.audit_entries":
            return protocol.answer(entries=_entries(log, earlier, request))
        if op == "records.audit_after":
            return protocol.answer(entries=log.entries_after(_number(request, "last_id"),
                                                             min(_number(request, "limit", 100), MAX_PAGE)))
        if op == "records.audit_count":
            return protocol.answer(count=log.count() + (earlier.count() if earlier else 0))
        if op == "records.audit_check":
            return protocol.answer(check=asdict(log.check()))
        if op == "records.audit_uses":
            of, used = request.get("of"), str(request.get("id") or "")
            if of not in ("grant", "delegation"):
                raise BadRequest("of must be grant or delegation")
            uses = [one.grant_uses(used) if of == "grant" else one.delegation_uses(used)
                    for one in (log, earlier) if one is not None]
            return protocol.answer(count=sum(count for count, _last in uses),
                                   last=max((last for _count, last in uses if last), default=None))
        if op == "records.audit_archive":
            return self._archive(caller, log, request)
        return protocol.failure(protocol.E_UNKNOWN_OP, f"{protocol.SERVICE_NAME} knows no request {op[:40]!r}")

    def _append(self, log: Any, request: Dict[str, Any]) -> int:
        reported_at = request.get("reported_at")
        entry = checked_entry(request.get("entry"), reported_at)
        if reported_at is None:
            return log.append(entry)
        with self._late:
            known = log.id_of(json.loads(entry["extra"])["uid"])
            return known if known is not None else log.append(entry)

    @staticmethod
    def _archive(caller: Caller, log: Any, request: Dict[str, Any]) -> Dict[str, Any]:
        actor = request.get("actor")
        if not is_person(actor):
            raise BadRequest("only the person puts the audit log aside, in the GUI or at a terminal")
        target = log.archive()
        if target is None:
            return protocol.answer(archived=None)
        log.record(str(actor), "audit_log", "framework", "person", "ok", arguments={"archived": target.name},
                   approved=True, detail=f"{caller.name} put the earlier log aside; it stays as {target.name}.")
        return protocol.answer(archived=str(target))


__all__ = ["AUDIT_FILE", "E_RECORDS", "MAX_PAGE", "OPS", "RecordHost", "checked_entry"]
