#!/usr/bin/env python3
"""The core's single sentences (the web search, the doorbell, settings, packages, benchmarks, a board's root window)
speak the language of the window (DESIGN, decision round 170); as plain text they stay English."""

import errno

import pytest

from orchestrator.Core import (board_passwords, deployment_manager, doorbell, modules_env, private_pages, runtime_layer,
                               searxng_engine, web_search)
from orchestrator.llm import cloud_cache
from orchestrator.remote import reasons, ssh_config
from orchestrator.runtime.bench import BenchStopped
from orchestrator.runtime.device import board_move
from orchestrator.utils import image_registry, l10n_core
from orchestrator.utils.localization import placeholders
from orchestrator.utils.said import Said, in_language, said_of


def german(value) -> str:
    text = said_of(value) if isinstance(value, BaseException) else value
    assert isinstance(text, Said), f"no key: {text!r}"
    return in_language(text, "de")


def refused(call, *args, **kwargs) -> BaseException:
    with pytest.raises(Exception) as error:
        call(*args, **kwargs)
    return error.value


def test_both_languages_take_the_same_values():
    english, translated = l10n_core.TEXTS["en"], l10n_core.TEXTS["de"]
    assert set(english) == set(translated)
    assert [key for key in english if set(placeholders(english[key])) != set(placeholders(translated[key]))] == []


def test_the_web_search_says_its_refusals_in_german():
    assert german(web_search.OFF).startswith("Die Websuche ist aus")
    assert german(web_search._http_problem(429)).startswith("das Anfragelimit des Anbieters")
    assert german(web_search._http_problem(500)) == "der Dienst hat mit HTTP 500 geantwortet"
    assert str(web_search._http_problem(500)) == "the service answered with HTTP 500"


def test_the_way_of_the_search_engine_is_named(tmp_path):
    error = refused(searxng_engine.setup, "cloud", tmp_path, {})
    assert german(error) == "Der Weg ist own oder container, nicht „cloud“."
    assert str(error) == "The way is own or container, not 'cloud'."


@pytest.mark.parametrize("url, start", [
    ("http://broker.example", "Die Adresse des MQTT-Brokers muss mqtt://host:port"),
    ("mqtt://broker.example/path", "Die Adresse des MQTT-Brokers enthält nur Schema, Host und Port"),
    ("mqtt://broker.example:port", "Die Adresse des MQTT-Brokers ist keine gültige URL")])
def test_the_doorbell_says_what_is_wrong_with_its_address(url, start):
    assert german(refused(doorbell.broker_of, {"mqtt_broker_url": url})).startswith(start)


def test_a_setting_keeps_its_name_inside_a_german_sentence():
    assert german(refused(cloud_cache.set_cache_settings, {}, ttl="2h")).startswith(f"{cloud_cache.TTL_SETTING} ist 5m")
    assert german(refused(modules_env.check, "LOCAL_SDK", "two\nlines")).startswith("Der Wert von LOCAL_SDK enthält")


def test_a_saved_page_is_refused_in_german(tmp_path):
    assert german(refused(private_pages.read_saved_page, tmp_path)) == "Das ist ein Ordner, keine Datei."
    assert german(refused(private_pages.read_saved_page, tmp_path / "gone.pdf")) == "Diese Datei gibt es nicht."
    assert private_pages.refused_hint([]) == ""
    assert "im Fenster Wissensquellen" in german(private_pages.refused_hint(["https://example.org/"]))


def test_an_image_without_a_digest_cannot_be_packaged():
    problem = deployment_manager.image_problem("docker.io/acme/server:latest", None)
    assert german(problem).startswith("Das Image docker.io/acme/server:latest ist weder mit seinem Digest festgelegt")


def test_the_runtime_layer_puts_whole_german_sentences_together():
    text = german(runtime_layer.OFFLINE_REFUSAL)
    assert text.startswith("Der Build wird abgelehnt: Der Offline-Modus ist an")
    assert "Drei Wege: " in text and "Ganz ohne Netz bringt das Preload" in text and "The " not in text


def test_a_benchmark_and_an_image_lookup_say_why():
    assert german(BenchStopped()) == "Der Benchmark wurde angehalten."
    offline = refused(image_registry.inspect_image, "docker.io/library/debian:trixie", offline=True)
    assert "der Tag „trixie“ von" in german(offline)
    assert german(image_registry.RegistryClient._login_needed().next).startswith("Melde dich mit „docker login“")


@pytest.mark.parametrize("word", [*board_passwords.REASONS, "something else"])
def test_every_reason_of_a_closed_root_window_is_german(word):
    error = board_passwords.RootWindowClosed(word)
    assert german(error) != str(error) and error.reason == word


def test_data_that_cannot_move_to_a_new_device_id_is_named(tmp_path, monkeypatch):
    move = board_move.BoardDataMove(tmp_path, "a" * 16, "b" * 16)

    def full(self):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(board_move._Item, "stage", full, raising=False)
    monkeypatch.setattr(move, "items", [board_move._Item.__new__(board_move._Item)])
    monkeypatch.setattr(board_move._Item, "kind", "password", raising=False)
    monkeypatch.setattr(move, "_undo", lambda items: None)
    text = german(refused(move.stage))
    assert text.startswith(f"Ließ sich nicht zur neuen Geräte-ID {'b' * 16} kopieren (OSError): ")
    assert text.endswith("; es wurde nichts geändert.") and "password of" not in text


def test_a_hand_edit_of_the_ssh_settings_is_explained_in_german(tmp_path):
    path = ssh_config.ensure(tmp_path)
    path.write_text(ssh_config.HEADER + "Host board.example\n    IdentityFile ~/.ssh/other_key\n", encoding="utf-8")
    never = refused(ssh_config.prepare, tmp_path)
    assert "eine Zeile, die es nie benutzt. Zeile " in reasons_german(never)
    path.write_text(ssh_config.HEADER + "Host board.example\n    ProxyJump jump.example\n", encoding="utf-8")
    asked = reasons_german(refused(ssh_config.prepare, tmp_path))
    assert "eine Zeile für board.example, der du nicht zugestimmt hast" in asked and "Jump-Host" in asked
    path.write_text("ProxyJump jump.example\n", encoding="utf-8")
    assert "vor dem ersten Host-Block" in reasons_german(refused(ssh_config.prepare, tmp_path))


def reasons_german(error: BaseException) -> str:
    """The error as a window shows it: an OSError that names the framework's own file is a local problem."""
    assert reasons.is_local(error)
    return german(reasons.local_detail(error))
