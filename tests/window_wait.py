"""Waits for a window's worker thread, and says what every thread was doing when the wait ran out.

A test that only reports "still reading" after its deadline does not tell a worker that hangs from a result that never
reached the window. `wait_for_worker` fails with the stack of every thread: the worker is in it while it still runs,
and missing when it is through."""

import sys
import threading
import time
import traceback

import pytest


def thread_stacks() -> str:
    """The name and the stack of every Python thread of this process."""
    names = {thread.ident: thread.name for thread in threading.enumerate()}
    return "\n".join(f"--- {names.get(ident, 'unknown')} ({ident})\n" + "".join(traceback.format_stack(frame))
                     for ident, frame in sys._current_frames().items())


def wait_for_worker(qapp, busy, seconds=20.0):
    """Runs the event loop while `busy()`; fails the test with thread_stacks() after `seconds`."""
    deadline = time.monotonic() + seconds
    while busy():
        if time.monotonic() >= deadline:
            pytest.fail(f"The window still waits for its worker after {seconds:g} s. The threads:\n{thread_stacks()}")
        qapp.processEvents()
        time.sleep(0.01)
