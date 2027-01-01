#!/usr/bin/env python3
"""
What is checked before a build, in English and German: the pre-flight check (Core/consistency_manager.py) with the
lessons of earlier builds, this computer's disk and memory (Core/build_resources.py, the estimates of
Core/disk_plan.py), why a format is not built for a board (Core/build_formats.py), a given importance matrix
(Core/imatrix_source.py) and the question about a module's CMake options (Core/module_flags.py). Sentences of
utils/said.py: a window reads them in its own language, the command line and an AI in English.
"""

TEXTS = {
    "en": {
        "chk.at.computer": "this computer",
        "chk.at.board": "the board",
        "chk.at.earlier": "earlier builds",
        "chk.line.stop": "Stops the build ({where}): {text}",
        "chk.line.warning": "Warning ({where}): {text}",
        "chk.stopped_one": "Pre-flight check: the build cannot succeed as asked ({n} reason); nothing was started.",
        "chk.stopped": "Pre-flight check: the build cannot succeed as asked ({n} reasons); nothing was started.",
        "chk.passed_warnings": "Pre-flight check: passed with warnings.",
        "chk.passed": "Pre-flight check: passed.",
        "chk.nothing": "Pre-flight check: nothing to compare for this build.",
        "chk.compared": "Compared: {what}.",
        "chk.unchecked": "Not checked: {what}",
        "chk.source.args": "the target's build_args",
        "chk.source.base": "the nvidia/cuda base image of Dockerfile.gpu",
        "chk.toolkit": "the toolkit",
        "chk.board": "the board",
        "chk.why.root": "the probe needs root for it: run the probe on the board with sudo",
        "chk.why.not_found": "the probe did not find it",
        "chk.did.lessons": "earlier failed builds of this target, format, quantization and target pins",
        "chk.next.lesson": "Do the step before you start, or the build may fail the same way again.",
        "chk.format.rkllm_wheels": "RKLLM-Toolkit ships Linux x86_64 wheels only",
        "chk.gguf.upward": "{wanted} has more bits than {type}: the file gets larger and gains nothing.",
        "chk.gguf.unknown": "an unknown type",
        "chk.disk": "Disk: {text}",
        "chk.disk_unknown": "Disk: unknown (the model's size is not known before the build)",
        "chk.memory": "Memory of this computer for the conversion",
        "chk.graphics": "Graphics memory of this computer for the quantization",
        "chk.f16_kept": "Kept F16 intermediates use {size} of the build cache ({command}; {path:btn_f16_delete}).",
        "chk.f16_reused": (
            "The F16 intermediate of this model is kept from an earlier build: it is reused, nothing is converted "
            "again."),
        "chk.no_memory_size": "the hardware probe found no memory size",
        "chk.fit.fits": "{where}: fits (about {needed} needed, {usable} usable; {source}; estimate)",
        "chk.fit.tight": "{where}: tight (about {needed} needed, {usable} usable; {source}; estimate)",
        "chk.fit.does_not_fit": "{where}: does not fit (about {needed} needed, {usable} usable; {source}; estimate)",
        "chk.fit.unknown": "{where}: unknown ({source})",
        "chk.basis.hub": "parameter count from the Hub",
        "chk.basis.size": "parameter count guessed from the download size",
        "chk.fit.no_numbers": "the model size or this computer's memory is unknown",
        "chk.fit.matrix": "importance matrix",
        "chk.fit.convert": "conversion and quantization",
        "chk.fit.export": "{format} export",
        "chk.fit.ram_gpu": "{ram} RAM and {gpu} GPU memory from the hardware probe",
        "chk.fit.ram": "{ram} RAM from the hardware probe",
        "chk.fit.vram": "{gpu} GPU memory from the hardware probe",
        "chk.fit.no_probe": "this computer's hardware probe is not known",
        "chk.fit.no_gpu": "this format quantizes on the GPU; the hardware probe found no GPU with memory of its own",
        "chk.fit.no_size": "the model size is unknown",
        "chk.fit.whole": "the whole model in graphics memory",
        "chk.fit.no_shape": "the model's shape (hidden size, layers) is unknown, so its largest layer is not known",
        "chk.fit.layers": "calibrated layer by layer ({samples} samples x {tokens} tokens)",
        "chk.no_gpu_image":
            "the target has no GPU image (Dockerfile.gpu), so a GPU build runs its CPU image on the CPU.",
        "chk.next.no_gpu_image": "Build without the GPU option, or add a Dockerfile.gpu to the target.",
        "chk.not.host": (
            "this computer's GPUs could not be probed, so the driver was not compared with the target's CUDA "
            "version; probe this computer again to see what the probe finds."),
        "chk.no_nvidia":
            "the probe finds no NVIDIA GPU with a working driver, so the build runs on the CPU (much slower).",
        "chk.next.no_nvidia":
            "Install or load the NVIDIA driver and the NVIDIA Container Toolkit, or build without the GPU option.",
        "chk.not.image": (
            "the CUDA version of the target's GPU image is not named in its Dockerfile.gpu (ARG CUDA_VERSION or an "
            "nvidia/cuda base image), so the driver was not compared with it."),
        "chk.not.driver_cuda": (
            "the NVIDIA driver's CUDA version is not in this computer's probe, so it was not compared with the "
            "image's CUDA {cuda}; probe this computer again with the driver loaded."),
        "chk.did.cuda": "the NVIDIA driver of this computer (CUDA {driver}) with the image's CUDA {cuda}",
        "chk.cuda_driver": (
            "the NVIDIA driver supports CUDA up to {driver}, and the target's GPU image uses CUDA {cuda} (from "
            "{source}): CUDA {need} refuses a driver of CUDA {have}, so the build's GPU work cannot run."),
        "chk.next.cuda_driver": (
            "Update the NVIDIA driver to one that supports CUDA {major}.{minor} or newer, or build with an older "
            "toolkit of the catalogue (the target's docker.build_args: CUDA_VERSION, CUDA_REDIST_MANIFEST_SHA256 and "
            "CUDA_COMPONENTS), or build without the GPU option."),
        "chk.cuda_minor": (
            "the NVIDIA driver supports CUDA up to {driver}, and the target's GPU image uses CUDA {cuda}: it runs "
            "through CUDA's minor version compatibility, but code compiled at run time can fail."),
        "chk.next.cuda_minor":
            "Update the NVIDIA driver to one that supports CUDA {major}.{minor} or newer to be sure.",
        "chk.not.board": (
            "no hardware probe of {board} is stored, so its NPU driver and runtime were not compared with what "
            "{format} needs; probe the board and store its probe."),
        "chk.not.npu": "the NPU driver version of {board} ({why}), so it was not compared with what {format} needs.",
        "chk.did.npu": "the NPU driver {driver} of {board} with what {format} needs",
        "chk.npu_driver": (
            "the NPU driver of {board} is {driver}, and {format} models need at least {minimum}: the board's runtime "
            "does not run the converted model on it (an NPU job on an unsupported driver can hang the NPU)."),
        "chk.next.npu_driver": (
            "Update the board's kernel or NPU driver to {minimum} or newer (recommended {recommended}), probe it "
            "again, then build; or build GGUF, which runs on its CPU."),
        "chk.npu_driver_old": "the NPU driver of {board} is {driver}, older than the recommended {recommended}.",
        "chk.next.npu_driver_old": "Update the board's kernel or NPU driver to {recommended} when you can.",
        "chk.not.runtime": (
            "the {name} version on {board} (not in its probe: not installed, or not readable), so it was not "
            "compared with {toolkit} {version}; the board package or bundle brings what it needs."),
        "chk.did.runtime": "the {name} {runtime} of {board} with {toolkit} {version}",
        "chk.did.runtime_brought": "the {name} {version} for this model, which the deployment brings along",
        "chk.npu_runtime": (
            "the {name} on {board} is {runtime}, and the model is converted with {toolkit} {version}: the board's "
            "{name} must be at least {least} of the same major version to load it."),
        "chk.next.npu_runtime":
            "Update {name} on the board (its vendor package), or let the bundle bring its pinned runtime.",
        "chk.next.npu_runtime_line": (
            "Build with {toolkit} {other} (the line {line}), whose models the {name} of this board loads, or put a "
            "{name} of the build's own line on the board."),
        "chk.format.no_npu": (
            "The board's hardware probe shows no {vendor} NPU, and {format} runs on that NPU only: build GGUF, which "
            "runs on the board's CPU."),
        "chk.format.soc": (
            "RKLLM-Toolkit converts for the RK3588, RK3576, RK3562 and RV1126B only, not for the {soc}: an LLM "
            "runs on its CPU there, so build GGUF."),
        "chk.format.arch": (
            "{why}, and this build computer is {host}: build GGUF here (it converts natively), or build {format} on "
            "an {arch} computer."),
        "chk.gguf.passed": (
            "GGUF input at {type}: passed through as it is (nothing is quantized; it is checked, packaged and "
            "tested)."),
        "chk.gguf.quantized": "GGUF input at {type}: quantized to {wanted}.",
        "chk.gguf.again": (
            "GGUF input at {type}: quantized again to {wanted}. Quantizing a quantized file loses more than "
            "quantizing its 16-bit original; build from the original model when you have it."),
        "chk.matrix.hub": (
            "'{value}' is not a Hugging Face file: write hf:owner/name/path/in/the/repository, e.g. "
            "hf:owner/model-GGUF/imatrix.gguf."),
        "chk.matrix.no_gguf": "{name} is no readable GGUF file ({why}).",
        "chk.matrix.a_model": (
            "{name} is a GGUF file, but no importance matrix (its general.type is '{kind}'); name the matrix, not a "
            "model."),
        "chk.matrix.short": "{name} is not an importance matrix (its entries end early).",
        "chk.matrix.format":
            "{name} is not an importance matrix (neither the GGUF format nor the .dat format of llama-imatrix).",
        "chk.matrix.entry": "{name} is not an importance matrix (a damaged entry name).",
        "chk.matrix.tensor": "{name} is not an importance matrix (an entry name is no tensor name).",
        "chk.matrix.large_entry": "{name} is not an importance matrix (an entry is larger than the file).",
        "chk.matrix.missing": "The importance matrix {name} was not found.",
        "chk.matrix.unreadable": "The importance matrix {name} cannot be read.",
        "chk.matrix.too_large": "{name} is larger than {gib} GiB; no importance matrix is that large.",
        "chk.flag.generator": (
            "chooses another build tool (generator) instead of the plan's; the programs are the same, only the way "
            "they are built changes, and the image must have that tool"),
        "chk.flag.toolset": "chooses a toolset of the generator (Visual Studio, Xcode); on Linux builds it has no use",
        "chk.flag.platform": "chooses a platform of the generator (Visual Studio); on Linux builds it has no use",
        "chk.flag.unset": "removes entries from the CMake cache; the build starts from a fresh cache anyway",
        "chk.flag.fresh": "starts from a fresh CMake cache; the build does that anyway",
        "chk.flag.log_level": "changes how much CMake prints while it configures; the programs stay the same",
        "chk.flag.log_context": "adds context to CMake's messages; the programs stay the same",
        "chk.flag.debug_output": "makes CMake print debug output; the programs stay the same",
        "chk.flag.debug_find": "makes CMake print how it looks for packages; the programs stay the same",
        "chk.flag.trace": "makes CMake print every line it runs (a very long log); the programs stay the same",
        "chk.flag.trace_expand": "makes CMake print every line it runs with its variables expanded (a very long log)",
        "chk.flag.warn_uninitialized": "warns about variables used before they are set; the programs stay the same",
        "chk.flag.no_warn_unused_cli": "hides the warning about command-line variables nobody reads",
        "chk.flag.check_system_vars": "also warns about problems in the system's CMake files",
        "chk.flag.compile_no_warning_as_error": "ignores COMPILE_WARNING_AS_ERROR of the project",
        "chk.flag.install_prefix": (
            "changes the install folder; the package takes the programs from the build folder, so it has no effect "
            "on the package"),
        "chk.flags.head": (
            "The module {module} (version {version}) sets CMake options that are valid but outside llmcf's list of "
            "allowed flags:"),
        "chk.flags.no_version": "unknown",
        "chk.flags.option": "  {option}: {what}",
        "chk.flags.advice": "Recommendation: {text}",
        "chk.flags.decide":
            "You decide: allow these options for this build, or go on with the standard flags (they are left out).",
        "chk.flags.the_model": "the model",
        "chk.flags.default": "the default quantization",
        "chk.flags.build": "{model} as {quantization}",
        "chk.flags.build_board": "{model} as {quantization} for {board}",
        "chk.flags.standard": "For {what}, the standard flags are what the build recipe plans for this hardware.",
        "chk.flags.standard_plan":
            "For {what}, the standard flags are what the build recipe plans for this hardware ({plan}).",
        "chk.flags.only_output": (
            "These options change only what CMake prints while it configures; allowing them is harmless and useful "
            "when you look for a build problem."),
        "chk.flags.no_better": (
            "These options do not make the converted model or its quantization better; go on with the standard flags "
            "unless the module's author asked you for them."),
        "chk.flags.among": "{quantization} is among the quantizations this target recommends ({quants}).",
        "chk.flags.not_among": "{quantization} is not among the quantizations this target recommends ({quants}).",
        "chk.flags.backend": "backend {names}",
        "chk.flags.cpu": "CPU options {options}",
        "chk.lesson": (
            "An earlier build with the same target, format, quantization and target pins failed with the known cause "
            "\"{cause}\". The pattern library's step: {step}"),
        "chk.lesson_foreign": (
            "On another computer a build with the same target, format, quantization and target pins failed with the "
            "known cause \"{cause}\" (unchecked, from {file}). The pattern library's step: {step}"),
        "chk.lesson_healed": "That step healed such a build of this target before.",
        "chk.next.stopped": "Fix what is named, or build anyway: only you decide that, for this one build.",
        "chk.lessons.no_pins":
            "earlier failed builds: the target's folder gives no fingerprint, so none were looked at.",
        "chk.lessons.none": (
            "earlier failed builds: Ditto's archive is not set up (it needs the knowledge base), so none were looked "
            "at."),
        "chk.lessons.closed": "earlier failed builds: Ditto's archive could not be opened, so none were looked at.",
        "chk.basis.config": "the model's config.json on the Hub",
        "chk.basis.count": "the Hub's parameter count",
        "chk.basis.guessed": "the parameter count guessed from the download size",
        "chk.no_host_probe": "this computer's hardware probe could not be read",
    },
    "de": {
        "chk.at.computer": "dieser Computer",
        "chk.at.board": "das Board",
        "chk.at.earlier": "frühere Builds",
        "chk.line.stop": "Stoppt den Build ({where}): {text}",
        "chk.line.warning": "Warnung ({where}): {text}",
        "chk.stopped_one": "Pre-Flight-Prüfung: Der Build kann so nicht gelingen ({n} Grund); nichts wurde gestartet.",
        "chk.stopped": "Pre-Flight-Prüfung: Der Build kann so nicht gelingen ({n} Gründe); nichts wurde gestartet.",
        "chk.passed_warnings": "Pre-Flight-Prüfung: bestanden, mit Warnungen.",
        "chk.passed": "Pre-Flight-Prüfung: bestanden.",
        "chk.nothing": "Pre-Flight-Prüfung: Für diesen Build gibt es nichts zu vergleichen.",
        "chk.compared": "Verglichen: {what}.",
        "chk.unchecked": "Nicht geprüft: {what}",
        "chk.source.args": "build_args des Targets",
        "chk.source.base": "nvidia/cuda-Basis-Image von Dockerfile.gpu",
        "chk.toolkit": "dem Toolkit",
        "chk.board": "dem Board",
        "chk.why.root": "die Probe braucht dafür Root: führe sie auf dem Board mit sudo aus",
        "chk.why.not_found": "die Probe hat sie nicht gefunden",
        "chk.did.lessons":
            "frühere fehlgeschlagene Builds mit diesem Target, Format, dieser Quantisierung und diesen Target-Pins",
        "chk.next.lesson": "Mach diesen Schritt vor dem Start, sonst scheitert der Build womöglich wieder genauso.",
        "chk.format.rkllm_wheels": "RKLLM-Toolkit gibt es nur mit Wheels für Linux x86_64",
        "chk.gguf.upward": "{wanted} hat mehr Bits als {type}: Die Datei wird größer und gewinnt nichts.",
        "chk.gguf.unknown": "einem unbekannten Typ",
        "chk.disk": "Festplatte: {text}",
        "chk.disk_unknown": "Festplatte: unbekannt (die Größe des Modells ist vor dem Build nicht bekannt)",
        "chk.memory": "Arbeitsspeicher dieses Computers für die Umwandlung",
        "chk.graphics": "Grafikspeicher dieses Computers für die Quantisierung",
        "chk.f16_kept": (
            "Aufgehobene F16-Zwischendateien belegen {size} im Build-Cache ({command}; {path:btn_f16_delete})."),
        "chk.f16_reused": (
            "Die F16-Zwischendatei dieses Modells ist von einem früheren Build aufgehoben: Sie wird wiederverwendet, "
            "nichts wird noch einmal umgewandelt."),
        "chk.no_memory_size": "die Hardware-Probe fand keine Speichergröße",
        "chk.fit.fits": "{where}: passt (etwa {needed} nötig, {usable} nutzbar; {source}; Schätzung)",
        "chk.fit.tight": "{where}: knapp (etwa {needed} nötig, {usable} nutzbar; {source}; Schätzung)",
        "chk.fit.does_not_fit": "{where}: passt nicht (etwa {needed} nötig, {usable} nutzbar; {source}; Schätzung)",
        "chk.fit.unknown": "{where}: unbekannt ({source})",
        "chk.basis.hub": "Parameterzahl vom Hub",
        "chk.basis.size": "Parameterzahl aus der Download-Größe geschätzt",
        "chk.fit.no_numbers": "die Größe des Modells oder der Speicher dieses Computers ist unbekannt",
        "chk.fit.matrix": "Importance-Matrix",
        "chk.fit.convert": "Umwandlung und Quantisierung",
        "chk.fit.export": "{format}-Export",
        "chk.fit.ram_gpu": "{ram} RAM und {gpu} GPU-Speicher laut Hardware-Probe",
        "chk.fit.ram": "{ram} RAM laut Hardware-Probe",
        "chk.fit.vram": "{gpu} GPU-Speicher laut Hardware-Probe",
        "chk.fit.no_probe": "die Hardware-Probe dieses Computers ist nicht bekannt",
        "chk.fit.no_gpu":
            "dieses Format quantisiert auf der GPU; die Hardware-Probe fand keine GPU mit eigenem Speicher",
        "chk.fit.no_size": "die Größe des Modells ist unbekannt",
        "chk.fit.whole": "das ganze Modell im Grafikspeicher",
        "chk.fit.no_shape":
            "der Aufbau des Modells (Hidden Size, Schichten) ist unbekannt, damit auch seine größte Schicht",
        "chk.fit.layers": "Schicht für Schicht kalibriert ({samples} Beispiele x {tokens} Tokens)",
        "chk.no_gpu_image": (
            "Das Target hat kein GPU-Image (Dockerfile.gpu), deshalb läuft ein GPU-Build mit seinem CPU-Image auf "
            "der CPU."),
        "chk.next.no_gpu_image": "Baue ohne die GPU-Option oder gib dem Target ein Dockerfile.gpu.",
        "chk.not.host": (
            "Die GPUs dieses Computers ließen sich nicht erkennen, deshalb wurde der Treiber nicht mit der "
            "CUDA-Version des Targets verglichen; führe die Probe dieses Computers noch einmal aus, um zu sehen, was "
            "sie findet."),
        "chk.no_nvidia": (
            "Die Probe findet keine NVIDIA-GPU mit funktionierendem Treiber, deshalb läuft der Build auf der CPU "
            "(viel langsamer)."),
        "chk.next.no_nvidia": (
            "Installiere oder lade den NVIDIA-Treiber und das NVIDIA Container Toolkit, oder baue ohne die "
            "GPU-Option."),
        "chk.not.image": (
            "Die CUDA-Version des GPU-Images steht nicht im Dockerfile.gpu des Targets (ARG CUDA_VERSION oder ein "
            "nvidia/cuda-Basis-Image), deshalb wurde der Treiber nicht damit verglichen."),
        "chk.not.driver_cuda": (
            "Die CUDA-Version des NVIDIA-Treibers steht nicht in der Probe dieses Computers, deshalb wurde sie nicht "
            "mit CUDA {cuda} des Images verglichen; führe die Probe dieses Computers mit geladenem Treiber noch "
            "einmal aus."),
        "chk.did.cuda": "der NVIDIA-Treiber dieses Computers (CUDA {driver}) mit CUDA {cuda} des Images",
        "chk.cuda_driver": (
            "Der NVIDIA-Treiber unterstützt CUDA bis {driver}, und das GPU-Image des Targets nutzt CUDA {cuda} (aus: "
            "{source}): CUDA {need} lehnt einen Treiber mit CUDA {have} ab, die GPU-Arbeit des Builds kann also "
            "nicht laufen."),
        "chk.next.cuda_driver": (
            "Aktualisiere den NVIDIA-Treiber auf einen, der CUDA {major}.{minor} oder neuer unterstützt, oder baue "
            "mit einem älteren Toolkit aus dem Katalog (docker.build_args des Targets: CUDA_VERSION, "
            "CUDA_REDIST_MANIFEST_SHA256 und CUDA_COMPONENTS), oder baue ohne die GPU-Option."),
        "chk.cuda_minor": (
            "Der NVIDIA-Treiber unterstützt CUDA bis {driver}, und das GPU-Image des Targets nutzt CUDA {cuda}: Es "
            "läuft über die Kompatibilität der Nebenversionen von CUDA, Code, der erst zur Laufzeit kompiliert wird, "
            "kann aber scheitern."),
        "chk.next.cuda_minor": (
            "Aktualisiere den NVIDIA-Treiber auf einen, der CUDA {major}.{minor} oder neuer unterstützt, dann bist "
            "du sicher."),
        "chk.not.board": (
            "Von {board} ist keine Hardware-Probe gespeichert, deshalb wurden NPU-Treiber und Laufzeit nicht mit dem "
            "verglichen, was {format} braucht; führe die Probe auf dem Board aus und speichere sie."),
        "chk.not.npu": (
            "Die Version des NPU-Treibers von {board} ({why}), deshalb wurde sie nicht mit dem verglichen, was "
            "{format} braucht."),
        "chk.did.npu": "der NPU-Treiber {driver} von {board} mit dem, was {format} braucht",
        "chk.npu_driver": (
            "Der NPU-Treiber von {board} ist {driver}, und {format}-Modelle brauchen mindestens {minimum}: Die "
            "Laufzeit des Boards führt das umgewandelte Modell damit nicht aus (ein NPU-Auftrag mit einem nicht "
            "unterstützten Treiber kann die NPU aufhängen)."),
        "chk.next.npu_driver": (
            "Aktualisiere den Kernel oder NPU-Treiber des Boards auf {minimum} oder neuer (empfohlen {recommended}), "
            "führe die Probe noch einmal aus und baue dann; oder baue GGUF, das auf seiner CPU läuft."),
        "chk.npu_driver_old": "Der NPU-Treiber von {board} ist {driver}, älter als der empfohlene {recommended}.",
        "chk.next.npu_driver_old":
            "Aktualisiere den Kernel oder NPU-Treiber des Boards bei Gelegenheit auf {recommended}.",
        "chk.not.runtime": (
            "Die Version von {name} auf {board} (nicht in der Probe: nicht installiert oder nicht lesbar), deshalb "
            "wurde sie nicht mit {toolkit} {version} verglichen; das Board-Paket oder das Bundle bringt mit, was es "
            "braucht."),
        "chk.did.runtime": "{name} {runtime} von {board} mit {toolkit} {version}",
        "chk.did.runtime_brought": "{name} {version} für dieses Modell, vom Deployment mitgeliefert",
        "chk.npu_runtime": (
            "{name} auf {board} hat die Version {runtime}, und das Modell wird mit {toolkit} {version} umgewandelt: "
            "Um es zu laden, braucht das Board mindestens {name} {least} mit derselben Hauptversion."),
        "chk.next.npu_runtime_line": (
            "Baue mit {toolkit} {other} (Reihe {line}), deren Modelle {name} auf diesem Board lädt, oder bring {name} "
            "der Reihe des Builds auf das Board."),
        "chk.next.npu_runtime": (
            "Aktualisiere {name} auf dem Board (Paket des Herstellers), oder lass das Bundle seine gepinnte Laufzeit "
            "mitbringen."),
        "chk.format.no_npu": (
            "Die Hardware-Probe des Boards zeigt keine {vendor}-NPU, und {format} läuft nur auf dieser NPU: Baue "
            "GGUF, das auf der CPU des Boards läuft."),
        "chk.format.soc": (
            "RKLLM-Toolkit wandelt nur für RK3588, RK3576, RK3562 und RV1126B um, nicht für {soc}: Dort läuft "
            "ein LLM auf der CPU, baue also GGUF."),
        "chk.format.arch": (
            "{why}, und dieser Build-Computer ist {host}: Baue hier GGUF (das wandelt er nativ um) oder baue "
            "{format} auf einem {arch}-Computer."),
        "chk.gguf.passed": (
            "GGUF-Eingabe mit {type}: wird unverändert übernommen (nichts wird quantisiert; sie wird geprüft, "
            "verpackt und getestet)."),
        "chk.gguf.quantized": "GGUF-Eingabe mit {type}: wird zu {wanted} quantisiert.",
        "chk.gguf.again": (
            "GGUF-Eingabe mit {type}: wird noch einmal zu {wanted} quantisiert. Eine quantisierte Datei neu zu "
            "quantisieren verliert mehr, als ihr 16-Bit-Original zu quantisieren; baue vom Originalmodell, wenn du "
            "es hast."),
        "chk.matrix.hub": (
            "„{value}“ ist keine Hugging-Face-Datei: Schreib hf:owner/name/pfad/im/repository, z. B. "
            "hf:owner/model-GGUF/imatrix.gguf."),
        "chk.matrix.no_gguf": "{name} ist keine lesbare GGUF-Datei ({why}).",
        "chk.matrix.a_model": (
            "{name} ist eine GGUF-Datei, aber keine Importance-Matrix (general.type ist „{kind}“); gib die Matrix "
            "an, kein Modell."),
        "chk.matrix.short": "{name} ist keine Importance-Matrix (ihre Einträge enden zu früh).",
        "chk.matrix.format":
            "{name} ist keine Importance-Matrix (weder das GGUF-Format noch das .dat-Format von llama-imatrix).",
        "chk.matrix.entry": "{name} ist keine Importance-Matrix (ein beschädigter Eintragsname).",
        "chk.matrix.tensor": "{name} ist keine Importance-Matrix (ein Eintragsname ist kein Tensorname).",
        "chk.matrix.large_entry": "{name} ist keine Importance-Matrix (ein Eintrag ist größer als die Datei).",
        "chk.matrix.missing": "Die Importance-Matrix {name} wurde nicht gefunden.",
        "chk.matrix.unreadable": "Die Importance-Matrix {name} lässt sich nicht lesen.",
        "chk.matrix.too_large": "{name} ist größer als {gib} GiB; so groß ist keine Importance-Matrix.",
        "chk.flag.generator": (
            "wählt statt dem des Plans ein anderes Build-Werkzeug (Generator); die Programme bleiben dieselben, nur "
            "der Weg dorthin ändert sich, und das Image muss dieses Werkzeug haben"),
        "chk.flag.toolset": "wählt ein Toolset des Generators (Visual Studio, Xcode); bei Linux-Builds ohne Nutzen",
        "chk.flag.platform": "wählt eine Plattform des Generators (Visual Studio); bei Linux-Builds ohne Nutzen",
        "chk.flag.unset": "entfernt Einträge aus dem CMake-Cache; der Build beginnt ohnehin mit einem leeren Cache",
        "chk.flag.fresh": "beginnt mit einem leeren CMake-Cache; das tut der Build ohnehin",
        "chk.flag.log_level": "ändert, wie viel CMake beim Konfigurieren ausgibt; die Programme bleiben gleich",
        "chk.flag.log_context": "ergänzt die Meldungen von CMake um ihren Kontext; die Programme bleiben gleich",
        "chk.flag.debug_output": "lässt CMake Debug-Ausgaben schreiben; die Programme bleiben gleich",
        "chk.flag.debug_find": "lässt CMake ausgeben, wie es nach Paketen sucht; die Programme bleiben gleich",
        "chk.flag.trace":
            "lässt CMake jede ausgeführte Zeile ausgeben (ein sehr langes Log); die Programme bleiben gleich",
        "chk.flag.trace_expand":
            "lässt CMake jede ausgeführte Zeile mit eingesetzten Variablen ausgeben (ein sehr langes Log)",
        "chk.flag.warn_uninitialized":
            "warnt vor Variablen, die vor dem Setzen benutzt werden; die Programme bleiben gleich",
        "chk.flag.no_warn_unused_cli": "blendet die Warnung vor Variablen der Befehlszeile aus, die niemand liest",
        "chk.flag.check_system_vars": "warnt auch vor Problemen in den CMake-Dateien des Systems",
        "chk.flag.compile_no_warning_as_error": "ignoriert COMPILE_WARNING_AS_ERROR des Projekts",
        "chk.flag.install_prefix": (
            "ändert den Installationsordner; das Paket nimmt die Programme aus dem Build-Ordner, auf das Paket hat "
            "es also keine Wirkung"),
        "chk.flags.head": (
            "Das Modul {module} (Version {version}) setzt CMake-Optionen, die gültig sind, aber nicht auf llmcfs Liste "
            "der erlaubten Flags stehen:"),
        "chk.flags.no_version": "unbekannt",
        "chk.flags.option": "  {option}: {what}",
        "chk.flags.advice": "Empfehlung: {text}",
        "chk.flags.decide": (
            "Du entscheidest: Erlaube diese Optionen für diesen Build oder mach mit den Standard-Flags weiter (dann "
            "werden sie weggelassen)."),
        "chk.flags.the_model": "das Modell",
        "chk.flags.default": "der Standard-Quantisierung",
        "chk.flags.build": "{model} mit {quantization}",
        "chk.flags.build_board": "{model} mit {quantization} für {board}",
        "chk.flags.standard":
            "Für {what} sind die Standard-Flags das, was das Build-Rezept für diese Hardware vorsieht.",
        "chk.flags.standard_plan":
            "Für {what} sind die Standard-Flags das, was das Build-Rezept für diese Hardware vorsieht ({plan}).",
        "chk.flags.only_output": (
            "Diese Optionen ändern nur, was CMake beim Konfigurieren ausgibt; sie zu erlauben ist harmlos und hilft "
            "bei der Suche nach einem Build-Problem."),
        "chk.flags.no_better": (
            "Diese Optionen machen weder das umgewandelte Modell noch seine Quantisierung besser; mach mit den "
            "Standard-Flags weiter, außer der Autor des Moduls hat dich darum gebeten."),
        "chk.flags.among": "{quantization} gehört zu den Quantisierungen, die dieses Target empfiehlt ({quants}).",
        "chk.flags.not_among":
            "{quantization} gehört nicht zu den Quantisierungen, die dieses Target empfiehlt ({quants}).",
        "chk.flags.backend": "Backend {names}",
        "chk.flags.cpu": "CPU-Optionen {options}",
        "chk.lesson": (
            "Ein früherer Build mit demselben Target, Format, derselben Quantisierung und denselben Target-Pins "
            "scheiterte an der bekannten Ursache „{cause}“. Der Schritt aus der Musterbibliothek: {step}"),
        "chk.lesson_foreign": (
            "Auf einem anderen Rechner scheiterte ein Build mit demselben Target, Format, derselben Quantisierung und "
            "denselben Target-Pins an der bekannten Ursache „{cause}“ (ungeprüft, aus {file}). Der Schritt aus der "
            "Musterbibliothek: {step}"),
        "chk.lesson_healed": "Dieser Schritt hat einen solchen Build dieses Targets schon einmal geheilt.",
        "chk.next.stopped":
            "Behebe, was genannt ist, oder baue trotzdem: Das entscheidest nur du, für diesen einen Build.",
        "chk.lessons.no_pins": (
            "Frühere fehlgeschlagene Builds: Der Ordner des Targets ergibt keinen Fingerabdruck, deshalb wurde nach "
            "keinen gesehen."),
        "chk.lessons.none": (
            "Frühere fehlgeschlagene Builds: Dittos Archiv ist nicht eingerichtet (es braucht die Wissensbasis), "
            "deshalb wurde nach keinen gesehen."),
        "chk.lessons.closed":
            "Frühere fehlgeschlagene Builds: Dittos Archiv ließ sich nicht öffnen, deshalb wurde nach keinen gesehen.",
        "chk.basis.config": "config.json des Modells auf dem Hub",
        "chk.basis.count": "Parameterzahl des Hubs",
        "chk.basis.guessed": "aus der Download-Größe geschätzte Parameterzahl",
        "chk.no_host_probe": "die Hardware-Probe dieses Computers ließ sich nicht lesen",
    },
}
