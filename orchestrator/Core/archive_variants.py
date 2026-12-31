#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 3, step 3b: the variants of an entry (DESIGN, Ditto, the row "Ditto's archive keeps the
origin of every source"; decision round 138).

A value that differs from the entry's is a variant (`schemas/archive.CompetingClaim`), never a mistake by default: every
deviation has a reason. Beside its value, sentence, evidence and sources a variant holds

- `reason`: why it differs, None until Ditto found it ("reason unknown"),
- `applies_to`: what it holds for (a board, a chip, a kernel, a distribution, a version, something else), at most
  APPLIES_MAX,
- `state`: `works`, `broken` or `unknown`, never guessed from age, with the version the source names,
- `differences`: for a variant that comes from a fork, how the fork differs from its upstream (Core/upstream_forks.py),
  set by the framework and offered by nobody.

Each of them is a fact of a page (`VariantFact`): a sentence, the words it rests on, the quote that holds these words
and the page's address. `Core/archive_claims.check_fact` checks an offered fact against the stored page, `check_offer`
here checks what may be stored (the archive checks it again, whoever offers it), and `described` puts it on its variant:

- a new reason takes the place of the old one, but the reason of a variant the person confirmed stays;
- one more "applies to" joins; the same words for the same scope are the same fact;
- a newer state takes the place of the old one, whoever confirmed the variant: a variant that worked can break.

A build of the framework says it too (`built`, step 3e): a hardware module whose board package was built with the
changes of a variant's fork, brought to llmcf's llama.cpp (Core/fork_port.py), makes the variant `works` with that
version. Its fact has the build's label for a page and no quote; the sentence is always this module's own.

`settle` is Ditto's own confirmation of the variants: only beside the manufacturer's value (without it nobody can say
which value deviates), only for a variant no source of the manufacturer states, with the sources the level needs. The
person confirms, takes back and removes a variant at will.

`fits` says whether a variant holds for the hardware of a probe or for a named board: Ditto as the pilot names such a
variant before it uses the entry's value (Core/format_proposal.py).
"""

import re
from dataclasses import dataclass
from typing import Any, Callable, List, Mapping, Optional, Set, Tuple

from orchestrator.Core import upstream_forks
from orchestrator.Core.archive_origins import origin_words
from orchestrator.schemas.archive import (APPLIES_MAX, FACT_TEXT_MAX, FACT_WORDS_MAX, KEY_PATTERN, QUOTE_MAX,
                                          QUOTE_MIN, ArchiveEntry, CompetingClaim, VariantFact, VariantScope,
                                          checked_evidence, comparable_text, is_build, normalize_value, valid_evidence)

ABOUT = ("reason", "applies_to", "state")      # what a fact says about a variant
STATES = ("works", "broken")                   # what a source can say; "unknown" is the absence of a source
SCOPES = ("board", "chip", "kernel", "distribution", "version", "other")
_DIGIT = re.compile(r"\d")


@dataclass
class FactOffer:
    """What Ditto found out about a variant (the value `value` of `key`), from one page."""
    key: str
    value_type: str
    value: str
    about: str            # one of ABOUT
    text: str             # one plain sentence that states the fact
    words: str            # the words of the quote it rests on: the reason, the board, the version ("" for "works")
    quote: str
    address: str
    scope: str = ""       # applies_to: one of SCOPES
    state: str = ""       # state: one of STATES


def words_in_quote(words: str, quote: str) -> bool:
    """Whether `words` stand in `quote` as whole words, compared as the archive compares (white space, case)."""
    needle = comparable_text(words)
    return bool(needle) and re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", comparable_text(quote)) is not None


def built(port: Mapping[str, Any], module: str, build_id: str) -> FactOffer:
    """What a finished build of the hardware module `module` says about the variant whose changes it was built with
    (`port`: module_test.built_ports)."""
    version = str(port.get("version") or "")
    text = (f"The hardware module {module} was built with these changes, brought to llama.cpp {version}; the build "
            "says nothing about how they run on the board.")
    return FactOffer(str(port.get("key") or ""), str(port.get("value_type") or ""), str(port.get("value") or ""),
                     "state", text, version, "", f"build:{build_id}", state="works")


def rule_broken(offer: FactOffer) -> str:
    """Why the fact's words cannot rest on its quote ("" when they can)."""
    if offer.about not in ABOUT:
        return "a fact is about the reason, what the variant applies to, or its state"
    if offer.about == "applies_to" and offer.scope not in SCOPES:
        return f"what a variant applies to is one of {', '.join(SCOPES)}"
    if offer.about == "state":
        if offer.state not in STATES:
            return "the state is works or broken"
        if offer.state == "broken" and not offer.words:
            return "the state 'broken' names the version since which it is broken, as the quote writes it"
        if offer.words and not _DIGIT.search(offer.words):
            return "the version of a state has a number"
    elif not offer.words:
        return "the words of the quote that say it are missing"
    if offer.words and not is_build(offer.address) and not words_in_quote(offer.words, offer.quote):
        return "the words are not in the quote"
    return ""


def check_offer(offer: FactOffer, private: Callable[[str], str], scrub: Callable[[str], str]) -> Tuple[
        Optional[FactOffer], str]:
    """(the fact to store, its texts on one line, "") or (None, why it cannot be). `private` says why a text holds
    something private ("" when it does not), `scrub` cleans a text for an AI: one it would change is refused."""
    if not re.match(KEY_PATTERN, str(offer.key or "")):
        return None, "the key is not kind:subject/property"
    value = normalize_value(offer.value_type, offer.value)
    if not value:
        return None, "the variant's value is not a value of its type"
    text, words, quote = (" ".join(str(t or "").split()) for t in (offer.text, offer.words, offer.quote))
    if not text or len(text) > FACT_TEXT_MAX:
        return None, "the sentence is empty or too long"
    if len(words) > FACT_WORDS_MAX:
        return None, "the words are too long"
    if is_build(offer.address):
        if quote or (offer.about, offer.state) != ("state", "works") or not words:
            return None, "a build only says that a variant works with a version"
    elif not QUOTE_MIN <= len(quote) <= QUOTE_MAX:
        return None, f"the quote must be {QUOTE_MIN} to {QUOTE_MAX} characters"
    elif not (valid_evidence(offer.address) and offer.address.startswith("https://")):
        return None, "the page must be a public https address"
    for part in (text, words, quote):
        if part and scrub(part).strip() != part:
            return None, "the sentence or the quote needed cleaning"
        reason = private(part)
        if reason:
            return None, reason
    ready = FactOffer(offer.key, offer.value_type, value, str(offer.about or ""), text, words, quote, offer.address,
                      str(offer.scope or ""), str(offer.state or ""))
    broken = rule_broken(ready)
    return (None, broken) if broken else (ready, "")


def index_of(entry: ArchiveEntry, value: str, value_type: str = "") -> int:
    """The place of the entry's variant with this value (as stored, or as a source writes it), -1 for none."""
    for i, claim in enumerate(entry.competing):
        if value_type and claim.value_type != value_type:
            continue
        if claim.value == value or normalize_value(claim.value_type, value) == claim.value:
            return i
    return -1


def replaced(entry: ArchiveEntry, index: int, claim: Optional[CompetingClaim]) -> ArchiveEntry:
    """`entry` with `claim` in the place of its variant `index`, or without that variant (None)."""
    claims = list(entry.competing)
    claims[index:index + 1] = [] if claim is None else [claim]
    return entry.model_copy(update={"competing": claims})


def described(claim: CompetingClaim, offer: FactOffer) -> Tuple[CompetingClaim, str]:
    """(the variant with the checked fact, "") or (the variant as it was, why the fact has no place)."""
    parts = {"text": offer.text, "words": offer.words, "quote": offer.quote, "address": offer.address}
    if offer.about == "reason":
        if claim.reason is not None and claim.confirmed_by == "person":
            return claim, "the person confirmed this variant with its reason, which stays"
        return claim.model_copy(update={"reason": VariantFact(**parts)}), ""
    if offer.about == "state":
        return claim.model_copy(update={"state": offer.state, "state_fact": VariantFact(**parts)}), ""
    fact = VariantScope.model_validate({**parts, "scope": offer.scope})
    same = [f for f in claim.applies_to
            if f.scope == fact.scope and comparable_text(f.words) == comparable_text(fact.words)]
    if same and not same[0].unchecked:
        return claim, ""
    kept = [f for f in claim.applies_to if f not in same]
    if len(kept) >= APPLIES_MAX:   # a fact another computer's file brought makes room for one found here
        spare = next((f for f in reversed(kept) if f.unchecked), None)
        if spare is None:
            return claim, f"a variant keeps at most {APPLIES_MAX} facts about what it applies to"
        kept.remove(spare)
    return claim.model_copy(update={"applies_to": [*kept, fact]}), ""


def settle(entry: ArchiveEntry, needed: int, from_manufacturer: Callable[[List[str], str], bool]) -> ArchiveEntry:
    """`entry` with Ditto's own confirmation of its variants worked out again (module text); the person's stays.
    Only evidence this computer found itself counts (schemas/archive.checked_evidence)."""
    standard = from_manufacturer(checked_evidence(entry), entry.key)
    claims = []
    for claim in entry.competing:
        if claim.confirmed_by != "person":
            enough = (standard and claim.independent_sources >= needed
                      and not from_manufacturer(checked_evidence(claim), entry.key))
            claim = claim.model_copy(update={"status": "confirmed" if enough else "unconfirmed",
                                             "confirmed_by": "ditto" if enough else None})
        claims.append(claim)
    return entry.model_copy(update={"competing": claims})


def kept_beside(claims: List[CompetingClaim], value_type: Any, value: Any) -> List[CompetingClaim]:
    """The variants that stay when the key gets the value `value`: all but the one that says the same."""
    return [c for c in claims if not (c.value_type == value_type and c.value == value)]


# What of a probe (the KEY=VALUE names of the hardware probe) tells about a scope. A program's version or another case
# is told by none: such a fact is shown and never decides.
SCOPE_KEYS = {
    "board": ("BOARD_MODEL", "BOARD"),
    "chip": ("SOC_VENDOR", "SOC_MODEL", "CPU_MODEL", "NPU_VENDOR", "NPU_MODEL", "HAILO_ARCH"),
    "kernel": ("KERNEL",),
    "distribution": ("OS_ID", "OS_VERSION_ID", "OS_VERSION_CODENAME", "OS_PRETTY_NAME"),
}
_NAMED = ("board", "chip")        # what the name of a board (with its SoC), typed by the person, tells about
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*")
_GENERIC = frozenset(("the", "a", "with", "and", "on", "for", "board", "chip", "soc", "npu", "cpu", "processor",
                      "kernel", "linux", "gnu", "distribution", "version", "release"))


def _tokens(text: object) -> Set[str]:
    return set(_TOKEN.findall(str(text or "").lower()))


def _names(words: str, known: Set[str], versions: bool) -> bool:
    """Whether every word of a fact that tells something is among `known`; with `versions` a shorter version stands for
    the longer ones it begins ("6.12" for "6.12.4", never "6.1")."""
    wanted = _tokens(words) - _GENERIC
    return bool(wanted) and all(
        w in known or (versions and w[0].isdigit() and any(k.startswith(f"{w}.") for k in known)) for w in wanted)


def fits(claim: CompetingClaim, probe: Mapping[str, str], board: str = "") -> bool:
    """Whether the variant applies to the hardware of `probe` (its keys and values) or to the named `board`: at least
    one of its facts names something of it, and no kind of thing the probe tells is named differently (a variant for
    this board with another kernel does not fit)."""
    found = False
    for scope, keys in SCOPE_KEYS.items():
        facts = [f for f in claim.applies_to if f.scope == scope]
        if not facts:
            continue
        told = set().union(*(_tokens(probe.get(k)) for k in keys))
        known = told | (_tokens(board) if scope in _NAMED else set())
        if any(_names(f.words, known, scope in ("kernel", "distribution")) for f in facts):
            found = True
        elif told:
            return False
    return found


def as_written(claim: CompetingClaim) -> str:
    """The variant's value as its sentence writes it (the archive compares and keeps it in lower case), else as kept."""
    pattern = r"\s+".join(re.escape(w) for w in claim.value.split())
    found = re.search(rf"(?<!\w){pattern}(?!\w)", claim.text, re.IGNORECASE)
    return " ".join(found.group(0).split()) if found else claim.value


def fact_line(fact: VariantFact) -> str:
    """A fact as a line: its sentence, its origin and its page."""
    return f"{fact.text} ({origin_words(fact.origin, fact.taken, fact.unchecked)}: {fact.address})"


def state_word(claim: CompetingClaim) -> str:
    """The state as a line begins: "works", "broken since b4567" or "unknown"."""
    words = claim.state_fact.words if claim.state_fact is not None else ""
    if claim.state == "broken" and words:
        return f"broken since {words}"
    return f"works with {words}" if claim.state == "works" and words else claim.state


def lines(claim: CompetingClaim) -> List[str]:
    """What is known about a variant beside its value and sources, in English (the CLI, the Markdown export, the
    expert's prompt): why it differs, what it applies to, its state and, for a fork, its differences."""
    out = [f"Why it differs: {fact_line(claim.reason) if claim.reason is not None else 'reason unknown'}"]
    out += [f"Applies to {f.scope}: {f.words}: {fact_line(f)}" for f in claim.applies_to]
    out.append(f"State: {state_word(claim)}" + (f": {fact_line(claim.state_fact)}" if claim.state_fact else ""))
    return out + (upstream_forks.lines(claim.differences) if claim.differences is not None else [])


__all__ = ["ABOUT", "FactOffer", "SCOPES", "SCOPE_KEYS", "STATES", "as_written", "built", "check_offer", "described",
           "fact_line", "fits", "index_of", "kept_beside", "lines", "replaced", "rule_broken", "settle", "state_word",
           "words_in_quote"]
