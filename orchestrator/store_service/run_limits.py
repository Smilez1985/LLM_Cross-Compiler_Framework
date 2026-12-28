#!/usr/bin/env python3
"""
What the store service llmcf-store takes of the records of runs (run_store.py), for the service and for its clients in
the framework: a module of its own, so a client imports nothing of the service.
"""

UNKNOWN = "unknown"  # the end of a moved build of which only the log was left
E_LIMIT = "limit"  # a build request has all the proposals it may have
MAX_FIELDS = 32 * 1024  # bytes of `facts` or `state` as JSON
MAX_JOB_STATE = 512 * 1024  # a job's state holds its result (a tool's answer, at most 256 KiB)
MAX_LOG_PART = 128 * 1024  # bytes of one part of a log
MAX_RUNS = 200
ALL = 1_000_000  # more runs than there are: a client that wants every one
RUNS_FILE = "runs.sqlite"  # the records, in the person's folder at the service


def max_state(kind: str) -> int:
    """The most bytes the state of a run of this kind may have."""
    return MAX_JOB_STATE if kind == "job" else MAX_FIELDS


__all__ = ["ALL", "E_LIMIT", "MAX_FIELDS", "MAX_JOB_STATE", "MAX_LOG_PART", "MAX_RUNS", "RUNS_FILE", "UNKNOWN",
           "max_state"]
