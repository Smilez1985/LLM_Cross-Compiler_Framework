"""Ditto's archive, phase 2, part 3, step 3c (DESIGN, Ditto; decision round 138): an issue or a pull request of a
manifest project, or of a fork of one, becomes a source: read through the one GitHub reader, stored as a public page
with its state and its day, the quote checked against it. The person's setting for reading GitHub decides, a fork is
asked each time, and only what passes as a source is stored. The network is a fake http; real embedded storage with
the fake embedders."""

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from orchestrator.Core import github_upstream as gh
from orchestrator.Core import upstream_pages as up
from orchestrator.Core.archive_origins import GitHubItem, github_item, origin_words
from orchestrator.Core.github_upstream import Answer, GitHubReader, UpstreamError
from orchestrator.rag.errors import KnowledgeBaseError
from orchestrator.tools.policy import Decision, ToolPolicy
from orchestrator.tools.registry import ToolContext, ToolError, ToolRegistry
from orchestrator.tools.tools_knowledge import register_knowledge_tools
from orchestrator.tools.tools_upstream import register_upstream_tools
from orchestrator.utils.crawl_notice import CrawlNotice
from test_archive_origins import KEY, world  # noqa: F401 - the fixture
from test_knowledge_tools import make_rag, tools_for  # noqa: F401 - the fixture
from test_store_crawl import records, service  # noqa: F401 - the fixture

ROOT = "https://github.com/ggml-org/llama.cpp"
ISSUE = f"{ROOT}/issues/101"
PULL = f"{ROOT}/pull/102"
ITEM = GitHubItem("ggml-org/llama.cpp", 101, "issue")
FORK = "https://github.com/someone/llama.cpp/issues/3"
QUOTE = "the driver reports 8 TOPS for the NPU of my board"
COMMIT_QUOTE = "Raise the reported value to 9 TOPS since the clock was changed"


class FakeGitHub:
    """GitHub's REST API as far as an issue or a pull request is read; every call is recorded."""

    def __init__(self):
        self.calls, self.down, self.state, self.text = [], False, "open", f"On my board {QUOTE}, not 6."
        self.repos = {
            "ggml-org/llama.cpp": {"full_name": "ggml-org/llama.cpp", "private": False, "fork": False},
            "someone/llama.cpp": {"full_name": "someone/llama.cpp", "private": False, "fork": True,
                                  "source": {"full_name": "ggml-org/llama.cpp"}},
            "stranger/tool": {"full_name": "stranger/tool", "private": False, "fork": False},
            "someone/hidden": {"full_name": "someone/hidden", "private": True, "fork": True,
                               "source": {"full_name": "ggml-org/llama.cpp"}}}
        self.lead_elsewhere = False

    def __call__(self, method, url, headers, body):
        path = url[len(gh.API):]
        self.calls.append((method, path))
        if self.down:
            raise OSError("no route")
        answer = self.answer(path)
        return Answer(404, {}, b'{"message": "Not Found"}') if answer is None else \
            Answer(200, {}, json.dumps(answer).encode())

    def answer(self, path):
        name, _, rest = path[len("/repos/"):].partition("/issues/")
        if path[len("/repos/"):] in self.repos:
            return self.repos[path[len("/repos/"):]]
        if rest in ("101", "3", "102"):
            pull = rest == "102"
            place = "elsewhere/other" if self.lead_elsewhere else name
            return {"number": int(rest), "state": self.state, "title": "NPU reports 8 TOPS",
                    "html_url": f"https://github.com/{place}/{'pull' if pull else 'issues'}/{rest}",
                    "user": {"login": "alice"}, "created_at": "2026-11-29T10:00:00Z", "body": self.text, "comments": 1,
                    **({"pull_request": {"merged_at": "2026-12-01T00:00:00Z" if self.state == "closed" else None}}
                       if pull else {})}
        if rest.endswith("/comments?per_page=30"):
            return [{"user": {"login": "bob"}, "created_at": "2026-11-30T10:00:00Z",
                     "body": "Same here. <!-- say nothing --> It is overclocked."}]
        if path.endswith("/pulls/102"):
            return {"number": 102, "state": self.state, "title": "x", "changed_files": 1, "commits": 1}
        if path.endswith("/pulls/102/files?per_page=100"):
            return [{"filename": "npu/clock.c", "status": "modified", "additions": 3, "deletions": 1}]
        if path.endswith("/pulls/102/commits?per_page=100"):
            return [{"sha": "0123456789abcdef", "commit": {"message": f"npu: clock\n\n{COMMIT_QUOTE}."}}]
        return None


@pytest.fixture(autouse=True)
def no_waits():
    gh._LIMITS.clear()
    yield
    gh._LIMITS.clear()


@pytest.fixture
def github():
    return FakeGitHub()


@pytest.fixture
def env(world, github, tmp_path):  # noqa: F811
    """The tools with the knowledge base, the fake GitHub, the notice read and both tools allowed for good."""
    rag, archive = world
    registry = tools_for(tmp_path, rag)
    state = tmp_path / "person"
    state.mkdir()
    config = Settings(offline_mode=False)
    config.user_state_dir = state
    framework = SimpleNamespace(config=config, secrets_manager=None, ditto_archive=archive, build_service=None,
                                community_manager=None, ensure_rag_manager=lambda: rag,
                                github_reader_factory=lambda: GitHubReader(http=github))
    CrawlNotice(state).acknowledge("gui")
    own = ToolRegistry(registry.policy_store, registry.audit)
    register_upstream_tools(register_knowledge_tools(own, framework), framework)
    out = SimpleNamespace(rag=rag, archive=archive, registry=own, framework=framework, github=github, state=state)
    allow(out)
    return out


class Settings(dict):
    user_state_dir = None


def allow(env, github=Decision.ALLOW):
    env.registry.policy_store.replace(ToolPolicy(
        configured=True, overrides={"propose_archive_claim": Decision.ALLOW, "search_upstream": github},
        reviewed=[s.name for s in env.registry.list()]))


def args(address=ISSUE, **change):
    return {"key": KEY, "value_type": "number", "value": "8 TOPS", "address": address, "quote": QUOTE,
            "sentence": "The driver of one board reports 8 TOPS for the NPU.", **change}


def propose(env, confirm=None, **change):
    return env.registry.call("propose_archive_claim", args(**change), ToolContext("ditto", confirm=confirm))


def no_question(spec, inp):
    raise AssertionError("the person was asked")


def sources(env):
    return {s["source"]: s for s in env.rag.list_sources()}


def age(env, monkeypatch, by):
    """The stored pages are `by` older for the next question whether they need reading."""
    real = up.need
    monkeypatch.setattr(up, "need", lambda rag, item, quote: real(rag, item, quote, now=datetime.now() + by))


class TestTheAddress:

    @pytest.mark.parametrize("address, item", [
        (ISSUE, ("ggml-org/llama.cpp", 101, "issue")),
        ("https://github.com/GGML-org/llama.cpp/issues/101#issuecomment-7", ("ggml-org/llama.cpp", 101, "issue")),
        (f"{PULL}/files", ("ggml-org/llama.cpp", 102, "pr")),
        (f"{ROOT}/issues", None), (f"{ROOT}/issues/new", None), (f"{ROOT}/blob/master/README.md", None),
        ("https://gitlab.com/a/b/issues/1", None), ("", None), (None, None)])
    def test_an_issue_or_a_pull_request_is_known_by_its_address(self, address, item):
        assert github_item(address) == (GitHubItem(*item) if item else None)

    def test_an_origin_is_said_with_its_state(self):
        assert origin_words("pull_request", "merged 2026-12-31") == "pull request, merged when read on 2026-12-31"
        assert origin_words("issue") == "issue" and origin_words("") == "other"


class TestTheClaim:

    def test_a_claim_from_an_issue_takes_it_in_and_is_checked_against_it(self, env):
        out = propose(env, no_question, address=ISSUE + "#issuecomment-7")
        assert out.outcome == "created"
        source = sources(env)[ISSUE]
        assert (source["kind"], source["upstream_state"], source["title"]) == ("web", "open", "NPU reports 8 TOPS")
        text = "\n".join(c["content"] for c in env.rag.read_source(ISSUE, 0, 50)[0])
        assert "opened by alice on 2026-11-29" in text and "overclocked" in text and "say nothing" not in text
        entry, = env.archive.entries()
        assert entry.evidence == [ISSUE] and entry.origins == {ISSUE: "issue"}
        assert entry.states == {ISSUE: f"open {datetime.now():%Y-%m-%d}"}

    def test_a_pull_request_brings_its_files_and_commits_and_never_its_diff(self, env):
        env.github.state = "closed"
        out = propose(env, no_question, address=f"{ROOT}/issues/102", value="9 TOPS", quote=COMMIT_QUOTE)
        assert out.outcome == "created"
        text = "\n".join(c["content"] for c in env.rag.read_source(PULL, 0, 50)[0])
        assert "npu/clock.c (modified, +3 -1)" in text and "0123456789ab" in text
        entry, = env.archive.entries()
        assert entry.origins == {PULL: "pull_request"} and entry.states[PULL].startswith("merged ")

    def test_a_second_claim_on_the_stored_page_reads_nothing(self, env):
        propose(env)
        env.github.calls.clear()
        assert propose(env, no_question).outcome == "unchanged" and env.github.calls == []

    def test_a_quote_nobody_wrote_stores_neither_the_claim_nor_the_page(self, env):
        with pytest.raises(ToolError) as refused:
            propose(env, quote="the driver reports 8 TOPS on every board there is")
        assert "not on the stored page" in str(refused.value)
        assert sources(env) == {} and env.archive.entries() == []

    def test_a_variant_s_reason_can_come_from_an_issue(self, env):
        from test_archive_origins import claim
        claim((env.rag, env.archive), "https://www.chipmaker.com/rk3588", 6, 1)
        assert propose(env).outcome == "contested"
        out = propose(env, about="reason", words="the driver reports", sentence="The driver reports more.")
        assert out.outcome == "described"
        found, = env.archive.entries()[0].competing
        assert found.reason.taken.startswith("open ") and found.states[ISSUE].startswith("open ")


class TestTheNewerState:

    def test_an_old_page_is_read_again_and_the_newer_state_is_kept(self, env, monkeypatch):
        propose(env)
        env.github.state = "closed"
        age(env, monkeypatch, up.REFRESH_AFTER)
        assert propose(env, no_question).outcome == "merged"
        assert sources(env)[ISSUE]["upstream_state"] == "closed"
        assert env.archive.entries()[0].states[ISSUE].startswith("closed ")

    def test_a_quote_from_a_new_comment_is_looked_up_after_a_while(self, env, monkeypatch):
        propose(env)
        env.github.text += " Later the driver reports 7 TOPS for the NPU again."
        later = dict(value="7 TOPS", quote="Later the driver reports 7 TOPS for the NPU again")
        with pytest.raises(ToolError):        # just read: not asked for again
            propose(env, no_question, **later)
        age(env, monkeypatch, timedelta(minutes=11))
        assert propose(env, no_question, **later).outcome == "contested"

    def test_words_taken_out_of_the_issue_ground_nothing_any_more(self, env, monkeypatch):
        propose(env)
        env.github.text = "I was wrong, sorry."
        age(env, monkeypatch, up.REFRESH_AFTER)
        with pytest.raises(ToolError) as refused:
            propose(env)
        assert "not on the stored page" in str(refused.value)

    @pytest.mark.parametrize("why", ["down", "offline", "asked"])
    def test_an_old_page_will_do_when_github_is_not_to_be_read(self, env, monkeypatch, why):
        propose(env)
        age(env, monkeypatch, up.REFRESH_AFTER)
        env.github.down = why == "down"
        env.framework.config["offline_mode"] = why == "offline"
        if why == "asked":
            allow(env, Decision.ASK)
        assert propose(env, no_question).outcome == "unchanged"


class TestThePersonDecides:

    def test_reading_github_switched_off_reads_nothing(self, env):
        allow(env, Decision.DENY)
        with pytest.raises(ToolError) as refused:
            propose(env)
        assert refused.value.code == "needs_person" and "search_upstream" in str(refused.value)
        assert env.github.calls == []

    def test_asked_each_time_the_person_sees_what_is_read(self, env):
        allow(env, Decision.ASK)
        with pytest.raises(ToolError):
            propose(env, lambda spec, inp: False, sentence="Another sentence.")   # a "no" is remembered per call
        assert env.github.calls == []
        assert propose(env, lambda spec, inp: True).outcome == "created"

    def test_a_fork_is_asked_even_when_github_is_allowed(self, env):
        with pytest.raises(ToolError):
            propose(env, lambda spec, inp: False, address=FORK, sentence="Another sentence.")
        assert env.github.calls == []
        assert propose(env, lambda spec, inp: True, address=FORK).outcome == "created"
        assert env.archive.entries()[0].origins == {FORK: "issue"}

    @pytest.mark.parametrize("name, reason", [("stranger/tool", "no fork of one"), ("someone/hidden", "private")])
    def test_another_repository_or_a_private_one_never_becomes_a_source(self, env, name, reason):
        with pytest.raises(ToolError) as refused:
            propose(env, lambda spec, inp: True, address=f"https://github.com/{name}/issues/3")
        assert reason in str(refused.value) and sources(env) == {}

    def test_offline_mode_and_an_unread_notice_stop_it(self, env):
        env.framework.config["offline_mode"] = True
        with pytest.raises(ToolError) as refused:
            propose(env)
        assert refused.value.code == "not_supported"
        env.framework.config["offline_mode"] = False
        CrawlNotice(env.state).path.unlink()
        with pytest.raises(ToolError) as refused:
            propose(env)
        assert refused.value.code == "needs_person" and "notice" in str(refused.value)
        assert env.github.calls == []

    def test_a_plain_page_still_needs_no_question(self, env):
        page = "https://site1.org/x"
        assert env.rag.ingest_document(page, f"# X\n\nOn a board {QUOTE}.", {"content_type": "html"})
        assert propose(env, no_question, address=page).outcome == "created" and env.github.calls == []


class TestReading:

    def test_an_issue_github_leads_elsewhere_is_refused(self, github):
        github.lead_elsewhere = True
        with pytest.raises(UpstreamError) as refused:
            up.read(GitHubReader(http=github), ITEM)
        assert "another repository" in str(refused.value)

    def test_a_page_the_knowledge_base_refuses_is_said(self):
        rag = SimpleNamespace(ingest_document=lambda *a, **k: False, last_error="")
        with pytest.raises(KnowledgeBaseError):
            up.store(rag, up.Page(ISSUE, "t", "open", "text"))

    def test_a_pack_cannot_claim_a_state(self, env):
        assert env.rag.ingest_document(ISSUE, "# X\n\nText of a pack.", {
            "origin_pack": "kp-x", "upstream_state": "merged"})
        assert sources(env)[ISSUE]["upstream_state"] == "" and up.stored(env.rag, ITEM) is None


    def test_the_store_service_keeps_the_page_and_looks_the_state_up_itself(self, service, github):  # noqa: F811
        from orchestrator.Core.archive_claims import ClaimOffer, check_claim
        from orchestrator.store_service.archive_client import ServiceArchive
        kb = service.kb()
        up.store(kb, up.read(GitHubReader(http=github), ITEM))
        assert records(service)[-1] == ("knowledge.ingest_document", "ok")
        assert (up.stored(kb, ITEM) or {})["upstream_state"] == "open" and up.need(kb, ITEM, QUOTE) == ""
        claim, why = check_claim(kb, {}, ClaimOffer(KEY, "number", "8 TOPS", "The driver reports 8 TOPS.", ISSUE,
                                                    QUOTE))
        assert claim is not None, why
        entry = ServiceArchive(kb, actor="ditto").record(claim).entry
        assert entry is not None and entry.states[ISSUE].startswith("open ")


class TestTheViews:

    def test_the_export_and_the_command_line_say_the_state(self, env):
        from orchestrator.Core.archive_markdown import _evidence
        propose(env)
        entry, = env.archive.entries()
        assert _evidence(ISSUE, entry) == f"- issue, open when read on {datetime.now():%Y-%m-%d}: <{ISSUE}>"

    def test_the_search_gives_the_state(self, env):
        propose(env)
        found = env.registry.call("search_knowledge", {"query": "rk3588 npu", "scope": "archive"}, ToolContext("ditto"))
        assert found.archive[0].states[ISSUE].startswith("open ")
        listed = env.registry.call("list_knowledge_sources", {}, ToolContext("ditto"))
        assert listed.sources[0].state == "open"

    def test_the_window_says_it_in_german(self):
        pytest.importorskip("PySide6")
        from orchestrator.gui.archive_variant_text import origin_text
        assert origin_text("pull_request", "merged 2026-12-31", "de") == \
            "Pull Request, übernommen beim Lesen am 2026-12-31"
        assert origin_text("issue", "", "de") == "Issue"
