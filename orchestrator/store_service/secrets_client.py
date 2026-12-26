#!/usr/bin/env python3
"""
The person's vault in the store service `llmcf-store`, seen from the framework (part 3a of step 3 of the account
llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 159; the service's side: secret_store.py).

`ServiceSecrets` has the methods of Core/secrets_manager.SecretsManager that change the vault or list it (set_secret,
set_record, delete_secret, list_secrets) and answers them through the service, so the framework's ways of storing and
listing secrets (Core/secret_entries.py, the sign-in records of llm/auth) work on it unchanged. A value is never read
back: get_secret and get_record raise SecretStaysInService, because a secret is used inside the service only (the
forwarder for calls over HTTP, part 3b; the service's own cryptography, 3c). The one way out is `handout(name, use)`
for the named exceptions (part 3d; Core/secret_entries.HANDOUTS: an ACP agent's keys, the doorbell's MQTT password),
each handout recorded by the service as an entry of its own; Core/secret_entries.handed_out uses it.

Until the move of the person's vault (part 3e) the framework uses its vault in the person's own account; nothing
switches to this class before that.
"""

from typing import Any, Callable, Dict, List, Optional, Sequence

from orchestrator.store_service import client
from orchestrator.store_service.channel import ChannelError, StoreUnavailable

Call = Callable[..., Dict[str, Any]]


class SecretStaysInService(Exception):
    """A secret kept in llmcf-store is never read back into the person's process (module text)."""

    def __init__(self, name: str):
        super().__init__(f"The secret '{name}' is kept in the store service llmcf-store and never leaves it; the "
                         "service uses it itself.")
        self.name = name


class ServiceSecrets:
    """The vault in the service (module text). `actor` names the person's way of making a change (gui, cli) in the
    service's record; `call` is client.call (the tests give their own)."""

    storage_mode = "service"

    def __init__(self, *, actor: str = "cli", call: Optional[Call] = None):
        self.actor = actor
        self._call: Call = call or client.call
        self.problem = ""   # why the last call did not reach the vault ("" when it did)

    def _try(self, op: str, **fields: Any) -> Optional[Dict[str, Any]]:
        """The service's answer, or None with the reason in `problem` (never a value in it)."""
        try:
            reply = self._call(op, **fields)
        except (StoreUnavailable, ChannelError, client.StoreRefused) as e:
            self.problem = str(e)
            return None
        self.problem = ""
        return reply

    def set_secret(self, key: str, value: str, hosts: Optional[Sequence[str]] = None) -> bool:
        """Stores `value` under `key` in the service, bound to `hosts` when given (the hosts it may be sent to)."""
        return self._try("secrets.set", name=key, value=value, hosts=list(hosts or []), actor=self.actor) is not None

    def set_record(self, name: str, record: Dict[str, Any], hosts: Optional[Sequence[str]] = None) -> bool:
        return self._try("secrets.set_record", name=name, record=record, hosts=list(hosts or []),
                         actor=self.actor) is not None

    def delete_secret(self, key: str) -> bool:
        """True when the service took the change (also when the name was not stored)."""
        return self._try("secrets.delete", name=key, actor=self.actor) is not None

    def entries(self) -> List[Dict[str, Any]]:
        """[{name, hosts}] of the stored secrets; [] when the service cannot be reached (`problem` says why)."""
        reply = self._try("secrets.list")
        return [dict(e) for e in (reply or {}).get("secrets") or [] if isinstance(e, dict)]

    def list_secrets(self) -> List[str]:
        return [str(e.get("name")) for e in self.entries() if e.get("name")]

    def hosts(self, name: str) -> List[str]:
        """The hosts `name` was stored for ([] when none were given or it is not stored)."""
        for entry in self.entries():
            if entry.get("name") == name:
                return [str(h) for h in entry.get("hosts") or []]
        return []

    def status(self) -> Dict[str, Any]:
        """{protection, count, problem} as the service tells it, or the reason it cannot be reached."""
        reply = self._try("secrets.status")
        if reply is None:
            return {"protection": "service", "count": 0, "problem": self.problem}
        return {k: reply.get(k) for k in ("protection", "count", "problem")}

    def handout(self, name: str, use: str) -> Optional[str]:
        """The value of `name` for `use` (one of secret_entries.HANDOUTS), recorded by the service; None when it is
        not stored or the service refused (`problem` says why, never the value)."""
        reply = self._try("secrets.handout", name=name, use=use, actor=self.actor)
        value = (reply or {}).get("value")
        return value if isinstance(value, str) and value else None

    def get_secret(self, key: str) -> Optional[str]:
        raise SecretStaysInService(key)

    def get_record(self, name: str) -> Optional[Dict[str, Any]]:
        raise SecretStaysInService(name)


__all__ = ["SecretStaysInService", "ServiceSecrets"]
