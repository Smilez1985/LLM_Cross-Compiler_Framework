#!/usr/bin/env python3
"""
What other framework processes (a CLI call, an MCP server) wrote into the person's records, for the main window: the
builds that run there and the fix proposals of AI apps. The records may be in the store service, so they are read away
from the window's thread, every EVERY seconds and never twice at once; the window's own timer takes what was found.
"""

import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from orchestrator.utils.logging import get_logger

EVERY = 10.0   # seconds between two readings
RUNNING = ("queued", "preparing", "building", "healing", "awaiting_approval")


@dataclass(frozen=True)
class Found:
    """One reading: the running builds of other processes, newest first, and every fix proposal."""
    builds: List[Dict[str, Any]] = field(default_factory=list)
    proposals: List[Any] = field(default_factory=list)


class SharedRecords:
    """The reader (module text). `requests` and `proposals` give the stores in use, or None without one."""

    def __init__(self, requests: Callable[[], Any], proposals: Callable[[], Any],
                 clock: Callable[[], float] = time.monotonic):
        self._requests, self._proposals, self._clock = requests, proposals, clock
        self._due = clock()
        self._thread: Optional[threading.Thread] = None
        self._found: Optional[Found] = None

    def take(self) -> Optional[Found]:
        """What the last reading found, once; None while there is nothing new. Begins the next reading when it is
        due. Returns at once."""
        found, self._found = self._found, None
        if self._clock() >= self._due and (self._thread is None or not self._thread.is_alive()):
            self._due = self._clock() + EVERY
            self._thread = threading.Thread(target=self._read, name="shared-records", daemon=True)
            self._thread.start()
        return found

    def _read(self) -> None:
        try:
            requests, proposals = self._requests(), self._proposals()
            builds = [r for r in (requests.running() if requests is not None else [])
                      if r.get("pid") != os.getpid() and r.get("status") in RUNNING]
            self._found = Found(builds, list(proposals.list()) if proposals is not None else [])
        except Exception as e:  # noqa: BLE001 - the service does not answer: the next reading tries again
            get_logger("SharedRecords").debug(f"The records of other processes were not read: {type(e).__name__}")


__all__ = ["EVERY", "Found", "SharedRecords"]
