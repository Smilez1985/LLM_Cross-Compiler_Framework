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

Once the person's vault moved into the service (part 3e-1), the framework's vault object is this class
(vault_switch.framework_vault, part 3e-2); before that the framework uses its vault in the person's own account.
"""

from typing import Any, Callable, Dict, List, Optional, Sequence

from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.utils.said import said_of, say

Call = Callable[..., Dict[str, Any]]


class SecretStaysInService(Exception):
    """A secret kept in llmcf-store is never read back into the person's process (module text)."""

    def __init__(self, name: str):
        super().__init__(say("storesvc.secret_stays", name=name))
        self.name = name


class ServiceSecrets:
    """The vault in the service (module text). `actor` names the person's way of making a change (gui, cli) in the
    service's record; `call` is client.call (the tests give their own)."""

    storage_mode = "service"
    # The values stay in the service: what a reader gets is a stand-in or a list entry (llm/auth CredentialStore asks
    # this, as the service's own vault, Core/secrets_manager.SecretsManager, has the storage_mode "service" too).
    values_stay_in_service = True
    storage_error = None   # SecretsManager's: the service is reached per call, `problem` says why one failed

    def __init__(self, *, actor: str = "cli", call: Optional[Call] = None,
                 hosts_of: Optional[Callable[..., List[str]]] = None):
        self.actor = actor
        self._call: Call = call or client.call
        # The hosts of a secret stored without them (set_secret, set_record): the framework gives
        # Core/secret_hosts.framework_hosts with its settings and its provider catalog, called with the name and the
        # origin a sign-in record is stored for (store_service/vault_switch.framework_vault); without it such a secret
        # keeps none.
        self.hosts_of = hosts_of
        self.problem = ""   # why the last call did not reach the vault ("" when it did)

    def initialize(self) -> bool:
        """SecretsManager's start: nothing to open here (the vault is the service's)."""
        return True

    def _try(self, op: str, **fields: Any) -> Optional[Dict[str, Any]]:
        """The service's answer, or None with the reason in `problem` (never a value in it)."""
        try:
            reply = self._call(op, **fields)
        except (StoreUnavailable, ChannelError, client.StoreRefused) as e:
            self.problem = said_of(e)
            return None
        self.problem = ""
        return reply

    def set_secret(self, key: str, value: str, hosts: Optional[Sequence[str]] = None) -> bool:
        """Stores `value` under `key` in the service, bound to `hosts` (the hosts it may be sent to). Without `hosts`
        (the framework's callers: the Secrets window, `llm-cli secrets set`, the Hugging Face dialog) the hosts its use
        sends it to now are taken (`hosts_of`: Core/secret_hosts.hosts_for, the rule of the move; part 3e-2), so a
        key stored after the move is sent like one that moved; a name nothing sends keeps none."""
        if hosts is None:
            hosts = self.hosts_of(key) if self.hosts_of is not None else []
        return self._try("secrets.set", name=key, value=value, hosts=list(hosts), actor=self.actor) is not None

    def set_record(self, name: str, record: Dict[str, Any], hosts: Optional[Sequence[str]] = None, *,
                   origin: Optional[str] = None) -> bool:
        """Stores the sign-in record `record` under `name`, bound to `hosts`. Without them (llm/auth CredentialStore)
        the hosts its use sends it to are taken as set_secret takes them, for the `origin` it is stored for (part
        3e-2c)."""
        if hosts is None:
            hosts = self.hosts_of(name, origin) if self.hosts_of is not None else []
        return self._try("secrets.set_record", name=name, record=record, hosts=list(hosts),
                         actor=self.actor) is not None

    def delete_secret(self, key: str) -> bool:
        """True when the service took the change (also when the name was not stored)."""
        return self._try("secrets.delete", name=key, actor=self.actor) is not None

    def entries(self) -> List[Dict[str, Any]]:
        """[{name, hosts, tag}] of the stored secrets (`tag` changes with the value, secret_store.py); [] when the
        service cannot be reached (`problem` says why)."""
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

    def tag(self, name: str) -> str:
        """The tag of `name` (changes with its value; never the value), "" when it is not stored."""
        for entry in self.entries():
            if entry.get("name") == name:
                return str(entry.get("tag") or "")
        return ""

    def status(self) -> Dict[str, Any]:
        """{protection, count, problem} as the service tells it, or the reason it cannot be reached."""
        reply = self._try("secrets.status")
        if reply is None:
            return {"protection": "service", "count": 0, "problem": self.problem}
        return {"protection": reply.get("protection"), "count": reply.get("count"),
                "problem": protocol.why_told(reply)}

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
