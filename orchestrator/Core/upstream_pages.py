#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 3, steps 3c and 3d: an issue, a pull request or a fork as a source (DESIGN, Ditto, the
row "Ditto's archive keeps the origin of every source"; decision round 138).

When Ditto proposes a claim, or a fact about a variant, from an issue or a pull request on github.com, the framework
takes it in as Deep Ingest takes a page: read through the one reader of the upstream projects (Core/github_upstream.py,
GitHub's API with its limits), stored in the knowledge base as a public page with its address, its state (open, closed
or merged) and the date. The quote is then checked against that stored page like any page's (Core/archive_claims.py).

- Only a repository of the project manifest is read, or a fork of one; which it is GitHub says, and a private
  repository is never a public page.
- What is stored: the title, the text and the first comments; for a pull request also the changed files and the commits
  (their messages), all capped as the reader caps them. Never the diff.
- A fork (its front page or one of its branches, when the repository is none of the manifest's) is stored as the page
  Core/upstream_forks.py writes: how it differs from its upstream, with its changes, since each of them can be a claim's
  ground.
- `need` says whether a claim needs a reading at all: the first one, a newer state of a stored page (`REFRESH_AFTER`),
  or the quote that is not on the stored page (`QUOTE_AFTER`), because it may stand in a new comment.
- `Unstored` lets the claim's rules run on the text that was read before anything is stored: only what is used as a
  source comes into the knowledge base.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from orchestrator.Core.archive_origins import GitHubFork, GitHubItem, github_fork, github_item
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.utils.said import say

REFRESH_AFTER = timedelta(days=1)       # a stored page this old is read again before a new claim rests on it
QUOTE_AFTER = timedelta(minutes=10)     # the same when the quote is not on it
Need = Literal["", "first", "newer", "quote"]
Named = Union[GitHubItem, GitHubFork]


@dataclass(frozen=True)
class Page:
    """An issue, a pull request or a fork as it was read: its address on github.com, title, state ("" for a fork), text
    (Markdown) and what else its record in the knowledge base keeps."""
    address: str
    title: str
    state: str
    text: str
    fields: Dict[str, Any] = field(default_factory=dict)


class Unstored:
    """One page that was read and is not stored, with the two reading calls of the knowledge base the claim's rules
    use (list_sources, read_source)."""

    def __init__(self, page: Page):
        from orchestrator.Core.rag_manager import clean_outside_text
        self.address = page.address
        self.text = clean_outside_text(page.text, True, None)[1]     # as the knowledge base stores it

    def list_sources(self) -> List[Dict[str, Any]]:
        return [{"source": self.address, "kind": "web"}]

    def read_source(self, _source: str, _start: int = 0, _count: int = 1) -> Tuple[List[Dict[str, Any]], int]:
        return [{"index": 0, "content": self.text, "original": self.text}], 1


def named(address: str) -> Optional[Named]:
    """What the framework reads from GitHub by itself when a claim names this address: an issue, a pull request, or a
    repository the manifest does not name, which may be a fork. None for every other page, a manifest repository's own
    front page included: Deep Ingest takes that one in."""
    if not str(address or "").lower().startswith("https://"):
        return None
    item = github_item(address)
    if item is not None:
        return item
    from orchestrator.Core.github_upstream import manifest_repositories
    fork = github_fork(address)
    return fork if fork is not None and fork.repository not in manifest_repositories() else None


def _is(source: Dict[str, Any], what: Named) -> bool:
    if isinstance(what, GitHubItem):
        return same_item(github_item(source.get("source")), what)
    from orchestrator.Core.upstream_forks import of_source
    if github_fork(source.get("source")) == what:
        return True
    held = of_source(source)     # the default branch by its name is the page at the front address
    return held is not None and (held.repository.lower(), held.branch) == what


def stored(rag: Any, what: Named) -> Optional[Dict[str, Any]]:
    """The knowledge base's source that is this issue, pull request or fork (its newest one), whichever of its addresses
    it was stored under; None without one."""
    found = [s for s in rag.list_sources() if s.get("kind") == "web" and _is(s, what)]
    return max(found, key=lambda s: str(s.get("ingested_at") or "")) if found else None


def same_item(one: Optional[GitHubItem], other: GitHubItem) -> bool:
    """GitHub counts issues and pull requests of a repository together, and /issues/<n> leads to the pull request <n>:
    the repository and the number name one thing."""
    return one is not None and (one.repository, one.number) == (other.repository, other.number)


def need(rag: Any, item: Named, quote: str, now: Optional[datetime] = None) -> Need:
    """Whether a claim with this quote needs the item read from GitHub: "first" (nothing is stored), "newer" (the stored
    page is old, the quote still on it), "quote" (it lacks the quote and is not from just now) or "" (the stored page
    will do)."""
    from orchestrator.Core.archive_claims import page_text, passage_fingerprint
    source = stored(rag, item)
    if source is None:
        return "first"
    try:
        age = (now or datetime.now()) - datetime.fromisoformat(str(source.get("ingested_at") or ""))
    except (TypeError, ValueError):
        age = REFRESH_AFTER
    on_page = passage_fingerprint(page_text(rag, str(source["source"]))[1], " ".join(str(quote or "").split()))
    if on_page:
        return "newer" if age >= REFRESH_AFTER else ""
    return "quote" if age >= QUOTE_AFTER else ""


def notice_unread(config: Any) -> bool:
    """Whether the person still has to read the notice of Deep Ingest, which holds for these pages too. It is only read
    here; a person acknowledges it in the framework's own windows."""
    from orchestrator.utils.crawl_notice import needed_for
    return needed_for(config)


def _line(text: object) -> str:
    return " ".join(str(text or "").split())


def _day(stamp: str) -> str:
    return _line(stamp)[:10] or "an unknown day"


def _text(name: str, issue: Any, pull: Any, state: str) -> str:
    """The page's Markdown: who wrote what, in the order of the thread; for a pull request its files and commits."""
    kind = "Pull request" if issue.kind == "pr" else "Issue"
    parts = [f"# {_line(issue.title)}",
             f"{kind} #{issue.number} of {name} on GitHub, opened by {_line(issue.author) or 'an unknown account'} on "
             f"{_day(issue.created)}; {state} when it was read.",
             issue.text]
    if issue.comments_total:
        parts.append(f"## Comments ({len(issue.comments)} of {issue.comments_total})")
    for comment in issue.comments:
        parts += [f"### {_line(comment.author) or 'an unknown account'} on {_day(comment.created)}", comment.text]
    if pull is not None:
        parts.append(f"## Changed files ({len(pull.files)} of {pull.files_total})")
        parts.append("\n".join(f"- {_line(f.name)} ({_line(f.status)}, +{f.additions} -{f.deletions})"
                               for f in pull.files))
        parts.append(f"## Commits ({len(pull.commits)} of {pull.commits_total})")
        parts += [f"### {c.sha[:12]}\n\n{c.message}" for c in pull.commits]
    return "\n\n".join(p for p in parts if p.strip()) + "\n"


def read(reader: Any, what: Named) -> Page:
    """The issue, pull request or fork read from GitHub. UpstreamError when its repository is no project of the manifest
    and no fork of one, or is private, and for everything the reader refuses."""
    if isinstance(what, GitHubItem):
        return _read_item(reader, what)
    from orchestrator.Core import upstream_forks
    fork = read_fork(reader, what)
    return Page(upstream_forks.address(fork), f"{fork.repository}, a fork of {fork.upstream}", "",
                upstream_forks.text(fork), upstream_forks.fields(fork))


def read_fork(reader: Any, what: GitHubFork) -> Any:
    """How a public fork of a manifest project differs from it (github_upstream.Fork); UpstreamError for any other
    repository."""
    from orchestrator.Core.github_upstream import UpstreamError, manifest_repositories
    repository = reader.repository(what.repository)
    if repository.private:
        raise UpstreamError(say("github.private", name=what.repository), code="invalid_input")
    if not repository.source:
        raise UpstreamError(say("github.fork.none", name=what.repository), code="invalid_input")
    project = manifest_repositories().get(repository.source.lower())
    if project is None:
        raise UpstreamError(say("github.fork.stranger", name=what.repository, source=repository.source),
                            code="invalid_input")
    return reader.differences(repository, what.branch, project.version)


def read_differences(reader: Any, what: GitHubFork) -> Any:
    """(the page of a fork, its differences as the archive keeps them), read from GitHub and not stored: what the tool,
    the command line and the window show."""
    from orchestrator.Core import upstream_forks
    page = read(reader, what)
    found = upstream_forks.of_source({"source": page.address, "ingested_at": datetime.now().isoformat(), **page.fields})
    if found is None:
        from orchestrator.Core.github_upstream import UpstreamError
        raise UpstreamError(say("github.no_json"))
    return page, found


def _read_item(reader: Any, item: GitHubItem) -> Page:
    from orchestrator.Core.github_upstream import UpstreamError, manifest_repositories
    known = manifest_repositories()
    repository = reader.repository(item.repository)
    if repository.private:
        raise UpstreamError(say("github.private", name=item.repository), code="invalid_input")
    if not {item.repository, repository.name.lower()} & set(known) and repository.source.lower() not in known:
        raise UpstreamError(say("github.not_a_fork", name=item.repository), code="invalid_input")
    issue = reader.issue(repository.name, item.number)
    if not same_item(github_item(issue.address), GitHubItem(repository.name.lower(), item.number, item.kind)):
        raise UpstreamError(say("github.item_moved", name=item.repository, number=item.number), code="invalid_input")
    pull = reader.pull(repository.name, item.number, diff=False) if issue.kind == "pr" else None
    state = "merged" if issue.merged else ("open" if issue.state == "open" else "closed")
    place = "pull" if issue.kind == "pr" else "issues"
    return Page(f"https://github.com/{repository.name}/{place}/{item.number}", _line(issue.title), state,
                _text(repository.name, issue, pull, state))


def store(rag: Any, page: Page) -> None:
    """Puts the page into the knowledge base in place of its earlier version, as outside text with its state.
    KnowledgeBaseError when it cannot be stored."""
    from orchestrator.Core.rag_manager import UPSTREAM_STATE_FIELD, site_topic
    kept = rag.ingest_document(page.address, page.text,
                               {"content_type": "markdown", "title": page.title, "topic": site_topic(page.address),
                                UPSTREAM_STATE_FIELD: page.state, **page.fields}, True, outside=True)
    if not kept:
        raise KnowledgeBaseError(getattr(rag, "last_error", "") or say("kb.upstream.not_stored"))


__all__ = ["Named", "Page", "QUOTE_AFTER", "REFRESH_AFTER", "Unstored", "named", "need", "notice_unread", "read",
           "read_differences", "read_fork", "same_item", "store", "stored"]
