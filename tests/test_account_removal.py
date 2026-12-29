"""Removing llmcf's accounts and models from a board (decision round 166): the board's steps in the real sh on a
temporary folder with stand-ins for the programs that change a computer, the order of the person's step, and both
surfaces. The same steps also ran by hand over real sshd and Dropbear with a real sudo, since that needs root."""

import json
import mmap
import os
import shutil
import subprocess
import sys
import time
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.Core import board_passwords as bp
from orchestrator.Core import deletion
from orchestrator.remote import gate, own_account, pairing
from orchestrator.remote.transport import Result
from orchestrator.runtime.device import account_removal as ar
from orchestrator.runtime.device import account_removal_sh as sh
from orchestrator.runtime.device import board_accounts as ba
from orchestrator.runtime.device import board_root, engine_place, own_sign_in
from orchestrator.runtime.device.launcher import UNIT_NAME
from orchestrator.runtime.device.package import DeviceRuntimeStore
from orchestrator.utils.localization import ui_text
from tests.file_modes import MODE_755
from tests.test_board_accounts import Audit, Framework
from tests.test_mojo_boards import board as trusted

OWN, ENGINE = own_account.ACCOUNT, engine_place.ENGINE
POSIX = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None, reason="runs the board's sh scripts")
PROC = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the board's step reads /proc")
PERSON, SECRET = "radxa", "Persons-Own-1"


class Board:
    """The stand-in board: both accounts, the runtime with its unit, two models; `log` has what root was asked."""

    def __init__(self, base: Path):
        base = base.resolve()
        self.base, self.log, self.bin = base, base / "log", base / "bin"
        self.models = base / "models"
        self.p = engine_place.EnginePaths(
            root=str(base / "lib/llama.cpp"), engine_home=str(base / "home/engine"), run=str(base / "libexec/run"),
            models=str(self.models), journal=str(base / "install/llmcf-runtime"), passwd=str(base / "passwd"),
            group=str(base / "group"), root_uid=getattr(os, "getuid", lambda: 0)())  # Windows has no uid
        self.b = gate.BoardPaths(keys_dir=str(base / "keys"), sudoers_dir=str(base / "sudoers"),
                                 own_home=str(base / "deploy"), own_models=str(self.models),
                                 person=str(base / "person"), passwd=self.p.passwd,
                                 sshd_config=str(base / "sshd_config"), bundle_dropin=str(base / "sudoers/bundle"),
                                 root_window=str(base / "sudoers/window"))
        self.unit = base / UNIT_NAME
        for file, text in {
                "passwd": f"{PERSON}:x:1000:1000::/home/{PERSON}:/bin/sh\n"
                          f"{OWN}:x:990:990:{own_account.COMMENT}:{self.b.own_home}:/bin/sh\n"
                          f"{ENGINE}:x:991:991:{engine_place.ENGINE_COMMENT}:{self.p.engine_home}:/bin/false\n",
                "group": f"{OWN}:x:990:\n{ENGINE}:x:991:\n{engine_place.USERS}:x:992:{ENGINE},{PERSON}\n",
                f"keys/{OWN}": "key\n", f"sudoers/{gate.sudoers_name(OWN)}": "rules\n", "person": f"{PERSON}\n",
                "sshd_config": f"Port 22\n{gate.match_block(OWN, own=True)}", "sudoers/bundle": f"{OWN} ALL\n",
                "deploy/.local/x": "x" * 5000, f"home/engine/{engine_place.KEY_REL}": "key\n", "libexec/run": "x\n",
                "lib/llama.cpp/0123456789abcdef/bin/llama-server": "x\n",
                "install/llmcf-runtime/journal": f"1\tuser-used\t{ENGINE}\n",
                UNIT_NAME: f"User={ENGINE}\nExecStart={self.p.root}/current/start\n",
                "models/small.gguf": "a" * 10, "models/more/big one.gguf": "b" * 20}.items():
            (base / file).parent.mkdir(parents=True, exist_ok=True)
            (base / file).write_text(text, encoding="utf-8")
        self.bin.mkdir()
        self.log.touch()
        (base / "tmp").mkdir()
        install = shutil.which("install") or "/usr/bin/install"
        self.stub("sudo", 'IFS= read -r pw; [ "$pw" = ' + SECRET + ' ] || exit 1; while [ $# -gt 0 ]; do case $1 in '
                          '-n|-S) shift ;; -p) shift 2 ;; *) break ;; esac; done; exec "$@"')
        self.stub("install", 'a=""; while [ $# -gt 0 ]; do case $1 in -o|-g) shift 2 ;; *) a="$a $1"; shift ;; esac; '
                             f'done; exec {install} $a')
        self.stub("id", f'case $1 in -un) echo {PERSON} ;; -u) echo 1000 ;; -nG) echo "$2" ;; *) exit 1 ;; esac')
        for quiet in ("sshd", "pkill", "chown", "chgrp", "systemctl"):
            self.stub(quiet, f'echo "{quiet} $*" >> "{self.log}"')
        # a real find knows neither the accounts nor the group: what it would be asked is what counts here
        self.stub("find", f'case " $* " in *" -user "*|*" -group "*) echo "find $*" >> "{self.log}" ;; '
                          f'*) exec {shutil.which("find")} "$@" ;; esac')
        for tool, file in (("userdel", self.p.passwd), ("groupdel", self.p.group)):
            self.stub(tool, f'grep -v "^$1:" "{file}" > "{file}.n"; mv "{file}.n" "{file}"')

    def stub(self, name: str, body: str) -> None:
        (self.bin / name).write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        (self.bin / name).chmod(MODE_755)

    def run(self, script, stdin=None, **_kw):
        env = {"PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}", "HOME": str(self.base),
               "TMPDIR": str(self.base / "tmp")}
        done = subprocess.run(["sh", "-c", str(script)], input=b"".join(stdin or []), env=env, capture_output=True,
                              timeout=60)
        return Result(done.returncode, done.stdout.decode(), done.stderr.decode())

    def step(self, verb, text, *names, password=SECRET):
        return gate.person_root_step(self.run, verb, text(self.p, self.b, str(self.unit)), password, names)

    def facts(self) -> ar.RemovalFacts:
        done, reason, text = self.step(sh.FACTS, sh.facts_sh)
        assert done, reason
        found = ar.parse(text)
        assert found is not None
        return found

    def there(self, *names):
        return [n for n in names if (self.base / n).exists()]


@pytest.fixture
def board(tmp_path):
    (tmp_path / "board").mkdir()
    return Board(tmp_path / "board")


# --- the board's steps -------------------------------------------------------------------------------------------

@POSIX
def test_the_board_lists_every_piece_and_the_models(board):
    facts = board.facts()
    assert set(facts.pieces) == set(sh.PIECES) and facts.pieces["deploy-home"] >= 5000
    assert facts.models == (("more/big one.gguf", 20), ("small.gguf", 10))
    assert (facts.accounts.deploy, facts.accounts.engine, facts.accounts.bundles) == ("ours", "ours", [])
    (board.models / "link.gguf").symlink_to(board.base / "passwd")
    (board.models / "two\nlines.gguf").write_text("x", encoding="utf-8")
    board.unit.write_text("ExecStart=/opt/mine\n", encoding="utf-8")
    again = board.facts()
    assert again.models == facts.models, "neither a link nor a name that does not print"
    assert "engine-unit" not in again.pieces, "a unit that starts something else is not the framework's"


@POSIX
def test_without_the_right_password_nothing_happens(board):
    for verb, text in ((sh.FACTS, sh.facts_sh), (sh.ENGINE_REMOVE, sh.engine_remove_sh)):
        assert board.step(verb, text, password="wrong")[:2] == (False, "sudo")
        assert board.step(verb, text, password="two\nlines")[:2] == (False, "sudo")
    assert board.log.read_text() == "" and board.there("lib/llama.cpp", "home/engine")


@POSIX
def test_the_engines_account_goes_with_its_runtime_and_the_models_stay(board):
    assert board.step(sh.ENGINE_REMOVE, sh.engine_remove_sh)[:2] == (True, "")
    assert board.there("lib/llama.cpp", "home/engine", "libexec/run", "install/llmcf-runtime", UNIT_NAME) == []
    assert ENGINE not in Path(board.p.passwd).read_text() and Path(board.p.group).read_text() == f"{OWN}:x:990:\n"
    said = board.log.read_text()
    assert said.index(f"disable --now {UNIT_NAME}") < said.index("daemon-reload") < said.index("pkill")
    assert f"-group {engine_place.USERS} -exec chgrp -h {OWN} " in said and f"-user {ENGINE} -exec chown" in said
    assert board.there("models/small.gguf", "models/more/big one.gguf", "deploy", "person") and OWN in \
        Path(board.p.passwd).read_text()
    facts = board.facts()
    shown = ba.lines(ba.Overview(PERSON, ba.BoardAccounts(), None, False, False), "en")
    assert "belong to whom" not in "\n".join(shown)
    assert facts.accounts.engine == "none" and not any(k.startswith("engine") for k in facts.pieces)
    assert board.step(sh.ENGINE_REMOVE, sh.engine_remove_sh)[:2] == (True, ""), "a step that broke off can run again"


@POSIX
@pytest.mark.parametrize("case, reason", [("bundle", "engine-used"), ("foreign", "engine-foreign"),
                                          ("stays", "engine-keep")])
def test_the_engines_account_stays_when_it_must(board, case, reason):
    if case == "bundle":
        (board.base / "install/b1").mkdir()
        (board.base / "install/b1/journal").write_text(f"1\tuser-created\t{ENGINE}\n", encoding="utf-8")
    elif case == "foreign":
        passwd = Path(board.p.passwd)
        passwd.write_text(passwd.read_text().replace(engine_place.ENGINE_COMMENT, "somebody"), encoding="utf-8")
    else:
        board.stub("userdel", "exit 8")
        board.stub("sleep", "exit 0")
    assert board.step(sh.ENGINE_REMOVE, sh.engine_remove_sh)[:2] == (False, reason)
    assert board.there("lib/llama.cpp", "home/engine", "install/llmcf-runtime")
    if case != "stays":
        assert board.log.read_text() == "" and board.unit.exists(), "nothing changes before every check passed"


@POSIX
@PROC
def test_somebodys_own_program_of_the_runtime_is_never_ended(board):
    # the stand-in keeps the name "sleep": where the coreutils are one program (Ubuntu 26.04) it picks its tool by the
    # name it was started under, and a copy under another name exits at once
    program = board.base / "lib/llama.cpp/0123456789abcdef/bin/sleep"
    shutil.copy2(shutil.which("sleep") or "/bin/sleep", program)
    running = subprocess.Popen([str(program), "60"])
    try:
        deadline = time.monotonic() + 10
        while os.path.realpath(f"/proc/{running.pid}/exe") != os.path.realpath(program):
            assert running.poll() is None and time.monotonic() < deadline, "the stand-in program does not run"
            time.sleep(0.05)
        assert board.step(sh.ENGINE_REMOVE, sh.engine_remove_sh)[:2] == (False, "engine-running")
        assert board.log.read_text() == "" and running.poll() is None
    finally:
        running.kill()
        running.wait()


@POSIX
def test_exactly_the_named_models_go(board):
    done, _reason, text = board.step(sh.MODELS_REMOVE, sh.models_remove_sh, "more/big one.gguf", "gone.gguf",
                                     "../passwd", "more/../../passwd")
    assert done and [line for line in text.splitlines() if line.startswith("model=")] == [
        "model=1 removed", "model=2 gone", "model=3 gone", "model=4 gone"]
    assert board.there("passwd", "models/small.gguf", "models/more/big one.gguf") == ["passwd", "models/small.gguf"]


@POSIX
def test_a_folder_swapped_for_a_link_leads_nowhere_else(board):
    (board.base / "other").mkdir()
    (board.base / "other/x.gguf").write_text("the person's", encoding="utf-8")
    (board.models / "swapped").symlink_to(board.base / "other")
    (board.models / "x.gguf").symlink_to(board.base / "other/x.gguf")
    text = board.step(sh.MODELS_REMOVE, sh.models_remove_sh, "swapped/x.gguf", "x.gguf")[2]
    assert "model=1 gone" in text and "model=2 gone" in text and board.there("other/x.gguf")


@POSIX
@PROC
def test_a_model_a_program_uses_stays(board):
    with open(board.models / "small.gguf", "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ):
        assert "model=1 inuse" in board.step(sh.MODELS_REMOVE, sh.models_remove_sh, "small.gguf")[2]
    assert board.there("models/small.gguf")


@POSIX
def test_the_sign_in_account_goes_with_a_bundles_rule_for_it(board):
    assert gate.remove_own_account(board.run, SECRET, paths=board.b) == (True, "")
    assert board.there("deploy", f"keys/{OWN}", f"sudoers/{gate.sudoers_name(OWN)}", "sudoers/bundle", "person") == []
    assert "Match User" not in (board.base / "sshd_config").read_text() and board.there("models/small.gguf")


def test_no_step_of_the_removal_is_on_the_board():
    from orchestrator.runtime.device import board_ops
    texts = (gate.render_gate(), board_ops.render_root_helper(), board_ops.own_sudoers_text(),
             board_ops.sudoers_text(PERSON))
    for verb in (sh.FACTS, sh.ENGINE_REMOVE, sh.MODELS_REMOVE):
        assert not any(verb in text for text in texts)
        assert verb in str(gate.script(verb))


# --- the answer and the plan -------------------------------------------------------------------------------------

def _facts(deploy="ours", engine="ours", more=""):
    found = ar.parse(f"account={OWN} {deploy}\naccount={ENGINE} {engine}\n{more}")
    assert found is not None
    return found


def test_strange_answers_are_left_out():
    found = _facts(more="piece=elsewhere 3\npiece=deploy-home x\nmodel=5 /etc/passwd\nmodel=5 ../x\nmodel=5 a//b\n"
                        "model=5 a\tb\nmodel=5 a/./b\nmodel=7 ok.gguf\npiece=engine-home 2\n")
    assert found.pieces == {"engine-home": 2048} and found.models == (("ok.gguf", 7),)
    assert ar.parse("llmcf-root: refused") is None


def test_the_plan_names_every_piece_in_both_languages():
    facts = _facts(more="".join(f"piece={p} 1\n" for p in sh.PIECES) + "model=5 a/b.gguf\n")
    for lang in ("en", "de"):
        seen = set()
        for what in ar.WHAT:
            plan = ar.plan_for(what, facts, lang)
            assert plan.mode_offered == ("permanent",)
            seen |= {i.full_path for i in plan.items}
            for item in plan.items:
                assert "boards.accounts." not in item.speaking_name + item.what
        assert seen == {*sh.PIECES.values(), "/var/lib/llmcf/models/a/b.gguf"}
    bare = ar.plan_for(ar.ENGINE_ACCOUNT, _facts())
    assert [i.full_path for i in bare.items] == [sh.PIECES["engine-home"]], "an account without its folder"
    assert ar.plan_for(ar.DEPLOY, _facts("none")) is None and ar.plan_for(ar.MODELS, facts=_facts()) is None


@pytest.mark.parametrize("what, facts, kind", [
    (ar.DEPLOY, _facts("foreign"), "own-foreign"), (ar.ENGINE_ACCOUNT, _facts(engine="foreign"), "engine-foreign"),
    (ar.ENGINE_ACCOUNT, _facts(more="use=llmcf-runtime\nuse=b1\nuse=b2\n"), "engine-used")])
def test_no_plan_for_what_must_stay(what, facts, kind):
    with pytest.raises(ar.RemovalRefused) as refused:
        ar.plan_for(what, facts)
    assert refused.value.kind == kind
    assert ("b1, b2" in refused.value.text("en")) is (kind == "engine-used")


@pytest.mark.parametrize("lang", ["en", "de"])
def test_every_refusal_has_its_sentence(lang):
    for kind in (*ar.KINDS, *sh.REASONS, "sudo"):
        text = ar.RemovalRefused(kind, reason="why", user=PERSON, bundles=("b1",)).text(lang)
        assert text and "boards.accounts" not in text and "{" not in text


# --- the person's step -------------------------------------------------------------------------------------------

@pytest.fixture
def home(tmp_path, board, monkeypatch):
    """A state folder with the board of `board`, which the framework signs in to as its own account. `did` is the
    order of what happened; pairing and the sign-in with the key are stand-ins that answer `pairs` and `signs_in`."""
    paramiko = pytest.importorskip("paramiko")
    from orchestrator.runtime.device import person_steps
    from orchestrator.runtime.device.trusted import TrustedDevices
    state = tmp_path / "state"
    state.mkdir()
    key = paramiko.ECDSAKey.generate()
    device = trusted(state, "192.0.2.7", label="Kitchen", key=key)
    store = TrustedDevices(state)
    rows = store._read(store.path)
    rows[device.device_id]["user"] = OWN
    store._write(store.path, rows)
    framework = Framework(state)
    bp.store(framework.secrets_manager, device.device_id, "Own-Password-1")
    board_root.use_vault_of(framework, state)
    h = SimpleNamespace(state=state, id=device.device_id, vault=framework.secrets_manager, audit=Audit(), did=[],
                        framework=framework, store=store, board=board, key=key, pairs="restricted", signs_in=True,
                        login=None, person_steps=person_steps)

    def login(_host, _port, user, _state, password, **_kw):
        if h.login is not None:
            raise h.login
        if password != SECRET:
            raise paramiko.AuthenticationException("no")
        assert user == PERSON
        return SimpleNamespace(close=lambda: h.did.append("close"),
                               get_transport=lambda: SimpleNamespace(get_remote_server_key=lambda: h.key))

    def pair(_client, _state, _bundle, **kw):
        assert kw["password"] == SECRET and kw["user"] == PERSON and kw["switch"] is False
        h.did.append("pair")
        if isinstance(h.pairs, Exception):
            raise h.pairs
        return pairing.PairOutcome(h.pairs)

    def signs_in(_host, _port, _state, user=OWN):
        h.did.append(f"sign-in {user}")
        return h.signs_in

    remove = partial(gate.remove_own_account, paths=board.b)
    monkeypatch.setattr(own_sign_in, "person_login", login)
    monkeypatch.setattr(own_sign_in, "signs_in", signs_in)
    monkeypatch.setattr(pairing, "pair", pair)
    monkeypatch.setattr(ar, "ParamikoTransport", lambda _client: SimpleNamespace(run=board.run))
    monkeypatch.setattr(gate, "remove_own_account", lambda *a: h.did.append("remove") or remove(*a))
    monkeypatch.setattr(gate, "finish_own_account", lambda *_a: h.did.append("take back") or (True, ""))
    for name in ("facts_sh", "engine_remove_sh", "models_remove_sh"):
        monkeypatch.setattr(sh, name, partial(getattr(sh, name), board.p, board.b, str(board.unit)))

    def removal(user=PERSON, password=SECRET, via="cli"):
        return ar.BoardRemoval(state, h.id, "192.0.2.7", 22, user, password, via=via, audit=lambda: h.audit, lang="en")
    h.removal = removal
    return h


def _deployed(home, **facts):
    DeviceRuntimeStore(home.state, home.id).save_record({"build_id": "a" * 64, "board_place": True,
                                                         "own_account": True, **facts})


def _go(home, what, ticked=None):
    removal = home.removal()
    plan = removal.look(what)
    chosen = plan if ticked is None else deletion.choose(plan, ticked)
    assert chosen is not None
    return removal.remove(what, deletion.accept(chosen, "cli"))


@POSIX
def test_the_sign_in_account_goes_only_after_the_persons_one_works(home):
    _deployed(home)
    done = _go(home, ar.DEPLOY)
    assert [d for d in home.did if d != "close"] == ["pair", f"sign-in {PERSON}", "remove"]
    assert len(done.result.done) == 4 and PERSON in done.notes[0] and len(done.notes) == 1
    assert home.store.get(home.id).user == PERSON and home.store.key_tier(home.id) == "root"
    assert not bp.has(home.vault, home.id) and home.store.accounts(home.id)["deploy"] == "none"
    assert DeviceRuntimeStore(home.state, home.id).record()["own_account"] is False
    assert home.audit.tools()[0] == (ar.AUDIT_TOOL, "started") and home.audit.tools()[-1] == (ar.AUDIT_TOOL, "ok")
    said = json.dumps(home.audit.rows, default=str)
    assert SECRET not in said and PERSON not in said and "192.0.2.7" not in said


@POSIX
@pytest.mark.parametrize("case, kind, order", [
    ("declined", "pairing", ["pair"]), ("cannot", "pairing", ["pair"]),
    ("no-login", "sign-in", ["pair", f"sign-in {PERSON}", "take back"]),
    ("record", "record", ["pair", f"sign-in {PERSON}", "take back"])])
def test_a_way_in_that_fails_removes_nothing(home, monkeypatch, case, kind, order):
    from orchestrator.runtime.device import own_pairing
    from orchestrator.utils.ssh_trust import HostKeyError
    home.pairs = {"declined": "password", "cannot": HostKeyError("no sshd")}.get(case, "restricted")
    home.signs_in = case != "no-login"
    if case == "record":
        monkeypatch.setattr(own_pairing, "keep", lambda *_a, **_k: 1 / 0)
    with pytest.raises(ar.RemovalRefused) as refused:
        _go(home, ar.DEPLOY)
    assert refused.value.kind == kind and [d for d in home.did if d != "close"] == order
    assert home.store.get(home.id).user == OWN and bp.has(home.vault, home.id) and home.board.there("deploy")
    assert home.audit.tools()[-1] == (ar.AUDIT_TOOL, "error")


@POSIX
def test_a_removal_that_broke_off_can_be_done_again(home, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(gate, "remove_own_account", lambda *_a: (False, "own-keep"))
        with pytest.raises(ar.RemovalRefused, match="own-keep"):
            _go(home, ar.DEPLOY)
    assert home.store.get(home.id).user == PERSON and bp.has(home.vault, home.id), "the password is still known"
    home.signs_in = False
    with pytest.raises(ar.RemovalRefused):
        _go(home, ar.DEPLOY)
    assert "take back" not in home.did, "the person's account is the only way in now"
    home.signs_in = True
    assert len(_go(home, ar.DEPLOY).result.done) == 4 and not bp.has(home.vault, home.id)


@POSIX
def test_a_vault_that_does_not_forget_is_said(home, monkeypatch):
    monkeypatch.setattr(bp, "forget", lambda *_a: 1 / 0)
    assert "could not be taken out" in _go(home, ar.DEPLOY).notes[1]


@POSIX
def test_the_engines_account_goes_with_the_runtimes_record(home):
    _deployed(home)
    done = _go(home, ar.ENGINE_ACCOUNT)
    assert len(done.result.done) == 5 and len(done.notes) == 1 and "pair" not in home.did
    assert DeviceRuntimeStore(home.state, home.id).record() == {} and home.board.there("deploy", "models")
    assert home.store.accounts(home.id)["engine"] == "none" and home.store.get(home.id).user == OWN
    with pytest.raises(ar.RemovalRefused, match="none"):
        home.removal().look(ar.ENGINE_ACCOUNT)


@POSIX
def test_a_runtime_in_the_persons_home_keeps_its_record(home):
    _deployed(home, board_place=False)
    _go(home, ar.ENGINE_ACCOUNT)
    assert DeviceRuntimeStore(home.state, home.id).record()["board_place"] is False


@POSIX
def test_only_the_ticked_models_go_and_a_changed_list_removes_nothing(home, monkeypatch):
    done = _go(home, ar.MODELS, [1])
    assert done.result.done == ["small.gguf"] and done.result.freed_bytes == 10
    assert home.board.there("models/small.gguf", "models/more/big one.gguf") == ["models/more/big one.gguf"]
    removal = home.removal()
    accepted = deletion.accept(removal.look(ar.MODELS), "cli")
    (home.board.models / "more/big one.gguf").write_text("another one", encoding="utf-8")
    with pytest.raises(deletion.PlanChanged):
        removal.remove(ar.MODELS, accepted)
    assert home.board.there("models/more/big one.gguf")
    accepted = deletion.accept(removal.look(ar.MODELS), "cli")
    monkeypatch.setattr(sh, "models_remove_sh", lambda: f'echo "model=1 inuse"; echo "{sh.MODELS_REMOVE}=installed"')
    kept = removal.remove(ar.MODELS, accepted).result
    assert kept.done == [] and kept.failed == [("more/big one.gguf", "a running program uses it")]
    assert home.audit.tools()[-1] == (ar.AUDIT_TOOL, "error")


@POSIX
def test_an_account_that_changed_meanwhile_is_not_removed(home):
    removal = home.removal()
    accepted = deletion.accept(removal.look(ar.ENGINE_ACCOUNT), "cli")
    home.board.unit.unlink()
    with pytest.raises(deletion.PlanChanged):
        removal.remove(ar.ENGINE_ACCOUNT, accepted)
    assert home.board.there("lib/llama.cpp") and home.audit.rows == []


@POSIX
def test_nothing_goes_without_the_audit_log_or_the_person(home):
    home.audit.works = False
    with pytest.raises(ar.RemovalRefused, match="audit"):
        _go(home, ar.ENGINE_ACCOUNT)
    home.audit.works = True
    plan = home.removal().look(ar.ENGINE_ACCOUNT)
    with pytest.raises(PermissionError):
        home.removal().remove(ar.ENGINE_ACCOUNT, plan)
    with pytest.raises(PermissionError):
        home.removal().remove(ar.ENGINE_ACCOUNT, deletion.accept(plan, "framework"))
    for via in ("tool", "mcp", "framework"):
        with pytest.raises(PermissionError):
            home.removal(via=via)
    assert home.board.there("lib/llama.cpp")
    with pytest.raises(ValueError):
        home.removal().look("everything")


def test_the_login_is_the_persons_on_exactly_this_board(home):
    import paramiko
    for user in ("root", OWN, ENGINE, "", "a b", "-x"):
        with pytest.raises(ar.RemovalRefused, match="user"):
            home.removal(user=user)
    with pytest.raises(ar.RemovalRefused, match="login"):
        home.removal(password="wrong").look(ar.DEPLOY)
    from orchestrator.utils.ssh_trust import HostKeyChanged
    for error, kind in ((ConnectionRefusedError("no"), "unreachable"),
                        (HostKeyChanged("192.0.2.7", 22), "host_key_changed")):
        home.login = error
        with pytest.raises(home.person_steps.BoardStepError) as stopped:
            home.removal().look(ar.DEPLOY)
        assert stopped.value.kind == kind
    home.login, home.key = None, paramiko.ECDSAKey.generate()
    with pytest.raises(home.person_steps.BoardStepError) as stopped:
        home.removal().look(ar.DEPLOY)
    assert stopped.value.kind == "other_device" and home.did == ["close"]


# --- the command line --------------------------------------------------------------------------------------------

@pytest.fixture
def llmcf(home, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli
    from orchestrator.runtime.profile import ProfileStore, parse_profile
    ProfileStore(home.state).save_device(home.id, parse_profile("SCHEMA=2\nOS=linux\nARCH=aarch64\n"),
                                         label="Kitchen", address="192.0.2.7")
    home.terminal = True
    monkeypatch.setattr(cli, "_state_dir", lambda ctx: home.state)
    monkeypatch.setattr(cli, "_device_audit", lambda ctx, state_dir: home.audit)
    monkeypatch.setattr(cli, "_interactive", lambda: home.terminal)

    def call(*args, **kwargs):
        done = CliRunner().invoke(cli.cli, ["device", "accounts", "remove", "Kitchen", *args], **kwargs)
        return SimpleNamespace(code=done.exit_code, text=" ".join(done.output.split()))
    return call


@POSIX
def test_the_cli_shows_the_list_and_removes_only_after_a_yes(home, llmcf):
    done = llmcf("engine", "--user", PERSON, input=f"{SECRET}\n\n")   # Enter is No
    assert done.code == 0 and "Nothing was deleted" in done.text and SECRET not in done.text
    assert home.board.there("lib/llama.cpp") and home.audit.rows == []
    done = llmcf("engine", input=f"{PERSON}\n{SECRET}\ny\n")
    assert done.code == 0 and "are gone" in done.text and not home.board.there("lib/llama.cpp")
    done = llmcf("engine", "--user", PERSON, input=f"{SECRET}\n")
    assert done.code == 0 and "Nothing of this" in done.text
    done = llmcf("models", "--user", PERSON, input=f"{SECRET}\n2\ny\n")
    assert done.code == 0 and home.board.there("models/small.gguf", "models/more/big one.gguf") == [
        "models/more/big one.gguf"]
    done = llmcf("deploy", "--user", PERSON, input=f"{SECRET}\ny\n")
    assert done.code == 0 and f"your account {PERSON}" in done.text and home.store.get(home.id).user == PERSON


@POSIX
def test_the_cli_says_why_nothing_was_done(home, llmcf):
    assert "not root" in llmcf("deploy", "--user", "root").text
    done = llmcf("deploy", "--user", PERSON, input="wrong\n")
    assert done.code == 1 and "did not take your account" in done.text
    home.login = ConnectionRefusedError("no")
    assert llmcf("deploy", "--user", PERSON, input=f"{SECRET}\n").code == 1
    home.terminal = False
    done = llmcf("deploy", "--user", PERSON)
    assert done.code == 1 and "at a terminal" in done.text and home.did.count("pair") == 0


# --- the Boards window -------------------------------------------------------------------------------------------

@pytest.fixture
def window(home, qapp, monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui import boards_window, deletion_dialog
    from tests.test_boards_window import Boxes, stored, wait
    home.framework.tool_registry = SimpleNamespace(audit=home.audit)
    stored(home.state, device_id=home.id, label="Kitchen", ssh_user=OWN)
    dialog = boards_window.BoardsWindow(home.framework, lang="en")
    dialog.reload()
    dialog.select(home.id)
    home.boxes, home.plans, home.yes = Boxes(monkeypatch), [], True

    def asked(_parent, plan, **kw):
        home.plans.append((plan, kw))
        chosen = deletion.choose(plan, [0]) if kw["multiple"] else plan
        return deletion.accept(chosen, "gui") if home.yes and chosen is not None else None
    monkeypatch.setattr(deletion_dialog, "ask_deletion", asked)

    def pick(what, given=(PERSON, SECRET)):
        from PySide6.QtWidgets import QComboBox, QLineEdit

        def fill(form):
            action = form.findChild(QComboBox, "cmb_boards_accounts_action")
            if action is not None:
                action.setCurrentIndex(action.findData(f"remove_{what}"))
                return True
            fields = [form.findChild(QLineEdit, f"txt_boards_accounts_{name}") for name in ("user", "secret")]
            assert fields[1].echoMode() == QLineEdit.EchoMode.Password
            for field, value in zip(fields, given or ("", "")):
                field.setText(value)
            return given is not None
        monkeypatch.setattr(boards_window, "_exec", fill)
        dialog.buttons["btn_boards_accounts"].click()
        wait(qapp, dialog)
        return home.boxes.asked[-1].text if home.boxes.asked else ""
    yield pick
    dialog.deleteLater()
    qapp.processEvents()


@POSIX
def test_the_window_removes_after_the_list_and_the_yes(home, window):
    home.yes = False
    window(ar.ENGINE_ACCOUNT)
    assert len(home.plans) == 1 and not home.plans[0][1]["multiple"] and home.board.there("lib/llama.cpp")
    home.yes = True
    assert "are gone" in window(ar.ENGINE_ACCOUNT) and not home.board.there("lib/llama.cpp")
    assert "Deleted" in window(ar.MODELS) or home.plans[-1][1]["multiple"]
    assert home.board.there("models/small.gguf", "models/more/big one.gguf") == ["models/small.gguf"]
    assert f"your account {PERSON}" in window(ar.DEPLOY) and home.store.get(home.id).user == PERSON
    assert {row["actor"] for row in home.audit.rows if row["tool"] == ar.AUDIT_TOOL} == {"gui"}


@POSIX
def test_the_window_says_why_nothing_was_done(home, window, monkeypatch):
    assert window(ar.DEPLOY, None) == "" and home.did == []   # Cancel
    assert "not root" in window(ar.DEPLOY, ("root", SECRET))
    assert "did not take your account" in window(ar.DEPLOY, (PERSON, "wrong"))
    with monkeypatch.context() as patch:
        patch.setattr(ar.BoardRemoval, "remove", lambda *_a: (_ for _ in ()).throw(deletion.PlanChanged()))
        assert window(ar.DEPLOY) == ui_text("deletion.changed", "en")
    home.login = ConnectionRefusedError("no")
    window(ar.DEPLOY)
    assert home.board.there("deploy") and home.store.get(home.id).user == OWN
