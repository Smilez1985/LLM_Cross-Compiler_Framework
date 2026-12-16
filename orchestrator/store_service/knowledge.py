#!/usr/bin/env python3
"""
The knowledge base inside the store service `llmcf-store`, step 2a of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts, step (2); decision round 149): reading.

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
- `knowledge.snapshots`: the names of the snapshots.
- `knowledge.count`: how many excerpts the knowledge base holds.
- `knowledge.models` {download}: without download, {needed, gb} of the models the next use loads first; with it, the
  models are downloaded (unless offline) and loaded, with progress frames, {ready}.

A failure of the knowledge base answers the error `knowledge` (or `model_missing` when a model is not on this
computer yet) with RAGManager's own message, which names no other person's data.
"""

import json
import logging
import math
import os
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, Optional, Tuple

from orchestrator.store_service import protocol
from orchestrator.store_service.channel import Caller, Progress

logger = logging.getLogger("llmcf-store")

MODELS_FOLDER = ".models"
E_KNOWLEDGE = "knowledge"
E_MODEL_MISSING = "model_missing"
OPS = ("knowledge.status", "knowledge.search", "knowledge.sources", "knowledge.read_source", "knowledge.snapshots",
       "knowledge.count", "knowledge.models")
# The settings of the knowledge base a request may carry, and the type each must have.
SETTINGS: Dict[str, Tuple[type, ...]] = {
    "knowledge_store": (str,), "rag_embedding_model": (str,), "rag_reranker": (str,), "rag_rerank_default": (bool,),
    "rag_rerank_min_score": (float, int), "rag_model_idle_minutes": (int,), "offline_mode": (bool,),
}
STORES = ("qdrant-edge", "vault")
MAX_TEXT = 4000
MAX_LIMIT = 50


class BadRequest(ValueError):
    """A request's field is not what the service takes."""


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
    of a setting, as ConfigManager does, so RAGManager notices a change of the reranker."""

    def __init__(self, folder: Path, models_dir: Path):
        super().__init__(models_dir=str(models_dir))
        self.user_state_dir = Path(folder)
        self._revisions: Dict[str, int] = {}

    def take(self, settings: Dict[str, Any]) -> None:
        for key in SETTINGS:
            value = settings.get(key)
            if self.get(key) != value:
                self._revisions[key] = self._revisions.get(key, 0) + 1
                if value is None:
                    self.pop(key, None)
                else:
                    self[key] = value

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


class KnowledgeHost:
    """One RAGManager for each person, made at that person's first request; the knowledge requests (module text)."""

    def __init__(self, data_root: Path, *, factory: Optional[Factory] = None, installation: Optional[Path] = None):
        self.data_root = Path(data_root)
        self.models_dir = self.data_root / MODELS_FOLDER
        self.installation = Path(installation) if installation is not None else installation_folder()
        self._factory = factory or _default_factory
        self._managers: Dict[str, Tuple[PersonConfig, Any]] = {}
        self._lock = threading.Lock()

    def manager(self, caller: Caller, folder: Path, settings: Dict[str, Any]) -> Any:
        """The caller's RAGManager, with the settings of this request."""
        with self._lock:
            known = self._managers.get(caller.id)
            if known is None or Path(known[0].user_state_dir) != Path(folder):
                config = PersonConfig(folder, self.models_dir)
                known = (config, self._factory(_ServiceFramework(config, self.installation)))
                self._managers[caller.id] = known
            known[0].take(settings)
            return known[1]

    def close(self) -> None:
        with self._lock:
            managers, self._managers = list(self._managers.values()), {}
        for _config, manager in managers:
            close = getattr(manager, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:  # noqa: BLE001 - stopping the service never fails over one person's storage
                    pass

    def handle(self, caller: Caller, folder: Path, request: Dict[str, Any], progress: Progress) -> Dict[str, Any]:
        from orchestrator.rag.errors import EmbeddingModelNotCached, KnowledgeBaseError
        from orchestrator.utils.helpers import redact_secrets
        op = str(request.get("op"))
        try:
            settings = check_settings(request.get("settings"))
            manager = self.manager(caller, folder, settings)
            return protocol.answer(**self._serve(op, manager, request, progress))
        except BadRequest as e:
            return protocol.failure(protocol.E_PROTOCOL, str(e))
        except EmbeddingModelNotCached as e:
            return protocol.failure(E_MODEL_MISSING, redact_secrets(str(e)))
        except KnowledgeBaseError as e:
            return protocol.failure(E_KNOWLEDGE, redact_secrets(str(e)))

    @staticmethod
    def _serve(op: str, manager: Any, request: Dict[str, Any], progress: Progress) -> Dict[str, Any]:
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
            return {"sources": plain(manager.list_sources())}
        if op == "knowledge.read_source":
            chunks, total = manager.read_source(_text(request, "source", limit=2048),
                                                start=_number(request, "start", 0, 0, 10_000_000),
                                                count=_number(request, "count", 5, 1, 200))
            return {"chunks": plain(chunks), "total": int(total)}
        if op == "knowledge.snapshots":
            return {"snapshots": [str(name) for name in manager.list_snapshots()]}
        if op == "knowledge.count":
            return {"count": int(manager.chunk_count())}
        if op == "knowledge.models":
            if not _flag(request, "download"):
                needed, gb = manager.embedding_download()
                return {"needed": needed, "gb": float(gb)}
            progress(phase="models")
            return {"ready": bool(manager.prepare_models())}
        raise BadRequest(f"{protocol.SERVICE_NAME} knows no request {op[:40]!r}")


__all__ = ["BadRequest", "E_KNOWLEDGE", "E_MODEL_MISSING", "KnowledgeHost", "MODELS_FOLDER", "OPS", "PersonConfig",
           "SETTINGS", "STORES", "check_settings", "installation_folder", "plain", "prepare_models_folder"]
