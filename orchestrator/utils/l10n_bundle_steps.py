#!/usr/bin/env python3
"""
What the board bundles say, in English and German: the plan with its checks, notes, warnings and problems
(runtime/bundle/generator.py), the board's packages and the last runs (service.py), a run on a board (board.py), the
root helper's build (root_helper.py), a variable's check (manifest.py) and what the board's measurement leaves
(runtime/device/measure.py). Sentences of utils/said.py: a window reads them in its own language, the command line and
an AI in English.
"""

TEXTS = {
    "en": {
        "bnd.chk.built": "{project} built for {arch} with the CPU features {features}",
        "bnd.chk.built_base": "{project} built for {arch} with the CPU features of its base level",
        "bnd.reach.route": "{route} -> {engine} {path} ({protocol}, up to {limit} KB, {seconds} s)",
        "bnd.reach.route_stream": "{route} -> {engine} {path} ({protocol}, up to {limit} KB, {seconds} s, stream)",
        "bnd.clock.hwclock": "The board keeps its last known time across a restart now (fake-hwclock).",
        "bnd.clock.timesyncd":
            "The board keeps its last known time across a restart now (systemd-timesyncd's clock file).",
        "bnd.clock.own": "The board has a working clock of its own; nothing to set up.",
        "bnd.clock.cannot": (
            "The board cannot keep its time across a restart: neither fake-hwclock nor systemd-timesyncd is there "
            "(llmcf-install's install_package brings fake-hwclock after your yes: the board's packages, from its own "
            "sources or a board preload)."),
        "bnd.clock.not_set_up": "Keeping the board's time across a restart was not set up: {result} {detail}",
        "bnd.no_preset": "no preset {preset} (presets: {presets})",
        "bnd.id": "the bundle id is lower-case letters, digits, '.', '_' and '-'",
        "bnd.no_blocks": "pick at least one building block",
        "bnd.no_block": "no building block {block}",
        "bnd.enterprise": (
            "block {block} is {trust}: enterprise mode takes only the framework's blocks and blocks installed from "
            "the signed community index"),
        "bnd.own_yes": "block {block} is not signed: it is used only after your yes",
        "bnd.signed_file": "block {block} is signed by its author, installed from a file (not from the signed index)",
        "bnd.no_component": "values or files for {component}, which is no component of this bundle",
        "bnd.ctx": "{component}: context {ctx} tokens from the board's measurement",
        "bnd.kv": "{component}: KV cache {kv} from the board's measurement",
        "bnd.needed": "{component}: {name} is needed",
        "bnd.no_variable": "{component}: the block {block} has no variable {name}",
        "bnd.port_twice": "{first} and {second} both want port {port}",
        "bnd.no_builder": "{name} is built by the framework, and no builder was given",
        "bnd.licence_form": "{component}: the licence of the {role} is an SPDX identifier or a short word",
        "bnd.licence_name": "{component}: name the licence of the {role} (for example apache-2.0, mit, llama3)",
        "bnd.file_gone": "{component}: the {role} file is not there",
        "bnd.file_format": "{component}: the {role} file is no {formats} file",
        "bnd.own_program": (
            "{component}: its program is one you picked: the framework did not build it from a pinned source and "
            "cannot tell what it does beyond its architecture"),
        "bnd.address": "{component}: the {role} address is no plain https address",
        "bnd.online_pin": "{component}: an online {role} needs its pinned sha256 and size",
        "bnd.http": "{component}: plain http only to an address in the own network; use https",
        "bnd.file_size": "{component}: the {role} file has {size}, outside what the block takes",
        "bnd.file_reason": "{component}: the {role} file: {why}",
        "bnd.ctx_large": (
            "{component}: a context of {ctx} tokens does not fit: the board's measurement leaves room for {limit} "
            "tokens with this model"),
        "bnd.start_needs": "{component}: the block's start needs {name} that is not chosen",
        "bnd.reason": "{component}: {why}",
        "bnd.lan": (
            "{component}: the local network only with TLS: the board makes the gateway's own certificate on its "
            "first start, and the first check over the board's SSH session pins its SHA-256 fingerprint; a client on "
            "the network sends the gateway's bearer token"),
        "bnd.autostart": "{component}: autostart needs systemd; the board runs {init}",
        "bnd.no_llm": "no language model on the board (your choice): the bundle's parts use a model off the board",
        "bnd.mem.llm": (
            "the language model does not fit on this board by its measurement: {why}; leave the llm block out to run "
            "the model off the board"),
        "bnd.mem.short_llm": (
            "the bundle needs about {need} MB of memory, the board's measurement leaves {usable} MB for it ({free} "
            "MB free at rest less the measured reserve of {reserve} MB); leave the llm block out to run the model "
            "off the board, or choose a smaller model"),
        "bnd.mem.tight":
            "the bundle takes about {need} of the {usable} MB the board's measurement leaves: little room is left",
        "bnd.mem.measured_llm": (
            "measured: about {need} MB needed ({llm} MB for the language model as measured on the board), {usable} "
            "MB usable"),
        "bnd.mem.short": (
            "the bundle needs about {need} MB of memory, the board's measurement leaves {usable} MB for it ({free} "
            "MB free at rest less the measured reserve of {reserve} MB)"),
        "bnd.mem.measured": "measured: about {need} MB needed, {usable} MB usable",
        "bnd.mem.not_measured": "the board was not measured",
        "bnd.mem.unmeasured":
            "planned without the board's measurement (your yes): the memory check uses the probe's declared RAM",
        "bnd.mem.short_ram": (
            "the bundle needs about {need} MB of memory, the board has {usable} MB for it ({ram} MB with a reserve "
            "for the system)"),
        "bnd.mem.tight_ram": "the bundle takes about {need} of {usable} MB: little room is left",
        "bnd.mem.ram": "about {need} MB needed, {usable} MB usable ({ram} MB on the board)",
        "bnd.mem.unknown": "the board's probe does not say its memory; probe it again to check the bundle fits",
        "bnd.mem.unknown_need": "about {need} MB needed; the probe does not say the board's memory",
        "bnd.root.only": (
            "the root actions run only through llmcf-install, the framework's root helper the bundle carries, after "
            "the person's own yes for them in the CLI or the Board bundle window (never through an AI); the "
            "installer stops before them (choose the unprivileged-only variant to skip them)"),
        "bnd.root.no_sudo":
            "the board has no sudo: llmcf-install cannot run there; the unprivileged-only variant still works",
        "bnd.old_probe": (
            "the board's probe is older than its access facts (SSH server, sudo, init system); probe it again for a "
            "full check"),
        "bnd.manifest": "the manifest: {why}",
        "bnd.harness.root": (
            "{component}: a harness runs its own installer as root through llmcf-install; the unprivileged-only "
            "variant cannot take it"),
        "bnd.harness.unknown": "{component}: the harnesses taken in on this computer are not known to this plan",
        "bnd.harness.record": "{component}: the harness record does not read: {why}",
        "bnd.harness.no_yes": "{component}: the harness {harness} names no assume-yes switch of its own",
        "bnd.gw.no_route": (
            "{gateway}: the gateway has no route to {component} (block {block} says no reach); it is reached on its "
            "own port only"),
        "bnd.gw.none": "{gateway}: no block of the bundle says how the gateway reaches it",
        "bnd.gw.routes": "{gateway}: the gateway's routes: {why}",
        "bnd.gw.needs_llm": "{gateway}: the gateway needs the bundle's llm component (block llm-llama-server)",
        "bnd.gw.set_by": "{gateway}: {name} is set by the bundle from {source} ({value})",
        "bnd.gw.speech": (
            "{gateway}: the gateway's speech route reaches an engine whose block declares it (the whisper blocks "
            "do); {block} declares none, so the speech route answers 501"),
        "bnd.gw.set_by_kind": "{gateway}: {name} is set by the bundle from its {kind} component",
        "bnd.eng.unknown": (
            "all together about {together} MB ({engines} for the engines, {rest} for the rest); in turn about {one} "
            "MB; the board's memory is not known; your choice: {choice}"),
        "bnd.eng.turn_short": (
            "in turn does not fit either: the largest engine, {engine}, needs about {mb} MB, with the rest of the "
            "bundle ({rest} MB) and the reserve ({reserve} MB) {need} MB of the board's {available} MB; choose a "
            "smaller model"),
        "bnd.eng.one_by_one": (
            "the engines do not fit all together, but one after another they do ({need} of {available} MB): choose "
            "to load the engines in turn"),
        "bnd.eng.one_engine": "in turn changes nothing with one engine",
        "bnd.eng.idle": (
            "{gateway}: idle_stop_minutes stops the engines through their units: it needs the gateway's own unit and "
            "the engines' units (autostart)"),
        "bnd.eng.turn_needs": (
            "loading the engines in turn needs the gateway with its own unit and the engines' units (autostart for "
            "the gateway and each engine), not the unprivileged-only variant"),
        "bnd.eng.turn_units":
            "in turn the gateway starts and stops each engine through its own unit: give each engine autostart",
        "bnd.eng.turn_others": (
            "in turn: the gateway starts the speech and vision engines for requests through itself (its speech route "
            "and chats with images); a program that calls them on their own ports finds them stopped while another "
            "engine runs"),
        "bnd.eng.no_unit": (
            "{gateway}: without its own unit (autostart) the gateway does not start or stop the engines; their units "
            "start at boot"),
        "bnd.eng.turn_boot": (
            "in turn: the engines' units are installed but not started at boot; the gateway starts the language "
            "model at its own start and each other engine when a request needs it"),
        "bnd.eng.may": (
            "{gateway}: its account may start, stop and restart exactly {units} (a polkit rule through "
            "llmcf-install; on a board without polkit's rules a sudoers file with exactly these systemctl commands)"),
        "bnd.cg.measured": (
            "{component}: its unit's memory from the board's measurement: slowed above {high} MB, stopped above "
            "{most} MB"),
        "bnd.cg.own": "{component}: its unit's memory limit {most} MB from its measurement on the board",
        "bnd.cg.uploads": (
            "{component}: its unit's memory limit {most} MB: room for the audio uploads and images of the requests "
            "in flight"),
        "bnd.cg.floor": (
            "{component}: new requests wait while the board has less than {floor} MB free (half the reserve the "
            "board's measurement keeps free)"),
        "bnd.chk.offline_on": "on: online items only from the own network",
        "bnd.chk.offline_off": "off: the board fetches pinned online items itself",
        "bnd.chk.of": "of the {usable} MB the board's measurement leaves",
        "bnd.mem.component": "{component}: it needs about {need} MB, the board's measurement leaves {usable} MB",
        "bnd.chk.package": (
            "{component}: the board's {project} package is built for {arch}, the board runs {board}; build it again "
            "from the board's probe"),
        "bnd.card.not_here": (
            "{component}: the model card is not a local file here; the engine checks it against the model when it "
            "starts"),
        "bnd.card.bad": "{component}: the model card: {why}",
        "bnd.card.arch": "{component}: the vision engine runs on aarch64 Rockchip boards, the board is {arch}",
        "bnd.vis.start": (
            "{component}: the board's llama.cpp runtime package was packaged before its start script took --mmproj; "
            "package it again (the framework does so when the pinned source is cached: build the board's runtime)"),
        "bnd.vis.not_here": (
            "{component}: the model or its projector is not a local file here; the pair is checked by llama-server "
            "on the board when it loads them"),
        "bnd.vis.no_projector": (
            "{component}: the mmproj file is no multimodal projector with a vision encoder (general.architecture "
            "clip, clip.has_vision_encoder)"),
        "bnd.vis.bases": "{component}: the model ({model}) and the projector ({projector}) are of different bases",
        "bnd.vis.width": (
            "{component}: the projector's width ({projector}) is not the model's embedding width ({model}); "
            "llama-server refuses a pair whose widths do not fit"),
        "bnd.vis.swapped":
            "{component}: the projector is much larger than the model; check that the two files are not swapped",
        "bnd.st.no_id": "not a bundle id",
        "bnd.st.none": "no bundle {bundle} in this framework's store",
        "bnd.st.manifest": "the manifest of bundle {bundle} does not read: {why}",
        "bnd.st.changed": "{name}: missing or changed since the bundle was built",
        "bnd.st.installer": "install.sh is not this framework's installer (build the bundle again)",
        "bnd.st.steps": "steps.tsv is not the one of its manifest",
        "bnd.st.unsigned": "{name} carries no signature of the framework's signing key",
        "bnd.st.no_helper": "the bundle's root actions need llmcf-install, which it does not carry (build it again)",
        "bnd.st.helper_changed": "llmcf-install changed since the bundle was built",
        "bnd.st.unsigned_helper": "llmcf-install carries no signature of the framework's signing key",
        "bnd.st.person": "Only the person deletes stored bundles, in the GUI or at a terminal.",
        "bnd.st.no_trash": "The trash is not available; nothing was deleted.",
        "bnd.st.no_audit": "The audit log is not available, so nothing was deleted.",
        "bnd.st.audit_failed": "The audit log cannot record the deletion; nothing was deleted.",
        "bnd.st.no_folder": "not a bundle folder",
        "bnd.build.signer":
            "the framework's signing key is needed to sign the bundle (its secrets store did not open)",
        "bnd.build.no_manifest": "the bundle cannot be built: its plan has no manifest",
        "bnd.build.no_helper": (
            "the bundle's root actions need llmcf-install for the board's architecture, and none was made; build it "
            "again (or choose the unprivileged-only variant)"),
        "bnd.build.exists": "bundle {bundle} exists already",
        "bnd.build.other": "{component}: {name} is not the one of the plan; plan again",
        "bnd.build.changed": "{component}: the {role} file changed since the plan; plan again",
        "bnd.build.arch": "llmcf-install was built for {target}, the board runs {board}",
        "bnd.build.helper": "llmcf-install changed since it was built; build the bundle again",
        "bnd.var.type": "{name}: unknown variable type {type}",
        "bnd.var.no_yes_no": "{name}: a {type} is a number, not yes/no",
        "bnd.var.whole": "{name}: {type} must be a whole number, not {value}",
        "bnd.var.range": "{name}: {type} must be from {low} to {high}",
        "bnd.var.yes_no": "{name}: yes or no, not {value}",
        "bnd.var.text": "{name}: a {type} is text",
        "bnd.var.account": "{name}: an account name (lower-case letters, digits, '_', '.', '-'; never root)",
        "bnd.var.choice": "{name}: one of {choices}",
        "bnd.var.word": "{name}: only letters, digits, '.', '_' and '-' (not starting with '.' or '-'), not {value}",
        "bnd.svc.no_source":
            "configs/llama_runtime.yml names no pinned {project} source; this installation cannot build it",
        "bnd.svc.llama_missing":
            "the board's llama.cpp runtime package is not ready ({why}); build the board's runtime first",
        "bnd.svc.package_missing": (
            "the board's {project} package is not ready ({why}); the framework builds it for the board when you "
            "build the bundle, after your yes"),
        "bnd.svc.building": "building {project} for board {board} in the builder container",
        "bnd.svc.fetching": "fetching the pinned {project} source",
        "bnd.svc.no_plan": "{project} cannot be planned for this board: {why}",
        "bnd.svc.source": "the pinned {project} source: {why}",
        "bnd.svc.no_build": "{project} could not be built for the board: {why}",
        "bnd.svc.no_package": "{project} could not be packaged for the board: {why}",
        "bnd.svc.cancelled": "the build of {project} was cancelled; nothing was built",
        "bnd.svc.no_probe": "board {board} has no stored probe; probe it first",
        "bnd.rh.no_program": "{program} is no program of the framework's Rust workspace",
        "bnd.svc.choose": "choose a preset or at least one block",
        "bnd.svc.size": "{option} takes a number of bytes",
        "bnd.svc.revoked": (
            "block {block} {version} of component {component} was revoked in the signed index since the bundle was "
            "built; nothing was sent (build the bundle again without it)"),
        "bnd.svc.settings": "the deploy settings of board {board} cannot be used: {why}",
        "bnd.svc.no_user":
            "No SSH user is set for board {board}: set the board's deploy user in its deploy settings first.",
        "bnd.run.certificate": (
            "gateway {gateway}: its TLS certificate is not the one pinned at the first check; the pin is kept (a "
            "board made again needs its pin removed by removing the bundle's record)"),
        "bnd.run.as_root": (
            "the SSH user on the board is root: the bundle installs as an unprivileged account (root actions go "
            "through llmcf-install)"),
        "bnd.run.arch": "the board runs {board}, but the bundle is for {bundle}: plan it again for this board",
        "bnd.run.no_folder": "could not make a folder for the bundle on the board (exit {status})",
        "bnd.run.not_action": "not an installer action: {action}",
        "bnd.run.own_account": (
            "the framework signs in to this board as its own account, and {components} would lie in that account's "
            "home, where neither you nor the engines' account may run it: build the bundle with its root actions and "
            "autostart for these components. Nothing was changed"),
        "bnd.run.asking": "asking the installer the board kept ...",
        "bnd.run.checking": "checking the gateway on the board ...",
        "bnd.run.continuing": "continuing in the upload folder of the last deploy ...",
        "bnd.run.making": "making an upload folder on the board ...",
        "bnd.run.signature": "the signature of {name} could not be written on the board (exit {status})",
        "bnd.run.installer": "running the installer on the board ({action}) ...",
        "bnd.run.no_helper": "bundle {bundle} carries no llmcf-install",
        "bnd.run.not_root_action": "not an action of llmcf-install: {action}",
        "bnd.run.no_root": "bundle {bundle} has no root actions (llmcf-install is not part of it)",
        "bnd.run.password": "the password holds a character sudo never takes",
        "bnd.run.root": "running llmcf-install on the board as root ({action}) ...",
        "bnd.rh.zig": (
            "{program} is linked for {target} by zig {zig} through cargo-zigbuild {zigbuild}, and they are not on "
            "this computer; the framework's builder image has them"),
        "bnd.rh.image": "{program}: building the builder image (pinned Rust image, the framework's sources) ...",
        "bnd.svc.enterprise": (
            "The board's sudo asks for a password, and enterprise mode runs root actions only with sudo -n (no "
            "password): set up the board's root readiness again (Prepare root in {path:act_boards_bundle}, or bundle "
            "prepare-root on the command line), whose sudo rule lets the board account run llmcf-install with sudo "
            "-n, then deploy again. Nothing was changed."),
        "bnd.rh.ways": (
            "{program} is built on this computer with cargo (the pinned Rust toolchain of rust/rust-toolchain.toml) "
            "or in the framework's builder image over the container engine; it is kept and used offline afterwards."),
        "bnd.rh.offline_install": (
            "The bundle is not built: its root actions need llmcf-install for the board's architecture, and offline "
            "mode is on with none kept on this computer (building it fetches the pinned Rust crates). {ways} Build "
            "it once online, or choose the unprivileged-only variant."),
        "bnd.rh.no_builder_install": (
            "The bundle is not built: its root actions need llmcf-install for the board's architecture, and neither "
            "cargo nor a container engine is there to build it. {ways} Or choose the unprivileged-only variant."),
        "bnd.mem.risk_next": (
            "or accept the memory risk yourself (your own yes, never an AI's): the board then swaps and runs much "
            "slower"),
        "bnd.mem.accepted": (
            "{what}; you accepted the memory risk: the board will swap (if it has swap) and run much slower, or the "
            "system may stop the server"),
        "bnd.l.head": "Bundle {bundle} for board {board}",
        "bnd.l.component": "  {component}: block {block} {version} ({trust}); {values}",
        "bnd.l.licence": "licence {licence}",
        "bnd.l.file": "    {role}: {name}, {size} ({source})",
        "bnd.l.harness": "    harness {harness} at {pin}, tree {tree}, installer {installer}",
        "bnd.l.dry_run": "dry run {arguments}",
        "bnd.l.no_dry_run": "no dry run of its own",
        "bnd.l.assume_yes": "assume yes {switch} (opt-in)",
        "bnd.l.root": "  root action: {action} for {component} (llmcf-install)",
        "bnd.l.root_packages":
            "{action}: {packages} (the board's own sources, or a board preload taken in for the bundle)",
        "bnd.l.skipped": "skipped: unprivileged only",
        "bnd.l.routes": "  the gateway's routes (from the blocks' reach):",
        "bnd.l.route": "    {route}",
        "bnd.l.memory": "  memory: about {need} MB needed",
        "bnd.l.memory_of": "  memory: about {need} MB needed of {usable} MB usable on the board",
        "bnd.l.sends": "  sends {size}",
        "bnd.l.check": "  check {check}: {result} - {detail}",
        "bnd.l.note": "  note: {text}",
        "bnd.l.warning": "  warning: {text}",
        "bnd.l.problem": "  problem: {text}",
        "bnd.result.passed": "passed",
        "bnd.result.failed": "failed",
        "bnd.result.warning": "warning",
        "bnd.result.unknown": "unknown",
        "bnd.check.architecture": "architecture",
        "bnd.check.init_system": "init system",
        "bnd.check.sudo": "sudo",
        "bnd.check.offline_mode": "offline mode",
        "bnd.check.memory": "memory",
        "bnd.check.engines": "engines",
        "bnd.check.component": "component {component}",
        "bnd.check.vision_pair": "vision pair {component}",
        "bnd.check.model_card": "model card {component}",
        "bnd.src.online": "online, pinned: {address}",
        "bnd.src.runtime": "in the bundle, the board's runtime package",
        "bnd.src.runtime_at": "in the bundle, the board's runtime package {path}",
        "bnd.src.made": "in the bundle, made from the blocks' reach",
        "bnd.src.local": "in the bundle, from {path}",
        "bnd.src.store": "in the bundle, from the store",
        "bnd.bytes": "{size} bytes",
        "bnd.template": "block {block} is a documented template only, not buildable yet",
        "bnd.template_why": "block {block} is a documented template only, not buildable yet: {why}",
        "bnd.own": "block {block} is your own and not signed; nobody else checked it",
        "bnd.own_ask": "block {block} is your own and not signed; nobody else checked it (say yes to use it)",
        "bnd.terms": (
            "block {block} brings in parts under their own licence terms ({licences}): read them and accept them "
            "first"),
        "bnd.terms_not_free": (
            "block {block} brings in parts under their own licence terms ({licences}, not all free licences): read "
            "them and accept them first"),
        "bnd.eng.modes": "the engines run one of these ways: {modes}",
        "bnd.eng.modes_not": "the engines run one of these ways: {modes}, not {value}",
        "bnd.rt.llama": "the board's llama.cpp runtime package is not built yet; build the board's runtime first",
        "bnd.rt.package": (
            "the board's {project} package is not built yet; the framework builds it for the board when you build "
            "the bundle, after your yes"),
        "bnd.choose": "{component}: choose the {role} file",
        "bnd.choose_format": "{component}: choose the {role} file ({formats})",
        "bnd.program_arch": "{component}: the program is built for {arch}, the board runs {board}",
        "bnd.no_machine": "no known machine",
        "bnd.unknown_arch": "an unknown architecture",
        "bnd.offline": "{component}: offline mode: {why}",
        "bnd.not_own_network": "the address is not in the own network",
        "bnd.the_role": "the {role}",
        "bnd.mem.or_unmeasured":
            "or plan without the measurement after your own yes (the probe's declared memory is used then)",
        "bnd.mem.measured_why": "measured: {why}",
        "bnd.harness.none": "{component}: no harness {harness} is taken in on this computer; take it in first",
        "bnd.harness.no_tree":
            "{component}: no harness {harness} with tree {tree} is taken in on this computer; take it in first",
        "bnd.harness.in": (
            "{component}: harness {harness} at {pin}, tree {tree}; its installer runs only on your start (dry run "
            "first), as root through llmcf-install"),
        "bnd.harness.assume": "its assume-yes switch is in the bundle (your opt-in)",
        "bnd.eng.free": "measured free",
        "bnd.eng.declared": "declared",
        "bnd.eng.in_turn": "in turn",
        "bnd.eng.together": "all together",
        "bnd.eng.fits": "fits",
        "bnd.eng.no_fit": "does not fit",
        "bnd.eng.numbers": (
            "all together: {engines} MB for the engines + {rest} MB for the rest + {reserve} MB reserve = {together} "
            "MB of {available} MB {how}: {fits_together}; in turn: the largest engine {largest} {mb} MB + {rest} + "
            "{reserve} = {one} MB: {fits_one}; your choice: {choice}"),
        "bnd.chk.arch": "the board runs {arch}; every program of the bundle must be built for it",
        "bnd.chk.init": "the board runs {init}; no component starts by itself",
        "bnd.chk.init_unit": "the board runs {init}; autostart needs systemd",
        "bnd.chk.init_unknown": "an init system the probe does not name",
        "bnd.chk.no_root": "no root action is needed",
        "bnd.chk.root_skipped": "the unprivileged-only variant skips the root actions",
        "bnd.chk.sudo": "sudo on the board: {sudo}; the root actions need llmcf-install",
        "bnd.chk.sudo_unknown": "not in the probe",
        "bnd.chk.block": "block {block}",
        "bnd.chk.about": "about {need} MB",
        "bnd.chk.arch_unnamed": "an architecture its record does not name",
        "bnd.file_unread": "{component}: the {role} file cannot be read ({error})",
        "bnd.vis.no_model": (
            "{component}: the model file is no language model (general.architecture {arch}); the projector goes into "
            "the mmproj file"),
        "bnd.vis.missing": "missing",
        "bnd.vis.pair": "a {arch} model with its CLIP vision projector",
        "bnd.vis.pair_base": "a {arch} model with its CLIP vision projector of the same base ({base})",
        "bnd.trust.signed": "signed by its author but not from the signed index",
        "bnd.trust.own": "your own and not signed",
        "bnd.build.problems": "the bundle cannot be built: {why}",
        "bnd.svc.kept_only": (
            "{program} for the board's architecture is not built on this computer yet; the person's plan in the "
            "framework's Board bundle window builds it once (an AI's plan only reads)"),
        "bnd.svc.assignment": "{option} takes COMPONENT.NAME=VALUE, not {value}",
        "bnd.report.kept": "your changed files kept, the new version beside each as .llmcf-new: {names}",
        "bnd.report.would_keep": "your changed files would be kept: {names}",
        "bnd.report.failed": "failed: {names}",
        "bnd.report.needs_root": "needs root: {names}",
        "bnd.gwstate.ok": "ok",
        "bnd.gwstate.not_installed": "not installed",
        "bnd.gwstate.not_running": "not running",
        "bnd.gwstate.no_answer": "no answer",
        "bnd.gwstate.certificate_changed": "certificate changed",
        "bnd.gwstate.unknown": "unknown",
        "bnd.gwstate.model": "model {state}",
        "bnd.gwstate.pinned": "TLS, pinned",
        "bnd.gwstate.speed": "{speed} tokens/s",
        "bnd.gwstate.line": "gateway {gateway}: {state}",
        "bnd.run.result": "result: {result} ({changed} changed)",
        "bnd.run.result_detail": "result: {result} ({changed} changed) - {detail}",
        "bnd.run.changed": "the stored bundle is not the one that was built: {why}",
        "bnd.run.uploading": "uploading {name} ...",
        "bnd.rh.gnu_arch": (
            "{program} is built for aarch64 boards with glibc (Rockchip's NPU runtime exists only there), not for "
            "{arch}"),
        "bnd.rh.arch": (
            "llmcf-install is built for x86_64, aarch64 and armv7 boards, not for {arch}; choose the "
            "unprivileged-only variant"),
        "bnd.rh.not_glibc":
            "the built {program} is not a glibc program within its baseline for {target}, so it was not kept. {ways}",
        "bnd.rh.not_static": "the built {program} is not a static program for {target}, so it was not kept. {ways}",
        "bnd.rh.cargo": "cargo could not build {program}: {why}",
        "bnd.rh.offline": (
            "{program} for the board's architecture is not kept on this computer, and offline mode is on (building "
            "it fetches the pinned Rust crates). {ways} Build it once online."),
        "bnd.rh.no_builder": "{program} is not built: neither cargo nor a container engine is there. {ways}",
        "bnd.rh.building": "{program}: building it for {target} (once; kept for later bundles) ...",
        "bnd.rh.failed": "{program} could not be built: {error}. {ways}",
        "bnd.gguf.short": "{file}: its GGUF header ends early",
        "bnd.gguf.short_file": "its GGUF header ends early",
        "bnd.gguf.string": "{file}: a GGUF string is longer than the header allows",
        "bnd.gguf.string_file": "a GGUF string is longer than the header allows",
        "bnd.gguf.array": "{file}: a GGUF array is larger than the file",
        "bnd.gguf.array_file": "a GGUF array is larger than the file",
        "bnd.gguf.none": "{file}: no GGUF file",
        "bnd.gguf.none_file": "no GGUF file",
        "bnd.gguf.version": "{file}: a GGUF version llama.cpp does not read",
        "bnd.gguf.version_file": "a GGUF version llama.cpp does not read",
        "bnd.gguf.keys": "{file}: more GGUF keys than a header has",
        "bnd.gguf.keys_file": "more GGUF keys than a header has",
        "bnd.gguf.type": "{file}: a GGUF value of unknown type {type}",
        "bnd.meas.not_measured": (
            "this board has not been measured yet: run the benchmark on the board once (it measures the board's "
            "memory with the model); no board limit is ever guessed"),
        "bnd.meas.no_memory": "the board did not show its memory",
        "bnd.meas.no_start": (
            "the server did not start with this model on the board ({usable} MiB usable): try a smaller model or "
            "quantization"),
        "bnd.meas.one_step":
            "the server started at one context step only ({usable} MiB usable): try a smaller model or quantization",
        "bnd.meas.fits": (
            "{ctx} tokens fit next to the model ({model} MiB), {kv} KV cache, {cache} MiB prompt cache, {reserve} "
            "MiB kept free"),
        "bnd.meas.no_fit": (
            "the model ({model} MiB) leaves room for only {ctx} tokens of the {usable} MiB usable: try a smaller "
            "model or quantization"),
    },
    "de": {
        "bnd.chk.built": "{project}, gebaut für {arch}, mit den CPU-Funktionen {features}",
        "bnd.chk.built_base": "{project}, gebaut für {arch}, mit den CPU-Funktionen seiner Grundstufe",
        "bnd.reach.route": "{route} -> {engine} {path} ({protocol}, bis {limit} KB, {seconds} s)",
        "bnd.reach.route_stream": "{route} -> {engine} {path} ({protocol}, bis {limit} KB, {seconds} s, Stream)",
        "bnd.clock.hwclock": "Das Board behält seine letzte bekannte Zeit jetzt über einen Neustart (fake-hwclock).",
        "bnd.clock.timesyncd":
            "Das Board behält seine letzte bekannte Zeit jetzt über einen Neustart (Uhr-Datei von systemd-timesyncd).",
        "bnd.clock.own": "Das Board hat eine eigene Uhr, die funktioniert; nichts ist einzurichten.",
        "bnd.clock.cannot": (
            "Das Board kann seine Zeit nicht über einen Neustart behalten: Weder fake-hwclock noch systemd-timesyncd "
            "ist da (install_package von llmcf-install bringt fake-hwclock nach deinem Ja mit: die Pakete des Boards, "
            "aus seinen eigenen Quellen oder einem Board-Preload)."),
        "bnd.clock.not_set_up":
            "Die Zeit des Boards über einen Neustart zu behalten wurde nicht eingerichtet: {result} {detail}",
        "bnd.no_preset": "keine Voreinstellung {preset} (Voreinstellungen: {presets})",
        "bnd.id": "die Bundle-ID besteht aus Kleinbuchstaben, Ziffern, '.', '_' und '-'",
        "bnd.no_blocks": "wähle mindestens einen Baustein",
        "bnd.no_block": "kein Baustein {block}",
        "bnd.enterprise": (
            "Baustein {block} ist {trust}: Der Enterprise-Modus nimmt nur die Bausteine des Frameworks und die aus "
            "dem signierten Community-Index"),
        "bnd.own_yes": "Baustein {block} ist nicht signiert: Er wird erst nach deinem Ja benutzt",
        "bnd.signed_file": (
            "Baustein {block} ist von seinem Autor signiert und aus einer Datei installiert (nicht aus dem "
            "signierten Index)"),
        "bnd.no_component": "Werte oder Dateien für {component}, das kein Bestandteil dieses Bundles ist",
        "bnd.ctx": "{component}: Kontext von {ctx} Token aus der Messung des Boards",
        "bnd.kv": "{component}: KV-Cache {kv} aus der Messung des Boards",
        "bnd.needed": "{component}: {name} fehlt",
        "bnd.no_variable": "{component}: Der Baustein {block} hat keine Variable {name}",
        "bnd.port_twice": "{first} und {second} wollen beide den Port {port}",
        "bnd.no_builder": "{name} baut das Framework, und es wurde kein Erbauer angegeben",
        "bnd.licence_form": "{component}: Die Lizenz für {role} ist eine SPDX-Kennung oder ein kurzes Wort",
        "bnd.licence_name": "{component}: Nenne die Lizenz für {role} (zum Beispiel apache-2.0, mit, llama3)",
        "bnd.file_gone": "{component}: Die Datei für {role} ist nicht da",
        "bnd.file_format": "{component}: Die Datei für {role} ist keine Datei im Format {formats}",
        "bnd.own_program": (
            "{component}: Sein Programm hast du selbst gewählt: Das Framework hat es nicht aus einer festgelegten "
            "Quelle gebaut und kann über seine Architektur hinaus nicht sagen, was es tut"),
        "bnd.address": "{component}: Die Adresse für {role} ist keine einfache https-Adresse",
        "bnd.online_pin": "{component}: Eine Online-Datei für {role} braucht ihren festgelegten sha256 und ihre Größe",
        "bnd.http": "{component}: Einfaches http geht nur zu einer Adresse im eigenen Netzwerk; nimm https",
        "bnd.file_size":
            "{component}: Die Datei für {role} hat {size}, das liegt außerhalb dessen, was der Baustein nimmt",
        "bnd.file_reason": "{component}: die Datei für {role}: {why}",
        "bnd.ctx_large": (
            "{component}: Ein Kontext von {ctx} Token passt nicht: Die Messung des Boards lässt mit diesem Modell "
            "Platz für {limit} Token"),
        "bnd.start_needs": "{component}: Der Start des Bausteins braucht {name}, das nicht gewählt ist",
        "bnd.reason": "{component}: {why}",
        "bnd.lan": (
            "{component}: das lokale Netzwerk nur mit TLS: Das Board macht beim ersten Start das eigene Zertifikat "
            "des Gateways, und die erste Prüfung über die SSH-Sitzung des Boards hält seinen SHA-256-Fingerabdruck "
            "fest; ein Client im Netzwerk sendet das Bearer-Token des Gateways"),
        "bnd.autostart": "{component}: Autostart braucht systemd; auf dem Board läuft {init}",
        "bnd.no_llm": (
            "kein Sprachmodell auf dem Board (deine Wahl): Die Teile des Bundles nutzen ein Modell außerhalb des "
            "Boards"),
        "bnd.mem.llm": (
            "das Sprachmodell passt nach der Messung nicht auf dieses Board: {why}; lass den llm-Baustein weg, um "
            "das Modell außerhalb des Boards laufen zu lassen"),
        "bnd.mem.short_llm": (
            "das Bundle braucht etwa {need} MB Speicher, die Messung des Boards lässt ihm {usable} MB ({free} MB im "
            "Ruhezustand frei, abzüglich der gemessenen Reserve von {reserve} MB); lass den llm-Baustein weg, um das "
            "Modell außerhalb des Boards laufen zu lassen, oder wähle ein kleineres Modell"),
        "bnd.mem.tight": (
            "das Bundle nimmt etwa {need} von den {usable} MB, die die Messung des Boards lässt: Es bleibt wenig "
            "Platz"),
        "bnd.mem.measured_llm": (
            "gemessen: etwa {need} MB nötig ({llm} MB für das Sprachmodell, wie auf dem Board gemessen), {usable} MB "
            "nutzbar"),
        "bnd.mem.short": (
            "das Bundle braucht etwa {need} MB Speicher, die Messung des Boards lässt ihm {usable} MB ({free} MB im "
            "Ruhezustand frei, abzüglich der gemessenen Reserve von {reserve} MB)"),
        "bnd.mem.measured": "gemessen: etwa {need} MB nötig, {usable} MB nutzbar",
        "bnd.mem.not_measured": "das Board wurde nicht gemessen",
        "bnd.mem.unmeasured": (
            "ohne die Messung des Boards geplant (dein Ja): Die Speicherprüfung nimmt den in der Probe angegebenen "
            "RAM"),
        "bnd.mem.short_ram": (
            "das Bundle braucht etwa {need} MB Speicher, das Board hat dafür {usable} MB ({ram} MB mit einer Reserve "
            "für das System)"),
        "bnd.mem.tight_ram": "das Bundle nimmt etwa {need} von {usable} MB: Es bleibt wenig Platz",
        "bnd.mem.ram": "etwa {need} MB nötig, {usable} MB nutzbar ({ram} MB auf dem Board)",
        "bnd.mem.unknown": (
            "die Probe des Boards nennt seinen Speicher nicht; probe es noch einmal, um zu prüfen, ob das Bundle "
            "passt"),
        "bnd.mem.unknown_need": "etwa {need} MB nötig; die Probe nennt den Speicher des Boards nicht",
        "bnd.root.only": (
            "die Root-Aktionen laufen nur über llmcf-install, den Root-Helfer des Frameworks im Bundle, nach dem "
            "eigenen Ja der Person dafür im CLI oder im Fenster der Board-Bundles (nie über eine KI); der Installer "
            "hält vor ihnen an (wähle die Variante ohne Root-Rechte, um sie auszulassen)"),
        "bnd.root.no_sudo": (
            "das Board hat kein sudo: llmcf-install kann dort nicht laufen; die Variante ohne Root-Rechte geht "
            "trotzdem"),
        "bnd.old_probe": (
            "die Probe des Boards ist älter als ihre Angaben zum Zugang (SSH-Server, sudo, Init-System); probe es "
            "für eine vollständige Prüfung noch einmal"),
        "bnd.manifest": "das Manifest: {why}",
        "bnd.harness.root": (
            "{component}: Ein Harness führt seinen eigenen Installer als root über llmcf-install aus; die Variante "
            "ohne Root-Rechte kann ihn nicht nehmen"),
        "bnd.harness.unknown": "{component}: Dieser Plan kennt die auf diesem Computer aufgenommenen Harnesse nicht",
        "bnd.harness.record": "{component}: Der Eintrag des Harness lässt sich nicht lesen: {why}",
        "bnd.harness.no_yes": "{component}: Der Harness {harness} nennt keinen eigenen Schalter, der alles annimmt",
        "bnd.gw.no_route": (
            "{gateway}: Das Gateway hat keine Route zu {component} (Baustein {block} nennt keine Erreichbarkeit); es "
            "ist nur über seinen eigenen Port erreichbar"),
        "bnd.gw.none": "{gateway}: Kein Baustein des Bundles sagt, wie das Gateway ihn erreicht",
        "bnd.gw.routes": "{gateway}: die Routen des Gateways: {why}",
        "bnd.gw.needs_llm":
            "{gateway}: Das Gateway braucht den llm-Bestandteil des Bundles (Baustein llm-llama-server)",
        "bnd.gw.set_by": "{gateway}: {name} setzt das Bundle aus {source} ({value})",
        "bnd.gw.speech": (
            "{gateway}: Die Sprachroute des Gateways erreicht eine Engine, deren Baustein sie angibt (die "
            "whisper-Bausteine tun das); {block} gibt keine an, also antwortet die Sprachroute mit 501"),
        "bnd.gw.set_by_kind": "{gateway}: {name} setzt das Bundle aus seinem Bestandteil {kind}",
        "bnd.eng.unknown": (
            "alle zusammen etwa {together} MB ({engines} für die Engines, {rest} für den Rest); nacheinander etwa "
            "{one} MB; der Speicher des Boards ist nicht bekannt; deine Wahl: {choice}"),
        "bnd.eng.turn_short": (
            "auch nacheinander passt es nicht: Die größte Engine, {engine}, braucht etwa {mb} MB, mit dem Rest des "
            "Bundles ({rest} MB) und der Reserve ({reserve} MB) {need} MB von den {available} MB des Boards; wähle "
            "ein kleineres Modell"),
        "bnd.eng.one_by_one": (
            "die Engines passen nicht alle zusammen, aber nacheinander ({need} von {available} MB): Wähle, die "
            "Engines nacheinander zu laden"),
        "bnd.eng.one_engine": "nacheinander ändert mit nur einer Engine nichts",
        "bnd.eng.idle": (
            "{gateway}: idle_stop_minutes hält die Engines über ihre Units an: Das braucht die eigene Unit des "
            "Gateways und die Units der Engines (Autostart)"),
        "bnd.eng.turn_needs": (
            "die Engines nacheinander zu laden braucht das Gateway mit seiner eigenen Unit und die Units der Engines "
            "(Autostart für das Gateway und jede Engine), nicht die Variante ohne Root-Rechte"),
        "bnd.eng.turn_units": (
            "nacheinander startet und stoppt das Gateway jede Engine über ihre eigene Unit: Gib jeder Engine "
            "Autostart"),
        "bnd.eng.turn_others": (
            "nacheinander: Das Gateway startet die Engines für Sprache und Bilder für Anfragen, die über es laufen "
            "(seine Sprachroute und Chats mit Bildern); ein Programm, das sie an ihren eigenen Ports ruft, findet "
            "sie angehalten, solange eine andere Engine läuft"),
        "bnd.eng.no_unit": (
            "{gateway}: Ohne eigene Unit (Autostart) startet und stoppt das Gateway die Engines nicht; ihre Units "
            "starten beim Hochfahren"),
        "bnd.eng.turn_boot": (
            "nacheinander: Die Units der Engines sind installiert, starten aber nicht beim Hochfahren; das Gateway "
            "startet das Sprachmodell bei seinem eigenen Start und jede andere Engine, wenn eine Anfrage sie braucht"),
        "bnd.eng.may": (
            "{gateway}: Sein Konto darf genau {units} starten, stoppen und neu starten (eine polkit-Regel über "
            "llmcf-install; auf einem Board ohne die Regeln von polkit eine sudoers-Datei mit genau diesen "
            "systemctl-Befehlen)"),
        "bnd.cg.measured": (
            "{component}: der Speicher seiner Unit aus der Messung des Boards: über {high} MB gebremst, über {most} "
            "MB angehalten"),
        "bnd.cg.own": "{component}: Speichergrenze seiner Unit {most} MB aus seiner Messung auf dem Board",
        "bnd.cg.uploads": (
            "{component}: Speichergrenze seiner Unit {most} MB: Platz für die Audiodaten und Bilder der laufenden "
            "Anfragen"),
        "bnd.cg.floor": (
            "{component}: Neue Anfragen warten, solange das Board weniger als {floor} MB frei hat (die halbe "
            "Reserve, die die Messung des Boards frei hält)"),
        "bnd.chk.offline_on": "an: Online-Dateien nur aus dem eigenen Netzwerk",
        "bnd.chk.offline_off": "aus: Das Board holt festgelegte Online-Dateien selbst",
        "bnd.chk.of": "von den {usable} MB, die die Messung des Boards lässt",
        "bnd.mem.component": "{component}: Es braucht etwa {need} MB, die Messung des Boards lässt {usable} MB",
        "bnd.chk.package": (
            "{component}: Das Paket {project} des Boards ist für {arch} gebaut, auf dem Board läuft {board}; bau es "
            "aus der Probe des Boards neu"),
        "bnd.card.not_here": (
            "{component}: Die Modellkarte ist hier keine lokale Datei; die Engine prüft sie gegen das Modell, wenn "
            "sie startet"),
        "bnd.card.bad": "{component}: die Modellkarte: {why}",
        "bnd.card.arch": "{component}: Die Bild-Engine läuft auf Rockchip-Boards mit aarch64, das Board hat {arch}",
        "bnd.vis.start": (
            "{component}: Das llama.cpp-Runtime-Paket des Boards wurde gepackt, bevor sein Startskript --mmproj "
            "kannte; pack es neu (das tut das Framework, wenn die festgelegte Quelle im Cache liegt: Baue die "
            "Runtime des Boards)"),
        "bnd.vis.not_here": (
            "{component}: Das Modell oder sein Projektor ist hier keine lokale Datei; llama-server prüft das Paar "
            "auf dem Board, wenn er sie lädt"),
        "bnd.vis.no_projector": (
            "{component}: Die mmproj-Datei ist kein multimodaler Projektor mit Bild-Encoder (general.architecture "
            "clip, clip.has_vision_encoder)"),
        "bnd.vis.bases":
            "{component}: Das Modell ({model}) und der Projektor ({projector}) haben verschiedene Grundlagen",
        "bnd.vis.width": (
            "{component}: Die Breite des Projektors ({projector}) ist nicht die Embedding-Breite des Modells "
            "({model}); llama-server lehnt ein Paar ab, dessen Breiten nicht passen"),
        "bnd.vis.swapped":
            "{component}: Der Projektor ist viel größer als das Modell; prüfe, ob die beiden Dateien vertauscht sind",
        "bnd.st.no_id": "keine Bundle-ID",
        "bnd.st.none": "kein Bundle {bundle} im Speicher dieses Frameworks",
        "bnd.st.manifest": "das Manifest von Bundle {bundle} lässt sich nicht lesen: {why}",
        "bnd.st.changed": "{name}: fehlt oder hat sich geändert, seit das Bundle gebaut wurde",
        "bnd.st.installer": "install.sh ist nicht der Installer dieses Frameworks (bau das Bundle neu)",
        "bnd.st.steps": "steps.tsv ist nicht das seines Manifests",
        "bnd.st.unsigned": "{name} trägt keine Signatur des Signierschlüssels des Frameworks",
        "bnd.st.no_helper": "die Root-Aktionen des Bundles brauchen llmcf-install, das es nicht enthält (bau es neu)",
        "bnd.st.helper_changed": "llmcf-install hat sich geändert, seit das Bundle gebaut wurde",
        "bnd.st.unsigned_helper": "llmcf-install trägt keine Signatur des Signierschlüssels des Frameworks",
        "bnd.st.person": "Nur die Person löscht gespeicherte Bundles, in der GUI oder an einem Terminal.",
        "bnd.st.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde gelöscht.",
        "bnd.st.no_audit": "Das Audit-Log ist nicht verfügbar, also wurde nichts gelöscht.",
        "bnd.st.audit_failed": "Das Audit-Log kann das Löschen nicht festhalten; nichts wurde gelöscht.",
        "bnd.st.no_folder": "kein Bundle-Ordner",
        "bnd.build.signer": (
            "der Signierschlüssel des Frameworks wird gebraucht, um das Bundle zu signieren (sein Tresor ging nicht "
            "auf)"),
        "bnd.build.no_manifest": "das Bundle lässt sich nicht bauen: Sein Plan hat kein Manifest",
        "bnd.build.no_helper": (
            "die Root-Aktionen des Bundles brauchen llmcf-install für die Architektur des Boards, und es wurde "
            "keines gebaut; bau es noch einmal (oder wähle die Variante ohne Root-Rechte)"),
        "bnd.build.exists": "Bundle {bundle} gibt es schon",
        "bnd.build.other": "{component}: {name} ist nicht das aus dem Plan; plane noch einmal",
        "bnd.build.changed": "{component}: Die Datei für {role} hat sich seit dem Plan geändert; plane noch einmal",
        "bnd.build.arch": "llmcf-install wurde für {target} gebaut, auf dem Board läuft {board}",
        "bnd.build.helper": "llmcf-install hat sich geändert, seit es gebaut wurde; bau das Bundle noch einmal",
        "bnd.var.type": "{name}: unbekannte Variablenart {type}",
        "bnd.var.no_yes_no": "{name}: {type} ist eine Zahl, nicht ja/nein",
        "bnd.var.whole": "{name}: {type} muss eine ganze Zahl sein, nicht {value}",
        "bnd.var.range": "{name}: {type} muss von {low} bis {high} sein",
        "bnd.var.yes_no": "{name}: ja oder nein, nicht {value}",
        "bnd.var.text": "{name}: {type} ist ein Text",
        "bnd.var.account": "{name}: ein Kontoname (Kleinbuchstaben, Ziffern, '_', '.', '-'; nie root)",
        "bnd.var.choice": "{name}: eines von {choices}",
        "bnd.var.word":
            "{name}: nur Buchstaben, Ziffern, '.', '_' und '-' (nicht am Anfang '.' oder '-'), nicht {value}",
        "bnd.svc.no_source": (
            "configs/llama_runtime.yml nennt keine festgelegte Quelle für {project}; diese Installation kann es "
            "nicht bauen"),
        "bnd.svc.llama_missing":
            "das llama.cpp-Runtime-Paket des Boards ist nicht bereit ({why}); baue zuerst die Runtime des Boards",
        "bnd.svc.package_missing": (
            "das Paket {project} des Boards ist nicht bereit ({why}); das Framework baut es für das Board, wenn du "
            "das Bundle baust, nach deinem Ja"),
        "bnd.svc.building": "{project} wird im Builder-Container für Board {board} gebaut",
        "bnd.svc.fetching": "die festgelegte Quelle von {project} wird geholt",
        "bnd.svc.no_plan": "{project} lässt sich für dieses Board nicht planen: {why}",
        "bnd.svc.source": "die festgelegte Quelle von {project}: {why}",
        "bnd.svc.no_build": "{project} ließ sich für das Board nicht bauen: {why}",
        "bnd.svc.no_package": "{project} ließ sich für das Board nicht packen: {why}",
        "bnd.svc.cancelled": "der Bau von {project} wurde abgebrochen; nichts wurde gebaut",
        "bnd.svc.no_probe": "Board {board} hat keine gespeicherte Probe; probe es zuerst",
        "bnd.rh.no_program": "{program} ist kein Programm des Rust-Workspace des Frameworks",
        "bnd.svc.choose": "wähle eine Voreinstellung oder mindestens einen Baustein",
        "bnd.svc.size": "{option} nimmt eine Zahl von Bytes",
        "bnd.svc.revoked": (
            "Baustein {block} {version} des Bestandteils {component} wurde im signierten Index zurückgezogen, seit "
            "das Bundle gebaut wurde; nichts wurde gesendet (baue das Bundle ohne ihn neu)"),
        "bnd.svc.settings": "die Deploy-Einstellungen von Board {board} lassen sich nicht benutzen: {why}",
        "bnd.svc.no_user": (
            "Für Board {board} ist kein SSH-Benutzer gesetzt: Setze zuerst in seinen Deploy-Einstellungen den "
            "Deploy-Benutzer des Boards."),
        "bnd.run.certificate": (
            "Gateway {gateway}: Sein TLS-Zertifikat ist nicht das, das bei der ersten Prüfung festgehalten wurde; "
            "der festgehaltene Fingerabdruck bleibt (ein neu aufgesetztes Board braucht, dass er mit dem Eintrag des "
            "Bundles entfernt wird)"),
        "bnd.run.as_root": (
            "der SSH-Benutzer auf dem Board ist root: Das Bundle wird mit einem Konto ohne Root-Rechte installiert "
            "(Root-Aktionen laufen über llmcf-install)"),
        "bnd.run.arch": "auf dem Board läuft {board}, das Bundle ist aber für {bundle}: Plane es für dieses Board neu",
        "bnd.run.no_folder": "auf dem Board ließ sich kein Ordner für das Bundle anlegen (Exit {status})",
        "bnd.run.not_action": "keine Aktion des Installers: {action}",
        "bnd.run.own_account": (
            "das Framework meldet sich an diesem Board mit seinem eigenen Konto an, und {components} läge im Home "
            "dieses Kontos, wo weder du noch das Konto der Engines es ausführen darf: Baue das Bundle mit seinen "
            "Root-Aktionen und Autostart für diese Bestandteile. Nichts wurde geändert"),
        "bnd.run.asking": "der Installer, den das Board behalten hat, wird gefragt ...",
        "bnd.run.checking": "das Gateway auf dem Board wird geprüft ...",
        "bnd.run.continuing": "es geht im Upload-Ordner des letzten Deployments weiter ...",
        "bnd.run.making": "auf dem Board wird ein Upload-Ordner angelegt ...",
        "bnd.run.signature": "die Signatur von {name} ließ sich auf dem Board nicht schreiben (Exit {status})",
        "bnd.run.installer": "der Installer läuft auf dem Board ({action}) ...",
        "bnd.run.no_helper": "Bundle {bundle} enthält kein llmcf-install",
        "bnd.run.not_root_action": "keine Aktion von llmcf-install: {action}",
        "bnd.run.no_root": "Bundle {bundle} hat keine Root-Aktionen (llmcf-install gehört nicht dazu)",
        "bnd.run.password": "das Passwort enthält ein Zeichen, das sudo nie nimmt",
        "bnd.run.root": "llmcf-install läuft auf dem Board als root ({action}) ...",
        "bnd.rh.zig": (
            "{program} wird für {target} von zig {zig} über cargo-zigbuild {zigbuild} gelinkt, und beide sind nicht "
            "auf diesem Computer; das Builder-Image des Frameworks hat sie"),
        "bnd.rh.image":
            "{program}: das Builder-Image wird gebaut (festgelegtes Rust-Image, die Quellen des Frameworks) ...",
        "bnd.svc.enterprise": (
            "Das sudo des Boards fragt nach einem Passwort, und der Enterprise-Modus führt Root-Aktionen nur mit "
            "sudo -n aus (ohne Passwort): Richte die Root-Bereitschaft des Boards noch einmal ein (Root vorbereiten "
            "in {path:act_boards_bundle}, oder bundle prepare-root auf der Kommandozeile); ihre sudo-Regel lässt das "
            "Board-Konto llmcf-install mit sudo -n ausführen. Starte dann das Deployment noch einmal. Nichts wurde "
            "geändert."),
        "bnd.rh.ways": (
            "{program} wird auf diesem Computer mit cargo gebaut (der festgelegten Rust-Toolchain aus "
            "rust/rust-toolchain.toml) oder im Builder-Image des Frameworks über die Container-Engine; danach bleibt "
            "es hier und wird offline benutzt."),
        "bnd.rh.offline_install": (
            "Das Bundle ist nicht gebaut: Seine Root-Aktionen brauchen llmcf-install für die Architektur des Boards, "
            "und der Offline-Modus ist an, ohne dass auf diesem Computer eines liegt (der Bau holt die festgelegten "
            "Rust-Crates). {ways} Baue es einmal online oder wähle die Variante ohne Root-Rechte."),
        "bnd.rh.no_builder_install": (
            "Das Bundle ist nicht gebaut: Seine Root-Aktionen brauchen llmcf-install für die Architektur des Boards, "
            "und weder cargo noch eine Container-Engine ist da, um es zu bauen. {ways} Oder wähle die Variante ohne "
            "Root-Rechte."),
        "bnd.mem.risk_next": (
            "oder nimm das Speicherrisiko selbst auf dich (dein eigenes Ja, nie das einer KI): Das Board lagert dann "
            "aus und läuft viel langsamer"),
        "bnd.mem.accepted": (
            "{what}; du hast das Speicherrisiko angenommen: Das Board lagert aus (wenn es Swap hat) und läuft viel "
            "langsamer, oder das System hält den Server an"),
        "bnd.l.head": "Bundle {bundle} für Board {board}",
        "bnd.l.component": "  {component}: Baustein {block} {version} ({trust}); {values}",
        "bnd.l.licence": "Lizenz {licence}",
        "bnd.l.file": "    {role}: {name}, {size} ({source})",
        "bnd.l.harness": "    Harness {harness} bei {pin}, Baum {tree}, Installer {installer}",
        "bnd.l.dry_run": "Probelauf {arguments}",
        "bnd.l.no_dry_run": "kein eigener Probelauf",
        "bnd.l.assume_yes": "alles annehmen {switch} (deine Wahl)",
        "bnd.l.root": "  Root-Aktion: {action} für {component} (llmcf-install)",
        "bnd.l.root_packages": (
            "{action}: {packages} (die eigenen Quellen des Boards oder ein für das Bundle aufgenommenes "
            "Board-Preload)"),
        "bnd.l.skipped": "ausgelassen: nur ohne Root-Rechte",
        "bnd.l.routes": "  die Routen des Gateways (aus der Erreichbarkeit der Bausteine):",
        "bnd.l.route": "    {route}",
        "bnd.l.memory": "  Speicher: etwa {need} MB nötig",
        "bnd.l.memory_of": "  Speicher: etwa {need} MB nötig von {usable} MB, die auf dem Board nutzbar sind",
        "bnd.l.sends": "  sendet {size}",
        "bnd.l.check": "  Prüfung {check}: {result} - {detail}",
        "bnd.l.note": "  Hinweis: {text}",
        "bnd.l.warning": "  Warnung: {text}",
        "bnd.l.problem": "  Problem: {text}",
        "bnd.result.passed": "bestanden",
        "bnd.result.failed": "nicht bestanden",
        "bnd.result.warning": "Warnung",
        "bnd.result.unknown": "unbekannt",
        "bnd.check.architecture": "Architektur",
        "bnd.check.init_system": "Init-System",
        "bnd.check.sudo": "sudo",
        "bnd.check.offline_mode": "Offline-Modus",
        "bnd.check.memory": "Speicher",
        "bnd.check.engines": "Engines",
        "bnd.check.component": "Bestandteil {component}",
        "bnd.check.vision_pair": "Modell und Projektor von {component}",
        "bnd.check.model_card": "Modellkarte von {component}",
        "bnd.src.online": "online, festgelegt: {address}",
        "bnd.src.runtime": "im Bundle, das Runtime-Paket des Boards",
        "bnd.src.runtime_at": "im Bundle, das Runtime-Paket des Boards {path}",
        "bnd.src.made": "im Bundle, aus der Erreichbarkeit der Bausteine gemacht",
        "bnd.src.local": "im Bundle, aus {path}",
        "bnd.src.store": "im Bundle, aus dem Speicher",
        "bnd.bytes": "{size} Byte",
        "bnd.template": "Baustein {block} ist nur eine beschriebene Vorlage und noch nicht baubar",
        "bnd.template_why": "Baustein {block} ist nur eine beschriebene Vorlage und noch nicht baubar: {why}",
        "bnd.own": "Baustein {block} ist dein eigener und nicht signiert; niemand sonst hat ihn geprüft",
        "bnd.own_ask": (
            "Baustein {block} ist dein eigener und nicht signiert; niemand sonst hat ihn geprüft (sag Ja, um ihn zu "
            "benutzen)"),
        "bnd.terms": (
            "Baustein {block} bringt Teile mit eigenen Lizenzbedingungen mit ({licences}): Lies sie und nimm sie "
            "zuerst an"),
        "bnd.terms_not_free": (
            "Baustein {block} bringt Teile mit eigenen Lizenzbedingungen mit ({licences}, nicht alle frei): Lies sie "
            "und nimm sie zuerst an"),
        "bnd.eng.modes": "die Engines laufen auf eine dieser Arten: {modes}",
        "bnd.eng.modes_not": "die Engines laufen auf eine dieser Arten: {modes}, nicht {value}",
        "bnd.rt.llama":
            "das llama.cpp-Runtime-Paket des Boards ist noch nicht gebaut; baue zuerst die Runtime des Boards",
        "bnd.rt.package": (
            "das Paket {project} des Boards ist noch nicht gebaut; das Framework baut es für das Board, wenn du das "
            "Bundle baust, nach deinem Ja"),
        "bnd.choose": "{component}: Wähle die Datei für {role}",
        "bnd.choose_format": "{component}: Wähle die Datei für {role} ({formats})",
        "bnd.program_arch": "{component}: Das Programm ist für {arch} gebaut, auf dem Board läuft {board}",
        "bnd.no_machine": "keine bekannte Maschine",
        "bnd.unknown_arch": "eine unbekannte Architektur",
        "bnd.offline": "{component}: Offline-Modus: {why}",
        "bnd.not_own_network": "die Adresse liegt nicht im eigenen Netzwerk",
        "bnd.the_role": "die Datei für {role}",
        "bnd.mem.or_unmeasured":
            "oder plane nach deinem eigenen Ja ohne die Messung (dann gilt der in der Probe angegebene Speicher)",
        "bnd.mem.measured_why": "gemessen: {why}",
        "bnd.harness.none":
            "{component}: Auf diesem Computer ist kein Harness {harness} aufgenommen; nimm ihn zuerst auf",
        "bnd.harness.no_tree": (
            "{component}: Auf diesem Computer ist kein Harness {harness} mit dem Baum {tree} aufgenommen; nimm ihn "
            "zuerst auf"),
        "bnd.harness.in": (
            "{component}: Harness {harness} bei {pin}, Baum {tree}; sein Installer läuft nur, wenn du ihn startest "
            "(zuerst der Probelauf), als root über llmcf-install"),
        "bnd.harness.assume": "sein Schalter, der alles annimmt, ist im Bundle (deine Wahl)",
        "bnd.eng.free": "gemessen frei",
        "bnd.eng.declared": "angegeben",
        "bnd.eng.in_turn": "nacheinander",
        "bnd.eng.together": "alle zusammen",
        "bnd.eng.fits": "passt",
        "bnd.eng.no_fit": "passt nicht",
        "bnd.eng.numbers": (
            "alle zusammen: {engines} MB für die Engines + {rest} MB für den Rest + {reserve} MB Reserve = "
            "{together} MB von {available} MB ({how}): {fits_together}; nacheinander: die größte Engine {largest} "
            "{mb} MB + {rest} + {reserve} = {one} MB: {fits_one}; deine Wahl: {choice}"),
        "bnd.chk.arch": "auf dem Board läuft {arch}; jedes Programm des Bundles muss dafür gebaut sein",
        "bnd.chk.init": "auf dem Board läuft {init}; kein Bestandteil startet von selbst",
        "bnd.chk.init_unit": "auf dem Board läuft {init}; Autostart braucht systemd",
        "bnd.chk.init_unknown": "ein Init-System, das die Probe nicht nennt",
        "bnd.chk.no_root": "keine Root-Aktion ist nötig",
        "bnd.chk.root_skipped": "die Variante ohne Root-Rechte lässt die Root-Aktionen aus",
        "bnd.chk.sudo": "sudo auf dem Board: {sudo}; die Root-Aktionen brauchen llmcf-install",
        "bnd.chk.sudo_unknown": "nicht in der Probe",
        "bnd.chk.block": "Baustein {block}",
        "bnd.chk.about": "etwa {need} MB",
        "bnd.chk.arch_unnamed": "eine Architektur, die sein Eintrag nicht nennt",
        "bnd.file_unread": "{component}: Die Datei für {role} lässt sich nicht lesen ({error})",
        "bnd.vis.no_model": (
            "{component}: Die Modelldatei ist kein Sprachmodell (general.architecture {arch}); der Projektor gehört "
            "in die mmproj-Datei"),
        "bnd.vis.missing": "fehlt",
        "bnd.vis.pair": "ein {arch}-Modell mit seinem CLIP-Bildprojektor",
        "bnd.vis.pair_base": "ein {arch}-Modell mit seinem CLIP-Bildprojektor aus derselben Grundlage ({base})",
        "bnd.trust.signed": "von seinem Autor signiert, aber nicht aus dem signierten Index",
        "bnd.trust.own": "dein eigener und nicht signiert",
        "bnd.build.problems": "das Bundle lässt sich nicht bauen: {why}",
        "bnd.svc.kept_only": (
            "{program} ist für die Architektur des Boards auf diesem Computer noch nicht gebaut; der Plan der Person "
            "im Fenster der Board-Bundles baut es einmal (der Plan einer KI liest nur)"),
        "bnd.svc.assignment": "{option} nimmt BESTANDTEIL.NAME=WERT, nicht {value}",
        "bnd.report.kept":
            "deine geänderten Dateien blieben, die neue Version liegt jeweils als .llmcf-new daneben: {names}",
        "bnd.report.would_keep": "deine geänderten Dateien blieben erhalten: {names}",
        "bnd.report.failed": "fehlgeschlagen: {names}",
        "bnd.report.needs_root": "braucht root: {names}",
        "bnd.gwstate.ok": "in Ordnung",
        "bnd.gwstate.not_installed": "nicht installiert",
        "bnd.gwstate.not_running": "läuft nicht",
        "bnd.gwstate.no_answer": "keine Antwort",
        "bnd.gwstate.certificate_changed": "Zertifikat geändert",
        "bnd.gwstate.unknown": "unbekannt",
        "bnd.gwstate.model": "Modell {state}",
        "bnd.gwstate.pinned": "TLS, festgehalten",
        "bnd.gwstate.speed": "{speed} Token/s",
        "bnd.gwstate.line": "Gateway {gateway}: {state}",
        "bnd.run.result": "Ergebnis: {result} ({changed} geändert)",
        "bnd.run.result_detail": "Ergebnis: {result} ({changed} geändert) - {detail}",
        "bnd.run.changed": "das gespeicherte Bundle ist nicht das, das gebaut wurde: {why}",
        "bnd.run.uploading": "{name} wird hochgeladen ...",
        "bnd.rh.gnu_arch": (
            "{program} wird für aarch64-Boards mit glibc gebaut (Rockchips NPU-Runtime gibt es nur dort), nicht für "
            "{arch}"),
        "bnd.rh.arch": (
            "llmcf-install wird für Boards mit x86_64, aarch64 und armv7 gebaut, nicht für {arch}; wähle die "
            "Variante ohne Root-Rechte"),
        "bnd.rh.not_glibc": (
            "das gebaute {program} ist kein glibc-Programm innerhalb seiner Mindestversion für {target} und wurde "
            "deshalb nicht behalten. {ways}"),
        "bnd.rh.not_static":
            "das gebaute {program} ist kein statisches Programm für {target} und wurde deshalb nicht behalten. {ways}",
        "bnd.rh.cargo": "cargo konnte {program} nicht bauen: {why}",
        "bnd.rh.offline": (
            "{program} liegt für die Architektur des Boards nicht auf diesem Computer, und der Offline-Modus ist an "
            "(der Bau holt die festgelegten Rust-Crates). {ways} Baue es einmal online."),
        "bnd.rh.no_builder": "{program} ist nicht gebaut: Weder cargo noch eine Container-Engine ist da. {ways}",
        "bnd.rh.building": "{program} wird für {target} gebaut (einmal; es bleibt für spätere Bundles) ...",
        "bnd.rh.failed": "{program} ließ sich nicht bauen: {error}. {ways}",
        "bnd.gguf.short": "{file}: sein GGUF-Kopf endet zu früh",
        "bnd.gguf.short_file": "sein GGUF-Kopf endet zu früh",
        "bnd.gguf.string": "{file}: ein GGUF-Text ist länger, als der Kopf erlaubt",
        "bnd.gguf.string_file": "ein GGUF-Text ist länger, als der Kopf erlaubt",
        "bnd.gguf.array": "{file}: eine GGUF-Liste ist größer als die Datei",
        "bnd.gguf.array_file": "eine GGUF-Liste ist größer als die Datei",
        "bnd.gguf.none": "{file}: keine GGUF-Datei",
        "bnd.gguf.none_file": "keine GGUF-Datei",
        "bnd.gguf.version": "{file}: eine GGUF-Version, die llama.cpp nicht liest",
        "bnd.gguf.version_file": "eine GGUF-Version, die llama.cpp nicht liest",
        "bnd.gguf.keys": "{file}: mehr GGUF-Schlüssel, als ein Kopf hat",
        "bnd.gguf.keys_file": "mehr GGUF-Schlüssel, als ein Kopf hat",
        "bnd.gguf.type": "{file}: ein GGUF-Wert unbekannter Art {type}",
        "bnd.meas.not_measured": (
            "dieses Board ist noch nicht vermessen: Lass einmal den Benchmark auf dem Board laufen (er misst den "
            "Speicher des Boards mit dem Modell); ein Board-Grenzwert wird nie geraten"),
        "bnd.meas.no_memory": "das Board hat seinen Speicher nicht gezeigt",
        "bnd.meas.no_start": (
            "der Server startete mit diesem Modell auf dem Board nicht ({usable} MiB nutzbar): Versuch ein kleineres "
            "Modell oder eine kleinere Quantisierung"),
        "bnd.meas.one_step": (
            "der Server startete nur mit einer Kontextstufe ({usable} MiB nutzbar): Versuch ein kleineres Modell "
            "oder eine kleinere Quantisierung"),
        "bnd.meas.fits": (
            "{ctx} Token passen neben das Modell ({model} MiB), KV-Cache {kv}, {cache} MiB Prompt-Cache, {reserve} "
            "MiB bleiben frei"),
        "bnd.meas.no_fit": (
            "das Modell ({model} MiB) lässt von den {usable} nutzbaren MiB nur Platz für {ctx} Token: Versuch ein "
            "kleineres Modell oder eine kleinere Quantisierung"),
    },
}
