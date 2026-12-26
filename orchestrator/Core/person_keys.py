#!/usr/bin/env python3
"""
The person's keys for both kinds of vault, part (3e-2) of step 3 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts; decision round 160): the signing key and the age identity are Core/community_pack.UserKeys over
the person's own vault, and store_service/keys_client.ServiceKeys once the vault moved into the store service
llmcf-store, where the private keys stay (part 3c).

A module of its own above both, so neither community_pack nor keys_client imports the other's chooser: the readers
(packs signed and opened, the board signer, the archive's key, `llm-cli zoo keys`) ask here.
"""

from typing import Any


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


__all__ = ["board_signer", "user_keys"]
