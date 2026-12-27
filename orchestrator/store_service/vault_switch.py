#!/usr/bin/env python3
"""
The switch of the person's vault, part (3e-2) of step 3 of the account llmcf (docs/DESIGN.md, Secrets, sign-in and
accounts; decision round 160): once the vault moved into the store service llmcf-store (vault_move.py), the framework's
vault object is the service's client (secrets_client.ServiceSecrets), whose changes and list go to the service and
which never reads a value back. Every reader of a secret then sends through the service: a call over HTTP through
the forwarder (Core/secret_send.py), the person's keys through the service's cryptography (keys_client.ServiceKeys,
Core/person_keys.user_keys), the two handouts through their request (Core/secret_entries.handed_out). Before the move,
and wherever the service does not exist, the vault stays the person's own (Core/secrets_manager.SecretsManager).

Where it is decided (from facts only: the marker in the person's folder at the service, or the service's answer) is
marker.vault_where; a vault whose place is not known is the service's, never the old copy.

A process that runs while the vault moves follows it (part 3e-3): the framework's vault object is `FollowingVault`, one
object for the whole life of the process, which every part may keep. It passes everything to the person's own vault and,
from the moment the marker is there, to the service's client; a change the own vault refused because it had just moved is
made in the service.
"""

from typing import Any, Callable, Dict, List, Optional, Sequence

from orchestrator.store_service.marker import OWN, SERVICE, Where, vault_where


class FollowingVault:
    """The person's own vault until it moved, the service's client from then on (module text). `own`: the own vault
    (SecretsManager), `service`: makes the service's client, `where`: marker.vault_where."""
    takes_origin = True   # set_record takes the origin of a sign-in record, needed when it lands in the service

    def __init__(self, own: Any, service: Callable[[], Any], where: Callable[[], Where] = vault_where):
        self._now = own
        self._service = service
        self._where = where
        own.closed_to_changes = self._closed

    def _closed(self) -> str:
        """Why the own vault takes no change (SecretsManager.closed_to_changes), "" while it is the one in use. A place
        that is not known closes it too: what it took could be written into the old copy, where nobody looks again."""
        place = self._where()
        if place.place == SERVICE:
            return "Your vault moved into the store service llmcf-store; the old copy is not changed."
        return "" if place.place == OWN else f"It cannot be told whether your vault moved ({place.reason}); " \
                                             "nothing was changed."

    def _vault(self) -> Any:
        if not in_service(self._now) and self._where().place == SERVICE:   # not known: the open vault is still read
            self._now = self._service()
        return self._now

    def __getattr__(self, name: str) -> Any:   # everything this class does not have itself
        if name.startswith("__") or name in ("_now", "_service", "_where"):
            raise AttributeError(name)
        return getattr(self._vault(), name)

    def _change(self, change: Callable[[Any], bool]) -> bool:
        vault = self._vault()
        if change(vault):
            return True
        after = self._vault()   # it moved while the change waited for the own vault's lock
        return bool(change(after)) if after is not vault else False

    def set_secret(self, key: str, value: str, hosts: Optional[Sequence[str]] = None) -> bool:
        return self._change(lambda vault: vault.set_secret(key, value, hosts) if in_service(vault)
                            else vault.set_secret(key, value))

    def set_record(self, name: str, record: Dict[str, Any], hosts: Optional[Sequence[str]] = None, *,
                   origin: Optional[str] = None) -> bool:
        return self._change(lambda vault: vault.set_record(name, record, hosts, origin=origin) if in_service(vault)
                            else vault.set_record(name, record))

    def delete_secret(self, key: str) -> bool:
        return self._change(lambda vault: vault.delete_secret(key))


def framework_vault(owner: Any, *, actor: str = "cli", where: Optional[Callable[[], Where]] = None,
                    hosts_of: Optional[Callable[..., List[str]]] = None) -> Any:
    """The vault for `owner` (a FrameworkManager, or what SecretsManager takes): the service's client once the vault
    moved, else the person's own vault (not yet initialized), which follows a later move (FollowingVault).
    `hosts_of(name)`: the hosts a secret stored without them gets in the service (the framework's
    Core/secret_hosts.hosts_for, given from above so this layer imports none of the tables it reads)."""
    decide = where or vault_where

    def service() -> Any:
        from orchestrator.store_service.secrets_client import ServiceSecrets
        return ServiceSecrets(actor=actor, hosts_of=hosts_of)
    if decide().service:
        return service()
    from orchestrator.Core.secrets_manager import SecretsManager
    return FollowingVault(SecretsManager(owner), service, decide)


def in_service(secrets: Any) -> bool:
    """Whether `secrets` is the vault in the service (its values never come into this process)."""
    return getattr(secrets, "storage_mode", None) == "service"


__all__ = ["FollowingVault", "framework_vault", "in_service"]
