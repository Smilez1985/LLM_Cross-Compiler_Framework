"""Snapshots of Ditto's archive (DESIGN, Ditto; decision round 173): the whole archive in one file beside those of the
knowledge base, told apart by the file's header; a restore checks the file first, saves what it replaces and embeds the
texts again when the embedding model changed; only the person makes and restores one, here, in llmcf-store, at the
command line and in the window. Real storage (Qdrant Edge and the Markdown vault) with the fake embedders."""

import gzip
import json
from types import SimpleNamespace

import pytest

from orchestrator.Core import archive_snapshots, knowledge_snapshots
from orchestrator.Core.ditto_archive import ArchiveError, Candidate, DittoArchive
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.store_service.archive_client import ServiceArchive
from test_rag import FakeEmbedder, make_rag  # noqa: F401 - the fixture
from test_store_crawl import records, service  # noqa: F401 - the fixture
from test_store_move import mover, person  # noqa: F401 - the fixture

KEY = "target:rk3588/npu_tops"
PAGE = "https://docs.example.org/npu"


def offer(archive, value="6 TOPS", key=KEY, host="a"):
    result = archive.record(Candidate(key, f"The NPU has {value}.", "sources",
                                      [f"https://{host}.example.org/x", f"https://www.{host}-notes.org/y"],
                                      "number", value))
    assert result.outcome in ("created", "replaced"), result
    return result.entry


def said(archive):
    """The archive as the person sees it: every entry and copy without the stamps a read computes."""
    return sorted((e.kind, e.key, e.text, e.status, e.confirmed_by, tuple(e.evidence))
                  for e in archive.entries(kind=""))


@pytest.fixture(params=["qdrant-edge", "vault"])
def filled(request, make_rag):  # noqa: F811
    """An archive with a confirmed entry whose earlier confirmed text is kept as a copy, and a second entry."""
    rag = make_rag(knowledge_store=request.param)
    archive = DittoArchive(lambda: rag, rag.config)
    archive.confirm(offer(archive).id)
    archive.confirm(offer(archive, "7 TOPS", host="b").id)
    offer(archive, "32 GB", "target:rk3588/ram", "c")
    assert len(archive.entries()) == 2 and len(archive.entries(kind="copy")) == 1
    return rag, archive


class TestMakeAndRestore:

    def test_a_restore_brings_the_whole_archive_back_and_saves_what_it_replaces(self, filled):
        rag, archive = filled
        before = said(archive)
        name = archive.create_snapshot()
        assert name.startswith("archive_") and [s.name for s in archive.snapshots()] == [name]
        archive.delete(archive.entries()[0].id)
        offer(archive, "9 TOPS", "target:rk3576/npu_tops", "d")
        changed = said(archive)
        look = archive.look_at_snapshot(name)
        assert (look.entries, look.confirmed, look.copies, look.embeds_again) == (2, 1, 1, False)
        assert bool(look.model) is not rag.vault_mode() and said(archive) == changed, "looking changes nothing"
        done = archive.restore_snapshot(name)
        assert said(archive) == before and (done.entries, done.copies, done.embedded_again) == (2, 1, False)
        assert done.backup.startswith("archive_pre_restore_")
        assert archive.search("NPU TOPS")[0].entry.key == KEY
        archive.restore_snapshot(done.backup)
        assert said(archive) == changed

    def test_an_empty_archive_has_nothing_to_save_and_needs_no_backup(self, filled):
        _rag, archive = filled
        name, before = archive.create_snapshot(), said(archive)
        for entry in archive.entries(kind=""):
            archive.delete(entry.id)
        with pytest.raises(ArchiveError, match="nothing to save"):
            archive.create_snapshot()
        assert archive.restore_snapshot(name).backup == "" and said(archive) == before

    def test_the_knowledge_base_and_the_archive_never_take_each_other_s_snapshot(self, filled):
        rag, archive = filled
        assert rag.ingest_document(PAGE, "# NPU\n\nThe NPU runs quantized models.", {"title": "NPU"})
        own, theirs = archive.create_snapshot(), rag.create_snapshot("archive_by_name_only")
        kept, count = said(archive), rag.get_status()["vector_count"]
        assert rag.restore_snapshot(own) is False and "Ditto's archive" in rag.last_restore_problem
        assert rag.last_backup is None, "refused before a backup is made"
        for act in (archive.restore_snapshot, archive.look_at_snapshot):
            with pytest.raises(KnowledgeBaseError, match="snapshot of the knowledge base"):
                act(theirs)
            with pytest.raises(KnowledgeBaseError, match="There is no snapshot"):
                act("../" + own)
        with pytest.raises(KnowledgeBaseError, match="holds the collection ditto_archive"):
            rag.with_collection("framework_knowledge", lambda store: store.restore_file(
                rag.snapshot_dir / f"{own}.jsonl.gz"))
        assert said(archive) == kept and rag.get_status()["vector_count"] == count

    def test_the_list_says_what_each_holds_and_an_ai_s_list_leaves_the_archive_out(self, filled):
        rag, archive = filled
        rag.ingest_document(PAGE, "# NPU\n\nThe NPU runs quantized models.", {"title": "NPU"})
        base = rag.create_snapshot("base")
        own = archive.create_snapshot()
        backup = archive.restore_snapshot(own).backup
        listed = {s.name: s for s in knowledge_snapshots.list_snapshots(rag.snapshot_dir)}
        assert {n: s.holds for n, s in listed.items()} == {base: "knowledge", own: "archive", backup: "archive"}
        assert listed[own].what == "snapshot of Ditto's archive" and "before an earlier" in listed[backup].what
        assert rag.list_snapshots() == [base]
        assert knowledge_snapshots.newest_size(rag.snapshot_dir) == listed[base].size_bytes
        exported = rag.snapshot_dir.parent / "stick"
        exported.mkdir()
        assert all(r.ok for r in knowledge_snapshots.export_snapshots(rag.snapshot_dir, [own], exported))


class TestAnotherModel:

    @pytest.mark.temp_budget(800, reason="two embedding models, each with two collections of Qdrant Edge")
    def test_the_texts_are_embedded_again_for_the_model_in_use(self, make_rag):  # noqa: F811
        first = make_rag(embedder=FakeEmbedder("fake/model-a", 32))
        archive = DittoArchive(lambda: first, first.config)
        archive.confirm(offer(archive).id)
        name, before = archive.create_snapshot(), said(archive)
        first.close()
        rag = make_rag(embedder=FakeEmbedder("fake/model-b", 16))
        archive = DittoArchive(lambda: rag, rag.config)
        archive.delete(archive.entries()[0].id)
        offer(archive, "9 TOPS", "target:rk3576/npu_tops", "d")
        look = archive.look_at_snapshot(name)
        assert look.embeds_again and look.model == "fake/model-a"
        assert archive.restore_snapshot(name).embedded_again and said(archive) == before
        assert archive.search("NPU TOPS")[0].entry.key == KEY

    def test_a_snapshot_of_the_vault_goes_into_qdrant_edge(self, make_rag):  # noqa: F811
        vault = make_rag(knowledge_store="vault")
        archive = DittoArchive(lambda: vault, vault.config)
        offer(archive)
        name, before = archive.create_snapshot(), said(archive)
        vault.close()
        rag = make_rag(knowledge_store="qdrant-edge")
        archive = DittoArchive(lambda: rag, rag.config)
        look = archive.look_at_snapshot(name)
        assert (look.model, look.embeds_again) == ("", True)
        archive.restore_snapshot(name)
        assert said(archive) == before and archive.search("NPU TOPS")


class TestNothingIsLost:

    def rewrite(self, path, change):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            header, *lines = f.read().splitlines()
        points = change([json.loads(line) for line in lines])
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.write("\n".join([header, *(p if isinstance(p, str) else json.dumps(p) for p in points)]) + "\n")

    @pytest.mark.parametrize("change", [
        lambda points: [{**points[0], "id": "5d6c3c43-9a0e-4a52-9a43-5f0f5c6f1d77"}, *points[1:]],
        lambda points: [{**points[0], "payload": {**points[0]["payload"], "key": "not a key"}}, *points[1:]],
        lambda points: [{**points[0], "payload": {**points[0]["payload"], "content": ""}}, *points[1:]],
        lambda points: [{"id": points[0]["id"]}, *points[1:]],
        lambda points: [*points, "{cut off"],
    ], ids=["another key's id", "no key", "no text", "no fields", "cut off"])
    def test_a_damaged_snapshot_is_refused_before_anything_changes(self, filled, change):
        rag, archive = filled
        name, before = archive.create_snapshot(), said(archive)
        self.rewrite(rag.snapshot_dir / f"{name}.jsonl.gz",
                     lambda points: change(sorted(points, key=lambda p: p["payload"]["kind"] == "copy")))
        with pytest.raises(KnowledgeBaseError, match="broken point"):
            archive.restore_snapshot(name)
        assert said(archive) == before and len(archive.snapshots()) == 1, "no backup for a refused restore"

    def test_without_room_for_the_backup_nothing_is_restored(self, filled, monkeypatch):
        _rag, archive = filled
        name, before = archive.create_snapshot(), said(archive)
        monkeypatch.setattr(knowledge_snapshots, "_disk_usage",
                            lambda path: SimpleNamespace(total=10**12, used=10**12, free=0))
        with pytest.raises(knowledge_snapshots.SnapshotNoRoom, match="before the restore"):
            archive.restore_snapshot(name)
        with pytest.raises(knowledge_snapshots.SnapshotNoRoom, match="Not enough disk space for the snapshot: "):
            archive.create_snapshot()
        assert said(archive) == before and len(archive.snapshots()) == 1

    def test_a_write_that_breaks_names_the_backup_which_brings_everything_back(self, filled, monkeypatch):
        rag, archive = filled
        name, before = archive.create_snapshot(), said(archive)
        kind = rag.with_collection("ditto_archive", type)
        with monkeypatch.context() as broken:
            broken.setattr(kind, "upsert", lambda self, points: (_ for _ in ()).throw(OSError("the disk went away")))
            with pytest.raises(ArchiveError, match="is in the snapshot archive_pre_restore_"):
                archive.restore_snapshot(name)
        backup = next(s.name for s in archive.snapshots() if s.name.startswith(archive_snapshots.BEFORE_RESTORE))
        archive.restore_snapshot(backup)
        assert said(archive) == before


class TestInTheService:

    def test_the_person_makes_looks_and_restores_each_recorded_first(self, service):  # noqa: F811
        archive = ServiceArchive(service.kb(), actor="gui")
        archive.confirm(offer(archive).id)
        before = said(archive)
        name = archive.create_snapshot()
        assert records(service)[-2:] == [("archive.snapshot", "started"), ("archive.snapshot", "ok")]
        assert [s.name for s in archive.snapshots()] == [name] and service.kb().list_snapshots() == []
        assert [s.holds for s in service.kb().snapshot_files()] == ["archive"]
        archive.delete(archive.entries()[0].id)
        offer(archive, "9 TOPS", "target:rk3576/npu_tops", "d")
        look = archive.look_at_snapshot(name)
        assert (look.entries, look.confirmed, look.copies, look.embeds_again) == (1, 1, 0, False)
        done = archive.restore_snapshot(name)
        assert said(archive) == before and done.backup.startswith("archive_pre_restore_") and done.entries == 1
        assert records(service)[-2:] == [("archive.snapshot_restore", "started"), ("archive.snapshot_restore", "ok")]

    @pytest.mark.parametrize("actor", ["", "ditto", "mcp"])
    def test_nobody_but_the_person_does(self, service, actor):  # noqa: F811
        archive = ServiceArchive(service.kb(), actor="cli")
        offer(archive)
        name, before = archive.create_snapshot(), said(archive)
        other = ServiceArchive(service.kb(), actor=actor)
        for act in (other.create_snapshot, lambda: other.restore_snapshot(name)):
            with pytest.raises(PermissionError, match="person's own action"):
                act()
        assert said(archive) == before and len(archive.snapshots()) == 1

    def test_an_answer_of_another_shape_is_refused(self, service, monkeypatch):  # noqa: F811
        archive = ServiceArchive(service.kb(), actor="gui")
        monkeypatch.setattr(archive, "_request", lambda op, **fields: {"look": {"name": "x", "entries": "many"}})
        with pytest.raises(KnowledgeBaseError, match="cannot read"):
            archive.look_at_snapshot("x")

    @pytest.mark.temp_budget(800, reason="the person's store and the service's, each with two collections")
    def test_an_old_snapshot_of_the_archive_moves_and_restores(self, service, person):  # noqa: F811
        rag = person()
        own = DittoArchive(lambda: rag, rag.config)
        own.confirm(offer(own).id)
        name, before = own.create_snapshot(), said(own)
        moving = mover(service, rag)
        moving.move(rag)
        for way in ("as_is", "recompute"):
            moved = moving.move_snapshot(rag, name, way, actor="gui")["moved_as"]
            archive = ServiceArchive(service.kb(rag.config), actor="gui")
            archive.delete(archive.entries()[0].id)
            archive.restore_snapshot(moved)
            assert said(archive) == before and archive.search("NPU TOPS"), way


class TestTheCommandLine:

    @pytest.fixture
    def run(self, filled, monkeypatch):
        from click.testing import CliRunner

        from orchestrator import cli
        monkeypatch.setattr(cli, "_archive", lambda ctx: filled[1])
        return lambda *args, **more: CliRunner().invoke(cli.ditto_archive, list(args), obj=cli.FrameworkContext(),
                                                       **more)

    def test_make_ask_and_restore(self, run, filled):
        archive = filled[1]
        before = said(archive)
        name = json.loads(run("snapshot", "--json").output)["snapshot"]
        assert "Snapshot made: archive_" in run("snapshot").output
        archive.delete(archive.entries()[0].id)
        changed = said(archive)
        asked = " ".join(run("restore", name, input="n\n").output.split())
        assert "In the snapshot: entries 2, confirmed 1, copies 1" in asked and "Nothing was changed" in asked
        assert "In the archive now: entries 1," in asked and said(archive) == changed
        done = run("restore", name, "--yes", "--json")
        assert done.exit_code == 0 and json.loads(done.output)["backup"].startswith("archive_pre_restore_")
        assert said(archive) == before
        assert run("restore", name, "--json").exit_code == 2 and run("restore", "nope", "--yes").exit_code == 1


class TestTheWindow:

    @pytest.fixture
    def window(self, qapp, tmp_path, monkeypatch):
        pytest.importorskip("PySide6")
        from orchestrator.Core.config_manager import ConfigManager
        from orchestrator.gui import ditto_archive_window as module
        from test_ditto_archive_gui import FakeArchive, make_entry, on_gui_thread, wait_until

        class Archive(FakeArchive):
            files = [knowledge_snapshots.SnapshotFile("archive_2", tmp_path / "b", 2048, 2.0, "archive"),
                     knowledge_snapshots.SnapshotFile("archive_1", tmp_path / "a", 1024, 1.0, "archive")]

            def snapshots(self):
                return self.files

            def create_snapshot(self):
                self.calls.append(("create", (), on_gui_thread()))
                return "archive_3"

            def look_at_snapshot(self, name):
                return archive_snapshots.SnapshotLook(name, "then", 1, 4, 3, 2, "a/model", True)

            def restore_snapshot(self, name):
                self.calls.append(("restore", (name,), on_gui_thread()))
                return archive_snapshots.ArchiveRestored(name, "archive_pre_restore_9", 4, 2, True)

        archive, told, asked = Archive([make_entry(1)]), [], []
        monkeypatch.setattr(module, "plain_box", lambda parent, kind, title, text: told.append((kind, text)))
        framework = SimpleNamespace(config=ConfigManager(tmp_path / "configs"), ditto_archive=archive)
        shown = module.DittoArchiveWindow(framework, None, lang="de")

        def settle():
            wait_until(qapp, lambda: not shown._jobs)
        settle()

        def answer(choice, yes):
            monkeypatch.setattr(module.QInputDialog, "getItem", lambda parent, title, label, items, *rest: (
                items[choice] if choice is not None else "", choice is not None))
            monkeypatch.setattr(module, "ask", lambda parent, title, text: asked.append(text) or yes)
        yield SimpleNamespace(it=shown, archive=archive, told=told, asked=asked, settle=settle, answer=answer)
        shown.close()
        shown.deleteLater()

    def test_the_button_makes_one_off_the_gui_thread(self, window):
        window.it.btn_snapshot.click()
        assert not window.it.btn_snapshot.isEnabled() and not window.it.btn_restore.isEnabled()
        window.settle()
        assert ("create", (), False) in window.archive.calls and window.it.btn_restore.isEnabled()
        assert window.it.lbl_state.text() == "Schnappschuss gemacht: archive_3"

    @pytest.mark.parametrize("choice,yes,restored", [(None, True, []), (1, False, []), (1, True, ["archive_1"])])
    def test_the_person_chooses_sees_and_says_yes(self, window, choice, yes, restored):
        window.answer(choice, yes)
        window.it.btn_restore.click()
        window.settle()
        assert [args[0] for name, args, _gui in window.archive.calls if name == "restore"] == restored
        if choice is not None:
            question, = window.asked
            assert "Im Schnappschuss: Einträge 4, bestätigt 3, Kopien 2" in question and "neu eingebettet" in question
            assert "Jetzt im Archiv: Einträge 1," in question
        if restored:
            assert window.told == [("information", "Wiederhergestellt aus archive_1: Einträge 4, Kopien 2. Der "
                                    "vorherige Inhalt liegt im Schnappschuss archive_pre_restore_9.")]

    def test_without_a_snapshot_and_after_a_failure_the_window_says_so(self, window):
        def refuse():
            raise ArchiveError("no room")
        window.archive.create_snapshot = refuse
        window.it.btn_snapshot.click()
        window.settle()
        window.archive.files = []
        window.it.btn_restore.click()
        window.settle()
        assert [kind for kind, _ in window.told] == ["warning", "information"] and "no room" in window.told[0][1]
        assert "noch keinen Schnappschuss" in window.told[1][1] and window.it.btn_snapshot.isEnabled()

    def test_the_snapshots_window_says_what_each_is_in_its_language(self, qapp, filled):
        from orchestrator.gui.knowledge_snapshots_window import KnowledgeSnapshotsDialog
        rag, archive = filled
        archive.create_snapshot()
        dialog = KnowledgeSnapshotsDialog(rag._state_dir(), lang="de")
        try:
            what = dialog.table.item(0, 3)
            assert what is not None and what.text() == "Schnappschuss von Dittos Archiv"
        finally:
            dialog.close()
