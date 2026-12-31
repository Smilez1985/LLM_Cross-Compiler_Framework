#!/usr/bin/env python3
"""
Ditto's archive: the shapes (DESIGN, Ditto, the archive's rows; maintainer's decisions of 2026-11-13).

An archive entry is one plain sentence about llmcf or about building, with the ground it rests on and the evidence for
it. It enters the archive only with one of three grounds:

- ``sources``: several independent sources (different registrable domains) say the same;
- ``vendor``: the website of the hardware's manufacturer (a domain `configs/archive_sources.yml` lists for a vendor);
- ``tested``: it worked in a real test or build (a green-tested artifact build).

The person confirms an entry whenever they choose. Ditto confirms one only when enough independent sources say the
same: the archive's security level (the person's setting `ditto_archive_security`) decides how many (low 3, mid 5,
high 7). Only the shapes and the numbers live here; the rules that use them are in `Core/ditto_archive.py`.
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Literal, Optional, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# What an entry rests on: two independent sources, the manufacturer's own page, or a build or test of the framework
Ground = Literal["sources", "vendor", "tested"]
GROUNDS = get_args(Ground)
STATUSES = ("unconfirmed", "confirmed")
CONFIRMERS = ("person", "ditto")
KINDS = ("entry", "copy")          # a copy is a person-confirmed text a newer entry replaced (kept, with Undo)

SETTING = "ditto_archive_security"
LEVELS = ("low", "mid", "high")
DEFAULT_LEVEL = "mid"
# How many independent sources Ditto needs to confirm an entry by itself, by level (decided 2026-11-13).
LEVEL_SOURCES = {"low": 3, "mid": 5, "high": 7}

ARCHIVE_ALIAS = "ditto_archive"    # the collection's alias in the knowledge base's storage

TEXT_MAX = 600                     # a manufacturer's page names up to about twenty chips of one vendor
EVIDENCE_MAX = 20                  # evidence items kept per entry
EVIDENCE_LENGTH = 500

# kind:subject/property, for example target:rk3588/npu_tops or build:Rockchip/rk3588-gguf-Q4_K_M/works
KEY_PATTERN = r"^[a-z][a-z0-9_-]{0,31}:[A-Za-z0-9][A-Za-z0-9._-]{0,63}/[A-Za-z0-9][A-Za-z0-9_./-]{0,95}$"
_KEY = re.compile(KEY_PATTERN)
# Evidence: a public https address, or the label of the build or test an entry rests on (never a local path).
_LABEL = re.compile(r"^(?:build|test):[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_ADDRESS = re.compile(r"^https://[A-Za-z0-9.-]{1,253}(?::\d{1,5})?(?:/[^\s<>\"'`\\]*)?$")


# A claim's value (phase 2, part 1): the same statement from several sources is found by its key and its normalized
# value, whatever the wording of the sentence. The type says how a value is normalized.
ValueType = Literal["text", "number", "version", "flag"]
VALUE_TYPES = get_args(ValueType)
VALUE_MAX = 200
_CODE = re.compile(r"(```.*?```|`[^`\n]*`)", re.DOTALL)
_SPACES = re.compile(r"\s+")
_NUMBER = re.compile(r"^([-+]?)(\d{1,30})(?:[.](\d{1,30}))?\s*([A-Za-z%][A-Za-z0-9%/]{0,15})?$")
_VERSION = re.compile(r"^[vV]?(\d{1,9}(?:\.\d{1,9}){0,5})$")
_FLAGS = {"true": "true", "yes": "true", "on": "true", "1": "true",
          "false": "false", "no": "false", "off": "false", "0": "false"}


def comparable_text(text: object) -> str:
    """`text` as it is compared: white space collapsed and the letters' case ignored, except inside code (a fenced
    ``` block or an inline `span`), which is kept exactly, since a command or a flag differs by its case."""
    out = []
    for part in _CODE.split(str(text or "")):
        if not part:
            continue
        out.append(part if part.startswith("`") else _SPACES.sub(" ", part).casefold())
    return "".join(out).strip()


def normalize_value(value_type: object, raw: object) -> Optional[str]:
    """The normalized value of a claim, or None when `raw` is not a value of `value_type`:
    - text: comparable_text (case ignored outside code);
    - number: a decimal without needless zeros and an optional unit in lower case ("6.0 TOPS" and "6 tops" -> "6 tops");
    - version: dotted numbers without a leading v and without leading zeros ("v1.09.5" -> "1.9.5"; 1.9 is not 1.9.0);
    - flag: true or false (yes/no, on/off, 1/0 as well)."""
    text = str(raw if raw is not None else "").strip()
    if not text or len(text) > VALUE_MAX:
        return None
    if value_type == "text":
        return comparable_text(text) or None
    if value_type == "number":
        found = _NUMBER.match(text)
        if not found:
            return None
        sign, whole, fraction, unit = found.groups()
        try:
            number = Decimal(f"{sign}{whole}.{fraction or '0'}")
        except InvalidOperation:
            return None
        plain = format(number.normalize(), "f")
        plain = "0" if Decimal(plain) == 0 else plain
        return f"{plain} {unit.casefold()}" if unit else plain
    if value_type == "version":
        found = _VERSION.match(text)
        return ".".join(str(int(p)) for p in found.group(1).split(".")) if found else None
    if value_type == "flag":
        return _FLAGS.get(text.casefold())
    return None


def normalize_level(level: object) -> str:
    """The level of a setting value: low, mid or high; anything else is the default."""
    word = str(level or "").strip().lower()
    return word if word in LEVELS else DEFAULT_LEVEL


def confirm_needed(level: object) -> int:
    """How many independent sources Ditto needs to confirm an entry at `level` (3, 5 or 7)."""
    return LEVEL_SOURCES[normalize_level(level)]


def valid_key(key: object) -> bool:
    return isinstance(key, str) and bool(_KEY.match(key))


def is_build(item: object) -> bool:
    """Whether an evidence item is the label of a build of the framework."""
    return isinstance(item, str) and item.startswith("build:") and _LABEL.match(item) is not None


def valid_evidence(item: object) -> bool:
    """A public https address (at most EVIDENCE_LENGTH characters) or a build or test label."""
    return isinstance(item, str) and len(item) <= EVIDENCE_LENGTH and bool(_ADDRESS.match(item) or _LABEL.match(item))


COMPETING_MAX = 5                  # competing claims kept per key (phase 2, part 2)
# where a source comes from (phase 2, part 3: orchestrator/Core/archive_origins.py works it out, never Ditto)
SOURCE_ORIGINS = ("vendor", "repository", "issue", "pull_request", "forum", "other", "build", "test")


# An issue or a pull request with the state it had on the day it was read (phase 2, part 3, step 3c)
_TAKEN = re.compile(r"^(?:open|closed|merged) \d{4}-\d{2}-\d{2}$")


def valid_states(value: Any) -> Dict[str, str]:
    """The well-formed ones of the states kept per address ("merged 2026-12-31")."""
    if not isinstance(value, dict):
        return {}
    return {a: s for a, s in value.items() if isinstance(a, str) and isinstance(s, str) and _TAKEN.match(s)}


# The file of another computer an entry or a piece of evidence came in with (phase 2, part 5; Core/archive_file.py): its
# time and the beginning of its entries' sha256, worked out by the framework, never a name the file gives itself.
FILE_PATTERN = r"^ditto-archive-\d{8}T\d{6}Z-[0-9a-f]{8}$"
_FILE = re.compile(FILE_PATTERN)


def valid_unchecked(value: Any, evidence: List[str]) -> Dict[str, str]:
    """The well-formed ones of the unchecked evidence kept per item ({item: file}), for items of `evidence` only."""
    if not isinstance(value, dict):
        return {}
    return {a: f for a, f in value.items() if a in evidence and isinstance(f, str) and _FILE.match(f)}


def checked_evidence(holder: Any) -> List[str]:
    """The evidence of an entry or a variant this computer found itself, the only one that counts: a source toward a
    confirmation, the manufacturer's word, a rival of another value."""
    return [e for e in holder.evidence if e not in holder.unchecked]


def foreign_file(holder: Any) -> str:
    """The file of another computer an entry or a variant rests on alone, "" when this computer found a source
    itself."""
    return "" if checked_evidence(holder) else next(iter(holder.unchecked.values()), "")


def _known_files(value: Dict[str, str]) -> Dict[str, str]:
    if any(not _FILE.match(f) for f in value.values()):
        raise ValueError("unchecked evidence names the file it came from")
    return value


def _known_origins(value: Dict[str, str]) -> Dict[str, str]:
    if any(v not in SOURCE_ORIGINS for v in value.values()):
        raise ValueError(f"an origin is one of {', '.join(SOURCE_ORIGINS)}")
    return value


def as_ground(value: Any) -> Optional[Ground]:
    """`value` as one of the three grounds, None when it is none of them."""
    for ground in GROUNDS:
        if value == ground:
            return ground
    return None


def as_value_type(value: Any) -> Optional[ValueType]:
    """`value` as one of the value types, None when it is none of them."""
    for kind in VALUE_TYPES:
        if value == kind:
            return kind
    return None


# A fact about a variant (phase 2, part 3, step 3b; the rules are in Core/archive_variants.py)
QUOTE_MIN = 20                     # characters of a quote
QUOTE_MAX = 400
FACT_TEXT_MAX = 300
FACT_WORDS_MAX = 200
APPLIES_MAX = 5                    # facts about what one variant applies to


class VariantFact(BaseModel):
    """What a page says about a variant: a plain sentence, the words of the quote it rests on, the quote and the page's
    address, whose origin the framework works out; or what a build of the framework showed: its sentence, the version
    and the build's label, without a quote (step 3e)."""
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=FACT_TEXT_MAX)
    words: str = Field(default="", max_length=FACT_WORDS_MAX)
    quote: str = Field(default="", max_length=QUOTE_MAX)
    address: str = Field(max_length=EVIDENCE_LENGTH)
    origin: str = ""
    taken: str = Field(default="", pattern=r"^(?:(?:open|closed|merged) \d{4}-\d{2}-\d{2})?$")   # as `states` below
    unchecked: str = Field(default="", pattern=rf"^(?:{FILE_PATTERN[1:-1]})?$")   # the file it came in with, if any

    @field_validator("address")
    @classmethod
    def _address_is_public(cls, value: str) -> str:
        if not _ADDRESS.match(value) and not is_build(value):
            raise ValueError("a fact's page must be a public https address")
        return value

    @model_validator(mode="after")
    def _page_has_a_quote(self) -> "VariantFact":
        if bool(self.quote) == is_build(self.address):
            raise ValueError("a fact of a page has a quote, a build's has none")
        if self.quote and len(self.quote) < QUOTE_MIN:
            raise ValueError(f"a quote has at least {QUOTE_MIN} characters")
        return self

    @field_validator("origin")
    @classmethod
    def _origin_is_known(cls, value: str) -> str:
        if value and value not in SOURCE_ORIGINS:
            raise ValueError(f"an origin is one of {', '.join(SOURCE_ORIGINS)}")
        return value


class VariantScope(VariantFact):
    """What a variant holds for: the kind of thing, and its name in `words`."""
    scope: Literal["board", "chip", "kernel", "distribution", "version", "other"]


DIFFERENCES_MAX = 20                # files and commits of a fork a variant names; its page names more


class ForkDifferences(BaseModel):
    """How the fork a variant comes from differed from its upstream on the day it was read (phase 2, part 3, step 3d;
    Core/upstream_forks.py): what it takes to build it again. Set by the framework only."""
    model_config = ConfigDict(extra="forbid")

    repository: str = Field(max_length=201)
    branch: str = Field(max_length=200)
    upstream: str = Field(max_length=201)
    base: str = Field(pattern=r"^[0-9a-f]{40}$")            # the upstream commit it was made on, and its day
    base_day: str = Field(default="", pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")
    tag: str = Field(default="", max_length=300)            # the nearest upstream tag at or before that commit
    ahead: int = Field(default=0, ge=0)                     # commits of its own
    behind: int = Field(default=0, ge=0)                    # commits of the upstream it lacks
    pin: str = Field(default="", max_length=200)            # llmcf's version of the upstream
    pin_distance: Optional[int] = None                      # its commits the fork was made without; < 0: made on newer
    files: List[str] = Field(default_factory=list, max_length=DIFFERENCES_MAX)      # "ggml/npu.c (modified, +3 -1)"
    files_total: int = Field(default=0, ge=0)
    files_cut: bool = False                                 # GitHub named no more than files_total
    commits: List[str] = Field(default_factory=list, max_length=DIFFERENCES_MAX)    # the newest ones' first lines
    address: str = Field(default="", max_length=EVIDENCE_LENGTH)                    # its page in the knowledge base
    read: str = Field(default="", pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")


class CompetingClaim(BaseModel):
    """Another value for the key of an entry (phase 2, part 2): kept beside the entry with its own evidence, never
    merged into it. It is a variant (part 3): a deviation with its reason, what it applies to and whether it still
    works, each from a page and unknown until Ditto found it, and with a confirmation of its own."""
    model_config = ConfigDict(extra="forbid")

    value_type: ValueType
    value: str = Field(max_length=VALUE_MAX * 2)
    text: str = Field(min_length=1, max_length=TEXT_MAX)
    evidence: List[str] = Field(default_factory=list, max_length=EVIDENCE_MAX)
    passages: Dict[str, str] = Field(default_factory=dict)
    independent_sources: int = 0
    origins: Dict[str, str] = Field(default_factory=dict)   # evidence address -> origin (phase 2, part 3)
    states: Dict[str, str] = Field(default_factory=dict)    # an issue's or pull request's address -> "open 2026-12-31"
    unchecked: Dict[str, str] = Field(default_factory=dict)   # as the entry's (phase 2, part 5)
    reason: Optional[VariantFact] = None                    # why it differs; None: unknown (step 3b)
    applies_to: List[VariantScope] = Field(default_factory=list, max_length=APPLIES_MAX)
    state: Literal["unknown", "works", "broken"] = "unknown"
    state_fact: Optional[VariantFact] = None                # what says so, with the version in its words
    differences: Optional[ForkDifferences] = None           # a fork's, against its upstream (step 3d)
    status: Literal["unconfirmed", "confirmed"] = "unconfirmed"
    confirmed_by: Optional[Literal["person", "ditto"]] = None

    @field_validator("origins")
    @classmethod
    def _origins_are_known(cls, value: Dict[str, str]) -> Dict[str, str]:
        return _known_origins(value)

    @field_validator("unchecked")
    @classmethod
    def _files_are_known(cls, value: Dict[str, str]) -> Dict[str, str]:
        return _known_files(value)

    @field_validator("evidence")
    @classmethod
    def _evidence_is_public(cls, value: List[str]) -> List[str]:
        if any(not valid_evidence(v) for v in value):
            raise ValueError("evidence must be public https addresses or build and test labels")
        return value


class ArchiveEntry(BaseModel):
    """One archive entry as the person, the CLI, the window and the tools see it (the storage's payload without the
    vectors)."""
    model_config = ConfigDict(extra="forbid")

    id: str
    key: str = Field(pattern=KEY_PATTERN)
    text: str = Field(min_length=1, max_length=TEXT_MAX)
    ground: Ground
    evidence: List[str] = Field(default_factory=list, max_length=EVIDENCE_MAX)
    status: Literal["unconfirmed", "confirmed"] = "unconfirmed"
    confirmed_by: Optional[Literal["person", "ditto"]] = None
    kind: Literal["entry", "copy"] = "entry"
    created: str = ""
    updated: str = ""
    copied_from: Optional[str] = None     # a copy: the id of the entry whose text it kept
    copied_at: Optional[str] = None
    independent_sources: int = 0          # how many different registrable domains the evidence names
    value_type: Optional[ValueType] = None   # the claim's value (phase 2)
    value: Optional[str] = Field(default=None, max_length=VALUE_MAX * 2)       # normalized (normalize_value)
    # phase 2, part 2: the fingerprint of the stored passage around the quote, per evidence address (two addresses of
    # different domains with the same passage are one source, a mirror), and the competing claims of the key
    passages: Dict[str, str] = Field(default_factory=dict)
    competing: List[CompetingClaim] = Field(default_factory=list, max_length=COMPETING_MAX)
    # phase 2, part 3: where each evidence item comes from, and whether the value is the manufacturer's of the key
    origins: Dict[str, str] = Field(default_factory=dict)
    states: Dict[str, str] = Field(default_factory=dict)   # an issue or pull request: its state on the day it was read
    manufacturer: str = ""   # the manufacturer whose own source states the entry's value ("" when none does)
    # phase 2, part 5: the evidence another computer's file brought (item -> that file) and this computer has not found
    # itself: shown, never counted
    unchecked: Dict[str, str] = Field(default_factory=dict)

    @field_validator("unchecked")
    @classmethod
    def _files_are_known(cls, value: Dict[str, str]) -> Dict[str, str]:
        return _known_files(value)

    @field_validator("origins")
    @classmethod
    def _origins_are_known(cls, value: Dict[str, str]) -> Dict[str, str]:
        return _known_origins(value)

    @field_validator("evidence")
    @classmethod
    def _evidence_is_public(cls, value: List[str]) -> List[str]:
        bad = [v for v in value if not valid_evidence(v)]
        if bad:
            raise ValueError("evidence must be public https addresses or build and test labels")
        return value


__all__ = ["APPLIES_MAX", "ARCHIVE_ALIAS", "ArchiveEntry", "COMPETING_MAX", "CONFIRMERS", "CompetingClaim",
           "DEFAULT_LEVEL", "EVIDENCE_MAX", "FACT_TEXT_MAX", "FACT_WORDS_MAX", "FILE_PATTERN", "GROUNDS", "Ground",
           "KEY_PATTERN", "KINDS", "LEVELS", "LEVEL_SOURCES", "QUOTE_MAX", "QUOTE_MIN", "SETTING", "SOURCE_ORIGINS",
           "STATUSES", "TEXT_MAX", "VALUE_MAX", "VALUE_TYPES", "ValueType", "VariantFact", "VariantScope",
           "as_ground", "as_value_type", "checked_evidence", "comparable_text", "confirm_needed", "foreign_file",
           "normalize_level", "normalize_value", "valid_evidence", "valid_key", "valid_unchecked"]
