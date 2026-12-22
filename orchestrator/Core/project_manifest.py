#!/usr/bin/env python3
"""
The manifest of every external project the framework uses, fetches or learns from, as Ditto reads it (DESIGN, the
source catalogue; decision round 134).

Two parts:
- the hand-written catalogue `configs/project_sources.yml`: every project with its repository, the version the framework
  refers to, its links (the documentation's `docs_*` and every other address it names: a client's repository, a model
  zoo) and its licence, by section; and the entries of the developer reference `configs/detailed_project_sources.yml`
  the catalogue does not hold (section `reference.<section>`);
- the generated part `configs/project_dependencies.yml`: the Python packages of `uv.lock`, the Rust crates of
  `rust/Cargo.lock`, the Python packages the target templates' Dockerfiles install and the GitHub Actions of the CI,
  each with its version, its registry page, its repository and its licence as the registry states them (written by
  `scripts/dependency_manifest.py` on request, never in a build).

`search(query)` finds entries by the words of the query in their name, section, note and repository, the hand-written
ones first on a tie; `entry(name)` finds one by its name. `inventory(root)` reads what the lock files, the Dockerfiles
and the workflows hold now, for the script and for the test that keeps the generated part complete. Nothing here
reaches the network.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Set, Tuple, TypedDict, get_args
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "configs" / "project_sources.yml"
DEPENDENCIES = ROOT / "configs" / "project_dependencies.yml"
REFERENCE = ROOT / "configs" / "detailed_project_sources.yml"
SKIPPED_SECTIONS = ("metadata", "notes", "models", "tiny_models")     # not projects (the model suggestions have ids)
Part = Literal["catalogue", "python", "rust", "target image", "github action"]
PARTS = get_args(Part)
TARGET_DOCKERFILES = ("targets/_template/Dockerfile", "targets/_template/Dockerfile.gpu")
_WORD = re.compile(r"[a-z0-9][a-z0-9._+-]*")
_GITHUB = re.compile(r"(?<![A-Za-z0-9.-])github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
_ACTION = re.compile(r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(/[A-Za-z0-9_./-]+)?@([0-9a-f]{40})(?:\s*#\s*(\S+))?")


@dataclass
class Project:
    """One entry of the manifest."""
    name: str
    part: Part
    section: str = ""               # the catalogue's section ("" for the generated part)
    repository: str = ""
    version: str = ""
    links: Dict[str, str] = field(default_factory=dict)     # key: address (documentation and other addresses)
    license: str = ""
    status: str = ""                # the catalogue's integration_status
    note: str = ""
    registry: str = ""              # the package's page at its registry (generated part)
    ai_pull_requests: str = ""      # the catalogue's stance on AI pull requests: allowed, refused, not stated ("")
    ai_pull_requests_source: str = ""   # where the project says it

    def words(self) -> Dict[str, Set[str]]:
        return {"name": set(_WORD.findall(self.name.lower().replace("_", "-"))) | {self.name.lower()},
                "repo": set(_WORD.findall(self.repository.lower().replace("/", " "))),
                "section": set(_WORD.findall(self.section.lower().replace("_", " ").replace(".", " "))),
                "text": set(_WORD.findall(self.note.lower()))}

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "part": self.part, "section": self.section, "repository": self.repository,
                "version": self.version, "links": dict(self.links), "license": self.license, "status": self.status,
                "note": self.note, "registry": self.registry}

    def lines(self) -> List[str]:
        head = f"{self.name} ({self.part}{', ' + self.section if self.section else ''})"
        out = [head, f"  repository: {self.repository or '-'}", f"  version: {self.version or '-'}",
               f"  licence: {self.license or 'not stated'}"]
        out += [f"  {key}: {url}" for key, url in self.links.items()]
        if self.registry:
            out.append(f"  registry: {self.registry}")
        if self.status:
            out.append(f"  status: {self.status}")
        if self.note:
            out.append(f"  note: {self.note}")
        return out


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def on_github(url: str) -> bool:
    """Whether an address points to github.com itself: its parsed host, never a part of the text (a longer host name or
    a path that only contains "github.com/" is another site)."""
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    return host in ("github.com", "www.github.com")


def _is_address(value: Any) -> bool:
    return isinstance(value, str) and value.strip().startswith(("https://", "http://"))


def load_catalogue(path: Path = CATALOGUE, prefix: str = "") -> List[Project]:
    """Every entry of the hand-written catalogue that names a repository or a link (`prefix` goes before each
    section)."""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    out: List[Project] = []

    def walk(section: str, name: str, entry: Any) -> None:
        if not isinstance(entry, dict):
            return
        repository = _text(entry.get("repo_url")) or (_text(entry.get("url")) if on_github(_text(entry.get("url")))
                                                       else "")
        links = {str(k): _text(v) for k, v in entry.items()
                 if k not in ("repo_url", "ai_pull_requests_source") and _is_address(v) and _text(v) != repository}
        if repository or links:
            out.append(Project(name, "catalogue", prefix + section, repository, _text(entry.get("commit")),
                               links, _text(entry.get("license")), _text(entry.get("integration_status")),
                               _text(entry.get("note")),
                               ai_pull_requests=_text(entry.get("ai_pull_requests")),
                               ai_pull_requests_source=_text(entry.get("ai_pull_requests_source"))))
        for key, value in entry.items():
            if isinstance(value, dict):
                walk(f"{section}.{name}", str(key), value)   # the vendor stays in it: hardware_targets.rockchip

    for section, body in (data.items() if isinstance(data, dict) else []):
        if section in SKIPPED_SECTIONS or not isinstance(body, dict):
            continue
        for name, entry in body.items():
            walk(str(section), str(name), entry)
    return out


GENERATED_PARTS: Dict[str, Part] = {"python": "python", "rust": "rust", "target_images": "target image",
                                   "github_actions": "github action"}


def load_dependencies(path: Path = DEPENDENCIES) -> List[Project]:
    """The generated part (empty when it was not written yet)."""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    out = []
    for key, part in GENERATED_PARTS.items():
        for item in data.get(key) or [] if isinstance(data, dict) else []:
            if isinstance(item, dict) and _text(item.get("name")):
                out.append(Project(_text(item.get("name")), part, "", _text(item.get("repository")),
                                   _text(item.get("version")), {}, _text(item.get("license")), "",
                                   _text(item.get("source")), _text(item.get("registry"))))
    return out


def load_reference(path: Path = REFERENCE, catalogue: Optional[List[Project]] = None) -> List[Project]:
    """The entries of the developer reference that add something: a name, a repository or an address the catalogue
    does not hold."""
    known = catalogue if catalogue is not None else load_catalogue()
    repos = {repo_key(p.repository) for p in known if repo_key(p.repository)}
    names = {p.name.lower() for p in known}
    addresses = {url for p in known for url in [p.repository, *p.links.values()] if url}
    return [p for p in load_catalogue(path, prefix="reference.")
            if p.name.lower() not in names and (not repo_key(p.repository) or repo_key(p.repository) not in repos)
            and not {url for url in [p.repository, *p.links.values()] if url} <= addresses]


def all_projects(catalogue: Path = CATALOGUE, dependencies: Path = DEPENDENCIES,
                 reference: Path = REFERENCE) -> List[Project]:
    known = load_catalogue(catalogue)
    return known + load_reference(reference, known) + load_dependencies(dependencies)


def search(query: str, limit: int = 10, projects: Optional[List[Project]] = None) -> List[Project]:
    """The entries whose name, repository, section or note hold the query's words (name 3, repository and section 2,
    note 1), the hand-written ones first on a tie; nothing when no word is found."""
    words = [w for w in _WORD.findall(query.lower().replace("_", "-")) if len(w) > 1]
    if not words:
        return []
    scored: List[Tuple[int, int, str, Project]] = []
    for project in (projects if projects is not None else all_projects()):
        bag = project.words()
        score = sum(3 * (w in bag["name"] or any(w in n for n in bag["name"])) + 2 * (w in bag["repo"])
                    + 2 * (w in bag["section"]) + (w in bag["text"]) for w in words)
        if score:
            scored.append((-score, 0 if project.part == "catalogue" else 1, project.name, project))
    return [p for *_, p in sorted(scored, key=lambda item: item[:3])[:max(1, limit)]]


def entry(name: str, projects: Optional[List[Project]] = None) -> Optional[Project]:
    """The entry named `name` (case and _/- ignored), the hand-written one first."""
    wanted = name.strip().lower().replace("_", "-")
    for project in (projects if projects is not None else all_projects()):
        if project.name.lower().replace("_", "-") == wanted:
            return project
    return None


# --- what the lock files, the Dockerfiles and the workflows hold now -------------------------------------------------

def python_lock(root: Path = ROOT) -> List[Tuple[str, str]]:
    """(name, version) of every registry package of uv.lock (the framework itself left out)."""
    data = tomllib.loads((Path(root) / "uv.lock").read_text(encoding="utf-8"))
    return sorted({(p["name"], p["version"]) for p in data.get("package", [])
                   if isinstance(p.get("source"), dict) and "registry" in p["source"]})


def rust_lock(root: Path = ROOT) -> List[Tuple[str, str]]:
    """(name, version) of every crates.io crate of rust/Cargo.lock (the workspace's own crates left out)."""
    data = tomllib.loads((Path(root) / "rust" / "Cargo.lock").read_text(encoding="utf-8"))
    return sorted({(p["name"], p["version"]) for p in data.get("package", [])
                   if str(p.get("source", "")).startswith("registry+")})


def target_image_packages(root: Path = ROOT) -> List[Tuple[str, str]]:
    """(name, the Dockerfiles that install it) of the Python packages the target templates install by name (unpinned;
    the converter's own requirements come with llama.cpp's pinned commit)."""
    found: Dict[str, Set[str]] = {}
    for rel in TARGET_DOCKERFILES:
        path = Path(root) / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8").replace("\\\n", " ")
        for line in text.splitlines():
            match = re.search(r"pip install (.*)", line)
            if not match or "-r " in match.group(1):
                continue
            for token in match.group(1).split("&&")[0].split():
                if token.startswith("-") or "/" in token or "$" in token or "=" in token:
                    continue
                if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", token) and token not in ("pip", "setuptools", "wheel"):
                    found.setdefault(token.lower(), set()).add(rel)
    return sorted((name, ", ".join(sorted(files))) for name, files in found.items())


def github_actions(root: Path = ROOT) -> List[Tuple[str, str, str]]:
    """(owner/repo, version comment, commit) of every GitHub Action the workflows use, pinned by commit."""
    found = set()
    for path in sorted((Path(root) / ".github" / "workflows").glob("*.yml")):
        for match in _ACTION.finditer(path.read_text(encoding="utf-8")):
            found.add((match.group(1), match.group(4) or "", match.group(3)))
    return sorted(found)


class Inventory(TypedDict):
    """What the lock files, the Dockerfiles and the workflows pin now, per part of the generated list."""
    python: List[Tuple[str, str]]           # (name, version)
    rust: List[Tuple[str, str]]             # (name, version)
    target_images: List[Tuple[str, str]]    # (package, Dockerfile)
    github_actions: List[Tuple[str, str, str]]   # (owner/repo, version comment, commit)


def inventory(root: Path = ROOT) -> Inventory:
    return {"python": python_lock(root), "rust": rust_lock(root), "target_images": target_image_packages(root),
            "github_actions": github_actions(root)}


def listed(path: Path = DEPENDENCIES) -> Dict[str, Set[Tuple[str, str]]]:
    """What the generated part lists, as (name, version) per part (the comparison of the test)."""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        data = {}
    return {key: {(_text(i.get("name")), _text(i.get("version"))) for i in data.get(key) or [] if isinstance(i, dict)}
            for key in GENERATED_PARTS}


def expected(root: Path = ROOT) -> Dict[str, Set[Tuple[str, str]]]:
    """What the generated part must list now, as (name, version) per part."""
    now = inventory(root)
    return {"python": set(now["python"]), "rust": set(now["rust"]),
            "target_images": {(name, "unpinned") for name, _ in now["target_images"]},
            "github_actions": {(name, version or commit) for name, version, commit in now["github_actions"]}}


def catalogue_repositories(path: Path = CATALOGUE, reference: Path = REFERENCE) -> Set[str]:
    """Every github.com repository the catalogue and the reference name, in a repository or a link, as owner/name in
    lower case."""
    known = load_catalogue(path)
    every = known + load_reference(reference, known)
    keys = {repo_key(url) for p in every for url in [p.repository, *p.links.values()]}
    return {k for k in keys if k}


def repo_key(url: str) -> str:
    match = _GITHUB.search(url or "")
    if not match:
        return ""
    name = re.sub(r"\.git$", "", match.group(2))
    return f"{match.group(1)}/{name}".lower()


def text_of(projects: Iterable[Project]) -> str:
    return "\n".join(line for p in projects for line in p.lines())


__all__ = ["CATALOGUE", "DEPENDENCIES", "PARTS", "Part", "REFERENCE", "Project", "all_projects",
           "catalogue_repositories", "entry", "expected", "github_actions", "inventory", "listed", "load_catalogue",
           "load_dependencies", "load_reference", "on_github", "python_lock", "repo_key", "rust_lock", "search",
           "target_image_packages", "text_of"]
