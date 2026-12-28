#!/usr/bin/env python3
"""
The records of the jobs (Core/job_service.py) in the person's own folder, until they moved into the store service
llmcf-store (store_service/jobs_switch.py; there ServiceJobs of entries_client.py keeps them): a summary of each job
(never its result) for the job list of the GUI and the CLI, of which the newest KEEP_SUMMARIES stay, and the whole
outcome of each ended job, which stays until the person deletes it (Core/job_records.py). Files are private to the
person and replaced in one step.
"""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.Core.job_model import JOB_ID_RE, TERMINAL_STATES, Job, JobRecord, job_from_outcome, outcome_of
from orchestrator.utils.logging import get_logger

KEEP_SUMMARIES = 200
OUTCOMES = "outcomes"
# A summary's temporary file older than this was left by a process that died between writing and renaming it.
TMP_STALE_SECONDS = 600

logger = get_logger("JobService")


class OwnJobs:
    """The records in the person's folder (module text)."""

    def __init__(self, folder: Any, keep: int = KEEP_SUMMARIES):
        self.folder, self.keep = Path(folder), keep

    def opened(self, job: Job) -> None:
        """The first entry of a job that begins; a disk that refuses never stops one."""
        self._summary(job)

    @staticmethod
    def _put(path: Path, job: Job, text: str) -> None:
        """Writes a private file in one step."""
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

    def _summary(self, job: Job) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._put(self.folder / f"{job.job_id}.json", job, json.dumps(job.summary()))
            self._prune()
        except OSError as e:
            logger.warning(f"Could not keep the summary of job {job.job_id}: {e}")

    def changed(self, job: Job) -> bool:
        """The job's new state: its entry in the job list and, at its end, its whole outcome. Whether that is kept: a
        result that is no JSON, or a disk that refuses, keeps the job in memory instead."""
        self._summary(job)
        if not job.finished:
            return False
        path = self.folder / OUTCOMES / f"{job.job_id}.json"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(path.parent, 0o700)
            self._put(path, job, json.dumps(outcome_of(job)))
        except (OSError, TypeError, ValueError) as e:
            logger.warning(f"Could not keep the outcome of job {job.job_id}; it stays in memory: "
                           f"{e.__class__.__name__}")
            return False
        return True

    def read(self, job_id: str) -> Optional[Job]:
        """The ended job read back from its outcome record (None when there is none or it cannot be read)."""
        if not JOB_ID_RE.fullmatch(str(job_id or "")):
            return None
        try:
            data = json.loads((self.folder / OUTCOMES / f"{job_id}.json").read_text(encoding="utf-8"))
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
        found = []
        for path in sorted(self.folder.glob("job_*.json"), key=self._mtime, reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and JOB_ID_RE.fullmatch(str(data.get("job_id", ""))):
                found.append(data)
        return found

    def records(self) -> List[JobRecord]:
        """Every ended job's record on disk, newest first. A job that runs again by its summary is never listed."""
        found: List[JobRecord] = []
        for path in (self.folder / OUTCOMES).glob("job_*.json"):
            job_id = path.stem
            if not JOB_ID_RE.fullmatch(job_id):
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


__all__ = ["KEEP_SUMMARIES", "OUTCOMES", "OwnJobs", "TMP_STALE_SECONDS"]
