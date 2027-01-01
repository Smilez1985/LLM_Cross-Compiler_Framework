Version 3.4.0 · Stand 2026-11-01

[English](Module_Developer_Guide.md) · **Deutsch**

# Leitfaden für Modulentwickler

Dieser Leitfaden erklärt, wie du dem LLM Cross-Compiler Framework Unterstützung für neue Hardware hinzufügst. Ein
**Target** ist eine Hardware-Familie mit eigenem Werkzeug-Image (etwa Rockchip); ein **Board** ist ein Chip oder
Gerät darin (etwa RK3566). Jedes Target ist ein Ordner unterhalb von `targets/`. Das Rockchip-Target ist das
Vorbild: Wenn dieser Leitfaden „siehe Rockchip“ sagt, schau in `targets/Rockchip/`.

Du brauchst die [Entwicklungsumgebung](../CONTRIBUTING_DE.md#1-entwicklungsumgebung), Docker und ein Gerät der neuen
Hardware (oder ihre technischen Daten).

## Inhalt

1. [Wie das Framework ein Target nutzt](#1-wie-das-framework-ein-target-nutzt)
2. [Ordneraufbau](#2-ordneraufbau)
3. [Ein Target anlegen](#3-ein-target-anlegen)
4. [target.yml und der Capabilities-Block](#4-targetyml-und-der-capabilities-block)
5. [Das Dockerfile](#5-das-dockerfile)
6. [Die Stufen des Builds](#6-die-stufen-des-builds)
7. [Regeln der Sandbox](#7-regeln-der-sandbox)
8. [Ein Target testen](#8-ein-target-testen)
9. [Ein Target teilen](#9-ein-target-teilen)
10. [Was die Stufenmodule aus Version 1.x behalten haben](#10-was-die-stufenmodule-aus-version-1x-behalten-haben)
11. [Die Datei der Hardware-Probe](#11-die-datei-der-hardware-probe)
12. [Bausteine für das Bündel](#12-bausteine-für-das-bündel)

## 1. Wie das Framework ein Target nutzt

1. **Laden.** Beim Start liest der `TargetManager` die `target.yml` in jedem Ordner unterhalb von `targets/`.
   Ordner, deren Name mit `_` oder `.` beginnt (etwa `_template`), werden übersprungen, ebenso eine `target.yml`
   ohne Block `metadata:`. Die Target-ID ist `metadata.id`, wenn gesetzt, sonst der Ordnername. CLI,
   Build-Service, Orchestrator und Build-Engine lösen ein Target über eine einzige Zuordnung von ID zu Ordner auf;
   `llm-cli build start -t` nimmt daher die ID oder den Ordnernamen (in beliebiger Groß- und Kleinschreibung), und
   der Build nutzt in beiden Fällen den richtigen Ordner.
2. **Capabilities.** Der Block `capabilities:` wird gegen das Schema in `orchestrator/schemas/targets.py` geprüft.
   Die GUI bietet genau die dort aufgeführten Formate, Boards und Quantisierungen an, die CLI lehnt alles andere ab,
   und die Tools des MCP-Servers und Dittos starten Builds nur für Targets mit gültigem Block. Ein ungültiger Block
   wird als Fehler protokolliert, und das Target wird dann behandelt, als hätte es keinen.
3. **Image-Build.** Für jeden Build stellt die `BuildEngine` einen Build-Kontext zusammen (`modules/` und
   `scripts/` des Targets, das gemeinsame `entrypoint.sh` als `docker/entrypoint.sh` und das Dockerfile) und baut
   das Image `llm-framework/<Target>:<Build-ID>`. Dieser Schritt hat Netzwerk.
4. **Stufen.** Zuerst wird das Modell auf dem Host bereitgestellt. Dann läuft der Stage-Runner des Frameworks (die
   Laufzeit-Schicht, schreibgeschützt unter `/llmcf` eingehängt) in abgeschotteten Containern ohne Netzwerk: einmal mit `JOB_TYPE=imatrix`, wenn für GGUF eine Importance-Matrix
   gewünscht ist, dann mit `JOB_TYPE=build`. Er führt die vier Stufenmodule des Targets in dieser Reihenfolge aus:
   `source`, `config`, `convert` und `target`, mit den Modulen, die `target.yml` in ihren `stages:`-Plätzen nennt
   ([Abschnitt 6](#6-die-stufen-des-builds)); der imatrix-Auftrag endet nach `convert`.
5. **Ergebnisse.** Dateien, die die Stufen in den Ausgabeordner schreiben, werden nach `output/` kopiert. Die Engine
   ergänzt `build_info.json` um Größe und SHA256-Hash jeder Modelldatei und schreibt `Model_Card.md` und ein ZIP.
   Das Deployment findet Builds über dieses Manifest.

## 2. Ordneraufbau

```text
targets/Rockchip/
├── target.yml           Metadaten und Capabilities
├── dockerfile           Build-Umgebung („Dockerfile“ geht ebenso)
├── modules/
│   ├── source_module.sh   1. source: die Quellen der Werkzeuge im Image
│   ├── config_module.sh   2. config: Prüfung des Auftrags und der Build-Plan
│   ├── convert_module.sh  3. convert: die Umwandlung des Modells
│   ├── target_module.sh   4. target: Quantisierung und die Ergebnisse
│   ├── rkllm_module.sh    RKLLM-Export (RK3588, RK3576), ein Format-Helfer der Stufe convert
│   └── rknn_module.sh     RKNN-Umwandlung, ein Format-Helfer der Stufe convert
└── scripts/
    ├── export_rkllm.py
    └── rknn_converter.py
```

| Datei | Nötig | Wofür |
|---|---|---|
| `target.yml` mit Block `metadata:` | ja | Ohne ihn ist der Ordner kein Target. |
| Block `capabilities:` in `target.yml` | dringend empfohlen; Pflicht, um das Target zu teilen | Ohne ihn können GUI und CLI keine Einstellungen prüfen, die MCP-Tools und Ditto keine Builds für das Target starten, `llm-cli mojo` warnt, und das Target lässt sich nicht als Community-Paket exportieren oder installieren. |
| `Dockerfile` oder `dockerfile` | ja | Das Image, in dem alle Stufen laufen. |
| `Dockerfile.gpu` | optional | Für Builds mit durchgereichter GPU (`llm-cli build start --gpu` oder „Use Host GPU for Build Process“ in der GUI, unter Linux standardmäßig angehakt); ohne diese Datei wird das normale Dockerfile genutzt. |
| Block `stages:` in `target.yml` | optional | Weitere Stufenmodule in drei festen Plätzen: vor convert, zwischen convert und target, nach target ([Abschnitt 6](#6-die-stufen-des-builds)). |
| `modules/build.sh`, `modules/stage_user.sh` | nein | Nicht benutzt: Der Stage-Runner und der Helfer des Stufen-Kontos sind die Laufzeit-Schicht des Frameworks, für jedes Target dieselbe. Ein Target oder Paket, das sie mitbringt, bekommt einen klaren Hinweis, und sie werden übergangen. |
| `modules/source_module.sh`, `config_module.sh`, `convert_module.sh`, `target_module.sh` | ja | Die vier Stufen des Builds ([Abschnitt 6](#6-die-stufen-des-builds)). |
| `modules/rotate_module.sh` | optional | Ein Schritt zwischen convert und target, der die Zwischendatei in voller Genauigkeit ändern darf (mitgeliefert wird keiner; siehe [Abschnitt 6](#6-die-stufen-des-builds)); läuft, wenn der Block `stages:` `rotate` in `between_convert_and_target` nennt (ein Target ohne den Block: wenn die Datei da ist). |
| `modules/benchmark_module.sh` | optional | Läuft in keinem Build: Es misst den Build-Rechner, und ein Modell für ein Board wird auf dem Board gemessen. |
| `modules/patches/*.patch` | optional | Die eigenen Änderungen des Moduls an llama.cpp, als Unified Diffs gegen die Version, die llmcf baut. Die Zielstufe wendet sie in der Reihenfolge ihrer Namen auf eine Kopie der Quelle des Images an und baut daraus `llama-cli` und `llama-server` für das Board; Konvertierung und Quantisierung laufen mit den ungepatchten Werkzeugen des Images. Ein Patch, der nicht passt, stoppt den Build. `README.md` und `MANIFEST.json` des Pakets nennen jeden Patch mit seiner SHA256. Ein Patch ändert nur Textdateien unterhalb des Ordners von llama.cpp (je 512 KB, höchstens 20), und nichts darin darf herunterladen oder einschalten, was llmcf ausgeschaltet lässt. Hinzufügen und entfernen mit [`module edit`](CLI_Usage_DE.md#module-edit) oder im Bearbeitungsfenster. |
| `scripts/` | optional | Hilfsskripte; werden neben `modules/` ins Image kopiert. |

## 3. Ein Target anlegen

### 3.1 Das Board untersuchen

Die Probe läuft auf dem Gerät, weil der Build aus ihrem Ergebnis geplant wird. Per SSH:

```bash
llm-cli scan --device 192.0.2.10 --user dietpi
```

Die CLI prüft beim ersten Mal den Hostschlüssel des Geräts (wie das Deployment), schickt `hardware_probe.py` an
`python3 -I`, wenn das Gerät Python 3.8 oder neuer hat, sonst `hardware_probe.sh`, schreibt
`target_hardware_config.txt` und behält das Profil unter der ID des Geräts
([Abschnitt 11.5](#115-wo-profile-liegen)). Auf dem Gerät wird nichts installiert. Ohne SSH kopierst du eine Probe auf
das Gerät, führst sie dort aus und bringst die Datei zurück:

```bash
python3 -I hardware_probe.py                                 # Python 3.8 oder neuer
sh hardware_probe.sh                                         # Linux ohne Python, jede POSIX-Shell
powershell -ExecutionPolicy Bypass -File hardware_probe.ps1  # Windows ohne Python
```

Die Datei enthält das Betriebssystem (ID, Version, Familie, Kernel, Init-System), die Architektur, die C-Bibliothek
und ihre Version, CPU-Modell, Kerne, Cluster und Merkmale, Speicher, SoC, NPU und GPUs; keinen Hostnamen, keine
Seriennummer und keine MAC-Adresse. Die Probes fragen nichts und installieren nichts; `hardware_probe.sh
--install-tools` bietet zuerst an, `vulkan-tools` zu installieren, und `hardware_probe.ps1 -Elevate` startet sich mit
Administratorrechten neu. Das Format beschreibt [Abschnitt 11](#11-die-datei-der-hardware-probe).

Im Build-Reiter der GUI führt **Scan / Import... > Remote Scan via SSH...** die Shell-Probe per SSH auf einem Gerät
aus (mit derselben Prüfung beim ersten Kontakt) und holt das Ergebnis ab. `llm-cli scan` ohne `--device` untersucht
den Rechner, an dem du arbeitest.

### 3.2 Das Gerüst erzeugen

Es gibt drei Wege; alle enden im selben Modulgenerator (`orchestrator/Core/module_generator.py`).

- **GUI-Assistent:** **Tools > Create Hardware Module...** Lies die Probe-Datei mit dem Standard-Import (feste
  Auswertung) ein oder lass Ditto sie analysieren, füge auf Wunsch mit „Deep Ingest“ Dokumentationsseiten zur
  Wissensbasis hinzu, prüfe dann die Seiten für Hardware, Docker und Flags und bestätige die Zusammenfassung. Für
  Der Import schlägt den Modulnamen aus der Probe vor (ihr Board, sonst ihr SoC oder ihre CPU, eindeutig unter deinen
  Targets) und das SDK aus ihren Beschleunigern; Flags schlägt er keine vor, denn das Build-Rezept plant sie aus der
  Probe des Boards. Die Compiler des Cross-Builds des Board-Pakets kommen aus dem Dockerfile der Vorlage (GCC für die
  Architektur des Moduls), nicht aus Paketen, die der Assistent ergänzt. Die Seite der Zusammenfassung
  („Zusammenfassung“) hat zwei Kästchen, beide standardmäßig aus: den Wissens-Schnappschuss
  ([Abschnitt 3.4](#34-was-der-generator-schreibt-und-was-du-ergänzt)) und „Export for community after creating“
  ([Abschnitt 9.2](#92-ein-target-für-die-community-exportieren)). Die letzte Seite ist der Schritt „alle Dateien
  bearbeiten“ ([Abschnitt 3.6](#36-alle-dateien-bearbeiten-bevor-das-modul-gespeichert-wird)); **Finish** dort
  speichert das Modul.
- **CLI:** `llm-cli module create` nimmt jeden Wert des Assistenten als Option (`--name`, `--arch`, `--sdk`,
  `--description`, `--base-image`, `--packages`, `--cpu-flags`, `--cmake-flags`, `--setup-commands DATEI`,
  `--quantization-logic DATEI`, `--knowledge-root URL`) und fragt nach Name, Architektur, SDK, Basis-Image,
  Beschreibung, Paketen und CPU-Flags, wenn sie fehlen. Mit `--probe <Probe-Datei>` (dem Profil, das
  `llm-cli scan --device` schreibt) wird die Probe im Probe-Speicher abgelegt, wie der Assistent sie ablegt (der Befehl
  nennt ihre Probe-ID), Name, Architektur und SDK werden wie im Assistenten aus ihr vorgeschlagen, und der `runtime:`-Block des
  Moduls wird aus ihr geplant; eine Datei, die kein Probe-Profil ist, wird abgelehnt. Die Flags gehen in die
  Config-Stufe ([Abschnitt 3.4](#34-was-der-generator-schreibt-und-was-du-ergänzt)). Ein relatives `targets_dir`
  gilt relativ zur Installation, wie bei den übrigen Befehlen. `--edit` fügt den Schritt „alle Dateien bearbeiten“ hinzu
  ([Abschnitt 3.6](#36-alle-dateien-bearbeiten-bevor-das-modul-gespeichert-wird)).
- **CLI mit Ditto:** `llm-cli module generate-ai target_hardware_config.txt` (auf Wunsch mit `--provider` und
  `--model` für diesen Lauf). Ditto liefert einen strukturierten Vorschlag (Architektur, SDK, Basis-Image, Pakete,
  CPU- und CMake-Flags, Einrichtungsbefehle, Quantisierungsblock). Ist die Wissensbasis eingeschaltet, zieht es
  vorher passende Dokumentationsauszüge hinzu. Der Vorschlag wird vollständig angezeigt; geschrieben wird erst nach
  deiner Bestätigung. Leerzeichen im Modulnamen werden zu Unterstrichen. Ist die Probe-Datei ein Probe-Profil, wird
  der `runtime:`-Block daraus geplant, wie bei der im Assistenten eingelesenen Probe-Datei.

### 3.3 Was der Generator prüft

Jeder Wert landet in einem Dockerfile, in YAML oder in einem Shell-Skript; deshalb wird er geprüft, bevor eine
Vorlage ausgefüllt wird:

- **Name:** 1 bis 64 Buchstaben, Ziffern, Leerzeichen, `_`, `.` oder `-`, beginnend mit Buchstabe oder Ziffer. Der
  Ordnername ist der kleingeschriebene Name mit Unterstrichen (aus `My Board` wird `my_board/` in deinem Target-Ordner:
  `~/.llm-framework/targets/` bei einem installierten Framework, `targets/` in einem Entwickler-Checkout).
- **Architektur:** eine von `aarch64`, `x86_64`, `armv7l`, `riscv64`.
- **Basis-Image:** muss per Digest festgelegt sein (`image@sha256:...`), außer es beginnt mit `debian:`, `ubuntu:`,
  `rocm/dev-ubuntu-`, `rocm/rocm-terminal:` oder `python:`. Die vorgebauten CUDA-Images von NVIDIA sind nicht
  ausgenommen: Für die GPU-Vorlage ist ein per Digest festgelegtes `nvidia/cuda:<Version>-devel-ubuntu22.04`-Image
  der ausdrückliche Opt-in aus [Abschnitt 5.2](#52-cuda-in-der-gpu-vorlage); jedes andere `nvidia/cuda`-Image wird
  abgelehnt. Ein vorgebautes llama.cpp-Image wird ebenfalls abgelehnt.
- **Pakete:** gültige Debian-Paketnamen. **Flags:** einfache Compiler- oder CMake-Optionen wie `-mcpu=cortex-a76`
  oder `-DGGML_CUDA=ON`. Die Config-Stufe nutzt sie für den Cross-Build des Board-Pakets, und der Plan aus der Probe
  des Boards gewinnt, wo er entscheidet (siehe „Wo die Flags genutzt werden“ unten); der `runtime:`-Block hält sie
  als Aufzeichnung fest. Die CMake-Flags dürfen keine Option von llama.cpp einschalten, die beim Bauen etwas herunterlädt
  (`-DLLAMA_USE_PREBUILT_UI=ON`, `-DLLAMA_CURL=ON`, `-DGGML_CUDA_CCCL_VERSION=...`,
  `-DFETCHCONTENT_FULLY_DISCONNECTED=OFF`) oder `llama-server` Unterprozesse gibt (`-DLLAMA_SUBPROCESS=ON`): Builds
  haben kein Netzwerk, und das Board-Paket eines von Hand übergebenen Hardware-Profils nimmt diese Flags. Sie werden
  mit dem Grund des Build-Rezepts abgelehnt (`refused_option` in `orchestrator/runtime/build/recipe.py`, die Regel,
  der jeder Build-Plan folgt). Sie dürfen CMake auch kein Skript ausführen lassen (`-C`, einen Initial-Cache, oder
  `-P`): Ein Skript kann jede Option setzen.
- **Shell-Code** (Einrichtungsbefehle, Quantisierungsblock): keine Downloads (`curl`, `wget`, ...), kein `sudo`,
  kein Löschen von `/`, kein `chmod 777`, kein Schreiben auf Rohgeräte, kein Docker-Socket und kein `docker run`,
  kein Ausführen erzeugten Codes; keine Steuerzeichen. Jedes erzeugte Skript muss `bash -n` bestehen.
- **Ort:** Das Target entsteht nur direkt unterhalb von `targets/`, nie über einem bestehenden Target (auch nicht
  bei anderer Groß- und Kleinschreibung), und es wird wieder entfernt, wenn die Erzeugung scheitert.
- **Der fertige Ordner:** Bevor der Generator Erfolg meldet, muss das neue Target dieselben Prüfungen bestehen wie
  ein Community-Paket ([Abschnitt 9.1](#91-was-die-prüfungen-verlangen)), darunter, dass nirgends ein Platzhalter der
  Vorlage übrig ist. Scheitert etwas, wird der Ordner entfernt, und der Fehler führt die Probleme auf.

### 3.4 Was der Generator schreibt und was du ergänzt

Der Generator schreibt `target.yml` (Metadaten, `supported_boards`, `docker`, `modules`, `optimization_profiles`,
`requirements`, einen Block `capabilities:` und einen Block `runtime:`), ein `Dockerfile` (aus dem `Dockerfile.gpu` der Vorlage, wenn das
SDK „cuda“ oder das Basis-Image „nvidia“ enthält), einen leeren Block `stages:` (keinen Stage-Runner: der ist der des Frameworks), die vier Stufenmodule
`modules/source_module.sh`, `config_module.sh`, `convert_module.sh` und `target_module.sh` (mit dem Namen des Moduls,
seiner Architektur und seinem Basis-Image in ihren Köpfen), `modules/benchmark_module.sh`, `generate_profile.sh` und
die `scripts/` der Vorlage (`modules/rkllm_module.sh`, `modules/rknn_module.sh` und ihre Konverterskripte nur, wenn
ein angegebenes Format sie nennt, [Abschnitt 3.8](#38-die-allgemeine-vorlage-formate-als-variablen)), und die Formate
des Moduls als `template_variables:` in `target.yml`. Die Felder des Assistenten
landen in der Stufe, zu der sie gehören: die Einrichtungsbefehle in der Stufe source, die Quantisierungslogik in der
Stufe convert und die Packbefehle in der Stufe target.

**Der Capabilities-Block.** Jedes erzeugte Target bekommt einen, mit der Unterstützungsstufe `community`; so prüfen
der Builder, die CLI und KI-Clients seine Build-Einstellungen von Anfang an. Für ein Modul namens „My Board“ sieht er
so aus:

```yaml
capabilities:
  schema_version: 1
  support_level: community
  default_board: my_board
  boards:
    my_board:
      label: My Board
  formats:
    gguf:
      label: GGUF (llama.cpp)
      input: [hf]
      quantizations: [Q4_K_M, Q4_0, Q5_K_M, Q6_K, Q8_0, F16]
      default_quantization: Q4_K_M
      imatrix: true
      dataset: optional
```

- **Boards:** die Boards, die der Generator bekommt; die ID ist der kleingeschriebene Name mit Unterstrichen, das
  Label der Name. Der GUI-Assistent und `llm-cli module create` übergeben keine, `generate-ai` übergibt den
  Modulnamen; in der Praxis ist also der Modulname das einzige Board.
- **Quantisierungen:** die Bezeichnungen der `case`-Zweige in der Quantisierungslogik des Assistenten oder des
  Vorschlags von Ditto (zum Beispiel `Q4_K_M)` oder `Q4_K_M|Q5_K_M)`; nur Namen aus Buchstaben, Ziffern und `_`).
  Ohne solche Zweige: `Q4_K_M`, `Q4_0`, `Q5_K_M`, `Q6_K`, `Q8_0` und `F16`. Die erste ist der Standard. Die
  Bezeichnungen werden übernommen, wie sie dastehen, `Q4_K_M|q4_k_m)` führt also beide Schreibweisen auf. Behalte
  eine Schreibweise im Block: Anfragen werden ohne Beachtung der Groß- und Kleinschreibung zugeordnet, und andere
  Namen gehören in `aliases` (zum Beispiel `INT8: Q8_0`).

**Der Runtime-Block.** Die Hardware-Probe läuft auf dem Target, und das Build-Rezept
(`orchestrator/runtime/build/recipe.py`) leitet daraus ab, wie die llama.cpp-Laufzeit des Boards (`llama-server`,
`llama-cli`, `llama-bench`, `llama-perplexity`) aus dem festgelegten Commit gebaut wird. Der Generator schreibt eine
Zusammenfassung dieses Plans in `target.yml`. Mit der Probe eines Radxa ZERO 3W (RK3566, DietPi) und den Flags, die
ein Assistent vorgeschlagen hat, sieht er so aus:

```yaml
runtime:
  schema_version: 1
  built_from: source
  recipe: orchestrator/runtime/build/recipe.py
  purpose: device-runtime
  arch: arm64
  os: linux
  profile_perf_key: 2beb8057d73cf1dcc0a5db4f830650d61814ef9b953159f42733c224929fd833
  libc: glibc
  libc_min: glibc-2.36
  placement: cross
  builder_base: debian-12
  cpu: explicit
  cpu_arm_arch: armv8.2-a+dotprod+fp16
  backends: [cpu]
  targets: [llama-server, llama-cli, llama-bench, llama-perplexity]
  advisory:
    cpu_flags: -mcpu=cortex-a55
    cmake_flags: -DGGML_NATIVE=OFF
    note: "from the module wizard or an AI; a record here, not used by the device runtime ..."
```

- **Woher die Probe kommt:** die im Assistenten eingelesene Probe-Datei, die Probe-Datei von `module generate-ai`
  oder `llm-cli module create --probe <Datei>`. Ohne Probe enthält der Block die Architektur, `backends: [cpu]` und
  einen Hinweis, dass die Laufzeit beim Bauen aus der Probe des Boards geplant wird (`llm-cli scan --device`).
- **Was die Felder bedeuten:** `libc_min` ist die C-Bibliothek des Geräts, der Cross-Build nutzt also eine
  Builder-Basis, die nicht neuer ist (`builder_base`, aus `build_bases` in `configs/llama_runtime.yml`);
  `cpu_arm_arch` (ARM) oder `cpu_features` (x86) sind die CPU-Optionen aus der Probe, `cpu: all-variants` heißt, die
  Probe konnte es nicht sagen und jede CPU-Variante wird gebaut, `cpu: native` ein Build auf dem Gerät selbst;
  `backends` die Builds, die sich lohnen (der CPU-Build zuerst); `profile_perf_key` kennzeichnet die Probe für
  Benchmark-Ergebnisse; `notes` sagen, was das Rezept weggelassen hat und warum.
- **Eine Aufzeichnung, keine Eingabe:** Die Geräte-Laufzeit wird beim Bauen immer neu aus der eigenen Probe des
  Geräts geplant; ein geänderter Block, auch einer in einem Community-Paket, ändert also keinen Build. Der Block eines
  Pakets muss trotzdem zum Schema passen (`TargetRuntime` in `orchestrator/schemas/targets.py`).
- **Wo die Flags genutzt werden:** CPU- und CMake-Flags aus dem Assistenten, aus `module create` oder aus Dittos
  Vorschlag gehen in `config_module.sh`, das sie für den Cross-Build des Board-Pakets nutzt (die llama.cpp-Programme,
  die die Target-Stufe für das Board baut): die CPU-Flags in den Compiler-Flags der Toolchain, die CMake-Flags in der
  cmake-Zeile von llama.cpp. Der Plan aus der Probe des Boards kommt nach ihnen und gewinnt, wo er entscheidet
  (`-march`, `GGML_CPU_ARM_ARCH`, die x86-Optionen, `GGML_NATIVE=OFF`). Im `runtime:`-Block sind sie nur eine
  Aufzeichnung unter `advisory`: Die Geräte-Laufzeit wird aus der Probe des Geräts geplant und nutzt sie nicht.

**Wissens-Schnappschuss (nur auf Wunsch).** Auf der letzten Seite des Assistenten ist das Kästchen „Attach the
knowledge crawled for this target (Deep Ingest, privacy scrub applied)“ standardmäßig aus und lässt sich erst
einschalten, wenn in diesem Assistenten Deep Ingest gelaufen ist. Dann exportiert der Generator nur die Seiten, die
von den in diesem Assistenten eingegebenen URLs gecrawlt wurden, datenschutzbereinigt (Home-Ordner, Adressen, Host-
und Benutzernamen, Schlüssel), nach `knowledge/initial_knowledge.json`, mit einer `README.md` daneben, die sagt,
was die Datei enthält. Solange ein Deep Ingest noch läuft, bleibt Finish gesperrt, damit der Schnappschuss jede
gecrawlte Seite enthält; stammt keine gespeicherte Seite von diesen URLs, sagt der Assistent, dass kein
Schnappschuss angehängt wurde. Sonst kommt nichts aus deiner Wissensbasis in das Modul, und ohne das Kästchen gibt es
keinen Ordner `knowledge/`. `llm-cli module create` und `generate-ai` hängen nie Wissen an. Das Framework nimmt
diese Datei nicht in eine Wissensbasis auf, und die Platzhalterprüfung des Generators lässt sie aus (gecrawlte
Seiten können durchaus Text wie `YYYY-MM-DD` enthalten). Die Seiten bleiben unter den Bedingungen ihrer Eigentümer;
die Lizenz eines Pakets deckt sie nicht ab. Seiten, die mit vollem Text unter einer Lizenz bleiben, die ihren Text oder
Erlaubnishinweis verlangt (MIT, BSD, ISC, Apache-2.0, MPL-2.0, CC BY, CC BY-SA), bekommen den kanonischen Lizenztext
in `knowledge/LICENSES/<SPDX-ID>.txt` und eine `knowledge/NOTICE`, die jede Seite mit Quelladresse, Copyright-Zeile
und Lizenz aufführt; die Platzhalterprüfung lässt auch diese aus, und ein Export erstellt sie neu aus dem
Schnappschuss.

Auf deinem Computer wird der Schnappschuss nicht importiert: seine Seiten sind schon in deiner Wissensbasis.
Exportierst du das Target als Paket, reist der Schnappschuss mit, und das Framework des Empfängers prüft ihn bei der
Installation wie ein Wissenspaket (eine Liste von Seiten, jede mit ihrer Quelle, und seine Lizenzdateien) und
importiert ihn unter diesem Target in dessen Wissensbasis, mit einem Snapshot dieser Wissensbasis vorher; eine neuere
Version deines Target-Pakets ersetzt dort die Auszüge der älteren.

Das Ergebnis ist ein **Gerüst**, noch kein funktionierendes Target:

- **Der Capabilities-Block ist ein Ausgangspunkt.** Ergänze deine echten Boards, weitere Formate, Quantisierungen je
  Board und den Bedarf an Kalibrierdaten ([Abschnitt 4](#4-targetyml-und-der-capabilities-block)), und halte den
  Block im Einklang mit `config_module.sh` (Namen von Format, Board und Typ).
- **Die Stufen der Vorlage folgen den Rockchip-Stufen** (`targets/Rockchip/modules/`):
  `convert_hf_to_gguf.py` und `build/bin/llama-quantize` / `llama-imatrix` von llama.cpp unter
  `LLAMA_CPP_PATH` (`/usr/src/llama.cpp`), die F16-Zwischendatei im Arbeitsordner (`BUILD_SCRATCH_DIR`, nie `/tmp`),
  dieselben GGUF-Typlisten und Regeln für die Importance-Matrix sowie der Auftrag `imatrix`. Die Zweige deines
  Quantisierungsblocks laufen zuerst, in der Stufe convert; ein Zweig kann `build_gguf <TYP>` oder
  `convert_to_gguf <Ausgabetyp> <Datei>` aufrufen, und jeder andere Typ läuft über `build_gguf`, das Typen ablehnt,
  die llama-quantize nicht kennt. `build_gguf` überlässt das Quantisieren der Stufe target. Nichts wird unverändert
  durchkopiert, und ein Build, der kein Artefakt schreibt, scheitert.
- **Einrichtungsbefehle laufen einmal,** in der Stufe source. Jede Stufe ist ein eigener Prozess: Was die Befehle
  exportieren, erreicht die Stufen convert und target (über `sdk_environment.sh` im Stufenordner, auch wenn ein Build
  fortgesetzt wird), eine nur gesetzte Variable nicht.
- **Das Vorlagen-Dockerfile baut die Konvertierungswerkzeuge von llama.cpp** mit denselben Schritten wie
  `targets/Rockchip/dockerfile` ([Abschnitt 5.1](#51-llamacpp-im-image-rezepte-keine-binärdateien)): den
  festgelegten Commit in `/usr/src/llama.cpp`, `llama-quantize`, `llama-imatrix`, `llama-perplexity`,
  `llama-completion` und `llama-bench`, abgestimmt auf den Build-Rechner, und die Abhängigkeiten des Konverters.
  Behalte diese Schritte, wenn du das Dockerfile änderst.

### 3.5 CMake-Flags eines Moduls

Die CMake-Flags eines Moduls (`cmake_flags` aus dem Assistenten oder dem Vorschlag einer KI, als `CMAKE_OPTIONS` in
`modules/config_module.sh` geschrieben, und `LLAMA_CMAKE_ARGS` eines Dockerfiles) folgen einem Urteil,
`cmake_flag_verdicts` aus `orchestrator/runtime/build/recipe.py`. Der Modul-Generator, die Ordnerprüfung, der
Build-Plan und die letzte Prüfung des Pakets im Build-Container (`module_flag_verdicts` in `target_module.sh`) urteilen
gleich (`tests/test_module_flags.py` lässt beide über `tests/data/cmake_flag_vectors.json` laufen).

- **Erlaubt:** `-DNAME=WERT`, auch `-D NAME=WERT` und `-DNAME:TYP=WERT`, und CMakes eigene Warnungswörter (`-Wdev`,
  `-Wno-dev`, `-Werror=dev`, `-Wdeprecated`, `-Wno-deprecated` und ihre `error=`-Formen).
- **Nie:** was CMake Code oder eine andere Toolchain laden lässt (`CMAKE_PROJECT_INCLUDE`,
  `CMAKE_PROJECT_INCLUDE_BEFORE`, `CMAKE_PROJECT_<name>_INCLUDE`, `CMAKE_PROJECT_TOP_LEVEL_INCLUDES`,
  `CMAKE_TOOLCHAIN_FILE`, `CMAKE_MODULE_PATH`, `CMAKE_USER_MAKE_RULES_OVERRIDE*`, `-C`, `-P`, `--preset`,
  `--toolchain`), was CMake oder den Build ein anderes Programm ausführen lässt (`CMAKE_<LANG>_COMPILER_LAUNCHER`,
  `CMAKE_<LANG>_LINKER_LAUNCHER`, `CMAKE_<LANG>_CLANG_TIDY`, `_CPPCHECK`, `_CPPLINT`, `_INCLUDE_WHAT_YOU_USE`,
  `_ICSTAT`, `CMAKE_LINK_WHAT_YOU_USE_CHECK`, `CMAKE_CROSSCOMPILING_EMULATOR`, `CMAKE_MAKE_PROGRAM`; für ccache
  `GGML_CCACHE`), Quell- und Build-Ordner (`-S`, `-B`: die setzt der Build-Plan), die `FETCHCONTENT_*`-Variablen (die
  setzt nur der Abhängigkeits-Cache des Frameworks), ein `CMAKE_PREFIX_PATH`, der etwas anderes nennt als absolute
  Ordner im Build-Container, eine Option, mit der llama.cpp etwas herunterladen würde, und jedes Wort, das keine
  CMake-Option ist.
- **Die Person entscheidet:** Ein gültiger CMake-Schalter außerhalb der Allowlist (`-G`, `-T`, `-A`, `-U`, `--fresh`,
  `--log-level`, `--log-context`, `--debug-output`, `--debug-find`, `--trace`, `--trace-expand`,
  `--warn-uninitialized`, `--no-warn-unused-cli`, `--check-system-vars`, `--compile-no-warning-as-error`,
  `--install-prefix`) ist keine Ablehnung. Wird das Modul gebaut, zeigt der Builder (oder `llm-cli build start` im
  Terminal), was jede Option tut, und eine Empfehlung für das Modell und die Quantisierung, die gebaut werden, aus dem
  Rezept-Plan des Targets für diese Hardware; die Person erlaubt die Optionen oder macht mit den Standard-Flags weiter
  (die Optionen bleiben aus dem Cross-Build des Pakets draußen). Die Entscheidung lässt sich für diese Modulversion und
  diese Flags merken (`--remember-flags` oder das Häkchen der Frage): eine neue Version oder andere Flags fragen
  wieder. Nur die Person entscheidet: Ein von einer KI gestarteter Build stoppt mit `needs_person` (Blocker
  `module_flags_undecided`), außer die Person hat eine Entscheidung gemerkt. Ohne Terminal gibt `--module-flags allow`
  oder `--module-flags standard` die Entscheidung.
- **Frischer Cache, keine Toolchain aus der Umgebung:** Jeder cmake-Aufruf der eigenen Skripte eines Moduls (das
  `cmake`, das `stage_env.sh` der Laufzeit-Schicht prüft) startet einen Configure-Lauf mit `--fresh` (wenn das CMake des Images es kennt), so dass eine
  in einem Build-Ordner liegende `CMakeCache.txt` nichts setzt, und läuft ohne eine Umgebungsvariable
  `CMAKE_TOOLCHAIN_FILE`, außer der Build-Plan hat genau diese Datei gesetzt. Die Ordnerprüfung liest die Flags, wie
  sie geschrieben sind: Ein Wort, das die Shell erweitert (`$X`), ist eine Grenze dieser Prüfung; das geprüfte cmake
  und die letzte Prüfung des Pakets sehen die erweiterten Wörter.
- **Download-Optionen mit einer geholten Abhängigkeit:** `-DLLAMA_BUILD_BORINGSSL=ON`, `-DLLAMA_BUILD_LIBRESSL=ON` und
  `-DGGML_CPU_KLEIDIAI=ON` würden llama.cpp beim Bauen BoringSSL, LibreSSL oder KleidiAI herunterladen lassen. In den
  Flags eines Moduls sind sie erlaubt, weil das Framework diese Abhängigkeit vor dem Build holt
  (`orchestrator/runtime/build/deps.py`): außerhalb der Sandbox, nie im Offline-Modus, genau so festgelegt, wie das
  festgelegte llama.cpp sie angibt (ein Git-Tag oder ein Archiv, geprüft gegen die MD5, die llama.cpp nennt), mit der
  sha256 seines Baums, die beim ersten Holen festgehalten und bei jeder späteren Nutzung geprüft wird. Sie liegt
  schreibgeschützt in einem Abhängigkeits-Cache unter dem Cache-Ordner des Frameworks und wird nur lesend in den Build
  eingehängt (`LLMCF_DEPS`); der Cross-Build lässt `FETCHCONTENT_SOURCE_DIR_<NAME>` darauf zeigen und behält
  `FETCHCONTENT_FULLY_DISCONNECTED=ON`, der Build selbst lädt also weiter nichts herunter. Im Offline-Modus stoppt eine
  Abhängigkeit, die nicht im Cache ist, den Build mit dem, was fehlt. Der Build-Plan nennt jede Abhängigkeit mit Quelle,
  Pin und Größe, so zeigt ein von einer KI gestarteter Build den Download in der Frage, die die Person beantwortet.
  `llm-cli build deps list|fetch|delete` (in der GUI Build > Build-Abhängigkeiten…) listet, holt und löscht die
  Einträge des Caches. Andere Download-Optionen (CUDA CCCL, ZenDNN, llguidance, der Header der virtuellen GPU, OpenMP
  unter Windows) haben keine festgelegte Quelle und bleiben abgelehnt.

### 3.6 Alle Dateien bearbeiten, bevor das Modul gespeichert wird

Herstellerpfade und Flags, die die Vorlage nicht kennen kann, werden im Schritt „alle Dateien bearbeiten“ von Hand
fertiggestellt: auf der letzten Seite des Assistenten, mit `llm-cli module create --edit` und, für ein Target, das es
schon gibt (eines, das du früher erzeugt hast, oder eines aus der Community), mit `llm-cli module edit <target>` oder
**Build > Targets... > Dateien bearbeiten...**. Auch ein Modul, dessen Build gescheitert ist, wird hier von Hand
repariert.

- **Die Dateien.** Die vier Stage-Module, die Slot-Module, die die `target.yml` in ihrem Block `stages:` nennt
  ([Abschnitt 6](#6-die-stufen-des-builds)), die `target.yml` und jedes Dockerfile. Nie der Stage-Runner des
  Frameworks (`orchestrator/runtime_layer/runner.sh`, der Runner jedes Builds), keine Runner-Datei, die ein Target
  mitbringt (`modules/build.sh`, `stage_user.sh`, die Builds ignorieren), keine Hilfsskripte und nicht das gecrawlte
  Wissen. Der Schritt ändert diese Dateien; er legt keine an und löscht keine (ein neues Slot-Modul ist eine Datei, die
  du selbst in `modules/` anlegst).
- **Bevor es gespeichert wird.** Der Assistent und `module create --edit` erzeugen das Modul in einem privaten
  Arbeitsordner außerhalb des Targets-Ordners; es kommt erst beim Speichern in den Targets-Ordner, also ist ein Modul,
  das gerade bearbeitet wird, nie ein Target, das ein Build nehmen könnte. Wer im Assistenten zurückgeht und eine Seite
  ändert, erzeugt die Dateien neu (die bisherigen Änderungen fallen dann weg; die Seite sagt es).
- **Der Diff.** Jede geänderte Datei wird als Unified Diff gegenüber der Fassung gezeigt, die der Generator schrieb
  (bei einem bestehenden Modul: gegenüber den zuletzt gespeicherten Dateien).
- **Die Prüfungen.** Finish, Speichern und die Frage der CLI kommen erst, wenn `validate_target_folder`
  ([Abschnitt 9.1](#91-was-die-prüfungen-verlangen)) auf einer Kopie mit deinen Änderungen bestanden hat: die
  Sperrmuster für Shell-Code, die Platzhalter der Vorlage, die gepinnten Images, die Slots, `bash -n`. Solange eine
  Prüfung scheitert, wird nichts gespeichert, und die Gründe werden gezeigt. Die Markierungen `untested` und
  `provenance` der `target.yml` bleiben, wie sie sind: Nur ein Lauf auf dem Board ändert `untested`, nie eine
  Bearbeitung (das Ergebnis eines Builds liegt neben der `target.yml`,
  [Abschnitt 3.7](#37-durch-einen-build-getestet-nach-einem-gescheiterten-repariert)).
- **Der Vorschlag einer KI.** Ditto oder eine KI-App kann eine Änderung als Unified Diff vorschlagen: über die
  GUI-Werkzeuge ins Feld „Vorschlag“ des Schritts (im Fenster angewendet, markiert, mit einem Rückgängig gelistet, im
  Diff gezeigt; eine Datei, die du selbst bearbeitet hast, wird nie überschrieben) oder als Datei, die du mit
  `module edit --apply` oder **Diff anwenden...** anwendest. Ein Vorschlag ist nur eine Änderung im Schritt: Erst dein
  Finish, Speichern oder Ja schreibt ihn.

```bash
llm-cli module create --name my_board --arch aarch64 --sdk None --edit
llm-cli module edit my_board --file modules/config_module.sh
llm-cli module edit my_board --apply proposal.diff
```

### 3.7 Durch einen Build getestet, nach einem gescheiterten repariert

Jedes Modul, das nicht mit llmcf mitgeliefert ist (deines, das einer KI, ein installiertes Paket), hat einen Build-Test:
**ungetestet**, bis ein Build besteht, **getestet** nach einem Build, dessen Target-Stufe bestanden hat (das
Board-Paket erstellt), **Nacharbeit nötig** nach einem Build, der im Teil des Moduls gescheitert ist (sein Build-Image
aus seinem Dockerfile oder seine Stage-Module). Ein Fehlschlag, den die Musterbibliothek auf den Computer zurückführt
(volle Platte, Berechtigung der Container-Engine, Netz, Speicher), oder einer vor dem Teil des Moduls (der
Modell-Download, die Prüfungen) markiert nichts. `llm-cli targets list`, Build > Targets..., der Tooltip im Builder und
die KI-Tools (`build_test`) zeigen den Zustand; die KI-Tools ändern ihn nie.

- **Wo er liegt.** In `.lcf-module-test.json` neben der `target.yml`, nur für dich lesbar: der Zustand, der bestandene
  Build (ID, Datum, Framework-Version), der neueste gescheiterte Build mit seinem Fehler und den letzten 400 Zeilen
  seines Logs (Geheimnisse geschwärzt), ein wartender Reparaturvorschlag und der Verlauf der Ergebnisse, Reparaturen und
  Bearbeitungen. Er wird nie in die `target.yml` geschrieben: Jede Datei des Ordners zählt in den Digest des Targets,
  den das Build-Image, ein Rezept und die Signaturprüfung eines Pakets vergleichen. Sein Name ist reserviert wie die
  Herkunftsdatei eines Pakets, also ist er nie Teil eines Pakets, das du exportierst.
- **Geänderte Dateien zählen.** Der Zustand gehört zu den Dateien, die ein Build benutzt hat: Weichen die Dateien des
  Ordners davon ab, ist das Modul wieder ungetestet („changed since build ...“), ob du sie im Bearbeitungsschritt oder
  anderswo geändert hast.
- **Reparatur von Hand.** `llm-cli module repair <target>` oder Build > Targets... > Dateien bearbeiten... öffnet den
  Bearbeitungsschritt ([Abschnitt 3.6](#36-alle-dateien-bearbeiten-bevor-das-modul-gespeichert-wird)) mit Fehler und
  Log des gescheiterten Builds im Blick; Diff, Prüfungen und dein Speichern wirken wie bei jeder Bearbeitung.
- **Reparatur aus dem Log.** `llm-cli module repair <target> --propose` oder **Reparatur aus dem Log vorschlagen**
  fragt die Analyse der Selbstheilung: zuerst die Musterbibliothek (eine bekannte Ursache gibt einen Schritt als Text;
  nichts wird ausgeführt), dann Ditto, das das Log (bereinigt, geschwärzt, als nicht vertrauenswürdiger Text
  eingepackt) und die Dateien des Moduls liest und mit einem Unified Diff antwortet. Auch eine KI-App kann einen
  vorschlagen, mit `propose_healing_fix` und seinem Feld `module_diff` (sie liest Dateien und Log mit
  `get_target_capabilities` und `module_files`). Ein Diff, der nicht auf die Dateien passt oder einen gefährlichen
  Befehl nennt, wird abgelehnt; einer, der passt, wartet im Datensatz und wird im Bearbeitungsschritt angewendet,
  markiert, mit **Vorschlag zurücknehmen**. Nur dein Speichern schreibt ihn. Für ein Modul aus der allgemeinen Vorlage
  darf ein Vorschlag stattdessen geänderte Variablenwerte sein ([Abschnitt 3.8](#38-die-allgemeine-vorlage-formate-als-variablen):
  `--variables`, `module_variables`), die zu demselben Diff werden; sonst ist ein Vorschlag ein Diff der Dateien.
- **Nach der Reparatur.** Die Reparatur kommt in den Verlauf, und das Modul bleibt ungetestet, bis ein Build besteht;
  der gescheiterte Build wird mit seinen Einstellungen erneut angeboten (die Frage des Builders, `--retry` oder die
  Zeile `llm-cli build start`, die der Befehl ausgibt).

```bash
llm-cli targets list
llm-cli module repair my_board --propose --retry
```

### 3.8 Die allgemeine Vorlage: Formate als Variablen

`targets/_template` ist eine Vorlage für jede Hardware. Ihre Stufen enthalten das Muster; was vom Board oder vom SoC
abhängt, sind die **Variablen der Vorlage** im Modul: die Toolchain (Basis-Image, Pakete, apt-Quellen des Herstellers,
gepinnte pip-Pakete und Downloads), die Flags, die Setup-Befehle und für jedes **Ausgabeformat**:

| Variable | Bedeutung |
|---|---|
| `id`, `label` | Das Format, wie Builds es nennen (`hef`, `engine`, ...), und seine Bezeichnung. |
| `converter.command` | `llama.cpp` (GGUF, die eigenen Stufen der Vorlage), ein Programm des Build-Images mit absolutem Pfad oder schlichtem Namen auf seinem `PATH`, oder ein Helfer, den die Vorlage hat (`modules/rknn_module.sh`, `modules/rkllm_module.sh`). |
| `converter.args` | Seine Argumente, je ein Wort (Buchstaben, Ziffern und `. , : = + / @ % _ -`), mit den Platzhaltern `{input}`, `{output}`, `{output_dir}`, `{quant}`, `{model_name}`, `{work_dir}`. |
| `input`, `output_extension` | Die Eingabeformate, die es nimmt (`hf`, `onnx`, `gguf`), und die Endung seiner Ausgabe. |
| `quantizations`, `default_quantization` | Seine Typen, wie der Konverter sie schreibt. |
| `runtime_libraries` | Jede Bibliothek, die das Board braucht: `name`, `version`, `image_path` (im Build-Image), `redistributable` (standardmäßig nein) und, wenn sie nicht weitergegeben werden darf, `source_url`, wo die Person sie mit ihrer eigenen Lizenzzustimmung holt. |
| `board_paths` | `install_dir`, `model_dir`, `lib_dir` auf dem Board. |
| `sdk` | Die Anforderungen des Formats für die Prüfung vor dem Build (wie in [4.2](#42-capabilities)). |
| `vendor_files` | Herstellerdateien, die nicht weitergegeben werden dürfen (`name`, `url`, `licence_url`): nur referenziert, nie kopiert; die Person holt sie unter ihrer eigenen Annahme der Lizenz, mit den optionalen Feldern `sha256`, `size`, `dest`, `executable`, `direct` und `licence_file` ([Abschnitt 3.9](#39-von-ditto-vorgeschlagene-werte-ein-formular-je-wert-herstellerdateien-unter-ihrer-lizenz)). |
| `quantize_on`, `gpu_memory` | Wo der Konverter auf dem bauenden Computer quantisiert: `cpu` (der Standard; im RAM, wie llama.cpp, RKNN und RKLLM) oder `gpu` (im Grafikspeicher, wie AWQ, GPTQ und EXL3), und bei `gpu`, ob das ganze Modell in den Grafikspeicher geht (`model`, der Standard) oder Schicht für Schicht kalibriert wird (`layer`). Bei `gpu` vergleicht die Prüfung vor einem Build den Grafikspeicher dieses Computers aus seiner Hardware-Probe: das ganze Modell mit 16 Bit, oder eine Schicht mit 16 Bit zweimal, die Statistiken ihrer Matrizen und die Aktivierungen der Kalibrierung (128 Beispiele mit 2048 Token), dazu 1 GB für die GPU selbst; ohne GPU mit eigenem Speicher passt es nicht. Der llama.cpp-Konverter quantisiert auf der CPU. |

Der Generator hält sie in `target.yml` unter `template_variables:` fest und schreibt sie als Daten in
`config_module.sh` (Wörter in einfachen Anführungszeichen zwischen `# >>> template variables` und
`# <<< template variables`); die Capabilities entstehen aus ihnen. Die Convert-Stufe prüft die Eingabe gegen die
angegebenen Eingabeformate, startet den angegebenen Konverter mit seinen Argumenten als ein Array (nie `eval`) und
prüft die Datei, die er geschrieben hat; die Target-Stufe quantisiert für ein solches Format nichts und packt das
Modell, die Bibliotheken, die weitergegeben werden dürfen (aus dem Image kopiert), `RUNTIME.txt` mit jeder Bibliothek
und woher die übrigen kommen, `MANIFEST.json` und `SHA256SUMS`. Die Rockchip-Helfer werden nur kopiert, wenn ein Format
sie nennt. Jeder Wert wird wie die übrigen Felder geprüft (die Shell-Sperrmuster, https-Adressen, schlichte Wörter und
Pfade ohne `..`), und die Ordnerprüfung lehnt einen Block in `config_module.sh` ab, der nicht dem entspricht, was
`target.yml` angibt: die Variablen ändern, nie den Block.

Angegeben werden sie mit `llm-cli module create --formats DATEI`, dem Feld `formats` von `create_target_module` oder
dem Feld **Ausgabeformate** auf der Flags-Seite des Assistenten (Ditto kann es über die GUI-Werkzeuge füllen, markiert,
mit Rückgängig). Ein Modul ohne Formate baut GGUF. Der Bearbeitungsschritt zeigt sie zuerst (über den Dateien;
`llm-cli module edit` öffnet sie zuerst, `--variables DATEI`): Ein geänderter Wert erzeugt die Dateien, die sie
enthalten, neu und zeigt sie als ihren Diff.

```yaml
- gguf
- id: vnpu
  label: "Vendor NPU"
  converter:
    command: /opt/vendor/vnpu/bin/vnpu-compile
    args: [--model, "{input}", --output, "{output}", --dtype, "{quant}"]
  input: [onnx]
  output_extension: vnpu
  quantizations: [int8, int16]
  default_quantization: int8
  runtime_libraries:
    - {name: libvnpurt.so, version: 2.1.0, image_path: /opt/vendor/vnpu/lib/libvnpurt.so,
       source_url: "https://vendor.example.com/vnpu/runtime"}
```

Die Werte oben sind ein Beispiel, kein getestetes Target: Ein Format belegt erst sein erster Build und ein Lauf auf dem
Board ([Abschnitt 3.7](#37-durch-einen-build-getestet-nach-einem-gescheiterten-repariert)).

**Dateien aus dem Image eines Herstellers oder der Community** (`source_images`, neben `formats` unter
`template_variables:`): Hat ein Image die SDK-Dateien schon, die dein Build-Image braucht, nenne das über seinen
Digest gepinnte Image und die Dateien, die genommen werden; llmcf baut sein eigenes Image aus seiner Basis mit nur
diesen Dateien.

```yaml
template_variables:
  schema_version: 1
  formats: [gguf]
  source_images:
    - image: "registry.example.com/vendor/sdk:2.3@sha256:<64 hex>"   # der Digest des Manifests oder des Index
      platform: linux/amd64          # optional; Vorgabe: die des Build-Rechners
      licence_url: "https://vendor.example.com/licence"
      files:
        - {path: /opt/sdk/lib/libvendorrt.so, sha256: "<64 hex>", dest: /opt/vendor/lib/libvendorrt.so}
        - {path: /opt/sdk/bin/compile, sha256: "<64 hex>", dest: /opt/vendor/bin/compile, executable: true,
           redistributable: false}
```

Das Image wird nie ausgeführt und nie in die Container-Engine gezogen: Sein Manifest wird über die HTTP-API der
Registry gelesen und gegen den gepinnten Digest geprüft, seine Schichten von oben nach unten, jede gegen ihren Digest
geprüft, mit beachteten Whiteouts, und das Lesen hört auf, sobald jede genannte Datei gefunden ist. Eine genannte
Datei muss eine reguläre Datei sein (nenne die Datei, auf die ein Link zeigt), und jede Kopie wird gegen ihr sha256
geprüft; der Rest des Images wird verworfen. Die Kopien bleiben in deinem Zustandsordner
(`build-preload/image-files/`), jeder Build legt sie in seinen Kontext unter `sources/image-files/ZIEL`, und das
Dockerfile der Vorlage kopiert diesen Ordner ins Image (`COPY sources/image-files/ /`). Offline sind Dateien, die
nicht in diesem Cache liegen, eine fehlende Quelle des Plans, und das [Preload des Builds](CLI_Usage_DE.md#build-preload)
bringt sie. `redistributable` ist standardmäßig nein: Eine solche Datei bleibt bei der Person (ihr Cache, ihr Image,
ihr eigenes Preload, mit `personal=yes` markiert), nie in einem Pack oder dem Repository; dein Pack trägt nur den
Verweis. Ändere den Block mit `llm-cli module edit --variables DATEI` (eine Datei mit `formats:` und
`source_images:`; eine nur mit Formaten behält die Quell-Images).

Ein Image, das sein Hersteller nur als Datei zum Herunterladen veröffentlicht (ein Archiv aus `docker save` oder ein
Archiv im OCI-Image-Layout, auch gzip-komprimiert), nicht in einer Registry, wird an Stelle von `image:` über den sha256
der Datei genannt; nie über einen Pfad:

```yaml
    - archive:
        sha256: "<64 Hex>"                 # die Datei genau so, wie der Hersteller sie veröffentlicht
        name: vendor-sdk-docker.tar.gz     # optional, nur angezeigt
        config: "sha256:<64 Hex>"          # optional: die Image-ID, nötig, wenn die Datei zwei Images für die Plattform hält
      platform: linux/amd64
      files:
        - {path: /opt/sdk/lib/libvendorrt.so, sha256: "<64 Hex>", dest: /opt/vendor/lib/libvendorrt.so}
```

Kein Build kann eine solche Datei holen, also gibt die Person sie an: `llm-cli build source-image take DATEI --target
TARGET`, **Build > Build-Container-Images... > Aus einer Image-Datei nehmen...** oder das Preload-Skript des Builds mit
`--image-file DATEI`. Der sha256 der Datei wird geprüft, bevor irgendetwas darin gelesen wird; dann wird das Image der
Plattform gelesen, jede Schicht gegen ihren Digest und die `diff_ids` der Konfiguration geprüft, genauso und mit
denselben Prüfungen wie ein Image aus einer Registry, nichts geladen oder ausgeführt, und nur die genannten Dateien
bleiben.

### 3.9 Von Ditto vorgeschlagene Werte, ein Formular je Wert, Herstellerdateien unter ihrer Lizenz

**Dittos Vorschlag.** Für ein Board mit eigenem Beschleuniger schreibt niemand ein Format von Hand: Ditto schlägt seine
Werte einzeln aus der Hardware-Probe und der in die Wissensbasis gecrawlten Dokumentation des Herstellers vor (Deep
Ingest, im Rahmen ihrer Lizenzen). Jeder Wert kommt mit Grund, Quelle (der Adresse der Seite, einem Schlüssel der
Probe oder der Vorlage selbst für ihre Board-Pfade und Kennung, Bezeichnung und Endung des Formats) und Sicherheit.
Das Framework prüft die Antwort: Ein Wert ohne eine solche Quelle bleibt leer und wird als Lücke genannt, denn ein Wert
wird gelesen, nie geraten; ein Wert für einen Pfad, den die Vorlage nicht hat, oder mit einem gefährlichen Befehl wird
abgelehnt; jeder Wert geht durch die Prüfungen aus 3.8. Es ist ein Entwurf: Du füllst die Lücken und berichtigst, was
falsch ist, und erst dein Finish erzeugt das Modul (als ungetestet und KI-erzeugt markiert). Die KI-Analyse des
Assistenten schlägt die Werte von sich aus vor, wenn die Probe einen Beschleuniger nennt, **Ditto: Werte vorschlagen**
auf der Flags-Seite fragt erneut, `llm-cli module generate-ai` gibt sie aus (und nimmt sie nur, wenn der Entwurf
vollständig ist und du Ja sagst; `--formats-out DATEI` behält sie), und `llm-cli module propose-values PROBE --out
DATEI` gibt sie für `module create --formats DATEI`. Eine Reparatur aus dem Log eines Moduls aus dieser Vorlage fragt
Ditto zuerst nach geänderten Werten ([Abschnitt 3.7](#37-durch-einen-build-getestet-nach-einem-gescheiterten-repariert)).

**Ein Formular je Wert.** Die Flags-Seite und der Bearbeitungsschritt zeigen die Formate als Formular, aus dem Schema
erzeugt: ein Reiter je Format, ein Feld je Variable (eine Zeile für ein Wort oder eine Liste von Wörtern, eine
Auswahl, Häkchen für die Eingaben, eine Tabelle für die Runtime-Bibliotheken und die Herstellerdateien), seine
Erklärung als Tooltip, die Pflichtfelder markiert, der Grund einer scheiternden Prüfung unter seinem Feld und Dittos
Vorschlag daneben. **YAML (erweitert)** zeigt dieselben Werte als Text. Am Terminal fragt `--ask-values` jeden Wert ab,
und `--set FORMAT.PFAD=WERT` setzt einen; `llm-cli module fields` listet die Pfade.

**Herstellerdateien und Toolchains.** Eine Datei, die die Lizenz des Herstellers nicht weitergeben lässt (das Wheel
eines SDK, ein Compiler, eine Runtime-Bibliothek), wird genannt, nie mitgeliefert:

```yaml
  vendor_files:
    - name: vendor_sdk-2.1.0-py3-none-linux_x86_64.whl
      url: "https://vendor.example.com/downloads"        # die Download-Seite (oder die Datei selbst mit direct: true)
      licence_url: "https://vendor.example.com/licence"
      sha256: "<64 hex>"                                   # wenn der Hersteller ihn veröffentlicht
      dest: /opt/vendor/vendor_sdk-2.1.0-py3-none-linux_x86_64.whl   # hier bekommt das Build-Image sie
      purpose: "der Compiler des Formats"
```

`licence_file: licences/NAME.txt` nennt den Lizenztext im Target-Ordner, wenn die Lizenz erlaubt, ihren Text
mitzuliefern; sonst wird er von `licence_url` gelesen, wenn die Person die Datei holt. `direct: true` (mit `sha256`
und `size`) kennzeichnet die Adresse als die Datei selbst auf einem öffentlichen Server, die das Framework dann nach
dem Ja der Person laden darf; `executable: true` macht die Kopie im Image ausführbar. Die Person holt jede Datei mit
**Herstellerdateien...** in **Build > Targets...** oder `llm-cli vendor fetch TARGET NAME`: Der ganze Lizenztext wird
gezeigt, ihr eigenes Ja nimmt ihn an (mit dem sha256 des Texts aufgezeichnet; nie das einer KI, nie ohne Terminal),
und die heruntergeladene Datei wird nach ihrem sha256 geprüft und in ihrem eigenen Herstellerspeicher aufbewahrt. Ein
Build kopiert jede Datei mit einem `dest` von dort in sein Image und hält an, mit dem Holen als nächstem Schritt,
solange eine fehlt. Ein Pack, ein Paket, ein Preload und ein Bundle tragen eine solche Datei nie.

### 3.10 Werte, die für diesen Computer privat sind, bleiben aus dem Modul

Ein Modul wird gemacht, um geteilt zu werden; was für einen Computer privat ist, darf also nicht in seinen Dateien
stehen. Wenn ein Modul gemacht wird (der Assistent, `llm-cli module create`, Ditto, ein KI-Client), werden die beiden
Shell-Felder, die Setup-Befehle und die Quantisierungslogik, nach Privatem durchsucht: ein Pfad auf einem Netzlaufwerk
oder einem externen Datenträger, ein Windows-Laufwerks- oder Freigabepfad, eine interne Domain, die Schlüsseldatei von
`ssh -i`, und ein Passwort, Token oder Schlüssel, das nur seine Stelle verrät (`--password X`, `password: X`,
`sshpass -p X`). Jeder wird durch `${LOCAL_<ART>_<n>}` ersetzt (ein Wert in einfachen Anführungszeichen wird als
`'"${LOCAL_NAME}"'` geschrieben, expandiert also weiter) und in deine eigene Datei `modules_env/<Targetordner>.env` in
deinem Zustandsordner geschrieben: ein `LOCAL_NAME=Wert` je Zeile, der Wert so genommen, wie er steht (keine
Anführungszeichen, keine Escapes, kein Zeilenumbruch), Modus 0600, nie in einem Modulordner, einem Paket oder dem
Repository. Der Assistent meldet die Variablen und was jede ist, nie einen Wert.

Ein Build kopiert die Datei in seinen eigenen temporären Ordner und hängt sie schreibgeschützt in den Stufen-Container
ein (`LOCAL_ENV_FILE`, `/build-cache/local/local.env`); der Stufen-Runner liest sie Zeile für Zeile, ohne `eval`, und
exportiert die Variablen an die Stufen. Nichts wird in den Text des Moduls gemischt und nichts in eine Image-Schicht
gebacken (das Modul wird ins Image kopiert, und seine Schichten werden zwischengespeichert und lassen sich
exportieren). Ein Name ohne Wert hält die Stufe an dieser Stelle an (die
Stufenmodule laufen mit `set -u`: „Variable nicht gesetzt“), ein Modul baut also nie mit einem stillen leeren Wert. Du kannst `${LOCAL_NAME}` selbst in einen Setup-Befehl
schreiben und den Wert mit `llm-cli module local set TARGET NAME` setzen (verdeckt abgefragt oder eine Zeile der
Standardeingabe; nie ein Argument), die Namen mit `module local list` ansehen (`--reveal` zeigt die Werte auf deinem
eigenen Terminal) und im Kasten „Private Werte dieses Moduls“ des Bearbeiten-Schritts ändern. Die KI-Werkzeuge des
Frameworks sehen nur die Namen. Die CPU- und CMake-Flags, die Paketliste und die Werte der Formate gehören nicht in
diese Ebene: Sie beschreiben die Hardware und das Target, bleiben also schlicht und öffentlich, und ein Pfad, den eine
CMake-Option braucht, geht über die Setup-Befehle.

### 3.11 Was SDK und Toolchain brauchen, als Liste

Die `target.yml` kann die Abhängigkeiten von SDK und Toolchain unter `template_variables.dependencies` auflisten:

```yaml
template_variables:
  dependencies:
    - name: libusb-1.0-0          # ein Debian-Paket, ein pip-Paket, eine Datei, ein Image oder ein Treiber, wie die Quelle es nennt
      version: 2:1.0.26-1         # gepinnt
      kind: system_package        # system_package | pip_package | vendor_file | base_image | board_driver
      origin: distribution        # distribution | package_index | vendor_page
      source: excerpt:12          # excerpt:N, probe:KEY oder template; keine: eine benannte Lücke
      check: [dpkg, -s, libusb-1.0-0]
```

Ein pip-Paket trägt den `sha256` seines Wheels; eine Herstellerdatei trägt `url` (die Download-Seite des Herstellers)
und `licence_url`, optional ihren `sha256` und ein `dest` im Build-Image, und ist nie weitergebbar. Ein `check` ist ein
Programm mit Argumenten, ohne Shell gestartet, Exit-Code 0 heißt „da“; das Programm ist eines von `dpkg`,
`dpkg-query`, `pkg-config`, `test`, `ls`, `stat`, `which`, `ldconfig`, `modinfo`, `lsmod`, `pip`, `pip3` (es schaut nur).

Was die Liste tut: Ein `system_package` wird ein gepinntes apt-Paket und ein `pip_package` ein per Hash geprüftes Wheel
(`pip install --no-deps --require-hashes`, jedes Paket eines Baums ist also ein eigener Eintrag) im Dockerfile des
Build-Images, der Build installiert es also und dein Computer nie; eine `vendor_file` geht durch den geführten Abruf von
Abschnitt 3.9 und zählt als da, sobald sie in deinem Herstellerspeicher liegt; ein `board_driver` wird nur aufgelistet
und der Vorabprüfung überlassen; ein `base_image` wird nur festgehalten (das Basis-Image des Moduls ist sein eigenes
Feld). Gib die Liste mit `llm-cli module create --dependencies DATEI` oder dem Feld des Assistenten, frage sie mit
`llm-cli module deps TARGET` (`--in-image IMAGE` fragt im Build-Image) oder dem Kasten „Abhängigkeiten dieses Moduls“
im Bearbeiten-Schritt, und lass Ditto Einträge mit `llm-cli module propose-dependencies PROBE_FILE` oder **Ditto:
Abhängigkeiten vorschlagen** vorschlagen: Ein Eintrag, dessen Quelle, Name, Version oder Wheel-Hash die genannte
Dokumentation oder der Wert der Probe nicht sagt, wird als Lücke benannt und nie ein Eintrag. Deep Ingest hält die Aussagen über Anforderungen einer gecrawlten Seite
(„requires“, „prerequisites“, ein Installationsbefehl eines Paketmanagers) neben dem Auszug fest, der sie sagt, und der
Vorschlag stellt sie an den Anfang jedes Auszugs; sie werden mit einfachen Regeln gefunden und vom Framework abgeleitet
(kein Paket kann sie setzen, ein Export trägt sie nie). Mojo Oracle listet auf, was die Liste eines Targets noch braucht: eine Herstellerdatei, die auf dein Ja wartet, eine
ungültige Liste und einen Eintrag, den niemand gelesen hat; er liest nur und startet kein Programm (ob ein Paket in
einem Build-Image ist, zeigt `module deps --in-image`). Mojo Oracle findet außerdem ein gelistetes Paket, das das Dockerfile deines Moduls nicht festgelegt nennt; Mojo Miracle
schreibt dann die fehlenden Schritte in das Dockerfile eines Moduls in deinem eigenen Targets-Ordner, erst nach deinem
eigenen Ja zum gezeigten Plan (die alte Datei wird vorher im Zustandsordner aufgehoben; auf deinem Computer wird nichts
installiert). **Noch nicht gebaut:** der Orange Pi 6 als erster Fall.

### 3.12 Ein eigenes Modul löschen

`llm-cli module delete TARGET` und **Build > Targets... > Modul löschen...** löschen ein Modul des eigenen
Targets-Ordners: zuerst die genaue Liste (sein Ordner mit seiner Größe und die Datei seiner privaten Werte mit deren
Anzahl, nie ein Name oder Wert), „Nein“ als Vorgabe, in den Papierkorb (`llm-cli trash restore` holt Ordner und Werte
zurück) oder endgültig, vorher im Audit festgehalten. Ein Target, das das Framework mitliefert, ein Modul aus einem
Paket (es geht durch das Deinstallieren des Pakets) und ein Modul, das ein laufender Build dieses Programms benutzt,
werden abgelehnt; kein KI-Werkzeug löscht ein Modul. Die Protokolle und Dateien von Builds und dein Herstellerspeicher
bleiben.

## 4. target.yml und der Capabilities-Block

### 4.1 metadata

```yaml
metadata:
  name: "My Board"
  description: "CPU-only GGUF builds for My Board"
  maintainer: "Dein Name"
  version: "1.0.0"
  architecture_family: "aarch64"
  vendor: "community"
  # id: optional; ohne sie ist der Ordnername die Target-ID (siehe Abschnitt 1)
```

### 4.2 capabilities

Der Block ist die einzige Quelle dafür, was das Target bauen kann. GUI, CLI, Build-Service, Ditto und der
MCP-Server leiten ihre Auswahl und ihre Prüfungen daraus ab.

```yaml
capabilities:
  schema_version: 1
  support_level: community
  default_board: my_board        # das Board, das die Stufe config ohne Angabe nutzt
  boards:
    my_board:
      label: "My Board (4x Cortex-A76)"
      cpu: "4x Cortex-A76"
      ram_max_gb: 8
      examples: ["My Board 8 GB"]
  formats:
    gguf:
      label: "GGUF (llama.cpp, CPU)"
      input: [hf]
      quantizations: [Q4_K_M, Q4_0, Q5_K_M, Q8_0, IQ2_XS]
      default_quantization: Q4_K_M
      imatrix: true
      needs_imatrix: [IQ2_XS]
      dataset: optional
      dataset_kind: text
      aliases: {INT8: Q8_0, Q4: Q4_K_M}
      notes: "Runs on the CPU."
```

Oberste Ebene:

| Feld | Bedeutung |
|---|---|
| `schema_version` | Immer `1`. |
| `support_level` | `official` (vom Projekt gepflegt und getestet), `community` (beigesteuert; funktioniert bei seinen Pflegern) oder `experimental` (unvollständig oder ungeprüft). Vorgabe: `official`. |
| `default_board` | Das Board, das der Build nutzt, wenn ein Auftrag keins nennt. Muss in `boards` stehen und zur Vorgabe in deinem `config_module.sh` passen. |
| `boards` | Mindestens ein Board: ID → `label` (Pflicht), `cpu`, `ram_max_gb` (größer als 0), `npu`, `gpu`, `examples`. |
| `formats` | Mindestens ein Ausgabeformat: ID → die Felder unten. |

Je Format:

| Feld | Bedeutung |
|---|---|
| `label` | Für Benutzer angezeigter Name (Pflicht). |
| `input` | Angenommene Modelleingaben: beliebige aus `hf` (Hugging-Face-Modell), `onnx`, `gguf`. Vorgabe: `[hf]`. Dittos Build-Empfehlungen nutzen das. |
| `quantizations` | Alle Typen, die dieses Format annimmt (mindestens einer). |
| `default_quantization` | Gilt, wenn ein Auftrag keinen nennt; muss in `quantizations` stehen. |
| `boards` | Boards, auf denen dieses Format läuft; fehlt das Feld, gelten alle Boards des Targets. |
| `board_quantizations` | Teilmengen von `quantizations` je Board, wo ein Chip weniger Typen kann. |
| `board_default_quantization` | Vorgabe je Board; muss auf diesem Board erlaubt sein. |
| `imatrix` | `true`, wenn das Format eine Importance-Matrix nutzen kann (GGUF). |
| `needs_imatrix` | Typen, die ohne Importance-Matrix abgelehnt werden. Verlangt `imatrix: true`. |
| `dataset` | Kalibrierdaten: `none`, `optional` oder `required`. |
| `dataset_kind` | `text` (eine Textdatei) oder `sample_list` (eine Liste von Beispieleingaben, wie RKNN sie nutzt). |
| `dataset_required_for` | Typen, die einen Datensatz brauchen, auch wenn `dataset` auf `optional` steht. |
| `sdk` | Was das Ergebnis auf dem Board braucht, für die Prüfung vor dem Build: `toolkit` und `version`, die Schlüssel der Probe `runtime_key` und `driver_key`, `driver_min` (darunter hält der Build an) und `driver_recommended` (eine Warnung). `also` nennt weitere Versionen des Toolkits, die das Image hat, eine je Hauptversion, mit `board_quantizations`, wo ihre Typen abweichen; die Person wählt dann die Reihe (`--toolkit`), und die Skripte bekommen ihre Version als `TOOLKIT_VERSION`. |
| `aliases` | Andere Schreibweisen, die deine Skripte annehmen, etwa `{INT8: Q8_0}`; ohne Beachtung der Groß- und Kleinschreibung verglichen. Jeder Alias muss auf einen aufgeführten Typ zeigen. |
| `notes` | Kurzer Hinweis für Benutzer und für Ditto. |

Das Schema lehnt widersprüchliche Blöcke mit einer Meldung ab, etwa eine Vorgabe, die nicht in der Liste steht, eine
Board-Vorgabe, die auf diesem Board nicht erlaubt ist, unbekannte Boards in `boards`, `board_quantizations` oder
`board_default_quantization`, `needs_imatrix` ohne `imatrix: true` oder einen Alias, der auf einen unbekannten Typ
zeigt. Der Rockchip-Block zeigt jedes Feld im Einsatz, auch `board_quantizations` für RKLLM und `sample_list` für
RKNN.

### 4.3 Wie ein Auftrag vereinheitlicht und geprüft wird

Bevor ein Build startet, werden die Werte vereinheitlicht und dann geprüft; der Build läuft genau mit den
vereinheitlichten Werten:

1. Format, Board und Quantisierung werden ohne Beachtung der Groß- und Kleinschreibung verglichen; eine
   Quantisierung darf auch einer der Aliasse sein.
2. Ein fehlendes Board wird zum einzigen Board des Formats, sonst zu `default_board`.
3. Eine fehlende Quantisierung wird zur Vorgabe des Boards, dann zur Vorgabe des Formats (oder zum ersten auf dem
   Board erlaubten Typ).
4. Probleme kommen als Sätze zurück, die die erlaubten Werte nennen.

Mit dem Rockchip-Block:

| Auftrag | Ergebnis |
|---|---|
| `-f gguf -b RK3566` | Board `rk3566`, Quantisierung `Q4_0` (Vorgabe des Boards) |
| `-f rkllm -q int4` | Board `rk3588` (Standard-Board), Quantisierung `w4a16` (Alias), RKLLM-Toolkit 2.0.0 |
| `-f rkllm -q int4 --toolkit 1.x` | abgelehnt: „Quantization 'w4a16' is not supported for rkllm on rk3588 with the toolkit 1.x (allowed: w8a8, w8a8_g128, w8a8_g256, w8a8_g512); the toolkit 2.x has it.“ |
| `-f gguf -b rk3566 -q IQ2_XS` ohne IMatrix | abgelehnt: „IQ2_XS needs an importance matrix: enable IMatrix.“ |

**Die Formate folgen der Probe des Boards.** Nach den Capabilities prüft ein Urteil (`format_refusal` in
`orchestrator/Core/build_formats.py`) das Format gegen die Hardware-Probe des Boards (die, die der Auftrag nennt, sonst
die neueste gespeicherte Probe eines Boards seines SoC) und den Build-Rechner; der Build-Dienst lehnt mit diesem Satz
ab, und der Builder-Tab bietet nur die übrigen Formate an (`probe_formats`):

- Ein NPU-Format (RKLLM, RKNN) nur, wenn die Probe die Rockchip-NPU zeigt (`SUPPORTS_RKNN=ON`); ohne sie GGUF, das auf
  der CPU des Boards läuft.
- RKLLM nur für RK3588, RK3576, RK3562 und RV1126B (RKLLM-Toolkit 1.3.1 und 2.0.0); ein RK3566 oder RK3568 wird mit dem Grund
  abgelehnt.
- RKLLM nur auf einem x86_64-Build-Rechner (RKLLM-Toolkit liefert nur Wheels für Linux x86_64); auf einem
  ARM-Build-Rechner wird es mit dem Grund abgelehnt und GGUF angeboten. GGUF und RKNN (rknn-toolkit2 2.3.2 hat
  aarch64-Wheels) wandeln dort nativ um.

### 4.4 Weitere Blöcke

Die Build-Pipeline liest `metadata`, `capabilities` und, für die Auswahl eines Builds, `optimization_profiles`. Ein optionaler Block `hardware:` (`cpu.architecture`,
`gpu.vendor`, `gpu.vendor_id`, `npu.vendor`, `npu.vendor_id`) wird an zwei Stellen genutzt: um beim Einlesen einer
Probe-Datei im Build-Reiter ein passendes Target vorzuschlagen, und für Geräteoptionen in den Startbefehlen eines
Deployment-Pakets mit Docker-Images. Der Block `runtime:` erzeugter Module
([Abschnitt 3.4](#34-was-der-generator-schreibt-und-was-du-ergänzt)) zeichnet den Plan des Rezepts auf und wird gegen
sein Schema geprüft, aber kein Build liest ihn. Die übrigen Blöcke in der Rockchip-`target.yml` (`supported_boards`,
`docker`, `modules`, `requirements` usw.) sind beschreibend: `modules` führt die vier Stufenmodule
und die Format-Helfer auf, und `docker.build_args` wiederholt nur den Pin für Builds außerhalb des Frameworks.

**`optimization_profiles`** (Schema `OptimizationProfile` in `orchestrator/schemas/targets.py`, gelesen von
`orchestrator/Core/board_profiles.py`): ein Eintrag je Board-ID des capabilities-Blocks.

| Feld | Seite | Bedeutung |
|---|---|---|
| `arch` | Quelle | `arm64` oder `x86_64` |
| `cpu` | Quelle | die Kerne, wie GCCs `-mcpu` sie nennt (`cortex-a76.cortex-a55` bei big.LITTLE), für Lesende |
| `cpu_features` | Quelle | was die Probe des Boards als `SUPPORTS_<NAME>` meldet: `neon`, `dotprod`, `fp16`, `i8mm`, `sve` (ARM) oder die x86-Namen (`avx2`, `fma`, ...) |
| `cmake_options` | Quelle | die CMake-Optionen von llama.cpp, die das Build-Rezept für einen Cross-Build dieses SoC plant, z. B. `GGML_NATIVE: "OFF"`, `GGML_CPU_ARM_ARCH: "armv8.2-a+dotprod+fp16"` |
| `cpu_flags` | Quelle | die Compiler-Flags dieses Plans, z. B. `-march=armv8.2-a+dotprod+fp16` |
| `memory_profile` | Ziel | `low_memory` (1-4 GB, Modelle bis etwa 1,5B mit 4 Bit), `medium_memory` (4-8 GB, bis etwa 4B), `high_memory` (ab 8 GB, bis etwa 8B) |
| `optimization` | Ziel | die Optimierungsstufe, mit der ein Build beginnt, wenn keine angegeben ist (`fast`, `balanced`, `size`, `speed`, `aggressive`) |
| `recommended_quantization` | Ziel | die Quantisierungen, die Builder, `llm-cli build start` und KI-Clients zuerst anbieten; jede muss eine sein, die ein Format des Boards annimmt |
| `note` | - | optionaler Text für Lesende |

Das Build-Rezept (`orchestrator/runtime/build/recipe.py`) bleibt die eine Stelle, die die Optionen von llama.cpp und
die Compiler-Flags festlegt: Die Quellseite muss genau das sein, was es für eine Probe mit diesen CPU-Features plant.
`llm-cli targets validate` plant diesen Build und nennt jeden abweichenden Wert; es lehnt außerdem `-mfpu` und
`-mfloat-abi` auf arm64 ab (AArch32-Optionen), `GGML_NATIVE` anders als OFF (ein Build für ein Board ist ein
Cross-Build), ein `native`-Flag und jede Option, die etwas herunterlädt. Der Modulgenerator schreibt je Board ein
Profil aus der Probe des Boards (ohne Probe: generisches ARMv8-A mit NEON oder x86-64).

**`performance_benchmarks`** (Schema `BenchmarkEntry`): eine Liste von Zeilen mit `model`, `board`, `quantization`,
den Werten `gen_ts` und `prompt_ts` (Tokens pro Sekunde beim Erzeugen und für den Prompt, llama-bench `-n 128` und
`-p 512`), `first_token_ms`, `memory_usage_mb`, `cpu_usage_percent` und einer `source`: `kind: measured` (mit
`board_label` und `date`: von llmcf auf diesem Board gemessen), `kind: published` (mit `url` und `date`) oder
`kind: unmeasured` (eine Schätzung; als „ungemessen“ gezeigt, nie als Messung). Ein Board-Test füllt `gen_ts` und
`prompt_ts` (`device_tests.json` des Builds). `llm-cli targets boards`, Build > Targets... > Boards..., die
Board-Zeile des Builders und die MCP-Tools `list_targets` und `get_target_capabilities` zeigen die Zeilen mit dieser
Kennzeichnung.
Eine `published`-Quelle ist eine einfache https-Adresse (ohne Benutzernamen oder Passwort darin).

Eine `target.yml` einer früheren Version (ein Community-Pack, ein Target eines früheren Modul-Assistenten) besteht
`llm-cli targets validate` weiter: Ein Profil im alten Format (eine Zeile `cmake_flags` statt `arch` und
`cmake_options`) und Benchmarks als Zuordnung nach Modell und Board werden nie gelesen, keiner ihrer Werte wird
verwendet oder gezeigt. Schreib sie im Format oben neu, damit die Boards ein Profil bekommen.

`docker.image_name`, `docker.registry` und `docker.tags` sind **nur lokale Image-Namen**. Kein Framework-Image wird
veröffentlicht oder geladen: Die Build-Engine baut das Image jedes Targets auf deinem Computer und versieht es lokal
mit dem Tag `llm-framework/<Target>:<Build-ID>`, und nichts liest `registry` oder `tags` (die Werte `ghcr.io` und
`latest`/`v1.0.0` in der Rockchip-Datei und der Vorlage sind Überbleibsel, die nur einen Namen beschreiben). Lade
Target-Images nicht aus dem Framework heraus in eine Registry hoch, und verlasse dich für nichts auf diese Schlüssel.

## 5. Das Dockerfile

Der Build-Kontext, den die Engine zusammenstellt, sieht so aus; das Dockerfile kopiert also von diesen Pfaden:

```text
<Kontext>/
├── Dockerfile           dein Dockerfile (oder Dockerfile.gpu)
├── modules/             deine modules/
├── scripts/             deine scripts/ (leer, wenn du keine hast)
└── docker/entrypoint.sh das gemeinsame entrypoint.sh
```

Build-Argumente, die die Engine übergibt:

| Argument | Wert |
|---|---|
| `LLAMA_CPP_TAG`, `LLAMA_CPP_COMMIT` | der llama.cpp-Pin in `configs/llama_runtime.yml` (`b11429`, `d81235049384534c167caea52b85a694f6103d14`). Die Einstellung `llama_cpp_version` kann sie nicht verschieben: Ein anderer Wert ergibt nur eine Warnung im Build-Log |
| `LLAMA_CMAKE_ARGS` | nur wenn das Dockerfile `ARG LLAMA_CMAKE_ARGS` deklariert: der Plan des Build-Rezepts für die Konvertierungswerkzeuge auf diesem Rechner, als `-DNAME=WERT`-Wörter ([Abschnitt 5.1](#51-llamacpp-im-image-rezepte-keine-binärdateien)) |
| `BUILD_JOBS` | die Einstellung `build_jobs`, nur wenn sie größer als 0 ist; das Self-Healing senkt sie auf 1, wenn einem Compiler der Speicher ausging |

Die drei llama.cpp-Argumente kommen nur aus dem Pin und dem Rezept: Build-Argumente, die ein Build-Auftrag
mitbringt, können sie nicht ersetzen. Die IDs des Host-Benutzers sind keine Build-Argumente (seit 3.3.0): Das Image
behält den Standard-Build-Benutzer des Dockerfiles, und die Stufen-Container laufen als Benutzer des Hosts (das
`--user` der Sandbox oder die Zuordnung `PUID`/`PGID` des Entrypoints), so funktioniert ein exportiertes Image auf
einem anderen Computer.

Was das Image bieten muss (siehe `targets/Rockchip/dockerfile`):

- Die Stufenmodule in `/app/modules`, ausführbar (`COPY modules/ ./modules/` und `chmod +x`). Das Image braucht
  keinen Stage-Runner: Das Framework hängt seine Laufzeit-Schicht (Runner, Helfer des Stufen-Kontos, eine statische
  busybox und setpriv) schreibgeschützt unter `/llmcf` ein und startet jeden Stufen-Container damit.
- Den gemeinsamen Entrypoint als `ENTRYPOINT ["/entrypoint.sh"]` und einen Benutzer `llmbuilder`; startet ein
  Container als root (alter Modus ohne Sandbox), bildet der Entrypoint ihn auf den Host-Benutzer ab und wechselt zu
  `llmbuilder`.
- `ENV BUILD_CACHE_DIR=/build-cache` und jedes Werkzeug, das die Umwandlung braucht. Alles muss beim Bau des Images
  installiert werden, denn die Stufen haben kein Netzwerk.
- **Festgelegte Versionen:** ein per Digest festgelegtes Basis-Image (offizielle Basis-Images wie
  `debian:bookworm-slim` dürfen einen Tag nutzen, siehe [Abschnitt 9.1](#91-was-die-prüfungen-verlangen)), Git-Tags
  oder Commits, exakte pip-Versionen und SHA256-Prüfungen für heruntergeladene Dateien (wie `RKLLM_WHEEL_SHA256` für
  das RKLLM-Wheel).
- **Ein venv je Werkzeugkette**, wenn sich ihre Abhängigkeiten widersprechen (Rockchip: `/opt/venv`,
  `/opt/venv-rkllm`, `/opt/venv-rknn`). Eine zweite Version eines Toolkits mit denselben Abhängigkeiten braucht kein
  venv: Ihr Paket allein kommt in einen Ordner, der im Python-Pfad zuerst steht (Rockchip: `/opt/rkllm-toolkits/1.3.1`).
- **Bauwerkzeuge in einer Builder-Stufe.** Das Image von Rockchip ist ein Multi-Stage-Build: Die Stufe `builder` holt
  und baut die Werkzeuge von llama.cpp und installiert die venvs mit jeder Festlegung; die letzte Stufe kopiert die
  venvs und den Quellbaum mit `build/bin` an dieselben Pfade und installiert nur, was die Build-Stufen ausführen
  (cmake, make, die Compiler, git, gosu und die Bibliotheken der Toolkits), nicht `build-essential`, `python3-dev`
  oder `curl`. Auf einem arm64-Build-Rechner fehlt das RKLLM-venv (seine Wheels gibt es nur für x86_64):
  `/opt/venv-rkllm/NOT_INSTALLED` enthält den Grund, den `rkllm_module.sh` und der Test des Entrypoints melden.
- Keine Binärdateien im Repository: Wheels und Bibliotheken im Dockerfile herunterladen und ihre Hashes prüfen.

### 5.1 llama.cpp im Image: Rezepte, keine Binärdateien

Das Framework teilt Rezepte, nie fertig gebaute Images oder Programme. Ein Target baut llama.cpp aus dem Quelltext mit
den gemeinsamen Schritten aus `targets/Rockchip/dockerfile`, die die Vorlage unverändert übernimmt:

1. **Per Commit holen.** `LLAMA_CPP_COMMIT` (40 Hex-Zeichen) und `LLAMA_CPP_TAG` (`b` und eine Zahl) werden geprüft,
   der Commit wird mit `git fetch --depth 1 origin <Commit>` geholt (der Tag nur, wo ein Server das ablehnt), und der
   Build bricht ab, wenn `git rev-parse HEAD` nicht genau diesen Commit zurückgibt. Ein verschobener Tag stoppt den
   Build also. `.git` wird danach entfernt; `.llama_cpp_tag` und `.llama_cpp_commit` halten den Pin im Image fest.
2. **Mit dem Plan konfigurieren.** Jedes Wort von `LLAMA_CMAKE_ARGS` muss wie `-DNAME=WERT` aussehen (nur Buchstaben,
   Ziffern und `. _ : + / $ ; -`), `GGML_NATIVE` muss gesetzt sein, und Optionen, die bei jedem Setzen etwas
   herunterladen (`LLAMA_BUILD_BORINGSSL`, `GGML_CUDA_CCCL_VERSION` und die übrigen des Rezepts), werden abgelehnt.
   Nach diesen Wörtern setzt die Befehlszeile, was jeder Build hat: Tests, Beispiele, die App, den Server, die
   Web-Oberfläche, llguidance, KleidiAI und den OpenMP-Download aus, `LLAMA_OPENSSL=OFF`, `LLAMA_SUBPROCESS=OFF`,
   `FETCHCONTENT_FULLY_DISCONNECTED=ON` sowie Build-Nummer und Commit für `--version`. CMake nimmt den letzten Wert,
   diese gewinnen also immer. Ein Konfigurationsprotokoll, das einen Download meldet, stoppt den Build.
3. **Bauen und prüfen.** `llama-quantize`, `llama-imatrix`, `llama-perplexity`, `llama-completion` und `llama-bench`
   werden gebaut, und `llama-bench --version` muss den festgelegten Build und Commit melden.

**Abgestimmt auf den Build-Rechner.** Das Image läuft auf dem Rechner, der es baut, deshalb übergibt die Engine den
Plan des Rezepts für den Zweck `host-tools` aus einer Probe dieses Rechners, unmittelbar vor dem Image-Build erstellt
(oder, wenn das scheitert, aus dem Profil, das `llm-cli scan` gespeichert hat): die CPU-Merkmale ausgeschrieben (etwa
`-DGGML_AVX512=ON` nur, wo die CPU-Flags der Probe den ganzen Satz nennen, für den `GGML_AVX512` kompiliert:
AVX-512 F, BW, VL, DQ und CD; eine CPU nur mit AVX-512 F, etwa ein Xeon Phi, bekommt den AVX2-Plan), oder alle CPU-Varianten, von denen zur Laufzeit die beste gewählt
wird, wenn die Probe nicht jedes Merkmal erkennen konnte. Ohne Probe, oder wenn der Docker-Daemon auf einem anderen
Rechner läuft, entfällt das Argument und die Vorgabe des Dockerfiles gilt: die feste x86-64-Basis, die diese Werkzeuge
immer hatten (AVX2, FMA, F16C, kein AVX-512), statisch gelinkt, ausgeschrieben. Das Build-Log sagt, was gilt, und
`build_info.json` hält es unter `llama_cpp_tools` fest (Tag, Commit, Abstimmung, ID und Wörter des Plans). CPU- und
CMake-Flags aus dem Modul-Assistenten oder von einer KI erreichen diesen Build nie.

**Was die Prüfungen ablehnen** ([Abschnitt 9.1](#91-was-die-prüfungen-verlangen)): ein Image, das nach llama.cpp oder
`llama-server` benannt ist (auch per Digest festgelegt), oder eines der früheren Laufzeit-Images des Frameworks,
llama.cpp-Programme, die aus einem anderen Image kopiert werden, Downloads von llama.cpp-Release-Archiven oder
-Programmen, Paketquellen mit vorgebauten `llama-cpp-python`-Wheels und llama.cpp-Pakete einer Distribution
(`apt-get install llama.cpp` und Ähnliches).

### 5.2 CUDA in der GPU-Vorlage

`targets/_template/Dockerfile.gpu` baut in beiden Stufen auf `ubuntu:26.04`, per Digest festgelegt, und nimmt CUDA
13.4.2 aus den Redist-Archiven von NVIDIA: `redistrib_13.4.2.json` ist über seine sha256 festgelegt (die Werte von
`cuda.toolkits` in `configs/llama_runtime.yml`), und jede Komponente (`cuda_nvcc`, `cuda_crt`, `libnvvm`,
`cuda_cudart`, `cccl`, `libcublas`) wird gegen die sha256 aus dem Manifest geprüft, bevor sie nach `/usr/local/cuda` entpackt wird. Die
Laufzeitstufe bekommt die CUDA-Laufzeitbibliotheken (cudart, cuBLAS). Die Komponenten stehen unter der Lizenz des
CUDA Toolkit von NVIDIA (LICENSE in jedem Archiv); der Bau des Images lädt sie für deinen eigenen Gebrauch herunter.
Die llama.cpp-Konvertierungswerkzeuge bleiben CPU-Builds; GPU-Werkzeuge sind ein späterer Schritt des Rezepts.

Das vorgebaute Entwicklungs-Image von NVIDIA ist ein ausdrücklicher Opt-in: Wähle
`nvidia/cuda:13.4.2-devel-ubuntu24.04@sha256:7005688f5eaa5a9aaa9e555f546107c4454446a543347fd48b0bdb63ea027ad2` (oder
ein anderes per Digest festgelegtes `nvidia/cuda:<X.Y.Z>-devel-ubuntu<YY.MM>`-Image auf einer Ubuntu-Version, deren
Basis der Laufzeit-Katalog festlegt; eine Ablehnung nennt diese Versionen) selbst als Basis-Image im Assistenten oder bei
`module create`. Dittos Vorschläge enthalten nie ein `nvidia/cuda`-Image: Ein Vorschlag mit einem solchen geht einmal
an Ditto zurück und wird sonst abgelehnt, weil eine Probe-Datei den Vorschlag lenken könnte. Der Generator nutzt das
Image dann für die Builder-Stufe und setzt `CUDA_SOURCE=prebuilt-image`, das das Image als Label
`org.llm-framework.cuda-source` trägt; das Toolkit wird dann nicht aus dem festgelegten Manifest bereitgestellt, und
das Log des Generators und das Log des Image-Builds sagen „not self-built“. Das Label `CUDA_VERSION` trägt die
CUDA-Version aus dem Tag des Images, und die Laufzeitstufe geht auf dieselbe Ubuntu-Version wie das Image (per Digest
aus dem Laufzeit-Katalog festgelegt: heute 22.04, 24.04 und 26.04), weil die Python-Umgebung von einer Stufe in die
andere kopiert wird. Eine neue CUDA- oder Ubuntu-Version braucht keine Änderung am Generator, nur ihre Basis in
`build_bases` von `configs/llama_runtime.yml`.

Die Vorlage folgt dem Katalog: Beide Stufen stehen auf seiner neuesten Ubuntu-Basis, und `CUDA_VERSION`,
`CUDA_REDIST_MANIFEST_SHA256` und `CUDA_COMPONENTS` sind die seines neuesten Toolkits, das nvcc mit dem gcc dieser Basis
nutzen kann. Bekommt der Katalog eine neuere Basis oder ein neueres Toolkit, scheitert `tests/test_build_recipe.py`, bis
die Vorlage nachzieht; `python scripts/llama_cpp_pin.py check --local` listet jede dieser Stellen neben der
llama.cpp-Festlegung.

Eine GPU unter Compute Capability 7.5 (eine GTX-10er-Serie, Pascal, Volta) bedient CUDA 13 nicht: Setze `CUDA_VERSION`,
`CUDA_REDIST_MANIFEST_SHA256` und `CUDA_COMPONENTS` eines älteren Toolkits aus `cuda.toolkits` in der `target.yml` des
Moduls unter `docker.build_args`; die Vorab-Prüfung liest die CUDA-Version von dort.

### 5.3 Basis-Images und Hersteller-Software KI-erstellter Module

Ein Modul, das eine KI vorschlägt (Ditto bei `module generate-ai` und im Assistenten oder ein MCP-Client über
`create_target_module`), darf von **jedem Basis-Image** ausgehen, weil manche Hersteller ihre Toolchain nur als
Container-Image ausliefern (zum Beispiel die Jetson/L4T-Images von NVIDIA auf `nvcr.io`). Die Regeln:

- **Per Digest festgelegt.** Ein Tag wird beim Nachfragen in den Digest aufgelöst, auf den es gerade zeigt (anonym
  über die öffentliche Schnittstelle der Registry; im Offline-Modus abgelehnt; eine Registry, die eine Anmeldung
  verlangt, wird nicht genutzt, gib das Image dann als `image@sha256:...` an), und die Builder-Stufe des Dockerfiles
  beginnt mit genau diesem Digest; der Generator prüft, dass die Builder-Stufe mit dem Basis-Image des Moduls
  beginnt, auch bei der GPU-Vorlage. Registries mit Port (`registry.example:5000/img@sha256:...`) sind erlaubt.
- **Klar gezeigt.** Ein Docker Official Image (`debian`, `ubuntu`, `python`, ohne Namensraum) bekommt die normale
  Frage. Jedes andere Image wird gezeigt als „other registry: <Registry>; prebuilt image made by its publisher, not
  checked by the framework“, mit „the image build runs with network access on this computer, outside the build
  sandbox“, den Plattformen in seinem Manifest und ob eine zu diesem Rechner passt (ein reines arm64-Image auf einem
  x86_64-Rechner wird gezeigt, nicht abgelehnt). Ein solches Image braucht `base_image_reason`; besser ist ein
  offizielles Image mit den Paketquellen des Herstellers.
- **Hersteller-Software**, die die Dockerfile-Vorlage des Frameworks beim Image-Build einfügt (die Shell-Felder der
  KI dürfen weiterhin nichts herunterladen):
  - `package_sources`: eine https-Paketquelle für apt (`url`, `suite`, `components`) mit ihrem öffentlichen
    Signaturschlüssel (`signed_by_url`) und dem vollen Fingerabdruck des Schlüssels (`signed_by_fingerprint`). Der
    Image-Build holt den Schlüssel, bricht ab, wenn sein Fingerabdruck abweicht, und trägt die Quelle mit
    `signed-by` ein; `packages` kann dann ihre Pakete nennen.
  - `pip_packages`: Python-Pakete, genau festgelegt als `name==version`, von PyPI oder aus einem https-Index
    (`pip_index_url`), installiert in die Python-Umgebung des Images.
  - `pinned_downloads`: Dateien mit https-Adresse, Dateiname (`name`), genauer Größe (`size_bytes`) und `sha256`; der
    Image-Build prüft Größe und Prüfsumme, bevor die Datei ihren Namen in `/opt/vendor` bekommt (wird in die
    Laufzeitstufe kopiert), wo `setup_commands` sie entpacken kann.
  Die Sicherheitsprüfungen sind hart (https, genaue Versionen, Größe und sha256, Fingerabdrücke aus 40 Hex-Zeichen,
  nie ein vorgebautes llama.cpp-Paket, ein Wheel-Index oder eine Binärdatei). Die Anzahlen sind weiche Grenzen
  (3 Quellen, 30 pip-Pakete, 5 Downloads): Darüber zu gehen ist eine Warnung in der Frage, über die die Zustimmung
  der Person hinweggeht, nie eine Ablehnung.
- **Ungetestet wird gesagt.** Die neue `target.yml` bekommt `metadata.provenance: ai-generated`,
  `metadata.untested: true`, die `assumptions` und den `base_image_reason` der KI und die Support-Stufe `community`;
  Builds davon warnen. KI-erstellte Module bekommen nie eine dauerhafte Freigabe: Jedes bestätigt die Person.

### 5.4 Quellen im eigenen Netz für Offline-Builds

Ein Offline-Build des Build-Container-Images (Offline-Modus: kein Internet, vielleicht ein lokales Netz) übergibt diese
Build-Argumente nur, wenn die Person die Quelle eingestellt hat und die Lokalitätsregel sie als lokal beurteilt hat;
online wird keines übergeben, also baut ein Dockerfile, das sie annimmt, wie bisher:

| Argument | Was das Dockerfile damit macht |
|---|---|
| `APT_MIRROR`, `APT_PROXY` | In jeder Stufe deklariert (`ARG`, ohne Vorgabe), die apt ausführt: Die Quellen werden auf den Spiegel umgeschrieben (`sed` über `/etc/apt/sources.list*`), der Proxy kommt nach `/etc/apt/apt.conf.d/01llmcf-proxy`, vor dem ersten `apt-get update`. |
| `PIP_INDEX_URL`, `PIP_TRUSTED_HOST` | In jeder Stufe deklariert, die pip ausführt; pip liest beide aus der Umgebung. Mit einem Index fallen die eigenen `--extra-index-url`-Zeilen der Requirements weg. |
| `LLAMA_CPP_SOURCE` | `ARG LLAMA_CPP_SOURCE=git` und `COPY sources/ /tmp/llmcf-sources/` vor dem Abruf von llama.cpp; mit `context` kopiert der Abrufschritt `/tmp/llmcf-sources/llama.cpp` (mit seinem `.git`) und prüft seinen Commit und dass nichts geändert ist, wie bei einem Abruf. Das Framework legt `sources/` in jedem Build-Kontext an. |
| `PIP_FIND_LINKS`, `PIP_NO_INDEX` | Erklärt (`ARG`, ohne Vorgabe) in jeder Stufe, die pip ausführt, nach `COPY sources/ /tmp/llmcf-sources/`: Das [Preload des Builds](CLI_Usage_DE.md#build-preload) brachte die Python-Pakete des Images, nach `sources/wheels` gelegt, und pip installiert nur aus ihnen. Ein Zweig, der ein Wheel aus dem Index lädt (`if [ -n "${PIP_INDEX_URL:-}" ]`), nimmt `${PIP_INDEX_URL:-}${PIP_FIND_LINKS:-}`. |

Jede andere Adresse, von der das Dockerfile holt (eine URL jedes Schemas, etwa `https://`, `git://` oder `ssh://`,
oder das scp-artige `user@host:pfad`, in einer `RUN`- oder `ADD`-Zeile oder ein `ARG`-Vorgabewert), wird nach ihrem
Host beurteilt; ein Offline-Build hält an, wenn sie nicht im eigenen Netz liegt. Pakete kommen nur über apt und pip:
Ein Dockerfile, das einen anderen Paketmanager ausführt (`apk`, `dnf`, `yum`, `zypper`, `pacman`, `conda`, `npm`,
`cargo`, `go install` und ähnliche), lässt sich nicht offline bauen; sein Image wird einmal online gebaut oder
importiert. Ein `ARG`, dessen
Name auf `_PIP_URL` endet, ist ein pip-Ort, den der pip-Index ersetzt (Rockchips `TORCH_PIP_URL` und
`RKLLM_PIP_URL`): Nutze ihn als `${PIP_INDEX_URL:-${TORCH_PIP_URL}}` oder lade ein Wheel mit festgelegter sha256 aus
dem Index und prüfe dieselbe sha256. Diese Argumente sind keine Eingaben des Images, also wird ein online gebautes
Image offline gefunden. Die mitgelieferten Dockerfiles und die Vorlagen tun all das.

**Das Preload des Builds** ([CLI](CLI_Usage_DE.md#build-preload)) trägt die Python-Pakete eines Targets nur, wenn
`target.yml` erklärt, was das pip seines Images installiert; halte es im Gleichschritt mit den pip-Zeilen des
Dockerfiles (der Modul-Generator schreibt es für ein erzeugtes Modul: die Anforderungen des Konverters von llama.cpp,
die Pakete der Vorlage und deine `pip_packages`):

```yaml
build_preload:
  python: "3.11"            # das Python des Images (Debian bookworm); gpu_python für Dockerfile.gpu
  glibc: "2.36"             # die glibc des Images: die neuesten manylinux-Wheels, die pip nehmen darf
  pip:
    - llama_cpp_requirements: ["requirements/requirements-convert_hf_to_gguf.txt"]   # beim gepinnten Commit
    - requirements: ["torch==2.4.0"]
      index_url: "https://download.pytorch.org/whl/cpu"
    - requirements: ["vendor-sdk==1.2.3"]
      platforms: ["linux/amd64"]   # nur für diesen Build-Rechner (Wheels nur für x86_64)
  tools: ["pip", "setuptools", "wheel", "poetry-core"]   # worauf das pip des Images aktualisiert oder womit es baut
```

Jede Gruppe wird mit `pip download --only-binary=:all:` samt ihren Abhängigkeiten für das Python des Images und die
Plattform des Build-Rechners geholt; ein Paket, das nur als Quellarchiv veröffentlicht ist, lässt sich nicht tragen.
Ein gepinnter Download in der Form des Generators (eine https-Adresse, Größe und sha256) wird als Datei getragen und
nach `sources/files/NAME` gelegt, was das erzeugte Dockerfile nimmt, bevor es lädt. apt-Pakete werden nie getragen:
Nutze einen apt-Spiegel im eigenen Netz.

## 6. Die Stufen des Builds

Ein Build besteht aus vier Stufenmodulen in `modules/` und den Modulen, die `target.yml` in ihren `stages:`-Plätzen
nennt. Der **Stage-Runner** gehört dem Framework, nicht deinem Target: Die Laufzeit-Schicht
(`orchestrator/runtime_layer/`, schreibgeschützt unter `/llmcf` in jedem Stufen-Container eingehängt, in der Sandbox
aus [Abschnitt 7](#7-regeln-der-sandbox)) führt die Stufen in dieser Reihenfolge aus und tut sonst nichts
(Entscheidung U9 des Maintainers). Sie läuft auf der eigenen statischen busybox der Schicht und braucht also keine
Shell und kein Werkzeug deines Images. Ein `modules/build.sh` oder `modules/stage_user.sh`, das ein Target oder Paket
mitbringt, wird mit einem klaren Hinweis übergangen: Deine Arbeit sind die Stufenmodule, `target.yml` und das
Dockerfile. Der Kopf jedes
Moduls sagt, in welchem Image es läuft, für welches System sein Ergebnis ist und was seine Stufe tut; halte diese
Köpfe wahr, wenn du eine Stufe änderst.

| Stufe | Modul | Was sie tut (Rockchip) |
|---|---|---|
| 1. source | `source_module.sh` | Nennt die Quellen der Werkzeuge, aus denen das Image gebaut wurde (Tag und Commit von llama.cpp, die das Dockerfile geprüft hat, die SDK-venvs); in der Vorlage führt sie außerdem einmal die Einrichtungsbefehle der Moduldefinition aus. Nichts wird heruntergeladen. |
| 2. config | `config_module.sh` | Liest den Auftrag aus der Umgebung, vereinheitlicht die Namen von Format, Board und Typ, lehnt ab, was das Target nicht bauen kann, und schreibt den Build-Plan `build_config.sh` in den Stufenordner. Mit einem Hardware-Profil plant sie außerdem das Board (Toolchain und Flags) und prüft diesen Plan, bevor sie ihn behält ([Abschnitt 10](#10-was-die-stufenmodule-aus-version-1x-behalten-haben)). |
| 3. convert | `convert_module.sh` | Wandelt das Modell um: GGUF-Typen, die der Konverter selbst schreibt, landen direkt im Ausgabeordner; jeder andere Typ wird zu einer F16-Zwischendatei im Arbeitsordner für die Stufe target. RKLLM und RKNN führen ihre Format-Helfer `rkllm_module.sh` und `rknn_module.sh` aus. Im Auftrag `imatrix` berechnet sie die Importance-Matrix. Um jede Umwandlung herum erkennt sie das Format der Eingabe, prüft die Eingabe und was der Konverter geschrieben hat, führt einen kurzen Funktionstest aus und hält eine Statistik fest ([Abschnitt 6.5](#65-die-prüfungen-der-stufe-convert)). |
| (rotate) | `rotate_module.sh` | Optionaler Haken zwischen convert und target: läuft nur, wenn das Target diese Datei hat; mitgeliefert wird keiner. Er darf die Zwischendatei in voller Genauigkeit ändern, bevor sie quantisiert wird. Eine Rotation wie QuaRot oder SpinQuant hat GGUF-Typen mit Importance-Matrix in der Messung von llmcf verschlechtert ([Recherche](recherche/Rotation_DE.md)), prüfe deine also mit einer KL-Divergenz gegen das unrotierte Modell. Ein Modul, das GGUF-Gewichte ändert, braucht auch die Importance-Matrix nach sich: Der Job `imatrix` endet bei convert, die Matrix wäre also die des unrotierten Modells. |
| 4. target | `target_module.sh` | Quantisiert, was die Stufe convert für sie hinterlassen hat (`quantize_jobs.sh`), entfernt die Zwischendatei, schreibt `build_info.json` und listet die Ergebnisse auf. Für einen GGUF-Build mit Hardware-Profil und mit `--package` macht sie außerdem das Paket für das Board ([Abschnitt 10](#10-was-die-stufenmodule-aus-version-1x-behalten-haben)). |

Der Auftrag `imatrix` führt source, config, den Platz `before_convert` und convert aus; der Auftrag `build` alle
Stufen. Ein von Hand gestartetes Stufenmodul (`bash modules/convert_module.sh`) führt über den Stage-Runner des
Frameworks (`/llmcf/runner.sh` in einem Container, `orchestrator/runtime_layer/runner.sh` in einem Checkout) den
Build bis zu seiner Stufe aus; dessen `--to STUFE` tut dasselbe (ein von Hand gestartetes `target_module.sh` fragt
außerdem nach dem Paket: `runner.sh --to target --package`). Eine spätere Stufe darf die Funktionen einer früheren nutzen, indem sie deren
Modul einliest (`config_module.sh` und `source_module.sh` führen ihr `main` nur in ihrer eigenen Stufe aus).
`benchmark_module.sh` ist keine Stufe: Es würde die CPU des Build-Rechners messen, und ein Modell für ein Board wird
auf dem Board gemessen (`llm-cli device runtime verify --bench-model` oder **Boards > Boards and Devices... >
Verify...**).

**Plätze.** `target.yml` darf weitere Stufenmodule in drei festen Plätzen nennen:

```yaml
stages:
  before_convert: []
  between_convert_and_target: [rotate]
  after_target: []
```

Jeder Name ist ein Modul `modules/<name>_module.sh`: Kleinbuchstaben, Ziffern und `_`, höchstens 32 Zeichen, keine
der vier Stufen, nur in einem Platz; `benchmark` wird abgelehnt. Ein Target ohne den Block behält den Platz rotate
(`rotate_module.sh`, wenn die Datei da ist). Die Ordnerprüfung (`validate_target_folder`, auch die des Wizards und
eines Pakets) nennt einen falschen Platz, einen falschen Namen und eine fehlende Datei, und die Build-Engine gibt
die Reihenfolge an den Runner.

**Fortsetzen.** Wenn eine Stufe fertig ist (Exit-Code 0), schreibt der Runner eine Marke nach
`$BUILD_SCRATCH_DIR/stages/<Auftrag>/` mit einer Prüfsumme der Eingaben der Stufe und der Größe jeder Datei, die die
Stufe mit `stage_output DATEI` genannt hat. Die Eingaben sind der Auftrag (Format, Board, Quantisierung, Modellordner
mit Größe und Zeit seiner Dateien, Revision und Name des Modells, Kontextlänge, Importance-Matrix,
Kalibrierdatensatz, Hardware-Profil, auch das, das die Stufe config liest, wenn keins genannt ist, Ausgabeordner),
die Werkzeuge (der llama.cpp-Pin des Images, die SDK-Pfade) und der SHA-256
jeder Datei in `modules/` und `scripts/`. Erneut auf demselben Arbeitsordner gestartet, überspringt der Runner jede
Stufe, deren Marke dieselbe Prüfsumme hat und deren Dateien noch da sind; läuft eine Stufe erneut, laufen auch alle
späteren erneut. Eine Stufe, die scheitert, schreibt keine Marke. `--fresh` übergeht die Marken.

**Schutz vor Schleifen.** Eine Stufe, die mit denselben Eingaben gestartet und von außen angehalten wurde, bevor sie
fertig war (ihr Container gestoppt, der Build fortgesetzt, immer wieder), ist eine Schleife, kein langer Build. Der
Runner zählt diese Starts in `<Stufe>.starts` und startet die Stufe kein viertes Mal (`STAGE_RESTART_LIMIT`, Vorgabe 3):
Sie scheitert mit Exit-Code 75 und sagt das. Eine Stufe, die mit ihrem eigenen Fehler endet (Exit-Code unter 128),
und eine fertige Stufe setzen die Zählung zurück; `--fresh` vergisst sie. Ein Abbrechen der Person oder einer KI
zählt nicht: Bevor es den Container stoppt, schreibt das Framework die Notiz `stages/<Job>/cancelled`, und der Runner
gibt den Start der Stufe zurück, die gerade lief (seine eigene Notiz `stages/<Job>/running`). Ein Stopp von außen ohne
die Notiz zählt weiter.

**Abschluss-Eintrag.** Als allerletztes schreibt der Runner einen Abschluss-Eintrag, `build.end` (in eine temporäre
Datei, dann an seinen Platz verschoben), je Zeile `Schlüssel Wert`: `status done` oder `status failed`, `exit N`,
`stage NAME` (die fehlgeschlagene Stufe; bei done die letzte), `job build|imatrix`, `inputs DIGEST`, `time` (UTC) und
`end protected|unprotected`. `done` wird erst nach der Marke der letzten Stufe und „Done.“ geschrieben; eine
fehlgeschlagene Stufe, eine abgelehnte Schleife und jedes andere Ende (`set -e`, ein Signal) schreiben `failed` über
denselben Schreiber (ein EXIT-Trap). Der Eintrag kommt in den **Abschluss-Ordner** des Builds, den die Build-Engine
unter `/llmcf-end` einhängt: ein eigener Ordner, der dem Konto des Runners gehört und dem Stufen-Konto verschlossen
ist (die Vorprüfung des Runners prüft das), so dass kein Stufenmodul dort schreiben kann. Einen Schlüssel gibt es
nicht. Ein Build endet, weil sein Eintrag fertig sagt, nie weil danach eine Uhr abläuft. Er ist nur fertig, wenn der
Exit-Status des Containers 0 ist, seine Inspect-Prüfung besteht und der Eintrag im Abschluss-Ordner, der dem Runner
gehört, fertig sagt und die letzte Stufe des Jobs nennt (für die Importance-Matrix `convert`); ein Eintrag an einem
anderen Ort, ein Eintrag „fertig“ mit einem anderen Exit-Status oder einer vor der letzten Stufe ist ein
fehlgeschlagener Build mit einem klaren Grund. Auf einem Host, dessen Mounts weder Besitzer noch Rechte behalten
(Docker Desktop unter Windows oder macOS, oder mit ausgeschalteter Build-Sandbox), wird der Build als
„Abschluss-Ordner ungeschützt“ markiert und zählt nur nach seinem Exit-Status und seiner Inspect-Prüfung als fertig.
Ein von Hand gestarteter Lauf schreibt `stages/<Job>/build.end` in den Arbeitsordner, dem ein Build nie traut. Ein
Modul-Skript fasst `build.end` also nie an, und ein Target braucht dafür nichts.

**Fortschritt.** Der Runner schreibt eine Zeile, wenn eine Stufe beginnt, endet, fortgesetzt wird oder scheitert:
`=== Stage 3/4: convert ===`, `=== Stage 3/4: convert done in 41 s ===`, `=== Stage 1/4: source resumed ===`,
`=== Stage 3/4: convert failed (exit 1) ===`. Die Build-Engine liest diese Zeilen aus dem Container-Log: Build-Status,
Builder und `llm-cli build status` zeigen die Stufe („Running modules: convert (3/4)“) und ihren Prozentwert. Eine
gescheiterte Stufe beendet den Build mit ihrem Exit-Code.

### 6.1 Eingaben

Umgebungsvariablen, die die Engine setzt:

| Variable | Bedeutung |
|---|---|
| `JOB_TYPE` | `imatrix` (Importance-Matrix-Stufe) oder `build` |
| `MODEL_SOURCE` | Pfad des Modells im Container (Ordner oder Datei) |
| `MODEL_NAME` | für Dateinamen taugliche Modellbezeichnung, für die Namen der Ausgabedateien |
| `TARGET_FORMAT` | Format-ID aus den Capabilities, etwa `gguf` |
| `TARGET_BOARD` | Board-ID oder leer (dann dieselbe Vorgabe wie `default_board` nutzen) |
| `QUANTIZATION` | Quantisierungstyp, bereits vereinheitlicht; leer nur bei Targets ohne Capabilities |
| `TARGET_ARCH` | die Target-ID |
| `MODEL_TASK`, `OPTIMIZATION_LEVEL`, `BUILD_ID` | Aufgabe (Vorgabe `LLM`), Optimierungsstufe (`fast`, `balanced`, `size`, `speed`, `aggressive`; die Rockchip-Skripte werten sie nicht aus), Build-ID |
| `MAX_CONTEXT_LENGTH` | nur, wenn für den Build gesetzt |
| `TOOLKIT_VERSION` | die gewählte Version des Toolkits, nur bei einem Format mit mehr als einer (`sdk.also`) |
| `MODEL_REVISION` | der Hugging-Face-Commit des bereitgestellten Modells (nicht bei einem lokalen Modell); Teil der Prüfsumme fürs Fortsetzen |
| `USE_IMATRIX`, `IMATRIX_PATH` | Build-Stufe: `1` und der Pfad von `imatrix.dat`, wenn eine Importance-Matrix berechnet wurde |
| `DATASET_PATH` | Kalibrierdatensatz, wenn der Build einen nutzt |
| `BUILD_SCRATCH_DIR`, `TMPDIR`, `HOME`, `XDG_CACHE_HOME` | beschreibbarer Arbeitsordner `/build-cache/work` und seine Unterordner |
| `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE`, `HF_DATASETS_OFFLINE` | `1` in der Sandbox: Bibliotheken versuchen nie das Netzwerk |
| `HARDWARE_CONFIG_FILE` | wenn der Build die Hardware-Probe des Boards hat: `/build-cache/hardware/target_hardware_config.txt`; die Stufe config plant den Build für dieses Board ([Abschnitt 10](#10-was-die-stufenmodule-aus-version-1x-behalten-haben)) |
| `PUID`, `PGID` | die IDs des Host-Benutzers (nicht unter Windows) |

Was der Stage-Runner jeder Stufe mitgibt:

| Name | Bedeutung |
|---|---|
| `STAGE_DIR` | der Stufenordner `$BUILD_SCRATCH_DIR/stages/<Auftrag>/`: die Marken, der Build-Plan `build_config.sh` und was eine Stufe der nächsten übergibt (`quantize_jobs.sh`, `sdk_environment.sh`) |
| `MODULES_DIR` | der Ordner der Stufenmodule (`/app/modules` im Image) |
| `STAGE_RUNNER`, `STAGE_NAME` | gesetzt, solange der Runner eine Stufe ausführt; ein Modul, das ohne `STAGE_RUNNER` startet, übergibt an den Runner |
| `PACKAGE_REQUESTED` | `1`, wenn `--package` die Stufe target um das Paket für das Board gebeten hat (auch ohne Hardware-Profil), sonst `0`; eine Eingabe nur der Stufe target |
| `stage_output DATEI` | eine Shell-Funktion: nennt eine Datei, die die Stufe geschrieben hat und die das Fortsetzen prüft |

Einbindungen:

| Pfad im Container | Modus | Inhalt |
|---|---|---|
| `/build-cache/output` | lesen und schreiben (Build-Stufe) | wohin die Stufen ihre Ergebnisse schreiben |
| `/build-cache/imatrix` | lesen und schreiben in der Imatrix-Stufe, nur lesen in der Build-Stufe | `imatrix.dat` |
| `/build-cache/work` | lesen und schreiben | Zwischenablage für große Zwischendateien |
| `/build-cache/input-model` | nur lesen | ein lokaler Modellordner oder der Ordner einer lokalen Modelldatei |
| `/build-cache/models` | nur lesen in der Sandbox | Hugging-Face-Downloads unter `hf/<Besitzer>__<Name>` |
| `/build-cache/hardware` | nur lesen | die Hardware-Probe des Boards (`target_hardware_config.txt`), im Build- und im Imatrix-Job, wenn der Build eine hat |
| `/build-cache/dataset.txt`, `/build-cache/dataset.json` oder `/build-cache/dataset/` | nur lesen | Kalibrierdatensatz (eine RKNN-Beispielliste bekommt ihren Ordner); ein Datensatz im Modellordner wird über die Modell-Einbindung erreicht |

### 6.2 Ausgaben und Exit-Code

- Schreib Modelldateien nach `$BUILD_CACHE_DIR/output` (`/build-cache/output`). Dateien mit der Endung `.gguf`,
  `.rkllm`, `.rknn`, `.onnx`, `.safetensors` oder `.bin` zählen als Modelldateien; die größte Datei mit der Endung
  des Formats wird zur Hauptdatei, die das Deployment installiert.
- Du darfst dort eine `build_info.json` mit eigenen Feldern schreiben (Rockchip schreibt Modell, Format, Board,
  Quantisierung und den llama.cpp-Tag, in seiner Stufe target, und die Statistik der Stufe convert als
  `conversion`); die Engine ergänzt Dateiliste, Hashes und Build-Daten.
- Im Auftrag `imatrix` schreibt die Stufe convert `$BUILD_CACHE_DIR/imatrix/imatrix.dat`.
- Nenne jede Datei, die eine spätere Stufe braucht, und jedes Ergebnis mit `stage_output DATEI`: Ein Fortsetzen führt
  eine Stufe erneut aus, wenn eine davon fehlt.
- Beende das Modul bei jedem Fehler mit einem Exit-Code ungleich 0 und schreib den Grund nach stderr. Der Runner
  beendet den Build mit diesem Code, und die letzten Log-Zeilen gehen an den Benutzer und an das Self-Healing;
  formuliere sie also klar (`die "RKLLM needs an RK3588 or RK3576 NPU; ..."`).

### 6.3 Regeln

- Beginne jedes Modul mit `set -euo pipefail` und lege seine Arbeit in `main`, das das Modul nur aufruft, wenn es
  selbst gestartet wurde (`if [[ "${BASH_SOURCE[0]}" == "${0}" ]]`): Dann kann eine spätere Stufe es für seine
  Funktionen einlesen.
- Schreib keinen eigenen Stage-Runner (der des Frameworks führt jeden Build aus); leg die Arbeit in die Stufe, zu
  der sie gehört, oder in ein Modul in einem `stages:`-Platz, und halte den Kopf
  jedes Moduls (Image, Zielsystem, was die Stufe tut) wahr.
- In der Stufe config: Schreib Format und Board klein, vereinheitliche die Quantisierung und nimm genau die Aliasse
  an, die du in den Capabilities angegeben hast. Lehne nicht unterstützte Werte mit einer Meldung ab, die das
  Unterstützte nennt, bevor etwas Langsames läuft. Nutze dasselbe Standard-Board wie `default_board`.
- Gib Werte über den Build-Plan an die späteren Stufen weiter (`printf '%s=%q\n'`, wie `config_module.sh` es tut),
  nie als ungequoteten Text.
- Schreib große Zwischendateien nach `$BUILD_SCRATCH_DIR`, nie ins Image oder an einen festen Pfad unter `/tmp`.
- Lade nie etwas herunter; die Stufen haben kein Netzwerk.
- Führe in einer Stufe nie einen Benchmark aus: Ein Modell für ein Board wird auf dem Board gemessen.
- Halte Capabilities und Skripte mit Tests im Einklang, so wie `tests/test_foundation.py`,
  `tests/test_review_capabilities_paths.py` und `tests/test_build_stages.py` es für Rockchip tun.

### 6.4 Beispiel

Die Stufen convert und target eines minimalen GGUF-Targets für die Capabilities aus
[Abschnitt 4.2](#42-capabilities); die Stufen source und config kommen unverändert aus der Vorlage
(die Stufe config schreibt `QUANT_TYPE` und die Pfade in den Build-Plan). Sie setzen voraus, dass das Image llama.cpp
in `/usr/src/llama.cpp` mit den Werkzeugen in `build/bin` enthält, wie das Rockchip-Image. Beide bestehen `bash -n`
und ShellCheck; für F16/BF16-Ausgabe, die Importance-Matrix, Aliasse und weitere Prüfungen siehe
`targets/Rockchip/modules/`.

```bash
#!/bin/bash
# convert_module.sh - stage 3 of the target "my_board": the model as an F16 GGUF for the target stage
# Image: the Dockerfile of my_board (llama.cpp in /usr/src/llama.cpp). Target: my_board (aarch64 Linux).
set -euo pipefail

main() {
    # The plan of the config stage: MODEL_SOURCE, MODEL_NAME, QUANT_TYPE, OUTPUT_DIR, SCRATCH_DIR, LLAMA_BASE, ...
    # shellcheck source=/dev/null
    source "$STAGE_DIR/build_config.sh"
    local f16="$SCRATCH_DIR/tmp-${MODEL_NAME}-F16.gguf"
    python3 "$LLAMA_BASE/convert_hf_to_gguf.py" "$MODEL_SOURCE" --outfile "$f16" --outtype f16
    stage_output "$f16"   # a resume runs this stage again when the file is gone
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    # Started by hand: the build up to this stage, through the framework's stage runner.
    if [ -z "${STAGE_RUNNER:-}" ]; then
        layer="${LLMCF_LAYER:-/llmcf}"
        [ -f "$layer/runner.sh" ] || layer="$(dirname "${BASH_SOURCE[0]}")/../../../orchestrator/runtime_layer"
        LLMCF_MODULES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" exec sh "$layer/runner.sh" --to convert "$@"
    fi
    main "$@"
fi
```

```bash
#!/bin/bash
# target_module.sh - stage 4 of the target "my_board": quantization and build_info.json
# Image: the Dockerfile of my_board (llama-quantize in /usr/src/llama.cpp/build/bin). Target: my_board.
set -euo pipefail

main() {
    # shellcheck source=/dev/null
    source "$STAGE_DIR/build_config.sh"
    local f16="$SCRATCH_DIR/tmp-${MODEL_NAME}-F16.gguf" out="$OUTPUT_DIR/${MODEL_NAME}-${QUANT_TYPE}.gguf"
    "$LLAMA_BASE/build/bin/llama-quantize" "$f16" "$out" "$QUANT_TYPE"
    rm -f "$f16"
    printf '{"model": "%s", "quantization": "%s"}\n' "$MODEL_NAME" "$QUANT_TYPE" > "$OUTPUT_DIR/build_info.json"
    stage_output "$out"
    stage_output "$OUTPUT_DIR/build_info.json"
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    if [ -z "${STAGE_RUNNER:-}" ]; then
        layer="${LLMCF_LAYER:-/llmcf}"
        [ -f "$layer/runner.sh" ] || layer="$(dirname "${BASH_SOURCE[0]}")/../../../orchestrator/runtime_layer"
        LLMCF_MODULES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" exec sh "$layer/runner.sh" --to target "$@"
    fi
    main "$@"
fi
```

### 6.5 Die Prüfungen der Stufe convert

Die convert-Module von Rockchip und der Vorlage führen um jede Umwandlung herum `scripts/model_check.py` aus (mit dem
`python3` des Images und nur der Standardbibliothek; der Modulgenerator kopiert die Datei in das `scripts/` eines
neuen Targets, lass sie dort). Sie leistet, was das convert-Modul der Version 1.x im Entwurf des Maintainers
versprochen hat:

| Befehl | Wann | Was er tut |
|---|---|---|
| `input PFAD --format FORMAT --stats DATEI` | vor dem Umwandeln | Erkennt die Eingabe: einen Hugging-Face-Ordner mit SafeTensors- oder PyTorch-Gewichten, eine GGUF-Datei (nichts umzuwandeln), ein ONNX-Modell, eine einzelne Gewichtsdatei, einen Ordner mit GGUF-Dateien. Lehnt mit dem Grund ab, was das Format nicht verwenden kann (`--onnx-next TEXT` ergänzt, wohin ein ONNX-Modell auf diesem Target gehört), prüft die Integrität der Eingabe (ihre JSON-Dateien, die SafeTensors-Header gegen die Dateigrößen, die Teildateien, die ein Index nennt, PyTorch-Archive, einen GGUF-Header) und beginnt die Statistik. |
| `begin DATEI --state DATEI [--scratch ORDNER]` | bevor ein Konverter DATEI schreibt | Behält eine vorhandene DATEI als `DATEI.convert-backup`, bis die neue ihre Prüfungen bestanden hat (eine Zwischendatei `tmp-*` des Arbeitsordners wird einfach ersetzt). |
| `watch ORDNER --state DATEI` | bevor ein Format-Helfer läuft | Merkt sich die Dateien von ORDNER mit Größe und Zeit, damit `output --watched` das Modell findet, das der Helfer geschrieben hat (eine neue Datei oder eine, die er überschrieben hat), und ein Fehler es entfernt. |
| `output DATEI --format gguf --type TYP --seconds N --stats DATEI --tools ORDNER` | nach dem Konverter | Prüft das GGUF (die Daten jedes Tensors liegen in der Datei), führt den Funktionstest mit `llama-completion` (oder `llama-cli`) aus ORDNER aus: 8 Tokens, offline; er wird gestoppt, wenn er `--test-seconds` (120, `FUNCTIONAL_TEST_SECONDS`) lang nichts ausgibt oder sich das Modell wiederholt, nie allein nach der Uhr. `--test-skip GRUND` überspringt den Test mit einem Hinweis. Vervollständigt die Statistik. |
| `test DATEI --tools ORDNER --result DATEI` | in der Stufe target, bevor das Paket bleibt | Derselbe Funktionstest eines anderen GGUF (des quantisierten Modells; ein Embedding-Modell läuft nicht): `--what TEXT` nennt es bei einem Fehler, `--stage NAME` seine Logzeilen. Schreibt das Ergebnis, das Werkzeug und die Zeile des Manifests nach `--result`. |
| `keep --state DATEI` | wenn die Stufe gelungen ist | Entfernt die Sicherungen. |
| `restore --state DATEI --failed` oder `--stopped` | wenn die Stufe scheitert; bei ihrem nächsten Start | Entfernt, was der Lauf geschrieben hat, und legt die Sicherungen zurück (`--stopped`: was ein abgebrochener Lauf hinterlassen hat). Eine Datei, deren Sicherung nicht mehr da ist, bleibt, wie sie ist: Die frühere Datei wurde von Hand zurückgelegt. |

Die Statistik (`convert_stats.json` im Stufenordner) kommt als `conversion` in `build_info.json`: `input_format`,
`weights`, `input_bytes` (was der Konverter liest: Eine Gewichtsdatei, die er beiseitelässt, etwa Mistrals
`consolidated.safetensors` neben den Teildateien `model*.safetensors`, zählt nicht), `converted`, `output_format`,
`output_type`, `output_bytes`, `ratio` (Eingabe / Ausgabe),
`seconds`, `functional_test` (`passed`, `skipped`, `timed out` oder `stopped`) und `functional_test_tool`; nur Zahlen
und Wörter, keine Pfade. Ein Funktionstest, der mit einem Fehler endet oder abstürzt (ein Signal wie der Abbruch von
llama.cpp bei einem Tensor, den es nicht verwenden kann), lässt die Stufe mit den letzten Zeilen des Werkzeugs
scheitern: Das GGUF funktioniert nicht. Ein Lauf, der `FUNCTIONAL_TEST_SECONDS` lang nichts ausgibt (`timed out`),
ein Modell, das sich wiederholt (`stopped`), und ein von außen angehaltener Lauf (SIGKILL des Out-of-Memory-Killers,
SIGTERM) sind ein Hinweis. Übersprungen wird er mit einem Hinweis, wenn das Image keines der beiden Werkzeuge hat oder es dort nicht startet, bei einem Embedding-Modell, bei den NPU-Formaten (das Modell läuft auf dem Board) und im
Auftrag `imatrix` (dort führt `llama-imatrix` das Modell aus).

## 7. Regeln der Sandbox

Umwandlungsstufen führen Modellwerkzeuge und den Build-Code des Targets aus, der von einer KI erzeugt sein kann. Mit
der Vorgabe `build_sandbox: true` läuft jeder Stufen-Container:

- unter dem **Stufen-Konto** `llmstage` des Images (uid und gid 64010), nicht als root und nicht als Stufen-Runner:
  Der Runner (`runner.sh` der Laufzeit-Schicht, als Host-Benutzer, 1000:1000, wenn der Host-Benutzer root ist oder
  unter Windows, nur mit CAP_SETUID und CAP_SETGID) startet jedes Modul über `run_as_stage` (`stage_user.sh` der
  Schicht) ohne jede Capability, mit den Gruppen des Runners und
  umask 0002;
- **ohne Netzwerk** (`network_mode: none`); Modell und Datensatz wurden auf dem Host bereitgestellt;
- ohne Linux-Capabilities und mit `no-new-privileges`;
- mit **schreibgeschütztem Image-Dateisystem**; `/tmp` ist ein 1-GB-tmpfs;
- mit einem Prozesslimit (`build_pids_limit`, Vorgabe 4096) und, falls gesetzt, einem Speicherlimit
  (`build_memory_limit`, etwa `24g`);
- mit nur den eigenen Ordnern des Builds beschreibbar (Arbeitsordner, Ausgabe und in ihrer Stufe die
  Importance-Matrix); Modell-, Cache- und Datensatz-Einbindungen sind schreibgeschützt.

Mit `--gpu` werden NVIDIA-GPUs durchgereicht, wenn auf dem Host `nvidia-smi` vorhanden ist; sonst wird `/dev/dri`
durchgereicht, und der Container-Benutzer tritt den Gruppen bei, denen die Render-Geräte gehören.

Was ein Stufen-Modul schreiben darf: `$BUILD_SCRATCH_DIR` (mit `tmp`, `home` und `cache`), den Stufen-Ordner des
Jobs (`$STAGE_DIR`, für den Build-Plan und die Dateien deiner Stufe), `$BUILD_CACHE_DIR/output` und im Job der
Importance-Matrix `/build-cache/imatrix`. Es darf dort Dateien anlegen, aber die des Runners (die Resume-Marker,
die Startzähler, den Abschluss-Eintrag) weder ändern noch verschieben oder entfernen. Was es liest (das Modell, den
Datensatz, die Importance-Matrix, das Hardware-Profil), muss für die Gruppe der Person lesbar sein. Der Runner
prüft das alles vor dem ersten Modul und verweigert den Build mit einem klaren Grund (etwa `inputs` für eine
Modelldatei, die nur ihr Besitzer lesen darf). Jeder Build startet seine
Stufen über die Laufzeit-Schicht; ein `build.sh` eines Targets von vor 3.3.0 läuft nicht (ein klarer Hinweis sagt es).

Der Helfer des Stufen-Kontos (`run_as_stage`, `stage_preflight`) ist `stage_user.sh` der Laufzeit-Schicht,
schreibgeschützt unter `/llmcf` mit dem Runner eingehängt: Ein Target hat keine eigene Kopie, und ein
`modules/stage_user.sh`, das ein Target noch hat (die Kopie früherer Versionen), läuft in keinem Build.

Die Dateien deiner Module teilen sich eine Gruppe: Runner und Stufen-Konto teilen sich die Gruppe des Runners (auf dem
Host deine eigene), und nach jedem Modul, auch nach einem Fehler, gibt das Stufen-Konto, was es in den Ordnern oben
geschrieben hat, dieser Gruppe, lesbar und schreibbar für sie, und seine Ordner setgid und ohne Sticky-Bit. Ein
Werkzeug, das eine Datei mit 0600, einen Ordner mit 0555 oder einen Sticky-Ordner schreibt, hinterlässt so nach dem Build nichts, was du nicht lesen oder entfernen
kannst; nichts wird per chown umgeschrieben, und kein Konto bekommt dafür ein Recht. Verlass dich nicht darauf, dass
eine Datei nur für das Stufen-Konto lesbar bleibt: Die Person kann jede Datei lesen, die ein Build schreibt.

Was das für dein Target heißt: Installiere alles im Dockerfile und behalte das Konto `llmstage` der Vorlage und
`setpriv` (util-linux) im Image; schreib nicht ins Image; verlass dich nicht auf root,
`sudo` oder eine feste Benutzer-ID; leg große Dateien in `$BUILD_SCRATCH_DIR` ab; lies Modell und Datensatz nur über
die übergebenen Pfade. `build_sandbox: false` schaltet auf den alten Modus (root plus Entrypoint) zurück; nutze das
nur, um herauszufinden, ob ein Fehler an der Sandbox liegt.

## 8. Ein Target testen

1. **Ist das Target geladen und sind seine Capabilities gültig?** `llm-cli mojo` meldet den Code
   `targets.<ID>.capabilities`, wenn der Block fehlt oder ungültig ist; der Fehler selbst steht im Log. So siehst du
   den Schemafehler direkt:

   ```bash
   python -c "import yaml; from orchestrator.schemas.targets import TargetCapabilities as T; \
   T.model_validate(yaml.safe_load(open('targets/my_board/target.yml', encoding='utf-8'))['capabilities']); print('ok')"
   ```

   `llm-cli targets validate <ID>` macht dieselbe Prüfung über das Framework und gibt jeden Schemafehler aus
   (Exit-Code 1, wenn der Block ungültig ist).
2. **Baut das Image?** Stell den Kontext so zusammen wie die Engine und bau ihn:

   ```bash
   python3 -m orchestrator.utils.build_context targets/my_board /tmp/my_board-context
   docker build -t llm-framework/my_board:dev /tmp/my_board-context
   ```

3. **Ein echter Build mit einem kleinen Modell:**

   ```bash
   llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t my_board -f gguf -b my_board -F
   ```

   Prüfe den neuen Ordner in `output/`: die Modelldatei und `build_info.json` mit `artifacts` und `primary`.
4. **Lint:** ShellCheck läuft über jede versionierte `.sh`-Datei außerhalb von `targets/_template`
   ([CONTRIBUTING, Abschnitt 5](../CONTRIBUTING_DE.md#5-lint--und-sicherheitsprüfungen)). Nimm dein Dockerfile in die
   hadolint-Matrix in `.github/workflows/docker.yml` und in `.github/dependabot.yml` auf.
5. **Tests:** Ergänze Tests, die deine Capabilities und deine Skripte im Einklang halten (siehe die in
   [Abschnitt 6.3](#63-regeln) genannten Rockchip-Tests).
6. **Auf dem Gerät:** Deploye den Build (Deployment-Fenster oder `llm-cli deploy package` und `llm-cli deploy run`)
   und starte das Modell dort.
7. **Bereit zum Teilen?** Führe die Prüfungen aus [Abschnitt 9.1](#91-was-die-prüfungen-verlangen) für den Ordner
   aus; `ok` heißt: kein Problem.

   ```bash
   python -c "from pathlib import Path; from orchestrator.Core.module_generator import validate_target_folder as v; \
   print('\n'.join(v(Path('targets/my_board'))) or 'ok')"
   ```

## 9. Ein Target teilen

Es gibt zwei Wege:

- **Als Community-Paket**, für ein Target, das du selbst pflegst: Exportiere es als signiertes Paket und reiche es
  beim Community-Repository ein; Nutzer installieren es mit `llm-cli zoo install` oder dem Community Hub. Behalte
  `support_level: community` bei.
- **In diesem Repository**, wenn die Maintainer das Target übernehmen: Öffne einen Pull-Request mit dem Target-Ordner
  und beschreibe, welche Boards und Modelle du getestet hast. Folge den
  [Regeln für die Mitarbeit](../CONTRIBUTING_DE.md): keine Binärdateien, keine Secrets, festgelegte Versionen und
  Dokumentation auf Englisch und Deutsch.

In beiden Fällen muss das Target die Prüfungen unten bestehen. Target-Ordner von Hand nach `community/` zu kopieren
ist kein Weg mehr, sie zu installieren.

### 9.1 Was die Prüfungen verlangen

`validate_target_folder` in `orchestrator/Core/module_generator.py` prüft einen Target-Ordner, den andere bauen
werden. Die Prüfung läuft, wenn der Modulgenerator ein Target fertigstellt, wenn du ein Target exportierst
(`llm-cli zoo export target` oder der Export-Dialog), wenn ein Target-Paket installiert wird (im Quarantäne-Ordner)
und in `llm-cli zoo verify <Paketdatei>`, das die CI des Community-Repositorys ausführt. Jedes Problem wird mit
seiner Datei und bei Skripten mit seiner Zeile gemeldet.

| Prüfung | Regel |
|---|---|
| Capabilities | `target.yml` existiert und hat einen Block `capabilities:`, den das Schema annimmt ([Abschnitt 4.2](#42-capabilities)). |
| Runtime-Block | Hat `target.yml` einen Block `runtime:`, passt er zu seinem Schema: bekannte Architekturen, Backends und Programme, `built_from: source`, einfache Hinweis-Flags, keine weiteren Schlüssel ([Abschnitt 3.4](#34-was-der-generator-schreibt-und-was-du-ergänzt)). |
| Festgelegte Images | In jeder Datei, deren Name in beliebiger Schreibweise mit `dockerfile` beginnt (`Dockerfile`, `dockerfile`, `Dockerfile.gpu`), muss jedes Image, das `FROM`, `COPY --from=` oder `RUN --mount=...,from=` verwendet, per Digest festgelegt sein (`name@sha256:` und 64 Hex-Ziffern). Ausgenommen sind offizielle Basis-Images mit Tag (Namen, die mit `debian:`, `ubuntu:`, `rocm/dev-ubuntu-`, `rocm/rocm-terminal:` oder `python:` beginnen), eine frühere Build-Stufe (`FROM ... AS builder`, danach `COPY --from=builder`) und eine Stufennummer (`--from=0`). Die `nvidia/cuda`-Images von NVIDIA brauchen einen Digest. Kommentarzeilen werden übersprungen. Eine Variable wie `FROM ${BASE_IMAGE}` wird abgelehnt, weil sie keine Image-Angabe ist. |
| Kein vorgebautes llama.cpp | Das Framework teilt Rezepte, keine Binärdateien ([Abschnitt 5.1](#51-llamacpp-im-image-rezepte-keine-binärdateien)). In Dockerfiles: kein Image, dessen Name `llama.cpp`, `llama-cpp`, `llamacpp` oder `llama-server` enthält, und keines der früheren Laufzeit-Images des Frameworks (`ghcr.io/smilez1985/llm-runtime`, `ghcr.io/llm-framework/builder`, `ghcr.io/llm-framework/inference-node`), auch nicht per Digest festgelegt; kein `COPY --from=` (oder `RUN --mount=...,from=`) von llama.cpp-Programmen aus einem anderen Image, auch nicht über eine Build-Stufe, die nur dieses Image nennt (`FROM acme/tools@sha256:... AS tools`, dann `COPY --from=tools /usr/bin/llama-server ...`). Eine Stufe, deren `RUN`-Schritt mit CMake kompiliert oder die die Programme aus einer solchen Stufe kopiert hat, baut sie aus dem Quelltext. In Dockerfiles, Skripten (`.sh`, `.py`, `.ps1`, `.bat`, `.cmd` und jede Datei, deren erste Zeile mit `#!` beginnt) und YAML-Dateien: kein Download eines llama.cpp-Releases (`.../llama.cpp/releases/download/...`, Namen von Release-Archiven wie `llama-b11429-bin-...`), kein Download eines llama.cpp-Programms (`curl`, `wget`, `ADD` und Ähnliches mit `llama-server`, `llama-quantize`, `libllama` und den anderen Werkzeugnamen im selben Befehl; eine Pipeline wie `curl ... \| tar -x ... llama-server` ist ein Befehl), keine Paketquelle mit vorgebauten `llama-cpp-python`-Wheels und keine Installation eines llama.cpp-Pakets (`apt-get install llama.cpp`, `apk add`, `conda install` und andere). Kommentarzeilen werden übersprungen; der Wissens-Schnappschuss wird nicht geprüft. |
| Shell-Sperrliste | Jede Zeile jeder `*.sh`-Datei, Kommentare eingeschlossen, außer die gleiche Zeile steht in der Datei der Vorlage mit demselben Pfad (für `modules/build.sh`: `targets/_template/modules/build.sh`). Abgelehnt werden: Downloads (`curl`, `wget`, `aria2c` und `fetch` als Wort, also auch `git fetch`), das Löschen von `/` (`rm -rf /`), `chmod 777`, `sudo`, `mkfs` und `dd if=`, der Docker-Socket oder `docker run`, `eval`, `source` oder `.` mit dem Ergebnis von `$(...)`, `sh -c "$(...)"` und Prozess-Substitution `<(...)`, außer als reine Eingabe (`done < <(grep ...)`). Downloads gehören festgelegt ins Dockerfile. |
| Keine Download-Option von llama.cpp | Dieselben Skriptzeilen (jede Zeile, die nicht die der Vorlage ist): keine CMake-Option `-DNAME=WERT`, mit der llama.cpp beim Bauen etwas herunterladen oder `llama-server` Unterprozesse bekommen würde, nach der Regel des Build-Rezepts (`refused_option`): eine Option aus `NEVER_SET` mit beliebigem Wert, eine aus `DOWNLOAD_OPTIONS_OFF` oder `LLAMA_CURL` mit einem anderen Wert als `OFF`, `FETCHCONTENT_FULLY_DISCONNECTED` anders als `ON`, `LLAMA_SUBPROCESS` anders als `OFF`. Jede Schreibweise zählt, die die Shell cmake als solche Option übergibt: `-DNAME:TYP=WERT`, `-D NAME=WERT` (cmake liest `-D` und das nächste Wort als eine Option) und Anführungszeichen um das Wort, den Namen oder den Wert. Das deckt die CMake-Flags eines Moduls ab (`CMAKE_OPTIONS` in `modules/config_module.sh`), jeden `cmake`-Aufruf seiner Skripte und die Zeilen des Dockerfiles des Targets, die die Dockerfiles der Vorlage nicht haben. Beim Build prüft die Laufzeit-Schicht (`stage_env.sh`) jeden `cmake`-Aufruf der Module noch einmal, mit den Wörtern, wie die Shell sie erweitert hat (`module_flag_problem --alone` in `target_module.sh`), und ein abgelehnter Aufruf startet cmake nicht. |
| Shell-Syntax | Jede `*.sh`-Datei besteht `bash -n` (entfällt, wo bash nicht installiert ist). |
| Nur Text | Keine Datei enthält ein NUL-Byte: Binärdateien werden abgelehnt. Beim Export muss außerdem jede Datei UTF-8-Text sein. |
| Platzhalter | Keine Datei außer dem Wissens-Schnappschuss `knowledge/initial_knowledge.json` (gecrawlte Seiten) und seinen Lizenzdateien `knowledge/NOTICE` und `knowledge/LICENSES/` enthält einen Platzhalter der Vorlage (`[MODULE_NAME]`, `[Hardware-Familie]`, `[IHRE_ARCHITEKTUR]`, `[Hersteller]`, `[QUANTIZATION_LOGIC]`, `[CPU_FLAGS]`, `[CMAKE_FLAGS]`, `[SDK_SETUP_COMMANDS]`, `[PACKAGING_COMMANDS]`, `[ihr-target-name]`, `{packages_str}` oder `YYYY-MM-DD`), und kein Wert in `target.yml` enthält Text in eckigen Klammern wie `[Board Name 1]`. |

Das Paketformat bringt beim Export und bei der Installation eigene Regeln mit:

- Keine symbolischen Links, Junctions oder Spezialdateien irgendwo im Ordner.
- Pfade sind relativ und durch `/` getrennt, ohne `..`, Backslashes, Laufwerksbuchstaben, die Zeichen
  `: * ? " < > |`, Steuerzeichen oder einen Punkt oder ein Leerzeichen am Ende, und sie sind ohne Beachtung der
  Groß- und Kleinschreibung eindeutig.
- Höchstens 10.000 Dateien und 512 MB. Dateien behalten nur die Modi 0644 oder 0755 (ausführbar oder nicht).
- `pack.json`, `pack.sig` und `.lcf-provenance.json` sind oben im Ordner reservierte Namen.
- Die CI des Community-Repositorys nimmt Pakete bis 5 MB an, und `llm-cli zoo verify` lehnt ein Paket ab, in dem die
  Datenschutz-Bereinigung noch etwas ändern würde.

Das mitgelieferte Rockchip-Target besteht alle diese Prüfungen.

### 9.2 Ein Target für die Community exportieren

1. **Das Target fertigstellen:** Teste es mit einem echten Build ([Abschnitt 8](#8-ein-target-testen)), behalte
   `support_level: community` bei und setze `metadata.version` in der Form `1.2.3` (sonst bekommt das Paket
   `1.0.0`).
2. **Exportieren.**
   - In der GUI, für ein neues Target: Das Kästchen „Export for community after creating (a scrubbed, signed pack
     for a pull request)“ auf der letzten Seite des Assistenten öffnet nach dem Anlegen den Dialog „Export target
     for the community“. Gib einen Autorennamen ein (ein Pseudonym ist in Ordnung) und eine Lizenz (MIT, wenn du
     keine andere wählst), dann klicke auf „Create pack“. „Show folder“ öffnet den Ordner mit dem Paket.
   - Auf der Kommandozeile, für jedes eigene Target: `llm-cli zoo export target my_board --author "<dein Name>"`.

   Das Paket wird nach `community/contributions/contribution-target-my_board-1.0.0.zip` geschrieben und mit deinem
   Schlüssel signiert, der beim ersten Mal im Secrets-Speicher angelegt wird.
3. **Die Zusammenfassung lesen.** Sie zeigt einen Diff für jede Datei, die die Datenschutz-Bereinigung geändert hat
   (Home-Ordner, IP- und MAC-Adressen, E-Mail-Adressen, Host- und Benutzernamen, Schlüssel; höchstens 40 Zeilen je
   Datei), und Hinweise, zum Beispiel dass `knowledge/` Seiten aus dem Web enthält, deren Bedingungen die Lizenz des
   Pakets nicht abdeckt. Macht eine Änderung ein Skript
   kaputt, korrigiere die Datei in deinem Target und exportiere erneut.
4. **So prüfen, wie das Community-Repository prüfen wird:**
   `llm-cli zoo verify community/contributions/contribution-target-my_board-1.0.0.zip`.
5. **Einreichen:** „Open pull request“ im Dialog oder der Export-Befehl mit zusätzlichem `--pr`. Was dann passiert
   und wie der aktuelle Stand des Community-Repositorys ist, steht in
   [CONTRIBUTING](../CONTRIBUTING_DE.md#beiträge-zum-community-zoo).

Um ein Target nur mit deinen eigenen Rechnern oder einem Team zu teilen, verschlüssele es stattdessen:
`--to <Schlüsseldatei>` oder `--passphrase` ([CLI-Anleitung](CLI_Usage_DE.md#zoo-export)). Der Empfänger installiert
es mit `llm-cli zoo install --file`. Ein Target, das du aus dem Zoo installiert hast, lässt sich nicht als deines
exportieren: Es bleibt das Paket seines Autors.

## 10. Was die Stufenmodule aus Version 1.x behalten haben

Version 1.x baute ein Target schon mit diesen vier Skripten, gesteuert von der Hardware-Probe; eine Zeit lang rief
der Build nur einen einzelnen Verteiler `build.sh` auf, und die Skripte lagen beiseite. Seit der Entscheidung U9 des
Maintainers sind sie wieder der Build, und die Arbeit des Verteilers liegt in der Stufe, zu der sie gehört. Ihre
Funktionen aus 1.x sind geblieben:

- **Hardware-Profil.** Mit einem Profil des Boards (`--hardware-config DATEI` des Runners oder das vierte Argument des
  Entrypoint-Modus `pipeline`) erzeugt die Stufe config daraus die CMake-Toolchain und die Compiler-Flags für dieses
  Board (die der Vorlage mit den CPU- und CMake-Flags des Wizards), und die Stufe target eines GGUF-Builds
  cross-kompiliert außerdem `llama-cli` und `llama-server` aus den llama.cpp-Quellen des Images und packt sie mit dem
  Modell, einer Model Card und Hilfsskripten nach `output/packages/`. Das Profil ist die Datei, die die Hardware-Probe
  auf dem Board schreibt ([Abschnitt 11](#11-die-datei-der-hardware-probe)): Die Stufe config von Rockchip nimmt das
  System aus `ARCH` und die Kerne aus `CPU_MODEL` (Cortex-A55, A72 und A76 bekommen ihre CPU-Flags,
  `SUPPORTS_NEON`, `SUPPORTS_AVX2` und `SUPPORTS_AVX512` ihre GGML-Flags) und lehnt ein System ab, für das ihr Image
  keinen Compiler hat (nur aarch64 und x86_64). Ein x86_64-Profil bekommt `-march=native` nur, wenn es das Profil
  dieses Build-Rechners selbst ist (dasselbe CPU-Modell und dieselben CPU-Flags wie `/proc/cpuinfo` hier); ein Profil
  eines anderen PCs bekommt die CPU-Merkmale seiner Probe, so wie das Build-Rezept einen Build für einen anderen
  Rechner plant (alle 14 x86-Optionen von GGML ausdrücklich, ihre Compiler-Flags wie `-mavx2` auf `-march=x86-64`,
  ein Merkmal, das die Probe nicht bestätigt hat, weggelassen, und bei einer Probe-Datei aus 1.x die Merkmale, die ihr
  `CPU_FLAGS_ALL` nennt), damit die Programme auf diesem PC laufen und nicht nur auf einer CPU wie der des
  Build-Rechners. Ein 32-Bit-ARM-System (`ARCH=armv7` und ähnliche) wird mit dem
  schlichten Grund abgelehnt: Die Rockchip-Boards haben 64-Bit-CPUs, und das Image hat nur die aarch64-Cross-Compiler;
  installiere also das 64-Bit-System des Boards und lass die Probe erneut laufen. Die Build-Jobs werden auf die Kerne
  des Boards begrenzt (`CPU_CORES` oder `CPU_CORES_LOGICAL` der Probe-Datei). Ein Build des Frameworks bekommt
  die Probe des Boards (die, die der Auftrag mit `llm-cli build start --probe ID` nennt oder die der Builder-Tab
  zuletzt importiert oder erfasst hat, sonst die neueste gespeicherte Probe eines Boards des SoC des Auftrags) nur
  lesbar als `HARDWARE_CONFIG_FILE`, damit die Stufe config ihn für dieses Board plant; ihr sha256 gehört zu einem
  identischen Build. Die Runtime des Boards wird aus der eigenen Probe des Boards gebaut (`llm-cli device runtime
  build`), und das Board-Paket kommt von `llm-cli deploy package` oder `llm-cli device runtime deploy`. Die Stufe
  config der Vorlage plant genauso (der x86-Block ist der von Rockchip, Byte für Byte), und ihre `rknn_module.sh` und
  `rkllm_module.sh` sind die Helfer von Rockchip: Sie nutzen das venv des Images und lehnen ohne es schlicht ab.
- **Der Plan wird geprüft, bevor er bleibt.** Die Stufe config sucht die geplanten Compiler im Image (fehlt einer,
  plant sie nichts), baut und linkt ein kleines C- und C++-Programm mit den geplanten Flags (und führt sie aus, wenn
  sie für diesen Rechner sind), prüft am ELF-Kopf, dass sie für das System des Boards sind, lässt `cmake -P` die
  erzeugte Toolchain-Datei lesen und prüft den Plan `build_config.sh` in einer sauberen Shell: Er muss ein gültiges
  Skript sein, das jeden Namen setzt, den die späteren Stufen lesen. Ein Plan, der eine Prüfung nicht besteht, wird
  nicht geschrieben.
- **Das Paket für das Board.** `output/packages/<Modell>_<Typ>_<Architektur>_<Zeit>/` enthält das GGUF, `llama-cli`
  und `llama-server`, die Toolchain-Datei (`cmake_toolchain.cmake`) und das Hardware-Profil, eine Model Card
  (`README.md`), `test_model.sh` (prüft die Dateien gegen `SHA256SUMS` und bittet das Modell dann mit `llama-cli` um
  eine kurze Antwort), `deploy.sh` (`./deploy.sh USER@HOST [ZIEL]` kopiert das Paket über `ssh`, auch auf ein Board mit Dropbear, mit
  `StrictHostKeyChecking=yes`, der Host-Key des Boards muss also schon bekannt sein, nach ZIEL, Vorgabe
  `llm/<Paket>` im Home-Ordner des Benutzers auf dem Board, und prüft die Kopie dort; `./deploy.sh [ZIEL]` auf dem
  Board selbst kopiert es nach ZIEL, Vorgabe `/opt/llm`), `MANIFEST.json` mit
  jedem Detail des Builds (Modell, Quantisierung, llama.cpp, Board, Profil, Flags, Tests, jede Datei mit Größe und
  SHA-256; die Statistik des Builds unter `build`: `convert_seconds`, `quantize_seconds`, `cross_compile_seconds`,
  `input_bytes` und `converted_bytes` der Konvertierung, und `tools` mit der ersten Zeile von `--version` von
  `python3`, `cmake` und dem Cross-Compiler, nie ein Pfad) und `SHA256SUMS`. `build_info.json` hält
  `quantize_seconds` neben der `conversion` der Convert-Stufe fest. Die Helfer kommen aus `scripts/package_test_model.sh`, `scripts/package_deploy.sh` und
  `scripts/board_package.py` des Targets. Bevor das Paket bleibt, läuft das Modell einmal auf diesem Rechner
  (`llama-completion` des Images, wenn es eins hat), mit dem Funktionstest der Stufe convert
  (`scripts/model_check.py test`, [Abschnitt 6.5](#65-die-prüfungen-der-stufe-convert)): Ein Lauf, der mit einem
  Fehler endet oder abstürzt, stoppt das Paket, und was nichts über das Modell sagt (eine Zeitüberschreitung, ein
  Stopp von außen, ein Werkzeug, das dieser Rechner nicht ausführen oder starten kann, ein Embedding-Modell), ist ein
  Hinweis im Manifest. Die Programme müssen ELF-Programme für das Board sein, und jede Datei muss zu `SHA256SUMS`
  passen. Ihr Cross-Build schaltet jede Option von llama.cpp ab, die etwas herunterladen kann, und baut `llama-server`
  ohne Unterprozesse, nach den CMake-Flags des Moduls, damit diese sie nicht wieder einschalten. Was keine spätere
  Option abschaltet, stoppt das Paket vor allem Langsamen, so wie das Dockerfile des Images solche `LLAMA_CMAKE_ARGS`
  ablehnt: ein Flag des Moduls, das eine Option aus `NEVER_SET` des Rezepts setzt (auch als `-D NAME=WERT` oder
  `-DNAME:TYP=WERT`) oder CMake ein Skript ausführen lässt (`-C`, `-P`). Das Paket kopiert das
  Modell neben das des Builds, deshalb kommt zuerst die Speicherplatz-Regel des Frameworks
  (`scripts/board_package.py room`, die Reserve von `orchestrator/Core/disk_plan.py`: Die Platte von
  `output/packages/` muss fassen, was das Paket kopiert, und 2 GiB oder 2 % von ihr frei lassen): für das Modell vor
  dem Funktionstest und dem Cross-Build und für jede Datei direkt vor dem Kopieren; eine Platte, die es nicht fasst,
  stoppt die Stufe mit den Worten der Regel und ohne Paket. Der Build-Container sieht die Reservierungen des
  Benutzerordners nicht. `--package` des Runners (auch ein von Hand gestartetes `target_module.sh` und die
  Entrypoint-Modi `target` und `pipeline`) macht das Paket auch ohne Profil, mit den schlichten Vorgaben des Targets
  (aarch64 bei Rockchip), und das Manifest sagt es (`hardware.source: defaults`). Das eigene Deployment des
  Frameworks bleibt `llm-cli deploy` und der Tab **Deployment**, über seine SSH-Sitzung mit dem Schlüssel und den Known
  Hosts des Frameworks.
- **llama.cpp klonen.** `source_module.sh --clone-llama-cpp` (oder der Entrypoint-Modus `source
  --clone-llama-cpp`), von Hand in einem Container mit Netzwerk gestartet, klont llama.cpp bei `LLAMA_CPP_COMMIT`
  (eine vollständige Commit-ID; ohne sie der Pin des Frameworks, `LLAMA_CPP_PIN_COMMIT` im Modul) aus
  `LLAMA_CPP_REPO_OVERRIDE` (eine https-Adresse ohne Benutzernamen, Passwort, Token oder Query; ohne sie Upstream),
  prüft, dass der Checkout dieser Commit ist, und verlinkt es als `LLAMA_CPP_PATH`, für ein Image ohne llama.cpp. Ein
  Build tut das nie: Sein Image bringt das gepinnte llama.cpp mit, beim Bau des Images durch das Framework aus der
  Repository-Überschreibung geholt.
- **Die Moduloptionen.** `--input`, `--output`, `--model-name`, `--quantization` und `--hardware-config`
  funktionieren beim Stage-Runner, bei jedem von Hand gestarteten Stufenmodul und bei jedem Stufenmodus des
  Entrypoints, wie im Entwurf des Maintainers für 1.x: `convert_module.sh --input ORDNER --output DATEI --model-name
  NAME` schreibt das F16-GGUF nach DATEI (es bleibt); `target_module.sh --input DATEI.gguf --quantization TYP
  --model-name NAME` quantisiert ein GGUF, ohne es erneut zu konvertieren, und behält es (ohne `--quantization`
  Q4_K_M, ohne `--model-name` der Dateiname ohne `.gguf` und `.fp16`); `config_module.sh --hardware-config DATEI`
  braucht kein Modell und schreibt Toolchain und Plan in den Stufenordner. Ein Pfad als Option wird vom aktuellen
  Ordner aus absolut gemacht.

Ein Target, das vor dieser Änderung erzeugt wurde, behält sein eigenes `build.sh` in seinem Ordner; seit 3.3.0
führt kein Build es aus, das tut der Runner der Laufzeit-Schicht.

## 11. Die Datei der Hardware-Probe

Die Probe schreibt `target_hardware_config.txt` auf dem Rechner, der die Programme ausführen wird (ein Board oder ein
PC). Ein einziger Parser liest sie, `orchestrator/runtime/profile.py`, und die vollständige Liste der Schlüssel mit
Quelle, Normalisierung und Prüfung jedes Schlüssels ist
[`configs/hardware_probe_schema.yml`](../configs/hardware_probe_schema.yml). Dieser Abschnitt richtet sich an alle,
die eine Probe schreiben, ein Profil lesen oder eines von einem Rechner ohne Netz mitbringen.

Drei Probes schreiben sie mit denselben Schlüsseln und Regeln: `scripts/hardware_probe.py` (der Hauptweg; nur
Standardbibliothek, Python 3.8 oder neuer) und die Ersatzwege `scripts/hardware_probe.sh` (jede POSIX-Shell unter
Linux) und `scripts/hardware_probe.ps1` (Windows). Jede trägt eine Kopie der Prüfungen und Tabellen des Schemas, und
`tests/test_hardware_probe.py` und `tests/test_hardware_probe_keys.py` vergleichen die Kopien mit dem Schema und führen
die `.py` und die `.sh` auf denselben Testrechnern aus. Dateien der älteren Skripte (Schema 1) werden umgewandelt
([Abschnitt 11.3](#113-wie-das-framework-ein-profil-prüft)).

### 11.1 Format (Schema 2)

- UTF-8 (eine Byte-Order-Mark wird akzeptiert), LF-Zeilenenden (CRLF wird akzeptiert); Zeilen, die mit `#` beginnen,
  sind Kommentare.
- Die erste Zeile, die kein Kommentar ist, lautet `PROBE_SCHEMA=2`.
- Ein `KEY=VALUE` je Zeile. Schlüssel sind großgeschrieben (`A-Z`, Ziffern, `_`) und kommen höchstens einmal vor.
- Werte stehen in einer Zeile, ohne Anführungszeichen, mit höchstens 4096 Zeichen; Listen sind durch Kommas ohne
  Leerzeichen getrennt.
- Jeder `ON`/`OFF`-Schlüssel wird immer geschrieben: `ON`, `OFF` oder `UNKNOWN`. `UNKNOWN` heißt „diese Methode kann
  es nicht feststellen“ (etwa AVX-VNNI unter Windows); es wird nie aus einem Modellnamen geraten.
- Jede andere Angabe, die die Probe nicht ermitteln kann, wird weggelassen, nie leer geschrieben, und ein Code kommt
  in `PROBE_WARNINGS` (etwa `not_determined:LIBC_VERSION` oder `needs_root:RKNPU_DRIVER_VERSION`).
- Schlüssel je GPU sind nummeriert: `GPU0_VENDOR`, `GPU1_VENDOR`, ... unterhalb von `GPU_COUNT`.
- Die JSON-Ansicht hat dieselben Schlüssel mit denselben Zeichenketten als Werten, `PROBE_SCHEMA` eingeschlossen.

Beispiel: ein RK3566-Board mit DietPi, gekürzt (die vollständige Datei ist
`tests/fixtures/hardware_probe/schema2_rk3566_dietpi.txt`):

```text
PROBE_SCHEMA=2
PROBE_TOOL=sh
PROBE_TOOL_VERSION=3.0.0
GENERATED_AT=2026-10-11T08:15:00Z
OS=linux
OS_ID=debian
OS_FAMILY=debian
OS_VARIANT_ID=dietpi
OS_VERSION_ID=12
KERNEL=6.1.99-vendor-rk35xx
ARCH=arm64
LIBC=glibc
LIBC_VERSION=2.36
INIT_SYSTEM=systemd
CPU_MODEL=Cortex-A55
CPU_CLUSTERS=0-3:0x41:0xd05:1800
SUPPORTS_AVX2=OFF
SUPPORTS_NEON=ON
SUPPORTS_DOTPROD=ON
SUPPORTS_FP16_ARITH=ON
SUPPORTS_I8MM=OFF
RAM_TOTAL_MB=3912
SOC_VENDOR=rockchip
SOC_MODEL=rk3566
NPU_DEVICE=/dev/rknpu
SUPPORTS_RKNN=ON
GPU_COUNT=1
GPU0_VENDOR=arm
GPU0_DISCRETE=OFF
GPU0_UNIFIED=ON
PROBE_WARNINGS=needs_root:RKNPU_DRIVER_VERSION
```

### 11.2 Schlüssel

| Gruppe | Schlüssel |
|---|---|
| Meta | `PROBE_SCHEMA`, `PROBE_TOOL` (`python`, `sh`, `ps1`), `PROBE_TOOL_VERSION`, `GENERATED_AT` (UTC), `PROBE_WARNINGS` |
| Betriebssystem | `OS` (`linux`, `windows`, `macos`, `freebsd`, `android`), `OS_ID`, `OS_ID_LIKE`, `OS_FAMILY` (`debian`, `rhel`, `alpine`, ...), `OS_VARIANT_ID` (`dietpi`, `armbian`, ...), `OS_VERSION_ID`, `OS_VERSION_CODENAME`, `OS_PRETTY_NAME`, `KERNEL`, `KERNEL_ARCH`, `INIT_SYSTEM` (`systemd`, `openrc`, `sysvinit`, ...) |
| Binärkompatibilität | `ARCH` (`x86_64`, `arm64`, `armv7`, ...; die Architektur des Userlands, ein 32-Bit-System auf einem 64-Bit-Kernel ist also `armv7`), `LIBC` (`glibc`, `musl`, `ucrt`, ...), `LIBC_VERSION` |
| CPU | `CPU_MODEL`, `CPU_VENDOR`, `CPU_CORES_LOGICAL`, `CPU_CORES_PHYSICAL`, `CPU_CLUSTERS` (nur ARM: CPUs, Implementer, Part und höchste MHz je Cluster), `CPU_FLAGS_ALL`, `CPU_FLAGS_SOURCE`, `CPU_L2_CACHE_KB` |
| x86-Merkmale | die 14 x86-Optionen von ggml: `SUPPORTS_SSE42`, `SUPPORTS_AVX`, `SUPPORTS_AVX2`, `SUPPORTS_BMI2`, `SUPPORTS_F16C`, `SUPPORTS_FMA`, `SUPPORTS_AVX512` (AVX-512 F), `SUPPORTS_AVX512_VBMI`, `SUPPORTS_AVX512_VNNI`, `SUPPORTS_AVX512_BF16`, `SUPPORTS_AVX_VNNI`, `SUPPORTS_AMX_TILE`, `SUPPORTS_AMX_INT8`, `SUPPORTS_AMX_BF16` |
| ARM-Merkmale | `SUPPORTS_NEON`, `SUPPORTS_DOTPROD`, `SUPPORTS_FP16_ARITH`, `SUPPORTS_I8MM`, `SUPPORTS_SVE`, `SUPPORTS_SVE2`, `SUPPORTS_SME`, `SUPPORTS_BF16_ARM` |
| Merkmale von RISC-V, LoongArch, POWER, s390x | Probe 3.2.0 ([Abschnitt 11.7](#117-die-cpu-fähigkeiten-der-probe-320-und-der-eine-planer)): `SUPPORTS_RVV`, `SUPPORTS_RV_ZFH`, `SUPPORTS_RV_ZVFH`, `SUPPORTS_RV_ZICBOP`, `SUPPORTS_RV_ZIHINTPAUSE`, `SUPPORTS_RV_ZVFBFWMA`, `SUPPORTS_RV_ZBA`, `SUPPORTS_XTHEADVECTOR`; `SUPPORTS_LSX`, `SUPPORTS_LASX`; `SUPPORTS_VSX`, `POWER_CPU_TYPE` (`power7` bis `power11`); `SUPPORTS_VXE`, `SUPPORTS_VXE2`, `SUPPORTS_NNPA` |
| Speicher, Platte | `RAM_TOTAL_MB` (nutzbarer Speicher, nie die Summe der Speicherplätze), `SWAP_TOTAL_MB`, `RAM_AVAILABLE_MB`, `DISK_FREE_MB`, `RAM_TYPE`, `RAM_SPEED_MTS` |
| SoC, NPU | `SOC_VENDOR`, `SOC_MODEL` (`rk3566`, ...), `BOARD_MODEL`, `JETSON_L4T_VERSION`, `JETSON_JETPACK_VERSION`, `NPU_VENDOR`, `NPU_MODEL`, `NPU_DEVICE`, `RKNPU_DRIVER_VERSION`, `RKLLM_RUNTIME_VERSION`, `RKNN_RUNTIME_VERSION`, `USB_ROCKCHIP_PID`, `USB_ROCKCHIP_MODE` (ein per USB angeschlossenes Board), `SUPPORTS_RKNN`, `SUPPORTS_HAILO`, `SUPPORTS_METIS`, `SUPPORTS_MX3`, `SUPPORTS_CORAL`, `SUPPORTS_INTEL_NPU`, `INTEL_NPU_DEVICE` |
| Hailo | `HAILO_FAMILY` (`hailo8`, `hailo1x`), `HAILO_ARCH` (`hailo8`, `hailo8l`, `hailo10h`, ...), `HAILO_DEVICES`, `HAILO_INTERFACE`, `HAILO_DRIVER`, `HAILO_DRIVER_VERSION`, `HAILO_FW_VERSION`, `HAILORT_VERSION`, `HAILO_PYHAILORT_VERSION` ([Abschnitt 11.6](#116-die-schlüssel-der-probe-310-und-wie-ein-modul-sie-nutzt)) |
| GPU | `GPU_COUNT`; je GPU `_VENDOR`, `_NAME`, `_PCI_ID`, `_DISCRETE`, `_UNIFIED`, `_VRAM_MB`, `_VRAM_FREE_MB`, `_DRIVER_VERSION`, `_COMPUTE_CAP` (NVIDIA), `_GFX_TARGET` (AMD), `_SOURCE`; `NVIDIA_DRIVER_CUDA_MAX`, `SUPPORTS_CUDA`, `SUPPORTS_INTEL_XPU`, `VULKAN`, `VULKAN_DEVICES`, `VULKAN_INSTANCE_VERSION`, `OPENCL_PLATFORMS`, `HIP_RUNTIME`, `ROCM_VERSION`, `ROCM_GFX_TARGETS`, `CUDA_TOOLKIT_VERSION`, `TENSORRT_VERSION`, `OPENVINO_VERSION`, `INTEL_GPU_DEVICE`, `INTEL_GPU_DRIVER`, `METAL` |
| Zugang | Probe 3.3.0 ([Abschnitt 11.8](#118-die-zugangsangaben-der-probe-330)): `SSH_SERVER` (`openssh`, `dropbear`, `other`, `none`), `SSH_SERVER_VERSION`, `SSH_SERVER_SOURCE` (`socket`, `process`, `service`, `binary`), `SSH_SERVERS_INSTALLED`, `SUDO` (`root`, `nopasswd`, `password`, `absent`, `other`), `SSH_KEYGEN` (`openssh`, `none`), `SSH_KEYGEN_VERSION`, `PACKAGE_MANAGER` (`apt`, `dnf`, `zypper`, `pacman`, `apk`, `other`), `DROPBEAR_PACKAGES` (eine Liste aus `dropbear`, `dropbear-bin`, `dropbear-run`, `dropbear-initramfs`, `dropbear-openrc`); dazu `INIT_SYSTEM` oben |
| Werkzeuge | `TOOL_CC`, `TOOL_CXX` (`gcc-12.2.0`, `clang-18.1.3`), `TOOL_CLANG`, `TOOL_MSVC`, `TOOL_CMAKE`, `TOOL_NINJA`, `TOOL_MAKE`, `TOOL_GIT`, `TOOL_CCACHE`, `TOOL_NVCC`, `TOOL_GLSLC`, `TOOL_HIPCONFIG`, `TOOL_DOCKER`, `TOOL_PYTHON`: nur Versionen, nie Pfade |

Nicht in einem Profil: der Hostname, Serien- oder Teilenummern (auch nicht die RAM-Teilenummern je Steckplatz der
heutigen Windows-Probe), Netz- oder Cloud-Daten. Abgeleitete Werte wie CMake-Optionen stehen auch nicht in der Probe:
Das Framework berechnet sie aus dem Profil, sodass ein Profil von einem Rechner ohne Netz gültig bleibt.

### 11.3 Wie das Framework ein Profil prüft

Profile kommen von Geräten oder werden von Hand mitgebracht, darum behandelt der Parser sie als nicht
vertrauenswürdig:

- Eine Datei in Schema 2 wird als Ganzes abgelehnt, wenn ein Schlüssel doppelt vorkommt, ein Wert leer ist, länger als
  4096 Zeichen ist, ein Steuerzeichen enthält oder nicht zur Prüfung des Schlüssels passt (eine feste Liste, ein
  Zahlenbereich oder ein Muster), oder wenn ein Pflichtschlüssel oder ein `ON`/`OFF`-Schlüssel fehlt.
- Werte müssen zusammenpassen: Ein x86-Merkmal kann auf `arm64` nicht `ON` sein (ein ARM-Merkmal nicht auf `x86_64`),
  `CPU_CLUSTERS` gibt es nur auf ARM, `GPU<n>_COMPUTE_CAP` nur bei NVIDIA- und `GPU<n>_GFX_TARGET` nur bei AMD-GPUs,
  `LIBC=ucrt` nur unter Windows, `METAL=ON` nur unter macOS.
- `NPU_DEVICE` nennt nur einen Beschleuniger-Knoten (`/dev/rknpu`, `/dev/dri/renderD<N>` oder `/dev/dri/card<N>`,
  `/dev/accel/accel<N>`, `/dev/hailo<N>`, `/dev/h1x-<N>`, `/dev/h1x`, `/dev/apex_<N>`), nie eine Platte, den Speicher
  oder ein anderes Gerät, weil ein Deploy-Schritt den Wert an `docker run --device` übergeben kann; aus demselben Grund
  nennt `INTEL_GPU_DEVICE` nur `/dev/dri/renderD<N>` und `INTEL_NPU_DEVICE` nur `/dev/accel/accel<N>`.
- Die Hailo-Treiberschlüssel gibt es nur unter Linux, die Jetson-Schlüssel nur unter Linux auf `arm64`.
- Ein Schlüssel, den das Schema nicht kennt, wird verworfen; sein Wert wird nie behalten.
- Freier Text (`CPU_MODEL`, GPU-Namen, `BOARD_MODEL`) dient nur der Anzeige und erreicht nie eine Befehlszeile oder
  einen Dateinamen.

Dateien in **Schema 1** (die Ausgabe von `hardware_probe.sh` 2.4 und `.ps1` 2.5, die das Framework bis einschließlich
Release 3.0.0 mitbrachte, ohne `PROBE_SCHEMA`-Zeile) werden weiter gelesen:

- Die bekannten Schlüssel werden umgewandelt: `CPU_ARCH_TYPE` zu `ARCH`, `TRUE`/`FALSE` zu `ON`/`OFF`, `RAM_SWAP_MB`
  zu `SWAP_TOTAL_MB`, die erste GPU zu `GPU0_*`, `DOCKER_VERSION` zu `TOOL_DOCKER`. Die CPU-Merkmale einer `.sh`-Datei
  werden aus ihrer Flag-Liste abgeleitet, nicht aus ihren eigenen `SUPPORTS_*`-Zeilen übernommen; ohne Flag-Liste
  sind sie `UNKNOWN`.
- Jedes CPU-Merkmal einer `.ps1`-Datei wird `UNKNOWN`, weil dieses Skript Windows mit falschen Konstanten fragte. Ihr
  `RAM_TOTAL_MB` (die Summe der Speicherplätze) wird verworfen.
- Der Hostname, die RAM-Teilenummern und jeder andere Schlüssel ohne Bedeutung in Schema 2 werden verworfen, ohne den
  Wert zu behalten. Ein Schlüssel, der zweimal mit verschiedenen Werten vorkommt, wird verworfen, ebenso ein Wert, der
  die Prüfung nicht besteht.
- `ON`/`OFF`-Schlüssel, die die Datei nicht hat, werden `UNKNOWN` (`OFF`, wo es sie nicht geben kann, etwa NEON auf
  x86).

Das Ergebnis trägt `PROBE_CONVERTED_FROM=1` und die Warnungen `converted_from_schema_1` und `reprobe_before_build`:
Führe die Probe vor einem Build erneut aus.

### 11.4 Der Leistungsschlüssel

`HardwareProfile.perf_key()` ist ein sha256 über die Werte, die Geschwindigkeit oder Programm ändern: `OS`, `ARCH`,
`LIBC`, `CPU_VENDOR`, `CPU_MODEL`, `CPU_CLUSTERS`, jeder `SUPPORTS_*`-Schlüssel, `SOC_MODEL`, `NPU_MODEL`,
`HAILO_FAMILY`, `HAILO_ARCH` und je GPU Hersteller, PCI-ID, Compute Capability und gfx-Target. Er ist derselbe, egal welche Probe die Datei geschrieben hat und
in welcher Reihenfolge die GPUs stehen. Er ändert sich nicht mit flüchtigen Werten (freier RAM, freier VRAM, freier
Plattenplatz), dem Zeitpunkt der Probe, dem Kernel, Werkzeugversionen oder den Werten, die nur mit einem Benchmark
festgehalten werden (Betriebssystemversion, Version der C-Bibliothek, gesamter RAM, VRAM-Größe, Treiberversionen und
die Versionen der Probe 3.1.0: Größe des L2-Caches, Version der Vulkan-Instanz, OpenCL-Plattformen, die Versionen von
Hailo-Treiber, -Firmware und -Laufzeit und die Hersteller-Laufzeiten); `recorded()` liefert diese.

### 11.5 Wo Profile liegen

`ProfileStore` hält Profile im Benutzerordner (`~/.llm-framework` oder `LLM_FRAMEWORK_HOME`):

- `hardware/local.txt` für diesen Rechner;
- `hardware/devices/<Geräte-ID>.txt` für andere Rechner, daneben `<Geräte-ID>.json` für die Bezeichnung und die
  SSH-Adresse.

Eine Geräte-ID sind die ersten 16 Hex-Zeichen des sha256 über den Fingerabdruck des SSH-Hostschlüssels des Geräts:
Sie bleibt gleich, wenn sich die IP-Adresse ändert, und enthält keinen Hostnamen. Ein Profil, das ohne SSH importiert
wird, bekommt eine zufällige ID. Die Dateien gehören nur dem Benutzer (Modus 0600 in Ordnern mit Modus 0700),
flüchtige Werte werden nicht gespeichert, und gespeicherte Dateien werden beim Zurücklesen wie Probe-Dateien geprüft.
`llm-cli scan` speichert das Profil dieses Rechners als `local`, und `llm-cli scan --device` speichert das Profil
eines Geräts unter seiner ID, und `llm-cli scan --import DATEI` (oder **Import from File** in der GUI und die Importe
des Assistenten) legt die Probe-Datei eines Boards unter einer zufälligen ID ab. KI-Clients und Ditto nennen ein
gespeichertes Profil über diese Probe-ID (`local` oder die Geräte-ID; Tools `get_hardware_probe` und
`probe_local_hardware`, Ressource `lcf://probes/{probe_id}`), nie über einen Pfad. Der lokale und der SSH-Scan des
Build-Reiters der GUI schreiben die Probe-Datei weiterhin wie in [Abschnitt 3.1](#31-das-board-untersuchen)
beschrieben.

### 11.6 Die Schlüssel der Probe 3.1.0 und wie ein Modul sie nutzt

Probe 3.1.0 (`PROBE_TOOL_VERSION=3.1.0`) hat
die Schlüssel unten hinzugefügt. Jeder wird so gelesen wie die älteren Schlüssel: aus einer Datei, einem
sysfs-Eintrag oder einem Hersteller-Werkzeug, das schon auf dem Rechner ist, mit fester Argumentliste, leerer
Standardeingabe und Zeitlimit; nichts wird installiert, nichts läuft mit sudo. Ein Schlüssel, dessen Hardware oder
Software fehlt, wird ohne Warnung weggelassen; ein Wert, der da ist, aber nicht gelesen werden kann, wird mit einem
Code in `PROBE_WARNINGS` weggelassen ([Abschnitt 11.1](#111-format-schema-2)). Keiner von ihnen ist Pflicht oder ein
`ON`/`OFF`-Schlüssel, darum wird eine Datei der Probe 3.0.0, der sie fehlen, gelesen, wie sie ist.

| Schlüssel | Was sie sagen | Gelesen aus |
|---|---|---|
| `CPU_L2_CACHE_KB` | der größte Level-2-Cache in KiB (ein Cache, den sich mehrere Kerne teilen, zählt einmal) | `/sys/devices/system/cpu/cpu*/cache/index*`, unter Windows `GetLogicalProcessorInformation`, unter macOS `sysctl hw.*l2cachesize` |
| `VULKAN_INSTANCE_VERSION` | die höchste Vulkan-Version, mit der eine Instanz angelegt werden kann (die des Loaders) | `vulkaninfo --summary`, sonst der Dateiname des Loaders `libvulkan.so.1.Y.Z` oder die Dateiversion von `vulkan-1.dll` |
| `OPENCL_PLATFORMS` | `<Name>:<OpenCL-Version>` je Plattform (`nvidia-cuda:3.0,intel-opencl-graphics:3.0`) | `clinfo` |
| `HAILO_FAMILY`, `HAILO_ARCH`, `HAILO_DEVICES`, `HAILO_INTERFACE`, `HAILO_DRIVER`, `HAILO_DRIVER_VERSION`, `HAILO_FW_VERSION`, `HAILORT_VERSION`, `HAILO_PYHAILORT_VERSION` | ein Hailo-Beschleuniger: die Familie (`hailo8` = HailoRT 4.x, `hailo1x` = HailoRT 5.x), die Architektur in der Schreibweise von `--hw-arch` des Dataflow Compilers (`hailo8`, `hailo8l`, `hailo10h`, ...), die Zahl der Geräte, die Schnittstelle (`pcie`, `usb`, `integrated`), das Kernelmodul und seine Version (Linux), die Versionen von Firmware, HailoRT (= libhailort) und pyhailort | `/sys/module/<treiber>` (nie `lsmod`), die sysfs-Klassen `hailo_chardev`, `hailo1x`, `hailo1x_integrated`, die PCI- und USB-IDs, dann `hailortcli -v`, `scan` und `fw-control identify -s <id>` (nie `--extended`; gelesen werden nur seine Zeilen zu Architektur und Firmware) |
| `JETSON_L4T_VERSION`, `JETSON_JETPACK_VERSION` | das Release von Jetson Linux (`36.4.0`) und die JetPack-Version (`6.1`) | die erste Zeile von `/etc/nv_tegra_release`, das installierte Paket `nvidia-jetpack` |
| `CUDA_TOOLKIT_VERSION`, `TENSORRT_VERSION` | das Release des CUDA-Toolkits (`12.6.3`; auch auf einem Jetson, wo `nvcc` nicht im PATH liegt) und die TensorRT-Laufzeit | `/usr/local/cuda/version.json` (sonst `version.txt`), der Dateiname `libnvinfer.so.X.Y.Z` |
| `OPENVINO_VERSION`, `INTEL_GPU_DEVICE`, `INTEL_GPU_DRIVER`, `INTEL_NPU_DEVICE` | die OpenVINO-Laufzeit, der Render-Knoten der Intel-GPU und ihr Treiber (`i915`, `xe`), der Knoten der Intel-NPU | der Dateiname `libopenvino.so.YYYY.M.P`, `/sys/class/drm/renderD*`, `/sys/class/accel/accel*` (Treiber `intel_vpu`) |
| `ROCM_GFX_TARGETS` | die gfx-Targets jedes KFD-Knotens, auch von Rechenkarten, die kein Display-Controller sind (eine AMD-Instinct-Karte hat keinen Eintrag `GPU<n>`) | `/sys/class/kfd/kfd/topology/nodes/*/properties` |

Mit ihnen kamen der Warnungscode `version_mismatch` (hailortcli verweigert die Arbeit, weil libhailort eine andere
Version hat: `HAILORT_VERSION` wird weggelassen, `scan` und `identify` laufen nicht), die Hailo-Knoten des
master-Treibers `/dev/h1x-<N>` und `/dev/h1x` in `NPU_DEVICE` und `NPU_MODEL` für einen Hailo (`hailo-8l`,
`hailo-10h`). `SUPPORTS_HAILO` ist jetzt auch `ON` für den USB-Hailo-10H, einen Eintrag einer Hailo-sysfs-Klasse und
ein Gerät, das `hailortcli scan` auflistet. Die Hailo-Schlüssel werden geschrieben, gleich welche NPU `NPU_VENDOR`
beschreibt, sodass ein Rockchip-Board mit einer Hailo-M.2-Karte beides behält. `tests/test_hardware_probe_keys.py`
führt die `.py` und die `.sh` auf den Testrechnern aus HAILO_PLAN 6.1 aus (Ausgaben von identify und scan in
`tests/fixtures/hardware_probe/hailo/`) und vergleicht sie.

**In einem Stage-Modul.** Die config-Stage liest das Profil des Boards in `HW_CONFIG` (nur Schlüssel aus `A-Z`, `0-9`
und `_`; [Abschnitt 6](#6-die-stufen-des-builds)). Nutze einen Schlüssel nur, wenn er da ist, und wenn das Modul ihn
braucht, lehne mit dem Grund ab, bevor etwas Langsames läuft:

```bash
# config_module.sh eines Hailo-Targets (eine Skizze): HailoRT-Linie und Architektur kommen aus der Probe des Boards
case "${HW_CONFIG[HAILO_FAMILY]:-}" in
    hailo8)  HAILORT_LINE=4 ;;   # HailoRT 4.x (Branch hailo8): Hailo-8, -8L, -8R
    hailo1x) HAILORT_LINE=5 ;;   # HailoRT 5.x (Branch master): Hailo-10H, Hailo-15
    *) die "The board's probe names no Hailo family (SUPPORTS_HAILO=${HW_CONFIG[SUPPORTS_HAILO]:-UNKNOWN}): probe the board with its Hailo driver loaded and hailortcli installed." ;;
esac
HW_ARCH="${HW_CONFIG[HAILO_ARCH]:-}"   # --hw-arch des Dataflow Compilers (hailo8, hailo8l, hailo10h, ...)
```

- Ein Hailo-Target baut HailoRT genau in der Version von `HAILO_DRIVER_VERSION`; Treiber, Firmware und HailoRT eines
  Boards müssen dasselbe Release sein. Die Probe meldet die Versionen nur; sie zu vergleichen ist Aufgabe des
  Preflights und des Deploys.
- Ein Target für einen NVIDIA Jetson vergleicht das L4T-Release seines Basis-Images mit `JETSON_L4T_VERSION` (ein
  Board auf einem anderen Haupt-Release lehnt es ab) und sein CUDA mit `CUDA_TOOLKIT_VERSION`; ein CUDA-Target für den
  Desktop liest außerdem `NVIDIA_DRIVER_CUDA_MAX` (was der Treiber ausführen kann) und `GPU<n>_COMPUTE_CAP`. Ein
  TensorRT-Target liest `TENSORRT_VERSION`.
- Ein OpenVINO-Target liest `OPENVINO_VERSION`; sein GPU-Plugin braucht den Knoten `INTEL_GPU_DEVICE`, sein NPU-Plugin
  den Knoten `INTEL_NPU_DEVICE` (beide werden wie `NPU_DEVICE` darauf geprüft, nur Beschleuniger-Knoten zu nennen).
- Ein ROCm-Target nimmt die gfx-Targets eines HIP-Builds aus `ROCM_GFX_TARGETS` (und `ROCM_VERSION`).
- Ein OpenCL- oder Vulkan-Backend liest `OPENCL_PLATFORMS` und `VULKAN_INSTANCE_VERSION`.

**Im Framework.** Python-Code liest die Schlüssel aus einem `HardwareProfile` (`profile.get("CUDA_TOOLKIT_VERSION")`).
Die Hailo-Fakten kommen als ein typisierter Wert: `profile.hailo()` liefert ein `HailoFacts` mit `present`, `family`,
`arch`, `devices`, `interface`, `driver`, `driver_version`, `firmware_version`, `hailort_version`,
`pyhailort_version`, `version_mismatch` und den abgeleiteten `model` (`hailo-8l`) und `hailort_line` (`4` oder `5`);
ein Profil ohne Hailo-Schlüssel liefert `present=False` und überall sonst `None`. `llm-cli scan` zeigt diese Fakten
in einer Zeile „Hailo:“.

### 11.7 Die CPU-Fähigkeiten der Probe 3.2.0 und der eine Planer

Die Probe 3.2.0 (`PROBE_TOOL_VERSION=3.2.0`) schreibt für jede CPU-Fähigkeit, die das festgelegte llama.cpp nutzen
kann, einen Schlüssel, auch auf den Systemen, die das Build-Rezept noch nicht plant: RISC-V (die `isa`-Zeile von
`/proc/cpuinfo`: `SUPPORTS_RVV`, `SUPPORTS_RV_ZFH`, `SUPPORTS_RV_ZVFH`, `SUPPORTS_RV_ZICBOP`,
`SUPPORTS_RV_ZIHINTPAUSE`, `SUPPORTS_RV_ZVFBFWMA`, `SUPPORTS_RV_ZBA`, `SUPPORTS_XTHEADVECTOR`), LoongArch
(`SUPPORTS_LSX`, `SUPPORTS_LASX`), POWER (`SUPPORTS_VSX`, `POWER_CPU_TYPE` aus der `cpu`-Zeile) und s390x
(`SUPPORTS_VXE`, `SUPPORTS_VXE2`, `SUPPORTS_NNPA`). Unter Linux ergänzen die HWCAP-Bits des Kernels
(`/proc/self/auxv`), was `/proc/cpuinfo` nicht nennt; die Bits stehen in `tables.hwcap_bits` des Schemas. Jeder
Schlüssel ist `ON`/`OFF`/`UNKNOWN` wie die x86- und ARM-Schlüssel, `OFF` auf einem anderen System. Einer Datei einer
älteren Probe fehlen sie: Sie wird mit ihnen als `OFF` außerhalb ihres Systems und `UNKNOWN` auf ihm gelesen, und die
Hinweise des Profils sagen `probe_again:<SCHLÜSSEL>`; eine Datei, die 3.2.0 sagt und einen nicht hat, wird abgelehnt.

**Der eine Planer.** Nur das Build-Rezept (`orchestrator/runtime/build/recipe.py`) macht aus diesen Schlüsseln
GGML-Optionen und Compiler-Flags: `arm_plan` für aarch64 (`armv8.2-a` plus `+dotprod +fp16 +sve +i8mm +sve2 +sme` in
der Reihenfolge von ggml für die Fähigkeiten, die `ON` sind, `armv8-a` ohne eine; ein Tag nur mit dem, auf dem er
aufbaut: `+fp16` für `+sve`, `+dotprod` für `+i8mm`, `+sve` für `+sve2`, `+sve2` für `+sme`; `+sme` nur mit
GCC 14 oder Clang 18), `_x86_options` für x86_64. `orchestrator/runtime/build/ggml_cpu_options.py` führt jede CPU-Option des
festgelegten llama.cpp mit dem Probe-Schlüssel, den sie braucht, und ob das Rezept sie plant oder warum es das nicht
kann (zum Beispiel `+bf16` auf ARM, für das die Festlegung keinen Kernel hat). Der Plan hält `cpu_features` fest
(`used`, und `unusable` mit dem Grund), und `llm-cli runtime device plan`, das Board-Fenster und das `MANIFEST.json`
des Board-Pakets (`hardware.cpu_features`) zeigen sie.

**In einem Target-Paket.** Eine Config-Stufe plant nie eigene CPU-Flags und leitet nie `-mcpu` aus dem Namen des
Kerns ab; sie bildet das Rezept nach. Das Rockchip-Target und die Vorlage tragen dieselben Funktionen
(`plan_arm_cpu`, `plan_x86_cpu` in `modules/config_module.sh`), die `ARM_CFLAGS`, `ARM_CMAKE_FLAGS`
(`-DGGML_CPU_ARM_ARCH=...`), `CPU_FEATURES_USED` und `CPU_FEATURES_UNUSABLE` setzen; lass sie, wie sie sind, und
`tests/test_target_stage.py` führt sie an denselben Profilen gegen das Rezept aus. Ein Board eines Systems, das das
Rezept noch nicht plant (riscv64, loongarch64, ppc64le, s390x), wird abgelehnt, und die Ablehnung nennt die
Fähigkeiten, die seine Probe fand. Wenn sich die Festlegung von llama.cpp bewegt, vergleicht
`tests/test_cpu_feature_coverage.py` das Verzeichnis mit Auszügen ihrer CMake-Dateien
(`tests/fixtures/llama_cpp/<Tag>/`): Ersetze die Auszüge und trage jede neue Option ins Verzeichnis ein, geplant oder
mit dem Grund, warum sie nicht nutzbar ist.

### 11.8 Die Zugangsangaben der Probe 3.3.0

Die Probe 3.3.0 (`PROBE_TOOL_VERSION=3.3.0`) hält fest, wie das Framework eine Maschine erreicht und auf ihr
installiert (die Gruppe `access` des Schemas). Die meisten privaten DietPi-Boards laufen mit Dropbear statt OpenSSH,
und viele haben kein sudo ohne Passwort; deshalb nimmt die Kopplung ihre Schutzstufe aus diesen Angaben, und ein
Board-Installer leitet seinen Plan daraus ab (zum Beispiel OpenSSH als Abhängigkeit, mit der eigenen
Paketverwaltung des Boards; unter DietPi ist das apt).

| Schlüssel | Werte und wie sie gelesen werden |
|---|---|
| `SSH_SERVER` | `openssh`, `dropbear`, `other`, `none`. Der erste Treffer: das Programm, dem der lauschende Socket von TCP-Port 22 gehört (lesbar für die eigenen Prozesse der Probe, als root für alle), die laufenden Prozesse, ein aktivierter Dienst-Eintrag (systemd, OpenRC, sysvinit), ein installiertes Programm. Ein Programm, das ein Link ist, zählt als das Programm, auf das er zeigt, und ein gleichnamiger Prozess als dieses Programm (ein Dropbear hinter `/usr/sbin/sshd` ist `dropbear`). Mehrere auf einer Stufe: `dropbear` vor `openssh` (OpenSSH-Schlüsseloptionen würden ein Dropbear-Board stören; umgekehrt kostet es nur Schutz) |
| `SSH_SERVER_SOURCE` | die Stufe, die ihn fand: `socket`, `process`, `service`, `binary` |
| `SSH_SERVER_VERSION`, `SSH_SERVERS_INSTALLED` | die Version, die der Server mit `-V` ausgibt (OpenSSH `9.2`, Dropbear `2022.83`); die Server, deren Programm auf der Maschine liegt |
| `SUDO` | `root` (die Probe lief als root aus einer echten root-Anmeldung; als root über sudo oder doas gestartet, ist es die Angabe des aufrufenden Kontos: dieselbe Prüfung als dieses Konto, `password`, wenn sie nicht prüfbar ist), `absent`, `nopasswd` (`sudo -k -n true` klappte), `password` (sudo will ein Passwort oder erlaubt das Konto nicht), `other` (Windows). `-n` fragt nie und liest nie ein Passwort, und `-k` übergeht im Terminal zwischengespeicherte Anmeldedaten (ein vor einer Minute getipptes Passwort ist keine NOPASSWD-Regel); sonst fragt die Probe sudo nichts. Die Prüfung kann eine Zeile im Anmeldeprotokoll des Boards hinterlassen |
| `SSH_KEYGEN`, `SSH_KEYGEN_VERSION` | `openssh` oder `none`, und die Version des OpenSSH-Clients daneben (`ssh -V`); Signaturen (`ssh-keygen -Y sign`/`-Y verify`) brauchen 8.1 oder neuer |
| `PACKAGE_MANAGER` | `apt`, `dnf`, `zypper`, `pacman`, `apk` oder `other` (fehlt, wenn keiner gefunden wird) |
| `DROPBEAR_PACKAGES` | Linux: die installierten Pakete, die Dropbear bereitstellen, durch Komma getrennt in fester Reihenfolge (`dropbear`, `dropbear-bin`, `dropbear-run`, `dropbear-initramfs`, `dropbear-openrc`; nichts anderes wird angenommen). Gefragt wird ohne root das erste Abfrageprogramm der Tabelle `dropbear_package_queries`: `dpkg-query -W` (eine Zeile, die auf ` installed` endet, zählt), `pacman -Qq`, `apk info -e`, `rpm -q`. Fehlt, wenn keines installiert ist oder kein Abfrageprogramm da ist. Die Kopplung fragt das Board noch einmal dasselbe, bevor der Wechsel zu OpenSSH sie entfernt (nie `dropbear-initramfs`). Eine Datei einer früheren Probe 3.3.0 mit `DIETPI_SOFTWARE` bleibt lesbar: Dieser Schlüssel wird verworfen und nicht beachtet |

Jeder Wert ist ein festes Wort oder eine Version: Kein Pfad, Host-Name oder Kontoname wird geschrieben, und die Probe
nutzt kein Netz. Die Tabellen des Schemas (`ssh_server_names`, `ssh_server_binaries`, `ssh_server_services`,
`sudo_paths`, `ssh_keygen_paths`, `ssh_client_paths`, `package_managers`, `dropbear_package_queries`,
`dropbear_packages`) nennen die festen
Pfade und Namen, auf die die Probe schaut; die .py und die .sh tragen Kopien, und ein Test vergleicht sie.

**Im Code.** `HardwareProfile.access()` gibt die Angaben als einen typisierten Datensatz (`AccessFacts`) zurück, mit
den abgeleiteten Antworten `sudo_present`, `sudo_without_password` und `keygen_signatures` (`None`, wo die Probe es
nicht sagen konnte); für ein Profil einer Probe vor 3.3.0, die nie nachsah, gibt sie `None` zurück. `llm-cli scan`
zeigt sie in einer Zeile `Access:`, der Scan im Builder-Tab schreibt dieselbe Zeile ins Protokoll, und das MCP-Tool
`get_hardware_probe` gibt sie als `access` zurück. Eine Datei einer älteren Probe bleibt lesbar; lass die Probe auf
dem Board noch einmal laufen, um die Angaben zu bekommen.

### 11.9 Der Kopplungsblock der Probe 3.4.0

Probe 3.4.0 (`PROBE_TOOL_VERSION=3.4.0`) bringt die Gruppe `pairing`, geschrieben nur, wenn die Probe aus einem Probe-Kit mit Kopplung lief (der Ordner `llmcf-pairing` neben dem Skript, oder `--pair-kit ORDNER`; `--no-pair` schaltet sie ab; `--pair-account NAME` nennt das Board-Konto, wenn sudo oder doas es nicht tut: `SUDO_USER`, sonst `DOAS_USER`) oder mit Code koppelte (`--pair-code`: der Inhalt, den das Framework geschickt hat, wird als Kopplungsordner eines Kits geschrieben und derselbe Schritt läuft; `PAIR_NONCE` ist dann die eigene Einmal-Zahl der Code-Kopplung, und das Framework zählt den importierten Block als schon gekoppelt). Ihre Stabilität ist `pairing`: Der Import liest sie, um die Kopplung abzuschließen, und der Profilspeicher behält sie nie, eine KI sieht sie also nie.

| Schlüssel | Werte |
|---|---|
| `PAIR_STATE` | `installed` (der Root-Schritt des Kits antwortete `root-board=installed`), `failed` (er lehnte ab; `PAIR_REASON` sagt warum; `not-heard`: mit Code gekoppelt, der Schritt lief durch, aber das Framework hat die Kopplung nicht bestätigt) oder `skipped` (`not-root`: kein sudo; `account`: kein Board-Konto; `no-host-keys`; `no-kit`; `opted-out`: ein ohne Kopplung neu geschriebenes Kit; `windows` aus der `.ps1`) |
| `PAIR_REASON` | ein Wort (`^[a-z][a-z-]{0,23}$`), nur mit `skipped` oder `failed` |
| `PAIR_NONCE` | die Einmal-Zahl des Kits (32 Hex-Zeichen), nur mit `installed` |
| `PAIR_HOSTKEY_ED25519`, `PAIR_HOSTKEY_ECDSA`, `PAIR_HOSTKEY_RSA` | der SHA256-Fingerabdruck von `/etc/ssh/ssh_host_<Typ>_key.pub`, wie `ssh-keygen -lf` ihn zeigt, nur mit `installed`; der Kommentar der Schlüsselzeile kommt nie ins Ergebnis |

Eine Datei einer älteren Probe hat diese Schlüssel nicht und bleibt lesbar (`PairingResult.from_profile` gibt `None`). Im Code: `orchestrator/remote/pairing.py` `PairingResult` prüft den Block, `complete_pairing` schließt ihn ab.

### 11.10 ARM-Boards ohne Device Tree (Probe 3.5.0)

Ein ARM-Board, dessen Firmware Linux mit ACPI startet (zum Beispiel die CIX-P1-Boards), hat keinen Device Tree. Die
Probe 3.5.0 (`PROBE_TOOL_VERSION=3.5.0`) liest dieselben Schlüssel dann anderswo; eine ältere Probe ließ sie weg, ohne
es zu sagen. Lies ein solches Board also neu aus.

| Schlüssel | Ohne Device Tree |
|---|---|
| `SOC_VENDOR`, `SOC_MODEL` | die vorhandenen ACPI-Geräte in `/sys/bus/acpi/devices`, verglichen mit der Tabelle `acpi_socs` des Schemas (`CIXH4000` und `CIXH5000`: `cix`, `sky1`, der Wert, den der Device Tree gibt). Kein Gerät der Tabelle: weggelassen mit der Warnung `not_determined:SOC_MODEL` |
| `BOARD_MODEL` | SMBIOS: `/sys/class/dmi/id/board_name`, sonst `product_name`; Platzhalter wie `Default string` zählen nicht, Seriennummern und UUIDs werden nie gelesen |
| `GPU<N>_*` | die Mali-GPU des CIX P1 über ihr ACPI-Gerät, `GPU<N>_SOURCE=acpi` |
| `NPU_VENDOR`, `NPU_MODEL`, `NPU_DEVICE` | die NPU des CIX P1 (`cix`, `zhouyi-z3`, `/dev/aipu`), auch mit Device Tree. Ohne ihren Treiber bleiben Hersteller und Modell, `NPU_DEVICE` fehlt, und in `PROBE_WARNINGS` steht `no_driver:NPU_DEVICE` |

Mali-GPUs werden auch in den `soc`-Knoten des Device Tree gefunden, wo manche Hersteller sie ablegen, und `SUPPORTS_MX3`
richtet sich nach den eigenen Kennungen von MemryX (PCI `1fe9`, USB `38e0`).

### 11.11 Die Versionen von Rockchips Laufzeiten (Probe 3.6.0)

Auf einem Board mit Rockchip-NPU schreibt die Probe 3.6.0 (`PROBE_TOOL_VERSION=3.6.0`) `RKLLM_RUNTIME_VERSION` und
`RKNN_RUNTIME_VERSION`. Sie liest sie aus dem Text in der ersten `librkllmrt.so` und `librknnrt.so` der Ordner, die der
Loader durchsucht, und lädt die Bibliothek nie. Eine Bibliothek, die keine Version nennt (`librkllmrt` 1.0), fehlt mit
`not_determined:RKLLM_RUNTIME_VERSION`; eine Bibliothek in einem anderen Ordner, zum Beispiel in einem Programm, wird
nicht gefunden. Ältere Proben schrieben die zwei Schlüssel nie: Lies ein solches Board neu aus. Die Prüfung vor dem
Build und das [Deployment](Features_DE.md#übertragen-auf-das-board-deployment)
nutzen sie.

## 12. Bausteine für das Bündel

Das Board-Bündel (Deploy-Weg 3, [Funktionen](Features_DE.md#das-board-bündel)) entsteht aus Bausteinen. Ein Baustein
ist ein Ordner mit genau zwei Dateien: `block.yml` (Schema `llmcf-bundle-block/1`) und seiner Anleitung `README.md`.
Sonst ist nichts im Ordner erlaubt (kein Skript, kein Programm): Auf dem Board läuft der eine signierte Installer des
Bündels, der die geprüften Werte des Bausteins als Daten liest.

### 12.1 Woher Bausteine kommen

| Woher | Vertrauensstufe | Im privaten Modus | Im Enterprise-Modus |
|---|---|---|---|
| Die eigenen Bausteine des Frameworks (`orchestrator/runtime/bundle/blocks/`) | `framework` | ja | ja |
| Aus dem signierten Community-Index installiert (Community Hub, `llm-cli zoo install`) | `indexed` | ja | ja |
| Ein Baustein-Paket aus einer Datei, von seinem Autor signiert | `signed` | ja, mit Hinweis | nein |
| Dein eigener Baustein in `community/blocks/` (nie signiert) | `own` | erst nach deinem Ja | nein |

Ein installierter Baustein gilt nur als indexed oder signed, solange er genau so ist, wie er installiert wurde; ein
Baustein, den du danach geändert hast, zählt als dein eigener. Einen Baustein, den der signierte Index widerrufen hat,
listet das Framework mit Hinweis und verwendet ihn nie.

Deinen eigenen Baustein legst du mit **Boards > Board-Bündel... > Neuer Baustein...** an oder mit `llm-cli bundle
block new ID --kind ART --title TEXT [--from BAUSTEIN]` (ausgehend von einem Baustein des Frameworks übernimmt er
dessen Variablen, Dateien und Start), oder du lässt das Framework einen aus einem Modell vorschlagen (12.8).

### 12.2 block.yml

```yaml
schema: llmcf-bundle-block/1
id: stt-mine                # Kleinbuchstaben, Ziffern, '.', '_', '-'; der Ordner trägt denselben Namen
version: 1.0.0              # MAJOR.MINOR.PATCH
kind: stt                   # llm, stt, tts, vision, gateway, harness oder eine eigene Art (detect, ...)
title: Meine Spracherkennung
status: ready               # ready, oder template (mit Anleitung gelistet, nie gebaut)
summary: Der Server von whisper.cpp mit einem ggml-Modell, auf 127.0.0.1.
variables:
  - {name: port, type: port, default: 8090, help: "Loopback-Port"}
  - {name: threads, type: threads, default: 0}
  - {name: language, type: choice, default: auto, choices: [auto, en, de]}
  - {name: autostart, type: bool, default: false, help: "Beim Booten starten (Root-Aktionen über llmcf-install)"}
  - {name: user, type: user, default: llmcf}
  - {name: memory_limit_mb, type: memory_mb, default: 1024}
files:
  - {role: program, from: person, name: whisper-server, mode: "0755", formats: [elf]}
  - {role: model, from: person, name: model.bin, formats: [ggml-whisper], licence: required, min_bytes: 1048576}
memory: {base_mb: 128, model_factor: 1.5}   # Grundbedarf plus Faktor mal Modellgröße
unit: true                  # mit Autostart die Root-Aktionen create_user, install_unit, set_cgroup
start:
  program: whisper-server   # eine Datei des Bausteins, oder runtime/@RUNTIME@/... für die llama.cpp-Laufzeit des Boards
  args: [--host, 127.0.0.1, --port, "{port}", -m, "@FILE:model@", -l, "{language}",
         {when: threads, args: [-t, "{threads}"]}]
```

- **Felder:** nur `schema`, `id`, `version`, `kind`, `title`, `status`, `summary`, `variables`, `files`, `start`,
  `memory`, `keygen` (das Startskript schreibt die Schlüsseldatei der Laufzeit, wie bei `llm-llama-server`), `unit`,
  `terms` (12.4), `reach` (12.7) und `notes`; ein unbekanntes Feld wird abgelehnt. block.yml ist höchstens 64 KiB groß.
- **Argumente** von `start.args` sind feste Wörter, `{variable}` (der geprüfte Wert), `@FILE:role@` (die Datei dieser
  Rolle im Ordner der Komponente) und `{when: variable, args: [...]}` (nur, wenn die Variable gesetzt ist). Ein
  Shell-Zeichen, eine unbekannte Variable oder eine unbekannte Rolle lehnt den Baustein ab.
- **Dateien:** `role` ist model, mmproj, program, runtime, config oder data; `from` ist person (eine lokale Datei, die
  die Person wählt, oder ein festgelegtes Online-Element) oder runtime (das selbst gebaute llama.cpp-Laufzeitpaket des
  Boards aus Deploy-Weg 2, oder mit `project: whisper.cpp` das festgelegte whisper.cpp; beide baut das Framework über
  seinen einen Weg des eigenen Builds; ein Baustein, dessen Paket noch nicht gebaut ist, wird mit diesem Problem
  geplant, und `bundle build` oder Bauen... bietet nach deinem Ja an, es zu bauen); `formats` aus gguf, mmproj-gguf,
  ggml-whisper, onnx, sherpa-onnx, elf, tar.gz, text
  (geprüft an den ersten Bytes der Datei, bei einem Programm die ELF-Architektur gegen die des Boards); `licence:
  required` lässt die Person die Lizenz des Modells nennen; `min_bytes` und `max_bytes` begrenzen die Größe.

### 12.3 Variablen und ihre Typen

| Typ | Nimmt | Grenzen |
|---|---|---|
| `port` | eine ganze Zahl | 1024 bis 65535; zwei Komponenten teilen nie einen Port |
| `uint` | eine ganze Zahl | 0 bis 2^31-1 |
| `threads` | eine ganze Zahl (0: das Programm entscheidet) | 0 bis 512 |
| `memory_mb` | eine ganze Zahl in MB | 16 bis 1048576 |
| `bool` | yes/no, true/false, on/off, 1/0 | |
| `user` | ein Kontoname (Kleinbuchstaben, Ziffern, '_', '.', '-'), nie root; die Vorgabe der Engines und des Gateways ist `llmcf-engine` | nie einer KI gezeigt |
| `word` | Buchstaben, Ziffern, '.', '_' und '-' (nicht mit '.' oder '-' am Anfang) | |
| `choice` | einer der `choices` | |
| `file` | ein Dateiname im Ordner der Komponente | |

`min` und `max` engen die Grenzen eines Zahlentyps ein; `required: true` macht eine Variable ohne Vorgabe nötig. Ein
Wert außerhalb seines Typs wird abgelehnt, nie maskiert: Anführungszeichen, `$(...)`, `../` und Zeilenumbrüche
erreichen das Board nie.

### 12.4 Der Abschnitt `## Models` der Anleitung

Die `README.md` jedes Bausteins hat einen Abschnitt `## Models`, der genau nennt, welche Modelle er braucht: das
Format, die Größe und den Speicher auf dem Board und die Lizenz. Die Anleitungen des Frameworks sind Beispiele:

- **Spracherkennung (`stt-whisper-cpp`):** ein ggml-whisper-Modell (`ggml-base.bin`, `ggml-small.bin`, ...; erste
  Bytes `lmgg`), Speicher etwa die Modellgröße mal 1,5 plus 128 MB, die Lizenz nennt die Person (die whisper-Modelle
  von OpenAI sind MIT); das Programm ist der eigene Build von `whisper-server` des Frameworks aus dem festgelegten
  whisper.cpp-Commit für Architektur und CPU-Merkmale des Boards (`runtime/@RUNTIME@/bin/whisper-server`). Ein
  Weckwort wird nicht angeboten: whisper.cpp hat eines nur in einem Beispiel, das SDL2 und ein Mikrofon braucht,
  nicht in seinem Server. `stt-whisper-cpp-program` behält den älteren Weg, ein selbst gewähltes `whisper-server`,
  mit einer Warnung im Plan, dass es nicht vom Framework gebaut ist.
- **Objekterkennung auf der NPU (`vision-rknn-detect`):** ein RKNN-Modell (Format `rknn`, seine ersten Bytes `RKNN`),
  vom Rockchip-Target-Modul für den SoC des Boards umgewandelt, und seine Modellkarte (Format `model-card`,
  `llmcf-model-card/1`, `<Name>.card.json` neben der `.rknn`), die das Target-Modul bei der Umwandlung schreibt oder
  die du mit dem Modell gibst. Der Plan prüft die Karte nach den eigenen Regeln der Engine und dass ihr `rknn.sha256`
  der des Modells ist; das Programm `llmcf-detect` kommt vom Framework (aarch64 mit glibc 2.31). Rockchips
  NPU-Laufzeit ist nie Teil des Bündels: `rknn_runtime` board oder pinned. Die Anleitung des Bausteins nennt Routen,
  Variablen und Arten.
- **Bilderkennung (`vision-mmproj`):** ein GGUF-Vision-Modell und sein multimodaler Projektor, die `mmproj`-GGUF-Datei
  genau dieses Modells (Format `mmproj-gguf`), gestartet vom Startskript der llama.cpp-Laufzeit mit `--mmproj`. Der
  Plan liest beide GGUF-Köpfe: ein Projektor, der kein Vision-Projektor ist oder für ein anderes Modell benannt ist,
  ist ein Problem; ein Projektor, dessen Einbettungsgröße von der des Modells abweicht, oder einer über dem Vierfachen
  der Modellgröße, ist eine Warnung. Der Speicher im Plan zählt beide Dateien. Ein Laufzeitpaket, das gebaut wurde,
  bevor sein Startskript `--mmproj` nahm, ist ein Problem, bis es neu gepackt ist (das Framework tut das aus der
  aufbewahrten Quelle).
- **Sprachausgabe (`tts-sherpa-onnx`, eine Vorlage):** der Offline-TTS-Server von sherpa-onnx für die Architektur des
  Boards und ein TTS-Modell im Aufbau, den sherpa-onnx liest (Format `sherpa-onnx`: das ONNX-Modell mit seinen Token-
  und Stimmdateien aus der Modellliste von sherpa-onnx); eine einfache ONNX-Datei von anderswo passt nicht.

**Lizenzbedingungen der Teile eines Bausteins (`terms`).** Ein Baustein, dessen Teile eigenen Bedingungen
unterliegen, listet sie, höchstens acht, jede mit `part`, `licence`, `free` (true für eine freie Lizenz) und `text`
(höchstens 4000 Zeichen, vollständig gezeigt):

```yaml
terms:
  - {part: eSpeak NG, licence: GPL-3.0-or-later, free: true, text: "..."}
```

Der Plan, `bundle build` und Bauen... zeigen die Bedingungen jedes Bausteins vollständig und fragen, bevor etwas vom
Baustein gebaut, gesendet oder geholt wird („Nein“ als Vorgabe; auf der Kommandozeile auch `--accept-terms BAUSTEIN`,
das den mit `bundle plan` gezeigten Text annimmt). Die Annahme ist an den sha256 des Textes gebunden: Ein geänderter
Text wird neu gefragt. Ein Baustein mit einer nicht freien Bedingung ist ein Opt-in: nie Teil einer Vorlage. Die
Opt-in-Vorlagen des Frameworks sind `stt-nemo-sherpa` (Sprachmodelle von NVIDIA NeMo) und `stt-kws-gigaspeech` (ein
Weckwort-Modell, trainiert auf GigaSpeech); `tts-sherpa-onnx` nennt onnxruntime (MIT) und eSpeak NG
(GPL-3.0-or-later).

### 12.5 Einen Baustein veröffentlichen

Exportiere deinen Baustein als signiertes Community-Paket der Art `block`: **Extras > Wissen > Community Hub öffnen > Exportieren...**
(Art "Ein eigener Baustein für das Board-Bundle") oder `llm-cli zoo export block ID --author NAME`. Das Paket enthält
`block.yml` und seine Anleitung, von privaten Daten bereinigt; eine Installation prüft es als Baustein, bevor es in
`community/blocks/` landet. Sobald ein Maintainer es in den signierten Index aufgenommen hat, nimmt der
Enterprise-Modus es als `indexed`.

### 12.6 Root-Aktionen und llmcf-install

Ein Baustein führt selbst nie etwas als root aus. Mit `unit: true` und eingeschalteter Autostart-Variable listet das
Manifest typisierte Root-Aktionen, und nur der Rust-Helfer `llmcf-install` des Frameworks (in `rust/llmcf-install/`)
führt sie aus:

| Aktion | Was sie tut | Ihre Felder |
|---|---|---|
| `create_user` | ein Systemkonto ohne Anmeldung, Home `/var/lib/llmcf/home/<user>` (ein vorhandenes Konto nur, wenn es ein solches Bündel-Konto ist) | `user` (nie root) |
| `install_unit` | die Unit `llmcf-<name>.service` aus einer festen Vorlage (`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`), gestartet aus einer root-eigenen Kopie des Ordners der Komponente, dann `systemctl enable --now` | `component`, `unit`, `user` |
| `set_cgroup` | das Drop-in `llmcf-cgroup.conf` mit `MemoryMax` und `CPUWeight` für eine Unit dieses Bündels | `unit`, `memory_max_mb`, `cpu_weight` |
| `place_root_file` | eine Datei der Komponente (nur `llmcf-*.conf`) als Unit-Drop-in, in `/etc/tmpfiles.d/` oder in `/etc/sysctl.d/` | `component`, `place` (`unit-dropin`, `tmpfiles`, `sysctl`), `file`, bei einem Drop-in `unit` |

Die Aktionen `remove_*` nehmen dieselben Felder und machen sie rückgängig; Deinstallieren und Zurückrollen nutzen
stattdessen das Journal.

Das Manifest prüft sie in Python und Rust nach denselben Regeln (eine gemeinsame Datei mit Testvektoren,
`tests/data/bundle_manifest_vectors.json`): Ein `install_unit` braucht einen Start, ein `set_cgroup` nennt eine Unit,
die ein `install_unit` desselben Bündels anlegt, ein `place_root_file` nennt eine Datei seiner Komponente.
llmcf-install prüft die Signatur des Manifests selbst, nur gegen den root-eigenen Signaturschlüssel des Frameworks
(`/etc/llmcf/allowed_signers`, sonst `/etc/llmcf/signing_key.pem`), liest für seine Pfade keine Umgebung, startet keine
Shell und öffnet kein Netz. Sein Journal liegt in `/var/lib/llmcf/install/<Bündel-ID>/`. Muss das Programm eines
Bausteins beim Start Dateien lesen, lege sie in den Ordner der Komponente: Die Unit läuft aus der root-eigenen Kopie
unter `/var/lib/llmcf/bundle/<Bündel-ID>/` (das Dienstkonto kann das Home des ausrollenden Kontos nicht lesen), die
auf dem Board die Größe der Komponente ein zweites Mal belegt. Jedes Konto auf dem Board darf diese Kopie lesen und
ausführen; im Ordner einer Komponente liegt deshalb nie ein Geheimnis.

### 12.7 Wie das Gateway einen Baustein erreicht (`reach`)

Das Gateway des Boards (`llmcf-gateway`) ist ein universeller Adapter: ein neues Programm braucht keine Änderung des
Gateways, nur ein Zielmodul, das es baut, und einen Baustein, dessen Abschnitt `reach` sagt, wie sein Programm
erreicht wird. Der Bündel-Generator erzeugt die Routentabelle des Gateways (`routes.json`) aus den `reach`-Abschnitten
der Bausteine, die du gewählt hast; sie geht in das signierte Bündel (der Gateway-Baustein nennt sie als seine Datei `{role: config, from: routes, name:
routes.json}`, mit ihrem sha256 im signierten Manifest) und als ein Argument `--routes` an das Gateway, und der Plan
zeigt sie Zeile für Zeile. Ein Baustein ohne `reach` behält die Routen, die seine Art immer hatte (ein
llm-Baustein die des Sprachmodells, ein Bild-Baustein die Chats mit Bildern, ein whisper-Baustein die Sprachroute);
jeder andere Baustein ohne es ist nur auf seinem eigenen Port erreichbar.

Jede Route von `reach.routes`:

| Feld | Nimmt | Vorgabe |
|---|---|---|
| `path` | den Pfad des Clients unter `/v1/` oder `/api/`, 1 bis 6 Segmente aus Kleinbuchstaben, Ziffern, `.`, `_`, `-`; `/health`, `/metrics` und alles unter `/v1/llmcf` und `/api/llmcf` gehören dem Gateway | nötig |
| `method` | `GET` oder `POST`, wie das Protokoll es erlaubt | `POST` (`GET` bei `openai-models`) |
| `protocol` | ein Adapter: `openai-chat`, `openai-completions`, `openai-models`, `openai-embeddings`, `openai-audio-transcription`, `openai-audio-speech`; oder ein generisches geprüftes Durchreichen: `http-json`, `http-multipart`, `http-sse`, `http-binary` | nötig |
| `upstream_path` | der eigene Pfad des Programms (bei whisper-server `/inference`) | der `path` |
| `max_body_kb` | die Body-Grenze, 1 bis 204800; die eigene Grenze des Gateways für das Protokoll bleibt die obere Schranke (`max_body_kb` des Gateways für JSON, `max_audio_mb` für einen Sprach-Upload) | 16384 für JSON, 204800 für einen Upload |
| `timeout_s` | die Wartezeit auf die Antwort des Programms und die längste Lücke darin, 1 bis 3600 | 900 |
| `stream` | die Antwort darf ein Event-Stream sein (eine `http-sse`-Route streamt immer; ohne es wird ein Stream mit 502 abgelehnt) | nein (`http-sse`: ja) |
| `types` | nur `http-binary`: die Magic-Typen, die der Body haben darf (jpeg, png, gif, webp, bmp, tiff, wav, flac, ogg, mp3, mp4, webm, pdf), erkannt an seinen ersten Bytes | dort nötig |
| `fields` | nur `http-multipart`: `name` jedes Felds, `file` (ja: eine Datei), die `types` einer Datei, `required` | dort nötig |
| `engine_route_key` | der kurze Name der Route in ihrem Programm (`/metrics` und `/health` sagen `<Bestandteil>.<key>`); nötig, wo zwei Routen auf dasselbe Wort enden | das letzte Wort des Pfads |
| `match` | `images`, nur auf einer `openai-chat`-Route: die Route nimmt die Chats mit Bildteilen, neben der einfachen Chat-Route eines anderen Bausteins auf demselben Pfad | keins |

Das Gateway prüft jede Anfrage an ihrer Route, bevor das Programm sie sieht: `http-json` nimmt ein JSON-Objekt;
`http-multipart` nimmt nur die erklärten Felder, jedes einmal, ein nötiges immer, eine Datei an ihrem Magic-Typ (nie
an ihrem Namen oder dem Wort des Clients), ein Textfeld von höchstens 64 KiB, und schickt dem Programm sein eigenes
Formular mit jeder Datei unter festem Namen (`<Feld>.<Typ>`); `http-binary` nimmt einen Body eines seiner Typen und
schickt ihn mit dem Medientyp dieses Typs; `http-sse` reicht den Event-Stream durch und beendet ihn, wenn das
Programm länger als `timeout_s` schweigt. Jede Route geht durch die faire Warteschlange, den Speicherwächter und den
Programm-Planer des Gateways (das Programm startet bei seiner ersten Anfrage), wird in `/metrics` für sich gezählt,
und ihr Inhalt wird nie geloggt. Der Schlüssel der Laufzeit geht nur an ein Programm, dessen Baustein einen macht
(`keygen`). Zwei Bausteine, die dieselbe Methode, denselben Pfad und dasselbe `match` wollen, lassen den Plan
scheitern.

Ein Beispiel für ein Erkennungsprogramm (ein gedachter Baustein der Art `detect`): ein Bild als Formular hinein und
die Rahmen als JSON heraus, seine Einstellungen als JSON und die Erkennungen seiner Kamera als Event-Stream:

```yaml
schema: llmcf-bundle-block/1
id: detect-yolo
version: 1.0.0
kind: detect                # eine eigene Art: ein Programm wie llm, stt und vision
title: Objekterkennung
status: ready
variables:
  - {name: port, type: port, default: 8093}
  - {name: autostart, type: bool, default: false}
  - {name: user, type: user, default: llmcf}
  - {name: memory_limit_mb, type: memory_mb, default: 512}
files:
  - {role: program, from: person, name: detect-server, formats: [elf]}
  - {role: model, from: person, name: model.bin, licence: required}
unit: true
start:
  program: detect-server
  args: [--host, 127.0.0.1, --port, "{port}", --model, "@FILE:model@"]
reach:
  port: port                # die Variable vom Typ port, auf der das Programm lauscht (Vorgabe)
  routes:
    # ein Bild als Formular hinein, die Rahmen als JSON heraus
    - path: /api/detect
      protocol: http-multipart
      upstream_path: /detect
      max_body_kb: 8192
      timeout_s: 60
      fields:
        - {name: image, file: true, types: [jpeg, png], required: true}
        - {name: threshold}            # ein Textfeld, freiwillig
    # seine Einstellungen als ein JSON-Objekt
    - {path: /api/detect/config, protocol: http-json, upstream_path: /config, max_body_kb: 16, timeout_s: 10}
    # die Erkennungen seiner Kamera als Event-Stream
    - {path: /api/detect/events, method: GET, protocol: http-sse, upstream_path: /events, timeout_s: 30}
```

Die Art ist frei: 2 bis 32 Kleinbuchstaben, Ziffern und `-`; jede Art außer `gateway` und `harness` ist ein Programm
und wird wie die anderen behandelt (sein Speicher in der Programm-Prüfung des Plans, seine Unit vom Gateway gestartet
und gestoppt, zusammen oder nacheinander). Die Regeln von `reach` und der Routentabelle sind im Framework
(`orchestrator/runtime/bundle/reach.py`) und im Gateway (`rust/llmcf-gateway/src/routes.rs`) dieselben, geprüft mit
einer Vektordatei (`tests/data/gateway_routes_vectors.json`).

### 12.8 Einen Baustein aus einem Modell vorschlagen

Statt mit einer leeren Vorlage zu beginnen, lass das Framework einen Baustein aus einem Modell vorschlagen:
**Boards > Board-Bündel... > Aus Modell vorschlagen...** oder `llm-cli bundle block propose --hf BESITZER/NAME
[--revision COMMIT]`, `--from-folder PFAD` (ein lokaler Modellordner: seine `config.json` und der Vorspann seiner
`README.md`, ohne Netz) oder `--task AUFGABE`. Die Regeln (`orchestrator/runtime/bundle/propose.py`, ohne Netz) lesen
die Hugging-Face-Pipeline-Aufgabe des Modells, seine Bibliothek, wo es keine Aufgabe hat, seine Dateien und seine
Lizenz, und schlagen vor:

| Pipeline-Aufgabe | Art | Wie das Gateway ihn erreicht (`reach`) |
|---|---|---|
| `text-generation` | `llm` | `openai-models` (GET `/v1/models`), `openai-chat` und `openai-completions`, gestreamt |
| `image-text-to-text` | `vision` | `openai-chat` mit `match: images` (die Chats mit Bildern; den einfachen Chat bringt der Baustein des Sprachmodells) |
| `feature-extraction`, `sentence-similarity` | `embed` | `openai-embeddings` |
| `automatic-speech-recognition` | `stt` | `openai-audio-transcription` |
| `text-to-speech` | `tts` | `openai-audio-speech` |
| `object-detection`, `image-classification`, `image-segmentation`, `keypoint-detection` | `detect`, `classify`, `segment`, `keypoints` | `http-multipart` unter `/api/<art>` (Feld `image`, jpeg oder png, die Antwort JSON) und die Kamera-Variante `http-sse` unter `/api/<art>/events` |
| `video-classification`, `video-text-to-text` | `video-classify`, `video-text` | `http-multipart` (Feld `video`, mp4 oder webm; `video-text` dazu ein `prompt`) und `http-sse`-Ereignisse |
| jede andere Aufgabe oder keine | das Wort der Aufgabe, sonst `custom` | eine allgemeine `http-json`-Route; der Entwurf **braucht die Person** |

Hat ein Modell keine Pipeline-Aufgabe, nennt seine Bibliothek sie: `sentence-transformers` (Embeddings),
`ultralytics` (Erkennung), `timm` (Klassifikation). Die Modelldateien bestimmen die Dateiformate (`gguf`, ein
GGUF-Projektor als `mmproj`, `ggml-whisper`, `onnx`; Gewichte in einem anderen Format: "das Zielmodul wandelt sie
um") und die Speichergrenze (die größte Modelldatei mal 1,2 plus 128 MB); die Grenzen jeder Route kommen aus
vorsichtigen Standardwerten (ein Chat 1 MB und 10 Minuten, ein Bildformular 8 MB und eine Minute, ein Audio-Upload
25 MB und 5 Minuten, ein Event-Stream 30 s ohne Ereignis). Der Entwurf ist eine Vorlage (Status `template`), deren
Programm aus dem Zielmodul kommt, das die Engine baut; er besteht immer die eigene Prüfung des Bausteinschemas.

**Die Gründe.** Jedes Feld trägt seinen Grund und woher er kommt: `task` (die Pipeline-Aufgabe), `library`,
`default` (ein vorsichtiger Standardwert der Regeln), `model files` (was die Dateien des Modells sagen) oder `needs
the person` (nichts sagt es: der eigene Pfad der Engine, ihr Programm, das Protokoll einer unbekannten Aufgabe). Für
eine Aufgabe vom Typ Erkennung (Objekterkennung, Bildklassifikation, Segmentierung, Keypoints, Videoklassifikation)
notiert der Entwurf außerdem, was die Engine wissen muss und woher es kommen soll: die Eingabegröße (die
`preprocessor_config.json` oder `config.json` des Modells), die Klassen (`config.json` `id2label` oder eine
Label-Datei; der Baustein nennt sie dann als seine `config`-Datei), die Vorverarbeitung und die Nachverarbeitung
(Schwelle, Non-Maximum-Suppression, Box- oder Maskenformat: das Zielmodul). Ein lokaler Ordner liefert auch die Zahlen,
die er enthält (80 Klassen, 640 px). Diese Hinweise kommen in die `notes` des Bausteins und in den Abschnitt
`## Models` seiner Anleitung, mit jedem Grund.

**Die Person bestätigt.** Die Regeln schlagen vor; du prüfst den Entwurf mit seinen Gründen, änderst ihn, wenn du
magst (der Prüfdialog des Fensters bearbeitet `block.yml`, die vor dem Speichern erneut geprüft wird), und schreibst
ihn: **Als eigenen Baustein speichern** im Fenster oder `--write [ORDNER]` und dein Ja an einem Terminal ("Nein" als
Vorgabe). Er ist dein eigener Baustein (Vertrauensstufe `own`), nie signiert; er bleibt eine Vorlage, bis du sein
Programm und seine Startargumente ausfüllst. Eine KI (Ditto oder ein MCP-Client, über das optionale, nur lesende
Werkzeug `propose_bundle_block`) darf denselben Entwurf lesen (die Fakten, den Baustein, die Gründe; kein Pfad dieses
Computers, kein Token) und eine Notiz geben (Grenzen, ein Hinweis zur Modellkarte), die du im Prüfdialog und in der
Ausgabe des Befehls siehst, als KI-erzeugt markiert und nie übernommen. Eine KI schreibt, speichert oder signiert nie
einen Baustein: `report_cannot_do` nennt, wo du es tust.
