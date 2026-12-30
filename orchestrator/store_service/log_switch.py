#!/usr/bin/env python3
"""
The framework's log where the person's records are (records_switch.py): framework.log in their log folder
(utils/crash_report.py, utils/framework_log.py) until the records moved into the store service llmcf-store, the log
there (log_client.py) from then on.

`add_framework_log` is what every process calls at its start. A process that runs while the records move follows them:
its handler looks for the move's marker at most every CHECK_SECONDS (one file, the service is never asked while the
program logs) and hands the entries it wrote into the old file after the marker to the service. An entry written in
the moment of the change can be in the log twice; none is missing.

`person_log` reads the log for every reader: `llm-cli logs`, the Framework Log window, Mojo's check and the tool
read_framework_log. While the service does not answer it gives what still waits on this disk and says why.
"""

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional

from orchestrator.store_service import protocol
from orchestrator.store_service.marker import OWN, RECORDS_MARKER, Where, own_folder, records_where
from orchestrator.utils import crash_report, framework_log
from orchestrator.utils.said import said_of

CHECK_SECONDS = 1.0
RECENT = 5000   # entries kept between two looks for the marker; more than a program writes in that time


def _marker_written() -> Optional[float]:
    """When the marker of the move was written; None while there is none, or it cannot be seen."""
    folder = own_folder()
    try:
        return (folder / RECORDS_MARKER).stat().st_mtime if folder is not None else None
    except OSError:
        return None


class FollowingLogHandler(logging.Handler):
    """The root logger's handler of the framework's log (module text). `own`: the handler of framework.log, None when
    the records are in the service already; `service` makes the service's at its first use; `log`: the reader."""

    def __init__(self, own: Optional[logging.Handler], service: Callable[[], logging.Handler], log: "PersonLog",
                 marker: Callable[[], Optional[float]] = _marker_written):
        super().__init__()
        self._own, self._make_service, self._log, self._marker = own, service, log, marker
        self._service: Optional[logging.Handler] = None
        self._recent: Deque[logging.LogRecord] = deque(maxlen=RECENT)
        self._due = 0.0

    @property
    def service(self) -> Optional[Any]:
        """The service's handler, once this process uses it."""
        return self._service

    def read_entries(self, **choice: Any) -> List[Dict[str, Any]]:
        """The log's entries (PersonLog.read), for LoggingManager.export_logs."""
        return self._log.read(**choice).entries

    def setFormatter(self, fmt: Optional[logging.Formatter]) -> None:
        super().setFormatter(fmt)
        for handler in (self._own, self._service):
            if handler is not None:
                handler.setFormatter(fmt)

    def _to_service(self, record: logging.LogRecord) -> None:
        if self._service is None:
            self._service = self._make_service()
            self._service.setFormatter(self.formatter)
        self._service.handle(record)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if self._own is not None and time.monotonic() >= self._due:
                moved = self._marker()
                if moved is not None:
                    self._own.close()
                    self._own = None
                    for earlier in self._recent:
                        if earlier.created >= moved:
                            self._to_service(earlier)
                self._recent.clear()
                self._due = time.monotonic() + CHECK_SECONDS
            if self._own is None:
                self._to_service(record)
                return
            self._recent.append(record)
            self._own.handle(record)
        except Exception:  # noqa: BLE001 - a log that cannot be written never stops the program
            return

    def flush(self) -> None:
        if self._own is not None:
            self._own.flush()

    def close(self) -> None:
        for handler in (self._own, self._service):
            if handler is not None:
                handler.close()
        super().close()


def _state_dir(config: Any) -> Path:
    state = getattr(config, "user_state_dir", None) if config is not None else None
    return Path(state) if isinstance(state, (str, Path)) and str(state) else crash_report.fallback_log_folder().parent


def add_framework_log(config: Any = None, level: int = logging.INFO, *,
                      where: Optional[Callable[[], Where]] = None) -> Optional[logging.Handler]:
    """The framework's log on the root logger, once per process: a second call returns the handler there is. None when
    the folder of framework.log cannot be written: the program starts anyway. `config`: the person's settings."""
    existing = crash_report.framework_log_handler()
    if existing is not None:
        return existing
    own: Optional[logging.Handler] = None
    if (where or records_where)().place == OWN:
        own = crash_report.framework_log_file(crash_report.framework_log_folder(config))
        if own is None:
            return None
    state_dir = _state_dir(config)

    def service() -> logging.Handler:
        from orchestrator.store_service.log_client import ServiceLogHandler
        return ServiceLogHandler(state_dir)
    return crash_report.attach_framework_log(FollowingLogHandler(own, service, person_log(config)), level)


@dataclass(frozen=True)
class LogRead:
    """Entries of the framework's log, oldest first; `problem`: why they are only what waits on this disk."""
    entries: List[Dict[str, Any]] = field(default_factory=list)
    problem: str = ""


class PersonLog:
    """Reads the framework's log wherever it is now (module text). `folder`: the log folder of the person."""

    def __init__(self, folder: Any, state_dir: Any, *, where: Optional[Callable[[], Where]] = None):
        self.folder, self._state_dir = Path(folder), Path(state_dir)
        self._where = where or records_where

    @property
    def place(self) -> str:
        """Where the log is, for the person: the file, or the store service's name."""
        own = self._where().place == OWN
        return str(self.folder / framework_log.FRAMEWORK_LOG) if own else protocol.SERVICE_NAME

    def read(self, *, level: str = "TRACE", since: Optional[datetime] = None, until: Optional[datetime] = None,
             part: str = "", limit: Optional[int] = None) -> LogRead:
        """The entries as framework_log.read_entries filters them."""
        if self._where().place == OWN:
            return LogRead(framework_log.read_entries(self.folder, level=level, since=since, until=until, part=part,
                                                      limit=limit))
        from orchestrator.store_service.log_client import LogNotReached, ServiceLog
        handler = getattr(crash_report.framework_log_handler(), "service", None)
        log = ServiceLog(self._state_dir, handler=handler)
        try:
            return LogRead(log.entries(level=level, since=since, until=until, part=part, limit=limit))
        except LogNotReached as e:
            return LogRead(log.waiting(level=level, since=since, until=until, part=part, limit=limit), said_of(e))


def person_log(config: Any = None) -> PersonLog:
    """The log of the person whose settings `config` holds."""
    return PersonLog(crash_report.framework_log_folder(config), _state_dir(config))


__all__ = ["FollowingLogHandler", "LogRead", "PersonLog", "add_framework_log", "person_log"]
