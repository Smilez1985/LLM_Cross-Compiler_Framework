Version 3.4.0 · Last updated 2026-11-10

**English** · [Deutsch](README_DE.md)

# LLM Cross-Compiler Framework

The framework prepares language models (LLMs) so they run on small edge devices, starting with Rockchip boards
such as the Radxa ZERO 3W or the Radxa ROCK 5B. It has a desktop app (GUI), a command line (`llm-cli`), a server
that lets AI clients such as Claude Code, Claude Desktop or VS Code operate it (MCP), and a built-in assistant
called **Ditto**. Beside Ditto you can chat with external coding agents you pick (Claude Agent, Codex, Gemini CLI,
...) over the Agent Client Protocol; they work only with the framework's tools ([Features](docs/Features.md#acp-agents-you-pick)).
Editors such as Android Studio, Zed and JetBrains IDEs can use the framework's MCP server in their agents or Ditto as
their agent: [Editors and agents: setup guide](docs/Editors_and_Agents.md).

This README describes the state of the development branch: version 3.1.0 and what the [CHANGELOG](CHANGELOG.md) lists
since. What comes next is in the [roadmap](docs/ROADMAP.md).

---

## What does the framework do?

Language models are usually published for large PCs: several gigabytes in size and in formats a small board
cannot run efficiently. The framework takes such a model and prepares it for one specific board:

1. **Fetch:** a model from [Hugging Face](https://huggingface.co/) (for example
   `HuggingFaceTB/SmolLM2-135M-Instruct`) or a folder or file on your computer.
2. **Convert:** into a format the board understands: **GGUF** for the processor (CPU, via llama.cpp), **RKLLM**
   for the AI accelerator (NPU) of Rockchip chips, **RKNN** for vision and audio models on the NPU.
3. **Quantize:** store the model's numbers with fewer bits (for example 4 instead of 16). The model becomes much
   smaller and faster and loses a little quality.
4. **Deploy:** copy the result to the board over SSH and check it with checksums.

The conversion tools run in a Docker container on your PC, so you do not install any vendor SDKs yourself. The
container has no network access while it converts. Every build writes a manifest (`build_info.json`) with the
model files and their SHA256 hashes, plus a `Model_Card.md`.

For GGUF models the framework can also build llama.cpp for the board and install it there; the RKLLM and RKNN
runtimes stay yours to install (see [The board](#the-board)).

## Supported targets and formats

| Target | Status | Boards | Formats |
|---|---|---|---|
| Rockchip | official | RK3566, RK3568, RK3576, RK3588 | GGUF, RKLLM, RKNN |
| NVIDIA GPUs, AMD (Ryzen Z1 Extreme) | planned ([roadmap](docs/ROADMAP.md)) | – | – |
| Generic ARM64 CPU (`ARM64`) | official | `bcm2711` (Raspberry Pi 4), `bcm2712` (Raspberry Pi 5), `bcm2837` (Raspberry Pi Zero 2 W), `sm1` (Amlogic S905X3, S905D3), `sun50i-h616`, `sun50i-h618`, `sun50i-h6` (Allwinner H616, H618, H6), `sun55i-t527`, `sun60i-a733` (Allwinner T527, A733), `rk3399` (Rockchip RK3399) | GGUF |

You can add other hardware yourself: [docs/Module_Developer_Guide.md](docs/Module_Developer_Guide.md).

### Rockchip

The values below come from the `capabilities:` block in [`targets/Rockchip/target.yml`](targets/Rockchip/target.yml).
The GUI, the CLI, Ditto and the MCP server offer exactly these options and reject anything else.

| Board (`--board`) | CPU | NPU | RAM (max.) | Example boards |
|---|---|---|---|---|
| `rk3566` | 4× Cortex-A55 | 1 TOPS | 8 GB | Radxa ZERO 3W, Radxa CM3, ROCK 3C, Orange Pi 3B, CM4 |
| `rk3568` | 4× Cortex-A55 | 1 TOPS | 8 GB | ROCK 3A, Radxa E25, Banana Pi BPI-R2 Pro |
| `rk3576` | 4× Cortex-A72 + 4× Cortex-A53 | 6 TOPS | 16 GB | Radxa ROCK 4D, Orange Pi 4 Ultra, Zero 3W Pro, Banana Pi BPI-M5 Pro, BPI-CM5 Pro |
| `rk3588` | 4× Cortex-A76 + 4× Cortex-A55 | 6 TOPS | 32 GB | Radxa ROCK 5B, 5B+, 5T, 5 ITX, ROCK 5A, 5C, CM5 (RK3588S), ROCK 5C Lite, E52C, E54C (RK3582), Orange Pi 5, 5B, 5 Pro, CM5, CM5 Tablet, Tab (RK3588S), Orange Pi 5 Plus, 5 Max, 5 Ultra, 900, AI Max, Banana Pi BPI-M7, BPI-W3, BPI-M7S (RK3588S) |

A board with an RK3588S is an `rk3588`: its probe finds that board whether its kernel names the SoC `rk3588s`
(mainline Linux) or `rk3588` (Orange Pi's own kernel). An RK3582 (two Cortex-A76, four Cortex-A55, an NPU of up to
5 TOPS) is an `rk3588` too: its device tree names the RK3588S last, and Radxa names the rk3588 platform for RKNN and
RKLLM on it. The board lists name these chips as entries of their own that point to `rk3588`, with the reason and its
source: `rk3582`, `rk3588s` and `rk3588j` (the industrial-grade RK3588), in the Builder (the entry's tooltip),
`llm-cli targets boards Rockchip` (a note line) and the AI tools (`variants`). Choosing one builds `rk3588`, and the
build says so; a target declares its own chips under `capabilities.variants`.

| Format (`--format`) | Runs on | Input | Boards | Quantizations | Default |
|---|---|---|---|---|---|
| `gguf` | CPU (llama.cpp v0.6.0) | Hugging Face model | all four | 35 llama.cpp types, e.g. `Q4_K_M`, `Q4_0`, `IQ4_NL`, `IQ4_XS`, `Q5_K_M`, `Q6_K`, `Q8_0`, `F16` | `Q4_K_M`; `Q4_0` on rk3566/rk3568 |
| `rkllm` | NPU, language models (RKLLM-Toolkit 2.0.0, or 1.3.1 with `--toolkit 1.x`) | Hugging Face model | rk3588, rk3576 | rk3588: `w8a8`, `w8a8_g128`, `w8a8_g256`, `w8a8_g512`, and with 2.0.0 `w4a8`, `w4a16` · rk3576: `w4a16`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128`, `w8a8` | `w8a8` (rk3588), `w4a16` (rk3576) |
| `rknn` | NPU, ONNX vision/audio models (RKNN-Toolkit2 2.3.2) | local `.onnx` file | all four | `fp16`, `i8` | `fp16` |

<details>
<summary>All GGUF quantization types</summary>

`Q4_K_M`, `Q4_0`, `IQ4_NL`, `IQ4_XS`, `Q5_K_M`, `Q6_K`, `Q8_0`, `Q4_1`, `Q5_0`, `Q5_1`, `Q2_K`, `Q2_K_S`,
`Q3_K_S`, `Q3_K_M`, `Q3_K_L`, `Q4_K_S`, `Q5_K_S`, `IQ1_S`, `IQ1_M`, `IQ2_XXS`, `IQ2_XS`, `IQ2_S`, `IQ2_M`,
`IQ3_XXS`, `IQ3_XS`, `IQ3_S`, `IQ3_M`, `TQ1_0`, `TQ2_0`, `MXFP4_MOE`, `Q1_0`, `Q2_0`, `F16`, `BF16`, `F32`

Every quantization method of `llama-quantize` at the pinned llama.cpp (`COPY` aside, which quantizes
nothing); its short names `Q3_K`, `Q4_K` and `Q5_K` are accepted for `Q3_K_M`, `Q4_K_M` and `Q5_K_M`.
</details>

- **RK3566 and RK3568** are not supported by RKLLM; use GGUF there. `Q4_0` and `IQ4_NL` are repacked for fast
  ARM kernels.
- **Importance matrix (IMatrix):** GGUF only. It improves low-bit quantization. `IQ1_S`, `IQ1_M`, `IQ2_XXS`,
  `IQ2_XS`, `IQ2_S`, `IQ2_M`, `IQ3_XXS`, `IQ3_XS` and `Q2_K_S` require it (`llama-quantize` refuses them without
  one). It is on by default for the GGUF types below 5 bits per weight (`--no-imatrix` turns it off for a build,
  the setting `default_enable_imatrix` for all). Without your own text file (`--dataset`, or the setting
  `default_calibration_dataset`) the framework uses its shipped calibration text
  ([data/calibration](data/calibration/README.md)).
- **Calibration data:** optional for RKLLM and RKNN. RKNN `i8` needs a list of sample inputs (paths relative to
  the list file).
- Common spellings are accepted and translated, for example `INT8` → `Q8_0` for GGUF or `int4` → `w4a16` for
  RKLLM. Board names are not case-sensitive.

### Generic ARM64 CPU (Raspberry Pi, Orange Pi, Banana Pi)

The target `ARM64` ([`targets/ARM64/target.yml`](targets/ARM64/target.yml)) builds GGUF models and llama.cpp's
`llama-cli` and `llama-server` for 64-bit ARM boards that need no vendor SDK. A board id is the SoC that the board's
hardware probe reports, so a probed board finds its board by itself.

| Board (`--board`) | CPU | Build flags | RAM (max.) | Recommended, in this order | Example boards |
|---|---|---|---|---|---|
| `bcm2711` | 4× Cortex-A72 (Armv8-A) | `-march=armv8-a` | 8 GB | `Q4_K_M`, `Q4_0`, `IQ4_XS`, `Q5_K_M` | Raspberry Pi 4 Model B, Pi 400, Compute Module 4 |
| `bcm2712` (default) | 4× Cortex-A76 (Armv8.2-A, dot product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 16 GB | `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0` | Raspberry Pi 5, Pi 500, Compute Module 5 |
| `bcm2837` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 512 MB (Pi 3: 1 GB) | `IQ4_XS`, `IQ3_M`, `IQ2_M`, `Q4_0` | Raspberry Pi Zero 2 W; Raspberry Pi 3 Model B, B+, Compute Module 3 |
| `sm1` | 4× Cortex-A55 (Armv8.2-A, dot product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 4 GB | `Q4_0`, `IQ4_NL`, `Q4_K_M` | Banana Pi BPI-M5, BPI-M2 Pro (Amlogic S905X3), Orange Pi 3 Plus (S905D3) |
| `sun50i-h616` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi Zero 2, 400; Orange Pi Zero 3 and Zero 2W on Orange Pi's own kernel |
| `sun50i-h618` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi Zero 3, Zero 3 Plus, Zero 2W, Banana Pi BPI-M4 Berry, BPI-M4 Zero |
| `sun60i-a733` | 2× Cortex-A76 + 6× Cortex-A55 (Armv8.2-A, dot product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 16 GB | `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0` | Orange Pi 4 Pro, Zero 3W, Zero 4, Radxa Cubie A7A, A7Z, A7S (Allwinner A733) |
| `sun55i-t527` | 8× Cortex-A55 (Armv8.2-A, dot product, FP16) | `-march=armv8.2-a+dotprod+fp16` | 4 GB | `Q4_0`, `IQ4_NL`, `Q4_K_M` | Orange Pi 4A, Avaota A1 (Allwinner T527), Radxa Cubie A5E (A527) |
| `rk3399` | 2× Cortex-A72 + 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 4 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi 4, 4B, 4 LTS, 800, Radxa ROCK Pi 4 |
| `sun50i-h6` | 4× Cortex-A53 (Armv8-A) | `-march=armv8-a` | 2 GB | `Q4_K_M`, `IQ4_XS`, `Q4_0` | Orange Pi 3, 3 LTS, Lite 2, One Plus (Allwinner H6), PC 2, Prime, Zero Plus (H5), Win (A64) |

- One format, `gguf`, with the same 35 types as Rockchip; the default is the first recommended type of the board
  (`Q4_K_M`, `IQ4_XS` on the Zero 2 W, `Q4_0` on the S905X3 and the T527).
- On the boards with Cortex-A76 and A55 cores every recommended type is repacked by llama.cpp for its dot product
  kernels; the Cortex-A72 and Cortex-A53 have no dot product, so nothing is repacked there and quality per bit decides.
- Allwinner's own kernels name a chip otherwise than mainline Linux does, for example `sun60iw2p1` for the A733 and
  `sun55iw3p1` for the T527. The target knows both names (`capabilities.variants`), so the probe finds the board on
  either kernel. The A527, A523, H5 and A64 are entries of their own there: they have the cores of the T527 and of
  the H6 and use those boards.
- The A733 and the RK3399 have fast and slow cores. Without a number llama.cpp starts one thread per core, the slow ones
  included; finding the faster choice by a measurement on the board is **planned** ([roadmap](docs/ROADMAP.md)).
- The NPUs of the A733 and the T527 are not used: GGUF models run on the CPU.
- The Raspberry Pi Zero 2 W has 512 MB for the system and the model: the smallest types come first, a model of about
  1B is at the board's limit even at 2 to 3 bits, and the board measurement (the board test's benchmark) decides
  the context.
- Its profile says which model sizes suit which tasks (`model_sizes`, the board's tooltip in the Builder, a line of
  `llm-cli targets boards ARM64` and a fact of the AI's start question): models of about 135M to 360M parameters run
  smoothly and suit narrow tasks (switching a light or the watering through an MQTT trigger, recognising a command,
  a fixed tool call), not chat or writing code; from about 1B the memory warning applies and you decide.
- A profile recommends, it never caps: a larger model is built and deployed when you want it. After the build a
  warning names its memory against the board's (it will swap and run much slower); the board's start script runs a
  model its measurement says does not fit only with the context you give (`-c`), and the board bundle only after
  your own `--accept-memory-risk` (or the checkbox in the Board bundle window; never an AI).
- Orange Pi and Banana Pi boards with a Rockchip SoC are boards of the Rockchip target (see above), except
  those with an RK3399: that chip has no NPU, so they are boards of this target. Not served yet: boards with an Amlogic
  G12B and RISC-V boards.
- **Status:** the target and the profiles are built from each chip's data and the build recipe and are tested in the
  framework's own tests; none of these boards has been run with a build of this target yet (a Raspberry Pi 4 or 5, the
  Zero 2 W, the Allwinner and Amlogic boards). The measured tokens per second that confirm the order of recommended
  types are **planned** ([roadmap](docs/ROADMAP.md)); until then a profile is a well-founded recommendation, not a
  measurement.
- Every build also makes the board package with `llama-cli` and `llama-server` cross-built for the board: from the
  board's stored probe when there is one, else from the CPU features every chip of the board has. Install the
  board's 64-bit system (the 64-bit Raspberry Pi OS on a Raspberry Pi): a 32-bit system is refused.
- No vendor SDK: the pre-flight check before a build has nothing to ask of the board.

---

## Requirements

**Your PC (the "host")**

- An **x86-64 computer** (Intel or AMD). The Rockchip build image installs Rockchip's toolkits as x86-64 Linux
  packages.
- **Linux** with one of the package managers the installer uses: `apt` (Debian, Ubuntu, Raspberry Pi OS and the
  systems built on them), `dnf` (Fedora, RHEL, CentOS Stream, Rocky Linux, AlmaLinux, Oracle Linux, Amazon Linux),
  `zypper` (openSUSE, SLES) or `pacman` (Arch, Manjaro, EndeavourOS); on Alpine it sets up Docker only (see
  [Installation](#installation)). Or **Windows** with Docker Desktop.
- **Python 3.11 to 3.14.**
- **Docker:** on Linux, Docker Engine (the installer sets it up if it is missing); on Windows, **Docker Desktop**
  with the **WSL 2 backend**, installed and running before you install the framework.
- **Disk space:** at least 20 GB free for the build image, downloaded models and results. Every check keeps a
  reserve free (2 GiB or 2 % of the disk, whichever is larger) beside what running builds and downloads
  reserved; `llm-cli mojo` warns below twice the reserve and reports an error below it. Large models need 2 to 3
  times their size during conversion.
- **Internet access** for the installation, the first image build and model downloads.

**The board (only for deployment)**

- Linux with an SSH server, a user account you can log in to, and the tools `unzip` and `sha256sum`.

---

## Installation

### Linux

Get the repository from
[github.com/Smilez1985/LLM_Cross-Compiler_Framework](https://github.com/Smilez1985/LLM_Cross-Compiler_Framework)
(`git clone https://github.com/Smilez1985/LLM_Cross-Compiler_Framework.git`, or download it as a ZIP file). Up to
release 3.0.0 it was called `llm_conversion_framework`; GitHub forwards the old address. Open a terminal in the
repository folder and run:

```bash
sudo ./install.sh
```

The installer:

1. checks the internet connection (HTTPS to the package index `pypi.org`, or `PIP_INDEX_URL` if you set a
   mirror; behind a proxy start it with `sudo -E` so `https_proxy` is kept; a wrong clock is named and, with your
   yes, set: see [When HTTPS fails](#when-https-fails-a-wrong-clock); offline there is no check), finds the Linux family from
   `/etc/os-release` (`ID`, then `ID_LIKE`, with the same table as the hardware probe) and its package manager, and
   checks Python: if no Python 3.11 to 3.14 is there, it installs the distribution's own package (`python3`; on
   RHEL 8/9 and their rebuilds and on openSUSE Leap 15, whose `python3` is older, a numbered one such as
   `python3.12` or `python312`). On SLES these come from SUSE's Python 3 Module, which is off by default: when none
   is there, the installer asks whether to switch it on (`SUSEConnect -p sle-module-python3/<version>/<arch>`, e.g.
   `sle-module-python3/15.6/x86_64`) and tries again; a system that is not registered stops with the registration
   step (`sudo SUSEConnect -r <code>`). Debian and Ubuntu ship `python3` without what a virtual environment needs:
   if it is missing, the installer adds only the package `python3-venv`; offline it stops and names it,
2. keeps a container engine that already answers (a Docker service, Docker Desktop or your own rootless Docker: nothing
   is installed beside it, and if your account is in the group `docker` the installer says what that means and changes
   nothing; `--engine=podman` or `--engine=docker` says you want another and turns this off), and sets one up only where
   none answers. That one runs with your own rights (the default: no standing rights that can do more than
   needed): **rootless Podman** from the distribution's own sources (`podman`, plus `podman-docker` for the `docker`
   command where it exists and no Docker is installed; on Debian and Ubuntu also `uidmap`, `slirp4netns` and
   `dbus-user-session`, on Alpine `shadow-uidmap`), a sub-id range for your account (65536 ids each in `/etc/subuid`
   and `/etc/subgid`, only where you have none; an existing range stays) and Podman's Docker-compatible socket for
   your user (`systemctl --user enable --now podman.socket`). With `--engine=docker`, or where Podman cannot be
   installed, **rootless Docker** instead: Docker CE from Docker's repository with the checked key (below) plus
   `docker-ce-rootless-extras`, the Docker service that runs as root switched off, and `dockerd-rootless-setuptool.sh
   install` run as you; where Docker publishes no repository for it, Podman comes instead. There is no `docker` group:
   the framework finds the rootless engine by itself and prefers it to a Docker daemon that runs as root. If your
   account is already in the group `docker`, the installer says what that means and how to leave it (`sudo gpasswd -d
   USER docker`); it never takes you out itself. Under Podman, Docker's GPU request and BuildKit are not available
   ([Features](docs/Features.md#podman-instead-of-docker)); rootless Docker has both.

   **Docker as root only when you ask for it:** `sudo ./install.sh --rootful` installs Docker if it is missing (the
   ways below) and adds your user to the group `docker`, after a warning: your account then has root-equivalent
   rights on this computer, permanently, also while the framework is not running. Docker always comes through the
   package manager of the system and never with a downloaded script. Every package manager checks signatures its own
   way, and a third-party repository is trusted only after its key matches a fingerprint pinned in `install.sh`
   (the same for rootless Docker):
   - **Debian, Ubuntu, Raspberry Pi OS** and systems built on Ubuntu or Debian such as Linux Mint, Pop!_OS or LMDE:
     Docker's official apt repository (32-bit Raspberry Pi OS gets Debian's armhf packages, as Docker's guide says;
     a system built on Ubuntu or Debian gets the packages of the release it is built on). The downloaded key file
     must hold exactly that one key with the fingerprint Docker's install guide publishes
     (`9DC8 5822 9FC7 DD38 854A E2D8 8D81 803C 0EBF CD88`); apt then checks every package against the signed package
     lists.
   - **The RHEL family, one rule:** Fedora, RHEL and CentOS Stream get Docker CE from Docker's rpm repository for
     their own system, Rocky Linux, AlmaLinux, Oracle Linux and the other RHEL rebuilds from Docker's RHEL repository
     (`download.docker.com/linux/rhel/<RHEL version>`); the key is trusted only with the fingerprint Docker's guide
     publishes (`060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`) and dnf checks the signature of every package.
     With `--rootful` or `--engine=docker`, Docker CE comes first here (BuildKit, for example for Hailo). Podman is the
     fallback: when Docker publishes nothing for this architecture or release, the repository cannot be reached, the
     key does not match or you say no to what dnf would remove, `podman-docker` (Podman
     with the `docker` command) comes from the distribution's own sources. There is no `docker` group then; the
     installer switches on Podman's Docker-compatible socket for your user (`systemctl --user enable --now
     podman.socket`), and the framework finds it by itself (it sets `DOCKER_HOST` when no Docker daemon is there).
     What Podman cannot do is listed in [Features](docs/Features.md#podman-instead-of-docker); to switch later:
     `sudo dnf remove podman-docker`, then `sudo ./install.sh` again.
   - **Packages dnf would remove (the whole RHEL family):** before it installs Docker CE, dnf works out what it would
     have to remove or replace for it (`podman-docker`, and on RHEL 8 systems also `runc`, `podman`, `buildah`,
     `containers-common`, ...) in a trial run that changes nothing. The installer names exactly these packages and
     asks you; only a yes removes them (`dnf --allowerasing`, never without asking, and never a silent replacement
     through a package's obsoletes). A no, or no terminal to answer on, removes nothing, and Podman comes as the
     fallback. `./install.sh --dry-run` says which way it would take and why. Amazon Linux and the other systems
     built on Fedora keep the distribution's own package (below).
   - Where Docker publishes no repository, the distribution's own package: `moby-engine` on other systems built on
     Fedora; `docker` on Amazon Linux, on openSUSE and SLES (on SLES from the Containers Module: when the package is
     missing, the installer asks you before it switches the module on with `SUSEConnect`, as for the Python 3
     Module; a no or an unregistered system stops with the step to take) and on Arch, Manjaro and EndeavourOS (with `docker-buildx`; the installer never
     runs `pacman -Sy`, a partial upgrade: if pacman cannot find a package, update the system with `sudo pacman -Syu`
     first).
   - **Alpine:** `docker` from Alpine's community repository (switched on in `/etc/apk/repositories` if needed). The
     framework itself cannot run on Alpine (musl): its pinned Python packages include onnxruntime, which has no musl
     build. The installer stops after Docker and points you to the framework image you build on this computer
     ([The framework in a container](docs/Container_Setup.md)); its build script also needs `git` and GNU `tar`,
     which Alpine does not bring (busybox's `tar` is not enough), so the installer adds them first (`apk add git
     tar`).
   - On ARMv6 (Raspberry Pi 1, Zero), when a key does not match, or on any other system (such as Gentoo, Void or
     NixOS) it stops, says why and points you to [Docker's install guide](https://docs.docker.com/engine/install/);
     install Docker yourself and start `install.sh` again. On such a system it installs nothing else either: what it
     needs (see [Requirements](#requirements)) is up to you.

   With `--rootful` it then adds your user to the `docker` group and says what that means: members of the group
   control the Docker service, which runs as root, so every program that runs as your user can get root rights on
   this computer (`sudo gpasswd -d USER docker` undoes it),
3. copies the files the repository ships to `/opt/llm-cross-compiler-framework` (owned by your user, until the framework writes nothing there: see
   [Several people on one computer](#several-people-on-one-computer); `rsync` comes from
   the package manager if it is missing, and so does 7-Zip, which the harness take-in uses for 7z, rar, iso and disk
   images: the package `7zip`, on apt and dnf otherwise `p7zip`; when it cannot be installed the installation goes on)
   and lists them in `.lcf-installed-files`. Running it again updates those files
   and removes only files that an earlier run copied and the repository no longer ships; everything else there stays:
   your own targets (module wizard, `llm-cli module create`), installed community packs, `configs/config.yml`, builds,
   cache and models. Start updates in the repository folder: the copy of `install.sh` in `/opt` copies and removes
   nothing,
4. creates a virtual environment (`.venv`) there with the newest compatible versions, on every run and every update:
   it resolves them fresh with uv inside the ranges of `pyproject.toml`, taking only versions released at least 5
   days ago, audits them with pip-audit, installs them with their hashes and checks the new environment (every
   dependency and the framework's core modules import, `llm-cli --help` works). If any of that fails (no network, a
   known vulnerability, a failed check), it installs the tested set the repository ships instead (`uv.lock`, exported
   as `requirements-gui.txt`: everything in `requirements.txt` plus the GUI's PySide6; with `--headless` only
   `requirements.txt`) and says why. Your earlier `.venv` waits aside until the new one passed; if even the tested
   set fails, it comes back unchanged and the installer stops. `--offline` (or `LCF_OFFLINE=1`) installs the tested
   set without resolving, from a preload (see [A computer without any network](#a-computer-without-any-network-the-preload)). pip is the one that comes with Python (it is not upgraded: that would download it without
   a checksum),
5. creates the launcher `/usr/local/bin/llm-framework`, which starts the GUI from a terminal, and puts
   **LLM Cross-Compiler Framework** into your application menu (your own entry in `~/.local/share/applications`,
   written as you; it starts without a terminal window; `llm-cli launcher` shows, repairs or removes it),
6. sets up Ditto's local model server (`llm-cli ditto runtime ensure`, run as you, never as root): bare metal by
   default, in Docker when you choose it or when bare metal is not possible here. If Ditto is there already, it does
   nothing. If it fails, the installer says why and finishes anyway. Before a model is downloaded you see its size
   and licence. See [Offline mode](#offline-mode-the-managed-local-model).

Choose the Ditto step with `sudo ./install.sh --ditto=auto|bare-metal|docker|skip` (default `auto`). For an unattended
run set `LCF_DITTO` instead (for example `sudo LCF_DITTO=auto ./install.sh`): then nothing is asked, and a model under
a permissive licence (such as Apache 2.0) is downloaded after its size and licence are shown.

Inside the Ditto step the installer can also offer a search engine for Ditto's web search (SearXNG), and only there: it is not
asked with `--ditto=skip`. It says what it installs (about 200 MB in a folder of your own, no Docker, no administrator rights, it
runs only while a search needs it) and asks, with No as the default; without a terminal it sets up nothing. Choose with
`--searxng=ask|own|container|skip` (default `ask`; `LCF_SEARXNG` for an unattended run; `container` is only for whoever wants Docker
or Podman). The web search also works without it, with search APIs and keys of your own.

The installer also asks for the framework mode: private or enterprise; Enter keeps the current mode on an update (the prompt shows it as the default, `[P/e]` or `[p/E]`) and picks private on a fresh install. Enterprise takes only OpenSSH with sudo on a board; `--mode=private|enterprise` (or `LCF_MODE`) answers it for an unattended run, and you change it later in File > Settings... or with `llmcf config set framework_mode`.

The installer also sets up the account `llmcf` and its service `llmcf-store` on Linux and Windows (not in a container,
not on macOS): a system account without sign-in that will own what an AI reads and learns from, so that no program of
your own account can change it ([decision](docs/DESIGN.md#decision-round-146)). On Linux it is a systemd service with
its data in `/var/lib/llmcf`, on Windows a service run by NSSM with its data in `%ProgramData%\llmcf`; Python must then
be installed for all users (the installer installs it that way). It then asks once, as you, where the knowledge base
and Ditto's archive are kept: Qdrant Edge (Enter, the default) or a Markdown vault you can read in Obsidian
(`--knowledge-store=qdrant-edge|vault`, or `LCF_KNOWLEDGE_STORE`, for an unattended run; later
`llm-cli knowledge storage choose`). If an account named `llmcf` is already there that the installer did not create,
it leaves that account and its group alone and uses the name `llmccf` for its own. A failure never stops the installation: the framework then works
in your own account, as before, and `llmcf mojo` says which of the two is in use. The uninstaller always removes the service, and
the account `llmcf` after a yes of its own; the data in `/var/lib/llmcf` or `%ProgramData%\llmcf` always stay
([decision](docs/DESIGN.md#decision-round-146)).

To see what the installer would do on this computer without changing anything, run `./install.sh --dry-run` (no
`sudo` needed): it names the family, the package manager, the packages, the repositories and the key
fingerprints, calls no package manager and downloads nothing. It ends with exit code 0 when the installation
would go through and 1, with the reason, when it would stop.

On a server without a display, `sudo ./install.sh --headless` (unattended: `LCF_HEADLESS=1`) leaves the GUI out:
the command line and the MCP server need no Qt. `llm-framework` then says how to add the GUI later.

After `--rootful`, log out and back in once so the `docker` group takes effect. Then start the GUI with `llm-framework`. `llm-cli mojo` says whether the engine runs rootless and names a group with root effect your account is in.

### Windows

1. Nothing to install beforehand: when Docker Desktop or another container engine already answers, the installer keeps
   it and installs nothing beside it (a Docker that is installed but not running gets a note to start it, and no Podman
   next to it). Otherwise it sets up Podman (`winget install RedHat.Podman`) with a Podman
   machine, rootless by default (`podman machine init`, `podman machine start`, for the person who is signed in).
   Docker Desktop only with `install.bat --rootful`, after a warning: its group `docker-users` gives the account
   administrator-equivalent rights, permanently. If your account is in `docker-users`, the installer says so.
2. Right-click `install.bat` and choose **Run as administrator**.

The installer checks for Python (installs Python 3.13 with `winget` if none is found, then requires 3.11 to
3.14), copies the framework to `C:\Program Files\LLM-Cross-Compiler-Framework`, creates `.venv` there with the
newest compatible versions the same way as on Linux (resolved fresh, 5 days old at least, audited, checked; else the
tested `requirements-gui.txt`, with the GUI; `install.bat --offline` or `LCF_OFFLINE=1` takes the tested set at
once; the earlier `.venv` comes back when nothing works), and puts a **LLM-Cross-Compiler-Framework** shortcut into the Start menu and, unless you answer no to its question
(`install.bat --no-desktop-shortcut` or `LCF_DESKTOP_SHORTCUT=0` for an unattended run), on the public desktop; every
account on the computer sees them. The shortcuts start the GUI with `pythonw.exe`, so no console window opens;
`start_framework.bat` in the program folder starts it with a console, for troubleshooting. When no 7-Zip is found (`7z` or `7zz` on the PATH, or
`C:\Program Files\7-Zip\7z.exe`), it installs it with `winget install -e --id 7zip.7zip` for the harness take-in
(7z, rar, iso and disk images); a failure is a warning, the installation goes on. The Ditto step is the same as on Linux (`install.bat --ditto=...` or
`LCF_DITTO`); it runs only for the person who is signed in. In this version Windows has no self-built server and
no Docker mode for Ditto yet, so the step says so and the installation goes on.

Conversions on a Windows host have not been verified yet (see [Known gaps](#known-gaps)).

### When HTTPS fails: a wrong clock

When the check of the package index (or the download of Docker's key) fails on the certificate or the TLS handshake,
the installer compares this computer's clock with the `Date` header of the server (read for this purpose only). A
clock that is off by more than five minutes is named with both times and the fix (`sudo timedatectl set-ntp true`; on
a computer that also starts Windows, `sudo timedatectl set-local-rtc 1` or Windows set to UTC), and the installer
offers to set it for you (`timedatectl set-ntp true`), only after your yes; it then checks again. Only when the clock
is right does it point to a proxy or a mirror. `install.bat` does the same with Windows' time service (`w32tm
/resync`).

### A computer without any network: the preload

`--offline` (or `LCF_OFFLINE=1`) never tries the network: no HTTPS check, no fresh resolve, no package manager, and
Ditto's runtime is left for later (`llm-cli ditto runtime import`). The Python packages then come from a **preload**,
one archive made on a computer with a network:

- Started offline without one, the installer writes `preload.sh` and `preload.ps1` for exactly this computer
  (platform, Python, glibc, with or without the GUI) into `llmcf-preload-scripts/` of the repository folder, says
  what they fetch, and waits for the archive's path. Copy either script to a computer with a network (it needs only
  Python 3 with pip, not the repository), run `sh preload.sh` or `powershell -ExecutionPolicy Bypass -File
  preload.ps1`, carry the `llmcf-preload-....tar.gz` back (a USB stick) and type its path. Without a terminal the
  installer stops with these steps instead of waiting.
- Or make it beforehand in the repository on the computer with a network: `./preload.sh` (this computer), or for
  another one `./preload.sh --target linux-aarch64 --python 3.12 --glibc 2.36 [--headless] [--os-release FILE]`;
  on Windows `preload.ps1 [-Target windows-amd64] [-Python 3.13] [-Headless]`. Then
  `sudo ./install.sh --offline --preload FILE [--preload-sha256 HEX]` (Windows: `install.bat --offline
  --preload=FILE`, or `LCF_PRELOAD` for a path with spaces).

The archive holds the lock's packages for the target (a wheel where there is one, else the package's source archive
with setuptools and wheel to build it offline), uv, the list of system packages the installer would install there
(`system-packages.txt`) and `SHA256SUMS`. The installer refuses an archive with a link, a path outside its folder or
a file that does not match `SHA256SUMS`, names a platform, Python or lock that does not fit, with the command for one
that does, and installs every package against the lock's own hashes with no package index. It prints the archive's
sha256 for you to compare with the one `preload.sh` printed (or checks it with `--preload-sha256`). What it cannot
install offline (Python or rsync if missing, a container engine, 7-Zip) is named; a missing container engine or 7-Zip
does not stop the installation. With your own mirror (`PIP_INDEX_URL` or `PIP_FIND_LINKS`) `--offline` needs no
preload.

### Several people on one computer

One installation serves everyone on the computer. When another account starts `sudo ./install.sh` and the
installation in `/opt` has the same version and files as its repository folder, the installer copies nothing and
builds no `.venv`: it only adds that account to the group `llmcf` (log out and back in once), creates its own
`~/.llm-framework` and sets up the container engine, the framework mode and Ditto for that person. A different
version is an update of the shared part, and everyone's own folders stay as they are. The installer records who
installed (`.lcf-installed-by`) and what (`.lcf-installed-state`). Once the framework writes nothing into `/opt` any
more (a coming release), the shared part belongs to root and is only readable for the group `llmcf`; until then it
goes to the installing account as before. On Windows the program folder is readable for every account anyway; a
second account gets no new copy, and the shortcuts are in the Start menu and on the public desktop. On Linux each
person's run of the installer writes that person's own application-menu entry.

### An installation from before the rename

Up to release 3.0.0 the repository was called `llm_conversion_framework`, and the installers named their folders
and the desktop shortcut after it (LLM Conversion Framework). Such an installation stays as it is: the installers
never change or delete it, they say that it is there and how to remove it.

- **Linux:** the new installation goes to `/opt/llm-cross-compiler-framework`, and `llm-framework` starts the new
  one. If `/opt/llm-conversion-framework` exists, `install.sh` copies the files of yours from its `configs/` that the
  new installation does not have yet (never over an existing file, never through a link): the settings
  `config.yml` and a `framework.yml` you wrote. It names what it does not take over: builds, cache and models (`output/`,
  `cache/`, `models/`) and targets or packs of yours under `targets/` and `community/`. Copy what you still need,
  look at what is left (`ls -la /opt/llm-conversion-framework`), then remove the old folder with the uninstaller,
  which asks about it on its own.
  `install.sh` also writes down in `install-manifest.json` (in the installation folder) the packages it installed
  **itself**: only those that were not installed before, so a Python or an rsync that was there is never written down and
  never removed.
- **Uninstalling on Linux:** `sudo ./scripts/uninstall.sh` first shows the installation folder with everything in it and
  asks whether it goes, with the launcher `/usr/local/bin/llm-framework` and your menu entry; without an answer nothing
  is removed. If files are in it that the installer did not bring (targets, builds or settings of yours), it names them
  and you choose: back them up into a new folder in your home, keep them, remove everything, or stop. Only after your
  yes come the service `llmcf-store`, the account `llmcf` and each package the installer installed, with a question of
  its own, a warning and No as the answer; a package goes only when no other package needs it (`dpkg -r`, `rpm -e` and
  `pacman -R` refuse otherwise). Your folder `~/.llm-framework` has its own question, also when the installation stays:
  keep it, set it aside, or remove it. The group `llmcf` goes when nobody is left in it. The data in `/var/lib/llmcf`
  always stay. `--dry-run` only shows what it would ask about; what could not be removed is listed at the end.
- **Windows:** the new installation goes to `C:\Program Files\LLM-Cross-Compiler-Framework` with the shortcut
  **LLM-Cross-Compiler-Framework**; the old shortcut **LLM-Conversion-Framework** still starts the old installation.
  `scripts\Uninstall-LLM-Cross-Compiler-Framework.bat` finds both installations, lists for each one what it
  removes (the folder with everything in it and its shortcut) and asks first; without an answer nothing is removed.
  The installer writes down in `install-manifest.json` what it installed **itself**: a Python, a 7-Zip or a container
  engine that was there before is never written down and never removed, because other programs may need it. What it did
  install is shown by the uninstaller, and each system program is asked about on its own, with a warning and No as the
  answer. The search engine of the web search, in your own folder, is removed with the same question.
- **Your personal folder** `~/.llm-framework` (Windows: `%USERPROFILE%\.llm-framework`) belongs to neither
  installation and stays as it is. The key of the credential vault is kept under the keyring service
  `llm-cross-compiler-framework`; entries under `llm-conversion-framework` are not read.
- **AI apps connected over MCP** (Claude Code, Claude Desktop, VS Code) start the Python of the installation they
  were set up from. Before you remove the old installation, set them up again from the new one: `llm-cli mcp config`
  run with the new installation's Python ([Quick start: AI clients over
  MCP](#quick-start-ai-clients-over-mcp-claude-code-claude-desktop-vs-code)), or **Security > AI App Connections
  (MCP)...**.
- **The framework container:** an image you build now has its program folder at `/opt/llm-cross-compiler-framework`.
  `make` keeps a container built before the rename as long as it holds targets or packs of yours in
  `/opt/llm-conversion-framework`, and lists them ([docs/Container_Setup.md](docs/Container_Setup.md)).

### In a container (server, NAS, Proxmox)

No framework image is published or pulled: you build the image on your own computer, and it runs the same
installation inside the container as above (`install.sh`), from exactly the files the repository ships. It is
headless (CLI and MCP server); the GUI is an explicit option.

```bash
make build      # scripts/build_container_image.sh: checks Docker, builds lcf-framework:local here, prints how to run it
make up         # starts the container lcf-framework; your data lives in the volume lcf-data
docker exec -it lcf-framework llm-cli mojo
```

AI clients reach its MCP server over stdio (`docker exec -i lcf-framework llm-cli mcp serve`, from another computer
over SSH to the host). The container builds no models itself (it has no Docker inside). Setup, the credential vault,
data, the GUI and updates: [docs/Container_Setup.md](docs/Container_Setup.md).

### Calling `llm-cli`

The installers do not put `llm-cli` on your PATH. Use the framework's Python from the installation folder:

```bash
# Linux
cd /opt/llm-cross-compiler-framework
.venv/bin/python -m orchestrator.cli --help
```

```bat
:: Windows (Command Prompt)
cd /d "C:\Program Files\LLM-Cross-Compiler-Framework"
.venv\Scripts\python.exe -m orchestrator.cli --help
```

On Linux you can make a shortcut that works from any folder:

```bash
alias llm-cli='PYTHONPATH=/opt/llm-cross-compiler-framework /opt/llm-cross-compiler-framework/.venv/bin/python -m orchestrator.cli'
```

In a development setup (see [CONTRIBUTING.md](CONTRIBUTING.md)) the command `llm-cli` exists after
`uv sync`. The examples in this README use `llm-cli`.

### Where your files are

| What | Where |
|---|---|
| Program and Python environment | Linux: `/opt/llm-cross-compiler-framework` · Windows: `C:\Program Files\LLM-Cross-Compiler-Framework` |
| Finished models | The output folder `~/llmcf/output` (Windows: `%USERPROFILE%\llmcf\output`), set once with **File > Output Folder...** or `llm-cli config output-folder`; in the GUI a save dialog opens there for every finished build |
| Builds not saved yet, cache, downloaded models, calibration datasets, logs | `output/` (the framework's build folder; earlier builds stay there and stay listed), `cache/`, `models/`, `datasets/` and `logs/` in the personal folder below (Windows: `%USERPROFILE%\.llm-framework\output` and so on); created when they are first needed. The settings `build_dir`, `cache_dir`, `models_dir`, `datasets_dir` and `logs_dir` set other folders |
| Your own targets and installed community packs | `targets/` (module wizard, `llm-cli module create`, Ditto, AI apps, target packs; read after the targets the framework ships) and `community/` (recipe, knowledge and block packs, your own blocks) in the personal folder below; the setting `user_targets_dir` sets another targets folder |
| Settings (`config.yml`) | The personal folder below; `LLM_FRAMEWORK_CONFIG_DIR` sets another folder |
| Personal state: tool permissions, audit log, SSH key and known devices, MCP token, chat history, input history, knowledge base, local model server, community index cache | `~/.llm-framework` (Windows: `%USERPROFILE%\.llm-framework`); `LLM_FRAMEWORK_HOME` sets another folder |
| API keys and tokens | encrypted (AES-256-GCM) in `~/.llm-framework/secrets.store`; the key for it is kept in your operating system's keyring, or as you choose with the setting `secret_storage` |
| Models for Ditto's offline mode | `ditto/` in the models folder above (`LLM_FRAMEWORK_MODELS_DIR` sets another folder) |

The installation folder is shared by everyone who uses llmcf on the computer, and the framework never writes into it
while it runs: everything in the table except the program is yours alone. Only a git checkout your user can write to,
started directly (a developer's working copy), keeps `configs/`, `output/`, `cache/`, `models/`, `logs/`, new targets
and `community/` inside, as before. An earlier version kept them in the installation folder: at the first start after
the update the GUI asks whether to move yours into your personal folder (items that may belong to another account in
a question of their own), and the CLI names `llm-cli config take-over`, which does the same at any time. Nothing is
overwritten or deleted.

The installers create no data folders of their own.

---

## Quick start: the GUI

1. **Start** the GUI: **LLM Cross-Compiler Framework** in the application menu on Linux (or `llm-framework` in a
   terminal), the Start menu or desktop shortcut on Windows. When the GUI meets an error nobody caught, a dialog
   says so, with **Open Log Folder** and **Copy details** for a bug report (without secrets or your home folder).
2. **Language:** on the first start a dialog asks for English or German. The choice is saved as `language`.
3. **Tool permissions ("Ditto setup"):** decide once what Ditto and connected AI clients may do on their own:

   | Category | Recommended | Choices |
   |---|---|---|
   | Read information (targets, builds, logs, knowledge base) | Allow | Allow, Ask, Deny |
   | Change things on this computer (start or cancel builds) | Ask | Allow, Ask, Deny |
   | Reach other devices or delete data | Ask | Ask, Deny (never "Allow" for the whole category) |

   Below that you can set single tools differently. Change it later under **Tools > Tool Permissions (Ditto /
   MCP)...** or with `llm-cli tools permissions`.
4. **Health check (recommended):** `llm-cli mojo` checks Python, Docker, disk space, targets, security
   settings, tool permissions and the calibration data, and explains how to fix problems.

**Builder tab:** this is where you convert a model.

1. **Source Model:** a Hugging Face ID, or a local folder or file via the folder button.
2. **Target Hardware:** the target (profile). **Scan / Import...** reads a board's hardware: import a probe
   file, scan a board over SSH, or scan this PC.
3. **AI Optimization (Ditto):** optional. Tick **Enable Ditto AI Optimization**, then **Ask Ditto for Config**
   suggests format, quantization and optimization from the options the target offers. This needs a configured AI
   provider.
4. **Build Configuration:** format, board, quantization and optimization. Only combinations the target supports
   are offered. **Calibration:** importance matrix (GGUF) and a calibration file. **Use Host GPU for Build
   Process** passes a GPU into the container; Rockchip conversions do not need it.
5. **Start Build Pipeline:** the log appears on the right. The first build takes much longer because the Docker
   image with all toolkits is built first; later builds reuse Docker's build cache. **Cancel Build** stops the
   running build after a confirmation; nothing is written to the output folder then.

If a build fails because of a known problem, a **self-healing** dialog shows the cause and a proposed fix.
Nothing changes until you agree. The framework only applies a few fixed steps itself (fewer parallel compile
jobs after an out-of-memory error, removing its own images and the build cache when the disk is full, one retry
after a network error). Suggestions from an AI are only shown as advice.

**AI chat panel on the right:** talk to Ditto (see [Ditto](#ditto-the-built-in-assistant)); questions that wait for
you and what AI apps did for you arrive there too. F9 or **View > AI Chat Panel** shows or hides it. **Deployment
tab:** copy a finished build to a board. **Auto-Tuning tab:** measure which quantization of a model gives the best
quality that fits a board ([Features](docs/Features.md#auto-tuning-the-best-quantization-for-a-board-measured)).
**Models tab:** every downloaded model and every build in one list, with Open Folder, Build Info..., Deploy...,
Benchmark... and Delete... ([Features](docs/Features.md#the-models-tab-every-model-and-build-in-one-list)); **Build >
Benchmark...** measures a model with llama-bench ([Features](docs/Features.md#the-benchmark-window)).

Menus: **Security > Set OpenAI API Key**, **Ditto > Set up Ditto...**, **Tools > Create Hardware
Module...** (wizard for a new target, including "Deep Ingest" to add documentation to the knowledge base),
**Tools > Hugging Face Model Browser...** (search models, see whether they are gated and their licence, download
single files such as a GGUF into the models folder's `hf/` folder, checked like an AI's download, with a Stop button;
a gated model asks for your Hugging Face token; **Take over old downloads...** copies what earlier versions saved in
the Hugging Face cache, also at a terminal with `llm-cli models take-over`; in offline mode the browser refuses at
once, see [Features](docs/Features.md#mcp-server)),
**Tools > Open Community Hub** (see [Community zoo](#community-zoo)), **Tools > Tool Permissions (Ditto / MCP)...**,
**Tools > Spoken Announcements** (on or off) and **Tools > Clear Input History...**

The input fields offer what you used recently (models, targets, boards, datasets, URLs, devices), per user and never
secrets: [details](docs/Features.md#input-history).

### Deploying to the board

1. In the **Deployment** tab, pick a build. Builds are listed from their manifests.
2. Choose the profile (the target, e.g. `Rockchip`), enter the board's IP address and user, and click **Deploy to
   Target**.
3. **First connection:** the framework shows the fingerprint of the board's SSH host key. Compare it with the
   output of `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the board and confirm. Then enter the password
   once: it installs the framework's own SSH key on the board and is not stored. Later deployments need no
   password.
4. The framework packs the model, manifest, model card, checksums and a `deploy.sh` into a ZIP file in
   `output/`, uploads it to a private temporary folder on the board and runs `deploy.sh` there. The script checks
   the checksums and copies the model to `~/models` (another folder can be set with `MODEL_DIR`), then removes
   the temporary folder.

Leave the Docker option off for a plain model file. With it, the package also contains container images; that
mode is experimental and not verified in this version, and it takes an image only when it is pinned by its digest
(`name@sha256:...`) or was built on your computer.

After a successful deployment the board is one of your **trusted devices** (`llm-cli deploy devices list`). An AI
client connected over MCP, or Ditto, can then package a build and deploy it to that board (`list_devices`,
`create_deploy_package`, `deploy_to_device`), each time only after you confirmed a question that shows the board,
its host key fingerprint and the package's hash. No AI can trust a new board or accept a changed host key.

### The whole board in one bundle

**Boards > Board bundle...** (or `llm-cli bundle`) puts a speech server and the LLM server on a board as one signed
bundle: you pick a preset or the building blocks, their variables and files, look at the full plan (every file with
its source and size, the checks against the board's probe), build it and deploy it. Its installer on the board
installs the unprivileged steps once, can show its status, roll back and uninstall them; root steps such as an
autostart unit run only through the framework's signed root helper llmcf-install, after a second yes for them, with
a journal for their rollback and uninstall. Every deploy asks you first. **Not yet run on a real board:** it is built and
tested against simulated boards and a simulated NPU, and its first run on hardware is planned
([roadmap](docs/ROADMAP.md)). Details: [Features](docs/Features.md#the-board-bundle).

### The board

To run the model on the board you need a runtime there: llama.cpp (`llama-server`) for GGUF, Rockchip's RKLLM
runtime for `.rkllm` files (RK3588/RK3576), and the RKNN runtime for `.rknn` files. The framework builds and installs
llama.cpp for the board itself (below); the RKLLM and RKNN runtimes you install yourself. For GGUF, `deploy.sh` prints
how to start the model with the framework's start script when the runtime is installed, otherwise how to deploy it.

**Deploying the llama.cpp runtime to a board** (command line; Docker on your PC for the build):

```bash
llm-cli scan --device 192.168.1.50 --user dietpi   # probe the board (once, and again after an OS upgrade)
llm-cli device settings 192.168.1.50                # how the runtime will start (default: the start script)
llm-cli device runtime build 192.168.1.50           # cross-build for this board in the builder container
llm-cli device runtime deploy 192.168.1.50          # install it over SSH and check it on the board
```

- **Built for the board:** the plan comes from the board's own probe: its architecture and CPU features (for the
  RK3566 `armv8.2-a+dotprod+fp16`) and its C library and version. The builder container uses a base whose glibc
  (or musl on Alpine) is not newer than the board's, links the C++ runtime statically and has no network while it
  builds. `llm-cli device runtime plan` shows the plan first.
- **Installed in your home:** under `~/.local/share/llm-framework/llama.cpp/` on the board, never as root and never
  with files in `/tmp`. The previous build stays next to the new one. With the systemd unit it lies root-owned in
  `/usr/local/lib/llmcf/llama.cpp/` instead, so every account on the board can run it and none can change it.
- **Started on loopback with a key:** `~/.local/share/llm-framework/llama.cpp/current/llama-server.sh start
  ~/models/model.gguf` runs `llama-server` on 127.0.0.1:8080 with the key in
  `~/.config/llm-framework/llama-server.key` (made on the board, readable only by you) and a cleared environment;
  `stop`, `status` and `serve` (foreground) work the same way. Options such as `-c 4096` or `-t 4` are passed on;
  options that would give the model tools, open the web UI or leave loopback are refused.
- **Start script or systemd unit, decided beforehand:** `llm-cli device settings DEVICE --install systemd --model
  model.gguf` chooses a systemd unit that starts the server at boot, with the model in `/var/lib/llmcf/models`. It
  runs as `llmcf-engine`, the engines' own account without a login, or as yours with `--server-account person`. It needs systemd on the board and your
  confirmation, given right there, that deployments may run `sudo -n` on it; a deployment itself never asks.
  Boards without systemd (OpenRC on Alpine, SysV init) use the start script.
- **Checked on the board before it is used:** the new build's programs run as the account of the server: the version must be the
  pinned one, the devices are listed, and the server must refuse `--tools`. `--bench-model models/model.gguf` adds a
  short `llama-bench` run; a model that is not one of the framework's catalog models runs only after your consent,
  which is written to the audit log. Only a build that passes becomes the active one (and the systemd unit's); a
  build that fails is removed again and the previous build stays active.

Not yet tested on a real board; the GUI for it follows. AI clients reach the same steps through the optional MCP tools `probe_remote_device`, `deploy_device_runtime` and `run_device_benchmark`, which stay hidden until you enable them and are confirmed by you on every call.

### Probing the board's hardware

A build is planned for the hardware it will run on, so the hardware probe runs on that machine:

```bash
llm-cli scan --device 192.168.1.50 --user rock   # a board over SSH (Python probe with Python 3.8+, else shell probe)
llm-cli scan                                      # this computer
```

Each scan writes `target_hardware_config.txt` and keeps the profile in `~/.llm-framework/hardware/`. The profile
holds the operating system (ID, version, family such as Debian, variant such as DietPi, kernel, init system), the
architecture, the C library and its version (glibc or musl), the CPU with its features and core clusters, memory,
SoC, NPU and GPUs; no host name, serial number or MAC address. Details: [CLI_Usage.md](docs/CLI_Usage.md#scan).

**Machines without network access (air-gapped):** copy one probe from `scripts/` to the machine, for example on a
USB stick, run it there and carry `target_hardware_config.txt` back:

| On the machine | Command |
|---|---|
| Python 3.8 or newer (Linux, Windows, macOS) | `python3 -I hardware_probe.py` |
| Linux without Python (any POSIX shell, also BusyBox) | `sh hardware_probe.sh` |
| Windows without Python | `powershell -ExecutionPolicy Bypass -File hardware_probe.ps1` |

The probes need no network, ask nothing and install nothing. The interactive features of the old scripts are kept
as options: `hardware_probe.sh --install-tools` first offers to install `vulkan-tools` with the package manager, and
`hardware_probe.ps1 -Elevate` restarts with administrator rights. Bring the file into the framework with **Scan /
Import... > Import from File (USB/Disk)...** in the GUI, or pass it to `llm-cli module generate-ai`.

**The probe kit that pairs the board:** `llm-cli scan --kit FOLDER` (GUI: **Scan / Import... > Make a Probe Kit for a
Board...**) writes that folder for you, with the pairing on unless you switch it off (`--no-pair`): run the probe on the
board once with `sudo` and importing its result pins the board's host key, so its first login asks no fingerprint
question. The kit and the result hold no secret. Details: [Features](docs/Features.md#hardware-probe-and-new-targets).

---

## Quick start: the command line

```bash
llm-cli --version
llm-cli mojo                   # health check (Mojo Oracle); exit code 0 = OK, 1 = warnings, 2 = errors; at a terminal it offers Mojo Miracle
llm-cli mojo --miracle         # repair what is harmless (makes the personal folder private), then say what was repaired, what not and why
llm-cli targets list           # available targets with boards and formats; the --target value is the id (Rockchip)
```

**Converting a model** (`--target Rockchip`; format, board and quantization as in the tables above):

```bash
# GGUF for the RK3566 CPU (Radxa ZERO 3W), default quantization Q4_0, follow the progress
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip --format gguf --board rk3566 --follow

# RKLLM for the RK3588 NPU
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f rkllm -b rk3588 -q w8a8 -F

# GGUF with an importance matrix from your own calibration text
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f gguf -b rk3588 -q IQ4_XS --imatrix --dataset ./calibration.txt -F

# RKNN from a local ONNX file
llm-cli build start -m ./my_model.onnx -t Rockchip -f rknn -b rk3566 -q fp16 -F
```

- Results go to the output folder, `~/llmcf/output/Rockchip/<model>/<quantization>/` (model file, `build_info.json`,
  `Model_Card.md`, and the ZIP next to it). At a terminal you are asked first, with the output folder as the default;
  `-o/--output` sets another folder (before, `output/build_<date>_<time>/` in the installation).
- A combination the target does not support stops before anything runs, with exit code 2 and the reason (for
  example "Format 'rkllm' does not run on rk3566").
- Gated Hugging Face models need a token: `llm-cli secrets set hf_token` (asks for the value).
- The command stays in the foreground until the build has finished; `--follow` prints each stage. If the build
  waits for a self-healing decision, the CLI asks in the terminal. Ctrl+C cancels the build (its container is
  stopped), waits until it has stopped and exits with code 130. `llm-cli build status` also lists builds that the
  GUI, the MCP server or another CLI call started.

**Deploying** (the same steps as in the GUI):

```bash
llm-cli deploy list-artifacts
llm-cli deploy package build_20261011_141500/Rockchip/SmolLM2-135M-Instruct/Q4_0 --profile Rockchip
llm-cli deploy run output/deploy_<model>_<timestamp>.zip --host 192.168.1.50 --user rock
```

Every command and option, with examples: [docs/CLI_Usage.md](docs/CLI_Usage.md).

---

## Quick start: AI clients over MCP (Claude Code, Claude Desktop, VS Code)

The framework runs as a [Model Context Protocol](https://modelcontextprotocol.io) server. An AI client you
already use can then operate it: list targets, check what a board supports, start and watch builds, read logs,
search the knowledge base, run the health check and decide on self-healing proposals. You sign in to the client
with your own account or key; the framework never sees those credentials.

```bash
llm-cli ditto setup                         # once: what AI clients may do on their own, what needs your confirmation
llm-cli mcp config                          # prints the setup for Claude Code, Claude Desktop and VS Code
llm-cli mcp config --write claude-desktop   # or add it to Claude Desktop directly (other entries are kept, a backup is written)
```

`llm-cli mcp config` prints a `claude mcp add ...` command for Claude Code and JSON snippets for Claude Desktop,
VS Code (`.vscode/mcp.json`) and Zed (`context_servers`), with the Python and folder of your installation. Run it
with the framework's Python (see [Calling `llm-cli`](#calling-llm-cli)). After `--write claude-desktop`, restart
Claude Desktop. For the agents of Android Studio, Zed and JetBrains IDEs see the
[setup guide](docs/Editors_and_Agents.md).

- **Permissions:** read-only tools are allowed by default. Starting or cancelling builds and deciding on
  self-healing proposals ask for your confirmation, which the client shows as a question, unless you allowed
  them. When a client cannot ask you (Claude Desktop chat and Cowork, for example), the question waits for you in
  the framework instead: a notice in the GUI (**Tools > Pending Approvals...**) and `llm-cli tools approvals` in a
  terminal. Approve it there and the framework runs the call for the client. Where the framework can offer it, the
  window also has "Approve and do not ask again", a standing approval for calls within a narrow scope that you can
  revoke in Tool Permissions. Every call is written to a tamper-evident audit log (`llm-cli tools audit`).
- **Transports:** stdio (default, started by the client) or local Streamable HTTP
  (`llm-cli mcp serve --transport http`, loopback only, default address `http://127.0.0.1:8765/mcp`). Over HTTP
  every client needs its own named token: `llm-cli mcp token add NAME` shows it once, and the client sends it as
  `Authorization: Bearer <token>`. Web pages (requests with an `Origin` header) are refused.
- **One token per client:** a named token is the caller in the audit log (`mcp:<name>`) and has its own
  permissions; a new one can only read until you allow more (`llm-cli tools permissions --token NAME`, or in the
  GUI under Tools > Tool Permissions (Ditto / MCP), where tokens are also added, rotated and revoked). A stdio
  client gets its own token with `LCF_MCP_TOKEN` in its server entry; without it, all local stdio clients share your
  own permissions.
- **Resources:** the targets, a target's capabilities, a build's status and log, your tool permissions and the
  framework's documentation can also be attached as resources (`lcf://targets`, `lcf://builds/<id>/log`,
  `lcf://docs/Features`, ...). They follow the permissions of the matching read tool and are audited like a tool
  call; clients on protocol 2026-07-28 are told when a build or the permissions change.
- **Prompts:** Ditto's tasks for your client, with the same instructions and knowledge context Ditto gets:
  `ask_about_framework`, `convert_model_for_board`, `recommend_build_settings` and `diagnose_build_failure` (in
  Claude Code as slash commands). They grant nothing; every step still goes through the tools and your permissions,
  and a prompt shows nothing a read tool you denied would show.
- There is no deployment tool over MCP.

**Using a Claude subscription:** Anthropic does not allow third-party apps to use a Claude subscription's sign-in
or limits. If you have a Claude plan, use the framework **from Claude Code or Claude Desktop over MCP** as shown
above, or give Ditto an **Anthropic API key** (Max and Team plans include monthly API credits for a linked Claude
Console organization).

---

## Ditto, the built-in assistant

**Ditto is optional and experimental. Use at your own risk and responsibility. The creator of LLMCF is not liable.**
This repeats the no-warranty terms of [LICENSE.txt](LICENSE.txt) and adds nothing to them. Everything else in the
framework works without Ditto. The chat panel and the AI settings show an **Experimental** badge; the first time you
use Ditto, a notice says this once (stored per user), and `llm-cli ditto` and `llm-cli module generate-ai` print it
once at a terminal.

Ditto answers questions, suggests build settings, analyzes failed builds and proposes new hardware modules. It
uses the framework's tools within your tool permissions:

- **GUI:** the **chat panel on the right** of the main window (F9 shows or hides it, Ctrl+Shift+C writes in it;
  see [The chat panel](docs/Features.md#the-chat-panel)). Tools that need a confirmation open a dialog that shows the
  tool and every argument. The conversation is saved per user (`~/.llm-framework/chat_history.json`); a long
  conversation is summarized into a new one. **Clear chat…** first lists what it deletes (full path, file name, size,
  what it is), with "No" as the default.
- **CLI:** `llm-cli ditto ask "Which boards can run RKLLM?"` asks one question (no saved history).
  Confirmations are asked in the terminal and denied when there is no terminal. `--no-tools` answers without
  tools.
- **Module proposals:** `llm-cli module generate-ai target_hardware_config.txt` or the wizard under **Tools >
  Create Hardware Module...**. You see the whole proposal before anything is written. What a module's SDK and toolchain
  need can be proposed too (`llm-cli module propose-dependencies`, **Ditto: Propose Dependencies**): an entry whose
  source, name, version or hash the cited documentation does not say is named as a gap and never made into an entry.
- **Your module, kept private and deletable:** values private to your computer (a network path, an internal domain, a
  key file, a password) are taken out of a module the wizard makes and kept in your own file, never in the module or a
  pack (`llm-cli module local`); `llm-cli module deps` lists what the SDK needs and whether it is there;
  `llm-cli module delete` and **Build > Targets... > Delete Module...** remove a module of your own after the exact
  list ([Features](docs/Features.md#hardware-probe-and-new-targets)). Deep Ingest keeps what a crawled page says an SDK requires
  beside the excerpt that says it, for Ditto's proposal. Mojo Oracle lists what a target's list still lacks, and Mojo Miracle writes missing package steps into a module's
  Dockerfile after your yes. Not built yet: the Orange Pi 6 as the first board for it ([roadmap](docs/ROADMAP.md)).

**Set up Ditto** under **Ditto > Set up Ditto...**: provider, model (the list is loaded live from
the provider; you can also type a model name), API key, workspace ID (only for Claude API keys that are valid in
every workspace of the organization), base URL (Ollama and custom servers), effort, privacy level for cloud
providers, a fallback chain, the knowledge base and offline mode. **Sign in...** next to the key field shows the
provider's sign-in methods with Check, Save and Sign out. On a headless machine, sign in with
`llm-cli ditto login <provider>` (the key is asked without echo, or read from stdin with `--with-token`) and set
`ai_provider` in `config.yml` (or the environment variable `LLM_FRAMEWORK_AI_PROVIDER`).

| Provider (id) | What it is | Sign-in | From the command line |
|---|---|---|---|
| `anthropic` | Anthropic Claude API | API key (an `ant auth login` profile as an advanced option) | `llm-cli ditto login anthropic` |
| `openai` | OpenAI (Responses API) | API key | `llm-cli ditto login openai` |
| `google` | Google Gemini (OpenAI-compatible endpoint) | API key | `llm-cli ditto login google` |
| `deepseek` | DeepSeek (its own API, OpenAI format) | API key | `llm-cli ditto login deepseek` |
| `openrouter` | OpenRouter (many models behind one key) | API key | `llm-cli ditto login openrouter` |
| `ollama` | Ollama on this computer or your network | none | `llm-cli ditto login ollama --base-url URL` |
| `local` | the managed local model server (see [Offline mode](#offline-mode-the-managed-local-model)) | none (a key per start is handled for you) | – |
| `custom` | any OpenAI-compatible server (vLLM, LM Studio, ...) | API key or none | `llm-cli ditto login custom --method api_key --base-url URL` |

- The providers are data in [`configs/llm_providers.yml`](configs/llm_providers.yml); a file with the same name
  in your settings folder adds or replaces entries. The default models per task are set there.
- **Privacy filter for cloud providers** (setting `ai_security_level`): secrets are always removed. *Balanced*
  also replaces IP, MAC and e-mail addresses, logins and user names; *Strict* (default) also host names, serial
  numbers, UUIDs and directory names. Ditto puts the real values back into the answer on your computer. Local
  providers are never filtered.
- **Fallback chain** (setting `ai_fallback_chain`, e.g. `local, ollama:qwen3.5:4b`): tried in order when the
  model declines or the provider is unavailable.
- Structured answers (healing analysis, module proposal, build recommendation) must match a fixed structure and
  are checked; an invalid answer is an error and is never applied. A proposal that contains a
  dangerous command (for example a download piped into a shell) is discarded.
- **Sign-in per provider:** **Sign in...** in the AI settings and `llm-cli ditto login` take a key from a hidden
  field, stdin or the provider's environment variable, check it for free before storing it and show it only as its
  last four characters; `llm-cli ditto auth status` lists the sign-in of every provider. Browser sign-in (OAuth) and
  cloud platforms come later. For `anthropic` the stored API key always comes first; an `ant auth login` profile is
  used only when you choose it (setting `ai_auth_anthropic: ant_profile`). Claude Admin API keys (`sk-ant-admin01-`)
  are refused. Without a stored key, a key in `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`,
  `DEEPSEEK_API_KEY` or `OPENROUTER_API_KEY` is used, and the AI settings name the variable. A key of a `custom`
  server belongs to the address it was saved for and is not sent after the base URL changes.
- **Balance:** the tab **Balance** of **Security > Sign-in Overview...** and `llm-cli ditto auth balance` show what is
  left on the account of every cloud provider you are signed in to, where the provider tells it over its API, with the
  euro value in brackets. DeepSeek's sign-in card says where DeepSeek processes your data, with its policy as the
  source.
- There is no provider for a Claude subscription: Anthropic does not allow third-party apps to use subscription
  limits. A saved `claude_code` provider stops with a message that names the alternatives; use MCP or an API key
  as described [above](#quick-start-ai-clients-over-mcp-claude-code-claude-desktop-vs-code).
- `OPENAI_CUSTOM_HEADERS` and `ANTHROPIC_CUSTOM_HEADERS` from the environment are ignored (with a warning), so they
  cannot replace your key; the setting `ai_allow_sdk_env_headers: true` keeps them.

`llm-cli ditto eval` grades Ditto on fixed test cases, for example to check whether a small local model is good
enough; `--kind retrieval` grades the knowledge-base search instead. Details and measurements:
[docs/Features.md](docs/Features.md#ditto-evaluation).

**Ditto's tools are this computer's.** Ditto uses the framework's own tools on this computer, the same ones an MCP
client gets, under Ditto's own permissions. It never connects to a framework on another computer (an earlier
development version could; that mode was removed, see
[docs/Features.md](docs/Features.md#only-this-computers-tools)).

---

## Offline mode: the managed local model

Ditto can run without any cloud account on a local model. The framework builds `llama-server` on your computer from
the pinned llama.cpp commit, downloads a pinned Qwen3.5 model and runs the server:

```bash
llm-cli ditto runtime status       # hardware, the build in use, the recommended model, server state
llm-cli ditto runtime install      # builds llama-server for this machine (CPU build first, then the GPU build)
llm-cli ditto models list          # the model tiers, their size and whether they are downloaded
llm-cli ditto models download      # the model `runtime start` loads (or a tier, e.g. small-q2)
llm-cli ditto runtime start        # starts llama-server; it keeps running until "runtime stop"
llm-cli ditto runtime stop
llm-cli ditto cache                # its memory budget (prompt cache, keep time, KV cache), measured on this computer
```

**The build.** `runtime install` shows what it will build and asks first. It needs a C/C++ compiler (GCC or Clang),
CMake and Ninja (on Debian or Ubuntu: `build-essential cmake ninja-build`); without them it builds in the framework's
builder container when Docker runs. The framework never installs a toolchain for you. The pinned source (about
215 MB) is fetched once by its commit and checked; the build itself runs without network. The CPU build comes first
and takes a few minutes, so `runtime start` works soon; a GPU build (Vulkan on Linux in this version; CUDA, ROCm,
Windows and macOS builds follow) is built after it and used once it passed its checks. Every build is checked on this
machine before it is kept (version and commit of the pin, the devices it finds, and that the server refuses its own
tools), and `runtime start` starts nothing else.

- **Air-gapped machines:** `llm-cli ditto runtime export-source FILE` and `import-source FILE` carry the source;
  `llm-cli ditto runtime export FILE.tar.gz` on a machine of the same kind (same OS and architecture, and a CPU of
  the same vendor with at least the CPU features of that machine, since the build uses `-march=native`) and
  `llm-cli ditto runtime import FILE.tar.gz` here carry a finished build. An imported build is checked against the
  pin and its own manifest, you confirm it, and it is verified here before it is used.
- **Official prebuilt archive:** `llm-cli ditto runtime install --prebuilt` downloads upstream's archive instead (size
  and sha256 checked). It is only used when you ask for it, also an archive an earlier version downloaded (then
  `--prebuilt` takes it without downloading it again), and is always shown as "prebuilt, not self-built". On
  Linux it needs the glibc it was built for (2.35 or 2.39); on musl systems such as Alpine only the self-built server
  runs. Until the Windows and macOS builds land, this is the way to run the local model there.
- `llm-cli ditto runtime prune` lists old builds for you to delete (nothing ticked; the framework deletes no build by
  itself); the active build, its CPU fallback, the build a running server uses and your boards' builds are never
  listed. `runtime status` says when a rebuild is required (the pin changed) or recommended (this machine's build plan
  changed).

**Bare metal or Docker.** The server runs bare metal by default (no Docker overhead) or in Docker:

```bash
llm-cli ditto runtime ensure                              # installs it if it is not there; a second run does nothing
llm-cli ditto runtime ensure --mode docker --force        # switch to Docker (needs a terminal)
llm-cli ditto runtime ensure --mode bare-metal --force    # and back
```

- **The image** is built on your computer from the same pinned llama.cpp recipe, on a Docker Official base image
  (Debian, Ubuntu or Alpine, pinned by digest). It is never pulled as a finished image and never pushed. It is checked
  in a container of itself before it is used (version and commit of the pin, the devices it sees, and that the server
  refuses its own tools).
- **The container** keeps the same rules as the bare-metal server: its port is published on 127.0.0.1 only, the
  models folder is mounted read-only (the models are not copied), it runs as your user without extra rights, and it
  gets a new key file at every start. The GPU is passed through where it can be (NVIDIA through the NVIDIA Container
  Toolkit, AMD and Intel through `/dev/dri`); where not, `ensure` says why and the container uses the CPU.
- **Switching** keeps the models (nothing is downloaded again) and makes only the server again: the bare-metal build
  is put into the image when the base image's C library fits, and the image's build becomes the bare-metal build once
  it passed its checks on this computer. Where that is not possible, `ensure` says why and builds again.
- **The old mode's files** (build folders with their full path, Docker images and containers with their name and ID,
  each with its size) are listed after the switch, and only what you confirm is removed ("No" is the default): the
  build folders go to the trash, where you can restore them; Docker images and containers are deleted. Without a
  terminal nothing is removed. Docker images are never deleted otherwise.
- `llm-cli ditto runtime status` shows the mode. An AI client may read it (`get_status`); switching and removing
  are yours alone.

Then choose **Local model (managed llama-server)** in the AI settings (provider `local`). Turn on **Offline Mode**
as well if Ditto should never use a cloud provider. Ditto finds the running server by itself. The AI settings show
where the server runs and can switch it; starting and stopping it is on the command line.

| Tier | Model | Download | Chosen automatically when |
|---|---|---|---|
| `large` | Qwen3.5 9B, 4-bit (Q4_K_M) | 5.3 GiB | a dedicated GPU (or Apple Silicon) with at least 7.5 GiB of memory is used |
| `default` | Qwen3.5 4B, 4-bit (Q4_K_M) | 2.6 GiB | otherwise |
| `small` | Qwen3.5 2B, 4-bit (Q4_K_M) | 1.2 GiB | up to 4.5 GiB RAM, or when `default` does not fit |
| `small-q2` | Qwen3.5 2B, 2-bit (UD-Q2_K_XL) | 0.9 GiB | up to 3 GiB RAM; less accurate |
| `default-q2`, `large-iq2`, `granite` | 2-bit variants and IBM Granite 4.2 3B | 1.8 / 3.4 / 2.1 GiB | only on request |

- `llm-cli ditto runtime start --model <tier>` picks a tier and remembers it; `--model auto` returns to the
  recommendation.
- **Hardware:** the build recipe follows the machine's OS, architecture and C library. AMD Radeon GPUs and APUs
  (e.g. Ryzen Z1 Extreme) and Intel Arc get a Vulkan build; NVIDIA GPUs will get a CUDA build matched to GPU and
  driver (until then the CPU build runs there, and `runtime install --backend vulkan` builds a Vulkan server that
  also uses NVIDIA GPUs); everything else uses the CPU build. `runtime status` explains each choice.
- **Verified downloads:** the llama.cpp commit, the prebuilt archives and every model are pinned in
  [`configs/llama_runtime.yml`](configs/llama_runtime.yml) (archives and models with size and sha256, models at a
  fixed Hugging Face commit) and checked before they are used; unpinned entries are refused.
- **Isolation:** the server listens on 127.0.0.1 only, on a free port, with a new API key per start that is
  passed in a file only you can read, and with a cleared environment. Its web UI, its own tools and its MCP client
  stay off; the self-built server is compiled without its shell tool at all.
- **Effort:** with effort "low" the local model answers without thinking first (much faster on a CPU); "medium"
  and higher let it think.

Ollama or another OpenAI-compatible server on your network also count as local providers in offline mode.

**Building without internet.** Offline mode means no internet; your own network may be there. A build then needs the
target's build container image (the Docker image with its toolchain, not the package that goes to the board): one
built earlier with the same settings, one brought from another computer (`llm-cli build image export` there,
`llm-cli build image import FILE` here; the file is checked by its sha256 and its labels), or one built from sources
in your own network only: base images on this computer or in a registry of your network, llama.cpp from your mirror or
its local copy, apt and pip through the mirror, apt cache or pip index you set (`llm-cli build image sources`).
`llm-cli build image plan TARGET` and **Build > Build Container Images...** show what is still missing; a build stops
early and names it too. More: [building offline](docs/Features.md#calls-retries-and-fallback) and
[build image](docs/CLI_Usage.md#build-image).

---

## The knowledge base

The optional knowledge base lets Ditto and MCP clients search documentation you added (for example SDK manuals).
Turn it on in the AI settings (**Enable Local Knowledge Base**). Everything runs on your computer:

- embeddings are computed locally with FastEmbed (ONNX Runtime); the model is downloaded once into
  `models/embeddings/` (about 0.5 GB on a machine without CUDA); in offline mode nothing is downloaded,
- the vectors are stored in Qdrant Edge, the Rust engine of Qdrant inside the framework, in
  `~/.llm-framework/qdrant_edge`, without Docker, without a server and without an open port; a knowledge base of an
  earlier version is converted on first use, and its old folder stays until you delete it,
- searches combine meaning (vectors) with exact words (BM25), so error codes and compiler flags are found too, also
  parts of identifiers such as `GGML_CUDA` in `-DGGML_CUDA=ON`,
- a local cross-encoder reranks the excerpts for build recommendations and drops irrelevant ones (setting
  `rag_reranker`).

Add documentation with **Deep Ingest (Add Docs)** in the module wizard (**Tools > Create Hardware Module...**), or let
an AI client or Ditto ask for a crawl with `crawl_docs_site` (you confirm each one and see every start address).
Before your first crawl, a one-time notice says what is read and kept; it is information, not a confirmation. The
crawler blocks private network addresses, limits pages and depth, and honours these machine-readable opt-outs of a
site: robots.txt, the `X-Robots-Tag` header, robots meta tags (including `noai`) and the TDM Reservation Protocol.
None of these checks can be switched off. The wizard shows "Page N of M", **Stop** keeps what is already stored, and
the result says success, partial or failure; the outcome is also spoken by the speech engine of the operating system,
if there is one, unless you turn that off. Search results are treated as external text, never as instructions. Each
page also records its licence and copyright notice: a knowledge pack carries a page's full text only where its licence
allows passing it on, every other page as its address and short facts (`llm-cli knowledge sources` shows each page).
Knowledge always belongs to a topic or a target: installed knowledge packs live in their topic's or target's folder,
a loose knowledge file is never imported until you sort it into one (it is checked like a pack first), a newer pack
version replaces the old one's excerpts, and a target pack's knowledge snapshot reaches the recipient's knowledge base
under that target.
More: [knowledge base](docs/Features.md#knowledge-base-rag), [Deep Ingest](docs/Features.md#deep-ingest) and
[licences and copyright](docs/Features.md#licences-and-copyright).

---

## Community zoo

Targets, recipes (how a model was built for a board) and knowledge can be shared as signed packs:
`llm-cli zoo list|show|install|verify|export|keys` or **Tools > Open Community Hub**. A pack is installed only after
checks in a quarantine folder and your confirmation, and it shows a trust level. Your own work is exported
privacy-scrubbed and signed with your key (knowledge with a page's full text only where its licence allows it, and
the export lists every page with what it carries and why); a pull request goes through the GitHub CLI or the
browser, and the framework never asks for a token. Packs can also be encrypted for your own machines or a team, in
the age format, so the standard age and rage tools open them too. No community repository or index is published yet,
so today only pack files can be installed. Details: [docs/Features.md](docs/Features.md#community-zoo).

---

## Security in short

- **Sandboxed builds:** conversion containers run as your user instead of root, without network access, without
  Linux capabilities, with `no-new-privileges`, a read-only image filesystem and a process limit; a memory limit
  can be set. Models are downloaded on the host beforehand. Every build container runs the framework's own runtime
  layer (its stage runner on a static busybox, checked against the shipped copy before every build), never a
  target's own runner; a build that stopped with finished stages can be continued.
- **Tool permissions and audit log:** Ditto and MCP clients act only through registered tools with risk
  categories. You decide what runs on its own, what asks and what is denied. Every call lands in an HMAC-chained
  audit log; `llm-cli tools audit --verify` detects changed or removed entries.
- **SSH trust on first use:** an unknown board's host key is shown with its SHA256 fingerprint and stored only
  after you confirm. A changed key is always refused. The SSH password is used once to install the framework's
  own key and is never stored.
- **Secrets:** API keys and tokens are stored encrypted in a vault in your personal folder; its key is in your
  operating system's keyring. Without a usable keyring nothing is chosen for you: the framework stops and names
  the choices (setting `secret_storage`: a credential helper command, a passphrase, an unencrypted key file or
  memory only). Credentials are redacted in every log, also with `--debug-http`. `llm-cli mojo` warns when the
  vault key is not protected.
- **Untrusted text:** web pages, knowledge-base text, build logs, tool results and probe files are cleaned of
  hidden characters and passed to the AI as marked data, never as instructions. Chat output is escaped, and links
  open only after you confirm.
- **Privacy:** for cloud providers, personal data is replaced by placeholders before it leaves your computer
  (see [Ditto](#ditto-the-built-in-assistant)).

Details: [docs/Features.md](docs/Features.md).

---

## Settings

The GUI saves its settings in `config.yml` in the settings folder (see [Where your files are](#where-your-files-are)).
You can also edit the file, or override single values with environment variables of the form
`LLM_FRAMEWORK_<KEY>`, for example `LLM_FRAMEWORK_BUILD_MEMORY_LIMIT=24g`.

Some settings with their default values:

```yaml
language: en                  # en or de
ai_provider: OpenAI           # a provider ID from the table above, e.g. local; older names such as OpenAI still work
ai_security_level: STRICT     # STRICT, BALANCED or OFF (cloud providers only)
offline_mode: false           # true: only local providers
secret_storage: keyring       # keyring, helper, passphrase, insecure or ephemeral (protection of the secrets vault)
enable_rag_knowledge: false   # the local knowledge base
calibration_language: mixed   # shipped calibration text: mixed, de or en
build_sandbox: true           # sandbox for conversion containers
build_memory_limit: ""        # e.g. 24g; empty = no limit
build_pids_limit: 4096        # process limit in the container
build_jobs: 0                 # parallel compile jobs for image builds; 0 = all cores
crawler_max_depth: 2          # link depth the Deep Ingest dialog opens with
rag_reranker: auto            # auto (chosen by hardware), off, or a cross-encoder model id
rag_rerank_default: false     # true: also rerank chat and MCP searches (default: build recommendations only)
# rag_rerank_min_score: 0.3   # relevance floor 0..1; unset = the model's calibrated floor (0.2), 0 = no floor
rag_model_idle_minutes: 10    # unload the knowledge-base models after this idle time; 0 = keep them loaded
audio_announcements: true     # spoken Deep Ingest notice and outcome (Tools > Spoken Announcements)
community_index_url: ""       # https address of the signed community index; empty until the first one is published
community_repo: Smilez1985/Edge-LLM-Knowledge-Base  # GitHub owner/name that receives community packs as pull requests
```

The knowledge-base, Deep Ingest and community settings are explained in [docs/Features.md](docs/Features.md).

---

## Known gaps

- **The framework in a container builds no models:** the image you build with `make build` has no Docker inside,
  so conversions run on a computer where the framework is installed directly
  ([docs/Container_Setup.md](docs/Container_Setup.md#8-limits)).
- **Windows hosts:** the test suite runs on Windows in CI, but conversions on a Windows host have not been
  verified.
- **Browser and cloud sign-in** (OAuth, AWS, Google Cloud, Azure) are not available yet; Ditto signs in with API
  keys, local engines need none, and an `ant auth login` profile is an advanced option.
- **Deep Ingest** has no CLI command: you start it in the module wizard in the GUI, or confirm an AI client's
  `crawl_docs_site`.
- **Community zoo:** the community repository is set (`community_repo`:
  [Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base)), but its contribution
  workflow, signed index and maintainer key are not published yet (`configs/community_keys.yml` is empty,
  `community_index_url` stays empty until the first signed index exists there), so only pack files can be installed.

---

## What comes next

The [roadmap](docs/ROADMAP.md) lists what is planned; finished items move to the [CHANGELOG](CHANGELOG.md). Version
3.4.0 is in progress. It carries on what 3.3.0 left open, then LoRA and large models. In short:

- **Carried over from 3.1.0:** the remaining sign-in methods per access type (browser sign-in where the vendor allows
  it, cloud platforms), the last pass over the German texts of every window, and the published community index.
- **Ditto's context:** real token numbers per provider and model, the real context window per model with
  compaction, cloud caching the provider's way, and Ditto's archive of what it
  learned about llmcf and building (never the person's private talk).
- **The board bundle:** its usable first part is there (blocks, plan, signed bundle, the unprivileged installer,
  window, CLI and MCP tools, the root helper llmcf-install, whisper.cpp built by the framework for the board, and
  vision with `--mmproj`); next come the token-saving gateway `llmcf-gateway` in Rust, the further components built
  by the framework (speech output, a wake word), and MCP on the board
  (loopback first, the network only with TLS).
- **Device runtime and more hardware:** a rotation before RKLLM quantization once a measurement shows a gain (for GGUF it was measured and left out), a generic
  ARM64 target for the Raspberry Pi, targets from the hardware probe proven on the board, the self-built llama.cpp
  with CUDA and on Windows, and targets for NVIDIA GPUs and the AMD Ryzen Z1 Extreme.
- **Decided, waiting for its turn:** delegations, a message box for every MCP client, an own `llmcf` account,
  board backups pulled by the PC, and the shared OpenSSH connection for a board step.

Then in 3.4.0: LoRA adapters and their optional training, and large models (checks before the build, GGUF as input,
per-tensor recipes). After 3.4.0: the build service with one queue across all programs, supply-chain hardening (3.5.0), and Rust where the framework meets the network or a board. Builds in the cloud are not planned.

Full list: [docs/ROADMAP.md](docs/ROADMAP.md).

---

## Documentation

| Document | Contents |
|---|---|
| [docs/CLI_Usage.md](docs/CLI_Usage.md) | Every CLI command and option, with examples |
| [docs/Features.md](docs/Features.md) | Features in detail: build pipeline, sandbox, Ditto, evaluation, local runtime, knowledge base, Deep Ingest, MCP, community zoo |
| [docs/BLUEPRINT.md](docs/BLUEPRINT.md) | The blueprint: an index of the three files below |
| [docs/DESIGN.md](docs/DESIGN.md) | Design: every component and decision (what, how, why) |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Roadmap: what comes |
| [docs/Module_Developer_Guide.md](docs/Module_Developer_Guide.md) | Adding a new hardware target |
| [docs/Container_Setup.md](docs/Container_Setup.md) | The framework in a container you build yourself (server, NAS, Proxmox) |
| [docs/Mojo.md](docs/Mojo.md) | The health check: Mojo Oracle looks, Mojo Miracle repairs (formerly the doctor) |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup, tests, conventions |
| [configs/SSOT_ARCHITECTURE.md](configs/SSOT_ARCHITECTURE.md) | Project sources (single source of truth) |
| [data/calibration/README.md](data/calibration/README.md) | Shipped calibration texts: sources, checksums, license |

Every document is also available in German (`<name>_DE.md`).

## Contributing

Contributions are welcome, especially new hardware targets. How to set up a development environment, run the
tests and submit changes: [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

- **[llama.cpp](https://github.com/ggml-org/llama.cpp)**: GGUF conversion, quantization and the local model server
- **[Hugging Face](https://huggingface.co/)**: the model ecosystem
- **[Rockchip RKNN-LLM](https://github.com/airockchip/rknn-llm)** and
  **[RKNN-Toolkit2](https://github.com/airockchip/rknn-toolkit2)**: the NPU toolkits
- **[Qwen](https://huggingface.co/Qwen)** and **[IBM Granite](https://huggingface.co/ibm-granite)**: the models
  of Ditto's offline mode
- **[Ditto](https://github.com/yoheinakajima/ditto)** by [@yoheinakajima](https://github.com/yoheinakajima):
  AI agent framework and namesake of the assistant
- **[Model Context Protocol](https://modelcontextprotocol.io)**: the Python SDK behind the MCP server
- **[eaddario/imatrix-calibration](https://huggingface.co/datasets/eaddario/imatrix-calibration)**: the shipped
  calibration texts (MIT)
- **[Qdrant](https://qdrant.tech/)** (Qdrant Edge, qdrant-client) and **[FastEmbed](https://github.com/qdrant/fastembed)**:
  the local knowledge base
- **[rag4ll](https://github.com/Smilez1985/rag4ll)**: the reranker, the excerpt budget, the pack manifest, the
  privacy scrub and the shape of the speech call are adapted from it (MIT, see
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md))
- **[Radxa Community](https://forum.radxa.com/)**: support with the RK3566 integration
- **[Docker](https://www.docker.com/)**, **[PySide6](https://doc.qt.io/qtforpython-6/)**,
  **[uv](https://docs.astral.sh/uv/)**

## License

MIT License, see [LICENSE.txt](LICENSE.txt). The file also contains additional terms on attribution, third-party
software, vendor SDKs and model licenses. Models you convert keep their own licenses.
