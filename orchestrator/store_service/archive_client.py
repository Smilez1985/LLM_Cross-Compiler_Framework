#!/usr/bin/env python3
"""
The person's side of Ditto's archive inside the store service (part (2c) of step 2 of the account llmcf; DESIGN,
Secrets, sign-in and accounts, step (2); the service's side is archive.py): the methods of Core/ditto_archive.
DittoArchive with the same results (ArchiveEntry, RecordResult, SearchHit), so a caller does not tell the two apart.

Every request goes through the knowledge base's client (knowledge_client.ServiceKnowledge), so it carries the person's
settings, the level `ditto_archive_security` among them, and its failures are the knowledge base's: "archive" is
ArchiveError, "knowledge" KnowledgeBaseError, "model_missing" EmbeddingModelNotCached. As DittoArchive.record does,
record never raises for an archive that cannot be reached or opened: its outcome is "unavailable".

The person's own actions (confirm, unconfirm, delete, undo, accept_expert) carry the channel this process is for the
person (`actor`: "gui" or "cli", given when the client is made); the service carries them out only for the person (else
PermissionError, as the answer "not_person") and writes each to the person's record of changes first (else
RuntimeError, as the answer "no_audit"; nothing changed). DittoArchive.restore has no counterpart here: only the undo
of an archive correction uses it, which the service does itself.

Each entry the service answers is read back with ArchiveEntry's own checks; an answer the framework cannot read is a
KnowledgeBaseError, never a half-read entry. Once the person's data moved into the service, the framework's archive
is this one (store_service/switch_over.py; the person's own actions through switch_over.person_archive).
"""

import dataclasses
from typing import Any, Dict, List, Optional

from orchestrator.store_service import client, protocol
from orchestrator.store_service.archive import ENTRIES_PART, MAX_EVIDENCE, MAX_KEYS
from orchestrator.store_service.knowledge_client import WRITE_SECONDS, ServiceKnowledge


def _entry(raw: Any) -> Any:
    """An entry the service answered, read with ArchiveEntry's checks (KnowledgeBaseError when it cannot be read)."""
    from pydantic import ValidationError

    from orchestrator.rag.errors import KnowledgeBaseError
    from orchestrator.schemas.archive import ArchiveEntry
    if not isinstance(raw, dict):
        raise KnowledgeBaseError("The store service answered an archive entry the framework cannot read.")
    try:
        return ArchiveEntry.model_validate(raw)
    except ValidationError:
        raise KnowledgeBaseError("The store service answered an archive entry the framework cannot read.") from None


def _entries(raw: Any) -> List[Any]:
    return [_entry(item) for item in (raw if isinstance(raw, list) else [])]


class ServiceArchive:
    """Ditto's archive in llmcf-store, for the framework of `knowledge` (module text); `actor` is the person's channel
    this process is ("gui" or "cli"; "" where the person's actions are not offered, as in Ditto's tools)."""

    def __init__(self, knowledge: ServiceKnowledge, actor: str = ""):
        self.knowledge = knowledge
        self.actor = str(actor or "")
        self._table: Optional[Dict[str, Any]] = None

    @property
    def config(self) -> Any:
        return getattr(self.knowledge.framework, "config", None)

    @property
    def table(self) -> Dict[str, Any]:
        """The table of the vendors' own sources (utils/archive_sources), as DittoArchive.table: read from the
        framework's installation, the same file the service reads; for the checks a caller makes before it offers."""
        if self._table is None:
            from orchestrator.utils import archive_sources
            self._table = archive_sources.load_table()
        return self._table

    def _request(self, op: str, **fields: Any) -> Dict[str, Any]:
        """One request of the archive; as DittoArchive, the archive cannot be opened while the person switched the
        knowledge base off (KnowledgeBaseError, the outcome "unavailable" for an offer)."""
        if self.knowledge.switched_off():
            from orchestrator.rag.errors import KnowledgeBaseError
            raise KnowledgeBaseError("The knowledge base is switched off (setting enable_rag_knowledge), so the "
                                     "archive cannot be opened.")
        return self.knowledge._request(op, **fields)

    # --- settings ----------------------------------------------------------------------------------------------

    def level(self) -> str:
        """The person's level, as the service reads it from the request's settings (mid when unset)."""
        from orchestrator.schemas.archive import DEFAULT_LEVEL, SETTING, normalize_level
        getter = getattr(self.config, "get", None)
        return normalize_level(getter(SETTING, DEFAULT_LEVEL) if callable(getter) else DEFAULT_LEVEL)

    def needed(self) -> int:
        """How many independent sources Ditto needs to confirm an entry now."""
        from orchestrator.schemas.archive import confirm_needed
        return confirm_needed(self.level())

    # --- reading -----------------------------------------------------------------------------------------------

    def overview(self) -> Dict[str, Any]:
        """The numbers the CLI and the window show: entries, confirmed, copies, the level and what it needs, and the
        offers the service dropped since it started."""
        return dict(self._request("archive.overview").get("overview") or {})

    def entries(self, *, status: str = "", kind: str = "entry") -> List[Any]:
        """Every entry (or copy, kind "copy"; "" for both), newest first; status narrows. Read in parts of
        ENTRIES_PART; an entry a change moved between two parts is listed once."""
        found: List[Any] = []
        seen = set()
        start = 0
        while True:
            reply = self._request("archive.entries", status=status, kind=kind, start=start,
                                            count=ENTRIES_PART)
            part = _entries(reply.get("entries"))
            for entry in part:
                if entry.id not in seen:
                    seen.add(entry.id)
                    found.append(entry)
            start += len(part)
            if not part or start >= int(reply.get("total") or 0):
                break
        return sorted(found, key=lambda e: (e.updated, e.key), reverse=True)

    def get(self, entry_id_: str) -> Optional[Any]:
        raw = self._request("archive.get", id=str(entry_id_)).get("entry")
        return None if raw is None else _entry(raw)

    def read_keys(self, keys: List[str]) -> List[Any]:
        """The stored entries of these keys (no search and no embedding); a key without an entry is left out."""
        wanted = list(dict.fromkeys(str(k) for k in keys))
        found: List[Any] = []
        for start in range(0, len(wanted), MAX_KEYS):
            found += _entries(self._request("archive.read_keys",
                                                      keys=wanted[start:start + MAX_KEYS]).get("entries"))
        return found

    def resolve_id(self, text: str) -> str:
        """The id an `ids` text names (a whole id, or the beginning only one entry or copy has); ArchiveError for
        none or several."""
        return str(self._request("archive.resolve_id", text=str(text or "").strip()).get("id") or "")

    def copies(self, key: str) -> List[Any]:
        """The copies kept of `key`, newest first."""
        return _entries(self._request("archive.copies", key=str(key)).get("entries"))

    def search(self, query: str, limit: int = 5, *, confirmed_only: bool = False) -> List[Any]:
        """Hybrid search over the entries; a copy is never returned."""
        from orchestrator.Core.ditto_archive import SearchHit, normalized
        if not normalized(query):
            return []
        reply = self._request("archive.search", query=str(query), limit=int(limit),
                                        confirmed_only=bool(confirmed_only))
        raw_hits = reply.get("hits")
        hits: List[Any] = raw_hits if isinstance(raw_hits, list) else []
        return [SearchHit(_entry(hit.get("entry") if isinstance(hit, dict) else None),
                          float(hit.get("score") or 0.0)) for hit in hits]

    # --- the Markdown export ---------------------------------------------------------------------------------------

    def export_refusal(self) -> str:
        """Why the archive is not exported as Markdown ("" when it is), as the service answers it."""
        return str(self._request("archive.export_check").get("refusal") or "")

    def export_markdown(self, destination: Any) -> Any:
        """The archive's export in its Markdown form, written here into a new folder inside `destination` with the
        framework's one Markdown writer (Core/archive_markdown.write_markdown), from the entries the service hands
        over in parts; the archive is only read. ArchiveError with the Markdown vault (the archive is Markdown
        there already)."""
        from orchestrator.Core.archive_markdown import write_markdown
        from orchestrator.Core.ditto_archive import ArchiveError
        refusal = self.export_refusal()
        if refusal:
            raise ArchiveError(refusal)
        return write_markdown(self.entries(kind=""), destination, overview=self.overview())

    # --- Ditto's offers ----------------------------------------------------------------------------------------

    def record(self, candidate: Any) -> Any:
        """Offers an entry: the service checks it with every rule of the archive and stores it (or drops it, with the
        reason). Never raises for an archive that cannot be reached or opened: the outcome is "unavailable"."""
        from orchestrator.Core.ditto_archive import RecordResult
        from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
        fields = dataclasses.asdict(candidate)
        # As DittoArchive.check, only the first distinct evidence items count (it keeps EVIDENCE_MAX of them).
        fields["evidence"] = list(dict.fromkeys(str(e) for e in fields.get("evidence") or []))[:MAX_EVIDENCE]
        try:
            reply = self._request("archive.record", timeout=WRITE_SECONDS, **fields)
        except client.StoreRefused as e:
            # The service took the offer's fields for none it takes (too long, of the wrong type): dropped, as the
            # archive drops what its rules refuse; any other refusal means the archive could not be reached.
            return RecordResult("dropped" if e.code == protocol.E_PROTOCOL else "unavailable", str(e)[:200])
        except (KnowledgeBaseError, EmbeddingModelNotCached, client.StoreUnavailable, client.ChannelError) as e:
            return RecordResult("unavailable", str(e)[:200])
        raw_result = reply.get("result")
        result: Dict[str, Any] = raw_result if isinstance(raw_result, dict) else {}
        outcome = str(result.get("outcome") or "")
        if outcome not in ("created", "merged", "replaced", "contested", "unchanged", "dropped", "unavailable"):
            return RecordResult("unavailable", "the store service answered no outcome the framework knows")
        raw = result.get("entry")
        try:
            entry = None if raw is None else _entry(raw)
        except KnowledgeBaseError as e:
            return RecordResult("unavailable", str(e)[:200])
        return RecordResult(outcome, str(result.get("reason") or ""), entry)   # type: ignore[arg-type]

    # --- the person's own actions (module text) ----------------------------------------------------------------

    def _act(self, op: str, **fields: Any) -> Dict[str, Any]:
        return self._request(op, timeout=WRITE_SECONDS, actor=self.actor, **fields)

    def confirm(self, entry_id_: str) -> Any:
        """The person confirms an entry (whatever its ground and its sources)."""
        return _entry(self._act("archive.confirm", id=str(entry_id_)).get("entry"))

    def unconfirm(self, entry_id_: str) -> Any:
        """The person takes a confirmation back (the entry stays, unconfirmed)."""
        return _entry(self._act("archive.unconfirm", id=str(entry_id_)).get("entry"))

    def delete(self, entry_id_: str) -> bool:
        """The person deletes an entry or a copy; True when it was there."""
        return bool(self._act("archive.delete", id=str(entry_id_)).get("deleted"))

    def undo(self, key: str) -> Any:
        """Undoes the newest replacement of `key`; ArchiveError when there is nothing to undo."""
        return _entry(self._act("archive.undo", key=str(key)).get("entry"))

    def accept_expert(self, entry_id_: str, sources: List[str], value: Optional[str] = None,
                      text: Optional[str] = None) -> Any:
        """The person accepts the expert's verdict on an entry (DittoArchive.accept_expert, checked in the service)."""
        public = [str(s) for s in dict.fromkeys(sources or []) if isinstance(s, str)][:MAX_EVIDENCE]
        return _entry(self._act("archive.accept_expert", id=str(entry_id_), sources=public,
                                value="" if value is None else str(value), text="" if text is None else str(text))
                      .get("entry"))


__all__ = ["ServiceArchive"]
