#!/usr/bin/env python3
"""
Ditto's archive: what every way into it shares (Core/ditto_archive.py, the archive itself; Core/archive_file.py and
Core/archive_import.py, a file of an archive): the shape of an offer before and after its checks, the id of an entry,
when two statements are the same claim, and what is private and never stored.
"""

import re
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.schemas.archive import ArchiveEntry, Ground, ValueType, comparable_text
from orchestrator.security import personal_data, secret_patterns
from orchestrator.utils.said import say

ENTRY_NAMESPACE = uuid.UUID("5d6c3c43-9a0e-4a52-9a43-5f0f5c6f1d77")
# Which ground wins when the same sentence arrives with another one (the strongest stays the entry's ground).
GROUND_RANK: Dict[Ground, int] = {"sources": 0, "vendor": 1, "tested": 2}
_URL = re.compile(r"https?://\S+")
_PATH = re.compile(r"(?:(?<![\w/:.-])|^)(?:~/|/[A-Za-z0-9_.-]+/|[A-Za-z]:\\|\\\\)")
_SPACE = re.compile(r"\s+")
FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")


class ArchiveError(KnowledgeBaseError):
    """The archive cannot do what was asked (an unknown id, a copy where an entry is needed, ...). A kind of
    KnowledgeBaseError, so the storage's wrapper passes it on as it is."""


@dataclass
class Candidate:
    """What an extractor or a caller offers the archive."""
    key: str
    text: str
    ground: str
    evidence: List[str] = field(default_factory=list)
    value_type: str = ""    # a typed claim (phase 2): text, number, version or flag, with its value; "" for none
    value: str = ""
    origin: str = "tool"    # "tool": a tool's result (may replace); "web": a page's claim (never replaces)
    passages: Dict[str, str] = field(default_factory=dict)   # evidence address -> fingerprint of its passage


@dataclass(frozen=True)
class Checked:
    """A candidate DittoArchive.check let through: its ground and its value's type are named ones, the sentence and
    the evidence cleaned, and a web page's claim carries a typed value."""
    key: str
    text: str
    ground: Ground
    evidence: List[str]
    value_type: Optional[ValueType]
    value: str
    origin: str
    passages: Dict[str, str]


def same_claim(old: ArchiveEntry, candidate: Checked) -> bool:
    """Whether `candidate` says what the stored entry `old` of its key says: equal normalized values of the same type
    when both carry one, else equal sentences (case ignored except inside code)."""
    if old.value is not None and candidate.value_type:
        return old.value_type == candidate.value_type and old.value == candidate.value
    return comparable_text(old.text) == comparable_text(candidate.text)


def merge_passages(old: Dict[str, str], new: Dict[str, str], evidence: List[str]) -> Dict[str, str]:
    merged = {**old, **new}
    return {a: merged[a] for a in evidence if a in merged}


def entry_id(key: str, stamp: str = "") -> str:
    """The id of the entry of `key` (a hash of the key, so the same key overwrites in place); with `stamp` the id of
    a copy of it."""
    return str(uuid.uuid5(ENTRY_NAMESPACE, key if not stamp else f"{key}\x1fcopy\x1f{stamp}"))


def is_id(value: object) -> bool:
    """Whether `value` can be the id of a stored entry (a UUID); anything else is no entry, whatever is stored."""
    try:
        return str(uuid.UUID(str(value))) == str(value).lower()
    except ValueError:
        return False


def normalized(text: str) -> str:
    return _SPACE.sub(" ", str(text or "")).strip()


def private_reason(text: str) -> str:
    """Why `text` cannot be stored ("" when it can): it holds a host or e-mail address, a home folder, a path or a
    secret (a web address is part of an entry and is not looked at as a path)."""
    for line in text.splitlines() or [text]:
        if personal_data.find_personal_data(line, personal_data.BLUEPRINT):
            return say("kb.private.address")
        if secret_patterns.find_secrets(line) or secret_patterns.find_exact_formats(line):
            return say("kb.private.secret")
        if _PATH.search(_URL.sub(" ", line)):
            return say("kb.private.path")
    return ""


__all__ = ["ArchiveError", "Candidate", "Checked", "FINGERPRINT", "GROUND_RANK", "entry_id", "is_id", "merge_passages",
           "normalized", "private_reason", "same_claim"]
