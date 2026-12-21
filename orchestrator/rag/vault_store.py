#!/usr/bin/env python3
"""
The knowledge base and Ditto's archive in a Markdown vault (DESIGN, The knowledge base's storage: the store, the
person's choice; decisions of rounds 146 and 147).

Qdrant Edge stays the standard. A person who wants neither Qdrant nor the embedding models keeps both in this vault,
which Obsidian or any editor opens. It is a third backend of the store layer (rag/store.py) beside Qdrant Edge and
the Qdrant server, with the same methods, so RAGManager and Ditto's archive keep their rules and their one path.

The folder (`<state>/vault`, setting knowledge_store: vault):

    vault.json                                   what the folder is (format and version)
    knowledge/<topic or target>/<site>/<page>.md one file per page of the knowledge base, with its excerpts
    knowledge/private/<topic>/<site>/<page>.md   the pages that are private (rag/private.py)
    archive/<kind>/<subject>.md                  one file per topic of Ditto's archive, one section per entry
    .obsidian/                                   Obsidian's own settings: never read by llmcf (in llmcf-store's
                                                 data the service makes it for the person to write)

A file holds, in order, one section per stored point: a heading, a fenced block ``llmcf-point`` with the point's id
and fields as JSON, and a fenced block ``text`` with its text. A text is written as plain text in its fence (the fence
is longer than any backtick run inside), so a page cannot add links, embeds or tags in Obsidian; the excerpts are
kept as they are (they overlap, so a page is not glued back together) and their ids stay those of Qdrant Edge.

The search is by words only (rag/words.py): BM25 over each point's text, with the identifier expansion of the keyword
vector; no vector and no model. Each process reads the vault once and keeps it in memory; a file whose size or time
changed since is read again. A file that cannot be read is named (`problems`) and left out, and nothing is written
into its place: its contents are unknown, so a write to that page or topic is refused until it is repaired or moved.

Only one process at a time opens the vault (the same lock as the local storage: <state>/vault.lock).
"""

import json
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

from orchestrator.rag.embeddings import SparseVec
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.rag.store import DENSE, SPARSE, KnowledgeStore, ScoredHit, StoredRecord
from orchestrator.rag.words import DENSE_MODEL, Bm25Index, term_counts

FORMAT_VAULT = "vault"
VAULT_FORMAT = "llmcf-vault"
VAULT_VERSION = 1
MANIFEST = "vault.json"
OWN_SETTINGS = ".obsidian"
KNOWLEDGE_DIR = "knowledge"
ARCHIVE_DIR = "archive"
PRIVATE_DIR = "private"
POINT_INFO = "llmcf-point"
TEXT_INFO = "text"
# The collections the vault holds and their folders (rag_manager.COLLECTION_NAME, schemas/archive.ARCHIVE_ALIAS).
FOLDERS = {"framework_knowledge": KNOWLEDGE_DIR, "ditto_archive": ARCHIVE_DIR}
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_INLINE = re.compile(r"([\\<>\[\]|*_`#])")
_FENCE = re.compile(r"^(`{3,})(.*)$")
_TICKS = re.compile(r"`+")
NAME_MAX = 80


def _part(text: str, fallback: str) -> str:
    """One safe folder or file name part: letters, digits, dot, dash and underscore; never a name Windows reserves."""
    name = _UNSAFE.sub("-", str(text or "")).strip(".-_")[:NAME_MAX] or fallback
    return f"{name}_" if name.split(".", 1)[0].lower() in _RESERVED else name


def _short(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def page_path(payload: Dict[str, Any]) -> str:
    """The file of a knowledge base excerpt's page, relative: ``<topic or target>/<site>/<page>-<hash>.md`` (under
    ``private/`` for a private page). The hash of the source keeps two pages with the same name apart."""
    from orchestrator.rag.private import is_private
    source = str(payload.get("source") or "unknown")
    group = _part(str(payload.get("topic") or payload.get("target") or ""), "unsorted")
    parts = urlsplit(source) if "://" in source else None
    if parts and parts.hostname:
        site = _part(parts.hostname, "site")
        page = _part(parts.path.strip("/").replace("/", "_") + (f"_{parts.query}" if parts.query else ""), "index")
    else:
        site = "files"
        page = _part(Path(source.replace("\\", "/")).name, "file")
    path = f"{group}/{site}/{page[:NAME_MAX - 12]}-{_short(source)}.md"
    return f"{PRIVATE_DIR}/{path}" if is_private(payload) else path


def topic_file(payload: Dict[str, Any]) -> str:
    """The file of an archive entry, relative: ``<kind>/<subject>.md`` (the topic of its key)."""
    key = str(payload.get("key") or "")
    kind, _, rest = key.partition(":")
    return f"{_part(kind, 'other')}/{_part(rest.split('/', 1)[0], 'other')}.md"


def _title(payload: Dict[str, Any]) -> str:
    if payload.get("key"):
        return str(payload["key"]) + (" (copy)" if payload.get("kind") == "copy" else "")
    section = str(payload.get("section") or "").strip()
    return f"{payload.get('chunk_index', 0)}" + (f" {section}" if section else "")


def _plain(text: str) -> str:
    """A heading's text that shows exactly that text: no link, tag, emphasis or table of its own."""
    return _INLINE.sub(r"\\\1", " ".join(str(text or "").split()))[:200]


def _fence(text: str) -> str:
    longest = max((len(m.group()) for m in _TICKS.finditer(text)), default=0)
    return "`" * max(3, longest + 1)


def _order(payload: Dict[str, Any]) -> Tuple:
    try:
        chunk = int(payload.get("chunk_index") or 0)
    except (TypeError, ValueError):
        chunk = 0
    return (str(payload.get("key") or ""), payload.get("kind") == "copy", str(payload.get("copied_at") or ""), chunk)


def render_file(collection: str, title: str, points: List[Tuple[str, Dict[str, Any]]]) -> str:
    """The text of one vault file: front matter, a title, then one section per point (its fields and its text)."""
    lines = ["---", f"llmcf-vault: {VAULT_VERSION}", f"collection: {json.dumps(collection)}",
             f"title: {json.dumps(title)}", f"points: {len(points)}", "---", "", f"# {_plain(title)}", ""]
    for point_id, payload in points:
        fields = {k: v for k, v in payload.items() if k != "content"}
        fields["id"] = point_id
        meta = json.dumps(fields, ensure_ascii=False, sort_keys=True)
        text = str(payload.get("content") or "")
        meta_fence, text_fence = _fence(meta), _fence(text)
        lines += [f"## {_plain(_title(payload))}", "", f"{meta_fence}{POINT_INFO}", meta, meta_fence, "",
                  f"{text_fence}{TEXT_INFO}", text, text_fence, ""]
    return "\n".join(lines)


def parse_file(text: str) -> List[Tuple[str, Dict[str, Any]]]:
    """The points of one vault file: [(id, payload)]. ValueError when the file is not one llmcf wrote."""
    lines = text.split("\n")
    if not lines or lines[0] != "---" or f"llmcf-vault: {VAULT_VERSION}" not in lines[:4]:
        raise ValueError("it is not a file of the framework's vault (its first lines)")
    points: List[Tuple[str, Dict[str, Any]]] = []
    pending: Optional[Dict[str, Any]] = None
    i = 0
    while i < len(lines):
        match = _FENCE.match(lines[i])
        if not match:
            i += 1
            continue
        fence, info = match.group(1), match.group(2).strip()
        end = next((j for j in range(i + 1, len(lines)) if lines[j] == fence), None)
        if end is None:
            raise ValueError(f"a block opened in line {i + 1} is not closed")
        body = "\n".join(lines[i + 1:end])
        if info == POINT_INFO:
            if pending is not None:
                raise ValueError(f"the fields in line {i + 1} follow fields without their text")
            fields = json.loads(body)
            if not isinstance(fields, dict) or not isinstance(fields.get("id"), str) or not fields["id"]:
                raise ValueError(f"the fields in line {i + 1} have no id")
            pending = fields
        elif info == TEXT_INFO:
            if pending is None:
                raise ValueError(f"the text in line {i + 1} has no fields before it")
            point_id = pending.pop("id")
            pending["content"] = body
            points.append((point_id, pending))
            pending = None
        i = end + 1
    if pending is not None:
        raise ValueError("the last fields have no text")
    return points


@dataclass
class _Folder:
    """What the vault holds of one collection, in memory: its points, which file holds each, and the search index."""
    points: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    file_of: Dict[str, str] = field(default_factory=dict)
    files: Dict[str, List[str]] = field(default_factory=dict)
    seen: Dict[str, Tuple[int, int]] = field(default_factory=dict)   # file: (size, mtime_ns) when it was read
    problems: Dict[str, str] = field(default_factory=dict)          # file: why it cannot be read
    index: Bm25Index = field(default_factory=Bm25Index)


_CACHE: Dict[Tuple[str, str], _Folder] = {}
_CACHE_LOCK = threading.Lock()


def _passage(payload: Dict[str, Any]) -> str:
    """The text a point is found by, the one Qdrant Edge embeds too: an archive entry by its key's words and its
    sentence, an excerpt by its preamble (source, title, section) and its text (rag/chunking.passage_text)."""
    from orchestrator.rag.chunking import passage_text
    key = str(payload.get("key") or "")
    text = str(payload.get("content") or "")
    if key:
        return f"{key.replace(':', ' ').replace('/', ' ')} {text}"
    return passage_text(str(payload.get("source") or "unknown"), str(payload.get("title") or ""),
                        str(payload.get("section") or ""), text)


def _remember(data: _Folder, rel: str, point_id: str, payload: Dict[str, Any]) -> None:
    data.points[point_id] = payload
    data.file_of[point_id] = rel
    ids = data.files.setdefault(rel, [])
    if point_id not in ids:
        ids.append(point_id)
    data.index.put(point_id, term_counts(_passage(payload)))


def _forget(data: _Folder, rel: str) -> None:
    for point_id in data.files.pop(rel, []):
        data.points.pop(point_id, None)
        data.file_of.pop(point_id, None)
        data.index.remove(point_id)
    data.seen.pop(rel, None)
    data.problems.pop(rel, None)


def _refresh(folder: Path, data: _Folder) -> None:
    """Brings `data` up to date with the files of one collection's folder: a file whose size or time changed is read
    again, a file that went is forgotten, and a file that cannot be read is named in data.problems and left out."""
    found: Dict[str, Tuple[int, int]] = {}
    if folder.is_dir():
        for path in sorted(folder.rglob("*.md")):
            rel = path.relative_to(folder).as_posix()
            if rel.split("/", 1)[0] == OWN_SETTINGS or not path.is_file() or path.is_symlink():
                continue
            stat = path.stat()
            found[rel] = (stat.st_size, stat.st_mtime_ns)
    for rel in [r for r in data.seen if r not in found]:
        _forget(data, rel)
    for rel, mark in found.items():
        if data.seen.get(rel) == mark:
            continue
        _forget(data, rel)
        data.seen[rel] = mark
        try:
            points = parse_file((folder / rel).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as e:
            data.problems[rel] = str(e)
            continue
        for point_id, payload in points:
            if point_id in data.points:   # the same id in two files: the first one read stays
                data.problems[rel] = f"it holds the point {point_id}, which another file holds too"
                continue
            _remember(data, rel, point_id, payload)


class VaultStorage:
    """The vault folder: its manifest and one folder per collection. The caller holds the storage lock while it is
    open."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def manifest_problem(self) -> str:
        """Why the vault's manifest refuses the folder ("" when it is the framework's vault of a version this one
        reads, or when there is none yet); reads only, writes nothing."""
        manifest = self.root / MANIFEST
        if not manifest.is_file():
            return ""
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return f"The vault's {MANIFEST} cannot be read ({e})."
        if not isinstance(data, dict) or data.get("format") != VAULT_FORMAT:
            return f"{self.root} is not a vault of the framework ({MANIFEST})."
        try:
            version = int(data.get("version") or 0)
        except (TypeError, ValueError):
            return f"The vault's {MANIFEST} names no version this framework reads."
        if version > VAULT_VERSION:
            return (f"The vault {self.root} was written by a newer framework version (vault format {version}); "
                    "update the framework to open it.")
        return ""

    def ensure(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        manifest = self.root / MANIFEST
        if manifest.is_file():
            problem = self.manifest_problem()
            if problem:
                raise KnowledgeBaseError(problem)
            return
        from orchestrator.utils.atomic import write_file
        write_file(manifest, json.dumps({"format": VAULT_FORMAT, "version": VAULT_VERSION}, indent=1) + "\n")

    def folder(self, alias: str) -> Path:
        name = FOLDERS.get(alias)
        if name is None:
            raise KnowledgeBaseError(f"The vault holds no collection {alias}.")
        return self.root / name

    @staticmethod
    def model_of(collection: Optional[str]) -> Optional[str]:
        return DENSE_MODEL if collection else None

    def alias_target(self, alias: str) -> Optional[str]:
        return KnowledgeStore.collection_name(alias, DENSE_MODEL) if alias in FOLDERS else None

    def close(self) -> None:
        """Nothing stays open: every write is finished when it returns."""


class VaultKnowledgeStore(KnowledgeStore):
    """One collection (the knowledge base or Ditto's archive) in the vault (`client` is a VaultStorage)."""

    store_format = FORMAT_VAULT

    def __init__(self, client: VaultStorage, alias: str, model_id: str = DENSE_MODEL, dim: int = 0,
                 server_mode: bool = False):
        if model_id != DENSE_MODEL or dim:
            raise KnowledgeBaseError("The vault searches by words: it holds no vectors of an embedding model.")
        super().__init__(client, alias, DENSE_MODEL, 0, server_mode=False)
        self.folder = client.folder(alias)
        self._group: Callable[[Dict[str, Any]], str] = topic_file if FOLDERS[alias] == ARCHIVE_DIR else page_path
        self._data: _Folder = _Folder()

    # --- reading the folder ---

    def _read(self) -> _Folder:
        """The collection in memory, brought up to date with the files (a changed file is read again)."""
        key = (str(self.client.root.resolve()), self.alias)
        with _CACHE_LOCK:
            data = _CACHE.setdefault(key, _Folder())
        _refresh(self.folder, data)
        self._data = data
        return data

    @property
    def problems(self) -> Dict[str, str]:
        """{file: why it cannot be read} of this collection."""
        return dict(self._read().problems)

    # --- writing files ---

    def _write(self, data: _Folder, rel: str) -> None:
        """Writes one file from memory (or removes it when it holds nothing any more)."""
        from orchestrator.utils.atomic import write_file
        path = self.folder / rel
        ids = sorted(data.files.get(rel, []), key=lambda i: _order(data.points[i]))
        if not ids:
            data.files.pop(rel, None)
            data.seen.pop(rel, None)
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            self._prune(path.parent)
            return
        data.files[rel] = ids
        points = [(i, data.points[i]) for i in ids]
        first = points[0][1]
        title = str(first.get("source") or "") if self._group is page_path else rel[:-3]
        path.parent.mkdir(parents=True, exist_ok=True)
        write_file(path, render_file(self.collection, title, points))
        stat = path.stat()
        data.seen[rel] = (stat.st_size, stat.st_mtime_ns)

    def _prune(self, folder: Path) -> None:
        """Removes the folders a removed file left empty, up to the collection's own folder."""
        while folder != self.folder and self.folder in folder.parents:
            try:
                folder.rmdir()
            except OSError:
                return
            folder = folder.parent

    def _refuse_broken(self, data: _Folder, files: Sequence[str]) -> None:
        broken = [f for f in files if f in data.problems]
        if broken:
            raise KnowledgeBaseError(f"The vault file {self.folder / broken[0]} cannot be read "
                                     f"({data.problems[broken[0]]}), so nothing is written into it. Repair or move "
                                     "it, then try again.")

    # --- the store layer's methods ---

    def knowledge_collections(self) -> List[str]:
        return [self.collection] if self.folder.is_dir() else []

    def ensure(self) -> None:
        self.client.ensure()
        self.folder.mkdir(parents=True, exist_ok=True)
        self._read()

    def recreate(self) -> None:
        self.drop_all()
        self.ensure()

    def drop_all(self) -> None:
        """Removes every file of this collection (Obsidian's settings, outside it, stay)."""
        from orchestrator.utils.atomic import remove_tree
        data = self._read()
        left = remove_tree(self.folder, label=f"the vault's {FOLDERS[self.alias]} folder") if self.folder.exists() \
            else []
        for rel in list(data.seen):
            _forget(data, rel)
        if left:
            raise KnowledgeBaseError(f"The vault's folder {self.folder} could not be removed completely "
                                     f"({len(left)} file(s) left); close the program that holds them and try again.")

    @staticmethod
    def point(point_id: str, dense: List[float], sparse: Optional[SparseVec], payload: dict) -> StoredRecord:
        return StoredRecord(id=str(point_id), payload=dict(payload or {}), vector=None)

    def upsert(self, points: Sequence[Any]) -> None:
        data = self._read()
        moves: Dict[str, Tuple[Optional[str], str]] = {}
        for point in points:
            payload = dict(getattr(point, "payload", None) or {})
            moves[str(point.id)] = (data.file_of.get(str(point.id)), self._group(payload))
        self._refuse_broken(data, [f for old, new in moves.values() for f in (old, new) if f])
        touched = set()
        for point in points:
            point_id = str(point.id)
            old, new = moves[point_id]
            if old and old != new and point_id in data.files.get(old, []):
                data.files[old].remove(point_id)
                touched.add(old)
            _remember(data, new, point_id, dict(point.payload or {}))
            touched.add(new)
        for rel in sorted(touched):
            self._write(data, rel)

    def delete_ids(self, point_ids: Sequence[str]) -> None:
        data = self._read()
        files = sorted({data.file_of[str(i)] for i in point_ids if str(i) in data.file_of})
        self._refuse_broken(data, files)
        for point_id in (str(i) for i in point_ids):
            rel = data.file_of.pop(point_id, None)
            if rel is None:
                continue
            data.points.pop(point_id, None)
            data.index.remove(point_id)
            if point_id in data.files.get(rel, []):
                data.files[rel].remove(point_id)
        for rel in files:
            self._write(data, rel)

    def _record(self, point_id: str, payload: Dict[str, Any], with_vectors: bool) -> StoredRecord:
        vector = None
        if with_vectors:
            counts = term_counts(_passage(payload))
            ids = sorted(counts)
            vector = {DENSE: [], SPARSE: SparseVec(indices=ids, values=[float(counts[i]) for i in ids])}
        return StoredRecord(id=point_id, payload=dict(payload), vector=vector)

    def records(self, with_vectors: bool = False) -> Iterator[StoredRecord]:
        data = self._read()
        for point_id, payload in list(data.points.items()):
            yield self._record(point_id, payload, with_vectors)

    def records_where(self, key: str, value: str, with_vectors: bool = False) -> Iterator[StoredRecord]:
        """The points whose field `key` is `value`, or holds it (a list field such as the holders)."""
        for record in self.records(False):
            found = record.payload.get(key)
            if found == value or (isinstance(found, list) and value in found):
                yield self._record(record.id, record.payload, with_vectors) if with_vectors else record

    def source_records(self, source: str, with_vectors: bool = False) -> Iterator[StoredRecord]:
        return self.records_where("source", source, with_vectors)

    def retrieve(self, point_ids: Sequence[str], with_vectors: bool = True) -> List[StoredRecord]:
        data = self._read()
        return [self._record(str(i), data.points[str(i)], with_vectors) for i in point_ids if str(i) in data.points]

    def payloads(self, fields: Sequence[str]) -> Iterator[dict]:
        for payload in list(self._read().points.values()):
            yield {k: payload[k] for k in fields if k in payload}

    def count(self) -> int:
        return len(self._read().points)

    def query(self, dense: List[float], sparse: Optional[SparseVec], limit: int,
              dense_floor: Optional[float] = None) -> List[ScoredHit]:
        """The points that hold words of the query, best first by BM25 (`dense` and `dense_floor` play no part: the
        vault has no vectors)."""
        if sparse is None or not sparse.indices:
            return []
        data = self._read()
        ranked = data.index.score([int(i) for i in sparse.indices])[:max(int(limit), 0)]
        return [ScoredHit(id=point_id, score=float(score), payload=dict(data.points[point_id]))
                for point_id, score in ranked]

    def status(self) -> str:
        return "YELLOW" if self._read().problems else "GREEN"


def vault_dir(state_dir: Path) -> Path:
    """The vault of this person's framework state."""
    return Path(state_dir) / "vault"


def unreadable_files(root: Path) -> Dict[str, str]:
    """{file in the vault (knowledge/... or archive/...): why it cannot be read} of both collections, read afresh from
    the files: nothing is cached, locked or written, so a reader beside the process that has the vault open (Mojo
    Oracle) never touches that process's memory of it."""
    found: Dict[str, str] = {}
    for name in FOLDERS.values():
        data = _Folder()
        _refresh(Path(root) / name, data)
        found.update({f"{name}/{rel}": why for rel, why in data.problems.items()})
    return found


def forget_cached(root: Path) -> None:
    """Drops what this process keeps in memory of the vault at `root` (after a restore or a test)."""
    prefix = str(Path(root).resolve())
    with _CACHE_LOCK:
        for key in [k for k in _CACHE if k[0] == prefix]:
            _CACHE.pop(key, None)


__all__ = ["ARCHIVE_DIR", "FORMAT_VAULT", "KNOWLEDGE_DIR", "MANIFEST", "OWN_SETTINGS", "PRIVATE_DIR",
           "VaultKnowledgeStore", "VaultStorage", "forget_cached", "page_path", "parse_file", "render_file",
           "topic_file", "unreadable_files", "vault_dir"]
