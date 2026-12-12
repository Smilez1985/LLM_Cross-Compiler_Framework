#!/usr/bin/env python3
"""
An AI proposes a pull request to a project llmcf uses, where it solved a problem locally: `upstream_pull_request`
(DESIGN, Ditto, the local runtime and the LLM layer; DESIGN round 135 and 136; Core/github_pull_request.py).

An optional tool: refused until the person enables it, and then asked on every call, confirmed in the framework's own
window (no standing approval, grants.NEVER_GRANT; never under a delegation, delegation.NEVER_DELEGATE). Ditto calls it
itself; an AI app over MCP may call it as well, and names its model. Actions, one step per call:

- fork: the person's fork of the repository;
- push: the AI's local fix as a unified diff against a stated upstream commit, written as one commit on a new branch of
  the fork (the commit message gets `Assisted-by: <assistant>`);
- open: the pull request from that branch (its text gets the AI disclosure and `_Written with <assistant>_`); at most
  one open pull request of the person per repository.

The question shows the repository, the project's stance on AI pull requests from the manifest (for a project that says
nothing, the rules files it has, read from GitHub first), and for push the whole diff and the commit message, for open
the title and the whole text, as they will be sent. A project that refuses AI pull requests (whisper.cpp) ends the
call before the question: Ditto shows its local solution instead.
"""

from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orchestrator.Core import github_pull_request as pr
from orchestrator.Core import github_upstream as gh
from orchestrator.tools.output import ToolOutput, fact
from orchestrator.tools.policy import Decision, ToolTier
from orchestrator.tools.registry import ToolContext, ToolError, ToolRegistry, ToolSpec
from orchestrator.tools.spec import CallFacts, Fact, FieldMeta, ToolLimits

TOOL = "upstream_pull_request"
AI_TEXT = "written by the AI client"
PER_DAY = 10
RULES_SHOWN = 1500          # characters of each rules file in the question
DITTO = "ditto"
ACTIONS = ("fork", "push", "open")


class UpstreamPullRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["fork", "push", "open"] = Field(
        description="fork: the person's fork of the repository; push: your local fix as one commit on a new branch "
                    "of the fork; open: the pull request from that branch")
    repository: str = Field(min_length=3, max_length=200,
                            description="A GitHub repository of the manifest: owner/name or the manifest entry's name "
                                        "(e.g. 'ggml-org/llama.cpp' or 'llama_cpp')")
    base: Optional[str] = Field(default=None, min_length=40, max_length=40,
                                description="push: the full upstream commit id the diff is made against")
    diff: Optional[str] = Field(default=None, min_length=10, max_length=pr.DIFF_CAP,
                                description="push: the change as a unified diff with '--- a/path' and '+++ b/path' "
                                            "lines, paths relative to the repository's root")
    message: Optional[str] = Field(default=None, min_length=3, max_length=pr.MESSAGE_CAP,
                                   description="push: the commit message, a short first line in the project's style "
                                               "(the framework adds the Assisted-by trailer)")
    branch: Optional[str] = Field(default=None, min_length=1, max_length=100,
                                  description="push: the new branch of the fork; open: the branch to propose")
    title: Optional[str] = Field(default=None, min_length=3, max_length=pr.TITLE_CAP,
                                 description="open: the pull request's title, one line")
    body: Optional[str] = Field(default=None, min_length=3, max_length=pr.BODY_CAP,
                                description="open: the pull request's text, following the project's pull-request "
                                            "template (the framework adds the AI disclosure where it is missing)")
    base_branch: Optional[str] = Field(default=None, min_length=1, max_length=100,
                                       description="open: the branch of the repository to merge into; without it the "
                                                   "repository's default branch")
    assistant: Optional[str] = Field(default=None, min_length=1, max_length=pr.ASSISTANT_CAP,
                                     description="The name of the AI model that wrote the change, for the "
                                                 "Assisted-by trailer and the disclosure; needed from an AI app, "
                                                 "Ditto's own model otherwise")

    @model_validator(mode="after")
    def _fits(self) -> "UpstreamPullRequestIn":
        needs = {"push": ("base", "diff", "message", "branch"), "open": ("branch", "title", "body")}.get(self.action,
                                                                                                          ())
        missing = [name for name in needs if not getattr(self, name)]
        if missing:
            raise ValueError(f"{self.action} needs {', '.join(missing)}")
        return self


class PlannedFileOut(BaseModel):
    path: str
    change: str
    added: int
    removed: int


class UpstreamPullRequestOut(ToolOutput):
    action: str
    repository: str
    fork: str = ""
    branch: str = ""
    commit: str = ""
    base: str = ""
    files: List[PlannedFileOut] = Field(default_factory=list)
    number: int = 0
    address: str = Field(default="", description="Where the person sees the fork, the branch or the pull request")


def person_step(framework: Any, registry: Any, actor: str, action: str, repository: str, *, assistant: str = "",
                base: str = "", diff: str = "", message: str = "", branch: str = "", title: str = "", body: str = "",
                base_branch: str = "") -> Tuple[Any, Optional[str]]:
    """One step taken by the person (`llm-cli upstream pr`, the Pull request tab of Ditto > Upstream Issues...), after
    their own yes there: the same checks and writes as the tool, audited as upstream_pr.<action>. `assistant` names
    the AI that wrote the change ("" for the person's own change: no trailer, no disclosure, and the stance of a
    project that refuses AI pull requests does not apply). Returns (the step's result, why the audit could not record
    it or None). PermissionError for an AI; github_upstream.UpstreamError when the step is refused or fails."""
    from orchestrator.tools.mcp_tokens import person_change
    from orchestrator.utils.actors import require_person
    require_person(actor, "Taking a pull-request step by hand")
    if action not in ACTIONS:
        raise ValueError(f"unknown step {action!r}")
    pr.check_not_community(framework, pr.stance(repository).repository)
    writer = pr.writer_for(framework)
    record: Dict[str, Any]
    if action == "fork":
        result: Any = writer.fork(repository, assistant)
        record = {"repository": result.repository, "fork": result.fork}
    elif action == "push":
        result = writer.push(repository, base, diff, message, branch, assistant)
        record = {"repository": result.repository, "fork": result.fork, "branch": result.branch,
                  "commit": result.commit, "base": result.base, "files": [f.path for f in result.files]}
    else:
        result = writer.open(repository, branch, title, body, assistant, base_branch)
        record = {"repository": result.repository, "number": result.number, "head": result.head,
                  "base": result.base, "address": result.address}
    record["assistant"] = assistant or None
    return result, person_change(registry, actor, f"upstream_pr.{action}", record)


def register_upstream_pr_tools(registry: ToolRegistry, framework: Any) -> ToolRegistry:

    def refusal(e: gh.UpstreamError) -> ToolError:
        code = {"rate_limited": "limit_reached", "offline": "not_supported", "invalid_input": "invalid_value",
                "not_found": "unknown_id", "no_token": "missing_information", "limit_reached": "limit_reached",
                "refused_by_project": "not_supported"}.get(e.code, "failed")
        nxt = {"refused_by_project": "Show the person your local solution and the diff instead; do not propose it "
                                     "upstream.",
               "no_token": "Tell the person that a pull request needs a classic GitHub token with public_repo in the "
                           "framework's key management; then call again.",
               "limit_reached": "Tell the person; the next pull request waits until the open one is closed.",
               "rate_limited": f"Wait {e.wait} seconds before the next call." if e.wait else "Wait before the next "
                                                                                              "call."}.get(
            e.code, "Check the inputs; nothing was written by this step." if e.code == "invalid_input"
            else "Check the repository; nothing more was sent.")
        return ToolError(str(e), code=code, next=nxt)

    def assistant_for(inp: UpstreamPullRequestIn, ctx: ToolContext) -> str:
        if inp.assistant:
            return pr.check_assistant(inp.assistant)
        if ctx.actor == DITTO:
            return pr.assistant_of(framework)
        raise ToolError("An AI app names the model that wrote the change (assistant), for the project's disclosure.",
                        code="missing_argument", field="assistant",
                        next="Call again with assistant set to your model's name.")

    def rules_facts(repository: str) -> List[Fact]:
        """The rules files of a repository whose stance the manifest does not state, read from GitHub."""
        rules = gh.reader_for(framework).rules(repository)
        if not rules.files:
            return [Fact("Project rules", f"{repository} has none of the usual rules files "
                                          f"({', '.join(gh.RULE_FILES)}); its README may say more.")]
        return [Fact(f"Rules: {f.path}", f.text[:RULES_SHOWN] + (" ..." if len(f.text) > RULES_SHOWN else ""),
                     f"{repository}, {f.path}") for f in rules.files]

    def prepare(inp: UpstreamPullRequestIn, ctx: ToolContext) -> CallFacts:
        try:
            assistant = assistant_for(inp, ctx)
            said = pr.require_stance(inp.repository, assistant)
            repo = pr.check_not_community(framework, said.repository)
            facts = [Fact("Repository", repo), Fact("Project's stance", said.text()),
                     Fact("Assistant named", assistant, AI_TEXT)]
            if said.value == pr.NOT_STATED:
                facts += rules_facts(repo)
            token = "the person's GitHub token for pull requests"
            bound = {"action": inp.action, "repository": repo, "assistant": assistant}
            if inp.action == "fork":
                consequence = (f"Asks GitHub, with {token}, to make the person's fork of {repo} (only its default "
                               "branch), or names the fork that exists. Nothing is proposed yet.")
            elif inp.action == "push":
                base, branch = pr.check_sha(inp.base or ""), pr.check_branch(inp.branch or "")
                planned, _ = pr.plan_diff(inp.diff or "")
                message = pr.commit_message(inp.message or "", assistant)
                files = "; ".join(f"{f.path} ({f.change}, +{f.added} -{f.removed})" for f in planned)
                facts += [Fact("Upstream commit", base), Fact("New branch of the fork", branch),
                          Fact("Files", files), Fact("Diff", inp.diff or "", AI_TEXT),
                          Fact("Commit message", message, AI_TEXT)]
                bound.update(base=base, branch=branch, diff=inp.diff or "", message=inp.message or "")
                consequence = (f"Writes {len(planned)} changed files as one commit on the new branch {branch} of the "
                               f"person's fork of {repo}, on upstream commit {base[:12]}, with {token}. The branch is "
                               "public; nothing is proposed to the project yet.")
            else:
                branch = pr.check_branch(inp.branch or "")
                base_branch = pr.check_branch(inp.base_branch) if inp.base_branch else ""
                title = pr.check_text(inp.title or "", "title", pr.TITLE_CAP)
                body = pr.pull_body(inp.body or "", assistant)
                facts += [Fact("From branch", branch), Fact("Into", base_branch or "the repository's default branch"),
                          Fact("Title", title, AI_TEXT), Fact("Text", body, AI_TEXT)]
                bound.update(branch=branch, base_branch=base_branch, title=title, body=inp.body or "")
                consequence = (f"Opens a public pull request in {repo} from the person's branch {branch}, in the "
                               f"person's name, with {token}; the project's maintainers see it at once. At most one "
                               "open pull request of the person per repository.")
        except gh.UpstreamError as e:
            raise refusal(e) from None
        return CallFacts(consequence=consequence, facts=tuple(facts), bound=bound, consequence_template=consequence)

    def upstream_pull_request(inp: UpstreamPullRequestIn, ctx: ToolContext) -> UpstreamPullRequestOut:
        bound = dict(ctx.facts.bound) if ctx.facts is not None else {}
        if bound.get("action") != inp.action or not bound.get("repository"):
            raise ToolError("The call is not bound to what the person was shown; nothing was sent.", code="failed",
                            next=f"Call {TOOL} again through the framework's tool registry.")
        repo, assistant = str(bound["repository"]), str(bound["assistant"])
        try:
            writer = pr.writer_for(framework)
            if inp.action == "fork":
                forked = writer.fork(repo, assistant)
                return UpstreamPullRequestOut(action="fork", repository=forked.repository, fork=forked.fork,
                                              address=forked.address)
            if inp.action == "push":
                pushed = writer.push(repo, str(bound["base"]), str(bound["diff"]), str(bound["message"]),
                                     str(bound["branch"]), assistant)
                return UpstreamPullRequestOut(action="push", repository=pushed.repository, fork=pushed.fork,
                                              branch=pushed.branch, commit=pushed.commit, base=pushed.base,
                                              files=[PlannedFileOut(**f.__dict__) for f in pushed.files],
                                              address=pushed.address)
            opened = writer.open(repo, str(bound["branch"]), str(bound["title"]), str(bound["body"]), assistant,
                                 str(bound.get("base_branch") or ""))
            return UpstreamPullRequestOut(action="open", repository=opened.repository, branch=opened.head,
                                          base=opened.base, number=opened.number, address=opened.address)
        except gh.UpstreamError as e:
            raise refusal(e) from None

    def summary(out: UpstreamPullRequestOut) -> str:
        if out.action == "fork":
            return f"The person's fork {fact(out.fork)} of {fact(out.repository)} is ready."
        if out.action == "push":
            return (f"Commit {fact(out.commit[:12])} with {fact(len(out.files))} files is on branch "
                    f"{fact(out.branch)} of {fact(out.fork)}.")
        return f"Pull request #{fact(out.number)} is open in {fact(out.repository)}: {fact(out.address)}"

    def notes(out: UpstreamPullRequestOut) -> List[str]:
        if out.action == "fork":
            return ["GitHub makes a new fork in the background; if push says there is no fork, wait a minute."]
        if out.action == "push":
            return ["Next: open, with the project's pull-request template filled in (search_upstream action rules)."]
        return ["Tell the person the address; answers of the maintainers come to the person, not to you."]

    registry.register(ToolSpec(
        TOOL, "Propose a pull request to a project the framework uses",
        "Proposes a fix you made locally to a project the framework uses (a GitHub repository of the manifest), one "
        "step per call: fork (the person's fork), push (your unified diff against a stated upstream commit, written "
        "as one commit on a new branch of the fork) and open (the pull request). Only for a fix you solved and tested "
        "locally, after reading the project's rules (search_upstream action rules). The person confirms every call "
        "in the framework's window, with the whole diff and text; a project that refuses AI pull requests is refused "
        "before anything is sent, and the person has at most one open pull request per repository. The framework "
        "adds 'Assisted-by:' and the AI disclosure. "
        'Example: {"action": "fork", "repository": "ggml-org/llama.cpp"}',
        ToolTier.EXTERNAL, UpstreamPullRequestIn, UpstreamPullRequestOut, upstream_pull_request, takes_context=True,
        open_world=True, prepare=prepare, channels=("framework",), default_decision=Decision.DENY,
        max_decision=Decision.ASK,
        fields={"repository": FieldMeta(kind="value"), "base": FieldMeta(kind="value"),
                "branch": FieldMeta(kind="value"), "base_branch": FieldMeta(kind="value")},
        examples=({"action": "fork", "repository": "ggml-org/llama.cpp"},
                  {"action": "push", "repository": "ggml-org/llama.cpp",
                   "base": "0123456789abcdef0123456789abcdef01234567", "branch": "fix-rknpu2-segfault",
                   "message": "ggml-cpu : fix a crash on RK3588",
                   "diff": "--- a/ggml/src/x.c\n+++ b/ggml/src/x.c\n@@ -1 +1 @@\n-a\n+b\n"},
                  {"action": "open", "repository": "ggml-org/llama.cpp", "branch": "fix-rknpu2-segfault",
                   "title": "ggml-cpu : fix a crash on RK3588", "body": "## Overview\n..."}),
        limits=ToolLimits(per_day=PER_DAY, what="pull-request steps"), notes=notes, summary=summary))
    return registry


__all__ = ["ACTIONS", "TOOL", "UpstreamPullRequestIn", "UpstreamPullRequestOut", "person_step",
           "register_upstream_pr_tools"]
