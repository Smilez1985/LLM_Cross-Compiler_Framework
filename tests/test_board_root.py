"""Root for the steps of a board where the framework signs in as `llmcf-deploy` (runtime/device/board_root.py), and
the check whether sudo runs a command without a password (remote/gate.py sudo_free_sh)."""

import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from orchestrator.Core import board_passwords as bp
from orchestrator.remote import gate, own_account
from orchestrator.remote.trust import device_id_for
from orchestrator.runtime.bundle import gate_ops, readiness
from orchestrator.runtime.device import board_root
from orchestrator.runtime.device.remote import RemoteError
from tests.file_modes import MODE_755
from tests.test_own_account import Answers, Vault

OWN = own_account.ACCOUNT
POSIX = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None, reason="runs the board's sh scripts")
FINGERPRINT = "SHA256:" + "A" * 43


class Session:
    """A board session as remote/session.py gives it: who signs in, the board's key, `run`."""

    def __init__(self, state_dir, user=OWN, password="Old-Password-1", **answers):
        self.user, self.state_dir, self.fingerprint = user, state_dir, FINGERPRINT
        self.root_window, self.board = None, Answers(password, **answers)
        self.run = self.board


class FolderVault(Vault):
    def initialize(self):
        return True


class Framework:
    def __init__(self, vault):
        self.secrets_manager = vault


@pytest.fixture
def framework(tmp_path):
    made = Framework(Vault())
    bp.store(made.secrets_manager, device_id_for(FINGERPRINT), "Old-Password-1")
    board_root.use_vault_of(made, tmp_path)
    return made


def test_the_persons_account_needs_no_window(tmp_path):
    session = Session(tmp_path, user="radxa")
    with board_root.root_on(session) as password:
        assert password == ""
    assert session.board.asked == []


def test_only_the_outermost_block_opens_and_closes(tmp_path, framework):
    session = Session(tmp_path)
    with board_root.root_on(SimpleNamespace(session=session, run=session.run)) as password:
        with board_root.root_on(session) as inner:
            assert inner == password == "Old-Password-1"
        assert session.board.asked == ["root-window-open"]
    assert session.board.asked == ["root-window-open", "root-window-close"] and session.root_window is None


def test_an_error_inside_closes_the_window_and_stays_the_error(tmp_path, framework):
    session = Session(tmp_path)
    with pytest.raises(KeyError):
        with board_root.root_on(session):
            raise KeyError("the deploy broke")
    assert session.board.asked[-1] == "root-window-close" and session.root_window is None


def test_a_window_that_does_not_open_stops_before_the_first_step(tmp_path, framework):
    session = Session(tmp_path, password="Another-Password-1")
    ran = []
    with pytest.raises(RemoteError, match="Nothing was changed") as refused:
        with board_root.root_on(session):
            ran.append(1)
    assert ran == [] and session.root_window is None and "Password-1" not in str(refused.value)
    bp.forget(framework.secrets_manager, device_id_for(FINGERPRINT))
    with pytest.raises(RemoteError, match="Nothing was changed"):
        with board_root.root_on(session):
            ran.append(1)
    assert ran == []


def test_without_a_framework_the_vault_of_the_state_folder_opens_it(tmp_path, monkeypatch):
    from orchestrator.store_service import vault_switch
    vault, asked = FolderVault(), []
    bp.store(vault, device_id_for(FINGERPRINT), "Old-Password-1")
    monkeypatch.setattr(vault_switch, "framework_vault", lambda owner, **kw: asked.append(owner) or vault)
    with board_root.root_on(Session(tmp_path)) as password:
        assert password == "Old-Password-1"
    assert asked == [tmp_path]


# --- whether sudo runs a command without a password -----------------------------------------------------------------

def _entry(commands, runas="root", free=True):
    return (f"\nSudoers entry: /etc/sudoers.d/x\n    RunAsUsers: {runas}\n"
            + ("    Options: !authenticate\n" if free else "") + "    Commands:\n"
            + "".join(f"\t{c}\n" for c in commands))


HEAD = "Matching Defaults entries for u on b:\n    env_reset\n\nUser u may run the following commands on b:\n"


@POSIX
@pytest.mark.parametrize("listed, free", [
    (_entry(["ALL"], "ALL", free=False), False),                                 # sudo would ask for the password
    (_entry(["ALL"], "ALL"), True),
    (_entry(["ALL"], "ALL", free=False) + _entry(["/x/tool apply *"]), True),
    (_entry(["/x/tool apply *"]) + _entry(["ALL"], "ALL", free=False), False),   # the last rule decides
    (_entry(["/x/tool status *", "/x/tool apply *"]), True),
    (_entry(["/x/tool status *"]), False),
    (_entry(["/x/tool"]), True),
    (_entry(["/x/tool apply"]), True),
    (_entry(["/x/tool apply other"]), False),
    (_entry(["/x/tool apply *"], "llmcf-engine"), False),                        # another account, not root
    ("", False)])
def test_a_rule_that_asks_for_a_password_is_not_free(tmp_path, listed, free):
    sudo = tmp_path / "sudo"
    (tmp_path / "list").write_text(HEAD + listed if listed else "")
    # as the real one: `-l COMMAND` succeeds for every command a rule covers, also one that asks for the password
    sudo.write_text(f'#!/bin/sh\n[ "$2" = -ll ] && exec cat "{tmp_path}/list"\n[ -s "{tmp_path}/list" ]\n')
    sudo.chmod(MODE_755)
    done = subprocess.run(["sh", "-c", gate.sudo_free_sh() + "\nllmcf_sudo_free /x/tool apply"], timeout=30,
                          env={"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"})
    assert (done.returncode == 0) is free


# --- the bundle's root readiness of llmcf's own account ---------------------------------------------------------------

@POSIX
def test_the_readiness_of_the_own_account_is_its_window(tmp_path):
    for name, body in (("id", f"echo {OWN}"), ("sudo", '[ "$*" = "-n -l ' + gate.ROOT_HELPER + ' open-root 1" ]')):
        (tmp_path / name).write_text(f"#!/bin/sh\n{body}\n")
        (tmp_path / name).chmod(MODE_755)
    done = subprocess.run(["sh", "-c", gate_ops._FIXED_FNS + "\nllmcf_window && echo window"], text=True, timeout=30,
                          capture_output=True, env={"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"})
    assert done.stdout == "window\n"


def test_the_person_is_never_asked_for_a_password_of_the_own_account():
    found = readiness.Readiness.parse("sudo=yes\nrootway=window\nsigners=root\nhelper=other\ndropin=window\n"
                                      "account=ok\nmanager=apt-get\n")
    assert "dropin" not in found.missing() and not found.needs_password("private")
    text = " ".join(readiness.plan_lines(found))
    assert "root window" in text and "sudo rule" not in text


def test_a_component_only_the_own_account_could_run_is_refused():
    from orchestrator.runtime.bundle.board import _only_for_own_account

    def built(needs_root, *units, harness=None):
        parts = [SimpleNamespace(id=i, files=("f",), start=None, harness=harness) for i in ("llm", "stt")]
        actions = [SimpleNamespace(action="install_unit", component=u) for u in units]
        return SimpleNamespace(needs_root=needs_root, manifest=SimpleNamespace(components=parts, root_actions=actions))

    assert _only_for_own_account(built(True, "llm", "stt")) == []
    assert _only_for_own_account(built(True, "llm")) == ["stt"]
    assert _only_for_own_account(built(False, "llm", "stt")) == ["llm", "stt"]   # the unprivileged-only variant
    assert _only_for_own_account(built(True, harness=object())) == []            # a harness is root's by design
