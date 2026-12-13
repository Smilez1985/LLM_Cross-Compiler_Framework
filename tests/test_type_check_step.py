"""The type checker ty stays a gate (docs/DESIGN.md, decision round 140): once its findings were fixed down to 0, the CI
job "Types (ty)" runs it over the whole Python code and fails on any finding. These tests keep that job, its exact pin
in the dev group and its settings in pyproject.toml, so the gate cannot be dropped or narrowed without a test failing.
"""

import re
import tomllib

from conftest import REPO_ROOT

CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PYPROJECT = REPO_ROOT / "pyproject.toml"
CHECKED = ("orchestrator", "scripts", "tests", "targets")


def _job(text: str, name: str) -> str:
    """The lines of one job of a workflow, up to the next job at the same indentation."""
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|\Z)", text, re.M | re.S)
    assert match is not None, f"ci.yml has no job {name!r}"
    return match.group(1)


def test_the_ci_runs_ty_and_fails_on_every_finding():
    job = _job(CI.read_text(encoding="utf-8"), "types")
    run = re.search(r"^\s*run: (ty check .*)$", job, re.M)
    assert run is not None, "the job 'types' does not run ty check"
    command = run.group(1)
    assert "--error-on-warning" in command, "a warning must fail the job as well"
    assert "--exit-zero" not in command, "the job must fail on a finding"
    for option in ("--ignore", "--exclude", "--warn"):
        assert option not in command, f"no rule or file is left out on the command line ({option})"
    assert "continue-on-error" not in job, "the job must not be allowed to fail"
    assert "requirements-gui.txt" in job and "requirements-dev.txt" in job, \
        "ty reads the installed packages: the job installs them as the test jobs do"


def test_ty_is_pinned_exactly_in_the_dev_group():
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    pins = [entry for entry in data["dependency-groups"]["dev"] if entry.split("=")[0].strip() == "ty"]
    assert len(pins) == 1 and re.fullmatch(r"ty==\d+\.\d+\.\d+", pins[0]), pins
    exported = (REPO_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert f"\n{pins[0]} \\" in exported, "requirements-dev.txt is not the export of the pinned ty"


def test_ty_checks_the_whole_code_with_its_default_rules():
    settings = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["ty"]
    assert tuple(settings["src"]["include"]) == CHECKED
    assert "exclude" not in settings["src"], "no file is left out"
    assert "rules" not in settings, "no rule is switched off or lowered"
    assert "overrides" not in settings, "no file gets rules of its own"
    assert settings["environment"]["python-version"] == "3.11", "the oldest Python the framework supports"
