#!/usr/bin/env python3
"""
What every reader of the knowledge base shares, below the manager (Core/rag_manager.py gives both names on): where an
excerpt came from, and reading without ever downloading a model.
"""

import contextlib
import threading
from typing import Any, Dict, Generator

from orchestrator.rag.private import is_private
from orchestrator.schemas.knowledge_kinds import SourceKind

_LOCAL = threading.local()


@contextlib.contextmanager
def local_models_only() -> Generator[None, None, None]:
    """Within this block (in this thread) the knowledge base never downloads a model: an embedding or reranking model
    that is not on this computer yet fails with EmbeddingModelNotCached instead. AI tool calls read the knowledge base
    this way, so a search stays read-only and closed-world and never starts a download of about a gigabyte."""
    depth = getattr(_LOCAL, "depth", 0)
    _LOCAL.depth = depth + 1
    try:
        yield
    finally:
        _LOCAL.depth = depth


def models_local_only() -> bool:
    return getattr(_LOCAL, "depth", 0) > 0


def source_kind(payload: Dict[str, Any]) -> SourceKind:
    """Where a chunk came from: an installed knowledge pack, the framework's own code and documentation, a crawled
    web page or PDF, or something else (an evaluation corpus)."""
    if is_private(payload):   # first: nothing a label or a pack's metadata says hides a private page
        return "private"
    if payload.get("origin_pack"):
        return "pack"
    source = str(payload.get("source") or "")
    if payload.get("type") == "internal_code" or source.startswith("code:"):
        return "docs"
    if str(payload.get("content_type") or "").lower() in ("html", "pdf") or source.startswith(("http://", "https://")):
        return "web"
    return "other"


__all__ = ["local_models_only", "models_local_only", "source_kind"]
