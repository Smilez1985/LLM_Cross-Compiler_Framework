#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Build logs

The full log of every build, kept until the person deletes it (DESIGN, the account llmcf, step 4; decision round 162).
The build engine writes each line while the build runs into <per-user folder>/build_logs/<build id>.log, so a log
outlives the process that ran the build and every other framework process reads it: `llm-cli build logs`, Build >
Build History... > Logs..., and the tool read_build_log (BuildService.log_tail).

- Secrets are redacted before a line reaches the disk. Host paths stay as they are: the file is the person's own (0600
  in a 0700 folder), and an AI gets them by label (BuildService._log_paths).
- A log keeps at most 16 MiB: its first 4 and its last 12, with one line between them that says how many lines were
  left out. While the build runs the file may be 4 MiB larger, so it is not rewritten for every line.
- The first line is the log's own header (HEADER and JSON: build, request, model, target, format, type, start), so a
  log says what it belongs to after its build record is gone (build_records keeps the newest 200).
- A log that cannot be written (a full disk) never stops a build; what was written stays.

Deleting is the person's (Core/build_log_deletion.py); nothing here removes a log. Standard library and utils only.
"""

import json
import os
import re
import stat
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, Dict, Iterable, List, Optional

from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import get_logger

LOGS_FOLDER = "build_logs"
HEAD_BYTES = 4 * 1024 * 1024
TAIL_BYTES = 12 * 1024 * 1024
SLACK_BYTES = 4 * 1024 * 1024    # how much larger a running build's file grows before it is cut again
MAX_LINE = 64 * 1024             # characters of one line; a tool that never breaks a line does not fill the log
HEADER = "# "
HEADER_FIELDS = ("build_id", "request_id", "model", "target", "format", "quantization", "started")
MAX_HEADER = 16 * 1024
MAX_FILE = HEAD_BYTES + TAIL_BYTES + SLACK_BYTES + 1024 * 1024   # no log file is larger, also of a build that broke off
_BUILD_ID = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_LEFT_OUT = "[... {count} lines left out here: a build log keeps its first 4 and its last 12 MiB ...]\n"
_LEFT_OUT_START = "[... "
_LEFT_OUT_LINE = re.compile(rb"^\[\.\.\. (\d+) lines left out here: [^\n]*\n", re.MULTILINE)
_BINARY = getattr(os, "O_BINARY", 0)          # Windows: no line end is translated
_NO_FOLLOW = getattr(os, "O_NOFOLLOW", 0)


def logs_dir(config: Any) -> Optional[Path]:
    """The folder of the build logs of this user, or None for a configuration without a per-user folder."""
    state = getattr(config, "user_state_dir", None)
    return Path(state) / LOGS_FOLDER if isinstance(state, (str, Path)) and str(state) else None


class BuildLog:
    """The log file of one build, written by the process that runs it (every method from any of its threads)."""

    def __init__(self, folder: Path, record: Dict[str, Any], name: str = ""):
        """`record`: the build's record; HEADER_FIELDS of it become the header of a new file. A build that is continued
        under its id goes on in its file. `name`: the file's name without its suffix (the build id by default)."""
        name = name or str(record.get("build_id") or "")
        self.path = Path(folder) / f"{name}.log"
        self._header = {name: record.get(name) for name in HEADER_FIELDS}
        self._lock = threading.Lock()
        self._fd: Optional[int] = None
        self._size = 0
        self._limit = HEAD_BYTES + TAIL_BYTES + SLACK_BYTES   # the size at which the file is cut next
        self._ended = False
        self._failed = not _BUILD_ID.match(name)

    @property
    def failed(self) -> bool:
        """Whether a line could not be written (the log is not continued by this object)."""
        return self._failed

    def append(self, line: str) -> None:
        """Adds a line (it may hold line breaks). Never raises: a failed log is said once and then left alone."""
        with self._lock:
            if self._failed:
                return
            try:
                if self._fd is None:
                    self._open()
                self._write(_stored(line))
                if self._size > self._limit:
                    self._cut()
                if self._ended:     # a last word after the end (a cancel): the file is not kept open for it
                    self._close()
            except OSError as e:
                self._give_up(e)

    def close(self) -> None:
        """Closes the file without cutting it; the next line opens it again."""
        with self._lock:
            try:
                self._close()
            except OSError as e:
                self._give_up(e)

    def finish(self) -> None:
        """The build ended: the file is cut to its limit and closed."""
        with self._lock:
            self._ended = True
            if self._failed or (self._fd is None and not self.path.is_file()):
                return
            try:
                if self._fd is None:
                    self._open()
                if self._size > HEAD_BYTES + TAIL_BYTES:
                    self._cut()
                self._close()
            except OSError as e:
                self._give_up(e)

    def _open(self) -> None:
        self.path.parent.mkdir(mode=stat.S_IRWXU, parents=True, exist_ok=True)
        self._fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | _BINARY | _NO_FOLLOW,
                           stat.S_IRUSR | stat.S_IWUSR)
        self._size = os.fstat(self._fd).st_size
        if self._size == 0:
            text = redact_secrets(json.dumps(self._header, ensure_ascii=False, default=str))
            self._write((HEADER + text + "\n").encode("utf-8", "replace"))

    def _write(self, data: bytes) -> None:
        assert self._fd is not None
        view = memoryview(data)
        while view:
            view = view[os.write(self._fd, view):]
        self._size += len(data)

    def _close(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            os.close(fd)

    def _cut(self) -> None:
        """Rewrites the file as its head, the line that counts what is left out, and its tail."""
        self._close()
        data = self.path.read_bytes()
        found = _LEFT_OUT_LINE.search(data)
        if found:
            head, rest, left_out = data[:found.start()], data[found.end():], int(found.group(1))
        else:
            cut = data.rfind(b"\n", 0, HEAD_BYTES) + 1
            head, rest, left_out = data[:cut], data[cut:], 0
        if len(rest) > TAIL_BYTES:
            begin = rest.find(b"\n", len(rest) - TAIL_BYTES) + 1
            left_out += rest.count(b"\n", 0, begin)
            fresh = self.path.with_name(f".{self.path.name}.new")
            fd = os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _BINARY | _NO_FOLLOW,
                         stat.S_IRUSR | stat.S_IWUSR)
            with os.fdopen(fd, "wb") as f:
                f.write(head + _LEFT_OUT.format(count=left_out).encode("ascii") + rest[begin:])
            try:
                os.replace(fresh, self.path)
            except PermissionError:   # Windows: a reader has the file open; it is cut at the next chance
                pass
        self._open()
        self._limit = max(HEAD_BYTES + TAIL_BYTES, self._size) + SLACK_BYTES

    def _give_up(self, error: OSError) -> None:
        self._failed = True
        try:
            self._close()
        except OSError:
            pass
        get_logger(__name__).warning(f"The log of build {self.path.stem} is not kept any further: "
                                     f"{error.strerror or type(error).__name__}")


def _stored(line: str) -> bytes:
    """A line as the file holds it: redacted, each of its lines cut at MAX_LINE, and none of them readable as the line
    that counts what was left out (a tool's output must not make the head of the log shorter)."""
    parts = []
    for part in redact_secrets(str(line)).split("\n"):
        if part.startswith(_LEFT_OUT_START):
            part = " " + part
        parts.append(part if len(part) <= MAX_LINE else part[:MAX_LINE] + " [... cut ...]")
    return ("\n".join(parts) + "\n").encode("utf-8", "replace")


@dataclass(frozen=True)
class KeptLog:
    """One kept build log: what its header says, its size and when it was last written (UTC)."""
    build_id: str
    path: Path
    size_bytes: int
    changed: datetime
    request_id: str = ""
    model: str = ""
    target: str = ""
    format: str = ""
    quantization: str = ""
    started: str = ""

    def lines(self) -> List[str]:
        """The log's lines without its header; empty when it is gone."""
        try:
            text = self.path.read_bytes().decode("utf-8", "replace")
        except OSError:
            return []
        return lines_of(text)


def lines_of(text: str) -> List[str]:
    """The lines of a log file's text without its header."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines[1:] if lines and lines[0].startswith(HEADER) else lines


def _kept(path: Path) -> Optional[KeptLog]:
    try:
        facts = path.lstat()
        if not stat.S_ISREG(facts.st_mode):
            return None
        with open(path, "rb") as f:
            first = f.readline(MAX_HEADER).decode("utf-8", "replace")
    except OSError:
        return None
    header: Any = None
    if first.startswith(HEADER):
        try:
            header = json.loads(first[len(HEADER):])
        except ValueError:
            pass
    header = header if isinstance(header, dict) else {}
    said = {name: str(header.get(name) or "") for name in HEADER_FIELDS if name != "build_id"}
    return KeptLog(path.stem, path, facts.st_size, datetime.fromtimestamp(facts.st_mtime, timezone.utc), **said)


def kept_logs(folder: Optional[Path], leave_out: Collection[str] = ()) -> List[KeptLog]:
    """Every kept log, the one written last first, without the builds `leave_out` (those that still run)."""
    if folder is None or not Path(folder).is_dir():
        return []
    logs = [log for log in map(_kept, Path(folder).glob("*.log")) if log is not None and log.build_id not in leave_out]
    return sorted(logs, key=lambda log: (log.changed, log.build_id), reverse=True)


def logs_of(folder: Optional[Path], asked: str, records: Iterable[Dict[str, Any]] = ()) -> List[KeptLog]:
    """The logs of a request (each attempt, the oldest first) or of one build id. `records`: the build records, which
    name the build of a request that continued an interrupted one (its log's header names the first request)."""
    if folder is None or not _BUILD_ID.match(str(asked)):
        return []
    one = _kept(Path(folder) / f"{asked}.log")
    if one is not None:
        return [one]
    builds = {r.get("build_id") for r in records if r.get("request_id") == asked}
    return sorted((log for log in kept_logs(folder) if asked == log.request_id or log.build_id in builds),
                  key=lambda log: (log.started, log.build_id))


def joined_lines(logs: List[KeptLog]) -> List[str]:
    """The lines of a request's attempts one after the other, each under its build id when there are several."""
    lines: List[str] = []
    for log in logs:
        if len(logs) > 1:
            lines.append(attempt_line(log.build_id))
        lines.extend(log.lines())
    return lines


def attempt_line(build_id: str) -> str:
    return f"===== {build_id} ====="


__all__ = ["BuildLog", "KeptLog", "MAX_FILE", "attempt_line", "joined_lines", "kept_logs", "lines_of", "logs_dir",
           "logs_of"]
