#!/usr/bin/env python3
"""
Ditto's archive inside the store service `llmcf-store`, part (2c) of step 2 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts, step (2); decision round 149).

The archive is Core/ditto_archive.DittoArchive over the person's knowledge base in the service (knowledge.py): its own
collection (alias `ditto_archive`) in the person's storage there, with the service's embedding models, the person's
level `ditto_archive_security` from the request's settings, and the source table and the project manifest of the
installation the service runs from. Every rule of the archive (the key, the three grounds, the cleaners, nothing
private, the independent sources, the manufacturer as the one source of truth) is DittoArchive's own, checked in the
service, so no program of the person's account can put an entry in past them.

Requests (each answers for the caller only; KnowledgeHost routes them, with the knowledge base's failures):

- `archive.overview`: DittoArchive.overview, {overview: {entries, confirmed, copies, level, needed, dropped,
  last_drop}} (dropped and last_drop count the offers the service dropped since it started).
- `archive.entries` {status, kind, start, count}: the entries (kind "entry"), the copies ("copy") or both (""), newest
  first, narrowed to a status ("confirmed", "unconfirmed" or "" for both); at most ENTRIES_PART from `start`,
  {entries, total}.
- `archive.get` {id}: {entry}, None when no entry or copy has the id.
- `archive.read_keys` {keys}: the stored entries of at most MAX_KEYS keys (one read by their ids, no embedding),
  {entries}.
- `archive.resolve_id` {text}: the id a whole id or its beginning (six characters or more) names, {id}; the error
  `archive` when none or several do.
- `archive.copies` {key}: the copies kept of the key, newest first, {entries}.
- `archive.search` {query, limit, confirmed_only}: the hybrid search over the entries (never a copy),
  {hits: [{entry, score}]}.

Changes (each recorded in the person's record of changes, knowledge.AUDIT_FILE, with the caller and the outcome; the
sentence only by its length and sha256):

- `archive.record` {key, text, ground, evidence, value_type, value, origin, passages}: Ditto's offer
  (DittoArchive.record: checked, then created, merged, replaced, contested or dropped with its reason),
  {result: {outcome, reason, entry}}. An archive that cannot be opened is the outcome `unavailable`, never an error, as
  DittoArchive.record answers it.

An entry travels as ArchiveEntry.model_dump(mode="json"); the person's process reads it back with ArchiveEntry's own
checks (archive_client.py). The failure `archive` is DittoArchive's ArchiveError with its own text.
"""

import math
from typing import Any, Callable, Dict, List, Tuple

from orchestrator.store_service.knowledge import (MAX_LIMIT, MAX_SOURCE, BadRequest, _fingerprint, _flag,
                                                  _number, _text)

READ_OPS = ("archive.overview", "archive.entries", "archive.get", "archive.read_keys", "archive.resolve_id",
            "archive.copies", "archive.search")
WRITE_OPS = ("archive.record",)
OPS = READ_OPS + WRITE_OPS
# Entries one `archive.entries` answers: even the largest entries the schema allows stay inside one long message.
ENTRIES_PART = 200
MAX_KEYS = 200
STATUSES = ("", "confirmed", "unconfirmed")
KINDS = ("", "entry", "copy")
# What an offer's fields may be before DittoArchive.check looks at them (its own limits are tighter).
MAX_KEY = 300
MAX_EVIDENCE = 100
MAX_WORD = 32


def entry_fields(entry: Any) -> Dict[str, Any]:
    """An ArchiveEntry as JSON carries it."""
    return entry.model_dump(mode="json")


def _id(request: Dict[str, Any], key: str = "id") -> str:
    return _text(request, key, limit=100)


def _choice(request: Dict[str, Any], key: str, allowed: Tuple[str, ...], default: str) -> str:
    value = request.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str) or value not in allowed:
        raise BadRequest(f"{key} is one of {', '.join(repr(a) for a in allowed)}")
    return value


def _texts(request: Dict[str, Any], key: str, most: int, limit: int) -> List[str]:
    value = request.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > most or not all(isinstance(v, str) and len(v) <= limit
                                                                     for v in value):
        raise BadRequest(f"{key} must be a list of at most {most} texts of at most {limit} characters")
    return list(value)


def serve(op: str, archive: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    """The archive's reading requests (module text)."""
    if op == "archive.overview":
        from orchestrator.store_service.knowledge import plain
        return {"overview": plain(archive.overview())}
    if op == "archive.entries":
        status = _choice(request, "status", STATUSES, "")
        kind = _choice(request, "kind", KINDS, "entry")
        start = _number(request, "start", 0, 0, 10_000_000)
        count = _number(request, "count", ENTRIES_PART, 1, ENTRIES_PART)
        found = archive.entries(status=status, kind=kind)
        return {"entries": [entry_fields(e) for e in found[start:start + count]], "total": len(found)}
    if op == "archive.get":
        entry = archive.get(_id(request))
        return {"entry": entry_fields(entry) if entry is not None else None}
    if op == "archive.read_keys":
        keys = _texts(request, "keys", MAX_KEYS, MAX_KEY)
        return {"entries": [entry_fields(e) for e in archive.read_keys(keys)]}
    if op == "archive.resolve_id":
        return {"id": str(archive.resolve_id(_text(request, "text", limit=100)))}
    if op == "archive.copies":
        return {"entries": [entry_fields(e) for e in archive.copies(_text(request, "key", limit=MAX_KEY))]}
    if op == "archive.search":
        hits = archive.search(_text(request, "query"), limit=_number(request, "limit", 5, 1, MAX_LIMIT),
                              confirmed_only=bool(_flag(request, "confirmed_only")))
        return {"hits": [{"entry": entry_fields(h.entry),
                          "score": float(h.score) if math.isfinite(float(h.score)) else 0.0} for h in hits]}
    raise BadRequest(f"the archive knows no request {op[:40]!r}")


def candidate(request: Dict[str, Any]) -> Any:
    """The offer's fields, of the types and sizes the service takes; DittoArchive.check decides the rest."""
    from orchestrator.Core.ditto_archive import Candidate
    passages = request.get("passages")
    passages = {} if passages is None else passages
    if not isinstance(passages, dict) or len(passages) > MAX_EVIDENCE or not all(
            isinstance(a, str) and len(a) <= MAX_SOURCE and isinstance(f, str) and len(f) <= 128
            for a, f in passages.items()):
        raise BadRequest(f"passages must name at most {MAX_EVIDENCE} evidence addresses with their fingerprints")
    origin = request.get("origin")
    return Candidate(key=_text(request, "key", limit=MAX_KEY), text=_text(request, "text", empty=True),
                     ground=_text(request, "ground", limit=MAX_WORD, empty=True),
                     evidence=_texts(request, "evidence", MAX_EVIDENCE, MAX_SOURCE),
                     value_type=_text(request, "value_type", limit=MAX_WORD, empty=True),
                     value=_text(request, "value", empty=True),
                     origin="tool" if origin is None else _text(request, "origin", limit=MAX_WORD),
                     passages=dict(passages))


def prepare(archive: Any, op: str, request: Dict[str, Any]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    """A change of the archive, checked before anything is changed: (what the record says, the change). The record
    keeps the key only when it is one (a key holds no private data), the sentence only by its length and sha256."""
    from orchestrator.schemas.archive import valid_key
    if op != "archive.record":
        raise BadRequest(f"the archive knows no request {op[:40]!r}")
    offer = candidate(request)
    arguments = {"key": offer.key if valid_key(offer.key) else "(not a key)", "ground": offer.ground,
                 "origin": offer.origin, "value_type": offer.value_type, "evidence": len(offer.evidence),
                 **_fingerprint(offer.text)}

    def record() -> Dict[str, Any]:
        result = archive.record(offer)
        reason = str(result.reason or "")
        reply: Dict[str, Any] = {"result": {"outcome": result.outcome, "reason": reason,
                                            "entry": entry_fields(result.entry) if result.entry is not None else None}}
        if result.outcome == "unavailable":
            reply["problem"] = reason or "the archive cannot be opened"
        else:
            reply["note"] = f"{result.outcome}: {reason}" if reason else result.outcome
        return reply
    return arguments, record


__all__ = ["ENTRIES_PART", "KINDS", "MAX_KEYS", "OPS", "READ_OPS", "STATUSES", "WRITE_OPS", "candidate", "entry_fields",
           "prepare", "serve"]
