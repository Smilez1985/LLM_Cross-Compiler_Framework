#!/usr/bin/env python3
"""
The person's way through the move of their records into the store service llmcf-store, part (4e-3) of step 4 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 162). The twin of vault_move_flow.py and
move_flow.py, whose deletion and whose record of the person's no it uses. What the move's window in the GUI and
`llm-cli logs move` show and do, without a window of its own:

- `offer`: whether the move is offered here (the records did not move, the service is set up and answers, no build
  runs) and what moves: the build requests, the builds with their logs, the jobs, the fix proposals of AI apps, the
  benchmark results, the audit log and framework.log;
- `run_move`: the move itself (records_move_client.ServiceRecordsMove). Every program of the person that runs
  meanwhile follows it (records_switch.py);
- `due_at_start` and `decline_at_start`: the move begins by itself at the start of the GUI or the first `llm-cli`
  command at a terminal until the person answers no; that no is kept apart from the other moves' (START_RECORD in the
  person's state folder). A move that began and failed is no answer, nor is a build that holds it back;
- `old_copy_plan` and `delete_old_copy`: the deletion plan of the old copy, offered only after the move: to the trash
  or for good as the person chooses, audited first (in the service), nothing without the person's yes. A record the
  service did not take is only there, and the plan says so. The locks stay (they hold nothing), as do audit logs put
  aside earlier and gui.log, which did not move.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional, Sequence, Tuple

from orchestrator.store_service import move_flow
from orchestrator.store_service.marker import OWN, RECORDS_NOT_MOVED, SERVICE, records_where
from orchestrator.store_service.move_flow import NoMove, OldCopyDeletion
from orchestrator.store_service.records_move_client import OwnRecords, RecordsMoveFailed, ServiceRecordsMove
from orchestrator.utils.said import joined, say

Progress = Optional[Callable[[str, int, int], None]]

OLD_COPY_NAME = say("listed.list.old_records")
KIND = "framework_records"                 # the trash's kind of the old copy's folders and files
START_RECORD = "records_move_offer.json"   # the person's no to the move begun at start
# The kinds of records as the person reads them; the move's phases are named by them (records_move_client.py).
KINDS = {"request": say("storesvc.kind.request"), "build": say("storesvc.kind.build"), "job": say("storesvc.kind.job"),
         "proposal": say("storesvc.kind.proposal"), "benchmark": say("storesvc.kind.benchmark"),
         "audit": say("storesvc.kind.audit"), "framework": say("storesvc.kind.framework")}


@dataclass(frozen=True)
class RecordsOffer:
    """The move as it is offered: the size of what lies in the person's own folders."""
    own_bytes: int


def phase_text(phase: str, done: int, total: int) -> str:
    """One line of the move's progress for the person: what is handed over and how much of it went."""
    words = say("storesvc.phase.records", what=KINDS.get(phase, say("storesvc.kind.records")))
    if done:
        return say("storesvc.phase.done", what=words, done=done)
    return say("storesvc.phase.running", what=words)


def moved(framework: Any = None) -> bool:
    """Whether the person's records moved into the service (the marker is in their folder there)."""
    return records_where().place == SERVICE


def _cache_dir(framework: Any) -> Path:
    return Path(framework.resolve_path(framework.config.get("cache_dir", "cache")))


def _own(framework: Any) -> OwnRecords:
    """The person's own records, with their audit log as the move reads it."""
    from orchestrator.Core.vault_key import audit_key
    from orchestrator.tools.audit import AuditLog
    from orchestrator.utils.crash_report import framework_log_folder
    config = framework.config
    state_dir = Path(config.user_state_dir)
    audit = AuditLog(state_dir / "audit.db", key=audit_key(framework, state_dir))
    return OwnRecords(state_dir=state_dir, cache_dir=_cache_dir(framework), log_folder=framework_log_folder(config),
                      audit=audit)


def why_not(framework: Any) -> str:
    """Why the move is not offered here ("" when it is)."""
    place = records_where()
    if place.place == SERVICE:
        return say("storesvc.records.done_yours")
    if place.place != OWN:
        return say("storesvc.move.untold_records", why=place.reason)
    if place.reason != RECORDS_NOT_MOVED:
        return say("storesvc.move.stays_records", why=place.reason)
    if not move_flow.service_answers("records.move_state"):
        return say("storesvc.move.silent_records")
    if _own(framework).running():
        return say("storesvc.records.build_still")
    return ""


def offer(framework: Any) -> Optional[RecordsOffer]:
    """The move as it is offered here (module text), or None when it is not (`why_not` says why)."""
    if why_not(framework):
        return None
    return RecordsOffer(own_bytes=sum(item.size_bytes for item in _items(framework)))


def run_move(framework: Any, progress: Progress = None) -> Dict[str, Any]:
    """Moves the person's records into the service (module text); the service's marker {moved_at, counts, refused,
    audit, sha256} with `not_taken`, the records it did not take [{kind, id, reason}]. NoMove when it is not offered
    here, RecordsMoveFailed when it did not happen: the own records are then used as before."""
    reason = why_not(framework)
    if reason:
        raise NoMove(reason)

    def report(frame: Dict[str, Any]) -> None:
        if progress is not None:
            progress(str(frame.get("phase") or ""), int(frame.get("done") or 0), int(frame.get("total") or 0))
    result = ServiceRecordsMove(_own(framework)).run(report)
    return dict(result["marker"] or {}, not_taken=result["refused"])


def moved_count(marker: Dict[str, Any]) -> int:
    """How many entries the service took over, by its marker."""
    counts = marker.get("counts")
    return sum(int(n) for n in counts.values()) if isinstance(counts, dict) else 0


def not_taken_text(marker: Dict[str, Any]) -> str:
    """The records the service did not take, for the person; "" when it took all."""
    refused = marker.get("refused")
    refused = refused if isinstance(refused, dict) else {}
    parts = [say("storesvc.phase.done", what=KINDS.get(kind, kind), done=count)
             for kind, count in refused.items() if count]
    if not parts:
        return ""
    named = "; ".join(f"{entry.get('id')} ({entry.get('reason')})" for entry in (marker.get("not_taken") or [])[:5])
    counted = joined(parts, by="comma")
    return say("storesvc.records.not_taken", counts=counted, named=named) if named else counted


def declined_at_start() -> bool:
    """Whether the person answered no to the records' move begun at start."""
    return move_flow.declined_at_start(START_RECORD)


def decline_at_start() -> None:
    """Keeps the person's no: the records' move is not begun at start again; Help > Framework Log... and
    `llm-cli logs move` still offer it."""
    move_flow.decline_at_start(START_RECORD)


def due_at_start(framework: Any) -> bool:
    """Whether the records' move begins by itself now (the caller checks the terminal)."""
    return move_flow.due(START_RECORD, lambda: why_not(framework))


def _paths(framework: Any) -> List[Tuple[str, Path, str]]:
    """(the kind of record, the folder or file, what it holds) of the old copy, whether it exists or not."""
    from orchestrator.Core.build_logs import LOGS_FOLDER
    from orchestrator.Core.build_records import records_dir
    from orchestrator.Core.client_proposals import FILE_NAME
    from orchestrator.Core.request_store import requests_dir
    from orchestrator.utils.crash_report import framework_log_folder
    from orchestrator.utils.framework_log import log_files
    state_dir = Path(framework.config.user_state_dir)
    log = state_dir / "audit.db"
    found: List[Tuple[str, Path, str]] = [
             ("request", requests_dir(state_dir), say("listed.records.requests")),
             ("build", records_dir(_cache_dir(framework)), say("listed.records.builds")),
             ("build", state_dir / LOGS_FOLDER, say("listed.records.build_logs")),
             ("job", state_dir / "jobs" / "outcomes", say("listed.records.jobs")),
             ("proposal", state_dir / FILE_NAME, say("listed.records.proposals")),
             ("benchmark", state_dir / "benchmarks", say("listed.records.benchmarks")),
             ("audit", log, say("listed.records.audit"))]
    found += [("audit", log.with_name(log.name + end), say("listed.records.audit_part"))
              for end in (".anchor", "-wal", "-shm", "-journal")]
    found += [("framework", path, say("listed.records.framework"))
              for path in log_files(framework_log_folder(framework.config))]
    return found


def _items(framework: Any) -> List[Any]:
    from orchestrator.rag.migration import folder_bytes
    from orchestrator.tools.spec import DeletionItem
    refused = records_where().marker.get("refused")
    refused = refused if isinstance(refused, dict) else {}
    items = []
    for kind, path, what in _paths(framework):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            continue
        text = say("listed.records.before", what=what)
        if refused.get(kind):
            text = say("listed.records.refused", text=text, count=refused[kind])
        items.append(DeletionItem(kind=KIND, speaking_name=say("listed.old_copy", name=path.name), full_path=str(path),
                                  file_name=path.name, what=text,
                                  size_bytes=folder_bytes(path) if path.is_dir() else path.stat().st_size))
    return items


def old_copy_plan(framework: Any, paths: Optional[Sequence[str]] = None):
    """The deletion plan of the old copy of the records (module text): only after the move, None when there is nothing
    to list. `paths` narrows it to those items; a path that is not in it is refused (ValueError)."""
    if not moved(framework):
        return None
    return move_flow.plan_of_items(_items(framework), paths, OLD_COPY_NAME)


def delete_old_copy(framework: Any, accepted: Any, trash: Any = None, audit: Any = None,
                    lock_wait: float = move_flow.LOCK_WAIT) -> OldCopyDeletion:
    """Deletes exactly the items of the old copy the person accepted (move_flow.delete_accepted), while no program
    changes an own store."""
    from orchestrator.store_service.records_switch import WRITERS
    state_dir, cache_dir = Path(framework.config.user_state_dir), _cache_dir(framework)

    @contextmanager
    def hold() -> Generator[None, None, None]:
        from orchestrator.utils.file_lock import LockTimeout, file_lock
        try:
            with file_lock(state_dir / WRITERS, timeout=lock_wait):
                yield
        except LockTimeout:
            raise RuntimeError(say("storesvc.records.in_use")) from None

    def root_of(path: Path) -> Tuple[Path, str]:
        for root, label in ((state_dir, "state"), (cache_dir, "cache")):
            if root in path.parents:
                return root, label
        return path.parent, "logs"   # the log folder the person chose
    return move_flow.delete_accepted(
        accepted, lambda paths: old_copy_plan(framework, paths), hold, name=OLD_COPY_NAME, tool="logs", kind=KIND,
        state_dir=state_dir, trash=trash, audit=audit, root_of=root_of)


__all__ = ["KIND", "KINDS", "NoMove", "OLD_COPY_NAME", "OldCopyDeletion", "RecordsMoveFailed", "RecordsOffer",
           "START_RECORD", "decline_at_start", "declined_at_start", "delete_old_copy", "due_at_start", "moved",
           "moved_count", "not_taken_text", "offer", "old_copy_plan", "phase_text", "run_move", "why_not"]
