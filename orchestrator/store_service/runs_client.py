#!/usr/bin/env python3
"""
The records of builds and jobs in the store service, seen from the framework (step (4) of the account llmcf, docs/DESIGN.md,
Secrets, sign-in and accounts; decision round 162, parts (4b-2) and (4c); the service's side: run_store.py). What is
kept whole at once, the fix proposals and the benchmark results, is entries_client.py.

`ServiceRuns.open` opens a run and gives a `ServiceRun`, which its program continues: `log` adds a line of a build's log,
`update` gives the new state, `end` the end. A build never waits for the service while it runs:

- Opening waits up to client.RESTART_WAIT_SECONDS for the service and then raises RunsNotReached: a build whose record
  cannot be opened does not start.
- After that, whatever the service did not take yet lies in the person's state folder (FOLDER, 0700): the log lines,
  redacted before they are written, in small files named by the byte they start at, and one journal file (0600) with the
  ticket, the last state and the end. Lines go out every FLUSH_SECONDS or FLUSH_BYTES; while the service does not answer
  it is asked again every RETRY_SECONDS, and at most MAX_SPOOL bytes wait (further lines are counted, not kept).
- `hand_in` sends what a run left behind whose program ended before the service took everything: its lines and its end,
  marked late, or the end `interrupted` when the program was gone before the build's or job's end. A run the service refuses for
  good is set aside (`.unreadable`), never deleted.

A state that is larger than the service takes (run_store.max_state) goes without its largest fields, named in
`left_out`; the end itself is never lost for it.

Reading (`runs`, `run`, `log_lines`) and the person's `delete` ask the service at once and raise RunsNotReached when it
does not answer. The framework uses this module once the person's records moved into the service (part 4e).
"""

import json
import os
import re
import stat
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from orchestrator.store_service import client, protocol
from orchestrator.store_service.channel import ChannelError, StoreUnavailable
from orchestrator.store_service.run_store import E_LIMIT, MAX_LOG_PART, MAX_RUNS, max_state
from orchestrator.utils import process_identity
from orchestrator.utils.atomic import read_text, remove_file, replace_file, write_private
from orchestrator.utils.helpers import redact_secrets
from orchestrator.utils.logging import get_logger

Call = Callable[..., Dict[str, Any]]
RUNS = "builds"                       # beside the other waiting entries (waiting.FOLDER)
FLUSH_SECONDS = 1.0
FLUSH_BYTES = 64 * 1024
RETRY_SECONDS = 5.0
CALL_SECONDS = 10.0                   # the time limit of one request of a running build
MAX_SPOOL = 16 * 1024 * 1024
ROTATE_BYTES = 1024 * 1024            # a file whose lines were all taken is replaced by a new one from this size
MAX_LINE_BYTES = 60 * 1024
_SPOOL = re.compile(r"\.(\d{20})\.lines$")
_AWAY = (StoreUnavailable, ChannelError)

_log = get_logger("ServiceRuns")


class RunsNotReached(RuntimeError):
    """The records in the service could not be read or written (its reason)."""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def fitting(fields: Dict[str, Any], limit: int) -> Dict[str, Any]:
    """`fields` as plain JSON of clearly less than `limit` bytes: the largest fields are left out until it is, and
    named in `left_out` (`status` stays)."""
    kept = json.loads(json.dumps(fields, ensure_ascii=False, default=str))
    sizes = {key: len(json.dumps(value, ensure_ascii=False).encode("utf-8", "replace")) + len(key) + 4
             for key, value in kept.items()}
    left_out: List[str] = []
    while sum(sizes.values()) > limit - limit // 8 and len(sizes) > 1:   # the service redacts again: room for it
        key = max((k for k in sizes if k != "status"), key=lambda k: sizes[k])
        del kept[key], sizes[key]
        left_out.append(key)
    return {**kept, "left_out": left_out} if left_out else kept


class _Spool:
    """The lines of one run the service did not take yet, in files `<run>.<first byte>.lines`."""

    def __init__(self, folder: Path, name: str):
        self.folder, self.name = folder, name
        found = [(int(m.group(1)), p) for p in folder.glob(f"{name}.*.lines") if (m := _SPOOL.search(p.name))]
        self.files: List[Tuple[int, Path]] = sorted(found)
        self.sent = self.files[0][0] if self.files else 0      # bytes the service took
        self.end = self.files[-1][0] + self.files[-1][1].stat().st_size if self.files else 0
        self._fd: Optional[int] = None
        self._left_out = 0

    @property
    def waiting(self) -> int:
        return self.end - self.sent

    def add(self, line: str) -> None:
        if self.waiting > MAX_SPOOL:
            self._left_out += 1
            return
        if self._left_out:
            count, self._left_out = self._left_out, 0
            self._write(f"[{count} lines were not kept while {protocol.SERVICE_NAME} did not answer]\n".encode())
        for part in redact_secrets(line).split("\n"):
            data = part.encode("utf-8", "replace")
            if len(data) > MAX_LINE_BYTES:
                data = data[:MAX_LINE_BYTES].decode("utf-8", "ignore").encode("utf-8") + b" [... cut ...]"
            self._write(data + b"\n")

    def _write(self, data: bytes) -> None:
        if self._fd is None:
            path = self.folder / f"{self.name}.{self.end:020d}.lines"
            self._fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0),
                               stat.S_IRUSR | stat.S_IWUSR)
            self.files.append((self.end, path))
        view = memoryview(data)
        while view:
            view = view[os.write(self._fd, view):]
        self.end += len(data)

    def part(self) -> str:
        """The next whole lines the service did not take, at most MAX_LOG_PART bytes; "" when there are none."""
        while self.files:
            start, path = self.files[0]
            with open(path, "rb") as f:
                f.seek(self.sent - start)
                data = f.read(MAX_LOG_PART)
            whole = data[:data.rfind(b"\n") + 1]
            if whole:
                return whole.decode("utf-8", "replace")
            if len(self.files) == 1:
                return ""
            self._drop_first()
        return ""

    def took(self, received: int) -> None:
        self.sent = max(self.sent, min(received, self.end))
        if self.sent == self.end and self.files and self.end - self.files[0][0] >= ROTATE_BYTES:
            self.close()
            while self.files:
                self._drop_first()

    def _drop_first(self) -> None:
        start, path = self.files.pop(0)
        self.sent = max(self.sent, self.files[0][0] if self.files else start)
        remove_file(path)   # every line of it was taken

    def close(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            os.close(fd)

    def remove(self) -> None:
        self.close()
        while self.files:
            self._drop_first()


class ServiceRun:
    """One open run (module text). Its methods may be called from several threads and never raise for the service."""

    def __init__(self, folder: Path, call: Call, journal: Dict[str, Any], clock: Callable[[], float]):
        self.kind, self.id, self.run = str(journal["kind"]), str(journal["id"]), int(journal["run"])
        self._call, self._clock = call, clock
        self._journal = journal
        self.path = folder / f"{self.kind}-{self.id}.{self.run}.json"
        self._spool = _Spool(folder, self.path.stem)
        self._lock = threading.RLock()
        self._due = clock() + FLUSH_SECONDS
        self._dirty = False      # a state the service did not take yet
        self._over = False       # everything was taken, or the run was set aside
        self._quiet = False      # the disk failed: said once
        self._away = False       # the service did not answer the last request

    def _named(self) -> Dict[str, Any]:
        return {"kind": self.kind, "id": self.id, "run": self.run, "ticket": self._journal["ticket"]}

    def save(self) -> None:
        write_private(self.path, json.dumps(self._journal, ensure_ascii=False, sort_keys=True))

    def log(self, line: str) -> None:
        """Adds a line of the build's log."""
        with self._lock:
            if self._over or "ended" in self._journal:
                return
            try:
                self._spool.add(line)
            except OSError as e:
                self._disk(e)
                return
            if self._clock() >= self._due or (self._spool.waiting >= FLUSH_BYTES and self.answers()):
                self.flush()

    def update(self, state: Dict[str, Any]) -> None:
        """The run's new state."""
        state = fitting(state, max_state(self.kind))
        with self._lock:
            if self._over or "ended" in self._journal or state == self._journal["state"]:
                return
            self._journal["state"], self._dirty = state, True
            self._save()
            if self.answers():
                self.flush()

    def end(self, state: Dict[str, Any]) -> bool:
        """The run's end; whether the service took it (else it waits on the disk for hand_in)."""
        state = fitting(state, max_state(self.kind))
        with self._lock:
            if self._over or "ended" in self._journal:
                return self._over
            self._journal.update(state=state, ended=_utc())
            self._save()
            try:
                self._spool.close()   # no line follows; Windows lets no other program remove a file that is open here
            except OSError as e:
                self._disk(e)
            return self.flush(late=False)

    def _save(self) -> None:
        try:
            self.save()
        except OSError as e:
            self._disk(e)

    def _disk(self, error: OSError) -> None:
        if not self._quiet:
            self._quiet = True
            _log.warning(f"The files with what {protocol.SERVICE_NAME} did not take yet of {self.kind} {self.id} "
                         f"cannot be written, read or removed: {error.strerror or type(error).__name__}.")

    def answers(self) -> bool:
        """Whether the service answered the last request (or it is time to ask again)."""
        return not self._away or self._clock() >= self._due

    def flush(self, *, late: bool = False) -> bool:
        """Sends what waits; whether the service took all of it."""
        with self._lock:
            if self._over:
                return True
            try:
                self._send(late)
            except _AWAY:
                self._away = True
                self._due = self._clock() + RETRY_SECONDS
                return False
            except OSError as e:
                self._disk(e)
                return False
            except client.StoreRefused as e:
                if e.code != protocol.E_REFUSED:   # the service cannot write now
                    self._away = True
                    self._due = self._clock() + RETRY_SECONDS
                    return False
                self._set_aside(str(e))
                return False
            self._away = False
            self._due = self._clock() + FLUSH_SECONDS
            return True

    def _send(self, late: bool) -> None:
        while self.kind == "build" and (text := self._spool.part()):
            reply = self._call("records.run_log", timeout=CALL_SECONDS, offset=self._spool.sent, text=text,
                               **self._named())
            received = int(reply["received"])
            if received <= self._spool.sent:   # an ended run takes no more lines
                break
            self._spool.took(received)
        if "ended" in self._journal:
            when = {"reported_at": self._journal["ended"]} if late else {}
            self._call("records.run_end", timeout=CALL_SECONDS, state=self._journal["state"], **when, **self._named())
            self._over = True
            self._spool.remove()
            remove_file(self.path)
        elif self._dirty:
            self._call("records.run_update", timeout=CALL_SECONDS, state=self._journal["state"], **self._named())
            self._dirty = False

    def _set_aside(self, reason: str) -> None:
        self._over = True
        self._spool.close()
        _log.warning(f"{protocol.SERVICE_NAME} refused {self.kind} {self.id}, run {self.run} ({reason}); what waited "
                     "was set aside.")
        for path in [*(p for _, p in self._spool.files), self.path]:
            try:
                replace_file(path, path.with_name(path.name + ".unreadable"))
            except OSError:
                pass


class ServiceRuns:
    """The records of runs in the service (module text). `state_dir`: the person's state folder; `actor` names the
    person's channel (gui, cli) for a deletion; `call` is client.call (the tests give their own)."""

    def __init__(self, state_dir: Any, *, actor: str = "cli", call: Optional[Call] = None,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        from orchestrator.store_service.waiting import FOLDER
        self.folder = Path(state_dir) / FOLDER / RUNS
        self.actor = actor
        self._call: Call = call or client.call
        self._clock, self._sleep = clock, sleep

    def open(self, kind: str, name: str, facts: Dict[str, Any], state: Dict[str, Any]) -> ServiceRun:
        """Opens a run (module text)."""
        state = fitting(state, max_state(kind))
        try:
            reply = client.retried(lambda: self._call("records.run_open", kind=kind, id=name, facts=facts, state=state),
                                   clock=self._clock, sleep=self._sleep)
        except (*_AWAY, client.StoreRefused) as e:
            raise RunsNotReached(f"the store service {protocol.SERVICE_NAME} did not open the record of {kind} {name} "
                                 f"({e})") from None
        pid, started = process_identity.this_process()
        self.folder.mkdir(mode=stat.S_IRWXU, parents=True, exist_ok=True)
        run = ServiceRun(self.folder, self._call, {
            "kind": kind, "id": name, "run": int(reply["run"]), "ticket": str(reply["ticket"]), "state": state,
            "pid": pid, "process_started": started}, self._clock)
        run.save()
        return run

    def add(self, kind: str, name: str, facts: Dict[str, Any], *, reported_at: Optional[str] = None,
            wait: bool = True) -> None:
        """Keeps a record that is whole at once (run_store.WHOLE). RunsNotReached when the service did not take it,
        with `wait` only after RESTART_WAIT_SECONDS; client.StoreRefused when it refuses it for good."""
        def send() -> Dict[str, Any]:
            late = {"reported_at": reported_at} if reported_at is not None else {}
            return self._call("records.run_add", kind=kind, id=name, facts=facts, **late)

        try:
            client.retried(send, clock=self._clock, sleep=self._sleep) if wait else send()
        except client.StoreRefused as e:
            if e.code in (protocol.E_REFUSED, E_LIMIT):
                raise
            raise RunsNotReached(f"{protocol.SERVICE_NAME} did not keep {kind} {name} ({e})") from None
        except _AWAY as e:
            raise RunsNotReached(f"{protocol.SERVICE_NAME} did not keep {kind} {name} ({e})") from None

    def hand_in(self) -> int:
        """Sends what ended programs left behind (module text); how many runs the service took. Only one process at a
        time; never raises for the service."""
        if not self.folder.is_dir() or not any(self.folder.glob("*.json")):
            return 0
        from filelock import FileLock
        from orchestrator.rag.storage_lock import try_lock
        lock = FileLock(str(self.folder / ".lock"), thread_local=False)
        if not try_lock(lock):
            return 0
        taken = 0
        try:
            for path in sorted(self.folder.glob("*.json")):
                run = self._left(path)
                if run is None:
                    continue
                if run.flush(late=True):
                    taken += 1
                elif not run.answers():
                    break   # the service does not answer: the rest waits on
        finally:
            lock.release()
        return taken

    def _left(self, path: Path) -> Optional[ServiceRun]:
        """The run of a journal whose program is gone or that ended; None for one that runs or cannot be read."""
        try:
            journal = json.loads(read_text(path))
            if "ended" not in journal and process_identity.is_running(journal["pid"], journal["process_started"]):
                return None
            run = ServiceRun(self.folder, self._call, journal, self._clock)
            if run.path != path or not isinstance(journal["ticket"], str) or not isinstance(journal["state"], dict):
                raise ValueError("not the journal of this file")
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _log.warning(f"The kept build record {path.name} could not be read; it was set aside.")
            try:
                replace_file(path, path.with_name(path.name + ".unreadable"))
            except OSError:
                pass
            return None
        if "ended" not in journal:
            journal.update(state=dict(journal["state"], status="interrupted"), ended=_utc())
        return run

    # --- reading and deleting ---------------------------------------------------------------------------------------

    def _ask(self, op: str, **fields: Any) -> Dict[str, Any]:
        try:
            return self._call(op, **fields)
        except (*_AWAY, client.StoreRefused) as e:
            raise RunsNotReached(f"the records in {protocol.SERVICE_NAME} could not be reached ({e})") from None

    def runs(self, kind: str, limit: int = MAX_RUNS, about: Optional[str] = None) -> List[Dict[str, Any]]:
        """The newest runs of a kind, as run_store answers them; `about`: the proposals of one build request or the
        benchmarks of one source."""
        found: List[Dict[str, Any]] = []
        where: Dict[str, Any] = {}
        while len(found) < limit:
            want = min(MAX_RUNS, limit - len(found))
            page = self._ask("records.run_list", kind=kind, limit=want, about=about, **where).get("runs") or []
            found += page
            if len(page) < want:
                break
            where = {"before": page[-1]["n"]}
        return found

    def run(self, kind: str, name: str, run: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """One run (the newest of its id without `run`), or None."""
        return self._ask("records.run_get", kind=kind, id=name, run=run).get("found")

    def log_lines(self, name: str, run: int) -> List[str]:
        """The lines of a build's log, without its header."""
        from orchestrator.Core.build_logs import lines_of
        parts, offset = [], 0
        while True:
            reply = self._ask("records.run_log_read", id=name, run=run, offset=offset)
            parts.append(str(reply["text"]))
            if int(reply["next"]) <= offset or int(reply["next"]) >= int(reply["size"]):
                return lines_of("".join(parts))
            offset = int(reply["next"])

    def delete(self, runs: Iterable[Tuple[str, str, int]]) -> Dict[str, int]:
        """The person deletes runs (kind, id, run) for good, with their logs: {deleted, freed}."""
        reply = self._ask("records.run_delete", actor=self.actor,
                          runs=[{"kind": kind, "id": name, "run": run} for kind, name, run in runs])
        return {"deleted": int(reply["deleted"]), "freed": int(reply["freed"])}


__all__ = ["RunsNotReached", "ServiceRun", "ServiceRuns", "fitting"]
