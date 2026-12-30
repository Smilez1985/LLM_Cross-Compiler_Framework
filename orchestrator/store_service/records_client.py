#!/usr/bin/env python3
"""
The records an AI reads and learns from, seen from the framework (step (4) of the account llmcf, docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 162; the service's side: record_store.py). Part (4a): the audit log.

`ServiceAudit` has the methods of tools/audit.AuditLog and answers them through the service, so the framework's
callers work on it unchanged. An entry is checked, redacted and cut in this process (AuditLog.prepared); the full
arguments never leave it.

While the service does not answer:

- An entry that must be there before something runs (a call's `started`, a question to the person, the person's own
  deletions and changes) waits up to client.RESTART_WAIT_SECONDS for the service and then raises: what it announces
  does not run.
- An entry that only reports (`reports_an_end`: the end of a call whose start is recorded, a call that only read, a
  call that was refused) never holds its caller up: it is kept in the person's state folder (waiting.WaitingAudit)
  and handed in before the next entry the service takes, marked there as late. record() then returns 0. A program of
  the person's account can change it while it waits, which is why it is marked.

The framework uses this class once the person's records moved into the service (records_switch.py).
"""

import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.utils.said import said_of, say

Call = Callable[..., Dict[str, Any]]
PAGE = 2000   # record_store.MAX_PAGE: the most entries one request answers
# Nothing ran: the call was refused, or its question was not accepted.
REFUSALS = frozenset({"denied", "not_confirmed", "invalid_input", "rate_limited", "confirmation_timeout",
                      "audit_unavailable", "unknown_tool", "repeat_refused"})
ENDS = frozenset({"ok", "error", "cancelled"})


class AuditNotReached(RuntimeError):
    """The audit log in the service could not be read or written (its reason)."""


class EntryRefused(Exception):
    """The service refuses this entry for good (its fields)."""


def reports_an_end(entry: Dict[str, Any]) -> bool:
    """Whether an entry of AuditLog.prepared only reports what is over (module text): a refusal, or the end of a call
    that only read or whose start is recorded (`links`)."""
    from orchestrator.tools.audit import extra_fields
    if entry["outcome"] in REFUSALS:
        return True
    return entry["outcome"] in ENDS and (entry["tier"] == "read" or bool(extra_fields(entry).get("links")))


class ServiceAudit:
    """The audit log in the service (module text). `state_dir`: the person's state folder; `actor` names the person's
    channel (gui, cli) for putting the log aside; `call` is client.call (the tests give their own)."""

    def __init__(self, state_dir: Any, *, actor: str = "cli", call: Optional[Call] = None,
                 clock: Optional[Callable[[], float]] = None, sleep: Optional[Callable[[float], None]] = None):
        from orchestrator.store_service.waiting import WaitingAudit
        self.waiting = WaitingAudit(state_dir)
        self.actor = actor
        self._call: Call = call or client.call
        self._pauses: Dict[str, Any] = {k: v for k, v in (("clock", clock), ("sleep", sleep)) if v is not None}

    @property
    def path(self) -> Path:
        """Where the log is, for the person's eyes: only the service writes it."""
        from orchestrator.store_service.marker import AUDIT_FILE, own_folder
        return (own_folder() or Path(protocol.SERVICE_NAME)) / AUDIT_FILE

    def present(self) -> bool:
        return True

    # --- writing ----------------------------------------------------------------------------------------------------

    def record(self, actor: str, tool: str, tier: str, decision: str, outcome: str, arguments: Any = None,
               approved: Optional[bool] = None, detail: str = "", extra: Optional[Dict[str, Any]] = None,
               omit: Tuple[str, ...] = ()) -> int:
        """As AuditLog.record: the entry's id, or 0 for one that waits for the service (module text)."""
        from orchestrator.tools.audit import AuditLog
        entry = AuditLog.prepared(actor[:256], tool[:256], tier, decision, outcome, arguments, approved, detail,
                                  dict(extra or {}, uid=secrets.token_hex(16)), omit)
        ends = reports_an_end(entry)
        self.hand_in()
        try:
            if ends:
                return self._append(entry)
            return int(client.retried(lambda: self._sent(entry), **self._pauses)["id"])
        except (StoreUnavailable, ChannelError) as e:
            if ends and self.waiting.keep({"entry": entry, "reported_at": datetime.now(timezone.utc).isoformat(
                    timespec="milliseconds")}):
                return 0
            raise AuditNotReached(say("storesvc.audit_untaken", service=protocol.SERVICE_NAME, why=said_of(e))) \
                from None
        except (client.StoreRefused, EntryRefused) as e:
            raise AuditNotReached(say("storesvc.audit_refused", service=protocol.SERVICE_NAME,
                                      why=said_of(e))) from None

    def _sent(self, entry: Dict[str, Any], **late: Any) -> Dict[str, Any]:
        return self._call("records.audit_append", entry=entry, **late)

    def _append(self, entry: Dict[str, Any], **late: Any) -> int:
        try:
            return int(self._sent(entry, **late)["id"])
        except client.StoreRefused as e:
            if e.code == protocol.E_REFUSED:
                raise EntryRefused(said_of(e)) from None
            raise

    def hand_in(self) -> Any:
        """Hands the kept entries in, oldest first (waiting.HandedIn); one the service refuses for good is set aside,
        and while the service does not answer or cannot write the log they wait on. Never raises for the service."""
        from orchestrator.store_service.waiting import HandedIn
        if not self.waiting.count():
            return HandedIn()
        return self.waiting.hand_in(self._late, stop=(StoreUnavailable, ChannelError, client.StoreRefused),
                                    aside=(EntryRefused, KeyError, TypeError))

    def _late(self, fields: Dict[str, Any]) -> int:
        return self._append(fields["entry"], reported_at=fields["reported_at"])

    # --- reading ----------------------------------------------------------------------------------------------------

    def _ask(self, op: str, **fields: Any) -> Dict[str, Any]:
        """One request, not tried again (a reader asks again itself); AuditNotReached when it was not answered."""
        try:
            return self._call(op, **fields)
        except (StoreUnavailable, ChannelError, client.StoreRefused) as e:
            raise AuditNotReached(say("storesvc.audit_unreached", service=protocol.SERVICE_NAME,
                                      why=said_of(e))) from None

    def entries(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """As AuditLog.entries, in pages of PAGE; each page starts at the last entry of the one before, so entries
        written meanwhile shift nothing."""
        found: List[Dict[str, Any]] = []
        where: Dict[str, Any] = {"offset": max(0, int(offset))}
        while len(found) < int(limit):
            want = min(PAGE, int(limit) - len(found))
            page = self._ask("records.audit_entries", limit=want, **where).get("entries") or []
            found += page
            if len(page) < want:
                break
            where = {"before": page[-1]["id"]}
        return found

    def entries_after(self, last_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        return list(self._ask("records.audit_after", last_id=int(last_id),
                              limit=min(PAGE, max(0, int(limit)))).get("entries") or [])

    def count(self) -> int:
        return int(self._ask("records.audit_count")["count"])

    def check(self) -> Any:
        """As AuditLog.check: the service walks the chain with its own key."""
        from orchestrator.tools.audit import AuditCheck
        return AuditCheck(**self._ask("records.audit_check")["check"])

    def verify(self) -> Optional[int]:
        result = self.check()
        return None if result.intact else result.entry or 0

    def grant_uses(self, grant_id: str) -> Tuple[int, Optional[str]]:
        return self._uses("grant", grant_id)

    def delegation_uses(self, delegation_id: str) -> Tuple[int, Optional[str]]:
        return self._uses("delegation", delegation_id)

    def _uses(self, of: str, used: str) -> Tuple[int, Optional[str]]:
        reply = self._ask("records.audit_uses", of=of, id=used)
        return int(reply["count"]), reply.get("last")

    def archive(self) -> Optional[Path]:
        """As AuditLog.archive: the person puts the log aside in the service; the path of the old one there."""
        archived = self._ask("records.audit_archive", actor=self.actor).get("archived")
        return Path(archived) if archived else None


__all__ = ["AuditNotReached", "ServiceAudit", "reports_an_end"]
