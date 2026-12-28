#!/usr/bin/env python3
"""
A job and what its record holds (Core/job_service.py runs the jobs): the job itself, its whole outcome as it is written
down and read back, and the entry of an ended job's record. Shared by the two places that keep the records: the
person's own folder (Core/job_store.py) and the store service (store_service/entries_client.py).
"""

import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, get_args

from orchestrator.schemas.job_kinds import JobKind, JobState
from orchestrator.utils.logging import PerfSpan

# The kinds and states of a job, as the job tools' schemas name them (schemas/job_kinds.py: the one source).
JOB_KINDS: Tuple[JobKind, ...] = get_args(JobKind)
JOB_STATES: Tuple[JobState, ...] = get_args(JobState)
TERMINAL_STATES = frozenset({"done", "failed", "cancelled", "expired"})
# Job kinds that are builds: they end with an end reason of the build vocabulary (Core/build_end.py), like a model build
BUILD_JOB_KINDS = ("runtime_build",)
JOB_ID_RE = re.compile(r"^job_[a-z0-9]{16}$")


@dataclass(frozen=True)
class JobRecord:
    """The record of an ended job on disk: its outcome file (what get_job_status reads back) and its summary (the job
    list's entry, when it is still kept), with their size together."""
    job_id: str
    kind: str
    state: str
    ended: str          # ISO time of its last change (its end)
    size_bytes: int
    path: Path          # outcomes/<job id>.json; in the store service only its name there
    summary: Optional[Path]
    run: int = 0        # which of the service's runs it is; 0: a file of the person's own

    def age_days(self, now: Optional[datetime] = None) -> float:
        """Days since the job ended (0 when its time cannot be read)."""
        try:
            ended = datetime.fromisoformat(self.ended)
        except ValueError:
            return 0.0
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
        return max(0.0, ((now or datetime.now(timezone.utc)) - ended).total_seconds() / 86400.0)


def owner_actor(owner: str) -> str:
    """The caller class of an owner key (`mcp#<session>` -> `mcp`), the only part ever shown."""
    return (owner or "").split("#", 1)[0]


@dataclass
class Job:
    job_id: str
    kind: JobKind
    owner: str
    state: JobState
    created: str
    updated: str
    done: Optional[float] = None
    total: Optional[float] = None
    message: str = ""
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None   # code, message, next; notes (a list) for an approved call
    note: str = ""
    # How a build job ended (Core/build_end.py END_REASONS; for the kinds in BUILD_JOB_KINDS), None while it runs
    end_reason: Optional[str] = None
    version: int = 0
    cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    on_cancel: Optional[Callable[[], None]] = field(default=None, repr=False)
    _waiters: List[Callable[[], None]] = field(default_factory=list, repr=False)
    # the job's duration from its creation to its end in the framework's log (DESIGN round 143); None for a job read
    # back from disk, whose start this process did not see, and once its end is written
    span: Optional[PerfSpan] = field(default=None, repr=False, compare=False)
    # when the job ended (time.monotonic(); None while it runs) and whether its whole outcome is on disk: only then is
    # its object let go from memory, HOLD_SECONDS after its end
    ended_at: Optional[float] = field(default=None, repr=False, compare=False)
    stored: bool = field(default=False, repr=False, compare=False)

    @property
    def finished(self) -> bool:
        return self.state in TERMINAL_STATES

    def summary(self) -> Dict[str, Any]:
        """What is persisted and shown in lists: no result, no session id; a build job's end reason."""
        summary = {"job_id": self.job_id, "kind": self.kind, "owner": owner_actor(self.owner), "state": self.state,
                   "created": self.created, "updated": self.updated,
                   "error": (self.error or {}).get("code")}
        if self.kind in BUILD_JOB_KINDS and self.end_reason:
            summary["end_reason"] = self.end_reason
        return summary


def outcome_of(job: Job) -> Dict[str, Any]:
    """A job's whole outcome as its record keeps it: what get_job_status needs to answer the same again."""
    return {"job_id": job.job_id, "kind": job.kind, "owner": job.owner, "state": job.state, "created": job.created,
            "updated": job.updated, "done": job.done, "total": job.total, "message": job.message, "result": job.result,
            "error": job.error, "note": job.note, "end_reason": job.end_reason, "version": job.version}


def job_from_outcome(data: Any, job_id: str) -> Optional[Job]:
    """The ended job of a record outcome_of made; None when it is not one of `job_id`."""
    if not isinstance(data, dict) or data.get("job_id") != job_id or data.get("state") not in TERMINAL_STATES \
            or data.get("kind") not in JOB_KINDS:
        return None
    job = Job(job_id, data["kind"], str(data.get("owner") or ""), data["state"], str(data.get("created") or ""),
              str(data.get("updated") or ""), done=data.get("done"), total=data.get("total"),
              message=str(data.get("message") or ""), result=data.get("result"), error=data.get("error"),
              note=str(data.get("note") or ""), end_reason=data.get("end_reason"),
              version=int(data.get("version") or 0), stored=True)
    if job.state == "cancelled":
        job.cancel_event.set()
    return job


__all__ = ["BUILD_JOB_KINDS", "JOB_ID_RE", "JOB_KINDS", "JOB_STATES", "Job", "JobRecord", "TERMINAL_STATES",
           "job_from_outcome", "outcome_of", "owner_actor"]
