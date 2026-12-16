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

import os
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.store_service import client
from orchestrator.store_service.knowledge import E_KNOWLEDGE, E_MODEL_MISSING, SETTINGS

# A download of the models can take minutes; the service's progress frames keep the call alive (protocol.py).
MODELS_SECONDS = 60.0
# A long change (the framework's own documents, a page with many excerpts): the limit counts from the last frame.
WRITE_SECONDS = 120.0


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
        self.last_error = ""        # as RAGManager.last_error: why the last change was not made
        self.last_released: List[str] = []   # as RAGManager.last_released: the sources the last release removed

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

    def holding(self, holder: str) -> Dict[str, int]:
        return dict(self._request("knowledge.holding", holder=holder).get("holding") or {})

    def untagged(self, holder: str) -> Dict[str, int]:
        return dict(self._request("knowledge.untagged", holder=holder).get("untagged") or {})

    # --- changes (2b): the service applies the knowledge base's rules and records each one ---

    def ingest_document(self, source_name: str, content: str, metadata: Optional[Dict[str, Any]] = None,
                        replace: bool = False, *, outside: bool = True, private: bool = False) -> bool:
        """As RAGManager.ingest_document; the service stores every text from here as outside text (cleaned), so
        `outside` changes nothing. False with last_error when it was not stored."""
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            reply = self._request("knowledge.ingest_document", timeout=WRITE_SECONDS, source=source_name,
                                  content=content, metadata=metadata or {}, replace=replace, private=private)
        except KnowledgeBaseError as e:
            self.last_error = str(e)
            return False
        self.last_error = str(reply.get("problem") or "")
        return bool(reply.get("stored"))

    def ingest_page(self, doc: Any, root_url: str = "", topic: str = "") -> int:
        """As RAGManager.ingest_page: one page the crawler read (page_content, metadata, hidden_removed); the number
        of excerpts stored. Raises KnowledgeBaseError."""
        page = {"content": str(getattr(doc, "page_content", "") or ""),
                "metadata": dict(getattr(doc, "metadata", None) or {}),
                "hidden_removed": getattr(doc, "hidden_removed", None)}
        reply = self._request("knowledge.ingest_page", timeout=WRITE_SECONDS, page=page, root_url=root_url,
                              topic=topic)
        return int(reply.get("count") or 0)

    def ingest_codebase(self, root_path: Any = None, include_code: bool = False,
                        stop: Optional[threading.Event] = None,
                        progress: Optional[Callable[[int, int, str], None]] = None) -> Dict[str, Any]:
        """As RAGManager.ingest_codebase, of the framework the service runs from (it reads its own installation; a
        `root_path` is refused). Setting `stop` ends it after the current file, through `knowledge.stop`."""
        if root_path is not None:
            raise ValueError("the service indexes the framework it runs from, never another folder")
        job = os.urandom(12).hex()

        def on_progress(found: Dict[str, Any]) -> None:
            if progress is not None and found.get("phase") == "index":
                progress(int(found.get("file") or 0), int(found.get("files") or 0), str(found.get("name") or ""))
        done = threading.Event()
        watcher = None
        if stop is not None:
            def watch() -> None:
                while not done.is_set():
                    if stop.wait(0.2):
                        try:
                            self._request("knowledge.stop", job=job)
                        except Exception:  # noqa: BLE001 - the call then runs to its end, as without a stop
                            pass
                        return
            watcher = threading.Thread(target=watch, name="llmcf-store-stop", daemon=True)
            watcher.start()
        try:
            reply = self._request("knowledge.index_docs", timeout=WRITE_SECONDS, on_progress=on_progress,
                                  include_code=include_code, job=job)
        finally:
            done.set()
            if watcher is not None:
                watcher.join(timeout=5)
        return dict(reply.get("result") or {})

    def release_holder(self, holder: str, sources: Optional[Callable[[str], bool]] = None) -> bool:
        """As RAGManager.release_holder with `sources` (the sources it lets go of: the ones of list_sources the
        callable accepts, named to the service). False with last_error when it could not."""
        names = None
        if sources is not None:
            names = sorted({str(s.get("source") or "") for s in self.list_sources()
                            if sources(str(s.get("source") or ""))})
        return self._release("knowledge.release", holder=holder, sources=names)

    def remove_pack_leftovers(self, origin_pack: str, keep_sha256: str) -> bool:
        if not origin_pack or not keep_sha256:
            return False
        return self._release("knowledge.pack_leftovers", holder=origin_pack, keep_sha256=keep_sha256)

    def _release(self, op: str, **fields: Any) -> bool:
        from orchestrator.rag.errors import KnowledgeBaseError
        self.last_released = []
        try:
            reply = self._request(op, timeout=WRITE_SECONDS, **fields)
        except KnowledgeBaseError as e:
            self.last_error = str(e)
            return False
        self.last_released = [str(s) for s in reply.get("removed") or []]
        self.last_error = str(reply.get("problem") or "")
        return bool(reply.get("released"))

    def prepare_models(self, on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> bool:
        """Has the service download (unless offline) and load its models; only after the person's yes, as the
        framework's own prepare_models."""
        reply = self._request("knowledge.models", download=True, timeout=MODELS_SECONDS, on_progress=on_progress)
        return bool(reply.get("ready"))


__all__ = ["MODELS_SECONDS", "ServiceKnowledge", "WRITE_SECONDS", "settings_of"]
