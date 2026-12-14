"""MCP and the status in both stores the person can choose (DESIGN, The knowledge base's storage: the store, the
person's choice; decisions of rounds 146 and 147): Qdrant Edge, the standard, and the Markdown vault.

The knowledge tools themselves (search_knowledge with its scopes, list_knowledge_sources, read_knowledge_source, the
resource, the archive, the corrections, index_framework_docs and the knowledge pack export) run in both stores through
the fixture of test_knowledge_tools. Here: what get_status tells an AI about each store, what the person sees of the
vault's files that cannot be read (Mojo Oracle, `llm-cli knowledge storage show`, Tools > Knowledge Snapshots...),
Mojo's storage check that never talks about Qdrant Edge while the vault is in use, and restore_knowledge_snapshot
through MCP on a real knowledge base in each store.
"""

import json
import time
from types import SimpleNamespace

import pytest

from orchestrator.Core import store_switch
from orchestrator.Core.mojo.checks.knowledge import check_knowledge, check_vault
from orchestrator.Core.mojo.findings import Severity
from orchestrator.rag import migration
from orchestrator.rag.vault_store import MANIFEST, unreadable_files
from orchestrator.tools.registry import ToolContext
from orchestrator.tools.tools_status import knowledge_section
from test_build_tools import env  # noqa: F401 - the fixture
from test_knowledge_tools import fill, make_rag  # noqa: F401 - the fixture (both stores) and the pages
from test_optional_tools import ask, enable


def framework_of(rag):
    rag.config.set("enable_rag_knowledge", True)
    return SimpleNamespace(config=rag.config, ensure_rag_manager=lambda: rag)


def break_files(rag):
    """One page of the knowledge base and one topic of Ditto's archive the framework cannot read."""
    page = next(p for p in sorted((rag.vault_dir / "knowledge").rglob("*.md")))
    page.write_text("broken", encoding="utf-8")
    topic = rag.vault_dir / "archive" / "target" / "rk3588.md"
    topic.parent.mkdir(parents=True)
    topic.write_text("# My own note\n\nNot written by the framework.", encoding="utf-8")
    return page, topic


class TestWhatAnAiSees:

    def test_get_status_names_the_store_and_no_model_in_the_vault(self, make_rag, tmp_path):
        rag = make_rag()
        fill(rag)
        section = knowledge_section(framework_of(rag))
        assert section.connected and section.vector_count == 3 and section.unreadable_files == 0
        assert section.problem is None and str(tmp_path) not in section.model_dump_json()
        if rag.vault_mode():
            assert (section.mode, section.store_format) == ("vault", "vault")
            assert section.embedding_model is None and section.reranker is None, "the vault uses no model"
        else:
            assert (section.mode, section.store_format) == ("embedded", "qdrant-edge")
            assert section.embedding_model == "fake/concepts"

    def test_the_store_values_are_named_in_the_schema(self):
        from orchestrator.tools.tools_status import KnowledgeSection
        fields = KnowledgeSection.model_fields
        assert "vault" in str(fields["mode"].description) and "vault" in str(fields["store_format"].description)
        assert "no embedding model" in str(fields["embedding_model"].description)

    def test_files_of_the_vault_that_cannot_be_read_are_counted_never_named(self, make_rag):
        rag = make_rag()
        if not rag.vault_mode():
            pytest.skip("only the vault has files")
        fill(rag)
        page, topic = break_files(rag)
        status = rag.get_status()
        assert status["status"] == "YELLOW"
        assert set(status["vault_problems"]) == {page.relative_to(rag.vault_dir).as_posix(),
                                                 topic.relative_to(rag.vault_dir).as_posix()}
        section = knowledge_section(framework_of(rag))
        assert section.unreadable_files == 2 and "run_mojo_oracle" in str(section.problem)
        dumped = section.model_dump_json()
        assert page.stem not in dumped and "rk3588" not in dumped, "the names are the person's, in Mojo Oracle"

    def test_a_status_read_creates_no_archive_folder(self, make_rag):
        rag = make_rag()
        if not rag.vault_mode():
            pytest.skip("only the vault has folders per collection")
        fill(rag)
        assert not (rag.vault_dir / "archive").exists()
        rag.get_status()
        assert not (rag.vault_dir / "archive").exists()


class TestWhatThePersonSees:

    def test_mojo_names_the_files_and_never_talks_about_qdrant_edge_in_the_vault(self, make_rag, monkeypatch):
        rag = make_rag()
        fill(rag)
        state = rag._state_dir()
        (state / "qdrant_edge" / "collections").mkdir(parents=True, exist_ok=True)
        (state / "qdrant_edge" / "collections" / "c.json").write_text("{}", encoding="utf-8")
        monkeypatch.setattr(migration, "engine_available", lambda: False)
        found = {f.code: f for f in check_knowledge(framework_of(rag))}
        if not rag.vault_mode():
            assert found["knowledge.storage"].severity == Severity.ERROR, "Qdrant Edge cannot be loaded"
            assert "knowledge.vault" not in found
            return
        assert "knowledge.storage" not in found, "the vault does not use Qdrant Edge"
        assert "knowledge.vault" not in found, "every file is readable"
        page, topic = break_files(rag)
        (warn,) = [f for f in check_knowledge(framework_of(rag)) if f.code == "knowledge.vault"]
        assert warn.severity == Severity.WARN and warn.cannot == "person" and warn.where == str(rag.vault_dir)
        assert page.name in warn.message and "archive/target/rk3588.md" in warn.message
        assert str(rag.vault_dir) not in warn.message and "never writes over it" in warn.fix_hint

    def test_mojo_reports_a_vault_of_a_newer_version_as_an_error(self, make_rag):
        rag = make_rag()
        if not rag.vault_mode():
            pytest.skip("only the vault has a manifest")
        fill(rag)
        (rag.vault_dir / MANIFEST).write_text(json.dumps({"format": "llmcf-vault", "version": 99}), encoding="utf-8")
        (error,) = check_vault(rag._state_dir())
        assert error.severity == Severity.ERROR and "newer framework version" in error.message
        assert str(rag.vault_dir) not in error.message

    def test_the_storage_summary_lists_the_files_and_the_buttons_do_not_read_them(self, make_rag):
        rag = make_rag()
        fill(rag)
        state = rag._state_dir()
        if not rag.vault_mode():
            assert store_switch.summary_of(state, rag.config)["unreadable"] == {}
            return
        page, topic = break_files(rag)
        lines = store_switch.summary_lines(store_switch.summary_of(state, rag.config))
        assert any(line.startswith("2 file(s) of the vault cannot be read") for line in lines)
        assert any(page.name in line for line in lines) and any("archive/target/rk3588.md" in line for line in lines)
        assert store_switch.summary_of(state, rag.config, files=False)["unreadable"] == {}

    def test_the_fresh_read_of_mojo_leaves_the_memory_of_the_open_vault_alone(self, make_rag):
        rag = make_rag()
        if not rag.vault_mode():
            pytest.skip("only the vault has files")
        fill(rag)
        before = len(rag.search("npu model", limit=10))
        page, _ = break_files(rag)
        assert page.relative_to(rag.vault_dir).as_posix() in unreadable_files(rag.vault_dir)
        page.unlink()
        assert unreadable_files(rag.vault_dir) == {"archive/target/rk3588.md": unreadable_files(rag.vault_dir)[
            "archive/target/rk3588.md"]}
        assert len(rag.search("npu model", limit=10)) == before - 1, "the open vault reads the change itself"

    @pytest.mark.parametrize("lang", ["en", "de"])
    def test_the_snapshot_window_lists_the_files_in_its_language(self, qapp, make_rag, lang):
        pytest.importorskip("PySide6")
        from orchestrator.gui import knowledge_snapshots_window as window
        from orchestrator.utils.localization import ui_text
        rag = make_rag()
        fill(rag)
        if rag.vault_mode():
            page, _ = break_files(rag)
        dialog = window.KnowledgeSnapshotsDialog(rag._state_dir(), framework=SimpleNamespace(
            config=rag.config, ensure_rag_manager=lambda: rag), lang=lang)
        try:
            text = dialog.storage.text()
            if rag.vault_mode():
                assert ui_text("store.unreadable", lang, count=2) in text and page.name in text
            else:
                assert ui_text("store.unreadable", lang, count=2) not in text
        finally:
            dialog.close()


class TestRestoreThroughMcp:

    def test_a_snapshot_is_restored_through_mcp_with_a_backup_in_either_store(self, env, make_rag):  # noqa: F811
        rag = make_rag()
        fill(rag)
        name = rag.create_snapshot("before_new_page")
        assert name, rag.last_error
        assert rag.ingest_document("https://docs.example/new", "# New\n\nA page about the NPU memory.",
                                   {"content_type": "html"})
        assert len(rag.list_sources()) == 4
        env.framework.ensure_rag_manager = lambda: rag
        env.framework.build_service = None   # the disk check reads shutil
        enable(env, "restore_knowledge_snapshot")
        out, shown = ask(env, "restore_knowledge_snapshot", {"snapshot": name})
        assert name in shown[0] and "pre_restore_" in shown[0]
        for _ in range(200):
            status = env.registry.call("get_job_status", {"job_id": out.job_id}, ToolContext("ditto", session="opt"))
            if status.state in ("done", "failed", "cancelled"):
                break
            time.sleep(0.05)
        assert status.state == "done", status
        assert len(rag.list_sources()) == 3, "the page added after the snapshot is gone"
        assert any(s.startswith("pre_restore_") for s in rag.list_snapshots()), "the backup was taken first"
        sources = env.registry.call("list_knowledge_sources", {}, ToolContext("mcp")).sources
        assert {s.source for s in sources} == {"https://docs.example/npu", "https://vendor.example/rknn",
                                               "code:docs/Features.md"}
