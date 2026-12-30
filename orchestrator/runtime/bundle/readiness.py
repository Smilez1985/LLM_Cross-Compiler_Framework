#!/usr/bin/env python3
"""
The board's root readiness for llmcf-install (the maintainer's decision: a board must be able to run the bundle's root
steps; whatever llmcf-install needs is set up like any other dependency, after the person's yes, with the plan shown
first). One implementation for every channel: `llmcf bundle deploy` and `llmcf bundle prepare-root`, the Board bundle
window (its Prepare root... button and the deploy that stops before the root actions), and the MCP tool bundle_deploy,
which only reads the check (an AI never sets anything up: no tool module calls setup or remove).

What llmcf-install needs, read without root and without a password (gate operation bundle-ready, gate_ops.py):
sudo on the board; the framework's signer files root-owned in /etc/llmcf (pairing's root-owned key line puts them
there, never this module); llmcf-install itself at a fixed root-owned place (gate_ops.FIXED_HELPER) with the sha256 of
the bundle's own llmcf-install; and a sudoers drop-in (gate_ops.DROPIN, mode 0440, checked with visudo -cf before it is
moved in) that lets the board account run only that program, only with its actions, without a password.

setup (gate operation bundle-ready-setup) sets up only what is missing, as root once: through the board account's sudo
(sudo -n, or the person's one-time password on stdin), or, on a board without sudo, through su with root's password on
stdin (only in private mode: enterprise mode keeps its rules, OpenSSH with sudo, never the Dropbear tier or the home
gate), installing sudo with the board's package manager first (openssh_switch's known package managers; an unknown
distribution is refused before anything runs). A password is never in an argv, a log or the audit log. remove (gate
operation bundle-ready-remove) removes exactly the drop-in and the program at their fixed paths, after a separate yes.

Afterwards bundle-root runs llmcf-install from that fixed root-owned place through the drop-in (sudo -n), never from
the account's own folders, which closes the check-then-run gap of the user-owned .run folder; a bundle carrying another
llmcf-install updates the fixed program only through the same plan and yes. Standard library only.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from orchestrator.runtime.bundle import gate_ops
from orchestrator.utils.said import joined, say

FIXED_HELPER = gate_ops.FIXED_HELPER
DROPIN = gate_ops.DROPIN
# What the separate yes of the readiness's removal removes, exactly (never their folders: llmcf's other root-owned
# files live next to the program).
REMOVE_PATHS = (DROPIN, FIXED_HELPER)
WAYS = ("sudo", "su")

_WORDS = {
    "sudo": ("yes", "no"), "rootway": ("nopass", "password", "window", "none"), "su": ("yes", "no"),
    "signers": ("root", "none"), "account": ("ok", "bad"), "helper": ("same", "other", "absent", "unsafe"),
    "dropin": ("yes", "old", "window", "no"), "family": ("debian", "fedora", "suse", "arch", "alpine", "unknown"),
    "dietpi": ("yes", "no"),
}
_MANAGERS = ("apt-get", "dnf", "zypper", "pacman", "apk")

# The missing pieces and the reason words of the board (their sentences: missing_text, reason_text).
MISSING_PIECES = ("sudo", "signers", "helper", "helper-update", "dropin", "dropin-update")
REASONS = ("via", "bundle", "account", "home", "no-sudo", "no-su", "su-refused", "no-manager", "no-package-db",
           "lists", "install", "no-signer", "needs-password", "sudo-refused", "no-bundle", "tmp", "not-signed",
           "helper-sha", "helper-changed", "sudo", "no-visudo", "sudoers", "dropin", "enterprise-su", "unknown")
QUESTION = ("Set up the root readiness of board {board} now, as listed above? It changes only what is missing, as root "
            "once; nothing else on the board is changed.")
REMOVE_QUESTION = ("Remove the root readiness of board {board}: exactly {paths}? Bundles with root actions cannot run "
                   "them there afterwards until it is set up again.")
PASSWORD_SUDO = "The board account's password for sudo, for this setup only (never kept)"
PASSWORD_SU = "The board's root password for su, for this setup only (never kept; the board has no sudo yet)"


def missing_text(piece: str) -> str:
    """What a missing piece means (a word of MISSING_PIECES): the CLI, a window and the AI's facts use this sentence."""
    values = {"helper": {"helper": FIXED_HELPER}, "dropin": {"rule": DROPIN}}.get(piece.removesuffix("-update"), {})
    return say(f"harn.miss.{piece}", **values)


def reason_text(word: str) -> str:
    """What a reason word of the board means, in the person's words ("unknown" for one the framework does not know)."""
    if word == "no-signer":
        return say("harn.why.no-signer", how=say("harn.signers_how"))
    return say(f"harn.why.{word if word in REASONS else 'unknown'}")


@dataclass(frozen=True)
class Readiness:
    """What llmcf-install needs on a board, in fixed words (bundle-ready's answer); "unknown" where it did not say."""
    sudo: str = "unknown"
    rootway: str = "unknown"
    su: str = "unknown"
    signers: str = "unknown"
    account: str = "unknown"
    helper: str = "unknown"
    dropin: str = "unknown"
    family: str = "unknown"
    dietpi: str = "unknown"
    managers: Tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def parse(cls, text: str) -> "Readiness":
        words: Dict[str, str] = {}
        managers: List[str] = []
        for line in (text or "").splitlines():
            key, _, value = line.strip().partition("=")
            if key == "manager" and value in _MANAGERS:
                managers.append(value)
            elif key in _WORDS and value in _WORDS[key]:
                words[key] = value
        return cls(managers=tuple(dict.fromkeys(managers)), **{k: words.get(k, "unknown") for k in _WORDS})

    @property
    def manager(self) -> str:
        """The package manager sudo is installed with ("" when none the framework knows is there)."""
        from orchestrator.remote.openssh_switch import manager_for
        return manager_for(self)

    @property
    def ready(self) -> bool:
        return not self.missing()

    def missing(self) -> List[str]:
        """The missing pieces, words of MISSING_PIECES, in the order they are set up."""
        out = []
        if self.sudo != "yes":
            out.append("sudo")
        if self.signers != "root":
            out.append("signers")
        if self.helper in ("absent", "unsafe", "unknown"):
            out.append("helper")
        elif self.helper == "other":
            out.append("helper-update")
        if self.dropin == "old":
            out.append("dropin-update")
        elif self.dropin not in ("yes", "window"):
            out.append("dropin")
        return out

    def way(self, mode: Any = "private") -> str:
        """How root is reached once for the setup: sudo, su (a board without sudo, private mode only), or ""."""
        from orchestrator.remote.key_tiers import MODE_ENTERPRISE, normal_mode
        if self.sudo == "yes":
            return "sudo"
        if self.su == "yes" and normal_mode(mode) != MODE_ENTERPRISE:
            return "su"
        return ""

    def needs_password(self, mode: Any = "private") -> bool:
        """Whether the setup needs the person's one-time password (root's for su, the account's for sudo)."""
        return self.way(mode) == "su" or self.rootway not in ("nopass", "window")

    def problem(self, mode: Any = "private") -> str:
        """Why the setup cannot run on this board now ("" when it can): the reason in the person's words."""
        from orchestrator.remote.key_tiers import MODE_ENTERPRISE, normal_mode
        if self.account == "bad":
            return reason_text("account")
        if self.sudo != "yes":
            if normal_mode(mode) == MODE_ENTERPRISE:
                return say("harn.enterprise_sudo")
            if self.su != "yes":
                return reason_text("no-su")
            if not self.manager:
                return reason_text("no-manager")
        return ""

    def as_dict(self) -> Dict[str, Any]:
        """Fixed words only (what the audit log and an AI may read: no host, no account, no path)."""
        return {"ready": self.ready, "missing": self.missing(), "sudo": self.sudo, "signers": self.signers,
                "helper": self.helper, "dropin": self.dropin, "family": self.family, "managers": list(self.managers)}


def check(run: Callable[..., Any], sha256: str) -> Readiness:
    """bundle-ready over `run` (a board session's run): what llmcf-install needs, read without root."""
    from orchestrator.remote import gate
    result = run(gate.script("bundle-ready", sha256))
    return Readiness.parse(getattr(result, "out", "") or "")


def plan_lines(found: Readiness, *, version: str = "", mode: Any = "private") -> List[str]:
    """What the setup does on this board, in the person's words, before the yes (only what is missing)."""
    out = []
    missing = found.missing()
    if not missing:
        return [say("harn.plan.there_window" if found.dropin == "window" else "harn.plan.there", helper=FIXED_HELPER,
                    **({} if found.dropin == "window" else {"rule": DROPIN}))]
    way = found.way(mode)
    if "sudo" in missing and way == "su":
        from orchestrator.remote.openssh_switch import INSTALL_COMMANDS, PREPARE_COMMANDS
        manager = found.manager
        prepare = PREPARE_COMMANDS.get(manager, "")
        install = f"{INSTALL_COMMANDS.get(manager, '?')} sudo"
        out.append(say("harn.plan.sudo", commands=say("pair.plan.prepare", first=prepare, second=install) if prepare
                       else install))
    if "signers" in missing:
        out.append(say("harn.plan.signers", how=say("harn.signers_how")))
    if "helper" in missing or "helper-update" in missing:
        out.append(say("harn.plan.helper_replace" if "helper-update" in missing else "harn.plan.helper_put",
                       program=f"llmcf-install {version}".rstrip(), helper=FIXED_HELPER))
    if "dropin" in missing or "dropin-update" in missing:
        out.append(say("harn.plan.rule_replace" if "dropin-update" in missing else "harn.plan.rule_write", rule=DROPIN,
                       helper=FIXED_HELPER))
    if way == "sudo":
        out.append(say({"nopass": "harn.plan.root_nopass", "window": "harn.plan.root_window"}.get(
            found.rootway, "harn.plan.root_password")))
    out.append(say("harn.plan.after_window" if found.dropin == "window" else "harn.plan.after_rule"))
    return out


@dataclass(frozen=True)
class SetupDone:
    """What bundle-ready-setup did: `ok`, `reason` (a word of REASONS when not), `changed` (sudo, helper, dropin),
    `updated` (those of `changed` that replaced an older one: helper, dropin)."""
    ok: bool
    reason: str = ""
    changed: Tuple[str, ...] = ()
    updated: Tuple[str, ...] = ()

    def text(self) -> str:
        done = joined([self._changed(piece) for piece in self.changed], "comma")
        if self.ok:
            return say("harn.done.set_up", done=done) if done else say("harn.done.nothing")
        why = reason_text(self.reason)
        return say("harn.done.stopped", why=why, done=done) if done else say("harn.done.failed", why=why)

    def _changed(self, piece: str) -> str:
        if piece == "sudo":
            return say("harn.done.sudo")
        again = "_again" if piece in self.updated else ""
        return (say(f"harn.done.helper{again}", helper=FIXED_HELPER) if piece == "helper" else
                say(f"harn.done.rule{again}", rule=DROPIN))

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "reason": self.reason, "changed": list(self.changed), "updated": list(self.updated)}


_CHANGED = ("sudo", "helper", "dropin")


def _words(text: str, key: str) -> Dict[str, str]:
    for line in (text or "").splitlines():
        words = dict(w.split("=", 1) for w in line.split() if "=" in w)
        if key in words:
            return words
    return {}


def setup(run: Callable[..., Any], bundle_id: str, sha256: str, found: Readiness, *, mode: Any = "private",
          password: str = "") -> SetupDone:
    """bundle-ready-setup over `run`, after the person's yes: only what `found` says is missing. `password` is the
    person's one-time password (root's for su, the account's for sudo -S), sent on stdin only."""
    from orchestrator.remote import gate
    from orchestrator.remote.key_tiers import MODE_ENTERPRISE, normal_mode
    if any(ch in password for ch in "\r\n\0"):
        return SetupDone(False, "sudo-refused")
    way = found.way(mode)
    if not way:
        return SetupDone(False, "enterprise-su" if normal_mode(mode) == MODE_ENTERPRISE else "no-su")
    result = run(gate.script("bundle-ready-setup", way, found.manager or "-", bundle_id, sha256),
                 stdin=[(password + "\n").encode("utf-8")], timeout=1800.0)
    words = _words(getattr(result, "out", "") or "", "ready")
    changed = tuple(c for c in words.get("changed", "").split(",") if c in _CHANGED)
    updated = tuple(c for c in changed if (c == "helper" and found.helper == "other")
                    or (c == "dropin" and found.dropin == "old"))
    if words.get("ready") == "done":
        return SetupDone(True, "", changed, updated)
    reason = words.get("reason", "unknown")
    return SetupDone(False, reason if reason in REASONS else "unknown", changed, updated)


@dataclass(frozen=True)
class RemoveDone:
    ok: bool
    reason: str = ""
    removed: Tuple[str, ...] = ()

    def text(self) -> str:
        if not self.ok:
            return say("harn.gone.not", why=reason_text(self.reason))
        gone = {"dropin": DROPIN, "helper": FIXED_HELPER}
        return (say("harn.gone.done", paths=", ".join(gone[r] for r in self.removed)) if self.removed
                else say("harn.gone.nothing"))


def remove(run: Callable[..., Any], found: Readiness, *, mode: Any = "private", password: str = "") -> RemoveDone:
    """bundle-ready-remove over `run`, after the person's separate yes: exactly REMOVE_PATHS."""
    from orchestrator.remote import gate
    if any(ch in password for ch in "\r\n\0"):
        return RemoveDone(False, "sudo-refused")
    way = found.way(mode) or "sudo"
    result = run(gate.script("bundle-ready-remove", way), stdin=[(password + "\n").encode("utf-8")])
    words = _words(getattr(result, "out", "") or "", "removed")
    state = words.get("removed", "")
    if state == "unavailable" or not state:
        reason = words.get("reason", "unknown")
        return RemoveDone(False, reason if reason in REASONS else "unknown")
    return RemoveDone(True, "", tuple(w for w in state.split(",") if w in ("dropin", "helper")))


def declined_text(bundle_id: str, board: str, found: Optional[Readiness]) -> str:
    missing = joined([missing_text(m) for m in (found.missing() if found else ["helper", "dropin"])], "semicolon")
    return say("harn.declined", bundle=bundle_id, board=board, missing=missing)


__all__ = ["DROPIN", "FIXED_HELPER", "MISSING_PIECES", "PASSWORD_SU", "PASSWORD_SUDO", "QUESTION",
           "REASONS", "REMOVE_PATHS", "REMOVE_QUESTION", "Readiness", "RemoveDone", "SetupDone",
           "WAYS", "check", "declined_text", "missing_text", "reason_text", "plan_lines", "remove", "setup"]
