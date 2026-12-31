#!/usr/bin/env python3
"""
Texts of the build chain of the GUI parity wave (W1': every CLI action by mouse), English and German: the Build menu
(Targets..., Build History...), File > Settings..., the Builder's Targets... / Check target buttons, its priority
and its note for a target without capabilities, and the module wizard's description and "for this analysis only"
provider/model. LocalizationManager merges them (localization.TEXT_MODULES); a key that exists already is refused
there, so these never replace another text.

Every key has the same {placeholders} in both languages (tests/test_gui_build.py). German terms: "Target" stays
"Target" (as in the German guides), "Build-Verlauf" (build history), "Einstellungen" (settings). This module imports
nothing from the framework.
"""

TEXTS = {
    "en": {
        # the memory estimate before a build (Core/memory_estimate.py): the Builder's line, the CLI and the AI's fact
        "mem.line": "Memory estimate for {board}: about {need} MB needed ({parts}) of {ram} MB ({source}): {verdict}. "
                    "{uncertainty}",
        "mem.part.weights": "weights about {mb} MB at {quant}",
        "mem.part.server": "server buffers about {mb} MB",
        "mem.part.kv": "KV cache about {mb} MB for {ctx} tokens ({kv})",
        "mem.source.probe": "the board's probe",
        "mem.source.max": "the most memory a {board} comes with",
        "mem.probe_hint": "; a hardware probe of the board gives its own",
        "mem.verdict.fits": "fits",
        "mem.verdict.tight": "tight: little room is left for the system and a longer context",
        "mem.verdict.does_not_fit": "does not fit: it runs only with swap and much slower, if at all; your choice "
                                    "(the build is not stopped), or pick a smaller model or quantization",
        "mem.uncertainty.per_tensor": "An estimate from the model's shape and llama.cpp's rules for this type "
                                      "(typically within a few per cent of the file); the benchmark on the board "
                                      "measures what really fits.",
        "mem.uncertainty.parameters": "A rough estimate from the parameter count and the type's bits per weight: "
                                      "embeddings and output keep more bits, so a small model's file can be up to a "
                                      "third larger; the benchmark on the board measures what really fits.",
        "mem.unknown": "Memory estimate for {board}: unknown ({reason}).",
        "mem.reason.no_shape": "the model's size is not known before the build",
        "mem.reason.no_quantization": "no quantization type is chosen",
        "mem.reason.unknown_type": "the size of this type is not known to the estimate",
        "mem.reason.no_parameters": "the model's parameter count is not known before the build",
        "mem.reason.no_memory": "the memory of {board} is not known: no hardware probe of the board and no most "
                                "memory in its target",
        "mem.estimating": "Memory estimate: reading the model's size ...",
        # a module's CMake options outside the allowlist: the person decides (DESIGN round 25 Q6; Core/module_flags)
        "bld.builder.start": "🚀 Start Build Pipeline",
        "bld.flags.title": "CMake options of the module",
        "bld.flags.allow": "Allow these options",
        "bld.flags.standard": "Use the standard flags",
        "bld.flags.remember": "Remember this decision for this module version",
        "bld.flags.cancelled": "Nothing was started: no decision on the module's CMake options.",
        # the pre-flight check before a build (Core/consistency_manager.py): what it found, and a stop is the person's
        # to override for one build (Cancel is the default button)
        "bld.preflight.button": "Pre-flight check",
        "bld.preflight.tip": "Compares the hardware probes with what this build needs (this computer's NVIDIA driver "
                             "for a GPU build, the board's NPU driver and runtime for an NPU format), without starting "
                             "anything (the CLI's build preflight)",
        "bld.preflight.title": "Pre-flight check",
        "bld.preflight.question": "{lines}\n\nThis build cannot succeed as asked. Only you can start it anyway, for "
                                  "this one build; it is noted in the build's warnings.",
        "bld.preflight.anyway": "Build anyway",
        "bld.preflight.continue_anyway": "Continue anyway",
        "bld.preflight.cancelled": "Nothing was started: the pre-flight check stopped the build.",
        # offline mode: a model that is not on this computer (DESIGN round 25 Q1; Core/local_models.py)
        "bld.offline.not_here": "Offline mode is on, so {repo} is not downloaded from Hugging Face, and it is not on "
                                "this computer.",
        "bld.offline.pinned.title": "The recipe pins another commit",
        "bld.offline.pinned.question": "The recipe builds {repo} at commit {pinned}, but the copy on this computer is "
                                       "commit {here}. Offline the recipe itself cannot be built. Build the copy here "
                                       "with these settings instead, as your own build without the recipe?",
        "bld.offline.none.person": "No model is on this computer yet: choose a model file or folder of your own, or "
                                   "switch offline mode off to download it.",
        "bld.offline.none.ai": "No model is on this computer yet: the person adds a model file or folder (or "
                               "switches offline mode off).",
        "bld.offline.here": "Models already on this computer:",
        "bld.offline.use.person": "Use one of them (its label or path), or choose a model file or folder of your own.",
        "bld.offline.use.ai": "Use one of these labels as the model.",
        "bld.offline.where.models_folder": "in the models folder",
        "bld.offline.where.folder": "in a folder you share with the AI",
        "bld.offline.where.build_cache": "downloaded by an earlier build, commit {commit}",
        "bld.offline.where.earlier_build": "the input of an earlier build",
        "bld.offline.where.model_archive": "from a model archive taken in, commit {commit}",
        "bld.offline.title": "Model not on this computer",
        "bld.offline.col.label": "Label",
        "bld.offline.col.where": "Where",
        "bld.offline.col.path": "Path",
        "bld.offline.file": "Choose a file...",
        "bld.offline.folder": "Choose a folder...",
        "bld.offline.use": "Use the selected model",
        "bld.offline.cancel": "Cancel",
        "bld.offline.pick": "Choose a model in the list first, or a file or folder of your own.",
        "bld.offline.ask": "Model to use (a label or path from the list; empty to cancel)",
        "bld.offline.not_a_choice": "That is neither a listed label nor an existing model file or folder.",
        "bld.offline.no_terminal": "Without a terminal nothing is asked: start it again with --model <label or path>.",
        # menus
        "bld.menu": "Build",
        "bld.menu.targets": "Targets...",
        "bld.menu.history": "Build History...",
        "bld.menu.settings": "Settings...",
        "bld.menu.deps": "Build Dependencies...",

        # Build > Build Dependencies... (the dependency cache of module CMake options, runtime/build/deps.py)
        "bld.deps.title": "Build dependencies",
        "bld.deps.intro": "What a module's CMake option would download during the build is fetched before it instead: "
                          "pinned as llama.cpp declares it, checked against the sha256 recorded on its first fetch, "
                          "and mounted read-only into the build. In offline mode only what is in the cache is used.",
        "bld.deps.col.name": "Name",
        "bld.deps.col.needed": "Needed by",
        "bld.deps.col.source": "Source",
        "bld.deps.col.pin": "Pin",
        "bld.deps.col.cache": "In the cache",
        "bld.deps.col.sha": "sha256",
        "bld.deps.fetch": "Fetch",
        "bld.deps.delete": "Delete...",
        "bld.deps.close": "Close",
        "bld.deps.yes": "yes, {size}",
        "bld.deps.no": "no",
        "bld.deps.fetching": "Fetching {name} from {source}...",
        "bld.deps.fetched": "{name} is in the cache (sha256 {sha}...).",
        "bld.deps.none": "No build dependency is in the cache.",
        "bld.deps.deleted": "Deleted: {count}.",

        # Build > Targets... (llm-cli targets list / targets validate)
        "bld.targets.title": "Targets",
        "bld.targets.intro": "Every hardware target of this installation ({n}). The ID is the value for --target. A "
                             "target without capabilities builds every format, but its boards, formats and "
                             "quantizations are not checked before a build. Targets folder: {path}",
        "bld.targets.empty": "No targets found. Targets folder: {path}",
        "bld.targets.col.id": "ID (--target)",
        "bld.targets.col.name": "Name",
        "bld.targets.col.arch": "Architecture",
        "bld.targets.col.boards": "Boards",
        "bld.targets.col.formats": "Formats",
        "bld.targets.col.support": "Support level",
        "bld.targets.none_declared": "- (no capabilities declared)",
        "bld.targets.invalid": "- (capabilities block invalid: Check target names each error)",
        "bld.targets.check": "Check target",
        "bld.targets.reload": "Reload",
        "bld.targets.boards": "Boards...",
        "bld.targets.boards_title": "Boards of {id}",
        "bld.targets.boards_invalid": "The optimization profiles or benchmarks of {id} are not valid; Check target "
                                      "names why.",
        "bld.board.profile": "Profile: {quants} first; {memory}; optimization {level}. Benchmark: {bench}",
        "bld.board.no_bench": "none recorded",
        "bld.board.sizes.tip": "Model sizes: {text}",
        "bld.board.variant.tip": "{chip} has no profile of its own: choosing it chooses {board}.\nWhy: {reason}",
        "bld.board.variant.source": "Source: {source}",
        "bld.board.variant.log": "Board {chip}: no profile of its own, built as {board}. {reason}",
        "bld.targets.pick": "Choose a target in the list first.",
        "bld.targets.unavailable": "The target list is not available: {reason}",

        # the check of one target (targets validate), also after the module wizard and a Community Hub install
        "bld.check.title": "Check target",
        "bld.check.valid": "Target '{id}' is valid ({boards} boards, formats: {formats}).",
        "bld.check.old_format": "{count} entries in the old format were ignored: {names}",
        "bld.check.invalid": "Target '{id}': its capabilities block is invalid:",
        "bld.check.error_line": "{field}: {message}",
        "bld.check.no_caps": "Target '{id}' loads but declares no capabilities: boards, formats and quantizations are "
                             "not checked before a build. Add a 'capabilities:' block (see "
                             "targets/Rockchip/target.yml).",
        "bld.check.not_found": "Target '{name}' not found (or its target.yml cannot be read; see the log).",
        "bld.check.unavailable": "The target manager is not available.",
        "bld.check.after_create": "Check of the new target:",
        "bld.check.after_install": "Check of the installed target:",

        # the Builder tab
        "bld.builder.targets": "Targets...",
        "bld.builder.targets.tip": "Every target with its ID, boards, formats and support level "
                                   "({path:act_build_targets})",
        "bld.builder.check": "Check target",
        "bld.builder.check.tip": "Checks that the selected target loads and that its capabilities block passes the "
                                 "schema",
        "bld.builder.no_target": "Choose a target first.",
        "bld.builder.no_caps": "This target declares no capabilities: every format is offered, and its boards, "
                               "formats and quantizations are not checked before a build.",
        "bld.builder.invalid_caps": "This target's capabilities block is invalid (Check target names each error): "
                                    "every format is offered, and its boards, formats and quantizations are not "
                                    "checked before a build.",
        "bld.builder.priority": "Priority:",
        "bld.builder.priority.tip": "The build queue orders by it; a failed critical build stops the whole pipeline.",
        "bld.builder.priority.low": "Low",
        "bld.builder.priority.normal": "Normal",
        "bld.builder.priority.high": "High",
        "bld.builder.priority.urgent": "Urgent",
        "bld.builder.priority.critical": "Critical (a failed build stops the pipeline)",

        # Build > Build History... (llm-cli build status [--all] [REQUEST_ID])
        "bld.history.title": "Build History",
        "bld.history.intro": "Every build kept on this computer and every request still waiting, wherever it was "
                             "started (GUI, CLI, MCP server), newest first: {n} entries. Build records: {path}",
        "bld.history.empty": "No builds found in {path}.",
        "bld.history.col.request": "Request",
        "bld.history.col.build": "Build",
        "bld.history.col.status": "Status",
        "bld.history.col.progress": "Progress",
        "bld.history.col.target": "Target",
        "bld.history.col.format": "Format",
        "bld.history.col.quantization": "Quantization",
        "bld.history.col.model": "Model",
        "bld.history.col.started": "Started",
        "bld.history.col.where": "Where",
        "bld.history.details": "Show details",
        "bld.history.refresh": "Refresh",
        "bld.history.pick": "Choose a build in the list first.",
        "bld.history.not_found": "Build '{id}' not found in {path}.",
        "bld.history.proposals": "AI clients proposed fixes for {n} failed build(s); the details of {request} show "
                                 "them.",
        "bld.history.details_title": "Build {id}",
        "bld.history.request_header": "Request",
        "bld.history.attempt_header": "Attempt {n}",
        "bld.history.owner_person": "the person",
        "bld.history.error_line": "Error: {error}",
        "bld.history.interrupted_request": "The process that ran this request has ended before it finished.",
        "bld.history.awaiting": "Waits for a decision on a self-healing proposal in the {program} that started it.",
        "bld.history.interrupted_build": "The process that ran this build has ended before the build finished.",
        "bld.history.proposal_header": "Fix proposal {id} (AI-generated), proposed by {who}",
        "bld.history.proposal_summary": "Summary: {text}",
        "bld.history.proposal_cause": "Cause: {text}",
        "bld.history.proposal_step": "Manual step ({where}, not run by the framework): {text}",
        "bld.history.proposal_confidence": "Confidence: {value}",
        "bld.history.status_hint": "Details: {path:act_build_history}",
        "bld.history.interrupted": "Continue or delete...",
        "bld.history.logs": "Logs...",
        "bld.logs.title": "Build Logs",
        "bld.logs.intro": "The full log of every ended build, secrets redacted, at most 16 MiB each. The logs are kept "
                          "until you delete them here; the log of a running build is in the Builder.",
        "bld.logs.col.build": "Build",
        "bld.logs.col.request": "Request",
        "bld.logs.col.model": "Model",
        "bld.logs.col.quantization": "Quantization",
        "bld.logs.col.when": "Last written (UTC)",
        "bld.logs.col.size": "Size",
        "bld.logs.total": "{count} logs, {size} together.",
        "bld.logs.none": "No log of an ended build is kept.",
        "bld.logs.unreachable": "The build logs cannot be read now: {reason}",
        "bld.logs.none_matching": "No log of an ended build matches.",
        "bld.logs.show": "Show Log",
        "bld.logs.show_title": "Log of build {id}",
        "bld.logs.delete_selected": "Delete Selected...",
        "bld.logs.older": "Older than",
        "bld.logs.older.suffix": " days",
        "bld.logs.delete_older": "Delete Older...",
        "bld.logs.delete_all": "Delete All...",
        "bld.logs.select_first": "Select a log in the list first.",
        "bld.logs.deleted": "{count} logs deleted or moved to the trash.",
        "bld.logs.close": "Close",
        "bld.interrupted.title": "Interrupted build",
        "bld.interrupted.question": "This build of {target} stopped with {done} kept. Continue the build (its finished "
                                    "stages are not run again), or delete what it left?",
        "bld.interrupted.continue": "Continue",
        "bld.interrupted.delete": "Delete...",
        "bld.interrupted.later": "Later",
        "bld.interrupted.continued": "Build {id} continues; the Builder and Build History show its progress.",
        "bld.interrupted.none": "Nothing of this build is kept to continue: it ended, or nothing of it can be used again.",
        "bld.interrupted.no_engine": "The build engine is not available, so nothing was done.",
        "bld.interrupted.freed": "Freed now: {size}.",
        "bld.field.request": "Request",
        "bld.field.build": "Build",
        "bld.field.status": "Status",
        "bld.field.end": "End",
        "bld.field.stage": "Stage",
        "bld.field.progress": "Progress",
        "bld.field.model": "Model",
        "bld.field.target": "Target",
        "bld.field.board": "Board",
        "bld.field.format": "Format",
        "bld.field.quantization": "Quantization",
        "bld.field.optimization": "Optimization",
        "bld.field.owner": "Started by",
        "bld.field.where": "Where",
        "bld.field.started": "Started",
        "bld.field.ended": "Ended",
        "bld.field.output": "Output folder",
        "bld.field.statistics": "Statistics",
        "bld.field.process": "Process",
        "bld.field.error": "Error",

        # File > Settings... (llm-cli config show / config repos)
        "bld.settings.title": "Settings",
        "bld.settings.tab.ditto": "Ditto",
        "bld.settings.tab.model": "Language model",
        "bld.settings.tab.update": "Update",
        "bld.settings.section.ai": "AI settings",
        "bld.settings.section.permissions": "Tool permissions",
        "bld.settings.section.folders": "Folders the AI may use",
        "bld.settings.section.runtime": "Local runtime",
        "bld.settings.section.context": "Context window",
        "bld.settings.section.sign_in": "Sign-in",
        "bld.settings.section.secrets": "Secrets",
        "bld.settings.section.key_storage": "Key storage",
        "bld.settings.model.intro": "Ditto's language model: the local runtime on this computer, the cloud providers "
                                    "with their keys and the sign-in. Keys stay in the encrypted vault and are never "
                                    "shown.",
        "bld.settings.ai_saved": "Ditto's AI settings are saved: {provider}, model {model}.",
        "bld.settings.permissions_saved": "The tool permissions are saved.",
        "bld.settings.no_registry": "The tool registry is not available, so the permissions and folders cannot be "
                                    "shown here.",
        "bld.settings.tab.effective": "Effective settings",
        "bld.settings.effective.intro": "Every setting with its value and where the value comes from: the defaults, "
                                        "a settings file, an LLM_FRAMEWORK_* variable, or changed while the program "
                                        "runs. Secrets are shown as REDACTED. Nothing can be changed here.",
        "bld.settings.col.name": "Setting",
        "bld.settings.col.value": "Value",
        "bld.settings.col.source": "Comes from",
        "bld.settings.source.default": "default",
        "bld.settings.source.environment": "environment variable",
        "bld.settings.source.file": "file {path}",
        "bld.settings.source.override": "changed while the program runs",
        "bld.settings.output_now": "Output folder for finished models: {path}",
        "bld.settings.output_folder": "Output folder...",
        # File > Settings... > General: the build defaults (llmcf config set; Core/build_defaults.py)
        "bld.settings.defaults.title": "Build defaults (used when a build names none)",
        "bld.settings.defaults.imatrix": "Importance matrix for GGUF types below 5 bits per weight",
        "bld.settings.defaults.imatrix_tip": "A type that needs one always gets it, and a build's own choice wins "
                                             "(setting default_enable_imatrix).",
        "bld.settings.defaults.dataset": "Default calibration text:",
        "bld.settings.defaults.dataset_hint": "empty: the shipped calibration text",
        "bld.settings.defaults.dataset_tip": "A text file, a name inside the datasets folder or a full path, used for "
                                             "the GGUF importance matrix and for RKLLM when a build names no dataset "
                                             "(setting default_calibration_dataset).",
        "bld.settings.defaults.browse": "Choose...",
        "bld.settings.defaults.shipped": "Shipped text",
        "bld.settings.defaults.language": "Languages of the shipped text:",
        "bld.settings.defaults.lang.mixed": "German, English and tool use",
        "bld.settings.defaults.lang.de": "German and tool use",
        "bld.settings.defaults.lang.en": "English and tool use",
        "bld.settings.defaults.saved": "Saved: {name}.",
        "bld.settings.defaults.not_saved": "Not saved: {reason}",
        "bld.settings.defaults.missing": "Saved, but {name} does not exist yet: a build that would use it is refused "
                                         "until it does.",
        "bld.settings.tab.repos": "Source repositories",
        "bld.settings.repos.intro": "Repository overrides: builds receive each one as <NAME>_REPO_OVERRIDE. Saved in "
                                    "{path}.",
        "bld.settings.repos.empty": "No repository overrides defined.",
        "bld.settings.col.repo": "Name",
        "bld.settings.col.url": "URL",
        "bld.settings.col.variable": "Passed to builds as",
        "bld.settings.repos.name": "Name:",
        "bld.settings.repos.name_hint": "e.g. llama.cpp",
        "bld.settings.repos.url": "URL:",
        "bld.settings.repos.url_hint": "https://...",
        "bld.settings.repos.add": "Add",
        "bld.settings.repos.remove": "Remove selected...",
        "bld.settings.repos.need_both": "Enter a name and a URL.",
        "bld.settings.repos.added": "Added repo override: {name} -> {url} (passed to builds as {variable})",
        "bld.settings.repos.removed": "Removed repo override: {name}",
        "bld.settings.repos.not_found": "Repo {name} not found.",
        "bld.settings.repos.pick": "Choose a repository override in the list first.",
        "bld.settings.repos.credential": "Not added: the URL contains {what} ({url}).\n\nSettings are saved as plain "
                                         "text, so a repository URL never takes a credential. Keep passwords and "
                                         "tokens in the secrets store ({path:act_signin_secrets}) and enter the URL "
                                         "without them.",
        "bld.settings.repos.password": "a password",
        "bld.settings.repos.token": "a token",
        "bld.settings.repos.remove_question": "Remove this repository override?\n\nName: {name}\nURL: {url}\nPassed "
                                              "to builds as: {variable}\nSaved in: {path}\n\nBuilds then use the "
                                              "repository the target's scripts name.",

        # the module wizard (llm-cli module create / module generate-ai --provider --model)
        "bld.wizard.description": "Description:",
        "bld.wizard.description_hint": "Target for {name}",
        "bld.wizard.description_ai": "Written by the framework for a module made with Ditto: it says the module is "
                                     "untested and lists the values Ditto guessed.",
        "bld.field.wizard.description": "Description",
        "bld.wizard.run_label": "For this analysis only:",
        "bld.wizard.run_saved": "(AI settings)",
        "bld.wizard.run_model_hint": "model (empty: the AI settings' one)",
        "bld.wizard.run_tip": "Provider and model for this one analysis; the saved AI settings stay unchanged.",
        "bld.wizard.run_refused": "Not started: {reason}",
        "bld.wizard.run_not_ready": "{provider} is not set up for this analysis. Sign in under "
                                    "{path:act_ditto_settings} or choose another provider.",
        "bld.wizard.pin_failed": "The base image {image} cannot be pinned: {reason} {next}",
        "bld.wizard.pin_title": "Base image chosen by an AI",
        "bld.wizard.pin_question": "An AI chose the base image {image} for this module. Like every module an AI "
                                   "helps with, it is written with the digest this image points at now, so every "
                                   "build uses exactly this image:\n\n{pinned}\n\nSave the module with this image?",
        "bld.wizard.pin_not_saved": "The module was not saved: the base image {image}, which an AI chose, cannot be "
                                    "pinned to its digest ({reason}). {next}",

        # the module wizard's own texts (orchestrator/gui/wizards.py)
        "bld.wizard.ai_info": "Let Ditto analyze your hardware probe.",
        "bld.wizard.ingest_button": "🧠 Deep Ingest (add documentation)",
        "bld.wizard.ingest_tip": "Crawl documentation addresses so Ditto learns about new hardware.",
        "bld.wizard.stop_tip": "End Deep Ingest now: a page that is still arriving is abandoned; pages already stored "
                               "stay.",
        "bld.wizard.stop_name": "Stop Deep Ingest",
        "bld.wizard.name_hint": "e.g. NVIDIA Jetson Orin / Rockchip RK3588",
        "bld.wizard.sdk_hint": "e.g. CUDA, RKNN, OpenVINO",
        "bld.wizard.custom_image_hint": "e.g. ubuntu:24.04, or an image pinned by digest (name@sha256:...)",
        "bld.wizard.autofill": "Fill in from the probe result",
        "bld.wizard.autofill_done": "✅ Values filled in from the probe.",
        "bld.wizard.autofill_failed": "❌ The probe file cannot be read: {reason}",
        "bld.wizard.autofill_missing": "⚠️ No probe file found. Run the hardware probe first.",
        "bld.wizard.flags_note": "Used by the cross build of the board package (the config stage), before the plan "
                                 "from the board's probe, which wins where both set something; the device runtime "
                                 "only notes them.",
        "bld.wizard.quant_label": "Quantization logic (convert stage):",
        "bld.wizard.quant_hint": "Optional: bash 'case' branches for the convert stage (modules/convert_module.sh; "
                                 "review AI output carefully)",
        "bld.wizard.setup_label": "Build-time setup:",
        "bld.wizard.setup_hint": "Optional: commands the source stage runs once before converting (as the "
                                 "unprivileged build user, without network), e.g. exporting SDK variables; what they "
                                 "export reaches the later stages",
        "bld.wizard.formats_label": "Output formats (template variables):",
        "bld.wizard.dependencies_label": "Dependencies of the SDK and toolchain (YAML):",
        "bld.wizard.dependencies_propose": "Ditto: Propose Dependencies",
        "bld.wizard.dependencies_propose_tip": "Ditto reads what the SDK and toolchain need from the imported probe and the crawled vendor documentation. A name, a version or a hash that the cited source does not say is named as a gap, not made into an entry. You check every entry before the module is made; nothing is installed.",
        "bld.wizard.dependencies_failed": "Ditto could not propose the dependencies:\n{reason}",
        "bld.wizard.dependencies_hint": "- name: libusb-1.0-0\n  version: 2:1.0.26-1\n  kind: system_package\n  origin: distribution\n  source: template\n  check: [dpkg, -s, libusb-1.0-0]\n(a list; empty: none. A system package becomes a pinned apt package and a pip package a hash-checked wheel of the build image; a vendor file waits for your own licence acceptance)",
        "bld.deps.title": "Dependencies of this module",
        "bld.deps.check": "Check",
        "bld.deps.check_tip": "Asks each entry's check on this computer: there, missing or waiting for your yes. Nothing is installed; a system or pip package is a pinned step of the module's build image.",
        "bld.deps.checking": "Checking...",
        "bld.deps.invalid": "The dependencies of target.yml are not valid: {reason}",
        "bld.deps.summary": "{n} entries: {present} there, {missing} missing, {waiting} waiting for your yes, {gaps} without a source.",
        "bld.deps.state.present": "there",
        "bld.deps.state.missing": "missing",
        "bld.deps.state.waiting": "waits for your yes",
        "bld.deps.state.board": "on the board (the pre-flight check)",
        "bld.deps.state.unchecked": "no check given",
        "bld.deps.state.unknown": "not checked yet",
        "bld.deps.gap": "a gap, it has no source",
        "bld.wizard.formats_hint": "Optional, YAML: a list of formats, each a preset (gguf, rknn, rkllm) or its "
                                   "values: id, label, converter (command: the vendor's program in the image by its "
                                   "absolute path; args: words with {input} {output} {quant} {model_name}), input "
                                   "(hf, onnx, gguf), output_extension, quantizations, default_quantization, "
                                   "runtime_libraries (name, version, image_path, redistributable, source_url), "
                                   "board_paths, sdk, vendor_files, quantize_on (cpu or gpu), gpu_memory (model or "
                                   "layer). Empty: GGUF. No stage code: the template's "
                                   "stages call the declared converter.",
        "bld.wizard.summary_formats": "Output formats: {formats}",
        "bld.wizard.attach": "Attach the knowledge crawled for this target (Deep Ingest, privacy scrub applied)",
        "bld.wizard.attach_tip": "Only pages crawled in this wizard are attached, never the rest of your knowledge "
                                 "base.",
        "bld.wizard.export": "Export for the community after creating (a scrubbed, signed pack for a pull request)",
        "bld.wizard.summary": "[SUMMARY]\nModule name:  {name}\nArchitecture: {arch}\nSDK:          {sdk}\n\n"
                              "[DOCKER]\nBase image:   {base}\nPackages:     {packages}\n\n[COMPILER]\n"
                              "CPU flags:    {cpu}\nCMake flags:  {cmake}\n\n[LOGIC] (becomes part of the generated "
                              "scripts: review it)\nQuantization logic:\n{quant}\n\nSetup commands:\n{setup}\n",
        "bld.wizard.default": "(default)",
        "bld.wizard.none": "(none)",
        "bld.wizard.no_framework": "The framework is not linked to this window.",
        "bld.wizard.no_rag": "The local knowledge base is not active. Turn it on in the AI settings first.",
        "bld.wizard.no_dialog": "This window is not available.",
        "bld.wizard.crawl_start": "Starting the crawl of {n} addresses...",
        "bld.wizard.crawl_error_title": "Deep Ingest error",
        "bld.wizard.crawl_error": "❌ Error: {reason}",
        "bld.wizard.parsing": "Reading the probe...",
        "bld.wizard.probe_empty": "The file holds no probe values.",
        "bld.wizard.probe_loaded": "Hardware profile loaded.\nArchitecture: {arch}\nSuggested SDK: {sdk}",
        "bld.wizard.probe_failed": "The probe file cannot be read:\n{reason}",
        "bld.wizard.ai_error_title": "AI error",
        "bld.wizard.no_ditto": "The AI assistant (Ditto) is not available.",
        "bld.wizard.ai_unexpected": "Unexpected error: {reason}",
        "bld.wizard.ai_not_json": "The AI answer is not a JSON object.",
        "bld.wizard.ai_unknown_arch": "Unknown architecture '{arch}': please choose one.",
        "bld.wizard.ai_filled": "Values filled in from the AI analysis.\nReview them on the next pages, especially "
                                "the shell code.",
        "bld.wizard.create_failed": "The module was not created:\n{reason}",
        "bld.wizard.private_moved": "{count} value(s) private to this computer were taken out of the module and written to {where}: {names}. The module holds ${{NAME}} in their place, so a pack of it carries none.",
        # the "edit all files" step (orchestrator/gui/module_edit.py, Core/module_edit.py)
        "bld.edit.form": "Edit all files",
        "bld.edit.page": "Edit all files",
        "bld.edit.page.sub": "The module is made but not saved yet. Finish its stage modules, target.yml and "
                             "Dockerfile by hand: the diff shows every change, and Finish saves the module only when "
                             "every check passes. The framework's stage runner is not among the files.",
        "bld.edit.title": "Edit Files: {target}",
        "bld.edit.intro": "The files of {target}: the stage modules, target.yml and the Dockerfile (never the stage "
                          "runner). The diff shows every change against the saved files; Save writes them only when "
                          "every check passes.",
        "bld.edit.text": "Text",
        "bld.edit.diff": "Diff",
        "bld.edit.changed": "{name} (changed)",
        "bld.edit.check": "Run the Checks",
        "bld.edit.apply": "Apply a Diff...",
        "bld.edit.reset": "Undo My Changes to This File",
        "bld.edit.save": "Save",
        "bld.edit.no_changes": "No file changed.",
        "bld.edit.checks_ok": "Every check passed.",
        "bld.edit.checks_failed": "A check failed, so the module cannot be saved like this:\n{problems}",
        "bld.edit.refused_title": "Not saved",
        "bld.edit.refused": "The module was not saved: a check failed.\n{problems}",
        "bld.edit.make_failed": "The module's files could not be made:\n{reason}\nGo back and change the pages.",
        "bld.edit.remade": "The pages changed, so the module's files were made again; the edits made before are "
                           "gone.",
        "bld.edit.remade_finish": "The pages changed since the files were made, so they were made again (the edits "
                                  "made before are gone). Check them and click Finish again.",
        "bld.edit.apply_title": "Apply a diff",
        "bld.edit.patch": "Add llama.cpp Patch...",
        "bld.edit.patch_title": "Add a patch of llama.cpp",
        "bld.edit.patch_failed": "The patch was not added:\n{reason}",
        "bld.edit.remove_patch": "Remove Patch",
        "bld.edit.port": "Take Over a Fork...",
        "bld.edit.port.title": "Take over a fork of llama.cpp",
        "bld.edit.port.pick": "The variant of Ditto's archive whose changes this module is to be built with:",
        "bld.edit.port.none": "Ditto's archive has no variant that comes from a fork of llama.cpp.",
        "bld.edit.port.running": "The changes of {fork} are being brought to llmcf's version of llama.cpp...",
        "bld.edit.port.failed": "The fork was not taken over:\n{reason}",
        "bld.edit.port.done": "The changes of {fork} are in the patch {name}, brought to llama.cpp {version}. Nothing "
                              "is saved yet: review the diff first.",
        "bld.edit.port.solved": "Ditto wrote the lines in {file}; check them: {reason}",
        "bld.edit.port.left_out": "Left out, because no build uses them: {files}",
        "bld.edit.apply_failed": "The diff was not applied:\n{reason}",
        "bld.edit.saved": "Saved: {files}",
        "bld.edit.open_failed": "The files of {target} cannot be opened:\n{reason}",
        "bld.edit.field.proposal": "Proposal (a unified diff)",
        "bld.edit.variables": "Template variables (the module's output formats, YAML). Change a value here and "
                              "apply it: the files that hold the variables are made anew from the template and "
                              "shown in the diff; the files below are the fallback.",
        "bld.edit.variables_apply": "Apply the Variables",
        "bld.edit.variables_failed": "The variables were not taken:\n{reason}",
        "bld.edit.variables_changed": "The variables changed: {files}",
        "bld.edit.field.variables": "Template variables (the output formats, YAML)",
        "bld.local.title": "Private values of this module (the module holds ${NAME}; the values stay on this "
                           "computer in your own file and are never in a pack)",
        "bld.local.add": "Add a Value...",
        "bld.local.change": "Change the Value...",
        "bld.local.show": "Show the Value",
        "bld.local.remove": "Remove the Value",
        "bld.local.name": "Name of the value (LOCAL_ and capital letters, digits or _):",
        "bld.local.value": "Value of {name} (it stays on this computer):",
        "bld.local.hidden": "(hidden)",
        "bld.local.shown": "{name} = {value}",
        "bld.local.refused": "The value was not taken:\n{reason}",
        "bld.local.confirm_remove": "Remove the value {name}? A module that still holds it stops at it in its next "
                                    "build (unbound variable).",
        "bld.targets.edit": "Edit Files...",
        "bld.targets.col.test": "Build test",
        "bld.test.shipped": "- (shipped)",
        "bld.test.tested": "tested: build {build} passed on {date} (llmcf {version})",
        "bld.test.rework": "needs rework: build {build} failed{where} on {date}",
        "bld.test.rework_where": " in stage {stage}",
        "bld.test.waiting": "; a repair proposal waits",
        "bld.test.changed": "untested: changed since build {build}",
        "bld.test.not_built": "untested: not built yet",
        "bld.test.tip": "Build test: {line}",
        "bld.repair.error": "Error: {error}",
        "bld.repair.proposal": "Proposal ({by}): {summary}",
        "bld.repair.cause": "Cause: {cause}",
        "bld.repair.step": "Step for you (nothing is run): {step}",
        "bld.repair.check": "Check: {problem}",
        "bld.repair.log": "End of the failed build's log:",
        "bld.repair.propose": "Propose a Repair from the Log",
        "bld.repair.undo": "Undo the Proposal",
        "bld.repair.proposing": "The self-healing analysis reads the log (the pattern library, then Ditto) ...",
        "bld.repair.none": "No repair was proposed:\n{reason}",
        "bld.repair.no_diff": "The analysis names no change to the module's files. {cause}\n\nStep for you "
                              "(nothing is run): {step}",
        "bld.repair.applied": "The proposal of {by} is applied to the files (see the diff): {summary}. Check it and "
                              "save it, or undo it; nothing is saved without you.",
        "bld.repair.retry_title": "Build again",
        "bld.repair.retry": "The repair is saved; {target} stays untested until a build passes. Start the failed "
                            "build again with its settings?",
        "bld.repair.retry_cli": "The repair is saved; {target} stays untested until a build passes. Build it again "
                                "in the Builder with the failed build's settings: {settings}",
        "bld.form.row_add": "Add a Row",
        "bld.form.row_remove": "Remove the Row",
        "bld.form.new_format": "(a new format)",
        "bld.form.add": "Add the Format",
        "bld.form.remove": "Remove the Format",
        "bld.form.yaml": "YAML (advanced)",
        "bld.form.yaml_tip": "The same values as YAML text; leaving this view fills the form from it.",
        "bld.form.capacity.checking": "This computer: checking how large a model it can make in this format...",
        "bld.form.capacity.size": "This computer can make this format from models up to about {size} parameters "
                                  "(set by {limit}).",
        "bld.form.capacity.any": "This computer can make this format from models of every size the check covers "
                                 "(up to 10 trillion parameters).",
        "bld.form.capacity.none": "This computer cannot make this format: {limit} is not enough even for a model of "
                                  "0.1 billion parameters.",
        "bld.form.capacity.unknown": "This computer: unknown, its hardware probe could not be read.",
        "bld.form.capacity.why": " Why: {reason}",
        "bld.form.capacity.probe": "Probe This Computer...",
        "bld.form.capacity.probe_ask": "Probe this computer now?\n\nThe probe reads this computer's memory and its "
                                       "GPUs (with their drivers, through tools such as nvidia-smi or rocm-smi). "
                                       "Nothing is installed or changed, and nothing leaves this computer. Then each "
                                       "format shows how large a model this computer can make in it.",
        "bld.form.capacity.probe_failed": "The probe of this computer failed again: {reason}",
        "bld.form.capacity.layer": " The graphics memory of a calibration layer by layer follows the model's layer "
                                   "size, not its parameter count: it is checked before the build.",
        "bld.form.capacity.exact": " Before a build the exact model is checked again.",
        "bld.form.capacity.disk": "the free disk space",
        "bld.form.capacity.memory": "the memory for the conversion",
        "bld.form.capacity.gpu": "the graphics memory",
        "bld.form.capacity.billion": "{n} billion",
        "bld.form.none": "No format of its own: the module builds GGUF. Add a format for the hardware's own "
                         "conversion.",
        "bld.form.summary": "{n} format(s); {bad} with a check that fails (the reason stands under its field).",
        "bld.form.yaml_unreadable": "The YAML is not a list of formats, so the form cannot show it: {reason}",
        "bld.form.proposed": "Ditto: {value} ({source}, confidence {confidence}): {reason}",
        "bld.form.gap": "Ditto: left empty, {reason}",
        "bld.form.required": "Required.",
        "bld.wizard.formats_propose": "Ditto: Propose the Values",
        "bld.wizard.formats_propose_tip": "Ditto reads the values of the format(s) from the imported probe and the "
                                          "crawled vendor documentation; each value shows its source and "
                                          "confidence, and what it cannot read stays empty.",
        "bld.wizard.formats_no_probe": "Import the board's probe first (on the first page): Ditto reads the values "
                                       "from it and from the crawled vendor documentation.",
        "bld.wizard.formats_proposed": "Ditto proposed the values of the output formats: each shows its source and "
                                       "confidence beside its field. Check them and fill the gaps; nothing is made "
                                       "before you click Finish.",
        "bld.wizard.formats_failed": "Ditto could not propose the values of the output formats:\n{reason}",
        "bld.targets.vendor": "Vendor Files...",
        "bld.targets.delete": "Delete Module...",
        "bld.targets.delete.tip": "Deletes the selected module of your own: its folder and the file of its private "
                                  "values, after the exact list. A target the framework ships or one installed from a "
                                  "pack cannot be deleted here.",
        "bld.delete.title": "Delete module {target}",
        "bld.delete.intro": "This is exactly what goes: the module's folder and the file of its private values (the "
                            "number of values is shown, never a value). The records and files of builds stay.",
        "bld.delete.refused": "{target} cannot be deleted:\n{reason}",
        "bld.delete.done": "The module {target} is deleted ({count} item(s)).",
        "bld.delete.failed": "The module {target} was not deleted:\n{reason}",
        "bld.vendor.title": "Vendor files of {target}",
        "bld.vendor.intro": "Files the target's formats need that may not be passed on. The framework never ships "
                            "them: you "
                            "read the licence and accept it yourself, download the file on the vendor's page and give "
                            "it here; it is checked by its sha256 and kept in your own vendor store, never in a "
                            "module, pack, package or preload.",
        "bld.vendor.none": "{target} names no vendor file.",
        "bld.vendor.col.name": "File",
        "bld.vendor.col.format": "Format",
        "bld.vendor.col.for": "For",
        "bld.vendor.col.sha": "Published sha256",
        "bld.vendor.col.accepted": "Licence accepted",
        "bld.vendor.col.store": "In your store",
        "bld.vendor.yes": "yes",
        "bld.vendor.no": "no",
        "bld.vendor.fetch": "Show the Licence and Fetch...",
        "bld.vendor.add": "Add the File...",
        "bld.vendor.open_page": "Open the Download Page",
        "bld.vendor.download": "Download It Now",
        "bld.vendor.licence_title": "Licence of {name}",
        "bld.vendor.accept_tick": "I have read this licence and accept it myself.",
        "bld.vendor.accept": "Accept",
        "bld.vendor.accepted": "Your acceptance of the licence of {name} is recorded. Download the file on the "
                               "vendor's page and give it with Add the File...",
        "bld.vendor.accepted_direct": "Your acceptance of the licence of {name} is recorded. Download It Now fetches "
                                      "the pinned file from the vendor's server.",
        "bld.vendor.confirm_sha": "The vendor publishes no sha256 for {name}. The file you gave has the sha256\n"
                                  "{sha256}\nIs it the file you downloaded from the vendor's page? Later builds check "
                                  "this sha256.",
        "bld.vendor.added": "{name} is in your vendor store (sha256 {sha256}).",
        "bld.vendor.refused": "{reason}",
        "bld.vendor.pick": "Select a vendor file first.",
        "bld.repair.ask_title": "The module needs rework",
        "bld.repair.ask": "The build failed in the module {target}, which is now marked for rework. Open its files "
                          "with the error to repair it (by hand, or from a proposal made from its log)?",
        "bld.repair.module_line": "Module {target}: {line}",
    },
    "de": {
        # die Speicherschätzung vor einem Build (Core/memory_estimate.py): die Zeile im Builder
        "mem.line": "Speicherschätzung für {board}: etwa {need} MB nötig ({parts}) von {ram} MB ({source}): "
                    "{verdict}. {uncertainty}",
        "mem.part.weights": "Gewichte etwa {mb} MB in {quant}",
        "mem.part.server": "Puffer des Servers etwa {mb} MB",
        "mem.part.kv": "KV-Cache etwa {mb} MB für {ctx} Token ({kv})",
        "mem.source.probe": "die Probe des Boards",
        "mem.source.max": "der größte Speicher, mit dem ein {board} kommt",
        "mem.probe_hint": "; eine Hardware-Probe des Boards nennt seinen eigenen",
        "mem.verdict.fits": "passt",
        "mem.verdict.tight": "knapp: wenig Platz bleibt für das System und einen längeren Kontext",
        "mem.verdict.does_not_fit": "passt nicht: Es läuft nur mit Swap und viel langsamer, wenn überhaupt; deine "
                                    "Wahl (der Build wird nicht angehalten), oder wähle ein kleineres Modell oder "
                                    "eine kleinere Quantisierung",
        "mem.uncertainty.per_tensor": "Eine Schätzung aus der Form des Modells und den Regeln von llama.cpp für "
                                      "diesen Typ (meist auf wenige Prozent an der Datei); der Benchmark auf dem "
                                      "Board misst, was wirklich passt.",
        "mem.uncertainty.parameters": "Eine grobe Schätzung aus der Parameterzahl und den Bits je Gewicht des Typs: "
                                      "Embeddings und Ausgabe behalten mehr Bits, die Datei eines kleinen Modells "
                                      "kann also bis zu einem Drittel größer sein; der Benchmark auf dem Board misst, "
                                      "was wirklich passt.",
        "mem.unknown": "Speicherschätzung für {board}: unbekannt ({reason}).",
        "mem.reason.no_shape": "die Größe des Modells ist vor dem Build nicht bekannt",
        "mem.reason.no_quantization": "keine Quantisierung gewählt",
        "mem.reason.unknown_type": "die Größe dieses Typs kennt die Schätzung nicht",
        "mem.reason.no_parameters": "die Parameterzahl des Modells ist vor dem Build nicht bekannt",
        "mem.reason.no_memory": "der Speicher von {board} ist nicht bekannt: keine Hardware-Probe des Boards und kein "
                                "größter Speicher in seinem Target",
        "mem.estimating": "Speicherschätzung: lese die Größe des Modells ...",
        "bld.builder.start": "🚀 Build-Pipeline starten",
        "bld.flags.title": "CMake-Optionen des Moduls",
        "bld.flags.allow": "Diese Optionen erlauben",
        "bld.flags.standard": "Die Standard-Flags nehmen",
        "bld.flags.remember": "Diese Entscheidung für diese Modulversion merken",
        "bld.flags.cancelled": "Nichts wurde gestartet: keine Entscheidung zu den CMake-Optionen des Moduls.",
        # die Prüfung vor dem Build
        "bld.preflight.button": "Prüfung vor dem Build",
        "bld.preflight.tip": "Vergleicht die Hardware-Probes mit dem, was dieser Build braucht (den NVIDIA-Treiber "
                             "dieses Computers bei einem GPU-Build, NPU-Treiber und Runtime des Boards bei einem "
                             "NPU-Format), ohne etwas zu starten (build preflight der CLI)",
        "bld.preflight.title": "Prüfung vor dem Build",
        "bld.preflight.question": "{lines}\n\nDieser Build kann so nicht gelingen. Nur du kannst ihn trotzdem "
                                  "starten, für diesen einen Build; das wird in den Warnungen des Builds vermerkt.",
        "bld.preflight.anyway": "Trotzdem bauen",
        "bld.preflight.continue_anyway": "Trotzdem fortsetzen",
        "bld.preflight.cancelled": "Nichts wurde gestartet: Die Prüfung vor dem Build hat den Build angehalten.",
        # Offline-Modus: ein Modell, das nicht auf diesem Computer ist
        "bld.offline.not_here": "Der Offline-Modus ist an, deshalb wird {repo} nicht von Hugging Face geladen, und "
                                "es ist nicht auf diesem Computer.",
        "bld.offline.pinned.title": "Das Rezept nennt einen anderen Commit",
        "bld.offline.pinned.question": "Das Rezept baut {repo} mit Commit {pinned}, die Kopie auf diesem Computer ist "
                                       "aber Commit {here}. Offline lässt sich das Rezept selbst nicht bauen. Soll "
                                       "stattdessen die Kopie hier mit diesen Einstellungen gebaut werden, als dein "
                                       "eigener Build ohne das Rezept?",
        "bld.offline.none.person": "Auf diesem Computer ist noch kein Modell: Wähle eine eigene Modelldatei oder "
                                   "einen Modellordner, oder schalte den Offline-Modus aus, um es zu laden.",
        "bld.offline.none.ai": "Auf diesem Computer ist noch kein Modell: Die Person fügt eine Modelldatei oder einen "
                               "Modellordner hinzu (oder schaltet den Offline-Modus aus).",
        "bld.offline.here": "Modelle, die schon auf diesem Computer sind:",
        "bld.offline.use.person": "Nimm eins davon (sein Label oder seinen Pfad), oder wähle eine eigene Modelldatei "
                                  "oder einen Modellordner.",
        "bld.offline.use.ai": "Nimm eines dieser Labels als Modell.",
        "bld.offline.where.models_folder": "im Modellordner",
        "bld.offline.where.folder": "in einem Ordner, den du mit der KI teilst",
        "bld.offline.where.build_cache": "von einem früheren Build geladen, Commit {commit}",
        "bld.offline.where.earlier_build": "die Eingabe eines früheren Builds",
        "bld.offline.where.model_archive": "aus einem eingelesenen Modell-Archiv, Commit {commit}",
        "bld.offline.title": "Modell nicht auf diesem Computer",
        "bld.offline.col.label": "Label",
        "bld.offline.col.where": "Ort",
        "bld.offline.col.path": "Pfad",
        "bld.offline.file": "Datei wählen...",
        "bld.offline.folder": "Ordner wählen...",
        "bld.offline.use": "Gewähltes Modell nehmen",
        "bld.offline.cancel": "Abbrechen",
        "bld.offline.pick": "Wähle zuerst ein Modell in der Liste, oder eine eigene Datei oder einen Ordner.",
        "bld.offline.ask": "Modell (ein Label oder Pfad aus der Liste; leer bricht ab)",
        "bld.offline.not_a_choice": "Das ist weder ein Label aus der Liste noch eine vorhandene Modelldatei oder ein "
                                    "Modellordner.",
        "bld.offline.no_terminal": "Ohne Terminal wird nichts gefragt: Starte es noch einmal mit --model <Label oder "
                                   "Pfad>.",
        "bld.menu": "Build",
        "bld.menu.targets": "Targets…",
        "bld.menu.history": "Build-Verlauf…",
        "bld.menu.settings": "Einstellungen…",
        "bld.menu.deps": "Build-Abhängigkeiten…",

        "bld.deps.title": "Build-Abhängigkeiten",
        "bld.deps.intro": "Was eine CMake-Option eines Moduls während des Builds herunterladen würde, wird stattdessen "
                          "vorher geholt: gepinnt, wie llama.cpp es angibt, gegen die sha256 vom ersten Holen geprüft "
                          "und schreibgeschützt in den Build eingebunden. Im Offline-Modus wird nur genommen, was im "
                          "Cache ist.",
        "bld.deps.col.name": "Name",
        "bld.deps.col.needed": "Gebraucht von",
        "bld.deps.col.source": "Quelle",
        "bld.deps.col.pin": "Pin",
        "bld.deps.col.cache": "Im Cache",
        "bld.deps.col.sha": "sha256",
        "bld.deps.fetch": "Holen",
        "bld.deps.delete": "Löschen…",
        "bld.deps.close": "Schließen",
        "bld.deps.yes": "ja, {size}",
        "bld.deps.no": "nein",
        "bld.deps.fetching": "{name} wird von {source} geholt…",
        "bld.deps.fetched": "{name} ist im Cache (sha256 {sha}…).",
        "bld.deps.none": "Keine Build-Abhängigkeit ist im Cache.",
        "bld.deps.deleted": "Gelöscht: {count}.",

        "bld.targets.title": "Targets",
        "bld.targets.intro": "Alle Hardware-Targets dieser Installation ({n}). Die ID ist der Wert für --target. Ein "
                             "Target ohne Fähigkeiten baut jedes Format, aber seine Boards, Formate und "
                             "Quantisierungen werden vor einem Build nicht geprüft. Targets-Ordner: {path}",
        "bld.targets.empty": "Keine Targets gefunden. Targets-Ordner: {path}",
        "bld.targets.col.id": "ID (--target)",
        "bld.targets.col.name": "Name",
        "bld.targets.col.arch": "Architektur",
        "bld.targets.col.boards": "Boards",
        "bld.targets.col.formats": "Formate",
        "bld.targets.col.support": "Unterstützungsgrad",
        "bld.targets.none_declared": "- (keine Fähigkeiten angegeben)",
        "bld.targets.invalid": "- (Fähigkeiten-Block ungültig: „Target prüfen“ nennt jeden Fehler)",
        "bld.targets.check": "Target prüfen",
        "bld.targets.reload": "Neu laden",
        "bld.targets.boards": "Boards...",
        "bld.targets.boards_title": "Boards von {id}",
        "bld.targets.boards_invalid": "Die Optimierungsprofile oder Benchmarks von {id} sind ungültig; „Target "
                                      "prüfen“ nennt den Grund.",
        "bld.board.profile": "Profil: zuerst {quants}; {memory}; Optimierung {level}. Benchmark: {bench}",
        "bld.board.no_bench": "keiner erfasst",
        "bld.board.sizes.tip": "Modellgrößen: {text}",
        "bld.board.variant.tip": "{chip} hat kein eigenes Profil: Wer ihn wählt, wählt {board}.\nGrund: {reason}",
        "bld.board.variant.source": "Quelle: {source}",
        "bld.board.variant.log": "Board {chip}: kein eigenes Profil, gebaut als {board}. {reason}",
        "bld.targets.pick": "Wähle zuerst ein Target in der Liste.",
        "bld.targets.unavailable": "Die Target-Liste ist nicht verfügbar: {reason}",

        "bld.check.title": "Target prüfen",
        "bld.check.valid": "Target „{id}“ ist gültig ({boards} Boards, Formate: {formats}).",
        "bld.check.old_format": "{count} Einträge im alten Format wurden übergangen: {names}",
        "bld.check.invalid": "Target „{id}“: sein Fähigkeiten-Block ist ungültig:",
        "bld.check.error_line": "{field}: {message}",
        "bld.check.no_caps": "Target „{id}“ lädt, gibt aber keine Fähigkeiten an: Boards, Formate und "
                             "Quantisierungen werden vor einem Build nicht geprüft. Ergänze einen Block "
                             "„capabilities:“ (siehe targets/Rockchip/target.yml).",
        "bld.check.not_found": "Target „{name}“ nicht gefunden (oder seine target.yml lässt sich nicht lesen; siehe "
                               "das Log).",
        "bld.check.unavailable": "Der Target-Manager ist nicht verfügbar.",
        "bld.check.after_create": "Prüfung des neuen Targets:",
        "bld.check.after_install": "Prüfung des installierten Targets:",

        "bld.builder.targets": "Targets…",
        "bld.builder.targets.tip": "Alle Targets mit ID, Boards, Formaten und Unterstützungsgrad "
                                   "({path:act_build_targets})",
        "bld.builder.check": "Target prüfen",
        "bld.builder.check.tip": "Prüft, ob das gewählte Target lädt und sein Fähigkeiten-Block dem Schema entspricht",
        "bld.builder.no_target": "Wähle zuerst ein Target.",
        "bld.builder.no_caps": "Dieses Target gibt keine Fähigkeiten an: jedes Format wird angeboten, und seine "
                               "Boards, Formate und Quantisierungen werden vor einem Build nicht geprüft.",
        "bld.builder.invalid_caps": "Der Fähigkeiten-Block dieses Targets ist ungültig („Target prüfen“ nennt jeden "
                                    "Fehler): jedes Format wird angeboten, und seine Boards, Formate und "
                                    "Quantisierungen werden vor einem Build nicht geprüft.",
        "bld.builder.priority": "Priorität:",
        "bld.builder.priority.tip": "Die Build-Warteschlange ordnet danach; ein fehlgeschlagener kritischer Build "
                                    "beendet die ganze Pipeline.",
        "bld.builder.priority.low": "Niedrig",
        "bld.builder.priority.normal": "Normal",
        "bld.builder.priority.high": "Hoch",
        "bld.builder.priority.urgent": "Dringend",
        "bld.builder.priority.critical": "Kritisch (ein fehlgeschlagener Build beendet die Pipeline)",

        "bld.history.title": "Build-Verlauf",
        "bld.history.intro": "Alle auf diesem Computer aufbewahrten Builds und alle noch wartenden Anfragen, egal wo "
                             "sie gestartet wurden (GUI, CLI, MCP-Server), die neuesten zuerst: {n} Einträge. "
                             "Build-Protokolle: {path}",
        "bld.history.empty": "Keine Builds in {path} gefunden.",
        "bld.history.col.request": "Anfrage",
        "bld.history.col.build": "Build",
        "bld.history.col.status": "Status",
        "bld.history.col.progress": "Fortschritt",
        "bld.history.col.target": "Target",
        "bld.history.col.format": "Format",
        "bld.history.col.quantization": "Quantisierung",
        "bld.history.col.model": "Modell",
        "bld.history.col.started": "Gestartet",
        "bld.history.col.where": "Wo",
        "bld.history.details": "Details anzeigen",
        "bld.history.refresh": "Aktualisieren",
        "bld.history.pick": "Wähle zuerst einen Build in der Liste.",
        "bld.history.not_found": "Build „{id}“ nicht in {path} gefunden.",
        "bld.history.proposals": "KI-Clients haben Korrekturen für {n} fehlgeschlagene(n) Build(s) vorgeschlagen; die "
                                 "Details von {request} zeigen sie.",
        "bld.history.details_title": "Build {id}",
        "bld.history.request_header": "Anfrage",
        "bld.history.attempt_header": "Versuch {n}",
        "bld.history.owner_person": "die Person",
        "bld.history.error_line": "Fehler: {error}",
        "bld.history.interrupted_request": "Der Prozess, der diese Anfrage ausgeführt hat, wurde beendet, bevor sie "
                                           "fertig war.",
        "bld.history.awaiting": "Wartet auf eine Entscheidung über einen Selbstheilungs-Vorschlag im Programm "
                                "{program}, das sie gestartet hat.",
        "bld.history.interrupted_build": "Der Prozess, der diesen Build ausgeführt hat, wurde beendet, bevor der "
                                         "Build fertig war.",
        "bld.history.proposal_header": "Korrekturvorschlag {id} (KI-generiert), vorgeschlagen von {who}",
        "bld.history.proposal_summary": "Zusammenfassung: {text}",
        "bld.history.proposal_cause": "Ursache: {text}",
        "bld.history.proposal_step": "Manueller Schritt ({where}, vom Framework nicht ausgeführt): {text}",
        "bld.history.proposal_confidence": "Sicherheit: {value}",
        "bld.history.status_hint": "Details: {path:act_build_history}",
        "bld.history.interrupted": "Fortsetzen oder löschen...",
        "bld.history.logs": "Logs...",
        "bld.logs.title": "Build-Logs",
        "bld.logs.intro": "Das vollständige Log jedes beendeten Builds, Geheimnisse geschwärzt, je höchstens 16 MiB. Die "
                          "Logs bleiben, bis sie hier gelöscht werden; das Log eines laufenden Builds steht im Builder.",
        "bld.logs.col.build": "Build",
        "bld.logs.col.request": "Request",
        "bld.logs.col.model": "Modell",
        "bld.logs.col.quantization": "Quantisierung",
        "bld.logs.col.when": "Zuletzt geschrieben (UTC)",
        "bld.logs.col.size": "Größe",
        "bld.logs.total": "{count} Logs, {size} zusammen.",
        "bld.logs.none": "Kein Log eines beendeten Builds ist da.",
        "bld.logs.unreachable": "Die Build-Logs sind gerade nicht lesbar: {reason}",
        "bld.logs.none_matching": "Kein Log eines beendeten Builds passt.",
        "bld.logs.show": "Log anzeigen",
        "bld.logs.show_title": "Log des Builds {id}",
        "bld.logs.delete_selected": "Ausgewählte löschen...",
        "bld.logs.older": "Älter als",
        "bld.logs.older.suffix": " Tage",
        "bld.logs.delete_older": "Ältere löschen...",
        "bld.logs.delete_all": "Alle löschen...",
        "bld.logs.select_first": "Zuerst ein Log in der Liste auswählen.",
        "bld.logs.deleted": "{count} Logs gelöscht oder in den Papierkorb verschoben.",
        "bld.logs.close": "Schließen",
        "bld.interrupted.title": "Unterbrochener Build",
        "bld.interrupted.question": "Dieser Build für {target} hat mit {done} angehalten, die aufbewahrt sind. Den Build "
                                    "fortsetzen (seine fertigen Stufen laufen nicht noch einmal) oder löschen, was er "
                                    "hinterlassen hat?",
        "bld.interrupted.continue": "Fortsetzen",
        "bld.interrupted.delete": "Löschen...",
        "bld.interrupted.later": "Später",
        "bld.interrupted.continued": "Build {id} läuft weiter; der Builder und der Build-Verlauf zeigen seinen Fortschritt.",
        "bld.interrupted.none": "Von diesem Build ist nichts zum Fortsetzen aufbewahrt: Er ist beendet, oder nichts davon "
                                "lässt sich noch einmal nutzen.",
        "bld.interrupted.no_engine": "Die Build-Engine ist nicht verfügbar, also wurde nichts getan.",
        "bld.interrupted.freed": "Jetzt frei: {size}.",
        "bld.field.request": "Anfrage",
        "bld.field.build": "Build",
        "bld.field.status": "Status",
        "bld.field.end": "Ende",
        "bld.field.stage": "Schritt",
        "bld.field.progress": "Fortschritt",
        "bld.field.model": "Modell",
        "bld.field.target": "Target",
        "bld.field.board": "Board",
        "bld.field.format": "Format",
        "bld.field.quantization": "Quantisierung",
        "bld.field.optimization": "Optimierung",
        "bld.field.owner": "Gestartet von",
        "bld.field.where": "Wo",
        "bld.field.started": "Gestartet",
        "bld.field.ended": "Beendet",
        "bld.field.output": "Ausgabeordner",
        "bld.field.statistics": "Statistik",
        "bld.field.process": "Prozess",
        "bld.field.error": "Fehler",

        "bld.settings.title": "Einstellungen",
        "bld.settings.tab.ditto": "Ditto",
        "bld.settings.tab.model": "Sprachmodell",
        "bld.settings.tab.update": "Update",
        "bld.settings.section.ai": "KI-Einstellungen",
        "bld.settings.section.permissions": "Tool-Berechtigungen",
        "bld.settings.section.folders": "Ordner, die die KI nutzen darf",
        "bld.settings.section.runtime": "Lokale Laufzeit",
        "bld.settings.section.context": "Kontextfenster",
        "bld.settings.section.sign_in": "Anmeldung",
        "bld.settings.section.secrets": "Geheimnisse",
        "bld.settings.section.key_storage": "Schlüsselspeicher",
        "bld.settings.model.intro": "Dittos Sprachmodell: die lokale Laufzeit auf diesem Rechner, die Cloud-Anbieter "
                                    "mit ihren Schlüsseln und die Anmeldung. Schlüssel bleiben im verschlüsselten "
                                    "Tresor und werden nie gezeigt.",
        "bld.settings.ai_saved": "Dittos KI-Einstellungen sind gespeichert: {provider}, Modell {model}.",
        "bld.settings.permissions_saved": "Die Tool-Berechtigungen sind gespeichert.",
        "bld.settings.no_registry": "Die Tool-Registry ist nicht verfügbar, darum können die Berechtigungen und Ordner "
                                    "hier nicht gezeigt werden.",
        "bld.settings.tab.effective": "Wirksame Einstellungen",
        "bld.settings.effective.intro": "Jede Einstellung mit ihrem Wert und woher der Wert kommt: die Vorgaben, eine "
                                        "Einstellungsdatei, eine Variable LLM_FRAMEWORK_* oder während des Laufs "
                                        "geändert. Geheimnisse erscheinen als REDACTED. Hier lässt sich nichts "
                                        "ändern.",
        "bld.settings.col.name": "Einstellung",
        "bld.settings.col.value": "Wert",
        "bld.settings.col.source": "Kommt aus",
        "bld.settings.source.default": "Vorgabe",
        "bld.settings.source.environment": "Umgebungsvariable",
        "bld.settings.source.file": "Datei {path}",
        "bld.settings.source.override": "während des Laufs geändert",
        "bld.settings.output_now": "Ausgabeordner für fertige Modelle: {path}",
        "bld.settings.output_folder": "Ausgabeordner…",
        "bld.settings.defaults.title": "Build-Vorgaben (gelten, wenn ein Build keine nennt)",
        "bld.settings.defaults.imatrix": "Importance-Matrix für GGUF-Typen unter 5 Bit je Gewicht",
        "bld.settings.defaults.imatrix_tip": "Ein Typ, der eine braucht, bekommt sie immer, und die eigene Wahl eines "
                                             "Builds gewinnt (Einstellung default_enable_imatrix).",
        "bld.settings.defaults.dataset": "Vorgegebener Kalibriertext:",
        "bld.settings.defaults.dataset_hint": "leer: der mitgelieferte Kalibriertext",
        "bld.settings.defaults.dataset_tip": "Eine Textdatei, ein Name im Datensatz-Ordner oder ein voller Pfad, "
                                             "genutzt für die GGUF-Importance-Matrix und für RKLLM, wenn ein Build "
                                             "keinen Datensatz nennt (Einstellung default_calibration_dataset).",
        "bld.settings.defaults.browse": "Auswählen…",
        "bld.settings.defaults.shipped": "Mitgelieferter Text",
        "bld.settings.defaults.language": "Sprachen des mitgelieferten Texts:",
        "bld.settings.defaults.lang.mixed": "Deutsch, Englisch und Tool-Nutzung",
        "bld.settings.defaults.lang.de": "Deutsch und Tool-Nutzung",
        "bld.settings.defaults.lang.en": "Englisch und Tool-Nutzung",
        "bld.settings.defaults.saved": "Gespeichert: {name}.",
        "bld.settings.defaults.not_saved": "Nicht gespeichert: {reason}",
        "bld.settings.defaults.missing": "Gespeichert, aber {name} gibt es noch nicht: Ein Build, der sie nutzen "
                                         "würde, wird abgelehnt, bis es sie gibt.",
        "bld.settings.tab.repos": "Quell-Repositorys",
        "bld.settings.repos.intro": "Repository-Überschreibungen: Builds erhalten jede als <NAME>_REPO_OVERRIDE. "
                                    "Gespeichert in {path}.",
        "bld.settings.repos.empty": "Keine Repository-Überschreibungen angelegt.",
        "bld.settings.col.repo": "Name",
        "bld.settings.col.url": "URL",
        "bld.settings.col.variable": "An Builds übergeben als",
        "bld.settings.repos.name": "Name:",
        "bld.settings.repos.name_hint": "z. B. llama.cpp",
        "bld.settings.repos.url": "URL:",
        "bld.settings.repos.url_hint": "https://…",
        "bld.settings.repos.add": "Hinzufügen",
        "bld.settings.repos.remove": "Ausgewählte entfernen…",
        "bld.settings.repos.need_both": "Gib einen Namen und eine URL ein.",
        "bld.settings.repos.added": "Repository-Überschreibung hinzugefügt: {name} -> {url} (an Builds übergeben als "
                                    "{variable})",
        "bld.settings.repos.removed": "Repository-Überschreibung entfernt: {name}",
        "bld.settings.repos.not_found": "Repository {name} nicht gefunden.",
        "bld.settings.repos.pick": "Wähle zuerst eine Repository-Überschreibung in der Liste.",
        "bld.settings.repos.credential": "Nicht hinzugefügt: Die URL enthält {what} ({url}).\n\nEinstellungen werden "
                                         "als reiner Text gespeichert, deshalb nimmt eine Repository-URL nie "
                                         "Zugangsdaten auf. Bewahre Passwörter und Tokens im Geheimnisspeicher auf "
                                         "({path:act_signin_secrets}) und gib die URL ohne sie ein.",
        "bld.settings.repos.password": "ein Passwort",
        "bld.settings.repos.token": "ein Token",
        "bld.settings.repos.remove_question": "Diese Repository-Überschreibung entfernen?\n\nName: {name}\nURL: {url}"
                                              "\nAn Builds übergeben als: {variable}\nGespeichert in: {path}\n\n"
                                              "Builds verwenden dann das Repository, das die Skripte des Targets "
                                              "nennen.",

        "bld.wizard.description": "Beschreibung:",
        "bld.wizard.description_hint": "Target for {name}",   # the value written into target.yml (not translated)
        "bld.wizard.description_ai": "Vom Framework geschrieben für ein mit Ditto erstelltes Modul: sie sagt, dass das "
                                     "Modul ungetestet ist, und nennt die Werte, die Ditto geraten hat.",
        "bld.field.wizard.description": "Beschreibung",
        "bld.wizard.run_label": "Nur für diese Analyse:",
        "bld.wizard.run_saved": "(KI-Einstellungen)",
        "bld.wizard.run_model_hint": "Modell (leer: das der KI-Einstellungen)",
        "bld.wizard.run_tip": "Anbieter und Modell für diese eine Analyse; die gespeicherten KI-Einstellungen bleiben "
                              "unverändert.",
        "bld.wizard.run_refused": "Nicht gestartet: {reason}",
        "bld.wizard.run_not_ready": "{provider} ist für diese Analyse nicht eingerichtet. Melde dich unter "
                                    "{path:act_ditto_settings} an oder wähle einen anderen Anbieter.",
        "bld.wizard.pin_failed": "Das Basis-Image {image} lässt sich nicht festlegen: {reason} {next}",
        "bld.wizard.pin_title": "Von einer KI gewähltes Basis-Image",
        "bld.wizard.pin_question": "Eine KI hat für dieses Modul das Basis-Image {image} gewählt. Wie jedes Modul, "
                                   "bei dem eine KI hilft, wird es mit dem Digest geschrieben, auf den dieses Image "
                                   "jetzt zeigt, damit jeder Build genau dieses Image verwendet:\n\n{pinned}\n\n"
                                   "Das Modul mit diesem Image speichern?",
        "bld.wizard.pin_not_saved": "Das Modul wurde nicht gespeichert: Das Basis-Image {image}, das eine KI gewählt "
                                    "hat, lässt sich nicht auf seinen Digest festlegen ({reason}). {next}",

        "bld.wizard.ai_info": "Lass Ditto deine Hardware-Probe auswerten.",
        "bld.wizard.ingest_button": "🧠 Deep Ingest (Doku hinzufügen)",
        "bld.wizard.ingest_tip": "Doku-Adressen crawlen, damit Ditto neue Hardware kennenlernt.",
        "bld.wizard.stop_tip": "Deep Ingest jetzt beenden: Eine Seite, die noch ankommt, wird verworfen; schon "
                               "gespeicherte Seiten bleiben.",
        "bld.wizard.stop_name": "Deep Ingest beenden",
        "bld.wizard.name_hint": "z. B. NVIDIA Jetson Orin / Rockchip RK3588",
        "bld.wizard.sdk_hint": "z. B. CUDA, RKNN, OpenVINO",
        "bld.wizard.custom_image_hint": "z. B. ubuntu:24.04, oder ein per Digest festgelegtes Image (name@sha256:...)",
        "bld.wizard.autofill": "Aus dem Probe-Ergebnis ausfüllen",
        "bld.wizard.autofill_done": "✅ Werte aus der Probe übernommen.",
        "bld.wizard.autofill_failed": "❌ Die Probe-Datei lässt sich nicht lesen: {reason}",
        "bld.wizard.autofill_missing": "⚠️ Keine Probe-Datei gefunden. Lass zuerst die Hardware-Probe laufen.",
        "bld.wizard.flags_note": "Vom Cross-Build des Board-Pakets genutzt (die Config-Stufe), vor dem Plan aus der "
                                 "Probe des Boards, der gewinnt, wo beide etwas setzen; die Geräte-Runtime vermerkt "
                                 "sie nur.",
        "bld.wizard.quant_label": "Quantisierungslogik (Convert-Stufe):",
        "bld.wizard.quant_hint": "Optional: bash-'case'-Zweige für die Convert-Stufe (modules/convert_module.sh; "
                                 "KI-Ausgaben sorgfältig prüfen)",
        "bld.wizard.setup_label": "Einrichtung beim Build:",
        "bld.wizard.setup_hint": "Optional: Befehle, die die Source-Stufe einmal vor dem Konvertieren ausführt (als "
                                 "Build-Benutzer ohne Rechte, ohne Netz), z. B. SDK-Variablen exportieren; was sie "
                                 "exportieren, erreicht die späteren Stufen",
        "bld.wizard.formats_label": "Ausgabeformate (Variablen der Vorlage):",
        "bld.wizard.dependencies_label": "Abhängigkeiten von SDK und Toolchain (YAML):",
        "bld.wizard.dependencies_propose": "Ditto: Abhängigkeiten vorschlagen",
        "bld.wizard.dependencies_propose_tip": "Ditto liest aus der importierten Prüfdatei und der gecrawlten Herstellerdokumentation, was SDK und Toolchain brauchen. Ein Name, eine Version oder ein Hash, den die genannte Quelle nicht nennt, wird als Lücke benannt und nicht zu einem Eintrag. Du prüfst jeden Eintrag, bevor das Modul gemacht wird; es wird nichts installiert.",
        "bld.wizard.dependencies_failed": "Ditto konnte die Abhängigkeiten nicht vorschlagen:\n{reason}",
        "bld.wizard.dependencies_hint": "- name: libusb-1.0-0\n  version: 2:1.0.26-1\n  kind: system_package\n  origin: distribution\n  source: template\n  check: [dpkg, -s, libusb-1.0-0]\n(eine Liste; leer: keine. Ein Systempaket wird ein gepinntes apt-Paket und ein pip-Paket ein per Hash geprüftes Wheel des Build-Images; eine Herstellerdatei wartet auf Deine eigene Lizenzannahme)",
        "bld.deps.title": "Abhängigkeiten dieses Moduls",
        "bld.deps.check": "Prüfen",
        "bld.deps.check_tip": "Fragt die Prüfung jedes Eintrags auf diesem Computer ab: da, fehlt oder wartet auf Dein Ja. Es wird nichts installiert; ein System- oder pip-Paket ist ein gepinnter Schritt des Build-Images des Moduls.",
        "bld.deps.checking": "Prüfe...",
        "bld.deps.invalid": "Die Abhängigkeiten der target.yml sind nicht gültig: {reason}",
        "bld.deps.summary": "{n} Einträge: {present} da, {missing} fehlen, {waiting} warten auf Dein Ja, {gaps} ohne Quelle.",
        "bld.deps.state.present": "da",
        "bld.deps.state.missing": "fehlt",
        "bld.deps.state.waiting": "wartet auf Dein Ja",
        "bld.deps.state.board": "auf dem Board (die Vorabprüfung)",
        "bld.deps.state.unchecked": "keine Prüfung angegeben",
        "bld.deps.state.unknown": "noch nicht geprüft",
        "bld.deps.gap": "eine Lücke, sie hat keine Quelle",
        "bld.wizard.formats_hint": "Optional, YAML: eine Liste von Formaten, jedes eine Vorgabe (gguf, rknn, rkllm) "
                                   "oder seine Werte: id, label, converter (command: das Programm des Herstellers im "
                                   "Image mit absolutem Pfad; args: Wörter mit {input} {output} {quant} "
                                   "{model_name}), input (hf, onnx, gguf), output_extension, quantizations, "
                                   "default_quantization, runtime_libraries (name, version, image_path, "
                                   "redistributable, source_url), board_paths, sdk, vendor_files, quantize_on (cpu "
                                   "oder gpu), gpu_memory (model oder layer). Leer: GGUF. Kein "
                                   "Code der Stufen: Die Stufen der Vorlage rufen den angegebenen Konverter auf.",
        "bld.wizard.summary_formats": "Ausgabeformate: {formats}",
        "bld.wizard.attach": "Das für dieses Target gecrawlte Wissen anhängen (Deep Ingest, Datenschutz-Bereinigung "
                             "angewendet)",
        "bld.wizard.attach_tip": "Nur die in diesem Assistenten gecrawlten Seiten werden angehängt, nie der Rest "
                                 "deiner Wissensbasis.",
        "bld.wizard.export": "Nach dem Erstellen für die Community exportieren (ein bereinigtes, signiertes Paket für "
                             "einen Pull Request)",
        "bld.wizard.summary": "[ÜBERSICHT]\nModulname:    {name}\nArchitektur:  {arch}\nSDK:          {sdk}\n\n"
                              "[DOCKER]\nBasis-Image:  {base}\nPakete:       {packages}\n\n[COMPILER]\n"
                              "CPU-Flags:    {cpu}\nCMake-Flags:  {cmake}\n\n[LOGIK] (wird Teil der erzeugten "
                              "Skripte: prüfe sie)\nQuantisierungslogik:\n{quant}\n\nEinrichtungsbefehle:\n{setup}\n",
        "bld.wizard.default": "(Standard)",
        "bld.wizard.none": "(keine)",
        "bld.wizard.no_framework": "Das Framework ist mit diesem Fenster nicht verbunden.",
        "bld.wizard.no_rag": "Die lokale Wissensbasis ist nicht aktiv. Schalte sie zuerst in den KI-Einstellungen "
                             "ein.",
        "bld.wizard.no_dialog": "Dieses Fenster ist nicht verfügbar.",
        "bld.wizard.crawl_start": "Der Crawl von {n} Adressen startet...",
        "bld.wizard.crawl_error_title": "Fehler bei Deep Ingest",
        "bld.wizard.crawl_error": "❌ Fehler: {reason}",
        "bld.wizard.parsing": "Die Probe wird gelesen...",
        "bld.wizard.probe_empty": "Die Datei enthält keine Probe-Werte.",
        "bld.wizard.probe_loaded": "Hardware-Profil geladen.\nArchitektur: {arch}\nVorgeschlagenes SDK: {sdk}",
        "bld.wizard.probe_failed": "Die Probe-Datei lässt sich nicht lesen:\n{reason}",
        "bld.wizard.ai_error_title": "KI-Fehler",
        "bld.wizard.no_ditto": "Der KI-Assistent (Ditto) ist nicht verfügbar.",
        "bld.wizard.ai_unexpected": "Unerwarteter Fehler: {reason}",
        "bld.wizard.ai_not_json": "Die Antwort der KI ist kein JSON-Objekt.",
        "bld.wizard.ai_unknown_arch": "Unbekannte Architektur '{arch}': bitte wähle eine.",
        "bld.wizard.ai_filled": "Werte aus der KI-Analyse übernommen.\nPrüfe sie auf den nächsten Seiten, vor allem "
                                "den Shell-Code.",
        "bld.wizard.create_failed": "Das Modul wurde nicht erstellt:\n{reason}",
        "bld.wizard.private_moved": "{count} Wert(e), die nur zu diesem Computer gehören, wurden aus dem Modul genommen und nach {where} geschrieben: {names}. Das Modul enthält an ihrer Stelle ${{NAME}}, ein Paket davon enthält also keinen.",
        # the "edit all files" step (orchestrator/gui/module_edit.py, Core/module_edit.py)
        "bld.edit.form": "Alle Dateien bearbeiten",
        "bld.edit.page": "Alle Dateien bearbeiten",
        "bld.edit.page.sub": "Das Modul ist erzeugt, aber noch nicht gespeichert. Stelle seine Stage-Module, die "
                             "target.yml und das Dockerfile von Hand fertig: Der Diff zeigt jede Änderung, und Finish "
                             "speichert das Modul erst, wenn jede Prüfung besteht. Der Stage-Runner des Frameworks ist "
                             "nicht unter den Dateien.",
        "bld.edit.title": "Dateien bearbeiten: {target}",
        "bld.edit.intro": "Die Dateien von {target}: die Stage-Module, die target.yml und das Dockerfile (nie der "
                          "Stage-Runner). Der Diff zeigt jede Änderung gegenüber den gespeicherten Dateien; Speichern "
                          "schreibt sie erst, wenn jede Prüfung besteht.",
        "bld.edit.text": "Text",
        "bld.edit.diff": "Diff",
        "bld.edit.changed": "{name} (geändert)",
        "bld.edit.check": "Prüfungen ausführen",
        "bld.edit.apply": "Diff anwenden...",
        "bld.edit.reset": "Meine Änderungen an dieser Datei zurücknehmen",
        "bld.edit.save": "Speichern",
        "bld.edit.no_changes": "Keine Datei geändert.",
        "bld.edit.checks_ok": "Jede Prüfung bestanden.",
        "bld.edit.checks_failed": "Eine Prüfung ist gescheitert, so lässt sich das Modul nicht speichern:\n{problems}",
        "bld.edit.refused_title": "Nicht gespeichert",
        "bld.edit.refused": "Das Modul wurde nicht gespeichert: Eine Prüfung ist gescheitert.\n{problems}",
        "bld.edit.make_failed": "Die Dateien des Moduls ließen sich nicht erzeugen:\n{reason}\nGeh zurück und ändere "
                                "die Seiten.",
        "bld.edit.remade": "Die Seiten haben sich geändert, also wurden die Dateien des Moduls neu erzeugt; die "
                           "Änderungen von vorher sind weg.",
        "bld.edit.remade_finish": "Die Seiten haben sich geändert, seit die Dateien erzeugt wurden, also wurden sie "
                                  "neu erzeugt (die Änderungen von vorher sind weg). Prüfe sie und klicke noch einmal "
                                  "auf Finish.",
        "bld.edit.apply_title": "Diff anwenden",
        "bld.edit.patch": "llama.cpp-Patch hinzufügen...",
        "bld.edit.patch_title": "Patch für llama.cpp hinzufügen",
        "bld.edit.patch_failed": "Der Patch wurde nicht hinzugefügt:\n{reason}",
        "bld.edit.remove_patch": "Patch entfernen",
        "bld.edit.port": "Fork übernehmen...",
        "bld.edit.port.title": "Fork von llama.cpp übernehmen",
        "bld.edit.port.pick": "Die Variante aus Dittos Archiv, mit deren Änderungen dieses Modul gebaut werden soll:",
        "bld.edit.port.none": "Dittos Archiv hat keine Variante, die aus einem Fork von llama.cpp stammt.",
        "bld.edit.port.running": "Die Änderungen von {fork} werden auf die llama.cpp-Version von llmcf übertragen...",
        "bld.edit.port.failed": "Der Fork wurde nicht übernommen:\n{reason}",
        "bld.edit.port.done": "Die Änderungen von {fork} stehen im Patch {name}, übertragen auf llama.cpp {version}. "
                              "Gespeichert ist noch nichts: Prüfe zuerst den Diff.",
        "bld.edit.port.solved": "Ditto hat die Zeilen in {file} geschrieben; prüfe sie: {reason}",
        "bld.edit.port.left_out": "Weggelassen, weil kein Build sie nutzt: {files}",
        "bld.edit.apply_failed": "Der Diff wurde nicht angewendet:\n{reason}",
        "bld.edit.saved": "Gespeichert: {files}",
        "bld.edit.open_failed": "Die Dateien von {target} lassen sich nicht öffnen:\n{reason}",
        "bld.edit.field.proposal": "Vorschlag (ein Unified Diff)",
        "bld.edit.variables": "Variablen der Vorlage (die Ausgabeformate des Moduls, YAML). Einen Wert hier ändern "
                              "und anwenden: Die Dateien, die die Variablen enthalten, werden aus der Vorlage neu "
                              "erzeugt und im Diff gezeigt; die Dateien darunter sind der Rückweg.",
        "bld.edit.variables_apply": "Variablen anwenden",
        "bld.edit.variables_failed": "Die Variablen wurden nicht übernommen:\n{reason}",
        "bld.edit.variables_changed": "Die Variablen haben geändert: {files}",
        "bld.edit.field.variables": "Variablen der Vorlage (die Ausgabeformate, YAML)",
        "bld.local.title": "Private Werte dieses Moduls (das Modul enthält ${NAME}; die Werte bleiben auf diesem "
                           "Computer in deiner eigenen Datei und sind nie in einem Paket)",
        "bld.local.add": "Wert hinzufügen...",
        "bld.local.change": "Wert ändern...",
        "bld.local.show": "Wert zeigen",
        "bld.local.remove": "Wert entfernen",
        "bld.local.name": "Name des Werts (LOCAL_ und Großbuchstaben, Ziffern oder _):",
        "bld.local.value": "Wert von {name} (er bleibt auf diesem Computer):",
        "bld.local.hidden": "(verborgen)",
        "bld.local.shown": "{name} = {value}",
        "bld.local.refused": "Der Wert wurde nicht übernommen:\n{reason}",
        "bld.local.confirm_remove": "Den Wert {name} entfernen? Ein Modul, das ihn noch enthält, bricht im nächsten "
                                    "Build an dieser Stelle ab (Variable nicht gesetzt).",
        "bld.targets.edit": "Dateien bearbeiten...",
        "bld.targets.col.test": "Build-Test",
        "bld.test.shipped": "- (mitgeliefert)",
        "bld.test.tested": "getestet: Build {build} bestanden am {date} (llmcf {version})",
        "bld.test.rework": "Nacharbeit nötig: Build {build} gescheitert{where} am {date}",
        "bld.test.rework_where": " in Stufe {stage}",
        "bld.test.waiting": "; ein Reparaturvorschlag wartet",
        "bld.test.changed": "ungetestet: geändert seit Build {build}",
        "bld.test.not_built": "ungetestet: noch nicht gebaut",
        "bld.test.tip": "Build-Test: {line}",
        "bld.repair.error": "Fehler: {error}",
        "bld.repair.proposal": "Vorschlag ({by}): {summary}",
        "bld.repair.cause": "Ursache: {cause}",
        "bld.repair.step": "Schritt für dich (nichts wird ausgeführt): {step}",
        "bld.repair.check": "Prüfung: {problem}",
        "bld.repair.log": "Ende des Logs des gescheiterten Builds:",
        "bld.repair.propose": "Reparatur aus dem Log vorschlagen",
        "bld.repair.undo": "Vorschlag zurücknehmen",
        "bld.repair.proposing": "Die Analyse der Selbstheilung liest das Log (die Musterbibliothek, dann Ditto) ...",
        "bld.repair.none": "Es wurde keine Reparatur vorgeschlagen:\n{reason}",
        "bld.repair.no_diff": "Die Analyse nennt keine Änderung an den Dateien des Moduls. {cause}\n\nSchritt für "
                              "dich (nichts wird ausgeführt): {step}",
        "bld.repair.applied": "Der Vorschlag von {by} ist auf die Dateien angewendet (siehe den Diff): {summary}. "
                              "Prüfe und speichere ihn oder nimm ihn zurück; nichts wird ohne dich gespeichert.",
        "bld.repair.retry_title": "Erneut bauen",
        "bld.repair.retry": "Die Reparatur ist gespeichert; {target} bleibt ungetestet, bis ein Build besteht. Den "
                            "gescheiterten Build mit seinen Einstellungen erneut starten?",
        "bld.repair.retry_cli": "Die Reparatur ist gespeichert; {target} bleibt ungetestet, bis ein Build besteht. "
                                "Baue es im Builder mit den Einstellungen des gescheiterten Builds erneut: {settings}",
        "bld.form.row_add": "Zeile hinzufügen",
        "bld.form.row_remove": "Zeile entfernen",
        "bld.form.new_format": "(ein neues Format)",
        "bld.form.add": "Format hinzufügen",
        "bld.form.remove": "Format entfernen",
        "bld.form.yaml": "YAML (erweitert)",
        "bld.form.yaml_tip": "Dieselben Werte als YAML-Text; wer diese Ansicht verlässt, füllt das Formular daraus.",
        "bld.form.capacity.checking": "Dieser Computer: wird geprüft, wie groß ein Modell in diesem Format sein "
                                      "darf ...",
        "bld.form.capacity.size": "Dieser Computer kann dieses Format aus Modellen bis etwa {size} Parametern bauen "
                                  "(begrenzt durch {limit}).",
        "bld.form.capacity.any": "Dieser Computer kann dieses Format aus Modellen jeder Größe bauen, die die "
                                 "Prüfung abdeckt (bis 10 Billionen Parameter).",
        "bld.form.capacity.none": "Dieser Computer kann dieses Format nicht bauen: {limit} reicht nicht einmal für "
                                  "ein Modell mit 0,1 Milliarden Parametern.",
        "bld.form.capacity.unknown": "Dieser Computer: unbekannt, seine Hardware-Probe konnte nicht gelesen werden.",
        "bld.form.capacity.why": " Grund: {reason}",
        "bld.form.capacity.probe": "Diesen Computer prüfen ...",
        "bld.form.capacity.probe_ask": "Diesen Computer jetzt prüfen?\n\nDie Probe liest den Arbeitsspeicher und die "
                                       "GPUs dieses Computers (mit ihren Treibern, über Werkzeuge wie nvidia-smi oder "
                                       "rocm-smi). Nichts wird installiert oder geändert, und nichts verlässt diesen "
                                       "Computer. Danach zeigt jedes Format, wie groß ein Modell sein darf, das "
                                       "dieser Computer darin bauen kann.",
        "bld.form.capacity.probe_failed": "Die Probe dieses Computers ist wieder fehlgeschlagen: {reason}",
        "bld.form.capacity.layer": " Der Grafikspeicher einer Kalibrierung Schicht für Schicht richtet sich nach der "
                                   "Schichtgröße des Modells, nicht nach seiner Parameterzahl: Er wird vor dem Build "
                                   "geprüft.",
        "bld.form.capacity.exact": " Vor einem Build wird das genaue Modell noch einmal geprüft.",
        "bld.form.capacity.disk": "der freie Speicherplatz",
        "bld.form.capacity.memory": "der Arbeitsspeicher für die Konvertierung",
        "bld.form.capacity.gpu": "der Grafikspeicher",
        "bld.form.capacity.billion": "{n} Milliarden",
        "bld.form.none": "Kein eigenes Format: Das Modul baut GGUF. Füge ein Format für die eigene Konvertierung "
                         "der Hardware hinzu.",
        "bld.form.summary": "{n} Format(e); {bad} mit einer Prüfung, die fehlschlägt (der Grund steht unter seinem "
                            "Feld).",
        "bld.form.yaml_unreadable": "Das YAML ist keine Liste von Formaten, darum kann das Formular es nicht zeigen: "
                                    "{reason}",
        "bld.form.proposed": "Ditto: {value} ({source}, Sicherheit {confidence}): {reason}",
        "bld.form.gap": "Ditto: leer gelassen, {reason}",
        "bld.form.required": "Pflichtfeld.",
        "bld.wizard.formats_propose": "Ditto: Werte vorschlagen",
        "bld.wizard.formats_propose_tip": "Ditto liest die Werte der Formate aus der importierten Prüfdatei und der "
                                          "gecrawlten Herstellerdokumentation; jeder Wert zeigt seine Quelle und "
                                          "Sicherheit, und was es nicht lesen kann, bleibt leer.",
        "bld.wizard.formats_no_probe": "Importiere zuerst die Prüfdatei des Boards (auf der ersten Seite): Ditto "
                                       "liest die Werte daraus und aus der gecrawlten Herstellerdokumentation.",
        "bld.wizard.formats_proposed": "Ditto hat die Werte der Ausgabeformate vorgeschlagen: Jeder zeigt neben "
                                       "seinem Feld Quelle und Sicherheit. Prüfe sie und fülle die Lücken; nichts "
                                       "wird erzeugt, bevor du auf Finish klickst.",
        "bld.wizard.formats_failed": "Ditto konnte die Werte der Ausgabeformate nicht vorschlagen:\n{reason}",
        "bld.targets.vendor": "Herstellerdateien...",
        "bld.targets.delete": "Modul löschen...",
        "bld.targets.delete.tip": "Löscht das gewählte eigene Modul: seinen Ordner und die Datei seiner privaten Werte, "
                                  "nach der genauen Liste. Ein Target, das das Framework mitliefert, oder eines aus "
                                  "einem Paket lässt sich hier nicht löschen.",
        "bld.delete.title": "Modul {target} löschen",
        "bld.delete.intro": "Genau das wird gelöscht: der Ordner des Moduls und die Datei seiner privaten Werte (die "
                            "Anzahl der Werte steht dabei, nie ein Wert). Die Protokolle und Dateien von Builds bleiben.",
        "bld.delete.refused": "{target} lässt sich nicht löschen:\n{reason}",
        "bld.delete.done": "Das Modul {target} ist gelöscht ({count} Eintrag/Einträge).",
        "bld.delete.failed": "Das Modul {target} wurde nicht gelöscht:\n{reason}",
        "bld.vendor.title": "Herstellerdateien von {target}",
        "bld.vendor.intro": "Dateien, die die Formate des Targets brauchen und die nicht weitergegeben werden dürfen. "
                            "Das Framework liefert sie nie mit: Du liest die Lizenz und nimmst sie selbst an, lädst die Datei "
                            "auf der Seite des Herstellers herunter und gibst sie hier an; sie wird nach ihrem sha256 "
                            "geprüft und in deinem eigenen Herstellerspeicher aufbewahrt, nie in einem Modul, Pack, "
                            "Paket oder Preload.",
        "bld.vendor.none": "{target} nennt keine Herstellerdatei.",
        "bld.vendor.col.name": "Datei",
        "bld.vendor.col.format": "Format",
        "bld.vendor.col.for": "Für",
        "bld.vendor.col.sha": "Veröffentlichter sha256",
        "bld.vendor.col.accepted": "Lizenz angenommen",
        "bld.vendor.col.store": "In deinem Speicher",
        "bld.vendor.yes": "ja",
        "bld.vendor.no": "nein",
        "bld.vendor.fetch": "Lizenz zeigen und holen...",
        "bld.vendor.add": "Datei angeben...",
        "bld.vendor.open_page": "Download-Seite öffnen",
        "bld.vendor.download": "Jetzt herunterladen",
        "bld.vendor.licence_title": "Lizenz von {name}",
        "bld.vendor.accept_tick": "Ich habe diese Lizenz gelesen und nehme sie selbst an.",
        "bld.vendor.accept": "Annehmen",
        "bld.vendor.accepted": "Deine Annahme der Lizenz von {name} ist aufgezeichnet. Lade die Datei auf der Seite "
                               "des Herstellers herunter und gib sie mit Datei angeben... an.",
        "bld.vendor.accepted_direct": "Deine Annahme der Lizenz von {name} ist aufgezeichnet. Jetzt herunterladen "
                                      "holt die gepinnte Datei vom Server des Herstellers.",
        "bld.vendor.confirm_sha": "Der Hersteller veröffentlicht keinen sha256 für {name}. Die angegebene Datei hat "
                                  "den sha256\n{sha256}\nIst es die Datei, die du von der Seite des Herstellers "
                                  "heruntergeladen hast? Spätere Builds prüfen diesen sha256.",
        "bld.vendor.added": "{name} liegt in deinem Herstellerspeicher (sha256 {sha256}).",
        "bld.vendor.refused": "{reason}",
        "bld.vendor.pick": "Wähle zuerst eine Herstellerdatei.",
        "bld.repair.ask_title": "Das Modul braucht Nacharbeit",
        "bld.repair.ask": "Der Build ist im Modul {target} gescheitert, das jetzt zur Nacharbeit markiert ist. Seine "
                          "Dateien mit dem Fehler öffnen, um es zu reparieren (von Hand oder aus einem Vorschlag aus "
                          "seinem Log)?",
        "bld.repair.module_line": "Modul {target}: {line}",
    },
}
