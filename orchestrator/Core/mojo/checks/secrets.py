#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Mojo check: the secrets store, how credentials are kept and the keyring,
and the passwords of the framework's own accounts on the boards
"""

from pathlib import Path
from typing import List

from orchestrator.Core.mojo.findings import Finding, Severity, _ok


SECRETS_WHY = ("Without a readable store no key or token can be used or changed (sign-in, Hugging Face, MCP "
               "tokens).")


def check_secrets(framework) -> List[Finding]:
    sm = getattr(framework, "secrets_manager", None)
    if sm is None:
        return [Finding("security", "secrets.store", Severity.ERROR, "The secrets store is not available.",
                        where="the secrets store", why=SECRETS_WHY, cannot="not_automatic")]
    refresh = getattr(sm, "refresh", None)
    if callable(refresh):
        refresh()  # a long-running GUI or MCP server: another process may have changed the store
    if getattr(sm, "_load_failed", False):
        reason = getattr(sm, "load_error", None)
        reason = f" ({reason})" if isinstance(reason, str) and reason else ""
        return [Finding("security", "secrets.store", Severity.ERROR,
                        f"The secrets store {sm.secrets_file} cannot be read; secrets cannot be changed.{reason}",
                        "Repair the file or move it aside and sign in again (llm-cli ditto login <provider>; "
                        "other tokens: llm-cli secrets set).", where=str(sm.secrets_file), why=SECRETS_WHY,
                        cannot="person")]
    findings = [_ok("security", "secrets.store", "Secrets store ready")]
    mode = getattr(sm, "storage_mode", None)
    if mode == "insecure":
        findings.append(Finding("security", "secrets.storage", Severity.WARN,
                                "The vault key is stored in a file next to the vault (secret_storage: insecure): "
                                "credentials are not encrypted at rest.",
                                "Use the OS keyring, a credential helper or a passphrase "
                                "(llm-cli ditto auth storage --use keyring|helper|passphrase).",
                                where=str(getattr(sm, "secrets_file", "") or "the secrets store"),
                                why="Anyone who can read your per-user folder can read your keys and tokens.",
                                cannot="person"))
    elif mode == "ephemeral":
        findings.append(Finding("security", "secrets.storage", Severity.INFO,
                                "Credentials are kept in memory only (secret_storage: ephemeral); nothing is stored."))
    if mode not in (None, "keyring"):
        return findings
    try:
        import keyring
        backend = type(keyring.get_keyring()).__module__ + "." + type(keyring.get_keyring()).__name__
        if any(name in backend.lower() for name in ("null", "fail", "plaintext")):
            findings.append(Finding("security", "secrets.keyring", Severity.WARN,
                                    f"The keyring backend ({backend}) does not protect secrets.",
                                    "Install a system keyring (e.g. gnome-keyring or KWallet), or choose a "
                                    "credential helper or a passphrase (llm-cli ditto auth storage --use ...).",
                                    where=f"the keyring backend {backend}",
                                    why="Secrets kept there are not protected by the operating system.",
                                    cannot="admin"))
    except Exception:
        pass
    return findings


def check_board_passwords(framework) -> List[Finding]:
    """The passwords of the framework's own accounts on the trusted boards: whether the vault holds each one, and a
    changed one that waits or that the board did not take. Reads names only, never a password, and contacts no board;
    an AI reads these lines too, so they name no account."""
    from orchestrator.runtime.device.board_accounts import overview
    from orchestrator.runtime.device.trusted import TrustedDevices
    from orchestrator.utils.next_steps import NextStep
    findings: List[Finding] = []
    vault = getattr(framework, "secrets_manager", None)
    if vault is None or getattr(vault, "_load_failed", False):
        return []   # check_secrets says so
    state_dir = getattr(getattr(framework, "config", None), "user_state_dir", None)
    if state_dir is None:
        return []
    store = TrustedDevices(Path(state_dir))
    for device in store.list():
        view = overview(store.state_dir, device.device_id, vault)
        code = f"devices.{device.device_id}.accounts.password"
        steps = (NextStep("board.accounts", {"device": device.device_id}),)
        problem = ("the vault holds no password for it" if view.password is False else
                   "the board took neither the new nor the old password of it" if view.refused else "")
        if view.own and problem:
            findings.append(Finding(
                "devices", code, Severity.WARN,
                f"Board {device.label}: the framework signs in as its own account there, but {problem}, so a deploy "
                "cannot open root. Mojo did not contact the board.",
                "Scan the board again with your own password: that sets the account up again.",
                where=device.address, why="A deploy installs as root, and this password opens root for its length.",
                cannot="person", steps=steps))
        elif view.waits:
            findings.append(Finding(
                "devices", code, Severity.INFO,
                f"Board {device.label}: a changed password of the framework's own account waits; the next contact with "
                "the board brings it there. Mojo did not contact the board.", where=device.address, steps=steps))
    return findings
