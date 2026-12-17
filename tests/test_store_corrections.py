"""Corrections through the store service llmcf-store, part (2b) of step 2 of the account llmcf (docs/DESIGN.md, Secrets,
sign-in and accounts): the service checks a proposal, carries it out only on the excerpt's text the person was shown,
keeps the record of corrections in the person's folder, records every change and the undo before anything changes, and
lets only the person undo. The client (ServiceCorrections) has the methods and results of KnowledgeCorrections.

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process;
documentation addresses only."""

import pytest

from orchestrator.Core.knowledge_corrections import FILE_NAME, UNDO_EVENT, CorrectionError, ExcerptPlan
from orchestrator.store_service import protocol
from orchestrator.store_service.knowledge import E_CORRECTION, PLAN_FIELDS
from orchestrator.store_service.knowledge_client import ServiceCorrections
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

PAGE = "https://docs.example.com/rk3566"
WRONG = "The RK3566 runs RKLLM."
RIGHT = "The RK3566 does not run RKLLM; RKLLM needs the RK3588 or the RK3576."
TEXT = f"# RK3566\n\nThe RK3566 has four Cortex-A55 cores and a small NPU. {WRONG} Its SDK is rknn-toolkit2."
GROUND = "RKLLM supports the RK3588 and the RK3576 only, as the person said."


def setup(service):  # noqa: F811
    kb = service.kb()
    assert kb.ingest_document(PAGE, TEXT, {"title": "RK3566"}, replace=True)
    sid = next(s["source_id"] for s in kb.list_sources() if s["source"] == PAGE)
    return kb, ServiceCorrections(kb), sid


def excerpt(kb):
    chunks, _ = kb.read_source(PAGE, 0, 50)
    return next(c for c in chunks if WRONG in c["content"] or WRONG in c["original"])


def test_a_correction_is_checked_carried_out_listed_and_recorded_in_the_service(service):  # noqa: F811
    kb, corrections, sid = setup(service)
    index = excerpt(kb)["index"]
    plan = corrections.plan_excerpt(sid, index, WRONG, RIGHT, GROUND)
    assert isinstance(plan, ExcerptPlan) and plan.source == PAGE and plan.occurrences == 1
    assert RIGHT in plan.result and WRONG not in plan.result
    record = corrections.apply_excerpt(plan, "ditto")
    assert record["kind"] == "excerpt" and record["state"] == "applied" and record["proposed_by"] == "ditto"
    found = excerpt(kb)
    assert RIGHT in found["content"] and WRONG in found["original"] and found["correction"]
    listed = corrections.records()
    assert [r["id"] for r in listed] == [record["id"]] and listed[0]["state"] == "applied"
    assert corrections.get(record["id"])["wrong"] == WRONG and corrections.get("kc_000000000000") is None
    # The record of corrections is the service's, in the person's folder; the change is in the record of changes.
    assert (service.folder / FILE_NAME).is_file()
    assert records(service)[-1] == ("knowledge.correct", "ok")


def test_a_proposal_that_does_not_fit_or_a_text_that_changed_since_changes_nothing(service):  # noqa: F811
    kb, corrections, sid = setup(service)
    index = excerpt(kb)["index"]
    with pytest.raises(CorrectionError, match="does not hold the wrong words"):
        corrections.plan_excerpt(sid, index, "The RK3566 runs Linux.", RIGHT, GROUND)
    with pytest.raises(CorrectionError, match="needs its ground"):
        corrections.plan_excerpt(sid, index, WRONG, RIGHT, "")
    with pytest.raises(CorrectionError, match="no knowledge source"):
        corrections.plan_excerpt("nope", index, WRONG, RIGHT, GROUND)
    plan = corrections.plan_excerpt(sid, index, WRONG, RIGHT, GROUND)
    # What the person was shown is not what the excerpt holds now: refused, recorded, nothing corrected.
    shown = ExcerptPlan(**{**{f: getattr(plan, f) for f in PLAN_FIELDS}, "content": plan.content + " (older)"})
    with pytest.raises(CorrectionError, match="changed since it was shown"):
        corrections.apply_excerpt(shown, "ditto")
    assert records(service)[-1] == ("knowledge.correct", "error")
    assert corrections.records() == [] and not excerpt(kb)["correction"]
    # One excerpt carries one correction.
    corrections.apply_excerpt(plan, "ditto")
    with pytest.raises(CorrectionError, match="carries a correction already"):
        corrections.plan_excerpt(sid, index, "four Cortex-A55 cores", "four cores", GROUND)


def test_only_the_person_undoes_and_the_undo_is_recorded_before_the_source_words_come_back(service):  # noqa: F811
    kb, corrections, sid = setup(service)
    record = corrections.apply_excerpt(corrections.plan_excerpt(sid, excerpt(kb)["index"], WRONG, RIGHT, GROUND),
                                       "ditto")
    for actor in ("ditto", "mcp", "agent"):   # an AI's channel, never the person's (utils/actors.is_person)
        with pytest.raises(PermissionError, match="Only the person"):
            corrections.undo(record["id"], actor)
    assert RIGHT in excerpt(kb)["content"]
    assert records(service)[-1] == ("knowledge.correction_undo", "error")
    done = corrections.undo(record["id"], "gui")
    assert done["state"] == "undone" and excerpt(kb)["content"].count(WRONG) == 1 and not excerpt(kb)["correction"]
    assert corrections.records()[0]["state"] == "undone"
    tools = [tool for tool, _ in records(service)]
    assert tools[-2:] == [UNDO_EVENT, "knowledge.correction_undo"] and records(service)[-1][1] == "ok"
    with pytest.raises(CorrectionError, match="nothing to undo"):
        corrections.undo(record["id"], "cli")


def test_without_its_record_of_changes_nothing_is_undone(service, monkeypatch):  # noqa: F811
    kb, corrections, sid = setup(service)
    record = corrections.apply_excerpt(corrections.plan_excerpt(sid, excerpt(kb)["index"], WRONG, RIGHT, GROUND),
                                       "ditto")
    person = service.host._people[ALICE.id]

    class Broken:
        def record(self, *args, **kwargs):
            raise OSError("the disk is gone")
    monkeypatch.setattr(person, "audit", lambda: Broken())
    with pytest.raises(RuntimeError, match="cannot record the undo"):
        corrections.undo(record["id"], "gui")
    assert RIGHT in excerpt(kb)["content"] and corrections.records()[0]["state"] == "applied"


def test_a_correction_that_does_not_fit_an_outdated_text_is_listed_as_outdated(service):  # noqa: F811
    kb, corrections, sid = setup(service)
    corrections.apply_excerpt(corrections.plan_excerpt(sid, excerpt(kb)["index"], WRONG, RIGHT, GROUND), "ditto")
    assert kb.ingest_document(PAGE, TEXT.replace(WRONG, "The RK3566 has no RKLLM."), {"title": "RK3566"},
                              replace=True)
    assert corrections.records()[0]["state"] == "outdated"


def test_ditto_s_archive_is_not_corrected_through_the_service_yet(service):  # noqa: F811
    _, corrections, _ = setup(service)
    with pytest.raises(CorrectionError, match="not made through llmcf-store yet"):
        corrections.plan_archive("entry", "delete", ground=GROUND)
    with pytest.raises(CorrectionError, match="not made through llmcf-store yet"):
        corrections.apply_archive(None, "ditto")


@pytest.mark.parametrize("op, fields", [
    ("knowledge.correction_plan", {"source": "s", "chunk_index": -1, "wrong": "a", "corrected": "b", "ground": "c"}),
    ("knowledge.correction_plan", {"source": "s", "chunk_index": 0, "wrong": 5, "corrected": "b", "ground": "c"}),
    ("knowledge.correction_plan", {"source": "", "chunk_index": 0, "wrong": "a", "corrected": "b", "ground": "c"}),
    ("knowledge.correct", {"source": "s", "chunk_index": 0, "wrong": "a", "corrected": "b", "ground": "c",
                           "content": "a", "proposed_by": ""}),
    ("knowledge.correction_undo", {"id": "kc_1"}),
    ("knowledge.correction_undo", {"id": "", "actor": "gui"}),
])
def test_a_correction_request_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = service.host.handle(ALICE, service.folder, protocol.request(op, **fields), lambda **f: True)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL


def test_a_refused_correction_names_its_reason_as_the_service_s_answer(service):  # noqa: F811
    setup(service)
    reply = service.host.handle(ALICE, service.folder, protocol.request(
        "knowledge.correction_plan", source="nope", chunk_index=0, wrong="a", corrected="b", ground="c"),
        lambda **f: True)
    assert reply["error"] == E_CORRECTION and "no knowledge source" in reply["message"]
