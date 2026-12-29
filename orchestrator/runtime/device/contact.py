#!/usr/bin/env python3
"""
What the framework does at every contact with a stored board, right after its login: the board's clock
(board_clock.py) and llmcf's own accounts there (board_accounts.py: a password the person changed is brought to the
board, what the board says is recorded). Every path that reaches a stored board calls on_contact; it never fails the
caller's work.
"""

from pathlib import Path
from typing import Any, Optional

from orchestrator.runtime.device import board_accounts, board_clock


def on_contact(session: Any, state_dir: Path, device_id: str, *, via: str, audit: Any = None,
               label: str = "") -> Optional[board_clock.ClockState]:
    """Both steps over the logged-in `session`; the clock's state is the answer (None: it was not read). `audit` is the
    audit log or a function that opens it (None: the per-user audit log)."""
    # the password first: setting the clock opens the root window with it
    board_accounts.on_contact(session, state_dir, device_id, via=via, audit=audit)
    return board_clock.on_contact(session, state_dir, device_id, via=via, audit=audit, label=label)


__all__ = ["on_contact"]
