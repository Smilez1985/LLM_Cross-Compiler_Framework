"""The archive's export in its Markdown form (DESIGN, Ditto's archive, the export; round 145, item 5): one file per
topic, an index, nothing written over, the archive only read; the CLI `ditto archive export` on a real archive (Qdrant
Edge in tmp_path, the fake embedders of test_rag) and the window's button with a fake archive. Documentation addresses
only."""

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict

import pytest

from orchestrator.Core import archive_markdown
from orchestrator.Core.archive_markdown import INDEX, plain, topic_of, topic_path, write_markdown
from orchestrator.Core.ditto_archive import Candidate, DittoArchive
from orchestrator.schemas.archive import ArchiveEntry, CompetingClaim
from test_archive_recorder import TABLE  # noqa: F401 - the vendor table of the archive tests
from test_ditto_archive import PAGES, Clock
from test_rag import make_rag  # noqa: F401 - the fixture

NOW = datetime(2026, 12, 13, 7, 30, 5, tzinfo=timezone.utc)


def entry(n: int, key: str, **changes: Any) -> ArchiveEntry:
    values: Dict[str, Any] = {
        "id": f"00000000-0000-4000-8000-{n:012d}", "key": key, "text": f"Sentence number {n}.", "ground": "tested",
        "evidence": [f"build:a_{n:016x}"], "status": "unconfirmed", "kind": "entry",
        "created": "2026-12-01T10:00:00+00:00", "updated": f"2026-12-01T10:00:{n:02d}+00:00"}
    values.update(changes)
    return ArchiveEntry(**values)


class TestTopics:

    def test_a_topic_is_the_key_before_its_last_part(self):
        assert topic_of("target:rk3588/npu_tops") == ("target", "rk3588")
        assert topic_of("failure:rk3588/gguf-Q4_K_M-abc/disk_full") == ("failure", "rk3588")
        assert topic_path("target", "rk3588") == "target/rk3588.md"

    def test_names_another_system_refuses_get_a_mark(self):
        assert topic_path("target", "con") == "target/con_.md"
        assert topic_path("target", "LPT1.x") == "target/LPT1.x_.md"
        assert topic_path("target", "board.") == "target/board._.md"

    def test_a_stored_text_stays_plain_text(self):
        assert plain("# heading") == "\\# heading"
        assert plain("- item") == "\\- item"
        assert plain("1. step") == "\\1. step"
        assert plain("see [x](https://example.org) <b>bold</b> a|b") == \
            "see \\[x\\](https://example.org) \\<b\\>bold\\</b\\> a\\|b"
        assert plain("two\nlines\tand  spaces") == "two lines and spaces"
        assert plain("npu_tops is 6 `TOPS`") == "npu_tops is 6 `TOPS`"


class TestWrite:

    def test_one_file_per_topic_and_an_index(self, tmp_path):
        entries = [entry(1, "target:rk3588/npu_tops", status="confirmed", confirmed_by="person", value_type="number",
                         value="6 TOPS", manufacturer="Rockchip", ground="vendor",
                         evidence=["https://vendor.example.com/rk3588", "build:b1"],
                         origins={"https://vendor.example.com/rk3588": "vendor", "build:b1": "build"}),
                   entry(2, "target:rk3588/ram"),
                   entry(3, "failure:rk3588/gguf-default-abc/disk_full"),
                   entry(4, "target:rk3588/npu_tops", kind="copy", copied_from="x")]
        done = write_markdown(entries, tmp_path, overview={"level": "mid", "needed": 5}, now=NOW)
        assert done.folder == tmp_path / "ditto-archive-20261213T073005Z"
        assert (done.topics, done.entries, done.copies_left_out) == (2, 3, 1)
        files = sorted(p.relative_to(done.folder).as_posix() for p in done.folder.rglob("*.md"))
        assert files == ["failure/rk3588.md", INDEX, "target/rk3588.md"]
        target = (done.folder / "target" / "rk3588.md").read_text(encoding="utf-8")
        assert target.startswith('---\ntopic: "target:rk3588"\nkind: target\nsubject: "rk3588"\nentries: 2\n'
                                 'confirmed: 1\nexported: 2026-12-13T07:30:05Z\n---\n')
        assert "## npu_tops" in target and "## ram" in target and target.index("## npu_tops") < target.index("## ram")
        assert "- Status: confirmed, by person" in target and "- Value (number): 6 TOPS" in target
        assert "- The value is the manufacturer's own: Rockchip" in target
        assert "- vendor: <https://vendor.example.com/rk3588>" in target and "- build: `build:b1`" in target
        assert "Sentence number 4." not in target                       # a copy is not exported
        assert "[All topics](../index.md)" in target
        index = (done.folder / INDEX).read_text(encoding="utf-8")
        assert "- [rk3588](failure/rk3588.md) (1)" in index and "- [rk3588](target/rk3588.md) (2)" in index
        assert "3 entries in 2 topics" in index
        assert "1 copy kept for undoing a replacement is not in the export" in index
        assert "Level mid: Ditto confirms an entry by itself with 5 independent sources" in index

    def test_competing_values_are_kept_apart(self, tmp_path):
        claim = CompetingClaim(value_type="number", value="8 TOPS", text="It has 8 TOPS.", independent_sources=2,
                               evidence=["https://forum.example.org/t/1"],
                               origins={"https://forum.example.org/t/1": "forum"})
        done = write_markdown([entry(1, "target:rk3588/npu_tops", competing=[claim])], tmp_path, now=NOW)
        text = (done.folder / "target" / "rk3588.md").read_text(encoding="utf-8")
        assert "Variant, kept apart: 8 TOPS (2 independent source(s), unconfirmed): It has 8 TOPS." in text
        assert "- Why it differs: reason unknown" in text and "- State: unknown" in text
        assert "- forum: <https://forum.example.org/t/1>" in text

    def test_an_earlier_export_is_never_written_over(self, tmp_path):
        first = write_markdown([entry(1, "target:a/b")], tmp_path, now=NOW)
        second = write_markdown([entry(2, "target:a/c")], tmp_path, now=NOW)
        assert second.folder.name == first.folder.name + "-2"
        assert "Sentence number 1." in (first.folder / "target" / "a.md").read_text(encoding="utf-8")

    def test_an_empty_archive_gives_an_index_only(self, tmp_path):
        done = write_markdown([], tmp_path, now=NOW)
        assert [p.name for p in done.folder.iterdir()] == [INDEX] and done.topics == 0

    def test_a_destination_that_is_no_folder_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match="is not a folder"):
            write_markdown([], tmp_path / "missing", now=NOW)

    def test_a_failed_write_leaves_no_half_export(self, tmp_path, monkeypatch):
        def refuse(*_args, **_kwargs):
            raise OSError("disk full")
        monkeypatch.setattr(archive_markdown, "index_file", refuse)
        out = tmp_path / "out"
        out.mkdir()
        with pytest.raises(OSError):
            write_markdown([entry(1, "target:a/b")], out, now=NOW)
        assert list(out.iterdir()) == []


# --- the CLI, on a real archive -------------------------------------------------------------------------------------

def invoke(*args):
    from click.testing import CliRunner
    from orchestrator import cli
    return CliRunner(env={"PYTHONUTF8": "1", "COLUMNS": "250"}).invoke(cli.cli, list(args))


@pytest.fixture
def archive(make_rag, monkeypatch):
    from orchestrator import cli
    rag = make_rag()
    archive = DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())
    framework = SimpleNamespace(ditto_archive=archive, config=rag.config, resolve_path=lambda p: p)

    def require(self):
        self.framework_manager, self._initialized = framework, True
        return self
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)
    monkeypatch.setattr(cli, "_ditto_notice_once", lambda: None)
    return archive


class TestCli:

    def test_export_writes_the_topics_and_leaves_the_archive_unchanged(self, archive, tmp_path):
        first = archive.record(Candidate("target:rk3588/npu", "The NPU of the RK3588 has 6 TOPS.", "sources",
                                         PAGES[:2])).entry
        archive.confirm(first.id)
        archive.record(Candidate("target:rk3588/npu", "The NPU of the RK3588 has 8 TOPS.", "sources", PAGES[2:4]))
        archive.record(Candidate("board:pi5/ram", "The board has 8 GB of memory.", "sources", PAGES[4:6]))
        before = [e.model_dump() for e in archive.entries(kind="")]
        out = tmp_path / "out"
        out.mkdir()
        result = invoke("ditto", "archive", "export", "--to", str(out))
        assert result.exit_code == 0, result.output
        assert "Exported 2 entries in 2 topics" in result.output and "Obsidian" in result.output
        assert "1 copy kept for undoing a replacement is not exported" in result.output
        folder, = out.iterdir()
        assert (folder / "target" / "rk3588.md").is_file() and (folder / "board" / "pi5.md").is_file()
        assert "8 TOPS" in (folder / "target" / "rk3588.md").read_text(encoding="utf-8")
        assert [e.model_dump() for e in archive.entries(kind="")] == before

    def test_export_prints_machine_output(self, archive, tmp_path):
        result = invoke("ditto", "archive", "export", "--to", str(tmp_path), "--json")
        data = json.loads(result.stdout)
        assert result.exit_code == 0 and data["entries"] == 0 and Path(data["folder"]).parent == tmp_path

    def test_a_missing_folder_is_refused(self, archive, tmp_path):
        result = invoke("ditto", "archive", "export", "--to", str(tmp_path / "missing"))
        assert result.exit_code == 2 and "is not a folder" in result.output


# --- the window's button ---------------------------------------------------------------------------------------------

class TestWindow:

    def test_the_button_exports_off_the_gui_thread_and_says_where(self, qapp, tmp_path, monkeypatch):
        pytest.importorskip("PySide6")
        import threading

        from orchestrator.Core.config_manager import ConfigManager
        from orchestrator.gui import ditto_archive_window
        from test_ditto_archive_gui import FakeArchive, make_entry, wait_until
        told = []
        monkeypatch.setattr(ditto_archive_window, "plain_box",
                            lambda _parent, kind, _title, text: told.append((kind, text)))
        threads = []

        class Exporting(FakeArchive):
            def export_markdown(self, destination):
                threads.append(threading.current_thread() is threading.main_thread())
                return write_markdown(self.items, destination, now=NOW)

        archive = Exporting([make_entry(1), make_entry(2, kind="copy", copied_from="x")])
        framework = SimpleNamespace(config=ConfigManager(tmp_path / "configs"), ditto_archive=archive)
        window = ditto_archive_window.DittoArchiveWindow(framework, None, lang="en")
        try:
            wait_until(qapp, lambda: not window._jobs)
            assert window.btn_export.objectName() == "btn_archive_export"
            window.export_markdown(str(tmp_path))
            wait_until(qapp, lambda: not window._jobs)
            assert threads == [False]
            assert (tmp_path / "ditto-archive-20261213T073005Z" / "target" / "rk3588.md").is_file()
            kind, text = told[-1]
            assert kind == "information" and "entries: 1, topics: 1" in text and "Obsidian" in text
            assert "not in the export: 1" in text and window.btn_export.isEnabled()
            window.lang = "de"
            assert "Obsidian" in window._t("archive.export.done", entries=1, topics=1, folder="x")
        finally:
            window.close()
            window.deleteLater()
