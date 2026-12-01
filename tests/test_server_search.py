"""
The provider's own web search for one call (ChatRequest.server_search; DESIGN, Ditto as the pilot in the module
wizard, step 3c-4b, decision round 129), through both SDKs with mocked HTTP: Anthropic's server tool web_search with
max_uses, its searches from usage.server_tool_use and its found addresses, a paused turn sent back unchanged and
continued (with a limit); OpenAI's hosted tool web_search with max_tool_calls and the consulted sources, the search
actions counted; every adapter that cannot switch it on refuses the request instead of answering without it.
"""

import pytest

pytest.importorskip("httpx2")
pytest.importorskip("anthropic")
pytest.importorskip("openai")

from orchestrator.llm import NotConfigured, Truncated  # noqa: E402
from orchestrator.llm.types import ServerSearch  # noqa: E402
from test_llm import (SECRETS, TOOLS, FakeHTTP, ask, claude_message, make_client, responses_body,  # noqa: E402,F401
                      text_block)

CLAUDE_SEARCH = ServerSearch(tool="web_search_20260318", max_uses=3)
OPENAI_SEARCH = ServerSearch(tool="web_search", max_uses=4)
PAGE = "https://example.org/rk3588-datasheet"


def claude_usage(searches):
    return {"input_tokens": 400, "output_tokens": 60, "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0, "server_tool_use": {"web_search_requests": searches}}


def searched_blocks(query="RK3588 NPU TOPS", url=PAGE):
    return [{"type": "server_tool_use", "id": "srvtoolu_01", "name": "web_search", "input": {"query": query}},
            {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_01",
             "content": [{"type": "web_search_result", "url": url, "title": "RK3588 datasheet",
                          "encrypted_content": "abc", "page_age": "May 2, 2026"}]}]


class TestClaude:

    def test_the_server_tool_goes_with_the_person_s_cap_and_the_searches_and_pages_are_read(self, make_client):
        http = FakeHTTP().add(claude_message([*searched_blocks(), text_block("6 TOPS.")], usage=claude_usage(2)))
        result = make_client(http, SECRETS, ai_provider="anthropic").chat(ask(tools=TOOLS,
                                                                              server_search=CLAUDE_SEARCH))
        tools = http.last.json["tools"]
        assert tools[-1] == {"type": "web_search_20260318", "name": "web_search", "max_uses": 3}
        assert [t["name"] for t in tools[:-1]] == ["start_build", "read_log"], "the client tools stay"
        assert http.last.json["tool_choice"] == {"type": "auto"}
        assert result.searches == 2 and result.found_urls == [PAGE] and result.text == "6 TOPS."
        assert not result.tool_calls, "a server tool's call is no call for the framework to run"

    def test_without_a_server_search_nothing_changes(self, make_client):
        http = FakeHTTP().add(claude_message([text_block("ok")]))
        result = make_client(http, SECRETS, ai_provider="anthropic").chat(ask())
        assert "tools" not in http.last.json and result.searches == 0 and result.found_urls == []

    def test_a_paused_turn_is_sent_back_unchanged_and_continued(self, make_client):
        other = "https://example.net/rockchip-npu"
        http = (FakeHTTP().add(claude_message(searched_blocks(), stop="pause_turn", usage=claude_usage(1)))
                .add(claude_message([*searched_blocks("RK3588 INT8", other), text_block("6 TOPS.")],
                                    usage=claude_usage(1))))
        result = make_client(http, SECRETS, ai_provider="anthropic").chat(ask(server_search=CLAUDE_SEARCH))
        first, second = http.requests
        assert second.json["messages"][:-1] == first.json["messages"]
        paused = second.json["messages"][-1]
        assert paused["role"] == "assistant" and paused["content"][1]["type"] == "web_search_tool_result"
        assert paused["content"][1]["content"][0]["encrypted_content"] == "abc", "sent back unchanged"
        assert result.text == "6 TOPS." and result.searches == 2 and result.found_urls == [PAGE, other]
        assert result.usage.input_tokens == 800 and len(result.new_messages) == 2

    def test_a_turn_paused_again_and_again_ends_as_incomplete(self, make_client, monkeypatch):
        from orchestrator.llm.providers import anthropic as adapter
        monkeypatch.setattr(adapter, "PAUSE_LIMIT", 2)
        http = FakeHTTP()
        for _ in range(3):
            http.add(claude_message(searched_blocks(), stop="pause_turn", usage=claude_usage(1)))
        with pytest.raises(Truncated, match="paused 2 times"):
            make_client(http, SECRETS, ai_provider="anthropic").chat(ask(server_search=CLAUDE_SEARCH), fallback=False)
        assert len(http.requests) == 3


class TestOpenAI:

    def test_the_hosted_tool_with_the_cap_and_the_sources_the_search_actions_counted(self, make_client):
        output = [
            {"type": "web_search_call", "id": "ws_1", "status": "completed",
             "action": {"type": "search", "query": "RK3588 NPU TOPS",
                        "sources": [{"type": "url", "url": PAGE}]}},
            {"type": "web_search_call", "id": "ws_2", "status": "completed",
             "action": {"type": "open_page", "url": "https://example.com/npu-table"}},
            {"type": "message", "id": "m1", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": "6 TOPS.", "annotations": [
                 {"type": "url_citation", "url": "https://example.net/cited", "title": "t", "start_index": 0,
                  "end_index": 6}]}]}]
        http = FakeHTTP().add(responses_body(output))
        result = make_client(http, SECRETS, ai_provider="openai").chat(ask(tools=TOOLS, server_search=OPENAI_SEARCH))
        body = http.last.json
        assert body["tools"][-1] == {"type": "web_search"} and body["max_tool_calls"] == 4
        assert body["include"] == ["web_search_call.action.sources"] and body["tool_choice"] == "auto"
        assert result.searches == 1, "only the search actions are the billed calls"
        assert result.found_urls == [PAGE, "https://example.com/npu-table", "https://example.net/cited"]
        assert result.text == "6 TOPS."


@pytest.mark.parametrize("provider, model", [("openrouter", "anthropic/claude-opus-5.5"), ("google", None)])
def test_an_adapter_that_cannot_switch_it_on_refuses(make_client, provider, model):
    http = FakeHTTP()
    with pytest.raises(NotConfigured, match="own web search cannot be switched on"):
        make_client(http, SECRETS, ai_provider=provider).chat(ask(server_search=OPENAI_SEARCH, model=model),
                                                              fallback=False)
    assert http.requests == [], "nothing is sent without the search the person chose"


def test_the_cap_is_bounded():
    for bad in (0, 51):
        with pytest.raises(ValueError):
            ServerSearch(tool="web_search", max_uses=bad)
