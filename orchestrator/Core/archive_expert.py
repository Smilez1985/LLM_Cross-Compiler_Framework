#!/usr/bin/env python3
"""
The expert of Ditto's archive: the stronger model the person may ask about a claim that too few sources back (DESIGN,
Ditto as the pilot in the module wizard, step 3c-2; the maintainer's decisions of 2026-11-23, 2026-11-28 and
2026-11-29).

Two settings the person alone sets (llm/settings_change PERSON_DECIDES): `archive_expert`, the expert as
provider:model (as in ai_fallback_chain), and `archive_expert_effort` (low to max; empty = medium). check() says
whether that model may be the expert:

- refused: no provider:model, a provider the catalogue does not know (or a removed one), a model without a name, or
  Ditto's own provider:model (another model of the same provider is fine), or a model the kept public ranking
  (Core/model_ranking.py) places below or equal to Ditto's;
- warn: the ranking or its table of names does not list one of the two models, or no ranking was fetched, or Ditto's
  model is not set up: the person decides;
- ok: the ranking places the expert above Ditto's model.

It names the provider's own web search where configs/llm_providers.yml has one the framework switches on for its
adapter (`web_search` with `usable`), else the framework's web search is the expert's. set_expert() is the one writer of the two settings, the person's only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Tuple

from orchestrator.utils.actors import require_person

SETTING = "archive_expert"
EFFORT_SETTING = "archive_expert_effort"
DEFAULT_EFFORT = "medium"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
STATES = ("ok", "warn", "refused", "none")


def split(model: Any) -> Tuple[str, str]:
    """(provider, model) of a provider:model text; ("", "") when it is none."""
    text = str(model or "").strip()
    provider, _, name = text.partition(":")
    return (provider.strip(), name.strip()) if provider and name else ("", "")


@dataclass
class ExpertCheck:
    """Whether `expert` may be the expert of the archive, and with what."""
    state: str
    expert: str = ""
    ditto: str = ""
    effort: str = DEFAULT_EFFORT
    web_search: Any = None          # llm/catalog.WebSearchSpec of the expert's provider, None: the framework's
    comparison: Any = None          # Core/model_ranking.Comparison
    price: Any = None               # llm/model_prices.Price from the pinned table (OpenRouter: read at the call)
    notes: List[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        """The person may ask it (after the warning when there is one)."""
        return self.state in ("ok", "warn")

    def lines(self) -> List[str]:
        out = [f"The expert: {self.expert or 'none'} (effort {self.effort}); Ditto's model: {self.ditto or 'unknown'}."]
        if self.comparison is not None and self.comparison.ranking is not None:
            out += self.comparison.lines()[:3]
        if self.expert and self.state != "refused":
            ws = self.web_search
            if ws is not None and ws.usable:
                out.append(f"Web search: the provider's own ({ws.tool}, {ws.source}, checked {ws.checked})")
            elif ws is not None:
                out.append(f"Web search: the framework's own (the provider's {ws.tool} is documented for another "
                           f"endpoint than the one the framework uses, checked {ws.checked})")
            else:
                out.append("Web search: the framework's own (the provider has none through the framework)")
            if split(self.expert)[0] == "openrouter":
                out.append("Price: read from OpenRouter's own API before each call.")
            elif self.price is not None:
                out += [self.price.line()] + list(self.price.notes)
            else:
                out.append("Price: no price known for this model (the cost cannot be estimated).")
        return out + list(self.notes)

    def as_json(self) -> dict:
        ws = self.web_search
        price = self.price
        return {"state": self.state, "expert": self.expert, "ditto": self.ditto, "effort": self.effort,
                "web_search": ws.model_dump() if ws is not None else None, "notes": list(self.notes),
                "price": None if price is None else {"input": price.input, "output": price.output,
                                                     "source": price.source, "checked": price.checked},
                "ranking": self.comparison.ranking.source if self.comparison is not None
                and self.comparison.ranking is not None else None}


def check(expert: Any, ditto: Any, catalog: Any, ranking: Any = None, effort: Any = None,
          table: Any = None) -> ExpertCheck:
    """Whether `expert` (provider:model) may be the expert while Ditto runs `ditto` (provider:model, "" when Ditto is
    not set up), judged by `ranking` (Core/model_ranking.Ranking or None) and the `catalog` (llm/catalog.Catalog)."""
    from orchestrator.Core import model_ranking
    effort = str(effort or "").strip().lower() or DEFAULT_EFFORT
    expert = str(expert or "").strip()
    ditto = str(ditto or "").strip()
    if not expert:
        return ExpertCheck("none", ditto=ditto, effort=effort, notes=["No expert is set (archive_expert)."])
    out = ExpertCheck("ok", expert, ditto, effort)
    if effort not in EFFORTS:
        out.state = "refused"
        out.notes.append(f"The effort {effort!r} is none of {', '.join(EFFORTS)}.")
        return out
    provider, name = split(expert)
    if not provider:
        out.state = "refused"
        out.notes.append("The expert is written as provider:model, for example anthropic:claude-opus-5-5.")
        return out
    removed = catalog.removed_message(provider) if hasattr(catalog, "removed_message") else None
    preset = catalog.providers.get(provider) if not removed else None
    if preset is None:
        out.state = "refused"
        out.notes.append(removed or f"The provider {provider!r} is not in the catalogue "
                                    f"({', '.join(sorted(catalog.providers))}).")
        return out
    out.web_search = preset.web_search
    from orchestrator.llm.model_prices import table_price
    out.price = table_price(provider, name)
    if out.price is not None and out.web_search is not None and out.web_search.price_per_1000 is not None:
        out.price.search = out.web_search.price_per_1000 / 1000
    if expert == ditto:
        out.state = "refused"
        out.notes.append("The expert is Ditto's own model; choose another model (another model of the same provider "
                         "is fine).")
        return out
    if not ditto:
        out.state = "warn"
        out.notes.append("Ditto's model is not set up, so it is not known whether the expert is the stronger model: "
                         "you decide.")
        return out
    out.comparison = model_ranking.compare(ranking, ditto, expert, table)
    if out.comparison.state == "refused":
        out.state = "refused"
    elif out.comparison.state == "unknown":
        out.state = "warn"
    out.notes += out.comparison.notes
    return out


def ditto_model(ditto: Any, task: str = "json") -> str:
    """Ditto's provider:model for `task` (the claims of the archive come from its json task); "" when Ditto is not
    set up."""
    try:
        target = ditto._client_for_call().resolve(task)
    except Exception:  # noqa: BLE001 - not set up (no provider, no key): the check says so
        return ""
    return f"{target.provider}:{target.model}"


def check_for(framework: Any, expert: Any = None, effort: Any = None) -> ExpertCheck:
    """The check with the framework's settings (the expert and effort given, else the stored ones), Ditto's model,
    its catalogue and the ranking kept on this computer."""
    from orchestrator.Core import model_ranking
    config = getattr(framework, "config", None)
    get = getattr(config, "get", None)
    expert = expert if expert is not None else (get(SETTING, "") if callable(get) else "")
    effort = effort if effort is not None else (get(EFFORT_SETTING, "") if callable(get) else "")
    ditto = getattr(framework, "get_component", lambda name: None)("ditto_manager")
    catalog = getattr(getattr(ditto, "client", None), "catalog", None)
    if catalog is None:
        from orchestrator.llm.catalog import load_catalog
        catalog = load_catalog()
    ranking = model_ranking.load(model_ranking.state_dir_of(framework))
    return check(expert, ditto_model(ditto) if ditto is not None else "", catalog, ranking, effort)


def set_expert(framework: Any, expert: Any, effort: Any, actor: str) -> ExpertCheck:
    """The one writer of archive_expert and archive_expert_effort, the person's only (`actor` gui or cli): checked
    first (a refused model or effort changes nothing: ValueError with the reasons), then set and config.yml saved.
    `expert` "" clears the expert. Returns the check of what is set."""
    require_person(actor, "Choosing the expert of Ditto's archive")
    expert = str(expert or "").strip()
    effort = str(effort or "").strip().lower()
    result = check_for(framework, expert, effort)
    if expert and not result.usable:
        raise ValueError(" ".join(result.notes) or "This model cannot be the expert.")
    if effort and effort not in EFFORTS:
        raise ValueError(f"The effort {effort!r} is none of {', '.join(EFFORTS)}.")
    config = framework.config
    for key, value in ((SETTING, expert), (EFFORT_SETTING, effort)):
        if config.set(key, value) is False:
            raise ValueError(f"{key} cannot be {value!r}.")
    saver = getattr(config, "save_user_config", None)
    if callable(saver):
        saver()
    return result


__all__ = ["DEFAULT_EFFORT", "EFFORTS", "EFFORT_SETTING", "ExpertCheck", "SETTING", "STATES", "check", "check_for",
           "ditto_model", "set_expert", "split"]
