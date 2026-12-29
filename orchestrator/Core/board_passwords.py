#!/usr/bin/env python3
"""
The password of llmcf's own account on each board (`llmcf-deploy`, remote/own_account.py; DESIGN, decision round 164).

Each board has its own random password. The vault keeps it under the board's device ID, which is a hash of the board's
SSH host key (remote/trust.device_id_for): `board/<device id>/password`. It is for sudo on that board: it opens the
root window for the length of a deploy (RootWindow) and nothing else between deploys. It leaves the vault for that use
(secret_entries.USE_BOARD_ROOT) and when the person reads it (USE_PERSON, runtime/device/own_password.py), each time
recorded. It goes to the board on stdin, never on a command line or into a log, and no AI tool reads this module.

A change is kept beside the old password first (`.../password-next`) and reaches the board at its next connection
(apply_change): the old password is the proof there, the new one is checked on the board, and only then does it take
the old one's place. A change that broke off in between is finished the next time: both are still stored.
"""

import logging
import re
import secrets as random_source
from typing import Any, Callable, Optional, Tuple

from orchestrator.Core.secret_entries import (BOARD_PREFIX, USE_BOARD_ROOT, USE_PERSON, handed_out, store_secret,
                                              stored_names)
from orchestrator.remote import gate

logger = logging.getLogger(__name__)

ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # without l, o, I, O, 0 and 1
GROUPS, GROUP = 4, 6        # 24 of 56 characters: about 139 bits
MIN_LENGTH, MAX_LENGTH = 12, 128
WINDOW_MINUTES = 60         # the root window's deadline; the end of the deploy closes it earlier
_DEVICE = re.compile(r"[0-9a-f]{16}")
REASONS = {
    "no-password": "the vault holds no password of llmcf's own account on this board; pair the board again",
    "password": "the board did not take the password of llmcf's own account; pair the board again",
    "no-deadline": "this board's sudo knows no deadline and no systemd runs there, so root would stay open; the root "
                   "window was not opened",
    "write": "the board could not write the root window's rule",
}


class PasswordRefused(ValueError):
    """A password the person chose does not fit (why, never the password)."""


class RootWindowClosed(Exception):
    """The root window did not open; `reason` is a word of REASONS."""

    def __init__(self, reason: str):
        super().__init__(REASONS.get(reason, "the board gave no answer the framework knows"))
        self.reason = reason


def new_password() -> str:
    """A random password in groups a person can type."""
    return "-".join("".join(random_source.choice(ALPHABET) for _ in range(GROUP)) for _ in range(GROUPS))


def check_password(value: str) -> str:
    """`value` when a board's sudo and chpasswd take it as it is; PasswordRefused says why not."""
    if not MIN_LENGTH <= len(value) <= MAX_LENGTH:
        raise PasswordRefused(f"the password must have {MIN_LENGTH} to {MAX_LENGTH} characters")
    if not all(" " < ch <= "~" for ch in value):
        raise PasswordRefused("the password may hold only letters, digits and punctuation of ASCII, no spaces")
    return value


def _name(device_id: str, following: bool = False) -> str:
    if not _DEVICE.fullmatch(device_id):
        raise ValueError("not a device ID")
    return f"{BOARD_PREFIX}{device_id}/password" + ("-next" if following else "")


def store(vault: Any, device_id: str, password: str) -> None:
    """Keeps the password a board has now; a change that was still waiting is dropped."""
    store_secret(vault, _name(device_id), check_password(password))
    _forget(vault, _name(device_id, following=True))


def read(vault: Any, device_id: str) -> Optional[str]:
    """The password the board has now, handed out for its use there; None when none is stored."""
    return handed_out(vault, _name(device_id), USE_BOARD_ROOT)


def read_for_person(vault: Any, device_id: str) -> Tuple[str, str]:
    """(the password the board has now, the changed one that waits for it), "" for one that is not stored. Only for
    the person's own step runtime/device/own_password.py."""
    waiting = handed_out(vault, _name(device_id, following=True), USE_PERSON) if change_waits(vault, device_id) else ""
    return handed_out(vault, _name(device_id), USE_PERSON) or "", waiting or ""


def copy(vault: Any, old_id: str, new_id: str) -> None:
    """Keeps the passwords of the board `old_id` under its new device ID too, read back there; the old names stay."""
    for following in (False, True):
        name, new_name = _name(old_id, following), _name(new_id, following)
        if name not in stored_names(vault):
            continue
        value = handed_out(vault, name, USE_BOARD_ROOT)
        if not value:
            raise ValueError("the board's password could not be read")
        store_secret(vault, new_name, value)
        if handed_out(vault, new_name, USE_BOARD_ROOT) != value:
            raise ValueError("the board's password was not kept under its new name")


def has(vault: Any, device_id: str) -> bool:
    """Whether a password is stored for the board (reads no value)."""
    return _name(device_id) in stored_names(vault)


def change_waits(vault: Any, device_id: str) -> bool:
    """Whether a changed password still waits for the board's next connection (reads no value)."""
    return _name(device_id, following=True) in stored_names(vault)


def begin_change(vault: Any, device_id: str, password: Optional[str] = None) -> str:
    """Keeps a new password (the person's own, or a random one) for the board's next connection; the old one stays
    until the board took the new one. Returns the new password."""
    if not has(vault, device_id):
        raise RootWindowClosed("no-password")
    value = check_password(password if password is not None else new_password())
    store_secret(vault, _name(device_id, following=True), value)
    return value


def _forget(vault: Any, name: str) -> None:
    if name in stored_names(vault):
        vault.delete_secret(name)


def forget(vault: Any, device_id: str) -> None:
    """Removes the board's passwords from the vault (its account is gone)."""
    _forget(vault, _name(device_id, following=True))
    _forget(vault, _name(device_id))


def _ask(run: Callable[..., Any], verb: str, *lines: str, args: tuple = ()) -> dict:
    result = run(gate.script(verb, *args), stdin=["".join(line + "\n" for line in lines).encode("utf-8")])
    words = (word.partition("=") for word in (getattr(result, "out", "") or "").split())
    return {name: value for name, sep, value in words if sep}


def is_right(run: Callable[..., Any], password: str) -> bool:
    """Whether `password` is the one the board has (`run`: a session of llmcf's own account)."""
    return _ask(run, "own-password-check", password).get("own-password") == "right"


def apply_change(run: Callable[..., Any], vault: Any, device_id: str) -> bool:
    """A waiting change brought to the board over `run`; True when the board has the new password now (also when an
    earlier try had set it and broke off), False when none waits or the board did not take it (both stay stored)."""
    if not change_waits(vault, device_id):
        return False
    old = read(vault, device_id)
    new = handed_out(vault, _name(device_id, following=True), USE_BOARD_ROOT)
    if not old or not new:
        return False
    if not is_right(run, new):
        _ask(run, "own-password-set", old, new)
        if not is_right(run, new):
            return False
    store(vault, device_id, new)
    return True


class RootWindow:
    """Root for llmcf's own account on a board, for the length of a `with` block: opens the board's root window with
    the stored password and closes it at the end, also after an error. A connection that is lost in between cannot
    close it: the board's own deadline (`minutes`) does. `password` is what the root steps inside give to sudo.
    Called only after the person's yes for those steps."""

    def __init__(self, run: Callable[..., Any], vault: Any, device_id: str, minutes: int = WINDOW_MINUTES):
        self.run, self.vault, self.device_id, self.minutes = run, vault, device_id, minutes
        self.password = ""
        self.closed = True

    def __enter__(self) -> "RootWindow":
        password = read(self.vault, self.device_id)
        if not password:
            raise RootWindowClosed("no-password")
        said = _ask(self.run, "root-window-open", password, args=(str(self.minutes),))
        if said.get("root-window") != "open":
            raise RootWindowClosed(said.get("reason", "unknown"))
        self.password, self.closed = password, False
        return self

    def __exit__(self, *_error: Any) -> None:
        self.password = ""
        try:
            self.closed = _ask(self.run, "root-window-close").get("root-window") == "closed"
        except Exception as e:  # noqa: BLE001 - the connection is gone: the board's deadline closes it; the block's
            logger.warning("The board's root window could not be closed (%s); its deadline of %s minutes ends it.",
                           type(e).__name__, self.minutes)   # own error is the one to report
            self.closed = False


__all__ = ["MAX_LENGTH", "MIN_LENGTH", "PasswordRefused", "REASONS", "RootWindow", "RootWindowClosed",
           "WINDOW_MINUTES", "apply_change", "begin_change", "change_waits", "check_password", "copy", "forget", "has",
           "is_right", "new_password", "read", "read_for_person", "store"]
