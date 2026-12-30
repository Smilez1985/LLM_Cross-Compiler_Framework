#!/usr/bin/env python3
"""
The framework's log in the store service, seen from the framework (step (4) of the account llmcf, docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 162, part (4d); the service's side: log_store.py).

`ServiceLogHandler` takes the place of framework.log's own handler. An entry is redacted and written at once to a small
private file of this program in the person's state folder (waiting.FOLDER/FOLDER), so a crash loses nothing; a thread
hands the entries in every SEND_SECONDS, an error at once. Logging never waits for the service, and nothing it does can
raise into the program. While the service does not answer it is asked again every RETRY_SECONDS, and at most
spool.MAX_SPOOL bytes wait. At the program's end what is left is sent once more (at most EXIT_SECONDS); what stays, and
what a crash left, the next program hands in, marked as late.

`ServiceLog` reads: `entries` asks the service (LogNotReached when it does not answer), with the filters of
utils/framework_log.read_entries; `waiting` reads what still waits on the disk, which is what helps when the service
itself is the problem. The framework uses both once the person's records moved into the service (log_switch.py).
"""

import json
import logging
import os
import secrets
import stat
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.store_service.log_store import cleaned
from orchestrator.store_service.spool import MAX_LINE_BYTES, LineSpool, set_aside
from orchestrator.utils import framework_log, process_identity
from orchestrator.utils.atomic import read_text, remove_file, write_private
from orchestrator.utils.said import said_of, say

Call = Callable[..., Dict[str, Any]]
FOLDER = "framework_log"              # beside the other waiting entries (waiting.FOLDER)
SEND_SECONDS = 2.0
RETRY_SECONDS = 15.0
CALL_SECONDS = 10.0
EXIT_SECONDS = 2.0


class LogNotReached(RuntimeError):
    """The framework's log in the service could not be read (its reason)."""


class _Refused(Exception):
    """The service refuses these lines for good."""


def waiting_folder(state_dir: Any) -> Path:
    from orchestrator.store_service.waiting import FOLDER as WAITING
    return Path(state_dir) / WAITING / FOLDER


def _missing(count: int) -> str:
    """The entry that says how many were not kept."""
    return json.dumps({"timestamp": datetime.now().isoformat(), "level": "WARNING", "logger_name": "ServiceLog",
                       "message": f"{count} entries were not kept while {protocol.SERVICE_NAME} did not answer."})


def _append(call: Call, source: str, offset: int, text: str, timeout: float, late: bool = False) -> Optional[int]:
    """Hands one part in: the bytes the service has now, None when it does not take it now; _Refused for good."""
    try:
        reply = call("records.log_append", timeout=timeout, source=source, offset=offset, text=text,
                     **({"late": True} if late else {}))
        return int(reply["received"])
    except (StoreUnavailable, ChannelError):
        return None
    except client.StoreRefused as e:
        if e.code == protocol.E_REFUSED:
            raise _Refused(said_of(e)) from None
        return None


def _leave(spool: LineSpool, journal: Path) -> None:
    """Removes a source's files once the service has all of it."""
    spool.remove()
    remove_file(journal)


class ServiceLogHandler(logging.Handler):
    """The root logger's handler that hands the framework's log to the service (module text). `sender`: whether a
    thread sends (the tests send themselves)."""

    def __init__(self, state_dir: Any, *, call: Optional[Call] = None, sender: bool = True):
        super().__init__()
        self.folder = waiting_folder(state_dir)
        self._call: Call = call or client.call
        self._with_sender = sender
        self._ended = False
        self._new_process()

    def _new_process(self) -> None:
        """A source of this process' own: also after a fork, where the parent goes on with its files."""
        self._pid = os.getpid()
        self._source = f"log-{secrets.token_hex(8)}"
        self._spool: Optional[LineSpool] = None
        self._sending = threading.Lock()
        self._pending, self._urgent, self._stop = threading.Event(), threading.Event(), threading.Event()
        self._sender: Optional[threading.Thread] = None

    def _journal(self) -> Path:
        return self.folder / f"{self._source}.json"

    def _ready(self) -> LineSpool:
        """This process' spool, its journal written first and its sender started."""
        if self._pid != os.getpid():
            if self._spool is not None:
                self._spool.close()   # this process' copy of the parent's file
            self._new_process()
        if self._spool is None:
            self.folder.mkdir(mode=stat.S_IRWXU, parents=True, exist_ok=True)
            pid, started = process_identity.this_process()
            write_private(self._journal(), json.dumps({"pid": pid, "process_started": started}))
            self._spool = LineSpool(self.folder, self._source)
        if self._sender is None and self._with_sender:
            sender = threading.Thread(target=self._run, name="framework-log", daemon=True)
            try:
                sender.start()
                self._sender = sender
            except RuntimeError:
                pass   # no thread can start (the interpreter ends): close() or the next program hands it in
        return self._spool

    def emit(self, record: logging.LogRecord) -> None:
        if self._ended or (self._sender is not None and record.thread == self._sender.ident):
            return   # the sender's own words would keep it sending
        try:
            entry = cleaned(json.loads(self.format(record)))
            line = json.dumps(framework_log.shortened(entry, MAX_LINE_BYTES))
            self._ready().add_whole(line, _missing)
        except Exception:  # noqa: BLE001 - a log that cannot be written never stops the program
            return
        if record.levelno >= logging.ERROR:
            self._urgent.set()
        self._pending.set()

    def _run(self) -> None:
        hand_in(self.folder, self._call)
        while not self._stop.is_set():
            self._pending.wait()
            self._urgent.wait(SEND_SECONDS)
            self._urgent.clear()
            self._pending.clear()
            if not self._stop.is_set() and not self.send():
                self._pending.set()
                self._stop.wait(RETRY_SECONDS)

    def send(self, timeout: float = CALL_SECONDS) -> bool:
        """Hands in what waits; whether the service has all of it. Entries can be added meanwhile."""
        if not self._sending.acquire(timeout=timeout):
            return False
        try:
            while True:
                with self._own_lock():
                    spool = self._spool
                    text = spool.part() if spool is not None else ""
                    offset = spool.sent if spool is not None else 0
                if spool is None or not text:
                    return True
                received = _append(self._call, self._source, offset, text, timeout)
                if received is None:
                    return False
                with self._own_lock():
                    spool.took(received)
        except _Refused:
            with self._own_lock():
                self._give_up()
            return False
        except OSError:
            return False
        finally:
            self._sending.release()

    def _give_up(self) -> None:
        """Sets this source aside; the next entry begins a new one."""
        if self._spool is not None:
            self._spool.close()
            set_aside([*(path for _, path in self._spool.files), self._journal()])
            self._spool, self._source = None, f"log-{secrets.token_hex(8)}"

    def _own_lock(self) -> Any:
        assert self.lock is not None   # logging.Handler.createLock
        return self.lock

    def close(self) -> None:
        """The program ends: what waits is sent once more, for at most about EXIT_SECONDS."""
        if not self._ended and self._pid == os.getpid():
            self._ended = True
            self._stop.set()
            self._pending.set()
            self._urgent.set()
            if self._sender is not None and self._sender is not threading.current_thread():
                self._sender.join(EXIT_SECONDS)
            idle = self._sender is None or not self._sender.is_alive()
            sent = idle and self.send(EXIT_SECONDS)
            with self._own_lock():
                try:
                    if self._spool is not None and sent:
                        _leave(self._spool, self._journal())
                    elif self._spool is not None:
                        self._spool.close()
                except OSError:
                    pass   # the next program hands it in again; the service knows what it has
        super().close()


def hand_in(folder: Path, call: Optional[Call] = None) -> int:
    """Hands in what programs that are gone left behind; of how many the service has all now. Only one process at a
    time; never raises for the service or the disk."""
    try:
        if not folder.is_dir() or not any(folder.glob("log-*.json")):
            return 0
        from filelock import FileLock
        from orchestrator.rag.storage_lock import try_lock
        lock = FileLock(str(folder / ".lock"), thread_local=False)
        if not try_lock(lock):
            return 0
    except OSError:
        return 0
    taken = 0
    try:
        for journal in sorted(folder.glob("log-*.json")):
            try:
                if _runs(journal):
                    continue
                if not _hand_in_one(folder, journal, call or client.call):
                    break   # the service does not answer: the rest waits on
                taken += 1
            except FileNotFoundError:
                continue    # its program ended meanwhile and took it along
            except _Refused:
                set_aside([*sorted(folder.glob(f"{journal.stem}.*.lines")), journal])
            except OSError:
                continue
    finally:
        lock.release()
    return taken


def _runs(journal: Path) -> bool:
    """Whether the program of a journal still runs; _Refused for a file that is no journal."""
    try:
        owner = json.loads(read_text(journal))
        return process_identity.is_running(owner["pid"], owner["process_started"])
    except (ValueError, KeyError, TypeError):
        raise _Refused("no journal") from None


def _hand_in_one(folder: Path, journal: Path, call: Call) -> bool:
    spool = LineSpool(folder, journal.stem)
    while text := spool.part():
        received = _append(call, journal.stem, spool.sent, text, CALL_SECONDS, late=True)
        if received is None:
            return False
        if received <= spool.sent:
            raise _Refused("the service took nothing")
        spool.took(received)
    _leave(spool, journal)
    return True


class ServiceLog:
    """Reads the framework's log (module text). `handler`: this process' own, sent first so its newest entries are
    there."""

    def __init__(self, state_dir: Any, *, call: Optional[Call] = None, handler: Optional[ServiceLogHandler] = None):
        self.folder = waiting_folder(state_dir)
        self._call: Call = call or client.call
        self._handler = handler

    def entries(self, *, level: str = "TRACE", since: Optional[datetime] = None, until: Optional[datetime] = None,
                part: str = "", limit: Optional[int] = None) -> List[Dict[str, Any]]:
        if self._handler is not None:
            self._handler.send()
        try:
            reply = self._call("records.log_entries", level=level.upper(), part=part, limit=limit or None,
                               since=since.isoformat() if since else None, until=until.isoformat() if until else None)
        except (StoreUnavailable, ChannelError, client.StoreRefused) as e:
            raise LogNotReached(say("storesvc.log_unreached", service=protocol.SERVICE_NAME, why=said_of(e))) from None
        return list(reply["entries"])

    def waiting(self, *, level: str = "TRACE", since: Optional[datetime] = None, until: Optional[datetime] = None,
                part: str = "", limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """The entries on this disk that may not be in the service yet, of every program."""
        return framework_log.chosen(self._lines(), level=level, since=since, until=until, part=part, limit=limit,
                                    by_time=True)

    def _lines(self) -> Iterator[str]:
        for path in sorted(self.folder.glob("log-*.lines")):
            try:
                yield from read_text(path).split("\n")
            except OSError:
                continue


__all__ = ["LogNotReached", "ServiceLog", "ServiceLogHandler", "hand_in"]
