"""
What a call to the expert costs, before and after it (orchestrator/llm/model_prices.py; DESIGN, Ditto as the pilot in
the module wizard, step 3c-3): the pinned table of each provider's pricing page (checked 2026-11-30), a price that
changes on a date, a long-prompt price, OpenRouter priced from its own API (never in offline mode), the estimate from
the counted prompt and the output limit with the web search's price per search, the actual cost from the answer's
token counts, and "no price known" instead of a guess.
"""

import json
from datetime import date
from types import SimpleNamespace
from typing import Optional

import pytest
import yaml

from orchestrator.llm import model_prices as mp
from orchestrator.llm.catalog import load_catalog

CATALOG = load_catalog()


def known(price: Optional[mp.Price]) -> mp.Price:
    """A price the test knows is there."""
    assert price is not None
    return price


def test_the_table_prices_every_cloud_model_of_the_catalogue_with_its_source():
    table = yaml.safe_load(mp.load_table.__globals__["TABLE_FILE"].read_text(encoding="utf-8"))["prices"]
    for provider in ("anthropic", "openai", "google"):
        block = table[provider]
        assert block["source"].startswith("https://") and block["checked"] == "2026-11-30"
        preset = CATALOG.providers[provider]
        for model in set(preset.suggested_models) | set(preset.models.values()):
            assert model in block["models"], f"{provider}:{model} has no price"


def test_table_prices_with_a_date_and_a_long_prompt():
    opus = known(mp.table_price("anthropic", "claude-opus-5-5"))
    assert (opus.input, opus.output) == (4.0, 20.0) and "pricing" in opus.source
    flash_now = known(mp.table_price("google", "gemini-3.8-flash", date(2026, 12, 31)))
    assert (flash_now.input, flash_now.output) == (0.75, 3.75) and "until 2026-12-31" in flash_now.notes[0]
    flash_later = known(mp.table_price("google", "gemini-3.8-flash", date(2027, 1, 1)))
    assert (flash_later.input, flash_later.output) == (1.5, 7.5) and not flash_later.notes
    haiku = known(mp.table_price("anthropic", "claude-haiku-5-5"))
    assert haiku.for_prompt(100_000).input == 0.10 and haiku.for_prompt(100_001).input == 0.50
    assert "does not say from how many tokens" in known(mp.table_price("openai", "gpt-6-astra")).notes[0]
    assert mp.table_price("anthropic", "claude-unknown-9") is None
    assert mp.table_price("ollama", "qwen3.5:4b") is None


def openrouter_list(**pricing):
    return json.dumps({"data": [{"id": "anthropic/claude-opus-5.5", "pricing": {
        "prompt": "0.000004", "completion": "0.00002", "web_search": "0.01", **pricing}}]}).encode()


def test_openrouter_is_priced_from_its_own_api_and_never_in_offline_mode(monkeypatch):
    asked = []
    price = known(mp.price_of("openrouter", "anthropic/claude-opus-5.5",
                              fetch=lambda url: asked.append(url) or openrouter_list()))
    assert asked == [mp.OPENROUTER_MODELS] and price.input == pytest.approx(4.0) and price.output == pytest.approx(20.0)
    assert price.search == pytest.approx(0.01) and "OpenRouter's API" in price.source
    assert mp.price_of("openrouter", "unknown/model", fetch=lambda url: openrouter_list()) is None
    assert mp.price_of("openrouter", "anthropic/claude-opus-5.5", fetch=lambda url: b"not json") is None
    from orchestrator.utils import locality
    monkeypatch.setattr(locality, "offline_mode", lambda config: True)
    with pytest.raises(locality.LocalityRefused):
        mp.price_of("openrouter", "anthropic/claude-opus-5.5", config=SimpleNamespace(get=lambda k, d=None: d),
                    fetch=lambda url: pytest.fail("reached out"))


def test_the_web_search_price_comes_from_the_catalogue_where_the_table_has_none():
    price = known(mp.price_of("anthropic", "claude-opus-5-5", web_search=CATALOG.providers["anthropic"].web_search))
    assert price.search == pytest.approx(0.01)
    assert known(mp.price_of("openai", "gpt-6.1-sol", web_search=CATALOG.providers["openai"].web_search)).search == \
        pytest.approx(0.01)


def test_the_estimate_and_the_actual_cost():
    price = mp.price_of("anthropic", "claude-opus-5-5", web_search=CATALOG.providers["anthropic"].web_search)
    before = mp.estimate(price, 2_000, 4_000, searches_possible=True)
    assert before.dollars == pytest.approx((2_000 * 4 + 4_000 * 20) / 1_000_000)
    assert "at most $0.0880" in before.lines[0] and "$0.01 per web search" in before.lines[1]
    usage = SimpleNamespace(input_tokens=1_500, output_tokens=800, cache_read_tokens=0, cache_write_tokens=0)
    after = mp.actual(price, usage, searches=3)
    assert after.dollars == pytest.approx((1_500 * 4 + 800 * 20) / 1_000_000 + 0.03)
    assert "3 web searches" in after.lines[0]
    capped = mp.estimate(price, 2_000, 4_000, searches_max=5)
    assert before.dollars is not None
    assert capped.dollars == pytest.approx(before.dollars + 0.05)
    assert "up to 5 web searches at $0.01 each" in capped.lines[0]
    unknown = mp.Price(2.0, 10.0, "a pricing page")
    assert "price is not known" in mp.estimate(unknown, 10, 10, searches_possible=True).lines[1]
    assert "up to 3 web searches, whose price is not known" in mp.estimate(unknown, 10, 10, searches_max=3).lines[1]
    assert "price that is not known" in mp.actual(unknown, usage, searches=2).lines[1]
    assert mp.estimate(None, 10, 10).dollars is None and "No price known" in mp.estimate(None, 10, 10).lines[0]
    assert mp.actual(None, usage).dollars is None


def test_the_expert_check_names_the_price():
    from orchestrator.Core import archive_expert as ae
    lines = "\n".join(ae.check("anthropic:claude-opus-5-5", "", CATALOG).lines())
    assert "Price: $4 input and $20 output per million tokens" in lines and "$0.01 per web search" in lines
    assert "read from OpenRouter's own API" in "\n".join(ae.check("openrouter:anthropic/claude-opus-5.5", "",
                                                                   CATALOG).lines())
    assert "no price known" in "\n".join(ae.check("ollama:qwen3.5:4b", "", CATALOG).lines())
    assert ae.check("anthropic:claude-opus-5-5", "", CATALOG).as_json()["price"]["input"] == 4.0
