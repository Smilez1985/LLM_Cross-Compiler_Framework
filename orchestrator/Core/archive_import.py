#!/usr/bin/env python3
"""
What a file of Ditto's archive (Core/archive_file.py) does when the person takes it in (DESIGN, Ditto, the archive's
rows; decision round 173). `plan` works it out without changing anything, so the preview and the import are the same
rules; DittoArchive (Core/ditto_archive.py) carries it out, in llmcf-store inside the service.

- Every entry, variant and fact goes through the archive's own checks (DittoArchive.check,
  archive_variants.check_offer): what does not pass is refused, with the reason.
- Nothing here is replaced, whoever signed the file. A key the archive does not have is a new entry; the same statement
  joins the entry with its evidence; another typed value becomes a variant of it; what finds no place is named.
- A file signed with the person's own key keeps the person's confirmations, the labels of builds and tests, the copies
  kept for undoing and a fork's differences. Ditto's own confirmations are worked out again with the level here.
- From any other file everything is unconfirmed and all its evidence unchecked (Core/archive_foreign.py); its copies and
  a fork's differences are left out (reading the fork here brings them back).

`without` is the way back: what the archive holds without the statements of one such file.
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.Core import archive_foreign, archive_variants
from orchestrator.Core.archive_file import ArchiveFile
from orchestrator.Core.archive_rules import (GROUND_RANK, Candidate, Checked, entry_id, merge_passages, private_reason,
                                             same_claim)
from orchestrator.schemas.archive import (APPLIES_MAX, COMPETING_MAX, TEXT_MAX, ArchiveEntry, CompetingClaim,
                                          VariantFact, comparable_text, foreign_file, valid_states)
from orchestrator.security.paths import scrub_for_ai
from orchestrator.utils.said import say

_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T[0-9:.+Z-]{5,30}$")
# What an entry of the file does: it is new, its evidence joins the entry, it becomes a variant, it is here already, a
# copy is kept again, there is no place for it, or it does not pass the checks.
ACTIONS = ("new", "joins", "variant", "known", "copy", "no_place", "refused")


@dataclass(frozen=True)
class FileStep:
    """What one entry (or a variant of one) of the file does here."""
    key: str
    text: str
    action: str
    why: str = ""
    confirmed: bool = False    # the person's confirmation in their own file holds here


@dataclass(frozen=True)
class FileLook:
    """A file for the person's decision: who signed it and what each of its entries does."""
    name: str
    created: str
    llmcf: str
    signature: str
    signer: str
    steps: Tuple[FileStep, ...]
    copies_left_out: int = 0

    def count(self, action: str) -> int:
        return sum(1 for s in self.steps if s.action == action)

    @property
    def confirmed(self) -> int:
        return sum(1 for s in self.steps if s.confirmed)

    @property
    def changes(self) -> bool:
        return any(s.action in ("new", "joins", "variant", "copy") for s in self.steps)


@dataclass(frozen=True)
class FileTaken:
    """What an import did, and the snapshot of what the archive held before ("" when it was empty or nothing
    changed)."""
    look: FileLook
    backup: str


@dataclass(frozen=True)
class FileRemoved:
    """What removing a file did: the entries removed, the ones that stay without its evidence, and the snapshot
    before."""
    name: str
    backup: str
    removed: int
    changed: int


@dataclass
class Plan:
    look: FileLook
    changed: List[ArchiveEntry]


def _scrub(text: str) -> str:
    return scrub_for_ai(text, limit=TEXT_MAX * 4)


class _Planner:
    """One file against what the archive holds; `archive` gives the checks and the counting (DittoArchive)."""

    def __init__(self, archive: Any, found: ArchiveFile, held: List[ArchiveEntry]):
        self.archive, self.file, self.own = archive, found, found.signature == "own"
        self.before = {e.key: e for e in held if e.kind == "entry"}
        self.now: Dict[str, ArchiveEntry] = dict(self.before)
        self.copies = {e.id for e in held if e.kind == "copy"}
        self.new_copies: List[ArchiveEntry] = []
        self.steps: List[FileStep] = []

    # --- what the file says, checked -------------------------------------------------------------------------------

    def _marks(self, holder: Any, evidence: List[str]) -> Dict[str, str]:
        """What of the evidence is unchecked: in an own file what it was there, in any other all of it."""
        if self.own:
            return {e: f for e, f in holder.unchecked.items() if e in evidence}
        return {e: self.file.name for e in evidence}

    @staticmethod
    def _passages(ready: Checked, marks: Dict[str, str]) -> Dict[str, str]:
        """The passages' fingerprints of what is checked: another computer's say nothing about the pages read here."""
        return {a: p for a, p in ready.passages.items() if a not in marks}

    def _checked(self, key: str, holder: Any, ground: str) -> Tuple[Optional[Checked], str]:
        passages = {a: p for a, p in holder.passages.items() if a in holder.evidence}
        return self.archive.check(Candidate(key, holder.text, ground, list(holder.evidence), holder.value_type or "",
                                            holder.value or "", "tool", passages))

    def _fact(self, key: str, claim: CompetingClaim, fact: Any, about: str) -> Tuple[Optional[VariantFact], str]:
        offer = archive_variants.FactOffer(key, claim.value_type, claim.value, about, fact.text, fact.words, fact.quote,
                                           fact.address, getattr(fact, "scope", ""),
                                           claim.state if about == "state" else "")
        ready, why = archive_variants.check_offer(offer, private_reason, _scrub)
        if ready is None:
            return None, why
        return fact.model_copy(update={"text": ready.text, "words": ready.words, "quote": ready.quote, "origin": "",
                                       "unchecked": fact.unchecked if self.own else self.file.name}), ""

    def _claim(self, key: str, claim: CompetingClaim) -> Tuple[Optional[CompetingClaim], str]:
        """A variant of the file as it would stand here, or why it cannot; a fact that does not pass is left out."""
        ready, why = self._checked(key, claim, "sources")
        if ready is None or ready.value_type is None:
            return None, why
        reason = self._fact(key, claim, claim.reason, "reason")[0] if claim.reason else None
        state = self._fact(key, claim, claim.state_fact, "state")[0] if claim.state_fact else None
        facts = [self._fact(key, claim, fact, "applies_to")[0] for fact in claim.applies_to]
        applies: List[Any] = [fact for fact in facts if fact is not None]
        by_person = self.own and claim.confirmed_by == "person" and claim.status == "confirmed"
        marks = self._marks(claim, ready.evidence)
        return self._counted(CompetingClaim(
            value_type=ready.value_type, value=ready.value, text=ready.text, evidence=ready.evidence,
            passages=self._passages(ready, marks), unchecked=marks,
            states={a: s for a, s in valid_states(claim.states).items() if a in ready.evidence}, reason=reason,
            applies_to=[*applies],
            state=claim.state if state is not None else "unknown", state_fact=state,
            differences=claim.differences if self.own else None,
            status="confirmed" if by_person else "unconfirmed", confirmed_by="person" if by_person else None)), ""

    def _counted(self, claim: CompetingClaim) -> CompetingClaim:
        return claim.model_copy(update={"independent_sources": self.archive.sources_of(claim)})

    # --- its place here ---------------------------------------------------------------------------------------------

    def _step(self, key: str, text: str, action: str, why: str = "", confirmed: bool = False) -> None:
        self.steps.append(FileStep(key, text, action, why, confirmed))

    def _join(self, here: Any, there: Any) -> Any:
        """`here` with the evidence of `there`, which says the same; a confirmation of the person's own file holds."""
        evidence, unchecked = archive_foreign.joined(here.evidence, here.unchecked, there.evidence, there.unchecked)
        update: Dict[str, Any] = {
            "evidence": evidence, "unchecked": unchecked,
            "passages": merge_passages(there.passages, here.passages, evidence),
            "states": {a: s for a, s in {**there.states, **here.states}.items() if a in evidence}}
        if foreign_file(here) and not foreign_file(there) and here.confirmed_by != "person":
            update["text"] = there.text
        if there.confirmed_by == "person" and here.confirmed_by != "person":
            update.update(status="confirmed", confirmed_by="person")
        return here.model_copy(update=update)

    def _join_claim(self, here: CompetingClaim, there: CompetingClaim) -> CompetingClaim:
        """The same variant: its evidence joins, and a fact that is unknown here comes with it."""
        claim = self._join(here, there)
        known = {(f.scope, comparable_text(f.words)) for f in here.applies_to}
        applies = [*here.applies_to, *(f for f in there.applies_to if (f.scope, comparable_text(f.words)) not in known)]
        update: Dict[str, Any] = {"applies_to": applies[:APPLIES_MAX], "reason": here.reason or there.reason,
                                  "differences": here.differences or there.differences}
        if here.state == "unknown":
            update.update(state=there.state, state_fact=there.state_fact)
        return self._counted(claim.model_copy(update=update))

    def _place(self, key: str, claim: CompetingClaim) -> None:
        """Puts `claim` beside the entry of `key`: with the entry when it says its value, else with its variant of this
        value, else as a new one while there is room."""
        entry, confirmed = self.now[key], claim.confirmed_by == "person"
        if entry.value_type == claim.value_type and entry.value == claim.value:
            plain = claim.model_copy(update={"status": "unconfirmed", "confirmed_by": None})   # a variant's holds for
            joined = self._join(entry, plain)                                                 # its case, not the entry
            self._step(key, claim.text, "known" if joined == entry else "joins")
            self.now[key] = joined
            return
        index = archive_variants.index_of(entry, claim.value, claim.value_type)
        if index >= 0:
            here = entry.competing[index]
            same = self._join_claim(here, claim)
            self._step(key, claim.text, "known" if same == here else "joins", confirmed=confirmed)
            self.now[key] = archive_variants.replaced(entry, index, same)
            return
        claims = list(entry.competing)
        if len(claims) >= COMPETING_MAX and not foreign_file(claim) and (place := archive_foreign.spare(claims)) >= 0:
            del claims[place]
        if len(claims) >= COMPETING_MAX:
            self._step(key, claim.text, "no_place", say("kb.file.full", max=COMPETING_MAX))
            return
        self._step(key, claim.text, "variant", confirmed=confirmed)
        self.now[key] = entry.model_copy(update={"competing": [*claims, claim]})

    def _entry(self, entry: ArchiveEntry) -> Tuple[Optional[ArchiveEntry], str]:
        """An entry of the file as it would stand here without its variants, or why it cannot."""
        ready, why = self._checked(entry.key, entry, entry.ground)
        if ready is None:
            return None, why
        by_person = self.own and entry.confirmed_by == "person" and entry.status == "confirmed"
        marks = self._marks(entry, ready.evidence)
        return ArchiveEntry(
            id=entry_id(entry.key), key=entry.key, text=ready.text, ground=ready.ground, evidence=ready.evidence,
            created=entry.created if _TIME.match(entry.created) else self.file.created, value_type=ready.value_type,
            value=ready.value or None, passages=self._passages(ready, marks), unchecked=marks,
            states={a: s for a, s in valid_states(entry.states).items() if a in ready.evidence},
            status="confirmed" if by_person else "unconfirmed", confirmed_by="person" if by_person else None), ""

    def take(self, entry: ArchiveEntry) -> None:
        there, why = self._entry(entry)
        if there is None:
            self._step(entry.key, entry.text, "refused", why)
            return
        key, confirmed, here = there.key, there.confirmed_by == "person", self.now.get(there.key)
        if here is None:
            self.now[key] = there
            self._step(key, there.text, "new", confirmed=confirmed)
        elif same_claim(here, Checked(key, there.text, there.ground, there.evidence, there.value_type,
                                      there.value or "", "tool", there.passages)):
            joined = self._join(here, there)
            if not foreign_file(there):
                ground = there.ground if foreign_file(here) else max(here.ground, there.ground,
                                                                     key=GROUND_RANK.__getitem__)
                joined = joined.model_copy(update={"ground": ground})
            if here.value is None and there.value is not None:
                joined = joined.model_copy(update={"value_type": there.value_type, "value": there.value})
            self._step(key, there.text, "known" if joined == here else "joins", confirmed=confirmed)
            self.now[key] = joined
        elif there.value_type is not None and there.value is not None:
            self._place(key, self._counted(CompetingClaim(
                value_type=there.value_type, value=there.value, text=there.text, evidence=there.evidence,
                passages=there.passages, states=there.states, unchecked=there.unchecked, status=there.status,
                confirmed_by=there.confirmed_by)))
        else:
            self._step(key, there.text, "no_place", say("kb.file.no_value"))
        for claim in entry.competing:
            ready, why = self._claim(key, claim)
            if ready is None:
                self._step(key, claim.text, "refused", why)
            elif key in self.now:
                self._place(key, ready)

    def take_copy(self, entry: ArchiveEntry) -> None:
        """A copy of the person's own file, kept for undoing here as it was there; its variants are the entry's."""
        there, why = self._entry(entry)
        if there is None:
            self._step(entry.key, entry.text, "refused", why)
            return
        stamp = str(entry.copied_at or entry.updated or entry.created)[:40]
        pid = entry_id(entry.key, stamp)
        known = pid in self.copies
        self._step(entry.key, entry.text, "known" if known else "copy", confirmed=False)
        if not known:
            self.copies.add(pid)
            self.new_copies.append(self.archive.settled(there.model_copy(update={
                "id": pid, "kind": "copy", "copied_from": entry_id(entry.key), "copied_at": stamp})))

    def run(self) -> Plan:
        left_out = 0
        for entry in self.file.entries:
            if entry is None:
                self._step("", "", "refused", say("kb.file.no_entry"))
            elif entry.kind == "entry":
                self.take(entry)
        for entry in self.file.entries:
            if entry is not None and entry.kind == "copy":
                if self.own:
                    self.take_copy(entry)
                else:
                    left_out += 1
        changed = [self.archive.settled(e) for key, e in self.now.items() if e != self.before.get(key)]
        f = self.file
        look = FileLook(f.name, f.created, f.llmcf, f.signature, f.signer, tuple(self.steps), left_out)
        return Plan(look, changed + self.new_copies)


def plan(archive: Any, found: ArchiveFile, held: List[ArchiveEntry]) -> Plan:
    """What `found` does to what the archive holds (`held`, copies among it), and the entries it changes."""
    return _Planner(archive, found, held).run()


def without(archive: Any, held: List[ArchiveEntry], name: str) -> Tuple[List[str], List[ArchiveEntry]]:
    """(the ids that go, the entries that stay changed) when what the file `name` brought is taken out of `held`."""
    gone: List[str] = []
    changed: List[ArchiveEntry] = []
    for entry in held:
        rest = archive_foreign.without_file(entry, name)
        if rest is None:
            gone.append(entry.id)
        elif rest != entry:
            changed.append(archive.settled(rest) if entry.kind == "entry" else rest)
    return gone, changed


__all__ = ["ACTIONS", "FileLook", "FileRemoved", "FileStep", "FileTaken", "Plan", "plan", "without"]
