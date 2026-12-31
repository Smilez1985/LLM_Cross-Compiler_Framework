#!/usr/bin/env python3
"""
A variant of an entry of Ditto's archive (Core/archive_variants.py) as the windows show it: its value, why it differs,
what it applies to and whether it still works, each with the page that says so, and for a variant that comes from a fork
how the fork differs from its upstream (also in Ditto > Upstream Issues...). Shown by Ditto > Ditto's Archive...
(gui/ditto_archive_window.py) and in the module wizard's question before a value is used (gui/claim_question.py). The
texts are a stranger's: one line each, for a plain-text label.
"""

from typing import Any, List

from orchestrator.gui.plain import one_line
from orchestrator.schemas.archive import foreign_file
from orchestrator.utils.localization import ui_text


def origin_text(origin: str, taken: str, lang: str, unchecked: str = "") -> str:
    """An origin in the window's language; an issue or a pull request with the state it had when it was read, and
    evidence another computer's file brought as unchecked, with that file (`unchecked`)."""
    name = ui_text(f"archive.origin.{origin or 'other'}", lang)
    state, _, day = taken.partition(" ")
    if state and day:
        name = ui_text("archive.origin.taken", lang, origin=name, day=day,
                       state=ui_text(f"archive.origin.state.{state}", lang))
    return ui_text("archive.origin.unchecked", lang, origin=name, file=unchecked) if unchecked else name


def evidence_line(holder: Any, item: str, lang: str) -> str:
    """One evidence item of an entry or a variant with its origin: "manufacturer: https://..."."""
    origin, unchecked = holder.origins.get(item), holder.unchecked.get(item, "")
    if not origin and not unchecked:
        return one_line(item)
    return f"{origin_text(origin or '', holder.states.get(item, ''), lang, unchecked)}: {one_line(item)}"


def foreign_lines(holder: Any, lang: str) -> List[str]:
    """The line that says that an entry or a variant rests on another computer's file alone, none when it does not."""
    file = foreign_file(holder)
    return [ui_text("archive.foreign", lang, file=file)] if file else []


def fact_text(fact: Any, lang: str) -> str:
    """What a page says about a variant: its sentence, the page's origin and address."""
    return ui_text("archive.variant.fact", lang, text=one_line(fact.text), address=one_line(fact.address),
                   origin=origin_text(fact.origin, fact.taken, lang, fact.unchecked))


def difference_lines(d: Any, lang: str) -> List[str]:
    """How a fork differs from its upstream (schemas/archive.ForkDifferences), a line each."""
    def named(key: str, items: List[str], total: int) -> str:
        shown = "; ".join(one_line(i) for i in items)
        more = ui_text("archive.fork.more", lang, count=total - len(items)) if total > len(items) else ""
        return ui_text(key, lang, count=total, items=shown) + more
    made = one_line(d.base)[:12] + (f", {one_line(d.tag)}" if d.tag else "")
    lines = [ui_text("archive.fork.head", lang, fork=one_line(d.repository), branch=one_line(d.branch),
                     upstream=one_line(d.upstream), day=d.read, address=one_line(d.address)),
             ui_text("archive.fork.base", lang, commit=made, day=d.base_day or "?", ahead=d.ahead, behind=d.behind)]
    if d.pin and d.pin_distance is not None:
        key = "older" if d.pin_distance > 0 else "newer" if d.pin_distance < 0 else "same"
        lines.append(ui_text(f"archive.fork.{key}", lang, version=one_line(d.pin), count=abs(d.pin_distance)))
    if d.files:
        lines.append(named("archive.fork.files.least" if d.files_cut else "archive.fork.files", d.files,
                           d.files_total))
    if d.commits:
        lines.append(named("archive.fork.commits", d.commits, d.ahead))
    return lines


def about_lines(claim: Any, lang: str) -> List[str]:
    """Why the variant differs, what it applies to, its state and, for a fork, its differences, a line each."""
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
    return lines + (difference_lines(claim.differences, lang) if claim.differences is not None else [])


def head_line(claim: Any, lang: str) -> str:
    """The variant's value with its independent sources and whether it is confirmed."""
    who = ui_text(f"archive.who.{claim.confirmed_by or 'person'}", lang)
    status = ui_text("archive.state.confirmed", lang, who=who) if claim.status == "confirmed" \
        else ui_text("archive.state.unconfirmed", lang)
    return ui_text("archive.variant.head", lang, value=one_line(claim.value), sources=claim.independent_sources,
                   status=status)


__all__ = ["about_lines", "difference_lines", "evidence_line", "fact_text", "foreign_lines", "head_line", "origin_text"]
