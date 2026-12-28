#!/usr/bin/env python3
"""
The person's way through the move of their knowledge base into the store service llmcf-store, part (2d-3a) of step 2
of the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts, step (2d); decision round 156). What the GUI's
move dialog and `llm-cli knowledge move` show and do, without a window of its own:

- `offer`: whether the move is offered here (the person's data did not move, the service is set up and answers, the
  knowledge base is not kept on a Qdrant server) and what it needs: the service's embedding model (its download is the
  person's yes, as everywhere) and the person's choice per old snapshot;
- `run_move`: the move itself (move_client.ServiceMove). The person's own knowledge base is held for the whole move,
  under its lock and with its storage open, so a write of another program waits or is refused and never lands in the
  old copy unseen; once the marker is written, this process follows the move (Core/framework.FrameworkManager) and
  every other one refuses the old copy (Core/rag_manager.py);
- `carry_own_settings`: after a move into the Markdown vault, Obsidian's settings of the person's own vault
  (`.obsidian/`) are copied into the vault's `.obsidian/` in the service, the one folder there the person may write
  (part 2d-3b; the service never reads it). This process copies them, as the person;
- `old_snapshots` and `move_old_snapshot`: an old snapshot kept at the move stays in the person's own folder, is
  listed as still there and can be moved later, one by one (or deleted with the snapshots' own deletion plan);
- `old_copy_plan` and `delete_old_copy`: the deletion plan of the old copy in the person's own folder (the Qdrant Edge
  storage, the Markdown vault, the storage of earlier versions and the records that moved with them), offered only
  after the move: to the trash or for good as the person chooses, audited first, nothing without the person's yes.

- `due_at_start` and `declined_at_start`: part (2d-3c), the move started by itself. At the first start of the GUI, or
  the first `llm-cli` command at a terminal, after the update, the move begins by itself in its dialog with progress,
  the yes to the model's download and the choice per old snapshot in it. It begins whenever it is offered there until
  the person answers no (closes the dialog without starting it, or says no at the terminal); that no is kept in the
  person's state folder (`knowledge_move_offer.json`), so it is not asked at start again, and the move stays in Tools >
  Knowledge Snapshots... and `llm-cli knowledge move`. A move that began and failed is no answer: it begins again at
  the next start. The MCP server, Ditto and scripts without a terminal never start it and use the person's own account
  until it is done.
"""

import json
import logging
import os
import shutil
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, ContextManager, Dict, Generator, List, Optional, Sequence, Tuple

from orchestrator.store_service import client
from orchestrator.store_service.marker import NOT_MOVED, OWN, SERVICE, own_folder, where

logger = logging.getLogger(__name__)

Progress = Optional[Callable[[str, int, int], None]]

OLD_COPY_NAME = "the old copy of your knowledge base"
# The phases of a move as the person reads them (move_client.ServiceMove and the service's move.py report them).
PHASES = {"send": "Handing your knowledge base over", "read": "The service reads what arrived",
          "sample": "Checking the vectors by a sample", "compute": "Computing the vectors in the service",
          "write": "Writing your knowledge base in the service", "index": "Indexing the framework's own documents",
          "snapshot": "Taking the service's first snapshot"}
KIND = "knowledge_store"   # the trash's kind of the old copy's folders and records
LOCK_WAIT = 5.0            # how long a deletion waits for a program that still holds the old copy
START_RECORD = "knowledge_move_offer.json"   # the person's no to the move begun at start (part 2d-3c)


@dataclass(frozen=True)
class OwnCopy:
    """The person's own knowledge base in their state folder: the folders and records that move, and the snapshots."""
    state_dir: Path

    @property
    def storage_dir(self) -> Path:
        from orchestrator.rag.migration import EDGE_FOLDER
        return self.state_dir / EDGE_FOLDER

    @property
    def vault_dir(self) -> Path:
        from orchestrator.rag.vault_store import vault_dir
        return vault_dir(self.state_dir)

    @property
    def old_storage_dir(self) -> Path:
        from orchestrator.rag.migration import OLD_FOLDER
        return self.state_dir / OLD_FOLDER

    @property
    def snapshot_dir(self) -> Path:
        return self.state_dir / "knowledge_snapshots"

    def folders(self) -> List[Path]:
        return [self.storage_dir, self.vault_dir, self.old_storage_dir]

    def records(self) -> List[Path]:
        """The records that moved with the knowledge base, and the record of the old storage's conversion."""
        from orchestrator.rag.migration import RECORD_NAME
        from orchestrator.store_service.move import move_files
        return [self.state_dir / name for name in move_files()] + [self.state_dir / RECORD_NAME]

    @classmethod
    def of(cls, framework: Any) -> "OwnCopy":
        return cls(Path(framework.config.user_state_dir))


@dataclass
class MoveOffer:
    """The move as it is offered: the store the knowledge base is kept in, the size of the person's own copy, whether
    the service's embedding model must be downloaded first (None when the service cannot tell) and how large it is,
    and the old snapshots, for the person's choice per snapshot."""
    store: str
    own_bytes: int
    download_needed: Optional[bool]
    download_gb: float
    old_snapshots: List[Any] = field(default_factory=list)


@dataclass
class OldCopyDeletion:
    """What a deletion of the old copy did: every item gone (`done`), the items deleted, the space freed (for good
    only), the trash entries, and per item that stayed its plain reason (`problems`) and what stayed of it on disk
    (`remaining`, full paths: for the person's own text only)."""
    done: bool = False
    deleted: List[str] = field(default_factory=list)
    freed_bytes: int = 0
    trash_ids: List[str] = field(default_factory=list)
    problems: Dict[str, str] = field(default_factory=dict)
    remaining: List[str] = field(default_factory=list)


class NoMove(RuntimeError):
    """The move is not offered here; the reason says why (for the person)."""


def service_answers(op: str = "knowledge.move_state") -> bool:
    """Whether the service answers now (one try, no waiting for a restart: the offer is asked again next time)."""
    try:
        client.call(op)
    except (client.StoreUnavailable, client.ChannelError, client.StoreRefused):
        return False
    return True


def phase_text(phase: str, done: int, total: int) -> str:
    """One line of the move's progress for the person: the phase and, when it counts, how far it is."""
    words = PHASES.get(phase, phase or "Moving")
    return f"{words}: {done} of {total}" if total else f"{words}..."


def why_not(framework: Any) -> str:
    """Why the move is not offered here ("" when it is): the data moved already, the service is not set up or does
    not answer, or the knowledge base stays in the person's own account."""
    place = where(getattr(framework, "config", None))
    if place.place == SERVICE:
        return "Your knowledge base moved into the store service llmcf-store already."
    if place.place != OWN:
        return f"It cannot be told whether your knowledge base moved: {place.reason}."
    if place.reason != NOT_MOVED:
        return f"Your knowledge base stays in your own account: {place.reason}."
    if not service_answers():
        return ("The store service llmcf-store does not answer now; your knowledge base stays in your own account "
                "until it does.")
    return ""


def offer(framework: Any) -> Optional[MoveOffer]:
    """The move as it is offered here (module text), or None when it is not (`why_not` says why)."""
    if why_not(framework):
        return None
    from orchestrator.Core.knowledge_snapshots import list_snapshots
    from orchestrator.Core.store_switch import current_store
    from orchestrator.rag.migration import folder_bytes
    from orchestrator.store_service.switch_over import knowledge_base
    own = OwnCopy.of(framework)
    size = sum(folder_bytes(f) for f in own.folders() if f.is_dir() and not f.is_symlink())
    size += sum(r.stat().st_size for r in own.records() if r.is_file() and not r.is_symlink())
    try:
        needed, gb = knowledge_base(framework).embedding_download()
    except Exception:  # noqa: BLE001 - the service tells it again when the move begins
        needed, gb = None, 0.0
    return MoveOffer(store=current_store(framework.config), own_bytes=size, download_needed=needed, download_gb=gb,
                     old_snapshots=list_snapshots(own.snapshot_dir))


def prepare_model(framework: Any, on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> bool:
    """Has the service download and load its embedding model; only after the person's yes (GUI or terminal)."""
    from orchestrator.store_service.switch_over import knowledge_base
    return knowledge_base(framework).prepare_models(on_progress)


def _own_rag(framework: Any) -> Any:
    """The person's own knowledge base: the framework's when it holds one, else one made for the move."""
    from orchestrator.store_service.switch_over import in_service
    rag = getattr(framework, "rag_manager", None)
    if rag is not None and not in_service(rag):
        return rag
    from orchestrator.Core.rag_manager import RAGManager
    return RAGManager(framework)


def carry_own_settings(framework: Any, *, service_folder: Optional[Path] = None) -> int:
    """Copies Obsidian's settings of the person's own vault into the vault's .obsidian/ in the service (module text);
    the files copied. Only into an empty .obsidian/ the person can write (settings made there already stay); links
    are neither followed nor copied; nothing when either side has no vault. A file that cannot be copied is skipped
    and logged: the move stands, and the person's own copy keeps the settings until they delete it."""
    from orchestrator.rag.vault_store import OWN_SETTINGS, vault_dir
    source = OwnCopy.of(framework).vault_dir / OWN_SETTINGS
    folder = service_folder if service_folder is not None else own_folder()
    if folder is None or source.is_symlink() or not source.is_dir():
        return 0
    target = vault_dir(folder) / OWN_SETTINGS
    try:
        if target.is_symlink() or not target.is_dir() or any(target.iterdir()) or not os.access(target, os.W_OK):
            return 0
    except OSError:
        return 0
    copied = 0
    for here, dirs, files in os.walk(source, followlinks=False):
        rel = Path(here).relative_to(source)
        for name in list(dirs):
            if (Path(here) / name).is_symlink():
                dirs.remove(name)
                continue
            try:
                (target / rel / name).mkdir(exist_ok=True)
            except OSError as e:
                logger.warning(f"Obsidian's settings folder {rel / name} was not carried over: {e}")
                dirs.remove(name)
        for name in files:
            path = Path(here) / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                shutil.copyfile(path, target / rel / name)
                copied += 1
            except OSError as e:
                logger.warning(f"Obsidian's settings file {rel / name} was not carried over: {e}")
    return copied


def run_move(framework: Any, progress: Progress = None) -> Dict[str, Any]:
    """Moves the person's knowledge base, Ditto's archive and their records into the service (module text) and lets
    this process follow the move; the service's marker, with `settings_carried`: how many files of Obsidian's
    settings were copied into the vault in the service (carry_own_settings). NoMove when it is not offered here,
    MoveFailed when it did not happen, EmbeddingModelNotCached when the service's model is not on this computer yet
    (its download is the person's yes first)."""
    reason = why_not(framework)
    if reason:
        raise NoMove(reason)
    from orchestrator.store_service.move_client import ServiceMove
    from orchestrator.store_service.switch_over import knowledge_base
    rag = _own_rag(framework)
    marker = ServiceMove(knowledge_base(framework)).move(rag, progress)
    if getattr(framework, "rag_manager", None) is not rag:
        rag.close()
    follow = getattr(framework, "_follow_move", None)
    if callable(follow):
        follow()
    return dict(marker, settings_carried=carry_own_settings(framework))


def _start_record(record: str) -> Path:
    from orchestrator.Core.config_manager import ConfigManager
    return ConfigManager.user_state_path() / record


def declined_at_start(record: str = START_RECORD) -> bool:
    """Whether the person answered no to the move begun at start (it is then not begun at start again). `record`: the
    file of that no; the vault's and the records' moves have their own (vault_move_flow.py, records_move_flow.py)."""
    try:
        data = json.loads(_start_record(record).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and bool(data.get("declined"))


def decline_at_start(record: str = START_RECORD) -> None:
    """Keeps the person's no (closed without starting, or no at the terminal): the move is not begun at start again;
    Tools > Knowledge Snapshots... and `llm-cli knowledge move` still offer it. A record that cannot be written only
    means it is asked again at the next start."""
    from orchestrator.utils.atomic import write_private
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        write_private(_start_record(record), json.dumps({"declined": stamp}, indent=2) + "\n")
    except OSError as e:
        logger.debug(f"The no to the move at start was not kept ({e.__class__.__name__}); it is asked again.")


def due_at_start(framework: Any) -> bool:
    """Whether the move begins by itself now, at the first start of the GUI or the first command at a terminal (the
    caller checks the terminal): the person has not answered no, and the move is offered here (why_not)."""
    return due(START_RECORD, lambda: why_not(framework))


def due(record: str, reason_not: Callable[[], str]) -> bool:
    """due_at_start for every move: no kept no (`record`), and no reason not to offer it. Never raises."""
    if declined_at_start(record):
        return False
    try:
        return not reason_not()
    except Exception as e:  # noqa: BLE001 - the offer never stops a start
        logger.debug(f"The move at start was not checked: {e}")
        return False


def moved(framework: Any) -> bool:
    """Whether the person's data moved into the service (the marker is in their folder there)."""
    return where(getattr(framework, "config", None)).place == SERVICE


def old_snapshots(framework: Any) -> List[Any]:
    """The snapshots still in the person's own folder (knowledge_snapshots.SnapshotFile), oldest first."""
    from orchestrator.Core.knowledge_snapshots import list_snapshots
    return list_snapshots(OwnCopy.of(framework).snapshot_dir)


def move_old_snapshot(framework: Any, name: str, way: str, actor: str, progress: Progress = None) -> Dict[str, Any]:
    """Moves one old snapshot into the service, as the person chose (move.WAYS); only after the move, only the person
    (actor gui or cli). The service's record of it {name, way, moved_as, points}. The snapshot stays in the person's
    folder until they delete it (it is listed there)."""
    if not moved(framework):
        raise NoMove("Your knowledge base did not move into llmcf-store yet; an old snapshot moves after it.")
    from orchestrator.store_service.move_client import ServiceMove
    from orchestrator.store_service.switch_over import knowledge_base
    return ServiceMove(knowledge_base(framework)).move_snapshot(OwnCopy.of(framework), name, way, actor, progress)


def _items(own: OwnCopy) -> List[Any]:
    from orchestrator.rag.migration import folder_bytes
    from orchestrator.tools.spec import DeletionItem
    what = {own.storage_dir: "your knowledge base and Ditto's archive in Qdrant Edge, before the move",
            own.vault_dir: "your knowledge base and Ditto's archive in the Markdown vault, before the move",
            own.old_storage_dir: "the knowledge base in the storage of earlier versions"}
    items = []
    for folder in own.folders():
        if folder.is_dir() and not folder.is_symlink():
            items.append(DeletionItem(kind=KIND, speaking_name=f"{folder.name} (old copy)", full_path=str(folder),
                                      file_name=folder.name, size_bytes=folder_bytes(folder), what=what[folder]))
    for record in own.records():
        if record.is_file() and not record.is_symlink():
            items.append(DeletionItem(kind=KIND, speaking_name=f"{record.name} (old copy)", full_path=str(record),
                                      file_name=record.name, size_bytes=record.stat().st_size,
                                      what="a record of your knowledge base, before the move"))
    return items


def plan_of_items(items: List[Any], paths: Optional[Sequence[str]], name: str):
    """The deletion plan of an old copy's `items` (trash or for good), None when there are none. `paths` narrows it to
    those items (the person's choice); a path that is not in it is refused (ValueError)."""
    from orchestrator.Core.deletion import plan_of
    if paths is not None:
        wanted = list(dict.fromkeys(str(p) for p in paths))
        known = {i.full_path for i in items}
        unknown = [p for p in wanted if p not in known]
        if unknown:
            raise ValueError(f"Not part of {name}: {len(unknown)} item(s).")
        items = [i for i in items if i.full_path in wanted]
    return plan_of(items, ("trash", "permanent"))


def old_copy_plan(framework: Any, paths: Optional[Sequence[str]] = None):
    """The deletion plan of the old copy in the person's own folder (module text): offered only after the move, None
    when there is nothing to list (`paths`: plan_of_items). The old snapshots are not in it: they keep the snapshots'
    own plan."""
    if not moved(framework):
        return None
    return plan_of_items(_items(OwnCopy.of(framework)), paths, OLD_COPY_NAME)


def delete_old_copy(framework: Any, accepted: Any, trash: Any = None, audit: Any = None,
                    lock_wait: float = LOCK_WAIT) -> OldCopyDeletion:
    """Deletes exactly the items of the old copy the person accepted (delete_accepted), with the locks of the old
    storage folders held, so a program that still holds the old copy keeps it (nothing is deleted then)."""
    own = OwnCopy.of(framework)

    @contextmanager
    def hold() -> Generator[None, None, None]:
        from filelock import Timeout

        from orchestrator.rag.storage_lock import storage_lock
        locks: List[Any] = []
        try:
            for folder in own.folders():
                if not folder.exists():
                    continue
                lock = storage_lock(folder)
                try:
                    lock.acquire(timeout=lock_wait)
                except Timeout:
                    raise RuntimeError("Your old knowledge base is still open in another framework program; nothing "
                                       "was deleted. Close it, or start it again, and try once more.") from None
                locks.append(lock)
            yield
        finally:
            for lock in reversed(locks):
                lock.release()
    return delete_accepted(accepted, lambda paths: old_copy_plan(framework, paths), hold, name=OLD_COPY_NAME,
                           tool="knowledge", kind=KIND, state_dir=own.state_dir, trash=trash, audit=audit)


def delete_accepted(accepted: Any, plan_again: Callable[[List[str]], Any], hold: Callable[[], ContextManager[None]], *,
                    name: str, tool: str, kind: str, state_dir: Path, trash: Any, audit: Any,
                    root_of: Optional[Callable[[Path], Tuple[Path, str]]] = None) -> OldCopyDeletion:
    """The deletion of an old copy after a move, of the knowledge base (above), of the vault (vault_move_flow.py) and of
    the records (records_move_flow.py):
    exactly the items the person accepted (Core/deletion.py), into the trash or for good, in the GUI or at a terminal.
    The plan is built again first (`plan_again`) and must be the accepted one (PlanChanged otherwise); the deletion is
    audited before anything goes; `hold` holds the old copy's locks (a RuntimeError of it: nothing is deleted).
    `root_of`: the data folder an item lies in with its name for the trash, where that is not the state folder."""
    from orchestrator.Core.deletion import kept_reason, require_person, require_same
    from orchestrator.utils.actors import is_person
    from orchestrator.utils.atomic import remove_file, remove_tree
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError(f"Only the person deletes {name}, in the GUI or at a terminal.")
    require_same(accepted, plan_again([i.full_path for i in accepted.plan.items]), name)
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError("The trash is not available; nothing was deleted.")
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError("The audit log is not available, so nothing was deleted.")
    with hold():
        total = sum(i.size_bytes for i in accepted.plan.items)
        try:
            audit.record(accepted.actor, tool, "framework", "person", "old_copy_deleted", approved=True,
                         arguments={"items": len(accepted.plan.items), "bytes": total, "mode": accepted.mode},
                         detail=f"{name} " + ("moved to the trash" if accepted.mode == "trash" else "deleted for good"),
                         extra=accepted.audit_extra())
        except Exception:  # noqa: BLE001 - the reason could name a host path
            raise RuntimeError("The audit log cannot record the deletion; nothing was deleted.") from None
        result = OldCopyDeletion()
        for item in accepted.plan.items:
            path = Path(item.full_path)
            try:
                if accepted.mode == "trash":
                    root, label = root_of(path) if root_of is not None else (state_dir, "state")
                    entry = trash.move(kind, path, root, label, item.speaking_name, accepted, accepted.actor)
                    result.trash_ids.append(entry.id)
                elif path.is_dir() and not path.is_symlink():
                    left = remove_tree(path)
                    if left:
                        result.remaining.extend(str(p) for p in left)
                        result.problems[item.speaking_name] = kept_reason(path, left)
                        continue
                    result.freed_bytes += item.size_bytes
                elif path.is_file() and not path.is_symlink():
                    remove_file(path)
                    result.freed_bytes += item.size_bytes
                else:
                    raise OSError("not a plain folder or file")
            except Exception as e:  # noqa: BLE001 - a TrashError or an OSError: the item stays and is reported
                result.problems[item.speaking_name] = type(e).__name__ if isinstance(e, OSError) else str(e)
                continue
            result.deleted.append(item.speaking_name)
        result.done = not result.problems
        return result


__all__ = ["KIND", "MoveOffer", "NoMove", "OLD_COPY_NAME", "OldCopyDeletion", "OwnCopy", "PHASES", "START_RECORD",
           "carry_own_settings", "decline_at_start", "declined_at_start", "delete_accepted", "delete_old_copy", "due",
           "due_at_start", "move_old_snapshot", "moved", "offer", "old_copy_plan", "old_snapshots", "phase_text",
           "plan_of_items", "prepare_model", "run_move", "service_answers", "why_not"]
