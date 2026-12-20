#!/usr/bin/env python3
"""
Correcting with Ditto (DESIGN, the archive's row: Correcting with Ditto; decision of round 147).

The person controls what the knowledge base and Ditto's archive hold by reading them (the vault, or the archive's
Markdown export with Qdrant Edge) and changes them only by talking with Ditto. Ditto finds the wrong statement and
proposes the change with the tool `propose_knowledge_correction`; the person decides in the framework's own window,
never an AI alone. This module checks a proposal (`plan_excerpt`, `plan_archive`), carries out what the person
accepted (`apply_excerpt`, `apply_archive`), lists what was corrected (`records`) and undoes it (`undo`, the person's
alone, audited before anything changes).

- An excerpt of a page is corrected in place, an upsert of that one excerpt (RAGManager.correct_excerpt): only the
  wrong words are replaced, the excerpt is embedded again, and the source's own text stays in its field `correction`
  (rag/corrections.py). A re-crawl or a newer pack version with the same text gets the correction again; one whose
  text changed there no longer holds the corrected excerpt, and the list shows the correction as outdated.
- An archive entry is deleted, or replaced by the corrected value and sentence with public https sources
  (DittoArchive.accept_expert: the person's confirmation). The entry as it was is kept in the record, so Undo puts it
  back (DittoArchive.restore).

The record file `knowledge_corrections.json` (per-user folder, mode 0600, written under a lock) lists every correction
with what it changed, who proposed it, when the person decided and its state (applied or undone). It never holds the
person's talk: only the wrong words, the corrected words, the ground and where.
"""

import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional

from orchestrator.rag.corrections import CORRECTED_MAX, GROUND_MAX, WRONG_MAX
from orchestrator.utils.actors import is_person
from orchestrator.utils.file_lock import file_lock

FILE_NAME = "knowledge_corrections.json"
MAX_RECORDS = 2000
ID_PREFIX = "kc_"
KINDS = ("excerpt", "archive")
ARCHIVE_ACTIONS = ("delete", "correct")
Kind = Literal["excerpt", "archive"]
State = Literal["applied", "undone", "outdated"]
UNDO_EVENT = "knowledge_correction_undone"


class CorrectionError(ValueError):
    """A proposal that cannot be carried out, or an undo that cannot be done; nothing changed. The message names why,
    in words for the person and for the AI that proposed it."""


@dataclass(frozen=True)
class ExcerptPlan:
    """A checked proposal for one excerpt: where it is, the text the person is shown and what replaces what."""
    source: str
    chunk_index: int
    point_id: str
    section: str
    content: str
    wrong: str
    corrected: str
    ground: str

    @property
    def result(self) -> str:
        return self.content.replace(self.wrong, self.corrected)

    @property
    def occurrences(self) -> int:
        return self.content.count(self.wrong)


@dataclass(frozen=True)
class ArchivePlan:
    """A checked proposal for one archive entry: the entry as it is now and what happens to it."""
    entry: Any                 # schemas/archive.ArchiveEntry
    action: str                # delete or correct
    value: str = ""
    sentence: str = ""
    sources: tuple = ()
    ground: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _one_line(text: Any, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def _private(text: str, what: str) -> None:
    from orchestrator.Core.ditto_archive import private_reason
    reason = private_reason(text)
    if reason:
        raise CorrectionError(f"The {what} {reason[3:]}; nothing is stored that names this computer, a person or a "
                              "secret.")


def check_words(wrong: Any, corrected: Any, ground: Any) -> tuple:
    """(wrong, corrected, ground) as they are stored: wrong and corrected exactly as given (they are matched in the
    excerpt's text), the ground on one line. CorrectionError for empty, equal, too long or private words."""
    wrong, corrected = str(wrong or ""), str(corrected or "")
    ground = _one_line(ground, GROUND_MAX + 1)
    if not wrong.strip():
        raise CorrectionError("The wrong words are empty: copy them exactly from the excerpt.")
    if not corrected.strip():
        raise CorrectionError("The corrected words are empty.")
    if wrong == corrected:
        raise CorrectionError("The corrected words are the same as the wrong ones.")
    if len(wrong) > WRONG_MAX:
        raise CorrectionError(f"The wrong words are longer than {WRONG_MAX} characters: name the one wrong statement.")
    if len(corrected) > CORRECTED_MAX:
        raise CorrectionError(f"The corrected words are longer than {CORRECTED_MAX} characters.")
    if not ground:
        raise CorrectionError("A correction needs its ground: why the statement is wrong.")
    if len(ground) > GROUND_MAX:
        raise CorrectionError(f"The ground is longer than {GROUND_MAX} characters: one or two sentences.")
    _private(corrected, "corrected text")
    _private(ground, "ground")
    return wrong, corrected, ground


class KnowledgeCorrections:
    """The corrections of one installation. `rag_source` gives the knowledge base (RAGManager; None while it is
    switched off), `archive_source` Ditto's archive (DittoArchive)."""

    def __init__(self, state_dir: Path, rag_source: Callable[[], Optional[Any]],
                 archive_source: Callable[[], Optional[Any]], clock: Optional[Callable[[], str]] = None):
        self.state_dir = Path(state_dir)
        self.path = self.state_dir / FILE_NAME
        self._rag_source = rag_source
        self._archive_source = archive_source
        self._clock = clock or _now

    @classmethod
    def for_framework(cls, framework: Any) -> "KnowledgeCorrections":
        """The person's corrections in their own account for `framework` (once their data moved into llmcf-store,
        store_service.switch_over.corrections gives the service's)."""
        from orchestrator.Core.model_ranking import state_dir_of

        def rag():
            ensure = getattr(framework, "ensure_rag_manager", None)
            return ensure() if callable(ensure) else None

        def archive():
            found = getattr(framework, "ditto_archive", None)
            if found is not None:
                return found
            from orchestrator.Core.ditto_archive import DittoArchive
            return DittoArchive(rag, getattr(framework, "config", None))
        return cls(state_dir_of(framework), rag, archive)

    # --- the record file -----------------------------------------------------------------------------------------

    def _load(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as e:
            raise CorrectionError(f"The list of corrections cannot be read ({type(e).__name__}); nothing changed.") \
                from None
        items = data.get("corrections") if isinstance(data, dict) else None
        return [r for r in items if isinstance(r, dict) and str(r.get("id", "")).startswith(ID_PREFIX)] \
            if isinstance(items, list) else []

    def _save(self, items: List[Dict[str, Any]]) -> None:
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        tmp.unlink(missing_ok=True)
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "corrections": items[-MAX_RECORDS:]}, f, indent=1, sort_keys=True,
                      ensure_ascii=False)
        os.replace(tmp, self.path)

    def _lock(self):
        return file_lock(self.state_dir / f".{FILE_NAME}.lock", timeout=10)

    def _add(self, record: Dict[str, Any]) -> None:
        with self._lock():
            items = self._load()
            items.append(record)
            self._save(items)

    def _set(self, correction_id: str, **fields: Any) -> None:
        with self._lock():
            items = self._load()
            for item in items:
                if item.get("id") == correction_id:
                    item.update(fields)
            self._save(items)

    @staticmethod
    def new_id() -> str:
        return ID_PREFIX + secrets.token_hex(6)

    # --- the stores ----------------------------------------------------------------------------------------------

    def _rag(self) -> Any:
        rag = self._rag_source()
        if rag is None:
            raise CorrectionError("The knowledge base is switched off (setting enable_rag_knowledge); nothing can be "
                                  "corrected in it.")
        return rag

    def _archive(self) -> Any:
        archive = self._archive_source()
        if archive is None:
            raise CorrectionError("Ditto's archive is not available.")
        return archive

    # --- an excerpt ----------------------------------------------------------------------------------------------

    def plan_excerpt(self, source_id: str, chunk_index: int, wrong: Any, corrected: Any, ground: Any) -> ExcerptPlan:
        """Checks a proposal for one excerpt (CorrectionError: why not): the source and its excerpt exist, the excerpt
        carries no correction yet and holds the wrong words exactly, and the words are fit to store."""
        wrong, corrected, ground = check_words(wrong, corrected, ground)
        rag = self._rag()
        entry = rag.find_source(source_id)
        if entry is None:
            raise CorrectionError(f"There is no knowledge source '{source_id}'.")
        found = rag.excerpt(entry["source"], int(chunk_index))
        if found is None:
            raise CorrectionError(f"The source has no excerpt {chunk_index}; read it with read_knowledge_source.")
        if found["correction"]:
            raise CorrectionError(f"This excerpt carries a correction already ({found['correction'].get('id', '')}); "
                                  "the person undoes it first, then propose the whole correction.")
        if wrong not in found["content"]:
            raise CorrectionError("The excerpt does not hold the wrong words exactly as given: copy them from the "
                                  "excerpt (read_knowledge_source).")
        return ExcerptPlan(entry["source"], int(chunk_index), found["point_id"], found["section"], found["content"],
                           wrong, corrected, ground)

    def apply_excerpt(self, plan: ExcerptPlan, proposed_by: str, entry_id: str = "") -> Dict[str, Any]:
        """Carries out the correction the person accepted: the excerpt as it was shown (`plan.content`) is corrected
        in place, and the correction is recorded. Returns the record; CorrectionError when the excerpt changed since
        or cannot be written (nothing changed)."""
        from orchestrator.rag.errors import KnowledgeBaseError
        now, cid = self._clock(), self.new_id()
        correction = {"id": cid, "wrong": plan.wrong, "corrected": plan.corrected, "ground": plan.ground,
                      "entry": entry_id, "decided_by": "person", "decided_at": now, "proposed_by": proposed_by}
        try:
            self._rag().correct_excerpt(plan.point_id, plan.content, correction)
        except KnowledgeBaseError as e:
            raise CorrectionError(str(e)) from None
        record = {"id": cid, "kind": "excerpt", "state": "applied", "source": plan.source,
                  "chunk_index": plan.chunk_index, "point_id": plan.point_id, "section": plan.section,
                  "wrong": plan.wrong, "corrected": plan.corrected, "ground": plan.ground, "entry": entry_id,
                  "proposed_by": proposed_by, "decided_at": now}
        try:
            self._add(record)
        except Exception:
            try:   # the change is undone when it cannot be listed: a correction the person cannot see never stays
                self._rag().undo_excerpt_correction(plan.point_id, cid)
            except KnowledgeBaseError:
                pass
            raise
        return record

    # --- an archive entry ----------------------------------------------------------------------------------------

    def plan_archive(self, entry_id: str, action: str, value: Any = "", sentence: Any = "",
                     sources: Optional[List[str]] = None, ground: Any = "") -> ArchivePlan:
        """Checks a proposal for one archive entry (CorrectionError: why not): the entry exists and is not a copy;
        `correct` needs the corrected value, its plain sentence and at least one public https source."""
        from orchestrator.Core.ditto_archive import ArchiveError
        from orchestrator.rag.errors import KnowledgeBaseError
        from orchestrator.schemas.archive import valid_evidence
        if action not in ARCHIVE_ACTIONS:
            raise CorrectionError("An archive entry is deleted or corrected (action delete or correct).")
        ground = _one_line(ground, GROUND_MAX + 1)
        if not ground:
            raise CorrectionError("A correction needs its ground: why the entry is wrong.")
        if len(ground) > GROUND_MAX:
            raise CorrectionError(f"The ground is longer than {GROUND_MAX} characters: one or two sentences.")
        _private(ground, "ground")
        archive = self._archive()
        try:
            entry = archive.get(archive.resolve_id(str(entry_id or "")))
        except (ArchiveError, KnowledgeBaseError) as e:
            raise CorrectionError(f"The archive cannot be read: {e}") from None
        if entry is None or entry.kind != "entry":
            raise CorrectionError(f"There is no archive entry '{entry_id}' (a copy is not corrected; the person "
                                  "undoes a replacement in the archive window).")
        if action == "delete":
            return ArchivePlan(entry, action, ground=ground)
        text = _one_line(sentence, 1000)
        if not str(value or "").strip() or not text:
            raise CorrectionError("A corrected entry needs its value and one plain sentence that states it.")
        _private(text, "sentence")
        public = tuple(s for s in dict.fromkeys(sources or []) if isinstance(s, str) and s.startswith("https://")
                       and valid_evidence(s))
        if not public:
            raise CorrectionError("A corrected entry needs at least one public https source for its value.")
        return ArchivePlan(entry, action, str(value).strip(), text, public, ground)

    def apply_archive(self, plan: ArchivePlan, proposed_by: str) -> Dict[str, Any]:
        """Carries out what the person accepted for an archive entry: deleted, or replaced by the corrected value as
        the person's confirmation (DittoArchive.accept_expert). The entry as it was is kept in the record for Undo.
        CorrectionError when the entry changed since it was shown or cannot be written (nothing changed)."""
        from orchestrator.Core.ditto_archive import ArchiveError
        from orchestrator.rag.errors import KnowledgeBaseError
        archive, now, cid = self._archive(), self._clock(), self.new_id()
        current = archive.get(plan.entry.id)
        if current is None or current.model_dump() != plan.entry.model_dump():
            raise CorrectionError("The archive entry changed since it was shown; nothing was changed.")
        record = {"id": cid, "kind": "archive", "state": "applied", "action": plan.action,
                  "entry_id": plan.entry.id, "key": plan.entry.key, "wrong": plan.entry.text,
                  "corrected": plan.sentence, "value": plan.value, "sources": list(plan.sources),
                  "ground": plan.ground, "before": plan.entry.model_dump(mode="json"),
                  "proposed_by": proposed_by, "decided_at": now}
        self._add(record)
        try:
            copies = {c.id for c in archive.copies(plan.entry.key)}
            if plan.action == "delete":
                archive.delete(plan.entry.id)
            else:
                archive.accept_expert(plan.entry.id, list(plan.sources), plan.value, plan.sentence)
            made = sorted(c.id for c in archive.copies(plan.entry.key) if c.id not in copies)
        except (ArchiveError, KnowledgeBaseError) as e:
            self._drop(cid)
            raise CorrectionError(str(e)) from None
        if made:   # the copy of the person's confirmed text the correction kept: Undo removes it again
            self._set(cid, copies=made)
            record["copies"] = made
        return record

    def _drop(self, correction_id: str) -> None:
        with self._lock():
            self._save([r for r in self._load() if r.get("id") != correction_id])

    # --- the list and undo -----------------------------------------------------------------------------------------

    def records(self) -> List[Dict[str, Any]]:
        """Every correction, newest first, each with its state as it is now: applied, undone, or outdated (an
        excerpt that no longer carries it: the source's text changed with a re-crawl or a newer pack version, or the
        excerpt was removed with its source). The knowledge base is read only when an excerpt's state is asked."""
        items = self._load()
        applied = [r for r in items if r.get("kind") == "excerpt" and r.get("state") == "applied"]
        live: Dict[str, str] = {}
        if applied:
            try:
                live = self._rag().correction_ids([str(r.get("point_id") or "") for r in applied])
            except Exception:   # noqa: BLE001 - unreadable now: listed as recorded
                live = {str(r.get("point_id") or ""): str(r.get("id")) for r in applied}
        asked = {r.get("id") for r in applied}
        for record in items:
            if record.get("id") in asked and live.get(str(record.get("point_id") or "")) != record.get("id"):
                record["state"] = "outdated"
        return sorted(items, key=lambda r: str(r.get("decided_at") or ""), reverse=True)

    def get(self, correction_id: str) -> Optional[Dict[str, Any]]:
        return next((r for r in self.records() if r.get("id") == correction_id), None)

    def undo(self, correction_id: str, actor: str, audit: Any) -> Dict[str, Any]:
        """The person undoes a correction (GUI or terminal, never an AI: PermissionError): an excerpt gets the
        source's own words back, an archive entry comes back as it was. Recorded in the audit log first (RuntimeError
        without it: nothing undone). CorrectionError when there is nothing to undo."""
        from orchestrator.Core.ditto_archive import ArchiveError
        from orchestrator.rag.errors import KnowledgeBaseError
        if not is_person(actor):
            raise PermissionError("Only the person undoes a correction, in the GUI or at a terminal.")
        record = self.get(correction_id)
        if record is None:
            raise CorrectionError(f"There is no correction '{correction_id}'.")
        if record.get("state") != "applied":
            raise CorrectionError(f"The correction is {record.get('state')}: there is nothing to undo.")
        if audit is None or not callable(getattr(audit, "record", None)):
            raise RuntimeError("The audit log is not available, so the correction was not undone.")
        try:
            audit.record(actor, UNDO_EVENT, "framework", "person", "ok", approved=True,
                         arguments={"correction": correction_id, "kind": record.get("kind"),
                                    "where": record.get("source") or record.get("key") or ""},
                         detail="The person undid a correction of the knowledge base or the archive.")
        except Exception:  # noqa: BLE001 - the reason could name a host path
            raise RuntimeError("The audit log cannot record the undo; the correction was not undone.") from None
        try:
            if record.get("kind") == "excerpt":
                self._rag().undo_excerpt_correction(str(record.get("point_id") or ""), correction_id)
            else:
                self._archive().restore(record.get("before") or {}, copies=list(record.get("copies") or []))
        except (ArchiveError, KnowledgeBaseError) as e:
            raise CorrectionError(str(e)) from None
        self._set(correction_id, state="undone", undone_at=self._clock(), undone_by=actor)
        return {**record, "state": "undone"}


def summary_line(record: Dict[str, Any]) -> str:
    """One line for the list (CLI and window): id, state, where and what replaces what."""
    if record.get("kind") == "archive":
        where = f"archive {record.get('key', '')}"
        what = "deleted" if record.get("action") == "delete" else f"\"{record.get('wrong', '')}\" -> " \
                                                                  f"\"{record.get('corrected', '')}\""
    else:
        where = f"{record.get('source', '')} #{record.get('chunk_index', 0)}"
        what = f"\"{record.get('wrong', '')}\" -> \"{record.get('corrected', '')}\""
    return f"{record.get('id', '')} [{record.get('state', '')}] {where}: {what}"


__all__ = ["ARCHIVE_ACTIONS", "ArchivePlan", "CorrectionError", "ExcerptPlan", "FILE_NAME", "KINDS",
           "KnowledgeCorrections", "UNDO_EVENT", "check_words", "summary_line"]
