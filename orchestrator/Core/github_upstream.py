#!/usr/bin/env python3
"""
Reading the issues and pull requests of the projects llmcf uses, on GitHub (DESIGN, Ditto, the local runtime and the
LLM layer; DESIGN round 135 and 136; research docs/recherche/GitHub_Access.md).

- Only the GitHub repositories of the manifest (Core/project_manifest.py: the catalogue, the reference and the
  generated dependencies) are read; any other repository is refused before anything is sent.
- `search`: issues and pull requests through `GET /search/issues` with `repo:` qualifiers. GitHub caps a query at 256
  characters, so a search names one repository, or, without one, the three hand-written catalogue entries the
  manifest's search ranks first for the question (the result names them).
- `issue`: an issue's or a pull request's text and its first comments; `pull`: a pull request's changed files and its
  commits and its diff, capped; `rules`: the repository's CONTRIBUTING, AGENTS and pull-request template files.
- `repository`: what GitHub says a repository is (its name now, private or not, the source of a fork's network). With it
  Core/upstream_pages.py also reads one issue or pull request of a fork of such a repository, as a source of a claim.
- `differences`: how a fork of a manifest project differs from it (GitHub's compare: the commit it was made on, the
  commits of its own and the ones it is behind, the changed files with their changes), the nearest tag before that
  commit (`git ls-remote`, since GitHub's API names no nearest tag), how many commits the version the manifest names has
  that the fork was made without, its description, and its README when the fork changed it.
- The question goes through the privacy filter first (`web_search.prepare_query`: a path of this computer or a secret is
  refused). Every text that comes back is a stranger's and is returned as such, capped.
- GitHub's limits are kept: a refusal at a limit (403 or 429 with `x-ratelimit-remaining: 0` or `retry-after`) stops
  further calls of that kind in this process until the time GitHub names; nothing is retried by itself.
- A token is optional (`github_token`, or `github_pr_token`, from the key management); without one GitHub's limits for
  anonymous reads apply (10 searches a minute, 60 requests an hour).

Nothing here writes anything; the pull-request steps are in Core/github_pull_request.py.
"""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

from orchestrator.utils.said import said_of, say

API = "https://api.github.com"
API_VERSION = "2022-11-28"
QUERY_LIMIT = 256            # GitHub's cap on a search query
SEARCH_REPOS = 3             # repositories searched when none is named
MAX_RESULTS = 20
BODY_CAP = 600               # characters of an issue's text in a search hit
ISSUE_BODY_CAP = 8000
COMMENT_CAP = 2000
MAX_COMMENTS = 30
MAX_FILES = 100
MAX_COMMITS = 100
COMMIT_CAP = 2000            # characters of a commit's message
DIFF_CAP = 100_000           # bytes of a pull request's diff
FORK_DIFF_CAP = 80_000       # characters of a fork's changes against its upstream
FORK_COMMIT_CAP = 600        # characters of the message of one of its commits
COMPARE_FILES = 300          # GitHub's compare names no more files
TAG_LOOKBACK = 100           # commits before the fork's base that are searched for a tag
RULE_CAP = 20_000            # characters of one rules file
READ_CAP = 4 * 1024 * 1024   # bytes read of one answer
TIMEOUT = 30
RULE_FILES = ("CONTRIBUTING.md", ".github/CONTRIBUTING.md", "AGENTS.md", ".github/pull_request_template.md",
              ".github/PULL_REQUEST_TEMPLATE.md", "PULL_REQUEST_TEMPLATE.md")
STATES = ("open", "closed", "all")
KINDS = ("issue", "pr", "both")
ItemKind = Literal["issue", "pr"]   # what one found item is
READ_SECRET, PR_SECRET = "github_token", "github_pr_token"
_REPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_REF = re.compile(r"^(?![-/.])(?!.*\.\.)[A-Za-z0-9._/+-]{1,200}$")     # a branch or a tag
_SHA = re.compile(r"^[0-9a-f]{40}$")


class UpstreamError(Exception):
    """A refusal or a failure, said in plain words; `wait` is the seconds GitHub asks to wait, where it names them."""

    def __init__(self, message: str, *, code: str = "failed", wait: Optional[int] = None, status: int = 0):
        super().__init__(message)
        self.code, self.wait, self.status = code, wait, status


@dataclass(frozen=True)
class Answer:
    status: int
    headers: Dict[str, str]
    body: bytes


Http = Callable[[str, str, Dict[str, str], Optional[bytes]], Answer]


def _requests_http(method: str, url: str, headers: Dict[str, str], body: Optional[bytes]) -> Answer:
    """One call to api.github.com: no redirect is followed to another host, the answer is read up to READ_CAP."""
    import requests
    for _ in range(3):
        response = requests.request(method, url, headers=headers, data=body, timeout=TIMEOUT, allow_redirects=False,
                                    stream=True)
        location = response.headers.get("location", "")
        if response.status_code in (301, 302, 307, 308) and location.startswith(API + "/"):
            url = location        # a renamed repository: GitHub moves the call within its API
            response.close()
            continue
        data = response.raw.read(READ_CAP + 1, decode_content=True)
        response.close()
        if len(data) > READ_CAP:
            raise UpstreamError(say("github.answer.large"))
        return Answer(response.status_code, {k.lower(): v for k, v in response.headers.items()}, data)
    raise UpstreamError(say("github.moved"))


# --- the repositories of the manifest ---------------------------------------------------------------------------------

def manifest_repositories() -> Dict[str, Any]:
    """owner/name (lower case) -> the manifest's entry, the hand-written ones first."""
    from orchestrator.Core import project_manifest as pm
    out: Dict[str, Any] = {}
    for project in pm.all_projects():
        key = pm.repo_key(project.repository)
        if key and key not in out:
            out[key] = project
    return out


def resolve(repository: str, repositories: Optional[Dict[str, Any]] = None) -> str:
    """A repository of the manifest as owner/name, from owner/name, a GitHub address or a manifest entry's name."""
    from orchestrator.Core import project_manifest as pm
    known = repositories if repositories is not None else manifest_repositories()
    wanted = (repository or "").strip()
    key = pm.repo_key(wanted) or (wanted.lower() if _REPO.match(wanted) else "")
    if not key:
        entry = pm.entry(wanted)
        key = pm.repo_key(entry.repository) if entry is not None else ""
    if not key or key not in known:
        raise UpstreamError(say("github.not_in_manifest", name=wanted[:100]),
                            code="invalid_input")
    return key


def repositories_for(question: str, limit: int = SEARCH_REPOS) -> List[str]:
    """The hand-written catalogue's GitHub repositories the manifest's search ranks first for the question."""
    from orchestrator.Core import project_manifest as pm
    out: List[str] = []
    for project in pm.search(question, limit=50):
        key = pm.repo_key(project.repository)
        if key and project.part == "catalogue" and key not in out:
            out.append(key)
        if len(out) >= limit:
            break
    return out


# --- results ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Hit:
    repository: str
    number: int
    kind: ItemKind
    state: str
    title: str
    address: str
    comments: int
    updated: str
    labels: Tuple[str, ...]
    excerpt: str


@dataclass(frozen=True)
class SearchResult:
    query: str
    repositories: Tuple[str, ...]
    total: int
    hits: Tuple[Hit, ...]


@dataclass(frozen=True)
class Comment:
    author: str
    created: str
    text: str


@dataclass(frozen=True)
class Issue:
    repository: str
    number: int
    kind: ItemKind
    state: str
    title: str
    address: str
    author: str
    created: str
    text: str
    comments_total: int
    comments: Tuple[Comment, ...]
    merged: Optional[bool] = None


@dataclass(frozen=True)
class ChangedFile:
    name: str
    status: str
    additions: int
    deletions: int
    patch: str = ""         # its hunks, as GitHub gives them for a compare ("" for a binary or a very large change)
    old: str = ""           # its name before, for a renamed file


@dataclass(frozen=True)
class Commit:
    sha: str
    message: str


@dataclass(frozen=True)
class Pull:
    repository: str
    number: int
    title: str
    state: str
    files: Tuple[ChangedFile, ...]
    files_total: int
    diff: str
    diff_cut: bool
    commits: Tuple[Commit, ...] = ()
    commits_total: int = 0


@dataclass(frozen=True)
class Repository:
    """What GitHub says about a repository: its name now (a renamed one has another), whether it is private, and for a
    fork the repository its whole network comes from ("" for any other)."""
    name: str
    private: bool
    source: str
    description: str = ""
    branch: str = ""            # the default branch
    source_branch: str = ""     # the default branch of `source`


@dataclass(frozen=True)
class Fork:
    """How a branch of a fork differs from the default branch of its upstream, on the day it was read."""
    repository: str
    branch: str
    default_branch: bool
    upstream: str
    upstream_branch: str
    description: str
    base: str                               # the upstream commit it was made on
    base_day: str
    tag: str                                # the nearest upstream tag at or before it ("" when none was found)
    ahead: int
    behind: int
    pin: str                                # the version the manifest names for the upstream ("" without one)
    pin_distance: Optional[int]             # its commits the fork was made without; negative: the base is newer
    files: Tuple[ChangedFile, ...]
    files_cut: bool
    changes: str                            # the changes as a unified diff
    changes_cut: bool
    commits: Tuple[Commit, ...]             # its newest MAX_COMMITS, oldest first
    readme: str = ""
    readme_cut: bool = False


@dataclass(frozen=True)
class RuleFile:
    path: str
    text: str
    cut: bool


@dataclass(frozen=True)
class Rules:
    repository: str
    files: Tuple[RuleFile, ...]
    missing: Tuple[str, ...]


def _cap(text: Any, limit: int) -> str:
    value = "" if text is None else str(text)
    return value if len(value) <= limit else value[:limit] + " ..."


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def git_tags(repository: str) -> Dict[str, List[str]]:
    """commit -> its tags of a repository on github.com, {} when git cannot tell (a fork's nearest tag is then
    unknown)."""
    from orchestrator.runtime.build.source import SourceError, repository_tags
    try:
        return repository_tags(f"https://github.com/{repository}.git")
    except SourceError:
        return {}


def _changes(files: List[Dict[str, Any]]) -> str:
    """The files of a compare as one unified diff; a file without a text diff is named with GitHub's word for it."""
    parts = []
    for f in files:
        name, status = _cap(f.get("filename"), 300), _text(f.get("status"))
        old = _cap(f.get("previous_filename"), 300) or name
        head = f"diff --git a/{old} b/{name}"
        patch = _text(f.get("patch"))
        if patch:
            before = "/dev/null" if status == "added" else f"a/{old}"
            after = "/dev/null" if status == "removed" else f"b/{name}"
            parts.append(f"{head}\n--- {before}\n+++ {after}\n{patch}")
        else:
            parts.append(f"{head}\n({status}; GitHub shows no text diff)")
    return "\n".join(parts)


# --- the client -------------------------------------------------------------------------------------------------------

_LIMITS: Dict[str, float] = {}       # kind (search | core) -> the moment GitHub allows the next call
_LIMITS_LOCK = threading.Lock()


@dataclass
class GitHubReader:
    """GitHub's REST API. The token is `token` itself (the tests), or the secret named `secret` in the vault `secrets`,
    sent through Core/secret_send.py: read here from the person's own vault, sent by the store service from the vault
    there (part 3e-2), so its value never comes into this process."""
    token: str = ""
    http: Http = field(default=_requests_http)
    clock: Callable[[], float] = field(default=time.time)
    secrets: Any = None
    secret: str = ""
    tags: Callable[[str], Dict[str, List[str]]] = field(default=git_tags)     # commit -> tags of a repository

    def has_token(self) -> bool:
        return bool(self.token or self.secret)

    def _headers(self, accept: str = "application/vnd.github+json") -> Dict[str, str]:
        from orchestrator.Core.ecb_rates import user_agent
        headers = {"Accept": accept, "X-GitHub-Api-Version": API_VERSION, "User-Agent": user_agent()}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _send_http(self, method: str, url: str, headers: Dict[str, str], data: Optional[bytes]) -> Answer:
        """The call, with the stored secret when the reader names one (module text of the class)."""
        if self.token or not self.secret:
            return self.http(method, url, headers, data)
        from orchestrator.Core.secret_send import SendFailed, Sent, send

        def own(m: str, u: str, h: Dict[str, str], b: Optional[bytes]) -> Sent:
            answer = self.http(m, u, h, b)
            return Sent(answer.status, answer.headers, answer.body)
        for _ in range(3):
            try:
                sent = send(self.secrets, self.secret, method, url, request=own, headers=headers, body=data,
                            limit=READ_CAP)
            except SendFailed as e:
                raise UpstreamError(say("github.service", why=said_of(e))) from None
            if sent is None:   # the secret went away: GitHub's anonymous limits
                return self.http(method, url, headers, data)
            location = sent.headers.get("location", "")
            if sent.status in (301, 302, 307, 308) and location.startswith(API + "/"):
                url = location   # a renamed repository: GitHub moves the call within its API
                continue
            return Answer(sent.status, sent.headers, sent.body)
        raise UpstreamError(say("github.moved"))

    def _call(self, kind: str, method: str, path: str, *, accept: str = "application/vnd.github+json",
              body: Optional[Dict[str, Any]] = None, ok: Tuple[int, ...] = (200,)) -> Answer:
        now = self.clock()
        with _LIMITS_LOCK:
            until = _LIMITS.get(kind, 0.0)
        if until > now:
            wait = int(until - now) + 1
            raise UpstreamError(say("github.wait", seconds=wait),
                                code="rate_limited", wait=wait)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = self._headers(accept)
        if data is not None:
            headers["Content-Type"] = "application/json"
        try:
            answer = self._send_http(method, API + path, headers, data)
        except UpstreamError:
            raise
        except Exception as e:  # noqa: BLE001 - the network: said plainly, never retried by itself
            raise UpstreamError(say("github.unreachable", error=type(e).__name__)) from None
        if answer.status in (403, 429):
            wait = self._wait_of(answer)
            if wait is not None:
                with _LIMITS_LOCK:
                    _LIMITS[kind] = self.clock() + wait
                message = say("github.limit", seconds=wait)
                raise UpstreamError(message if self.has_token() else say("github.limit.hint", said=message),
                                    code="rate_limited", wait=wait, status=answer.status)
        if answer.status not in ok:
            raise UpstreamError(self._refusal(answer), status=answer.status,
                                code="not_found" if answer.status == 404 else "failed")
        return answer

    def _wait_of(self, answer: Answer) -> Optional[int]:
        retry = answer.headers.get("retry-after", "")
        if retry.strip().isdigit():
            return max(1, int(retry))
        if answer.headers.get("x-ratelimit-remaining", "") == "0":
            reset = answer.headers.get("x-ratelimit-reset", "")
            if reset.strip().isdigit():
                return max(1, int(int(reset) - self.clock()) + 1)
            return 60
        return None

    @staticmethod
    def _refusal(answer: Answer) -> str:
        try:
            message = _text(json.loads(answer.body.decode("utf-8", "replace")).get("message"))
        except (ValueError, AttributeError):
            message = ""
        reason = say(f"github.http.{answer.status}") if answer.status in (401, 403, 404, 422) else \
            say("github.http.other", status=answer.status)
        if message:
            return say("github.http.message", reason=reason, status=answer.status, message=_cap(message, 200))
        return say("github.http", reason=reason, status=answer.status)

    def _json(self, kind: str, path: str) -> Any:
        answer = self._call(kind, "GET", path)
        try:
            return json.loads(answer.body.decode("utf-8"))
        except ValueError:
            raise UpstreamError(say("github.no_json")) from None

    # --- reading ---------------------------------------------------------------------------------------------------

    def search(self, question: str, repositories: List[str], state: str = "all", kind: str = "both",
               limit: int = 10) -> SearchResult:
        from urllib.parse import quote
        if not repositories:
            raise UpstreamError(say("github.no_match"),
                                code="invalid_input")
        qualifiers = []
        if kind != "both":
            qualifiers.append("is:issue" if kind == "issue" else "is:pr")
        if state != "all":
            qualifiers.append(f"is:{state}")
        qualifiers += [f"repo:{r}" for r in repositories]
        query = " ".join([question.strip(), *qualifiers])
        if len(query) > QUERY_LIMIT:
            raise UpstreamError(say("core.github.long", max=QUERY_LIMIT),
                                code="invalid_input")
        per_page = max(1, min(MAX_RESULTS, limit))
        data = self._json("search", f"/search/issues?q={quote(query)}&per_page={per_page}&sort=updated&order=desc")
        hits = []
        for item in (data.get("items") or [])[:per_page] if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            repo = _text(item.get("repository_url")).rsplit("/repos/", 1)[-1].lower()
            hits.append(Hit(repo, int(item.get("number") or 0), "pr" if item.get("pull_request") else "issue",
                            _text(item.get("state")), _cap(item.get("title"), 300), _text(item.get("html_url")),
                            int(item.get("comments") or 0), _text(item.get("updated_at")),
                            tuple(_cap(lb.get("name"), 60) for lb in item.get("labels") or [] if isinstance(lb, dict)),
                            _cap(item.get("body"), BODY_CAP)))
        return SearchResult(query, tuple(repositories), int(data.get("total_count") or 0) if isinstance(data, dict)
                            else 0, tuple(hits))

    def issue(self, repository: str, number: int) -> Issue:
        data = self._json("core", f"/repos/{repository}/issues/{int(number)}")
        if not isinstance(data, dict):
            raise UpstreamError(say("core.github.no_issue"))
        comments: List[Comment] = []
        total = int(data.get("comments") or 0)
        if total:
            raw = self._json("core", f"/repos/{repository}/issues/{int(number)}/comments?per_page={MAX_COMMENTS}")
            for c in raw if isinstance(raw, list) else []:
                if isinstance(c, dict):
                    comments.append(Comment(_text((c.get("user") or {}).get("login")), _text(c.get("created_at")),
                                            _cap(c.get("body"), COMMENT_CAP)))
        is_pr = bool(data.get("pull_request"))
        merged = None
        if is_pr:
            merged = bool((data.get("pull_request") or {}).get("merged_at"))
        return Issue(repository, int(number), "pr" if is_pr else "issue", _text(data.get("state")),
                     _cap(data.get("title"), 300), _text(data.get("html_url")),
                     _text((data.get("user") or {}).get("login")), _text(data.get("created_at")),
                     _cap(data.get("body"), ISSUE_BODY_CAP), total, tuple(comments), merged)

    def repository(self, repository: str) -> Repository:
        data = self._json("core", f"/repos/{repository}")
        name = _text(data.get("full_name")) if isinstance(data, dict) else ""
        if not _REPO.match(name):
            raise UpstreamError(say("github.no_json"))
        source = data.get("source") if data.get("fork") else None
        if not isinstance(source, dict):
            source = {}
        return Repository(name, data.get("private") is not False, _text(source.get("full_name")),
                          _cap(data.get("description"), 500), _text(data.get("default_branch")),
                          _text(source.get("default_branch")))

    def differences(self, repository: Repository, branch: str = "", pin: str = "") -> Fork:
        """How a fork (as `repository` gave it) differs from its upstream: its branch, or its default one, against the
        upstream's default branch. `pin`: the version of the upstream the manifest names."""
        from urllib.parse import quote
        branch = branch or repository.branch
        upstream, into = repository.source, repository.source_branch
        if not (_REPO.match(upstream) and _REF.match(branch) and _REF.match(into)):
            raise UpstreamError(say("github.fork.branch", name=repository.name), code="invalid_input")
        there, here = (quote(f"{name.split('/')[0]}:{ref}", safe=":")
                       for name, ref in ((upstream, into), (repository.name, branch)))
        data = self._json("core", f"/repos/{repository.name}/compare/{there}...{here}")
        merge = data.get("merge_base_commit") if isinstance(data, dict) else None
        if not isinstance(merge, dict):
            raise UpstreamError(say("github.no_json"))
        base = _text(merge.get("sha"))
        if not _SHA.match(base):
            raise UpstreamError(say("github.no_json"))
        raw = [f for f in data.get("files") or [] if isinstance(f, dict)]
        files = tuple(ChangedFile(_cap(f.get("filename"), 300), _text(f.get("status")), int(f.get("additions") or 0),
                                  int(f.get("deletions") or 0), _text(f.get("patch")),
                                  _cap(f.get("previous_filename"), 300)) for f in raw)
        commits = tuple(Commit(_text(c.get("sha"))[:40], _cap((c.get("commit") or {}).get("message"), FORK_COMMIT_CAP))
                        for c in data.get("commits") or [] if isinstance(c, dict))[-MAX_COMMITS:]
        changes, cut = _changes(raw), len(files) >= COMPARE_FILES
        readme = ""
        if cut or any(f.name.lower().startswith("readme") for f in files):     # else it is the upstream's README
            readme = self._readme(repository.name, branch)
        committer = (merge.get("commit") or {}).get("committer") or {}
        return Fork(repository.name, branch, branch == repository.branch, upstream, into, repository.description, base,
                    _text(committer.get("date"))[:10], self._tag_before(upstream, base),
                    int(data.get("ahead_by") or 0), int(data.get("behind_by") or 0),
                    *self._pin_distance(upstream, base, pin), files, cut, changes[:FORK_DIFF_CAP],
                    len(changes) > FORK_DIFF_CAP, commits, readme[:RULE_CAP], len(readme) > RULE_CAP)

    def file_at(self, repository: str, path: str, ref: str) -> Optional[str]:
        """The text of a file at a commit, None when it is not there; UpstreamError for one that is no text."""
        from urllib.parse import quote
        try:
            raw = self._call("core", "GET", f"/repos/{repository}/contents/{quote(path)}?ref={quote(ref, safe='')}",
                             accept="application/vnd.github.raw+json").body
        except UpstreamError as e:
            if e.status == 404:
                return None
            raise
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            raise UpstreamError(say("github.file.binary", path=path), code="invalid_input") from None

    def _readme(self, repository: str, branch: str) -> str:
        from urllib.parse import quote
        try:
            return self._call("core", "GET", f"/repos/{repository}/readme?ref={quote(branch, safe='')}",
                              accept="application/vnd.github.raw+json").body.decode("utf-8", "replace")
        except UpstreamError as e:
            if e.status == 404:
                return ""
            raise

    def _tag_before(self, repository: str, commit: str) -> str:
        """The tags of the newest of the TAG_LOOKBACK commits up to `commit` that has one, "" without one."""
        tags = self.tags(repository)
        if not tags:
            return ""
        line = [commit]
        if commit not in tags:
            raw = self._json("core", f"/repos/{repository}/commits?sha={commit}&per_page={TAG_LOOKBACK}")
            line = [_text(c.get("sha")) for c in raw if isinstance(c, dict)] if isinstance(raw, list) else []
        return next((", ".join(sorted(tags[sha])[:3]) for sha in line if sha in tags), "")

    def _pin_distance(self, repository: str, base: str, pin: str) -> Tuple[str, Optional[int]]:
        """(the version, how many of its commits come after `base`, negative when `base` is that much newer); an
        entry that names a branch or no version gives ("", None), a version GitHub does not know (its name, None)."""
        if not (_REF.match(pin) and any(c.isdigit() for c in pin)):
            return "", None
        from urllib.parse import quote
        try:     # the second page names no files, which are not needed here
            data = self._json("core", f"/repos/{repository}/compare/{base}...{quote(pin, safe='')}?per_page=1&page=2")
        except UpstreamError as e:
            if e.status == 404:
                return pin, None
            raise
        if not isinstance(data, dict):
            return pin, None
        return pin, int(data.get("ahead_by") or 0) or -int(data.get("behind_by") or 0)

    def pull(self, repository: str, number: int, diff: bool = True) -> Pull:
        """A pull request's changed files, its commits and, with `diff`, its diff."""
        head = self._json("core", f"/repos/{repository}/pulls/{int(number)}")
        if not isinstance(head, dict):
            raise UpstreamError(say("core.github.no_pull"))
        raw = self._json("core", f"/repos/{repository}/pulls/{int(number)}/files?per_page={MAX_FILES}")
        files = tuple(ChangedFile(_cap(f.get("filename"), 300), _text(f.get("status")), int(f.get("additions") or 0),
                                  int(f.get("deletions") or 0)) for f in (raw if isinstance(raw, list) else [])
                      if isinstance(f, dict))
        raw = self._json("core", f"/repos/{repository}/pulls/{int(number)}/commits?per_page={MAX_COMMITS}")
        commits = tuple(Commit(_text(c.get("sha"))[:40], _cap((c.get("commit") or {}).get("message"), COMMIT_CAP))
                        for c in (raw if isinstance(raw, list) else []) if isinstance(c, dict))
        body = self._call("core", "GET", f"/repos/{repository}/pulls/{int(number)}",
                          accept="application/vnd.github.diff").body if diff else b""
        return Pull(repository, int(number), _cap(head.get("title"), 300), _text(head.get("state")), files,
                    int(head.get("changed_files") or len(files)),
                    body[:DIFF_CAP].decode("utf-8", "replace"), len(body) > DIFF_CAP, commits,
                    int(head.get("commits") or len(commits)))

    def rules(self, repository: str) -> Rules:
        found, missing = [], []
        for path in RULE_FILES:
            try:
                body = self._call("core", "GET", f"/repos/{repository}/contents/{path}",
                                  accept="application/vnd.github.raw").body
            except UpstreamError as e:
                if e.status == 404:
                    missing.append(path)
                    continue
                raise
            text = body.decode("utf-8", "replace")
            found.append(RuleFile(path, text[:RULE_CAP], len(text) > RULE_CAP))
        return Rules(repository, tuple(found), tuple(missing))


# --- the framework's side ---------------------------------------------------------------------------------------------

def read_secret(framework: Any) -> str:
    """The name of the token for reading: github_token, else github_pr_token, else "" (GitHub's anonymous limits)."""
    from orchestrator.Core.secret_send import stored
    secrets = getattr(framework, "secrets_manager", None)
    return next((name for name in (READ_SECRET, PR_SECRET) if stored(secrets, name)), "")


def reader_for(framework: Any) -> GitHubReader:
    """The reader with the person's token, refused in offline mode."""
    from orchestrator.utils.locality import offline_mode
    if offline_mode(getattr(framework, "config", None)):
        raise UpstreamError(say("core.github.offline"), code="offline")
    factory = getattr(framework, "github_reader_factory", None)      # tests give a stand-in with a fake network
    if callable(factory):
        return factory()
    return GitHubReader(secrets=getattr(framework, "secrets_manager", None), secret=read_secret(framework))


def fork_name(repository: str, branch: str = "") -> Tuple[str, str]:
    """(owner/name, branch) of a fork named as owner/name or by its address on github.com, which may name the branch
    (/tree/<branch>); "" is its default branch."""
    from orchestrator.Core.archive_origins import github_fork
    wanted = (repository or "").strip()
    named = github_fork(wanted if "://" in wanted else f"https://github.com/{wanted}")
    branch = (branch or "").strip() or (named.branch if named else "")
    if named is None or (branch and not _REF.match(branch)):
        raise UpstreamError(say("github.fork.form", name=wanted[:100]), code="invalid_input")
    return named.repository, branch


def prepare_question(question: str, framework: Any) -> str:
    """The question as it leaves this computer: through the privacy filter, a path or a secret refused."""
    from orchestrator.Core import web_search
    config = getattr(framework, "config", None)
    getter = getattr(config, "get", None)
    level = str(getter("ai_security_level", "STRICT") or "STRICT") if callable(getter) else "STRICT"
    try:
        return web_search.prepare_query(question, level)
    except web_search.SearchRefused as e:
        raise UpstreamError(str(e), code="invalid_input") from None


def target(framework: Any, repository: str = "", question: str = "") -> Tuple[str, List[str]]:
    """What a read sends and where: the question as it leaves this computer ("" without one) and the repositories, the
    named one or, without one, the three the manifest ranks first for the question. The one place the tool, the
    command line and the window decide it."""
    sent = prepare_question(question, framework) if question else ""
    repos = [resolve(repository)] if repository else repositories_for(sent)
    if not repos:
        raise UpstreamError(say("github.no_match"), code="invalid_input")
    return sent, repos


__all__ = ["API", "Answer", "ChangedFile", "Comment", "Commit", "GitHubReader", "Hit", "Issue", "ItemKind", "KINDS",
           "PR_SECRET", "Fork", "fork_name", "git_tags",
           "Pull", "READ_SECRET", "RULE_FILES", "Repository", "Rules", "RuleFile", "STATES", "SearchResult",
           "UpstreamError",
           "manifest_repositories", "prepare_question", "read_secret", "reader_for", "repositories_for", "resolve",
           "target"]
