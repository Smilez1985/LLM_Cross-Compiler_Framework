#!/usr/bin/env python3
"""
A pull request to a project llmcf uses, on GitHub (DESIGN, Ditto, the local runtime and the LLM layer; DESIGN round 135
and 136; research docs/recherche/GitHub_Access.md). The steps of the tool `upstream_pull_request`, of
`llm-cli upstream pr` and of the Pull request part of Ditto > Upstream Issues...; each step is one call, after the
person's yes, never in bulk.

- `fork`: the person's fork of the repository (`POST /repos/{repo}/forks`, only its default branch). GitHub makes it
  in the background; a fork that exists already is returned as it is.
- `push`: a unified diff applied to the files at the stated upstream commit, written as one commit on a new branch of
  the fork through GitHub's Git data API (blobs, a tree on the commit's tree, the commit, the branch), so no git and no
  clone are needed. Everything is read and applied first; a diff that does not apply, a binary or linked file, a
  renamed file, a path outside the repository or a workflow file is refused before anything is written. A branch that
  exists is never moved.
- `open`: the pull request from that branch (`POST /repos/{repo}/pulls`), with `maintainer_can_modify`. Before it, the
  person's open pull requests in the repository are counted: at most one at a time (llama.cpp asks it of new
  contributors; the framework keeps it for every project).
- Disclosure: a change an AI wrote carries `Assisted-by: <assistant>` in its commit message (never
  `Co-authored-by:`, which llama.cpp forbids for AI), and the pull request's text says that AI was used and ends with
  `_Written with <assistant>_`, unless the text says it already.
- Each repository's stance on AI pull requests comes from the manifest (`ai_pull_requests` with its source in
  configs/project_sources.yml): refused ends an AI's change before anything is sent; not stated means the person sees
  the project's rules first.
- The token: `github_pr_token` (classic, `public_repo`: GitHub lets only classic tokens write to public repositories
  the person does not own), or a classic token (`ghp_`) in `github_token`. Without one nothing is written.

GitHub's limits are kept as for reading (Core/github_upstream.py: no call before the moment GitHub named).
"""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.Core import github_upstream as gh
from orchestrator.utils import unified_diff

ALLOWED, REFUSED, NOT_STATED = "allowed", "refused", "not stated"
STANCES = (ALLOWED, REFUSED, NOT_STATED)
CLASSIC_PREFIX = "ghp_"
DIFF_CAP = 200_000            # characters of one diff
MAX_FILES = 50                # files one push changes
FILE_CAP = 1024 * 1024        # bytes of one file the push reads
MESSAGE_CAP = 4000
TITLE_CAP = 200
BODY_CAP = 20_000
ASSISTANT_CAP = 80
OPEN_AT_ONCE = 1              # the person's open pull requests per repository
FORBIDDEN_TRAILER = "co-authored-by:"
DISCLOSURE_WORDS = "ai usage disclosure"
WORKFLOWS = ".github/workflows/"

_SHA = re.compile(r"^[0-9a-f]{40}$")
_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")
_ASSISTANT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:/()+-]{0,79}$")


# --- the manifest's stance --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Stance:
    repository: str
    value: str                 # one of STANCES
    source: str = ""           # where the project says it

    def text(self) -> str:
        said = {ALLOWED: "accepts pull requests written with AI, disclosed",
                REFUSED: "does not accept pull requests written predominantly by AI",
                NOT_STATED: "does not say whether it accepts pull requests written with AI"}[self.value]
        return f"{self.repository} {said}" + (f" ({self.source})" if self.source else "") + "."


def stance(repository: str, repositories: Optional[Dict[str, Any]] = None) -> Stance:
    """The repository's stance from the manifest; an entry that says nothing counts as not stated."""
    known = repositories if repositories is not None else gh.manifest_repositories()
    key = gh.resolve(repository, known)
    project = known[key]
    value = str(getattr(project, "ai_pull_requests", "") or NOT_STATED).strip().lower()
    return Stance(key, value if value in STANCES else NOT_STATED,
                  str(getattr(project, "ai_pull_requests_source", "") or ""))


def check_not_community(framework: Any, repository: str) -> str:
    """The repository, unless it is the framework's community repository (setting community_repo): packs reach it only
    through the person's own signed export, never through a pull request here (DESIGN round 1 item 3, MCP design T9)."""
    config = getattr(framework, "config", None)
    getter = getattr(config, "get", None)
    community = str(getter("community_repo", "") or "").strip().lower() if callable(getter) else ""
    if community and repository.strip().lower() == community:
        raise PullRequestRefused(f"{repository} is the framework's community repository; packs go there only through "
                                 "your own signed export, never through a pull request.", code="invalid_input")
    return repository


def require_stance(repository: str, assistant: str) -> Stance:
    """The stance of the repository; a change an AI wrote (an assistant is named) is refused where the project
    refuses AI pull requests."""
    said = stance(repository)
    if assistant and said.value == REFUSED:
        raise PullRequestRefused(f"{said.text()} Nothing was sent; show the person the local solution instead.",
                                 code="refused_by_project")
    return said


# --- the inputs, checked before anything is sent ----------------------------------------------------------------------

class PullRequestRefused(gh.UpstreamError):
    """A step refused before anything was written."""


def check_sha(value: str) -> str:
    sha = (value or "").strip().lower()
    if not _SHA.match(sha):
        raise PullRequestRefused("The upstream commit is a full commit id: 40 hexadecimal characters.",
                                 code="invalid_input")
    return sha


def check_branch(value: str) -> str:
    name = (value or "").strip()
    if (not _BRANCH.match(name) or ".." in name or "//" in name or name.endswith((".lock", "/", "."))
            or "@{" in name):
        raise PullRequestRefused(f"'{name[:100]}' is no branch name the framework writes (letters, digits, '.', '_', "
                                 "'-' and '/', at most 100).", code="invalid_input")
    return name


def check_assistant(value: str) -> str:
    name = (value or "").strip()
    if name and not _ASSISTANT.match(name):
        raise PullRequestRefused("The assistant's name holds letters, digits, spaces and . _ : / ( ) + - only, at "
                                 f"most {ASSISTANT_CAP}.", code="invalid_input")
    return name


def check_text(value: str, what: str, cap: int) -> str:
    text = (value or "").replace("\r\n", "\n").strip()
    if not text:
        raise PullRequestRefused(f"The {what} is empty.", code="invalid_input")
    if len(text) > cap:
        raise PullRequestRefused(f"The {what} is longer than {cap} characters.", code="invalid_input")
    if "\x00" in text:
        raise PullRequestRefused(f"The {what} holds a NUL character.", code="invalid_input")
    return text


@dataclass(frozen=True)
class PlannedFile:
    path: str
    change: str                # "modified", "added" or "deleted"
    added: int
    removed: int


def plan_diff(diff: str) -> Tuple[Tuple[PlannedFile, ...], List[unified_diff.FilePatch]]:
    """The diff's files, checked without reading anything: no rename, no path outside the repository, no workflow
    file, at most MAX_FILES files and DIFF_CAP characters."""
    text = diff or ""
    if len(text) > DIFF_CAP:
        raise PullRequestRefused(f"The diff is longer than {DIFF_CAP} characters; a pull request upstream stays small.",
                                 code="invalid_input")
    try:
        patches = unified_diff.parse(text)
    except ValueError as e:
        raise PullRequestRefused(f"The diff cannot be read: {e}.", code="invalid_input") from None
    if not patches:
        raise PullRequestRefused("The diff changes no file (no '--- a/...' and '+++ b/...' lines with hunks).",
                                 code="invalid_input")
    if len(patches) > MAX_FILES:
        raise PullRequestRefused(f"The diff changes more than {MAX_FILES} files.", code="invalid_input")
    planned, seen = [], set()
    for old, new, hunks in patches:
        if unified_diff.DEV_NULL not in (old, new) and old != new:
            raise PullRequestRefused(f"{old} -> {new}: a renamed file is not written; change it in place.",
                                     code="invalid_input")
        path = new if old == unified_diff.DEV_NULL else old
        check_path(path)
        if path in seen:
            raise PullRequestRefused(f"{path} is twice in the diff.", code="invalid_input")
        seen.add(path)
        change = "added" if old == unified_diff.DEV_NULL else "deleted" if new == unified_diff.DEV_NULL else "modified"
        added = sum(1 for _, body in hunks for line in body if line[:1] == "+")
        removed = sum(1 for _, body in hunks for line in body if line[:1] == "-")
        planned.append(PlannedFile(path, change, added, removed))
    return tuple(planned), patches


def check_path(path: str) -> str:
    parts = path.split("/")
    if (not path or path.startswith("/") or "\\" in path or any(p in ("", ".", "..") for p in parts)
            or parts[0] == ".git" or len(path) > 400):
        raise PullRequestRefused(f"'{path[:100]}' is no path inside the repository.", code="invalid_input")
    if path.startswith(WORKFLOWS):
        raise PullRequestRefused(f"{path}: a workflow file is not written (GitHub needs another token scope for it, "
                                 "and a project reviews such changes by hand).", code="invalid_input")
    return path


# --- the texts that disclose AI ---------------------------------------------------------------------------------------

def commit_message(message: str, assistant: str) -> str:
    """The commit message with `Assisted-by: <assistant>` when an AI wrote the change; `Co-authored-by:` is refused."""
    text = check_text(message, "commit message", MESSAGE_CAP)
    if FORBIDDEN_TRAILER in text.lower():
        raise PullRequestRefused("The commit message names a co-author; an AI is named with 'Assisted-by:' instead "
                                 "(the framework adds it).", code="invalid_input")
    if assistant and "assisted-by:" not in text.lower():
        text += f"\n\nAssisted-by: {assistant}"
    return text


def pull_body(body: str, assistant: str) -> str:
    """The pull request's text, with the AI disclosure and the footer when an AI wrote the change."""
    text = check_text(body, "pull request's text", BODY_CAP)
    if not assistant:
        return text
    if DISCLOSURE_WORDS not in text.lower():
        text += (f"\n\nAI usage disclosure: YES - the change and this text were written with {assistant}; the "
                 "submitter reviewed every line and confirmed each step.")
    footer = f"_Written with {assistant}_"
    if footer.lower() not in text.lower():
        text += f"\n\n{footer}"
    return text


# --- the token --------------------------------------------------------------------------------------------------------

def pr_secret(framework: Any) -> str:
    """The name of the token that writes: github_pr_token, else a classic token in github_token, else "". With the
    vault in the store service (part 3e-2) a token's kind cannot be read here: github_token is taken as it is, and
    GitHub refuses a token that may not write (said as its refusal)."""
    from orchestrator.Core.secret_send import in_service, stored
    secrets = getattr(framework, "secrets_manager", None)
    if stored(secrets, gh.PR_SECRET):
        return gh.PR_SECRET
    if secrets is None or not stored(secrets, gh.READ_SECRET):
        return ""
    if in_service(secrets):
        return gh.READ_SECRET
    try:
        read = str(secrets.get_secret(gh.READ_SECRET) or "")
    except Exception:  # noqa: BLE001 - a vault that cannot be read: no token
        return ""
    return gh.READ_SECRET if read.startswith(CLASSIC_PREFIX) else ""


def writer_for(framework: Any) -> "GitHubWriter":
    """The writer with the person's pull-request token; refused offline and without a token."""
    from orchestrator.utils.locality import offline_mode
    if offline_mode(getattr(framework, "config", None)):
        raise gh.UpstreamError("Offline mode: GitHub is not asked.", code="offline")
    factory = getattr(framework, "github_writer_factory", None)      # tests give a stand-in with a fake network
    if callable(factory):
        return factory()
    secret = pr_secret(framework)
    if not secret:
        raise PullRequestRefused("No token that may write is stored: a pull request needs a classic GitHub token with "
                                 f"public_repo under the name {gh.PR_SECRET} (or a classic token in "
                                 f"{gh.READ_SECRET}) in the framework's key management.", code="no_token")
    return GitHubWriter(secrets=getattr(framework, "secrets_manager", None), secret=secret)


def assistant_of(framework: Any) -> str:
    """Ditto's own name for the trailer: the model of its AI settings, else 'Ditto'."""
    config = getattr(framework, "config", None)
    getter = getattr(config, "get", None)
    model = str(getter("ai_model", "") or "").strip() if callable(getter) else ""
    name = f"{model} (Ditto in the LLM Cross-Compiler Framework)" if model else "Ditto (LLM Cross-Compiler Framework)"
    return name[:ASSISTANT_CAP] if _ASSISTANT.match(name[:ASSISTANT_CAP]) else "Ditto (LLM Cross-Compiler Framework)"


# --- results ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Forked:
    repository: str
    fork: str
    address: str


@dataclass(frozen=True)
class Pushed:
    repository: str
    fork: str
    branch: str
    commit: str
    base: str
    files: Tuple[PlannedFile, ...]
    address: str


@dataclass(frozen=True)
class OpenPull:
    number: int
    title: str
    address: str


@dataclass(frozen=True)
class Opened:
    repository: str
    number: int
    address: str
    head: str
    base: str


# --- the writer -------------------------------------------------------------------------------------------------------

class GitHubWriter(gh.GitHubReader):
    """GitHub's REST API with the person's pull-request token: the reader's limits, refusals and checks, and the three
    steps. Every step checks the repository against the manifest first."""

    def _send(self, kind: str, method: str, path: str, body: Optional[Dict[str, Any]] = None,
              ok: Tuple[int, ...] = (200,)) -> Any:
        answer = self._call(kind, method, path, body=body, ok=ok)
        try:
            return json.loads(answer.body.decode("utf-8")) if answer.body else {}
        except ValueError:
            raise gh.UpstreamError("GitHub's answer is no JSON.") from None

    def login(self) -> str:
        data = self._send("core", "GET", "/user")
        login = str((data or {}).get("login") or "") if isinstance(data, dict) else ""
        if not re.match(r"^[A-Za-z0-9-]{1,39}$", login):
            raise gh.UpstreamError("GitHub did not name the token's account.")
        return login

    def fork_of(self, repository: str, login: str) -> str:
        """The person's fork of the repository as owner/name, or "" when there is none yet."""
        name = repository.split("/", 1)[1]
        try:
            data = self._send("core", "GET", f"/repos/{login}/{name}")
        except gh.UpstreamError as e:
            if e.status == 404:
                return ""
            raise
        parent = str(((data or {}).get("parent") or {}).get("full_name") or "").lower()
        source = str(((data or {}).get("source") or {}).get("full_name") or "").lower()
        if not (data or {}).get("fork") or repository not in (parent, source):
            raise PullRequestRefused(f"{login}/{name} exists and is no fork of {repository}; the framework does not "
                                     "write into it.", code="invalid_input")
        return f"{login}/{name}".lower()

    def fork(self, repository: str, assistant: str = "") -> Forked:
        repository = require_stance(repository, check_assistant(assistant)).repository
        login = self.login()
        existing = self.fork_of(repository, login)
        if existing:
            return Forked(repository, existing, f"https://github.com/{existing}")
        data = self._send("core", "POST", f"/repos/{repository}/forks", {"default_branch_only": True}, ok=(202, 200))
        fork = str((data or {}).get("full_name") or "").lower() if isinstance(data, dict) else ""
        if not fork:
            raise gh.UpstreamError("GitHub did not name the fork.")
        return Forked(repository, fork, f"https://github.com/{fork}")

    # -- push -------------------------------------------------------------------------------------------------------

    def _tree(self, repository: str, sha: str, cache: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        if sha not in cache:
            data = self._send("core", "GET", f"/repos/{repository}/git/trees/{sha}")
            cache[sha] = [e for e in (data or {}).get("tree") or [] if isinstance(e, dict)] if isinstance(
                data, dict) else []
        return cache[sha]

    def _entry(self, repository: str, root: str, path: str, cache: Dict[str, List[Dict[str, Any]]]
               ) -> Optional[Dict[str, Any]]:
        """The tree entry of `path` at the root tree, or None when the file is not there."""
        sha = root
        parts = path.split("/")
        for depth, part in enumerate(parts):
            entry = next((e for e in self._tree(repository, sha, cache) if e.get("path") == part), None)
            if entry is None:
                return None
            if depth == len(parts) - 1:
                return entry
            if entry.get("type") != "tree":
                return None
            sha = str(entry.get("sha") or "")
        return None

    def _read_blob(self, repository: str, sha: str, path: str) -> str:
        data = self._send("core", "GET", f"/repos/{repository}/git/blobs/{sha}")
        if not isinstance(data, dict) or int(data.get("size") or 0) > FILE_CAP:
            raise PullRequestRefused(f"{path} is larger than the framework writes ({FILE_CAP} bytes).",
                                     code="invalid_input")
        try:
            raw = base64.b64decode(str(data.get("content") or ""))
            return raw.decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            raise PullRequestRefused(f"{path} is no UTF-8 text; a binary file is not written.",
                                     code="invalid_input") from None

    def push(self, repository: str, base: str, diff: str, message: str, branch: str, assistant: str = "") -> Pushed:
        repository = require_stance(repository, check_assistant(assistant)).repository
        base, branch = check_sha(base), check_branch(branch)
        planned, patches = plan_diff(diff)
        text = commit_message(message, check_assistant(assistant))
        login = self.login()
        fork = self.fork_of(repository, login)
        if not fork:
            raise PullRequestRefused(f"There is no fork of {repository} for {login} yet; the step fork makes it.",
                                     code="invalid_input")
        commit = self._send("core", "GET", f"/repos/{repository}/git/commits/{base}")
        root = str(((commit or {}).get("tree") or {}).get("sha") or "") if isinstance(commit, dict) else ""
        if not root:
            raise gh.UpstreamError(f"GitHub did not name the tree of {base[:12]}.")
        cache: Dict[str, List[Dict[str, Any]]] = {}
        changes: List[Tuple[str, str, Optional[str]]] = []      # (path, mode, new text or None for a deletion)
        for (old, new, hunks), item in zip(patches, planned):
            entry = self._entry(repository, root, item.path, cache)
            if item.change == "added":
                if entry is not None:
                    raise PullRequestRefused(f"{item.path} exists at {base[:12]}; the diff adds it.",
                                             code="invalid_input")
                current, mode = "", "100644"
            else:
                if entry is None:
                    raise PullRequestRefused(f"{item.path} is not in {repository} at {base[:12]}.",
                                             code="invalid_input")
                mode = str(entry.get("mode") or "")
                if entry.get("type") != "blob" or mode not in ("100644", "100755"):
                    raise PullRequestRefused(f"{item.path} is no plain file (a link or a submodule is not written).",
                                             code="invalid_input")
                current = self._read_blob(repository, str(entry.get("sha") or ""), item.path)
            try:
                result = unified_diff.apply_hunks(item.path, current, hunks)
            except ValueError as e:
                raise PullRequestRefused(f"The diff does not apply: {e} (at {base[:12]}).",
                                         code="invalid_input") from None
            if item.change == "deleted" and result.strip():
                raise PullRequestRefused(f"{item.path}: the diff deletes the file but leaves text in it.",
                                         code="invalid_input")
            changes.append((item.path, mode, None if item.change == "deleted" else result))
        # Everything applied: now the writes, in GitHub's order (nothing above wrote anything).
        tree = []
        for path, mode, content in changes:
            if content is None:
                tree.append({"path": path, "mode": mode, "type": "blob", "sha": None})
                continue
            blob = self._send("core", "POST", f"/repos/{fork}/git/blobs", {"content": content, "encoding": "utf-8"},
                              ok=(201,))
            tree.append({"path": path, "mode": mode, "type": "blob", "sha": str((blob or {}).get("sha") or "")})
        made = self._send("core", "POST", f"/repos/{fork}/git/trees", {"base_tree": root, "tree": tree}, ok=(201,))
        written = self._send("core", "POST", f"/repos/{fork}/git/commits",
                             {"message": text, "tree": str((made or {}).get("sha") or ""), "parents": [base]},
                             ok=(201,))
        sha = str((written or {}).get("sha") or "")
        try:
            self._send("core", "POST", f"/repos/{fork}/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha},
                       ok=(201,))
        except gh.UpstreamError as e:
            if e.status == 422:
                raise PullRequestRefused(f"The branch {branch} exists in {fork}; the framework never moves a branch. "
                                         "Name another.", code="invalid_input") from None
            raise
        return Pushed(repository, fork, branch, sha, base, planned, f"https://github.com/{fork}/tree/{branch}")

    # -- open -------------------------------------------------------------------------------------------------------

    def open_pulls(self, repository: str, login: str) -> List[OpenPull]:
        from urllib.parse import quote
        query = f"is:pr is:open repo:{repository} author:{login}"
        data = self._send("search", "GET", f"/search/issues?q={quote(query)}&per_page=10")
        items = (data or {}).get("items") or [] if isinstance(data, dict) else []
        return [OpenPull(int(i.get("number") or 0), str(i.get("title") or "")[:300], str(i.get("html_url") or ""))
                for i in items if isinstance(i, dict)]

    def default_branch(self, repository: str) -> str:
        data = self._send("core", "GET", f"/repos/{repository}")
        name = str((data or {}).get("default_branch") or "") if isinstance(data, dict) else ""
        return check_branch(name) if name else "master"

    def open(self, repository: str, branch: str, title: str, body: str, assistant: str = "",
             base_branch: str = "") -> Opened:
        repository = require_stance(repository, check_assistant(assistant)).repository
        branch = check_branch(branch)
        title = check_text(title, "title", TITLE_CAP)
        if "\n" in title:
            raise PullRequestRefused("The title is one line.", code="invalid_input")
        text = pull_body(body, check_assistant(assistant))
        login = self.login()
        open_now = self.open_pulls(repository, login)
        if len(open_now) >= OPEN_AT_ONCE:
            first = open_now[0]
            raise PullRequestRefused(f"{login} has an open pull request in {repository} already (#{first.number}, "
                                     f"{first.address}); one at a time.", code="limit_reached")
        base = check_branch(base_branch) if base_branch else self.default_branch(repository)
        data = self._send("core", "POST", f"/repos/{repository}/pulls",
                          {"title": title, "head": f"{login}:{branch}", "base": base, "body": text,
                           "maintainer_can_modify": True}, ok=(201,))
        number = int((data or {}).get("number") or 0) if isinstance(data, dict) else 0
        return Opened(repository, number, str((data or {}).get("html_url") or ""), f"{login}:{branch}", base)


__all__ = ["ALLOWED", "CLASSIC_PREFIX", "DIFF_CAP", "Forked", "GitHubWriter", "MAX_FILES", "NOT_STATED",
           "OPEN_AT_ONCE", "OpenPull", "Opened", "PlannedFile", "PullRequestRefused", "Pushed", "REFUSED", "STANCES",
           "Stance", "assistant_of", "check_assistant", "check_branch", "check_not_community", "check_path",
           "check_sha", "check_text", "commit_message", "plan_diff", "pr_secret", "pull_body", "require_stance",
           "stance", "writer_for"]
