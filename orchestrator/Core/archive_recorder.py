#!/usr/bin/env python3
"""
Ditto's archive learns from tool results (DESIGN, Ditto, the archive's rows; decisions of 2026-11-13).

`ArchiveRecorder` subscribes to the tool registry's `ResultObservers`, so every tool call of every caller that ended ok
(Ditto's turns, an AI client over MCP, the CLI) is offered to the archive: the listed tool's extractor (Core/archive_
extractors.py) takes typed fields out of the result, and the archive stores an entry for each candidate that has a
ground. The subscriber only queues the work; one worker thread does it, so a call is never slowed or changed and a
failure is logged once and ignored. A build that ends in this process is offered too, as get_build_status shows it
(`on_build_end`, the orchestrator's end listener): a build the person ran in the GUI or llmcf that a step of the
self-healing pattern library healed teaches the archive without any tool call (step 5 of the one log), and so does a
build that failed with a cause of the library (its lesson, Core/build_lessons.py, DESIGN round 145). A build of a
hardware module with the changes of a fork in it marks the variant they come from (`on_ports`, DESIGN round 138,
step 3e). The work never downloads a model (`local_models_only`): without the embedding model on this computer the
archive is simply not offered anything.

Once the person's data moved into llmcf-store, an archive that keeps what it cannot hand in (`record_or_keep`, the
service's archive: store_service/archive_client.py and waiting.py) is offered through it: an offer the service did not
answer is kept in the person's state folder instead of being lost. The worker hands the kept offers in after the
start and, while any wait, asks every CHECK_SECONDS whether the service answers again; it lives on only for that.

The proven facts of Ditto's own answers take the same way in (`offer_claims`; `answers`, Core/answer_facts.py, finds
and checks them on its own thread, so a slow model never holds up a tool result).
"""

import queue
import threading
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Sequence

from orchestrator.Core.archive_extractors import ExtractContext, extract
from orchestrator.Core.answer_facts import AnswerLearner
from orchestrator.Core.archive_variants import FactOffer, built
from orchestrator.Core.ditto_archive import DittoArchive
from orchestrator.utils import archive_sources
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import get_logger


# The ends of a build request the archive is offered (a cancelled one teaches nothing: the person stopped it)
LESSON_ENDS = ("done", "failed", "idle", "soft_cap")
IDLE_SECONDS = 5.0      # the worker ends after this long without work, unless offers wait for the service
CHECK_SECONDS = 60.0    # while offers wait: how often the worker asks whether the service answers again (waiting.py)
HAND_IN = ("hand_in",)  # the queue's item for "hand the kept offers in"


@dataclass
class ClaimBatch:
    """Checked claims to offer together; `done` hears their outcomes in order (fewer when one failed)."""
    candidates: Sequence[Any]
    done: Callable[[Sequence[Any]], None]


class ArchiveRecorder:
    def __init__(self, archive: Any, capabilities: Callable[[str], Any] = lambda target: None):
        # archive: DittoArchive, or the archive in llmcf-store (store_service/archive_client.ServiceArchive)
        self.archive = archive
        self.context = ExtractContext(archive.table, capabilities)
        self.logger = get_logger("ArchiveRecorder")
        self._queue: "queue.Queue[Optional[tuple]]" = queue.Queue()
        self._worker: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._unsubscribe: Optional[Callable[[], None]] = None
        self.offered = 0
        self.stored = 0
        self._listened = archive_sources.listened_tools(archive.table)
        self.status_of: Optional[Callable[[str], Any]] = None   # a request's get_build_status (attach_archive)
        self.ports_of: Optional[Callable[[str], Any]] = None    # the forks' changes a request built (attach_archive)
        self._closed = False
        self.check_seconds = CHECK_SECONDS
        # The framework's archive now (attach_archive): after the person's data moved into llmcf-store while this
        # recorder offered to their own archive, the service's, which keeps what it cannot hand in (DESIGN round 156).
        self.current: Optional[Callable[[], Any]] = None
        self.answers = AnswerLearner(self)   # the facts of Ditto's own answers

    def attach(self, registry: Any) -> "ArchiveRecorder":
        """Subscribes to the registry's result observers (nothing happens for a registry without them)."""
        subscribe = getattr(getattr(registry, "results", None), "subscribe", None)
        if callable(subscribe):
            self._unsubscribe = subscribe(self.on_result)
        return self

    def on_result(self, tool: str, inp: Any, result: Any) -> None:
        """The registry's callback: queues a listed tool's result; every other result is not looked at."""
        if tool not in self._listened:
            return
        self._put((tool, result))

    def offer_claims(self, candidates: Sequence[Any], done: Callable[[Sequence[Any]], None]) -> None:
        """Queues checked claims (Core/archive_claims.py); `done` hears what became of them, on the worker."""
        self._put(("claims", ClaimBatch(candidates, done)))

    def hand_in_soon(self) -> None:
        """Queues a hand-in of the kept offers (attach_archive, at the start); nothing for an archive that keeps
        none."""
        if self._waiting():
            self._put(HAND_IN)

    def _put(self, item: tuple) -> None:
        self._queue.put(item)
        with self._lock:
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, name="archive-recorder", daemon=True)
                self._worker.start()

    def _waiting(self) -> int:
        """How many offers wait for the service (0 for an archive that keeps none)."""
        if not callable(getattr(type(self.archive), "waiting_offers", None)):
            return 0
        try:
            return int(self.archive.waiting_offers())
        except Exception:  # noqa: BLE001 - a folder that cannot be read keeps nothing waiting here
            return 0

    def _hand_in(self) -> None:
        if callable(getattr(type(self.archive), "hand_in", None)):
            self.archive.hand_in()

    def on_build_end(self, facts: Any) -> None:
        """The orchestrator's end listener: a request that ended done, failed, idle or past its soft cap is offered as
        get_build_status shows it (its status is read on the worker, never on the build's thread): a healed one
        teaches its step, a failed build with a known cause its lesson (Core/build_lessons.py); a cancelled one is not
        looked at."""
        rid = str((facts or {}).get("request_id") or "") if isinstance(facts, dict) else ""
        if not rid or facts.get("end_reason") not in LESSON_ENDS or "get_build_status" not in self._listened \
                or self.status_of is None:
            return
        status_of = self.status_of
        self.on_result("get_build_status", None, lambda: status_of(rid))

    def on_ports(self, facts: Any) -> None:
        """The orchestrator's end listener for hardware modules that carry a fork's changes: each finished build that
        built them marks the variant of the archive they come from (archive_variants.built)."""
        rid = str((facts or {}).get("request_id") or "") if isinstance(facts, dict) else ""
        for port in self.ports_of(rid) if rid and self.ports_of is not None else []:
            self._put(("ports", built(port, port.get("target", ""), port.get("build_id", ""))))

    def _work(self) -> None:
        while True:
            waiting = not self._closed and self._waiting() > 0
            try:
                item = self._queue.get(timeout=self.check_seconds if waiting else IDLE_SECONDS)
            except queue.Empty:
                if not waiting or self._closed:
                    return    # nothing came for a while: the worker ends, the next result starts a new one
                self._run(HAND_IN)   # offers wait: ask whether the service answers again
                continue
            try:
                self._run(item)
            finally:
                self._queue.task_done()
            if item is None:
                return

    def _run(self, item: Optional[tuple]) -> None:
        try:
            if item == HAND_IN:
                self._hand_in()
            elif item is not None:
                self._offer(*item)
        except Exception as e:  # noqa: BLE001 - the archive never fails a call
            self.logger.warning(f"The archive could not take a result: {redact_secrets(str(e))}")

    def _offer(self, tool: str, result: Any) -> None:
        from orchestrator.Core.rag_manager import local_models_only
        if isinstance(result, FactOffer):
            with local_models_only():
                self._describe(result)
            return
        if isinstance(result, ClaimBatch):
            outcomes: List[Any] = []
            try:
                with local_models_only():
                    for candidate in result.candidates:
                        outcomes.append(self._take(candidate))
            finally:
                result.done(outcomes)
            return
        if callable(result):   # a build end: its status, read here
            result = result()
        candidates = extract(tool, result, self.context)
        with local_models_only():
            for candidate in candidates:
                self._take(candidate)

    def _take(self, candidate: Any) -> Any:
        self.offered += 1
        outcome = self._record(candidate)
        if outcome.outcome in ("created", "merged", "replaced"):
            self.stored += 1
        return outcome

    def _describe(self, offer: FactOffer) -> Any:
        """A variant's state from a build, on the archive's own ways of _record."""
        keeps = callable(getattr(type(self.archive), "describe_or_keep", None))
        outcome = self.archive.describe_or_keep(offer) if keeps else self.archive.describe(offer)
        if keeps or outcome.outcome != "unavailable":
            return outcome
        moved = self._followed()
        if moved is None:
            return outcome
        self.archive = moved
        return moved.describe_or_keep(offer)

    def _record(self, candidate: Any) -> Any:
        """One offer. When the person's own archive could not take it because their data moved into llmcf-store
        meanwhile (a move holds the old copy and then never opens it again), it goes to the framework's archive
        there, which keeps it while the service does not answer; so an offer made during a move is not lost."""
        keeps = callable(getattr(type(self.archive), "record_or_keep", None))
        outcome = self.archive.record_or_keep(candidate) if keeps else self.archive.record(candidate)
        if keeps or outcome.outcome != "unavailable":
            return outcome
        moved = self._followed()
        if moved is None:
            return outcome
        self.archive = moved   # the rest of this recorder's queue goes there too
        return moved.record_or_keep(candidate)

    def _followed(self) -> Any:
        """The framework's archive in llmcf-store once it followed the move, else None."""
        if self.current is None:
            return None
        try:
            archive = self.current()
        except Exception:  # noqa: BLE001 - no archive to follow: the offer stays as it was answered
            return None
        if archive is None or archive is self.archive or not callable(getattr(type(archive), "record_or_keep", None)):
            return None
        return archive

    def flush(self, timeout: float = 30.0) -> bool:
        """Waits until everything queued is done (tests, and the process's end); False when the time ran out."""
        done = threading.Event()

        def wait() -> None:
            self._queue.join()
            done.set()
        threading.Thread(target=wait, daemon=True).start()
        return done.wait(timeout)

    def close(self) -> None:
        self._closed = True
        self.answers.close()
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        if threading.current_thread() is not self._worker:   # never waits for the item its own worker runs
            self.flush(5.0)


def attach_archive(framework: Any) -> Optional[ArchiveRecorder]:
    """The process's archive and recorder, subscribed to the framework's tool registry (None without one). The
    archive uses the knowledge base the framework creates on demand, or, once the person's data moved into llmcf-store,
    is the archive there (store_service/switch_over.py; it carries no person's channel); a target's capabilities come
    from the build service."""
    registry = getattr(framework, "tool_registry", None)
    if registry is None:
        return None
    from orchestrator.Core.person_keys import own_public_key
    from orchestrator.store_service import switch_over
    knowledge = getattr(framework, "rag_manager", None)
    if switch_over.in_service(knowledge):
        archive: Any = switch_over.service_archive(knowledge)
    elif knowledge is None and switch_over.where(framework.config).service:   # the knowledge base is switched off
        archive = switch_over.service_archive(switch_over.knowledge_base(framework))
    else:
        archive = DittoArchive(lambda: framework.ensure_rag_manager(), framework.config,
                               own_key=lambda: own_public_key(getattr(framework, "secrets_manager", None)))
    framework.ditto_archive = archive
    service = getattr(framework, "build_service", None)

    def capabilities(target: str) -> Any:
        try:
            return service.capabilities(target) if service is not None else None
        except Exception:  # noqa: BLE001 - an unknown target declares nothing
            return None
    recorder = ArchiveRecorder(archive, capabilities).attach(registry)

    def current() -> Any:
        ensure = getattr(framework, "ensure_rag_manager", None)
        if callable(ensure):
            ensure()   # follows a move that happened meanwhile (FrameworkManager._follow_move: a new archive)
        return getattr(framework, "ditto_archive", None)
    recorder.current = current
    recorder.hand_in_soon()   # offers kept while llmcf-store did not answer, from this or an earlier run
    add_end_listener = getattr(getattr(framework, "orchestrator", None), "add_end_listener", None)
    if service is not None and callable(add_end_listener):
        recorder.status_of = service.get_status
        unsubscribe = add_end_listener(recorder.on_build_end)
        recorder.ports_of = getattr(framework.orchestrator, "ports_of", None)
        no_ports = add_end_listener(recorder.on_ports)
        previous = recorder._unsubscribe

        def both() -> None:
            if previous is not None:
                previous()
            unsubscribe()
            no_ports()
        recorder._unsubscribe = both
    return recorder


__all__ = ["ArchiveRecorder", "attach_archive"]
