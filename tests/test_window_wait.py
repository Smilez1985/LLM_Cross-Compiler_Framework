"""The wait of the window tests names the thread that holds it up (tests/window_wait.py)."""

import threading
from types import SimpleNamespace

import pytest

from window_wait import wait_for_worker

QUIET = SimpleNamespace(processEvents=lambda: None)


def test_a_worker_that_hangs_is_in_the_report():
    let_go = threading.Event()

    def the_step_that_hangs():
        let_go.wait(30)
    worker = threading.Thread(target=the_step_that_hangs, name="the-worker", daemon=True)
    worker.start()
    try:
        with pytest.raises(pytest.fail.Exception) as failed:
            wait_for_worker(QUIET, worker.is_alive, seconds=0.1)
    finally:
        let_go.set()
        worker.join(5)
    assert "the-worker" in str(failed.value) and "the_step_that_hangs" in str(failed.value)


def test_the_wait_ends_with_the_worker():
    left = [True, True]
    wait_for_worker(QUIET, lambda: bool(left and left.pop()), seconds=5)
    assert not left
