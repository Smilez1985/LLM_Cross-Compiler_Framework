#!/usr/bin/env python3
"""
A fork of a manifest project as a source of Ditto's archive (DESIGN, Ditto, the local runtime and the LLM layer, the row
"Ditto's archive keeps the origin of every source", part 3, step 3d; decision round 138).

`GitHubReader.differences` reads how a fork differs from its upstream: the upstream commit it was made on with the
nearest tag before it, the commits of its own and the ones it is behind, how many commits llmcf's version of the
upstream has that the fork was made without, the changed files with their changes, the commits' messages, and its README
when the fork changed it. From that come

- `text`: the page (Markdown) Core/upstream_pages.py stores in the knowledge base, so that Ditto can quote and explain
  each change;
- `fields`: the same facts, short, for the page's record in the knowledge base;
- `differences`: these fields of the knowledge base's sources again, by repository, which the archive puts on every
  variant that comes from the fork (Core/ditto_archive.py). It takes them from there with every write, so no client can
  claim them.

A fork made on an older upstream than llmcf's version is shown as made for that version. Whether it still works is
never concluded from that: it is a fact with a quote (Core/archive_variants.py).
"""

import json
from typing import Any, Callable, Dict, Iterable, List, Optional

from orchestrator.Core.archive_origins import github_repository
from orchestrator.Core.github_upstream import ChangedFile, Fork
from orchestrator.schemas.archive import DIFFERENCES_MAX, ForkDifferences

FACTS, FILES, COMMITS = "upstream_fork", "upstream_fork_files", "upstream_fork_commits"
NAME_MAX = 200               # characters of one file's or commit's line (the knowledge base keeps no more)
_FACTS = ("repository", "branch", "upstream", "base", "base_day", "tag", "ahead", "behind", "pin", "pin_distance",
          "files_total", "files_cut")


def _line(value: object) -> str:
    return " ".join(str(value or "").split())


def _file(f: ChangedFile) -> str:
    return f"{_line(f.name)} ({_line(f.status)}, +{f.additions} -{f.deletions})"


def address(fork: Fork) -> str:
    """The fork's address on github.com: its front page, or the branch's."""
    root = f"https://github.com/{fork.repository}"
    return root if fork.default_branch else f"{root}/tree/{fork.branch}"


def fields(fork: Fork) -> Dict[str, Any]:
    """What the page's record in the knowledge base keeps of the differences."""
    facts = {name: getattr(fork, name) for name in _FACTS if name != "files_total"}
    subjects = [_line(c.message.partition("\n")[0])[:NAME_MAX] for c in reversed(fork.commits)]
    return {FACTS: json.dumps({**facts, "files_total": len(fork.files)}),
            FILES: [_file(f)[:NAME_MAX] for f in fork.files[:DIFFERENCES_MAX]],
            COMMITS: [s for s in subjects if s][:DIFFERENCES_MAX]}


def _names(raw: Any, clean: Callable[[str], bool]) -> List[str]:
    return [v for v in raw if isinstance(v, str) and v and clean(v)][:DIFFERENCES_MAX] if isinstance(raw, list) else []


def of_source(source: Dict[str, Any], clean: Callable[[str], bool] = lambda text: True) -> Optional[ForkDifferences]:
    """The differences a source of the knowledge base (list_sources) carries, None for any other page. `clean` says
    whether a stranger's line may be kept: a file or a commit whose line may not is left out."""
    if not source.get(FACTS):
        return None
    try:
        facts = json.loads(str(source[FACTS]))
        return ForkDifferences.model_validate({
            **{k: v for k, v in facts.items() if k in _FACTS}, "address": str(source.get("source") or ""),
            "files": _names(source.get(FILES), clean), "commits": _names(source.get(COMMITS), clean),
            "read": str(source.get("ingested_at") or "")[:10]})
    except (AttributeError, TypeError, ValueError):     # pydantic's error is a ValueError
        return None


def differences(sources: Iterable[Dict[str, Any]], clean: Callable[[str], bool]) -> List[ForkDifferences]:
    """The differences of every fork the knowledge base holds, the newest reading first."""
    held = sorted((s for s in sources if s.get(FACTS)), key=lambda s: str(s.get("ingested_at") or ""), reverse=True)
    return [found for found in (of_source(s, clean) for s in held) if found is not None]


def of_pages(pages: List[str], held: List[ForkDifferences]) -> Optional[ForkDifferences]:
    """The differences of the fork these pages come from: the page of the fork itself first, else any page of its
    repository (an issue, a pull request); None when they come from no fork that was read."""
    exact = next((d for page in pages for d in held if d.address == page), None)
    return exact or next((d for page in pages for d in held if d.repository.lower() == github_repository(page)), None)


def made_on(d: ForkDifferences) -> str:
    """The upstream commit the fork was made on, in English: its short id, its tag and its day."""
    return f"{d.base[:12]}" + (f", tag {d.tag}" if d.tag else "") + (f", of {d.base_day}" if d.base_day else "")


def pin_words(d: ForkDifferences) -> str:
    """How llmcf's version of the upstream lies to that commit, in English; "" when nobody knows."""
    if d.pin_distance is None or not d.pin:
        return ""
    if d.pin_distance > 0:
        return f"Made for an older version: llmcf's version {d.pin} has {d.pin_distance} commits it was made without"
    if d.pin_distance < 0:
        return f"Made on a newer version: {-d.pin_distance} commits after llmcf's version {d.pin}"
    return f"Made on llmcf's version {d.pin}"


def lines(d: ForkDifferences) -> List[str]:
    """The differences in English (the CLI, the Markdown export, the expert's prompt)."""
    out = [f"Fork {d.repository} (branch {d.branch}) of {d.upstream}, read on {d.read}: {d.address}",
           f"Made on the upstream commit {made_on(d)}; {d.ahead} commits of its own, {d.behind} upstream commits "
           "behind"]
    if pin_words(d):
        out.append(pin_words(d))
    if d.files:
        more = d.files_total - len(d.files)
        out.append(f"Changed files ({'at least ' if d.files_cut else ''}{d.files_total}): {'; '.join(d.files)}"
                   + (f"; and {more} more" if more > 0 else ""))
    if d.commits:
        more = d.ahead - len(d.commits)
        out.append(f"Its newest commits: {'; '.join(d.commits)}" + (f"; and {more} more" if more > 0 else ""))
    return out


def text(fork: Fork) -> str:
    """The page's Markdown: the facts, then the fork's own words and changes."""
    d = of_source({FACTS: fields(fork)[FACTS], "source": address(fork)})
    parts = [f"# {fork.repository}, a fork of {fork.upstream}", _line(fork.description),
             f"Branch {fork.branch}, compared with the branch {fork.upstream_branch} of {fork.upstream}."]
    if d is not None:
        parts += [f"Made on the upstream commit {made_on(d)}.", f"It has {fork.ahead} commits of its own and is "
                  f"{fork.behind} upstream commits behind.", pin_words(d) and f"{pin_words(d)}."]
    if fork.readme:
        parts += ["## Its README" + (" (its beginning)" if fork.readme_cut else ""), fork.readme]
    parts.append(f"## Its commits ({len(fork.commits)} of {fork.ahead})")
    parts += [f"### {c.sha[:12]}\n\n{c.message}" for c in fork.commits]
    parts.append(f"## Changed files ({'at least ' if fork.files_cut else ''}{len(fork.files)})")
    parts.append("\n".join(f"- {_file(f)}" for f in fork.files))
    if fork.changes:
        fence = "`" * 3
        while fence in fork.changes:
            fence += "`"
        parts.append("## Changes" + (" (their beginning)" if fork.changes_cut else ""))
        parts.append(f"{fence}diff\n{fork.changes}\n{fence}")
    return "\n\n".join(p for p in parts if p.strip()) + "\n"


__all__ = ["address", "differences", "fields", "lines", "made_on", "of_pages", "of_source", "pin_words", "text"]
