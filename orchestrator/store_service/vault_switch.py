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
"""

from typing import Any, Callable, List, Optional

from orchestrator.store_service.marker import Where, vault_where


def framework_vault(owner: Any, *, actor: str = "cli", where: Optional[Callable[[], Where]] = None,
                    hosts_of: Optional[Callable[[str], List[str]]] = None) -> Any:
    """The vault for `owner` (a FrameworkManager, or what SecretsManager takes): the service's client once the vault
    moved, else the person's own vault (not yet initialized). `hosts_of(name)`: the hosts a secret stored without
    them gets in the service (the framework's Core/secret_hosts.hosts_for, given from above so this layer imports
    none of the tables it reads)."""
    if (where or vault_where)().service:
        from orchestrator.store_service.secrets_client import ServiceSecrets
        return ServiceSecrets(actor=actor, hosts_of=hosts_of)
    from orchestrator.Core.secrets_manager import SecretsManager
    return SecretsManager(owner)


def in_service(secrets: Any) -> bool:
    """Whether `secrets` is the vault in the service (its values never come into this process)."""
    return getattr(secrets, "storage_mode", None) == "service"


__all__ = ["framework_vault", "in_service"]
