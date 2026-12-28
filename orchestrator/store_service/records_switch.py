#!/usr/bin/env python3
"""
The switch of the records an AI reads, part (4e-2) of step 4 of the account llmcf (docs/DESIGN.md, Secrets, sign-in and
accounts; decision round 162): once the person's records moved into the store service llmcf-store (records_move.py), the
framework writes and reads them through the service's clients. Before the move, and wherever the service does not exist,
they stay the person's own.

Where it is decided (from facts only: the marker in the person's folder at the service, or the service's answer) is
marker.records_where. Records whose place is not known are the service's, never the old copy: what must be there before
something runs then does not run, and what only reports waits in the person's state folder (records_client.py).

A process that runs while the records move follows them: the framework keeps one object for its whole life, which passes
everything to the person's own store and, from the moment the marker is there, to the service's client. The own store
refuses a change under its own lock once the marker is there, and the refused change is made in the service, so nothing
is written into the old copy.

`person_audit` opens the audit log of the tool calls, `person_proposals` the fix proposals of AI apps and
`person_benchmarks` the benchmark results. The build requests and the builds with
their logs are builds_switch.py, the jobs jobs_switch.py, the framework's log log_switch.py.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Generator, Optional, Tuple

from orchestrator.store_service.marker import OWN, SERVICE, Where, records_where

MOVED = "Your records moved into the store service llmcf-store; the old copy is not changed."
WRITERS = ".records_writers.lock"   # in the person's state folder: held by a change of an own store and the move's end
WRITERS_WAIT = 660.0                # longer than the move's end may take (records_move_client.FINISH_SECONDS)
Key = Callable[[], Optional[bytes]]


def closed(where: Callable[[], Where]) -> str:
    """Why the person's own copy of the records takes no change, "" while it is the one in use. A place that is not
    known closes it too: what it took could be written into the old copy, where nobody looks again."""
    place = where()
    if place.place == SERVICE:
        return MOVED
    return "" if place.place == OWN else f"It cannot be told whether your records moved ({place.reason})."


class RecordsMoved(RuntimeError):
    """The person's own store takes no change any more (closed)."""


class Following:
    """One store of the person's own until the records moved, the service's client from then on (module text). `own` and
    `service` make them, each at its first use; `where`: marker.records_where."""

    def __init__(self, own: Callable[[], Any], service: Callable[[], Any], where: Callable[[], Where] = records_where):
        self._make_own, self._make_service, self._where = own, service, where
        self._own: Any = None
        self._service: Any = None
        self._moved = False

    def _store(self) -> Any:
        """The store in use now. A move is never undone, so its marker is not asked for again."""
        place = None if self._moved else self._where()
        if place is not None and place.place == OWN:
            if self._own is None:
                self._own = self._make_own()
            return self._own
        self._moved = self._moved or (place is not None and place.place == SERVICE)
        if self._service is None:
            self._service = self._make_service()
        return self._service

    def __getattr__(self, name: str) -> Any:   # everything this class does not have itself
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._store(), name)


@contextmanager
def own_change(state_dir: Any, where: Callable[[], Where]) -> Generator[None, None, None]:
    """Holds the move of the records back while the block changes one of the person's own stores; RecordsMoved when they
    moved already. The move takes the same lock for its end (records_move_client.py), so a change is either in what
    moves or made in the service."""
    from orchestrator.utils.file_lock import file_lock
    with file_lock(Path(state_dir) / WRITERS, timeout=WRITERS_WAIT):
        reason = closed(where)
        if reason:
            raise RecordsMoved(reason)
        yield


class FollowingStore(Following):
    """A store whose changes (`changes`: the names of its methods) are made under own_change."""

    def __init__(self, own: Callable[[], Any], service: Callable[[], Any], state_dir: Any, changes: Tuple[str, ...],
                 where: Callable[[], Where] = records_where):
        super().__init__(own, service, where)
        self._state_dir, self._changes = state_dir, changes

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_") or name not in self._changes:
            return super().__getattr__(name)

        return lambda *args, **fields: self._changed(name, *args, **fields)[1]

    def _changed(self, name: str, *args: Any, **fields: Any) -> Tuple[Any, Any]:
        """(the store that took the change, its answer)."""
        store = self._store()
        if store is self._own:
            try:
                with own_change(self._state_dir, self._where):
                    return store, getattr(store, name)(*args, **fields)
            except RecordsMoved:   # it moved while the change waited
                store = self._store()
                if store is self._own:
                    raise
        return store, getattr(store, name)(*args, **fields)


class FollowingAudit(Following):
    """The audit log of the tool calls. Its own lock is the log's: the move holds it for its end."""

    def _store(self) -> Any:
        log = super()._store()
        if log is self._own:
            log.closed_to_changes = lambda: closed(self._where)
        return log

    def _change(self, change: Callable[[Any], Any]) -> Any:
        from orchestrator.tools.audit import AuditMoved
        try:
            return change(self._store())
        except AuditMoved:   # it moved while the change waited for the own log's lock
            return change(self._store())

    def record(self, *args: Any, **fields: Any) -> int:
        """As AuditLog.record."""
        return self._change(lambda log: log.record(*args, **fields))

    def archive(self) -> Optional[Path]:
        """As AuditLog.archive."""
        return self._change(lambda log: log.archive())

    def kept_with_key(self) -> bool:
        """As AuditLog.kept_with_key: whether the person's own log is, or was when it moved, kept with a key; what
        the person's process signs with that key is in their own account still. True when it cannot be told."""
        place = self._where()
        if place.place == OWN:
            return bool(self._store().kept_with_key())
        if place.place != SERVICE:
            return True
        earlier = place.marker.get("audit")
        return isinstance(earlier, dict) and (bool(earlier.get("keyed")) or earlier.get("problem") == "unreadable")


def person_audit(state_dir: Any, key: Key = lambda: None, *, actor: str = "cli",
                 where: Optional[Callable[[], Where]] = None) -> Any:
    """The audit log of this person's framework: audit.db in their state folder, or the one in the service. `key`
    fetches the own log's key (only asked for when that log is used); `actor`: the person's channel."""
    def own() -> Any:
        from orchestrator.tools.audit import AuditLog
        return AuditLog(Path(state_dir) / "audit.db", key=key())

    def service() -> Any:
        from orchestrator.store_service.records_client import ServiceAudit
        return ServiceAudit(state_dir, actor=actor)
    return FollowingAudit(own, service, where or records_where)


def person_proposals(state_dir: Any, *, where: Optional[Callable[[], Where]] = None) -> Any:
    """The fix proposals of AI apps (client_proposals.ClientProposalStore or the service's)."""
    def own() -> Any:
        from orchestrator.Core.client_proposals import ClientProposalStore
        return ClientProposalStore(Path(state_dir))

    def service() -> Any:
        from orchestrator.store_service.entries_client import ServiceProposals
        from orchestrator.store_service.runs_client import ServiceRuns
        return ServiceProposals(ServiceRuns(state_dir))
    return FollowingStore(own, service, state_dir, ("add",), where or records_where)


def person_benchmarks(state_dir: Any, *, where: Optional[Callable[[], Where]] = None) -> Any:
    """The benchmark results of this computer (runtime/bench_records.OwnBenchmarks or the service's)."""
    def own() -> Any:
        from orchestrator.runtime.bench_records import OwnBenchmarks
        return OwnBenchmarks(Path(state_dir))

    def service() -> Any:
        from orchestrator.store_service.entries_client import ServiceBenchmarks
        from orchestrator.store_service.runs_client import ServiceRuns
        return ServiceBenchmarks(state_dir, ServiceRuns(state_dir))
    return FollowingStore(own, service, state_dir, ("keep",), where or records_where)


__all__ = ["Following", "FollowingAudit", "FollowingStore", "MOVED", "RecordsMoved", "WRITERS", "closed", "own_change",
           "person_audit", "person_benchmarks", "person_proposals"]
