#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Deletions the person accepted (delegation design 3.10, round 5 f; round 6 10.4)

Every deletion of something the person can see (a built model, a knowledge snapshot, an entry of the trash, a build
image of the framework) is described by a DeletionPlan (orchestrator/tools/spec.py): each item with its speaking
name, full path or Docker id, file name, size and what it is. Nothing is deleted before the person accepted exactly
that plan in the framework's own window: the GUI's deletion dialog (orchestrator/gui/deletion_dialog.py) or the
command line's table at a terminal (cli.confirm_deletion). Never an AI, never under a delegation or a standing
approval; "No" is always the default.

The accepted plan travels as an AcceptedDeletion: the plan, the person's channel ("gui" or "cli") and the mode the
person chose ("trash": moved to the trash, restorable, the space stays used; "permanent": deleted for good). Each
deleting function builds the plan again from what is on disk right before it deletes and refuses (PlanChanged) when
it is not exactly the accepted one, so a list that changed while the person read it deletes nothing.

Multiple choice (round 6 10.4): the person ticks a subset of a listed plan; `choose()` rebuilds the plan from exactly
the ticked items, so its sha256 covers them and nothing else. Nothing is ticked by default.

Honest results: a deletion says "done" only when it is true. When anything of an item stays (a file open elsewhere,
on Windows; a read-only file or mount), `note_kept` records it as kept with a plain reason ("kept: could not remove
N items", the remaining names relative to the item: `kept_reason`, safe for an AI) and keeps the full paths in the
result's `remaining` for the person's own text only (`kept_lines`, shown by the GUI and the CLI), so the person can
delete them by hand. Full paths never go into `failed`, which any caller may pass on.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Sequence, Tuple, TypeGuard

from orchestrator.tools.spec import DeletionItem, DeletionMode, DeletionPlan
from orchestrator.utils.actors import PERSON_ACTORS

# Who accepts a deletion: the person, in the GUI or at a terminal, or in the framework's own window the tool registry
# asked in for an AI's request (Ditto's dialog or prompt, a pending approval decided in the GUI or CLI: "framework").
# Every other actor (an MCP client, Ditto, a standing approval, a delegation) is refused.
ACCEPTING_ACTORS = PERSON_ACTORS | {"framework"}
AcceptingActor = Literal["gui", "cli", "framework"]
MODES: Tuple[DeletionMode, ...] = ("trash", "permanent")


class PlanChanged(RuntimeError):
    """What would be deleted changed since the person saw the list: nothing was deleted."""

    def __init__(self, what: str = "the list"):
        super().__init__(f"{what[:1].upper()}{what[1:]} changed since it was shown; nothing was deleted. Look at the "
                         "new list and confirm it again.")


def person_actor(actor: Any) -> TypeGuard[AcceptingActor]:
    """Whether `actor` may accept a deletion: the person (utils/actors) or the framework's own window asked on their
    behalf (ACCEPTING_ACTORS). Each store's delete checks the accepted plan's actor again with is_person."""
    return isinstance(actor, str) and actor in ACCEPTING_ACTORS


@dataclass(frozen=True)
class AcceptedDeletion:
    """A plan the person accepted: exactly these items, in this mode, in this window. `channel`: where the person
    answered, as the audit log names it (default framework-gui or framework-cli)."""
    plan: DeletionPlan
    mode: str
    actor: str
    channel: str = ""

    @property
    def accepting_actor(self) -> AcceptingActor:
        """`actor` as one of the accepting actors (checked when the deletion was accepted)."""
        actor = self.actor
        if not person_actor(actor):
            raise PermissionError("Only the person accepts a deletion, in the GUI or at a terminal.")
        return actor

    def __post_init__(self):
        from orchestrator.Core.confirmed_builds import person_confirmed
        if not isinstance(self.plan, DeletionPlan):
            raise TypeError("an accepted deletion carries a DeletionPlan")
        if not person_actor(self.actor):
            raise PermissionError("Only the person accepts a deletion, in the GUI or at a terminal.")
        if self.mode not in MODES or self.mode not in self.plan.mode_offered:
            raise ValueError(f"the mode {self.mode!r} was not offered for this plan")
        if not self.channel:
            object.__setattr__(self, "channel", "framework" if self.actor == "framework" else f"framework-{self.actor}")
        if not person_confirmed(self.channel):
            raise PermissionError("Only the person accepts a deletion, in the framework's own window.")

    @property
    def sha256(self) -> str:
        return self.plan.sha256()

    def audit_extra(self) -> Dict[str, str]:
        """The fields every deletion's audit entries carry (design 3.11): the plan's hash, who answered and where."""
        return {"deletion_sha256": self.sha256, "answered_by": "person", "confirm_channel": self.channel}


@dataclass
class DeletionResult:
    """What a deletion did, for the person's report: the items moved to the trash or deleted for good (by speaking
    name), the bytes freed now (0 for the trash: the space stays used until the person empties it), the trash entries
    made, and the items kept with the reason."""
    done: List[str] = field(default_factory=list)
    freed_bytes: int = 0
    trash_ids: List[str] = field(default_factory=list)
    failed: List[Tuple[str, str]] = field(default_factory=list)
    # speaking name -> the full paths that stayed (note_kept): for the person's own text only, never for an AI
    remaining: Dict[str, List[str]] = field(default_factory=dict)


KEPT_SHOWN = 5   # remaining names a kept reason lists


def kept_reason(root: Any, left: Sequence[Any]) -> str:
    """The plain reason of an item of which `left` stayed: "kept: could not remove N items (a, b, ...)", each name
    relative to the item's own path `root` (the item itself when that stayed whole). No host path: it may reach an
    AI."""
    root = Path(root)
    names = []
    for p in left:
        p = Path(p)
        try:
            names.append(p.relative_to(root).as_posix() if p != root else "the item itself")
        except ValueError:
            names.append(p.name or "the item itself")
    n = len(names)
    shown = ", ".join(names[:KEPT_SHOWN]) + (", ..." if n > KEPT_SHOWN else "")
    return f"kept: could not remove {n} item{'' if n == 1 else 's'} ({shown})"


def note_kept(result: Any, name: str, root: Any, left: Sequence[Any]) -> bool:
    """Records that `left` of the item `name` (at `root`) stayed: a kept entry with kept_reason in result.failed and
    the full paths in result.remaining (the person's text). False, recording nothing, when nothing stayed."""
    if not left:
        return False
    result.failed.append((name, kept_reason(root, left)))
    remaining = getattr(result, "remaining", None)
    if remaining is None:
        remaining = {}
        try:
            result.remaining = remaining
        except AttributeError:
            return True
    remaining.setdefault(name, []).extend(str(Path(p)) for p in left)
    return True



def kept_lines(result: Any, lang: Optional[str] = None) -> List[str]:
    """The person's lines of what a deletion kept (GUI result boxes and the CLI alike): each kept item with its
    reason, then every path that stayed, to delete by hand. Only for the person: the paths are full host paths."""
    from orchestrator.utils.localization import ui_text
    lines = [ui_text("deletion.kept", lang, name=name, reason=reason) for name, reason in getattr(result, "failed", [])]
    for name, paths in (getattr(result, "remaining", None) or {}).items():
        lines += [ui_text("deletion.remaining", lang, name=name, path=path) for path in paths]
    return lines


def accept(plan: DeletionPlan, actor: str, mode: Optional[str] = None) -> AcceptedDeletion:
    """The person's yes to `plan` (in `mode`, default the first one offered: the trash when there is one)."""
    return AcceptedDeletion(plan, mode or plan.mode_offered[0], actor)


def accepted_through_registry(plan: DeletionPlan, ctx: Any, mode: Optional[str] = None) -> AcceptedDeletion:
    """The person's yes to an AI's request, as the tool registry got it: only when the person answered the question
    in the framework's own window (Ditto's dialog or prompt, a pending approval decided in the GUI or CLI); the
    registry refuses any other channel for a call that deletes, and so does this."""
    channel = str(getattr(ctx, "confirm_channel", "") or "")
    actor = {"framework-gui": "gui", "framework-cli": "cli"}.get(channel, "framework")
    return AcceptedDeletion(plan, mode or plan.mode_offered[0], actor, channel or "none")


def require_person(accepted: Any) -> AcceptedDeletion:
    """`accepted` when it is the person's accepted plan; PermissionError for anything else (an AI's request, a plain
    list, a plan nobody accepted)."""
    if not isinstance(accepted, AcceptedDeletion) or not person_actor(accepted.actor):
        raise PermissionError("Nothing is deleted without the person's yes to the full list in the framework's own "
                              "window.")
    return accepted


def require_same(accepted: AcceptedDeletion, current: Optional[DeletionPlan], what: str = "the list") -> DeletionPlan:
    """`current` (the plan built again from what is on disk now) when it is exactly the accepted plan; PlanChanged
    otherwise."""
    if current is None or current.sha256() != accepted.sha256:
        raise PlanChanged(what)
    return current


def item_key(item: DeletionItem) -> tuple:
    """What identifies an item between two look-ups (its values may still differ: then the plan changed)."""
    return item.kind, item.full_path, item.file_name


def plan_of(items: Sequence[DeletionItem], mode_offered: Iterable[DeletionMode]) -> Optional[DeletionPlan]:
    """A plan of exactly `items` (None when there are none)."""
    items = list(items)
    if not items:
        return None
    return DeletionPlan(items=items, total_bytes=sum(i.size_bytes for i in items), mode_offered=tuple(mode_offered))


def choose(plan: DeletionPlan, ticked: Iterable[int]) -> Optional[DeletionPlan]:
    """Multiple choice: the plan of exactly the items the person ticked (0-based positions in `plan`, in the listed
    order); None when nothing is ticked. A position outside the list is refused."""
    positions = sorted(set(int(i) for i in ticked))
    if any(i < 0 or i >= len(plan.items) for i in positions):
        raise ValueError("a ticked item is not on the list")
    return plan_of([plan.items[i] for i in positions], plan.mode_offered)


def same_items(current: Optional[DeletionPlan], chosen: DeletionPlan) -> Optional[DeletionPlan]:
    """The items of `chosen` as they are in `current` now (a full plan looked up again), as a plan with the chosen
    plan's modes; None when one of them is gone. Its sha256 equals the chosen plan's only when no chosen item
    changed."""
    if current is None:
        return None
    now = {item_key(i): i for i in current.items}
    items = []
    for i in chosen.items:
        item = now.get(item_key(i))
        if item is None:
            return None
        items.append(item)
    return plan_of(items, chosen.mode_offered)


def size_text(n: int, lang: Optional[str] = "en") -> str:
    """Bytes in decimal units, as the deletion lists show them (English for the command line; the GUI passes the
    person's language; None: the UI language): the one size formatter, utils/sizes.py."""
    from orchestrator.utils.sizes import format_size
    return format_size(n, lang)


def rows(plan: DeletionPlan) -> List[Dict[str, Any]]:
    """The plan as the person's lists show it (CLI table, GUI dialog): one row per item."""
    return [{"name": i.speaking_name, "where": i.full_path or i.file_name, "file": i.file_name,
             "size": size_text(i.size_bytes), "what": i.what, "kind": i.kind} for i in plan.items]


__all__ = ["AcceptedDeletion", "AcceptingActor", "DeletionResult", "ACCEPTING_ACTORS", "MODES", "PlanChanged", "accept",
           "accepted_through_registry", "choose", "item_key", "person_actor", "plan_of", "require_person",
           "require_same", "rows", "same_items", "size_text"]
