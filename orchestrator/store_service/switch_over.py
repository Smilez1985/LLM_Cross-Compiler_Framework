#!/usr/bin/env python3
"""
The switch of part (2d) of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts, step (2d); decision
rounds 153 and 155): once the person's data moved into the store service llmcf-store (move.py), every part of the
framework (GUI, CLI, MCP server, Ditto) uses the knowledge base, Ditto's archive, the corrections and the snapshots'
trash in the service, through its clients (knowledge_client.ServiceKnowledge, archive_client.ServiceArchive,
knowledge_client.ServiceCorrections and ServiceTrash), which have the methods and results of the framework's own
objects. Before the move, and wherever the service does not exist, everything stays in the person's own account.

Where it is decided (`where`), from facts only, never from a setting the person's programs could change:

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

The person's own actions on Ditto's archive carry the channel they come from (`actor` "gui" or "cli"), which the
service checks; `person_archive` gives each call site the archive for its channel, while the framework's own archive
(Ditto, the archive's recorder, the tools of AI apps) carries none.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service import client, protocol

OWN = "own"
SERVICE = "service"
UNKNOWN = "unknown"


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
    from orchestrator.store_service.move import MARKER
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
            return Where(OWN, "your data did not move into the store service")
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
    return Where(OWN, "your data did not move into the store service")


def _asked() -> Optional[Dict[str, Any]]:
    """{moved: the marker or None} from the service, or None when it does not answer (one try: the decision is made
    again at the next use)."""
    try:
        reply = client.call("knowledge.move_state")
    except (client.StoreUnavailable, client.ChannelError, client.StoreRefused):
        return None
    moved = reply.get("moved")
    return {"moved": moved if isinstance(moved, dict) else None}


def knowledge_base(framework: Any) -> Any:
    """The service's knowledge base for `framework` (ServiceKnowledge)."""
    from orchestrator.store_service.knowledge_client import ServiceKnowledge
    knowledge = ServiceKnowledge(framework)
    knowledge.follows_setting = True   # the archive and the corrections follow enable_rag_knowledge, as before
    return knowledge


def service_archive(knowledge: Any, actor: str = "") -> Any:
    """Ditto's archive in the service over `knowledge` (ServiceArchive); `actor` only for the person's own actions."""
    from orchestrator.store_service.archive_client import ServiceArchive
    return ServiceArchive(knowledge, actor)


def in_service(knowledge: Any) -> bool:
    """Whether `knowledge` is the service's knowledge base (and not the person's own RAGManager)."""
    from orchestrator.store_service.knowledge_client import ServiceKnowledge
    return isinstance(knowledge, ServiceKnowledge)


def service_knowledge(framework: Any) -> Any:
    """The service's knowledge base when this framework's knowledge base is in llmcf-store (also while the person
    switched it off, so their snapshots, trash and store stay listed), else None: the person's own folders are used."""
    knowledge = getattr(framework, "rag_manager", None)
    if in_service(knowledge):
        return knowledge
    if framework is not None and knowledge is None and where(getattr(framework, "config", None)).service:
        return knowledge_base(framework)
    return None


def service_trash(framework: Any) -> Any:
    """The service's own trash of the person (the snapshots deleted in llmcf-store; knowledge_client.ServiceTrash)
    once their data moved there, else None."""
    knowledge = service_knowledge(framework)
    if knowledge is None:
        return None
    from orchestrator.store_service.knowledge_client import ServiceTrash
    return ServiceTrash(knowledge)


def corrections(framework: Any) -> Any:
    """The person's corrections for `framework`: in llmcf-store the service's (knowledge_client.ServiceCorrections,
    the same methods and results, also while the person switched the knowledge base off, so the record stays
    readable), else their own (Core.knowledge_corrections.KnowledgeCorrections)."""
    from orchestrator.store_service.knowledge_client import ServiceCorrections
    knowledge = service_knowledge(framework)
    if knowledge is not None:
        return ServiceCorrections(knowledge)
    from orchestrator.Core.knowledge_corrections import KnowledgeCorrections
    return KnowledgeCorrections.for_framework(framework)


def person_archive(framework: Any, actor: str) -> Any:
    """Ditto's archive for the person's own actions from `actor` ("gui" or "cli"): in the service an archive client
    that carries that channel, else the framework's own archive (None when it has none)."""
    from orchestrator.store_service.archive_client import ServiceArchive
    from orchestrator.store_service.knowledge_client import ServiceKnowledge
    archive = getattr(framework, "ditto_archive", None)
    knowledge = getattr(archive, "knowledge", None)
    if isinstance(archive, ServiceArchive) and isinstance(knowledge, ServiceKnowledge):
        return service_archive(knowledge, actor)
    return archive


__all__ = ["OWN", "SERVICE", "UNKNOWN", "Where", "corrections", "in_service", "knowledge_base", "own_folder", "own_name",
           "person_archive", "service_archive", "service_knowledge", "service_trash", "where"]
