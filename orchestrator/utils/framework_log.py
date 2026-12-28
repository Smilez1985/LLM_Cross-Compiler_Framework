#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - reading the framework's log (step 2 of "One log the person and Ditto read")

framework.log (utils/crash_report.add_framework_log) holds one JSON object per line from every process; when a
process starts, a long file moves to framework.log.1 and on. This module reads them, oldest first, and filters them
the same way for every reader: `llmcf logs show` and `llmcf logs export`, the Help menu's Framework Log window, and
utils/logging's LoggingManager.export_logs. Qt-free; it only reads, except export(), which writes the one file the
person named.

- read_entries(folder, ...): the entries of framework.log and its old files, filtered by level, time and part of the
  framework (the logger name), the newest `limit` of them, oldest first. A line that is no JSON object is skipped
  (a half-written last line, a foreign file).
- chosen(lines, ...): the same filter over any lines (the store service's copy, the lines that wait for it).
- rotate(path): moves a long framework.log to framework.log.1 and on; for its writers.
- shortened(entry): an entry that fits MAX_LINE_BYTES as a line.
- entry_text(entry): one entry as one readable line.
- A step's duration (utils/logging.log_step and FrameworkLogger.end_perf, level PERFORMANCE) is ranked as INFO; TRACE
  (FrameworkLogger.trace) is the lowest level, below DEBUG.
- export(entries, path, fmt): the entries as JSON or text in `path`, private, with the home folder written as
  ~USER (security/paths.hide_home), for a bug report or for the person's own look.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from orchestrator.utils.fields import dict_field

FRAMEWORK_LOG = "framework.log"
FRAMEWORK_LOG_BYTES = 5 * 1024 * 1024       # rotated when a process starts and the file is larger
FRAMEWORK_LOG_BACKUPS = 3                   # framework.log.1 to .3
FRAMEWORK_LOG_HANDLER = "llmcf-framework-log"   # the root logger's handler that writes it (crash_report)
LEVELS = ("TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
FORMATS = ("json", "text")
MAX_LINE_BYTES = 64 * 1024   # a longer line is no entry of the framework (its records are cut long before)


def log_files(folder: Path) -> List[Path]:
    """framework.log and its old files in `folder`, oldest first (framework.log.3, .2, .1, then framework.log)."""
    folder = Path(folder)
    names = [f"{FRAMEWORK_LOG}.{n}" for n in range(FRAMEWORK_LOG_BACKUPS, 0, -1)] + [FRAMEWORK_LOG]
    return [folder / name for name in names if (folder / name).is_file()]


RANKED_AS = {"PERFORMANCE": "INFO"}   # the framework's own level between INFO and WARNING (utils/logging.LogLevel)


def _level_rank(level: Any) -> int:
    name = str(level or "").upper()
    name = RANKED_AS.get(name, name)
    return LEVELS.index(name) if name in LEVELS else 0


def _moment(entry: Dict[str, Any]) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(entry.get("timestamp") or ""))
    except ValueError:
        return None


def _lines(path: Path) -> Iterable[str]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if len(line) <= MAX_LINE_BYTES:
                    yield line
    except OSError:
        return


def rotate(path: Path) -> None:
    """`path` (framework.log) moved to framework.log.1 (and on, the oldest of FRAMEWORK_LOG_BACKUPS dropped) when it is
    over FRAMEWORK_LOG_BYTES, under a lock of the folder. Several processes append to the framework's own file, and a
    rotation while they write would lose lines, so it is rotated when a process starts. A file another process holds
    open (Windows) or a lock that is not free is left: the next call rotates it."""
    try:
        if not path.is_file() or path.stat().st_size <= FRAMEWORK_LOG_BYTES:
            return
        from orchestrator.utils.file_lock import file_lock
        with file_lock(path.with_name(path.name + ".lock"), timeout=2):
            if path.stat().st_size <= FRAMEWORK_LOG_BYTES:
                return   # another process rotated it meanwhile
            for n in range(FRAMEWORK_LOG_BACKUPS - 1, 0, -1):
                older = path.with_name(f"{path.name}.{n}")
                if older.exists():
                    os.replace(older, path.with_name(f"{path.name}.{n + 1}"))
            os.replace(path, path.with_name(f"{path.name}.1"))
    except Exception:  # noqa: BLE001 - a log that cannot be rotated is still written to
        pass


def shortened(entry: Dict[str, Any], limit: int = MAX_LINE_BYTES) -> Dict[str, Any]:
    """`entry`, or when its line would be longer than `limit` bytes: the end of its trace and the start of its message
    and its error's, without its extra fields."""
    if len(json.dumps(entry, default=str)) < limit:
        return entry
    extra = {k: v for k, v in dict_field(entry, "extra_fields").items()
             if k in ("program", "pid") and len(str(v)) < 100}
    kept = {key: value if isinstance(value, (str, int, float)) else None for key, value in entry.items()}
    room = limit // 4   # characters of each text, halved until the line fits
    while True:
        cut = {key: value if not isinstance(value, str) or len(value) <= room else
               "[...] " + value[-room:] if key == "stack_trace" else value[:room] + " [...]"
               for key, value in kept.items()}
        cut["extra_fields"] = {**extra, "shortened": True}
        if len(json.dumps(cut)) < limit or room < 16:
            return cut
        room //= 2


def read_entries(folder: Path, *, level: str = "TRACE", since: Optional[datetime] = None,
                 until: Optional[datetime] = None, part: str = "", limit: Optional[int] = None,
                 by_time: bool = False) -> List[Dict[str, Any]]:
    """The entries of the framework's log in `folder` at `level` or above, from `since` to `until` (local time, as
    the log writes it), whose part of the framework (the logger name) contains `part` (any case), the newest `limit`
    of them (all: None), oldest first (`by_time`: see chosen). Never raises for
    the files' state: what cannot be read is left out."""
    return chosen((line for path in log_files(folder) for line in _lines(path)), level=level, since=since, until=until,
                  part=part, limit=limit, by_time=by_time)


def chosen(lines: Iterable[str], *, level: str = "TRACE", since: Optional[datetime] = None,
           until: Optional[datetime] = None, part: str = "", limit: Optional[int] = None,
           by_time: bool = False) -> List[Dict[str, Any]]:
    """The entries of `lines` with read_entries' filters; `by_time`: ordered by their time (lines of several programs
    that came in batches), before the newest `limit` are taken."""
    floor = _level_rank(level)
    wanted = str(part or "").lower()
    found: List[Dict[str, Any]] = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or _level_rank(entry.get("level")) < floor:
            continue
        if wanted and wanted not in str(entry.get("logger_name") or "").lower():
            continue
        if since is not None or until is not None:
            moment = _moment(entry)
            if moment is None or (since is not None and moment < since) or (until is not None and moment > until):
                continue
        found.append(entry)
    if by_time:
        found.sort(key=lambda entry: str(entry.get("timestamp") or ""))
    return found[-limit:] if limit else found


def minutes_ago(minutes: Optional[float]) -> Optional[datetime]:
    """The moment `minutes` ago (None for none or 0: no limit)."""
    return datetime.now() - timedelta(minutes=float(minutes)) if minutes else None


def entry_text(entry: Dict[str, Any]) -> str:
    """One entry as one readable line: time, level, part, program and process, message, and an error's type."""
    when = str(entry.get("timestamp") or "")[:19].replace("T", " ")
    extra = dict_field(entry, "extra_fields")
    who = " ".join(str(v) for v in (extra.get("program"), extra.get("pid")) if v not in (None, ""))
    message = " ".join(str(entry.get("message") or "").split())
    error = entry.get("exception_type")
    return (f"{when} {entry.get('level', '?')} {entry.get('logger_name', '?')}"
            + (f" [{who}]" if who else "") + f": {message}" + (f" ({error})" if error else ""))


def export(entries: List[Dict[str, Any]], path: Path, fmt: str = "json") -> Path:
    """`entries` written to `path` (private: 0600 where the system has modes), as JSON ({export_time, total_entries,
    entries}) or text (one line per entry, an error's trace below it), with this computer's home folder written as
    ~USER in every spelling (security/paths.hide_home): ready to look at or to attach to a bug report. ValueError for
    another format; OSError when the file cannot be written."""
    if fmt not in FORMATS:
        raise ValueError(f"the format is json or text, not '{fmt}'")
    from orchestrator.security.paths import hide_home
    from orchestrator.utils.atomic import write_private
    if fmt == "json":
        text = json.dumps({"export_time": datetime.now().isoformat(timespec="seconds"),
                           "total_entries": len(entries), "entries": entries}, indent=2, default=str)
    else:
        lines = []
        for entry in entries:
            lines.append(entry_text(entry))
            if entry.get("stack_trace"):
                lines.extend("    " + line for line in str(entry["stack_trace"]).rstrip().splitlines())
        text = "\n".join(lines) + ("\n" if lines else "")
    path = Path(path)
    write_private(path, hide_home(text))
    return path


__all__ = ["FORMATS", "FRAMEWORK_LOG", "FRAMEWORK_LOG_BACKUPS", "FRAMEWORK_LOG_BYTES", "FRAMEWORK_LOG_HANDLER",
           "LEVELS", "MAX_LINE_BYTES", "RANKED_AS", "chosen", "entry_text", "export", "log_files", "minutes_ago",
           "read_entries", "rotate", "shortened"]
