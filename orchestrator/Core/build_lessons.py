#!/usr/bin/env python3
"""
What a failed build teaches, and the next build hears it before it starts (DESIGN round 145, item 4: a
failed build teaches more than a successful one, and a failure must not happen a second time).

A build that fails with a cause of the self-healing pattern library (self_healing_manager.KNOWN_ISSUES) keeps its
fingerprint with the request (`failed_with`, the orchestrator's _note_cause): the target, the model format, the
quantization ("default": the target's default type) and the target's pins, the first 12 hex characters of the
content digest of the target's folder (community_manager.installed_digest, the digest a build record and a recipe
name: its Dockerfile with every pinned base image and tool version, its target.yml). Ditto's archive learns it as
the lesson `failure:<target>/<format>-<quantization>-<pins>/<cause code>` (archive_extractors.from_build_status, the
ground `tested` with the build as evidence), next to what the archive already learns from a build healed by the
library's step (`healing:<target>/<cause code>/helps`).

The pre-flight check of the next build with the same fingerprint reads these lessons (`lessons_for`; one read of the
archive by the entries' ids, no search) and names each before the build starts, with the library's step and, when
the archive holds it, that the step healed such a build. A changed target (another digest) is another fingerprint:
its old lessons are not named. Every word of a lesson is closed: a target, format and quantization that are words,
the library's own cause and step; nothing of a log or a model's text. Without the archive (the knowledge base is
switched off, or its embedding model is not on this computer) the check says that earlier failures were not looked
at. No second store: the lessons live in the archive only.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.schemas.archive import foreign_file
from orchestrator.utils.said import joined, say

_WORD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,40}$")
_PINS = re.compile(r"^[0-9a-f]{12}$")
PINS_LENGTH = 12
KIND = "failure"


@dataclass(frozen=True)
class Fingerprint:
    """What makes two builds the same for a lesson: target, format, quantization ("default" for the target's default
    type) and the target's pins (12 hex characters of its folder's content digest)."""
    target: str
    format: str
    quantization: str
    pins: str

    def subject(self) -> str:
        return f"{self.format}-{self.quantization}-{self.pins}"


@dataclass(frozen=True)
class Lesson:
    """A lesson of an earlier failed build with the same fingerprint: the library's cause and step, whether the
    archive holds that the step healed such a build of the target here (`healed`), and the file of another computer the
    lesson came in with when no build here taught it (`file`)."""
    cause: str
    step: str
    healed: bool
    file: str = ""

    def text(self) -> str:
        cause = self.cause.rstrip(".")
        text = say("chk.lesson_foreign", cause=cause, step=self.step, file=self.file) if self.file \
            else say("chk.lesson", cause=cause, step=self.step)
        return joined([text, say("chk.lesson_healed")]) if self.healed else text


def _word(value: Any) -> str:
    return value if isinstance(value, str) and _WORD.match(value) else ""


def quantization_word(value: Any) -> str:
    """The quantization as a lesson names it: "default" for none (the target's default type), else the word."""
    return "default" if value in (None, "", "default") else _word(str(value).strip())


def with_toolkit(quantization: Any, line: Any) -> str:
    """The quantization word of a build whose toolkit line the person can choose: "w8a8-1.x". A failure with one line
    teaches nothing about the other. Without a line the quantization word itself."""
    word = quantization_word(quantization)
    return f"{word}-{line}" if word and line else word


def target_pins(folder: Optional[Path]) -> str:
    """The target's pins: the first 12 hex characters of its folder's content digest, "" when the folder is unknown or
    cannot be read (a build without pins teaches no lesson)."""
    if folder is None:
        return ""
    try:
        from orchestrator.Core.community_manager import installed_digest
        digest = installed_digest(Path(folder))
    except Exception:  # noqa: BLE001 - a link, a special file or a vanished folder: no pins
        return ""
    digest = str(digest or "").split(":")[-1].lower()
    return digest[:PINS_LENGTH] if re.fullmatch(r"[0-9a-f]{12,}", digest) else ""


def fingerprint(target: Any, fmt: Any, quantization: Any, pins: Any) -> Optional[Fingerprint]:
    """The fingerprint of a build, None when one of its parts is not a closed word (or the pins are missing)."""
    t, f, q = _word(target), _word(str(fmt or "").strip().lower()), quantization_word(quantization)
    p = str(pins or "")
    if not (t and f and q and _PINS.match(p)):
        return None
    return Fingerprint(t, f, q, p)


def failed_with_of(value: Any) -> Optional[Dict[str, str]]:
    """A request's `failed_with` record ({target, format, quantization, pins, cause}) with closed words only, or None:
    the cause must be one of the pattern library. Every reader of a stored or shared record goes through this."""
    from orchestrator.Core.self_healing_manager import library_step
    if not isinstance(value, dict):
        return None
    cause = value.get("cause")
    found = fingerprint(value.get("target"), value.get("format"), value.get("quantization"), value.get("pins"))
    if found is None or not isinstance(cause, str) or library_step(cause) is None:
        return None
    return {"target": found.target, "format": found.format, "quantization": found.quantization, "pins": found.pins,
            "cause": cause}


def lesson_key(found: Fingerprint, cause: str) -> str:
    """The archive key of a lesson: failure:<target>/<format>-<quantization>-<pins>/<cause code>."""
    from orchestrator.Core.self_healing_manager import cause_code
    return f"{KIND}:{found.target}/{found.subject()}/{cause_code(cause)}"


def healing_key(target: str, cause: str) -> str:
    """The archive key of a step that healed a build of the target (archive_extractors.from_healing)."""
    from orchestrator.Core.self_healing_manager import cause_code
    return f"healing:{target}/{cause_code(cause)}/helps"


def lessons_for(archive: Any, found: Fingerprint) -> List[Lesson]:
    """The lessons the archive holds for this fingerprint, in the pattern library's order: one read by the entries'
    ids (DittoArchive.read_keys). A lesson another computer's file brought is named as that computer's, and a healing it
    brought does not say that the step healed a build here. Raises what the archive raises when it cannot be opened."""
    from orchestrator.Core.self_healing_manager import KNOWN_ISSUES
    causes = [issue[1] for issue in KNOWN_ISSUES]
    keys = [lesson_key(found, c) for c in causes] + [healing_key(found.target, c) for c in causes]
    held = {entry.key: foreign_file(entry) for entry in archive.read_keys(keys)}
    return [Lesson(cause, step, held.get(healing_key(found.target, cause)) == "", held[lesson_key(found, cause)])
            for _pattern, cause, step, _strategy, _scope in KNOWN_ISSUES if lesson_key(found, cause) in held]


__all__ = ["Fingerprint", "KIND", "Lesson", "PINS_LENGTH", "failed_with_of", "fingerprint", "healing_key",
           "lesson_key", "lessons_for", "quantization_word", "target_pins", "with_toolkit"]
