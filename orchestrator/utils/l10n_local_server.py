#!/usr/bin/env python3
"""
Ditto's local server in English and German: what its memory budget and the choice of its model come from, what a
measurement says, and what goes wrong at its install, download and start (runtime/llama_server.py, hardware.py,
tier_advice.py); sentences of utils/said.py, so the commands and the log read English and a window its own language.
"""

TEXTS = {
    "en": {
        "localsrv.budget.kv_gpu": "f16 (automatic: the GPU holds the model and its KV cache)",
        "localsrv.budget.kv_auto":
            "{kind} (automatic, the boards' rule: {left} GiB RAM left next to the model and the system reserve)",
        "localsrv.budget.kv_no_flash": "{kind} (automatic: {wanted} needs flash attention, which this build has not)",
        "localsrv.budget.yours": "{value} (your setting)",
        "localsrv.budget.automatic": "{value} (automatic)",
        "localsrv.budget.ram_auto": (
            "{ram} MiB (automatic: an eighth of the RAM, {low} to {high} MiB, and at most half of the {room} MiB "
            "free RAM left next to the model, its context and the system's margin)"),
        "localsrv.budget.ram_off": (
            "{ram} MiB (automatic: an eighth of the RAM, {low} to {high} MiB, and at most half of the {room} MiB "
            "free RAM left next to the model, its context and the system's margin; too little is left, so the "
            "prompt cache is off)"),
        "localsrv.budget.ram_capped": "{ram} MiB (your {chosen} MiB is above this computer's hard limit of {hard} MiB)",
        "localsrv.budget.minutes": "{count} minutes",
        "localsrv.budget.never": "never unloaded",
        "localsrv.tier.vram_min": "{vram} GiB GPU memory (>= {limit})",
        "localsrv.tier.ram_min": "{ram} GiB RAM (>= {limit})",
        "localsrv.tier.ram_max": "{ram} GiB RAM (<= {limit})",
        "localsrv.tier.skipped": "{tier} needs {need} GiB, {usable} GiB usable",
        "localsrv.tier.plain": "{ram} GiB RAM, {vram} GiB GPU memory",
        "localsrv.tier.plain_no_gpu": "{ram} GiB RAM, no dedicated GPU memory",
        "localsrv.tier.why": "{tier}: {why}",
        "localsrv.tier.brackets": "{text} ({more})",
        "localsrv.tier.tight":
            "{text}; even this model may not fit ({need} GiB needed, {usable} GiB usable): close other programs",
        "localsrv.measured.speed": "{speed} tokens/s",
        "localsrv.measured.kld": "KLD {kld}",
        "localsrv.measured.kld_unc": "KLD {kld} ± {unc}",
        "localsrv.measured.top1": "top-1 {share} %",
        "localsrv.measured.nothing": "nothing measured",
        "localsrv.measured.no_speed": "its speed could not be measured",
        "localsrv.measured.slow": "{speed} tokens/s, at least {limit} needed",
        "localsrv.measured.no_kld": "its KLD could not be measured",
        "localsrv.measured.far": "KLD {kld}, at most {limit}",
        "localsrv.advice.passed": "{why}; passed the measurement on this computer ({numbers})",
        "localsrv.advice.usable":
            "{why}; usable, not good: measured on this computer {numbers} (good up to KLD 0.05, usable up to 0.10)",
        "localsrv.advice.failed": (
            "{tier} failed the measurement on this computer: {reasons}. It is not offered to Ditto; use a cloud "
            "provider, or choose a tier by name. (Tier rule: {why}.)"),
        "localsrv.advice.candidate": (
            "{tier} is only a candidate to evaluate: a 2-bit model is offered to Ditto only after it passed the "
            "measurement on this computer. Evaluate it first: {command}. Until then use a cloud provider, or "
            "choose a tier by name.{stale} (Tier rule: {why}.)"),
        "localsrv.advice.stale": (
            " Its earlier measurement was made on another computer, with another file or llama.cpp build, and no "
            "longer counts."),
        "localsrv.notice.failed":
            "{tier} failed the measurement on this computer ({reasons}); it runs because you chose it by name.",
        "localsrv.notice.unmeasured":
            "{tier} is not evaluated on this computer; it runs because you chose it by name. Evaluate it: {command}",
        "localsrv.cpu.vendor": (
            "it was built with -march=native on a CPU by {built}, and this machine's CPU is by {vendor} (another "
            "CPU vendor): build it on this machine ({command})"),
        "localsrv.cpu.features": (
            "it was built with -march=native on a CPU with {missing}, which this machine's CPU lacks: build it on "
            "this machine ({command})"),
        "localsrv.mode_unknown": "the runtime mode is bare-metal or docker",
        "localsrv.no_model": "No model was started: {advice}",
        "localsrv.build.active": "the active build {build}",
        "localsrv.build.fallback": "the CPU fallback build {build}",
        "localsrv.problem.missing": "{what} is missing or incomplete",
        "localsrv.problem.unverified": "{what} has not passed its verification on this machine",
        "localsrv.problem.manifest": "{what} does not match its manifest ({problems})",
        "localsrv.problem.commit": "{what} is of llama.cpp commit {commit}, but the pin is {tag} ({pinned})",
        "localsrv.problem.machine": "{what} is for {target}, this machine is {machine}",
        "localsrv.problem.no_server": "{what} has no llama-server",
        "localsrv.problem.cpu": "{what} cannot run on this CPU: {why}",
        "localsrv.problem.other": "{what}: {why}",
        "localsrv.log_at": "{text} (log: {log})",
        "localsrv.not_active": "the build {build} could not be made the bare-metal build",
        "localsrv.no_source": "The runtime catalogue pins no llama.cpp source, so nothing can be built from source.",
        "localsrv.source_declined": (
            "The pinned llama.cpp source is needed for the build and was not fetched. On a machine without "
            "network: {path:btn_ditto_runtime_import_source} in the GUI, or {command} (made with export-source "
            "elsewhere)."),
        "localsrv.source": "The pinned llama.cpp source: {why}",
        "localsrv.no_source_pin": "configs/llama_runtime.yml has no llama_cpp.source (the pinned commit)",
        "localsrv.import.no_server": "the build has no llama-server (a build for Ditto's server is needed)",
        "localsrv.import.cpu": "the build cannot run on this CPU: {why}",
        "localsrv.import.unusable": "The imported build cannot be used: {why}",
        "localsrv.import.not_active": "The imported build could not be activated.",
        "localsrv.export.none":
            "There is no self-built build to export: {command} builds one (the prebuilt archive is never exported).",
        "localsrv.delete.no_trash": "The trash is not available; nothing was deleted.",
        "localsrv.delete.no_audit": "The audit log is not available, so nothing was deleted.",
        "localsrv.delete.not_recorded": "The audit log cannot record the deletion; nothing was deleted.",
        "localsrv.unpinned": (
            "No sha256 and size pinned for {files} in the runtime catalog; refusing to download unverifiable "
            "binaries."),
        "localsrv.in_use": "The local model server runs from this installation; stop it first ({command}).",
        "localsrv.incomplete": "Installation in {folder} is incomplete.",
        "localsrv.unsafe_archive": "Unsafe or broken archive {name}: {why}",
        "localsrv.replaces": "{name} from a runtime library archive would replace a file of the llama.cpp build.",
        "localsrv.not_in_archive": "{name} not found in the downloaded archive.",
        "localsrv.download_address": "the download address",
        "localsrv.model_unpinned": "No sha256 and size pinned for {file}; refusing to download it.",
        "localsrv.model_unpinned_load": "No sha256 and size pinned for {file}; refusing to load it.",
        "localsrv.model_missing": "Model {tier} is not downloaded. Run: {command}",
        "localsrv.no_auth": (
            "llama-server did not enforce its API key (HTTP {without} without, {with_key} with the key); stopped "
            "it."),
        "localsrv.not_started": "The local model server is not started: {problems}. Build it again: {command}",
        "localsrv.not_installed": (
            "The local runtime is not installed. Run: {command} (builds llama-server from the pinned llama.cpp "
            "source; --prebuilt downloads the official archive instead, not self-built)"),
        "localsrv.needs_flash": (
            "Ditto's server could not start: your setting local_kv_cache = {kind} quantises the KV cache, and this "
            "llama.cpp build has no flash attention, which a quantised cache needs. Set the setting local_kv_cache "
            "to f16 or auto, or use a build with flash attention."),
        "localsrv.could_not_start": "Could not start {server}: {why}. Build or install it again: {command}",
        "localsrv.server_timeout": "llama-server did not become ready in time (log: {log}).",
        "localsrv.server_exited": "llama-server exited during startup (log: {log}).",
        "localsrv.no_port": "Could not find a free local port for llama-server.",
        "localsrv.docker_unavailable":
            "Ditto's server runs in Docker mode, but {why}. Start Docker, or switch to bare metal: {command}",
        "localsrv.docker_image": (
            "Ditto's Docker image is missing or is not the one that was verified: {command} makes it again (the "
            "models stay)"),
        "localsrv.docker_start": "Docker could not start Ditto's container: {why}",
        "localsrv.container_timeout": "Ditto's container did not become ready in time (log: {log}).",
        "localsrv.container_exited": "Ditto's container ended during startup (log: {log}).",
    },
    "de": {
        "localsrv.budget.kv_gpu": "f16 (automatisch: Die GPU hält das Modell und seinen KV-Cache)",
        "localsrv.budget.kv_auto": (
            "{kind} (automatisch, die Regel der Boards: {left} GiB RAM bleiben neben dem Modell und der Reserve "
            "des Systems)"),
        "localsrv.budget.kv_no_flash":
            "{kind} (automatisch: {wanted} braucht Flash Attention, die dieser Build nicht hat)",
        "localsrv.budget.yours": "{value} (eigene Einstellung)",
        "localsrv.budget.automatic": "{value} (automatisch)",
        "localsrv.budget.ram_auto": (
            "{ram} MiB (automatisch: ein Achtel des RAM, {low} bis {high} MiB, und höchstens die Hälfte der {room} "
            "MiB freien RAM neben dem Modell, seinem Kontext und dem Abstand für das System)"),
        "localsrv.budget.ram_off": (
            "{ram} MiB (automatisch: ein Achtel des RAM, {low} bis {high} MiB, und höchstens die Hälfte der {room} "
            "MiB freien RAM neben dem Modell, seinem Kontext und dem Abstand für das System; es bleibt zu wenig, "
            "deshalb ist der Prompt-Cache aus)"),
        "localsrv.budget.ram_capped": (
            "{ram} MiB (die eingestellten {chosen} MiB liegen über der festen Grenze dieses Computers von {hard} "
            "MiB)"),
        "localsrv.budget.minutes": "{count} Minuten",
        "localsrv.budget.never": "nie entladen",
        "localsrv.tier.vram_min": "{vram} GiB GPU-Speicher (>= {limit})",
        "localsrv.tier.ram_min": "{ram} GiB RAM (>= {limit})",
        "localsrv.tier.ram_max": "{ram} GiB RAM (<= {limit})",
        "localsrv.tier.skipped": "{tier} braucht {need} GiB, {usable} GiB sind nutzbar",
        "localsrv.tier.plain": "{ram} GiB RAM, {vram} GiB GPU-Speicher",
        "localsrv.tier.plain_no_gpu": "{ram} GiB RAM, kein eigener GPU-Speicher",
        "localsrv.tier.why": "{tier}: {why}",
        "localsrv.tier.brackets": "{text} ({more})",
        "localsrv.tier.tight": (
            "{text}; selbst dieses Modell passt womöglich nicht ({need} GiB nötig, {usable} GiB nutzbar): Andere "
            "Programme schließen"),
        "localsrv.measured.speed": "{speed} Token/s",
        "localsrv.measured.kld": "KLD {kld}",
        "localsrv.measured.kld_unc": "KLD {kld} ± {unc}",
        "localsrv.measured.top1": "Top-1 {share} %",
        "localsrv.measured.nothing": "nichts gemessen",
        "localsrv.measured.no_speed": "die Geschwindigkeit ließ sich nicht messen",
        "localsrv.measured.slow": "{speed} Token/s, mindestens {limit} sind nötig",
        "localsrv.measured.no_kld": "die KLD ließ sich nicht messen",
        "localsrv.measured.far": "KLD {kld}, höchstens {limit}",
        "localsrv.advice.passed": "{why}; hat die Messung auf diesem Computer bestanden ({numbers})",
        "localsrv.advice.usable": (
            "{why}; brauchbar, nicht gut: auf diesem Computer gemessen {numbers} (gut bis KLD 0,05, brauchbar bis "
            "0,10)"),
        "localsrv.advice.failed": (
            "{tier} hat die Messung auf diesem Computer nicht bestanden: {reasons}. Die Stufe wird Ditto nicht "
            "angeboten; möglich sind ein Cloud-Anbieter oder eine Stufe, die beim Namen gewählt wird. "
            "(Stufenregel: {why}.)"),
        "localsrv.advice.candidate": (
            "{tier} ist nur ein Kandidat zum Bewerten: Ein 2-Bit-Modell wird Ditto erst angeboten, wenn es die "
            "Messung auf diesem Computer bestanden hat. Zuerst bewerten: {command}. Bis dahin geht ein "
            "Cloud-Anbieter oder eine Stufe, die beim Namen gewählt wird.{stale} (Stufenregel: {why}.)"),
        "localsrv.advice.stale": (
            " Die frühere Messung lief auf einem anderen Computer, mit einer anderen Datei oder einem anderen "
            "Build von llama.cpp und zählt nicht mehr."),
        "localsrv.notice.failed": (
            "{tier} hat die Messung auf diesem Computer nicht bestanden ({reasons}); die Stufe läuft, weil sie "
            "beim Namen gewählt wurde."),
        "localsrv.notice.unmeasured": (
            "{tier} ist auf diesem Computer nicht bewertet; die Stufe läuft, weil sie beim Namen gewählt wurde. "
            "Bewerten: {command}"),
        "localsrv.cpu.vendor": (
            "er wurde mit -march=native auf einer CPU von {built} gebaut, und die CPU dieses Rechners ist von "
            "{vendor} (ein anderer Hersteller): auf diesem Rechner bauen ({command})"),
        "localsrv.cpu.features": (
            "er wurde mit -march=native auf einer CPU mit {missing} gebaut, und der CPU dieses Rechners fehlt das: "
            "auf diesem Rechner bauen ({command})"),
        "localsrv.mode_unknown": "die Betriebsart ist bare-metal oder docker",
        "localsrv.no_model": "Es wurde kein Modell gestartet: {advice}",
        "localsrv.build.active": "der aktive Build {build}",
        "localsrv.build.fallback": "der CPU-Ersatz-Build {build}",
        "localsrv.problem.missing": "{what} fehlt oder ist unvollständig",
        "localsrv.problem.unverified": "{what} hat die Prüfung auf diesem Rechner nicht bestanden",
        "localsrv.problem.manifest": "{what} passt nicht zu seinem Manifest ({problems})",
        "localsrv.problem.commit":
            "{what} stammt aus dem Commit {commit} von llama.cpp, festgelegt ist aber {tag} ({pinned})",
        "localsrv.problem.machine": "{what} ist für {target}, dieser Rechner ist {machine}",
        "localsrv.problem.no_server": "{what} hat keinen llama-server",
        "localsrv.problem.cpu": "{what} läuft auf dieser CPU nicht: {why}",
        "localsrv.problem.other": "{what}: {why}",
        "localsrv.log_at": "{text} (Protokoll: {log})",
        "localsrv.not_active": "der Build {build} ließ sich nicht zum direkt laufenden Build machen",
        "localsrv.no_source": (
            "Der Laufzeit-Katalog legt keine Quelle von llama.cpp fest, deshalb lässt sich nichts aus dem "
            "Quellcode bauen."),
        "localsrv.source_declined": (
            "Der Build braucht die festgelegte Quelle von llama.cpp, und sie wurde nicht geholt. Auf einem Rechner "
            "ohne Netz: {path:btn_ditto_runtime_import_source} in der Oberfläche oder {command} (anderswo mit "
            "export-source erstellt)."),
        "localsrv.source": "Die festgelegte Quelle von llama.cpp: {why}",
        "localsrv.no_source_pin": "configs/llama_runtime.yml hat kein llama_cpp.source (den festgelegten Commit)",
        "localsrv.import.no_server": "der Build hat keinen llama-server (nötig ist ein Build für Dittos Server)",
        "localsrv.import.cpu": "der Build läuft auf dieser CPU nicht: {why}",
        "localsrv.import.unusable": "Der importierte Build lässt sich nicht nutzen: {why}",
        "localsrv.import.not_active": "Der importierte Build ließ sich nicht aktivieren.",
        "localsrv.export.none": (
            "Es gibt keinen selbst gebauten Build zum Exportieren: {command} baut einen (das fertige Archiv wird "
            "nie exportiert)."),
        "localsrv.delete.no_trash": "Der Papierkorb ist nicht verfügbar; es wurde nichts gelöscht.",
        "localsrv.delete.no_audit": "Das Prüfprotokoll ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "localsrv.delete.not_recorded":
            "Das Prüfprotokoll kann die Löschung nicht festhalten; es wurde nichts gelöscht.",
        "localsrv.unpinned": (
            "Für {files} sind im Laufzeit-Katalog weder sha256 noch Größe festgelegt; Programme, die sich nicht "
            "prüfen lassen, werden nicht heruntergeladen."),
        "localsrv.in_use": "Der lokale Modellserver läuft aus dieser Installation; zuerst stoppen ({command}).",
        "localsrv.incomplete": "Die Installation in {folder} ist unvollständig.",
        "localsrv.unsafe_archive": "Unsicheres oder beschädigtes Archiv {name}: {why}",
        "localsrv.replaces":
            "{name} aus einem Archiv mit Laufzeitbibliotheken würde eine Datei des Builds von llama.cpp ersetzen.",
        "localsrv.not_in_archive": "{name} ist im heruntergeladenen Archiv nicht enthalten.",
        "localsrv.download_address": "die Download-Adresse",
        "localsrv.model_unpinned":
            "Für {file} sind weder sha256 noch Größe festgelegt; die Datei wird nicht heruntergeladen.",
        "localsrv.model_unpinned_load":
            "Für {file} sind weder sha256 noch Größe festgelegt; die Datei wird nicht geladen.",
        "localsrv.model_missing": "Das Modell {tier} ist nicht heruntergeladen. Der Befehl dafür: {command}",
        "localsrv.no_auth": (
            "llama-server hat seinen API-Schlüssel nicht verlangt (HTTP {without} ohne, {with_key} mit dem "
            "Schlüssel) und wurde gestoppt."),
        "localsrv.not_started": "Der lokale Modellserver ist nicht gestartet: {problems}. Neu bauen: {command}",
        "localsrv.not_installed": (
            "Die lokale Laufzeit ist nicht installiert. Der Befehl dafür: {command} (baut llama-server aus der "
            "festgelegten Quelle von llama.cpp; --prebuilt lädt stattdessen das offizielle Archiv, nicht selbst "
            "gebaut)"),
        "localsrv.needs_flash": (
            "Dittos Server konnte nicht starten: Die Einstellung local_kv_cache = {kind} quantisiert den KV-Cache, "
            "und dieser Build von llama.cpp hat keine Flash Attention, die ein quantisierter Cache braucht. Es "
            "hilft, die Einstellung local_kv_cache auf f16 oder auto zu setzen oder einen Build mit Flash "
            "Attention zu nutzen."),
        "localsrv.could_not_start": "{server} konnte nicht starten: {why}. Neu bauen oder installieren: {command}",
        "localsrv.server_timeout": "llama-server wurde nicht rechtzeitig bereit (Protokoll: {log}).",
        "localsrv.server_exited": "llama-server hat sich beim Start beendet (Protokoll: {log}).",
        "localsrv.no_port": "Für llama-server war kein freier lokaler Port zu finden.",
        "localsrv.docker_unavailable": (
            "Dittos Server läuft in der Betriebsart Docker, aber {why}. Docker starten oder auf den direkten "
            "Betrieb wechseln: {command}"),
        "localsrv.docker_image":
            "Dittos Docker-Image fehlt oder ist nicht das geprüfte: {command} erstellt es neu (die Modelle bleiben)",
        "localsrv.docker_start": "Docker konnte Dittos Container nicht starten: {why}",
        "localsrv.container_timeout": "Dittos Container wurde nicht rechtzeitig bereit (Protokoll: {log}).",
        "localsrv.container_exited": "Dittos Container hat sich beim Start beendet (Protokoll: {log}).",
    },
}

__all__ = ["TEXTS"]
