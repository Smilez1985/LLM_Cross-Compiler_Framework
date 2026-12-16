#!/usr/bin/env python3
"""
The person's side of the knowledge base inside the store service (step 2a of the account llmcf; DESIGN, Secrets,
sign-in and accounts, step (2); the service's side is knowledge.py): reading, with the methods RAGManager offers the
framework's parts and the same results, so a caller does not tell the two apart.

Every request carries the knowledge base's settings the person chose (knowledge.SETTINGS, read from the framework's
settings), which the service checks. The service's answer "knowledge" is a KnowledgeBaseError with the service's text,
"model_missing" an EmbeddingModelNotCached; a service that does not answer is the channel's StoreUnavailable or
ChannelError. Until step 2d switches over, no part of the framework uses this yet: the knowledge base stays in the
person's own account.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.store_service import client
from orchestrator.store_service.knowledge import E_KNOWLEDGE, E_MODEL_MISSING, SETTINGS

# A download of the models can take minutes; the service's progress frames keep the call alive (protocol.py).
MODELS_SECONDS = 60.0


def settings_of(config: Any) -> Dict[str, Any]:
    """The knowledge base's settings in `config` (a ConfigManager, a dict or a stand-in with get()); a setting that is
    not set is left out, so the service uses its default."""
    get = getattr(config, "get", None)
    found: Dict[str, Any] = {}
    if not callable(get):
        return found
    for key in SETTINGS:
        try:
            value = get(key, None)
        except Exception:  # noqa: BLE001 - an unreadable setting is one not set
            value = None
        if value is not None:
            found[key] = value
    return found


class ServiceKnowledge:
    """The knowledge base in llmcf-store, for one framework (its settings travel with every request)."""

    def __init__(self, framework: Any = None, *, address: Optional[str] = None,
                 call: Optional[Callable[..., Dict[str, Any]]] = None):
        self.framework = framework
        self.address = address
        self._call = call or client.call

    def _request(self, op: str, *, timeout: Optional[float] = None,
                 on_progress: Optional[Callable[[Dict[str, Any]], None]] = None, **fields: Any) -> Dict[str, Any]:
        from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
        settings = settings_of(getattr(self.framework, "config", None))
        extra: Dict[str, Any] = {"on_progress": on_progress} if on_progress is not None else {}
        if timeout is not None:
            extra["timeout"] = timeout
        try:
            return self._call(op, address=self.address, settings=settings, **extra, **fields)
        except client.StoreRefused as e:
            if e.code == E_MODEL_MISSING:
                raise EmbeddingModelNotCached(str(e)) from None
            if e.code == E_KNOWLEDGE:
                raise KnowledgeBaseError(str(e)) from None
            raise

    def get_status(self) -> Dict[str, Any]:
        return dict(self._request("knowledge.status").get("status") or {})

    def search(self, query: str, limit: int = 3, score_threshold: Optional[float] = None, strict: bool = False,
               rerank: Optional[bool] = None) -> List[Any]:
        from orchestrator.Core.rag_manager import SearchResult
        reply = self._request("knowledge.search", query=query, limit=limit, score_threshold=score_threshold,
                              strict=strict, rerank=rerank)
        return [SearchResult(score=float(hit.get("score") or 0.0), content=str(hit.get("content") or ""),
                             source=str(hit.get("source") or ""), metadata=dict(hit.get("metadata") or {}))
                for hit in reply.get("hits") or []]

    def list_sources(self) -> List[Dict[str, Any]]:
        return list(self._request("knowledge.sources").get("sources") or [])

    def read_source(self, source: str, start: int = 0, count: int = 5) -> Tuple[List[Dict[str, Any]], int]:
        reply = self._request("knowledge.read_source", source=source, start=start, count=count)
        return list(reply.get("chunks") or []), int(reply.get("total") or 0)

    def list_snapshots(self) -> List[str]:
        return [str(name) for name in self._request("knowledge.snapshots").get("snapshots") or []]

    def chunk_count(self) -> int:
        return int(self._request("knowledge.count").get("count") or 0)

    def embedding_download(self) -> Tuple[Optional[bool], float]:
        reply = self._request("knowledge.models", download=False)
        needed = reply.get("needed")
        return (needed if isinstance(needed, bool) else None), float(reply.get("gb") or 0.0)

    def prepare_models(self, on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> bool:
        """Has the service download (unless offline) and load its models; only after the person's yes, as the
        framework's own prepare_models."""
        reply = self._request("knowledge.models", download=True, timeout=MODELS_SECONDS, on_progress=on_progress)
        return bool(reply.get("ready"))


__all__ = ["MODELS_SECONDS", "ServiceKnowledge", "settings_of"]
