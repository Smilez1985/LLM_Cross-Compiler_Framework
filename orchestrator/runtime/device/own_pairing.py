#!/usr/bin/env python3
"""
The question at pairing whether the framework gets its own account on the board (DESIGN, decision rounds 163 to 165),
the one place for every way of pairing, in the CLI and the GUI.

pair_board() is remote/pairing.py pair() plus that question: after a pairing with the person's password whose key tier
has root (OpenSSH or Dropbear) it asks once, "No" as the default, and with a yes own_sign_in.set_up makes the account.
A board paired with the probe kit or by code told the framework neither an account nor a password, so first_sign_in()
asks at the first sign-in there and then for the person's password, once.

A board where the framework already signs in as its own account keeps doing so: a step the person runs there with
their own account and password installs no key. Only a new scan with the password offers to set the account up again.

Only the person's channels call this (it imports remote/pairing.py). Every answer and every step is written to the
audit log, without the password, an account's or a host's name.
"""

import logging
from pathlib import Path
from typing import Any, Optional

from orchestrator.remote import gate, own_account, pairing
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.runtime.device import board_root, own_sign_in
from orchestrator.runtime.device.own_sign_in import OwnSignIn, SetUpFailed
from orchestrator.utils import ssh_trust
from orchestrator.utils.actors import confirm_channel
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import said_of

logger = logging.getLogger(__name__)
ACCOUNT = own_account.ACCOUNT


def in_use(state_dir: Path, device_id: str) -> bool:
    """Whether the framework signs in to this board as its own account (its trusted record says so)."""
    from orchestrator.runtime.device.trusted import DeviceStoreError, TrustedDevices
    try:
        device = TrustedDevices(Path(state_dir)).get(device_id) if device_id else None
    except (DeviceStoreError, OSError, ValueError):
        return False
    return device is not None and device.user == ACCOUNT


def login_user(state_dir: Path, key: Any, user: str, password: Optional[str]) -> str:
    """The account a step signs in with: the person's `user`, but without a password the framework's own on a board
    where it has one (its key opens nothing else there)."""
    from orchestrator.runtime.profile import device_id_for_host_key
    if password or key is None or not in_use(Path(state_dir), device_id_for_host_key(ssh_trust.fingerprint(key))):
        return user
    return ACCOUNT


def signs_in_as(paired: Any, user: str) -> str:
    """The account the framework signs in with after the pairing `paired`: its own, or the person's `user`."""
    return ACCOUNT if getattr(paired, "own", False) else user


def keep(state_dir: Path, host: str, port: int, key: Any, user: str, *, via: str, audit: Any,
         label: Optional[str] = None) -> Any:
    """Writes `user` as the account of the board with the host key `key`: its trusted record and its deploy settings.
    Called as soon as the board has changed, so a later failure never loses which account the framework has there."""
    from orchestrator.runtime.device.settings import DeploySettings, SettingsError
    from orchestrator.runtime.device.trusted import record_trusted_device
    from orchestrator.runtime.profile import ProfileStore, device_id_for_host_key
    device_id, store = device_id_for_host_key(ssh_trust.fingerprint(key)), ProfileStore(Path(state_dir))
    try:
        settings = DeploySettings.from_dict(store.load_deploy_settings(device_id))
        if settings.ssh_user != user:
            store.save_deploy_settings(device_id, settings.changed(ssh_user=user).as_dict())
    except (SettingsError, ValueError, OSError) as e:   # root, or damaged settings: the board's settings set it again
        logger.warning("The board's deploy settings keep their account (%s).", type(e).__name__)
    return record_trusted_device(Path(state_dir), host, port, user, key, via=via, paired=True, label=label,
                                 audit=pairing._open_audit(audit), actor=via, change_account=True)


def _say(chooser: Any, key: str, **values: Any) -> None:
    chooser.tell([ui_text(key, chooser.lang, **values)])


def _make(state_dir: Path, bundle: gate.GateBundle, *, tier: str, host: str, port: int, user: str, key: Any,
          password: str, chooser: Any, audit: Any, via: str) -> Optional[OwnSignIn]:
    """After the person's yes: the account on the board at host:port, over a login with the person's `password` alone
    (the framework's key would lead into the gate). None when it was not made; the person reads why."""
    from orchestrator.runtime.profile import device_id_for_host_key
    device_id = device_id_for_host_key(ssh_trust.fingerprint(key))

    def note(step: str, reason: str) -> None:
        pairing._step(audit, via, "board_own_account", {"step": step, "tier": tier},
                      "error" if reason else "ok", reason)

    def make(client: Any, vault: Any, replace: bool) -> OwnSignIn:
        return own_sign_in.set_up(ParamikoTransport(client).run, bundle, vault, tier=tier, host=host, port=port,
                                  state_dir=Path(state_dir), device_id=device_id, password=password, replace=replace,
                                  record=note)

    def steps() -> OwnSignIn:
        try:
            pairing.record_consent(pairing._open_audit(audit), "board_own_account",
                                   {"step": "asked", "tier": tier, "device": device_id},
                                   "the framework's own account on a board", channel=confirm_channel(via))
        except Exception:  # noqa: BLE001 - without its record there is no consent
            raise SetUpFailed("own-audit") from None
        try:
            vault = board_root.vault_of(Path(state_dir))
        except Exception:  # noqa: BLE001 - whatever keeps the vault shut: a password nobody keeps is of no use
            vault = None
        if vault is None or getattr(vault, "storage_error", None) is not None:
            note("vault", "own-no-vault")
            raise SetUpFailed("own-no-vault")
        try:
            client = own_sign_in.person_login(host, port, user, Path(state_dir), password)
        except Exception as e:  # noqa: BLE001 - refused, or the network: nothing was changed yet
            logger.info("The sign-in for the framework's own account failed (%s).", type(e).__name__)
            note("person-signed-in", "own-person")
            raise SetUpFailed("own-person") from None
        try:
            try:
                return make(client, vault, False)
            except SetUpFailed as failed:
                if failed.reason != "own-other-key" or not chooser.agree(ui_text("pairing.own.replace", chooser.lang,
                                                                               account=ACCOUNT)):
                    raise
                return make(client, vault, True)
        finally:
            client.close()

    try:
        own = steps()
    except SetUpFailed as failed:
        _say(chooser, "pairing.own.failed", account=ACCOUNT, user=user, reason=said_of(failed))
        return None
    text = ui_text("pairing.own.password", chooser.lang, account=ACCOUNT)
    if own.memory_only:
        text += "\n\n" + ui_text("pairing.own.memory_only", chooser.lang)
    chooser.show_password(text, own.password)
    _say(chooser, "pairing.own.done", account=ACCOUNT, user=user)
    if own.left:
        _say(chooser, "pairing.own.left", user=user, reason=gate.reason_text(own.left))
    return own


def _question(chooser: Any, key: str, tier: str, user: str) -> bool:
    text = ui_text(key, chooser.lang, account=ACCOUNT, user=user)
    if tier == own_sign_in.key_tiers.TIER_DROPBEAR:
        text += "\n\n" + ui_text("pairing.own.dropbear", chooser.lang)
    return bool(chooser.agree(text))


def pair_board(client: Any, state_dir: Path, bundle: Any = None, *, device_id: str, key: Any, user: str, host: str,
               port: int, password: str, chooser: Any = None, audit: Any = None, via: str = "", again: bool = False,
               ask: bool = True, label: Optional[str] = None, **options: Any) -> Any:
    """pairing.pair() for the board `device_id` with the host key `key`, then the question; the PairOutcome says with
    `own` that the framework signs in as its own account from now on (`made`: made in this pairing). `ask` False: no
    question (a package with Docker images runs over the person's account). `again`: the person's scan, which offers to
    set up an account that is in use again. After the switch to OpenSSH the caller moves the board's data to its new
    device ID first and then calls keep(); otherwise it is kept here."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    state_dir = Path(state_dir)
    if user == ACCOUNT or in_use(state_dir, device_id):
        tier = TrustedDevices(state_dir).key_tier(device_id)
        kept = pairing.PairOutcome("own", tier=tier or "own")
        kept.own = True
        if not again or chooser is None or bundle is None or user == ACCOUNT or tier not in own_sign_in.TIERS \
                or not _question(chooser, "pairing.own.again", tier, user):
            return kept
        if _make(state_dir, bundle, tier=tier, host=host, port=port, user=user, key=key, password=password,
                 chooser=chooser, audit=audit, via=via) is not None:
            kept.made = True
            keep(state_dir, host, port, key, ACCOUNT, via=via, audit=audit, label=label)
            return kept
        if own_sign_in.signs_in(host, port, state_dir):
            return kept   # nothing was changed on the board: the account goes on as it was
        ask = False   # it is gone: the framework needs the person's account again
        keep(state_dir, host, port, key, user, via=via, audit=audit, label=label)
    paired = pairing.pair(client, state_dir, bundle, password=password, chooser=chooser, audit=audit, via=via,
                          host=host, port=port, user=user, **options)
    tier = getattr(paired, "tier", "")
    if not ask or chooser is None or bundle is None or tier not in own_sign_in.TIERS \
            or not _question(chooser, "pairing.own.ask", tier, user):
        return paired
    moved = getattr(paired, "endpoint", None)
    at, new_key = (moved.port, paired.key) if moved is not None else (port, key)
    if _make(state_dir, bundle, tier=tier, host=host, port=at, user=user, key=new_key, password=password,
             chooser=chooser, audit=audit, via=via) is not None:
        paired.own = paired.made = True
        if moved is not None:
            _own_fallback(paired, state_dir, bundle, host=host, user=user, password=password,
                          mode=str(options.get("mode") or "private"))
        if moved is None:
            keep(state_dir, host, port, key, ACCOUNT, via=via, audit=audit, label=label)
    return paired


def _own_fallback(paired: Any, state_dir: Path, bundle: gate.GateBundle, *, host: str, user: str, password: str,
                  mode: str) -> None:
    """After a switch to OpenSSH in the same pairing: a Dropbear that keeps running gets the new account's key line
    too, so it stays a fallback the framework can use. What fails here only leaves the record without one."""
    from dataclasses import replace
    from orchestrator.Core import board_passwords
    from orchestrator.remote import key_tiers
    from orchestrator.remote.openssh_switch import RUNNING
    from orchestrator.runtime.profile import device_id_for_host_key
    other = getattr(paired, "other", None)
    if other is None or other.state != RUNNING:
        return
    works = False
    try:
        if key_tiers.allowed(key_tiers.TIER_DROPBEAR, mode):
            own_password = board_passwords.read(board_root.vault_of(state_dir),
                                                device_id_for_host_key(ssh_trust.fingerprint(paired.key))) or ""
            client = own_sign_in.person_login(host, paired.endpoint.port, user, state_dir, password)
            try:
                way = own_sign_in.OwnKey(ssh_trust.client_key(state_dir)[1], bundle, password, own_password)
                works = way.back_on_dropbear(ParamikoTransport(client).run) and \
                    own_sign_in.signs_in(host, other.port, state_dir)
            finally:
                client.close()
    except Exception as e:  # noqa: BLE001 - the pairing itself is done
        logger.info("The board's Dropbear did not get the new account's key line (%s).", type(e).__name__)
    paired.other = replace(other, signs_in=works)


def first_sign_in(state_dir: Path, bundle: Any, *, key: Any, host: str, port: int, user: str, chooser: Any,
                  audit: Any, via: str, label: Optional[str] = None) -> bool:
    """Before the first sign-in with the framework's key to a board paired with the probe kit or by code: the question,
    and with a yes the person's password for `user`, once. True when the framework signs in as its own account now.
    A board that is no such board, or that the framework signed in to before, is asked nothing. `bundle` is a function:
    the signing key is looked up only after a yes."""
    from orchestrator.remote.trust import TrustStore
    from orchestrator.runtime.device.trusted import TrustedDevices
    from orchestrator.runtime.profile import device_id_for_host_key
    if chooser is None or key is None or user == ACCOUNT:
        return False
    state_dir, fp = Path(state_dir), ssh_trust.fingerprint(key)
    pin = TrustStore(state_dir).pinned(fp, key.get_name())
    try:
        known = TrustedDevices(state_dir).get(device_id_for_host_key(fp)) is not None
    except Exception:  # noqa: BLE001 - an unreadable record: nothing is asked on a guess
        return False
    if known or pin is None or pin["tier"] not in own_sign_in.TIERS \
            or not _question(chooser, "pairing.own.ask", pin["tier"], user):
        return False
    password = chooser.board_password(ui_text("pairing.own.board_password", chooser.lang, user=user))
    if not password:
        _say(chooser, "pairing.own.no_password", user=user)
        return False
    if _make(state_dir, bundle(), tier=pin["tier"], host=host, port=port, user=user, key=key, password=password,
             chooser=chooser, audit=audit, via=via) is None:
        return False
    keep(state_dir, host, port, key, ACCOUNT, via=via, audit=audit, label=label or pin.get("label") or None)
    return True


__all__ = ["ACCOUNT", "first_sign_in", "in_use", "keep", "login_user", "pair_board", "signs_in_as"]
