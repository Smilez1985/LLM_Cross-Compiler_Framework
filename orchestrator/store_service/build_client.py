#!/usr/bin/env python3
"""
The build requests and the builds in the store service llmcf-store as the framework uses them (part (4e-2) of step (4)
of the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). `ServiceRequests` has the
methods of Core/request_store.RequestStore and `ServiceBuilds` those of Core/build_store.OwnBuilds, on the runs of
runs_client.py; records_switch.py picks the ones in use.

- A request or a build whose record the service does not open does not start: `begin` and `open` raise RunsNotReached.
  After that nothing waits for the service (runs_client.py).
- A run ends once, with `finish` and `end`: a state that names an end already (a cancelled build whose container still
  stops) is not sent before.
- The records are read as the dicts of the person's own stores: `started`, `ended` and `updated` as local times, and
  `interrupted` for a run that never ended and whose program is gone. Reading raises RunsNotReached when the service
  does not answer. What runs now (`running`) is told by the programs' own journals in the person's state folder, so it
  is known without the service too.
- A build continued under its id is a run of its own there, with a log of its own; the records name the newest.
"""

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, Dict, List, Optional

from orchestrator.Core.build_logs import KeptLog
from orchestrator.store_service import protocol
from orchestrator.store_service.run_limits import ALL, MAX_RUNS, UNKNOWN
from orchestrator.store_service.runs_client import RunsNotReached, ServiceRun, ServiceRuns

REQUEST_FACTS = ("owner", "label", "summary", "program", "pid")
BUILD_FACTS = ("request_id", "model", "target", "format", "quantization", "board", "output_dir", "pid")
_TIMES = ("started", "ended", "updated", "process_started")   # the service has its own times
_ENDED = ("completed", "failed", "error", "cancelled", "interrupted")


def _local(value: Any) -> Optional[str]:
    """A time of the service as the framework's own records hold theirs: local, without a zone, whole seconds."""
    try:
        return datetime.fromisoformat(value).astimezone().replace(tzinfo=None).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _split(record: Dict[str, Any], names: Collection[str], key: str) -> Any:
    """(facts, state) of a record of the framework."""
    facts = {name: record.get(name) for name in names}
    state = {k: v for k, v in record.items() if k not in (*names, *_TIMES, key)}
    return facts, state


def own_record(run: Dict[str, Any], key: str) -> Dict[str, Any]:
    """A run of the service as the person's own stores have it (module text); `key`: request_id or build_id."""
    record = {**run["facts"], **run["state"], key: run["id"], "started": _local(run["opened"]),
              "updated": _local(run["updated"]), "ended": _local(run["reported_at"] or run["ended"])}
    if not run["ended"] and not run["running"]:
        record.update(last_status=record.get("status"), status="interrupted")
    return record


def _newest(runs: List[Dict[str, Any]], key: str) -> List[Dict[str, Any]]:
    """The records of the newest run of each id, newest first."""
    found: Dict[str, Dict[str, Any]] = {}
    for run in runs:
        found.setdefault(run["id"], run)
    return [own_record(run, key) for run in found.values()]


class ServiceRequests:
    """The build requests in the service, as RequestStore."""

    def __init__(self, runs: ServiceRuns):
        self.runs = runs
        self._open: Dict[str, ServiceRun] = {}
        self._lock = threading.Lock()

    def begin(self, state: Any) -> bool:
        """The request's first state; RunsNotReached when the service did not open its record."""
        facts, first = self._record(state)
        run = self.runs.open("request", str(state.request_id), facts, first)
        with self._lock:
            self._open[str(state.request_id)] = run
        self.runs.hand_in()   # the service answers: what an ended program left behind goes along
        return True

    @staticmethod
    def _record(state: Any) -> Any:
        from orchestrator.Core.request_store import snapshot
        from orchestrator.utils import process_identity
        return _split({**snapshot(state), "pid": process_identity.this_process()[0]}, REQUEST_FACTS, "request_id")

    def save(self, state: Any) -> bool:
        """The request's state while it runs; its end is finish()'s."""
        with self._lock:
            run = self._open.get(str(state.request_id))
        _facts, now = self._record(state)
        if run is None or now["status"] in _ENDED:
            return False
        run.update(now)
        return True

    def finish(self, state: Any) -> bool:
        """The request ended: whether the service has it (else it waits on the disk)."""
        with self._lock:
            run = self._open.pop(str(state.request_id), None)
        return run is not None and run.end(self._record(state)[1])

    def read(self) -> List[Dict[str, Any]]:
        self.runs.hand_in()
        return _newest(self.runs.runs("request", MAX_RUNS), "request_id")

    def running(self) -> List[Dict[str, Any]]:
        """The requests that wait or run now, in whichever framework process."""
        return _running(self.runs, "request", "request_id")

    def get(self, request_id: str) -> Optional[Dict[str, Any]]:
        self.runs.hand_in()
        run = self.runs.run("request", str(request_id))
        return own_record(run, "request_id") if run is not None else None

    def prune(self, keep: int = 0) -> None:
        """Nothing: the records in the service stay until the person deletes them."""


def _running(runs: ServiceRuns, kind: str, key: str) -> List[Dict[str, Any]]:
    return [{**journal["facts"], **journal["state"], key: journal["id"]} for journal in runs.journals(kind)]


class _Lines:
    """The log of a build in the service with the methods of build_logs.BuildLog a build uses."""

    def __init__(self, run: ServiceRun):
        self._run = run

    def append(self, line: str) -> None:
        self._run.log(line)

    def finish(self) -> None:
        """Hands over what waits; the log ends with the build."""
        if self._run.answers():
            self._run.flush()


class ServiceBuildRun:
    """The record and the log of one build in the service, as OwnBuildRun."""

    def __init__(self, run: ServiceRun):
        self._run = run
        self.log = _Lines(run)

    def save(self, record: Dict[str, Any]) -> None:
        if record.get("status") not in _ENDED:
            self._run.update(_split(record, BUILD_FACTS, "build_id")[1])

    def end(self, record: Dict[str, Any]) -> None:
        self._run.end(_split(record, BUILD_FACTS, "build_id")[1])


@dataclass(frozen=True)
class ServiceLog(KeptLog):
    """One build log in the service (`path` is its file there); its lines are read when they are asked for."""
    run: int = 1
    runs: Any = None

    def lines(self) -> List[str]:
        return self.runs.log_lines(self.build_id, self.run)


class ServiceBuilds:
    """The builds with their logs in the service, as OwnBuilds."""

    def __init__(self, runs: ServiceRuns):
        self.runs = runs

    @property
    def place(self) -> str:
        return protocol.SERVICE_NAME

    def open(self, record: Dict[str, Any]) -> ServiceBuildRun:
        """RunsNotReached when the service did not open the record (module text)."""
        facts = _split(record, BUILD_FACTS, "build_id")
        run = ServiceBuildRun(self.runs.open("build", str(record["build_id"]), *facts))
        self.runs.hand_in()
        return run

    def records(self) -> List[Dict[str, Any]]:
        self.runs.hand_in()
        return [r for r in _newest(self.runs.runs("build", MAX_RUNS), "build_id")
                if r.get("status") != UNKNOWN]   # of these only the log was left when they moved

    def running(self) -> List[Dict[str, Any]]:
        return _running(self.runs, "build", "build_id")

    def _logs(self, limit: int = ALL) -> List[ServiceLog]:
        self.runs.hand_in()
        return [self._log(run) for run in self.runs.runs("build", limit) if run["log_size"]]

    def _log(self, run: Dict[str, Any]) -> ServiceLog:
        from orchestrator.store_service.marker import own_folder
        facts = {name: str(run["facts"].get(name) or "") for name in ("request_id", "model", "target", "format",
                                                                      "quantization")}
        path = (own_folder() or Path()) / "build_logs" / f"{run['id']}.{run['run']}.log"
        return ServiceLog(run["id"], path, int(run["log_size"]),
                          datetime.fromisoformat(run["updated"]).astimezone(timezone.utc),
                          started=str(run["opened"]), run=int(run["run"]), runs=self.runs, **facts)

    def logs(self, leave_out: Collection[str] = ()) -> List[KeptLog]:
        found = [log for log in self._logs() if log.build_id not in leave_out]
        return sorted(found, key=lambda log: (log.changed, log.build_id), reverse=True)

    def logs_of(self, asked: str) -> List[KeptLog]:
        found = [log for log in self._logs() if asked in (log.build_id, log.request_id)]
        return sorted(found, key=lambda log: (log.started, log.build_id))


__all__ = ["RunsNotReached", "ServiceBuildRun", "ServiceBuilds", "ServiceLog", "ServiceRequests", "own_record"]
