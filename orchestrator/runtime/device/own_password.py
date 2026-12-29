#!/usr/bin/env python3
"""
The person's two steps with the password of llmcf's own account on a board (DESIGN, decision round 166): reading it
and changing it, for the CLI and the Boards window. Only the person's channels call this module; no module an AI can
reach names its steps (tests/test_deploy_flow.py).

Both are written to the audit log first, without the password: when that fails, nothing is shown and nothing changes.
A change is kept beside the old password and reaches the board at the next contact with it (board_accounts.on_contact);
the caller contacts the board right after it, so that is at once when the board answers.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from orchestrator.Core import board_passwords
from orchestrator.Core.board_passwords import MAX_LENGTH, MIN_LENGTH, PasswordRefused
from orchestrator.utils.actors import confirm_channel, require_person

READ_TOOL, CHANGE_TOOL = "board_password_read", "board_password_change"


class PasswordStepFailed(Exception):
    """The step did nothing; `kind` is the reason: vault (it does not open), none (no password is kept for the board),
    audit (the audit log did not take it) or store (the vault did not keep the new one)."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True, repr=False)
class ShownPassword:
    """The password the board has (`now`) and the changed one that still waits for it ("" when none does)."""
    now: str
    waiting: str = ""


def _vault(state_dir: Path, device_id: str) -> Any:
    from orchestrator.runtime.device import board_root
    try:
        vault = board_root.vault_of(Path(state_dir))
        there = board_passwords.has(vault, device_id)
    except Exception:  # noqa: BLE001 - whatever keeps the vault shut
        raise PasswordStepFailed("vault") from None
    if not there:
        raise PasswordStepFailed("none")
    return vault


def _consent(audit: Any, tool: str, device_id: str, detail: str, via: str) -> None:
    from orchestrator.runtime.device.person_steps import record_consent
    try:
        record_consent(audit, tool, {"device_id": device_id}, detail, channel=confirm_channel(via))
    except Exception:  # noqa: BLE001 - without its record there is no step
        raise PasswordStepFailed("audit") from None


def show_board_password(state_dir: Path, device_id: str, *, via: str, audit: Any) -> ShownPassword:
    """The board's password for the person's eyes, after its record in the audit log; PasswordStepFailed says why
    not. `via` is the person's channel, "cli" or "gui"."""
    require_person(via, "Reading a board's password")
    vault = _vault(state_dir, device_id)
    _consent(audit, READ_TOOL, device_id, "the person read the password of the framework's own account on a board",
             via)
    try:
        now, waiting = board_passwords.read_for_person(vault, device_id)
    except Exception:  # noqa: BLE001 - never a word of what the vault said
        raise PasswordStepFailed("vault") from None
    if not now:
        raise PasswordStepFailed("vault")
    return ShownPassword(now, waiting)


def change_board_password(state_dir: Path, device_id: str, password: Optional[str] = None, *, via: str,
                          audit: Any) -> str:
    """Keeps a new password for the board (`password`, or a random one for None) and returns it; it takes the old
    one's place when the board took it. PasswordRefused when the chosen one does not fit, PasswordStepFailed else."""
    require_person(via, "Changing a board's password")
    if password is not None:
        board_passwords.check_password(password)
    vault = _vault(state_dir, device_id)
    _consent(audit, CHANGE_TOOL, device_id, "the person changed the password of the framework's own account on a board"
             + (": typed by them" if password is not None else ": a random one"), via)
    try:
        new = board_passwords.begin_change(vault, device_id, password)
    except Exception:  # noqa: BLE001 - never a word of what the vault said
        raise PasswordStepFailed("store") from None
    from orchestrator.runtime.device.trusted import TrustedDevices
    TrustedDevices(Path(state_dir)).note_accounts(device_id, None, "changed")   # an earlier refusal is over
    return new


__all__ = ["CHANGE_TOOL", "MAX_LENGTH", "MIN_LENGTH", "PasswordRefused", "PasswordStepFailed", "READ_TOOL",
           "ShownPassword", "change_board_password", "show_board_password"]
