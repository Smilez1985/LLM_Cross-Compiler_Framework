"""Correcting with Ditto (DESIGN, the archive's row: Correcting with Ditto; decision of round 147): Ditto proposes,
the person decides in the framework's own window. An excerpt is corrected by an upsert of that one excerpt (its
source's own words kept in its field `correction`, its holders and the page's other excerpts unchanged, the
correction applied again after a re-crawl of the same text), an archive entry is deleted or corrected; every
correction is listed and the person can undo it. In Qdrant Edge and in the vault.

Real knowledge base (Qdrant Edge, the fake embedders of test_rag; the vault without any model); documentation
addresses only."""

from types import SimpleNamespace

import pytest

from test_ditto_archive import Clock
from test_edge_store import Audit
from test_rag import make_rag  # noqa: F401 - the fixture

from orchestrator.Core.ditto_archive import Candidate, DittoArchive
from orchestrator.Core.knowledge_corrections import CorrectionError, KnowledgeCorrections, summary_line
from orchestrator.Core.rag_manager import holder_info, source_id
from orchestrator.rag.corrections import CORRECTION_FIELD, CORRECTION_NOTE_FIELD, correction_of, note
from orchestrator.rag.errors import KnowledgeBaseError

PAGE = "https://docs.example.com/rk3566"
ROOT = "https://docs.example.com/"
WRONG = "The RK3566 runs RKLLM."
RIGHT = "The RK3566 does not run RKLLM; RKLLM needs the RK3588 or the RK3576."
TEXT = (f"# RK3566\n\nThe RK3566 has four Cortex-A55 cores and a small NPU. {WRONG} Its SDK is rknn-toolkit2.\n\n"
        "## Power\n\nThe board takes 5 V over USB-C.")
GROUND = "RKLLM supports the RK3588 and the RK3576 only, as the person said."
KEY = "chip:rk3566/rkllm"
PAGES = [f"https://example{i}.org/rk3566" for i in range(1, 4)]
TABLE = {"suffixes": ["co.uk"], "listen": [], "vendors": []}


def corrected(payload):
    found = correction_of(payload)
    assert found is not None, "the excerpt carries a correction"
    return found


def cell(panel, row, column):
    item = panel.table.item(row, column)
    return item.text() if item is not None else None


def points(rag, source=PAGE):
    return rag._with_store(lambda store: list(store.source_records(source)))


def wrong_excerpt(rag):
    for record in points(rag):
        if WRONG in str(record.payload.get("content")) or WRONG in str((correction_of(record.payload) or {}).get(
                "original")):
            return record
    raise AssertionError("no excerpt holds the wrong words")


def world(rag):
    archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
    fm = SimpleNamespace(config=rag.config, ensure_rag_manager=lambda: rag, ditto_archive=archive,
                         tool_registry=SimpleNamespace(audit=Audit(), policy_store=None))
    return fm, archive, KnowledgeCorrections.for_framework(fm)


def ingest(rag, text=TEXT, **meta):
    assert rag.ingest_document(PAGE, text, {"root_url": ROOT, "title": "RK3566", **meta}, replace=True)


@pytest.fixture(params=["qdrant-edge", "vault"])
def rag(request, make_rag):  # noqa: F811
    made = make_rag(knowledge_store="vault") if request.param == "vault" else make_rag()
    ingest(made)
    return made


class TestAnExcerpt:

    def test_only_the_wrong_words_change_and_the_source_text_holders_and_other_excerpts_stay(self, rag):
        _, _, corrections = world(rag)
        before = {r.id: dict(r.payload) for r in points(rag)}
        target = wrong_excerpt(rag)
        plan = corrections.plan_excerpt(source_id(PAGE), target.payload["chunk_index"], WRONG, RIGHT, GROUND)
        assert plan.occurrences == 1 and RIGHT in plan.result and WRONG not in plan.result
        record = corrections.apply_excerpt(plan, "ditto")
        after = {r.id: dict(r.payload) for r in points(rag)}
        assert set(after) == set(before), "the same ids: an upsert of one excerpt, nothing removed or added"
        for pid, payload in after.items():
            if pid != target.id:
                assert payload == before[pid], "every other excerpt of the page stays as it was"
        changed = after[target.id]
        assert RIGHT in changed["content"] and WRONG not in changed["content"]
        found = corrected(changed)
        assert found["original"] == before[target.id]["content"] and found["id"] == record["id"]
        assert (found["wrong"], found["corrected"], found["ground"], found["decided_by"]) == (WRONG, RIGHT, GROUND,
                                                                                               "person")
        assert holder_info(changed) == holder_info(before[target.id]), "its holders stay"
        assert {k: v for k, v in changed.items() if k not in ("content", CORRECTION_FIELD, "requirements")} == \
            {k: v for k, v in before[target.id].items() if k not in ("content", "requirements")}
        assert corrections.records()[0]["state"] == "applied"

    def test_a_search_finds_the_corrected_words_and_names_them_as_the_persons_correction(self, rag):
        _, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        corrections.apply_excerpt(corrections.plan_excerpt(source_id(PAGE), target.payload["chunk_index"], WRONG,
                                                           RIGHT, GROUND), "ditto")
        hits = rag.search("RK3566 RKLLM RK3576", limit=5)
        hit = next(h for h in hits if RIGHT in h.content)
        line = note(hit.metadata)
        assert line.startswith("Corrected by the person") and WRONG in line and RIGHT in line and GROUND in line
        chunks, _ = rag.read_source(PAGE, 0, 10)
        corrected = next(c for c in chunks if c["correction"])
        assert RIGHT in corrected["content"] and WRONG in corrected["original"]
        from orchestrator.llm.task_prompts import knowledge_excerpts
        context = knowledge_excerpts(rag, "RK3566 RKLLM RK3576")
        assert "Corrected by the person" in context and RIGHT in context

    def test_a_recrawl_of_the_same_text_gets_the_correction_again_and_a_changed_text_makes_it_outdated(self, rag):
        _, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        record = corrections.apply_excerpt(corrections.plan_excerpt(
            source_id(PAGE), target.payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
        ingest(rag)   # the same page again: the same text, the same id
        again = wrong_excerpt(rag)
        assert again.id == target.id and RIGHT in again.payload["content"] and WRONG not in again.payload["content"]
        assert corrected(again.payload)["id"] == record["id"]
        assert again.payload["content"] in [h.content for h in rag.search("RK3576", limit=5)]
        assert corrections.records()[0]["state"] == "applied"
        ingest(rag, TEXT.replace("four Cortex-A55 cores", "four Cortex-A55 cores at 1.8 GHz"))   # the page changed
        assert corrections.records()[0]["state"] == "outdated"
        with pytest.raises(CorrectionError, match="nothing to undo"):
            corrections.undo(record["id"], "gui", Audit())

    def test_the_person_undoes_it_and_the_source_words_come_back(self, rag):
        fm, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        original = target.payload["content"]
        record = corrections.apply_excerpt(corrections.plan_excerpt(
            source_id(PAGE), target.payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
        with pytest.raises(PermissionError):
            corrections.undo(record["id"], "ditto", fm.tool_registry.audit)
        with pytest.raises(RuntimeError, match="audit log"):
            corrections.undo(record["id"], "gui", None)
        assert RIGHT in wrong_excerpt(rag).payload["content"], "nothing undone without the audit log"
        corrections.undo(record["id"], "gui", fm.tool_registry.audit)
        restored = wrong_excerpt(rag)
        assert restored.payload["content"] == original and CORRECTION_FIELD not in restored.payload
        assert fm.tool_registry.audit.entries[-1]["tool"] == "knowledge_correction_undone"
        assert corrections.records()[0]["state"] == "undone"
        assert original in [h.content for h in rag.search("RK3566 RKLLM", limit=5)]

    def test_a_proposal_that_does_not_fit_the_excerpt_is_refused_and_nothing_changes(self, rag):
        _, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        index = target.payload["chunk_index"]
        with pytest.raises(CorrectionError, match="exactly"):
            corrections.plan_excerpt(source_id(PAGE), index, "The RK3566 runs Linux.", RIGHT, GROUND)
        with pytest.raises(CorrectionError, match="same"):
            corrections.plan_excerpt(source_id(PAGE), index, WRONG, WRONG, GROUND)
        with pytest.raises(CorrectionError, match="ground"):
            corrections.plan_excerpt(source_id(PAGE), index, WRONG, RIGHT, "  ")
        with pytest.raises(CorrectionError, match="no knowledge source"):
            corrections.plan_excerpt("ks_" + "0" * 16, index, WRONG, RIGHT, GROUND)
        with pytest.raises(CorrectionError, match="no excerpt"):
            corrections.plan_excerpt(source_id(PAGE), 99, WRONG, RIGHT, GROUND)
        with pytest.raises(CorrectionError, match="computer"):
            corrections.plan_excerpt(source_id(PAGE), index, WRONG, "It runs from /home/pat/rkllm.", GROUND)
        plan = corrections.plan_excerpt(source_id(PAGE), index, WRONG, RIGHT, GROUND)
        with pytest.raises(KnowledgeBaseError, match="changed since"):
            rag.correct_excerpt(plan.point_id, plan.content + " ", {"id": "kc_x", "wrong": WRONG, "corrected": RIGHT})
        corrections.apply_excerpt(plan, "ditto")
        with pytest.raises(CorrectionError, match="carries a correction already"):
            corrections.plan_excerpt(source_id(PAGE), index, RIGHT, "Something else.", GROUND)
        assert len(corrections.records()) == 1

    def test_a_pack_export_carries_the_source_words_and_the_note_and_an_import_never_takes_it_over(self, rag):
        _, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        corrections.apply_excerpt(corrections.plan_excerpt(
            source_id(PAGE), target.payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
        exported = [r for r in rag.export_records() if r["source"] == PAGE]
        carried = next(r for r in exported if r["metadata"].get(CORRECTION_NOTE_FIELD))
        assert WRONG in carried["content"] and RIGHT not in carried["content"], "the source's own words"
        assert CORRECTION_FIELD not in carried["metadata"] and RIGHT in carried["metadata"][CORRECTION_NOTE_FIELD]
        other = "https://docs.example.com/imported"
        assert rag.ingest_document(other, carried["content"], dict(carried["metadata"]))
        imported = points(rag, other)
        assert imported and all(CORRECTION_FIELD not in p.payload and CORRECTION_NOTE_FIELD not in p.payload
                                for p in imported)

    def test_the_vault_file_shows_the_correction_beside_the_text(self, make_rag):  # noqa: F811
        rag = make_rag(knowledge_store="vault")
        ingest(rag)
        _, _, corrections = world(rag)
        target = wrong_excerpt(rag)
        corrections.apply_excerpt(corrections.plan_excerpt(
            source_id(PAGE), target.payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
        text = "\n".join(p.read_text(encoding="utf-8") for p in rag.vault_dir.rglob("*.md"))
        assert '"correction": {' in text and RIGHT in text and WRONG in text


class TestAnArchiveEntry:

    def entry(self, archive):
        result = archive.record(Candidate(KEY, "The RK3566 runs RKLLM.", "sources", PAGES[:2]))
        assert result.entry is not None
        return result.entry

    def test_deleted_and_brought_back_by_undo(self, make_rag):  # noqa: F811
        rag = make_rag()
        fm, archive, corrections = world(rag)
        entry = self.entry(archive)
        record = corrections.apply_archive(corrections.plan_archive(entry.id, "delete", ground=GROUND), "ditto")
        assert archive.get(entry.id) is None and record["before"]["text"] == entry.text
        corrections.undo(record["id"], "cli", fm.tool_registry.audit)
        back = archive.get(entry.id)
        assert back is not None and back.text == entry.text and back.evidence == entry.evidence

    def test_corrected_as_the_persons_confirmation_and_undone_with_its_copy(self, make_rag):  # noqa: F811
        rag = make_rag()
        fm, archive, corrections = world(rag)
        entry = archive.confirm(self.entry(archive).id)   # the person had confirmed it: a copy is kept
        plan = corrections.plan_archive(entry.id, "correct", "no", "The RK3566 does not run RKLLM.",
                                        ["https://vendorexample.com/rkllm"], GROUND)
        record = corrections.apply_archive(plan, "ditto")
        changed = archive.get(entry.id)
        assert changed.text == "The RK3566 does not run RKLLM." and changed.confirmed_by == "person"
        assert archive.copies(KEY), "the person's confirmed text is kept as a copy"
        corrections.undo(record["id"], "gui", fm.tool_registry.audit)
        back = archive.get(entry.id)
        assert back.text == entry.text and back.status == "confirmed" and not archive.copies(KEY)
        assert "archive chip:rk3566/rkllm" in summary_line(corrections.records()[0])

    def test_a_correction_without_a_public_source_or_of_a_changed_entry_is_refused(self, make_rag):  # noqa: F811
        rag = make_rag()
        _, archive, corrections = world(rag)
        entry = self.entry(archive)
        with pytest.raises(CorrectionError, match="https source"):
            corrections.plan_archive(entry.id, "correct", "no", "The RK3566 does not run RKLLM.", [], GROUND)
        with pytest.raises(CorrectionError, match="no archive entry"):
            corrections.plan_archive("3f2b6c1e-8a4d-5b7e-9c0f-1d2e3a4b5c6d", "delete", ground=GROUND)
        plan = corrections.plan_archive(entry.id, "delete", ground=GROUND)
        archive.confirm(entry.id)
        with pytest.raises(CorrectionError, match="changed since"):
            corrections.apply_archive(plan, "ditto")
        assert archive.get(entry.id) is not None and corrections.records() == []


# --- the tool propose_knowledge_correction: optional, asked every call, only the person's own window counts ---------

def tool_env(rag, tmp_path):
    from orchestrator.tools.audit import AuditLog
    from orchestrator.tools.framework_tools import register_framework_tools
    from orchestrator.tools.policy import PolicyStore, ToolPolicy
    from orchestrator.tools.registry import ToolRegistry
    from unittest.mock import Mock
    tmp_path.mkdir(parents=True, exist_ok=True)
    archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
    framework = SimpleNamespace(build_service=Mock(), ensure_rag_manager=lambda: rag, config=rag.config,
                                ditto_archive=archive, community_manager=SimpleNamespace(installed=lambda: []))
    registry = register_framework_tools(ToolRegistry(PolicyStore(tmp_path / "policy"), AuditLog(tmp_path / "a.db")),
                                        framework)
    framework.tool_registry = registry
    registry.policy_store.replace(ToolPolicy(configured=True, reviewed=[s.name for s in registry.list()]))
    return framework, registry


def enable(registry):
    from orchestrator.tools.policy import Decision, ToolPolicy
    registry.policy_store.replace(ToolPolicy(configured=True, reviewed=[s.name for s in registry.list()],
                                             overrides={"propose_knowledge_correction": Decision.ALLOW}))


class TestTheTool:

    def args(self, rag):
        return {"what": "excerpt", "source_id": source_id(PAGE), "chunk_index": wrong_excerpt(rag).payload[
            "chunk_index"], "wrong": WRONG, "corrected": RIGHT, "ground": GROUND}

    def test_hidden_until_enabled_never_granted_or_delegated_and_always_asked(self, make_rag, tmp_path):  # noqa: F811
        from orchestrator.tools.delegation import NEVER_DELEGATE
        from orchestrator.tools.grants import NEVER_GRANT
        from orchestrator.tools.policy import Decision
        from orchestrator.tools.registry import ToolContext, ToolError
        rag = make_rag()
        ingest(rag)
        _, registry = tool_env(rag, tmp_path)
        name = "propose_knowledge_correction"
        assert name in NEVER_GRANT and name in NEVER_DELEGATE
        assert name not in {s.name for s in registry.visible("mcp")}, "hidden until the person enables it"
        with pytest.raises(ToolError):
            registry.call(name, self.args(rag), ToolContext("ditto", confirm=lambda s, i: True))
        enable(registry)
        assert registry.decide(registry.get(name), caller="ditto") == Decision.ASK, "even allow is asked"
        assert registry.get(name).channels == ("framework",)

    def test_the_person_sees_what_changes_and_only_a_yes_changes_it(self, make_rag, tmp_path):  # noqa: F811
        from test_optional_tools import current_question
        from orchestrator.tools.registry import ToolContext, ToolError
        rag = make_rag()
        ingest(rag)
        framework, registry = tool_env(rag, tmp_path)
        enable(registry)
        shown = []
        with pytest.raises(ToolError):
            registry.call("propose_knowledge_correction", self.args(rag), ToolContext(
                "ditto", confirm=lambda s, i: shown.append(current_question()) or False))
        assert WRONG in shown[0] and RIGHT in shown[0] and GROUND in shown[0]
        assert WRONG in wrong_excerpt(rag).payload["content"], "a no changes nothing"
        framework, registry = tool_env(rag, tmp_path / "again")   # a "no" is not asked again for a while
        enable(registry)
        out = registry.call("propose_knowledge_correction", self.args(rag), ToolContext(
            "ditto", confirm=lambda s, i: True))
        assert out.correction_id.startswith("kc_") and out.what == "excerpt" and out.action == "correct"
        assert RIGHT in wrong_excerpt(rag).payload["content"]
        hits = registry.call("search_knowledge", {"query": "RK3566 RKLLM RK3576", "limit": 5},
                             ToolContext("mcp")).results
        hit = next(h for h in hits if RIGHT in h.content)
        assert hit.correction.startswith("Corrected by the person")
        assert all(not h.correction for h in hits if h is not hit), "only the corrected excerpt is marked"
        read = registry.call("read_knowledge_source", {"source_id": source_id(PAGE), "max_chunks": 10},
                             ToolContext("mcp"))
        assert any(c.correction for c in read.chunks)
        records = KnowledgeCorrections.for_framework(framework).records()
        assert records[0]["proposed_by"] == "ditto" and records[0]["id"] == out.correction_id

    def test_an_ai_client_without_the_persons_window_changes_nothing(self, make_rag, tmp_path):  # noqa: F811
        from orchestrator.tools.registry import ToolContext, ToolError
        rag = make_rag()
        ingest(rag)
        _, registry = tool_env(rag, tmp_path)
        enable(registry)
        with pytest.raises(ToolError) as refused:   # an AI client's own form is never asked: no question, no change
            registry.call("propose_knowledge_correction", self.args(rag), ToolContext("mcp"))
        assert refused.value.code == "needs_person"
        assert WRONG in wrong_excerpt(rag).payload["content"]

    def test_a_proposal_with_words_not_in_the_excerpt_is_refused_before_the_question(self, make_rag,  # noqa: F811
                                                                                     tmp_path):
        from orchestrator.tools.registry import ToolContext, ToolError
        rag = make_rag()
        ingest(rag)
        _, registry = tool_env(rag, tmp_path)
        enable(registry)
        asked = []
        with pytest.raises(ToolError) as refused:
            registry.call("propose_knowledge_correction", {**self.args(rag), "wrong": "The RK3566 runs Android."},
                          ToolContext("ditto", confirm=lambda s, i: asked.append(1) or True))
        assert refused.value.code == "invalid_value" and not asked


# --- the person's list and undo: at a terminal and in Knowledge Sources... ---------------------------------------

def test_at_a_terminal_the_list_and_undo_with_no_as_the_default(make_rag, monkeypatch):  # noqa: F811
    from test_doctor_fixes import run_cli
    rag = make_rag()
    ingest(rag)
    fm, _, corrections = world(rag)
    result, out = run_cli(fm, monkeypatch, "knowledge", "corrections")
    assert result.exit_code == 0 and "No correction yet" in out
    record = corrections.apply_excerpt(corrections.plan_excerpt(
        source_id(PAGE), wrong_excerpt(rag).payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
    result, out = run_cli(fm, monkeypatch, "knowledge", "corrections", "list")
    assert record["id"] in out and "[applied]" in out and "RK3566" in out and "ground:" in out
    result, out = run_cli(fm, monkeypatch, "knowledge", "corrections", "undo", record["id"], terminal=True,
                          answer="\n")
    assert "Nothing was changed" in out and RIGHT in wrong_excerpt(rag).payload["content"]
    result, out = run_cli(fm, monkeypatch, "knowledge", "corrections", "undo", record["id"], terminal=True,
                          answer="y\n")
    assert result.exit_code == 0 and "Undone" in out and WRONG in wrong_excerpt(rag).payload["content"]
    assert fm.tool_registry.audit.entries[-1]["actor"] == "cli"
    result, out = run_cli(fm, monkeypatch, "knowledge", "corrections", "undo", "kc_000000000000")
    assert result.exit_code == 1 and "no such correction" in out


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_window_lists_the_corrections_and_undoes_one_after_a_question(qapp, make_rag, monkeypatch,  # noqa: F811
                                                                          lang):
    pytest.importorskip("PySide6")
    from test_knowledge_gui_parity import wait_until
    from orchestrator.gui import knowledge_corrections_panel as panel_module
    from orchestrator.utils.localization import ui_text
    rag = make_rag()
    ingest(rag)
    fm, _, corrections = world(rag)
    record = corrections.apply_excerpt(corrections.plan_excerpt(
        source_id(PAGE), wrong_excerpt(rag).payload["chunk_index"], WRONG, RIGHT, GROUND), "ditto")
    asked = []
    monkeypatch.setattr(panel_module, "ask", lambda parent, title, text: asked.append(text) or True)
    panel = panel_module.KnowledgeCorrectionsPanel(fm, lang=lang)
    wait_until(qapp, lambda: panel.table.rowCount() == 1)
    assert cell(panel, 0, 0) == record["id"]
    assert cell(panel, 0, 1) == ui_text("corrections.state.applied", lang)
    assert cell(panel, 0, 4) == RIGHT and panel.btn_undo.isEnabled()
    panel.table.selectRow(0)
    panel.undo_selected()
    wait_until(qapp, lambda: cell(panel, 0, 1) == ui_text("corrections.state.undone", lang))
    assert asked and WRONG in asked[0] and WRONG in wrong_excerpt(rag).payload["content"]
    assert not panel.btn_undo.isEnabled()
    assert fm.tool_registry.audit.entries[-1]["actor"] == "gui"
    panel.deleteLater()
