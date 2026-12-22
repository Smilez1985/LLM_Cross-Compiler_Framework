#!/usr/bin/env python3
"""
Writes the generated part of the manifest Ditto reads, `configs/project_dependencies.yml` (DESIGN, the source
catalogue; decision round 134): the Python packages of `uv.lock`, the Rust crates of `rust/Cargo.lock`, the Python
packages the target templates' Dockerfiles install by name and the GitHub Actions of the workflows, each with its
version, its registry page, its repository and its licence as its registry states them.

    python scripts/dependency_manifest.py            # the lists from the lock files; registry facts for new entries
    python scripts/dependency_manifest.py --offline  # the lists only; known facts kept where name and version match
    python scripts/dependency_manifest.py --check    # exit 1 when the file does not list what the lock files hold

Registry facts come from PyPI's JSON API (`https://pypi.org/pypi/<name>/<version>/json`), crates.io's API
(`https://crates.io/api/v1/crates/<name>`, one request a second, with the framework's user agent as crates.io's
policy asks) and, for an Action, GitHub's REST API where it is reachable; a fact the registry does not give is left
empty, never guessed. It runs on request, never in a build or the CI; the one exception is the weekly dependency update
run (.github/workflows/deps-update.yml), which writes it again after `uv lock --upgrade` (DESIGN round 139).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from orchestrator.Core import project_manifest as pm  # noqa: E402

HEADER = """# ============================================================================
# GENERATED - the Python, Rust, target-image and CI dependencies of the framework, for Ditto to look up
# ============================================================================
# Written by scripts/dependency_manifest.py from uv.lock, rust/Cargo.lock, the target templates' Dockerfiles and the
# workflows; do not edit by hand. Each entry: name, version, where it is used (source), its registry page, its
# repository and its licence as the registry states them ("" where it gives none). The hand-written catalogue of
# projects is configs/project_sources.yml. tests/test_project_manifest.py fails when this file does not list exactly
# what the lock files, the Dockerfiles and the workflows hold.
"""
USER_AGENT = "llmcf-dependency-manifest (+https://github.com/Smilez1985/LLM_Cross-Compiler_Framework)"
REPO_KEYS = ("Source", "Source Code", "Repository", "Code", "GitHub", "Homepage", "Home")


def _get_json(url: str) -> Optional[Dict[str, Any]]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read(4 * 1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, ValueError, TimeoutError, OSError):
        return None


def on_github(url: str) -> bool:
    """Whether an address points to github.com itself, by its parsed host (not a substring of the address)."""
    try:
        return (urlsplit(url).hostname or "").lower() in ("github.com", "www.github.com")
    except ValueError:
        return False


def pypi_facts(name: str, version: str, get: Callable[[str], Optional[Dict[str, Any]]] = _get_json) -> Dict[str, str]:
    data = get(f"https://pypi.org/pypi/{name}/{version}/json") if version != "unpinned" else \
        get(f"https://pypi.org/pypi/{name}/json")
    info = (data or {}).get("info") or {}
    urls = info.get("project_urls") or {}
    repository = next((str(urls[k]) for k in REPO_KEYS if urls.get(k) and on_github(str(urls[k]))), "") or \
        next((str(urls[k]) for k in REPO_KEYS if urls.get(k)), "") or str(info.get("home_page") or "")
    licence = str(info.get("license_expression") or "")
    if not licence:
        short = str(info.get("license") or "").strip()
        licence = short if short and len(short) <= 60 and "\n" not in short else ""
    if not licence:
        classifiers = [c.split("::")[-1].strip() for c in info.get("classifiers") or [] if c.startswith("License ::")]
        licence = ", ".join(classifiers)
    return {"repository": repository, "license": licence}


def crates_facts(name: str, version: str, get: Callable[[str], Optional[Dict[str, Any]]] = _get_json,
                 pause: Callable[[float], None] = time.sleep) -> Dict[str, str]:
    data = get(f"https://crates.io/api/v1/crates/{name}")
    pause(1.0)   # crates.io's crawler policy: at most one request a second
    crate = (data or {}).get("crate") or {}
    licence = next((str(v.get("license") or "") for v in (data or {}).get("versions") or []
                    if isinstance(v, dict) and v.get("num") == version), "")
    return {"repository": str(crate.get("repository") or ""), "license": licence}


def action_facts(name: str, get: Callable[[str], Optional[Dict[str, Any]]] = _get_json) -> Dict[str, str]:
    data = get(f"https://api.github.com/repos/{name}")
    licence = ((data or {}).get("license") or {}).get("spdx_id") or ""
    return {"repository": f"https://github.com/{name}", "license": "" if licence == "NOASSERTION" else str(licence)}


def build(offline: bool, root: Path = ROOT, old_path: Path = pm.DEPENDENCIES,
          get: Callable[[str], Optional[Dict[str, Any]]] = _get_json,
          pause: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """The generated part: the inventory, with the facts of the old file where name and version match and the
    registry's facts for the rest (none offline)."""
    try:
        old = yaml.safe_load(Path(old_path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        old = {}
    kept = {(key, i.get("name"), i.get("version")): i for key in pm.GENERATED_PARTS for i in old.get(key) or []
            if isinstance(i, dict)}
    now = pm.inventory(root)
    out: Dict[str, Any] = {"generated": date.today().isoformat()}

    def facts(key: str, name: str, version: str, fetch: Callable[[], Dict[str, str]]) -> Dict[str, str]:
        before = kept.get((key, name, version))
        if before and (before.get("repository") or before.get("license") or offline):
            return {"repository": str(before.get("repository") or ""), "license": str(before.get("license") or "")}
        return {"repository": "", "license": ""} if offline else fetch()

    out["python"] = [{"name": n, "version": v, "source": "uv.lock", "registry": f"https://pypi.org/project/{n}/{v}/",
                      **facts("python", n, v, lambda n=n, v=v: pypi_facts(n, v, get))} for n, v in now["python"]]
    out["rust"] = [{"name": n, "version": v, "source": "rust/Cargo.lock", "registry": f"https://crates.io/crates/{n}/{v}",
                    **facts("rust", n, v, lambda n=n, v=v: crates_facts(n, v, get, pause))} for n, v in now["rust"]]
    out["target_images"] = [{"name": n, "version": "unpinned", "source": files,
                             "registry": f"https://pypi.org/project/{n}/",
                             **facts("target_images", n, "unpinned", lambda n=n: pypi_facts(n, "unpinned", get))}
                            for n, files in now["target_images"]]
    out["github_actions"] = [{"name": n, "version": v or c, "commit": c, "source": ".github/workflows",
                              "registry": f"https://github.com/marketplace?query={n}",
                              **facts("github_actions", n, v or c, lambda n=n: action_facts(n, get))}
                             for n, v, c in now["github_actions"]]
    return out


def write(data: Dict[str, Any], path: Path = pm.DEPENDENCIES) -> None:
    text = HEADER + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=200)
    Path(path).write_text(text, encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1] if __doc__ else "")
    parser.add_argument("--offline", action="store_true", help="the lists only, no registry is asked")
    parser.add_argument("--check", action="store_true", help="exit 1 when the file does not list what the locks hold")
    args = parser.parse_args(argv)
    if args.check:
        missing = {k: sorted(pm.expected()[k] ^ pm.listed()[k]) for k in pm.GENERATED_PARTS}
        problems = {k: v for k, v in missing.items() if v}
        for key, items in problems.items():
            print(f"{key}: {len(items)} differ, e.g. {items[:5]}")
        return 1 if problems else 0
    write(build(args.offline))
    print(f"Wrote {pm.DEPENDENCIES.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
