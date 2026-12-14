#!/usr/bin/env python3
"""
The search by words of the Markdown vault (DESIGN, The knowledge base's storage: the store, the person's choice).

A person who keeps the knowledge base and Ditto's archive in the vault wants neither Qdrant nor the embedding models.
The vault therefore searches by words only: BM25 over the stored texts, with the identifier expansion the keyword
vector of Qdrant Edge uses too (embeddings.expand_identifiers: -DGGML_CUDA=ON is also found as GGML_CUDA, GGML and
CUDA). Nothing is downloaded and no model is loaded.

The two classes here take the place of the embedding models where RAGManager and Ditto's archive call them, so their
code stays the one path for both stores:

- `NoDenseEmbedder`: the "dense model" of the vault. Its vectors are empty (dimension 0); it counts tokens the way the
  chunking needs them (an estimate by characters, embeddings.approx_tokens).
- `WordEmbedder`: the "keyword model" of the vault. A text becomes its words (lower case, at least two characters or a
  digit), each as a stable number (CRC-32) with how often it occurs; a query has each word once. The vault store
  (rag/vault_store.py) scores them with BM25 over every stored text.
"""

import math
import re
import zlib
from collections import Counter
from typing import Dict, List, Sequence

from orchestrator.rag.embeddings import SparseVec, approx_tokens, expand_identifiers

DENSE_MODEL = "llmcf-words"     # the model id the vault's collections name: no model, the words alone
SPARSE_MODEL = "llmcf-words-bm25"
# BM25's usual parameters (Robertson and Zaragoza; Lucene's defaults): term saturation and length normalisation.
BM25_K1 = 1.2
BM25_B = 0.75
_TERM = re.compile(r"\w+", re.UNICODE)


def words(text: str) -> List[str]:
    """The words of `text` for the search: its words and the split forms of its identifiers, in lower case; a word of
    one letter is left out (a single digit stays: the 2 of RK3588 v2)."""
    return [w for w in (m.group().lower() for m in _TERM.finditer(expand_identifiers(text or "")))
            if len(w) > 1 or w.isdigit()]


def term_id(word: str) -> int:
    """The stable number of a word (the same in every process and on every system)."""
    return zlib.crc32(word.encode("utf-8")) & 0x7FFFFFFF


def term_counts(text: str) -> Dict[int, int]:
    """{word number: how often it occurs} of a text."""
    return dict(Counter(term_id(w) for w in words(text)))


class NoDenseEmbedder:
    """The vault's place of the embedding model: no vector (dimension 0), tokens counted by characters."""

    model_id = DENSE_MODEL
    dim = 0

    def embed_passages(self, texts: Sequence[str]) -> List[List[float]]:
        return [[] for _ in texts]

    def embed_query(self, text: str) -> List[float]:
        return []

    def count_tokens(self, text: str) -> int:
        return approx_tokens(text)

    def prepare(self) -> None:
        """Nothing to load."""

    def release(self) -> bool:
        return False

    def cached(self) -> bool:
        return True

    @property
    def size_gb(self) -> float:
        return 0.0


class WordEmbedder:
    """The vault's place of the keyword model: a text's words with their counts, a query's words once each."""

    model_id = SPARSE_MODEL

    def embed_passages(self, texts: Sequence[str]) -> List[SparseVec]:
        out = []
        for text in texts:
            counts = term_counts(text)
            ids = sorted(counts)
            out.append(SparseVec(indices=ids, values=[float(counts[i]) for i in ids]))
        return out

    def embed_query(self, text: str) -> SparseVec:
        ids = sorted(set(term_id(w) for w in words(text)))
        return SparseVec(indices=ids, values=[1.0] * len(ids))

    def prepare(self) -> None:
        """Nothing to load."""

    def release(self) -> bool:
        return False

    def cached(self) -> bool:
        return True

    @property
    def size_gb(self) -> float:
        return 0.0


class Bm25Index:
    """BM25 over a changing set of texts: each text's word counts and length, and how many texts hold each word.
    `score` ranks the texts that hold at least one word of the query."""

    def __init__(self) -> None:
        self._terms: Dict[str, Dict[int, int]] = {}
        self._length: Dict[str, int] = {}
        self._df: Counter = Counter()
        self._postings: Dict[int, set] = {}
        self._total = 0

    def __len__(self) -> int:
        return len(self._terms)

    def put(self, key: str, counts: Dict[int, int]) -> None:
        self.remove(key)
        self._terms[key] = counts
        length = sum(counts.values())
        self._length[key] = length
        self._total += length
        for term in counts:
            self._df[term] += 1
            self._postings.setdefault(term, set()).add(key)

    def remove(self, key: str) -> None:
        old = self._terms.pop(key, None)
        if old is None:
            return
        self._total -= self._length.pop(key, 0)
        for term in old:
            self._df[term] -= 1
            holders = self._postings.get(term)
            if holders is not None:
                holders.discard(key)
                if not holders:
                    del self._postings[term]
            if self._df[term] <= 0:
                del self._df[term]

    def clear(self) -> None:
        self.__init__()

    def score(self, query: Sequence[int], allowed=None) -> List[tuple]:
        """[(key, score)] best first, for the texts that hold a word of `query` (and that `allowed` accepts)."""
        count = len(self._terms)
        if not count or not query:
            return []
        average = (self._total / count) or 1.0
        scores: Dict[str, float] = {}
        for term in set(query):
            holders = self._postings.get(term)
            if not holders:
                continue
            df = self._df[term]
            idf = math.log(1 + (count - df + 0.5) / (df + 0.5))
            for key in holders:
                if allowed is not None and not allowed(key):
                    continue
                tf = self._terms[key].get(term, 0)
                norm = tf + BM25_K1 * (1 - BM25_B + BM25_B * self._length[key] / average)
                scores[key] = scores.get(key, 0.0) + idf * tf * (BM25_K1 + 1) / norm
        return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


__all__ = ["BM25_B", "BM25_K1", "Bm25Index", "DENSE_MODEL", "NoDenseEmbedder", "SPARSE_MODEL", "WordEmbedder",
           "term_counts", "term_id", "words"]
