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
- `archive.export_check`: whether the archive may be exported as Markdown, {refusal} ("" when it may; with the
  Markdown vault the archive is Markdown already). The export itself is written by the person's process from the
  entries it reads in parts (`archive.entries`), with the framework's one Markdown writer (Core/archive_markdown), so
  the service never writes into a folder of the person's, and the person's folder in the service is never read
  directly.
- `archive.file_look` {data, own_key}: a file of an archive (its bytes, base64), checked in the service, which knows
  the person's own key itself, and what each of its entries would do, {look}: archive_import.FileLook.

Changes (each recorded in the person's record of changes, knowledge.AUDIT_FILE, with the caller and the outcome; the
sentence only by its length and sha256):

- `archive.record` {key, text, ground, evidence, value_type, value, origin, passages}: Ditto's offer
  (DittoArchive.record: checked, then created, merged, replaced, contested or dropped with its reason),
  {result: {outcome, reason, entry}}. An archive that cannot be opened is the outcome `unavailable`, never an error, as
  DittoArchive.record answers it. Once the person's records moved into the service, an offer with the ground
  `tested` is dropped unless the service's own build records teach exactly it (run_store.unproved).

- `archive.describe` {key, value_type, value, about, text, words, quote, page, scope, state}: what a page says about
  a variant of an entry (DittoArchive.describe: its reason, what it applies to, its state), {result} as for
  `archive.record`, with the outcome `described`. A fact with a build's label for its page is dropped the same way
  unless the service's own record of that build shows it.

The person's own actions (only actor `gui` or `cli`, the person's own channels, utils/actors.py; anything else is the
error `not_person`, recorded as refused). Each one is written to the record of changes before anything changes (the
error `no_audit` when it cannot be, and nothing changes), and its outcome after:

- `archive.confirm` {id, actor} / `archive.unconfirm` {id, actor}: the person confirms an entry or takes the
  confirmation back, {entry}.
- `archive.delete` {id, actor}: the person deletes an entry or a copy, {deleted} (false when it was not there).
- `archive.variant` {id, value, action, actor}: the person confirms a variant of an entry (`confirm`), takes that back
  (`unconfirm`) or removes the variant (`delete`), {entry}.
- `archive.snapshot` {actor}: a snapshot of the whole archive in the person's snapshot folder in the service, {name}.
- `archive.snapshot_restore` {name, actor}: the archive as its snapshot `name` holds it, after a snapshot of what it
  holds now, {restored}: archive_snapshots.ArchiveRestored. Both answer `snapshot_no_room` when a snapshot does not fit.
- `archive.file_take` {data, own_key, actor}: the entries of a file taken in, after a snapshot, {look, backup}.
- `archive.file_remove` {name, actor}: what the file `name` of another computer brought, removed after a snapshot,
  {removed}: archive_import.FileRemoved.
- `archive.undo` {key, actor}: the newest replacement of the key is undone (the person's confirmed text comes back,
  the newer one becomes the copy), {entry}.
- `archive.accept_expert` {id, sources, value, text, actor}: the person accepts the expert's verdict on an entry
  (DittoArchive.accept_expert: the same value merges the expert's public sources, another value with its sentence
  replaces the entry, the old one kept as a copy when the person had confirmed it), {entry}.

DittoArchive.restore (an entry put back as it was) has no request: only the undo of an archive correction uses it, and
the service's own record of corrections does that itself.

An entry travels as ArchiveEntry.model_dump(mode="json"); the person's process reads it back with ArchiveEntry's own
checks (archive_client.py). The failure `archive` is DittoArchive's ArchiveError with its own text.
"""

import base64
import binascii
import dataclasses
import hashlib
import math
import re
from typing import Any, Callable, Dict, List, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.knowledge import (MAX_LIMIT, MAX_SOURCE, BadRequest, _fingerprint, _flag,
                                                  _number, _text)

READ_OPS = ("archive.overview", "archive.entries", "archive.get", "archive.read_keys", "archive.resolve_id",
            "archive.copies", "archive.search", "archive.export_check", "archive.snapshot_look", "archive.file_look")
PERSON_OPS = ("archive.confirm", "archive.unconfirm", "archive.delete", "archive.undo", "archive.accept_expert",
              "archive.variant", "archive.snapshot", "archive.snapshot_restore", "archive.file_take",
              "archive.file_remove")
OFFER_OPS = ("archive.record", "archive.describe")
WRITE_OPS = OFFER_OPS + PERSON_OPS
OPS = READ_OPS + WRITE_OPS
# Entries one `archive.entries` answers: even the largest entries the schema allows stay inside one long message.
ENTRIES_PART = 200
MAX_KEYS = 200
STATUSES = ("", "confirmed", "unconfirmed")
KINDS = ("", "entry", "copy")
VARIANT_ACTIONS = ("confirm", "unconfirm", "delete")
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


def _file(request: Dict[str, Any]) -> bytes:
    """The bytes of a file of an archive (archive_file.MAX_FILE at most)."""
    from orchestrator.Core.archive_file import MAX_FILE
    raw = request.get("data")
    if not isinstance(raw, str) or len(raw) > MAX_FILE // 3 * 4 + 8:
        raise BadRequest(f"data must be a file of at most {MAX_FILE} bytes, base64")
    try:
        return base64.b64decode(raw, validate=True)
    except (ValueError, binascii.Error):
        raise BadRequest("data must be base64") from None


def _own_key(request: Dict[str, Any]) -> Any:
    """The public half of the person's signing key as their process names it (hex, "" for none): it counts only while
    the service's vault holds no key, because the person's vault has not moved here (DittoArchive.look_at_file)."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    raw = request.get("own_key") or ""
    if not raw:
        return None
    if not isinstance(raw, str) or not re.fullmatch(r"[0-9a-f]{64}", raw):
        raise BadRequest("own_key must be a public key, 64 hex digits")
    return Ed25519PublicKey.from_public_bytes(bytes.fromhex(raw))


def look_fields(look: Any) -> Dict[str, Any]:
    """A FileLook as JSON carries it; each reason with its sentence's key, so a window words it in its own language."""
    return {**{f.name: getattr(look, f.name) for f in dataclasses.fields(look)},
            "steps": [{"key": s.key, "text": s.text, "action": s.action, "confirmed": s.confirmed,
                       **protocol.why(s.why, "why")} for s in look.steps]}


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
    if op == "archive.export_check":
        return protocol.why(archive.export_refusal(), "refusal")
    if op == "archive.snapshot_look":
        return {"look": dataclasses.asdict(archive.look_at_snapshot(_text(request, "name", limit=200)))}
    if op == "archive.file_look":
        return {"look": look_fields(archive.look_at_file(_file(request), _own_key(request)))}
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


def fact(request: Dict[str, Any]) -> Any:
    """What a page says about a variant, of the types and sizes the service takes; DittoArchive.describe decides the
    rest."""
    from orchestrator.Core.archive_variants import FactOffer
    return FactOffer(key=_text(request, "key", limit=MAX_KEY),
                     value_type=_text(request, "value_type", limit=MAX_WORD),
                     value=_text(request, "value"), about=_text(request, "about", limit=MAX_WORD),
                     text=_text(request, "text"), words=_text(request, "words", empty=True),
                     quote=_text(request, "quote", empty=True), address=_text(request, "page", limit=MAX_SOURCE),
                     scope=_text(request, "scope", limit=MAX_WORD, empty=True),
                     state=_text(request, "state", limit=MAX_WORD, empty=True))


def _result(result: Any) -> Dict[str, Any]:
    """What an offer ended with, as the answer and the record of changes carry it."""
    reason = str(result.reason or "")
    reply: Dict[str, Any] = {"result": {"outcome": result.outcome, "reason": reason,
                                        "entry": entry_fields(result.entry) if result.entry is not None else None}}
    if result.outcome == "unavailable":
        reply["problem"] = reason or "the archive cannot be opened"
    else:
        reply["note"] = f"{result.outcome}: {reason}" if reason else result.outcome
    return reply


def prepare(archive: Any, op: str, request: Dict[str, Any],
            before: Callable[[Dict[str, Any]], None],
            unproved: Callable[[Any], str] = lambda _offer: "") -> Tuple[Dict[str, Any],
                                                                        Callable[[], Dict[str, Any]]]:
    """A change of the archive, checked before anything is changed: (what the record says, the change). The record
    keeps the key only when it is one (a key holds no private data), a sentence only by its length and sha256.
    `before(arguments)` writes a person's action to the record of changes before it changes anything (it raises when
    it cannot). `unproved(offer)` says why the service's own build records do not hold what an offer claims, "" when
    nothing speaks against it (run_store.unproved)."""
    from orchestrator.schemas.archive import valid_key
    if op in PERSON_OPS:
        return _person_action(archive, op, request, before)
    if op == "archive.describe":
        found = fact(request)
        described = {"key": found.key if valid_key(found.key) else "(not a key)", "about": found.about,
                     "value_type": found.value_type, **_fingerprint(found.text)}

        def describe() -> Dict[str, Any]:
            reason = unproved(found)
            if reason:
                return {"result": {"outcome": "dropped", "reason": reason, "entry": None}, "note": f"dropped: {reason}"}
            return _result(archive.describe(found))
        return described, describe
    if op != "archive.record":
        raise BadRequest(f"the archive knows no request {op[:40]!r}")
    offer = candidate(request)
    arguments = {"key": offer.key if valid_key(offer.key) else "(not a key)", "ground": offer.ground,
                 "origin": offer.origin, "value_type": offer.value_type, "evidence": len(offer.evidence),
                 **_fingerprint(offer.text)}

    def record() -> Dict[str, Any]:
        reason = unproved(offer)
        if reason:
            return {"result": {"outcome": "dropped", "reason": reason, "entry": None}, "note": f"dropped: {reason}"}
        return _result(archive.record(offer))
    return arguments, record


def _person_action(archive: Any, op: str, request: Dict[str, Any],
                   before: Callable[[Dict[str, Any]], None]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    """One of the person's own actions (module text): its fields checked first, then, when it runs, the actor (a
    refusal is recorded too), the record written before anything changes, and the action."""
    from orchestrator.Core.archive_import import ACTIONS
    from orchestrator.schemas.archive import FILE_PATTERN, valid_key
    from orchestrator.utils.actors import require_person
    actor = _text(request, "actor", limit=MAX_WORD, empty=True)
    arguments: Dict[str, Any] = {"actor": actor}
    if op == "archive.undo":
        key = _text(request, "key", limit=MAX_KEY)
        arguments["key"] = key if valid_key(key) else "(not a key)"

        def act() -> Dict[str, Any]:
            return {"entry": entry_fields(archive.undo(key))}
    elif op == "archive.snapshot":
        def act() -> Dict[str, Any]:
            made = str(archive.create_snapshot())
            return {"name": made, "note": made}
    elif op == "archive.snapshot_restore":
        name = _text(request, "name", limit=200)
        arguments["name"] = name

        def act() -> Dict[str, Any]:
            done = archive.restore_snapshot(name)
            return {"restored": dataclasses.asdict(done), "note": f"backup {done.backup or 'not needed'}"}
    elif op == "archive.file_take":
        data, own = _file(request), _own_key(request)
        arguments.update({"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

        def act() -> Dict[str, Any]:
            done = archive.take_file(data, own)
            counts = ", ".join(f"{done.look.count(a)} {a}" for a in ACTIONS if done.look.count(a))
            return {"look": look_fields(done.look), "backup": done.backup,
                    "note": f"{done.look.name} ({done.look.signature}): {counts}; backup {done.backup or 'not needed'}"}
    elif op == "archive.file_remove":
        name = _text(request, "name", limit=100)
        arguments["name"] = name if re.match(FILE_PATTERN, name) else "(not a file's name)"

        def act() -> Dict[str, Any]:
            done = archive.forget_file(name)
            return {"removed": dataclasses.asdict(done), "note": f"{done.removed} removed, {done.changed} changed; "
                                                                 f"backup {done.backup}"}
    else:
        entry = _id(request)
        arguments["id"] = entry
        if op == "archive.confirm":
            def act() -> Dict[str, Any]:
                return {"entry": entry_fields(archive.confirm(entry))}
        elif op == "archive.unconfirm":
            def act() -> Dict[str, Any]:
                return {"entry": entry_fields(archive.unconfirm(entry))}
        elif op == "archive.delete":
            def act() -> Dict[str, Any]:
                deleted = bool(archive.delete(entry))
                return {"deleted": deleted, "note": "deleted" if deleted else "it was not there"}
        elif op == "archive.variant":
            chosen = _text(request, "value")
            action = _choice(request, "action", VARIANT_ACTIONS, "")
            arguments.update({"action": action, **_fingerprint(chosen)})
            change = {"confirm": archive.confirm_variant, "unconfirm": archive.unconfirm_variant,
                      "delete": archive.delete_variant}.get(action)
            if change is None:
                raise BadRequest(f"action is one of {', '.join(VARIANT_ACTIONS)}")

            def act() -> Dict[str, Any]:
                return {"entry": entry_fields(change(entry, chosen))}
        else:
            sources = _texts(request, "sources", MAX_EVIDENCE, MAX_SOURCE)
            value = _text(request, "value", empty=True) or None
            text = _text(request, "text", empty=True) or None
            arguments.update({"sources": len(sources), "value": value is not None,
                              **({"sentence": _fingerprint(text)} if text else {})})

            def act() -> Dict[str, Any]:
                return {"entry": entry_fields(archive.accept_expert(entry, sources, value, text))}
    what = {"archive.confirm": "Confirming an archive entry", "archive.unconfirm": "Taking a confirmation back",
            "archive.delete": "Deleting an archive entry", "archive.undo": "Undoing a replacement in the archive",
            "archive.accept_expert": "Accepting the expert's verdict",
            "archive.snapshot": "Making a snapshot of the archive",
            "archive.snapshot_restore": "Restoring a snapshot of the archive",
            "archive.file_take": "Taking a file into the archive",
            "archive.file_remove": "Removing what a file brought into the archive",
            "archive.variant": "Changing a variant in the archive"}[op]

    def run() -> Dict[str, Any]:
        require_person(actor, what)
        before(arguments)
        return act()
    return arguments, run


__all__ = ["ENTRIES_PART", "KINDS", "MAX_KEYS", "OFFER_OPS", "OPS", "PERSON_OPS", "READ_OPS", "STATUSES",
           "VARIANT_ACTIONS", "WRITE_OPS", "candidate", "entry_fields", "fact", "look_fields", "prepare", "serve"]
