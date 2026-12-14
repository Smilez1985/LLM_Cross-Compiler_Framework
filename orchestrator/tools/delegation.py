#!/usr/bin/env python3
"""
The shared vocabulary of delegations (design "Delegation, chat panel and hybrid", section 3.6; work package WP1).

A delegation ("Vollmacht") is the person's release that lets an AI answer some of its own routine questions itself.
Only the person creates or revokes one, in the GUI or at a terminal, never over MCP. This module holds what the other
parts already rely on before the delegation engine exists: the id format the audit log, the feed and the approvals
share, how a tool's scope is declared, and the tools no delegation ever covers. The delegation record, its groups,
durations and the scope of every tool follow with the delegation work package (WP11); nothing here lets an AI answer
anything yet.
"""

import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, FrozenSet, Literal, Optional

# d_<16 hex>: the id of a delegation, as the audit log (`confirm_channel: delegation:<id>`, field `delegation`), the
# feed's references and the approval records name it.
DELEGATION_ID_RE = r"^d_[0-9a-f]{16}$"
_DELEGATION_ID = re.compile(DELEGATION_ID_RE)

# Who may answer a question about a tool: "delegable" (an AI under a live delegation, only without a security or legal
# warning), "person" (always the person), "no_question" (the tool never asks, e.g. reading or stopping one's own work).
WHO = ("delegable", "person", "no_question")


def delegation_id_ok(value: Any) -> bool:
    """Whether `value` is a delegation id (d_<16 hex>)."""
    return isinstance(value, str) and bool(_DELEGATION_ID.fullmatch(value))


@dataclass(frozen=True)
class ToolScope:
    """How a delegation may cover one tool. `when(input, facts)` returns a reason when this call is not covered (for
    example "not when its facts carry a deletion"), None when it is; `reason` says in plain words why a tool stays with
    the person (the "Always stays with you" list)."""
    who: Literal["delegable", "person", "no_question"]
    group: str = ""
    shared_ok: bool = False      # may the shared stdio caller "mcp" get it
    when: Optional[Callable[[Any, Any], Optional[str]]] = None
    reason: str = ""

    def __post_init__(self):
        if self.who not in WHO:
            raise ValueError(f"unknown scope {self.who!r} (one of {', '.join(WHO)})")
        if self.who == "delegable" and not self.group:
            raise ValueError("a delegable tool belongs to a delegation group")


# Never covered by a delegation, whatever a delegation lists: answering a question (an AI never answers its own
# delegation away), signing a pack with the person's key and deleting (round 5 f: the person confirms every deletion
# in the framework's own window).
NEVER_DELEGATE: FrozenSet[str] = frozenset({"answer_approval", "export_pack", "delete_artifact", "remove_pack",
                                            "bundle_deploy",    # a board bundle: the person decides each deploy
                                            "upstream_pull_request",   # public, in the person's GitHub account
                                            "propose_knowledge_correction"})   # what is stored: the person decides

# The scope of each tool (WP11 fills it for every tool that is not a read tool, and the registry refuses a tool without
# one from then on). Until then an entry is only read to check that a tool which deletes is the person's alone.
DELEGATION_SCOPE: Dict[str, ToolScope] = {
    # M6 makes harmless repairs delegable: ToolScope("delegable", group="repairs", when=<repair_class is delegable>)
    "run_mojo_miracle": ToolScope("person", reason="repairs: you answer every Mojo Miracle question until the "
                                                   "delegation group for harmless repairs exists"),
    "delete_artifact": ToolScope("person", reason="deleting: you confirm every deletion in the framework's own "
                                                  "window, with every item listed"),
    "remove_pack": ToolScope("person", reason="deleting: you confirm every uninstall in the framework's own "
                                                 "window, with every item listed"),
    "bundle_deploy": ToolScope("person", reason="a board bundle: you confirm every deploy to a board in the "
                                                "framework's own window"),
    "propose_knowledge_correction": ToolScope("person", reason="a correction of what is stored: you decide every "
                                                               "change of the knowledge base or the archive in the "
                                                               "framework's own window"),
    "upstream_pull_request": ToolScope("person", reason="a pull request upstream: you confirm every step (fork, "
                                                        "push, open) in the framework's own window; it is public and "
                                                        "in your GitHub account's name"),
}


def ai_view(facts: Any) -> Dict[str, Any]:
    """What an AI gets of the facts behind a question (design 4.4, the AI projection; work package WP4): the consequence
    as rendered, the warnings as code, kind, English text and (for situation warnings) the rule for answering, the
    numbers the facts catalogue names for the tool, every fact except those only the person sees (a login with its
    address, a full path), external facts wrapped as untrusted data, and the deletion plan by label, kind and size.
    Never the bound values, never a person-only fact."""
    from orchestrator.tools.facts_catalog import NUMBER_KEYS, WARNINGS
    from orchestrator.utils.untrusted import wrap_untrusted
    if facts is None:
        return {}
    tool = str(getattr(facts, "tool", "") or "")
    stable, volatile = NUMBER_KEYS.get(tool, (frozenset(), frozenset()))
    allowed = set(stable) | set(volatile)
    lines = []
    for fact in getattr(facts, "facts", ()) or ():
        if getattr(fact, "person_only", False):
            continue
        value = wrap_untrusted(fact.value, fact.source) if fact.source else fact.value
        lines.append({"label": fact.label, "value": value})
    warnings = []
    for w in getattr(facts, "warnings", ()) or ():
        spec = WARNINGS.get(w.code)
        row = {"code": w.code, "kind": w.kind, "ai_text": w.ai_text()}
        if spec is not None and w.kind == "situation" and spec.ai_rule:
            row["ai_rule"] = spec.ai_rule
        warnings.append(row)
    view: Dict[str, Any] = {"tool": tool, "consequence": facts.consequence, "warnings": warnings,
                            "numbers": {k: v for k, v in (facts.numbers or {}).items() if k in allowed},
                            "facts": lines}
    plan = getattr(facts, "deletion", None)
    if plan is not None:
        view["deletion"] = plan.ai_view()
    return view


__all__ = ["DELEGATION_ID_RE", "DELEGATION_SCOPE", "NEVER_DELEGATE", "ToolScope", "WHO", "ai_view", "delegation_id_ok"]
