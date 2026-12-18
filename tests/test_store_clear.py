"""Emptying the knowledge base through the store service llmcf-store, part (2b) of step 2 of the account llmcf
(docs/DESIGN.md, Secrets, sign-in and accounts): the service lists what emptying would delete (`knowledge.clear_plan`)
and empties exactly the collections of the plan the person accepted in the framework's own window
(`knowledge.clear`), only when they are still what the person saw, only the person, after the snapshot of the active
collection, and recorded before anything goes (RAGManager.clear_knowledge_base, run by the service).

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process; the
free space every snapshot check sees is set by the test, never the test disk's own."""

import shutil

import pytest

from orchestrator.Core import knowledge_snapshots as ks
from orchestrator.Core.deletion import PlanChanged, accept
from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
from orchestrator.Core.rag_manager import KnowledgeCleared
from orchestrator.store_service import protocol
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

GB = 1000 ** 3
TOTAL = 100 * GB
PAGE = "https://docs.example.com/npu"
OTHER = "https://docs.example.com/power"
FIRST = "The NPU of the board runs RKNN models converted with rknn-toolkit2."
SECOND = "The board's power supply takes 5 V over USB-C and at least 3 A."


@pytest.fixture(autouse=True)
def disk(monkeypatch):
    """Plenty of room on the snapshots' disk unless a test sets less."""
    def set_free(free):
        monkeypatch.setattr(ks, "_disk_usage", lambda path: shutil._ntuple_diskusage(TOTAL, TOTAL - free, free))
    set_free(50 * GB)
    return set_free


def filled(service):  # noqa: F811
    kb = service.kb()
    assert kb.ingest_document(PAGE, FIRST, {"title": "NPU"}, replace=True)
    return kb


def ask(service, **fields):  # noqa: F811
    return service.host.handle(ALICE, service.folder, protocol.request("knowledge.clear", **fields), lambda **f: True)


def test_emptying_deletes_exactly_the_accepted_collections_after_a_snapshot(service):  # noqa: F811
    kb = filled(service)
    plan = kb.clear_plan()
    assert plan is not None and plan.mode_offered == ("permanent",)
    (item,) = plan.items
    assert item.kind == "knowledge_collection" and "active collection, 1 chunks" in item.what
    result = kb.clear_knowledge_base(accept(plan, "gui"))
    assert isinstance(result, KnowledgeCleared) and result.done and result.problem == ""
    assert result.emptied == [item.speaking_name]
    assert result.snapshot is not None and result.snapshot.startswith("pre_clear_")
    assert result.snapshot in [f.name for f in kb.snapshot_files()]   # the way back
    assert kb.chunk_count() == 0 and kb.clear_plan() is None
    assert records(service)[-2:] == [("knowledge_cleared", "started"), ("knowledge.clear", "ok")]   # first: before
    # The snapshot brings it back.
    assert kb.restore_snapshot(result.snapshot)
    assert kb.chunk_count() == 1


def test_nothing_stored_is_no_plan(service):  # noqa: F811
    assert service.kb().clear_plan() is None


def test_a_plan_that_changed_since_the_person_saw_it_empties_nothing(service):  # noqa: F811
    kb = filled(service)
    accepted = accept(kb.clear_plan(), "cli")
    assert kb.ingest_document(OTHER, SECOND, {"title": "Power"}, replace=True)   # one more excerpt meanwhile
    with pytest.raises(PlanChanged):
        kb.clear_knowledge_base(accepted)
    assert kb.chunk_count() == 2 and records(service)[-1] == ("knowledge.clear", "error")
    assert not any(f.name.startswith("pre_clear_") for f in kb.snapshot_files())


def test_only_the_person_empties_the_knowledge_base(service):  # noqa: F811
    kb = filled(service)
    plan = kb.clear_plan()
    names = [i.speaking_name for i in plan.items]
    for actor, channel in (("ditto", ""), ("mcp", ""), ("gui", "grant:g_1")):
        reply = ask(service, names=names, mode="permanent", actor=actor, channel=channel, plan_sha256=plan.sha256())
        assert reply["error"] == "not_person", (actor, channel)
    with pytest.raises(PermissionError):
        kb.clear_knowledge_base(plan)   # a plan nobody accepted
    assert kb.chunk_count() == 1


def test_without_room_for_the_snapshot_nothing_is_emptied(service, disk):  # noqa: F811
    kb = filled(service)
    disk(GB)   # less than the reserve that always stays free
    with pytest.raises(SnapshotNoRoom) as refused:
        kb.clear_knowledge_base(accept(kb.clear_plan(), "gui"))
    assert "Not enough disk space" in str(refused.value) and refused.value.next == ks.FREE_SPACE_STEP
    assert kb.chunk_count() == 1 and records(service)[-1] == ("knowledge.clear", "error")


@pytest.mark.parametrize("fields", [
    {"names": [], "mode": "permanent", "actor": "gui", "plan_sha256": "x"},
    {"names": "framework_knowledge", "mode": "permanent", "actor": "gui", "plan_sha256": "x"},
    {"names": ["a"], "mode": "permanent", "actor": "gui"},
    {"names": ["a"], "mode": "", "actor": "gui", "plan_sha256": "x"},
    {"names": ["a"], "mode": "permanent", "actor": "", "plan_sha256": "x"},
])
def test_an_emptying_request_s_fields_are_checked(service, fields):  # noqa: F811
    reply = ask(service, **fields)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL


def test_a_mode_the_plan_does_not_offer_is_refused(service):  # noqa: F811
    kb = filled(service)
    plan = kb.clear_plan()
    reply = ask(service, names=[i.speaking_name for i in plan.items], mode="trash", actor="gui", channel="",
                plan_sha256=plan.sha256())
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL
    assert kb.chunk_count() == 1
