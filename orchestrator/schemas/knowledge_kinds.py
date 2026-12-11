#!/usr/bin/env python3
"""
Where a source of the knowledge base comes from and how far it is trusted, as types.

One place for both, so the knowledge base's rule (Core/rag_manager.source_kind), the sources list
(Core/knowledge_sources.KINDS) and the AI tools' answers (tools/tools_knowledge.py: trust_of and the hits' schemas)
name exactly the same values (DESIGN round 140). It imports nothing but typing, so it stays in the bottom layer the
schemas belong to.
"""

from typing import Literal

# an installed knowledge pack, the framework's own code and documentation, a crawled web page or PDF, the person's
# private copy of a page, or something else (an evaluation corpus)
SourceKind = Literal["web", "pack", "docs", "private", "other"]
# the framework's documents, a crawled page, a pack by its trust level, the person's private copy, or not known
Trust = Literal["framework", "crawled", "verified", "community", "local", "private", "unknown"]

__all__ = ["SourceKind", "Trust"]
