#!/usr/bin/env python3
"""
The person's writers of a board's trust (consolidation stage C, c2-remote-trust; MCP design 2.7, decision 2; DESIGN
round 10 Q5). Only the person's own channels call these: the GUI and the CLI, and the person's board and scan steps
behind them (orchestrator/runtime/device/person_steps.py, orchestrator/runtime/scan_steps.py). No module an AI can
reach imports this one: tests/test_remote_trust.py follows every import of the tool modules, the MCP server, Ditto and
the device service and fails when one reaches it, and tests/test_deploy_tools.py (WRITERS) and
tests/test_board_steps.py check the calls and the module name in that code.

- trust_presented_key(store, endpoint, key, *, via, audit, actor=""): stores a key the person confirmed in the
  framework's known_hosts (atomically, readable only by this user) and writes its audit row in the same step, so a key
  trusted before a login that then fails is audited too. PersonChannel(via, audit, actor) carries it for the
  deprecated DeploymentManager.trust_host, a thin delegate that trusts only with the person's channel (P5).
- first_use(store, check, *, ask, preset_fingerprint=None, via, audit, actor="", writer=None): the one decision of trust on first
  use behind `llmcf deploy run`, `llmcf scan --device` and the GUI's host-key question. A known key goes on, a changed
  key is refused, an unknown key is trusted only when it matches --trust-fingerprint or the person said yes (each
  channel asks in its own way, always with "No" as the default). Returns FirstUse(verdict, check).
- pair(client, state_dir): installs the framework's own SSH key on a board over a session the person logged in to with
  a one-time password (the fixed command of ssh_trust.install_public_key; its one value is the framework's own public
  key line).
- plan_replacement(store, record, new_endpoint=None, new_key=None) -> KeyReplacement and replace_key(store, plan, *,
  via, audit, actor=""): Q5, the person's change of a trusted board's mapping in the framework's known_hosts: a new
  host name or IP address (and port) and/or a new host key (pasted or read from the board, never typed). The plan holds
  the old and the new fingerprint for the person to compare; the change is written to the audit log before
  known_hosts changes (no record, no change), and it is refused when known_hosts changed since the plan was made.
- record_consent(audit, tool, arguments, detail, *, channel): a person's consent in the audit log (RuntimeError when
  it cannot be written: without its record there is no consent).
- The pairing during the hardware probe, one core for both ways (the probe kit's result file and the short-code PAKE):
  create_offer(state_dir, *, public_line, signers, pem, via, audit, way) -> PairingOffer (a one-time nonce, 24 hours),
  offer_problem(state_dir, nonce, way=), PairingResult (from_profile of a probe file's PAIR_* block, or built by the
  PAKE session) and complete_pairing(state_dir, result, *, via, audit, actor, probe_id, label) -> PairingDone, which
  pins the board's host keys (remote/trust.py PAIRED_FILE; first_use then trusts them without the question) and marks
  the board paired with its key tier. PairingRefused(kind) for everything it does not do; only cli and gui pair.

The primitives that write known_hosts and the board's authorized_keys (ssh_trust.trust_host_key, save_host_keys and
install_public_key) are looked up through orchestrator/utils/ssh_trust.py when they are called (tests replace them
there). Audit rows name a board by its device ID and fingerprint, never by its address (D0).
"""

import hashlib
import json
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Set, Tuple

from orchestrator.remote.address import Endpoint, stored_address, valid_host, valid_port
from orchestrator.remote.trust import PAIRING_WAYS, KeyCheck, TrustStore, device_id_for, host_entry, load_host_keys
from orchestrator.utils.actors import PERSON_ACTORS, confirm_channel, is_person
from orchestrator.utils.said import said_of, say

_LOCK = ".known_hosts.lock"


def _open_audit(audit: Any) -> Any:
    """The audit log, or None: `audit` is the log itself or a function that opens it (called only when a row is
    written, so a step that writes nothing never opens it)."""
    if callable(audit) and not hasattr(audit, "record"):
        try:
            return audit()
        except Exception:  # noqa: BLE001 - the step itself is the person's; its row is written where possible
            return None
    return audit


def _lock(store: TrustStore):
    from orchestrator.utils.file_lock import file_lock
    store.state_dir.mkdir(parents=True, exist_ok=True)
    return file_lock(store.state_dir / _LOCK)


# --- trust on first use ------------------------------------------------------------------------------------------

def trust_presented_key(store: TrustStore, endpoint: Endpoint, key: Any, *, via: str, audit: Any,
                        actor: str = "", pinned: bool = False) -> None:
    """Stores a host key the person confirmed (compared with the fingerprint shown, or given as --trust-fingerprint)
    for `endpoint` in the framework's known_hosts and writes the trust to the audit log in the same step (actor `actor`
    or `via`, confirm channel framework-<via>). The row is written whenever an audit log can be opened (`audit`: the log
    or a function that opens it); the trust itself never fails on its bookkeeping, as the board's record never did.
    `pinned`: a completed pairing pinned the key (the row's answer is "pinned", not the person's "accepted")."""
    from orchestrator.utils import ssh_trust   # looked up now: tests replace trust_host_key there
    with _lock(store):
        ssh_trust.trust_host_key(store.state_dir, endpoint.host, endpoint.port, key)
    log = _open_audit(audit)
    if log is None:
        return
    fp = ssh_trust.fingerprint(key)
    try:
        log.record(actor or via, "host_key_trusted", "external", "ask", "ok",
                   arguments={"device_id": device_id_for(fp), "fingerprint": fp, "key_type": key.get_name()},
                   approved=True, extra={"confirm_channel": confirm_channel(via),
                                         "answer": "pinned" if pinned else "accepted"})
    except Exception:  # noqa: BLE001 - logged by the audit log itself
        pass


# The person's own channels: the only `via` a PersonChannel takes.
PERSON_CHANNELS = tuple(sorted(PERSON_ACTORS))   # the person's own channels (utils/actors), named in messages


@dataclass(frozen=True)
class PersonChannel:
    """The person's channel as DeploymentManager.trust_host takes it (the deploy's trust step, `llmcf deploy run` and
    the Deployment tab): `via` (cli or gui), the audit log or a function that opens it, and the actor of its rows. Only
    the person's channels make one: no module an AI can reach imports this module (tests/test_remote_trust.py).
    trust_presented_key() is the one implementation above, with its audit row."""
    via: str
    audit: Any = None
    actor: str = ""

    def __post_init__(self) -> None:
        if not is_person(self.via):
            raise ValueError(f"a person's channel is one of {', '.join(PERSON_CHANNELS)}")

    def trust_presented_key(self, store: TrustStore, endpoint: Endpoint, key: Any, *, pinned: bool = False) -> None:
        trust_presented_key(store, endpoint, key, via=self.via, audit=self.audit, actor=self.actor, pinned=pinned)


@dataclass(frozen=True)
class FirstUse:
    """What trust on first use decided: `verdict` known (the key was trusted before), trusted (the person trusted it
    now), paired (a completed pairing during the hardware probe pinned this key: trusted without a question), changed
    (another key than the trusted one: refused), mismatch (not the --trust-fingerprint given) or declined (the person
    said no, or there was nobody to ask)."""
    verdict: str
    check: KeyCheck

    @property
    def trusted(self) -> bool:
        return self.verdict in ("known", "trusted", "paired")


# Who stores a key first_use trusted: (store, endpoint, key, pinned); the deploy's is DeploymentManager.trust_host with
# the channel's PersonChannel, which ends in trust_presented_key with the same audit row.
TrustWriter = Callable[[TrustStore, Endpoint, Any, bool], None]


def first_use(store: TrustStore, check: KeyCheck, *, ask: Optional[Callable[[KeyCheck], bool]],
              preset_fingerprint: Optional[str] = None, via: str, audit: Any = None, actor: str = "",
              writer: Optional[TrustWriter] = None) -> FirstUse:
    """The one decision of trust on first use (CLI and GUI): known goes on, changed is refused; an unknown key is
    trusted (trust_presented_key, audited) when a completed pairing pinned it (TrustStore.pinned: the person carried
    the board's fingerprints home in the probe's result file, or the PAKE session exchanged them; no question then,
    verdict "paired"), when it has `preset_fingerprint` or, without either, when `ask(check)` returns True. A
    `preset_fingerprint` that differs is refused even for a pinned key. `ask` None: nobody can be asked (no terminal),
    so an unknown key that is not pinned is declined. `writer`: who stores the trusted key (the deploy's manager);
    without one trust_presented_key with `via`, `audit` and `actor`."""
    if check.status == "known":
        return FirstUse("known", check)
    if check.status != "unknown":
        return FirstUse("changed", check)
    if preset_fingerprint and preset_fingerprint != check.fingerprint:
        return FirstUse("mismatch", check)
    pinned = store is not None and store.pinned(check.fingerprint, check.key_type) is not None
    if not pinned and not preset_fingerprint and (ask is None or not ask(check)):
        return FirstUse("declined", check)
    if writer is not None:
        writer(store, check.endpoint, check.key, pinned)
    else:
        trust_presented_key(store, check.endpoint, check.key, via=via, audit=audit, actor=actor, pinned=pinned)
    return FirstUse("paired" if pinned else "trusted", check)


# --- pairing ----------------------------------------------------------------------------------------------------

class PairOutcome(str):
    """What pair() did: the word install_public_key answers ("restricted", "dropbear", "home", "unrestricted") or
    "password" (no key, the person declined every key tier); on a board where the framework signs in as its own account
    (runtime/device/own_pairing.py) "own", with `tier` (remote/key_tiers.py) and, after the switch
    to OpenSSH, the board's new `endpoint` and host `key` (its sshd answers on another port with keys of its own)."""
    tier: str
    endpoint: Any
    key: Any
    own: bool = False   # from now on (or still) the framework signs in as its own account (own_account.ACCOUNT)
    made: bool = False   # ... and that account was made in this pairing
    other: Any = None   # after a switch of the SSH server: the old one (openssh_switch.OtherServer)

    def __new__(cls, word: str, tier: str = "", endpoint: Any = None, key: Any = None):
        obj = super().__new__(cls, word)
        obj.tier = tier or {"restricted": "root"}.get(word, word)
        obj.endpoint, obj.key = endpoint, key
        return obj


class TierChooser:
    """The person's channel for a board that cannot take the root-owned key line (the CLI's prompts, the GUI's
    questions; never an AI: no module an AI can reach imports this one). Every answer defaults to "No"."""

    def choose(self, offer: Any) -> str:
        """One of offer.choices (key_tiers.CHOICES); "password" when the person takes none."""
        return "password"

    def confirm(self, title: str, lines: Any) -> bool:
        """The person's yes to the plan in `lines` (the switch of the SSH server)."""
        return False

    def old_server(self, text: str, choices: Any) -> str:
        """After the switch, the person's answer what becomes of the old server: a word of `choices`, pairs of the
        word (openssh_switch KEEP, OFF, REMOVE) and its text; it keeps running when they take none."""
        return "keep"

    def trust_key(self, check: Any) -> bool:
        """The person's yes to the new sshd's host key (trust on first use, as for a new board)."""
        return False

    def tell(self, lines: Any) -> None:
        """A plain report for the person."""

    # --- llmcf's own account on the board (runtime/device/own_pairing.py); the texts come in `lang`
    lang: Optional[str] = None

    def agree(self, text: str) -> bool:
        """The person's yes to `text`."""
        return False

    def board_password(self, text: str) -> str:
        """The one-time password of the person's board account, asked with hidden input ("": none given)."""
        return ""

    def show_password(self, text: str, password: str) -> None:
        """Shows the new password of llmcf's own account to the person, once; it never goes into a log."""


def _step(audit: Any, via: str, tool: str, arguments: Dict[str, Any], status: str = "ok", detail: str = "") -> None:
    """One step of the key tiers in the audit log (actor `via`, fixed words only: no host, no account, no path)."""
    log = _open_audit(audit)
    if log is None or not callable(getattr(log, "record", None)):
        return
    try:
        log.record(via or "user", tool, "external", "ask", status, arguments=arguments, approved=status == "ok",
                   detail=detail, extra={"confirm_channel": confirm_channel(via)})
    except Exception:  # noqa: BLE001 - logged by the audit log itself
        pass


def pair(client: Any, state_dir: Path, bundle: Any = None, *, allow_unrestricted: bool = False,
         password: str = "", chooser: Optional[TierChooser] = None, mode: str = "private", audit: Any = None,
         via: str = "", host: str = "", port: int = 22, user: str = "", switch: bool = True,
         access: Any = None) -> PairOutcome:
    """_pair_over() with `client`, and once more over a login with the person's `password` alone when `client` turned
    out to be logged in with the framework's key: that key runs only the gate, so pairing a board again would renew
    nothing there. A board that takes no password over SSH, or where the person takes no way that is offered, keeps the
    key it has, with the tier it reports itself."""
    from orchestrator.remote.address import valid_host
    from orchestrator.utils import ssh_trust
    options: Dict[str, Any] = dict(allow_unrestricted=allow_unrestricted, password=password, chooser=chooser,
                                   mode=mode, audit=audit, via=via, host=host, port=port, user=user, switch=switch,
                                   access=access)
    got, gated = _pair_over(client, state_dir, bundle, **options)
    if not gated or not password or not user or not valid_host(host):
        return got
    try:
        fresh = ssh_trust.connect(host, user, Path(state_dir), port=port, password=password, password_only=True)
    except Exception:  # noqa: BLE001 - no password login there: the framework's key works as before
        return got
    try:
        renewed = _pair_over(fresh, state_dir, bundle, **options)[0]
    except ssh_trust.GateUnavailable as e:
        if chooser is not None:
            chooser.tell([said_of(e)])
        return got
    finally:
        fresh.close()
    return got if str(renewed) == "password" else renewed


def _pair_over(client: Any, state_dir: Path, bundle: Any, *, allow_unrestricted: bool, password: str,
               chooser: Optional[TierChooser], mode: str, audit: Any, via: str, host: str, port: int, user: str,
               switch: bool, access: Any) -> Tuple[PairOutcome, bool]:
    """Installs the framework's own SSH key on the board over `client`, a session the person logged in to with a
    one-time password (used for that connection only, never stored): ssh_trust.install_public_key, with `bundle`
    (runtime/device/board_ops.bundle()) as llmcf's command gate and the key's restricted line. `password`: the person's
    one-time password, which a root step gives to sudo -S once (never stored); without it the account's sudo -n.

    A board that cannot take the root-owned key line (Dropbear, no sudo, an old ssh-keygen without openssl) gets the
    person's choice through `chooser` (key_tiers.offer: the switch to OpenSSH, the Dropbear tier, the home gate, or
    password login; the weaker tiers only in private `mode`): each answer is written to `audit` (the log or a function
    that opens it) as the person's (`via`), and the framework never takes a weaker tier without that yes. The switch
    needs the board's `host`, SSH `port` and `user` (the new sshd is reached on its own port). Without a chooser, or
    when the board offers nothing but the password, GateUnavailable (a HostKeyError) with the choices in its text.
    `switch` False leaves the switch out of the choices (a stored board keeps its address and host key there).
    `access` is the board's stored probe's access facts (runtime/profile.py HardwareProfile.access(), None without a
    stored probe): its proposal (key_tiers.proposal) is marked among the choices only when what the board says now
    offers it (key_tiers.with_proposal); the root step on the board and its facts read now decide, never the probe
    alone. Returns a PairOutcome (a str: "restricted", "dropbear", "home", "unrestricted" or "password") and whether
    the login was with the framework's key, so nothing was installed."""
    from orchestrator.remote import key_tiers
    from orchestrator.utils import ssh_trust   # looked up now: tests replace install_public_key and client_key there
    line = ssh_trust.client_key(Path(state_dir))[1]
    if bundle is None:
        ssh_trust.install_public_key(client, line)
        return PairOutcome("unrestricted"), False
    mode = key_tiers.normal_mode(mode)
    try:
        word = ssh_trust.install_public_key(client, line, bundle, allow_unrestricted=allow_unrestricted,
                                            password=password, mode=mode)
        return PairOutcome(word), isinstance(word, ssh_trust.AlreadyGated)
    except ssh_trust.GateUnavailable as e:
        offer = e.offer
        if chooser is None or offer is None:
            raise
    if not switch and key_tiers.CHOICE_OPENSSH in offer.choices:
        from dataclasses import replace
        offer = replace(offer, choices=tuple(c for c in offer.choices if c != key_tiers.CHOICE_OPENSSH))
    offer = key_tiers.with_proposal(offer, access)   # the stored probe proposes; the board's facts now decide
    facts = offer.facts.as_dict()
    _step(audit, via, "board_key_tier_offered", {"reason": offer.reason, "mode": mode, "choices": list(offer.choices),
                                                 "refused": list(offer.refused), "proposed": offer.proposed,
                                                 "probe_disagrees": bool(offer.note), **facts})
    if offer.refused:
        chooser.tell([say("pair.told.enterprise")])
    if offer.note:
        chooser.tell([offer.note])
    choice = chooser.choose(offer)
    problem = key_tiers.choice_problem(choice, offer, mode)
    _step(audit, via, "board_key_tier_chosen", {"choice": choice, "mode": mode}, "error" if problem else "ok",
          problem)
    if problem:
        raise ssh_trust.GateUnavailable("enterprise" if not key_tiers.allowed(choice, mode) else "declined", offer)
    if choice == key_tiers.TIER_PLAIN_LOGIN:
        chooser.tell([say("pair.told.declined")])
        return PairOutcome("password"), False
    if choice in (key_tiers.TIER_DROPBEAR, key_tiers.TIER_HOME):
        try:
            got = ssh_trust.install_public_key(client, line, bundle, password=password, tier=choice, mode=mode)
        except ssh_trust.GateUnavailable as failed:
            _step(audit, via, "board_key_tier_installed", {"tier": choice}, "error", failed.reason)
            raise
        _step(audit, via, "board_key_tier_installed", {"tier": choice})
        chooser.tell([say("pair.sentence", text=key_tiers.tier_text(choice)), key_tiers.upgrade_text()])
        return PairOutcome(got, tier=choice), False
    return _switch_to_openssh(client, state_dir, bundle, line, offer, chooser, password=password, mode=mode,
                              audit=audit, via=via, host=host, port=port, user=user), False


def _switch_to_openssh(client: Any, state_dir: Path, bundle: Any, line: str, offer: Any, chooser: TierChooser, *,
                       password: str, mode: str, audit: Any, via: str, host: str, port: int,
                       user: str) -> PairOutcome:
    """The switch to OpenSSH the person chose in a pairing: switch_server() with the root-owned key line of the
    person's account. GateUnavailable when a step fails (Dropbear and the way in there stay as they were)."""
    from orchestrator.remote import openssh_switch
    from orchestrator.remote.address import valid_host
    from orchestrator.utils import ssh_trust
    try:
        plan = openssh_switch.plan(offer.facts, openssh_switch.port_beside(port))
    except openssh_switch.SwitchUnavailable as e:
        _step(audit, via, "board_openssh_plan", {"facts": offer.facts.as_dict()}, "error", e.reason)
        raise ssh_trust.GateUnavailable(e.reason, offer, switch=True) from None
    if not valid_host(host) or not user:
        raise ssh_trust.GateUnavailable("unknown", offer)
    old = old_server(offer.facts, port)
    return switch_server(client, state_dir, bundle, line, plan, old, chooser, password=password, mode=mode,
                         audit=audit, via=via, host=host, user=user, offer=offer)


def old_server(facts: Any, port: int) -> Any:
    """The SSH server the person is logged in to on `port`, from what the board said about it (key_tiers.TierFacts)."""
    from orchestrator.remote import openssh_switch as switch
    return switch.OtherServer(switch.OPENSSH if facts.server == switch.OPENSSH else switch.DROPBEAR, int(port))


class PersonKey:
    """The framework's key on the person's board account, as the switch of the SSH server sets it up: put_on(run,
    server) at the new server, back_on_dropbear(run) for the line only Dropbear reads. An account of the framework's
    own has its own way (runtime/device/own_sign_in.py OwnKey)."""

    def __init__(self, line: str, bundle: Any, user: str, password: str, mode: str):
        self.line, self.bundle, self.user, self._password, self.mode = line, bundle, user, password, mode

    def put_on(self, client: Any, server: str) -> str:
        """The word of the installed tier; GateUnavailable when the board does not take it."""
        from orchestrator.utils import ssh_trust
        return ssh_trust.install_public_key(client, self.line, self.bundle, password=self._password, mode=self.mode,
                                            tier="root" if server == "openssh" else "dropbear")

    def is_on_dropbear(self, run: Any) -> bool:
        from orchestrator.remote import gate
        return gate.home_key_line(run, self.line)

    def back_on_dropbear(self, run: Any) -> bool:
        """The line in the account's own authorized_keys again: OpenSSH's root-owned one replaced it."""
        from orchestrator.remote import gate
        return gate.install_dropbear_board(run, self.line, self.bundle, self._password)[0]


def switch_server(client: Any, state_dir: Path, bundle: Any, line: str, plan: Any, old: Any, chooser: TierChooser, *,
                  password: str, mode: str, audit: Any, via: str, host: str, user: str, offer: Any = None,
                  key_way: Any = None) -> PairOutcome:
    """The switch of the board's SSH server (remote/openssh_switch.py; DESIGN, decision round 171) over `client`, the
    person's login at the `old` one (openssh_switch.OtherServer), for a pairing and for the person's own step alike:
    the plan first and their yes to it, then the new server installed if it is not there (sudo once), checked and
    started on its own port, `client` kept until it answers, its host key trusted by the person, the framework's key
    set up there over a new login (`key_way`, a PersonKey by default) and proved by a login with it, and only then the
    question what becomes of the old server. A server that keeps running gets the framework's key line back, so it is
    a fallback the framework can use. Every step in the audit log; GateUnavailable when a step fails: the old server
    and the way in there are then as they were. The outcome holds the new `endpoint`, `key` and `tier` and, as `other`,
    the old server."""
    from orchestrator.remote import key_tiers, openssh_switch as switch, transport
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.key_login import signs_in
    from orchestrator.remote.trust import TrustStore
    from orchestrator.utils import ssh_trust
    new = plan.server
    way = key_way or PersonKey(line, bundle, user, password, mode)

    def stopped(reason: str) -> Exception:
        return ssh_trust.GateUnavailable(reason, offer, switch=True, server=new)

    if not chooser.confirm("switch", plan.lines):
        _step(audit, via, f"board_{new}_plan", plan.as_dict(), "error", "declined")
        raise ssh_trust.GateUnavailable("declined", offer)
    _step(audit, via, f"board_{new}_plan", plan.as_dict())
    run_old = transport.ParamikoTransport(client).run
    ok, reason, state = switch.install(run_old, plan, password)
    _step(audit, via, f"board_{new}_installed", {**plan.as_dict(), "state": state}, "ok" if ok else "error", reason)
    if not ok:
        raise stopped(reason)
    # the current session (`client`) stays open until the new server answers on its port
    if not switch.wait_until_answers(host, plan.port, server=new):
        _step(audit, via, f"board_{new}_answers", {"port": plan.port}, "error", "no-answer")
        raise stopped("no-answer")
    endpoint = Endpoint(host, plan.port)
    store = TrustStore(Path(state_dir))
    key = ssh_trust.fetch_host_key(host, plan.port)
    outcome = first_use(store, store.check(endpoint, key), ask=chooser.trust_key, via=via or "cli", audit=audit,
                        actor=via)
    _step(audit, via, f"board_{new}_host_key", {"port": plan.port, "verdict": outcome.verdict},
          "ok" if outcome.trusted else "error")
    if not outcome.trusted:
        raise stopped("host-key-changed" if outcome.verdict == "changed" else "host-key")
    had_line = way.is_on_dropbear(run_old) if new == switch.OPENSSH else False
    fresh = ssh_trust.connect(host, user, Path(state_dir), port=plan.port, password=password, password_only=True)
    try:
        tier = key_tiers.TIER_ROOT if new == switch.OPENSSH else key_tiers.TIER_DROPBEAR
        installed = {"tier": tier, "port": plan.port}
        try:
            got = way.put_on(fresh, new)
        except ssh_trust.GateUnavailable as failed:   # the new server runs already: the person reads the switch's text
            _step(audit, via, "board_key_tier_installed", installed, "error", failed.reason)
            raise stopped(failed.reason) from None
        proved = signs_in(host, plan.port, Path(state_dir), user=way.user)
        _step(audit, via, "board_key_tier_installed", installed, "ok" if proved else "error",
              "" if proved else "sign-in")
        if not proved:
            if had_line:
                way.back_on_dropbear(run_old)
            raise stopped("sign-in")
        chooser.tell([say(f"pair.ask.done_{new}", port=plan.port)])
        other = _old_server(transport.ParamikoTransport(fresh).run, plan, old, chooser, way, password=password,
                            mode=mode, audit=audit, via=via, host=host, state_dir=Path(state_dir))
    finally:
        try:
            fresh.close()
        except Exception:  # noqa: BLE001 - the switch is done
            pass
    result = PairOutcome(got, tier=tier, endpoint=endpoint, key=key)
    result.other = other
    return result


def _old_server(run: Any, plan: Any, old: Any, chooser: TierChooser, way: Any, *, password: str, mode: str,
                audit: Any, via: str, host: str, state_dir: Path) -> Any:
    """The person's answer about the old server, carried out over `run`, their login at the new one: it keeps running
    (the framework's key line there written again, and tried), it is switched off, or Dropbear's packages go. The old
    server as it is now (openssh_switch.OtherServer)."""
    from dataclasses import replace
    from orchestrator.remote import key_tiers, openssh_switch as switch
    from orchestrator.remote.key_login import signs_in
    name = say(f"pair.server.{old.server}")
    going = plan.removable()
    # Dropbear's packages can go (never on Alpine, where apk would take their libraries too); OpenSSH's never do
    choices = (switch.KEEP, switch.OFF) + \
        ((switch.REMOVE,) if old.server == switch.DROPBEAR and going and plan.manager != "apk" else ())
    texts = {switch.KEEP: say("pair.old.keep", server=name, port=old.port),
             switch.OFF: say("pair.old.off", server=name),
             switch.REMOVE: say("pair.old.remove", going=", ".join(going))}
    answer = chooser.old_server(say("pair.old.ask", server=name, port=plan.port,
                                    new=say(f"pair.server.{plan.server}")), [(c, texts[c]) for c in choices])
    answer = answer if answer in choices else switch.KEEP
    if answer == switch.KEEP:
        # OpenSSH reads its root-owned line all along; Dropbear's was removed when that one was written
        usable = old.server == switch.OPENSSH or (key_tiers.allowed(key_tiers.TIER_DROPBEAR, mode)
                                                  and way.back_on_dropbear(run))
        works = usable and signs_in(host, old.port, state_dir, user=way.user)
        _step(audit, via, f"board_{old.server}_kept", {"port": old.port, "signs_in": works})
        chooser.tell([say("pair.old.kept" if works else "pair.old.kept_no_key", server=name, port=old.port)])
        return replace(old, state=switch.RUNNING, signs_in=works)
    def still_running() -> Any:   # the board did not switch it off: whether it still serves as the fallback is tried
        return replace(old, state=switch.RUNNING, signs_in=signs_in(host, old.port, state_dir, user=way.user))

    if answer == switch.REMOVE:
        done = switch.remove_dropbear(run, password)
        _step(audit, via, "board_dropbear_disabled", {"dietpi": plan.dietpi, **done.as_dict()},
              "ok" if done.ok else "error", done.reason)
        chooser.tell([switch.removal_text(done)])
        return replace(old, state=switch.REMOVED if done.removed else switch.OFF) if done.ok else still_running()
    ok, reason = switch.switch_off(run, old.server, password)
    _step(audit, via, f"board_{old.server}_disabled", {"removal": "none"}, "ok" if ok else "error", reason)
    chooser.tell([switch.off_text(old.server, ok, reason)])
    return replace(old, state=switch.OFF) if ok else still_running()


# --- Q5: the person's change of a board's address and host key -------------------------------------------------

class KeyReplaceError(ValueError):
    """A change of a board's mapping that cannot be made; `kind`: address (not a host name or IP address, or no port),
    unchanged (nothing would change), no_key (known_hosts no longer holds the board's key: give the new one), stale
    (known_hosts changed since the change was shown: look again), audit (the audit log could not be written: nothing was
    changed), not_saved (known_hosts could not be written)."""

    def __init__(self, message: str, kind: str):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class KeyReplacement:
    """A change of one trusted board's mapping, shown to the person before it is made: the address and the host key
    now (`old`, `old_key_type`, `old_fingerprint`) and after the change (`new`, `new_key`, `new_fingerprint`).
    `displaced` is the fingerprint of another key of that type that known_hosts holds for the new address ("" when
    none): it is replaced too."""
    old: Endpoint
    new: Endpoint
    old_key_type: str
    old_fingerprint: str
    new_key: Any
    new_fingerprint: str
    displaced: str = ""

    @property
    def new_key_type(self) -> str:
        return self.new_key.get_name()

    @property
    def address_changed(self) -> bool:
        return (self.old.host, self.old.port) != (self.new.host, self.new.port)

    @property
    def key_changed(self) -> bool:
        return self.old_fingerprint != self.new_fingerprint

    @property
    def old_device_id(self) -> str:
        return device_id_for(self.old_fingerprint)

    @property
    def new_device_id(self) -> str:
        return device_id_for(self.new_fingerprint)


def plan_replacement(store: TrustStore, record: Any, new_endpoint: Optional[Endpoint] = None,
                     new_key: Any = None) -> KeyReplacement:
    """The change of the trusted board `record` (host, port, key_type, fingerprint) to `new_endpoint` (None: its
    address stays) and `new_key` (None: its key stays, taken from known_hosts). Reads only the file; KeyReplaceError
    when it cannot be made."""
    from orchestrator.utils import ssh_trust
    old = Endpoint(record.host, int(record.port))
    new = new_endpoint if new_endpoint is not None else old
    if not valid_host(new.host) or not valid_port(new.port):
        raise KeyReplaceError(say("pair.move.address"), "address")
    if new_key is None:
        stored = store.keys_at(old).get(record.key_type)
        if stored is None or ssh_trust.fingerprint(stored) != record.fingerprint:
            raise KeyReplaceError(say("pair.move.no_key"), "no_key")
        new_key = stored
    new_fp = ssh_trust.fingerprint(new_key)
    held = store.keys_at(new).get(new_key.get_name())
    displaced = ""
    if held is not None:
        held_fp = ssh_trust.fingerprint(held)
        if held_fp != new_fp and not (new == old and held_fp == record.fingerprint):
            displaced = held_fp
    plan = KeyReplacement(old=old, new=new, old_key_type=record.key_type, old_fingerprint=record.fingerprint,
                          new_key=new_key, new_fingerprint=new_fp, displaced=displaced)
    if not plan.address_changed and not plan.key_changed:
        raise KeyReplaceError(say("pair.move.same"), "unchanged")
    return plan


def _rebuilt(keys: Any, drop: Set[Tuple[str, str]]) -> Any:
    """A copy of `keys` (paramiko HostKeys) without the keys `drop` names as (known_hosts entry, key type)."""
    from orchestrator.utils import ssh_trust
    paramiko = ssh_trust._require_paramiko()
    copy = paramiko.HostKeys()
    for name in keys.keys():
        for key_type, key in keys[name].items():
            if (name, key_type) not in drop:
                copy.add(name, key_type, key)
    return copy


def replace_key(store: TrustStore, plan: KeyReplacement, *, via: str, audit: Any, actor: str = "") -> KeyReplacement:
    """Makes the change the person confirmed (Q5): the board's old key leaves its old known_hosts entry, and the new
    key (the same one for a new address) is stored for the new address, replacing a key of that type held there before
    (plan.displaced). Written to the audit log first: KeyReplaceError(audit) and nothing changes when it cannot be
    written. Refused (stale) when known_hosts changed since the plan was made. Returns the plan."""
    from orchestrator.utils import ssh_trust   # looked up now: tests replace save_host_keys and fingerprint there
    log = _open_audit(audit)
    if log is None or not callable(getattr(log, "record", None)):
        raise KeyReplaceError(say("pair.move.no_audit"), "audit")
    old_entry, new_entry = host_entry(plan.old.host, plan.old.port), host_entry(plan.new.host, plan.new.port)
    arguments = {"old_device_id": plan.old_device_id, "new_device_id": plan.new_device_id,
                 "old_fingerprint": plan.old_fingerprint, "new_fingerprint": plan.new_fingerprint,
                 "new_key_type": plan.new_key_type, "address_changed": plan.address_changed,
                 "replaced_other_key": plan.displaced}
    with _lock(store):
        keys = load_host_keys(store.state_dir)
        old_now = (keys.lookup(old_entry) or {}).get(plan.old_key_type)
        new_now = (keys.lookup(new_entry) or {}).get(plan.new_key_type)
        stale = old_now is not None and ssh_trust.fingerprint(old_now) != plan.old_fingerprint
        if new_now is not None and plan.address_changed:
            stale = stale or ssh_trust.fingerprint(new_now) not in (plan.displaced, plan.new_fingerprint)
        if stale:
            raise KeyReplaceError(say("pair.move.stale"), "stale")
        try:
            log.record(actor or via, "host_key_replaced", "external", "ask", "ok", arguments=arguments,
                       approved=True, extra={"confirm_channel": confirm_channel(via), "answer": "accepted"})
        except Exception as e:  # noqa: BLE001 - without its record there is no change
            raise KeyReplaceError(say("pair.move.audit", error=e.__class__.__name__), "audit") from None
        # the board's old key leaves its old entry; the new address keeps no other key of the new key's type
        changed = _rebuilt(keys, {(old_entry, plan.old_key_type), (new_entry, plan.new_key_type)})
        changed.add(new_entry, plan.new_key_type, plan.new_key)
        try:
            ssh_trust.save_host_keys(store.state_dir, changed)
        except OSError as e:
            try:
                log.record(actor or via, "host_key_replaced", "external", "ask", "error", arguments=arguments,
                           approved=True, detail=f"known_hosts could not be written ({e.__class__.__name__})",
                           extra={"confirm_channel": confirm_channel(via), "answer": "accepted"})
            except Exception:  # noqa: BLE001 - logged by the audit log itself
                pass
            raise KeyReplaceError(say("pair.move.not_saved", error=e.__class__.__name__), "not_saved") from None
    return plan


# --- the pairing during the hardware probe: one core, two ways ---------------------------------------------------
#
# Finding a board is not trusting it. A pairing offer (create_offer) is made only by the person (CLI or GUI): a random
# one-time nonce with the framework's PUBLIC key line and signer file, kept in the per-user folder (OFFERS_FILE,
# readable only by this user; the nonce itself only as its sha256). Way 1 carries it to the board in the probe kit
# (runtime/scan_steps.py export_probe_kit): the probe, run once with sudo, installs the root-owned key line and the
# signer files and writes the board's host key fingerprints and the nonce into its result file. Way 2 (the PAKE short
# code, the board's Rust tools) exchanges the same facts in an authenticated session. Both hand a PairingResult to
# complete_pairing, which checks the nonce against an open offer (single use, expires), writes the audit row, pins the
# host keys (PAIRED_FILE, which TrustStore.pinned reads: first_use then trusts that key without the question) and
# marks the board paired with its key tier. No secret travels: the result holds fingerprints and the nonce only.

OFFER_TTL_HOURS = 24
# Deprecated name of the pairing ways (it once said 'kit' for the probe kit's way, now 'file'): the one vocabulary is
# remote/trust.py PAIRING_WAYS ('file', 'pake'); this name delegates to it.
PAIRING_METHODS = PAIRING_WAYS
NONCE_RE = re.compile(r"^[0-9a-f]{32}$", re.ASCII)
PAIR_STATES = ("installed", "skipped", "failed")
REASON_RE = re.compile(r"^[a-z][a-z-]{0,23}$", re.ASCII)
_PAIR_LOCK = ".pairing.lock"
# The probe file keys of the pairing block (configs/hardware_probe_schema.yml, group pairing, never stored).
PAIR_KEYS = {"ed25519": "PAIR_HOSTKEY_ED25519", "ecdsa": "PAIR_HOSTKEY_ECDSA", "rsa": "PAIR_HOSTKEY_RSA"}
# What the board's own word for a pairing it did not do means, in the person's words.
BOARD_REASONS = {
    "not-root": "the probe did not run with sudo, so pairing was skipped (the hardware data is complete)",
    "no-kit": "the probe found no pairing files next to it",
    "opted-out": "pairing was switched off for this probe",
    "windows": "pairing of a Windows board is not there yet (the hardware data is complete)",
    "account": "the probe could not tell which board account to pair (run it with sudo from that account)",
    "no-host-keys": "the board has no SSH host key the probe could read",
    "not-heard": "the framework did not confirm the pairing before the connection ended; pair the board again",
    "interrupted": "the hardware probe on the board ended before the root step did; run it and pair again",
    "timeout": "the board's root step did not end in time; run the hardware probe and pair again",
    "not-written": "the board could not write the framework's pairing content to its temporary folder",
}
# The words the root step itself answers (gate.probe_kit_root_step), in the person's language under pairing.board.<word>
# too; their English meaning is gate.reason_text.
ROOT_STEP_REASONS = ("no-signer", "no-sshd", "no-verifier", "old-ssh", "reload", "sh", "sshd-config", "sshd-match",
                     "sudo", "tmp")


def _now_stamp(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _nonce_hash(nonce: str) -> str:
    return hashlib.sha256(("llmcf-pairing-nonce:" + nonce).encode("ascii")).hexdigest()


class PairingRefused(ValueError):
    """A pairing that was not made; the message is for the person. `kind`: channel (not the person's channel),
    invalid (the result's pairing block is damaged), skipped / failed (the board did not pair: `reason` is its word),
    unknown (no offer with this nonce), expired, used (the offer was used already), audit (the audit log could not be
    written: nothing was pinned), no-key (the framework has no public key or signer to offer)."""

    def __init__(self, message: str, kind: str, reason: str = ""):
        super().__init__(message)
        self.kind, self.reason = kind, reason

    def text(self, lang: Optional[str] = None) -> str:
        """The refusal in the person's language (utils/l10n_pairing.py; `lang` None: the UI language): what the CLI
        prints and the GUI shows. str(self) stays the English message for the logs."""
        return refusal_text(self.kind, self.reason, lang)


def board_reason_text(word: str, lang: Optional[str] = None) -> str:
    """What the board's own word for a pairing it did not do (PAIR_REASON) means, in the person's language."""
    from orchestrator.utils.localization import ui_text
    if word in BOARD_REASONS or word in ROOT_STEP_REASONS:
        return ui_text(f"pairing.board.{word}", lang)
    return ui_text("pairing.board.other", lang, word=word or "unknown")


def refusal_text(kind: str, reason: str = "", lang: Optional[str] = None) -> str:
    """The person's sentence for a refused pairing of `kind` (PairingRefused.kind; `reason`: the board's word for
    skipped and failed) in `lang`."""
    from orchestrator.utils.localization import ui_text
    if kind in ("skipped", "failed"):
        return ui_text(f"pairing.refused.{kind}", lang, why=board_reason_text(reason, lang).rstrip("."))
    if kind not in ("channel", "invalid", "unknown", "expired", "used", "audit", "no-key"):
        kind = "invalid"
    return ui_text(f"pairing.refused.{kind}", lang)


@dataclass(frozen=True)
class PairingOffer:
    """A pairing offer: `nonce` (128 random bits as 32 hex characters, single use), the framework's public key line,
    its board signer file (allowed_signers line) and its PEM twin, when it was made and when it expires, and the way
    it is for (file: the probe kit; pake: the short code)."""
    nonce: str
    public_line: str
    signers: str
    pem: str
    created_at: str
    expires_at: str
    way: str = "file"


@dataclass(frozen=True)
class PairingResult:
    """What a board sends back for a pairing (the probe's result file, or the PAKE session): its state (installed,
    skipped, failed) and the board's own reason word, the offer's nonce, the board's SSH host key fingerprints by
    family (ed25519, ecdsa, rsa: SHA256 as ssh-keygen -lf prints them), a few facts of the board from the probe
    (`board`: BOARD_MODEL, SOC_MODEL, ARCH, OS_ID when known) and the way and the key tier."""
    state: str
    nonce: str = ""
    host_keys: Tuple[Tuple[str, str], ...] = ()
    reason: str = ""
    board: Tuple[Tuple[str, str], ...] = ()
    way: str = "file"
    tier: str = "root"

    @classmethod
    def from_profile(cls, profile: Any) -> Optional["PairingResult"]:
        """The pairing block of a parsed probe file (HardwareProfile: its PAIR_* keys, already checked by the probe
        schema), or None when the file has none (pairing off, or an older probe)."""
        state = profile.get("PAIR_STATE")
        if not state:
            return None
        keys = tuple((family, profile.get(key)) for family, key in PAIR_KEYS.items() if profile.get(key))
        board = tuple((k, profile.get(k)) for k in ("BOARD_MODEL", "SOC_MODEL", "ARCH", "OS_ID") if profile.get(k))
        return cls(state=state, nonce=profile.get("PAIR_NONCE") or "", host_keys=keys,
                   reason=profile.get("PAIR_REASON") or "", board=board)

    @property
    def fingerprints(self) -> Dict[str, str]:
        return dict(self.host_keys)

    @property
    def primary_fingerprint(self) -> str:
        """The fingerprint the board is known by (the family an SSH client prefers first)."""
        from orchestrator.remote.trust import FAMILY_ORDER
        fps = self.fingerprints
        return next((fps[f] for f in FAMILY_ORDER if f in fps), "")

    @property
    def device_id(self) -> str:
        """The board's device ID from its preferred host key ("" without one)."""
        fp = self.primary_fingerprint
        return device_id_for(fp) if fp else ""

    def problem(self) -> str:
        """Why this result cannot complete a pairing ("" when it can)."""
        from orchestrator.remote.key_tiers import TIERS
        from orchestrator.remote.trust import FINGERPRINT, HOST_KEY_FAMILIES, PAIRING_WAYS
        if self.state not in PAIR_STATES:
            return "the pairing state is not one the framework knows"
        if self.reason and not REASON_RE.fullmatch(self.reason):
            return "the board's reason is not a plain word"
        if self.state != "installed":
            return ""
        if not NONCE_RE.fullmatch(self.nonce or ""):
            return "the pairing nonce is missing or not 32 hex characters"
        if not self.host_keys:
            return "the board sent no host key fingerprint"
        families = [f for f, _ in self.host_keys]
        if len(set(families)) != len(families) or any(f not in HOST_KEY_FAMILIES for f in families):
            return "the host key fingerprints are not one per key family"
        if any(not FINGERPRINT.fullmatch(fp or "") for _, fp in self.host_keys):
            return "a host key fingerprint is not an SHA256 fingerprint"
        if self.way not in PAIRING_WAYS or self.tier not in TIERS or self.tier in ("password", "unrestricted"):
            return "the way or the key tier of the pairing is not one the framework pairs with"
        return ""


@dataclass(frozen=True)
class PairingDone:
    """A completed pairing: the board's device ID (from its preferred host key), its pinned fingerprints by family,
    the key tier, the way, the stored probe it came with ("" for none) and when; `address`, the board's SSH address
    the pairing learnt (the short code's way: its IPv4 address on the link, else its link-local IPv6 address with the
    zone; "" for the probe kit's way), and `again`: this pairing was completed before (the same result imported once
    more: nothing new was pinned or written)."""
    device_id: str
    fingerprints: Dict[str, str]
    tier: str
    way: str
    probe_id: str
    paired_at: str
    address: str = ""
    again: bool = False


def _person_channel(via: str) -> None:
    if not is_person(via):
        raise PairingRefused("Only you can pair a board, in the CLI or the GUI; an AI cannot.", "channel")


def _load(path: Path, key: str) -> list:
    from orchestrator.remote.trust import _read_json
    data = _read_json(path)
    rows = data.get(key) if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _save(path: Path, key: str, rows: list) -> None:
    from orchestrator.utils.atomic import write_private
    write_private(path, json.dumps({"version": 1, key: rows}, indent=2, sort_keys=True) + "\n")


def _pair_lock(state_dir: Path):
    from orchestrator.utils.file_lock import file_lock
    Path(state_dir).mkdir(parents=True, exist_ok=True)
    return file_lock(Path(state_dir) / _PAIR_LOCK)


def create_offer(state_dir: Path, *, public_line: str, signers: str, pem: str = "", via: str, audit: Any = None,
                 actor: str = "", way: str = "file", ttl_hours: int = OFFER_TTL_HOURS,
                 now: Optional[datetime] = None) -> PairingOffer:
    """A new pairing offer, made only by the person (`via` cli or gui; PairingRefused channel otherwise): 128 random
    bits as the nonce, the framework's public key line and signer file, valid for `ttl_hours` (24 by default). It is
    kept in OFFERS_FILE (owner-only, the nonce as its sha256 only; expired and used offers older than a week leave),
    and the offer is written to the audit log when one can be opened (`audit`: the log or a function that opens it).
    PairingRefused no-key without a public key line or a signer file."""
    from orchestrator.remote.trust import OFFERS_FILE, PAIRING_WAYS
    from orchestrator.utils import ssh_trust
    _person_channel(via)
    if way not in PAIRING_WAYS:
        raise ValueError(f"a pairing way is one of {', '.join(PAIRING_WAYS)}")
    if not isinstance(public_line, str) or not ssh_trust.PUBLIC_LINE.fullmatch(public_line) or not signers:
        raise PairingRefused("The framework has no public key or no signing key to offer the board; nothing was made.",
                             "no-key")
    created = now or datetime.now(timezone.utc)
    offer = PairingOffer(nonce=secrets.token_hex(16), public_line=public_line, signers=signers.strip(), pem=pem or "",
                         created_at=_now_stamp(created),
                         expires_at=_now_stamp(created + timedelta(hours=max(1, int(ttl_hours)))), way=way)
    path = Path(state_dir) / OFFERS_FILE
    week = _now_stamp(created - timedelta(days=7))
    with _pair_lock(state_dir):
        rows = [r for r in _load(path, "offers") if str(r.get("expires_at", "")) > week]
        rows.append({"nonce_sha256": _nonce_hash(offer.nonce), "created_at": offer.created_at,
                     "expires_at": offer.expires_at, "way": way, "used_at": "", "via": via})
        _save(path, "offers", rows)
    _step(audit, actor or via, "board_pairing_offered", {"way": way, "expires_at": offer.expires_at})
    return offer


def offer_problem(state_dir: Path, nonce: str, *, way: str = "file", now: Optional[datetime] = None) -> str:
    """Why `nonce` matches no open offer of `way` ("" when it does): unknown, expired or used. Reads only the file."""
    from orchestrator.remote.trust import OFFERS_FILE
    if not NONCE_RE.fullmatch(nonce or ""):
        return "unknown"
    want = _nonce_hash(nonce)
    row = next((r for r in _load(Path(state_dir) / OFFERS_FILE, "offers")
                if r.get("nonce_sha256") == want and r.get("way") == way), None)
    if row is None:
        return "unknown"
    if row.get("used_at"):
        return "used"
    if str(row.get("expires_at", "")) <= _now_stamp(now):
        return "expired"
    return ""


REFUSAL_TEXTS = {
    "unknown": "this result file does not belong to an open pairing of this framework (made for another framework, "
               "or the offer was withdrawn)",
    "expired": "the pairing offer in this probe kit has expired (it is valid for 24 hours); make a new probe kit",
    "used": "this pairing was already completed once; a probe kit pairs one board once",
}


def _done_before(offers: list, pins: list, result: PairingResult, want: str) -> Optional[PairingDone]:
    """The pairing `result` completed before (its offer, of either way, used for this very board, and the board's pin
    still holding these fingerprints), or None. Importing the same result file again (its hardware data could not be
    stored the first time, or the short code's probe file) is then no refusal: nothing changes."""
    used = any(r.get("nonce_sha256") == want and r.get("used_at") and r.get("device_id") == result.device_id
               for r in offers)
    pin = next((p for p in pins if p.get("device_id") == result.device_id
                and set(result.fingerprints.items()) <= set((p.get("fingerprints") or {}).items())), None)
    if not used or pin is None:
        return None
    return PairingDone(device_id=result.device_id, fingerprints=dict(pin.get("fingerprints") or {}),
                       tier=str(pin.get("tier", "")), way=str(pin.get("way", "")),
                       probe_id=str(pin.get("probe_id", "")), paired_at=str(pin.get("paired_at", "")),
                       address=str(pin.get("address", "")), again=True)


def complete_pairing(state_dir: Path, result: PairingResult, *, via: str, audit: Any, actor: str = "",
                     probe_id: str = "", label: str = "", address: str = "",
                     now: Optional[datetime] = None) -> PairingDone:
    """The one end of both pairing ways (the probe's result file, the PAKE session): checks `result` (its state, its
    fingerprints, its nonce against an open offer of its way: single use, not expired), writes the pairing to the audit
    log first (no record, no pairing), pins the board's host keys (PAIRED_FILE: first_use then trusts them without the
    TOFU question; an earlier pin of the same board is replaced), marks the offer used and the board paired with
    result.tier, and returns a PairingDone. Only the person's channels (`via` cli or gui) pair; PairingRefused with
    its kind otherwise (nothing is changed then). `probe_id` names the stored probe the result came with, `label` the
    person's name for the board, `address` the board's SSH address the pairing learnt (valid_host; kept with the pin,
    never shown to an AI). A result completed before (the same file imported again) returns that pairing with `again`
    set and changes nothing."""
    from orchestrator.remote.trust import OFFERS_FILE, PAIRED_FILE
    _person_channel(via)
    address = stored_address(address)
    problem = result.problem()
    if problem:
        raise PairingRefused(f"The pairing in this result cannot be used: {problem}.", "invalid")
    if result.state != "installed":
        from orchestrator.remote.gate import reason_text
        why = BOARD_REASONS.get(result.reason) or reason_text(result.reason or "unknown")
        raise PairingRefused(f"The board did not pair: {why.rstrip('.')}.", result.state, result.reason)
    stamp = _now_stamp(now)
    want = _nonce_hash(result.nonce)
    offers_path, pins_path = Path(state_dir) / OFFERS_FILE, Path(state_dir) / PAIRED_FILE
    with _pair_lock(state_dir):
        offers = _load(offers_path, "offers")
        row = next((r for r in offers if r.get("nonce_sha256") == want and r.get("way") == result.way), None)
        kind = ("unknown" if row is None else "used" if row.get("used_at")
                else "expired" if str(row.get("expires_at", "")) <= stamp else "")
        if kind in ("unknown", "used"):
            before = _done_before(offers, _load(pins_path, "boards"), result, want)
            if before is not None:
                return before
        if kind or row is None:   # no row is always the kind "unknown"
            kind = kind or "unknown"
            raise PairingRefused(f"Pairing refused: {REFUSAL_TEXTS[kind]}. The hardware data is kept.", kind)
        log = _open_audit(audit)
        arguments = {"device_id": result.device_id, "fingerprints": result.fingerprints, "tier": result.tier,
                     "way": result.way, "board": dict(result.board)}
        try:
            record_consent(log, "board_paired", arguments, "pairing during the hardware probe",
                           channel=confirm_channel(via))
        except Exception as e:  # noqa: BLE001 - without its record there is no pairing
            raise PairingRefused(f"The pairing could not be written to the audit log ({e.__class__.__name__}); "
                                 "nothing was paired.", "audit") from None
        pins = [p for p in _load(pins_path, "boards")
                if p.get("device_id") != result.device_id
                and not set((p.get("fingerprints") or {}).values()) & set(result.fingerprints.values())]
        clean_label = " ".join(str(label or "").split())[:64]
        pins.append({"device_id": result.device_id, "fingerprints": result.fingerprints, "tier": result.tier,
                     "way": result.way, "paired_at": stamp, "label": clean_label,
                     "probe_id": probe_id if re.fullmatch(r"[0-9a-f]{16}", probe_id or "") else "", "via": via,
                     "address": address})
        _save(pins_path, "boards", pins)
        row["used_at"], row["device_id"] = stamp, result.device_id
        _save(offers_path, "offers", offers)
    return PairingDone(device_id=result.device_id, fingerprints=result.fingerprints, tier=result.tier,
                       way=result.way, probe_id=probe_id, paired_at=stamp, address=address)


# --- consents ----------------------------------------------------------------------------------------------------

def record_consent(audit: Any, tool: str, arguments: Dict[str, Any], detail: str, *, channel: str) -> None:
    """Writes a person's consent to the audit log (actor "user"); RuntimeError when it cannot be written: without its
    record there is no consent, and the caller changes nothing."""
    if audit is None or not callable(getattr(audit, "record", None)):
        raise RuntimeError("no audit log")
    audit.record("user", tool, "external", "ask", "ok", arguments=arguments, approved=True, detail=detail,
                 extra={"answer": "accepted", "confirm_channel": channel})


__all__ = ["PairOutcome", "TierChooser", "FirstUse", "KeyReplaceError", "KeyReplacement", "PAIRING_METHODS",
           "PERSON_CHANNELS",
           "BOARD_REASONS", "NONCE_RE", "OFFER_TTL_HOURS", "PAIR_KEYS", "PAIR_STATES", "PairingDone", "PairingOffer",
           "PairingRefused", "PairingResult", "REFUSAL_TEXTS", "board_reason_text", "complete_pairing", "create_offer",
           "offer_problem", "refusal_text",
           "REASON_RE", "ROOT_STEP_REASONS",
           "PersonChannel", "first_use", "pair",
           "plan_replacement", "record_consent", "replace_key", "trust_presented_key"]
