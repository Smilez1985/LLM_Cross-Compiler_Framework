#!/usr/bin/env python3
"""
What a standing approval covers and the warning before it, in English and German: the sentences of tools/grants.py and
of the tools' GrantRules (utils/said.py: the command line, the audit log and an AI read English, a window shows its own
language).
"""

TEXTS = {
    "en": {
        "grant.covers.pack":
            "{kind} packs from the signed index with trust {trust}, verified with the index key {signing}",
        "grant.covers.build":
            "builds for {target} of {model} {source} (safetensors or GGUF, ungated, permissive licence)",
        "grant.model.this": "the model {name}",
        "grant.model.any": "any model",
        "grant.source.hf_limit": "from Hugging Face up to {gb} GB",
        "grant.source.hf_any": "from Hugging Face of any size",
        "grant.source.local": "from a local file",
        "grant.covers.download": (
            "single-file downloads from {repo} {size} (GGUF, safetensors or small text files; ungated, permissive "
            "licence)"),
        "grant.repo.this": "the repository {name}",
        "grant.repo.any": "any repository",
        "grant.size.limit": "up to {gb} GB",
        "grant.size.any": "of any size",
        "grant.covers.tool": "every call of {tool}",
        "grant.warn.shared": (
            "Every local stdio client (they all share one set of permissions) may then {may} whenever it decides "
            "to, without asking you. You will see a notice and an audit entry for each use. You can revoke this in "
            "Tool Permissions at any time."),
        "grant.warn.shared_client": (
            "Every local stdio client (they all share one set of permissions; this request came from {client}, as "
            "it reports itself) may then {may} whenever it decides to, without asking you. You will see a notice "
            "and an audit entry for each use. You can revoke this in Tool Permissions at any time."),
        "grant.warn.token": (
            "The client with the MCP token '{name}' may then {may} whenever it decides to, without asking you. You "
            "will see a notice and an audit entry for each use. You can revoke this in Tool Permissions at any "
            "time."),
        "grant.warn.ditto": (
            "Ditto may then {may} whenever it decides to, without asking you. You will see a notice and an audit "
            "entry for each use. You can revoke this in Tool Permissions at any time."),
        "grant.warn.ditto_linked": (
            "Ditto and the MCP tokens linked to it ({names}) may then {may} whenever it decides to, without asking "
            "you. You will see a notice and an audit entry for each use. You can revoke this in Tool Permissions "
            "at any time."),
        "grant.warn.other": (
            "{name} may then {may} whenever it decides to, without asking you. You will see a notice and an audit "
            "entry for each use. You can revoke this in Tool Permissions at any time."),
        "grant.warn.own_token": (
            "To give one client its own permissions instead, create a token for it with '{command}' and put it "
            "into that client's server entry as LCF_MCP_TOKEN. For all local stdio clients together only the "
            "narrowest scope and at most 30 days are offered."),
        "grant.warn.external": (
            "Claude Code still shows its own prompt for every call of this tool; this removes only the framework's "
            "question."),
        "grant.may.probe": "probe this computer's hardware and store the result",
        "grant.may.build": (
            "start builds on shipped or verified targets (safetensors or GGUF weights; ungated Hugging Face models "
            "with a permissive licence, or local files; no image from outside the Docker Official Images unless "
            "you confirmed a build with that pinned image; a target or recipe installed under a standing approval "
            "only after you confirmed one build of it; up to the size class you chose)"),
        "grant.may.pack": "install community packs of this kind and trust level from the signed index",
        "grant.may.package": "package built models for a device profile into the output folder (without Docker images)",
        "grant.may.recipe": (
            "build community recipes on shipped or verified targets (safetensors or GGUF weights of ungated "
            "Hugging Face models with a permissive licence; no image from outside the Docker Official Images "
            "unless you confirmed a build with that pinned image; up to the size class you chose)"),
        "grant.may.proposal": "store fix proposals for failed builds (text you read; the framework never runs it)",
        "grant.may.runtime_build": "build llama.cpp's server for this computer from the pinned commit",
        "grant.may.runtime_start": "start Ditto's local model server",
        "grant.may.runtime_stop": "stop Ditto's local model server",
        "grant.may.benchmark": "benchmark catalog models, and other models only in the Docker sandbox",
        "grant.may.download": (
            "download single files from Hugging Face (GGUF, safetensors or small text files of ungated "
            "repositories with a permissive licence)"),
        "grant.state.active": "active",
        "grant.state.expired": "expired",
        "grant.state.lapsed": "lapsed",
        "grant.state.outdated": "outdated",
        "grant.uses_last": "{uses}, last {when}",
    },
    "de": {
        "grant.covers.pack": (
            "Pakete der Art {kind} aus dem signierten Index mit der Vertrauensstufe {trust}, geprüft mit dem "
            "Index-Schlüssel {signing}"),
        "grant.covers.build": (
            "Builds für {target} von {model} {source} (safetensors oder GGUF, ohne Zugangsbeschränkung, freizügige "
            "Lizenz)"),
        "grant.model.this": "dem Modell {name}",
        "grant.model.any": "jedem Modell",
        "grant.source.hf_limit": "aus Hugging Face bis {gb} GB",
        "grant.source.hf_any": "aus Hugging Face in jeder Größe",
        "grant.source.local": "aus einer lokalen Datei",
        "grant.covers.download": (
            "Downloads einzelner Dateien aus {repo} {size} (GGUF, safetensors oder kleine Textdateien; ohne "
            "Zugangsbeschränkung, freizügige Lizenz)"),
        "grant.repo.this": "dem Repository {name}",
        "grant.repo.any": "jedem Repository",
        "grant.size.limit": "bis {gb} GB",
        "grant.size.any": "in jeder Größe",
        "grant.covers.tool": "jeder Aufruf von {tool}",
        "grant.warn.shared": (
            "Jeder lokale stdio-Client (alle teilen sich dieselben Berechtigungen) darf dann ohne Rückfrage und "
            "nach eigenem Ermessen: {may}. Jede Nutzung zeigt einen Hinweis und einen Eintrag im Prüfprotokoll. "
            "Widerrufen lässt sich das jederzeit in den Tool-Berechtigungen."),
        "grant.warn.shared_client": (
            "Jeder lokale stdio-Client (alle teilen sich dieselben Berechtigungen; diese Anfrage kam von {client}, "
            "nach eigener Angabe) darf dann ohne Rückfrage und nach eigenem Ermessen: {may}. Jede Nutzung zeigt "
            "einen Hinweis und einen Eintrag im Prüfprotokoll. Widerrufen lässt sich das jederzeit in den "
            "Tool-Berechtigungen."),
        "grant.warn.token": (
            "Der Client mit dem MCP-Token „{name}“ darf dann ohne Rückfrage und nach eigenem Ermessen: {may}. Jede "
            "Nutzung zeigt einen Hinweis und einen Eintrag im Prüfprotokoll. Widerrufen lässt sich das jederzeit "
            "in den Tool-Berechtigungen."),
        "grant.warn.ditto": (
            "Ditto darf dann ohne Rückfrage und nach eigenem Ermessen: {may}. Jede Nutzung zeigt einen Hinweis und "
            "einen Eintrag im Prüfprotokoll. Widerrufen lässt sich das jederzeit in den Tool-Berechtigungen."),
        "grant.warn.ditto_linked": (
            "Ditto und die damit verknüpften MCP-Tokens ({names}) dürfen dann ohne Rückfrage und nach eigenem "
            "Ermessen: {may}. Jede Nutzung zeigt einen Hinweis und einen Eintrag im Prüfprotokoll. Widerrufen "
            "lässt sich das jederzeit in den Tool-Berechtigungen."),
        "grant.warn.other": (
            "{name} darf dann ohne Rückfrage und nach eigenem Ermessen: {may}. Jede Nutzung zeigt einen Hinweis "
            "und einen Eintrag im Prüfprotokoll. Widerrufen lässt sich das jederzeit in den Tool-Berechtigungen."),
        "grant.warn.own_token": (
            "Eigene Berechtigungen für einen einzelnen Client gibt es mit einem eigenen Token: Er entsteht mit "
            "„{command}“ und kommt als LCF_MCP_TOKEN in den Server-Eintrag dieses Clients. Für alle lokalen "
            "stdio-Clients zusammen gibt es nur den engsten Umfang und höchstens 30 Tage."),
        "grant.warn.external": (
            "Claude Code zeigt seine eigene Frage weiterhin bei jedem Aufruf dieses Werkzeugs; weg fällt nur die "
            "Frage des Frameworks."),
        "grant.may.probe": "die Hardware dieses Computers auslesen und das Ergebnis speichern",
        "grant.may.build": (
            "Builds auf mitgelieferten oder verifizierten Targets starten (Gewichte als safetensors oder GGUF; "
            "Hugging-Face-Modelle ohne Zugangsbeschränkung mit freizügiger Lizenz oder lokale Dateien; ein Image "
            "von außerhalb der Docker Official Images nur, wenn schon ein Build mit genau diesem festgelegten "
            "Image bestätigt wurde; ein Target oder Rezept, das unter einer Dauerfreigabe installiert wurde, erst "
            "nach einem bestätigten Build davon; bis zur gewählten Größenklasse)"),
        "grant.may.pack": "Community-Pakete dieser Art und Vertrauensstufe aus dem signierten Index installieren",
        "grant.may.package": "gebaute Modelle für ein Geräteprofil in den Ausgabeordner packen (ohne Docker-Images)",
        "grant.may.recipe": (
            "Community-Rezepte auf mitgelieferten oder verifizierten Targets bauen (Gewichte als safetensors oder "
            "GGUF von Hugging-Face-Modellen ohne Zugangsbeschränkung mit freizügiger Lizenz; ein Image von "
            "außerhalb der Docker Official Images nur, wenn schon ein Build mit genau diesem festgelegten Image "
            "bestätigt wurde; bis zur gewählten Größenklasse)"),
        "grant.may.proposal": (
            "Lösungsvorschläge für fehlgeschlagene Builds speichern (Text zum Lesen; das Framework führt ihn nie "
            "aus)"),
        "grant.may.runtime_build": "den Server von llama.cpp für diesen Computer aus dem festgelegten Commit bauen",
        "grant.may.runtime_start": "Dittos lokalen Modellserver starten",
        "grant.may.runtime_stop": "Dittos lokalen Modellserver stoppen",
        "grant.may.benchmark": "Modelle aus dem Katalog messen und andere Modelle nur in der Docker-Sandbox",
        "grant.may.download": (
            "einzelne Dateien von Hugging Face laden (GGUF, safetensors oder kleine Textdateien aus Repositorys "
            "ohne Zugangsbeschränkung mit freizügiger Lizenz)"),
        "grant.state.active": "aktiv",
        "grant.state.expired": "abgelaufen",
        "grant.state.lapsed": "verfallen (lange nicht genutzt)",
        "grant.state.outdated": "veraltet (die Regel des Werkzeugs hat sich geändert)",
        "grant.uses_last": "{uses}, zuletzt {when}",
    },
}

__all__ = ["TEXTS"]
