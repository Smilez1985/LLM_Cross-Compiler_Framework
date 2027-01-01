#!/usr/bin/env python3
"""
The person's own board steps (MCP design 2.7, W1' of 2026-10-16): the one code path behind `llmcf deploy devices
list|add|remove`, `llmcf deploy devices edit` (Q5), `llmcf device list|settings`, the board contacts of
`llmcf device runtime prune|deploy|verify` and the deploy of a build (`llmcf deploy run`, deploy_build),
and behind the GUI's Boards > Boards and Devices... window and the Deployment tab's Deploy. Both are the person's channels. No tool and no AI reaches
this module (tests/test_board_steps.py keeps it out of the AI-reachable code): it trusts and removes boards, logs in
with a password once, records the sudo consent and removes builds from a board.

Every step returns facts or raises BoardStepError with the sentence the person reads (English, the CLI's words) and a
`kind` the GUI shows its own localized text for; a board that could not be reached or logged in to carries its SSH
reason code (reasons.py), recorded for Mojo when the contact is named (W1). Nothing here prints, asks or exits: the
questions stay with the caller (a terminal prompt, a GUI question with "No" as the default); where both ask, they ask
with the words kept here (SUDO_QUESTION).
"""

import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from orchestrator.remote.errors import RemoteFailure
from orchestrator.utils.next_steps import WithSteps
from orchestrator.utils.actors import confirm_channel, is_person

# The question before the systemd unit is allowed (CLI and GUI ask exactly this; "No" is the default).
SUDO_QUESTION = ("The systemd unit is written to /etc/systemd/system and enabled with sudo on the device (sudo -n: it "
                 "must work without a password, the deployment never asks). Allow deployments to this device to run "
                 "these sudo commands? Your answer is written to the audit log.")
SYSTEMD_CONSENT = ("device_runtime_systemd", "deployments may run sudo -n on the device to install the systemd unit")
# The person's standing answer for the board's clock (runtime/device/board_clock.py): its audit record.
CLOCK_CONSENT = ("board_clock_from_pc", "the person's standing answer: set the board's clock from this computer's "
                 "time when it is off by more than a minute")
# The person's answer whether a deploy adds their account to the groups of the board's GPU and NPU: its audit record.
GROUPS_CONSENT = ("board_device_groups", "the person's answer: a deploy adds their account on the board to the groups "
                  "of its GPU and NPU")
# The question before a model that is not a catalog model runs in the short benchmark on the board, asked only after
# its sha256 was read there ({path} on the board, {user} the SSH user; CLI and GUI ask exactly this, "No" default).
UNTRUSTED_QUESTION = ("{path} is not a catalog model, so it is untrusted. llama-bench loads it natively on the device "
                      "as {user} (no sandbox). Run the short benchmark with it? Your answer is written to the audit "
                      "log.")
# The question before damaged deploy settings are set again from the defaults (CLI and GUI; "No" is the default).
DAMAGED_QUESTION = ("The deploy settings of device {device_id} cannot be used ({reason}). Set them again, starting "
                    "from the defaults? The damaged file {path} ({size}) is overwritten with the new settings; the "
                    "board's probe, its trust and its runtime stay as they are.")
UNTRUSTED_CONSENT = ("device_runtime_untrusted_model",
                     "an untrusted model may run natively on the device for the short llama-bench run")


class BoardStepError(WithSteps, RemoteFailure):
    """A board step that cannot be done. `kind` names the case (no_paramiko, unreachable, host_key_changed,
    not_trusted, other_device, login_failed, key_install, host_user, label, not_known, no_systemd, sudo_declined,
    not_saved, damaged, no_user, no_address; for a change of a board's address or key: no_board, address, key_text
    with facts["detail"] empty, several, not_a_key or no_paramiko, unchanged, no_key, stale, audit, other_board with
    facts["label"] and facts["device_id"] of the trusted board the new key belongs to, not_moved with facts["what"]
    the kind of the board's data that could not be copied to its new device ID; weaker_tier: enterprise mode refuses
    the board's key tier; switched: the board was switched to OpenSSH and is reached there from now on, with
    facts["device_id"] and facts["port"]; own_account: the framework signs in there as its own account from now on,
    facts["account"]; both: the person runs the step again); `reason` is the SSH reason code when the board could not
    be reached or logged in to; `error` the exception behind it."""

    def __init__(self, message: str, kind: str, reason: str = "", error: Optional[BaseException] = None,
                 **facts: Any):
        super().__init__(message, kind, reason, error)
        self.facts = facts


def _note(state_dir: Path, device_id: str, step: str, code: str) -> None:
    """Mojo's record of this contact with the board (W1); never fails the step (trusted.record_reach)."""
    from orchestrator.runtime.device.trusted import record_reach
    record_reach(state_dir, step, code, device_id=device_id)


def unreachable_error(error: BaseException, host: str, port: int, *, state_dir: Optional[Path] = None,
                      device_id: str = "", step: str = "", mode: str = "private") -> BoardStepError:
    """The refusal after a failed connection: its SSH reason code when it has one (OSError: the board does not
    answer), recorded for Mojo when the contact is named. When the board's other SSH server answers with the host key
    the person confirmed (ssh_servers.fallback), facts["other_server"] and facts["other_port"] name it: the person is
    asked, nothing uses it by itself."""
    from orchestrator.remote import reasons
    code = reasons.reach_code(error)
    if code and state_dir is not None and device_id:
        _note(state_dir, device_id, step, code)
    facts: Dict[str, Any] = {}
    if state_dir is not None and device_id:
        from orchestrator.runtime.device import ssh_servers
        other = ssh_servers.fallback(state_dir, device_id, mode)
        if other is not None:
            facts = {"other_server": other.server, "other_port": other.port}
    return BoardStepError(say("brd.reach", host=host, port=port, why=error), "unreachable", reason=code, error=error,
                          **facts)


def _need_paramiko() -> None:
    """BoardStepError no_paramiko when SSH does not work here (remote/transport.py available(): a real import)."""
    from orchestrator.remote import transport
    if not transport.available()[0]:
        raise BoardStepError(say("brd.paramiko"), "no_paramiko")


# --- trusted boards (deploy devices list|add|remove) -------------------------------------------------------------

def trusted_rows(state_dir: Path) -> List[Dict[str, Any]]:
    """The trusted boards as `llmcf deploy devices list` shows them: label, address, user, key type and fingerprint,
    paired, the host key's state in known_hosts (known, changed, unknown), when and where the person trusted it and
    the last deploy. For the person only (it names the board's account)."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    store = TrustedDevices(Path(state_dir))
    last = store.last_deploys()
    return [{"device_id": d.device_id, "label": d.label, "address": d.address, "user": d.user,
             "key_type": d.key_type, "fingerprint": d.fingerprint, "paired": d.paired,
             "host_key": store.key_status(d), "trusted": f"{d.trusted_at} ({d.trusted_via})",
             "last_deploy": last.get(d.device_id), "key_tier": store.key_tier(d.device_id)} for d in store.list()]


def remove_trust(state_dir: Path, device_id: str, *, audit: Any, actor: str, channel: str) -> bool:
    """Removes the board's trusted record so AI tools can no longer name it (its known_hosts entry is kept) and writes
    the removal to the audit log (actor "cli" or "gui", `channel` framework-cli or framework-gui). `audit` is the audit
    log or a function that opens it (only after a record was removed). False when there is no such record."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    device_id = str(device_id or "").strip()
    if not TrustedDevices(Path(state_dir)).remove(device_id):
        return False
    if callable(audit) and not hasattr(audit, "record"):
        try:
            audit = audit()
        except Exception:  # noqa: BLE001 - the removal itself was the person's
            audit = None
    if audit is not None:
        try:
            audit.record(actor, "device_removed", "external", "ask", "ok", arguments={"device_id": device_id},
                         approved=True, extra={"confirm_channel": channel, "answer": "accepted"})
        except Exception:  # noqa: BLE001 - logged by the audit log itself
            pass
    return True


def board_files_plan(state_dir: Path, device_id: str):
    """The deletion plan of a board's stored files (runtime/profile.ProfileStore.device_files: its probe, the probe's
    label and address, its deploy settings, its measurement), each that exists with its full path, file name, size and
    what it is: the second, optional half of `deploy devices remove` (the rule of Deletion and the trash). None when
    the board has none."""
    from orchestrator.Core.deletion import plan_of
    from orchestrator.runtime.profile import ProfileStore
    from orchestrator.tools.spec import DeletionItem
    items = []
    for key, path in ProfileStore(Path(state_dir)).device_files(device_id).items():
        if path.is_file() and not path.is_symlink():
            items.append(DeletionItem(kind="board_files", speaking_name=f"{device_id} {key}", full_path=str(path),
                                      file_name=path.name, size_bytes=path.stat().st_size,
                                      what=say(f"listed.board_file.{key}")))
    return plan_of(items, ("trash", "permanent"))


def remove_board_files(state_dir: Path, device_id: str, accepted: Any, trash: Any = None, audit: Any = None):
    """Removes exactly the board's stored files of the plan the person accepted (board_files_plan): into the trash of
    the per-user folder or for good (ProfileStore.remove_device). The plan is built again first and must be the
    accepted one (PlanChanged otherwise: nothing goes); the removal is audited before anything goes (RuntimeError,
    nothing removed, without the audit log). Only the person, in the GUI or at a terminal (PermissionError otherwise).
    Returns a deletion.DeletionResult."""
    from orchestrator.Core.deletion import DeletionResult, note_kept, require_person, require_same
    from orchestrator.runtime.profile import ProfileStore
    accepted = require_person(accepted)
    if not is_person(accepted.actor):
        raise PermissionError(say("brd.files_person"))
    state_dir = Path(state_dir)
    require_same(accepted, board_files_plan(state_dir, device_id), say("listed.list.board_files"))
    if accepted.mode == "trash" and trash is None:
        raise RuntimeError(say("brd.no_trash_removed"))
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError(say("brd.no_audit_removed"))
    names = [i.file_name for i in accepted.plan.items]
    try:
        audit.record(accepted.actor, "device_files_removed", "framework", "person", "started", approved=True,
                     arguments={"device_id": device_id, "files": names, "bytes": accepted.plan.total_bytes,
                                "mode": accepted.mode},
                     detail=f"{len(names)} stored files of board {device_id} "
                            + ("moved to the trash" if accepted.mode == "trash" else "deleted for good"),
                     extra=accepted.audit_extra())
    except Exception:  # noqa: BLE001 - the reason could name a host path
        raise RuntimeError(say("brd.audit_removal")) from None
    result = DeletionResult()
    if accepted.mode == "permanent":
        ProfileStore(state_dir).remove_device(device_id)
        for item in accepted.plan.items:
            path = Path(item.full_path)
            if note_kept(result, item.speaking_name, path, [path] if path.exists() else []):
                continue
            result.freed_bytes += item.size_bytes
            result.done.append(item.speaking_name)
        return result
    for item in accepted.plan.items:
        try:
            entry = trash.move("board_files", Path(item.full_path), state_dir, "state", item.speaking_name, accepted,
                               accepted.actor)
        except Exception as e:  # noqa: BLE001 - a TrashError: that file stays and is reported
            result.failed.append((item.speaking_name, said_of(e)))
            continue
        result.trash_ids.append(entry.id)
        result.done.append(item.speaking_name)
    return result


def check_board_entry(host: str, user: str, label: Optional[str]) -> Optional[str]:
    """The checks of `llmcf deploy devices add HOST --user U [--label L]`: an address or host name, an account name and
    a label of 1-64 printable characters. Returns the cleaned label (None: none given)."""
    from orchestrator.remote.address import valid_host, valid_user
    from orchestrator.runtime.device.trusted import DeviceStoreError, clean_label
    if not valid_host(host) or not valid_user(user, allow_root=True):
        raise BoardStepError(say("brd.host_user"), "host_user")
    if label is None:
        return None
    try:
        return clean_label(label)
    except DeviceStoreError as e:
        raise BoardStepError(said_of(e), "label") from None


def read_host_key(state_dir: Path, host: str, port: int) -> Tuple[Any, str, str]:
    """(key, its state in the framework's known_hosts: known, changed or unknown, its fingerprint) of the board at
    host:port: one key read, no login (remote/trust.py TrustStore.check)."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import TrustStore
    _need_paramiko()
    try:
        check = TrustStore(Path(state_dir)).check(Endpoint(host, port))
    except Exception as e:  # unreachable, no SSH server, a broken known_hosts file
        raise unreachable_error(e, host, port) from None
    return check.key, check.status, check.fingerprint


def not_known_error(host: str, port: int, status: str) -> BoardStepError:
    """The refusal of `deploy devices add` for a board whose key the person did not trust before."""
    return BoardStepError(say("brd.not_known", host=host, port=port, status=status, command="llm-cli"),
                          "not_known", status=status)


def add_trusted_board(state_dir: Path, host: str, port: int, user: str, key: Any, *, label: Optional[str],
                      via: str, audit: Any, actor: str):
    """`llmcf deploy devices add` after the person confirmed the shown fingerprint: tests whether the framework's own
    key logs in (paired; no password is ever asked here), then stores the board's trusted record and audits the
    trust. Returns (TrustedDevice or None when the record could not be written, paired)."""
    from orchestrator.runtime.device.trusted import record_trusted_device
    paired = framework_key_logs_in(state_dir, host, port, user)
    device = record_trusted_device(Path(state_dir), host, port, user, key, via=via, paired=paired, label=label,
                                   audit=audit, actor=actor)
    return device, paired


def framework_key_logs_in(state_dir: Path, host: str, port: int, user: str) -> bool:
    """Whether the framework's own SSH key logs in to `user`@host:port (the board is paired; no password is ever
    asked here). The board's host key must be the trusted one; a board that does not answer is not paired."""
    from orchestrator.utils import ssh_trust
    try:
        client = ssh_trust.connect(host, user, Path(state_dir), port=port, password=None)
        client.close()
        return True
    except Exception:  # noqa: BLE001 - not paired yet: the record says so, and deploy_to_device refuses it
        return False


# --- a trusted board's address and host key (Q5: deploy devices edit) -----------------------------------------------

@dataclass
class BoardChange:
    """A change of a trusted board's address or host key, shown to the person before it is made: `device` the board's
    record now, `plan` the change (remote/pairing.py KeyReplacement: the address, key type and fingerprint now and
    after it, and a key of another board the new address held). After change_board, `data` says where the board's
    data went for a new key (board_move.MovedData; None when the device ID stays)."""
    device: Any
    plan: Any
    data: Any = None


def plan_board_change(state_dir: Path, device_id: str, *, host: Optional[str] = None, port: Optional[int] = None,
                      key_text: Optional[str] = None, read_key: bool = False) -> BoardChange:
    """`llmcf deploy devices edit` and the Boards window's Edit address or key...: the change of the trusted board
    `device_id` to a new host name or IP address (`host`), SSH port (`port`) and host key: pasted (`key_text`, one line
    of the board's /etc/ssh/ssh_host_*_key.pub, of known_hosts or ssh-keyscan) or read from the board at its new
    address (`read_key`: one connection to its SSH port, no login; off the GUI thread). None keeps a value. Nothing is
    written; BoardStepError when the change cannot be made."""
    from orchestrator.remote import pairing
    from orchestrator.remote.address import Endpoint, valid_host, valid_port
    from orchestrator.remote.trust import KeyTextError, TrustStore, parse_public_key
    from orchestrator.runtime.device.trusted import TrustedDevices
    state_dir = Path(state_dir)
    device = TrustedDevices(state_dir).get(str(device_id or "").strip())
    if device is None:
        raise BoardStepError(say("brd.no_board", device=device_id), "no_board")
    new_host = (host or "").strip() or device.host
    new_port = device.port if port is None else port
    if not valid_host(new_host) or not valid_port(new_port):
        raise BoardStepError(say("brd.address"), "address")
    endpoint = Endpoint(new_host, int(new_port))
    store = TrustStore(state_dir)
    key = None
    if key_text is not None and key_text.strip():
        try:
            key = parse_public_key(key_text)
        except KeyTextError as e:
            raise BoardStepError(said_of(e), "key_text", detail=e.kind) from None
    elif read_key:
        _need_paramiko()
        try:
            key = store.read_presented_key(endpoint)
        except Exception as e:  # unreachable, no SSH server
            raise unreachable_error(e, endpoint.host, endpoint.port) from None
    try:
        plan = pairing.plan_replacement(store, device, endpoint, key)
    except pairing.KeyReplaceError as e:
        raise BoardStepError(said_of(e), e.kind) from None
    if plan.key_changed and plan.new_device_id != device.device_id:
        # the new key is another trusted board's: its record would be overwritten with this board's name, user and
        # address without a word, so the change is refused and names that board
        other = TrustedDevices(state_dir).get(plan.new_device_id)
        if other is not None:
            raise BoardStepError(say("brd.other_board", label=other.label, device=other.device_id),
                                 "other_board", label=other.label, device_id=other.device_id)
    return BoardChange(device=device, plan=plan)


def change_lines(change: BoardChange) -> List[str]:
    """The change as the CLI shows it before asking (English; the GUI shows the same facts side by side)."""
    plan, device = change.plan, change.device
    lines = [f"Board: {device.label} ({device.device_id})",
             f"Address now: {plan.old.display}",
             f"Address after the change: {plan.new.display}",
             f"Host key now: {plan.old_key_type} {plan.old_fingerprint}",
             f"Host key after the change: {plan.new_key_type} {plan.new_fingerprint}"]
    if plan.displaced:
        lines.append(f"The framework's known_hosts holds another {plan.new_key_type} key for {plan.new.display} "
                     f"({plan.displaced}); it is replaced too.")
    if plan.key_changed:
        lines.append(f"The board's device ID becomes {plan.new_device_id} (it derives from the host key). Its data "
                     f"moves there from {plan.old_device_id}: its stored probe, deploy settings, deployed runtime, "
                     "deploy record and benchmark results ('tested on'), each copied and checked first; the old "
                     "copies go only after the change.")
    return lines


def moved_lines(change: BoardChange) -> List[str]:
    """Where the board's data went after change_board (English; the GUI shows the same facts in its own texts)."""
    from orchestrator.runtime.device.board_move import kind_words
    data = change.data
    if data is None:
        return []
    lines = []
    if data.moved:
        lines.append(f"Moved to the new device ID {data.new_id}: {kind_words(data.moved)}.")
    if data.kept:
        lines.append(f"Kept under {data.old_id}, because {data.new_id} has its own: {kind_words(data.kept)}.")
    if data.left:
        lines.append(f"Could not be removed under {data.old_id} (the copies under {data.new_id} are complete): "
                     f"{kind_words(data.left)}.")
    return lines


CHANGE_QUESTION = ("Change the board's address and host key in the framework's known_hosts? Compare the new "
                   "fingerprint with 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub' on the board. Your answer is "
                   "written to the audit log.")


def change_board(state_dir: Path, change: BoardChange, *, via: str, audit: Any, actor: str,
                 output_dirs: Sequence[Path] = ()):
    """Makes the change the person confirmed (Q5): known_hosts first (remote/pairing.py replace_key, written to the
    audit log before anything changes), then the board's trusted record follows: at its new address, and for a new key
    under the board's new device ID with its label and user (whether the framework's key logs in there is tested once,
    as `deploy devices add` does). For a new address the stored probe's address follows. For a new key the board's
    data moves to its new device ID (P6, board_move.py: its stored probe, deploy settings, deployed runtime, deploy
    record and its "tested on" records in the builds below `output_dirs`): copied and checked before known_hosts
    changes, the old copies removed only after the change; `change.data` says what moved. Returns (TrustedDevice or
    None when the record could not be written, paired); BoardStepError when known_hosts could not be changed or the
    data could not be copied (kind not_moved; nothing was changed then)."""
    from orchestrator.remote import pairing
    from orchestrator.remote.trust import TrustStore
    from orchestrator.runtime.device.trusted import TrustedDevices
    state_dir = Path(state_dir)
    plan, device = change.plan, change.device
    move = None
    if plan.key_changed and plan.new_device_id != device.device_id:
        from orchestrator.runtime.device.board_move import BoardDataMove, BoardMoveError
        move = BoardDataMove(state_dir, device.device_id, plan.new_device_id, output_dirs=output_dirs)
        try:
            move.stage()
        except BoardMoveError as e:
            raise BoardStepError(said_of(e), "not_moved", what=e.what) from None
    try:
        pairing.replace_key(TrustStore(state_dir), plan, via=via, audit=audit, actor=actor)
    except pairing.KeyReplaceError as e:
        if move is not None:
            move.undo()   # nothing changed: the board's data stays where it was
        raise BoardStepError(said_of(e), e.kind) from None
    except BaseException:
        if move is not None:
            move.undo()   # known_hosts' lock held elsewhere, a Ctrl+C: no change, so no copies stay either
        raise
    try:
        paired = device.paired
        if plan.key_changed:
            paired = framework_key_logs_in(state_dir, plan.new.host, plan.new.port, device.user)
        try:
            moved = TrustedDevices(state_dir).replace(device.device_id, plan.new.host, plan.new.port, device.user,
                                                      plan.new_key, via=via, paired=paired, label=device.label)
        except Exception:  # noqa: BLE001 - known_hosts holds the change; the record is added again by the person
            moved = None
    finally:
        if move is not None:
            # the change is made (known_hosts holds the new key): only now the old ID's copies go, also when a Ctrl+C
            # ends the login test, so no second copy of the board's data stays
            change.data = move.finish()
    if plan.address_changed:
        from orchestrator.runtime.profile import ProfileStore
        try:
            ProfileStore(state_dir).set_address(plan.new_device_id if move is not None else device.device_id,
                                                plan.new.store_form)
        except (OSError, ValueError):
            pass  # the probe's address is set again by the next probe
    return moved, paired


# --- stored boards (device list) -------------------------------------------------------------------------------------

SYSTEM_KEYS = ("OS", "OS_ID", "OS_VERSION_ID", "ARCH", "LIBC", "LIBC_VERSION", "INIT_SYSTEM", "SOC_MODEL")


def device_rows(state_dir: Path) -> List[Dict[str, Any]]:
    """The stored (probed) boards as `llmcf device list` shows them: label, address, system facts of the probe, deploy
    settings (or the note that they are damaged), the deployed runtime build and the recorded tier of the framework's
    key on the board ("key_tier", remote/key_tiers.py; "" when none was recorded)."""
    from orchestrator.runtime.device.package import DeviceRuntimeStore
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    from orchestrator.runtime.device.steps import measured_limits_facts
    from orchestrator.runtime.device.trusted import TrustedDevices
    from orchestrator.runtime.profile import ProfileError, ProfileStore
    store = ProfileStore(Path(state_dir))
    trusted = TrustedDevices(Path(state_dir))
    rows = []
    for device_id in store.list_devices():
        info = store.device_info(device_id)
        try:
            profile = store.load_device(device_id)
        except ProfileError:
            profile = None
        try:
            settings: Dict[str, Any] = DeploySettings.from_dict(store.load_deploy_settings(device_id)).as_dict()
        except (SettingsError, ValueError):
            settings = {"problem": "damaged; set them again"}
        record = DeviceRuntimeStore(Path(state_dir), device_id).record()
        system = {k: profile.get(k) for k in SYSTEM_KEYS} if profile is not None else None
        rows.append({"device_id": device_id, "label": info.get("label"), "address": info.get("address"),
                     "system": system, "deploy": settings,
                     "deployed": {k: record.get(k) for k in ("build_id", "deployed_at", "install")} if record
                     else None, "key_tier": trusted.key_tier(device_id),
                     "limits": measured_limits_facts(Path(state_dir), device_id)})
    return rows


def boards_overview(state_dir: Path) -> List[Dict[str, Any]]:
    """Every board the person has, once: the stored boards (device_rows) and the trusted boards (trusted_rows) merged
    by their device ID (both derive it from the board's host key). Each entry: device_id, label, trusted (the trusted
    row or None), stored (the stored row or None); sorted by label."""
    merged: Dict[str, Dict[str, Any]] = {}
    for row in device_rows(state_dir):
        merged[row["device_id"]] = {"device_id": row["device_id"], "label": row.get("label") or row["device_id"],
                                    "trusted": None, "stored": row}
    for row in trusted_rows(state_dir):
        entry = merged.setdefault(row["device_id"], {"device_id": row["device_id"], "label": row["label"],
                                                     "trusted": None, "stored": None})
        entry["trusted"] = row
        entry["label"] = row["label"]   # the person's own name for the board wins
    return sorted(merged.values(), key=lambda e: (str(e["label"]).lower(), e["device_id"]))


# --- deploy settings (device settings) --------------------------------------------------------------------------

# A person's consent in the audit log (actor "user"; RuntimeError when it cannot be written: without its record there
# is no consent, and the caller changes nothing): the one writer of orchestrator/remote/pairing.py.
from orchestrator.remote.pairing import record_consent  # noqa: E402 - kept under this module's name
from orchestrator.utils.said import joined, said_of, say


def load_settings(store: Any, device_id: str):
    """The board's deploy settings (DeploySettings); SettingsError or ValueError when the stored file is damaged."""
    from orchestrator.runtime.device.settings import DeploySettings
    return DeploySettings.from_dict(store.load_deploy_settings(device_id))


def settings_to_change(store: Any, device_id: str, *, may_replace: Callable[[str, str, str], bool]):
    """(settings, replaced) that `llmcf device settings` and the Boards window change: the stored ones; or, when the
    stored file is damaged ("damaged; set them again") and the person said yes to DAMAGED_QUESTION
    (`may_replace(reason, full path, size)`), the defaults with replaced=True: nothing of the damaged file is read as
    a setting, and it is overwritten only when the new settings are saved. BoardStepError ("damaged") otherwise."""
    from orchestrator.Core.deletion import size_text
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    try:
        return load_settings(store, device_id), False
    except (SettingsError, ValueError) as e:
        reason = said_of(e)
    path = Path(store.deploy_settings_path(device_id))
    try:
        size = size_text(path.stat().st_size)
    except OSError:
        size = "?"
    if not may_replace(reason, str(path), size):
        raise BoardStepError(say("brd.settings_damaged", device=device_id, why=reason), "damaged",
                             detail=reason)
    return DeploySettings(), True


def change_settings(store: Any, device_id: str, profile: Any, current: Any, changes: Dict[str, Any], *,
                    may_use_sudo: Callable[[], bool], record_sudo_consent: Callable[[], None],
                    stamp: Callable[[], str], record_clock_answer: Optional[Callable[[str], None]] = None,
                    record_groups_answer: Optional[Callable[[str], None]] = None):
    """`llmcf device settings DEVICE --install/--user/--port/--model/--kv-cache/--server-account/--device-groups`:
    applies `changes` (field -> value; kv_cache None means automatic) to `current` and saves them. Choosing the systemd
    unit needs a board whose probe reports systemd and the person's yes to SUDO_QUESTION (`may_use_sudo()`), written to
    the audit log first (`record_sudo_consent()`, which raises when it cannot: nothing is changed then). SettingsError
    for a value that does not pass; BoardStepError (no_systemd, sudo_declined, not_saved) otherwise. A changed answer
    for the board's clock (clock_from_pc yes or no) is written to the audit log first (`record_clock_answer(answer)`,
    which raises when it cannot: nothing is changed then) and gets the time of the answer; a changed answer for the
    groups of the GPU and the NPU (device_groups) is written there first in the same way (`record_groups_answer`).
    Returns the saved settings."""
    new = current.changed(**changes)   # SettingsError for a value that does not pass
    if new.clock_from_pc != current.clock_from_pc and new.clock_from_pc is not None:
        if record_clock_answer is None:
            raise BoardStepError(say("brd.clock_person"),
                                 "clock_unrecorded")
        record_clock_answer(new.clock_from_pc)
        new = replace(new, clock_answered_at=stamp())
    if new.device_groups != current.device_groups and new.device_groups is not None:
        if record_groups_answer is None:
            raise BoardStepError(say("brd.groups_person"), "groups_unrecorded")
        record_groups_answer(new.device_groups)
    if new.install == "systemd" and new.sudo_confirmed_at is None:
        init = profile.get("INIT_SYSTEM") if profile is not None else None
        if init != "systemd":
            raise BoardStepError(say("brd.device_no_systemd", device=device_id,
                                     init=init or say("brd.no_init")), "no_systemd", init=init or "")
        if not may_use_sudo():
            raise BoardStepError(say("brd.unit_confirm"), "sudo_declined")
        record_sudo_consent()
        new = replace(new, sudo_confirmed_at=stamp())
    try:
        store.save_deploy_settings(device_id, new.as_dict())
    except (OSError, ValueError) as e:
        raise BoardStepError(say("brd.not_saved", why=said_of(e)), "not_saved", error=e) from None
    return new


# --- reaching a stored board (device runtime deploy|verify|prune --on-device) ------------------------------------

def board_address(store: Any, device_id: str) -> Tuple[str, int]:
    """(host, port) of a stored board from its stored address; ValueError when it has none or it is not
    host[:port]."""
    from orchestrator.runtime.device.devices import board_address as stored_address
    return stored_address(store, device_id)


def connect_stored(state_dir: Path, device_id: str, host: str, port: int, user: str,
                   password: Optional[str] = None, *, step: str = "",
                   on_client: Optional[Callable[[Any], None]] = None, cancel: Any = None,
                   on_event: Optional[Callable[[Any], None]] = None, signer: Any = None, chooser: Any = None,
                   mode: str = "private", audit: Any = None, via: str = "",
                   output_dirs: Sequence[Path] = ()) -> Tuple[Any, Any]:
    """(board session, host key) of the stored board `device_id` at host:port as `user`: the logged-in RemoteSession
    (orchestrator/remote/session.py; RemoteShell runs the steps over it). Its host key must be the trusted one the
    board was probed with (the device ID derives from it), at this login and at every login after a network drop, so a
    step never reaches another machine at the same address; while the board's network is gone the session waits for
    it (N5; `on_event` gets its events, `cancel`, a session.CancelToken, ends the wait at once). A `password` is the
    person's one-time password (OneTimePassword credentials: used for this session's logins only, never stored) and
    installs the framework's key once, with `signer`, the caller's framework signer (board_ops.resolve_signer: a
    BoardSigner, or `lambda: board_ops.framework_signer(framework)`, looked up only when a password pairs the board;
    None only for a caller without any framework). `step` names the contact for Mojo's record of the board (W1). The
    caller closes the session (`on_client` gets it at once, so a Cancel can close it). `chooser`, `mode`, `audit` and
    `via`: the person's choice of a key tier for a board that cannot take the root-owned key line (remote/pairing.py
    pair), the switch to OpenSSH included: it changes the board's port and host key, so after it the board's data
    moves to its new device ID (adopt_switched_board, the "tested on" records in the builds below `output_dirs`), its
    record follows, and the step stops with BoardStepError "switched" (it ran over Dropbear): the person runs it
    again.
    `mode` is the framework mode of the caller's framework (Core/config_manager.py framework_mode; every caller with a
    framework passes it): in enterprise mode a board whose key sits on the Dropbear tier or the home gate is refused
    after the login (BoardStepError "weaker_tier", its text names the ways on), nothing runs there."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.session import KeyOnly, OneTimePassword, RemoteSession, SessionFailure, Stopped
    from orchestrator.remote import reasons
    from orchestrator.utils import ssh_trust
    state_dir = Path(state_dir)
    _need_paramiko()
    credentials = OneTimePassword(password) if password else KeyOnly()
    # the board this step means is always compared: a missing device ID matches no key (as before)
    session = RemoteSession(Endpoint(host, port), user, state_dir, credentials=credentials,
                            expect_device_id=str(device_id or ""), cancel=cancel, on_event=on_event)
    try:
        session.open()
    except Stopped:
        raise BoardStepError(say("brd.contact_cancelled"), "cancelled") from None
    except SessionFailure as failed:
        e = failed.error
        if failed.kind == "key_read":   # unreachable, no SSH server, a broken known_hosts file
            # the failure's own error, or the failure itself when it wraps none
            raise unreachable_error(e if e is not None else failed, host, port, state_dir=state_dir,
                                    device_id=device_id, step=step, mode=mode) from None
        if failed.kind == "key_changed":
            _note(state_dir, device_id, step, reasons.HOST_KEY_CHANGED)
            raise BoardStepError(str(ssh_trust.HostKeyChanged(host, port)), "host_key_changed",
                                 reason=reasons.HOST_KEY_CHANGED) from None
        if failed.kind == "not_trusted":
            raise BoardStepError(say("brd.not_trusted", host=host, port=port,
                                     command="llm-cli scan"), "not_trusted") from None
        if failed.kind == "other_device":
            raise BoardStepError(say("brd.other_device", host=host, port=port,
                                     device=device_id), "other_device") from None
        # the login: authentication, network, a host key that changed meanwhile
        code = reasons.classify(e) if e is not None else None
        if e is not None and code not in (None, reasons.AUTH_FAILED):
            raise unreachable_error(e, host, port, state_dir=state_dir, device_id=device_id, step=step,
                                    mode=mode) from None
        if code == reasons.AUTH_FAILED:
            _note(state_dir, device_id, step, reasons.AUTH_FAILED)
        # none of the four reasons: shown as it is, never relabelled as a refused login
        raise BoardStepError(say("brd.login", user=user, host=host,
                                 why=e if e is not None else failed), "login_failed",
                             reason=code or "", error=e) from None
    if on_client is not None:
        on_client(session)
    if password:
        from orchestrator.runtime.device import own_pairing
        try:
            from orchestrator.runtime.device import board_ops
            # the person's writer: the framework's key, installed once, with llmcf's command gate (board_ops.py)
            # the caller's framework signer (board_ops.resolve_signer; None only for a caller without a framework)
            from orchestrator.runtime.profile import stored_access
            # the board's stored probe proposes a tier; the board's facts read now decide (pairing.pair)
            paired = own_pairing.pair_board(session.client, state_dir, board_ops.pairing_bundle(signer, state_dir),
                                            device_id=str(device_id or ""), key=session.key, password=password,
                                            chooser=chooser, mode=mode, audit=audit, via=via,
                                            switch=chooser is not None, host=host, port=port, user=user,
                                            access=stored_access(state_dir, device_id))
            from orchestrator.runtime.device.trusted import record_key_tier
            if not getattr(paired, "own", False) or paired.made:   # an account in use keeps its recorded tier
                record_key_tier(state_dir, device_id, getattr(paired, "tier", ""))
        except ssh_trust.HostKeyError as e:
            session.close()
            raise BoardStepError(said_of(e), "key_install", error=e) from None
        if getattr(paired, "endpoint", None) is not None:   # the switch to OpenSSH: reached at the new sshd now
            session.close()
            switch = adopt_switched_board(state_dir, device_id, host, user, paired, via=via or "cli", audit=audit,
                                          actor=via, output_dirs=output_dirs)
            raise BoardStepError(switched_text(switch), "switched", device_id=switch.new_id, port=switch.port)
        if getattr(paired, "made", False):   # this session is still the person's, and so are the step's settings
            session.close()
            raise BoardStepError(own_account_text(own_pairing.ACCOUNT), "own_account",
                                 account=own_pairing.ACCOUNT)
    # enterprise mode refuses a board whose framework key sits on a weaker tier at every use (trusted.tier_refusal)
    from orchestrator.runtime.device.trusted import tier_refusal
    refusal = tier_refusal(state_dir, device_id, mode, session)
    if refusal:
        session.close()
        raise BoardStepError(refusal, "weaker_tier")
    _note(state_dir, device_id, step, "")   # reached and logged in: a recorded problem ends
    # what every contact does: the board's clock (set only with the person's standing yes) and the framework's accounts
    from orchestrator.runtime.device import contact
    contact.on_contact(session, state_dir, str(device_id or ""), via=via or "contact",
                           audit=audit if audit is not None else (lambda: device_audit(None, state_dir)))
    return session, session.key


def remember_board(state_dir: Path, host: str, port: int, user: str, key: Any, *, via: str, audit: Any,
                   actor: str, label: Optional[str] = None):
    """After a login to a board with the framework's key (a deploy; a verify only checks) whose host key `key` the
    person trusted: its trusted record, so AI tools may name it (each deploy is still confirmed by the person). `label`
    None keeps the board's name. Never fails the caller's work."""
    from orchestrator.runtime.device.trusted import record_trusted_device
    return record_trusted_device(Path(state_dir), host, port, user, key, via=via, paired=True, audit=audit,
                                 actor=actor, label=label)


def pair_by_code(state_dir: Path, board: Any, code: str, *, signer: Any = None, via: str, audit: Any,
                 on_session: Optional[Callable[[Any], None]] = None):
    """The person's pairing of a board by the code its hardware probe shows (`llmcf deploy devices pair-code` and the
    Boards window's Pair by code...): the framework's pairing content (remote/pair_pake.pairing_content with the
    caller's framework signer, board_ops.pairing_bundle: the same content pairing's root step installs), a pairing
    offer of the way pake (the session's record), the exchange with the person's `code`, and the one end of every
    pairing, remote/pairing.py complete_pairing(), with the host keys the board proved, once the board said that its
    root step went through (it may take minutes; `on_session` gets what ends the wait when it is closed). Returns
    pair_pake.PairedByCode; pair_pake.PakeError (with its kind) when the exchange failed, pairing.PairingRefused when
    the core refused (no signing key: no-key; a root step that failed or was skipped: its reason)."""
    from orchestrator.remote import pair_pake
    from orchestrator.runtime.device import board_ops
    content = pair_pake.pairing_content(state_dir, board_ops.pairing_bundle(signer, state_dir))
    return pair_pake.pair_by_code(board, code, content, state_dir=state_dir, via=via, audit=audit,
                                  on_session=on_session)


def paired_by_code_lines(paired: Any, lang: Optional[str] = None) -> List[str]:
    """What the CLI and the GUI tell the person after a pairing by code, in `lang` (utils/l10n_pairing.py; None: the
    UI language): the board, how many host keys it proved, its device ID and the address it is reached at."""
    from orchestrator.utils.localization import ui_text
    result, done = paired.result, paired.done
    lines = [ui_text("pairing.code.done", lang, board=result.board.label, count=len(done.fingerprints),
                     device_id=done.device_id)]
    if done.address:
        lines.append(ui_text("pairing.code.address", lang, address=done.address))
    return lines


def device_audit(framework: Any, state_dir: Path):
    """The tool audit log for the person's decisions about a board: the framework's registry's log, else the per-user
    audit.db opened with its key, as `llmcf` opens it when the framework is not booted; None when it cannot be opened
    (the person's decision itself still holds)."""
    audit = getattr(getattr(framework, "tool_registry", None), "audit", None)
    if audit is not None:
        return audit
    try:
        from orchestrator.Core.vault_key import audit_key
        from orchestrator.store_service.records_switch import person_audit
        return person_audit(state_dir, lambda: audit_key(None, Path(state_dir)))
    except Exception:  # noqa: BLE001 - the record is still written; the trust itself was the person's
        return None


def remember_deployed(state_dir: Path, host: str, port: int, user: str, key: Any, *, via: str, actor: str,
                      label: Optional[str] = None, audit: Any = None, framework: Any = None):
    """After a successful deploy of a build to a board whose host key the person trusted in this channel's question
    (`llmcf deploy run`, the Deployment tab): its trusted record (remember_board), audited as the CLI audits it. `audit`
    is the audit log or a function that opens it (called only now); None takes device_audit (the registry's log, else
    the per-user one). `key` None (a deploy started without the key of its question) reads the key the board presents
    now and records it only when the framework's known_hosts knows it. Never fails the deploy: None when nothing was
    written."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import TrustStore
    state_dir = Path(state_dir)
    if key is None:
        try:
            check = TrustStore(state_dir).check(Endpoint(host, int(port)))
        except Exception:  # noqa: BLE001 - unreachable now: the next deployment records it
            return None
        if not check.known:
            return None
        key = check.key
    if audit is None:
        audit = device_audit(framework, state_dir)
    elif callable(audit) and not hasattr(audit, "record"):
        try:
            audit = audit()
        except Exception:  # noqa: BLE001 - the record itself is the person's
            audit = None
    return remember_board(state_dir, host, int(port), user, key, via=via, audit=audit, actor=actor, label=label)


# --- the switch to OpenSSH of a board the person reaches with its password -------------------------------------------

@dataclass
class BoardSwitch:
    """What adopt_switched_board did after the switch to `server`: the board's trusted record at its new SSH server
    (`device`, None when it could not be written), its device IDs before and after (the ID derives from the host key,
    which every SSH server has its own of) and where its data went (`data`: board_move.MovedData, None when the ID stays
    or there was nothing to move)."""
    device: Any
    old_id: str
    new_id: str
    port: int
    server: str = "openssh"
    data: Any = None


def adopt_switched_board(state_dir: Path, old_device_id: str, host: str, user: str, outcome: Any, *, via: str,
                         audit: Any = None, actor: str = "", label: Optional[str] = None,
                         output_dirs: Sequence[Path] = ()) -> BoardSwitch:
    """After the person's switch of the board's SSH server (remote/pairing.py switch_server: a PairOutcome with the
    new server's `endpoint`, host `key`, which the person trusted in the switch, and `tier`, and the `other` server):
    the board is reached there from now on. Its
    data moves from `old_device_id` to the new device ID (P6, board_move.py: stored probe, deploy settings, deployed
    runtime, deploy record, "tested on" in the builds below `output_dirs`; copied and checked first, the old copies go
    after the record changed), its trusted record follows (the old board's label and user, the new port and key,
    paired), and its key tier and the other server are recorded. When the framework's own account was
    made there as well (`outcome.made`), record and deploy settings name it. The person's step only."""
    from orchestrator.runtime.device import own_pairing
    from orchestrator.runtime.device.trusted import TrustedDevices, record_key_tier, record_trusted_device
    from orchestrator.runtime.profile import ProfileStore, device_id_for_host_key
    from orchestrator.utils import ssh_trust
    state_dir = Path(state_dir)
    endpoint, key = outcome.endpoint, outcome.key
    new_id = device_id_for_host_key(ssh_trust.fingerprint(key))
    store = TrustedDevices(state_dir)
    old = store.get(old_device_id) if old_device_id else None
    move = None
    if old_device_id and old_device_id != new_id:
        from orchestrator.runtime.device.board_move import BoardDataMove, BoardMoveError
        move = BoardDataMove(state_dir, old_device_id, new_id, output_dirs=output_dirs)
        try:
            move.stage()
        except BoardMoveError as e:
            raise BoardStepError(said_of(e), "not_moved", what=e.what) from None
    switch = BoardSwitch(device=None, old_id=old_device_id, new_id=new_id, port=int(endpoint.port),
                         server="dropbear" if getattr(outcome, "tier", "") == "dropbear" else "openssh")
    try:
        if old is not None:
            try:
                switch.device = store.replace(old.device_id, endpoint.host, endpoint.port,
                                              own_pairing.signs_in_as(outcome, old.user or user), key,
                                              via=via, paired=True, label=old.label)
            except Exception:  # noqa: BLE001 - known_hosts holds the new key; the record is added again below
                switch.device = None
        if switch.device is None:
            switch.device = record_trusted_device(state_dir, endpoint.host, endpoint.port,
                                                  own_pairing.signs_in_as(outcome, user), key, via=via,
                                                  paired=True, label=label, audit=audit, actor=actor or via)
    finally:
        if move is not None:
            switch.data = move.finish()   # the record holds the new key: only now the old ID's copies go
    tier = getattr(outcome, "tier", "") or "root"
    record_key_tier(state_dir, new_id, tier)
    other = getattr(outcome, "other", None)
    store.note_ssh_server(new_id, other.as_dict() if other is not None else None)
    if getattr(outcome, "made", False):
        switch.device = own_pairing.keep(state_dir, endpoint.host, endpoint.port, key, own_pairing.ACCOUNT, via=via,
                                         audit=audit, label=label) or switch.device
    try:
        ProfileStore(state_dir).set_address(new_id, endpoint.store_form)
    except (OSError, ValueError):
        pass  # the probe's address is set again by the next probe
    return switch


def own_account_text(account: str) -> str:
    """The person's line after a step that started with their account and gave the framework its own."""
    return say("brd.own_account", account=account)


def server_switched_text(switch: BoardSwitch) -> str:
    """The person's line after their own switch of the board's SSH server (ssh_switch_step.py)."""
    return say("brd.server_switched", server=say(f"pair.server.{switch.server}"), port=switch.port,
               device_id=switch.new_id)


def switched_text(switch: BoardSwitch) -> str:
    """The person's line after a switch that ended a step (connect_stored, a deploy)."""
    if switch.data is not None and switch.data.moved:
        return say("brd.switched_moved", port=switch.port, device_id=switch.new_id, old_id=switch.old_id)
    return say("brd.switched", port=switch.port, device_id=switch.new_id)


class PersonPairer:
    """The person's pairing for a deploy over a one-time password (DeploymentManager deploy_package's `pairer`,
    RemoteSession.pair): remote/pairing.py pair with the person's TierChooser, the framework `mode`, the board's
    stored probe as proposal, the switch to OpenSSH and, unless `ask_own` is False (a package with Docker images),
    the question for the framework's own account, its outcome kept in `outcome`. Only the person's channels make
    one (deploy_build); no module an AI can reach imports this one."""

    def __init__(self, state_dir: Path, host: str, port: int, user: str, *, chooser: Any, mode: str, audit: Any,
                 via: str, device_id: str = "", key: Any = None, ask_own: bool = True, label: Optional[str] = None):
        self.state_dir, self.host, self.port, self.user = Path(state_dir), host, int(port), user
        self.chooser, self.mode, self.audit, self.via, self.device_id = chooser, mode, audit, via, device_id
        self.key, self.ask_own, self.label = key, ask_own, label
        self.outcome: Any = None

    def __call__(self, client: Any, bundle: Any, password: str) -> Any:
        from orchestrator.runtime.device import own_pairing
        from orchestrator.runtime.profile import stored_access
        self.outcome = own_pairing.pair_board(client, self.state_dir, bundle, device_id=self.device_id, key=self.key,
                                              password=password, chooser=self.chooser, mode=self.mode,
                                              audit=self.audit, via=self.via, host=self.host, port=self.port,
                                              user=self.user, switch=True, label=self.label,
                                              ask=self.ask_own and self.key is not None,
                                              access=stored_access(self.state_dir, self.device_id))
        return self.outcome


# --- the deploy of a build (deploy run, the Deployment tab's Deploy) -----------------------------------------------

@dataclass
class BuildDeploy:
    """What deploy_build did: `package` the ZIP that went to the board (made now from the build, or the one given;
    None when it could not be made), `package_error` why it could not be made (a DeployError with its reason and next
    step; nothing was deployed then), `result` the deploy's DeployResult (None without a package) and `device` the
    board's trusted record written after a successful deploy (None: not written)."""
    package: Optional[Path] = None
    package_error: Optional[Exception] = None
    result: Any = None
    device: Any = None


def deploy_build(framework: Any, manager: Any, endpoint: Any, user: str, *, source: Any = None,
                 package: Optional[Path] = None, profile: str = "", docker: bool = False,
                 containers: Optional[Sequence[str]] = None, credentials: Any = None, label: Optional[str] = None, kv_cache: Optional[str] = None, wait: Optional[float] = None,
                 on_event: Optional[Callable[[Any], None]] = None, cancel: Any = None, key: Any = None,
                 bind_key: bool = True, via: str, actor: str, state_dir: Any = None,
                 output_dir: Optional[Path] = None, audit: Any = None,
                 remember: Optional[Callable[[Any], Any]] = None,
                 on_step: Callable[[str], None] = lambda _kind: None, chooser: Any = None,
                 mode: Optional[str] = None, runtime: bool = True) -> BuildDeploy:
    """The deploy of a build to a board, one core step for `llmcf deploy run` and the Deployment tab's Deploy and
    Deploy existing package... (the questions, the trust of a new host key, the password and the rendering stay with
    each). The person's step only: no AI-reachable module imports this one (the AI deploys with deploy_to_device).

    1. The package (`on_step("package")`): `package` as it is, else made from `source` (a build folder or a model file)
       for the target `profile` by make_package: `docker` packs the container images (air-gap) under the image name
       of package_docker_config (`containers`: the ones the person chose in the Deployment tab's container table; None:
       every one, as `llmcf deploy package --docker`), `kv_cache` names the KV cache in the start command, a `.rkllm`
       model takes the runtime of its line along unless `runtime` is off, and `cancel` stops it between its steps;
       written to `output_dir` (None: the configured output folder, package_folder). A package that cannot be made
       comes back as `package_error`; nothing is deployed then.
    2. The deploy (`on_step("deploy")`): DeploymentManager.deploy_package to `endpoint` as `user` with `credentials`
       (OneTimePassword: the person's one-time password, used for this deploy's logins only and never kept; KeyOnly or
       None: the framework's key), waiting `wait` seconds for a board whose network dropped (None: the deploy's
       default), with `on_event` its events and `cancel` (remote/session.py CancelToken) its cancel, which also holds
       the deploy's SSH session. With `bind_key` and a `key` the board must present exactly that key (the one the
       person was shown); without, the framework's known_hosts decides.
    3. After a successful deploy, the board's trusted record: `remember(key)` when the caller writes it, else
       remember_deployed (`state_dir` the per-user folder or a function that names it, asked only then; None: the
       framework's; `label` None keeps the board's name; `audit` an audit log or a function that opens it, None: the
       CLI's audit log).

    A one-time password with `chooser` (remote/pairing.py TierChooser: the CLI's prompt, the GUI's questions) pairs a
    board that cannot take the root-owned key line with the person's choice of a key tier, as a scan does
    (PersonPairer; `mode` None: the framework's own mode). After the switch to OpenSSH the deploy stops (it ran over
    Dropbear), the board's data and record move to its new sshd (adopt_switched_board) and `device` is that record;
    the result's reason says to deploy again there.

    When that pairing gave the framework its own account on the board (own_pairing.py), or the question at the first
    sign-in to a board paired with the probe kit or by code did, the package is deployed as that account at once:
    the board's record names it. A package with Docker images needs an account
    that may use Docker, which the framework's own may not: nothing is asked for it, and on a board where that account
    is in use it runs over the person's account and password.

    A package with Docker images (`docker`, or `package` carrying them) for a board whose stored probe measured less
    than 2 GB of memory is refused before anything is packaged or uploaded (docker_refusal, as `package_error`); a
    board never probed is left to deploy.sh, which measures it there (Core/docker_offer.py). In the same way a
    model for an NPU is refused for a board whose stored probe speaks against it (npu_refusal; a finished package: by
    the deploy itself, which also probes the board anew before it uploads such a model)."""
    from orchestrator.Core.deployment_manager import DeployError, make_package, package_carries_images, package_folder
    done = BuildDeploy(package=Path(package) if package is not None else None)
    stop = getattr(cancel, "is_set", None)
    with_docker = package_carries_images(done.package) if done.package is not None else bool(docker)
    if with_docker:
        refusal = docker_refusal(framework, state_dir, endpoint)
        if refusal is not None:
            done.package_error = refusal
            return done
    if done.package is None:
        refusal = npu_refusal(framework, state_dir, source, endpoint, user, docker=with_docker, runtime=runtime)
        if refusal is not None:
            done.package_error = refusal
            return done
    if done.package is None:
        on_step("package")
        try:
            extra: Dict[str, Any] = {"containers": containers} if containers is not None else {}
            if not runtime:
                extra["runtime"] = False
            done.package = make_package(manager, framework, source, profile, docker,
                                        Path(output_dir) if output_dir is not None else package_folder(framework),
                                        kv_cache=kv_cache, cancelled=stop, **extra)
        except DeployError as e:
            done.package_error = e
            return done
    on_step("deploy")
    options: Dict[str, Any] = {"port": int(endpoint.port), "password": getattr(credentials, "password", None),
                               "cancelled": stop, "on_event": on_event}
    if callable(getattr(cancel, "hold", None)):
        options["on_client"] = cancel.hold
    if wait is not None:
        options["wait_seconds"] = wait
    if bind_key and key is not None:
        from orchestrator.utils import ssh_trust
        options["expect_fingerprint"] = ssh_trust.fingerprint(key)
    from orchestrator.runtime.device import own_pairing
    from orchestrator.runtime.profile import device_id_for_host_key
    from orchestrator.utils import ssh_trust
    password = getattr(credentials, "password", None)
    given = state_dir() if callable(state_dir) else state_dir
    folder = Path(given or getattr(getattr(framework, "config", None), "user_state_dir", None) or ".")
    old_id = device_id_for_host_key(ssh_trust.fingerprint(key)) if key is not None else ""
    pairer = None
    if password and own_pairing.in_use(folder, old_id):
        options["pair"] = False   # the person's account for this deploy only: the framework's own stays in use
    elif password and chooser is not None:
        if mode is None:
            from orchestrator.Core.config_manager import framework_mode
            mode = framework_mode(getattr(framework, "config", None))
        pairer = PersonPairer(folder, endpoint.host, int(endpoint.port), user, chooser=chooser, mode=mode,
                              audit=audit, via=via, device_id=old_id, key=key, ask_own=not with_docker, label=label)
        options["pairer"] = pairer
    elif not password:
        from orchestrator.runtime.device import board_ops
        if not with_docker:
            own_pairing.first_sign_in(
                folder, lambda: board_ops.pairing_bundle(lambda: board_ops.framework_signer(framework), folder),
                key=key, host=endpoint.host, port=int(endpoint.port), user=user, chooser=chooser, audit=audit, via=via,
                label=label)
        user = own_pairing.login_user(folder, key, user, None)
    done.result = manager.deploy_package(done.package, endpoint.host, user, **options)
    if pairer is not None and getattr(pairer.outcome, "made", False) and pairer.outcome.endpoint is None:
        # that pairing gave the framework its own account and ended the deploy before the upload: now as that account
        user = own_pairing.ACCOUNT
        done.result = manager.deploy_package(done.package, endpoint.host, user,
                                             **{**options, "password": None, "pairer": None})
    if pairer is not None and getattr(pairer.outcome, "endpoint", None) is not None:
        # the switch to OpenSSH: the board's data and record move to its new sshd; deploy again there
        try:
            from orchestrator.Core.artifact_output import artifact_folders
            dirs = artifact_folders(framework) if framework is not None else ()
        except Exception:  # noqa: BLE001 - the "tested on" records stay; everything else moves
            dirs = ()
        switch = adopt_switched_board(pairer.state_dir, pairer.device_id, endpoint.host, user, pairer.outcome,
                                      via=via, audit=audit, actor=actor, label=label, output_dirs=dirs)
        done.device = switch.device
        done.result.reason = switched_text(switch)
        return done
    if done.result.success:
        if remember is not None:
            done.device = remember(key)
        else:
            folder = state_dir() if callable(state_dir) else state_dir
            if folder is None:
                folder = getattr(getattr(framework, "config", None), "user_state_dir", None)
            if folder:
                done.device = remember_deployed(Path(folder), endpoint.host, endpoint.port, user, key, via=via,
                                                actor=actor, label=label, audit=audit, framework=framework)
    return done


def _state_folder(framework: Any, state_dir: Any) -> Any:
    """The per-user folder: `state_dir` (or what the function it is names), else the framework's."""
    folder = state_dir() if callable(state_dir) else state_dir
    return folder or getattr(getattr(framework, "config", None), "user_state_dir", None)


def npu_refusal(framework: Any, state_dir: Any, source: Any, endpoint: Any, user: str, *, docker: bool = False,
                runtime: bool = True) -> Optional[Exception]:
    """Why the build or model file `source` may not go to the board (a DeployError with the step that probes the board
    again), or None: the board's stored probe shows no NPU or chip the model's format runs on, or, for a `.rkllm`
    model whose package brings no runtime (`runtime` off), a runtime of the other line (Core/npu_fit.py). With Docker
    images the container's own runtime counts. A source that cannot be read is left to the packaging, which says
    why."""
    from orchestrator.Core import rkllm_runtime
    from orchestrator.Core.build_formats import NPU_FORMATS
    from orchestrator.Core.deployment_manager import DeployError, package_folder, resolve_model_artifact, \
        resolve_package_source
    from orchestrator.Core.npu_fit import board_profile, model_refusal
    from orchestrator.Core.rkllm_models import file_model
    try:
        path = resolve_model_artifact(resolve_package_source(framework, source, package_folder(framework)))
        model = None if docker else file_model(path)
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    fmt = path.suffix.lower().lstrip(".")
    profile = board_profile(_state_folder(framework, state_dir), endpoint.host, endpoint.port) \
        if fmt in NPU_FORMATS else None
    if profile is None:
        return None
    if runtime and rkllm_runtime.for_model(model) is not None:
        model = None   # the package brings the runtime the model needs
    why = model_refusal(fmt, model, profile)
    if why is None:
        return None
    return DeployError(why, code="not_supported").with_steps(("board.probe", {"host": endpoint.host, "user": user}))


def docker_refusal(framework: Any, state_dir: Any, endpoint: Any) -> Optional[Exception]:
    """Why a package with Docker images may not go to the board at `address` (a DeployError carrying the next step
    "deploy.package" of orchestrator/utils/next_steps), or
    None: Core/docker_offer.py's rule over the memory of the board's stored probe (`state_dir` the per-user folder or
    a function that names it; None: the framework's). A board the store does not know, or whose probe holds no memory,
    is not refused here: deploy.sh measures it on the board."""
    from orchestrator.Core.deployment_manager import DeployError
    from orchestrator.Core.docker_offer import docker_offer
    from orchestrator.runtime.device.devices import stored_profile
    folder = _state_folder(framework, state_dir)
    profile = stored_profile(folder, endpoint.host, endpoint.port) if folder else None
    if profile is None:
        return None
    offer = docker_offer(profile.int_value("RAM_TOTAL_MB"))
    if not offer.refused:
        return None
    return DeployError(offer.text + " Nothing was packaged or uploaded.",
                       code="not_supported").with_steps("deploy.package")


# --- older builds on the board (device runtime prune --on-device) ------------------------------------------------

@dataclass
class BoardPrune:
    """What the board holds besides its active build: the install folder, the person's deletion list (None: nothing
    to list), the builds a running program uses (never listed) and the build that was active before."""
    root: str
    plan: Any
    busy: List[str]
    previous: Optional[str]


def previous_build(state_dir: Path, device_id: str) -> Optional[str]:
    from orchestrator.runtime.device.package import DeviceRuntimeStore
    return str(DeviceRuntimeStore(Path(state_dir), device_id).record().get("previous") or "")[:16] or None


def list_board_builds(shell: Any, state_dir: Path, device_id: str) -> BoardPrune:
    """Reads the older runtime builds on the board (never the active one; one a running program uses is named but not
    listed) as the person's deletion list: full path on the board, folder name, size, what each is."""
    from orchestrator.runtime.device.engine_place import RuntimePlace
    from orchestrator.runtime.device.package import DeviceRuntimeStore
    from orchestrator.runtime.device.remote import board_cleanup_plan, older_builds, read_facts
    previous = previous_build(state_dir, device_id)
    record = DeviceRuntimeStore(Path(state_dir), device_id).record()
    root = RuntimePlace.of_record(read_facts(shell).home, record).root
    builds = older_builds(shell, root)
    return BoardPrune(root=root, plan=board_cleanup_plan(builds, root, previous),
                      busy=[b.build_id16 for b in builds if b.in_use], previous=previous)


def remove_board_builds(shell: Any, accepted: Any, prune: BoardPrune, device_id: str, audit: Any):
    """Removes exactly the builds the person ticked and confirmed (in the GUI or at a terminal; never an AI) for good,
    a board has no trash. The list is read from the board again first; the removal is audited before anything goes.
    Returns a deletion.DeletionResult; PlanChanged, PermissionError or RuntimeError when nothing was removed."""
    from orchestrator.runtime.device.remote import remove_older_builds
    return remove_older_builds(shell, accepted, root=prune.root, device_id=device_id, previous=prune.previous,
                               audit=audit)


# --- the framework's own OpenSSH settings (DESIGN round 25 Q4) --------------------------------------------------

SSH_BLOCK_QUESTION = "Write these settings into the framework's own SSH settings file?"
SSH_KNOWINGLY_QUESTION = "These lines connect through another computer or run a command (see above). Add them anyway?"


@dataclass(frozen=True)
class SshBlockPlan:
    """The person's change of one Host block of the framework's own SSH settings file (orchestrator/remote/
    ssh_config.py; every OpenSSH call reads it with -F): `host` the block's Host argument, `old` and `new` its option
    lines (empty: there is none / it goes), `refused` the lines the file may not hold (ssh_config.LineProblem, with
    the reason: nothing is written while there is one), `knowingly` the ProxyJump and ProxyCommand lines the person
    says yes to after reading what they do (ssh_config.Knowingly), `text` the file's text the plan was made from (a
    change made meanwhile is refused as stale)."""
    host: str
    old: Tuple[str, ...]
    new: Tuple[str, ...]
    refused: Tuple[Any, ...]
    knowingly: Tuple[Any, ...]
    text: str
    # The block is already these lines, with a ProxyJump or ProxyCommand no yes of the person covers yet (a hand edit,
    # or a file from before the yes was kept): the person's knowing yes accepts them as they are.
    pending_yes: bool = False

    @property
    def unchanged(self) -> bool:
        return self.old == self.new


def ssh_settings(state_dir: Path) -> Tuple[Path, str]:
    """(the file, its text) of the framework's own SSH settings: `llmcf deploy ssh-config show` and the Boards window's
    SSH settings... (the file is created, private to this account, when it is missing, as every OpenSSH call does)."""
    from orchestrator.remote import ssh_config
    path = ssh_config.ensure(Path(state_dir))
    return path, ssh_config.read(Path(state_dir))


def plan_ssh_block(state_dir: Path, host: str, lines: Sequence[str]) -> SshBlockPlan:
    """The change of `host`'s block to `lines` (option lines such as "ProxyJump jump.example"; none removes the block),
    checked line by line (ssh_config.check_lines; a ProxyJump also against the file's path). BoardStepError kind
    ssh_host for a Host argument OpenSSH would not read."""
    from orchestrator.remote import ssh_config
    host = (host or "").strip()
    if not ssh_config.valid_host(host):
        raise BoardStepError(say("brd.ssh_host", host=repr(host)), "ssh_host")
    path = ssh_config.ensure(Path(state_dir))
    text = ssh_config.read(Path(state_dir))
    new = tuple(line.strip() for line in lines if line and line.strip() and not line.strip().startswith("#"))
    check = ssh_config.check_lines(new, jump_path=ssh_config.argument(path))
    old = tuple(ssh_config.block_lines(text, host) or ())
    pending = bool(check.knowingly) and old == new and \
        ssh_config.block_digest(host, new) not in ssh_config.accepted_digests(Path(state_dir))
    return SshBlockPlan(host, old, new, tuple(check.refused), tuple(check.knowingly), text, pending)


def ssh_block_lines(plan: SshBlockPlan) -> List[str]:
    """What the person reads before saying yes (the CLI prints these; the Boards window shows the same facts): the
    block now and after the change, every refused line with its reason, and what each ProxyJump or ProxyCommand line
    does."""
    lines = [f"Host {plan.host}, now: " + ("; ".join(plan.old) if plan.old else "no settings"),
             f"Host {plan.host}, after the change: " + ("; ".join(plan.new) if plan.new else "no settings (the block "
                                                                                           "goes)")]
    lines += [f"Refused: {problem.text()}" for problem in plan.refused]
    lines += [f"{item.line}: {item.what}" for item in plan.knowingly]
    return lines


def save_ssh_block(state_dir: Path, plan: SshBlockPlan, *, via: str, knowingly: bool = False, audit: Any = None,
                   actor: str = "") -> Path:
    """Writes the planned block into the framework's own SSH settings file (atomically, readable by this account
    only) and audits it (the person's channels only: PermissionError for any other `via`; no module an AI can reach
    imports this one). BoardStepError kinds: ssh_refused (a refused line; facts["problems"]), ssh_knowingly (a
    ProxyJump or ProxyCommand without the person's knowing yes), ssh_unchanged, ssh_stale (the file changed since the
    plan was made). The audit row names no host: the number of lines and whether a jump or a command is among them."""
    from orchestrator.remote import ssh_config
    from orchestrator.utils.actors import is_person
    from orchestrator.utils.atomic import write_private
    from orchestrator.utils.file_lock import file_lock
    if not is_person(via):
        raise PermissionError(say("brd.ssh_person"))
    if plan.refused:
        lines = [p.text() for p in plan.refused]
        raise BoardStepError(say("brd.ssh_line", lines=joined(lines, by="semicolon")), "ssh_refused",
                             problems=lines)
    if plan.knowingly and not knowingly:
        raise BoardStepError(say("brd.ssh_jump"),
                             "ssh_knowingly")
    state_dir = Path(state_dir)
    # The same lines again, with a ProxyJump or ProxyCommand the person has not said yes to yet (a hand edit, or a
    # file from before the framework kept the yes): the person's knowing yes accepts them as they are.
    accepting = plan.pending_yes
    if plan.unchanged and not accepting:
        raise BoardStepError(say("brd.ssh_same", host=plan.host), "ssh_unchanged")
    path = ssh_config.ensure(state_dir)
    with file_lock(state_dir / ".ssh_config.lock"):
        if ssh_config.read(state_dir) != plan.text:
            raise BoardStepError(say("brd.ssh_stale"), "ssh_stale")
        if not accepting:
            write_private(path, ssh_config.with_block(plan.text, plan.host, plan.new))
        if plan.knowingly:   # the person's knowing yes to exactly these lines (prepare() refuses any other)
            ssh_config.record_accepted(state_dir, plan.host, plan.new)
    ssh_config.ensure(state_dir)   # private to this account (an ACL on Windows), as the framework key
    from orchestrator.remote.pairing import _open_audit
    log = _open_audit(audit)
    if log is not None:
        try:
            log.record(actor or via, "ssh_config_changed", "framework", "ask", "ok",
                       arguments={"lines": len(plan.new), "removed": not plan.new,
                                  "jump_or_command": bool(plan.knowingly), "accepted_as_is": accepting},
                       approved=True, extra={"confirm_channel": confirm_channel(via), "answer": "accepted"})
        except Exception:  # noqa: BLE001 - the file holds the person's change; the log reports its own failure
            pass
    return path


def import_ssh_block(host: str, home_config: Optional[Path] = None) -> List[str]:
    """The person-only import (round 25 Q4): the option lines of `host`'s Host block in the person's own ~/.ssh/config
    (`home_config`; tests give their own file), read only. The caller shows them and writes them through plan_ssh_block
    and save_ssh_block with the same checks; Include and Match are not followed. BoardStepError kind ssh_import_none
    when the file has no Host block naming `host` exactly, ssh_import_unreadable when it cannot be read."""
    from orchestrator.remote import ssh_config
    path = Path(home_config) if home_config is not None else Path.home() / ".ssh" / "config"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise BoardStepError(say("brd.ssh_none"), "ssh_import_none") from None
    except OSError as e:
        raise BoardStepError(say("brd.ssh_unread", why=e.strerror or e), "ssh_import_unreadable",
                             error=e) from None
    lines = ssh_config.in_home_config(text, host)
    if not lines:
        raise BoardStepError(say("brd.ssh_no_block", host=host), "ssh_import_none")
    return lines



# --- the board's clock: the person's standing answer and the set by hand (runtime/device/board_clock.py) -------------

def ask_clock_once(store: Any, device_id: str, ask: Callable[[], Optional[bool]], *, audit: Any, via: str,
                   stamp_now: Optional[Callable[[], str]] = None) -> Optional[bool]:
    """After a pairing in the person's channel: asks board_clock.CLOCK_QUESTION once (`ask()`: True yes, False no,
    None not answered: asked again after the next pairing) when the board's deploy settings hold no answer yet, and
    writes the answer to the audit log and the settings. Returns the answer stored (None: nothing stored). Never
    raises."""
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    try:
        current = DeploySettings.from_dict(store.load_deploy_settings(device_id))
    except (SettingsError, ValueError, OSError):
        return None   # damaged settings are set again in the board's settings first
    if current.clock_from_pc is not None:
        return None
    try:
        answer = ask()
    except Exception:  # noqa: BLE001 - no answer is no answer
        answer = None
    if answer is None:
        return None
    return change_clock_answer(store, device_id, bool(answer), audit=audit, via=via, stamp_now=stamp_now)


def change_clock_answer(store: Any, device_id: str, yes: bool, *, audit: Any, via: str,
                        stamp_now: Optional[Callable[[], str]] = None) -> Optional[bool]:
    """The person's standing answer for this board's clock (`llmcf device settings --clock-from-pc`, the Boards
    window, the question after a pairing), written to the audit log first and then to its deploy settings. None
    when it could not be saved."""
    from orchestrator.runtime.device import board_clock
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    try:
        current = DeploySettings.from_dict(store.load_deploy_settings(device_id))
        new = replace(current, clock_from_pc="yes" if yes else "no",
                      clock_answered_at=(stamp_now or (lambda: board_clock.stamp(time.time())))())
        # without its record in the audit log there is no answer (record_consent raises: nothing is saved)
        record_consent(audit, CLOCK_CONSENT[0], {"device": device_id, "answer": new.clock_from_pc},
                       CLOCK_CONSENT[1], channel=confirm_channel(via))
        store.save_deploy_settings(device_id, new.as_dict())
    except (SettingsError, ValueError, OSError, RuntimeError):
        return None
    return yes


def set_clock_by_hand(session: Any, state_dir: Path, device_id: str, *, via: str, audit: Any):
    """The person's one set by hand (their channel asked board_clock.SET_QUESTION first): reads the clock, sets it
    whatever the offset, writes the set to the audit log and the board's clock record. board_clock.ClockState with
    set_run (its result says whether it worked)."""
    from orchestrator.runtime.device import board_clock
    from orchestrator.runtime.device.board_root import SHORT_MINUTES, root_on
    reading = board_clock.read(session.run)
    if reading is not None:
        board_clock.save_record(Path(state_dir), device_id, board_clock.reading_record(reading))
    when = time.time()
    with root_on(session, SHORT_MINUTES):
        done = board_clock.set_clock(session.run, when)
    board_clock.record_set(Path(state_dir), device_id, reading, done, via=via, audit=audit, actor="user", when=when,
                           reason="by-hand")
    if done.ok:
        board_clock.save_record(Path(state_dir), device_id, {"warning": ""})
    return board_clock.ClockState(reading, done)

__all__ = ["BoardPrune", "CLOCK_CONSENT", "GROUPS_CONSENT", "ask_clock_once", "change_clock_answer",
           "set_clock_by_hand", "BoardStepError", "DAMAGED_QUESTION", "SUDO_QUESTION", "SYSTEMD_CONSENT",
           "UNTRUSTED_CONSENT", "UNTRUSTED_QUESTION", "add_trusted_board", "board_address", "boards_overview",
           "change_settings", "check_board_entry", "connect_stored", "device_rows", "list_board_builds",
           "load_settings", "not_known_error", "previous_build", "read_host_key", "record_consent", "remember_board",
           "remove_board_builds", "remove_trust", "board_files_plan", "remove_board_files", "settings_to_change",
           "trusted_rows", "unreachable_error",
           "BoardChange", "CHANGE_QUESTION", "change_board", "change_lines", "framework_key_logs_in",
           "moved_lines", "plan_board_change", "BuildDeploy", "BoardSwitch", "PersonPairer",
           "adopt_switched_board", "server_switched_text", "switched_text",
           "deploy_build", "device_audit", "remember_deployed",
           "SSH_BLOCK_QUESTION", "SSH_KNOWINGLY_QUESTION", "SshBlockPlan", "import_ssh_block", "plan_ssh_block",
           "save_ssh_block", "ssh_block_lines", "ssh_settings"]
