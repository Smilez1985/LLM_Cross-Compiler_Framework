#!/usr/bin/env python3
"""
A variant of an entry of Ditto's archive (Core/archive_variants.py) as the windows show it: its value, why it differs,
what it applies to and whether it still works, each with the page that says so. Shown by Ditto > Ditto's Archive...
(gui/ditto_archive_window.py) and in the module wizard's question before a value is used (gui/claim_question.py). The
texts are a stranger's: one line each, for a plain-text label.
"""

from typing import Any, List

from orchestrator.gui.plain import one_line
from orchestrator.utils.localization import ui_text


def origin_text(origin: str, taken: str, lang: str) -> str:
    """An origin in the window's language; an issue or a pull request with the state it had when it was read."""
    name = ui_text(f"archive.origin.{origin or 'other'}", lang)
    state, _, day = taken.partition(" ")
    if not (state and day):
        return name
    return ui_text("archive.origin.taken", lang, origin=name, state=ui_text(f"archive.origin.state.{state}", lang),
                   day=day)


def fact_text(fact: Any, lang: str) -> str:
    """What a page says about a variant: its sentence, the page's origin and address."""
    return ui_text("archive.variant.fact", lang, text=one_line(fact.text), address=one_line(fact.address),
                   origin=origin_text(fact.origin, fact.taken, lang))


def about_lines(claim: Any, lang: str) -> List[str]:
    """Why the variant differs, what it applies to and its state, a line each."""
    why = fact_text(claim.reason, lang) if claim.reason is not None else ui_text("archive.variant.no_reason", lang)
    lines = [ui_text("archive.variant.reason", lang, why=why)]
    lines += [ui_text("archive.variant.applies", lang, scope=ui_text(f"archive.variant.scope.{f.scope}", lang),
                      name=one_line(f.words), fact=fact_text(f, lang)) for f in claim.applies_to]
    fact = claim.state_fact
    if fact is not None and fact.words:
        state = ui_text(f"archive.variant.state.{claim.state}.since", lang, version=one_line(fact.words))
    else:
        state = ui_text(f"archive.variant.state.{claim.state}", lang)
    lines.append(ui_text("archive.variant.state", lang, state=state) if fact is None else
                 ui_text("archive.variant.state_fact", lang, state=state, fact=fact_text(fact, lang)))
    return lines


def head_line(claim: Any, lang: str) -> str:
    """The variant's value with its independent sources and whether it is confirmed."""
    who = ui_text(f"archive.who.{claim.confirmed_by or 'person'}", lang)
    status = ui_text("archive.state.confirmed", lang, who=who) if claim.status == "confirmed" \
        else ui_text("archive.state.unconfirmed", lang)
    return ui_text("archive.variant.head", lang, value=one_line(claim.value), sources=claim.independent_sources,
                   status=status)


__all__ = ["about_lines", "fact_text", "head_line", "origin_text"]
