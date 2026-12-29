"""The question at pairing for the framework's own account (orchestrator/runtime/device/own_pairing.py): one place for
the CLI and the GUI and for every way of pairing, "No" as the default, the board's record and settings changed only
once the account works. The board's steps (own_sign_in.set_up) are stand-ins here; tests/test_own_account.py runs
them."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import pytest

from orchestrator.remote import key_tiers, own_account, pairing
from orchestrator.remote.address import Endpoint
from orchestrator.runtime.device import board_root, own_pairing, own_sign_in, person_steps
from orchestrator.runtime.device.settings import DeploySettings
from orchestrator.runtime.device.trusted import TrustedDevices, record_trusted_device
from orchestrator.runtime.profile import ProfileStore, device_id_for_host_key
from orchestrator.utils import ssh_trust
from tests.audit_double import taken

OWN, HOST, SECRET = own_account.ACCOUNT, "192.0.2.7", "abcdef-ghjkmn-pqrstu-vwxyz2"


class Key:
    def __init__(self, seed: bytes = b"a"):
        self.seed = seed

    def get_name(self) -> str:
        return "ssh-ed25519"

    def asbytes(self) -> bytes:
        return self.seed * 32

    def get_base64(self) -> str:
        import base64
        return base64.b64encode(self.asbytes()).decode()


class Audit:
    def __init__(self) -> None:
        self.rows: List[tuple] = []

    def record(self, actor, tool, tier, decision, status, **kw):
        self.rows.append((tool, status, kw.get("arguments"), kw.get("detail")))
        return taken(actor, tool, tier, decision, status, **kw)


class Person(pairing.TierChooser):
    """The person: `answers` to the questions in their order, then "No"."""
    lang = "en"

    def __init__(self, *answers: bool, password: str = "mine"):
        self.answers, self.password = list(answers), password
        self.asked: List[str] = []
        self.told: List[str] = []
        self.shown: List[str] = []

    def agree(self, text: str) -> bool:
        self.asked.append(text)
        return self.answers.pop(0) if self.answers else False

    def board_password(self, text: str) -> str:
        return self.password

    def show_password(self, text: str, password: str) -> None:
        self.shown.append(password)

    def tell(self, lines) -> None:
        self.told.extend(lines)


@pytest.fixture
def board(monkeypatch, tmp_path):
    """A board whose steps answer as `b` says; b.did is their order."""
    b = SimpleNamespace(did=[], tier=key_tiers.TIER_ROOT, fail=[], left="", alive=False, state=tmp_path, key=Key(),
                        vault=SimpleNamespace(storage_error=None), audit=Audit(), logins=[])
    b.id = device_id_for_host_key(ssh_trust.fingerprint(b.key))

    def pair(_client, _state, _bundle, **kw):
        b.did.append("pair")
        b.asked_mode = kw
        return pairing.PairOutcome({"root": "restricted"}.get(b.tier, b.tier), tier=b.tier, endpoint=b.moved,
                                   key=b.new_key)

    def connect(host, user, _state, port=22, password=None, password_only=False):
        b.logins.append((user, port, password, password_only))
        return SimpleNamespace(close=lambda: b.did.append("closed"))

    def set_up(_run, _bundle, _vault, *, tier, device_id, replace, record, **_kw):
        b.did.append("replace" if replace else "set-up")
        if b.fail:
            raise own_sign_in.SetUpFailed(b.fail.pop(0))
        record("finished", "")
        b.made_for = (tier, device_id)
        return own_sign_in.OwnSignIn(OWN, SECRET, False, tier == key_tiers.TIER_DROPBEAR, b.left)
    b.moved = b.new_key = None
    monkeypatch.setattr(pairing, "pair", pair)
    monkeypatch.setattr(ssh_trust, "connect", connect)
    monkeypatch.setattr(own_sign_in, "set_up", set_up)
    monkeypatch.setattr(own_sign_in, "signs_in", lambda *_a, **_k: b.alive)
    monkeypatch.setattr(board_root, "vault_of", lambda _state: b.vault)

    def run(person: Optional[Person], user: str = "radxa", **more: Any) -> Any:
        return own_pairing.pair_board("client", tmp_path, "bundle", device_id=b.id, key=b.key, user=user, host=HOST,
                                      port=22, password="mine", chooser=person, audit=b.audit, via="cli", **more)
    b.run = run
    return b


def _user(board: Any) -> Any:
    device = TrustedDevices(board.state).get(board.id)
    return device.user if device is not None else None


def _label(board: Any) -> Any:
    device = TrustedDevices(board.state).get(board.id)
    return device.label if device is not None else None


def _settings(board: Any, device_id: str = "") -> Dict[str, Any]:
    return ProfileStore(board.state).load_deploy_settings(device_id or board.id) or {}


def _use_own(board: Any) -> None:
    own_pairing.keep(board.state, HOST, 22, board.key, OWN, via="cli", audit=None)
    TrustedDevices(board.state).note_key_tier(board.id, board.tier)


def test_no_is_the_default_and_changes_nothing(board):
    person = Person()
    got = board.run(person)
    assert got == "restricted" and not got.own and board.did == ["pair"] and len(person.asked) == 1
    assert "llmcf-deploy" in person.asked[0] and "radxa" in person.asked[0] and "Docker" in person.asked[0]
    assert _user(board) is None and _settings(board) == {} and board.audit.rows == []


def test_a_yes_makes_the_account_and_the_framework_remembers_it_at_once(board):
    person = Person(True)
    got = board.run(person, label="garage")
    assert got.own and got.made and board.did == ["pair", "set-up", "closed"]
    assert board.logins == [("radxa", 22, "mine", True)], "the framework's key would lead into the gate"
    assert person.shown == [SECRET] and board.made_for == ("root", board.id)
    assert _user(board) == OWN and _settings(board)["ssh_user"] == OWN
    assert _label(board) == "garage"
    steps = [row[2]["step"] for row in board.audit.rows if row[0] == "board_own_account"]
    assert steps == ["asked", "finished"], "the consent comes before the first step"
    everything = json.dumps([str(row) for row in board.audit.rows]) + " ".join(person.told)
    assert SECRET not in everything and "mine" not in everything


@pytest.mark.parametrize("tier, asked", [("root", 1), ("dropbear", 1), ("home", 0), ("password", 0)])
def test_only_a_board_with_root_is_asked_and_dropbear_says_what_protects_it(board, tier, asked):
    board.tier = tier
    person = Person()
    board.run(person)
    assert len(person.asked) == asked
    assert any("Dropbear" in text for text in person.asked) is (tier == "dropbear")


def test_nobody_is_asked_without_a_person_or_for_a_docker_package(board):
    assert not board.run(None).own
    person = Person(True)
    assert not board.run(person, ask=False).own and person.asked == []


@pytest.mark.parametrize("reason", ["own-foreign", "own-login", "own-person"])
def test_a_failure_leaves_the_persons_account_in_use_and_says_why(board, reason):
    board.fail = [reason]
    person = Person(True)
    assert not board.run(person).own
    assert _user(board) is None and person.shown == [] and any("radxa" in line for line in person.told)


def test_another_frameworks_key_is_replaced_only_after_its_own_yes(board):
    board.fail = ["own-other-key"]
    refused = Person(True, False)
    assert not board.run(refused).own and len(refused.asked) == 2 and "replace" not in board.did
    board.fail = ["own-other-key"]
    assert board.run(Person(True, True)).own and board.did[-2:] == ["replace", "closed"]


def test_a_closed_vault_or_audit_log_stops_before_the_board_is_touched(board):
    board.vault = SimpleNamespace(storage_error="locked")
    assert not board.run(Person(True)).own and board.logins == [] and "set-up" not in board.did
    board.vault, board.audit = SimpleNamespace(storage_error=None), None
    person = Person(True)
    assert not board.run(person).own and board.logins == [] and any("audit log" in line for line in person.told)


# --- a board where the account is in use --------------------------------------------------------------------------

@pytest.mark.parametrize("error, tries", [(ConnectionRefusedError("starting"), 3), (ConnectionResetError(), 3),
                                          (PermissionError("password"), 1)])
def test_the_persons_login_waits_for_an_sshd_that_starts_again(monkeypatch, tmp_path, error, tries):
    """Regression: the pairing step reloads sshd, and the login right after it met no server."""
    seen: List[float] = []

    def connect(*_a, **_kw):
        seen.append(0.0)
        if len(seen) < 3:
            raise error
        return "client"
    monkeypatch.setattr(ssh_trust, "connect", connect)
    if tries == 1:
        with pytest.raises(PermissionError):
            own_sign_in.person_login(HOST, 22, "radxa", tmp_path, "mine", lambda _s: None)
    else:
        assert own_sign_in.person_login(HOST, 22, "radxa", tmp_path, "mine", lambda _s: None) == "client"
    assert len(seen) == tries


def test_a_step_with_the_persons_password_changes_nothing_there(board):
    _use_own(board)
    person = Person(True)
    got = board.run(person)
    assert got == "own" and got.own and not got.made and board.did == [] and person.asked == []


def test_a_new_scan_offers_to_set_it_up_again(board):
    _use_own(board)
    assert not board.run(Person(False), again=True).made and board.did == []
    person = Person(True)
    assert board.run(person, again=True).made and board.did == ["set-up", "closed"] and person.shown == [SECRET]


@pytest.mark.parametrize("alive, user, did", [(True, OWN, ["set-up", "closed"]),
                                              (False, "radxa", ["set-up", "closed", "pair"])])
def test_when_that_fails_the_framework_keeps_a_way_in(board, alive, user, did):
    """The account still answers: it stays. It is gone: the framework pairs with the person's account again."""
    _use_own(board)
    board.alive, board.fail = alive, ["own-login"]
    got = board.run(Person(True, True), again=True)
    assert got.own is alive and board.did == did and _user(board) == user and _settings(board)["ssh_user"] == user


def test_no_other_login_takes_the_account_out_of_the_boards_record(board):
    _use_own(board)
    device = record_trusted_device(board.state, HOST, 22, "radxa", board.key, via="cli", paired=True)
    assert device is not None and device.user == OWN


def test_without_a_password_the_framework_signs_in_as_what_it_has(board):
    assert own_pairing.login_user(board.state, board.key, "radxa", None) == "radxa"
    _use_own(board)
    assert own_pairing.login_user(board.state, board.key, "radxa", None) == OWN
    assert own_pairing.login_user(board.state, board.key, "radxa", "mine") == "radxa"


# --- the probe kit and the code -------------------------------------------------------------------------------------

def _pin(board: Any, tier: str = "root") -> None:
    row = {"device_id": board.id, "fingerprints": {"ed25519": ssh_trust.fingerprint(board.key)}, "tier": tier,
           "way": "pake", "paired_at": "2026-12-29T00:00:00Z", "label": "attic", "probe_id": "", "address": ""}
    (Path(board.state) / "paired_host_keys.json").write_text(json.dumps({"version": 1, "boards": [row]}))


def _first(board: Any, person: Optional[Person]) -> bool:
    return own_pairing.first_sign_in(board.state, lambda: "bundle", key=board.key, host=HOST, port=22, user="radxa",
                                     chooser=person, audit=board.audit, via="cli")


def test_a_board_paired_by_code_or_kit_is_asked_at_its_first_sign_in_only(board):
    person = Person(True)
    assert _first(board, person) is False and person.asked == [], "no such pairing"
    _pin(board)
    assert _first(board, None) is False and _first(board, Person()) is False
    assert _first(board, Person(True, password="")) is False and board.did == []
    assert _first(board, person) is True and person.shown == [SECRET] and _user(board) == OWN
    assert _label(board) == "attic"
    again = Person(True)
    assert _first(board, again) is False and again.asked == [], "signed in to before"


# --- the switch to OpenSSH --------------------------------------------------------------------------------------------

def test_after_the_switch_the_account_is_made_on_the_new_server(board):
    board.new_key, board.moved = Key(b"b"), Endpoint(HOST, 2222)
    new_id = device_id_for_host_key(ssh_trust.fingerprint(board.new_key))
    got = board.run(Person(True))
    assert board.logins == [("radxa", 2222, "mine", True)] and board.made_for == ("root", new_id)
    assert _user(board) is None, "the caller moves the board's data first"
    switch = person_steps.adopt_switched_board(board.state, board.id, HOST, "radxa", got, via="cli")
    assert switch.device.user == OWN and _settings(board, new_id)["ssh_user"] == OWN


# --- the callers ------------------------------------------------------------------------------------------------------

def _deploy(board: Any, person: Optional[Person], *, password: Optional[str], docker: bool = False):
    import zipfile
    from orchestrator.remote.session import OneTimePassword
    package = Path(board.state) / "pkg.zip"
    with zipfile.ZipFile(package, "w") as zf:
        zf.writestr("images/a.tar" if docker else "model.gguf", "x")
    calls: List[tuple] = []

    class Manager:
        def deploy_package(self, _package, _host, user, **options):
            calls.append((user, options.get("password"), options.get("pair", True)))
            made = False
            if options.get("pairer") is not None:
                made = getattr(options["pairer"]("client", "bundle", "mine"), "made", False)
            return SimpleNamespace(success=not made, reason="", output=[])
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(board.state), get=lambda k, d=None: d))
    done = person_steps.deploy_build(framework, Manager(), Endpoint(HOST, 22), "radxa", package=package,
                                     credentials=OneTimePassword(password) if password else None, key=board.key,
                                     via="cli", actor="cli", state_dir=board.state, audit=board.audit, chooser=person)
    return done, calls


def test_a_password_deploy_goes_on_as_the_new_account(board):
    done, calls = _deploy(board, Person(True), password="mine")
    assert calls == [("radxa", "mine", True), (OWN, None, True)]
    assert done.result.success and done.device.user == OWN


def test_a_docker_package_stays_with_the_persons_account(board):
    person = Person(True)
    done, calls = _deploy(board, person, password="mine", docker=True)
    assert person.asked == [] and calls == [("radxa", "mine", True)] and done.device.user == "radxa"
    _use_own(board)
    done, calls = _deploy(board, person, password="mine", docker=True)
    assert calls == [("radxa", "mine", False)] and done.device.user == OWN, "no key is installed for one deploy"


def test_the_first_deploy_to_a_board_paired_by_code_asks_too(board):
    _pin(board)
    _done, calls = _deploy(board, Person(True), password=None)
    assert calls == [(OWN, None, True)]


def test_the_own_account_never_gets_a_docker_package(board):
    import zipfile
    from orchestrator.Core.deployment_manager import DeploymentManager
    package = Path(board.state) / "pkg.zip"
    with zipfile.ZipFile(package, "w") as zf:
        zf.writestr("images/a.tar", "x")
    framework = SimpleNamespace(config=SimpleNamespace(user_state_dir=str(board.state), get=lambda k, d=None: d))
    result = DeploymentManager(framework).deploy_package(package, HOST, OWN)
    assert not result.success and "Docker" in result.reason and result.device_state == "ok"


def test_a_stored_boards_step_stops_after_it_made_the_account(board, monkeypatch):
    from orchestrator.remote import session as session_module
    from orchestrator.runtime.device import board_ops
    closed: List[bool] = []

    class Session:
        def __init__(self, *_a, **_k):
            self.client, self.key = "client", board.key

        def open(self):
            pass

        def close(self):
            closed.append(True)
    monkeypatch.setattr(session_module, "RemoteSession", Session)
    monkeypatch.setattr(board_ops, "pairing_bundle", lambda *_a, **_k: "bundle")
    with pytest.raises(person_steps.BoardStepError) as stopped:
        person_steps.connect_stored(board.state, board.id, HOST, 22, "radxa", "mine", chooser=Person(True), via="cli",
                                    audit=board.audit)
    assert stopped.value.kind == "own_account" and stopped.value.facts["account"] == OWN and closed
    assert DeploySettings.from_dict(_settings(board)).own_account


# --- pairing a board again (remote/pairing.py pair) ------------------------------------------------------------------

@pytest.fixture
def gated(monkeypatch, tmp_path):
    """A board the framework's key signs in to already: its login runs only the gate; the person's password does not."""
    g = SimpleNamespace(tier="dropbear", password_works=True, installed=[], fresh=None)
    monkeypatch.setattr(ssh_trust, "client_key", lambda _state: (tmp_path / "key", "ssh-ed25519 AAAA llmcf"))

    def connect(_host, _user, _state, port=22, password=None, password_only=False):
        assert password_only and password == "mine"
        if not g.password_works:
            raise OSError("no password login")
        g.fresh = SimpleNamespace(close=lambda: g.installed.append("closed"))
        return g.fresh

    def install(client, _line, _bundle, **_kw):
        if client is g.fresh:
            g.installed.append("installed")
            return "restricted"
        return ssh_trust.AlreadyGated(g.tier)
    monkeypatch.setattr(ssh_trust, "connect", connect)
    monkeypatch.setattr(ssh_trust, "install_public_key", install)
    g.run = lambda **kw: pairing.pair("keyed", tmp_path, "bundle", password="mine", host=HOST, user="radxa", **kw)
    return g


def test_pairing_again_renews_the_board_over_the_password(gated):
    """Regression: the framework's key signed in before the password, so pairing again renewed nothing."""
    assert gated.run().tier == "root" and gated.installed == ["installed", "closed"]


def test_a_board_that_takes_no_password_keeps_the_tier_it_reports(gated):
    """Regression: a Dropbear board paired again was recorded as the root tier, which enterprise mode accepts."""
    gated.password_works = False
    got = gated.run()
    assert got == "dropbear" and got.tier == "dropbear" and gated.installed == []


@pytest.mark.parametrize("status, word", [("restricted=yes keys=home tier=dropbear", "dropbear"),
                                          ("restricted=yes keys=home tier=home", "home"),
                                          ("restricted=yes keys=root tier=root", "restricted"), ("", "restricted")])
def test_the_board_itself_says_which_tier_its_key_has(monkeypatch, status, word):
    class Transport:
        def __init__(self, _client):
            pass

        def run(self, script, **_kw):
            assert str(script).startswith("llmcf-gate status")
            return SimpleNamespace(out=status, status=0, err="")
    monkeypatch.setattr(ssh_trust.transport, "ParamikoTransport", Transport)
    got = ssh_trust._already_gated("client")
    assert got == word and isinstance(got, ssh_trust.AlreadyGated)


# --- the terminal and the windows ------------------------------------------------------------

def test_the_terminal_asks_with_no_as_the_default_and_shows_the_password_once(monkeypatch, capsys):
    from orchestrator import cli
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    asked = []
    monkeypatch.setattr(cli.click, "confirm", lambda text, default=None: asked.append((text, default)) or True)
    monkeypatch.setattr(cli.click, "prompt", lambda *_a, **kw: "mine" if kw["hide_input"] else pytest.fail("visible"))
    chooser = cli._tier_chooser()
    assert chooser.agree("Own account?\n\nWhat it means.") and asked == [("Own account?", False)]
    assert chooser.board_password("Password of radxa") == "mine"
    chooser.show_password("The password", SECRET)
    assert capsys.readouterr().out.count(SECRET) == 1


def test_the_windows_ask_hidden_and_show_the_password_in_a_field_to_copy(qapp, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QInputDialog, QLineEdit

    from orchestrator.gui import key_tier_ask
    from orchestrator.gui.worker_relay import WorkerQuestion
    monkeypatch.setattr(key_tier_ask, "ask", lambda _p, title, text: text == "yes?")
    seen = {}
    monkeypatch.setattr(QInputDialog, "getText", lambda _p, _t, _x, mode: seen.update(mode=mode) or ("mine", True))

    def shown(dialog):
        field = dialog.findChild(QLineEdit, "txt_own_password")
        seen.update(text=field.text(), read_only=field.isReadOnly())
        dialog.findChild(key_tier_ask.QPushButton, "btn_own_password_copy").click()
        seen["copied"] = key_tier_ask.QGuiApplication.clipboard().text()
        return 1
    monkeypatch.setattr(key_tier_ask, "_exec", shown)

    def put(_token, question, stop=None):
        key_tier_ask.answer(None, question)
        assert question.answered.is_set()
        return question.given
    monkeypatch.setattr(key_tier_ask, "put_to_person", put)
    chooser = key_tier_ask.GuiTierChooser(object())
    assert chooser.board_password("password?") == "mine" and seen["mode"] == QLineEdit.EchoMode.Password
    chooser.show_password("the password", SECRET)
    assert seen["text"] == seen["copied"] == SECRET and seen["read_only"]
    question = WorkerQuestion("t", "yes?")
    key_tier_ask.answer(None, question)
    assert question.yes
