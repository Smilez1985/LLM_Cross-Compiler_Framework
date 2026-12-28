#!/usr/bin/env python3
"""
Who the person is: the one check of the framework (DESIGN, No dead code and no second system; the maintainer's
decision of 2026-11-29, after OWASP's guidance to check authorization in one place and to deny by default).

A call carries its actor as text: "gui" and "cli" are the person's own channels (the framework's window and the
terminal); every other actor is not the person: "ditto", "mcp", "mcp:<token name>", "framework" (the framework's own
window asked on behalf of an AI's request, see Core/deletion.py), "" (no actor recorded). is_person() is true only for
the person's own channels and false for anything else (a value that is no text, an empty or unknown one): an action
that is the person's alone asks it, or require_person(), which raises PermissionError with what only the person does.

Two sets that mean something else derive from PERSON_ACTORS where they live, under their own names: who may accept a
deletion (Core/deletion.py ACCEPTING_ACTORS, also "framework") and which feed rows count as the person's (Core/
activity.py and Core/ditto_console.py PERSON_OR_UNNAMED, also "" for a row without an actor). tests/test_actors.py
keeps the pair "gui" and "cli" from being written out anywhere else.

This module imports nothing.
"""

from typing import Any, Final, FrozenSet

PERSON_ACTORS: Final[FrozenSet[str]] = frozenset({"gui", "cli"})


def is_person(actor: Any) -> bool:
    """Whether `actor` is one of the person's own channels ("gui", "cli"); False for anything else."""
    return isinstance(actor, str) and actor in PERSON_ACTORS


def confirm_channel(via: Any) -> str:
    """The audit log's name for where the person answered: "framework-gui" and "framework-cli" for their own window and
    terminal, "framework" for everything else the framework does with a yes the person gave before (a board's clock set
    at a contact of a tool or a deploy). The one place that makes these names: the log refuses any other."""
    return f"framework-{via}" if is_person(via) else "framework"


def require_person(actor: Any, what: str = "This") -> str:
    """`actor` when it is the person's own channel; PermissionError otherwise. `what` names the action ("Fetching a
    model ranking"); the message says that only the person does it, in the framework's window or at the terminal."""
    if is_person(actor):
        return actor
    raise PermissionError(f"{what} is the person's own action, in the framework's window or at the terminal; an AI "
                          "never does it.")


__all__ = ["PERSON_ACTORS", "is_person", "require_person"]
