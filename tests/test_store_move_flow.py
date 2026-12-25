"""The person's way through the move into the store service llmcf-store, part (2d-3a) of step 2 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts; decision round 156): the move is offered only where it can happen,
holds the person's own knowledge base for its whole length, lets the framework follow it, and leaves the old copy in
the person's own folder, which never opens again and which the person deletes with a deletion plan; an old snapshot
kept at the move moves later; Obsidian's settings of the person's own vault are taken along into the vault in the
service (part 2d-3b).

A real knowledge base on each side, as tests/test_store_move.py: the person's own RAGManager and a knowledge host
reached in this process the way client.call reaches the service; where the data are kept is decided by the real
marker in the person's folder at that host."""

import io
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.Core.rag_manager import COLLECTION_NAME, RAGManager
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.store_service import client, marker, move_flow, switch_over
from orchestrator.store_service.knowledge import PersonConfig
from orchestrator.store_service.knowledge_client import ServiceKnowledge
from orchestrator.store_service.move import MARKER
from tests.test_edge_store import Audit
from tests.test_rag import FakeEmbedder, FakeSparse
from tests.test_store_crawl import service  # noqa: F401 - the fixture
from tests.test_store_move import fill

pytestmark = pytest.mark.temp_budget(1536, reason="two Qdrant Edge storages with two collections each")


class OwnConfig(PersonConfig):
    """The settings of the person's own knowledge base (in their own state folder, not in the service)."""
    in_service = False


@pytest.fixture
def here(service, tmp_path, monkeypatch):  # noqa: F811
    """The service set up and answering on this computer; the person's folder at it is the host's folder."""
    monkeypatch.setattr(client, "supported_here", lambda: True)
    monkeypatch.setattr(client, "account_present", lambda: True)
    monkeypatch.setattr(client, "call", service.call)
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(marker, "own_name", lambda: service.folder.name)
    monkeypatch.setattr(marker.protocol, "default_data_root", lambda: service.folder.parent)
    monkeypatch.setattr(switch_over, "knowledge_base", lambda framework: ServiceKnowledge(framework,
                                                                                          call=service.call))
    made = []

    def framework(store="qdrant-edge"):
        config = OwnConfig(tmp_path / "person", tmp_path / "person-models")
        config.update(knowledge_store=store)
        fw = SimpleNamespace(config=config, info=SimpleNamespace(installation_path=str(tmp_path / "inst")),
                             resolve_path=lambda p: Path(str(p)), followed=[])
        rag = RAGManager(fw, embedder=FakeEmbedder(), sparse_embedder=FakeSparse())
        rag.idle_close_seconds = 0
        made.append(rag)
        fw.rag_manager = fill(rag, framework_doc=False)
        fw.tool_registry = SimpleNamespace(audit=Audit())

        def follow():   # as the framework does: the service's knowledge base from here on
            fw.followed.append(True)
            fw.rag_manager = switch_over.knowledge_base(fw)
        fw._follow_move = follow
        return fw
    yield SimpleNamespace(service=service, framework=framework)
    for rag in made:
        rag.close()


def test_the_move_is_offered_only_where_it_can_happen(here, monkeypatch):
    fw = here.framework()
    offered = move_flow.offer(fw)
    assert offered is not None and move_flow.why_not(fw) == ""
    assert offered.store == "qdrant-edge" and offered.own_bytes > 0 and offered.old_snapshots == []
    assert offered.download_needed is False   # the test host's models are there
    fw.config["qdrant_url"] = "http://qdrant.example:6333"
    assert move_flow.offer(fw) is None and "Qdrant server" in move_flow.why_not(fw)
    fw.config.pop("qdrant_url")

    def silent(op, **fields):
        raise client.StoreUnavailable("nobody listens")
    monkeypatch.setattr(client, "call", silent)
    assert move_flow.offer(fw) is None and "does not answer" in move_flow.why_not(fw)
    monkeypatch.setattr(client, "account_present", lambda: False)
    assert "not set up" in move_flow.why_not(fw)
    with pytest.raises(move_flow.NoMove, match="not set up"):
        move_flow.run_move(fw)


def test_the_move_holds_the_old_copy_and_the_old_copy_never_opens_again(here):
    from orchestrator.rag.storage_lock import storage_lock, try_lock
    fw = here.framework()
    rag = fw.rag_manager
    held = []

    def progress(phase, done, total):   # while the move runs, no other program can open the old copy
        lock = storage_lock(rag.storage_dir)
        held.append(not try_lock(lock))
        if not held[-1]:
            lock.release()
    moved = move_flow.run_move(fw, progress)
    assert held and all(held)
    assert (here.service.folder / MARKER).is_file() and moved["points"][COLLECTION_NAME] == 2
    assert fw.followed == [True] and move_flow.moved(fw)
    with pytest.raises(KnowledgeBaseError, match="moved into the store service llmcf-store"):
        rag.chunk_count()
    assert "moved into the store service llmcf-store already" in move_flow.why_not(fw)
    with pytest.raises(move_flow.NoMove, match="already"):
        move_flow.run_move(fw)


def test_an_old_snapshot_kept_at_the_move_moves_later(here):
    fw = here.framework()
    name = fw.rag_manager.create_snapshot("before_move", "a test")
    with pytest.raises(move_flow.NoMove, match="did not move"):
        move_flow.move_old_snapshot(fw, name, "as_is", "gui")
    offered = move_flow.offer(fw)
    assert offered is not None and [s.name for s in offered.old_snapshots] == [name]
    move_flow.run_move(fw)
    assert [s.name for s in move_flow.old_snapshots(fw)] == [name]   # still in the person's own folder
    with pytest.raises(PermissionError):
        move_flow.move_old_snapshot(fw, name, "as_is", "ditto")
    moved = move_flow.move_old_snapshot(fw, name, "as_is", "cli")
    assert moved["moved_as"] == name and name in here.service.kb(fw.config).list_snapshots()
    assert [s.name for s in move_flow.old_snapshots(fw)] == [name]   # it stays until the person deletes it


def test_the_old_copy_is_offered_for_deletion_only_after_the_move(here):
    fw = here.framework()
    fw.rag_manager.create_snapshot("kept", "a test")
    assert move_flow.old_copy_plan(fw) is None   # before the move it IS the knowledge base
    move_flow.run_move(fw)
    plan = move_flow.old_copy_plan(fw)
    names = {i.file_name for i in plan.items}
    assert {"qdrant_edge", "knowledge_corrections.json", "knowledge_store_switch.json"} <= names
    assert "knowledge_snapshots" not in names   # the old snapshots keep their own plan
    assert all(i.kind == "knowledge_store" for i in plan.items) and plan.mode_offered == ("trash", "permanent")
    with pytest.raises(ValueError, match="Not part of"):
        move_flow.old_copy_plan(fw, ["/etc/passwd"])
    with pytest.raises(PermissionError):
        move_flow.delete_old_copy(fw, plan, audit=Audit())   # a plain plan nobody accepted
    with pytest.raises(RuntimeError, match="audit log"):
        move_flow.delete_old_copy(fw, accept(plan, "cli", "permanent"), audit=None)
    with pytest.raises(RuntimeError, match="trash is not available"):
        move_flow.delete_old_copy(fw, accept(plan, "cli", "trash"), audit=Audit())
    accepted = accept(plan, "cli", "permanent")
    (Path(fw.config.user_state_dir) / "qdrant_edge" / "added_later.bin").write_bytes(b"x" * 4096)
    with pytest.raises(PlanChanged):
        move_flow.delete_old_copy(fw, accepted, audit=Audit())
    assert (Path(fw.config.user_state_dir) / "qdrant_edge").is_dir()


def test_the_old_copy_is_not_deleted_while_another_program_holds_it(here):
    from orchestrator.rag.storage_lock import storage_lock, try_lock
    fw = here.framework()
    move_flow.run_move(fw)
    state = Path(fw.config.user_state_dir)
    holder = storage_lock(state / "qdrant_edge")
    assert try_lock(holder)
    try:
        with pytest.raises(RuntimeError, match="still open in another framework program"):
            move_flow.delete_old_copy(fw, accept(move_flow.old_copy_plan(fw), "cli", "permanent"), audit=Audit())
    finally:
        holder.release()
    assert (state / "qdrant_edge").is_dir()


def test_the_old_copy_goes_to_the_trash_or_for_good_as_the_person_chooses(here):
    from orchestrator.Core.trash import Trash
    fw = here.framework()
    move_flow.run_move(fw)
    state = Path(fw.config.user_state_dir)
    plan = move_flow.old_copy_plan(fw)
    edge = next(i for i in plan.items if i.file_name == "qdrant_edge")
    audit, trash = Audit(), Trash(state)
    one = move_flow.old_copy_plan(fw, [edge.full_path])
    result = move_flow.delete_old_copy(fw, accept(one, "gui", "trash"), trash=trash, audit=audit)
    assert result.done and len(result.trash_ids) == 1 and not (state / "qdrant_edge").exists()
    assert audit.entries[0]["outcome"] == "old_copy_deleted" and audit.entries[0]["arguments"]["items"] == 1
    (entry,) = trash.entries()
    assert entry.kind == "knowledge_store"
    rest = move_flow.old_copy_plan(fw)
    assert edge.full_path not in {i.full_path for i in rest.items}
    result = move_flow.delete_old_copy(fw, accept(rest, "cli", "permanent"), audit=audit)
    assert result.done and result.freed_bytes == rest.total_bytes
    assert move_flow.old_copy_plan(fw) is None


def test_the_framework_follows_the_move_and_lets_go_of_the_old_copy(here, monkeypatch):
    from orchestrator.Core.framework import FrameworkManager
    fw = here.framework()
    rag = fw.rag_manager
    closed, attached = [], []

    class Recorder:
        def close(self):
            closed.append(True)
    import orchestrator.Core.archive_recorder as recorder
    monkeypatch.setattr(recorder, "attach_archive", lambda framework: attached.append(framework) or "new")
    stub: Any = SimpleNamespace(rag_manager=rag, config=fw.config, archive_recorder=Recorder(),
                                   logger=SimpleNamespace(info=lambda *a: None, warning=lambda *a: None))
    FrameworkManager._follow_move(stub)
    assert stub.rag_manager is rag  # not moved: nothing changes
    move_flow.run_move(fw)
    FrameworkManager._follow_move(stub)
    assert stub.rag_manager is None and closed == [True] and attached == [stub]
    assert stub.archive_recorder == "new"


def test_the_command_line_moves_with_the_persons_answers(here, monkeypatch):
    from tests.test_doctor_fixes import run_cli
    fw = here.framework()
    name = fw.rag_manager.create_snapshot("before_move", "a test")
    state = Path(fw.config.user_state_dir)
    _, out = run_cli(fw, monkeypatch, "knowledge", "move")   # no terminal: nothing is asked, nothing moves
    assert "Nothing was moved" in out and not move_flow.moved(fw)
    _, out = run_cli(fw, monkeypatch, "knowledge", "move", terminal=True, answer="n\n")
    assert "Nothing was moved" in out and not move_flow.moved(fw)
    # yes to the move, the old snapshot as it is, the old copy's plan looked at and deleted for good
    _, out = run_cli(fw, monkeypatch, "knowledge", "move", terminal=True, answer="y\na\ny\npermanent\ny\n")
    assert "Moved: your knowledge base and Ditto's archive are kept in llmcf-store now" in out
    assert f"Moved into llmcf-store: {name}" in out and "Deleted: qdrant_edge (old copy)" in out
    assert move_flow.moved(fw) and not (state / "qdrant_edge").exists()
    assert fw.tool_registry.audit.entries[-1]["outcome"] == "old_copy_deleted"
    _, out = run_cli(fw, monkeypatch, "knowledge", "move")
    assert "moved into the store service llmcf-store already" in out
    _, out = run_cli(fw, monkeypatch, "knowledge", "snapshots", "list")
    assert "Still in your own folder (1" in out and name in out and "move-old" in out
    _, out = run_cli(fw, monkeypatch, "knowledge", "snapshots", "move-old", name, "--way", "recompute",
                     terminal=True)
    assert f"Moved into llmcf-store: {name} as {name}-2" in out
    _, out = run_cli(fw, monkeypatch, "knowledge", "snapshots", "delete-old", name, terminal=True,
                     answer="permanent\ny\n")
    assert f"Deleted: {name}" in out and move_flow.old_snapshots(fw) == []
    assert name in here.service.kb(fw.config).list_snapshots()   # the service's own is not touched
    _, out = run_cli(fw, monkeypatch, "knowledge", "storage", "delete-old")
    assert "no old copy of your knowledge base" in out


def _until(qapp, done, seconds=60.0):
    import time
    deadline = time.monotonic() + seconds
    while not done() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    assert done()


def test_the_move_window_asks_moves_off_the_gui_thread_and_offers_the_old_copy(qapp, here, monkeypatch):
    from orchestrator.gui.knowledge_move_dialog import KnowledgeMoveDialog
    from tests.test_deletion_dialog import answer_dialog, boxes
    fw = here.framework()
    name = fw.rag_manager.create_snapshot("before_move", "a test")
    told = boxes(monkeypatch)
    dialog = KnowledgeMoveDialog(fw, lang="en")
    try:
        assert "move into the store service llmcf-store" in dialog.intro.text()
        assert dialog.model.isHidden()   # the test host's model is there: no download to say yes to
        assert dialog.table.rowCount() == 1 and dialog.ways[0].currentData() == "keep"   # keep is the default
        dialog.ways[0].setCurrentIndex(dialog.ways[0].findData("as_is"))
        assert dialog.chosen() == [(name, "as_is")] and dialog.btn_old.isHidden()
        dialog.btn_start.click()
        _until(qapp, lambda: dialog._token is None and bool(dialog.result_label.text()))
        assert "Moved: your knowledge base" in dialog.result_label.text()
        assert f"Moved into llmcf-store: {name}" in dialog.result_label.text()
        assert dialog.moved is not None and not dialog.btn_start.isEnabled()
        assert not dialog.btn_old.isHidden()   # the old copy's plan is offered, "No" by default
        shown = answer_dialog(monkeypatch, mode="permanent")
        dialog.btn_old.click()
        assert shown and "qdrant_edge" in shown[0] and "Deleted" in told[-1]
        assert not (Path(fw.config.user_state_dir) / "qdrant_edge").exists() and dialog.btn_old.isHidden()
    finally:
        dialog.close()


def test_the_move_window_needs_the_yes_to_the_services_model(qapp, here, monkeypatch):
    from orchestrator.gui.knowledge_move_dialog import KnowledgeMoveDialog
    fw = here.framework()
    monkeypatch.setattr(ServiceKnowledge, "embedding_download", lambda self: (True, 1.2))
    prepared = []
    monkeypatch.setattr(move_flow, "prepare_model", lambda framework, on_progress=None: prepared.append(1) or True)
    dialog = KnowledgeMoveDialog(fw, lang="en")
    try:
        assert not dialog.model.isHidden() and not dialog.model.isChecked() and "1.2 GB" in dialog.model.text()
        dialog.btn_start.click()
        assert "tick its download first" in dialog.result_label.text() and not move_flow.moved(fw)
        dialog.model.setChecked(True)
        dialog.btn_start.click()
        _until(qapp, lambda: dialog._token is None and "Moved" in dialog.result_label.text())
        assert prepared == [1] and move_flow.moved(fw)
    finally:
        dialog.close()


def test_the_snapshot_window_offers_the_move_and_after_it_the_old_snapshots_and_copy(qapp, here, monkeypatch):
    from PySide6.QtCore import Qt

    from orchestrator.gui import knowledge_move_dialog
    from orchestrator.gui.knowledge_snapshots_window import KnowledgeSnapshotsDialog
    from tests.test_deletion_dialog import answer_dialog, boxes
    fw = here.framework()
    fw.ensure_rag_manager = lambda: fw.rag_manager
    name = fw.rag_manager.create_snapshot("before_move", "a test")
    state = Path(fw.config.user_state_dir)
    told = boxes(monkeypatch)
    opened = []
    monkeypatch.setattr(knowledge_move_dialog, "run_move_dialog",
                        lambda parent, framework, lang=None, snapshots=None:
                        opened.append(snapshots) or (move_flow.run_move(framework) if snapshots is None else
                                                     [move_flow.move_old_snapshot(framework, n, "as_is", "gui")
                                                      for n in snapshots]))
    dialog = KnowledgeSnapshotsDialog(state, framework=fw, lang="en")
    try:
        assert not dialog.btn_move.isHidden() and dialog.old_table.isHidden()
        dialog.btn_move.click()
        assert opened == [None] and move_flow.moved(fw)
        assert dialog.btn_move.isHidden() and not dialog.old_table.isHidden() and dialog.old_table.rowCount() == 1
        assert "Delete the old copy" in dialog.btn_old.text() and not dialog.btn_old.isHidden()
        dialog.btn_old_move.click()   # nothing ticked
        assert "ticked" in told[-1].lower() or told
        old_cell = dialog.old_table.item(0, 0)
        assert old_cell is not None
        old_cell.setCheckState(Qt.CheckState.Checked)
        dialog.btn_old_move.click()
        assert opened[-1] == [name] and name in here.service.kb(fw.config).list_snapshots()
        old_cell = dialog.old_table.item(0, 0)
        assert old_cell is not None
        old_cell.setCheckState(Qt.CheckState.Checked)
        answer_dialog(monkeypatch, mode="permanent")
        dialog.btn_old_snapshots.click()
        assert move_flow.old_snapshots(fw) == [] and dialog.old_table.isHidden()
        dialog.btn_old.click()
        assert not (state / "qdrant_edge").exists() and dialog.btn_old.isHidden()
    finally:
        dialog.close()


def _cli_at_start(framework, monkeypatch, *args, terminal=False, answer=None):
    """A command as at a terminal (or not): the framework booted, then the move at start offered, as
    FrameworkContext.initialize does after the boot."""
    from click.testing import CliRunner
    from rich.console import Console

    from orchestrator import cli as cli_module

    class Ctx(cli_module.FrameworkContext):
        def require_framework(self):
            if self.framework_manager is None:
                self.framework_manager = framework
                cli_module._offer_move_at_start(self)
            return self

    printed = io.StringIO()
    monkeypatch.setattr(cli_module, "console", Console(file=printed, width=500, color_system=None))
    monkeypatch.setattr(cli_module, "_interactive", lambda: terminal)
    monkeypatch.setattr(cli_module, "_output_at_terminal", lambda: terminal)
    result = CliRunner().invoke(cli_module.cli, list(args), obj=Ctx(), input=answer)
    return result, printed.getvalue() + result.output


AT_START = "Your knowledge base can move into the store service llmcf-store now"


def test_the_move_begins_by_itself_at_a_terminal_until_the_person_answers_no(here, monkeypatch, tmp_path):
    """Part (2d-3c): the first command at a terminal begins the move with the move's own questions; never without a
    terminal; Ctrl+C (the end of input) stops the command and is no answer; a no is kept and not asked at start
    again, while `llm-cli knowledge move` still offers it."""
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "state-home"))
    fw = here.framework()
    _, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list")
    assert AT_START not in out and not move_flow.moved(fw), "a script, Ditto or a pipe is never asked"
    result, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list", terminal=True, answer="")
    assert AT_START in out and result.exit_code == 1 and not move_flow.declined_at_start()
    assert not move_flow.moved(fw)
    result, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list", terminal=True, answer="n\n")
    assert AT_START in out and "Nothing was moved" in out and result.exit_code == 0
    assert move_flow.declined_at_start() and not move_flow.moved(fw)
    assert (tmp_path / "state-home" / move_flow.START_RECORD).is_file()   # in the person's own state folder
    _, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list", terminal=True)
    assert AT_START not in out, "a no is not asked at start again"
    _, out = _cli_at_start(fw, monkeypatch, "knowledge", "move", terminal=True, answer="n\n")
    assert "Move your knowledge base into llmcf-store now?" in out and AT_START not in out
    (tmp_path / "state-home" / move_flow.START_RECORD).unlink()
    # yes at start; the old copy's plan is not looked at now
    _, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list", terminal=True, answer="y\nn\n")
    assert AT_START in out and "Moved: your knowledge base and Ditto's archive are kept in llmcf-store now" in out
    assert move_flow.moved(fw) and not move_flow.declined_at_start()
    _, out = _cli_at_start(fw, monkeypatch, "knowledge", "snapshots", "list", terminal=True)
    assert AT_START not in out, "after the move nothing is begun at start"


def test_the_mcp_server_and_the_editors_agent_never_begin_the_move(here, monkeypatch, tmp_path):
    import click

    from orchestrator import cli as cli_module
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "state-home"))
    fw = here.framework()
    monkeypatch.setattr(cli_module, "_interactive", lambda: True)
    monkeypatch.setattr(cli_module, "_output_at_terminal", lambda: True)
    began = []
    monkeypatch.setattr(cli_module, "_run_move_cli", lambda ctx: began.append(ctx) or True)
    ctx = cli_module.FrameworkContext()
    ctx.framework_manager = fw  # type: ignore[assignment] - the test's framework
    root = click.Context(cli_module.cli, info_name="llm-cli")
    for group, command in (("mcp", "serve"), ("acp", "acp"), ("knowledge", "move")):
        parent = click.Context(click.Group(group), parent=root, info_name=group)
        with click.Context(click.Command(command), parent=parent, info_name=command):
            cli_module._offer_move_at_start(ctx)
    assert began == [] and move_flow.due_at_start(fw)
    parent = click.Context(click.Group("knowledge"), parent=root, info_name="knowledge")
    with click.Context(click.Command("status"), parent=parent, info_name="status"):
        cli_module._offer_move_at_start(ctx)
    assert began == [ctx]
    monkeypatch.setattr(cli_module, "_output_at_terminal", lambda: False)   # e.g. `--json | jq`
    with click.Context(click.Command("status"), parent=parent, info_name="status"):
        cli_module._offer_move_at_start(ctx)
    assert began == [ctx]


def test_the_move_window_opens_by_itself_at_the_first_start_of_the_gui(qapp, here, monkeypatch, tmp_path):
    """Part (2d-3c): at the start of the GUI the move's window opens by itself with one line saying so; closed
    without starting the move, that no is kept and the window is not opened at start again; a move started there
    is no no."""
    from PySide6.QtWidgets import QWidget

    from orchestrator.gui import knowledge_move_dialog
    from orchestrator.gui.knowledge_move_dialog import KnowledgeMoveDialog, offer_move_at_start
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "state-home"))
    fw = here.framework()
    class Window(QWidget):   # the main window: a widget with its framework
        framework = fw
    window = Window()
    shown = []

    def close_at_once(self):
        shown.append(self.at_start.text())
        return 0
    monkeypatch.setattr(KnowledgeMoveDialog, "exec", close_at_once)
    assert offer_move_at_start(window, lang="en") is None
    assert shown and "Offered at start after the update" in shown[0] and "Move into llmcf-store..." in shown[0]
    assert move_flow.declined_at_start() and not move_flow.moved(fw)
    assert offer_move_at_start(window, lang="en") is None and len(shown) == 1, "a no is not asked at start again"
    (tmp_path / "state-home" / move_flow.START_RECORD).unlink()

    def start_and_wait(self):
        self.btn_start.click()
        _until(qapp, lambda: self._token is None and bool(self.result_label.text()))
        return 0
    monkeypatch.setattr(KnowledgeMoveDialog, "exec", start_and_wait)
    assert offer_move_at_start(window, lang="en") is not None
    assert move_flow.moved(fw) and not move_flow.declined_at_start()
    opened = []
    monkeypatch.setattr(knowledge_move_dialog, "KnowledgeMoveDialog", lambda *a, **k: opened.append(1))
    assert offer_move_at_start(window, lang="en") is None and opened == [], "after the move nothing opens at start"
    plain = KnowledgeMoveDialog(fw, lang="en")
    try:
        assert not hasattr(plain, "at_start"), "opened by the person, the window does not say it opened by itself"
    finally:
        plain.close()


def test_an_offer_to_dittos_archive_made_during_the_move_reaches_the_service(here):
    from orchestrator.Core.archive_recorder import ArchiveRecorder
    from orchestrator.Core.ditto_archive import DittoArchive
    from orchestrator.store_service.archive_client import ServiceArchive
    from tests.test_store_waiting import candidate
    fw = here.framework()
    fw.config["enable_rag_knowledge"] = True
    own = fw.rag_manager
    recorder = ArchiveRecorder(DittoArchive(lambda: own, fw.config))
    move_flow.run_move(fw)   # the offer was waiting for the old copy, which never opens again now
    knowledge = fw.rag_manager
    knowledge.follows_setting = True
    there = ServiceArchive(knowledge)
    recorder.current = lambda: there
    outcome = recorder._record(candidate(1))
    assert outcome.outcome == "created" and recorder.archive is there
    assert there.get(outcome.entry.id) is not None
    recorder.current = None   # with nothing to follow, the own archive's answer stands
    lone = ArchiveRecorder(DittoArchive(lambda: own, fw.config))
    assert lone._record(candidate(2)).outcome == "unavailable"


def test_obsidians_settings_of_the_own_vault_are_taken_along_into_the_vault_in_the_service(here, monkeypatch):
    from orchestrator.store_service import folders
    fw = here.framework("vault")
    own = move_flow.OwnCopy.of(fw).vault_dir / ".obsidian"
    (own / "plugins" / "one").mkdir(parents=True)
    (own / "app.json").write_text('{"theme": "dark"}', encoding="utf-8")
    (own / "plugins" / "one" / "main.js").write_text("// a plugin", encoding="utf-8")
    try:
        (own / "elsewhere").symlink_to(Path("/etc"), target_is_directory=True)
        (own / "secret.json").symlink_to(Path("/etc/hostname"))
    except OSError:
        pass
    from orchestrator.store_service.channel import Caller
    caller = Caller("alice", "1000", "uid")
    # The folder's rights per system are tested in tests/test_store_service.py; here only that it is made, on any system.
    monkeypatch.setattr(folders, "_on_windows", lambda: False)
    monkeypatch.setattr(folders, "_set_settings_acl", lambda path, uid: "")
    reached = here.service.call

    def as_the_service(op, **fields):   # the service makes the vault's settings folder before it answers
        reply = reached(op, **fields)
        folders.ensure_own_settings(here.service.folder, caller, only_missing=True)
        return reply
    monkeypatch.setattr(client, "call", as_the_service)
    monkeypatch.setattr(here.service, "call", as_the_service)
    moved = move_flow.run_move(fw)
    there = here.service.folder / "vault" / ".obsidian"
    assert moved["settings_carried"] == 2
    assert (there / "app.json").read_text(encoding="utf-8") == '{"theme": "dark"}'
    assert (there / "plugins" / "one" / "main.js").is_file()
    assert not (there / "elsewhere").exists() and not (there / "secret.json").exists()   # links stay behind
    (own / "app.json").write_text('{"theme": "light"}', encoding="utf-8")
    assert move_flow.carry_own_settings(fw) == 0   # settings made there already stay
    assert (there / "app.json").read_text(encoding="utf-8") == '{"theme": "dark"}'


def test_nothing_is_taken_along_without_a_vault_on_either_side(here, tmp_path):
    fw = here.framework()
    assert move_flow.carry_own_settings(fw, service_folder=tmp_path / "none") == 0
    (move_flow.OwnCopy.of(fw).vault_dir / ".obsidian").mkdir(parents=True)
    assert move_flow.carry_own_settings(fw, service_folder=tmp_path / "none") == 0
