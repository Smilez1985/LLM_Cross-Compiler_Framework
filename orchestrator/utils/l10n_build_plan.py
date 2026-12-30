#!/usr/bin/env python3
"""
Why there is no build plan of llama.cpp for a machine, the notes of a plan, the dependencies a build fetches and the
pinned downloads, in English and German (runtime/build/recipe.py, runtime/build/deps.py, utils/download.py). Sentences
of utils/said.py: the commands, the log and what an AI reads stay English, a window reads its own language.
"""

TEXTS = {
    "en": {
        "buildplan.host_os": "build host OS {os} is not supported (linux, windows, macos)",
        "buildplan.host_arch": "build host architecture {arch} is not supported (x86_64, arm64)",
        "buildplan.form.compiler": "compiler must look like gcc-13.3.0 or clang-19.1.5",
        "buildplan.form.version": "{name} must be a dotted version number",
        "buildplan.form.image": "base_image is not an image reference",
        "buildplan.form.cuda_image": "cuda_image is not an image id of the catalog",
        "buildplan.form.libc": "base_libc must be glibc or musl",
        "buildplan.form.native": "native_expansion contains unexpected characters",
        "buildplan.form.openmp": "openmp must be true, false or unset",
        "buildplan.read.mapping": "{what} is not a mapping",
        "buildplan.read.text": "{what} is not text",
        "buildplan.read.plan": "the plan is not a mapping",
        "buildplan.read.steps": "the plan has no build steps",
        "buildplan.read.option": "option {name} has unexpected characters",
        "buildplan.read.targets": "the targets of a build step are not a list of names",
        "buildplan.read.version": "recipe_version is not a number",
        "buildplan.read.notes": "notes is not a list",
        "buildplan.read.used": "cpu_features.used is not a list of feature names",
        "buildplan.read.unusable": "cpu_features.unusable is not a list of features with their reason",
        "buildplan.option.never": "{name} must never be set: {why}",
        "buildplan.option.script": "{name} makes CMake run a CMake script, which can set any option",
        "buildplan.option.off": "{name} must be OFF on every build: {why}",
        "buildplan.option.fetch": "FETCHCONTENT_FULLY_DISCONNECTED must be ON on every build",
        "buildplan.option.subprocess": "LLAMA_SUBPROCESS must be OFF on every build (decision D22)",
        "buildplan.no_os": (
            "the recipe has no plan for OS {os} yet (supported: linux, windows, macos); a build on the device "
            "itself is not offered for it either"),
        "buildplan.no_libc": "the recipe has no plan for C library {libc} on {os} yet (supported: {known})",
        "buildplan.libc_version": "LIBC_VERSION is not a version number",
        "buildplan.place.native": (
            "a {placement} build runs on the machine itself, but the build host is {host} and the profile "
            "describes {machine}"),
        "buildplan.place.container": "container builds produce Linux binaries; this profile describes {machine}",
        "buildplan.place.cross": "a container build runs on the build host ({host}); for {machine} use a cross build",
        "buildplan.place.linux_only":
            "the host runtime from a container build runs on Linux only; on {os} build it natively",
        "buildplan.place.device": "a device runtime is built natively on the device or as a cross build",
        "buildplan.place.other": "a cross build is for another machine: purpose device-runtime",
        "buildplan.place.windows": (
            "Windows binaries are built on Windows: build on that PC (native) or on another Windows PC with the "
            "same architecture ({arch}) and import the build"),
        "buildplan.place.itself": "{os} binaries are only built on the machine itself (placement native)",
        "buildplan.cap_form": "a GPU<n>_COMPUTE_CAP value is not major.minor",
        "buildplan.cuda.caps": (
            "CUDA needs the compute capability of every NVIDIA GPU, and {names} is missing: probe the machine "
            "again with the NVIDIA driver loaded"),
        "buildplan.why.tools": "conversion tools are CPU builds",
        "buildplan.why.metal": "Apple Silicon: Metal",
        "buildplan.why.no_cuda_cross": "CUDA cross builds are not offered",
        "buildplan.why.mali": "Vulkan on Mali only after llama-bench shows it beats the CPU build (decision D8)",
        "buildplan.cuda.archives": "CUDA {version} has no {os}/{arch} archives",
        "buildplan.cuda.glibc": (
            "NVIDIA's CUDA toolkit is built for glibc, not {other} (decision 8: the build follows the machine's C "
            "library)"),
        "buildplan.cuda.unknown": (
            "the driver's CUDA version is unknown (NVIDIA_DRIVER_CUDA_MAX): probe again with the NVIDIA driver "
            "loaded"),
        "buildplan.cuda.max_form": "NVIDIA_DRIVER_CUDA_MAX is not a version",
        "buildplan.cuda.cap": "CUDA {version} supports compute capability {min} to {max}, not {cap}",
        "buildplan.cuda.msvc": "CUDA {version} accepts MSVC {min} to {max}, not {there}",
        "buildplan.cuda.compiler": "CUDA {version} accepts {compiler} {min} to {max}, not {there}",
        "buildplan.cuda.cmake_unread":
            "the CMake version {there} cannot be read; CUDA builds need CMake {needed} or newer",
        "buildplan.cuda.cmake": "CUDA builds need CMake {needed} or newer, not {there}",
        "buildplan.cuda.none": "the catalog lists no CUDA toolkit",
        "buildplan.cuda.no_image": "prebuilt CUDA image {image} is not in the catalog",
        "buildplan.cuda.unpinned": "CUDA {version} is not a pinned toolkit of the catalog",
        "buildplan.base.no_libc": "the profile has no LIBC: probe the machine again before a build for it",
        "buildplan.base.none": "the catalog has no builder base for {libc}",
        "buildplan.base.no_version": (
            "the profile has no LIBC_VERSION; the builder base must not have a newer {libc} than the machine: "
            "probe it again before a build for it"),
        "buildplan.base.version_form": "the profile's LIBC_VERSION {version} is not a version: probe the machine again",
        "buildplan.base.too_old": (
            "{libc} {version} on the machine is older than every builder base (oldest: {base} with {oldest}); "
            "upgrade its OS or build on the device itself"),
        "buildplan.note.arm_unknown": (
            "upstream's ARM CPU variants include armv9.2-a+sme, which needs {needed}; the compiler version is not "
            "known (unverified)"),
        "buildplan.arm_variants": (
            "the probe could not tell this machine's CPU features, so all of upstream's ARM CPU variants would be "
            "built, and they include armv9.2-a+sme, which needs {needed}; {where} {compiler} {version}. Probe the "
            "machine again with hardware_probe.py or hardware_probe.sh (both read its CPU features), and the build "
            "uses exactly those"),
        "buildplan.note.avx512": (
            "SUPPORTS_AVX512 is ON, but GGML_AVX512 also compiles for {names}, which the probe's CPU flags do not "
            "name (a Xeon Phi has AVX-512 F without BW, VL and DQ; a probe without CPU flags cannot tell): the "
            "AVX2 plan, no AVX-512"),
        "buildplan.note.without": "{name} is ON without {base} in the probe; not used",
        "buildplan.note.avx512_more":
            "GGML_AVX512 also enables AVX-512 CD, VL, DQ and BW (every AVX-512 CPU since Skylake-X)",
        "buildplan.gfx.missing": "GPU{gpu}_GFX_TARGET is missing: the HIP build needs the gfx target of every AMD GPU",
        "buildplan.gfx.form": "GPU{gpu}_GFX_TARGET is not a gfx target",
        "buildplan.arg.purpose": "purpose must be one of {known}",
        "buildplan.arg.placement": "placement must be one of {known}",
        "buildplan.arg.backend": "backend must be one of {known}",
        "buildplan.arg.profile": "expected a parsed HardwareProfile",
        "buildplan.whisper": "whisper.cpp is built for a board only: purpose device-runtime, a cross build, the CPU",
        "buildplan.no_pin": "configs/llama_runtime.yml has no {project}.source: there is no pinned commit to build",
        "buildplan.cuda.container_only": "a prebuilt NVIDIA image is only used for container builds",
        "buildplan.note.reprobe": "the profile is converted or incomplete; probe the machine again for a tuned build",
        "buildplan.note.backend": "backend {backend}: {why}",
        "buildplan.tools_cpu": "conversion tools are CPU builds here (GPU host tools are a later step)",
        "buildplan.windows_clang": (
            "Windows builds compile the CPU part with Clang (decision D9; MSVC only hosts nvcc), but the build "
            "machine reports {compiler} {version}: install the Visual Studio component 'C++ Clang tools for "
            "Windows' and probe again"),
        "buildplan.tools_image":
            "conversion tools are built in the target's toolchain image: ToolchainInfo.base_image must name it",
        "buildplan.cuda.image_glibc": "the prebuilt CUDA images are glibc based",
        "buildplan.note.nvidia_image": (
            "prebuilt NVIDIA image (explicit opt-in, decision D6), not a toolkit provisioned from the pinned "
            "manifest"),
        "buildplan.note.old_gcc": (
            "{base} has GCC {version}, below upstream's oldest tested compiler (GCC 11); whether the pin builds "
            "with it is unverified"),
        "buildplan.note.unknown_off": "CPU features the probe could not tell are left out (treated as OFF)",
        "buildplan.note.all_variants": (
            "CPU features the probe could not tell: all CPU variants are built and the best one is chosen at run "
            "time"),
        "buildplan.note.musl": "musl cross build with clang and the target's sysroot (unverified)",
        "buildplan.note.clang_openmp": (
            "Clang without a usable OpenMP runtime (libomp): ggml's own thread pool (GGML_OPENMP=OFF); install "
            "libomp (for example libomp-dev) and detect the toolchain again for an OpenMP build"),
        "buildplan.note.no_openmp": "the compiler cannot build OpenMP code: ggml's own thread pool (GGML_OPENMP=OFF)",
        "buildplan.cuda.need_caps": "CUDA needs the compute capability of every NVIDIA GPU (GPU<n>_COMPUTE_CAP)",
        "buildplan.cuda.no_cross": "CUDA cross builds are not offered; build on that machine",
        "buildplan.cuda.x86": "CUDA builds are offered for x86_64 machines only",
        "buildplan.note.caps": "real code for compute {caps} only: another GPU needs a rebuild",
        "buildplan.note.no_vulkan": "the probe found no Vulkan loader on the machine",
        "buildplan.note.mali": "Vulkan on Mali: keep it only if llama-bench beats the CPU build (decision D8)",
        "buildplan.rocm.linux": "self-built HIP (ROCm) is offered on Linux only; on Windows use Vulkan",
        "buildplan.rocm.native": "HIP builds run on the machine itself, with the ROCm installation of its user",
        "buildplan.rocm.gpu": "ROCm needs an AMD GPU with a gfx target",
        "buildplan.rocm.form": "ROCM_VERSION is not a version number",
        "buildplan.rocm.old": "llama.cpp's HIP backend needs ROCm 6.1 or newer, not {version}",
        "buildplan.note.rocm": "ROCm version unknown; llama.cpp's HIP backend needs 6.1 or newer",
        "buildplan.metal.macos": "Metal exists on macOS only",
        "buildplan.note.macos": "macOS builds are untested (no Mac in the maintainer's hardware)",
        "buildplan.option.refused": "refusing option {name}: unexpected characters",
        "buildplan.sme.unknown":
            "compiler too old or not known: +sme needs {needed}, and the build's compiler version is not known",
        "buildplan.sme.old": "compiler too old: +sme needs {needed}, and the build compiles with {compiler} {version}",
        "buildplan.builds_on": "builds on {base}, which the build does not use",
        "buildplan.avx512_reason": "GGML_AVX512 also compiles for {names}, which the probe's CPU flags do not name",
        "buildplan.dep.no_https": "{url} is not an https address; a dependency comes from where llama.cpp names it",
        "buildplan.dep.https_only": "a dependency is fetched over https only",
        "buildplan.dep.commit": "the fetched source has no valid commit",
        "buildplan.dep.http": "the download failed: HTTP {status}",
        "buildplan.dep.too_big": "the archive is larger than the cap; refusing it",
        "buildplan.dep.link": "the archive holds a link or device ({name}); refusing it",
        "buildplan.dep.outside": "the archive holds a path outside its folder ({name}); refusing it",
        "buildplan.dep.member": "the archive holds a member that is not allowed ({why}); refusing it",
        "buildplan.dep.unpack": "the archive could not be unpacked ({error})",
        "buildplan.dep.name": "a dependency's name or pin is not a plain word",
        "buildplan.dep.changed": (
            "{what} in the dependency cache does not match the sha256 recorded when it was fetched; it is not "
            "used. Delete it in the build dependencies list and fetch it again."),
        "buildplan.dep.git": "the git metadata of {what} could not be removed; it was not kept.",
        "buildplan.dep.declared": "{what} does not have the {algo} the pinned llama.cpp declares; it was not kept.",
        "buildplan.dep.kind": "unknown dependency kind {kind}",
        "buildplan.dep.other": (
            "{what} ({version}) is not what was fetched before: its sha256 differs from the one recorded on the "
            "first fetch, so the source changed under the same pin. It was not kept."),
        "buildplan.dep.gone": "{what} was fetched but is no longer in the cache; run the build again.",
        "buildplan.dep.here": "{what}: {source}, {version}, in the dependency cache ({size} bytes, sha256 {sha}...)",
        "buildplan.dep.first": "{what}: fetched before the build from {source}, {version}, about {mb} MB (estimate)",
        "buildplan.dep.fetching": "Fetching {what} ({source}, {version}) before the build...",
        "buildplan.dep.person": "Only the person deletes build dependencies, in the GUI or at a terminal.",
        "buildplan.dep.no_trash": "The trash is not available; nothing was deleted.",
        "buildplan.dep.no_audit": "The audit log is not available, so nothing was deleted.",
        "buildplan.dep.audit_failed": "The audit log cannot record the deletion; nothing was deleted.",
        "buildplan.dl.space": "Not enough free disk space in {folder} for {what}: {needed} needed, {free} free.",
        "buildplan.dl.unpinned": "No sha256 and size pinned for {name}; refusing to download it.",
        "buildplan.dl.stopped": "The download of {name} was stopped; the part is kept for a resume.",
        "buildplan.dl.attempts":
            "Download of {name} did not complete after {attempts} attempts; run the command again to resume.",
        "buildplan.dl.redirected": "Refusing a download that was redirected away from HTTPS: {url}",
        "buildplan.dl.http": "Download of {name} failed: HTTP {status}",
        "buildplan.dl.size": "{name} has {there} bytes on the server, but {pinned} are pinned; refusing it.",
        "buildplan.dl.certificate": (
            "Download of {name} failed: the TLS certificate of {host} could not be verified (behind a proxy that "
            "inspects TLS, its CA certificate belongs in REQUESTS_CA_BUNDLE)."),
        "buildplan.dl.failed": "Download of {name} failed ({error}).",
        "buildplan.dl.write":
            "Could not write {path}: {why}. The partial download is kept and resumes on the next run.",
        "buildplan.dl.pin": (
            "{name} does not match its pin (expected {size} bytes, sha256 {sha}; got {there} bytes, {there_sha}). "
            "The file was deleted and will not be used."),
        "buildplan.dl.no_https": "Refusing to download {name} without HTTPS: {url}",
        "buildplan.dl.key_redirect": "Refusing a redirect of {name}: a request with a key is not sent on",
        "buildplan.dl.too_big": "{name} is larger than {max} bytes; refusing it.",
        "buildplan.dl.broken": "Download of {name} failed: {error}",
        "buildplan.no_bf16":
            "the pin has no BF16 kernel for ARM: its ggml-cpu build files neither check nor tag BF16 on ARM",
        "buildplan.hf.repo": "'{repo}' is not a Hugging Face repository id (owner/name).",
        "buildplan.hf.revision": "A revision is a 40-character commit hash.",
        "buildplan.hf.left": "Refusing a download that left Hugging Face's own servers.",
        "buildplan.hf.refused": "Hugging Face refused {name} (HTTP {status}).",
        "buildplan.hf.stopped": "The download of {name} was stopped; the part already downloaded is kept.",
        "buildplan.hf.no_commit": "No commit pinned; refusing to download.",
        "buildplan.hf.no_size": "The Hub lists no size for {name}; refusing to download it.",
        "buildplan.hf.attempts":
            "Download of {name} did not complete after {attempts} attempts; start it again to resume.",
        "buildplan.hf.no_model": "'{repo}' cannot be fetched as a model of the knowledge base.",
        "buildplan.hf.commit_unknown":
            "The commit of {repo} could not be found out on Hugging Face; nothing was downloaded.",
        "buildplan.hf.gated": (
            "{repo} is gated or private; the knowledge base's models are downloaded only from public repositories, "
            "without a token."),
        "buildplan.hf.no_file_nothing": "{repo} has no file {name} at commit {commit}; nothing was downloaded.",
        "buildplan.hf.file_name": "That file name cannot be used as a file on this computer.",
        "buildplan.hf.no_file": "{repo} has no file '{name}' at commit {commit}.",
        "buildplan.hf.lists_no_size": "Hugging Face lists no size for {name}; it is not downloaded.",
        "buildplan.acp.https": "only HTTPS downloads are fetched",
        "buildplan.acp.no_answer": "the server did not answer ({error})",
        "buildplan.acp.redirected": "the download was redirected away from HTTPS",
        "buildplan.acp.no_size": "the server gives no size for it (HTTP {status})",
        "buildplan.acp.registry": "The ACP registry could not be fetched: {why}",
        "buildplan.acp.failed": "The download of {name} failed: {why}",
        "buildplan.vendor.failed": "{name} could not be downloaded: {why}",
        "buildplan.service.kept": "the key is kept in the store service",
        "buildplan.service.failed": "the call through the store service failed: {why}",
        "buildplan.service.no_secret": "the secret {name} is not stored",
        "buildplan.service.http": "the balance: HTTP {status}",
        "buildplan.index.cached": "offline, using the cached index: {why}",
        "buildplan.backend.refused": "{backend} would fit ({why}), but {refusal}",
        "buildplan.no_arch": "the recipe has no plan for architecture {arch} yet (supported: x86_64, arm64)",
        "buildplan.no_arch_features": (
            "the recipe has no plan for architecture {arch} yet (supported: x86_64, arm64); the probe found these "
            "CPU features: {features}"),
        "buildplan.why.cuda": "NVIDIA GPU(s), compute {caps}: CUDA {version}",
        "buildplan.why.no_toolkit": "no pinned CUDA toolkit fits: {why}",
        "buildplan.why.vulkan": "a GPU on which the Vulkan build beats the CPU",
        "buildplan.why.cpu": "CPU build",
        "buildplan.cuda.driver":
            "CUDA {version} is newer than the driver supports (CUDA {max}); a newer driver allows it",
        "buildplan.cuda.update": (
            "CUDA {version} is newer than the driver supports (CUDA {max}): update the NVIDIA driver to use the "
            "newer CUDA build"),
        "buildplan.cuda.this_libc": "this machine's C library",
        "buildplan.where.base": "the builder base {base} has",
        "buildplan.where.machine": "the build machine has",
        "buildplan.either": "{first} or {second}",
        "buildplan.dep.missing_tag": (
            "The module needs {what} ({source}, tag {version}), which is not in the dependency cache, and offline "
            "mode is on, so nothing is downloaded. Fetch it while online: switch offline mode off and fetch it in "
            "the build dependencies window, or start this build once online; then build again."),
        "buildplan.dep.missing_version": (
            "The module needs {what} ({source}, version {version}), which is not in the dependency cache, and "
            "offline mode is on, so nothing is downloaded. Fetch it while online: switch offline mode off and "
            "fetch it in the build dependencies window, or start this build once online; then build again."),
        "buildplan.dep.what.boringssl": "BoringSSL, the TLS library llama-server can be built with",
        "buildplan.dep.what.libressl": "LibreSSL, the TLS library llama-server can be built with",
        "buildplan.dep.what.kleidiai": "KleidiAI, Arm's optimized CPU kernels",
        "buildplan.dl.staging": "Another build is staging the same model commit and did not finish within 15 minutes; "
                                "try again later.",
        "buildplan.dl.busy": "{path} is in use by another command or window of the framework; try again when it has "
                             "finished.",
        "buildplan.dl.the_download": "the download",
        "buildplan.hf.offline": "Hugging Face is not used in offline mode.",
        "buildplan.hf.gated_no_access": "{what}: the repository is gated and the stored token has no access.",
        "buildplan.hf.revision_missing": "{what}: that revision does not exist.",
        "buildplan.hf.repo_missing": "{what}: no such repository (or a private one the stored token cannot read).",
        "buildplan.hf.unreachable": "{what}: Hugging Face could not be reached or answered with an error ({error}).",
        "buildplan.hf.lookup": "The lookup of {repo} failed",
        "buildplan.hf.list": "Hugging Face could not list {repo}",
        "buildplan.hf.mismatch": (
            "{name} does not match what Hugging Face lists for commit {commit} (expected {expected}; got {got}). "
            "It was deleted and is not used."),
        "buildplan.dl.what.licence": "the licence text",
        "buildplan.dl.what.rates": "the ECB's reference rates",
        "buildplan.dl.what.balance": "the balance",
        "buildplan.dl.what.prices": "OpenRouter's model list",
    },
    "de": {
        "buildplan.host_os":
            "das Betriebssystem {os} des Build-Rechners wird nicht unterstützt (linux, windows, macos)",
        "buildplan.host_arch": "die Architektur {arch} des Build-Rechners wird nicht unterstützt (x86_64, arm64)",
        "buildplan.form.compiler": "der Compiler sieht aus wie gcc-13.3.0 oder clang-19.1.5",
        "buildplan.form.version": "{name} ist eine Versionsnummer mit Punkten",
        "buildplan.form.image": "base_image ist kein Verweis auf ein Image",
        "buildplan.form.cuda_image": "cuda_image ist keine Image-ID aus dem Katalog",
        "buildplan.form.libc": "base_libc ist glibc oder musl",
        "buildplan.form.native": "native_expansion enthält unerwartete Zeichen",
        "buildplan.form.openmp": "openmp ist true, false oder nicht gesetzt",
        "buildplan.read.mapping": "{what} ist keine Zuordnung",
        "buildplan.read.text": "{what} ist kein Text",
        "buildplan.read.plan": "der Plan ist keine Zuordnung",
        "buildplan.read.steps": "der Plan hat keine Build-Schritte",
        "buildplan.read.option": "die Option {name} hat unerwartete Zeichen",
        "buildplan.read.targets": "die Ziele eines Build-Schritts sind keine Liste von Namen",
        "buildplan.read.version": "recipe_version ist keine Zahl",
        "buildplan.read.notes": "notes ist keine Liste",
        "buildplan.read.used": "cpu_features.used ist keine Liste von Merkmalen",
        "buildplan.read.unusable": "cpu_features.unusable ist keine Liste von Merkmalen mit ihrem Grund",
        "buildplan.option.never": "{name} darf nie gesetzt sein: {why}",
        "buildplan.option.script": "{name} lässt CMake ein CMake-Skript ausführen, das jede Option setzen kann",
        "buildplan.option.off": "{name} muss bei jedem Build OFF sein: {why}",
        "buildplan.option.fetch": "FETCHCONTENT_FULLY_DISCONNECTED muss bei jedem Build ON sein",
        "buildplan.option.subprocess": "LLAMA_SUBPROCESS muss bei jedem Build OFF sein (Entscheidung D22)",
        "buildplan.no_os": (
            "für das Betriebssystem {os} gibt es noch keinen Plan (unterstützt: linux, windows, macos); auch ein "
            "Build auf dem Gerät selbst wird dafür nicht angeboten"),
        "buildplan.no_libc": "für die C-Bibliothek {libc} unter {os} gibt es noch keinen Plan (unterstützt: {known})",
        "buildplan.libc_version": "LIBC_VERSION ist keine Versionsnummer",
        "buildplan.place.native": (
            "ein Build mit {placement} läuft auf dem Rechner selbst, der Build-Rechner ist aber {host}, und das "
            "Profil beschreibt {machine}"),
        "buildplan.place.container": "Builds im Container ergeben Linux-Programme; dieses Profil beschreibt {machine}",
        "buildplan.place.cross":
            "ein Build im Container läuft auf dem Build-Rechner ({host}); für {machine} einen Cross-Build nehmen",
        "buildplan.place.linux_only":
            "der lokale Server aus einem Build im Container läuft nur unter Linux; unter {os} direkt bauen",
        "buildplan.place.device": "eine Geräte-Runtime wird direkt auf dem Gerät oder als Cross-Build gebaut",
        "buildplan.place.other": "ein Cross-Build ist für einen anderen Rechner: Zweck device-runtime",
        "buildplan.place.windows": (
            "Windows-Programme werden unter Windows gebaut: auf diesem PC (direkt) oder auf einem anderen "
            "Windows-PC mit derselben Architektur ({arch}) bauen und den Build importieren"),
        "buildplan.place.itself": "Programme für {os} entstehen nur auf dem Rechner selbst (direkter Build)",
        "buildplan.cap_form": "ein Wert GPU<n>_COMPUTE_CAP hat nicht die Form major.minor",
        "buildplan.cuda.caps": (
            "CUDA braucht die Compute-Fähigkeit jeder NVIDIA-GPU, und {names} fehlt: den Rechner mit geladenem "
            "NVIDIA-Treiber neu erfassen"),
        "buildplan.why.tools": "Konvertierungswerkzeuge sind CPU-Builds",
        "buildplan.why.metal": "Apple Silicon: Metal",
        "buildplan.why.no_cuda_cross": "Cross-Builds für CUDA gibt es nicht",
        "buildplan.why.mali":
            "Vulkan auf Mali erst, wenn llama-bench zeigt, dass es den CPU-Build schlägt (Entscheidung D8)",
        "buildplan.cuda.archives": "CUDA {version} hat keine Archive für {os}/{arch}",
        "buildplan.cuda.glibc": (
            "NVIDIAs CUDA-Toolkit ist für glibc gebaut, nicht für {other} (Entscheidung 8: Der Build folgt der "
            "C-Bibliothek des Rechners)"),
        "buildplan.cuda.unknown": (
            "die CUDA-Version des Treibers ist nicht bekannt (NVIDIA_DRIVER_CUDA_MAX): mit geladenem "
            "NVIDIA-Treiber neu erfassen"),
        "buildplan.cuda.max_form": "NVIDIA_DRIVER_CUDA_MAX ist keine Version",
        "buildplan.cuda.cap": "CUDA {version} unterstützt die Compute-Fähigkeiten {min} bis {max}, nicht {cap}",
        "buildplan.cuda.msvc": "CUDA {version} nimmt MSVC {min} bis {max}, nicht {there}",
        "buildplan.cuda.compiler": "CUDA {version} nimmt {compiler} {min} bis {max}, nicht {there}",
        "buildplan.cuda.cmake_unread":
            "die CMake-Version {there} lässt sich nicht lesen; Builds für CUDA brauchen CMake {needed} oder neuer",
        "buildplan.cuda.cmake": "Builds für CUDA brauchen CMake {needed} oder neuer, nicht {there}",
        "buildplan.cuda.none": "der Katalog nennt kein CUDA-Toolkit",
        "buildplan.cuda.no_image": "das fertige CUDA-Image {image} steht nicht im Katalog",
        "buildplan.cuda.unpinned": "CUDA {version} ist kein festgelegtes Toolkit des Katalogs",
        "buildplan.base.no_libc": "das Profil hat kein LIBC: den Rechner vor einem Build dafür neu erfassen",
        "buildplan.base.none": "der Katalog hat keine Builder-Basis für {libc}",
        "buildplan.base.no_version": (
            "das Profil hat kein LIBC_VERSION; die Builder-Basis darf keine neuere {libc} haben als der Rechner: "
            "ihn vor einem Build dafür neu erfassen"),
        "buildplan.base.version_form": "LIBC_VERSION {version} im Profil ist keine Version: den Rechner neu erfassen",
        "buildplan.base.too_old": (
            "{libc} {version} auf dem Rechner ist älter als jede Builder-Basis (die älteste: {base} mit {oldest}); "
            "sein Betriebssystem aktualisieren oder auf dem Gerät selbst bauen"),
        "buildplan.note.arm_unknown": (
            "zu den ARM-CPU-Varianten von llama.cpp gehört armv9.2-a+sme, das {needed} braucht; die Version des "
            "Compilers ist nicht bekannt (ungeprüft)"),
        "buildplan.arm_variants": (
            "die Erfassung konnte die CPU-Merkmale dieses Rechners nicht feststellen, deshalb würden alle "
            "ARM-CPU-Varianten von llama.cpp gebaut, und dazu gehört armv9.2-a+sme, das {needed} braucht; {where} "
            "{compiler} {version}. Den Rechner mit hardware_probe.py oder hardware_probe.sh neu erfassen (beide "
            "lesen seine CPU-Merkmale); der Build nutzt dann genau diese"),
        "buildplan.note.avx512": (
            "SUPPORTS_AVX512 ist ON, GGML_AVX512 baut aber auch für {names}, die die CPU-Flags der Erfassung nicht "
            "nennen (ein Xeon Phi hat AVX-512 F ohne BW, VL und DQ; eine Erfassung ohne CPU-Flags kann es nicht "
            "sagen): der AVX2-Plan, kein AVX-512"),
        "buildplan.note.without": "{name} ist ON ohne {base} in der Erfassung; nicht genutzt",
        "buildplan.note.avx512_more":
            "GGML_AVX512 schaltet auch AVX-512 CD, VL, DQ und BW ein (jede CPU mit AVX-512 seit Skylake-X)",
        "buildplan.gfx.missing": "GPU{gpu}_GFX_TARGET fehlt: Der HIP-Build braucht das gfx-Ziel jeder AMD-GPU",
        "buildplan.gfx.form": "GPU{gpu}_GFX_TARGET ist kein gfx-Ziel",
        "buildplan.arg.purpose": "purpose ist eines von {known}",
        "buildplan.arg.placement": "placement ist eines von {known}",
        "buildplan.arg.backend": "backend ist eines von {known}",
        "buildplan.arg.profile": "erwartet wird ein gelesenes HardwareProfile",
        "buildplan.whisper": "whisper.cpp wird nur für ein Board gebaut: Zweck device-runtime, Cross-Build, CPU",
        "buildplan.no_pin":
            "configs/llama_runtime.yml hat kein {project}.source: Es gibt keinen festgelegten Commit zum Bauen",
        "buildplan.cuda.container_only": "ein fertiges NVIDIA-Image wird nur für Builds im Container benutzt",
        "buildplan.note.reprobe":
            "das Profil ist umgewandelt oder unvollständig; für einen angepassten Build den Rechner neu erfassen",
        "buildplan.note.backend": "Backend {backend}: {why}",
        "buildplan.tools_cpu":
            "Konvertierungswerkzeuge sind hier CPU-Builds (Werkzeuge für die GPU sind ein späterer Schritt)",
        "buildplan.windows_clang": (
            "Windows-Builds übersetzen den CPU-Teil mit Clang (Entscheidung D9; MSVC dient nur nvcc), der "
            "Build-Rechner meldet aber {compiler} {version}: die Komponente 'C++ Clang tools for Windows' von "
            "Visual Studio installieren und neu erfassen"),
        "buildplan.tools_image": (
            "Konvertierungswerkzeuge entstehen im Toolchain-Image des Targets: ToolchainInfo.base_image muss es "
            "nennen"),
        "buildplan.cuda.image_glibc": "die fertigen CUDA-Images beruhen auf glibc",
        "buildplan.note.nvidia_image": (
            "fertiges NVIDIA-Image (ausdrücklich gewählt, Entscheidung D6), kein Toolkit aus dem festgelegten "
            "Manifest"),
        "buildplan.note.old_gcc": (
            "{base} hat GCC {version}, älter als der älteste von llama.cpp getestete Compiler (GCC 11); ob der "
            "festgelegte Stand damit baut, ist ungeprüft"),
        "buildplan.note.unknown_off":
            "CPU-Merkmale, die die Erfassung nicht feststellen konnte, bleiben weg (gelten als OFF)",
        "buildplan.note.all_variants": (
            "CPU-Merkmale, die die Erfassung nicht feststellen konnte: Alle CPU-Varianten werden gebaut, und die "
            "beste wird beim Start gewählt"),
        "buildplan.note.musl": "musl-Cross-Build mit clang und dem Sysroot des Ziels (ungeprüft)",
        "buildplan.note.clang_openmp": (
            "Clang ohne nutzbare OpenMP-Laufzeit (libomp): der eigene Thread-Pool von ggml (GGML_OPENMP=OFF); für "
            "einen Build mit OpenMP libomp installieren (zum Beispiel libomp-dev) und die Toolchain neu erkennen "
            "lassen"),
        "buildplan.note.no_openmp":
            "der Compiler kann keinen OpenMP-Code bauen: der eigene Thread-Pool von ggml (GGML_OPENMP=OFF)",
        "buildplan.cuda.need_caps": "CUDA braucht die Compute-Fähigkeit jeder NVIDIA-GPU (GPU<n>_COMPUTE_CAP)",
        "buildplan.cuda.no_cross": "Cross-Builds für CUDA gibt es nicht; auf jenem Rechner bauen",
        "buildplan.cuda.x86": "Builds für CUDA gibt es nur für x86_64-Rechner",
        "buildplan.note.caps": "echter Code nur für Compute {caps}: Eine andere GPU braucht einen neuen Build",
        "buildplan.note.no_vulkan": "die Erfassung hat auf dem Rechner keinen Vulkan-Loader gefunden",
        "buildplan.note.mali":
            "Vulkan auf Mali: nur behalten, wenn llama-bench den CPU-Build schlägt (Entscheidung D8)",
        "buildplan.rocm.linux": "selbst gebautes HIP (ROCm) gibt es nur unter Linux; unter Windows Vulkan nehmen",
        "buildplan.rocm.native": "HIP-Builds laufen auf dem Rechner selbst, mit der ROCm-Installation seines Benutzers",
        "buildplan.rocm.gpu": "ROCm braucht eine AMD-GPU mit einem gfx-Ziel",
        "buildplan.rocm.form": "ROCM_VERSION ist keine Versionsnummer",
        "buildplan.rocm.old": "das HIP-Backend von llama.cpp braucht ROCm 6.1 oder neuer, nicht {version}",
        "buildplan.note.rocm":
            "die ROCm-Version ist nicht bekannt; das HIP-Backend von llama.cpp braucht 6.1 oder neuer",
        "buildplan.metal.macos": "Metal gibt es nur unter macOS",
        "buildplan.note.macos": "Builds für macOS sind ungetestet (die Hardware des Maintainers hat keinen Mac)",
        "buildplan.option.refused": "die Option {name} wird abgelehnt: unerwartete Zeichen",
        "buildplan.sme.unknown": (
            "der Compiler ist zu alt oder nicht bekannt: +sme braucht {needed}, und die Version des Compilers für "
            "den Build ist nicht bekannt"),
        "buildplan.sme.old":
            "der Compiler ist zu alt: +sme braucht {needed}, und der Build übersetzt mit {compiler} {version}",
        "buildplan.builds_on": "baut auf {base} auf, das der Build nicht nutzt",
        "buildplan.avx512_reason": "GGML_AVX512 baut auch für {names}, die die CPU-Flags der Erfassung nicht nennen",
        "buildplan.dep.no_https":
            "{url} ist keine https-Adresse; eine Abhängigkeit kommt von dort, wo llama.cpp sie nennt",
        "buildplan.dep.https_only": "eine Abhängigkeit wird nur über https geholt",
        "buildplan.dep.commit": "die geholte Quelle hat keinen gültigen Commit",
        "buildplan.dep.http": "der Download ist fehlgeschlagen: HTTP {status}",
        "buildplan.dep.too_big": "das Archiv ist größer als erlaubt; abgelehnt",
        "buildplan.dep.link": "das Archiv enthält einen Link oder ein Gerät ({name}); abgelehnt",
        "buildplan.dep.outside": "das Archiv enthält einen Pfad außerhalb seines Ordners ({name}); abgelehnt",
        "buildplan.dep.member": "das Archiv enthält einen nicht erlaubten Eintrag ({why}); abgelehnt",
        "buildplan.dep.unpack": "das Archiv ließ sich nicht entpacken ({error})",
        "buildplan.dep.name": "der Name oder die Version einer Abhängigkeit ist kein einfaches Wort",
        "buildplan.dep.changed": (
            "{what} im Speicher der Abhängigkeiten passt nicht zu dem sha256, der beim Holen festgehalten wurde; "
            "der Eintrag wird nicht benutzt. Ihn in der Liste der Build-Abhängigkeiten löschen und neu holen."),
        "buildplan.dep.git": "die Git-Daten von {what} ließen sich nicht entfernen; es wurde nicht behalten.",
        "buildplan.dep.declared":
            "{what} hat nicht den {algo}, den das festgelegte llama.cpp nennt; es wurde nicht behalten.",
        "buildplan.dep.kind": "unbekannte Art {kind} einer Abhängigkeit",
        "buildplan.dep.other": (
            "{what} ({version}) ist nicht mehr, was früher geholt wurde: Der sha256 weicht von dem des ersten "
            "Holens ab, die Quelle hat sich also bei gleicher Version geändert. Es wurde nicht behalten."),
        "buildplan.dep.gone": "{what} wurde geholt, liegt aber nicht mehr im Speicher; den Build noch einmal starten.",
        "buildplan.dep.here":
            "{what}: {source}, {version}, im Speicher der Abhängigkeiten ({size} Bytes, sha256 {sha}...)",
        "buildplan.dep.first": "{what}: vor dem Build geholt von {source}, {version}, etwa {mb} MB (Schätzung)",
        "buildplan.dep.fetching": "{what} wird vor dem Build geholt ({source}, {version})...",
        "buildplan.dep.person": "Nur die Person löscht Build-Abhängigkeiten, in der GUI oder an einem Terminal.",
        "buildplan.dep.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde gelöscht.",
        "buildplan.dep.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "buildplan.dep.audit_failed": "Das Audit-Log kann das Löschen nicht festhalten; nichts wurde gelöscht.",
        "buildplan.dl.space": "Zu wenig freier Speicherplatz in {folder} für {what}: {needed} nötig, {free} frei.",
        "buildplan.dl.unpinned": "Für {name} sind kein sha256 und keine Größe festgelegt; wird nicht heruntergeladen.",
        "buildplan.dl.stopped": "Der Download von {name} wurde angehalten; der Teil bleibt zum Fortsetzen erhalten.",
        "buildplan.dl.attempts": (
            "Der Download von {name} wurde nach {attempts} Versuchen nicht fertig; der nächste Start setzt ihn "
            "fort."),
        "buildplan.dl.redirected": "Ein Download, der von HTTPS weggeleitet wurde, wird abgelehnt: {url}",
        "buildplan.dl.http": "Der Download von {name} ist fehlgeschlagen: HTTP {status}",
        "buildplan.dl.size": "{name} hat auf dem Server {there} Bytes, festgelegt sind aber {pinned}; abgelehnt.",
        "buildplan.dl.certificate": (
            "Der Download von {name} ist fehlgeschlagen: Das TLS-Zertifikat von {host} ließ sich nicht prüfen "
            "(hinter einem Proxy, der TLS aufbricht, gehört dessen CA-Zertifikat in REQUESTS_CA_BUNDLE)."),
        "buildplan.dl.failed": "Der Download von {name} ist fehlgeschlagen ({error}).",
        "buildplan.dl.write": (
            "{path} ließ sich nicht schreiben: {why}. Der unfertige Download bleibt und wird beim nächsten Mal "
            "fortgesetzt."),
        "buildplan.dl.pin": (
            "{name} entspricht nicht dem festgelegten Stand (erwartet {size} Bytes, sha256 {sha}; bekommen {there} "
            "Bytes, {there_sha}). Die Datei wurde gelöscht und wird nicht benutzt."),
        "buildplan.dl.no_https": "{name} wird nicht ohne HTTPS heruntergeladen: {url}",
        "buildplan.dl.key_redirect":
            "Eine Umleitung von {name} wird abgelehnt: Eine Anfrage mit einem Schlüssel wird nicht weitergeschickt",
        "buildplan.dl.too_big": "{name} ist größer als {max} Bytes; abgelehnt.",
        "buildplan.dl.broken": "Der Download von {name} ist fehlgeschlagen: {error}",
        "buildplan.no_bf16": (
            "das festgelegte llama.cpp hat keinen BF16-Kernel für ARM: Die Build-Dateien von ggml-cpu prüfen und "
            "kennzeichnen BF16 auf ARM nicht"),
        "buildplan.hf.repo": "'{repo}' ist keine Repository-Angabe von Hugging Face (Besitzer/Name).",
        "buildplan.hf.revision": "Eine Revision ist ein Commit-Hash mit 40 Zeichen.",
        "buildplan.hf.left": "Ein Download, der die Server von Hugging Face verlässt, wird abgelehnt.",
        "buildplan.hf.refused": "Hugging Face hat {name} abgelehnt (HTTP {status}).",
        "buildplan.hf.stopped": "Der Download von {name} wurde angehalten; der schon geladene Teil bleibt erhalten.",
        "buildplan.hf.no_commit": "Es ist kein Commit festgelegt; wird nicht heruntergeladen.",
        "buildplan.hf.no_size": "Der Hub nennt keine Größe für {name}; wird nicht heruntergeladen.",
        "buildplan.hf.attempts": (
            "Der Download von {name} wurde nach {attempts} Versuchen nicht fertig; ihn noch einmal starten, um "
            "fortzusetzen."),
        "buildplan.hf.no_model": "'{repo}' lässt sich nicht als Modell der Wissensbasis holen.",
        "buildplan.hf.commit_unknown":
            "Der Commit von {repo} ließ sich bei Hugging Face nicht herausfinden; nichts wurde heruntergeladen.",
        "buildplan.hf.gated": (
            "{repo} ist zugangsbeschränkt oder privat; die Modelle der Wissensbasis kommen nur aus öffentlichen "
            "Repositorys, ohne Token."),
        "buildplan.hf.no_file_nothing":
            "{repo} hat beim Commit {commit} keine Datei {name}; nichts wurde heruntergeladen.",
        "buildplan.hf.file_name": "Dieser Dateiname lässt sich auf diesem Computer nicht verwenden.",
        "buildplan.hf.no_file": "{repo} hat beim Commit {commit} keine Datei '{name}'.",
        "buildplan.hf.lists_no_size":
            "Hugging Face nennt keine Größe für {name}; die Datei wird nicht heruntergeladen.",
        "buildplan.acp.https": "nur Downloads über HTTPS werden geholt",
        "buildplan.acp.no_answer": "der Server hat nicht geantwortet ({error})",
        "buildplan.acp.redirected": "der Download wurde von HTTPS weggeleitet",
        "buildplan.acp.no_size": "der Server nennt keine Größe dafür (HTTP {status})",
        "buildplan.acp.registry": "Die ACP-Registry ließ sich nicht holen: {why}",
        "buildplan.acp.failed": "Der Download von {name} ist fehlgeschlagen: {why}",
        "buildplan.vendor.failed": "{name} ließ sich nicht herunterladen: {why}",
        "buildplan.service.kept": "der Schlüssel liegt im Speicherdienst",
        "buildplan.service.failed": "der Aufruf über den Speicherdienst ist fehlgeschlagen: {why}",
        "buildplan.service.no_secret": "das Geheimnis {name} ist nicht gespeichert",
        "buildplan.service.http": "das Guthaben: HTTP {status}",
        "buildplan.index.cached": "offline, der gespeicherte Index wird benutzt: {why}",
        "buildplan.backend.refused": "{backend} würde passen ({why}), aber {refusal}",
        "buildplan.no_arch": "für die Architektur {arch} gibt es noch keinen Plan (unterstützt: x86_64, arm64)",
        "buildplan.no_arch_features": (
            "für die Architektur {arch} gibt es noch keinen Plan (unterstützt: x86_64, arm64); die Erfassung hat "
            "diese CPU-Merkmale gefunden: {features}"),
        "buildplan.why.cuda": "NVIDIA-GPU(s), Compute {caps}: CUDA {version}",
        "buildplan.why.no_toolkit": "kein festgelegtes CUDA-Toolkit passt: {why}",
        "buildplan.why.vulkan": "eine GPU, auf der der Vulkan-Build die CPU schlägt",
        "buildplan.why.cpu": "CPU-Build",
        "buildplan.cuda.driver":
            "CUDA {version} ist neuer, als der Treiber unterstützt (CUDA {max}); ein neuerer Treiber erlaubt es",
        "buildplan.cuda.update": (
            "CUDA {version} ist neuer, als der Treiber unterstützt (CUDA {max}): den NVIDIA-Treiber aktualisieren, "
            "um den neueren CUDA-Build zu nutzen"),
        "buildplan.cuda.this_libc": "die C-Bibliothek dieses Rechners",
        "buildplan.where.base": "die Builder-Basis {base} hat",
        "buildplan.where.machine": "der Build-Rechner hat",
        "buildplan.either": "{first} oder {second}",
        "buildplan.dep.missing_tag": (
            "Das Modul braucht {what} ({source}, Tag {version}); das liegt nicht im Speicher der Abhängigkeiten, "
            "und im Offline-Modus wird nichts heruntergeladen. Online holen: den Offline-Modus ausschalten und es "
            "im Fenster der Build-Abhängigkeiten holen oder diesen Build einmal online starten; danach neu bauen."),
        "buildplan.dep.missing_version": (
            "Das Modul braucht {what} ({source}, Version {version}); das liegt nicht im Speicher der "
            "Abhängigkeiten, und im Offline-Modus wird nichts heruntergeladen. Online holen: den Offline-Modus "
            "ausschalten und es im Fenster der Build-Abhängigkeiten holen oder diesen Build einmal online starten; "
            "danach neu bauen."),
        "buildplan.dep.what.boringssl": "BoringSSL, die TLS-Bibliothek, mit der sich llama-server bauen lässt",
        "buildplan.dep.what.libressl": "LibreSSL, die TLS-Bibliothek, mit der sich llama-server bauen lässt",
        "buildplan.dep.what.kleidiai": "KleidiAI, Arms optimierte CPU-Kernel",
        "buildplan.dl.staging": "Ein anderer Build legt gerade denselben Modell-Commit bereit und wurde in 15 Minuten "
                                "nicht fertig; später noch einmal versuchen.",
        "buildplan.dl.busy":
            "{path} wird von einem anderen Befehl oder Fenster des Frameworks benutzt; danach noch einmal versuchen.",
        "buildplan.dl.the_download": "den Download",
        "buildplan.hf.offline": "Hugging Face wird im Offline-Modus nicht benutzt.",
        "buildplan.hf.gated_no_access":
            "{what}: Das Repository ist zugangsbeschränkt, und der gespeicherte Token hat keinen Zugang.",
        "buildplan.hf.revision_missing": "{what}: Diese Revision gibt es nicht.",
        "buildplan.hf.repo_missing": (
            "{what}: Dieses Repository gibt es nicht (oder es ist privat und mit dem gespeicherten Token nicht "
            "lesbar)."),
        "buildplan.hf.unreachable":
            "{what}: Hugging Face war nicht erreichbar oder hat mit einem Fehler geantwortet ({error}).",
        "buildplan.hf.lookup": "Das Nachschlagen von {repo} ist fehlgeschlagen",
        "buildplan.hf.list": "Hugging Face konnte {repo} nicht auflisten",
        "buildplan.hf.mismatch": (
            "{name} entspricht nicht dem, was Hugging Face für den Commit {commit} nennt (erwartet {expected}; "
            "bekommen {got}). Die Datei wurde gelöscht und wird nicht benutzt."),
        "buildplan.dl.what.licence": "Lizenztext",
        "buildplan.dl.what.rates": "Referenzkurse der EZB",
        "buildplan.dl.what.balance": "Guthaben",
        "buildplan.dl.what.prices": "Modellliste von OpenRouter",
    },
}

__all__ = ["TEXTS"]
