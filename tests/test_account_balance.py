"""
The balance of the expert's account (orchestrator/Core/account_balance.py; DESIGN, Ditto as the pilot in the module
wizard, step 3d; research: docs/recherche/Balance.md): every provider with a documented balance endpoint, read with the
example answer of its own page and converted from cents or 1/10,000 USD; a number whose unit or sign the page does not
state shown as uncertain and never compared; the providers without an endpoint named with their page; the rules of
chimera (600 seconds fresh, a refresh on request, 60 seconds and Retry-After after a failure, a named failure instead of
a 0, no key in the kept file); the euro in brackets; whether the balance covers the most a call can cost; and the person
alone asks.
"""

import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from orchestrator.Core import account_balance as ab
from orchestrator.Core.ecb_rates import Rate, Rates
from tests.hosts import names_host, url_host

NOW = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)
RATES = Rates({"USD": Rate("USD", Decimal("1.0856"), "2026-12-02"),
               "CNY": Rate("CNY", Decimal("7.2306"), "2026-12-02")},
              "2026-12-02T16:00:00+00:00")
WAY = {w.id: w for w in ab.WAYS}


def raw(data):
    return json.dumps(data).encode()


# --- each documented answer (the examples and fields of each provider's page) ---------------------------------------

def test_deepseek_per_currency_with_granted_and_topped_up():
    amounts = WAY["deepseek"].parse(raw({"is_available": True, "balance_infos": [
        {"currency": "CNY", "total_balance": "110.00", "granted_balance": "10.00", "topped_up_balance": "100.00"}]}))
    total, granted, topped = amounts
    assert (total.currency, total.value, total.spendable) == ("CNY", Decimal("110.00"), True)
    assert granted.value == Decimal("10.00") and not granted.spendable and topped.value == Decimal("100.00")


def test_openrouter_the_key_s_binding_budget_or_its_remaining_limit():
    with_budget = WAY["openrouter_key"].parse(raw({"data": {"limit": 100, "limit_remaining": 74.5, "usage": 25.5,
                                                            "effective_budget": {"scope": "key_limit",
                                                                                 "remaining_usd": 17.5}}}))
    assert with_budget[0].value == Decimal("17.5") and "binding budget" in with_budget[0].label
    plain = WAY["openrouter_key"].parse(raw({"data": {"limit_remaining": 74.5, "usage": 25.5}}))
    assert plain[0].value == Decimal("74.5") and plain[0].spendable
    unlimited = WAY["openrouter_key"].parse(raw({"data": {"limit": None, "limit_remaining": None, "usage": 3}}))
    assert not any(a.spendable for a in unlimited) and "no limit of its own" in unlimited[-1].label
    account = WAY["openrouter_account"].parse(raw({"data": {"total_credits": 100.5, "total_usage": 25.75}}))
    assert account[0].value == Decimal("74.75") and "names no unit" in account[0].uncertain


def test_the_other_documented_answers_and_their_units():
    moonshot = WAY["moonshot"].parse(raw({"code": 0, "data": {"available_balance": 49.5, "voucher_balance": 46.5,
                                                              "cash_balance": 3}}))
    assert moonshot[0].value == Decimal("49.5") and moonshot[0].currency == "USD"
    novita = WAY["novita"].parse(raw({"credit_balance": 123456}))
    assert novita[0].value == Decimal("12.3456"), "1/10,000 USD"
    venice = WAY["venice"].parse(raw({"canConsume": True, "balances": {"usd": 12.5, "diem": 3.0}}))
    assert venice[0].value == Decimal("12.5") and not venice[1].spendable
    assert WAY["aimlapi"].parse(raw({"current_balance": 7.25, "currency": "USD"}))[0].value == Decimal("7.25")
    assert WAY["hyperbolic"].parse(raw({"balanceCents": 1234, "maxOverdraftCents": 0}))[0].value == Decimal("12.34")
    assert WAY["cloudflare"].parse(raw({"result": {"balance": 250.5}}))[0].value == Decimal("2.505"), "US cents"


def test_numbers_the_pages_leave_open_are_uncertain_and_never_spendable():
    silicon = WAY["siliconflow"].parse(raw({"data": {"totalBalance": "88.88", "chargeBalance": "88.00"}}))
    assert all(a.uncertain and not a.spendable for a in silicon) and silicon[0].currency == ""
    deepinfra = WAY["deepinfra"].parse(raw({"stripe_balance": -12.5}))
    assert deepinfra[0].value == Decimal("12.5") and "names no unit" in deepinfra[0].uncertain
    xai = WAY["xai"].parse(raw({"changes": [], "total": {"val": "-2500"}}))
    assert xai[0].value == Decimal("-25") and "sign" in xai[0].uncertain


def test_an_answer_without_its_number_is_refused_never_a_zero():
    with pytest.raises(ab.BalanceRefused, match="no total_balance|names no balance"):
        WAY["deepseek"].parse(raw({"balance_infos": [{"currency": "CNY"}]}))
    with pytest.raises(ab.BalanceRefused, match="no JSON"):
        WAY["novita"].parse(b"<html>")


# --- the matching by provider and host ------------------------------------------------------------------------------

def test_the_ways_by_provider_and_host():
    assert [w.id for w in ab.ways_for("custom", "https://api.deepseek.com/v1")] == ["deepseek"]
    assert [w.id for w in ab.ways_for("openrouter", "https://openrouter.ai/api/v1")] == ["openrouter_key",
                                                                                         "openrouter_account"]
    assert [w.id for w in ab.ways_for("custom", "https://api.hyperbolic.xyz/v1")] == ["hyperbolic"]
    assert ab.ways_for("anthropic", "https://api.anthropic.com") == []
    anthropic = ab.no_endpoint_of("anthropic", "https://api.anthropic.com")
    assert anthropic is not None and anthropic[0] == "Anthropic"
    mistral = ab.no_endpoint_of("custom", "https://api.mistral.ai/v1")
    assert mistral is not None and mistral[0] == "Mistral"
    assert ab.no_endpoint_of("custom", "https://llm.example.com/v1") is None
    assert set(ab.SECRETS) == {"openrouter_management_key", "xai_management_key", "deepinfra_billing_token",
                               "cloudflare_api_token"}


def test_every_way_and_every_page_is_https_and_the_secrets_are_known():
    from orchestrator.Core.secret_entries import KNOWN_SECRETS
    for way in ab.WAYS:
        assert way.url.startswith("https://") and way.docs.startswith("https://"), way.id
    for _label, page in ab.NO_ENDPOINT.values():
        assert page.startswith("https://")
    assert set(ab.SECRETS) <= set(KNOWN_SECRETS)


# --- the rules ------------------------------------------------------------------------------------------------------

class Get:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, url, key):
        self.calls.append((url, key))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return raw(answer)


def refused(status, retry_after=None):
    from orchestrator.utils.download import DownloadError
    error = DownloadError(f"Download of the balance failed: HTTP {status}")
    error.status, error.retry_after = status, retry_after
    return error


DEEPSEEK = {"balance_infos": [{"currency": "USD", "total_balance": "4.20"}]}


def test_fresh_for_600_seconds_a_refresh_on_request_and_no_key_in_the_file(tmp_path):
    get = Get(DEEPSEEK, DEEPSEEK)
    first = ab.read_way(tmp_path, WAY["deepseek"], "sk-secret-key", now=NOW, get=get)
    assert first.state == "ok" and first.amounts[0].value == Decimal("4.20") and not first.old
    assert first.source == "GET https://api.deepseek.com/user/balance"
    ab.read_way(tmp_path, WAY["deepseek"], "sk-secret-key", now=NOW + timedelta(seconds=300), get=get)
    assert len(get.calls) == 1
    ab.read_way(tmp_path, WAY["deepseek"], "sk-secret-key", now=NOW + timedelta(seconds=300), refresh=True, get=get)
    assert len(get.calls) == 2 and get.calls[0] == ("https://api.deepseek.com/user/balance", "sk-secret-key")
    text = ab.balance_file(tmp_path).read_text()
    assert "sk-secret-key" not in text
    if os.name == "posix":
        assert oct(ab.balance_file(tmp_path).stat().st_mode & 0o777) == "0o600"


def test_nothing_derived_from_the_key_is_kept_and_another_key_reads_again(tmp_path):
    """The state is named by the way and its address only; a state an earlier version named by a short hash of the
    key is dropped from the file; another key in the same process reads the balance again at once."""
    path = ab.balance_file(tmp_path)
    path.write_text(json.dumps({"deepseek:0123456789abcdef": {"fetched": NOW.isoformat(), "amounts": []}}))
    get = Get(DEEPSEEK, {"balance_infos": [{"currency": "USD", "total_balance": "9.00"}]})
    ab.read_way(tmp_path, WAY["deepseek"], "first-key", now=NOW, get=get)
    kept = json.loads(path.read_text())
    assert list(kept) == ["deepseek:https://api.deepseek.com/user/balance"], "no slot named after the key"
    assert "first-key" not in path.read_text()
    other = ab.read_way(tmp_path, WAY["deepseek"], "second-key", now=NOW + timedelta(seconds=60), get=get)
    assert len(get.calls) == 2 and get.calls[1][1] == "second-key" and other.amounts[0].value == Decimal("9.00")
    ab.read_way(tmp_path, WAY["deepseek"], "second-key", now=NOW + timedelta(seconds=120), get=get)
    assert len(get.calls) == 2, "the same key keeps the fresh balance"


def test_a_failure_is_named_the_old_state_stays_old_and_the_next_try_waits(tmp_path):
    get = Get(DEEPSEEK, refused(401), refused(429, "300"))
    ab.read_way(tmp_path, WAY["deepseek"], "k", now=NOW, get=get)
    failed = ab.read_way(tmp_path, WAY["deepseek"], "k", now=NOW + timedelta(seconds=700), get=get)
    assert failed.state == "ok" and failed.old and failed.amounts[0].value == Decimal("4.20")
    assert "wrong, expired or blocked (HTTP 401)" in failed.reason
    ab.read_way(tmp_path, WAY["deepseek"], "k", now=NOW + timedelta(seconds=730), refresh=True, get=get)
    assert len(get.calls) == 2, "at least 60 seconds after a failure"
    ab.read_way(tmp_path, WAY["deepseek"], "k", now=NOW + timedelta(seconds=770), refresh=True, get=get)
    waited = ab.read_way(tmp_path, WAY["deepseek"], "k", now=NOW + timedelta(seconds=900), refresh=True, get=get)
    assert len(get.calls) == 3 and "HTTP 429" in waited.reason, "the provider's Retry-After of 300 seconds"


def test_never_a_zero_without_a_number_and_the_hint_of_the_way(tmp_path):
    nothing = ab.read_way(tmp_path, WAY["deepinfra"], "k", now=NOW, get=Get(refused(403)))
    assert nothing.state == "failed" and not nothing.amounts and "billing:read" in nothing.reason
    no_key = ab.read_way(tmp_path, WAY["xai"], "", team="t1", now=NOW, get=Get())
    assert no_key.state == "needs_key" and "xai_management_key" in no_key.reason


# --- what the person reads, and the comparison with the call's most -------------------------------------------------

def ok(*amounts, provider="DeepSeek", old=False):
    return ab.Balance("ok", provider, list(amounts), "GET https://api.deepseek.com/user/balance",
                      "https://api-docs.deepseek.com/api/get-user-balance", fetched="2026-12-02T18:00:00+00:00",
                      old=old)


def test_the_lines_show_the_currency_the_euro_and_the_source():
    text = "\n".join(ab.lines([ok(ab.Amount("CNY", Decimal("110.00"), "total"))], RATES))
    assert "total: 110.00 CNY (about 15.21 EUR)" in text and "GET https://api.deepseek.com/user/balance" in text
    assert "ECB reference rate of 2026-12-02: 1 EUR = 7.2306 CNY" in text and "about 15.21 EUR." in text
    none = ab.Balance("no_endpoint", "Anthropic", docs="https://platform.claude.com/docs/en/manage-claude/usage-cost-api",
                      reason="Anthropic offers no balance over its API.")
    assert "Source: https://platform.claude.com" in ab.lines([none])[0]
    uncertain = ab.lines([ok(ab.Amount("", Decimal("88.88"), "total balance", False, "no currency"))], RATES)
    assert "(currency not stated)" in uncertain[1] and "[uncertain: no currency]" in uncertain[1]


def test_covers_short_or_unknown():
    assert ab.coverage([ok(ab.Amount("USD", Decimal("5"), "total"))], 0.5)[0] == "covers"
    state, line = ab.coverage([ok(ab.Amount("USD", Decimal("0.20"), "total"))], 0.5)
    assert state == "short" and "may not cover" in line
    assert ab.coverage([ok(ab.Amount("CNY", Decimal("72.306"), "total"))], 5.0, RATES)[0] == "covers", "10.86 USD"
    assert ab.coverage([ok(ab.Amount("CNY", Decimal("72.306"), "total"))], 5.0)[0] == "unknown", "no rate"
    assert ab.coverage([ok(ab.Amount("USD", Decimal("99"), "t", False, "sign not stated"))], 0.5)[0] == "unknown"
    assert ab.coverage([ok(ab.Amount("USD", Decimal("99"), "t"), old=True)], 0.5)[0] == "unknown", "an old state"
    assert ab.coverage([ok(ab.Amount("USD", Decimal("99"), "t"))], None)[0] == "unknown"
    assert ab.coverage([ab.Balance("no_endpoint", "OpenAI")], 0.5)[0] == "unknown"


# --- the expert's account -------------------------------------------------------------------------------------------

class Client:
    def __init__(self, provider, base_url, local=False, key="sk-call-key"):
        self.target = SimpleNamespace(provider=provider, base_url=base_url, local=local,
                                      preset=SimpleNamespace(label=provider.title()))
        self.key = key

    def resolve(self, task="chat", provider=None, model=None):
        return self.target

    def credential(self, target):
        from orchestrator.security.redaction import SecretStr
        return SimpleNamespace(api_key=SecretStr(self.key))


def expert(monkeypatch, tmp_path, provider, base_url, *, local=False, secrets=None, **settings):
    from orchestrator.Core import archive_expert, model_ranking
    monkeypatch.setattr(archive_expert, "check_for", lambda fw, *a, **k: SimpleNamespace(expert=f"{provider}:m"))
    monkeypatch.setattr(model_ranking, "state_dir_of", lambda fw: tmp_path)
    client = Client(provider, base_url, local)
    ditto = SimpleNamespace(for_run=lambda p, m: SimpleNamespace(_client_for_call=lambda: client))
    vault = dict(secrets or {})
    return SimpleNamespace(config=SimpleNamespace(get=lambda k, d=None: settings.get(k, d)),
                           get_component=lambda name: ditto,
                           secrets_manager=SimpleNamespace(get_secret=vault.get))


def test_only_the_person_reads_it(monkeypatch, tmp_path):
    fw = expert(monkeypatch, tmp_path, "custom", "https://api.deepseek.com/v1")
    for actor in ("mcp", "ditto", "framework"):
        with pytest.raises(PermissionError):
            ab.balances_for(fw, actor)


def test_a_custom_provider_by_its_host_with_the_call_s_own_key(monkeypatch, tmp_path):
    fw = expert(monkeypatch, tmp_path, "custom", "https://api.deepseek.com/v1")
    get = Get(DEEPSEEK)
    (balance,) = ab.balances_for(fw, "gui", now=NOW, get=get)
    assert balance.state == "ok" and get.calls == [("https://api.deepseek.com/user/balance", "sk-call-key")]


def test_no_endpoint_unknown_and_local(monkeypatch, tmp_path):
    (anthropic,) = ab.balances_for(expert(monkeypatch, tmp_path, "anthropic", "https://api.anthropic.com"), "cli")
    assert anthropic.state == "no_endpoint" and "offers no balance over its API" in anthropic.reason
    assert url_host(anthropic.docs) == "platform.claude.com" and anthropic.docs.startswith("https://")
    (unknown,) = ab.balances_for(expert(monkeypatch, tmp_path, "custom", "https://llm.example.com/v1"), "cli")
    assert unknown.state == "unknown" and names_host(unknown.reason, "llm.example.com")
    (local,) = ab.balances_for(expert(monkeypatch, tmp_path, "ollama", "http://localhost:11434/v1", local=True), "cli")
    assert local.state == "local"


def test_offline_mode_reads_nothing(monkeypatch, tmp_path):
    from orchestrator.utils import locality
    monkeypatch.setattr(locality, "offline_mode", lambda config: True)
    fw = expert(monkeypatch, tmp_path, "custom", "https://api.deepseek.com/v1")
    (balance,) = ab.balances_for(fw, "cli", get=lambda url, key: pytest.fail("reached out"))
    assert balance.state == "offline"


def test_openrouter_s_account_only_with_the_person_s_management_key(monkeypatch, tmp_path):
    key = {"data": {"limit_remaining": 10, "usage": 1}}
    plain = ab.balances_for(expert(monkeypatch, tmp_path, "openrouter", "https://openrouter.ai/api/v1"), "gui",
                            now=NOW, get=Get(key))
    assert [b.provider for b in plain] == ["OpenRouter"]
    get = Get(key, {"data": {"total_credits": 20, "total_usage": 5}})
    both = ab.balances_for(expert(monkeypatch, tmp_path / "2", "openrouter", "https://openrouter.ai/api/v1",
                                  secrets={"openrouter_management_key": "mgmt"}), "gui", now=NOW, get=get)
    assert len(both) == 2 and get.calls[1] == ("https://openrouter.ai/api/v1/credits", "mgmt")


def test_xai_needs_its_team_and_cloudflare_takes_the_account_from_the_address(monkeypatch, tmp_path):
    (xai,) = ab.balances_for(expert(monkeypatch, tmp_path, "custom", "https://api.x.ai/v1",
                                    secrets={"xai_management_key": "mk"}), "gui", now=NOW, get=Get())
    assert xai.state == "needs_key" and ab.XAI_TEAM_SETTING in xai.reason
    get = Get({"result": {"balance": 500}})
    (cf,) = ab.balances_for(expert(monkeypatch, tmp_path, "custom",
                                   "https://gateway.ai.cloudflare.com/v1/acc123/my-gw/openai",
                                   secrets={"cloudflare_api_token": "cf"}), "gui", now=NOW, get=get)
    assert cf.amounts[0].value == Decimal("5") and get.calls[0] == (
        "https://api.cloudflare.com/client/v4/accounts/acc123/ai-gateway/billing/credit-balance", "cf")


def test_deepinfra_takes_its_billing_token_else_tries_the_call_s_key(monkeypatch, tmp_path):
    get = Get({"stripe_balance": -3})
    ab.balances_for(expert(monkeypatch, tmp_path, "custom", "https://api.deepinfra.com/v1/openai"), "gui",
                    now=NOW, get=get)
    assert get.calls[0][1] == "sk-call-key"
    get = Get({"stripe_balance": -3})
    ab.balances_for(expert(monkeypatch, tmp_path / "2", "custom", "https://api.deepinfra.com/v1/openai",
                           secrets={"deepinfra_billing_token": "billing"}), "gui", now=NOW, get=get)
    assert get.calls[0][1] == "billing"
