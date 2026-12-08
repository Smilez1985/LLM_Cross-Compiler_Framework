"""
The evaluation's stand-ins take every call the real classes take (DESIGN round 140: the type checker found
EvalBuildService.start_build and .log_tail without parameters of BuildService, so a call with for_person or
dataset_sha256 ended in a TypeError inside the evaluation, not in the answer being judged).

For every method a stand-in overrides: each parameter of the real method is there, of the same kind (positional or
keyword-only), and one the real method may leave out has a default in the stand-in too.
"""

import inspect

import pytest

from orchestrator.Core.build_service import BuildService
from orchestrator.evals.ditto_eval import EvalBuildService, RecordingRegistry
from orchestrator.tools.registry import ToolRegistry

STAND_INS = [(EvalBuildService, BuildService), (RecordingRegistry, ToolRegistry)]


def _problems(stand_in: type, real: type):
    found = []
    for name, member in vars(stand_in).items():
        base = getattr(real, name, None)
        if name.startswith("__") or not callable(member) or base is None or not callable(base):
            continue
        mine, theirs = inspect.signature(member), inspect.signature(base)
        if any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in mine.parameters.values()):
            continue   # *args or **kwargs takes what it is given
        for param in theirs.parameters.values():
            if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            own = mine.parameters.get(param.name)
            if own is None:
                found.append(f"{stand_in.__name__}.{name} lacks '{param.name}'")
            elif own.kind != param.kind:
                found.append(f"{stand_in.__name__}.{name}: '{param.name}' is {own.kind.name}, not {param.kind.name}")
            elif param.default is not param.empty and own.default is own.empty:
                found.append(f"{stand_in.__name__}.{name}: '{param.name}' needs a default")
    return found


@pytest.mark.parametrize("stand_in,real", STAND_INS, ids=[s.__name__ for s, _ in STAND_INS])
def test_a_stand_in_takes_every_call_of_the_real_class(stand_in, real):
    assert _problems(stand_in, real) == []


def test_the_rule_sees_a_missing_parameter():
    class Real:
        def run(self, a, *, b=1):
            pass

    class Short(Real):
        def run(self, a):   # ty: ignore[incompatible-method-override] - the mistake the rule must see
            pass
    assert _problems(Short, Real) == ["Short.run lacks 'b'"]
