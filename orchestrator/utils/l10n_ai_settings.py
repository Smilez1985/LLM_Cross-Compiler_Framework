#!/usr/bin/env python3
"""
Why a change of the AI settings is refused, in English and German: the sentences of orchestrator/llm/settings_change.py
(utils/said.py: the command line, the log and JSON are English, a window shows its own language). What only an AI is
told (the direction rule, the settings only the person changes) stays English there.
"""

TEXTS = {
    "en": {
        "aiset.title.fallback": "Invalid Fallback Chain",
        "aiset.title.offline": "Offline Mode",
        "aiset.title.key_missing": "Missing API Key",
        "aiset.title.key_rejected": "Unsuitable API Key",
        "aiset.title.workspace": "Invalid Workspace ID",
        "aiset.title.url_missing": "Missing Base URL",
        "aiset.title.url_invalid": "Invalid Base URL",
        "aiset.title.model_missing": "Missing Model",
        "aiset.title.cache": "Prompt cache",
        "aiset.title.error": "Error",
        "aiset.fallback_unknown": "Unknown provider in the fallback chain: {unknown}.\nKnown providers: {known}.",
        "aiset.fallback_removed": "{text}\n\n{removed}",
        "aiset.offline_cloud": (
            "{provider} is a cloud provider. In offline mode choose a local provider (Ollama, the managed local "
            "model, or a custom server on your network)."),
        "aiset.offline_address": (
            "The server address of {provider} ({host}) is not on this computer or your local network: {why}. In "
            "offline mode choose a local provider (Ollama, the managed local model, or a custom server on your "
            "network)."),
        "aiset.offline_address_count": (
            "The server address of {provider} ({host}) is not on this computer or your local network: {why}. In "
            "offline mode choose a local provider (Ollama, the managed local model, or a custom server on your "
            "network), or count the address as local in the settings (only you can)."),
        "aiset.key_missing": "Please provide an API key for this provider.",
        "aiset.url_missing": "A custom endpoint requires a Base URL.",
        "aiset.url_scheme": "The Base URL must start with http:// or https://.",
        "aiset.url_plain": (
            "The server address must be a plain http:// or https:// URL with a host (no user name or password in "
            "it)."),
        "aiset.model_missing": "Please select or enter a model.",
        "aiset.cache_kinds": "{setting} is auto, {kinds}, not '{value}'.",
        "aiset.cache_mib": "{setting} is auto or a whole number of MiB (0 or more), not '{value}'.",
        "aiset.cache_minutes": "{setting} is auto or a whole number of minutes (0 or more), not '{value}'.",
        "aiset.cache_hard": (
            "{setting} = {value} is above this computer's hard limit of {limit}: the memory is not there next to the "
            "model. Choose at most that, or auto."),
        "aiset.cache_soft_warning": (
            "{setting} = {value} is above this computer's soft cap of {limit}: the server then holds more memory than "
            "this computer has to spare, and other programs may get slow."),
        "aiset.cache_never_unload": "never unloading the model",
        "aiset.key_not_stored": "Failed to store the API key: {reason}",
        "aiset.key_vault": "Failed to store the API key in the encrypted credential vault.",
        "aiset.claude_code_removed": (
            "The Claude Code connection was removed: Anthropic does not allow other apps to use Claude subscription "
            "limits without approval. Choose one of these instead: (1) a Claude API key (Max and Team plans include "
            "monthly API credits for a linked Console organization), (2) Claude on Bedrock, Vertex or Foundry, (3) "
            "use the framework from Claude Code itself: `{command}`."),
        "aiset.offline_provider":
            "Offline mode is on: {provider} is a cloud provider. Choose a local model.",
        "aiset.server_address": "the server address of {provider}",
    },
    "de": {
        "aiset.title.fallback": "Ungültige Ersatzkette",
        "aiset.title.offline": "Offline-Modus",
        "aiset.title.key_missing": "API-Schlüssel fehlt",
        "aiset.title.key_rejected": "Unpassender API-Schlüssel",
        "aiset.title.workspace": "Ungültige Workspace-ID",
        "aiset.title.url_missing": "Server-Adresse fehlt",
        "aiset.title.url_invalid": "Ungültige Server-Adresse",
        "aiset.title.model_missing": "Modell fehlt",
        "aiset.title.cache": "Prompt-Cache",
        "aiset.title.error": "Fehler",
        "aiset.fallback_unknown": "Unbekannter Anbieter in der Ersatzkette: {unknown}.\nBekannte Anbieter: {known}.",
        "aiset.fallback_removed": "{text}\n\n{removed}",
        "aiset.offline_cloud": (
            "{provider} ist ein Cloud-Anbieter. Im Offline-Modus kommt nur ein lokaler Anbieter in Frage (Ollama, "
            "das verwaltete lokale Modell oder ein eigener Server im eigenen Netzwerk)."),
        "aiset.offline_address": (
            "Die Server-Adresse von {provider} ({host}) liegt weder auf diesem Computer noch im lokalen Netzwerk: "
            "{why}. Im Offline-Modus kommt nur ein lokaler Anbieter in Frage (Ollama, das verwaltete lokale Modell "
            "oder ein eigener Server im eigenen Netzwerk)."),
        "aiset.offline_address_count": (
            "Die Server-Adresse von {provider} ({host}) liegt weder auf diesem Computer noch im lokalen Netzwerk: "
            "{why}. Im Offline-Modus kommt nur ein lokaler Anbieter in Frage (Ollama, das verwaltete lokale Modell "
            "oder ein eigener Server im eigenen Netzwerk), oder die Adresse zählt in den Einstellungen als lokal "
            "(das kannst nur du festlegen)."),
        "aiset.key_missing": "Für diesen Anbieter wird ein API-Schlüssel gebraucht.",
        "aiset.url_missing": "Ein eigener Endpunkt braucht eine Server-Adresse.",
        "aiset.url_scheme": "Die Server-Adresse muss mit http:// oder https:// beginnen.",
        "aiset.url_plain": (
            "Die Server-Adresse muss eine einfache http://- oder https://-Adresse mit einem Host sein (ohne "
            "Benutzername und Passwort darin)."),
        "aiset.model_missing": "Bitte ein Modell wählen oder eingeben.",
        "aiset.cache_kinds": "{setting} ist auto, {kinds}, nicht „{value}“.",
        "aiset.cache_mib": "{setting} ist auto oder eine ganze Zahl in MiB (ab 0), nicht „{value}“.",
        "aiset.cache_minutes": "{setting} ist auto oder eine ganze Zahl in Minuten (ab 0), nicht „{value}“.",
        "aiset.cache_hard": (
            "{setting} = {value} liegt über der festen Grenze dieses Computers von {limit}: Neben dem Modell ist so "
            "viel Speicher nicht da. Möglich ist höchstens dieser Wert oder auto."),
        "aiset.cache_soft_warning": (
            "{setting} = {value} liegt über der weichen Grenze dieses Computers von {limit}: Der Server belegt dann "
            "mehr Speicher, als dieser Computer übrig hat, und andere Programme können langsam werden."),
        "aiset.cache_never_unload": "das Modell nie entladen",
        "aiset.key_not_stored": "Der API-Schlüssel wurde nicht gespeichert: {reason}",
        "aiset.key_vault": "Der API-Schlüssel ließ sich nicht im verschlüsselten Tresor speichern.",
        "aiset.claude_code_removed": (
            "Die Anbindung an Claude Code wurde entfernt: Anthropic erlaubt anderen Programmen nicht, die Kontingente "
            "eines Claude-Abos ohne Genehmigung zu nutzen. Stattdessen geht: (1) ein Claude-API-Schlüssel (die Pläne "
            "Max und Team enthalten monatliches API-Guthaben für eine verknüpfte Console-Organisation), (2) Claude "
            "über Bedrock, Vertex oder Foundry, (3) das Framework aus Claude Code selbst nutzen: `{command}`."),
        "aiset.offline_provider":
            "Der Offline-Modus ist an: {provider} ist ein Cloud-Anbieter. Bitte ein lokales Modell wählen.",
        "aiset.server_address": "die Server-Adresse von {provider}",
    },
}

# The "Sie" form of every German text above that addresses the person.
FORMAL = {
    "de": {
        "aiset.offline_address_count": (
            "Die Server-Adresse von {provider} ({host}) liegt weder auf diesem Computer noch im lokalen Netzwerk: "
            "{why}. Im Offline-Modus kommt nur ein lokaler Anbieter in Frage (Ollama, das verwaltete lokale Modell "
            "oder ein eigener Server im eigenen Netzwerk), oder die Adresse zählt in den Einstellungen als lokal "
            "(das können nur Sie festlegen)."),
    },
}

__all__ = ["FORMAL", "TEXTS"]
