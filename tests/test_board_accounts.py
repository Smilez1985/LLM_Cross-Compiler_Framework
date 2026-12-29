"""llmcf's own accounts on a board as the person, Mojo and an AI read them, and the password of the one the framework
signs in with, read and changed (decision round 166). The root helper's action runs in the real sh on a temporary
folder; the board's side of a password change is the stand-in of tests/test_own_account.py."""

import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import board_passwords as bp
from orchestrator.remote import gate, own_account
from orchestrator.runtime.device import (board_accounts as ba, board_clock, board_ops, board_root, contact,
                                         engine_place, own_password)
from orchestrator.utils.localization import ui_text
from tests.audit_double import taken
from tests.file_modes import MODE_644, MODE_666, MODE_755, MODE_775
from tests.test_mojo_boards import board as trusted
from tests.test_own_account import Answers, Result, Vault

OWN, ENGINE = own_account.ACCOUNT, engine_place.ENGINE
OLD, NEW = "Old-Password-1", "New-Password-1"
POSIX = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None, reason="runs the board's sh script")
ALL_RIGHT = (f"account={OWN} ours\naccount={ENGINE} ours\n" + "".join(f"place={p} right\n" for p in ba.PLACES)
             + "use=llmcf-runtime\nuse=b1\n")


class Audit:
    def __init__(self, works=True):
        self.rows, self.works = [], works

    def record(self, actor, tool, tier, decision, outcome, **kwargs):
        taken(actor, tool, tier, decision, outcome, **kwargs)
        if not self.works:
            raise OSError("the log is full")
        self.rows.append(dict(actor=actor, tool=tool, outcome=outcome, **kwargs))

    def tools(self):
        return [(row["tool"], row["outcome"]) for row in self.rows]


class Session:
    """A board session: who signs in; it answers the passwords (Answers) and accounts-show with `said`."""

    def __init__(self, user=OWN, password=OLD, said=ALL_RIGHT):
        self.user, self.board, self.said, self.asked = user, Answers(password), said, []

    def run(self, script, stdin=None, timeout=None):
        self.asked.append(script.verb)
        if script.verb == "accounts-show":
            if self.said is None:
                return Result(126, "", "llmcf-gate: refused: unknown operation")
            return Result(0, self.said, "")
        return self.board(script, stdin=stdin)


class Framework:
    """A framework with its open vault (a class: board_root keeps a weak reference to it)."""

    def __init__(self, state):
        self.secrets_manager, self.tool_registry = Vault(), None
        self.config = SimpleNamespace(user_state_dir=state, get=lambda _key, default=None: default)


@pytest.fixture
def home(tmp_path):
    """A state folder with one board the framework signs in to as its own account, its vault and an audit log."""
    pytest.importorskip("paramiko")
    from orchestrator.runtime.device.trusted import TrustedDevices
    state = tmp_path / "state"
    state.mkdir()
    device = trusted(state, "192.0.2.7", label="Kitchen")
    store = TrustedDevices(state)
    rows = store._read(store.path)
    rows[device.device_id]["user"] = OWN
    store._write(store.path, rows)
    framework = Framework(state)
    bp.store(framework.secrets_manager, device.device_id, OLD)
    board_root.use_vault_of(framework, state)
    return SimpleNamespace(state=state, id=device.device_id, vault=framework.secrets_manager, audit=Audit(),
                           framework=framework, store=store)


# --- the root helper's action ------------------------------------------------------------------------------------

class HelperBoard:
    """The folders and files of both accounts below `base`, each owned by the account it belongs to: on a computer
    where the tests are not root all of them are one user, so only the modes can be wrong there."""

    def __init__(self, base: Path):
        self.uid, self.root = os.getuid() or 990, os.getuid()
        self.place = engine_place.EnginePaths(
            root=str(base / "lib/llama.cpp"), engine_home=str(base / "home/engine"), run=str(base / "libexec/run"),
            models=str(base / "models"), journal=str(base / "install/llmcf-runtime"), passwd=str(base / "passwd"),
            root_uid=self.root)
        self.paths = gate.BoardPaths(keys_dir=str(base / "keys"), sudoers_dir=str(base / "sudoers"),
                                     own_home=str(base / "deploy"), person=str(base / "person"))
        self.passwd = base / "passwd"
        self.passwd.write_text(
            f"radxa:x:{self.uid}:1::/home/radxa:/bin/sh\n"
            f"{OWN}:x:{self.uid}:1:{own_account.COMMENT}:{self.paths.own_home}:/bin/sh\n"
            f"{ENGINE}:x:{self.uid}:1:{engine_place.ENGINE_COMMENT}:{self.place.engine_home}:/bin/false\n")
        self.sudo_rules = base / "sudoers" / gate.sudoers_name(OWN)
        for file in (base / "keys" / OWN, self.sudo_rules, base / "person", base / "libexec/run",
                     base / "lib/llama.cpp/build/bin/llama-server"):
            self.make(file, self.root)
        (base / "person").write_text("radxa\n")
        for folder in own_account.WORK_DIRS:
            self.make(base / "deploy" / folder, self.uid, folder=True)
        self.make(base / "home/engine", self.uid, folder=True)
        self.make(base / "home/engine" / engine_place.KEY_REL, self.uid)
        self.make(base / "models", self.uid, folder=True)
        (base / "models").chmod(MODE_775)
        for name, line in (("llmcf-runtime", "user-used"), ("b1", "user-created"), ("other", "group-created")):
            self.make(base / "install" / name / "journal", self.root)
            (base / "install" / name / "journal").write_text(f"1\t{line}\t{ENGINE}\n")
        self.base = base
        self.helper = base / "llmcf-root"
        self.helper.write_text(board_ops.render_root_helper(passwd=str(self.passwd), systemctl="true", place=self.place,
                                                            person_file=str(base / "person"), board=self.paths))

    @staticmethod
    def make(path: Path, uid: int, folder: bool = False):
        path.parent.mkdir(parents=True, exist_ok=True)
        if folder:
            path.mkdir(exist_ok=True)
        else:
            path.write_text("x\n")
        path.chmod(MODE_755 if folder else MODE_644)
        os.chown(path, uid, -1)

    def show(self, user=OWN, *more):
        return subprocess.run(["sh", str(self.helper), ba.ACTION, *more], capture_output=True, text=True, timeout=30,
                              env={"PATH": os.environ["PATH"], "SUDO_USER": user})

    def read(self) -> ba.BoardAccounts:
        done = self.show()
        assert done.returncode == 0 and done.stderr == "", done.stderr
        found = ba.parse(done.stdout)
        assert found is not None, done.stdout
        return found


@pytest.fixture
def umask():
    before = os.umask(0o022)
    yield
    os.umask(before)


@POSIX
def test_the_board_says_which_accounts_it_has_who_uses_them_and_that_all_is_right(tmp_path, umask):
    board = HelperBoard(tmp_path)
    found = board.read()
    assert (found.deploy, found.engine) == ("ours", "ours")
    assert found.wrong == [] and set(found.places) == set(ba.PLACES)
    assert set(found.uses) == {"llmcf-runtime", "b1"} and found.bundles == ["b1"]
    text = board.show().stdout
    assert "radxa" not in text and str(tmp_path) not in text, "no account of the person and no path leaves the board"
    assert board.show("radxa").stdout == text, "the person's account reads the same"
    assert board.show(OWN, "more").returncode == 126


@POSIX
def test_the_board_names_what_does_not_belong_to_whom_it_should(tmp_path, umask):
    board = HelperBoard(tmp_path)
    (tmp_path / "home/engine").chmod(MODE_775)                             # the group may change it
    (tmp_path / "lib/llama.cpp/build/bin/llama-server").chmod(MODE_666)    # everybody may
    board.sudo_rules.unlink()
    (tmp_path / "person").unlink()
    (tmp_path / "person").symlink_to(tmp_path / "keys" / OWN)
    found = board.read()
    assert set(found.wrong) == {"engine-home", "runtime", "deploy-sudo", "deploy-person"}
    assert found.places["deploy-sudo"] == "missing" and found.places["deploy-home"] == "right"


@POSIX
@pytest.mark.skipif(os.name == "posix" and os.getuid() != 0, reason="gives files to another account")
def test_a_file_of_another_owner_is_wrong(tmp_path, umask):
    board = HelperBoard(tmp_path)
    for name in ("keys/" + OWN, "home/engine/" + engine_place.KEY_REL, "deploy/" + own_account.WORK_DIRS[-1],
                 "lib/llama.cpp/build"):
        os.chown(tmp_path / name, 991, -1)
    assert set(board.read().wrong) == {"deploy-key", "engine-key", "deploy-work", "runtime"}


@POSIX
def test_a_foreign_account_and_none_are_told_apart(tmp_path, umask):
    board = HelperBoard(tmp_path)
    board.passwd.write_text(f"radxa:x:1000:1::/home/radxa:/bin/sh\n{OWN}:x:990:1:somebody:/home/x:/bin/sh\n")
    done = ba.parse(board.show("radxa").stdout)
    assert done is not None and (done.deploy, done.engine) == ("foreign", "none")
    assert "deploy-home" not in done.places and done.uses == ()


def test_only_the_reading_goes_without_a_password():
    own, person = board_ops.own_sudoers_text(), board_ops.sudoers_text("radxa")
    free = next(line for line in own.splitlines() if "NOPASSWD:" in line)
    assert f"llmcf-root {ba.ACTION}," in free and f"llmcf-root {ba.ACTION}," in person
    assert "remove" not in free


@pytest.mark.parametrize("text", ["", "llmcf-root: refused", f"account={OWN} ours", f"account={OWN} root\n"])
def test_no_answer_is_no_state(text):
    assert ba.parse(text) is None


def test_the_worst_of_several_folders_counts_and_strange_words_do_not():
    found = ba.parse(f"account={OWN} ours\naccount={ENGINE} none\nplace=deploy-work wrong\nplace=deploy-work right\n"
                     "place=elsewhere wrong\nplace=models odd\nuse=../x\nuse=b1 more\n")
    assert found is not None and dict(found.places) == {"deploy-work": "wrong"} and found.uses == ()
    assert ba.BoardAccounts.of({**found.as_dict(), "at": "now"}) == ba.BoardAccounts(
        "ours", "none", {"deploy-work": "wrong"}, (), "now")
    assert ba.BoardAccounts.of({"deploy": "x", "engine": "none"}) is None and ba.BoardAccounts.of(None) is None


# --- a contact ---------------------------------------------------------------------------------------------------

def test_a_contact_brings_the_changed_password_and_keeps_what_the_board_says(home):
    bp.begin_change(home.vault, home.id, NEW)
    session = Session()
    ba.on_contact(session, home.state, home.id, via="tool", audit=lambda: home.audit)
    assert session.board.password == NEW == bp.read(home.vault, home.id) and not bp.change_waits(home.vault, home.id)
    row, = home.audit.rows
    assert row["tool"] == ba.AUDIT_TOOL and row["outcome"] == "ok" and row["actor"] == "framework"
    assert NEW not in str(row) and OLD not in str(row)
    view = ba.overview(home.state, home.id)
    assert view.own and view.password and not view.waits and view.found is not None and view.found.bundles == ["b1"]
    ba.on_contact(session, home.state, home.id, via="tool", audit=home.audit)
    assert len(home.audit.rows) == 1, "nothing waits any more"


def test_a_board_that_takes_neither_password_is_said_until_a_change_arrives(home):
    bp.begin_change(home.vault, home.id, NEW)
    ba.on_contact(Session(password="Somebody-Else-1"), home.state, home.id, via="cli", audit=home.audit)
    assert home.audit.tools() == [(ba.AUDIT_TOOL, "error")]
    view = ba.overview(home.state, home.id)
    assert view.refused and view.waits and "took neither" in "\n".join(ba.lines(view, "en"))
    resting = Session()
    ba.on_contact(resting, home.state, home.id, via="cli", audit=home.audit)
    assert resting.asked == ["accounts-show"], "no wrong password again and again at the board's sudo"
    assert ba.overview(home.state, home.id).refused
    own_password.change_board_password(home.state, home.id, NEW, via="cli", audit=home.audit)
    ba.on_contact(Session(said=None), home.state, home.id, via="cli", audit=home.audit)
    assert not ba.overview(home.state, home.id).refused and ba.overview(home.state, home.id).found is not None, \
        "the earlier reading stays when a board cannot say it"


def test_the_persons_account_brings_no_password_and_a_contact_never_fails(home, monkeypatch):
    bp.begin_change(home.vault, home.id, NEW)
    session = Session(user="radxa")
    ba.on_contact(session, home.state, home.id, via="cli")
    assert session.asked == ["accounts-show"]

    def broken(*_a, **_k):
        raise OSError("the connection is gone")
    for part in ("change_waits", "apply_change"):
        with monkeypatch.context() as patch:
            patch.setattr(bp, part, broken)
            ba.on_contact(Session(), home.state, home.id, via="cli", audit=home.audit)
    ba.on_contact(SimpleNamespace(user=OWN, run=broken), home.state, home.id, via="cli", audit=home.audit)
    assert bp.change_waits(home.vault, home.id) and bp.read(home.vault, home.id) == OLD


def test_every_contact_does_both_steps_the_password_first(monkeypatch, tmp_path):
    did = []
    monkeypatch.setattr(ba, "on_contact", lambda *a, **k: did.append("accounts"))
    monkeypatch.setattr(board_clock, "on_contact", lambda *a, **k: did.append("clock") or "state")
    assert contact.on_contact(object(), tmp_path, "0" * 16, via="cli") == "state" and did == ["accounts", "clock"]
    repo = Path(__file__).resolve().parents[1] / "orchestrator"
    direct = [p.name for p in repo.rglob("*.py") if "board_clock.on_contact(" in p.read_text(encoding="utf-8")]
    assert sorted(direct) == ["cli.py", "contact.py"], "the clock's own question after a pairing is the one exception"


def test_the_records_row_keeps_no_password_and_survives_a_deploy(home):
    ba.on_contact(Session(), home.state, home.id, via="cli", audit=home.audit)
    home.store.note_deploy(home.id, True, "p")
    assert home.store.accounts(home.id)["engine"] == "ours"
    assert OLD not in home.store.deploys_path.read_text(encoding="utf-8")


# --- the person's two steps --------------------------------------------------------------------------------------

def test_reading_is_written_down_first_and_shows_a_waiting_change_too(home):
    shown = own_password.show_board_password(home.state, home.id, via="cli", audit=home.audit)
    assert (shown.now, shown.waiting) == (OLD, "") and OLD not in repr(shown)
    new = own_password.change_board_password(home.state, home.id, via="gui", audit=home.audit)
    shown = own_password.show_board_password(home.state, home.id, via="gui", audit=home.audit)
    assert (shown.now, shown.waiting) == (OLD, new)
    assert [t for t, _ in home.audit.tools()] == ["board_password_read", "board_password_change", "board_password_read"]
    assert home.audit.rows[0]["extra"]["confirm_channel"] == "framework-cli"
    assert OLD not in str(home.audit.rows) and new not in str(home.audit.rows)


@pytest.mark.parametrize("case, kind", [("audit", "audit"), ("gone", "none"), ("shut", "vault"), ("keeps", "store")])
def test_a_step_that_cannot_be_done_shows_and_changes_nothing(home, monkeypatch, case, kind):
    audit = Audit(works=case != "audit")
    if case == "gone":
        bp.forget(home.vault, home.id)
    if case == "shut":
        monkeypatch.setattr(home.vault, "list_secrets", lambda: 1 / 0)
    if case == "keeps":
        home.vault.refuse = True
    before = dict(home.vault.kept)
    for step in (own_password.show_board_password, own_password.change_board_password):
        if case == "keeps" and step is own_password.show_board_password:
            continue
        with pytest.raises(own_password.PasswordStepFailed) as failed:
            step(home.state, home.id, via="cli", audit=audit)
        assert failed.value.kind == kind and ui_text(f"boards.accounts.failed.{kind}", "de")
    assert home.vault.kept == before


def test_only_the_person_does_them_and_a_bad_password_is_refused_before_anything(home):
    for step in (own_password.show_board_password, own_password.change_board_password):
        for via in ("tool", "mcp", "framework"):
            with pytest.raises(PermissionError):
                step(home.state, home.id, via=via, audit=home.audit)
    with pytest.raises(own_password.PasswordRefused):
        own_password.change_board_password(home.state, home.id, "short", via="cli", audit=home.audit)
    assert home.audit.rows == [] and not bp.change_waits(home.vault, home.id)


# --- the board gets a new host key -------------------------------------------------------------------------------

def test_the_password_moves_with_the_boards_new_device_id(home):
    from orchestrator.runtime.device.board_move import BoardDataMove
    new_id = "f" * 16
    bp.begin_change(home.vault, home.id, NEW)
    move = BoardDataMove(home.state, home.id, new_id)
    move.stage()
    assert bp.read(home.vault, new_id) == OLD == bp.read(home.vault, home.id)
    move.undo()
    assert not bp.has(home.vault, new_id) and bp.read(home.vault, home.id) == OLD
    move = BoardDataMove(home.state, home.id, new_id)
    move.stage()
    assert "password" in move.finish().moved
    assert bp.read_for_person(home.vault, new_id) == (OLD, NEW) and not bp.has(home.vault, home.id)


# --- Mojo and an AI ----------------------------------------------------------------------------------------------

def _mojo(home):
    from orchestrator.Core.mojo.checks.devices import check_devices
    from orchestrator.Core.mojo.checks.secrets import check_board_passwords
    return {f.code.rpartition(home.id)[2] or f.code: f
            for f in check_devices(home.framework) + check_board_passwords(home.framework) if "accounts" in f.code}


def test_mojo_says_from_the_records_what_is_wrong_and_names_no_account(home):
    found = _mojo(home)
    assert list(found) == ["devices.accounts"] and "own account on 1 of 1" in found["devices.accounts"].message
    bp.begin_change(home.vault, home.id, NEW)
    assert "waits" in _mojo(home)[".accounts.password"].message
    ba.on_contact(Session(password="Somebody-Else-1", said=ALL_RIGHT.replace("engine-key right", "engine-key wrong")),
                  home.state, home.id, via="cli", audit=home.audit)
    found = _mojo(home)
    assert found[".accounts"].severity.value == found[".accounts.password"].severity.value == "warn"
    assert "took neither" not in found[".accounts"].message and "neither" in found[".accounts.password"].message
    bp.forget(home.vault, home.id)
    found = _mojo(home)
    assert "no password" in found[".accounts.password"].message
    for finding in found.values():
        assert OWN not in str(finding.to_dict()) and ENGINE not in str(finding.to_dict())


def test_the_lines_say_it_in_both_languages(home):
    ba.on_contact(Session(said=ALL_RIGHT.replace("runtime right", "runtime wrong", 1)), home.state, home.id, via="cli")
    view = ba.overview(home.state, home.id)
    english, german = "\n".join(ba.lines(view, "en")), "\n".join(ba.lines(view, "de"))
    assert "a file of the installed runtime" in english and "the runtime on its own, b1" in english
    assert "eine Datei der installierten Runtime" in german and "der einzelnen Runtime, b1" in german
    assert "boards.accounts." not in english + german
    for place in ba.PLACES:
        for lang in ("en", "de"):
            assert not ui_text(f"boards.accounts.place.{place}", lang).startswith("boards.")


# --- the command line --------------------------------------------------------------------------------------------

@pytest.fixture
def llmcf(home, monkeypatch):
    """Runs `llmcf device accounts ...` for the board; `session` is what a contact reaches (None: no board)."""
    from click.testing import CliRunner
    from orchestrator import cli
    from orchestrator.runtime.profile import ProfileStore, parse_profile
    ProfileStore(home.state).save_device(home.id, parse_profile("SCHEMA=2\nOS=linux\nARCH=aarch64\n"), label="Kitchen")
    monkeypatch.setattr(cli, "_state_dir", lambda ctx: home.state)
    monkeypatch.setattr(cli, "_device_audit", lambda ctx, state_dir: home.audit)
    home.session, home.terminal = Session(), True

    def reach(_ctx, state_dir, _store, device_id):
        if home.session is None:
            raise SystemExit(1)
        ba.on_contact(home.session, state_dir, device_id, via="cli", audit=home.audit)

    monkeypatch.setattr(cli, "_contact_board", reach)
    real = cli._person_at_the_terminal
    monkeypatch.setattr(cli, "_person_at_the_terminal", lambda: None if home.terminal else real())

    def call(*args, **kwargs):
        # Rich wraps its lines at the console's width
        done = CliRunner().invoke(cli.cli, ["device", "accounts", *args], **kwargs)
        return SimpleNamespace(code=done.exit_code, text=" ".join(done.output.split()))
    return call


def test_the_cli_shows_the_accounts_and_reads_them_on_request(home, llmcf):
    done = llmcf("show", "Kitchen")
    assert done.code == 0 and OWN in done.text and "has not said yet" in done.text and home.session.asked == []
    done = llmcf("show", "Kitchen", "--read")
    assert done.code == 0 and "used by: the runtime on its own, b1" in done.text and OLD not in done.text


def test_the_cli_shows_the_password_to_a_person_only(home, llmcf):
    done = llmcf("password", "Kitchen")
    assert done.code == 0 and OLD in done.text and home.audit.tools() == [("board_password_read", "ok")]
    home.terminal = False   # a pipe or a file: the real check of the command line answers
    for command in ("password", "change-password"):
        done = llmcf(command, "Kitchen")
        assert done.code == 1 and OLD not in done.text and "at a terminal" in done.text
    assert len(home.audit.rows) == 1 and not bp.change_waits(home.vault, home.id)


def test_the_cli_changes_the_password_at_once_or_at_the_next_contact(home, llmcf):
    done = llmcf("change-password", "Kitchen")
    now = bp.read(home.vault, home.id)
    assert done.code == 0 and now != OLD and now == home.session.board.password and now in done.text
    assert "has the new password" in done.text
    board, home.session = home.session, None   # the board is off
    done = llmcf("change-password", "Kitchen", "--own", input=f"{NEW}\n{NEW}\n")
    assert done.code == 0 and "next contact" in done.text and NEW not in done.text
    assert bp.read(home.vault, home.id) == now and bp.change_waits(home.vault, home.id)
    home.session = board
    assert llmcf("show", "Kitchen", "--read").code == 0 and board.board.password == NEW


def test_the_cli_says_when_the_board_takes_neither(home, llmcf):
    home.session = Session(password="Somebody-Else-1")
    done = llmcf("change-password", "Kitchen", "--own", input=f"{NEW}\n{NEW}\n")
    assert done.code == 1 and "took neither" in done.text
    done = llmcf("change-password", "Kitchen", "--own", input="short\nshort\n")
    assert done.code == 1 and "does not fit" in done.text


# --- the Boards window -------------------------------------------------------------------------------------------

@pytest.fixture
def window(home, qapp, monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui import key_tier_ask
    from orchestrator.gui.boards_window import BoardsWindow
    from orchestrator.runtime.device import person_steps
    from tests.test_boards_window import Boxes, stored, wait
    from tests.test_device_runtime import FakeHostKey
    home.framework.tool_registry = SimpleNamespace(audit=home.audit)
    stored(home.state, device_id=home.id, label="Kitchen", ssh_user=OWN)
    dialog = BoardsWindow(home.framework, lang="en")
    dialog.reload()
    dialog.select(home.id)
    home.session, home.seen, home.boxes = Session(), [], Boxes(monkeypatch)
    monkeypatch.setattr(key_tier_ask, "show_password", lambda _p, _title, text, value: home.seen.append((text, value)))

    def reach(state_dir, device_id, *_a, **kw):
        if home.session is None:
            raise person_steps.BoardStepError("no answer", "unreachable")
        ba.on_contact(home.session, state_dir, device_id, via=kw["via"], audit=kw["audit"])
        return SimpleNamespace(close=lambda: None), FakeHostKey()
    monkeypatch.setattr(person_steps, "connect_stored", reach)

    def pick(what, typed=()):
        from PySide6.QtWidgets import QComboBox, QLineEdit
        from orchestrator.gui import boards_window

        def fill(form):
            action = form.findChild(QComboBox, "cmb_boards_accounts_action")
            if action is not None:
                action.setCurrentIndex(action.findData(what))
                return what is not None
            for name, value in zip(("txt_boards_accounts_new", "txt_boards_accounts_again"), typed):
                field = form.findChild(QLineEdit, name)
                assert field.echoMode() == QLineEdit.EchoMode.Password
                field.setText(value)
            return bool(typed)
        monkeypatch.setattr(boards_window, "_exec", fill)
        dialog.buttons["btn_boards_accounts"].click()
        wait(qapp, dialog)
        return dialog.output.toPlainText()
    yield pick
    dialog.deleteLater()
    qapp.processEvents()


def test_the_window_shows_the_state_and_reads_it_from_the_board(home, window):
    assert "has not said yet" in window(None) and home.session.asked == []
    assert "used by: the runtime on its own, b1" in window("read")


def test_the_window_shows_the_password_in_its_dialog_only(home, window):
    text = window("show")
    assert [value for _text, value in home.seen] == [OLD] and OLD not in text
    assert home.audit.tools() == [("board_password_read", "ok")]
    home.audit.works = False
    window("show")
    assert len(home.seen) == 1 and "audit log" in home.boxes.asked[-1].text


def test_the_window_changes_the_password(home, window):
    text = window("change")
    (_said, new), = home.seen
    assert home.session.board.password == new == bp.read(home.vault, home.id) and new not in text
    assert "has the new password" in home.boxes.asked[-1].text
    window("own", (NEW, "Another-Password-1"))
    assert "differ" in home.boxes.asked[-1].text and not bp.change_waits(home.vault, home.id)
    window("own", ("short", "short"))
    assert "does not fit" in home.boxes.asked[-1].text
    window("own")   # Cancel
    assert not bp.change_waits(home.vault, home.id)
    home.session = None
    assert "next contact" in window("own", (NEW, NEW)) and bp.change_waits(home.vault, home.id)
    assert len(home.seen) == 1, "a password the person typed is not shown again"
