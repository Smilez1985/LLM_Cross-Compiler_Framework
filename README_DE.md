Version 3.4.0 · Stand 2026-11-10

[English](README.md) · **Deutsch**

# LLM Cross-Compiler Framework

Das Framework bereitet Sprachmodelle (LLMs) so auf, dass sie auf kleinen Edge-Geräten laufen, zunächst auf
Rockchip-Boards wie dem Radxa ZERO 3W oder dem Radxa ROCK 5B. Es besteht aus einer Desktop-App (GUI), einer
Kommandozeile (`llm-cli`), einem Server, über den KI-Clients wie Claude Code, Claude Desktop oder VS Code das
Framework bedienen (MCP), und dem eingebauten Assistenten **Ditto**. Neben Ditto kannst du mit externen Coding-Agenten
chatten, die du auswählst (Claude Agent, Codex, Gemini CLI, ...), über das Agent Client Protocol; sie arbeiten nur mit
den Werkzeugen des Frameworks ([Features](docs/Features_DE.md#acp-agenten-die-du-auswählst)). Editoren wie Android
Studio, Zed und JetBrains-IDEs können den MCP-Server des Frameworks in ihren Agenten oder Ditto als ihren Agenten
nutzen: [Editoren und Agenten: Einrichtungsanleitung](docs/Editors_and_Agents_DE.md).

Diese README beschreibt den Stand des Entwicklungszweigs: Version 3.1.0 und was der [CHANGELOG](CHANGELOG_DE.md)
seitdem aufführt. Was als Nächstes kommt, steht in der [Roadmap](docs/ROADMAP_DE.md).

---

## Was macht das Framework?

Sprachmodelle werden meist für große PCs veröffentlicht: mehrere Gigabyte groß und in Formaten, mit denen ein
kleines Board nicht effizient umgehen kann. Das Framework nimmt so ein Modell und bereitet es für ein bestimmtes
Board auf:

1. **Holen:** ein Modell von [Hugging Face](https://huggingface.co/) (zum Beispiel
   `HuggingFaceTB/SmolLM2-135M-Instruct`) oder einen Ordner bzw. eine Datei von deinem Rechner.
2. **Konvertieren:** in ein Format, das das Board versteht: **GGUF** für den Prozessor (CPU, über llama.cpp),
   **RKLLM** für den KI-Beschleuniger (NPU) der Rockchip-Chips, **RKNN** für Bild- und Audiomodelle auf der NPU.
3. **Quantisieren:** die Zahlen des Modells mit weniger Bits speichern (zum Beispiel 4 statt 16). Das Modell wird
   deutlich kleiner und schneller und verliert dabei etwas Qualität.
4. **Übertragen:** das Ergebnis per SSH auf das Board kopieren und mit Prüfsummen kontrollieren.

Die Konvertierungswerkzeuge laufen in einem Docker-Container auf deinem PC; Hersteller-SDKs musst du nicht selbst
installieren. Während der Konvertierung hat der Container keinen Netzwerkzugang. Jeder Build schreibt ein Manifest
(`build_info.json`) mit den Modelldateien und ihren SHA256-Hashes sowie eine `Model_Card.md`.

Für GGUF-Modelle kann das Framework llama.cpp auch für das Board bauen und dort installieren; die Laufzeiten für
RKLLM und RKNN installierst du selbst (siehe [Das Board](#das-board)).

## Unterstützte Targets und Formate

| Target | Stand | Boards | Formate |
|---|---|---|---|
| Rockchip | offiziell | RK3566, RK3568, RK3576, RK3588 | GGUF, RKLLM, RKNN |
| NVIDIA-GPUs, AMD (Ryzen Z1 Extreme) | geplant ([Roadmap](docs/ROADMAP_DE.md)) | – | – |
| Allgemeine ARM64-CPU (`ARM64`) | offiziell | `bcm2711` (Raspberry Pi 4), `bcm2712` (Raspberry Pi 5), `bcm2837` (Raspberry Pi Zero 2 W), `sm1` (Amlogic S905X3, S905D3), `sun50i-h616`, `sun50i-h618`, `sun50i-h6` (Allwinner H616, H618, H6), `sun55i-t527`, `sun60i-a733` (Allwinner T527, A733), `rk3399` (Rockchip RK3399) | GGUF |

Andere Hardware kannst du selbst ergänzen: [docs/Module_Developer_Guide_DE.md](docs/Module_Developer_Guide_DE.md).

### Rockchip

Die Werte unten stammen aus dem Block `capabilities:` in [`targets/Rockchip/target.yml`](targets/Rockchip/target.yml).
GUI, CLI, Ditto und der MCP-Server bieten genau diese Optionen an und lehnen alles andere ab.

| Board (`--board`) | CPU | NPU | RAM (max.) | Beispiel-Boards |
|---|---|---|---|---|
| `rk3566` | 4× Cortex-A55 | 1 TOPS | 8 GB | Radxa ZERO 3W, Radxa CM3, ROCK 3C, Orange Pi 3B, CM4 |
| `rk3568` | 4× Cortex-A55 | 1 TOPS | 8 GB | ROCK 3A, Radxa E25, Banana Pi BPI-R2 Pro |
| `rk3576` | 4× Cortex-A72 + 4× Cortex-A53 | 6 TOPS | 16 GB | Radxa ROCK 4D, Orange Pi 4 Ultra, Zero 3W Pro, Banana Pi BPI-M5 Pro, BPI-CM5 Pro |
| `rk3588` | 4× Cortex-A76 + 4× Cortex-A55 | 6 TOPS | 32 GB | Radxa ROCK 5B, 5B+, 5T, 5 ITX, ROCK 5A, 5C, CM5 (RK3588S), ROCK 5C Lite, E52C, E54C (RK3582), Orange Pi 5, 5B, 5 Pro, CM5, CM5 Tablet, Tab (RK3588S), Orange Pi 5 Plus, 5 Max, 5 Ultra, 900, AI Max, Banana Pi BPI-M7, BPI-W3, BPI-M7S (RK3588S) |

Ein Board mit RK3588S ist ein `rk3588`: Seine Probe findet dieses Board, ob sein Kernel den SoC `rk3588s` (Mainline-Linux)
oder `rk3588` (Orange Pis eigener Kernel) nennt. Ein RK3582 (zwei Cortex-A76, vier Cortex-A55, eine NPU mit bis zu
5 TOPS) ist ebenfalls ein `rk3588`: Sein Device Tree nennt zuletzt den RK3588S, und Radxa gibt für RKNN und RKLLM auf
ihm die Plattform rk3588 an. Die Board-Listen nennen diese Chips als eigene Einträge, die mit dem Grund und seiner
Quelle auf `rk3588` verweisen: `rk3582`, `rk3588s` und `rk3588j` (der RK3588 für den Industrieeinsatz), im Builder
(der Tooltip des Eintrags), in `llm-cli targets boards Rockchip` (eine Hinweiszeile) und in den KI-Tools
(`variants`). Wer einen wählt, baut `rk3588`, und der Build sagt das; ein Target gibt seine eigenen Chips unter
`capabilities.variants` an.

| Format (`--format`) | Läuft auf | Eingabe | Boards | Quantisierungen | Standard |
|---|---|---|---|---|---|
| `gguf` | CPU (llama.cpp v0.6.0) | Hugging-Face-Modell | alle vier | 35 llama.cpp-Typen, z. B. `Q4_K_M`, `Q4_0`, `IQ4_NL`, `IQ4_XS`, `Q5_K_M`, `Q6_K`, `Q8_0`, `F16` | `Q4_K_M`; `Q4_0` auf rk3566/rk3568 |
| `rkllm` | NPU, Sprachmodelle (RKLLM-Toolkit 2.0.0, mit `--toolkit 1.x` 1.3.1) | Hugging-Face-Modell | rk3588, rk3576 | rk3588: `w8a8`, `w8a8_g128`, `w8a8_g256`, `w8a8_g512`, mit 2.0.0 auch `w4a8`, `w4a16` · rk3576: `w4a16`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128`, `w8a8` | `w8a8` (rk3588), `w4a16` (rk3576) |
| `rknn` | NPU, ONNX-Bild-/Audiomodelle (RKNN-Toolkit2 2.3.2) | lokale `.onnx`-Datei | alle vier | `fp16`, `i8` | `fp16` |

<details>
<summary>Alle GGUF-Quantisierungstypen</summary>

`Q4_K_M`, `Q4_0`, `IQ4_NL`, `IQ4_XS`, `Q5_K_M`, `Q6_K`, `Q8_0`, `Q4_1`, `Q5_0`, `Q5_1`, `Q2_K`, `Q2_K_S`,
`Q3_K_S`, `Q3_K_M`, `Q3_K_L`, `Q4_K_S`, `Q5_K_S`, `IQ1_S`, `IQ1_M`, `IQ2_XXS`, `IQ2_XS`, `IQ2_S`, `IQ2_M`,
`IQ3_XXS`, `IQ3_XS`, `IQ3_S`, `IQ3_M`, `TQ1_0`, `TQ2_0`, `MXFP4_MOE`, `Q1_0`, `Q2_0`, `F16`, `BF16`, `F32`

Jede Quantisierungsmethode von `llama-quantize` im gepinnten llama.cpp (außer `COPY`, das nichts
quantisiert); die Kurznamen `Q3_K`, `Q4_K` und `Q5_K` werden für `Q3_K_M`, `Q4_K_M` und `Q5_K_M` angenommen.
</details>

- **RK3566 und RK3568** werden von RKLLM nicht unterstützt; dort nimmst du GGUF. `Q4_0` und `IQ4_NL` werden für
  schnelle ARM-Kernel umgepackt.
- **Importance Matrix (IMatrix):** nur für GGUF. Sie verbessert Quantisierungen mit wenigen Bits. `IQ1_S`,
  `IQ1_M`, `IQ2_XXS`, `IQ2_XS`, `IQ2_S`, `IQ2_M`, `IQ3_XXS`, `IQ3_XS` und `Q2_K_S` setzen sie voraus
  (`llama-quantize` lehnt sie ohne ab). Für die GGUF-Typen unter 5 Bit je Gewicht ist sie vorgegeben
  (`--no-imatrix` schaltet sie für einen Build ab, die Einstellung `default_enable_imatrix` für alle). Ohne eigene
  Textdatei (`--dataset` oder die Einstellung `default_calibration_dataset`) nimmt das Framework seinen
  mitgelieferten Kalibrierungstext ([data/calibration](data/calibration/README_DE.md)).
- **Kalibrierungsdaten:** für RKLLM und RKNN optional. RKNN `i8` braucht eine Liste mit Beispieleingaben (Pfade
  relativ zur Listendatei).
- Gängige Schreibweisen werden angenommen und übersetzt, zum Beispiel `INT8` → `Q8_0` für GGUF oder `int4` →
  `w4a16` für RKLLM. Bei Board-Namen spielt Groß- und Kleinschreibung keine Rolle.

### Allgemeine ARM64-CPU (Raspberry Pi, Orange Pi, Banana Pi)

Das Target `ARM64` ([`targets/ARM64/target.yml`](targets/ARM64/target.yml)) baut GGUF-Modelle und `llama-cli` und
`llama-server` von llama.cpp für 64-Bit-ARM-Boards, die kein Hersteller-SDK brauchen. Eine Board-ID ist der SoC, den
die Hardware-Probe des Boards meldet, also findet ein geprobtes Board sein Board von selbst.

| Board (`--board`) | CPU | Build-Flags | RAM (max.) | Empfohlen, in dieser Reihenfolge | Beispiel-Boards |
|---|---|---|---|---|---|
| `bcm2711` | 4× Cortex-A72 (Armv8-A) | `-march=armv8-a` | 8 GB | `Q4_K_M`, `Q4_0`, `IQ4_XS`, `Q5_K_M` | Raspberry Pi 4 Model B, Pi 400, Compute Module 4 |
| `bcm2712` (Standard) | 4× Cortex-A76 (Armv8.2-A, Dot Product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 16 GB | `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0` | Raspberry Pi 5, Pi 500, Compute Module 5 |
| `bcm2837` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 512 MB (Pi 3: 1 GB) | `IQ4_XS`, `IQ3_M`, `IQ2_M`, `Q4_0` | Raspberry Pi Zero 2 W; Raspberry Pi 3 Model B, B+, Compute Module 3 |
| `sm1` | 4× Cortex-A55 (Armv8.2-A, Dot Product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 4 GB | `Q4_0`, `IQ4_NL`, `Q4_K_M` | Banana Pi BPI-M5, BPI-M2 Pro (Amlogic S905X3), Orange Pi 3 Plus (S905D3) |
| `sun50i-h616` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi Zero 2, 400; Orange Pi Zero 3 und Zero 2W mit Orange Pis eigenem Kernel |
| `sun50i-h618` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi Zero 3, Zero 3 Plus, Zero 2W, Banana Pi BPI-M4 Berry, BPI-M4 Zero |
| `sun60i-a733` | 2× Cortex-A76 + 6× Cortex-A55 (Armv8.2-A, Dot Product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 16 GB | `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0` | Orange Pi 4 Pro, Zero 3W, Zero 4, Radxa Cubie A7A, A7Z, A7S (Allwinner A733) |
| `sun55i-t527` | 8× Cortex-A55 (Armv8.2-A, Dot Product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 4 GB | `Q4_0`, `IQ4_NL`, `Q4_K_M` | Orange Pi 4A, Avaota A1 (Allwinner T527), Radxa Cubie A5E (A527) |
| `rk3399` | 2× Cortex-A72 + 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi 4, 4B, 4 LTS, 800, Radxa ROCK Pi 4 |
| `sun50i-h6` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 2 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi 3, 3 LTS, Lite 2, One Plus (Allwinner H6), PC 2, Prime, Zero Plus (H5), Win (A64) |

- Ein Format, `gguf`, mit denselben 35 Typen wie Rockchip; Standard ist der erste empfohlene Typ des Boards
  (`Q4_K_M`, `IQ4_XS` auf dem Zero 2 W, `Q4_0` auf dem S905X3 und dem T527).
- Allwinners eigene Kernel nennen einen Chip anders als Mainline-Linux, zum Beispiel `sun60iw2p1` für den A733 und
  `sun55iw3p1` für den T527. Das Target kennt beide Namen (`capabilities.variants`), die Probe findet das Board also mit
  beiden Kerneln. A527, A523, H5 und A64 stehen dort als eigene Einträge: Sie haben die Kerne des T527 und des H6 und
  nutzen deren Boards.
- A733 und RK3399 haben schnelle und langsame Kerne. Ohne eine Zahl startet llama.cpp einen Thread je Kern, auch auf den
  langsamen; die schnellere Wahl durch eine Messung auf dem Board zu finden, ist **geplant**
  ([Roadmap](docs/ROADMAP_DE.md)).
- Die NPUs von A733 und T527 werden nicht genutzt: GGUF-Modelle laufen auf der CPU.
- Auf den Boards mit Cortex-A76 und A55 packt llama.cpp jeden empfohlenen Typ für seine Dot-Product-Kernel um; der
  Cortex-A72 und der Cortex-A53 haben kein Dot Product, dort wird also nichts umgepackt und die Qualität je Bit
  entscheidet.
- Der Raspberry Pi Zero 2 W hat 512 MB für das System und das Modell: Die kleinsten Typen kommen zuerst, ein Modell
  um 1B liegt selbst mit 2 bis 3 Bit an der Grenze des Boards, und die Board-Messung (der Benchmark des Board-Tests)
  entscheidet den Kontext.
- Sein Profil sagt, welche Modellgrößen zu welchen Aufgaben passen (`model_sizes`, der Tooltip des Boards im Builder,
  eine Zeile von `llm-cli targets boards ARM64` und ein Fakt der Startfrage an die KI): Modelle von etwa 135M bis 360M
  Parametern laufen flüssig und passen zu eng umrissenen Aufgaben (ein Licht oder die Bewässerung über einen
  MQTT-Trigger schalten, einen Befehl erkennen, ein fester Werkzeugaufruf), nicht zu Chat oder Code-Erstellung; ab
  etwa 1B gilt die Speicherwarnung, und du entscheidest.
- Ein Profil empfiehlt, es begrenzt nie: Ein größeres Modell wird gebaut und verteilt, wenn du es willst. Nach dem
  Build nennt eine Warnung seinen Speicher gegen den des Boards (es wird auslagern und viel langsamer laufen); das
  Startskript des Boards startet ein Modell, das laut Messung nicht passt, nur mit dem Kontext, den du angibst (`-c`),
  und das Board-Bundle erst nach deinem eigenen `--accept-memory-risk` (oder dem Häkchen im Fenster Board-Bündel; nie
  eine KI).
- Orange-Pi- und Banana-Pi-Boards mit einem Rockchip-SoC sind Boards des Rockchip-Targets (siehe oben), außer
  denen mit RK3399: Dieser Chip hat keine NPU, sie sind also Boards dieses Targets. Noch nicht bedient: Boards mit
  Amlogic G12B und RISC-V-Boards.
- **Stand:** Das Target und die Profile sind aus den Daten jedes Chips und dem Build-Rezept gebaut und in den eigenen
  Tests des Frameworks getestet; keines dieser Boards ist bisher mit einem Build dieses Targets gelaufen (ein Raspberry
  Pi 4 oder 5, der Zero 2 W, die Allwinner- und Amlogic-Boards). Die gemessenen Token pro Sekunde, die die Reihenfolge
  der empfohlenen Typen bestätigen, sind **geplant** ([Roadmap](docs/ROADMAP_DE.md)); bis dahin ist ein Profil eine
  begründete Empfehlung, keine Messung.
- Jeder Build macht auch das Board-Paket mit `llama-cli` und `llama-server`, für das Board cross-gebaut: aus der
  gespeicherten Probe des Boards, wenn es eine gibt, sonst aus den CPU-Features, die jeder Chip des Boards hat.
  Installiere das 64-Bit-System des Boards (auf einem Raspberry Pi das 64-Bit-Raspberry-Pi-OS): Ein 32-Bit-System
  wird abgelehnt.
- Kein Hersteller-SDK: Die Vorabprüfung vor einem Build hat nichts vom Board zu verlangen.

---

## Voraussetzungen

**Dein PC (der „Host“)**

- Ein **x86-64-Rechner** (Intel oder AMD). Das Rockchip-Build-Image installiert die Toolkits von Rockchip als
  Pakete für x86-64-Linux.
- **Linux** mit einer der Paketverwaltungen, die der Installer nutzt: `apt` (Debian, Ubuntu, Raspberry Pi OS und
  die Systeme, die darauf aufbauen), `dnf` (Fedora, RHEL, CentOS Stream, Rocky Linux, AlmaLinux, Oracle Linux,
  Amazon Linux), `zypper` (openSUSE, SLES) oder `pacman` (Arch, Manjaro, EndeavourOS); unter Alpine richtet er
  nur Docker ein (siehe [Installation](#installation)). Oder **Windows** mit Docker Desktop.
- **Python 3.11 bis 3.14.**
- **Docker:** unter Linux Docker Engine (der Installer richtet es ein, falls es fehlt); unter Windows **Docker
  Desktop** mit **WSL-2-Backend**, installiert und gestartet, bevor du das Framework installierst.
- **Speicherplatz:** mindestens 20 GB frei für das Build-Image, heruntergeladene Modelle und Ergebnisse. Jede
  Prüfung lässt eine Reserve frei (2 GiB oder 2 % der Festplatte, je nachdem, was größer ist) neben dem, was
  laufende Builds und Downloads reserviert haben; `llm-cli mojo` warnt unter der doppelten Reserve und meldet
  darunter einen Fehler. Große Modelle brauchen während der Konvertierung das Zwei- bis Dreifache ihrer Größe.
- **Internetzugang** für die Installation, den ersten Image-Build und Modell-Downloads.

**Das Board (nur fürs Übertragen)**

- Linux mit SSH-Server, ein Benutzerkonto, mit dem du dich anmelden kannst, und die Programme `unzip` und
  `sha256sum`.

---

## Installation

### Linux

Hol dir das Repository von
[github.com/Smilez1985/LLM_Cross-Compiler_Framework](https://github.com/Smilez1985/LLM_Cross-Compiler_Framework)
(`git clone https://github.com/Smilez1985/LLM_Cross-Compiler_Framework.git` oder als ZIP-Datei herunterladen). Bis
Release 3.0.0 hieß es `llm_conversion_framework`; GitHub leitet die alte Adresse weiter. Öffne ein Terminal im
Repository-Ordner und starte:

```bash
sudo ./install.sh
```

Der Installer:

1. prüft die Internetverbindung (HTTPS zum Paketindex `pypi.org` oder zu `PIP_INDEX_URL`, wenn du einen Spiegel
   setzt; hinter einem Proxy startest du ihn mit `sudo -E`, damit `https_proxy` erhalten bleibt; eine falsche Uhr
   nennt er und stellt sie mit deinem Ja: siehe [Wenn HTTPS scheitert](#wenn-https-scheitert-eine-falsche-uhr);
   offline prüft er nichts), erkennt die
   Linux-Familie aus `/etc/os-release` (`ID`, dann `ID_LIKE`, mit derselben Tabelle wie die Hardware-Untersuchung)
   und ihre Paketverwaltung und prüft Python: Gibt es kein Python 3.11 bis 3.14, installiert er das Paket der
   Distribution (`python3`; unter RHEL 8/9 und ihren Nachbauten und unter openSUSE Leap 15, deren `python3` älter
   ist, eines mit Nummer im Namen wie `python3.12` oder `python312`). Unter SLES kommen diese aus SUSEs Python 3
   Module, das zunächst ausgeschaltet ist: Gibt es keins davon, fragt der Installer, ob er es einschaltet
   (`SUSEConnect -p sle-module-python3/<Version>/<Architektur>`, etwa `sle-module-python3/15.6/x86_64`), und
   versucht es noch einmal; ein nicht registriertes System hält mit dem Schritt der Registrierung an
   (`sudo SUSEConnect -r <Code>`). Debian und Ubuntu liefern `python3` ohne das, was eine virtuelle Umgebung braucht:
   Fehlt es, installiert der Installer nur das Paket `python3-venv` nach; offline hält er an und nennt es,
2. behält eine Container-Engine, die schon antwortet (ein Docker-Dienst, Docker Desktop oder dein eigenes rootless
   Docker: daneben wird nichts installiert, und ist dein Konto in der Gruppe `docker`, sagt der Installer, was das
   heißt, und ändert nichts; `--engine=podman` oder `--engine=docker` sagt, dass du eine andere willst, und schaltet das
   ab), und richtet nur dort eine ein, wo keine antwortet. Diese läuft mit deinen eigenen Rechten (der Standard: keine
   dauerhaften Rechte, die mehr können als nötig): **rootless Podman** aus den Paketquellen der Distribution (`podman`, dazu
   `podman-docker` für den Befehl `docker`, wo es das gibt und kein Docker installiert ist; unter Debian und Ubuntu
   auch `uidmap`, `slirp4netns` und `dbus-user-session`, unter Alpine `shadow-uidmap`), einen Sub-ID-Bereich für dein
   Konto (je 65536 IDs in `/etc/subuid` und `/etc/subgid`, nur wo du noch keinen hast; ein vorhandener Bereich
   bleibt) und Podmans Docker-kompatible Schnittstelle für deinen Benutzer (`systemctl --user enable --now
   podman.socket`). Mit `--engine=docker`, oder wo sich Podman nicht installieren lässt, stattdessen **rootless
   Docker**: Docker CE aus Dockers Repository mit dem geprüften Schlüssel (unten) samt `docker-ce-rootless-extras`,
   der Docker-Dienst mit Root-Rechten ausgeschaltet, und `dockerd-rootless-setuptool.sh install` als du; wo Docker
   dafür kein Repository veröffentlicht, kommt Podman. Eine Gruppe `docker` gibt es nicht: Das Framework findet die
   Engine ohne Root-Rechte selbst und nimmt sie lieber als einen Docker-Dienst, der als root läuft. Ist dein Konto
   schon in der Gruppe `docker`, sagt der Installer, was das heißt und wie du herauskommst (`sudo gpasswd -d BENUTZER
   docker`); er nimmt dich nie selbst heraus. Unter Podman gibt es Dockers GPU-Anfrage und BuildKit nicht
   ([Funktionen](docs/Features_DE.md#podman-statt-docker)); rootless Docker hat beides.

   **Docker als root nur, wenn du es willst:** `sudo ./install.sh --rootful` installiert Docker, falls es fehlt (die
   Wege unten), und nimmt deinen Benutzer in die Gruppe `docker` auf, nach einer Warnung: Dein Konto hat dann
   dauerhaft Rechte wie root auf diesem Rechner, auch wenn das Framework nicht läuft. Docker kommt immer über die
   Paketverwaltung des Systems und nie mit einem heruntergeladenen Skript. Jede Paketverwaltung prüft die Signaturen
   auf ihre Weise, und einem fremden Repository wird erst vertraut, wenn sein Schlüssel zu einem in `install.sh`
   festgelegten Fingerabdruck passt (ebenso für rootless Docker):
   - **Debian, Ubuntu, Raspberry Pi OS** und Systeme, die auf Ubuntu oder Debian aufbauen, etwa Linux Mint, Pop!_OS
     oder LMDE: Dockers offizielles apt-Repository (32-Bit-Raspberry-Pi-OS bekommt die armhf-Pakete von Debian, wie
     Dockers Anleitung es sagt; ein System, das auf Ubuntu oder Debian aufbaut, die Pakete der Version, auf der es
     aufbaut). Die geladene Schlüsseldatei muss genau diesen einen Schlüssel mit dem Fingerabdruck aus Dockers
     Installationsanleitung enthalten (`9DC8 5822 9FC7 DD38 854A E2D8 8D81 803C 0EBF CD88`); apt prüft danach jedes
     Paket gegen die signierten Paketlisten.
   - **Die RHEL-Familie, eine Regel:** Fedora, RHEL und CentOS Stream bekommen Docker CE aus Dockers
     rpm-Repository für ihr eigenes System, Rocky Linux, AlmaLinux, Oracle Linux und die übrigen RHEL-Nachbauten aus
     Dockers RHEL-Repository (`download.docker.com/linux/rhel/<RHEL-Version>`); dem Schlüssel wird nur mit dem
     Fingerabdruck aus Dockers Anleitung vertraut (`060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`), und dnf
     prüft die Signatur jedes Pakets. Mit `--rootful` oder `--engine=docker` kommt hier zuerst Docker CE (BuildKit, etwa für
     Hailo). Podman ist der Ersatzweg: Veröffentlicht Docker für diese Architektur oder Version nichts, ist das
     Repository nicht erreichbar, passt der Schlüssel nicht oder sagst du Nein zu dem, was dnf entfernen würde, kommt
     `podman-docker` (Podman mit dem Befehl `docker`) aus den Paketquellen der Distribution. Dann gibt es keine
     Gruppe `docker`; der Installer schaltet Podmans Docker-kompatible Schnittstelle für deinen Benutzer ein
     (`systemctl --user enable --now podman.socket`), und das Framework findet sie selbst (es setzt `DOCKER_HOST`,
     wenn kein Docker-Dienst da ist). Was unter Podman nicht geht, steht in
     [Funktionen](docs/Features_DE.md#podman-statt-docker); später wechseln: `sudo dnf remove podman-docker`, dann
     `sudo ./install.sh` erneut.
   - **Pakete, die dnf entfernen würde (die ganze RHEL-Familie):** Bevor er Docker CE installiert, lässt der
     Installer dnf in einem Probelauf, der nichts verändert, ausrechnen, was es dafür entfernen oder ersetzen müsste
     (`podman-docker`, unter RHEL 8 auch `runc`, `podman`, `buildah`, `containers-common`, ...). Er nennt genau diese
     Pakete und fragt dich; nur ein Ja entfernt sie (`dnf --allowerasing`, nie ungefragt und nie ein stiller Ersatz
     über die obsoletes eines Pakets). Ein Nein, oder kein Terminal für die Antwort, entfernt nichts, und Podman kommt
     als Ersatzweg. `./install.sh --dry-run` sagt, welchen Weg er nähme und warum. Amazon Linux und die übrigen
     Systeme, die auf Fedora aufbauen, behalten das Paket der Distribution (unten).
   - Wo Docker kein Repository veröffentlicht, das Paket der Distribution: `moby-engine` auf anderen Systemen, die
     auf Fedora aufbauen; `docker` unter Amazon Linux, unter openSUSE und SLES (unter SLES aus dem Containers Module:
     Fehlt das Paket, fragt der Installer dich, bevor er das Modul mit `SUSEConnect` einschaltet, wie beim Python 3
     Module; ein Nein oder ein nicht registriertes System hält mit dem Schritt an, den du selbst tun kannst) und unter Arch, Manjaro und EndeavourOS (mit `docker-buildx`;
     der Installer ruft nie `pacman -Sy` auf, ein Teil-Upgrade: Findet pacman ein Paket nicht, aktualisiere zuerst
     das System mit `sudo pacman -Syu`).
   - **Alpine:** `docker` aus Alpines Repository community (falls nötig in `/etc/apk/repositories` eingeschaltet).
     Das Framework selbst läuft unter Alpine (musl) nicht: Zu seinen festgelegten Python-Paketen gehört onnxruntime,
     das es nicht für musl gibt. Der Installer hält nach Docker an und verweist auf das Framework-Image, das du auf
     diesem Rechner baust ([Das Framework in einem Container](docs/Container_Setup_DE.md)); sein Build-Skript braucht
     dafür auch `git` und GNU `tar`, die Alpine nicht mitbringt (das `tar` von busybox genügt nicht), also richtet
     der Installer sie vorher ein (`apk add git tar`).
   - Auf ARMv6 (Raspberry Pi 1, Zero), wenn ein Schlüssel nicht passt, oder auf jedem anderen System (etwa Gentoo,
     Void oder NixOS) hält er an, sagt warum und verweist auf
     [Dockers Installationsanleitung](https://docs.docker.com/engine/install/); installiere Docker dann selbst und
     starte `install.sh` erneut. Auf einem solchen System installiert er auch sonst nichts: Was es braucht (siehe
     [Voraussetzungen](#voraussetzungen)), liegt bei dir.

   Mit `--rootful` nimmt er deinen Benutzer danach in die Gruppe `docker` auf und sagt, was das heißt: Wer in der
   Gruppe ist, steuert den Docker-Dienst, und der läuft als root; jedes Programm, das als dein Benutzer läuft, kann
   damit Root-Rechte auf diesem Rechner bekommen (`sudo gpasswd -d BENUTZER docker` macht es rückgängig),
3. kopiert die Dateien, die das Repository ausliefert, nach `/opt/llm-cross-compiler-framework` (Eigentümer ist dein
   Benutzer, bis das Framework dort nichts mehr schreibt: siehe [Mehrere Personen an einem
   Rechner](#mehrere-personen-an-einem-rechner); fehlt `rsync`, kommt es aus der Paketverwaltung, ebenso 7-Zip, das die Übernahme eines Harness für 7z,
   rar, iso und Disk-Images braucht: das Paket `7zip`, unter apt und dnf sonst `p7zip`; lässt es sich nicht
   installieren, geht die Installation weiter) und führt sie in `.lcf-installed-files` auf. Ein erneuter
   Aufruf aktualisiert diese Dateien und entfernt nur Dateien, die ein früherer Aufruf kopiert hat und die das
   Repository nicht mehr ausliefert; alles andere dort bleibt: deine eigenen Targets (Modul-Assistent,
   `llm-cli module create`), installierte Community-Packs, `configs/config.yml`, Builds, Cache und Modelle. Starte
   Updates im Repository-Ordner: Die Kopie von `install.sh` in `/opt` kopiert und entfernt nichts,
4. legt dort eine virtuelle Umgebung (`.venv`) mit den neuesten verträglichen Versionen an, bei jedem Lauf und jeder
   Aktualisierung: Er löst sie mit uv frisch auf, in den Bereichen aus `pyproject.toml` und nur mit Versionen, die
   seit mindestens 5 Tagen erschienen sind, prüft sie mit pip-audit, installiert sie mit ihren Hashes und prüft die
   neue Umgebung (jede Abhängigkeit und die Kernmodule des Frameworks lassen sich importieren, `llm-cli --help`
   läuft). Scheitert etwas davon (kein Netz, eine bekannte Schwachstelle, eine gescheiterte Prüfung), installiert er
   stattdessen den getesteten Stand, den das Repository mitliefert (`uv.lock`, exportiert als
   `requirements-gui.txt`: alles aus `requirements.txt` plus PySide6 für die GUI; mit `--headless` nur
   `requirements.txt`), und sagt, warum. Deine bisherige `.venv` wartet daneben, bis die neue die Prüfung bestanden
   hat; scheitert sogar der getestete Stand, kommt sie unverändert zurück, und der Installer hält an. `--offline`
   (oder `LCF_OFFLINE=1`) installiert den getesteten Stand ohne neue Auflösung, aus einem Preload (siehe
   [Ein Rechner ganz ohne Netz](#ein-rechner-ganz-ohne-netz-das-preload)). pip ist das, das mit Python kommt (es
   wird nicht aktualisiert: Das lüde es ohne Prüfsumme),
5. legt den Starter `/usr/local/bin/llm-framework` an, der die GUI aus einem Terminal startet, und trägt
   **LLM Cross-Compiler Framework** in dein Anwendungsmenü ein (dein eigener Eintrag in
   `~/.local/share/applications`, als du geschrieben; er startet ohne Terminalfenster; `llm-cli launcher` zeigt,
   repariert oder entfernt ihn),
6. richtet Dittos lokalen Modellserver ein (`llm-cli ditto runtime ensure`, als du, nie als root): standardmäßig
   direkt, in Docker, wenn du das wählst oder wenn es direkt hier nicht geht. Ist Ditto schon da, tut der Schritt
   nichts. Scheitert er, sagt der Installer warum und wird trotzdem fertig. Bevor ein Modell heruntergeladen wird,
   siehst du seine Größe und Lizenz. Siehe [Offline-Modus](#offline-modus-das-verwaltete-lokale-modell).

Den Ditto-Schritt wählst du mit `sudo ./install.sh --ditto=auto|bare-metal|docker|skip` (Standard `auto`). Für einen
unbeaufsichtigten Lauf setzt du stattdessen `LCF_DITTO` (zum Beispiel `sudo LCF_DITTO=auto ./install.sh`): Dann wird
nichts gefragt, und ein Modell unter einer freien Lizenz (etwa Apache 2.0) wird heruntergeladen, nachdem Größe und
Lizenz angezeigt wurden.

Im Ditto-Schritt kann der Installer auch eine Suchmaschine für Dittos Websuche (SearXNG) anbieten, und nur dort: Mit `--ditto=skip`
wird nicht gefragt. Er sagt, was installiert wird (etwa 200 MB in einem eigenen Ordner, kein Docker, keine Administratorrechte, sie
läuft nur während einer Suche), und fragt mit Nein als Vorgabe; ohne Terminal richtet er nichts ein. Wählen kannst du mit
`--searxng=ask|own|container|skip` (Standard `ask`; `LCF_SEARXNG` für einen unbeaufsichtigten Lauf; `container` ist nur für den, der
Docker oder Podman will). Die Websuche geht auch ohne sie, mit Such-APIs und eigenen Schlüsseln.

Der Installer fragt auch nach dem Framework-Modus: privat oder enterprise; Enter behält bei einer Aktualisierung den jetzigen Modus (die Frage zeigt ihn als Vorgabe, `[P/e]` oder `[p/E]`) und wählt bei einer neuen Installation privat. Enterprise nimmt auf einem Board nur OpenSSH mit sudo; `--mode=private|enterprise` (oder `LCF_MODE`) beantwortet das für einen unbeaufsichtigten Lauf, und später änderst du ihn unter Datei > Einstellungen... oder mit `llmcf config set framework_mode`.

Der Installer richtet unter Linux und Windows auch das Konto `llmcf` und seinen Dienst `llmcf-store` ein (nicht in
einem Container, nicht unter macOS): ein Systemkonto ohne Anmeldung, das besitzen wird, was eine KI liest und woraus
sie lernt, damit kein Programm deines eigenen Kontos es ändern kann ([Entscheidung](docs/DESIGN_DE.md#decision-round-146)).
Unter Linux ist es ein systemd-Dienst mit seinen Daten in `/var/lib/llmcf`, unter Windows ein Dienst über NSSM mit
seinen Daten in `%ProgramData%\llmcf`; Python muss dann für alle Benutzer installiert sein (so installiert es der
Installer). Danach fragt er einmal, als du, wo die Wissensbasis und Dittos Archiv liegen: Qdrant Edge (Enter, die
Vorgabe) oder ein Markdown-Vault, das du in Obsidian lesen kannst (`--knowledge-store=qdrant-edge|vault` oder
`LCF_KNOWLEDGE_STORE` für einen unbeaufsichtigten Lauf; später `llm-cli knowledge storage choose`). Gibt es schon ein
Konto `llmcf`, das nicht der Installer angelegt hat, lässt er es und seine Gruppe in Ruhe und nennt sein eigenes
`llmccf`. Ein Fehler lässt die
Installation nie scheitern: Das Framework arbeitet dann wie bisher in deinem eigenen Konto, und `llmcf mojo` sagt,
welches von beidem gilt. Der Uninstaller entfernt den Dienst immer mit der Installation und das Konto `llmcf` nach einem
eigenen Ja; die Daten in `/var/lib/llmcf` bzw. `%ProgramData%\llmcf` bleiben immer
([Entscheidung](docs/DESIGN_DE.md#decision-round-146)).

Was der Installer auf diesem Rechner täte, ohne etwas zu verändern, zeigt `./install.sh --dry-run` (ohne `sudo`):
die Familie, die Paketverwaltung, die Pakete, die Repositorys und die Fingerabdrücke der Schlüssel; er ruft
keine Paketverwaltung auf und lädt nichts. Er endet mit Exit-Code 0, wenn die Installation durchliefe, und mit 1
samt Grund, wenn sie anhielte.

Auf einem Server ohne Bildschirm lässt `sudo ./install.sh --headless` (unbeaufsichtigt: `LCF_HEADLESS=1`) die GUI
weg: Kommandozeile und MCP-Server brauchen kein Qt. `llm-framework` sagt dann, wie du die GUI später ergänzt.

Nach `--rootful` meldest du dich einmal ab und wieder an, damit die Gruppe `docker` wirkt. Danach startest du die GUI mit
`llm-framework`. `llm-cli mojo` sagt, ob die Engine rootless läuft, und nennt eine Gruppe mit Root-Wirkung, in der dein Konto ist.

### Windows

1. Vorher nichts installieren: Antwortet Docker Desktop oder eine andere Container-Engine schon, behält der Installer
   sie und installiert nichts daneben (ein Docker, das installiert ist, aber nicht läuft, bekommt den Hinweis, es zu
   starten, und kein Podman daneben). Sonst richtet er Podman ein (`winget install RedHat.Podman`) mit einer
   Podman-Maschine, standardmäßig ohne Root-Rechte (`podman machine init`, `podman machine start`, für die
   angemeldete Person). Docker Desktop nur mit `install.bat --rootful`, nach einer Warnung: Seine Gruppe
   `docker-users` gibt dem Konto dauerhaft Rechte wie ein Administrator. Ist dein Konto in `docker-users`, sagt der
   Installer das.
2. Rechtsklick auf `install.bat` und **Als Administrator ausführen** wählen.

Der Installer sucht Python (installiert Python 3.13 mit `winget`, wenn keines gefunden wird, und verlangt dann
3.11 bis 3.14), kopiert das Framework nach `C:\Program Files\LLM-Cross-Compiler-Framework`, legt dort `.venv` mit
den neuesten verträglichen Versionen an, wie unter Linux (frisch aufgelöst, mindestens 5 Tage alt, geprüft,
selbstgeprüft; sonst der getestete Stand `requirements-gui.txt`, mit der GUI; `install.bat --offline` oder
`LCF_OFFLINE=1` nimmt gleich den getesteten Stand; die bisherige `.venv` kommt zurück, wenn nichts geht) und legt eine Verknüpfung **LLM-Cross-Compiler-Framework** ins
Startmenü und, wenn du seine Frage nicht mit Nein beantwortest (`install.bat --no-desktop-shortcut` oder
`LCF_DESKTOP_SHORTCUT=0` für einen unbeaufsichtigten Lauf), auf den öffentlichen Desktop; jedes Konto des Rechners
sieht sie. Die Verknüpfungen starten die GUI mit `pythonw.exe`, also öffnet sich kein Konsolenfenster;
`start_framework.bat` im Programmordner startet sie mit Konsole, zur Fehlersuche. Findet er kein 7-Zip (`7z` oder `7zz` im PATH oder
`C:\Program Files\7-Zip\7z.exe`), installiert er es mit `winget install -e --id 7zip.7zip` für die Übernahme einer
Harness (7z, rar, iso und Disk-Images); ein Fehlschlag ist eine Warnung, die Installation geht weiter. Der Ditto-Schritt ist derselbe wie unter Linux
(`install.bat --ditto=...` oder `LCF_DITTO`); er läuft nur für die angemeldete Person. In dieser Version hat Windows
noch keinen selbst gebauten Server und keinen Docker-Modus für Ditto, also sagt der Schritt das, und die
Installation geht weiter.

Konvertierungen auf einem Windows-Host sind noch nicht geprüft (siehe [Bekannte Lücken](#bekannte-lücken)).

### Wenn HTTPS scheitert: eine falsche Uhr

Scheitert die Prüfung des Paketindex (oder das Laden von Dockers Schlüssel) am Zertifikat oder am TLS-Handshake,
vergleicht der Installer die Uhr dieses Rechners mit dem `Date`-Header des Servers (nur dafür gelesen). Eine Uhr, die
um mehr als fünf Minuten falsch geht, nennt er mit beiden Zeiten und der Behebung (`sudo timedatectl set-ntp true`;
auf einem Rechner, der auch Windows startet, `sudo timedatectl set-local-rtc 1` oder Windows auf UTC), und er bietet
an, sie für dich zu stellen (`timedatectl set-ntp true`), nur nach deinem Ja; danach prüft er noch einmal. Erst wenn
die Uhr stimmt, verweist er auf einen Proxy oder einen Spiegel. `install.bat` macht dasselbe mit dem Zeitdienst von
Windows (`w32tm /resync`).

### Ein Rechner ganz ohne Netz: das Preload

`--offline` (oder `LCF_OFFLINE=1`) versucht das Netz nie: keine HTTPS-Prüfung, keine neue Auflösung, keine
Paketverwaltung, und Dittos Laufzeit bleibt für später (`llm-cli ditto runtime import`). Die Python-Pakete kommen dann
aus einem **Preload**, einem Archiv, das auf einem Rechner mit Netz entsteht:

- Offline ohne Preload gestartet, schreibt der Installer `preload.sh` und `preload.ps1` für genau diesen Rechner
  (Plattform, Python, glibc, mit oder ohne GUI) nach `llmcf-preload-scripts/` im Repository-Ordner, sagt, was sie
  holen, und wartet auf den Pfad des Archivs. Kopiere eins der Skripte auf einen Rechner mit Netz (es braucht nur
  Python 3 mit pip, nicht das Repository), führe `sh preload.sh` oder `powershell -ExecutionPolicy Bypass -File
  preload.ps1` aus, trag das `llmcf-preload-....tar.gz` zurück (ein USB-Stick) und gib seinen Pfad ein. Ohne Terminal
  hält der Installer mit diesen Schritten an, statt zu warten.
- Oder mach es vorab im Repository auf dem Rechner mit Netz: `./preload.sh` (dieser Rechner), oder für einen anderen
  `./preload.sh --target linux-aarch64 --python 3.12 --glibc 2.36 [--headless] [--os-release DATEI]`; unter Windows
  `preload.ps1 [-Target windows-amd64] [-Python 3.13] [-Headless]`. Dann
  `sudo ./install.sh --offline --preload DATEI [--preload-sha256 HEX]` (Windows: `install.bat --offline
  --preload=DATEI`, oder `LCF_PRELOAD` für einen Pfad mit Leerzeichen).

Das Archiv enthält die Pakete des Locks für das Ziel (ein Wheel, wo es eins gibt, sonst das Quellarchiv des Pakets mit
setuptools und wheel, um es offline zu bauen), uv, die Liste der Systempakete, die der Installer dort installieren
würde (`system-packages.txt`), und `SHA256SUMS`. Der Installer lehnt ein Archiv mit einem Link, einem Pfad außerhalb
seines Ordners oder einer Datei, die nicht zu `SHA256SUMS` passt, ab, nennt eine Plattform, ein Python oder ein Lock,
das nicht passt, mit dem Befehl für ein passendes, und installiert jedes Paket gegen die Hashes des Locks selbst, ohne
Paketindex. Er gibt das sha256 des Archivs aus, damit du es mit dem vergleichst, das `preload.sh` ausgab (oder prüft es
mit `--preload-sha256`). Was er offline nicht installieren kann (Python oder rsync, wenn sie fehlen, eine
Container-Engine, 7-Zip), nennt er; eine fehlende Container-Engine oder ein fehlendes 7-Zip hält die Installation nicht
an. Mit einem eigenen Spiegel (`PIP_INDEX_URL` oder `PIP_FIND_LINKS`) braucht `--offline` kein Preload.

### Mehrere Personen an einem Rechner

Eine Installation dient allen auf dem Rechner. Startet ein anderes Konto `sudo ./install.sh` und hat die Installation
in `/opt` dieselbe Version und dieselben Dateien wie sein Repository-Ordner, kopiert der Installer nichts und baut
keine `.venv`: Er nimmt nur dieses Konto in die Gruppe `llmcf` auf (einmal ab- und wieder anmelden), legt sein eigenes
`~/.llm-framework` an und richtet die Container-Engine, den Framework-Modus und Ditto für diese Person ein. Eine andere
Version ist ein Update des gemeinsamen Teils, und die eigenen Ordner aller bleiben, wie sie sind. Der Installer hält
fest, wer installiert hat (`.lcf-installed-by`) und was (`.lcf-installed-state`). Sobald das Framework nichts mehr nach
`/opt` schreibt (ein kommendes Release), gehört der gemeinsame Teil root und ist für die Gruppe `llmcf` nur lesbar; bis
dahin bekommt ihn wie bisher das installierende Konto. Unter Windows ist der Programmordner ohnehin für jedes Konto
lesbar; ein zweites Konto bekommt keine neue Kopie, und die Verknüpfungen liegen im Startmenü und auf dem öffentlichen
Desktop. Unter Linux schreibt der Lauf des Installers jeder Person deren eigenen Eintrag im Anwendungsmenü.

### Eine Installation von vor der Umbenennung

Bis Release 3.0.0 hieß das Repository `llm_conversion_framework`, und die Installer benannten ihre Ordner und die
Desktop-Verknüpfung danach (LLM Conversion Framework). Eine solche Installation bleibt, wie sie ist: Die Installer
verändern oder löschen sie nie, sie sagen, dass es sie gibt und wie du sie entfernst.

- **Linux:** Die neue Installation kommt nach `/opt/llm-cross-compiler-framework`, und `llm-framework` startet die
  neue. Gibt es `/opt/llm-conversion-framework`, kopiert `install.sh` die Dateien von dir aus deren `configs/`, die
  die neue Installation noch nicht hat (nie über eine vorhandene Datei, nie über einen Link): die Einstellungen
  `config.yml` und eine selbst geschriebene `framework.yml`. Es nennt, was es nicht übernimmt: Builds,
  Cache und Modelle (`output/`, `cache/`, `models/`) sowie Targets oder Packs von dir unter `targets/` und
  `community/`. Kopiere, was du noch brauchst, sieh dir an, was übrig ist (`ls -la /opt/llm-conversion-framework`),
  und entferne den alten Ordner dann mit dem Uninstaller; er fragt eigens danach.
  `install.sh` schreibt außerdem in `install-manifest.json` (im Installationsordner) auf, welche Pakete es **selbst**
  installiert hat: nur die, die vorher nicht installiert waren; ein Python oder ein rsync, das schon da war, wird nie
  aufgeschrieben und nie entfernt.
- **Deinstallieren unter Linux:** `sudo ./scripts/uninstall.sh` zeigt zuerst den Installationsordner mit allem darin und
  fragt, ob er entfernt wird, mit dem Starter `/usr/local/bin/llm-framework` und deinem Menüeintrag; ohne Antwort wird
  nichts entfernt. Liegen darin Dateien, die nicht vom Installer sind (eigene Targets, Builds oder Einstellungen), nennt
  er sie, und du wählst: in einen neuen Ordner in deinem Home sichern, behalten, alles entfernen oder abbrechen. Erst
  nach deinem Ja kommen der Dienst `llmcf-store`, das Konto `llmcf` und jedes Paket, das der Installer installiert hat,
  mit einer eigenen Frage, einer Warnung und Nein als Antwort; ein Paket geht nur, wenn kein anderes es braucht
  (`dpkg -r`, `rpm -e` und `pacman -R` lehnen sonst ab). Dein Ordner `~/.llm-framework` hat eine eigene Frage, auch wenn
  die Installation bleibt: behalten, beiseitelegen oder entfernen. Die Gruppe `llmcf` geht, wenn niemand mehr darin ist.
  Die Daten in `/var/lib/llmcf` bleiben immer. `--dry-run` zeigt nur, wonach gefragt würde; was sich nicht entfernen
  ließ, steht am Ende.
- **Windows:** Die neue Installation kommt nach `C:\Program Files\LLM-Cross-Compiler-Framework` mit der Verknüpfung
  **LLM-Cross-Compiler-Framework**; die alte Verknüpfung **LLM-Conversion-Framework** startet weiter die alte
  Installation. Der Installer schreibt in `install-manifest.json` auf, was er **selbst** installiert hat: Ein Python, ein
  7-Zip oder eine Container-Engine, die schon vorher da war, wird nie aufgeschrieben und nie entfernt, weil andere
  Programme sie brauchen können. Was er installiert hat, zeigt der Uninstaller, und jedes System-Programm fragt er einzeln,
  mit Warnung und mit Nein als Antwort. Die Suchmaschine der Websuche in deinem eigenen Ordner entfernt er mit derselben
  Frage. `scripts\Uninstall-LLM-Cross-Compiler-Framework.bat` findet beide Installationen, zeigt für jede,
  was es entfernt (den Ordner mit allem darin und seine Verknüpfung), und fragt vorher; ohne Antwort wird nichts
  entfernt.
- **Dein persönlicher Ordner** `~/.llm-framework` (Windows: `%USERPROFILE%\.llm-framework`) gehört keiner der beiden
  Installationen und bleibt, wie er ist. Der Schlüssel des Tresors für Zugangsdaten liegt unter dem
  Schlüsselbund-Dienst `llm-cross-compiler-framework`; Einträge unter `llm-conversion-framework` werden nicht gelesen.
- **Über MCP verbundene KI-Apps** (Claude Code, Claude Desktop, VS Code) starten das Python der Installation, aus
  der sie eingerichtet wurden. Bevor du die alte Installation entfernst, richte sie aus der neuen ein:
  `llm-cli mcp config` mit dem Python der neuen Installation ([Schnellstart: KI-Clients über
  MCP](#schnellstart-ki-clients-über-mcp-claude-code-claude-desktop-vs-code)) oder **Sicherheit > Verbindungen zu
  KI-Apps (MCP)...**.
- **Der Framework-Container:** Ein Image, das du jetzt baust, hat seinen Programmordner unter
  `/opt/llm-cross-compiler-framework`. `make` behält einen Container von vor der Umbenennung, solange er Targets oder
  Packs von dir in `/opt/llm-conversion-framework` enthält, und führt sie auf
  ([docs/Container_Setup_DE.md](docs/Container_Setup_DE.md)).

### In einem Container (Server, NAS, Proxmox)

Kein Framework-Image wird veröffentlicht oder geladen: Du baust das Image auf deinem eigenen Computer, und es führt im
Container dieselbe Installation aus wie oben (`install.sh`), aus genau den Dateien, die das Repository ausliefert. Es
ist ohne Oberfläche (CLI und MCP-Server); die GUI ist eine ausdrückliche Option.

```bash
make build      # scripts/build_container_image.sh: prüft Docker, baut lcf-framework:local hier, zeigt, wie du es startest
make up         # startet den Container lcf-framework; deine Daten liegen im Volume lcf-data
docker exec -it lcf-framework llm-cli mojo
```

KI-Clients erreichen seinen MCP-Server über stdio (`docker exec -i lcf-framework llm-cli mcp serve`, von einem
anderen Computer per SSH zum Host). Der Container baut selbst keine Modelle (er enthält kein Docker). Einrichtung,
Tresor für Zugangsdaten, Daten, GUI und Updates: [docs/Container_Setup_DE.md](docs/Container_Setup_DE.md).

### `llm-cli` aufrufen

Die Installer legen `llm-cli` nicht in deinen PATH. Nimm das Python des Frameworks im Installationsordner:

```bash
# Linux
cd /opt/llm-cross-compiler-framework
.venv/bin/python -m orchestrator.cli --help
```

```bat
:: Windows (Eingabeaufforderung)
cd /d "C:\Program Files\LLM-Cross-Compiler-Framework"
.venv\Scripts\python.exe -m orchestrator.cli --help
```

Unter Linux kannst du dir eine Abkürzung anlegen, die aus jedem Ordner funktioniert:

```bash
alias llm-cli='PYTHONPATH=/opt/llm-cross-compiler-framework /opt/llm-cross-compiler-framework/.venv/bin/python -m orchestrator.cli'
```

In einer Entwicklungsumgebung (siehe [CONTRIBUTING_DE.md](CONTRIBUTING_DE.md)) gibt es nach `uv sync` den
Befehl `llm-cli`. Die Beispiele in dieser README verwenden `llm-cli`.

### Wo deine Dateien liegen

| Was | Wo |
|---|---|
| Programm und Python-Umgebung | Linux: `/opt/llm-cross-compiler-framework` · Windows: `C:\Program Files\LLM-Cross-Compiler-Framework` |
| Fertige Modelle | Der Ausgabeordner `~/llmcf/output` (Windows: `%USERPROFILE%\llmcf\output`), einmal festgelegt mit **File > Output Folder...** oder `llm-cli config output-folder`; in der GUI öffnet sich dort für jeden fertigen Build ein Speichern-Dialog |
| Noch nicht gespeicherte Builds, Cache, heruntergeladene Modelle, Kalibrierungsdatensätze, Logs | `output/` (der Build-Ordner des Frameworks; frühere Builds bleiben dort und werden weiter aufgelistet), `cache/`, `models/`, `datasets/` und `logs/` im persönlichen Ordner unten (Windows: `%USERPROFILE%\.llm-framework\output` und so weiter); sie entstehen, wenn sie zum ersten Mal gebraucht werden. Die Einstellungen `build_dir`, `cache_dir`, `models_dir`, `datasets_dir` und `logs_dir` legen andere Ordner fest |
| Deine eigenen Targets und installierten Community-Packs | `targets/` (Modul-Assistent, `llm-cli module create`, Ditto, KI-Apps, Target-Packs; gelesen nach den Targets, die das Framework mitliefert) und `community/` (Packs für Rezepte, Wissen und Bausteine, deine eigenen Bausteine) im persönlichen Ordner unten; die Einstellung `user_targets_dir` legt einen anderen Target-Ordner fest |
| Einstellungen (`config.yml`) | Der persönliche Ordner unten; `LLM_FRAMEWORK_CONFIG_DIR` legt einen anderen Ordner fest |
| Persönlicher Zustand: Tool-Berechtigungen, Audit-Log, SSH-Schlüssel und bekannte Geräte, MCP-Token, Chatverlauf, Eingabeverlauf, Wissensbasis, lokaler Modellserver, zwischengespeicherter Community-Index | `~/.llm-framework` (Windows: `%USERPROFILE%\.llm-framework`); `LLM_FRAMEWORK_HOME` legt einen anderen Ordner fest |
| API-Schlüssel und Tokens | verschlüsselt (AES-256-GCM) in `~/.llm-framework/secrets.store`; der Schlüssel dafür liegt im Schlüsselbund deines Betriebssystems oder dort, wo du es mit der Einstellung `secret_storage` festlegst |
| Modelle für Dittos Offline-Modus | `ditto/` im Modellordner oben (`LLM_FRAMEWORK_MODELS_DIR` legt einen anderen Ordner fest) |

Den Installationsordner teilen sich alle, die llmcf auf dem Rechner nutzen, und das Framework schreibt im Betrieb nie
hinein: Alles in der Tabelle außer dem Programm gehört dir allein. Nur ein Git-Checkout, in den dein Benutzer schreiben
darf und der direkt gestartet wird (die Arbeitskopie einer Entwicklerin oder eines Entwicklers), behält `configs/`,
`output/`, `cache/`, `models/`, `logs/`, neue Targets und `community/` wie bisher in sich. Eine frühere Version hat sie
im Installationsordner abgelegt: Beim ersten Start nach dem Update fragt die GUI, ob deine in deinen persönlichen Ordner
verschoben werden sollen (Dinge, die vielleicht einem anderen Konto gehören, in einer eigenen Frage), und die CLI nennt
`llm-cli config take-over`, das jederzeit dasselbe tut. Nichts wird überschrieben oder gelöscht.

Die Installer legen keine eigenen Datenordner an.

---

## Schnellstart: die GUI

1. **Starten:** **LLM Cross-Compiler Framework** im Anwendungsmenü unter Linux (oder `llm-framework` in einem
   Terminal), die Verknüpfung im Startmenü oder auf dem Desktop unter Windows. Trifft die GUI auf einen Fehler, den
   niemand abgefangen hat, sagt ein Dialog das, mit **Log-Ordner öffnen** und **Details kopieren** für einen
   Fehlerbericht (ohne Geheimnisse und ohne deinen Home-Ordner).
2. **Sprache:** Beim ersten Start fragt ein Dialog nach Englisch oder Deutsch. Die Wahl wird als `language`
   gespeichert.
3. **Tool-Berechtigungen („Ditto-Einrichtung“):** Lege einmal fest, was Ditto und verbundene KI-Clients selbst
   tun dürfen:

   | Kategorie | Empfohlen | Auswahl |
   |---|---|---|
   | Informationen lesen (Targets, Builds, Logs, Wissensbasis) | Erlauben | Erlauben, Fragen, Verbieten |
   | Auf diesem Rechner etwas ändern (Builds starten oder abbrechen) | Fragen | Erlauben, Fragen, Verbieten |
   | Andere Geräte erreichen oder Daten löschen | Fragen | Fragen, Verbieten (nie „Erlauben“ für die ganze Kategorie) |

   Darunter kannst du einzelne Tools abweichend einstellen. Später änderst du das unter **Tools > Tool
   Permissions (Ditto / MCP)...** oder mit `llm-cli tools permissions`.
4. **Gesundheitscheck (empfohlen):** `llm-cli mojo` prüft Python, Docker, Speicherplatz, Targets,
   Sicherheitseinstellungen, Tool-Berechtigungen und die Kalibrierungsdaten und erklärt, wie du Probleme behebst.

**Reiter „Builder“:** Hier konvertierst du ein Modell.

1. **Source Model:** eine Hugging-Face-ID oder ein lokaler Ordner bzw. eine Datei über die Ordner-Schaltfläche.
2. **Target Hardware:** das Target (Profil). **Scan / Import...** liest die Hardware eines Boards ein: eine
   Probe-Datei importieren, ein Board per SSH scannen oder diesen PC scannen.
3. **AI Optimization (Ditto):** optional. Setze den Haken bei **Enable Ditto AI Optimization**; dann schlägt
   **Ask Ditto for Config** Format, Quantisierung und Optimierung aus den Optionen des Targets vor. Dafür braucht es
   einen eingerichteten KI-Anbieter.
4. **Build Configuration:** Format, Board, Quantisierung und Optimierung. Angeboten werden nur Kombinationen, die
   das Target unterstützt. **Calibration:** Importance Matrix (GGUF) und eine Kalibrierungsdatei. **Use Host GPU
   for Build Process** reicht eine GPU in den Container durch; Rockchip-Konvertierungen brauchen das nicht.
5. **Start Build Pipeline:** Das Log erscheint rechts. Der erste Build dauert deutlich länger, weil zuerst das
   Docker-Image mit allen Toolkits gebaut wird; spätere Builds nutzen Dockers Build-Cache. **Cancel Build** stoppt
   den laufenden Build nach einer Bestätigung; in den Ausgabeordner wird dann nichts geschrieben.

Scheitert ein Build an einem bekannten Problem, zeigt ein **Self-Healing**-Dialog die Ursache und einen
Lösungsvorschlag. Nichts ändert sich, bevor du zustimmst. Selbst ausführen kann das Framework nur wenige feste
Schritte (weniger parallele Compile-Jobs nach Speichermangel, eigene Images und den Build-Cache löschen, wenn die
Platte voll ist, ein erneuter Versuch nach einem Netzwerkfehler). Vorschläge einer KI werden nur als Rat angezeigt.

**KI-Chat-Bereich rechts:** mit Ditto sprechen (siehe [Ditto](#ditto-der-eingebaute-assistent)); auch Fragen, die
auf dich warten, und was KI-Apps für dich getan haben, kommen dort an. F9 oder **Ansicht > KI-Chat-Bereich** zeigt
oder verbirgt ihn. **Reiter „Deployment“:** einen fertigen Build auf ein Board kopieren. **Reiter „Auto-Tuning“:**
messen, welche Quantisierung eines Modells die beste Qualität ergibt, die auf ein Board passt
([Features](docs/Features_DE.md#auto-tuning-die-beste-quantisierung-für-ein-board-gemessen)). **Reiter „Modelle“:**
jedes heruntergeladene Modell und jeder Build in einer Liste, mit Ordner öffnen, Build-Info…, Ausrollen…, Benchmark…
und Löschen… ([Features](docs/Features_DE.md#der-reiter-modelle-jedes-modell-und-jeder-build-in-einer-liste));
**Build > Benchmark…** misst ein Modell mit llama-bench ([Features](docs/Features_DE.md#das-benchmark-fenster)).

Menüs: **Security > Set OpenAI API Key**, **Ditto > Ditto einrichten...**, **Tools > Create Hardware
Module...** (Assistent für ein neues Target, mit „Deep Ingest“, um Dokumentation in die Wissensbasis aufzunehmen),
**Tools > Hugging Face Model Browser...** (Modelle suchen, sehen, ob sie zugangsbeschränkt sind und welche Lizenz sie
haben, einzelne Dateien wie ein GGUF in den Ordner `hf/` des Modellordners laden, geprüft wie ein Download einer KI,
mit einem Anhalten-Knopf; ein zugangsbeschränktes Modell fragt nach deinem Hugging-Face-Token; **Alte Downloads
übernehmen…** kopiert, was frühere Versionen im Hugging-Face-Cache gespeichert haben, auch im Terminal mit `llm-cli
models take-over`; im Offline-Modus lehnt der Browser sofort ab, siehe [Funktionen](docs/Features_DE.md#mcp-server)), **Tools > Community Hub öffnen** (siehe [Community-Zoo](#community-zoo)), **Tools > Tool Permissions (Ditto /
MCP)...**, **Tools > Gesprochene Ansagen** (ein oder aus) und **Tools > Eingabeverlauf löschen...** (in der
englischen Oberfläche *Open Community Hub*, *Spoken Announcements* und *Clear Input History...*)

Die Eingabefelder bieten an, was du zuletzt verwendet hast (Modelle, Targets, Boards, Datensätze, URLs, Geräte), pro
Benutzer und nie Geheimnisse: [Einzelheiten](docs/Features_DE.md#eingabeverlauf).

### Auf das Board übertragen

1. Wähle im Reiter **Deployment** einen Build. Builds werden aus ihren Manifesten aufgelistet.
2. Wähle das Profil (das Target, z. B. `Rockchip`), gib IP-Adresse und Benutzer des Boards ein und klicke auf
   **Deploy to Target**.
3. **Erste Verbindung:** Das Framework zeigt den Fingerabdruck des SSH-Host-Schlüssels des Boards. Vergleiche ihn
   mit der Ausgabe von `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` auf dem Board und bestätige. Danach gibst
   du einmal das Passwort ein: Damit wird der eigene SSH-Schlüssel des Frameworks auf dem Board hinterlegt; das
   Passwort wird nicht gespeichert. Spätere Übertragungen brauchen kein Passwort.
4. Das Framework packt Modell, Manifest, Model Card, Prüfsummen und ein `deploy.sh` in eine ZIP-Datei in
   `output/`, lädt sie in einen privaten temporären Ordner auf dem Board und führt dort `deploy.sh` aus. Das Skript
   prüft die Prüfsummen, kopiert das Modell nach `~/models` (einen anderen Ordner legst du mit `MODEL_DIR` fest)
   und löscht danach den temporären Ordner.

Lass die Docker-Option für eine einfache Modelldatei aus. Mit ihr enthält das Paket zusätzlich Container-Images;
dieser Modus ist experimentell und in dieser Version nicht geprüft, und er nimmt ein Image nur, wenn es per Digest
festgelegt ist (`name@sha256:...`) oder auf deinem Rechner gebaut wurde.

Nach einem erfolgreichen Deployment gehört das Board zu deinen **vertrauten Geräten** (`llm-cli deploy devices
list`). Ein über MCP verbundener KI-Client oder Ditto kann dann einen Build paketieren und auf dieses Board übertragen
(`list_devices`, `create_deploy_package`, `deploy_to_device`), jedes Mal erst, nachdem du eine Frage bestätigt hast,
die das Board, den Fingerabdruck seines Host-Schlüssels und den Hash des Pakets zeigt. Keine KI kann einem neuen Board
vertrauen oder einen geänderten Host-Schlüssel annehmen.

### Das ganze Board in einem Bündel

**Boards > Board-Bündel...** (oder `llm-cli bundle`) bringt einen Sprachserver und den LLM-Server als ein signiertes
Bündel auf ein Board: Du wählst eine Vorlage oder die Bausteine, ihre Variablen und Dateien, siehst dir den vollen
Plan an (jede Datei mit Quelle und Größe, die Prüfungen gegen die Untersuchung des Boards), baust es und rollst es
aus. Sein Installer auf dem Board installiert die Schritte ohne Sonderrechte einmal, zeigt ihren Status, rollt sie
zurück und deinstalliert sie; Root-Schritte wie eine Autostart-Unit laufen nur über den signierten Root-Helfer
llmcf-install des Frameworks, nach einem zweiten Ja dafür, mit einem Journal für ihr Zurückrollen und Deinstallieren.
Jedes Ausrollen fragt dich vorher. **Noch auf keinem echten Board gelaufen:** Es ist gebaut und gegen simulierte Boards
und eine simulierte NPU getestet, und sein erster Lauf auf Hardware ist geplant ([Roadmap](docs/ROADMAP_DE.md)). Details:
[Funktionen](docs/Features_DE.md#das-board-bündel).

### Das Board

Um das Modell auf dem Board auszuführen, brauchst du dort eine Laufzeitumgebung: llama.cpp (`llama-server`) für
GGUF, Rockchips RKLLM-Runtime für `.rkllm`-Dateien (RK3588/RK3576) und die RKNN-Runtime für `.rknn`-Dateien.
llama.cpp baut und installiert das Framework selbst für das Board (unten); die RKLLM- und RKNN-Runtime installierst
du selbst. Für GGUF gibt `deploy.sh` aus, wie du das Modell mit dem Startskript des Frameworks startest, wenn die
Laufzeit installiert ist, sonst, wie du sie deployst.

**Die llama.cpp-Laufzeit auf ein Board bringen** (Kommandozeile; Docker auf deinem PC für den Build):

```bash
llm-cli scan --device 192.168.1.50 --user dietpi   # das Board untersuchen (einmal, und nach einem OS-Upgrade erneut)
llm-cli device settings 192.168.1.50                # wie die Laufzeit startet (Vorgabe: das Startskript)
llm-cli device runtime build 192.168.1.50           # für dieses Board im Builder-Container cross-kompilieren
llm-cli device runtime deploy 192.168.1.50          # per SSH installieren und auf dem Board prüfen
```

- **Für das Board gebaut:** Der Bauplan kommt aus der eigenen Probe des Boards: seine Architektur und
  CPU-Merkmale (beim RK3566 `armv8.2-a+dotprod+fp16`) und seine C-Bibliothek mit Version. Der Builder-Container
  nimmt eine Basis, deren glibc (oder musl unter Alpine) nicht neuer ist als die des Boards, linkt die C++-Laufzeit
  statisch und hat beim Bauen kein Netz. `llm-cli device runtime plan` zeigt den Bauplan vorher.
- **In deinem Home installiert:** unter `~/.local/share/llm-framework/llama.cpp/` auf dem Board, nie als root und
  nie mit Dateien in `/tmp`. Der vorige Build bleibt neben dem neuen liegen. Mit der systemd-Unit liegt sie
  stattdessen im Besitz von root in `/usr/local/lib/llmcf/llama.cpp/`: Jedes Konto auf dem Board kann sie ausführen,
  keines sie ändern.
- **Auf Loopback mit Schlüssel gestartet:** `~/.local/share/llm-framework/llama.cpp/current/llama-server.sh start
  ~/models/model.gguf` startet `llama-server` auf 127.0.0.1:8080 mit dem Schlüssel aus
  `~/.config/llm-framework/llama-server.key` (auf dem Board erzeugt, nur für dich lesbar) und einer geleerten
  Umgebung; `stop`, `status` und `serve` (im Vordergrund) funktionieren genauso. Optionen wie `-c 4096` oder `-t 4`
  werden weitergereicht; Optionen, die dem Modell Werkzeuge geben, die Weboberfläche öffnen oder Loopback verlassen
  würden, werden abgelehnt.
- **Startskript oder systemd-Unit, vorher entschieden:** `llm-cli device settings GERÄT --install systemd --model
  model.gguf` wählt eine systemd-Unit, die den Server beim Booten startet, mit dem Modell in `/var/lib/llmcf/models`.
  Er läuft als `llmcf-engine`, das eigene Konto der Engines ohne Anmeldung, oder mit `--server-account person` als deins. Sie braucht systemd auf dem Board
  und deine Bestätigung, gleich an dieser Stelle, dass Deployments dort `sudo -n` ausführen dürfen; ein Deployment
  selbst fragt nie. Boards ohne systemd (OpenRC unter Alpine, SysV-Init) nutzen das Startskript.
- **Auf dem Board geprüft, bevor er genutzt wird:** Die Programme des neuen Builds laufen als das Konto des Servers: Die
  Version muss die festgelegte sein, die Geräte werden aufgelistet, und der Server muss `--tools` ablehnen.
  `--bench-model models/model.gguf` ergänzt einen kurzen `llama-bench`-Lauf; ein Modell, das keines der
  Katalogmodelle des Frameworks ist, läuft nur nach deiner Zustimmung, die ins Audit-Log geschrieben wird. Nur ein
  Build, der besteht, wird der aktive (und der der systemd-Unit); ein Build, der scheitert, wird wieder entfernt, und
  der vorige Build bleibt aktiv.

Noch nicht auf einem echten Board getestet; die GUI dafür folgt. KI-Clients erreichen dieselben Schritte über die optionalen MCP-Tools `probe_remote_device`, `deploy_device_runtime` und `run_device_benchmark`, die verborgen bleiben, bis du sie freigibst, und bei jedem Aufruf von dir bestätigt werden.

### Die Hardware des Boards untersuchen

Ein Build wird für die Hardware geplant, auf der er laufen wird, deshalb läuft die Hardware-Probe auf diesem Rechner:

```bash
llm-cli scan --device 192.168.1.50 --user rock   # ein Board per SSH (Python-Probe mit Python 3.8+, sonst Shell-Probe)
llm-cli scan                                      # dieser Rechner
```

Jeder Scan schreibt `target_hardware_config.txt` und behält das Profil in `~/.llm-framework/hardware/`. Das Profil
enthält das Betriebssystem (ID, Version, Familie wie Debian, Variante wie DietPi, Kernel, Init-System), die
Architektur, die C-Bibliothek und ihre Version (glibc oder musl), die CPU mit ihren Merkmalen und Kernclustern,
Speicher, SoC, NPU und GPUs; keinen Hostnamen, keine Seriennummer und keine MAC-Adresse. Details:
[CLI_Usage_DE.md](docs/CLI_Usage_DE.md#scan).

**Rechner ohne Netzzugang (air-gapped):** Kopiere eine Probe aus `scripts/` auf den Rechner, etwa per USB-Stick, führe
sie dort aus und bring `target_hardware_config.txt` zurück:

| Auf dem Rechner | Befehl |
|---|---|
| Python 3.8 oder neuer (Linux, Windows, macOS) | `python3 -I hardware_probe.py` |
| Linux ohne Python (jede POSIX-Shell, auch BusyBox) | `sh hardware_probe.sh` |
| Windows ohne Python | `powershell -ExecutionPolicy Bypass -File hardware_probe.ps1` |

Die Probes brauchen kein Netz, fragen nichts und installieren nichts. Die interaktiven Funktionen der alten Skripte
bleiben als Optionen erhalten: `hardware_probe.sh --install-tools` bietet zuerst an, `vulkan-tools` mit dem
Paketmanager zu installieren, und `hardware_probe.ps1 -Elevate` startet sich mit Administratorrechten neu. Die Datei
holst du in der GUI mit **Scan / Import... > Import from File (USB/Disk)...** ins Framework oder übergibst sie an
`llm-cli module generate-ai`.

**Das Probe-Kit, das das Board koppelt:** `llm-cli scan --kit ORDNER` (GUI: **Scan / Import... > Make a Probe Kit for a
Board...**) schreibt diesen Ordner für dich, mit Kopplung, wenn du sie nicht abschaltest (`--no-pair`): Starte die Probe
auf dem Board einmal mit `sudo`, und der Import ihres Ergebnisses pinnt den Host-Key des Boards, seine erste Anmeldung
stellt also keine Fingerabdruck-Frage. Kit und Ergebnis enthalten kein Geheimnis. Details:
[Features](docs/Features_DE.md#hardware-probe-und-neue-targets).

---

## Schnellstart: die Kommandozeile

```bash
llm-cli --version
llm-cli mojo                   # Gesundheitscheck (Mojo Oracle); Exit-Code 0 = OK, 1 = Warnungen, 2 = Fehler; im Terminal bietet er Mojo Miracle an
llm-cli mojo --miracle         # reparieren, was harmlos ist (macht den persönlichen Ordner privat), dann sagen, was repariert wurde, was nicht und warum
llm-cli targets list           # verfügbare Targets mit Boards und Formaten; der Wert für --target ist die ID (Rockchip)
```

**Ein Modell konvertieren** (`--target Rockchip`; Format, Board und Quantisierung wie in den Tabellen oben):

```bash
# GGUF für die CPU des RK3566 (Radxa ZERO 3W), Standard-Quantisierung Q4_0, Fortschritt verfolgen
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip --format gguf --board rk3566 --follow

# RKLLM für die NPU des RK3588
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f rkllm -b rk3588 -q w8a8 -F

# GGUF mit Importance Matrix aus deinem eigenen Kalibrierungstext
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f gguf -b rk3588 -q IQ4_XS --imatrix --dataset ./calibration.txt -F

# RKNN aus einer lokalen ONNX-Datei
llm-cli build start -m ./my_model.onnx -t Rockchip -f rknn -b rk3566 -q fp16 -F
```

- Ergebnisse landen im Ausgabeordner, `~/llmcf/output/Rockchip/<Modell>/<Quantisierung>/` (Modelldatei,
  `build_info.json`, `Model_Card.md` und das ZIP daneben). Im Terminal wirst du vorher gefragt, mit dem Ausgabeordner
  als Vorgabe; `-o/--output` legt einen anderen Ordner fest (vorher `output/build_<Datum>_<Uhrzeit>/`
  in der Installation).
- Eine Kombination, die das Target nicht unterstützt, stoppt, bevor etwas läuft, mit Exit-Code 2 und dem Grund
  (zum Beispiel „Format 'rkllm' does not run on rk3566“).
- Zugangsbeschränkte Hugging-Face-Modelle brauchen ein Token: `llm-cli secrets set hf_token` (fragt nach dem
  Wert).
- Der Befehl bleibt im Vordergrund, bis der Build fertig ist; `--follow` zeigt jede Stufe. Wartet der Build auf
  eine Self-Healing-Entscheidung, fragt die CLI im Terminal. Strg+C bricht den Build ab (sein Container wird
  gestoppt), wartet, bis er angehalten hat, und endet mit Exit-Code 130. `llm-cli build status` listet auch Builds,
  die die GUI, der MCP-Server oder ein anderer CLI-Aufruf gestartet hat.

**Übertragen** (dieselben Schritte wie in der GUI):

```bash
llm-cli deploy list-artifacts
llm-cli deploy package build_20261011_141500/Rockchip/SmolLM2-135M-Instruct/Q4_0 --profile Rockchip
llm-cli deploy run output/deploy_<modell>_<zeitstempel>.zip --host 192.168.1.50 --user rock
```

Alle Befehle und Optionen mit Beispielen: [docs/CLI_Usage_DE.md](docs/CLI_Usage_DE.md).

---

## Schnellstart: KI-Clients über MCP (Claude Code, Claude Desktop, VS Code)

Das Framework läuft als [Model-Context-Protocol](https://modelcontextprotocol.io)-Server. Ein KI-Client, den du
schon nutzt, kann es dann bedienen: Targets auflisten, prüfen, was ein Board kann, Builds starten und beobachten,
Logs lesen, die Wissensbasis durchsuchen, den Gesundheitscheck ausführen und über Self-Healing-Vorschläge
entscheiden. Am Client meldest du dich mit deinem eigenen Konto oder Schlüssel an; das Framework sieht diese
Zugangsdaten nie.

```bash
llm-cli ditto setup                         # einmalig: was KI-Clients selbst dürfen, was deine Bestätigung braucht
llm-cli mcp config                          # zeigt die Einrichtung für Claude Code, Claude Desktop und VS Code
llm-cli mcp config --write claude-desktop   # oder direkt in Claude Desktop eintragen (andere Einträge bleiben, eine Sicherung wird geschrieben)
```

`llm-cli mcp config` gibt für Claude Code einen Befehl `claude mcp add ...` und für Claude Desktop, VS Code
(`.vscode/mcp.json`) und Zed (`context_servers`) JSON-Schnipsel aus, jeweils mit dem Python und dem Ordner deiner
Installation. Ruf es mit dem Python des Frameworks auf (siehe [`llm-cli` aufrufen](#llm-cli-aufrufen)). Nach
`--write claude-desktop` startest du Claude Desktop neu. Für die Agenten von Android Studio, Zed und JetBrains-IDEs
siehe die [Einrichtungsanleitung](docs/Editors_and_Agents_DE.md).

- **Berechtigungen:** Nur lesende Tools sind standardmäßig erlaubt. Builds starten oder abbrechen und über
  Self-Healing-Vorschläge entscheiden fragt nach deiner Bestätigung, die der Client als Frage anzeigt, außer du
  hast es erlaubt. Kann ein Client dich nicht fragen (zum Beispiel Claude-Desktop-Chat und Cowork), wartet die Frage
  stattdessen im Framework auf dich: ein Hinweis in der GUI (**Tools > Pending Approvals...**) und
  `llm-cli tools approvals` in einem Terminal. Gibst du sie dort frei, führt das Framework den Aufruf für den Client
  aus. Wo das Framework es anbieten kann, hat das Fenster auch „Approve and do not ask again“, eine dauerhafte
  Freigabe für Aufrufe in einem engen Rahmen, die du in Tool Permissions widerrufen kannst. Jeder Aufruf landet in
  einem manipulationssicheren Audit-Log (`llm-cli tools audit`).
- **Transporte:** stdio (Standard, vom Client gestartet) oder lokales Streamable HTTP
  (`llm-cli mcp serve --transport http`, nur Loopback, Standardadresse `http://127.0.0.1:8765/mcp`). Über HTTP
  braucht jeder Client sein eigenes benanntes Token: `llm-cli mcp token add NAME` zeigt es einmal, und der Client
  schickt es als `Authorization: Bearer <Token>`. Webseiten (Anfragen mit `Origin`-Header) werden abgewiesen.
- **Ein Token pro Client:** Ein benanntes Token ist der Aufrufer im Audit-Log (`mcp:<Name>`) und hat eigene
  Berechtigungen; ein neues darf nur lesen, bis du mehr erlaubst (`llm-cli tools permissions --token NAME`, oder in
  der GUI unter Tools > Tool Permissions (Ditto / MCP), wo Tokens auch angelegt, rotiert und widerrufen werden). Ein
  stdio-Client bekommt sein eigenes Token mit `LCF_MCP_TOKEN` in seinem Server-Eintrag; ohne es teilen sich alle
  lokalen stdio-Clients deine eigenen Berechtigungen.
- **Ressourcen:** Die Targets, die Capabilities eines Targets, Status und Log eines Builds, deine
  Tool-Berechtigungen und die Dokumentation des Frameworks lassen sich auch als Ressourcen anhängen
  (`lcf://targets`, `lcf://builds/<ID>/log`, `lcf://docs/Features`, ...). Sie folgen den Berechtigungen des
  passenden Lese-Tools und landen wie ein Tool-Aufruf im Audit-Log; Clients mit Protokoll 2026-07-28 erfahren, wenn
  sich ein Build oder die Berechtigungen ändern.
- **Prompts:** Dittos Aufgaben für deinen Client, mit denselben Anweisungen und demselben Wissenskontext, den Ditto
  bekommt: `ask_about_framework`, `convert_model_for_board`, `recommend_build_settings` und `diagnose_build_failure`
  (in Claude Code als Slash-Befehle). Sie gewähren nichts; jeder Schritt läuft weiter über die Tools und deine
  Berechtigungen, und ein Prompt zeigt nichts, was ein Lese-Tool, das du verbietest, zeigen würde.
- Ein Tool zum Übertragen auf Boards gibt es über MCP nicht.

**Ein Claude-Abo nutzen:** Anthropic erlaubt Drittanbieter-Apps nicht, die Anmeldung oder die Limits eines
Claude-Abos zu verwenden. Wenn du ein Claude-Abo hast, nutze das Framework **aus Claude Code oder Claude Desktop
über MCP** wie oben gezeigt, oder gib Ditto einen **Anthropic-API-Schlüssel** (Max- und Team-Abos enthalten
monatliches API-Guthaben für eine verknüpfte Claude-Console-Organisation).

---

## Ditto, der eingebaute Assistent

**Ditto ist optional und experimentell. Nutzung auf eigene Gefahr und Verantwortung. Der Ersteller von LLMCF haftet
nicht.** Das wiederholt den Gewährleistungsausschluss in [LICENSE.txt](LICENSE.txt) und fügt ihm nichts hinzu. Alles
andere im Framework funktioniert ohne Ditto. Der Chat-Bereich und die KI-Einstellungen zeigen ein Abzeichen
**Experimentell**; wenn du Ditto zum ersten Mal nutzt, sagt ein Hinweis das einmal (je Benutzer gespeichert), und
`llm-cli ditto` und `llm-cli module generate-ai` geben ihn an einem Terminal einmal aus.

Ditto beantwortet Fragen, schlägt Build-Einstellungen vor, analysiert gescheiterte Builds und schlägt neue
Hardware-Module vor. Dabei nutzt es die Tools des Frameworks im Rahmen deiner Tool-Berechtigungen:

- **GUI:** der **Chat-Bereich rechts** im Hauptfenster (F9 zeigt oder verbirgt ihn, Strg+Umschalt+C schreibt
  hinein; siehe [Der Chat-Bereich](docs/Features_DE.md#der-chat-bereich)). Tools, die eine Bestätigung brauchen,
  öffnen einen Dialog mit dem Tool und jedem Argument. Das Gespräch wird pro Benutzer gespeichert
  (`~/.llm-framework/chat_history.json`); ein langes Gespräch wird in ein neues zusammengefasst. **Chat leeren…**
  zählt zuerst auf, was es löscht (vollständiger Pfad, Dateiname, Größe, was es ist), mit „Nein“ als Vorgabe.
- **CLI:** `llm-cli ditto ask "Welche Boards können RKLLM?"` stellt eine einzelne Frage (ohne gespeicherten
  Verlauf). Bestätigungen werden im Terminal abgefragt und ohne Terminal abgelehnt. `--no-tools` antwortet ohne
  Tools.
- **Modulvorschläge:** `llm-cli module generate-ai target_hardware_config.txt` oder der Assistent unter **Tools >
  Create Hardware Module...**. Du siehst den ganzen Vorschlag, bevor etwas geschrieben wird. Auch was SDK und Toolchain
  eines Moduls brauchen, lässt sich vorschlagen (`llm-cli module propose-dependencies`, **Ditto: Abhängigkeiten
  vorschlagen**): Ein Eintrag, dessen Quelle, Name, Version oder Hash die genannte Dokumentation nicht sagt, wird als
  Lücke benannt und nie zu einem Eintrag.
- **Dein Modul, privat gehalten und löschbar:** Werte, die für deinen Computer privat sind (ein Netzwerkpfad, eine
  interne Domain, eine Schlüsseldatei, ein Passwort), werden aus einem Modul, das der Assistent macht, herausgenommen und
  in deiner eigenen Datei gehalten, nie im Modul oder in einem Paket (`llm-cli module local`); `llm-cli module deps`
  listet, was das SDK braucht und ob es da ist; `llm-cli module delete` und **Build > Targets... > Modul löschen...**
  entfernen ein eigenes Modul nach der genauen Liste ([Features](docs/Features_DE.md#hardware-probe-und-neue-targets)). Deep Ingest hält fest, was eine
  gecrawlte Seite als Anforderung eines SDK nennt, neben dem Auszug, der es sagt, für Dittos Vorschlag. Mojo Oracle listet auf, was die Liste eines Targets noch braucht, und Mojo Miracle schreibt fehlende Paket-Schritte
  nach deinem Ja in das Dockerfile eines Moduls. Noch nicht gebaut: der Orange Pi 6 als erstes Board dafür
  ([Roadmap](docs/ROADMAP_DE.md)).

**Ditto einrichten** unter **Ditto > Ditto einrichten...**: Anbieter, Modell (die Liste wird live beim
Anbieter abgefragt; du kannst auch einen Modellnamen eintippen), API-Schlüssel, Workspace-ID (nur für
Claude-API-Schlüssel, die in jedem Workspace der Organisation gelten), Basis-URL (Ollama und eigene Server), Aufwand (Effort), Datenschutzstufe für Cloud-Anbieter, eine Ersatzkette, die Wissensbasis und der
Offline-Modus. **Anmelden...** neben dem Schlüsselfeld zeigt die Anmeldeverfahren des Anbieters mit Prüfen,
Speichern und Abmelden. Auf einem Rechner ohne Bildschirm meldest du dich mit `llm-cli ditto login <anbieter>` an
(der Schlüssel wird ohne Anzeige abgefragt oder mit `--with-token` von stdin gelesen) und setzt `ai_provider` in
der `config.yml` (oder die Umgebungsvariable `LLM_FRAMEWORK_AI_PROVIDER`).

| Anbieter (ID) | Was es ist | Anmeldung | Auf der Kommandozeile |
|---|---|---|---|
| `anthropic` | Anthropic-Claude-API | API-Schlüssel (ein Profil aus `ant auth login` als erweiterte Möglichkeit) | `llm-cli ditto login anthropic` |
| `openai` | OpenAI (Responses API) | API-Schlüssel | `llm-cli ditto login openai` |
| `google` | Google Gemini (OpenAI-kompatibler Endpunkt) | API-Schlüssel | `llm-cli ditto login google` |
| `deepseek` | DeepSeek (die eigene API, OpenAI-Format) | API-Schlüssel | `llm-cli ditto login deepseek` |
| `openrouter` | OpenRouter (viele Modelle hinter einem Schlüssel) | API-Schlüssel | `llm-cli ditto login openrouter` |
| `ollama` | Ollama auf diesem Rechner oder in deinem Netz | keine | `llm-cli ditto login ollama --base-url URL` |
| `local` | der verwaltete lokale Modellserver (siehe [Offline-Modus](#offline-modus-das-verwaltete-lokale-modell)) | keine (ein Schlüssel pro Start wird automatisch verwaltet) | – |
| `custom` | jeder OpenAI-kompatible Server (vLLM, LM Studio, ...) | API-Schlüssel oder keine | `llm-cli ditto login custom --method api_key --base-url URL` |

- Die Anbieter sind Daten in [`configs/llm_providers.yml`](configs/llm_providers.yml); eine Datei mit demselben
  Namen in deinem Einstellungsordner ergänzt oder ersetzt Einträge. Dort stehen auch die Standardmodelle pro
  Aufgabe.
- **Datenschutzfilter für Cloud-Anbieter** (Einstellung `ai_security_level`): Geheimnisse werden immer entfernt.
  *Balanced* ersetzt zusätzlich IP-, MAC- und E-Mail-Adressen, Logins und Benutzernamen; *Strict* (Standard)
  außerdem Hostnamen, Seriennummern, UUIDs und Verzeichnisnamen. Ditto setzt die echten Werte auf deinem Rechner
  wieder in die Antwort ein. Lokale Anbieter werden nie gefiltert.
- **Ersatzkette** (Einstellung `ai_fallback_chain`, z. B. `local, ollama:qwen3.5:4b`): wird der Reihe nach
  versucht, wenn das Modell ablehnt oder der Anbieter nicht erreichbar ist.
- Strukturierte Antworten (Healing-Analyse, Modulvorschlag, Build-Empfehlung) müssen einer festen Struktur
  entsprechen und werden geprüft; eine ungültige Antwort ist ein Fehler und wird nie angewendet. Ein Vorschlag mit
  einem gefährlichen Befehl (zum Beispiel einem Download, der direkt in eine Shell geleitet wird) wird verworfen.
- **Anmeldung pro Anbieter:** **Anmelden...** in den KI-Einstellungen und `llm-cli ditto login` nehmen einen Schlüssel
  aus einem verdeckten Feld, von stdin oder aus der Umgebungsvariable des Anbieters, prüfen ihn kostenlos, bevor sie
  ihn speichern, und zeigen nur seine letzten vier Zeichen; `llm-cli ditto auth status` listet die Anmeldung jedes
  Anbieters. Anmeldung im Browser (OAuth) und Cloud-Plattformen kommen später. Bei `anthropic` hat der gespeicherte
  API-Schlüssel immer Vorrang; ein Profil aus `ant auth login` wird nur genutzt, wenn du es auswählst (Einstellung
  `ai_auth_anthropic: ant_profile`). Admin-API-Schlüssel von Claude (`sk-ant-admin01-`) werden abgelehnt. Ohne
  gespeicherten Schlüssel wird ein Schlüssel aus `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`,
  `DEEPSEEK_API_KEY` oder `OPENROUTER_API_KEY` genutzt, und die KI-Einstellungen nennen die Variable. Ein Schlüssel
  eines `custom`-Servers gehört zu der Adresse, für die er gespeichert wurde, und geht nach einer Änderung der
  Basis-URL nicht mehr mit.
- **Guthaben:** Der Reiter **Guthaben** in **Security > Anmeldeübersicht...** und `llm-cli ditto auth balance` zeigen,
  was auf dem Konto jedes Cloud-Anbieters übrig ist, bei dem du angemeldet bist, wo der Anbieter es über seine API
  nennt, mit dem Euro-Wert in Klammern. DeepSeeks Anmeldekarte sagt, wo DeepSeek deine Daten verarbeitet, mit seiner
  Erklärung als Quelle.
- Einen Anbieter für ein Claude-Abo gibt es nicht: Anthropic erlaubt Drittanbieter-Apps nicht, Abo-Limits zu nutzen.
  Ein gespeicherter Anbieter `claude_code` bricht mit einer Meldung ab, die die Alternativen nennt; nutze MCP oder
  einen API-Schlüssel wie [oben](#schnellstart-ki-clients-über-mcp-claude-code-claude-desktop-vs-code) beschrieben.
- `OPENAI_CUSTOM_HEADERS` und `ANTHROPIC_CUSTOM_HEADERS` aus der Umgebung werden (mit einer Warnung) ignoriert, damit
  sie deinen Schlüssel nicht ersetzen können; die Einstellung `ai_allow_sdk_env_headers: true` behält sie.

`llm-cli ditto eval` bewertet Ditto anhand fester Testfälle, zum Beispiel um zu prüfen, ob ein kleines lokales
Modell gut genug ist; `--kind retrieval` bewertet stattdessen die Suche in der Wissensbasis. Einzelheiten und
Messungen: [docs/Features_DE.md](docs/Features_DE.md#ditto-evaluation).

**Dittos Tools sind die dieses Computers.** Ditto nutzt die eigenen Tools des Frameworks auf diesem Computer,
dieselben, die ein MCP-Client bekommt, unter Dittos eigenen Berechtigungen. Es verbindet sich nie mit einem Framework
auf einem anderen Computer (eine frühere Entwicklungsversion konnte das; dieser Modus wurde entfernt, siehe
[docs/Features_DE.md](docs/Features_DE.md#nur-die-tools-dieses-computers)).

---

## Offline-Modus: das verwaltete lokale Modell

Ditto kann ganz ohne Cloud-Konto mit einem lokalen Modell arbeiten. Das Framework baut `llama-server` auf deinem
Rechner aus dem festgelegten llama.cpp-Commit, lädt ein festgelegtes Qwen3.5-Modell herunter und betreibt den Server:

```bash
llm-cli ditto runtime status       # Hardware, der genutzte Build, das empfohlene Modell, Serverzustand
llm-cli ditto runtime install      # baut llama-server für diesen Rechner (zuerst den CPU-Build, dann den GPU-Build)
llm-cli ditto models list          # die Modellstufen, ihre Größe und ob sie heruntergeladen sind
llm-cli ditto models download      # das Modell, das `runtime start` lädt (oder eine Stufe, z. B. small-q2)
llm-cli ditto runtime start        # startet llama-server; er läuft weiter bis „runtime stop“
llm-cli ditto runtime stop
llm-cli ditto cache                # sein Speicherbudget (Prompt-Cache, Haltezeit, KV-Cache), auf diesem Computer gemessen
```

**Der Build.** `runtime install` zeigt, was es bauen wird, und fragt vorher. Es braucht einen C/C++-Compiler (GCC
oder Clang), CMake und Ninja (unter Debian oder Ubuntu: `build-essential cmake ninja-build`); ohne sie baut es im
Builder-Container des Frameworks, wenn Docker läuft. Das Framework installiert nie eine Toolchain für dich. Der
festgelegte Quellcode (etwa 215 MB) wird einmal über seinen Commit geholt und geprüft; der Build selbst läuft ohne
Netzwerk. Der CPU-Build kommt zuerst und dauert ein paar Minuten, damit `runtime start` bald funktioniert; ein
GPU-Build (in dieser Version Vulkan unter Linux; CUDA-, ROCm-, Windows- und macOS-Builds folgen) wird danach gebaut
und genutzt, sobald er seine Prüfungen bestanden hat. Jeder Build wird auf diesem Rechner geprüft, bevor er behalten
wird (Version und Commit der Festlegung, die gefundenen Geräte, und dass der Server eigene Tools ablehnt), und
`runtime start` startet nichts anderes.

- **Rechner ohne Netzwerk:** `llm-cli ditto runtime export-source DATEI` und `import-source DATEI` tragen den
  Quellcode; `llm-cli ditto runtime export DATEI.tar.gz` auf einem Rechner derselben Art (gleiches Betriebssystem und
  gleiche Architektur, und eine CPU desselben Herstellers mit mindestens den CPU-Funktionen dieses Rechners, weil der
  Build `-march=native` nutzt) und `llm-cli ditto runtime import DATEI.tar.gz` hier tragen einen fertigen Build. Ein
  importierter Build wird gegen die Festlegung und sein eigenes Manifest geprüft, du bestätigst ihn, und er wird hier
  geprüft, bevor er genutzt wird.
- **Offizielles vorgebautes Archiv:** `llm-cli ditto runtime install --prebuilt` lädt stattdessen das Archiv von
  upstream herunter (Größe und sha256 geprüft). Es wird nur genutzt, wenn du es verlangst, auch ein Archiv, das
  eine frühere Version heruntergeladen hat (dann übernimmt `--prebuilt` es, ohne es neu herunterzuladen), und immer
  als „prebuilt, not self-built“ (vorgebaut, nicht selbst gebaut) angezeigt. Unter Linux braucht es die glibc, für
  die es gebaut wurde (2.35 oder 2.39); auf musl-Systemen wie Alpine läuft nur der selbst gebaute Server. Bis die
  Windows- und macOS-Builds kommen, ist das dort der Weg zum lokalen Modell.
- `llm-cli ditto runtime prune` listet alte Builds, damit du die löschst, die du auswählst (nichts ist angehakt; das
  Framework löscht keinen Build von selbst); der aktive Build, sein CPU-Ersatz, der Build, aus dem ein laufender
  Server gestartet wurde, und die Builds deiner Boards stehen nie in der Liste. `runtime status` sagt, wann ein neuer
  Build nötig (die Festlegung hat sich geändert) oder empfohlen ist (der Bauplan dieses Rechners hat sich geändert).

**Direkt oder in Docker.** Der Server läuft standardmäßig direkt auf dem Rechner (ohne den Aufwand von Docker) oder
in Docker:

```bash
llm-cli ditto runtime ensure                              # installiert ihn, wenn er fehlt; ein zweiter Lauf tut nichts
llm-cli ditto runtime ensure --mode docker --force        # zu Docker wechseln (braucht ein Terminal)
llm-cli ditto runtime ensure --mode bare-metal --force    # und zurück
```

- **Das Image** wird auf deinem Rechner aus demselben festgelegten llama.cpp-Rezept gebaut, auf einem Docker Official
  Image als Basis (Debian, Ubuntu oder Alpine, per Digest festgelegt). Es wird nie als fertiges Image geholt und nie
  hochgeladen. Bevor es benutzt wird, wird es in einem Container aus ihm selbst geprüft (Version und Commit der
  Festlegung, die Geräte, die es sieht, und dass der Server seine eigenen Werkzeuge ablehnt).
- **Der Container** hält dieselben Regeln ein wie der direkte Server: Sein Port wird nur auf 127.0.0.1
  veröffentlicht, der Modellordner wird schreibgeschützt eingebunden (die Modelle werden nicht kopiert), er läuft als
  dein Benutzer ohne zusätzliche Rechte, und er bekommt bei jedem Start eine neue Schlüsseldatei. Die GPU wird
  durchgereicht, wo das geht (NVIDIA über das NVIDIA Container Toolkit, AMD und Intel über `/dev/dri`); wo nicht,
  sagt `ensure` warum, und der Container rechnet auf der CPU.
- **Ein Wechsel** behält die Modelle (nichts wird noch einmal heruntergeladen) und erzeugt nur den Server neu: Der
  direkte Build kommt ins Image, wenn die C-Bibliothek des Basis-Images passt, und der Build des Images wird zum
  direkten Build, sobald er seine Prüfungen auf diesem Rechner bestanden hat. Wo das nicht geht, sagt `ensure` warum
  und baut neu.
- **Die Dateien der alten Art** (Build-Ordner mit vollständigem Pfad, Docker-Images und -Container mit Name und ID,
  jeweils mit Größe) werden nach dem Wechsel aufgelistet, und nur, was du bestätigst, wird entfernt („Nein“ ist
  vorgewählt): Die Build-Ordner kommen in den Papierkorb, aus dem du sie wiederherstellen kannst; Docker-Images und
  -Container werden gelöscht. Ohne Terminal wird nichts entfernt. Docker-Images werden sonst nie gelöscht.
- `llm-cli ditto runtime status` zeigt die Art. Ein KI-Client darf sie lesen (`get_status`); wechseln und entfernen
  darfst nur du.

Wähle danach in den KI-Einstellungen **Local model (managed llama-server)** (Anbieter `local`). Schalte zusätzlich
den **Offline Mode** ein, wenn Ditto nie einen Cloud-Anbieter nutzen soll. Ditto findet den laufenden Server von
selbst. Die KI-Einstellungen zeigen, wo der Server läuft, und können ihn umstellen; gestartet und gestoppt wird er
über die Kommandozeile.

| Stufe | Modell | Download | Automatisch gewählt, wenn |
|---|---|---|---|
| `large` | Qwen3.5 9B, 4 Bit (Q4_K_M) | 5,3 GiB | eine eigene GPU (oder Apple Silicon) mit mindestens 7,5 GiB Speicher genutzt wird |
| `default` | Qwen3.5 4B, 4 Bit (Q4_K_M) | 2,6 GiB | sonst |
| `small` | Qwen3.5 2B, 4 Bit (Q4_K_M) | 1,2 GiB | bis 4,5 GiB RAM, oder wenn `default` nicht passt |
| `small-q2` | Qwen3.5 2B, 2 Bit (UD-Q2_K_XL) | 0,9 GiB | bis 3 GiB RAM; ungenauer |
| `default-q2`, `large-iq2`, `granite` | 2-Bit-Varianten und IBM Granite 4.2 3B | 1,8 / 3,4 / 2,1 GiB | nur auf Wunsch |

- `llm-cli ditto runtime start --model <Stufe>` wählt eine Stufe und merkt sie sich; `--model auto` kehrt zur
  Empfehlung zurück.
- **Hardware:** Das Bau-Rezept folgt Betriebssystem, Architektur und C-Bibliothek des Rechners. AMD-Radeon-GPUs und
  -APUs (z. B. Ryzen Z1 Extreme) sowie Intel Arc bekommen einen Vulkan-Build; NVIDIA-GPUs werden einen CUDA-Build
  bekommen, der zu GPU und Treiber passt (bis dahin läuft dort der CPU-Build, und `runtime install --backend vulkan`
  baut einen Vulkan-Server, der auch NVIDIA-GPUs nutzt); alles andere nutzt den CPU-Build. `runtime status` begründet
  jede Wahl.
- **Geprüfte Downloads:** Der llama.cpp-Commit, die vorgebauten Archive und jedes Modell sind in
  [`configs/llama_runtime.yml`](configs/llama_runtime.yml) festgelegt (Archive und Modelle mit Größe und sha256,
  Modelle auf einem festen Hugging-Face-Commit) und werden geprüft, bevor sie genutzt werden; Einträge ohne diese
  Angaben werden abgelehnt.
- **Abschottung:** Der Server lauscht nur auf 127.0.0.1, auf einem freien Port, mit einem neuen API-Schlüssel pro
  Start, der in einer Datei übergeben wird, die nur du lesen kannst, und mit einer geleerten Umgebung. Seine
  Weboberfläche, seine eigenen Tools und sein MCP-Client bleiben aus; der selbst gebaute Server wird ganz ohne sein
  Shell-Tool kompiliert.
- **Aufwand:** Mit dem Aufwand „low“ antwortet das lokale Modell, ohne vorher nachzudenken (auf einer CPU viel
  schneller); „medium“ und höher lassen es nachdenken.

Ollama oder ein anderer OpenAI-kompatibler Server in deinem Netz zählen im Offline-Modus ebenfalls als lokale
Anbieter.

**Bauen ohne Internet.** Offline heißt ohne Internet; dein eigenes Netz darf da sein. Ein Build braucht dann das
Build-Container-Image des Targets (das Docker-Image mit seiner Werkzeugkette, nicht das Paket, das aufs Board geht):
eines, das früher mit denselben Einstellungen gebaut wurde, eines von einem anderen Rechner (`llm-cli build image
export` dort, `llm-cli build image import DATEI` hier; die Datei wird an ihrer sha256 und ihren Labels geprüft) oder
eines, das nur aus Quellen in deinem eigenen Netz gebaut wird: Basis-Images auf diesem Computer oder in einer Registry
deines Netzes, llama.cpp von deinem Spiegel oder aus seiner lokalen Kopie, apt und pip über den Spiegel, den apt-Cache
oder den pip-Index, die du einstellst (`llm-cli build image sources`). `llm-cli build image plan TARGET` und
**Build > Build-Container-Images...** zeigen, was noch fehlt; ein Build hält ebenfalls früh an und nennt es. Mehr:
[offline bauen](docs/Features_DE.md#aufrufe-wiederholungen-und-ersatzkette) und [build image](docs/CLI_Usage_DE.md#build-image).

---

## Die Wissensbasis

Die optionale Wissensbasis lässt Ditto und MCP-Clients in Dokumentation suchen, die du aufgenommen hast (zum
Beispiel SDK-Handbücher). Du schaltest sie in den KI-Einstellungen ein (**Enable Local Knowledge Base**). Alles
läuft auf deinem Rechner:

- Embeddings werden lokal mit FastEmbed (ONNX Runtime) berechnet; das Modell wird einmal nach
  `models/embeddings/` geladen (etwa 0,5 GB auf einem Rechner ohne CUDA); im Offline-Modus wird nichts
  heruntergeladen,
- die Vektoren liegen in Qdrant Edge, der Rust-Engine von Qdrant im Framework, in `~/.llm-framework/qdrant_edge`,
  ohne Docker, ohne Server und ohne offenen Port; eine Wissensbasis einer früheren Version wird bei der ersten
  Nutzung umgewandelt, und ihr alter Ordner bleibt, bis du ihn löschst,
- die Suche verbindet Bedeutung (Vektoren) mit exakten Wörtern (BM25), sodass auch Fehlercodes und Compiler-Flags
  gefunden werden, auch Teile von Bezeichnern wie `GGML_CUDA` in `-DGGML_CUDA=ON`,
- ein lokaler Cross-Encoder bewertet die Auszüge für Build-Empfehlungen neu und wirft unpassende weg (Einstellung
  `rag_reranker`).

Dokumentation nimmst du mit **Deep Ingest (Add Docs)** im Modul-Assistenten auf (**Tools > Create Hardware
Module...**), oder ein KI-Client oder Ditto bittet mit `crawl_docs_site` um einen Crawl (du bestätigst jeden und siehst
jede Startadresse). Vor deinem ersten Crawl sagt ein einmaliger Hinweis, was gelesen und behalten wird; er ist eine
Information, keine Bestätigung. Der Crawler sperrt private Netzwerkadressen, begrenzt Seitenzahl und Tiefe und
beachtet diese maschinenlesbaren Opt-outs einer Website: robots.txt, den Header `X-Robots-Tag`, robots-Meta-Tags
(auch `noai`) und das TDM Reservation Protocol. Keine dieser Prüfungen lässt sich abschalten. Der Assistent zeigt
„Seite N von M“, **Stoppen** behält, was schon gespeichert ist, und das Ergebnis lautet Erfolg, teilweise oder
Fehlschlag; das Ergebnis spricht auch die Sprachausgabe des Betriebssystems, wenn es eine gibt, außer du schaltest
das aus. Suchergebnisse gelten als externer Text, nie als Anweisungen. Jede Seite hält auch ihre Lizenz und ihren
Urheberrechtshinweis fest: Ein Wissenspaket enthält den vollen Text einer Seite nur, wo ihre Lizenz die Weitergabe
erlaubt, jede andere Seite als ihre Adresse mit kurzen Fakten (`llm-cli knowledge sources` zeigt jede Seite).
Wissen gehört immer zu einem Thema oder einem Target: Installierte Wissenspakete liegen im Ordner ihres Themas oder
Targets, eine lose Wissensdatei wird nie importiert, bis du sie in einen davon einsortierst (vorher wird sie wie ein
Paket geprüft), eine neuere Paketversion ersetzt die Auszüge der alten, und der Wissens-Snapshot eines Target-Pakets
kommt unter diesem Target in die Wissensbasis des Empfängers. Mehr
dazu: [Wissensbasis](docs/Features_DE.md#wissensbasis-rag), [Deep Ingest](docs/Features_DE.md#deep-ingest) und
[Lizenzen und Urheberrecht](docs/Features_DE.md#lizenzen-und-urheberrecht).

---

## Community-Zoo

Targets, Rezepte (wie ein Modell für ein Board gebaut wurde) und Wissen lassen sich als signierte Packs teilen:
`llm-cli zoo list|show|install|verify|export|keys` oder **Tools > Community Hub öffnen**. Ein Pack wird erst nach
Prüfungen in einem Quarantäne-Ordner und deiner Bestätigung installiert und zeigt eine Vertrauensstufe. Deine eigene
Arbeit wird datenschutzbereinigt exportiert und mit deinem Schlüssel signiert (Wissen mit dem vollen Text einer Seite
nur, wo ihre Lizenz es erlaubt, und der Export führt jede Seite auf, mit dem, was sie enthält, und warum); ein Pull
Request läuft über die GitHub CLI oder den Browser, und das Framework fragt nie nach einem Token. Packs lassen sich
auch für deine eigenen Rechner oder ein Team verschlüsseln, im Format age, sodass auch die üblichen Werkzeuge age und
rage sie öffnen. Ein Community-Repository oder ein Index ist noch nicht veröffentlicht; heute lassen sich deshalb nur
Pack-Dateien installieren. Einzelheiten: [docs/Features_DE.md](docs/Features_DE.md#community-zoo).

---

## Sicherheit in Kürze

- **Builds in einer Sandbox:** Konvertierungs-Container laufen als dein Benutzer statt als root, ohne
  Netzwerkzugang, ohne Linux-Capabilities, mit `no-new-privileges`, schreibgeschütztem Image-Dateisystem und einem
  Prozesslimit; ein Speicherlimit lässt sich setzen. Modelle werden vorher auf dem Host heruntergeladen. Jeder
  Build-Container führt die eigene Laufzeit-Schicht des Frameworks aus (ihren Stufen-Runner auf einer statischen
  busybox, vor jedem Build gegen die mitgelieferte Kopie geprüft), nie einen eigenen Runner eines Targets; ein
  Build, der mit fertigen Stufen angehalten hat, lässt sich fortsetzen.
- **Tool-Berechtigungen und Audit-Log:** Ditto und MCP-Clients handeln nur über registrierte Tools mit
  Risikokategorien. Du entscheidest, was selbst läuft, was fragt und was verboten ist. Jeder Aufruf landet in einem
  HMAC-verketteten Audit-Log; `llm-cli tools audit --verify` erkennt geänderte oder entfernte Einträge.
- **SSH-Vertrauen beim ersten Kontakt:** Der Host-Schlüssel eines unbekannten Boards wird mit seinem
  SHA256-Fingerabdruck angezeigt und erst nach deiner Bestätigung gespeichert. Ein geänderter Schlüssel wird immer
  abgelehnt. Das SSH-Passwort dient einmal dazu, den eigenen Schlüssel des Frameworks zu hinterlegen, und wird nie
  gespeichert.
- **Geheimnisse:** API-Schlüssel und Tokens werden verschlüsselt in einem Tresor in deinem persönlichen Ordner
  gespeichert; sein Schlüssel liegt im Schlüsselbund deines Betriebssystems. Ohne nutzbaren Schlüsselbund wird nichts
  für dich gewählt: Das Framework hält an und nennt die Möglichkeiten (Einstellung `secret_storage`: ein Befehl als
  Credential-Helper, eine Passphrase, eine unverschlüsselte Schlüsseldatei oder nur der Arbeitsspeicher).
  Zugangsdaten werden in jedem Log geschwärzt, auch mit `--debug-http`. `llm-cli mojo` warnt, wenn der Schlüssel
  des Tresors nicht geschützt ist.
- **Nicht vertrauenswürdiger Text:** Webseiten, Texte aus der Wissensbasis, Build-Logs, Tool-Ergebnisse und
  Probe-Dateien werden von versteckten Zeichen bereinigt und der KI als gekennzeichnete Daten übergeben, nie als
  Anweisungen. Chat-Ausgaben werden maskiert, und Links öffnen sich erst nach deiner Bestätigung.
- **Datenschutz:** Bei Cloud-Anbietern werden persönliche Daten durch Platzhalter ersetzt, bevor sie deinen
  Rechner verlassen (siehe [Ditto](#ditto-der-eingebaute-assistent)).

Einzelheiten: [docs/Features_DE.md](docs/Features_DE.md).

---

## Einstellungen

Die GUI speichert ihre Einstellungen in der `config.yml` im Einstellungsordner (siehe
[Wo deine Dateien liegen](#wo-deine-dateien-liegen)). Du kannst die Datei auch selbst bearbeiten oder einzelne
Werte mit Umgebungsvariablen der Form `LLM_FRAMEWORK_<SCHLÜSSEL>` überschreiben, zum Beispiel
`LLM_FRAMEWORK_BUILD_MEMORY_LIMIT=24g`.

Einige Einstellungen mit ihren Standardwerten:

```yaml
language: en                  # en oder de
ai_provider: OpenAI           # Anbieter-ID aus der Tabelle oben, z. B. local; alte Namen wie OpenAI gehen auch
ai_security_level: STRICT     # STRICT, BALANCED oder OFF (nur Cloud-Anbieter)
offline_mode: false           # true: nur lokale Anbieter
secret_storage: keyring       # keyring, helper, passphrase, insecure oder ephemeral (Schutz des Secrets-Tresors)
enable_rag_knowledge: false   # die lokale Wissensbasis
calibration_language: mixed   # mitgelieferter Kalibrierungstext: mixed, de oder en
build_sandbox: true           # Sandbox für Konvertierungs-Container
build_memory_limit: ""        # z. B. 24g; leer = kein Limit
build_pids_limit: 4096        # Prozesslimit im Container
build_jobs: 0                 # parallele Compile-Jobs beim Image-Build; 0 = alle Kerne
crawler_max_depth: 2          # Linktiefe, mit der sich der Deep-Ingest-Dialog öffnet
rag_reranker: auto            # auto (nach Hardware gewählt), off oder die ID eines Cross-Encoder-Modells
rag_rerank_default: false     # true: auch Chat- und MCP-Suchen neu bewerten (Standard: nur Build-Empfehlungen)
# rag_rerank_min_score: 0.3   # Relevanzschwelle 0..1; ohne Wert = kalibrierte Schwelle des Modells (0,2), 0 = keine
rag_model_idle_minutes: 10    # Modelle der Wissensbasis nach dieser Leerlaufzeit entladen; 0 = geladen lassen
audio_announcements: true     # gesprochener Deep-Ingest-Hinweis und gesprochenes Ergebnis (Tools > Gesprochene Ansagen)
community_index_url: ""       # https-Adresse des signierten Community-Index; leer, bis der erste veröffentlicht ist
community_repo: Smilez1985/Edge-LLM-Knowledge-Base  # GitHub owner/name, das Community-Packs als Pull Requests bekommt
```

Die Einstellungen zu Wissensbasis, Deep Ingest und Community erklärt [docs/Features_DE.md](docs/Features_DE.md).

---

## Bekannte Lücken

- **Das Framework im Container baut keine Modelle:** Das Image, das du mit `make build` baust, enthält kein
  Docker; Konvertierungen laufen deshalb auf einem Computer, auf dem das Framework direkt installiert ist
  ([docs/Container_Setup_DE.md](docs/Container_Setup_DE.md#8-grenzen)).
- **Windows-Hosts:** Die Testsuite läuft in der CI unter Windows, Konvertierungen auf einem Windows-Host sind aber
  nicht geprüft.
- **Anmeldung im Browser und bei Cloud-Plattformen** (OAuth, AWS, Google Cloud, Azure) gibt es noch nicht; Ditto
  meldet sich mit API-Schlüsseln an, lokale Engines brauchen keine Anmeldung, und ein Profil aus `ant auth login`
  ist eine erweiterte Möglichkeit.
- **Deep Ingest** hat keinen CLI-Befehl: Du startest es im Modul-Assistenten in der GUI oder bestätigst das
  `crawl_docs_site` eines KI-Clients.
- **Community-Zoo:** Das Community-Repository ist festgelegt (`community_repo`:
  [Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base)), sein Beitrags-Workflow,
  sein signierter Index und der Maintainer-Schlüssel sind aber noch nicht veröffentlicht (`configs/community_keys.yml`
  ist leer, `community_index_url` bleibt leer, bis dort der erste signierte Index liegt); installieren lassen sich
  deshalb nur Pack-Dateien.

---

## Wie es weitergeht

Die [Roadmap](docs/ROADMAP_DE.md) führt auf, was geplant ist; Erledigtes wandert in den [CHANGELOG](CHANGELOG_DE.md).
Version 3.4.0 ist in Arbeit. Sie führt fort, was 3.3.0 offen ließ, danach LoRA und große Modelle. Kurz:

- **Aus 3.1.0 übernommen:** die übrigen Anmeldeverfahren je Zugangsart (Anmeldung im Browser, wo der Anbieter sie
  erlaubt, Cloud-Plattformen), der letzte Durchgang durch die deutschen Texte jedes Fensters und der veröffentlichte
  Community-Index.
- **Dittos Kontext:** echte Token-Zahlen je Anbieter und Modell, das echte Kontextfenster je Modell mit
  Verdichtung, Cloud-Caching so, wie der Anbieter es vorsieht, und Dittos Archiv
  dessen, was es über llmcf und das Bauen gelernt hat (nie die privaten Gespräche der Person).
- **Das Board-Bündel:** sein nutzbarer erster Teil ist da (Bausteine, Plan, signiertes Bündel, der Installer ohne
  Sonderrechte, Fenster, CLI und MCP-Werkzeuge, der Root-Helfer llmcf-install, whisper.cpp vom Framework für das
  Board gebaut, und Bilderkennung mit `--mmproj`); als Nächstes kommen das Token sparende Gateway `llmcf-gateway` in
  Rust, die weiteren vom Framework gebauten Bestandteile (Sprachausgabe, ein Weckwort) und MCP
  auf dem Board (zuerst nur Loopback, ins Netz nur mit TLS).
- **Laufzeit auf dem Gerät und mehr Hardware:** eine Rotation vor der RKLLM-Quantisierung, sobald eine Messung einen Gewinn zeigt (für GGUF gemessen und
  weggelassen), ein allgemeines ARM64-Target für den Raspberry Pi, Targets aus der Hardware-Probe, auf dem Board
  bewiesen, das selbst gebaute llama.cpp mit CUDA und unter Windows sowie Targets für NVIDIA-GPUs und den AMD Ryzen
  Z1 Extreme.
- **Entschieden, wartet auf seine Reihe:** Vollmachten, ein Postfach für jeden MCP-Client, ein eigenes Konto
  `llmcf`, Board-Sicherungen, die der PC holt, und die geteilte OpenSSH-Verbindung für einen Board-Schritt.

Danach in 3.4.0: LoRA-Adapter und ihr optionales Training sowie große Modelle (Prüfungen vor dem Build, GGUF als
Eingabe, Rezepte je Tensor). Nach 3.4.0: der Build-Dienst mit einer Warteschlange über alle Programme, eine
gehärtete Lieferkette (3.5.0) und Rust dort, wo das Framework auf das Netzwerk oder ein Board trifft. Builds in der
Cloud sind nicht geplant.

Vollständige Liste: [docs/ROADMAP_DE.md](docs/ROADMAP_DE.md).

---

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [docs/CLI_Usage_DE.md](docs/CLI_Usage_DE.md) | Alle CLI-Befehle und Optionen mit Beispielen |
| [docs/Features_DE.md](docs/Features_DE.md) | Funktionen im Detail: Build-Pipeline, Sandbox, Ditto, Evaluation, lokale Laufzeit, Wissensbasis, Deep Ingest, MCP, Community-Zoo |
| [docs/BLUEPRINT_DE.md](docs/BLUEPRINT_DE.md) | Der Bauplan: ein Verzeichnis der drei Dateien unten |
| [docs/DESIGN_DE.md](docs/DESIGN_DE.md) | Design: jeder Baustein und jede Entscheidung (was, wie, warum) |
| [docs/ROADMAP_DE.md](docs/ROADMAP_DE.md) | Roadmap: was kommt |
| [docs/Module_Developer_Guide_DE.md](docs/Module_Developer_Guide_DE.md) | Ein neues Hardware-Target hinzufügen |
| [docs/Container_Setup_DE.md](docs/Container_Setup_DE.md) | Das Framework in einem Container, den du selbst baust (Server, NAS, Proxmox) |
| [docs/Mojo_DE.md](docs/Mojo_DE.md) | Der Gesundheitscheck: Mojo Oracle schaut, Mojo Miracle repariert (früher der Doctor) |
| [CHANGELOG_DE.md](CHANGELOG_DE.md) | Was sich in jeder Version geändert hat |
| [CONTRIBUTING_DE.md](CONTRIBUTING_DE.md) | Entwicklungsumgebung, Tests, Konventionen |
| [configs/SSOT_ARCHITECTURE_DE.md](configs/SSOT_ARCHITECTURE_DE.md) | Projektquellen (Single Source of Truth) |
| [data/calibration/README_DE.md](data/calibration/README_DE.md) | Mitgelieferte Kalibrierungstexte: Quellen, Prüfsummen, Lizenz |

Jedes Dokument gibt es auch auf Englisch (ohne `_DE` im Namen).

## Mitmachen

Beiträge sind willkommen, besonders neue Hardware-Targets. Wie du eine Entwicklungsumgebung einrichtest, die Tests
ausführst und Änderungen einreichst: [CONTRIBUTING_DE.md](CONTRIBUTING_DE.md).

## Danksagung

- **[llama.cpp](https://github.com/ggml-org/llama.cpp)**: GGUF-Konvertierung, Quantisierung und der lokale
  Modellserver
- **[Hugging Face](https://huggingface.co/)**: das Modell-Ökosystem
- **[Rockchip RKNN-LLM](https://github.com/airockchip/rknn-llm)** und
  **[RKNN-Toolkit2](https://github.com/airockchip/rknn-toolkit2)**: die NPU-Toolkits
- **[Qwen](https://huggingface.co/Qwen)** und **[IBM Granite](https://huggingface.co/ibm-granite)**: die Modelle
  für Dittos Offline-Modus
- **[Ditto](https://github.com/yoheinakajima/ditto)** von [@yoheinakajima](https://github.com/yoheinakajima):
  KI-Agenten-Framework und Namensgeber des Assistenten
- **[Model Context Protocol](https://modelcontextprotocol.io)**: das Python-SDK hinter dem MCP-Server
- **[eaddario/imatrix-calibration](https://huggingface.co/datasets/eaddario/imatrix-calibration)**: die
  mitgelieferten Kalibrierungstexte (MIT)
- **[Qdrant](https://qdrant.tech/)** (Qdrant Edge, qdrant-client) und **[FastEmbed](https://github.com/qdrant/fastembed)**:
  die lokale Wissensbasis
- **[rag4ll](https://github.com/Smilez1985/rag4ll)**: Der Reranker, das Budget für Auszüge, das Manifest der Packs,
  die Datenschutz-Bereinigung und der Aufbau des Sprachaufrufs sind daraus übernommen (MIT, siehe
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md))
- **[Radxa Community](https://forum.radxa.com/)**: Unterstützung bei der Integration des RK3566
- **[Docker](https://www.docker.com/)**, **[PySide6](https://doc.qt.io/qtforpython-6/)**,
  **[uv](https://docs.astral.sh/uv/)**

## Lizenz

MIT-Lizenz, siehe [LICENSE.txt](LICENSE.txt). Die Datei enthält außerdem zusätzliche Bedingungen zu Namensnennung,
Software Dritter, Hersteller-SDKs und Modelllizenzen. Modelle, die du konvertierst, behalten ihre eigenen Lizenzen.
