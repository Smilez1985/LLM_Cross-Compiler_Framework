#!/usr/bin/env python3
"""What goes wrong at a sign-in, at a request to an AI provider, in an answer of Ditto or in the AI settings: a window
says it in its own language, the command line, the log and JSON say it in English (utils/said.py)."""

import json
from types import SimpleNamespace
from typing import Any

import pytest

from orchestrator.Core import vault_key
from orchestrator.Core.ditto_manager import CODE_HINTS, DittoError, describe_llm_error
from orchestrator.Core.secrets_manager import SecretsManager
from orchestrator.llm import AuthFailed, BadRequest, LLMError, NotConfigured, RateLimited
from orchestrator.llm.auth.errors import ERRORS, auth_error, storage_error
from orchestrator.llm.auth.validate import ValidationResult
from orchestrator.llm.catalog import load_catalog
from orchestrator.llm.errors import map_anthropic_error, status_error
from orchestrator.llm.settings_change import AISettingsChange
from orchestrator.utils.localization import placeholders, text_tables
from orchestrator.utils.said import Said, catalog_said, in_language, redacted, said_of, say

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
