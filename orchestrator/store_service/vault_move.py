#!/usr/bin/env python3
"""
The move of a person's vault into the store service `llmcf-store`, part (3e-1) of step 3 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision rounds 159 and 160). The service's side; the person's side is
vault_move_client.py.

The person's process reads its own vault (every name with its value or sign-in record) and hands it to the service in
parts, each entry with the hosts its use sends it to at the move (Core/secret_hosts.py). The service stages them in
memory, compares their count and the sha256 of their lines with what the person's process says it sent, checks every
name, record and binding as `secrets.set` would, writes each into the person's vault in the service with its binding
(each an entry of its own in the person's audit, never a value), reads each back inside the service and compares its
line, and only then writes the marker that the vault moved (MARKER in the person's folder at the service). Nothing in
the person's own vault is changed; every part of the framework uses the moved vault from the marker on (part 3e-2,
vault_switch.py), and vault_move_flow.py begins the move (part 3e-3).

Requests (each for the caller only; SecretHost routes them):

- `secrets.move_state`: {moved: the marker or None, staged: {move, received} of the move under way or None}.
- `secrets.move_begin` {count}: a move starts (one staged before is let go of); refused with `already_moved` when the
  marker is there and with `move_failed` for more than MAX_ENTRIES entries. {move}: its token.
- `secrets.move_part` {move, entries}: entries {name, value | record, hosts}, appended in the order they come;
  {received}: the entries staged so far.
- `secrets.move_finish` {move, count, sha256}: the checks, the writes, the read-back and the marker. {marker}; the
  error `move_failed` with what did not match (nothing counts as moved until the marker is written; a new move starts
  afresh and writes every entry again).
"""

import json
import secrets as random
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.store_service import protocol

from orchestrator.store_service.marker import VAULT_MARKER as MARKER   # in the person's folder at the service
MAX_ENTRIES = 4096
E_MOVE = "move_failed"          # the move did not happen (what did not match, or why it cannot be made now)
E_MOVED = "already_moved"       # the person's vault moved already (the marker is there)


class MoveFailed(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def entry_line(entry: Dict[str, Any]) -> str:
    """The canonical line of one entry: what the person's process and the service both hash (no value is logged)."""
    body: Dict[str, Any] = {"name": entry.get("name"), "hosts": list(entry.get("hosts") or [])}
    if "record" in entry:
        body["record"] = entry.get("record")
    else:
        body["value"] = entry.get("value")
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def lines_sha256(entries: List[Dict[str, Any]]) -> str:
    """The sha256 of the entries' lines, each ended by a newline (utils/helpers.hash_stream)."""
    from orchestrator.utils.helpers import hash_stream
    return hash_stream(entry_line(entry).encode("utf-8") + b"\n" for entry in entries)


def read_marker(folder: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads((Path(folder) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class _Staged:
    def __init__(self, count: int):
        self.token = random.token_hex(16)
        self.count = count
        self.entries: List[Dict[str, Any]] = []


class VaultMoves:
    """The moves under way, one per person (module text)."""

    def __init__(self):
        self._staged: Dict[str, _Staged] = {}
        self._lock = threading.Lock()

    def state(self, person: str, folder: Path) -> Dict[str, Any]:
        with self._lock:
            staged = self._staged.get(person)
        return protocol.answer(moved=read_marker(folder),
                               staged={"move": staged.token, "received": len(staged.entries)} if staged else None)

    def begin(self, person: str, folder: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        if read_marker(folder) is not None:
            raise MoveFailed(E_MOVED, "your vault moved into the store service already")
        count = request.get("count")
        if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= MAX_ENTRIES:
            raise MoveFailed(E_MOVE, f"count must be a whole number from 0 to {MAX_ENTRIES}")
        staged = _Staged(count)
        with self._lock:
            self._staged[person] = staged
        return protocol.answer(move=staged.token)

    def _of(self, person: str, request: Dict[str, Any]) -> _Staged:
        with self._lock:
            staged = self._staged.get(person)
        if staged is None or request.get("move") != staged.token:
            raise MoveFailed(E_MOVE, "no such move is under way; begin it again")
        return staged

    def part(self, person: str, request: Dict[str, Any]) -> Dict[str, Any]:
        staged = self._of(person, request)
        entries = request.get("entries")
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise MoveFailed(E_MOVE, "entries must be a list of objects")
        if len(staged.entries) + len(entries) > staged.count:
            raise MoveFailed(E_MOVE, f"more entries than the {staged.count} the move began with")
        staged.entries.extend({k: e[k] for k in ("name", "value", "record", "hosts") if k in e} for e in entries)
        return protocol.answer(received=len(staged.entries))

    def finish(self, person: str, vault: Any, request: Dict[str, Any], record: Any,
               progress: Any = None) -> Dict[str, Any]:
        """The checks, the writes, the read-back and the marker (module text). `record(op, arguments, outcome,
        detail)` writes the person's audit."""
        from orchestrator.store_service.secret_store import MAX_VALUE, BadRequest, check_hosts
        staged = self._of(person, request)
        entries = staged.entries
        if request.get("count") != len(entries) or len(entries) != staged.count:
            raise MoveFailed(E_MOVE, f"the service received {len(entries)} entries, not {request.get('count')}")
        if request.get("sha256") != lines_sha256(entries):
            raise MoveFailed(E_MOVE, "the entries the service received do not match their sha256")
        names = [str(e.get("name") or "") for e in entries]
        if len(set(names)) != len(names):
            raise MoveFailed(E_MOVE, "a name is in the move twice")
        checked = []
        for entry in entries:
            name = str(entry.get("name") or "")
            try:
                hosts = check_hosts(entry.get("hosts"))
            except BadRequest as e:
                raise MoveFailed(E_MOVE, f"the hosts of {name!r}: {e}") from None
            if "record" in entry:
                if not isinstance(entry["record"], dict):
                    raise MoveFailed(E_MOVE, f"the record of {name!r} is not an object")
            elif not isinstance(entry.get("value"), str) or not entry["value"] or len(entry["value"]) > MAX_VALUE:
                raise MoveFailed(E_MOVE, f"the value of {name!r} must be a text of 1 to {MAX_VALUE} characters")
            checked.append((name, hosts, entry))
        folder = Path(vault.folder)
        with vault.lock:
            bindings = vault.hosts()
            for done, (name, hosts, entry) in enumerate(checked, 1):
                manager = vault.manager
                stored = (manager.set_record(name, entry["record"]) if "record" in entry
                          else manager.set_secret(name, entry["value"]))
                if not stored:
                    record("secrets.move", {"name": name, "hosts": hosts}, "error", "not taken")
                    raise MoveFailed(E_MOVE, f"the vault in the service did not take {name!r}")
                if hosts:
                    bindings[name] = hosts
                else:
                    bindings.pop(name, None)
                record("secrets.move", {"name": name, "hosts": hosts}, "ok", "")
                if progress is not None:
                    progress(phase="write", done=done, total=len(checked))
            vault.save_hosts(bindings)
            for done, (name, hosts, entry) in enumerate(checked, 1):
                back: Dict[str, Any] = {"name": name, "hosts": vault.hosts().get(name, [])}
                if "record" in entry:
                    back["record"] = vault.manager.get_record(name)
                else:
                    back["value"] = vault.manager.get_secret(name)
                if entry_line(back) != entry_line({**entry, "hosts": hosts}):
                    raise MoveFailed(E_MOVE, f"{name!r} reads back differently in the service; nothing counts as "
                                             "moved")
                if progress is not None:
                    progress(phase="check", done=done, total=len(checked))
            marker = {"moved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "count": len(entries), "sha256": request.get("sha256")}
            from orchestrator.utils.atomic import write_file
            write_file(folder / MARKER, json.dumps(marker, indent=1, sort_keys=True))
            record("secrets.move_finish", {"count": len(entries)}, "ok", "")
        with self._lock:
            if self._staged.get(person) is staged:
                del self._staged[person]
        return protocol.answer(marker=marker)


__all__ = ["E_MOVE", "E_MOVED", "MARKER", "MAX_ENTRIES", "MoveFailed", "VaultMoves", "entry_line", "lines_sha256",
           "read_marker"]
