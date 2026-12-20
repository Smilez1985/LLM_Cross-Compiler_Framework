#!/usr/bin/env python3
"""
Knowledge-base snapshots as the person sees them.

Before every Deep Ingest, every index of the framework's own documents, every restore and every knowledge pack import,
the knowledge base is saved as a snapshot (`knowledge_snapshots/` in the per-user folder), so the change can be undone.
There is no limit: the framework keeps as many as the disk holds and deletes none by itself, on any channel, and no
count of them reminds or warns (DESIGN round 6; round 5 f: deleting always asks the person, with the full
list). `llm-cli knowledge snapshots` and Tools > Knowledge Snapshots... list each one with its full path, file name,
size and what it is; to free space the person deletes the ones they choose (multiple choice, nothing ticked by
default) or exports them.

- Deleting (`snapshot_plan`, `delete_snapshots`): exactly the snapshots the person ticked, after the person accepted
  that list in the framework's deletion dialog or at a terminal; into the trash (the default: restorable, the space
  stays used) or for good. Audited (`snapshots_pruned`) before anything is moved or deleted.
- Exporting (`export_snapshots`): copies the chosen snapshots to a folder the person picks (on this computer, a USB
  stick, a network share). Each copy is checked against the original by sha256 before it counts as done; a copy that
  does not match is removed again and reported. Exporting never deletes or changes a snapshot. It reads through a
  `LocalSnapshots` source (the snapshot folder on this computer, the default); the store service's snapshots come
  through the client's own source, which the service hands over in parts (store_service/knowledge_client.py).
- Room on the disk (`snapshot_room`, DESIGN round 8, answer 2): before a snapshot is made, its size is
  estimated. When it does not fit on the disk of the snapshot folder (beside the reserve that always stays free and what
  other calls reserved), no snapshot is made and the change that needed it does not run either: there is no "continue
  anyway" (`SnapshotNoRoom`, blocker `snapshot_no_room`); the person gets the list to delete or export snapshots. When
  it fits but leaves little free space, that is a situation warning (`disk_tight`). Nothing is ever deleted to make
  room.

- The check before an index of the framework's documents (`snapshot_space`, moved from tools/tools_framework_docs.py
  by consolidation chain c1-imports; the GUI, the CLI and the index tool share it): the largest snapshot so far or the
  estimate of the knowledge base it is handed (`rag.snapshot_estimate`), whichever is larger, against the free space.

This module reads the folder only; it never opens the knowledge base itself (no embedding model, no Qdrant):
`snapshot_space` asks the knowledge base its caller already opened.
"""

import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.utils.helpers import sha256_file as _sha256
from orchestrator.utils.next_steps import WithSteps
from orchestrator.utils.sizes import format_size
from orchestrator.utils.actors import is_person


def _size(n: int) -> str:
    """A size in this module's sentences, which the CLI, Mojo and AI callers read in English: the one formatter."""
    return format_size(n, "en")


FOLDER = "knowledge_snapshots"
SUFFIX = ".jsonl.gz"
# What the person's listings say about keeping and deleting (the CLI and the GUI show the same words).
KEEPING_NOTE = ("There is no limit: the framework keeps as many snapshots as the disk holds and deletes no snapshot by "
                "itself. To free space, copy the ones you want to keep elsewhere (export) or delete the ones you "
                "choose (they go to the trash first, where you can restore them).")

# What a snapshot is, by the prefix the framework gives its name.
_WHAT = (("pre_ingest_", "backup of the knowledge base taken before a Deep Ingest"),
         ("pre_codebase_", "backup of the knowledge base taken before the framework's own documents were indexed"),
         ("pre_restore_", "backup of the knowledge base taken before an earlier snapshot was restored"),
         ("pre_pack_", "backup of the knowledge base taken before a knowledge pack was imported"))
# What the person can do when a snapshot does not fit (the CLI, the GUI and the AI's refusal say the same).
FREE_SPACE_STEP = ("Free space first: delete or export the knowledge snapshots you no longer need (Tools > Knowledge "
                   "Snapshots... in the GUI, 'llm-cli knowledge snapshots prune' or 'llm-cli knowledge snapshots "
                   "export NAME --to FOLDER' in a terminal), or free space on that disk otherwise. Nothing is deleted "
                   "by itself.")


@dataclass(frozen=True)
class SnapshotFile:
    """One snapshot as the person sees it: its name, its full path, its size and when it was taken."""
    name: str
    path: Path
    size_bytes: int
    modified: float

    @property
    def file_name(self) -> str:
        return self.path.name

    @property
    def what(self) -> str:
        return next((what for prefix, what in _WHAT if self.name.startswith(prefix)), "snapshot of the knowledge base")

    @property
    def taken(self) -> str:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(self.modified))


def snapshot_folder(state_dir: Any) -> Path:
    return Path(state_dir) / FOLDER


def snapshot_files(folder: Path) -> List[Path]:
    """The snapshot files in `folder`, oldest first (a file removed meanwhile is left out)."""
    if not folder.is_dir():
        return []
    stamped = []
    for path in folder.glob(f"*{SUFFIX}"):
        try:
            stamped.append((path.stat().st_mtime, path.name, path))
        except OSError:
            continue
    return [path for _, _, path in sorted(stamped)]


def list_snapshots(folder: Path) -> List[SnapshotFile]:
    """Every snapshot in `folder`, oldest first, with its size and time."""
    out = []
    for path in snapshot_files(folder):
        try:
            info = path.stat()
        except OSError:
            continue
        out.append(SnapshotFile(name=path.name[:-len(SUFFIX)], path=path, size_bytes=int(info.st_size),
                                modified=float(info.st_mtime)))
    return out


# --- room for the next snapshot (DESIGN round 8, answer 2) --------------------------------------------------

@dataclass(frozen=True)
class SnapshotRoom:
    """Whether a new snapshot of about `estimate` bytes fits on the disk of the snapshot folder: `check` is the
    disk_plan.DiskCheck of that disk (free space, the reserve that always stays free, what other calls reserved and what
    lies in the trash), `folder_bytes` what the snapshots there take now. Every number is an estimate."""
    estimate: int
    folder_bytes: int
    check: Any

    @property
    def verdict(self) -> str:
        """enough, tight (fits, but leaves little free space: a situation warning) or does_not_fit (a blocker)."""
        return self.check.verdict if self.check is not None else "enough"

    @property
    def fits(self) -> bool:
        return self.verdict != "does_not_fit"

    @property
    def free(self) -> int:
        return int(self.check.free) if self.check is not None else 0

    def sentence(self) -> str:
        """The numbers in one plain sentence, without a path (it reaches AI callers too)."""
        if self.check is None:
            return f"the snapshot needs about {_size(self.estimate)} (estimate)"
        c = self.check
        others = f", {_size(c.reserved_by_others)} reserved by other calls" if c.reserved_by_others else ""
        trash = f", {_size(c.trash_bytes)} of it in the trash" if c.trash_bytes else ""
        verdict = {"enough": "enough", "tight": "enough, but tight", "does_not_fit": "not enough"}[c.verdict]
        return (f"the snapshot needs about {_size(self.estimate)} (estimate); {_size(c.free)} free on that "
                f"disk{trash}{others}, {_size(c.reserve)} must stay free: {verdict}. The snapshots there use "
                f"{_size(self.folder_bytes)}")


class SnapshotNoRoom(WithSteps, KnowledgeBaseError):
    """The snapshot taken before a change does not fit on the disk: no snapshot was made and the change does not run
    (there is no "continue anyway"). Blocker `snapshot_no_room`; the message names no path."""
    blocker = "snapshot_no_room"

    def __init__(self, room: SnapshotRoom, what: str = "the change"):
        self.room = room
        self.next = FREE_SPACE_STEP
        super().__init__(f"Not enough disk space for the knowledge snapshot taken before {what}: {room.sentence()}. "
                         f"No snapshot was made and nothing was changed. {FREE_SPACE_STEP}")


def folder_bytes(folder: Path) -> int:
    return sum(s.size_bytes for s in list_snapshots(Path(folder)))


def newest_size(folder: Path) -> int:
    """The size of the newest snapshot (0 without one): the estimate of the next one when the knowledge base itself is
    not opened (the doctor, a check before a question)."""
    snapshots = list_snapshots(Path(folder))
    return snapshots[-1].size_bytes if snapshots else 0


def _disk_usage(path: str):
    """The free space of a disk (tests replace it: the test disk's own free space must never decide a test)."""
    return shutil.disk_usage(path)


def snapshot_room(folder: Path, estimate: int, state_dir: Optional[Path] = None, disk_usage: Any = None) -> SnapshotRoom:
    """The room for a snapshot of about `estimate` bytes in `folder` (its nearest existing parent's disk), beside the
    reserve that always stays free (2 GiB or 2 %), what other calls of any process reserved (the ledger in `state_dir`)
    and the trash, which is never counted as free. Never deletes anything."""
    from orchestrator.Core.disk_plan import DiskNeed, ReservationLedger, check_disk
    ledger = ReservationLedger(Path(state_dir)) if state_dir is not None else None
    needed = max(int(estimate or 0), 1)
    try:
        checks = check_disk([DiskNeed("knowledge snapshots", Path(folder), needed, "knowledge snapshot")], ledger,
                            disk_usage=disk_usage or _disk_usage)
    except OSError:
        checks = []
    check = checks[0] if checks and checks[0].total else None
    return SnapshotRoom(estimate=int(estimate or 0), folder_bytes=folder_bytes(folder), check=check)


def room_before(state_dir: Any, estimate: Optional[int] = None, disk_usage: Any = None) -> Optional[SnapshotRoom]:
    """The room for the next snapshot as far as it can be told without opening the knowledge base (before a question,
    in the doctor): the newest snapshot's size is the estimate unless `estimate` is given. None without a per-user
    folder. The snapshot itself checks again with an estimate from the knowledge base (RAGManager.create_snapshot)."""
    if state_dir is None:
        return None
    folder = snapshot_folder(state_dir)
    return snapshot_room(folder, newest_size(folder) if estimate is None else estimate, Path(state_dir), disk_usage)


# What the person's listings say about the disk and the next snapshot (`llm-cli knowledge snapshots` and Tools >
# Knowledge Snapshots... show the same words; the GUI has them in both languages, l10n_artifacts and l10n_knowledge).
DISK_LINE = "The snapshots use {size}; {free} are free on that disk."
NEXT_DOES_NOT_FIT = ("The next snapshot (about {size}) does not fit: Deep Ingest, restoring a snapshot and importing a "
                     "knowledge pack are refused until there is room.")
NEXT_TIGHT = "The next snapshot (about {size}) still fits, but leaves little free space."


@dataclass(frozen=True)
class SnapshotDisk:
    """What the snapshots use (`total`) against the free space of their disk, and whether the next snapshot fits
    (`room`: room_before, the newest snapshot's size as the estimate)."""
    total: int
    room: SnapshotRoom

    @property
    def verdict(self) -> str:
        return self.room.verdict

    def line(self) -> str:
        return DISK_LINE.format(size=_size(self.total), free=_size(self.room.free))

    def warning(self) -> str:
        """The warning about the next snapshot ("" when it fits with room to spare); a snapshot that does not fit names
        the person's way to free space (FREE_SPACE_STEP)."""
        size = _size(self.room.estimate)
        if self.verdict == "does_not_fit":
            return f"{NEXT_DOES_NOT_FIT.format(size=size)} {FREE_SPACE_STEP}"
        if self.verdict == "tight":
            return NEXT_TIGHT.format(size=size)
        return ""


def snapshot_disk(state_dir: Any, total: Optional[int] = None, disk_usage: Any = None) -> Optional[SnapshotDisk]:
    """The disk line of the snapshot listings (CLI and GUI): what the snapshots use (`total`, default: the folder's
    snapshots) against the free space of their disk, and the room for the next snapshot (room_before). None when there
    is no per-user folder or the disk cannot be read. Reads only; nothing is deleted."""
    try:
        room = room_before(state_dir, disk_usage=disk_usage)
    except OSError:
        return None
    if room is None or room.check is None:
        return None
    return SnapshotDisk(total=room.folder_bytes if total is None else int(total), room=room)


def require_room(room: SnapshotRoom, what: str = "the change") -> SnapshotRoom:
    """SnapshotNoRoom when the snapshot does not fit; the room otherwise (its verdict may be tight)."""
    if not room.fits:
        raise SnapshotNoRoom(room, what)
    return room


# --- deleting exactly the snapshots the person chose -----------------------------------------------------------------

def snapshot_plan(folder: Path, names: Optional[Iterable[str]] = None):
    """The deletion plan of the snapshots `names` (default: every snapshot, for the multiple choice): each with its
    name, full path, file name, size and what it is (with the time it was taken), oldest first. A name that is not a
    snapshot in `folder` is refused (ValueError); None when there is nothing to list."""
    from orchestrator.Core.deletion import plan_of
    from orchestrator.tools.spec import DeletionItem
    snapshots = {s.name: s for s in list_snapshots(Path(folder))}
    wanted = list(snapshots) if names is None else list(dict.fromkeys(names))
    unknown = [n for n in wanted if n not in snapshots]
    if unknown:
        raise ValueError(f"No such knowledge snapshot: {', '.join(unknown[:5])}.")
    items = [DeletionItem(kind="knowledge_snapshot", speaking_name=s.name, full_path=str(s.path),
                          file_name=s.file_name, size_bytes=s.size_bytes, what=f"{s.what} (taken {s.taken})")
             for s in sorted((snapshots[n] for n in wanted), key=lambda s: (s.modified, s.name))]
    return plan_of(items, ("trash", "permanent"))


@dataclass
class SnapshotDeletion:
    """What a deletion did: the snapshots moved to the trash or deleted for good, the bytes freed now (0 for the
    trash: the space stays used until the person empties it) and the ones that failed (name, reason)."""
    done: List[str] = field(default_factory=list)
    freed_bytes: int = 0
    trash_ids: List[str] = field(default_factory=list)
    failed: List[Tuple[str, str]] = field(default_factory=list)
    # speaking name -> the full paths that stayed (Core/deletion.note_kept), for the person's own text only
    remaining: Dict[str, List[str]] = field(default_factory=dict)


def delete_snapshots(folder: Path, accepted: Any, trash: Any = None, audit: Any = None) -> SnapshotDeletion:
    """Deletes exactly the snapshots of the plan the person accepted (orchestrator/Core/deletion.py): into the trash
    of the per-user folder (`trash`, a Trash) or for good. The plan is built again first and must be the accepted one
    (PlanChanged otherwise: nothing is deleted); the deletion is audited before anything goes (RuntimeError, nothing
    deleted, without the audit). Only the person: in the GUI or at a terminal (PermissionError otherwise)."""
    from orchestrator.Core.deletion import require_person, require_same
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError("Only the person deletes knowledge snapshots, in the GUI or at a terminal.")
    folder = Path(folder)
    names = [i.speaking_name for i in accepted.plan.items]
    try:
        current = snapshot_plan(folder, names)
    except ValueError:
        current = None
    require_same(accepted, current, "the list of knowledge snapshots")
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError("The trash is not available; no snapshot was deleted.")
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError("The audit log is not available, so no snapshot was deleted.")
    try:
        audit.record(accepted.actor, "knowledge", "framework", "person", "snapshots_pruned", approved=True,
                     arguments={"snapshots": names, "bytes": accepted.plan.total_bytes, "mode": accepted.mode},
                     detail=f"{len(names)} knowledge snapshots "
                            + ("moved to the trash" if accepted.mode == "trash" else "deleted for good"),
                     extra=accepted.audit_extra())
    except Exception:  # noqa: BLE001 - the reason could name a host path
        raise RuntimeError("The audit log cannot record the deletion; no snapshot was deleted.") from None
    result = SnapshotDeletion()
    state_dir = folder.parent
    for item in accepted.plan.items:
        path = Path(item.full_path)
        try:
            if accepted.mode == "trash":
                entry = trash.move("knowledge_snapshot", path, state_dir, "state", item.speaking_name, accepted,
                                   accepted.actor)
                result.trash_ids.append(entry.id)
            else:
                if path.is_symlink() or not path.is_file():
                    raise OSError("not a plain file")
                from orchestrator.Core.deletion import note_kept
                from orchestrator.utils.atomic import remove_tree
                if note_kept(result, item.speaking_name, path, remove_tree(path)):
                    continue   # it stays: kept, with its path for the person
                result.freed_bytes += item.size_bytes
        except Exception as e:  # noqa: BLE001 - a TrashError or an OSError: that snapshot stays and is reported
            result.failed.append((item.speaking_name, type(e).__name__ if isinstance(e, OSError) else str(e)))
            continue
        result.done.append(item.speaking_name)
    return result


# --- exporting (copying elsewhere; never deletes) ---------------------------------------------------------------------

@dataclass
class ExportedSnapshot:
    """One snapshot of an export: the copy's full path, whether it is done (its sha256 matches the original) and,
    when not, why; and how many excerpts of private pages the file holds (a snapshot is the person's own backup and
    keeps them, so the export warns that the file is not to be passed on)."""
    name: str
    copy: str
    size_bytes: int
    sha256: str = ""
    ok: bool = False
    problem: str = ""
    private: int = 0

    @property
    def private_note(self) -> str:
        return PRIVATE_EXPORT_NOTE.format(n=self.private) if self.private else ""


PRIVATE_EXPORT_NOTE = ("This snapshot holds {n} excerpt(s) of private pages (your own saved copies of pages that could "
                       "not be crawled). It is your backup: do not pass the file on, share it or put it online.")


def private_in_snapshot(path: Path) -> int:
    """How many private excerpts a snapshot file says it holds (the `private` count of its header; 0 for a snapshot
    made before the count existed or one that cannot be read)."""
    import gzip
    import json
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            header = json.loads(f.readline() or "{}")
    except (OSError, ValueError, EOFError):
        return 0
    count = header.get("private") if isinstance(header, dict) else 0
    return count if isinstance(count, int) and not isinstance(count, bool) and count > 0 else 0


EXPORT_CHUNK = 1 << 20   # bytes an export reads at a time from a snapshot on this computer


class LocalSnapshots:
    """Where an export reads its snapshots: a snapshot folder on this computer (the person's own). A source gives the
    snapshots, the sha256 of one, how many private excerpts it holds and its bytes in parts, and names the per-user
    folder whose reservation ledger counts at the destination (None: none). The store service's snapshots come through
    the client's own source with the same methods (store_service/knowledge_client.py)."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def snapshots(self) -> List[SnapshotFile]:
        return list_snapshots(self.folder)

    def ledger_dir(self) -> Optional[Path]:
        return self.folder.parent if self.folder.name == FOLDER else None   # the per-user folder's ledger

    def sha256(self, snap: SnapshotFile) -> str:
        return _sha256(snap.path)

    def private(self, snap: SnapshotFile) -> int:
        return private_in_snapshot(snap.path)

    def chunks(self, snap: SnapshotFile) -> Iterator[bytes]:
        with open(snap.path, "rb") as f:
            while True:
                data = f.read(EXPORT_CHUNK)
                if not data:
                    return
                yield data


def _copy_checked(chunks: Iterable[bytes], target: Path, original: str) -> str:
    """Writes `chunks` (a snapshot's bytes, in parts) to the new file `target` through an unfinished file next to it
    and returns the copy's sha256; the unfinished file is the export's own and is removed again whatever happens.
    OSError on a failure, ValueError when the copy does not match `original`."""
    partial = target.with_name(f".{target.name}.{os.getpid()}.part")
    try:
        with open(partial, "xb") as dst:
            for data in chunks:
                dst.write(data)
            dst.flush()
            os.fsync(dst.fileno())
        copied = _sha256(partial)
        if copied != original:
            raise ValueError("the copy does not match the original (sha256); it was removed again")
        try:
            os.link(partial, target)   # never replaces a file that appeared meanwhile
        except FileExistsError:
            raise
        except OSError:   # a file system without hard links (a FAT USB stick, some network shares)
            if os.path.lexists(target):
                raise FileExistsError(str(target)) from None
            os.rename(partial, target)
        return copied
    finally:
        close = getattr(chunks, "close", None)   # a generator's open file (or call) ends here, not at collection
        if callable(close):
            close()
        try:
            if os.path.lexists(partial):
                partial.unlink()
        except OSError:
            pass


def export_snapshots(folder: Path, names: Iterable[str], destination: Path,
                     source: Optional[Any] = None) -> List[ExportedSnapshot]:
    """Copies the snapshots `names` into the existing folder `destination` (on this computer, a USB stick, a network
    share) and checks each copy against the original by sha256. A file of the same name that is there already is
    never overwritten (it counts as done only when it has the same content). A copy that does not match is removed
    again (it is the export's own unfinished file) and reported. Nothing in `folder` is changed. `source` is where the
    snapshots are read (LocalSnapshots(folder) by default; `folder` is the snapshots' own folder either way). ValueError
    for an unknown name, a destination that is not a folder, or one without room for every copy."""
    folder, destination = Path(folder), Path(destination)
    source = source if source is not None else LocalSnapshots(folder)
    snapshots = {s.name: s for s in source.snapshots()}
    wanted = list(dict.fromkeys(names))
    unknown = [n for n in wanted if n not in snapshots]
    if unknown:
        raise ValueError(f"No such knowledge snapshot: {', '.join(unknown[:5])}.")
    if not wanted:
        raise ValueError("Choose at least one snapshot to export.")
    if not destination.is_dir():
        raise ValueError(f"{destination} is not a folder.")
    try:
        same = destination.resolve() == folder.resolve()
    except OSError:
        same = False
    if same:
        raise ValueError("Choose a folder other than the snapshots' own folder.")
    needed = sum(snapshots[n].size_bytes for n in wanted if not os.path.lexists(destination / snapshots[n].file_name))
    # the one disk rule (A4): the reserve stays free there beside what running builds and downloads reserved
    from orchestrator.Core.disk_plan import ReservationLedger, room
    state = source.ledger_dir()
    ledger = ReservationLedger(state) if state is not None else None
    try:
        check = room(destination, needed, ledger=ledger) if needed else None
    except OSError:
        check = None
    if check is not None and not check.fits:
        others = (f", {_size(check.reserved_by_others)} of it reserved by running builds or downloads"
                  if check.reserved_by_others else "")
        raise ValueError(f"{destination} has {_size(check.free)} free{others}; the export needs "
                         f"{_size(needed)} and {_size(check.reserve)} must stay free there.")
    results = []
    for name in wanted:
        snap = snapshots[name]
        target = destination / snap.file_name
        result = ExportedSnapshot(name=name, copy=str(target), size_bytes=snap.size_bytes)
        results.append(result)
        try:
            original = source.sha256(snap)
            result.private = source.private(snap)
            if os.path.lexists(target):
                if not target.is_symlink() and target.is_file() and _sha256(target) == original:
                    result.sha256, result.ok = original, True
                    result.problem = "already there with the same content"
                else:
                    result.problem = "a different file of that name is there already; nothing was overwritten"
                continue
            result.sha256 = _copy_checked(source.chunks(snap), target, original)
            result.ok = True
        except FileExistsError:
            result.problem = "a different file of that name is there already; nothing was overwritten"
        except ValueError as e:
            result.problem = str(e)
        except OSError as e:
            result.problem = f"could not be copied ({type(e).__name__}: {e.strerror or e})"
    return results



# --- the snapshot check before an index (moved unchanged from tools/tools_framework_docs.py, chain c1-imports) ---

def files_size(paths: List) -> int:
    total = 0
    for path in paths:
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return total


def folder_size(folder: Path) -> int:
    """The bytes of the files below `folder` (linked folders are not followed); 0 for a folder that is not there."""
    total = 0
    for base, _dirs, names in os.walk(folder):
        total += files_size([Path(base) / name for name in names])
    return total


def snapshot_space(rag, disk_usage=None) -> List:
    """The disk check (disk_plan.DiskCheck per file system) of the snapshot taken before the index: about the size of
    the largest snapshot so far or of the next snapshot as the knowledge base estimates it (rag.snapshot_estimate, the
    same estimate create_snapshot checks), whichever is larger, so the first snapshot is checked too. When the
    knowledge base cannot give an estimate, the size of its own storage folder stands in. A check that does not fit
    means: nothing is indexed (no snapshot, no "continue anyway"); "tight" is a situation warning. Its sentences name
    labels, never a path. A knowledge base that makes this check itself (the one in llmcf-store, on the service's own
    disk: knowledge_client.ServiceKnowledge.snapshot_space) gives its own checks."""
    if callable(getattr(type(rag), "snapshot_space", None)):
        return list(rag.snapshot_space())
    from orchestrator.Core.disk_plan import DiskNeed, check_disk
    folder = Path(rag.snapshot_dir)
    largest = max((files_size([p]) for p in folder.glob("*.jsonl.gz")), default=0) if folder.is_dir() else 0
    estimate = getattr(rag, "snapshot_estimate", None)
    try:
        held = int(estimate()) if callable(estimate) else None
    except Exception:  # the knowledge base cannot be read now: its storage folder gives the size
        held = None
    if held is None:
        storage = getattr(rag, "storage_dir", None)
        held = folder_size(Path(storage)) if storage is not None else 0
    return check_disk([DiskNeed("knowledge snapshots", folder, max(largest, held), "snapshot taken first")],
                      disk_usage=disk_usage)

__all__ = ["DISK_LINE", "ExportedSnapshot", "FOLDER", "FREE_SPACE_STEP", "KEEPING_NOTE", "NEXT_DOES_NOT_FIT",
           "NEXT_TIGHT", "SUFFIX", "SnapshotDeletion", "SnapshotDisk", "SnapshotFile", "SnapshotNoRoom", "SnapshotRoom",
           "delete_snapshots", "export_snapshots", "files_size", "folder_bytes", "folder_size", "list_snapshots",
           "newest_size", "require_room", "room_before", "snapshot_disk", "snapshot_files", "snapshot_folder", "snapshot_plan",
           "snapshot_room", "snapshot_space"]
