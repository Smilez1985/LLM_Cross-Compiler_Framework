#!/usr/bin/env python3
"""
Snapshots of Ditto's archive (DESIGN, Ditto, the archive's rows; decision round 173).

A snapshot of the archive is a file of the store layer like one of the knowledge base (rag/store.py, export_file) and
lies in the same folder, so the one list, the export, the deletion, the trash and the check for room
(Core/knowledge_snapshots.py) serve both. Its name begins with `archive_`; what it holds is told by its header.

- The person makes one at will (`archive_<time>`); the framework makes one before a restore
  (`archive_pre_restore_<time>`), before a file is taken in (`archive_pre_import_<time>`) and before what a file brought
  is removed (`archive_pre_remove_<time>`), and deletes none.
- A restore puts back the whole archive with its copies. The file is read and checked completely before anything
  changes, and what the archive holds is saved first. A snapshot with the vectors of the embedding model in use goes
  back as it is; any other (another model's, or the Markdown vault's, which holds none) is embedded again from its
  texts, before the archive is emptied.

This module knows files and points only; DittoArchive (Core/ditto_archive.py) decides what a valid entry is, and in
llmcf-store the service carries it out (store_service/archive.py). Only the person makes and restores one.
"""

import gzip
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Tuple

from orchestrator.Core.knowledge_snapshots import HOLDS_ARCHIVE, SnapshotFile, list_snapshots
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.utils.said import say

MADE = "archive_"
BEFORE_RESTORE = "archive_pre_restore_"
BEFORE_IMPORT = "archive_pre_import_"
BEFORE_REMOVAL = "archive_pre_remove_"
EMBED_BATCH = 64
Points = List[Tuple[str, Dict[str, Any]]]


@dataclass(frozen=True)
class SnapshotLook:
    """What a snapshot of the archive holds, for the person's decision: its entries, how many of them are confirmed, the
    copies kept for undoing, the embedding model it was made with ("" for the Markdown vault) and whether a restore
    embeds its texts again."""
    name: str
    taken: str
    size_bytes: int
    entries: int
    confirmed: int
    copies: int
    model: str
    embeds_again: bool


@dataclass(frozen=True)
class ArchiveRestored:
    """What a restore did: the snapshot, the backup of what it replaced ("" when the archive was empty), and the
    entries and copies the archive holds now."""
    name: str
    backup: str
    entries: int
    copies: int
    embedded_again: bool


def new_name(prefix: str = MADE) -> str:
    return f"{prefix}{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def of_archive(files: Iterable[SnapshotFile]) -> List[SnapshotFile]:
    """The snapshots of the archive among `files`, newest first."""
    return sorted((f for f in files if f.holds == HOLDS_ARCHIVE), key=lambda f: (f.modified, f.name), reverse=True)


def find(folder: Path, name: str) -> SnapshotFile:
    """The archive's snapshot `name` of `folder`: only a name the list gives, so no name reaches another file."""
    found = next((f for f in list_snapshots(Path(folder)) if f.name == name), None)
    if found is None:
        raise KnowledgeBaseError(say("kb.arch.snap_none", name=name))
    if found.holds != HOLDS_ARCHIVE:
        raise KnowledgeBaseError(say("kb.arch.snap_other", name=name))
    return found


def read(path: Path) -> Tuple[Dict[str, Any], Points]:
    """The header and every point (id, fields) of a snapshot file, its vectors left out; KnowledgeBaseError for a file
    that cannot be read whole."""
    from orchestrator.rag.store import SNAPSHOT_FORMAT, SNAPSHOT_VERSIONS   # loads numpy: only when one is read
    points: Points = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            header = json.loads(f.readline() or "{}")
            if not isinstance(header, dict) or header.get("format") != SNAPSHOT_FORMAT:
                raise KnowledgeBaseError(say("kb.snap.foreign", name=path.name))
            if header.get("version", 1) not in SNAPSHOT_VERSIONS:
                raise KnowledgeBaseError(say("kb.snap.newer", name=path.name, format=header.get("version")))
            for line in f:
                item = json.loads(line)
                if not isinstance(item, dict) or not isinstance(item.get("payload"), dict) or not item.get("id"):
                    raise KnowledgeBaseError(say("kb.snap.point", name=path.name))
                points.append((str(item["id"]), dict(item["payload"])))
    except (OSError, EOFError, ValueError):   # a file cut off, changed or no longer there
        raise KnowledgeBaseError(say("kb.snap.point", name=path.name)) from None
    return header, points


def embeds_again(header: Dict[str, Any], store: Any) -> bool:
    """Whether the snapshot's texts must be embedded for `store`: it searches by vectors, and the snapshot holds none or
    those of another embedding model."""
    if not store.dim:
        return False
    return header.get("store") == "vault" or (header.get("embedding_model"), header.get("dim")) != (store.model_id,
                                                                                                  store.dim)


def embedded(rag: Any, store: Any, points: Points, passage: Callable[[str, str], str]) -> List[Any]:
    """`points` ready to be stored, each embedded with the model in use as `passage` (key, sentence) words it."""
    from orchestrator.rag.embeddings import check_vectors
    embedder, sparse = rag.models()
    ready: List[Any] = []
    for start in range(0, len(points), EMBED_BATCH):
        batch = points[start:start + EMBED_BATCH]
        texts = [passage(str(payload.get("key") or ""), str(payload.get("content") or "")) for _, payload in batch]
        dense = check_vectors(embedder.embed_passages(texts), len(texts), embedder.dim, embedder.model_id)
        keyword = list(sparse.embed_passages(texts))
        ready += [store.point(point_id, dense[i], keyword[i], {**payload, "embedding_model": embedder.model_id})
                  for i, (point_id, payload) in enumerate(batch)]
    return ready


def refill(rag: Any, store: Any, points: Points, passage: Callable[[str, str], str]) -> None:
    """Replaces what `store` holds with `points`; every one is embedded before anything is removed."""
    ready = embedded(rag, store, points, passage)
    store.recreate()
    store.upsert(ready)
    store.optimize()


__all__ = ["ArchiveRestored", "BEFORE_IMPORT", "BEFORE_REMOVAL", "BEFORE_RESTORE", "MADE", "Points", "SnapshotLook",
           "embedded", "embeds_again", "find", "new_name", "of_archive", "read", "refill"]
