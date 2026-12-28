#!/usr/bin/env python3
"""
The jobs' records where the person's records are (records_switch.py): in the person's own folder (Core/job_store.py)
until the records moved into the store service llmcf-store, in the service (entries_client.ServiceJobs) from then on.

A job that runs while the records move has no record there (only ended ones move). It keeps its entry in the own list
until its end, which the own store takes no more: its record is then made in the service, whole.
"""

from pathlib import Path
from typing import Any, Callable, Dict, Optional

from orchestrator.store_service.marker import Where, records_where
from orchestrator.store_service.records_switch import FollowingStore, RecordsMoved, own_change


class FollowingJobs(FollowingStore):
    """The jobs' records (module text): a job stays with the store that took its beginning."""

    def __init__(self, *args: Any, **fields: Any):
        super().__init__(*args, **fields)
        self._began: Dict[str, Any] = {}

    def opened(self, job: Any) -> None:
        """As OwnJobs.opened; runs_client.RunsNotReached when the service opened no record: the job must not start."""
        store, _done = self._changed("opened", job)
        self._began[job.job_id] = store

    def changed(self, job: Any) -> bool:
        """As OwnJobs.changed: whether the ended job's whole outcome is kept."""
        store = self._began.pop(job.job_id, None) if job.finished else self._began.get(job.job_id)
        if store is None:
            return False
        if store is not self._own:
            return bool(store.changed(job))
        try:
            with own_change(self._state_dir, self._where):
                return bool(store.changed(job))
        except RecordsMoved:
            return job.finished and bool(self._store().ended(job))


def person_jobs(state_dir: Any, *, where: Optional[Callable[[], Where]] = None) -> Any:
    """The records of the jobs (Core/job_store.OwnJobs or the service's)."""
    def own() -> Any:
        from orchestrator.Core.job_store import OwnJobs
        return OwnJobs(Path(state_dir) / "jobs")

    def service() -> Any:
        from orchestrator.store_service.entries_client import ServiceJobs
        from orchestrator.store_service.runs_client import ServiceRuns
        return ServiceJobs(ServiceRuns(state_dir))
    return FollowingJobs(own, service, state_dir, ("opened",), where or records_where)


__all__ = ["FollowingJobs", "person_jobs"]
