"""
The preset `deepseek` (configs/llm_providers.yml, orchestrator/llm/providers/openai_compat.py; DESIGN, decision rounds
150 and 169) against the request and answer shapes of DeepSeek's own pages (https://api-docs.deepseek.com, read on
2026-12-30): the documented chat answer and its cache fields, the effort, JSON answers without a JSON schema, tools
without `strict`, the reasoning_content every earlier answer must carry, an answer that was broken off, the model list
with its context window, the errors with their pages; and the balances of the providers the person is signed in to
(orchestrator/Core/account_balance.py, `llm-cli ditto auth balance`). No network and no paid call.
"""

import json
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

httpx2 = pytest.importorskip("httpx2")
pytest.importorskip("openai")

from click.testing import CliRunner  # noqa: E402

from orchestrator import cli  # noqa: E402
from orchestrator.Core import account_balance as ab  # noqa: E402
from orchestrator.llm import LLMClient  # noqa: E402
from orchestrator.llm.auth.signin import SignIn  # noqa: E402
from orchestrator.llm.catalog import load_catalog  # noqa: E402
from orchestrator.llm.context_window import context_window, pinned_window  # noqa: E402
from orchestrator.llm.errors import AuthFailed, BillingError, ProviderUnavailable  # noqa: E402
from orchestrator.llm.types import ChatRequest, Message, NativeMessage, ToolCall  # noqa: E402
from test_llm import TOOLS, FakeConfig, FakeHTTP, FakeSecrets, Verdict, ask, completion  # noqa: E402

KEY = "sk-" + "d5" * 16
SECRETS = {"cred/deepseek/api_key": KEY}
NOW = datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
BALANCE_URL = "https://api.deepseek.com/user/balance"

# The example answer of the chat completion reference, field for field.
DOCUMENTED = {
    "id": "88beaa90-17fd-45fc-939c-2ef75e2d913c", "object": "chat.completion", "created": 1793084842,
    "model": "deepseek-flash",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello! How can I help you today?"},
                 "logprobs": None, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18,
              "prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 0,
              "prompt_cache_miss_tokens": 7},
    "system_fingerprint": "e72d3c7f663d3e1383b00b3884cb4501"}

# The example answer of the model list reference (the capabilities the framework does not read left out).
MODELS = {"object": "list", "data": [
    {"id": "deepseek-flash", "object": "model", "owned_by": "deepseek", "name": "DeepSeek-V4.1-Flash",
     "context_window": 1048576, "max_output_tokens": 393216, "input_modalities": ["text", "image"],
     "effort": {"supported_levels": ["low", "high", "max"], "default_level": "high"}},
    {"id": "deepseek-v4-pro", "object": "model", "owned_by": "deepseek", "name": "DeepSeek-V4-Pro",
     "context_window": 1048576, "max_output_tokens": 393216, "input_modalities": ["text"],
     "effort": {"supported_levels": ["low", "high", "max"], "default_level": "high"}}]}


@pytest.fixture(autouse=True)
def no_key_from_outside(monkeypatch):
    for name in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY",
                 "OPENAI_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
        monkeypatch.delenv(name, raising=False)


def client_for(tmp_path, http, secrets=None, **settings):
    return LLMClient(FakeConfig(**{"ai_provider": "deepseek", **settings}),
                     FakeSecrets(SECRETS if secrets is None else secrets), state_dir=tmp_path / "state",
                     http_client=http.client(), sleep=lambda seconds: None)


def with_usage(**usage):
    return {**DOCUMENTED, "usage": {"prompt_tokens": 100, "completion_tokens": 11, "total_tokens": 111, **usage}}


# --- the preset ---------------------------------------------------------------------------------------------------

def test_the_preset_is_a_cloud_provider_with_its_own_key_and_the_two_named_models():
    preset = load_catalog().get("deepseek")
    assert preset is not None and preset.base_url == "https://api.deepseek.com" and preset.location == "cloud"
    assert not preset.base_url_configurable and preset.secret == "cred/deepseek/api_key"
    method = preset.method("api_key")
    assert method is not None and list(method.env) == ["DEEPSEEK_API_KEY"]
    assert method.key_page == "https://platform.deepseek.com/api_keys"
    note = method.note or ""
    assert "People's Republic of China" in note, "the person reads it before the key is stored"
    policy = "https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html"
    assert policy in method.sources and f" {policy})" in note, "the card itself names the source"
    assert preset.suggested_models == ["deepseek-flash", "deepseek-v4-pro"]
    assert {preset.model_for(task) for task in ("chat", "tools", "json", "healing")} == {"deepseek-flash"}
    assert preset.prompt_caching == "automatic" and preset.web_search is None


# --- the request and the documented answer ------------------------------------------------------------------------

def test_the_documented_answer_and_a_request_without_anything_deepseek_does_not_need(tmp_path):
    http = FakeHTTP().add(DOCUMENTED)
    result = client_for(tmp_path, http).chat(ask())
    assert result.text == "Hello! How can I help you today?" and result.stop == "end"
    assert (result.usage.input_tokens, result.usage.cache_read_tokens, result.usage.output_tokens) == (7, 0, 11)
    assert http.last.url == "https://api.deepseek.com/chat/completions"
    assert http.last.headers["authorization"] == f"Bearer {KEY}"
    assert set(http.last.json) == {"model", "messages", "max_tokens"}, \
        "no user_id, no cache field, no sampling, no effort nobody chose"


@pytest.mark.parametrize("usage, cached", [
    ({"prompt_tokens_details": {"cached_tokens": 64}, "prompt_cache_hit_tokens": 64,
      "prompt_cache_miss_tokens": 36}, 64),
    ({"prompt_cache_hit_tokens": 64, "prompt_cache_miss_tokens": 36}, 64),
    ({"prompt_tokens_details": {}, "prompt_cache_hit_tokens": 64}, 64),
    ({"prompt_tokens_details": {"cached_tokens": 0}, "prompt_cache_hit_tokens": 0}, 0)])
def test_cache_hits_from_cached_tokens_else_from_deepseeks_own_field(tmp_path, usage, cached):
    result = client_for(tmp_path, FakeHTTP().add(with_usage(**usage))).chat(ask())
    assert (result.usage.cache_read_tokens, result.usage.input_tokens) == (cached, 100 - cached)


@pytest.mark.parametrize("effort, sent", [("low", "low"), ("medium", "high"), ("high", "high"), ("xhigh", "high"),
                                          ("max", "max")])
def test_the_effort_in_deepseeks_own_levels(tmp_path, effort, sent):
    http = FakeHTTP().add(DOCUMENTED)
    client_for(tmp_path, http).chat(ask(effort=effort))
    assert http.last.json["reasoning_effort"] == sent and "thinking" not in http.last.json


def test_personal_data_goes_through_the_privacy_filter(tmp_path):
    http = FakeHTTP().add(DOCUMENTED)
    client_for(tmp_path, http).chat(ask("The board answers at 203.0.113.77."))
    assert "203.0.113.77" not in json.dumps(http.last.json)


def test_a_model_left_over_from_another_provider_is_not_sent_to_deepseek(tmp_path):
    http = FakeHTTP().add(DOCUMENTED)
    client_for(tmp_path, http, ai_model="claude-opus-5-5").chat(ask())
    assert http.last.json["model"] == "deepseek-flash"


# --- JSON answers and tools ---------------------------------------------------------------------------------------

def test_a_json_answer_asks_for_json_object_with_the_schema_in_the_system_text(tmp_path):
    http = FakeHTTP().add(completion('{"status": "ok", "score": 7}'))
    result = client_for(tmp_path, http).chat(ask(output_model=Verdict, task="json"))
    assert isinstance(result.parsed, Verdict) and result.parsed.score == 7
    assert http.last.json["response_format"] == {"type": "json_object"}
    system = http.last.json["messages"][0]
    assert system["role"] == "system" and "JSON" in system["content"] and '"score"' in system["content"]
    assert http.last.json["reasoning_effort"] == "low", "the JSON task's own effort"


def test_spaces_in_place_of_an_answer_that_was_no_json_are_asked_for_once_more(tmp_path):
    http = FakeHTTP().add(completion("     ")).add(completion('{"status": "ok", "score": 7}'))
    result = client_for(tmp_path, http).chat(ask(output_model=Verdict))
    assert isinstance(result.parsed, Verdict) and len(http.requests) == 2


def test_with_tools_neither_response_format_nor_strict_is_sent(tmp_path):
    http = FakeHTTP().add(completion('{"status": "ok", "score": 7}'))
    client_for(tmp_path, http).chat(ask(output_model=Verdict, tools=TOOLS))
    body = http.last.json
    assert "response_format" not in body and '"score"' in body["messages"][0]["content"]
    assert body["tool_choice"] == "auto" and len(body["tools"]) == len(TOOLS)
    assert all("strict" not in tool["function"] for tool in body["tools"])


def assistant(text="", calls=(), payload=None):
    native = NativeMessage(family="openai_compat", payload=payload) if payload is not None else None
    return Message(role="assistant", content=text, tool_calls=list(calls), native=native)


def test_deepseeks_reasoning_goes_back_as_it_came(tmp_path):
    first = completion("", finish="tool_calls", tool_calls=[
        {"id": "call_00_a", "type": "function", "function": {"name": "read_log", "arguments": '{"request_id": "r1"}'}}])
    first["choices"][0]["message"]["reasoning_content"] = "I need the log first."
    http = FakeHTTP().add(first).add(DOCUMENTED)
    client = client_for(tmp_path, http)
    answer = client.chat(ask(tools=TOOLS))
    client.chat(ChatRequest(system="s", tools=TOOLS, messages=[
        Message.user("Hello"), *answer.new_messages, Message(role="tool", tool_call_id="call_00_a", content="done")]))
    sent = [m for m in http.last.json["messages"] if m["role"] == "assistant"]
    assert [m["reasoning_content"] for m in sent] == ["I need the log first."]


def test_an_answer_without_reasoning_gets_an_empty_one_with_tools_and_the_kept_message_stays(tmp_path):
    """DeepSeek refuses a request with tools whose earlier answers lack the field: those of another provider before
    the person changed to DeepSeek, or of a server that gave none."""
    call = ToolCall(id="c1", name="read_log", arguments={"request_id": "r1"})
    kept = {"role": "assistant", "content": "From another server."}
    messages = [Message.user("Hello"), assistant("", [call]), Message(role="tool", tool_call_id="c1", content="done"),
                assistant("From another server.", payload=kept), Message.user("Go on")]
    http = FakeHTTP().add(DOCUMENTED).add(DOCUMENTED)
    client = client_for(tmp_path, http)
    client.chat(ChatRequest(system="s", messages=messages, tools=TOOLS))
    sent = [m for m in http.last.json["messages"] if m["role"] == "assistant"]
    assert len(sent) == 2 and all(m["reasoning_content"] == "" for m in sent)
    assert "reasoning_content" not in kept
    client.chat(ChatRequest(system="s", messages=messages))
    assert "reasoning_content" not in json.dumps(http.last.json), "without tools DeepSeek ignores the field"


@pytest.mark.parametrize("reason", ["insufficient_system_resource", "aborted"])
def test_an_answer_that_was_broken_off_is_tried_again_and_never_taken_for_whole(tmp_path, reason):
    broken = completion("Half an ans", finish=reason)
    http = FakeHTTP().add(broken).add(DOCUMENTED)
    assert client_for(tmp_path, http).chat(ask()).text.startswith("Hello!") and len(http.requests) == 2
    always = FakeHTTP().add(broken).add(broken).add(broken)
    with pytest.raises(ProviderUnavailable, match=reason):
        client_for(tmp_path, always).chat(ask())


# --- the model list, the window and the errors --------------------------------------------------------------------

def test_the_model_list_names_the_window_and_the_most_output(tmp_path):
    flash, pro = client_for(tmp_path, FakeHTTP().add(MODELS)).list_models()
    assert (flash.id, flash.display_name) == ("deepseek-flash", "DeepSeek-V4.1-Flash")
    assert (pro.max_input_tokens, pro.max_tokens) == (1048576, 393216)
    window = context_window(client_for(tmp_path / "2", FakeHTTP().add(MODELS)))
    assert (window.tokens, window.max_output, window.source) == (1048576, 393216, "provider")
    assert "context_window" in window.how


def test_the_pinned_window_when_the_list_cannot_be_read(tmp_path):
    window = context_window(client_for(tmp_path, FakeHTTP().add({"error": {"message": "down"}}, status=503)))
    assert window.tokens == 1048576 and window.source != "provider"
    for model in ("deepseek-flash", "deepseek-v4-pro"):
        assert pinned_window("deepseek", model) is not None


@pytest.mark.parametrize("status, code, cls, page", [
    (401, "deepseek.auth", AuthFailed, "https://platform.deepseek.com/api_keys"),
    (402, "deepseek.balance", BillingError, "https://platform.deepseek.com/top_up")])
def test_a_wrong_key_and_an_empty_balance_name_their_page_also_behind_a_custom_server(tmp_path, status, code, cls,
                                                                                      page):
    answer = {"error": {"message": f"refused {KEY}", "type": "invalid_request_error"}}
    settings = {"ai_provider": "custom", "ai_base_url": "https://api.deepseek.com", "ai_model": "deepseek-flash"}
    for number, (values, secrets) in enumerate((({}, None), (settings, {
            "cred/custom/api_key": KEY, "cred/custom/api_key@https://api.deepseek.com": KEY}))):
        http = FakeHTTP().add(answer, status=status)
        with pytest.raises(cls) as info:
            client_for(tmp_path / str(number), http, secrets, **values).chat(ask())
        assert info.value.code == code and info.value.actions[0].url == page and KEY not in str(info.value)
        assert len(http.requests) == 1, "no second try with the same key"


# --- the balances of the providers the person is signed in to -----------------------------------------------------

DEEPSEEK_BALANCE = {"is_available": True, "balance_infos": [
    {"currency": "CNY", "total_balance": "110.00", "granted_balance": "10.00", "topped_up_balance": "100.00"},
    {"currency": "USD", "total_balance": "6.98", "granted_balance": "0.00", "topped_up_balance": "6.98"}]}


class Get:
    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def __call__(self, url, key):
        self.calls.append((url, key))
        return json.dumps(self.answers["deepseek" if url == BALANCE_URL else "openrouter"]).encode()


def signed_in(tmp_path, secrets, **settings):
    """(a framework, the sign-in service) with `secrets` in a vault stand-in."""
    config = FakeConfig(**{"ai_provider": "ollama", **settings})
    setattr(config, "user_state_dir", tmp_path / "state")
    vault = FakeSecrets(secrets)
    client = LLMClient(config, vault, state_dir=tmp_path / "state")
    return SimpleNamespace(config=config, secrets_manager=vault), SignIn(config, vault, client=client)


def test_every_cloud_provider_with_a_sign_in_and_no_other(tmp_path):
    framework, service = signed_in(tmp_path, {**SECRETS, "cred/openrouter/api_key": "sk-or-" + "v1-" + "e" * 40,
                                              "cred/openai/api_key": "sk-" + "proj-" + "O" * 40})
    get = Get(deepseek=DEEPSEEK_BALANCE, openrouter={"data": {"limit_remaining": 10, "usage": 1}})
    balances = ab.signed_in_balances(framework, "gui", service, now=NOW, get=get)
    assert {b.provider: b.state for b in balances} == {"DeepSeek": "ok", "OpenRouter": "ok", "OpenAI": "no_endpoint"}
    deepseek = next(b for b in balances if b.provider == "DeepSeek")
    totals = {a.currency: a.value for a in deepseek.amounts if a.spendable}
    assert totals == {"CNY": Decimal("110.00"), "USD": Decimal("6.98")}, "each currency on its own"
    assert (BALANCE_URL, KEY) in get.calls and len(get.calls) == 2, "each key only to its own provider"
    openai = next(b for b in balances if b.provider == "OpenAI")
    assert "expert" not in openai.reason and openai.docs.startswith("https://")


def test_one_provider_also_without_a_sign_in_and_a_local_one(tmp_path):
    framework, service = signed_in(tmp_path, {})
    assert ab.signed_in_balances(framework, "cli", service) == []
    (none,) = ab.signed_in_balances(framework, "cli", service, "deepseek", get=Get())
    assert none.state == "needs_key" and not none.amounts, "a reason, never a 0"
    (local,) = ab.signed_in_balances(framework, "cli", service, "ollama")
    assert local.state == "local"
    with pytest.raises(ValueError, match="Unknown AI provider"):
        ab.signed_in_balances(framework, "cli", service, "nobody")


def test_only_the_person_reads_the_balances_and_offline_mode_reads_none(tmp_path):
    framework, service = signed_in(tmp_path, SECRETS)
    for actor in ("mcp", "ditto", "framework"):
        with pytest.raises(PermissionError):
            ab.signed_in_balances(framework, actor, service)
    framework, service = signed_in(tmp_path, SECRETS, offline_mode=True)
    get = Get()
    (balance,) = ab.signed_in_balances(framework, "gui", service, get=get)
    assert balance.state == "offline" and get.calls == []


def test_the_german_window_shows_the_balance_in_german_also_from_the_kept_state(tmp_path):
    from orchestrator.Core import ecb_rates
    framework, service = signed_in(tmp_path, {**SECRETS, "cred/openai/api_key": "sk-" + "proj-" + "O" * 40})
    rates = ecb_rates.Rates({"USD": ecb_rates.Rate("USD", Decimal("1.0856"), "2026-12-30"),
                             "CNY": ecb_rates.Rate("CNY", Decimal("7.5"), "2026-12-30")}, "", True)
    get = Get(deepseek=DEEPSEEK_BALANCE)
    for number in (1, 2):   # read, then kept in the file
        balances = ab.signed_in_balances(framework, "gui", service, now=NOW, get=get)
        shown = "\n".join(ab.lines(balances, rates, "de"))
        assert len(get.calls) == 1, number
        when = NOW.astimezone().strftime("%d.%m.%Y, %H:%M Uhr")
        assert f"Guthaben (DeepSeek), GET {BALANCE_URL}, dokumentiert unter https://" in shown and when in shown
        assert "  gesamt (geschenkt und aufgeladen): 6,98 USD (etwa 6,43 EUR)" in shown and "  geschenkt: 0,00" in shown
        assert "Guthaben (OpenAI): OpenAI bietet kein Guthaben über seine API an" in shown
        assert "Insgesamt verfügbar: etwa 21,10 EUR." in shown
        assert "Referenzkurs der EZB vom 30.12.2026: 1 EUR = 1,0856 USD (alt)" in shown
        assert not {"Balance", "granted", "Source:", "Spendable", "about"} & set(shown.replace("(", " ").split())
    english = "\n".join(ab.lines(balances, rates))
    assert "Balance (DeepSeek)" in english and "6.98 USD (about 6.43 EUR)" in english


def test_a_kept_failure_is_german_too_with_its_hint(tmp_path):
    way = next(w for w in ab.WAYS if w.id == "openrouter_account")
    refused = RuntimeError("no")
    setattr(refused, "status", 401)

    def get(url, key):
        raise refused

    for _ in range(2):   # the failure itself, then the one kept in the file
        balance = ab.read_way(tmp_path, way, "k", now=NOW, get=get)
        (line,) = ab.lines([balance], None, "de")
        assert line.startswith("Guthaben (OpenRouter (das ganze Konto)): Das Guthaben ließ sich jetzt nicht lesen: der "
                               "Schlüssel ist falsch, abgelaufen oder gesperrt (HTTP 401); das Guthaben des Kontos "
                               "braucht einen Management-Key von OpenRouter. Quelle: https://")
        assert "HTTP 401" in balance.reason and "the key is wrong" in json.dumps(balance.as_json())


def test_a_sentence_keeps_its_key_and_a_damaged_kept_one_is_empty():
    from orchestrator.utils.said import in_language, pack, say, unpack
    said = say("balance.said.not_read_now", reason=say("balance.said.http_429"))
    again = unpack(json.loads(json.dumps(pack(said))))
    assert again == said and in_language(again, "de").endswith("der Anbieter bittet zu warten (HTTP 429).")
    assert in_language("HTTP 500 from the server", "de") == "HTTP 500 from the server"
    for damaged in (None, 7, [], {"say": "no.such.key"}, {"say": 7}, {"say": "balance.said.not_read_now", "with": 7}):
        assert unpack(damaged) == ""


def test_every_balance_text_and_every_name_of_the_shipped_presets_is_german_too():
    from string import Formatter
    from orchestrator.utils import l10n_balance, l10n_signin
    english, german = l10n_balance.TEXTS["en"], l10n_balance.TEXTS["de"]
    assert set(english) == set(german)

    def names(text):
        return {name for _, name, _, _ in Formatter().parse(text) if name}

    assert all(names(english[key]) == names(german[key]) for key in english)
    known = {v for k, v in l10n_signin.TEXTS["en"].items() if k.startswith("signin.catalog.")}
    names_only = {"Anthropic Claude (API)", "OpenAI (Responses API)", "DeepSeek", "OpenRouter"}   # the same in German
    used = set()
    for preset in load_catalog().providers.values():
        used.add(preset.label)
        for method in preset.methods:
            used |= {method.label, method.note, method.where} | {f.label for f in method.fields}
    used -= {None, ""}
    assert used - names_only == known, "a changed text of llm_providers.yml needs its German one"


def run(*args):
    return CliRunner().invoke(cli.cli, ["-q", "ditto", "auth", "balance", *args], obj=cli.FrameworkContext())


def test_the_command_shows_the_balance_with_the_euro_and_never_the_key(tmp_path, monkeypatch, memory_keyring):
    from orchestrator.Core import ecb_rates, vault_key
    vault_key.reset_probe()
    monkeypatch.setenv("LLM_FRAMEWORK_HOME", str(tmp_path / "state"))
    empty = run()
    assert empty.exit_code == 0 and "not signed in to a cloud provider" in empty.output
    monkeypatch.setenv("DEEPSEEK_API_KEY", KEY)
    asked = []

    def download(url, key):
        asked.append((url, key))
        return json.dumps(DEEPSEEK_BALANCE).encode()

    monkeypatch.setattr(ab, "_download", download)
    monkeypatch.setattr(ecb_rates, "rates_for", lambda *a, **k: ecb_rates.Rates(
        {"USD": ecb_rates.Rate("USD", Decimal("1.0856"), "2026-12-30")}, "2026-12-30T16:00:00+00:00"))
    shown = run("DeepSeek")
    assert shown.exit_code == 0, shown.output
    assert "6.98 USD (about 6.43 EUR)" in shown.output and f"GET {BALANCE_URL}" in shown.output
    assert asked == [(BALANCE_URL, KEY)] and KEY not in shown.output
    data = json.loads(run("--json").output)
    assert [b["provider"] for b in data["balances"]] == ["DeepSeek"] and len(asked) == 1, "kept for ten minutes"
    run("--refresh")
    assert len(asked) == 2
    assert run("nobody").exit_code == 2
