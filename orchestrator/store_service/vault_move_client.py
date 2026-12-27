#!/usr/bin/env python3
"""
The person's side of the move of their vault into the store service `llmcf-store`, part (3e-1) of step 3 of the account
llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision rounds 159 and 160). The service's side, with what it
checks, is vault_move.py.

ServiceVaultMove reads the person's own vault (Core/secrets_manager.SecretsManager: every name with its value, a
sign-in record `cred/...` as its record), gives each the hosts its use sends it to at the move (Core/secret_hosts.py)
and hands them to the service in parts of at most PART_BYTES, then their count and the sha256 of their lines
(vault_move.lines_sha256), which the service compares before it writes, reads back and writes the marker. A value that
cannot be read stops the move before anything is sent: no secret is left behind unnoticed. Nothing in the person's own
vault is changed or deleted.

Once the marker is written, the switch (part 3e-2) makes every part of the framework use the vault in the service; the
person's way through the move (begun at start, the dialog, the old vault's deletion plan) is vault_move_flow.py.
"""

from typing import Any, Callable, Dict, List, Optional

from orchestrator.store_service import client
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.store_service.vault_move import entry_line, lines_sha256

PART_BYTES = 512 * 1024   # the entries of one part, well under the protocol's frame (protocol.MAX_MESSAGE)
Call = Callable[..., Dict[str, Any]]
Progress = Callable[[Dict[str, Any]], Any]


class VaultMoveFailed(Exception):
    """The move did not happen (`code`: the service's error code, "" when it was not reached), with the reason; never
    a value in it."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


class ServiceVaultMove:
    """The move of the person's vault (module text). `config` gives the setting qdrant_url; `credentials` the
    sign-in records' origins (llm/auth CredentialStore); `catalog` the presets (llm/catalog); `call` is client.call
    (the tests give their own)."""

    def __init__(self, secrets_manager: Any, *, config: Any = None, credentials: Any = None, catalog: Any = None,
                 call: Optional[Call] = None):
        self.secrets = secrets_manager
        self.config = config
        self.credentials = credentials
        self.catalog = catalog
        self._call: Call = call or client.call

    def _ask(self, op: str, **fields: Any) -> Dict[str, Any]:
        try:
            return self._call(op, **fields)
        except client.StoreRefused as e:
            raise VaultMoveFailed(str(e), e.code) from None
        except (StoreUnavailable, ChannelError) as e:
            raise VaultMoveFailed(str(e)) from None

    def state(self) -> Dict[str, Any]:
        """{moved, staged} as the service tells it."""
        reply = self._ask("secrets.move_state")
        return {"moved": reply.get("moved"), "staged": reply.get("staged")}

    def entries(self) -> List[Dict[str, Any]]:
        """Every entry of the person's vault with its hosts; VaultMoveFailed for a vault that cannot be moved."""
        from orchestrator.Core.secret_hosts import hosts_for, origins_of
        if self.secrets is None:
            raise VaultMoveFailed("There is no vault in this process to move.")
        if getattr(self.secrets, "storage_mode", None) in ("ephemeral", "service"):
            raise VaultMoveFailed("This vault is not kept on this computer's disk; there is nothing to move.")
        origins = origins_of(self.credentials)
        entries: List[Dict[str, Any]] = []
        for name in self.secrets.list_secrets():
            hosts = hosts_for(name, config=self.config, origins=origins, catalog=self.catalog)
            if name.startswith("cred/"):
                record = self.secrets.get_record(name)
                if not isinstance(record, dict):
                    raise VaultMoveFailed(f"The sign-in {name!r} cannot be read from your vault; nothing was moved.")
                entries.append({"name": name, "record": record, "hosts": hosts})
            else:
                value = self.secrets.get_secret(name)
                if not isinstance(value, str) or not value:
                    raise VaultMoveFailed(f"The secret {name!r} cannot be read from your vault; nothing was moved.")
                entries.append({"name": name, "value": value, "hosts": hosts})
        return entries

    def run(self, on_progress: Optional[Progress] = None) -> Dict[str, Any]:
        """The move: {marker, count}. VaultMoveFailed when it did not happen (the service's reason)."""
        entries = self.entries()
        move = self._ask("secrets.move_begin", count=len(entries))["move"]
        part: List[Dict[str, Any]] = []
        size = 0
        sent = 0
        for entry in entries:
            length = len(entry_line(entry).encode("utf-8"))
            if part and size + length > PART_BYTES:
                sent = self._ask("secrets.move_part", move=move, entries=part)["received"]
                if on_progress is not None:
                    on_progress({"phase": "send", "done": sent, "total": len(entries)})
                part, size = [], 0
            part.append(entry)
            size += length
        if part:
            sent = self._ask("secrets.move_part", move=move, entries=part)["received"]
            if on_progress is not None:
                on_progress({"phase": "send", "done": sent, "total": len(entries)})
        reply = self._ask("secrets.move_finish", move=move, count=len(entries), sha256=lines_sha256(entries),
                          on_progress=on_progress)
        return {"marker": reply.get("marker"), "count": len(entries)}


__all__ = ["PART_BYTES", "ServiceVaultMove", "VaultMoveFailed"]
