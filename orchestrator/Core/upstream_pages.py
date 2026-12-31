#!/usr/bin/env python3
"""
Ditto's archive, phase 2, part 3, step 3c: an issue or a pull request as a source (DESIGN, Ditto, the row "Ditto's
archive keeps the origin of every source"; decision round 138).

When Ditto proposes a claim, or a fact about a variant, from an issue or a pull request on github.com, the framework
takes it in as Deep Ingest takes a page: read through the one reader of the upstream projects (Core/github_upstream.py,
GitHub's API with its limits), stored in the knowledge base as a public page with its address, its state (open, closed
or merged) and the date. The quote is then checked against that stored page like any page's (Core/archive_claims.py).

- Only a repository of the project manifest is read, or a fork of one; which it is GitHub says, and a private
  repository is never a public page.
- What is stored: the title, the text and the first comments; for a pull request also the changed files and the commits
  (their messages), all capped as the reader caps them. Never the diff.
- `need` says whether a claim needs a reading at all: the first one, or a newer state of a stored page (`REFRESH_AFTER`;
  sooner, `QUOTE_AFTER`, when the quote is not on the stored page, because it may stand in a new comment).
- `Unstored` lets the claim's rules run on the text that was read before anything is stored: only what is used as a
  source comes into the knowledge base.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional, Tuple

from orchestrator.Core.archive_origins import GitHubItem, github_item
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.utils.said import say

REFRESH_AFTER = timedelta(days=1)       # a stored page this old is read again before a new claim rests on it
QUOTE_AFTER = timedelta(minutes=10)     # the same when the quote is not on it
Need = Literal["", "first", "newer"]


@dataclass(frozen=True)
class Page:
    """An issue or a pull request as it was read: its address on github.com, title, state and text (Markdown)."""
    address: str
    title: str
    state: str
    text: str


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


def stored(rag: Any, item: GitHubItem) -> Optional[Dict[str, Any]]:
    """The knowledge base's source that is this issue or pull request (its newest one), whichever of its addresses it
    was stored under; None without one."""
    found = [s for s in rag.list_sources() if s.get("kind") == "web" and same_item(github_item(s.get("source")), item)]
    return max(found, key=lambda s: str(s.get("ingested_at") or "")) if found else None


def same_item(one: Optional[GitHubItem], other: GitHubItem) -> bool:
    """GitHub counts issues and pull requests of a repository together, and /issues/<n> leads to the pull request <n>:
    the repository and the number name one thing."""
    return one is not None and (one.repository, one.number) == (other.repository, other.number)


def need(rag: Any, item: GitHubItem, quote: str, now: Optional[datetime] = None) -> Need:
    """Whether a claim with this quote needs the item read from GitHub: "first" (nothing is stored), "newer" (the stored
    page is old, or lacks the quote and is not from just now) or "" (the stored page will do)."""
    from orchestrator.Core.archive_claims import page_text, passage_fingerprint
    source = stored(rag, item)
    if source is None:
        return "first"
    try:
        age = (now or datetime.now()) - datetime.fromisoformat(str(source.get("ingested_at") or ""))
    except (TypeError, ValueError):
        return "newer"
    if age >= REFRESH_AFTER:
        return "newer"
    on_page = passage_fingerprint(page_text(rag, str(source["source"]))[1], " ".join(str(quote or "").split()))
    return "" if on_page or age < QUOTE_AFTER else "newer"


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


def read(reader: Any, item: GitHubItem) -> Page:
    """The item read from GitHub. UpstreamError when its repository is no project of the manifest and no fork of one, or
    is private, and for everything the reader refuses."""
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
                                UPSTREAM_STATE_FIELD: page.state}, True, outside=True)
    if not kept:
        raise KnowledgeBaseError(getattr(rag, "last_error", "") or say("kb.upstream.not_stored"))


__all__ = ["Page", "QUOTE_AFTER", "REFRESH_AFTER", "Unstored", "need", "notice_unread", "read", "same_item",
           "store", "stored"]
