#!/usr/bin/env python3
"""
The switch of part (2d) of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts, step (2d); decision
rounds 153, 155 and 156): once the person's data moved into the store service llmcf-store (move.py), every part of the
framework (GUI, CLI, MCP server, Ditto) uses the knowledge base, Ditto's archive, the corrections and the snapshots'
trash in the service, through its clients (knowledge_client.ServiceKnowledge, archive_client.ServiceArchive,
knowledge_client.ServiceCorrections and ServiceTrash), which have the methods and results of the framework's own
objects. Before the move, and wherever the service does not exist, everything stays in the person's own account.

Where it is decided (`where`, from facts only: the move's marker in the person's folder at the service) is
store_service/marker.py, which imports nothing of the Core.

The person's own actions on Ditto's archive carry the channel they come from (`actor` "gui" or "cli"), which the
service checks; `person_archive` gives each call site the archive for its channel, while the framework's own archive
(Ditto, the archive's recorder, the tools of AI apps) carries none.
"""

from typing import Any

from orchestrator.store_service.marker import OWN, SERVICE, UNKNOWN, Where, own_folder, own_name, where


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
