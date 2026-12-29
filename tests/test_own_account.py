"""llmcf's own sign-in account on a board, `llmcf-deploy` (decision rounds 163 and 164): the root step that makes it,
its password in the vault, the root window and the order of the steps at pairing.

The board is a temporary folder with stand-ins for the programs that change a computer (useradd, sshd, sudo ...); the
scripts themselves run in the real sh. That sudo ends the window at its deadline and that sshd refuses the password was
checked by hand against real programs, since both need root and change the computer."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import pytest

from orchestrator.Core import board_passwords as bp
from orchestrator.remote import gate, key_tiers, own_account
from orchestrator.remote.transport import Result
from orchestrator.runtime.device import board_ops, own_sign_in
from tests.file_modes import MODE_755

POSIX = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None, reason="runs the board's sh scripts")
KEYGEN = pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="needs ssh-keygen for the self-test")
PUBLIC = "ssh-ed25519 " + "AAAAC3NzaC1lZDI1NTE5AAAAI" + "B" * 43 + " llm-framework"
OTHERS_KEY = "ssh-ed25519 " + "AAAAC3NzaC1lZDI1NTE5AAAAI" + "C" * 43 + " another-framework"
PERSON_KEY = "ssh-ed25519 " + "AAAAC3NzaC1lZDI1NTE5AAAAI" + "D" * 43 + " the-person"
DEVICE = "0123456789abcdef"
OWN = own_account.ACCOUNT


def _signer():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from orchestrator.Core.community_pack import BoardSigner
    return BoardSigner(Ed25519PrivateKey.generate())


class Board:
    """The stand-in board: `run` as the person's login, its files below one folder, what it was asked in `log`."""

    def __init__(self, base: Path, passwd: str = ""):
        self.home, etc = base / "home", base / "etc"
        (self.home / ".ssh").mkdir(parents=True)
        self.keys = self.home / ".ssh" / "authorized_keys"
        self.keys.write_text(f"{PERSON_KEY}\n{PUBLIC}\n", encoding="utf-8")
        (etc / "ssh").mkdir(parents=True)
        self.config = etc / "ssh" / "sshd_config"
        self.config.write_text("PasswordAuthentication yes\n", encoding="utf-8")
        self.passwd = etc / "passwd"
        self.passwd.write_text("radxa:x:1000:1000::/home/radxa:/bin/sh\n" + passwd, encoding="utf-8")
        self.sudoers = etc / "sudoers.d"
        self.sudoers.mkdir()
        self.own_home, self.models = base / "var" / "deploy", base / "var" / "models"
        self.set_password, self.log = base / "password", base / "sudo.log"
        self.log.touch()
        lib = base / "libexec"
        self.paths = gate.BoardPaths(
            libexec=str(lib), gate=str(lib / "llmcf-gate"), root_helper=str(lib / "llmcf-root"),
            keys_dir=str(etc / "ssh" / "llmcf_keys"), signers_dir=str(etc / "llmcf"),
            signers=str(etc / "llmcf" / "allowed_signers"),
            sshd_config=str(self.config), sudoers_dir=str(self.sudoers), root_uid=os.getuid(),
            root_window=str(self.sudoers / "llmcf-0-root-window"), bundle_dropin=str(self.sudoers / "llmcf-install"),
            own_home=str(self.own_home), own_models=str(self.models), passwd=str(self.passwd),
            person=str(etc / "llmcf" / "person"))
        self.bin = base / "bin"
        self.bin.mkdir()
        self.tmp = base / "tmp"
        self.tmp.mkdir()
        install = shutil.which("install") or "/usr/bin/install"
        akf = gate.key_files(self.paths.keys_dir, own=True)
        self.stub("sudo", f'echo "$*" >> "{self.log}"; while [ $# -gt 0 ]; do case $1 in -n|-S) shift ;; -p) shift 2 '
                          ';; *) break ;; esac; done; exec "$@"')
        self.stub("install", 'a=""; while [ $# -gt 0 ]; do case $1 in -o|-g) shift 2 ;; *) a="$a $1"; shift ;; esac; '
                             f'done; exec {install} $a')
        self.stub("sshd", f'case $1 in -T) grep -qF "AuthorizedKeysFile {akf}" "$3" && '
                          f'echo "authorizedkeysfile {akf}" ;; esac; exit 0')
        self.stub("systemctl", f'echo "systemctl $*" >> "{self.log}"')
        self.stub("visudo", "exit 0")
        self.stub("chown", "exit 0")
        self.stub("pkill", "exit 1")
        self.stub("useradd", 'while [ $# -gt 1 ]; do case $1 in -d) h=$2; shift 2 ;; -c) c=$2; shift 2 ;; -s|-p) '
                             f'shift 2 ;; *) shift ;; esac; done; echo "$1:x:990:990:$c:$h:/bin/sh" >> "{self.passwd}"')
        self.stub("userdel", f'grep -v "^$1:" "{self.passwd}" > "{self.passwd}.n"; '
                             f'mv "{self.passwd}.n" "{self.passwd}"')
        self.stub("chpasswd", f'cat > "{self.set_password}"')
        self.groups("")

    def groups(self, more: str) -> None:
        self.stub("id", f'case $1 in -un) echo radxa ;; -u) echo 1000 ;; -nG) echo "$2 {more}" ;; '
                        f'*) grep -q "^$1:" "{self.passwd}" ;; esac')

    def stub(self, name: str, body: str) -> None:
        (self.bin / name).write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        (self.bin / name).chmod(MODE_755)

    def run(self, script, stdin=None):
        env = {"PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}", "HOME": str(self.home),
               "TMPDIR": str(self.tmp)}
        done = subprocess.run(["sh", "-c", str(script)], input=b"".join(stdin or []), env=env, capture_output=True,
                              timeout=120)
        return Result(done.returncode, done.stdout.decode(), done.stderr.decode())

    def has_account(self) -> bool:
        return f"\n{OWN}:" in self.passwd.read_text(encoding="utf-8")

    def install(self, bundle, **kw):
        call: Dict[str, Any] = {"paths": self.paths, "own": True, "own_password": "Chosen-Password-1", **kw}
        return gate.install_root_board(self.run, PUBLIC, bundle, "admin", **call)[:2]


@pytest.fixture
def bundle():
    return board_ops.bundle(_signer())


@POSIX
@KEYGEN
def test_the_root_step_makes_the_account_and_leaves_the_persons_alone(tmp_path, bundle):
    board = Board(tmp_path)
    before = board.keys.read_text()
    for _ in range(2):   # again on a board that has it: the same result, one account, one block
        assert board.install(bundle) == (True, "")
    text = board.config.read_text()
    assert text.count(f"Match User {OWN}") == 1 and "Match User radxa" not in text
    block = text.split(f"Match User {OWN}\n")[1]
    assert "PasswordAuthentication no" in block and "KbdInteractiveAuthentication no" in block
    assert board.passwd.read_text().count(f"\n{OWN}:") == 1
    assert (Path(board.paths.keys_dir) / OWN).read_text().strip() == gate.root_key_line(PUBLIC, board.paths.gate)
    assert not (Path(board.paths.keys_dir) / "radxa").exists() and board.keys.read_text() == before
    assert board.set_password.read_text() == f"{OWN}:Chosen-Password-1\n"
    assert all((board.own_home / folder).is_dir() for folder in own_account.WORK_DIRS)
    assert (board.own_home / "models").resolve() == board.models.resolve()
    assert (board.sudoers / f"llmcf-{OWN}").read_text() == board_ops.own_sudoers_text()
    assert Path(board.paths.person).read_text() == "radxa\n", "root wrote whose board it is"
    assert "Chosen-Password-1" not in board.log.read_text(), "a password never stands on a command line"
    assert list(board.tmp.iterdir()) == [], "nothing of the step stays on the board"


@POSIX
@KEYGEN
@pytest.mark.parametrize("case, reason", [
    ("foreign", "own-foreign"), ("others-key", "own-other-key"), ("group", "own-groups"),
    ("password", "own-password"), ("no-password", "own-password"), ("sudoers", "sudoers")])
def test_the_root_step_takes_back_what_it_made_when_it_refuses(tmp_path, bundle, case, reason):
    board = Board(tmp_path, f"{OWN}:x:991:991:somebody:/home/x:/bin/sh\n" if case == "foreign" else "")
    more = {}
    if case == "others-key":
        Path(board.paths.keys_dir).mkdir()
        (Path(board.paths.keys_dir) / OWN).write_text(OTHERS_KEY + "\n", encoding="utf-8")
    elif case == "group":
        board.groups("docker")
    elif case == "password":
        board.stub("chpasswd", "cat >/dev/null; exit 1")
    elif case == "no-password":
        more = {"own_password": ""}
    elif case == "sudoers":
        board.stub("visudo", "exit 1")
    before = board.config.read_text(), board.passwd.read_text()
    assert board.install(bundle, **more) == (False, reason)
    assert (board.config.read_text(), board.passwd.read_text()) == before
    assert not board.own_home.exists() and list(board.sudoers.iterdir()) == []
    assert reason in gate.SETUP_REASONS


@POSIX
@KEYGEN
def test_another_frameworks_key_is_replaced_only_after_a_yes(tmp_path, bundle):
    board = Board(tmp_path)
    assert board.install(bundle) == (True, "")
    key_file = Path(board.paths.keys_dir) / OWN
    key_file.write_text(OTHERS_KEY + "\n", encoding="utf-8")
    assert board.install(bundle) == (False, "own-other-key")
    assert key_file.read_text() == OTHERS_KEY + "\n" and board.has_account()
    assert board.install(bundle, replace=True) == (True, "")
    assert key_file.read_text().strip() == gate.root_key_line(PUBLIC, board.paths.gate)


@POSIX
@KEYGEN
def test_finish_ends_the_way_in_through_the_person_and_remove_leaves_no_trace(tmp_path, bundle):
    board = Board(tmp_path)
    assert board.install(bundle) == (True, "")
    Path(board.paths.root_window).write_text("a window left open\n", encoding="utf-8")
    (board.sudoers / "llmcf-radxa").write_text("radxa ALL=(root) NOPASSWD: x\n", encoding="utf-8")
    assert gate.finish_own_account(board.run, PUBLIC, "admin", paths=board.paths) == (True, "")
    assert board.keys.read_text() == PERSON_KEY + "\n", "the person's own key stays"
    assert not (board.sudoers / "llmcf-radxa").exists()
    (board.models / "m.gguf").write_text("model", encoding="utf-8")
    assert gate.remove_own_account(board.run, "admin", paths=board.paths) == (True, "")
    assert not Path(board.paths.person).exists()
    assert not board.has_account() and not board.own_home.exists() and list(board.sudoers.iterdir()) == []
    assert OWN not in board.config.read_text() and not (Path(board.paths.keys_dir) / OWN).exists()
    assert (board.models / "m.gguf").exists(), "models are never removed with the account"


def test_a_password_that_would_break_the_steps_input_is_refused(bundle):
    with pytest.raises(gate.GateRefused):
        gate.install_root_board(lambda *_a, **_k: None, PUBLIC, bundle, "admin", own=True, own_password="a\nb")


def test_the_steps_fit_dropbears_command_line_through_stdin(bundle):
    sent = []

    def run(script, stdin=None):
        sent.append((str(script), b"".join(stdin or [])))
        return Result(0, "dropbear-board=installed\n", "")
    assert gate.install_dropbear_board(run, PUBLIC, bundle, "admin", own=True, own_password="new") == (True, "")
    script, stdin = sent[0]
    size = int(script.split("count=")[1].split(" ")[0])
    assert len(script) < 200 and stdin[size:].startswith(b"admin\nnew\n#!/bin/sh")


# --- the root helper: the window and the password -----------------------------------------------------------------

class Helper:
    def __init__(self, base: Path, date: str = "exit 1"):
        self.base, self.window = base, base / "llmcf-0-root-window"
        self.bin = base / "bin"
        self.bin.mkdir()
        self.passwd = base / "passwd"
        self.passwd.write_text(f"{OWN}:x:990:990:c:/var/x:/bin/sh\nradxa:x:1000:1000::/home/radxa:/bin/sh\n")
        for name, body in (("visudo", "exit 0"), ("chpasswd", f'cat > "{base}/set"')):
            (self.bin / name).write_text("#!/bin/sh\n" + body + "\n")
            (self.bin / name).chmod(MODE_755)
        text = board_ops.render_root_helper(passwd=str(self.passwd), systemctl="true", window=str(self.window))
        # the helper sets its own PATH and asks the computer whether systemd runs: both the test's here
        text = text.replace("PATH=/usr/sbin:", f"PATH={self.bin}:/usr/sbin:")
        self.path = base / "llmcf-root"
        self.path.write_text(text.replace("/run/systemd/system", str(base / "no-systemd")))

    def __call__(self, *args, user=OWN, stdin=""):
        return subprocess.run(["sh", str(self.path), *args], env={"PATH": os.environ["PATH"], "SUDO_USER": user},
                              input=stdin, capture_output=True, text=True, timeout=30)


@POSIX
def test_the_window_has_a_deadline_on_every_rule(tmp_path):
    helper = Helper(tmp_path)
    assert helper("open-root", "60").stdout == "root-window=open by=sudo\n"
    whole, exact = helper.window.read_text().splitlines()
    until = rf"{OWN} ALL=\(root\) NOTAFTER=\d{{14}}Z "
    assert re.fullmatch(until + "PASSWD: ALL", whole)
    # without the password again: only the fixed actions of llmcf's two root programs
    assert re.match(until + "NOPASSWD: ", exact)
    for command in exact.split("NOPASSWD: ")[1].split(", "):
        assert re.fullmatch(r"/usr/local/libexec/llmcf/(llmcf-root|llmcf-install) [a-z][a-z_-]*( \*)?", command)
    assert "open-root" not in exact and "set-password" not in exact
    assert helper("close-root").stdout == "root-window=closed\n" and not helper.window.exists()
    assert helper("close-root").returncode == 0, "closing a closed window is no error"


@POSIX
def test_no_window_without_a_deadline(tmp_path):
    helper = Helper(tmp_path)
    (helper.bin / "visudo").write_text("#!/bin/sh\nexit 1\n")   # a sudo that does not know NOTAFTER, and no systemd
    assert helper("open-root", "60").stdout == "root-window=unavailable reason=no-deadline\n"
    assert not helper.window.exists() and not Path(f"{helper.window}.new").exists()


@POSIX
@pytest.mark.parametrize("args, user", [
    (("open-root",), OWN), (("open-root", "0"), OWN), (("open-root", "241"), OWN), (("open-root", "6;id"), OWN),
    (("open-root", "60"), "radxa"), (("set-password",), "radxa"), (("close-root", "x"), OWN)])
def test_the_helper_refuses_everything_else(tmp_path, args, user):
    helper = Helper(tmp_path)
    done = helper(*args, user=user, stdin="new\n")
    assert done.returncode == 126 and not helper.window.exists() and not (tmp_path / "set").exists()


@POSIX
def test_the_helper_sets_the_password_from_stdin(tmp_path):
    helper = Helper(tmp_path)
    assert helper("set-password", stdin="New-Password-1\n").stdout == "own-password=set\n"
    assert (tmp_path / "set").read_text() == f"{OWN}:New-Password-1\n"
    assert helper("set-password").returncode == 126


def test_the_accounts_rules_ask_for_the_password_where_root_opens():
    text = board_ops.own_sudoers_text()
    ask, free = (next(line for line in text.splitlines() if word in line) for word in (") PASSWD:", "NOPASSWD:"))
    assert "open-root" in ask and "set-password" in ask and "open-root" not in free and "install-unit" not in text
    assert "llmcf-install apply" not in text and "harness-start" not in text and "engine-remove" not in text
    assert text.splitlines()[-1] == f"{OWN} ALL=(llmcf-engine) NOPASSWD: /usr/local/libexec/llmcf/llmcf-run"
    assert "timestamp_timeout=0" in text and ": ALL" not in text
    # sudo takes the last rule that matches: the window's file is read before the exact rules, or it could not be closed
    names = [Path(gate.ROOT_WINDOW).name, gate.sudoers_name(OWN), Path(gate.BUNDLE_DROPIN).name]
    assert min(names) == names[0]


# --- the vault and the board --------------------------------------------------------------------------------------

class Vault:
    def __init__(self, refuse: bool = False):
        self.kept, self.refuse = {}, refuse

    def set_secret(self, name, value):
        if not self.refuse:
            self.kept[name] = value
        return not self.refuse

    def get_secret(self, name):
        return self.kept.get(name)

    def list_secrets(self):
        return list(self.kept)

    def delete_secret(self, name):
        return self.kept.pop(name, None) is not None


class Answers:
    """The board's side of the password operations: its password, whether the window is open, what was asked."""

    def __init__(self, password, window="open by=sudo"):
        self.password, self.window, self.asked, self.lost = password, window, [], False

    def __call__(self, script, stdin=None):
        self.asked.append(script.verb)
        lines = b"".join(stdin or []).decode().splitlines()
        assert not any(line and line in str(script) for line in lines), "a password never stands in a command"
        if self.lost:
            raise OSError("the connection is gone")
        right = bool(lines) and lines[0] == self.password
        if script.verb == "own-password-check":
            out = "own-password=" + ("right" if right else "wrong")
        elif script.verb == "own-password-set":
            if right:
                self.password = lines[1]
            out = "own-password=" + ("set" if right else "refused")
        elif script.verb == "root-window-open":
            out = "root-window=" + (self.window if right else "unavailable reason=password")
        else:
            out = "root-window=closed"
        return Result(0, out + "\n", "")


def test_new_passwords_are_random_and_fit_the_rule():
    made = {bp.new_password() for _ in range(50)}
    assert len(made) == 50 and all(bp.check_password(p) == p and len(p) == 27 for p in made)
    for bad in ("short", "with a space in it", "umlaut-ä-in-it-x", "line\nbreak-in-it", "x" * 129):
        with pytest.raises(bp.PasswordRefused) as refused:
            bp.check_password(bad)
        assert bad not in str(refused.value)


def test_a_change_waits_for_the_board_and_keeps_the_old_password_until_then():
    vault, board = Vault(), Answers("Old-Password-1")
    with pytest.raises(bp.RootWindowClosed):
        bp.begin_change(vault, DEVICE)
    bp.store(vault, DEVICE, "Old-Password-1")
    assert bp.apply_change(board, vault, DEVICE) is False and board.asked == []
    new = bp.begin_change(vault, DEVICE)
    assert bp.read(vault, DEVICE) == "Old-Password-1" and bp.change_waits(vault, DEVICE)
    assert bp.apply_change(board, vault, DEVICE) is True
    assert board.password == new == bp.read(vault, DEVICE) and not bp.change_waits(vault, DEVICE)


def test_a_change_that_broke_off_is_finished_and_a_refused_one_loses_nothing():
    vault, board = Vault(), Answers("New-Password-1")   # the board took it, the connection ended before the vault
    bp.store(vault, DEVICE, "Old-Password-1")
    bp.begin_change(vault, DEVICE, "New-Password-1")
    assert bp.apply_change(board, vault, DEVICE) is True and "own-password-set" not in board.asked
    bp.begin_change(vault, DEVICE, "Next-Password-1")
    assert bp.apply_change(Answers("Something-Else-1"), vault, DEVICE) is False
    assert bp.read(vault, DEVICE) == "New-Password-1" and bp.change_waits(vault, DEVICE)
    bp.forget(vault, DEVICE)
    assert vault.kept == {}


def test_the_window_closes_also_after_an_error_and_a_lost_connection():
    vault, board = Vault(), Answers("Old-Password-1")
    with pytest.raises(bp.RootWindowClosed) as none:
        bp.RootWindow(board, vault, DEVICE).__enter__()
    assert none.value.reason == "no-password" and board.asked == []
    bp.store(vault, DEVICE, "Old-Password-1")
    with pytest.raises(KeyError):
        with bp.RootWindow(board, vault, DEVICE) as window:
            assert window.password == "Old-Password-1" and not window.closed
            raise KeyError("the deploy broke")
    assert window.closed and window.password == "" and board.asked[-1] == "root-window-close"
    with bp.RootWindow(board, vault, DEVICE) as window:
        board.lost = True
    assert not window.closed, "the board's deadline ends it; the block's result stands"
    with pytest.raises(bp.RootWindowClosed) as closed:
        with bp.RootWindow(Answers("Old-Password-1", "unavailable reason=no-deadline"), vault, DEVICE):
            pytest.fail("the block ran without root")
    assert closed.value.reason == "no-deadline"


class Client:
    """The framework's session as llmcf's own account: what the board answers to a gate call."""

    def __init__(self, out):
        self.out, self.closed = out, False

    def close(self):
        self.closed = True


@pytest.mark.parametrize("answers, right, tries", [
    (["restricted=yes gate=1"], True, 1), ([None, None, "restricted=yes gate=1"], True, 3),
    (["restricted=no"], False, 5), ([None], False, 5), ([OSError()], False, 5)])
def test_the_first_sign_in_counts_only_when_the_gate_answers(monkeypatch, tmp_path, answers, right, tries):
    """Regression: the status went out as a plain script, which a key held to the gate refuses, so a sign-in that
    worked counted as failed and the account was taken back (found with a real sshd)."""
    clients, waited = [], []

    def connect(host, user, state_dir, port=22, password=None):
        assert user == OWN and password is None
        answer = answers[min(len(clients), len(answers) - 1)]
        clients.append(Client(answer))
        if answer is None:
            raise ConnectionRefusedError("sshd reads its configuration again")
        return clients[-1]

    def run(self, script, **_kw):
        assert str(script).startswith("llmcf-gate status"), "only a gate call runs for this key"
        if isinstance(self.client.out, OSError):
            raise self.client.out
        return Result(0, self.client.out + "\n", "")
    monkeypatch.setattr(own_sign_in.ssh_trust, "connect", connect)
    monkeypatch.setattr(own_sign_in.ParamikoTransport, "__init__", lambda self, client: setattr(self, "client", client))
    monkeypatch.setattr(own_sign_in.ParamikoTransport, "run", run)
    assert own_sign_in.signs_in("192.0.2.7", 22, tmp_path, waited.append) is right
    assert len(clients) == tries and len(waited) == tries - 1
    assert all(c.closed for c in clients if c.out is not None)


# --- the order at pairing ----------------------------------------------------------------------------------------

@pytest.fixture
def steps(monkeypatch, tmp_path, bundle):
    """set_up with the board's steps replaced by their answers; `did` is their order."""
    did: List[str] = []
    answers: Dict[str, Any] = {"make": (True, ""), "finish": (True, ""), "remove": (True, ""), "signs_in": True}

    def make(_run, _line, _bundle, _password, **kw):
        assert kw["own"] and len(kw["own_password"]) == 27
        did.append("make")
        ok, reason = answers["make"]
        return ok, reason, "none"

    monkeypatch.setattr(gate, "install_root_board", make)
    monkeypatch.setattr(gate, "install_dropbear_board", lambda *a, **k: make(*a, **k)[:2])
    monkeypatch.setattr(gate, "finish_own_account", lambda *_a, **_k: did.append("finish") or answers["finish"])
    monkeypatch.setattr(gate, "remove_own_account", lambda *_a, **_k: did.append("remove") or answers["remove"])
    monkeypatch.setattr(own_sign_in, "signs_in", lambda *_a: did.append("sign-in") or answers["signs_in"])

    def go(vault, tier=key_tiers.TIER_ROOT):
        return own_sign_in.set_up(lambda *_a, **_k: None, bundle, vault, tier=tier, host="192.0.2.7", port=22, state_dir=tmp_path,
                                  device_id=DEVICE, password="admin")
    return go, did, answers


def test_the_persons_way_in_ends_only_after_the_first_sign_in(steps):
    go, did, _answers = steps
    vault = Vault()
    made = go(vault)
    assert did == ["make", "sign-in", "finish", "sign-in"], "finishing reloads sshd: on only once it answers again"
    assert made.user == OWN and bp.read(vault, DEVICE) == made.password and not made.password_signs_in
    assert made.password not in repr(made)
    assert go(Vault(), key_tiers.TIER_DROPBEAR).password_signs_in, "Dropbear has no switch per account"


@pytest.mark.parametrize("change, reason, order", [
    ({"make": (False, "own-foreign")}, "own-foreign", ["make"]),
    ({"make": (False, "gated")}, "own-gated", ["make"]),
    ({"signs_in": False}, "own-login", ["make", "sign-in", "remove"]),
    ({"signs_in": False, "remove": (False, "sudo")}, "own-keep", ["make", "sign-in", "remove"])])
def test_a_failed_step_keeps_the_persons_account_in_use(steps, change, reason, order):
    go, did, answers = steps
    answers.update(change)
    vault = Vault()
    with pytest.raises(own_sign_in.SetUpFailed) as failed:
        go(vault)
    assert failed.value.reason == reason and did == order and str(failed.value) == gate.SETUP_REASONS[reason]
    assert (vault.kept == {}) is (reason != "own-keep"), "an account that stays keeps its password known"


def test_a_vault_that_keeps_nothing_takes_the_account_back(steps):
    go, did, _answers = steps
    with pytest.raises(own_sign_in.SetUpFailed) as failed:
        go(Vault(refuse=True))
    assert failed.value.reason == "own-vault" and did == ["make", "remove"]


def test_a_tier_without_root_has_no_such_account(steps):
    go, did, _answers = steps
    with pytest.raises(own_sign_in.SetUpFailed) as failed:
        go(Vault(), key_tiers.TIER_HOME)
    assert failed.value.reason == "own-tier" and did == []
