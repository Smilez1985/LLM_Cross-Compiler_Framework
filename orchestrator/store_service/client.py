#!/usr/bin/env python3
"""
The one client of the store service `llmcf-store`: every part of the framework (GUI, CLI, MCP server, Ditto, Mojo
Oracle) reaches the service through these functions, never through the channel itself (docs/DESIGN.md, Secrets,
sign-in and accounts: the account llmcf).

Where the service is not set up (macOS, a checkout started without the installer, the tests), the framework works in
the person's own account as before; `state()` says which of the two is in use.
"""

import os
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import ANSWER_SECONDS, ChannelError, StoreUnavailable, call as channel_call

HELLO_SECONDS = 5.0


class StoreRefused(Exception):
    """The service answered and did not serve the request (its `code` and its reason)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def call(op: str, *, address: Optional[str] = None, timeout: float = ANSWER_SECONDS,
         on_progress: Optional[Callable[[Dict[str, Any]], None]] = None, **fields: Any) -> Dict[str, Any]:
    """One request to the service; its answer when it served it (`on_progress` gets each progress frame before it,
    and `timeout` counts from the last frame). StoreUnavailable when it does not run (or is not set up), ChannelError
    when the call broke off, StoreRefused when it answered no."""
    try:
        reply = channel_call(address or protocol.default_address(), protocol.request(op, **fields), timeout,
                             on_progress)
    except protocol.ProtocolError as e:
        raise ChannelError(f"{protocol.SERVICE_NAME} sent no answer of this protocol ({e})") from None
    if reply.get("protocol") != protocol.PROTOCOL:
        raise StoreRefused(protocol.E_PROTOCOL, f"{protocol.SERVICE_NAME} speaks another protocol "
                                                f"({reply.get('protocol')!r}); update the framework or the service")
    if not reply.get("ok"):
        raise StoreRefused(str(reply.get("error") or protocol.E_FAILED),
                           str(reply.get("message") or f"{protocol.SERVICE_NAME} did not serve the call"))
    return reply


def hello(*, address: Optional[str] = None, timeout: float = HELLO_SECONDS) -> Dict[str, Any]:
    """Who the service takes this account for, its version, and this person's folder (created at the first call)."""
    return call("hello", address=address, timeout=timeout)


def supported_here() -> bool:
    """Whether the service exists on this system at all (Linux and Windows; macOS keeps the person's own account)."""
    import sys
    return sys.platform.startswith("linux") or os.name == "nt"


def account_present() -> bool:
    """Whether the installer set the account llmcf up here: the account on Linux, its data folder on Windows (the
    account's own existence needs administrator rights to read there). Only reads."""
    if os.name == "nt":
        return protocol.default_data_root().is_dir()
    try:
        import pwd
        pwd.getpwnam(protocol.ACCOUNT)
    except (ImportError, KeyError):
        return False
    return True


@dataclass
class ServiceState:
    """What the framework knows about the service on this computer, for Mojo Oracle and the status."""
    supported: bool
    set_up: bool
    answering: bool = False
    hello: Dict[str, Any] = field(default_factory=dict)
    problem: str = ""
    refused: str = ""   # the error code when the service answered no (protocol.E_PROTOCOL: another version of it)


def state(*, address: Optional[str] = None) -> ServiceState:
    """Whether the service is set up here and answers, and what it says to this person (never raises)."""
    found = ServiceState(supported=supported_here(), set_up=account_present())
    if not found.supported:
        return found
    try:
        found.hello = hello(address=address)
        found.answering = True
    except StoreUnavailable as e:
        found.problem = str(e)
    except (ChannelError, StoreRefused) as e:
        found.answering = isinstance(e, StoreRefused)
        found.problem = str(e)
        found.refused = e.code if isinstance(e, StoreRefused) else ""
    return found


__all__ = ["ChannelError", "HELLO_SECONDS", "ServiceState", "StoreRefused", "StoreUnavailable", "account_present",
           "call", "hello", "state", "supported_here"]
