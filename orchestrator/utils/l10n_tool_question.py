#!/usr/bin/env python3
"""
The question before an AI's call (tools/confirmation.py): its frame, who asks, what each tool looked up and says it
will do (tools/tools_*.py, tools/framework_tools.py, Core/build_plan.py), the names of the tools, and the words found by
their English text (a fact's label, where an external text is from).
"""

TEXTS = {
    "en": {
        "ask.yes": "yes",
        "ask.no": "no",
        "ask.unknown": "unknown",
        "ask.none": "none",
        "ask.nothing": "nothing",
        "ask.and_more": "{first}{more}",
        "ask.heal.config": (
            "Sets the framework setting build_jobs to 1 (fewer parallel compile jobs for image builds), then retries "
            "build request {rid} once."),
        "ask.heal.retry": "Retries build request {rid} once, without changes.",
        "ask.heal.other": "Applies the proposed fix and retries build request {rid} once.",
        "ask.heal.destructive": "{strategy} (destructive: deletes data)",
        "ask.heal.automatic": "{strategy}",
        "ask.heal.manual": "{strategy} (a manual step: the framework cannot apply it)",
        "ask.from.ai": "written by an AI",
        "ask.from.log_analysis": "from the build log analysis",
        "ask.heal.dismiss":
            "Dismisses the self-healing proposal of build request {rid}; the failed build is not retried.",
        "ask.build.identical": (
            "{label} (built {when}) has every chosen option of this build; this builds it again (nothing is skipped "
            "by itself)"),
        "ask.build.earlier": "earlier",
        "ask.bundle.what": "{id}: {components}; mode {mode}; sends up to {size}",
        "ask.bundle.login": "{user}@{address}, with the framework's key only",
        "ask.bundle.board": (
            "the bundle's signed installer checks every file and installs the unprivileged steps, each only once; "
            "root actions stop it: they run only through llmcf-install after the person's own yes in the CLI or the "
            "Board bundle window, never from here"),
        "ask.bundle.undo": (
            "the installer the board keeps can roll back or uninstall the bundle's own steps (the framework's Board "
            "bundle window)"),
        "ask.bundle.does": "Sends bundle {id} to the board {device} and installs its unprivileged steps there.",
        "ask.bundle.no_root": "this bundle has none",
        "ask.pack.verified": "{trust} (signed index: reviewed and reproduced independently)",
        "ask.pack.reviewed": "{trust} (signed index: reviewed)",
        "ask.pack.adds_target": (
            "It adds build scripts and a Dockerfile to this computer; the image build runs with network access the "
            "first time the target is built."),
        "ask.pack.adds_knowledge": (
            "The knowledge base is saved as a snapshot first, so the import can be undone; its pages are added to "
            "the knowledge base and later reach AI models as reference data."),
        "ask.pack.topic_from_id": (
            "{topic} (taken from the pack id: the pack was made before packs named their topic; installing confirms "
            "it)"),
        "ask.pack.installs":
            "Installs the {kind} pack {id} {version} from the signed community index (trust {trust}) into {folder}.",
        "ask.pack.what": "{kind} {id} {version} by {author} (licence {licence})",
        "ask.pack.download": "{size} bytes, sha256 {sha256} (checked)",
        "ask.pack.target": "{target} (its pages are found under this target)",
        "ask.disk_snapshot": "knowledge snapshot taken first: {disk}",
        "ask.pack.no_base": "no Dockerfile with a base image found in the pack",
        "ask.export.does": (
            "Creates a pack signed with your key {signer} as author {author}: a {kind} pack of {name}, written to "
            "the contributions folder (community/contributions) on this computer. Nothing is uploaded."),
        "ask.export.key": "your community key {signer}",
        "ask.export.scrub": (
            "home folders, network addresses, host and user names and secrets are removed from every file; the "
            "result lists only how many lines changed per file"),
        "ask.export.pages": (
            "your own crawled pages; pages from installed knowledge packs are left out, and every page keeps its "
            "source address"),
        "ask.export.licences": (
            "a page goes in with its full text only where its licence allows passing it on (with the attribution it "
            "requires); every other page only as its address and short facts; the result counts both"),
        "ask.pack.uninstalls": (
            "Uninstalls the {kind} pack {id}: its folder and import notes go to the trash (the person can restore "
            "them there)."),
        "ask.crawl.does": (
            "Crawls {sites} documentation sites from this computer into the local knowledge base: up to {pages} "
            "pages per start address, {depth} links deep, at least {delay} s between requests. The sites' "
            "robots.txt, robots directives and TDMRep reservations are honoured and cannot be switched off."),
        "ask.crawl.does_one": (
            "Crawls {sites} documentation site from this computer into the local knowledge base: up to {pages} pages "
            "per start address, {depth} links deep, at least {delay} s between requests. The sites' robots.txt, "
            "robots directives and TDMRep reservations are honoured and cannot be switched off."),
        "ask.crawl.every_language": "every language",
        "ask.crawl.pdfs_read": "read",
        "ask.crawl.pdfs_out": "left out",
        "ask.crawl.snapshot": (
            "a snapshot is taken before each start address, so the crawl can be undone; the pages later reach AI "
            "models as reference data"),
        "ask.docs.code":
            "{count} files the framework ships (never the person's settings, own targets or installed packs)",
        "ask.docs.no_code": "not included",
        "ask.docs.nothing": "nothing to write",
        "ask.docs.does": (
            "Indexes the framework's own {what} into the local knowledge base, so Ditto and AI clients can search "
            "them (search_knowledge, kind docs). A file indexed before is replaced."),
        "ask.docs.files": "{count} files: README, CONTRIBUTING and the docs folder",
        "ask.docs.snapshot": "a snapshot is taken first, so the index can be undone with a restore",
        "ask.web.does": (
            "Searches the web for the question below. It leaves this computer (after the privacy filter) to "
            "{services}; only addresses, titles and short texts of strangers come back, never a page."),
        "ask.web.back": "addresses, titles and short texts; nothing is stored",
        "ask.size_unknown": "size unknown",
        "ask.docs.what": "{count} documentation files ({size})",
        "ask.docs.what_code": "{docs} and {count} code and configuration files ({size})",
        "ask.web.engine_here": "the search engine on this computer",
        "ask.web.engine_at": "the search engine at {address}",
        "ask.web.no_api": "(no search API is listed)",
        "ask.web.page": "a search page (HTML)",
        "ask.export.own_pages": "your own pages of the knowledge base",
        "ask.export.target": "target {name}",
        "ask.package.does": (
            "Packages the built model {model} ({size}) for the device profile {profile} into a deployment package in "
            "the output folder."),
        "ask.package.does_docker": (
            "Packages the built model {model} ({size}) for the device profile {profile} into a deployment package in "
            "the output folder, with its Docker images."),
        "ask.deploy.package": "{file}, {size}, sha256 {sha256}",
        "ask.deploy.no_manifest": "no build manifest in the package",
        "ask.deploy.target": "{target}: trust {trust}",
        "ask.package.disk": "{free} free on the output folder's disk, about {needed} needed",
        "ask.package.images": "{images} (pinned by digest or built on this computer)",
        "ask.package.runtime": (
            "{version} from Rockchip ({size}, checked by its sha256), in a folder of its own on the board"),
        "ask.deploy.key": "{type} {fingerprint}, the key you trusted ({via}, {when}); read from the device just now",
        "ask.deploy.on_device": (
            "deploy.sh, written by the framework: checks the package's checksums, then installs the model into the "
            "models folder of the device account (or loads the packed Docker images and starts their containers); it "
            "runs as the device account"),
        "ask.deploy.does": "Copies the package {package} to the device {device} and runs its deploy.sh there.",
        "ask.gui.read_form": "Reads the form '{form}' in the framework's window (nothing changes).",
        "ask.gui.read_forms": "Reads which forms are open in the framework's window (nothing changes).",
        "ask.gui.wizard_next":
            "Moves the target module wizard to the next page (nothing is created: only your Finish does that).",
        "ask.gui.wizard_back":
            "Moves the target module wizard to the previous page (nothing is created: only your Finish does that).",
        "ask.gui.then_wizard_next": "Then it moves to the next page.",
        "ask.gui.then_wizard_back": "Then it moves to the previous page.",
        "ask.gui.other_page": "this field is not on the wizard's current page",
        "ask.gui.chosen": "the person chose this value",
        "ask.gui.editing": "the person is editing this field now",
        "ask.gui.cut": "{start} ... ({count} characters; the form shows all of it)",
        "ask.gui.not_filled": "not filled: {why}",
        "ask.gui.now": "{label} (now)",
        "ask.gui.this_app": "this AI app",
        "ask.gui.fills": (
            "Fills {count} fields of the {form} in the window, marked as filled by {who}; you can change them or "
            "undo with one click. Nothing is started or saved."),
        "ask.gui.fills_one": (
            "Fills {count} field of the {form} in the window, marked as filled by {who}; you can change them or undo "
            "with one click. Nothing is started or saved."),
        "ask.gui.wizard_state":
            "Reads the target module wizard's current page in the framework's window (nothing changes).",
        "ask.gui.show": "Shows the window '{window}' of the framework (nothing changes).",
        "ask.gui.wizard_open":
            "Opens the target module wizard in the window (nothing is created: only your Finish does that).",
        "ask.gui.wizard_docs": (
            "Opens the Deep Ingest window with the framework's documentation links for this hardware; nothing is "
            "crawled until you start it."),
        "ask.hf.permissive": "permissive",
        "ask.hf.restrictive": "restrictive",
        "ask.hf.licence_unknown": "unknown: read it",
        "ask.hf.licence": "{licence} ({kind})",
        "ask.hf.file_hashed": "{file} ({size}, sha256 listed by the Hub)",
        "ask.hf.file_small": "{file} ({size}, a small file without LFS: pinned by size)",
        "ask.hf.disk": "{free} free on the models folder's disk, {after} after the download",
        "ask.hf.disk_resumed": (
            "{free} free on the models folder's disk, {after} after the download (a part downloaded earlier is "
            "resumed)"),
        "ask.hf.gated": "{kind}; your Hugging Face token stored in the framework has access",
        "ask.hf.base": "{model}: licence {licence}, gating {gating}",
        "ask.hf.pickle": "PyTorch pickle weights: they can run code when loaded",
        "ask.hf.does":
            "Downloads {file} ({size}) of {model} from huggingface.co (commit {commit}) into the models folder.",
        "ask.know.client": "an AI client",
        "ask.know.claims": (
            "Puts one claim into Ditto's archive, as {who} proposes, after fixed rules checked it against the stored "
            "page."),
        "ask.know.takes_in": (
            "Reads #{number} of {repository} from GitHub ({address}), {token}, stores it in the knowledge base as a "
            "public page and puts one claim from it into Ditto's archive, as {who} proposes. Its text is a "
            "stranger's; nothing is written on GitHub."),
        "ask.know.takes_fork": (
            "Reads from GitHub ({address}), {token}, how the fork {repository} differs from its upstream, stores it in "
            "the knowledge base as a public page and puts one claim from it into Ditto's archive, as {who} proposes. "
            "Its text is a stranger's; nothing is written on GitHub."),
        "ask.know.model_first": "downloaded once first (about {size} from huggingface.co)",
        "ask.know.model_maybe": "downloaded once (about {size}) if it is not on this computer yet",
        "ask.know.model_here": "on this computer already; nothing is downloaded",
        "ask.know.deletes": "Deletes one entry of Ditto's archive, as {who} proposes; you can undo it.",
        "ask.know.replaces": (
            "Replaces one entry of Ditto's archive by the corrected value as your confirmation, as {who} proposes; "
            "you can undo it."),
        "ask.know.corrects": (
            "Corrects one excerpt of the knowledge base in place, as {who} proposes: the wrong words are replaced, "
            "the source's own text is kept with the correction, and you can undo it."),
        "ask.mojo.does": "Mojo Miracle repairs {code}: {plan}.",
        "ask.opt.not_listed": "not listed",
        "ask.opt.zip": "its golden ZIP next to it",
        "ask.opt.nothing_else": "nothing else",
        "ask.opt.size": "{size} (moved to the trash: the space stays used until the person empties the trash)",
        "ask.opt.deletes": (
            "Moves the built model {model} ({size}) from the output folder to the trash; the person can restore it "
            "there."),
        "ask.opt.backup": (
            "the current knowledge base is saved first as the snapshot {snapshot}; the restore does not start "
            "without it (an empty knowledge base needs none)"),
        "ask.opt.room": "backup snapshot: {disk}",
        "ask.opt.restores": (
            "Replaces the whole knowledge base with the snapshot {snapshot}; what was added since is removed (kept "
            "in the backup snapshot)."),
        "ask.opt.from_trash":
            "Moves {item} from the trash back to {place} (next to it with a new name when that place is taken).",
        "ask.recipe.what": "{id} by {author}, made {day}, model licence {licence} (trust {trust})",
        "ask.recipe.what_standing": (
            "{id} by {author}, made {day}, model licence {licence} (trust {trust}, installed under a standing "
            "approval)"),
        "ask.recipe.options": "importance matrix {imatrix}, context length {context}",
        "ask.recipe.default": "the target default",
        "ask.recipe.does": "Builds the community recipe {recipe}: {build}",
        "ask.recipe.unchanged": "nothing: built as the recipe pins it, and the result is compared with its reference",
        "ask.recipe.dataset": "{name}, sha256 {sha256} (checked)",
        "ask.rt.source_here": "the pinned source is cached",
        "ask.rt.source_fetched":
            "fetches the pinned llama.cpp source {tag} (about 215 MB) from GitHub, checked against the pinned commit",
        "ask.rt.model_here": "catalog tier {tier}: {file}, {size}, pinned by sha256; already downloaded",
        "ask.rt.model_fetched":
            "catalog tier {tier}: {file}, {size}, pinned by sha256; downloaded from huggingface.co",
        "ask.rt.builds": (
            "Builds llama.cpp's server for this computer from the pinned commit {source}: {builds} (a CPU build "
            "takes a few minutes, a GPU build longer)"),
        "ask.rt.one_build": "{backend} build",
        "ask.rt.reuses": "Reuses the builds already made for this computer from the pinned commit",
        "ask.rt.and_model": "{what}, and downloads the catalog model {tier} ({size}).",
        "ask.rt.only": "{what}.",
        "ask.rt.image": "Ditto's image {image} ({backend}), Docker mode",
        "ask.rt.installed": "{name} ({backend}), {label}, bare metal",
        "ask.rt.trusted": "a catalog model pinned by sha256: trusted",
        "ask.rt.untrusted": "not a catalog model: UNTRUSTED (a user conversion or a download)",
        "ask.rt.in_sandbox": "in the Docker sandbox (no network, no capabilities, read-only)",
        "ask.rt.native": "natively on this computer (Ditto's own model)",
        "ask.rt.measures_sandbox":
            "Measures the speed of {model} with llama-bench on this computer in the Docker sandbox.",
        "ask.rt.measures_native": "Measures the speed of {model} with llama-bench on this computer natively.",
        "ask.rt.board_runtime": "llama.cpp for {system} ({libc}), build {build}: {state}",
        "ask.rt.built": "already built",
        "ask.rt.built_first": "built first in the builder container {image} (Docker, no network during the build)",
        "ask.rt.built_fetched": (
            "built first in the builder container {image} (Docker, no network during the build); fetches the pinned "
            "source (about 215 MB)"),
        "ask.rt.install_systemd":
            "root-owned into {folder} and the systemd unit, with sudo -n (you confirmed it on {when})",
        "ask.rt.install_user":
            "as the device account into its llm-framework data folder with the start script (127.0.0.1 only)",
        "ask.rt.as_engine": "llmcf-engine, the engines' own account (your choice in the deploy settings)",
        "ask.rt.as_account": "the device account",
        "ask.rt.groups":
            "the device account joins the board's groups for the GPU and the NPU (your answer in the deploy settings)",
        "ask.rt.kv_systemd": "{choice} (the systemd unit starts the server with it)",
        "ask.rt.kv_command": "{choice} (named in the start command)",
        "ask.rt.deploys": "Installs the self-built llama.cpp runtime on the device {device}.",
        "ask.rt.deploys_build":
            "Installs the self-built llama.cpp runtime on the device {device}, building it first on this computer.",
        "ask.rt.bench_as_engine": (
            "the checks of the deployed runtime and a short llama-bench run, as the engines' own account "
            "llmcf-engine, never as root"),
        "ask.rt.bench_as_account":
            "the checks of the deployed runtime and a short llama-bench run, as the device account, never as root",
        "ask.rt.disk": "about {needed} needed (estimate), {free} free",
        "ask.rt.origin": "self-built from the pinned commit; never a prebuilt archive",
        "ask.rt.start_model": "tier {tier}: {file} ({why})",
        "ask.rt.server": "on 127.0.0.1 only, with a new key for every start (never shown to an AI)",
        "ask.rt.starts": "Starts Ditto's local model server on this computer with the model {tier}.",
        "ask.rt.model_hash": "{model}, sha256 {sha256}",
        "ask.rt.program": "llama-bench of the self-built build {build} ({backend})",
        "ask.rt.not_the_board": (
            "this measures this computer in the sandbox, not the board: the real values of a model built for a board "
            "come from the board (deploy it, then run_device_benchmark)"),
        "ask.rt.key": "{type} {fingerprint}, the key you trusted; read from the device just now",
        "ask.rt.probe_as": "the framework's read-only hardware probe runs as the device account; nothing is installed",
        "ask.rt.probes":
            "Runs the hardware probe on the device {device} over SSH and stores the result under its device id.",
        "ask.rt.checks": (
            "the new build's programs are checked on the device before it becomes active; a build that fails is "
            "removed and the previous one stays active"),
        "ask.rt.board_model": "{file} on the device (from its deploy settings)",
        "ask.rt.board_path": "{path} on the device",
        "ask.rt.consent": (
            "if that file is not a catalog model (checked by its sha256 on the device), it is untrusted: approving "
            "this lets llama-bench load it natively on the device, not in a sandbox, and your consent is written to "
            "the audit log first"),
        "ask.rt.benches":
            "Runs the runtime checks and a short benchmark on the device {device} with the model {file}.",
        "ask.cpu.used": "CPU features used: {names}",
        "ask.cpu.base": "CPU features used: none beyond the base level",
        "ask.cpu.unusable": "The machine has {feature}, the build cannot use it: {why}",
        "ask.kv.chosen": "{kind} (the person's choice in the deploy settings)",
        "ask.kv.little": "{kind} (automatic: little memory is left next to the model on this board ({free} GiB))",
        "ask.kv.enough": "{kind} (automatic: enough memory on this board)",
        "ask.kv.unknown": "{kind} (automatic: the board's memory is not known yet)",
        "ask.kv.measured": "{kind} (automatic from the board's measurement ({free} GiB left next to the model))",
        "ask.rt.chosen": "chosen",
        "ask.rt.chosen_earlier": "chosen earlier ('{option}' returns to the recommendation)",
        "ask.set.change": "{old} -> {new}",
        "ask.set.tightens": "{old} -> {new} (tightens what an AI may do)",
        "ask.set.does": (
            "Changes {count} framework settings ({names}) for every AI and for your own builds, and saves them in "
            "your config.yml."),
        "ask.set.does_one": (
            "Changes {count} framework setting ({names}) for every AI and for your own builds, and saves them in "
            "your config.yml."),
        "ask.mod.soft": "WARNING: the module goes above a soft limit (below); approving overrides it.",
        "ask.image.official": "Docker Official Image",
        "ask.image.other":
            "other registry: {registry}; prebuilt image made by its publisher, not checked by the framework",
        "ask.mod.platforms_unknown": "unknown ({why})",
        "ask.mod.not_looked_up": "not looked up",
        "ask.mod.match": "one matches this computer",
        "ask.mod.no_match":
            "no matching platform for this computer (the build would need emulation, if it works at all)",
        "ask.mod.match_unknown": "a match with this computer is unknown",
        "ask.mod.platforms": "{names}; this computer: {host}; {match}",
        "ask.mod.resolved": "{digest} (resolved now from the tag {tag})",
        "ask.mod.probe": "planned from probe {id} ({label})",
        "ask.mod.no_probe": "no probe given: the device runtime is planned when the board is probed",
        "ask.mod.does": (
            "Creates the target module '{name}' (folder targets/{folder}) from an AI's definition: untested on real "
            "hardware, support level community, marked ai-generated. Its build image starts from {image} and is "
            "built with network access on this computer the first time the target is built."),
        "ask.mod.image_build": "runs with network access on this computer, outside the build sandbox",
        "ask.mod.untested": (
            "Nobody here may have run this module on the board; builds of it warn that it is untested and "
            "AI-generated."),
        "ask.tune.does": (
            "Measures {count} quantization types of the model for {where} in a Docker build on this computer (no "
            "model is kept, a report is): {build}"),
        "ask.numbered.tuning": "Tuning {number}",
        "ask.numbered.address": "Start address {number}",
        "ask.numbered.base": "Base image ({file})",
        "ask.numbered.rules": "Rules: {file}",
        "ask.pr.token": "the person's GitHub token for pull requests",
        "ask.pr.default_branch": "the repository's default branch",
        "ask.up.token": "with the person's GitHub token",
        "ask.up.no_token": "without a token (GitHub's lower limits)",
        "ask.up.search": "searches the issues and pull requests",
        "ask.up.issue": "reads issue or pull request #{number}",
        "ask.up.pull": "reads the changed files and diff of pull request #{number}",
        "ask.up.rules": "reads the contribution rules",
        "ask.up.fork": "reads the differences from its upstream, with the changes,",
        "ask.up.does": (
            "Asks GitHub ({address}), {token}: {what} of {repositories}. Only texts of strangers come back; nothing "
            "is stored and nothing is written."),
        "ask.up.asked": "GitHub, {token}",
        "ask.pr.no_rules": "{repository} has none of the usual rules files ({files}); its README may say more.",
        "ask.pr.fork": (
            "Asks GitHub, with {token}, to make the person's fork of {repository} (only its default branch), or "
            "names the fork that exists. Nothing is proposed yet."),
        "ask.pr.push": (
            "Writes {count} changed files as one commit on the new branch {branch} of the person's fork of "
            "{repository}, on upstream commit {commit}, with {token}. The branch is public; nothing is proposed to "
            "the project yet."),
        "ask.pr.open": (
            "Opens a public pull request in {repository} from the person's branch {branch}, in the person's name, "
            "with {token}; the project's maintainers see it at once. At most one open pull request of the person per "
            "repository."),
        "ask.plan.not_estimated": "not estimated",
        "ask.plan.commit_asked": "commit {commit}, as requested",
        "ask.plan.commit_now": "commit {commit}, the default branch now",
        "ask.plan.commit_unknown": "default branch, commit unknown",
        "ask.plan.about": "about {size}",
        "ask.plan.amount_unknown": "an unknown amount",
        "ask.plan.disk": "Disk: {disk}.",
        "ask.plan.stop": "{text}.",
        "ask.plan.conversion": "Conversion on this computer",
        "ask.plan.conversion_fact": "conversion on this computer",
        "ask.plan.the_board": "the board",
        "ask.plan.on": "On {board}",
        "ask.plan.running": "running on {board}",
        "ask.plan.memory": "On {board}: {memory}.",
        "ask.plan.build": "runs a Docker build for {what} ({format}, optimization {level}) that may take a long time",
        "ask.plan.downloads": "Downloads {size} from huggingface.co ({commit}) and {build}.",
        "ask.plan.uses": "Uses the local model {model} and {build}.",
        "ask.plan.what": "{model} for {target}, {format}, optimization {level}",
        "ask.plan.files": "{count} files, about {size}",
        "ask.plan.files_staged": "{count} files, about {size} ({staged} already staged for this commit)",
        "ask.plan.sizes_unknown": "some sizes unknown",
        "ask.plan.pickle": (
            "pickle files only (.bin/.pt): loading them can run code inside the build container; the build sandbox "
            "contains it"),
        "ask.plan.no_weights": "no weight files found",
        "ask.plan.licence_permissive": "permissive",
        "ask.plan.licence_restrictive": "restrictive",
        "ask.plan.licence_unknown": "unknown",
        "ask.plan.not_gated": "not gated",
        "ask.plan.gated": "gated ({kind} approval on huggingface.co)",
        "ask.plan.token": "your Hugging Face token stored in the framework has access",
        "ask.plan.parameters": "about {count} billion (from the Hub)",
        "ask.plan.local": "{model}, {size}",
        "ask.plan.mounts": "{names} (read-only)",
        "ask.plan.support": "{trust}, support level {level}",
        "ask.plan.unchecked": "not checked: {what}",
        "ask.plan.sandbox": (
            "the conversion runs without network, capabilities or root, its stage modules under their own user "
            "(build_sandbox)"),
        "ask.plan.no_sandbox":
            "build_sandbox is off: the stage modules run as the stage runner's own user (legacy mode)",
        "ask.plan.imported":
            "imported from a file that is not in the signed community index; nobody reviewed its scripts",
        "ask.plan.image_build": (
            "a Docker image for the target is built first if none exists yet; the image build runs with network "
            "access on this computer, outside the build sandbox (size unknown, first build only)"),
        "ask.plan.image_offline": (
            "offline mode: no image is pulled or built; only an image of this target built earlier on this computer "
            "with the same settings is used, and without one the build stops"),
        "ask.image.hub":
            "other registry: docker.io (not an official image); prebuilt image made by its publisher, not checked",
        "ask.plan.hub_silent":
            "size unknown: Hugging Face could not be asked; the disk is not checked for the download",
        "ask.mem.fits": "fits: about {need} MB needed of {ram} MB ({source}; estimate)",
        "ask.mem.tight": "tight: about {need} MB needed of {ram} MB ({source}; estimate)",
        "ask.mem.does_not_fit":
            "does not fit (only with swap, if at all): about {need} MB needed of {ram} MB ({source}; estimate)",
        "ask.mem.unknown": "memory estimate unknown ({why})",
        "ask.mem.probe": "the board's probe",
        "ask.label.also_moved": "Also moved",
        "ask.label.archive_entry": "Archive entry",
        "ask.label.asked": "Asked",
        "ask.label.assistant_named": "Assistant named",
        "ask.label.author": "Author",
        "ask.label.back_to": "Back to",
        "ask.label.backup": "Backup",
        "ask.label.base_image": "Base image",
        "ask.label.base_model": "Base model",
        "ask.label.board": "Board",
        "ask.label.build": "Build",
        "ask.label.build_dependency": "Build dependency",
        "ask.label.build_request": "Build request",
        "ask.label.built_model": "Built model",
        "ask.label.bundle": "Bundle",
        "ask.label.cpu_features": "CPU features",
        "ask.label.calibration": "Calibration",
        "ask.label.calibration_dataset": "Calibration dataset",
        "ask.label.can_be_undone": "Can be undone",
        "ask.label.cause": "Cause",
        "ask.label.change": "Change",
        "ask.label.changed_from_the_recipe": "Changed from the recipe",
        "ask.label.checks": "Checks",
        "ask.label.code_and_configuration": "Code and configuration",
        "ask.label.commit": "Commit",
        "ask.label.commit_message": "Commit message",
        "ask.label.corrected_sentence": "Corrected sentence",
        "ask.label.corrected_to": "Corrected to",
        "ask.label.corrected_value": "Corrected value",
        "ask.label.deletes": "Deletes",
        "ask.label.deploy_as": "Deploy as",
        "ask.label.description": "Description",
        "ask.label.device": "Device",
        "ask.label.device_profile": "Device profile",
        "ask.label.diff": "Diff",
        "ask.label.digest": "Digest",
        "ask.label.disk": "Disk",
        "ask.label.docker_images": "Docker images",
        "ask.label.rkllm_runtime": "RKLLM runtime",
        "ask.label.documentation": "Documentation",
        "ask.label.download": "Download",
        "ask.label.embedding_model": "Embedding model",
        "ask.label.excerpt": "Excerpt",
        "ask.label.file": "File",
        "ask.label.files": "Files",
        "ask.label.fix_or_manual_step": "Fix or manual step",
        "ask.label.branch": "Branch",
        "ask.label.from_branch": "From branch",
        "ask.label.gating": "Gating",
        "ask.label.ground": "Ground",
        "ask.label.groups": "Groups",
        "ask.label.guessed_by_the_ai": "Guessed by the AI",
        "ask.label.hardware": "Hardware",
        "ask.label.host_key": "Host key",
        "ask.label.hugging_face": "Hugging Face",
        "ask.label.identical_build": "Identical build",
        "ask.label.image_build": "Image build",
        "ask.label.install": "Install",
        "ask.label.install_as": "Install as",
        "ask.label.installs_to": "Installs to",
        "ask.label.into": "Into",
        "ask.label.item": "Item",
        "ask.label.items": "Items",
        "ask.label.kv_cache": "KV cache",
        "ask.label.knowledge_base": "Knowledge base",
        "ask.label.languages_kept": "Languages kept",
        "ask.label.large_model": "Large model",
        "ask.label.licence": "Licence",
        "ask.label.licence_name_and_link": "Licence name and link",
        "ask.label.licence_texts": "Licence texts",
        "ask.label.licences": "Licences",
        "ask.label.local_model": "Local model",
        "ask.label.login": "Login",
        "ask.label.memory_estimate": "Memory estimate",
        "ask.label.model": "Model",
        "ask.label.model_file_sha256": "Model file sha256",
        "ask.label.model_licence": "Model licence",
        "ask.label.model_path": "Model path",
        "ask.label.model_sizes_for_this_board": "Model sizes for this board",
        "ask.label.mounted_into_the_build": "Mounted into the build",
        "ask.label.moved_to_the_trash": "Moved to the trash",
        "ask.label.new_branch_of_the_fork": "New branch of the fork",
        "ask.label.note": "Note",
        "ask.label.on_the_board": "On the board",
        "ask.label.on_the_device": "On the device",
        "ask.label.optimization_level": "Optimization level",
        "ask.label.origin": "Origin",
        "ask.label.output_format": "Output format",
        "ask.label.pdf_files": "PDF files",
        "ask.label.pack": "Pack",
        "ask.label.package": "Package",
        "ask.label.pages": "Pages",
        "ask.label.parameters": "Parameters",
        "ask.label.places_in_the_excerpt": "Places in the excerpt",
        "ask.label.plan": "Plan",
        "ask.label.platforms": "Platforms",
        "ask.label.pre_flight_check": "Pre-flight check",
        "ask.label.privacy_scrub": "Privacy scrub",
        "ask.label.problem": "Problem",
        "ask.label.program": "Program",
        "ask.label.project_rules": "Project rules",
        "ask.label.project_s_stance": "Project's stance",
        "ask.label.proposal": "Proposal",
        "ask.label.question": "Question",
        "ask.label.quote": "Quote",
        "ask.label.recipe": "Recipe",
        "ask.label.recipe_options": "Recipe options",
        "ask.label.recipe_reference": "Recipe reference",
        "ask.label.registry": "Registry",
        "ask.label.repositories": "Repositories",
        "ask.label.repository": "Repository",
        "ask.label.runtime": "Runtime",
        "ask.label.runtime_block": "Runtime block",
        "ask.label.sandbox": "Sandbox",
        "ask.label.sentence": "Sentence",
        "ask.label.server": "Server",
        "ask.label.server_runs_as": "Server runs as",
        "ask.label.signed_with": "Signed with",
        "ask.label.size": "Size",
        "ask.label.snapshot": "Snapshot",
        "ask.label.soft_limit": "Soft limit",
        "ask.label.source": "Source",
        "ask.label.sources": "Sources",
        "ask.label.strategy": "Strategy",
        "ask.label.target": "Target",
        "ask.label.target_files": "Target files",
        "ask.label.text": "Text",
        "ask.label.the_excerpt_afterwards": "The excerpt afterwards",
        "ask.label.the_source_says": "The source says",
        "ask.label.title": "Title",
        "ask.label.topic": "Topic",
        "ask.label.trust": "Trust",
        "ask.label.undo": "Undo",
        "ask.label.untested": "Untested",
        "ask.label.upstream_commit": "Upstream commit",
        "ask.label.value": "Value",
        "ask.label.vendor_software": "Vendor software",
        "ask.label.warning": "Warning",
        "ask.label.weights": "Weights",
        "ask.label.what_comes_back": "What comes back",
        "ask.label.what_goes": "What goes",
        "ask.label.where": "Where",
        "ask.label.why_it_matters": "Why it matters",
        "ask.label.why_this_image": "Why this image",
        "ask.label.your_consent": "Your consent",
        "ask.source.index": "text from the pack index, not checked",
        "ask.source.pack": "from the pack's files, not checked",
        "ask.source.address": "address given by the AI client",
        "ask.source.recipe": "from the recipe pack",
        "ask.source.ai": "written by the AI",
        "ask.source.question": "question given by the AI client",
        "ask.source.client": "written by the AI client",
        "ask.source.hub": "repository text from huggingface.co",
        "ask.source.target": "from the target's files",
        "ask.source.manifest": "from the build manifest, not checked",
        "ask.source.repository": "repository text, not checked",
        "ask.source.knowledge": "knowledge base",
        "ask.source.archive": "Ditto's archive",
        "ask.source.network": "a reply from huggingface.co or the network",
        "ask.source.ditto_value": "Ditto's value",
        "ask.source.app_value": "the AI app's value",
        "ask.source.ai_client": "The AI client",
        "ask.wrote": "the AI wrote {name}",
        "ask.tool.get_build_status": "Build status",
        "ask.tool.cancel_build": "Cancel a build",
        "ask.does.cancel_build": "Stops a build request that another client started (its container is stopped).",
        "ask.tool.get_job_status": "Job status",
        "ask.tool.cancel_job": "Cancel a job",
        "ask.does.cancel_job": "Stops a long operation (a job) that another client started.",
        "ask.tool.resolve_healing": "Decide on a self-healing proposal",
        "ask.tool.get_status": "Framework status",
        "ask.tool.start_build": "Start a build",
        "ask.does.start_build": (
            "Converts and quantizes a model in a Docker build on this computer; it may download the model first and "
            "take a long time."),
        "ask.tool.check_build_request": "Check a build request",
        "ask.tool.list_build_requests": "List build requests",
        "ask.tool.read_build_log": "Read build log",
        "ask.tool.list_artifacts": "List built models",
        "ask.tool.get_artifact_details": "Built model details",
        "ask.tool.bundle_plan": "Plan a board bundle",
        "ask.tool.harness_report": "Read harness run reports",
        "ask.tool.propose_bundle_block": "Propose a bundle block from a model",
        "ask.tool.bundle_deploy": "Deploy a board bundle",
        "ask.tool.list_packs": "List community packs",
        "ask.tool.add_pack_from_index": "Add a community pack",
        "ask.tool.export_pack": "Export a community pack to a file",
        "ask.tool.remove_pack": "Ask to uninstall a community pack",
        "ask.does.remove_pack": "Moves an installed community pack to the trash.",
        "ask.tool.crawl_docs_site": "Deep Ingest: crawl documentation sites",
        "ask.tool.list_devices": "List trusted devices",
        "ask.tool.create_deploy_package": "Create a deployment package",
        "ask.tool.deploy_to_device": "Deploy to a device",
        "ask.tool.index_framework_docs": "Index the framework's own documentation",
        "ask.does.index_framework_docs":
            "Adds the framework's own documents to the knowledge base (a snapshot is taken first).",
        "ask.tool.gui": "The framework's window (GUI)",
        "ask.does.gui": "Reads or fills the framework's window (marked, undoable; nothing is started or saved).",
        "ask.tool.propose_healing_fix": "Propose a fix for a failed build",
        "ask.does.propose_healing_fix": (
            "Stores a fix proposal for a failed build; it is shown to you as a manual step written by an AI client "
            "and is never run by the framework."),
        "ask.tool.search_hf_models": "Search Hugging Face models",
        "ask.tool.get_hf_model_info": "Hugging Face model details",
        "ask.tool.download_hf_file": "Download a Hugging Face file",
        "ask.tool.list_local_files": "List local model and dataset files",
        "ask.tool.search_knowledge": "Search knowledge base",
        "ask.tool.list_knowledge_sources": "List knowledge sources",
        "ask.tool.propose_archive_claim": "Propose an archive claim",
        "ask.tool.propose_knowledge_correction": "Propose a correction",
        "ask.does.propose_knowledge_correction":
            "Corrects one excerpt of the knowledge base or one entry of Ditto's archive.",
        "ask.tool.read_knowledge_source": "Read a knowledge source",
        "ask.tool.read_framework_log": "Read the framework's log",
        "ask.tool.run_mojo_oracle": "Check the installation (Mojo Oracle)",
        "ask.tool.run_mojo_miracle": "Repair one problem (Mojo Miracle)",
        "ask.does.run_mojo_miracle":
            "Repairs one problem Mojo Oracle found (only a harmless repair; nothing is deleted).",
        "ask.tool.run_doctor": "Check the installation",
        "ask.tool.delete_artifact": "Delete a built model",
        "ask.does.delete_artifact": "Moves a built model from the output folder to the trash.",
        "ask.tool.restore_knowledge_snapshot": "Restore a knowledge snapshot",
        "ask.does.restore_knowledge_snapshot":
            "Replaces the knowledge base with an earlier snapshot (a backup is taken first).",
        "ask.tool.list_trash": "List the trash",
        "ask.tool.restore_from_trash": "Restore from the trash",
        "ask.does.restore_from_trash": "Moves an item back from the trash to where it was.",
        "ask.tool.start_recipe_build": "Build a community recipe",
        "ask.does.start_recipe_build": (
            "Converts and quantizes a community recipe's model in a Docker build on this computer; it downloads the "
            "model first and may take a long time."),
        "ask.tool.build_local_runtime": "Build the local runtime",
        "ask.tool.start_local_runtime": "Start the local runtime",
        "ask.tool.stop_local_runtime": "Stop the local runtime",
        "ask.does.stop_local_runtime": "Stops Ditto's local model server on this computer.",
        "ask.tool.run_benchmark": "Benchmark a model",
        "ask.tool.probe_remote_device": "Probe a board",
        "ask.tool.deploy_device_runtime": "Deploy the board runtime",
        "ask.tool.run_device_benchmark": "Benchmark on a board",
        "ask.tool.get_settings": "Read settings",
        "ask.tool.update_settings": "Change settings",
        "ask.tool.report_cannot_do": "Report that a task cannot be done",
        "ask.tool.list_targets": "List targets",
        "ask.tool.get_target_capabilities": "Target capabilities",
        "ask.tool.get_hardware_probe": "Hardware probes",
        "ask.tool.probe_local_hardware": "Probe this computer",
        "ask.tool.create_target_module": "Create a target module",
        "ask.tool.start_tuning": "Measure the best quantization (Auto-Tuning)",
        "ask.does.start_tuning": (
            "Converts a model and measures several quantization types in a Docker build on this computer; it may "
            "download the model first and take a long time."),
        "ask.tool.get_tuning_report": "Read Auto-Tuning reports",
        "ask.tool.search_upstream": "Read the issues and pull requests of the projects the framework uses",
        "ask.tool.upstream_pull_request": "Propose a pull request to a project the framework uses",
        "ask.tool.web_search": "Search the web (addresses, titles, short texts)",
        "ask.probe_here": (
            "Runs the hardware probe on this computer for at most {seconds} seconds: it reads system information, "
            "starts tools such as nvidia-smi or vulkaninfo, and stores the result as probe 'local' (no host name)."),
        "ask.tier.read": "Reads information in the framework: {title}.",
        "ask.tier.local_write": "Changes something on this computer: {title}.",
        "ask.tier.external": "Reaches another device, installs third-party code or deletes data: {title}.",
        "ask.frame.by": "Requested by {who}.",
        "ask.frame.checked": "Checked by the framework:",
        "ask.frame.source": "{label} ({source}, not checked)",
        "ask.frame.situation": "Situation:",
        "ask.frame.needs_you": "Needs you (security / legal):",
        "ask.frame.trash": "Would be moved to the trash (it can be restored there):",
        "ask.frame.deleted": "Would be deleted:",
        "ask.frame.item": "{name}, {size} bytes: {what}",
        "ask.frame.item_kind": "{kind}, {size} bytes",
        "ask.frame.that_is": " (that is: {name})",
        "ask.frame.repaired": " (repaired; the AI wrote {text})",
        "ask.frame.renamed": "  (tool name repaired; the AI wrote {text})",
        "ask.frame.wants": "{who} wants to run '{title}' in the LLM Cross-Compiler Framework with:",
        "ask.frame.no_arguments": "  (no arguments)",
        "ask.frame.caller": "Caller: {who}",
        "ask.frame.shared": "Caller: {who} (they share one set of permissions)",
        "ask.frame.client": "Client: {name} (self-reported)",
        "ask.frame.unnamed": "unnamed client",
        "ask.frame.stop_asking": (
            "This AI client asks the framework to stop asking you before '{title}' calls like the one you just "
            "confirmed in it."),
        "ask.frame.not_again": "Do not ask again for:",
        "ask.frame.how_long": "For how long: {durations}",
        "ask.caller.all_stdio": "all local stdio clients",
        "ask.caller.cli": "you, in the CLI",
        "ask.caller.gui": "you, in the GUI",
        "ask.caller.token": "the MCP token '{name}'",
        "ask.caller.unnamed": "an unnamed caller",
        "ask.actor.stdio": "A local stdio client",
        "ask.actor.token": "The client with the MCP token '{name}'",
        "ask.by.ditto": "Ditto, the framework's assistant in this program",
        "ask.by.client": "{who}, with the permissions of {caller}",
        "ask.by.nameless": "an AI client that did not name itself",
        "ask.by.reported": "{name} (self-reported)",
        "ask.by.reported_over": "{name} (self-reported) over {transport}",
    },
    "de": {
        "ask.yes": "ja",
        "ask.no": "nein",
        "ask.unknown": "unbekannt",
        "ask.none": "keines",
        "ask.nothing": "nichts",
        "ask.and_more": "{first}{more}",
        "ask.heal.config": (
            "Setzt die Framework-Einstellung build_jobs auf 1 (weniger parallele Compile-Jobs beim Bau von Images) "
            "und versucht die Build-Anfrage {rid} einmal neu."),
        "ask.heal.retry": "Versucht die Build-Anfrage {rid} einmal neu, ohne Änderungen.",
        "ask.heal.other": "Wendet die vorgeschlagene Lösung an und versucht die Build-Anfrage {rid} einmal neu.",
        "ask.heal.destructive": "{strategy} (destruktiv: löscht Daten)",
        "ask.heal.automatic": "{strategy}",
        "ask.heal.manual": "{strategy} (ein Schritt von Hand: das Framework kann ihn nicht ausführen)",
        "ask.from.ai": "von einer KI geschrieben",
        "ask.from.log_analysis": "aus der Analyse des Build-Logs",
        "ask.heal.dismiss":
            "Verwirft den Lösungsvorschlag der Build-Anfrage {rid}; der gescheiterte Build wird nicht neu versucht.",
        "ask.build.identical": (
            "{label} (gebaut {when}) hat jede gewählte Option dieses Builds; hiermit wird er noch einmal gebaut (von "
            "selbst wird nichts übersprungen)"),
        "ask.build.earlier": "früher",
        "ask.bundle.what": "{id}: {components}; Modus {mode}; sendet bis zu {size}",
        "ask.bundle.login": "{user}@{address}, nur mit dem Schlüssel des Frameworks",
        "ask.bundle.board": (
            "der signierte Installer des Bundles prüft jede Datei und installiert die unprivilegierten Schritte, "
            "jeden nur einmal; bei Root-Aktionen hält er an: Sie laufen nur über llmcf-install, nachdem du auf der "
            "Kommandozeile oder im Fenster Board-Bundle selbst zugestimmt hast, nie von hier"),
        "ask.bundle.undo": (
            "der Installer, den das Board behält, kann die eigenen Schritte des Bundles zurückrollen oder "
            "deinstallieren (Fenster Board-Bundle des Frameworks)"),
        "ask.bundle.does":
            "Sendet das Bundle {id} an das Board {device} und installiert dort seine unprivilegierten Schritte.",
        "ask.bundle.no_root": "dieses Bundle hat keine",
        "ask.pack.verified": "{trust} (signierter Index: geprüft und unabhängig reproduziert)",
        "ask.pack.reviewed": "{trust} (signierter Index: geprüft)",
        "ask.pack.adds_target": (
            "Es bringt Build-Skripte und ein Dockerfile auf diesen Computer; der Image-Build läuft mit Netzzugriff, "
            "wenn das Target zum ersten Mal gebaut wird."),
        "ask.pack.adds_knowledge": (
            "Die Wissensbasis wird zuerst als Schnappschuss gesichert, damit sich der Import rückgängig machen "
            "lässt; seine Seiten kommen in die Wissensbasis und erreichen später KI-Modelle als Referenz."),
        "ask.pack.topic_from_id": (
            "{topic} (aus der Pack-ID übernommen: Das Pack entstand, bevor Packs ihr Thema nannten; die Installation "
            "bestätigt es)"),
        "ask.pack.installs": (
            "Installiert das Pack {id} {version} ({kind}) aus dem signierten Community-Index (Vertrauen {trust}) "
            "nach {folder}."),
        "ask.pack.what": "{kind} {id} {version} von {author} (Lizenz {licence})",
        "ask.pack.download": "{size} Bytes, sha256 {sha256} (geprüft)",
        "ask.pack.target": "{target} (seine Seiten sind unter diesem Target zu finden)",
        "ask.disk_snapshot": "zuerst entsteht ein Schnappschuss der Wissensbasis: {disk}",
        "ask.pack.no_base": "im Pack wurde kein Dockerfile mit einem Basis-Image gefunden",
        "ask.export.does": (
            "Erstellt ein Pack, signiert mit deinem Schlüssel {signer} als Autor {author}: ein Pack der Art {kind} "
            "aus {name}, geschrieben in den Ordner für Beiträge (community/contributions) auf diesem Computer. Es "
            "wird nichts hochgeladen."),
        "ask.export.key": "dein Community-Schlüssel {signer}",
        "ask.export.scrub": (
            "Home-Ordner, Netzwerkadressen, Host- und Benutzernamen und Secrets werden aus jeder Datei entfernt; das "
            "Ergebnis nennt nur, wie viele Zeilen sich je Datei geändert haben"),
        "ask.export.pages": (
            "deine eigenen gecrawlten Seiten; Seiten aus installierten Wissens-Packs bleiben draußen, und jede Seite "
            "behält ihre Quelladresse"),
        "ask.export.licences": (
            "eine Seite kommt nur dort mit ihrem ganzen Text hinein, wo ihre Lizenz die Weitergabe erlaubt (mit der "
            "verlangten Namensnennung); jede andere Seite nur mit Adresse und kurzen Angaben; das Ergebnis zählt "
            "beide"),
        "ask.pack.uninstalls": (
            "Deinstalliert das Pack {id} ({kind}): Sein Ordner und die Import-Notizen kommen in den Papierkorb (dort "
            "kannst du sie wiederherstellen)."),
        "ask.crawl.does": (
            "Crawlt {sites} Dokumentationsseiten von diesem Computer in die lokale Wissensbasis: bis zu {pages} "
            "Seiten je Startadresse, {depth} Links tief, mindestens {delay} s zwischen den Anfragen. robots.txt, "
            "Robots-Anweisungen und TDMRep-Vorbehalte der Seiten werden beachtet und lassen sich nicht abschalten."),
        "ask.crawl.does_one": (
            "Crawlt {sites} Dokumentationsseite von diesem Computer in die lokale Wissensbasis: bis zu {pages} "
            "Seiten je Startadresse, {depth} Links tief, mindestens {delay} s zwischen den Anfragen. robots.txt, "
            "Robots-Anweisungen und TDMRep-Vorbehalte der Seiten werden beachtet und lassen sich nicht abschalten."),
        "ask.crawl.every_language": "jede Sprache",
        "ask.crawl.pdfs_read": "werden gelesen",
        "ask.crawl.pdfs_out": "bleiben weg",
        "ask.crawl.snapshot": (
            "vor jeder Startadresse entsteht ein Schnappschuss, damit sich der Crawl rückgängig machen lässt; die "
            "Seiten erreichen später KI-Modelle als Referenz"),
        "ask.docs.code": (
            "{count} Dateien, die das Framework mitbringt (nie deine Einstellungen, eigenen Targets oder "
            "installierten Packs)"),
        "ask.docs.no_code": "nicht dabei",
        "ask.docs.nothing": "nichts zu schreiben",
        "ask.docs.does": (
            "Indexiert {what} des Frameworks in die lokale Wissensbasis, damit Ditto und KI-Clients sie durchsuchen "
            "können (search_knowledge, Art docs). Eine früher indexierte Datei wird ersetzt."),
        "ask.docs.files": "{count} Dateien: README, CONTRIBUTING und der Ordner docs",
        "ask.docs.snapshot":
            "zuerst entsteht ein Schnappschuss, damit sich der Index durch Wiederherstellen rückgängig machen lässt",
        "ask.web.does": (
            "Durchsucht das Web nach der Frage unten. Sie verlässt diesen Computer (nach dem Datenschutzfilter) zu "
            "{services}; zurück kommen nur Adressen, Titel und kurze Texte von Fremden, nie eine Seite."),
        "ask.web.back": "Adressen, Titel und kurze Texte; nichts wird gespeichert",
        "ask.size_unknown": "Größe unbekannt",
        "ask.docs.what": "{count} Dokumentationsdateien ({size})",
        "ask.docs.what_code": "{docs} und {count} Code- und Konfigurationsdateien ({size})",
        "ask.web.engine_here": "die Suchmaschine auf diesem Computer",
        "ask.web.engine_at": "die Suchmaschine unter {address}",
        "ask.web.no_api": "(keine Such-API eingetragen)",
        "ask.web.page": "eine Suchseite (HTML)",
        "ask.export.own_pages": "deinen eigenen Seiten der Wissensbasis",
        "ask.export.target": "dem Target {name}",
        "ask.package.does": (
            "Packt das gebaute Modell {model} ({size}) für das Geräteprofil {profile} in ein Deployment-Paket im "
            "Ausgabeordner."),
        "ask.package.does_docker": (
            "Packt das gebaute Modell {model} ({size}) für das Geräteprofil {profile} in ein Deployment-Paket im "
            "Ausgabeordner, mit seinen Docker-Images."),
        "ask.deploy.package": "{file}, {size}, sha256 {sha256}",
        "ask.deploy.no_manifest": "kein Build-Manifest im Paket",
        "ask.deploy.target": "{target}: Vertrauen {trust}",
        "ask.package.disk": "{free} frei auf dem Datenträger des Ausgabeordners, etwa {needed} nötig",
        "ask.package.images": "{images} (per Digest festgelegt oder auf diesem Computer gebaut)",
        "ask.package.runtime": (
            "{version} von Rockchip ({size}, per sha256 geprüft), auf dem Board in einem eigenen Ordner"),
        "ask.deploy.key":
            "{type} {fingerprint}, der Schlüssel, dem du vertraut hast ({via}, {when}); gerade vom Gerät gelesen",
        "ask.deploy.on_device": (
            "deploy.sh, vom Framework geschrieben: prüft die Prüfsummen des Pakets und installiert dann das Modell "
            "in den Modellordner des Gerätekontos (oder lädt die mitgepackten Docker-Images und startet ihre "
            "Container); es läuft als das Gerätekonto"),
        "ask.deploy.does": "Kopiert das Paket {package} auf das Gerät {device} und führt dort sein deploy.sh aus.",
        "ask.gui.read_form": "Liest das Formular '{form}' im Fenster des Frameworks (es ändert sich nichts).",
        "ask.gui.read_forms": "Liest, welche Formulare im Fenster des Frameworks offen sind (es ändert sich nichts).",
        "ask.gui.wizard_next": (
            "Blättert im Modul-Assistenten auf die nächste Seite (es wird nichts erstellt: das tut nur dein Klick "
            "auf Fertigstellen)."),
        "ask.gui.wizard_back": (
            "Blättert im Modul-Assistenten auf die vorige Seite (es wird nichts erstellt: das tut nur dein Klick auf "
            "Fertigstellen)."),
        "ask.gui.then_wizard_next": "Danach geht es zur nächsten Seite.",
        "ask.gui.then_wizard_back": "Danach geht es zur vorigen Seite.",
        "ask.gui.other_page": "dieses Feld ist nicht auf der aktuellen Seite des Assistenten",
        "ask.gui.chosen": "diesen Wert hast du selbst gewählt",
        "ask.gui.editing": "du bearbeitest dieses Feld gerade",
        "ask.gui.cut": "{start} ... ({count} Zeichen; das Formular zeigt alles)",
        "ask.gui.not_filled": "nicht ausgefüllt: {why}",
        "ask.gui.now": "{label} (jetzt)",
        "ask.gui.this_app": "diese KI-App",
        "ask.gui.fills": (
            "Füllt {count} Felder im Fenster aus ({form}), markiert als ausgefüllt von: {who}; du kannst sie ändern "
            "oder mit einem Klick zurücknehmen. Nichts wird gestartet oder gespeichert."),
        "ask.gui.fills_one": (
            "Füllt {count} Feld im Fenster aus ({form}), markiert als ausgefüllt von: {who}; du kannst es ändern "
            "oder mit einem Klick zurücknehmen. Nichts wird gestartet oder gespeichert."),
        "ask.gui.wizard_state":
            "Liest die aktuelle Seite des Modul-Assistenten im Fenster des Frameworks (es ändert sich nichts).",
        "ask.gui.show": "Zeigt das Fenster '{window}' des Frameworks (es ändert sich nichts).",
        "ask.gui.wizard_open": (
            "Öffnet den Modul-Assistenten im Fenster (es wird nichts erstellt: das tut nur dein Klick auf "
            "Fertigstellen)."),
        "ask.gui.wizard_docs": (
            "Öffnet das Deep-Ingest-Fenster mit den Dokumentations-Links des Frameworks für diese Hardware; gecrawlt "
            "wird erst, wenn du es startest."),
        "ask.hf.permissive": "freizügig",
        "ask.hf.restrictive": "eingeschränkt",
        "ask.hf.licence_unknown": "unbekannt: lies sie",
        "ask.hf.licence": "{licence} ({kind})",
        "ask.hf.file_hashed": "{file} ({size}, sha256 vom Hub angegeben)",
        "ask.hf.file_small": "{file} ({size}, eine kleine Datei ohne LFS: über die Größe festgelegt)",
        "ask.hf.disk": "{free} frei auf dem Datenträger des Modellordners, {after} nach dem Download",
        "ask.hf.disk_resumed": (
            "{free} frei auf dem Datenträger des Modellordners, {after} nach dem Download (ein früher geladener Teil "
            "wird fortgesetzt)"),
        "ask.hf.gated": "{kind}; dein im Framework gespeichertes Hugging-Face-Token hat Zugriff",
        "ask.hf.base": "{model}: Lizenz {licence}, Zugangsbedingungen {gating}",
        "ask.hf.pickle": "PyTorch-Pickle-Gewichte: Sie können beim Laden Code ausführen",
        "ask.hf.does": "Lädt {file} ({size}) von {model} aus huggingface.co (Commit {commit}) in den Modellordner.",
        "ask.know.client": "ein KI-Client",
        "ask.know.claims": (
            "Nimmt eine Aussage in Dittos Archiv auf, vorgeschlagen von: {who}; feste Regeln prüfen sie vorher an der "
            "gespeicherten Seite."),
        "ask.know.takes_in": (
            "Liest #{number} von {repository} bei GitHub ({address}), {token}, speichert es als öffentliche Seite in "
            "der Wissensbasis und nimmt eine Aussage daraus in Dittos Archiv auf, vorgeschlagen von: {who}. Der Text "
            "stammt von Fremden; auf GitHub wird nichts geschrieben."),
        "ask.know.takes_fork": (
            "Liest bei GitHub ({address}), {token}, wie sich der Fork {repository} von seinem Original unterscheidet, "
            "speichert es als öffentliche Seite in der Wissensbasis und nimmt eine Aussage daraus in Dittos Archiv "
            "auf, vorgeschlagen von: {who}. Der Text stammt von Fremden; auf GitHub wird nichts geschrieben."),
        "ask.know.model_first": "wird zuerst einmalig geladen (etwa {size} von huggingface.co)",
        "ask.know.model_maybe": "wird einmalig geladen (etwa {size}), falls es noch nicht auf diesem Computer ist",
        "ask.know.model_here": "schon auf diesem Computer; es wird nichts geladen",
        "ask.know.deletes":
            "Löscht einen Eintrag aus Dittos Archiv, vorgeschlagen von: {who}; du kannst es rückgängig machen.",
        "ask.know.replaces": (
            "Ersetzt einen Eintrag in Dittos Archiv durch den korrigierten Wert, was als deine Bestätigung gilt; "
            "vorgeschlagen von: {who}; du kannst es rückgängig machen."),
        "ask.know.corrects": (
            "Korrigiert einen Auszug der Wissensbasis an Ort und Stelle, vorgeschlagen von: {who}. Die falschen "
            "Worte werden ersetzt, der eigene Text der Quelle bleibt bei der Korrektur erhalten, und du kannst es "
            "rückgängig machen."),
        "ask.mojo.does": "Mojo Miracle repariert {code}: {plan}.",
        "ask.opt.not_listed": "nicht verzeichnet",
        "ask.opt.zip": "sein Golden-ZIP daneben",
        "ask.opt.nothing_else": "sonst nichts",
        "ask.opt.size": "{size} (kommt in den Papierkorb: Der Platz bleibt belegt, bis du den Papierkorb leerst)",
        "ask.opt.deletes": (
            "Verschiebt das gebaute Modell {model} ({size}) aus dem Ausgabeordner in den Papierkorb; dort kannst du "
            "es wiederherstellen."),
        "ask.opt.backup": (
            "die aktuelle Wissensbasis wird zuerst als Schnappschuss {snapshot} gesichert; ohne ihn beginnt die "
            "Wiederherstellung nicht (eine leere Wissensbasis braucht keinen)"),
        "ask.opt.room": "Sicherungs-Schnappschuss: {disk}",
        "ask.opt.restores": (
            "Ersetzt die ganze Wissensbasis durch den Schnappschuss {snapshot}; was seither dazukam, wird entfernt "
            "(bleibt im Sicherungs-Schnappschuss erhalten)."),
        "ask.opt.from_trash": (
            "Legt {item} aus dem Papierkorb zurück nach {place} (daneben mit einem neuen Namen, wenn der Platz "
            "belegt ist)."),
        "ask.recipe.what": "{id} von {author}, erstellt am {day}, Modell-Lizenz {licence} (Vertrauen {trust})",
        "ask.recipe.what_standing": (
            "{id} von {author}, erstellt am {day}, Modell-Lizenz {licence} (Vertrauen {trust}, unter einer "
            "Dauerfreigabe installiert)"),
        "ask.recipe.options": "Importance-Matrix {imatrix}, Kontextlänge {context}",
        "ask.recipe.default": "Vorgabe des Targets",
        "ask.recipe.does": "Baut das Community-Rezept {recipe}: {build}",
        "ask.recipe.unchanged":
            "nichts: gebaut, wie das Rezept es festlegt, und das Ergebnis wird mit seiner Referenz verglichen",
        "ask.recipe.dataset": "{name}, sha256 {sha256} (geprüft)",
        "ask.rt.source_here": "der festgelegte Quellcode liegt im Cache",
        "ask.rt.source_fetched": (
            "lädt den festgelegten llama.cpp-Quellcode {tag} (etwa 215 MB) von GitHub, geprüft gegen den "
            "festgelegten Commit"),
        "ask.rt.model_here": "Katalog-Stufe {tier}: {file}, {size}, per sha256 festgelegt; schon geladen",
        "ask.rt.model_fetched":
            "Katalog-Stufe {tier}: {file}, {size}, per sha256 festgelegt; wird von huggingface.co geladen",
        "ask.rt.builds": (
            "Baut den Server von llama.cpp für diesen Computer aus dem festgelegten Commit {source}: {builds} (ein "
            "CPU-Build dauert ein paar Minuten, ein GPU-Build länger)"),
        "ask.rt.one_build": "{backend}-Build",
        "ask.rt.reuses": "Verwendet die Builds, die es für diesen Computer aus dem festgelegten Commit schon gibt",
        "ask.rt.and_model": "{what} und lädt das Katalogmodell {tier} ({size}).",
        "ask.rt.only": "{what}.",
        "ask.rt.image": "Dittos Image {image} ({backend}), Docker-Modus",
        "ask.rt.installed": "{name} ({backend}), {label}, direkt auf dem Computer",
        "ask.rt.trusted": "ein per sha256 festgelegtes Katalogmodell: vertrauenswürdig",
        "ask.rt.untrusted": "kein Katalogmodell: NICHT VERTRAUENSWÜRDIG (selbst konvertiert oder heruntergeladen)",
        "ask.rt.in_sandbox": "in der Docker-Sandbox (ohne Netz, ohne Capabilities, nur lesend)",
        "ask.rt.native": "direkt auf diesem Computer (Dittos eigenes Modell)",
        "ask.rt.measures_sandbox":
            "Misst mit llama-bench, wie schnell {model} auf diesem Computer läuft, in der Docker-Sandbox.",
        "ask.rt.measures_native": "Misst mit llama-bench, wie schnell {model} direkt auf diesem Computer läuft.",
        "ask.rt.board_runtime": "llama.cpp für {system} ({libc}), Build {build}: {state}",
        "ask.rt.built": "schon gebaut",
        "ask.rt.built_first": "wird zuerst im Build-Container {image} gebaut (Docker, ohne Netz während des Builds)",
        "ask.rt.built_fetched": (
            "wird zuerst im Build-Container {image} gebaut (Docker, ohne Netz während des Builds); lädt den "
            "festgelegten Quellcode (etwa 215 MB)"),
        "ask.rt.install_systemd":
            "root-eigen nach {folder}, dazu die systemd-Unit, mit sudo -n (von dir bestätigt am {when})",
        "ask.rt.install_user":
            "als das Gerätekonto in dessen Datenordner llm-framework mit dem Startskript (nur 127.0.0.1)",
        "ask.rt.as_engine": "llmcf-engine, das eigene Konto der Engines (deine Wahl in den Deploy-Einstellungen)",
        "ask.rt.as_account": "das Gerätekonto",
        "ask.rt.groups": (
            "das Gerätekonto tritt den Gruppen des Boards für GPU und NPU bei (deine Antwort in den "
            "Deploy-Einstellungen)"),
        "ask.rt.kv_systemd": "{choice} (die systemd-Unit startet den Server damit)",
        "ask.rt.kv_command": "{choice} (steht im Startbefehl)",
        "ask.rt.deploys": "Installiert die selbst gebaute llama.cpp-Laufzeit auf dem Gerät {device}.",
        "ask.rt.deploys_build":
            "Baut die llama.cpp-Laufzeit zuerst auf diesem Computer und installiert sie dann auf dem Gerät {device}.",
        "ask.rt.bench_as_engine": (
            "die Prüfungen der ausgelieferten Laufzeit und ein kurzer Lauf von llama-bench, als das eigene Konto der "
            "Engines llmcf-engine, nie als root"),
        "ask.rt.bench_as_account": (
            "die Prüfungen der ausgelieferten Laufzeit und ein kurzer Lauf von llama-bench, als das Gerätekonto, nie "
            "als root"),
        "ask.rt.disk": "etwa {needed} nötig (Schätzung), {free} frei",
        "ask.rt.origin": "selbst gebaut aus dem festgelegten Commit; nie ein fertiges Archiv",
        "ask.rt.start_model": "Stufe {tier}: {file} ({why})",
        "ask.rt.server": "nur auf 127.0.0.1, mit einem neuen Schlüssel bei jedem Start (den eine KI nie sieht)",
        "ask.rt.starts": "Startet Dittos lokalen Modell-Server auf diesem Computer mit dem Modell {tier}.",
        "ask.rt.model_hash": "{model}, sha256 {sha256}",
        "ask.rt.program": "llama-bench aus dem selbst gebauten Build {build} ({backend})",
        "ask.rt.not_the_board": (
            "gemessen wird dieser Computer in der Sandbox, nicht das Board: Die echten Werte eines Modells für ein "
            "Board kommen vom Board (ausliefern, dann run_device_benchmark)"),
        "ask.rt.key": "{type} {fingerprint}, der Schlüssel, dem du vertraut hast; gerade vom Gerät gelesen",
        "ask.rt.probe_as":
            "die nur lesende Hardware-Probe des Frameworks läuft als das Gerätekonto; installiert wird nichts",
        "ask.rt.probes": (
            "Führt die Hardware-Probe über SSH auf dem Gerät {device} aus und speichert das Ergebnis unter seiner "
            "Geräte-ID."),
        "ask.rt.checks": (
            "die Programme des neuen Builds werden auf dem Gerät geprüft, bevor er aktiv wird; ein Build, der "
            "durchfällt, wird entfernt, und der vorherige bleibt aktiv"),
        "ask.rt.board_model": "{file} auf dem Gerät (aus seinen Deploy-Einstellungen)",
        "ask.rt.board_path": "{path} auf dem Gerät",
        "ask.rt.consent": (
            "ist diese Datei kein Katalogmodell (auf dem Gerät per sha256 geprüft), ist sie nicht vertrauenswürdig: "
            "Mit deiner Zustimmung lädt llama-bench sie direkt auf dem Gerät, nicht in einer Sandbox, und deine "
            "Einwilligung wird zuerst ins Audit-Protokoll geschrieben"),
        "ask.rt.benches": (
            "Führt auf dem Gerät {device} die Prüfungen der Laufzeit und einen kurzen Benchmark mit dem Modell "
            "{file} aus."),
        "ask.cpu.used": "Verwendete CPU-Funktionen: {names}",
        "ask.cpu.base": "Verwendete CPU-Funktionen: keine über die Grundstufe hinaus",
        "ask.cpu.unusable": "Der Rechner hat {feature}, der Build kann es nicht nutzen: {why}",
        "ask.kv.chosen": "{kind} (deine Wahl in den Deploy-Einstellungen)",
        "ask.kv.little": "{kind} (automatisch: neben dem Modell bleibt auf diesem Board wenig Speicher ({free} GiB))",
        "ask.kv.enough": "{kind} (automatisch: genug Speicher auf diesem Board)",
        "ask.kv.unknown": "{kind} (automatisch: der Speicher des Boards ist noch nicht bekannt)",
        "ask.kv.measured": "{kind} (automatisch aus der Messung auf dem Board (neben dem Modell bleiben {free} GiB))",
        "ask.rt.chosen": "gewählt",
        "ask.rt.chosen_earlier": "früher gewählt ('{option}' kehrt zur Empfehlung zurück)",
        "ask.set.change": "{old} -> {new}",
        "ask.set.tightens": "{old} -> {new} (schränkt ein, was eine KI darf)",
        "ask.set.does": (
            "Ändert {count} Einstellungen des Frameworks ({names}) für jede KI und für deine eigenen Builds und "
            "speichert sie in deiner config.yml."),
        "ask.set.does_one": (
            "Ändert {count} Einstellung des Frameworks ({names}) für jede KI und für deine eigenen Builds und "
            "speichert sie in deiner config.yml."),
        "ask.mod.soft":
            "WARNUNG: Das Modul überschreitet eine weiche Grenze (siehe unten); mit deiner Zustimmung gilt sie nicht.",
        "ask.image.official": "Docker Official Image",
        "ask.image.other":
            "andere Registry: {registry}; fertiges Image seines Herausgebers, vom Framework nicht geprüft",
        "ask.mod.platforms_unknown": "unbekannt ({why})",
        "ask.mod.not_looked_up": "nicht nachgesehen",
        "ask.mod.match": "eine passt zu diesem Computer",
        "ask.mod.no_match": "keine passt zu diesem Computer (der Build bräuchte Emulation, falls er überhaupt geht)",
        "ask.mod.match_unknown": "ob eine zu diesem Computer passt, ist unbekannt",
        "ask.mod.platforms": "{names}; dieser Computer: {host}; {match}",
        "ask.mod.resolved": "{digest} (gerade aus dem Tag {tag} aufgelöst)",
        "ask.mod.probe": "geplant aus der Probe {id} ({label})",
        "ask.mod.no_probe": "keine Probe angegeben: Die Laufzeit des Geräts wird geplant, wenn das Board geprobt wird",
        "ask.mod.does": (
            "Erstellt das Target-Modul '{name}' (Ordner targets/{folder}) nach der Beschreibung einer KI: nicht auf "
            "echter Hardware getestet, Support-Stufe community, als ai-generated gekennzeichnet. Sein Build-Image "
            "baut auf {image} auf und wird mit Netzzugriff auf diesem Computer gebaut, wenn das Target zum ersten "
            "Mal gebaut wird."),
        "ask.mod.image_build": "läuft mit Netzzugriff auf diesem Computer, außerhalb der Build-Sandbox",
        "ask.mod.untested": (
            "Vielleicht hat hier noch niemand dieses Modul auf dem Board ausgeführt; seine Builds warnen, dass es "
            "ungetestet und von einer KI erstellt ist."),
        "ask.tune.does": (
            "Misst {count} Quantisierungstypen des Modells für {where} in einem Docker-Build auf diesem Computer "
            "(behalten wird kein Modell, nur ein Bericht): {build}"),
        "ask.numbered.tuning": "Tuning {number}",
        "ask.numbered.address": "Startadresse {number}",
        "ask.numbered.base": "Basis-Image ({file})",
        "ask.numbered.rules": "Regeln: {file}",
        "ask.pr.token": "deinem GitHub-Token für Pull Requests",
        "ask.pr.default_branch": "den Standard-Branch des Repositorys",
        "ask.up.token": "mit deinem GitHub-Token",
        "ask.up.no_token": "ohne Token (mit den niedrigeren Grenzen von GitHub)",
        "ask.up.search": "durchsucht Issues und Pull Requests",
        "ask.up.issue": "liest Issue oder Pull Request #{number}",
        "ask.up.pull": "liest die geänderten Dateien und den Diff von Pull Request #{number}",
        "ask.up.rules": "liest die Regeln für Beiträge",
        "ask.up.fork": "liest die Unterschiede zum Original mit den Änderungen",
        "ask.up.does": (
            "Fragt GitHub ({address}), {token}: {what} von {repositories}. Zurück kommen nur Texte von Fremden; "
            "nichts wird gespeichert und nichts geschrieben."),
        "ask.up.asked": "GitHub, {token}",
        "ask.pr.no_rules":
            "{repository} hat keine der üblichen Regel-Dateien ({files}); vielleicht sagt seine README mehr.",
        "ask.pr.fork": (
            "Bittet GitHub, mit {token}, deinen Fork von {repository} anzulegen (nur dessen Standard-Branch), oder "
            "nennt den Fork, den es schon gibt. Vorgeschlagen wird noch nichts."),
        "ask.pr.push": (
            "Schreibt {count} geänderte Dateien als einen Commit auf den neuen Branch {branch} deines Forks von "
            "{repository}, auf dem Upstream-Commit {commit}, mit {token}. Der Branch ist öffentlich; dem Projekt "
            "wird noch nichts vorgeschlagen."),
        "ask.pr.open": (
            "Öffnet in {repository} einen öffentlichen Pull Request von deinem Branch {branch}, in deinem Namen, mit "
            "{token}; die Maintainer des Projekts sehen ihn sofort. Höchstens ein offener Pull Request von dir je "
            "Repository."),
        "ask.plan.not_estimated": "nicht geschätzt",
        "ask.plan.commit_asked": "Commit {commit}, wie angefragt",
        "ask.plan.commit_now": "Commit {commit}, der jetzige Stand des Standard-Branch",
        "ask.plan.commit_unknown": "Standard-Branch, Commit unbekannt",
        "ask.plan.about": "etwa {size}",
        "ask.plan.amount_unknown": "eine unbekannte Menge",
        "ask.plan.disk": "Speicherplatz: {disk}.",
        "ask.plan.stop": "{text}.",
        "ask.plan.conversion": "Konvertierung auf diesem Computer",
        "ask.plan.conversion_fact": "Konvertierung auf diesem Computer",
        "ask.plan.the_board": "dem Board",
        "ask.plan.on": "Auf {board}",
        "ask.plan.running": "Betrieb auf {board}",
        "ask.plan.memory": "Auf {board}: {memory}.",
        "ask.plan.build":
            "startet einen Docker-Build für {what} ({format}, Optimierung {level}), der lange dauern kann",
        "ask.plan.downloads": "Lädt {size} von huggingface.co ({commit}) und {build}.",
        "ask.plan.uses": "Verwendet das lokale Modell {model} und {build}.",
        "ask.plan.what": "{model} für {target}, {format}, Optimierung {level}",
        "ask.plan.files": "{count} Dateien, etwa {size}",
        "ask.plan.files_staged": "{count} Dateien, etwa {size} ({staged} für diesen Commit schon bereitgelegt)",
        "ask.plan.sizes_unknown": "einige Größen unbekannt",
        "ask.plan.pickle": (
            "nur Pickle-Dateien (.bin/.pt): Beim Laden kann im Build-Container Code laufen; die Build-Sandbox hält "
            "ihn dort fest"),
        "ask.plan.no_weights": "keine Dateien mit Gewichten gefunden",
        "ask.plan.licence_permissive": "freizügig",
        "ask.plan.licence_restrictive": "eingeschränkt",
        "ask.plan.licence_unknown": "unbekannt",
        "ask.plan.not_gated": "ohne Zugangsbedingungen",
        "ask.plan.gated": "mit Zugangsbedingungen (Freigabe auf huggingface.co: {kind})",
        "ask.plan.token": "dein im Framework gespeichertes Hugging-Face-Token hat Zugriff",
        "ask.plan.parameters": "etwa {count} Milliarden (laut Hub)",
        "ask.plan.local": "{model}, {size}",
        "ask.plan.mounts": "{names} (nur lesend)",
        "ask.plan.support": "{trust}, Support-Stufe {level}",
        "ask.plan.unchecked": "nicht geprüft: {what}",
        "ask.plan.sandbox": (
            "die Konvertierung läuft ohne Netz, Capabilities und root, ihre Stufen-Module unter einem eigenen "
            "Benutzer (build_sandbox)"),
        "ask.plan.no_sandbox":
            "build_sandbox ist aus: Die Stufen-Module laufen als der Benutzer des Stufen-Runners selbst (Altmodus)",
        "ask.plan.imported": (
            "aus einer Datei importiert, die nicht im signierten Community-Index steht; niemand hat ihre Skripte "
            "geprüft"),
        "ask.plan.image_build": (
            "zuerst wird ein Docker-Image für das Target gebaut, wenn es noch keines gibt; dieser Image-Build läuft "
            "mit Netzzugriff auf diesem Computer, außerhalb der Build-Sandbox (Größe unbekannt, nur beim ersten "
            "Build)"),
        "ask.plan.image_offline": (
            "Offline-Modus: Es wird kein Image geladen oder gebaut; verwendet wird nur ein Image dieses Targets, das "
            "früher auf diesem Computer mit denselben Einstellungen gebaut wurde, und ohne eines hält der Build an"),
        "ask.image.hub":
            "andere Registry: docker.io (kein offizielles Image); fertiges Image seines Herausgebers, nicht geprüft",
        "ask.plan.hub_silent": (
            "Größe unbekannt: Hugging Face war nicht zu erreichen; der Speicherplatz für den Download ist nicht "
            "geprüft"),
        "ask.mem.fits": "passt: etwa {need} MB von {ram} MB nötig ({source}; Schätzung)",
        "ask.mem.tight": "knapp: etwa {need} MB von {ram} MB nötig ({source}; Schätzung)",
        "ask.mem.does_not_fit":
            "passt nicht (nur mit Swap, wenn überhaupt): etwa {need} MB von {ram} MB nötig ({source}; Schätzung)",
        "ask.mem.unknown": "Speicherschätzung unbekannt ({why})",
        "ask.mem.probe": "laut Probe des Boards",
        "ask.label.also_moved": "Kommt mit",
        "ask.label.archive_entry": "Archiv-Eintrag",
        "ask.label.asked": "Gefragt wird",
        "ask.label.assistant_named": "Genannter Assistent",
        "ask.label.author": "Autor",
        "ask.label.back_to": "Zurück nach",
        "ask.label.backup": "Sicherung",
        "ask.label.base_image": "Basis-Image",
        "ask.label.base_model": "Basismodell",
        "ask.label.board": "Board",
        "ask.label.build": "Build",
        "ask.label.build_dependency": "Build-Abhängigkeit",
        "ask.label.build_request": "Build-Anfrage",
        "ask.label.built_model": "Gebautes Modell",
        "ask.label.bundle": "Bundle",
        "ask.label.cpu_features": "CPU-Funktionen",
        "ask.label.calibration": "Kalibrierung",
        "ask.label.calibration_dataset": "Kalibrierungsdatensatz",
        "ask.label.can_be_undone": "Umkehrbar",
        "ask.label.cause": "Ursache",
        "ask.label.change": "Änderung",
        "ask.label.changed_from_the_recipe": "Anders als im Rezept",
        "ask.label.checks": "Prüfungen",
        "ask.label.code_and_configuration": "Code und Konfiguration",
        "ask.label.commit": "Commit",
        "ask.label.commit_message": "Commit-Nachricht",
        "ask.label.corrected_sentence": "Korrigierter Satz",
        "ask.label.corrected_to": "Korrigiert zu",
        "ask.label.corrected_value": "Korrigierter Wert",
        "ask.label.deletes": "Löscht",
        "ask.label.deploy_as": "Ausliefern als",
        "ask.label.description": "Beschreibung",
        "ask.label.device": "Gerät",
        "ask.label.device_profile": "Geräteprofil",
        "ask.label.diff": "Diff",
        "ask.label.digest": "Digest",
        "ask.label.disk": "Speicherplatz",
        "ask.label.docker_images": "Docker-Images",
        "ask.label.rkllm_runtime": "RKLLM-Laufzeit",
        "ask.label.documentation": "Dokumentation",
        "ask.label.download": "Download",
        "ask.label.embedding_model": "Embedding-Modell",
        "ask.label.excerpt": "Auszug",
        "ask.label.file": "Datei",
        "ask.label.files": "Dateien",
        "ask.label.fix_or_manual_step": "Lösung oder Schritt von Hand",
        "ask.label.branch": "Branch",
        "ask.label.from_branch": "Vom Branch",
        "ask.label.gating": "Zugangsbedingungen",
        "ask.label.ground": "Begründung",
        "ask.label.groups": "Gruppen",
        "ask.label.guessed_by_the_ai": "Von der KI geraten",
        "ask.label.hardware": "Hardware",
        "ask.label.host_key": "Host-Schlüssel",
        "ask.label.hugging_face": "Hugging Face",
        "ask.label.identical_build": "Gleicher Build",
        "ask.label.image_build": "Image-Build",
        "ask.label.install": "Installation",
        "ask.label.install_as": "Installieren als",
        "ask.label.installs_to": "Zielordner",
        "ask.label.into": "Nach",
        "ask.label.item": "Eintrag",
        "ask.label.items": "Einträge",
        "ask.label.kv_cache": "KV-Cache",
        "ask.label.knowledge_base": "Wissensbasis",
        "ask.label.languages_kept": "Behaltene Sprachen",
        "ask.label.large_model": "Großes Modell",
        "ask.label.licence": "Lizenz",
        "ask.label.licence_name_and_link": "Name und Link der Lizenz",
        "ask.label.licence_texts": "Lizenztexte",
        "ask.label.licences": "Lizenzen",
        "ask.label.local_model": "Lokales Modell",
        "ask.label.login": "Anmeldung",
        "ask.label.memory_estimate": "Speicherschätzung",
        "ask.label.model": "Modell",
        "ask.label.model_file_sha256": "sha256 der Modelldatei",
        "ask.label.model_licence": "Modell-Lizenz",
        "ask.label.model_path": "Pfad des Modells",
        "ask.label.model_sizes_for_this_board": "Modellgrößen für dieses Board",
        "ask.label.mounted_into_the_build": "In den Build eingebunden",
        "ask.label.moved_to_the_trash": "In den Papierkorb verschoben",
        "ask.label.new_branch_of_the_fork": "Neuer Branch des Forks",
        "ask.label.note": "Hinweis",
        "ask.label.on_the_board": "Auf dem Board",
        "ask.label.on_the_device": "Auf dem Gerät",
        "ask.label.optimization_level": "Optimierungsstufe",
        "ask.label.origin": "Herkunft",
        "ask.label.output_format": "Ausgabeformat",
        "ask.label.pdf_files": "PDF-Dateien",
        "ask.label.pack": "Pack",
        "ask.label.package": "Paket",
        "ask.label.pages": "Seiten",
        "ask.label.parameters": "Parameter",
        "ask.label.places_in_the_excerpt": "Stellen im Auszug",
        "ask.label.plan": "Plan",
        "ask.label.platforms": "Plattformen",
        "ask.label.pre_flight_check": "Pre-Flight-Prüfung",
        "ask.label.privacy_scrub": "Datenschutz-Bereinigung",
        "ask.label.problem": "Problem",
        "ask.label.program": "Programm",
        "ask.label.project_rules": "Regeln des Projekts",
        "ask.label.project_s_stance": "Haltung des Projekts",
        "ask.label.proposal": "Vorschlag",
        "ask.label.question": "Frage",
        "ask.label.quote": "Zitat",
        "ask.label.recipe": "Rezept",
        "ask.label.recipe_options": "Optionen des Rezepts",
        "ask.label.recipe_reference": "Referenz des Rezepts",
        "ask.label.registry": "Registry",
        "ask.label.repositories": "Repositorys",
        "ask.label.repository": "Repository",
        "ask.label.runtime": "Laufzeit",
        "ask.label.runtime_block": "Laufzeit-Block",
        "ask.label.sandbox": "Sandbox",
        "ask.label.sentence": "Satz",
        "ask.label.server": "Server",
        "ask.label.server_runs_as": "Server läuft als",
        "ask.label.signed_with": "Signiert mit",
        "ask.label.size": "Größe",
        "ask.label.snapshot": "Schnappschuss",
        "ask.label.soft_limit": "Weiche Grenze",
        "ask.label.source": "Quelle",
        "ask.label.sources": "Quellen",
        "ask.label.strategy": "Vorgehen",
        "ask.label.target": "Target",
        "ask.label.target_files": "Dateien des Targets",
        "ask.label.text": "Text",
        "ask.label.the_excerpt_afterwards": "Der Auszug danach",
        "ask.label.the_source_says": "In der Quelle steht",
        "ask.label.title": "Titel",
        "ask.label.topic": "Thema",
        "ask.label.trust": "Vertrauen",
        "ask.label.undo": "Rückgängig",
        "ask.label.untested": "Ungetestet",
        "ask.label.upstream_commit": "Upstream-Commit",
        "ask.label.value": "Wert",
        "ask.label.vendor_software": "Software des Herstellers",
        "ask.label.warning": "Warnung",
        "ask.label.weights": "Gewichte",
        "ask.label.what_comes_back": "Was zurückkommt",
        "ask.label.what_goes": "Was wegkommt",
        "ask.label.where": "Wo",
        "ask.label.why_it_matters": "Warum das zählt",
        "ask.label.why_this_image": "Warum dieses Image",
        "ask.label.your_consent": "Deine Einwilligung",
        "ask.source.index": "Text aus dem Pack-Index, nicht geprüft",
        "ask.source.pack": "aus den Dateien des Packs, nicht geprüft",
        "ask.source.address": "Adresse vom KI-Client",
        "ask.source.recipe": "aus dem Rezept-Pack",
        "ask.source.ai": "von der KI geschrieben",
        "ask.source.question": "Frage vom KI-Client",
        "ask.source.client": "vom KI-Client geschrieben",
        "ask.source.hub": "Repository-Text von huggingface.co",
        "ask.source.target": "aus den Dateien des Targets",
        "ask.source.manifest": "aus dem Build-Manifest, nicht geprüft",
        "ask.source.repository": "Repository-Text, nicht geprüft",
        "ask.source.knowledge": "Wissensbasis",
        "ask.source.archive": "Dittos Archiv",
        "ask.source.network": "eine Antwort von huggingface.co oder aus dem Netz",
        "ask.source.ditto_value": "Dittos Wert",
        "ask.source.app_value": "Wert der KI-App",
        "ask.source.ai_client": "Der KI-Client",
        "ask.wrote": "die KI schrieb {name}",
        "ask.tool.get_build_status": "Build-Status",
        "ask.tool.cancel_build": "Build abbrechen",
        "ask.does.cancel_build":
            "Stoppt eine Build-Anfrage, die ein anderer Client gestartet hat (ihr Container wird gestoppt).",
        "ask.tool.get_job_status": "Job-Status",
        "ask.tool.cancel_job": "Job abbrechen",
        "ask.does.cancel_job": "Stoppt eine lange Aufgabe (einen Job), die ein anderer Client gestartet hat.",
        "ask.tool.resolve_healing": "Über einen Lösungsvorschlag entscheiden",
        "ask.tool.get_status": "Status des Frameworks",
        "ask.tool.start_build": "Build starten",
        "ask.does.start_build": (
            "Konvertiert und quantisiert ein Modell in einem Docker-Build auf diesem Computer; vielleicht wird das "
            "Modell zuerst geladen, und es kann lange dauern."),
        "ask.tool.check_build_request": "Build-Anfrage prüfen",
        "ask.tool.list_build_requests": "Build-Anfragen auflisten",
        "ask.tool.read_build_log": "Build-Log lesen",
        "ask.tool.list_artifacts": "Gebaute Modelle auflisten",
        "ask.tool.get_artifact_details": "Einzelheiten eines gebauten Modells",
        "ask.tool.bundle_plan": "Board-Bundle planen",
        "ask.tool.harness_report": "Berichte der Harness-Läufe lesen",
        "ask.tool.propose_bundle_block": "Bundle-Baustein aus einem Modell vorschlagen",
        "ask.tool.bundle_deploy": "Board-Bundle ausliefern",
        "ask.tool.list_packs": "Community-Packs auflisten",
        "ask.tool.add_pack_from_index": "Community-Pack hinzufügen",
        "ask.tool.export_pack": "Community-Pack in eine Datei exportieren",
        "ask.tool.remove_pack": "Um das Deinstallieren eines Community-Packs bitten",
        "ask.does.remove_pack": "Verschiebt ein installiertes Community-Pack in den Papierkorb.",
        "ask.tool.crawl_docs_site": "Deep Ingest: Dokumentationsseiten crawlen",
        "ask.tool.list_devices": "Vertraute Geräte auflisten",
        "ask.tool.create_deploy_package": "Deployment-Paket erstellen",
        "ask.tool.deploy_to_device": "Auf ein Gerät ausliefern",
        "ask.tool.index_framework_docs": "Eigene Dokumentation des Frameworks indexieren",
        "ask.does.index_framework_docs":
            "Nimmt die eigenen Dokumente des Frameworks in die Wissensbasis auf (zuerst entsteht ein Schnappschuss).",
        "ask.tool.gui": "Das Fenster des Frameworks (GUI)",
        "ask.does.gui": (
            "Liest das Fenster des Frameworks oder füllt es aus (markiert und umkehrbar; nichts wird gestartet oder "
            "gespeichert)."),
        "ask.tool.propose_healing_fix": "Lösung für einen gescheiterten Build vorschlagen",
        "ask.does.propose_healing_fix": (
            "Speichert einen Lösungsvorschlag für einen gescheiterten Build; du siehst ihn als Schritt von Hand, den "
            "ein KI-Client geschrieben hat, und das Framework führt ihn nie aus."),
        "ask.tool.search_hf_models": "Modelle auf Hugging Face suchen",
        "ask.tool.get_hf_model_info": "Einzelheiten eines Hugging-Face-Modells",
        "ask.tool.download_hf_file": "Datei von Hugging Face laden",
        "ask.tool.list_local_files": "Lokale Modell- und Datensatz-Dateien auflisten",
        "ask.tool.search_knowledge": "Wissensbasis durchsuchen",
        "ask.tool.list_knowledge_sources": "Wissensquellen auflisten",
        "ask.tool.propose_archive_claim": "Archiv-Aussage vorschlagen",
        "ask.tool.propose_knowledge_correction": "Korrektur vorschlagen",
        "ask.does.propose_knowledge_correction":
            "Korrigiert einen Auszug der Wissensbasis oder einen Eintrag in Dittos Archiv.",
        "ask.tool.read_knowledge_source": "Wissensquelle lesen",
        "ask.tool.read_framework_log": "Log des Frameworks lesen",
        "ask.tool.run_mojo_oracle": "Installation prüfen (Mojo Oracle)",
        "ask.tool.run_mojo_miracle": "Ein Problem reparieren (Mojo Miracle)",
        "ask.does.run_mojo_miracle":
            "Repariert ein Problem, das Mojo Oracle gefunden hat (nur eine harmlose Reparatur; nichts wird gelöscht).",
        "ask.tool.run_doctor": "Installation prüfen",
        "ask.tool.delete_artifact": "Gebautes Modell löschen",
        "ask.does.delete_artifact": "Verschiebt ein gebautes Modell aus dem Ausgabeordner in den Papierkorb.",
        "ask.tool.restore_knowledge_snapshot": "Schnappschuss der Wissensbasis wiederherstellen",
        "ask.does.restore_knowledge_snapshot":
            "Ersetzt die Wissensbasis durch einen früheren Schnappschuss (zuerst entsteht eine Sicherung).",
        "ask.tool.list_trash": "Papierkorb auflisten",
        "ask.tool.restore_from_trash": "Aus dem Papierkorb wiederherstellen",
        "ask.does.restore_from_trash": "Legt einen Eintrag aus dem Papierkorb an seinen alten Platz zurück.",
        "ask.tool.start_recipe_build": "Community-Rezept bauen",
        "ask.does.start_recipe_build": (
            "Konvertiert und quantisiert das Modell eines Community-Rezepts in einem Docker-Build auf diesem "
            "Computer; zuerst wird das Modell geladen, und es kann lange dauern."),
        "ask.tool.build_local_runtime": "Lokale Laufzeit bauen",
        "ask.tool.start_local_runtime": "Lokale Laufzeit starten",
        "ask.tool.stop_local_runtime": "Lokale Laufzeit stoppen",
        "ask.does.stop_local_runtime": "Stoppt Dittos lokalen Modell-Server auf diesem Computer.",
        "ask.tool.run_benchmark": "Modell messen (Benchmark)",
        "ask.tool.probe_remote_device": "Board proben",
        "ask.tool.deploy_device_runtime": "Laufzeit auf ein Board ausliefern",
        "ask.tool.run_device_benchmark": "Benchmark auf einem Board",
        "ask.tool.get_settings": "Einstellungen lesen",
        "ask.tool.update_settings": "Einstellungen ändern",
        "ask.tool.report_cannot_do": "Melden, dass eine Aufgabe nicht geht",
        "ask.tool.list_targets": "Targets auflisten",
        "ask.tool.get_target_capabilities": "Fähigkeiten eines Targets",
        "ask.tool.get_hardware_probe": "Hardware-Proben",
        "ask.tool.probe_local_hardware": "Diesen Computer proben",
        "ask.tool.create_target_module": "Target-Modul erstellen",
        "ask.tool.start_tuning": "Beste Quantisierung messen (Auto-Tuning)",
        "ask.does.start_tuning": (
            "Konvertiert ein Modell und misst mehrere Quantisierungstypen in einem Docker-Build auf diesem Computer; "
            "vielleicht wird das Modell zuerst geladen, und es kann lange dauern."),
        "ask.tool.get_tuning_report": "Berichte des Auto-Tunings lesen",
        "ask.tool.search_upstream": "Issues und Pull Requests der Projekte lesen, die das Framework nutzt",
        "ask.tool.upstream_pull_request": "Pull Request an ein Projekt vorschlagen, das das Framework nutzt",
        "ask.tool.web_search": "Im Web suchen (Adressen, Titel, kurze Texte)",
        "ask.probe_here": (
            "Führt die Hardware-Probe höchstens {seconds} Sekunden lang auf diesem Computer aus: Sie liest "
            "Systeminformationen, startet Werkzeuge wie nvidia-smi oder vulkaninfo und speichert das Ergebnis als "
            "Probe 'local' (ohne Hostnamen)."),
        "ask.tier.read": "Liest Angaben im Framework: {title}.",
        "ask.tier.local_write": "Ändert etwas auf diesem Computer: {title}.",
        "ask.tier.external": "Erreicht ein anderes Gerät, installiert fremden Code oder löscht Daten: {title}.",
        "ask.frame.by": "Angefragt von: {who}.",
        "ask.frame.checked": "Vom Framework geprüft:",
        "ask.frame.source": "{label} ({source}, nicht geprüft)",
        "ask.frame.situation": "Lage:",
        "ask.frame.needs_you": "Braucht dich (Sicherheit / Recht):",
        "ask.frame.trash": "Käme in den Papierkorb (dort wiederherstellbar):",
        "ask.frame.deleted": "Würde gelöscht:",
        "ask.frame.item": "{name}, {size} Bytes: {what}",
        "ask.frame.item_kind": "{kind}, {size} Bytes",
        "ask.frame.that_is": " (das ist: {name})",
        "ask.frame.repaired": " (repariert; die KI schrieb {text})",
        "ask.frame.renamed": "  (Name des Werkzeugs repariert; die KI schrieb {text})",
        "ask.frame.wants": "{who} möchte im LLM Cross-Compiler Framework '{title}' ausführen, mit:",
        "ask.frame.no_arguments": "  (keine Argumente)",
        "ask.frame.caller": "Aufrufer: {who}",
        "ask.frame.shared": "Aufrufer: {who} (sie teilen sich dieselben Berechtigungen)",
        "ask.frame.client": "Client: {name} (eigene Angabe)",
        "ask.frame.unnamed": "Client ohne Namen",
        "ask.frame.stop_asking": (
            "Dieser KI-Client bittet das Framework, dich vor Aufrufen von '{title}' wie dem gerade in ihm "
            "bestätigten nicht mehr zu fragen."),
        "ask.frame.not_again": "Nicht mehr fragen bei:",
        "ask.frame.how_long": "Wie lange: {durations}",
        "ask.caller.all_stdio": "alle lokalen stdio-Clients",
        "ask.caller.cli": "du, auf der Kommandozeile",
        "ask.caller.gui": "du, im Fenster",
        "ask.caller.token": "das MCP-Token '{name}'",
        "ask.caller.unnamed": "ein Aufrufer ohne Namen",
        "ask.actor.stdio": "Ein lokaler stdio-Client",
        "ask.actor.token": "Der Client mit dem MCP-Token '{name}'",
        "ask.by.ditto": "Ditto, der Assistent des Frameworks in diesem Programm",
        "ask.by.client": "{who}, mit den Berechtigungen von: {caller}",
        "ask.by.nameless": "ein KI-Client, der sich nicht genannt hat",
        "ask.by.reported": "{name} (eigene Angabe)",
        "ask.by.reported_over": "{name} (eigene Angabe) über {transport}",
    },
}
