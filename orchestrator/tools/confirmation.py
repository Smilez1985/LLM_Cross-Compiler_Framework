#!/usr/bin/env python3
"""
The text a person sees before confirming a tool call (MCP elicitation, Ditto's GUI dialog and CLI prompt).

In this order (design 6.6): the consequence in plain words, from facts the framework looked up; who asks (an MCP
client's self-reported name, version and transport, and whose permissions apply); the facts the framework checked,
external text labelled as such; then every argument, complete and with invisible characters escaped, priority
fields first, repaired values marked with what the AI wrote and ids followed by their speaking name. A confirmation
can only ever approve exactly the values the tool will run with. A question longer than its channel shows (4,000
characters in an MCP elicitation, 16,000 in the framework's own windows) cannot be confirmed there.

With the facts catalogue (delegation design 4.5, WP4): a question in the framework's own window starts, right after the
consequence, with a short summary in the person's language (person_summary); every question lists the warnings the
framework found after its facts, the situation warnings apart from the security and legal ones only the person
decides.
"""

import json
import unicodedata
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional, TypeGuard

from orchestrator.utils.localization import TRANSLATIONS, current_language, ui_text
from orchestrator.utils.said import Said, in_language

# Shown first in a confirmation, because they decide what a call touches.
PRIORITY_FIELDS = ("model", "dataset_path", "use_gpu", "target", "format", "board", "quantization",
                   "toolkit", "request_id", "approve")
MAX_ELICITATION = 4000   # an MCP form elicitation (what clients show without cutting)
MAX_FRAMEWORK = 16000    # the framework's own windows: Ditto's GUI dialog, the CLI prompt (with a pager)
MAX_DESCRIPTION = MAX_ELICITATION
# The first line for a tool that looks nothing up: what its class of tools does, in plain words.
TIER_CONSEQUENCES = {"read": "ask.tier.read", "local_write": "ask.tier.local_write", "external": "ask.tier.external"}
# The framework's own words of a question that are plain English texts elsewhere (a fact's label, where an external
# text is from): their keys start with these.
KNOWN_WORDS = ("ask.label.", "ask.source.")
MAX_MARKS = 4  # combining marks shown on one letter; a longer stack draws over the lines around it

# Always escaped: control, format, private use, surrogate, unassigned, line and paragraph separators.
_ESCAPED_CATEGORIES = ("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp")
# Default_Ignorable_Code_Point (Unicode DerivedCoreProperties): drawn as nothing, whatever their category.
_IGNORABLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5),
              (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
              (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
              (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


class CallTooLong(ValueError):
    """The arguments cannot be shown completely, so they cannot be confirmed."""


def _hidden(ch: str) -> bool:
    """Invisible in a dialog, or looks like an ordinary space or nothing at all."""
    code = ord(ch)
    category = unicodedata.category(ch)
    return (category in _ESCAPED_CATEGORIES or (category == "Zs" and ch != " ") or code == 0x2800
            or any(low <= code <= high for low, high in _IGNORABLE))


def visible(value: Any) -> str:
    """A value as the user sees it, nothing cut off: hidden characters and long combining-mark stacks become
    \\u escapes (all hex digits of the code point, at least four). A raw hex digit never follows an escape, and
    a literal backslash before 'u', 'U' plus a hex digit or an escape is escaped too, so different values never
    read the same."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    pieces, escaped, marks = [], [], 0
    for ch in text:
        mark = unicodedata.category(ch) in ("Mn", "Me")
        after_escape = bool(escaped) and escaped[-1]
        # A mark stays raw only on a raw letter of this value (not on the label or an escape's last digit).
        if (_hidden(ch) or (mark and (not pieces or after_escape or marks >= MAX_MARKS))
                or (after_escape and ch in _HEX_DIGITS)):
            pieces.append(f"\\u{ord(ch):04x}")
            escaped.append(True)
        else:
            pieces.append(ch)
            escaped.append(False)
        marks = marks + 1 if mark and not escaped[-1] else 0
    # Backwards, so a backslash before an escaped backslash is escaped as well ("C:\Users" stays as it is).
    for i in range(len(text) - 2, -1, -1):
        if text[i] == "\\" and (escaped[i + 1] or text[i + 1] == "u"
                                or (text[i + 1] == "U" and text[i + 2:i + 3] in _HEX_DIGITS)):
            pieces[i], escaped[i] = "\\u005c", True
    return "".join(pieces)


def _plain(text: str, lang: str = "en") -> str:
    """Framework text with an already escaped client label in it (ASCII only) as it is; anything else escaped. In
    another language each value is taken by itself: the framework's own words there are not ASCII only."""
    if lang != "en" and isinstance(text, Said):
        return ui_text(text.key, lang, **{name: _plain(str(value) if not isinstance(value, str) else value, lang)
                                          for name, value in text.values.items()})
    return str(text) if text.isascii() and text.isprintable() else visible(str(text))


class AskedText(str):
    """A question in English, which the answer, its hash and the audit log are bound to, with the same question in the
    other languages of the framework's windows (`shown`: language -> text)."""
    shown: Dict[str, str]


def asked_text(render: Callable[[str], str]) -> AskedText:
    """The question `render(language)` writes, in English and in every other language of the windows. One that is too
    long there is left out, and the window shows the English text."""
    text = AskedText(render("en"))
    text.shown = {}
    for lang in TRANSLATIONS:
        if lang != "en":
            try:
                text.shown[lang] = render(lang)
            except CallTooLong:
                continue
    return text


def shown_in(text: str) -> Dict[str, str]:
    return dict(text.shown) if isinstance(text, AskedText) else {}


def in_window(text: str, lang: Optional[str] = None) -> str:
    """A question in `lang` (None: the windows' language)."""
    return shown_in(text).get(lang or current_language()) or str(text)


@lru_cache(maxsize=1)
def _known_words() -> Dict[str, str]:
    return {text: key for key, text in TRANSLATIONS["en"].items() if key.startswith(KNOWN_WORDS)}


def _word(text: str, lang: str) -> str:
    """A label or a source in `lang`: a sentence by its key, one of the framework's own words by its English text;
    any other text (a setting's name) stays as it is."""
    if isinstance(text, Said) or lang == "en" or text not in _known_words():
        return in_language(text, lang)
    return ui_text(_known_words()[text], lang)


def title_text(name: str, title: str, lang: Optional[str] = None) -> str:
    """The tool's title in `lang` (None: the windows' language); its own English title when there is no other."""
    key = f"ask.tool.{name}"
    return ui_text(key, lang) if TRANSLATIONS["en"].get(key) == title else title


def consequence_line(spec: Any, lang: str = "en") -> str:
    """The question's first line for a tool without looked-up facts: the tool's own `consequence` text, else what
    its class of tools does."""
    own = getattr(spec, "consequence", "") or ""
    name = getattr(spec, "name", "")
    if own:
        key = f"ask.does.{name}"
        return ui_text(key, lang) if TRANSLATIONS["en"].get(key) == own else in_language(own, lang)
    tier = getattr(getattr(spec, "tier", None), "value", "local_write")
    return ui_text(TIER_CONSEQUENCES.get(tier, TIER_CONSEQUENCES["local_write"]), lang,
                   title=title_text(name, spec.title, lang))


def describe_call(spec: Any, arguments: Dict[str, Any], actor: str = "The AI client",
                  marks: Optional[Dict[str, str]] = None, renamed: str = "", *, requester: str = "",
                  facts: Any = None, names: Optional[Dict[str, str]] = None, limit: int = MAX_ELICITATION,
                  person_view: bool = False, lang: str = "en") -> str:
    """The question for one call. For MCP the text is part of the elicitation's identity, so an answer can only
    ever confirm exactly these values. `marks`: values the framework repaired, with what the AI wrote; `renamed`:
    the tool name as the AI wrote it, when it was a spelling variant; `requester`: who asks, for people; `facts`:
    the tool's looked-up CallFacts (consequence and facts); `names`: speaking names of id values (field -> name);
    `limit`: what the channel shows (CallTooLong above it). `person_view`: the text is shown only in the framework's
    own window, so it holds the facts only the person may see and a deletion's full paths; without it (a client's
    form, which an AI may read) those are left out and a deletion is listed by label and size only. `lang`: the
    language of the framework's own words; external text and every argument are the same in each."""
    def t(key: str, **values: Any) -> str:
        return ui_text(f"ask.frame.{key}", lang, **values)

    def shown_text(text: Any) -> str:
        return visible(in_language(text, lang) if isinstance(text, str) else text)
    marks, names = marks or {}, names or {}
    shown = {k: v for k, v in arguments.items() if v is not None}
    order = [k for k in PRIORITY_FIELDS if k in shown] + [k for k in shown if k not in PRIORITY_FIELDS]
    lines = [shown_text(getattr(facts, "consequence", "") or consequence_line(spec, lang))]
    classified = facts is not None and any(getattr(facts, k, None) for k in ("warnings", "numbers", "names"))
    if person_view and classified:
        # The person's short layer (design 4.5) right after the consequence: what happens, how much, and why it needs
        # them; built from the facts' numbers, warnings and speaking names only, never from external text. A tool
        # whose look-up carries none of them (not classified by the facts catalogue) keeps its question as it was.
        other = None if lang == "en" else lang   # the English text keeps its summary in the windows' language
        summary = person_summary(facts, other, title=title_text(getattr(spec, "name", ""),
                                                                getattr(spec, "title", ""), other))
        if summary:
            lines.append(ui_text("summary.title", other))
            lines += [f"  {line}" for line in summary]
    if requester:
        lines.append(t("by", who=_plain(requester, lang)))
    checked = [f for f in (getattr(facts, "facts", ()) or ()) if person_view or not getattr(f, "person_only", False)]
    if checked:
        lines.append(t("checked"))
        for fact in checked:
            label = _word(fact.label, lang)
            if fact.source:
                label = t("source", label=label, source=_word(fact.source, lang))
            lines.append(f"  {visible(label)}: {shown_text(fact.value)}")
    lines += warning_blocks(facts, lang)
    plan = getattr(facts, "deletion", None)
    if plan is not None:
        # an AI's request only moves to the trash (WP7); deleting for good is the person's own step
        lines.append(t("trash" if tuple(plan.mode_offered) == ("trash",) else "deleted"))
        for item in plan.items:
            lines.append(f"  {shown_text(item.speaking_name)}")
            if person_view and item.full_path:
                lines.append(f"    {visible(item.full_path)}")
            if person_view:
                lines.append("    " + t("item", name=visible(item.file_name), size=item.size_bytes,
                                      what=shown_text(item.what)))
            else:
                lines.append("    " + t("item_kind", kind=item.kind, size=item.size_bytes))
    arguments_lines = [f"  {visible(k)}: {visible(shown[k])}"
                       + (t("that_is", name=visible(names[k])) if names.get(k) else "")
                       + (t("repaired", text=visible(marks[k])) if k in marks else "") for k in order]
    if renamed:
        arguments_lines.append(t("renamed", text=visible(renamed)))
    lines.append(t("wants", who=_word(actor, lang), title=title_text(getattr(spec, "name", ""), spec.title, lang)))
    text = "\n".join(lines + (arguments_lines or [t("no_arguments")]))
    if len(text) > (limit if lang == "en" else 2 * limit - 2000):   # a translation is longer; the English text decides
        raise CallTooLong(f"The question for '{spec.title}' is too long to show for a confirmation here "
                          f"({len(text)} characters, at most {limit}); the call was not run.")
    return text


SUMMARY_LINES = 6       # at most this many lines in the short summary
SUMMARY_NAME_CHARS = 80  # a speaking name in the summary is cut here


def _localized(key: str, lang: Optional[str], values: Dict[str, Any]) -> str:
    """The text of `key` filled with `values`, "" when the key is missing or a placeholder has no value."""
    try:
        text = ui_text(key, lang, **values)
    except (KeyError, IndexError, ValueError):
        return ""
    return "" if text == key else text


def warning_blocks(facts: Any, lang: str = "en") -> List[str]:
    """The question's warning blocks (design 4.5), after "Checked by the framework:": the situation warnings an AI with
    a delegation may weigh, then the security and legal warnings only the person decides. English catalogue texts
    filled with numbers, never external text; in another language the person's texts of the same warnings."""
    from orchestrator.tools.facts_catalog import warnings_of
    situation, person = warnings_of(facts)
    names = getattr(facts, "names", {}) or {}
    lines: List[str] = []
    for title, found in (("situation", situation), ("needs_you", person)):
        if found:
            lines.append(ui_text(f"ask.frame.{title}", lang))
            lines += [f"  {visible(w.ai_text() if lang == 'en' else w.person_text(lang, names))}" for w in found]
    return lines


def person_summary(facts: Any, lang: Optional[str] = None, *, title: str = "", who: str = "", delegation: str = "",
                   recommendation: str = "") -> List[str]:
    """The short summary of a question for the person (design 4.5, "PersonSummary"): 3 to 6 lines in their language,
    built only from the facts' numbers, warnings, scope and speaking names and the catalogue's texts, never from
    external text (a model card, a log line, an AI's words; an AI's recommendation is passed in and marked as its own
    words). The lines: what happens (with speaking names); how much it downloads, how much disk it needs and how long
    it takes; "Needs your decision because: ..." with every security or legal warning; the situation warnings to weigh;
    a safer option; and who may decide (`who` and `delegation`: the AI and the person's delegation that covers the
    call; `recommendation`: the AI's ask_person note)."""
    from orchestrator.tools.facts_catalog import WARNINGS, warnings_of
    if facts is None:
        return []
    numbers = dict(getattr(facts, "numbers", {}) or {})
    names = {k: visible(str(v))[:SUMMARY_NAME_CHARS] for k, v in (getattr(facts, "names", {}) or {}).items()}
    values = {**{k: v for k, v in numbers.items()}, **names}
    tool = str(getattr(facts, "tool", "") or "")
    lines: List[str] = []
    what = _localized(f"summary.what.{tool}", lang, values) if tool else ""
    lines.append(what or _localized("summary.what", lang, {"title": visible(title or tool or "?")}))
    amounts = []

    def whole(value: Any) -> TypeGuard[int]:
        return isinstance(value, int) and not isinstance(value, bool)

    # what is still to download: the commit's bytes less what is staged for it already
    rest = numbers.get("download_bytes")
    if whole(rest) and whole(numbers.get("cached_bytes")):
        rest = max(0, rest - numbers["cached_bytes"])
    for key, value in (("summary.download", rest), ("summary.disk", numbers.get("needed_bytes"))):
        if whole(value) and value > 0:
            amounts.append(_localized(key, lang, {"gb": round(value / 1000 ** 3, 1)}))
    minutes = numbers.get("est_minutes")
    if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0:
        amounts.append(_localized("summary.minutes", lang, {"minutes": minutes}))
    if any(amounts):
        lines.append(" ".join(a for a in amounts if a))
    situation, person = warnings_of(facts)

    def short(w) -> str:
        return visible(w.person_text(lang, names))

    if person:
        lines.append(_localized("summary.needs_you", lang, {"reasons": " ".join(short(w) for w in person)}))
    if situation:
        lines.append(_localized("summary.situation", lang, {"items": " ".join(short(w) for w in situation)}))
    safer = next((WARNINGS[w.code].safer for w in person + situation
                  if w.code in WARNINGS and WARNINGS[w.code].safer), "")
    if safer:
        option = _localized(safer, lang, {})
        if option:
            lines.append(_localized("summary.safer", lang, {"option": option}))
    if person:
        decide = _localized("summary.only_you", lang, {})
    elif who and delegation:
        decide = _localized("summary.delegated", lang, {"who": visible(who), "label": visible(delegation)})
    elif who and recommendation:
        decide = _localized("summary.recommends", lang, {"who": visible(who), "note": visible(recommendation)[:500]})
    else:
        decide = _localized("summary.you_decide", lang, {})
    lines = [line for line in lines if line]
    if len(lines) >= SUMMARY_LINES:
        lines = lines[:SUMMARY_LINES - 1]
    return lines + ([decide] if decide else [])


PersonSummary = person_summary  # the design's name (4.5)


def argument_lines(text: str) -> list:
    """The argument lines of a question (after the line that ends with 'with:'), for checks and tests."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.endswith(" with:") and " wants to run '" in line:
            return lines[i + 1:]
    return []
