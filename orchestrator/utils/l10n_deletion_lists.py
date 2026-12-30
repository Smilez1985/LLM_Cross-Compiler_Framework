#!/usr/bin/env python3
"""
What the person's deletion lists say: the name of each thing and what it is, of every store that deletes
something (its deletion plan), the trash's words for them, and why a deletion did not happen.
"""

TEXTS = {
    "en": {
        "listed.kind.artifact": "built model",
        "listed.kind.model_file": "model file",
        "listed.kind.knowledge_snapshot": "knowledge snapshot",
        "listed.kind.module": "hardware module",
        "listed.kind.pack": "community pack",
        "listed.kind.runtime_build": "llama.cpp runtime build",
        "listed.kind.deploy_package": "device runtime package",
        "listed.kind.knowledge_store": "old knowledge base storage",
        "listed.kind.build_dependency": "pinned build dependency",
        "listed.kind.bundle": "board bundle",
        "listed.kind.acp_agent": "ACP agent folder",
        "listed.kind.f16_intermediate": "kept F16 intermediate",
        "listed.kind.model_archive": "model archive taken in",
        "listed.kind.board_files": "stored board file",
        "listed.kind.job_record": "job record",
        "listed.kind.build_log": "build log",
        "listed.kind.credential_vault": "old vault file",
        "listed.kind.framework_records": "old copy of your records",
        "listed.in_trash": "{what} moved to the trash on {day} from {origin}",
        "listed.person.builds": "Only the person deletes runtime builds, in the GUI or at a terminal.",
        "listed.list.builds": "the list of runtime builds",
        "listed.server_build": "llama-server build {build}",
        "listed.server_build.what":
            "older {origin} llama.cpp build of Ditto's server ({backend}, commit {commit}, built {day}); not in use",
        "listed.prebuilt": "prebuilt llama.cpp {name}",
        "listed.prebuilt.what": (
            "installation of the official prebuilt llama.cpp archive of another version (left after an update); not "
            "in use"),
        "listed.list.bundles": "the list of bundles",
        "listed.bundle.what": "board bundle of {count} components for board {board}",
        "listed.bundle.applied": (
            "{text}; applied on board {boards}: deleting it here does not uninstall it there, and the framework can "
            "no longer roll it back or uninstall it from here"),
        "listed.bare": "Ditto's bare-metal {backend} build of llama-server",
        "listed.bare.active": "Ditto's bare-metal {backend} build of llama-server (the active bare-metal build)",
        "listed.bare.fallback": "Ditto's bare-metal {backend} build of llama-server (the bare-metal CPU fallback)",
        "listed.bare.image": "{text}; Ditto's image holds its programs",
        "listed.docker_build": "a {backend} build of llama-server verified only in Ditto's container",
        "listed.docker_build.image":
            "a {backend} build of llama-server verified only in Ditto's container; Ditto's image was made from it",
        "listed.llama_build": "llama.cpp build {build} ({backend})",
        "listed.build_id": "{text}; build ID {build}",
        "listed.archive": "official llama.cpp archive {name} ({label})",
        "listed.archive.what": "the official prebuilt archive installed for bare metal",
        "listed.container": "Ditto container {name}",
        "listed.container.what": "a {state} container of Ditto's {role}",
        "listed.image": "Ditto image {name}",
        "listed.image.what": "Ditto's image with build {build} ({backend}, {made}, on {base})",
        "listed.base.what": "the runtime base Ditto's images are built on ({base} with the runtime libraries)",
        "listed.record": "{mode} record in {file}",
        "listed.record.keys": "{text}; keys {keys}",
        "listed.record.bare": (
            "the bare-metal entries of active.json (active build, CPU fallback, the official archive chosen); the "
            "file stays"),
        "listed.record.docker": "the Docker-mode entry of mode.json (the image Ditto's server used); the file stays",
        "listed.record.docker_build": "the entry of active.json that names the build of Ditto's image; the file stays",
        "listed.image_log": "log of Ditto's image builds ({file})",
        "listed.image_log.what": "the log of building Ditto's Docker images",
        "listed.list.dependencies": "the list of build dependencies",
        "listed.dependency": "build dependency {name} {ref}",
        "listed.dependency.what": "{what}, fetched {day} from {source}",
        "listed.earlier": "earlier",
        "listed.its_source": "its source",
        "listed.list.packages": "the list of runtime packages",
        "listed.package.sums": "the checksum file of a runtime package",
        "listed.package.what": (
            "runtime package of build {build} for device {device}, not the one deployed last; the framework can "
            "package the build again"),
        "listed.list.board_builds": "the list of runtime builds on the device",
        "listed.board_build": "runtime build {build}",
        "listed.board_build.what": (
            "self-built llama.cpp runtime build {build} on the device, not the active one; the framework can build "
            "and deploy it again"),
        "listed.board_build.before": (
            "self-built llama.cpp runtime build {build} on the device, not the active one; the build that was active "
            "before the last deployment, kept to go back by hand; the framework can build and deploy it again"),
        "listed.list.board_files": "the list of the board's files",
        "listed.board_file.probe": "the board's hardware probe",
        "listed.board_file.probe_info": "the probe's label and address",
        "listed.board_file.deploy_settings": "the board's deploy settings",
        "listed.board_file.limits": "the board's measurement (memory, load)",
        "listed.list.old_store": "the old knowledge base storage",
        "listed.old_store": "old knowledge base storage",
        "listed.old_store.what":
            "the knowledge base in the storage of earlier versions, kept after it was converted to Qdrant Edge",
        "listed.old_store.on": (
            "the knowledge base in the storage of earlier versions, kept after it was converted to Qdrant Edge on "
            "{when}"),
        "listed.list.unused_store": "the store not in use",
        "listed.unused_store": "knowledge base store not in use",
        "listed.unused_store.what":
            "the knowledge base and Ditto's archive in {store}, kept after they were taken over into {now}",
        "listed.unused_store.on":
            "the knowledge base and Ditto's archive in {store}, kept after they were taken over into {now} on {when}",
        "listed.old_copy": "{name} (old copy)",
        "listed.old_copy.edge": "your knowledge base and Ditto's archive in Qdrant Edge, before the move",
        "listed.old_copy.vault": "your knowledge base and Ditto's archive in the Markdown vault, before the move",
        "listed.old_copy.earlier": "the knowledge base in the storage of earlier versions",
        "listed.old_copy.record": "a record of your knowledge base, before the move",
        "listed.list.old_copy": "the old copy of your knowledge base",
        "listed.old_vault": "{name} (old vault)",
        "listed.old_vault.what": "your secrets, encrypted, as they were before the move",
        "listed.old_vault.keyring": (
            "your secrets, encrypted, as they were before the move; deleted for good, its key in the system's "
            "keyring goes too"),
        "listed.old_vault.key": "the key of your old vault, not encrypted (protection insecure)",
        "listed.old_vault.uses": "the record of the uses of your old vault: names and times, never a value",
        "listed.list.old_vault": "your old vault",
        "listed.records.requests": "your build requests",
        "listed.records.builds": "the records of your builds",
        "listed.records.build_logs": "the full logs of your builds",
        "listed.records.jobs": "the records of your jobs",
        "listed.records.proposals": "the fix proposals of AI apps",
        "listed.records.benchmarks": "your benchmark results",
        "listed.records.audit": "the audit log of the tool calls",
        "listed.records.audit_part": "belongs to the audit log",
        "listed.records.framework": "the framework's log",
        "listed.records.before": "{what}, before the move",
        "listed.records.refused": "{text}; {count} of them the service did not take, they are only here",
        "listed.list.old_records": "the old copy of your records",
        "listed.person.images": "Only the person deletes the framework's images, in the GUI or at a terminal.",
        "listed.unknown_target": "an unknown target",
        "listed.build_image.short": "Framework build image {id} ({target})",
        "listed.build_image": "Framework build image {names}",
        "listed.builder_image": "Runtime builder image {names}",
        "listed.build_image.unused":
            "unused build image of the framework for {target}, without a name; left over from an earlier build",
        "listed.build_image.unused.built": (
            "unused build image of the framework for {target}, without a name (built {day}); left over from an "
            "earlier build"),
        "listed.build_image.what": (
            "build image of the framework for {target}; the next build for {target} reuses it and is faster while it "
            "is kept"),
        "listed.build_image.what.built": (
            "build image of the framework for {target} (built {day}); the next build for {target} reuses it and is "
            "faster while it is kept"),
        "listed.builder_image.what": (
            "image that compiles the llama.cpp runtime (Ditto's server, board runtimes); the next runtime build "
            "reuses it"),
        "listed.builder_image.what.built": (
            "image that compiles the llama.cpp runtime (Ditto's server, board runtimes) (built {day}); the next "
            "runtime build reuses it"),
        "listed.builder_image.unused": (
            "image that compiles the llama.cpp runtime (Ditto's server, board runtimes); without a name, left over "
            "from an earlier runtime build"),
        "listed.builder_image.unused.built": (
            "image that compiles the llama.cpp runtime (Ditto's server, board runtimes) (built {day}); without a "
            "name, left over from an earlier runtime build"),
        "listed.images.no_audit": "The audit log is not available, so no image was deleted.",
        "listed.images.unrecorded": "The audit log cannot record the deletion; no image was deleted.",
        "listed.images.gone": "kept: it could not be found again, so it was not deleted",
        "listed.images.changed": "kept: it got a name or changed after the list was shown",
        "listed.images.names_gone": "{reason}; its names {names} were removed, the image itself stays",
        "listed.images.none": "there are no framework build images to delete",
        "listed.images.all_kept": "Docker kept every image you chose (the reasons are above)",
        "listed.person.f16": "Only the person deletes kept F16 intermediates, in the GUI or at a terminal.",
        "listed.f16": "F16 intermediate of {label}",
        "listed.f16.what": (
            "the F16 GGUF a build converted from {repo}, kept {day} for the next build of this model; last used "
            "{used}"),
        "listed.never": "never",
        "listed.person.jobs": "Only the person deletes job records, in the GUI or at a terminal.",
        "listed.list.jobs": "the list of job records",
        "listed.job": "Job record {job} ({kind}, {state})",
        "listed.job.what": (
            "the record of a {kind} job that ended {state} on {when}: what get_job_status answers for it, and its "
            "entry in the job list"),
        "listed.unknown": "unknown",
        "listed.artifact.what": "built model folder (the model files and build record of this build)",
        "listed.golden": "{label} (golden ZIP)",
        "listed.golden.what": "the build's golden ZIP next to the folder",
        "listed.list.artifact": "the built model {label}",
        "listed.artifact.unknown": "Unknown built model '{id}'.",
        "listed.artifact.gone": "The built model {label} is no longer on disk.",
        "listed.artifact.outside": (
            "The built model {label} does not lie inside the output folder or the framework's build folder (a link, "
            "a folder itself, or a folder the person saved it to); it is not deleted."),
        "listed.artifact.busy": "A build request that has not finished writes into {label}; it is not deleted.",
        "listed.artifact.changed":
            "{label} changed since you looked (its model file has another sha256); it is not deleted.",
        "listed.artifact.other": "{label} is another folder than the one you were asked about; nothing was deleted.",
        "listed.artifact.half": (
            "{moved} of {count} items of {label} were moved to the trash, then this stopped: {why} The rest stays "
            "where it was."),
        "listed.collection.active":
            "the knowledge base's active collection, {count} chunks, stored in {where} (saved as a snapshot first)",
        "listed.collection.earlier": "a collection of an earlier embedding model, stored in {where}",
        "listed.snapshot.what": "{what} (taken {when})",
        "listed.person.old_downloads": "Only the person removes old downloads, in the GUI or at a terminal.",
        "listed.list.old_downloads": "the list of old downloads",
        "listed.old_download": "{repo} (old download cache)",
        "listed.old_download.one": (
            "the copy of {repo} in the download cache of earlier versions (1 file); the models folder holds each of "
            "them, checked, in {folder}"),
        "listed.old_download.what": (
            "the copy of {repo} in the download cache of earlier versions ({count} files); the models folder holds "
            "each of them, checked, in {folder}"),
        "listed.shared_file": "shared file of {repos} (old download cache)",
        "listed.shared_file.what": (
            "bytes of {repos} in the shared store of the download cache of earlier versions; only the old copies "
            "listed here use it"),
        "listed.person.downloads": "Only the person deletes downloaded models, in the GUI or at a terminal.",
        "listed.person.build": "Only the person deletes a build here, in the GUI or at a terminal.",
        "listed.download.what": "a model downloaded into the models folder ({format})",
        "listed.build.no_id": "This build has no id the build service knows; it is not deleted here.",
        "listed.pack.what": "the installed {kind} pack {id} {version} with its files and provenance",
        "listed.pack.held": (
            "{text}; its {alone} excerpt(s) of {pages} page(s) that only it holds leave the knowledge base, {shared} "
            "excerpt(s) another pack or your own crawl also holds stay"),
        "listed.pack": "{kind} pack {id} {version}",
        "listed.pack.note": "import note of {kind} pack {id} ({note})",
        "listed.pack.note.what": "the note that its pages are in the knowledge base",
        "listed.list.pack": "the list of what uninstalling {kind} pack {id} deletes",
        "listed.copy.what": "what lies there now under the earlier build's name (the copy replaces it)",
        "listed.copy.golden": "the golden ZIP there now (the copy's ZIP replaces it)",
        "listed.person.agent": "Only the person removes an agent, in the GUI or at a terminal.",
        "listed.list.agents": "the list of agents",
        "listed.agent.program": "{name} (installed)",
        "listed.agent.folder": "{name} (working)",
        "listed.agent.program.what": "installed program of the ACP agent {name}",
        "listed.agent.folder.what": "working folder of the ACP agent {name}",
        "listed.agent.what": "the entry of the ACP agent {name} in the agents' list",
        "listed.agent.keys":
            "the entry of the ACP agent {name} in the agents' list and its {count} keys in the credential vault",
        "listed.person.module": "Only the person deletes a module, in the GUI or at a terminal.",
        "listed.module": "module {id}",
        "listed.module.what": "the module's folder: its target.yml, scripts and Dockerfile",
        "listed.module.values": "private values of module {id}",
        "listed.module.values.what": "{count} value(s) private to this computer (never shown here)",
        "listed.list.module": "the list of what deleting the module {name} removes",
        "listed.module.unknown": "'{name}' is no module here (the list of targets shows the ones there are).",
        "listed.module.link": "The folder of {name} is a link; delete the link by hand.",
        "listed.module.pack":
            "{name} was installed from a community pack; it leaves by uninstalling the pack, which has its own list.",
        "listed.module.shipped": "{name} is a target the framework ships; only a module of your own can be deleted.",
        "listed.module.elsewhere":
            "{name} is not in your own targets folder; only a module made on this computer can be deleted.",
        "listed.module.busy":
            "A build is using {id} now; delete the module when it has ended, or cancel the build first.",
        "listed.module.no_trash": "The trash is not available; the module was not deleted.",
        "listed.module.no_audit": "The audit log is not available, so the module was not deleted.",
        "listed.module.unrecorded": "The audit log cannot record the deletion; the module was not deleted.",
        "listed.person.build_logs": "Only the person deletes build logs, in the GUI or at a terminal.",
        "listed.list.build_logs": "the list of build logs",
        "listed.build_log": "Build log {build}",
        "listed.build_log.service": (
            "the full log of a build last written on {when} UTC; its record in the store service goes with it, its "
            "files stay"),
        "listed.build_log.what":
            "the full log of a build last written on {when} UTC; the build's record and its files stay",
        "listed.build_log.unknown": "No log of an ended build is kept for: {builds}.",
    },
    "de": {
        "listed.kind.artifact": "gebautes Modell",
        "listed.kind.model_file": "Modell-Datei",
        "listed.kind.knowledge_snapshot": "Schnappschuss der Wissensbasis",
        "listed.kind.module": "Hardware-Modul",
        "listed.kind.pack": "Community-Pack",
        "listed.kind.runtime_build": "llama.cpp-Laufzeit-Build",
        "listed.kind.deploy_package": "Laufzeit-Paket für ein Board",
        "listed.kind.knowledge_store": "alter Speicher der Wissensbasis",
        "listed.kind.build_dependency": "gepinnte Build-Abhängigkeit",
        "listed.kind.bundle": "Board-Bundle",
        "listed.kind.acp_agent": "Ordner eines ACP-Agenten",
        "listed.kind.f16_intermediate": "aufbewahrte F16-Zwischenstufe",
        "listed.kind.model_archive": "übernommenes Modell-Archiv",
        "listed.kind.board_files": "gespeicherte Board-Datei",
        "listed.kind.job_record": "Job-Eintrag",
        "listed.kind.build_log": "Build-Log",
        "listed.kind.credential_vault": "alte Tresor-Datei",
        "listed.kind.framework_records": "alte Kopie deiner Aufzeichnungen",
        "listed.in_trash": "{what}, am {day} aus {origin} in den Papierkorb verschoben",
        "listed.person.builds": "Nur die Person löscht Laufzeit-Builds, im Fenster oder auf der Kommandozeile.",
        "listed.list.builds": "die Liste der Laufzeit-Builds",
        "listed.server_build": "llama-server-Build {build}",
        "listed.server_build.what": (
            "älterer llama.cpp-Build von Dittos Server ({origin}, {backend}, Commit {commit}, gebaut am {day}); "
            "nicht in Benutzung"),
        "listed.prebuilt": "fertiges llama.cpp {name}",
        "listed.prebuilt.what": (
            "Installation des offiziellen fertigen llama.cpp-Archivs in einer anderen Version (nach einem Update "
            "übrig); nicht in Benutzung"),
        "listed.list.bundles": "die Liste der Bundles",
        "listed.bundle.what": "Board-Bundle mit {count} Bestandteilen für das Board {board}",
        "listed.bundle.applied": (
            "{text}; auf dem Board {boards} eingespielt: Hier löschen deinstalliert es dort nicht, und das Framework "
            "kann es dann nicht mehr zurückrollen oder von hier deinstallieren"),
        "listed.bare": "Dittos Bare-Metal-Build von llama-server ({backend})",
        "listed.bare.active": "Dittos Bare-Metal-Build von llama-server ({backend}, der aktive Bare-Metal-Build)",
        "listed.bare.fallback": "Dittos Bare-Metal-Build von llama-server ({backend}, der CPU-Ersatz für Bare Metal)",
        "listed.bare.image": "{text}; Dittos Image enthält seine Programme",
        "listed.docker_build": "ein {backend}-Build von llama-server, nur in Dittos Container geprüft",
        "listed.docker_build.image":
            "ein {backend}-Build von llama-server, nur in Dittos Container geprüft; daraus entstand Dittos Image",
        "listed.llama_build": "llama.cpp-Build {build} ({backend})",
        "listed.build_id": "{text}; Build-ID {build}",
        "listed.archive": "offizielles llama.cpp-Archiv {name} ({label})",
        "listed.archive.what": "das offizielle fertige Archiv, für Bare Metal installiert",
        "listed.container": "Ditto-Container {name}",
        "listed.container.what": "ein Container von Ditto (Zustand {state}, Aufgabe {role})",
        "listed.image": "Ditto-Image {name}",
        "listed.image.what": "Dittos Image mit dem Build {build} ({backend}, {made}, auf {base})",
        "listed.base.what":
            "die Laufzeit-Basis, auf der Dittos Images gebaut sind ({base} mit den Laufzeit-Bibliotheken)",
        "listed.record": "Eintrag für {mode} in {file}",
        "listed.record.keys": "{text}; Schlüssel {keys}",
        "listed.record.bare": (
            "die Bare-Metal-Einträge in active.json (aktiver Build, CPU-Ersatz, gewähltes offizielles Archiv); die "
            "Datei bleibt"),
        "listed.record.docker":
            "der Docker-Eintrag in mode.json (das Image, das Dittos Server nutzte); die Datei bleibt",
        "listed.record.docker_build":
            "der Eintrag in active.json, der den Build von Dittos Image nennt; die Datei bleibt",
        "listed.image_log": "Log der Builds von Dittos Image ({file})",
        "listed.image_log.what": "das Log vom Bau der Docker-Images für Ditto",
        "listed.list.dependencies": "die Liste der Build-Abhängigkeiten",
        "listed.dependency": "Build-Abhängigkeit {name} {ref}",
        "listed.dependency.what": "{what}, geholt: {day}, von {source}",
        "listed.earlier": "früher",
        "listed.its_source": "ihrer Quelle",
        "listed.list.packages": "die Liste der Laufzeit-Pakete",
        "listed.package.sums": "die Prüfsummen-Datei eines Laufzeit-Pakets",
        "listed.package.what": (
            "Laufzeit-Paket des Builds {build} für das Gerät {device}, nicht das zuletzt ausgelieferte; das "
            "Framework kann den Build neu verpacken"),
        "listed.list.board_builds": "die Liste der Laufzeit-Builds auf dem Gerät",
        "listed.board_build": "Laufzeit-Build {build}",
        "listed.board_build.what": (
            "selbst gebauter llama.cpp-Laufzeit-Build {build} auf dem Gerät, nicht der aktive; das Framework kann "
            "ihn neu bauen und ausliefern"),
        "listed.board_build.before": (
            "selbst gebauter llama.cpp-Laufzeit-Build {build} auf dem Gerät, nicht der aktive; vor der letzten "
            "Auslieferung war er aktiv und blieb, um von Hand zurückzugehen; das Framework kann ihn neu bauen und "
            "ausliefern"),
        "listed.list.board_files": "die Liste der Dateien des Boards",
        "listed.board_file.probe": "die Hardware-Probe des Boards",
        "listed.board_file.probe_info": "Name und Adresse der Probe",
        "listed.board_file.deploy_settings": "die Deploy-Einstellungen des Boards",
        "listed.board_file.limits": "die Messung des Boards (Speicher, Last)",
        "listed.list.old_store": "der alte Speicher der Wissensbasis",
        "listed.old_store": "alter Speicher der Wissensbasis",
        "listed.old_store.what":
            "die Wissensbasis im Speicher früherer Versionen, nach der Umwandlung in Qdrant Edge aufbewahrt",
        "listed.old_store.on":
            "die Wissensbasis im Speicher früherer Versionen, nach der Umwandlung in Qdrant Edge ({when}) aufbewahrt",
        "listed.list.unused_store": "der nicht genutzte Speicher",
        "listed.unused_store": "nicht genutzter Speicher der Wissensbasis",
        "listed.unused_store.what":
            "die Wissensbasis und Dittos Archiv in {store}, aufbewahrt nach der Übernahme in {now}",
        "listed.unused_store.on":
            "die Wissensbasis und Dittos Archiv in {store}, aufbewahrt nach der Übernahme in {now} ({when})",
        "listed.old_copy": "{name} (alte Kopie)",
        "listed.old_copy.edge": "deine Wissensbasis und Dittos Archiv in Qdrant Edge, vor dem Umzug",
        "listed.old_copy.vault": "deine Wissensbasis und Dittos Archiv im Markdown-Vault, vor dem Umzug",
        "listed.old_copy.earlier": "die Wissensbasis im Speicher früherer Versionen",
        "listed.old_copy.record": "eine Aufzeichnung deiner Wissensbasis, vor dem Umzug",
        "listed.list.old_copy": "die alte Kopie deiner Wissensbasis",
        "listed.old_vault": "{name} (alter Tresor)",
        "listed.old_vault.what": "deine Geheimnisse, verschlüsselt, wie sie vor dem Umzug waren",
        "listed.old_vault.keyring": (
            "deine Geheimnisse, verschlüsselt, wie sie vor dem Umzug waren; endgültig gelöscht geht auch sein "
            "Schlüssel im Schlüsselbund des Systems"),
        "listed.old_vault.key": "der Schlüssel deines alten Tresors, unverschlüsselt (Schutz unsicher)",
        "listed.old_vault.uses":
            "das Verzeichnis, wann dein alter Tresor genutzt wurde: Namen und Zeiten, nie ein Wert",
        "listed.list.old_vault": "dein alter Tresor",
        "listed.records.requests": "deine Build-Aufträge",
        "listed.records.builds": "die Aufzeichnungen deiner Builds",
        "listed.records.build_logs": "die vollständigen Logs deiner Builds",
        "listed.records.jobs": "die Einträge deiner Jobs",
        "listed.records.proposals": "die Lösungsvorschläge von KI-Apps",
        "listed.records.benchmarks": "deine Benchmark-Ergebnisse",
        "listed.records.audit": "das Audit-Log der Werkzeugaufrufe",
        "listed.records.audit_part": "gehört zum Audit-Log",
        "listed.records.framework": "das Log des Frameworks",
        "listed.records.before": "{what}, vor dem Umzug",
        "listed.records.refused": "{text}; {count} davon hat der Dienst nicht übernommen, sie sind nur hier",
        "listed.list.old_records": "die alte Kopie deiner Aufzeichnungen",
        "listed.person.images":
            "Nur die Person löscht die Images des Frameworks, im Fenster oder auf der Kommandozeile.",
        "listed.unknown_target": "ein unbekanntes Target",
        "listed.build_image.short": "Build-Image des Frameworks {id} ({target})",
        "listed.build_image": "Build-Image des Frameworks {names}",
        "listed.builder_image": "Runtime-Builder-Image {names}",
        "listed.build_image.unused":
            "nicht genutztes Build-Image des Frameworks für {target}, ohne Namen; von einem früheren Build übrig",
        "listed.build_image.unused.built": (
            "nicht genutztes Build-Image des Frameworks für {target}, ohne Namen (gebaut am {day}); von einem "
            "früheren Build übrig"),
        "listed.build_image.what": (
            "Build-Image des Frameworks für {target}; solange es bleibt, nutzt der nächste Build für {target} es "
            "wieder und ist schneller"),
        "listed.build_image.what.built": (
            "Build-Image des Frameworks für {target} (gebaut am {day}); solange es bleibt, nutzt der nächste Build "
            "für {target} es wieder und ist schneller"),
        "listed.builder_image.what": (
            "Image, das die llama.cpp-Laufzeit kompiliert (Dittos Server, Laufzeiten der Boards); der nächste "
            "Laufzeit-Build nutzt es wieder"),
        "listed.builder_image.what.built": (
            "Image, das die llama.cpp-Laufzeit kompiliert (Dittos Server, Laufzeiten der Boards) (gebaut am {day}); "
            "der nächste Laufzeit-Build nutzt es wieder"),
        "listed.builder_image.unused": (
            "Image, das die llama.cpp-Laufzeit kompiliert (Dittos Server, Laufzeiten der Boards); ohne Namen, von "
            "einem früheren Laufzeit-Build übrig"),
        "listed.builder_image.unused.built": (
            "Image, das die llama.cpp-Laufzeit kompiliert (Dittos Server, Laufzeiten der Boards) (gebaut am {day}); "
            "ohne Namen, von einem früheren Laufzeit-Build übrig"),
        "listed.images.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde kein Image gelöscht.",
        "listed.images.unrecorded": "Das Audit-Log kann die Löschung nicht festhalten; kein Image wurde gelöscht.",
        "listed.images.gone": "behalten: Es ließ sich nicht wiederfinden, deshalb wurde es nicht gelöscht",
        "listed.images.changed": "behalten: Es bekam einen Namen oder änderte sich, nachdem die Liste gezeigt wurde",
        "listed.images.names_gone": "{reason}; seine Namen {names} wurden entfernt, das Image selbst bleibt",
        "listed.images.none": "es gibt keine Build-Images des Frameworks zu löschen",
        "listed.images.all_kept": "Docker behielt jedes gewählte Image (die Gründe stehen oben)",
        "listed.person.f16":
            "Nur die Person löscht aufbewahrte F16-Zwischenstufen, im Fenster oder auf der Kommandozeile.",
        "listed.f16": "F16-Zwischenstufe von {label}",
        "listed.f16.what": (
            "das F16-GGUF, das ein Build aus {repo} umgewandelt hat, für den nächsten Build dieses Modells "
            "aufbewahrt: {day}; zuletzt genutzt: {used}"),
        "listed.never": "nie",
        "listed.person.jobs": "Nur die Person löscht Job-Einträge, im Fenster oder auf der Kommandozeile.",
        "listed.list.jobs": "die Liste der Job-Einträge",
        "listed.job": "Job-Eintrag {job} ({kind}, {state})",
        "listed.job.what": (
            "der Eintrag eines Jobs (Art {kind}, Ende {state}, {when}): was get_job_status dazu antwortet und seine "
            "Zeile in der Job-Liste"),
        "listed.unknown": "unbekannt",
        "listed.artifact.what": "Ordner des gebauten Modells (die Modell-Dateien und die Aufzeichnung dieses Builds)",
        "listed.golden": "{label} (Golden-ZIP)",
        "listed.golden.what": "das Golden-ZIP des Builds neben dem Ordner",
        "listed.list.artifact": "das gebaute Modell {label}",
        "listed.artifact.unknown": "Ein gebautes Modell „{id}“ ist nicht bekannt.",
        "listed.artifact.gone": "Das gebaute Modell {label} liegt nicht mehr auf der Platte.",
        "listed.artifact.outside": (
            "Das gebaute Modell {label} liegt weder im Ausgabe-Ordner noch im Build-Ordner des Frameworks (eine "
            "Verknüpfung, der Ordner selbst oder ein Ordner, in den es gespeichert wurde); es wird nicht gelöscht."),
        "listed.artifact.busy": "Ein noch laufender Build schreibt in {label}; es wird nicht gelöscht.",
        "listed.artifact.changed": (
            "{label} hat sich seit dem Nachsehen geändert (die Modell-Datei hat einen anderen sha256); es wird nicht "
            "gelöscht."),
        "listed.artifact.other":
            "{label} ist ein anderer Ordner als der, nach dem du gefragt wurdest; nichts wurde gelöscht.",
        "listed.artifact.half": (
            "{moved} von {count} Teilen von {label} kamen in den Papierkorb, dann brach es ab: {why} Der Rest "
            "bleibt, wo er war."),
        "listed.collection.active": (
            "die aktive Sammlung der Wissensbasis, {count} Auszüge, gespeichert in {where} (vorher als Schnappschuss "
            "gesichert)"),
        "listed.collection.earlier": "eine Sammlung eines früheren Embedding-Modells, gespeichert in {where}",
        "listed.snapshot.what": "{what} (aufgenommen {when})",
        "listed.person.old_downloads":
            "Nur die Person entfernt alte Downloads, im Fenster oder auf der Kommandozeile.",
        "listed.list.old_downloads": "die Liste der alten Downloads",
        "listed.old_download": "{repo} (alter Download-Speicher)",
        "listed.old_download.one": (
            "die Kopie von {repo} im Download-Speicher früherer Versionen (1 Datei); der Modelle-Ordner hat sie "
            "geprüft in {folder}"),
        "listed.old_download.what": (
            "die Kopie von {repo} im Download-Speicher früherer Versionen ({count} Dateien); der Modelle-Ordner hat "
            "jede davon geprüft in {folder}"),
        "listed.shared_file": "gemeinsame Datei von {repos} (alter Download-Speicher)",
        "listed.shared_file.what": (
            "Daten von {repos} im gemeinsamen Teil des Download-Speichers früherer Versionen; nur die hier "
            "aufgeführten alten Kopien nutzen sie"),
        "listed.person.downloads":
            "Nur die Person löscht heruntergeladene Modelle, im Fenster oder auf der Kommandozeile.",
        "listed.person.build": "Nur die Person löscht hier einen Build, im Fenster oder auf der Kommandozeile.",
        "listed.download.what": "ein in den Modelle-Ordner heruntergeladenes Modell ({format})",
        "listed.build.no_id": "Dieser Build hat keine ID, die der Build-Dienst kennt; er wird hier nicht gelöscht.",
        "listed.pack.what":
            "das installierte Pack {id} {version} (Art {kind}) mit seinen Dateien und seinem Herkunftsnachweis",
        "listed.pack.held": (
            "{text}; Auszüge, die nur ihm gehören ({alone} von {pages} Seiten), verlassen die Wissensbasis; Auszüge, "
            "die auch ein anderes Pack oder dein eigener Crawl hat ({shared}), bleiben"),
        "listed.pack": "Pack {id} {version} ({kind})",
        "listed.pack.note": "Import-Vermerk des Packs {id} ({kind}, {note})",
        "listed.pack.note.what": "der Vermerk, dass seine Seiten in der Wissensbasis sind",
        "listed.list.pack": "die Liste dessen, was die Deinstallation des Packs {id} ({kind}) löscht",
        "listed.copy.what": "was dort jetzt unter dem Namen des früheren Builds liegt (die Kopie ersetzt es)",
        "listed.copy.golden": "das Golden-ZIP, das jetzt dort liegt (das ZIP der Kopie ersetzt es)",
        "listed.person.agent": "Nur die Person entfernt einen Agenten, im Fenster oder auf der Kommandozeile.",
        "listed.list.agents": "die Liste der Agenten",
        "listed.agent.program": "{name} (installiert)",
        "listed.agent.folder": "{name} (Arbeitsordner)",
        "listed.agent.program.what": "installiertes Programm des ACP-Agenten {name}",
        "listed.agent.folder.what": "Arbeitsordner des ACP-Agenten {name}",
        "listed.agent.what": "der Eintrag des ACP-Agenten {name} in der Liste der Agenten",
        "listed.agent.keys":
            "der Eintrag des ACP-Agenten {name} in der Liste der Agenten und seine {count} Schlüssel im Tresor",
        "listed.person.module": "Nur die Person löscht ein Modul, im Fenster oder auf der Kommandozeile.",
        "listed.module": "Modul {id}",
        "listed.module.what": "der Ordner des Moduls: seine target.yml, Skripte und das Dockerfile",
        "listed.module.values": "private Werte des Moduls {id}",
        "listed.module.values.what": "Werte, die nur dieser Computer kennt ({count}; hier nie gezeigt)",
        "listed.list.module": "die Liste dessen, was das Löschen des Moduls {name} entfernt",
        "listed.module.unknown": "„{name}“ ist hier kein Modul (die Liste der Targets zeigt, welche es gibt).",
        "listed.module.link": "Der Ordner von {name} ist eine Verknüpfung; lösche die Verknüpfung von Hand.",
        "listed.module.pack": (
            "{name} kam aus einem Community-Pack; es geht mit der Deinstallation des Packs, die ihre eigene Liste "
            "hat."),
        "listed.module.shipped":
            "{name} gehört zu den mitgelieferten Targets; löschen lässt sich nur ein eigenes Modul.",
        "listed.module.elsewhere": (
            "{name} liegt nicht in deinem eigenen Targets-Ordner; löschen lässt sich nur ein auf diesem Computer "
            "erstelltes Modul."),
        "listed.module.busy":
            "Ein Build nutzt {id} gerade; lösche das Modul, wenn er beendet ist, oder brich den Build vorher ab.",
        "listed.module.no_trash": "Der Papierkorb ist nicht verfügbar; das Modul wurde nicht gelöscht.",
        "listed.module.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde das Modul nicht gelöscht.",
        "listed.module.unrecorded":
            "Das Audit-Log kann die Löschung nicht festhalten; das Modul wurde nicht gelöscht.",
        "listed.person.build_logs": "Nur die Person löscht Build-Logs, im Fenster oder auf der Kommandozeile.",
        "listed.list.build_logs": "die Liste der Build-Logs",
        "listed.build_log": "Build-Log {build}",
        "listed.build_log.service": (
            "das vollständige Log eines Builds, zuletzt geschrieben am {when} UTC; seine Aufzeichnung im "
            "Speicherdienst geht mit, seine Dateien bleiben"),
        "listed.build_log.what": (
            "das vollständige Log eines Builds, zuletzt geschrieben am {when} UTC; die Aufzeichnung und die Dateien "
            "des Builds bleiben"),
        "listed.build_log.unknown": "Für diese gibt es kein aufbewahrtes Log eines beendeten Builds: {builds}.",
    },
}
