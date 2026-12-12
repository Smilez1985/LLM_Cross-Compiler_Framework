#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - is the process with this pid and start time still the same running process?

Process ids get reused, so the framework names a process by its pid AND its start time (psutil's create_time). This is
the one answer for every place that asks: a build's record (is the build still running, or interrupted?), a disk
reservation, a download lock's owner, a container's process label, Ditto's recorded server.

- this_process(): (pid, start time) of this process.
- started_at(pid): the start time of the process with `pid` (None: no such process, or it cannot be inspected).
- same_start(a, b): two start times of the same process (within STARTED_TOLERANCE).
- is_running(pid, started): the process still runs and is the one that started at `started`. Provably gone (no such
  process, a zombie, another start time) is False; a process that cannot be inspected counts as running, so nothing
  is ever removed, taken over or marked interrupted on a guess.
- owner_label() / owner_gone(value): the same as one text, host|pid|start, for what outlives the moment it was
  written (a container's label, the record of an upload folder on a board): gone only when it names a process of this
  computer that is provably gone.
"""

import os
import socket
from typing import Any, Optional, Tuple

# create_time is the boot time plus the process's start ticks: the same process reads the same value, and a reused pid
# would need a process started within this window of the old one's start.
STARTED_TOLERANCE = 2.0


def started_at(pid: int) -> Optional[float]:
    """The start time of the process `pid`; None when there is none or it cannot be inspected."""
    try:
        import psutil
        return float(psutil.Process(int(pid)).create_time())
    except Exception:  # noqa: BLE001 - gone, not inspectable, or no psutil
        return None


def this_process() -> Tuple[int, Optional[float]]:
    """(pid, start time) of this process: together they name it even after its pid is reused."""
    return os.getpid(), started_at(os.getpid())


def same_start(a: Any, b: Any) -> bool:
    """Whether two start times belong to the same process."""
    try:
        return abs(float(a) - float(b)) < STARTED_TOLERANCE
    except (TypeError, ValueError):
        return False


def is_running(pid: Any, started: Any = None) -> bool:
    """Whether the process `pid` still runs and, with `started`, is the one that started then. False only when it is
    provably gone (no such process, a zombie, another start time); True when it cannot be inspected."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        import psutil
    except ImportError:
        return True
    try:
        proc = psutil.Process(pid)
        now = proc.create_time()
        if proc.status() == psutil.STATUS_ZOMBIE:
            return False
    except psutil.NoSuchProcess:   # a ZombieProcess is a NoSuchProcess too
        return False
    except Exception:  # noqa: BLE001 - exists but cannot be inspected: never treated as gone on a guess
        return True
    return started is None or started == "" or same_start(now, started)


def owner_label() -> str:
    """This process as one text: host, pid and start time (host|pid|start)."""
    pid, started = this_process()
    return f"{socket.gethostname()}|{pid}|{started if started is not None else ''}"


def owner_gone(value: Any, *, host: Optional[str] = None) -> bool:
    """True only when the owner_label `value` names a process of this computer (`host`: its name) that is provably
    gone (is_running). A label of another computer, one that cannot be read, or a process that cannot be inspected
    counts as running: nothing is removed or taken over on a guess."""
    parts = str(value or "").split("|")
    if len(parts) != 3 or parts[0] != (host if host is not None else socket.gethostname()):
        return False
    try:
        pid = int(parts[1])
        started = float(parts[2]) if parts[2] else None
    except ValueError:
        return False
    return not is_running(pid, started)
