#!/usr/bin/env python3
"""
A target module: what is wrong with its definition, its folder and its CMake flags (Core/module_generator.py,
runtime/build/recipe.py, utils/prebuilt_llama.py, Core/runtime_layer.py), the edit step and the repair
(Core/module_edit.py, Core/module_test.py), Ditto's proposals (Core/format_proposal.py, Core/dependency_proposal.py),
its boards (Core/board_profiles.py), its schemas (schemas/target_template.py, schemas/targets.py) and pydantic's own
reasons (utils/said.py checked).
"""

TEXTS = {
    "en": {
        "module.at": "{where}: {why}",
        "module.yaml": "{where}: not valid YAML or JSON ({why})",
        "module.deny.download": "downloads at build time",
        "module.deny.root": "deletes the root filesystem",
        "module.deny.writable": "makes files world-writable",
        "module.deny.sudo": "uses sudo",
        "module.deny.device": "writes raw devices",
        "module.deny.docker": "controls the Docker host",
        "module.deny.evaluates": "evaluates generated code",
        "module.deny.runs": "runs generated code",
        "module.at_line": "{file}:{line}: not allowed, {why}",
        "module.def.not_allowed": "{field}: not allowed, {why}",
        "module.def.format_word": "formats ({id}): '{word}' is not allowed, {why}",
        "module.def.invalid": "Invalid module definition:\n{problems}",
        "module.gen.unusable": "The generated module is not usable:\n{problems}",
        "module.def.cuda_none": "none: the runtime catalogue cannot be read",
        "module.fact.lib": "{name} {version} (passed on in the package)",
        "module.fact.lib_fetched": "{name} {version} (not passed on: fetched from {url})",
        "module.fact.vendor": "{name} from {url}",
        "module.fact.none": "none",
        "module.fact.format":
            "{id} ({label}): converter {converter}; input {input}; types {types}; runtime libraries {libraries}",
        "module.fact.vendor_files": "vendor files not passed on: {files}",
        "module.fact.warning": "WARNING: {text}",
        "module.flag.download":
            "{option} would let llama.cpp download while it is built ({why}); builds have no network: leave it out",
        "module.flag.script":
            "{option} makes CMake run a CMake script (-C, -P), which can switch on any llama.cpp option; leave it out",
        "module.flag.refused": "{option} is not allowed in a module's CMake flags ({why}); leave it out",
        "module.fact.soft_cap": (
            "{field}: {count} entries, more than the usual {cap}. Every entry adds software from outside the "
            "framework to the image build; approving overrides this soft limit."),
        "module.fact.apt":
            "Vendor apt source: {url} {suite} {components}; signing key {key_url}, fingerprint {fingerprint}",
        "module.fact.pip": "pip packages from {index}: {packages}",
        "module.fact.download": "Download into {folder}/{name}: {url}, {size} bytes, sha256 {sha256}",
        "module.def.apt_url": "{where}.url: an https address of an apt repository",
        "module.def.apt_suite": "{where}.suite: a plain suite name such as bookworm or jammy",
        "module.def.apt_components": "{where}.components: 1 to 10 plain component names such as main",
        "module.def.apt_key": "{where}.signed_by_url: the https address of the repository's signing key",
        "module.def.apt_fingerprint": "{where}.signed_by_fingerprint: the key's full fingerprint, 40 hex characters",
        "module.def.pip_pin": "pip_packages: '{package}' must be pinned exactly as name==version",
        "module.def.pip_llama":
            "pip_packages: '{package}' is llama.cpp; targets build llama.cpp from source with the shared recipe",
        "module.def.pip_index": "pip_index_url: one https address of a Python package index",
        "module.def.download_url": "{where}.url: an https address",
        "module.def.download_name": "{where}.name: a unique plain file name (letters, digits, '.', '_', '-')",
        "module.def.download_sha": "{where}.sha256: the file's sha256, 64 hex characters",
        "module.def.download_size": "{where}.size_bytes: the file's exact size in bytes",
        "module.def.assumptions": "assumptions: at most 10 entries",
        "module.def.assumption": "assumptions: each at most 300 printable characters",
        "module.def.image_reason": "base_image_reason: at most 1000 characters",
        "module.def.provenance": "provenance: only 'ai-generated' (set by the framework)",
        "module.def.cuda_release": (
            "base_os: the runtime catalogue pins no Ubuntu {release} base for the runtime stage of this NVIDIA image "
            "(Ubuntu releases it pins: {known})"),
        "module.def.cuda_image": (
            "base_os: a prebuilt NVIDIA image is an opt-in for the GPU template and must be an "
            "nvidia/cuda:<X.Y.Z>-devel-ubuntu<YY.MM> image pinned by digest, on an Ubuntu release the runtime "
            "catalogue pins ({known}); without it CUDA comes from NVIDIA's pinned redist archives"),
        "module.def.name":
            "module_name: letters, digits, space, '_', '.', '-' only (max 64), starting with a letter or digit",
        "module.def.name_folder": "module_name: does not give a usable folder name",
        "module.def.architecture": "architecture: one of {known}",
        "module.def.sdk": "sdk: short plain name expected",
        "module.def.image": "base_os: not a valid image reference",
        "module.def.image_pin":
            "base_os: '{image}' must be pinned by digest (image@sha256:...) unless it is an official base image",
        "module.def.image_llama": (
            "base_os: '{image}' is a prebuilt llama.cpp image; targets build llama.cpp from source with the shared "
            "recipe"),
        "module.def.packages": "packages: invalid Debian package names: {names}",
        "module.def.cmake_words": "cmake_flags: only plain CMake options like -DGGML_CUDA=ON: {words}",
        "module.def.flags":
            "{field}: only plain compiler/CMake options like -mcpu=cortex-a76 or -DGGML_CUDA=ON: {words}",
        "module.def.boards": "supported_boards: plain names only (letters, digits, space, '_', '.', '-'): {names}",
        "module.def.detection": "detection_commands: a single simple command line expected",
        "module.def.control": "{field}: contains control characters",
        "module.def.format_control": "formats ({id}): contains control characters",
        "module.def.source_images": (
            "source_images: a list of images, each with image (name@sha256:DIGEST) or archive (the sha256 of the "
            "file it is published as), files and optional platform and licence_url"),
        "module.def.source_dest": "source_images: each dest once",
        "module.def.formats": "formats: a list of formats, each its values or a preset name (gguf, rknn, rkllm)",
        "module.folder.variables": (
            "target.yml: template_variables holds schema_version 1, formats and optionally source_images and "
            "dependencies"),
        "module.folder.no_format": "target.yml: template_variables declares no format",
        "module.folder.block": (
            "modules/config_module.sh: the block of the template variables is not what target.yml's "
            "template_variables declare (change the variables, never the block)"),
        "module.folder.caps_format": "target.yml: the capabilities have no format {formats} of the template variables",
        "module.folder.converter":
            "target.yml: the converter {program} of the format {format} is not in the target folder",
        "module.folder.shell": "{file}: shell syntax error: {why}",
        "module.folder.no_target": "target.yml: missing",
        "module.folder.caps": "target.yml: no valid capabilities block ({why})",
        "module.folder.runtime": "target.yml: invalid runtime block ({why})",
        "module.folder.binary": "{file}: binary file (packs carry text only)",
        "module.folder.pin": "{file}: {kind}{image} must be pinned by digest (image@sha256:...)",
        "module.folder.placeholder": "template placeholder left: {place}",
        "module.gen.outside": "Module folder '{folder}' would be outside {root}.",
        "module.gen.taken": (
            "A target named '{taken}' already exists, and '{name}' would read the same (names are compared ignoring "
            "case and separators); choose another module name."),
        "module.gen.helper": (
            "formats: the converter {program} is not a helper of the template (name a program of the build image by "
            "its absolute path)"),
        "module.gen.no_dockerfile": "Dockerfile: missing",
        "module.gen.other_base":
            "Dockerfile: the builder stage starts from {found}, not from the module's base image {wanted}",
        "module.gen.no_builder": "Dockerfile: no builder stage",
        "module.gen.quote": "a quoted value contains a quote",
        "module.gen.gpu_stages": "the GPU template has no builder and runtime stage to put the base image into",
        "module.gen.gpu_base": "the runtime catalogue has no pinned base of the Ubuntu release of this NVIDIA image",
        "module.gen.gpu_switch": "the GPU template has no builder and runtime stage, CUDA_SOURCE or CUDA_VERSION to "
                                 "switch to the prebuilt image",
        "module.gen.profile": "profile: expected a parsed hardware profile of the target",
        # a module's own changes of llama.cpp (Core/source_patches.py)
        "module.port.no_variant": "The archive has no variant of {entry} that comes from a fork of llama.cpp.",
        "module.port.which": "Several variants of {entry} come from a fork; name one by its value: {values}",
        "module.port.no_git": "git is missing on this computer; it merges the fork's changes.",
        "module.port.merge": "{path}: git could not merge the fork's changes.",
        "module.port.unreadable": "{path}: the fork's change does not fit the text it was made on.",
        "module.port.too_large": "{path}: the fork changes so much of it that GitHub gives no diff.",
        "module.port.many": "The fork changes more than {count} files, too many to bring over.",
        "module.port.removed": "{path}: the fork deletes it, but llama.cpp {version} has changed it since.",
        "module.port.gone": "{path}: the fork changes it, but llama.cpp {version} no longer has it.",
        "module.port.taken": "{path}: the fork moves a file here, but llama.cpp {version} has another one there.",
        "module.port.conflicts_many": "The fork and llama.cpp changed the same lines in {count} places ({files}), more "
                                      "than the {max} Ditto is asked about.",
        "module.port.no_ditto": "The fork and llama.cpp changed the same lines in {count} places ({files}). Ditto "
                                "writes these lines, but it is not set up.",
        "module.port.conflict_large": "{path}: the lines both changed are too many for Ditto.",
        "module.port.no_answer": "{path}: Ditto wrote no lines: {why}",
        "module.port.other": "{fork} comes from {upstream}, not from llama.cpp.",
        "module.port.nothing": "llama.cpp {version} already has everything {fork} changes.",
        "module.patch.name": "{name}: a patch of llama.cpp is a file modules/patches/NAME.patch, its name in "
                             "lower-case letters, digits, '.', '_' and '-'",
        "module.patch.large": "{file}: larger than the {size} KB a patch may have",
        "module.patch.many": "a module carries at most {count} patches of llama.cpp",
        "module.patch.text_only": "{file}: changes a binary file, a link or a submodule; a patch changes text "
                                  "files only",
        "module.patch.unreadable": "{file}: not a readable unified diff ({why})",
        "module.patch.no_diff": "{file}: changes no file (no '--- a/...' and '+++ b/...' lines with hunks)",
        "module.patch.path": "{file}: '{path}' is no path below llama.cpp's folder",
        "module.patch.fetches": "{file}: {path} would download something or build in what the framework keeps off: "
                                "{line}",
        "module.patch.exists": "{file}: exists already; the diff would add it",
        "module.patch.not_empty": "{file}: the diff would delete it, but not all of its lines match",
        "module.edit.refused": "The module was not saved, a check failed:\n{problems}",
        "module.edit.variables": "The variables were not taken:\n{problems}",
        "module.edit.no_target": "{name}: no target folder (target.yml is missing)",
        "module.edit.runner": "{file}: the stage runner is the framework's and is never edited here",
        "module.edit.unknown": "{file}: not a file of this edit step (it edits: {files})",
        "module.edit.yaml": "target.yml is no valid YAML now ({why})",
        "module.edit.no_mapping": "target.yml is no mapping now",
        "module.edit.no_format": "The variables declare no format; a module builds at least one (gguf, for example).",
        "module.edit.no_variables": (
            "{name} records no template variables (it was made before the general template); change its files "
            "instead."),
        "module.edit.no_block": (
            "{file} has no block of the template variables any more; restore it (Reset) before changing the "
            "variables."),
        "module.edit.needs_files": (
            "These formats need {files}, which {name} does not have; the edit step adds no file: make the module "
            "again with these formats."),
        "module.edit.empty_diff": "the diff changes no file (no '--- a/...' and '+++ b/...' lines with hunks)",
        "module.edit.no_add": "{file}: the edit step adds and deletes no file except patches in modules/patches",
        "module.edit.no_rename": "{old} -> {new}: the edit step does not rename files",
        "module.edit.mark": (
            "target.yml: the mark metadata.{field} ({value}) may not be removed or changed here; the framework sets "
            "it (untested: a run on the board)"),
        "module.edit.taken": "A target named '{taken}' exists now; the module was not saved over it.",
        "module.repair.long": "the diff is longer than {count} characters",
        "module.repair.danger_diff": "the diff contains a dangerous command ({danger}); it was discarded",
        "module.repair.no_change": "the diff changes nothing in the module's files",
        "module.repair.no_fit": "the diff does not fit the module's files: {why}",
        "module.repair.no_ditto": (
            "The pattern library knows no cause, and Ditto is not available for an analysis: repair the module by "
            "hand in the edit step (the failed build's error and log are shown there)."),
        "module.repair.values_no_fit": "the proposed values do not fit the module: {why}",
        "module.repair.values": "Changed template values: {names}",
        "module.repair.other_build": "{name} needs rework for another build than request {request}",
        "module.repair.by_patterns": "pattern library",
        "module.repair.danger": "the proposal contains a dangerous command ({danger}); it was discarded",
        "module.repair.both": "propose either changed variables or a diff of the files, not both",
        "module.repair.variables_no_fit": "the variables do not fit the module: {why}",
        "module.test.tested": "tested: build {build} passed on {date} (llmcf {version})",
        "module.test.rework": "needs rework: build {build} failed on {date}",
        "module.test.rework_stage": "needs rework: build {build} failed in stage {stage} on {date}",
        "module.test.waiting": "a repair proposal waits",
        "module.test.changed": "untested: changed since build {build}",
        "module.test.changed_by": "untested: changed since build {build} ({count} repairs or edits)",
        "module.test.not_built": "untested: not built yet",
        "module.test.shipped": "a shipped target",
        "module.repair.no_build": "{name}: no failed build to repair from ({state})",
        "module.fact.entry": "  - {text}",
        "module.danger.pipe": "piping a download into a shell",
        "module.danger.writable": "world-writable permissions",
        "module.danger.delete": "deleting the root or home folder",
        "module.danger.disk": "overwriting a disk",
        "module.danger.fork_bomb": "a fork bomb",
        "module.fact.guessed": "Guessed by the AI (check these first):",
        "module.fact.vendor_software":
            "Vendor software the image build adds (written by the AI; installed with network access):",
        "module.fact.untested": "The module is untested on real hardware: it is created with support level community.",
        "module.image.name": "Base image: {image}",
        "module.image.registry": "  Registry: {registry}; image: {image}",
        "module.image.registry_tag": "  Registry: {registry}; image: {image}; tag: {tag}",
        "module.image.digest": "  Digest: {digest}",
        "module.image.by_tag":
            "none - the module uses the image by its tag, which its publisher can later point at another image",
        "module.image.not_pinned":
            "not pinned yet - the module generator refuses this image until it is pinned (image@sha256:...)",
        "module.image.official": "  Docker Official Image.",
        "module.image.other":
            "  Other registry: {registry}; prebuilt image made by its publisher, not checked by the framework.",
        "module.image.network":
            "  The image build runs with network access on this computer, outside the build sandbox.",
        "module.image.why": "  Why this image (written by the AI): {reason}",
        "module.image.no_reason": "  The AI gave no reason for this image.",
        "module.propose.value": "{path} = {value}  [{source}, confidence {confidence}]",
        "module.propose.from_template": "the template",
        "module.propose.no_source": "no source",
        "module.propose.not_found": "not found in the probe or the documentation",
        "module.propose.archive_confirmed": "archive {entry}, confirmed by you",
        "module.propose.archive_used": "archive {entry}, unconfirmed, used on your decision",
        "module.propose.empty": "  {path}: empty, {why}",
        "module.propose.check": "  check {path}: {why}",
        "module.propose.refused": "Refused: {values}",
        "module.propose.cannot": "Ditto could not propose values: {why}",
        "module.propose.indented": "  {text}",
        "module.propose.pending": (
            "{format}.{path} = {value}  [archive {entry}, unconfirmed: {sources} of {needed} independent domains]: "
            "waits for your decision"),
        "module.propose.pending_foreign": (
            "{format}.{path} = {value}  [archive {entry}, unconfirmed and unchecked, from another computer's file "
            "{file}]: waits for your decision"),
        "module.propose.pending_confirmed": (
            "{format}.{path} = {value}  [archive {entry}, confirmed, with a variant for this hardware]: waits for your "
            "decision"),
        "module.propose.variant": "  variant for this hardware: {value} ({text})",
        "module.propose.other_variant": "this variant does not belong to the value that waits",
        "module.propose.not_waiting": "this value does not wait for a decision in this proposal",
        "module.propose.other_entry": "the accepted entry is not the one this value rests on",
        "module.propose.needs_archive": "confirming needs Ditto's archive",
        "module.propose.archive_variant": "archive {entry}, a variant for this hardware, taken on your decision",
        "module.propose.skipped_confirmed": "you did not use the archive entry {entry}",
        "module.propose.skipped": "you did not use the unconfirmed archive entry {entry}",
        "module.propose.format": "Format {id}:",
        "module.propose.gaps": (
            "The draft has gaps: fill them before the module is made (the wizard's form, or the command line's "
            "questions per value)."),
        "module.propose.pending_note": (
            "A value that rests on an unconfirmed entry of Ditto's archive, or that has a variant for this hardware "
            "there, is used only when you decide it: the module wizard asks, and module propose-values asks when you "
            "run it yourself."),
        "module.propose.uncited":
            "no source given for it (a value is read from the probe or the documentation, never guessed)",
        "module.propose.cites_excerpt": "it cites S{number}, which was not given",
        "module.propose.cites_claim": "it cites A{number}, which was not given",
        "module.propose.hardware":
            "a value of the hardware itself comes from the probe or the template, never from Ditto's archive",
        "module.propose.from_archive": "archive {entry}",
        "module.propose.from_probe": "probe {name}",
        "module.propose.cites_probe": "it cites the probe key {name}, which the probe does not hold",
        "module.propose.not_template":
            "the template does not define it, so it needs the probe or the documentation as its source",
        "module.propose.bad_id": "a format id {name} that is no plain id",
        "module.propose.no_variable": "{format}.{path}: the template has no such variable",
        "module.propose.danger": "{format}.{path}: refused, it holds a dangerous command ({danger})",
        "module.propose.not_claimed": "the value is not what the archive entry {entry} says",
        "module.propose.no_probe_file": "Probe file not found: {path}",
        "module.propose.missing": "a hardware probe of the board, or the board's name and its SoC",
        "module.propose.next_or_name": "Import the board's probe, or name the board and its SoC.",
        "module.propose.next": "Import the board's probe first.",
        "module.propose.entry": "{name}  [{source}, confidence {confidence}]",
        "module.propose.gap_comment": "gap, nothing made of it: {name}: {why}",
        "module.propose.cannot_entries": "Ditto could not propose entries: {why}",
        "module.propose.gap": "{name}: nothing made of it, {why}",
        "module.propose.check_entry": "check {name}: {why}",
        "module.propose.gaps_entries":
            "The draft has gaps: fill them, or leave the entry out, before the module is made.",
        "module.propose.uncited_entry":
            "no source given for it (an entry is read from the probe or the documentation, never guessed)",
        "module.propose.source_name": "the cited source does not name {name}",
        "module.propose.source_version": "the cited source does not say version {version}",
        "module.propose.source_sha": "the cited source does not print that sha256",
        "module.propose.danger_entry": "{name}: refused, it holds a dangerous command ({danger})",
        "module.deps.in_store": "in your vendor store",
        "module.deps.fetch": "fetch it under your own licence acceptance from {url}",
        "module.deps.no_check": "{program} is not a program a check may start",
        "module.deps.exited": "the check exited {code}",
        "module.check.row": "row {row}: {why}",
        "module.check.yes_no": "{field}: yes or no",
        "module.client.local": "a local AI client (stdio)",
        "module.client.token": "the AI client with the token '{name}'",
        "module.client.any": "an AI client",
        "module.client.self_reported": "{caller} ({client}, self-reported)",
        "module.board.value.gen_ts": "generation {n} tokens/s",
        "module.board.value.prompt_ts": "prompt {n} tokens/s",
        "module.board.value.first_token_ms": "first token {n} ms",
        "module.board.value.memory_usage_mb": "memory {n} MB",
        "module.board.value.cpu_usage_percent": "CPU {n} %",
        "module.board.old_format": "{count} entries in the old format were ignored: {names}",
        "module.board.row": "{model} {quantization}: {values} [{source}]",
        "module.board.no_values": "no values",
        "module.board.recommended": "recommended quantization: {types}",
        "module.board.memory": "memory profile: {memory}; optimization level: {level}",
        "module.board.low_memory": "low memory",
        "module.board.medium_memory": "medium memory",
        "module.board.high_memory": "high memory",
        "module.board.options": "llama.cpp options (from the build recipe): {options}; compiler flags: {flags}",
        "module.board.cpu": "CPU: {cpu} ({features})",
        "module.board.no_features": "no optional features",
        "module.board.note": "note: {text}",
        "module.board.sizes": "model sizes: {text}",
        "module.board.variant": "  note: no profile of its own; choosing {chip} chooses {board}. {reason}",
        "module.board.sourced": "{text} (source: {source})",
        "module.board.no_profile": "no optimization profile",
        "module.board.benchmark": "  benchmark: {row}",
        "module.board.no_benchmark": "  benchmark: none recorded",
        "module.board.from_probe": "the board's probe",
        "module.board.from_most": "the most memory a {board} comes with",
        "module.board.measured": "measured by llmcf (board {board}, {date})",
        "module.board.published": "published: {url} (read {date})",
        "module.board.unmeasured": "unmeasured (an estimate, no measurement or publication behind it)",
        "module.board.variant_note": "{chip} has no board of its own and is built as {board}: {reason}",
        "module.board.unknown": "{board} is not one of the boards ({known})",
        "module.board.not_offered": "not offered for {board}: {types}",
        "module.board.unknown_row": "{board} is not one of the boards",
        "module.runner.own": (
            "This target ships its own stage runner ({names}); it is ignored and the framework's stage runner is "
            "used. The target's stage modules, target.yml and Dockerfile stay as they are."),
        "module.stages.block": "target.yml: 'stages' must be a block with the slots {slots}.",
        "module.stages.no_slot": "target.yml: 'stages' has no slot '{slot}' (the slots: {slots}).",
        "module.stages.name": (
            "target.yml: '{name}' in the slot {slot} is not a valid module name (lower case letters, digits and _, "
            "not one of the four stages)."),
        "module.stages.tune": (
            "target.yml: '{name}' in the slot {slot} is not allowed: the stage tune is the framework's own (the "
            "tuning job's measurement, the runtime layer's tune.sh)."),
        "module.stages.benchmark": (
            "target.yml: '{name}' in the slot {slot} is not allowed: benchmark_module.sh never runs in a build (it "
            "would measure this build computer; a model for a board is measured on the board)."),
        "module.stages.no_file": "target.yml: the slot {slot} names {name}, but modules/{name}_module.sh is missing.",
        "module.stages.twice": "target.yml: {name} is named in more than one slot.",
        "module.prebuilt.release": "downloads a llama.cpp release archive",
        "module.prebuilt.lookup": "looks up llama.cpp release archives",
        "module.prebuilt.names_release": "names a llama.cpp release archive",
        "module.prebuilt.wheels": "installs prebuilt llama-cpp-python wheels",
        "module.prebuilt.binaries": "downloads llama.cpp binaries ({name})",
        "module.prebuilt.package": "installs a prebuilt llama.cpp package",
        "module.prebuilt.image": "pulls a prebuilt llama.cpp image ({image})",
        "module.prebuilt.copies": "copies llama.cpp binaries out of the image {image}",
        "module.prebuilt.copies_stage":
            "copies llama.cpp binaries out of the image {image} (stage {stage}), which does not build them",
        "module.prebuilt.names_binary": "names a llama.cpp binary ({name})",
        "module.prebuilt.names_archive": "names a llama.cpp archive or image",
        "module.prebuilt.advice": (
            "{finding}; the framework shares recipes, not binaries: build llama.cpp from source with the shared "
            "recipe"),
        "module.switch.toolchain":
            "names a module toolchain file; the build plan's toolchain file for the board is the one the build uses",
        "module.switch.module_path": "makes CMake load CMake modules from other folders, which can set any option",
        "module.switch.rules_override": "makes CMake run a CMake file, which can set any option",
        "module.switch.script": "CMake runs a script with -C or -P, and a script can set any option",
        "module.switch.folders": "-S and -B choose the source and build folders, which the build plan sets",
        "module.switch.preset": "a preset file can set any option and a toolchain",
        "module.switch.mode": "runs another CMake mode, not a configure option",
        "module.switch.view": "configures nothing (view mode)",
        "module.switch.writes": "writes files outside the build folder",
        "module.switch.debugger": "waits for a debugger",
        "module.switch.no_value": "not -DNAME=VALUE",
        "module.switch.variable": "{name} {why}",
        "module.switch.never": "{name} downloads at configure time and is never set",
        "module.switch.program": "{name} makes CMake or the build run another program, which can change what is built",
        "module.switch.cache": "{name} is set only by llmcf's dependency cache",
        "module.switch.prefix": "CMAKE_PREFIX_PATH names only folders inside the build container (absolute paths)",
        "module.switch.warning": "not a CMake warning option (a compiler warning belongs in the C flags)",
        "module.switch.unknown": "not a CMake option the framework knows",
        "module.schema.driver_key": "driver_min and driver_recommended need driver_key",
        "module.schema.sdk_lines": "sdk.also names one version per major version, each once (given: {lines})",
        "module.schema.gpu_memory": "gpu_memory is set but quantize_on is not gpu",
        "module.schema.default_type": "default_quantization {type} is not in quantizations",
        "module.schema.board_types": "board_quantizations[{board}] lists unknown types {types}",
        "module.schema.board_default": "board_default_quantization[{board}] {type} is not allowed on that board",
        "module.schema.unknown_types": "{field} lists unknown types {types}",
        "module.schema.imatrix": "needs_imatrix is set but imatrix is false",
        "module.schema.aliases": "aliases point to unknown types {names}",
        "module.schema.default_board": "default_board {board} is not one of the boards",
        "module.schema.format_boards": "format {format} references unknown boards {boards}",
        "module.schema.variant_board": "variant {chip} is one of the boards; a variant is a chip without a board",
        "module.schema.variant_unknown": "variant {chip} uses the unknown board {board}",
        "module.schema.advisory": "advisory flags must be plain options like -mcpu=cortex-a76: {flags}",
        "module.schema.cmake_option": "cmake_options: {name} is not a plain CMake option",
        "module.schema.native": (
            "cmake_options: GGML_NATIVE must be OFF (the build for a board is a cross build; ON would take the build "
            "computer's CPU)"),
        "module.schema.cpu_flags": "cpu_flags must be plain options like -march=armv8.2-a: {flags}",
        "module.schema.cpu_native": "cpu_flags: native is the build computer's CPU, never the board's",
        "module.schema.cpu_aarch32": (
            "cpu_flags: -mfpu and -mfloat-abi are AArch32 options; an arm64 compiler refuses them (NEON is part of "
            "every ARMv8-A)"),
        "module.schema.cpu_features":
            "cpu_features: an arm64 board has ARM features only (neon, dotprod, fp16, i8mm, sve)",
        "module.schema.published": "a published value needs its url and the date it was read",
        "module.schema.measured": "a measured value needs the board's label and the date of the measurement",
        "module.schema.unmeasured": "an unmeasured value has no url and no board: give kind published or measured",
        "module.schema.dots": "{field}: no '..' in a path",
        "module.schema.command": (
            "command: 'llama.cpp', an absolute path in the build image, a plain program name, modules/NAME_module.sh "
            "or scripts/NAME.py"),
        "module.schema.arg_word":
            "args: '{word}' is not one plain word (letters, digits and . , : = + / @ % _ - and the placeholders)",
        "module.schema.arg_placeholder": "args: unknown placeholder {name} (known: {known})",
        "module.schema.arg_brace": "args: '{word}' has a brace outside a placeholder",
        "module.schema.library_source":
            "runtime library {name}: may not be passed on, so source_url says where the person fetches it",
        "module.schema.vendor_direct": (
            "vendor file {name}: direct needs its sha256 and size (the framework downloads only a pinned file; "
            "without them the person downloads it)"),
        "module.schema.types": "quantizations: plain type names (letters, digits, _): {names}",
        "module.schema.types_once": "quantizations: each type once",
        "module.schema.input_once": "input: each format once",
        "module.schema.llama_gguf": "the llama.cpp converter makes the format gguf only",
        "module.schema.gguf_llama": "gguf is the template's llama.cpp format: its converter is llama.cpp",
        "module.schema.llama_args": "the llama.cpp converter takes no arguments here (the GGUF stages call it)",
        "module.schema.gguf_extension": "the gguf format's extension is gguf",
        "module.schema.llama_cpu": "the llama.cpp converter quantizes on the CPU",
        "module.schema.libraries_once": "runtime_libraries: each name once",
        "module.schema.source_image":
            "a source image is named by image (name@sha256:DIGEST) or by archive (the file's sha256), one of the two",
        "module.schema.source_files": "{image}: each file path once",
        "module.schema.check_words": "check: plain words only (no quote, space, $, backtick or ;): {word}",
        "module.schema.check_program": "check: the first word is a program by name or absolute path",
        "module.schema.check_known": "check: a check only looks; its program is one of {known}",
        "module.schema.system_package": "a system package is named as Debian names it (lower case, digits, + . -)",
        "module.schema.pip_name": "a pip package is named as the index names it",
        "module.schema.pip_sha": "a pip package carries the sha256 of its wheel: it is installed hash-checked",
        "module.schema.vendor_page": "a vendor page needs url, the address of the vendor's download page",
        "module.schema.vendor_bound": (
            "a vendor file is licence-bound: it may not be passed on (use a runtime library with redistributable for "
            "what may)"),
        "module.schema.vendor_licence":
            "a vendor file needs licence_url: the person reads the licence before the guided fetch",
        "module.schema.vendor_name":
            "a vendor file is named as the vendor publishes the file (letters, digits, . _ + -)",
        "module.schema.vendor_only": "licence_url and dest belong to a vendor file",
        "module.schema.dest_dots": "dest: no '..' in a path",
        "module.schema.formats_once": "formats: each id once",
        "module.schema.dependencies_once": "dependencies: each name once per kind",
        "module.schema.platforms": "platforms: linux/amd64 or linux/arm64",
        "module.schema.requirement": "not a plain requirement, https index or llama.cpp requirement file: {line}",
        "module.schema.pip_group": "a pip group names requirements or llama.cpp requirement files",
        "module.schema.tools": "tools: not a plain requirement: {line}",
        "module.schema.preset": "formats: '{name}' is no preset (gguf, {known}); give the format's values instead",
        "module.schema.format_entry": "formats: each entry is a format's values or a preset name",
        "module.schema.origin": "a {kind} comes from {known}, not {origin}",
        "module.recipe.local": (
            "Only builds of a Hugging Face model at a known commit can become a recipe; a local model cannot be "
            "rebuilt by others."),
        "module.recipe.no_target": "The build did not record its target.",
        "module.recipe.no_fingerprint":
            "The build did not record its target fingerprint (built with an older version).",
        "module.recipe.no_artifact": "The build lists no primary artifact.",
        "module.recipe.repo": "not a Hugging Face repo id",
        "module.recipe.created": "created needs a time zone (UTC)",
        "module.edit.none_open": "no files are open",
        "said.either": "{first} or {last}",
        "said.check.missing": "Field required",
        "said.check.extra_forbidden": "Extra inputs are not permitted",
        "said.check.string_type": "Input should be a valid string",
        "said.check.list_type": "Input should be a valid list",
        "said.check.dict_type": "Input should be a valid dictionary",
        "said.check.int_type": "Input should be a valid integer",
        "said.check.int_parsing": "Input should be a valid integer, unable to parse string as an integer",
        "said.check.float_type": "Input should be a valid number",
        "said.check.float_parsing": "Input should be a valid number, unable to parse string as a number",
        "said.check.bool_type": "Input should be a valid boolean",
        "said.check.bool_parsing": "Input should be a valid boolean, unable to interpret input",
        "said.check.string_too_short": "String should have at least {min_length} characters",
        "said.check.string_too_short_one": "String should have at least {min_length} character",
        "said.check.string_too_long": "String should have at most {max_length} characters",
        "said.check.string_too_long_one": "String should have at most {max_length} character",
        "said.check.string_pattern_mismatch": "String should match pattern '{pattern}'",
        "said.check.too_short": "List should have at least {min_length} items after validation, not {actual_length}",
        "said.check.too_short_one":
            "List should have at least {min_length} item after validation, not {actual_length}",
        "said.check.too_long": "List should have at most {max_length} items after validation, not {actual_length}",
        "said.check.too_long_one": "List should have at most {max_length} item after validation, not {actual_length}",
        "said.check.literal_error": "Input should be {expected}",
        "said.check.greater_than_equal": "Input should be greater than or equal to {ge}",
        "said.check.less_than_equal": "Input should be less than or equal to {le}",
        "said.check.greater_than": "Input should be greater than {gt}",
    },
    "de": {
        "module.at": "{where}: {why}",
        "module.yaml": "{where}: kein gültiges YAML oder JSON ({why})",
        "module.deny.download": "lädt während des Builds etwas herunter",
        "module.deny.root": "löscht das Wurzel-Dateisystem",
        "module.deny.writable": "macht Dateien für alle beschreibbar",
        "module.deny.sudo": "nutzt sudo",
        "module.deny.device": "schreibt direkt auf Geräte",
        "module.deny.docker": "steuert den Docker-Host",
        "module.deny.evaluates": "wertet erzeugten Code aus",
        "module.deny.runs": "führt erzeugten Code aus",
        "module.at_line": "{file}:{line}: nicht erlaubt, {why}",
        "module.def.not_allowed": "{field}: nicht erlaubt, {why}",
        "module.def.format_word": "formats ({id}): „{word}“ ist nicht erlaubt, {why}",
        "module.def.invalid": "Die Definition des Moduls ist nicht gültig:\n{problems}",
        "module.gen.unusable": "Das erzeugte Modul ist nicht brauchbar:\n{problems}",
        "module.def.cuda_none": "keine: der Laufzeit-Katalog ist nicht lesbar",
        "module.fact.lib": "{name} {version} (wird im Paket weitergegeben)",
        "module.fact.lib_fetched": "{name} {version} (wird nicht weitergegeben: geholt von {url})",
        "module.fact.vendor": "{name} von {url}",
        "module.fact.none": "keine",
        "module.fact.format":
            "{id} ({label}): Konverter {converter}; Eingabe {input}; Typen {types}; Laufzeit-Bibliotheken {libraries}",
        "module.fact.vendor_files": "Hersteller-Dateien, die nicht weitergegeben werden: {files}",
        "module.fact.warning": "WARNUNG: {text}",
        "module.flag.download": (
            "{option} würde llama.cpp während des Builds etwas herunterladen lassen ({why}); Builds haben kein "
            "Netzwerk: lass es weg"),
        "module.flag.script": (
            "{option} lässt CMake ein CMake-Skript ausführen (-C, -P), das jede Option von llama.cpp einschalten "
            "kann; lass es weg"),
        "module.flag.refused": "{option} ist in den CMake-Flags eines Moduls nicht erlaubt ({why}); lass es weg",
        "module.fact.soft_cap": (
            "{field}: {count} Einträge, mehr als die üblichen {cap}. Jeder Eintrag bringt Software von außerhalb des "
            "Frameworks in den Image-Build; mit deiner Zustimmung gilt diese weiche Grenze nicht."),
        "module.fact.apt": (
            "apt-Quelle des Herstellers: {url} {suite} {components}; Signaturschlüssel {key_url}, Fingerabdruck "
            "{fingerprint}"),
        "module.fact.pip": "pip-Pakete von {index}: {packages}",
        "module.fact.download": "Download nach {folder}/{name}: {url}, {size} Bytes, sha256 {sha256}",
        "module.def.apt_url": "{where}.url: eine https-Adresse eines apt-Repositorys",
        "module.def.apt_suite": "{where}.suite: ein einfacher Suite-Name wie bookworm oder jammy",
        "module.def.apt_components": "{where}.components: 1 bis 10 einfache Komponentennamen wie main",
        "module.def.apt_key": "{where}.signed_by_url: die https-Adresse des Signaturschlüssels des Repositorys",
        "module.def.apt_fingerprint":
            "{where}.signed_by_fingerprint: der vollständige Fingerabdruck des Schlüssels, 40 Hex-Zeichen",
        "module.def.pip_pin": "pip_packages: „{package}“ muss genau festgelegt sein, als name==version",
        "module.def.pip_llama": (
            "pip_packages: „{package}“ ist llama.cpp; Targets bauen llama.cpp mit dem gemeinsamen Rezept aus dem "
            "Quellcode"),
        "module.def.pip_index": "pip_index_url: eine https-Adresse eines Python-Paketindex",
        "module.def.download_url": "{where}.url: eine https-Adresse",
        "module.def.download_name":
            "{where}.name: ein eindeutiger einfacher Dateiname (Buchstaben, Ziffern, „.“, „_“, „-“)",
        "module.def.download_sha": "{where}.sha256: der sha256 der Datei, 64 Hex-Zeichen",
        "module.def.download_size": "{where}.size_bytes: die genaue Größe der Datei in Bytes",
        "module.def.assumptions": "assumptions: höchstens 10 Einträge",
        "module.def.assumption": "assumptions: jede höchstens 300 druckbare Zeichen",
        "module.def.image_reason": "base_image_reason: höchstens 1000 Zeichen",
        "module.def.provenance": "provenance: nur 'ai-generated' (setzt das Framework)",
        "module.def.cuda_release": (
            "base_os: der Laufzeit-Katalog legt für die Laufzeit-Schicht dieses NVIDIA-Images kein "
            "Ubuntu-{release}-Image fest (festgelegte Ubuntu-Versionen: {known})"),
        "module.def.cuda_image": (
            "base_os: ein fertig gebautes NVIDIA-Image ist eine ausdrückliche Wahl für die GPU-Vorlage und muss ein "
            "per Digest festgelegtes Image nvidia/cuda:<X.Y.Z>-devel-ubuntu<YY.MM> auf einer Ubuntu-Version sein, "
            "die der Laufzeit-Katalog festlegt ({known}); ohne es kommt CUDA aus NVIDIAs festgelegten Redist-Archiven"),
        "module.def.name": (
            "module_name: nur Buchstaben, Ziffern, Leerzeichen, „_“, „.“, „-“ (höchstens 64), beginnend mit einem "
            "Buchstaben oder einer Ziffer"),
        "module.def.name_folder": "module_name: ergibt keinen brauchbaren Ordnernamen",
        "module.def.architecture": "architecture: eines von {known}",
        "module.def.sdk": "sdk: ein kurzer einfacher Name wird erwartet",
        "module.def.image": "base_os: kein gültiger Verweis auf ein Image",
        "module.def.image_pin": (
            "base_os: „{image}“ muss per Digest festgelegt sein (image@sha256:...), außer es ist ein offizielles "
            "Basis-Image"),
        "module.def.image_llama": (
            "base_os: „{image}“ ist ein fertig gebautes llama.cpp-Image; Targets bauen llama.cpp mit dem gemeinsamen "
            "Rezept aus dem Quellcode"),
        "module.def.packages": "packages: ungültige Debian-Paketnamen: {names}",
        "module.def.cmake_words": "cmake_flags: nur einfache CMake-Optionen wie -DGGML_CUDA=ON: {words}",
        "module.def.flags":
            "{field}: nur einfache Compiler-/CMake-Optionen wie -mcpu=cortex-a76 oder -DGGML_CUDA=ON: {words}",
        "module.def.boards":
            "supported_boards: nur einfache Namen (Buchstaben, Ziffern, Leerzeichen, „_“, „.“, „-“): {names}",
        "module.def.detection": "detection_commands: eine einzelne einfache Befehlszeile wird erwartet",
        "module.def.control": "{field}: enthält Steuerzeichen",
        "module.def.format_control": "formats ({id}): enthält Steuerzeichen",
        "module.def.source_images": (
            "source_images: eine Liste von Images, jedes mit image (name@sha256:DIGEST) oder archive (der sha256 der "
            "Datei, als die es veröffentlicht ist), files und wahlweise platform und licence_url"),
        "module.def.source_dest": "source_images: jedes dest nur einmal",
        "module.def.formats": (
            "formats: eine Liste von Formaten, jedes als seine Werte oder der Name einer Voreinstellung (gguf, rknn, "
            "rkllm)"),
        "module.folder.variables": (
            "target.yml: template_variables enthält schema_version 1, formats und wahlweise source_images und "
            "dependencies"),
        "module.folder.no_format": "target.yml: template_variables nennt kein Format",
        "module.folder.block": (
            "modules/config_module.sh: der Block der Vorlagen-Variablen ist nicht das, was template_variables in "
            "target.yml angibt (ändere die Variablen, nie den Block)"),
        "module.folder.caps_format":
            "target.yml: die Fähigkeiten (capabilities) enthalten das Format {formats} der Vorlagen-Variablen nicht",
        "module.folder.converter":
            "target.yml: der Konverter {program} des Formats {format} ist nicht im Target-Ordner",
        "module.folder.shell": "{file}: Shell-Syntaxfehler: {why}",
        "module.folder.no_target": "target.yml: fehlt",
        "module.folder.caps": "target.yml: kein gültiger capabilities-Block ({why})",
        "module.folder.runtime": "target.yml: ungültiger runtime-Block ({why})",
        "module.folder.binary": "{file}: Binärdatei (Packs enthalten nur Text)",
        "module.folder.pin": "{file}: {kind}{image} muss per Digest festgelegt sein (image@sha256:...)",
        "module.folder.placeholder": "Platzhalter der Vorlage übrig: {place}",
        "module.gen.outside": "Der Modul-Ordner „{folder}“ läge außerhalb von {root}.",
        "module.gen.taken": (
            "Ein Target namens „{taken}“ gibt es schon, und „{name}“ würde gleich gelesen (Namen werden ohne "
            "Groß-/Kleinschreibung und Trennzeichen verglichen); wähle einen anderen Modulnamen."),
        "module.gen.helper": (
            "formats: der Konverter {program} ist kein Helfer der Vorlage (nenne ein Programm des Build-Images mit "
            "seinem absoluten Pfad)"),
        "module.gen.no_dockerfile": "Dockerfile: fehlt",
        "module.gen.other_base":
            "Dockerfile: die Builder-Stufe beginnt mit {found}, nicht mit dem Basis-Image {wanted} des Moduls",
        "module.gen.no_builder": "Dockerfile: keine Builder-Stufe",
        "module.gen.quote": "ein Wert in Anführungszeichen enthält ein Anführungszeichen",
        "module.gen.gpu_stages": "die GPU-Vorlage hat keine Stufen builder und runtime, in die das Basis-Image kommt",
        "module.gen.gpu_base": "der Laufzeit-Katalog hat kein festgelegtes Basis-Image für das Ubuntu dieses "
                               "NVIDIA-Images",
        "module.gen.gpu_switch": "der GPU-Vorlage fehlen die Stufen builder und runtime, CUDA_SOURCE oder "
                                 "CUDA_VERSION, um auf das fertige Image umzuschalten",
        "module.gen.profile": "profile: ein eingelesenes Hardware-Profil des Targets wird erwartet",
        "module.port.no_variant": "Das Archiv hat keine Variante von {entry}, die aus einem Fork von llama.cpp stammt.",
        "module.port.which": "Mehrere Varianten von {entry} stammen aus einem Fork; nenne eine mit ihrem Wert: "
                             "{values}",
        "module.port.no_git": "Auf diesem Computer fehlt git; es führt die Änderungen des Forks zusammen.",
        "module.port.merge": "{path}: git konnte die Änderungen des Forks nicht zusammenführen.",
        "module.port.unreadable": "{path}: Die Änderung des Forks passt nicht zu dem Text, auf dem sie aufbaut.",
        "module.port.too_large": "{path}: Der Fork ändert so viel daran, dass GitHub keinen Diff liefert.",
        "module.port.many": "Der Fork ändert mehr als {count} Dateien, zu viele zum Übertragen.",
        "module.port.removed": "{path}: Der Fork löscht die Datei, llama.cpp {version} hat sie aber seitdem geändert.",
        "module.port.gone": "{path}: Der Fork ändert die Datei, llama.cpp {version} hat sie aber nicht mehr.",
        "module.port.taken": "{path}: Der Fork verschiebt eine Datei hierher, llama.cpp {version} hat dort aber eine "
                             "andere.",
        "module.port.conflicts_many": "Der Fork und llama.cpp haben an {count} Stellen dieselben Zeilen geändert "
                                      "({files}), mehr als die {max}, nach denen Ditto gefragt wird.",
        "module.port.no_ditto": "Der Fork und llama.cpp haben an {count} Stellen dieselben Zeilen geändert ({files}). "
                                "Diese Zeilen schreibt Ditto, es ist aber nicht eingerichtet.",
        "module.port.conflict_large": "{path}: Die von beiden geänderten Zeilen sind zu viele für Ditto.",
        "module.port.no_answer": "{path}: Ditto hat keine Zeilen geschrieben: {why}",
        "module.port.other": "{fork} stammt von {upstream}, nicht von llama.cpp.",
        "module.port.nothing": "llama.cpp {version} hat schon alles, was {fork} ändert.",
        "module.patch.name": "{name}: Ein Patch für llama.cpp ist eine Datei modules/patches/NAME.patch, der Name aus "
                             "Kleinbuchstaben, Ziffern, '.', '_' und '-'",
        "module.patch.large": "{file}: größer als die {size} KB, die ein Patch haben darf",
        "module.patch.many": "ein Modul trägt höchstens {count} Patches für llama.cpp",
        "module.patch.text_only": "{file}: ändert eine Binärdatei, einen Link oder ein Submodul; ein Patch ändert nur "
                                  "Textdateien",
        "module.patch.unreadable": "{file}: kein lesbarer Unified-Diff ({why})",
        "module.patch.no_diff": "{file}: ändert keine Datei (keine Zeilen '--- a/...' und '+++ b/...' mit Abschnitten)",
        "module.patch.path": "{file}: „{path}“ ist kein Pfad unterhalb des Ordners von llama.cpp",
        "module.patch.fetches": "{file}: {path} würde etwas herunterladen oder einbauen, was das Framework "
                                "ausgeschaltet lässt: {line}",
        "module.patch.exists": "{file}: gibt es schon; der Diff würde sie hinzufügen",
        "module.patch.not_empty": "{file}: Der Diff würde sie löschen, aber nicht alle ihre Zeilen passen",
        "module.edit.refused": "Das Modul wurde nicht gespeichert, eine Prüfung ist fehlgeschlagen:\n{problems}",
        "module.edit.variables": "Die Variablen wurden nicht übernommen:\n{problems}",
        "module.edit.no_target": "{name}: kein Target-Ordner (target.yml fehlt)",
        "module.edit.runner": "{file}: der Stufen-Runner gehört dem Framework und wird hier nie bearbeitet",
        "module.edit.unknown": "{file}: keine Datei dieses Bearbeitungsschritts (er bearbeitet: {files})",
        "module.edit.yaml": "target.yml ist jetzt kein gültiges YAML ({why})",
        "module.edit.no_mapping": "target.yml ist jetzt keine Zuordnung (Schlüssel und Werte)",
        "module.edit.no_format":
            "Die Variablen nennen kein Format; ein Modul baut mindestens eines (zum Beispiel gguf).",
        "module.edit.no_variables": (
            "{name} enthält keine Vorlagen-Variablen (es entstand vor der allgemeinen Vorlage); ändere stattdessen "
            "seine Dateien."),
        "module.edit.no_block": (
            "{file} hat keinen Block der Vorlagen-Variablen mehr; stelle ihn wieder her (Zurücksetzen), bevor du die "
            "Variablen änderst."),
        "module.edit.needs_files": (
            "Diese Formate brauchen {files}, was {name} nicht hat; der Bearbeitungsschritt fügt keine Datei hinzu: "
            "erstelle das Modul mit diesen Formaten neu."),
        "module.edit.empty_diff":
            "das Diff ändert keine Datei (keine Zeilen '--- a/...' und '+++ b/...' mit Abschnitten)",
        "module.edit.no_add": "{file}: der Bearbeitungsschritt fügt außer Patches in modules/patches keine Datei hinzu "
                              "und löscht keine",
        "module.edit.no_rename": "{old} -> {new}: der Bearbeitungsschritt benennt keine Dateien um",
        "module.edit.mark": (
            "target.yml: die Markierung metadata.{field} ({value}) darf hier nicht entfernt oder geändert werden; "
            "das Framework setzt sie (untested: ein Lauf auf dem Board)"),
        "module.edit.taken": "Ein Target namens „{taken}“ gibt es jetzt; das Modul wurde nicht darüber gespeichert.",
        "module.repair.long": "das Diff ist länger als {count} Zeichen",
        "module.repair.danger_diff": "das Diff enthält einen gefährlichen Befehl ({danger}); es wurde verworfen",
        "module.repair.no_change": "das Diff ändert nichts an den Dateien des Moduls",
        "module.repair.no_fit": "das Diff passt nicht zu den Dateien des Moduls: {why}",
        "module.repair.no_ditto": (
            "Die Musterbibliothek kennt keine Ursache, und Ditto steht für eine Analyse nicht zur Verfügung: "
            "Repariere das Modul von Hand im Bearbeitungsschritt (Fehler und Log des fehlgeschlagenen Builds stehen "
            "dort)."),
        "module.repair.values_no_fit": "die vorgeschlagenen Werte passen nicht zum Modul: {why}",
        "module.repair.values": "Geänderte Vorlagen-Werte: {names}",
        "module.repair.other_build": "{name} braucht Nacharbeit für einen anderen Build als die Anfrage {request}",
        "module.repair.by_patterns": "Musterbibliothek",
        "module.repair.danger": "der Vorschlag enthält einen gefährlichen Befehl ({danger}); er wurde verworfen",
        "module.repair.both": "schlage entweder geänderte Variablen oder ein Diff der Dateien vor, nicht beides",
        "module.repair.variables_no_fit": "die Variablen passen nicht zum Modul: {why}",
        "module.test.tested": "getestet: Build {build} am {date} erfolgreich (llmcf {version})",
        "module.test.rework": "braucht Nacharbeit: Build {build} am {date} fehlgeschlagen",
        "module.test.rework_stage": "braucht Nacharbeit: Build {build} am {date} in der Stufe {stage} fehlgeschlagen",
        "module.test.waiting": "ein Reparaturvorschlag wartet",
        "module.test.changed": "ungetestet: seit Build {build} geändert",
        "module.test.changed_by": "ungetestet: seit Build {build} geändert ({count} Reparaturen oder Bearbeitungen)",
        "module.test.not_built": "ungetestet: noch nicht gebaut",
        "module.test.shipped": "ein mitgeliefertes Target",
        "module.repair.no_build": "{name}: kein fehlgeschlagener Build, von dem aus sich reparieren ließe ({state})",
        "module.fact.entry": "  - {text}",
        "module.danger.pipe": "einen Download direkt in eine Shell leiten",
        "module.danger.writable": "Rechte, mit denen alle schreiben dürfen",
        "module.danger.delete": "den Wurzel- oder Home-Ordner löschen",
        "module.danger.disk": "einen Datenträger überschreiben",
        "module.danger.fork_bomb": "eine Fork-Bombe",
        "module.fact.guessed": "Von der KI geraten (prüfe das zuerst):",
        "module.fact.vendor_software": (
            "Software des Herstellers, die der Image-Build hinzufügt (von der KI geschrieben; mit Netzwerkzugang "
            "installiert):"),
        "module.fact.untested":
            "Das Modul ist nicht auf echter Hardware getestet: Es wird mit der Support-Stufe community erstellt.",
        "module.image.name": "Basis-Image: {image}",
        "module.image.registry": "  Registry: {registry}; Image: {image}",
        "module.image.registry_tag": "  Registry: {registry}; Image: {image}; Tag: {tag}",
        "module.image.digest": "  Digest: {digest}",
        "module.image.by_tag": (
            "keiner - das Modul nutzt das Image über sein Tag, das der Herausgeber später auf ein anderes Image "
            "zeigen lassen kann"),
        "module.image.not_pinned": (
            "noch nicht festgelegt - der Modul-Generator lehnt dieses Image ab, bis es festgelegt ist "
            "(image@sha256:...)"),
        "module.image.official": "  Offizielles Docker-Image.",
        "module.image.other":
            "  Andere Registry: {registry}; fertig gebautes Image seines Herausgebers, vom Framework nicht geprüft.",
        "module.image.network":
            "  Der Image-Build läuft mit Netzwerkzugang auf diesem Rechner, außerhalb der Build-Sandbox.",
        "module.image.why": "  Warum dieses Image (von der KI geschrieben): {reason}",
        "module.image.no_reason": "  Die KI hat für dieses Image keinen Grund genannt.",
        "module.propose.value": "{path} = {value}  [{source}, Sicherheit {confidence}]",
        "module.propose.from_template": "die Vorlage",
        "module.propose.no_source": "keine Quelle",
        "module.propose.not_found": "weder in der Probe noch in der Dokumentation gefunden",
        "module.propose.archive_confirmed": "Archiv {entry}, von dir bestätigt",
        "module.propose.archive_used": "Archiv {entry}, unbestätigt, auf deine Entscheidung hin verwendet",
        "module.propose.empty": "  {path}: leer, {why}",
        "module.propose.check": "  Prüfung {path}: {why}",
        "module.propose.refused": "Abgelehnt: {values}",
        "module.propose.cannot": "Ditto konnte keine Werte vorschlagen: {why}",
        "module.propose.indented": "  {text}",
        "module.propose.pending": (
            "{format}.{path} = {value}  [Archiv {entry}, unbestätigt: {sources} von {needed} unabhängigen Domains]: "
            "wartet auf deine Entscheidung"),
        "module.propose.pending_foreign": (
            "{format}.{path} = {value}  [Archiv {entry}, unbestätigt und ungeprüft, aus der Datei {file} eines anderen "
            "Rechners]: wartet auf deine Entscheidung"),
        "module.propose.pending_confirmed": (
            "{format}.{path} = {value}  [Archiv {entry}, bestätigt, mit einer Variante für diese Hardware]: wartet auf "
            "deine Entscheidung"),
        "module.propose.variant": "  Variante für diese Hardware: {value} ({text})",
        "module.propose.other_variant": "diese Variante gehört nicht zu dem Wert, der wartet",
        "module.propose.not_waiting": "dieser Wert wartet in diesem Vorschlag nicht auf eine Entscheidung",
        "module.propose.other_entry": "der angenommene Eintrag ist nicht der, auf dem dieser Wert beruht",
        "module.propose.needs_archive": "zum Bestätigen wird Dittos Archiv gebraucht",
        "module.propose.archive_variant": "Archiv {entry}, eine Variante für diese Hardware, auf deine Entscheidung",
        "module.propose.skipped_confirmed": "du hast den Archiv-Eintrag {entry} nicht verwendet",
        "module.propose.skipped": "du hast den unbestätigten Archiv-Eintrag {entry} nicht verwendet",
        "module.propose.format": "Format {id}:",
        "module.propose.gaps": (
            "Der Entwurf hat Lücken: Fülle sie, bevor das Modul erstellt wird (im Formular des Assistenten oder mit "
            "den Fragen der Kommandozeile je Wert)."),
        "module.propose.pending_note": (
            "Ein Wert, der auf einem unbestätigten Eintrag in Dittos Archiv beruht oder dort eine Variante für diese "
            "Hardware hat, wird nur verwendet, wenn du es "
            "entscheidest: Der Modul-Assistent fragt danach, und module propose-values fragt, wenn du es selbst "
            "startest."),
        "module.propose.uncited":
            "keine Quelle dafür angegeben (ein Wert wird aus der Probe oder der Dokumentation gelesen, nie geraten)",
        "module.propose.cites_excerpt": "er nennt S{number}, das es nicht gab",
        "module.propose.cites_claim": "er nennt A{number}, das es nicht gab",
        "module.propose.hardware":
            "ein Wert der Hardware selbst kommt aus der Probe oder der Vorlage, nie aus Dittos Archiv",
        "module.propose.from_archive": "Archiv {entry}",
        "module.propose.from_probe": "Probe {name}",
        "module.propose.cites_probe": "er nennt den Schlüssel {name} der Probe, den sie nicht enthält",
        "module.propose.not_template":
            "die Vorlage legt ihn nicht fest, deshalb braucht er die Probe oder die Dokumentation als Quelle",
        "module.propose.bad_id": "eine Format-ID {name}, die keine einfache ID ist",
        "module.propose.no_variable": "{format}.{path}: die Vorlage hat keine solche Variable",
        "module.propose.danger": "{format}.{path}: abgelehnt, er enthält einen gefährlichen Befehl ({danger})",
        "module.propose.not_claimed": "der Wert ist nicht das, was der Archiv-Eintrag {entry} sagt",
        "module.propose.no_probe_file": "Probe-Datei nicht gefunden: {path}",
        "module.propose.missing": "eine Hardware-Probe des Boards oder den Namen des Boards und sein SoC",
        "module.propose.next_or_name": "Importiere die Probe des Boards, oder nenne das Board und sein SoC.",
        "module.propose.next": "Importiere zuerst die Probe des Boards.",
        "module.propose.entry": "{name}  [{source}, Sicherheit {confidence}]",
        "module.propose.gap_comment": "Lücke, daraus wurde nichts: {name}: {why}",
        "module.propose.cannot_entries": "Ditto konnte keine Einträge vorschlagen: {why}",
        "module.propose.gap": "{name}: daraus wurde nichts, {why}",
        "module.propose.check_entry": "Prüfung {name}: {why}",
        "module.propose.gaps_entries":
            "Der Entwurf hat Lücken: Fülle sie oder lass den Eintrag weg, bevor das Modul erstellt wird.",
        "module.propose.uncited_entry": (
            "keine Quelle dafür angegeben (ein Eintrag wird aus der Probe oder der Dokumentation gelesen, nie "
            "geraten)"),
        "module.propose.source_name": "die genannte Quelle nennt {name} nicht",
        "module.propose.source_version": "die genannte Quelle nennt die Version {version} nicht",
        "module.propose.source_sha": "die genannte Quelle nennt diesen sha256 nicht",
        "module.propose.danger_entry": "{name}: abgelehnt, er enthält einen gefährlichen Befehl ({danger})",
        "module.deps.in_store": "in deinem Hersteller-Speicher",
        "module.deps.fetch": "hol sie mit deiner eigenen Zustimmung zur Lizenz von {url}",
        "module.deps.no_check": "{program} ist kein Programm, das eine Prüfung starten darf",
        "module.deps.exited": "die Prüfung endete mit {code}",
        "module.check.row": "Zeile {row}: {why}",
        "module.check.yes_no": "{field}: ja oder nein",
        "module.client.local": "eine lokale KI-App (stdio)",
        "module.client.token": "die KI-App mit dem Token „{name}“",
        "module.client.any": "eine KI-App",
        "module.client.self_reported": "{caller} ({client}, eigene Angabe)",
        "module.board.value.gen_ts": "Erzeugung {n} Tokens/s",
        "module.board.value.prompt_ts": "Prompt {n} Tokens/s",
        "module.board.value.first_token_ms": "erstes Token {n} ms",
        "module.board.value.memory_usage_mb": "Speicher {n} MB",
        "module.board.value.cpu_usage_percent": "CPU {n} %",
        "module.board.old_format": "{count} Einträge im alten Format wurden übergangen: {names}",
        "module.board.row": "{model} {quantization}: {values} [{source}]",
        "module.board.no_values": "keine Werte",
        "module.board.recommended": "empfohlene Quantisierung: {types}",
        "module.board.memory": "Speicherprofil: {memory}; Optimierungsstufe: {level}",
        "module.board.low_memory": "wenig Speicher",
        "module.board.medium_memory": "mittlerer Speicher",
        "module.board.high_memory": "viel Speicher",
        "module.board.options": "llama.cpp-Optionen (aus dem Build-Rezept): {options}; Compiler-Flags: {flags}",
        "module.board.cpu": "CPU: {cpu} ({features})",
        "module.board.no_features": "keine optionalen Fähigkeiten",
        "module.board.note": "Hinweis: {text}",
        "module.board.sizes": "Modellgrößen: {text}",
        "module.board.variant": "  Hinweis: kein eigenes Profil; mit {chip} wählst du {board}. {reason}",
        "module.board.sourced": "{text} (Quelle: {source})",
        "module.board.no_profile": "kein Optimierungsprofil",
        "module.board.benchmark": "  Benchmark: {row}",
        "module.board.no_benchmark": "  Benchmark: keiner aufgezeichnet",
        "module.board.from_probe": "die Probe des Boards",
        "module.board.from_most": "der größte Speicher, mit dem es {board} gibt",
        "module.board.measured": "gemessen von llmcf (Board {board}, {date})",
        "module.board.published": "veröffentlicht: {url} (gelesen {date})",
        "module.board.unmeasured": "ungemessen (eine Schätzung, ohne Messung oder Veröffentlichung dahinter)",
        "module.board.variant_note": "{chip} hat kein eigenes Board und wird als {board} gebaut: {reason}",
        "module.board.unknown": "{board} ist keines der Boards ({known})",
        "module.board.not_offered": "für {board} nicht angeboten: {types}",
        "module.board.unknown_row": "{board} ist keines der Boards",
        "module.runner.own": (
            "Dieses Target bringt einen eigenen Stufen-Runner mit ({names}); er wird übergangen, und der "
            "Stufen-Runner des Frameworks wird benutzt. Die Stufen-Module, target.yml und das Dockerfile des Targets "
            "bleiben, wie sie sind."),
        "module.stages.block": "target.yml: „stages“ muss ein Block mit den Plätzen {slots} sein.",
        "module.stages.no_slot": "target.yml: „stages“ hat keinen Platz „{slot}“ (die Plätze: {slots}).",
        "module.stages.name": (
            "target.yml: „{name}“ im Platz {slot} ist kein gültiger Modulname (Kleinbuchstaben, Ziffern und _, keine "
            "der vier Stufen)."),
        "module.stages.tune": (
            "target.yml: „{name}“ im Platz {slot} ist nicht erlaubt: die Stufe tune gehört dem Framework (die "
            "Messung des Tuning-Jobs, tune.sh der Laufzeit-Schicht)."),
        "module.stages.benchmark": (
            "target.yml: „{name}“ im Platz {slot} ist nicht erlaubt: benchmark_module.sh läuft nie in einem Build "
            "(es würde diesen Build-Rechner messen; ein Modell für ein Board wird auf dem Board gemessen)."),
        "module.stages.no_file": "target.yml: der Platz {slot} nennt {name}, aber modules/{name}_module.sh fehlt.",
        "module.stages.twice": "target.yml: {name} steht in mehr als einem Platz.",
        "module.prebuilt.release": "lädt ein Release-Archiv von llama.cpp herunter",
        "module.prebuilt.lookup": "fragt die Release-Archive von llama.cpp ab",
        "module.prebuilt.names_release": "nennt ein Release-Archiv von llama.cpp",
        "module.prebuilt.wheels": "installiert fertig gebaute llama-cpp-python-Wheels",
        "module.prebuilt.binaries": "lädt llama.cpp-Programme herunter ({name})",
        "module.prebuilt.package": "installiert ein fertig gebautes llama.cpp-Paket",
        "module.prebuilt.image": "holt ein fertig gebautes llama.cpp-Image ({image})",
        "module.prebuilt.copies": "kopiert llama.cpp-Programme aus dem Image {image}",
        "module.prebuilt.copies_stage":
            "kopiert llama.cpp-Programme aus dem Image {image} (Stufe {stage}), das sie nicht baut",
        "module.prebuilt.names_binary": "nennt ein llama.cpp-Programm ({name})",
        "module.prebuilt.names_archive": "nennt ein Archiv oder Image von llama.cpp",
        "module.prebuilt.advice": (
            "{finding}; das Framework gibt Rezepte weiter, keine fertigen Programme: baue llama.cpp mit dem "
            "gemeinsamen Rezept aus dem Quellcode"),
        "module.switch.toolchain":
            "nennt eine Toolchain-Datei des Moduls; der Build nutzt die Toolchain-Datei des Build-Plans für das Board",
        "module.switch.module_path":
            "lässt CMake CMake-Module aus anderen Ordnern laden, die jede Option setzen können",
        "module.switch.rules_override": "lässt CMake eine CMake-Datei ausführen, die jede Option setzen kann",
        "module.switch.script": "CMake führt mit -C oder -P ein Skript aus, und ein Skript kann jede Option setzen",
        "module.switch.folders": "-S und -B wählen den Quell- und den Build-Ordner, die der Build-Plan festlegt",
        "module.switch.preset": "eine Preset-Datei kann jede Option und eine Toolchain setzen",
        "module.switch.mode": "startet eine andere Betriebsart von CMake, keine Option der Konfiguration",
        "module.switch.view": "konfiguriert nichts (nur Anzeige)",
        "module.switch.writes": "schreibt Dateien außerhalb des Build-Ordners",
        "module.switch.debugger": "wartet auf einen Debugger",
        "module.switch.no_value": "nicht -DNAME=WERT",
        "module.switch.variable": "{name} {why}",
        "module.switch.never": "{name} lädt beim Konfigurieren etwas herunter und wird nie gesetzt",
        "module.switch.program":
            "{name} lässt CMake oder den Build ein anderes Programm ausführen, das ändern kann, was gebaut wird",
        "module.switch.cache": "{name} setzt nur der Abhängigkeiten-Speicher von llmcf",
        "module.switch.prefix": "CMAKE_PREFIX_PATH nennt nur Ordner im Build-Container (absolute Pfade)",
        "module.switch.warning": "keine Warn-Option von CMake (eine Compiler-Warnung gehört in die C-Flags)",
        "module.switch.unknown": "keine CMake-Option, die das Framework kennt",
        "module.schema.driver_key": "driver_min und driver_recommended brauchen driver_key",
        "module.schema.sdk_lines": "sdk.also nennt je Hauptversion eine Version, jede einmal (angegeben: {lines})",
        "module.schema.gpu_memory": "gpu_memory ist gesetzt, aber quantize_on ist nicht gpu",
        "module.schema.default_type": "default_quantization {type} steht nicht in quantizations",
        "module.schema.board_types": "board_quantizations[{board}] nennt unbekannte Typen {types}",
        "module.schema.board_default": "board_default_quantization[{board}] {type} ist auf diesem Board nicht erlaubt",
        "module.schema.unknown_types": "{field} nennt unbekannte Typen {types}",
        "module.schema.imatrix": "needs_imatrix ist gesetzt, aber imatrix ist false",
        "module.schema.aliases": "aliases zeigen auf unbekannte Typen {names}",
        "module.schema.default_board": "default_board {board} ist keines der Boards",
        "module.schema.format_boards": "das Format {format} nennt unbekannte Boards {boards}",
        "module.schema.variant_board":
            "die Variante {chip} ist eines der Boards; eine Variante ist ein Chip ohne Board",
        "module.schema.variant_unknown": "die Variante {chip} nutzt das unbekannte Board {board}",
        "module.schema.advisory": "die Hinweis-Flags müssen einfache Optionen wie -mcpu=cortex-a76 sein: {flags}",
        "module.schema.cmake_option": "cmake_options: {name} ist keine einfache CMake-Option",
        "module.schema.native": (
            "cmake_options: GGML_NATIVE muss OFF sein (der Build für ein Board ist ein Cross-Build; ON würde die CPU "
            "des Build-Rechners nehmen)"),
        "module.schema.cpu_flags": "cpu_flags müssen einfache Optionen wie -march=armv8.2-a sein: {flags}",
        "module.schema.cpu_native": "cpu_flags: native ist die CPU des Build-Rechners, nie die des Boards",
        "module.schema.cpu_aarch32": (
            "cpu_flags: -mfpu und -mfloat-abi sind AArch32-Optionen; ein arm64-Compiler lehnt sie ab (NEON gehört zu "
            "jedem ARMv8-A)"),
        "module.schema.cpu_features":
            "cpu_features: ein arm64-Board hat nur ARM-Fähigkeiten (neon, dotprod, fp16, i8mm, sve)",
        "module.schema.published": "ein veröffentlichter Wert braucht url und das Datum, an dem er gelesen wurde",
        "module.schema.measured": "ein gemessener Wert braucht die Bezeichnung des Boards und das Datum der Messung",
        "module.schema.unmeasured":
            "ein ungemessener Wert hat keine url und kein Board: gib kind published oder measured an",
        "module.schema.dots": "{field}: kein „..“ in einem Pfad",
        "module.schema.command": (
            "command: 'llama.cpp', ein absoluter Pfad im Build-Image, ein einfacher Programmname, "
            "modules/NAME_module.sh oder scripts/NAME.py"),
        "module.schema.arg_word": (
            "args: „{word}“ ist nicht ein einzelnes einfaches Wort (Buchstaben, Ziffern und . , : = + / @ % _ - "
            "sowie die Platzhalter)"),
        "module.schema.arg_placeholder": "args: unbekannter Platzhalter {name} (bekannt: {known})",
        "module.schema.arg_brace": "args: „{word}“ hat eine geschweifte Klammer außerhalb eines Platzhalters",
        "module.schema.library_source":
            "Laufzeit-Bibliothek {name}: darf nicht weitergegeben werden, deshalb sagt source_url, wo du sie holst",
        "module.schema.vendor_direct": (
            "Hersteller-Datei {name}: direct braucht ihren sha256 und ihre Größe (das Framework lädt nur eine "
            "festgelegte Datei herunter; ohne diese Angaben lädst du sie selbst herunter)"),
        "module.schema.types": "quantizations: einfache Typnamen (Buchstaben, Ziffern, _): {names}",
        "module.schema.types_once": "quantizations: jeder Typ nur einmal",
        "module.schema.input_once": "input: jedes Format nur einmal",
        "module.schema.llama_gguf": "der llama.cpp-Konverter erzeugt nur das Format gguf",
        "module.schema.gguf_llama": "gguf ist das llama.cpp-Format der Vorlage: sein Konverter ist llama.cpp",
        "module.schema.llama_args":
            "der llama.cpp-Konverter nimmt hier keine Argumente an (die GGUF-Stufen rufen ihn auf)",
        "module.schema.gguf_extension": "die Dateiendung des Formats gguf ist gguf",
        "module.schema.llama_cpu": "der llama.cpp-Konverter quantisiert auf der CPU",
        "module.schema.libraries_once": "runtime_libraries: jeder Name nur einmal",
        "module.schema.source_image": (
            "ein Quell-Image wird mit image (name@sha256:DIGEST) oder mit archive (dem sha256 der Datei) angegeben, "
            "mit einem von beiden"),
        "module.schema.source_files": "{image}: jeder Dateipfad nur einmal",
        "module.schema.check_words":
            "check: nur einfache Wörter (kein Anführungszeichen, Leerzeichen, $, Backtick oder ;): {word}",
        "module.schema.check_program": "check: das erste Wort ist ein Programm mit seinem Namen oder absoluten Pfad",
        "module.schema.check_known": "check: eine Prüfung sieht nur nach; ihr Programm ist eines von {known}",
        "module.schema.system_package":
            "ein Systempaket heißt so, wie Debian es nennt (Kleinbuchstaben, Ziffern, + . -)",
        "module.schema.pip_name": "ein pip-Paket heißt so, wie der Index es nennt",
        "module.schema.pip_sha": "ein pip-Paket trägt den sha256 seines Wheels: Es wird mit Hash-Prüfung installiert",
        "module.schema.vendor_page":
            "eine Hersteller-Seite braucht url, die Adresse der Download-Seite des Herstellers",
        "module.schema.vendor_bound": (
            "eine Hersteller-Datei ist an eine Lizenz gebunden: Sie darf nicht weitergegeben werden (nimm für das, "
            "was weitergegeben werden darf, eine Laufzeit-Bibliothek mit redistributable)"),
        "module.schema.vendor_licence":
            "eine Hersteller-Datei braucht licence_url: Du liest die Lizenz, bevor die Datei geholt wird",
        "module.schema.vendor_name":
            "eine Hersteller-Datei heißt so, wie der Hersteller sie veröffentlicht (Buchstaben, Ziffern, . _ + -)",
        "module.schema.vendor_only": "licence_url und dest gehören zu einer Hersteller-Datei",
        "module.schema.dest_dots": "dest: kein „..“ in einem Pfad",
        "module.schema.formats_once": "formats: jede id nur einmal",
        "module.schema.dependencies_once": "dependencies: jeder Name je Art nur einmal",
        "module.schema.platforms": "platforms: linux/amd64 oder linux/arm64",
        "module.schema.requirement":
            "keine einfache Anforderung, kein https-Index und keine Anforderungsdatei von llama.cpp: {line}",
        "module.schema.pip_group": "eine pip-Gruppe nennt Anforderungen oder Anforderungsdateien von llama.cpp",
        "module.schema.tools": "tools: keine einfache Anforderung: {line}",
        "module.schema.preset":
            "formats: „{name}“ ist keine Voreinstellung (gguf, {known}); gib stattdessen die Werte des Formats an",
        "module.schema.format_entry":
            "formats: jeder Eintrag sind die Werte eines Formats oder der Name einer Voreinstellung",
        "module.schema.origin": "{kind} kommt von {known}, nicht von {origin}",
        "module.recipe.local": (
            "Nur aus dem Build eines Hugging-Face-Modells an einem bekannten Commit kann ein Rezept werden; ein "
            "lokales Modell können andere nicht neu bauen."),
        "module.recipe.no_target": "Der Build hat sein Target nicht aufgezeichnet.",
        "module.recipe.no_fingerprint":
            "Der Build hat den Fingerabdruck seines Targets nicht aufgezeichnet (mit einer älteren Version gebaut).",
        "module.recipe.no_artifact": "Der Build nennt kein Haupt-Artefakt.",
        "module.recipe.repo": "keine Repository-ID von Hugging Face",
        "module.recipe.created": "created braucht eine Zeitzone (UTC)",
        "module.edit.none_open": "es sind keine Dateien offen",
        "said.either": "{first} oder {last}",
        "said.check.missing": "Pflichtfeld",
        "said.check.extra_forbidden": "dieses Feld gibt es hier nicht",
        "said.check.string_type": "ein Text wird erwartet",
        "said.check.list_type": "eine Liste wird erwartet",
        "said.check.dict_type": "eine Zuordnung (Schlüssel und Werte) wird erwartet",
        "said.check.int_type": "eine ganze Zahl wird erwartet",
        "said.check.int_parsing": "eine ganze Zahl wird erwartet",
        "said.check.float_type": "eine Zahl wird erwartet",
        "said.check.float_parsing": "eine Zahl wird erwartet",
        "said.check.bool_type": "ja oder nein wird erwartet",
        "said.check.bool_parsing": "ja oder nein wird erwartet",
        "said.check.string_too_short": "mindestens {min_length} Zeichen",
        "said.check.string_too_short_one": "mindestens {min_length} Zeichen",
        "said.check.string_too_long": "höchstens {max_length} Zeichen",
        "said.check.string_too_long_one": "höchstens {max_length} Zeichen",
        "said.check.string_pattern_mismatch": "der Text passt nicht zum Muster {pattern}",
        "said.check.too_short": "mindestens {min_length} Einträge, nicht {actual_length}",
        "said.check.too_short_one": "mindestens {min_length} Eintrag, nicht {actual_length}",
        "said.check.too_long": "höchstens {max_length} Einträge, nicht {actual_length}",
        "said.check.too_long_one": "höchstens {max_length} Eintrag, nicht {actual_length}",
        "said.check.literal_error": "erlaubt: {expected}",
        "said.check.greater_than_equal": "mindestens {ge}",
        "said.check.less_than_equal": "höchstens {le}",
        "said.check.greater_than": "größer als {gt}",
    },
}
