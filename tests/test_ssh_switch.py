"""The switch between a board's two SSH servers (decision round 171): the board's steps in the real sh with stand-ins
for the programs that change a computer, the person's step with its records, the fallback, and every surface."""

import os
import shutil
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from orchestrator.remote import gate, key_login, key_tiers, openssh_switch
from orchestrator.remote.openssh_switch import DROPBEAR, OPENSSH, OtherServer
from orchestrator.runtime.device import board_ops, own_pairing, person_steps, ssh_servers
from orchestrator.runtime.device import ssh_switch_step as step
from orchestrator.runtime.device.trusted import TrustedDevices
from orchestrator.utils import ssh_trust
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import in_language
from tests.file_modes import MODE_755
from tests.test_board_tiers import _Board, _Chooser, _signer
from tests.test_mojo_boards import board as trusted

POSIX = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None, reason="runs the board's sh scripts")
HOST, PERSON, SECRET, NEW = "192.0.2.7", "radxa", "Persons-Own-1", openssh_switch.SWITCH_PORT
FACTS = ("running=openssh\nopenssh=yes\ndropbear=no\nsudo=password\nkeygen=yes\nopenssl=none\nverifier=yes\n"
         "family=debian\nmanager=apt-get\nown_dropbear=no\ninit=systemd\nport=22\n")


class Audit:
    def __init__(self):
        self.rows = []

    def record(self, actor, tool, *args, **kwargs):
        from tests.audit_double import taken
        taken(actor, tool, *args, **kwargs)
        self.rows.append((tool, kwargs.get("arguments") or {}, args))

    def tools(self):
        return [row[0] for row in self.rows]


class Login(_Board):
    """A login on the board: its answers by the steps' verbs, and what a close leaves in the log."""

    def __init__(self, answers, closed):
        super().__init__(answers)
        self.close = closed

    def get_transport(self):
        return SimpleNamespace(remote_version="")


# --- the board's steps ---------------------------------------------------------------------------------------------

@pytest.fixture(params=["systemd", "openrc"])
def machine(request, tmp_path):
    """A computer with one of the two init systems. Paths of the real one lead into tmp_path, sudo runs what it is
    asked there, the init system and the package manager only write down their calls. `units`: what it knows."""
    base = tmp_path.resolve()
    log, bin_dir, system = base / "calls", base / "bin", base / "etc"
    for folder in (bin_dir, system / "systemd/system", system / "init.d", base / "sbin"):
        folder.mkdir(parents=True)
    log.write_text("", encoding="utf-8")
    if request.param == "systemd":
        (base / "run").mkdir()
    units = base / "units"
    units.write_text("ssh.service\n", encoding="utf-8")
    known = f'grep -qx "$1" "{units}"'
    dropbear = f'{base}/sbin/dropbear'
    stubs = {
        "sudo": 'while [ $# -gt 0 ]; do case $1 in -S) read -r _pw; [ "$_pw" = ' + SECRET + ' ] || exit 1; shift ;; '
                '-p) shift 2 ;; -n) shift ;; *) break ;; esac; done; exec "$@"',
        "systemctl": f'known() {{ {known}; }}; case $1 in cat) known "$2.service" || known "$2"; exit ;; '
                     f'show) if known "$5"; then [ "$3" = LoadState ] && echo loaded || echo "$5"; else '
                     f'echo not-found; fi; exit ;; esac; echo "systemctl $*" >> "{log}"',
        "rc-service": f'known() {{ {known}; }}; if [ "$1" = -e ]; then known "$2.service"; exit; fi; '
                      f'echo "rc-service $*" >> "{log}"',
        "rc-update": f'echo "rc-update $*" >> "{log}"',
        "apt-get": f'echo "apt-get $*" >> "{log}"; case "$*" in *install*) printf "#!/bin/sh\\n" > "{dropbear}"; '
                   f'chmod 755 "{dropbear}" ;; esac',
        "getenforce": "echo Disabled"}
    for name, body in stubs.items():
        (bin_dir / name).write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        (bin_dir / name).chmod(MODE_755)
    # the real programs a step reads with, without this computer's own servers and init system
    for name in ("sh", "grep", "sed", "tr", "cat", "tee", "mkdir", "chmod", "rm", "cp", "printf", "env", "true"):
        found = shutil.which(name)
        assert found, name
        os.symlink(found, bin_dir / name)

    def run(script, stdin=None, timeout=None):
        text = str(script).replace("/run/systemd/system", f"{base}/run").replace("/usr/sbin/", f"{base}/sbin/")
        text = text.replace("/etc/", f"{system}/").replace(":/usr/sbin:/sbin", f":{base}/sbin")
        done = subprocess.run([str(bin_dir / "sh"), "-c", text], input=b"".join(stdin or []), capture_output=True,
                              timeout=60, env={"PATH": str(bin_dir), "HOME": str(base)})
        return SimpleNamespace(status=done.returncode, out=done.stdout.decode(), err=done.stderr.decode())

    def calls():
        found = log.read_text(encoding="utf-8").splitlines()
        log.write_text("", encoding="utf-8")
        return found
    service = system / ("systemd/system/llmcf-dropbear.service" if request.param == "systemd"
                        else "init.d/llmcf-dropbear")
    return SimpleNamespace(run=run, calls=calls, init=request.param, units=units, program=base / "sbin/dropbear",
                           service=service, bin=bin_dir, etc=system)


def _facts(**more):
    return replace(key_tiers.TierFacts(sudo="password", family="debian", managers=("apt-get",), verifier="yes"), **more)


@POSIX
def test_dropbear_is_installed_beside_openssh_as_a_service_of_its_own(machine):
    plan = openssh_switch.plan_dropbear(_facts(), NEW)
    assert openssh_switch.install(machine.run, plan, SECRET) == (True, "", "installed")
    calls = machine.calls()
    assert calls[:2] == ["apt-get update", "apt-get install -y --no-install-recommends dropbear-bin"]
    text = machine.service.read_text(encoding="utf-8")
    assert f"-p {NEW}" in text and str(machine.program) in text and " -w " in text, "no root login"
    assert SECRET not in text
    if machine.init == "systemd":
        assert calls[2:] == ["systemctl daemon-reload", "systemctl enable llmcf-dropbear",
                             "systemctl restart llmcf-dropbear"]
    else:
        assert calls[2:] == ["rc-update add llmcf-dropbear default", "rc-service llmcf-dropbear restart"]
        assert os.access(machine.service, os.X_OK)
    assert not [c for c in calls if "ssh.service" in c or "sshd" in c], "OpenSSH is not touched"
    # a second time nothing is downloaded
    assert openssh_switch.install(machine.run, plan, SECRET) == (True, "", "present")
    assert not [c for c in machine.calls() if c.startswith("apt-get")]


@POSIX
@pytest.mark.parametrize("sudo", ["asks", "remembers", "free"])
def test_the_port_of_openssh_is_written_and_never_the_password(machine, sudo):
    """Regression (failed before: the port line went through a pipe into `sudo -S tee`, whose stdin was the password:
    the file stayed empty, and a sudo that asked for none wrote the password into it)."""
    if sudo != "asks":   # sudo takes no password from stdin, so whatever comes there reaches the program it starts
        (machine.bin / "sudo").write_text('#!/bin/sh\nwhile [ $# -gt 0 ]; do case $1 in -S|-n) shift ;; '
                                          '-p) shift 2 ;; *) break ;; esac; done; exec "$@"\n', encoding="utf-8")
    for name in ("sshd", "ssh-keygen"):
        (machine.bin / name).write_text("#!/bin/sh\n", encoding="utf-8")
        (machine.bin / name).chmod(MODE_755)
    config = machine.etc / "ssh/sshd_config"
    config.parent.mkdir()
    config.write_text("PermitRootLogin no\n", encoding="utf-8")
    plan = openssh_switch.plan(_facts(openssh="yes"), NEW)
    for _again in range(2):
        got = openssh_switch.install(machine.run, plan, "" if sudo == "free" else SECRET)
        assert got == (True, "", "present")
        dropin = config.parent / "sshd_config.d/llmcf-port.conf"
        assert dropin.read_text(encoding="utf-8") == f"Port {NEW}\n"
        # this configuration reads no drop-ins, so it gets the line itself, once
        assert config.read_text(encoding="utf-8") == f"PermitRootLogin no\n\nPort {NEW}\n"


@POSIX
def test_the_boards_own_dropbear_comes_back_as_its_own_service(machine):
    machine.program.write_text("#!/bin/sh\n", encoding="utf-8")
    machine.program.chmod(MODE_755)
    plan = openssh_switch.plan_dropbear(_facts(dropbear="yes"), 22, openssh_switch.BOARD_SERVICE)
    assert plan.packages == () and openssh_switch.install(machine.run, plan, SECRET) == (True, "", "present")
    assert machine.calls() == (["systemctl enable --now dropbear"] if machine.init == "systemd" else
                               ["rc-update add dropbear default", "rc-service dropbear restart"])
    assert not machine.service.exists()


@POSIX
def test_each_server_is_switched_off_and_keeps_its_packages(machine):
    machine.units.write_text("ssh.socket\nssh.service\nsshd.service\nllmcf-dropbear.service\n", encoding="utf-8")
    assert openssh_switch.switch_off(machine.run, OPENSSH, SECRET) == (True, "")
    calls = machine.calls()
    if machine.init == "systemd":   # the socket first: it would start the server again at the next connection
        assert calls[:2] == ["systemctl disable --now ssh.socket", "systemctl disable --now ssh.service"]
    else:
        assert calls == ["rc-update del sshd default", "rc-service sshd stop"]
    assert openssh_switch.switch_off(machine.run, DROPBEAR, SECRET) == (True, "")
    calls = machine.calls()
    assert any("llmcf-dropbear" in c for c in calls) and not any("apt-get" in c for c in calls)
    machine.units.write_text("ssh.service\n", encoding="utf-8")
    assert openssh_switch.switch_off(machine.run, DROPBEAR, SECRET) == (False, "start"), "there is none to stop"
    assert openssh_switch.switch_off(machine.run, DROPBEAR, "wrong") == (False, "start")
    assert openssh_switch.switch_off(machine.run, DROPBEAR, "a\nb") == (False, "sudo")


@POSIX
def test_a_wrong_password_and_a_missing_program_change_nothing(machine):
    plan = openssh_switch.plan_dropbear(_facts(), NEW)
    assert openssh_switch.install(machine.run, plan, "wrong") == (False, "sudo", "")
    assert machine.calls() == [] and not machine.service.exists()
    broken = machine.program.parent.parent / "bin/apt-get"
    broken.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")   # says it worked, brings no program
    assert openssh_switch.install(machine.run, plan, SECRET) == (False, "no-dropbear", "")
    assert not machine.service.exists()


def test_the_steps_take_only_the_words_of_the_switch():
    for args in (("curl", "22", "dropbear"), ("apt-get", "0", "dropbear"), ("apt-get", "22", "sshd")):
        with pytest.raises(gate.GateRefused):
            gate.script("dropbear-install", *args)
    with pytest.raises(ValueError):
        openssh_switch.switch_off(lambda *_a, **_k: None, "telnet")
    ours = {op.verb for op in gate.gate_operations()}
    assert not ours & {"dropbear-install", "dropbear-off", "openssh-off", "home-key-line"}, "never with its key"


def test_a_plan_to_dropbear_needs_sudo_a_manager_and_the_signature_check():
    for facts, reason in ((_facts(sudo="no"), "no-sudo"), (_facts(managers=()), "no-manager"),
                          (_facts(verifier="no-verifier"), "dropbear-verify")):
        with pytest.raises(openssh_switch.SwitchUnavailable) as refused:
            openssh_switch.plan_dropbear(facts)
        assert refused.value.reason == reason
    text = " ".join(in_language(line, "de") for line in openssh_switch.plan_dropbear(_facts()).lines)
    assert "OpenSSH" in text and str(NEW) in text and "pair." not in text


# --- the person's step ----------------------------------------------------------------------------------------------

@pytest.fixture
def home(tmp_path, monkeypatch):
    """A state folder with a board whose OpenSSH the framework uses as `radxa`. The second server's login answers the
    gate's steps by their verbs; `key_works` says at which ports the framework's key signs in."""
    paramiko = pytest.importorskip("paramiko")
    state = tmp_path / "state"
    state.mkdir()
    keys = {22: paramiko.ECDSAKey.generate(), NEW: paramiko.ECDSAKey.generate()}
    device = trusted(state, HOST, label="Kitchen", key=keys[22])
    TrustedDevices(state).note_key_tier(device.device_id, "root")
    h = SimpleNamespace(state=state, id=device.device_id, keys=keys, audit=Audit(), facts=FACTS, did=[], user=PERSON,
                        key_works={22, NEW}, answers={OPENSSH: 22, DROPBEAR: NEW}, installed=(True, "", "installed"),
                        chooser=_Chooser("", yes=("switch", "key")), off=(True, ""))
    old = Login({"running=": ""}, lambda: h.did.append("old closed"))
    h.old = old
    h.fresh = Login({"root-board=unavailable": "root-board=installed home=removed\n",
                     "dropbear-board=installed": "dropbear-board=installed\n"},
                    lambda: h.did.append("new closed"))

    def login(_state, _id, _host, port, user, password, on_client=None):
        assert (user, password) == (PERSON, SECRET)
        h.did.append(f"login {port}")
        return old

    def install(_run, plan, password):
        assert password == SECRET
        h.did.append(f"install {plan.server} {plan.port} {plan.service}".strip())
        return h.installed

    def signs_in(_host, port, _state, user=""):
        h.did.append(f"key {port} {user}")
        return port in h.key_works

    def fetch(_host, port, timeout=None):
        if port not in h.answers.values():
            raise ConnectionRefusedError("refused")
        return h.keys[port]
    monkeypatch.setattr(step.account_removal, "person_client", login)
    monkeypatch.setattr(gate, "read_tier_facts", lambda *_a: h.facts)
    monkeypatch.setattr(board_ops, "pairing_bundle", lambda *_a: board_ops.bundle(_signer()))
    monkeypatch.setattr(openssh_switch, "install", install)
    monkeypatch.setattr(openssh_switch, "wait_until_answers",
                        lambda _h, port, server: "SSH-2.0-x" if h.answers.get(server) == port else "")
    monkeypatch.setattr(openssh_switch, "switch_off", lambda _r, server, _p: h.did.append(f"off {server}") or h.off)
    monkeypatch.setattr(ssh_servers, "banner_of", lambda _h, port, _t=0.0: next(
        (f"SSH-2.0-{s}_1" for s, p in h.answers.items() if p == port), ""))
    monkeypatch.setattr(key_login, "signs_in", signs_in)
    monkeypatch.setattr(ssh_trust, "fetch_host_key", fetch)
    monkeypatch.setattr(ssh_trust, "connect",
                        lambda _h, user, _s, port=22, **_k: h.did.append(f"login {port}") or h.fresh)

    def switch(target="", user=PERSON, via="cli", mode="private"):
        done = step.SshSwitch(state, h.id, user, SECRET, via=via, audit=lambda: h.audit, chooser=h.chooser,
                              mode=mode).switch(target)
        h.id = done.new_id
        return done

    def use(**kw):
        done = step.use_other(state, h.id, via="cli", audit=lambda: h.audit, **kw)
        h.id = done.new_id
        return done
    h.switch, h.use = switch, use
    h.view = lambda: ssh_servers.overview(state, h.id)
    return h


def test_there_and_back_again_with_the_other_server_as_the_fallback(home):
    old_id = home.id
    done = home.switch()
    assert done.server == DROPBEAR and done.port == NEW and home.id != old_id
    # the old login stays open until the new server proved the framework's key
    assert home.did.index(f"key {NEW} {PERSON}") < home.did.index("old closed")
    view = home.view()
    assert (view.server, view.port, view.tier, view.label) == (DROPBEAR, NEW, "dropbear", "Kitchen")
    assert view.other == OtherServer(OPENSSH, 22, "running", True)
    assert home.audit.tools()[-1] == "board_openssh_kept" and "board_dropbear_installed" in home.audit.tools()
    # the quick way back: nothing on the board, no login of the person, the same device ID as before
    home.did.clear()
    assert home.use().server == OPENSSH and home.id == old_id
    assert home.did == [f"key 22 {PERSON}"]
    view = home.view()
    assert (view.server, view.port, view.other) == (OPENSSH, 22, OtherServer(DROPBEAR, NEW, "running", True))
    assert home.audit.tools()[-1] == "board_openssh_used"
    assert home.use().server == DROPBEAR   # and forth
    assert not any(HOST in str(row) or SECRET in str(row) for row in home.audit.rows)


def test_a_switched_off_server_comes_back_on_its_port(home):
    home.chooser.old = "off"
    home.switch(DROPBEAR)
    assert home.did[-3:-1] == ["off openssh", "new closed"] or "off openssh" in home.did
    assert home.view().other.state == "off"
    with pytest.raises(step.SwitchRefused) as refused:
        home.use()
    assert refused.value.kind == "off"
    home.facts = FACTS.replace("running=openssh", "running=dropbear").replace("dropbear=no", "dropbear=yes").replace(
        "own_dropbear=no", "own_dropbear=yes")
    home.did.clear()
    home.chooser.old = "keep"
    done = home.switch()
    assert (done.server, done.port) == (OPENSSH, 22) and "install openssh 22" in home.did
    assert home.view().other == OtherServer(DROPBEAR, NEW, "running", True)


def test_openssh_is_never_removed_and_dropbear_only_where_its_packages_can_go(home):
    """Regression (failed before in a run on real servers: the question about the old OpenSSH offered to remove the
    Dropbear that had just been set up)."""
    packages = "dropbear_pkg=dropbear\ndropbear_pkg=dropbear-bin\n"
    home.facts += packages
    home.switch(DROPBEAR)
    assert home.chooser.asked[-1][1] == ("keep", "off")
    home.facts = home.facts.replace("running=openssh", "running=dropbear")
    home.switch(OPENSSH)
    assert home.chooser.asked[-1][1] == ("keep", "off", "remove")


@pytest.mark.parametrize("answer", ["off", "remove"])
def test_a_server_that_could_not_be_switched_off_is_still_the_fallback(home, monkeypatch, answer):
    """Regression (failed before in a run on real servers: it was recorded as one the key does not sign in at)."""
    home.off, home.chooser.old = (False, "start"), answer
    home.facts = FACTS.replace("running=openssh", "running=dropbear") + "dropbear_pkg=dropbear\n"
    store = TrustedDevices(home.state)
    store.note_key_tier(home.id, "dropbear")
    monkeypatch.setattr(openssh_switch, "port_beside", lambda _port: NEW)
    home.answers = {DROPBEAR: 22, OPENSSH: NEW}
    monkeypatch.setattr(openssh_switch, "remove_dropbear",
                        lambda *_a: openssh_switch.DropbearRemoval(False, reason="start"))
    home.switch(OPENSSH)
    assert home.view().other == OtherServer(DROPBEAR, 22, "running", True)


def test_every_step_finds_the_programs_of_sbin():
    """Regression (failed before in a run on real servers: a Dropbear session's PATH has no sbin, so the switch to
    OpenSSH found no rc-service there and started sshd without its service, and Alpine's apk was not seen)."""
    from orchestrator.remote.own_account import SBIN_PATH
    for call in (gate.script("openssh-install", "apk", "2222"),
                 gate.script("dropbear-install", "apk", "2222", "dropbear"),
                 gate.script("openssh-off"), gate.script("dropbear-off"), gate.script("dropbear-disable"),
                 gate.script("tier-facts"), gate.script("package-facts")):
        text = str(call)
        assert SBIN_PATH in text and text.index(SBIN_PATH) < text.index("command -v"), text[:80]


@pytest.mark.parametrize("kind, change", [
    ("no_facts", {"facts": FACTS.replace("running=openssh", "running=")}),
    ("same", {"target": OPENSSH}), ("enterprise", {"mode": "enterprise"}),
    ("unavailable", {"facts": FACTS.replace("sudo=password", "sudo=none")}), ("account", {"user": "other"})])
def test_what_cannot_be_switched_is_refused_before_anything_changed(home, kind, change):
    home.facts = change.pop("facts", home.facts)
    with pytest.raises(step.SwitchRefused) as refused:
        home.switch(**change)
    assert refused.value.kind == kind and not [d for d in home.did if d.startswith("install")]
    for lang in ("en", "de"):
        text = refused.value.text(lang)
        assert "boards.sshd" not in text and "{" not in text
    assert home.view().server == OPENSSH and home.view().other is None


@pytest.mark.parametrize("what, reason", [("declined", "declined"), ("install", "lists"), ("answer", "no-answer"),
                                          ("host key", "host-key"), ("sign-in", "sign-in")])
def test_a_switch_that_stops_leaves_the_old_way_in(home, what, reason):
    before = home.view()
    if what == "declined":
        home.chooser.yes = set()
    elif what == "install":
        home.installed = (False, "lists", "")
    elif what == "answer":
        home.answers = {OPENSSH: 22}
    elif what == "host key":
        home.chooser.yes = {"switch"}
    else:
        home.key_works = {22}
    with pytest.raises(ssh_trust.GateUnavailable) as stopped:
        home.switch()
    assert stopped.value.reason == reason and home.view() == before and home.did[-1] == "old closed"
    for lang in ("en", "de"):
        assert "pair." not in in_language(stopped.value, lang)
    assert not [d for d in home.did if d.startswith("off")] and home.chooser.asked == []


def test_only_the_person_switches(home):
    for call in (lambda: home.switch(via="mcp"),
                 lambda: step.use_other(home.state, home.id, via="harness", audit=home.audit)):
        with pytest.raises(Exception) as refused:
            call()
        assert not isinstance(refused.value, (AttributeError, TypeError)) and home.did == []


def test_the_frameworks_own_account_keeps_its_password(home, monkeypatch):
    store = TrustedDevices(home.state)
    rows = store._read(store.path)
    rows[home.id]["user"] = own_pairing.ACCOUNT
    store._write(store.path, rows)
    seen = []
    monkeypatch.setattr(step.SshSwitch, "_own_password", lambda self: "Own-Password-1")
    monkeypatch.setattr(gate, "install_dropbear_board",
                        lambda _run, _line, _bundle, password, **kw: seen.append((password, kw)) or (True, ""))
    home.switch()
    assert seen == [(SECRET, {"own": True, "own_password": "Own-Password-1"})]
    assert f"key {NEW} {own_pairing.ACCOUNT}" in home.did and home.view().user == own_pairing.ACCOUNT
    assert home.view().other == OtherServer(OPENSSH, 22, "running", True)


def test_without_the_accounts_password_in_the_vault_nothing_starts(home, monkeypatch):
    from orchestrator.runtime.device import board_root
    store = TrustedDevices(home.state)
    rows = store._read(store.path)
    rows[home.id]["user"] = own_pairing.ACCOUNT
    store._write(store.path, rows)
    monkeypatch.setattr(board_root, "vault_of", lambda _s: (_ for _ in ()).throw(OSError("shut")))
    with pytest.raises(step.SwitchRefused) as refused:
        home.switch()
    assert refused.value.kind == "password" and not [d for d in home.did if d.startswith("install")]


# --- the fallback ---------------------------------------------------------------------------------------------------

def test_the_fallback_is_only_said_never_used_by_itself(home):
    home.switch()
    home.answers = {OPENSSH: 22}   # Dropbear stopped answering
    error = person_steps.unreachable_error(ConnectionRefusedError("refused"), HOST, NEW, state_dir=home.state,
                                           device_id=home.id, step="test")
    assert error.facts == {"other_server": OPENSSH, "other_port": 22} and home.view().server == DROPBEAR
    text = ssh_servers.ai_next(home.state, home.id)
    assert "OpenSSH" in text and "Only the person decides" in text and HOST not in text
    assert ssh_servers.ai_facts(home.state, home.id) == {"ssh_server": DROPBEAR, "other_ssh_server": "running"}


@pytest.mark.parametrize("why", ["silent", "another key", "no key line", "off", "enterprise"])
def test_no_fallback_that_the_framework_could_not_use(home, why):
    import paramiko
    home.switch()
    home.use()   # OpenSSH in use, Dropbear is the other one
    mode = "enterprise" if why == "enterprise" else "private"
    if why == "silent":
        home.answers = {OPENSSH: 22}
    elif why == "another key":
        home.keys[NEW] = paramiko.ECDSAKey.generate()
    elif why in ("off", "no key line"):
        row = OtherServer(DROPBEAR, NEW, "off" if why == "off" else "running", False)
        TrustedDevices(home.state).note_ssh_server(home.id, row.as_dict())
    assert ssh_servers.fallback(home.state, home.id, mode) is None
    said = ssh_servers.ai_next(home.state, home.id)
    assert "Enterprise mode refuses Dropbear" in said if why == "enterprise" else said == ""
    if why == "enterprise":
        with pytest.raises(step.SwitchRefused) as refused:
            home.use(mode=mode)
        assert refused.value.kind == "enterprise"
    if why == "another key":   # and using it is refused as well
        with pytest.raises(step.SwitchRefused) as refused:
            home.use()
        assert refused.value.kind == "no_answer" and home.view().server == OPENSSH


def test_damaged_rows_count_as_no_other_server():
    good = OtherServer(DROPBEAR, 22, "off").as_dict()
    assert OtherServer.of(good) == OtherServer(DROPBEAR, 22, "off")
    for bad in (None, [], {**good, "server": "telnet"}, {**good, "port": True}, {**good, "port": 70000},
                {**good, "state": "x"}):
        assert OtherServer.of(bad) is None
    assert OtherServer.of({**good, "signs_in": 1}) == OtherServer(DROPBEAR, 22, "off", False)


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_records_read_well_in_both_languages(home, lang):
    assert ui_text("boards.sshd.other_unknown", lang) in ssh_servers.lines(home.view(), lang)
    for state, signs_in in (("running", True), ("running", False), ("off", False), ("removed", False)):
        TrustedDevices(home.state).note_ssh_server(home.id, OtherServer(DROPBEAR, NEW, state, signs_in).as_dict())
        text = "\n".join(ssh_servers.lines(home.view(), lang))
        assert "Dropbear" in text and "boards.sshd" not in text and "{" not in text


# --- the command line ------------------------------------------------------------------------------------------------

@pytest.fixture
def llmcf(home, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli
    home.terminal = True
    monkeypatch.setattr(cli, "_state_dir", lambda ctx: home.state)
    monkeypatch.setattr(cli, "_device_audit", lambda ctx, state_dir: home.audit)
    monkeypatch.setattr(cli, "_interactive", lambda: home.terminal)

    def call(*args, **kwargs):
        done = CliRunner().invoke(cli.cli, ["device", "ssh", *args], **kwargs)
        home.id = TrustedDevices(home.state).list()[0].device_id
        return SimpleNamespace(code=done.exit_code, text=" ".join(done.output.split()))
    return call


def test_the_cli_shows_switches_and_changes_back(home, llmcf):
    assert "OpenSSH on port 22" in llmcf("show", "Kitchen").text
    done = llmcf("switch", "Kitchen", "--user", PERSON, input=f"{SECRET}\nn\n")
    assert done.code == 1 and home.view().server == OPENSSH and SECRET not in done.text   # no to the plan
    done = llmcf("switch", "Kitchen", input=f"{PERSON}\n{SECRET}\ny\ny\n1\n")
    assert done.code == 0, done.text
    assert "1. Keep OpenSSH running on port 22" in done.text and home.view().server == DROPBEAR
    assert "your fallback" in llmcf("show", "Kitchen").text
    assert llmcf("use", home.id).code == 0 and home.view().server == OPENSSH


def test_the_cli_says_why_nothing_was_done(home, llmcf):
    assert "not in your list" in llmcf("show", "Cellar").text
    done = llmcf("use", "Kitchen")
    assert done.code == 1 and "no second SSH server" in done.text
    done = llmcf("switch", "Kitchen", "--to", "openssh", "--user", PERSON, input=f"{SECRET}\n")
    assert done.code == 1 and "uses OpenSSH on this board already" in done.text
    home.terminal = False
    done = llmcf("switch", "Kitchen", "--user", PERSON)
    assert done.code == 1 and "at a terminal" in done.text and home.view().server == OPENSSH


@pytest.mark.parametrize("terminal", [True, False])
def test_the_cli_offers_the_fallback_after_a_failed_contact(home, llmcf, monkeypatch, capsys, terminal):
    import click
    from orchestrator import cli
    home.switch()
    home.answers = {OPENSSH: 22}
    home.terminal = terminal
    monkeypatch.setattr(click, "confirm", lambda *_a, **_k: True)
    error = person_steps.unreachable_error(ConnectionRefusedError("refused"), HOST, NEW, state_dir=home.state,
                                           device_id=home.id, step="test")
    ctx: Any = SimpleNamespace(framework_manager=None)
    with pytest.raises(SystemExit):
        cli._open_failed(ctx, error, HOST, NEW, home.id)
    text = " ".join(capsys.readouterr().out.split())
    assert "OpenSSH" in text and "22" in text
    left = TrustedDevices(home.state).list()[0].port
    assert left == (22 if terminal else NEW)
    assert ("device ssh use" in text) is not terminal


# --- the Boards window -----------------------------------------------------------------------------------------------

@pytest.fixture
def window(home, qapp, monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui import boards_window, key_tier_ask
    from orchestrator.utils import localization
    from tests.test_boards_window import Boxes, wait
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(home.state)), secrets_manager=None,
                                tool_registry=SimpleNamespace(audit=home.audit))
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    dialog = boards_window.BoardsWindow(framework, lang="de")
    dialog.reload()
    dialog.select(home.id)
    home.boxes, home.dialogs = Boxes(monkeypatch, answer="yes"), []

    def pick(action):
        from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit

        def fill(form):
            home.dialogs.append(" ".join(w.text() for w in form.findChildren(QLabel)))
            box = form.findChild(QComboBox, "cmb_boards_sshd_action")
            if box is not None:
                home.actions = [box.itemData(i) for i in range(box.count())]
                if action is None:
                    return False
                box.setCurrentIndex(box.findData(action))
                return True
            choice = form.findChild(QComboBox, "cmb_choose_one")
            if choice is not None:
                home.choices = [choice.itemText(i) for i in range(choice.count())]
                choice.setCurrentIndex(1)
                return True
            for name, value in (("user", PERSON), ("secret", SECRET)):
                form.findChild(QLineEdit, f"txt_boards_accounts_{name}").setText(value)
            return True
        monkeypatch.setattr(boards_window, "_exec", fill)
        monkeypatch.setattr(key_tier_ask, "_exec", fill)
        dialog.buttons["btn_boards_ssh_server"].click()
        wait(qapp, dialog)
        home.id = TrustedDevices(home.state).list()[0].device_id
        dialog.select(home.id)
    yield SimpleNamespace(pick=pick, dialog=dialog)
    dialog.deleteLater()
    qapp.processEvents()


def test_the_window_switches_in_german_and_changes_back(home, window):
    window.pick(None)
    assert home.actions == [DROPBEAR] and "OpenSSH auf Port 22" in home.dialogs[-1] and home.did == []
    window.pick(DROPBEAR)
    assert home.view().server == DROPBEAR and home.view().other.state == "off", "the second choice: switched off"
    assert "OpenSSH" in home.choices[0] and "weiter" in home.choices[0]
    TrustedDevices(home.state).note_ssh_server(home.id, OtherServer(OPENSSH, 22, "running", True).as_dict())
    window.pick("use")
    assert home.actions == [OPENSSH, "use"] and home.view().server == OPENSSH
    assert "pair." not in " ".join(home.dialogs) and "boards." not in " ".join(home.dialogs)


def test_the_window_asks_before_it_uses_the_fallback(home, window, qapp):
    from tests.test_boards_window import wait
    home.switch()
    home.answers = {OPENSSH: 22}
    error = person_steps.unreachable_error(ConnectionRefusedError("refused"), HOST, NEW, state_dir=home.state,
                                           device_id=home.id, step="test")
    home.boxes.answer = "no"
    window.dialog._offer_other_server(error, home.id)
    qapp.processEvents()
    wait(qapp, window.dialog)
    assert home.view().server == DROPBEAR and home.boxes.asked[-1].default_is_no
    assert "OpenSSH" in home.boxes.asked[-1].text
    home.boxes.answer = "yes"
    window.dialog._offer_other_server(error, home.id)
    qapp.processEvents()
    wait(qapp, window.dialog)
    assert TrustedDevices(home.state).list()[0].port == 22


def test_the_window_says_why_nothing_was_done(home, window):
    home.facts = "sudo=password\n"
    window.pick(DROPBEAR)
    assert "nichts geändert" in home.boxes.asked[-1].text and home.view().server == OPENSSH
