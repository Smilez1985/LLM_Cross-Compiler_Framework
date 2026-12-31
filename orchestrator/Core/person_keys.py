#!/usr/bin/env python3
"""
The person's keys for both kinds of vault, part (3e-2) of step 3 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts; decision round 160): the signing key and the age identity are Core/community_pack.UserKeys over
the person's own vault, and store_service/keys_client.ServiceKeys once the vault moved into the store service
llmcf-store, where the private keys stay (part 3c).

A module of its own above both, so neither community_pack nor keys_client imports the other's chooser: the readers
(packs signed and opened, the board signer, the archive's key, `llm-cli zoo keys`) ask here.
"""

import base64
from typing import Any, Optional


def user_keys(secrets: Any) -> Any:
    """The person's keys over the vault `secrets` (module text)."""
    from orchestrator.Core.secret_send import in_service
    if in_service(secrets):
        from orchestrator.store_service.keys_client import ServiceKeys
        return ServiceKeys()
    from orchestrator.Core.community_pack import UserKeys
    return UserKeys(secrets)


def board_signer(secrets: Any) -> Any:
    """The framework's board signer (community_pack.BoardSigner) with the person's signing key from either vault."""
    from orchestrator.Core.community_pack import BoardSigner
    return BoardSigner(user_keys(secrets).signing_key())


def own_public_key(secrets: Any) -> Optional[Any]:
    """The public half of the person's signing key in the vault `secrets` when one exists, never making one; None
    otherwise."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from orchestrator.Core.community_pack import UserKeys
    from orchestrator.Core.secret_send import in_service, stored as is_stored
    if secrets is None:
        return None
    try:
        if in_service(secrets):   # the key in the store service: its public half, never one made here
            there = is_stored(secrets, UserKeys.SIGNING_SECRET)
            return user_keys(secrets).signing_key().public_key() if there else None
        stored = secrets.get_secret(UserKeys.SIGNING_SECRET)
        if not stored:
            return None
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(str(stored).strip(), validate=True)).public_key()
    except Exception:  # noqa: BLE001 - unreadable, or the service cannot be asked: not known as this computer's
        return None


__all__ = ["board_signer", "own_public_key", "user_keys"]
