#!/usr/bin/env python3
"""
A sentence the core says, in English for the command line, the log and JSON, that a window can show in its own language
(DESIGN, decision round 169). `say(key, **values)` gives the English text of `key` (the l10n modules, utils/
localization) as a `Said`: a str that remembers its key and values, which may be sentences themselves. `in_language`
gives the same sentence in another language; a plain str, a server's own message for example, stays as it is. `pack` and
`unpack` keep one in a JSON file by its key, so a kept state can be shown in either language too. The language tables
are read with the first sentence made, never by importing this module: a size or a plan needs none of them.
"""

from typing import Any, Dict, Iterable, Optional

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


def joined(parts: Iterable[str], by: str = "") -> str:
    """Several sentences one after another as one, which keeps the keys of each ("" for none); `by`: "" (a space
    between them), "comma" or "semicolon"."""
    key = f"said.joined_{by}" if by else "said.joined"
    kept = [part for part in parts if part]
    if not kept:
        return ""
    text = kept[0]
    for part in kept[1:]:
        text = say(key, first=text, more=part)
    return text


def in_language(text: Any, lang: Optional[str]) -> str:
    """`text` in `lang` (None: the UI language) when it is a Said, else as it is (a Number with the language's decimal
    sign)."""
    from orchestrator.utils.localization import current_language, ui_text
    if isinstance(text, Number):
        return text.replace(".", ",") if (lang or current_language()) == "de" else str(text)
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
    if not isinstance(text, Said):
        return str(text)
    return {"say": text.key, "with": {name: pack(value) if isinstance(value, str) else str(value)
                                      for name, value in text.values.items()}}


def unpack(value: Any) -> str:
    """What pack() kept; "" for anything else, for example a key or values this version's texts do
    not know."""
    if isinstance(value, str):
        return value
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


__all__ = ["Number", "Said", "catalog_said", "in_language", "joined", "pack", "redacted", "said_of", "say", "unpack"]
