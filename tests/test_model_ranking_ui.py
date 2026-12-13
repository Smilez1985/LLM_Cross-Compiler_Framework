"""
The model ranking by command and by mouse (`llm-cli ditto archive ranking`, Ditto > Ditto's Archive...: the ranking row;
Core/model_ranking.fetch_for_person): the person fetches one source on their own request, the key for Artificial
Analysis comes from the framework's secrets (a known secret of Security > Secrets...), the ranking is kept on this
computer and shown with its source, dates, licence and attribution.
"""

import json
import threading
import time
from types import SimpleNamespace

import pytest

from orchestrator.Core import model_ranking as mr
from test_model_ranking import aa_page, epoch_zip


def framework(tmp_path, secret=None):
    asked = []

    def get_secret(name):
        asked.append(name)
        return secret
    return SimpleNamespace(config=SimpleNamespace(user_state_dir=str(tmp_path), get=lambda key, default=None: default),
                           secrets_manager=SimpleNamespace(get_secret=get_secret)), asked


def fake_fetch(monkeypatch, record):
    real = mr.fetch

    def fetch(source, actor, *, key=None, config=None, get=None):
        record.append((source, actor, key, threading.current_thread() is threading.main_thread()))
        data = {"epoch": lambda url, h: epoch_zip([("Claude Opus 5.5", 168.5, "2026-11-20")]),
                "artificial_analysis": lambda url, h: aa_page([("a-model", 61.0)])}
        return real(source, actor, key=key, config=config, get=data[source])
    monkeypatch.setattr(mr, "fetch", fetch)


def test_the_key_comes_from_the_secrets_and_the_ranking_is_kept(tmp_path, monkeypatch):
    fw, asked = framework(tmp_path, secret="aa-key")
    calls = []
    fake_fetch(monkeypatch, calls)
    ranking = mr.fetch_for_person(fw, "artificial_analysis", "gui")
    assert asked == [mr.SECRET] and calls[0][2] == "aa-key" and ranking.rows[0].name == "a-model"
    kept = mr.load(tmp_path)
    assert kept is not None and kept.source == "artificial_analysis"
    mr.fetch_for_person(fw, "epoch", "cli")
    assert asked == [mr.SECRET], "an open source asks for no key"
    with pytest.raises(PermissionError):
        mr.fetch_for_person(fw, "epoch", "mcp")
    lines = mr.summary_lines(mr.load(tmp_path))
    assert "Epoch AI Capabilities Index: 1 models, as of 2026-11-20" in lines[0] and "CC BY 4.0" in lines[1]
    assert lines[2].strip() == "1. Claude Opus 5.5 (168.5)"
    assert mr.summary_lines(None) == ["No model ranking was fetched on this computer yet."]


def test_the_key_is_a_known_secret():
    from orchestrator.Core.secret_entries import KNOWN_SECRETS
    from orchestrator.utils.localization import ui_text
    assert mr.SECRET in KNOWN_SECRETS
    assert "Artificial Analysis" in ui_text(KNOWN_SECRETS[mr.SECRET], "en")
    assert "Artificial Analysis" in ui_text(KNOWN_SECRETS[mr.SECRET], "de")


def test_the_command_fetches_and_shows(tmp_path, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli
    fw, _asked = framework(tmp_path)
    calls = []
    fake_fetch(monkeypatch, calls)

    def require(self):
        self.framework_manager, self._initialized = fw, True
        return self
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)
    runner = CliRunner()
    empty = runner.invoke(cli.cli, ["ditto", "archive", "ranking"])
    assert empty.exit_code == 0 and "No model ranking was fetched" in empty.output
    out = runner.invoke(cli.cli, ["ditto", "archive", "ranking", "--fetch", "epoch"])
    assert out.exit_code == 0, out.output
    assert calls == [("epoch", "cli", None, True)] and "Claude Opus 5.5" in out.output
    data = json.loads(runner.invoke(cli.cli, ["ditto", "archive", "ranking", "--json"]).stdout)
    assert data["source"] == "epoch" and data["licence"] == "CC BY 4.0"
    missing = runner.invoke(cli.cli, ["ditto", "archive", "ranking", "--fetch", "artificial_analysis"])
    assert missing.exit_code == 1 and "needs your own key" in missing.output


def test_the_window_fetches_off_the_gui_thread(qapp, tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui.ditto_archive_window import DittoArchiveWindow
    from test_ditto_archive_gui import FakeArchive
    fw, _asked = framework(tmp_path)
    fw.ditto_archive = FakeArchive()
    calls = []
    fake_fetch(monkeypatch, calls)
    window = DittoArchiveWindow(fw, None, lang="en")
    try:
        assert "No model ranking was fetched" in window.lbl_ranking.text()
        assert [window.cb_ranking_source.itemData(i) for i in range(window.cb_ranking_source.count())] == \
            ["lmarena", "epoch", "artificial_analysis"]
        window.cb_ranking_source.setCurrentIndex(1)
        window.btn_ranking_fetch.click()
        end = time.monotonic() + 10
        while "Epoch AI" not in window.lbl_ranking.text() and time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.01)
        assert calls == [("epoch", "gui", None, False)] and "Claude Opus 5.5" in window.lbl_ranking.text()
        assert window.btn_ranking_fetch.isEnabled()
    finally:
        window.close()
