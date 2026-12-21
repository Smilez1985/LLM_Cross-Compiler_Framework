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
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import client, protocol

MARKER = "knowledge_moved.json"   # in the person's folder at the service, written by move.py once the move is done

OWN = "own"
SERVICE = "service"
UNKNOWN = "unknown"
NOT_MOVED = "your data did not move into the store service"   # the reason of OWN where the move is offered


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
    if not client.supported_here():
        return Where(OWN, "the store service does not exist on this system")
    if not (set_up or client.account_present)():
        return Where(OWN, "the store service is not set up on this computer")
    get = getattr(config, "get", None)
    if callable(get) and str(get("qdrant_url", "") or "").strip():
        return Where(OWN, "the knowledge base is kept on a Qdrant server, which stays in your own process")
    if _is_root():
        return Where(OWN, "root is no person for the store service")
    folder = own_folder(root)
    if folder is None:
        return Where(OWN, "this account's name names no folder of the store service")
    try:
        marker = json.loads((folder / MARKER).read_text(encoding="utf-8"))
    except FileNotFoundError:
        if folder.is_dir() or not os.path.lexists(folder):
            return Where(OWN, NOT_MOVED)
        marker = None
    except PermissionError:
        marker = None
    except (OSError, ValueError):
        return Where(UNKNOWN, "the marker of the move cannot be read")
    if isinstance(marker, dict):
        return Where(SERVICE, "your data moved into the store service", marker)
    asked = (ask or _asked)()
    if asked is None:
        return Where(UNKNOWN, "your folder at the store service cannot be read and the service does not answer")
    if asked.get("moved"):
        return Where(SERVICE, "your data moved into the store service", dict(asked["moved"]))
    return Where(OWN, NOT_MOVED)


def _asked() -> Optional[Dict[str, Any]]:
    """{moved: the marker or None} from the service, or None when it does not answer (one try: the decision is made
    again at the next use)."""
    try:
        reply = client.call("knowledge.move_state")
    except (client.StoreUnavailable, client.ChannelError, client.StoreRefused):
        return None
    moved = reply.get("moved")
    return {"moved": moved if isinstance(moved, dict) else None}


__all__ = ["MARKER", "NOT_MOVED", "OWN", "SERVICE", "UNKNOWN", "Where", "own_folder", "own_name", "where"]
