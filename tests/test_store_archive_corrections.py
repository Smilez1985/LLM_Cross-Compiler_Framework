"""Corrections of Ditto's archive and its Markdown export through the store service llmcf-store, part (2c) of step 2 of
the account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts).

A correction of an archive entry (`knowledge.correction_archive_plan`, `knowledge.correct_archive`) is checked in the
service, carried out only on the entry the person was shown, kept in the person's record of corrections with the entry
as it was, and undone by the person in the service. The Markdown export is written by the person's process from the
entries the service hands over in parts (`archive.entries`), with the framework's one Markdown writer; with the
Markdown vault the service refuses it (`archive.export_check`).

A real knowledge base (Qdrant Edge, the fake embedders of test_rag) behind a knowledge host reached in this process;
documentation addresses only."""

import pytest

from orchestrator.Core.archive_markdown import INDEX, PREFIX
from orchestrator.Core.ditto_archive import ArchiveError, Candidate
from orchestrator.Core.knowledge_corrections import ArchivePlan, CorrectionError
from orchestrator.store_service import archive_client, protocol
from orchestrator.store_service.archive_client import ServiceArchive
from orchestrator.store_service.knowledge_client import ServiceCorrections
from tests.test_store_crawl import ALICE, records, service  # noqa: F401 - the fixture

KEY = "target:rk3588/npu_tops"
PAGES = [f"https://example{i}.org/npu" for i in range(1, 9)]
TEXT = "The NPU of the RK3588 has 6 TOPS."
GROUND = "The vendor's datasheet names 8 TOPS in INT4, as the person said."
SOURCE = "https://example5.org/datasheet"


def parts(service, config=None):  # noqa: F811
    kb = service.kb(config)
    return ServiceArchive(kb, actor="gui"), ServiceCorrections(kb)


def same_as_before(found, entry):
    """`found` is `entry` as it was; the restore stamps its own time (DittoArchive.restore sets `updated`)."""
    assert found is not None and found.updated >= entry.updated
    assert found.model_dump(exclude={"updated"}) == entry.model_dump(exclude={"updated"})


def stored(archive, key=KEY, text=TEXT):
    result = archive.record(Candidate(key, text, "sources", PAGES[:2], value_type="number", value="6 TOPS"))
    assert result.outcome == "created", result
    return result.entry


def ask(service, op, **fields):  # noqa: F811
    return service.host.handle(ALICE, service.folder, protocol.request(op, **fields), lambda **f: True)


def test_an_entry_is_deleted_by_a_correction_and_the_persons_undo_brings_it_back(service):  # noqa: F811
    archive, corrections = parts(service)
    entry = stored(archive)
    plan = corrections.plan_archive(entry.id[:8], "delete", ground=GROUND)
    assert isinstance(plan, ArchivePlan) and plan.entry == entry and plan.action == "delete"
    record = corrections.apply_archive(plan, "ditto")
    assert record["kind"] == "archive" and record["key"] == KEY and record["proposed_by"] == "ditto"
    assert archive.get(entry.id) is None
    assert records(service)[-1] == ("knowledge.correct_archive", "ok")
    assert corrections.records()[0]["state"] == "applied"
    with pytest.raises(PermissionError):
        corrections.undo(record["id"], "ditto")
    undone = corrections.undo(record["id"], "gui")
    assert undone["state"] == "undone"
    same_as_before(archive.get(entry.id), entry)   # back as it was, in the service


def test_a_corrected_value_replaces_the_entry_and_its_undo_removes_the_copy_it_made(service):  # noqa: F811
    archive, corrections = parts(service)
    entry = archive.confirm(stored(archive).id)
    plan = corrections.plan_archive(entry.id, "correct", "8 TOPS", "The NPU of the RK3588 has 8 TOPS in INT4.",
                                    [SOURCE, "http://plain.example.org/x"], GROUND)
    assert plan.sources == (SOURCE,) and plan.value == "8 TOPS"
    record = corrections.apply_archive(plan, "ditto")
    corrected = archive.get(entry.id)
    assert corrected.value == "8 tops" and corrected.confirmed_by == "person" and corrected.evidence == [SOURCE]
    (copy,) = archive.copies(KEY)
    assert record["copies"] == [copy.id] and copy.value == "6 tops"
    corrections.undo(record["id"], "cli")
    same_as_before(archive.get(entry.id), entry)
    assert archive.copies(KEY) == []


def test_an_entry_that_changed_since_it_was_shown_is_not_corrected(service):  # noqa: F811
    archive, corrections = parts(service)
    entry = stored(archive)
    plan = corrections.plan_archive(entry.id, "delete", ground=GROUND)
    archive.confirm(entry.id)   # meanwhile
    with pytest.raises(CorrectionError, match="changed since it was shown"):
        corrections.apply_archive(plan, "ditto")
    assert archive.get(entry.id) is not None and corrections.records() == []
    assert records(service)[-1] == ("knowledge.correct_archive", "error")


def test_the_same_proposal_is_the_same_plan_twice(service):  # noqa: F811
    archive, corrections = parts(service)
    entry = stored(archive)
    first = corrections.plan_archive(entry.id, "delete", ground=GROUND)
    again = corrections.plan_archive(entry.id, "delete", ground=GROUND)
    assert first == again and first.entry.model_dump_json() == again.entry.model_dump_json()   # the tool's binding


def test_a_proposal_that_cannot_be_carried_out_says_why(service):  # noqa: F811
    archive, corrections = parts(service)
    entry = stored(archive)
    archive.confirm(entry.id)
    stored_copy = archive.record(Candidate(KEY, "The NPU of the RK3588 has 7 TOPS.", "sources", PAGES[2:4],
                                           value_type="number", value="7 TOPS"))
    assert stored_copy.outcome == "replaced"
    (copy,) = archive.copies(KEY)
    for args, why in (((entry.id, "rename"), "deleted or corrected"),
                      ((entry.id, "delete"), "needs its ground"),
                      ((copy.id, "delete", "", "", None, GROUND), "a copy is not corrected"),
                      (("ffffffffff", "delete", "", "", None, GROUND), "cannot be read"),
                      ((entry.id, "correct", "8 TOPS", "The NPU has 8 TOPS.", [], GROUND), "public https source")):
        with pytest.raises(CorrectionError, match=why):
            corrections.plan_archive(*args)


@pytest.mark.parametrize("op, fields", [
    ("knowledge.correction_archive_plan", {"action": "delete", "ground": "g"}),
    ("knowledge.correction_archive_plan", {"entry_id": "x", "action": "delete", "ground": 5}),
    ("knowledge.correction_archive_plan", {"entry_id": "x", "action": "delete", "sources": "https://a.example.org"}),
    ("knowledge.correct_archive", {"entry_id": "x", "action": "delete", "ground": "g", "proposed_by": "ditto"}),
    ("knowledge.correct_archive", {"entry_id": "x", "action": "delete", "ground": "g", "shown": {}}),
])
def test_an_archive_correction_s_fields_are_checked(service, op, fields):  # noqa: F811
    reply = ask(service, op, **fields)
    assert reply["ok"] is False and reply["error"] == protocol.E_PROTOCOL


# --- the Markdown export --------------------------------------------------------------------------------------------

def test_the_markdown_export_is_written_here_from_the_entries_the_service_hands_over(service, tmp_path,  # noqa: F811
                                                                                      monkeypatch):
    archive, _ = parts(service)
    for i in range(3):
        stored(archive, key=f"target:rk3588/part{i}", text=f"Part {i} of the RK3588 is documented.")
    asked = []
    original = service.call

    def counting(op, **fields):
        asked.append(op)
        return original(op, **fields)
    monkeypatch.setattr(archive_client, "ENTRIES_PART", 1)
    archive.knowledge._call = counting
    destination = tmp_path / "exports"
    destination.mkdir()
    export = archive.export_markdown(destination)
    assert export.entries == 3 and export.topics == 1 and export.copies_left_out == 0
    assert export.folder.parent == destination and export.folder.name.startswith(PREFIX)
    topic = (export.folder / "target" / "rk3588.md").read_text(encoding="utf-8")
    assert all(f"Part {i} of the RK3588 is documented." in topic for i in range(3))
    assert (export.folder / INDEX).is_file()
    assert asked.count("archive.entries") == 3 and "archive.export_check" in asked
    assert not any(service.folder in p.parents for p in export.folder.rglob("*"))   # nothing in the service's folder


def test_an_export_into_a_folder_that_is_none_is_refused_before_anything_is_written(service, tmp_path):  # noqa: F811
    archive, _ = parts(service)
    with pytest.raises(ValueError, match="is not a folder"):
        archive.export_markdown(tmp_path / "missing")


def test_with_the_markdown_vault_the_service_refuses_the_export(service, tmp_path):  # noqa: F811
    archive, _ = parts(service, {"knowledge_store": "vault"})
    with pytest.raises(ArchiveError, match="Markdown already"):
        archive.export_markdown(tmp_path)
    assert list(tmp_path.glob(PREFIX + "*")) == []
