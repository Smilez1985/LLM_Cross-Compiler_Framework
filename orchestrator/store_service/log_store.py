#!/usr/bin/env python3
"""
The framework's log in the store service `llmcf-store` (step (4) of the account llmcf, docs/DESIGN.md, Secrets, sign-in
and accounts; decision round 162, part (4d)). Mojo Oracle and Ditto read it and act on what stands in it, so no program
of the person's account can change a line that is there.

The log is framework.log with its old files in LOG_FOLDER of the person's folder, in the form, the size and with the
reader of the framework's own (utils/framework_log.py); only the service writes it. Requests:

- `records.log_append` {source, offset, text, late?}: {received, dropped}. `text` is whole lines, each one entry as
  utils/logging's JSON formatter makes it. `source` names the program's waiting file and `offset` counts the bytes it
  sent before, so a part sent again after a lost answer is not written twice. The service redacts each entry again and
  adds its own time (`received_at`); `late` marks what another program found and handed in; `moved` marks the lines from
  before the service (records_move.py). A line that is no entry is
  dropped and counted.
- `records.log_entries` {level, since?, until?, part, limit?}: {entries}, in the order of their time.

What this cannot do: a program of the person's account can add an entry that is not true, and with very many it pushes
the oldest ones out, because the log is limited (four files of 5 MB). Appending is not in the audit log: it would
fill it.
"""

import json
import os
import re
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.run_limits import MAX_LOG_PART
from orchestrator.utils import framework_log
from orchestrator.utils.helpers import redact_secrets

OPS = ("records.log_append", "records.log_entries")
LOG_FOLDER = "framework_log"
SOURCES_FILE = "sources.sqlite"
SOURCE_DAYS = 90            # how long it is remembered how much of a source was taken
MAX_DEPTH = 16
_SOURCE = re.compile(r"[a-z0-9-]{8,64}")
_TEXTS = ("timestamp", "level", "logger_name", "message")
_OURS = ("received_at", "handed_in_late", "moved")
_TABLE = ("CREATE TABLE IF NOT EXISTS sources (source TEXT PRIMARY KEY, received INTEGER NOT NULL, "
          "updated TEXT NOT NULL)")


def _refuse(reason: str) -> Exception:
    from orchestrator.store_service.record_store import BadRequest
    return BadRequest(reason)


def cleaned(value: Any, depth: int = 0) -> Any:
    """A JSON value with the secrets of its texts redacted; ValueError when it is nested too deeply."""
    if depth > MAX_DEPTH:
        raise ValueError("nested too deeply")
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, list):
        return [cleaned(item, depth + 1) for item in value]
    if isinstance(value, dict):
        return {redact_secrets(str(key)): cleaned(item, depth + 1) for key, item in value.items()}
    return value


def _entry(line: str) -> Optional[Dict[str, Any]]:
    """The entry of a line, redacted; None when it is none."""
    try:
        entry = json.loads(line)
        if not isinstance(entry, dict) or any(not isinstance(entry.get(key), str) for key in _TEXTS):
            return None
        if framework_log.RANKED_AS.get(entry["level"], entry["level"]) not in framework_log.LEVELS:
            return None
        if datetime.fromisoformat(entry["timestamp"]).tzinfo is not None:   # the log's times are local ones
            return None
        return cleaned({key: value for key, value in entry.items() if key not in _OURS})
    except (ValueError, RecursionError):
        return None


class FrameworkLogStore:
    """The framework's log of one person: `folder` is their folder in the service's data."""

    def __init__(self, folder: Path):
        self.folder = Path(folder) / LOG_FOLDER
        self._lock = threading.Lock()

    def append(self, request: Dict[str, Any]) -> Dict[str, Any]:
        source, offset, text = request.get("source"), request.get("offset"), request.get("text")
        if not isinstance(source, str) or not _SOURCE.fullmatch(source):
            raise _refuse("source must be the id of a program's log")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset < 2 ** 62:
            raise _refuse("offset must be a whole number from 0")
        if not isinstance(text, str) or not text.endswith("\n"):
            raise _refuse("text must be whole lines")
        data = text.encode("utf-8", "replace")
        if len(data) > MAX_LOG_PART:
            raise _refuse(f"text must be at most {MAX_LOG_PART} bytes")
        with self._lock:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.folder / SOURCES_FILE, timeout=10)) as db:
                db.execute(_TABLE)
                row = db.execute("SELECT received FROM sources WHERE source = ?", (source,)).fetchone()
                received = int(row[0]) if row is not None else 0
                if offset + len(data) <= received:
                    return protocol.answer(received=received, dropped=0)
                dropped = self._write(data[max(0, received - offset):],
                                      {"handed_in_late": True} if request.get("late") is True else {})
                received = offset + len(data)
                now = datetime.now(timezone.utc)
                with db:
                    db.execute("INSERT OR REPLACE INTO sources VALUES (?, ?, ?)", (source, received, now.isoformat()))
                    db.execute("DELETE FROM sources WHERE updated < ?",
                               ((now - timedelta(days=SOURCE_DAYS)).isoformat(),))
        return protocol.answer(received=received, dropped=dropped)

    def take_moved(self, text: Any) -> Tuple[int, int]:
        """Adds lines of the person's own framework.log, marked as moved (records_move.py): (lines, how many of them
        were no entry)."""
        if not isinstance(text, str) or not text.endswith("\n"):
            raise _refuse("text must be whole lines")
        with self._lock:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            return text.count("\n"), self._write(text.encode("utf-8", "replace"), {"moved": True})

    def take_folder(self, staged: "FrameworkLogStore") -> None:
        """Puts the files of a staged log in the place of this one's (records_move.py; before the move there is none)."""
        with self._lock:
            for path in framework_log.log_files(staged.folder):
                self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.replace(path, self.folder / path.name)

    def _write(self, data: bytes, mark: Dict[str, Any]) -> int:
        """Writes the entries of `data`, each with `mark`; how many lines were none."""
        now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        lines, dropped = [], 0
        for line in data.decode("utf-8", "replace").split("\n")[:-1]:
            entry = _entry(line)
            if entry is None:
                dropped += 1
                continue
            entry = framework_log.shortened(entry, framework_log.MAX_LINE_BYTES - 200)
            lines.append(json.dumps({**entry, "received_at": now, **mark}))
        if lines:
            path = self.folder / framework_log.FRAMEWORK_LOG
            framework_log.rotate(path)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0), 0o600)
            with os.fdopen(fd, "ab") as f:
                f.write(("\n".join(lines) + "\n").encode("ascii"))
        return dropped

    def entries(self, request: Dict[str, Any]) -> Dict[str, Any]:
        level, part, limit = request.get("level", "TRACE"), request.get("part", ""), request.get("limit")
        if not isinstance(level, str) or level.upper() not in framework_log.LEVELS:
            raise _refuse(f"level must be one of {', '.join(framework_log.LEVELS)}")
        if not isinstance(part, str):
            raise _refuse("part must be a text")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
            raise _refuse("limit must be a whole number from 1")
        with self._lock:   # never while the files are moved
            found = framework_log.read_entries(self.folder, level=level, part=part, since=_moment(request, "since"),
                                               until=_moment(request, "until"), limit=limit, by_time=True)
        return protocol.answer(entries=found)


def _moment(request: Dict[str, Any], key: str) -> Optional[datetime]:
    value = request.get(key)
    if value is None:
        return None
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        moment = None
    if moment is None or moment.tzinfo is not None:
        raise _refuse(f"{key} must be an ISO time without a zone, as the log writes it")
    return moment


def answer(store: FrameworkLogStore, op: str, request: Dict[str, Any]) -> Dict[str, Any]:
    """The answer to one of OPS."""
    return store.append(request) if op == "records.log_append" else store.entries(request)


__all__ = ["FrameworkLogStore", "LOG_FOLDER", "OPS", "answer", "cleaned"]
