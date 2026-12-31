#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 5: what another computer's file brought (DESIGN, Ditto, the archive's rows; decision
round 173).

A file that is not signed with the person's own key (Core/archive_file.py) brings statements this computer has not
checked. Each evidence item it brings is kept with the file it came from (`unchecked`: item -> file) and is shown, but
it never counts (schemas/archive.checked_evidence): not as a source toward a confirmation, not as the manufacturer's
word, not as a rival that takes a confirmation away. Once this computer finds the same source itself, the item is
checked like any other (`joined`).

`files` lists the files whose statements the archive still holds unchecked, `without_file` takes one of them out of an
entry: its evidence, its variants and its facts, and the entry itself when nothing else backs it.
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from orchestrator.schemas.archive import (EVIDENCE_MAX, ArchiveEntry, CompetingClaim, VariantFact, as_ground,
                                          checked_evidence, foreign_file)


@dataclass(frozen=True)
class ForeignFile:
    """A file of another computer the archive still holds something unchecked of."""
    name: str
    alone: int        # entries that rest on it alone; removing the file removes them
    confirmed: int    # of these, the ones the person confirmed here
    beside: int       # entries of other sources that hold evidence, a variant or a fact of it


def joined(evidence: Iterable[str], unchecked: Mapping[str, str], more: Iterable[str],
           more_unchecked: Mapping[str, str]) -> Tuple[List[str], Dict[str, str]]:
    """(the evidence of both sides, what of it is unchecked): an item one side checked is checked. When there is no room
    for all (EVIDENCE_MAX), the unchecked ones make way first."""
    sides = ((list(evidence), unchecked), (list(more), more_unchecked))
    checked = {e for items, marks in sides for e in items if e not in marks}
    every = list(dict.fromkeys(e for items, _marks in sides for e in items))
    kept = set([e for e in every if e in checked][:EVIDENCE_MAX])
    kept.update([e for e in every if e not in checked][:EVIDENCE_MAX - len(kept)])
    marks = {**more_unchecked, **unchecked}
    return [e for e in every if e in kept], {e: marks[e] for e in every if e in kept and e not in checked}


def spare(claims: List[CompetingClaim]) -> int:
    """The place of a variant that makes way for one this computer found when there is no room: the last one that
    rests on another computer's file alone and that the person has not confirmed; -1 for none."""
    return next((i for i in range(len(claims) - 1, -1, -1)
                 if foreign_file(claims[i]) and claims[i].confirmed_by != "person"), -1)


def facts_of(claim: CompetingClaim) -> List[VariantFact]:
    """The facts a variant holds: its reason, what it applies to, its state."""
    return [f for f in (claim.reason, *claim.applies_to, claim.state_fact) if f is not None]


def _names(holder: Any) -> set:
    names = set(holder.unchecked.values())
    for claim in getattr(holder, "competing", []):
        names |= set(claim.unchecked.values()) | {f.unchecked for f in facts_of(claim) if f.unchecked}
    return names


def files(entries: Iterable[ArchiveEntry]) -> List[ForeignFile]:
    """The files `entries` (the archive's entries, copies left out) still hold something unchecked of, newest first."""
    found: Dict[str, List[int]] = {}
    for entry in entries:
        for name in _names(entry) if entry.kind == "entry" else ():
            row = found.setdefault(name, [0, 0, 0])
            if without_file(entry, name) is None:
                row[0] += 1
                row[1] += entry.confirmed_by == "person"
            else:
                row[2] += 1
    return [ForeignFile(name, *found[name]) for name in sorted(found, reverse=True)]


def _trimmed(holder: Any, file: str) -> Dict[str, Any]:
    evidence = [e for e in holder.evidence if holder.unchecked.get(e) != file]
    return {"evidence": evidence, "unchecked": {e: f for e, f in holder.unchecked.items() if f != file},
            "passages": {e: p for e, p in holder.passages.items() if e in evidence},
            "states": {e: s for e, s in holder.states.items() if e in evidence}}


def _claim_without(claim: CompetingClaim, file: str) -> Optional[CompetingClaim]:
    update = _trimmed(claim, file)
    if not update["evidence"]:
        return None
    update["applies_to"] = [f for f in claim.applies_to if f.unchecked != file]
    if claim.reason is not None and claim.reason.unchecked == file:
        update["reason"] = None
    if claim.state_fact is not None and claim.state_fact.unchecked == file:
        update.update(state="unknown", state_fact=None)
    return claim.model_copy(update=update)


def _ground(evidence: List[str]) -> str:
    return "tested" if any(e.startswith(("build:", "test:")) for e in evidence) else "sources"


def without_file(entry: ArchiveEntry, file: str) -> Optional[ArchiveEntry]:
    """`entry` without what `file` brought, None when nothing else backs it. A variant with a source of its own takes
    the place of an entry that rested on the file alone, one this computer checked before another."""
    claims = [c for c in (_claim_without(c, file) for c in entry.competing) if c is not None]
    update = _trimmed(entry, file)
    if update["evidence"] or not entry.evidence:
        return entry.model_copy(update={**update, "competing": claims})
    if not claims:
        return None
    first = next((c for c in claims if checked_evidence(c)), claims[0])
    return entry.model_copy(update={
        "text": first.text, "value_type": first.value_type, "value": first.value, "evidence": list(first.evidence),
        "ground": as_ground(_ground(first.evidence)) or "sources", "unchecked": dict(first.unchecked),
        "passages": dict(first.passages), "states": dict(first.states), "status": first.status,
        "confirmed_by": first.confirmed_by, "competing": [c for c in claims if c is not first]})


__all__ = ["ForeignFile", "facts_of", "files", "joined", "spare", "without_file"]
