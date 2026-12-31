"""Ditto's archive, phase 2, part 3, step 3d (DESIGN, Ditto; decision round 138): a fork of a manifest project and how
it differs from it: read through the one GitHub reader, stored as a public page with its changes, and kept on every
variant that comes from the fork. The person is asked each time a fork is read; nobody but the framework sets the
differences. The network is a fake http and a fake table of tags; real embedded storage with the fake embedders."""

import json
import subprocess
from types import SimpleNamespace

import pytest

from orchestrator.Core import github_upstream as gh
from orchestrator.Core import upstream_forks as uf
from orchestrator.Core import upstream_pages as up
from orchestrator.Core.archive_origins import GitHubFork, github_fork
from orchestrator.Core.github_upstream import Answer, GitHubReader, UpstreamError
from orchestrator.tools.policy import Decision, ToolPolicy
from orchestrator.tools.registry import ToolContext, ToolError, ToolRegistry
from orchestrator.tools.tools_knowledge import register_knowledge_tools
from orchestrator.tools.tools_upstream import register_upstream_tools
from orchestrator.utils.crawl_notice import CrawlNotice
from test_archive_origins import KEY, claim, world  # noqa: F401 - the fixture
from test_knowledge_tools import make_rag, tools_for  # noqa: F401 - the fixture
from test_store_crawl import service  # noqa: F401 - the fixture

NAME = "someone/llama.cpp"
FORK = f"https://github.com/{NAME}"
VENDOR = "https://www.chipmaker.com/rk3588"
BASE, OLDER = "a" * 40, "b" * 40
QUOTE = "This fork drives the NPU with 8 TOPS on overclocked boards"
CHANGE = "static const int npu_clock_mhz = 1200;"


def repo(name, source="", private=False):
    return {"full_name": name, "private": private, "fork": bool(source), "description": f"{name}, faster",
            "default_branch": "main",
            **({"source": {"full_name": source, "default_branch": "master"}} if source else {})}


class FakeGitHub:
    """GitHub's REST API as far as a fork is read; every call is recorded."""

    def __init__(self):
        self.calls, self.ahead, self.pin = [], 2, {"ahead_by": 1234, "behind_by": 0}
        self.repos = {NAME: repo(NAME, "ggml-org/llama.cpp"), "stranger/tool": repo("stranger/tool"),
                      "someone/other": repo("someone/other", "stranger/tool"),
                      "someone/hidden": repo("someone/hidden", "ggml-org/llama.cpp", private=True)}
        self.files = [{"filename": "ggml/npu.c", "status": "modified", "additions": 3, "deletions": 1,
                       "patch": f"@@ -1 +1 @@\n-static const int npu_clock_mhz = 1000;\n+{CHANGE}"},
                      {"filename": "README.md", "status": "modified", "additions": 9, "deletions": 0,
                       "patch": "@@ -1 +1 @@\n-a\n+b"},
                      {"filename": "logo.png", "status": "added", "additions": 0, "deletions": 0}]
        self.commits = ["npu: raise the clock\n\nThe board is cooled.", "Build in /home/" + "somebody/work"]

    def __call__(self, method, url, headers, body):
        path = url[len(gh.API):]
        self.calls.append(path)
        if path.endswith("/readme?ref=main") or path.endswith("/readme?ref=feature%2Fnpu"):
            return Answer(200, {}, f"# Faster\n\n{QUOTE}.\n".encode())
        answer = self.answer(path[len("/repos/"):])
        return Answer(404, {}, b'{"message": "Not Found"}') if answer is None else \
            Answer(200, {}, json.dumps(answer).encode())

    def answer(self, path):
        if path in self.repos:
            return self.repos[path]
        if path in (f"{NAME}/compare/ggml-org:master...someone:main",
                    f"{NAME}/compare/ggml-org:master...someone:feature%2Fnpu"):
            return {"merge_base_commit": {"sha": BASE, "commit": {"committer": {"date": "2026-02-01T10:00:00Z"}}},
                    "ahead_by": self.ahead, "behind_by": 3400, "files": self.files,
                    "commits": [{"sha": str(i) * 40, "commit": {"message": m}}
                                for i, m in enumerate(self.commits, 1)]}
        if path.startswith(f"ggml-org/llama.cpp/compare/{BASE}...") and path.endswith("?per_page=1&page=2"):
            return self.pin
        if path == f"ggml-org/llama.cpp/commits?sha={BASE}&per_page=100":
            return [{"sha": BASE}, {"sha": OLDER}]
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
def tags():
    return {OLDER: ["b8000", "v0.4.0"]}


@pytest.fixture
def reader(github, tags):
    return GitHubReader(http=github, tags=lambda repository: tags)


class Settings(dict):
    user_state_dir = None


@pytest.fixture
def env(world, reader, github, tmp_path):  # noqa: F811
    """The tools with the knowledge base, the fake GitHub, the notice read and both tools allowed for good."""
    rag, archive = world
    registry = tools_for(tmp_path, rag)
    state = tmp_path / "person"
    state.mkdir()
    config = Settings(offline_mode=False)
    config.user_state_dir = state
    framework = SimpleNamespace(config=config, secrets_manager=None, ditto_archive=archive, build_service=None,
                                community_manager=None, ensure_rag_manager=lambda: rag,
                                github_reader_factory=lambda: reader)
    CrawlNotice(state).acknowledge("gui")
    own = ToolRegistry(registry.policy_store, registry.audit)
    register_upstream_tools(register_knowledge_tools(own, framework), framework)
    own.policy_store.replace(ToolPolicy(configured=True, reviewed=[s.name for s in own.list()], overrides={
        "propose_archive_claim": Decision.ALLOW, "search_upstream": Decision.ALLOW}))
    return SimpleNamespace(rag=rag, archive=archive, registry=own, framework=framework, github=github)


def yes(spec, inp):
    return True


def no(spec, inp):
    return False


def no_question(spec, inp):
    raise AssertionError("the person was asked")


def propose(env, confirm=yes, **change):
    return env.registry.call("propose_archive_claim", {
        "key": KEY, "value_type": "number", "value": "8 TOPS", "address": FORK, "quote": QUOTE,
        "sentence": "A fork drives the NPU with 8 TOPS.", **change}, ToolContext("ditto", confirm=confirm))


def variant(env):
    found, = env.archive.entries()[0].competing
    return found


@pytest.fixture
def forked(env):
    """The manufacturer's value with the fork's as its variant."""
    claim((env.rag, env.archive), VENDOR, 6, 1)
    assert propose(env).outcome == "contested"
    return env


class TestTheAddress:

    @pytest.mark.parametrize("address, branch", [
        (FORK, ""), (f"{FORK}/", ""), (f"{FORK}.git", ""), (f"{FORK}/tree/main", "main"),
        (f"{FORK}/tree/feature/npu", "feature/npu"), (f"{FORK}?tab=readme", "")])
    def test_a_repository_or_one_of_its_branches(self, address, branch):
        assert github_fork(address) == GitHubFork(NAME, branch)

    @pytest.mark.parametrize("address", [f"{FORK}/blob/main/README.md", f"{FORK}/issues/3",
                                         "https://github.com/someone", "https://gitlab.com/a/b", "", None])
    def test_everything_else_names_none(self, address):
        assert github_fork(address) is None

    def test_a_manifest_repository_s_front_page_stays_a_page_of_deep_ingest(self):
        assert up.named("https://github.com/ggml-org/llama.cpp") is None
        assert up.named(FORK) == GitHubFork(NAME, "") and up.named("http://github.com/someone/llama.cpp") is None

    @pytest.mark.parametrize("name", [NAME, FORK, f"{FORK}/tree/dev"])
    def test_the_person_names_a_fork_as_they_like(self, name):
        assert gh.fork_name(name) == (NAME, "dev" if name.endswith("dev") else "")
        assert gh.fork_name(name, "npu") == (NAME, "npu")

    @pytest.mark.parametrize("name, branch", [("llama", ""), ("", ""), ("https://gitlab.com/a/b", ""),
                                              (NAME, "../x"), (NAME, "-x"), (NAME, "a b")])
    def test_what_names_no_fork_is_refused(self, name, branch):
        with pytest.raises(UpstreamError) as refused:
            gh.fork_name(name, branch)
        assert refused.value.code == "invalid_input"


class TestReading:

    def test_the_differences_with_the_commit_it_was_made_on(self, reader):
        page, d = up.read_differences(reader, GitHubFork(NAME, ""))
        assert (d.repository, d.branch, d.upstream, d.base, d.base_day) == (
            NAME, "main", "ggml-org/llama.cpp", BASE, "2026-02-01")
        assert (d.tag, d.ahead, d.behind, d.pin_distance, d.files_total) == ("b8000, v0.4.0", 2, 3400, 1234, 3)
        assert d.pin == gh.manifest_repositories()["ggml-org/llama.cpp"].version
        assert d.files[0] == "ggml/npu.c (modified, +3 -1)" and d.commits[1] == "npu: raise the clock"
        assert page.address == d.address == FORK
        for words in (QUOTE, CHANGE, "The board is cooled.", "logo.png", "GitHub shows no text diff",
                      "Made for an older version", "tag b8000, v0.4.0"):
            assert words in page.text

    def test_a_branch_has_its_own_address(self, reader):
        page, d = up.read_differences(reader, GitHubFork(NAME, "feature/npu"))
        assert page.address == f"{FORK}/tree/feature/npu" and d.branch == "feature/npu"

    def test_a_readme_the_fork_did_not_change_is_the_upstream_s_and_not_read(self, reader, github):
        del github.files[1]
        page, _ = up.read_differences(reader, GitHubFork(NAME, ""))
        assert QUOTE not in page.text and not any("readme" in c for c in github.calls)

    def test_a_tag_of_the_commit_itself_needs_no_look_back(self, reader, github, tags):
        tags[BASE] = ["b8001"]
        assert up.read_differences(reader, GitHubFork(NAME, ""))[1].tag == "b8001"
        assert not any("/commits?" in c for c in github.calls)

    def test_without_tags_the_tag_is_unknown(self, reader, tags):
        tags.clear()
        page, d = up.read_differences(reader, GitHubFork(NAME, ""))
        assert d.tag == "" and "tag" not in uf.made_on(d)

    @pytest.mark.parametrize("answer, distance, words", [
        ({"ahead_by": 0, "behind_by": 7}, -7, "Made on a newer version: 7 commits"),
        ({"ahead_by": 0, "behind_by": 0}, 0, "Made on llmcf's version"), (None, None, "")])
    def test_how_llmcf_s_version_lies_to_it(self, reader, github, answer, distance, words):
        github.pin = answer
        d = up.read_differences(reader, GitHubFork(NAME, ""))[1]
        assert d.pin_distance == distance and uf.pin_words(d).startswith(words) and bool(uf.pin_words(d)) == bool(words)

    @pytest.mark.parametrize("pin", ["", "main", "../x", "releases"])
    def test_a_manifest_entry_without_a_version_names_none(self, reader, github, pin):
        fork = reader.differences(reader.repository(NAME), "", pin)
        assert (fork.pin, fork.pin_distance) == ("", None) and not any(BASE + "..." in c for c in github.calls)

    @pytest.mark.parametrize("name, reason", [("stranger/tool", "is no fork"), ("someone/hidden", "private"),
                                              ("someone/other", "no project of the manifest")])
    def test_another_repository_is_refused(self, reader, name, reason):
        with pytest.raises(UpstreamError) as refused:
            up.read(reader, GitHubFork(name, ""))
        assert reason in str(refused.value)

    def test_a_long_diff_is_cut_and_says_so(self, reader, github):
        github.files[0]["patch"] = "+x\n" * gh.FORK_DIFF_CAP
        text = up.read(reader, GitHubFork(NAME, "")).text
        assert "## Changes (their beginning)" in text and len(text) < gh.FORK_DIFF_CAP + 5000

    def test_the_tags_come_from_git_with_the_commit_of_an_annotated_one(self):
        from orchestrator.runtime.build.source import Git, repository_tags
        out = (f"{BASE}\trefs/tags/v1\n{OLDER}\trefs/tags/v1^{{}}\n{OLDER}\trefs/tags/b1\n{BASE}\trefs/heads/main\n"
               "nonsense\n")
        asked = []

        def run(argv, **kw):
            asked.append(argv)
            return subprocess.CompletedProcess(argv, 0, out, "")
        found = repository_tags("https://github.com/a/b.git", git=Git(runner=run, git="git"))
        assert found == {OLDER: ["v1", "b1"]}
        assert asked[0][-3:] == ["ls-remote", "--tags", "https://github.com/a/b.git"]

    def test_git_that_cannot_tell_leaves_the_tag_unknown(self, monkeypatch):
        from orchestrator.runtime.build import source

        def broken(repo):
            raise source.SourceError("no git")
        monkeypatch.setattr(source, "repository_tags", broken)
        assert gh.git_tags("a/b") == {}


class TestTheVariant:

    def test_a_claim_from_the_fork_brings_its_differences(self, forked):
        found = variant(forked)
        assert found.evidence == [FORK] and found.origins == {FORK: "repository"}
        d = found.differences
        assert (d.base, d.behind, d.files_total, d.address) == (BASE, 3400, 3, FORK) and d.read
        assert found.state == "unknown"      # made for an older version says nothing about whether it works

    def test_a_line_with_something_private_is_left_out(self, forked):
        assert variant(forked).differences.commits == ["npu: raise the clock"]

    def test_a_change_can_be_the_reason(self, forked):
        out = propose(forked, no_question, about="reason", words="npu_clock_mhz = 1200", quote=CHANGE,
                      sentence="The fork raises the NPU's clock.")
        assert out.outcome == "described" and variant(forked).reason.address == FORK

    def test_a_variant_from_the_fork_s_issue_gets_them_too(self, forked):
        sources = forked.rag.list_sources()
        held = uf.differences(sources, lambda line: True)
        assert uf.of_pages([f"{FORK}/issues/3"], held) == held[0]
        assert uf.of_pages(["https://github.com/ggml-org/llama.cpp/issues/3", VENDOR], held) is None

    def test_the_differences_stay_when_the_page_is_gone(self, forked, monkeypatch):
        monkeypatch.setattr(forked.rag, "list_sources", lambda: [])
        entry = forked.archive._with_states(forked.rag, forked.archive.entries()[0])
        assert entry.competing[0].differences.base == BASE

    def test_a_pack_cannot_claim_a_fork(self, env, reader):
        page = up.read(reader, GitHubFork(NAME, ""))
        assert env.rag.ingest_document(FORK, page.text, {"origin_pack": "kp-x", **page.fields})
        assert uf.differences(env.rag.list_sources(), lambda line: True) == []

    @pytest.mark.parametrize("facts", ["no json", "[]", "{}", json.dumps({"base": "x"})])
    def test_a_broken_record_is_no_differences(self, facts):
        assert uf.of_source({uf.FACTS: facts, "source": FORK}) is None

    def test_the_store_service_looks_them_up_itself(self, service, reader):  # noqa: F811
        from orchestrator.Core.archive_claims import ClaimOffer, check_claim
        from orchestrator.store_service.archive_client import ServiceArchive
        kb = service.kb()
        up.store(kb, up.read(reader, GitHubFork(NAME, "")))
        assert kb.ingest_document("https://site1.org/x", "# X\n\nThe NPU of the chip reaches 6 TOPS in all.",
                                  {"content_type": "markdown"}, outside=True)
        archive = ServiceArchive(kb, actor="ditto")
        entry = None
        for value, page, quote in (("6 TOPS", "https://site1.org/x", "The NPU of the chip reaches 6 TOPS in all"),
                                   ("8 TOPS", FORK, QUOTE)):
            found, why = check_claim(kb, {}, ClaimOffer(KEY, "number", value, f"The NPU has {value}.", page, quote))
            assert found is not None, why
            entry = archive.record(found).entry
        assert entry is not None and entry.competing[0].differences is not None
        assert entry.competing[0].differences.base == BASE


class TestThePersonDecides:

    def test_a_fork_is_asked_each_time_even_when_github_is_allowed(self, env):
        with pytest.raises(ToolError):
            propose(env, no)
        with pytest.raises(ToolError):
            env.registry.call("search_upstream", {"action": "fork", "repository": NAME},
                              ToolContext("ditto", confirm=no))
        assert env.github.calls == []

    def test_a_stored_fork_needs_no_question(self, env):
        propose(env)
        env.github.calls.clear()
        assert propose(env, no_question).outcome == "unchanged"
        assert propose(env, no_question, address=f"{FORK}/tree/main").outcome == "unchanged"
        assert env.github.calls == []

    def test_a_quote_that_is_not_on_an_older_page_is_asked_for(self, env, monkeypatch):
        propose(env)
        monkeypatch.setattr(up, "QUOTE_AFTER", up.timedelta(0))
        later = dict(value="9 TOPS", quote="Now the fork drives the NPU with 9 TOPS")
        env.github.commits.append(later["quote"])
        assert propose(env, **later).outcome == "contested"

    def test_a_quote_nobody_wrote_stores_nothing(self, env):
        with pytest.raises(ToolError):
            propose(env, quote="This fork drives the NPU with 8 TOPS everywhere there is")
        assert env.rag.list_sources() == [] and env.archive.entries() == []


class TestTheViews:

    def test_ditto_reads_a_fork_and_stores_nothing(self, env):
        out = env.registry.call("search_upstream", {"action": "fork", "repository": FORK, "branch": "feature/npu"},
                                ToolContext("ditto", confirm=yes))
        assert out.fork.branch == "feature/npu" and QUOTE in out.fork.text and not out.fork.text_cut
        assert type(out).model_json_schema()["$defs"]["UpstreamForkOut"]["properties"]["text"]["untrusted"] is True
        spec = env.registry.get("search_upstream")
        assert "2 commits of its own" in spec.summary(out) and env.rag.list_sources() == []

    def test_the_search_the_export_and_the_command_line_show_the_differences(self, forked):
        from orchestrator.Core.archive_variants import lines
        shown = "\n".join(lines(variant(forked)))
        assert f"Fork {NAME} (branch main) of ggml-org/llama.cpp" in shown
        assert "Made for an older version" in shown and "3400 upstream commits behind" in shown
        assert "Changed files (3): ggml/npu.c (modified, +3 -1)" in shown and "and 1 more" in shown
        hit, = forked.registry.call("search_knowledge", {"query": "rk3588 npu", "scope": "archive"},
                                    ToolContext("ditto")).archive
        assert hit.variants[0].differences.base == BASE

    def test_the_command(self, env, monkeypatch):
        from click.testing import CliRunner

        from orchestrator import cli

        def require(self):
            self.framework_manager, self._initialized = env.framework, True
            return self
        monkeypatch.setattr(cli.FrameworkContext, "require_framework", require)

        def run(*args):
            return CliRunner(env={"PYTHONUTF8": "1", "COLUMNS": "250"}).invoke(cli.cli, ["upstream", "fork", *args])
        shown = run(NAME)
        assert shown.exit_code == 0 and "Made on the upstream commit aaaaaaaaaaaa" in shown.output
        assert CHANGE in shown.output
        assert json.loads(run(NAME, "--branch", "feature/npu", "--json").stdout)["branch"] == "feature/npu"
        refused = run("stranger/tool")
        assert refused.exit_code == 1 and "is no fork" in refused.output

    def test_the_windows_say_it_in_german(self, reader):
        pytest.importorskip("PySide6")
        from orchestrator.gui.archive_variant_text import difference_lines
        d = up.read_differences(reader, GitHubFork(NAME, ""))[1]
        shown = "\n".join(difference_lines(d, "de"))
        assert "Fork someone/llama.cpp (Branch main) von ggml-org/llama.cpp" in shown
        assert "Für eine ältere Version gebaut" in shown and "2 eigene Commits, 3400 Upstream-Commits zurück" in shown

    def test_the_upstream_window_shows_a_fork(self, qapp, env, monkeypatch):
        pytest.importorskip("PySide6")
        from orchestrator.gui.ditto_upstream_window import DittoUpstreamWindow
        from test_github_upstream import wait_for
        window = DittoUpstreamWindow(env.framework, lang="en")
        told = []
        monkeypatch.setattr(window, "_tell", told.append)
        try:
            window.read_fork()
            assert told == [window._t("upstream.needs.fork")] and env.github.calls == []
            window.edt_fork.setText(NAME)
            window.btn_fork.click()
            assert wait_for(qapp, lambda: CHANGE in window.txt_text.toPlainText())
            window.edt_fork.setText("stranger/tool")
            window.read_fork()
            assert wait_for(qapp, lambda: len(told) == 2) and "is no fork" in told[1]
        finally:
            window.close()
            window.deleteLater()
