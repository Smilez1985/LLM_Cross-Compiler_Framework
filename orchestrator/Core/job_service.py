#!/usr/bin/env python3
"""
One handle model for every long operation except builds (design section 5).

A job has a kind, an owner (the caller that started it: actor and session), a state, progress, a result or an error,
and times. Tools that take longer than an inline call may (a crawl, a deploy, a download, a pending approval) return
a job id at once; the client polls with `get_job_status(wait_seconds)` and stops it with `cancel_job`. Waiting holds
no worker thread: an async waiter is woken through its event loop when the job changes. A summary of each job (never
its result) is kept in the per-user folder so the GUI and the CLI can show it.

The records of ended jobs are kept until the person deletes them by hand (DESIGN round 145, "alle hybrid"): records()
lists them with their size and pick_records() picks them by id, older than N days or all ended ones (a running job's
record is never offered); Core/job_records.py deletes them by the rule of deletion and the trash.
"""

import asyncio
import json
import os
import re
import secrets
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, get_args

from orchestrator.schemas.job_kinds import JobKind, JobState
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import PerfSpan, get_logger

# The kinds and states of a job, as the job tools' schemas name them (schemas/job_kinds.py: the one source).
JOB_KINDS: Tuple[JobKind, ...] = get_args(JobKind)
JOB_STATES: Tuple[JobState, ...] = get_args(JobState)
TERMINAL_STATES = frozenset({"done", "failed", "cancelled", "expired"})
# Job kinds that are builds: they end with an end reason of the build vocabulary (Core/build_end.py), like a model build
BUILD_JOB_KINDS = ("runtime_build",)


def job_end_reason(state: str, error: Optional[BaseException] = None) -> Optional[str]:
    """A build job's end reason: done, cancelled, or for a failure the time limit that stopped it (soft_cap, idle: a
    StepTimedOut in the error's chain, or the limit's own sentence in its text, utils/step_limits.stop_kind), else
    failed. None for a state that is no end (expired is an approval's)."""
    if state == "done":
        return "done"
    if state == "cancelled":
        return "cancelled"
    if state != "failed":
        return None
    from orchestrator.Core.build_end import reason_of_timeout
    from orchestrator.utils.step_limits import stop_kind
    return (reason_of_timeout(error) if error is not None else None) or stop_kind(str(error or "")) or "failed"
JOB_ID_RE = re.compile(r"^job_[a-z0-9]{16}$")
MAX_WAIT_SECONDS = 50       # below Codex's 60 s default per tool call
PROGRESS_EVERY = 5.0        # seconds between progress notifications while a client waits
KEEP_SUMMARIES = 200
# Every run cleans up after itself (DESIGN round 144), and only the memory goes, never the data: when a job ends, its
# whole outcome (result, error, note, progress, owner) is written to its record on disk (OUTCOMES, private) at once;
# its object is let go from memory this long after its end (at once when more than KEEP_SUMMARIES finished ones are
# held), and get_job_status then reads the record back: the same answer as before. A job whose outcome could not be
# written stays in memory. The records are kept: only the summaries (the job list) are limited to KEEP_SUMMARIES. A
# record is never removed until it is checked, for each kind of job, that its answers are in the work's own result as
# well (the maintainer's decision, DESIGN round 144).
HOLD_SECONDS = 3600
OUTCOMES = "outcomes"
# A summary's temporary file older than this was left by a process that died between writing and renaming it.
TMP_STALE_SECONDS = 600
# A job result's key for text from outside the framework (a list of strings, e.g. a device's output): get_job_status
# returns it in a field marked as external text, never inside the plain result.
EXTERNAL_KEY = "external_text"

logger = get_logger("JobService")


@dataclass(frozen=True)
class JobRecord:
    """The record of an ended job on disk: its outcome file (what get_job_status reads back) and its summary (the job
    list's entry, when it is still kept), with their size together."""
    job_id: str
    kind: str
    state: str
    ended: str          # ISO time of its last change (its end)
    size_bytes: int
    path: Path          # outcomes/<job id>.json
    summary: Optional[Path]

    def age_days(self, now: Optional[datetime] = None) -> float:
        """Days since the job ended (0 when its time cannot be read)."""
        try:
            ended = datetime.fromisoformat(self.ended)
        except ValueError:
            return 0.0
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
        return max(0.0, ((now or datetime.now(timezone.utc)) - ended).total_seconds() / 86400.0)


class JobError(ValueError):
    """An unknown job, or a change a job does not allow; the message says what to do next."""

    def __init__(self, message: str, code: str = "unknown_id"):
        self.code = code
        super().__init__(message)


class JobRefusal(ValueError):
    """A job's failure as get_job_status shows it (JobService._fail): the framework's own sentence (already cleaned for
    an AI), its reason code, and text from outside the framework that explains it (a device's or a program's own
    words), which is returned marked as external text and never goes into the message."""

    def __init__(self, message: str, code: str = "failed", external_text: Iterable[object] = ()):
        super().__init__(message)
        self.code = code
        self.external_text: List[str] = [str(line) for line in external_text]


class JobCancelled(Exception):
    """Raised inside a job's work when it notices its cancellation."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


class JobHandle:
    """What a job's work function gets: its cancel state and a way to report progress."""

    def __init__(self, service: "JobService", job: Job):
        self._service, self.job = service, job

    @property
    def cancelled(self) -> bool:
        return self.job.cancel_event.is_set()

    def check_cancelled(self) -> None:
        if self.cancelled:
            raise JobCancelled()

    def progress(self, done: Optional[float], total: Optional[float] = None, message: str = "") -> None:
        self._service.update(self.job.job_id, progress=(done, total, message))


class JobService:
    def __init__(self, folder: Optional[Path] = None, keep: int = KEEP_SUMMARIES):
        self.folder = Path(folder) if folder is not None else None
        self.keep = keep
        self._jobs: Dict[str, Job] = {}
        self._clock: Callable[[], float] = time.monotonic
        self._lock = threading.Lock()
        self._changed = threading.Condition(self._lock)
        # Called once when a job ends (done, failed, cancelled, expired), with its summary: the chat feed's producer
        # (Core/activity.py) listens here. A listener that raises is logged and skipped; it never changes the job.
        self._finish_listeners: List[Callable[[Dict[str, Any]], None]] = []

    def add_finish_listener(self, callback: Callable[[Dict[str, Any]], None]) -> Callable[[], None]:
        """Calls `callback(summary)` once for every job that ends from now on, whatever its kind (the summary as it
        is kept: job_id, kind, owner's caller class, state, times, error code; never a result or a session id).
        Returns the function that removes the listener."""
        with self._lock:
            self._finish_listeners.append(callback)

        def remove() -> None:
            with self._lock:
                if callback in self._finish_listeners:
                    self._finish_listeners.remove(callback)
        return remove

    def _finished(self, job: Job) -> None:
        """Tells the finish listeners that `job` ended (called once, outside the lock)."""
        with self._lock:
            listeners, summary = list(self._finish_listeners), job.summary()
        for callback in listeners:
            try:
                callback(dict(summary))
            except Exception as e:  # noqa: BLE001 - a listener never changes how a job ends
                logger.warning(f"A finish listener of job {job.job_id} failed: {redact_secrets(str(e))}")

    # --- creating and changing jobs --------------------------------------------------------------------------

    def create(self, kind: JobKind, owner: str, *, state: JobState = "queued",
               on_cancel: Optional[Callable[[], None]] = None) -> Job:
        if kind not in JOB_KINDS:
            raise ValueError(f"Unknown job kind {kind!r}.")
        if state not in JOB_STATES or state in TERMINAL_STATES:
            raise ValueError(f"A job cannot start in state {state!r}.")
        now = _now()
        job = Job(f"job_{secrets.token_hex(8)}", kind, owner, state, now, now, on_cancel=on_cancel,
                  span=logger.start_perf(f"job {kind}"))
        with self._lock:
            self._let_go_finished()
            self._jobs[job.job_id] = job
        logger.trace(f"job {job.job_id} ({kind}): {state}")
        self._persist(job)
        return job

    def start(self, kind: JobKind, owner: str, work: Callable[[JobHandle], Optional[Dict[str, Any]]], *,
              on_cancel: Optional[Callable[[], None]] = None) -> Job:
        """Runs `work(handle)` in a thread; its returned dict becomes the result. An error that is a ValueError (a
        refusal meant for the user) keeps its message; anything else is reported without details."""
        job = self.create(kind, owner, state="running", on_cancel=on_cancel)

        def run():
            handle = JobHandle(self, job)
            try:
                result = work(handle)
            except JobCancelled:
                if kind in BUILD_JOB_KINDS:
                    job.end_reason = "cancelled"
                self._finish(job.job_id, "cancelled")
                return
            except BaseException as e:
                if kind in BUILD_JOB_KINDS:   # the end reason before the end is announced (the finish listeners)
                    job.end_reason = job_end_reason("failed", e)
                if not isinstance(e, Exception):
                    raise
                self._fail(job, kind, e)
                return
            if handle.cancelled:
                return  # cancelled while the last step ran: its result is not used
            if kind in BUILD_JOB_KINDS:
                job.end_reason = "done"
            self._finish(job.job_id, "done", result=result or {})

        threading.Thread(target=run, name=f"job-{job.job_id}", daemon=True).start()
        return job

    def _fail(self, job: Job, kind: str, e: Exception) -> None:
        """How a job's work that raised ends: a ValueError (a refusal meant for the user) keeps its message; anything
        else is reported without details."""
        if isinstance(e, ValueError):
            # Text from outside the framework that explains a failure (a device's or a program's own words,
            # `external_text` on the error) never goes into the message: get_job_status returns it marked.
            external = getattr(e, "external_text", None)
            extra = ({"result": {EXTERNAL_KEY: [redact_secrets(str(line)) for line in external][-100:]}}
                     if isinstance(external, (list, tuple)) and external else {})
            self._finish(job.job_id, "failed", error={"code": getattr(e, "code", "failed"),
                                                      "message": redact_secrets(str(e))}, **extra)
            return
        # never hand an unexpected exception's text to an AI client
        logger.error(f"Job {job.job_id} ({kind}) failed: {e!r}", exc_info=e)
        self._finish(job.job_id, "failed", error={"code": "failed",
                                                  "message": f"The {kind} job failed (details in the log)."})

    def update(self, job_id: str, *, state: Optional[JobState] = None, progress=None,
               result: Optional[Dict[str, Any]] = None, error: Optional[Dict[str, Any]] = None,
               note: Optional[str] = None) -> Job:
        with self._lock:
            job = self._get(job_id)
            if job.finished:
                return job  # a finished job never changes again (a late result of a cancelled job is dropped)
            persist = ended = False
            span = None
            if state is not None:
                if state not in JOB_STATES:
                    raise ValueError(f"Unknown job state {state!r}.")
                persist = state != job.state
                job.state = state
                ended = state in TERMINAL_STATES
                if ended:   # the span ends once: a finished job never changes again
                    span, job.span = job.span, None
                    job.ended_at = self._clock()
            if progress is not None:
                job.done, job.total, message = progress
                job.message = redact_secrets(str(message or ""))[:500]
            if result is not None:
                job.result = result
            if error is not None:  # text only; `notes` (the call's repairs, of a pending approval) stays a list
                job.error = {k: [redact_secrets(str(n))[:500] for n in v][:20] if k == "notes" and isinstance(v, list)
                             else redact_secrets(str(v))[:2000] for k, v in error.items()}
            if note is not None:
                job.note = note
            self._touch(job)
        if persist:
            logger.trace(f"job {job.job_id} ({job.kind}): {job.state}")
            self._persist(job)
        if ended:   # the whole outcome on disk first; only then may memory let it go
            self._store_outcome(job)
            with self._lock:
                self._let_go_finished()
        if span is not None:
            logger.end_perf(span, failed=job.state != "done")
        if ended:  # every way a job ends passes here: _finish, cancel, and a state set directly (approvals)
            self._finished(job)
        return job

    def _finish(self, job_id: str, state: JobState, **changes) -> Job:
        return self.update(job_id, state=state, **changes)

    def _touch(self, job: Job) -> None:
        """Called with the lock held: a new version, and every waiter woken."""
        job.version += 1
        job.updated = _now()
        waiters, job._waiters = job._waiters, []
        self._changed.notify_all()
        for wake in waiters:
            try:
                wake()
            except Exception:  # the waiter's event loop is gone (client disconnected)
                pass

    def cancel(self, job_id: str, reason: str = "") -> Job:
        """Stops a job: its cancel event is set, its own stop hook runs (crawl stop event, download stop, SSH close,
        approval withdrawal), and it is marked cancelled at once; a result that arrives later is dropped."""
        with self._lock:
            job = self._get(job_id)
            if job.finished:
                return job
            job.cancel_event.set()
            hook = job.on_cancel
            if job.kind in BUILD_JOB_KINDS:
                job.end_reason = "cancelled"
        if hook is not None:
            try:
                hook()
            except Exception as e:
                logger.warning(f"Stopping job {job_id} failed: {e}")
        return self.update(job_id, state="cancelled", note=reason or None)

    def cancel_owned(self, owner: str, reason: str = "") -> List[Job]:
        """Cancels every unfinished job of `owner` (a disconnected client's)."""
        with self._lock:
            mine = [j.job_id for j in self._jobs.values() if j.owner == owner and not j.finished]
        return [self.cancel(job_id, reason) for job_id in mine]

    # --- reading and waiting ---------------------------------------------------------------------------------

    def _let_go_finished(self) -> None:
        """Called with the lock held: lets go from memory of every finished job whose outcome is on disk, HOLD_SECONDS
        after its end, and of the oldest such ones beyond `keep`. Nothing is lost: _get reads the outcome back."""
        now = self._clock()
        done = sorted((j for j in self._jobs.values() if j.finished and j.stored and j.ended_at is not None),
                      key=lambda j: j.ended_at or 0.0)
        over = max(0, len(done) - self.keep)
        for index, job in enumerate(done):
            if index < over or now - (job.ended_at or now) >= HOLD_SECONDS:
                del self._jobs[job.job_id]

    def _get(self, job_id: str) -> Job:
        """Called with the lock held: the job, from memory or, once let go, read back from its outcome on disk."""
        job = self._jobs.get(job_id)
        if job is None:
            job = self._read_outcome(job_id)
        if job is None:
            raise JobError(f"Unknown job '{job_id}'. Job ids come from the tool that started the job; do not guess "
                           "them.")
        return job

    def get(self, job_id: str) -> Job:
        with self._lock:
            return self._get(job_id)

    def owner_of(self, job_id: str) -> Optional[str]:
        with self._lock:
            job = self._jobs.get(job_id) or self._read_outcome(job_id)
            return job.owner if job is not None else None

    def list(self, owner: Optional[str] = None) -> List[Job]:
        with self._lock:
            return [j for j in self._jobs.values() if owner is None or j.owner == owner]

    def wait(self, job_id: str, timeout: float) -> Job:
        """Blocks until the job changes or ends, at most `timeout` seconds (capped at MAX_WAIT_SECONDS). For callers
        in their own thread (Ditto); MCP waits use wait_async."""
        deadline = time.monotonic() + max(0.0, min(float(timeout), MAX_WAIT_SECONDS))
        with self._changed:
            job = self._get(job_id)
            version = job.version
            while not job.finished and job.version == version:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._changed.wait(remaining)
            return job

    async def wait_async(self, job_id: str, timeout: float,
                         report: Optional[Callable[..., Any]] = None) -> Job:
        """Waits on the event loop (no worker thread) until the job changes or ends, at most `timeout` seconds
        (capped at MAX_WAIT_SECONDS), and reports progress every PROGRESS_EVERY seconds through `report` (the MCP
        context's report_progress, which sends nothing without a progress token)."""
        import anyio
        deadline = time.monotonic() + max(0.0, min(float(timeout), MAX_WAIT_SECONDS))
        event = anyio.Event()
        loop = asyncio.get_running_loop()

        def wake():
            loop.call_soon_threadsafe(event.set)

        with self._lock:
            job = self._get(job_id)
            if job.finished:
                return job
            job._waiters.append(wake)
        try:
            while not event.is_set():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                with anyio.move_on_after(min(PROGRESS_EVERY, remaining)):
                    await event.wait()
                if not event.is_set() and report is not None and deadline - time.monotonic() > 0:
                    try:
                        await report(job.done or 0, job.total, f"{job.kind}: {job.state}")
                    except Exception:  # the client may be gone; the wait itself goes on
                        pass
        finally:
            with self._lock:
                if wake in job._waiters:
                    job._waiters.remove(wake)
        return job

    # --- summaries in the per-user folder ----------------------------------------------------------------------

    def _persist(self, job: Job) -> None:
        if self.folder is None:
            return
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.folder, prefix=f".{job.job_id}.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(job.summary(), f)
                os.chmod(tmp, 0o600)
                os.replace(tmp, self.folder / f"{job.job_id}.json")
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            self._prune()
        except OSError as e:
            logger.warning(f"Could not keep the summary of job {job.job_id}: {e}")

    def _outcome_path(self, job_id: str) -> Optional[Path]:
        if self.folder is None or not JOB_ID_RE.fullmatch(str(job_id or "")):
            return None
        return self.folder / OUTCOMES / f"{job_id}.json"

    def _store_outcome(self, job: Job) -> None:
        """Writes the ended job's whole outcome to its record (private, atomic); job.stored says it is there. A result
        that is no JSON, or a disk that refuses, keeps the job in memory instead."""
        path = self._outcome_path(job.job_id)
        if path is None:
            return
        with self._lock:
            record = outcome_of(job)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(path.parent, 0o700)
            text = json.dumps(record)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{job.job_id}.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(text)
                os.chmod(tmp, 0o600)
                os.replace(tmp, path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except (OSError, TypeError, ValueError) as e:
            logger.warning(f"Could not keep the outcome of job {job.job_id}; it stays in memory: "
                           f"{e.__class__.__name__}")
            return
        with self._lock:
            job.stored = True

    def _read_outcome(self, job_id: str) -> Optional[Job]:
        """The ended job read back from its outcome record (None when there is none or it cannot be read)."""
        path = self._outcome_path(job_id)
        if path is None:
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return job_from_outcome(data, job_id)

    @staticmethod
    def _mtime(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:  # removed meanwhile (another process pruned it)
            return 0.0

    def _prune(self) -> None:
        if self.folder is None:
            return
        files = sorted(self.folder.glob("job_*.json"), key=self._mtime, reverse=True)
        for old in files[self.keep:]:   # the job list only: the job's record stays (OUTCOMES, HOLD_SECONDS)
            try:
                old.unlink()
            except OSError:
                pass
        # a temporary file of a process that died between writing and renaming it (never one being written now)
        cutoff = time.time() - TMP_STALE_SECONDS
        for left in [*self.folder.glob(".job_*.tmp"), *self.folder.glob(f"{OUTCOMES}/.job_*.tmp")]:
            if 0.0 < self._mtime(left) < cutoff:
                try:
                    left.unlink()
                except OSError:
                    pass

    def summaries(self) -> List[Dict[str, Any]]:
        """Kept summaries of every process's jobs, newest first (for the GUI and the CLI)."""
        if self.folder is None or not self.folder.is_dir():
            return []
        found = []
        for path in sorted(self.folder.glob("job_*.json"), key=self._mtime, reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and JOB_ID_RE.fullmatch(str(data.get("job_id", ""))):
                found.append(data)
        return found

    # --- the records of ended jobs: kept until the person deletes them (DESIGN round 145) ----------------------------

    def records(self) -> List[JobRecord]:
        """Every ended job's record on disk, newest first. A job that runs (in this process, or by its summary in
        another one) is never listed."""
        if self.folder is None:
            return []
        with self._lock:
            running = {j.job_id for j in self._jobs.values() if not j.finished}
        found: List[JobRecord] = []
        for path in (self.folder / OUTCOMES).glob("job_*.json"):
            job_id = path.stem
            if not JOB_ID_RE.fullmatch(job_id) or job_id in running:
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                size = path.stat().st_size
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or data.get("job_id") != job_id or data.get("state") not in TERMINAL_STATES:
                continue
            summary: Optional[Path] = self.folder / f"{job_id}.json"
            try:
                listed = json.loads(summary.read_text(encoding="utf-8"))
                if isinstance(listed, dict) and listed.get("state") not in TERMINAL_STATES:
                    continue   # its summary says it runs again elsewhere: never offered
                size += summary.stat().st_size
            except (OSError, ValueError):
                summary = None
            found.append(JobRecord(job_id, str(data.get("kind") or ""), str(data["state"]),
                                   str(data.get("updated") or ""), size, path, summary))
        return sorted(found, key=lambda r: (r.ended, r.job_id), reverse=True)

    def pick_records(self, job_ids: Iterable[str] = (), older_than_days: Optional[float] = None,
                     now: Optional[datetime] = None) -> List[JobRecord]:
        """The records to offer: by id (JobError for an id that is not an ended job's record), older than
        `older_than_days`, or all ended ones when neither is given; both given: the named ones that are older."""
        records = self.records()
        ids = [str(i) for i in job_ids]
        if ids:
            known = {r.job_id: r for r in records}
            missing = [i for i in ids if i not in known]
            if missing:
                raise JobError(f"No record of an ended job with the id {missing[0]} (a running job's record is never "
                               "deleted).")
            records = [known[i] for i in dict.fromkeys(ids)]
        if older_than_days is not None:
            if older_than_days < 0:
                raise JobError("The age in days is 0 or more.", code="invalid_value")
            records = [r for r in records if r.age_days(now) > older_than_days]
        return records

    def forget_ended(self, job_id: str) -> None:
        """Lets go of an ended job held in memory (its record was deleted: Core/job_records.delete); a running job
        stays."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None and job.finished:
                del self._jobs[job_id]
