#!/usr/bin/env python3
"""
How Ditto's local server runs on this computer (bare metal or Docker), in English and German: what is installed, what a
switch does and needs, the image and its check, the launch policy and the lines a build shows while it runs
(runtime/runtime_mode.py, container_server.py, server_policy.py and build/). Sentences of utils/said.py: the commands
and the log read English, a window its own language.
"""

TEXTS = {
    "en": {
        "rtmode.no_image": "the {mode} mode that was found has no image",
        "rtmode.one_of": "the mode is one of {known}",
        "rtmode.force": "force needs a mode to force: bare-metal or docker",
        "rtmode.docker.unusable": "Docker cannot be used from the framework ({error})",
        "rtmode.docker.own_build": (
            "this is the framework's own container build (LCF_CONTAINER_BUILD=1), which has no Docker engine; "
            "Docker mode is for a computer with Docker"),
        "rtmode.docker.linux": (
            "Ditto's container is built for Linux computers in this version ({os} follows with the Windows and "
            "macOS work package)"),
        "rtmode.docker.start": "{why}; start Docker (and let your user use it)",
        "rtmode.image.verified": "verified in a container of itself at {at}",
        "rtmode.image.summary": "Docker: image {image} ({id}), build {build} ({backend}, {how}, on {base}), {state}",
        "rtmode.found.prebuilt": "bare metal: the official archive {asset} you chose ({label})",
        "rtmode.found.bare": "bare metal: {label} build {build} ({backend}), verified on this computer",
        "rtmode.found.bare_note": "Bare metal: {why}",
        "rtmode.docker.silent": "the Docker daemon did not answer",
        "rtmode.found.pulled": (
            "Docker: the image {image} has Ditto's labels but was pulled from a registry, so it is not used "
            "(Ditto's image is only ever built on this computer)"),
        "rtmode.found.other_commit": "Docker: the image {image} is of another llama.cpp commit and is not used",
        "rtmode.found.docker_note": "Docker: {why}",
        "rtmode.ensure.docker_off": (
            "Ditto's runtime mode is Docker, but Docker cannot be used now ({why}); nothing was changed. Start "
            "Docker, or switch with: {command}"),
        "rtmode.ensure.recorded": (
            "The recorded mode was {old}, and it is not installed any more (see above); Ditto's runtime mode is "
            "now {new}."),
        "rtmode.ensure.nothing": "Nothing to do: Ditto's runtime is installed ({mode}).",
        "rtmode.ensure.other": (
            "You asked for {asked}; Ditto is installed {there}, so nothing was changed. Switch with: {command} "
            "(the models are reused)."),
        "rtmode.ensure.there": "{mode} is installed already: nothing was built.",
        "rtmode.ensure.stopped":
            "The server of the {mode} mode was stopped; start Ditto's server again with: {command}",
        "rtmode.ensure.now": "Ditto's runtime mode is now {mode}.",
        "rtmode.ensure.unlisted": (
            "Ditto's images and containers could not be listed ({why}), so none of them is in the list. To see "
            "them, start Docker and run: {command} (nothing is built again then)."),
        "rtmode.default.bare":
            "Nothing is installed: bare metal is the default (the server runs without Docker's overhead).",
        "rtmode.default.neither":
            "Ditto's runtime cannot be installed on this computer. Bare metal: {bare} Docker: {docker}.",
        "rtmode.default.docker": "Bare metal is not possible here ({why}); Docker mode instead.",
        "rtmode.log.checking": "Checking the image {image} in a container ...",
        "rtmode.image.failed": "The image {image} did not pass its check in a container ({why}); it is not used.",
        "rtmode.image.passed": "The image {image} passed its check in a container: it is used.",
        "rtmode.bare.gone": (
            "The build {build} Ditto's image was made from is no longer in the build store, so llama-server is "
            "built again for bare metal."),
        "rtmode.bare.backend": (
            "The build Ditto's image was made from is a {backend} build; you asked for {asked}, so llama-server is "
            "built again."),
        "rtmode.log.verifying": "Verifying the build {build} of Ditto's image on this computer ...",
        "rtmode.bare.repackaged": (
            "Repackaged: the build {build} ({backend}) Ditto's image was made from passed its verification on this "
            "computer and is the bare-metal build now; nothing was built."),
        "rtmode.bare.cannot": (
            "The build Ditto's image was made from cannot run bare metal here ({why}), so llama-server is built "
            "again for bare metal."),
        "rtmode.base.gone": "its builder base {base} is no longer in the catalog",
        "rtmode.base.container": "it was built in the builder container on {base}",
        "rtmode.base.unknown": "this computer's C library is not known (probe it again: {command})",
        "rtmode.base.none": (
            "it was built natively against {libc} {version}, and no Docker Official base in the catalog has {libc} "
            "{version} or newer"),
        "rtmode.base.native": "it was built natively against {libc} {version}; {base} has {libc} {there}",
        "rtmode.base.newest": (
            "{base}, the newest base whose C library is not newer than this computer's: the build also runs bare "
            "metal"),
        "rtmode.base.no_glibc": "the catalog has no glibc builder base for Ditto's image",
        "rtmode.base.container_only": "{base}, because {why}: the build runs in the container only",
        "rtmode.pack.none": "there is no bare-metal build to repackage",
        "rtmode.pack.prebuilt": "the official prebuilt archive is never put into Ditto's image (it is not self-built)",
        "rtmode.pack.not_used": "The {backend} build is not used in the container: {why}.",
        "rtmode.pack.unverified": "there is no verified {backend} bare-metal build to repackage",
        "rtmode.docker.impossible": "Docker mode is not possible here: {why}.",
        "rtmode.pack.native": (
            "--placement native for Docker mode repackages a native build, but {why}; build one first ({command}) "
            "or use --placement auto"),
        "rtmode.log.repackaging": "Repackaging the bare-metal build {build} ({backend}) on {base}: {why} ...",
        "rtmode.pack.done": (
            "Repackaged: the bare-metal build {build} ({backend}) is in the image {image} on {base} ({why}); it "
            "passed its check in a container ({gpu}). Nothing was built."),
        "rtmode.pack.failed": (
            "Repackaging did not pass its check in a container ({why}), so llama-server is built again in the "
            "builder container. The image {image} stays until you remove it."),
        "rtmode.pack.impossible":
            "Repackaging is not possible ({why}), so llama-server is built in the builder container.",
        "rtmode.log.base": "Base of Ditto's image: {why}.",
        "rtmode.rebuild.cannot": "llama.cpp cannot be built for Ditto's image: {why}",
        "rtmode.rebuild.gpu": "The {backend} build is not made for the container: {why}.",
        "rtmode.rebuild.cpu": "{backend}: {why}; the image gets the CPU build.",
        "rtmode.rebuild.cancelled": "cancelled; nothing was built",
        "rtmode.rebuild.cancelled_late": "cancelled; the build is kept in the build store, no image was made",
        "rtmode.log.runtime_base": "Building the runtime base of Ditto's image on {base} ...",
        "rtmode.log.building": "Building the {backend} build {build} in the builder container ...",
        "rtmode.rebuild.failed": "the build for Ditto's image failed: {why}{where}",
        "rtmode.log.putting": "Putting the build into Ditto's image on {base} ...",
        "rtmode.rebuild.unfit": (
            "Ditto's image {image} did not pass its check in a container: {why}. It is not used; it stays until "
            "you remove it."),
        "rtmode.rebuild.done": (
            "Built in the builder container: build {build} ({backend}) in the image {image} on {base}; it passed "
            "its checks in a container ({gpu})."),
        "rtmode.space.freed": (
            "With the old mode deleted first: its objects free about {size} on their disks, counted as free here "
            "(estimate)."),
        "rtmode.docker.no_answer": "Docker did not answer ({error})",
        "rtmode.docker.no_root": "Docker does not say where it keeps its images",
        "rtmode.docker.elsewhere":
            "that folder is not on this computer (Docker Desktop keeps its images in its own virtual disk)",
        "rtmode.how.verified": "the build {build} of Ditto's image is verified here, nothing is built",
        "rtmode.how.no_plan": "a new CPU build (its plan could not be made yet)",
        "rtmode.how.checked": "the image {image} is checked, nothing is built",
        "rtmode.how.repackaged": "the bare-metal build {build} repackaged on {base}",
        "rtmode.how.new": "a new {backend} build in the builder container",
        "rtmode.space.unread":
            "{disk}: about {size} (estimate); its free space could not be read ({why}), so it is not checked.",
        "rtmode.two": "the mode is bare-metal or docker",
        "rtmode.works.missing": "{mode} is not installed",
        "rtmode.works.unchecked": "{mode} has not passed its check yet",
        "rtmode.remove.person": "Only the person removes the old mode, in the GUI or at a terminal.",
        "rtmode.remove.not_yet":
            "The old mode is removed only after the new one works, and {why}; nothing was removed.",
        "rtmode.remove.no_audit": "The audit log is not available, so nothing was removed.",
        "rtmode.remove.audit_failed": "The audit log cannot record the removal; nothing was removed.",
        "rtmode.image.build": "the image {image} could not be built: {why} (log: {log})",
        "rtmode.gpu.cpu": "CPU build: the container needs no GPU",
        "rtmode.gpu.podman": (
            "the NVIDIA GPU is not passed through: under Podman, Docker's GPU request does not reach the container "
            "(with Docker CE it does)"),
        "rtmode.gpu.nvidia": "the NVIDIA GPU is passed through by the NVIDIA Container Toolkit",
        "rtmode.gpu.toolkit": (
            "the NVIDIA GPU is not passed through: Docker lists no 'nvidia' runtime (install the NVIDIA Container "
            "Toolkit and restart Docker)"),
        "rtmode.gpu.dri": "the GPU is passed through as {dri} (render nodes: {nodes})",
        "rtmode.gpu.no_node": "the GPU is not passed through: {dri} has no render node on this computer",
        "rtmode.gpu.none": "no GPU the container could use was found",
        "rtmode.gpu.on_cpu": "{why}; the container computes on the CPU",
        "rtmode.image.base":
            "the base {base} is not a Docker Official Image pinned by digest; Ditto's image is built only on one",
        "rtmode.image.backend": "{backend} builds do not run in Ditto's container yet (CPU and Vulkan do)",
        "rtmode.image.offline": (
            "Offline mode is on, and the runtime base of Ditto's image ({tag}) is not on this computer. Building "
            "it pulls {base} and installs its runtime libraries from the distribution's package mirrors, which "
            "offline mode does not allow. Set up Docker mode once with offline mode off; later images on the same "
            "base are made offline from that runtime base."),
        "rtmode.image.lost": "the image {image} was not found after its build (log: {log})",
        "rtmode.image.made_by": "made_by must be repackaged or rebuilt",
        "rtmode.image.manifest": "{name} of build {build} does not match its manifest; no image was built",
        "rtmode.image.foreign": "the image is not Ditto's image of the pinned commit (labels: {role}, commit {commit})",
        "rtmode.image.registry":
            "the image came from a registry (it was pulled); Ditto's image is only ever built on this computer",
        "rtmode.image.version_failed": "{name} --version failed in the container (exit {code}): {output}",
        "rtmode.image.devices_failed": "llama-bench --list-devices failed in the container (exit {code}): {output}",
        "rtmode.image.gpu_unseen": "the GPU is passed through, but the container sees {found}",
        "rtmode.image.tools": "llama-server did not refuse --tools in the container (exit {code}): {output}",
        "rtmode.policy.bridge": "Ditto's container uses the default bridge network (never the host's network)",
        "rtmode.policy.privileges": "Ditto's container never gets privileges or capabilities",
        "rtmode.policy.drops": "Ditto's container drops every capability and has a read-only root file system",
        "rtmode.policy.escalation": "Ditto's container runs without privilege escalation",
        "rtmode.policy.root": "Ditto's container never runs as root",
        "rtmode.policy.mounts": "Ditto's container mounts the models and the key file read-only",
        "rtmode.policy.by_id": "Ditto's container is started only by the image's ID",
        "rtmode.policy.whisper": "Refusing to start whisper-server with {options}",
        "rtmode.policy.whisper_host": "whisper-server listens on {host} only (exactly one --host {host})",
        "rtmode.policy.kv": "the KV-cache type must be one of {known}",
        "rtmode.policy.llama": "Refusing to start llama-server with {options}",
        "rtmode.policy.tools_model": "the --tools check needs a model path that does not exist",
        "rtmode.policy.host": "llama-server must listen on {host} only (found --host {found})",
        "rtmode.policy.port": "llama-server needs exactly one --port",
        "rtmode.policy.key":
            "llama-server needs exactly one --api-key-file (the key is never given on the command line)",
        "rtmode.policy.missing": "llama-server must be started with {options}",
        "rtmode.policy.container_host":
            "llama-server in Ditto's container listens on {host} inside the container only (found --host {found})",
        "rtmode.policy.container_port": "llama-server in Ditto's container needs exactly one --port {port}",
        "rtmode.policy.publish": "Ditto's container publishes only {wanted} (found {found})",
        "rtmode.policy.publish_host": "Ditto's container port is published on {host} with a fixed port only",
        "rtmode.log.builder_image": "building the builder image {tag} (from {base}, pinned by digest) ...",
        "rtmode.log.copying": "copying {lib} from the builder's toolchain ...",
        "rtmode.log.step": "{name} in the builder container (no network) ...",
        "rtmode.log.reused": "The {backend} build {build} is already built and verified; reused.",
        "rtmode.log.build": "Building the {backend} build {build} ({where}) ...",
        "rtmode.log.passed": "The {backend} build {build} passed its verification.",
        "rtmode.log.not_recorded": "The problems of this install could not be recorded with the runtime: {why}",
        "rtmode.plan.not_built": "  not built: {why}",
        "rtmode.plan.backend": "GPU backend {backend}: {why}",
        "rtmode.plan.no_gpu": "no GPU build: {why}",
        "rtmode.plan.not_yet": "not built here yet: {why}",
        "rtmode.plan.reused": "already built ({build}), reused",
        "rtmode.plan.to_build": "to build ({build})",
        "rtmode.log.damaged": "The cached source in {path} is damaged; it is fetched again.",
        "rtmode.log.fetching": "Fetching {project} {tag} (commit {commit}) ...",
        "rtmode.log.by_tag": "The server refused a fetch by commit; fetching the tag and checking its commit.",
        "rtmode.log.cached": "The pinned source is already in {path}.",
        "rtmode.label.bare": "bare metal",
        "rtmode.label.docker": "Docker",
        "rtmode.label.none": "not installed",
        "rtmode.image.repackaged": "the bare-metal build repackaged",
        "rtmode.image.rebuilt": "built in the builder container",
        "rtmode.image.made_here": "made here",
        "rtmode.image.unverified": "of the pinned commit, not verified yet",
        "rtmode.found": "Found: {what}",
        "rtmode.found.nothing": "Found: Ditto's runtime is not installed yet.",
        "rtmode.found.gone": "Docker: the recorded image {image} is no longer there",
        "rtmode.found.changed": "Docker: the recorded image {image} is no longer Ditto's image of the pinned commit",
        "rtmode.chosen": "chosen earlier",
        "rtmode.changed": (
            "The list changed after it was shown (something was built, removed or started meanwhile); nothing was "
            "removed. Look at the new list and confirm it."),
        "rtmode.short": "{new} does not fit next to {old}, so nothing was built. {sizes} {way}",
        "rtmode.short.nothing": "Nothing of the old mode is left to remove: free space there and switch again.",
        "rtmode.short.no_help": (
            "Even with {old} deleted first, {new} would not fit either ({sizes}): free space there and switch "
            "again."),
        "rtmode.short.remove": (
            "Free space there and switch again, or remove {old} first ({count} objects, {size}): Ditto is "
            "unavailable until {new} works, and the models stay."),
        "rtmode.bare.built":
            "Built for bare metal ({placement} build): active build {build} ({backend}), verified on this computer.",
        "rtmode.bare.built_two": (
            "Built for bare metal ({placement} build): active build {build} ({backend}), verified on this "
            "computer; CPU fallback {fallback}."),
        "rtmode.rebuild.log": " (log: {log})",
        "rtmode.folder.runtime": "Ditto runtime folder",
        "rtmode.folder.docker": "Docker image storage",
        "rtmode.folder.temp": "temporary folder",
        "rtmode.space.for":
            "Space for {mode} ({how}): about {total} while it is made, {kept} kept afterwards (estimates).",
        "rtmode.space.disk": (
            "Needs about {needed} on the {where} disk (estimate); {free} free{trash}{others}, {reserve} kept free: "
            "{verdict}."),
        "rtmode.space.trash": " ({size} more after emptying the trash)",
        "rtmode.space.others": ", {size} reserved by other calls",
        "rtmode.space.enough": "enough",
        "rtmode.space.tight": "enough, but tight",
        "rtmode.space.does_not_fit": "not enough",
        "rtmode.space.and": "{first} and {second}",
        "rtmode.space.unknown": "The space for {mode} could not be estimated ({error}); it is not checked.",
        "rtmode.how.native": "new builds, made natively: {backends}",
        "rtmode.how.container": "new builds, made in the builder container: {backends}",
        "rtmode.how.stored": "builds that are stored already, nothing is built",
        "rtmode.how.none": "not estimated",
        "rtmode.gpu.none_named": "none",
        "rtmode.image.its_base": "its base image",
        "rtmode.plan.head_native": "Build llama.cpp {tag} (commit {commit}) natively with {toolchain}:",
        "rtmode.plan.head_container": (
            "Build llama.cpp {tag} (commit {commit}) in the builder container (Docker, no network during the "
            "build):"),
        "rtmode.plan.cpu": "  CPU build (the fallback, built first): {state}",
        "rtmode.plan.gpu": "  {backend} build: {state}",
    },
    "de": {
        "rtmode.no_image": "die gefundene Betriebsart {mode} hat kein Image",
        "rtmode.one_of": "die Betriebsart ist eine von {known}",
        "rtmode.force": "force braucht eine Betriebsart: bare-metal oder docker",
        "rtmode.docker.unusable": "Docker lässt sich vom Framework aus nicht benutzen ({error})",
        "rtmode.docker.own_build": (
            "das ist der eigene Container-Build des Frameworks (LCF_CONTAINER_BUILD=1), der keine Docker-Engine "
            "hat; der Docker-Betrieb ist für einen Rechner mit Docker"),
        "rtmode.docker.linux": (
            "Dittos Container gibt es in dieser Version nur für Linux-Rechner ({os} folgt mit dem Arbeitspaket "
            "Windows und macOS)"),
        "rtmode.docker.start": "{why}; Docker starten (und dem eigenen Benutzer den Zugriff erlauben)",
        "rtmode.image.verified": "in einem eigenen Container geprüft am {at}",
        "rtmode.image.summary": "Docker: Image {image} ({id}), Build {build} ({backend}, {how}, auf {base}), {state}",
        "rtmode.found.prebuilt": "Bare Metal: das ausgewählte offizielle Archiv {asset} ({label})",
        "rtmode.found.bare": "Bare Metal: {label}-Build {build} ({backend}), auf diesem Rechner geprüft",
        "rtmode.found.bare_note": "Bare Metal: {why}",
        "rtmode.docker.silent": "der Docker-Dienst hat nicht geantwortet",
        "rtmode.found.pulled": (
            "Docker: Das Image {image} trägt Dittos Labels, wurde aber aus einer Registry geholt und wird deshalb "
            "nicht benutzt (Dittos Image entsteht nur auf diesem Rechner)"),
        "rtmode.found.other_commit":
            "Docker: Das Image {image} gehört zu einem anderen Commit von llama.cpp und wird nicht benutzt",
        "rtmode.found.docker_note": "Docker: {why}",
        "rtmode.ensure.docker_off": (
            "Dittos Betriebsart ist Docker, Docker lässt sich aber gerade nicht benutzen ({why}); nichts wurde "
            "geändert. Docker starten oder umschalten mit: {command}"),
        "rtmode.ensure.recorded":
            "Eingetragen war {old}, das ist aber nicht mehr installiert (siehe oben); Ditto läuft jetzt mit {new}.",
        "rtmode.ensure.nothing": "Nichts zu tun: Dittos Server ist installiert ({mode}).",
        "rtmode.ensure.other": (
            "Verlangt war {asked}; installiert ist Ditto mit {there}, deshalb wurde nichts geändert. Umschalten "
            "mit: {command} (die Modelle werden weiter benutzt)."),
        "rtmode.ensure.there": "{mode} ist schon installiert: Nichts wurde gebaut.",
        "rtmode.ensure.stopped":
            "Der Server im Betrieb {mode} wurde beendet; Dittos Server wieder starten mit: {command}",
        "rtmode.ensure.now": "Ditto läuft jetzt mit {mode}.",
        "rtmode.ensure.unlisted": (
            "Dittos Images und Container ließen sich nicht auflisten ({why}), deshalb steht keines davon in der "
            "Liste. Um sie zu sehen, Docker starten und ausführen: {command} (gebaut wird dabei nichts)."),
        "rtmode.default.bare":
            "Nichts ist installiert: Bare Metal ist die Vorgabe (der Server läuft ohne den Mehraufwand von Docker).",
        "rtmode.default.neither":
            "Dittos Server lässt sich auf diesem Rechner nicht installieren. Bare Metal: {bare} Docker: {docker}.",
        "rtmode.default.docker": "Bare Metal ist hier nicht möglich ({why}); stattdessen Docker.",
        "rtmode.log.checking": "Das Image {image} wird in einem Container geprüft ...",
        "rtmode.image.failed":
            "Das Image {image} hat seine Prüfung im Container nicht bestanden ({why}); es wird nicht benutzt.",
        "rtmode.image.passed": "Das Image {image} hat seine Prüfung im Container bestanden: Es wird benutzt.",
        "rtmode.bare.gone": (
            "Der Build {build}, aus dem Dittos Image entstand, liegt nicht mehr im Buildspeicher; llama-server "
            "wird deshalb für Bare Metal neu gebaut."),
        "rtmode.bare.backend": (
            "Der Build, aus dem Dittos Image entstand, ist ein Build für {backend}; verlangt war {asked}, deshalb "
            "wird llama-server neu gebaut."),
        "rtmode.log.verifying": "Der Build {build} aus Dittos Image wird auf diesem Rechner geprüft ...",
        "rtmode.bare.repackaged": (
            "Neu verpackt: Der Build {build} ({backend}), aus dem Dittos Image entstand, hat die Prüfung auf "
            "diesem Rechner bestanden und ist jetzt der Build für Bare Metal; nichts wurde gebaut."),
        "rtmode.bare.cannot": (
            "Der Build, aus dem Dittos Image entstand, läuft hier nicht als Bare Metal ({why}); llama-server wird "
            "deshalb für Bare Metal neu gebaut."),
        "rtmode.base.gone": "seine Builder-Basis {base} steht nicht mehr im Katalog",
        "rtmode.base.container": "er wurde im Builder-Container auf {base} gebaut",
        "rtmode.base.unknown": "die C-Bibliothek dieses Rechners ist nicht bekannt (neu erfassen: {command})",
        "rtmode.base.none": (
            "er wurde direkt gegen {libc} {version} gebaut, und keine Docker-Official-Basis im Katalog hat {libc} "
            "{version} oder neuer"),
        "rtmode.base.native": "er wurde direkt gegen {libc} {version} gebaut; {base} hat {libc} {there}",
        "rtmode.base.newest": (
            "{base}, die neueste Basis, deren C-Bibliothek nicht neuer ist als die dieses Rechners: Der Build "
            "läuft auch als Bare Metal"),
        "rtmode.base.no_glibc": "der Katalog hat keine Builder-Basis mit glibc für Dittos Image",
        "rtmode.base.container_only": "{base}, weil {why}: Der Build läuft nur im Container",
        "rtmode.pack.none": "es gibt keinen Build für Bare Metal zum Verpacken",
        "rtmode.pack.prebuilt": "das offizielle fertige Archiv kommt nie in Dittos Image (es ist nicht selbst gebaut)",
        "rtmode.pack.not_used": "Der Build für {backend} wird im Container nicht benutzt: {why}.",
        "rtmode.pack.unverified": "es gibt keinen geprüften Build für {backend} als Bare Metal zum Verpacken",
        "rtmode.docker.impossible": "Der Docker-Betrieb ist hier nicht möglich: {why}.",
        "rtmode.pack.native": (
            "--placement native verpackt im Docker-Betrieb einen direkten Build, aber {why}; zuerst einen bauen "
            "({command}) oder --placement auto nehmen"),
        "rtmode.log.repackaging": "Der Bare-Metal-Build {build} ({backend}) wird auf {base} verpackt: {why} ...",
        "rtmode.pack.done": (
            "Neu verpackt: Der Bare-Metal-Build {build} ({backend}) steckt im Image {image} auf {base} ({why}); er "
            "hat seine Prüfung im Container bestanden ({gpu}). Nichts wurde gebaut."),
        "rtmode.pack.failed": (
            "Das Verpackte hat seine Prüfung im Container nicht bestanden ({why}); llama-server wird deshalb im "
            "Builder-Container neu gebaut. Das Image {image} bleibt, bis es entfernt wird."),
        "rtmode.pack.impossible":
            "Verpacken ist nicht möglich ({why}); llama-server wird deshalb im Builder-Container gebaut.",
        "rtmode.log.base": "Basis von Dittos Image: {why}.",
        "rtmode.rebuild.cannot": "llama.cpp lässt sich für Dittos Image nicht bauen: {why}",
        "rtmode.rebuild.gpu": "Der Build für {backend} wird nicht für den Container gemacht: {why}.",
        "rtmode.rebuild.cpu": "{backend}: {why}; das Image bekommt den CPU-Build.",
        "rtmode.rebuild.cancelled": "abgebrochen; nichts wurde gebaut",
        "rtmode.rebuild.cancelled_late":
            "abgebrochen; der Build bleibt im Buildspeicher, ein Image wurde nicht gemacht",
        "rtmode.log.runtime_base": "Die Laufzeitbasis von Dittos Image auf {base} wird gebaut ...",
        "rtmode.log.building": "Der Build für {backend} ({build}) entsteht im Builder-Container ...",
        "rtmode.rebuild.failed": "der Build für Dittos Image ist fehlgeschlagen: {why}{where}",
        "rtmode.log.putting": "Der Build kommt in Dittos Image auf {base} ...",
        "rtmode.rebuild.unfit": (
            "Dittos Image {image} hat seine Prüfung im Container nicht bestanden: {why}. Es wird nicht benutzt; es "
            "bleibt, bis es entfernt wird."),
        "rtmode.rebuild.done": (
            "Im Builder-Container gebaut: Build {build} ({backend}) im Image {image} auf {base}; er hat seine "
            "Prüfungen im Container bestanden ({gpu})."),
        "rtmode.space.freed": (
            "Wird zuerst der alte Betrieb gelöscht, geben seine Teile etwa {size} auf ihren Festplatten frei; das "
            "zählt hier als frei (Schätzung)."),
        "rtmode.docker.no_answer": "Docker hat nicht geantwortet ({error})",
        "rtmode.docker.no_root": "Docker sagt nicht, wo es seine Images ablegt",
        "rtmode.docker.elsewhere": (
            "dieser Ordner liegt nicht auf diesem Rechner (Docker Desktop legt seine Images in seiner eigenen "
            "virtuellen Festplatte ab)"),
        "rtmode.how.verified": "der Build {build} aus Dittos Image wird hier geprüft, nichts wird gebaut",
        "rtmode.how.no_plan": "ein neuer CPU-Build (sein Plan ließ sich noch nicht machen)",
        "rtmode.how.checked": "das Image {image} wird geprüft, nichts wird gebaut",
        "rtmode.how.repackaged": "der Bare-Metal-Build {build}, verpackt auf {base}",
        "rtmode.how.new": "ein neuer Build für {backend} im Builder-Container",
        "rtmode.space.unread": (
            "{disk}: etwa {size} (Schätzung); der freie Platz ließ sich nicht lesen ({why}) und wird deshalb nicht "
            "geprüft."),
        "rtmode.two": "die Betriebsart ist bare-metal oder docker",
        "rtmode.works.missing": "{mode} ist nicht installiert",
        "rtmode.works.unchecked": "{mode} hat die Prüfung noch nicht bestanden",
        "rtmode.remove.person": "Nur die Person entfernt den alten Betrieb, in der GUI oder an einem Terminal.",
        "rtmode.remove.not_yet":
            "Der alte Betrieb wird erst entfernt, wenn der neue läuft, und {why}; nichts wurde entfernt.",
        "rtmode.remove.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts entfernt.",
        "rtmode.remove.audit_failed": "Das Audit-Log kann das Entfernen nicht festhalten; nichts wurde entfernt.",
        "rtmode.image.build": "das Image {image} ließ sich nicht bauen: {why} (Protokoll: {log})",
        "rtmode.gpu.cpu": "CPU-Build: Der Container braucht keine GPU",
        "rtmode.gpu.podman": (
            "die NVIDIA-GPU wird nicht durchgereicht: Unter Podman erreicht Dockers GPU-Anforderung den Container "
            "nicht (mit Docker CE schon)"),
        "rtmode.gpu.nvidia": "die NVIDIA-GPU wird vom NVIDIA Container Toolkit durchgereicht",
        "rtmode.gpu.toolkit": (
            "die NVIDIA-GPU wird nicht durchgereicht: Docker nennt keine Laufzeit 'nvidia' (das NVIDIA Container "
            "Toolkit installieren und Docker neu starten)"),
        "rtmode.gpu.dri": "die GPU wird als {dri} durchgereicht (Render-Knoten: {nodes})",
        "rtmode.gpu.no_node": "die GPU wird nicht durchgereicht: {dri} hat auf diesem Rechner keinen Render-Knoten",
        "rtmode.gpu.none": "keine GPU gefunden, die der Container nutzen könnte",
        "rtmode.gpu.on_cpu": "{why}; der Container rechnet auf der CPU",
        "rtmode.image.base": (
            "die Basis {base} ist kein über seinen Digest festgelegtes Docker Official Image; Dittos Image "
            "entsteht nur auf einem solchen"),
        "rtmode.image.backend": "Builds für {backend} laufen in Dittos Container noch nicht (CPU und Vulkan schon)",
        "rtmode.image.offline": (
            "Der Offline-Modus ist an, und die Laufzeitbasis von Dittos Image ({tag}) liegt nicht auf diesem "
            "Rechner. Sie zu bauen holt {base} und installiert die Laufzeitbibliotheken von den Paketservern der "
            "Distribution, was der Offline-Modus nicht erlaubt. Den Docker-Betrieb einmal ohne Offline-Modus "
            "einrichten; spätere Images auf derselben Basis entstehen offline daraus."),
        "rtmode.image.lost": "das Image {image} war nach dem Bau nicht zu finden (Protokoll: {log})",
        "rtmode.image.made_by": "made_by ist repackaged oder rebuilt",
        "rtmode.image.manifest":
            "{name} aus dem Build {build} passt nicht zu seinem Manifest; es wurde kein Image gebaut",
        "rtmode.image.foreign":
            "das Image ist nicht Dittos Image des festgelegten Commits (Labels: {role}, Commit {commit})",
        "rtmode.image.registry":
            "das Image stammt aus einer Registry (es wurde geholt); Dittos Image entsteht nur auf diesem Rechner",
        "rtmode.image.version_failed": "{name} --version ist im Container fehlgeschlagen (Exit-Code {code}): {output}",
        "rtmode.image.devices_failed":
            "llama-bench --list-devices ist im Container fehlgeschlagen (Exit-Code {code}): {output}",
        "rtmode.image.gpu_unseen": "die GPU wird durchgereicht, der Container sieht aber {found}",
        "rtmode.image.tools": "llama-server hat --tools im Container nicht abgelehnt (Exit-Code {code}): {output}",
        "rtmode.policy.bridge": "Dittos Container nutzt das übliche Bridge-Netz (nie das Netz des Rechners)",
        "rtmode.policy.privileges": "Dittos Container bekommt nie erweiterte Rechte oder Capabilities",
        "rtmode.policy.drops": "Dittos Container gibt jede Capability ab und hat ein nur lesbares Wurzeldateisystem",
        "rtmode.policy.escalation": "Dittos Container läuft ohne Rechteausweitung",
        "rtmode.policy.root": "Dittos Container läuft nie als root",
        "rtmode.policy.mounts": "Dittos Container bindet die Modelle und die Schlüsseldatei nur lesbar ein",
        "rtmode.policy.by_id": "Dittos Container startet nur über die ID des Images",
        "rtmode.policy.whisper": "whisper-server startet nicht mit {options}",
        "rtmode.policy.whisper_host": "whisper-server lauscht nur auf {host} (genau ein --host {host})",
        "rtmode.policy.kv": "der Typ des KV-Caches ist einer von {known}",
        "rtmode.policy.llama": "llama-server startet nicht mit {options}",
        "rtmode.policy.tools_model": "die Prüfung von --tools braucht einen Modellpfad, den es nicht gibt",
        "rtmode.policy.host": "llama-server lauscht nur auf {host} (gefunden: --host {found})",
        "rtmode.policy.port": "llama-server braucht genau ein --port",
        "rtmode.policy.key":
            "llama-server braucht genau ein --api-key-file (der Schlüssel steht nie in der Befehlszeile)",
        "rtmode.policy.missing": "llama-server muss mit {options} gestartet werden",
        "rtmode.policy.container_host":
            "llama-server lauscht in Dittos Container nur im Container auf {host} (gefunden: --host {found})",
        "rtmode.policy.container_port": "llama-server braucht in Dittos Container genau ein --port {port}",
        "rtmode.policy.publish": "Dittos Container veröffentlicht nur {wanted} (gefunden: {found})",
        "rtmode.policy.publish_host":
            "der Port von Dittos Container wird nur auf {host} mit festem Port veröffentlicht",
        "rtmode.log.builder_image": "Das Builder-Image {tag} wird gebaut (aus {base}, über den Digest festgelegt) ...",
        "rtmode.log.copying": "{lib} wird aus der Toolchain des Builders kopiert ...",
        "rtmode.log.step": "{name} im Builder-Container (ohne Netz) ...",
        "rtmode.log.reused": "Der Build für {backend} ({build}) ist schon gebaut und geprüft; er wird weiter benutzt.",
        "rtmode.log.build": "Der Build für {backend} ({build}, {where}) entsteht ...",
        "rtmode.log.passed": "Der Build für {backend} ({build}) hat seine Prüfung bestanden.",
        "rtmode.log.not_recorded": "Die Probleme dieser Installation ließen sich nicht festhalten: {why}",
        "rtmode.plan.not_built": "  nicht gebaut: {why}",
        "rtmode.plan.backend": "GPU-Backend {backend}: {why}",
        "rtmode.plan.no_gpu": "kein GPU-Build: {why}",
        "rtmode.plan.not_yet": "hier noch nicht baubar: {why}",
        "rtmode.plan.reused": "schon gebaut ({build}), wird weiter benutzt",
        "rtmode.plan.to_build": "wird gebaut ({build})",
        "rtmode.log.damaged": "Die gespeicherte Quelle in {path} ist beschädigt; sie wird neu geholt.",
        "rtmode.log.fetching": "{project} {tag} (Commit {commit}) wird geholt ...",
        "rtmode.log.by_tag":
            "Der Server hat das Holen über den Commit abgelehnt; das Tag wird geholt und sein Commit geprüft.",
        "rtmode.log.cached": "Die festgelegte Quelle liegt schon in {path}.",
        "rtmode.label.bare": "Bare Metal",
        "rtmode.label.docker": "Docker",
        "rtmode.label.none": "nicht installiert",
        "rtmode.image.repackaged": "der Bare-Metal-Build, neu verpackt",
        "rtmode.image.rebuilt": "im Builder-Container gebaut",
        "rtmode.image.made_here": "hier gemacht",
        "rtmode.image.unverified": "vom festgelegten Commit, noch nicht geprüft",
        "rtmode.found": "Gefunden: {what}",
        "rtmode.found.nothing": "Gefunden: Dittos Server ist noch nicht installiert.",
        "rtmode.found.gone": "Docker: Das eingetragene Image {image} ist nicht mehr da",
        "rtmode.found.changed":
            "Docker: Das eingetragene Image {image} ist nicht mehr Dittos Image des festgelegten Commits",
        "rtmode.chosen": "früher gewählt",
        "rtmode.changed": (
            "Die Liste hat sich geändert, nachdem sie gezeigt wurde (inzwischen wurde etwas gebaut, entfernt oder "
            "gestartet); nichts wurde entfernt. Die neue Liste ansehen und bestätigen."),
        "rtmode.short": "{new} passt nicht neben {old}, deshalb wurde nichts gebaut. {sizes} {way}",
        "rtmode.short.nothing": (
            "Vom alten Betrieb ist nichts mehr da, was sich entfernen ließe: dort Platz schaffen und noch einmal "
            "umschalten."),
        "rtmode.short.no_help": (
            "Auch wenn {old} zuerst gelöscht wird, passt {new} nicht ({sizes}): dort Platz schaffen und noch "
            "einmal umschalten."),
        "rtmode.short.remove": (
            "Dort Platz schaffen und noch einmal umschalten oder zuerst {old} entfernen ({count} Objekte, {size}): "
            "Ditto ist nicht verfügbar, bis {new} läuft; die Modelle bleiben."),
        "rtmode.bare.built": (
            "Für Bare Metal gebaut (Build: {placement}): aktiver Build {build} ({backend}), auf diesem Rechner "
            "geprüft."),
        "rtmode.bare.built_two": (
            "Für Bare Metal gebaut (Build: {placement}): aktiver Build {build} ({backend}), auf diesem Rechner "
            "geprüft; CPU-Reserve {fallback}."),
        "rtmode.rebuild.log": " (Protokoll: {log})",
        "rtmode.folder.runtime": "Dittos Laufzeitordner",
        "rtmode.folder.docker": "Dockers Image-Speicher",
        "rtmode.folder.temp": "temporärer Ordner",
        "rtmode.space.for": (
            "Platz für {mode} ({how}): etwa {total} während der Herstellung, {kept} bleiben danach belegt "
            "(Schätzungen)."),
        "rtmode.space.disk": (
            "Braucht etwa {needed} auf der Festplatte für {where} (Schätzung); {free} frei{trash}{others}, "
            "{reserve} bleiben frei: {verdict}."),
        "rtmode.space.trash": " ({size} mehr nach dem Leeren des Papierkorbs)",
        "rtmode.space.others": ", {size} von anderen Aufrufen reserviert",
        "rtmode.space.enough": "genug",
        "rtmode.space.tight": "genug, aber knapp",
        "rtmode.space.does_not_fit": "nicht genug",
        "rtmode.space.and": "{first} und {second}",
        "rtmode.space.unknown": "Der Platz für {mode} ließ sich nicht schätzen ({error}); er wird nicht geprüft.",
        "rtmode.how.native": "neue Builds, direkt gebaut: {backends}",
        "rtmode.how.container": "neue Builds, im Builder-Container gebaut: {backends}",
        "rtmode.how.stored": "schon gespeicherte Builds, nichts wird gebaut",
        "rtmode.how.none": "nicht geschätzt",
        "rtmode.gpu.none_named": "keine",
        "rtmode.image.its_base": "sein Basis-Image",
        "rtmode.plan.head_native": "llama.cpp {tag} (Commit {commit}) direkt bauen mit {toolchain}:",
        "rtmode.plan.head_container":
            "llama.cpp {tag} (Commit {commit}) im Builder-Container bauen (Docker, ohne Netz während des Builds):",
        "rtmode.plan.cpu": "  CPU-Build (die Reserve, wird zuerst gebaut): {state}",
        "rtmode.plan.gpu": "  Build für {backend}: {state}",
    },
}

__all__ = ["TEXTS"]
