#!/usr/bin/env python3
"""
Ditto's offers to the archive kept while the store service llmcf-store does not answer (docs/DESIGN.md, Secrets,
sign-in and accounts, step (2d); decision rounds 153 and 155, part (2d-2b)).

Once the person's data moved into the service, Ditto's archive learns there: the archive's recorder
(Core/archive_recorder.py) offers what tool results and build ends teach. Nobody waits for that answer, so when the
service does not answer (the system restarts it within seconds; a request waits up to 30 seconds), an offer is not lost
but kept on disk in the person's own state folder and handed in once the service answers again; the service checks it
then with every rule of the archive, as it would have checked it at once. The person's own actions and searches are
never kept: they say that they did not run.

How it is kept: one file per offer in `store_waiting/archive_offers/` of the person's state folder (0700, each file
0600, written atomically), named by the time it was kept so the oldest is handed in first; at most MAX_WAITING offers,
further ones are not kept (logged; Mojo Oracle says how many wait). Several processes of the person (the GUI, the CLI,
the MCP server) may keep offers at once; only one hands them in at a time (a file lock in that folder), and an offer
leaves the folder only after the service took it, whatever it answered (created, merged, dropped by its rules ...), so
nothing is handed in twice by two processes and nothing is lost when the service stops again: the hand-in stops at
the first offer the service does not answer and the rest wait on. A file that cannot be read is set aside with the
suffix `.unreadable` (never deleted, never handed in) and counted.
"""

import json
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

from orchestrator.utils.logging import get_logger

FOLDER = "store_waiting"
OFFERS = "archive_offers"
MAX_WAITING = 1000                 # offers kept at most; an outage that long keeps the first ones
MAX_FILE_BYTES = 1024 * 1024       # an offer is a few KiB; a larger file is no offer of the framework's
CHECK_SECONDS = 60.0               # how often the recorder asks whether the service answers again while offers wait
UNREADABLE = ".unreadable"
FORMAT = 1

_log = get_logger("WaitingOffers")


def offers_folder(state_dir: Any) -> Path:
    """The folder of the kept offers in the person's state folder."""
    return Path(state_dir) / FOLDER / OFFERS


@dataclass(frozen=True)
class HandedIn:
    """What a hand-in did: offers the service took, offers set aside as unreadable, offers still waiting, and
    whether another process was handing them in already (then this one did nothing)."""
    handed: int = 0
    unreadable: int = 0
    waiting: int = 0
    busy: bool = False


class WaitingOffers:
    """The kept offers of one person (module text)."""

    def __init__(self, state_dir: Any):
        self.folder = offers_folder(state_dir)

    def files(self) -> List[Path]:
        """The kept offers, oldest first."""
        try:
            return sorted(p for p in self.folder.glob("*.json") if p.is_file())
        except OSError:
            return []

    def count(self) -> int:
        return len(self.files())

    def unreadable(self) -> int:
        """Files set aside because they could not be read."""
        try:
            return sum(1 for p in self.folder.glob("*" + UNREADABLE) if p.is_file())
        except OSError:
            return 0

    def keep(self, fields: Dict[str, Any]) -> bool:
        """Keeps one offer (the fields the archive's request carries); False when MAX_WAITING offers wait already or
        the folder cannot be written (logged once each)."""
        from orchestrator.utils.atomic import write_private
        waiting = self.count()
        if waiting >= MAX_WAITING:
            _log.warning(f"Ditto's offer to the archive was not kept: {waiting} offers wait already for llmcf-store.")
            return False
        name = f"{time.time_ns():020d}-{secrets.token_hex(4)}.json"
        body = {"format": FORMAT, "kept_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "fields": fields}
        try:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_private(self.folder / name, json.dumps(body, sort_keys=True, ensure_ascii=False))
        except (OSError, TypeError, ValueError) as e:
            _log.warning(f"Ditto's offer to the archive could not be kept in {self.folder}: {type(e).__name__}.")
            return False
        return True

    def _read(self, path: Path) -> Optional[Dict[str, Any]]:
        from orchestrator.utils.atomic import read_text
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                return None
            body = json.loads(read_text(path))
        except (OSError, ValueError):
            return None
        fields = body.get("fields") if isinstance(body, dict) and body.get("format") == FORMAT else None
        return fields if isinstance(fields, dict) else None

    def _set_aside(self, path: Path) -> bool:
        from orchestrator.utils.atomic import replace_file
        try:
            replace_file(path, path.with_name(path.name + UNREADABLE))
            return True
        except OSError:
            return False

    def hand_in(self, send: Callable[[Dict[str, Any]], Any],
                stop: Tuple[Type[BaseException], ...] = ()) -> HandedIn:
        """Hands the kept offers in, oldest first, through `send` (one offer's fields; any answer means the service
        took it). An exception of `stop` (the service does not answer) ends the hand-in and that offer and the rest
        wait on; any other exception passes through and the offer stays. Only one process at a time (a file lock);
        another one's hand-in makes this a no-op (busy)."""
        files = self.files()
        if not files:
            return HandedIn()
        from orchestrator.rag.storage_lock import try_lock
        from orchestrator.utils.atomic import remove_file
        from filelock import FileLock
        lock = FileLock(str(self.folder / ".lock"), thread_local=False)
        if not try_lock(lock):
            return HandedIn(waiting=len(files), busy=True)
        handed = unreadable = 0
        try:
            for path in self.files():   # read again under the lock: another process may have handed some in
                fields = self._read(path)
                if fields is None:
                    if path.exists() and self._set_aside(path):
                        unreadable += 1
                        _log.warning(f"A kept offer to Ditto's archive could not be read; it was set aside as "
                                     f"{path.name}{UNREADABLE}.")
                    continue
                try:
                    send(fields)
                except stop:
                    break
                remove_file(path)   # the service took it: it leaves the folder (bookkeeping, never the archive)
                handed += 1
        finally:
            lock.release()
        if handed or unreadable:
            _log.info(f"Handed {handed} kept offer(s) to Ditto's archive in llmcf-store.")
        return HandedIn(handed=handed, unreadable=unreadable, waiting=self.count())


__all__ = ["CHECK_SECONDS", "FOLDER", "HandedIn", "MAX_WAITING", "OFFERS", "UNREADABLE", "WaitingOffers",
           "offers_folder"]
