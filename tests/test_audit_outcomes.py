"""Every outcome the framework gives the audit log is one the log takes (orchestrator/tools/audit.OUTCOMES).

The log refuses an unknown outcome. A deletion that is recorded first then never happens, and where a failed write is
only logged the entry is missing for good. The tests' own logs take any word, so a wrong one shows only here: this reads
the source, follows an outcome that a function takes as a parameter to that function's callers, and names what it cannot
follow, so a new place is looked at."""

import ast
from pathlib import Path
from typing import get_args

import pytest

from orchestrator.Core.mojo.repairs.model import RepairClass
from orchestrator.runtime.bundle import harness_report
from orchestrator.tools.audit import OUTCOMES, REPAIR_CLASSES, AuditLog
from orchestrator.utils.actors import confirm_channel

ROOT = Path(__file__).resolve().parents[1] / "orchestrator"
# The methods other modules record through -> where their outcome stands.
RECORDERS = {"record": 4, "record_event": 3, "refuse": 3, "record_job_end": 3}

# Outcomes that are no words in the source at that place: file, expression -> the words it can be.
FOLLOWED = {
    ("runtime/bundle/harness_run.py", "rep.outcome"): {"done", "findings", "failed"},
    ("tools/local_files.py", "f'folder_{action}'"): {"folder_added", "folder_removed"},
    ("utils/next_steps/__init__.py", "{'done': 'ok', 'cancelled': 'cancelled'}.get(result.state, 'error')"):
        {"ok", "cancelled", "error"},
    # handed on as a function to a service's own thread; its words are its module's, checked by the tests of it
    ("store_service/secret_store.py", "outcome"): {"ok", "error"},
    ("tools/job_audit.py", "done(result or {})"): {"ok", "error"},   # how a tool's job says it ended
    # the bodies of RECORDERS: the words are their callers'
    ("Core/acp_hosts.py", "outcome"): set(),
    ("tools/registry.py", "outcome"): set(),
}


def _argument(call, name, position):
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    if position is None or len(call.args) <= position or any(isinstance(a, ast.Starred)
                                                             for a in call.args[:position + 1]):
        return None
    return call.args[position]


class Outcomes:
    """The outcomes one module gives a log: (line, word), and (line, expression) for what is no word."""

    def __init__(self, tree):
        self.tree, self.words, self.open, self._seen = tree, set(), set(), set()
        self.functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        self.calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        for call in self.calls:
            if isinstance(call.func, ast.Attribute) and call.func.attr in RECORDERS:
                outcome = _argument(call, "outcome", RECORDERS[call.func.attr])   # another record() has fewer arguments
                if outcome is not None:
                    self.read(call, outcome)

    def read(self, call, value):
        if isinstance(value, ast.Constant):
            if isinstance(value.value, str):
                self.words.add((call.lineno, value.value))
        elif isinstance(value, ast.IfExp):
            self.read(call, value.body)
            self.read(call, value.orelse)
        elif isinstance(value, ast.BoolOp):
            for part in value.values:
                self.read(call, part)
        elif not (isinstance(value, ast.Name) and self._follow(call, value.id)):
            self.open.add((call.lineno, ast.unparse(value)))

    @staticmethod
    def _assigned(assignment, name):
        """What `name` gets: the value, or its part of `name, other = value, other_value`."""
        for target in assignment.targets:
            if isinstance(target, ast.Name) and target.id == name:
                yield assignment.value
            elif isinstance(target, ast.Tuple):
                for i, part in enumerate(target.elts):
                    if isinstance(part, ast.Name) and part.id == name:
                        yield assignment.value.elts[i] if isinstance(assignment.value, ast.Tuple) else assignment.value

    def _follow(self, call, name):
        around = [f for f in self.functions if f.lineno <= call.lineno <= (f.end_lineno or f.lineno)]
        if not around:
            return False
        function = max(around, key=lambda f: f.lineno)
        if (function.lineno, name) in self._seen:
            return True
        positional = [a.arg for a in function.args.args]
        if name in positional + [a.arg for a in function.args.kwonlyargs]:
            position = positional.index(name) - (positional[0] in ("self", "cls")) if name in positional else None
            given = [(c, _argument(c, name, position)) for c in self.calls
                     if function.name in (getattr(c.func, "id", None), getattr(c.func, "attr", None))]
        else:
            given = [(call, value) for n in ast.walk(function) if isinstance(n, ast.Assign)
                     for value in self._assigned(n, name)]
        given = [(c, value) for c, value in given if value is not None]
        if not given:
            return False
        self._seen.add((function.lineno, name))
        for c, value in given:
            self.read(c, value)
        return True


def _modules():
    for path in sorted(ROOT.rglob("*.py")):
        yield path.relative_to(ROOT).as_posix(), Outcomes(ast.parse(path.read_text(encoding="utf-8")))


def test_every_outcome_in_the_source_is_one_the_log_takes():
    unknown, not_followed, used, count = [], [], set(), 0
    for name, found in _modules():
        count += len(found.words)
        unknown += [f"{name}:{line} {word!r}" for line, word in sorted(found.words) if word not in OUTCOMES]
        for line, expression in sorted(found.open):
            if (name, expression) in FOLLOWED:
                used.add((name, expression))
            else:
                not_followed.append(f"{name}:{line} {expression}")
    assert count > 100, "the search found the calls"
    assert unknown == [], "the audit log refuses these: add them to tools/audit.OUTCOMES"
    assert not_followed == [], "say in FOLLOWED which words these can be"
    assert used == set(FOLLOWED), "no longer in the source"
    assert set().union(*FOLLOWED.values()) <= OUTCOMES


def test_the_search_finds_a_wrong_word_behind_a_parameter_and_a_choice():
    found = Outcomes(ast.parse(
        "def note(log, outcome):\n    log.record('a', 'b', 'c', 'd', outcome)\n"
        "def end(log, ok, other):\n    state = 'fine' if ok else 'broken'\n    note(log, state)\n"
        "    note(log, other.x)\n"))
    assert {word for _, word in found.words} == {"fine", "broken"} and {e for _, e in found.open} == {"other.x"}


def test_what_a_harness_reports_is_an_outcome_of_the_log():
    from orchestrator.runtime.bundle.harness import OUTCOMES as NAMED
    words = {harness_report._outcome(code, {0: "done", 3: "findings"}) for code in (0, 3, 9, None)}
    assert set(NAMED) <= words <= FOLLOWED[("runtime/bundle/harness_run.py", "rep.outcome")]


def test_the_log_takes_every_outcome_and_says_when_it_refuses_an_unknown_one(tmp_path, caplog):
    log = AuditLog(tmp_path / "audit.db", key=b"k" * 32)
    for outcome in sorted(OUTCOMES):
        assert log.record("cli", "a_tool", "framework", "person", outcome)
    assert log.verify() is None
    with pytest.raises(ValueError, match="unknown audit outcome"):
        log.record("cli", "a_tool", "framework", "person", "went_well")
    assert "refused an entry of a_tool" in caplog.text, "a caller that goes on without the entry cannot hide it"


def test_a_repair_a_pinned_key_and_a_standing_yes_are_recorded(tmp_path):
    assert REPAIR_CLASSES == set(get_args(RepairClass))
    log = AuditLog(tmp_path / "audit.db", key=b"k" * 32)
    assert log.record("cli", "host_key_trusted", "external", "ask", "ok", extra={"answer": "pinned"})
    for via, channel in (("gui", "framework-gui"), ("cli", "framework-cli"), ("tool", "framework"),
                         ("deploy", "framework"), ("", "framework")):
        assert confirm_channel(via) == channel
        assert log.record("framework", "board_clock", "external", "ask", "ok", extra={"confirm_channel": channel})


def test_only_one_place_makes_the_channel_s_name():
    made = [path.relative_to(ROOT).as_posix() for path in sorted(ROOT.rglob("*.py"))
            if 'f"framework-{' in path.read_text(encoding="utf-8")]
    assert made == ["utils/actors.py"]


def test_every_stand_in_for_the_log_takes_only_what_the_log_takes():
    loose = []
    for path in sorted(Path(__file__).parent.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.FunctionDef) and node.name == "record" and node.args.args
                    and node.args.args[0].arg == "self"):
                continue
            names = [a.arg for a in node.args.args[1:]]
            log = names[:2] == ["actor", "tool"] or (not names and node.args.vararg is not None)
            if log and not isinstance(node.body[0], ast.Raise) and "taken(" not in ast.unparse(node):
                loose.append(f"{path.name}:{node.lineno}")
    assert loose == [], "call tests/audit_double.taken() first"
