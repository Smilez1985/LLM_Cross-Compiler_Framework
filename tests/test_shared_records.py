"""The main window reads what other framework processes wrote away from its own thread (gui/shared_records.py): the
records may be in the store service llmcf-store, which may take its time or not answer."""

import threading
import time
from types import SimpleNamespace

from orchestrator.gui.shared_records import EVERY, SharedRecords


def wait_for(reader):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if (found := reader.take()) is not None:
            return found
        time.sleep(0.01)
    raise AssertionError("nothing was read")


def test_a_slow_service_never_holds_the_window():
    go, calls, now = threading.Event(), [], [0.0]

    def running():
        calls.append(threading.current_thread())
        go.wait(20)
        return [{"pid": -1, "status": "building"}, {"pid": -1, "status": "completed"}]
    reader = SharedRecords(lambda: SimpleNamespace(running=running), lambda: SimpleNamespace(list=lambda: ["p"]),
                           clock=lambda: now[0])
    assert reader.take() is None
    now[0] = 5 * EVERY
    assert reader.take() is None, "a reading that still runs is not begun again"
    go.set()
    found = wait_for(reader)
    assert len(found.builds) == 1 and found.proposals == ["p"]
    assert threading.current_thread() not in calls


def test_a_service_that_does_not_answer_is_asked_again_later():
    now, answers = [0.0], [RuntimeError("away")]

    def running():
        if answers:
            raise answers.pop()
        return []
    reader = SharedRecords(lambda: SimpleNamespace(running=running), lambda: None, clock=lambda: now[0])
    assert reader.take() is None
    assert reader._thread is not None
    reader._thread.join(20)
    assert reader.take() is None and not answers
    now[0] = EVERY
    assert wait_for(reader).builds == []
