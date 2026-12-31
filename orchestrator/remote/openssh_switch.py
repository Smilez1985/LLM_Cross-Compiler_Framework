#!/usr/bin/env python3
"""
The switch of a board between OpenSSH and Dropbear (DESIGN, decision round 171, further below) and, first, to OpenSSH
(decision of 2026-10-31, Dropbear tiers, addendum 2): when the person says yes, the
framework's board setup installs OpenSSH if it is not there, like any other dependency of the installer, then pairs
with the root-owned key line. It follows install.sh's way (one system family from ID and ID_LIKE in /etc/os-release,
the distribution's own package manager, known package names per family, a plan shown first and a plain report after):

- plan(facts): what will happen, as lines for the person, from the board's TierFacts (key_tiers.py): the package
  manager and the packages, the port the new sshd answers on (SWITCH_PORT, next to Dropbear, which keeps port 22 and
  the current session until the person removes it), the checks (sshd -t), the start. SwitchUnavailable when the board
  cannot take it (no sudo, no package manager the switch knows).
- the setup operation openssh-install (run once with sudo by the unrestricted login of the pairing): installs the
  packages only when sshd is missing, writes llmcf's port drop-in first (so a package that starts sshd at once never
  fights Dropbear for port 22), makes missing host keys (ssh-keygen -A), checks the configuration (sshd -t) and starts
  sshd; answers openssh=installed|present port=N, or openssh=unavailable reason=WORD.
- wait_until_answers(): the current session stays open until the new sshd answers on its port.
- the setup operation dropbear-disable (remove_dropbear): only after a separate yes of the person, over the new
  sshd's login (the way in stays open): the init system stops and disables the dropbear service first, then the
  board's own package manager removes only the packages that provide the running SSH server (Debian: dropbear,
  dropbear-bin, dropbear-run as installed; Arch, Fedora, openSUSE: dropbear; gate.DROPBEAR_PACKAGES), with remove,
  never purge and never autoremove, so its configuration stays. Alpine is disable-only: apk del would also remove
  the libraries only Dropbear pulled in, so Dropbear is stopped and switched off there and its packages (dropbear,
  dropbear-openrc) stay, refused with the reason dependents and a plain note (alpine_note).
  dropbear-initramfs (the disk unlock at boot) is never removed, and the dropbear-bin it needs stays with it. The
  removal is refused, with nothing removed, when the package manager would take any other package with them (apt's
  simulation, rpm's test) or when it fails; a board without a package manager the switch knows gets the init
  system's disable only, with a plain note. The framework never removes Dropbear on its own.

DietPi: OpenSSH is installed and Dropbear removed with apt, DietPi's package manager underneath, like on any Debian
system; DietPi's own software list is not used or changed.

The other direction and the way back (decision round 171), with the same plan, answers and checks:

- plan_dropbear(facts, port, service): Dropbear beside OpenSSH. A Dropbear the board had before comes back as its own
  service on the port it had (`service` "dropbear"); one the framework installs runs as LLMCF_SERVICE with its port on
  the command line, so no configuration file of the distribution is changed, and takes no root login (-w).
- the setup operation dropbear-install starts it; dropbear-off and openssh-off stop and disable the server the person
  no longer wants, over the login at the new one, and leave its packages installed, so the way back needs no download.
- port_beside(port): where the new server listens while the old one is on `port`.

Every step is written to the audit log by the caller (remote/pairing.py), with the plan's fixed words only.
"""

import re
import socket
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Tuple

from orchestrator.remote import gate, own_account
from orchestrator.remote.gate import define
from orchestrator.utils.said import say

OPENSSH, DROPBEAR = "openssh", "dropbear"
SERVERS = (OPENSSH, DROPBEAR)
SWITCH_PORT = 2222
SSH_PORT = 22
WAIT_SECONDS = 60.0
# The packages of OpenSSH's server and of ssh-keygen per package manager (the names each distribution ships).
PACKAGES = {
    "apt-get": ("openssh-server", "openssh-client"),
    "dnf": ("openssh-server", "openssh-clients"),
    "zypper": ("openssh-server", "openssh-clients"),
    "pacman": ("openssh",),
    "apk": ("openssh-server", "openssh-keygen"),
}
# Dropbear's server program per package manager. Debian's dropbear-bin holds the program without a service, so nothing
# starts on the port OpenSSH still has; the other distributions leave the service of the package switched off.
SERVER_PACKAGES = {"apt-get": ("dropbear-bin",), "dnf": ("dropbear",), "zypper": ("dropbear",),
                   "pacman": ("dropbear",), "apk": ("dropbear",)}
# The service of a Dropbear the board had before, and the one the framework writes for a Dropbear it installs.
BOARD_SERVICE, LLMCF_SERVICE = "dropbear", "llmcf-dropbear"
SERVICES = (BOARD_SERVICE, LLMCF_SERVICE)
SYSTEMD_UNIT = f"/etc/systemd/system/{LLMCF_SERVICE}.service"
OPENRC_SCRIPT = f"/etc/init.d/{LLMCF_SERVICE}"
# The package manager of each system family (install.sh's families).
FAMILY_MANAGER = {"debian": "apt-get", "fedora": "dnf", "suse": "zypper", "arch": "pacman", "alpine": "apk"}
INSTALL_COMMANDS = {
    "apt-get": "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends",
    "dnf": "dnf install -y",
    "zypper": "zypper --non-interactive install",
    "pacman": "pacman -S --noconfirm --needed",
    "apk": "apk add --no-cache",
}
# What runs before the first install, as install.sh's pkg_install does it: apt and apk read their package lists anew
# (a fresh image, DietPi's among them, often ships without them, and then no package is found); dnf and zypper do it
# themselves; pacman never (pacman -Sy alone is a partial upgrade, which Arch does not support), so a board without
# pacman's package database is told to update its system first (PACMAN_SYNC_DIR, as install.sh checks it).
PREPARE_COMMANDS = {"apt-get": "apt-get update", "apk": "apk update"}
PACMAN_SYNC_DIR = "/var/lib/pacman/sync"
# How long the install may stay silent (its output stays on the board): reading the package lists and installing
# OpenSSH on a small board with a slow card or mirror takes minutes, and a cut connection must never stop the package
# manager halfway (the transport's default is 120 seconds).
INSTALL_TIMEOUT = 1800.0
DROPIN = "/etc/ssh/sshd_config.d/llmcf-port.conf"
# Socket-activated OpenSSH (Ubuntu 22.10 and later: ssh.socket listens, sshd starts per connection): systemd's
# sshd-socket-generator turns the Port lines of sshd_config into ssh.socket's ListenStream only at `systemctl
# daemon-reload`, and only a restart of ssh.socket makes it listen there; restarting ssh.service alone keeps port 22.
SSH_SOCKET = "ssh.socket"
# How Dropbear's packages are removed after the person's separate yes, per query program of gate.DROPBEAR_PACKAGES:
# remove (never purge: the configuration stays) and never autoremove (no other package goes with them).
REMOVE_COMMANDS = {
    "dpkg": "env DEBIAN_FRONTEND=noninteractive apt-get remove -y -o APT::Get::AutomaticRemove=false",
    "pacman": "pacman -R --noconfirm",
    "dnf": "dnf remove -y --noautoremove",
    "zypper": "zypper --non-interactive remove --no-clean-deps",
}


class SwitchUnavailable(ValueError):
    """The board cannot be switched to OpenSSH by the framework (`reason`, a word of gate.SETUP_REASONS or below)."""

    def __init__(self, reason: str, text: str):
        super().__init__(text)
        self.reason = reason


# The last ones belong to the removal of Dropbear after the person's separate yes (remove_dropbear; no-manager as well):
# Dropbear is stopped and disabled then, only its packages stay.
SWITCH_REASONS = ("no-manager", "install", "lists", "no-package-db", "install-timeout", "host-key", "selinux",
                  "no-sshd", "sshd-config", "start", "no-answer", "no-packages", "remove", "dependents",
                  "remove-timeout", "no-dropbear", "dropbear-verify", "sign-in", "host-key-changed")
# The removals that stopped and disabled Dropbear but did not remove its packages
REMOVAL_NOTES = ("no-manager", "no-packages", "remove", "dependents")


def switch_text(word: str) -> str:
    """What a reason word of the switch or of Dropbear's removal means, in the person's words; a word of the setup
    steps has its own there (gate.reason_text)."""
    return say(f"pair.switch.{word}") if word in SWITCH_REASONS else gate.reason_text(word)


def alpine_note() -> str:
    """Alpine is disable-only (the maintainer's decision): `apk del` removes every package that only the removed ones
    pulled in, so it would also take libraries Dropbear brought; the framework never runs it, Dropbear is stopped and
    switched off, and the person reads why in plain words."""
    return say("pair.alpine")


def manager_for(facts: Any) -> str:
    """The package manager the switch uses on this board ("" when none it knows is there): the family's own, else the
    first one the board has (DietPi installs through apt underneath)."""
    have = tuple(getattr(facts, "managers", ()) or ())
    family = FAMILY_MANAGER.get(getattr(facts, "family", ""), "")
    if family and family in have:
        return family
    return next((m for m in have if m in PACKAGES), "")


RUNNING, OFF, REMOVED = "running", "off", "removed"
STATES = (RUNNING, OFF, REMOVED)
KEEP, REMOVE = "keep", "remove"   # with OFF the person's three answers about the old server


@dataclass(frozen=True)
class OtherServer:
    """The board's SSH server the framework does not use: where it listens, whether it runs (STATES) and whether the
    framework's key signed in there when it was last tried."""
    server: str
    port: int
    state: str = RUNNING
    signs_in: bool = False

    def as_dict(self) -> dict:
        return {"server": self.server, "port": self.port, "state": self.state, "signs_in": self.signs_in}

    @classmethod
    def of(cls, row: Any) -> Optional["OtherServer"]:
        """The record's row checked again; None when there is none or it is damaged."""
        if not isinstance(row, dict) or row.get("server") not in SERVERS or row.get("state") not in STATES:
            return None
        port = row.get("port")
        if type(port) is not int or not 0 < port < 65536:
            return None
        return cls(row["server"], port, row["state"], row.get("signs_in") is True)


@dataclass(frozen=True)
class SwitchPlan:
    """What the switch does, shown before the person's yes: the package `manager`, the `packages` (none when OpenSSH is
    there already), the `port` of the new sshd and the person's `lines`; `dropbear_packages`: the installed packages
    that provide Dropbear as the board named them (gate.DROPBEAR_PACKAGES), for the later separate question."""
    manager: str
    packages: Tuple[str, ...]
    port: int
    dietpi: bool
    lines: Tuple[str, ...]
    dropbear_packages: Tuple[str, ...] = ()
    server: str = OPENSSH   # the server this plan starts
    service: str = ""       # Dropbear's service (SERVICES)

    def as_dict(self) -> dict:
        return {"server": self.server,
                "manager": self.manager, "packages": list(self.packages), "port": self.port, "dietpi": self.dietpi,
                "dropbear_packages": list(self.dropbear_packages)}

    def removable(self) -> Tuple[str, ...]:
        """The packages the separate yes removes (what the board's dropbear-disable decides again on the board):
        every Dropbear package but dropbear-initramfs, and without dropbear-bin while dropbear-initramfs needs it."""
        return removable_packages(self.dropbear_packages)


def removable_packages(installed) -> Tuple[str, ...]:
    """Of the installed Dropbear packages, the ones that provide the SSH server and may go (gate.DROPBEAR_KEEP stays,
    and dropbear-bin with dropbear-initramfs)."""
    have = tuple(installed or ())
    keep = set(gate.DROPBEAR_KEEP)
    if keep & set(have):
        keep.add("dropbear-bin")
    return tuple(p for p in have if p not in keep)


def port_beside(port: int) -> int:
    """The port of the new server while the old one listens on `port`."""
    return SSH_PORT if int(port or 0) == SWITCH_PORT else SWITCH_PORT


def _needs(facts: Any) -> str:
    """The package manager the switch uses; SwitchUnavailable without sudo or a manager it knows."""
    if not getattr(facts, "sudo_ok", False):
        raise SwitchUnavailable("no-sudo", say("pair.switch.needs_sudo", why=gate.reason_text("no-sudo")))
    manager = manager_for(facts)
    if not manager:
        raise SwitchUnavailable("no-manager", switch_text("no-manager"))
    return manager


def _install_line(manager: str, packages: Tuple[str, ...], server: str) -> str:
    """The plan's line for what is installed."""
    prepare = PREPARE_COMMANDS.get(manager, "")
    install = f"{INSTALL_COMMANDS[manager]} " + " ".join(packages)
    return say("pair.plan.install", server=say(f"pair.server.{server}"),
               commands=say("pair.plan.prepare", first=prepare, second=install)
               if prepare else install)


def plan_dropbear(facts: Any, port: int = SWITCH_PORT, service: str = LLMCF_SERVICE) -> SwitchPlan:
    """The plan of the switch to Dropbear for a board with `facts`; SwitchUnavailable when it cannot run, also when the
    board's tools cannot check the framework's signature (without that check its key would open a shell)."""
    if service not in SERVICES:
        raise ValueError(f"not a service of Dropbear: {service!r}")
    manager = _needs(facts)
    if not getattr(facts, "can_verify", False):
        raise SwitchUnavailable("dropbear-verify", switch_text("dropbear-verify"))
    packages = () if getattr(facts, "dropbear", "") == "yes" else SERVER_PACKAGES[manager]
    start = say("pair.plan.dropbear_back", port=port) if service == BOARD_SERVICE else \
        say("pair.plan.dropbear_start", port=port, service=LLMCF_SERVICE)
    lines = (_install_line(manager, packages, DROPBEAR) if packages else say("pair.plan.dropbear_there"), start,
             say("pair.plan.session"), say("pair.plan.dropbear_key", port=port), say("pair.plan.openssh_stays"))
    return SwitchPlan(manager=manager, packages=packages, port=int(port), dietpi=getattr(facts, "dietpi", "") == "yes",
                      lines=lines, dropbear_packages=tuple(getattr(facts, "dropbear_packages", ()) or ()),
                      server=DROPBEAR, service=service)


def plan(facts: Any, port: int = SWITCH_PORT) -> SwitchPlan:
    """The plan of the switch for a board with `facts` (key_tiers.TierFacts); SwitchUnavailable when it cannot run."""
    manager = _needs(facts)
    present = getattr(facts, "openssh", "") == "yes"
    packages = () if present else PACKAGES[manager]
    dietpi = getattr(facts, "dietpi", "") == "yes"
    lines = []
    lines.append(_install_line(manager, packages, OPENSSH) if packages else say("pair.plan.there"))
    lines += [say("pair.plan.start", port=port, file=DROPIN), say("pair.plan.session"),
              say("pair.plan.key", port=port), say("pair.plan.dropbear")]
    installed = tuple(getattr(facts, "dropbear_packages", ()) or ())
    going = removable_packages(installed)
    if manager == "apk":
        lines.append(say("pair.plan.alpine"))
        return SwitchPlan(manager=manager, packages=packages, port=int(port), dietpi=dietpi, lines=tuple(lines),
                          dropbear_packages=installed)
    lines.append(say("pair.plan.remove", going=f" ({', '.join(going)})" if going else ""))
    if set(gate.DROPBEAR_KEEP) & set(installed):
        lines.append(say("pair.plan.initramfs"))
    if dietpi:
        lines.append(say("pair.plan.dietpi"))
    return SwitchPlan(manager=manager, packages=packages, port=int(port), dietpi=dietpi, lines=tuple(lines),
                      dropbear_packages=installed)


# How every step of the switch reaches root: the person's one-time password (the first line of stdin) or sudo -n
_AS_ROOT = ('asroot() { if [ -n "$llmcf_pw" ]; then printf "%s\\n" "$llmcf_pw" | sudo -S -p "" "$@"; '
            'else sudo -n "$@"; fi; }',
            # root_write FILE LINE...: the lines are arguments, never stdin, where asroot sends the password
            "root_write() { asroot sh -c 'llmcf_f=$1; shift; printf \"%s\\n\" \"$@\" > \"$llmcf_f\"' sh \"$@\"; }",
            "command -v sudo >/dev/null 2>&1 || no no-sudo")


def _head(server: str) -> list:
    """The first sh lines of a step for `server`: the password line, `no` (the step's refusal), root."""
    return ["set -u", "umask 022", own_account.SBIN_PATH, 'IFS= read -r llmcf_pw || llmcf_pw=""',
            f'no() {{ echo "{server}=unavailable reason=$1"; exit 0; }}', *_AS_ROOT]


def _packages_sh(manager: str, packages: Tuple[str, ...], indent: str = "  ") -> list:
    """The sh lines that install `packages` as install.sh does it."""
    install = INSTALL_COMMANDS[manager] + " " + " ".join(packages)
    prepare = PREPARE_COMMANDS.get(manager, "")
    return [*([f"{indent}ls {PACMAN_SYNC_DIR}/*.db >/dev/null 2>&1 || no no-package-db"]
              if manager == "pacman" else []),
            *([f"{indent}asroot sh -c '{prepare}' >/dev/null 2>&1 || no lists"] if prepare else []),
            f"{indent}asroot sh -c '{install}' >/dev/null 2>&1 || no install"]


def _selinux_sh(port: str) -> list:
    """SELinux (Fedora, RHEL) lets an SSH server bind only ports labelled for it: the switch's port gets the label."""
    return ['if command -v getenforce >/dev/null 2>&1 && [ "$(getenforce 2>/dev/null)" = Enforcing ]; then',
            "  command -v semanage >/dev/null 2>&1 || no selinux",
            f"  {{ asroot semanage port -a -t ssh_port_t -p tcp {port} || asroot semanage port -m -t ssh_port_t -p tcp "
            f"{port}; }} >/dev/null 2>&1 || no selinux",
            "fi"]


def _install_script(manager: str, port: str) -> str:
    return "\n".join([
        *_head(OPENSSH),
        "asroot true >/dev/null 2>&1 || no sudo",
        "llmcf_was=present",
        # llmcf's port first: a package that starts sshd at once (Debian) then never fights Dropbear for port 22
        "asroot mkdir -p /etc/ssh/sshd_config.d >/dev/null 2>&1 || no sudo",
        "llmcf_sshd() { command -v sshd 2>/dev/null || { [ -x /usr/sbin/sshd ] && echo /usr/sbin/sshd; }; }",
        # an sshd that comes back on the port its own configuration names needs no port line of llmcf's
        "llmcf_ports=; [ -z \"$(llmcf_sshd)\" ] || llmcf_ports=$(asroot \"$(llmcf_sshd)\" -T 2>/dev/null | "
        "sed -n 's/^port //p')",
        f'if [ "$llmcf_ports" = {port} ]; then llmcf_own=yes; else llmcf_own=no',
        f"  root_write {DROPIN} 'Port {port}' >/dev/null 2>&1 || no sudo",
        "fi",
        'if [ -z "$(llmcf_sshd)" ]; then',
        *_packages_sh(manager, PACKAGES[manager]),
        "  llmcf_was=installed",
        "fi",
        'llmcf_s=$(llmcf_sshd) || no no-sshd',
        '[ -n "$llmcf_s" ] || no no-sshd',
        # a configuration that does not read the drop-in folder gets the port line itself (the earlier file kept)
        "if [ $llmcf_own = no ] && "
        "! asroot grep -qi '^[[:space:]]*Include[[:space:]].*sshd_config.d' /etc/ssh/sshd_config 2>/dev/null; then",
        f"  asroot grep -qx 'Port {port}' /etc/ssh/sshd_config 2>/dev/null || {{ asroot cp -p /etc/ssh/sshd_config "
        "/etc/ssh/sshd_config.llmcf-backup && "
        f"asroot sh -c 'printf \"\\nPort %s\\n\" {port} >> /etc/ssh/sshd_config'; }} >/dev/null 2>&1 || no sudo",
        "fi",
        "asroot ssh-keygen -A >/dev/null 2>&1 || true",
        'asroot "$llmcf_s" -t >/dev/null 2>&1 || no sshd-config',
        *_selinux_sh(port),
        "if [ -d /run/systemd/system ]; then",
        # the port drop-in is read by systemd's generators only after a daemon-reload (ssh.socket's ListenStream)
        "  asroot systemctl daemon-reload >/dev/null 2>&1 || true",
        f"  if systemctl is-enabled --quiet {SSH_SOCKET} 2>/dev/null || systemctl is-active --quiet {SSH_SOCKET} "
        "2>/dev/null; then",
        f"    asroot systemctl restart {SSH_SOCKET} >/dev/null 2>&1 || no start",
        "  else",
        "    { asroot systemctl enable ssh || asroot systemctl enable sshd; } >/dev/null 2>&1",
        "    { asroot systemctl restart ssh || asroot systemctl restart sshd; } >/dev/null 2>&1 || no start",
        "  fi",
        "elif command -v rc-service >/dev/null 2>&1; then",
        "  asroot rc-update add sshd default >/dev/null 2>&1",
        "  asroot rc-service sshd restart >/dev/null 2>&1 || no start",
        "else",
        '  asroot "$llmcf_s" >/dev/null 2>&1 || no start',
        "fi",
        f'echo "openssh=$llmcf_was port={port}"',
    ])


define("openssh-install", ("word", "uint"), lambda manager, port, rest="": _install_script(manager, port), gate=False,
       refuse=lambda args: "" if args[0] in PACKAGES and 0 < int(args[1]) < 65536 else
       "not a package manager or port of the switch",
       doc="the switch to OpenSSH: install it if it is not there (sudo once), its port next to Dropbear, sshd -t, start")


def _dropbear_script(manager: str, port: str, service: str) -> str:
    """dropbear-install: Dropbear installed if it is not there, started beside OpenSSH on `port`: the board's own
    service as it was, or LLMCF_SERVICE written by this step."""
    q = LLMCF_SERVICE
    own = [
        "asroot mkdir -p /etc/dropbear >/dev/null 2>&1 || no sudo",
        "if [ -d /run/systemd/system ]; then",
        f"  root_write {SYSTEMD_UNIT} '[Unit]' 'Description=Dropbear SSH server, set up by llmcf' "
        "'After=network.target' '' "
        # -R makes missing host keys, -w takes no root login
        f"'[Service]' \"ExecStart=$llmcf_s -F -E -R -w -p {port}\" 'KillMode=process' 'Restart=on-failure' '' "
        "'[Install]' 'WantedBy=multi-user.target' >/dev/null 2>&1 || no sudo",
        "  asroot systemctl daemon-reload >/dev/null 2>&1 || no start",
        f"  asroot systemctl enable {q} >/dev/null 2>&1 || no start",
        f"  asroot systemctl restart {q} >/dev/null 2>&1 || no start",
        "elif command -v rc-service >/dev/null 2>&1; then",
        f"  root_write {OPENRC_SCRIPT} '#!/sbin/openrc-run' 'description=\"Dropbear SSH server, set up by llmcf\"' "
        f"\"command=$llmcf_s\" 'command_args=\"-R -w -p {port} -P /run/{q}.pid\"' 'pidfile=/run/{q}.pid' "
        "'depend() { need net; }' >/dev/null 2>&1 || no sudo",
        f"  asroot chmod 0755 {OPENRC_SCRIPT} >/dev/null 2>&1 || no sudo",
        f"  asroot rc-update add {q} default >/dev/null 2>&1 || no start",
        f"  asroot rc-service {q} restart >/dev/null 2>&1 || no start",
        "else no start; fi",
    ]
    board = [
        "if [ -d /run/systemd/system ]; then",
        f"  asroot systemctl enable --now {BOARD_SERVICE} >/dev/null 2>&1 || no start",
        "elif command -v rc-service >/dev/null 2>&1; then",
        f"  asroot rc-update add {BOARD_SERVICE} default >/dev/null 2>&1 || no start",
        f"  asroot rc-service {BOARD_SERVICE} restart >/dev/null 2>&1 || no start",
        "else no start; fi",
    ]
    return "\n".join([
        *_head(DROPBEAR),
        "asroot true >/dev/null 2>&1 || no sudo",
        "llmcf_was=present",
        "llmcf_find() { command -v dropbear 2>/dev/null || "
        "{ [ -x /usr/sbin/dropbear ] && echo /usr/sbin/dropbear; }; }",
        'if [ -z "$(llmcf_find)" ]; then',
        *_packages_sh(manager, SERVER_PACKAGES[manager]),
        "  llmcf_was=installed",
        "fi",
        "llmcf_s=$(llmcf_find) || no no-dropbear",
        # the program's path goes into a service file: a plain absolute path or nothing
        'case $llmcf_s in /*[!A-Za-z0-9._/-]*) no no-dropbear ;; /*) ;; *) no no-dropbear ;; esac',
        *_selinux_sh(port),
        *(board if service == BOARD_SERVICE else own),
        f'echo "dropbear=$llmcf_was port={port}"',
    ])


define("dropbear-install", ("word", "uint", "word"),
       lambda manager, port, service, rest="": _dropbear_script(manager, port, service), gate=False,
       refuse=lambda args: "" if args[0] in SERVER_PACKAGES and 0 < int(args[1]) < 65536 and args[2] in SERVICES else
       "not a package manager, port or service of the switch",
       doc="the switch to Dropbear: install it if it is not there (sudo once), start it on its port next to OpenSSH")

# Dropbear's services stopped and disabled: the framework's own and the board's, whichever is there. A board without
# either has nothing this step can stop.
_DROPBEAR_STOP = [
    "llmcf_any=no",
    "if [ -d /run/systemd/system ]; then",
    f"  for llmcf_v in {' '.join(SERVICES)}; do",
    '    systemctl cat "$llmcf_v" >/dev/null 2>&1 || continue',
    '    asroot systemctl disable --now "$llmcf_v" >/dev/null 2>&1 || no start; llmcf_any=yes',
    "  done",
    "elif command -v rc-service >/dev/null 2>&1; then",
    f"  for llmcf_v in {' '.join(SERVICES)}; do",
    '    rc-service -e "$llmcf_v" >/dev/null 2>&1 || continue',
    '    asroot rc-update del "$llmcf_v" default >/dev/null 2>&1',
    '    asroot rc-service "$llmcf_v" stop >/dev/null 2>&1 || no start; llmcf_any=yes',
    "  done",
    "fi",
    "[ $llmcf_any = yes ] || no start",
]
DROPBEAR_OFF = "\n".join([*_head(DROPBEAR), *_DROPBEAR_STOP, 'echo "dropbear=disabled"'])
define("dropbear-off", (), lambda rest="": DROPBEAR_OFF, gate=False,
       doc="after the person's yes: Dropbear stopped and disabled, its packages stay for the way back")
OPENSSH_OFF = "\n".join([
    *_head(OPENSSH),
    "if [ -d /run/systemd/system ]; then",
    "  llmcf_any=no",
    # ssh.socket would start sshd again at the next connection; an alias (Debian's sshd) is its unit under another name
    "  for llmcf_v in ssh.socket sshd.socket ssh.service sshd.service; do",
    '    [ "$(systemctl show -p LoadState --value "$llmcf_v" 2>/dev/null)" = loaded ] || continue',
    '    [ "$(systemctl show -p Id --value "$llmcf_v" 2>/dev/null)" = "$llmcf_v" ] || continue',
    '    asroot systemctl disable --now "$llmcf_v" >/dev/null 2>&1 || no start; llmcf_any=yes',
    "  done",
    "  [ $llmcf_any = yes ] || no start",
    "elif command -v rc-service >/dev/null 2>&1; then",
    "  asroot rc-update del sshd default >/dev/null 2>&1",
    "  asroot rc-service sshd stop >/dev/null 2>&1 || no start",
    "else no start; fi",
    'echo "openssh=disabled"',
])
define("openssh-off", (), lambda rest="": OPENSSH_OFF, gate=False,
       doc="after the person's yes: OpenSSH's server stopped and disabled (over Dropbear's login), its packages stay")

DROPBEAR_DISABLE = "\n".join([
    # stdin: a line with the person's one-time password (empty: sudo -n only). Runs over the new sshd's login, so
    # stopping Dropbear never cuts this session. Answers fixed words only.
    "set -u",
    own_account.SBIN_PATH,
    'IFS= read -r llmcf_pw || llmcf_pw=""',
    'no() { echo "dropbear=unavailable reason=$1"; exit 0; }',
    # Dropbear is stopped and disabled from here on: how its packages went (removal=removed|none|refused, reason=WORD
    # or -, packages=the ones removed, or kept by a refusal, comma-separated, or none; tool=the query program asked)
    "llmcf_tool=",
    'off() { echo "dropbear=$1 removal=$2 reason=$3 packages=${4:-none} tool=${llmcf_tool:-none}"; exit 0; }',
    'asroot() { if [ -n "$llmcf_pw" ]; then printf "%s\\n" "$llmcf_pw" | sudo -S -p "" "$@"; '
    'else sudo -n "$@"; fi; }',
    "command -v sudo >/dev/null 2>&1 || no no-sudo",
    gate.dropbear_packages_sh(),
    # 1. the init system stops and disables Dropbear's service; the service llmcf wrote goes
    *_DROPBEAR_STOP,
    f"for llmcf_v in {SYSTEMD_UNIT} {OPENRC_SCRIPT}; do",
    '  [ ! -e "$llmcf_v" ] || asroot rm -f "$llmcf_v" >/dev/null 2>&1',
    "done",
    # 2. only the packages that provide the SSH server: never dropbear-initramfs, and its dropbear-bin stays with it
    "llmcf_all=$(llmcf_dbpkgs | tr '\\n' ' ')",
    "llmcf_rm=",
    "for llmcf_p in $llmcf_all; do",
    "  case $llmcf_p in",
    f"    {'|'.join(gate.DROPBEAR_KEEP)}) ;;",
    '    dropbear-bin) case " $llmcf_all " in *" dropbear-initramfs "*) ;; *) llmcf_rm="$llmcf_rm $llmcf_p" ;; '
    "esac ;;",
    '    *) llmcf_rm="$llmcf_rm $llmcf_p" ;;',
    "  esac",
    "done",
    "llmcf_tool=$(llmcf_dbtool) || off disabled none no-manager",
    '[ -n "$llmcf_rm" ] || off disabled none no-packages',
    "llmcf_list=$(echo $llmcf_rm | tr ' ' ',')",
    "case $llmcf_tool in",
    "  dpkg)",
    "    command -v apt-get >/dev/null 2>&1 || off disabled none no-manager",
    # apt's simulation names every package the removal would take: only these, else nothing is removed
    '    llmcf_sim=$(apt-get -s remove $llmcf_rm 2>/dev/null) || off disabled refused remove "$llmcf_list"',
    "    for llmcf_n in $(printf '%s\\n' \"$llmcf_sim\" | sed -n -e 's/^Remv \\([^ ]*\\).*/\\1/p' "
    "-e 's/^Purg \\([^ ]*\\).*/\\1/p'); do",
    '      case " $llmcf_rm " in *" $llmcf_n "*) ;; *) off disabled refused dependents "$llmcf_list" ;; esac',
    "    done",
    f"    asroot {REMOVE_COMMANDS['dpkg']} $llmcf_rm >/dev/null 2>&1 || off disabled refused remove "
    '"$llmcf_list" ;;',
    # pacman -R (without -c or -dd) refuses by itself when another package needs one of them
    "  pacman)",
    f"    asroot {REMOVE_COMMANDS['pacman']} $llmcf_rm >/dev/null 2>&1 || off disabled refused remove "
    '"$llmcf_list" ;;',
    # Alpine is disable-only: apk del would also remove the libraries only Dropbear pulled in (alpine_note)
    '  apk) off disabled refused dependents "$llmcf_list" ;;',
    # rpm's test removal fails when another package needs one of them; dnf or zypper then remove only these
    "  rpm)",
    '    asroot rpm -e --test $llmcf_rm >/dev/null 2>&1 || off disabled refused dependents "$llmcf_list"',
    "    if command -v dnf >/dev/null 2>&1; then",
    f"      asroot {REMOVE_COMMANDS['dnf']} $llmcf_rm >/dev/null 2>&1 || off disabled refused remove "
    '"$llmcf_list"',
    "    elif command -v zypper >/dev/null 2>&1; then",
    f"      asroot {REMOVE_COMMANDS['zypper']} $llmcf_rm >/dev/null 2>&1 || off disabled refused remove "
    '"$llmcf_list"',
    "    else off disabled none no-manager; fi ;;",
    "esac",
    'off removed removed - "$llmcf_list"',
])
define("dropbear-disable", (), lambda rest="": DROPBEAR_DISABLE, gate=False,
       doc="after the person's separate yes: Dropbear stopped and disabled by the init system, then only its packages "
           "removed with the board's package manager (never dropbear-initramfs, never purge or autoremove)")


@dataclass(frozen=True)
class DropbearRemoval:
    """What dropbear-disable did: `ok` when Dropbear is stopped and disabled; `removal` removed (its packages are
    gone), none (nothing to remove, or no package manager the switch knows) or refused (the package manager would
    have taken other packages, or failed: nothing was removed); `reason` a word of SWITCH_REASONS ("" when its
    packages were removed); `packages` the ones removed, or kept by a refusal (fixed names only); `tool` the board's package query program
    (dpkg, pacman, apk, rpm; "" when it said none)."""
    ok: bool
    removal: str = ""
    reason: str = ""
    packages: Tuple[str, ...] = ()
    tool: str = field(default="", compare=False)   # a fact for the text, not part of what happened

    @property
    def removed(self) -> bool:
        return self.ok and self.removal == "removed"

    def as_dict(self) -> dict:
        """Fixed words only, for the audit log."""
        return {"removal": self.removal or "none", "reason": self.reason, "packages": list(self.packages),
                "tool": self.tool}


_REMOVALS = ("removed", "none", "refused")
_TOOLS = ("dpkg", "pacman", "apk", "rpm")
_WORD = re.compile(r"^[a-z][a-z-]{0,23}$", re.ASCII)


def _removal(text: str) -> DropbearRemoval:
    """The answer of dropbear-disable, fixed words only (anything else counts as unknown)."""
    for line in (text or "").splitlines():
        words = dict(w.split("=", 1) for w in line.split() if "=" in w)
        state = words.get("dropbear")
        if state is None:
            continue
        reason = words.get("reason", "-")
        reason = reason if _WORD.fullmatch(reason) else ("" if reason == "-" else "unknown")
        if state not in ("removed", "disabled"):
            return DropbearRemoval(False, reason=reason or "unknown")
        removal = words.get("removal", "none")
        packages = tuple(p for p in words.get("packages", "none").split(",") if gate.DROPBEAR_PACKAGE.fullmatch(p))
        tool = words.get("tool", "")
        return DropbearRemoval(True, removal=removal if removal in _REMOVALS else "none", reason=reason,
                               packages=packages, tool=tool if tool in _TOOLS else "")
    return DropbearRemoval(False, reason="unknown")


def remove_dropbear(run: Callable[..., object], password: str = "") -> DropbearRemoval:
    """dropbear-disable over `run` (the new sshd's login), only after the person's separate yes: Dropbear stopped and
    disabled, then its packages removed with the board's package manager (DropbearRemoval says what happened)."""
    if "\n" in password or "\r" in password:
        return DropbearRemoval(False, reason="sudo")
    try:
        result = run(gate.script("dropbear-disable"), stdin=[(password + "\n").encode("utf-8")],
                     timeout=INSTALL_TIMEOUT)
    except (socket.timeout, TimeoutError):
        return DropbearRemoval(False, reason="remove-timeout")
    return _removal(getattr(result, "out", ""))


def removal_text(done: DropbearRemoval) -> str:
    """What the person reads after the separate yes (the CLI's and the GUI's report of the switch)."""
    if done.reason == "remove-timeout":   # its disable comes first, so Dropbear may already be stopped
        return say("pair.off.timeout")
    if not done.ok:
        return say("pair.off.failed", why=switch_text(done.reason))
    if done.removed:
        return say("pair.off.removed", packages=", ".join(done.packages))
    if done.tool == "apk":
        return say("pair.off.alpine", note=alpine_note())
    if done.reason == "no-manager":
        note = say("pair.off.no-manager")
    else:
        note = switch_text(done.reason) if done.reason else say("pair.off.nothing")
    return say("pair.off.stays", note=note)


def _answer(text: str, key: str) -> Tuple[bool, str, str]:
    """(ok, reason, state) of an answer key=STATE or key=unavailable reason=WORD."""
    for line in (text or "").splitlines():
        words = dict(w.split("=", 1) for w in line.split() if "=" in w)
        if key in words:
            if words[key] == "unavailable":
                return False, words.get("reason", "unknown"), ""
            return True, "", words[key]
    return False, "unknown", ""


def install(run: Callable[..., object], the_plan: SwitchPlan, password: str = "") -> Tuple[bool, str, str]:
    """The plan's server over `run` (an unrestricted login of the person; openssh-install or dropbear-install), sudo -n
    or the person's one-time `password` (on stdin). (ok, reason, "installed"|"present")."""
    if "\n" in password or "\r" in password:
        return False, "sudo", ""
    call = gate.script("openssh-install", the_plan.manager, str(the_plan.port)) if the_plan.server == OPENSSH else \
        gate.script("dropbear-install", the_plan.manager, str(the_plan.port), the_plan.service)
    try:
        result = run(call,
                     stdin=[(password + "\n").encode("utf-8")], timeout=INSTALL_TIMEOUT)
    except (socket.timeout, TimeoutError):
        return False, "install-timeout", ""
    return _answer(getattr(result, "out", ""), the_plan.server)


def switch_off(run: Callable[..., object], server: str, password: str = "") -> Tuple[bool, str]:
    """Stops and disables `server` over `run`, the person's login at the other one; its packages stay. (ok, reason)."""
    if server not in SERVERS:
        raise ValueError(f"not an SSH server of the switch: {server!r}")
    if "\n" in password or "\r" in password:
        return False, "sudo"
    try:
        result = run(gate.script(f"{server}-off"), stdin=[(password + "\n").encode("utf-8")])
    except (socket.timeout, TimeoutError):
        return False, "remove-timeout"
    ok, reason, _state = _answer(getattr(result, "out", ""), server)
    return ok, reason


def off_text(server: str, ok: bool, reason: str = "") -> str:
    """What the person reads after switch_off."""
    name = say(f"pair.server.{server}")
    return say("pair.off.kept", server=name) if ok else say("pair.off.not_off", server=name, why=switch_text(reason))


def banner_of(host: str, port: int, timeout: float = 5.0) -> str:
    """The SSH identification line the server at host:port sends first ("" when nothing answers)."""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout) as sock:
            sock.settimeout(timeout)
            data = sock.recv(256)
    except OSError:
        return ""
    line = data.split(b"\n", 1)[0].decode("ascii", errors="replace").strip()
    return line if line.startswith("SSH-") else ""


def wait_until_answers(host: str, port: int, *, server: str = OPENSSH, seconds: float = WAIT_SECONDS,
                       banner: Callable[..., str] = banner_of, clock: Callable[[], float] = time.monotonic,
                       sleep: Callable[[float], None] = time.sleep) -> str:
    """Waits (the current session stays open meanwhile) until `server` answers at host:port; its banner, or
    "" when none did within `seconds`."""
    end = clock() + seconds
    while True:
        seen = banner(host, port)
        if server in seen.lower():
            return seen
        if clock() >= end:
            return ""
        sleep(1.0)


__all__ = ["BOARD_SERVICE", "DROPBEAR", "DROPIN", "DropbearRemoval", "FAMILY_MANAGER", "INSTALL_COMMANDS",
           "INSTALL_TIMEOUT", "KEEP", "LLMCF_SERVICE", "OFF", "OPENSSH", "OtherServer", "PACKAGES", "PACMAN_SYNC_DIR",
           "PREPARE_COMMANDS", "REMOVAL_NOTES", "REMOVE", "REMOVED", "REMOVE_COMMANDS", "RUNNING", "SERVERS",
           "SERVICES", "SSH_PORT", "SSH_SOCKET", "STATES", "SWITCH_PORT", "SWITCH_REASONS", "SwitchPlan",
           "SwitchUnavailable", "alpine_note", "banner_of", "install", "manager_for", "off_text", "plan",
           "plan_dropbear", "port_beside", "removable_packages", "removal_text", "remove_dropbear", "switch_off",
           "switch_text", "wait_until_answers"]
