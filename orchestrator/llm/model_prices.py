#!/usr/bin/env python3
"""
What a call to a cloud model costs, before and after it (DESIGN, Ditto as the pilot in the module wizard, step 3c-3;
the maintainer's decision of 2026-11-23: "kosten ja", the provider's API first, the pinned table where there is none).

- price_of(): a model's input and output price per million tokens, from the provider's own API where its
  documentation offers one (OpenRouter's GET /api/v1/models, per token, also per web search; fetched only when it is
  asked, never in offline mode) and else from the pinned table (configs/cloud_cache.yml `prices`, each provider's
  pricing page with the date it was checked). A model neither names has no price: None, never a guess.
- estimate(): the cost before the call, from the prompt's counted tokens and the output limit (so it is the most the
  answer can cost), plus the price per search of the provider's own web search where it is known: for the most
  searches the person allows (step 3c-4b), else with the note that the number of searches is not known before.
- actual(): the cost after the call, from the answer's token counts (and the searches it reports).

All amounts are US dollars, as the providers price them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Dict, List, Optional

from orchestrator.llm.cloud_cache import load_table

OPENROUTER_MODELS = "https://openrouter.ai/api/v1/models"
OPENROUTER_MAX_BYTES = 16 * 1024 * 1024
MILLION = 1_000_000


@dataclass
class Price:
    """US dollars per million tokens (input, output), where they come from, and what else the source says."""
    input: float
    output: float
    source: str
    checked: str = ""                       # the date the pinned table was checked; "" for a price read just now
    long_over: Optional[int] = None         # prompt tokens above which long_input and long_output apply
    long_input: Optional[float] = None
    long_output: Optional[float] = None
    search: Optional[float] = None          # US dollars per web search, where the source states it
    notes: List[str] = field(default_factory=list)

    def for_prompt(self, prompt_tokens: int) -> "Price":
        """The price for a prompt of this length (the long-context price above long_over)."""
        if self.long_over is not None and prompt_tokens > self.long_over and self.long_input is not None:
            return Price(self.long_input, self.long_output or self.output, self.source, self.checked,
                         search=self.search, notes=list(self.notes))
        return self

    def line(self) -> str:
        when = f", checked {self.checked}" if self.checked else ""
        return (f"Price: ${self.input:g} input and ${self.output:g} output per million tokens ({self.source}{when})"
                + (f"; ${self.search:g} per web search" if self.search is not None else ""))


def _number(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def table_price(provider: str, model: str, today: Optional[date] = None,
                table: Optional[Dict[str, Any]] = None) -> Optional[Price]:
    """The pinned table's price of `provider`'s `model` on `today` (a price that changes on a date the page states
    takes the later one after `until`); None when the table does not name it."""
    table = load_table() if table is None else table
    block = ((table.get("prices") or {}).get(provider) or {}) if isinstance(table, dict) else {}
    entry = (block.get("models") or {}).get(model) if isinstance(block, dict) else None
    if not isinstance(entry, dict) or _number(entry.get("input")) is None or _number(entry.get("output")) is None:
        return None
    price = Price(float(entry["input"]), float(entry["output"]), str(block.get("source") or ""),
                  str(block.get("checked") or ""))
    until = str(entry.get("until") or "")
    if until and (today or date.today()).isoformat() > until and _number(entry.get("then_input")) is not None:
        price.input, price.output = float(entry["then_input"]), float(entry.get("then_output", price.output))
    elif until:
        price.notes.append(f"This price holds until {until}; it is "
                           f"${float(entry.get('then_input', price.input)):g} input and "
                           f"${float(entry.get('then_output', price.output)):g} output after that.")
    if isinstance(entry.get("long_over"), int):
        price.long_over = int(entry["long_over"])
        price.long_input, price.long_output = _number(entry.get("long_input")), _number(entry.get("long_output"))
    if entry.get("long_context") == "unknown":
        price.notes.append("A long prompt is priced higher, and the page does not say from how many tokens on.")
    return price


def openrouter_price(model: str, fetch: Callable[[str], bytes]) -> Optional[Price]:
    """OpenRouter's own price of `model` (its GET /api/v1/models: US dollars per token, and per web search)."""
    try:
        data = json.loads(fetch(OPENROUTER_MODELS))
    except (ValueError, TypeError):
        return None
    for item in data.get("data") or [] if isinstance(data, dict) else []:
        if isinstance(item, dict) and item.get("id") == model:
            pricing = item.get("pricing") or {}
            prompt, completion = _number(pricing.get("prompt")), _number(pricing.get("completion"))
            if prompt is None or completion is None:
                return None
            return Price(prompt * MILLION, completion * MILLION, f"OpenRouter's API, GET {OPENROUTER_MODELS}",
                         search=_number(pricing.get("web_search")))
    return None


def _fetch_public(url: str) -> bytes:
    from orchestrator.utils.download import PinnedDownloader
    return PinnedDownloader().get_bytes(url, OPENROUTER_MAX_BYTES, "OpenRouter's model list")


def price_of(provider: str, model: str, *, today: Optional[date] = None, config: Any = None,
             fetch: Optional[Callable[[str], bytes]] = None, web_search: Any = None) -> Optional[Price]:
    """The price of `provider`'s `model`: OpenRouter's API for OpenRouter (refused in offline mode, as every
    reach-out), else the pinned table; the price per search from the provider's web search spec where the source
    gives none (llm/catalog.WebSearchSpec.price_per_1000). None when no price is known."""
    if provider == "openrouter":
        from orchestrator.utils.locality import LocalityRefused, check_reach, offline_mode
        if offline_mode(config) and not check_reach(OPENROUTER_MODELS, config).local:
            raise LocalityRefused(check_reach(OPENROUTER_MODELS, config), "Reading OpenRouter's prices")
        try:
            price = openrouter_price(model, fetch or _fetch_public)
        except Exception:  # noqa: BLE001 - not reachable now: no price known, said as such
            price = None
    else:
        price = table_price(provider, model, today)
    if price is not None and price.search is None and getattr(web_search, "price_per_1000", None) is not None:
        price.search = float(web_search.price_per_1000) / 1000
    return price


@dataclass
class Cost:
    """A cost in US dollars (None: no price known) with the lines that say how it was reached."""
    dollars: Optional[float]
    lines: List[str] = field(default_factory=list)


def estimate(price: Optional[Price], prompt_tokens: int, output_limit: int, *, searches_possible: bool = False,
             searches_max: int = 0) -> Cost:
    """The cost before the call: the counted prompt at the input price and the whole output limit at the output price
    (the most the answer can cost), and, for the provider's own web search, its price per search: with `searches_max`
    (the most searches the person allows for the call) all of them are counted, so the estimate stays the most the
    call can cost; without it the number of searches is not known before."""
    if price is None:
        return Cost(None, ["No price known for this model: the cost cannot be estimated before the call."])
    p = price.for_prompt(prompt_tokens)
    dollars = (prompt_tokens * p.input + output_limit * p.output) / MILLION
    searches = f"up to {output_limit} output tokens at ${p.output:g} per million"
    extra: List[str] = []
    if searches_max and p.search is not None:
        dollars += searches_max * p.search
        searches += f", up to {searches_max} web searches at ${p.search:g} each"
    elif searches_max:
        extra.append(f"Plus up to {searches_max} web searches, whose price is not known.")
    elif searches_possible:
        extra.append(f"Plus ${p.search:g} per web search; how many searches the expert makes is not known before."
                     if p.search is not None else
                     "Plus its web searches, whose price is not known; how many it makes is not known before.")
    lines = [f"Estimated cost: at most ${dollars:.4f} ({prompt_tokens} prompt tokens at ${p.input:g}, {searches})."]
    return Cost(dollars, lines + extra + [price.line()] + list(price.notes))


def actual(price: Optional[Price], usage: Any, searches: int = 0) -> Cost:
    """The cost after the call, from the answer's token counts (`usage`: input_tokens, output_tokens and the cache's
    read and write tokens, which count at the input price here, as no read price is known) and the searches it
    reports."""
    if price is None:
        return Cost(None, ["No price known for this model: the cost of the call is not known."])
    prompt = sum(int(getattr(usage, name, 0) or 0) for name in ("input_tokens", "cache_read_tokens",
                                                                 "cache_write_tokens"))
    output = int(getattr(usage, "output_tokens", 0) or 0)
    p = price.for_prompt(prompt)
    dollars = (prompt * p.input + output * p.output) / MILLION
    lines = [f"Cost: ${dollars:.4f} ({prompt} prompt tokens, {output} output tokens)."]
    if searches:
        if p.search is None:
            lines.append(f"Plus {searches} web searches at a price that is not known.")
            return Cost(dollars, lines)
        dollars += searches * p.search
        lines[0] = f"Cost: ${dollars:.4f} ({prompt} prompt tokens, {output} output tokens, {searches} web searches)."
    return Cost(dollars, lines)


__all__ = ["Cost", "MILLION", "OPENROUTER_MODELS", "Price", "actual", "estimate", "openrouter_price", "price_of",
           "table_price"]
