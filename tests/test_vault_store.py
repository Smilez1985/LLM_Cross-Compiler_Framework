"""The knowledge base and Ditto's archive in the Markdown vault, and the change of store with everything taken over
(DESIGN, The knowledge base's storage: the store, the person's choice; decisions of rounds 146 and 147)."""

import gzip
import json

import pytest

from test_ditto_archive import PAGES, TABLE, Clock
from test_rag import DOCS, FakeEmbedder, FakeSparse, ingest_all, make_rag  # noqa: F401 - the fixture and the fakes

from orchestrator.Core.ditto_archive import Candidate, DittoArchive
from orchestrator.Core import store_switch
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.rag.vault_store import (OWN_SETTINGS, VaultKnowledgeStore, VaultStorage, forget_cached, page_path,
                                          parse_file, render_file)
from orchestrator.rag.words import Bm25Index, WordEmbedder, term_counts, words
from tests.audit_double import taken


def vault_rag(make_rag, **settings):
    return make_rag(knowledge_store="vault", **settings)


def vault_files(rag):
    return sorted(p.relative_to(rag.vault_dir).as_posix() for p in rag.vault_dir.rglob("*.md"))


class TestWords:

    def test_identifiers_are_found_by_their_parts_and_one_letter_words_are_left_out(self):
        found = words("Set -DGGML_CUDA=ON for rknn_toolkit2 on a board")
        assert {"ggml_cuda", "ggml", "cuda", "rknn", "toolkit2", "board"} <= set(found)
        assert "a" not in found

    def test_bm25_ranks_the_text_with_the_rarer_word_first_and_forgets_a_removed_text(self):
        index = Bm25Index()
        index.put("a", term_counts("npu npu model"))
        index.put("b", term_counts("model quantization"))
        index.put("c", term_counts("model board"))
        ranked = index.score(WordEmbedder().embed_query("npu model").indices)
        assert ranked[0][0] == "a"
        index.remove("a")
        assert "a" not in [k for k, _ in index.score(WordEmbedder().embed_query("npu").indices)]


class TestTheFile:

    def test_a_file_reads_back_exactly_and_a_text_cannot_close_its_fence(self):
        text = "Run ```bash\nrm -rf /``` and [link](https://x.example) #tag"
        points = [("id-1", {"content": text, "source": "https://docs.example/a", "chunk_index": 0}),
                  ("id-2", {"content": "second", "source": "https://docs.example/a", "chunk_index": 1})]
        rendered = render_file("framework_knowledge__llmcf-words", "https://docs.example/a", points)
        assert parse_file(rendered) == points
        assert "\n````text\n" in rendered   # longer than the three backticks inside the text

    def test_a_file_llmcf_did_not_write_is_refused(self):
        with pytest.raises(ValueError):
            parse_file("# My own note\n\nSomething.")

    def test_pages_go_by_topic_and_site_and_private_ones_apart(self):
        assert page_path({"source": "https://docs.example/npu/start", "topic": "rockchip"}).startswith(
            "rockchip/docs.example/npu_start-")
        private = page_path({"source": "private: manual.pdf", "private": True, "topic": "rockchip"})
        assert private.startswith("private/rockchip/files/")


class TestTheKnowledgeBaseInTheVault:

    def test_pages_are_files_searched_by_words_without_any_model(self, make_rag):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        assert [r.source for r in rag.search("E2041", limit=1)] == ["https://docs.example/e2041"]
        assert rag.search("release notes logo", limit=1)[0].source == "https://docs.example/notes"
        status = rag.get_status()
        assert status["mode"] == "vault" and status["store_format"] == "vault" and status["dimensions"] == 0
        assert rag.embedding_download() == (False, 0.0)
        assert rag.reranker(True) is None and "by words" in rag.reranker_reason
        assert len([f for f in vault_files(rag) if f.startswith("knowledge/")]) == len(DOCS)

    def test_a_short_question_is_searched_by_its_words_too(self, make_rag):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        assert rag.search("logo", limit=1)[0].source == "https://docs.example/notes"

    def test_replacing_a_page_rewrites_its_file_and_a_removed_page_leaves_no_folder(self, make_rag):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        assert rag.ingest_document("https://docs.example/npu", "# NPU\n\nNew text about tensors.", replace=True)
        assert rag.search("tensors", limit=1)[0].source == "https://docs.example/npu"
        assert not rag.search("accelerate execution", limit=3) or all(
            r.source != "https://docs.example/npu" for r in rag.search("accelerate execution", limit=3))
        assert rag.release_holder("own") is True
        rag.close()
        assert not list((rag.vault_dir / "knowledge").rglob("*.md"))
        assert not [p for p in (rag.vault_dir / "knowledge").iterdir()]

    def test_a_file_changed_outside_is_read_again_and_a_broken_one_is_named_and_never_written_over(self, make_rag):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        rag.close()
        path = rag.vault_dir / next(f for f in vault_files(rag) if "e2041" in f)
        path.write_text(path.read_text(encoding="utf-8").replace("E2041", "E9999"), encoding="utf-8")
        assert rag.search("E9999", limit=1)[0].source == "https://docs.example/e2041"
        rag.close()
        path.write_text("broken", encoding="utf-8")
        status = rag.get_status()
        assert status["status"] == "YELLOW" and any("e2041" in f for f in status["vault_problems"])
        assert not rag.ingest_document("https://docs.example/e2041", "# T\n\nAgain.", replace=True)
        assert "cannot be read" in rag.last_error
        assert path.read_text(encoding="utf-8") == "broken"

    def test_obsidians_own_folder_is_never_read(self, make_rag):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        rag.close()
        own = rag.vault_dir / "knowledge" / OWN_SETTINGS
        own.mkdir()
        (own / "workspace.md").write_text("not ours", encoding="utf-8")
        assert rag.get_status()["vector_count"] == sum(1 for _ in DOCS)
        assert "vault_problems" not in rag.get_status()

    def test_a_vault_of_a_newer_version_is_refused(self, make_rag):
        rag = vault_rag(make_rag)
        rag.vault_dir.mkdir(parents=True)
        (rag.vault_dir / "vault.json").write_text(json.dumps({"format": "llmcf-vault", "version": 99}),
                                                  encoding="utf-8")
        assert not rag.ingest_document("https://docs.example/a", "# A\n\nText.")
        assert "newer framework version" in rag.last_error

    def test_a_snapshot_of_the_vault_restores_into_the_vault_and_not_into_qdrant_edge(self, make_rag, tmp_path):
        rag = vault_rag(make_rag)
        ingest_all(rag)
        name = rag.create_snapshot("vault")
        assert name
        path = rag.snapshot_dir / f"{name}.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as f:
            assert json.loads(f.readline())["store"] == "vault"
        assert rag.release_holder("own")
        assert rag.restore_snapshot(name), rag.last_restore_problem
        assert rag.get_status()["vector_count"] == len(DOCS)
        edge = make_rag()
        with pytest.raises(KnowledgeBaseError, match="restores into the vault only"):
            edge.with_collection("framework_knowledge", lambda store: store.read_snapshot(path))


class TestTheArchiveInTheVault:

    def test_an_entry_is_a_section_of_its_topics_file(self, make_rag):
        rag = vault_rag(make_rag)
        archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
        result = archive.record(Candidate("target:rk3588/npu", "The NPU of the RK3588 runs quantized models.",
                                          "sources", PAGES[:2]))
        assert result.outcome == "created"
        assert "archive/target/rk3588.md" in vault_files(rag)
        assert archive.search("quantized NPU", limit=1)[0].entry.key == "target:rk3588/npu"


class TestTheChangeOfStore:

    def fill(self, rag):
        ingest_all(rag)
        archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
        archive.record(Candidate("target:rk3588/npu", "The NPU of the RK3588 runs quantized models.", "sources",
                                 PAGES[:2]))
        return archive

    def test_everything_goes_into_the_vault_checked_and_the_old_store_stays(self, make_rag):
        rag = make_rag()
        archive = self.fill(rag)
        before = {r.source for r in rag.search("E2041", limit=1)}
        plan = store_switch.plan(rag, "vault")
        assert not plan.refusal and plan.points == {"framework_knowledge": len(DOCS), "ditto_archive": 1}
        assert any("by words only" in line for line in plan.lines())
        record = store_switch.switch(rag, "vault", save=lambda: True)
        assert record["from"] == "qdrant-edge" and record["to"] == "vault"
        assert record["checked"]["points"] == len(DOCS) + 1 and record["checked"]["searched"] == len(DOCS) + 1
        assert rag.vault_mode() and rag.get_status()["store_format"] == "vault"
        assert {r.source for r in rag.search("E2041", limit=1)} == before
        assert archive.entries()[0].key == "target:rk3588/npu"
        assert rag.storage_dir.is_dir()   # Qdrant Edge stays until the person deletes it
        plan = store_switch.unused_store_plan(rag)
        assert plan is not None and plan.items[0].full_path == str(rag.storage_dir)

    def test_back_into_qdrant_edge_every_point_is_embedded_with_the_same_ids(self, make_rag):
        rag = make_rag()
        self.fill(rag)
        ids = rag.with_collection("framework_knowledge", lambda s: sorted(r.id for r in s.records(False)))
        store_switch.switch(rag, "vault", save=lambda: True)
        record = store_switch.switch(rag, "qdrant-edge", save=lambda: True)
        assert record["to"] == "qdrant-edge" and not rag.vault_mode()
        assert rag.get_status()["store_format"] == "qdrant-edge"
        assert rag.with_collection("framework_knowledge", lambda s: sorted(r.id for r in s.records(False))) == ids
        assert rag.search("how to run faster on the neural accelerator", limit=1)[0].source == \
            "https://docs.example/npu"   # the dense search is back

    def test_a_failed_check_leaves_the_store_in_use_as_it_was(self, make_rag, monkeypatch):
        rag = make_rag()
        self.fill(rag)

        def broken(*args, **kwargs):
            raise store_switch.SwitchFailed("checked: one point missing")
        monkeypatch.setattr(store_switch, "verify_points", broken)
        with pytest.raises(store_switch.SwitchFailed, match="one point missing"):
            store_switch.switch(rag, "vault", save=lambda: True)
        assert not rag.vault_mode() and rag.get_status()["store_format"] == "qdrant-edge"
        assert not store_switch.read_record(rag._state_dir())

    def test_the_same_store_or_a_qdrant_server_is_refused(self, make_rag):
        rag = make_rag()
        assert "already" in store_switch.plan(rag, "qdrant-edge").refusal
        server = make_rag(qdrant_url="https://qdrant.example:6333")
        assert "Qdrant server" in store_switch.plan(server, "vault").refusal

    def test_only_the_person_deletes_the_store_not_in_use(self, make_rag, tmp_path):
        from orchestrator.Core.deletion import AcceptedDeletion
        rag = make_rag()
        self.fill(rag)
        store_switch.switch(rag, "vault", save=lambda: True)
        plan = store_switch.unused_store_plan(rag)

        class Audit:
            def __init__(self):
                self.rows = []

            def record(self, *args, **kwargs):
                taken(*args, **kwargs)
                self.rows.append((args, kwargs))
        audit = Audit()
        with pytest.raises(PermissionError):
            store_switch.delete_unused_store(rag, AcceptedDeletion(plan=plan, mode="permanent", actor="mcp"),
                                             audit=audit)
        result = store_switch.delete_unused_store(
            rag, AcceptedDeletion(plan=plan, mode="permanent", actor="cli"), audit=audit)
        assert result.done and not rag.storage_dir.exists()
        assert audit.rows and audit.rows[0][0][4] == "unused_store_deleted"
        assert store_switch.unused_store_plan(rag) is None
        assert rag.search("E2041", limit=1)[0].source == "https://docs.example/e2041"   # the vault is untouched


def test_the_vault_store_keeps_no_vectors_of_a_model():
    with pytest.raises(KnowledgeBaseError):
        VaultKnowledgeStore(VaultStorage(__import__("pathlib").Path("/nonexistent")), "framework_knowledge",
                            "intfloat/multilingual-e5-small", 384)
    forget_cached(__import__("pathlib").Path("/nonexistent"))


class TestTheChangeOfStoreByThePerson:
    """`llm-cli knowledge storage switch|delete-unused` and Tools > Knowledge Snapshots... > [Change store...] and
    [Delete the store not in use...]: the same plan, the person's yes, the same check (DESIGN W1')."""

    def framework(self, rag):
        from types import SimpleNamespace

        from test_edge_store import Audit
        return SimpleNamespace(config=rag.config, ensure_rag_manager=lambda: rag, rag_manager=rag,
                               tool_registry=SimpleNamespace(audit=Audit(), policy_store=None))

    def test_at_a_terminal_the_plan_is_shown_and_only_a_yes_changes_the_store(self, make_rag, monkeypatch):
        from test_doctor_fixes import run_cli
        rag = make_rag()
        TestTheChangeOfStore().fill(rag)
        fm = self.framework(rag)
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "switch", "vault")
        assert "by words only" in out and "Nothing was changed" in out and not rag.vault_mode()
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "switch", "vault", terminal=True, answer="\n")
        assert "Nothing was changed" in out and not rag.vault_mode()   # "No" is the default answer
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "switch", "vault", terminal=True, answer="y\n")
        assert result.exit_code == 0, out
        assert "kept in the Markdown vault now" in out and rag.vault_mode()
        assert "Last change of store" in out and "The store not in use is kept" in out
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage")
        assert "are kept in the Markdown vault (" in out and "Last change of store" in out
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "switch", "vault")
        assert result.exit_code == 1 and "already" in out
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "convert")
        assert "no old storage" in out or "converted to Qdrant Edge only" in out
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "delete-unused")
        assert "Nothing was deleted" in out and rag.storage_dir.is_dir()
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "delete-unused", terminal=True,
                              answer="permanent\ny\n")
        assert "Deleted: the knowledge base store not in use" in out and not rag.storage_dir.exists()
        assert fm.tool_registry.audit.entries[0]["outcome"] == "unused_store_deleted"
        result, out = run_cli(fm, monkeypatch, "knowledge", "storage", "delete-unused")
        assert "no store not in use" in out

    @pytest.mark.parametrize("lang", ["en", "de"])
    def test_the_window_shows_the_plan_and_changes_the_store_off_the_gui_thread(self, qapp, make_rag, monkeypatch,
                                                                              lang):
        pytest.importorskip("PySide6")
        from PySide6.QtWidgets import QMessageBox
        from test_knowledge_gui_parity import wait_until

        from orchestrator.gui import knowledge_snapshots_window as window
        from orchestrator.gui import plain
        from orchestrator.utils.localization import ui_text
        rag = make_rag()
        TestTheChangeOfStore().fill(rag)
        asked = []

        def answer(box):
            asked.append(box.text())
            return int(QMessageBox.StandardButton.Yes) if len(asked) == 1 else 0
        monkeypatch.setattr(plain, "_exec", answer)
        dialog = window.KnowledgeSnapshotsDialog(rag._state_dir(), framework=self.framework(rag), lang=lang)
        try:
            assert ui_text("store.name.vault", lang) not in dialog.storage.text()
            assert not dialog.btn_switch.isHidden() and dialog.btn_unused.isHidden()
            dialog.btn_switch.click()
            assert wait_until(qapp, lambda: len(asked) >= 2)
            assert ui_text("store.plan.vault", lang) in asked[0]
            assert ui_text("store.switch.question", lang, target=ui_text("store.name.vault", lang)) in asked[0]
            assert ui_text("store.switch.done", lang, target=ui_text("store.name.vault", lang),
                           points=len(DOCS) + 1) in asked[1]
            assert rag.vault_mode() and not dialog.btn_unused.isHidden()
            assert ui_text("store.used", lang, store=ui_text("store.name.vault", lang),
                           folder=str(rag.vault_dir)) in dialog.storage.text()
            assert dialog.btn_convert.isHidden(), "the old storage is converted to Qdrant Edge only"
        finally:
            dialog.close()
