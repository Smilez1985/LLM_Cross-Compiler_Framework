"""The switch of part (2d) of the account llmcf, piece (2d-2a) (docs/DESIGN.md, Secrets, sign-in and accounts, step
(2d); decision rounds 151, 153 and 155): once the person's data moved into the store service llmcf-store, the
framework uses the knowledge base, Ditto's archive, the corrections, the snapshots and the snapshots' trash there,
decided by the move's marker in the person's folder at the service, which their own process reads; a request waits 30
seconds for a service that does not run and then says that it did not run; the old storage of the person's own folder
is not converted or deleted any more after the move.

The service is a knowledge host reached in this process (tests/test_store_crawl.service); the place of the marker is
a folder of the test."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from orchestrator.store_service import client, marker, switch_over
from orchestrator.store_service.archive_client import ServiceArchive
from orchestrator.store_service.knowledge_client import (RESTART_WAIT_SECONDS, ServiceCorrections, ServiceKnowledge,
                                                         ServiceTrash, StoreNotAnswering)
from orchestrator.store_service.marker import MARKER
from tests.test_build_tools import env  # noqa: F401 - the fixture
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

MOVED = {"moved_at": "2026-12-20T15:00:00", "store": "qdrant-edge", "snapshot": "moved_20261220"}


class Config(dict):
    """The framework's settings as a stand-in: get() as ConfigManager has it."""

    def get(self, key, default=None):
        return super().get(key, default)


@pytest.fixture
def here(tmp_path, monkeypatch):
    """A system with the service set up, this process not root, and the person's folder at the service under
    tmp/data (as the service names it: the account's name)."""
    monkeypatch.setattr(client, "supported_here", lambda: True)
    monkeypatch.setattr(client, "account_present", lambda: True)
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(marker, "own_name", lambda: "alice")
    root = tmp_path / "data"
    monkeypatch.setattr(marker.protocol, "default_data_root", lambda: root)
    return root


def moved(root: Path, marker=None) -> Path:
    folder = root / "alice"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MARKER).write_text(json.dumps(marker or MOVED), encoding="utf-8")
    return folder


# --- where the knowledge base is used --------------------------------------------------------------------------------

def test_the_marker_in_the_persons_folder_decides_and_nothing_else(here):
    asked = []

    def ask():
        asked.append(1)
        return None
    assert switch_over.where(Config(), ask=ask).place == switch_over.OWN   # no folder: never called the service
    (here / "alice").mkdir(parents=True)
    assert switch_over.where(Config(), ask=ask).place == switch_over.OWN   # a folder without the marker
    moved(here)
    found = switch_over.where(Config(), ask=ask)
    assert found.place == switch_over.SERVICE and found.service and found.settled and found.marker == MOVED
    assert asked == []   # read by the person's own process: no running service needed
    # A knowledge base on a Qdrant server stays in the person's process, moved or not.
    assert switch_over.where(Config(qdrant_url="http://localhost:6333"), ask=ask).place == switch_over.OWN


def test_no_service_here_root_or_no_account_keeps_the_persons_own_account(here, monkeypatch):
    moved(here)
    assert switch_over.where(Config(), set_up=lambda: False).place == switch_over.OWN
    monkeypatch.setattr(marker, "_is_root", lambda: True)
    assert "root" in switch_over.where(Config()).reason
    monkeypatch.setattr(marker, "_is_root", lambda: False)
    monkeypatch.setattr(client, "supported_here", lambda: False)
    assert switch_over.where(Config()).place == switch_over.OWN


def test_a_folder_that_cannot_be_read_asks_the_service_and_never_falls_back_to_the_old_copy(here, monkeypatch):
    (here / "alice").mkdir(parents=True)
    real = Path.read_text

    def unreadable(self, *args, **kwargs):
        if self.name == MARKER:
            raise PermissionError("no ACL on this file system")
        return real(self, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", unreadable)
    unknown = switch_over.where(Config(), ask=lambda: None)
    assert unknown.place == switch_over.UNKNOWN and unknown.service and not unknown.settled
    assert switch_over.where(Config(), ask=lambda: {"moved": MOVED}).marker == MOVED
    assert switch_over.where(Config(), ask=lambda: {"moved": None}).place == switch_over.OWN


def test_the_framework_uses_the_services_knowledge_base_once_the_data_moved(here, monkeypatch):
    from orchestrator.Core.framework import FrameworkManager
    framework: Any = FrameworkManager.__new__(FrameworkManager)   # not booted: only its knowledge base is used
    framework.config, framework.rag_manager, framework.community_manager = Config(enable_rag_knowledge=True), None, None
    moved(here)
    knowledge = framework.ensure_rag_manager()
    assert isinstance(knowledge, ServiceKnowledge) and knowledge.follows_setting and framework.rag_manager is knowledge
    # Not known: the service's knowledge base for this call only, decided again at the next one.
    framework.rag_manager = None
    monkeypatch.setattr(switch_over, "where", lambda config: switch_over.Where(switch_over.UNKNOWN, "?"))
    assert isinstance(framework.ensure_rag_manager(), ServiceKnowledge) and framework.rag_manager is None
    # Switched off: none, as before.
    framework.config = Config(enable_rag_knowledge=False)
    assert framework.ensure_rag_manager() is None


# --- 30 seconds for a service that does not run -----------------------------------------------------------------------

def test_a_service_that_does_not_run_is_tried_again_for_30_seconds_then_nothing_ran(here):
    now, tries = [0.0], []

    def sleep(seconds):
        now[0] += seconds

    def down_twice(op, **fields):
        tries.append(op)
        if len(tries) <= 2:
            raise client.StoreUnavailable("llmcf-store does not run")
        return {"count": 7}
    kb = ServiceKnowledge(SimpleNamespace(config={}), call=down_twice, sleep=sleep, clock=lambda: now[0])
    assert kb.chunk_count() == 7 and len(tries) == 3 and now[0] < RESTART_WAIT_SECONDS   # the system restarted it

    def down(op, **fields):
        tries.append(op)
        raise client.StoreUnavailable("llmcf-store does not run")
    kb = ServiceKnowledge(SimpleNamespace(config={}), call=down, sleep=sleep, clock=lambda: now[0])
    now[0] = 0.0
    with pytest.raises(StoreNotAnswering, match="did not answer for 30 seconds.*this did not run"):
        kb.search("npu")
    assert RESTART_WAIT_SECONDS <= now[0] <= RESTART_WAIT_SECONDS + 3


def test_a_call_that_broke_off_after_it_was_sent_is_never_tried_again():
    tries = []

    def broke(op, **fields):
        tries.append(op)
        raise client.ChannelError("the connection closed early")
    kb = ServiceKnowledge(SimpleNamespace(config={}), call=broke, sleep=lambda s: pytest.fail("no second try"))
    with pytest.raises(client.ChannelError):
        kb.ingest_document("notes.md", "A text.")
    assert tries == ["knowledge.ingest_document"]   # it may have run: never twice


# --- the gaps closed: one source, its records, the installation, the snapshots' room ----------------------------------

def test_a_source_by_its_id_and_the_records_for_a_pack_come_from_the_service(service):
    kb = service.kb()
    kb.ingest_document("guide.md", "The NPU runs RKNN models.\n\nThe board takes 5 V.", {"topic": "board"})
    kb.ingest_document("notes.md", "A second text about the power supply.")
    sources = kb.list_sources()
    first = sources[0]
    assert kb.find_source(first["source_id"]) == first and kb.find_source("nope") is None
    manager = service.host.manager(ALICE, service.folder, {})
    expected = sorted(manager.export_records(), key=lambda r: (r["source"], r["content"]))
    assert sorted(kb.export_records(), key=lambda r: (r["source"], r["content"])) == expected
    assert {r["source"] for r in kb.export_records("notes.md")} == {"notes.md"}
    assert "knowledge.export_source" not in {t for t, _ in records(service)}   # reading is not a change
    kb.close()   # nothing is held: each request ends its own connection


def test_the_installation_and_the_room_for_the_next_snapshot_are_the_services(service, tmp_path):
    from orchestrator.Core.knowledge_snapshots import snapshot_space
    kb = ServiceKnowledge(SimpleNamespace(config={}, info=SimpleNamespace(installation_path=str(tmp_path / "inst"))),
                          call=service.call)
    assert kb.app_root == tmp_path / "inst"
    kb.ingest_document("guide.md", "The NPU runs RKNN models.")
    kb.create_snapshot("first", "the test")
    checks = snapshot_space(kb)
    assert len(checks) == 1 and checks[0].fits and checks[0].sentence()
    assert checks[0].estimate >= kb.snapshot_files()[0].size_bytes   # the largest snapshot is the estimate


# --- the archive, the corrections and the person's channel -----------------------------------------------------------

def test_the_persons_own_actions_carry_their_channel_and_dittos_carry_none(service):
    from orchestrator.Core.ditto_archive import DittoArchive
    kb = service.kb(Config(enable_rag_knowledge=True))
    framework = SimpleNamespace(ditto_archive=ServiceArchive(kb))
    archive = switch_over.person_archive(framework, "gui")
    assert isinstance(archive, ServiceArchive) and archive.actor == "gui" and archive.knowledge is kb
    assert framework.ditto_archive.actor == ""
    own = DittoArchive(lambda: None)
    assert switch_over.person_archive(SimpleNamespace(ditto_archive=own), "cli") is own   # the person's own account
    assert archive.table == own.table   # the vendors' table for the checks before an offer


def test_the_archive_and_the_corrections_follow_the_switch_as_in_the_persons_own_account(service, tmp_path):
    from orchestrator.Core.knowledge_corrections import CorrectionError, KnowledgeCorrections
    from orchestrator.rag.errors import KnowledgeBaseError
    from tests.test_store_archive import offer
    config = Config(enable_rag_knowledge=False)
    kb = ServiceKnowledge(SimpleNamespace(config=config), call=service.call)
    kb.follows_setting = True
    archive = ServiceArchive(kb)
    assert offer(archive).outcome == "unavailable"
    with pytest.raises(KnowledgeBaseError, match="switched off"):
        archive.entries()
    with pytest.raises(CorrectionError, match="switched off"):
        ServiceCorrections(kb).plan_excerpt("x", 0, "a", "b", "c")
    assert ServiceCorrections(kb).records() == []   # the list stays readable
    config["enable_rag_knowledge"] = True
    assert offer(archive).outcome == "created"
    framework = SimpleNamespace(rag_manager=kb, config=config, ditto_archive=archive,
                                info=SimpleNamespace(installation_path=str(tmp_path)))
    assert isinstance(switch_over.corrections(framework), ServiceCorrections)
    assert isinstance(switch_over.corrections(SimpleNamespace(rag_manager=None, config=Config())), KnowledgeCorrections)


def test_the_archive_of_the_process_is_the_services_once_the_data_moved(service, here):
    from orchestrator.Core.archive_recorder import attach_archive
    kb = service.kb(Config(enable_rag_knowledge=True))
    registry = SimpleNamespace(subscribe=lambda listener: (lambda: None))
    framework = SimpleNamespace(tool_registry=registry, rag_manager=kb, config=Config(enable_rag_knowledge=True),
                                ensure_rag_manager=lambda: kb)
    recorder = attach_archive(framework)
    try:
        assert isinstance(framework.ditto_archive, ServiceArchive) and framework.ditto_archive.knowledge is kb
        assert framework.ditto_archive.actor == ""   # Ditto's offers carry no person's channel
    finally:
        if recorder is not None:
            recorder.close()


# --- the snapshots' trash in the service, in the window ---------------------------------------------------------------

def deleted_snapshot(service) -> ServiceTrash:
    from orchestrator.Core.deletion import accept
    kb = service.kb()
    kb.ingest_document("guide.md", "The NPU runs RKNN models.")
    name = kb.create_snapshot("before", "the test")
    kb.delete_snapshots(accept(kb.snapshot_plan([name]), "gui", "trash"))
    return ServiceTrash(kb)


def test_the_trash_window_offers_the_services_trash_beside_the_persons_own(qapp, service, tmp_path, monkeypatch):
    from orchestrator.Core.trash import Trash
    from orchestrator.gui.trash_window import TrashDialog
    from tests.test_deletion_dialog import Audit, boxes, cell
    trash = deleted_snapshot(service)
    told = boxes(monkeypatch)
    dialog = TrashDialog(Trash(tmp_path / "state", audit=Audit()), lang="en", service=trash)
    try:
        assert dialog.table.rowCount() == 0 and not dialog.source.isHidden()
        dialog.source.setCurrentIndex(1)
        assert dialog.table.rowCount() == 1 and dialog.btn_keep.isHidden()   # its reminders are the service's
        assert "before" in cell(dialog.table, 0, 0).text()
        from PySide6.QtCore import Qt
        cell(dialog.table, 0, 0).setCheckState(Qt.CheckState.Checked)
        dialog._restore()
        assert "Restored before" in told[-1] and dialog.table.rowCount() == 0
        assert "before" in service.kb().list_snapshots()
    finally:
        dialog.close()
    alone = TrashDialog(Trash(tmp_path / "state", audit=Audit()), lang="en")
    try:
        assert alone.source.isHidden()   # before the move only the person's own trash
    finally:
        alone.close()


def test_the_snapshot_window_lists_the_services_snapshots_and_offers_no_old_storage(qapp, service, tmp_path,
                                                                                    monkeypatch):
    from orchestrator.gui.knowledge_snapshots_window import KnowledgeSnapshotsDialog
    kb = service.kb(Config(enable_rag_knowledge=True, knowledge_store="qdrant-edge"))
    kb.ingest_document("guide.md", "The NPU runs RKNN models.")
    name = kb.create_snapshot("service_one", "the test")
    framework = SimpleNamespace(rag_manager=kb, config=kb.framework.config, ensure_rag_manager=lambda: kb)
    monkeypatch.setattr(switch_over, "where", lambda config: switch_over.Where(switch_over.SERVICE, "moved", MOVED))
    dialog = KnowledgeSnapshotsDialog(tmp_path / "state", framework=framework, lang="en")
    try:
        assert [s.name for s in dialog.snapshots] == [name]
        assert "llmcf-store" in dialog.storage.text() and "2026-12-20 15:00" in dialog.storage.text()
        assert dialog.btn_convert.isHidden() and dialog.btn_old.isHidden() and dialog.btn_unused.isHidden()
        assert not dialog.btn_switch.isHidden()
        assert dialog.disk.text()   # the service's disk
    finally:
        dialog.close()


def test_packs_wait_for_a_service_that_does_not_answer_instead_of_each_request_waiting(service, monkeypatch):
    from orchestrator.Core.community_manager import CommunityManager
    kb = service.kb()
    monkeypatch.setattr(client, "state", lambda address=None: SimpleNamespace(answering=False))
    assert CommunityManager._service_answers(kb) is False
    assert CommunityManager._service_answers(object()) is True   # the person's own knowledge base


# --- the command line and MCP in the service --------------------------------------------------------------------------

class StateConfig(Config):
    """Settings with the person's own state folder, as the command line reads them."""

    def __init__(self, state: Path, **values):
        super().__init__(enable_rag_knowledge=True, **values)
        self.user_state_dir = str(state)


def test_the_command_line_lists_restores_and_empties_both_trashes(service, tmp_path, monkeypatch):
    from tests.test_doctor_fixes import run_cli
    trash = deleted_snapshot(service)
    kb = trash.knowledge
    framework = SimpleNamespace(config=StateConfig(tmp_path / "state"), rag_manager=kb, tool_registry=None)
    _, out = run_cli(framework, monkeypatch, "trash", "list")
    assert "Trash: empty." in out and "llmcf-store" in out and "before" in out
    entry = trash.entries()[0]
    _, out = run_cli(framework, monkeypatch, "trash", "restore", entry.id)
    assert f"Restored {entry.id}" in out and "before" in kb.list_snapshots()
    trash = deleted_snapshot(service)
    entry = trash.entries()[0]
    _, out = run_cli(framework, monkeypatch, "trash", "empty", entry.id)   # no terminal: nothing is deleted
    assert "Nothing was deleted" in out and len(trash.entries()) == 1
    _, out = run_cli(framework, monkeypatch, "trash", "empty", entry.id, terminal=True, answer="y\n")
    assert "1 entries deleted" in out and trash.entries() == []
    _, out = run_cli(framework, monkeypatch, "trash", "restore", "tr_none")
    assert "not in the trash" in out


def test_the_command_line_lists_the_services_snapshots_and_offers_no_old_storage(service, tmp_path, monkeypatch):
    from tests.test_doctor_fixes import run_cli
    kb = service.kb(StateConfig(tmp_path / "state", knowledge_store="qdrant-edge"))
    kb.ingest_document("guide.md", "The NPU runs RKNN models.")
    name = kb.create_snapshot("service_one", "the test")
    framework = SimpleNamespace(config=kb.framework.config, rag_manager=kb, tool_registry=None)
    monkeypatch.setattr(switch_over, "where", lambda config: switch_over.Where(switch_over.SERVICE, "moved", MOVED))
    _, out = run_cli(framework, monkeypatch, "knowledge", "snapshots", "list")
    assert name in out and str(service.folder) in out and "snapshot" in out.lower()
    _, out = run_cli(framework, monkeypatch, "knowledge", "storage")
    assert "kept in the store service llmcf-store" in out and "moved there on 2026-12-20 15:00" in out
    for command in (("knowledge", "storage", "convert"), ("knowledge", "storage", "delete-unused")):
        _, out = run_cli(framework, monkeypatch, *command)
        assert "kept in the store service llmcf-store" in out
    from orchestrator.store_service import move_flow
    monkeypatch.setattr(move_flow, "where", lambda config: switch_over.Where(switch_over.SERVICE, "moved", MOVED))
    _, out = run_cli(framework, monkeypatch, "knowledge", "storage", "delete-old")   # the old copy's own plan
    assert "no old copy of your knowledge base" in out
    assert not (tmp_path / "state" / "knowledge_snapshots").exists()   # the person's own folder is not used


def test_an_ai_restores_a_snapshot_in_the_service_with_the_services_disk(env, service):  # noqa: F811
    from tests.test_optional_tools import ask, enable
    kb = service.kb(Config(enable_rag_knowledge=True))
    kb.ingest_document("guide.md", "The NPU runs RKNN models.")
    name = kb.create_snapshot("before_new_page", "the test")
    kb.ingest_document("notes.md", "A second text.")
    env.framework.ensure_rag_manager = lambda: kb
    enable(env, "restore_knowledge_snapshot")
    out, shown = ask(env, "restore_knowledge_snapshot", {"snapshot": name})
    assert name in shown[0] and "pre_restore_" in shown[0]
    import time

    from orchestrator.tools.registry import ToolContext
    for _ in range(200):
        status = env.registry.call("get_job_status", {"job_id": out.job_id}, ToolContext("ditto", session="opt"))
        if status.state in ("done", "failed", "cancelled"):
            break
        time.sleep(0.05)
    assert status.state == "done", status
    assert [s["source"] for s in kb.list_sources()] == ["guide.md"]
    assert any(s.startswith("pre_restore_") for s in kb.list_snapshots())
