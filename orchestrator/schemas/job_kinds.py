#!/usr/bin/env python3
"""
The kinds and states of a job, as types.

One place for both, so the job service (Core/job_service.py) checks exactly the values the job tools' schemas
(schemas/jobs.py) name (DESIGN round 140, step 5). It imports nothing but typing: the job service reads it without
loading pydantic, and it stays in the bottom layer the schemas belong to.
"""

from typing import Literal

JobKind = Literal["crawl", "deploy", "package", "probe", "pack_import", "pack_export", "snapshot_restore",
                  "hf_download", "runtime_build", "runtime_start", "benchmark", "approval", "docs_index"]
JobState = Literal["queued", "running", "waiting_for_approval", "done", "failed", "cancelled", "expired"]

__all__ = ["JobKind", "JobState"]
