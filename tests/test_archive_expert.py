"""
The expert of Ditto's archive (orchestrator/Core/archive_expert.py; DESIGN, Ditto as the pilot in the module wizard,
step 3c-2): two settings the person alone sets (archive_expert as provider:model, archive_expert_effort, empty =
medium); the check refuses no provider:model, an unknown provider, Ditto's own model and a model the kept ranking
places below or equal, warns when the ranking cannot say, and names the provider's own web search where the catalogue
has one for its adapter (checked in each provider's documentation on 2026-12-01).
"""

import json
from types import SimpleNamespace

import pytest

from orchestrator.Core import archive_expert as ae
from orchestrator.Core import model_ranking as mr
from orchestrator.llm.catalog import load_catalog
from test_model_ranking import TABLE, lmarena_page

CATALOG = load_catalog()


def ranking():
    r = mr.parse_lmarena([lmarena_page([("Strong (High)", 1514.1, "overall"), ("Weak (High)", 1397.8, "overall")], 2)])
    r.fetched = "2026-11-29T05:00:00+00:00"
    return r


def test_the_check_refuses_what_cannot_be_the_expert():
    opus, haiku = "anthropic:claude-opus-5-5", "anthropic:claude-haiku-5-5"
    assert ae.check("", haiku, CATALOG).state == "none"
    for expert, why in (("claude-opus-5-5", "provider:model"), ("nowhere:model-x", "not in the catalogue"),
                        (haiku, "Ditto's own model")):
        result = ae.check(expert, haiku, CATALOG, ranking(), table=TABLE)
        assert result.state == "refused" and why in " ".join(result.notes), (expert, result.notes)
    assert ae.check(opus, haiku, CATALOG, ranking(), effort="huge", table=TABLE).state == "refused"
    weaker = ae.check(haiku, opus, CATALOG, ranking(), table=TABLE)
    assert weaker.state == "refused" and "does not rank above" in weaker.notes[-1]


def test_a_stronger_expert_is_ok_and_names_its_web_search():
    result = ae.check("anthropic:claude-opus-5-5", "anthropic:claude-haiku-5-5", CATALOG, ranking(), table=TABLE)
    assert result.state == "ok" and result.usable and result.effort == "medium"
    assert result.web_search.tool == "web_search_20260318" and result.web_search.price_per_1000 == 10.0
    lines = "\n".join(result.lines())
    assert "place 1 of 2" in lines and "the provider's own (web_search_20260318" in lines
    data = result.as_json()
    assert data["state"] == "ok" and data["web_search"]["checked"] == "2026-12-01" and data["ranking"] == "lmarena"


def test_it_warns_when_the_ranking_cannot_say():
    unlisted = ae.check("openai:gpt-6.1-sol", "ollama:qwen3.5:4b", CATALOG, ranking(), table=TABLE)
    assert unlisted.state == "warn" and unlisted.usable
    nothing = ae.check("openai:gpt-6.1-sol", "ollama:qwen3.5:4b", CATALOG, None, table=TABLE)
    assert nothing.state == "warn" and "you decide" in nothing.notes[0]
    no_ditto = ae.check("openai:gpt-6.1-sol", "", CATALOG, ranking(), table=TABLE)
    assert no_ditto.state == "warn" and "not set up" in no_ditto.notes[0]
    google = ae.check("google:gemini-3.8-flash", "", CATALOG)
    assert google.web_search is None and "the framework's own" in "\n".join(google.lines())


def test_the_web_search_of_each_provider_is_written_down_with_its_source():
    by_id = {pid: p.web_search for pid, p in CATALOG.providers.items()}
    assert {pid for pid, ws in by_id.items() if ws} == {"anthropic", "openai", "openrouter"}
    assert {pid for pid, ws in by_id.items() if ws and ws.usable} == {"anthropic", "openai"}, "round 129"
    openrouter = "\n".join(ae.check("openrouter:anthropic/claude-opus-5.5", "", CATALOG).lines())
    assert "the framework's own (the provider's openrouter:web_search is documented for another endpoint" in openrouter
    for ws in filter(None, by_id.values()):
        assert ws.source.startswith("https://") and ws.checked == "2026-12-01"


class Config:
    def __init__(self, state_dir):
        self.values = {"user_state_dir": str(state_dir)}
        self.saved = 0
        self.user_state_dir = str(state_dir)

    def get(self, key, default=None):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value
        return True

    def save_user_config(self):
        self.saved += 1
        return True


def framework(tmp_path, ditto_target=("anthropic", "claude-haiku-5-5")):
    client = SimpleNamespace(catalog=CATALOG,
                             resolve=lambda task: SimpleNamespace(provider=ditto_target[0], model=ditto_target[1]))
    ditto = SimpleNamespace(client=client, _client_for_call=lambda: client)
    return SimpleNamespace(config=Config(tmp_path), get_component=lambda name: ditto)


def test_only_the_person_sets_it_and_a_refused_model_changes_nothing(tmp_path, monkeypatch):
    fw = framework(tmp_path)
    monkeypatch.setattr(mr, "aliases", lambda path=None: TABLE)
    with pytest.raises(PermissionError):
        ae.set_expert(fw, "anthropic:claude-opus-5-5", "", "mcp")
    with pytest.raises(ValueError, match="own model"):
        ae.set_expert(fw, "anthropic:claude-haiku-5-5", "", "gui")
    assert fw.config.values.get(ae.SETTING) is None and fw.config.saved == 0
    result = ae.set_expert(fw, "anthropic:claude-opus-5-5", "high", "cli")
    assert result.state == "warn", "no ranking kept yet: the person decides"
    assert fw.config.values[ae.SETTING] == "anthropic:claude-opus-5-5"
    assert fw.config.values[ae.EFFORT_SETTING] == "high" and fw.config.saved == 1
    mr.save(tmp_path, ranking())
    assert ae.check_for(fw).state == "ok"
    ae.set_expert(fw, "", "", "gui")
    assert fw.config.values[ae.SETTING] == "" and ae.check_for(fw).state == "none"


def test_the_settings_are_the_persons_and_checked():
    import tempfile
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.llm.settings_change import PERSON_ONLY_SETTINGS, person_only_text
    assert {ae.SETTING, ae.EFFORT_SETTING} <= set(PERSON_ONLY_SETTINGS)
    assert "costs money" in person_only_text(ae.SETTING)
    config = ConfigManager(tempfile.mkdtemp())
    assert config.set(ae.SETTING, "anthropic:claude-opus-5-5") and not config.set(ae.SETTING, "no model")
    assert config.set(ae.EFFORT_SETTING, "max") and not config.set(ae.EFFORT_SETTING, "huge")


def test_the_command_shows_and_sets(tmp_path, monkeypatch):
    from click.testing import CliRunner
    from orchestrator import cli
    fw = framework(tmp_path)
    monkeypatch.setattr(mr, "aliases", lambda path=None: TABLE)

    def require(self):
        self.framework_manager, self._initialized = fw, True
        return self
    monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)
    runner = CliRunner()
    assert "The expert: none" in runner.invoke(cli.cli, ["ditto", "archive", "expert"]).output
    out = runner.invoke(cli.cli, ["ditto", "archive", "expert", "anthropic:claude-opus-5-5", "--effort", "high"])
    assert out.exit_code == 0, out.output
    assert "anthropic:claude-opus-5-5 (effort high)" in out.output and "you decide" in out.output
    own = runner.invoke(cli.cli, ["ditto", "archive", "expert", "anthropic:claude-haiku-5-5"])
    assert own.exit_code == 1 and "own model" in own.output
    data = json.loads(runner.invoke(cli.cli, ["ditto", "archive", "expert", "--json"]).stdout)
    assert data["expert"] == "anthropic:claude-opus-5-5" and data["effort"] == "high"
    assert runner.invoke(cli.cli, ["ditto", "archive", "expert", "--clear"]).exit_code == 0
    assert fw.config.values[ae.SETTING] == ""


def test_the_window_sets_it_off_the_gui_thread(qapp, tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    import time
    from orchestrator.gui.ditto_archive_window import DittoArchiveWindow
    from test_ditto_archive_gui import FakeArchive
    fw = framework(tmp_path)
    fw.ditto_archive = FakeArchive()
    monkeypatch.setattr(mr, "aliases", lambda path=None: TABLE)
    window = DittoArchiveWindow(fw, None, lang="en")

    def wait(condition):
        end = time.monotonic() + 10
        while not condition() and time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.01)
    try:
        wait(lambda: "The expert:" in window.lbl_expert.text())
        assert "The expert: none" in window.lbl_expert.text()
        window.edt_expert.setText("anthropic:claude-opus-5-5")
        window.cb_expert_effort.setCurrentIndex(window.cb_expert_effort.findData("high"))
        window.btn_expert_set.click()
        wait(lambda: "claude-opus-5-5 (effort high)" in window.lbl_expert.text())
        assert fw.config.values[ae.SETTING] == "anthropic:claude-opus-5-5"
        shown = []
        monkeypatch.setattr(window, "_tell", lambda kind, text: shown.append(text))
        window.edt_expert.setText("anthropic:claude-haiku-5-5")
        window.btn_expert_set.click()
        wait(lambda: shown)
        assert "own model" in shown[0] and fw.config.values[ae.SETTING] == "anthropic:claude-opus-5-5"
    finally:
        window.close()
