"""Ditto's archive through the store service llmcf-store, part (2c) of step 2 of the account llmcf (docs/DESIGN.md,
Secrets, sign-in and accounts): reading it (`archive.overview`, `archive.entries`, `archive.get`, `archive.read_keys`,
`archive.resolve_id`, `archive.copies`, `archive.search`) and Ditto's offers (`archive.record`), every rule of the
archive checked in the service (Core/ditto_archive.DittoArchive) and every offer recorded in the person's record of
changes.

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process;
documentation addresses only."""

from types import SimpleNamespace

import pytest

from orchestrator.Core.ditto_archive import ArchiveError, Candidate
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.store_service import archive_client, client, protocol
from orchestrator.store_service.archive_client import ServiceArchive
from orchestrator.store_service.knowledge_client import ServiceKnowledge
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

KEY = "target:rk3588/npu"
PAGES = [f"https://example{i}.org/npu" for i in range(1, 9)]
TEXT = "The NPU of the RK3588 runs quantized models."


def archive_of(service, config=None):  # noqa: F811
    return ServiceArchive(service.kb(config))


def offer(archive, text=TEXT, key=KEY, evidence=None, ground="sources"):
    return archive.record(Candidate(key, text, ground, evidence or PAGES[:2]))


def ask(service, op, settings=None, **fields):  # noqa: F811
    request = protocol.request(op, **fields)
    if settings is not None:
        request["settings"] = settings
    return service.host.handle(ALICE, service.folder, request, lambda **f: True)


def test_an_offer_is_stored_by_the_service_and_read_back_as_the_archive_reads_it(service):  # noqa: F811
    archive = archive_of(service)
    result = offer(archive)
    assert result.outcome == "created" and result.entry is not None and result.entry.key == KEY
    assert result.entry.status == "unconfirmed" and result.entry.independent_sources == 2
    entry = archive.get(result.entry.id)
    assert entry is not None and entry.text == TEXT and entry.evidence == PAGES[:2]
    assert entry.origins == {PAGES[0]: "other", PAGES[1]: "other"}   # worked out in the service
    assert [e.id for e in archive.entries()] == [entry.id]
    assert archive.read_keys([KEY, "target:rk3588/gpu"]) == [entry]
    (hit,) = archive.search("NPU quantized models")
    assert hit.entry.id == entry.id and isinstance(hit.score, float)
    overview = archive.overview()
    assert overview["entries"] == 1 and overview["confirmed"] == 0 and overview["copies"] == 0
    assert overview["level"] == "mid" and overview["needed"] == 5
    assert records(service)[-1] == ("archive.record", "ok")


def test_the_record_of_an_offer_keeps_the_sentence_only_by_its_length_and_sha256(service):  # noqa: F811
    from orchestrator.store_service.knowledge import AUDIT_FILE
    from orchestrator.tools.audit import AuditLog
    offer(archive_of(service))
    (last,) = AuditLog(service.folder / AUDIT_FILE).entries(limit=1)
    assert TEXT not in str(last)
    assert KEY in str(last) and "created" in str(last)   # the key and how the offer ended


def test_the_same_claim_adds_its_evidence_and_the_persons_level_decides_the_confirmation(service):  # noqa: F811
    archive = archive_of(service, {"ditto_archive_security": "low"})
    assert archive.level() == "low" and archive.needed() == 3
    assert offer(archive).outcome == "created"
    merged = offer(archive, evidence=PAGES[2:3])
    assert merged.outcome == "merged" and merged.entry.independent_sources == 3
    assert merged.entry.status == "confirmed" and merged.entry.confirmed_by == "ditto"
    assert archive.overview()["level"] == "low"
    # At the level "high" three sources do not confirm a new key.
    strict = archive_of(service, {"ditto_archive_security": "high"})
    created = offer(strict, key="target:rk3588/cpu", text="The RK3588 has eight CPU cores.", evidence=PAGES[:3])
    assert created.outcome == "created" and created.entry.status == "unconfirmed"


def test_the_service_drops_what_the_archives_rules_refuse_and_counts_it(service):  # noqa: F811
    archive = archive_of(service)
    dropped = offer(archive, text="The build log is in /var/lib/builds/npu.log on the board.")
    assert dropped.outcome == "dropped" and dropped.reason == "it holds a path" and dropped.entry is None
    assert offer(archive, key="rk3588").reason == "the key is not kind:subject/property"
    assert offer(archive, evidence=["/home/jane/build.log"]).outcome == "dropped"
    overview = archive.overview()
    assert overview["entries"] == 0 and overview["dropped"] == 3
    assert overview["last_drop"] == "the evidence is not a public https address or a build or test label"
    assert records(service)[-3:] == [("archive.record", "ok")] * 3   # recorded, with how it ended


def test_an_offer_too_long_for_the_service_is_dropped_never_raised(service):  # noqa: F811
    archive = archive_of(service)
    result = offer(archive, text="x" * 5000)
    assert result.outcome == "dropped" and "text" in result.reason
    many = offer(archive, evidence=[f"https://example{i}.org/a" for i in range(300)])   # the first ones count
    assert many.outcome == "created" and len(many.entry.evidence) == 20


def test_an_archive_that_cannot_be_reached_is_unavailable_for_an_offer():
    from orchestrator.store_service.knowledge_client import StoreNotAnswering
    now = [0.0]

    def refuse(op, **fields):
        raise client.StoreUnavailable("llmcf-store does not run")

    def sleep(seconds):
        now[0] += seconds
    # the request waits 30 seconds for the system to start the service again (DESIGN round 153), then did not run
    archive = ServiceArchive(ServiceKnowledge(SimpleNamespace(config={}), call=refuse, sleep=sleep,
                                              clock=lambda: now[0]))
    result = offer(archive)
    assert result.outcome == "unavailable" and "did not answer for 30 seconds" in result.reason
    assert now[0] >= 30   # it waited the 30 seconds (on the clock it was given), never more
    with pytest.raises(StoreNotAnswering, match="does not run"):   # reading says so
        archive.entries()


def test_an_id_is_resolved_from_its_beginning_and_a_short_or_unknown_one_is_the_archives_error(service):  # noqa: F811
    archive = archive_of(service)
    entry = offer(archive).entry
    assert archive.resolve_id(entry.id[:8].upper()) == entry.id
    assert archive.resolve_id(entry.id) == entry.id
    with pytest.raises(ArchiveError, match="at least six characters"):
        archive.resolve_id("abc")
    with pytest.raises(ArchiveError, match="no archive entry or copy"):
        archive.resolve_id("ffffffffff")
    assert archive.get("not-an-id") is None and archive.copies(KEY) == []


def test_the_entries_are_read_in_parts_newest_first(service, monkeypatch):  # noqa: F811
    archive = archive_of(service)
    keys = [f"target:rk3588/part{i}" for i in range(5)]
    for i, key in enumerate(keys):
        assert offer(archive, key=key, text=f"Part {i} of the RK3588 is documented.").outcome == "created"
    asked = []
    original = service.call

    def counting(op, **fields):
        asked.append(op)
        return original(op, **fields)
    monkeypatch.setattr(archive_client, "ENTRIES_PART", 2)
    archive.knowledge._call = counting
    found = archive.entries()
    assert [e.key for e in found] == list(reversed(keys)) and asked.count("archive.entries") == 3
    assert archive.entries(status="confirmed") == [] and len(archive.entries(kind="")) == 5


def test_an_entry_the_framework_cannot_read_is_a_knowledge_base_error():
    def answer(op, **fields):
        return {"ok": True, "entry": {"id": "x", "key": "no key"}}
    archive = ServiceArchive(ServiceKnowledge(SimpleNamespace(config={}), call=answer))
    with pytest.raises(KnowledgeBaseError, match="cannot read"):
        archive.get("x")


def test_a_search_without_words_asks_nothing():
    def never(op, **fields):
        raise AssertionError(op)
    assert ServiceArchive(ServiceKnowledge(SimpleNamespace(config={}), call=never)).search("   ") == []


@pytest.mark.parametrize("op,fields", [
    ("archive.entries", {"status": "pending"}),
    ("archive.entries", {"kind": "copies"}),
    ("archive.entries", {"count": 201}),
    ("archive.get", {"id": ""}),
    ("archive.read_keys", {"keys": "target:rk3588/npu"}),
    ("archive.read_keys", {"keys": ["k"] * 201}),
    ("archive.search", {"query": ""}),
    ("archive.search", {"query": "npu", "limit": 0}),
    ("archive.record", {"key": KEY, "text": TEXT, "evidence": "https://example1.org/a"}),
    ("archive.record", {"key": KEY, "text": TEXT, "passages": ["x"]}),
    ("archive.record", {"text": TEXT}),
])
def test_an_archive_request_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = ask(service, op, **fields)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL


def test_a_level_the_archive_does_not_know_is_refused(service):  # noqa: F811
    reply = ask(service, "archive.overview", settings={"ditto_archive_security": "paranoid"})
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL
    assert ask(service, "archive.overview", settings={"ditto_archive_security": "High"})["overview"]["needed"] == 7


def test_the_service_routes_the_archive_to_the_callers_knowledge_host(service, monkeypatch):  # noqa: F811
    from orchestrator.store_service.folders import FolderState
    from orchestrator.store_service.service import StoreService
    store = StoreService(service.folder.parent, knowledge=service.host)
    monkeypatch.setattr(store, "_folder", lambda caller: FolderState(service.folder))
    offer(archive_of(service))
    assert store.handle(ALICE, protocol.request("archive.overview"))["overview"]["entries"] == 1
    reply = store.handle(ALICE, protocol.request("archive.unknown"))
    assert reply["ok"] is False and reply["error"] == protocol.E_UNKNOWN_OP
