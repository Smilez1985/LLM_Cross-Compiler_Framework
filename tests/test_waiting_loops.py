"""A test that waits for a window's worker lets the worker run: its loop pauses between two looks. A loop that only
calls processEvents() keeps one core and the interpreter busy; on a loaded Windows computer the same window then took
up to 4 seconds instead of a fraction of one. (A wait that runs out is a different matter: tests/window_wait.py names
the threads then.)"""

import ast
from pathlib import Path

PAUSES = {"sleep", "wait", "join", "msleep", "qWait"}


def loops_without_pause(source):
    """The line of each `while` that processes Qt's events and never pauses; `processEvents(flags, ms)` may wait."""
    found = []
    for loop in ast.walk(ast.parse(source)):
        if not isinstance(loop, ast.While):
            continue
        calls = [call for part in loop.body for call in ast.walk(part) if isinstance(call, ast.Call)]
        names = {getattr(call.func, "attr", getattr(call.func, "id", "")): call for call in calls}
        events = names.get("processEvents")
        if events is not None and not events.args and not PAUSES & set(names):
            found.append(loop.lineno)
    return sorted(found)


def test_every_waiting_loop_pauses():
    found = [f"{path.name}:{line}" for path in sorted(Path(__file__).parent.glob("*.py"))
             for line in loops_without_pause(path.read_text(encoding="utf-8"))]
    assert not found, "add time.sleep(0.01) beside processEvents()"


def test_the_check_tells_a_pause_from_none():
    assert loops_without_pause("while busy:\n    app.processEvents()\n") == [1]
    assert loops_without_pause("while busy:\n    app.processEvents()\n    time.sleep(0.01)\n") == []
    assert loops_without_pause("while busy:\n    app.processEvents(flags, 50)\n") == []
    assert loops_without_pause("while busy:\n    work()\n") == []
