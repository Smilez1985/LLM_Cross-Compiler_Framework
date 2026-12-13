"""
The public ranking that decides whether an expert is stronger than Ditto's model (orchestrator/Core/model_ranking.py;
DESIGN, Ditto as the pilot in the module wizard, step 3c-1): three sources read on the person's request only, never
by an AI and never in offline mode; kept on this computer only; the pinned alias table names only the catalogue's
exact ids; the comparison refuses an expert ranked below or equal and warns for a model that is not listed. The data
here is made up in the shape of each source's real answer (checked on 2026-11-29): no source's data is copied into
the repository.
"""

import io
import json
import os
import stat
import zipfile
from types import SimpleNamespace

import pytest
import yaml

from orchestrator.Core import model_ranking as mr

REPO = mr.ALIASES_FILE.parents[1]


def aa_page(models, page=1, more=False):
    return json.dumps({"tier": "free", "intelligence_index_version": 5.0,
                       "pagination": {"page": page, "page_size": 2, "total_pages": 2, "has_more": more},
                       "data": [{"id": f"id-{slug}", "name": slug.title(), "slug": slug,
                                 "evaluations": {"artificial_analysis_intelligence_index": score}}
                                for slug, score in models]}).encode()


def lmarena_page(rows, total):
    return json.dumps({"num_rows_total": total, "rows": [
        {"row_idx": i, "row": {"model_name": name, "rating": rating, "rank": i + 1, "category": category,
                               "leaderboard_publish_date": "2026-11-22"}}
        for i, (name, rating, category) in enumerate(rows)]}).encode()


def epoch_zip(rows):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        text = "Model,Display name,eci,eci_ci_low,eci_ci_high,date\n" + "".join(
            f"{name},{name},{eci},0,0,{date}\n" for name, eci, date in rows)
        z.writestr("epoch_capabilities_index/eci_scores.csv", text)
    return out.getvalue()


TABLE = {"lmarena": {"Strong (High)": "anthropic:claude-opus-5-5", "Strong": "anthropic:claude-opus-5-5",
                     "Weak (High)": "anthropic:claude-haiku-5-5"},
         "epoch": {}, "artificial_analysis": {}}


def test_each_source_is_read_in_its_own_shape():
    aa = mr.parse_artificial_analysis([aa_page([("a-model", 61.2), ("no-index", None)])])
    assert [(r.name, r.score) for r in aa.rows] == [("a-model", 61.2)] and aa.version == "5.0"
    lm = mr.parse_lmarena([lmarena_page([("Strong (High)", 1514.1, "overall"), ("Coding only", 1600.0, "coding")],
                                        2)])
    assert [r.name for r in lm.rows] == ["Strong (High)"] and lm.source_date == "2026-11-22"
    ep = mr.parse_epoch(epoch_zip([("Strong", 168.5, "2026-09-22"), ("Weak", 160.2, "2026-10-07")]))
    assert ep.position("Weak") == 2 and ep.source_date == "2026-10-07"
    with pytest.raises(mr.RankingError):
        mr.parse_epoch(b"not a zip")
    with pytest.raises(mr.RankingError):
        mr.parse_artificial_analysis([b"{}"])


def test_fetch_is_the_persons_pages_through_and_needs_the_key():
    asked = []

    def get(url, headers):
        asked.append((url, headers))
        page = int(url.rsplit("page=", 1)[1])
        return aa_page([(f"m{page}", 50.0 + page)], page, more=page == 1)
    with pytest.raises(PermissionError):
        mr.fetch("artificial_analysis", "mcp", key="k", get=get)
    with pytest.raises(mr.RankingError, match="needs your own key"):
        mr.fetch("artificial_analysis", "gui", get=get)
    ranking = mr.fetch("artificial_analysis", "cli", key="k-123", get=get)
    assert [r.name for r in ranking.rows] == ["m1", "m2"] and ranking.fetched
    assert asked[0][1] == {"x-api-key": "k-123"} and asked[0][0].endswith("?page=1") and len(asked) == 2

    seen = []

    def lm_get(url, headers):
        seen.append(url)
        assert headers == {}
        return lmarena_page([("Strong (High)", 1500.0, "overall")], 150)
    mr.fetch("lmarena", "gui", get=lm_get)
    assert len(seen) == 2 and "offset=100" in seen[1] and "%27overall%27" in seen[0]
    with pytest.raises(mr.RankingError, match="No model ranking"):
        mr.fetch("made-up", "gui", get=lm_get)


def test_offline_mode_refuses_the_fetch(monkeypatch):
    from orchestrator.utils import locality
    config = SimpleNamespace(get=lambda key, default=None: True if key == "offline_mode" else default)
    monkeypatch.setattr(locality, "offline_mode", lambda cfg: True)
    with pytest.raises(locality.LocalityRefused):
        mr.fetch("epoch", "gui", config=config, get=lambda url, headers: pytest.fail("reached out"))


def test_it_is_kept_on_this_computer_only(tmp_path):
    ranking = mr.parse_epoch(epoch_zip([("Strong", 168.5, "2026-09-22")]))
    ranking.fetched = "2026-11-29T05:00:00+00:00"
    path = mr.save(tmp_path, ranking)
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    again = mr.load(tmp_path)
    assert again is not None
    assert again.source == "epoch" and again.rows[0].name == "Strong" and again.fetched == ranking.fetched
    data = json.loads(path.read_text())
    assert data["licence"] == "CC BY 4.0" and "Epoch AI" in data["attribution"]
    path.write_text("{broken")
    assert mr.load(tmp_path) is None


def test_the_comparison_refuses_below_or_equal_and_warns_when_not_listed():
    ranking = mr.parse_lmarena([lmarena_page([("Strong (High)", 1514.1, "overall"), ("Strong", 1490.0, "overall"),
                                              ("Weak (High)", 1397.8, "overall")], 3)])
    ranking.fetched = "2026-11-29T05:00:00+00:00"
    up = mr.compare(ranking, "anthropic:claude-haiku-5-5", "anthropic:claude-opus-5-5", TABLE)
    assert up.state == "stronger" and up.expert.name == "Strong (High)", "the best-scored variant counts"
    assert any("place 1 of 3" in line for line in up.lines()) and "CC BY 4.0" in up.lines()[0]
    down = mr.compare(ranking, "anthropic:claude-opus-5-5", "anthropic:claude-haiku-5-5", TABLE)
    assert down.state == "refused" and "does not rank above" in down.lines()[-1]
    same = mr.compare(ranking, "anthropic:claude-opus-5-5", "anthropic:claude-opus-5-5", TABLE)
    assert same.state == "refused" and "own model" in same.notes[0]
    unlisted = mr.compare(ranking, "ollama:qwen3.5:4b", "anthropic:claude-opus-5-5", TABLE)
    assert unlisted.state == "unknown" and "ollama:qwen3.5:4b is not listed" in unlisted.notes[0]
    none = mr.compare(None, "ollama:qwen3.5:4b", "anthropic:claude-opus-5-5", TABLE)
    assert none.state == "unknown" and "No model ranking was fetched" in none.lines()[0]


def test_the_alias_table_names_only_the_catalogues_exact_ids():
    catalogue = yaml.safe_load((REPO / "configs" / "llm_providers.yml").read_text(encoding="utf-8"))["providers"]
    known = set()
    for pid, provider in catalogue.items():
        models = provider.get("models") or {}
        known |= {f"{pid}:{m}" for m in (list(models.values()) if isinstance(models, dict) else models)}
        known |= {f"{pid}:{m}" for m in provider.get("suggested_models") or []}
    table = mr.aliases()
    assert set(table) == set(mr.SOURCES)
    raw = yaml.safe_load(mr.ALIASES_FILE.read_text(encoding="utf-8"))
    for source in mr.SOURCES:
        for name, model in (raw.get(source) or {}).items():
            assert model in known, f"{source}: {name} -> {model} is no model of configs/llm_providers.yml"
            assert table[source][name] == model
