#!/usr/bin/env python3
"""
The channel a confirm callback asks the person through.

The audit log records for every answer where it came from: the framework's terminal ("framework-cli"), its window
("framework-gui"), or a client's own form ("elicitation": an MCP client's elicitation, an editor's dialog over ACP).
A callback carries its channel as a mark; the registry reads it before it asks (only a framework channel may
confirm a deletion, see ToolRegistry). This module imports nothing heavy, so the CLI can mark its callback when it
loads (DESIGN round 140, step 4c: one place sets the mark, and a type checker knows the callback stays what it
was).
"""

from typing import Any, Callable, Optional, TypeVar

ATTRIBUTE = "confirm_channel"
FRAMEWORK = "framework"   # a callback without a mark: the framework's own

_Asker = TypeVar("_Asker", bound=Callable[..., Any])


def asks_through(channel: str) -> Callable[[_Asker], _Asker]:
    """Marks a confirm callback with the channel the audit log records for its answers; the callback itself is
    returned unchanged."""
    def mark(confirm: _Asker) -> _Asker:
        setattr(confirm, ATTRIBUTE, channel)
        return confirm
    return mark


def channel_of(confirm: Optional[Callable[..., Any]]) -> str:
    """The channel a confirm callback asks through: its mark, FRAMEWORK when it has none, "" without a callback."""
    if confirm is None:
        return ""
    return str(getattr(confirm, ATTRIBUTE, FRAMEWORK))


__all__ = ["ATTRIBUTE", "FRAMEWORK", "asks_through", "channel_of"]
