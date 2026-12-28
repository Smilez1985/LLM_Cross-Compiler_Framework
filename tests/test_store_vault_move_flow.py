"""The person's way through the move of their vault into the store service llmcf-store, part (3e-3) of step 3 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts; decision round 160): the move is offered only where it can
happen, a process that runs meanwhile follows it, the old vault takes no change any more, its files go only with the
person's yes to their deletion plan, and both moves share one window with a no kept for each.

A real vault on each side: the person's own SecretsManager behind the framework's vault object and a SecretHost reached
in this process, with the real marker in the person's folder at it."""

import json
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.Core.secret_hosts import framework_hosts
from orchestrator.store_service import client, marker, move_flow, secrets_client, vault_move_flow
from orchestrator.store_service.secret_store import HOSTS_FILE, SecretHost
from orchestrator.store_service.vault_switch import framework_vault, in_service
from tests.test_edge_store import Audit
from tests.test_store_move_flow import _cli_at_start, _until
from tests.test_store_vault_move import GH, HF, RECORD, call_for, moved_vault

CUSTOM = "cred/custom/api_key@0123456789abcdef"


class Config(dict):
    def __init__(self, state: Path):
        super().__init__()
        self.user_state_dir = str(state)
        self.config_dir = None


@pytest.fixture
def here(tmp_path, memory_keyring, monkeypatch):
    """The service set up and answering on this computer; the person's folder at it is data/alice."""
    host = SecretHost(tmp_path / "data")
    folder = tmp_path / "data" / "alice"
    call = call_for(host, folder)
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(client, "supported_here", lambda: True)
    monkeypatch.setattr(client, "account_present", lambda: True)
    monkeypatch.setattr(client, "call", call)
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(marker, "own_name", lambda: folder.name)
    monkeypatch.setattr(marker.protocol, "default_data_root", lambda: folder.parent)
    monkeypatch.setattr(move_flow, "why_not", lambda framework: "not in this test")   # only the vault's move is due

    def framework(fill=True):
        config = Config(tmp_path / "state")
        vault = framework_vault(tmp_path / "state", hosts_of=framework_hosts(config))
        assert vault.initialize(), vault.storage_error
        if fill:
            assert vault.set_secret("hf_token", HF) and vault.set_secret("github_token", GH)
            assert vault.set_record("cred/openai/api_key", RECORD)
        return SimpleNamespace(config=config, secrets_manager=vault, logger=None, rag_manager=None,
                               tool_registry=SimpleNamespace(audit=Audit()))
    yield SimpleNamespace(framework=framework, host=host, folder=folder, state=tmp_path / "state", call=call,
                          keyring=memory_keyring)
    host.close()


def trash_of(here):
    from orchestrator.Core.trash import Trash
    return Trash(here.state)


def test_the_move_is_offered_only_where_it_can_happen(here, monkeypatch):
    fw = here.framework()
    offered = vault_move_flow.offer(fw)
    assert offered is not None and offered.count == 3 and offered.file == str(here.state / "secrets.store")
    assert vault_move_flow.old_copy_plan(fw) is None, "nothing is offered for deletion before the move"

    def silent(op, **fields):
        raise client.StoreUnavailable("nobody listens")
    monkeypatch.setattr(client, "call", silent)
    assert vault_move_flow.offer(fw) is None and "does not answer" in vault_move_flow.why_not(fw)
    monkeypatch.setattr(client, "call", here.call)
    closed: Any = SimpleNamespace(secrets_manager=SimpleNamespace(storage_error=RuntimeError("no keyring")))
    assert "cannot be opened" in vault_move_flow.why_not(closed)
    memory: Any = SimpleNamespace(secrets_manager=SimpleNamespace(storage_error=None, load_error=None,
                                                                  storage_mode="ephemeral"))
    assert "nothing to move" in vault_move_flow.why_not(memory)
    monkeypatch.setattr(client, "account_present", lambda: False)
    with pytest.raises(vault_move_flow.NoMove, match="not set up"):
        vault_move_flow.run_move(fw)


def test_after_the_move_every_holder_of_the_vault_uses_the_service(here):
    """One vault object for the life of the process: a part that kept it from before the move is moved with it."""
    fw = here.framework()
    kept = fw.secrets_manager
    phases = []
    done = vault_move_flow.run_move(fw, lambda phase, n, total: phases.append(phase))
    assert done["count"] == 3 and set(phases) == {"send", "write", "check"}
    assert vault_move_flow.moved(fw) and in_service(kept) and kept.values_stay_in_service
    assert set(kept.list_secrets()) == {"hf_token", "github_token", "cred/openai/api_key"}
    with pytest.raises(secrets_client.SecretStaysInService):
        kept.get_secret("hf_token")
    old = (here.state / "secrets.store").read_bytes()
    assert kept.set_secret("web_search_tavily_key", "tvly-" + "d" * 32)
    assert moved_vault(here.host).manager.get_secret("web_search_tavily_key")
    assert (here.state / "secrets.store").read_bytes() == old, "the old vault is never written again"
    assert "already" in vault_move_flow.why_not(fw)


def test_another_running_process_follows_the_move_and_never_changes_the_old_vault(here):
    fw = here.framework()
    other = here.framework(fill=False).secrets_manager   # e.g. the MCP server, started before the move
    assert other.get_secret("hf_token") == HF
    own = other._now
    vault_move_flow.run_move(fw)
    assert own.set_secret("hf_token", "changed") is False and own.delete_secret("github_token") is False
    assert own.rotate_key() is False and own.get_secret("hf_token") == HF
    assert other.delete_secret("github_token") and in_service(other)
    assert "github_token" not in fw.secrets_manager.list_secrets()


def test_a_change_that_waited_for_the_move_lands_in_the_service_with_its_host(here):
    """A sign-in renewed by another process while the vault moves: it waits for the lock, the own vault refuses it, and
    the service gets it with the host it was stored for."""
    fw = here.framework()
    other = here.framework(fill=False).secrets_manager
    waiting = threading.Event()
    results = []
    lock, own = other._now._vault_lock, other._now

    def announced():
        waiting.set()
        return lock()
    own._vault_lock = announced

    def renew():
        results.append(other.set_record(CUSTOM, RECORD, origin="http://inference.example.com:8000"))
    thread = threading.Thread(target=renew)

    def progress(phase, done, total):
        if phase == "check" and not thread.is_alive() and not results:
            thread.start()
            assert waiting.wait(30)
    vault_move_flow.run_move(fw, progress)
    thread.join(60)
    assert results == [True] and moved_vault(here.host).manager.get_record(CUSTOM)["secret"] == RECORD["secret"]
    hosts = json.loads((here.folder / HOSTS_FILE).read_text(encoding="utf-8"))
    assert hosts[CUSTOM] == ["inference.example.com:8000"]


def test_a_vault_whose_place_is_not_known_is_read_but_not_changed(here):
    from orchestrator.store_service.marker import OWN, UNKNOWN, Where
    places = [Where(OWN, "not moved")]
    vault = framework_vault(here.state, where=lambda: places[-1])
    assert vault.initialize() and vault.set_secret("note", "text")
    places.append(Where(UNKNOWN, "no answer"))
    assert vault.get_secret("note") == "text" and not in_service(vault)
    assert vault.set_secret("note", "other") is False and vault.get_secret("note") == "text"


def test_a_failed_move_leaves_the_own_vault_in_use_and_is_no_answer(here, monkeypatch):
    fw = here.framework()

    def broken(op, **fields):
        if op == "secrets.move_finish":
            raise client.StoreRefused("move_failed", "the disk is full")
        return here.call(op, **fields)
    monkeypatch.setattr(client, "call", broken)
    with pytest.raises(vault_move_flow.VaultMoveFailed):
        vault_move_flow.run_move(fw)
    assert not vault_move_flow.moved(fw) and fw.secrets_manager.get_secret("hf_token") == HF
    assert fw.secrets_manager.set_secret("note", "still mine")
    assert vault_move_flow.due_at_start(fw), "a move that failed is offered again"


# --- the old vault ----------------------------------------------------------------------------------------------------

def test_the_old_vault_goes_only_with_the_persons_yes_and_its_audit(here):
    fw = here.framework()
    (here.state / "auth.json").write_text("{}", encoding="utf-8")
    vault_move_flow.run_move(fw)
    plan = vault_move_flow.old_copy_plan(fw)
    assert plan is not None
    assert "secrets.store" in {i.file_name for i in plan.items} <= {"secrets.store", "secrets-audit.log"}
    assert all(i.kind == vault_move_flow.KIND for i in plan.items)
    with pytest.raises(PermissionError):
        vault_move_flow.delete_old_copy(fw, plan, audit=Audit())
    with pytest.raises(PermissionError):   # Ditto's window is no person's deletion of the vault
        vault_move_flow.delete_old_copy(fw, accept(plan, "framework"), trash=trash_of(here), audit=Audit())
    with pytest.raises(RuntimeError, match="audit log"):
        vault_move_flow.delete_old_copy(fw, accept(plan, "cli"), trash=trash_of(here), audit=None)
    store = here.state / "secrets.store"
    text = store.read_bytes()
    store.write_bytes(text + b" ")
    with pytest.raises(PlanChanged):
        vault_move_flow.delete_old_copy(fw, accept(plan, "cli"), trash=trash_of(here), audit=Audit())
    store.write_bytes(text)
    audit = Audit()
    keys = dict(here.keyring.store)
    result = vault_move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=audit)
    assert result.done and not store.exists() and audit.entries[0]["outcome"] == "old_copy_deleted"
    assert (here.state / "auth.json").is_file(), "the accounts of the sign-ins are still in use"
    assert len(here.keyring.store) < len(keys), "its key left the keyring with it"
    assert vault_move_flow.old_copy_plan(fw) is None


def test_a_restored_old_vault_still_opens(here):
    from orchestrator.Core.secrets_manager import SecretsManager
    fw = here.framework()
    vault_move_flow.run_move(fw)
    trash = trash_of(here)
    plan = vault_move_flow.old_copy_plan(fw)
    assert plan is not None
    result = vault_move_flow.delete_old_copy(fw, accept(plan, "gui", "trash"), trash=trash, audit=Audit())
    assert result.done and len(result.trash_ids) == len(plan.items) and not (here.state / "secrets.store").exists()
    for entry in result.trash_ids:
        trash.restore(entry, "gui")
    again = SecretsManager(here.state)
    assert again.initialize() and again.get_secret("hf_token") == HF, "the key stays while the file is in the trash"


def test_the_old_vault_stays_while_another_program_changes_it(here):
    from orchestrator.utils.file_lock import file_lock
    fw = here.framework()
    vault_move_flow.run_move(fw)
    plan = vault_move_flow.old_copy_plan(fw)
    assert plan is not None
    with file_lock(here.state / "secrets.store.lock"):
        with pytest.raises(RuntimeError, match="still in use"):
            vault_move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=Audit(), lock_wait=0.1)
    assert (here.state / "secrets.store").is_file()


# --- the command line -------------------------------------------------------------------------------------------------

VAULT_AT_START = "Your vault can move into the store service llmcf-store now"


def test_the_command_line_moves_with_the_persons_answers(here, monkeypatch):
    from tests.test_doctor_fixes import run_cli
    fw = here.framework()
    _, out = run_cli(fw, monkeypatch, "secrets", "delete-old")
    assert "did not move" in out
    _, out = run_cli(fw, monkeypatch, "secrets", "move")
    assert "Nothing was moved" in out and not vault_move_flow.moved(fw), "without a terminal nothing is asked"
    _, out = run_cli(fw, monkeypatch, "secrets", "move", terminal=True, answer="n\n")
    assert "Nothing was moved" in out and vault_move_flow.declined_at_start()
    _, out = run_cli(fw, monkeypatch, "secrets", "move", terminal=True, answer="y\ny\npermanent\ny\n")
    assert "3 secret(s) checked" in out and "Deleted: secrets.store (old vault)" in out and HF not in out
    assert vault_move_flow.moved(fw) and not (here.state / "secrets.store").exists()
    _, out = run_cli(fw, monkeypatch, "secrets", "delete-old")
    assert "no old vault" in out
    result, out = run_cli(fw, monkeypatch, "secrets", "move")
    assert "already" in out and result.exit_code == 0
    _, out = run_cli(fw, monkeypatch, "secrets", "list")
    assert "hf_token" in out


def test_both_moves_begin_at_a_terminal_each_with_its_own_no(here, monkeypatch):
    fw = here.framework()
    order = []
    monkeypatch.setattr(move_flow, "why_not", lambda framework: "")
    from orchestrator import cli as cli_module
    monkeypatch.setattr(cli_module, "_run_move_cli",
                        lambda ctx: order.append("knowledge") or move_flow.decline_at_start() or True)
    real = cli_module._run_vault_move_cli
    monkeypatch.setattr(cli_module, "_run_vault_move_cli", lambda ctx: order.append("vault") or real(ctx))
    _, out = _cli_at_start(fw, monkeypatch, "secrets", "list")
    assert order == [] and VAULT_AT_START not in out, "a script, Ditto or a pipe is never asked"
    _, out = _cli_at_start(fw, monkeypatch, "secrets", "list", terminal=True, answer="y\nn\n")
    assert order == ["knowledge", "vault"] and VAULT_AT_START in out and vault_move_flow.moved(fw)
    assert move_flow.declined_at_start() and not vault_move_flow.declined_at_start()


def test_the_command_that_moves_and_the_servers_never_begin_it_at_start(here, monkeypatch):
    import click

    from orchestrator import cli as cli_module
    fw = here.framework()
    monkeypatch.setattr(cli_module, "_interactive", lambda: True)
    monkeypatch.setattr(cli_module, "_output_at_terminal", lambda: True)
    began = []
    monkeypatch.setattr(cli_module, "_run_vault_move_cli", lambda ctx: began.append(ctx) or True)
    ctx = cli_module.FrameworkContext()
    ctx.framework_manager = fw  # type: ignore[assignment] - the test's framework
    root = click.Context(cli_module.cli, info_name="llm-cli")
    for group, command, begins in (("mcp", "serve", 0), ("acp", "acp", 0), ("secrets", "move", 0),
                                   ("secrets", "list", 1)):
        parent = click.Context(click.Group(group), parent=root, info_name=group)
        with click.Context(click.Command(command), parent=parent, info_name=command):
            cli_module._offer_move_at_start(ctx)
        assert len(began) == begins


# --- the window -------------------------------------------------------------------------------------------------------

def test_one_window_offers_both_moves_and_keeps_a_no_for_each(qapp, here, monkeypatch):
    from PySide6.QtWidgets import QWidget

    from orchestrator.gui.knowledge_move_dialog import KNOWLEDGE, VAULT, KnowledgeMoveDialog, offer_move_at_start
    fw = here.framework()
    offered = move_flow.MoveOffer(store="qdrant-edge", own_bytes=1, download_needed=False,
                                  download_gb=0.0, old_snapshots=[])
    ran = []
    monkeypatch.setattr(move_flow, "why_not", lambda framework: "")
    monkeypatch.setattr(move_flow, "offer", lambda framework: offered)
    monkeypatch.setattr(move_flow, "run_move", lambda framework, progress=None: ran.append("knowledge"))

    class Window(QWidget):   # the main window: a widget with its framework
        framework = fw
    window = Window()
    seen = []

    def only_the_vault(self):
        seen.append(self)
        assert not self.ticks[KNOWLEDGE].isHidden() and self.at_start.text().count("move into") == 1
        self.ticks[KNOWLEDGE].setChecked(False)
        self.btn_start.click()
        _until(qapp, lambda: self._token is None and bool(self.result_label.text()))
        assert "your vault is kept in llmcf-store now (3" in self.result_label.text()
        assert not self.old_buttons[VAULT].isHidden() and self.btn_old.isHidden()
        return 0
    monkeypatch.setattr(KnowledgeMoveDialog, "exec", only_the_vault)
    assert offer_move_at_start(window, lang="en") is None
    assert len(seen) == 1 and ran == [] and vault_move_flow.moved(fw)
    assert move_flow.declined_at_start(), "the move left out is a no to that move"
    assert not vault_move_flow.declined_at_start()


def test_the_window_closed_without_a_start_is_a_no_to_what_it_showed(qapp, here, monkeypatch):
    from PySide6.QtWidgets import QWidget

    from orchestrator.gui.knowledge_move_dialog import KNOWLEDGE, VAULT, KnowledgeMoveDialog, offer_move_at_start
    fw = here.framework()

    class Window(QWidget):
        framework = fw
    window, shown = Window(), []

    def close_at_once(self):
        shown.append((self.at_start.text(), self.intros[VAULT].text(), self.ticks[KNOWLEDGE].isHidden(),
                      self.ticks[VAULT].isHidden(), self.intro.isHidden()))
        return 0
    monkeypatch.setattr(KnowledgeMoveDialog, "exec", close_at_once)
    assert offer_move_at_start(window, lang="en") is None
    assert "your vault can move" in shown[0][0] and "3 secret(s)" in shown[0][1] and shown[0][2:] == (True,) * 3
    assert vault_move_flow.declined_at_start() and not move_flow.declined_at_start(), "it was not asked"
    offer_move_at_start(window, lang="en")
    assert len(shown) == 1


def test_the_secrets_page_offers_the_move_and_after_it_the_old_vault(qapp, here, monkeypatch):
    from orchestrator.gui.knowledge_move_dialog import KnowledgeMoveDialog
    from orchestrator.gui.signin_windows import SecretsWindow
    from tests.test_deletion_dialog import answer_dialog, boxes
    fw = here.framework()
    told = boxes(monkeypatch)
    window = SecretsWindow(fw, lang="en")
    try:
        window.reload()
        _until(qapp, lambda: not window.worker.busy)
        assert not window.btn_move.isHidden() and window.btn_delete_old.isHidden()

        def start_and_wait(self):
            self.btn_start.click()
            _until(qapp, lambda: self._token is None and bool(self.result_label.text()))
            return 0
        monkeypatch.setattr(KnowledgeMoveDialog, "exec", start_and_wait)
        window.btn_move.click()
        _until(qapp, lambda: not window.worker.busy)
        assert vault_move_flow.moved(fw) and window.btn_move.isHidden() and not window.btn_delete_old.isHidden()
        shown = answer_dialog(monkeypatch, mode="permanent")
        window.btn_delete_old.click()
        _until(qapp, lambda: not window.worker.busy)
        assert shown and "secrets.store" in shown[0] and "Deleted" in told[-1]
        assert not (here.state / "secrets.store").exists() and window.btn_delete_old.isHidden()
    finally:
        window.close()


def test_mojo_says_where_the_vault_is(here):
    from orchestrator.Core.mojo.checks.store_service import _vault_findings
    fw = here.framework()
    before, = _vault_findings()
    assert "still in the vault in your own account" in before.message and before.steps == ("secrets.move",)
    assert before.fix_hint.endswith("secrets move"), "the command line's text names the command"
    vault_move_flow.run_move(fw)
    after, = _vault_findings()
    assert "3 secret(s)" in after.message
