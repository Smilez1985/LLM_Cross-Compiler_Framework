#!/usr/bin/env python3
"""
The knowledge base inside the store service `llmcf-store`, step 2a of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts, step (2); decision round 149): reading (2a) and writing (2b).

The service keeps one `RAGManager` for each person, under the account llmcf, in that person's folder of its data root
(folders.py): the Qdrant Edge storage, the vault and the snapshots there are the service's, never the person's. The
embedding models are the service's own, in `.models` under its data root (no person's folder can have a name that
starts with a dot), and the service computes every vector itself; it downloads a model itself, only when the person
asks for it (`knowledge.models` with `download`), through the framework's own Hugging Face fetcher (Core/hf_hub, no
token, public addresses only), so no program of the person's account can exchange a model or hand in a vector.

The person's settings stay the person's: each request carries the knowledge base's settings the person chose
(SETTINGS), and the service checks every value before it uses it. A knowledge base on a Qdrant server (`qdrant_url`)
never comes here; it stays in the person's own process (the maintainer's decision of 2026-12-15).

Requests (each answers for the caller only; protocol.py, channel.py):

- `knowledge.status`: RAGManager.get_status.
- `knowledge.search` {query, limit, score_threshold, strict, rerank}: the hits as {score, content, source, metadata}.
- `knowledge.sources`: RAGManager.list_sources.
- `knowledge.read_source` {source, start, count}: {chunks, total}.
- `knowledge.export_source` {source}: {records}: that source's excerpts as RAGManager.export_records gives them (the
  source's own words, the correction named by its line, never this installation's bookkeeping), one source at a time,
  so a person's pages can be shared as a pack (CommunityManager.knowledge_share).
- `knowledge.snapshots`: the names of the snapshots.
- `knowledge.count`: how many excerpts the knowledge base holds.
- `knowledge.models` {download}: without download, {needed, gb} of the models the next use loads first; with it, the
  models are downloaded (unless offline) and loaded, with progress frames, {ready}.
- `knowledge.holding` / `knowledge.untagged` {holder}: what a holder (a pack, a crawl) holds, as RAGManager counts it.
- `knowledge.stop` {job}: ends the caller's own long call with that job token after its current step; {stopped}.
- `knowledge.corrections`: the person's corrections, newest first, each with its state as it is now
  (Core/knowledge_corrections.KnowledgeCorrections.records).
- `knowledge.correction_plan` {source, chunk_index, wrong, corrected, ground}: the checked proposal for one excerpt,
  {plan: {source, chunk_index, point_id, section, content, wrong, corrected, ground}}; the error `correction` says why
  it cannot be carried out.
- `knowledge.correction_archive_plan` {entry_id, action, value, sentence, sources, ground}: the checked proposal for
  one entry of Ditto's archive (action delete or correct), {plan: {entry, action, value, sentence, sources, ground}}
  with the entry as it is now; the error `correction` says why it cannot be carried out.
- `knowledge.snapshot_files`: every snapshot, oldest first, {name, file_name, path, size_bytes, modified, holds}
  (Core/knowledge_snapshots.list_snapshots of the person's snapshot folder in the service).
- `knowledge.snapshot_room` {estimate}: the room on the disk for the next snapshot (of `estimate` bytes, or as the
  knowledge base estimates it): {estimate, folder_bytes, verdict, free, sentence, line, warning}.
- `knowledge.snapshot_plan` {names}: the deletion plan of these snapshots (every one without names), {plan} (None
  when there are none); a name that is not a snapshot is the error `not_found`.
- `knowledge.snapshot_check` {name}: what an export checks its copy against, {sha256, size_bytes, private} (the
  count of private excerpts the snapshot's header names); `knowledge.snapshot_read` {name, offset, length}: at most
  SNAPSHOT_PART bytes of the snapshot from `offset` (base64), {data, size_bytes}, nothing at its end. The person's
  process writes the export from these parts and checks the copy (Core/knowledge_snapshots.export_snapshots with the
  client's source), so the export works even where the person cannot read their folder in the service. A name that is
  not a snapshot is the error `not_found`.
- `knowledge.clear_plan`: what emptying the knowledge base would delete (RAGManager.clear_plan: every collection,
  the active one with its number of excerpts), {plan} (None when nothing is stored).
- `knowledge.store_plan` {target}: what a change of store to `target` (qdrant-edge or vault) would do
  (Core/store_switch.plan): {plan: {source, target, points, target_points, model, model_download_gb, need_bytes,
  refusal, lines}}.
- `knowledge.trash` / `knowledge.trash_plan` {ids}: the service's own trash of the person (`.trash` and
  `tool_trash.json` in the person's folder; Core/trash.Trash), its entries and the plan to empty it.

Changes (each recorded in the person's AUDIT_FILE with the caller, the request's fields and the outcome; a text only
by its length and sha256):

- `knowledge.ingest_document` {source, content, metadata, replace, private}: {stored}. The person's text is outside
  text, always cleaned (RAGManager.ingest_document with outside); it never claims to be one of the framework's own
  documents (`code:`, `internal_code`).
- `knowledge.ingest_page` {page: {content, metadata, hidden_removed}, root_url, topic}: a page the crawler read in the
  person's process, {count}.
- `knowledge.index_docs` {include_code, job}: the framework's own documents, read by the service from its own
  installation, with a snapshot first and progress per file; {result} as RAGManager.ingest_codebase returns it.
- `knowledge.release` {holder, sources}: the holder lets go of its excerpts (of the sources named, or all);
  `knowledge.pack_leftovers` {holder, keep_sha256}: of an older version of a pack. {released, removed}.
- `knowledge.snapshot_create` {name, before}: the snapshot taken before a change (a Deep Ingest), {snapshot}: its
  name, None while the knowledge base is empty; the error `snapshot_no_room` when it does not fit on the disk.
- `knowledge.correct` {source, chunk_index, wrong, corrected, ground, content, proposed_by, entry}: the correction the
  person accepted (`source`: the source's address as the plan names it), checked again here and carried out only on
  the excerpt's text the person was shown (`content`); {correction}: its record in the person's record of
  corrections (knowledge_corrections.json in the person's folder).
- `knowledge.correct_archive` {entry_id, action, value, sentence, sources, ground, shown, proposed_by}: the
  correction of an archive entry the person accepted, checked again here and carried out only when the entry is still
  the one the person was shown (`shown`: the entry as the plan named it); the entry as it was is kept in the record of
  corrections, so its undo puts it back. {correction}.
- `knowledge.correction_undo` {id, actor}: the person undoes a correction (actor `gui` or `cli`; anything else is the
  error `not_person`); written to the record of changes before anything changes (the error `no_audit` when it cannot
  be). {correction}.

- `knowledge.snapshot_restore` {name, backup, job}: replaces the knowledge base with the snapshot, after the backup of
  what it holds now (RAGManager.restore_snapshot); `knowledge.stop` with the job token before the knowledge base is
  replaced cancels it. {restored, backup, chunks, problem, blocker}.
- `knowledge.snapshot_delete` {names, mode, actor, channel, plan_sha256}: exactly the snapshots of the plan the person
  accepted in the framework's own window (actor and channel as Core/deletion.AcceptedDeletion takes them), into the
  service's trash or for good; the plan is built again here and must have the accepted sha256 (the error
  `plan_changed` otherwise); recorded before anything goes (Core/knowledge_snapshots.delete_snapshots).
  {done, freed_bytes, trash_ids, failed, remaining}.
- `knowledge.trash_restore` {id, actor}: an entry of the service's trash goes back where it was, {restored}: its name.
- `knowledge.trash_empty` {ids, actor, channel, plan_sha256}: the trash entries of the accepted plan are deleted for
  good, recorded first (Trash.empty). {deleted, freed_bytes, failed, remaining}. A failure of the trash is the
  error `trash` with Trash's own text.
- `knowledge.clear` {names, mode, actor, channel, plan_sha256}: empties the knowledge base, exactly the collections of
  the plan the person accepted (built again here, the error `plan_changed` otherwise); only the person (the error
  `not_person` for anything else), after the snapshot pre_clear_<time> of the active collection (the error
  `snapshot_no_room` when it does not fit), recorded before anything goes (RAGManager.clear_knowledge_base).
  {done, snapshot, problem, emptied}.
- `knowledge.store_switch` {target, actor}: the change of store the person accepted (actor `gui` or `cli`; anything
  else is the error `not_person`): everything is taken over into `target` and checked (Core/store_switch.switch,
  with progress frames {phase, done, total}), but the setting knowledge_store stays the person's: the record is kept
  as pending (`knowledge_store_switch.pending.json` in the person's folder). {record}. The error `switch_failed` with
  store_switch's own text when it did not happen; the store in use stays as it was.
- `knowledge.store_switched` {to, actor}: after the person's process saved the setting, a request that carries the
  new store (knowledge_store == to) makes the pending record the record of the last change
  (store_switch.confirm_pending); {record}; the error `not_found` when no change to `to` is pending.

Ditto's archive is served here too (archive.py: the requests `archive.*`, with the same settings, failures and record
of changes; the person's own actions on it are recorded before they change anything), and the person's corrections
cover its entries.

A failure of the knowledge base answers the error `knowledge` (or `model_missing` when a model is not on this
computer yet) with RAGManager's own message, which names no other person's data.
"""

import hashlib
import json
import logging
import math
import os
import threading
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import Caller, Progress
from orchestrator.utils.said import pack, redacted, said_of, say

logger = logging.getLogger("llmcf-store")

MODELS_FOLDER = ".models"
E_KNOWLEDGE = "knowledge"
E_MODEL_MISSING = "model_missing"
E_SNAPSHOT_NO_ROOM = "snapshot_no_room"   # the snapshot before a change does not fit on the disk (its blocker)
E_CORRECTION = "correction"     # a correction that cannot be carried out or undone (CorrectionError's text)
E_NOT_PERSON = "not_person"     # only the person undoes a correction (PermissionError)
E_NO_AUDIT = "no_audit"         # the record of changes cannot take the change, so nothing was changed
E_PLAN_CHANGED = "plan_changed" # what would be deleted changed since the person saw the list (Core/deletion)
E_NOT_FOUND = "not_found"       # a snapshot name the person's snapshot folder does not hold
E_TRASH = "trash"               # the service's trash refused (Core/trash.TrashError's text)
E_SWITCH = "switch_failed"      # a change of store that did not happen (Core/store_switch.SwitchFailed's text)
E_ARCHIVE = "archive"           # Ditto's archive cannot do what was asked (Core/ditto_archive.ArchiveError's text)
# The record of the changes of a person's knowledge base, in that person's folder (tools/audit.AuditLog: a hash chain;
# the folder is the service's, the person reads it).
AUDIT_FILE = "knowledge-audit.sqlite"
READ_OPS = ("knowledge.status", "knowledge.search", "knowledge.sources", "knowledge.read_source",
            "knowledge.export_source", "knowledge.snapshots",
            "knowledge.count", "knowledge.models", "knowledge.holding", "knowledge.untagged", "knowledge.stop",
            "knowledge.corrections", "knowledge.correction_plan", "knowledge.snapshot_files", "knowledge.snapshot_room",
            "knowledge.snapshot_plan", "knowledge.snapshot_check", "knowledge.snapshot_read", "knowledge.trash",
            "knowledge.trash_plan", "knowledge.clear_plan", "knowledge.store_plan", "knowledge.correction_archive_plan")
WRITE_OPS = ("knowledge.ingest_document", "knowledge.ingest_page", "knowledge.index_docs", "knowledge.release",
             "knowledge.pack_leftovers", "knowledge.snapshot_create", "knowledge.correct", "knowledge.correction_undo",
             "knowledge.snapshot_restore", "knowledge.snapshot_delete", "knowledge.trash_restore",
             "knowledge.trash_empty", "knowledge.clear", "knowledge.store_switch", "knowledge.store_switched",
             "knowledge.correct_archive")
OPS = READ_OPS + WRITE_OPS
# What only the framework's own documents carry (rag_manager.source_kind "docs"; ingest_codebase writes them).
FRAMEWORK_SOURCE = "code:"
FRAMEWORK_TYPE = "internal_code"
# The settings of the knowledge base a request may carry, and the type each must have.
SETTINGS: Dict[str, Tuple[type, ...]] = {
    "knowledge_store": (str,), "rag_embedding_model": (str,), "rag_reranker": (str,), "rag_rerank_default": (bool,),
    "rag_rerank_min_score": (float, int), "rag_model_idle_minutes": (int,), "offline_mode": (bool,),
    "ditto_archive_security": (str,),
}
STORES = ("qdrant-edge", "vault")
MAX_TEXT = 4000
MAX_LIMIT = 50
MAX_SOURCE = 2048
MAX_SOURCES = 100_000
MAX_CONTENT = 16 * 1024 * 1024   # characters of one document or page
# Bytes of a snapshot one `knowledge.snapshot_read` answers: as base64 (4/3 of it) well inside protocol.MAX_MESSAGE.
SNAPSHOT_PART = 512 * 1024


class BadRequest(ValueError):
    """A request's field is not what the service takes."""


class NoAudit(RuntimeError):
    """The record of changes cannot take a change it must hold first (an undo, a deletion): nothing was changed."""


class NotFound(ValueError):
    """A snapshot name the person's snapshot folder does not hold."""


def check_settings(raw: Any) -> Dict[str, Any]:
    """The settings a request carries, each checked: only the knowledge base's own (SETTINGS), with its type and a
    value the service takes. BadRequest otherwise."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise BadRequest("settings must be an object")
    settings: Dict[str, Any] = {}
    for key, value in raw.items():
        types = SETTINGS.get(key)
        if types is None:
            raise BadRequest(f"the setting {str(key)[:40]!r} is not one of the knowledge base")
        if value is None:
            continue
        if not isinstance(value, types) or (bool not in types and isinstance(value, bool)):
            raise BadRequest(f"the setting {key} has the wrong type")
        if isinstance(value, str) and (len(value) > 200 or not value.isprintable()):
            raise BadRequest(f"the setting {key} is not a value the service takes")
        if isinstance(value, float) and not math.isfinite(value):
            raise BadRequest(f"the setting {key} is not a number")
        settings[key] = value
    store = settings.get("knowledge_store")
    if store is not None and str(store).strip().lower() not in STORES:
        raise BadRequest("knowledge_store is qdrant-edge or vault")
    idle = settings.get("rag_model_idle_minutes")
    if idle is not None and not 0 <= idle <= 24 * 60:
        raise BadRequest("rag_model_idle_minutes is 0 to 1440")
    level = settings.get("ditto_archive_security")
    if level is not None:
        from orchestrator.schemas.archive import LEVELS
        if str(level).strip().lower() not in LEVELS:
            raise BadRequest(f"ditto_archive_security is {', '.join(LEVELS)}")
    return settings


def _text(request: Dict[str, Any], key: str, *, limit: int = MAX_TEXT, empty: bool = False) -> str:
    value = request.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise BadRequest(f"{key} must be a text of at most {limit} characters")
    return value


def _number(request: Dict[str, Any], key: str, default: int, low: int, high: int) -> int:
    value = request.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise BadRequest(f"{key} must be a whole number from {low} to {high}")
    return value


def _flag(request: Dict[str, Any], key: str, allow_none: bool = False) -> Optional[bool]:
    value = request.get(key)
    if value is None and allow_none:
        return None
    if value is None:
        return False
    if not isinstance(value, bool):
        raise BadRequest(f"{key} must be true or false")
    return value


def plain(value: Any) -> Any:
    """`value` as JSON can carry it: what JSON cannot (a path, a date, a numpy number) as its text; a number that is
    not finite as None."""
    return json.loads(json.dumps(value, default=str, allow_nan=True),
                      parse_constant=lambda _name: None)


class PersonConfig(dict):
    """The settings of one person's knowledge base inside the service: the person's choices from the last request,
    the service's own models folder, and the person's folder as the state folder. `revision(key)` counts the changes
    of a setting, as ConfigManager does, so RAGManager notices a change of the reranker. `in_service`: this knowledge
    base IS the moved one (RAGManager refuses only the person's own old copy once their data moved)."""

    in_service = True

    def __init__(self, folder: Path, models_dir: Path):
        super().__init__(models_dir=str(models_dir))
        self.user_state_dir = Path(folder)
        self._revisions: Dict[str, int] = {}

    def take(self, settings: Dict[str, Any]) -> List[str]:
        """The request's settings; the keys that changed."""
        changed = []
        for key in SETTINGS:
            value = settings.get(key)
            if self.get(key) != value:
                changed.append(key)
                self._revisions[key] = self._revisions.get(key, 0) + 1
                if value is None:
                    self.pop(key, None)
                else:
                    self[key] = value
        return changed

    def set(self, key: str, value: Any) -> bool:
        """As ConfigManager.set, in memory only (Core/store_switch opens each side as itself this way)."""
        if self.get(key) != value:
            self._revisions[key] = self._revisions.get(key, 0) + 1
        self[key] = value
        return True

    def revision(self, key: str) -> int:
        return self._revisions.get(key, 0)


class _ServiceFramework:
    """What RAGManager reads of a framework, inside the service: the settings, the installation's folder and paths
    as they are (the models folder is absolute)."""

    def __init__(self, config: PersonConfig, installation: Path):
        self.config = config
        self.info = SimpleNamespace(installation_path=str(installation))

    @staticmethod
    def resolve_path(path: Any) -> Path:
        return Path(str(path))


Factory = Callable[[_ServiceFramework], Any]


def _default_factory(framework: _ServiceFramework) -> Any:
    from orchestrator.Core.rag_manager import RAGManager
    return RAGManager(framework)


def installation_folder() -> Path:
    """The folder of the installation the service runs from (its code, read only)."""
    return Path(__file__).resolve().parents[2]


def prepare_models_folder(data_root: Path) -> Path:
    """The service's own models folder under its data root, only for its account (0700 on Linux; on Windows the data
    root's rights, which only SYSTEM, the administrators and the account have). Hugging Face's own folders point
    there as well, so nothing is written to a home folder the service does not have."""
    folder = Path(data_root) / MODELS_FOLDER
    folder.mkdir(mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, 0o700)
    os.environ["HF_HOME"] = str(folder / "huggingface")
    os.environ.setdefault("XDG_CACHE_HOME", str(folder / "cache"))
    return folder


class _Person:
    """What the service keeps for one person: the settings, the RAGManager, Ditto's archive over it, the record of
    changes (AUDIT_FILE in the person's folder), the record of corrections (knowledge_corrections.json there) and the
    stop signals of the long calls running for that person."""

    def __init__(self, folder: Path, config: PersonConfig, manager: Any,
                 own_key: Callable[[], Optional[Any]] = lambda: None):
        self.folder, self.config, self.manager = Path(folder), config, manager
        self.own_key = own_key   # the public half of the person's signing key in the service's vault
        self.jobs: Dict[str, threading.Event] = {}
        self._audit: Any = None
        self._corrections: Any = None
        self._trash: Any = None
        self._archive: Any = None
        from orchestrator.store_service.move import new_lock
        self.move_lock = new_lock()   # one move, part or upload of this person at a time (move.py)

    def archive(self) -> Any:
        """Ditto's archive (Core/ditto_archive.DittoArchive) in the person's knowledge base in the service, with the
        person's level from the request's settings and the installation's source table and project manifest; one for
        the person, so its count of dropped offers runs on (archive.py)."""
        if self._archive is None:
            from orchestrator.Core.ditto_archive import DittoArchive
            self._archive = DittoArchive(lambda: self.manager, self.config, own_key=self.own_key)
        return self._archive

    def trash(self) -> Any:
        """The service's own trash of the person (Core/trash.Trash in the person's folder: `.trash` and
        `tool_trash.json`), which only the service writes; its restores and its emptying go to the record of changes.
        Its index is not signed: no program of the person's account can write the folder."""
        if self._trash is None:
            from orchestrator.Core.trash import Trash
            self._trash = Trash(self.folder, audit=self.audit())
        return self._trash

    def corrections(self) -> Any:
        """The person's corrections (Core/knowledge_corrections.KnowledgeCorrections) over this knowledge base and
        Ditto's archive in it; the undo of an archive correction puts the entry back here (DittoArchive.restore)."""
        if self._corrections is None:
            from orchestrator.Core.knowledge_corrections import KnowledgeCorrections
            self._corrections = KnowledgeCorrections(self.folder, lambda: self.manager, self.archive)
        return self._corrections

    def audit(self) -> Any:
        if self._audit is None:
            from orchestrator.tools.audit import AuditLog
            self._audit = AuditLog(self.folder / AUDIT_FILE)
        return self._audit


class KnowledgeHost:
    """One RAGManager for each person, made at that person's first request; the knowledge requests (module text)."""

    def __init__(self, data_root: Path, *, factory: Optional[Factory] = None, installation: Optional[Path] = None):
        self.data_root = Path(data_root)
        self.models_dir = self.data_root / MODELS_FOLDER
        self.installation = Path(installation) if installation is not None else installation_folder()
        self._factory = factory or _default_factory
        self._people: Dict[str, _Person] = {}
        self._lock = threading.Lock()
        # which key is the person's own, for a file of Ditto's archive: StoreService asks its vault; None without one
        self.own_key: Callable[[Caller, Path], Optional[Any]] = lambda caller, folder: None

    def _person(self, caller: Caller, folder: Path, settings: Dict[str, Any]) -> _Person:
        with self._lock:
            known = self._people.get(caller.id)
            if known is None or known.folder != Path(folder):
                config = PersonConfig(folder, self.models_dir)
                known = _Person(folder, config, self._factory(_ServiceFramework(config, self.installation)),
                                lambda: self.own_key(caller, Path(folder)))
                self._people[caller.id] = known
            changed = known.config.take(settings)
        if "knowledge_store" in changed:
            # Another store than the last request's: the one open now is let go of, so this request opens its own.
            lock, close = getattr(known.manager, "_lock", None), getattr(known.manager, "_close_client", None)
            if lock is not None and callable(close):
                with lock:
                    close()
        return known

    def manager(self, caller: Caller, folder: Path, settings: Dict[str, Any]) -> Any:
        """The caller's RAGManager, with the settings of this request."""
        return self._person(caller, folder, settings).manager

    def close(self) -> None:
        with self._lock:
            people, self._people = list(self._people.values()), {}
        for person in people:
            for stop in list(person.jobs.values()):
                stop.set()
            close = getattr(person.manager, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:  # noqa: BLE001 - stopping the service never fails over one person's storage
                    pass

    def handle(self, caller: Caller, folder: Path, request: Dict[str, Any], progress: Progress) -> Dict[str, Any]:
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.ditto_archive import ArchiveError
        from orchestrator.Core.knowledge_corrections import CorrectionError
        from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
        from orchestrator.Core.store_switch import SwitchFailed
        from orchestrator.Core.trash import TrashError
        from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
        from orchestrator.store_service import archive, move
        op = str(request.get("op"))
        person: Optional[_Person] = None
        try:
            settings = check_settings(request.get("settings"))
            person = self._person(caller, folder, settings)
            if op in WRITE_OPS or op in archive.WRITE_OPS or op in move.WRITE_OPS:
                return protocol.answer(**self._write(caller, person, op, request, progress))
            return protocol.answer(**self._serve(op, person, request, progress))
        except BadRequest as e:
            return protocol.failure(protocol.E_PROTOCOL, str(e))
        except move.MoveFailed as e:
            return protocol.failure(e.code, redacted(said_of(e)))
        except EmbeddingModelNotCached as e:
            return protocol.failure(E_MODEL_MISSING, redacted(said_of(e)))
        except SnapshotNoRoom as e:
            return protocol.failure(E_SNAPSHOT_NO_ROOM, redacted(said_of(e)))
        except CorrectionError as e:
            return protocol.failure(E_CORRECTION, redacted(said_of(e)))
        except PermissionError as e:
            return protocol.failure(E_NOT_PERSON, redacted(said_of(e)))
        except NoAudit as e:
            return protocol.failure(E_NO_AUDIT, redacted(said_of(e)))
        except PlanChanged as e:
            return protocol.failure(E_PLAN_CHANGED, redacted(said_of(e)))
        except NotFound as e:
            return protocol.failure(E_NOT_FOUND, redacted(said_of(e)))
        except TrashError as e:
            return protocol.failure(E_TRASH, redacted(said_of(e)), case=e.code)
        except SwitchFailed as e:
            return protocol.failure(E_SWITCH, redacted(said_of(e)))
        except ArchiveError as e:
            return protocol.failure(E_ARCHIVE, redacted(said_of(e)))
        except KnowledgeBaseError as e:
            return protocol.failure(E_KNOWLEDGE, redacted(said_of(e)))

    # --- reading ---

    @staticmethod
    def _serve(op: str, person: _Person, request: Dict[str, Any], progress: Progress) -> Dict[str, Any]:
        if op.startswith("archive."):
            from orchestrator.store_service import archive
            return archive.serve(op, person.archive(), request)
        if op.startswith("knowledge.move_"):
            from orchestrator.store_service import move
            return move.serve(op, person, request)
        manager = person.manager
        if op == "knowledge.status":
            return {"status": plain(manager.get_status())}
        if op == "knowledge.search":
            threshold = request.get("score_threshold")
            if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                                          or not math.isfinite(threshold)):
                raise BadRequest("score_threshold must be a number")
            hits = manager.search(_text(request, "query"), limit=_number(request, "limit", 3, 1, MAX_LIMIT),
                                  score_threshold=threshold, strict=bool(_flag(request, "strict")),
                                  rerank=_flag(request, "rerank", allow_none=True))
            return {"hits": [plain({"score": h.score, "content": h.content, "source": h.source,
                                    "metadata": h.metadata}) for h in hits]}
        if op == "knowledge.sources":
            return {"sources": [{**plain(entry), **{key: pack(entry[key]) for key in ("share_reason",) if key in entry}}
                                for entry in manager.list_sources()]}   # the reason in either language
        if op == "knowledge.read_source":
            chunks, total = manager.read_source(_text(request, "source", limit=MAX_SOURCE),
                                                start=_number(request, "start", 0, 0, 10_000_000),
                                                count=_number(request, "count", 5, 1, 200))
            return {"chunks": plain(chunks), "total": int(total)}
        if op == "knowledge.export_source":
            return {"records": plain(list(manager.export_records(_text(request, "source", limit=MAX_SOURCE))))}
        if op == "knowledge.snapshots":
            return {"snapshots": [str(name) for name in manager.list_snapshots()]}
        if op == "knowledge.count":
            return {"count": int(manager.chunk_count())}
        if op == "knowledge.holding":
            return {"holding": plain(manager.holding(_text(request, "holder", limit=MAX_SOURCE)))}
        if op == "knowledge.untagged":
            return {"untagged": plain(manager.untagged(_text(request, "holder", limit=MAX_SOURCE)))}
        if op == "knowledge.stop":
            stop = person.jobs.get(_text(request, "job", limit=64))
            if stop is not None:
                stop.set()
            return {"stopped": stop is not None}
        if op == "knowledge.models":
            if not _flag(request, "download"):
                needed, gb = manager.embedding_download()
                return {"needed": needed, "gb": float(gb)}
            progress(phase="models")
            return {"ready": bool(manager.prepare_models())}
        if op == "knowledge.corrections":
            return {"corrections": plain(person.corrections().records())}
        if op == "knowledge.correction_plan":
            plan = person.corrections().plan_excerpt(*_correction_fields(request))
            return {"plan": {field: getattr(plan, field) for field in PLAN_FIELDS}}
        if op == "knowledge.correction_archive_plan":
            plan = person.corrections().plan_archive(*_archive_correction_fields(request))
            return {"plan": _archive_plan(plan)}
        if op == "knowledge.snapshot_files":
            from orchestrator.Core.knowledge_snapshots import list_snapshots
            return {"snapshots": [{"name": f.name, "file_name": f.file_name, "path": str(f.path),
                                   "size_bytes": f.size_bytes, "modified": f.modified, "holds": f.holds}
                                  for f in list_snapshots(Path(manager.snapshot_dir))]}
        if op == "knowledge.snapshot_room":
            return {"room": _room(manager, request)}
        if op == "knowledge.snapshot_plan":
            from orchestrator.Core.knowledge_snapshots import snapshot_plan
            names = _names(request, "names", allow_none=True)
            try:
                plan = snapshot_plan(Path(manager.snapshot_dir), names)
            except ValueError as e:
                raise NotFound(said_of(e)) from None
            return {"plan": plan.model_dump(mode="json") if plan is not None else None}
        if op == "knowledge.snapshot_check":
            from orchestrator.Core.knowledge_snapshots import private_in_snapshot
            from orchestrator.utils.helpers import sha256_file
            snap = _snapshot(manager, request)
            try:
                return {"sha256": sha256_file(snap.path, follow_links=False), "size_bytes": snap.path.stat().st_size,
                        "private": private_in_snapshot(snap.path)}
            except OSError as e:
                raise NotFound(say("storesvc.snapshot_unread", name=snap.name, error=type(e).__name__)) from None
        if op == "knowledge.snapshot_read":
            return _snapshot_part(_snapshot(manager, request), request)
        if op == "knowledge.clear_plan":
            plan = manager.clear_plan()
            return {"plan": plan.model_dump(mode="json") if plan is not None else None}
        if op == "knowledge.store_plan":
            from orchestrator.Core.store_switch import plan as store_plan
            found = store_plan(manager, _text(request, "target", limit=32))
            return {"plan": {"source": found.source, "target": found.target, "points": dict(found.points),
                             "target_points": dict(found.target_points), "model": found.model,
                             "model_download_gb": float(found.model_download_gb), "need_bytes": int(found.need_bytes),
                             **protocol.why(found.refusal, "refusal"), "lines": found.lines()}}
        if op == "knowledge.trash":
            trash = person.trash()
            return {"entries": [{**e.model_dump(mode="json"), "present": trash.present(e)} for e in trash.entries()]}
        if op == "knowledge.trash_plan":
            plan = person.trash().plan(_names(request, "ids", allow_none=True))
            return {"plan": plan.model_dump(mode="json") if plan is not None else None}
        raise BadRequest(f"{protocol.SERVICE_NAME} knows no request {op[:40]!r}")

    # --- writing (2b): each change through the knowledge base's rules, and recorded ---

    def _write(self, caller: Caller, person: _Person, op: str, request: Dict[str, Any],
               progress: Progress) -> Dict[str, Any]:
        """A change of the person's knowledge base; each one is recorded in the person's AUDIT_FILE, whether it
        succeeded or not (the content itself never: only how long it was and its sha256). A reply's `note` (how an
        archive offer ended) goes to the record only, as its detail."""
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.knowledge_corrections import CorrectionError
        from orchestrator.Core.trash import TrashError
        from orchestrator.rag.errors import KnowledgeBaseError
        arguments, run = self._prepare(person, op, request, progress, caller)
        try:
            reply = run()
        except (KnowledgeBaseError, CorrectionError, PermissionError, NoAudit, PlanChanged, NotFound, TrashError) as e:
            self._record(caller, person, op, arguments, "error", str(e))
            raise
        note = str(reply.pop("note", "") or "")
        problem = str(reply.get("problem") or "")
        if not problem and reply.get("stored") is False:
            problem = "nothing was stored: the text holds nothing to store"
            self._record(caller, person, op, arguments, "ok", problem)
            return reply
        self._record(caller, person, op, arguments, "error" if problem else "ok", problem or note)
        return reply

    @staticmethod
    def _record(caller: Caller, person: _Person, op: str, arguments: Dict[str, Any], outcome: str,
                detail: str) -> None:
        try:
            person.audit().record(caller.name, op, "knowledge", "person", outcome, arguments=arguments,
                                  detail=detail)
        except Exception as e:  # noqa: BLE001 - the change is made; a record that cannot be written is logged
            logger.warning(f"The record of {op} for {caller.name} could not be written ({type(e).__name__}).")

    def _prepare(self, person: _Person, op: str, request: Dict[str, Any], progress: Progress,
                 caller: Optional[Caller] = None) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
        """The request's fields, checked before anything is changed: (what the record says, the change)."""
        if op.startswith("archive."):
            from orchestrator.store_service import archive, run_store

            def before(arguments: Dict[str, Any]) -> None:
                try:   # the person's record of changes takes the action before anything changes
                    person.audit().record(caller.name if caller else "?", op, "knowledge", "person", "started",
                                          arguments=arguments)
                except Exception as e:  # noqa: BLE001 - whatever stops the record stops the action
                    raise NoAudit(say("storesvc.record_refused", error=type(e).__name__)) from None
            return archive.prepare(person.archive(), op, request, before,
                                   lambda offer: run_store.unproved(person.folder, offer))
        if op.startswith("knowledge.move_"):
            from orchestrator.store_service import move
            return move.prepare(self, person, op, request, progress)
        manager = person.manager
        if op == "knowledge.ingest_document":
            source = _text(request, "source", limit=MAX_SOURCE)
            content = _text(request, "content", limit=MAX_CONTENT, empty=True)
            metadata = _object(request, "metadata")
            _not_the_frameworks_own(source, metadata)
            replace, private = bool(_flag(request, "replace")), bool(_flag(request, "private"))
            arguments = {"source": source, "replace": replace, "private": private, **_fingerprint(content)}

            def ingest_document() -> Dict[str, Any]:
                # The person's text is outside text, always: cleaned and marked (rag_manager.clean_outside_text).
                stored = manager.ingest_document(source, content, metadata, replace, outside=True, private=private)
                return {"stored": bool(stored), **protocol.why("" if stored else manager.last_error)}
            return arguments, ingest_document
        if op == "knowledge.ingest_page":
            page = _object(request, "page")
            content = page.get("content")
            if not isinstance(content, str) or len(content) > MAX_CONTENT:
                raise BadRequest(f"page.content must be a text of at most {MAX_CONTENT} characters")
            metadata = page.get("metadata")
            metadata = {} if metadata is None else metadata
            removed = page.get("hidden_removed")
            if not isinstance(metadata, dict):
                raise BadRequest("page.metadata must be an object")
            if removed is not None and (not isinstance(removed, dict) or not all(
                    isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) for k, v in removed.items())):
                raise BadRequest("page.hidden_removed must name counts")
            root_url = _text(request, "root_url", limit=MAX_SOURCE, empty=True)
            topic = _text(request, "topic", limit=200, empty=True)
            _not_the_frameworks_own(str(metadata.get("source") or root_url), metadata)
            doc = SimpleNamespace(page_content=content, metadata=dict(metadata), hidden_removed=removed)
            arguments = {"source": str(metadata.get("source") or root_url)[:MAX_SOURCE], "root_url": root_url,
                         "topic": topic, **_fingerprint(content)}
            return arguments, lambda: {"count": int(manager.ingest_page(doc, root_url, topic))}
        if op == "knowledge.index_docs":
            include_code = bool(_flag(request, "include_code"))
            job = _text(request, "job", limit=64, empty=True)

            def index_docs() -> Dict[str, Any]:
                # The framework's own documents, read by the service from its own installation (never a folder the
                # caller names): the only way an excerpt becomes one of the framework's own (source "code:").
                stop = threading.Event()

                def step(n: int, total: int, name: str) -> None:
                    if not progress(phase="index", file=n, files=total, name=name):
                        stop.set()   # the caller went away
                with self._job(person, job, stop):
                    result = manager.ingest_codebase(None, include_code, stop=stop, progress=step)
                return {"result": plain({**result, **protocol.why(result.get("message"), "message")}),
                        **protocol.why("" if result.get("success") else result.get("message"))}
            return {"include_code": include_code}, index_docs
        if op in ("knowledge.release", "knowledge.pack_leftovers"):
            holder = _text(request, "holder", limit=MAX_SOURCE)
            if op == "knowledge.pack_leftovers":
                keep = _text(request, "keep_sha256", limit=128)
                arguments = {"holder": holder, "keep_sha256": keep}

                def leftovers() -> Dict[str, Any]:
                    released = manager.remove_pack_leftovers(holder, keep)
                    return _released(manager, released)
                return arguments, leftovers
            sources = request.get("sources")
            if sources is not None and (not isinstance(sources, list) or len(sources) > MAX_SOURCES or not all(
                    isinstance(s, str) and len(s) <= MAX_SOURCE for s in sources)):
                raise BadRequest(f"sources must be a list of at most {MAX_SOURCES} names")
            chosen = None if sources is None else set(sources)
            arguments = {"holder": holder, "sources": None if chosen is None else len(chosen)}

            def release() -> Dict[str, Any]:
                released = manager.release_holder(holder, sources=None if chosen is None else chosen.__contains__)
                return _released(manager, released)
            return arguments, release
        if op == "knowledge.snapshot_create":
            name = _text(request, "name", limit=100)
            before = _text(request, "before", limit=200)

            def snapshot_create() -> Dict[str, Any]:
                # RAGManager says why a snapshot failed only through last_error: it starts empty for this call.
                manager.last_error = ""
                made = manager.create_snapshot(name, before)
                return {"snapshot": made, **protocol.why("" if made else manager.last_error)}
            return {"name": name, "before": before}, snapshot_create
        if op == "knowledge.correct":
            from orchestrator.Core.rag_manager import source_id
            source, chunk_index, wrong, corrected, ground = _correction_fields(request)
            shown = _text(request, "content", limit=MAX_CONTENT, empty=True)
            proposed_by = _text(request, "proposed_by", limit=200)
            entry = _text(request, "entry", limit=200, empty=True)
            arguments = {"source": source, "chunk_index": chunk_index, "wrong": wrong, "corrected": corrected,
                         "ground": ground, "proposed_by": proposed_by, "entry": entry}

            def correct() -> Dict[str, Any]:
                from orchestrator.Core.knowledge_corrections import CorrectionError
                corrections = person.corrections()
                # Checked again here, and carried out only on the text the person was shown and accepted.
                plan = corrections.plan_excerpt(source_id(source), chunk_index, wrong, corrected, ground)
                if plan.content != shown:
                    raise CorrectionError(say("storesvc.excerpt_changed"))
                return {"correction": plain(corrections.apply_excerpt(plan, proposed_by, entry))}
            return arguments, correct
        if op == "knowledge.correct_archive":
            fields = _archive_correction_fields(request)
            shown = request.get("shown")
            if not isinstance(shown, dict):
                raise BadRequest("shown must be the entry as the plan named it")
            proposed_by = _text(request, "proposed_by", limit=200)
            entry_id, action, value, sentence, sources, ground = fields
            arguments = {"entry_id": entry_id, "action": action, "value": value, "sentence": sentence,
                         "sources": len(sources), "ground": ground, "proposed_by": proposed_by}

            def correct_archive() -> Dict[str, Any]:
                from orchestrator.Core.knowledge_corrections import CorrectionError
                corrections = person.corrections()
                # Checked again here, and carried out only on the entry the person was shown and accepted.
                plan = corrections.plan_archive(*fields)
                if plan.entry.model_dump(mode="json") != shown:
                    raise CorrectionError(say("storesvc.entry_changed"))
                return {"correction": plain(corrections.apply_archive(plan, proposed_by))}
            return arguments, correct_archive
        if op == "knowledge.correction_undo":
            correction_id = _text(request, "id", limit=64)
            actor = _text(request, "actor", limit=32)

            def undo() -> Dict[str, Any]:
                try:   # the person's record of changes takes the undo before anything changes
                    record = person.corrections().undo(correction_id, actor, person.audit())
                except RuntimeError as e:
                    raise NoAudit(said_of(e)) from None
                return {"correction": plain(record)}
            return {"id": correction_id, "actor": actor}, undo
        if op == "knowledge.snapshot_restore":
            name = _text(request, "name", limit=200)
            backup = _text(request, "backup", limit=100, empty=True) or None
            job = _text(request, "job", limit=64, empty=True)

            def restore() -> Dict[str, Any]:
                stop = threading.Event()
                progress(phase="restore")
                with self._job(person, job, stop):
                    restored = manager.restore_snapshot(name, backup=backup, proceed=lambda: not stop.is_set())
                problem = "" if restored else getattr(manager, "last_restore_problem", "")
                return {"restored": bool(restored), "backup": getattr(manager, "last_backup", None),
                        "chunks": int(getattr(manager, "last_restored_chunks", 0) or 0), **protocol.why(problem),
                        "blocker": str(getattr(manager, "last_restore_blocker", "") or "")}
            return {"name": name, "backup": backup or ""}, restore
        if op in ("knowledge.store_switch", "knowledge.store_switched"):
            return self._store_change(person, op, request, progress)
        if op in ("knowledge.snapshot_delete", "knowledge.trash_empty", "knowledge.clear"):
            return self._deletion(person, op, request)
        if op == "knowledge.trash_restore":
            entry_id = _text(request, "id", limit=64)
            actor = _text(request, "actor", limit=32)
            return {"id": entry_id, "actor": actor}, lambda: {"restored": person.trash().restore(entry_id, actor).name}
        raise BadRequest(f"{protocol.SERVICE_NAME} knows no request {op[:40]!r}")

    @staticmethod
    def _store_change(person: _Person, op: str, request: Dict[str, Any],
                      progress: Progress) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
        """The change of store (Core/store_switch) in two steps, because the setting is the person's: the service takes
        everything over and checks it (the record pending), the person's process saves the setting, and the next
        request that carries the new store records the change."""
        from orchestrator.Core import store_switch
        from orchestrator.utils.actors import is_person
        target = _text(request, "target" if op == "knowledge.store_switch" else "to", limit=32)
        actor = _text(request, "actor", limit=32)
        if target not in STORES:
            raise BadRequest("the store is qdrant-edge or vault")
        if op == "knowledge.store_switched" and store_switch.current_store(person.config) != target:
            raise BadRequest(f"the request does not carry the store {target}")
        arguments = {"target": target, "actor": actor}

        def change() -> Dict[str, Any]:
            if not is_person(actor):
                raise PermissionError(say("storesvc.switch_person"))
            folder = Path(person.config.user_state_dir)
            if op == "knowledge.store_switched":
                record = store_switch.confirm_pending(folder, target)
                if record is None:
                    raise NotFound(say("storesvc.no_change_waiting", store=store_switch.store_name(target)))
                return {"record": plain(record)}

            def step(stage: str, done: int, total: int) -> None:
                progress(phase=stage, done=done, total=total)
            record = store_switch.switch(person.manager, target, progress=step, save=lambda: True, settle=False)
            store_switch.write_pending(folder, record)
            return {"record": plain(record)}
        return arguments, change

    @staticmethod
    def _deletion(person: _Person, op: str,
                  request: Dict[str, Any]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
        """A deletion the person accepted in the framework's own window (snapshots, entries of the service's trash, or
        the knowledge base's collections when it is emptied): the plan is built again here from what is stored and must
        be the accepted one (its sha256), then the store's own delete checks the person, records the deletion first and
        deletes exactly that."""
        from orchestrator.Core.deletion import AcceptedDeletion, PlanChanged
        from orchestrator.rag.errors import KnowledgeBaseError
        snapshots, trash = op == "knowledge.snapshot_delete", op == "knowledge.trash_empty"
        key = "ids" if trash else "names"
        names = _names(request, key)
        mode = "permanent" if trash else _text(request, "mode", limit=16)
        actor = _text(request, "actor", limit=32)
        channel = _text(request, "channel", limit=64, empty=True)
        accepted_sha = _text(request, "plan_sha256", limit=64)
        arguments = {key: names, "mode": mode, "actor": actor, "channel": channel}

        def delete() -> Dict[str, Any]:
            from orchestrator.Core.knowledge_snapshots import delete_snapshots, snapshot_plan
            folder = Path(person.manager.snapshot_dir)
            if snapshots:
                try:
                    current = snapshot_plan(folder, names)
                except ValueError:
                    current = None
                what = say("kb.del.list_snapshots")
            elif trash:
                current, what = person.trash().plan(names), say("kb.del.list_trash")
            else:
                current, what = person.manager.clear_plan(), say("kb.del.list_collections")
            if current is None or current.sha256() != accepted_sha:
                raise PlanChanged(what)
            try:
                accepted = AcceptedDeletion(current, mode, actor, channel)
            except ValueError as e:
                raise BadRequest(str(e)) from None
            try:
                if snapshots:
                    done = delete_snapshots(folder, accepted, trash=person.trash(), audit=person.audit())
                    return {"done": list(done.done), "freed_bytes": int(done.freed_bytes),
                            "trash_ids": list(done.trash_ids), "failed": [list(f) for f in done.failed],
                            "remaining": plain(done.remaining)}
                if not trash:
                    cleared = person.manager.clear_knowledge_base(accepted, audit=person.audit())
                    return {"done": bool(cleared.done), "snapshot": cleared.snapshot, **protocol.why(cleared.problem),
                            "emptied": list(cleared.emptied or [])}
                emptied = person.trash().empty(accepted)
            except RuntimeError as e:
                if isinstance(e, (PlanChanged, KnowledgeBaseError)):   # SnapshotNoRoom too: its own answer
                    raise
                raise NoAudit(said_of(e)) from None
            return {"deleted": list(emptied.deleted), "freed_bytes": int(emptied.freed_bytes),
                    "failed": [list(f) for f in emptied.failed], "remaining": plain(emptied.remaining)}
        return arguments, delete

    @staticmethod
    @contextmanager
    def _job(person: _Person, job: str, stop: threading.Event) -> Generator[None, None, None]:
        """A long call `knowledge.stop` can end (job: the caller's own token; only the same person reaches it)."""
        if job:
            if job in person.jobs:
                raise BadRequest("this job is running already")
            person.jobs[job] = stop
        try:
            yield
        finally:
            if job:
                person.jobs.pop(job, None)


# What a checked proposal for an excerpt carries (Core/knowledge_corrections.ExcerptPlan).
PLAN_FIELDS = ("source", "chunk_index", "point_id", "section", "content", "wrong", "corrected", "ground")


def _archive_correction_fields(request: Dict[str, Any]) -> Tuple[str, str, str, str, List[str], str]:
    """(entry_id, action, value, sentence, sources, ground) of a proposal for an archive entry, of the types and sizes
    the service takes; Core/knowledge_corrections.plan_archive checks the rest."""
    sources = request.get("sources")
    sources = [] if sources is None else sources
    if not isinstance(sources, list) or len(sources) > 100 or not all(
            isinstance(s, str) and len(s) <= MAX_SOURCE for s in sources):
        raise BadRequest("sources must be a list of at most 100 addresses")
    ground = request.get("ground", "")
    if not isinstance(ground, str) or len(ground) > MAX_TEXT:
        raise BadRequest(f"ground must be a text of at most {MAX_TEXT} characters")
    return (_text(request, "entry_id", limit=100), _text(request, "action", limit=16),
            _text(request, "value", empty=True), _text(request, "sentence", empty=True), list(sources), ground)


def _archive_plan(plan: Any) -> Dict[str, Any]:
    """A checked proposal for an archive entry as JSON carries it, with the entry as it is now."""
    return {"entry": plan.entry.model_dump(mode="json"), "action": plan.action, "value": plan.value,
            "sentence": plan.sentence, "sources": list(plan.sources), "ground": plan.ground}


def _correction_fields(request: Dict[str, Any]) -> Tuple[str, int, str, str, str]:
    """(source, chunk_index, wrong, corrected, ground) of a proposal; the words as given (they are matched in the
    excerpt's text), checked by Core/knowledge_corrections.check_words."""
    words = []
    for key in ("wrong", "corrected", "ground"):
        value = request.get(key, "")
        if not isinstance(value, str) or len(value) > MAX_TEXT:
            raise BadRequest(f"{key} must be a text of at most {MAX_TEXT} characters")
        words.append(value)
    return (_text(request, "source", limit=MAX_SOURCE), _number(request, "chunk_index", 0, 0, 10_000_000),
            words[0], words[1], words[2])


def _names(request: Dict[str, Any], key: str, *, allow_none: bool = False) -> Any:
    """A list of names (snapshots, trash entries): at least one unless `allow_none` lets it be missing (None)."""
    value = request.get(key)
    if value is None and allow_none:
        return None
    if not isinstance(value, list) or not 0 < len(value) <= 1000 or not all(
            isinstance(v, str) and 0 < len(v) <= 300 for v in value):
        raise BadRequest(f"{key} must be a list of 1 to 1000 names")
    return list(value)


def _snapshot(manager: Any, request: Dict[str, Any]) -> Any:
    """The snapshot `name` of the person's snapshot folder in the service (knowledge_snapshots.SnapshotFile): only a
    name that list_snapshots gives, so no name reaches another file; NotFound otherwise."""
    from orchestrator.Core.knowledge_snapshots import list_snapshots
    name = _text(request, "name", limit=300)
    found = next((s for s in list_snapshots(Path(manager.snapshot_dir)) if s.name == name), None)
    if found is None:
        raise NotFound(say("storesvc.no_snapshot", name=name))
    return found


def _snapshot_part(snap: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    """At most `length` (up to SNAPSHOT_PART) bytes of the snapshot from `offset`, as base64, and its size now."""
    import base64
    offset = _number(request, "offset", 0, 0, 1 << 50)
    length = _number(request, "length", SNAPSHOT_PART, 1, SNAPSHOT_PART)
    try:
        if os.path.islink(snap.path):   # never through a link (also where the system has no O_NOFOLLOW)
            raise OSError("a link is not followed")
        fd = os.open(str(snap.path), os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            reader = open(fd, "rb")
        except BaseException:   # a folder: the reader refuses the descriptor but leaves it open
            os.close(fd)
            raise
        with reader as f:
            size = os.fstat(f.fileno()).st_size
            f.seek(offset)
            data = f.read(length)
    except OSError as e:
        raise NotFound(say("storesvc.snapshot_unread", name=snap.name, error=type(e).__name__)) from None
    return {"data": base64.b64encode(data).decode("ascii"), "size_bytes": int(size)}


def _room(manager: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    """The room for the next snapshot as the person's listings show it (knowledge_snapshots.SnapshotRoom and
    SnapshotDisk): of `estimate` bytes, or as the knowledge base estimates it."""
    from orchestrator.Core.knowledge_snapshots import SnapshotDisk
    estimate = request.get("estimate")
    if estimate is not None and (isinstance(estimate, bool) or not isinstance(estimate, int) or estimate < 0):
        raise BadRequest("estimate must be a number of bytes")
    room = manager.snapshot_room(estimate)
    disk = SnapshotDisk(total=room.folder_bytes, room=room) if room.check is not None else None
    return {"estimate": int(room.estimate), "folder_bytes": int(room.folder_bytes), "verdict": room.verdict,
            "free": int(room.free), "sentence": room.sentence(), "line": disk.line() if disk else "",
            "warning": disk.warning() if disk else "",
            # the disk check's own numbers, for the warning "tight" of a question (tools_optional)
            "after": int(room.check.after) if room.check is not None else 0,
            "reserve": int(room.check.reserve) if room.check is not None else 0}


def _released(manager: Any, released: bool) -> Dict[str, Any]:
    return {"released": bool(released), "removed": [str(s) for s in getattr(manager, "last_released", []) or []],
            **protocol.why("" if released else getattr(manager, "last_error", "") or say("storesvc.base_unwritten"))}


def _object(request: Dict[str, Any], key: str) -> Dict[str, Any]:
    value = request.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise BadRequest(f"{key} must be an object")
    return value


def _fingerprint(content: str) -> Dict[str, Any]:
    """What the record keeps of a text: its length and sha256, never the text."""
    return {"characters": len(content), "sha256": hashlib.sha256(content.encode("utf-8", "surrogatepass")).hexdigest()}


def _not_the_frameworks_own(source: str, metadata: Dict[str, Any]) -> None:
    """Only the service's own index (knowledge.index_docs) stores the framework's own documents: a text from the
    person's process never claims to be one (the source prefix "code:", the type "internal_code")."""
    if str(source).startswith(FRAMEWORK_SOURCE) or metadata.get("type") == FRAMEWORK_TYPE:
        raise BadRequest("the framework's own documents are indexed by the service itself (knowledge.index_docs)")


__all__ = ["AUDIT_FILE", "BadRequest", "E_ARCHIVE", "E_CORRECTION", "E_KNOWLEDGE", "E_MODEL_MISSING", "E_NOT_FOUND",
           "E_NOT_PERSON", "E_NO_AUDIT", "E_PLAN_CHANGED", "E_SNAPSHOT_NO_ROOM", "E_SWITCH", "E_TRASH", "KnowledgeHost",
           "MODELS_FOLDER", "NoAudit", "NotFound", "OPS", "PLAN_FIELDS", "PersonConfig", "READ_OPS", "SETTINGS",
           "STORES", "WRITE_OPS", "check_settings", "installation_folder", "plain", "prepare_models_folder"]
