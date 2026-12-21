#!/usr/bin/env python3
"""
The move of a person's knowledge base into the store service `llmcf-store`, part (2d-1) of step 2 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts, step (2); decisions of rounds 149 and 153). The service's side; the
person's side is move_client.py.

The person's process hands the service what its own account holds (the knowledge base's points with their vectors,
Ditto's archive, the record of corrections, the record of the last change of store), in parts. The service stages
them in the person's folder (MOVE_FOLDER), compares their counts and content hashes with what the person's process
says it sent, and checks the vectors by a sample: it computes about SAMPLE_SHARE of them itself, with its own
embedding model, chosen at random by the operating system's generator so the sender cannot know which. When every one
matches it keeps the handed vectors; when one differs it computes all of them itself (with progress), so no vector the
sample found wrong enters the knowledge base. It writes them into the person's store in the service, checks every point
by its id and fields and a sample by a search for its own text (Core/store_switch.verify_points), indexes the
framework's own documents itself (a point from the person's process never becomes one: the move leaves them out and
the service reads them from the installation it runs from), makes its own first snapshot and only then writes the
marker that the person's data moved (MARKER). Until 2d-2 switches over, no part of the framework uses the moved data:
the knowledge base stays in the person's own account, and the move is not started by itself (2d-3 switches that on).

The person's old snapshots are the person's choice, per snapshot: they stay in the person's own folder (the default,
nothing reaches the service), move with their vectors computed again by the service (`recompute`), or move as they
are (`as_is`: restoring such a snapshot later brings the vectors of the person's process into the knowledge base; the
marker names each one with its way, so the restore can say so).

Requests (each for the caller only; KnowledgeHost routes them, with the knowledge base's failures):

- `knowledge.move_state`: {moved: the marker or None, staged: what the move under way has staged or None}.

Staging (not recorded: nothing in the knowledge base changes; begin and finish are recorded):

- `knowledge.move_part` {move, alias, points}: points of one collection (alias framework_knowledge or ditto_archive),
  each {id, payload, dense (base64 of little-endian float32), sparse {indices, values}}, appended to the staging in
  the order they come; {received}: the points of that collection staged so far.
- `knowledge.move_upload` {kind, name, offset, data, size}: a file in parts of at most UPLOAD_PART bytes (base64):
  kind `file` (one of MOVE_FILES) or `snapshot` (a snapshot's name, its file `<name>.jsonl.gz`). A part is appended
  only at the file's staged end (`offset`), so an upload cut off goes on where it stopped; the first part carries the
  whole `size`, which must fit on the disk. {staged}: the bytes staged.

Changes (recorded in the person's record of changes, knowledge.AUDIT_FILE):

- `knowledge.move_begin` {store, model, counts, bytes}: a move starts (a move staged before is let go of); refused with
  `already_moved` when the marker is there, and with `move_failed` when the store or the model is not the service's,
  or the disk has no room for it. {move}: its token, which every part and the finish name.
- `knowledge.move_finish` {move, counts: {alias: {points, sha256}}, files: {name: sha256}, framework_docs,
  framework_code}: the checks above, then the write, the check, the framework's own documents, the first snapshot and
  the marker, with progress frames {phase, done, total}. {marker, staging_left: how many items of the staging could
  not be cleared afterwards (the service's log names them; 0 normally)}. The error `move_failed` with what did not match;
  nothing counts as moved until the marker is written, and a new move starts afresh.
- `knowledge.move_snapshot` {name, way, sha256, actor}: one old snapshot the person chose to move (only the person:
  actor gui or cli, else `not_person`), after the move (else `move_failed`); checked by its sha256 and as a snapshot,
  then placed in the service's snapshot folder as it is or with every vector computed again (a snapshot of the
  Markdown vault holds no vectors and moves as it is). A name the service's folder holds already gets "-2", "-3".
  {snapshot: {name, way, moved_as, points}}.
"""

import base64
import binascii
import gzip
import hashlib
import json
import math
import os
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.store_service.knowledge import (MAX_CONTENT, BadRequest, _flag, _number, _text,
                                                  plain)
from orchestrator.store_service.marker import MARKER
from orchestrator.utils.atomic import remove_tree, write_file

READ_OPS = ("knowledge.move_state",)
STAGE_OPS = ("knowledge.move_part", "knowledge.move_upload")
WRITE_OPS = ("knowledge.move_begin", "knowledge.move_finish", "knowledge.move_snapshot")
OPS = READ_OPS + STAGE_OPS + WRITE_OPS

E_MOVE = "move_failed"        # the move did not happen (what did not match, or why it cannot be made now)
E_MOVED = "already_moved"     # the person's data moved already (the marker is there)
MOVE_FOLDER = "knowledge_move"   # the staging of a move under way, in the person's folder in the service
BEGIN_FILE = "begin.json"
SAMPLE_SHARE = 0.02
# A handed vector matches the service's own when their cosine is at least this (the same model on another process or
# thread count computes the same vector up to rounding); the keyword vectors must name the same terms with the same
# weights up to SPARSE_TOLERANCE.
MATCH_COSINE = 0.999
SPARSE_TOLERANCE = 1e-4
EMBED_BATCH = 64
UPLOAD_PART = 512 * 1024
MAX_POINTS_PART = 2000
MAX_POINT_ID = 200
MAX_FILE = 16 * 1024 * 1024
WAYS = ("recompute", "as_is")
FILES_FOLDER = "files"
SNAPSHOTS_FOLDER = "snapshots"
# The room a move needs beside what it hands over: the staging, the store and the first snapshot each hold about as
# much again, and a margin.
ROOM_FACTOR = 3
ROOM_MARGIN = 64 * 1024 * 1024


class MoveFailed(KnowledgeBaseError):
    """The move did not happen (its `code`: E_MOVE or E_MOVED); nothing counts as moved."""

    def __init__(self, message: str, code: str = E_MOVE):
        super().__init__(message)
        self.code = code


def aliases() -> Tuple[str, str]:
    """The collections a move takes over: the knowledge base and Ditto's archive."""
    from orchestrator.Core.rag_manager import COLLECTION_NAME
    from orchestrator.schemas.archive import ARCHIVE_ALIAS
    return COLLECTION_NAME, ARCHIVE_ALIAS


def move_files() -> Tuple[str, str]:
    """The records that move with the knowledge base: the record of corrections and the record of the last change of
    store."""
    from orchestrator.Core.knowledge_corrections import FILE_NAME
    from orchestrator.Core.store_switch import RECORD_NAME
    return FILE_NAME, RECORD_NAME


# --- what both sides compute the same way -----------------------------------------------------------------------------

def point_item(record: Any) -> Dict[str, Any]:
    """A stored point (rag/store.StoredRecord with its vectors) as a move hands it over: its id, its fields, its dense
    vector as base64 of little-endian float32 and its keyword vector, as a snapshot's line holds them."""
    import numpy as np
    from orchestrator.rag.store import DENSE, sparse_of
    vectors = record.vector if isinstance(record.vector, dict) else {}
    item: Dict[str, Any] = {"id": str(record.id), "payload": dict(record.payload or {})}
    dense = vectors.get(DENSE)
    if dense is not None and len(dense):
        item["dense"] = base64.b64encode(np.asarray(dense, dtype="<f4").tobytes()).decode("ascii")
    sparse = sparse_of(vectors)
    if sparse is not None:
        item["sparse"] = {"indices": [int(i) for i in sparse.indices], "values": [float(v) for v in sparse.values]}
    return item


def point_line(item: Dict[str, Any]) -> str:
    """The one line of a point both sides hash: its JSON with sorted keys, so the same point is the same line."""
    return json.dumps(item, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"


def lines_sha256(lines: Iterator[str]) -> Tuple[int, str]:
    """(count, sha256) of points' lines in their order."""
    digest, count = hashlib.sha256(), 0
    for line in lines:
        digest.update(line.encode("utf-8", "surrogatepass"))
        count += 1
    return count, digest.hexdigest()


def is_frameworks_own(payload: Dict[str, Any]) -> bool:
    """A point of the framework's own documents (rag_manager.source_kind "docs"): the service indexes those itself."""
    from orchestrator.store_service.knowledge import FRAMEWORK_SOURCE, FRAMEWORK_TYPE
    return str(payload.get("source") or "").startswith(FRAMEWORK_SOURCE) or payload.get("type") == FRAMEWORK_TYPE


def sample_size(points: int) -> int:
    """About SAMPLE_SHARE of `points`, at least one of a collection that holds any."""
    return min(points, max(1, math.ceil(points * SAMPLE_SHARE))) if points else 0


def dense_of(item: Dict[str, Any], dim: int) -> Optional[List[float]]:
    """The handed dense vector of a point, or None when it has none of `dim` dimensions (it then counts as not
    matching, and every vector is computed by the service)."""
    import numpy as np
    raw = item.get("dense")
    if not isinstance(raw, str) or not dim:
        return None
    try:
        vector = np.frombuffer(base64.b64decode(raw, validate=True), dtype="<f4")
    except (binascii.Error, ValueError):
        return None
    if vector.shape != (dim,) or not np.isfinite(vector).all():
        return None
    return vector.astype(float).tolist()


def sparse_item(item: Dict[str, Any]) -> Any:
    """The handed keyword vector of a point as a SparseVec, or None."""
    from orchestrator.rag.embeddings import SparseVec
    raw = item.get("sparse")
    if not isinstance(raw, dict):
        return None
    indices, values = raw.get("indices"), raw.get("values")
    if not isinstance(indices, list) or not isinstance(values, list) or len(indices) != len(values):
        return None
    return SparseVec(indices=[int(i) for i in indices], values=[float(v) for v in values])


def dense_matches(handed: Optional[List[float]], own: List[float]) -> bool:
    if handed is None or len(handed) != len(own):
        return False
    dot = sum(a * b for a, b in zip(handed, own))
    norm = math.sqrt(sum(a * a for a in handed)) * math.sqrt(sum(b * b for b in own))
    return norm > 0 and dot / norm >= MATCH_COSINE


def sparse_matches(handed: Any, own: Any) -> bool:
    if handed is None or own is None:
        return handed is None and own is None
    a = dict(zip((int(i) for i in handed.indices), (float(v) for v in handed.values)))
    b = dict(zip((int(i) for i in own.indices), (float(v) for v in own.values)))
    return a.keys() == b.keys() and all(abs(a[k] - b[k]) <= SPARSE_TOLERANCE * max(1.0, abs(b[k])) for k in b)


def read_marker(folder: Path) -> Optional[Dict[str, Any]]:
    """The marker that the person's data moved into the service, or None."""
    try:
        data = json.loads((Path(folder) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    write_file(path, json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False))


# --- the service's side -----------------------------------------------------------------------------------------------

def _staging(person: Any) -> Path:
    return Path(person.folder) / MOVE_FOLDER


def _begun(person: Any) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads((_staging(person) / BEGIN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _the_move(person: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    begun = _begun(person)
    token = _text(request, "move", limit=64)
    if begun is None or begun.get("move") != token:
        raise MoveFailed("No move with this token is under way; start it again.")
    return begun


def _alias(request: Dict[str, Any]) -> str:
    alias = _text(request, "alias", limit=64)
    if alias not in aliases():
        raise BadRequest(f"alias is one of {', '.join(aliases())}")
    return alias


def _staged_file(person: Any, kind: str, name: str) -> Path:
    """Where an upload of `kind` and `name` is staged; a name that is no file the move takes is refused."""
    from orchestrator.Core.knowledge_snapshots import SUFFIX
    from orchestrator.utils.helpers import sanitize_filename
    if kind == "file":
        if name not in move_files():
            raise BadRequest(f"a file of the move is one of {', '.join(move_files())}")
        return _staging(person) / FILES_FOLDER / name
    if kind == "snapshot":
        if not name or name != sanitize_filename(name) or name.startswith(".") or len(name) > 200:
            raise BadRequest("the snapshot's name is not one the service takes")
        return _staging(person) / SNAPSHOTS_FOLDER / f"{name}{SUFFIX}"
    raise BadRequest("kind is file or snapshot")


def _check_room(folder: Path, need: int, what: str) -> None:
    from orchestrator.Core.disk_plan import ReservationLedger, gb, room
    try:
        check = room(Path(folder), need, ledger=ReservationLedger(Path(folder)))
    except OSError:
        return
    if not check.fits:
        raise MoveFailed(f"Not enough disk space for {what}: it needs about {gb(need)} and {gb(check.reserve)} left "
                         f"free, {gb(check.free)} are free. Nothing was moved.")


def _point(raw: Any) -> Dict[str, Any]:
    """A handed point, checked for its shape: an id, its fields, optional vectors; never one of the framework's own
    documents (the service indexes those itself)."""
    if not isinstance(raw, dict):
        raise BadRequest("a point is an object")
    pid, payload = raw.get("id"), raw.get("payload")
    if not isinstance(pid, str) or not 0 < len(pid) <= MAX_POINT_ID:
        raise BadRequest(f"a point's id is a text of at most {MAX_POINT_ID} characters")
    if not isinstance(payload, dict):
        raise BadRequest("a point's payload is an object")
    if is_frameworks_own(payload):
        raise BadRequest("the framework's own documents are indexed by the service itself")
    item: Dict[str, Any] = {"id": pid, "payload": payload}
    dense = raw.get("dense")
    if dense is not None:
        if not isinstance(dense, str) or len(dense) > 64 * 1024:
            raise BadRequest("a point's dense vector is base64")
        item["dense"] = dense
    sparse = raw.get("sparse")
    if sparse is not None:
        if not isinstance(sparse, dict) or set(sparse) - {"indices", "values"} or not all(
                isinstance(sparse.get(k), list) and len(sparse.get(k)) <= 100_000 for k in ("indices", "values")):
            raise BadRequest("a point's keyword vector is {indices, values}")
        if not all(isinstance(i, int) and not isinstance(i, bool) for i in sparse["indices"]) or not all(
                isinstance(v, (int, float)) and not isinstance(v, bool) for v in sparse["values"]):
            raise BadRequest("a keyword vector holds numbers")
        item["sparse"] = {"indices": sparse["indices"], "values": sparse["values"]}
    if len(point_line(item)) > MAX_CONTENT:
        raise BadRequest("a point is larger than the service takes")
    return item


def serve(op: str, person: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    """The requests that change nothing in the knowledge base: the state, and the staging of the parts."""
    if op == "knowledge.move_state":
        begun = _begun(person)
        return {"moved": read_marker(person.folder), "staged": plain(begun) if begun else None}
    if op == "knowledge.move_part":
        with person.move_lock:
            _the_move(person, request)
            alias = _alias(request)
            points = request.get("points")
            if not isinstance(points, list) or not 0 < len(points) <= MAX_POINTS_PART:
                raise BadRequest(f"points must be a list of 1 to {MAX_POINTS_PART} points")
            lines = [point_line(_point(raw)) for raw in points]
            path = _staging(person) / f"{alias}.jsonl"
            with open(path, "a", encoding="utf-8", newline="\n") as f:
                f.writelines(lines)
            with open(path, encoding="utf-8") as f:
                received = sum(1 for _ in f)
            return {"received": received}
    if op == "knowledge.move_upload":
        return _upload(person, request)
    raise BadRequest(f"no move request {op[:40]!r}")


def _upload(person: Any, request: Dict[str, Any]) -> Dict[str, Any]:
    kind = _text(request, "kind", limit=16)
    name = _text(request, "name", limit=300)
    offset = _number(request, "offset", 0, 0, 1 << 50)
    data = request.get("data")
    if not isinstance(data, str) or len(data) > (UPLOAD_PART * 4) // 3 + 4:
        raise BadRequest(f"data is at most {UPLOAD_PART} bytes as base64")
    try:
        chunk = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise BadRequest("data is base64") from None
    with person.move_lock:
        path = _staged_file(person, kind, name)
        if offset == 0:
            size = _number(request, "size", 0, 0, 1 << 50)
            if kind == "file" and size > MAX_FILE:
                raise MoveFailed(f"The record {name} is larger than a move takes.")
            _check_room(person.folder, size * 2 + ROOM_MARGIN, f"the snapshot {name}" if kind == "snapshot"
                        else f"the record {name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.touch()
        if not path.is_file():
            raise MoveFailed(f"The upload of {name} has not begun; start it from its beginning.")
        staged = path.stat().st_size
        if offset != staged:
            raise MoveFailed(f"The upload of {name} holds {staged} bytes, not {offset}; go on from {staged}.")
        if kind == "file" and staged + len(chunk) > MAX_FILE:
            raise MoveFailed(f"The record {name} is larger than a move takes.")
        with open(path, "ab") as f:
            f.write(chunk)
        return {"staged": staged + len(chunk)}


def prepare(host: Any, person: Any, op: str, request: Dict[str, Any],
            progress: Callable[..., bool]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    """The fields of a recorded request of the move, checked before anything changes: (what the record says, the
    change)."""
    if op == "knowledge.move_begin":
        return _prepare_begin(person, request)
    if op == "knowledge.move_finish":
        return _prepare_finish(host, person, request, progress)
    if op == "knowledge.move_snapshot":
        return _prepare_snapshot(person, request, progress)
    raise BadRequest(f"no move request {op[:40]!r}")


def _service_side(manager: Any) -> Tuple[str, str, int, str]:
    """(store, model, dimensions, store format) of the person's knowledge base in the service."""
    from orchestrator.Core.rag_manager import COLLECTION_NAME
    from orchestrator.Core.store_switch import current_store
    found = manager.with_collection(COLLECTION_NAME, lambda store: (str(store.model_id), int(store.dim or 0),
                                                                     str(store.store_format)))
    return current_store(manager.config), found[0], found[1], found[2]


def _prepare_begin(person: Any, request: Dict[str, Any]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    store = _text(request, "store", limit=32)
    model = _text(request, "model", limit=200, empty=True)
    counts = request.get("counts")
    if not isinstance(counts, dict) or set(counts) - set(aliases()) or not all(
            isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10_000_000 for v in counts.values()):
        raise BadRequest(f"counts names the points of {', '.join(aliases())}")
    size = _number(request, "bytes", 0, 0, 1 << 50)
    arguments = {"store": store, "model": model, "counts": dict(counts), "bytes": size}

    def begin() -> Dict[str, Any]:
        with person.move_lock:
            if read_marker(person.folder) is not None:
                raise MoveFailed("Your data moved into llmcf-store already.", E_MOVED)
            manager = person.manager
            with manager._lock:
                try:
                    own_store, own_model, dim, _ = _service_side(manager)
                finally:
                    manager._close_client()
            if store != own_store:
                raise MoveFailed(f"Your knowledge base is kept in {store}, the request names {own_store}; nothing "
                                 "was moved.")
            if dim and model and model != own_model:
                raise MoveFailed(f"Your knowledge base was built with {model}, the service uses {own_model}; nothing "
                                 "was moved.")
            _check_room(person.folder, size * ROOM_FACTOR + ROOM_MARGIN, "the move of your knowledge base")
            staging = _staging(person)
            if remove_tree(staging, label="the staging of an earlier move"):   # a move never finished starts afresh
                raise MoveFailed("What an earlier move staged could not be cleared away; nothing was moved. "
                                 "The service's log names what stays.")
            staging.mkdir(parents=True)
            token = secrets.token_hex(16)
            _write_json(staging / BEGIN_FILE, {"move": token, "started": datetime.now().isoformat(timespec="seconds"),
                                               "store": store, "model": own_model, "counts": dict(counts),
                                               "bytes": size})
            return {"move": token}
    return arguments, begin


def _staged_points(person: Any) -> Dict[str, List[Dict[str, Any]]]:
    found: Dict[str, List[Dict[str, Any]]] = {}
    for alias in aliases():
        path = _staging(person) / f"{alias}.jsonl"
        items: List[Dict[str, Any]] = []
        if path.is_file():
            with open(path, encoding="utf-8") as f:
                items = [json.loads(line) for line in f if line.strip()]
        found[alias] = items
    return found


def _staged_hashes(person: Any) -> Dict[str, Tuple[int, str]]:
    hashes = {}
    for alias in aliases():
        path = _staging(person) / f"{alias}.jsonl"
        if path.is_file():
            with open(path, encoding="utf-8", newline="\n") as f:
                hashes[alias] = lines_sha256(iter(f))
        else:
            hashes[alias] = lines_sha256(iter(()))
    return hashes


def _sha256(path: Path) -> str:
    from orchestrator.utils.helpers import sha256_file
    return sha256_file(path, follow_links=False)


def _checked_files(person: Any, wanted: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
    """The staged records, each checked by its sha256 and read as the record it is."""
    from orchestrator.Core.knowledge_corrections import FILE_NAME
    found: Dict[str, Dict[str, Any]] = {}
    for name, sha in wanted.items():
        path = _staging(person) / FILES_FOLDER / name
        if not path.is_file() or _sha256(path) != sha:
            raise MoveFailed(f"The record {name} did not arrive as it was sent; nothing was moved.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise MoveFailed(f"The record {name} is no record of the framework; nothing was moved.") from None
        if not isinstance(data, dict) or (name == FILE_NAME and not isinstance(data.get("corrections"), list)):
            raise MoveFailed(f"The record {name} is no record of the framework; nothing was moved.")
        found[name] = data
    return found


def _sample(manager: Any, points: Dict[str, List[Dict[str, Any]]], dim: int,
            progress: Callable[..., bool]) -> Dict[str, int]:
    """Computes about SAMPLE_SHARE of the handed vectors again, chosen by the operating system's generator; {points,
    matched}."""
    from orchestrator.Core.store_switch import passage_of
    from orchestrator.rag.embeddings import check_vectors
    rng = secrets.SystemRandom()
    everything = [(alias, item) for alias, items in points.items() for item in items]
    chosen = rng.sample(everything, sample_size(len(everything)))
    embedder, sparse = manager.models()
    matched = 0
    for n, (alias, item) in enumerate(chosen, 1):
        text = passage_of(alias, item["payload"])
        own = check_vectors(embedder.embed_passages([text]), 1, embedder.dim, embedder.model_id)[0]
        own_sparse = list(sparse.embed_passages([text]))[0]
        if dense_matches(dense_of(item, dim), own) and sparse_matches(sparse_item(item), own_sparse):
            matched += 1
        if not progress(phase="sample", done=n, total=len(chosen)):
            raise MoveFailed("The move was stopped before anything was written; nothing was moved.")
    return {"points": len(chosen), "matched": matched}


def _well_formed(points: Dict[str, List[Dict[str, Any]]], dim: int) -> bool:
    """Whether every handed point carries a dense vector of `dim` finite numbers and a keyword vector."""
    return all(dense_of(item, dim) is not None and sparse_item(item) is not None
               for items in points.values() for item in items)


def _compute_all(manager: Any, points: Dict[str, List[Dict[str, Any]]], progress: Callable[..., bool]) -> None:
    """Every vector computed by the service, in place of the handed ones."""
    from orchestrator.Core.store_switch import passage_of
    from orchestrator.rag.embeddings import check_vectors
    embedder, sparse = manager.models()
    total = sum(len(v) for v in points.values())
    done = 0
    for alias, items in points.items():
        for start in range(0, len(items), EMBED_BATCH):
            batch = items[start:start + EMBED_BATCH]
            texts = [passage_of(alias, item["payload"]) for item in batch]
            dense = check_vectors(embedder.embed_passages(texts), len(texts), embedder.dim, embedder.model_id)
            keyword = list(sparse.embed_passages(texts))
            for item, vector, words in zip(batch, dense, keyword):
                item["_dense"], item["_sparse"] = vector, words
            done += len(batch)
            if not progress(phase="compute", done=done, total=total):
                raise MoveFailed("The move was stopped before anything was written; nothing was moved.")


def _write_store(manager: Any, points: Dict[str, List[Dict[str, Any]]], dim: int,
                 progress: Callable[..., bool]) -> None:
    """Every collection replaced by the moved points (the service's store of the person was not in use before)."""
    model = manager.models()[0].model_id
    total = sum(len(v) for v in points.values())
    done = 0
    for alias, items in points.items():
        def fill(store: Any, items: List[Dict[str, Any]] = items) -> None:
            nonlocal done
            store.recreate()
            for start in range(0, len(items), EMBED_BATCH):
                batch = []
                for item in items[start:start + EMBED_BATCH]:
                    if not dim:
                        dense, words = [], None
                    elif "_dense" in item:
                        dense, words = item["_dense"], item["_sparse"]
                    else:
                        dense, words = dense_of(item, dim), sparse_item(item)
                    batch.append(store.point(item["id"], dense, words, {**item["payload"], "embedding_model": model}))
                store.upsert(batch)
                done += len(batch)
                progress(phase="write", done=done, total=total)
            store.optimize()
        manager.with_collection(alias, fill)


def _prepare_finish(host: Any, person: Any, request: Dict[str, Any],
                    progress: Callable[..., bool]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    counts = request.get("counts")
    if not isinstance(counts, dict) or set(counts) != set(aliases()) or not all(
            isinstance(c, dict) and isinstance(c.get("points"), int) and isinstance(c.get("sha256"), str)
            for c in counts.values()):
        raise BadRequest(f"counts names {{points, sha256}} of {', '.join(aliases())}")
    files = request.get("files")
    files = {} if files is None else files
    if not isinstance(files, dict) or set(files) - set(move_files()) or not all(
            isinstance(v, str) and len(v) == 64 for v in files.values()):
        raise BadRequest(f"files names the sha256 of {', '.join(move_files())}")
    framework_docs = _number(request, "framework_docs", 0, 0, 10_000_000)
    framework_code = bool(_flag(request, "framework_code"))
    arguments = {"counts": {a: int(c["points"]) for a, c in counts.items()}, "files": sorted(files),
                 "framework_docs": framework_docs, "framework_code": framework_code}

    def finish() -> Dict[str, Any]:
        from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
        from orchestrator.Core.store_switch import SwitchFailed, verify_points, write_record, RECORD_NAME
        from orchestrator.Core.knowledge_corrections import FILE_NAME
        started = time.monotonic()
        with person.move_lock:
            begun = _the_move(person, request)
            if read_marker(person.folder) is not None:
                raise MoveFailed("Your data moved into llmcf-store already.", E_MOVED)
            staged = _staged_hashes(person)
            for alias, wanted in counts.items():
                if staged[alias] != (int(wanted["points"]), str(wanted["sha256"])):
                    raise MoveFailed(f"The points of {alias} did not arrive as they were sent ({staged[alias][0]} "
                                     f"of {wanted['points']}); nothing was moved. Start the move again.")
            records = _checked_files(person, files)
            manager = person.manager
            progress(phase="read", done=0, total=sum(int(c["points"]) for c in counts.values()))
            points = _staged_points(person)
            with manager._lock:
                try:
                    store, model, dim, _ = _service_side(manager)
                    if store != begun.get("store") or model != begun.get("model"):
                        raise MoveFailed("The store or the embedding model changed while the move was under way; "
                                         "nothing was moved. Start the move again.")
                    sample = _sample(manager, points, dim, progress) if dim else {"points": 0, "matched": 0}
                    # A vector the sample did not draw is kept only when it is one at all (its dimension, finite).
                    computed = bool(dim) and (sample["matched"] < sample["points"] or not _well_formed(points, dim))
                    if computed:
                        _compute_all(manager, points, progress)
                    _write_store(manager, points, dim, progress)
                    try:
                        checked = verify_points(manager, store, {alias: [(i["id"], i["payload"]) for i in items]
                                                                 for alias, items in points.items()})
                    except SwitchFailed as e:
                        raise MoveFailed(f"{e} Nothing counts as moved; start the move again.") from None
                finally:
                    manager._close_client()
            if FILE_NAME in records:
                _write_json(Path(person.folder) / FILE_NAME, records[FILE_NAME])
            if RECORD_NAME in records:
                write_record(Path(person.folder), records[RECORD_NAME])
            docs: Dict[str, Any] = {"points": framework_docs}
            if framework_docs:
                def step(n: int, total: int, name: str) -> None:
                    progress(phase="index", done=n, total=total, name=name)
                result = manager.ingest_codebase(None, framework_code, progress=step)
                docs.update(indexed=bool(result.get("success")), message=str(result.get("message") or ""),
                            include_code=framework_code)
            manager.last_error = ""
            progress(phase="snapshot", done=0, total=1)
            try:
                snapshot = manager.create_snapshot(f"moved_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                                                   "the move into llmcf-store")
            except SnapshotNoRoom as e:
                raise MoveFailed(f"{e} The data are written in the service, but nothing counts as moved until its "
                                 "first snapshot is made.") from None
            if not snapshot and sum(len(v) for v in points.values()):
                raise MoveFailed("The service's first snapshot could not be made "
                                 f"({manager.last_error or 'see its log'}); nothing counts as moved.")
            marker = {"moved_at": datetime.now().isoformat(timespec="seconds"), "store": store, "model": model,
                      "points": {alias: len(items) for alias, items in points.items()}, "checked": checked,
                      "sample": sample, "vectors": "computed" if computed else ("kept" if dim else "none"),
                      "files": sorted(records), "framework_docs": docs, "snapshot": snapshot, "snapshots": {},
                      "seconds": round(time.monotonic() - started, 1)}
            _write_json(Path(person.folder) / MARKER, marker)
            # the move counts as done; what the staging still holds is named in the service's log, and the next
            # move is refused anyway, so a left-over staging folder only costs room until it is cleared
            left = remove_tree(_staging(person), label="the staging of the finished move")
            return {"marker": plain(marker), "staging_left": len(left)}
    return arguments, finish


def _snapshot_lines(path: Path) -> Iterator[Any]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        yield from f


def _read_header(path: Path) -> Dict[str, Any]:
    from orchestrator.rag.store import SNAPSHOT_FORMAT, SNAPSHOT_VERSIONS
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            header = json.loads(f.readline() or "{}")
    except (OSError, ValueError, EOFError):
        header = None
    if not isinstance(header, dict) or header.get("format") != SNAPSHOT_FORMAT or \
            header.get("version", 1) not in SNAPSHOT_VERSIONS:
        raise MoveFailed(f"{path.name} is no knowledge snapshot this framework reads; it stays where it is.")
    return header


def _snapshot_points(path: Path) -> List[Dict[str, Any]]:
    """Every point of a staged snapshot, each checked for its shape."""
    items = []
    lines = _snapshot_lines(path)
    next(lines, None)
    try:
        for line in lines:
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item, dict) or not isinstance(item.get("id"), (str, int)) or \
                    not isinstance(item.get("payload", {}), dict):
                raise ValueError("a broken point")
            items.append(item)
    except (OSError, ValueError, EOFError):
        raise MoveFailed(f"{path.name} holds a broken point; it stays where it is.") from None
    return items


def _free_name(folder: Path, name: str) -> str:
    from orchestrator.Core.knowledge_snapshots import SUFFIX
    base, n, found = name, 1, name
    while os.path.lexists(folder / f"{found}{SUFFIX}"):
        n += 1
        found = f"{base}-{n}"
    return found


def _prepare_snapshot(person: Any, request: Dict[str, Any],
                      progress: Callable[..., bool]) -> Tuple[Dict[str, Any], Callable[[], Dict[str, Any]]]:
    name = _text(request, "name", limit=200)
    way = _text(request, "way", limit=16)
    sha = _text(request, "sha256", limit=64)
    actor = _text(request, "actor", limit=32)
    if way not in WAYS:
        raise BadRequest(f"way is {' or '.join(WAYS)}")
    arguments = {"name": name, "way": way, "actor": actor}

    def move_snapshot() -> Dict[str, Any]:
        from orchestrator.Core.knowledge_snapshots import SUFFIX
        from orchestrator.utils.actors import is_person
        if not is_person(actor):
            raise PermissionError("Only the person chooses how an old snapshot moves, in the GUI or at a terminal.")
        with person.move_lock:
            marker = read_marker(person.folder)
            if marker is None:
                raise MoveFailed("Your knowledge base moves into llmcf-store first; then its old snapshots.")
            staged = _staged_file(person, "snapshot", name)
            if not staged.is_file() or _sha256(staged) != sha:
                raise MoveFailed(f"The snapshot {name} did not arrive as it was sent; it stays where it is.")
            header = _read_header(staged)
            items = _snapshot_points(staged)
            manager = person.manager
            folder = Path(manager.snapshot_dir)
            folder.mkdir(parents=True, exist_ok=True)
            target = _free_name(folder, name)
            done_way = way if header.get("dim") else "as_is"   # a snapshot of the vault holds no vectors
            if done_way == "as_is":
                os.replace(staged, folder / f"{target}{SUFFIX}")
            else:
                _recompute_snapshot(manager, header, items, folder / f"{target}{SUFFIX}", progress)
                staged.unlink(missing_ok=True)
            record = {"name": name, "way": done_way, "moved_as": target, "points": len(items)}
            marker.setdefault("snapshots", {})[target] = {"from": name, "way": done_way,
                                                          "moved_at": datetime.now().isoformat(timespec="seconds")}
            _write_json(Path(person.folder) / MARKER, marker)
            return {"snapshot": record}
    return arguments, move_snapshot


def _recompute_snapshot(manager: Any, header: Dict[str, Any], items: List[Dict[str, Any]], target: Path,
                        progress: Callable[..., bool]) -> None:
    """The snapshot written again with every vector computed by the service, with the service's embedding model; only
    a snapshot of that model (another model's would not restore into this knowledge base anyway)."""
    import numpy as np
    from orchestrator.Core.rag_manager import COLLECTION_NAME
    from orchestrator.Core.store_switch import passage_of
    from orchestrator.rag.embeddings import check_vectors
    from orchestrator.rag.store import SNAPSHOT_FORMAT, SNAPSHOT_VERSION
    embedder, sparse = manager.models()
    if header.get("embedding_model") != embedder.model_id:
        raise MoveFailed(f"{target.name} was made with {header.get('embedding_model')}, the service uses "
                         f"{embedder.model_id}: it can move as it is or stay where it is.")
    _, _, dim, store_format = _service_side(manager)
    tmp = target.with_name(target.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"format": SNAPSHOT_FORMAT, "version": SNAPSHOT_VERSION, "store": store_format,
                            "collection": header.get("collection"), "embedding_model": embedder.model_id, "dim": dim,
                            "created": header.get("created"), "private": int(header.get("private") or 0),
                            "vectors": "llmcf-store"}) + "\n")
        for start in range(0, len(items), EMBED_BATCH):
            batch = items[start:start + EMBED_BATCH]
            texts = [passage_of(COLLECTION_NAME, dict(item.get("payload") or {})) for item in batch]
            dense = check_vectors(embedder.embed_passages(texts), len(texts), embedder.dim, embedder.model_id)
            keyword = list(sparse.embed_passages(texts))
            for item, vector, words in zip(batch, dense, keyword):
                line = {"id": str(item["id"]), "payload": dict(item.get("payload") or {}),
                        "dense": base64.b64encode(np.asarray(vector, dtype="<f4").tobytes()).decode("ascii"),
                        "sparse": {"indices": [int(i) for i in words.indices],
                                   "values": [float(v) for v in words.values]}}
                f.write(json.dumps(line) + "\n")
            progress(phase="snapshot", done=min(start + EMBED_BATCH, len(items)), total=len(items))
    tmp.replace(target)


def new_lock() -> threading.Lock:
    """The lock of one person's move: one move, part or upload at a time."""
    return threading.Lock()


__all__ = ["E_MOVE", "E_MOVED", "MARKER", "MATCH_COSINE", "MOVE_FOLDER", "MoveFailed", "OPS", "READ_OPS",
           "SAMPLE_SHARE", "STAGE_OPS", "UPLOAD_PART", "WAYS", "WRITE_OPS", "aliases", "dense_matches", "dense_of",
           "is_frameworks_own", "lines_sha256", "move_files", "new_lock", "point_item", "point_line", "prepare",
           "read_marker", "sample_size", "serve", "sparse_item", "sparse_matches"]
