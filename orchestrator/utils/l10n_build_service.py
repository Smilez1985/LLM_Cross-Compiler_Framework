#!/usr/bin/env python3
"""
What the build service refuses and says about a recipe, in English and German (Core/build_service.py), with what a
target does not take (schemas/targets.py), per-tensor types (Core/tensor_types.py), a recipe's format and level
(Core/recipe_optimization.py) and what Podman does not provide (utils/docker_engine.py). Sentences of utils/said.py: a
window reads them in its own language, the command line and an AI in English.
"""

TEXTS = {
    "en": {
        "svc.none": "none",
        "svc.recipe.target_version": "{id} version {version}",
        "svc.recipe.target_differs": (
            "The installed target's files differ from the ones the recipe {recipe} was made with ({target}); the "
            "result may differ from the recipe's reference."),
        "svc.reference.made": "{file}, {size} bytes, sha256 {digest}..., framework {version}",
        "svc.reference.image": "toolchain image {image}",
        "svc.reference.speed": "{speed} tokens/s",
        "svc.reference.memory": "{mb} MB RAM",
        "svc.reference.smoke_passed": "smoke test passed",
        "svc.reference.smoke_failed": "smoke test failed",
        "svc.reference.on": "on {board} with {runtime}: {results}",
        "svc.no_orchestrator": "The framework is not initialized (no orchestrator).",
        "svc.no_registry": "The framework is not initialized (no target registry).",
        "svc.no_target": "Target '{target}' is unknown (targets: {known}).",
        "svc.no_capabilities": "Target '{target}' is unknown or declares no capabilities (targets: {known}).",
        "svc.model.no_folder": "'{model}' does not look like a model directory (no config.json or model file).",
        "svc.model.no_file": "'{model}' is not a model file.",
        "svc.model.neither": "'{model}' is neither an existing local model nor a Hugging Face repo id (owner/name).",
        "svc.request.elsewhere": (
            "Build request '{id}' was started by another framework process (the GUI, the CLI or another MCP server); "
            "only its status and its log can be read here."),
        "svc.request.unknown": "Unknown build request '{id}'.",
        "svc.records": "The records of other builds cannot be read now: {why}.",
        "svc.request.no_log":
            "No log of build request '{id}' is kept: it has not begun to build, or the person deleted its log.",
        "svc.no_format": "The target {target} does not build the format {format}.",
        "svc.no_zoo": "The community zoo is not available here.",
        "svc.recipe.unknown": "No installed recipe '{id}'.",
        "svc.recipe.revoked": "The recipe {id} was revoked by the community index; it is not built.",
        "svc.recipe.not_here": "The installed recipe {id} cannot be built here: {why}",
        "svc.recipe.unreadable": "The installed recipe {id} cannot be read.",
        "svc.dataset.unreadable": "The calibration dataset cannot be read.",
        "svc.dataset.other":
            "The calibration dataset is not the file the recipe {recipe} pins (its sha256 differs from {digest}...).",
        "svc.recipe.changed": "The recipe {id} changed after the question ({what}); nothing was started.",
        "svc.format_unknown": "Unknown format '{format}'.",
        "svc.dataset.missing": "Calibration dataset '{name}' not found.",
        "svc.revision": "A revision applies to Hugging Face models only, not to a local model.",
        "svc.tensor.gguf": (
            "Per-tensor types need a GGUF type llama-quantize makes (not F16, BF16, F32 or Q8_0, which the converter "
            "writes itself)."),
        "svc.matrix.gguf": "An importance matrix is a GGUF concept; this build is not GGUF.",
        "svc.matrix.offline": "Offline mode is on: an importance matrix from Hugging Face cannot be downloaded.",
        "svc.matrix.passed":
            "The GGUF input is passed through at its own type: nothing is quantized, so no importance matrix is used.",
        "svc.dataset.default": "The default calibration dataset '{name}' (setting {setting}) was not found.",
        "svc.probe.other_board": "The hardware probe {probe} is of a board with the SoC {soc}, not of {board}.",
        "svc.probe.other_arch":
            "The hardware probe {probe} is of an {arch} system, and the target {target} builds for {family}.",
        "svc.request.invalid": "The build request is not valid ({why}).",
        "svc.priority": "Unknown priority '{priority}'.",
        "svc.level": "Unknown optimization level '{level}'.",
        "svc.tuning_run": "Unknown tuning run '{run}'.",
        "svc.request.not_running": "Build request '{id}' is not running.",
        "svc.healing.manual_only": (
            "Build request '{id}' has only fix proposals from AI clients: manual steps for the person, which the "
            "framework never applies."),
        "svc.healing.none": "Build request '{id}' has no pending healing proposal.",
        "svc.healing.manual": "This proposal is a manual step; it cannot be applied automatically.",
        "svc.healing.changed":
            "The self-healing proposal of '{id}' changed after the question was asked; nothing was applied.",
        "svc.healing.gone": "The healing proposal of '{id}' is no longer pending; nothing was applied.",
        "svc.healing.not_kept": "The module repair was not kept: {why}",
        "svc.check.format": "Format '{format}' is not available for this target (available: {known}).",
        "svc.check.board": "Choose a board for {format} ({boards}): the supported quantizations differ.",
        "svc.check.unknown_board": "Unknown board '{board}' (known: {known}).",
        "svc.check.not_on_board": "Format '{format}' does not run on {board} (supported: {boards}).",
        "svc.check.no_matrix": "An importance matrix (IMatrix) is not used by the {format} format.",
        "svc.check.needs_matrix": "{type} needs an importance matrix: enable IMatrix.",
        "svc.check.no_dataset": "The {format} format does not use a calibration dataset.",
        "svc.entry.form": "'{entry}' is not a per-tensor type: write PATTERN=TYPE, e.g. ffn_down=q6_k.",
        "svc.entry.no_pattern": "'{entry}' names no tensor pattern before '='.",
        "svc.entry.long": "The pattern '{pattern}...' is longer than {most} characters.",
        "svc.entry.characters": (
            "The pattern '{pattern}' may hold only letters, digits, '_', '.', '-' and the regular expression "
            "characters \\ [ ] ( ) | * + ? ^ $."),
        "svc.entry.regex": "The pattern '{pattern}' is no regular expression ({why}).",
        "svc.entry.type": "'{type}' is not a tensor type of llama-quantize; known: {known}.",
        "svc.entry.twice": "The pattern '{pattern}' is given twice; the quantizer takes only the first.",
        "svc.entry.many": "At most {most} per-tensor types are allowed ({given} given).",
        "svc.recipe_format.none":
            "The recipe names format {format}, which is no recipe format; llmcf {version} reads formats {known}.",
        "svc.recipe_format.later": (
            "The recipe is written in format {format}, which needs {needs}; this llmcf {version} reads recipe "
            "formats {known}. Update the framework to build it."),
        "svc.recipe_format.newer": "a framework version newer than llmcf {version}",
        "svc.recipe_format.tensor": "The recipe's per-tensor types cannot be used: {why}",
        "svc.check.quantization": "Quantization '{type}' is not supported for {format} (allowed: {known}).",
        "svc.check.quantization_on":
            "Quantization '{type}' is not supported for {format} on {board} (allowed: {known}).",
        "svc.check.quantization_toolkit": (
            "Quantization '{type}' is not supported for {format} on {board} with the toolkit {toolkit} (allowed: "
            "{known}); the toolkit {others} has it."),
        "svc.check.toolkit": "The toolkit '{toolkit}' is not available for {format} (available: {known}).",
        "svc.check.no_toolkit": "There is no toolkit version to choose for {format}.",
        "svc.recipe_format.toolkit": (
            "A recipe with a toolkit version is format {needed} (schema_version: {needed}), not format {format}"),
        "svc.check.needs_dataset": "{format} {type} needs a calibration dataset ({kind}).",
        "svc.recipe_format.since": "llmcf {version} or later",
        "svc.recipe_format.any": "any framework version that builds recipes",
        "svc.level.recipe": "{level} (the recipe's)",
        "svc.level.yours": "{level} (yours; the recipe's: {named})",
        "svc.level.yours_none": "{level} (yours; the recipe names none, the board profile's: {board})",
        "svc.level.yours_board": "{level} (yours, the board profile's; the recipe names none)",
        "svc.level.board": "{level} (the board profile's; the recipe names none)",
        "svc.podman.gpu": (
            "Docker's GPU request (--gpus, the NVIDIA GPU in a container) needs Docker: Podman's Docker-compatible "
            "interface drops that request without a word, so the container would run without the GPU"),
        "svc.podman.buildkit": (
            "this needs BuildKit, Docker's builder behind docker buildx: under Podman 'docker buildx' is Podman's "
            "own builder (buildah), without BuildKit's frontends, cache export or drivers"),
        "svc.podman.refused": "Under Podman this does not work: {limit}. {way}",
        "svc.podman.note":
            "The container engine is Podman: {gpu}; and {buildkit}. The framework refuses these with the reason.",
        "svc.podman.way": (
            "For these, use rootless Docker (BuildKit, and the GPU through the NVIDIA Container Toolkit): remove the "
            "package podman-docker with your package manager (for example '{remove}'), then run '{install}' again; "
            "it sets up Docker CE from Docker's repository for the system, with its key checked, rootless for your "
            "account. Manual: {url}"),
        "svc.not_queued": "The build was not queued: {why}.",
        "svc.recipe_format.level": (
            "A recipe that names an optimization level is format {needed} (schema_version: {needed}), not format "
            "{format}"),
        "svc.recipe_format.types": (
            "A recipe with per-tensor types is format {needed} (schema_version: {needed}), not format {format}"),
    },
    "de": {
        "svc.none": "keine",
        "svc.recipe.target_version": "{id} Version {version}",
        "svc.recipe.target_differs": (
            "Die Dateien des installierten Targets weichen von denen ab, mit denen das Rezept {recipe} gemacht wurde "
            "({target}); das Ergebnis kann von der Referenz des Rezepts abweichen."),
        "svc.reference.made": "{file}, {size} Bytes, sha256 {digest}..., Framework {version}",
        "svc.reference.image": "Toolchain-Image {image}",
        "svc.reference.speed": "{speed} Tokens/s",
        "svc.reference.memory": "{mb} MB RAM",
        "svc.reference.smoke_passed": "Smoke-Test bestanden",
        "svc.reference.smoke_failed": "Smoke-Test fehlgeschlagen",
        "svc.reference.on": "auf {board} mit {runtime}: {results}",
        "svc.no_orchestrator": "Das Framework ist nicht initialisiert (kein Orchestrator).",
        "svc.no_registry": "Das Framework ist nicht initialisiert (keine Target-Registry).",
        "svc.no_target": "Das Target „{target}“ ist unbekannt (Targets: {known}).",
        "svc.no_capabilities":
            "Das Target „{target}“ ist unbekannt oder deklariert keine Fähigkeiten (Targets: {known}).",
        "svc.model.no_folder":
            "„{model}“ sieht nicht nach einem Modellordner aus (keine config.json oder Modelldatei).",
        "svc.model.no_file": "„{model}“ ist keine Modelldatei.",
        "svc.model.neither":
            "„{model}“ ist weder ein vorhandenes lokales Modell noch eine Hugging-Face-Repo-ID (owner/name).",
        "svc.request.elsewhere": (
            "Die Build-Anfrage „{id}“ hat ein anderer Framework-Prozess gestartet (die GUI, die Kommandozeile oder "
            "ein anderer MCP-Server); hier lassen sich nur ihr Stand und ihr Log lesen."),
        "svc.request.unknown": "Die Build-Anfrage „{id}“ ist unbekannt.",
        "svc.records": "Die Einträge anderer Builds lassen sich gerade nicht lesen: {why}.",
        "svc.request.no_log": (
            "Von der Build-Anfrage „{id}“ ist kein Log aufgehoben: Sie hat noch nicht gebaut, oder die Person hat "
            "ihr Log gelöscht."),
        "svc.no_format": "Das Target {target} baut das Format {format} nicht.",
        "svc.no_zoo": "Der Community-Zoo ist hier nicht verfügbar.",
        "svc.recipe.unknown": "Kein installiertes Rezept „{id}“.",
        "svc.recipe.revoked": "Das Rezept {id} wurde vom Community-Index widerrufen; es wird nicht gebaut.",
        "svc.recipe.not_here": "Das installierte Rezept {id} lässt sich hier nicht bauen: {why}",
        "svc.recipe.unreadable": "Das installierte Rezept {id} lässt sich nicht lesen.",
        "svc.dataset.unreadable": "Der Kalibrierungsdatensatz lässt sich nicht lesen.",
        "svc.dataset.other": (
            "Der Kalibrierungsdatensatz ist nicht die Datei, die das Rezept {recipe} festlegt (sein sha256 weicht "
            "von {digest}... ab)."),
        "svc.recipe.changed": "Das Rezept {id} hat sich nach der Frage geändert ({what}); nichts wurde gestartet.",
        "svc.format_unknown": "Das Format „{format}“ ist unbekannt.",
        "svc.dataset.missing": "Der Kalibrierungsdatensatz „{name}“ wurde nicht gefunden.",
        "svc.revision": "Eine Revision gibt es nur bei Hugging-Face-Modellen, nicht bei einem lokalen Modell.",
        "svc.tensor.gguf": (
            "Typen pro Tensor brauchen einen GGUF-Typ, den llama-quantize erzeugt (nicht F16, BF16, F32 oder Q8_0, "
            "die der Konverter selbst schreibt)."),
        "svc.matrix.gguf": "Eine Importance-Matrix gibt es nur bei GGUF; dieser Build ist kein GGUF.",
        "svc.matrix.offline":
            "Der Offline-Modus ist an: Eine Importance-Matrix von Hugging Face lässt sich nicht herunterladen.",
        "svc.matrix.passed": (
            "Die GGUF-Eingabe wird mit ihrem eigenen Typ übernommen: Nichts wird quantisiert, also wird keine "
            "Importance-Matrix benutzt."),
        "svc.dataset.default":
            "Der Standard-Kalibrierungsdatensatz „{name}“ (Einstellung {setting}) wurde nicht gefunden.",
        "svc.probe.other_board":
            "Die Hardware-Probe {probe} stammt von einem Board mit dem SoC {soc}, nicht von {board}.",
        "svc.probe.other_arch":
            "Die Hardware-Probe {probe} stammt von einem {arch}-System, und das Target {target} baut für {family}.",
        "svc.request.invalid": "Die Build-Anfrage ist nicht gültig ({why}).",
        "svc.priority": "Die Priorität „{priority}“ ist unbekannt.",
        "svc.level": "Die Optimierungsstufe „{level}“ ist unbekannt.",
        "svc.tuning_run": "Der Tuning-Lauf „{run}“ ist unbekannt.",
        "svc.request.not_running": "Die Build-Anfrage „{id}“ läuft nicht.",
        "svc.healing.manual_only": (
            "Für die Build-Anfrage „{id}“ gibt es nur Lösungsvorschläge von KI-Clients: Handgriffe für die Person, "
            "die das Framework nie selbst ausführt."),
        "svc.healing.none": "Für die Build-Anfrage „{id}“ wartet kein Lösungsvorschlag.",
        "svc.healing.manual": "Dieser Lösungsvorschlag ist ein Handgriff; er lässt sich nicht automatisch anwenden.",
        "svc.healing.changed":
            "Der Lösungsvorschlag für „{id}“ hat sich nach der Frage geändert; nichts wurde angewendet.",
        "svc.healing.gone": "Der Lösungsvorschlag für „{id}“ wartet nicht mehr; nichts wurde angewendet.",
        "svc.healing.not_kept": "Die Reparatur des Moduls wurde nicht aufgehoben: {why}",
        "svc.check.format": "Das Format „{format}“ gibt es bei diesem Target nicht (verfügbar: {known}).",
        "svc.check.board":
            "Wähle ein Board für {format} ({boards}): Die unterstützten Quantisierungen unterscheiden sich.",
        "svc.check.unknown_board": "Das Board „{board}“ ist unbekannt (bekannt: {known}).",
        "svc.check.not_on_board": "Das Format „{format}“ läuft nicht auf {board} (unterstützt: {boards}).",
        "svc.check.no_matrix": "Das Format {format} benutzt keine Importance-Matrix (IMatrix).",
        "svc.check.needs_matrix": "{type} braucht eine Importance-Matrix: Schalte IMatrix ein.",
        "svc.check.no_dataset": "Das Format {format} benutzt keinen Kalibrierungsdatensatz.",
        "svc.entry.form": "„{entry}“ ist kein Typ pro Tensor: Schreib MUSTER=TYP, z. B. ffn_down=q6_k.",
        "svc.entry.no_pattern": "„{entry}“ nennt vor dem „=“ kein Tensor-Muster.",
        "svc.entry.long": "Das Muster „{pattern}...“ ist länger als {most} Zeichen.",
        "svc.entry.characters": (
            "Das Muster „{pattern}“ darf nur Buchstaben, Ziffern, „_“, „.“, „-“ und die Zeichen regulärer Ausdrücke "
            "\\ [ ] ( ) | * + ? ^ $ enthalten."),
        "svc.entry.regex": "Das Muster „{pattern}“ ist kein regulärer Ausdruck ({why}).",
        "svc.entry.type": "„{type}“ ist kein Tensor-Typ von llama-quantize; bekannt: {known}.",
        "svc.entry.twice": "Das Muster „{pattern}“ ist doppelt angegeben; der Quantisierer nimmt nur das erste.",
        "svc.entry.many": "Höchstens {most} Typen pro Tensor sind erlaubt ({given} angegeben).",
        "svc.recipe_format.none": (
            "Das Rezept nennt das Format {format}, das kein Rezeptformat ist; llmcf {version} liest die Formate "
            "{known}."),
        "svc.recipe_format.later": (
            "Das Rezept ist im Format {format} geschrieben, das braucht {needs}; dieses llmcf {version} liest die "
            "Rezeptformate {known}. Aktualisiere das Framework, um es zu bauen."),
        "svc.recipe_format.newer": "eine neuere Version des Frameworks als llmcf {version}",
        "svc.recipe_format.tensor": "Die Typen pro Tensor des Rezepts lassen sich nicht benutzen: {why}",
        "svc.check.quantization": "Die Quantisierung „{type}“ wird für {format} nicht unterstützt (erlaubt: {known}).",
        "svc.check.quantization_on":
            "Die Quantisierung „{type}“ wird für {format} auf {board} nicht unterstützt (erlaubt: {known}).",
        "svc.check.quantization_toolkit": (
            "Die Quantisierung „{type}“ wird für {format} auf {board} mit dem Toolkit {toolkit} nicht unterstützt "
            "(erlaubt: {known}); das Toolkit {others} hat sie."),
        "svc.check.toolkit": "Das Toolkit „{toolkit}“ gibt es für {format} nicht (verfügbar: {known}).",
        "svc.check.no_toolkit": "Für {format} gibt es keine Toolkit-Version zu wählen.",
        "svc.recipe_format.toolkit": (
            "Ein Rezept mit einer Toolkit-Version hat das Format {needed} (schema_version: {needed}), nicht das "
            "Format {format}"),
        "svc.check.needs_dataset": "{format} {type} braucht einen Kalibrierungsdatensatz ({kind}).",
        "svc.recipe_format.since": "llmcf {version} oder neuer",
        "svc.recipe_format.any": "eine Version des Frameworks, die Rezepte baut",
        "svc.level.recipe": "{level} (die des Rezepts)",
        "svc.level.yours": "{level} (deine; die des Rezepts: {named})",
        "svc.level.yours_none": "{level} (deine; das Rezept nennt keine, die des Board-Profils: {board})",
        "svc.level.yours_board": "{level} (deine und die des Board-Profils; das Rezept nennt keine)",
        "svc.level.board": "{level} (die des Board-Profils; das Rezept nennt keine)",
        "svc.podman.gpu": (
            "die GPU-Anforderung von Docker (--gpus, die NVIDIA-GPU in einem Container) braucht Docker: Podmans "
            "Docker-kompatible Schnittstelle lässt diese Anforderung wortlos fallen, der Container liefe also ohne "
            "die GPU"),
        "svc.podman.buildkit": (
            "das braucht BuildKit, Dockers Builder hinter docker buildx: Unter Podman ist 'docker buildx' Podmans "
            "eigener Builder (buildah), ohne Frontends, Cache-Export oder Treiber von BuildKit"),
        "svc.podman.refused": "Unter Podman geht das nicht: {limit}. {way}",
        "svc.podman.note":
            "Die Container-Engine ist Podman: {gpu}; und {buildkit}. Das Framework lehnt beides mit dem Grund ab.",
        "svc.podman.way": (
            "Nutze dafür Docker ohne Root (BuildKit und die GPU über das NVIDIA Container Toolkit): Entferne das "
            "Paket podman-docker mit deiner Paketverwaltung (zum Beispiel '{remove}') und führe dann '{install}' "
            "noch einmal aus; das richtet Docker CE aus Dockers Paketquelle für das System ein, mit geprüftem "
            "Schlüssel, ohne Root für dein Konto. Anleitung: {url}"),
        "svc.not_queued": "Der Build wurde nicht eingereiht: {why}.",
        "svc.recipe_format.level": (
            "Ein Rezept, das eine Optimierungsstufe nennt, hat das Format {needed} (schema_version: {needed}), "
            "nicht das Format {format}"),
        "svc.recipe_format.types": (
            "Ein Rezept mit Typen pro Tensor hat das Format {needed} (schema_version: {needed}), nicht das Format "
            "{format}"),
    },
}
