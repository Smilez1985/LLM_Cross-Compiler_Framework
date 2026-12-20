#!/usr/bin/env python3
"""
The person's side of the knowledge base inside the store service (step 2a of the account llmcf; DESIGN, Secrets,
sign-in and accounts, step (2); the service's side is knowledge.py): reading, with the methods RAGManager offers the
framework's parts and the same results, so a caller does not tell the two apart.

Every request carries the knowledge base's settings the person chose (knowledge.SETTINGS, read from the framework's
settings), which the service checks. The service's answer "knowledge" is a KnowledgeBaseError with the service's text,
"model_missing" an EmbeddingModelNotCached; a service that does not answer is the channel's StoreUnavailable or
ChannelError; while the service does not run, a request is tried again for RESTART_WAIT_SECONDS (the system restarts it)
and then says that it did not run (StoreNotAnswering, a KnowledgeBaseError). Once the person's data moved into the
service, this is the framework's knowledge base (store_service/switch_over.py, Framework.ensure_rag_manager); before,
the knowledge base stays in the person's own account.

Deep Ingest (ingest_url) runs its crawler in a child process of the person's GUI or CLI (crawl_child.py), under the
person's account and with the network, which hands each page to the service itself; a crash of the crawler stops
neither the caller nor the service, and what was stored stays.

ServiceCorrections is the person's corrections in the service, with the methods of Core/knowledge_corrections.
KnowledgeCorrections: the service checks every proposal again, carries it out only on the text the person was shown,
keeps the record of corrections and records the undo before anything changes. The answers "correction", "not_person"
and "no_audit" are CorrectionError, PermissionError and RuntimeError, as KnowledgeCorrections raises them.

The snapshots are the service's too: listing them (snapshot_files), the room for the next one (snapshot_room),
restoring one (restore_snapshot) and deleting exactly those of the plan the person accepted (snapshot_plan,
delete_snapshots), into the service's own trash of the person, which ServiceTrash lists, restores from and empties.
The answers "plan_changed", "not_found" and "trash" are PlanChanged, ValueError and TrashError, as the framework's
own stores raise them. Exporting snapshots (export_snapshots) is the framework's one export
(Core/knowledge_snapshots.export_snapshots) with ServiceSnapshotSource: the service hands each snapshot over in parts,
the person's process writes the copy and checks it by sha256 against what the service computed.

Emptying the knowledge base (clear_plan, clear_knowledge_base) is the service's too, with RAGManager's rules: exactly
the collections of the plan the person accepted, only the person, the snapshot of the active collection first, and the
emptying recorded before anything goes.

The change of store (store_plan, store_switch) takes everything over in the service and checks it there
(Core/store_switch, the answer "switch_failed" is SwitchFailed); the setting knowledge_store stays the person's, so
this process changes and saves it afterwards, and the service records the change once a request carries the new store.

Ditto's archive in the service is archive_client.ServiceArchive over this client; its answer "archive" is the
archive's ArchiveError.

The move of the person's data into the service is move_client.ServiceMove over this client; its answers
"move_failed" and "already_moved" are move.MoveFailed with that code.
"""

import base64
import binascii
import errno
import json
import os
import subprocess
import sys
import threading
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Generator, Iterator, List, Optional, Tuple

from orchestrator.Core.deletion import PlanChanged
from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.store_service import client
from orchestrator.store_service.knowledge import (E_ARCHIVE, E_CORRECTION, E_KNOWLEDGE, E_MODEL_MISSING, E_NO_AUDIT,
                                                  E_NOT_FOUND, E_NOT_PERSON, E_PLAN_CHANGED, E_SNAPSHOT_NO_ROOM,
                                                  E_SWITCH, E_TRASH, PLAN_FIELDS, SETTINGS, SNAPSHOT_PART)

# A download of the models can take minutes; the service's progress frames keep the call alive (protocol.py).
MODELS_SECONDS = 60.0
# A long change (the framework's own documents, a page with many excerpts): the limit counts from the last frame.
WRITE_SECONDS = 120.0
# How long a request waits for a service that does not run (the system restarts it after 3 seconds: systemd
# Restart=on-failure, NSSM AppExit Restart) before it says that it did not run (DESIGN round 153).
RESTART_WAIT_SECONDS = 30.0
RETRY_STEPS = (0.5, 1.0, 2.0, 3.0)   # the pauses between the tries, the last one repeated


class StoreNotAnswering(KnowledgeBaseError):
    """The store service did not run for RESTART_WAIT_SECONDS: the request was never sent, so nothing ran; every
    caller that handles the knowledge base's own errors shows it as one (the person's action or search did not run)."""


class ServiceSnapshotNoRoom(SnapshotNoRoom):
    """The service's answer `snapshot_no_room`: SnapshotNoRoom with the service's text (the room's numbers stay in the
    service)."""

    def __init__(self, message: str):
        from orchestrator.Core.knowledge_snapshots import FREE_SPACE_STEP
        Exception.__init__(self, message)
        self.room = None
        self.next = FREE_SPACE_STEP


class ServicePlanChanged(PlanChanged):
    """The service's answer `plan_changed`: PlanChanged with the service's text."""

    def __init__(self, message: str):
        RuntimeError.__init__(self, message)


@dataclass(frozen=True)
class ServiceSnapshotRoom:
    """The room for the next snapshot as the service tells it, with what knowledge_snapshots.SnapshotRoom offers its
    callers (estimate, folder_bytes, verdict, fits, free, sentence()) and the listings' disk line and warning
    (SnapshotDisk.line and warning)."""
    estimate: int
    folder_bytes: int
    verdict: str
    free: int
    text: str
    line: str = ""
    warning: str = ""
    after: int = 0      # the free space after the snapshot, as the service's disk check counts it
    reserve: int = 0    # what always stays free on that disk

    @property
    def fits(self) -> bool:
        return self.verdict != "does_not_fit"

    def sentence(self) -> str:
        return self.text


def settings_of(config: Any) -> Dict[str, Any]:
    """The knowledge base's settings in `config` (a ConfigManager, a dict or a stand-in with get()); a setting that is
    not set is left out, so the service uses its default."""
    get = getattr(config, "get", None)
    found: Dict[str, Any] = {}
    if not callable(get):
        return found
    for key in SETTINGS:
        try:
            value = get(key, None)
        except Exception:  # noqa: BLE001 - an unreadable setting is one not set
            value = None
        if value is not None:
            found[key] = value
    return found


class ServiceKnowledge:
    """The knowledge base in llmcf-store, for one framework (its settings travel with every request)."""

    def __init__(self, framework: Any = None, *, address: Optional[str] = None,
                 call: Optional[Callable[..., Dict[str, Any]]] = None,
                 sleep: Optional[Callable[[float], None]] = None, clock: Optional[Callable[[], float]] = None):
        import time
        self.framework = framework
        self.address = address
        self._call = call or client.call
        self._sleep = sleep or time.sleep
        self._clock = clock or time.monotonic
        # Made by the framework for the person once their data moved (switch_over.knowledge_base): Ditto's archive and
        # the corrections then follow the setting enable_rag_knowledge, as they do in the person's own account.
        self.follows_setting = False

    @property
    def app_root(self) -> Path:
        """RAGManager.app_root: the framework's installation, which the service indexes its own documents from (the
        same installation; the person's process only counts the files for the question)."""
        installation = getattr(getattr(self.framework, "info", None), "installation_path", None)
        return Path(installation) if installation else Path(".").resolve()

    def switched_off(self) -> bool:
        """Whether the person switched the knowledge base off (only for a client that follows the setting)."""
        if not self.follows_setting:
            return False
        getter = getattr(getattr(self.framework, "config", None), "get", None)
        return callable(getter) and not getter("enable_rag_knowledge", False)
        self.last_error = ""        # as RAGManager.last_error: why the last change was not made
        self.last_released: List[str] = []   # as RAGManager.last_released: the sources the last release removed
        # as RAGManager's: what the last restore did (restore_snapshot)
        self.last_backup: Optional[str] = None
        self.last_restored_chunks = 0
        self.last_restore_problem = ""
        self.last_restore_blocker = ""

    def _sent(self, op: str, settings: Dict[str, Any], extra: Dict[str, Any], fields: Dict[str, Any]) -> Dict[str, Any]:
        """The request, tried again while the service does not run (StoreUnavailable: nobody listened, so the request
        was never sent and trying again cannot run it twice) for up to RESTART_WAIT_SECONDS; then StoreNotAnswering.
        A call that broke off after it was sent (ChannelError) is never tried again: it may have run."""
        started = self._clock()
        tries = 0
        while True:
            try:
                return self._call(op, address=self.address, settings=settings, **extra, **fields)
            except client.StoreUnavailable as e:
                waited = self._clock() - started
                if waited >= RESTART_WAIT_SECONDS:
                    raise StoreNotAnswering(
                        f"The store service llmcf-store did not answer for {int(RESTART_WAIT_SECONDS)} seconds "
                        f"({e}); this did not run. The system starts the service again by itself; try once more "
                        "in a moment, and Mojo Oracle says what it finds.") from None
                pause = RETRY_STEPS[min(tries, len(RETRY_STEPS) - 1)]
                self._sleep(min(pause, max(0.0, RESTART_WAIT_SECONDS - waited)))
                tries += 1

    def _request(self, op: str, *, timeout: Optional[float] = None,
                 on_progress: Optional[Callable[[Dict[str, Any]], None]] = None, **fields: Any) -> Dict[str, Any]:
        from orchestrator.Core.knowledge_corrections import CorrectionError
        from orchestrator.Core.trash import TrashError
        from orchestrator.rag.errors import EmbeddingModelNotCached
        settings = settings_of(getattr(self.framework, "config", None))
        extra: Dict[str, Any] = {"on_progress": on_progress} if on_progress is not None else {}
        if timeout is not None:
            extra["timeout"] = timeout
        try:
            return self._sent(op, settings, extra, fields)
        except client.StoreRefused as e:
            if e.code == E_MODEL_MISSING:
                raise EmbeddingModelNotCached(str(e)) from None
            if e.code == E_SNAPSHOT_NO_ROOM:
                raise ServiceSnapshotNoRoom(str(e)) from None
            if e.code == E_KNOWLEDGE:
                raise KnowledgeBaseError(str(e)) from None
            if e.code == E_ARCHIVE:
                from orchestrator.Core.ditto_archive import ArchiveError
                raise ArchiveError(str(e)) from None
            if e.code == E_CORRECTION:
                raise CorrectionError(str(e)) from None
            if e.code == E_NOT_PERSON:
                raise PermissionError(str(e)) from None
            if e.code == E_NO_AUDIT:
                raise RuntimeError(str(e)) from None
            if e.code == E_PLAN_CHANGED:
                raise ServicePlanChanged(str(e)) from None
            if e.code == E_NOT_FOUND:
                raise ValueError(str(e)) from None
            if e.code == E_SWITCH:
                from orchestrator.Core.store_switch import SwitchFailed
                raise SwitchFailed(str(e)) from None
            if e.code == E_TRASH:
                code, _, text = str(e).partition(": ")
                raise TrashError(text or str(e), code=code if text else "failed") from None
            from orchestrator.store_service.move import E_MOVE, E_MOVED, MoveFailed
            if e.code in (E_MOVE, E_MOVED):
                raise MoveFailed(str(e), e.code) from None
            raise

    def get_status(self) -> Dict[str, Any]:
        return dict(self._request("knowledge.status").get("status") or {})

    def search(self, query: str, limit: int = 3, score_threshold: Optional[float] = None, strict: bool = False,
               rerank: Optional[bool] = None) -> List[Any]:
        from orchestrator.Core.rag_manager import SearchResult
        reply = self._request("knowledge.search", query=query, limit=limit, score_threshold=score_threshold,
                              strict=strict, rerank=rerank)
        return [SearchResult(score=float(hit.get("score") or 0.0), content=str(hit.get("content") or ""),
                             source=str(hit.get("source") or ""), metadata=dict(hit.get("metadata") or {}))
                for hit in reply.get("hits") or []]

    def list_sources(self) -> List[Dict[str, Any]]:
        return list(self._request("knowledge.sources").get("sources") or [])

    def find_source(self, sid: str) -> Optional[Dict[str, Any]]:
        """The source with this id (list_sources), or None: RAGManager.find_source."""
        return next((s for s in self.list_sources() if s.get("source_id") == sid), None)

    def export_records(self, source: Optional[str] = None) -> Iterator[Dict[str, Any]]:
        """RAGManager.export_records from the service, one source per request (so no answer grows with the whole
        knowledge base); with `source` only that one."""
        names = [source] if source is not None else [str(s.get("source") or "") for s in self.list_sources()]
        for name in names:
            for record in self._request("knowledge.export_source", source=name).get("records") or []:
                if isinstance(record, dict):
                    yield {"source": str(record.get("source") or ""), "content": str(record.get("content") or ""),
                           "metadata": dict(record.get("metadata") or {})}

    def close(self) -> None:
        """RAGManager.close: this process holds nothing of the knowledge base in the service (each request opens and
        ends its own connection), so there is nothing to release."""

    def read_source(self, source: str, start: int = 0, count: int = 5) -> Tuple[List[Dict[str, Any]], int]:
        reply = self._request("knowledge.read_source", source=source, start=start, count=count)
        return list(reply.get("chunks") or []), int(reply.get("total") or 0)

    def list_snapshots(self) -> List[str]:
        return [str(name) for name in self._request("knowledge.snapshots").get("snapshots") or []]

    def chunk_count(self) -> int:
        return int(self._request("knowledge.count").get("count") or 0)

    def embedding_download(self) -> Tuple[Optional[bool], float]:
        reply = self._request("knowledge.models", download=False)
        needed = reply.get("needed")
        return (needed if isinstance(needed, bool) else None), float(reply.get("gb") or 0.0)

    def holding(self, holder: str) -> Dict[str, int]:
        return dict(self._request("knowledge.holding", holder=holder).get("holding") or {})

    def untagged(self, holder: str) -> Dict[str, int]:
        return dict(self._request("knowledge.untagged", holder=holder).get("untagged") or {})

    # --- changes (2b): the service applies the knowledge base's rules and records each one ---

    def ingest_document(self, source_name: str, content: str, metadata: Optional[Dict[str, Any]] = None,
                        replace: bool = False, *, outside: bool = True, private: bool = False) -> bool:
        """As RAGManager.ingest_document; the service stores every text from here as outside text (cleaned), so
        `outside` changes nothing. False with last_error when it was not stored."""
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            reply = self._request("knowledge.ingest_document", timeout=WRITE_SECONDS, source=source_name,
                                  content=content, metadata=metadata or {}, replace=replace, private=private)
        except KnowledgeBaseError as e:
            self.last_error = str(e)
            return False
        self.last_error = str(reply.get("problem") or "")
        return bool(reply.get("stored"))

    def ingest_page(self, doc: Any, root_url: str = "", topic: str = "") -> int:
        """As RAGManager.ingest_page: one page the crawler read (page_content, metadata, hidden_removed); the number
        of excerpts stored. Raises KnowledgeBaseError."""
        page = {"content": str(getattr(doc, "page_content", "") or ""),
                "metadata": dict(getattr(doc, "metadata", None) or {}),
                "hidden_removed": getattr(doc, "hidden_removed", None)}
        reply = self._request("knowledge.ingest_page", timeout=WRITE_SECONDS, page=page, root_url=root_url,
                              topic=topic)
        return int(reply.get("count") or 0)

    def ingest_codebase(self, root_path: Any = None, include_code: bool = False,
                        stop: Optional[threading.Event] = None,
                        progress: Optional[Callable[[int, int, str], None]] = None) -> Dict[str, Any]:
        """As RAGManager.ingest_codebase, of the framework the service runs from (it reads its own installation; a
        `root_path` is refused). Setting `stop` ends it after the current file, through `knowledge.stop`."""
        if root_path is not None:
            raise ValueError("the service indexes the framework it runs from, never another folder")
        def on_progress(found: Dict[str, Any]) -> None:
            if progress is not None and found.get("phase") == "index":
                progress(int(found.get("file") or 0), int(found.get("files") or 0), str(found.get("name") or ""))
        with self._job(stop.is_set if stop is not None else None) as job:
            reply = self._request("knowledge.index_docs", timeout=WRITE_SECONDS, on_progress=on_progress,
                                  include_code=include_code, job=job)
        return dict(reply.get("result") or {})

    @contextmanager
    def _job(self, cancelled: Optional[Callable[[], bool]]) -> Generator[str, None, None]:
        """A job token for a long call; while it runs, a watcher asks `cancelled` every 0.2 seconds and, once it is
        true, ends the call through `knowledge.stop` (on a connection of its own) after its current step."""
        job = os.urandom(12).hex()
        done = threading.Event()
        watcher = None
        if cancelled is not None:
            def watch() -> None:
                while not done.wait(0.2):
                    if cancelled():
                        try:
                            self._request("knowledge.stop", job=job)
                        except Exception:  # noqa: BLE001 - the call then runs to its end, as without a stop
                            pass
                        return
            watcher = threading.Thread(target=watch, name="llmcf-store-stop", daemon=True)
            watcher.start()
        try:
            yield job
        finally:
            done.set()
            if watcher is not None:
                watcher.join(timeout=5)

    def release_holder(self, holder: str, sources: Optional[Callable[[str], bool]] = None) -> bool:
        """As RAGManager.release_holder with `sources` (the sources it lets go of: the ones of list_sources the
        callable accepts, named to the service). False with last_error when it could not."""
        names = None
        if sources is not None:
            names = sorted({str(s.get("source") or "") for s in self.list_sources()
                            if sources(str(s.get("source") or ""))})
        return self._release("knowledge.release", holder=holder, sources=names)

    def remove_pack_leftovers(self, origin_pack: str, keep_sha256: str) -> bool:
        if not origin_pack or not keep_sha256:
            return False
        return self._release("knowledge.pack_leftovers", holder=origin_pack, keep_sha256=keep_sha256)

    def _release(self, op: str, **fields: Any) -> bool:
        from orchestrator.rag.errors import KnowledgeBaseError
        self.last_released = []
        try:
            reply = self._request(op, timeout=WRITE_SECONDS, **fields)
        except KnowledgeBaseError as e:
            self.last_error = str(e)
            return False
        self.last_released = [str(s) for s in reply.get("removed") or []]
        self.last_error = str(reply.get("problem") or "")
        return bool(reply.get("released"))

    def ready(self) -> bool:
        """Whether the service opens the knowledge base now (last_error says why not), as RAGManager.ready."""
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            self._request("knowledge.count")
            return True
        except (KnowledgeBaseError, client.StoreRefused, client.StoreUnavailable, client.ChannelError) as e:
            self.last_error = str(e)
            return False

    def create_snapshot(self, name: Optional[str] = None, before: str = "the change") -> Optional[str]:
        """As RAGManager.create_snapshot: the snapshot's name, None while the knowledge base is empty or when it
        failed (last_error); SnapshotNoRoom when it does not fit on the disk."""
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            reply = self._request("knowledge.snapshot_create", timeout=WRITE_SECONDS, name=name or "snapshot",
                                  before=before)
        except SnapshotNoRoom:
            raise
        except KnowledgeBaseError as e:
            self.last_error = str(e)
            return None
        self.last_error = str(reply.get("problem") or "")
        made = reply.get("snapshot")
        return str(made) if made else None

    # --- Deep Ingest: the crawler in a child process ---

    # --- snapshots (2b): the service's own, listed, restored and deleted there ---

    def snapshot_files(self) -> List[Any]:
        """Every snapshot, oldest first, as knowledge_snapshots.SnapshotFile (its path is the service's, in the
        person's folder, which the person reads)."""
        from orchestrator.Core.knowledge_snapshots import SnapshotFile
        return [SnapshotFile(name=str(f.get("name") or ""), path=Path(str(f.get("path") or "")),
                             size_bytes=int(f.get("size_bytes") or 0), modified=float(f.get("modified") or 0.0))
                for f in self._request("knowledge.snapshot_files").get("snapshots") or [] if isinstance(f, dict)]

    def snapshot_room(self, estimate: Optional[int] = None) -> ServiceSnapshotRoom:
        """As RAGManager.snapshot_room: the room for the next snapshot (of `estimate` bytes, or as the knowledge
        base estimates it)."""
        room = dict(self._request("knowledge.snapshot_room", estimate=estimate).get("room") or {})
        return ServiceSnapshotRoom(
            estimate=int(room.get("estimate") or 0), folder_bytes=int(room.get("folder_bytes") or 0),
            verdict=str(room.get("verdict") or "enough"), free=int(room.get("free") or 0),
            text=str(room.get("sentence") or ""), line=str(room.get("line") or ""),
            warning=str(room.get("warning") or ""), after=int(room.get("after") or 0),
            reserve=int(room.get("reserve") or 0))

    def snapshot_space(self) -> List[ServiceSnapshotRoom]:
        """The check knowledge_snapshots.snapshot_space makes before indexing, here as the service makes it: the room
        for a snapshot the size of the largest one (or as the knowledge base estimates it) on the service's own disk."""
        largest = max((f.size_bytes for f in self.snapshot_files()), default=0)
        return [self.snapshot_room(largest or None)]

    def answering(self) -> bool:
        """Whether the service answers now: one hello, without the 30 seconds a request waits for it."""
        return client.state(address=self.address).answering

    def snapshot_plan(self, names: Optional[List[str]] = None) -> Any:
        """As RAGManager.snapshot_plan: the deletion plan of these snapshots (every one without names), None when
        there are none; ValueError for a name that is not a snapshot."""
        from orchestrator.tools.spec import DeletionPlan
        plan = self._request("knowledge.snapshot_plan", names=list(names) if names is not None else None).get("plan")
        return DeletionPlan.model_validate(plan) if plan else None

    def delete_snapshots(self, accepted: Any, trash: Any = None, audit: Any = None) -> Any:
        """As RAGManager.delete_snapshots, of the plan the person accepted (Core/deletion.AcceptedDeletion): into
        the service's own trash or for good, recorded by the service first. `trash` and `audit` (the caller's own) are
        not used: the service's trash and record take it. PlanChanged when the snapshots changed since."""
        from orchestrator.Core.deletion import require_person
        from orchestrator.Core.knowledge_snapshots import SnapshotDeletion
        accepted = require_person(accepted)
        reply = self._request("knowledge.snapshot_delete", timeout=WRITE_SECONDS,
                              names=[i.speaking_name for i in accepted.plan.items], mode=accepted.mode,
                              actor=accepted.actor, channel=accepted.channel, plan_sha256=accepted.sha256)
        return SnapshotDeletion(done=[str(n) for n in reply.get("done") or []],
                                freed_bytes=int(reply.get("freed_bytes") or 0),
                                trash_ids=[str(i) for i in reply.get("trash_ids") or []],
                                failed=_pairs(reply.get("failed")), remaining=_remaining(reply.get("remaining")))

    def restore_snapshot(self, snapshot_name: str, backup: Optional[str] = None,
                         proceed: Optional[Callable[[], bool]] = None) -> bool:
        """As RAGManager.restore_snapshot, in the service: the backup first, then the snapshot replaces the
        knowledge base; `proceed` turning False before that cancels it (knowledge.stop). last_backup,
        last_restored_chunks, last_restore_problem and last_restore_blocker tell what happened."""
        from orchestrator.rag.errors import KnowledgeBaseError
        self.last_backup, self.last_restored_chunks = None, 0
        self.last_restore_problem, self.last_restore_blocker = "", ""
        try:
            with self._job((lambda: not proceed()) if proceed is not None else None) as job:
                reply = self._request("knowledge.snapshot_restore", timeout=WRITE_SECONDS, name=snapshot_name,
                                      backup=backup or "", job=job)
        except KnowledgeBaseError as e:
            self.last_restore_problem = str(e)
            return False
        self.last_backup = reply.get("backup") or None
        self.last_restored_chunks = int(reply.get("chunks") or 0)
        self.last_restore_problem = str(reply.get("problem") or "")
        self.last_restore_blocker = str(reply.get("blocker") or "")
        return bool(reply.get("restored"))

    # --- emptying the knowledge base (2b) ---

    def clear_plan(self) -> Any:
        """As RAGManager.clear_plan: every collection emptying would delete, as a deletion plan; None when nothing is
        stored. KnowledgeBaseError when the knowledge base cannot be read."""
        from orchestrator.tools.spec import DeletionPlan
        plan = self._request("knowledge.clear_plan").get("plan")
        return DeletionPlan.model_validate(plan) if plan else None

    def clear_knowledge_base(self, accepted: Any, audit: Any = None) -> Any:
        """As RAGManager.clear_knowledge_base, in the service: exactly the collections of the plan the person accepted
        (Core/deletion.AcceptedDeletion), after the snapshot pre_clear_<time> of the active collection, recorded by
        the service first (`audit`, the caller's own, is not used). PermissionError for anything but the person's
        yes, PlanChanged when the collections changed since, SnapshotNoRoom without room for the snapshot,
        RuntimeError when the service's record cannot take it. KnowledgeCleared."""
        from orchestrator.Core.deletion import require_person
        from orchestrator.Core.rag_manager import KnowledgeCleared
        accepted = require_person(accepted)
        reply = self._request("knowledge.clear", timeout=WRITE_SECONDS,
                              names=[i.speaking_name for i in accepted.plan.items], mode=accepted.mode,
                              actor=accepted.actor, channel=accepted.channel, plan_sha256=accepted.sha256)
        self.last_error = str(reply.get("problem") or "")
        return KnowledgeCleared(bool(reply.get("done")), reply.get("snapshot") or None,
                                problem=str(reply.get("problem") or ""),
                                emptied=[str(n) for n in reply.get("emptied") or []] if reply.get("done") else None)

    # --- the change of store (2b) ---

    def store_plan(self, target: str) -> Any:
        """As Core/store_switch.plan, of the knowledge base in the service: a SwitchPlan (its refusal says why the
        change cannot be made now)."""
        from orchestrator.Core.store_switch import SwitchPlan
        plan = dict(self._request("knowledge.store_plan", target=target).get("plan") or {})
        return SwitchPlan(source=str(plan.get("source") or ""), target=str(plan.get("target") or ""),
                          points={str(k): int(v) for k, v in dict(plan.get("points") or {}).items()},
                          target_points={str(k): int(v) for k, v in dict(plan.get("target_points") or {}).items()},
                          model=str(plan.get("model") or ""),
                          model_download_gb=float(plan.get("model_download_gb") or 0.0),
                          need_bytes=int(plan.get("need_bytes") or 0), refusal=str(plan.get("refusal") or ""))

    def store_switch(self, target: str, *, actor: str, progress: Optional[Callable[[str, int, int], None]] = None,
                     save: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        """As Core/store_switch.switch, with the knowledge base in the service: the change the person accepted (actor
        `gui` or `cli`). To Qdrant Edge the service fetches its embedding model first when the plan says so (the plan
        the person saw names its size). The service takes everything over and checks it; then the setting
        knowledge_store is changed here and saved (`save`, the config's save_user_config by default), and the service
        records the change. Returns the record (`recorded` False when the service could not record it after the setting
        was saved: the change itself is made). SwitchFailed, with the store in use as it was, on any problem before."""
        from orchestrator.Core.store_switch import SETTING, STORE_EDGE, SwitchFailed, current_store, store_name
        from orchestrator.utils.actors import is_person
        if not is_person(actor):
            raise PermissionError("Only the person changes the store, in the GUI or at a terminal.")
        plan = self.store_plan(target)
        if plan.refusal:
            raise SwitchFailed(plan.refusal)
        if plan.target == STORE_EDGE and plan.model_download_gb and not self.prepare_models():
            raise SwitchFailed(f"The embedding model for {store_name(STORE_EDGE)} could not be fetched; "
                               f"{store_name(plan.source)} stays in use.")

        def frame(fields: Dict[str, Any]) -> None:
            if progress is not None and isinstance(fields.get("done"), int) and isinstance(fields.get("total"), int):
                progress(str(fields.get("phase") or ""), int(fields["done"]), int(fields["total"]))
        reply = self._request("knowledge.store_switch", timeout=WRITE_SECONDS, on_progress=frame, target=target,
                              actor=actor)
        record = dict(reply.get("record") or {})
        config = getattr(self.framework, "config", None)
        before = current_store(config)
        setter = getattr(config, "set", None)
        if not callable(setter) or not setter(SETTING, target):
            raise SwitchFailed(f"The setting {SETTING} cannot be set to {target}; {store_name(before)} stays in use.")
        saver = save or getattr(config, "save_user_config", None)
        if callable(saver) and saver() is False:
            setter(SETTING, before)
            raise SwitchFailed(f"The setting could not be saved to config.yml; {store_name(before)} stays in use.")
        try:   # this request carries the new store: the service records the change
            record = dict(self._request("knowledge.store_switched", to=target, actor=actor).get("record") or record)
            record["recorded"] = True
        except (client.StoreRefused, client.StoreUnavailable, client.ChannelError, ValueError, RuntimeError) as e:
            self.last_error = f"The change of store is made, but the service could not record it: {e}"
            record["recorded"] = False
        return record

    def export_snapshots(self, names: List[str], destination: Path) -> List[Any]:
        """As Core/knowledge_snapshots.export_snapshots, of the service's snapshots: each copy is written in the
        person's process from the parts the service hands over and checked by sha256 against the service's; the
        destination's room counts the person's own reservation ledger. ValueError as there (an unknown name, a
        destination that is not a folder or has no room); a snapshot the service cannot hand over is that copy's
        problem. StoreUnavailable or ChannelError when the service cannot list the snapshots."""
        from orchestrator.Core.knowledge_snapshots import FOLDER, export_snapshots
        source = ServiceSnapshotSource(self)
        files = source.snapshots()
        folder = files[0].path.parent if files else Path(FOLDER)
        return export_snapshots(folder, names, Path(destination), source=source)

    def child_command(self) -> List[str]:
        """The child process that crawls (crawl_child.py), with this Python."""
        return [sys.executable, "-m", "orchestrator.store_service.crawl_child"]

    def ingest_url(self, url: str, crawler_options: Optional[Dict[str, Any]] = None,
                   stop: Optional[threading.Event] = None,
                   progress: Optional[Callable[[int, int, str], None]] = None, *, actor: str = "",
                   topic: str = "") -> Dict[str, Any]:
        """As RAGManager.ingest_url (the same contract and result, Core/rag_manager.deep_ingest), with the crawler in a
        child process: it reads the pages under the person's account and hands each to the service. Setting `stop`
        ends the crawl after the current page; a child that ends without its result is a failure, and the pages it
        stored stay."""
        job = {"url": url, "options": dict(crawler_options or {}), "actor": actor, "topic": topic,
               "address": self.address, "config": _config_of(getattr(self.framework, "config", None))}
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            child = subprocess.Popen(self.child_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, cwd=str(Path(__file__).resolve().parents[2]),
                                     text=True, encoding="utf-8", errors="replace", creationflags=flags)
        except OSError as e:
            return {"success": False, "outcome": "failure", "message": f"The crawler could not start: {e}"}
        return _follow_child(child, job, stop, progress)

    def prepare_models(self, on_progress: Optional[Callable[[Dict[str, Any]], None]] = None) -> bool:
        """Has the service download (unless offline) and load its models; only after the person's yes, as the
        framework's own prepare_models."""
        reply = self._request("knowledge.models", download=True, timeout=MODELS_SECONDS, on_progress=on_progress)
        return bool(reply.get("ready"))


class ServiceCorrections:
    """The person's corrections in llmcf-store (module text), for one framework; the methods and results of
    KnowledgeCorrections, so a caller does not tell the two apart: excerpts of the knowledge base and entries of
    Ditto's archive in the service."""

    def __init__(self, knowledge: ServiceKnowledge):
        self.knowledge = knowledge

    def _changes(self, op: str, **fields: Any) -> Dict[str, Any]:
        """A proposal, a correction or its undo; as KnowledgeCorrections, nothing is corrected while the person
        switched the knowledge base off (CorrectionError)."""
        from orchestrator.Core.knowledge_corrections import CorrectionError
        if self.knowledge.switched_off():
            raise CorrectionError("The knowledge base is switched off (setting enable_rag_knowledge); nothing can be "
                                  "corrected in it.")
        return self.knowledge._request(op, **fields)

    def plan_excerpt(self, source_id: str, chunk_index: int, wrong: Any, corrected: Any, ground: Any) -> Any:
        """The service's checked proposal for one excerpt (an ExcerptPlan), or CorrectionError: why not."""
        from orchestrator.Core.knowledge_corrections import CorrectionError, ExcerptPlan
        plan = self._changes("knowledge.correction_plan", source=source_id, chunk_index=int(chunk_index),
                                       wrong=str(wrong or ""), corrected=str(corrected or ""),
                                       ground=str(ground or "")).get("plan")
        if not isinstance(plan, dict) or any(field not in plan for field in PLAN_FIELDS):
            raise CorrectionError("The store service answered without the checked proposal; nothing was changed.")
        return ExcerptPlan(**{field: plan[field] for field in PLAN_FIELDS})

    def apply_excerpt(self, plan: Any, proposed_by: str, entry_id: str = "") -> Dict[str, Any]:
        """Carries out the correction the person accepted, on the excerpt's text as it was shown (plan.content); the
        record of it, or CorrectionError when the excerpt changed since (nothing changed)."""
        reply = self._changes("knowledge.correct", timeout=WRITE_SECONDS, source=plan.source,
                                        chunk_index=int(plan.chunk_index), wrong=plan.wrong, corrected=plan.corrected,
                                        ground=plan.ground, content=plan.content, proposed_by=str(proposed_by or "?"),
                                        entry=str(entry_id or ""))
        return dict(reply.get("correction") or {})

    def plan_archive(self, entry_id: str, action: str, value: Any = "", sentence: Any = "",
                     sources: Optional[List[str]] = None, ground: Any = "") -> Any:
        """The service's checked proposal for one archive entry (an ArchivePlan with the entry as it is now), or
        CorrectionError: why not."""
        from pydantic import ValidationError

        from orchestrator.Core.knowledge_corrections import ArchivePlan, CorrectionError
        from orchestrator.schemas.archive import ArchiveEntry
        plan = self._changes("knowledge.correction_archive_plan", entry_id=str(entry_id or ""),
                                       action=str(action or ""), value=str(value or ""),
                                       sentence=str(sentence or ""),
                                       sources=[str(s) for s in (sources or [])][:100],
                                       ground=str(ground or "")).get("plan")
        try:
            if not isinstance(plan, dict):
                raise ValueError("no plan")
            return ArchivePlan(ArchiveEntry.model_validate(plan.get("entry")), str(plan["action"]),
                               str(plan["value"]), str(plan["sentence"]), tuple(str(s) for s in plan["sources"]),
                               str(plan["ground"]))
        except (KeyError, TypeError, ValueError, ValidationError):
            raise CorrectionError("The store service answered without the checked proposal; nothing was "
                                  "changed.") from None

    def apply_archive(self, plan: Any, proposed_by: str) -> Dict[str, Any]:
        """Carries out the correction the person accepted, only on the entry as it was shown (plan.entry); the record
        of it, or CorrectionError when the entry changed since (nothing changed)."""
        reply = self._changes("knowledge.correct_archive", timeout=WRITE_SECONDS, entry_id=plan.entry.id,
                                        action=plan.action, value=plan.value, sentence=plan.sentence,
                                        sources=list(plan.sources), ground=plan.ground,
                                        shown=plan.entry.model_dump(mode="json"),
                                        proposed_by=str(proposed_by or "?"))
        return dict(reply.get("correction") or {})

    def records(self) -> List[Dict[str, Any]]:
        """Every correction, newest first, each with its state as it is now (applied, undone or outdated)."""
        return [dict(r) for r in self.knowledge._request("knowledge.corrections").get("corrections") or []
                if isinstance(r, dict)]

    def get(self, correction_id: str) -> Optional[Dict[str, Any]]:
        return next((r for r in self.records() if r.get("id") == correction_id), None)

    def undo(self, correction_id: str, actor: str, audit: Any = None) -> Dict[str, Any]:
        """The person undoes a correction (actor gui or cli). The service records it in the person's record of
        changes before anything changes, so `audit` (the caller's own log) is not written."""
        reply = self._changes("knowledge.correction_undo", timeout=WRITE_SECONDS, id=correction_id,
                                        actor=str(actor or ""))
        return dict(reply.get("correction") or {})


class ServiceSnapshotSource:
    """The service's snapshots as Core/knowledge_snapshots.export_snapshots reads them (the methods of its
    LocalSnapshots): listed once, checked by the service (sha256 and the count of private excerpts) and read in parts
    of SNAPSHOT_PART bytes. A part or a check the service does not hand over is an OSError, so the export reports that
    copy and goes on with the next. The ledger is the person's own (the per-user folder of the framework)."""

    def __init__(self, knowledge: ServiceKnowledge):
        self.knowledge = knowledge
        self._files: Optional[List[Any]] = None
        self._checks: Dict[str, Dict[str, Any]] = {}

    def snapshots(self) -> List[Any]:
        if self._files is None:
            self._files = self.knowledge.snapshot_files()
        return self._files

    def ledger_dir(self) -> Optional[Path]:
        from orchestrator.Core.disk_plan import state_dir
        return state_dir(self.knowledge.framework)

    def _read(self, op: str, **fields: Any) -> Dict[str, Any]:
        from orchestrator.rag.errors import KnowledgeBaseError
        try:
            return self.knowledge._request(op, **fields)
        except (client.StoreRefused, client.StoreUnavailable, client.ChannelError, KnowledgeBaseError,
                ValueError) as e:
            raise OSError(errno.EIO, f"the store service did not hand it over: {e}") from None

    def _check(self, snap: Any) -> Dict[str, Any]:
        if snap.name not in self._checks:
            self._checks[snap.name] = self._read("knowledge.snapshot_check", name=snap.name)
        return self._checks[snap.name]

    def sha256(self, snap: Any) -> str:
        value = self._check(snap).get("sha256")
        if not isinstance(value, str) or len(value) != 64:
            raise OSError(errno.EIO, "the store service did not hand over the snapshot's sha256")
        return value

    def private(self, snap: Any) -> int:
        value = self._check(snap).get("private")
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0

    def chunks(self, snap: Any) -> Iterator[bytes]:
        offset = 0
        while True:
            reply = self._read("knowledge.snapshot_read", name=snap.name, offset=offset, length=SNAPSHOT_PART)
            try:
                data = base64.b64decode(str(reply.get("data") or ""), validate=True)
            except (binascii.Error, ValueError):
                raise OSError(errno.EIO, "the store service handed over a part that is no base64") from None
            if not data:
                return
            offset += len(data)
            yield data


class ServiceTrash:
    """The service's own trash of the person (deleted snapshots), with the methods of Core/trash.Trash the
    framework's windows use to list, restore and empty it: entries, get, present, plan, restore and empty."""

    def __init__(self, knowledge: ServiceKnowledge):
        self.knowledge = knowledge
        self._present: Dict[str, bool] = {}

    def entries(self) -> List[Any]:
        """Every entry, oldest first (Core/trash.TrashEntry; its folder is the service's)."""
        from orchestrator.Core.trash import TrashEntry
        found = []
        for raw in self.knowledge._request("knowledge.trash").get("entries") or []:
            if isinstance(raw, dict):
                fields = {k: v for k, v in raw.items() if k != "present"}
                entry = TrashEntry.model_validate(fields)
                self._present[entry.id] = bool(raw.get("present"))
                found.append(entry)
        return found

    def get(self, entry_id: str) -> Optional[Any]:
        return next((e for e in self.entries() if e.id == entry_id), None)

    def present(self, entry: Any) -> bool:
        """Whether the entry's files are still in the service's trash folder (as the last listing said)."""
        return self._present.get(entry.id, False)

    def plan(self, entry_ids: Optional[List[str]] = None) -> Any:
        """The plan to empty these entries for good (every entry without ids), None when there are none."""
        from orchestrator.tools.spec import DeletionPlan
        plan = self.knowledge._request("knowledge.trash_plan",
                                       ids=list(entry_ids) if entry_ids is not None else None).get("plan")
        return DeletionPlan.model_validate(plan) if plan else None

    def restore(self, entry_id: str, actor: str) -> Path:
        """Moves an entry back where it was in the service; its name (TrashError: why not)."""
        reply = self.knowledge._request("knowledge.trash_restore", timeout=WRITE_SECONDS, id=entry_id,
                                        actor=str(actor or ""))
        return Path(str(reply.get("restored") or ""))

    def empty(self, accepted: Any) -> Any:
        """Deletes for good exactly the entries of the plan the person accepted, recorded by the service first
        (PlanChanged when the trash changed since)."""
        from orchestrator.Core.deletion import require_person
        from orchestrator.Core.trash import EmptyResult
        accepted = require_person(accepted)
        reply = self.knowledge._request("knowledge.trash_empty", timeout=WRITE_SECONDS,
                                        ids=[Path(i.full_path).parent.name for i in accepted.plan.items],
                                        actor=accepted.actor, channel=accepted.channel, plan_sha256=accepted.sha256)
        return EmptyResult(deleted=[str(n) for n in reply.get("deleted") or []],
                           freed_bytes=int(reply.get("freed_bytes") or 0), failed=_pairs(reply.get("failed")),
                           remaining=_remaining(reply.get("remaining")))


def _pairs(value: Any) -> List[Tuple[str, str]]:
    """(name, reason) pairs of an answer."""
    return [(str(p[0]), str(p[1])) for p in value or [] if isinstance(p, (list, tuple)) and len(p) == 2]


def _remaining(value: Any) -> Dict[str, List[str]]:
    """{name: the paths that stayed} of an answer."""
    return {str(k): [str(p) for p in v] for k, v in (value or {}).items() if isinstance(v, list)} \
        if isinstance(value, dict) else {}


def _config_of(config: Any) -> Dict[str, Any]:
    """What the child needs of the person's settings: the folder of a ConfigManager (the child reads the same files),
    or the values of another settings object (a dict in tests)."""
    folder = getattr(config, "config_dir", None)
    if folder:
        return {"folder": str(folder)}
    if isinstance(config, dict):
        return {"values": json.loads(json.dumps(config, default=str))}
    return {}


STDERR_LINES = 20


def _follow_child(child: Any, job: Dict[str, Any], stop: Optional[threading.Event],
                  progress: Optional[Callable[[int, int, str], None]]) -> Dict[str, Any]:
    """Hands the child its job, passes its progress on, asks it to stop when `stop` is set, and returns its result."""
    from orchestrator.utils.helpers import redact_secrets
    errors: deque = deque(maxlen=STDERR_LINES)
    done = threading.Event()

    def drain() -> None:
        for line in child.stderr:
            errors.append(line.rstrip())

    def watch() -> None:
        if stop is None:
            return
        while not done.is_set():
            if stop.wait(0.2):
                try:
                    child.stdin.write("stop\n")
                    child.stdin.flush()
                except (OSError, ValueError):
                    pass
                return
    readers = [threading.Thread(target=drain, daemon=True)]
    readers[0].start()
    result: Optional[Dict[str, Any]] = None
    try:
        child.stdin.write(json.dumps(job) + "\n")
        child.stdin.flush()
        readers.append(threading.Thread(target=watch, daemon=True))   # a stop goes after the job, never before it
        readers[-1].start()
        for line in child.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if not isinstance(message, dict):
                continue
            step = message.get("progress")
            if progress is not None and isinstance(step, list) and len(step) == 3:
                progress(int(step[0]), int(step[1]), str(step[2]))
            if isinstance(message.get("result"), dict):
                result = message["result"]
    except (OSError, ValueError):
        pass
    finally:
        done.set()
        code = child.wait()
        try:
            child.stdin.close()
        except OSError:
            pass
        for thread in readers:
            thread.join(timeout=5)
    if result is not None:
        return result
    tail = redact_secrets(" | ".join(list(errors)[-3:]))
    return {"success": False, "outcome": "failure", "count": 0, "documents": 0, "skipped": [], "failed": [],
            "stopped": False, "snapshot": None, "removed": [],
            "message": f"The crawler ended unexpectedly (exit code {code}); the pages it stored stay"
                       + (f": {tail}" if tail else "")}


__all__ = ["MODELS_SECONDS", "STDERR_LINES", "ServiceCorrections", "ServiceKnowledge", "ServicePlanChanged",
           "ServiceSnapshotNoRoom", "ServiceSnapshotRoom", "ServiceSnapshotSource", "ServiceTrash", "WRITE_SECONDS",
           "settings_of"]
