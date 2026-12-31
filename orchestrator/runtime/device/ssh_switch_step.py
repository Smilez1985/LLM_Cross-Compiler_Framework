#!/usr/bin/env python3
"""
The person's switch between a board's two SSH servers (DESIGN, decision round 171), for the CLI and the Boards window.
Only the person's channels call this module.

- SshSwitch.switch(target): the full switch over a login with the person's own account and password, used for this step
  only and never stored: remote/pairing.py switch_server(), the same one a pairing uses, then the board's data and
  record move to the new server's device ID (person_steps.adopt_switched_board).
- use_other(): both servers run already and the framework's key signs in at the other one: from now on it uses that
  one. Nothing changes on the board and no password is needed. This is the quick way back and forth, and the fallback
  when the server in use does not answer.
"""

import logging
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from orchestrator.remote import gate, key_login, key_tiers, openssh_switch, pairing
from orchestrator.remote.address import Endpoint
from orchestrator.remote.transport import ParamikoTransport
from orchestrator.runtime.device import account_removal, own_pairing, own_sign_in, person_steps, ssh_servers
from orchestrator.utils import ssh_trust
from orchestrator.utils.actors import require_person
from orchestrator.utils.localization import ui_text

logger = logging.getLogger(__name__)
KINDS = ("not_trusted", "account", "no_facts", "same", "enterprise", "no_other", "off", "no_answer", "sign_in",
         "password", "unavailable")


class SwitchRefused(Exception):
    """The step did not start or stopped before anything changed; `kind` is one of KINDS. text() is the person's
    sentence."""

    def __init__(self, kind: str, *, server: str = "", reason: Any = "", user: str = ""):
        super().__init__(kind)
        self.kind, self.server, self.reason, self.user = kind, server, reason, user

    def text(self, lang: Optional[str] = None) -> str:
        from orchestrator.utils.said import in_language
        return ui_text(f"boards.sshd.refused.{self.kind}", lang,
                       server=ssh_servers.name(self.server, lang) if self.server else "",
                       reason=in_language(self.reason, lang), user=self.user)


def _view(state_dir: Path, device_id: str) -> ssh_servers.BoardServers:
    view = ssh_servers.overview(state_dir, device_id)
    if view is None:
        raise SwitchRefused("not_trusted")
    return view


class SshSwitch:
    """The switch on one trusted board over the person's login (`user` with `password`). `signer` is the framework's
    board signer (board_ops.resolve_signer), `chooser` the person's pairing.TierChooser, `output_dirs` the builds whose
    "tested on" records move along. `on_client` gets the login, so a Cancel can close it."""

    def __init__(self, state_dir: Path, device_id: str, user: str, password: str, *, via: str, audit: Any,
                 chooser: Any, signer: Any = None, mode: str = key_tiers.MODE_PRIVATE,
                 output_dirs: Sequence[Path] = (), on_client: Optional[Callable[[Any], None]] = None):
        require_person(via, "Switching a board's SSH server")
        self.state_dir, self.view = Path(state_dir), _view(Path(state_dir), device_id)
        self.user, self._password = account_removal.check_user(user), password
        if self.view.user not in (self.user, own_pairing.ACCOUNT):
            # the key of the account the framework signs in with moves along; another one has no key and no models
            raise SwitchRefused("account", user=self.view.user)
        self.via, self.audit, self.chooser, self.signer = via, audit, chooser, signer
        self.mode, self.output_dirs, self.on_client = key_tiers.normal_mode(mode), output_dirs, on_client

    def _plan(self, target: str, facts: Any) -> openssh_switch.SwitchPlan:
        """The plan to `target`: on the port that server had, else beside the one in use."""
        view, other = self.view, self.view.other
        known = other if other is not None and other.server == target else None
        port = known.port if known is not None and known.port != view.port else openssh_switch.port_beside(view.port)
        try:
            if target == openssh_switch.OPENSSH:
                return openssh_switch.plan(facts, port)
            # a Dropbear the board had comes back as its own service; every other one is llmcf's service
            board = known is not None and known.state != openssh_switch.REMOVED and facts.dropbear == "yes" \
                and facts.own_dropbear != "yes"
            return openssh_switch.plan_dropbear(facts, port, openssh_switch.BOARD_SERVICE if board
                                                else openssh_switch.LLMCF_SERVICE)
        except openssh_switch.SwitchUnavailable as e:
            pairing._step(self.audit, self.via, f"board_{target}_plan", {"facts": facts.as_dict()}, "error", e.reason)
            raise SwitchRefused("unavailable", server=target, reason=openssh_switch.switch_text(e.reason)) from None

    def _own_password(self) -> str:
        """The password the framework's own account has on the board; the switch keeps it."""
        from orchestrator.Core import board_passwords
        from orchestrator.runtime.device import board_root
        try:
            found = board_passwords.read(board_root.vault_of(self.state_dir), self.view.device_id)
        except Exception as e:  # noqa: BLE001 - whatever keeps the vault shut
            logger.info("The board's password was not read (%s).", type(e).__name__)
            found = None
        if not found:
            raise SwitchRefused("password")
        return found

    def switch(self, target: str = "") -> person_steps.BoardSwitch:
        """The switch to `target` (by default the other server). SwitchRefused, account_removal.RemovalRefused (the
        person's login), ssh_trust.GateUnavailable or person_steps.BoardStepError when it stopped."""
        from orchestrator.runtime.device import board_ops
        view = self.view
        if target and target not in openssh_switch.SERVERS:
            raise ValueError(f"not an SSH server of the switch: {target!r}")
        client = account_removal.person_client(self.state_dir, view.device_id, view.host, view.port, self.user,
                                               self._password, on_client=self.on_client)
        try:
            bundle = board_ops.pairing_bundle(self.signer, self.state_dir)
            banner = getattr(client.get_transport(), "remote_version", "")
            facts = key_tiers.TierFacts.parse(
                gate.read_tier_facts(ParamikoTransport(client).run, bundle, self._password),
                banner if isinstance(banner, str) else "")
            if facts.server not in openssh_switch.SERVERS:
                raise SwitchRefused("no_facts")
            target = target or (openssh_switch.DROPBEAR if facts.server == openssh_switch.OPENSSH
                                else openssh_switch.OPENSSH)
            if target == facts.server:
                raise SwitchRefused("same", server=target)
            if target == openssh_switch.DROPBEAR and not key_tiers.allowed(key_tiers.TIER_DROPBEAR, self.mode):
                raise SwitchRefused("enterprise", server=target)
            plan = self._plan(target, facts)
            line = ssh_trust.client_key(self.state_dir)[1]
            own = view.user == own_pairing.ACCOUNT
            way = own_sign_in.OwnKey(line, bundle, self._password, self._own_password()) if own else None
            done = pairing.switch_server(client, self.state_dir, bundle, line, plan,
                                         pairing.old_server(facts, view.port), self.chooser, password=self._password,
                                         mode=self.mode, audit=self.audit, via=self.via, host=view.host,
                                         user=self.user, key_way=way)
        finally:
            client.close()
        done.own = own
        return person_steps.adopt_switched_board(self.state_dir, view.device_id, view.host, self.user, done,
                                                 via=self.via, audit=self.audit, output_dirs=self.output_dirs)


def use_other(state_dir: Path, device_id: str, *, via: str, audit: Any, mode: str = key_tiers.MODE_PRIVATE,
              output_dirs: Sequence[Path] = ()) -> person_steps.BoardSwitch:
    """From now on the framework uses the board's other SSH server, which runs already: its host key must be the one
    the person confirmed and the framework's key must sign in there. The board is not changed. The person's step."""
    require_person(via, "Using a board's other SSH server")
    state_dir = Path(state_dir)
    view = _view(state_dir, device_id)
    other = view.other
    if other is None:
        raise SwitchRefused("no_other")
    if other.state != openssh_switch.RUNNING:
        raise SwitchRefused("off", server=other.server)
    if other.server == openssh_switch.DROPBEAR and not key_tiers.allowed(key_tiers.TIER_DROPBEAR, mode):
        raise SwitchRefused("enterprise", server=other.server)
    key = ssh_servers.trusted_key_at(state_dir, view.host, other.port)
    if key is None:
        raise SwitchRefused("no_answer", server=other.server)
    if not key_login.signs_in(view.host, other.port, state_dir, user=view.user):
        raise SwitchRefused("sign_in", server=other.server)
    tier = key_tiers.TIER_ROOT if other.server == openssh_switch.OPENSSH else key_tiers.TIER_DROPBEAR
    outcome = pairing.PairOutcome(tier, tier=tier, endpoint=Endpoint(view.host, other.port), key=key)
    outcome.own = view.user == own_pairing.ACCOUNT
    before = openssh_switch.DROPBEAR if other.server == openssh_switch.OPENSSH else openssh_switch.OPENSSH
    # what the framework used until now is the other one from here on; whether it still answers shows at the next use
    outcome.other = openssh_switch.OtherServer(before, view.port, signs_in=True)
    switch = person_steps.adopt_switched_board(state_dir, view.device_id, view.host, view.user, outcome, via=via,
                                               audit=audit, output_dirs=output_dirs)
    pairing._step(audit, via, f"board_{other.server}_used", {"port": other.port, "tier": tier})
    return switch


__all__ = ["KINDS", "SshSwitch", "SwitchRefused", "use_other"]
