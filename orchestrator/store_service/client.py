#!/usr/bin/env python3
"""
The one client of the store service `llmcf-store`: every part of the framework (GUI, CLI, MCP server, Ditto, Mojo
Oracle) reaches the service through these functions, never through the channel itself (docs/DESIGN.md, Secrets,
sign-in and accounts: the account llmcf).

Where the service is not set up (macOS, a checkout started without the installer, the tests), the framework works in
the person's own account as before; `state()` says which of the two is in use.
"""

import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import ANSWER_SECONDS, ChannelError, StoreUnavailable, call as channel_call
from orchestrator.utils.said import said_of, say

HELLO_SECONDS = 5.0
RESTART_WAIT_SECONDS = 30.0          # how long a request waits while the system restarts the service
RETRY_STEPS = (0.5, 1.0, 2.0, 3.0)   # the pauses between the tries, the last one repeated


class StoreRefused(Exception):
    """The service answered and did not serve the request (its `code`, its reason and, where its answer names one, the
    finer `case`: the code of the trash's error)."""

    def __init__(self, code: str, message: str, case: str = ""):
        super().__init__(message)
        self.code, self.case = code, case


def refused(reply: Dict[str, Any]) -> StoreRefused:
    """The refusal an answer of the service holds, its reason as a sentence in either language (protocol.told)."""
    message = protocol.told(reply.get("message"), reply.get("said"))
    return StoreRefused(str(reply.get("error") or protocol.E_FAILED),
                        message or say("storesvc.not_served", service=protocol.SERVICE_NAME),
                        str(reply.get("case") or ""))


def call(op: str, *, address: Optional[str] = None, timeout: float = ANSWER_SECONDS,
         on_progress: Optional[Callable[[Dict[str, Any]], None]] = None, **fields: Any) -> Dict[str, Any]:
    """One request to the service; its answer when it served it (`on_progress` gets each progress frame before it,
    and `timeout` counts from the last frame). StoreUnavailable when it does not run (or is not set up), ChannelError
    when the call broke off, StoreRefused when it answered no."""
    try:
        reply = channel_call(address or protocol.default_address(), protocol.request(op, **fields), timeout,
                             on_progress)
    except protocol.ProtocolError as e:
        raise ChannelError(say("storesvc.no_protocol", service=protocol.SERVICE_NAME, error=said_of(e))) from None
    if reply.get("protocol") != protocol.PROTOCOL:
        raise StoreRefused(protocol.E_PROTOCOL, say("storesvc.other_protocol", service=protocol.SERVICE_NAME,
                                                    spoken=repr(reply.get('protocol'))))
    if not reply.get("ok"):
        raise refused(reply)
    return reply


def retried(send: Callable[[], Dict[str, Any]], *, clock: Callable[[], float] = time.monotonic,
            sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """`send()`, tried again while the service does not run (StoreUnavailable: nobody listened, so the request was
    never sent and trying again cannot run it twice) for up to RESTART_WAIT_SECONDS; then StoreUnavailable passes
    through. A call that broke off after it was sent (ChannelError) is never tried again: it may have run."""
    started = clock()
    tries = 0
    while True:
        try:
            return send()
        except StoreUnavailable:
            waited = clock() - started
            if waited >= RESTART_WAIT_SECONDS:
                raise
            sleep(min(RETRY_STEPS[min(tries, len(RETRY_STEPS) - 1)], max(0.0, RESTART_WAIT_SECONDS - waited)))
            tries += 1


def hello(*, address: Optional[str] = None, timeout: float = HELLO_SECONDS) -> Dict[str, Any]:
    """Who the service takes this account for, its version, and this person's folder (created at the first call)."""
    return call("hello", address=address, timeout=timeout)


def supported_here() -> bool:
    """Whether the service exists on this system at all (Linux and Windows; macOS keeps the person's own account)."""
    import sys
    return sys.platform.startswith("linux") or os.name == "nt"


def _account_comment(name: str) -> Optional[str]:
    """The comment of the account `name` on Linux (its first field); None when there is no such account."""
    try:
        import pwd
        return pwd.getpwnam(name).pw_gecos.split(",")[0]
    except (ImportError, KeyError):
        return None


def service_account() -> Optional[str]:
    """Linux: which of protocol.ACCOUNTS the installer created for the service (protocol.ACCOUNT_COMMENT)."""
    return next((name for name in protocol.ACCOUNTS if _account_comment(name) == protocol.ACCOUNT_COMMENT), None)


def account_present() -> bool:
    """Whether the installer set the service's account up here: its own account on Linux (service_account), its data
    folder on Windows (the account's own existence needs administrator rights to read there). Only reads."""
    if os.name == "nt":
        return protocol.default_data_root().is_dir()
    return service_account() is not None


def account_foreign() -> bool:
    """Whether every one of protocol.ACCOUNTS belongs to somebody else (Linux), so the installer sets up no service."""
    return os.name != "nt" and all(_account_comment(name) not in (None, protocol.ACCOUNT_COMMENT)
                                   for name in protocol.ACCOUNTS)


@dataclass
class ServiceState:
    """What the framework knows about the service on this computer, for Mojo Oracle and the status."""
    supported: bool
    set_up: bool
    answering: bool = False
    hello: Dict[str, Any] = field(default_factory=dict)
    problem: str = ""
    refused: str = ""   # the error code when the service answered no (protocol.E_PROTOCOL: another version of it)
    foreign: bool = False   # both names of the account are somebody else's, so the installer set up no service


def state(*, address: Optional[str] = None) -> ServiceState:
    """Whether the service is set up here and answers, and what it says to this person (never raises)."""
    found = ServiceState(supported=supported_here(), set_up=account_present(), foreign=account_foreign())
    if not found.supported:
        return found
    try:
        found.hello = hello(address=address)
        found.answering = True
    except StoreUnavailable as e:
        found.problem = said_of(e)
    except (ChannelError, StoreRefused) as e:
        found.answering = isinstance(e, StoreRefused)
        found.problem = said_of(e)
        found.refused = e.code if isinstance(e, StoreRefused) else ""
    return found


__all__ = ["ChannelError", "HELLO_SECONDS", "RESTART_WAIT_SECONDS", "ServiceState", "StoreRefused", "StoreUnavailable",
           "account_foreign", "account_present", "call", "hello", "refused", "retried", "service_account", "state",
           "supported_here"]
