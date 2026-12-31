#!/usr/bin/env python3
"""
What the framework knows about a board's two SSH servers (DESIGN, decision round 171), read from its records: the one
it uses and the other one with its state, for the person's window and command, the sentences of an unreachable board
and an AI's list of the devices. Nothing here changes a board or a record; the switch is the person's step
(ssh_switch_step.py).

fallback() is the one look at the network: when the server in use does not answer, does the other one, with the host
key the person confirmed for it? The framework never uses it by itself, it only says so.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from orchestrator.remote import key_tiers
from orchestrator.remote.openssh_switch import DROPBEAR, OPENSSH, RUNNING, OtherServer, banner_of
from orchestrator.utils.localization import ui_text

logger = logging.getLogger(__name__)
UNKNOWN = "unknown"
LOOK_SECONDS = 3.0   # a second try after one that failed: it must not make the person wait as long again
_SERVER_OF = {key_tiers.TIER_ROOT: OPENSSH, key_tiers.TIER_DROPBEAR: DROPBEAR}


@dataclass(frozen=True)
class BoardServers:
    """The SSH server the framework uses on a board (`server` OPENSSH, DROPBEAR or UNKNOWN), its address and the tier
    of the framework's key there, and the other server (None: the framework knows of none)."""
    device_id: str
    label: str
    host: str
    port: int
    user: str
    server: str
    tier: str
    other: Optional[OtherServer] = None


def overview(state_dir: Path, device_id: str) -> Optional[BoardServers]:
    """The board's servers from the records alone; None for a board that is not trusted."""
    from orchestrator.runtime.device.trusted import TrustedDevices
    store = TrustedDevices(Path(state_dir))
    device = store.get(device_id)
    if device is None:
        return None
    other = OtherServer.of(store.other_ssh_server(device_id))
    tier = store.key_tier(device_id)
    server = _SERVER_OF.get(tier, UNKNOWN)
    if server == UNKNOWN and other is not None:   # the framework knows of two, and that one is not in use
        server = DROPBEAR if other.server == OPENSSH else OPENSSH
    return BoardServers(device_id, device.label, device.host, device.port, device.user, server, tier, other)


def trusted_key_at(state_dir: Path, host: str, port: int) -> Optional[object]:
    """The host key the server at host:port presents when it is the one the person confirmed there, else None."""
    from orchestrator.remote.address import Endpoint
    from orchestrator.remote.trust import TrustStore
    from orchestrator.utils import ssh_trust
    try:
        key = ssh_trust.fetch_host_key(host, port, timeout=LOOK_SECONDS)
        known = TrustStore(Path(state_dir)).check(Endpoint(host, port), key).known
    except Exception as e:  # noqa: BLE001 - no answer, no SSH server: no fallback
        logger.info("The board's other SSH server gave no host key (%s).", type(e).__name__)
        return None
    return key if known else None


def fallback(state_dir: Path, device_id: str, mode: str = key_tiers.MODE_PRIVATE) -> Optional[OtherServer]:
    """The board's other SSH server when the framework could use it now: it was left running, the framework's key
    signed in there, it answers and presents the confirmed host key. Enterprise mode never falls back to Dropbear.
    Never raises."""
    try:
        view = overview(state_dir, device_id)
    except Exception:  # noqa: BLE001 - unreadable records: nothing is offered on a guess
        return None
    other = view.other if view is not None else None
    if view is None or other is None or other.state != RUNNING or not other.signs_in:
        return None
    if other.server == DROPBEAR and not key_tiers.allowed(key_tiers.TIER_DROPBEAR, mode):
        return None
    if other.server not in banner_of(view.host, other.port, LOOK_SECONDS).lower():
        return None
    return other if trusted_key_at(state_dir, view.host, other.port) is not None else None


def ai_facts(state_dir: Path, device_id: str) -> Dict[str, str]:
    """What an AI reads of the board's servers (list_devices): fixed words, no port and no address."""
    view = overview(state_dir, device_id)
    if view is None:
        return {}
    return {"ssh_server": view.server, "other_ssh_server": view.other.state if view.other is not None else ""}


def ai_next(state_dir: Path, device_id: str) -> str:
    """What a refusal adds for an AI when the board's other SSH server answers ("" when it does not): only the person
    decides whether the framework uses it. The callers do not all know the framework mode, so the text names what
    enterprise mode refuses (use_other checks it)."""
    other = fallback(state_dir, device_id)
    if other is None:
        return ""
    from orchestrator.utils.next_steps import NextStep, render
    step = render([NextStep("board.ssh_use_other", {"device": device_id})], "ai", "en")
    return (f" The board's other SSH server ({name(other.server, 'en')}) answers with the host key the person "
            f"confirmed for it. Only the person decides whether the framework uses it: {step}"
            + (" Enterprise mode refuses Dropbear." if other.server == DROPBEAR else ""))


def name(server: str, lang: Optional[str] = None) -> str:
    return ui_text(f"pair.server.{server}", lang)


def lines(view: BoardServers, lang: Optional[str] = None) -> List[str]:
    """The board's servers for the person."""
    out = [ui_text("boards.sshd.uses", lang, server=name(view.server, lang), port=view.port)]
    if view.tier:
        out.append(ui_text(f"boards.sshd.tier_{view.tier}", lang))
    if view.other is None:
        out.append(ui_text("boards.sshd.other_unknown", lang))
    else:
        state = view.other.state if view.other.state != RUNNING or view.other.signs_in else "running_no_key"
        out.append(ui_text(f"boards.sshd.other_{state}", lang, server=name(view.other.server, lang),
                           port=view.other.port))
    return out


__all__ = ["BoardServers", "LOOK_SECONDS", "UNKNOWN", "ai_facts", "ai_next", "fallback", "lines", "name", "overview",
           "trusted_key_at"]
