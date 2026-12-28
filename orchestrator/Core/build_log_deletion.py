#!/usr/bin/env python3
"""
The person deletes kept build logs (Core/build_logs.py; DESIGN decision round 162: a build's full log stays until the
person removes it): `llm-cli build logs delete` and Build > Build History... > Logs..., by build id, older than N days
or all of them, never the log of a build that still runs. The list the person accepted is deleted by the rule of
deletion and the trash (Core/deletion.py): checked again first, audited before anything goes. The build's record, its
output and its request stay. A log in the store service llmcf-store goes for good, together with that build's record
there: only the service removes it, which checks the list and writes it to the audit log first.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set

from orchestrator.Core.build_logs import KeptLog
from orchestrator.Core.deletion import DeletionResult, plan_of, require_person, require_same, same_items
from orchestrator.Core.service_deletion import delete_runs
from orchestrator.store_service.builds_switch import builds_of
from orchestrator.tools.spec import DeletionItem, DeletionPlan
from orchestrator.utils.actors import is_person


class UnknownBuildLog(ValueError):
    """An id that is no kept log of an ended build."""


def running_builds(config: Any, resolve: Callable[[Any], Any]) -> Set[str]:
    """The build ids that still run, in whichever framework process (their build records)."""
    return {str(r["build_id"]) for r in builds_of(config, resolve(config.get("cache_dir", "cache"))).running()}


def ended_logs(config: Any, resolve: Callable[[Any], Any]) -> List[KeptLog]:
    """The logs of ended builds, the newest first: what the person may delete. runs_client.RunsNotReached when they
    are in the store service and it does not answer."""
    builds = builds_of(config, resolve(config.get("cache_dir", "cache")))
    return builds.logs(running_builds(config, resolve))


def _in_service(log: KeptLog) -> bool:
    from orchestrator.store_service.build_client import ServiceLog
    return isinstance(log, ServiceLog)


def deletion_plan(config: Any, resolve: Callable[[Any], Any], build_ids: Iterable[str] = (),
                  older_than_days: Optional[float] = None, now: Optional[datetime] = None) -> Optional[DeletionPlan]:
    """The deletion list of the picked logs: the ids named, else all, of those the ones last written more than
    `older_than_days` ago. None when there is none; UnknownBuildLog for an id without a log of an ended build."""
    logs = ended_logs(config, resolve)
    wanted = list(dict.fromkeys(str(i) for i in build_ids))
    if wanted:
        known: Dict[str, List[KeptLog]] = {}
        for log in logs:   # a build continued in the store service has a log for each of its runs
            known.setdefault(log.build_id, []).append(log)
        missing = [i for i in wanted if i not in known]
        if missing:
            raise UnknownBuildLog(f"No log of an ended build is kept for: {', '.join(missing)}.")
        logs = [log for i in wanted for log in known[i]]
    if older_than_days is not None:
        limit = (now or datetime.now(timezone.utc)) - timedelta(days=older_than_days)
        logs = [log for log in logs if log.changed < limit]
    items = [DeletionItem(kind="build_log", speaking_name=f"Build log {log.build_id}"[:200], full_path=str(log.path),
                          file_name=log.path.name, size_bytes=log.size_bytes,
                          what=f"the full log of a build last written on {log.changed:%Y-%m-%d %H:%M} UTC; "
                               + ("its record in the store service goes with it, its files stay" if _in_service(log)
                                  else "the build's record and its files stay"))
             for log in logs]
    kept_there = any(_in_service(log) for log in logs)   # all or none: the store service has no trash for them
    return plan_of(items, ("permanent",) if kept_there else ("trash", "permanent")) if items else None


def delete(config: Any, resolve: Callable[[Any], Any], accepted: Any, trash: Any = None,
           audit: Any = None) -> DeletionResult:
    """Deletes exactly the logs the person accepted, into the trash or for good. Only the person; the list is checked
    again first (the log of a build that runs again is no longer on it); audited before anything goes."""
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError("Only the person deletes build logs, in the GUI or at a terminal.")
    require_same(accepted, same_items(deletion_plan(config, resolve), accepted.plan), "the list of build logs")
    in_service = {str(log.path): log for log in ended_logs(config, resolve) if _in_service(log)}
    if in_service:
        logs: List[Any] = [in_service[i.full_path] for i in accepted.plan.items]
        return delete_runs(accepted, logs[0].runs, [("build", log.build_id, log.run) for log in logs])
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError("The trash is not available; nothing was deleted.")
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError("The audit log is not available, so nothing was deleted.")
    names = [i.speaking_name for i in accepted.plan.items]
    try:
        audit.record(accepted.actor, "build_logs", "framework", "person", "started", approved=True,
                     arguments={"entries": names, "bytes": accepted.plan.total_bytes, "mode": accepted.mode},
                     detail=f"{len(names)} build logs "
                            + ("moved to the trash" if accepted.mode == "trash" else "deleted for good"),
                     extra=accepted.audit_extra())
    except Exception:  # noqa: BLE001 - the reason could name a host path
        raise RuntimeError("The audit log cannot record the deletion; nothing was deleted.") from None
    result = DeletionResult()
    for item in accepted.plan.items:
        path = Path(item.full_path)
        try:
            if accepted.mode == "trash":
                entry = trash.move("build_log", path, path.parent, "build_logs", item.speaking_name, accepted,
                                   accepted.actor)
                result.trash_ids.append(entry.id)
            else:
                path.unlink()
                result.freed_bytes += item.size_bytes
        except Exception as e:  # noqa: BLE001 - kept and reported
            result.failed.append((item.speaking_name, type(e).__name__ if isinstance(e, OSError) else str(e)))
            continue
        result.done.append(item.speaking_name)
    return result


__all__ = ["UnknownBuildLog", "delete", "deletion_plan", "ended_logs", "running_builds"]
