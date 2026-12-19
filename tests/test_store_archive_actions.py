"""The person's own actions on Ditto's archive through the store service llmcf-store, part (2c) of step 2 of the account
llmcf (docs/DESIGN.md, Secrets, sign-in and accounts): confirming, taking a confirmation back, deleting, undoing a
replacement and accepting the expert's verdict (`archive.confirm`, `archive.unconfirm`, `archive.delete`,
`archive.undo`, `archive.accept_expert`). Only the person (actor gui or cli) does them; each is written to the person's
record of changes before anything changes, and its outcome after.

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process;
documentation addresses only."""

import pytest

from orchestrator.Core.ditto_archive import ArchiveError, Candidate
from orchestrator.store_service import protocol
from orchestrator.store_service.archive_client import ServiceArchive
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

KEY = "target:rk3588/npu_tops"
PAGES = [f"https://example{i}.org/npu" for i in range(1, 9)]
TEXT = "The NPU of the RK3588 has 6 TOPS."


def archive_of(service, actor="gui"):  # noqa: F811
    return ServiceArchive(service.kb(), actor=actor)


def stored(archive, text=TEXT, value="6 TOPS", evidence=None):
    result = archive.record(Candidate(KEY, text, "sources", evidence or PAGES[:2], value_type="number", value=value))
    assert result.outcome in ("created", "replaced"), result
    return result.entry


def ask(service, op, **fields):  # noqa: F811
    return service.host.handle(ALICE, service.folder, protocol.request(op, **fields), lambda **f: True)


def test_the_person_confirms_and_takes_the_confirmation_back_each_recorded_first(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    confirmed = archive.confirm(entry.id)
    assert confirmed.status == "confirmed" and confirmed.confirmed_by == "person"
    assert archive.get(entry.id).status == "confirmed"
    assert records(service)[-2:] == [("archive.confirm", "started"), ("archive.confirm", "ok")]
    back = archive_of(service, "cli").unconfirm(entry.id)
    assert back.status == "unconfirmed" and back.confirmed_by is None
    assert records(service)[-2:] == [("archive.unconfirm", "started"), ("archive.unconfirm", "ok")]


@pytest.mark.parametrize("actor", ["", "ditto", "mcp", "GUI"])
def test_only_the_person_acts_on_the_archive_and_a_refusal_is_recorded(service, actor):  # noqa: F811
    entry = stored(archive_of(service))
    other = archive_of(service, actor)
    for act in (lambda: other.confirm(entry.id), lambda: other.unconfirm(entry.id), lambda: other.delete(entry.id),
                lambda: other.undo(KEY), lambda: other.accept_expert(entry.id, PAGES[5:6])):
        with pytest.raises(PermissionError, match="person's own action"):
            act()
    assert archive_of(service).get(entry.id) == entry   # nothing changed
    assert [r for r in records(service) if r[1] == "started"] == []
    assert records(service)[-5:] == [("archive.confirm", "error"), ("archive.unconfirm", "error"),
                                     ("archive.delete", "error"), ("archive.undo", "error"),
                                     ("archive.accept_expert", "error")]


def test_the_person_deletes_an_entry_and_a_second_delete_finds_nothing(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    assert archive.delete(entry.id) is True and archive.get(entry.id) is None
    assert archive.delete(entry.id) is False
    assert records(service)[-4:] == [("archive.delete", "started"), ("archive.delete", "ok"),
                                     ("archive.delete", "started"), ("archive.delete", "ok")]


def test_the_undo_brings_the_persons_confirmed_text_back(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    archive.confirm(entry.id)
    newer = stored(archive, text="The NPU of the RK3588 reaches 7 TOPS at INT8.", value="7 TOPS", evidence=PAGES[2:4])
    assert newer.text.endswith("INT8.") and newer.value == "7 tops"
    (copy,) = archive.copies(KEY)
    assert copy.text == TEXT and copy.copied_from == entry.id
    with pytest.raises(ArchiveError, match="cannot be confirmed"):
        archive.confirm(copy.id)
    restored = archive.undo(KEY)
    assert restored.id == entry.id and restored.text == TEXT and restored.status == "confirmed"
    assert [c.text for c in archive.copies(KEY)] == [newer.text]
    assert records(service)[-2:] == [("archive.undo", "started"), ("archive.undo", "ok")]


def test_an_undo_without_a_replacement_is_the_archives_error_and_recorded(service):  # noqa: F811
    archive = archive_of(service)
    stored(archive)
    with pytest.raises(ArchiveError, match="nothing to undo"):
        archive.undo(KEY)
    assert records(service)[-2:] == [("archive.undo", "started"), ("archive.undo", "error")]


def test_the_expert_s_same_value_merges_its_sources_and_the_person_confirms(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    accepted = archive.accept_expert(entry.id, ["https://example5.org/datasheet", "http://plain.example.org/x"])
    assert accepted.status == "confirmed" and accepted.confirmed_by == "person"
    assert accepted.evidence == [*PAGES[:2], "https://example5.org/datasheet"] and accepted.value == entry.value
    assert archive.copies(KEY) == []


def test_another_value_replaces_the_entry_and_keeps_the_persons_one_as_a_copy(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    archive.confirm(entry.id)
    accepted = archive.accept_expert(entry.id, ["https://example5.org/datasheet"], "8 TOPS",
                                     "The NPU of the RK3588 has 8 TOPS in INT4.")
    assert accepted.id == entry.id and accepted.value == "8 tops" and accepted.text.endswith("INT4.")
    (copy,) = archive.copies(KEY)
    assert copy.value == "6 tops"
    assert archive.undo(KEY).value == "6 tops"


def test_a_corrected_value_with_a_private_sentence_or_no_source_changes_nothing(service):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    for value, text, sources, why in (("8 TOPS", "The NPU has 8 TOPS.", [], "public https source"),
                                      ("8 TOPS", "The NPU at /home/alice has 8 TOPS.", PAGES[5:6], "nothing"),
                                      ("eight", "The NPU has eight TOPS.", PAGES[5:6], "no number value")):
        with pytest.raises(ArchiveError, match=why):
            archive.accept_expert(entry.id, sources, value, text)
    assert archive.get(entry.id) == entry
    with pytest.raises(ArchiveError, match="no archive entry"):
        archive.accept_expert("not-an-id", PAGES[5:6])


def test_without_its_record_of_changes_no_action_changes_anything(service, monkeypatch):  # noqa: F811
    archive = archive_of(service)
    entry = stored(archive)
    person = service.host._people[ALICE.id]

    def refuse(*args, **kwargs):
        raise OSError("the disk is full")
    monkeypatch.setattr(person.audit(), "record", refuse)
    with pytest.raises(RuntimeError, match="record of changes cannot take this action"):
        archive.delete(entry.id)
    with pytest.raises(RuntimeError, match="nothing was changed"):
        archive.confirm(entry.id)
    monkeypatch.undo()
    assert archive.get(entry.id) == entry


@pytest.mark.parametrize("op,fields", [
    ("archive.confirm", {"actor": "gui"}),
    ("archive.unconfirm", {"id": "x" * 101, "actor": "gui"}),
    ("archive.delete", {"id": "x", "actor": 1}),
    ("archive.undo", {"actor": "gui"}),
    ("archive.accept_expert", {"id": "x", "sources": "https://example5.org/a", "actor": "gui"}),
    ("archive.accept_expert", {"id": "x", "sources": [], "value": 8, "actor": "gui"}),
])
def test_an_action_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = ask(service, op, **fields)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL
