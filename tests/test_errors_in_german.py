#!/usr/bin/env python3
"""What goes wrong at a sign-in, at a request to an AI provider, in an answer of Ditto or in the AI settings: a window
says it in its own language, the command line, the log and JSON say it in English (utils/said.py)."""

import ast
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from hosts import names_host
from orchestrator.Core import vault_key
from orchestrator.Core.ditto_manager import CODE_HINTS, DittoError, describe_llm_error
from orchestrator.Core.secrets_manager import SecretsManager
from orchestrator.llm import AuthFailed, BadRequest, LLMError, NotConfigured, RateLimited
from orchestrator.llm.auth.errors import ERRORS, auth_error, storage_error
from orchestrator.llm.auth.validate import ValidationResult
from orchestrator.llm.catalog import load_catalog
from orchestrator.llm.errors import map_anthropic_error, status_error
from orchestrator.llm.settings_change import AISettingsChange
from orchestrator.utils.localization import placeholders, text_tables, ui_text
from orchestrator.tools import grants
from orchestrator.utils.said import Number, Said, catalog_said, in_language, joined, pack, redacted, said_of, say

KEY = "sk-" + "proj-" + "O" * 40


def german(error: BaseException) -> str:
    return in_language(said_of(error), "de")


def test_every_code_has_its_sentence_in_both_languages_and_no_other_has_one():
    english, table = text_tables()["en"], text_tables()["de"]
    for code, spec in ERRORS.items():
        assert spec.code == code
        assert english[spec.key] != table[spec.key], code
        assert placeholders(english[spec.key]) == placeholders(table[spec.key])
    with_vendor = {key.removeprefix("autherr.") for key in english
                   if key.startswith("autherr.") and key.count(".") == 2}
    assert with_vendor == set(ERRORS), "a sentence for a code the table does not have"


@pytest.mark.parametrize("code", sorted(ERRORS))
def test_a_sign_in_error_is_english_for_the_command_line_and_german_for_a_window(code):
    error = auth_error(code, provider_label="Ollama (local)", url="http://localhost:1", detail="its own words")
    shown = german(error)
    assert str(error) == error.to_dict()["message"] == json.loads(json.dumps(error.to_dict()))["message"]
    assert shown != str(error) and shown.endswith("(its own words)") and str(error).endswith("(its own words)")
    assert "{" not in shown and "{" not in str(error)
    if "{provider_label}" in ERRORS[code].message:
        assert "Ollama (lokal)" in shown and "Ollama (local)" in str(error), "a name of the catalogue too"


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404, 408, 409, 429, 500])
def test_a_providers_status_is_said_in_german(status):
    error = status_error(status, "server text", "OpenRouter", retry_after=4 if status == 429 else None, code=None,
                         kw={"provider": "openrouter"})
    assert "OpenRouter" in german(error) and german(error) != str(error) and "(server text)" in german(error)


def test_a_secret_never_stays_in_a_sentence_in_either_language():
    error = LLMError(say("llmerr.failed", label="X", detail=f"invalid key {KEY}"))
    assert KEY not in str(error) and KEY not in german(error)
    assert not isinstance(said_of(error), Said), "the sentence with the key in its values is not kept"
    assert isinstance(redacted(say("llmerr.no_answer", label="X")), Said)
    error = auth_error("auth.network", provider_label="X", url="u", detail=f"token {KEY}")
    assert KEY not in str(error) and KEY not in german(error) and isinstance(said_of(error), Said)


def test_an_sdk_error_without_a_status_is_said_in_german():
    anthropic = pytest.importorskip("anthropic")
    httpx2 = pytest.importorskip("httpx2")
    request = httpx2.Request("GET", "https://api.anthropic.com")
    assert "nicht rechtzeitig" in german(map_anthropic_error(anthropic.APITimeoutError(request=request)))
    assert german(map_anthropic_error(RuntimeError("boom"))) == "Claude API: Die Anfrage ist fehlgeschlagen: boom"


def test_the_check_of_a_key_is_said_in_german():
    result = ValidationResult(True, "openai", "api_key", account_label="team", models=3, key_checked=False)
    assert result.message == "Valid, team, 3 models (the server answers without a key, so no key was checked)"
    assert in_language(result.message, "de") == ("Gültig, team, 3 Modelle (der Server antwortet ohne Schlüssel, "
                                                 "deshalb wurde keiner geprüft)")
    result = ValidationResult(False, "openai", "api_key", error=auth_error("openai.quota"))
    assert in_language(result.message, "de") == "Dieses OpenAI-Projekt hat kein Guthaben mehr."


@pytest.mark.parametrize("error", [
    *(NotConfigured("x", code=code) for code in CODE_HINTS), AuthFailed("x"), BadRequest("x"), LLMError("x"),
    RateLimited("x"), RateLimited("x", retry_after=3)], ids=lambda e: e.code or type(e).__name__)
def test_dittos_failure_says_what_to_do_in_german(error):
    message = describe_llm_error(error)
    shown = in_language(message, "de")
    assert message.endswith("\nDetails: x") and shown.endswith("\nEinzelheiten: x")
    assert shown.splitlines()[0] != message.splitlines()[0]
    assert german(DittoError(message)) == shown, "the error keeps it for the chat panel"
    if "Set up Ditto..." in message:
        assert "Ditto > Ditto einrichten..." in shown


def test_a_name_of_the_persons_own_catalogue_stays_as_it_is():
    assert catalog_said("My server") == "My server" and not isinstance(catalog_said("My server"), Said)
    assert catalog_said(None) == ""
    assert in_language(catalog_said("API key"), "de") == "API-Schlüssel"


def test_the_sign_in_window_shows_the_german_sentence(monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui.sign_in import error_text
    from orchestrator.utils import localization
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    assert error_text(auth_error("deepseek.balance")).startswith("Das Guthaben dieses DeepSeek-Kontos")
    assert error_text(RuntimeError(f"no {KEY}")).startswith("no ") and KEY not in error_text(RuntimeError(KEY))
    assert error_text(RuntimeError()) == "RuntimeError"


def test_the_chat_shows_dittos_failure_in_german(monkeypatch):
    pytest.importorskip("PySide6")
    from orchestrator.gui.chat_window import ChatWorker
    from orchestrator.utils import localization
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))

    def chat(*args, **kwargs):
        raise DittoError(describe_llm_error(NotConfigured(say("llmerr.no_url", label="X"))))
    shown = []
    worker = ChatWorker(SimpleNamespace(chat=chat), "hi", None, None)
    worker.failed.connect(shown.append)
    worker.run()
    assert shown and "noch nicht eingerichtet" in shown[0] and "keine Server-URL" in shown[0]


# --- the AI settings (llm/settings_change.py, utils/l10n_ai_settings.py) ---------------------------------------------

@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


def change_problems(catalog, provider, config=None, **values):
    change = AISettingsChange(catalog.get(provider), catalog, **values)
    return change.problems(config or {}, None)


@pytest.mark.parametrize("provider, values, code, german_text", [
    ("anthropic", {"model": "m"}, "key_missing", "API-Schlüssel gebraucht"),
    ("anthropic", {"model": "m", "api_key": "k", "workspace_id": "nonsense"}, "workspace_invalid", "Workspace-ID"),
    ("anthropic", {"model": "m", "api_key": "k", "offline_mode": True}, "offline_cloud", "Cloud-Anbieter"),
    ("custom", {"model": "m"}, "base_url_missing", "braucht eine Server-Adresse"),
    ("custom", {"model": "m", "base_url": "ftp://x"}, "base_url_invalid", "muss mit http://"),
    ("custom", {"model": "m", "base_url": "http://a:b@x"}, "base_url_invalid", "ohne Benutzername"),
    ("custom", {"model": "m", "base_url": "http://8.8.8.8/v1", "offline_mode": True}, "offline_cloud",
     "im Internet"),
    ("ollama", {}, "model_missing", "ein Modell wählen"),
    ("ollama", {"model": "m", "fallback_chain": ["nobody"]}, "fallback_unknown", "Ersatzkette: nobody"),
    ("ollama", {"model": "m", "fallback_chain": ["Claude Code"]}, "fallback_unknown", "Claude Code wurde entfernt"),
    ("ollama", {"model": "m", "cache_ram_mib": "-1"}, "cache_invalid:local_cache_ram_mib", "ganze Zahl in MiB")])
def test_a_refused_ai_setting_is_said_in_german_with_its_title(catalog, provider, values, code, german_text):
    found = {problem.code: problem for problem in change_problems(catalog, provider, **values)}
    problem = found[code]
    shown = in_language(problem.message, "de")
    assert german_text in shown and shown != str(problem.message) and "{" not in shown
    assert problem.title and "aiset." not in problem.title and "aiset." not in in_language(problem.title, "de")


def test_the_limits_of_the_prompt_cache_are_said_in_german():
    budget = SimpleNamespace(over_cap=lambda key, value: "hard" if value == "9999" else "soft",
                             hard_limits={"local_cache_ram_mib": 4096}, soft_caps={"local_cache_ram_mib": 1024,
                                                                                    "local_cache_keep_minutes": 60})
    refused = AISettingsChange.cache_change({"local_cache_ram_mib": "9999"}, budget).cache_problems()
    assert "feste" in in_language(refused[0].message, "de") and "hard limit of 4096" in refused[0].message
    warned = AISettingsChange.cache_change({"local_cache_keep_minutes": "0"}, budget).cache_warnings()
    assert "das Modell nie entladen" in in_language(warned[0], "de") and "never unloading the model" in warned[0]


def test_offline_modes_refusal_of_a_provider_is_said_in_german(catalog):
    cloud = catalog.get("anthropic").offline_refusal()
    assert "ist ein Cloud-Anbieter" in in_language(cloud.text, "de") and "is a cloud provider" in cloud.text
    server = catalog.get("custom").offline_refusal("http://8.8.8.8/v1")
    assert server.text == server.locality.refusal(f"the server address of {catalog.get('custom').label}")
    shown = in_language(server.text, "de")
    assert "die Server-Adresse von" in shown and "im Internet" in shown


def test_the_ai_settings_window_shows_the_refusal_in_german(monkeypatch, catalog):
    pytest.importorskip("PySide6")
    from orchestrator.gui import dialogs
    from orchestrator.utils import localization
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    shown = []
    monkeypatch.setattr(dialogs.QMessageBox, "warning", lambda parent, title, text: shown.append((title, text)))
    window: Any = SimpleNamespace(_change=lambda: AISettingsChange(catalog.get("ollama"), catalog),
                             _config=dict, _secrets=lambda: None)
    dialogs.AIConfigurationDialog._save_config(window)
    assert shown == [("Modell fehlt", "Bitte ein Modell wählen oder eingeben.")]


# --- the vault (Core/vault_key.py, Core/secrets_manager.py, utils/l10n_vault.py) --------------------------------------

def test_the_choices_of_the_vaults_protection_are_the_tables():
    listed = "; ".join(f"{mode}: {text}" for mode, text in vault_key.STORAGE_CHOICES.items() if mode != "keyring")
    assert vault_key.choices_text() == listed
    shown = in_language(vault_key.choices_text(), "de")
    assert all(f"{mode}: " in shown for mode in vault_key.STORAGE_CHOICES if mode != "keyring")


def test_a_keyring_that_cannot_be_used_is_said_in_german_with_its_reason():
    error = vault_key.keyring_unavailable(say("vaulterr.probe_forgets"))
    assert error.message == str(error) and "(it does not keep what is stored in it)" in str(error)
    assert "(er behält nicht, was in ihm gespeichert wird)" in german(error)
    assert "eine Passphrase, einmal pro Start eingegeben" in german(error)
    assert "Schlüsselbund" in german(storage_error(error, "openai")), "and as the reason of a refused sign-in"


def test_a_vault_that_does_not_open_says_why_in_german(tmp_path):
    manager = SecretsManager(tmp_path, storage="nonsense")
    assert not manager.initialize() and manager.storage_error is not None
    assert german(manager.storage_error).startswith("Unbekannter Wert „nonsense“ für secret_storage.")
    manager = SecretsManager(tmp_path, storage="insecure")
    assert manager.initialize() and manager.set_secret("a", "b")
    manager = SecretsManager(tmp_path, storage="helper", helper="nobody")
    assert not manager.initialize()
    problem = manager.load_error or (manager.storage_error and manager.storage_error.message)
    assert problem and in_language(problem, "de") != problem
    with pytest.raises(vault_key.StorageError) as refused:
        SecretsManager(tmp_path / "x", storage="ephemeral").change_storage("nonsense")
    assert "Wählbar sind keyring" in german(refused.value)


def test_a_failed_credential_helper_is_said_in_german(monkeypatch):
    with pytest.raises(vault_key.StorageUnavailable) as failed:
        vault_key.run_helper("llmcf-no-such-helper")
    assert german(failed.value) == "Der Hilfsbefehl „llmcf-no-such-helper“ wurde nicht gefunden."


def test_a_vault_held_by_another_process_is_said_in_german(tmp_path, monkeypatch):
    from orchestrator.utils.file_lock import LockTimeout, file_lock
    with file_lock(tmp_path / "x.lock"), pytest.raises(LockTimeout) as held:
        with file_lock(tmp_path / "x.lock", timeout=0.05):
            pass
    manager = SecretsManager(tmp_path, storage="insecure")

    def locked():
        raise held.value
    monkeypatch.setattr(manager, "_open", locked)
    assert not manager.initialize()
    problem = manager.storage_error
    assert problem is not None and problem.code == "storage.locked"
    assert str(problem) == str(held.value), "the same English sentence as the lock's own"
    assert "anderen Prozess benutzt" in german(problem)


# --- standing approvals (tools/grants.py, utils/l10n_grants.py) ------------------------------------------------------

@pytest.mark.parametrize("rule, scope, english, german_text", [
    (grants.PACK_RULE, {"kind": "recipe", "trust": "verified", "signing_key": "ab" * 32},
     "recipe packs from the signed index with trust verified, verified with the index key abababababababab",
     "Pakete der Art recipe aus dem signierten Index"),
    (grants.BUILD_RULE, {"target": "rk3588", "source": "hf", "max_gb": 5, "model": "*"},
     "builds for rk3588 of any model from Hugging Face up to 5 GB (safetensors or GGUF, ungated, permissive licence)",
     "Builds für rk3588 von jedem Modell aus Hugging Face bis 5 GB"),
    (grants.BUILD_RULE, {"target": "rk3588", "source": "hf", "max_gb": 0, "model": "a/b"},
     "builds for rk3588 of the model a/b from Hugging Face of any size (safetensors or GGUF, ungated, permissive "
     "licence)", "von dem Modell a/b aus Hugging Face in jeder Größe"),
    (grants.BUILD_RULE, {"target": "rk3588", "source": "local", "max_gb": None, "model": "m"},
     "builds for rk3588 of the model m from a local file (safetensors or GGUF, ungated, permissive licence)",
     "aus einer lokalen Datei"),
    (grants.DOWNLOAD_RULE, {"repo": "a/b", "max_gb": 20},
     "single-file downloads from the repository a/b up to 20 GB (GGUF, safetensors or small text files; ungated, "
     "permissive licence)", "aus dem Repository a/b bis 20 GB"),
    (grants.tool_rule("run_benchmark"), {"tool": "run_benchmark"}, "every call of run_benchmark",
     "jeder Aufruf von run_benchmark")])
def test_what_a_standing_approval_covers_is_said_in_both_languages(rule, scope, english, german_text):
    said = rule.summary(scope)
    assert said == english and len(said) <= 500 and german_text in in_language(said, "de")


@pytest.mark.parametrize("caller, client, linked, external, english, german_text", [
    ("mcp", "", None, False, "Every local stdio client (they all share one set of permissions) may then",
     "Jeder lokale stdio-Client"),
    ("mcp", "X", None, True, "this request came from X, as it reports itself", "diese Anfrage kam von X"),
    ("mcp:desk", "", None, False, "The client with the MCP token 'desk' may then", "MCP-Token „desk“ darf"),
    ("ditto", "", None, False, "Ditto may then", "Ditto darf dann"),
    ("ditto", "", ["a", "b"], False, "Ditto and the MCP tokens linked to it (a, b) may then", "(a, b) dürfen")])
def test_the_warning_before_a_standing_approval_is_said_in_both_languages(caller, client, linked, external, english,
                                                                           german_text):
    text = grants.warning_text(say("grant.may.runtime_stop"), caller, client, linked, external=external)
    shown = in_language(text, "de")
    assert english in text and "stop Ditto's local model server whenever it decides to, without asking you." in text
    assert german_text in shown and "Dittos lokalen Modellserver stoppen" in shown and "{" not in shown
    assert ("llm-cli mcp token add NAME" in shown) == (caller == "mcp")
    assert ("Claude Code zeigt" in shown) == ("Claude Code still shows" in text) == external
    assert len(text) <= 4000


def test_an_offer_another_process_stored_is_still_german():
    warning = grants.warning_text(say("grant.may.pack"), "ditto")
    offer = grants.GrantOffer(tool="t", caller="ditto", rule_version=1, scopes={"this": {"tool": "t"}},
                              summaries={"this": str(say("grant.covers.tool", tool="t"))}, durations=["24h"],
                              warning=warning, said={"warning": pack(warning),
                                                     "covers:this": pack(say("grant.covers.tool", tool="t"))})
    offer = grants.GrantOffer.model_validate_json(offer.model_dump_json())
    assert grants.offer_warning(offer, "de").startswith("Ditto darf dann ohne Rückfrage")
    assert grants.offer_summary(offer, "this", "de") == "jeder Aufruf von t"
    plain = offer.model_copy(update={"said": {}})
    assert grants.offer_warning(plain, "de") == offer.warning == grants.offer_warning(offer, "en")


def test_a_stored_standing_approval_is_said_anew_from_its_scope():
    grant = grants.Grant(id="g_" + "0" * 16, tool="t", scope={"tool": "t"}, summary="every call of t", rule_version=2,
                         created="2026-01-01T00:00:00+00:00", created_via="gui")
    rule = SimpleNamespace(rule=grants.tool_rule("t"), version=2)
    registry = SimpleNamespace(get=lambda name: SimpleNamespace(grant=rule))
    assert grants.grant_covers(registry, grant, "de") == "jeder Aufruf von t"
    rule.version = 3
    assert grants.grant_covers(registry, grant, "de") == "every call of t", "an outdated one keeps its stored text"
    assert grants.grant_covers(None, grant, "de") == "every call of t"


def test_every_tools_warning_is_a_sentence_of_the_table(tmp_path, monkeypatch):
    from orchestrator.tools.framework_tools import build_tool_registry
    monkeypatch.setattr(vault_key, "keyring_usable", lambda: False)
    config = SimpleNamespace(user_state_dir=tmp_path)
    registry = build_tool_registry(SimpleNamespace(config=config, build_service=Mock()))
    rules = {spec.name: spec.grant for spec in registry.list() if spec.grant is not None}
    assert len(rules) >= 8
    for name, rule in rules.items():
        assert isinstance(rule.warning, Said) and in_language(rule.warning, "de") != rule.warning, name


# --- the expert of Ditto's archive: check, plan, verdict, costs, ranking ----------------------------------------------

def test_joined_sentences_and_numbers_keep_what_they_are():
    both = joined([say("ranking.said.weaker"), "", say("expert.said.no_corrected")])
    assert both == "The expert does not rank above Ditto's model: choose a stronger model. The expert gave no " \
                   "corrected value."
    assert in_language(both, "de").endswith("Der Experte hat keinen korrigierten Wert genannt.")
    assert joined([]) == "" and joined(["a"]) == "a"
    assert in_language(Number("1.875"), "de") == "1,875" and in_language(Number("1.875"), "en") == "1.875"


def test_costs_are_said_in_both_languages_with_the_languages_decimal_sign():
    from orchestrator.llm import model_prices as prices
    price = prices.Price(1.875, 10, "https://x.example", "2026-12-01", search=0.01)
    cost = prices.estimate(price, 1000, 2000, searches_max=5)
    assert cost.lines[0] == ("Estimated cost: at most $0.0719 (1000 prompt tokens at $1.875, up to 2000 output tokens "
                             "at $10 per million, up to 5 web searches at $0.01 each).")
    shown = "\n".join(in_language(line, "de") for line in cost.lines)
    assert "höchstens 0,0719 $" in shown and "zu 1,875 $" in shown and "je 0,01 $" in shown
    assert "Preis: 1,875 $ für die Eingabe" in shown and "geprüft am 2026-12-01" in shown and "{" not in shown
    after = prices.actual(price, SimpleNamespace(input_tokens=10, output_tokens=10), 2)
    assert in_language(after.lines[0], "de").startswith("Kosten: 0,0201 $ (10 Prompt-Token")
    assert in_language(prices.estimate(None, 1, 1).lines[0], "de").startswith("Für dieses Modell ist kein Preis")
    table = {"prices": {"p": {"source": "s", "checked": "c", "models": {"m": {
        "input": 1, "output": 2, "until": "2999-01-01", "then_input": 1.5, "then_output": 2.5}}}}}
    noted = prices.table_price("p", "m", table=table)
    assert noted is not None and in_language(noted.notes[0], "de") == (
        "Dieser Preis gilt bis 2999-01-01; danach sind es 1,5 $ für die Eingabe und 2,5 $ für die Ausgabe.")


def test_the_ranking_and_the_experts_check_are_german_in_a_german_window():
    from orchestrator.Core import archive_expert, model_ranking as mr
    from orchestrator.llm.catalog import load_catalog
    ranking = mr.Ranking("lmarena", [mr.Row("a", 1500.5), mr.Row("b", 1400)], "2026-12-01", "2026-12-02T00:00:00")
    table = {"lmarena": {"a": "openai:a", "b": "anthropic:b"}}
    stronger = mr.compare(ranking, "anthropic:b", "openai:a", table)
    shown = stronger.lines("de")
    assert "Stand 2026-12-01, geholt 2026-12-02" in shown[0]
    assert shown[2] == "Der Experte openai:a: Platz 1 von 2 als a, Wertung 1500,5"
    assert stronger.lines()[2] == "The expert openai:a: place 1 of 2 as a, score 1500.5"
    assert "Nötig ist ein stärkeres Modell" in mr.compare(ranking, "openai:a", "anthropic:b", table).lines("de")[-1]
    assert "x:1 und x:2 stehen nicht" in mr.compare(ranking, "x:1", "x:2", table).lines("de")[-1]
    assert mr.summary_lines(ranking, lang="de")[2] == "  1. a (1500,5)"
    assert mr.summary_lines(None, lang="de") == ["Auf diesem Computer wurde noch keine Modell-Rangliste geholt."]
    checked = archive_expert.check("openai:a", "anthropic:b", load_catalog(), ranking, "high", table)
    assert checked.lines("de")[0] == "Der Experte: openai:a (Aufwand high); Dittos Modell: anthropic:b."
    assert checked.lines()[0] == "The expert: openai:a (effort high); Ditto's model: anthropic:b."
    for expert, ditto, effort, words in (("", "", "", "kein Experte gesetzt"), ("x", "", "", "Anbieter:Modell"),
                                         ("nobody:x", "", "", "gibt es im Katalog nicht"),
                                         ("openai:a", "openai:a", "", "Dittos eigenes Modell"),
                                         ("openai:a", "", "", "nicht eingerichtet"),
                                         ("openai:a", "", "huge", "Den Aufwand 'huge' gibt es nicht")):
        assert words in archive_expert.check(expert, ditto, load_catalog(), None, effort).lines("de")[-1]


def test_the_experts_plan_and_verdict_are_german_and_its_own_words_stay():
    from orchestrator.Core import archive_expert_call as call
    from orchestrator.llm.model_prices import estimate
    check = SimpleNamespace(expert="openai:a", effort="high", web_search=SimpleNamespace(tool="web_search"))
    for web, words in ((call.WEB_PROVIDER, "die eigene des Anbieters (web_search), höchstens 3"),
                       (call.WEB_FRAMEWORK, "die des Frameworks, höchstens 3"), (call.WEB_NONE, "Websuche: keine")):
        plan = call.ExpertPlan(SimpleNamespace(key="k"), check, "s", "p", "SENT", web, 256, estimate(None, 1, 1), 3)
        german_lines, english = plan.preview_lines("de"), plan.preview_lines()
        assert german_lines[0] == "Der Experte openai:a (Aufwand high) wird zum Archiv-Eintrag k gefragt."
        assert any(words in line for line in german_lines) and "SENT" in german_lines
        assert english[0] == "The expert openai:a (effort high) is asked about the archive entry k."
        assert english[-1] == "Asking the expert needs your yes to ask without a confirmed balance."
        assert len(english) == len(german_lines) and "ausdrückliches Ja" in german_lines[-1]
    verdict = call.ExpertVerdict(verdict="made_up", reasons=["My own words."], corrected_value="int8", searched=True)
    result = call.ExpertResult(verdict, estimate(None, 1, 1), 2)
    assert result.lines("de")[:3] == ["Urteil: erfunden (2 Suchen)", "Gründe:", "  - My own words."]
    assert result.lines()[0] == "Verdict: made_up (2 searches)" and "Korrigierter Wert: int8" in result.lines("de")
    assert call.ExpertResult(None, estimate(None, 1, 1), stop="max_tokens").lines("de")[0] == (
        "Der Experte hat kein Urteil abgegeben (max_tokens).")


def test_whether_the_balance_covers_the_call_is_said_in_both_languages():
    from orchestrator.Core import account_balance as ab
    from decimal import Decimal
    balance = ab.Balance("ok", "OpenAI", [ab.Amount("USD", Decimal("5.5"), "credit")])
    state, line = ab.coverage([balance], 7.25)
    assert state == "short" and "about 5.50 USD, the call up to 7.25 USD" in line
    assert "etwa 5,50 USD, der Aufruf bis zu 7,25 USD" in in_language(line, "de")
    assert "deckt, was der Aufruf" in in_language(ab.coverage([balance], 1)[1], "de")
    assert "nicht bekannt" in in_language(ab.coverage([balance], None)[1], "de")
    assert "Kein geprüftes Guthaben" in in_language(ab.coverage([], 1)[1], "de")


def test_a_window_shows_a_raised_sentence_in_its_language():
    pytest.importorskip("PySide6")
    from orchestrator.gui.plain import one_line
    error = ValueError(say("expert.said.nothing_to_accept"))
    assert one_line(error, "de") == "Es gibt kein Urteil, das sich annehmen lässt."
    assert one_line(error, "en") == "There is no verdict to accept." and one_line("a\nb") == one_line("a\nb", "de")


# --- Ditto's local server: budget, model choice, measurement, errors -------------------------------------------------

def test_the_memory_budget_gives_its_reasons_in_both_languages():
    from orchestrator.runtime.hardware import GIB, HardwareInfo, local_budget
    hw = HardwareInfo(os="linux", arch="x86_64", ram_total=16 * GIB, ram_available=12 * GIB)
    budget = local_budget(hw, 3 * GIB, 40960, 8192)
    assert all(isinstance(reason, Said) for reason in budget.reasons.values()), "pydantic must keep the keys"
    shown = {key: in_language(reason, "de") for key, reason in budget.reasons.items()}
    assert "automatisch: ein Achtel des RAM" in shown["local_cache_ram_mib"]
    assert shown["local_cache_keep_minutes"] == "10 Minuten (automatisch)"
    assert "die Regel der Boards" in shown["local_kv_cache"] and "MiB (automatic: an eighth of the RAM" in \
        budget.reasons["local_cache_ram_mib"]
    saved = {"local_cache_ram_mib": "9999999", "local_cache_keep_minutes": "0", "local_kv_cache": "q8_0"}
    own = {key: in_language(reason, "de") for key, reason in
           local_budget(hw, 3 * GIB, 40960, 8192, saved=saved).reasons.items()}
    assert own["local_kv_cache"] == "q8_0 (eigene Einstellung)"
    assert own["local_cache_keep_minutes"] == "nie entladen (eigene Einstellung)"
    assert "liegen über der festen Grenze" in own["local_cache_ram_mib"]


def test_the_choice_of_dittos_model_is_said_in_both_languages():
    from orchestrator.runtime import tier_advice as ta
    from orchestrator.runtime.catalog import load_catalog as runtime_catalog
    from orchestrator.runtime.hardware import GIB, HardwareInfo, choose_model_tier
    hw = HardwareInfo(os="linux", arch="x86_64", ram_total=2 * GIB, ram_available=GIB)
    model, why = choose_model_tier(hw, runtime_catalog())
    assert isinstance(why, Said) and why.startswith(f"{model.tier}: 2.0 GiB RAM")
    assert in_language(why, "de").startswith(f"{model.tier}: 2,0 GiB RAM")
    marked = SimpleNamespace(tier="t2", needs_eval=True)
    record = {"tokens_s": 3.25, "kld": 0.2, "kld_unc": 0.01, "top1": 80, "verdict": "failed"}
    failed = ta.advise(marked, why, ta.RecordView(record)).text()
    assert "3.2 tokens/s, at least 8 needed; KLD 0.2000, at most 0.10" in failed
    assert "3,2 Token/s, mindestens 8 sind nötig; KLD 0,2000, höchstens 0,10" in in_language(failed, "de")
    for view, words in ((ta.RecordView(None), "nur ein Kandidat"),
                        (ta.RecordView(record, stale=True), "zählt nicht mehr"),
                        (ta.RecordView({**record, "verdict": "usable"}), "brauchbar, nicht gut"),
                        (ta.RecordView({**record, "verdict": "passed"}), "Messung auf diesem Computer bestanden")):
        text = ta.advise(marked, why, view).text()
        assert isinstance(text, Said) and words in in_language(text, "de")
    assert ta.numbers_text({}) == "nothing measured" and "KLD 0,2000 ± 0,0100" in in_language(ta.numbers_text(record),
                                                                                              "de")
    assert "beim Namen gewählt" in in_language(ta.start_notice(marked, ta.RecordView(None)), "de")
    assert "nicht bestanden" in in_language(ta.start_notice(marked, ta.RecordView(record)), "de")


def test_an_error_of_the_local_server_is_german_in_the_window():
    from orchestrator.Core.disk_plan import person_reason
    from orchestrator.runtime.llama_server import LocalRuntimeError, kv_needs_flash_attention_text
    problem = say("localsrv.problem.missing", what=say("localsrv.build.active", build="abc"))
    error = LocalRuntimeError(say("localsrv.not_started", problems=joined([problem, problem], by="semicolon"),
                                  command="llm-cli ditto runtime install"), log_tail="its own words")
    assert str(error) == ("The local model server is not started: the active build abc is missing or incomplete; the "
                          "active build abc is missing or incomplete. Build it again: llm-cli ditto runtime install")
    assert person_reason(error, "de") == (
        "Der lokale Modellserver ist nicht gestartet: der aktive Build abc fehlt oder ist unvollständig; der aktive "
        "Build abc fehlt oder ist unvollständig. Neu bauen: llm-cli ditto runtime install")
    assert error.log_tail == "its own words" and person_reason(OSError("its own"), "de") == "its own"
    assert "keine Flash Attention" in in_language(kv_needs_flash_attention_text("q8_0"), "de")


def test_every_sentence_of_the_core_exists_and_gets_exactly_its_values():
    """say("key", name=value) all over the framework: the key has a text in both languages, and its placeholders are the
    names it is given (a missing one would raise only once the sentence is needed)."""
    root = Path(__file__).resolve().parents[1] / "orchestrator"
    tables, wrong, seen = text_tables("du"), [], 0
    for path in sorted(root.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        if "utils.said import" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "say"
                    and node.args and isinstance(node.args[0], ast.Constant) and "." in str(node.args[0].value)
                    and " " not in str(node.args[0].value)):
                continue
            key, seen = str(node.args[0].value), seen + 1
            where = f"{path.relative_to(root)}:{node.lineno} {key}"
            if any(key not in tables[lang] for lang in ("en", "de")):
                wrong.append(f"{where}: no text")
            elif all(k.arg for k in node.keywords) and {k.arg for k in node.keywords} != {
                    p.split("!")[0] for p in placeholders(tables["en"][key]) if not p.startswith("path!:act_")
                    and not p.startswith("path!:btn_")}:   # {path:<objectName>} fills itself
                wrong.append(f"{where}: other values than {sorted(placeholders(tables['en'][key]))}")
    assert seen > 500 and wrong == []


def test_a_window_text_takes_a_sentence_of_the_core_in_its_own_language():
    why = say("hostbuild.store.unknown", build="abc")
    assert ui_text("runtime.mode.failed", "de", reason=why).count("es gibt keinen gespeicherten Build abc") == 1
    assert "there is no stored build abc" in ui_text("runtime.mode.failed", "en", reason=why)


def test_what_stops_a_build_of_llama_cpp_is_said_in_both_languages(tmp_path):
    from orchestrator.runtime.build.host import WAYS_OUT
    from orchestrator.runtime.build.store import BuildStore
    from orchestrator.runtime.build.verify import Check, VerifyReport
    report = VerifyReport([Check("devices", False, say("hostbuild.verify.devices", planned="Vulkan0",
                                                       found=say("hostbuild.verify.only_cpu")))])
    failed = say("hostbuild.host.failed", backend="vulkan", why=say("hostbuild.store.failed", why=report.summary()))
    assert str(failed) == ("the vulkan build failed: the build failed its verification: devices: planned Vulkan0, "
                           "found only the CPU: the build fell back to the CPU or the device is not usable")
    assert in_language(failed, "de") == (
        "der Build für vulkan ist fehlgeschlagen: der Build hat seine Prüfung nicht bestanden: devices: geplant "
        "Vulkan0, gefunden nur die CPU: Der Build ist auf die CPU ausgewichen, oder das Gerät ist nicht nutzbar")
    assert "Docker starten" in in_language(WAYS_OUT, "de")
    # the status shows the problems of the last install after a restart: still a sentence for either language
    store = BuildStore(tmp_path)
    stays = say("hostbuild.host.stays", why=failed)
    store.note_install([stays, "in a tool's own words"])
    kept = store.last_install()["problems"]
    assert kept == [stays, "in a tool's own words"]
    assert in_language(kept[0], "de").endswith("der CPU-Build bleibt aktiv")
    store.note_install([])
    assert store.last_install()["problems"] == []


def test_a_switch_of_the_runtime_mode_that_does_not_fit_is_said_in_both_languages():
    from orchestrator.Core.disk_plan import DiskCheck
    from orchestrator.runtime.runtime_mode import DOCKER_STORAGE, RUNTIME_FOLDER, SpaceEstimate, SpaceShortage
    gb = 1000 ** 3
    check = DiskCheck([RUNTIME_FOLDER, DOCKER_STORAGE], 8 * gb, int(1.5 * gb), 100 * gb, 2 * gb, 0, "disk", [], gb)
    estimate = SpaceEstimate("docker", say("rtmode.how.new", backend="cpu"), keeps=gb, checks=[check])
    shortage = SpaceShortage(estimate, "bare-metal", None)
    english, translated = str(shortage), german(shortage)
    assert "Docker does not fit next to bare metal, so nothing was built." in english and "1.5 GB free" in english
    assert "Docker passt nicht neben Bare Metal, deshalb wurde nichts gebaut." in translated
    assert "1,5 GB frei" in translated and "Dittos Laufzeitordner und Dockers Image-Speicher" in translated
    assert "nicht genug" in translated and "not enough" not in translated


# --- build plans, build dependencies, downloads (round 170) ---------------------------------------------------------

def test_no_window_shows_an_error_with_str():
    """str(error) forgets the key of a sentence of the core: a window would show the English one. Windows use
    gui/plain.error_text or one_line; the log lines and what is no exception stay out."""
    import ast
    found = []
    for path in sorted((Path(__file__).resolve().parents[1] / "orchestrator" / "gui").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for handler in (n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.name):
            logged = {id(x) for call in ast.walk(handler) if isinstance(call, ast.Call)
                      and isinstance(call.func, ast.Attribute)
                      and call.func.attr in ("debug", "info", "warning", "error", "exception")
                      and "log" in ast.unparse(call.func.value).lower() for x in ast.walk(call)}
            for node in ast.walk(handler):
                if id(node) in logged:
                    continue
                text = (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str"
                        and len(node.args) == 1 and isinstance(node.args[0], ast.Name)
                        and node.args[0].id == handler.name)
                part = (isinstance(node, ast.FormattedValue) and isinstance(node.value, ast.Name)
                        and node.value.id == handler.name)
                if text or part:
                    found.append(f"{path.name}:{node.lineno}")
    assert found == ["app.py:43"], found   # app.py: PySide6 itself is missing, there is no window yet


def test_why_no_build_plan_fits_is_german():
    from orchestrator.runtime.build.recipe import (PlanError, check_download_options, choose_build_base,
                                                   driver_update_note)
    from orchestrator.runtime.catalog import load_catalog
    catalog = load_catalog()
    with pytest.raises(PlanError) as caught:
        choose_build_base(catalog, "glibc", "2.5")
    german = in_language(said_of(caught.value), "de")
    assert "älter als jede Builder-Basis" in german and "older than every" in str(caught.value)
    with pytest.raises(PlanError) as caught:
        check_download_options({"LLAMA_BUILD_TESTS": "ON"})
    assert "muss bei jedem Build" in in_language(said_of(caught.value), "de") or \
        "darf nie" in in_language(said_of(caught.value), "de")
    from orchestrator.utils.said import say
    old = say("buildplan.cuda.driver", version="13.0", max="12.4")
    note = driver_update_note(["something else", old])
    assert str(note) == ("CUDA 13.0 is newer than the driver supports (CUDA 12.4): update the NVIDIA driver to use the "
                         "newer CUDA build")
    assert "den NVIDIA-Treiber aktualisieren" in in_language(note, "de")
    assert driver_update_note(["something else"]) is None


def test_a_missing_build_dependency_is_german(tmp_path):
    from orchestrator.runtime.build.deps import DEPENDENCIES, DependencyCache, DependencyMissing
    with pytest.raises(DependencyMissing) as caught:
        DependencyCache(tmp_path / "deps").ensure(DEPENDENCIES["KLEIDIAI"], offline=True)
    german = in_language(said_of(caught.value), "de")
    assert "Das Modul braucht KleidiAI, Arms optimierte CPU-Kernel" in german and "Offline-Modus" in german
    assert "The module needs KleidiAI, Arm's optimized CPU kernels" in str(caught.value)


def test_a_failed_download_is_german(tmp_path):
    from orchestrator.utils.download import DownloadError, FileLock, IntegrityError, PinnedDownloader
    with pytest.raises(IntegrityError) as caught:
        PinnedDownloader().fetch("https://example.org/a.bin", tmp_path / "a.bin", None, None)
    assert "kein sha256 und keine Größe festgelegt" in in_language(said_of(caught.value), "de")
    with FileLock(tmp_path / "x.lock"):
        with pytest.raises(DownloadError) as caught:
            with FileLock(tmp_path / "x.lock", timeout=-1, sleep=lambda _s: None):
                pass
    assert "wird von einem anderen Befehl" in in_language(said_of(caught.value), "de")


def test_a_hub_failure_is_german():
    from orchestrator.Core.hf_hub import hub_error, offline_refusal
    from orchestrator.utils.said import say
    error = hub_error(OSError("x"), say("buildplan.hf.lookup", repo="o/n"), False)
    assert str(error).startswith("The lookup of o/n failed: Hugging Face could not be reached")
    assert in_language(said_of(error), "de").startswith("Das Nachschlagen von o/n ist fehlgeschlagen: Hugging Face")
    assert "Offline-Modus" in in_language(said_of(offline_refusal()), "de")


def test_a_refusal_of_the_store_service_reaches_the_window_with_its_key():
    from orchestrator.store_service import protocol
    why = say("storesvc.secret_host", name="qdrant", host="example.org", port=6333)
    reply = json.loads(json.dumps(protocol.failure(protocol.E_REFUSED, why)))
    assert reply["message"] == str(why) and names_host(reply["message"], "example.org")
    heard = protocol.told(reply["message"], reply["said"])
    assert heard == why and "Geheimnis 'qdrant'" in in_language(heard, "de")
    plain_text = protocol.failure(protocol.E_REFUSED, "a plain reason")
    assert "said" not in plain_text and protocol.told("a plain reason", None) == "a plain reason"
    # a key that does not say what the message says is not believed
    assert protocol.told("another reason", reply["said"]) == "another reason"
    assert not isinstance(protocol.told("another reason", reply["said"]), Said)


def test_a_problem_beside_an_answer_of_the_store_service_keeps_its_key():
    from orchestrator.store_service import protocol
    answer = json.loads(json.dumps(protocol.answer(stored=False, **protocol.why(say("storesvc.base_unwritten")))))
    assert answer["problem"] == "the knowledge base could not be written"
    assert "Wissensbasis" in in_language(protocol.why_told(answer), "de")
    assert protocol.why("") == {"problem": ""} and protocol.why(None) == {"problem": ""}
    assert protocol.why_told({}) == ""


def test_the_client_of_the_store_service_raises_the_refusal_as_a_sentence(monkeypatch):
    from orchestrator.store_service import client, protocol
    reply = protocol.failure(protocol.E_REFUSED, say("storesvc.secret_none", name="hf"), case="trash_unknown")
    monkeypatch.setattr(client, "channel_call", lambda *_a: reply)
    with pytest.raises(client.StoreRefused) as caught:
        client.call("secrets.http")
    assert "hf" in str(caught.value) and caught.value.case == "trash_unknown"
    assert german(caught.value) != str(caught.value)


@pytest.mark.parametrize("of", ["vault", "audit"])
def test_every_reason_of_a_key_in_the_service_has_its_texts(of):
    tables = text_tables()
    for case in ("unread", "closed", "unprotected"):
        assert all(f"storesvc.key.{case}_{of}" in tables[lang] for lang in ("en", "de"))


def test_a_moves_progress_and_what_was_left_out_are_german():
    from orchestrator.store_service import move_flow, records_move_flow, vault_move_flow
    assert move_flow.phase_text("write", 3, 7) == "Writing your knowledge base in the service: 3 of 7"
    assert in_language(move_flow.phase_text("write", 3, 7), "de") == \
        "Deine Wissensbasis wird im Dienst geschrieben: 3 von 7"
    assert in_language(vault_move_flow.phase_text("check", 0, 0), "de") == "Sie werden im Dienst zurückgelesen..."
    assert in_language(records_move_flow.phase_text("build", 4, 0), "de") == \
        "Übergeben werden: deine Builds mit ihren Logs: 4"
    left = records_move_flow.not_taken_text({"refused": {"build": 2, "job": 1},
                                             "not_taken": [{"id": "b1", "reason": "too large"}]})
    assert left == "your builds with their logs: 2, your jobs: 1 [b1 (too large)]"
    assert in_language(left, "de") == "deine Builds mit ihren Logs: 2, deine Jobs: 1 [b1 (too large)]"
    assert records_move_flow.not_taken_text({"refused": {"job": 0}}) == ""


def test_the_room_for_a_snapshot_and_its_step_are_german():
    from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom, SnapshotRoom
    check = SimpleNamespace(verdict="does_not_fit", free=5_000_000, reserve=2_000_000, trash_bytes=1_000_000,
                            reserved_by_others=0)
    error = SnapshotNoRoom(SnapshotRoom(estimate=4_000_000, folder_bytes=9_000_000, check=check))
    assert str(error).startswith("Not enough disk space for the knowledge snapshot taken before the change: ")
    assert "5.0 MB free on that disk, 1.0 MB of it in the trash, 2.0 MB must stay free: not enough" in str(error)
    shown = german(error)
    assert "nicht genug" in shown and "davon 1.0 MB im Papierkorb" in shown and "Lösche oder exportiere" in shown
    assert "Not enough" not in shown and "llm-cli knowledge snapshots prune" in shown


def test_the_result_of_a_crawl_is_german_and_survives_the_crawlers_process():
    from orchestrator.Core.rag_manager import RAGManager
    from orchestrator.store_service import protocol
    from orchestrator.store_service.knowledge import plain
    from orchestrator.store_service.knowledge_client import _with_message
    crawler = SimpleNamespace(skipped=[], failed=[], stopped=True)
    result = RAGManager._crawl_result(crawler, 3, 9, "the disk is full")
    assert result["message"] == "Ingested 3 pages (9 chunks), stopped on request; then: the disk is full"
    there = _with_message(plain({**result, **protocol.why(result["message"], "message")}))
    assert there["message"] == result["message"] and "said" not in there
    assert in_language(there["message"], "de") == \
        "3 Seiten aufgenommen (9 Auszüge), auf Wunsch angehalten; dann: the disk is full"


def test_a_change_of_store_and_a_correction_say_why_not_in_german():
    from orchestrator.Core.knowledge_corrections import CorrectionError, check_words
    from orchestrator.Core.store_switch import STORE_VAULT, SwitchFailed, store_name
    failed = SwitchFailed(say("kb.switch.failed", store=store_name(STORE_VAULT), why="x", old="Qdrant Edge"))
    assert "Ziel: der Markdown-Vault" in german(failed) and "the Markdown vault" in str(failed)
    with pytest.raises(CorrectionError) as caught:
        check_words("wrong", "see /home/user/notes.txt", "it is old")
    assert german(caught.value).startswith("Der richtige Text: es steht ")
    assert str(caught.value).startswith("The corrected text cannot be stored: it holds ")


def test_a_changed_list_and_the_trash_say_it_in_german():
    from orchestrator.Core.deletion import PlanChanged, kept_reason
    from orchestrator.Core.trash import TrashError
    changed = PlanChanged(say("kb.del.list_trash"))
    assert "(the trash)" in str(changed) and "(der Papierkorb)" in german(changed)
    left = kept_reason("/data/x", ["/data/x/a", "/data/x/b"])
    assert left == "kept: could not remove 2 items (a, b)"
    assert in_language(left, "de") == "behalten: 2 Einträge ließen sich nicht entfernen (a, b)"
    assert "gibt es im Papierkorb nicht" in german(TrashError(say("kb.trash.none")))


def test_a_board_that_does_not_answer_and_its_settings_say_why_in_german():
    from orchestrator.remote.session import SessionFailure, failed_because
    from orchestrator.runtime.device.person_steps import not_known_error
    from orchestrator.runtime.device.settings import SettingsError, check_ssh_user
    because = failed_because("", OSError("no route"))
    failure = SessionFailure(say("brd.ses.key_read", host="board", because=because), "key_read")
    assert str(failure) == "Could not read the host key of board: no route"
    assert german(failure) == "Der Host-Schlüssel von board ließ sich nicht lesen: no route"
    unknown = not_known_error("board", 22, "new")
    assert "Trust it with 'llm-cli deploy run' or 'llm-cli scan --device'" in str(unknown)
    assert german(unknown).startswith("board:22 ist noch nicht vertraut")
    with pytest.raises(SettingsError) as caught:
        check_ssh_user("root")
    assert str(caught.value).startswith("the runtime never runs as root") and "nie als root" in german(caught.value)


def test_a_step_of_the_runtime_on_a_board_names_itself_in_german():
    from orchestrator.runtime.device.remote import cannot_read
    from orchestrator.runtime.device.service import Stopped
    stopped = Stopped(say("brd.what.build"))
    assert (str(stopped), german(stopped)) == ("The build was cancelled.", "Der Build wurde abgebrochen.")
    assert str(Stopped()) == "The step was cancelled."
    unread = cannot_read("m.gguf")
    assert "cannot read the model m.gguf: put it into" in unread
    assert "kann das Modell m.gguf nicht lesen" in in_language(unread, "de")


def test_a_board_without_an_answer_and_the_probe_are_german():
    from orchestrator.remote.text import one_line
    from orchestrator.runtime.probe_service import ProbeError
    assert one_line("") == "no output" and in_language(one_line(None), "de") == "keine Ausgabe"
    slow, failed = say("brd.probe.py_slow", seconds=5), say("brd.probe.no_file")
    both = ProbeError(say("brd.probe.both", first=slow, second=failed))
    assert str(both) == ("The Python probe did not finish within 5 s. The probe script ran but wrote no file.")
    assert german(both) == ("Die Python-Probe wurde nicht innerhalb von 5 s fertig. Das Probenskript ist gelaufen, hat "
                            "aber keine Datei geschrieben.")


def test_every_reason_of_the_pairing_has_its_sentence_in_both_languages():
    from orchestrator.remote import gate, key_tiers, openssh_switch
    told = {word: gate.reason_text(word) for word in gate.SETUP_REASONS}
    told.update({f"switch {word}": openssh_switch.switch_text(word) for word in openssh_switch.SWITCH_REASONS})
    told.update({f"tier {tier}": key_tiers.tier_text(tier) for tier in key_tiers.TIERS})
    told.update({f"choice {choice}": key_tiers.choice_text(choice) for choice in key_tiers.CHOICES})
    for word, text in told.items():
        shown = in_language(text, "de")
        assert not text.startswith("pair.") and shown != text and "{" not in text + shown, word
    assert gate.reason_text("a-newer-word") == "a-newer-word"
    assert set(openssh_switch.REMOVAL_NOTES) <= set(openssh_switch.SWITCH_REASONS)


def test_a_board_that_cannot_take_the_key_says_why_and_what_else_works_in_german():
    from orchestrator.remote import key_tiers
    from orchestrator.utils.ssh_trust import GateUnavailable
    facts = key_tiers.TierFacts(server="dropbear", sudo="nopass", family="debian", managers=("apt-get",))
    offer = key_tiers.TierOffer("no-sshd", facts, ("openssh", "password"), proposed="openssh")
    refused = GateUnavailable("no-sshd", offer)
    assert "(the board's SSH server is not OpenSSH (sshd)" in str(refused)
    assert "with its password: switch the board to OpenSSH" in str(refused)
    shown = german(refused)
    assert "der SSH-Server des Boards ist nicht OpenSSH" in shown and "weiter mit dem Passwort anmelden." in shown
    assert "(Vorschlag aus der Probe des Boards)" in shown and "board's" not in shown
    stopped = GateUnavailable("install", switch=True)
    assert "nothing on the board changed" not in str(stopped)
    assert german(stopped).startswith("Die Umstellung dieses Boards auf OpenSSH hielt an (die Paketverwaltung ")


def test_the_plan_of_the_switch_to_openssh_is_german_line_by_line():
    from orchestrator.remote import key_tiers, openssh_switch
    for family, manager in (("debian", "apt-get"), ("alpine", "apk")):
        plan = openssh_switch.plan(key_tiers.TierFacts(sudo="nopass", family=family, managers=(manager,)))
        assert plan.lines and all(in_language(line, "de") != line for line in plan.lines)
        assert "einmal mit sudo: " in in_language(plan.lines[0], "de")
    done = openssh_switch.removal_text(openssh_switch.DropbearRemoval(False, reason="sudo"))
    assert "sudo refused" in done and "sudo hat abgelehnt" in in_language(done, "de")


def test_the_windows_chooser_shows_the_switch_and_its_report_in_german(monkeypatch):
    pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from orchestrator.gui import key_tier_ask
    from orchestrator.utils import localization
    monkeypatch.setattr(localization, "_instance", SimpleNamespace(current_lang="de"))
    asked, told = [], []
    monkeypatch.setattr(key_tier_ask, "ask_from_worker", lambda token, title, text, stop=None: asked.append(text))
    chooser = key_tier_ask.GuiTierChooser(object(), tell=told.append)
    chooser.confirm("switch", [say("pair.plan.session"), say("pair.plan.dropbear")])
    chooser.tell([say("pair.old.kept", server=say("pair.server.dropbear"), port=22)])
    assert "Deine laufende Sitzung bleibt offen" in asked[0] and "Dropbear stays" not in asked[0]
    assert told == [ui_text("pair.old.kept", "de", server="Dropbear", port=22)] and "Rückfall" in told[0]


def test_a_pasted_key_a_wrong_code_and_a_failed_scan_say_why_in_german():
    from orchestrator.remote import pair_pake
    from orchestrator.remote.trust import HostKeyChanged, KeyTextError, parse_public_key
    from orchestrator.runtime.scan_steps import DeviceScanError
    with pytest.raises(KeyTextError) as caught:
        parse_public_key("")
    assert (str(caught.value), german(caught.value)) == ("No host key was pasted.",
                                                         "Es wurde kein Host-Schlüssel eingefügt.")
    with pytest.raises(pair_pake.PakeError) as code:
        pair_pake.normal_code("12")
    assert code.value.kind == "code" and german(code.value).startswith("Der Code sind die 8 Ziffern")
    lost = pair_pake.PakeError(say("pair.code.closed"), "network")
    assert "Das Board hat die Verbindung geschlossen" in lost.text("de") + german(lost)
    assert "hat sich GEÄNDERT" in german(HostKeyChanged("board", 22))
    scan = DeviceScanError(say("pair.scan.probe", host="board", error=say("pair.probe.timeout", seconds="30")), "probe")
    assert german(scan) == "Die Probe auf board schlug fehl: keine Antwort innerhalb von 30 s"


def test_every_reason_and_missing_piece_of_the_root_readiness_is_german():
    from orchestrator.runtime.bundle import readiness as rd
    told = {f"why {word}": rd.reason_text(word) for word in rd.REASONS}
    told.update({f"missing {piece}": rd.missing_text(piece) for piece in rd.MISSING_PIECES})
    for word, text in told.items():
        shown = in_language(text, "de")
        assert not text.startswith("harn.") and shown != text and "{" not in text + shown, word
    assert rd.reason_text("a-newer-word") == "the board gave no answer the framework knows"
    assert rd.FIXED_HELPER in rd.missing_text("helper-update") and rd.DROPIN in rd.missing_text("dropin")


def test_the_plan_and_the_result_of_the_root_readiness_are_german():
    from orchestrator.runtime.bundle import readiness as rd
    bare = rd.Readiness(sudo="no", rootway="none", su="yes", signers="none", account="ok", helper="absent", dropin="no",
                        family="debian", managers=("apt-get",))
    plan = rd.plan_lines(bare, version="1.0.0")
    assert "Install sudo with the board's package manager" in plan[0]
    assert plan and all(in_language(line, "de") != line for line in plan)
    done = rd.SetupDone(False, "sudoers", ("sudo", "helper"), ("helper",))
    assert done.text() == ("The board's root readiness could not be set up: visudo did not accept the sudo rule; it "
                           "was not moved in. Done before it stopped: sudo installed, llmcf-install at "
                           f"{rd.FIXED_HELPER} replaced.")
    assert in_language(done.text(), "de") == (
        "Die Root-Bereitschaft des Boards ließ sich nicht einrichten: visudo hat die sudo-Regel nicht angenommen; sie "
        f"wurde nicht abgelegt. Vor dem Abbruch erledigt: sudo installiert, llmcf-install unter {rd.FIXED_HELPER} "
        "ersetzt.")
    gone = rd.RemoveDone(True, removed=("dropin", "helper"))
    assert in_language(gone.text(), "de") == f"Entfernt: {rd.DROPIN}, {rd.FIXED_HELPER}."
    declined = in_language(rd.declined_text("voice", "board", bare), "de")
    assert declined.startswith("Nichts wurde eingerichtet.") and "das Board hat kein sudo" in declined


def test_a_refused_harness_and_its_archive_say_why_in_german(tmp_path):
    from orchestrator.runtime.bundle import harness as hz
    from orchestrator.utils import archives
    from orchestrator.utils.ext4_read import Ext4, Ext4Error
    with pytest.raises(hz.HarnessError) as wrong:
        hz.check_spec(hz.HarnessSpec(id="X", title="Demo", kind="folder", location=str(tmp_path), installer="i.sh"))
    assert german(wrong.value).startswith("id: 2 bis 40 Kleinbuchstaben")
    with pytest.raises(archives.UnsafeArchive) as outside:
        archives.relative("a/../../b")
    assert str(outside.value) == "Security: a path out of the folder in the archive: a/../../b"
    assert german(outside.value) == "Sicherheit: ein Pfad im Archiv, der aus dem Ordner hinausführt: a/../../b"
    assert german(archives.PasswordNeeded(wrong=True)) == "das Passwort stimmt nicht"
    image = tmp_path / "x.img"
    image.write_bytes(bytes(4096))
    with pytest.raises(Ext4Error) as empty:
        Ext4(image, 0, 4096)
    assert german(empty.value) == "dort ist kein Dateisystem ext2/3/4"


def test_the_head_of_a_harness_report_is_in_the_window_s_language():
    from orchestrator.runtime.bundle import harness_run as hr
    state = hr.RunState(bundle_id="voice", component="agent", harness="demo", run="r1", mode="dry",
                        tree_sha256="0" * 64, status="ended", exit_code=0)
    assert hr.report_lines(state, None) == [
        "Harness demo (dry) run r1 of bundle voice, component agent: ended, exit code 0"]
    assert hr.report_lines(state, None, "de") == [
        "Harness demo (dry), Lauf r1 von Bundle voice, Bestandteil agent: beendet, Exit-Code 0"]


def test_a_call_that_does_not_fit_on_the_disk_is_refused_in_german():
    from orchestrator.Core.disk_plan import DiskCheck, refusal
    gb = 1000 ** 3
    check = DiskCheck(["bundle store"], 8 * gb, int(1.5 * gb), 100 * gb, 2 * gb, 3 * gb, "disk", [], gb)
    refused = refusal([check], say("disk.for.bundle"))
    assert refused is not None and str(refused).startswith("Not enough disk space for the bundle: bundle store disk: ")
    shown = german(refused)
    assert shown.startswith("Nicht genug Speicherplatz für das Bundle: Festplatte (")
    assert "1,5 GB frei" in shown and "von anderen Aufrufen reserviert" in shown
    assert "Papierkorb" in shown and "llm-cli trash empty" in shown and "{" not in shown


def test_the_plan_of_a_board_bundle_is_german_line_by_line(tmp_path):
    import test_board_bundle as tbb
    plan = tbb._plan(tmp_path)
    english = plan.lines()
    shown = [in_language(line, "de") for line in english]
    assert all(isinstance(line, Said) for line in english)
    assert shown[0] == f"Bundle {plan.bundle_id} für Board {plan.device_id}"
    assert any(line.startswith("  Speicher: etwa ") for line in shown)
    assert any(line.startswith("  Prüfung Architektur: bestanden - auf dem Board läuft ") for line in shown)
    text = "\n".join(shown)
    assert "  check " not in text and "  note: " not in text and " needed" not in text and "{" not in text


def test_why_a_bundle_cannot_be_planned_or_built_is_german(tmp_path):
    import test_board_bundle as tbb

    from orchestrator.runtime.bundle import generator as gen
    from orchestrator.runtime.bundle import service
    from orchestrator.runtime.bundle.manifest import ManifestError, check_value
    plan = tbb._plan(tmp_path, gen.Selection(blocks=["llm-llama-server"]))
    assert plan.problems and all(isinstance(problem, Said) for problem in plan.problems)
    assert any("Wähle die Datei für model" in in_language(problem, "de") for problem in plan.problems)
    with pytest.raises(ManifestError) as wrong:
        check_value("port", "abc", name="port")
    assert german(wrong.value) == "port: port muss eine ganze Zahl sein, nicht 'abc'"
    with pytest.raises(gen.BundleError) as missing:
        service.device_profile(tmp_path, "0123456789abcdef")
    assert german(missing.value) == "Board 0123456789abcdef hat keine gespeicherte Probe; probe es zuerst"


def test_what_a_board_bundle_s_last_run_left_is_german():
    from orchestrator.runtime.bundle import service
    record = {"lines": [{"state": "failed", "step": "service", "what": "llm"},
                        {"state": "needs-root", "step": "clock", "what": "llm"}]}
    assert in_language(service.report_text(record), "de") == "fehlgeschlagen: llm service; braucht root: llm clock"
    gateway = service.gateway_text({"gateway": {"state": "not running", "tls": "yes", "pinned": True,
                                                "tokens_per_s": "1.5"}})
    assert str(gateway) == "gateway gateway: not running, TLS, pinned, 1.5 tokens/s"
    assert in_language(gateway, "de") == "Gateway gateway: läuft nicht, TLS, festgehalten, 1,5 Token/s"


def test_a_block_yml_that_is_wrong_says_so_in_german(tmp_path):
    from orchestrator.runtime.bundle import blocks as blk
    from orchestrator.runtime.bundle.propose import propose_task

    folder = blk.new_block(tmp_path, "detect-mine", kind="detect", title="Mine",
                           spec={**propose_task("object-detection").spec, "id": "detect-mine"}, guide="## Models\n")
    path = folder / blk.BLOCK_FILE
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("max_body_kb: 8192", "max_body_kb: 0"), encoding="utf-8")
    problems = blk.check_block_folder(folder)
    assert [in_language(p, "de") for p in problems] == [
        "block.yml: reach: Route /api/detect: max_body_kb ist eine ganze Zahl von 1 bis 204800"]
    assert problems == ["block.yml: reach: route /api/detect: max_body_kb is a whole number from 1 to 204800"]


def test_a_proposed_block_gives_its_reasons_in_german_and_keeps_its_files_in_english():
    from orchestrator.runtime.bundle.propose import propose_task

    draft = propose_task("object-detection")
    german = [in_language(line, "de") for line in draft.fact_lines() + draft.reason_lines()]
    assert "Aufgabe: object-detection" in german and "Warum:" in german and "Du entscheidest:" in german
    assert any(line.startswith("  kind: die Pipeline-Aufgabe des Modells ist object-detection") for line in german)
    assert all(hasattr(line, "key") for line in draft.fact_lines() + draft.reason_lines() if line)
    assert "Why the draft says what it says" in draft.guide_text() and "Aufgabe" not in draft.guide_text()
    assert "Aufgabe" not in draft.yaml_text()


def test_a_model_card_that_is_wrong_says_so_in_german():
    from orchestrator.runtime.bundle import model_card as mc

    with pytest.raises(mc.CardError) as refused:
        mc.parse(b'{"schema": "llmcf-model-card/1"}')
    assert in_language(said_of(refused.value), "de") == "die Modellkarte: model fehlt"
    assert str(refused.value) == "the model card: model is missing"


def test_a_probe_file_that_cannot_be_used_says_why_in_german(tmp_path):
    from orchestrator.runtime.profile import ProfileError, read_profile

    path = tmp_path / "probe.txt"

    def why(text):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ProfileError) as refused:
            read_profile(path)
        return german(refused.value), str(refused.value)

    assert why("PROBE_SCHEMA=2\nGPU_COUNT=x\n") == (
        "probe.txt: Zeile 2: GPU_COUNT: 'x' ist keine ganze Dezimalzahl",
        "probe.txt: line 2: GPU_COUNT: 'x' is not a decimal integer")
    assert why("PROBE_SCHEMA=2\nARCH=x86_64\nARCH=x86_64\n") == (
        "probe.txt: Zeile 3: ARCH kommt zweimal vor (zuerst in Zeile 2)",
        "probe.txt: line 3: ARCH appears twice (first in line 2)")
    missing, english = why("PROBE_SCHEMA=2\nARCH=x86_64\n")
    assert "OS: fehlt; " in missing and missing.endswith(" weitere)")
    assert "OS: missing; " in english and english.endswith(" more)")


def test_a_folder_that_is_refused_for_a_model_says_why_and_what_to_do_in_german(tmp_path, monkeypatch):
    from orchestrator.Core import artifact_output as out

    framework = SimpleNamespace(config=SimpleNamespace(get=lambda key, default=None: {
        "build_dir": str(tmp_path / "builds"), "output_dir": str(tmp_path / "out")}.get(key, default),
        user_state_dir=str(tmp_path / "state")), info=None)
    with pytest.raises(out.DestinationRefused) as refused:
        out.check_destination(framework, tmp_path / "builds" / "x")
    path = (tmp_path / "builds" / "x").resolve()
    assert german(refused.value) == (f"Dort wurde nicht gespeichert: {path} liegt im Build-Ordner des Frameworks, wo "
                                     "Builds darauf warten, gespeichert zu werden.")
    assert in_language(refused.value.next, "de").startswith("Wähle einen anderen Ordner (zum Beispiel")
    assert str(refused.value).startswith("Not saved there: ")

    build = tmp_path / "builds" / "t" / "m" / "q"
    build.mkdir(parents=True)
    (build / out.MANIFEST).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(out, "_device", lambda path, seen=iter(range(9)): next(seen))
    monkeypatch.setattr(out, "_disk_usage", lambda path: SimpleNamespace(total=1000, used=1000, free=0))
    (tmp_path / "out").mkdir()
    with pytest.raises(out.DestinationRefused) as full:
        out.save_artifact(framework, build, tmp_path / "out")
    text = german(full.value)
    assert text.startswith("Nicht gespeichert: Dort ist nicht genug Speicherplatz; das Modell braucht ") and \
        "needs" not in text and "free" not in text, text


def test_the_check_before_a_build_reads_in_the_windows_language(monkeypatch):
    from orchestrator.Core import consistency_manager as cm
    from orchestrator.Core.build_service import PreflightStopped

    sdk = SimpleNamespace(toolkit="RKLLM-Toolkit", version="1.3.1", driver_key="NPU_DRIVER_VERSION", driver_min="0.9.7",
                          driver_recommended="0.9.8", runtime_key=None)
    board = SimpleNamespace(get=lambda key: "0.8.8", warnings=[])
    result = cm.check(fmt="rkllm", board_name="rk3588", sdk=sdk, board_profile=board, use_gpu=True,
                      image=cm.GpuImage(True, "12.4", "Dockerfile.gpu"), lessons=[])
    lines = [in_language(line, "de") for line in result.lines()]
    assert lines[0] == "Pre-Flight-Prüfung: Der Build kann so nicht gelingen (1 Grund); nichts wurde gestartet."
    assert lines[1].startswith("Stoppt den Build (das Board): Der NPU-Treiber von rk3588 ist 0.8.8, und "
                               "RKLLM-Modelle brauchen mindestens 0.9.7:")
    assert lines[2].startswith("Verglichen: der NPU-Treiber 0.8.8 von rk3588 mit dem, was RKLLM braucht; frühere ")
    assert lines[3].startswith("Nicht geprüft: Die GPUs dieses Computers ließen sich nicht erkennen")
    stopped = PreflightStopped(result, for_ai=False)
    assert german(stopped) == lines[0] + " " + lines[1]
    assert in_language(stopped.next, "de").endswith("Das entscheidest nur du, für diesen einen Build.")
    # what goes into the build's record stays English
    assert result.notes(overridden=True)[0].startswith("Pre-flight check overridden by the person: the NPU driver")


def test_the_disk_and_memory_of_a_build_read_in_german(tmp_path):
    from orchestrator.Core import build_resources
    from orchestrator.Core.build_formats import format_refusal

    check = build_resources.check(size=0, cached=0, fmt="gguf", quantization="Q4_K_M", use_imatrix=False,
                                  cache_dir=tmp_path, output_dir=tmp_path, parameters=8_000_000_000,
                                  hardware=SimpleNamespace(ram_total=16 * 1000 ** 3), quantize_on="gpu",
                                  gguf=build_resources.GgufInput("Q8_0", "Q4_K_M", "quantize", True))
    lines = [in_language(line, "de") for line in check.lines()]
    assert lines[0] == "Festplatte: unbekannt (die Größe des Modells ist vor dem Build nicht bekannt)"
    assert lines[1] == ("Arbeitsspeicher dieses Computers für die Umwandlung: passt (etwa 2,9 GB nötig, 13,6 GB "
                        "nutzbar; Umwandlung und Quantisierung; 16,0 GB RAM laut Hardware-Probe; Parameterzahl "
                        "vom Hub; Schätzung)")
    assert lines[2].endswith("passt nicht (etwa 0 MB nötig, 0 MB nutzbar; dieses Format quantisiert auf der GPU; die "
                             "Hardware-Probe fand keine GPU mit eigenem Speicher; Schätzung)")
    assert lines[3].startswith("GGUF-Eingabe mit Q8_0: wird noch einmal zu Q4_K_M quantisiert.")
    assert in_language(format_refusal("rkllm", board="rk3566"), "de").endswith(
        "nicht für RK3566: Dort läuft ein LLM auf der CPU, baue also GGUF.")
    assert in_language(format_refusal("rkllm", host_arch="arm64"), "de").startswith(
        "RKLLM-Toolkit 1.3.1 gibt es nur mit Wheels für Linux x86_64, und dieser Build-Computer ist arm64:")


def test_the_question_about_a_modules_cmake_options_reads_in_german(tmp_path):
    from orchestrator.Core import module_flags

    (tmp_path / "modules").mkdir()
    (tmp_path / "modules" / "config_module.sh").write_text("CMAKE_OPTIONS='-DGGML_NATIVE=OFF --log-level=DEBUG'\n",
                                                           encoding="utf-8")
    question = module_flags.question_for("Mine", tmp_path, model="own/model", quantization="Q4_K_M", board="rk3588")
    assert question is not None
    text = question.text("de")
    assert "Das Modul Mine (Version unbekannt) setzt CMake-Optionen" in text
    assert "--log-level=DEBUG: ändert, wie viel CMake beim Konfigurieren ausgibt" in text
    assert "Empfehlung: Für own/model mit Q4_K_M für rk3588 sind die Standard-Flags" in text
    assert "You decide" in question.text() and "Du entscheidest" in text


def test_what_the_build_service_refuses_reads_in_german(tmp_path):
    from orchestrator.Core import recipe_optimization, tensor_types
    from orchestrator.Core.build_service import BuildService, BuildServiceError
    from orchestrator.schemas.targets import TargetCapabilities
    from orchestrator.utils.docker_engine import podman_refusal

    with pytest.raises(BuildServiceError) as model:
        BuildService._check_model_source("no/such/model")
    assert german(model.value) == ("„no/such/model“ ist weder ein vorhandenes lokales Modell noch eine "
                                   "Hugging-Face-Repo-ID (owner/name).")
    caps = TargetCapabilities.model_validate({
        "boards": {"rk3588": {"label": "RK3588"}, "rk3566": {"label": "RK3566"}}, "formats": {
            "gguf": {"label": "GGUF", "default_quantization": "Q4_K_M", "imatrix": True,
                     "quantizations": ["Q4_K_M", "IQ2_XS"],
                     "needs_imatrix": ["IQ2_XS"]}}})
    problems = [in_language(p, "de") for p in caps.check_request("gguf", "rk9999", "IQ2_XS")]
    assert problems == ["Das Board „rk9999“ ist unbekannt (bekannt: rk3588, rk3566).",
                        "IQ2_XS braucht eine Importance-Matrix: Schalte IMatrix ein."]
    with pytest.raises(tensor_types.TensorTypeError) as entry:
        tensor_types.normalize(["ffn_down=q99"])
    assert german(entry.value).startswith("„q99“ ist kein Tensor-Typ von llama-quantize; bekannt: ")
    with pytest.raises(recipe_optimization.RecipeFormatError) as later:
        recipe_optimization.check_format(99)
    assert "ist im Format 99 geschrieben, das braucht eine neuere Version des Frameworks" in german(later.value)
    refusal = in_language(podman_refusal("gpu", "podman"), "de")
    assert refusal.startswith("Unter Podman geht das nicht: ") and "sudo ./install.sh --engine=docker" in refusal
    recipe = SimpleNamespace(options=SimpleNamespace(optimization=None))
    assert in_language(recipe_optimization.describe(recipe, "speed", recipe_optimization.YOURS, "size"), "de") == \
        "speed (deine; das Rezept nennt keine, die des Board-Profils: size)"


def test_auto_tuning_and_an_interrupted_build_read_in_german(tmp_path):
    import json

    from orchestrator.Core import interrupted_build, tuning
    from orchestrator.utils.said import say

    plan = tuning.TuningPlan(
        candidates=[tuning.Candidate("Q6_K", False, "board", {"state": "tight"}, say("tune.tight"))],
        reference_reason=tuning.reference_type(8 * tuning.GIB, 8 * 1024)[1], disk_bytes=tuning.GIB * 3 // 2,
        model="org/model", board="bcm2712", target="ARM64", notes=[say("tune.size_unknown")])
    lines = [in_language(line, "de") for line in plan.lines()]
    assert lines[:4] == ["Kandidaten: Q6_K (knapp für den Speicher des Boards)",
                         "Referenz: ein Q8_0 aus dem F16, dessen 8,0 GB nicht in drei Viertel der 8,0 GB dieses "
                         "Computers passen",
                         "Auswertung: 16 Abschnitte zu 512 Tokens des festen Prüftexts (Englisch und Deutsch)"
                         .replace("16", str(plan.chunks)).replace("512", str(plan.ctx)),
                         "Festplatte auf einmal: etwa 1,5 GB"]
    rows = [{"label": "Q6_K", "quantization": "Q6_K", "status": "done", "kld": 0.0055, "kld_unc": 0.0001,
             "top1": 97.5, "bytes": 600 * 1024 * 1024, "estimate": {"state": "fits"}},
            {"label": "Q4_0", "quantization": "Q4_0", "status": "quantize_failed", "estimate": {}}]
    report = tuning.make_report(plan, {"type": "Q8_0"}, rows, build_id="b1", text_sha256="0" * 64)
    kept = tuning.load_report(tuning.write_report(tmp_path, report))   # as a window reads it from the file
    shown = [in_language(line, "de") for line in tuning.report_lines(tuning.with_speed(kept, []))]
    assert shown[0] == "Auto-Tuning von org/model für bcm2712"
    assert shown[1].startswith("Referenz: ein Q8_0 aus dem F16, dessen 8,0 GB ")
    assert shown[2] == ("  Q6_K: 600 MB, Speicher passt, KLD 0,0055 ± 0,0001 (gut), Top-1 97,5 %, Geschwindigkeit auf "
                        "dem Board nicht gemessen")
    assert shown[3] == "  Q4_0: ließ sich nicht quantisieren; Speicher unbekannt"
    assert shown[4] == ("Empfohlen: Q6_K: die niedrigste KLD (0,0055, gut) unter den gemessenen Typen, die infrage "
                        "kommen; er passt auf das Board; seine Geschwindigkeit auf dem Board ist noch nicht gemessen.")
    assert shown[-1].startswith("Hinweis: Die Größe des Modells ist vor dem Download nicht bekannt")
    assert not [key for key in ("said", "notes_said") if key in json.dumps(tuning.ai_facts(kept))]
    older = {**kept, "reference": {"reason": "the F16 model"}, "notes": ["a note"]}   # a report without the kept keys
    older.pop("notes_said")
    assert "Reference: the F16 model" in tuning.report_lines(older)[1] and tuning.report_lines(older)[-1] == \
        "Note: a note"

    build = interrupted_build.KeptBuild("b1", "ARM64", ["source", "convert"], tmp_path)
    assert in_language(build.done_text(), "de") == "2 fertigen Stufen (source, convert)"
    listed = interrupted_build.deletion_plan(build).items[0]   # a deletion list keeps its sentences
    assert in_language(listed.speaking_name, "de") == "der unterbrochene Build b1 des Targets ARM64"
    assert in_language(listed.what, "de") == ("was ein unterbrochener Build übrig ließ, mit 2 fertigen Stufen (source, "
                                              "convert) und ihren Zwischendateien")
    with pytest.raises(interrupted_build.InterruptedBuildError) as gone:
        interrupted_build.decide(None, tmp_path, "b_gone", "continue", "gui")
    assert german(gone.value) == "Kein unterbrochener Build b_gone ist aufgehoben."


def test_the_build_images_window_reads_in_german(tmp_path):
    """The offline plan with its sources, the preload's recipe and result, and the runtime layer's state."""
    pytest.importorskip("PySide6")
    from orchestrator.Core import build_image, build_preload, runtime_layer
    from orchestrator.gui.build_image_window import plan_text

    text = ("FROM debian:bookworm-slim\nARG APT_MIRROR\nRUN apt-get update && apt-get install -y git\n"
            "RUN npm install left-pad\n")
    plan = build_image.offline_plan(text, {}, None)
    shown = plan_text(plan, "de").splitlines()
    assert shown[1] == ("- Basis-Image debian:bookworm-slim: NICHT lokal - Docker ist nicht verfügbar, deshalb "
                        "lässt es "
                        "sich nicht prüfen")
    assert shown[2] == ("- apt-Pakete: NICHT lokal - trag einen Spiegel oder Cache in deinem eigenen Netz ein "
                        "(Einstellung build_apt_mirror oder build_apt_proxy) oder importiere das ganze "
                        "Build-Container-Image")
    assert shown[3].startswith("- Pakete über npm: NICHT lokal - ein Offline-Build holt Pakete nur über apt- ")
    assert "apt packages: NOT local - set a mirror or cache in your own network" in plan.lines()[1]
    stop = in_language(build_image.stop_text("RK3588", plan), "de")
    assert "und 3 tun es nicht: (1) Basis-Image debian:bookworm-slim: Docker ist nicht" in stop
    assert "Seine Basis-Images: debian:bookworm-slim." in stop

    data = {"images": ["debian:bookworm-slim"], "llama_cpp_bundle": False, "pip": None, "downloads": [],
            "source_images": [], "apt": {"stages": [{"packages": ["git"]}], "distribution": "debian",
                                         "release": "bookworm", "arch": "amd64"}, "platform": "linux/amd64"}
    assert in_language(build_preload.describe(data), "de") == (
        "die Basis-Images debian:bookworm-slim; die Distributions-Pakete des Build-Images mit ihren Abhängigkeiten "
        "(git; für debian bookworm auf amd64, gegen die signierten Paketlisten geprüft) (für linux/amd64)")
    with pytest.raises(build_preload.PreloadProblem) as gone:
        build_preload.take(tmp_path, "RK3588", tmp_path / "none.tar", client=None)
    assert german(gone.value) == "Das Preload-Archiv gibt es nicht."
    assert in_language(gone.value.next, "de").startswith("Gib den Pfad des Archivs an")
    taken = build_preload.Taken("RK3588", "a" * 64, ["debian:bookworm-slim"], True, 0, [], 0, False, [])
    assert [in_language(line, "de") for line in taken.lines()][1:] == [
        "geladene Basis-Images: debian:bookworm-slim", "llama.cpp beim gepinnten Commit im Quellbestand"]

    changed = runtime_layer.LayerCheck("changed", ["runner.sh", "strange"])
    assert in_language(changed.text, "de") == (
        "Die Laufzeit-Schicht des Frameworks wurde verändert (runner.sh, 1 weitere Datei); Builds werden abgelehnt, "
        "bis sie aus der mitgelieferten Kopie wiederhergestellt ist.")
    assert in_language(runtime_layer.end_text(True), "de").startswith("End-Ordner geschützt: ")


def test_the_files_a_person_brings_or_shares_are_refused_in_german(tmp_path):
    """Vendor files, model archives and the folders an AI may use."""
    from orchestrator.Core import model_archive, vendor_files
    from orchestrator.tools.local_files import FolderStore, LocalFileError

    folder = tmp_path / "RK3588"
    folder.mkdir()
    with pytest.raises(vendor_files.VendorProblem) as unknown:
        vendor_files.find(folder, "sdk.run")
    assert german(unknown.value) == "RK3588 nennt keine Hersteller-Datei 'sdk.run' (genannt sind: keine)."
    with pytest.raises(PermissionError) as person:
        vendor_files.add_file(tmp_path, folder, "sdk.run", tmp_path / "sdk.run", actor="mcp:x")
    assert german(person.value).startswith("Nur die Person gibt eine Hersteller-Datei an, im Fenster oder")

    with pytest.raises(model_archive.ArchiveError) as gone:
        model_archive.prepare_take(None, tmp_path / "none.llmcf-model")
    assert german(gone.value).endswith("none.llmcf-model lässt sich nicht lesen.")
    broken = tmp_path / "broken.llmcf-model"
    broken.write_bytes(b"no zip")
    with pytest.raises(model_archive.ArchiveError) as no_zip:
        model_archive.prepare_take(None, broken)
    assert german(no_zip.value).startswith("Kein Modell-Archiv (Zip-Datei): ")

    store = FolderStore(tmp_path / "state")
    (tmp_path / "state").mkdir()
    with pytest.raises(LocalFileError) as state:
        store.check_new(tmp_path / "state" / "..")
    assert german(state.value) == ("Dieser Ordner enthält den Ordner, den das Framework für dich führt; füg einen "
                                   "Unterordner hinzu.")
    (tmp_path / "state" / "inner").mkdir()
    with pytest.raises(LocalFileError) as own:
        store.check_new(tmp_path / "state" / "inner")
    assert german(own.value).endswith("inner lässt sich nicht freigeben: er gehört dem Framework selbst "
                                      "(Berechtigungen, Audit-Log, Zugangsdaten).")


def test_the_deletion_lists_and_the_trash_read_in_german(tmp_path):
    """What a list says each thing is, why a deletion did not happen, and the same name in the trash later."""
    from orchestrator.Core.deletion import accept, plan_of, require_same
    from orchestrator.Core.module_delete import ModuleDeleteError, module_folder
    from orchestrator.Core.trash import KINDS, Trash, describe
    from orchestrator.tools.spec import DeletionItem
    from orchestrator.utils.localization import ui_text

    folder = tmp_path / "downloads" / "models--o--m"
    folder.mkdir(parents=True)
    item = DeletionItem(kind="model_file", speaking_name=say("listed.old_download", repo="o/m"),
                        full_path=str(folder), file_name=folder.name, size_bytes=0,
                        what=say("listed.old_download.what", repo="o/m", folder="hf/o--m", count=2))
    assert item.speaking_name == "o/m (old download cache)"
    assert in_language(item.speaking_name, "de") == "o/m (alter Download-Speicher)"
    assert in_language(item.what, "de").startswith("die Kopie von o/m im Download-Speicher früherer Versionen (2 Da")

    plan = plan_of([item], ("trash", "permanent"))
    assert plan is not None
    accepted = accept(plan, "gui")
    with pytest.raises(RuntimeError) as changed:
        require_same(accepted, None, say("listed.list.old_downloads"))
    assert "(die Liste der alten Downloads)" in german(changed.value)

    state = tmp_path / "state"
    state.mkdir()
    Trash(state).move("model_file", folder, tmp_path, "models", item.speaking_name, accepted)
    entry = Trash(state).entries()[0]   # read again from its file: the name keeps its sentence there too
    assert entry.label == "o/m (old download cache)" and entry.ai_view()["label"] == entry.label
    assert in_language(describe(entry)["name"], "de") == "o/m (alter Download-Speicher)"
    assert in_language(describe(entry)["what"], "de") == "Modell-Datei"
    emptying = Trash(state).plan()
    assert emptying is not None
    listed = emptying.items[0]
    assert "aus models:downloads/models--o--m in den Papierkorb verschoben" in in_language(listed.what, "de")
    for kind in KINDS:
        assert ui_text(f"listed.kind.{kind}", "de") != f"listed.kind.{kind}", kind

    with pytest.raises(ModuleDeleteError) as unknown:
        module_folder([tmp_path], tmp_path, "nichts")
    assert german(unknown.value) == ("„nichts“ ist hier kein Modul (die Liste der Targets zeigt, welche es gibt).")


def test_a_community_pack_reads_in_german(tmp_path):
    """What a pack file is refused for, what installing it means, and what stops an export."""
    from orchestrator.Core.community_manager import (PackReviewNeeded, PreparedInstall, Provenance, TrustLevel,
                                                     changed_text)
    from orchestrator.Core.community_pack import PackError, build_manifest, read_pack, write_pack
    from orchestrator.rag import licences
    from orchestrator.rag.licence_texts import required
    from orchestrator.security import export_review
    from orchestrator.utils.said import unpack

    folder = tmp_path / "pack"
    folder.mkdir()
    (folder / "knowledge.json").write_text("[]", encoding="utf-8")
    manifest = build_manifest(folder, kind="knowledge", id="rk-notes", version="1.0.0", author="alice",
                              license="NOASSERTION", topic="rk3588")
    data = write_pack(folder, manifest)
    with pytest.raises(PackError) as unsigned:
        read_pack(data, tmp_path / "out", keys=[])
    assert german(unsigned.value) == "Das Pack ist nicht signiert."
    with pytest.raises(PackError) as broken:
        read_pack(b"no zip", tmp_path / "other")
    assert german(broken.value).startswith("Kein Pack (ZIP-Datei): ")

    prov = Provenance(kind="knowledge", id="rk-notes", version="1.0.0", trust="local", source="rk-notes.zip",
                      pack_sha256="0" * 64, content_sha256="0" * 64, author="alice", installed_at="now")
    prepared = PreparedInstall(manifest, TrustLevel.LOCAL, tmp_path, tmp_path / "rk3588" / "rk-notes", prov,
                               [say("packs.author.none")], topic="rk3588")
    shown = [in_language(line, "de") for line in prepared.lines()]
    assert shown[:2] == ["knowledge rk-notes 1.0.0 von alice (Lizenz NOASSERTION)", "Vertrauen: lokal"]
    assert shown[2].startswith("WARNUNG: Dieses Pack steht nicht im signierten Community-Index.")
    assert "Thema: rk3588" in shown and shown[-1] == "Hinweis: von seinem Autor nicht signiert"
    assert prepared.summary().startswith("knowledge rk-notes 1.0.0 by alice"), "the command line and an AI: English"
    assert "seine Seiten nicht importiert" in in_language(changed_text(prov), "de")

    found = export_review.to_review("SDK_DIR=/mnt/nas/corp/sdk\n")
    stopped = PackReviewNeeded([("modules/build.sh", f) for f in found])
    assert german(stopped).startswith("Der Export hielt an: An 1 Stelle(n)")
    assert "\n- modules/build.sh:1: ein Pfad auf einem Netzlaufwerk oder externen Datenträger: " in german(stopped)
    assert "corp" not in german(stopped) and "corp" in in_language(stopped.places()[0], "de")

    plan = licences.share_plan({"licence": "MIT"})
    assert in_language(unpack(json.loads(json.dumps(pack(plan.reason)))), "de") == in_language(plan.reason, "de")
    assert in_language(plan.reason, "de").startswith("die Lizenz MIT erlaubt die Weitergabe des Textes")
    assert in_language(required("MIT"), "de").startswith("MIT verlangt, dass der Copyright-Vermerk")


def test_agents_github_and_permissions_read_in_german(tmp_path):
    """A coding agent, GitHub's pull requests, the MCP tokens and the tool permissions with their reasons."""
    from orchestrator.Core.acp_hosts import AgentError, AgentStore, clean_env
    from orchestrator.Core.github_pull_request import (PullRequestRefused, Stance, check_branch, commit_message,
                                                       plan_diff)
    from orchestrator.Core.github_upstream import Answer, GitHubReader
    from orchestrator.tools.mcp_tokens import TokenStore, TokenStoreError
    from orchestrator.tools.policy import Decision, PolicyStore, ToolPolicy
    from orchestrator.tools.signing import SignatureError, verify
    from orchestrator.tools.policy import ToolTier
    from orchestrator.tools.tool_sets import ToolSetError, make_set

    with pytest.raises(AgentError) as unknown:
        AgentStore(tmp_path).get("nichts")
    assert german(unknown.value) == "Es gibt keinen Agenten namens „nichts“. Füge ihn zuerst hinzu."
    with pytest.raises(AgentError) as variable:
        clean_env({"PATH": "/tmp"})
    assert german(variable.value) == "Der Agent darf die Variable „PATH“ nicht setzen."

    refused = Stance("ggml-org/llama.cpp", "refused", "CONTRIBUTING.md").text()
    assert refused == "ggml-org/llama.cpp does not accept pull requests written predominantly by AI (CONTRIBUTING.md)."
    assert in_language(refused, "de") == ("ggml-org/llama.cpp nimmt keine Pull Requests an, die überwiegend von KI "
                                          "geschrieben sind (CONTRIBUTING.md).")
    with pytest.raises(PullRequestRefused) as empty:
        commit_message("", "")
    assert str(empty.value) == "The commit message is empty."
    assert german(empty.value) == "Dieses Feld ist leer: Commit-Nachricht."
    with pytest.raises(PullRequestRefused) as branch:
        check_branch("a b")
    assert german(branch.value).startswith("„a b“ ist kein Branch-Name")
    with pytest.raises(PullRequestRefused) as cut:
        plan_diff("--- a/x\n+++ b/x\n@@ -1,3 +1,3 @@\n a\nend\n")
    assert german(cut.value) == "Der Diff ist nicht lesbar: der Hunk in Zeile 1 von x ist abgeschnitten."
    answer = Answer(404, {}, b'{"message": "Not Found"}')
    assert in_language(GitHubReader._refusal(answer), "de") == ("es existiert nicht oder ist nicht lesbar (HTTP 404): "
                                                                "Not Found")

    with pytest.raises(TokenStoreError) as name:
        TokenStore.check_name("A B")
    assert german(name.value).startswith("„A B“ ist kein gültiger Token-Name")
    with pytest.raises(SignatureError) as unsigned:
        verify("mcp_tokens", {"version": 1}, None)
    assert german(unsigned.value).startswith("sie trägt keine Signatur")
    with pytest.raises(ToolSetError) as tools:
        make_set("mein-satz", {"tools": ["no_such_tool"]})
    assert german(tools.value) == ("Der Werkzeugsatz „mein-satz“ nennt Werkzeuge, die das Framework nicht hat: "
                                   "no_such_tool.")

    (tmp_path / "tool_policy.json").write_text("[]", encoding="utf-8")
    store = PolicyStore(tmp_path)
    store.load()
    assert "ist beschädigt (not a JSON object); alle Werkzeuge sind verboten" in in_language(store.problem, "de")
    tool = SimpleNamespace(name="deploy_x", tier=ToolTier.EXTERNAL, max_decision=Decision.ASK)
    policy = ToolPolicy(configured=True, tiers={**ToolPolicy().tiers, ToolTier.READ: Decision.ALLOW})
    decision, why = policy.explain_tool(tool, caller="ditto")
    assert "tier" in why and in_language(why, "de").startswith(("deine Einstellung für die Stufe", "neues Werkzeug:"))
