#!/usr/bin/env python3
"""
Ditto's archive, phase 1 (DESIGN, Ditto, the archive's rows; maintainer's decisions of 2026-11-13).

A searchable archive of what Ditto learned about llmcf and about building, kept in its own collection (alias
`ditto_archive`) of the knowledge base's storage, so it has the storage, the embedding model, the locks and the tests the
knowledge base has. Everyone who uses the harness may read it; only the person confirms, withdraws, deletes or undoes.

- An entry (`ArchiveEntry`) is one plain sentence with a key (kind:subject/property), a ground and its evidence. It
  enters only with one of three grounds: several independent sources, the manufacturer's website, or a passed test.
- Nothing from the person's conversation and nothing about the person's own devices enters. The sentence and its
  evidence go through the framework's cleaners; an entry that still holds an address, an e-mail address, a home folder,
  a path or a secret afterwards is dropped and counted, never stored cleaned.
- A newer entry with the same key replaces the older one (a real upsert, the point's id is a hash of the key). An entry
  the person confirmed is replaced too, but its text is first kept as a copy, with a notice and Undo.
- Phase 2, part 1: an offer is the same claim as the stored entry of its key when both carry a typed value
  (`value_type`, `value`: text, number, version or flag) and the normalized values are equal, whatever the wording of the
  sentence; without values the sentences are compared, case ignored except inside code. The same claim adds its
  evidence to the entry (and so its independent sources) instead of replacing it.
- Phase 2, part 2: an offer from a web page (`origin="web"`, the tool propose_archive_claim after its checks) never
  replaces an entry: another value of the key is kept as a competing claim with its own evidence, and while a key has
  one, Ditto confirms neither (a confirmation of Ditto's own is taken back; the person's stays). Two addresses of
  different domains whose stored passage around the quote is the same count as one source (a mirror).
- Phase 2, part 3, step 3a: every evidence item has its origin (Core/archive_origins.py: the key's manufacturer,
  a repository, an issue, a pull request, a forum, another page, a build or a test). The manufacturer is the one source
  of truth: a page of the key's manufacturer whose value differs from an entry that rests on no source of the
  manufacturer takes the entry's place, and the old value stays as a competing claim (a variant) with its evidence;
  nothing is dropped (an old value without a typed value, or one the person confirmed, is also kept as a copy). While
  the entry's value is the manufacturer's and no other value is, the other values do not stop Ditto from confirming it;
  two values of the manufacturer that differ stay side by side and the person decides.
- Phase 2, part 3, step 3b: a competing claim is a variant with its reason, what it applies to and its state, each from
  a quote of a page (Core/archive_variants.py; `describe`), and with a confirmation of its own: the person's at will,
  Ditto's beside the manufacturer's value with enough independent sources. A tool's result or the expert's corrected
  value that takes an entry's place leaves its variants beside it.
- Phase 2, part 3, step 3c: an issue or a pull request the evidence names carries the state it had on the day it was
  read into the knowledge base (`states`, Core/upstream_pages.py), looked up again with every write.
- Phase 2, part 3, step 3d: a variant that comes from a fork carries how the fork differs from its upstream
  (`differences`, Core/upstream_forks.py), looked up the same way.
- Phase 2, part 5: a snapshot holds the whole archive with its copies (Core/archive_snapshots.py); the person makes one
  and restores one (`create_snapshot`, `restore_snapshot`), and what a restore replaces is saved as one first.
- Phase 2, part 5: the person takes in a file of an archive (`look_at_file`, `take_file`; Core/archive_file.py is the
  file, Core/archive_import.py what each of its entries does here). What a file not signed with the person's own key
  brings is unchecked (Core/archive_foreign.py): shown with the file it came from and never counted, until this
  computer finds the same source itself. `remove_file` takes everything out again that one such file brought.
- Ditto confirms an entry only when enough independent sources (different registrable domains) say the same: 3, 5 or 7
  by the person's level `ditto_archive_security`. A manufacturer's page or a passed test lets an entry in and never
  confirms it alone.
- A change of the knowledge base's embedding model opens a new, empty collection for the archive, which is filled
  again from the texts the old one stores.
"""

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

from orchestrator.Core import (archive_file, archive_foreign, archive_import, archive_snapshots, archive_variants,
                               upstream_forks)
from orchestrator.Core.archive_markdown import MarkdownExport, write_markdown
from orchestrator.Core.archive_origins import Origins, github_repository, taken_states
from orchestrator.Core.archive_rules import (FINGERPRINT, GROUND_RANK, ArchiveError, Candidate, Checked, entry_id,
                                             is_id, merge_passages, normalized, private_reason, same_claim)
from orchestrator.Core.knowledge_snapshots import list_snapshots
from orchestrator.rag.embeddings import check_vectors
from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
from orchestrator.schemas.archive import (
    ARCHIVE_ALIAS, COMPETING_MAX, DEFAULT_LEVEL, EVIDENCE_MAX, LEVELS, SETTING, TEXT_MAX, VALUE_TYPES, ArchiveEntry,
    CompetingClaim, as_ground, as_value_type, checked_evidence, confirm_needed,
    foreign_file, normalize_level, normalize_value, valid_evidence, valid_key, valid_states, valid_unchecked)
from orchestrator.security.paths import scrub_for_ai
from orchestrator.utils import archive_sources
from orchestrator.utils.logging import get_logger
from orchestrator.utils.said import redacted, said_of, say

ORIGINS = ("tool", "web")


RecordOutcome = Literal["created", "merged", "replaced", "contested", "described", "unchanged", "dropped",
                        "unavailable"]


@dataclass
class RecordResult:
    """How an offer ended: created, merged (more evidence for the same sentence), replaced (a newer sentence for the
    key), contested (another value of a web page, kept beside the entry), described (a fact about one of its variants),
    unchanged, dropped (with the reason) or unavailable (the archive cannot be opened now)."""
    outcome: RecordOutcome
    reason: str = ""
    entry: Optional[ArchiveEntry] = None


@dataclass
class SearchHit:
    entry: ArchiveEntry
    score: float


def set_level(config: Any, level: Any, *, save: bool = True) -> bool:
    """The one writer of the setting ditto_archive_security (`llm-cli ditto archive level`, the archive window): checked
    first (ValueError, nothing changes), then set and config.yml saved with `save`. Returns False when it could not be
    saved (the value holds for this run). The person's alone: no tool of an AI calls it."""
    word = str(level or "").strip().lower()
    if word not in LEVELS:
        raise ValueError(say("kb.arch.level", setting=SETTING, level=level))
    if config.set(SETTING, word) is False:
        raise ValueError(say("kb.arch.level_unset", setting=SETTING, level=level))
    saver = getattr(config, "save_user_config", None)
    return bool(saver()) if save and callable(saver) else True


class DittoArchive:
    """The archive. `rag_source` gives the knowledge base's RAGManager (None while the knowledge base is switched off:
    the archive is then unavailable), `config` the person's settings."""

    def __init__(self, rag_source: Callable[[], Optional[Any]], config: Any = None,
                 table: Optional[Dict[str, Any]] = None, clock: Optional[Callable[[], str]] = None,
                 projects: Optional[Callable[[], List[Any]]] = None,
                 own_key: Optional[Callable[[], Optional[Any]]] = None):
        self._rag_source = rag_source
        self._own_key = own_key or (lambda: None)   # the public half of the person's signing key, None without one
        self.config = config
        self.table = table if table is not None else archive_sources.load_table()
        self.origins = Origins(self.table, projects)   # the origin of each source and the manufacturer of a key
        self._clock = clock or (lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.logger = get_logger("DittoArchive")
        self.dropped = 0
        self.last_drop = ""
        self._lock = threading.RLock()
        self._carried: Optional[Any] = None   # the store whose old collections were carried over already

    # --- settings and sources ----------------------------------------------------------------------------------

    def level(self) -> str:
        """The archive's security level, the person's setting (low, mid or high; mid when unset)."""
        getter = getattr(self.config, "get", None)
        return normalize_level(getter(SETTING, DEFAULT_LEVEL) if callable(getter) else DEFAULT_LEVEL)

    def needed(self) -> int:
        """How many independent sources Ditto needs to confirm an entry now."""
        return confirm_needed(self.level())

    @property
    def suffixes(self) -> set:
        return archive_sources.suffixes_of(self.table)

    def independent(self, evidence: List[str], passages: Optional[Dict[str, str]] = None) -> int:
        return archive_sources.independent_sources(evidence, self.suffixes, passages)

    def sources_of(self, holder: Any) -> int:
        """How many independent sources an entry or a variant has, of the evidence this computer found itself."""
        checked = checked_evidence(holder)
        return self.independent(checked, {a: p for a, p in holder.passages.items() if a in checked})

    def _rag(self) -> Any:
        rag = self._rag_source()
        if rag is None:
            raise KnowledgeBaseError(say("kb.arch.off"))
        if not callable(getattr(rag, "with_collection", None)):   # the framework followed the move into llmcf-store
            raise KnowledgeBaseError(say("kb.arch.moved"))
        return rag

    def _run(self, operation: Callable[[Any], Any]) -> Any:
        """Runs `operation(store)` on the archive's collection, after carrying texts over from an older embedding
        model's collection into an empty new one."""
        rag = self._rag()

        def with_store(store: Any) -> Any:
            self._carry_over(rag, store)
            return operation(store)
        return rag.with_collection(ARCHIVE_ALIAS, with_store)

    # --- reading a stored point ----------------------------------------------------------------------------------

    def _entry(self, record: Any) -> ArchiveEntry:
        payload = dict(getattr(record, "payload", None) or {})
        evidence = [e for e in (payload.get("evidence") or []) if valid_evidence(e)]
        entry = ArchiveEntry(
            id=str(record.id), key=str(payload.get("key") or ""), text=str(payload.get("content") or ""),
            ground=as_ground(payload.get("ground")) or "sources", evidence=evidence,
            status="confirmed" if payload.get("status") == "confirmed" else "unconfirmed",
            confirmed_by="person" if payload.get("confirmed_by") == "person" else
            "ditto" if payload.get("confirmed_by") == "ditto" else None,
            kind="copy" if payload.get("kind") == "copy" else "entry", created=str(payload.get("created") or ""),
            updated=str(payload.get("updated") or ""), copied_from=payload.get("copied_from") or None,
            copied_at=payload.get("copied_at") or None,
            unchecked=valid_unchecked(payload.get("unchecked"), evidence),
            passages=self._stored_passages(payload.get("passages"), evidence),
            states={a: s for a, s in valid_states(payload.get("states")).items() if a in evidence},
            competing=self._stored_competing(payload.get("competing")), **self._stored_value(payload))
        return self._with_origins(entry.model_copy(update={"independent_sources": self.sources_of(entry)}))

    def _with_origins(self, entry: ArchiveEntry) -> ArchiveEntry:
        """`entry` with the origins of its evidence and of its competing claims' evidence and the manufacturer whose
        own source states its value, worked out with the current table and manifest (step 3a)."""
        key = entry.key
        makers = [m for m in (self.origins.manufacturer(e, key) for e in checked_evidence(entry)) if m]
        claims = [self._claim_with_origins(c, key) for c in entry.competing]
        return entry.model_copy(update={"origins": self.origins.of(entry.evidence, key),
                                        "manufacturer": makers[0] if makers else "", "competing": claims})

    def _claim_with_origins(self, claim: CompetingClaim, key: str) -> CompetingClaim:
        """A variant with the origins of its evidence and of the pages its facts rest on."""
        def fact(item: Any) -> Any:
            return None if item is None else item.model_copy(update={"origin": self.origins.origin(item.address, key)})
        return claim.model_copy(update={"origins": self.origins.of(claim.evidence, key), "reason": fact(claim.reason),
                                        "applies_to": [fact(f) for f in claim.applies_to],
                                        "state_fact": fact(claim.state_fact)})

    def _with_states(self, rag: Any, entry: ArchiveEntry) -> ArchiveEntry:
        """`entry` with the state of each issue and pull request it, its variants or their facts rest on ("merged
        2026-12-31"), and with the differences of the fork a variant comes from, both as the knowledge base has them
        now; what the knowledge base holds no more stays as it was."""
        def pages(claim: CompetingClaim) -> List[str]:
            facts = (claim.reason, *claim.applies_to, claim.state_fact)
            return [*claim.evidence, *(f.address for f in facts if f is not None)]
        if not any(github_repository(a) for a in (*entry.evidence, *(a for c in entry.competing for a in pages(c)))):
            return entry
        sources = rag.list_sources()
        now = taken_states(sources)
        forks = upstream_forks.differences(sources, lambda line: not private_reason(line)
                                           and scrub_for_ai(line, limit=TEXT_MAX * 4).strip() == line)

        def of(evidence: List[str], old: Dict[str, str]) -> Dict[str, str]:
            return {a: s for a in evidence if (s := now.get(a) or old.get(a, ""))}

        def fact(item: Any) -> Any:
            return None if item is None else item.model_copy(update={"taken": now.get(item.address) or item.taken})
        claims = [c.model_copy(update={"states": of(c.evidence, c.states), "reason": fact(c.reason),
                                       "applies_to": [fact(f) for f in c.applies_to],
                                       "state_fact": fact(c.state_fact),
                                       "differences": upstream_forks.of_pages(pages(c), forks) or c.differences})
                  for c in entry.competing]
        return entry.model_copy(update={"states": of(entry.evidence, entry.states), "competing": claims})

    @staticmethod
    def _stored_passages(raw: Any, evidence: List[str]) -> Dict[str, str]:
        """The passages' fingerprints of a stored point, for its evidence addresses only."""
        if not isinstance(raw, dict):
            return {}
        return {a: f for a, f in raw.items() if a in evidence and isinstance(f, str) and FINGERPRINT.match(f)}

    def _stored_competing(self, raw: Any) -> List[CompetingClaim]:
        """The competing claims of a stored point; one that is not valid any more is left out."""
        found: List[CompetingClaim] = []
        for item in raw if isinstance(raw, list) else []:
            try:
                claim = CompetingClaim.model_validate(item)
            except (TypeError, ValueError):
                continue
            if normalize_value(claim.value_type, claim.value) == claim.value:
                found.append(claim.model_copy(update={"independent_sources": self.sources_of(claim)}))
        return found[:COMPETING_MAX]

    @staticmethod
    def _stored_value(payload: Dict[str, Any]) -> Dict[str, Any]:
        """The claim's value of a stored point; none for an entry of phase 1 or a value that is not valid any more."""
        kind, value = payload.get("value_type"), payload.get("value")
        if kind in VALUE_TYPES and isinstance(value, str) and normalize_value(kind, value) == value:
            return {"value_type": kind, "value": value}
        return {}

    @staticmethod
    def _payload(entry: ArchiveEntry, model_id: str) -> Dict[str, Any]:
        return {"key": entry.key, "content": entry.text, "ground": entry.ground, "evidence": list(entry.evidence),
                "status": entry.status, "confirmed_by": entry.confirmed_by, "kind": entry.kind,
                "created": entry.created, "updated": entry.updated, "copied_from": entry.copied_from,
                "copied_at": entry.copied_at, "value_type": entry.value_type, "value": entry.value,
                "passages": dict(entry.passages), "competing": [c.model_dump() for c in entry.competing],
                "origins": dict(entry.origins), "states": dict(entry.states), "manufacturer": entry.manufacturer,
                "unchecked": dict(entry.unchecked), "embedding_model": model_id}

    @staticmethod
    def _passage(key: str, text: str) -> str:
        return f"{key.replace(':', ' ').replace('/', ' ')} {text}"

    def _put(self, rag: Any, store: Any, entry: ArchiveEntry) -> None:
        """Writes `entry` under its id: its sentence is embedded again, so a changed sentence is found by its new words."""
        entry = self._with_origins(entry)
        embedder, sparse = rag.models()
        passage = [self._passage(entry.key, entry.text)]
        dense = check_vectors(embedder.embed_passages(passage), 1, embedder.dim, embedder.model_id)[0]
        keyword = list(sparse.embed_passages(passage))[0]
        store.upsert([store.point(entry.id, dense, keyword, self._payload(entry, embedder.model_id))])

    def _carry_over(self, rag: Any, store: Any) -> None:
        """A new, empty collection (the knowledge base's embedding model changed) is filled again from the texts of the
        archive's collections of other models, which stay as they are."""
        if self._carried is store:
            return
        self._carried = store
        if store.count():
            return
        from orchestrator.rag.store import KnowledgeStore
        others = [name for name in store.knowledge_collections() if name != store.collection]
        entries: List[ArchiveEntry] = []
        for name in others:
            model = KnowledgeStore.model_of(store.client, name)
            if not model:
                continue
            old = type(store)(store.client, store.alias, model, store.dim, server_mode=store.server_mode)
            if old.collection != name:
                continue
            entries.extend(self._entry(r) for r in old.records(False) if (r.payload or {}).get("key"))
        for entry in entries:
            self._put(rag, store, entry)
        if entries:
            self.logger.info(f"The archive was filled again from {len(entries)} stored text(s) for the new embedding "
                             "model.")

    # --- offering an entry ---------------------------------------------------------------------------------------

    def _drop(self, reason: str) -> RecordResult:
        self.dropped += 1
        self.last_drop = reason
        return RecordResult("dropped", reason)

    def check(self, candidate: Candidate) -> Tuple[Optional[Checked], str]:
        """(the candidate to store, "") or (None, why it cannot be): the key, the ground and its proof, the evidence, and
        the sentence, which must come through the cleaners unchanged and without private data."""
        if not valid_key(candidate.key):
            return None, say("kb.offer.key")
        ground = as_ground(candidate.ground)
        if ground is None:
            return None, say("kb.offer.ground")
        text = normalized(candidate.text)
        if not text or len(text) > TEXT_MAX:
            return None, say("kb.offer.sentence")
        if scrub_for_ai(text, limit=TEXT_MAX * 4).strip() != text:
            return None, say("kb.offer.cleaning")
        reason = private_reason(text)
        if reason:
            return None, reason
        evidence = list(dict.fromkeys(str(e) for e in candidate.evidence))[:EVIDENCE_MAX]
        if not evidence or not all(valid_evidence(e) for e in evidence):
            return None, say("kb.offer.evidence")
        if any(private_reason(e) for e in evidence if not e.startswith("https://")):
            return None, say("kb.offer.evidence_private")
        if ground == "vendor" and not any(archive_sources.vendor_of(e, self.table) for e in evidence):
            return None, say("kb.offer.vendor")
        if ground == "tested" and not any(e.startswith(("build:", "test:")) for e in evidence):
            return None, say("kb.offer.tested")
        named, value = str(candidate.value_type or ""), str(candidate.value or "")
        value_type = as_value_type(named)
        if named or value:
            if value_type is None:
                return None, say("kb.offer.type")
            if value_type == "text" and private_reason(value):
                return None, say("kb.offer.value_private", why=private_reason(value))
            value = normalize_value(value_type, value) or ""
            if not value:
                return None, say("kb.offer.value", type=value_type)
        origin = candidate.origin or "tool"
        if origin not in ORIGINS:
            return None, say("kb.offer.origin")
        if origin == "web" and not value_type:
            return None, say("kb.offer.typed")
        passages = dict(candidate.passages or {})
        if any(a not in evidence or not isinstance(f, str) or not FINGERPRINT.match(f) for a, f in passages.items()):
            return None, say("kb.offer.passage")
        return Checked(candidate.key, text, ground, evidence, value_type, value, origin, passages), ""

    def record(self, candidate: Candidate) -> RecordResult:
        """Offers an entry: checked, then stored as a new entry, as more evidence for the same sentence, or as the
        newer sentence of its key. Ditto confirms it when enough independent sources are named; a person-confirmed
        sentence a newer one replaces is kept as a copy first. Never raises for an archive that cannot be opened."""
        ready, reason = self.check(candidate)
        if ready is None:
            return self._drop(reason)
        try:
            return self._run(lambda store: self._write(store, ready))
        except (KnowledgeBaseError, EmbeddingModelNotCached) as e:
            return RecordResult("unavailable", str(e)[:200])

    def describe(self, offer: archive_variants.FactOffer) -> RecordResult:
        """Puts what a page says about a variant of an entry on that variant (Core/archive_variants.py: its reason, what
        it applies to, its state), checked as every text of the archive. Dropped, with the reason, when the key has no
        such variant. Never raises for an archive that cannot be opened."""
        ready, reason = archive_variants.check_offer(offer, private_reason,
                                                     lambda text: scrub_for_ai(text, limit=TEXT_MAX * 4))
        if ready is None:
            return self._drop(reason)
        try:
            return self._run(lambda store: self._describe(store, ready))
        except (KnowledgeBaseError, EmbeddingModelNotCached) as e:
            return RecordResult("unavailable", str(e)[:200])

    def _describe(self, store: Any, offer: archive_variants.FactOffer) -> RecordResult:
        with self._lock:
            found = store.retrieve([entry_id(offer.key)], with_vectors=False)
            old = self._entry(found[0]) if found and (found[0].payload or {}).get("key") else None
            if old is None:
                return self._drop("the archive has no entry for this key")
            if old.value_type == offer.value_type and old.value == offer.value:
                return self._drop("the value is the entry's own, not a variant's")
            index = archive_variants.index_of(old, offer.value, offer.value_type)
            if index < 0:
                return self._drop("the entry has no variant with this value; propose the value first")
            claim, reason = archive_variants.described(old.competing[index], offer)
            if reason:
                return self._drop(reason)
            rag = self._rag()
            entry = self._with_states(rag, self._with_origins(archive_variants.replaced(old, index, claim)))
            if entry == old:
                return RecordResult("unchanged", entry=old)
            entry = entry.model_copy(update={"updated": self._clock()})
            self._put(rag, store, entry)
            return RecordResult("described", entry=entry)

    def _write(self, store: Any, candidate: Checked) -> RecordResult:
        rag = self._rag()
        with self._lock:
            now = self._clock()
            pid = entry_id(candidate.key)
            found = store.retrieve([pid], with_vectors=False)
            old = self._entry(found[0]) if found and (found[0].payload or {}).get("kind") != "copy" else None
            if old is not None and same_claim(old, candidate):
                # the same claim: its evidence joins the entry, whose sentence stays the first one's wording
                evidence, unchecked = archive_foreign.joined(old.evidence, old.unchecked, candidate.evidence, {})
                ground = candidate.ground if foreign_file(old) else max(old.ground, candidate.ground,
                                                                        key=GROUND_RANK.__getitem__)
                update = {"evidence": evidence, "ground": ground, "unchecked": unchecked,
                          "passages": merge_passages(old.passages, candidate.passages, evidence)}
                if foreign_file(old) and old.confirmed_by != "person":
                    update["text"] = candidate.text   # another computer's wording, which nobody here has read
                if old.value is None and candidate.value_type:
                    update.update(value_type=candidate.value_type, value=candidate.value)
                entry = self._with_states(rag, old.model_copy(update=update))
                outcome = "merged" if entry != old else "unchanged"
            elif old is not None and candidate.origin == "web" and self._takes_over(old, candidate):
                # the key's manufacturer says another value than an entry no source of the manufacturer backs: its value
                # becomes the entry's, the old one a competing claim (a variant), nothing dropped (step 3a); any value
                # found here does so when the entry rests on another computer's file alone (part 5)
                entry, outcome = self._promote(rag, store, old, candidate, pid, now), "replaced"
            elif old is not None and candidate.origin == "web":
                # another value from a web page never replaces: it is a competing claim of the key
                entry, outcome = self._with_states(rag, self._compete(old, candidate)), "contested"
                if entry == old:
                    return RecordResult("unchanged", entry=old)
            else:
                if old is not None and old.status == "confirmed" and old.confirmed_by == "person":
                    copy = old.model_copy(update={"id": entry_id(old.key, now), "kind": "copy", "copied_from": old.id,
                                                  "copied_at": now})
                    self._put(rag, store, copy)
                entry = ArchiveEntry(id=pid, key=candidate.key, text=candidate.text, ground=candidate.ground,
                                     evidence=candidate.evidence, created=now,
                                     value_type=candidate.value_type, value=candidate.value or None,
                                     passages=merge_passages({}, candidate.passages, candidate.evidence),
                                     competing=archive_variants.kept_beside(
                                         old.competing if old is not None else [], candidate.value_type,
                                         candidate.value))
                outcome = "replaced" if old is not None else "created"
            sources = self.sources_of(entry)
            # a tool's result needs two domains for the ground "sources"; a web page's claim enters with one and waits,
            # unconfirmed, for more (the person is asked before it is used: maintainer, 2026-11-23)
            if entry.ground == "sources" and sources < (1 if candidate.origin == "web" else 2):
                return self._drop("the ground 'sources' needs at least two independent sources")
            entry = self.settled(entry)
            if (outcome == "unchanged" and old is not None and entry.status == old.status
                    and entry.confirmed_by == old.confirmed_by and entry.competing == old.competing):
                return RecordResult("unchanged", entry=old)
            entry = self._with_states(rag, self._with_origins(
                entry.model_copy(update={"updated": now, "independent_sources": sources})))
            self._put(rag, store, entry)
            return RecordResult(outcome if outcome != "unchanged" else "merged", entry=entry)

    def settled(self, entry: ArchiveEntry) -> ArchiveEntry:
        """`entry` with its independent sources and Ditto's own confirmations of it and its variants worked out again;
        the person's stay."""
        entry = entry.model_copy(update={"independent_sources": self.sources_of(entry)})
        if not (entry.status == "confirmed" and entry.confirmed_by == "person"):
            if self._contested(entry):
                entry = entry.model_copy(update={"status": "unconfirmed", "confirmed_by": None})
            elif entry.independent_sources >= self.needed():
                entry = entry.model_copy(update={"status": "confirmed", "confirmed_by": "ditto"})
        return archive_variants.settle(entry, self.needed(), self.origins.from_manufacturer)

    def _takes_over(self, old: ArchiveEntry, candidate: Checked) -> bool:
        """Whether `candidate` is the manufacturer's own claim of its key and `old` rests on no source of the
        manufacturer, or `old` rests on another computer's file alone and the person has not confirmed it."""
        if foreign_file(old) and old.confirmed_by != "person":
            return True
        return (self.origins.from_manufacturer(candidate.evidence, candidate.key)
                and not self.origins.from_manufacturer(checked_evidence(old), old.key))

    def _contested(self, entry: ArchiveEntry) -> bool:
        """Whether another value stops Ditto from confirming `entry`: any competing claim, unless the entry's value is
        the manufacturer's and no competing value is (the manufacturer is the standard, step 3a). A value that rests on
        another computer's file alone is no rival, unless the person confirmed it (part 5)."""
        rivals = [c for c in entry.competing if checked_evidence(c) or not c.evidence or c.confirmed_by == "person"]
        if not rivals:
            return False
        ours = self.origins.from_manufacturer(checked_evidence(entry), entry.key)
        return not ours or any(self.origins.from_manufacturer(checked_evidence(c), entry.key) for c in rivals)

    def _promote(self, rag: Any, store: Any, old: ArchiveEntry, candidate: Checked, pid: str,
                 now: str) -> ArchiveEntry:
        """The entry of `candidate`, the manufacturer's value, with `old` among its competing claims: a competing claim
        with the manufacturer's value joins the entry with its evidence; the old value is kept as a competing claim
        when it has a typed value and there is room, and as a copy when it has none, when there is no room or when the
        person had confirmed it, so nothing is dropped."""
        evidence, passages = list(candidate.evidence), dict(candidate.passages)
        states: Dict[str, str] = {}
        unchecked: Dict[str, str] = {}
        claims: List[CompetingClaim] = []
        for claim in old.competing:
            if claim.value_type == candidate.value_type and claim.value == candidate.value:
                evidence, unchecked = archive_foreign.joined(evidence, unchecked, claim.evidence, claim.unchecked)
                passages = {**claim.passages, **passages}
                states.update(claim.states)
            else:
                claims.append(claim)
        if len(claims) >= COMPETING_MAX and not foreign_file(old) and (place := archive_foreign.spare(claims)) >= 0:
            del claims[place]
        kept = old.value_type is not None and old.value is not None and len(claims) < COMPETING_MAX
        if kept:
            by_person = old.status == "confirmed" and old.confirmed_by == "person"
            claims.append(CompetingClaim(value_type=old.value_type, value=old.value, text=old.text,
                                         status="confirmed" if by_person else "unconfirmed",
                                         confirmed_by="person" if by_person else None,
                                         evidence=list(old.evidence), passages=dict(old.passages),
                                         states=dict(old.states), unchecked=dict(old.unchecked),
                                         independent_sources=old.independent_sources))
        if not kept or (old.status == "confirmed" and old.confirmed_by == "person"):
            copy = old.model_copy(update={"id": entry_id(old.key, now), "kind": "copy", "copied_from": old.id,
                                          "copied_at": now, "competing": []})
            self._put(rag, store, copy)
        return ArchiveEntry(id=pid, key=candidate.key, text=candidate.text, ground=candidate.ground,
                            evidence=evidence, created=now, value_type=candidate.value_type,
                            value=candidate.value or None, passages=merge_passages({}, passages, evidence),
                            states={a: s for a, s in states.items() if a in evidence}, unchecked=unchecked,
                            competing=claims)

    def _compete(self, old: ArchiveEntry, candidate: Checked) -> ArchiveEntry:
        """`old` with `candidate` among its competing claims: the same value as one of them adds its evidence there, a
        new one joins while there is room (COMPETING_MAX; one more is not kept, and the entry stays contested). A
        variant that rests on another computer's file alone makes way for it."""
        value_type = candidate.value_type
        if value_type is None:   # check() lets a web page's claim through only with a typed value
            raise ValueError("a competing claim needs a typed value")
        claims = list(old.competing)
        for i, claim in enumerate(claims):
            if claim.value_type == candidate.value_type and claim.value == candidate.value:
                evidence, unchecked = archive_foreign.joined(claim.evidence, claim.unchecked, candidate.evidence, {})
                passages = merge_passages(claim.passages, candidate.passages, evidence)
                unread = foreign_file(claim) and claim.confirmed_by != "person"
                same = claim.model_copy(update={"evidence": evidence, "passages": passages, "unchecked": unchecked,
                                                "text": candidate.text if unread else claim.text})
                claims[i] = same.model_copy(update={"independent_sources": self.sources_of(same)})
                break
        else:
            if len(claims) >= COMPETING_MAX and (place := archive_foreign.spare(claims)) >= 0:
                del claims[place]
            if len(claims) < COMPETING_MAX:
                passages = merge_passages({}, candidate.passages, candidate.evidence)
                claims.append(CompetingClaim(value_type=value_type, value=candidate.value,
                                             text=candidate.text, evidence=candidate.evidence, passages=passages,
                                             independent_sources=self.independent(candidate.evidence, passages)))
        return old.model_copy(update={"competing": claims})

    # --- reading ---------------------------------------------------------------------------------------------------

    def entries(self, *, status: str = "", kind: str = "entry") -> List[ArchiveEntry]:
        """Every entry (or copy, kind "copy"; "" for both), newest first; status "confirmed" or "unconfirmed" narrows."""
        def read(store: Any) -> List[ArchiveEntry]:
            out = [self._entry(r) for r in store.records(False) if (r.payload or {}).get("key")]
            return [e for e in out if (not kind or e.kind == kind) and (not status or e.status == status)]
        return sorted(self._run(read), key=lambda e: (e.updated, e.key), reverse=True)

    def get(self, entry_id_: str) -> Optional[ArchiveEntry]:
        def read(store: Any) -> Optional[ArchiveEntry]:
            found = store.retrieve([str(entry_id_)], with_vectors=False) if is_id(entry_id_) else []
            return self._entry(found[0]) if found and (found[0].payload or {}).get("key") else None
        return self._run(read)

    def read_keys(self, keys: List[str]) -> List[ArchiveEntry]:
        """The stored entries of these keys (one read by their ids, no search and no embedding: the pre-flight check's
        lessons, Core/build_lessons.py); a key without an entry is left out."""
        wanted = [k for k in dict.fromkeys(keys) if valid_key(k)]

        def read(store: Any) -> List[ArchiveEntry]:
            found = store.retrieve([entry_id(k) for k in wanted], with_vectors=False) if wanted else []
            return [self._entry(r) for r in found if (r.payload or {}).get("key") in wanted]
        return self._run(read)

    def resolve_id(self, text: str) -> str:
        """The id an `ids` text names: a whole id, or the beginning of one (six characters or more) that only one entry
        or copy has. ArchiveError for none or for several."""
        text = str(text or "").strip().lower()
        if is_id(text):
            return text
        if len(text) < 6:
            raise ArchiveError(say("kb.arch.id_short"))
        found = [e.id for e in self.entries(kind="") if e.id.startswith(text)]
        if not found:
            raise ArchiveError(say("kb.arch.id_none", id=text))
        if len(found) > 1:
            raise ArchiveError(say("kb.arch.id_many", count=len(found), id=text))
        return found[0]

    def copies(self, key: str) -> List[ArchiveEntry]:
        """The copies kept of `key`, newest first."""
        return [e for e in self.entries(kind="copy") if e.key == key]

    def search(self, query: str, limit: int = 5, *, confirmed_only: bool = False) -> List[SearchHit]:
        """Hybrid search (dense and keywords, fused) over the entries; a copy is never returned."""
        query = normalized(query)
        if not query:
            return []
        rag = self._rag()
        embedder, sparse = rag.models()
        dense = check_vectors([embedder.embed_query(query)], 1, embedder.dim, embedder.model_id)[0]
        keyword = sparse.embed_query(query)
        pool = max(limit * 3, 12)
        hits = self._run(lambda store: store.query(dense, keyword, pool))
        out: List[SearchHit] = []
        for hit in hits:
            if (hit.payload or {}).get("kind") == "copy" or not (hit.payload or {}).get("key"):
                continue
            entry = self._entry(type("Record", (), {"id": hit.id, "payload": hit.payload})())
            if confirmed_only and entry.status != "confirmed":
                continue
            out.append(SearchHit(entry, float(hit.score)))
            if len(out) >= limit:
                break
        return out

    def export_markdown(self, destination: Any) -> MarkdownExport:
        """The archive's export in its Markdown form (Core/archive_markdown.py): one file per topic in a new folder
        inside the existing folder `destination`; the archive is only read. Returns the MarkdownExport. Not offered
        with the Markdown vault (ArchiveError): the archive is Markdown there already, and a copy of it is a copy of
        its folder."""
        refusal = self.export_refusal()
        if refusal:
            raise ArchiveError(refusal)
        return write_markdown(self.entries(kind=""), destination, overview=self.overview())

    def export_refusal(self) -> str:
        """Why the archive is not exported as Markdown ("" when it is): with the Markdown vault it is Markdown already
        (the store service answers this to the person's process, which writes the export itself)."""
        rag = self._rag()
        if getattr(rag, "vault_mode", lambda: False)():
            return say("kb.arch.markdown", folder=rag.vault_dir / "archive")
        return ""

    def overview(self) -> Dict[str, Any]:
        """The numbers the CLI and the window show: entries, confirmed, copies, the level and what it needs."""
        everything = self.entries(kind="")
        entries = [e for e in everything if e.kind == "entry"]
        return {"entries": len(entries), "confirmed": sum(1 for e in entries if e.status == "confirmed"),
                "copies": len(everything) - len(entries), "level": self.level(), "needed": self.needed(),
                "dropped": self.dropped, "last_drop": self.last_drop}

    # --- snapshots (Core/archive_snapshots.py): only the person makes and restores them ------------------------------

    def snapshots(self) -> List[Any]:
        """The archive's snapshots (knowledge_snapshots.SnapshotFile), newest first."""
        return archive_snapshots.of_archive(list_snapshots(self._rag().snapshot_dir))

    def _save(self, rag: Any, name: str, before: str) -> str:
        made = rag.create_snapshot(name, before, alias=ARCHIVE_ALIAS)
        if not made:
            raise ArchiveError(say("kb.arch.snap_failed", why=getattr(rag, "last_error", "") or say("kb.see_log")))
        return str(made)

    def create_snapshot(self) -> str:
        """The person's snapshot of the whole archive; its name. ArchiveError while the archive is empty, SnapshotNoRoom
        when it does not fit on the disk."""
        rag = self._rag()

        def make(store: Any) -> str:
            if not store.count():
                raise ArchiveError(say("kb.arch.snap_empty"))
            return self._save(rag, archive_snapshots.new_name(), "")
        return self._run(make)

    def _snapshot_entries(self, name: str) -> Tuple[Any, Dict[str, Any], archive_snapshots.Points, List[ArchiveEntry]]:
        """The archive's snapshot `name`, checked completely: each point is a copy or an entry under its key's id."""
        from orchestrator.rag.store import StoredRecord
        found = archive_snapshots.find(self._rag().snapshot_dir, name)
        header, points = archive_snapshots.read(found.path)
        entries = []
        for point_id, payload in points:
            try:
                entry = self._entry(StoredRecord(point_id, payload))
            except ValueError:   # a field ArchiveEntry does not take
                entry = None
            if entry is None or not valid_key(entry.key) or not entry.text or not is_id(point_id) or (
                    entry.kind == "entry" and point_id != entry_id(entry.key)):
                raise ArchiveError(say("kb.snap.point", name=found.file_name))
            entries.append(entry)
        return found, header, points, entries

    def look_at_snapshot(self, name: str) -> archive_snapshots.SnapshotLook:
        """What the archive's snapshot `name` holds; nothing is changed."""
        found, header, _points, everything = self._snapshot_entries(name)
        entries = [e for e in everything if e.kind == "entry"]
        again = self._run(lambda store: archive_snapshots.embeds_again(header, store))
        return archive_snapshots.SnapshotLook(
            name=found.name, taken=found.taken, size_bytes=found.size_bytes, entries=len(entries),
            confirmed=sum(1 for e in entries if e.status == "confirmed"), copies=len(everything) - len(entries),
            model="" if header.get("store") == "vault" else str(header.get("embedding_model") or ""),
            embeds_again=again)

    def restore_snapshot(self, name: str) -> archive_snapshots.ArchiveRestored:
        """The person puts the whole archive back as the snapshot holds it, copies included. The snapshot is checked and
        what the archive holds now is saved (`archive_pre_restore_<time>`) before anything changes; SnapshotNoRoom when
        that does not fit, and nothing changes."""
        found, header, points, everything = self._snapshot_entries(name)
        rag = self._rag()

        def put_back(store: Any) -> Tuple[str, bool]:
            again = archive_snapshots.embeds_again(header, store)
            backup = self._save(rag, archive_snapshots.new_name(archive_snapshots.BEFORE_RESTORE),
                                say("kb.room.restore")) if store.count() else ""
            try:
                if again:
                    archive_snapshots.refill(rag, store, points, self._passage)
                else:
                    store.restore_file(found.path)
            except EmbeddingModelNotCached:   # nothing was removed yet
                raise
            except Exception as e:
                why = redacted(said_of(e))
                raise ArchiveError(say("kb.arch.snap_broke", name=name, why=why, backup=backup) if backup else
                                   say("kb.arch.snap_broke_empty", name=name, why=why)) from e
            return backup, again
        backup, again = self._run(put_back)
        entries = sum(1 for e in everything if e.kind == "entry")
        self.logger.warning(f"Ditto's archive was restored from the snapshot {found.name} ({len(everything)} texts; "
                            f"backup {backup or 'not needed'}).")
        return archive_snapshots.ArchiveRestored(found.name, backup, entries, len(everything) - entries, again)

    # --- a file of an archive (Core/archive_file.py, Core/archive_import.py): only the person takes one in -----------

    def _stored(self, store: Any) -> List[ArchiveEntry]:
        return [self._entry(r) for r in store.records(False) if (r.payload or {}).get("key")]

    def look_at_file(self, data: bytes, own: Optional[Any] = None) -> archive_import.FileLook:
        """Who signed the file and what each of its entries would do here; nothing is changed. `own`: the public half of
        the person's key, used only while the vault this archive asks holds none (it did not move into llmcf-store)."""
        found = archive_file.read(data, self._own_key() or own)
        return archive_import.plan(self, found, self._run(self._stored)).look

    def take_file(self, data: bytes, own: Optional[Any] = None) -> archive_import.FileTaken:
        """The person takes in the entries of a file: what the archive holds is saved first
        (`archive_pre_import_<time>`) and no entry is replaced; SnapshotNoRoom when that does not fit, and nothing
        changes. `own` as in look_at_file."""
        found = archive_file.read(data, self._own_key() or own)

        def take(store: Any) -> archive_import.FileTaken:
            with self._lock:
                ready = archive_import.plan(self, found, self._stored(store))
                backup = self._change_many(store, ready.changed, [], archive_snapshots.BEFORE_IMPORT,
                                           say("kb.room.import"))
                return archive_import.FileTaken(ready.look, backup)
        taken = self._run(take)
        self.logger.info(f"The file {found.name} was taken into Ditto's archive ({len(taken.look.steps)} entries; "
                         f"backup {taken.backup or 'not needed'}).")
        return taken

    def forget_file(self, name: str) -> archive_import.FileRemoved:
        """The person takes out what the file `name` of another computer brought (archive_foreign.files lists them),
        after a snapshot (`archive_pre_remove_<time>`): the entries that rest on it alone and its evidence, variants
        and facts in the others. ArchiveError when the archive holds nothing of it."""
        def remove(store: Any) -> archive_import.FileRemoved:
            with self._lock:
                gone, changed = archive_import.without(self, self._stored(store), str(name))
                if not gone and not changed:
                    raise ArchiveError(say("kb.file.not_here", name=name))
                backup = self._change_many(store, changed, gone, archive_snapshots.BEFORE_REMOVAL,
                                           say("kb.room.removal"))
                return archive_import.FileRemoved(str(name), backup, len(gone), len(changed))
        return self._run(remove)

    def _change_many(self, store: Any, changed: List[ArchiveEntry], gone: List[str], prefix: str, before: str) -> str:
        """Writes `changed` and deletes the ids `gone` in one step, after the snapshot whose name it returns ("" while
        the archive was empty or nothing changes). Every text is embedded before anything is written."""
        if not changed and not gone:
            return ""
        rag, now = self._rag(), self._clock()
        points = [(e.id, self._payload(self._with_origins(e.model_copy(update={"updated": now})), "")) for e in changed]
        ready = archive_snapshots.embedded(rag, store, points, self._passage)
        backup = self._save(rag, archive_snapshots.new_name(prefix), before) if store.count() else ""
        try:
            if ready:
                store.upsert(ready)
            if gone:
                store.delete_ids(gone)
        except Exception as e:
            why = redacted(said_of(e))
            raise ArchiveError(say("kb.file.broke", why=why, backup=backup) if backup else
                               say("kb.file.broke_empty", why=why)) from e
        return backup

    # --- the person's own actions (no tool of an AI calls these) --------------------------------------------------------

    def _change(self, entry_id_: str, change: Callable[[ArchiveEntry], ArchiveEntry]) -> ArchiveEntry:
        rag = self._rag()

        def write(store: Any) -> ArchiveEntry:
            found = store.retrieve([str(entry_id_)], with_vectors=False) if is_id(entry_id_) else []
            if not found or not (found[0].payload or {}).get("key"):
                raise ArchiveError(say("kb.arch.none", id=entry_id_))
            entry = change(self._entry(found[0]))
            entry = entry.model_copy(update={"updated": self._clock(), "independent_sources": self.sources_of(entry)})
            self._put(rag, store, entry)
            return entry
        return self._run(write)

    def _change_variant(self, entry_id_: str, value: str, update: Optional[Dict[str, Any]]) -> ArchiveEntry:
        """The entry's variant with this value changed by `update`, or removed (None)."""
        def apply(entry: ArchiveEntry) -> ArchiveEntry:
            index = archive_variants.index_of(entry, str(value or "").strip()) if entry.kind == "entry" else -1
            if index < 0:
                raise ArchiveError(say("kb.arch.no_variant", entry=entry.key, value=value))
            claim = entry.competing[index]
            return archive_variants.replaced(entry, index, None if update is None else claim.model_copy(update=update))
        return self._change(entry_id_, apply)

    def confirm_variant(self, entry_id_: str, value: str) -> ArchiveEntry:
        """The person confirms the entry's variant with this value: it holds for its case, beside the entry's value."""
        return self._change_variant(entry_id_, value, {"status": "confirmed", "confirmed_by": "person"})

    def unconfirm_variant(self, entry_id_: str, value: str) -> ArchiveEntry:
        """The person takes the confirmation of a variant back (the variant stays)."""
        return self._change_variant(entry_id_, value, {"status": "unconfirmed", "confirmed_by": None})

    def delete_variant(self, entry_id_: str, value: str) -> ArchiveEntry:
        """The person removes a variant with its evidence and facts; the entry stays."""
        return self._change_variant(entry_id_, value, None)

    def confirm(self, entry_id_: str) -> ArchiveEntry:
        """The person confirms an entry (whatever its ground and its sources)."""
        def apply(entry: ArchiveEntry) -> ArchiveEntry:
            if entry.kind != "entry":
                raise ArchiveError(say("kb.arch.copy"))
            return entry.model_copy(update={"status": "confirmed", "confirmed_by": "person"})
        return self._change(entry_id_, apply)

    def unconfirm(self, entry_id_: str) -> ArchiveEntry:
        """The person takes a confirmation back (the entry stays, unconfirmed)."""
        def apply(entry: ArchiveEntry) -> ArchiveEntry:
            if entry.kind != "entry":
                raise ArchiveError(say("kb.arch.copy_undo"))
            return entry.model_copy(update={"status": "unconfirmed", "confirmed_by": None})
        return self._change(entry_id_, apply)

    def delete(self, entry_id_: str) -> bool:
        """The person deletes an entry or a copy; True when it was there. Nothing else deletes an entry but a newer one."""
        def remove(store: Any) -> bool:
            found = store.retrieve([str(entry_id_)], with_vectors=False) if is_id(entry_id_) else []
            if not found or not (found[0].payload or {}).get("key"):
                return False
            store.delete_ids([str(entry_id_)])
            return True
        return self._run(remove)

    def accept_expert(self, entry_id_: str, sources: List[str], value: Optional[str] = None,
                      text: Optional[str] = None) -> ArchiveEntry:
        """The person accepts the expert's verdict on an entry (DESIGN, Ditto as the pilot, step 3c-4a): the person's
        confirmation (`confirmed_by: person`). Without `value` (or with the entry's own value) the expert's public https
        `sources` join the evidence (a merge); with another `value` and its sentence `text` the entry is replaced (an
        upsert: the new value, the new sentence and the expert's sources; its variants stay beside it), the old one kept
        as a copy with Undo when the person had confirmed it. Checked as every entry: a sentence that holds an address,
        a path or a secret is refused (ArchiveError), and nothing changes."""
        rag = self._rag()
        public = [s for s in dict.fromkeys(sources or []) if isinstance(s, str) and s.startswith("https://")
                  and valid_evidence(s)][:EVIDENCE_MAX]

        def write(store: Any) -> ArchiveEntry:
            found = store.retrieve([str(entry_id_)], with_vectors=False) if is_id(entry_id_) else []
            if not found or not (found[0].payload or {}).get("key") or (found[0].payload or {}).get("kind") == "copy":
                raise ArchiveError(say("kb.arch.none", id=entry_id_))
            old, now = self._entry(found[0]), self._clock()
            normal = normalize_value(old.value_type or "text", value) if value not in (None, "") else None
            if value not in (None, "") and normal is None:
                raise ArchiveError(say("kb.arch.type", type=old.value_type or 'text'))
            if normal is None or normal == old.value:
                evidence, unchecked = archive_foreign.joined(old.evidence, old.unchecked, public, {})
                entry = old.model_copy(update={"evidence": evidence, "unchecked": unchecked, "status": "confirmed",
                                               "confirmed_by": "person"})
            else:
                sentence = " ".join(str(text or "").split())
                if not sentence or private_reason(sentence):
                    raise ArchiveError(say("kb.arch.sentence_private", why=private_reason(sentence)) if sentence
                                       else say("kb.arch.sentence_empty"))
                if not public:
                    raise ArchiveError(say("kb.arch.source"))
                if old.status == "confirmed" and old.confirmed_by == "person":
                    copy = old.model_copy(update={"id": entry_id(old.key, now), "kind": "copy", "copied_from": old.id,
                                                  "copied_at": now})
                    self._put(rag, store, copy)
                entry = old.model_copy(update={"text": sentence[:TEXT_MAX], "value": normal, "evidence": public,
                                               "passages": {}, "unchecked": {}, "status": "confirmed",
                                               "confirmed_by": "person",
                                               "competing": archive_variants.kept_beside(
                                                   old.competing, old.value_type, normal)})
            entry = self._with_origins(entry.model_copy(update={"updated": now,
                                                                "independent_sources": self.sources_of(entry)}))
            self._put(rag, store, entry)
            return entry
        return self._run(write)

    def restore(self, entry: Dict[str, Any], copies: Optional[List[str]] = None) -> ArchiveEntry:
        """Puts an entry back as it was (`entry`: ArchiveEntry.model_dump of it, kept when the person accepted a
        correction of it; Core/knowledge_corrections.py): under its own id, with its own sentence, value, evidence and
        status, whatever stands there now. The copies of its key that the correction made (`copies`, their ids) are
        removed, since the entry they kept is the one that comes back. ArchiveError for something that is no entry."""
        try:
            old = ArchiveEntry.model_validate(entry)
        except (TypeError, ValueError):
            raise ArchiveError(say("kb.arch.invalid")) from None
        if old.kind != "entry" or old.id != entry_id(old.key):
            raise ArchiveError(say("kb.arch.restore_own"))
        rag = self._rag()

        def write(store: Any) -> ArchiveEntry:
            wanted = {str(i) for i in copies or []}
            made = [r.id for r in store.retrieve(sorted(wanted), with_vectors=False)
                    if (r.payload or {}).get("key") == old.key and (r.payload or {}).get("kind") == "copy"] \
                if wanted else []
            restored = old.model_copy(update={"updated": self._clock()})
            self._put(rag, store, restored)
            if made:
                store.delete_ids([str(i) for i in made])
            return self._with_origins(restored)
        return self._run(write)

    def undo(self, key: str) -> ArchiveEntry:
        """Undoes the newest replacement of `key`: the person's confirmed text becomes the entry again, as it was, and
        the newer text becomes the copy (with its own status). Without an entry (it was deleted since), the copy simply
        becomes the entry again."""
        rag = self._rag()

        def swap(store: Any) -> ArchiveEntry:
            copies = sorted((self._entry(r) for r in store.records(False)
                             if (r.payload or {}).get("key") == key and (r.payload or {}).get("kind") == "copy"),
                            key=lambda e: e.copied_at or "", reverse=True)
            if not copies:
                raise ArchiveError(say("kb.arch.no_undo", entry=key))
            copy, now = copies[0], self._clock()
            pid = entry_id(key)
            found = store.retrieve([pid], with_vectors=False)
            current = self._entry(found[0]) if found and (found[0].payload or {}).get("kind") != "copy" else None
            restored = copy.model_copy(update={"id": pid, "kind": "entry", "copied_from": None, "copied_at": None,
                                               "updated": now})
            self._put(rag, store, restored)
            if current is None:
                store.delete_ids([copy.id])
            else:
                newer = current.model_copy(update={"id": copy.id, "kind": "copy", "copied_from": pid,
                                                   "copied_at": now})
                self._put(rag, store, newer)
            return restored
        return self._run(swap)


__all__ = ["ArchiveError", "Candidate", "Checked", "DittoArchive", "RecordOutcome", "RecordResult", "SearchHit",
           "entry_id", "is_id", "normalized",
           "private_reason", "same_claim", "set_level"]
