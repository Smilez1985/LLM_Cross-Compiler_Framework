#!/usr/bin/env python3
"""
The person's side of the move of their knowledge base into the store service `llmcf-store`, part (2d-1) of step 2 of
the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts, step (2); decisions of rounds 149 and 153). The
service's side, with what it checks, is move.py.

ServiceMove reads what the person's own account holds (the person's RAGManager: the knowledge base and Ditto's
archive with their vectors, the record of corrections and the record of the last change of store) and hands it to the
service in parts: the points of each collection in their order, then the records, and at the end their counts and
content hashes (move.point_line, move.lines_sha256), which the service compares with what it staged before it checks
the vectors by its sample, writes them, checks them, indexes the framework's own documents itself (the points of those
never leave the person's process), makes its first snapshot and writes the marker. Nothing in the person's own account
is changed or deleted: the old folder stays until the person deletes it.

The person's old snapshots move one by one, as the person chooses for each (move.WAYS, or `keep`: it stays in the
person's folder and nothing is sent); only after the knowledge base moved, and only the person chooses (actor gui or
cli).

Once the marker is written, every part of the framework uses the moved data (switch_over.py); the person's way through
the move (the offer, the model's yes, the old snapshots and the deletion plan of the old copy) is move_flow.py. A
service whose embedding model is not on this computer yet answers `model_missing` (EmbeddingModelNotCached): its
download is the person's yes, as everywhere (ServiceKnowledge.prepare_models).
"""

import base64
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from orchestrator.store_service.knowledge_client import WRITE_SECONDS, ServiceKnowledge
from orchestrator.store_service.move import (MAX_POINTS_PART, UPLOAD_PART, WAYS, aliases, is_frameworks_own,
                                             lines_sha256, move_files, point_item, point_line)

KEEP = "keep"   # an old snapshot that stays in the person's own folder (the default)
# The characters of points one `knowledge.move_part` carries at most (a long message of the protocol, in parts).
PART_CHARACTERS = 8 * 1024 * 1024
Progress = Optional[Callable[[str, int, int], None]]


@dataclass
class MoveData:
    """What the person's own account holds and a move hands over."""
    store: str
    model: str
    lines: Dict[str, List[str]] = field(default_factory=dict)     # collection: its points' lines, in order
    files: Dict[str, bytes] = field(default_factory=dict)          # record name: its bytes
    framework_docs: int = 0      # points of the framework's own documents, left to the service's own index
    framework_code: bool = False  # whether those included code files (indexed again with code)

    def counts(self) -> Dict[str, Dict[str, Any]]:
        found = {}
        for alias in aliases():
            points, sha = lines_sha256(iter(self.lines.get(alias, [])))
            found[alias] = {"points": points, "sha256": sha}
        return found

    @property
    def bytes(self) -> int:
        return sum(len(line) for lines in self.lines.values() for line in lines) + \
            sum(len(data) for data in self.files.values())


def collect(rag: Any, close: bool = True) -> MoveData:
    """Reads the person's knowledge base and Ditto's archive with their vectors (under its lock; closed again after,
    unless `close` is False: the move keeps it open until it is done) and the records that move with them. Changes
    nothing."""
    from orchestrator.Core.rag_manager import COLLECTION_NAME
    from orchestrator.Core.store_switch import current_store
    state = Path(rag._state_dir())
    found: Dict[str, List[Any]] = {}
    with rag._lock:
        try:
            dim, model = rag.with_collection(COLLECTION_NAME, lambda store: (int(store.dim or 0), str(store.model_id)))
            for alias in aliases():
                found[alias] = rag.with_collection(alias, lambda store: list(store.records(True)))
        finally:
            if close:
                rag._close_client()
    data = MoveData(store=current_store(rag.config), model=model if dim else "")
    for alias, records in found.items():
        lines = []
        for record in records:
            payload = dict(record.payload or {})
            if is_frameworks_own(payload):
                data.framework_docs += 1
                data.framework_code = data.framework_code or str(payload.get("extension") or ".md") != ".md"
                continue
            lines.append(point_line(point_item(record)))
        data.lines[alias] = lines
    for name in move_files():
        path = state / name
        if path.is_file() and not path.is_symlink():
            data.files[name] = path.read_bytes()
    return data


def _parts(lines: List[str]) -> Iterator[List[str]]:
    """The lines in parts of at most MAX_POINTS_PART points and about PART_CHARACTERS characters."""
    part: List[str] = []
    size = 0
    for line in lines:
        if part and (len(part) >= MAX_POINTS_PART or size + len(line) > PART_CHARACTERS):
            yield part
            part, size = [], 0
        part.append(line)
        size += len(line)
    if part:
        yield part


def _pieces(data: bytes) -> Iterator[Tuple[int, bytes]]:
    for offset in range(0, max(len(data), 1), UPLOAD_PART):
        yield offset, data[offset:offset + UPLOAD_PART]


def _file_pieces(path: Path) -> Iterator[Tuple[int, bytes]]:
    """A file in parts of UPLOAD_PART bytes, read as it is sent (a snapshot can be larger than the memory)."""
    offset = 0
    with open(path, "rb") as f:
        while True:
            piece = f.read(UPLOAD_PART)
            if not piece and offset:
                return
            yield offset, piece
            if not piece:
                return
            offset += len(piece)


class ServiceMove:
    """The move of the person's data into llmcf-store, over one ServiceKnowledge (its settings travel with every
    request)."""

    def __init__(self, knowledge: ServiceKnowledge):
        self.knowledge = knowledge

    def state(self) -> Dict[str, Any]:
        """{moved: the service's marker or None, staged: a move under way or None}."""
        reply = self.knowledge._request("knowledge.move_state")
        return {"moved": reply.get("moved"), "staged": reply.get("staged")}

    def moved(self) -> Optional[Dict[str, Any]]:
        return self.state()["moved"]

    def move(self, rag: Any, progress: Progress = None) -> Dict[str, Any]:
        """Moves the person's knowledge base, Ditto's archive and their records into the service (the module text);
        the service's marker. MoveFailed when it did not happen (`already_moved` when it had happened before).

        The person's knowledge base is held for the whole move (its lock, and its storage open with the cross-process
        lock): a write of this process waits, another program's is refused while the storage is held, so nothing is
        written into the old copy between reading it and the marker (DESIGN round 156)."""
        with rag._lock:
            try:
                return self._move(rag, progress)
            finally:
                rag._close_client()

    def _move(self, rag: Any, progress: Progress) -> Dict[str, Any]:
        report = progress or (lambda _phase, _done, _total: None)
        data = collect(rag, close=False)
        counts = data.counts()
        total = sum(c["points"] for c in counts.values())
        token = str(self.knowledge._request(
            "knowledge.move_begin", timeout=WRITE_SECONDS, store=data.store, model=data.model,
            counts={alias: c["points"] for alias, c in counts.items()}, bytes=data.bytes).get("move") or "")
        sent = 0
        report("send", 0, total)
        for alias in aliases():
            for part in _parts(data.lines.get(alias, [])):
                self.knowledge._request("knowledge.move_part", timeout=WRITE_SECONDS, move=token, alias=alias,
                                        points=[json.loads(line) for line in part])
                sent += len(part)
                report("send", sent, total)
        for name, content in data.files.items():
            self._upload("file", name, len(content), _pieces(content))

        def frame(found: Dict[str, Any]) -> None:
            report(str(found.get("phase") or ""), int(found.get("done") or 0), int(found.get("total") or 0))
        from orchestrator.utils.helpers import sha256_bytes
        reply = self.knowledge._request(
            "knowledge.move_finish", timeout=WRITE_SECONDS, on_progress=frame, move=token, counts=counts,
            files={name: sha256_bytes(content) for name, content in data.files.items()},
            framework_docs=data.framework_docs, framework_code=data.framework_code)
        return dict(reply.get("marker") or {})

    def _upload(self, kind: str, name: str, size: int, pieces: Iterator[Tuple[int, bytes]]) -> None:
        for offset, piece in pieces:
            fields: Dict[str, Any] = {"size": size} if offset == 0 else {}
            self.knowledge._request("knowledge.move_upload", timeout=WRITE_SECONDS, kind=kind, name=name,
                                    offset=offset, data=base64.b64encode(piece).decode("ascii"), **fields)

    @staticmethod
    def old_snapshots(rag: Any) -> List[Any]:
        """The snapshots in the person's own folder (knowledge_snapshots.SnapshotFile), oldest first."""
        from orchestrator.Core.knowledge_snapshots import list_snapshots
        return list_snapshots(Path(rag.snapshot_dir))

    def move_snapshot(self, rag: Any, name: str, way: str, actor: str,
                      progress: Progress = None) -> Dict[str, Any]:
        """One old snapshot the person chose: `keep` (nothing is sent), `recompute` or `as_is` (move.WAYS). The
        service's record of it {name, way, moved_as, points}. Only the person (actor gui or cli: PermissionError)."""
        from orchestrator.utils.actors import is_person
        from orchestrator.utils.helpers import sha256_file
        if way == KEEP:
            return {"name": name, "way": KEEP, "moved_as": "", "points": 0}
        if way not in WAYS:
            raise ValueError(f"an old snapshot is kept or moved ({', '.join((KEEP,) + WAYS)})")
        if not is_person(actor):
            raise PermissionError("Only the person chooses how an old snapshot moves, in the GUI or at a terminal.")
        snap = next((s for s in self.old_snapshots(rag) if s.name == name), None)
        if snap is None:
            raise ValueError(f"No such knowledge snapshot in your folder: {name}.")
        path = Path(snap.path)
        self._upload("snapshot", name, path.stat().st_size, _file_pieces(path))
        report = progress or (lambda _phase, _done, _total: None)

        def frame(found: Dict[str, Any]) -> None:
            report(str(found.get("phase") or ""), int(found.get("done") or 0), int(found.get("total") or 0))
        reply = self.knowledge._request("knowledge.move_snapshot", timeout=WRITE_SECONDS, on_progress=frame,
                                        name=name, way=way, sha256=sha256_file(snap.path, follow_links=False),
                                        actor=actor)
        return dict(reply.get("snapshot") or {})


__all__ = ["KEEP", "MoveData", "PART_CHARACTERS", "ServiceMove", "collect"]
