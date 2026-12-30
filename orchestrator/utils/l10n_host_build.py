#!/usr/bin/env python3
"""
What goes wrong when llama.cpp is built on this computer, in English and German: the pinned source, the toolchain, the
build and its verification, the stored builds and their import (runtime/build/*.py); sentences of utils/said.py, so the
commands and the log read English and a window its own language.
"""

TEXTS = {
    "en": {
        "hostbuild.store.id_form": "a build ID is 64 (or its first 16) lower-case hex characters",
        "hostbuild.store.verified_in": "verified_in must be native or container",
        "hostbuild.store.not_passed": "the build {build} does not pass its verification on this machine: {why}",
        "hostbuild.store.unread": "the build in {path} could not be read back",
        "hostbuild.store.role": "role must be active or fallback",
        "hostbuild.store.unknown": "there is no stored build {build}",
        "hostbuild.store.not_intact": "there is no intact stored build {build}",
        "hostbuild.store.unverified": "build {build} has not passed its verification on this machine",
        "hostbuild.store.manifest": "build {build} does not match its manifest: {problems}",
        "hostbuild.import.no_archive": "{name} is not a build archive (a .tar.gz of at most 4 GiB)",
        "hostbuild.import.unread": "cannot read {name}: {why}",
        "hostbuild.import.no_manifest": "the archive has no valid build.json and manifest.json of this framework",
        "hostbuild.import.id": "the build ID of the archive is missing or inconsistent",
        "hostbuild.import.no_plan": "build.json has no plan",
        "hostbuild.import.bad_plan": "build.json has no valid plan: {why}",
        "hostbuild.import.commit": "the build is of commit {commit}, but this framework is pinned to {pinned}",
        "hostbuild.import.machine": "the build is for {os}/{arch}, this machine is {host_os}/{host_arch}",
        "hostbuild.import.id_hash": "the build ID of the archive is not the hash of its plan; the archive was changed",
        "hostbuild.import.foreign_plan": "the plan of the build is not one this framework makes: {why}",
        "hostbuild.import.no_files": "the manifest lists no files",
        "hostbuild.import.more": "the archive holds more than a build: {names}",
        "hostbuild.import.unsafe_name": "the manifest names an unsafe file {name}",
        "hostbuild.import.bin": "the files in bin/ are not exactly those of the manifest",
        "hostbuild.import.hash": "{name} does not match the manifest (sha256)",
        "hostbuild.import.link": "the link {name} does not match the manifest",
        "hostbuild.import.lacks": "the build lacks {name}",
        "hostbuild.import.too_big": "{name} would unpack to more than a build (at most {files} files and {mib} MiB)",
        "hostbuild.import.damaged": "{name} is unsafe or damaged: {why}",
        "hostbuild.import.declined": "the import was not confirmed; nothing was run or stored",
        "hostbuild.import.failed": "the imported build failed its verification: {why}",
        "hostbuild.store.failed": "the build failed its verification: {why}",
        "hostbuild.file.missing": "{name} is missing",
        "hostbuild.file.changed": "{name} was changed",
        "hostbuild.file.link": "the link {name} is missing or changed",
        "hostbuild.file.foreign": "{name} is not part of the build",
        "hostbuild.src.no_pin": "configs/llama_runtime.yml has no llama_cpp.source (the pinned commit).",
        "hostbuild.src.commit_form": "a commit is 40 lower-case hex characters",
        "hostbuild.src.no_checkout": "{path} is not a git checkout",
        "hostbuild.src.other_commit": "{path} holds commit {found}, not the pinned {pinned}",
        "hostbuild.src.changed": "{path} has changed or added files; it is removed and fetched again",
        "hostbuild.src.instead": "the source holds commit {found} instead of the pinned {pinned}; refused",
        "hostbuild.src.url": "the repository URL must not start with '-'",
        "hostbuild.src.manifest_big": "{name} is too large to be a source manifest",
        "hostbuild.src.no_manifest": "{name} is not a source manifest of this framework (format {format})",
        "hostbuild.src.manifest_fields": "{name} has missing or invalid fields",
        "hostbuild.src.no_json": "{name} is not valid JSON",
        "hostbuild.src.bundle_commit": "{name} does not contain the pinned commit {commit}",
        "hostbuild.src.no_bundle": "{name} is not a source bundle (empty, not a file, or larger than {gib} GiB)",
        "hostbuild.src.unread": "cannot read {name}: {why}",
        "hostbuild.src.bundle_other": (
            "{name} holds commit {commit}, but this framework is pinned to {pinned}; export the source with the "
            "same framework version"),
        "hostbuild.src.bundle_damaged": "{name} does not match its manifest (size or sha256): damaged in transit",
        "hostbuild.src.tag_form": "a llama.cpp tag looks like b11429",
        "hostbuild.src.no_tag": "{repo} has no tag {tag}",
        "hostbuild.src.tag_moved": "upstream's {tag} points at {commit}, but the catalog pins {pinned}",
        "hostbuild.src.no_git": "git was not found; install git (the pinned source is fetched and verified with it)",
        "hostbuild.src.git_failed": "git {command} failed (exit {code}): {output}",
        "hostbuild.src.git_timeout": "git {command} did not finish within {seconds} s",
        "hostbuild.src.git_start": "git could not be started: {why}",
        "hostbuild.src.move": "could not move the verified source to {path}",
        "hostbuild.elf.header": "no ELF header",
        "hostbuild.elf.sections": "no section headers",
        "hostbuild.elf.offset": "offset outside the file",
        "hostbuild.elf.short": "short read",
        "hostbuild.elf.strings": "string table too large",
        "hostbuild.bench.no_array": "no JSON array in the llama-bench output",
        "hostbuild.bench.no_list": "the llama-bench output is not a list",
        "hostbuild.verify.name": "{name} is not the name of a llama.cpp program",
        "hostbuild.verify.missing": (
            "{name} is missing from the build ({folder}); a {name} found elsewhere, for example on PATH, is never "
            "used"),
        "hostbuild.verify.not_executable": "{name} in {folder} is not executable",
        "hostbuild.verify.no_elf": "{name} is not a readable ELF file ({why})",
        "hostbuild.verify.no_folder": "the build folder {folder} does not exist",
        "hostbuild.verify.arch": "{name} is built for {found}, not {wanted}",
        "hostbuild.verify.cxx": "{name} needs {lib}; device and container builds link the C++ runtime statically",
        "hostbuild.verify.lib": "{name} needs {lib}, which is neither in the build nor a system library",
        "hostbuild.verify.glibc": "the binaries need glibc {needed}, but the machine they are for has {there}",
        "hostbuild.verify.version_failed": "{name} --version failed (exit {code}): {output}",
        "hostbuild.verify.version_other":
            "{name} reports build {build}, commit {commit}; the pin is build {want_build}, commit {want_commit}",
        "hostbuild.verify.no_programs": "the build has neither llama-bench nor llama-server",
        "hostbuild.verify.devices_failed": "llama-bench --list-devices failed (exit {code}): {output}",
        "hostbuild.verify.tools": "llama-server did not refuse --tools (exit {code}): {output}",
        "hostbuild.verify.smoke_other": (
            "the model given for the smoke run is not the catalog's smoke-test model; an untrusted model never "
            "runs natively here (decision D23); not loaded"),
        "hostbuild.verify.smoke_hash": "the smoke-test model does not match its pinned sha256; not loaded",
        "hostbuild.verify.smoke_unread": "the smoke-test model cannot be read: {why}",
        "hostbuild.verify.smoke_failed": "llama-bench on the smoke-test model failed (exit {code}){hint}: {output}",
        "hostbuild.verify.smoke_json": "llama-bench wrote no usable JSON: {why}",
        "hostbuild.build.docker": "the Docker daemon is not reachable ({error})",
        "hostbuild.build.image": "the builder image could not be built: {why}",
        "hostbuild.build.no_id": "the plan has no build ID",
        "hostbuild.build.other_os":
            "{os} builds come with a later work package (Windows, macOS); this executor builds Linux binaries",
        "hostbuild.build.steps": "plans with more than one build step (Windows CUDA) are not run here",
        "hostbuild.build.toolkit":
            "{backend} builds need the toolkit provisioning of a later work package; build the CPU variant now",
        "hostbuild.build.conversion":
            "conversion tools are built inside the target's toolchain image, not by this executor",
        "hostbuild.build.nvidia": "builds in a prebuilt NVIDIA image come with the CUDA work package",
        "hostbuild.build.refused": "refusing the plan: {why}",
        "hostbuild.build.not_empty": "{folder} is not empty; every build starts in a new folder",
        "hostbuild.build.fetched":
            "configure tried to fetch or download something, which a build must never do: {lines}",
        "hostbuild.build.openmp": (
            "the plan builds with OpenMP, but CMake found no OpenMP runtime (Clang needs libomp, GCC libgomp); "
            "install it, or detect the toolchain again so the plan switches OpenMP off"),
        "hostbuild.build.tree": "{path} is not a {project} source tree",
        "hostbuild.build.placement": "a {placement} plan does not run natively here",
        "hostbuild.build.builder": "unknown builder {kind}",
        "hostbuild.build.toolchain": "a native build needs the detected toolchain",
        "hostbuild.build.no_native": "no native build on this machine: {problems}",
        "hostbuild.build.machine": "the plan is for {os}/{arch}, this machine is {host_os}/{host_arch}",
        "hostbuild.build.compiler": (
            "the plan was made for {planned}, but this machine has {found}: plan the build again (the build ID "
            "names the compiler)"),
        "hostbuild.build.native_flags":
            "-march/-mcpu=native expands differently than when the build was planned: plan it again",
        "hostbuild.build.toolchain_file": "a native build has no toolchain file",
        "hostbuild.build.ccache": "the plan uses ccache, but no ccache folder was given",
        "hostbuild.build.step": "{name} failed (exit {code}):\n{output}",
        "hostbuild.build.needs_docker": "a container build needs Docker",
        "hostbuild.build.no_container": "no container build: {why}. Start Docker, or build natively",
        "hostbuild.build.digest": "the builder base must be pinned by digest",
        "hostbuild.build.network": "the build container must have no network",
        "hostbuild.build.gcc": "runtime libraries come from a GCC toolchain; this plan builds with {compiler}",
        "hostbuild.build.lib": "the plan asks for the runtime library {lib}, which is not one this executor copies",
        "hostbuild.build.image_lib": (
            "the builder image's toolchain has no {lib} (the OpenMP runtime for the target's C library); build the "
            "builder image again"),
        "hostbuild.build.lib_copy": "{lib} could not be copied out of the builder image (exit {code})",
        "hostbuild.build.container_step": "{name} failed in the builder container (exit {code}):\n{output}",
        "hostbuild.build.image_compiler": "the builder image has no working {compiler} (exit {code})",
        "hostbuild.build.image_gcc": (
            "the builder image has GCC {found}, but the catalog names GCC {wanted} for {base}; the build ID would "
            "not describe the build"),
        "hostbuild.build.bin_link":
            "the build's bin folder is a link that leads outside the build folder; nothing was collected",
        "hostbuild.build.bin_plain": "{path} is not a plain folder",
        "hostbuild.build.no_bin": "the build produced no bin folder",
        "hostbuild.build.not_made": "the build did not produce {name}",
        "hostbuild.build.link_out": "{name} links out of the build folder",
        "hostbuild.build.link_foreign": "{name} links to {target}, which is not part of the build",
        "hostbuild.host.placement": "placement must be one of {known}",
        "hostbuild.host.other_os": (
            "self-built llama.cpp servers on {os} come with a later work package; until then `{prebuilt}` installs "
            "the official archive (not self-built)"),
        "hostbuild.host.no_native": (
            "no native build on this machine: {problems}. Install the missing tools with your package manager, or "
            "build in the builder container (--placement container)"),
        "hostbuild.host.no_engine": "no container engine",
        "hostbuild.host.nowhere":
            "llama.cpp cannot be built on this machine: {problems}, and {docker}. Ways out: {ways}",
        "hostbuild.host.no_pin":
            "configs/llama_runtime.yml has no llama_cpp.source: there is no pinned commit to build",
        "hostbuild.host.backend": "backend must be one of {known}",
        "hostbuild.host.profile": (
            "the hardware profile describes {os}/{arch}, but this machine is {host_os}/{host_arch}: probe this "
            "machine ({command})"),
        "hostbuild.host.no_plan": "no build plan for this machine: {why}",
        "hostbuild.host.vulkan":
            "{why}; until then `--backend vulkan` builds a Vulkan server, which also runs on NVIDIA GPUs",
        "hostbuild.host.no_source": "the pinned llama.cpp source is not available",
        "hostbuild.host.failed": "the {backend} build failed: {why}",
        "hostbuild.host.not_stored": "the {backend} build could not be stored: {why}",
        "hostbuild.host.cancelled": "the install was cancelled; nothing was built or activated",
        "hostbuild.host.cancelled_cpu": "the install was cancelled; the new CPU build was not activated",
        "hostbuild.host.cancelled_gpu": "the install was cancelled; the new GPU build was not activated",
        "hostbuild.host.ways": (
            "install the missing tools with your package manager (on Debian or Ubuntu: build-essential cmake "
            "ninja-build), or start Docker to build in the framework's builder container, or build on another "
            "machine of the same kind and import it ({export} there, {take_in} here). `{prebuilt}` installs the "
            "official archive instead (not self-built)"),
        "hostbuild.tool.none": "{name} was not found on this machine",
        "hostbuild.tool.no_plan":
            "there is no llama.cpp build plan for {os}/{arch} (linux, windows, macos on x86_64 or arm64)",
        "hostbuild.tool.cmake": "CMake was not found (install cmake, 3.15 or newer)",
        "hostbuild.tool.cmake_old": "CMake {found} is too old; the build needs {needed} or newer",
        "hostbuild.tool.ninja": "Ninja was not found (install ninja-build)",
        "hostbuild.tool.compiler": "no C and C++ compiler found (install build-essential, or gcc and g++)",
        "hostbuild.tool.families": "cc ({cc}) and c++ ({cxx}) are different compilers; make them the same family",
        "hostbuild.tool.unfit": "{compiler} is not a compiler for a native Linux build (GCC or Clang)",
        "hostbuild.tool.other_os": (
            "this machine runs {os}: native builds there come with later work packages (Windows, macOS); build on "
            "Linux or import a build"),
        "hostbuild.check.one": "{name}: {detail}",
        "hostbuild.host.stays": "{why}; the CPU build stays active",
        "hostbuild.host.role": "{backend}: {why}",
        "hostbuild.host.cancelled_plain": "the install was cancelled",
        "hostbuild.log_at": "{why} (log: {log})",
        "hostbuild.build.unknown_compiler": "an unknown compiler",
        "hostbuild.verify.sigill": "; SIGILL: the CPU baseline of the build is wrong for this CPU",
        "hostbuild.verify.ok": "verified",
        "hostbuild.verify.format_only": "format checked (the programs run on the target machine)",
        "hostbuild.verify.devices":
            "planned {planned}, found {found}: the build fell back to the CPU or the device is not usable",
        "hostbuild.verify.only_cpu": "only the CPU",
    },
    "de": {
        "hostbuild.store.id_form": "eine Build-ID besteht aus 64 (oder den ersten 16) kleinen Hexadezimalzeichen",
        "hostbuild.store.verified_in": "verified_in ist native oder container",
        "hostbuild.store.not_passed": "der Build {build} besteht seine Prüfung auf diesem Rechner nicht: {why}",
        "hostbuild.store.unread": "der Build in {path} ließ sich nicht wieder einlesen",
        "hostbuild.store.role": "role ist active oder fallback",
        "hostbuild.store.unknown": "es gibt keinen gespeicherten Build {build}",
        "hostbuild.store.not_intact": "es gibt keinen unversehrten gespeicherten Build {build}",
        "hostbuild.store.unverified": "der Build {build} hat die Prüfung auf diesem Rechner nicht bestanden",
        "hostbuild.store.manifest": "der Build {build} passt nicht zu seinem Manifest: {problems}",
        "hostbuild.import.no_archive": "{name} ist kein Build-Archiv (ein .tar.gz mit höchstens 4 GiB)",
        "hostbuild.import.unread": "{name} lässt sich nicht lesen: {why}",
        "hostbuild.import.no_manifest": "das Archiv hat keine gültige build.json und manifest.json dieses Frameworks",
        "hostbuild.import.id": "die Build-ID des Archivs fehlt oder widerspricht sich",
        "hostbuild.import.no_plan": "build.json hat keinen Plan",
        "hostbuild.import.bad_plan": "build.json hat keinen gültigen Plan: {why}",
        "hostbuild.import.commit":
            "der Build stammt aus dem Commit {commit}, dieses Framework ist aber auf {pinned} festgelegt",
        "hostbuild.import.machine": "der Build ist für {os}/{arch}, dieser Rechner ist {host_os}/{host_arch}",
        "hostbuild.import.id_hash":
            "die Build-ID des Archivs ist nicht der Hash seines Plans; das Archiv wurde verändert",
        "hostbuild.import.foreign_plan": "der Plan des Builds ist keiner, den dieses Framework macht: {why}",
        "hostbuild.import.no_files": "das Manifest nennt keine Dateien",
        "hostbuild.import.more": "das Archiv enthält mehr als einen Build: {names}",
        "hostbuild.import.unsafe_name": "das Manifest nennt eine unsichere Datei {name}",
        "hostbuild.import.bin": "die Dateien in bin/ sind nicht genau die des Manifests",
        "hostbuild.import.hash": "{name} passt nicht zum Manifest (sha256)",
        "hostbuild.import.link": "der Link {name} passt nicht zum Manifest",
        "hostbuild.import.lacks": "dem Build fehlt {name}",
        "hostbuild.import.too_big":
            "{name} würde zu mehr als einem Build entpackt (höchstens {files} Dateien und {mib} MiB)",
        "hostbuild.import.damaged": "{name} ist unsicher oder beschädigt: {why}",
        "hostbuild.import.declined": "der Import wurde nicht bestätigt; nichts wurde ausgeführt oder gespeichert",
        "hostbuild.import.failed": "der importierte Build hat seine Prüfung nicht bestanden: {why}",
        "hostbuild.store.failed": "der Build hat seine Prüfung nicht bestanden: {why}",
        "hostbuild.file.missing": "{name} fehlt",
        "hostbuild.file.changed": "{name} wurde verändert",
        "hostbuild.file.link": "der Link {name} fehlt oder wurde verändert",
        "hostbuild.file.foreign": "{name} gehört nicht zum Build",
        "hostbuild.src.no_pin": "configs/llama_runtime.yml hat kein llama_cpp.source (den festgelegten Commit).",
        "hostbuild.src.commit_form": "ein Commit besteht aus 40 kleinen Hexadezimalzeichen",
        "hostbuild.src.no_checkout": "{path} ist kein Git-Checkout",
        "hostbuild.src.other_commit": "{path} enthält den Commit {found}, nicht den festgelegten {pinned}",
        "hostbuild.src.changed":
            "{path} hat veränderte oder zusätzliche Dateien; der Ordner wird entfernt und neu geholt",
        "hostbuild.src.instead": "die Quelle enthält den Commit {found} statt des festgelegten {pinned}; abgelehnt",
        "hostbuild.src.url": "die Adresse des Repositorys darf nicht mit '-' beginnen",
        "hostbuild.src.manifest_big": "{name} ist zu groß für ein Manifest der Quelle",
        "hostbuild.src.no_manifest": "{name} ist kein Manifest der Quelle dieses Frameworks (Format {format})",
        "hostbuild.src.manifest_fields": "in {name} fehlen Felder, oder sie sind ungültig",
        "hostbuild.src.no_json": "{name} ist kein gültiges JSON",
        "hostbuild.src.bundle_commit": "{name} enthält den festgelegten Commit {commit} nicht",
        "hostbuild.src.no_bundle": "{name} ist kein Quell-Bündel (leer, keine Datei oder größer als {gib} GiB)",
        "hostbuild.src.unread": "{name} lässt sich nicht lesen: {why}",
        "hostbuild.src.bundle_other": (
            "{name} enthält den Commit {commit}, dieses Framework ist aber auf {pinned} festgelegt; die Quelle mit "
            "derselben Version des Frameworks exportieren"),
        "hostbuild.src.bundle_damaged":
            "{name} passt nicht zu seinem Manifest (Größe oder sha256): beim Übertragen beschädigt",
        "hostbuild.src.tag_form": "ein Tag von llama.cpp sieht aus wie b11429",
        "hostbuild.src.no_tag": "{repo} hat kein Tag {tag}",
        "hostbuild.src.tag_moved": "{tag} zeigt beim Original auf {commit}, der Katalog legt aber {pinned} fest",
        "hostbuild.src.no_git":
            "git wurde nicht gefunden; git installieren (damit wird die festgelegte Quelle geholt und geprüft)",
        "hostbuild.src.git_failed": "git {command} ist fehlgeschlagen (Exit-Code {code}): {output}",
        "hostbuild.src.git_timeout": "git {command} wurde nicht innerhalb von {seconds} s fertig",
        "hostbuild.src.git_start": "git konnte nicht starten: {why}",
        "hostbuild.src.move": "die geprüfte Quelle ließ sich nicht nach {path} verschieben",
        "hostbuild.elf.header": "kein ELF-Kopf",
        "hostbuild.elf.sections": "keine Abschnittsköpfe",
        "hostbuild.elf.offset": "eine Position liegt außerhalb der Datei",
        "hostbuild.elf.short": "die Datei endet zu früh",
        "hostbuild.elf.strings": "die Zeichentabelle ist zu groß",
        "hostbuild.bench.no_array": "die Ausgabe von llama-bench enthält keine JSON-Liste",
        "hostbuild.bench.no_list": "die Ausgabe von llama-bench ist keine Liste",
        "hostbuild.verify.name": "{name} ist kein Programm von llama.cpp",
        "hostbuild.verify.missing": (
            "{name} fehlt im Build ({folder}); ein anderswo gefundenes {name}, zum Beispiel aus dem PATH, wird nie "
            "benutzt"),
        "hostbuild.verify.not_executable": "{name} in {folder} ist nicht ausführbar",
        "hostbuild.verify.no_elf": "{name} ist keine lesbare ELF-Datei ({why})",
        "hostbuild.verify.no_folder": "der Build-Ordner {folder} existiert nicht",
        "hostbuild.verify.arch": "{name} ist für {found} gebaut, nicht für {wanted}",
        "hostbuild.verify.cxx":
            "{name} braucht {lib}; Builds für Geräte und Container binden die C++-Laufzeit statisch ein",
        "hostbuild.verify.lib": "{name} braucht {lib}, und das liegt weder im Build noch ist es eine Systembibliothek",
        "hostbuild.verify.glibc": "die Programme brauchen glibc {needed}, der Zielrechner hat aber {there}",
        "hostbuild.verify.version_failed": "{name} --version ist fehlgeschlagen (Exit-Code {code}): {output}",
        "hostbuild.verify.version_other":
            "{name} meldet Build {build}, Commit {commit}; festgelegt sind Build {want_build}, Commit {want_commit}",
        "hostbuild.verify.no_programs": "der Build hat weder llama-bench noch llama-server",
        "hostbuild.verify.devices_failed": "llama-bench --list-devices ist fehlgeschlagen (Exit-Code {code}): {output}",
        "hostbuild.verify.tools": "llama-server hat --tools nicht abgelehnt (Exit-Code {code}): {output}",
        "hostbuild.verify.smoke_other": (
            "das Modell für den Probelauf ist nicht das festgelegte aus dem Katalog; ein nicht vertrautes Modell "
            "läuft hier nie direkt (Entscheidung D23); nicht geladen"),
        "hostbuild.verify.smoke_hash":
            "das Modell für den Probelauf passt nicht zu seinem festgelegten sha256; nicht geladen",
        "hostbuild.verify.smoke_unread": "das Modell für den Probelauf lässt sich nicht lesen: {why}",
        "hostbuild.verify.smoke_failed":
            "llama-bench ist mit dem Modell für den Probelauf fehlgeschlagen (Exit-Code {code}){hint}: {output}",
        "hostbuild.verify.smoke_json": "llama-bench hat kein brauchbares JSON geschrieben: {why}",
        "hostbuild.build.docker": "der Docker-Dienst ist nicht erreichbar ({error})",
        "hostbuild.build.image": "das Builder-Image ließ sich nicht bauen: {why}",
        "hostbuild.build.no_id": "der Plan hat keine Build-ID",
        "hostbuild.build.other_os": (
            "Builds für {os} kommen mit einem späteren Arbeitspaket (Windows, macOS); hier entstehen "
            "Linux-Programme"),
        "hostbuild.build.steps": "Pläne mit mehr als einem Build-Schritt (CUDA unter Windows) laufen hier nicht",
        "hostbuild.build.toolkit": (
            "Builds für {backend} brauchen das Toolkit aus einem späteren Arbeitspaket; bis dahin die CPU-Variante "
            "bauen"),
        "hostbuild.build.conversion": "Konvertierungswerkzeuge entstehen im Toolchain-Image des Targets, nicht hier",
        "hostbuild.build.nvidia": "Builds in einem fertigen Image von NVIDIA kommen mit dem Arbeitspaket CUDA",
        "hostbuild.build.refused": "der Plan wird abgelehnt: {why}",
        "hostbuild.build.not_empty": "{folder} ist nicht leer; jeder Build beginnt in einem neuen Ordner",
        "hostbuild.build.fetched": "configure wollte etwas holen oder herunterladen, was ein Build nie darf: {lines}",
        "hostbuild.build.openmp": (
            "der Plan baut mit OpenMP, CMake fand aber keine OpenMP-Laufzeit (Clang braucht libomp, GCC libgomp); "
            "installieren oder die Toolchain neu erkennen lassen, dann schaltet der Plan OpenMP ab"),
        "hostbuild.build.tree": "{path} ist kein Quellbaum von {project}",
        "hostbuild.build.placement": "ein Plan für {placement} läuft hier nicht direkt",
        "hostbuild.build.builder": "unbekannter Builder {kind}",
        "hostbuild.build.toolchain": "ein direkter Build braucht die erkannte Toolchain",
        "hostbuild.build.no_native": "kein direkter Build auf diesem Rechner: {problems}",
        "hostbuild.build.machine": "der Plan ist für {os}/{arch}, dieser Rechner ist {host_os}/{host_arch}",
        "hostbuild.build.compiler": (
            "der Plan entstand für {planned}, dieser Rechner hat aber {found}: den Build neu planen (die Build-ID "
            "nennt den Compiler)"),
        "hostbuild.build.native_flags":
            "-march/-mcpu=native bedeutet hier etwas anderes als bei der Planung des Builds: neu planen",
        "hostbuild.build.toolchain_file": "ein direkter Build hat keine Toolchain-Datei",
        "hostbuild.build.ccache": "der Plan nutzt ccache, es wurde aber kein Ordner dafür angegeben",
        "hostbuild.build.step": "{name} ist fehlgeschlagen (Exit-Code {code}):\n{output}",
        "hostbuild.build.needs_docker": "ein Build im Container braucht Docker",
        "hostbuild.build.no_container": "kein Build im Container: {why}. Docker starten oder direkt bauen",
        "hostbuild.build.digest": "die Basis des Builders muss über ihren Digest festgelegt sein",
        "hostbuild.build.network": "der Build-Container darf kein Netz haben",
        "hostbuild.build.gcc": "Laufzeitbibliotheken kommen aus einer GCC-Toolchain; dieser Plan baut mit {compiler}",
        "hostbuild.build.lib": "der Plan verlangt die Laufzeitbibliothek {lib}, die hier nicht kopiert wird",
        "hostbuild.build.image_lib": (
            "der Toolchain des Builder-Images fehlt {lib} (die OpenMP-Laufzeit für die C-Bibliothek des Ziels); "
            "das Builder-Image neu bauen"),
        "hostbuild.build.lib_copy": "{lib} ließ sich nicht aus dem Builder-Image kopieren (Exit-Code {code})",
        "hostbuild.build.container_step":
            "{name} ist im Builder-Container fehlgeschlagen (Exit-Code {code}):\n{output}",
        "hostbuild.build.image_compiler": "das Builder-Image hat keinen funktionierenden {compiler} (Exit-Code {code})",
        "hostbuild.build.image_gcc": (
            "das Builder-Image hat GCC {found}, der Katalog nennt aber GCC {wanted} für {base}; die Build-ID würde "
            "den Build nicht beschreiben"),
        "hostbuild.build.bin_link":
            "der Ordner bin des Builds ist ein Link nach außerhalb des Build-Ordners; es wurde nichts übernommen",
        "hostbuild.build.bin_plain": "{path} ist kein einfacher Ordner",
        "hostbuild.build.no_bin": "der Build hat keinen Ordner bin erzeugt",
        "hostbuild.build.not_made": "der Build hat {name} nicht erzeugt",
        "hostbuild.build.link_out": "{name} verweist aus dem Build-Ordner hinaus",
        "hostbuild.build.link_foreign": "{name} verweist auf {target}, das nicht zum Build gehört",
        "hostbuild.host.placement": "placement ist eines von {known}",
        "hostbuild.host.other_os": (
            "selbst gebaute llama.cpp-Server unter {os} kommen mit einem späteren Arbeitspaket; bis dahin "
            "installiert `{prebuilt}` das offizielle Archiv (nicht selbst gebaut)"),
        "hostbuild.host.no_native": (
            "kein direkter Build auf diesem Rechner: {problems}. Die fehlenden Werkzeuge mit der Paketverwaltung "
            "installieren oder im Builder-Container bauen (--placement container)"),
        "hostbuild.host.no_engine": "keine Container-Engine",
        "hostbuild.host.nowhere":
            "llama.cpp lässt sich auf diesem Rechner nicht bauen: {problems}, und {docker}. Auswege: {ways}",
        "hostbuild.host.no_pin":
            "configs/llama_runtime.yml hat kein llama_cpp.source: Es gibt keinen festgelegten Commit zum Bauen",
        "hostbuild.host.backend": "backend ist eines von {known}",
        "hostbuild.host.profile": (
            "das Hardware-Profil beschreibt {os}/{arch}, dieser Rechner ist aber {host_os}/{host_arch}: diesen "
            "Rechner erfassen ({command})"),
        "hostbuild.host.no_plan": "kein Build-Plan für diesen Rechner: {why}",
        "hostbuild.host.vulkan":
            "{why}; bis dahin baut `--backend vulkan` einen Vulkan-Server, der auch auf NVIDIA-GPUs läuft",
        "hostbuild.host.no_source": "die festgelegte Quelle von llama.cpp ist nicht verfügbar",
        "hostbuild.host.failed": "der Build für {backend} ist fehlgeschlagen: {why}",
        "hostbuild.host.not_stored": "der Build für {backend} ließ sich nicht speichern: {why}",
        "hostbuild.host.cancelled": "die Installation wurde abgebrochen; nichts wurde gebaut oder aktiviert",
        "hostbuild.host.cancelled_cpu": "die Installation wurde abgebrochen; der neue CPU-Build wurde nicht aktiviert",
        "hostbuild.host.cancelled_gpu": "die Installation wurde abgebrochen; der neue GPU-Build wurde nicht aktiviert",
        "hostbuild.host.ways": (
            "die fehlenden Werkzeuge mit der Paketverwaltung installieren (unter Debian oder Ubuntu: "
            "build-essential cmake ninja-build) oder Docker starten und im Builder-Container des Frameworks bauen "
            "oder auf einem anderen Rechner derselben Art bauen und den Build importieren (dort {export}, hier "
            "{take_in}). `{prebuilt}` installiert stattdessen das offizielle Archiv (nicht selbst gebaut)"),
        "hostbuild.tool.none": "{name} wurde auf diesem Rechner nicht gefunden",
        "hostbuild.tool.no_plan":
            "es gibt keinen Build-Plan von llama.cpp für {os}/{arch} (linux, windows, macos auf x86_64 oder arm64)",
        "hostbuild.tool.cmake": "CMake wurde nicht gefunden (cmake installieren, 3.15 oder neuer)",
        "hostbuild.tool.cmake_old": "CMake {found} ist zu alt; der Build braucht {needed} oder neuer",
        "hostbuild.tool.ninja": "Ninja wurde nicht gefunden (ninja-build installieren)",
        "hostbuild.tool.compiler":
            "kein Compiler für C und C++ gefunden (build-essential installieren oder gcc und g++)",
        "hostbuild.tool.families":
            "cc ({cc}) und c++ ({cxx}) sind verschiedene Compiler; beide müssen aus derselben Familie sein",
        "hostbuild.tool.unfit": "{compiler} ist kein Compiler für einen direkten Linux-Build (GCC oder Clang)",
        "hostbuild.tool.other_os": (
            "auf diesem Rechner läuft {os}: Direkte Builds kommen dort mit späteren Arbeitspaketen (Windows, "
            "macOS); unter Linux bauen oder einen Build importieren"),
        "hostbuild.check.one": "{name}: {detail}",
        "hostbuild.host.stays": "{why}; der CPU-Build bleibt aktiv",
        "hostbuild.host.role": "{backend}: {why}",
        "hostbuild.host.cancelled_plain": "die Installation wurde abgebrochen",
        "hostbuild.log_at": "{why} (Protokoll: {log})",
        "hostbuild.build.unknown_compiler": "einen unbekannten Compiler",
        "hostbuild.verify.sigill": "; SIGILL: Die CPU-Grundlage des Builds passt nicht zu dieser CPU",
        "hostbuild.verify.ok": "geprüft",
        "hostbuild.verify.format_only": "Format geprüft (die Programme laufen auf dem Zielrechner)",
        "hostbuild.verify.devices": (
            "geplant {planned}, gefunden {found}: Der Build ist auf die CPU ausgewichen, oder das Gerät ist nicht "
            "nutzbar"),
        "hostbuild.verify.only_cpu": "nur die CPU",
    },
}

__all__ = ["TEXTS"]
