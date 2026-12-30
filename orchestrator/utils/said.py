#!/usr/bin/env python3
"""
A sentence the core says, in English for the command line, the log and JSON, that a window can show in its own language
(DESIGN, decision round 169). `say(key, **values)` gives the English text of `key` (the l10n modules, utils/
localization) as a `Said`: a str that remembers its key and values, which may be sentences themselves. `in_language`
gives the same sentence in another language; a plain str, a server's own message for example, stays as it is. `pack` and
`unpack` keep one in a JSON file by its key, so a kept state can be shown in either language too. The language tables
are read with the first sentence made, never by importing this module: a size or a plan needs none of them.
"""

from typing import Any, Dict, Iterable, List, Mapping, Optional

from orchestrator.utils.helpers import redact_secrets


class Said(str):
    """The English sentence with the key and the values it was made of."""
    key: str
    values: Dict[str, Any]


def say(key: str, **values: Any) -> Said:
    from orchestrator.utils.localization import ui_text
    said = Said(ui_text(key, "en", **values))
    said.key, said.values = key, values
    return said


class Number(str):
    """A number written the English way ("1.5") that German shows with its comma: "1.875" would read as 1875 there."""


class InBoth(str):
    """A name a window gives as text in English and German (a form's field), without a key of its own."""
    german: str


def in_both(english: str, german: str) -> InBoth:
    name = InBoth(english)
    name.german = german or english
    return name


def joined(parts: Iterable[str], by: str = "") -> str:
    """Several sentences one after another as one, which keeps the keys of each ("" for none); `by`: "" (a space
    between them), "comma", "semicolon" or "line"."""
    key = f"said.joined_{by}" if by else "said.joined"
    kept = [part for part in parts if part]
    if not kept:
        return ""

    def fold(some: List[str]) -> str:   # halves, so that a list of thousands is only a few levels deep
        if len(some) == 1:
            return some[0]
        middle = (len(some) + 1) // 2
        return say(key, first=fold(some[:middle]), more=fold(some[middle:]))
    return fold(kept)


def parts_of(text: str) -> List[str]:
    """The sentences joined(..., by="semicolon") put together, each still a Said."""
    if isinstance(text, Said) and text.key == "said.joined_semicolon":
        return parts_of(text.values["first"]) + parts_of(text.values["more"])
    return [text] if isinstance(text, Said) else str(text).split("; ")


def either(names: Iterable[str]) -> str:
    """"a", "a or b", "a, b or c"."""
    known = list(names)
    return say("said.either", first=", ".join(known[:-1]), last=known[-1]) if len(known) > 1 else "".join(known)


def checked(error: Mapping[str, Any]) -> str:
    """Why a value failed its schema, from one entry of a pydantic ValidationError's errors(): the sentence a validator
    of the framework raised, or pydantic's own one for a plain rule (a length, a pattern, a choice); any other text of
    pydantic stays as it is."""
    context = dict(error.get("ctx") or {})
    raised = context.get("error")
    if isinstance(raised, BaseException):
        return said_of(raised)
    text = str(error.get("msg") or "invalid").removeprefix("Value error, ")
    from orchestrator.utils.localization import TRANSLATIONS, placeholders
    kind = str(error.get("type") or "")
    for key in (f"said.check.{kind}", f"said.check.{kind}_one"):
        if key not in TRANSLATIONS["en"]:
            continue
        names = {field.partition("!")[0] for field in placeholders(TRANSLATIONS["en"][key])}
        values = {name: context.get(name) for name in names}
        if "expected" in values:
            first, more, last = str(values["expected"]).rpartition(" or ")
            values["expected"] = say("said.either", first=first, last=last) if more else last
        said = say(key, **values)
        if said == text:   # exactly what pydantic says, so the English stays its own
            return said
    return text


def bullets(parts: Iterable[str]) -> str:
    """Several sentences as a list, each on a line of its own after "- "."""
    return joined([say("said.bullet", text=part) for part in parts], by="line")


def in_language(text: Any, lang: Optional[str]) -> str:
    """`text` in `lang` (None: the UI language) when it is a Said, else as it is (a Number with the language's decimal
    sign)."""
    from orchestrator.utils.localization import current_language, ui_text
    if isinstance(text, Number):
        return text.replace(".", ",") if (lang or current_language()) == "de" else str(text)
    if isinstance(text, InBoth):
        return text.german if (lang or current_language()) == "de" else str(text)
    if not isinstance(text, Said):
        return str(text)
    return ui_text(text.key, lang, **{name: in_language(value, lang) for name, value in text.values.items()})


def said_of(error: BaseException) -> str:
    """An exception's message, still a Said when it was raised with one (str(error) would forget the key)."""
    first = error.args[0] if error.args else None
    return first if isinstance(first, Said) else str(error)


def catalog_said(text: Any) -> str:
    """A name or note of configs/llm_providers.yml, found by its English text, as a sentence for either language; any
    other text, for example of the person's own llm_providers.yml, stays as it is."""
    if isinstance(text, Said) or not text:
        return text or ""
    from orchestrator.utils.l10n_signin import TEXTS
    key = next((k for k, english in TEXTS["en"].items() if k.startswith("signin.catalog.") and english == text), None)
    return say(key) if key else str(text)


def redacted(text: Any) -> str:
    """`text` without anything that looks like a secret; a Said with nothing to redact stays one."""
    clean = redact_secrets(str(text or ""))
    return text if isinstance(text, Said) and clean == str(text) else clean


def pack(text: str) -> Any:
    if isinstance(text, Number):   # a window in German writes its comma again
        return {"number": str(text)}
    if isinstance(text, InBoth):
        return {"en": str(text), "de": text.german}
    if not isinstance(text, Said):
        return str(text)
    return {"say": text.key, "with": {name: pack(value) if isinstance(value, str) else str(value)
                                      for name, value in text.values.items()}}


def unpack(value: Any) -> str:
    """What pack() kept; "" for anything else, for example a key or values this version's texts do
    not know."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("number"), str):
        return Number(value["number"])
    if isinstance(value, dict) and isinstance(value.get("en"), str) and isinstance(value.get("de"), str):
        return in_both(value["en"], value["de"])
    if not isinstance(value, dict) or not isinstance(value.get("say"), str):
        return ""
    key, kept = value["say"], value.get("with")
    values = {str(name): unpack(item) for name, item in kept.items()} if isinstance(kept, dict) else {}
    from orchestrator.utils.localization import placeholders, ui_text
    english = ui_text(key, "en")
    wanted = {p for p in placeholders(english) if not (p.startswith("path!:") and p != "path!:")}   # {path:<object>}
    if english == key or wanted != placeholders("".join(f"{{{name}}}" for name in values)):
        return ""
    return say(key, **values)


__all__ = ["Number", "Said", "bullets", "catalog_said", "checked", "either", "in_both", "in_language", "joined", "pack",
           "parts_of", "redacted", "said_of", "say", "unpack"]
