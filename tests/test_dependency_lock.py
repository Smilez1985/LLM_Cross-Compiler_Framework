"""The dependency lock (sixth round, decision 14): pyproject.toml in PEP 621 form, uv.lock instead of poetry.lock, and
the hash-pinned exports requirements.txt, requirements-gui.txt (with the optional extra 'gui', PySide6; DESIGN
round 11, A3) and requirements-dev.txt that the installers and the CI install from.

These checks need no uv and no network: they read the files. The CI job "Lock files" runs uv itself."""

import re
import tomllib
from collections import defaultdict

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from conftest import REPO_ROOT

PROJECT = "llm-cross-compiler-framework"


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pyproject() -> dict:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def lock() -> dict:
    return tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))


def exported(name: str) -> dict:
    """{(package, version): hashes} of an exported requirements file."""
    pins, current = {}, None
    for line in (REPO_ROOT / name).read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;\\]+)", line)
        if match:
            current = (norm(match.group(1)), match.group(2))
            assert current not in pins, f"{name}: {current} twice"
            pins[current] = set()
        elif current is not None:
            pins[current] |= set(re.findall(r"--hash=sha256:([0-9a-f]{64})", line))
    return pins


def locked_closure(data: dict, roots) -> set:
    """Every (package, version) uv.lock reaches from `roots` (markers ignored: the exports keep every platform)."""
    packages = defaultdict(list)
    for package in data["package"]:
        packages[norm(package["name"])].append(package)
    seen, todo = set(), [(norm(r["name"]), tuple(r.get("extra", ()))) for r in roots]
    while todo:
        name, extras = todo.pop()
        for package in packages[name]:
            edges = list(package.get("dependencies", []))
            for extra in extras:
                edges += package.get("optional-dependencies", {}).get(extra, [])
            key = (name, package["version"])
            fresh = key not in seen
            seen.add(key)
            if fresh or extras:
                todo += [(norm(d["name"]), tuple(d.get("extra", ()))) for d in edges]
    return seen


def project_entry(data: dict) -> dict:
    return next(p for p in data["package"] if p["name"] == PROJECT)


def artifact_hashes(data: dict) -> dict:
    hashes = defaultdict(set)
    for package in data["package"]:
        for artifact in package.get("wheels", []) + ([package["sdist"]] if "sdist" in package else []):
            hashes[(norm(package["name"]), package["version"])].add(artifact["hash"].split(":", 1)[1])
    return hashes


def test_pyproject_is_pep621_and_poetry_is_gone():
    data = pyproject()
    assert "poetry" not in data.get("tool", {}) and "poetry" not in data["build-system"]["build-backend"]
    project = data["project"]
    assert project["name"] == PROJECT and project["requires-python"] == ">=3.11,<3.15"
    assert project["scripts"] == {"llm-gui": "orchestrator.main:main", "llm-cli": "orchestrator.cli:cli",
                                  "llmcf": "orchestrator.cli:cli"}
    assert {norm(Requirement(r).name) for r in data["dependency-groups"]["dev"]} == {
        "pytest", "pytest-xdist", "ruff", "bandit", "pip-audit", "shellcheck-py", "actionlint-py", "vulture",
        "pyrage-stubs", "ty"}
    # PySide6 is the optional extra 'gui' (A3): the base install, the CLI and the MCP server run without Qt
    assert {norm(Requirement(r).name) for r in project["optional-dependencies"]["gui"]} == {"pyside6-essentials"}
    assert not [r for r in project["dependencies"] if norm(Requirement(r).name).startswith(("pyside6", "shiboken6"))]
    assert not (REPO_ROOT / "poetry.lock").exists()
    assert not (REPO_ROOT / "Docker Setup" / "pyproject.toml").exists(), "the stale copy must not come back"


# The exact pins: pyrage encrypts and decrypts user data (DESIGN round 65); the type checker ty, a dev tool whose new
# release can add findings that fail the CI job "Types (ty)" (DESIGN round 140).
EXACT_PINS = {"pyrage", "ty"}
# 0.x packages whose minor release breaks (the range ends before the next minor), each with its reason in pyproject.
MINOR_CAPPED = {"fastembed", "qdrant-edge-py", "ruff", "shellcheck-py", "uv"}


def all_requirements(data: dict) -> list:
    project = data["project"]
    return [Requirement(r) for r in project["dependencies"] + [d for g in data["dependency-groups"].values() for d in g]
            + [s for specs in project.get("optional-dependencies", {}).values() for s in specs]]


def test_every_dependency_is_a_range_up_to_the_next_major_and_only_pyrage_and_ty_are_exact():
    """Round 65: no pins on old versions. Each dependency has a lower bound (the tested version) and an upper bound
    below the next major (below the next minor for the 0.x packages that break in a minor release); uv then takes the
    newest version inside it (the lock, the scheduled update run and every installer run). Only pyrage stays exact, and
    the dev tool ty (round 140)."""
    for req in all_requirements(pyproject()):
        name, specs = norm(req.name), list(req.specifier)
        if name in EXACT_PINS:
            assert [s.operator for s in specs] == ["=="], f"{name} stays an exact pin"
            continue
        ops = {s.operator: s.version for s in specs}
        assert set(ops) == {">=", "<"}, f"{name}: a range >=tested,<next major, not {req.specifier}"
        low = [int(x) for x in ops[">="].split(".")]
        high = [int(x) for x in ops["<"].split(".")]
        if name in MINOR_CAPPED:
            assert low[0] == 0 and high == [0, low[1] + 1], f"{name}: 0.x, the range ends before the next minor"
        else:
            assert len(high) == 1 and high[0] > low[0], f"{name}: the upper bound is a next major, not {ops['<']}"
        assert "==" not in str(req.specifier) and "~=" not in str(req.specifier), name


def test_the_lock_takes_versions_inside_the_ranges():
    data, locked = pyproject(), {}
    for package in lock()["package"]:
        locked.setdefault(norm(package["name"]), []).append(package["version"])
    for req in all_requirements(data):
        versions = locked.get(norm(req.name), [])
        assert versions and all(req.specifier.contains(v, prereleases=True) for v in versions), (req, versions)


def test_the_cooldown_is_five_days_in_pyproject_and_in_the_lock():
    """Round 65: uv takes only versions uploaded at least 5 days ago, set once in pyproject.toml ([tool.uv]
    exclude-newer, a relative value: uv computes now minus 5 days in UTC at every lock), so `uv lock --upgrade`, the
    scheduled update run, the installers' fresh resolve and `uv lock --check` all keep it. A dated per-package entry
    is a version taken inside its cooldown on purpose; the lock records the same."""
    from datetime import datetime

    uv = pyproject()["tool"]["uv"]
    assert uv["exclude-newer"] == "5 days"
    options = lock()["options"]
    assert options["exclude-newer-span"] == "P5D"
    exceptions = uv.get("exclude-newer-package", {})
    assert options.get("exclude-newer-package", {}) == exceptions
    for name, stamp in exceptions.items():
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", stamp), (name, stamp)
        datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def test_uv_lock_was_made_from_this_pyproject():
    """What `uv lock --check` checks, without uv: the lock records the same requirements as pyproject.toml."""
    data, project = lock(), pyproject()
    assert SpecifierSet(data["requires-python"]) == SpecifierSet(project["project"]["requires-python"])
    metadata = project_entry(data)["metadata"]

    def as_set(entries):
        return {(norm(e["name"]), SpecifierSet(e.get("specifier", ""))) for e in entries}

    def wanted(specs):
        return {(norm(Requirement(s).name), Requirement(s).specifier) for s in specs}

    extras = project["project"].get("optional-dependencies", {})
    assert as_set(metadata["requires-dist"]) == wanted(project["project"]["dependencies"]).union(
        *(wanted(specs) for specs in extras.values()))
    assert sorted(metadata.get("provides-extras", [])) == sorted(extras)
    assert sorted(metadata["requires-dev"]) == sorted(project["dependency-groups"]) == ["dev", "resolve"]
    for group, specs in project["dependency-groups"].items():
        assert as_set(metadata["requires-dev"][group]) == wanted(specs), group


def test_exports_pin_exactly_what_uv_lock_pins_with_its_hashes():
    data = lock()
    entry, hashes = project_entry(data), artifact_hashes(data)
    for name, roots in (("requirements.txt", entry["dependencies"]),
                        ("requirements-gui.txt", entry["dependencies"] + entry["optional-dependencies"]["gui"]),
                        ("requirements-dev.txt", entry["dev-dependencies"]["dev"]),
                        ("requirements-resolve.txt", entry["dev-dependencies"]["resolve"])):
        pins = exported(name)
        assert set(pins) == locked_closure(data, roots), f"{name} is not the export of uv.lock"
        for pin, listed in pins.items():
            assert listed, f"{name}: {pin} has no hash, so pip would not check it"
            assert listed <= hashes[pin], f"{name}: {pin} lists a file uv.lock does not know"


def test_exports_say_how_they_are_made():
    for name, scope in (("requirements.txt", "--no-dev"), ("requirements-gui.txt", "--no-dev --extra gui"),
                        ("requirements-dev.txt", "--only-group dev"),
                        ("requirements-resolve.txt", "--only-group resolve")):
        head = (REPO_ROOT / name).read_text(encoding="utf-8").splitlines()[:2]
        assert head[0] == "# This file was autogenerated by uv via the following command:"
        assert head[1].startswith("#    uv export --frozen --format requirements-txt") and scope in head[1]
        assert "--no-emit-project" in head[1] and head[1].endswith(f"-o {name}")
        assert ("--extra" in head[1]) == (name == "requirements-gui.txt")
    assert not [pin for pin in exported("requirements.txt") if pin[0].startswith(("pyside6", "shiboken6"))], \
        "the base export has no Qt"


def test_installers_install_only_hash_pinned_exports():
    """Round 65: the newest compatible set, resolved fresh and exported with hashes (scripts/fresh_deps.py), or the
    tested export of this checkout when that fails. The desktop installers install the GUI too (requirements-gui.txt,
    A3); install.sh --headless (a server, the framework image without --gui) installs requirements.txt, without Qt.
    Each from a hash-pinned export only, and
    nothing else: no "pip install --upgrade pip", which fetched the newest pip without a checksum (round 23, item 3:
    the installers download nothing unchecked; the venv keeps the pip that comes with Python)."""
    for name in ("install.sh", "install.bat"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        installs = re.findall(r"pip(?:\.exe)?\"?\)? install [^\r\n|>]*", text.replace("$Pip", "pip"))
        # --no-deps: the export is complete (every package, every hash), so pip installs exactly that set and does not
        # resolve again. The one install takes a file argument ("$3" in install.sh, $ReqFile in install.bat): the
        # fresh export or the tested one, both with hashes (round 65).
        assert len(installs) == 1 and re.search(r'--require-hashes --no-deps -r ("\$3"|\$ReqFile)', installs[0]), \
            (name, installs)
        assert "requirements-gui.txt" in text, f"{name} installs the GUI"
    sh = (REPO_ROOT / "install.sh").read_text(encoding="utf-8")
    assert re.findall(r"\bvenv_from \"[^\"]+\"", sh) == ['venv_from "$FRESH_REQUIREMENTS"',
                                                         'venv_from "$INSTALL_DIR/$REQUIREMENTS"']
    bat = (REPO_ROOT / "install.bat").read_text(encoding="utf-8")
    assert re.findall(r"\bInstall-Venv \$\w+", bat) == ["Install-Venv $FreshFile", "Install-Venv $TestedFile"]
    # the fresh file is only what fresh_deps.py resolve wrote: uv export with hashes, after pip-audit
    assert 'FRESH_REQUIREMENTS="$work/requirements-fresh.txt"' in sh and "--out $FreshFile" in bat
    assert re.search(r'REQUIREMENTS="requirements\.txt"', (REPO_ROOT / "install.sh").read_text(encoding="utf-8")), \
        "install.sh --headless installs the base export"


def test_pillow_needs_no_override_since_fastembed_allows_pillow_13():
    """fastembed up to 0.9.0 capped Pillow below 13, and pyproject.toml overrode that cap so the advisories fixed in
    Pillow 13 were gone. fastembed 0.9.1 allows Pillow 13 itself, so the override went: the lock keeps Pillow 13 or
    newer on fastembed's own requirement, and no [tool.uv] override-dependencies come back without a reason here.
    The one override with its reason: Soup Sieve only from Python 3.11.5 on, 4.0 or newer (CVE-2026-126190 in every
    older version; checked in tests/test_no_css_selectors.py)."""
    import importlib.metadata as metadata

    assert pyproject().get("tool", {}).get("uv", {}).get("override-dependencies", []) == \
        ["soupsieve>=4.0 ; python_full_version >= '3.11.5'"], "a new override needs its own reason and check here"
    locked = {norm(p["name"]): p["version"] for p in lock()["package"] if p.get("source", {}).get("registry")}
    assert int(locked["pillow"].split(".")[0]) >= 13
    try:
        requires = metadata.requires("fastembed") or []
    except metadata.PackageNotFoundError:
        return
    caps = [Requirement(r) for r in requires if norm(Requirement(r).name) == "pillow"]
    assert all(locked["pillow"] in c.specifier for c in caps), "fastembed caps the locked Pillow again"


def test_the_installers_and_workflows_install_the_export_without_resolving_again():
    """The override only holds when pip installs the complete export as it is (--no-deps), not resolving again: every
    pip install of requirements.txt, requirements-gui.txt (the base plus the extra 'gui') or requirements-dev.txt in
    the workflows, also the lint, security and headless jobs."""
    export = r"requirements(?:-gui|-dev)?\.txt"
    for name in (".github/workflows/ci.yml", ".github/workflows/retrieval-eval.yml",
                 ".github/workflows/security.yml", "scripts/community_repo/validate-contribution.yml"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        lines = re.findall(rf"pip install [^\n]*-r \S*{export}[^\n]*", text)
        assert lines, name
        for line in lines:
            assert "--no-deps" in line, (name, line)
        if name != ".github/workflows/security.yml":   # its jobs install only the dev tools
            assert re.search(r"pip install [^\n]*requirements\.txt", text), name   # the runtime export itself
    ci = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert re.search(r"pip install --no-deps -r requirements-gui\.txt", ci), "the test jobs install the GUI extra"
    assert re.search(r"pip install --no-deps -r requirements\.txt", ci), "the headless job installs the base export"
