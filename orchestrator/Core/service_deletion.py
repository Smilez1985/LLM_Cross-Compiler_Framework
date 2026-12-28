#!/usr/bin/env python3
"""
What the person accepted, deleted in the store service llmcf-store (records an AI reads, once they moved there; DESIGN
decision round 162): for good only, for the service has no trash for them, and it checks each run and writes the
deletion to its audit log before anything goes. Used by Core/build_log_deletion.py and Core/job_records.py.
"""

from typing import Any, Sequence, Tuple

from orchestrator.Core.deletion import DeletionResult

DELETE_AT_ONCE = 1000   # runs in one request to the store service


def delete_runs(accepted: Any, runs: Any, wanted: Sequence[Tuple[str, str, int]]) -> DeletionResult:
    """Deletes `wanted` (kind, id, run), one for each item of the accepted plan in its order; `runs`:
    runs_client.ServiceRuns. A part the service refuses or does not answer is reported, never raised."""
    from orchestrator.store_service.client import StoreRefused
    from orchestrator.store_service.runs_client import RunsNotReached
    result = DeletionResult()
    items = list(accepted.plan.items)
    for start in range(0, len(wanted), DELETE_AT_ONCE):
        part = items[start:start + DELETE_AT_ONCE]
        try:
            runs.delete(wanted[start:start + DELETE_AT_ONCE], actor=accepted.actor)
        except (RunsNotReached, StoreRefused) as e:
            result.failed.extend((item.speaking_name, str(e)) for item in part)
            continue
        result.freed_bytes += sum(item.size_bytes for item in part)
        result.done.extend(item.speaking_name for item in part)
    return result


__all__ = ["delete_runs"]
