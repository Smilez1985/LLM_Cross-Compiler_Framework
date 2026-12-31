#!/usr/bin/env python3
"""
The person's side of Ditto's archive inside the store service (part (2c) of step 2 of the account llmcf; DESIGN,
Secrets, sign-in and accounts, step (2); the service's side is archive.py): the methods of Core/ditto_archive.
DittoArchive with the same results (ArchiveEntry, RecordResult, SearchHit), so a caller does not tell the two apart.

Every request goes through the knowledge base's client (knowledge_client.ServiceKnowledge), so it carries the person's
settings, the level `ditto_archive_security` among them, and its failures are the knowledge base's: "archive" is
ArchiveError, "knowledge" KnowledgeBaseError, "model_missing" EmbeddingModelNotCached. As DittoArchive.record does,
record never raises for an archive that cannot be reached or opened: its outcome is "unavailable".

The person's own actions (confirm, unconfirm, delete, undo, accept_expert, the snapshots and those on a variant) carry
the channel this process is for the person (`actor`: "gui" or "cli", given when the client is made); the service carries
them out only for the person (else PermissionError, as the answer "not_person") and writes each to the person's record
of changes first (else RuntimeError, as the answer "no_audit"; nothing changed). DittoArchive.restore has no counterpart
here: only the undo of an archive correction uses it, which the service does itself.

Each entry the service answers is read back with ArchiveEntry's own checks; an answer the framework cannot read is a
KnowledgeBaseError, never a half-read entry. Once the person's data moved into the service, the framework's archive
is this one (store_service/switch_over.py; the person's own actions through switch_over.person_archive).

Ditto's offers made in the background (Core/archive_recorder.py) go through `record_or_keep`: an offer the service did
not answer (it waited the 30 seconds of a request) is kept in the person's own state folder (store_service/waiting.py)
and handed in once the service answers again, oldest first and before any new offer; while offers wait, a new one asks
the service once whether it answers (without the wait) and is kept at once when it does not. Offers are kept only
while the knowledge base is on, and handed in only then; `record`, which an AI's or the person's own call uses, never
keeps one.
"""

import base64
import dataclasses
from typing import Any, Dict, List, Optional

from orchestrator.store_service import client, protocol
from orchestrator.store_service.archive import ENTRIES_PART, MAX_EVIDENCE, MAX_KEYS
from orchestrator.store_service.knowledge_client import WRITE_SECONDS, ServiceKnowledge, StoreNotAnswering
from orchestrator.utils.said import say


def _entry(raw: Any) -> Any:
    """An entry the service answered, read with ArchiveEntry's checks (KnowledgeBaseError when it cannot be read)."""
    from pydantic import ValidationError

    from orchestrator.rag.errors import KnowledgeBaseError
    from orchestrator.schemas.archive import ArchiveEntry
    if not isinstance(raw, dict):
        raise KnowledgeBaseError(say("storesvc.archive_entry"))
    try:
        return ArchiveEntry.model_validate(raw)
    except ValidationError:
        raise KnowledgeBaseError(say("storesvc.archive_entry")) from None


def _entries(raw: Any) -> List[Any]:
    return [_entry(item) for item in (raw if isinstance(raw, list) else [])]


class ServiceArchive:
    """Ditto's archive in llmcf-store, for the framework of `knowledge` (module text); `actor` is the person's channel
    this process is ("gui" or "cli"; "" where the person's actions are not offered, as in Ditto's tools)."""

    def __init__(self, knowledge: ServiceKnowledge, actor: str = ""):
        self.knowledge = knowledge
        self.actor = str(actor or "")
        self._table: Optional[Dict[str, Any]] = None
        self._waiting: Any = None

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
            raise KnowledgeBaseError(say("storesvc.archive_off"))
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
        return protocol.why_told(self._request("archive.export_check"), "refusal")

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

    # --- snapshots (Core/archive_snapshots.py), in the person's snapshot folder in the service ----------------------

    def snapshots(self) -> List[Any]:
        """The archive's snapshots, newest first (as DittoArchive.snapshots; the paths are the service's)."""
        from orchestrator.Core.archive_snapshots import of_archive
        if self.knowledge.switched_off():
            from orchestrator.rag.errors import KnowledgeBaseError
            raise KnowledgeBaseError(say("storesvc.archive_off"))
        return of_archive(self.knowledge.snapshot_files())

    @staticmethod
    def _record(kind: Any, raw: Any) -> Any:
        """A dataclass the service answered as its fields; KnowledgeBaseError when they are not its own."""
        from orchestrator.rag.errors import KnowledgeBaseError
        types = {f.name: f.type for f in dataclasses.fields(kind)}
        if not isinstance(raw, dict) or set(raw) != set(types) or any(type(raw[n]) is not t for n, t in types.items()):
            raise KnowledgeBaseError(say("storesvc.archive_answer"))
        return kind(**raw)

    def look_at_snapshot(self, name: str) -> Any:
        """What the archive's snapshot `name` holds (archive_snapshots.SnapshotLook); nothing is changed."""
        from orchestrator.Core.archive_snapshots import SnapshotLook
        return self._record(SnapshotLook, self._request("archive.snapshot_look", name=str(name)).get("look"))

    def create_snapshot(self) -> str:
        """The person's snapshot of the whole archive; its name."""
        return str(self._act("archive.snapshot").get("name") or "")

    def restore_snapshot(self, name: str) -> Any:
        """The person restores the archive from its snapshot `name` (archive_snapshots.ArchiveRestored)."""
        from orchestrator.Core.archive_snapshots import ArchiveRestored
        return self._record(ArchiveRestored, self._act("archive.snapshot_restore", name=str(name)).get("restored"))

    # --- a file of an archive (Core/archive_file.py), checked and taken in by the service ---------------------------

    @staticmethod
    def _look(raw: Any) -> Any:
        """A FileLook the service answered; KnowledgeBaseError when it is none."""
        from orchestrator.Core.archive_import import ACTIONS, FileLook, FileStep
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            steps = tuple(FileStep(str(s["key"]), str(s["text"]), str(s["action"]), protocol.why_told(s, "why"),
                                   s["confirmed"] is True) for s in raw["steps"])
            if any(s.action not in ACTIONS for s in steps) or raw["signature"] not in ("own", "foreign", "unsigned"):
                raise ValueError("an answer the framework does not know")
            return FileLook(str(raw["name"]), str(raw["created"]), str(raw["llmcf"]), raw["signature"],
                            str(raw["signer"]), steps, int(raw["copies_left_out"]))
        except (KeyError, TypeError, ValueError):
            raise KnowledgeBaseError(say("storesvc.archive_answer")) from None

    def _own_key(self) -> str:
        """The public half of the person's signing key while their vault has not moved into the service ("" once it
        did, or without a key): the service cannot know that key itself."""
        from orchestrator.Core.person_keys import own_public_key
        from orchestrator.Core.secret_send import in_service
        secrets = getattr(self.knowledge.framework, "secrets_manager", None)
        key = None if secrets is None or in_service(secrets) else own_public_key(secrets)
        return key.public_bytes_raw().hex() if key is not None else ""

    def look_at_file(self, data: bytes) -> Any:
        """Who signed the file and what each of its entries would do (archive_import.FileLook); nothing is changed."""
        raw = base64.b64encode(data).decode("ascii")
        return self._look(self._request("archive.file_look", timeout=WRITE_SECONDS, data=raw,
                                        own_key=self._own_key()).get("look"))

    def take_file(self, data: bytes) -> Any:
        """The person takes in the entries of a file (archive_import.FileTaken)."""
        from orchestrator.Core.archive_import import FileTaken
        reply = self._act("archive.file_take", data=base64.b64encode(data).decode("ascii"),
                          own_key=self._own_key())
        return FileTaken(self._look(reply.get("look")), str(reply.get("backup") or ""))

    def forget_file(self, name: str) -> Any:
        """The person takes out what the file `name` of another computer brought (archive_import.FileRemoved)."""
        from orchestrator.Core.archive_import import FileRemoved
        return self._record(FileRemoved, self._act("archive.file_remove", name=str(name)).get("removed"))

    # --- Ditto's offers ----------------------------------------------------------------------------------------

    def _fields(self, candidate: Any) -> Dict[str, Any]:
        fields = dataclasses.asdict(candidate)
        # As DittoArchive.check, only the first distinct evidence items count (it keeps EVIDENCE_MAX of them).
        fields["evidence"] = list(dict.fromkeys(str(e) for e in fields.get("evidence") or []))[:MAX_EVIDENCE]
        return fields

    def _send(self, fields: Dict[str, Any], op: str = "archive.record") -> Any:
        """One offer's request and its RecordResult; StoreNotAnswering passes through (the service did not answer for
        the 30 seconds a request waits), every other failure is the outcome "unavailable" or "dropped" as in record."""
        from orchestrator.Core.ditto_archive import RecordResult
        from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
        try:
            reply = self._request(op, timeout=WRITE_SECONDS, **fields)
        except StoreNotAnswering:
            raise
        except client.StoreRefused as e:
            # The service took the offer's fields for none it takes (too long, of the wrong type): dropped, as the
            # archive drops what its rules refuse; any other refusal means the archive could not be reached.
            return RecordResult("dropped" if e.code == protocol.E_PROTOCOL else "unavailable", str(e)[:200])
        except (KnowledgeBaseError, EmbeddingModelNotCached, client.StoreUnavailable, client.ChannelError) as e:
            return RecordResult("unavailable", str(e)[:200])
        raw_result = reply.get("result")
        result: Dict[str, Any] = raw_result if isinstance(raw_result, dict) else {}
        outcome = str(result.get("outcome") or "")
        if outcome not in ("created", "merged", "replaced", "contested", "described", "unchanged", "dropped",
                           "unavailable"):
            return RecordResult("unavailable", "the store service answered no outcome the framework knows")
        raw = result.get("entry")
        try:
            entry = None if raw is None else _entry(raw)
        except KnowledgeBaseError as e:
            return RecordResult("unavailable", str(e)[:200])
        return RecordResult(outcome, str(result.get("reason") or ""), entry)   # type: ignore[arg-type]

    def record(self, candidate: Any) -> Any:
        """Offers an entry: the service checks it with every rule of the archive and stores it (or drops it, with the
        reason). Never raises for an archive that cannot be reached or opened: the outcome is "unavailable"."""
        from orchestrator.Core.ditto_archive import RecordResult
        try:
            return self._send(self._fields(candidate))
        except StoreNotAnswering as e:
            return RecordResult("unavailable", str(e)[:200])

    @staticmethod
    def _fact_fields(offer: Any) -> Dict[str, Any]:
        fields = dataclasses.asdict(offer)
        fields["page"] = fields.pop("address")   # `address` is the service's own address in a request
        return fields

    def _send_kept(self, fields: Dict[str, Any]) -> Any:
        """A kept offer: a fact about a variant names what it is about, an entry does not."""
        return self._send(fields, "archive.describe" if "about" in fields else "archive.record")

    def describe(self, offer: Any) -> Any:
        """Puts what a page says about a variant of an entry on it (DittoArchive.describe, checked in the service). As
        record, it never raises for an archive that cannot be reached or opened."""
        from orchestrator.Core.ditto_archive import RecordResult
        try:
            return self._send(self._fact_fields(offer), "archive.describe")
        except StoreNotAnswering as e:
            return RecordResult("unavailable", str(e)[:200])

    # --- Ditto's offers in the background: kept while the service does not answer (module text) ------------------

    @property
    def waiting(self) -> Any:
        """The person's kept offers (store_service/waiting.WaitingOffers), None without a state folder."""
        if self._waiting is None:
            state = getattr(self.config, "user_state_dir", None)
            if isinstance(state, (str, bytes)) or hasattr(state, "__fspath__"):
                from orchestrator.store_service.waiting import WaitingOffers
                self._waiting = WaitingOffers(state)
        return self._waiting

    def waiting_offers(self) -> int:
        """How many of Ditto's offers wait for the service."""
        waiting = self.waiting
        return waiting.count() if waiting is not None else 0

    def _keep(self, fields: Dict[str, Any]) -> Any:
        from orchestrator.Core.ditto_archive import RecordResult
        if self.waiting.keep(fields):
            return RecordResult("unavailable", "kept: the store service llmcf-store does not answer; the offer is "
                                               "handed in once it does")
        return RecordResult("unavailable", "not kept: the store service llmcf-store does not answer and the offers "
                                           "it can keep wait already")

    def record_or_keep(self, candidate: Any) -> Any:
        """As record, for Ditto's offers made in the background: an offer the service does not answer is kept and
        handed in later (module text); the kept ones are handed in first once the service answers."""
        if self.waiting is None or self.knowledge.switched_off():
            return self.record(candidate)
        return self._send_or_keep(self._fields(candidate))

    def describe_or_keep(self, offer: Any) -> Any:
        """As describe, for what a build showed about a variant (Core/archive_recorder.py): kept as record_or_keep
        keeps an entry."""
        if self.waiting is None or self.knowledge.switched_off():
            return self.describe(offer)
        return self._send_or_keep(self._fact_fields(offer))

    def _send_or_keep(self, fields: Dict[str, Any]) -> Any:
        if self.waiting.count():
            if not self.knowledge.answering():   # one hello: the offers waiting already need no 30 seconds each
                return self._keep(fields)
            self.hand_in()
        try:
            return self._send_kept(fields)
        except StoreNotAnswering:
            return self._keep(fields)

    def hand_in(self) -> Any:
        """Hands the kept offers in once the service answers (store_service/waiting.HandedIn); nothing while the
        knowledge base is switched off, the service does not answer, or another process of the person hands them in."""
        from orchestrator.store_service.waiting import HandedIn
        waiting = self.waiting
        if waiting is None or not waiting.count() or self.knowledge.switched_off() or not self.knowledge.answering():
            return HandedIn(waiting=waiting.count() if waiting is not None else 0)
        return waiting.hand_in(self._send_kept, stop=(StoreNotAnswering,))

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

    def _variant(self, entry_id_: str, value: str, action: str) -> Any:
        return _entry(self._act("archive.variant", id=str(entry_id_), value=str(value), action=action).get("entry"))

    def confirm_variant(self, entry_id_: str, value: str) -> Any:
        """The person confirms the entry's variant with this value."""
        return self._variant(entry_id_, value, "confirm")

    def unconfirm_variant(self, entry_id_: str, value: str) -> Any:
        """The person takes the confirmation of a variant back (the variant stays)."""
        return self._variant(entry_id_, value, "unconfirm")

    def delete_variant(self, entry_id_: str, value: str) -> Any:
        """The person removes a variant with its evidence and facts; the entry stays."""
        return self._variant(entry_id_, value, "delete")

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
