#!/usr/bin/env python3
"""
Lines that wait on the person's disk until the store service `llmcf-store` takes them (step (4) of the account llmcf,
docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162): the log of a running build (runs_client.py) and the
framework's log of each program (log_client.py). At most MAX_SPOOL bytes wait per source; further lines are counted,
and the count is written as soon as there is room again. A file leaves the disk once the service took all of it.
"""

import json
import os
import re
import stat
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.run_limits import MAX_LOG_PART
from orchestrator.utils import process_identity
from orchestrator.utils.atomic import read_text, remove_file, replace_file
from orchestrator.utils.helpers import redact_secrets

MAX_SPOOL = 16 * 1024 * 1024
ROTATE_BYTES = 1024 * 1024            # a file whose lines were all taken is replaced by a new one from this size
MAX_LINE_BYTES = 60 * 1024
_SPOOL = re.compile(r"\.(\d{20})\.lines$")


def set_aside(paths: Iterable[Path]) -> None:
    """Renames files the service refuses for good or that cannot be read to `.unreadable` (never deleted)."""
    for path in paths:
        try:
            replace_file(path, path.with_name(path.name + ".unreadable"))
        except OSError:
            pass


def left_behind(folder: Path, name: str) -> Tuple[int, int]:
    """(the journals `name` (a pattern) of programs that are gone or whose run ended, the files set aside as not
    readable) in a folder of waiting lines: what hand_in has not handed in yet. Reads only."""
    left = 0
    for path in folder.glob(name) if folder.is_dir() else ():
        try:
            journal = json.loads(read_text(path))
            left += "ended" in journal or not process_identity.is_running(journal["pid"], journal["process_started"])
        except FileNotFoundError:
            continue   # handed in meanwhile
        except (OSError, ValueError, KeyError, TypeError):
            left += 1   # hand_in looks at it next
    return left, sum(1 for _path in folder.glob("*.unreadable")) if folder.is_dir() else 0


class LineSpool:
    """The lines of one source (a run's log, a program's framework log) the service did not take yet, in files
    `<name>.<first byte>.lines`. Not for several threads at once: its owner holds a lock."""

    def __init__(self, folder: Path, name: str):
        self.folder, self.name = folder, name
        found = [(int(m.group(1)), p) for p in folder.glob(f"{name}.*.lines") if (m := _SPOOL.search(p.name))]
        self.files: List[Tuple[int, Path]] = sorted(found)
        self.sent = self.files[0][0] if self.files else 0      # bytes the service took
        self.end = self.files[-1][0] + self.files[-1][1].stat().st_size if self.files else 0
        self._fd: Optional[int] = None
        self._left_out = 0

    @property
    def waiting(self) -> int:
        return self.end - self.sent

    def add(self, line: str) -> None:
        """Adds the lines of a text, redacted and each cut to MAX_LINE_BYTES."""
        if self._full(lambda count: f"[{count} lines were not kept while {protocol.SERVICE_NAME} did not answer]"):
            return
        for part in redact_secrets(line).split("\n"):
            data = part.encode("utf-8", "replace")
            if len(data) > MAX_LINE_BYTES:
                data = data[:MAX_LINE_BYTES].decode("utf-8", "ignore").encode("utf-8") + b" [... cut ...]"
            self._write(data + b"\n")

    def add_whole(self, line: str, missing: Callable[[int], str]) -> None:
        """Adds one line as it is: redacted already and without a line break; `missing(count)` is the line that says
        how many were not kept before it."""
        if not self._full(missing):
            self._write(line.encode("utf-8", "replace") + b"\n")

    def _full(self, missing: Callable[[int], str]) -> bool:
        """Whether there is no room for a line (it is counted then)."""
        if self.waiting > MAX_SPOOL:
            self._left_out += 1
            return True
        if self._left_out:
            count, self._left_out = self._left_out, 0
            self._write(missing(count).encode("utf-8") + b"\n")
        return False

    def _write(self, data: bytes) -> None:
        if self._fd is None:
            path = self.folder / f"{self.name}.{self.end:020d}.lines"
            self._fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0),
                               stat.S_IRUSR | stat.S_IWUSR)
            self.files.append((self.end, path))
        view = memoryview(data)
        while view:
            view = view[os.write(self._fd, view):]
        self.end += len(data)

    def part(self) -> str:
        """The next whole lines the service did not take, at most MAX_LOG_PART bytes; "" when there are none."""
        while self.files:
            start, path = self.files[0]
            with open(path, "rb") as f:
                f.seek(self.sent - start)
                data = f.read(MAX_LOG_PART)
            whole = data[:data.rfind(b"\n") + 1]
            if whole:
                return whole.decode("utf-8", "replace")
            if len(self.files) == 1:
                return ""
            self._drop_first()
        return ""

    def took(self, received: int) -> None:
        self.sent = max(self.sent, min(received, self.end))
        if self.sent == self.end and self.files and self.end - self.files[0][0] >= ROTATE_BYTES:
            self.close()
            while self.files:
                self._drop_first()

    def _drop_first(self) -> None:
        start, path = self.files.pop(0)
        self.sent = max(self.sent, self.files[0][0] if self.files else start)
        remove_file(path)   # every line of it was taken

    def close(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            os.close(fd)

    def remove(self) -> None:
        self.close()
        while self.files:
            self._drop_first()


__all__ = ["LineSpool", "MAX_LINE_BYTES", "MAX_SPOOL", "ROTATE_BYTES", "set_aside"]
