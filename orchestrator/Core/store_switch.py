#!/usr/bin/env python3
"""
A change of the store of the knowledge base and Ditto's archive: Qdrant Edge or the Markdown vault (DESIGN, The
knowledge base's storage: the store, the person's choice; decision of round 147).

Only the person changes the store (the setting knowledge_store is the person's: llm/settings_change.PERSON_DECIDES),
in the GUI (Tools > Knowledge Snapshots...) or at a terminal (`llm-cli knowledge storage switch`). Everything is taken
over automatically, under the storage lock, and checked like the conversion of the old storage (rag/migration.py):

1. The plan: what each store holds (the knowledge base and the archive), whether the target holds something from an
   earlier time (it is replaced), whether the embedding model must be fetched (to Qdrant Edge), and the disk room.
2. Every point of both collections is read from the store in use: its id and its fields. The excerpts are moved one to
   one: they are never cut again (an excerpt's id is its page and chunk, and the chunks depend on the model).
3. The target is written: to the vault the points as they are; to Qdrant Edge every point is embedded (its passage as
   the knowledge base or the archive embeds it) with the embedding model the person allowed.
4. The check: each collection holds as many points as before, every point has the same id and fields, and a sample
   of 16 points is found again by its own text.
5. Only then the setting changes, and the change is recorded (`knowledge_store_switch.json`: when, from, to, the
   points, what was checked, how long it took). A failure leaves the store in use as it was.

The store left behind stays until the person deletes it through the deletion list (`unused_store_plan`,
`delete_unused_store`): it is a copy of the time of the change and is never read again by itself.

In the store service llmcf-store the setting stays the person's (it is in the person's config.yml): the service runs
steps 1 to 4 (`switch` with settle=False) and keeps the record as pending (`write_pending`); the person's process then
changes and saves the setting, and the service records the change (`confirm_pending`) once the person's next request
carries the new store (store_service/knowledge.py).
"""

import json
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.rag.errors import KnowledgeBaseError

STORE_EDGE = "qdrant-edge"
STORE_VAULT = "vault"
STORES = (STORE_EDGE, STORE_VAULT)
SETTING = "knowledge_store"
RECORD_NAME = "knowledge_store_switch.json"
PENDING_NAME = "knowledge_store_switch.pending.json"   # the service's record until the person's setting follows
VERIFY_SAMPLES = 16
VERIFY_TOP = 20
EMBED_BATCH = 64
UNUSED_STORE_NAME = "knowledge base store not in use"
Progress = Optional[Callable[[str, int, int], None]]
NAMES = {STORE_EDGE: "Qdrant Edge", STORE_VAULT: "the Markdown vault"}


class SwitchFailed(KnowledgeBaseError):
    """The change of store did not happen; the store in use is as it was."""


def store_name(store: str) -> str:
    return NAMES.get(store, store)


def record_path(state_dir: Path) -> Path:
    return Path(state_dir) / RECORD_NAME


def read_record(state_dir: Path) -> Dict[str, Any]:
    try:
        data = json.loads(record_path(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_record(state_dir: Path, record: Dict[str, Any]) -> None:
    from orchestrator.utils.atomic import write_file
    write_file(record_path(state_dir), json.dumps(record, indent=1, sort_keys=True))


def pending_path(state_dir: Path) -> Path:
    return Path(state_dir) / PENDING_NAME


def write_pending(state_dir: Path, record: Dict[str, Any]) -> None:
    """The record of a change the store service made, kept until the person's setting follows (confirm_pending)."""
    from orchestrator.utils.atomic import write_file
    write_file(pending_path(state_dir), json.dumps(record, indent=1, sort_keys=True))


def confirm_pending(state_dir: Path, store: str) -> Optional[Dict[str, Any]]:
    """The pending record becomes the record of the last change when it is a change to `store` (the store the person's
    setting now names): it is renamed, never copied. The record, or None when no such change is pending."""
    import os
    try:
        pending = json.loads(pending_path(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(pending, dict) or pending.get("to") != store:
        return None
    os.replace(pending_path(state_dir), record_path(state_dir))
    return pending


def _aliases() -> Tuple[str, str]:
    from orchestrator.Core.rag_manager import COLLECTION_NAME
    from orchestrator.schemas.archive import ARCHIVE_ALIAS
    return COLLECTION_NAME, ARCHIVE_ALIAS


def passage_of(alias: str, payload: Dict[str, Any]) -> str:
    """What is embedded for a point, as the knowledge base (rag/chunking.passage_text) or the archive (its key's words
    and its sentence) embeds it."""
    from orchestrator.rag.chunking import passage_text
    text = str(payload.get("content") or "")
    if alias == _aliases()[1] or payload.get("key"):
        key = str(payload.get("key") or "")
        return f"{key.replace(':', ' ').replace('/', ' ')} {text}"
    return passage_text(str(payload.get("source") or "unknown"), str(payload.get("title") or ""),
                        str(payload.get("section") or ""), text)


def _same(a: Dict[str, Any], b: Dict[str, Any], ignore: Tuple[str, ...] = ("embedding_model",)) -> bool:
    def norm(p: Dict[str, Any]) -> str:
        return json.dumps({k: v for k, v in p.items() if k not in ignore}, sort_keys=True, ensure_ascii=False)
    return norm(a) == norm(b)


@dataclass
class SwitchPlan:
    """What a change of store would do, shown before the person says yes."""
    source: str
    target: str
    points: Dict[str, int] = field(default_factory=dict)          # collection: points in the store in use
    target_points: Dict[str, int] = field(default_factory=dict)   # collection: points the target holds already
    model: str = ""                  # to Qdrant Edge: the embedding model the points are embedded with
    model_download_gb: float = 0.0   # to Qdrant Edge: what must be fetched first (0: it is on this computer)
    need_bytes: int = 0
    refusal: str = ""                # why the change cannot be made now ("" when it can)

    def lines(self) -> List[str]:
        out = [f"From {store_name(self.source)} to {store_name(self.target)}."]
        kb, archive = _aliases()
        out.append(f"Taken over: {self.points.get(kb, 0)} excerpt(s) of the knowledge base and "
                   f"{self.points.get(archive, 0)} archive entr(y/ies).")
        held = sum(self.target_points.values())
        if held:
            out.append(f"There are still {held} point(s) from an earlier time in {store_name(self.target)}; they "
                       "are replaced by the ones taken over.")
        if self.target == STORE_EDGE:
            out.append(f"Every point is embedded with {self.model or 'the embedding model'}"
                       + (f"; it is fetched first (about {self.model_download_gb:.2f} GB)."
                          if self.model_download_gb else "; it is on this computer."))
            out.append("Qdrant Edge searches by meaning and by words.")
        else:
            out.append("The vault searches by words only: a question in other words than the page's finds less than "
                       "with Qdrant Edge. No model is used, and Obsidian or any editor can read it.")
            out.append("Private pages lie under knowledge/private/; a vault you sync (Obsidian Sync, a cloud folder) "
                       "takes them along.")
        out.append(f"What lies in {store_name(self.source)} stays as it is until you delete it (Delete the store not "
                   "in use).")
        return out


def current_store(config: Any) -> str:
    getter = getattr(config, "get", None)
    value = str((getter(SETTING, STORE_EDGE) if callable(getter) else STORE_EDGE) or STORE_EDGE).strip().lower()
    return value if value in STORES else STORE_EDGE


def _state_dir(rag: Any) -> Path:
    return Path(rag._state_dir())


def _read_all(rag: Any) -> Dict[str, List[Tuple[str, Dict[str, Any]]]]:
    """{collection: [(id, fields)]} of the store in use (opened as the setting says)."""
    found: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    for alias in _aliases():
        found[alias] = rag.with_collection(alias, lambda store: [(r.id, dict(r.payload or {}))
                                                                 for r in store.records(False)])
    return found


def _with_setting(rag: Any, store: str, operation: Callable[[], Any]) -> Any:
    """Runs `operation` with the setting knowledge_store at `store` in memory only (the file is not touched); the
    storage is closed before and after, so each side is opened as itself."""
    config = rag.config
    before = config.get(SETTING, STORE_EDGE)
    rag._close_client()
    if not config.set(SETTING, store):
        raise SwitchFailed(f"The setting {SETTING} cannot be set to {store}.")
    try:
        return operation()
    finally:
        rag._close_client()
        config.set(SETTING, before)


def _counts(rag: Any) -> Dict[str, int]:
    return {alias: int(rag.with_collection(alias, lambda store: store.count())) for alias in _aliases()}


def plan(rag: Any, target: str) -> SwitchPlan:
    """The plan of a change to `target` (nothing is changed)."""
    target = str(target or "").strip().lower()
    source = current_store(rag.config)
    result = SwitchPlan(source=source, target=target)
    if target not in STORES:
        result.refusal = f"{target or '(none)'} is no store of the knowledge base (qdrant-edge or vault)."
        return result
    if target == source:
        result.refusal = f"The knowledge base is kept in {store_name(source)} already."
        return result
    if str(rag.config.get("qdrant_url", "") or "").strip() and source == STORE_EDGE:
        result.refusal = ("The knowledge base uses a Qdrant server (setting qdrant_url); a change of store is made for "
                          "the local storage only. Remove qdrant_url first.")
        return result
    with rag._lock:
        try:
            result.points = _counts(rag)
        finally:
            rag._close_client()
        try:
            def target_side() -> Tuple[Dict[str, int], str, float]:
                counts = _counts(rag)
                model = rag.models()[0]
                gb = 0.0
                if target == STORE_EDGE:
                    cached = getattr(model, "cached", None)
                    state = cached() if callable(cached) else True
                    gb = 0.0 if state else float(getattr(model, "size_gb", 0) or 0)
                return counts, str(getattr(model, "model_id", "")), gb
            result.target_points, result.model, result.model_download_gb = _with_setting(rag, target, target_side)
        except KnowledgeBaseError as e:
            if target == STORE_EDGE and "not on this computer" not in str(e).lower():
                result.refusal = f"{store_name(target)} cannot be opened: {e}"
    result.need_bytes = _need(rag, result)
    return result


def _need(rag: Any, p: SwitchPlan) -> int:
    """About the room the target needs: the texts and fields again, and the vectors for Qdrant Edge."""
    points = sum(p.points.values())
    per_point = 2048 + (4 * 1024 if p.target == STORE_EDGE else 0)
    return points * per_point + 64 * 1024 * 1024


def _check_room(state_dir: Path, need: int) -> None:
    from orchestrator.Core.disk_plan import ReservationLedger, gb, room
    try:
        check = room(Path(state_dir), need, ledger=ReservationLedger(Path(state_dir)))
    except OSError:
        return
    if not check.fits:
        raise SwitchFailed(f"Not enough disk space for the change of store: it needs about {gb(need)} beside the "
                           f"store in use and {gb(check.reserve)} left free, {gb(check.free)} are free. Nothing was "
                           "changed.")


def _write(rag: Any, target: str, points: Dict[str, List[Tuple[str, Dict[str, Any]]]], progress: Progress) -> None:
    total = sum(len(v) for v in points.values())
    done = 0
    for alias, items in points.items():
        def fill(store: Any, items=items, alias=alias) -> None:
            nonlocal done
            store.recreate()
            embedder, sparse = rag.models()
            for start in range(0, len(items), EMBED_BATCH):
                batch = items[start:start + EMBED_BATCH]
                texts = [passage_of(alias, payload) for _, payload in batch]
                if target == STORE_EDGE:
                    from orchestrator.rag.embeddings import check_vectors
                    dense = check_vectors(embedder.embed_passages(texts), len(texts), embedder.dim,
                                          embedder.model_id)
                    keyword = list(sparse.embed_passages(texts))
                else:
                    dense, keyword = [[] for _ in texts], [None for _ in texts]
                store.upsert([store.point(pid, dense[i], keyword[i], {**payload, "embedding_model": embedder.model_id})
                              for i, (pid, payload) in enumerate(batch)])
                done += len(batch)
                if progress:
                    progress("write", done, total)
            store.optimize()
        rag.with_collection(alias, fill)


def verify_points(rag: Any, target: str, points: Dict[str, List[Tuple[str, Dict[str, Any]]]]) -> Dict[str, Any]:
    """Every point is there with its fields, and a sample is found again by its own text (the change of store, and the
    move of a person's data into the store service, store_service/move.py). SwitchFailed with what is missing."""
    checked: Dict[str, Any] = {"points": 0, "searched": 0}
    rng = random.Random(0x5EED)
    for alias, items in points.items():
        wanted = dict(items)

        def check(store: Any, alias=alias, wanted=wanted) -> None:
            if store.count() != len(wanted):
                raise SwitchFailed(f"{store_name(target)} holds {store.count()} points of {alias}, not "
                                   f"{len(wanted)}.")
            found = {r.id: dict(r.payload or {}) for r in store.records(False)}
            for pid, payload in wanted.items():
                if pid not in found or not _same(payload, found[pid]):
                    raise SwitchFailed(f"The point {pid} of {alias} was not taken over as it was.")
            checked["points"] += len(wanted)
            embedder, sparse = rag.models()
            for pid in rng.sample(sorted(wanted), min(VERIFY_SAMPLES, len(wanted))):
                text = passage_of(alias, wanted[pid])
                from orchestrator.rag.embeddings import check_vectors
                dense = check_vectors([embedder.embed_passages([text])[0]], 1, embedder.dim, embedder.model_id)[0]
                hits = store.query(dense, sparse.embed_query(text), VERIFY_TOP)
                same = {h.id for h in hits} | {str((h.payload or {}).get("chunk_hash") or "") for h in hits}
                own = str(wanted[pid].get("chunk_hash") or "")
                if pid not in same and not (own and own in same):
                    raise SwitchFailed(f"The point {pid} of {alias} is not found again by its own text in "
                                       f"{store_name(target)}.")
                checked["searched"] += 1
        rag.with_collection(alias, check)
    return checked


def switch(rag: Any, target: str, *, progress: Progress = None,
           save: Optional[Callable[[], bool]] = None, settle: bool = True) -> Dict[str, Any]:
    """Changes the store to `target` with everything taken over and checked (see the module docstring). `save` writes
    the setting to config.yml (the config's save_user_config by default). Returns the record; SwitchFailed (and the
    store in use as it was) on any problem. With settle=False (the store service) everything is taken over and checked
    but the setting is left as it is and no record is written: the record is returned for write_pending."""
    p = plan(rag, target)
    if p.refusal:
        raise SwitchFailed(p.refusal)
    state_dir = _state_dir(rag)
    _check_room(state_dir, p.need_bytes)
    started = time.monotonic()
    with rag._lock:
        try:
            if progress:
                progress("read", 0, sum(p.points.values()))
            points = _read_all(rag)
        finally:
            rag._close_client()
        try:
            checked = _with_setting(rag, target, lambda: (_write(rag, target, points, progress),
                                                          verify_points(rag, target, points))[1])
        except SwitchFailed:
            raise
        except KnowledgeBaseError as e:
            raise SwitchFailed(f"The change to {store_name(target)} failed: {e}. "
                               f"{store_name(p.source)} stays in use.") from e
        except Exception as e:  # noqa: BLE001 - whatever failed, the store in use stays as it was
            from orchestrator.utils.helpers import redact_secrets
            raise SwitchFailed(f"The change to {store_name(target)} failed ({type(e).__name__}: "
                               f"{redact_secrets(str(e))}). {store_name(p.source)} stays in use.") from e
        rag._close_client()
        if settle:
            if not rag.config.set(SETTING, target):
                raise SwitchFailed(f"The setting {SETTING} cannot be set to {target}.")
            saver = save or getattr(rag.config, "save_user_config", None)
            if callable(saver) and saver() is False:
                rag.config.set(SETTING, p.source)
                raise SwitchFailed("The setting could not be saved to config.yml; "
                                   f"{store_name(p.source)} stays in use.")
    record = {"switched_at": datetime.now().isoformat(timespec="seconds"), "from": p.source, "to": target,
              "points": {a: len(v) for a, v in points.items()}, "checked": checked,
              "seconds": round(time.monotonic() - started, 1), "model": p.model, "unused_kept": True}
    if not settle:
        return record
    write_record(state_dir, record)
    rag.logger.info(f"The knowledge base moved from {store_name(p.source)} to {store_name(target)}: "
                    f"{sum(record['points'].values())} point(s) taken over and checked in {record['seconds']} s.")
    return record


# --- the store left behind: only the person deletes it ------------------------------------------------------------

def store_folder(state_dir: Path, store: str) -> Path:
    """The folder a store keeps the knowledge base and the archive in."""
    from orchestrator.rag.migration import EDGE_FOLDER
    from orchestrator.rag.vault_store import vault_dir
    return vault_dir(Path(state_dir)) if store == STORE_VAULT else Path(state_dir) / EDGE_FOLDER


def unused_folder_of(state_dir: Path, config: Any) -> Optional[Path]:
    """The folder of the store not in use (the vault while Qdrant Edge is used, and the other way round), when it is
    there; None otherwise. Nothing is opened."""
    other = STORE_EDGE if current_store(config) == STORE_VAULT else STORE_VAULT
    folder = store_folder(state_dir, other)
    return folder if folder.is_dir() and not folder.is_symlink() else None


def unused_folder(rag: Any) -> Optional[Path]:
    return unused_folder_of(_state_dir(rag), rag.config)


def unused_store_plan(rag: Any):
    """The deletion plan of the store not in use: offered only after a change of store recorded it (a folder that
    simply exists, for example a Qdrant Edge folder before any change, is not offered here). None when there is
    nothing to list."""
    from orchestrator.Core.deletion import plan_of
    from orchestrator.rag.migration import folder_bytes
    from orchestrator.tools.spec import DeletionItem
    record = read_record(_state_dir(rag))
    folder = unused_folder(rag)
    if folder is None or record.get("to") != current_store(rag.config) or not record.get("unused_kept"):
        return None
    left = record.get("from")
    when = str(record.get("switched_at") or "")[:16].replace("T", " ")
    item = DeletionItem(kind="knowledge_store", speaking_name=UNUSED_STORE_NAME, full_path=str(folder),
                        file_name=folder.name, size_bytes=folder_bytes(folder),
                        what=(f"the knowledge base and Ditto's archive in {store_name(str(left))}, kept after "
                              f"they were taken over into {store_name(current_store(rag.config))}"
                              + (f" on {when}" if when else "")))
    return plan_of([item], ("trash", "permanent"))


@dataclass
class UnusedStoreDeletion:
    done: bool = False
    freed_bytes: int = 0
    trash_id: str = ""
    problem: str = ""
    remaining: List[str] = field(default_factory=list)


def delete_unused_store(rag: Any, accepted: Any, trash: Any = None, audit: Any = None,
                        lock_wait: float = 5.0) -> UnusedStoreDeletion:
    """Deletes the store not in use exactly as the person accepted it (Core/deletion.py): into the trash or for good,
    in the GUI or at a terminal; the plan is built again and must be the accepted one; audited first; under that
    store's lock."""
    from filelock import Timeout

    from orchestrator.Core.deletion import kept_reason, require_person, require_same
    from orchestrator.rag.storage_lock import storage_lock
    from orchestrator.utils.actors import is_person
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError("Only the person deletes the store not in use, in the GUI or at a terminal.")
    require_same(accepted, unused_store_plan(rag), "the store not in use")
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError("The trash is not available; nothing was deleted.")
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError("The audit log is not available, so nothing was deleted.")
    item = accepted.plan.items[0]
    folder = Path(item.full_path)
    lock = storage_lock(folder)
    try:
        lock.acquire(timeout=lock_wait)
    except Timeout:
        raise RuntimeError("The store is in use by another framework process; nothing was deleted.") from None
    try:
        try:
            audit.record(accepted.actor, "knowledge", "framework", "person", "unused_store_deleted", approved=True,
                         arguments={"bytes": item.size_bytes, "mode": accepted.mode},
                         detail="the knowledge base store not in use " + ("moved to the trash" if accepted.mode ==
                                                                          "trash" else "deleted for good"),
                         extra=accepted.audit_extra())
        except Exception:  # noqa: BLE001 - the reason could name a host path
            raise RuntimeError("The audit log cannot record the deletion; nothing was deleted.") from None
        result = UnusedStoreDeletion()
        state_dir = _state_dir(rag)
        try:
            if accepted.mode == "trash":
                entry = trash.move("knowledge_store", folder, state_dir, "state", UNUSED_STORE_NAME, accepted,
                                   accepted.actor)
                result.trash_id = entry.id
            else:
                from orchestrator.utils.atomic import remove_tree
                left = remove_tree(folder, label=UNUSED_STORE_NAME)
                if left:
                    result.remaining = [str(p) for p in left]
                    result.problem = kept_reason(folder, left)
                    return result
                result.freed_bytes = item.size_bytes
        except Exception as e:  # noqa: BLE001 - a TrashError or an OSError: the folder stays and is reported
            result.problem = type(e).__name__ if isinstance(e, OSError) else str(e)
            return result
        if folder.name == "vault":
            from orchestrator.rag.vault_store import forget_cached
            forget_cached(folder)
        result.done = True
        record = read_record(state_dir)
        record.update(unused_kept=False, unused_removed_at=datetime.now().isoformat(timespec="seconds"),
                      unused_removed_how=accepted.mode)
        write_record(state_dir, record)
        return result
    finally:
        lock.release()


# --- the first choice of store: asked once by the installer -----------------------------------------------------

CHOICE_NAME = "knowledge_store_choice.json"


def choice_path(state_dir: Path) -> Path:
    return Path(state_dir) / CHOICE_NAME


def read_choice(state_dir: Path) -> Dict[str, Any]:
    try:
        data = json.loads(choice_path(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def chosen(state_dir: Path) -> bool:
    """Whether the person has chosen the store: the installer asked them (CHOICE_NAME), or they changed it
    themselves (RECORD_NAME). Then the installer does not ask again."""
    return bool(read_choice(state_dir).get("store")) or bool(read_record(state_dir).get("to"))


def has_data(state_dir: Path) -> bool:
    """Whether either store has a folder here (something could have to be taken over)."""
    return any(store_folder(Path(state_dir), store).exists() for store in STORES)


def record_choice(state_dir: Path, store: str, how: str) -> Dict[str, Any]:
    """Records the person's choice (`how`: kept, set or switched) so the installer asks only once."""
    from orchestrator.utils.atomic import write_file
    record = {"chosen_at": datetime.now().isoformat(timespec="seconds"), "store": store, "how": how}
    write_file(choice_path(state_dir), json.dumps(record, indent=1, sort_keys=True))
    return record


def set_without_data(config: Any, state_dir: Path, store: str, save: Optional[Callable[[], bool]] = None) -> None:
    """The first choice where neither store holds anything yet: the setting changes (nothing to take over), it is
    saved to config.yml and the choice is recorded. SwitchFailed when either store has a folder here (then the
    change goes through `switch`, with everything taken over and checked) or the setting cannot be saved."""
    if store not in STORES:
        raise SwitchFailed(f"{store or '(none)'} is no store of the knowledge base (qdrant-edge or vault).")
    if has_data(state_dir):
        raise SwitchFailed("The knowledge base has a store here already; a change of store takes everything over "
                           "and checks it.")
    before = current_store(config)
    if not config.set(SETTING, store):
        raise SwitchFailed(f"The setting {SETTING} cannot be set to {store}.")
    saver = save or getattr(config, "save_user_config", None)
    if callable(saver) and saver() is False:
        config.set(SETTING, before)
        raise SwitchFailed("The setting could not be saved to config.yml.")
    record_choice(state_dir, store, "set")


UNREADABLE_SHOWN = 10   # file names a status line names; the rest are counted


def summary_of(state_dir: Path, config: Any, files: bool = True) -> Dict[str, Any]:
    """What the status shows, from the setting and the record (nothing is opened or locked): the store in use, the
    last change (when, from, to, points), whether the store left behind is still kept and, with the vault and
    `files`, its files that cannot be read (rag/vault_store.unreadable_files: read afresh, nothing written)."""
    record = read_record(Path(state_dir))
    store = current_store(config)
    folder = unused_folder_of(Path(state_dir), config)
    unreadable: Dict[str, str] = {}
    if files and store == STORE_VAULT:
        from orchestrator.rag.vault_store import unreadable_files
        try:
            unreadable = unreadable_files(store_folder(Path(state_dir), store))
        except OSError:   # a folder that cannot be listed: the knowledge base itself reports it when opened
            unreadable = {}
    return {"store": store, "store_name": store_name(store), "folder": str(store_folder(Path(state_dir), store)),
            "last_switch": record,
            "unused_kept": bool(folder is not None and record.get("unused_kept") and record.get("to") == store),
            "unused_folder": str(folder) if folder is not None else "", "unreadable": unreadable}


def summary(rag: Any) -> Dict[str, Any]:
    return summary_of(_state_dir(rag), rag.config)


def summary_lines(info: Dict[str, Any]) -> List[str]:
    """The store in use and the last change, line by line (`llm-cli knowledge storage` and Tools > Knowledge
    Snapshots... show the same). Qdrant Edge is named by the storage status already (rag/migration.storage_lines), so
    only the vault is named here."""
    lines = [f"The knowledge base and Ditto's archive are kept in {info.get('store_name')} ({info.get('folder')})."] \
        if info.get("store") == STORE_VAULT else []
    record = info.get("last_switch") or {}
    if record.get("to"):
        points = record.get("points") or {}
        checked = record.get("checked") or {}
        when = str(record.get("switched_at") or "")[:16].replace("T", " ")
        lines.append(f"Last change of store: {when}, from {store_name(str(record.get('from')))} to "
                     f"{store_name(str(record.get('to')))}; {sum(int(v) for v in points.values())} point(s) taken "
                     f"over, {int(checked.get('points') or 0)} checked, {int(checked.get('searched') or 0)} found "
                     f"again by their own text, in {record.get('seconds')} s.")
    if info.get("unused_kept"):
        lines.append(f"The store not in use is kept: {info.get('unused_folder')} (delete it when you no longer need "
                     "it).")
    unreadable = info.get("unreadable") or {}
    if unreadable:
        lines.append(f"{len(unreadable)} file(s) of the vault cannot be read; their pages are left out of searches and "
                     "nothing is written into them:")
        lines += [f"  {name}: {why}" for name, why in sorted(unreadable.items())[:UNREADABLE_SHOWN]]
        if len(unreadable) > UNREADABLE_SHOWN:
            lines.append(f"  and {len(unreadable) - UNREADABLE_SHOWN} more.")
    return lines


__all__ = ["CHOICE_NAME", "PENDING_NAME", "RECORD_NAME", "SETTING", "STORES", "STORE_EDGE", "STORE_VAULT",
           "SwitchFailed", "SwitchPlan", "UNREADABLE_SHOWN", "UNUSED_STORE_NAME", "choice_path", "chosen",
           "confirm_pending", "current_store", "delete_unused_store", "has_data", "passage_of", "pending_path", "plan",
           "read_choice", "read_record", "record_choice", "set_without_data", "store_folder", "store_name", "summary",
           "summary_lines", "summary_of", "switch", "unused_folder_of", "unused_store_plan", "verify_points",
           "write_pending"]
