#!/usr/bin/env python3
"""
Single sentences of the core in more than one area: the web search and its engine (Core/web_search.py,
Core/searxng_*.py), the doorbell, the settings' own rules, private pages, packages (Core/deployment_manager.py), jobs,
benchmarks (runtime/bench.py, Core/dataset_manager.py), the runtime layer's tools, an image's digest and the update.
"""

TEXTS = {
    "en": {
        "core.web.no_key": "no key is saved for it (Secrets window: {name})",
        "core.web.json_off": (
            "this SearXNG instance does not allow the format json: its settings.yml needs 'search: formats' with "
            "html and json (most public instances do not allow it)"),
        "core.web.off": "The web search is off: no way is turned on (setting web_search_ways).",
        "core.web.empty": "There is nothing to search for: the query is empty.",
        "core.web.long": "The query is longer than {max} characters; shorten it to the question itself.",
        "core.web.private": (
            "The query holds a path of this computer or a secret and is not sent anywhere; ask the question without "
            "it."),
        "core.web.nothing_left": (
            "Nothing is left of the query once what must not leave this computer is taken out; ask the question in "
            "other words."),
        "core.web.request_failed": "the request failed ({error})",
        "core.web.key_refused": "the provider refused the key (check it in the Secrets window)",
        "core.web.allowance": "the provider's allowance is used up or the account needs payment",
        "core.web.rate": "the provider's rate limit is reached; try again later",
        "core.web.http": "the service answered with HTTP {status}",
        "core.web.no_provider": "no provider is listed (setting web_search_apis)",
        "core.web.unexpected": "unexpected error ({error})",
        "core.web.no_answer": "no answer within {seconds} seconds",
        "core.web.searxng_scheme": "the SearXNG address must start with http:// or https:// (setting web_search_url)",
        "core.web.searxng_json":
            "the instance did not answer with json (its settings.yml needs 'search: formats' with json)",
        "core.web.at": "{where}: {why}",
        "core.web.not_json": "{name}: the answer was not json",
        "core.web.offline_api": "offline mode reaches no search API",
        "core.web.offline": "offline mode reaches no search page",
        "core.web.robots": "the search page's robots.txt does not allow it; nothing was asked",
        "core.web.page": "the search page: {why}",
        "core.web.key_in_service": "the key is kept in the store service",
        "core.web.service_failed": "the request through the store service failed ({why})",
        "core.web.unknown": "{what} {names} is not known; one of {known}, or off.",
        "core.web.address": "The SearXNG address starts with http:// or https://, e.g. http://127.0.0.1:8888.",
        "core.web.zone": "The Bright Data zone is one word (the name of the zone in your account).",
        "core.web.engine_way": "The search engine way is own or container, not '{way}'.",
        "core.set.cannot": "{name} cannot be '{value}'.",
        "core.web.the_way": "The way",
        "core.web.the_provider": "The provider",
        "core.engine.step_failed": "{what} did not work.",
        "core.engine.step_failed_with": "{what} did not work: {why}",
        "core.engine.step_venv": "making the Python environment",
        "core.engine.step_helpers": "installing SearXNG's helpers",
        "core.engine.step_install": "installing SearXNG",
        "core.engine.kept": "{why} The earlier stand is kept and still works.",
        "core.engine.needs": "{program} is not installed, and {what} needs it.",
        "core.engine.too_long": "{what} took too long and was stopped.",
        "core.engine.no_answer":
            "The search engine did not answer within {seconds} seconds; see server.log in its folder.",
        "core.engine.python": "SearXNG needs Python {major}.{minor} or newer.",
        "core.engine.nothing": "SearXNG is not installed in its own folder, so there is nothing to update.",
        "core.engine.fetch_http": "Fetching SearXNG did not work (HTTP {status}).",
        "core.engine.fetch": "Fetching SearXNG did not work ({error}).",
        "core.engine.damaged": "The download of SearXNG is damaged; nothing was installed.",
        "core.engine.unpack": "SearXNG could not be unpacked ({error}).",
        "core.engine.folder": "The folder for the search engine could not be prepared ({error}).",
        "core.engine.record": "The install could not be recorded ({error}).",
        "core.engine.not_yet": "SearXNG is not installed in its folder yet.",
        "core.engine.no_venv": "The new stand of SearXNG has no Python environment.",
        "core.engine.log": "The log of the search engine could not be opened ({error}).",
        "core.engine.start": "The search engine could not be started ({error}).",
        "core.engine.stopped": "The search engine stopped right after it started; see server.log in its folder.",
        "core.engine.pinned": "The files fetched are not the pinned stand of SearXNG; nothing was installed.",
        "core.engine.large": "The download of SearXNG is larger than expected and was stopped.",
        "core.engine.outside": "The archive holds a name outside its folder; nothing was installed.",
        "core.engine.pwd": "The Windows stand-in for pwd could not be written ({error}).",
        "core.engine.way": "The way is own or container, not '{way}'.",
        "core.engine.state_setup": "The state folder is not known; the search engine could not be set up.",
        "core.engine.none": "No search engine is set up, so there is nothing to update.",
        "core.engine.state_update": "The state folder is not known; the search engine could not be updated.",
        "core.engine.setting": (
            "The setting says the search engine is in your own folder, but it is not installed there; set it up "
            "again."),
        "core.engine.offline":
            "Offline mode is on, and updating the search engine needs the network. Turn offline mode off first.",
        "core.engine.state_remove": "The state folder is not known; nothing was removed.",
        "core.engine.no_containers": (
            "No container engine is running on this computer, so the search engine could not be started. Install "
            "Docker or Podman (the installer does it) and run this again; the settings file is ready."),
        "core.engine.refused": "The container engine refused it: {why}",
        "core.engine.no_settings": (
            "The framework's settings file for the search engine is missing (configs/searxng/settings.yml); install "
            "the framework again."),
        "core.engine.settings_write": "The settings file could not be written ({error}).",
        "core.engine.secret": "The secret of the search engine could not be written ({error}).",
        "core.engine.image": "The search engine's image could not be found; check the network and try again.",
        "core.engine.port":
            "Port {port} on this computer is used by another program, so the search engine could not start.",
        "core.bell.name": "the MQTT doorbell",
        "core.bell.address": "The MQTT broker address must be mqtt://host:port or mqtts://host:port.",
        "core.bell.address_only": (
            "The MQTT broker address holds only the scheme, host and port: the user name goes into its own setting "
            "and the password into the credential vault."),
        "core.bell.prefix": "The MQTT topic prefix is 1 to 32 characters: a-z, 0-9, _ and -.",
        "core.bell.username": "The MQTT user name is one line of at most 128 characters.",
        "core.bell.tls": (
            "The MQTT broker {broker} is not on this computer, so the doorbell needs TLS: use mqtts:// (the "
            "certificate is checked)."),
        "core.bell.ca": "The CA file of the MQTT broker (setting mqtt_ca_file) does not exist.",
        "core.bell.unknown": "Not a doorbell setting: {names}",
        "core.bell.not_saved": "The settings could not be saved.",
        "core.bell.url": "The MQTT broker address is not a valid URL (mqtt://host:port or mqtts://host:port).",
        "core.bell.rule": "The setting {name} does not fit its rule.",
        "core.bell.unreachable": "The MQTT broker could not be reached or refused the doorbell ({why}).",
        "core.bell.none": "No MQTT broker is set (setting mqtt_broker_url), so there is no doorbell.",
        "core.bell.payload": "The test doorbell's payload could not be made.",
        "core.bell.sent":
            "A test doorbell was sent to {broker} (topics {prefix}/v1/events and {prefix}/v1/build/{request}/end).",
        "core.bell.not_sent": "The test doorbell was not sent.",
        "core.set.mode": "framework_mode is private or enterprise, not '{value}'.",
        "core.set.mode_not_saved": "The framework mode could not be saved to config.yml; it stays as it was.",
        "core.set.no_default": "{name} is not a build default ({known}).",
        "core.set.imatrix": "default_enable_imatrix is true or false, not '{value}'.",
        "core.set.language": "calibration_language is mixed, de or en, not '{value}'.",
        "core.set.dataset": (
            "default_calibration_dataset is a file name or path on one line (at most 1024 characters), or empty for "
            "the shipped calibration text."),
        "core.set.not_saved": "{name} could not be saved to config.yml; it stays as it was.",
        "core.set.unknown": "{name} is not one of {known}.",
        "core.set.choice": "{name} is {known}, not '{value}'.",
        "core.set.ttl": "{name} is 5m or 1h, not '{value}'.",
        "core.set.dollars": "{name} is a number of US dollars (0: no notice), not '{value}'.",
        "core.set.dollars_range": "{name} is between 0 and 100000 US dollars, not '{value}'.",
        "core.set.memory": "'{value}' is not a memory size (e.g. 16g or 512m)",
        "core.set.memory_min": "'{value}' bytes is below the smallest memory limit Docker accepts (6m)",
        "core.set.bool": "{name} is true or false, not '{value}'.",
        "core.set.one_of": "{name} is one of {known}, not '{value}'.",
        "core.set.one_of_or_empty": "{name} is one of {known} (or empty), not '{value}'.",
        "core.set.provider": "Unknown AI provider '{name}' (known: {known}).",
        "core.set.kv": "{name} is auto, {known}, not '{value}'",
        "core.set.minutes": "minutes",
        "core.set.number": "{name} is auto or a whole number of {unit} (0 or more), not '{value}'",
        "core.repo.password": "a password",
        "core.repo.token": "a token",
        "core.repo.not_saved":
            "Not saved: {path} could not be updated (see the log); the repository overrides are unchanged.",
        "core.repo.name": (
            "Invalid name {name}: it needs ASCII letters or digits (it becomes <NAME>_REPO_OVERRIDE, e.g. llama.cpp "
            "-> LLAMA_CPP_REPO_OVERRIDE)."),
        "core.repo.credential": (
            "Not added: the URL contains {what} ({url}). config.yml is plain text, so a repository URL never takes a "
            "credential: keep passwords and tokens in the secrets store ('{command}') and enter the URL without them."),
        "core.env.target": "'{name}' is no target id: letters, digits, '.', '_' and '-' only.",
        "core.env.name": (
            "'{name}' is no name of a local value: LOCAL_ and capital letters, digits or '_' (for example "
            "LOCAL_SDK_DIR)."),
        "core.env.line":
            "The value of {name} holds a line break or a NUL character; the file takes one line per value.",
        "core.env.long": "The value of {name} is longer than {max} characters.",
        "core.env.many": "A target holds at most {max} local values.",
        "core.page.missing": "There is no such file.",
        "core.page.folder": "That is a folder, not a file.",
        "core.page.large_pdf": "The file is larger than the {mib} MiB a saved PDF may have.",
        "core.page.large": "The file is larger than the {mib} MiB a saved page may have.",
        "core.page.pdf_empty": (
            "The PDF holds no text (a scanned page has none); save the page as HTML, or as a PDF that keeps its "
            "text, instead."),
        "core.page.empty": "The file holds no text.",
        "core.page.no_pypdf": "PDF support (the package pypdf) is not installed.",
        "core.page.pdf": "The PDF cannot be read ({error}).",
        "core.page.link": "A link is not read; give the file itself.",
        "core.page.kind": "Only a PDF or an HTML page can be added (.pdf, .html, .htm).",
        "core.page.unreadable": "The file cannot be read ({error}).",
        "core.page.address": "The address must be a public https address (https://...).",
        "core.deploy.image": (
            "The image {image} is neither pinned by its digest nor built on this computer; packages take only "
            "image@sha256:<digest> references or images built here."),
        "core.deploy.missing": "Artifact not found: {path}",
        "core.deploy.no_model": "No model file found in {path}.",
        "core.deploy.no_model_file": "'{name}' is not a model file ({known}); select the build instead.",
        "core.deploy.multi": (
            "This build produced several weight files (or weights that need their config and tokenizer files); "
            "deploying multi-file models is not supported yet."),
        "core.deploy.no_docker": "Docker is not available on this computer, so the images cannot be packaged.",
        "core.deploy.next_docker": "Start Docker, or package without Docker images.",
        "core.deploy.next_image": (
            "Set image_inference_runtime to an image@sha256:<digest> reference, build the image on this computer, or "
            "package without Docker images."),
        "core.deploy.cancelled": "Packaging was cancelled; no package was written.",
        "core.deploy.address": "the board's address must be a host name or an IP address with a port from 1 to 65535",
        "core.rkllm.no_model": "'{name}' ends in .rkllm but is no RKLLM model (its first bytes are not those of one).",
        "core.rkllm.other_line": (
            "{name} needs an RKLLM runtime {line}, and this board's last probe found version {runtime}, which cannot "
            "load it. Nothing was uploaded. Package the model together with its RKLLM runtime, or build it again with "
            "the toolkit of the board's line."),
        "core.rkllm.offline": (
            "The RKLLM runtime {version} for this model is not on this computer yet, and offline mode keeps it from "
            "being downloaded."),
        "core.rkllm.not_loaded": "The RKLLM runtime {version} for this model could not be downloaded: {why}",
        "core.rkllm.next_runtime": (
            "Package again while this computer is online (the runtime is then kept here), or leave the RKLLM runtime "
            "out of the package when the board has a matching one."),
        "core.deploy.refused": "Refusing to deploy '{name}': not a model file ({known}).",
        "core.deploy.next_offline": "Package while offline mode is off, or without Docker images.",
        "core.deploy.image_failed": "The image {image} could not be packaged: {why}",
        "core.deploy.next_check": "Check Docker and the image reference, then package again.",
        "core.job.unknown": "Unknown job '{id}'. Job ids come from the tool that started the job; do not guess them.",
        "core.job.unreadable": "The record of job '{id}' cannot be read now: {why}.",
        "core.job.no_record": "No record of an ended job with the id {id} (a running job's record is never deleted).",
        "core.job.age": "The age in days is 0 or more.",
        "core.job.not_started": "The {kind} job was not started: {why}.",
        "core.ppl.no_output": "no output",
        "core.ppl.short": (
            "the text is too short for this context: llama-perplexity needs at least {tokens} tokens; use a longer "
            "text or a smaller context"),
        "core.ppl.no_estimate": "llama-perplexity printed no final estimate",
        "core.ppl.no_container_build": (
            "The Docker sandbox runs a llama.cpp build made in the framework's builder container, and there is none: "
            "{command}"),
        "core.ppl.no_build": (
            "There is no self-built llama-perplexity on this machine: {command} builds it together with the server "
            "(or import a build: {importing})"),
        "core.ppl.no_gguf": "{name} is not a GGUF model file",
        "core.ppl.no_text": "the text file {name} does not exist",
        "core.ppl.context": "the context length must be between 64 and 32768 tokens",
        "core.ppl.chunks": "the number of chunks must be between 1 and 256",
        "core.ppl.failed": "llama-perplexity failed (exit {code}): {output}",
        "core.ppl.no_sandbox": "the Docker sandbox is not available: {why}",
        "core.ppl.no_image": (
            "the builder image of build {build} is not on this machine (images are built locally, never pulled): "
            "build the runtime in the container again, {command}"),
        "core.ppl.sandbox_failed": "llama-perplexity failed in the sandbox (exit {code}): {output}",
        "core.bench.stopped": "The benchmark was stopped.",
        "core.bench.room": "about {size} GB needed for the copy",
        "core.bench.room_reserve":
            "about {size} GB needed: the copy and the {reserve} that must stay free; {free} free",
        "core.bench.room_reserved": (
            "about {size} GB needed: the copy and the {reserve} that must stay free, and {others} are reserved by "
            "running builds or downloads; {free} free"),
        "core.bench.open": "{label} cannot be opened.",
        "core.bench.regular": "{label} is not a regular file.",
        "core.bench.changed": "{label} changed after it was checked (its sha256 differs); nothing ran.",
        "core.bench.next_again": "Call run_benchmark again; the person is asked again.",
        "core.bench.no_container_build":
            "The Docker sandbox runs a llama.cpp build made in the framework's builder container, and there is none.",
        "core.bench.next_container_or": "Ask the person to run '{command}', or benchmark natively.",
        "core.bench.no_build": "There is no self-built llama-bench on this computer.",
        "core.bench.next_build": "Build the local runtime first (build_local_runtime, or '{command}').",
        "core.bench.threads": "threads must be a whole number from 0 to 512.",
        "core.bench.no_gguf": "{label} is not a GGUF model file.",
        "core.bench.not_catalog": (
            "{label} is not one of Ditto's catalog models, so it is never benchmarked natively on this computer "
            "(that would measure this computer, not the board it was built for)."),
        "core.bench.unusable": "llama-bench wrote no usable result: {why}",
        "core.bench.start": "llama-bench could not start: {why}",
        "core.bench.failed": "llama-bench failed (exit {code}); its last output is kept apart as external text.",
        "core.bench.copy_changed":
            "The model changed after it was checked (the copy for the sandbox has another sha256); nothing ran.",
        "core.bench.no_room": (
            "The Docker sandbox needs a private copy of {label} (its folder cannot hold a link of it), and the "
            "framework's folders lack the room for one ({numbers})."),
        "core.bench.next_room": "Tell the person how much space the copy needs, or benchmark natively.",
        "core.bench.no_place": (
            "The Docker sandbox needs a private link or copy of {label}, and neither its own folder nor the "
            "framework's cache or state folder can hold one (read-only or not writable)."),
        "core.bench.next_writable": (
            "Ask the person to make the model's folder or the framework's cache folder writable, or benchmark "
            "natively."),
        "core.bench.no_sandbox": "The Docker sandbox is not available: {why}",
        "core.bench.next_docker": "Start Docker, or benchmark natively.",
        "core.bench.no_image":
            "The builder image of build {build} is not on this computer (images are built locally, never pulled).",
        "core.bench.next_container": "Ask the person to run '{command}'.",
        "core.bench.sandbox_failed":
            "llama-bench failed in the sandbox (exit {code}); its last output is kept apart as external text.",
        "core.bench.next_board": (
            "Benchmark it on the board after deploying it (run_device_benchmark, '{command}', or \"Benchmark on a "
            "board\" in the Deployment window), or here in the Docker sandbox."),
        "core.layer.restore": "Mojo Miracle restores it from the shipped copy.",
        "core.layer.ways": (
            "Three ways: the framework builds them itself from pinned sources (setting runtime_layer_toolbox "
            "'build', the default, with util-linux setpriv; or 'build-rust', with the framework's own Rust "
            "llmcf-setpriv; both need the network once), or it fetches pinned prebuilt files (setting "
            "runtime_layer_toolbox 'fetch': busybox from snapshot.debian.org, llmcf-setpriv from a pinned release of "
            "this project once one is published). Then they are kept and used offline."),
        "core.layer.preload_way": (
            "Without any network, the build's preload brings their sources: it is offered when an offline build "
            "starts, made on a computer with a network and taken in here; the next offline build then makes the "
            "tools from it."),
        "core.layer.offline": (
            "The build is refused: offline mode is on and the runtime layer's tools (a static busybox and a static "
            "setpriv) are not on this computer yet. {ways} {preload}"),
        "core.layer.changed": "{why} {way}",
        "core.layer.source": "{file} could not be fetched: {why}",
        "core.layer.not_pinned": "{url}: not the pinned file (sha256 {found}..., pinned {pinned}...)",
        "core.layer.dl_sha": "the downloaded {name} does not have its pinned sha256",
        "core.layer.dl_static": "the downloaded {name} is not statically linked",
        "core.layer.bin_sha": "the binary in {name} does not have its pinned sha256",
        "core.layer.bin_static": "the binary in {name} is not statically linked",
        "core.layer.member": "{name} does not hold {member}",
        "core.layer.no_deb": "not a Debian package",
        "core.layer.rust":
            "the framework's Rust workspace (rust/ with llmcf-setpriv) is not part of this installation",
        "core.layer.not_made": "The runtime layer's tools could not be made: {why}. {ways}",
        "core.layer.no_engine":
            "The container engine is not available, so the runtime layer's tools cannot be built. {ways}",
        "core.layer.not_static": "The made {tool} is not a static program, so it was not kept. {ways}",
        "core.layer.no_preload": "the build's preload cannot be used here",
        "core.layer.no_downloader":
            "The framework's downloader is not available, so the runtime layer's tools cannot be fetched. {ways}",
        "core.layer.no_pin": "No prebuilt {names} is pinned for this computer. {ways}",
        "core.layer.kept_file": "the kept {file} is not the pinned file; take the build's preload in again",
        "core.layer.kept_base":
            "the kept base image of the builder was refused ({why}); take the build's preload in again",
        "core.layer.kept_layers":
            "the loaded base image of the builder does not have the layers its pinned config names",
        "core.image.next_pin": "Give the image with its digest (image@sha256:...), which needs no lookup.",
        "core.image.next_later":
            "Try again later, or give the image with its digest (image@sha256:...), which needs no lookup.",
        "core.image.not_public":
            "The registry address {registry} is not a public address, so the framework does not look it up.",
        "core.image.redirects": "The registry redirected the lookup too often.",
        "core.image.digest": "The digest is not sha256:<64 hex characters>.",
        "core.image.too_large": "The registry's answer is too large to be a manifest.",
        "core.image.unknown": "The registry does not know this image or tag.",
        "core.image.next_name": "Check the image name and tag on the registry's page.",
        "core.image.http": "The registry answered with HTTP {status}.",
        "core.image.mismatch": "The registry sent a manifest that does not match the digest asked for.",
        "core.image.header": "The registry's digest header does not match the manifest it sent.",
        "core.image.offline": (
            "The framework is in offline mode, so the tag '{tag}' of {repository} cannot be resolved to the digest "
            "the module must be pinned to."),
        "core.image.not_https": "The registry redirected the lookup to an address that is not https.",
        "core.image.no_manifest": "The registry's answer is not a manifest.",
        "core.image.unreachable":
            "The registry {registry} could not be reached ({error}), so the tag cannot be resolved to its digest.",
        "core.image.note_offline": "offline mode: the image's platforms were not looked up",
        "core.image.note_unread": "the registry could not be read: the image's platforms are unknown",
        "core.image.note_unreached": "the registry could not be reached: the image's platforms are unknown",
        "core.update.no_checkout": (
            "No git checkout to update from: {folder} is none and names none in {file}. Update from the folder you "
            "installed from: git pull, then run its installer again."),
        "core.update.pull": "git pull --ff-only in {folder} failed: {why}",
        "core.calib.unknown": "Unknown calibration set '{name}' (known: {known}).",
        "core.calib.checksum": "Calibration set '{name}' does not match its checksum; refusing to use it.",
        "core.calib.language": "Unknown calibration language '{language}' (choose {known}).",
        "core.calib.unreadable": "Calibration set '{name}' cannot be read ({path}): {why}",
        "core.github.long": "The search is longer than GitHub takes ({max} characters); use fewer words.",
        "core.github.no_issue": "GitHub's answer is no issue.",
        "core.github.no_pull": "GitHub's answer is no pull request.",
        "core.github.offline": "Offline mode: GitHub is not asked.",
        "core.grant.choice": "That choice is not offered for this call.",
        "core.queue.full": "The build queue is full ({max} unfinished build requests); the request was not queued.",
        "core.large.no_downloader":
            "A Hugging Face importance matrix needs the framework's downloader; nothing was built.",
        "core.bench.no_settings": "no settings are loaded, so there is no folder to keep benchmark results in",
        "core.root.no_password":
            "the vault holds no password of llmcf's own account on this board; pair the board again",
        "core.root.password": "the board did not take the password of llmcf's own account; pair the board again",
        "core.root.no_deadline": (
            "this board's sudo knows no deadline and no systemd runs there, so root would stay open; the root window "
            "was not opened"),
        "core.root.write": "the board could not write the root window's rule",
        "core.root.unknown": "the board gave no answer the framework knows",
        "core.root.not_open":
            "the board did not open root for the framework's own account: {why}. Nothing was changed",
        "core.root.failed": (
            "the root window could not be opened ({error}): the vault or the board did not answer. Nothing was "
            "changed"),
        "core.move.failed": "Could not be copied to the new device ID {id} ({error}): {what}; nothing was changed.",
        "core.ssh.line": "line {number} ({option})",
        "core.ssh.never": "the framework's own SSH settings file holds a line it never uses. {why}",
        "core.ssh.no_yes_for": (
            "the framework's own SSH settings file holds a line for {host} you have not said yes to (it was changed "
            "by hand, or written before the framework kept your yes). {does} To use it, open the board's SSH "
            "settings in the Boards window, read what the line does and say yes."),
        "core.ssh.no_yes_first": (
            "the framework's own SSH settings file holds a line before the first Host block, which no yes covers. "
            "{does} Move it into the settings of the board it is for: the Boards window, SSH settings."),
        "core.local.home": "a home folder",
        "core.local.account": "a folder named after the account",
        "core.page.nothing": "The page holds no text to store.",
        "core.page.left_out": (
            "Pages that were left out are never fetched or worked around: open their addresses yourself. To keep one "
            "in the knowledge base, save it as a PDF or as HTML and add the file with knowledge add-private or in "
            "the Knowledge Sources window: it stays private on this computer and is never shared."),
        "core.image.login":
            "The registry needs a login to read this image; the framework never uses your registry credentials.",
        "core.image.next_login": (
            "Log in with '{login}' on this computer's command line and give the image as image@sha256:... (for "
            "example from '{inspect}')."),
    },
    "de": {
        "core.web.no_key": "dafür ist kein Schlüssel gespeichert (Fenster der Secrets: {name})",
        "core.web.json_off": (
            "diese SearXNG-Instanz erlaubt das Format json nicht: Ihre settings.yml braucht „search: formats“ mit "
            "html und json (die meisten öffentlichen Instanzen erlauben es nicht)"),
        "core.web.off": "Die Websuche ist aus: Kein Weg ist eingeschaltet (Einstellung web_search_ways).",
        "core.web.empty": "Es gibt nichts zu suchen: Die Anfrage ist leer.",
        "core.web.long": "Die Anfrage ist länger als {max} Zeichen; kürze sie auf die Frage selbst.",
        "core.web.private": (
            "Die Anfrage enthält einen Pfad dieses Computers oder ein Secret und wird nirgendwohin geschickt; stelle "
            "die Frage ohne ihn."),
        "core.web.nothing_left": (
            "Von der Anfrage bleibt nichts übrig, wenn das herausgenommen ist, was diesen Computer nicht verlassen "
            "darf; stelle die Frage mit anderen Worten."),
        "core.web.request_failed": "die Anfrage ist fehlgeschlagen ({error})",
        "core.web.key_refused": "der Anbieter hat den Schlüssel abgelehnt (prüfe ihn im Fenster der Secrets)",
        "core.web.allowance": "das Kontingent beim Anbieter ist aufgebraucht, oder das Konto braucht eine Zahlung",
        "core.web.rate": "das Anfragelimit des Anbieters ist erreicht; versuch es später noch einmal",
        "core.web.http": "der Dienst hat mit HTTP {status} geantwortet",
        "core.web.no_provider": "kein Anbieter ist eingetragen (Einstellung web_search_apis)",
        "core.web.unexpected": "unerwarteter Fehler ({error})",
        "core.web.no_answer": "keine Antwort innerhalb von {seconds} Sekunden",
        "core.web.searxng_scheme":
            "die SearXNG-Adresse muss mit http:// oder https:// beginnen (Einstellung web_search_url)",
        "core.web.searxng_json":
            "die Instanz hat nicht mit json geantwortet (ihre settings.yml braucht „search: formats“ mit json)",
        "core.web.at": "{where}: {why}",
        "core.web.not_json": "{name}: die Antwort war kein json",
        "core.web.offline_api": "im Offline-Modus wird keine Such-API erreicht",
        "core.web.offline": "im Offline-Modus wird keine Suchseite erreicht",
        "core.web.robots": "die robots.txt der Suchseite erlaubt es nicht; es wurde nichts gefragt",
        "core.web.page": "die Suchseite: {why}",
        "core.web.key_in_service": "der Schlüssel liegt im Speicherdienst",
        "core.web.service_failed": "die Anfrage über den Speicherdienst ist fehlgeschlagen ({why})",
        "core.web.unknown": "{what} {names} ist nicht bekannt; eines von {known}, oder off.",
        "core.web.address": "Die SearXNG-Adresse beginnt mit http:// oder https://, z. B. http://127.0.0.1:8888.",
        "core.web.zone": "Die Bright-Data-Zone ist ein Wort (der Name der Zone in deinem Konto).",
        "core.web.engine_way": "Der Weg der Suchmaschine ist own oder container, nicht „{way}“.",
        "core.set.cannot": "{name} kann nicht „{value}“ sein.",
        "core.web.the_way": "Der Weg",
        "core.web.the_provider": "Der Anbieter",
        "core.engine.step_failed": "{what} hat nicht geklappt.",
        "core.engine.step_failed_with": "{what} hat nicht geklappt: {why}",
        "core.engine.step_venv": "Das Anlegen der Python-Umgebung",
        "core.engine.step_helpers": "Das Installieren der Hilfspakete von SearXNG",
        "core.engine.step_install": "Das Installieren von SearXNG",
        "core.engine.kept": "{why} Der frühere Stand bleibt und funktioniert weiter.",
        "core.engine.needs": "{program} ist nicht installiert; dafür wird es gebraucht: {what}.",
        "core.engine.too_long": "{what} hat zu lange gedauert und wurde angehalten.",
        "core.engine.no_answer": (
            "Die Suchmaschine hat nicht innerhalb von {seconds} Sekunden geantwortet; sieh in server.log in ihrem "
            "Ordner nach."),
        "core.engine.python": "SearXNG braucht Python {major}.{minor} oder neuer.",
        "core.engine.nothing":
            "SearXNG ist nicht in seinem eigenen Ordner installiert, also gibt es nichts zu aktualisieren.",
        "core.engine.fetch_http": "SearXNG ließ sich nicht holen (HTTP {status}).",
        "core.engine.fetch": "SearXNG ließ sich nicht holen ({error}).",
        "core.engine.damaged": "Der Download von SearXNG ist beschädigt; es wurde nichts installiert.",
        "core.engine.unpack": "SearXNG ließ sich nicht entpacken ({error}).",
        "core.engine.folder": "Der Ordner für die Suchmaschine ließ sich nicht vorbereiten ({error}).",
        "core.engine.record": "Die Installation ließ sich nicht aufzeichnen ({error}).",
        "core.engine.not_yet": "SearXNG ist noch nicht in seinem Ordner installiert.",
        "core.engine.no_venv": "Der neue Stand von SearXNG hat keine Python-Umgebung.",
        "core.engine.log": "Das Log der Suchmaschine ließ sich nicht öffnen ({error}).",
        "core.engine.start": "Die Suchmaschine ließ sich nicht starten ({error}).",
        "core.engine.stopped":
            "Die Suchmaschine hat sich gleich nach dem Start beendet; sieh in server.log in ihrem Ordner nach.",
        "core.engine.pinned":
            "Die geholten Dateien sind nicht der festgelegte Stand von SearXNG; es wurde nichts installiert.",
        "core.engine.large": "Der Download von SearXNG ist größer als erwartet und wurde angehalten.",
        "core.engine.outside": "Das Archiv enthält einen Namen außerhalb seines Ordners; es wurde nichts installiert.",
        "core.engine.pwd": "Der Windows-Ersatz für pwd ließ sich nicht schreiben ({error}).",
        "core.engine.way": "Der Weg ist own oder container, nicht „{way}“.",
        "core.engine.state_setup":
            "Der Zustandsordner ist nicht bekannt; die Suchmaschine ließ sich nicht einrichten.",
        "core.engine.none": "Es ist keine Suchmaschine eingerichtet, also gibt es nichts zu aktualisieren.",
        "core.engine.state_update":
            "Der Zustandsordner ist nicht bekannt; die Suchmaschine ließ sich nicht aktualisieren.",
        "core.engine.setting": (
            "Laut Einstellung liegt die Suchmaschine in deinem eigenen Ordner, dort ist sie aber nicht installiert; "
            "richte sie neu ein."),
        "core.engine.offline": (
            "Der Offline-Modus ist an, und zum Aktualisieren der Suchmaschine wird das Netz gebraucht. Schalte den "
            "Offline-Modus zuerst aus."),
        "core.engine.state_remove": "Der Zustandsordner ist nicht bekannt; es wurde nichts entfernt.",
        "core.engine.no_containers": (
            "Auf diesem Computer läuft keine Container-Engine, deshalb ließ sich die Suchmaschine nicht starten. "
            "Installiere Docker oder Podman (das macht der Installer) und versuch es noch einmal; die "
            "Einstellungsdatei liegt bereit."),
        "core.engine.refused": "Die Container-Engine hat es abgelehnt: {why}",
        "core.engine.no_settings": (
            "Die Einstellungsdatei des Frameworks für die Suchmaschine fehlt (configs/searxng/settings.yml); "
            "installiere das Framework neu."),
        "core.engine.settings_write": "Die Einstellungsdatei ließ sich nicht schreiben ({error}).",
        "core.engine.secret": "Das Secret der Suchmaschine ließ sich nicht schreiben ({error}).",
        "core.engine.image":
            "Das Image der Suchmaschine wurde nicht gefunden; prüfe das Netz und versuch es noch einmal.",
        "core.engine.port": (
            "Port {port} dieses Computers wird von einem anderen Programm benutzt, deshalb konnte die Suchmaschine "
            "nicht starten."),
        "core.bell.name": "die MQTT-Türklingel",
        "core.bell.address": "Die Adresse des MQTT-Brokers muss mqtt://host:port oder mqtts://host:port sein.",
        "core.bell.address_only": (
            "Die Adresse des MQTT-Brokers enthält nur Schema, Host und Port: Der Benutzername kommt in seine eigene "
            "Einstellung und das Passwort in den Tresor."),
        "core.bell.prefix": "Das Präfix der MQTT-Topics hat 1 bis 32 Zeichen: a-z, 0-9, _ und -.",
        "core.bell.username": "Der MQTT-Benutzername ist eine Zeile mit höchstens 128 Zeichen.",
        "core.bell.tls": (
            "Der MQTT-Broker {broker} ist nicht auf diesem Computer, deshalb braucht die Türklingel TLS: nimm "
            "mqtts:// (das Zertifikat wird geprüft)."),
        "core.bell.ca": "Die CA-Datei des MQTT-Brokers (Einstellung mqtt_ca_file) gibt es nicht.",
        "core.bell.unknown": "Keine Einstellung der Türklingel: {names}",
        "core.bell.not_saved": "Die Einstellungen ließen sich nicht speichern.",
        "core.bell.url":
            "Die Adresse des MQTT-Brokers ist keine gültige URL (mqtt://host:port oder mqtts://host:port).",
        "core.bell.rule": "Die Einstellung {name} passt nicht zu ihrer Regel.",
        "core.bell.unreachable": "Der MQTT-Broker war nicht erreichbar oder hat das Klingeln abgelehnt ({why}).",
        "core.bell.none":
            "Es ist kein MQTT-Broker eingestellt (Einstellung mqtt_broker_url), also gibt es keine Türklingel.",
        "core.bell.payload": "Der Inhalt des Test-Klingelns ließ sich nicht erstellen.",
        "core.bell.sent":
            "Ein Test-Klingeln ging an {broker} (Topics {prefix}/v1/events und {prefix}/v1/build/{request}/end).",
        "core.bell.not_sent": "Das Test-Klingeln wurde nicht gesendet.",
        "core.set.mode": "framework_mode ist private oder enterprise, nicht „{value}“.",
        "core.set.mode_not_saved":
            "Der Modus des Frameworks ließ sich nicht in config.yml speichern; er bleibt, wie er war.",
        "core.set.no_default": "{name} ist keine Voreinstellung eines Builds ({known}).",
        "core.set.imatrix": "default_enable_imatrix ist true oder false, nicht „{value}“.",
        "core.set.language": "calibration_language ist mixed, de oder en, nicht „{value}“.",
        "core.set.dataset": (
            "default_calibration_dataset ist ein Dateiname oder Pfad auf einer Zeile (höchstens 1024 Zeichen), oder "
            "leer für den mitgelieferten Kalibrierungstext."),
        "core.set.not_saved": "{name} ließ sich nicht in config.yml speichern; es bleibt, wie es war.",
        "core.set.unknown": "{name} ist keines von {known}.",
        "core.set.choice": "{name} ist {known}, nicht „{value}“.",
        "core.set.ttl": "{name} ist 5m oder 1h, nicht „{value}“.",
        "core.set.dollars": "{name} ist ein Betrag in US-Dollar (0: kein Hinweis), nicht „{value}“.",
        "core.set.dollars_range": "{name} liegt zwischen 0 und 100000 US-Dollar, nicht „{value}“.",
        "core.set.memory": "„{value}“ ist keine Speichergröße (z. B. 16g oder 512m)",
        "core.set.memory_min": "„{value}“ Bytes liegen unter der kleinsten Speichergrenze, die Docker annimmt (6m)",
        "core.set.bool": "{name} ist true oder false, nicht „{value}“.",
        "core.set.one_of": "{name} ist eines von {known}, nicht „{value}“.",
        "core.set.one_of_or_empty": "{name} ist eines von {known} (oder leer), nicht „{value}“.",
        "core.set.provider": "Unbekannter KI-Anbieter „{name}“ (bekannt: {known}).",
        "core.set.kv": "{name} ist auto, {known}, nicht „{value}“",
        "core.set.minutes": "Minuten",
        "core.set.number": "{name} ist auto oder eine ganze Zahl {unit} (0 oder mehr), nicht „{value}“",
        "core.repo.password": "ein Passwort",
        "core.repo.token": "ein Token",
        "core.repo.not_saved": (
            "Nicht gespeichert: {path} ließ sich nicht aktualisieren (siehe Log); die abweichenden Repositorys sind "
            "unverändert."),
        "core.repo.name": (
            "Ungültiger Name {name}: Er braucht ASCII-Buchstaben oder Ziffern (daraus wird <NAME>_REPO_OVERRIDE, z. "
            "B. llama.cpp -> LLAMA_CPP_REPO_OVERRIDE)."),
        "core.repo.credential": (
            "Nicht hinzugefügt: Die URL enthält {what} ({url}). config.yml ist reiner Text, deshalb nimmt die URL "
            "eines Repositorys nie Zugangsdaten auf: Bewahre Passwörter und Token im Tresor auf („{command}“) und "
            "gib die URL ohne sie ein."),
        "core.env.target": "„{name}“ ist keine Target-ID: nur Buchstaben, Ziffern, „.“, „_“ und „-“.",
        "core.env.name": (
            "„{name}“ ist kein Name eines lokalen Werts: LOCAL_ und Großbuchstaben, Ziffern oder „_“ (zum Beispiel "
            "LOCAL_SDK_DIR)."),
        "core.env.line": (
            "Der Wert von {name} enthält einen Zeilenumbruch oder ein NUL-Zeichen; die Datei nimmt eine Zeile je "
            "Wert auf."),
        "core.env.long": "Der Wert von {name} ist länger als {max} Zeichen.",
        "core.env.many": "Ein Target hält höchstens {max} lokale Werte.",
        "core.page.missing": "Diese Datei gibt es nicht.",
        "core.page.folder": "Das ist ein Ordner, keine Datei.",
        "core.page.large_pdf": "Die Datei ist größer als die {mib} MiB, die ein gespeichertes PDF haben darf.",
        "core.page.large": "Die Datei ist größer als die {mib} MiB, die eine gespeicherte Seite haben darf.",
        "core.page.pdf_empty": (
            "Das PDF enthält keinen Text (eine gescannte Seite hat keinen); speichere die Seite stattdessen als HTML "
            "oder als PDF, das seinen Text behält."),
        "core.page.empty": "Die Datei enthält keinen Text.",
        "core.page.no_pypdf": "Die PDF-Unterstützung (das Paket pypdf) ist nicht installiert.",
        "core.page.pdf": "Das PDF lässt sich nicht lesen ({error}).",
        "core.page.link": "Ein Link wird nicht gelesen; gib die Datei selbst an.",
        "core.page.kind": "Nur ein PDF oder eine HTML-Seite lässt sich hinzufügen (.pdf, .html, .htm).",
        "core.page.unreadable": "Die Datei lässt sich nicht lesen ({error}).",
        "core.page.address": "Die Adresse muss eine öffentliche https-Adresse sein (https://...).",
        "core.deploy.image": (
            "Das Image {image} ist weder mit seinem Digest festgelegt noch auf diesem Computer gebaut; Pakete nehmen "
            "nur Verweise image@sha256:<digest> oder hier gebaute Images auf."),
        "core.deploy.missing": "Artefakt nicht gefunden: {path}",
        "core.deploy.no_model": "Keine Modelldatei in {path} gefunden.",
        "core.deploy.no_model_file": "„{name}“ ist keine Modelldatei ({known}); wähle stattdessen den Build.",
        "core.deploy.multi": (
            "Dieser Build hat mehrere Gewichtsdateien erzeugt (oder Gewichte, die ihre Konfigurations- und "
            "Tokenizer-Dateien brauchen); das Ausliefern von Modellen aus mehreren Dateien wird noch nicht "
            "unterstützt."),
        "core.deploy.no_docker":
            "Docker ist auf diesem Computer nicht verfügbar, deshalb lassen sich die Images nicht verpacken.",
        "core.deploy.next_docker": "Starte Docker, oder verpacke ohne Docker-Images.",
        "core.deploy.next_image": (
            "Setze image_inference_runtime auf einen Verweis image@sha256:<digest>, baue das Image auf diesem "
            "Computer, oder verpacke ohne Docker-Images."),
        "core.deploy.cancelled": "Das Verpacken wurde abgebrochen; es wurde kein Paket geschrieben.",
        "core.deploy.address":
            "die Adresse des Boards muss ein Hostname oder eine IP-Adresse mit einem Port von 1 bis 65535 sein",
        "core.rkllm.no_model":
            "„{name}“ endet auf .rkllm, ist aber kein RKLLM-Modell (die ersten Bytes sind nicht die eines solchen).",
        "core.rkllm.other_line": (
            "{name} braucht eine RKLLM-Laufzeit {line}, die letzte Probe dieses Boards fand aber Version {runtime}, "
            "und die kann es nicht laden. Es wurde nichts hochgeladen. Verpacke das Modell zusammen mit seiner "
            "RKLLM-Laufzeit, oder baue es mit dem Toolkit der Reihe des Boards neu."),
        "core.rkllm.offline": (
            "Die RKLLM-Laufzeit {version} für dieses Modell ist noch nicht auf diesem Computer, und im Offline-Modus "
            "wird sie nicht heruntergeladen."),
        "core.rkllm.not_loaded": "Die RKLLM-Laufzeit {version} für dieses Modell ließ sich nicht herunterladen: {why}",
        "core.rkllm.next_runtime": (
            "Verpacke noch einmal, wenn dieser Computer online ist (die Laufzeit bleibt dann hier), oder lass die "
            "RKLLM-Laufzeit aus dem Paket, wenn das Board eine passende hat."),
        "core.deploy.refused": "„{name}“ wird nicht ausgeliefert: keine Modelldatei ({known}).",
        "core.deploy.next_offline": "Verpacke, solange der Offline-Modus aus ist, oder ohne Docker-Images.",
        "core.deploy.image_failed": "Das Image {image} ließ sich nicht verpacken: {why}",
        "core.deploy.next_check": "Prüfe Docker und den Image-Verweis, dann verpacke noch einmal.",
        "core.job.unknown":
            "Unbekannter Job „{id}“. Job-IDs kommen von dem Werkzeug, das den Job gestartet hat; rate sie nicht.",
        "core.job.unreadable": "Der Eintrag des Jobs „{id}“ lässt sich gerade nicht lesen: {why}.",
        "core.job.no_record":
            "Kein Eintrag eines beendeten Jobs mit der ID {id} (der Eintrag eines laufenden Jobs wird nie gelöscht).",
        "core.job.age": "Das Alter in Tagen ist 0 oder mehr.",
        "core.job.not_started": "Der Job ({kind}) wurde nicht gestartet: {why}.",
        "core.ppl.no_output": "keine Ausgabe",
        "core.ppl.short": (
            "der Text ist zu kurz für diesen Kontext: llama-perplexity braucht mindestens {tokens} Tokens; nimm "
            "einen längeren Text oder einen kleineren Kontext"),
        "core.ppl.no_estimate": "llama-perplexity hat kein Endergebnis ausgegeben",
        "core.ppl.no_container_build": (
            "Die Docker-Sandbox startet einen llama.cpp-Build aus dem Builder-Container des Frameworks, und es gibt "
            "keinen: {command}"),
        "core.ppl.no_build": (
            "Auf diesem Computer gibt es kein selbst gebautes llama-perplexity: {command} baut es zusammen mit dem "
            "Server (oder importiere einen Build: {importing})"),
        "core.ppl.no_gguf": "{name} ist keine GGUF-Modelldatei",
        "core.ppl.no_text": "die Textdatei {name} gibt es nicht",
        "core.ppl.context": "die Kontextlänge muss zwischen 64 und 32768 Tokens liegen",
        "core.ppl.chunks": "die Zahl der Abschnitte muss zwischen 1 und 256 liegen",
        "core.ppl.failed": "llama-perplexity ist fehlgeschlagen (Exit {code}): {output}",
        "core.ppl.no_sandbox": "die Docker-Sandbox ist nicht verfügbar: {why}",
        "core.ppl.no_image": (
            "das Builder-Image des Builds {build} ist nicht auf diesem Computer (Images werden hier gebaut, nie "
            "geholt): baue die Laufzeit noch einmal im Container, {command}"),
        "core.ppl.sandbox_failed": "llama-perplexity ist in der Sandbox fehlgeschlagen (Exit {code}): {output}",
        "core.bench.stopped": "Der Benchmark wurde angehalten.",
        "core.bench.room": "etwa {size} GB werden für die Kopie gebraucht",
        "core.bench.room_reserve":
            "etwa {size} GB werden gebraucht: die Kopie und die {reserve}, die frei bleiben müssen; {free} frei",
        "core.bench.room_reserved": (
            "etwa {size} GB werden gebraucht: die Kopie und die {reserve}, die frei bleiben müssen, und {others} "
            "sind von laufenden Builds oder Downloads reserviert; {free} frei"),
        "core.bench.open": "{label} lässt sich nicht öffnen.",
        "core.bench.regular": "{label} ist keine gewöhnliche Datei.",
        "core.bench.changed": "{label} hat sich nach der Prüfung geändert (der sha256 ist anders); es lief nichts.",
        "core.bench.next_again": "Starte den Benchmark noch einmal (run_benchmark); du wirst wieder gefragt.",
        "core.bench.no_container_build": (
            "Die Docker-Sandbox startet einen llama.cpp-Build aus dem Builder-Container des Frameworks, und es gibt "
            "keinen."),
        "core.bench.next_container_or": "Baue ihn mit „{command}“, oder miss ohne Sandbox.",
        "core.bench.no_build": "Auf diesem Computer gibt es kein selbst gebautes llama-bench.",
        "core.bench.next_build": "Baue zuerst die lokale Laufzeit (build_local_runtime oder „{command}“).",
        "core.bench.threads": "threads muss eine ganze Zahl von 0 bis 512 sein.",
        "core.bench.no_gguf": "{label} ist keine GGUF-Modelldatei.",
        "core.bench.not_catalog": (
            "{label} ist keines von Dittos Katalogmodellen und wird deshalb nie ohne Sandbox auf diesem Computer "
            "gemessen (das würde diesen Computer messen, nicht das Board, für das es gebaut wurde)."),
        "core.bench.unusable": "llama-bench hat kein brauchbares Ergebnis geschrieben: {why}",
        "core.bench.start": "llama-bench ließ sich nicht starten: {why}",
        "core.bench.failed": (
            "llama-bench ist fehlgeschlagen (Exit {code}); seine letzte Ausgabe wird getrennt als fremder Text "
            "gehalten."),
        "core.bench.copy_changed": (
            "Das Modell hat sich nach der Prüfung geändert (die Kopie für die Sandbox hat einen anderen sha256); es "
            "lief nichts."),
        "core.bench.no_room": (
            "Die Docker-Sandbox braucht eine eigene Kopie von {label} (sein Ordner kann keinen Link darauf halten), "
            "und in den Ordnern des Frameworks fehlt der Platz für eine ({numbers})."),
        "core.bench.next_room": "Schaffe den Platz, den die Kopie braucht, oder miss ohne Sandbox.",
        "core.bench.no_place": (
            "Die Docker-Sandbox braucht einen eigenen Link oder eine Kopie von {label}, und weder sein eigener "
            "Ordner noch der Cache- oder Zustandsordner des Frameworks kann einen halten (nur lesbar oder nicht "
            "beschreibbar)."),
        "core.bench.next_writable":
            "Mach den Ordner des Modells oder den Cache-Ordner des Frameworks beschreibbar, oder miss ohne Sandbox.",
        "core.bench.no_sandbox": "Die Docker-Sandbox ist nicht verfügbar: {why}",
        "core.bench.next_docker": "Starte Docker, oder miss ohne Sandbox.",
        "core.bench.no_image": (
            "Das Builder-Image des Builds {build} ist nicht auf diesem Computer (Images werden hier gebaut, nie "
            "geholt)."),
        "core.bench.next_container": "Baue es mit „{command}“.",
        "core.bench.sandbox_failed": (
            "llama-bench ist in der Sandbox fehlgeschlagen (Exit {code}); seine letzte Ausgabe wird getrennt als "
            "fremder Text gehalten."),
        "core.bench.next_board": (
            "Miss es nach dem Ausliefern auf dem Board (run_device_benchmark, „{command}“ oder „Auf einem Board "
            "messen“ im Fenster Deployment), oder hier in der Docker-Sandbox."),
        "core.layer.restore": "Mojo Miracle stellt sie aus der mitgelieferten Kopie wieder her.",
        "core.layer.ways": (
            "Drei Wege: Das Framework baut sie selbst aus festgelegten Quellen (Einstellung runtime_layer_toolbox "
            "„build“, die Voreinstellung, mit setpriv aus util-linux; oder „build-rust“ mit dem eigenen "
            "llmcf-setpriv in Rust; beide brauchen einmal das Netz), oder es holt festgelegte fertige Dateien "
            "(Einstellung runtime_layer_toolbox „fetch“: busybox von snapshot.debian.org, llmcf-setpriv aus einem "
            "festgelegten Release dieses Projekts, sobald eines veröffentlicht ist). Danach werden sie aufgehoben "
            "und offline benutzt."),
        "core.layer.preload_way": (
            "Ganz ohne Netz bringt das Preload des Builds ihre Quellen: Es wird angeboten, wenn ein Offline-Build "
            "startet, auf einem Computer mit Netz erstellt und hier aufgenommen; der nächste Offline-Build macht die "
            "Werkzeuge dann daraus."),
        "core.layer.offline": (
            "Der Build wird abgelehnt: Der Offline-Modus ist an, und die Werkzeuge der Laufzeit-Schicht (ein "
            "statisches busybox und ein statisches setpriv) sind noch nicht auf diesem Computer. {ways} {preload}"),
        "core.layer.changed": "{why} {way}",
        "core.layer.source": "{file} ließ sich nicht holen: {why}",
        "core.layer.not_pinned": "{url}: nicht die festgelegte Datei (sha256 {found}..., festgelegt {pinned}...)",
        "core.layer.dl_sha": "die heruntergeladene Datei {name} hat nicht ihren festgelegten sha256",
        "core.layer.dl_static": "die heruntergeladene Datei {name} ist nicht statisch gelinkt",
        "core.layer.bin_sha": "das Programm in {name} hat nicht seinen festgelegten sha256",
        "core.layer.bin_static": "das Programm in {name} ist nicht statisch gelinkt",
        "core.layer.member": "{name} enthält {member} nicht",
        "core.layer.no_deb": "kein Debian-Paket",
        "core.layer.rust":
            "der Rust-Arbeitsbereich des Frameworks (rust/ mit llmcf-setpriv) gehört nicht zu dieser Installation",
        "core.layer.not_made": "Die Werkzeuge der Laufzeit-Schicht ließen sich nicht herstellen: {why}. {ways}",
        "core.layer.no_engine": (
            "Die Container-Engine ist nicht verfügbar, deshalb lassen sich die Werkzeuge der Laufzeit-Schicht nicht "
            "bauen. {ways}"),
        "core.layer.not_static":
            "Das hergestellte {tool} ist kein statisches Programm und wurde deshalb nicht aufgehoben. {ways}",
        "core.layer.no_preload": "das Preload des Builds lässt sich hier nicht benutzen",
        "core.layer.no_downloader": (
            "Der Downloader des Frameworks ist nicht verfügbar, deshalb lassen sich die Werkzeuge der "
            "Laufzeit-Schicht nicht holen. {ways}"),
        "core.layer.no_pin": "Für diesen Computer ist kein fertiges {names} festgelegt. {ways}",
        "core.layer.kept_file":
            "die aufgehobene Datei {file} ist nicht die festgelegte; nimm das Preload des Builds noch einmal auf",
        "core.layer.kept_base": (
            "das aufgehobene Basis-Image des Builders wurde abgelehnt ({why}); nimm das Preload des Builds noch "
            "einmal auf"),
        "core.layer.kept_layers":
            "das geladene Basis-Image des Builders hat nicht die Schichten, die seine festgelegte Konfiguration nennt",
        "core.image.next_pin":
            "Gib das Image mit seinem Digest an (image@sha256:...); dann muss nichts nachgeschlagen werden.",
        "core.image.next_later": (
            "Versuch es später noch einmal, oder gib das Image mit seinem Digest an (image@sha256:...); dann muss "
            "nichts nachgeschlagen werden."),
        "core.image.not_public": (
            "Die Registry-Adresse {registry} ist keine öffentliche Adresse, deshalb schlägt das Framework dort "
            "nichts nach."),
        "core.image.redirects": "Die Registry hat die Anfrage zu oft weitergeleitet.",
        "core.image.digest": "Der Digest ist nicht sha256:<64 Hex-Zeichen>.",
        "core.image.too_large": "Die Antwort der Registry ist zu groß für ein Manifest.",
        "core.image.unknown": "Die Registry kennt dieses Image oder diesen Tag nicht.",
        "core.image.next_name": "Prüfe Name und Tag des Images auf der Seite der Registry.",
        "core.image.http": "Die Registry hat mit HTTP {status} geantwortet.",
        "core.image.mismatch": "Die Registry hat ein Manifest geschickt, das nicht zum gefragten Digest passt.",
        "core.image.header": "Der Digest-Header der Registry passt nicht zu dem Manifest, das sie geschickt hat.",
        "core.image.offline": (
            "Das Framework ist im Offline-Modus, deshalb lässt sich der Tag „{tag}“ von {repository} nicht in den "
            "Digest auflösen, auf den das Modul festgelegt werden muss."),
        "core.image.not_https": "Die Registry hat die Anfrage an eine Adresse weitergeleitet, die nicht https ist.",
        "core.image.no_manifest": "Die Antwort der Registry ist kein Manifest.",
        "core.image.unreachable": (
            "Die Registry {registry} war nicht erreichbar ({error}), deshalb lässt sich der Tag nicht in seinen "
            "Digest auflösen."),
        "core.image.note_offline": "Offline-Modus: die Plattformen des Images wurden nicht nachgeschlagen",
        "core.image.note_unread": "die Registry ließ sich nicht lesen: die Plattformen des Images sind unbekannt",
        "core.image.note_unreached": "die Registry war nicht erreichbar: die Plattformen des Images sind unbekannt",
        "core.update.no_checkout": (
            "Kein Git-Checkout, aus dem aktualisiert werden kann: {folder} ist keiner und nennt keinen in {file}. "
            "Aktualisiere aus dem Ordner, aus dem du installiert hast: git pull, dann starte dort den Installer noch "
            "einmal."),
        "core.update.pull": "git pull --ff-only in {folder} ist fehlgeschlagen: {why}",
        "core.calib.unknown": "Unbekannter Kalibrierungssatz „{name}“ (bekannt: {known}).",
        "core.calib.checksum":
            "Der Kalibrierungssatz „{name}“ passt nicht zu seiner Prüfsumme und wird nicht benutzt.",
        "core.calib.language": "Unbekannte Kalibrierungssprache „{language}“ (wähle {known}).",
        "core.calib.unreadable": "Der Kalibrierungssatz „{name}“ lässt sich nicht lesen ({path}): {why}",
        "core.github.long": "Die Suche ist länger, als GitHub annimmt ({max} Zeichen); nimm weniger Wörter.",
        "core.github.no_issue": "Die Antwort von GitHub ist kein Issue.",
        "core.github.no_pull": "Die Antwort von GitHub ist kein Pull Request.",
        "core.github.offline": "Offline-Modus: GitHub wird nicht gefragt.",
        "core.grant.choice": "Diese Wahl wird für diesen Aufruf nicht angeboten.",
        "core.queue.full":
            "Die Build-Warteschlange ist voll ({max} unfertige Build-Anfragen); die Anfrage wurde nicht eingereiht.",
        "core.large.no_downloader":
            "Eine Importance-Matrix von Hugging Face braucht den Downloader des Frameworks; es wurde nichts gebaut.",
        "core.bench.no_settings":
            "es sind keine Einstellungen geladen, deshalb gibt es keinen Ordner für Benchmark-Ergebnisse",
        "core.root.no_password":
            "der Tresor hat kein Passwort des eigenen llmcf-Kontos auf diesem Board; kopple das Board neu",
        "core.root.password":
            "das Board hat das Passwort des eigenen llmcf-Kontos nicht angenommen; kopple das Board neu",
        "core.root.no_deadline": (
            "das sudo dieses Boards kennt keine Frist, und dort läuft kein systemd, also bliebe Root offen; das "
            "Root-Fenster wurde nicht geöffnet"),
        "core.root.write": "das Board konnte die Regel des Root-Fensters nicht schreiben",
        "core.root.unknown": "das Board hat keine Antwort gegeben, die das Framework kennt",
        "core.root.not_open":
            "das Board hat Root für das eigene Konto des Frameworks nicht geöffnet: {why}. Es wurde nichts geändert",
        "core.root.failed": (
            "das Root-Fenster ließ sich nicht öffnen ({error}): Der Tresor oder das Board hat nicht geantwortet. Es "
            "wurde nichts geändert"),
        "core.move.failed":
            "Ließ sich nicht zur neuen Geräte-ID {id} kopieren ({error}): {what}; es wurde nichts geändert.",
        "core.ssh.line": "Zeile {number} ({option})",
        "core.ssh.never":
            "die eigene Datei des Frameworks mit den SSH-Einstellungen enthält eine Zeile, die es nie benutzt. {why}",
        "core.ssh.no_yes_for": (
            "die eigene Datei des Frameworks mit den SSH-Einstellungen enthält eine Zeile für {host}, der du nicht "
            "zugestimmt hast (sie wurde von Hand geändert oder geschrieben, bevor das Framework deine Zustimmung "
            "aufhob). {does} Um sie zu benutzen, öffne im Fenster Boards die SSH-Einstellungen des Boards, lies, was "
            "die Zeile tut, und stimme zu."),
        "core.ssh.no_yes_first": (
            "die eigene Datei des Frameworks mit den SSH-Einstellungen enthält eine Zeile vor dem ersten Host-Block, "
            "die keine Zustimmung abdeckt. {does} Verschiebe sie in die Einstellungen des Boards, für das sie gilt: "
            "im Fenster Boards, SSH-Einstellungen."),
        "core.local.home": "ein Home-Ordner",
        "core.local.account": "ein Ordner mit dem Namen des Kontos",
        "core.page.nothing": "Die Seite enthält keinen Text zum Speichern.",
        "core.page.left_out": (
            "Ausgelassene Seiten werden nie geholt, und das Framework umgeht nichts: Öffne ihre Adressen selbst. Um "
            "eine in der Wissensbasis zu behalten, speichere sie als PDF oder HTML und füge die Datei im Fenster "
            "Wissensquellen hinzu: Sie bleibt privat auf diesem Computer und wird nie geteilt."),
        "core.image.login": (
            "Die Registry verlangt eine Anmeldung, um dieses Image zu lesen; das Framework benutzt deine "
            "Zugangsdaten für Registrys nie."),
        "core.image.next_login": (
            "Melde dich mit „{login}“ auf der Kommandozeile dieses Computers an und gib das Image als "
            "image@sha256:... an (zum Beispiel aus „{inspect}“)."),
    },
}
