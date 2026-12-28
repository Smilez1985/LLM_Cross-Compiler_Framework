#!/usr/bin/env python3
"""
Where the person's knowledge base is used: in their own account, or in the store service llmcf-store once their data
moved there (docs/DESIGN.md, Secrets, sign-in and accounts, step (2d); decision rounds 153, 155 and 156). Decided from
facts only, never from a setting the person's programs could change:

- the person's own account (`OWN`): the service does not exist on this system (macOS) or is not set up here (no
  account llmcf); the knowledge base is kept on a Qdrant server (`qdrant_url`), which stays in the person's process;
  this process runs as root, whom the service refuses; or the person's folder at the service holds no marker of the
  move (or there is no such folder: the person never called the service);
- the service (`SERVICE`): the marker `knowledge_moved.json` is in the person's folder at the service. The person's
  process reads it itself (the data root is 0711 on Linux, the person's folder is readable for them by its ACL, on
  Windows read and execute), so the decision needs no running service;
- not known (`UNKNOWN`): the person's folder is there but cannot be read (a file system without ACLs leaves it 0700)
  and the service does not answer `knowledge.move_state` either. The framework then uses the service's clients, whose
  requests say after 30 seconds that they did not run, and never the person's own copy, which may be the old one; the
  next use decides again.

This module imports nothing of the framework's Core, so the person's own knowledge base (Core/rag_manager.py) can ask
it too: it does not open its old copy any more once the data moved (store_service/switch_over.py uses the rest).

`vault_where` decides the same for the person's vault (part 3e-2 of step 3, decision round 160), from the marker
VAULT_MARKER that the vault's move writes (vault_move.py) and the service's `secrets.move_state`; a Qdrant server
plays no part there. Not known means the vault in the service too, never the old copy.

`records_where` decides it for the records an AI reads (part 4e-2 of step 4, decision round 162), from the marker
RECORDS_MARKER that their move writes (records_move.py) and the service's `records.move_state`.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import client, protocol

MARKER = "knowledge_moved.json"   # in the person's folder at the service, written by move.py once the move is done
VAULT_MARKER = "secrets_moved.json"   # the same for the person's vault, written by vault_move.py
RECORDS_MARKER = "records_moved.json"   # and for the records an AI reads, written by records_move.py
AUDIT_FILE = "tool-audit.sqlite"   # the audit log there, readable for the person (written by record_store.py)

OWN = "own"
SERVICE = "service"
UNKNOWN = "unknown"
NOT_MOVED = "your data did not move into the store service"   # the reason of OWN where the move is offered
VAULT_NOT_MOVED = "your vault did not move into the store service"
RECORDS_NOT_MOVED = "your records did not move into the store service"


@dataclass(frozen=True)
class Where:
    """Where the person's knowledge base is used, why, and the marker of the move when it was read."""
    place: str
    reason: str
    marker: Dict[str, Any] = field(default_factory=dict)

    @property
    def service(self) -> bool:
        """Whether the framework uses the service's clients (also when it is not known: never the old copy)."""
        return self.place != OWN

    @property
    def settled(self) -> bool:
        return self.place != UNKNOWN


def own_name() -> str:
    """This process's account name as the service names the person's folder (folders.folder_name): the user name on
    Linux, the account without its domain on Windows; "" when it cannot be told."""
    if os.name == "nt":
        import getpass
        try:
            return getpass.getuser().rsplit("\\", 1)[-1]
        except (OSError, KeyError, ImportError):
            return ""
    try:
        import pwd
        return pwd.getpwuid(os.geteuid()).pw_name
    except (ImportError, KeyError, AttributeError):
        return ""


def own_folder(root: Optional[Path] = None) -> Optional[Path]:
    """The person's folder at the service (it may not exist), or None when no folder can be named."""
    name = own_name()
    if not name or name in (".", ".."):
        return None
    return Path(root or protocol.default_data_root()) / name


def _is_root() -> bool:
    geteuid = getattr(os, "geteuid", None)
    return callable(geteuid) and geteuid() == 0


def where(config: Any = None, *, root: Optional[Path] = None,
          ask: Optional[Callable[[], Optional[Dict[str, Any]]]] = None,
          set_up: Optional[Callable[[], bool]] = None) -> Where:
    """Where this person's knowledge base is used (module text). `root`, `ask` (the service's marker by
    knowledge.move_state, None when the service does not answer) and `set_up` are for the tests."""
    get = getattr(config, "get", None)
    if (client.supported_here() and (set_up or client.account_present)() and callable(get)
            and str(get("qdrant_url", "") or "").strip()):
        return Where(OWN, "the knowledge base is kept on a Qdrant server, which stays in your own process")
    return _decide(MARKER, NOT_MOVED, "your data moved into the store service", root=root, ask=ask or _asked,
                   set_up=set_up)


def vault_where(*, root: Optional[Path] = None, ask: Optional[Callable[[], Optional[Dict[str, Any]]]] = None,
                set_up: Optional[Callable[[], bool]] = None) -> Where:
    """Where this person's vault is used (module text); the arguments as for `where`."""
    return _decide(VAULT_MARKER, VAULT_NOT_MOVED, "your vault moved into the store service", root=root,
                   ask=ask or _asked_vault, set_up=set_up)


def records_where(*, root: Optional[Path] = None, ask: Optional[Callable[[], Optional[Dict[str, Any]]]] = None,
                  set_up: Optional[Callable[[], bool]] = None) -> Where:
    """Where this person's records are used (module text); the arguments as for `where`."""
    return _decide(RECORDS_MARKER, RECORDS_NOT_MOVED, "your records moved into the store service", root=root,
                   ask=ask or _asked_records, set_up=set_up)


def _decide(name: str, not_moved: str, moved: str, *, root: Optional[Path],
            ask: Callable[[], Optional[Dict[str, Any]]], set_up: Optional[Callable[[], bool]]) -> Where:
    if not client.supported_here():
        return Where(OWN, "the store service does not exist on this system")
    if not (set_up or client.account_present)():
        return Where(OWN, "the store service is not set up on this computer")
    if _is_root():
        return Where(OWN, "root is no person for the store service")
    folder = own_folder(root)
    if folder is None:
        return Where(OWN, "this account's name names no folder of the store service")
    try:
        marker = json.loads((folder / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        if folder.is_dir() or not os.path.lexists(folder):
            return Where(OWN, not_moved)
        marker = None
    except PermissionError:
        marker = None
    except (OSError, ValueError):
        return Where(UNKNOWN, "the marker of the move cannot be read")
    if isinstance(marker, dict):
        return Where(SERVICE, moved, marker)
    asked = ask()
    if asked is None:
        return Where(UNKNOWN, "your folder at the store service cannot be read and the service does not answer")
    if asked.get("moved"):
        return Where(SERVICE, moved, dict(asked["moved"]))
    return Where(OWN, not_moved)


def _ask(op: str) -> Optional[Dict[str, Any]]:
    """{moved: the marker or None} from the service, or None when it does not answer (one try: the decision is made
    again at the next use)."""
    try:
        reply = client.call(op)
    except (client.StoreUnavailable, client.ChannelError, client.StoreRefused):
        return None
    moved = reply.get("moved")
    return {"moved": moved if isinstance(moved, dict) else None}


def _asked() -> Optional[Dict[str, Any]]:
    return _ask("knowledge.move_state")


def _asked_vault() -> Optional[Dict[str, Any]]:
    return _ask("secrets.move_state")


def _asked_records() -> Optional[Dict[str, Any]]:
    return _ask("records.move_state")


__all__ = ["AUDIT_FILE", "MARKER", "NOT_MOVED", "OWN", "RECORDS_MARKER", "RECORDS_NOT_MOVED", "SERVICE", "UNKNOWN",
           "VAULT_MARKER", "VAULT_NOT_MOVED", "Where", "own_folder", "own_name", "records_where",
           "vault_where", "where"]
