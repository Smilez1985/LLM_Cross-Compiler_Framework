"""Snapshots through the store service llmcf-store, part (2b) of step 2 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts): the service lists its snapshots of the person's knowledge base, tells the room for the next one,
restores one after the backup of what the knowledge base holds now (cancelled through knowledge.stop before anything is
replaced), and deletes exactly those of the plan the person accepted, into its own trash of the person (`.trash` and
`tool_trash.json` in the person's folder), which it lists, restores from and empties; every change is recorded first.

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process; the
free space every snapshot check sees is set by the test, never the test disk's own."""

import shutil
import threading

import pytest

from orchestrator.Core import knowledge_snapshots as ks
from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.Core.trash import TrashError
from orchestrator.store_service import protocol
from orchestrator.store_service.knowledge_client import ServiceSnapshotRoom, ServiceTrash
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

GB = 1000 ** 3
TOTAL = 100 * GB
PAGE = "https://docs.example.com/npu"
FIRST = "The NPU of the board runs RKNN models converted with rknn-toolkit2."
SECOND = "The board's power supply takes 5 V over USB-C and at least 3 A."


@pytest.fixture(autouse=True)
def disk(monkeypatch):
    """Plenty of room on the snapshots' disk unless a test sets less."""
    def set_free(free):
        monkeypatch.setattr(ks, "_disk_usage", lambda path: shutil._ntuple_diskusage(TOTAL, TOTAL - free, free))
    set_free(50 * GB)
    return set_free


def two_snapshots(service):  # noqa: F811
    kb = service.kb()
    assert kb.ingest_document(PAGE, FIRST, {"title": "NPU"}, replace=True)
    first = kb.create_snapshot("first", "the test")
    assert kb.ingest_document(PAGE, SECOND, {"title": "NPU"}, replace=True)
    second = kb.create_snapshot("second", "the test")
    return kb, first, second


def contents(kb):
    chunks, _ = kb.read_source(PAGE, 0, 50)
    return " ".join(c["content"] for c in chunks)


def test_the_snapshots_are_listed_with_their_path_size_and_what_they_are(service):  # noqa: F811
    kb, first, second = two_snapshots(service)
    files = kb.snapshot_files()
    assert [f.name for f in files] == [first, second] == ["first", "second"]
    assert all(f.path.parent == service.folder / ks.FOLDER and f.size_bytes > 0 and f.file_name.endswith(ks.SUFFIX)
               for f in files)
    assert files[0].what == "snapshot of the knowledge base"


def test_the_room_for_the_next_snapshot_is_the_services_disk_and_its_words(service, disk):  # noqa: F811
    kb, _, _ = two_snapshots(service)
    room = kb.snapshot_room()
    assert isinstance(room, ServiceSnapshotRoom) and room.fits and room.verdict == "enough" and room.estimate > 0
    assert room.folder_bytes == sum(f.size_bytes for f in kb.snapshot_files())
    assert room.line.startswith("The snapshots use") and room.warning == ""
    disk(GB)   # less than the reserve that always stays free
    room = kb.snapshot_room(10 ** 6)
    assert not room.fits and room.verdict == "does_not_fit" and "not enough" in room.sentence()
    assert ks.FREE_SPACE_STEP in room.warning


def test_a_restore_brings_the_snapshot_back_after_a_backup_and_is_recorded(service):  # noqa: F811
    kb, first, _ = two_snapshots(service)
    assert SECOND in contents(kb)
    assert kb.restore_snapshot(first, backup="before_restore")
    assert kb.last_backup == "before_restore" and kb.last_restored_chunks >= 1 and kb.last_restore_problem == ""
    assert FIRST in contents(kb) and SECOND not in contents(kb)
    assert "before_restore" in [f.name for f in kb.snapshot_files()]
    assert records(service)[-1] == ("knowledge.snapshot_restore", "ok")
    # A snapshot that is not there: nothing changes, and the reason is said.
    assert not kb.restore_snapshot("nope") and kb.last_restore_problem == "the snapshot does not exist"
    assert records(service)[-1] == ("knowledge.snapshot_restore", "error")


def test_a_restore_that_the_person_cancels_leaves_the_knowledge_base_as_it_was(service, monkeypatch):  # noqa: F811
    kb, first, _ = two_snapshots(service)
    manager = service.host.manager(ALICE, service.folder, {})
    asked = threading.Event()
    original = manager.restore_snapshot

    def slow(name, backup=None, proceed=None):
        assert proceed is not None

        def later():
            asked.set()
            threading.Event().wait(0.8)   # the watcher sends knowledge.stop meanwhile
            return proceed()
        return original(name, backup=backup, proceed=later)
    monkeypatch.setattr(manager, "restore_snapshot", slow)
    assert not kb.restore_snapshot(first, proceed=lambda: not asked.is_set())
    assert kb.last_restore_problem == "cancelled before the knowledge base was replaced"
    assert SECOND in contents(kb) and kb.last_backup   # the backup was made; the knowledge base stayed


def test_a_restore_without_room_for_its_backup_changes_nothing(service, disk):  # noqa: F811
    kb, first, _ = two_snapshots(service)
    disk(GB)
    assert not kb.restore_snapshot(first)
    assert kb.last_restore_blocker == "snapshot_no_room" and "Not enough disk space" in kb.last_restore_problem
    assert SECOND in contents(kb)


def test_deleting_moves_exactly_the_accepted_snapshots_into_the_services_trash(service):  # noqa: F811
    kb, first, second = two_snapshots(service)
    plan = kb.snapshot_plan([first])
    assert [i.speaking_name for i in plan.items] == [first] and plan.mode_offered == ("trash", "permanent")
    result = kb.delete_snapshots(accept(plan, "gui"))
    assert result.done == [first] and result.freed_bytes == 0 and len(result.trash_ids) == 1
    assert [f.name for f in kb.snapshot_files()] == [second]
    # The service's own trash, in the person's folder: only the service writes it.
    assert (service.folder / ".trash" / result.trash_ids[0]).is_dir() and (service.folder / "tool_trash.json").is_file()
    trash = ServiceTrash(kb)
    entries = trash.entries()
    assert [e.id for e in entries] == result.trash_ids and entries[0].kind == "knowledge_snapshot"
    found = trash.get(entries[0].id)
    assert trash.present(entries[0]) and found is not None and found.label == first
    tools = [tool for tool, _ in records(service)]
    assert tools[-2:] == ["knowledge", "knowledge.snapshot_delete"]   # snapshots_pruned first, then the outcome
    # Back from the trash, by the person.
    assert trash.restore(entries[0].id, "gui").name == f"{first}{ks.SUFFIX}"
    assert [f.name for f in kb.snapshot_files()] == [first, second] and trash.entries() == []


def test_deleting_for_good_and_emptying_the_trash_free_the_space(service):  # noqa: F811
    kb, first, second = two_snapshots(service)
    size = next(f.size_bytes for f in kb.snapshot_files() if f.name == second)
    result = kb.delete_snapshots(accept(kb.snapshot_plan([second]), "cli", "permanent"))
    assert result.done == [second] and result.freed_bytes == size
    kb.delete_snapshots(accept(kb.snapshot_plan([first]), "gui"))
    trash = ServiceTrash(kb)
    plan = trash.plan()
    emptied = trash.empty(accept(plan, "gui"))
    assert emptied.deleted == [first] and emptied.freed_bytes > 0 and trash.entries() == []
    assert kb.snapshot_files() == [] and not any((service.folder / ".trash").iterdir())


def test_a_plan_that_changed_since_the_person_saw_it_deletes_nothing(service):  # noqa: F811
    kb, first, second = two_snapshots(service)
    accepted = accept(kb.snapshot_plan([first]), "gui")
    (service.folder / ks.FOLDER / f"{first}{ks.SUFFIX}").write_bytes(b"changed meanwhile")
    with pytest.raises(PlanChanged):
        kb.delete_snapshots(accepted)
    assert {f.name for f in kb.snapshot_files()} == {first, second}
    assert records(service)[-1] == ("knowledge.snapshot_delete", "error")
    with pytest.raises(ValueError, match="No such knowledge snapshot"):
        kb.snapshot_plan(["nope"])


def test_only_the_persons_window_deletes_and_only_the_person_restores(service):  # noqa: F811
    kb, first, _ = two_snapshots(service)
    plan = kb.snapshot_plan([first])
    reply = service.host.handle(ALICE, service.folder, protocol.request(
        "knowledge.snapshot_delete", names=[first], mode="trash", actor="ditto", channel="",
        plan_sha256=plan.sha256()), lambda **f: True)
    assert reply["error"] == "not_person"
    reply = service.host.handle(ALICE, service.folder, protocol.request(
        "knowledge.snapshot_delete", names=[first], mode="trash", actor="gui", channel="grant:g_1",
        plan_sha256=plan.sha256()), lambda **f: True)
    assert reply["error"] == "not_person"   # a standing grant is no answer of the person
    assert first in [f.name for f in kb.snapshot_files()]
    result = kb.delete_snapshots(accept(plan, "gui"))
    with pytest.raises(TrashError) as refused:
        ServiceTrash(kb).restore(result.trash_ids[0], "ditto")
    assert refused.value.code == "trash_not_yours"
    with pytest.raises(TrashError) as refused:
        ServiceTrash(kb).restore("tr_0000000000000000", "gui")
    assert refused.value.code == "trash_unknown"


@pytest.mark.parametrize("op, fields", [
    ("knowledge.snapshot_room", {"estimate": -1}),
    ("knowledge.snapshot_room", {"estimate": True}),
    ("knowledge.snapshot_plan", {"names": []}),
    ("knowledge.snapshot_plan", {"names": "first"}),
    ("knowledge.snapshot_restore", {"name": ""}),
    ("knowledge.snapshot_delete", {"names": ["a"], "mode": "trash", "actor": "gui"}),
    ("knowledge.snapshot_delete", {"names": ["a"], "mode": "", "actor": "gui", "plan_sha256": "x"}),
    ("knowledge.trash_restore", {"id": "tr_1"}),
    ("knowledge.trash_empty", {"ids": [], "actor": "gui", "plan_sha256": "x"}),
])
def test_a_snapshot_request_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = service.host.handle(ALICE, service.folder, protocol.request(op, **fields), lambda **f: True)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL
