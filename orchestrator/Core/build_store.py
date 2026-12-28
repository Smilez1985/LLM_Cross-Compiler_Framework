#!/usr/bin/env python3
"""
The person's own store of build records with their logs: the records in the cache folder (build_records.py) and the
full logs in the per-user folder (build_logs.py). It is used until the person's records moved into the store service
llmcf-store; store_service/build_client.py has the same methods for the records there, and
store_service/records_switch.py (person_builds) picks the one in use.

`open` begins the record of a build and gives its run: `log` takes the lines (`append`, `finish`), `save` the build's
state while it runs and `end` its last one. A record or a line that cannot be written here never stops a build.
"""

from pathlib import Path
from typing import Any, Collection, Dict, List, Optional

from orchestrator.Core import build_logs, build_records
from orchestrator.utils.logging import get_logger

_log = get_logger("BuildStore")


class OwnBuildRun:
    """The record and the log of one build, written by the program that runs it."""

    def __init__(self, folder: Path, logs: Optional[Path], record: Dict[str, Any]):
        self._folder = folder
        self.log = build_logs.BuildLog(logs, record) if logs is not None else None

    def save(self, record: Dict[str, Any]) -> None:
        try:
            build_records.write_record(self._folder, record)
        except (OSError, TypeError, ValueError) as e:
            _log.debug(f"Build record of {record.get('build_id')} not written: {e}")

    end = save


class OwnBuilds:
    """The build records and logs of this person's account (module text). `state_dir`: the per-user folder of the
    logs, None: no log is kept; `cache_dir`: the cache folder of the records."""

    def __init__(self, state_dir: Any, cache_dir: Any):
        self.folder = build_records.records_dir(Path(cache_dir))
        self.logs_folder = Path(state_dir) / build_logs.LOGS_FOLDER if state_dir else None

    @property
    def place(self) -> str:
        """Where the records are, as the person reads it."""
        return str(self.folder)

    def open(self, record: Dict[str, Any]) -> OwnBuildRun:
        run = OwnBuildRun(self.folder, self.logs_folder, record)
        run.save(record)
        try:
            build_records.prune(self.folder)
        except OSError as e:
            _log.debug(f"Old build records not pruned: {e}")
        return run

    def records(self) -> List[Dict[str, Any]]:
        """The newest builds, newest first (build_records.read_records)."""
        return build_records.read_records(self.folder)

    def running(self) -> List[Dict[str, Any]]:
        """The builds that run now, in whichever framework process."""
        return [r for r in self.records() if r.get("status") not in (*build_records.FINISHED, "interrupted")]

    def logs(self, leave_out: Collection[str] = ()) -> List[build_logs.KeptLog]:
        """Every kept log, the one written last first, without the builds `leave_out`."""
        return build_logs.kept_logs(self.logs_folder, leave_out)

    def logs_of(self, asked: str) -> List[build_logs.KeptLog]:
        """The logs of a request (each attempt, the oldest first) or of one build id."""
        return build_logs.logs_of(self.logs_folder, asked, self.records())


__all__ = ["OwnBuildRun", "OwnBuilds"]
