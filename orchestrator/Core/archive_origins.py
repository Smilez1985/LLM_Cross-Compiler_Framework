#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 3, step 3a: where each source of an entry comes from, and who the manufacturer of a key
is (DESIGN, Ditto, the row "Ditto's archive keeps the origin of every source"; maintainer's decision of 2026-12-05,
round 138).

The framework gives every evidence item its origin, never Ditto:

- ``vendor``: the manufacturer of the entry's key (see below), with everything it publishes there;
- ``repository``: a code hosting site (GitHub, GitLab, Codeberg, ...);
- ``issue`` and ``pull_request``: an issue or a pull request on github.com (its state comes with step 3c);
- ``forum``: a forum or community site;
- ``other``: any other public page, a manufacturer's page about another subject among them;
- ``build`` and ``test``: the label of a build or a test (a tool's result).

Who the manufacturer of a key (``kind:subject/property``) is:

- for a key ``project:<name>/...`` the repository of that project in the project manifest
  (`configs/project_sources.yml` and its generated part), with everything in it;
- for every other key the rows of `configs/archive_sources.yml` whose chips or targets name the key's subject (or
  whose vendor name it is), with their websites and their GitHub owners (`repositories:`), everything in them included,
  issues and pull requests too.

The origins are worked out from the addresses with the current table and manifest whenever an entry is read or
written, so a new row of the table applies to every stored entry.
"""

import re
from typing import Any, Callable, Dict, Iterable, List, Optional
from urllib.parse import urlsplit

from orchestrator.schemas.archive import SOURCE_ORIGINS as ORIGINS
from orchestrator.utils import archive_sources

PROJECT_KIND = "project"
_ISSUE = re.compile(r"^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+(?:/|$)")
_PULL = re.compile(r"^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pulls?/\d+(?:/|$)")
_NOT_WORD = re.compile(r"[^a-z0-9]+")


def _plain(word: object) -> str:
    """A name as compared: lower case, letters and digits only (RK3588, rk-3588 and Rk3588 are one name)."""
    return _NOT_WORD.sub("", str(word or "").lower())


def key_parts(key: str) -> tuple:
    """(kind, subject) of a key kind:subject/property, both in lower case; ("", "") for anything else."""
    kind, _, rest = str(key or "").partition(":")
    subject = rest.split("/", 1)[0]
    return (kind.lower(), subject.lower()) if kind and subject else ("", "")


def github_repository(address: str) -> str:
    """owner/name (lower case) of a github.com address, or ""."""
    try:
        parts = urlsplit(str(address))
    except ValueError:
        return ""
    if (parts.hostname or "").lower() not in ("github.com", "www.github.com"):
        return ""
    segments = [s for s in parts.path.split("/") if s]
    if len(segments) < 2:
        return ""
    return f"{segments[0]}/{re.sub(r'[.]git$', '', segments[1])}".lower()


def _project_repository(name: str, projects: Callable[[], List[Any]]) -> str:
    """owner/name of the manifest project `name` on github.com, or "": the first entry (the hand-written catalogue
    comes first) whose name is `name` with only letters and digits compared (llama.cpp is the catalogue's llama_cpp)."""
    from orchestrator.Core import project_manifest
    wanted = _plain(name)
    for project in projects():
        if wanted and _plain(getattr(project, "name", "")) == wanted:
            return project_manifest.repo_key(str(getattr(project, "repository", "") or ""))
    return ""


def _default_projects() -> List[Any]:
    from orchestrator.Core import project_manifest
    return project_manifest.all_projects()


class Origins:
    """The origins of addresses for the keys of the archive, with the source table `table` and the project manifest
    (`projects` gives its entries; read once, on the first project key)."""

    def __init__(self, table: Dict[str, Any], projects: Optional[Callable[[], List[Any]]] = None):
        self.table = table or {}
        self._projects_source = projects or _default_projects
        self._projects: Optional[List[Any]] = None

    def _manifest(self) -> List[Any]:
        if self._projects is None:
            try:
                self._projects = list(self._projects_source())
            except Exception:  # noqa: BLE001 - an unreadable manifest names no manufacturer, never an error
                self._projects = []
        return self._projects

    def manufacturer(self, address: str, key: str) -> str:
        """The name of the manufacturer of `key` when `address` is its own ("" when not): the vendor's name, or
        "project <name>" for a key about a project of the manifest."""
        kind, subject = key_parts(key)
        if not kind:
            return ""
        if kind == PROJECT_KIND:
            own = _project_repository(subject, self._manifest)
            return f"project {subject}" if own and github_repository(address) == own else ""
        row = archive_sources.vendor_of(address, self.table)
        if row is None:
            return ""
        names = {_plain(n) for n in [*(row.get("chips") or []), *(row.get("targets") or []), row.get("vendor")]}
        return str(row.get("vendor") or "") if _plain(subject) in names - {""} else ""

    def origin(self, address: str, key: str) -> str:
        """The origin of one evidence item of an entry of `key` (one of ORIGINS)."""
        text = str(address or "")
        if text.startswith("build:"):
            return "build"
        if text.startswith("test:"):
            return "test"
        if self.manufacturer(text, key):
            return "vendor"
        if github_repository(text):
            path = urlsplit(text).path
            if _ISSUE.match(path):
                return "issue"
            if _PULL.match(path):
                return "pull_request"
        from orchestrator.Core.web_search import origin_of
        # with an empty table: a manufacturer's page about another subject is a page like any other
        return origin_of(text, {})

    def of(self, evidence: Iterable[str], key: str) -> Dict[str, str]:
        """address -> origin for every evidence item of an entry of `key`."""
        return {item: self.origin(item, key) for item in evidence}

    def from_manufacturer(self, evidence: Iterable[str], key: str) -> bool:
        """Whether any evidence item is the manufacturer's own for `key`."""
        return any(self.manufacturer(item, key) for item in evidence)


__all__ = ["ORIGINS", "Origins", "PROJECT_KIND", "github_repository", "key_parts"]
