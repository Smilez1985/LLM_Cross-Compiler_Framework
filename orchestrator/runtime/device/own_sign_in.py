#!/usr/bin/env python3
"""
llmcf's own account on a board, set up at pairing (DESIGN, decision rounds 163 and 164): the one order of its steps,
for every way of pairing that has the person's login.

set_up() makes the account with the root step of the board's key tier (gate.install_root_board or
gate.install_dropbear_board with `own`), keeps its password in the vault (Core/board_passwords.py) and then signs in
as it with the framework's key. Only when the board answered there as llmcf's gate does the framework's way in
through the person's own account go. Whatever fails before that is taken back, the vault's entry with it, and the
person's own account stays in use: SetUpFailed says why. Only the person's channels call this, after their yes.
"""

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from orchestrator.Core import board_passwords
from orchestrator.remote import gate, key_tiers, own_account
from orchestrator.remote.key_login import SIGN_IN_PAUSE, SIGN_IN_TRIES, signs_in
from orchestrator.remote.reasons import HOST_DOWN, PORT_CLOSED, reach_code
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.utils import ssh_trust

logger = logging.getLogger(__name__)

TIERS = (key_tiers.TIER_ROOT, key_tiers.TIER_DROPBEAR)


class SetUpFailed(Exception):
    """The board's record keeps the person's account; `reason` is a word of gate.SETUP_REASONS."""

    def __init__(self, reason: str):
        super().__init__(gate.reason_text(reason))
        self.reason = reason


@dataclass(frozen=True)
class OwnSignIn:
    """What set_up made: the account to sign in as, its password (shown to the person once, never logged), whether the
    vault keeps it only for this run, whether the password also signs in over SSH (Dropbear has no switch per account)
    and, when the framework's earlier way in could not be removed, why."""
    user: str
    password: str
    memory_only: bool = False
    password_signs_in: bool = False
    left: str = ""

    def __repr__(self) -> str:   # a password never reaches a log through its record
        return f"OwnSignIn(user={self.user!r}, left={self.left!r})"


def person_login(host: str, port: int, user: str, state_dir: Path, password: str,
                 sleep: Callable[[float], None] = time.sleep) -> Any:
    """A login of the person's account `user` with their password alone. The pairing step before it reloads sshd, which
    takes no connection while it starts again: only that is tried again, a refused password is raised at once."""
    for attempt in range(SIGN_IN_TRIES):
        try:
            return ssh_trust.connect(host, user, state_dir, port=port, password=password, password_only=True)
        except Exception as e:
            waits = reach_code(e, while_waiting=True) in (HOST_DOWN, PORT_CLOSED)
            if not waits or attempt + 1 == SIGN_IN_TRIES:
                raise
        sleep(SIGN_IN_PAUSE)


class OwnKey:
    """The framework's key on its own account, as the switch of the board's SSH server sets it up at the new server
    (remote/pairing.py switch_server; the counterpart of its PersonKey). `password` is the person's, for sudo over
    their login; `own_password` the account's own, which stays what it is."""
    user = own_account.ACCOUNT

    def __init__(self, line: str, bundle: gate.GateBundle, password: str, own_password: str):
        self.line, self.bundle, self._password, self._own_password = line, bundle, password, own_password

    def put_on(self, client: Any, server: str) -> str:
        run = ParamikoTransport(client).run
        if server == "openssh":
            ok, reason, _home = gate.install_root_board(run, self.line, self.bundle, self._password, own=True,
                                                        own_password=self._own_password)
        else:
            ok, reason = gate.install_dropbear_board(run, self.line, self.bundle, self._password, own=True,
                                                     own_password=self._own_password)
        if not ok:
            raise ssh_trust.GateUnavailable("own-gated" if reason == "gated" else reason)
        return "restricted" if server == "openssh" else "dropbear"

    def is_on_dropbear(self, _run: Any) -> bool:
        return False   # its line there is root's own file, which the step for OpenSSH leaves alone

    def back_on_dropbear(self, run: Any) -> bool:
        return gate.install_dropbear_board(run, self.line, self.bundle, self._password, own=True,
                                           own_password=self._own_password)[0]


def set_up(run: Callable[..., Any], bundle: gate.GateBundle, vault: Any, *, tier: str, host: str, port: int,
           state_dir: Path, device_id: str, password: str = "", replace: bool = False,
           record: Optional[Callable[[str, str], None]] = None,
           sleep: Callable[[float], None] = time.sleep) -> OwnSignIn:
    """llmcf's own account on the board behind `run` (the person's login; `password` their one-time password for sudo).
    `replace`: the person's yes to replace the key of another framework on that account ("own-other-key" asks for it).
    `record` writes a step to the audit log: (step, "" or the reason word)."""
    note = record or (lambda _step, _reason: None)
    if tier not in TIERS:
        raise SetUpFailed("own-tier")
    line = ssh_trust.client_key(Path(state_dir))[1]
    fresh = board_passwords.new_password()
    if tier == key_tiers.TIER_ROOT:
        ok, reason, _home = gate.install_root_board(run, line, bundle, password, own=True, replace=replace,
                                                    own_password=fresh)
    else:
        ok, reason = gate.install_dropbear_board(run, line, bundle, password, own=True, replace=replace,
                                                 own_password=fresh)
    if not ok and reason == "gated":
        reason = "own-gated"
    note("made", "" if ok else reason)
    if not ok:
        raise SetUpFailed(reason)
    failed = ""
    try:
        board_passwords.store(vault, device_id, fresh)
    except Exception:  # noqa: BLE001 - whatever the vault says: a password nobody has kept is of no use
        failed = "own-vault"
    if not failed and not signs_in(host, port, Path(state_dir), sleep):
        failed = "own-login"
    note("signed-in", failed)
    if failed:
        gone, why = gate.remove_own_account(run, password)
        note("taken-back", "" if gone else why)
        if gone and failed != "own-vault":
            board_passwords.forget(vault, device_id)
        raise SetUpFailed(failed if gone else "own-keep")
    done, why = gate.finish_own_account(run, line, password)
    note("finished", "" if done else why)
    if done and tier == key_tiers.TIER_ROOT:   # that step reloaded sshd again: on only once the board answers
        signs_in(host, port, Path(state_dir), sleep)
    return OwnSignIn(own_account.ACCOUNT, fresh, getattr(vault, "storage_mode", None) == "ephemeral",
                     tier == key_tiers.TIER_DROPBEAR, "" if done else why)


__all__ = ["OwnKey", "OwnSignIn", "SetUpFailed", "person_login", "set_up", "signs_in"]
