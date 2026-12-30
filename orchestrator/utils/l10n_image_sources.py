#!/usr/bin/env python3
"""
The build container image (Core/build_image.py: where each source comes from, import and export), the preload of an
offline build (Core/build_preload.py, toolbox_preload.py, image_packages.py) and the runtime layer's state
(Core/runtime_layer.py), in English and German. Sentences of utils/said.py: a window reads them in its own language,
the command line and an AI in English.
"""

TEXTS = {
    "en": {
        "imgs.downloads": "downloads from {host}",
        "imgs.downloads.preload": "from the build's preload",
        "imgs.url.empty": "it is empty",
        "imgs.apt": "apt packages",
        "imgs.pip": "pip packages",
        "imgs.line": "{label}: {state}",
        "imgs.line.how": "{text} - {how}",
        "imgs.line.detail": "{text} ({detail})",
        "imgs.local": "local",
        "imgs.not_local": "NOT local",
        "imgs.reason.public": "it is on the internet",
        "imgs.reason.vpn": "it is reached through a VPN that is not your own",
        "imgs.reason.unresolved": "its name could not be resolved",
        "imgs.reason.no_host": "it names no host",
        "imgs.reason.not_checked": "it was not checked",
        "imgs.reason.metadata": "it is a metadata service",
        "imgs.reason.other": "it is not in your own network",
        "imgs.llama.how": (
            "set a mirror in your own network as the llama.cpp repository override, or import the pinned llama.cpp "
            "source from a file (the local runtime's source bundle)"),
        "imgs.llama.no_arg": "the target's Dockerfile takes no local copy (ARG LLAMA_CPP_SOURCE); {how}",
        "imgs.or": "{first} or {second}",
        "imgs.stop.item": "({n}) {label}: {how}",
        "imgs.its_base": "its base image",
        "imgs.next.engine": "Start the framework fully (the health check shows why it is not).",
        "imgs.next.docker": "Start Docker.",
        "imgs.next.targets": "List the targets and pick one.",
        "imgs.stop.one": (
            "Offline mode is on, and the image of the target {target} for these settings is not on this computer. "
            "Building it offline needs every source on this computer or in your own network, and {count} is not: "
            "{missing}. Its base images: {bases}. Provide what is missing and start the build again: the build's "
            "preload brings what a computer with a network can fetch for it (the person starts the build themselves, "
            "which offers its preload scripts), or import a build container image exported on another computer. "
            "Start this build once with offline mode off; later builds with the same settings use that image "
            "offline. An image built before the framework also recorded the modules and scripts copied into it is "
            "not reused (it may hold older copies of them)."),
        "imgs.stop.more": (
            "Offline mode is on, and the image of the target {target} for these settings is not on this computer. "
            "Building it offline needs every source on this computer or in your own network, and {count} are not: "
            "{missing}. Its base images: {bases}. Provide what is missing and start the build again: the build's "
            "preload brings what a computer with a network can fetch for it (the person starts the build themselves, "
            "which offers its preload scripts), or import a build container image exported on another computer. "
            "Start this build once with offline mode off; later builds with the same settings use that image "
            "offline. An image built before the framework also recorded the modules and scripts copied into it is "
            "not reused (it may hold older copies of them)."),
        "imgs.url.secret":
            "it carries a user name, password or token, which a build argument would show in the image's history",
        "imgs.url.form": "it is not a plain http or https address (host, optional port and path; no query)",
        "imgs.own": "{host} is in your own network or on this computer",
        "imgs.base": "base image {ref}",
        "imgs.base.arg": "the Dockerfile names it through a build argument without a default; write the image out",
        "imgs.base.unchecked": "Docker is not available, so it cannot be checked",
        "imgs.base.here": "on this computer",
        "imgs.base.mirror": "pulled through the Docker daemon's registry mirror in your own network",
        "imgs.base.registry": "pulled from the registry in your own network",
        "imgs.base.how": (
            "bring it onto this computer while online or from a file (the build's preload), use a registry or a "
            "registry mirror in your own network, or import the whole build container image"),
        "imgs.mirror": "a registry mirror of the Docker daemon",
        "imgs.mirror.how": (
            "the Docker daemon would pull through it; remove it from the daemon's settings or use one in your own "
            "network"),
        "imgs.llama": "llama.cpp source (the pinned commit)",
        "imgs.llama.unusable": (
            "the llama.cpp repository override you set is not usable for the image (only an https address without a "
            "user name, password, token or query is), so the image would fetch llama.cpp from GitHub; set an https "
            "mirror in your own network"),
        "imgs.llama.what": "the llama.cpp repository override (LLAMA_CPP_REPO_OVERRIDE)",
        "imgs.llama.mirror": "from the repository mirror you set in your own network",
        "imgs.llama.not_local": (
            "the repository mirror you set is not local: {words}; set a mirror in your own network as the llama.cpp "
            "repository override"),
        "imgs.llama.copy": "the verified local copy of the pinned commit on this computer",
        "imgs.llama.fetched": "it would be fetched from the llama.cpp repository on GitHub",
        "imgs.set.how": (
            "set a mirror or cache in your own network (the person's setting {names}), or import the whole build "
            "container image"),
        "imgs.set.no_arg":
            "the target's Dockerfile takes no {arg}; its maintainer adds ARG {arg} (see the module developer guide)",
        "imgs.set.unusable": "the setting {setting} is not usable: {why}",
        "imgs.set.what": "the {label} you set ({setting})",
        "imgs.set.not_local": "the address you set ({setting}) is not local: {words}",
        "imgs.set.local": "through the mirror or cache you set ({setting})",
        "imgs.downloads.own": "in your own network",
        "imgs.downloads.how": (
            "the Dockerfile fetches from this address at build time; put it in your own network or import the whole "
            "build container image"),
        "imgs.manager": "packages through {name}",
        "imgs.manager.how": (
            "an offline build fetches packages only through apt and pip mirrors you set; this package manager would "
            "fetch from the internet: import the whole build container image, or build it once with offline mode off"),
        "imgs.pip.preload": "from the build's preload (pip installs only from it)",
        "imgs.apt.preload":
            "from the build's preload (apt installs only from its file repository, signed by the pinned archive keys)",
        "imgs.files.registry": "files taken from the source image {image}",
        "imgs.files.how": "take them while online once, or bring them with the build's preload",
        "imgs.no_engine": "The framework's build engine is not available.",
        "imgs.no_target": "There is no target {target}.",
        "imgs.no_docker": "Docker is not available on this computer.",
        "imgs.none": "There is no build container image of the target {target} on this computer.",
        "imgs.exists": "The file or its sha256 file exists already; nothing is replaced.",
        "imgs.next.name": "Choose another file name.",
        "imgs.no_folder": "The folder of the file does not exist.",
        "imgs.next.folder": "Choose an existing folder.",
        "imgs.not_one": "The file must hold exactly one image (a docker save of one build container image).",
        "imgs.no_archive": "The file is not an image archive: {why}",
        "imgs.next.exported": "Choose the file the export wrote.",
        "imgs.index.none": "index.json lists no image",
        "imgs.index.form": "index.json is not an image index",
        "imgs.index.more": "index.json lists more than one image",
        "imgs.index.other": "index.json names another image than manifest.json",
        "imgs.index.digest": "an image index entry has no sha256 digest",
        "imgs.json.big": "{name} is not a small file",
        "imgs.no_sha": (
            "No sha256 to check the file against: give it, or keep the .sha256 file the export wrote next to the "
            "image file."),
        "imgs.sha_form": "The sha256 must be 64 hexadecimal characters.",
        "imgs.next.sha": "Give the sha256 the export wrote.",
        "imgs.sha_other": (
            "The file does not match its sha256 (expected {wanted}..., the file has {actual}...): it is damaged or "
            "another file; nothing was loaded."),
        "imgs.next.copy": "Copy the file again from the computer that exported it.",
        "imgs.no_labels": (
            "The image carries no build container image labels of the framework ({label}, {inputs}); nothing was "
            "loaded."),
        "imgs.next.export": "Export a build container image with the framework.",
        "imgs.other_target": "The image is for the target {found}, not {target}; nothing was loaded.",
        "imgs.next.target_image": "Choose the image of this target.",
        "imgs.foreign_name": (
            "The image would also be named {names}, which is not a name of the framework's build container images of "
            "{target}; nothing was loaded."),
        "imgs.other_settings": (
            "The image of {target} was built from other settings than a build here uses (another target folder, "
            "Dockerfile, llama.cpp pin or build host CPU features), so a build here would not use it; nothing was "
            "loaded."),
        "imgs.next.same":
            "Export it again from a computer with the same target version and settings, or build it here.",
        "imgs.base.from": "it would be pulled from {host}",
        "imgs.pip.no_arg": (
            "the build's preload has the packages, but the target's Dockerfile takes no ARG PIP_FIND_LINKS and ARG "
            "PIP_NO_INDEX; {how}"),
        "imgs.apt.no_arg":
            "the build's preload has the packages, but the target's Dockerfile takes no ARG APT_PRELOAD; {how}",
        "imgs.files.file": "files taken from {image}",
        "imgs.files.a_file": "an image file",
        "imgs.files.give": (
            "give that file ({path:btn_bimg_image_file}), or bring them with the build's preload (its script's "
            "{option})"),
        "imgs.next.build": "Build the target once (online, or offline with every source local), or import its image.",
        "imgs.next.again": "Export the image again with the framework.",
        "imgs.no_file": "The file does not exist.",
        "imgs.next.file": "Choose the exported image file.",
        "imgs.json.missing": "{name} is missing",
        "imgs.json.config": "the image config",
        "imgs.recipe.archive": "{image}, which the script takes only from the file you give it with {option}",
        "imgs.take.file": "A file taken from {image} ({path}) is missing or not its pinned sha256.",
        "imgs.take.target": "The preload is for the target {found}, not {target}.",
        "imgs.take.platform": "The preload is for {found}, this computer is {here}.",
        "imgs.write.nothing": "Nothing a preload can bring is missing for this build: {why}.",
        "imgs.write.all_local": "every source is local",
        "imgs.take.download": "{name} in the preload is not the pinned file.",
        "imgs.take.name": "An image of the preload would be named {names}, not {name}; nothing was loaded.",
        "imgs.take.no_name": "nothing",
        "imgs.next.anew": "Make the preload anew with the scripts the framework wrote.",
        "imgs.next.path": "Give the path of the file.",
        "imgs.fetch.bases": "base images {names}",
        "imgs.fetch.llama": "llama.cpp at the pinned commit {commit}",
        "imgs.fetch.pip": "the build image's Python packages ({groups} group(s), Python {python})",
        "imgs.fetch.downloads": "pinned downloads {names}",
        "imgs.fetch.apt": (
            "the build image's distribution packages with their dependencies ({packages}; for {base} on {arch}, "
            "checked against the signed package lists)"),
        "imgs.fetch.for": "{parts} (for {platform})",
        "imgs.taken.bases": "base images loaded: {names}",
        "imgs.taken.downloads": "pinned downloads: {names}",
        "imgs.taken.apt": (
            "{count} distribution packages for the build image ({base}), checked against the distribution's signed "
            "package lists with the pinned archive keys"),
        "imgs.taken.apt.gpgv": (
            "{count} distribution packages for the build image ({base}), checked against the distribution's signed "
            "package lists with the pinned archive keys (and with gpgv)"),
        "imgs.taken.tools": (
            "the runtime layer's tools' sources kept (the builder's base image checked against its pinned digest, "
            "the pinned source tarballs{packages}): the next offline build makes busybox and setpriv from them "
            "without a network"),
        "imgs.taken.tools.packages":
            ", {count} distribution packages for the builder checked against the signed package lists",
        "imgs.apt.platform": "a build image for {platform} is not one whose packages the preload knows",
        "imgs.apt.unread": (
            "the Dockerfile's apt installs cannot be read for certain ({why}); use an apt mirror or cache in your "
            "own network"),
        "imgs.apt.base_unread": (
            "the base image {image} could not be read on this computer (what it is and has installed); bring it onto "
            "this computer first"),
        "imgs.missing": "{label}: {why}",
        "imgs.source.taken": (
            "{file} (sha256 {sha256}) checked; {files} file(s) taken from {images} into your cache (its layers read, "
            "nothing run or loaded; the rest of the image was discarded, the file itself is not kept)."),
        "imgs.source.other": (
            "{file} has the sha256 {sha256}, which is none of the image files the target names ({names}); nothing in "
            "it was read."),
        "imgs.source.give": (
            "Give that file ({path:btn_bimg_image_file}), or bring it with the build's preload (its script's "
            "{option})."),
        "imgs.apt.no_key": "The distribution packages of the preload hold no pinned archive key.",
        "imgs.apt.no_suite_line": "sources.txt of the preload has a line that is not a suite: {line}",
        "imgs.apt.unsigned": "Suite {number} of the preload is not signed by a pinned archive key.",
        "imgs.apt.no_suites": "The distribution packages of the preload name no suite.",
        "imgs.source.failed": "The files of the source image could not be taken: {why}",
        "imgs.next.digest":
            "Check the image's digest and the files' paths and sha256 in the target's template variables.",
        "imgs.source.needed": (
            "The files of {image} are not taken yet. It is published only as a file, which no build can fetch; "
            "nothing was started."),
        "imgs.source.personal": "They include files whose licence does not allow passing them on: they stay with you.",
        "imgs.source.no_file": "The image file does not exist.",
        "imgs.source.none": "The target {target} names no source image published as a file.",
        "imgs.next.vendor_file": "Give the file exactly as the vendor publishes it.",
        "imgs.next.file_paths": "Check the file and the files' paths and sha256 in the target's template variables.",
        "imgs.apt.no_preload_arg": (
            "the target's Dockerfile takes no ARG APT_PRELOAD (the file repository of the build's preload); use an "
            "apt mirror or cache in your own network"),
        "imgs.apt.nothing": "the Dockerfile names no package its apt installs would fetch",
        "imgs.apt.releases": "the stages' base images are of different releases",
        "imgs.apt.distribution": (
            "the base image is {name}, whose archive keys are not pinned; use an apt mirror or cache in your own "
            "network"),
        "imgs.pip.undeclared": (
            "pip packages: the target declares no build_preload in its target.yml; use a pip index in your own "
            "network (the build source setting build_pip_index)"),
        "imgs.downloads.unpinned":
            "{label}: the Dockerfile fetches it without a pinned size and sha256, so no preload carries it",
        "imgs.vendor": (
            "vendor file {name}: it may not be passed on, so no preload carries it; the build takes it from your own "
            "vendor store, where you put it under its licence"),
        "imgs.next.provide": (
            "Provide what is named in your own network, or import a build container image exported on a computer "
            "with a network."),
        "imgs.write.failed": "The preload scripts could not be written: {why}",
        "imgs.taken.head": "Preload of {target} checked (sha256 {sha256}) and taken in:",
        "imgs.taken.llama": "llama.cpp at the pinned commit in the source store",
        "imgs.taken.pip": "{count} Python packages for the build image",
        "imgs.taken.files": "{count} file(s) taken from source images",
        "imgs.taken.personal": (
            "It holds files whose licence does not allow passing them on: they stay with you (never share the "
            "archive)."),
        "imgs.taken.not_in": "Not in the preload (provide it otherwise): {item}",
        "imgs.take.extra_apt": "The preload holds distribution packages its recipe does not name.",
        "imgs.take.apt_base": (
            "The preload's distribution packages are for {distribution} {release} {arch}, not for the build image's "
            "base."),
        "imgs.take.no_apt": "The preload lacks the distribution packages its recipe names.",
        "imgs.take.apt_refused": "The preload's distribution packages were refused: {why}",
        "imgs.take.apt_lacks": "The preload's distribution packages lack {package}, which the Dockerfile installs.",
        "imgs.take.no_image": "An image of the preload is not a single image archive: {why}",
        "imgs.take.no_file": "The preload archive does not exist.",
        "imgs.next.archive": "Give the path of the archive the preload script wrote.",
        "imgs.take.refused": "The preload was refused: {why}",
        "imgs.next.copy_archive": "Copy the archive again, or make it anew with the scripts the framework wrote.",
        "imgs.next.own_preload": "Give the preload of this target.",
        "imgs.next.write": "Write the preload scripts on this computer and run them again.",
        "imgs.take.foreign": (
            "The preload was not made from a recipe the framework wrote on this computer for you; nothing was taken "
            "in."),
        "imgs.next.write_again": "Write the preload scripts on this computer again and run them.",
        "imgs.take.recipe": "The preload's recipe is not the one its manifest names.",
        "imgs.take.extra_image": "images.txt names an image the recipe does not: {line}",
        "imgs.take.no_base": "The preload lacks a base image its recipe names.",
        "imgs.take.no_llama": "The preload lacks llama.cpp, which its recipe names.",
        "imgs.take.no_engine": "The container engine is not available, so the base images cannot be loaded.",
        "imgs.next.engine_start": "Start Docker or Podman and take the preload in again.",
        "imgs.take.other_llama": "The preload's llama.cpp is another commit than this framework pins.",
        "imgs.take.llama_refused": "llama.cpp of the preload was refused: {why}",
        "imgs.no_state": "The person's state folder is not known.",
        "imgs.dockerfile.source": "the Dockerfile adds a package source of its own",
        "imgs.dockerfile.changes": "`{tool} {command}` changes packages a preload cannot bring",
        "imgs.dockerfile.condition": "an install runs under a condition this reader cannot evaluate",
        "imgs.dockerfile.option": "the install takes the option {option}",
        "imgs.dockerfile.word": "the install names {word}, whose value is not known before the build",
        "imgs.dockerfile.name": "{package} is not a package name by Debian's rules",
        "imgs.dockerfile.twice": "{package} twice with other versions",
        "imgs.dockerfile.base": "the stage's base image is named through a build argument without a default",
        "imgs.dockerfile.run": "a RUN line could not be read ({why})",
        "imgs.tools": "the runtime layer's tools",
        "imgs.tools.what": (
            "the runtime layer's tools' sources (the builder's base image {base} by its pinned digest, "
            "{files}{packages}), from which this computer builds busybox and setpriv without a network"),
        "imgs.tools.packages": " and the builder's distribution packages {names} with their dependencies",
        "imgs.tools.extra": "The preload holds the runtime layer's tools' sources, which its recipe does not name.",
        "imgs.tools.none": "The preload lacks the runtime layer's tools' sources, which its recipe names.",
        "imgs.tools.other":
            "The preload's recipe names other sources of the runtime layer's tools than this installation pins.",
        "imgs.tools.base": "The builder's base image in the preload was refused: {why}.",
        "imgs.tools.file": "{name} in the preload is missing or not the pinned file.",
        "imgs.tools.folder": "The preload's folder of the runtime layer's tools holds files its recipe does not name.",
        "imgs.layer.no_prebuilt": (
            "No release of llmcf-setpriv is pinned for this computer yet (no release yet): a prebuilt setpriv comes "
            "only as the framework's own Rust program llmcf-setpriv from a release of this project built by its CI, "
            "never as util-linux setpriv. So the way 'fetch' cannot make the runtime layer's tools. Use the way "
            "'build' (setting runtime_layer_toolbox 'build', the default) or 'build-rust': the framework builds "
            "busybox and setpriv itself from pinned sources."),
        "imgs.layer.intact": "The framework's runtime layer is intact: every file matches the shipped copy.",
        "imgs.layer.missing": "The framework's runtime layer is not assembled yet; the next build assembles it.",
        "imgs.layer.earlier": (
            "The framework's runtime layer is the one version {version} of the framework assembled ({names} changed "
            "with the update); the next build assembles it again from the shipped copy."),
        "imgs.layer.changed": (
            "The framework's runtime layer was changed ({names}); builds are refused until it is restored from the "
            "shipped copy."),
        "imgs.layer.shipped_changed": (
            "The framework's own shipped copy of the runtime layer does not match its manifest ({names}); builds are "
            "refused. Install the framework again."),
        "imgs.layer.no_toolbox":
            "The runtime layer's tools (a static busybox and a static setpriv) are not on this computer yet.",
        "imgs.layer.toolbox_changed": (
            "The runtime layer's tools changed since they were made ({names}); builds are refused until they are "
            "made again."),
        "imgs.layer.unprotected": (
            "End folder unprotected: this host's mounts keep no owner or mode (Docker Desktop on Windows or macOS, "
            "or the build sandbox is off), so the build counts as done by the container's exit status and its "
            "inspect check only."),
        "imgs.layer.protected": "End folder protected: only the stage runner could write the end record.",
        "imgs.layer.other": "1 other file",
        "imgs.layer.others": "{count} other files",
        "imgs.layer.no_way": "'{way}' is no way of making the runtime layer's tools; the ways are {ways}.",
        "imgs.layer.not_saved": "The choice could not be saved in the framework's settings; it stays as it was.",
        "imgs.plan.item": "- {text}",
    },
    "de": {
        "imgs.downloads": "Downloads von {host}",
        "imgs.downloads.preload": "aus dem Preload des Builds",
        "imgs.url.empty": "sie ist leer",
        "imgs.apt": "apt-Pakete",
        "imgs.pip": "pip-Pakete",
        "imgs.line": "{label}: {state}",
        "imgs.line.how": "{text} - {how}",
        "imgs.line.detail": "{text} ({detail})",
        "imgs.local": "lokal",
        "imgs.not_local": "NICHT lokal",
        "imgs.reason.public": "sie liegt im Internet",
        "imgs.reason.vpn": "sie wird über ein VPN erreicht, das nicht dein eigenes ist",
        "imgs.reason.unresolved": "ihr Name ließ sich nicht auflösen",
        "imgs.reason.no_host": "sie nennt keinen Host",
        "imgs.reason.not_checked": "sie wurde nicht geprüft",
        "imgs.reason.metadata": "sie ist ein Metadaten-Dienst",
        "imgs.reason.other": "sie liegt nicht in deinem eigenen Netz",
        "imgs.llama.how": (
            "trag einen Spiegel in deinem eigenen Netz als eigene llama.cpp-Repository-Adresse ein oder importiere "
            "den gepinnten llama.cpp-Quelltext aus einer Datei (das Quell-Bundle der lokalen Runtime)"),
        "imgs.llama.no_arg": "das Dockerfile des Targets nimmt keine lokale Kopie an (ARG LLAMA_CPP_SOURCE); {how}",
        "imgs.or": "{first} oder {second}",
        "imgs.stop.item": "({n}) {label}: {how}",
        "imgs.its_base": "sein Basis-Image",
        "imgs.next.engine": "Starte das Framework vollständig (der Gesundheitscheck zeigt, warum es das nicht ist).",
        "imgs.next.docker": "Starte Docker.",
        "imgs.next.targets": "Lass dir die Targets anzeigen und wähle eins aus.",
        "imgs.stop.one": (
            "Der Offline-Modus ist an, und das Image des Targets {target} für diese Einstellungen ist nicht auf "
            "diesem Computer. Um es offline zu bauen, muss jede Quelle auf diesem Computer oder in deinem eigenen "
            "Netz liegen, und {count} tut es nicht: {missing}. Seine Basis-Images: {bases}. Stell bereit, was fehlt, "
            "und starte den Build noch einmal: Das Preload des Builds bringt, was ein Computer mit Netz dafür holen "
            "kann (startest du den Build selbst, bietet er dir die Preload-Skripte an), oder importiere ein "
            "Build-Container-Image, das auf einem anderen Computer exportiert wurde. Starte diesen Build einmal mit "
            "ausgeschaltetem Offline-Modus; spätere Builds mit denselben Einstellungen nutzen dieses Image offline. "
            "Ein Image von vor der Zeit, als das Framework auch die hineinkopierten Module und Skripte vermerkte, "
            "wird nicht wiederverwendet (es kann ältere Kopien davon enthalten)."),
        "imgs.stop.more": (
            "Der Offline-Modus ist an, und das Image des Targets {target} für diese Einstellungen ist nicht auf "
            "diesem Computer. Um es offline zu bauen, muss jede Quelle auf diesem Computer oder in deinem eigenen "
            "Netz liegen, und {count} tun es nicht: {missing}. Seine Basis-Images: {bases}. Stell bereit, was fehlt, "
            "und starte den Build noch einmal: Das Preload des Builds bringt, was ein Computer mit Netz dafür holen "
            "kann (startest du den Build selbst, bietet er dir die Preload-Skripte an), oder importiere ein "
            "Build-Container-Image, das auf einem anderen Computer exportiert wurde. Starte diesen Build einmal mit "
            "ausgeschaltetem Offline-Modus; spätere Builds mit denselben Einstellungen nutzen dieses Image offline. "
            "Ein Image von vor der Zeit, als das Framework auch die hineinkopierten Module und Skripte vermerkte, "
            "wird nicht wiederverwendet (es kann ältere Kopien davon enthalten)."),
        "imgs.url.secret": (
            "sie enthält einen Benutzernamen, ein Passwort oder ein Token, das als Build-Argument in der Historie "
            "des Images stünde"),
        "imgs.url.form":
            "sie ist keine einfache http- oder https-Adresse (Host, Port und Pfad nach Wunsch; keine Abfrage)",
        "imgs.own": "{host} liegt in deinem eigenen Netz oder auf diesem Computer",
        "imgs.base": "Basis-Image {ref}",
        "imgs.base.arg": "das Dockerfile nennt es über ein Build-Argument ohne Vorgabe; schreib das Image aus",
        "imgs.base.unchecked": "Docker ist nicht verfügbar, deshalb lässt es sich nicht prüfen",
        "imgs.base.here": "auf diesem Computer",
        "imgs.base.mirror": "über den Registry-Spiegel des Docker-Daemons in deinem eigenen Netz geholt",
        "imgs.base.registry": "aus der Registry in deinem eigenen Netz geholt",
        "imgs.base.how": (
            "bring es auf diesen Computer, solange er online ist, oder aus einer Datei (das Preload des Builds), "
            "nutze eine Registry oder einen Registry-Spiegel in deinem eigenen Netz oder importiere das ganze "
            "Build-Container-Image"),
        "imgs.mirror": "ein Registry-Spiegel des Docker-Daemons",
        "imgs.mirror.how": (
            "der Docker-Daemon würde darüber holen; entferne ihn aus den Einstellungen des Daemons oder nutze einen "
            "in deinem eigenen Netz"),
        "imgs.llama": "llama.cpp-Quelltext (der gepinnte Commit)",
        "imgs.llama.unusable": (
            "deine eigene llama.cpp-Repository-Adresse taugt nicht für das Image (nur eine https-Adresse ohne "
            "Benutzernamen, Passwort, Token oder Abfrage tut es), deshalb würde das Image llama.cpp von GitHub "
            "holen; trag einen https-Spiegel in deinem eigenen Netz ein"),
        "imgs.llama.what": "deine eigene llama.cpp-Repository-Adresse (LLAMA_CPP_REPO_OVERRIDE)",
        "imgs.llama.mirror": "vom Repository-Spiegel, den du in deinem eigenen Netz eingetragen hast",
        "imgs.llama.not_local": (
            "der eingetragene Repository-Spiegel ist nicht lokal: {words}; trag einen Spiegel in deinem eigenen Netz "
            "als eigene llama.cpp-Repository-Adresse ein"),
        "imgs.llama.copy": "die geprüfte lokale Kopie des gepinnten Commits auf diesem Computer",
        "imgs.llama.fetched": "er würde vom llama.cpp-Repository auf GitHub geholt",
        "imgs.set.how": (
            "trag einen Spiegel oder Cache in deinem eigenen Netz ein (Einstellung {names}) oder importiere das "
            "ganze Build-Container-Image"),
        "imgs.set.no_arg": (
            "das Dockerfile des Targets nimmt kein {arg} an; wer es pflegt, ergänzt ARG {arg} (siehe Handbuch für "
            "Modul-Entwickler)"),
        "imgs.set.unusable": "die Einstellung {setting} ist nicht nutzbar: {why}",
        "imgs.set.what": "{label} aus deiner Einstellung {setting}",
        "imgs.set.not_local": "die eingetragene Adresse ({setting}) ist nicht lokal: {words}",
        "imgs.set.local": "über den eingetragenen Spiegel oder Cache ({setting})",
        "imgs.downloads.own": "in deinem eigenen Netz",
        "imgs.downloads.how": (
            "das Dockerfile holt beim Bauen von dieser Adresse; stell sie in deinem eigenen Netz bereit oder "
            "importiere das ganze Build-Container-Image"),
        "imgs.manager": "Pakete über {name}",
        "imgs.manager.how": (
            "ein Offline-Build holt Pakete nur über apt- und pip-Spiegel, die du einträgst; dieser Paketmanager "
            "würde aus dem Internet holen: importiere das ganze Build-Container-Image oder bau es einmal mit "
            "ausgeschaltetem Offline-Modus"),
        "imgs.pip.preload": "aus dem Preload des Builds (pip installiert nur daraus)",
        "imgs.apt.preload": (
            "aus dem Preload des Builds (apt installiert nur aus dessen Datei-Repository, das mit den gepinnten "
            "Archivschlüsseln signiert ist)"),
        "imgs.files.registry": "Dateien aus dem Quell-Image {image}",
        "imgs.files.how": "nimm sie einmal auf, solange du online bist, oder bring sie mit dem Preload des Builds",
        "imgs.no_engine": "Die Build-Engine des Frameworks ist nicht verfügbar.",
        "imgs.no_target": "Ein Target {target} gibt es nicht.",
        "imgs.no_docker": "Docker ist auf diesem Computer nicht verfügbar.",
        "imgs.none": "Auf diesem Computer ist kein Build-Container-Image des Targets {target}.",
        "imgs.exists": "Die Datei oder ihre sha256-Datei gibt es schon; nichts wird ersetzt.",
        "imgs.next.name": "Wähle einen anderen Dateinamen.",
        "imgs.no_folder": "Den Ordner der Datei gibt es nicht.",
        "imgs.next.folder": "Wähle einen vorhandenen Ordner.",
        "imgs.not_one": "Die Datei muss genau ein Image enthalten (ein docker save eines Build-Container-Images).",
        "imgs.no_archive": "Die Datei ist kein Image-Archiv: {why}",
        "imgs.next.exported": "Wähle die Datei, die der Export geschrieben hat.",
        "imgs.index.none": "index.json nennt kein Image",
        "imgs.index.form": "index.json ist kein Image-Index",
        "imgs.index.more": "index.json nennt mehr als ein Image",
        "imgs.index.other": "index.json nennt ein anderes Image als manifest.json",
        "imgs.index.digest": "ein Eintrag des Image-Index hat keinen sha256-Digest",
        "imgs.json.big": "{name} ist keine kleine Datei",
        "imgs.no_sha": (
            "Es fehlt ein sha256, gegen den die Datei geprüft wird: Gib ihn an oder lass die .sha256-Datei des "
            "Exports neben der Image-Datei."),
        "imgs.sha_form": "Der sha256 muss aus 64 Hexadezimalzeichen bestehen.",
        "imgs.next.sha": "Gib den sha256 an, den der Export geschrieben hat.",
        "imgs.sha_other": (
            "Die Datei passt nicht zu ihrem sha256 (erwartet {wanted}..., die Datei hat {actual}...): Sie ist "
            "beschädigt oder eine andere; nichts wurde geladen."),
        "imgs.next.copy": "Kopiere die Datei noch einmal von dem Computer, der sie exportiert hat.",
        "imgs.no_labels": (
            "Das Image trägt keine Kennzeichen eines Build-Container-Images des Frameworks ({label}, {inputs}); "
            "nichts wurde geladen."),
        "imgs.next.export": "Exportiere ein Build-Container-Image mit dem Framework.",
        "imgs.other_target": "Das Image ist für das Target {found}, nicht für {target}; nichts wurde geladen.",
        "imgs.next.target_image": "Wähle das Image dieses Targets.",
        "imgs.foreign_name": (
            "Das Image hieße auch {names}, und das ist kein Name der Build-Container-Images des Frameworks für "
            "{target}; nichts wurde geladen."),
        "imgs.other_settings": (
            "Das Image von {target} entstand mit anderen Einstellungen, als ein Build hier sie benutzt (anderer "
            "Target-Ordner, anderes Dockerfile, anderer llama.cpp-Pin oder andere CPU-Merkmale des Build-Computers), "
            "deshalb würde ein Build hier es nicht benutzen; nichts wurde geladen."),
        "imgs.next.same": (
            "Exportiere es noch einmal von einem Computer mit derselben Version des Targets und denselben "
            "Einstellungen oder bau es hier."),
        "imgs.base.from": "es würde von {host} geholt",
        "imgs.pip.no_arg": (
            "das Preload des Builds hat die Pakete, aber das Dockerfile des Targets nimmt kein ARG PIP_FIND_LINKS "
            "und kein ARG PIP_NO_INDEX an; {how}"),
        "imgs.apt.no_arg": (
            "das Preload des Builds hat die Pakete, aber das Dockerfile des Targets nimmt kein ARG APT_PRELOAD an; "
            "{how}"),
        "imgs.files.file": "Dateien aus {image}",
        "imgs.files.a_file": "einer Image-Datei",
        "imgs.files.give": (
            "gib diese Datei an ({path:btn_bimg_image_file}) oder bring sie mit dem Preload des Builds (Option "
            "{option} seines Skripts)"),
        "imgs.next.build":
            "Bau das Target einmal (online, oder offline mit lauter lokalen Quellen) oder importiere sein Image.",
        "imgs.next.again": "Exportiere das Image noch einmal mit dem Framework.",
        "imgs.no_file": "Die Datei gibt es nicht.",
        "imgs.next.file": "Wähle die exportierte Image-Datei.",
        "imgs.json.missing": "{name} fehlt",
        "imgs.json.config": "die Konfiguration des Images",
        "imgs.recipe.archive": "{image}, das das Skript nur aus der Datei nimmt, die du ihm mit {option} angibst",
        "imgs.take.file": "Eine Datei aus {image} ({path}) fehlt oder hat nicht ihren gepinnten sha256.",
        "imgs.take.target": "Das Preload ist für das Target {found}, nicht für {target}.",
        "imgs.take.platform": "Das Preload ist für {found}, dieser Computer ist {here}.",
        "imgs.write.nothing": "Diesem Build fehlt nichts, was ein Preload bringen kann: {why}.",
        "imgs.write.all_local": "jede Quelle ist lokal",
        "imgs.take.download": "{name} im Preload ist nicht die gepinnte Datei.",
        "imgs.take.name": "Ein Image des Preloads hieße {names}, nicht {name}; nichts wurde geladen.",
        "imgs.take.no_name": "nichts",
        "imgs.next.anew": "Erstelle das Preload neu mit den Skripten, die das Framework geschrieben hat.",
        "imgs.next.path": "Gib den Pfad der Datei an.",
        "imgs.fetch.bases": "die Basis-Images {names}",
        "imgs.fetch.llama": "llama.cpp beim gepinnten Commit {commit}",
        "imgs.fetch.pip": "die Python-Pakete des Build-Images ({groups} Gruppe(n), Python {python})",
        "imgs.fetch.downloads": "die gepinnten Downloads {names}",
        "imgs.fetch.apt": (
            "die Distributions-Pakete des Build-Images mit ihren Abhängigkeiten ({packages}; für {base} auf {arch}, "
            "gegen die signierten Paketlisten geprüft)"),
        "imgs.fetch.for": "{parts} (für {platform})",
        "imgs.taken.bases": "geladene Basis-Images: {names}",
        "imgs.taken.downloads": "gepinnte Downloads: {names}",
        "imgs.taken.apt": (
            "{count} Distributions-Pakete für das Build-Image ({base}), mit den gepinnten Archivschlüsseln gegen die "
            "signierten Paketlisten der Distribution geprüft"),
        "imgs.taken.apt.gpgv": (
            "{count} Distributions-Pakete für das Build-Image ({base}), mit den gepinnten Archivschlüsseln (und mit "
            "gpgv) gegen die signierten Paketlisten der Distribution geprüft"),
        "imgs.taken.tools": (
            "die Quellen für die Werkzeuge der Laufzeit-Schicht aufgehoben (das Basis-Image des Builders gegen "
            "seinen gepinnten Digest geprüft, die gepinnten Quell-Archive{packages}): Der nächste Offline-Build baut "
            "daraus busybox und setpriv ohne Netz"),
        "imgs.taken.tools.packages":
            ", {count} Distributions-Pakete für den Builder, gegen die signierten Paketlisten geprüft",
        "imgs.apt.platform": "die Pakete eines Build-Images für {platform} kennt das Preload nicht",
        "imgs.apt.unread": (
            "die apt-Installationen des Dockerfiles lassen sich nicht sicher lesen ({why}); nutze einen apt-Spiegel "
            "oder -Cache in deinem eigenen Netz"),
        "imgs.apt.base_unread": (
            "das Basis-Image {image} ließ sich auf diesem Computer nicht lesen (was es ist und was darin installiert "
            "ist); bring es zuerst auf diesen Computer"),
        "imgs.missing": "{label}: {why}",
        "imgs.source.taken": (
            "{file} (sha256 {sha256}) geprüft; {files} Datei(en) aus {images} in deinen Cache genommen (seine "
            "Schichten gelesen, nichts ausgeführt oder geladen; der Rest des Images wurde verworfen, die Datei "
            "selbst wird nicht aufgehoben)."),
        "imgs.source.other": (
            "{file} hat den sha256 {sha256}, und das ist keine der Image-Dateien, die das Target nennt ({names}); "
            "nichts darin wurde gelesen."),
        "imgs.source.give": (
            "Gib diese Datei an ({path:btn_bimg_image_file}) oder bring sie mit dem Preload des Builds (Option "
            "{option} seines Skripts)."),
        "imgs.apt.no_key": "Die Distributions-Pakete des Preloads enthalten keinen gepinnten Archivschlüssel.",
        "imgs.apt.no_suite_line": "sources.txt des Preloads hat eine Zeile, die keine Suite ist: {line}",
        "imgs.apt.unsigned": "Suite {number} des Preloads ist nicht mit einem gepinnten Archivschlüssel signiert.",
        "imgs.apt.no_suites": "Die Distributions-Pakete des Preloads nennen keine Suite.",
        "imgs.source.failed": "Die Dateien des Quell-Images ließen sich nicht herausnehmen: {why}",
        "imgs.next.digest":
            "Prüfe den Digest des Images sowie Pfade und sha256 der Dateien in den Template-Variablen des Targets.",
        "imgs.source.needed": (
            "Die Dateien von {image} sind noch nicht aufgenommen. Es ist nur als Datei veröffentlicht, die kein "
            "Build holen kann; nichts wurde gestartet."),
        "imgs.source.personal":
            "Darunter sind Dateien, deren Lizenz das Weitergeben nicht erlaubt: Sie bleiben bei dir.",
        "imgs.source.no_file": "Die Image-Datei gibt es nicht.",
        "imgs.source.none": "Das Target {target} nennt kein Quell-Image, das als Datei veröffentlicht ist.",
        "imgs.next.vendor_file": "Gib die Datei genau so an, wie der Hersteller sie veröffentlicht.",
        "imgs.next.file_paths":
            "Prüfe die Datei sowie Pfade und sha256 der Dateien in den Template-Variablen des Targets.",
        "imgs.apt.no_preload_arg": (
            "das Dockerfile des Targets nimmt kein ARG APT_PRELOAD an (das Datei-Repository aus dem Preload des "
            "Builds); nutze einen apt-Spiegel oder -Cache in deinem eigenen Netz"),
        "imgs.apt.nothing": "das Dockerfile nennt kein Paket, das seine apt-Installationen holen würden",
        "imgs.apt.releases": "die Basis-Images der Stufen haben verschiedene Releases",
        "imgs.apt.distribution": (
            "das Basis-Image ist {name}, dessen Archivschlüssel nicht gepinnt sind; nutze einen apt-Spiegel oder "
            "-Cache in deinem eigenen Netz"),
        "imgs.pip.undeclared": (
            "pip-Pakete: Das Target nennt in seiner target.yml kein build_preload; nutze einen pip-Index in deinem "
            "eigenen Netz (die Einstellung build_pip_index)"),
        "imgs.downloads.unpinned":
            "{label}: Das Dockerfile holt sie ohne gepinnte Größe und sha256, deshalb enthält kein Preload sie",
        "imgs.vendor": (
            "Hersteller-Datei {name}: Sie darf nicht weitergegeben werden, deshalb enthält kein Preload sie; der "
            "Build nimmt sie aus deinem eigenen Bestand an Hersteller-Dateien, in den du sie unter ihrer Lizenz "
            "gelegt hast"),
        "imgs.next.provide": (
            "Stell das Genannte in deinem eigenen Netz bereit oder importiere ein Build-Container-Image, das auf "
            "einem Computer mit Netz exportiert wurde."),
        "imgs.write.failed": "Die Preload-Skripte ließen sich nicht schreiben: {why}",
        "imgs.taken.head": "Preload von {target} geprüft (sha256 {sha256}) und aufgenommen:",
        "imgs.taken.llama": "llama.cpp beim gepinnten Commit im Quellbestand",
        "imgs.taken.pip": "{count} Python-Pakete für das Build-Image",
        "imgs.taken.files": "{count} Datei(en) aus Quell-Images",
        "imgs.taken.personal": (
            "Es enthält Dateien, deren Lizenz das Weitergeben nicht erlaubt: Sie bleiben bei dir (gib das Archiv nie "
            "weiter)."),
        "imgs.taken.not_in": "Nicht im Preload (anders bereitstellen): {item}",
        "imgs.take.extra_apt": "Das Preload enthält Distributions-Pakete, die sein Rezept nicht nennt.",
        "imgs.take.apt_base": (
            "Die Distributions-Pakete des Preloads sind für {distribution} {release} {arch}, nicht für die Basis des "
            "Build-Images."),
        "imgs.take.no_apt": "Dem Preload fehlen die Distributions-Pakete, die sein Rezept nennt.",
        "imgs.take.apt_refused": "Die Distributions-Pakete des Preloads wurden abgelehnt: {why}",
        "imgs.take.apt_lacks":
            "Den Distributions-Paketen des Preloads fehlt {package}, das das Dockerfile installiert.",
        "imgs.take.no_image": "Ein Image des Preloads ist kein einzelnes Image-Archiv: {why}",
        "imgs.take.no_file": "Das Preload-Archiv gibt es nicht.",
        "imgs.next.archive": "Gib den Pfad des Archivs an, das das Preload-Skript geschrieben hat.",
        "imgs.take.refused": "Das Preload wurde abgelehnt: {why}",
        "imgs.next.copy_archive":
            "Kopiere das Archiv noch einmal oder erstelle es neu mit den Skripten, die das Framework geschrieben hat.",
        "imgs.next.own_preload": "Gib das Preload dieses Targets an.",
        "imgs.next.write": "Schreib die Preload-Skripte auf diesem Computer und führ sie noch einmal aus.",
        "imgs.take.foreign": (
            "Das Preload stammt nicht von einem Rezept, das das Framework auf diesem Computer für dich geschrieben "
            "hat; nichts wurde aufgenommen."),
        "imgs.next.write_again": "Schreib die Preload-Skripte auf diesem Computer noch einmal und führ sie aus.",
        "imgs.take.recipe": "Das Rezept des Preloads ist nicht das, das sein Manifest nennt.",
        "imgs.take.extra_image": "images.txt nennt ein Image, das das Rezept nicht nennt: {line}",
        "imgs.take.no_base": "Dem Preload fehlt ein Basis-Image, das sein Rezept nennt.",
        "imgs.take.no_llama": "Dem Preload fehlt llama.cpp, das sein Rezept nennt.",
        "imgs.take.no_engine":
            "Die Container-Engine ist nicht verfügbar, deshalb lassen sich die Basis-Images nicht laden.",
        "imgs.next.engine_start": "Starte Docker oder Podman und nimm das Preload noch einmal auf.",
        "imgs.take.other_llama": "Das llama.cpp des Preloads hat einen anderen Commit, als dieses Framework pinnt.",
        "imgs.take.llama_refused": "Das llama.cpp des Preloads wurde abgelehnt: {why}",
        "imgs.no_state": "Der Zustandsordner der Person ist nicht bekannt.",
        "imgs.dockerfile.source": "das Dockerfile fügt eine eigene Paketquelle hinzu",
        "imgs.dockerfile.changes": "`{tool} {command}` ändert Pakete, was ein Preload nicht bringen kann",
        "imgs.dockerfile.condition":
            "eine Installation läuft unter einer Bedingung, die sich hier nicht auswerten lässt",
        "imgs.dockerfile.option": "die Installation nutzt die Option {option}",
        "imgs.dockerfile.word": "die Installation nennt {word}, dessen Wert vor dem Build nicht bekannt ist",
        "imgs.dockerfile.name": "{package} ist nach Debians Regeln kein Paketname",
        "imgs.dockerfile.twice": "{package} zweimal mit verschiedenen Versionen",
        "imgs.dockerfile.base": "das Basis-Image der Stufe wird über ein Build-Argument ohne Vorgabe genannt",
        "imgs.dockerfile.run": "eine RUN-Zeile ließ sich nicht lesen ({why})",
        "imgs.tools": "die Werkzeuge der Laufzeit-Schicht",
        "imgs.tools.what": (
            "die Quellen für die Werkzeuge der Laufzeit-Schicht (das Basis-Image {base} des Builders über seinen "
            "gepinnten Digest, {files}{packages}), aus denen dieser Computer busybox und setpriv ohne Netz baut"),
        "imgs.tools.packages": " und die Distributions-Pakete {names} des Builders mit ihren Abhängigkeiten",
        "imgs.tools.extra":
            "Das Preload enthält Quellen für die Werkzeuge der Laufzeit-Schicht, die sein Rezept nicht nennt.",
        "imgs.tools.none":
            "Dem Preload fehlen die Quellen für die Werkzeuge der Laufzeit-Schicht, die sein Rezept nennt.",
        "imgs.tools.other": (
            "Das Rezept des Preloads nennt andere Quellen für die Werkzeuge der Laufzeit-Schicht, als diese "
            "Installation pinnt."),
        "imgs.tools.base": "Das Basis-Image des Builders im Preload wurde abgelehnt: {why}.",
        "imgs.tools.file": "{name} im Preload fehlt oder ist nicht die gepinnte Datei.",
        "imgs.tools.folder": (
            "Der Ordner für die Werkzeuge der Laufzeit-Schicht im Preload enthält Dateien, die sein Rezept nicht "
            "nennt."),
        "imgs.layer.no_prebuilt": (
            "Für diesen Computer ist noch kein Release von llmcf-setpriv gepinnt (es gibt noch keins): Ein fertiges "
            "setpriv kommt nur als llmcf-setpriv, das eigene Rust-Programm des Frameworks, aus einem Release dieses "
            "Projekts, das dessen CI gebaut hat, nie als setpriv aus util-linux. Der Weg 'fetch' kann die Werkzeuge "
            "der Laufzeit-Schicht deshalb nicht erstellen. Nimm den Weg 'build' (Einstellung runtime_layer_toolbox "
            "'build', die Vorgabe) oder 'build-rust': Das Framework baut busybox und setpriv selbst aus gepinnten "
            "Quellen."),
        "imgs.layer.intact": (
            "Die Laufzeit-Schicht des Frameworks ist unverändert: Jede Datei stimmt mit der mitgelieferten Kopie "
            "überein."),
        "imgs.layer.missing": (
            "Die Laufzeit-Schicht des Frameworks ist noch nicht zusammengestellt; der nächste Build stellt sie "
            "zusammen."),
        "imgs.layer.earlier": (
            "Die Laufzeit-Schicht des Frameworks ist die, die Version {version} zusammengestellt hat (mit dem Update "
            "geändert: {names}); der nächste Build stellt sie aus der mitgelieferten Kopie neu zusammen."),
        "imgs.layer.changed": (
            "Die Laufzeit-Schicht des Frameworks wurde verändert ({names}); Builds werden abgelehnt, bis sie aus der "
            "mitgelieferten Kopie wiederhergestellt ist."),
        "imgs.layer.shipped_changed": (
            "Die mitgelieferte Kopie der Laufzeit-Schicht passt nicht zu ihrem Manifest ({names}); Builds werden "
            "abgelehnt. Installiere das Framework neu."),
        "imgs.layer.no_toolbox": (
            "Die Werkzeuge der Laufzeit-Schicht (ein statisches busybox und ein statisches setpriv) sind noch nicht "
            "auf diesem Computer."),
        "imgs.layer.toolbox_changed": (
            "Die Werkzeuge der Laufzeit-Schicht haben sich verändert, seit sie erstellt wurden ({names}); Builds "
            "werden abgelehnt, bis sie neu erstellt sind."),
        "imgs.layer.unprotected": (
            "End-Ordner ungeschützt: Die Einhängungen dieses Computers behalten weder Besitzer noch Rechte (Docker "
            "Desktop unter Windows oder macOS, oder die Build-Sandbox ist aus), deshalb gilt der Build nur nach dem "
            "Endstatus des Containers und dessen Prüfung als fertig."),
        "imgs.layer.protected": "End-Ordner geschützt: Nur der Stufen-Runner konnte den Abschluss vermerken.",
        "imgs.layer.other": "1 weitere Datei",
        "imgs.layer.others": "{count} weitere Dateien",
        "imgs.layer.no_way":
            "'{way}' ist kein Weg, die Werkzeuge der Laufzeit-Schicht zu erstellen; die Wege sind {ways}.",
        "imgs.layer.not_saved":
            "Die Wahl ließ sich nicht in den Einstellungen des Frameworks speichern; sie bleibt, wie sie war.",
        "imgs.plan.item": "- {text}",
    },
}
