#!/usr/bin/env python3
"""
The jobs, the fix proposals of AI apps and the benchmark results in the store service, seen from the framework (step (4)
of the account llmcf, docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162, part (4c); the service's side:
run_store.py). Each class answers as the framework's own store does, so its callers work on it unchanged:

- `ServiceJobs`: the record of each job (Core/job_service.py). A job whose record cannot be opened does not start; after
  that it never waits for the service (runs_client.ServiceRun). An ended job is read back whole; one whose program was
  gone before its end is a failed one that says so.
- `ServiceProposals`: the methods of client_proposals.ClientProposalStore. A proposal waits up to
  client.RESTART_WAIT_SECONDS for the service and then raises RunsNotReached; the build it was made
  for still holds it. The service keeps at most MAX_PER_REQUEST per build request and drops no old one.
- `ServiceBenchmarks`: the results measured on this computer (runtime/bench.py) and on a board
  (runtime/device/tested.py). A result took minutes to measure: while the service does not answer it waits in the
  person's state folder (waiting.WaitingBenchmarks) and is handed in later, marked as late.

The framework uses them once the person's records moved into the service (records_switch.py, jobs_switch.py).
"""

import secrets
import threading
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.store_service import client, protocol
from orchestrator.store_service.marker import own_folder
from orchestrator.store_service.run_limits import ALL, E_LIMIT, MAX_FIELDS, MAX_RUNS, RUNS_FILE, max_state
from orchestrator.store_service.runs_client import RunsNotReached, ServiceRun, ServiceRuns, fitting
from orchestrator.utils.said import said_of, say

GONE = "The program that ran this job ended before the job did."
_FIXED = ("kind", "owner", "created")   # a job's facts; the rest of its outcome is its state


def job_record(job: Any) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """(facts, state) of a job as the service keeps them."""
    from orchestrator.Core.job_model import outcome_of
    outcome = outcome_of(job)
    state = {key: value for key, value in outcome.items() if key not in (*_FIXED, "job_id", "state")}
    return {key: outcome[key] for key in _FIXED}, {"status": outcome["state"], **state}


class ServiceJobs:
    """The jobs' records in the service (module text)."""

    def __init__(self, runs: ServiceRuns):
        self.runs = runs
        self._open: Dict[str, ServiceRun] = {}
        self._lock = threading.Lock()

    def opened(self, job: Any) -> None:
        """Opens the record of a job that begins (RunsNotReached: it must not start)."""
        facts, state = job_record(job)
        run = self.runs.open("job", job.job_id, facts, state)
        with self._lock:
            self._open[job.job_id] = run

    def changed(self, job: Any) -> bool:
        """The job's new state, or its end; never waits for the service. Whether its whole outcome is kept (at the
        service or on the disk until the service takes it)."""
        with self._lock:
            run = self._open.pop(job.job_id, None) if job.finished else self._open.get(job.job_id)
        if run is None:
            return False
        state = job_record(job)[1]
        if not job.finished:
            run.update(state)
            return False
        run.end(state)
        return "left_out" not in fitting(state, max_state("job"))

    def ended(self, job: Any) -> bool:
        """The record of a job that began before the records moved and ended after: opened and ended at once. As
        changed; RunsNotReached."""
        facts, state = job_record(job)
        run = self.runs.open("job", job.job_id, facts, {**state, "status": "running"})
        with self._lock:
            self._open[job.job_id] = run
        return self.changed(job)

    @staticmethod
    def _outcome(record: Dict[str, Any]) -> Dict[str, Any]:
        state = dict(record["state"])
        outcome = {**state, **record["facts"], "job_id": record["id"], "state": state.pop("status")}
        if outcome["state"] == "interrupted":
            outcome.update(state="failed", error={"code": "failed", "message": GONE})
        return outcome

    def read(self, job_id: str) -> Optional[Any]:
        """The ended job (job_service.Job), whole; None when it has no record or did not end."""
        from orchestrator.Core.job_model import JOB_ID_RE, job_from_outcome
        if not JOB_ID_RE.fullmatch(str(job_id or "")):
            return None
        record = self.runs.run("job", job_id)
        if record is not None and not record["ended"] and self.runs.hand_in():   # its end waited on the disk
            record = self.runs.run("job", job_id)
        return job_from_outcome(self._outcome(record), job_id) if record is not None and record["ended"] else None

    def summaries(self, limit: int = MAX_RUNS) -> List[Dict[str, Any]]:
        """The newest jobs of every process, as Job.summary makes them: no result and no session id."""
        from orchestrator.Core.job_model import BUILD_JOB_KINDS, owner_actor
        self.runs.hand_in()
        found = []
        for record in self.runs.runs("job", limit):
            outcome = self._outcome(record)
            summary = {"job_id": record["id"], "kind": outcome["kind"], "owner": owner_actor(outcome["owner"]),
                       "state": outcome["state"], "created": outcome["created"], "updated": outcome.get("updated"),
                       "error": (outcome.get("error") or {}).get("code")}
            if outcome["kind"] in BUILD_JOB_KINDS and outcome.get("end_reason"):
                summary["end_reason"] = outcome["end_reason"]
            found.append(summary)
        return found

    def records(self) -> List[Any]:
        """Every ended job's record (job_model.JobRecord), newest first: what the person may delete."""
        from orchestrator.Core.job_model import JobRecord
        self.runs.hand_in()
        found = []
        for record in self.runs.runs("job", ALL):
            if record["ended"]:
                outcome, run = self._outcome(record), int(record["run"])
                place = (own_folder() or Path()) / RUNS_FILE / f"{record['id']}.{run}"
                found.append(JobRecord(record["id"], str(outcome["kind"]), outcome["state"], str(record["ended"]),
                                       int(record["size"]), place, None, run))
        return found


class ServiceProposals:
    """The fix proposals of AI apps in the service (module text)."""

    def __init__(self, runs: ServiceRuns):
        self.runs = runs

    def add(self, proposal: Any) -> Any:
        """As ClientProposalStore.add: the kept proposal, or ProposalLimit."""
        from orchestrator.Core.client_proposals import ProposalLimit
        proposal = replace(proposal, created=proposal.created or _utc())
        try:
            self.runs.add("proposal", proposal.proposal_id, asdict(proposal))
        except client.StoreRefused as e:
            if e.code == E_LIMIT:
                raise ProposalLimit(said_of(e)) from None
            raise RunsNotReached(say("storesvc.proposal_unkept", service=protocol.SERVICE_NAME,
                                     why=said_of(e))) from None
        return proposal

    def list(self, request_id: Optional[str] = None) -> List[Any]:
        """As ClientProposalStore.list: oldest first; without `request_id` the newest MAX_RUNS."""
        from orchestrator.Core.client_proposals import proposal_from
        found = [proposal_from(record["facts"]) for record in self.runs.runs("proposal", about=request_id)]
        return [proposal for proposal in reversed(found) if proposal is not None]

    def count(self, request_id: str) -> int:
        return len(self.list(request_id))


class ServiceBenchmarks:
    """The benchmark results in the service (module text)."""

    def __init__(self, state_dir: Any, runs: ServiceRuns):
        from orchestrator.store_service.waiting import WaitingBenchmarks
        self.runs = runs
        self.waiting = WaitingBenchmarks(state_dir)

    def keep(self, result: Dict[str, Any], *, source: str = "computer", run_id: str = "") -> bool:
        """Keeps one result (`source`: computer or board); whether the service has it. False: it waits on the disk,
        or could not be kept there either (logged)."""
        run_id = run_id or str(result.get("run_id") or "") or f"bench_{secrets.token_hex(6)}"
        facts = fitting({**result, "run_id": run_id, "source": source}, MAX_FIELDS)
        self.hand_in()
        try:
            self.runs.add("benchmark", run_id, facts, wait=False)
            return True
        except (RunsNotReached, client.StoreRefused):
            self.waiting.keep({"id": run_id, "facts": facts, "reported_at": _utc()})
            return False

    def hand_in(self) -> Any:
        """Hands the kept results in, oldest first (waiting.HandedIn); never raises for the service."""
        from orchestrator.store_service.waiting import HandedIn
        if not self.waiting.count():
            return HandedIn()
        return self.waiting.hand_in(self._late, stop=(RunsNotReached,), aside=(_RefusedForGood, KeyError, TypeError))

    def _late(self, fields: Dict[str, Any]) -> None:
        try:
            self.runs.add("benchmark", fields["id"], fields["facts"], reported_at=fields["reported_at"], wait=False)
        except client.StoreRefused as e:
            raise _RefusedForGood(said_of(e)) from None

    def latest(self, limit: int = 5, source: str = "computer") -> List[Dict[str, Any]]:
        """As BenchRunner.latest: the newest results of one source, newest first."""
        return [record["facts"] for record in self.runs.runs("benchmark", limit, about=source)]

    def run_record(self, run_id: str) -> Optional[Dict[str, Any]]:
        """As BenchRunner.run_record: one result, or None."""
        record = self.runs.run("benchmark", str(run_id))
        return record["facts"] if record is not None else None


class _RefusedForGood(Exception):
    """The service refuses this result (its fields)."""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


__all__ = ["ServiceBenchmarks", "ServiceJobs", "ServiceProposals", "job_record"]
