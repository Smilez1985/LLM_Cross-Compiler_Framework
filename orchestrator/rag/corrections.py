#!/usr/bin/env python3
"""
The person's correction of one excerpt of the knowledge base (DESIGN, the archive's row: Correcting with Ditto;
decision of round 147): its field and its words, without the Core, so the store layer, the Core and the language-model
layer read it the same way.

A correction is an upsert of exactly one excerpt (same id, page and chunk): only the wrong statement is replaced, and
the excerpt keeps the source's own text in its field `correction`, with the wrong words, the corrected words, the
ground, the archive entry it rests on (if any), who decided and when, and the id of the correction's record. So the
change can be undone, a search names it as the person's correction (never as the source's words), and a re-crawl that
brings the same text again gets the correction again (Core/rag_manager.RAGManager._ingest).
"""

from typing import Any, Dict, Optional

CORRECTION_FIELD = "correction"
# What a pack export carries instead of the field: the source's own words as the excerpt and this one line beside them,
# so a pack never passes the person's correction off as the source's text, and an import never takes it over.
CORRECTION_NOTE_FIELD = "correction_note"
WRONG_MAX = 500          # the wrong words: a statement, not a page
CORRECTED_MAX = 1000     # the corrected words
GROUND_MAX = 600         # why it is wrong, in one or two sentences


def correction_of(payload: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The correction an excerpt carries, None when it carries none (or something that is not one)."""
    value = (payload or {}).get(CORRECTION_FIELD)
    if not isinstance(value, dict):
        return None
    if not all(isinstance(value.get(k), str) and value.get(k) for k in ("original", "wrong", "corrected")):
        return None
    return value


def corrected_text(original: str, wrong: str, corrected: str) -> str:
    """The excerpt with every occurrence of the wrong words replaced by the corrected ones."""
    return original.replace(wrong, corrected)


def source_text(payload: Optional[Dict[str, Any]]) -> str:
    """The source's own words of an excerpt: its original when it is corrected, else its content."""
    found = correction_of(payload)
    return str(found["original"]) if found else str((payload or {}).get("content") or "")


def note(payload: Optional[Dict[str, Any]]) -> str:
    """One line that marks a corrected excerpt as the person's correction ("" for an excerpt without one), for every
    place that shows an excerpt to a model or a person."""
    found = correction_of(payload)
    if not found:
        return ""
    when = str(found.get("decided_at") or "")[:10]
    return (f"Corrected by the person{' on ' + when if when else ''}: the source says \"{found['wrong']}\"; the "
            f"person's correction is \"{found['corrected']}\" (ground: {found.get('ground') or 'not given'}).")


__all__ = ["CORRECTED_MAX", "CORRECTION_FIELD", "CORRECTION_NOTE_FIELD", "GROUND_MAX", "WRONG_MAX", "corrected_text",
           "correction_of", "note", "source_text"]
