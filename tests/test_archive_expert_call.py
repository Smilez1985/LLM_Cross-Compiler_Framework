"""
Asking the expert about a claim of Ditto's archive (orchestrator/Core/archive_expert_call.py and
DittoArchive.accept_expert; DESIGN, Ditto as the pilot in the module wizard, step 3c-4a): the plan the person sees
before the yes (the claim, the prompt after the privacy filter of a cloud expert, the web search, the most the call
can cost for the person's output limit), the call on the person's yes alone (the expert's own run, the json task, its
effort and that limit; the framework's web search through the tool loop, else knowledge only, which the verdict says),
the actual cost, and the acceptance as a merge or as a replacement with the old person-confirmed entry kept as a copy.
"""

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from orchestrator.Core import archive_expert_call as call
from orchestrator.Core.ditto_archive import ArchiveError, Candidate, DittoArchive
from orchestrator.llm.types import ChatResult, Message, ToolCall, Usage
from test_ditto_archive import PAGES, TABLE, Clock
from test_rag import FakeEmbedder, make_rag  # noqa: F401 - the fixture and the fake
from tests.hosts import names_host

KEY = "target:rk3588/npu"
EXPERT = "anthropic:claude-opus-5-5"


@pytest.fixture
def archive(make_rag):
    rag = make_rag()
    return DittoArchive(lambda: rag, rag.config, table=TABLE, clock=Clock())


def entry_of(archive, value="6 TOPS", text="The NPU of the RK3588 has 6 TOPS.", evidence=None):
    return archive.record(Candidate(KEY, text, "sources", evidence or PAGES[:2], "number", value)).entry


class FakeClient:
    """The expert's client: resolve (local or cloud), the privacy filter's settings and chat with answers in turn."""

    def __init__(self, answers, local=False):
        self.answers, self.local, self.requests, self.fallbacks = list(answers), local, [], []

    def resolve(self, task="chat", provider=None, model=None):
        return SimpleNamespace(provider="anthropic", model="claude-opus-5-5", local=self.local)

    def privacy_level(self):
        return "STRICT"

    def _privacy_key(self):
        return b"k" * 32

    def chat(self, request, fallback=True):
        self.requests.append(request)
        self.fallbacks.append(fallback)
        return self.answers.pop(0)


def verdict_result(verdict, usage=Usage(input_tokens=1_000, output_tokens=500), searches=0, found=()):
    return ChatResult(text="", parsed=verdict, usage=usage, message=Message(role="assistant", content=""),
                      searches=searches, found_urls=list(found))


def search_turn(n=1):
    calls = [ToolCall(id=f"c{i}", name="web_search", arguments={"query": f"RK3588 NPU INT8 TOPS {i}"})
             for i in range(n)]
    return ChatResult(tool_calls=calls, usage=Usage(input_tokens=800, output_tokens=60),
                      message=Message(role="assistant", content="", tool_calls=calls), stop="tool_use")


class SearchInput(BaseModel):
    query: str


class Config:
    def __init__(self, **values):
        self.values = {"archive_expert": EXPERT, "archive_expert_effort": "high", **values}

    def get(self, key, default=None):
        return self.values.get(key, default)


class Registry:
    """The tool registry as the expert's search meets it: web_search, decided per caller, calls recorded."""

    def __init__(self, decision="ask"):
        from orchestrator.tools.policy import Decision
        self.spec = SimpleNamespace(name="web_search", description="Searches the web.", input_model=SearchInput)
        self.decision, self.decided, self.calls = Decision(decision), [], []

    def list(self):
        return [self.spec]

    def get(self, name):
        if name != "web_search":
            raise KeyError(name)
        return self.spec

    def decide(self, spec, inp=None, caller=""):
        self.decided.append(caller)
        return self.decision

    def call(self, name, arguments, ctx):
        self.calls.append((name, arguments, ctx.actor, ctx.confirm))
        return "1. RK3588 datasheet https://example5.org/datasheet"


def framework(archive, client, registry=None, **config):
    runs = []

    def for_run(provider, model):
        runs.append((provider, model))
        return SimpleNamespace(_client_for_call=lambda: client)
    ditto = SimpleNamespace(for_run=for_run)
    fw = SimpleNamespace(config=Config(**config), ditto_archive=archive, get_component=lambda name: ditto,
                         tool_registry=registry or Registry())
    fw.runs = runs
    return fw


def usable_check(state="ok", web_search=None):
    from orchestrator.Core.archive_expert import ExpertCheck
    return ExpertCheck(state, EXPERT, "anthropic:claude-haiku-5-5", "high", web_search=web_search,
                       notes=["The ranking does not list one model: you decide."] if state == "warn" else [])


def provider_check():
    from orchestrator.llm.catalog import load_catalog
    return usable_check(web_search=load_catalog().providers["anthropic"].web_search)


VERDICT = call.ExpertVerdict(verdict="usable", reasons=["The datasheet says 6 TOPS."], agrees=["6 TOPS in INT8"],
                             new_sources=["https://example5.org/datasheet", "http://plain.example/x", "file:///etc"],
                             searched=True)


class TestTheVerdict:

    def test_only_public_https_sources_stay_and_texts_are_short(self):
        assert VERDICT.new_sources == ["https://example5.org/datasheet"]
        long = call.ExpertVerdict(verdict="doubtful", reasons=["x " * 400, "  "])
        assert len(long.reasons) == 1 and len(long.reasons[0]) == 400
        with pytest.raises(ValueError):
            call.ExpertVerdict(verdict="maybe")  # ty: ignore[invalid-argument-type] - the refused case

    def test_the_lines_say_when_it_did_not_search(self):
        from orchestrator.llm.model_prices import Cost
        result = call.ExpertResult(VERDICT.model_copy(update={"searched": False}), Cost(0.01, ["Cost: $0.0100."]))
        text = "\n".join(result.lines())
        assert "Verdict: usable (from its knowledge alone" in text and "New sources:" in text
        assert "no verdict" in call.ExpertResult(None, Cost(None, []), stop="max_tokens").lines()[0]


class TestThePlan:

    def test_it_shows_what_leaves_this_computer_and_the_most_it_can_cost(self, archive):
        # the archive refuses such a sentence itself; the filter is the second line should one pass
        entry = entry_of(archive).model_copy(update={"text": "The NPU of the RK3588 at /home/alice/board has 6 TOPS."})
        fw = framework(archive, FakeClient([]))
        the_plan = call.plan(fw, entry, 2_000, expert_check=usable_check())
        assert fw.runs == [("anthropic", "claude-opus-5-5")]
        assert "/home/alice" in the_plan.prompt and "/home/alice" not in the_plan.sent
        assert "untrusted_data" in the_plan.sent and "6 tops" in the_plan.sent
        assert f"of the {archive.needed()} the archive needs" in the_plan.sent
        assert the_plan.web == call.WEB_NONE and the_plan.max_output == 2_000
        assert the_plan.estimate.dollars is not None and "up to 2000 output tokens at $20" in the_plan.estimate.lines[0]
        text = "\n".join(the_plan.preview_lines())
        assert "knowledge alone" in text and EXPERT in text and "effort high" in text

    def test_a_local_expert_gets_the_prompt_as_it_is(self, archive):
        entry = entry_of(archive).model_copy(update={"text": "The NPU of the RK3588 at /home/alice/board has 6 TOPS."})
        the_plan = call.plan(framework(archive, FakeClient([], local=True)), entry, 1_000, expert_check=usable_check())
        assert the_plan.sent == the_plan.prompt

    def test_the_framework_s_web_search_and_a_warning_are_named(self, archive):
        fw = framework(archive, FakeClient([]), web_search_ways=["searxng"])
        the_plan = call.plan(fw, entry_of(archive), 1_000, 4, expert_check=usable_check("warn"))
        assert the_plan.web == call.WEB_FRAMEWORK and the_plan.max_searches == 4
        text = "\n".join(the_plan.preview_lines())
        assert "the framework's own, at most 4 searches" in text and "you decide" in text
        assert "its own question to you" in text

    def test_the_provider_s_own_search_and_its_price_for_every_allowed_search(self, archive):
        fw = framework(archive, FakeClient([]), web_search_ways=["searxng"])
        the_plan = call.plan(fw, entry_of(archive), 1_000, 5, expert_check=provider_check())
        assert the_plan.web == call.WEB_PROVIDER, "the provider's own search comes first"
        without = call.plan(framework(archive, FakeClient([])), entry_of(archive), 1_000,
                            expert_check=usable_check()).estimate.dollars
        assert the_plan.estimate.dollars == pytest.approx(without + 5 * 0.01)
        text = "\n".join(the_plan.preview_lines())
        assert "the provider's own (web_search_20260318), at most 5 searches" in text
        assert "up to 5 web searches at $0.01 each" in text and "count as input tokens" in text

    def test_the_framework_s_search_follows_the_expert_s_own_tool_permissions(self, archive):
        registry = Registry("deny")
        fw = framework(archive, FakeClient([]), registry, web_search_ways=["searxng"])
        the_plan = call.plan(fw, entry_of(archive), 1_000, expert_check=usable_check())
        assert registry.decided == ["expert"], "the caller of its own, never Ditto's (round 130)"
        assert the_plan.web == call.WEB_NONE and the_plan.max_searches == 0
        assert "deny web_search" in "\n".join(the_plan.preview_lines())
        off = call.plan(framework(archive, FakeClient([])), entry_of(archive), 1_000, expert_check=usable_check())
        assert "the framework's web search is off" in "\n".join(off.preview_lines())

    def test_the_expert_s_searcher_runs_web_search_as_the_expert_and_nothing_else(self, archive):
        registry = Registry()
        fw = framework(archive, FakeClient([]), registry)
        def asked(*args):   # the person's confirm, handed on as it is
            return True
        search = call.framework_searcher(fw, asked)
        assert names_host(search("web_search", {"query": "RK3588"}), "example5.org")
        (name, arguments, actor, confirm), = registry.calls
        assert (name, actor, confirm) == ("web_search", "expert", asked)
        with pytest.raises(call.SearchLimitReached, match="only call web_search"):
            search("delete_build", {"id": "b1"})
        assert len(registry.calls) == 1

    def test_openrouter_s_search_is_not_switched_on(self, archive):
        from orchestrator.llm.catalog import load_catalog
        check = usable_check(web_search=load_catalog().providers["openrouter"].web_search)
        assert call.web_mode(framework(archive, FakeClient([])), check) == call.WEB_NONE
        assert call.web_mode(framework(archive, FakeClient([]), web_search_ways=["searxng"]), check) == \
            call.WEB_FRAMEWORK

    @pytest.mark.parametrize("searches", [0, 21])
    def test_the_most_searches_are_the_person_s_and_bounded(self, archive, searches):
        with pytest.raises(ValueError, match="most searches"):
            call.plan(framework(archive, FakeClient([])), entry_of(archive), 1_000, searches,
                      expert_check=provider_check())
        plain = call.plan(framework(archive, FakeClient([])), entry_of(archive), 1_000, searches,
                          expert_check=usable_check())
        assert plain.max_searches == 0, "without a search there is nothing to cap"

    @pytest.mark.parametrize("limit", [0, 255, 64_001])
    def test_the_output_limit_is_the_person_s_and_bounded(self, archive, limit):
        with pytest.raises(ValueError, match="output limit"):
            call.plan(framework(archive, FakeClient([])), entry_of(archive), limit, expert_check=usable_check())

    def test_no_usable_expert_no_plan(self, archive):
        from orchestrator.Core.archive_expert import ExpertCheck
        refused = ExpertCheck("refused", EXPERT, EXPERT, notes=["The expert is Ditto's own model."])
        with pytest.raises(ValueError, match="own model"):
            call.plan(framework(archive, FakeClient([])), entry_of(archive), 1_000, expert_check=refused)

    def test_offline_mode_refuses_a_cloud_expert(self, archive):
        from orchestrator.llm.errors import NotConfigured

        class Offline(FakeClient):
            def resolve(self, task="chat", provider=None, model=None):
                raise NotConfigured("Offline mode: only local providers are used.", provider="anthropic")
        with pytest.raises(NotConfigured):
            call.plan(framework(archive, Offline([])), entry_of(archive), 1_000, expert_check=usable_check())


class TestTheCall:

    def test_only_the_person_asks(self, archive):
        fw = framework(archive, FakeClient([verdict_result(VERDICT)]))
        the_plan = call.plan(fw, entry_of(archive), 1_000, expert_check=usable_check())
        for actor in ("mcp", "framework", "", None):
            with pytest.raises(PermissionError):
                call.ask(fw, the_plan, actor, without_balance=True)  # ty: ignore[invalid-argument-type] - refused case

    def test_knowledge_only_with_the_json_task_its_effort_and_the_person_s_limit(self, archive):
        client = FakeClient([verdict_result(VERDICT)])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 3_000, expert_check=usable_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True)
        assert result.verdict is not None
        request, = client.requests
        assert (request.task, request.effort, request.max_tokens) == ("json", "high", 3_000)
        assert request.output_model is call.ExpertVerdict and not request.tools and request.server_search is None
        assert client.fallbacks == [False], "the expert's model alone, never the fallback chain"
        assert result.verdict.searched is False, "without a web search it cannot have searched"
        assert result.web == call.WEB_NONE and "knowledge alone" in result.notes[0]
        assert result.verdict.new_sources == [] and result.dropped_sources == ["https://example5.org/datasheet"]
        assert result.cost.dollars == pytest.approx((1_000 * 4 + 500 * 20) / 1_000_000)

    def test_with_the_framework_s_web_search_each_search_goes_through_the_executor(self, archive):
        client = FakeClient([search_turn(), verdict_result(VERDICT)])
        fw = framework(archive, client, web_search_ways=["searxng"])
        searched = []
        the_plan = call.plan(fw, entry_of(archive), 2_000, 3, expert_check=usable_check())
        result = call.ask(fw, the_plan, "cli", without_balance=True,
                          execute_tool=lambda name, args: searched.append((name, args))
                          or "1. RK3588 datasheet https://example5.org/datasheet/ (2026)")
        assert result.verdict is not None
        assert searched == [("web_search", {"query": "RK3588 NPU INT8 TOPS 0"})]
        assert [t.name for t in client.requests[0].tools] == ["web_search"] and client.fallbacks == [False, False]
        assert result.web == call.WEB_FRAMEWORK and result.searches == 1 and result.verdict.searched
        assert result.verdict.new_sources == ["https://example5.org/datasheet"], "a search returned it"
        assert result.cost.dollars == pytest.approx((1_800 * 4 + 560 * 20) / 1_000_000), "the framework's are free"

    def test_the_framework_s_search_stops_at_the_person_s_number(self, archive):
        client = FakeClient([search_turn(3), verdict_result(VERDICT)])
        fw = framework(archive, client, web_search_ways=["searxng"])
        searched = []
        the_plan = call.plan(fw, entry_of(archive), 2_000, 2, expert_check=usable_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True,
                          execute_tool=lambda name, args: searched.append(args) or "nothing found")
        assert len(searched) == 2 and result.searches == 2
        refused = [m for m in client.requests[1].messages if m.role == "tool" and m.is_error]
        assert len(refused) == 1 and "allowed 2 searches" in refused[0].text()

    def test_the_provider_s_search_its_found_pages_and_its_price(self, archive):
        found = ["https://example5.org/datasheet#page=3", "https://example6.org/other"]
        client = FakeClient([verdict_result(VERDICT.model_copy(update={"new_sources": [
            "https://example5.org/datasheet", "https://made-up.example/never-found"]}), searches=3, found=found)])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 2_000, 4, expert_check=provider_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True)
        assert result.verdict is not None
        request, = client.requests
        assert request.server_search.tool == "web_search_20260318" and request.server_search.max_uses == 4
        assert not request.tools and client.fallbacks == [False]
        assert result.web == call.WEB_PROVIDER and result.searches == 3 and result.verdict.searched
        assert result.verdict.new_sources == ["https://example5.org/datasheet"]
        assert result.dropped_sources == ["https://made-up.example/never-found"]
        text = "\n".join(result.lines())
        assert "Verdict: usable (3 searches)" in text and "made-up.example" in text
        assert "came back from no search" in text
        assert result.cost.dollars == pytest.approx((1_000 * 4 + 500 * 20) / 1_000_000 + 3 * 0.01)

    def test_a_model_that_claims_a_search_it_did_not_make_is_corrected(self, archive):
        client = FakeClient([verdict_result(VERDICT, searches=0)])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 2_000, 2, expert_check=provider_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True)
        assert result.verdict is not None
        assert result.verdict.searched is False and result.verdict.new_sources == []

    def test_without_an_executor_it_answers_from_knowledge(self, archive):
        client = FakeClient([verdict_result(VERDICT)])
        fw = framework(archive, client, web_search_ways=["searxng"])
        the_plan = call.plan(fw, entry_of(archive), 2_000, 2, expert_check=usable_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True)
        assert result.web == call.WEB_NONE and not client.requests[0].tools

    def test_no_verdict_is_said_as_such(self, archive):
        client = FakeClient([ChatResult(text="", stop="max_tokens", usage=Usage(input_tokens=10, output_tokens=10),
                                        message=Message(role="assistant", content=""))])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 1_000, expert_check=usable_check())
        result = call.ask(fw, the_plan, "gui", without_balance=True)
        assert result.verdict is None and "max_tokens" in result.lines()[0]
        with pytest.raises(ValueError, match="no verdict"):
            call.accept(fw, "x", result, "gui")


class TestTheBalance:

    def test_without_a_confirmed_balance_the_call_needs_the_person_s_yes(self, archive):
        client = FakeClient([verdict_result(VERDICT)])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 1_000, expert_check=usable_check())
        assert the_plan.coverage == "unknown" and the_plan.needs_consent
        assert "needs your yes to ask without a confirmed balance" in "\n".join(the_plan.preview_lines())
        with pytest.raises(ValueError, match="without a confirmed balance"):
            call.ask(fw, the_plan, "gui")
        assert client.requests == [], "nothing is sent without the yes"

    def test_a_balance_that_covers_the_call_needs_no_extra_yes(self, archive, monkeypatch):
        from orchestrator.Core import account_balance, ecb_rates
        from orchestrator.Core.account_balance import Amount, Balance
        from orchestrator.Core.ecb_rates import Rates
        from decimal import Decimal
        monkeypatch.setattr(account_balance, "balances_for", lambda fw, actor, refresh=False: [Balance(
            "ok", "DeepSeek", [Amount("USD", Decimal("5.00"), "total")], "GET https://api.deepseek.com/user/balance",
            "https://api-docs.deepseek.com/api/get-user-balance", fetched="2026-12-02T20:00:00+00:00")])
        monkeypatch.setattr(ecb_rates, "rates_for", lambda *a, **k: Rates())
        monkeypatch.setattr("orchestrator.Core.model_ranking.state_dir_of", lambda fw: archive)
        client = FakeClient([verdict_result(VERDICT)])
        fw = framework(archive, client)
        the_plan = call.plan(fw, entry_of(archive), 1_000, expert_check=usable_check(), actor="gui")
        assert the_plan.coverage == "covers" and not the_plan.needs_consent
        assert "total: 5.00 USD" in "\n".join(the_plan.preview_lines())
        assert call.ask(fw, the_plan, "gui").verdict is not None


class TestAcceptance:

    def test_the_same_value_merges_the_new_sources_and_the_person_confirms(self, archive):
        entry = entry_of(archive)
        fw = framework(archive, FakeClient([]))
        result = call.ExpertResult(VERDICT, None)
        with pytest.raises(PermissionError):
            call.accept(fw, entry.id, result, "mcp")
        accepted = call.accept(fw, entry.id, result, "gui")
        assert accepted.status == "confirmed" and accepted.confirmed_by == "person"
        assert accepted.evidence == [*PAGES[:2], "https://example5.org/datasheet"] and accepted.independent_sources == 3
        assert accepted.value == entry.value and archive.entries(kind="copy") == []

    def test_a_corrected_value_replaces_it_and_keeps_the_person_s_entry_as_a_copy(self, archive):
        entry = entry_of(archive)
        archive.confirm(entry.id)
        corrected = VERDICT.model_copy(update={"verdict": "doubtful", "corrected_value": "8 TOPS",
                                               "corrected_sentence": "The NPU of the RK3588 has 8 TOPS in INT4."})
        fw = framework(archive, FakeClient([]))
        with pytest.raises(ValueError, match="no corrected value"):
            call.accept(fw, entry.id, call.ExpertResult(VERDICT, None), "gui", use_corrected=True)
        accepted = call.accept(fw, entry.id, call.ExpertResult(corrected, None), "cli", use_corrected=True)
        assert accepted.id == entry.id and accepted.value == "8 tops" and accepted.text.endswith("INT4.")
        assert accepted.evidence == ["https://example5.org/datasheet"] and accepted.competing == []
        copy, = archive.entries(kind="copy")
        assert copy.value == "6 tops" and copy.copied_from == entry.id
        assert archive.undo(KEY).value == "6 tops"

    def test_a_corrected_value_needs_a_source_a_clean_sentence_and_its_type(self, archive):
        entry = entry_of(archive)
        for value, text, sources, why in (("8 TOPS", "The NPU has 8 TOPS.", [], "public https source"),
                                          ("8 TOPS", "The NPU at /home/alice has 8 TOPS.", PAGES[5:6], "nothing"),
                                          ("eight", "The NPU has eight TOPS.", PAGES[5:6], "no number value"),
                                          ("8 TOPS", "", PAGES[5:6], "empty")):
            with pytest.raises(ArchiveError, match=why):
                archive.accept_expert(entry.id, sources, value, text)
        assert archive.entries()[0].value == "6 tops" and archive.entries()[0].status == "unconfirmed"
        with pytest.raises(ArchiveError, match="no archive entry"):
            archive.accept_expert("not-an-id", PAGES[5:6])
