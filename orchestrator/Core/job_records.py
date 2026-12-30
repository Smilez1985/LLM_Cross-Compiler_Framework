#!/usr/bin/env python3
"""
The person deletes the records of ended jobs by hand (DESIGN round 145, "alle hybrid": `llm-cli jobs delete`, Help >
Job Records...). The job service lists and picks them (Core/job_service.py records, pick_records: by id, older than N
days or all ended ones, never a running job's record); this module makes the deletion list and deletes exactly the
list the person accepted by the rule of deletion and the trash (Core/deletion.py): into the trash or for good, the
list checked again first, audited before anything goes. Records in the store service llmcf-store go for good only
(Core/service_deletion.py). It sits above the job service, so the job service imports
nothing of the deletion and the tools.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from orchestrator.Core.deletion import DeletionResult, plan_of, require_person, require_same, same_items
from orchestrator.Core.job_service import JobService
from orchestrator.Core.service_deletion import delete_runs
from orchestrator.tools.spec import DeletionItem, DeletionPlan
from orchestrator.utils.actors import is_person
from orchestrator.utils.said import say


def deletion_plan(service: JobService, job_ids: Iterable[str] = (), older_than_days: Optional[float] = None,
                  now: Optional[datetime] = None) -> Optional[DeletionPlan]:
    """The deletion list of the picked records (JobService.pick_records), for the person's window or terminal (None
    when there is none). JobError for an id that is not an ended job's record."""
    records = service.pick_records(job_ids, older_than_days, now)
    items = [DeletionItem(kind="job_record", speaking_name=say("listed.job", job=r.job_id, kind=r.kind, state=r.state),
                          full_path=str(r.path), file_name=r.path.name, size_bytes=r.size_bytes,
                          what=say("listed.job.what", kind=r.kind, state=r.state,
                                   when=r.ended[:16] or say("listed.unknown")))
             for r in records]
    return plan_of(items, ("permanent",) if any(r.run for r in records) else ("trash", "permanent"))


def delete(service: JobService, accepted: Any, trash: Any = None, audit: Any = None) -> DeletionResult:
    """Deletes exactly the records the person accepted: the outcome into the trash or for good, the job list's entry
    with it, and the ended job from memory. Only the person; the list is checked again first (a record whose job runs
    again is no longer on it); the deletion is audited before anything goes."""
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError(say("listed.person.jobs"))
    require_same(accepted, same_items(deletion_plan(service), accepted.plan), say("listed.list.jobs"))
    there = {str(r.path): r for r in service.records() if r.run}
    if there:
        picked = [there[item.full_path] for item in accepted.plan.items]
        store: Any = service.store
        result = delete_runs(accepted, store.runs, [("job", r.job_id, r.run) for r in picked])
        for record, item in zip(picked, accepted.plan.items):
            if item.speaking_name in result.done:
                service.forget_ended(record.job_id)   # no answer from memory for a deleted record
        return result
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError(say("kb.del.no_trash"))
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError(say("kb.del.no_audit"))
    names = [i.speaking_name for i in accepted.plan.items]
    try:
        audit.record(accepted.actor, "job_records", "framework", "person", "started", approved=True,
                     arguments={"entries": names, "bytes": accepted.plan.total_bytes, "mode": accepted.mode},
                     detail=f"{len(names)} job records "
                            + ("moved to the trash" if accepted.mode == "trash" else "deleted for good"),
                     extra=accepted.audit_extra())
    except Exception:  # noqa: BLE001 - the reason could name a host path
        raise RuntimeError(say("kb.del.unrecorded")) from None
    result = DeletionResult()
    folder = service.folder
    if folder is None:   # pragma: no cover - a plan needs the folder
        return result
    for item in accepted.plan.items:
        path = Path(item.full_path)
        job_id = path.stem
        try:
            if accepted.mode == "trash":
                entry = trash.move("job_record", path, folder, "jobs", item.speaking_name, accepted, accepted.actor)
                result.trash_ids.append(entry.id)
            else:
                path.unlink()
                result.freed_bytes += item.size_bytes
            (folder / f"{job_id}.json").unlink(missing_ok=True)   # its entry in the job list
        except Exception as e:  # noqa: BLE001 - kept and reported
            result.failed.append((item.speaking_name, type(e).__name__ if isinstance(e, OSError) else str(e)))
            continue
        service.forget_ended(job_id)   # no answer from memory for a deleted record
        result.done.append(item.speaking_name)
    return result


__all__ = ["delete", "deletion_plan"]
