#!/usr/bin/env python3
"""What goes wrong at a sign-in, at a request to an AI provider or in an answer of Ditto: a window says it in its own
language, the command line, the log and JSON say it in English (utils/said.py, utils/l10n_llm_errors.py)."""

import json
from types import SimpleNamespace

import pytest

from orchestrator.Core.ditto_manager import CODE_HINTS, DittoError, describe_llm_error
from orchestrator.llm import AuthFailed, BadRequest, LLMError, NotConfigured, RateLimited
from orchestrator.llm.auth.errors import ERRORS, auth_error
from orchestrator.llm.auth.validate import ValidationResult
from orchestrator.llm.errors import map_anthropic_error, status_error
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
