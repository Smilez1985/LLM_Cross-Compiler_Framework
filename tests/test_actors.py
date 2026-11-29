"""
Who the person is, checked in one place (orchestrator/utils/actors.py; DESIGN, No dead code and no second system; the
maintainer's decision of 2026-11-29): is_person() is true only for "gui" and "cli" and false for anything else,
require_person() raises PermissionError otherwise; the pair is written out nowhere else in orchestrator/ (a type's
Literal[...] and the few sets that mean something else stand below with their reason); the sets that also admit
another actor derive from PERSON_ACTORS; an interrupted build and the trash count the framework's window as no
person.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import REPO_ROOT
from orchestrator.utils.actors import PERSON_ACTORS, is_person, require_person

PACKAGE = REPO_ROOT / "orchestrator"
# A literal of exactly "gui" and "cli" that is not the person check, with its reason.
ALLOWED = {
    ("orchestrator/utils/l10n_maintainer.py", "AUDIENCES"): "the audiences of a text (terminal or window), not an actor",
}


def test_the_person_is_gui_or_cli_and_nothing_else():
    assert PERSON_ACTORS == frozenset({"gui", "cli"})
    assert is_person("gui") and is_person("cli")
    for other in ("ditto", "mcp", "mcp:laptop", "framework", "", "GUI", None, 1, ["gui"], b"cli"):
        assert not is_person(other), other
    assert require_person("cli", "Fetching") == "cli"
    with pytest.raises(PermissionError, match="Fetching a thing is the person's own action"):
        require_person("framework", "Fetching a thing")


def _pairs(path: Path):
    """(line, name) of every tuple, list, set or frozenset literal of exactly the strings "gui" and "cli"."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    literal_slices = {id(n.slice) for n in ast.walk(tree) if isinstance(n, ast.Subscript)
                      and getattr(n.value, "id", getattr(n.value, "attr", "")) == "Literal"}
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for child in ast.walk(node.value) if node.value is not None else ():
                    names[id(child)] = getattr(target, "id", "")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)) and id(node) not in literal_slices:
            values = [e.value for e in node.elts if isinstance(e, ast.Constant)]
            if len(values) == len(node.elts) == 2 and set(values) == {"gui", "cli"}:
                yield node.lineno, names.get(id(node), "")


def test_the_pair_is_written_out_only_in_the_one_place():
    found = []
    for path in PACKAGE.rglob("*.py"):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if rel == "orchestrator/utils/actors.py":
            continue
        for line, name in _pairs(path):
            if (rel, name) not in ALLOWED:
                found.append(f"{rel}:{line} {name or '(inline)'}")
    assert not found, ("the person's channels are written out here; use orchestrator/utils/actors (is_person, "
                       "PERSON_ACTORS): " + ", ".join(found))
    for (rel, name), _reason in ALLOWED.items():
        assert any(n == name for _l, n in _pairs(REPO_ROOT / rel)), f"{rel} {name} no longer exists: take it out"


def test_the_sets_that_mean_more_derive_from_the_one():
    from orchestrator.Core import deletion
    from orchestrator.remote import pairing
    from orchestrator.utils import notice_store
    assert deletion.ACCEPTING_ACTORS == PERSON_ACTORS | {"framework"}
    assert deletion.person_actor("framework") and not deletion.person_actor("mcp")
    assert set(pairing.PERSON_CHANNELS) == set(notice_store.VIA) == set(PERSON_ACTORS)


def test_an_interrupted_build_counts_the_framework_window_as_no_person(tmp_path, monkeypatch):
    from orchestrator.Core import interrupted_build as ib
    item = SimpleNamespace(build_id="b1", label="a build")
    monkeypatch.setattr(ib, "kept_build", lambda cache, build_id: item)
    monkeypatch.setattr(ib, "record_pending", lambda state, it, actor: None)
    for actor in ("framework", "ditto", "mcp:laptop"):
        with pytest.raises(ib.InterruptedBuildError) as raised:
            ib.decide(None, tmp_path, "b1", "continue", actor, state_dir=tmp_path)
        assert raised.value.code == "needs_person"
    with pytest.raises(ib.InterruptedBuildError) as raised:
        ib.require_person("framework")
    assert raised.value.code == "needs_person"
    ib.require_person("gui")   # the person passes
