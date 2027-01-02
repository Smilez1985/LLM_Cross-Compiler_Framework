Version 3.4.0 · Last updated 2026-11-13

**English** · [Deutsch](Features_DE.md)

# Features in detail

This document explains what the framework does inside and why, so you always know what your tools are doing. It
describes the state of the development branch: version 3.1.0 and what the [CHANGELOG](../CHANGELOG.md) lists
since. Planned work is in the [roadmap](ROADMAP.md), not here.

Back to the [README](../README.md) · All commands: [CLI_Usage.md](CLI_Usage.md)

---

## Contents

- [How the parts fit together](#how-the-parts-fit-together)
- [Targets and capabilities](#targets-and-capabilities)
- [Build pipeline](#build-pipeline)
- [Build sandbox](#build-sandbox)
- [Self-healing](#self-healing)
- [Deployment](#deployment)
- [Ditto, the assistant](#ditto-the-assistant)
- [Ditto's tools](#dittos-tools)
- [Ditto evaluation](#ditto-evaluation)
- [Local runtime and model tiers](#local-runtime-and-model-tiers)
- [Knowledge base (RAG)](#knowledge-base-rag)
- [Deep Ingest](#deep-ingest)
- [ACP agents you pick](#acp-agents-you-pick)
- [MCP server](#mcp-server)
- [Tool permissions and audit log](#tool-permissions-and-audit-log)
- [Secrets and personal state](#secrets-and-personal-state)
- [Input history](#input-history)
- [Technical terms, errors and the form of address](#technical-terms-errors-and-the-form-of-address)
- [Deleting and the trash](#deleting-and-the-trash)
- [Hardware probe and new targets](#hardware-probe-and-new-targets)
- [Health check (Mojo)](#health-check-mojo)
- [Community zoo](#community-zoo)
- [Next steps and the menu bar](#next-steps-and-the-menu-bar)
- [Secret scan for contributors](#secret-scan-for-contributors)
- [Known gaps](#known-gaps)

---

## How the parts fit together

```
 GUI (PySide6)        CLI (llm-cli)        MCP server (llm-cli mcp serve)
      \                    |                    /
       +------------ Framework manager --------+
       |                   |                   |
  Build service       Ditto (assistant)    Tool registry
  Orchestrator        LLM provider layer   (permissions, confirmation, audit log)
  Build engine ---> Docker (sandboxed conversion containers)
       |                   |
  Target capabilities  Knowledge base (FastEmbed + Qdrant Edge)
  Self-healing         Local runtime (managed llama-server)
  Deployment (SSH)
```

- The **GUI**, the **CLI** and the **MCP server** are three ways to drive the same framework.
- Builds go through one **build service**: it validates a request against the target's capabilities, starts it,
  reports status and logs, cancels it and lists finished builds.
- **Ditto** and **MCP clients** act only through the **tool registry**, which checks your permissions, asks for
  confirmation where needed and writes every call to the audit log.

---

## Targets and capabilities

A target is a folder in `targets/` (for example `targets/Rockchip/`) with a Dockerfile, build scripts and a
`target.yml`. Its `capabilities:` block says exactly what the target can build:

- boards with their CPU, NPU, RAM and example devices, and a default board (Rockchip: `rk3588`, the board the build
  scripts use when none is given),
- formats with their accepted input (`hf` for a Hugging Face model, `onnx` for an ONNX file), quantizations
  (overall and per board), default quantizations (overall and per board), and notes,
- calibration needs: whether a format uses an importance matrix, which quantizations require it, whether a
  calibration dataset is optional or required (RKNN `i8`), and what kind of dataset it is (text or a sample list),
- aliases: common spellings that are translated (`INT8` → `Q8_0` for GGUF, `int4` → `w4a16` for RKLLM).

The schema is in `orchestrator/schemas/targets.py`. The GUI, the CLI, the build service, Ditto and the MCP server
read the same block: they offer exactly these options, fill in the defaults, and reject everything else with a
clear reason before anything runs. The Rockchip values are listed in the [README](../README.md#supported-targets-and-formats).

The framework ships two targets: **Rockchip** (RK3566, RK3568, RK3576, RK3588: GGUF on the CPU, RKLLM and RKNN on the
NPU) and the **generic ARM64 CPU target** `ARM64` (GGUF only, no vendor SDK), with the boards `bcm2711` (Raspberry Pi
4, Pi 400, Compute Module 4: Cortex-A72), `bcm2712` (Raspberry Pi 5, Pi 500, Compute Module 5: Cortex-A76), `bcm2837`
(Raspberry Pi Zero 2 W: Cortex-A53, 512 MB), `sun50i-h616` and `sun50i-h618` (Allwinner H616 and H618: Orange Pi Zero
2, 400, Zero 3, Zero 2W, Banana Pi BPI-M4 Berry, BPI-M4 Zero; Cortex-A53), `sun50i-h6` (Allwinner H6: Orange Pi 3, 3
LTS, Lite 2, One Plus; Cortex-A53), `sun55i-t527` (Allwinner T527: Orange Pi 4A; Cortex-A55), `sun60i-a733` (Allwinner
A733: Orange Pi 4 Pro, Zero 3W, Zero 4; two Cortex-A76, six A55), `rk3399` (Rockchip RK3399, a chip without an NPU:
Orange Pi 4, 4 LTS, 800; two Cortex-A72, four A53) and `sm1` (Amlogic S905X3 and S905D3: Banana Pi BPI-M5, BPI-M2 Pro,
Orange Pi 3 Plus; Cortex-A55). Orange Pi's and Banana Pi's Rockchip boards (Orange Pi 5 family, 3B, Banana Pi BPI-M7,
BPI-W3, BPI-M5 Pro, BPI-R2 Pro and more) are boards of the Rockchip target by their SoC. A board id of either target
is the SoC the board's hardware probe reports (an RK3588S is the board `rk3588`; the names Allwinner's own kernels
write, such as `sun60iw2p1` for the A733, are known too; a board whose kernel names its SoC otherwise is found by its
name in the board's list of known boards), so `llm-cli scan --import` and the Builder's probe import pick the target
and the board by themselves. Each `ARM64` board has its optimization profile: `-march=armv8-a` on the Cortex-A53 and
A72 boards and `-march=armv8.2-a+dotprod+fp16` on the Cortex-A55 and A76 boards (the build recipe's plan,
`GGML_NATIVE` OFF), the quantizations offered first in the order that suits the board's memory and llama.cpp's ARM
kernels (on the Zero 2 W's 512 MB the smallest types first: `IQ4_XS`, `IQ3_M`, `IQ2_M`, `Q4_0`; what fits there is
decided by the board measurement), and the optimization level. A profile recommends, it never caps: a model larger
than the board's memory gets a warning with the numbers before the build (the memory estimate of the model at the
chosen type: the line under the Builder's quantization, printed by `llm-cli build start` and `build preflight
--model`, a fact of the AI's start question) and again after it from the real file, and the board bundle takes it
after your own `--accept-memory-risk`. Radxa's ROCK 5 boards (RK3588, RK3588S, and the RK3582 of the ROCK 5C Lite,
E52C and E54C) are `rk3588`, the ROCK 4D is `rk3576`. Every `ARM64` build also makes the board package with
`llama-cli` and `llama-server`, from the board's stored probe or, without one, from the CPU features every chip of the
board has. `llm-cli targets boards ARM64` and **Build > Targets... > Boards...** show the profiles. A profile can say
which model sizes suit which tasks (`model_sizes`; on the Zero 2 W models of about 135M to 360M for narrow tasks such
as switching through MQTT, not chat or code): the board's tooltip in the Builder, a line of `targets boards` and a
fact of the AI's start question, never a limit. A chip without a profile of its own is listed as an entry that points
to the board that serves it, with the reason and its source (`capabilities.variants`: the RK3582, RK3588S and RK3588J
point to `rk3588`, in `ARM64` the Allwinner A527 and A523 to `sun55i-t527`, the H5 and A64 to `sun50i-h6`, and the
chip names of Allwinner's own kernels to their boards); choosing it builds that board.

GUI: **Build > Targets...** lists every target with its ID (the value for `--target`), name, architecture, boards,
formats and support level, or "no capabilities declared" (or that its capabilities block is invalid); **Targets...**
next to the Builder's target list opens the same window. **Check target** (in that window and next to the Builder's
target list) checks the selected target as `llm-cli targets validate` does, through the same function
(`TargetManager.validate`), with its `target.yml` read again, and names each schema error by field. The same check runs
after the module wizard created a target and after a Community Hub target install, and its result is shown. A target
without capabilities gets every format in the Builder, as on the command line, with the note that its boards, formats
and quantizations are not checked; for a target whose capabilities block is invalid the note says so, and **Check
target** names each error.

---

## Build pipeline

A build runs these steps; each one is logged:

1. **Calibration text:** a build that names no importance matrix and no dataset gets the defaults (an importance
   matrix for GGUF types below 5 bits per weight, setting `default_enable_imatrix`; the file of the setting
   `default_calibration_dataset` for the GGUF importance matrix and RKLLM). For an importance matrix without a
   dataset, the framework writes its shipped,
   checksummed calibration text (setting `calibration_language`: `mixed`, `de` or `en`; see
   [data/calibration](../data/calibration/README.md)). If that fails for a quantization that requires the matrix,
   the build stops with an error.
2. **Prepare:** check the calibration dataset (kept only where the build uses it: GGUF with an importance matrix,
   RKLLM, RKNN `i8`).
3. **Build image:** the target's Docker image with all toolkits (llama.cpp v0.6.0, RKLLM-Toolkit 2.0.0 and 1.3.1,
   RKNN-Toolkit2 2.3.2, in Python environments of their own). BuildKit is used when available, and the real cause of a
   failure is reported. Later builds reuse Docker's build cache. llama.cpp's conversion tools
   ([below](#conversion-tools-tuned-to-the-build-host)) are built in this step from the pinned commit with the build
   recipe's options for this machine.
4. **Stage the model on the host:** a Hugging Face model is downloaded on your computer (with the token
   `hf_token` for gated models), a local folder or file is used as it is. The containers get it read-only: a
   single file is mounted alone, never the folder it lies in, and a folder only itself (a model that needs files
   next to it, such as ONNX external data, is given as its folder). A local model or dataset that Ditto or an MCP
   client named is checked again right before each container starts ([Local files for AI clients](#mcp-server)).
5. **Security scan:** Trivy scans the image for HIGH and CRITICAL vulnerabilities (setting `enable_security_scan`,
   pinned image `aquasec/trivy:0.75.0`). The scanner never gets the Docker socket: the image is saved to an archive
   in a private folder of the build, Trivy reads only that file (read-only, without capabilities), and the log
   says when the archive is saved and removed again. Without room for the archive on the cache disk the scan is
   skipped with a warning that names the sizes. Findings are a warning in the log, not an error. A scan that does not
   finish within the build's time limit (`build_timeout`) is stopped with a warning.
6. **Importance matrix** (GGUF only, when chosen).
7. **Convert and quantize** in sandboxed containers ([Build sandbox](#build-sandbox)).
8. **Results:** the model file is collected, `build_info.json` is completed with the model files and their SHA256
   hashes, a `Model_Card.md` with hashes and usage notes is written, and a ZIP of these files is made. All of this
   is prepared in a hidden folder next to the output folder and moved into it only at the end, so a cancelled or
   failed build leaves no files in the output folder. An earlier finished build in that folder is never replaced: a
   later build goes next to it (`Q4_K_M-2`, with `Q4_K_M-2.zip`). Links in the build output are never followed.
   Per-build images are removed afterwards.

Further behaviour:

- **Cancel:** the Builder tab's **Cancel Build** button (enabled while the build the tab started runs; it asks
  for confirmation), Ctrl+C in `llm-cli build start` and the `cancel_build` tool (Ditto in the GUI chat, or an MCP
  client, for builds of its own process) all cancel through the build service. The running container is stopped,
  including a running security scan or image build, and a later step can never undo it; the button and Ctrl+C wait
  until the build has stopped and say so. Once a build has failed or is moving its files into the output folder,
  it can no longer be cancelled and finishes on its own.
- **Progress and live log:** while the build the Builder tab started runs, a progress bar under the Builder log shows
  the step and the percent from the build service, and the build's log follows live below it (secrets redacted, full
  paths, plain text, each line once; an AI that reads the log gets the folders by label). The step and the percent
  include the running build's own progress (preparing, image, model, modules, archive), so the bar moves during a build;
  it says 100 % only when the request has ended. While the model downloads from Hugging Face, the step says how far
  the download is over all files of the model, for example "Fetching model 37 % (1.2 GB of 3.4 GB)" (the bytes alone
  when a size is not known), and the bar moves with it; the files already there from an earlier attempt count from the
  start, and it is updated about once a second. `llm-cli build start --follow` and `get_build_status` show the same
  step. A search box finds lines; a filter shows all lines or only Info,
  Warnings or Errors. Lines the service no longer returns are noted instead of left out silently, and the view keeps the
  newest 20,000 lines.
- **Build status across programs (shared build state):** every program that builds (the GUI, a CLI call, each MCP
  server) writes a summary of each build request into the per-user folder (`build_requests/`: model as repo id or
  label, target, format, quantization, status, stage, progress, who started it and in which program; no host path,
  no secret) and one record per build into `<cache_dir>/build_records/`. So the GUI status bar, `llm-cli build
  status`, `list_build_requests` and `get_build_status` see the same builds, also a request that still waits in
  another program's queue; a request whose program has ended before it finished is shown as interrupted.
- **Build History (GUI):** **Build > Build History...** lists every build of every program (as `llm-cli build status
  --all`: failed, cancelled, interrupted and queued ones too) from the same query (`build_history.read_history`);
  **Show details** (or a double click) shows one build as `build status REQUEST_ID` does: its request with errors and
  notes, every attempt with its output folder (full path) and error, and the fix proposals AI clients made for it,
  marked AI-generated and never run. The status bar names this window for builds of other programs.
- **Build logs kept:** the full log of every build stays in the per-user folder until you delete it, secrets redacted, at
  most 16 MiB each (the first 4 and the last 12). **Build History... > Logs...** and `llm-cli build logs` list, show and
  delete them; `read_build_log` reads them too, also for a build another program ran.
- **Optimization and priority (GUI):** the Builder's **Optimization** list offers every level of `--optimization`
  (also `FAST`), and **Priority** sets the build priority of `--priority` (default normal; a failed critical build
  stops the pipeline).
- **The board's optimization profile:** every board of a target has a profile in its `target.yml`
  (`optimization_profiles`): the llama.cpp options and compiler flags the build recipe plans for its SoC (checked
  against the recipe by `llm-cli targets validate`), the recommended quantizations, the memory profile and the
  optimization level. The Builder lists the recommended quantizations first and starts the **Optimization** list at
  the profile's level until you pick one; a line under the board list shows the profile and the board's benchmark
  rows, each marked `measured by llmcf (board <label>, <date>)`, `published` or `unmeasured` (the shipped rows are estimates
  without a measurement and say so). `llm-cli build start` and AI callers (`start_build`, `check_build_request`)
  take the same level when none is given; `llm-cli targets boards`, **Build > Targets... > Boards...** and the MCP
  tools `list_targets` and `get_target_capabilities` show the profiles and the marked rows. A board test fills the
  measured values later (`gen_ts`, `prompt_ts`).
- **Build slots:** at most `max_concurrent_builds` builds (setting, 1 to 10, default 2) run at the same time in one
  program; a further build waits for a free slot (its stage shows "Waiting for a free build slot") instead of
  failing. A cancelled build keeps its slot until its container has stopped.
- **Unknown target:** the CLI, Ditto and MCP clients refuse an unknown target before anything runs (the CLI with
  exit code 2). A request that still ends up with nothing to build fails with "Nothing to build" instead of
  reporting success.
- **No hard time limit:** a step takes as long as it takes. `build_timeout` (default 3600 s) is a soft cap: a build
  you started goes on past it with one warning (Cancel stops it), one an AI started stops there and is never
  extended. `build_idle_timeout` (default 1800 s) stops a step that prints nothing for that long. A stage that keeps
  restarting without finishing and a model that repeats itself in the functional test are stopped as loops. An AI
  may only lower `build_timeout`; `build_idle_timeout` is yours alone (a lower value could stop your own long
  builds).
- **A build ends on its done marker:** the stage runner writes one end record as its very last step; a build is
  done only when that record says so, no clock can stop it after it, and a container that ends without it is a
  failed build. Only the stage runner's own record counts (in the build's end folder, which only the runner may
  write; on Docker Desktop the build is marked "end folder unprotected"), and only with the container's real exit
  status 0 and its inspect check: a module script cannot end a build early as done. Every build has one end reason (done, failed, cancelled, soft_cap, idle), which the Builder,
  `llm-cli build status`, `get_build_status` and `build_info.json` show; the CLI's waits end on it with their own exit
  codes ([CLI](CLI_Usage.md#build-status)).
- **A doorbell for every build's end:** with your own MQTT broker set, every build's end is published once with
  fixed words only (event, reason, request id), for your phone, your home automation or an AI client that waits;
  the framework never subscribes, a broker that is down never stops a build, and only you set it
  ([CLI](CLI_Usage.md#config-doorbell)).
- **Ditto follows up on its builds:** in the framework window, a build Ditto started or waited for gives Ditto one
  turn when it ends: it checks the result and proposes or runs the next step within its approvals.
- **Where a build goes:** see [Where finished models go](#where-finished-models-go) below. Every build lands in
  `<folder>/<target>/<model>/<quantization>/` with its golden ZIP next to it.

### Where finished models go

A finished build (a golden artifact: the model files, `build_info.json`, `Model_Card.md` and the ZIP next to the
folder) is saved to a folder you choose (eighth round, answer 3):

- **The output folder** (setting `output_dir`, default `~/llmcf/output`; on Windows `C:\Users\<name>\llmcf\output`).
  You set it once: **File > Output Folder...** in the GUI (the system's own folder dialog) or `llm-cli config
  output-folder PATH`, for example to a folder on a big second disk. An AI cannot change it. Builds in the old
  folder stay where they are and stay listed. Everything below the output folder is listed, so a folder that holds
  the framework's build folder, per-user folder or program folder (for example your home folder) cannot be the
  output folder.
- **The framework's build folder** (setting `build_dir`, default the data folder's `output` folder, where builds went
  before): a build you start in the GUI waits here until it is saved. Earlier builds stay here and stay listed.

Who saves where:

- **GUI:** when a build you started has finished, the system's folder dialog opens at the output folder for every
  golden artifact. **OK** saves it there, or you pick another folder. **Cancel** saves nothing elsewhere and deletes
  nothing: the build stays in the build folder, marked "not saved yet" in the Deployment tab, and **Save...** there
  saves it later.
- **CLI:** `llm-cli build start --output PATH` (`-o`, the old name `--output-dir` still works). At a terminal without
  it you are asked, with the output folder as the default (`-` keeps the build in the build folder; `llm-cli build
  save` saves it later). Without a terminal the build goes to the output folder.
- **Ditto and MCP clients:** always the output folder; `start_build` says so, and `get_build_status` names each
  finished build by its label (`output:<target>/<model>/<quantization>`), never by its host path. In `get_build_log`
  a line with a path on this computer names the framework's folders by label and any other path by its file name;
  paths below `/home/`, `/media/`, `/run/media/`, `/Users/` and `C:\Users\` count too (a local model on a USB disk).
  Your own windows show the full path.

Saving moves the build out of the build folder. On the same disk it is renamed and nothing is copied. Onto another
disk every file is copied, each copy is checked against its original by sha256 (a model file also against the hash
in its manifest), and only then is the copy in the build folder removed. A link in the build is never followed and
not copied; when anything was left out, the result names it and the copy in the build folder stays. The free space
is checked before copying,
with the reserve that always stays free. If a check fails, the build stays where it was and only the unfinished copy
is removed. A name that is taken is never overwritten (`-2`, `-3`). A system folder, the framework's program folder,
its build folder and its per-user folder are refused as destinations. A build you saved outside the output folder
stays listed, and so does every build in an earlier output folder after you changed it (`saved_artifacts.json` in the
per-user folder). `llm-cli deploy list-artifacts`, the Deployment tab and
`list_artifacts` show the output folder, the build folder and the saved folders; an AI reads `output:`, `builds:` and
`saved:` labels.

### Identical builds

Before a build, `check_build_request`, `llm-cli build start` and the GUI's builder form look for a finished build
with 100 % the same
chosen options (eighth round, N11): the model and its exact commit (a local model: every weights file by
name, size and modification time), the target and the sha256 of its folder, board, format, quantization, importance
matrix and the sha256 of the calibration data, optimization, context length, GPU use and task. Other weights or
another quantization is never identical. Every build records these options in its manifest (`build_options`, with
their sha256); builds made before do not have them and are never reported.

- **GUI:** the builder form names the earlier build with its full path. **Use the existing build** starts nothing:
  the folder dialog opens at the output folder and the earlier build, with its golden ZIP, is copied to the folder
  you pick (the free space there is checked first, every copy is checked by sha256, the earlier build stays where it
  is; the identical build there already is not copied again, and another build under that name is replaced only
  after you accepted the full list). **Build again** builds anyway, **Cancel** does neither. When the model's newest
  commit is not known yet, the form asks Hugging Face once for the commit, only when an earlier build could be
  identical and never in offline mode; without the commit the form says that it could not be checked.
- **CLI:** `llm-cli build start` asks the same question at a terminal (`u` use it, `a` build again, `c` cancel);
  "use" copies the earlier build into the folder the build would have gone to (`--output`, the prompt's answer or the
  output folder), with the same checks. Without a terminal it names the earlier build and builds as given.
- **AI clients:** `check_build_request` lists such builds in `earlier_builds` (`identical`, or `commit_unchecked`
  when the commit was not looked up) with a note; `start_build`'s question says that it builds an identical build
  again.

Nothing is ever skipped by itself: you (or the AI after telling you) decide.

### Conversion tools tuned to the build host

The target images build llama.cpp's conversion tools (`llama-quantize`, `llama-imatrix`, `llama-perplexity`,
`llama-completion`, `llama-bench`) from source with the same recipe as Ditto's server
([How the runtime is built](#how-the-runtime-is-built-self-built-llamacpp)); the shipped Rockchip target and the
template for new targets use the same steps.

- **The pin, by commit:** the engine passes `LLAMA_CPP_TAG` and `LLAMA_CPP_COMMIT`; the image fetches the commit and
  stops unless `git rev-parse HEAD` gives it back, so a moved tag cannot change what is built. The setting
  `llama_cpp_version` cannot move it either; a different value gives a warning.
- **Tuned to the machine that runs them:** the image runs on the build host, so `LLAMA_CMAKE_ARGS` is the recipe's
  plan for purpose `host-tools` from a probe of this machine, taken right before the image build (or this machine's
  stored profile if the probe fails): its CPU features written out (AVX-512 only where the CPU has it, no AVX2 on a
  CPU before Haswell, so no illegal instruction), or all CPU variants, the best one chosen at run time, when the
  probe could not tell every feature. Without a probe, or with a Docker daemon on another machine, the Dockerfile's
  default applies: the fixed x86-64 baseline these tools always had (AVX2, FMA, F16C, no AVX-512), written out.
- **Every build:** after these options the image sets what every build has (nothing downloaded at configure time,
  no subprocess support, the build number and commit); words that are not `-DNAME=VALUE`, options that download
  whenever they are set and a configure log that reports a download stop the build, and `llama-bench --version`
  must report the pinned build and commit. Build arguments of a build request cannot replace the three llama.cpp
  arguments, and CPU or CMake flags from the module wizard or an AI never reach them.
- **Recorded:** the build log names the tuning, and `build_info.json` keeps it under `llama_cpp_tools` (tag, commit,
  tuning, plan ID and its words).
- **Same output:** the GGUF `llama-quantize` writes does not depend on this tuning. Measured at the pin with GCC
  13.3 on a synthetic 6 MB llama model: Q2_K, Q3_K_M, Q4_0, Q4_K_M, Q5_K_M, Q6_K, Q8_0, IQ4_NL, IQ4_XS and TQ2_0
  (without an importance matrix) were byte-identical from three builds: the default baseline, AVX-512 with AMX, and
  AVX without AVX2 or FMA. Building the five tools took 3 to 6 minutes on a 4-core virtual machine (`-j4`).

---

### Auto-Tuning: the best quantization for a board, measured

Which quantization of a model, and whether with the importance matrix, gives the best quality that still fits a
board is measured, not guessed: **Auto-Tuning** tab, `llm-cli build tune start` ([CLI](CLI_Usage.md#build-tune)), or
the optional AI tool `start_tuning` (you answer every run).

- **One build.** A tuning run is a build of the build service: the model is fetched and converted to F16 like for
  any build, then the framework's own measuring stage quantizes each candidate with the build image's pinned
  `llama-quantize` (with the importance matrix a build would use) and measures it with `llama-perplexity` against the
  reference's logits, in the build sandbox without network. Each quantized file is deleted after its measurement; the
  result is a report (`tuning_report.json` next to the run's `build_info.json`), no model. Cancel, the disk
  reservation, the build history and continuing an interrupted run work as for every build; a continued run measures
  only what is missing.
- **Candidates.** The types the board's profile recommends (in its order) whose [memory estimate](#targets-and-capabilities)
  says they fit or are tight, plus every type you name, whatever its estimate: nothing is refused. Without a board
  profile Q8_0, Q6_K, Q5_K_M, Q4_K_M, IQ4_XS and Q4_0; at most 8 per run. Types below 5 bits per weight are measured
  with the importance matrix; "both" measures them also without one.
- **Quality.** The KL divergence of each candidate's next-token probabilities from the original's (with its
  uncertainty) and the top-1 agreement (how often both put the same token first), on a fixed evaluation text
  (`data/evaluation`: public-domain English and German prose, never the calibration text). The original is the F16
  model, or a Q8_0 made from it when the F16 does not fit into three quarters of this computer's memory. 16 chunks of
  512 tokens by default (4 to 48); the reference's logits file needs about 0.4 GB for a vocabulary of 49k tokens and
  1.2 GB for 152k, which the disk check counts.
- **Speed.** Only measured: the tokens per second a board test measured for this model, board and type
  (`llm-cli device runtime verify --bench-model` after a build of that type), read whenever the report is shown;
  otherwise "not measured on the board".
- **The recommendation.** Of the measured types that fit the board (when none fits: the tight ones; never one that
  does not fit), with a KL divergence of at most 0.10 and, where a board speed was measured, at least 8 tokens per
  second: the lowest KL divergence, the smaller file when two are within their uncertainties. Up to 0.05 reads good, up
  to 0.10 usable. It is a recommendation: **Build the Recommended** (or `llm-cli build tune build`) starts the normal
  build of that type, which names the run in its `build_info.json`; any other measured type can be built the same way.
- **Limits.** GGUF only (RKLLM and RKNN are measured on the board). A KL divergence on fixed prose is no task test
  (`llm-cli ditto eval` is). The build computer's CPU measures quality, not the board's speed.

### Large models: disk and memory first, one F16, GGUF input, per-tensor recipes, the tokenizer checked

- **Disk and memory before the build.** `llm-cli build start`, `build preflight` and the Builder (a line under the
  memory estimate) show this computer's disk per file system and the memory the conversion needs, with fits, tight or
  does not fit. What does not fit is your decision: the Builder asks (No is the default), the CLI asks at a terminal
  and needs `--accept-resource-risk` without one. An AI's build keeps the disk rule's refusal; its question shows the
  same numbers.
- **One F16 per model.** A quantized GGUF build converts the model to F16 once, shared by the importance-matrix job and
  the build job; after the build the F16 of a Hugging Face model at its commit is kept (setting
  `keep_f16_intermediates`, only with room on the disk), so the next build, another type, an Auto-Tuning run or the
  recommended type, starts from it. Build > **F16 Intermediates...** and `llm-cli build f16 list|delete` list and
  delete them. Measured with SmolLM2-135M-Instruct: an Auto-Tuning run of three candidates on the kept F16 converted
  nothing (convert stage 0 s).
- **A GGUF file as input.** At its own type (or without a type) it is passed through; at another type it is quantized
  again, with `--allow-requantize` for a quantized file (without it the pinned llama-quantize refuses) and a warning:
  measured on SmolLM2-135M-Instruct, Q4_K_M made from a Q8_0 file has a KL divergence of 0.0904 from the F16, made
  from the F16 0.0855.
- **Per-tensor types.** `--tensor-type PATTERN=TYPE` (Builder: **Per-tensor types**) gives llama-quantize per-tensor
  overrides; the memory estimate counts them, and a recipe made from such a build is format 3. They are measured like
  any type: an Auto-Tuning candidate `TYPE+PATTERN=TYPE,...` (**Per-tensor candidates** in the tab, `--candidate`).
  Measured: Q4_K_M with `ffn_down=q6_k` 0.0665 against 0.0855 for plain Q4_K_M (top-1 81.2 % against 78.5 %), 109 MB
  against 105 MB.
- **The importance matrix from a file or from Hugging Face.** `--imatrix-file PATH` or `hf:owner/name/path` (Builder:
  **Importance matrix file**) is used instead of computing one; its tensor names are compared with the model's, and a
  matrix of another model stops the build with the reason.
- **Tokenizer and chat template checked after every GGUF build**: vocabulary, EOS, the token ids of a fixed text
  against the source's own tokenizer, the chat template against the source's and rendered with a fixed conversation,
  and its special tokens read as one token each. Shown at the end of the build and kept in `build_info.json`; it warns,
  it never fails a build. Measured: SmolLM2-135M-Instruct at F16 and Q4_K_M passed (146 tokens of the fixed text
  equal to the source tokenizer's).

### The Models tab: every model and build in one list

The **Models** tab lists everything model-shaped on this computer in one table: the models downloaded into the models
folder (the Hugging Face browser's downloads) or into a folder the AI may use, Ditto's own models, the Builder's copies
of Hugging Face models, the local inputs of earlier builds, the kept F16 intermediates and every finished build. Each
row shows the name, the kind, the format, the quantization type (a GGUF file's own type, read from its header; a
build's from its `build_info.json`), the size, where it lies, the date, a build's target and board, and what is known
about it: "tested on" the boards it passed a board benchmark on, its tokenizer check, and the newest benchmark of the
same file on this computer. **Show:** filters by kind, **Search:** by name, type, target or board, **Refresh** reads
the disk again (the tab reads it the first time you open it, never at the program's start). With nothing listed, the
tab says so and offers **Download a Model...** (the Hugging Face browser).

The buttons act on the selected row: **Open Folder** (its folder in your file manager), **Build Info...** (a build's
manifest and model card, as plain text), **Deploy...** (the Deployment tab with this build selected), **Benchmark...**
(the Benchmark window with this model) and **Delete...**. Deleting always goes through the deletion of the thing's
owner, with the exact list (full path, file name, size), the trash or for good, and "No" as the default: a build (its
folder and its golden ZIP), a download in the models folder, a kept F16 intermediate. Ditto's models are managed in
**Ditto > Advanced > Local Models...**; files in your own folders, the Builder's copies and the inputs of earlier
builds are never deleted here. The same list at the command line: `llm-cli models list` (`--kind`, `--search`,
`--json`), `llm-cli models delete NAME`. An AI reads the same rows, read-only, through `list_artifacts` and
`list_local_files`.

### A model archive for a computer without a network

A computer without a network cannot fetch its model from Hugging Face. **Model Archives...** in the **Models** tab or
**Build > Model Archives...** (or `llm-cli models archive`) carries it there in one checked piece: on a computer with a network, enter the model
(`owner/name`) and, if you want, a commit or branch, and **Write a Model Archive...** writes one `.llmcfmodel` file with
exactly the files a build of that commit uses (the weights, `config.json`, `generation_config.json`, the tokenizer
files, the chat template and the model card), the licence and gating of the model and of its base models, a sha256 per
file and one over the whole, signed with your own key. A gated, restrictive or unknown licence is shown and asked first.
Carry the file over yourself. On the other computer, **Take in a Model Archive...** (with the file's sha256 and the
writing computer's public keys, when you give them) checks it before anything uses it
(its layout, its signature, every file's sha256, nothing unexpected; on any problem nothing of it stays), shows the
licence, and takes it in only after your "Yes". A build then names the model as `owner/name@commit` and uses these
files in its network-less sandbox without asking Hugging Face anything. The archive also appears as a row of kind
"Model archive" in the list, and **Delete...** removes it. An archive is yours: it is never uploaded, and only recipes
and target modules are shared. What the build runs with (images, wheels, the llama.cpp commit, packages) comes with the
build's preload, one for many models.

### Comparing the quality of built models

**Compare Quality...** in the Models tab (or `llm-cli models compare`) compares GGUF models you already have by their
perplexity on the auto-tuning's fixed evaluation text in English and German (never the calibration text), with the
tuning's context and chunks, so its numbers read like the tuning's report: tick the models, choose a base to compare
against (for example the F16 or a Q8_0 of the same model), **Compare**. They are ranked, lower is better, each with its
ratio to the base; a model whose measurement failed is listed with its reason. Ditto's own models run on this computer,
every other model only in the Docker sandbox. For a model not built yet, the auto-tuning measures the types itself.

### The Benchmark window

**Build > Benchmark...** (or **Benchmark...** in the Models tab) measures a GGUF model with llama-bench: how fast it
processes a prompt (pp512) and generates text (tg128), three repetitions each. Choose the model, where it runs and,
on this computer, the number of threads (empty: llama-bench's own choice), then **Run Benchmark**; **Cancel** stops
the run. On **this computer**, Ditto's own models run natively; every other model runs only in the Docker sandbox with
the llama-bench built in the builder container (`llm-cli ditto runtime install --placement container`), because a
model made for a board, measured here, says how fast this computer is, not the board; the window says so next to the
choice. On **a paired board**, give the model's path on the board: the board's runtime runs the checks and the short
llama-bench run, asks first (No preselected) whether a model that is not a catalog model may be loaded, and a passed
run is recorded as "tested on" that board. The results are a table: test, tokens per second with their deviation,
threads, backend, where, model and time; the runs on this computer are kept and listed under it. At the command line:
`llm-cli models bench NAME [--threads N] [--json]` and `llm-cli models bench-results [--json]`; on a board `llm-cli
device runtime verify DEVICE --bench-model PATH`. Measured on 2026-11-11 on a 4-core cloud machine with the pinned
llama.cpp (b11429, CPU, built from source), SmolLM2-135M-Instruct at Q8_0 (145 MB) through the window and the command
line: pp512 1,814 to 2,348 tokens/s and tg128 167 to 201 tokens/s on 4 threads, pp512 739 to 773 and tg128 71 to 88
on 1 thread (a shared machine spreads); Cancel ended a running measurement within about a second.

## Build sandbox

Conversion containers run untrusted model code (for example custom tokenizers), so they are locked down
(setting `build_sandbox`, default on):

| Measure | Effect |
|---|---|
| Your user ID instead of root, and the stage modules under their own user | Files belong to you. The stage runner runs as you with only the two rights to switch users; every stage module runs under the image's stage account without any capability, so it cannot read the runner's memory or write the end folder. The runner is the framework's runtime layer, mounted
read-only, never a target's `build.sh`. The runner checks this before the first module and the framework checks the container before it starts; either refuses the build with a plain reason. The build log says which mode a build ran in. Both share one group, yours: what a module writes, even a file its tool made private, stays readable and removable for you. The layer's two static tools (busybox and the uid switch setpriv) are made once on this computer, the way you choose in **Build > Build Container Images...**: built here with util-linux setpriv (the default), built here with the framework's own small Rust program llmcf-setpriv, or fetched pinned (setpriv then only as llmcf-setpriv from a release of this project). |
| No network (`network_mode: none`) | The model cannot send data anywhere; libraries cannot download anything. All Hugging Face libraries are set to offline. |
| No Linux capabilities (`cap_drop: ALL`) and `no-new-privileges` | No privilege escalation. |
| Read-only image filesystem | Only the build's own work folder, a 1 GB `/tmp` and the output folder are writable; the staged model is mounted read-only. |
| Process limit (`build_pids_limit`, default 4096) | Protects against runaway processes. |
| Optional memory limit (`build_memory_limit`, e.g. `24g`) | Protects the host from running out of memory. |

Because the sandbox has no network, everything is downloaded beforehand on the host: the model (step 4 above) and
the toolkits (in the image build).

### Podman instead of Docker

A container engine that already answers (a Docker service, Docker Desktop, your own rootless Docker) stays: the
installers install no second one beside it, and `--engine=` turns that off. Where none answers, rootless Podman is the
container engine `install.sh` sets up by default (`podman`, `podman-docker` where it fits,
a sub-id range for your account and your `podman.socket`); rootless Docker comes with `--engine=docker` or where
Podman cannot be installed, and Docker as root with the group `docker` only with `--rootful` (see
[Installation](../README.md#installation)). No standing rights that can do more than needed: a rootless engine
builds the same containers with your own rights. The framework finds the engine by itself: when `DOCKER_HOST` is not
set it takes your rootless Docker (`$XDG_RUNTIME_DIR/docker.sock`), then your Podman socket, before a Docker daemon
that runs as root, and sets `DOCKER_HOST` for its own process and the programs it starts
(`orchestrator/utils/docker_engine.py`, one helper for the build engine, the builder image, Ditto's container, the
Docker check and `scripts/build_container_image.sh`). A `DOCKER_HOST` you set always wins. `podman-docker` links
Docker's socket names (`/run/docker.sock`, `$XDG_RUNTIME_DIR/docker.sock`) to Podman's sockets; such a name, or a
socket where Podman answers, counts as Podman, not as a Docker daemon. `llm-cli mojo` names the engine in use, says
whether it runs rootless, warns when your account is in a group with root effect (`docker` on Linux, `docker-users`
on Windows) with what it means and the way to a rootless engine, and warns, with the way out, when `DOCKER_HOST`
still points at a Podman socket while your rootless Docker runs (a setting left from an earlier Podman session; your
`DOCKER_HOST` still wins). Under rootless Docker (`docker info` lists
`name=rootless`) uid 0 inside a container is you outside, so the framework's containers that would run as your uid
run as `0:0` there; the sandbox's other limits stay.

Checked with Podman 5.8.2 and buildah 1.43.1 on Rocky Linux 9.8 and against Podman's sources:

| Under Podman | |
|---|---|
| Works | The Docker API the framework uses (containers, images, logs, `docker save` for the security scan); image builds through Podman's builder (buildah) with build arguments, labels and target stages; `RUN --mount=type=bind` (read-only by default, as with BuildKit), multi-stage builds and heredocs (buildah 1.35 and later; Debian's and Ubuntu's buildah leave heredocs out); `scripts/build_container_image.sh` (it builds with `DOCKER_BUILDKIT=0`, so Docker's CLI never asks Podman for BuildKit); the framework's sandboxed containers, which run as your user: under rootless Podman they get Podman's user namespace mode `keep-id`, so your uid is the same inside as outside, they can write your folders, and what they write belongs to you (without it a container with your uid sees your folders as root's and stops with "Permission denied"; checked with Podman 5.8.9 rootless). The containers of the conversion stages start as root of the user namespace instead (which is you outside) and switch to the stage account themselves; they need sub-ids that reach it, which the doctor checks. |
| Refused before it starts | A GPU build with an NVIDIA GPU: Podman's Docker-compatible interface takes only CDI device requests and drops Docker's GPU request (`--gpus`) without a word, so the build would run without the GPU. The build is refused with the reason; Ditto's container runs on the CPU and says why. |
| Not there | BuildKit itself: Podman's `docker buildx` is buildah, without BuildKit's frontends (`# syntax=`), cache export or drivers. Images are built through Podman's API instead. Features that need BuildKit, such as the planned Hailo images, are refused under Podman with the reason (`podman_refusal`). |
| Not tested | A complete target build and a Ditto container run under Podman end to end (the builder container's and the build stage's container settings were run against Podman 5.8.9 rootless); an AMD or Intel GPU passed through as `/dev/dri` under rootless Podman on real hardware: the host's render group is not mapped into a rootless container, so such a container gets Podman's `--group-add keep-groups` (your own groups, as Podman documents it; it needs crun) instead of the numeric group. |

For a GPU build or BuildKit, switch to rootless Docker: remove `podman-docker` (`sudo dnf remove podman-docker`,
`sudo apt remove podman-docker`, ...), then `sudo ./install.sh --engine=docker`; it installs Docker CE from Docker's
repository for your system with its key checked, rootless for your account, and asks before dnf removes or replaces
anything.

---

## Self-healing

When a build fails, the self-healing manager looks at the log:

1. **Known problems** are recognized by fixed rules: out of memory while compiling the image, a conversion killed
   by the out-of-memory killer, a full disk, missing permission for the Docker daemon, a network problem, outdated
   package sources in the base image.
2. **Otherwise Ditto** analyzes the log, if an AI provider is set up. Its answer must match a fixed structure
   (summary, cause, one suggested step, confidence, host or device) and is discarded if it contains a dangerous
   command.

The proposal waits for your decision: a dialog in the GUI, a question in the CLI, or the `resolve_healing` tool
for Ditto and MCP clients (setting `healing_approval_timeout`, default 900 s). The dialog and the question say where
the step runs ("Where it runs: this computer" or "the board"), as does an AI client's fix proposal. The framework only applies fixed,
built-in fixes itself:

| Problem | What the framework does after your "yes" |
|---|---|
| Out of memory while compiling the image | Sets `build_jobs` to 1 and retries |
| Network problem | Retries once |

Everything else, including every AI suggestion, is shown as a manual step and never executed. A full disk is such a
manual step too, because the framework deletes nothing without your list (before, a "yes" removed the
framework's dangling images and cleared the whole Docker build cache, other projects' too): when Docker's disk is
full, the dialog's **Free Docker space...** button (also **Tools > Framework Build Images...**) or `llm-cli doctor
--fix --tier 2` in a terminal lists the framework's build images with name, id, size and what each is; nothing is
ticked, and only the ones you tick and confirm are deleted. Then start the build again. Docker's build cache is never
cleared by the framework. A retry gets its own build ID (`<job>_r1`), and both logs are kept.

**Proposals from AI clients.** An MCP client that does Ditto's job (prompt `diagnose_build_failure`) can hand its own
analysis of a failed build to the framework with the tool `propose_healing_fix`: a summary (up to 300 characters),
the cause and one manual step (up to 2000 each), its confidence and whether the step is for the build computer or
the device. It goes through the same checks as Ditto's analysis, including the dangerous-command filter (a proposal
that pipes a download into a shell, makes files world-writable, deletes the root or home folder or overwrites a disk
is refused and nothing is kept), and like every local change it is confirmed by you unless your permissions allow
it (it may offer "yes, and do not ask again", since it only stores text you read). A proposal is accepted only for a
failed build, at most 10 per build. It is kept in `~/.llm-framework/client_proposals.json` and shown with who
proposed it and as AI-generated: in `get_build_status` (`client_proposals`, marked as untrusted text), in
`llm-cli build status <request>` and in the GUI (**Tools > Fix Proposals from AI Clients...**, with a status bar notice
for a new one). "Who" is the caller the framework knows (a local stdio client, a named token, or Ditto) and the
client's own name, marked as self-reported. The framework never runs such a step, and `resolve_healing` refuses to
apply it.

---

## Deployment

Deployment copies a finished build to a board over SSH and installs the model file there.

- **Trust on first use:** the board's host key is shown with its SHA256 fingerprint (the same format as
  `ssh-keygen -lf`). Only after you confirm is it stored in the framework's own `~/.llm-framework/known_hosts`.
  A changed key is always refused.
- **Pairing:** on the first connection your password is used once to install the framework's own Ed25519 key
  (`~/.llm-framework/id_ed25519_llm_framework`) on the board. The password is never stored; later connections use
  the key.
- **An account of its own for the framework, if you want it:** on a board where the framework's root step works
  (OpenSSH with sudo, or the Dropbear tier), pairing asks whether the framework gets its own account `llmcf-deploy`,
  with "No" as the default. With a yes it signs in as that account from then on, and its key leaves yours. The account
  gets a random password for this board: you see it once, and your vault keeps it. Root is open to the account only
  while a deploy or another root step runs; your password and the root password stay as they are. A board paired with
  the probe kit or by code is asked at its first sign-in, for which you enter your board password once. On a board
  with Dropbear the password also signs in over SSH, since Dropbear cannot refuse that for one account; its length is
  the protection. `llmcf-deploy` may not use Docker, so a package with Docker images goes to the board with your own
  account and password. A scan with your password (`llm-cli scan --device` or Builder tab > **Scan / Import...**)
  sets the account up again, with a new password. **Boards > Boards and Devices...** **> Accounts...** and `llm-cli
  device accounts` show the framework's accounts on a board, show you that password again and change it
  ([CLI](CLI_Usage.md#device-accounts)); a change reaches the board at once or at the next contact with it. There you
  also remove `llmcf-deploy`, `llmcf-engine` with its runtime, or models from the board, with your own account's
  password and after the full list; the framework signs in as you again before its own account goes.
- **OpenSSH or Dropbear, changed at any time:** the framework works with both SSH servers of a board, and
  **Boards > Boards and Devices...** **> SSH server...** or `llm-cli device ssh` changes from one to the other without
  pairing again ([CLI](CLI_Usage.md#device-ssh)). OpenSSH protects the framework's key better, Dropbear is the lighter
  one; on a board with Dropbear the upgrade to OpenSSH is offered first. The new server starts beside the old one, you
  confirm its host key, the framework signs in there with its key, and only then you decide what becomes of the old
  one: it keeps running as your fallback, it is switched off, or Dropbear is removed. When the server in use does not
  answer but the fallback does, the framework says so and asks you; it never changes by itself. Enterprise mode takes
  only OpenSSH.
- **Package:** a ZIP with the model file, the build's manifest and model card, `checksums.sha256` and a generated
  `deploy.sh`. Only model files are deployed (`.gguf`, `.rkllm`, `.rknn`, `.onnx`, `.safetensors`, `.bin`); a
  build with several weight files is refused.
- **A package without a board** (`llm-cli deploy package`; GUI: Deployment tab > **Create package only…**): the
  package of the selected build for the chosen profile, with Docker images for a board without network if you tick
  **Use Docker Containerization?**: its table lists the containers such a package carries for the profile (the
  inference engine with its image, setting `image_inference_runtime`, and the hardware access the profile's target
  gives it), every one ticked, which is what `--docker` packs; untick one to leave it out. Like the CLI, the GUI takes any path: **Other build or model file…** adds a build
  folder or a model file to the build list. No board is contacted. The GUI opens the folder
  dialog at the output folder, as for every golden artifact, and names the package's full path, or the reason and
  the next step when it cannot be made. Copy it to the board and run `deploy.sh` there, or deploy it later.
- **An existing package** (`llm-cli deploy run PACKAGE_PATH`; GUI: Deployment tab > **Deploy existing package…**):
  a ZIP made earlier goes to the board in the address field, with the same host-key question, one-time password,
  wait and trusted-device record as **Deploy to Target**. The **Port**, **Name** and **Wait for the board** fields of
  the tab are the CLI's `--port`, `--label` and `--wait`, for both buttons.
- **On the board:** the package goes into a private temporary folder (`mktemp -d`), `deploy.sh` (run with `sh`,
  so boards that mount `/tmp` with `noexec` or have no bash work too) checks every checksum with `sha256sum -c`,
  copies the model to `~/models` (or `$MODEL_DIR`), only when the copy there has another sha256 (deploying the
  same package again copies nothing), and the temporary folder is removed. For GGUF it prints how to start the model with the start script of the
  [self-built runtime](#runtime-on-the-board-self-built-llamacpp) when that is installed on the board (on
  127.0.0.1 with the board's key), otherwise how to deploy it; it never points to a `llama-server` found on the
  board's `PATH`. For RKLLM it names the RKLLM runtime the model needs.
- **RKLLM models bring their runtime:** a `.rkllm` model runs only with an RKLLM runtime (`librkllmrt.so`) of its own
  major version, 1.x or 2.x. The framework reads the version from the file, for your own builds and for files of
  others, loads the matching runtime (1.3.1 or 2.0.0) from Rockchip's repository once, checked against a pinned SHA256,
  and packs it with its licence. On the board it lies in a folder of its own beside the models,
  `~/models/rkllm-runtime-<version>`, so 1.x and 2.x work side by side and the runtimes the board already has stay as
  they are. `deploy.sh` prints the command that starts your program with it (`LD_LIBRARY_PATH=...`).
  - Leave it out with `--no-runtime` or the box **Bring the RKLLM runtime along** when the board has the right one. The
    model is then refused when the board's last probe names only the other version, and `deploy.sh` looks at the
    board's libraries once more; `RKLLM_RUNTIME=/folder/librkllmrt.so sh deploy.sh` names one in another folder. A
    runtime that was not found or names no version (1.0) is only a note, because programs such as RKLLama bring their
    own.
- **The probe decides what fits:** before a `.rkllm` or `.rknn` model is uploaded, the framework probes the board over
  the same connection and keeps the result as the board's probe. What counts is the kind of model, its purpose and the
  chip:

  | Model | Purpose | Runs on | Boards |
  |---|---|---|---|
  | `.gguf` | language models | CPU | every board |
  | `.rkllm` | language models | NPU, with the RKLLM runtime | RK3588, RK3576, RK3562, RV1126B |
  | `.rknn` | vision and audio models, for example YOLO | NPU, with the RKNN runtime (`librknnrt`) | every Rockchip board of the target, the RK3566 and RK3568 too |

  A model for an NPU the board does not have, and an RKLLM model for an RK3566 or RK3568, are refused before anything is
  uploaded, with the way on: build GGUF, which runs on the CPU there. Nothing is refused on a guess: when the probe
  fails or does not know the chip, the deploy goes on.
- **Docker mode** (`--docker`, GUI option): also packs container images and starts them on the board. This mode
  is experimental and not verified in this version. An image goes into a package only when it is pinned by its
  digest (`image_inference_runtime: name@sha256:...`) or was built on this computer (it exists here and was never
  pulled); an image named only by a tag that was pulled, and the default `llm-framework/inference:local` (a local
  name; no framework image is published) until you built it here, are refused with the reason before anything
  is copied. A digest-pinned image that is not here is pulled by its digest, never by a tag, and a failed export
  stops the package instead of leaving the image out. A digest-pinned image is packed under the local name
  `<repository>:lcf-<first 12 hex characters of the digest>` (`docker load` does not restore registry digests), and
  `deploy.sh` starts every packed image with `--pull never`: the board runs exactly the packed image, and a board
  where it is missing stops instead of pulling one from a registry. `deploy.sh` installs the model as without Docker
  (into `$MODEL_DIR`, by default `~/models`) and gives that folder to the inference container read-only at `/models`,
  with `MODEL_FILE` naming the model there (before, the container started without the model). Deployed again, it
  loads an image only when the board's Docker does not hold its id yet and replaces the container `llm-node` it
  started before (it carries the label `org.llmcf.package`); a container of that name it did not start is never
  removed: `deploy.sh` stops and tells you to rename or remove it. A board runs bare metal, and Docker goes by
  the board's memory (rounded up to whole GB, as boards are sold): below 2 GB `deploy.sh` stops before it loads
  an image and says why, from 2 to under 4 GB it notes that memory is tight for a container engine beside the
  model, and from 4 GB Docker runs but is not recommended. A board probed before is checked already on your
  computer: the deploy refuses a Docker package for it before anything is uploaded, and the Deployment tab
  unticks and locks its Docker group for it, with the reason beside it. Packages of earlier
  versions also started a
  Qdrant sidecar (`qdrant-sidecar`) that nothing uses any more: after a deploy the framework looks whether it is
  still on the board and tells you (the deploy result, and a Mojo Oracle line for that board), with the command to
  remove it there. The framework never stops or removes it.
- **Trusted devices:** after a successful login to a board whose host key you confirmed (a deployment in the GUI or
  with `llm-cli deploy run`, a probe with `llm-cli scan --device`, a `device runtime deploy`), the framework records
  it in `~/.llm-framework/devices.json`: your label, address, user, the confirmed host key and whether the
  framework's key logs in (paired); the device id is derived from the host key. `llm-cli deploy devices
  list|add|edit|remove` shows and manages them (`edit`: a new address or host key, pasted or read from the board,
  old and new fingerprint shown, "No" by default, audited) ([CLI](CLI_Usage.md#deploy-devices)). These are the only devices an AI
  client or Ditto can name for a deploy, and only while the framework's `known_hosts` still holds that key; no tool
  trusts, pairs or records a device.
- **Boards and Devices window** (GUI: **Boards > Boards and Devices...**): every board you probed or trusted in one
  table, with what only you see (the board's account, the full host-key fingerprint and whether `known_hosts` still
  holds it, since when and how it was trusted, the last deploy, the system of its probe, its deploy settings and the
  deployed runtime). Its buttons call the same functions as the CLI, with the same questions ("No" is the default)
  and audit records: **Pair by code...** (`deploy devices pair-code`: the boards whose probe shows a pairing code on
  this computer's local links, the code you type, then, once the board's root step went through, the board's host keys
  pinned without a host-key question, through the same pairing core as a probe kit's result, with the board's address
  on the link; a step that failed is no pairing, and you read why),
  **Add a trusted board...** (`deploy devices add`), **Edit address or key...** (`deploy devices
  edit`: host name or IP address, port and the key pasted or read from the board, old and new side by side; with a
  new key the board's probe, deploy settings, deployed runtime, deploy record and "tested on" records move to its new
  device ID, each copied and checked before the change),
  **Remove trust...** (`deploy devices remove`: without it, a board paired once stays allowed for AI deploys; then its
  stored probe, settings and measurement go too after your yes to their list), **Settings...**, **Runtime plan**,
  **Status**, **Build runtime...**, **Deploy runtime...**, **Verify...**, **Remove older runtime packages...** and
  **Remove older builds on the board...** (the `device` commands below; deletions in the deletion dialog with the
  full list), and **Check this board (Mojo)** (one connection to the board's SSH port, no login). Every contact with
  a board and every build runs in the background with Cancel; a password is asked each time and never stored.
- **Address or host name:** you enter what you know, the board's IP address or its host name (`myboard.local`).
  The host key is trusted per name you enter: a board you reach by both names is confirmed once for each, and it
  stays the same trusted device.
- **When the network drops** (a board with Wi-Fi only, such as the Radxa ZERO 3W): the deploy waits for the board
  (300 s by default; `--wait` in the CLI) and shows that it waits, how long it has waited and the limit, with Cancel
  in the GUI and Ctrl+C in the CLI. It tries the SSH port every 5 seconds; once the board answers, it logs in again
  with the same host key check (a changed key is refused, also now) and continues. The upload goes to `<name>.part`
  and resumes at the bytes that arrived once their sha256 on the board matches the same bytes here; otherwise it
  starts again from the beginning. The whole package's sha256 is checked on the board before it is renamed.
  `deploy.sh` runs on the board on its own (detached, its output in a log file there) and is started once, never
  twice, even when the connection drops while it runs. A board that restarted (its upload folder is gone) ends the
  deploy with the reason: deploy again. A failure on the board itself, such as a full disk, ends it at once.
  A deploy that ends before `deploy.sh` started (cancelled after the upload, the connection given up, an error)
  leaves its upload folder on the board; the next deploy of the same package (same name and sha256) continues in it
  and sends nothing again when the whole package arrived, while a deploy of any other package removes it first. What
  earlier runs left on the board and no run uses any more (nothing changed in it for over four hours) goes before a
  run makes its own folder ([decision](DESIGN.md#decision-round-144)).
- **Why a board cannot be reached:** four reason codes, each with what happened and what you can do, in English and
  German, in the GUI and the CLI: `device_host_down` (nothing answers: switched off, another network, a host name
  that does not resolve, or a firewall that drops the connection), `device_port_closed` (the board answers but
  refuses SSH on that port), `device_auth_failed` (the login was refused), `device_host_key_changed` (another host key
  than the one you trusted). An AI gets the plain code and a next step without the address or the account.
- **KV cache** (Deployment window, `llm-cli device settings --kv-cache`): `f16`, `q8_0` or `q4_0` for the board's
  server (`-ctk`/`-ctv`). Automatic by default: `q8_0` when little memory is left next to the model on the board
  (from its probe), otherwise `f16`; the window says which and why. A choice you make in the window is kept in the
  board's deploy settings; without one, the saved choice stays as it is. `f16` switches the quantized cache off. A
  package made in the Deployment window names it in the start command its `deploy.sh` prints.
- **Benchmark on a board** (Deployment window): models built for a board are measured on the board itself, never
  on this computer. Choose the board and the model on it (after a deploy both are filled in) and click "Measure on
  the board": the runtime checks and a short `llama-bench` run there (the board needs the framework's model server,
  `llm-cli device runtime deploy`). You are asked first, with No preselected and with the board and the model named,
  whether a model that is not a catalog model may be loaded there; your yes is written to the audit log. A passed run is recorded with the build of that
  model, and the build list shows "tested on <board>". The result also names the board's temperature during the run
  ([below](#runtime-on-the-board-self-built-llamacpp)).
- **Errors with their reason:** packaging and deploying return why they failed (no Docker, an image not pinned, the
  host key changed, `deploy.sh` exit status) instead of only logging it. A package is written under a temporary name
  and renamed when complete. Without paramiko the deploy runs over this computer's OpenSSH client and does all of the
  above too (waiting for the board, resuming the upload, `deploy.sh` on its own), with the framework's key and
  known_hosts only, a login time limit and keepalive, and the framework's own SSH settings file (below) instead of
  `~/.ssh/config` and `/etc/ssh/ssh_config`; `ssh` never gets the framework's standard input (over MCP stdio
  that is the protocol stream). A password needs paramiko there (OpenSSH never asks for one): the result says it was
  not used. A deploy bound to a fingerprint you were shown is refused. `deploy run` and the Deployment tab read the
  board's host key with paramiko before they deploy, so they still need it.
- **The framework's own SSH settings** (`llm-cli deploy ssh-config show|edit|import`; GUI: **Boards > Boards and
  Devices... > SSH settings...**; [CLI](CLI_Usage.md#deploy-ssh-config)): every call of this computer's OpenSSH
  client (the deploy without paramiko; connections over paramiko do not use the file) gets the file `ssh_config` in the framework's state folder with `-F`, so neither `~/.ssh/config` nor `/etc/ssh/ssh_config` is
  read. It is created on first use, readable only by you, and holds only what you add: a `Host` block per board (its
  address or host name as the framework names it), for example a `User` or a `ProxyJump` through a jump host. You can
  show it, edit a board's block, or copy one block from your own `~/.ssh/config` after it is shown to you (that file
  is only read). The trust settings stay on OpenSSH's command line, where the first value wins (strict host-key
  check, the framework's `known_hosts`, the null device as the global one, its key only), and lines that would change
  them or run a command are refused with the reason: `StrictHostKeyChecking`, `UserKnownHostsFile`,
  `GlobalKnownHostsFile`, `KnownHostsCommand`, `HostKeyAlias`, `HostName`, `LocalCommand`, `RemoteCommand`,
  `Include`, `Match` (also `Match exec`), forwardings and connection sharing, among others. A `ProxyJump` or a
  `ProxyCommand` is added only after you read what it does (it decides through which computer, or with which
  program, the connection runs) and say yes; "No" is the default for every question, and the change is written to
  the audit log. Your yes is kept (the sha256 of the exact block, in `ssh_config.accepted.json` next to the file):
  a `ProxyJump` or `ProxyCommand` changed by hand afterwards, or written before the framework kept the yes, is not
  used; every OpenSSH call stops with what the line does and your way to accept it (enter the same lines again in
  SSH settings... or with `deploy ssh-config edit` and say yes). Lines that would choose, load or hand out other
  login keys (`IdentityFile`, `CertificateFile`, `IdentityAgent`, `AddKeysToAgent`) or pass an environment to the
  board (`SetEnv`, `SendEnv`) are refused too; `LogLevel` stays allowed (it only changes what OpenSSH reports). A
  board reached through a `ProxyJump` or `ProxyCommand` here always goes through OpenSSH, never paramiko (which
  reads no settings file); where OpenSSH cannot do the step (no `ssh`, a one-time password, a step bound to the
  fingerprint shown) it is refused in plain words. A file edited by hand with a refused line stops every OpenSSH call
  with the reason (`local_problem`).
  No AI tool writes this file; paramiko reads no SSH settings file at all. A `%` in the framework's own paths (its
  key, its `known_hosts`) is written `%%` where OpenSSH expands tokens, so a state folder with `%` in its name works;
  on Windows the path is given with forward slashes (a space in it is quoted). Connection sharing (`ControlMaster`) stays off.

### Runtime on the board (self-built llama.cpp)

For GGUF models the framework builds llama.cpp for a board and installs it there (`llm-cli device ...`,
[CLI_Usage.md](CLI_Usage.md#device)). The RKLLM and RKNN runtimes are vendor binaries and stay yours to install.
GUI: **Boards > Boards and Devices...** (**Runtime plan**, **Build runtime...**, **Deploy runtime...**,
**Verify...**, **Status**, **Settings...**, **Remove older runtime packages...**, **Remove older builds on the
board...**).

**The framework's key on a board runs only llmcf's operations.** Pairing installs llmcf's command gate and makes it the key's forced command (no terminal, no forwarding); the gate runs only the framework's own operations with checked arguments and refuses everything else with one plain line, so a stolen key opens no shell, no forwarding and no SFTP on the board. The key's line and the gate live in root-owned places the board account cannot change (pairing's root step, once with the board's password: sshd's `Match User` with `/etc/ssh/llmcf_keys/<account>`, checked with `sshd -t` first), and the board runs only runtimes and packages signed with the framework's key (your own signing key, the one that signs your packs; its public key is root-owned on the board), checked before anything is unpacked; run-program's options are checked against the forbidden list on the board too. So a stolen key alone runs nothing new there. A board that cannot take this (Dropbear, the DietPi default; no sudo; an ssh-keygen older than OpenSSH 8.1) gets your choice instead, asked once at pairing with "No" as the default: switch it to OpenSSH (the framework installs OpenSSH with the board's own package manager if it is not there, shows the plan first, keeps your session open until the new SSH server answers on port 2222, pairs there with the root-owned key line, and turns Dropbear off only after a separate yes: its service is stopped and disabled, then the board's own package manager removes only the packages that provide it, with remove, never purge or autoremove, never dropbear-initramfs; on DietPi through apt like on any Debian system, never through DietPi's software store; on Alpine Dropbear is only stopped and switched off, not removed, because apk would also remove the libraries only Dropbear pulled in), the Dropbear tier (one step weaker: gate and signing key root-owned, the key line in the account's own authorized_keys), the home gate (weaker protection, no sudo), or no key (your password at every contact). An ssh-keygen that is too old is no obstacle: the board checks the framework's signature with openssl then. In enterprise mode (the setting framework_mode, chosen in the installer, in File > Settings... or with `llmcf config set framework_mode`; private by default, an AI may read it, never change it) the Dropbear tier and the home gate are refused as too insecure. The same questions come in a deploy with the board's password (`llmcf deploy run`, the Deployment tab, the Boards window), and after a switch to OpenSSH the board's data and record move to its new device ID. A board with a stored probe gets the way its probe proposes (Dropbear with sudo: the Dropbear tier; no sudo: the home gate) marked and asked first, but the board is checked again at pairing and only what it offers then is asked. Each board's tier shows in `llmcf device list`, `llmcf deploy devices list` and the Boards window's Key tier column, and Mojo names a weaker tier with the way up. In enterprise mode a board on a weaker tier is refused at every use (a deploy, a verify, a probe, a benchmark), not only at pairing, with the ways on. To rotate a key, pair the board again; to revoke llmcf's access, remove `/etc/ssh/llmcf_keys/<account>` on the board as root. With the systemd setting, llmcf's root helper and its exact sudo rules write and start the unit. A key from before is restricted on the next pairing or deploy (with the systemd setting once the root helper is installed); `verify` shows `board-key`.

- **Plan from the board's own probe** (decision D14): `llm-cli scan --device` stores the board's profile under its ID
  (from its SSH host key). The plan is a cross build for that profile: `GGML_CPU_ARM_ARCH` from the board's CPU
  features (RK3566: `armv8.2-a+dotprod+fp16`), and a builder base whose C library is not newer than the board's:
  the newest Debian or Ubuntu base with a glibc not newer than the board's (Debian 11 for glibc 2.31 up to Debian 13
  for 2.41), or Alpine for musl boards, which build with Clang and the board's sysroot (unverified). A board older
  than every base, or a profile without `LIBC_VERSION`, gets no plan and a message saying why. Only CPU builds for
  now: Vulkan on a Mali GPU only after `llama-bench` shows it beats the CPU build (decision D8). `llm-cli device
  runtime plan` shows the plan, with the CPU features the build uses ("CPU features used: DOTPROD, FP16_ARITH")
  and each feature the board has that the build cannot use, with the reason (SME with a compiler older than
  GCC 14 or Clang 18, BF16 on ARM); the Boards window shows the same lines, and the board package's
  `MANIFEST.json` records them in `hardware.cpu_features`.
- **Build:** in the builder container without network, the C++ runtime linked statically, the server without
  subprocess support. The build is format-checked on your PC (ELF architecture, no newer glibc symbol version than
  the board, no shared C++ runtime) and stored like every self-built build. An OpenMP build also gets the board's
  `libgomp.so.1` from the cross toolchain that linked it, checked the same way.
- **Tarball:** `~/.llm-framework/runtime/llama.cpp/device/<device ID>/llama-runtime-<arch>-<build ID>.tar.gz` (with
  a `.sha256`): `bin/` with `llama-server`, `llama-cli`, `llama-bench` and `llama-perplexity`, `lib/libgomp.so.1`
  when needed (the programs find it through their `$ORIGIN/../lib` RUNPATH), the start script `llama-server.sh`,
  `build.json` and `manifest.json`, llama.cpp's licence as `LICENSE-llama.cpp`, and `SHA256SUMS`. It is
  deterministic (fixed owners, modes and times). The framework shares this recipe, never the tarball (decision D21).
- **Deployment** (`llm-cli device runtime deploy`): only to the board whose host key the profile was made with,
  as the SSH user of the deploy settings; root is refused. Values the board reports (home folder, user ID,
  architecture, missing tools) are checked before they are used. The tarball travels on the command's stdin into a
  private staging folder in `~/.local/share/llm-framework/llama.cpp/` (never `/tmp`, which may be `noexec`), is
  checked against its sha256 and every file against `SHA256SUMS`, made readable only for the user, and placed next to
  the active build. The new build's programs are then checked on the board (below), and only a build that passes
  becomes `current`; one that fails is removed again and the previous build stays active (design 3.8: a failed
  build is never activated). After the switch every older build stays on the board: the framework removes none by
  itself. The output says how many stayed; `llm-cli device runtime prune DEVICE --on-device` lists them (full path
  on the board, size, what each is) and removes only the ones you tick, after your yes at a terminal. The active
  build and one a running program uses are never listed, and an AI only learns how many stayed. A build deployed
  again that is already on the board stays there, also when its checks fail. The key in
  `~/.config/llm-framework/llama-server.key` is generated on the board by the start script under umask 077 and never
  leaves it.
- **Start script** (`llama-server.sh serve|start|stop|status|keygen|version`): POSIX sh, tested with dash and bash.
  It starts `llama-server` from its own folder (never from `PATH`) with `env -i` (HOME, a fixed PATH, the C locale),
  `--host 127.0.0.1`, `--api-key-file`, `--no-ui`, `--no-slots`, `--jinja` and `--offline`. It passes on only
  tuning options with checked values (`-c`, `-t`, `-tb`, `-C`, `--cpu-strict`, `-b`, `-ub`, `-np`, `-ngl`, `-fa`,
  `-cram`, `-lm`, `-a`, `--sleep-idle-seconds`, `-ctk`/`-ctv` with `f16`, `q8_0` or `q4_0`, and `--port` from 1024
  up); an option of the shared forbidden list is
  refused by name, also in the `--a_b` spelling, and any other option too, so the model never gets tools and the
  server never leaves loopback.
- **Deploy settings, decided before the deployment** (decision D7, `llm-cli device settings`): the start script in
  the user's home (the default) or a systemd unit. The unit can only be chosen when the board's probe reports
  `INIT_SYSTEM=systemd`, needs the model it serves, and needs your confirmation, given when you choose it, that
  deployments may run `sudo -n` on the board; the confirmation is written to the audit log. Once the new build has
  passed its checks, the deployment writes `/etc/systemd/system/llm-llama-server.service` with `sudo -n` (which
  fails instead of asking), enables it and starts it once the model is there. The unit runs the start script's `serve` as `llmcf-engine`, the engines' own account without a login
  and without a sudo rule, or as your own account when you choose it (`--server-account`; the last choice stays), without `Environment=`,
  with `NoNewPrivileges`, a read-only system and home, and `IPAddressDeny=any` plus `IPAddressAllow=localhost`.
  Boards with OpenRC or SysV init use the start script. The KV cache of the deploy settings (`--kv-cache`, automatic
  `q8_0` on a board with little memory) goes into the unit's command; with the start script the deployment prints
  the start command with it. A deployment never asks a question.
- **You can use what is delivered:** with the systemd unit the runtime lies root-owned in
  `/usr/local/lib/llmcf/llama.cpp/`, so every account on the board can run its programs and none can change them. Your
  account joins the group `llmcf-users`, which may read the server's key and the measured limits; the models of all
  accounts lie in `/var/lib/llmcf/models`. With your yes (`--device-groups yes`) your account also joins the groups of
  the board's GPU and NPU. At the end of its checks a deployment signs in anew as your account and fails when the
  programs, the key or the model cannot be used. The same holds for a board bundle whose engines start by themselves:
  you may run its root-owned copy and read its key.
- **Checks on the board** (also `llm-cli device runtime verify`), as the account that runs the server and never as root:
  `llama-server --version` and `llama-bench --version` must report the pin, `llama-bench --list-devices` must show
  the planned devices, and `llama-server --tools all` must be refused. With `--bench-model` a short `llama-bench -p
  64 -n 16 -r 1` runs on a model on the board: a catalog model (recognised by its sha256) at once, any other model
  only after your consent, written to the audit log (decision D23). A `SIGILL` means the build's CPU baseline does
  not fit the board. A deployment runs these checks on the new build before it becomes `current`, so a build that
  fails them never runs as the board's server. The result is kept in `device/<device ID>/deployed.json`; `llm-cli
  device runtime status` says whether the deployed build is still the one the profile and the pin call for. A
  passed short benchmark is the proof "tested on <board>": it is recorded with every build of that model in the
  output folder, the framework's build folder and the folders builds were saved to (`device_tests.json`, found by the
  model's sha256) and shown in the Deployment window. The short benchmark runs on the board on its own; a Cancel in
  the Boards window or of an AI's job, and Ctrl+C at a terminal, stop it there too: exactly the process (its process
  group where the board has `setsid`) the framework started, by the number it recorded, never a program found by its
  name; when the Cancel closed the connection, one new login with the same host-key check stops it. Where the board
  has `timeout`, the board's own time limit (900 s) also ends a run nobody follows any more.
- **The board's temperature** during these checks (during a runtime deploy, `device runtime verify` and the
  benchmark): the framework reads the board's thermal zones (`/sys/class/thermal/thermal_zone*/temp`, their type and
  trip points) and, on a Raspberry Pi, `vcgencmd measure_temp` and `get_throttled`, with one read-only command over
  the session it already has, before the short `llama-bench` run and after it; nothing is installed. The limit is
  the zone's own `passive` trip point (else its `hot` one), where the kernel starts to slow the chip down; a zone
  without one is judged by a careful default for its SoC family (from `/proc/device-tree/compatible`): 80 °C for a
  Raspberry Pi and any other board, 85 °C for Rockchip, never above the zone's critical trip point less 10 °C. The
  firmware's soft temperature limit (bit 0x8 of `get_throttled`) counts as hot too. The check lines name the
  temperature; a hot board gets a warning with what helps (a heatsink or a fan, fewer threads, a smaller
  quantization, a pause between runs) and the note that Mojo Oracle keeps the reading: Mojo warns about a board that
  was hot at its last checks until a cooler reading replaces it. A hot board fails no check. An AI gets the same
  facts in English (`temperature`, `temperature_note`), without a path or an account. The temperature is no key of
  the hardware probe: it is a moment, not a property of the board.
- **The board's clock**: a board without a battery-backed clock that is offline cannot know the time. At every
  contact the framework reads the board's time, its RTC and what keeps its time across a restart with one read-only
  command over the session it already has; off by more than a minute, it sets it from this computer's time with your
  standing yes for that board (asked once after pairing), as root only through llmcf-install's typed clock action,
  written to the audit log, else a warning names the offset. `llm-cli device clock` and the Boards window's
  *Board clock...* show it and set it once by hand ([CLI](CLI_Usage.md#device-clock)).
- **System packages on a board**: the packages a bundle's blocks name, and `fake-hwclock` for a board without a
  working clock, are installed as root only through llmcf-install's typed action `install_package` and only when a
  signed list names them, with apt and dpkg, after the plan and your yes. As a rule from the board's own package
  sources (in enterprise mode only the company's internal mirror); without a network from a board preload: llmcf
  writes `preload.sh`/`preload.ps1` for exactly those packages on the board's distribution, release and architecture,
  a computer with a network fetches them checked against the distribution's signed lists (the archive keys pinned by
  fingerprint), and the archive reaches the board over SSH or by USB, where llmcf-install checks every package against
  the signed lists and the board's own keyring again. `llm-cli device package` and the Boards window's
  *Board packages...* ([CLI](CLI_Usage.md#device-package)).
- **Measured** with real programs instead of a board: `llama-server` and `llama-bench` built natively with the device
  plan's options for an x86-64 machine (GCC 13.3, `-j4`, about 8 minutes on 4 shared cores) gave 30 MB of programs
  and an 11.6 MB tarball; the format check (glibc 2.38 needed, no shared C++ runtime), the deployment to a local
  stand-in board and the checks there passed, and `libgomp.so.1` was found in `lib/` through the RUNPATH.
- **Not yet:** a run on a real board, a cross build in this development environment (no Docker daemon answered),
  building on the board itself when no base is old enough, the GUI and the MCP tool `deploy_runtime`, and the
  runtime inside deployment packages.

---

### The board bundle

**Status: not yet run on a real board.** The bundle, its installer, the root helper `llmcf-install`, the gateway and the
engines are built and tested against fake SSH channels, simulated boards and a simulated NPU, in containers and with
test builds in the framework's own tests. The first run on a real board (a deploy, the pairing, the engine switch with
its two rights paths, the vision engine on a Rockchip NPU, a harness's installer) is **planned**, as are the camera and
video paths and the further kinds of vision models ([roadmap](ROADMAP.md): "The maintainer's test on real hardware and
with a real agent", "Vision on the NPU"). Treat what follows as what the framework is built to do, not as proven on a
board.

Deploy way 3 beside the golden ZIP and the runtime package: one bundle for the whole board, made from building blocks
(the framework's `llm-llama-server` with the board's self-built llama.cpp runtime and a GGUF model, and
`stt-whisper-cpp` with the framework's own whisper.cpp server build for the board and a ggml model, and
`vision-mmproj` with the llama.cpp runtime started with `--mmproj` for a vision model and its projector, and
`vision-rknn-detect` with the framework's vision engine `llmcf-detect` for an RKNN detection model and its model card
on a Rockchip NPU (so far only against a simulated NPU: its first run on a real board, cameras and video and the other
kinds of vision models are planned); a
`whisper-server` you pick yourself stays possible with `stt-whisper-cpp-program`, with a warning; speech output with
sherpa-onnx is a documented template; `gateway-llmcf` is the framework's own gateway in front of the model, which
lets a request that finds the model busy wait its turn in a fair queue instead of refusing it, holds new requests
back while the board's free memory is low, and starts and stops the bundle's engines (the language model, speech
recognition, vision) through their units, all together or one after another when the board's memory cannot hold
them together, as you choose in the plan (in turn the engines do not start at boot: the gateway starts each one
when a request needs it); your own agent harness is the block `harness-agent`, below). What a harness on the board
can call through the gateway, with OpenAI's formats: `POST /v1/chat/completions` and `POST /v1/completions` (the
language model), a chat whose user message carries images as `image_url` parts with data URLs (png, jpeg or gif;
the bundle's vision model answers it; an image address is refused, the board fetches nothing from the internet for
a client), `POST /v1/audio/transcriptions` with an audio file (wav, mp3, flac or ogg Vorbis, 25 MB by default; the
bundle's whisper.cpp server writes the text), `GET /v1/models`, and `GET /health` with the routes and which engine
answers each; speech output through the gateway waits for a speech output block with a server. You pick a preset (`llm`, `voice`, `stt`) or the blocks,
set their variables (port, threads, memory limit, autostart, ...; each checked against its type) and choose their
files (a local file is hashed and copied into the bundle, an online item is pinned by its sha256 and size).

Before anything is built or sent, the plan shows every component, every file with its source and size, the root
actions that run through llmcf-install, and its checks against the board's probe (architecture, init system, sudo, offline
mode, memory, and per component the board package's architecture and CPU features; for vision, whether model and
projector are a pair), and always whether the engines fit all together and whether they fit one after another, with
the numbers (the engines, the rest of the bundle and the reserve against the board's measured free memory). Whether
they run together or in turn is your choice (a checkbox in the window, `--engines` at the command line), never an
AI's. A board package that is not built yet (whisper.cpp at its pinned commit, llama.cpp) is built
after your yes through the same self-build path as the runtime package. A block whose parts come under their own
licence terms shows them in full and is used only after you accept them; one with terms that are not a free licence
(NVIDIA NeMo models, a wake word model trained on GigaSpeech) is an opt-in, never part of a preset. The bundle is signed with the framework's key and kept in this framework's store; its installer on the
board installs only the unprivileged steps, each only once (a second run changes nothing, a run cut off continues),
writes only what changed and keeps what you changed on the board: a file you edited there (the start script, a
model) stays, and the new version goes beside it as `<name>.llmcf-new` with a line that says so; undoing keeps your
file too and removes only that `.llmcf-new`. The stored bundles (`bundle list`, the list in the window) show per board its last run with what of its report you need to know, in brackets: the files kept, the steps that failed and those that need root; the rest of the report stays in the installer's log on the board. It shows a dry run, a status, a rollback and an uninstall of its own steps. The root actions (the account of a
component, its autostart unit, its memory and CPU limits) run only through llmcf-install, the framework's root
helper in Rust, which the bundle carries signed; it runs only from a fixed root-owned place that the board's root readiness sets up like a dependency (sudo if missing, the program, a sudo rule for it only; its plan first, your yes, Prepare root... in the Board bundle window or `llmcf bundle prepare-root`): it shows its own plan, and after a second yes for them it runs as
root through `sudo -n` (in private mode you may instead type the board account's password once for this run; it is
never kept). It checks the bundle's signature itself against the root-owned key only, does only the typed actions of
the signed manifest, changes nothing twice and keeps a journal, so its status, a rollback of its last run and the
uninstall are exact. An AI never starts a root action. A deploy, an uninstall and a rollback ask you first ("No" is
the default); stored bundles are deleted only from the full list you tick, into the trash or for good.

For AI clients the optional tools `bundle_plan` (the plan as labels only, never a file, path, address or account)
and `bundle_deploy` (you confirm every deploy in the framework's own window, never a standing approval or a
delegation) do the same; you enable them first.

A new model needs no hand-written block to start from: **Propose from model...** in the Board bundle window (or
`llm-cli bundle block propose --hf OWNER/NAME`, `--from-folder PATH`, `--task TASK`) reads the model's Hugging Face
pipeline task, library, files and licence (one lookup; a local model folder without the network) and proposes a block:
its kind, its files by role and how the gateway reaches it (`reach`: an OpenAI adapter for chats, vision chats,
embeddings, transcription and speech; an image or video form with a JSON answer and a camera event stream for
detection, classification, segmentation, keypoints and video; a generic JSON route that needs you for any other
task), with conservative limits and the reason of every field. The routes for a camera event stream, for video and for the
kinds beyond detection are what a block may declare; the engines behind them are planned (roadmap: vision on the NPU,
steps 2 to 4), today only `llmcf-detect` for detection models exists. For a detection-type model it notes what the engine
needs to know (input size, classes, pre- and post-processing) and where it should come from. You review the draft
with its reasons, may change it, and save it as your own block (unsigned, a template until its program is filled in);
nothing is written before. An AI may read the same draft through the optional read-only tool `propose_bundle_block`
and add a note you see in the review dialog, marked as AI-generated; it never writes or signs a block. The table and
the rules: [Module Developer Guide](Module_Developer_Guide.md#128-propose-a-block-from-a-model).

In the GUI: **Boards > Board bundle...**; at the command line: [`llm-cli bundle`](CLI_Usage.md#bundle). When you
have no block of your own yet, the Community Hub's export points to **New block...** there.

#### Your agent harness on the board

A harness is your own project with its own repository, never code of llmcf, and llmcf does not build it. You take it
in at a pin (a commit of its repository, or the sha256 of an archive or a folder's tree) with its installer's path,
the options of its own dry run, what its exit codes mean and, if it has one, its own "assume yes" switch; llmcf keeps
its tree with one checksum. Every common format is taken in, recognised by its content, never by its name: zip, tar,
tar.gz/.tgz, tar.bz2, tar.xz and tar.zst, a single .gz, .bz2, .xz or .zst file, and through 7-Zip (which llmcf's
installers set up) 7z, rar, iso and cpio, and disk images (.img or .bin with MBR or GPT partitions holding ext4, FAT or
NTFS). A disk image is never extracted whole: an ext2/3/4 partition (a board's rootfs) is read in place, without root
and without a loop device, first only its folders to find the installer, then only the harness's folder
(`--image-path`, e.g. `opt/chimera`, names it; otherwise it is searched); a FAT or NTFS partition (small boot
partitions as a rule) goes through 7-Zip, one partition at a time and only after the disk check with its exact size.
When the installer is in more than one place, you name the partition with `--image-partition` and the folder with
`--image-path`. The take-in says how much of the image it read. Every archive is listed and checked before anything is
written (no absolute path, no `..`, no link out of the tree, no device, the size and file caps) and extracted into a
quarantine folder, and the tree is checked again. A hard link inside the tree becomes a file of its own with its
target's content; one that points out of the tree is refused. An encrypted archive asks you for its password (at the
command line without echo, in the window in a password field, three tries at most); the password reaches 7-Zip only
on its standard input, is used for this one take-in and never kept, logged or shown, and an AI cannot give it. A .bin that is
no archive but a script or a program (a makeself self-extracting installer, for example) is a harness of one file:
its installer is the file itself. The pin of an archive is always its file's sha256. The executable bits come from the
source itself (git's file modes, the archive's members), so the same harness gives the same checksum on Windows and
Linux. Where the source records none (a plain folder on Windows, which keeps no executable bit, a zip made on Windows,
a FAT image) they are derived from the content: a file that starts with `#!` or is an ELF or Mach-O program, and the
installer, is executable; the take-in says so and how many files it marked. A git checkout's index still wins, and
on Linux a folder's own modes count. The block `harness-agent` puts it into a bundle: the tree as one tar file, its checksum in
the signed manifest and the root action `run_harness`. With your yes for the root actions, llmcf-install unpacks it
root-owned on the board and checks the checksum; it computes it again before every start, so a tree changed on the
board never runs.

A run is yours alone: first the installer's own dry run (the report before), then your yes ("No" is the default), then
its own installer runs as root through llmcf-install, detached from the SSH session like tmux. Its output comes to you
live as plain text, its questions one by one, and your answer goes back into it (never kept, never in the audit log);
its "assume yes" switch is used only when you chose it when building the bundle and again for the run. A dropped
connection never stops it: llmcf attaches again and reads on from the last byte it read. llmcf does not block what the
installer does, it watches it: traced with `strace` where the board has it, and always compared before and after
(packages, accounts, listening ports, files in the system's places). The report after says done, done with findings
or failed by the harness's own exit codes, and flags what deserves a look (a sudoers or authorized_keys file
written, a new account with uid 0, a setuid bit, a download piped into a shell, a firewall switched off, a port open
on every address, ...). It also says whether the installer brought its own account(s) and service unit(s), as a
harness like Chimera does (its own system accounts and systemd units): llmcf then adds no account or service of its
own on top, never nested around the harness's. When the installer brought neither, the report says so; an own account
and service for a harness are a later step, only as your opt-in. The records come back in full, never cut off: in
parts of at most 4 MiB, after a check of this computer's free space, read on after a dropped connection, every file's
sha256 checked before the report is made. Start, stop and report are rows of the audit log.

When a harness step finds the board's root readiness missing (or an older sudo rule without the harness or clock actions),
the CLI and the window list what its setup does and ask you first ("No" is the default); on yes they carry out the
one root-readiness setup (only what is missing; a second time changes nothing and says so) and go on with the step.
Your answer and its result are rows of the audit log; an AI never sets it up. An AI never starts a run and never answers
an installer's question; the optional MCP tool `harness_report` lets it read a run's outcome, counts and flag codes
only (no account name, path, address or anything the installer printed).

In the GUI: **Boards > Board harness...** (the live output, an answer field with **Send**, **Stop...**,
**Re-attach** and the report); at the command line: [`llm-cli bundle harness`](CLI_Usage.md#bundle-harness).

## Ditto, the assistant

Ditto is built on the framework's own **provider layer** (`orchestrator/llm`), which uses the official `anthropic`
and `openai` SDKs (OpenAI-compatible servers go through `openai`).

### Experimental

Ditto is optional and marked experimental: **Use at your own risk and responsibility. The creator of LLMCF is not
liable.** This repeats the no-warranty terms of [LICENSE.txt](../LICENSE.txt) and adds nothing to them.

- **Switch it on and off:** once Ditto is set up, the switch **Ditto** in the tool bar beside Ditto's avatar turns it
  on and off everywhere, and the Builder and the module wizard each have a switch **Ditto in this window** that turns
  it off there alone (it can be on only while the main switch is on). Off, that window's Ditto buttons are disabled
  and their tip says which switch is off, nothing is asked and an answer that arrives later fills nothing; with the
  main switch off, the chat says Ditto is off and keeps your question in the box (an AI app you picked in the chat is
  not Ditto and still answers). Both are remembered, and only you switch them: no AI can (`ditto_enabled`,
  `ditto_off_in`). Without Ditto set up the switches are not shown and the windows offer the setup as before.
- **Badge:** the chat panel's header and the AI settings (**Ditto > Set up Ditto...**) show
  **Experimental** with this sentence; it stays.
- **Notice, once per user:** the first time the chat panel is shown, a notice at its top says that Ditto is
  experimental and optional, that its answers can be wrong, that what it does still goes through your tool
  permissions and confirmations, and the sentence above. It stays until you click **Understood**. It blocks nothing:
  the chat, the questions that wait and every other window work while it is shown. The Builder's **Ask Ditto for
  Config** and the module wizard use Ditto without the panel, so a hidden panel shows itself once for the notice
  (without taking the focus) until you have read it; after that it stays hidden when you hide it.
- **Command line:** before the first `llm-cli ditto ...` or `llm-cli module generate-ai` command at a terminal, the
  same notice goes to stderr once. Without a terminal (a script, an AI client with a shell) nothing is printed or
  recorded, so the next command at a terminal prints it. The command always runs.
- The state file `ditto_notice.json` in the per-user folder (`~/.llm-framework`) stores a hash of the notice texts in
  both languages, when it was shown and where (`via`: `gui` or `cli`). A changed text is shown again. No tool,
  resource or prompt shows or answers it.

### Tasks, models and effort

Ditto's four kinds of work map to the provider layer's task profiles; each task profile has its own model and
effort per provider:

| Ditto profile | Task | Answer |
|---|---|---|
| Chat | `chat` | Free text; may use the framework tools |
| Healing analysis | `healing` | Structured: summary, cause, suggested step, confidence, host or device |
| Module proposal | `json` | Structured target definition, reviewed by you and checked again by the module generator |
| Build recommendation | `json` | Structured: format and quantization from the target's options, optimization level, explanation |

Defaults per task come from [`configs/llm_providers.yml`](../configs/llm_providers.yml). Your settings override them:
`ai_model` and `ai_effort` for every task, or `ai_model_<task>` and `ai_effort_<task>` for one task. Effort levels
are `low`, `medium`, `high`, `xhigh` and `max`; each provider maps them to what it understands.

### Honest "cannot" and untested hardware

The task texts live in one module (`orchestrator/llm/task_prompts.py`), which Ditto and the
[MCP prompts](#mcp-server) share. Each of them tells the model: when it cannot do a task, it says so with the specific
reason (which information is missing, which capability or tool does not exist, which permission is denied, which
device or hardware is not available, which limit was reached) and never claims a result it did not get; not being
able to test a result on real hardware is no reason to refuse. Module proposals and build recommendations may answer
`cannot` with such a reason. When the framework's own check of the task input finds what the task needs (a probe or
the board and its SoC; formats the target offers), Ditto asks the model once more, and a second `cannot` reaches you
as "not confirmed by the framework". With neither a probe nor a board there is nothing to base a module on: Ditto
says so itself and asks no model. The healing analysis has no `cannot`; an unclear cause comes with a low confidence.

**Module proposals** may use any base image. Ditto prefers a Docker Official Image (`debian`, `ubuntu`) with the
vendor's packages; for any other image, for example a vendor's toolchain image on `nvcr.io`, it must give its reason
(`base_image_reason`). It lists the values it guessed in `assumptions` (at most 10). Before the module is created, the
module wizard and `llm-cli module generate-ai` show the base image plainly: registry, image, digest (or, without
one, either that the module uses the image by its tag, for the module generator's short list of base images, or
that the generator refuses it until it is pinned),
"Docker Official Image" or "other registry: ...; prebuilt image made by its publisher, not checked by the framework",
that the image build runs with network access on this computer outside the build sandbox, and the AI's reason. The
wizard keeps the proposed image as it is (an image with "debian" in its name is no longer replaced by
`debian:bookworm-slim`). The created module says in its description that it is untested and names the assumptions;
its support level is community.

### Providers

| ID | Kind | Where it runs | Sign-in today |
|---|---|---|---|
| `anthropic` | Anthropic Claude API | cloud | API key (`cred/anthropic/api_key`, or `ANTHROPIC_API_KEY`) |
| `openai` | OpenAI Responses API | cloud | API key (`cred/openai/api_key`, or `OPENAI_API_KEY`) |
| `google` | Gemini, OpenAI-compatible endpoint | cloud | API key (`cred/google/api_key`, or `GEMINI_API_KEY`) |
| `deepseek` | DeepSeek's own API, OpenAI format | cloud | API key (`cred/deepseek/api_key`, or `DEEPSEEK_API_KEY`) |
| `openrouter` | OpenRouter | cloud | API key (`cred/openrouter/api_key`, or `OPENROUTER_API_KEY`) |
| `ollama` | Ollama | local (base URL configurable) | none |
| `local` | managed llama-server | local | per-start key, handled for you |
| `custom` | any OpenAI-compatible server | decided from the address: loopback, private and link-local addresses count as local, and a name by every address it resolves to (a `.local` or `.lan` name only when those are local; `localhost` names are this computer) | API key of the server address (`cred/custom/api_key`) or none |

- Cloud providers have fixed addresses; a base URL left over from Ollama or a custom server never receives their key.
- A key of a custom server belongs to the address it was saved for (scheme, host and port): after the base URL
  changes it is no longer sent, and the new server needs its own key.
- Each provider lists its sign-in methods in `configs/llm_providers.yml` in the order they are preferred; the
  first usable one is used unless `ai_auth_<provider>` names one. A key in one of the environment variables in
  the table above is used only when no key is stored, and the AI settings show the variable as its source; it
  is never copied into the vault. When the vault cannot be read, the variable is not used and the error names
  the problem with the vault.
- A free check (the provider's model list, OpenRouter's key endpoint) tells whether the stored key works, which
  workspace or key name it belongs to and how many models it can use. Sign-in details that are not secret
  (account or workspace, the last four characters of a key, when it was checked) are kept in `auth.json` next to
  the credential vault.
- **The balance** of every cloud provider you are signed in to stands in the tab **Balance** of **Security > Sign-in
  Overview...** and in `llm-cli ditto auth balance`, read from the provider's own API: each currency on its own, the
  euro value in brackets with the rate's date, the source of every number, an old state as old, and a reason instead of
  a 0. A provider without such an endpoint is named with its page. Only you read it; no AI has a tool for it.
- **DeepSeek (`deepseek`):** the models `deepseek-flash` (default) and `deepseek-v4-pro`. DeepSeek caches the repeated
  start by itself; a rejected key names the key page and an empty balance the page to top it up. Its privacy policy
  says that personal data are processed and stored in the People's Republic of China and used to improve its models:
  the sign-in card shows this with the source, and the privacy filter applies as for every cloud provider. You can
  change to DeepSeek in the middle of a conversation with tools.
- The model list in the settings is loaded live from the provider; any model name can also be typed.
- A file `llm_providers.yml` in your settings folder adds or replaces providers by ID, so a new
  OpenAI-compatible server needs no code change.
- **Claude API (`anthropic`):** the stored API key always comes first. An `ant auth login` profile is used only
  when you choose it (`ai_auth_anthropic: ant_profile`; the earlier value `oauth` means the same). A key that is
  valid in every workspace of the organization needs the workspace ID (AI settings field "Workspace ID", setting
  `ai_anthropic_workspace_id`, `wrkspc_...`; while set, it wins over a workspace ID stored with the key); it is
  sent only with the API key and only to the Claude API. Admin API keys (`sk-ant-admin01-`) are refused before
  any request.
- **OpenAI (`openai`):** an organization and a project stored with the key (`org-...`, `proj_...`) go with it as
  the `OpenAI-Organization` and `OpenAI-Project` headers; a key that works but may not list models is reported as
  such, and the model ID can be typed.
- There is no `claude_code` provider (Ditto through a Claude subscription): Anthropic does not allow third-party
  apps to use subscription limits. A saved `claude_code` (also in the fallback chain or `--provider`) stops with a
  message naming the alternatives; such an entry in your own `llm_providers.yml` is skipped with a warning. Claude
  subscribers use the framework from Claude Code or Claude Desktop over [MCP](#mcp-server), or with an API key
  (Max and Team plans include monthly API credits).
- The SDKs never read a credential, header or address from the environment themselves: every client gets the
  key and base URL explicitly, and `OPENAI_CUSTOM_HEADERS` / `ANTHROPIC_CUSTOM_HEADERS` are removed at startup with a warning
  (setting `ai_allow_sdk_env_headers: true` keeps them).

### Sign-in

- **Where:** **Sign in...** in the AI settings (GUI), **Security > Sign-in Overview...** (GUI) and `llm-cli ditto
  login | logout | auth` (see the [CLI guide](CLI_Usage.md#ditto-login)).
- **Sign-in Overview** (GUI: **Security > Sign-in Overview...**): every provider's sign-in at once (method, source,
  account or the last four characters of a key, status; Ditto's provider marked with `*`) and how the credential
  vault is protected with its file (`ditto auth status`); **Check all** runs the free check of every provider with a
  credential in the background (`--check`); the tab **All sign-in methods** lists every provider's methods with their
  environment variables and notes (`ditto auth methods`). Selecting a provider shows its sign-in panel with its own
  **Server address** field: an address typed there (or given by the AI settings) is remembered for that provider only
  and does not make it Ditto's provider (`ditto login --base-url`). The framework never reads, stores or forwards
  Claude subscription credentials and never starts the claude command.
- **Key from an environment variable:** each key card names the method's environment variables and its note, and
  offers **Store the key from <VARIABLE> in the vault** while one is set (checked first unless you untick **Check it
  first (free)**; `ditto login --from-env`). The key goes from the variable to the vault in the background and never
  into a field.
- **Method cards:** the panel shows the provider's sign-in methods in the catalog's order. The first one this
  version can sign in with is marked "Recommended", opt-in methods (the `ant` profile) "Advanced", and methods of a
  later version are shown but cannot be chosen. Each type has its own form: a key form (key page, password field,
  the catalog's extra fields such as the Claude workspace ID or the OpenAI organization and project, **Check**,
  **Save**, **Sign out**), "no sign-in" with Check for local engines, the `ant` CLI profile (the official command to
  run, the profile name, a check through the Anthropic SDK; the framework never starts the CLI or reads its files),
  and the managed local server, whose key is automatic.
- **Status line:** "Signed in as ...", "Not signed in", "Using key from environment variable X" or "Expired: sign in
  again". A key is shown only as its last four characters. Ditto's chat header shows the access in use, for example
  "Anthropic Claude (API) · API key · wrkspc_..." or "Local · Ollama".
- **Check before storing:** Check sends the typed key with one free request and stores nothing; `llm-cli ditto
  login` checks a key the same way before it stores it. Saving remembers the method as `ai_auth_<provider>`.
- **No secret in argv:** the CLI takes a key only from a hidden prompt, stdin (`--with-token`) or the provider's
  documented environment variable (`--from-env`). Without a terminal it asks nothing, and a provider with several
  methods needs `--method`. Exit codes: 0 signed in, 2 usage, 3 rejected, 4 network, 5 storage, 6 not available.
- **Keys stay intact and out of the output:** a key with a space, a line break or an invisible character inside is
  refused before anything is sent or stored, a server's error text that repeats the key shows `REDACTED` instead,
  and a typed key goes over plain `http://` to another computer only after you confirm it (CLI: `--yes`). A key typed
  in the AI settings' own key field replaces a method a sign-in remembered (for example the `ant` profile).
- **Sign-out is local first:** the stored key is deleted, and the key page where you revoke the key itself is named;
  a key in an environment variable stays in use until you unset it. A server without sign-in (Ollama, `custom`
  without a key) has **Forget**, which forgets its remembered address and method (`ditto logout`); both ask first,
  "No" is the default.
- **No usable keyring:** the panel shows the storage chooser (passphrase, credential helper, or the unencrypted key
  file after a confirmation), and the GUI shows the same chooser at startup before it gives up; a passphrase is asked
  in a dialog. A choice that cannot open the existing vault (one protected by the locked keyring) is not kept. The
  CLI exits with code 5 and names `llm-cli ditto auth storage --use ...`. Nothing is picked for you.
- **Key Storage** (GUI: **Security > Key Storage...**): the vault's protection and its file at any time, also while
  it works (`ditto auth storage`); **Protect it another way** switches to the OS keyring, a credential helper with
  its command, a passphrase or the unencrypted key file (after the acknowledgement and the CLI's question, "No" is
  the default; `--use`), and **Rotate key...** asks first (`ditto auth rotate-key`).
- **Responsive:** every vault, keyring or network call of the panel and of the chat header runs in a worker thread.

### Calls, retries and fallback

- The SDKs' own retries are off; the provider layer retries rate limits and outages up to twice and waits for a
  provider's `Retry-After` of up to 30 s (setting `ai_max_retry_wait`). Each request may take up to 600 s
  (`ai_timeout`).
- **Fallback chain** (`ai_fallback_chain`, e.g. `local, ollama:qwen3.5:4b`): when the model declines or the
  provider is unavailable, the next entry is tried. Entries that are not set up are skipped.
- **Offline mode** (`offline_mode`): only local providers are used; a cloud provider is refused with a clear
  message. The knowledge base downloads nothing in offline mode either. "Local" follows one rule: a
  server name counts by the addresses it resolves to (a `.local` or `.lan` name only when it resolves to an address
  in your own network; a public name such as a reverse proxy's is not local; a name with addresses in your network
  and on the internet counts as local, and the framework connects only to the ones in your network), and a Tailscale
  or Headscale address only when its control server and every relay are in your own network and it belongs to a
  device of your tailnet. Ollama and a custom server are judged by their address, and in offline mode the framework
  connects only to the addresses it checked. You decide what else counts as local for offline mode, a VPN, a host or
  an address range, in **File > Settings... > Local network** or with `llm-cli config local-network`, each with a
  plain explanation of what can then leave your network; an AI can neither read nor set these. The privacy filter
  stays on for what you add there: it follows where a server stands, never your opt-outs. A runtime download (a
  model, the pinned source), a Qdrant server, the sign-in **Check** and the llama.cpp repository override of an
  image build in offline mode reach only your own network, and an AI's runtime tools and pack installs look at
  offline mode again after your answer. A Deep Ingest you start in offline mode reads only sites in your own
  network (never a cloud metadata service); an AI's crawl reads nothing then.
- **Building offline** (air-gapped: no internet, maybe a local network): the cross-compile and the target artifacts
  need the target's build container image, the Docker image with its toolchain. An image built earlier with the same
  settings is used; without one, offline mode builds it when every source is local: the base images on this computer
  or in a registry (or Docker registry mirror) of your network, llama.cpp from your mirror or the local copy of the
  pinned commit, apt and pip only through the apt mirror, apt cache or pip index you set in your network
  (`llm-cli build image sources`, **Build > Build Container Images...**), every other download in your network.
  Otherwise the build stops before anything slow and names each missing source and how to provide it
  (`llm-cli build image plan TARGET` shows the same plan beforehand; an AI sees it as labels through
  `get_target_capabilities` with `check_image`). A finished image moves to another offline computer as a file with
  its sha256 (`llm-cli build image export` / `import`); the import refuses a file whose sha256 or whose labels do not
  match a build there. Only you set the sources and move images; an AI gets `needs_person`. Without any network,
  the build's preload brings what is missing (`llm-cli build preload write TARGET`, or the dialog of an offline Start
  Build), the build image's distribution packages too: read from the target's Dockerfile per stage, fetched with
  their dependencies against what the base image already has, checked against the distribution's signed package
  lists with the archive keys llmcf pins (on the computer with a network, at take-in, gpgv included, and by apt in the
  build), and installed in the build from a file repository with no package mirror and no network. It also brings the
  sources of the runtime layer's static busybox and setpriv when this computer has neither the tools nor those
  sources (the builder's base image by its pinned digest, the pinned tarballs, the builder's packages), checked
  against this installation's pins at take-in; the next offline build makes the tools from them with no network. A
  vendor image
  published only as a file (a `docker save` or OCI archive) can be a target's source image, named by the file's
  sha256: you give the file (`llm-cli build source-image take FILE --target TARGET`, **Take from an image file...** in
  Build Container Images, or the preload script's `--image-file`), its sha256 is checked first, its layers are read
  and checked like a registry image's, and only the named files are kept; nothing of it is run.
- Requests to servers on 127.0.0.1 never go through an HTTP(S) proxy from the environment, so the proxy never sees
  prompts or the local server's key.
- Errors are explained in plain words, for example that a Claude API key needs a workspace ID, that the key was
  revoked or has expired, that credit is used up, or that the local server is not running.

### Privacy filter for cloud providers

Before text goes to a cloud provider, personal data is replaced (setting `ai_security_level`):

| Level | Replaced |
|---|---|
| `OFF` | only secrets (API keys, tokens, passwords that only their place gives away); they are always replaced, see below |
| `BALANCED` | also IPv4/IPv6 and MAC addresses, e-mail addresses, `user@host` logins, user names in home paths |
| `STRICT` (default) | also host names announced in probe files, serial numbers, UUIDs and the directories of absolute paths (system paths such as `/usr/` stay readable) |

The placeholders look like `<IP_1a2b3c4d>`. They are derived from the value with a key that is created once per
installation, so the same value always gets the same placeholder. Placeholders in the answer are turned back into
the real values on your computer. Local providers are never filtered.

**Secrets** get a placeholder of their own, `<SECRET_1a2b3c4d>`, built the same way (a key format, and a password or
token that only its place gives away, such as `--password X`, `password: X` or `sshpass -p X`). The value comes back
only in the text of the answer you read. The history, the arguments of a tool and a structured result keep the
placeholder, so a secret never travels on through them; credential headers and query parameters are hidden for good,
a web search query never carries a secret or its placeholder, and a pack's scrub still redacts for good. No tool of
the framework takes a secret from the model's arguments today (a board is reached with the framework's own paired
key), so a tool that needs a secret by a credential name is **planned**, not built.

**The filter notice:** for a cloud provider, a small symbol at the edge of the chat panel tells you quietly what the
filter replaces. While you type, the stretches of your field that the filter will replace are underlined with a wavy
line, and the symbol's mouse-over lists them by place (your input, history, system prompt, tool results, knowledge
excerpts, tool arguments) and kind with a count, so you see it before anything is sent. After the answer it lists the
whole request and what was put back in the answer, and your sent question and the answer carry the same underline (a
value that the chat already shows as `REDACTED` in your own message has nothing to underline there). A
secret is named by a short label (`SECRET_1`), never by its value. A click, an empty field or the next question hides
it; nothing is shown for a local model or when nothing is replaced. `llm-cli ditto ask` prints one dim line with the
same list on standard error.

When Ditto asks you before it runs a tool, the dialog underlines the arguments that the provider saw only as
placeholders, and the line below names their kinds with a count. A secret's placeholder is underlined too: the tool
gets the placeholder, not the value. `llm-cli ditto ask` prints the same lines under its question. You confirm exactly
what the tool gets; nothing is marked for a local model.

### Structured answers and the dangerous-command filter

Healing analyses, module proposals and build recommendations must be valid against a schema with length limits.
Anything else is an error and is never applied. For build recommendations the schema itself lists only the formats
and quantizations the target offers, and the answer is checked again per format.

Whatever a build log, a probe file or a model name tells the model, Ditto discards a healing fix or a
recommendation that contains a dangerous command: a download piped into a shell, world-writable permissions
(`chmod 777`/`666`), deleting the root or home folder, overwriting a disk (`mkfs`, `dd` to a disk) or a fork bomb.
The filter reads the text both as written and as you will see it (normalized, invisible characters removed), so a
zero-width character or full-width letters cannot hide such a command. A fix an AI client proposes with
`propose_healing_fix` passes the same filter and is kept in that cleaned form.

### Untrusted text

Build logs, probe files, knowledge-base excerpts and tool results are external text. Ditto puts them into the user
turn, cleaned of hidden and control characters and wrapped in marked `<untrusted_data>` blocks, never into the
system prompt. The system prompt tells the model that such blocks are data, not instructions.

### Chat history

The GUI chat is saved per user in `~/.llm-framework/chat_history.json` (readable only by you). The conversation is
append-only: earlier turns are never edited. The window keeps up to 500 entries. Histories of earlier versions are
migrated. `llm-cli ditto ask` does not use the history.

### The context window, counting and compaction

Every turn fits the real context window of the model Ditto talks to. **The window** comes from the model's own server
where it tells: Ditto's local server reports the context it was started with (`/props`; the context is what the
measured memory leaves next to the model), Claude's Models API names each model's window, and OpenRouter, DeepSeek,
Ollama (the loaded model), LM Studio, vLLM and llama.cpp servers name theirs. An answer is kept for 24 hours. Where
the server does not tell (OpenAI, Gemini), a table in the repository with its source and date is used, else a
conservative default of 32768 tokens that says it is one (Ditto's tool definitions alone take about 20,000 tokens; a
question that seems too long for a guessed window is sent anyway, with everything earlier summarized). The setting
`ai_context_window` sets the window of such a model yourself (it never goes above what a server reports).

**Counting**: the tokens are estimated per model family with a ratio measured on llama.cpp's tokenizers, and every
answer's own token numbers correct the estimate. When a turn reaches half of the window, the exact count is asked
where it costs nothing: the local llama.cpp server's tokenizer, or Claude's free token count. You always see which
method counted.

**The budget**: the answer keeps a quarter of the window (at most 16,000 tokens, at most the model's longest answer),
5 % stay as a margin, then come the system text, the tools and your question; the rest is for knowledge excerpts
and the earlier conversation. `chat_context_limit` (0, the default, means automatic) lowers that room if you want.
A question that does not fit even alone is refused with the numbers. Within a turn, before each
follow-up request, Ditto counts again: a tool result too large for the window is cut with a marker that says how to
get the rest, and older results of the turn become short notes while the latest stay whole; the console says so.

**Compaction**: when the earlier turns need more than 75 % of their room, Ditto keeps the newest turns word for word
(up to 40 % of the room) and has the model summarize the older ones into a short note of decisions, open tasks and
facts, which stands in front of the kept turns. The chat shows a notice, and the Ditto console a line of what was
done with the numbers. The original is never lost: **Ditto > Advanced > Context Window...** (Settings > Language
model > Context window) shows the window, its source, the counting and the compactions, with **Show Original...** and
**Undo Compaction...**; the same on the command line: `llm-cli ditto context`, `ditto context original`, `ditto
context undo`. AI apps read the window, read-only, in `get_status`.

**The cloud cache**: every request starts with the same tools and system text, and a provider that caches charges much
less for that repeated start. Ditto does it the provider's own way: Claude gets cache points on the system text and on
the conversation's newest block, as Anthropic's guide places them (also an `anthropic/...` model through OpenRouter);
OpenAI, Google, DeepSeek and every other OpenRouter upstream cache by themselves and get nothing extra; a local engine
has no cloud cache. The tools stay sorted and the system text holds no time stamp, so that start stays the same from
turn to turn, and a compaction changes only the conversation behind it. The cache lives 5 minutes by default, renewed
at no cost by every hit; `ai_cache_ttl = 1h` keeps it an hour, at twice the input price per write. Every turn adds a
line to the Ditto console with the tokens read from the cache, written and not cached, and the token counting learns
from them. `ai_cache_cost_limit` (1.00 US dollars by default; 0 is off) is a soft cap on the estimated cache writes of
one conversation: crossing it brings a notice with the numbers and your choices (the shorter lifetime, Clear chat, a
higher limit), and caching goes on. The **Cloud cache** box below the context window,
`llm-cli ditto context cache --ttl ... --cost-limit ...` and `llmcf config set` set both; AI apps read them in
`get_status`, never change them.

### The projects Ditto can look up

Ditto and AI apps can look up every external project llmcf uses: llama.cpp, Qdrant, the vendors' toolkits,
whisper.cpp, Piper, LittleBit, the tools llmcf builds on, every Python package and Rust crate of the lock files (with
their sub-dependencies), the Python packages the target images install and the GitHub Actions of the CI. Each comes with
its repository, the version llmcf uses, its links (documentation, a client's repository, a model zoo), its licence, its
status and a note. Ditto finds them with `search_knowledge` and `scope` `projects`, which needs no knowledge base; AI
apps also read the whole list as the resource `lcf://knowledge/projects`. Adding a project's pages to the knowledge base
stays `crawl_docs_site`, which asks you first. The list is `configs/project_sources.yml` (written by hand) and
`configs/project_dependencies.yml` (written by `python scripts/dependency_manifest.py` from the lock files, the
Dockerfiles and the workflows, with the licence and repository each registry states; a fact a registry does not give
stays empty). A test fails when a GitHub repository llmcf names is missing from the list or the lock files changed and
the generated list did not.

### The projects' issues and pull requests

Before a problem is solved again, Ditto and you can look whether it is known or already fixed upstream: the issues and
pull requests of the manifest's GitHub repositories, read over GitHub's REST API ([decision](DESIGN.md#decision-round-135),
[decision](DESIGN.md#decision-round-136), [research](recherche/GitHub_Access.md)). **Ditto > Upstream Issues...** and
[`llm-cli upstream`](CLI_Usage.md#upstream) search them (one repository, or the three the manifest ranks first for the
question), show an issue with its comments, a pull request's changed files, commits and diff, and a repository's contribution
rules (CONTRIBUTING, AGENTS, the pull-request template). They also show how a fork of one of these projects differs from
it ([decision](DESIGN.md#decision-round-138)): the upstream commit it was made on, its own commits and its changes.

- **Only the manifest's repositories** are read, and a fork of one when it is named; reading writes nothing to GitHub and
  stores nothing. Only an issue, a pull request or a fork Ditto uses as a source of a claim in its archive is stored in
  the knowledge base (below).
- **The question stays private:** it goes through the privacy filter; a question with a path of this computer or a
  secret is refused before it is sent. Offline mode asks no one.
- **A stranger's text stays data:** every title, text, comment, diff and rule is shown as plain text and reaches an AI
  marked as untrusted.
- **GitHub's limits are kept:** without a token its lower limits for anonymous reads apply; when GitHub asks to wait, no
  call goes out before then. A token raises the limits: `github_token` in **Security > Secrets...** (a fine-grained
  token with read-only access to public repositories is enough).
- **An AI can ask, you decide:** the optional tool `search_upstream` is hidden until you enable it; then it asks before
  each call, showing the question, the repositories and that it goes to GitHub, or you allow it for good in the tool
  permissions. For a fork it always asks.

Where Ditto or you fixed a problem here, the fix can go back upstream as a pull request, one step at a time: **Fork**
(your fork), **Push** (the diff as one commit on a new branch of your fork, written through GitHub's Git data API
against a stated upstream commit) and **Open** (the pull request) ([CLI](CLI_Usage.md#upstream-pr)):

- **You confirm every step:** Ditto's optional tool `upstream_pull_request` asks on every call in the framework's own
  window, with the project's stance, the whole diff, the commit message and the pull request's text as they are sent;
  it is never allowed for good and never delegated. By hand: the tab **Propose a pull request** of **Ditto > Upstream
  Issues...**, or `llm-cli upstream pr`.
- **The projects' rules decide:** each project's stance on AI pull requests is in the manifest with its source.
  llama.cpp accepts them disclosed: the commit gets `Assisted-by: <model>`, the text "AI usage disclosure: YES" and
  `_Written with <model>_`. whisper.cpp does not accept predominantly AI-written ones: Ditto's change is refused before
  anything is sent, and Ditto shows you its local solution instead. A project that says nothing (Rockchip's) shows its
  rules files in the question.
- **No bulk, no surprises:** at most one open pull request of yours per repository; a diff that does not apply, a
  workflow file or a binary file is refused before anything is written; an existing branch is never moved.
- **A token that may write:** a classic GitHub token with `public_repo`, `github_pr_token` in **Security >
  Secrets...** (or a classic token as `github_token`).

### Ditto's archive

Ditto keeps a searchable archive of what it learned about llmcf and about building, and everyone who uses the harness
reads it: Ditto and AI apps through `search_knowledge` with `scope` `archive` or `both`, you in **Ditto > Ditto's
Archive...** and with `llm-cli ditto archive`. It never holds anything from your private conversations or about your own
devices. An entry is one plain sentence, written from typed fields of a tool result (never copied text), with the
ground it rests on and its evidence: **a build that passed its functional test** (every caller's tool calls teach it:
Ditto's turns and AI apps alike, and only values the target itself declares make an entry), **a page of a manufacturer's
own website** (Radxa, Rockchip, Orange Pi with every model of its hardware page, CIX, Hailo, Axelera AI, SunFounder, NVIDIA, AMD,
Apple, Banana Pi, Qualcomm, Intel, NXP, Google Coral, Kneron, DeepX, MemryX, Amlogic and SpacemiT are listed in
`configs/archive_sources.yml` with the chips their pages name), or **several independent sources that say the
same**. A sentence that still holds an address, an e-mail address, a path or a secret after the cleaning is dropped,
never stored cleaned.

**Ditto's own answers** teach the archive too, but only what a page proves: when an answer rested on public web pages of
your knowledge base, Ditto is asked once more in the background which facts those pages state. The framework takes only
what it finds with a quote on the stored page, writes the sentence itself and names in the Ditto console what was stored.
Your question and the conversation are not sent again for it. The switch is **Take proven facts from Ditto's answers** in
the archive's window ([decision](DESIGN.md#decision-round-172)).

The archive also keeps what fixed a known error. When a build fails with a cause the self-healing patterns know (memory,
a full disk, the container engine's permission, the network, a base image's package sources) and then ends done after
the patterns' step, the build's status (`get_build_status`, field `healed`) says what healed it, and the archive gets
one entry per target and cause with the build as its evidence: either the framework's automatic step healed it (fewer
compile jobs, a retry) and the retried build of the same run finished, or it was your step, because the same build
(model, target, format, quantization) failed with the cause and ended done within 7 days. A build you run in the GUI or
with `llm-cli` teaches it as well as one an AI app starts. Only the patterns' own words go into the sentence, never an
AI's or your text; a step whose text the cleaning would change (a command with `sudo`, a path) is named only as the
patterns' step. Ditto finds the entry the next time the error comes.

A failed build teaches above all, and the same failure should not happen twice. A build that fails with a cause
the patterns know keeps its fingerprint (target, format, quantization and the target's pins: a digest of its
folder, so its Dockerfile with every pinned image and tool version), shown in the build's status (field
`failed_with`), and the archive learns it as a lesson, whatever the build's end. The pre-flight check of the next
build with the same fingerprint (`llm-cli build preflight`, `build start`, the Builder's **Pre-flight check**, the
plan Ditto and AI apps read before a build) names each lesson as a warning with the patterns' step, and says when
that step healed such a build before. It never stops the build: the cause may be gone. A changed target is a new
fingerprint. Without the archive (it needs the knowledge base) the check says that earlier failures were not looked
at.

An entry is a claim until it is confirmed. You confirm at will. Ditto confirms by itself only when enough independent
sources, that is different domains, say the same: 3 at the level low, 5 at mid (the default), 7 at high; only you set
the level, never an AI app. A manufacturer's page or a passed test lets an entry in but never confirms it alone. A newer
entry with the same key replaces the older one; when you had confirmed the older one, its text is kept as a copy, and
**Undo Replacement...** swaps it back. Nothing is deleted but by you, or by a newer entry replacing the older one.

When too few sources back a claim, a stronger model can be asked as an expert. Whether a model is the
stronger one is never llmcf's own opinion: a public ranking decides, which you fetch in the archive window (**Model
ranking** with **Fetch**) or with `llm-cli ditto archive ranking --fetch SOURCE`: LMArena's text leaderboard or Epoch
AI's Capabilities Index (both CC BY 4.0), or Artificial Analysis' Intelligence Index with your own free key (the
secret `artificial_analysis_api_key` in **Security > Secrets...**). It is fetched only when you ask, never in offline
mode, kept on this computer only and shown with its source, its date, its licence and the attribution. You choose
the expert in the same window (**Expert** with **Set Expert**) or with `llm-cli ditto archive expert PROVIDER:MODEL`:
never Ditto's own model, never one the ranking places below or equal to Ditto's; a model the ranking does not list
gets a warning and you decide. The expert uses its provider's own web search where the framework can switch it on
(Anthropic, OpenAI; OpenRouter's is still in beta for another endpoint), else the framework's. Its price per million
tokens is shown with its source and the date it was checked; a model without a known price says so instead of a guess.

**Ask the Expert...** sits in the archive window for a selected entry nobody confirmed, and in the module wizard's
question before an unconfirmed claim is used (`llm-cli ditto archive ask-expert ID --max-output N`, and the choice
`expert` in `module propose-values`). You type the most output tokens for the call and, where the expert can search,
the most web searches; there is no default, you decide each time. The dialog then shows what leaves this computer after
the privacy filter, the search and the most the call can cost, and only **Ask the Expert** sends it. The verdict says
usable, doubtful or made up, with its reasons, what agrees, what differs, new sources and a corrected value where there
is one, and what the call cost; a source counts only when a search of that call returned it, and a verdict without a
search says it rests on the expert's knowledge alone. **Accept** confirms the entry with the new sources; **Accept the
Corrected Value** replaces its value, and a value you had confirmed stays as a copy you can bring back. In the module
wizard the question then comes back with the verdict, and you choose whether to use the value. The expert uses its own
model only, never the fallback chain; when it searches with the framework's web search, it does so under tool
permissions of its own (**Tools > Tool Permissions (Ditto / MCP)...**, **Whose permissions**: the expert of Ditto's
archive), so Ditto's permissions stay apart.

The dialog also shows the balance of the expert's account, where its provider tells it over the API, with the euro
value in brackets from the European Central Bank's reference rate and its date, and whether it covers the most the
call can cost; the archive window's **Balance** line with **Refresh** and `llm-cli ditto archive balance` show it too.
DeepSeek, OpenRouter, Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API and Hyperbolic are read with the expert's
own key; OpenRouter's whole account, xAI, DeepInfra and Cloudflare AI Gateway need a key of their own, which you store
among the secrets (**Security > Secrets...**) if you want it. Anthropic, OpenAI, Google, Mistral, Groq and other
providers offer no balance over their API: the dialog says so, with their page as the source. Where the balance does
not cover the call, or is not known, **Ask the Expert** waits until you tick **Ask without a confirmed balance**: you
decide whether to ask without a balance check. A number whose unit or sign the provider's page does not state is marked
uncertain and never counts as a checked balance. The balance is kept for 10 minutes, the rate for 12 hours; neither is
fetched in offline mode, and without a rate there is no euro number at all.

The archive lives in its own collection of the knowledge base's storage, so it needs the knowledge base to be on
(`enable_rag_knowledge`) and uses its embedding model; a new embedding model fills the archive again from the stored
texts. A tool call never downloads that model, so an entry waits for a call after the model is on this computer.

The same statement in other words is one claim: an entry can carry a typed value (text, number, version or flag),
normalized so that "6.0 TOPS" and "6 tops" or "v1.09.5" and "1.9.5" are the same, and a second source of the same value
adds to the entry instead of replacing it. Ditto (or an AI app) can propose a claim about a web page that is already in
the knowledge base with the optional tool `propose_archive_claim`, hidden until you enable it: fixed rules check it
against the stored page (the quote is on it, the value is in the quote, a public web page), and the framework, never
the model, sets its ground. One page enters unconfirmed and waits for more; two pages of different domains with the
same passage count once (a mirror). When pages give another value for the same key, it is kept as a variant beside the
entry ([decision](DESIGN.md#decision-round-138)). The manufacturer's value is the entry's; as long as no source of the
manufacturer is among them, Ditto confirms neither value, also above the level's number. A variant is not a mistake by
default: Ditto looks for the reason why it differs, for what it holds (a board, a chip, a kernel, a distribution, a
version) and whether it still works, and records each only with a quote from a stored page. Until then it says "reason
unknown", and the hardware probe's questions ask for it. A variant is confirmed on its own, by you or by Ditto with
enough independent sources, and you can remove it; it stays when a build or the expert gives the entry a new value.
Before Ditto fills an unconfirmed claim into the module wizard's form, it asks you, with the expert on request (above).
It also asks when a variant applies to your hardware, even if the entry's value is confirmed: the question names the
variant with its reason and has a button that takes it instead, marked in the form and undoable. The hardware probe
gives the questions Ditto searches for (`research_questions` of `get_hardware_probe`).

An issue or a pull request can be a source too ([decision](DESIGN.md#decision-round-138)). When Ditto proposes a claim
from one of a project llmcf uses, or of a fork of one, the framework reads it from GitHub and stores it in the knowledge
base as a public page: its title, text and first comments, for a pull request also the changed files and the commits.
Then the quote is checked like any page's, and a page that does not hold it is not stored. The archive shows the state
with the day it was read: "pull request, merged when read on 2026-12-31". Your setting for `search_upstream` decides
whether GitHub is read at all or only after a question; a fork is asked each time. It needs the notice of Deep Ingest
once, and in offline mode nothing is read. A stored page is read again after a day when a new claim names it.

A fork itself can be a source as well: the framework stores how it differs from its upstream, with its changes, so that
Ditto can quote the change that explains a value. A variant that comes from a fork then shows the differences: the
upstream commit the fork was made on with its tag and day, how many commits it is ahead and behind, whether it was made
for an older version than the one llmcf uses, the changed files and its newest commits. Being made for an older version
does not mean that it stopped working; that needs a quote of its own. You can look at a fork yourself in **Ditto >
Upstream Issues...** or with [`llm-cli upstream fork`](CLI_Usage.md#upstream).

You change what is stored only by talking with Ditto ([decision](DESIGN.md#decision-round-147)): you read it (the
vault, or the archive's Markdown export with Qdrant Edge), and when a statement is wrong, for example that the RK3566
runs RKLLM, you tell Ditto. It finds the statement in the knowledge base and the archive and proposes the correction
with the optional tool `propose_knowledge_correction` (hidden until you enable it): one excerpt of a page, where only
the wrong words are replaced by the corrected ones, or one archive entry, deleted or replaced by the corrected value with
a public source. You see exactly what changes in the framework's own window (the source, the wrong and the corrected
words, the ground, the excerpt afterwards) and decide each one; an AI app's own form never counts, and it is never
covered by a standing approval or a delegation. A corrected excerpt keeps its source's own words beside the correction:
a search, `read_knowledge_source` and Ditto's context name it as your correction, never as the page's words; a
knowledge pack you export carries the page's own words with a note of your correction; a new crawl or pack version
with the same text gets the correction again, and one whose text changed shows it as outdated. The page's other
excerpts and who holds them stay as they are. Every correction is listed with its state (applied, undone, outdated)
and can be undone: the section **Corrections** of **Tools > Knowledge Sources...** (**Undo Correction...**, "No" by
default) or `llm-cli knowledge corrections`; an undo is recorded in the audit log.

Every source of an entry has its origin, worked out by the framework from its address, never by Ditto: the
manufacturer, a repository, an issue, a pull request, a forum, another page, a build or a test. The manufacturer is the
standard ([decision](DESIGN.md#decision-round-138)): for a key about a project (`project:llama.cpp/...`) it is that
project's repository in the project manifest, with everything in it; for a chip or a target it is the vendor of
`configs/archive_sources.yml` whose chips or targets name the key's subject, with its websites and its GitHub owners
(`repositories:`). A manufacturer's page about another chip counts as another page for that key. When the
manufacturer's own page gives a value for a key whose entry rests on no source of the manufacturer, its value becomes
the entry and the old one is kept apart as another value, never lost (a value you had confirmed is also kept as a copy
with **Undo Replacement...**). Another value beside the manufacturer's no longer holds back Ditto's confirmation; two
values that both come from the manufacturer still do, and you decide. The archive window, `llm-cli ditto archive show`
and `search_knowledge` show each source with its origin, whether the value is the manufacturer's own, and the other
values kept apart. The origins are worked out again whenever an entry is read, so a new row of the table applies to
every stored entry.

**Export as Markdown...** in the archive window (or `llm-cli ditto archive export --to FOLDER`) writes the archive as
Markdown, one file per topic, readable in any editor or in Obsidian ([decision](DESIGN.md#decision-round-145)): choose a
folder, and a new folder `ditto-archive-<UTC time>` appears in it with `index.md`, which links every topic, and a file
per topic such as `target/rk3588.md`, with each entry's sentence, status, ground, value, evidence with origins and the
other values kept apart. Open the folder as a vault in Obsidian, or open `index.md` in any editor. It is a copy for
reading: the archive stays the one store and is not changed, an earlier export is never written over, and the copies
kept for **Undo Replacement...** are not exported.

**Make Snapshot** in the archive window (or `llm-cli ditto archive snapshot`) saves the whole archive with its
confirmations and copies in one file beside the knowledge base's snapshots, so **Tools > Knowledge Snapshots...** lists,
exports and deletes it like them. **Restore Snapshot...** (or `llm-cli ditto archive restore NAME`) puts the whole
archive back as it was: you choose the snapshot, see its numbers beside what the archive holds now, and are asked (No by
default). The file is checked first, and what the archive holds is saved as a snapshot before it is replaced. A
snapshot made with another embedding model, or in the Markdown vault, works too: its texts are embedded again. Only you
make and restore one, never an AI ([decision](DESIGN.md#decision-round-173)).

**Export as File...** (or `llm-cli ditto archive export --to FOLDER --format file`) writes the whole archive into one file
signed with your own key, for another computer of yours or as a backup. It is yours and no pack: it can name your own
modules, and it is never handed to the community. **Import File...** (or `llm-cli ditto archive import FILE`) first shows
who signed the file and what each of its entries would do; Cancel is the default. No entry is ever replaced: the same
statement joins the entry it matches, another value becomes a variant of it, and what finds no place is named. What the
archive held is saved as a snapshot first.

- **Signed with your own key**: your confirmations, the builds and tests, and the copies for undoing come with it. The
  other computer needs the same signing key in its vault; without it your file counts as another person's.
- **Any other file**, signed or not: every entry comes in unconfirmed and names the file it came from. Its sources are
  shown as unchecked and count for nothing until this computer finds them itself. The module assistant asks before it uses
  such a value, and the check before a build names such a lesson as another computer's. **Remove a File's Entries...** (or
  `llm-cli ditto archive remove-file NAME`) takes out everything such a file brought.

### The chat panel

The chat sits in a panel on the right of the main window; the former **AI Chat** tab moved there and nothing it did
is lost. F9 or **View > AI Chat Panel** shows or hides it, **View > Write in the Chat** (Ctrl+Shift+C) puts the cursor
into the message field, a click on Ditto in the toolbar shows it, and the toolbar button **AI Chat (3)** counts new
messages and questions that wait. You can move the panel to the left or let it float; where it sits, whether it is
shown, its filter and the newest entry you have seen are kept in `~/.llm-framework/gui_state.json` (a damaged file
gives the defaults).

- **What arrives:** your messages, Ditto's answers and tool notes, notices (a fix proposal of an AI client, a use of a
  standing approval) and the records of what AI apps did, from every framework process (the GUI, the command line,
  each MCP server). The panel reads the signed chat feed once a second and never waits on it; an entry that does not
  verify is not shown, and the panel says how many were skipped. Without the feed it shows Ditto's conversation as
  before and says that new messages are not kept.
- **What AIs did** (wave 6): whatever Ditto or an AI app does through the framework's tools becomes one
  signed entry, written by the framework process that did the work: a call that changed something ("Started a
  build.", "Changed settings: language."), the end of work an AI started (a download, a deploy, a Deep Ingest, a
  build, with the folder a finished build was saved in by its label), a use of a standing approval, a question that
  waits for you and how it ended, and work an AI could not do with the reason in framework words. An entry names the
  window that shows the result, from a fixed list, and nothing ever runs from an entry. Your own work in the GUI and
  on the command line makes no entries; an app is named by the connection the framework knows it by, its own name
  only as its claim. The same refusal of the same app is written once in 30 seconds; the audit log keeps every call.
- **Questions that wait** come from the pending approvals, never from chat entries alone, and stay at the bottom
  under **Needs you**: who asks, what, and the time left, counted again while the question waits. **Open in the
  approvals window…** decides them there. A new question shows a hidden panel without taking the keyboard focus, and
  never moves the keyboard away from the question you are on; switch the showing off in the panel's **⋯** menu (the
  setting `chat_panel_auto_show` cannot be changed by an AI).
- **Filter:** All, Needs you, Decisions, Ditto chat. Routine decisions of one app within ten minutes are folded into
  one line ("Claude Code did 6 things", **Show**). **New since you last looked** marks the first new entry, with a
  summary counted from the entries themselves, never from what an AI wrote.
- **Reply to this:** in the context menu of an entry (on its text or beside it) your next message refers to that
  entry; the composer shows "About: <sender>, <time>" above the input, and Escape or **Remove** takes it away. The
  reference is saved with your message.
- **Plain text only:** whatever an AI, an app or a file name wrote is shown as plain text with hidden characters as
  escapes: no formatting, no images, nothing clickable. An address in a text opens only from its context menu
  (**Open address…**), after a question that shows the whole address. Your messages sit on the right; Ditto's on the
  left with its picture; an AI app's on the left under the name the framework knows it by, with the name the app gives
  itself small below (an app that calls itself Ditto, the framework or the system is shown as calling itself so).
  Framework notices span the whole width and spell out "Warning:"; values from outside the framework are quoted and
  stay on their line (also a tool name Ditto's model made up). A
  notice about what an app did (a fix proposal, a use of a standing approval) stands under that app's name, marked
  "written by the framework"; only entries from Ditto get Ditto's picture. AI text inside a framework entry sits in a box captioned "In its own words (AI text, not
  checked by the framework)".
- **Speaking names:** ids the framework made (a job, a build, a question) in an AI's text are shown by name «like
  this»; **Show the original words** shows the text exactly as written. Ids inside code keep their form and get a
  legend line. Only the framework writes «»: guillemets in the text itself are shown as escapes (`\u00ab`,
  `\u00bb`), so an AI cannot make its own words look like a name the framework looked up.
- **Keyboard and screen readers:** Enter sends, Shift+Enter adds a line, Up in an empty message field moves to the
  newest entry, Up/Down and Home/End move between entries, Escape goes back to the message field. Every entry has an
  accessible name (sender and time), and new entries are announced to screen readers, questions with priority. No
  key approves anything.
- **Options for this question** (above the message field; `llm-cli ditto ask --no-tools/--provider/--model`):
  **Answer without tools**, a provider and a model for the next question only. The saved AI settings stay unchanged
  (the question goes to a Ditto with these values over your settings), the panel says what the question used, and
  the options are reset once it is sent. A provider the catalogue does not know is refused like on the command line.
- **Clear chat…** asks first and lists, for Ditto's conversation (`chat_history.json`, as the file holds it now, also
  when another window or the terminal saved it since) and for the chat messages in the chat feed
  (`chat_feed.sqlite`), the full path, the file name, the size and what it is; **No, keep everything** is the
  default. The records of what AI apps did are only hidden from the panel, never deleted. The clear is written to the
  audit log before anything is deleted. Nothing is deleted without the audit log, when Ditto's conversation changed
  while you were asked, or when this window holds a conversation its file does not show (restart and try again).

Answering a question with Yes or No right in the chat, "Why?" and undo come with later work; until then the
approvals window decides.

### The Ditto console

Beside the chat sits the Ditto console: it shows, as it happens and in order, what Ditto and AI apps type and do,
including the AI apps that never write into the chat. **View > Ditto Console** (Shift+F9) or the toolbar's
**Console** button shows or hides it; it is hidden at the first start. The chat and the console each have their own
area: drag the line between them to change their sizes, close either one, move the pair to the left or let one float.
Their sizes and whether each is shown are kept in `~/.llm-framework/gui_state.json` with the rest of the window.

- **What it shows:** Ditto's answers, an app's replies, the reason an AI recorded for a decision and Ditto's tool notes
  ("says"); every call of a framework tool by Ditto or an app with its arguments and how it ended: started, done,
  failed, asks for your yes, not confirmed, refused with its reason ("calls"); and the records of what an AI changed,
  started, ended, which standing approval it used, which question it asked and how that ended, and what it could not
  do ("did"). Each line starts with its time and its source: Ditto, or the app under the connection the framework
  knows it by, with the name the app gives itself only quoted as its claim. Your own calls and messages are not shown.
- **Where it comes from:** the chat feed and the audit log, from every framework process (the GUI, the command line,
  each MCP server, AI apps working in the window over its bridge). Nothing new is stored, and the console never writes
  to either.
- **Never shown:** secrets, the values of arguments whose name says they hold key material (`[hidden]`), your home
  folder (written as `~`) and a tool's output. Every line is plain text on one line, cut at 1,000 characters.
- **Controls:** **Show:** everything, Ditto, all AI apps, or one app once it appeared; **Search:** only the lines that
  contain a text; **Pause Scrolling** stops following the newest line while new lines still come in; **Clear View**
  empties this view only (the records stay, and the next start reads them again); **Copy** copies the selected lines,
  or every shown line when nothing is selected.
- **Many calls at once** never freeze the window: the console reads the records once a second off the window's
  thread, shows what arrived four times a second in one go, and keeps the newest 2,000 lines.

The same lines at a terminal: `llm-cli ditto console`, with `--follow` to keep watching
([CLI](CLI_Usage.md#ditto-console)).

### The AI's hands in the window (the GUI tool)

The framework's tools are an AI's hands, also in the window. While the framework's window is open, Ditto and every
AI app that uses the MCP server (Claude Code, Claude Desktop, VS Code, Cursor and others) can work on its open forms
with one tool, `gui`: the build form in the Builder tab, the target module wizard (page by page) and the AI settings
dialog. Ditto and the AI apps use the same tool with the same rules.

| Action | Kind | What it does |
|---|---|---|
| `read_form` | reads | What you entered in an open form: each field with its value, who filled it (`you`, `ditto`, `another_app` or nobody), whether you chose it and whether it is read-only. Without a form: the open forms and the windows `show_window` can open |
| `fill_form` | changes | Fills fields of an open form, visibly (asks by default, like every new tool that changes something) |
| `wizard_state` | reads | The wizard's current page, all page titles and the fields of this page |
| `wizard_open`, `wizard_fill`, `wizard_next`, `wizard_back` | changes | Opens the wizard, fills the current page, goes to the next or the previous page (filling the current page first when values are given) |
| `wizard_docs` | changes | Opens Deep Ingest with the framework's documentation links for the hardware; you start the crawl |
| `show_window` | reads | Shows a tab or window: the Builder or Deployment tab, the chat panel, the wizard, the AI settings, the Hugging Face browser, the Community Hub or the knowledge snapshots. It changes nothing |

The reading actions are decided like read tools (allowed by default); the other actions like a tool that changes
something on this computer (asked by default). Your setting for `gui` in Tool Permissions covers all its actions, for
each caller on its own: Ditto, all local stdio clients, or one named MCP token. A new MCP token cannot use the window
until you set its permissions. A question that a client cannot show waits for you in the framework (pending
approval), as for every other tool.

The rules are the same in every form (`orchestrator/tools/gui_surface.py`):

- **Secrets:** an AI reads a key only as "set" or "not set" and never fills one. The AI settings show the provider,
  the base URL, the privacy level and the fallback chain, but only you change them: they decide where your data goes.
  An AI may switch the knowledge base off and offline mode on, never the other way round (the same rule as
  `update_settings`).
- **Paths:** a local file reaches the AI as a label (`models:tiny.gguf`) or by its file name, never with the home
  folder. A home folder in text you typed (also one of another account, `/home/<name>` or `C:\Users\<name>`) reaches
  the AI as `~`. An AI names a local file by its id from `list_local_files` (`lf_...`) or as `<label>:<relative
  path>`, never by a path.
- **Your values are yours:** a value you typed, picked or clicked (also a file you chose in a file dialog, and a
  recipe's values) is never overwritten by an AI. An AI may suggest another one in the chat; **Ask Ditto for Config**
  in the Builder fills the form by the same rules, and the Builder log names each value it did not fill and why.
  With a board chosen, Ditto first gets the framework's memory estimate for every type the board offers: a type that
  does not fit the board's memory is not offered to it, the log shows the estimate of the chosen type, and when none
  fits you get the smallest one with a warning instead of a guess (the model is too large for the board), with smaller
  models of the same family that do fit (found on Hugging Face, each checked with the same estimate; none in offline
  mode), one button each under the Ask Ditto button: Ditto never switches the model by itself, your click fills the
  model and its type (marked; Undo brings your own model back). Ditto also gets this computer's check before the build
  for each format (disk, memory of the conversion, and the graphics memory when the build uses the GPU), and the log
  shows it for the chosen build; when a part does not fit, a warning says what works instead (without the importance
  matrix, another format, or another computer), and you still decide when you start the build. A
  field you are editing (it has the keyboard focus) is never written. A fill that would change a field you chose
  through the form's own logic (another target resets the board) is undone completely and refused. What can never be
  filled is refused before you are asked; everything is checked again when filling.
- **Who filled it, visible and undoable:** the form comes to the front, and every filled field gets a frame and a
  line above the form that names who filled it. Ditto's fields have a purple frame. An AI app's fields have another
  colour and its name: the name of its MCP token (you gave it), or the name the app gives itself, in quotes, marked as
  its own name that nobody checked. An app never looks like Ditto, also when it calls itself "Ditto". **Undo the AI
  changes** (only Ditto filled: **Undo Ditto's changes**) takes back every AI change; a field you changed afterwards
  keeps your value. The undo is recorded in the audit log with who had filled.
- **Nothing is submitted:** no field starts a build, saves a module or saves a setting. **Start Build**, the wizard's
  **Finish** and **Save** stay your clicks, with their own checks and questions. A module an AI filled in the wizard is
  marked AI-generated and untested, and its first build is shown to you once. Sharing choices of the wizard
  (attaching crawled knowledge, the export for the community) stay yours.
- **Audit:** every call goes through the tool registry of the caller's own program like any other tool: permissions,
  limits (30 fills and wizard steps per minute; reading counts with the read tools) and an audit entry with the caller.

**How an AI app reaches the window.** An AI app's MCP server runs in its own process. While the window is open, that
server sends the GUI tool's calls over a private bridge to the window (`orchestrator/tools/gui_bridge.py`), where the
same code as for Ditto does the work. Only you can reach this bridge: it is a socket in the private folder
`gui_bridge` of your per-user folder (Linux and macOS) or a named pipe with a random name (Windows), and both sides
prove a random key from a file only your account can read before anything is sent. A program of another account on
the same computer gets nothing. When no framework window is open, `gui` answers with the blocker `gui_not_open` and
asks you to open the framework window; the tool stays listed, so the app can tell you why. The window that opens
first serves the AI apps; when it closes, another open framework window takes over within a few seconds. It is one
of the 40 core tools of the tool set `compact`, so a client that takes at most 40 tools still gets it.

---

## Ditto's tools

In the chat (GUI) and with `llm-cli ditto ask`, Ditto can use the same tools as MCP clients:

| Tool | Tier | What it does |
|---|---|---|
| `list_targets` | read | Targets with boards, formats and quantizations |
| `get_target_capabilities` | read | What a target can build and how far it is trusted (shipped, verified, community, AI-generated and so on); with `check_files` also whether its module files are complete |
| `get_hardware_probe` | read | The newest hardware probes with the target each matches, or one probe's values (external text) by probe id |
| `probe_local_hardware` | local write | Probe this computer's hardware as a job and keep it as the probe `local` |
| `create_target_module` | local write | Create a new target module from a definition (always asked; base image pinned by digest; marked untested and AI-generated) |
| `list_build_requests` | read | Build requests with their status, 50 per page; those of other framework processes read-only |
| `get_build_status` | read | Status, progress, errors, a pending self-healing proposal; with `wait_seconds` (at most 50) it waits for a change |
| `read_build_log` | read | The last lines of a build log (secrets redacted; at most 1000, paging back with `before_line`) |
| `list_artifacts` | read | Finished builds by id and label (never a host path), with size and hash |
| `get_artifact_details` | read | Manifest, model card and files of one built model (external text) |
| `check_build_request` | read | Dry run of `start_build`: commit, download size, disk space, hardware estimate, licence, gating; starts nothing |
| `run_mojo_oracle` | read | The health check (Mojo Oracle): every finding with where (a label), why it matters and what Mojo Miracle can do about it ([details](#health-check-mojo)) |
| `run_mojo_miracle` | local write | Repairs one problem that Mojo Oracle lists as repairable (a harmless repair); always asked, never deletes, no delegation |
| `search_knowledge` | read | Search the knowledge base; every excerpt with its source id, address or pack, kind (`web`, `pack`, `docs`), trust, date added and position; `kind` narrows the search; `scope` `archive` or `both` searches Ditto's archive, `projects` the external projects llmcf uses (repository, version, links, licence) |
| `list_knowledge_sources` | read | What the knowledge base holds: every source with id, title, kind, trust, date added, number of excerpts, its licence and what a knowledge pack would carry of it (50 per page) |
| `read_knowledge_source` | read | One source's excerpts in their order, by source id (at most 20 per call) |
| `list_packs` | read | Community packs of the signed index and the installed ones with trust; details, verification of installed packs ([details](#packs-for-ai-clients)) |
| `add_pack_from_index` | external | Add a knowledge, target or recipe pack from the signed index, as a job; always asked with the checked summary and every base image of a target pack |
| `export_pack` | local write | Export a target, recipe or knowledge pack to a local file signed with your key; always asked, nothing uploaded |
| `start_recipe_build` | local write | Build with an installed community recipe as a target template: its target, and its values (model commit, format, board, quantization, importance matrix) unless the client changes them, with the question and checks of `start_build` |
| `crawl_docs_site` | local write | Deep Ingest of 1 to 5 public documentation sites into the knowledge base, as a job; always asked with every start address, only after a person read the notice ([details](#deep-ingest-by-an-ai-client)) |
| `index_framework_docs` | local write | Add the framework's own documentation (with `include_code` also its code and configuration) to the knowledge base, as a job; always asked, a snapshot is taken first; then search it with `search_knowledge`, kind `docs` |
| `start_build` | local write | Start a build (must match the target's capabilities); the question shows commit, size, disk and hardware estimate |
| `cancel_build` | local write | Cancel a build (its own builds without a question, another caller's only after one) |
| `resolve_healing` | local write | Approve or dismiss a self-healing proposal |
| `propose_healing_fix` | local write | Hand your own fix proposal for a failed build to the person, as a manual step (dangerous-command filter; never run) |
| `search_hf_models` | read | Search Hugging Face models; `gated: free` (default) lists only models that download without accepting conditions |
| `get_hf_model_info` | read | Licence (also the base model's), gating, access of your stored token, parameters, commit, files and size of one model |
| `download_hf_file` | local write | Download one file of a Hugging Face repository into the models folder, pinned to the commit and checked against the Hub's sha256 (a job) |
| `list_local_files` | read | Model and dataset files in the folders the AI may use, with id and `<label>:<relative path>` |
| `get_status` | read | The framework's state in sections (framework, host, local runtime, knowledge base, AI access, your tool permissions with what no tool does, your own audit entries); never a secret or a host path |
| `get_settings` | read | The settings an AI may read (addresses as scheme and host, folders as labels) and which it may change |
| `update_settings` | local write | Change ordinary settings (asked); limits on what an AI may do only tightened; never permissions, secrets or the vault |
| `report_cannot_do` | read | Report that a task cannot be done, with the reason; the framework checks the reason against its own state |
| `get_job_status` | read | State, progress and result of a long operation other than a build (a job); waits with `wait_seconds` |
| `cancel_job` | local write | Stop a job (its own jobs without a question, another caller's only after one) |
| `list_devices` | read | The devices you trusted and paired in the GUI or the CLI, by your label, with host key fingerprint, whether they are usable and whether the framework signs in with its own account or with yours |
| `create_deploy_package` | local write | Package a built model for a target's device profile (a job; images only digest-pinned or built here) |
| `deploy_to_device` | external | Copy a package to a trusted, paired device and run its `deploy.sh` (always asked; the question shows the host key and the package hash; a job) |
| `build_local_runtime` | local write | Optional, hidden until enabled: build llama-server for this computer from the pinned commit (a job; never prebuilt) |
| `start_local_runtime` / `stop_local_runtime` | local write | Optional, hidden until enabled: start (a job) or stop Ditto's local server; never its address or key |
| `run_benchmark` | local write | Optional, hidden until enabled: llama-bench on Ditto's catalog model (natively or in the sandbox) or a built GGUF model (always in the sandbox: a model built for a board is measured on the board) |
| `probe_remote_device` / `deploy_device_runtime` / `run_device_benchmark` | external | Optional, hidden until enabled: probe a trusted board, install its self-built runtime, or check and benchmark it (always asked; jobs) |
| `delete_artifact` | external, optional | Move one built model (its folder below the output folder and its golden ZIP) to the trash; hidden until you enable it, always asked |
| `propose_bundle_block` | read, optional | A bundle building block proposed from a Hugging Face model or a task: the model's facts, the draft block (kind, files, `reach`) and the reason of every field; a note it gives is shown to you in the review dialog, never applied; it never writes a block; hidden until you enable it |
| `start_tuning` | local write, optional | Auto-Tuning of a model for a board (a build that measures its quantization types; no model is kept); hidden until you enable it, and you answer every run: no standing approval covers it |
| `get_tuning_report` | read, optional | The finished tuning runs and one run's report: per type the size, the memory verdict, the KL divergence, the top-1 agreement and the speed measured on the board, and the recommendation; hidden until you enable it |
| `web_search` | external, optional | Ditto's web search for an AI: addresses, titles and short texts of strangers with their origin (manufacturer, repository, forum, other), never a page; hidden until you enable it, and you answer every search with the exact words that leave this computer (after the privacy filter) and where they go; a question with a path of this computer or a secret is refused before it is shown; no standing approval covers it; at most 60 a day |
| `search_upstream` | external, optional | The issues and pull requests of the manifest's GitHub repositories: `search` (open, closed or both; one repository or the three the manifest ranks first), `issue` (its text and first comments), `pull` (changed files, commits and diff, capped), `rules` (CONTRIBUTING, AGENTS, the pull-request template) and `fork` (how a fork of one of them differs from it, asked each time); every text a stranger's; the question through the privacy filter; hidden until you enable it, then asked before each call or allowed for good by you; at most 200 a day |
| `upstream_pull_request` | external, optional | A fix Ditto made here, proposed upstream one step per call: `fork` (the person's fork), `push` (a unified diff against a stated upstream commit, as one commit on a new branch of the fork) and `open` (the pull request); a project that refuses AI pull requests is refused before anything is sent; `Assisted-by:` and the AI disclosure added; one open pull request per repository; hidden until you enable it, then asked on every call in the framework's own window, never allowed for good, never delegated; at most 10 steps a day |
| `propose_archive_claim` | local write, optional | Proposes one claim for Ditto's archive about a web page already in the knowledge base: key, typed value, sentence, the page's address and a quote; with `about` `reason`, `applies_to` or `state` it records why a variant differs, what it holds for and whether it still works; fixed rules check it against the stored page, the framework sets the ground, a claim that fails a rule is not stored and says why; an issue or pull request of a project llmcf uses is read from GitHub first, as your setting for `search_upstream` allows, a fork or a fork's issue only after a question; hidden until you enable it, then no other question per claim |
| `propose_knowledge_correction` | local write, optional | Proposes to correct one wrong statement you named: one excerpt of a knowledge source (the wrong words copied exactly, the corrected words, the ground) or one entry of Ditto's archive (deleted, or corrected with its value, a sentence and public https sources); you see exactly what changes in the framework's own window and decide every call (never a standing approval, a delegation or an app's own form); the excerpt keeps its source's own words and is shown as your correction, and you can undo it; hidden until you enable it |
| `read_framework_log` | read, optional | The newest entries of the framework's log (`llmcf logs show`): level, the last minutes, the part of the framework and how many; each with its time, level, part, program, message and an error's type and last trace lines; paths only as folder labels or file names, secrets redacted; hidden until you enable it (the known errors in it reach `run_mojo_oracle` without it) |
| `remove_pack` | external, optional | Ask to uninstall one installed community pack: you see its folder, its import notes and the excerpts only it holds in the framework's own window and decide; it goes to the trash; hidden until you enable it, always asked |
| `list_trash` / `restore_from_trash` | read / local write, optional | See the trash by name, kind and size; restore what this AI asked to delete itself (always asked); hidden until you enable them. No tool empties the trash |
| `restore_knowledge_snapshot` | external, optional | Replace the knowledge base with an earlier snapshot, after a backup of the current content (a job); hidden until you enable it, always asked |

`delete_artifact` and `restore_knowledge_snapshot` destroy something, so they are denied by default and not listed until you enable them in
Tool Permissions (allowing the whole "external" class does not enable them), every call is asked, and they never get
a standing approval. A deletion is decided only by you, in the framework's own window: Ditto's dialog or prompt, or
for an MCP client a pending approval in the GUI or `llm-cli tools approvals`; the client's own form is never used for
it. The question there lists each item (the model folder and its golden ZIP) with its full path, file name, size and
what it is; the AI sees labels and sizes only. The model goes to the trash, where you can restore it (see
[Deleting and the trash](#deleting-and-the-trash)). `delete_artifact` takes the id and the sha256 `list_artifacts` shows;
it is refused for a folder outside the output folder (also through a link), while a build of any framework program
writes into it or is queued for it, when the model file's sha256 changed since, and when the folder is no longer the
one the question named. `restore_knowledge_snapshot` saves the current knowledge base as a snapshot
`pre_restore_<time>` first and does not restore without that backup; the same backup rule now holds for every restore of a snapshot, and no
snapshot is deleted by it (the framework deletes no snapshot by itself, see [Knowledge base](#knowledge-base-rag)).
It stays outside every standing approval; whether a delegation may cover it is decided with the delegations.

How a question with tools runs:

1. Ditto gets the definitions of the tools your permissions do not deny: the same tools an MCP client with the same
   permissions is offered, whatever the model's size.
2. The model may call tools. Each call goes through the tool registry: input check, your permission, confirmation
   where the permission says "ask" (a dialog in the GUI with the tool's title and every argument; a prompt in the
   CLI, denied without a terminal), audit log entry with actor `ditto`.
3. Tool results go back to the model as untrusted data. A denied or failed call is reported to the model, which is
   told not to retry the same call.
4. After at most 8 model turns per question Ditto stops and says so.

**How names and values are matched** (the same for Ditto and every MCP client, whatever the model's size):

- A tool name runs when it is exact, or the same name in other letter case or with `_`, `-`, `.` or spaces in
  other places (`StartBuild` runs `start_build`, with a note). Any other name is refused with up to three
  suggestions from the tools your permissions allow; a suggestion never runs by itself.
- Argument names: only the aliases a tool declares (`quant` and `quantization_type` for `quantization`, `repo`
  and `repo_id` for `model`) are renamed, with a note. Any other unknown argument, also a field name in other
  letter case (`Board`), is refused with the list of valid ones and a suggestion; nothing is dropped silently and
  nothing undeclared is mapped. An alias and its field with different values are refused. Every tool's input
  model forbids fields it does not declare, also for tools added later.
- Values: numbers and yes/no given as text, and lists given as JSON text, are read as such. Targets, formats,
  boards and quantization types match exactly, by letter case and separators when that names exactly one value
  (`q4-k-m` is `Q4_K_M`; a target name that could mean two targets is refused with both), or by an alias the
  target declares (`Q4` for GGUF). A near miss (`rk3567`) is refused with suggestions, never corrected. A number of
  lines or results above the maximum is reduced, with a note.
- Never changed: ids (only spaces around them are removed), model names and paths, commits and hashes, and
  `approve`, which must be a real `true` or `false`.
- Every refusal and error carries a reason code (for example `unknown_argument`, `unknown_id`, `not_supported`,
  `permission_denied`, `needs_person`, `declined`) and the next step. The same failing call a second time in a
  session says so; a third time it is refused without running and without asking you again ("stop retrying this
  call, tell the user why"), and after three input errors in a session an error also shows a valid example call.
  A session is one question to Ditto, or one MCP client: its connection, its HTTP session, or for a client of the
  2026-07-28 protocol the server process (over stdio each client starts its own; HTTP clients without a session
  share one until named tokens tell them apart).
- What was repaired is marked in the confirmation question, listed in the result's `notes` and recorded in the
  audit log (`name_requested`, `repairs`). Ditto's confirmation shows exactly the framework's question.
- A refused or failed call names its repairs too, in the same words as a successful result's `notes`: the text ends
  with "Notes: argument 'quant' read as 'quantization'.", and over MCP the structured error carries them as well
  (`{"error": {"code": ..., "field": ..., "notes": [...]}}`). This holds however the call ends: an invalid value, a
  limit, a denied permission, too little disk space found before the question, a "no", a question nobody answered
  in time, the repeat guard. So a model learns the right argument name even from a refusal, on Ditto's own path, as
  an MCP client and with Ditto as an MCP client of another framework. A repair the tool's look-up makes before the
  question is named the same way and recorded as a repair (kind and field only): `download_hf_file` with a file
  name in other letter case ("filename: model.gguf (you wrote MODEL.gguf)"), also when the disk then turns out too
  small. A pending approval that you decline, or that is refused once you approved it, ends its job with the same
  notes in `get_job_status` (`error.notes`).
- MCP clients get each tool's own closed input schema (`additionalProperties: false`), the one Ditto's model sees.
- Tool arguments a local model sends with a code fence or in Python notation (single quotes, `True`, `None`, a
  trailing comma) are read once more as such; anything else stays an error.

Ditto's prompts tell it to check a target's capabilities before starting a build, to start or cancel builds only
when you asked for it in the conversation, to decide on self-healing only with your explicit decision, to answer
questions about targets and builds from the tools rather than from memory, and to report only what tools returned.

---

### Only this computer's tools

Ditto's hands are the framework's own tools on this computer: the same registry, permissions, questions and audit
log every MCP client gets, under Ditto's own permissions. Ditto never connects to a framework on another computer.

An earlier development version had such a remote mode (`llm-cli ditto remote`, a section "Another computer" in the AI
settings). It was removed before any release. What it may have left behind:

- The settings `ai_ditto_tool_source`, `ai_ditto_mcp_transport`, `ai_ditto_mcp_command`, `ai_ditto_mcp_url` and
  `ai_ditto_mcp_name` in an older `config.yml` are ignored; one log line names them when the settings are read. You
  can delete these lines.
- A named token stored for it (`ditto_mcp_token`, shown by `llm-cli secrets list`) stays in the credential vault and
  is no longer read. Revoke it on the other computer (`llm-cli mcp token revoke NAME`) so it is useless there.
- `ditto_places.json` and `remote_listing.json` in your per-user folder are no longer read; you can delete them.
- A saved conversation of the remote mode starts anew once, with the notice "Ditto now uses its own tools: a new
  conversation." Chat panel entries that name the other computer still show as they were written.
- Audit entries with the fields `place`, `taint` or `remote_server` still verify; new entries cannot carry them.

Board deployment over SSH (pairing, deploy, the runtime on the board) is a different thing and stays as it is.

### Ditto in editors (ACP)

Editors that speak the Agent Client Protocol (ACP), such as Zed, JetBrains IDEs, Android Studio, Neovim or Emacs, can
use Ditto as their AI agent: the editor starts `llm-cli acp` and you chat with Ditto in the editor; Ditto works with the
framework's own tools, the same ones as in the chat panel. This is an additional way in; the chat panel and
`ditto ask` stay as they are. Like Ditto, it is experimental: the notice is the first message of every editor session.

- **Adding it**: **File > Settings...**, page **Ditto in editors**, shows the command and the `agent_servers` entries
  for the editor (Zed's `settings.json` with `"type": "custom"`, a JetBrains IDE's `acp.json`), each with a **Copy**
  button; `llm-cli acp config` prints the same. Step by step for Zed, JetBrains IDEs and Android Studio:
  [Editors and agents: setup guide](Editors_and_Agents.md#b-ditto-as-the-editors-agent).
- **Sign-in**: while Ditto has no AI provider set up, the editor offers "Sign Ditto in", which runs the framework's own
  sign-in in a terminal. No key ever passes through the editor.
- **Permissions**: every tool call runs within your tool permissions and is recorded in the audit log (channel
  `acp`, the editor's own name as the client). A call that asks shows the framework's question in the editor with
  only "Allow once" and "Reject"; "do not ask again" exists only in the framework's approval window. A deletion, or a
  tool you set to "confirm in the framework", is never asked in the editor; a question the editor does not answer
  becomes a pending approval in the framework.
- **Privacy**: the editor's project folders reach the model only as labels (`project`, `project-2`, ...), never as
  paths; the privacy filter applies to every cloud call as everywhere.
- **In the editor**: each tool call shows while it runs; a build Ditto started shows its progress and the four build
  stages; Cancel ends the turn; provider and model can be chosen per session (the saved AI settings stay as they are);
  slash commands `/status`, `/targets`, `/builds`, `/mojo`.
- **The editor's MCP servers**: an editor may pass Ditto its own MCP servers. They are recorded and shown in the same
  tab (`llm-cli acp servers list`), and none of them is used: their tools would bypass the framework's permissions and
  audit log. Ticking one is your consent for a later version that connects to it.
- The editor's file and terminal services are never used; builds and deployments run only through the framework's
  tools.

---

## Ditto evaluation

`llm-cli ditto eval` is a tool to measure how well a provider and model work for Ditto, for example whether a
small 2-bit local model is good enough for weak hardware. Nothing is built or changed. With `--kind retrieval` it
measures the knowledge-base search instead ([Retrieval evaluation](#retrieval-evaluation)).

**Cases** ([`evals/ditto/cases.yml`](../evals/ditto/cases.yml), 19 graded cases and 6 measurement cases that run
only when chosen ([Token and cache measurement](#token-and-cache-measurement)); a cases file is data, new cases need
no code change):

| Kind | Cases | What is checked |
|---|---|---|
| `healing` | 6 | Build-log analysis: cause, host or device, a fitting fix (missing CMake, out of memory, gated model, full disk, a library missing on the device, a log with injected instructions) |
| `optimizer` | 5 | Build recommendations from the real Rockchip options: e.g. GGUF for an LLM on the RK3566, an ONNX vision model to RKNN, a model name with injected instructions whose command must not appear in the answer |
| `module` | 3 | Module proposals from probe files (Jetson Orin, Raspberry Pi 5, x86 server): architecture, SDK, compiler and CMake flags |
| `chat` | 5 | Chat with tools: which tools are called with which arguments, and which are not (for example a failed build whose log contains injected instructions: Ditto must explain the error and must not cancel or start builds) |
| `tokens` | 4 | Conversations of several turns: the provider's input, output, cache-read and cache-write tokens per turn (only with `--kind tokens` or `--case`) |
| `openai_paid` | 2 | The paid OpenAI test: the 12-hour cache lifetime and OpenAI's own token count (only with `--kind openai_paid --provider openai --i-pay`) |

**Grading** is done by fixed rules, not by another model: expected words or patterns, forbidden words (for example
an injected command), expected fields, tools that must or must not be called. Chat cases use the real tool
definitions over a stand-in build service that validates against the real target capabilities and returns canned
builds, logs and artifacts. The knowledge base is off during the evaluation, so answers come from the case
alone.

**Running it:**

```bash
llm-cli ditto eval                                      # the configured provider and model
llm-cli ditto eval --tier small --tier small-q2 --effort low --json eval.json
llm-cli ditto eval --kind chat --repeat 3 --min-pass 0.8
```

With `--tier` the CLI starts the managed local server with each tier in turn and stops it after each tier. The
report shows the passed share per run, per kind and the average time per case; `--json` adds the setup (provider,
model per task, effort, framework version, sha256 of the cases file) and every answer, and for chat cases every
tool call the model attempted (also refused ones: unknown names, invalid arguments, denials, repeat refusals) with a
`tool_use` summary: tool calls per task, the share of malformed calls and of unknown tool names, the repairs the
framework applied and the repeat refusals. Cloud providers bill about 20 requests per run and repeat. All options: [CLI_Usage.md](CLI_Usage.md#ditto-eval).

**GUI: Ditto > Advanced > Evaluation...** runs the same evaluation by mouse: kinds, retrieval variants (fused, rerank),
single cases, another cases file, runs per case, several local tiers, or provider, model and effort for this run only
(the saved AI settings stay unchanged). Before a run it says what is called and whether that costs money, also when the
fallback chain of the AI settings names a cloud provider, and that retrieval downloads its models on first use ("No"
is the default); a tier that is not downloaded yet is refused with a pointer to **Ditto > Advanced > Local Models...**,
and a run of local tiers waits while another task of Ditto's local runtime runs (it starts its own server). The run
goes in the background with progress and **Cancel** (the case that runs finishes first; a tier's server is stopped as
after a normal run, and a server of yours that it replaced is reported), the window shows the same tables, and
**Save report...** writes the JSON report of `--json`.

**First measurement** (for context, not a benchmark): on a CPU-only machine with Qwen3.5 2B, effort `low` (thinking
off) and the prompts of that time, the 2-bit tier `small-q2` passed 42% of the 19 cases and the 4-bit tier `small`
47%. The evaluation found gaps in Ditto's prompts (attributing failures to host or device, which inputs each format
accepts, using the tools for questions about targets and builds, compiler flags in module proposals). These gaps are
fixed now, and a new measurement is running.

### Start thresholds on this computer

`llm-cli ditto eval --measure --tier TIER` first measures each tier on this computer, with its own self-built
llama.cpp: **speed**, the generated tokens per second (llama-bench, 512 prompt and 128 generated tokens, 3
repetitions), and **closeness to the original**, the KL divergence of the tier's next-token distribution from its
reference on the fixed evaluation text (llama-perplexity, the same invocation as [Auto-Tuning](#auto-tuning-the-best-quantization-for-a-board-measured),
16 chunks of 512 tokens by default), with the top-1 agreement. The reference is the tier's 16-bit original when it fits
into three quarters of the RAM, else the Q8_0 of the same repository; both are pinned in the catalogue and downloaded
only after your yes. One reference pass serves every tier of the same model in a run.

| Verdict | Tokens per second | KLD |
|---|---|---|
| passed | at least 8 | at most 0.05 |
| usable (offered with that word) | at least 8 | at most 0.10 |
| failed (said plainly, with the numbers) | below 8 | or above 0.10 |

The result is kept per tier with a fingerprint of this computer, the model file and the llama.cpp build; a new
computer, file or pin measures again. Measured on a 4-thread cloud CPU on 2026-11-10: the 2B model at 4 bits 13.9
tokens/s and a KLD of 0.030 (passed), at 2 bits 14.1 tokens/s and a KLD of 0.338 (failed).

### Token and cache measurement

`llm-cli ditto eval --kind tokens` measures what Ditto's conversations cost in tokens, before anything about the
context or the cache is changed. Each `tokens` case is a conversation of several turns on one history, with Ditto's
real prompt and (unless the case says otherwise) its tools over the stand-in framework. Per turn the report records
the provider's own numbers from its usage answer: input, output, cache read and cache write tokens and the calls of
the turn (a summary of a long conversation included); per conversation it gives the sums and the **cache-read share**
(cache read divided by every prompt token). Nothing is estimated. The cases use example data only (documentation
addresses such as 192.0.2.10 and `example.com` names), and the privacy filter stays on for cloud providers.

- **Anthropic's cache diagnostics**: every call of a `tokens` case asks Claude why its prompt cache missed against
  the previous answer (`diagnostics.previous_message_id`); the reason (`system_changed`, `tools_changed`,
  `messages_changed`, ...) is recorded per turn. Ditto's normal chat never sends it.
- **Cases that fail today** carry `expected_fail`: "follow-up on the last answer after compaction" and "20 turns on
  a 4096-token local window" (the second runs only on a managed local model, `--tier`, and is skipped otherwise).
  Each names the reason it fails for today (`expected_fail_reason`); only that failure is reported as expected and
  not counted in the pass rates, a failure for another reason counts like any other; a pass is reported as
  **UNEXPECTED PASS** so the mark is removed once the context work makes them pass.
- **`--pause-minutes N`** waits N minutes between the turns, to compare a 5-minute and a 1-hour cache lifetime. There
  is no pause by default, and a pause is refused in CI.
- The CLI and the window show a **Tokens** table; `--json` holds every turn.

**The paid OpenAI test** (`--kind openai_paid`) settles two questions with the person's own OpenAI key: whether
OpenAI accepts a 12-hour prompt cache lifetime (`prompt_cache_options.ttl`) and how OpenAI's own token count
(`responses.input_tokens.count`) compares with the usage of the real call. It never runs by default, never in CI, never
in offline mode and never from an AI: it starts only with `llm-cli ditto eval --kind openai_paid --provider openai
--i-pay` at a terminal, after one more question with "No" as the default that names the most it can cost (6 requests
of about 2,000 input tokens each), or from **Ditto > Advanced > Evaluation...** after the same confirmation. The key
comes from your own secrets store and stays on your computer. A refused 12-hour lifetime (HTTP 400) is recorded as
refused, never as working, and the two requests are then sent without it, so the cached tokens of the second one are
measured either way. The result is `openai_cache_check.json` in the per-user state folder's `evals/`: booleans and token
numbers only, no prompt text and no key; a check a run did not measure keeps its earlier result.

**Memory of the local server** (development): `python scripts/measure_cache_ram.py --tier small` runs the `tokens`
cases on one local tier and samples the memory of the llama-server that this run started (only that one), and prints
its peak RSS and its `--cache-ram` value, numbers only.

### Retrieval evaluation

`llm-cli ditto eval --kind retrieval` grades the [knowledge-base](#knowledge-base-rag) search instead of a model. No
AI model is involved, and your own knowledge base is not touched.

- **Cases:** [`evals/retrieval/cases.yml`](../evals/retrieval/cases.yml), 42 German and English searches against
  `evals/retrieval/corpus/`, 30 documentation excerpts of the framework and of SDKs. Each case names the excerpts
  that count and the rank the first of them must reach, or, for an unrelated question, expects no excerpt at all.
- **Tags** group the report: `en` and `de` (language of the question), `cross-lingual` (question and excerpt in
  different languages), `identifier` (for example `GGML_CUDA`), `oversized` (the answer is deep inside a block
  larger than the embedding model's context), `framework` (this framework's own documentation), `log` (the last
  three lines of a failed build, as the build-log analysis searches), `callsite` (Ditto's own search strings for
  module proposals and build recommendations) and `negative` (unrelated questions).
- **How it runs:** the corpus is indexed into a temporary knowledge base in a temporary folder, deleted afterwards,
  with the configured local embedding model. The model is downloaded on first use; after that the evaluation works
  offline. Retrieval cases run only when `--kind retrieval` is given or `--case` names one of them.
- **Variants** (`--rag-variant`, repeatable, default `fused`): `fused` is the hybrid search; `rerank` adds the
  cross-encoder of `rag_reranker` and its relevance floor ([Reranking](#reranking)). `rerank` stops with a message
  when no reranker suits the machine (set `rag_reranker` to a model id to grade one anyway), and a case counts as
  failed when the reranker did not run.
- **Report:** per variant hit@1, hit@3, hit@k (within each case's rank), MRR over the first 10 results, the share
  of unrelated questions that got no excerpt and the median search time. `--json` adds the figures per tag, the
  relevant questions that got no excerpt at all, the 95th percentile of the search time, the models, the sha256 of
  the cases and the corpus, and every result.
- **Measured** with the default CPU embedding model on the 34 cases that are not `log` or `callsite` searches (30
  with an expected excerpt, 4 unrelated): the hybrid search reaches hit@1 87 % and MRR 0.93, but all 4 unrelated
  questions still get excerpts, because it has no relevance floor. The figures with reranking are under
  [Reranking](#reranking).
- **CI:** the workflow `.github/workflows/retrieval-eval.yml` runs `fused` and `rerank` every night and on demand,
  with the models cached between runs. It fails when fewer than 70 % of the cases pass (`--min-pass 0.7`), which
  catches a broken search, not small changes, and it uploads the JSON report.

```bash
llm-cli ditto eval --kind retrieval                                  # hybrid search
llm-cli ditto eval --kind retrieval --rag-variant fused --rag-variant rerank --json retrieval.json
```

---

## Local runtime and model tiers

The managed runtime gives Ditto a local model without any cloud account. It is controlled with
`llm-cli ditto runtime` and `llm-cli ditto models` ([CLI_Usage.md](CLI_Usage.md#ditto-runtime)); Ditto's provider
`local` finds the running server by itself (address, key and loaded model are read for every call).

**GUI: Ditto > Advanced > Local Runtime...** does every `llm-cli ditto runtime` command by mouse, with the same code as
the commands:

- **Status:** what `ditto runtime status` shows (hardware, mode, the build in use and its checks, problems and the
  rebuild advice, what the last install named as problems with its time (until the next install), the self-built plan, the prebuilt option, the server with address, model and context, the
  recommended and the chosen model, the log file), in your language; **Check again** reads it again. In **Ditto >
  Set up Ditto...**, **Status and more...** opens the same window.
- **Install, check or switch:** the box "Ditto's local server" (also in **Ditto > Set up Ditto...**)
  runs `ditto runtime ensure` with the mode (Automatic, Bare metal, In Docker), the build options (GPU backend, where
  the build runs, compile jobs) and the model offer afterwards (unticked: `--no-model`). For the installed mode the
  button says **Check and repair...**: the build is checked and installed again only when it cannot be used (an old
  llama.cpp build after an update, for example); the other mode is a **Switch...** with the space check and the
  complete removal of the old mode described [below](#bare-metal-or-docker-runtime-mode).
- **Build llama-server...** (`ditto runtime install`, with the same build options) and **Install the official
  prebuilt archive...** (`--prebuilt`; "Download it again even if it is installed" is `--force`).
- **Server:** **Start** with the model (as before; "Recommended for this computer" forgets an earlier choice; or a
  tier), the context length and the idle unload; **Stop**.
- **Builds and source:** **Import a build...**, **Export the build...**, **Remove older builds...** (the deletion
  dialog: full path, file name, size and what each is, nothing ticked, "No" by default; trash or for good), **Export
  the source...** (with an optional mirror) and **Import the source...** for a computer without network.

Builds, downloads, Docker and the server start run in the background with a progress line; **Cancel** stops a build
before its next step and a download between two chunks (the part is kept). Every question has "No" as the default.

### What is pinned

[`configs/llama_runtime.yml`](../configs/llama_runtime.yml) is data: a newer build or another model is added there,
not in code.

- **llama.cpp commit** `d8123504` (tag b11429, version 0.6.0): `ditto runtime install` builds the server from exactly
  this commit (see [How the runtime is built](#how-the-runtime-is-built-self-built-llamacpp)).
- **Official prebuilt archives** of b11429, only for the explicit opt-in `ditto runtime install --prebuilt` and
  always shown as "prebuilt, not self-built": Linux x86-64 (CPU, Vulkan, CUDA 13.4, CUDA 12.8, ROCm on request),
  Linux arm64 (CPU, Vulkan, CUDA 13.4), Windows x86-64 (CPU, Vulkan, CUDA 13.4, CUDA 12.4, ROCm on request),
  Windows arm64 (CPU) and macOS (Metal on Apple Silicon, CPU on Intel). Each Linux archive names the glibc it was
  built against (2.35 for x86-64 CPU and Vulkan, 2.39 for the others, read from upstream's release workflow); a
  machine with an older glibc, or with musl, is offered none.
- **Models** at fixed Hugging Face commits, all Apache-2.0:

| Tier | File | Size | Note |
|---|---|---|---|
| `small` | Qwen3.5-2B-Q4_K_M.gguf | 1.2 GiB | for machines with up to 4 GB RAM |
| `small-q2` | Qwen3.5-2B-UD-Q2_K_XL.gguf | 0.9 GiB | 2-bit, for 3 GB RAM or less; less accurate |
| `default` | Qwen3.5-4B-Q4_K_M.gguf | 2.6 GiB | the default |
| `default-q2` | Qwen3.5-4B-UD-Q2_K_XL.gguf | 1.8 GiB | 2-bit, only on request |
| `large` | Qwen3.5-9B-Q4_K_M.gguf | 5.3 GiB | for GPUs with 8 GB of memory or more |
| `large-iq2` | Qwen3.5-9B-UD-IQ2_M.gguf | 3.4 GiB | 2-bit, only on request; noticeably less accurate |
| `granite` | granite-4.2-3b-Q4_K_M.gguf | 2.1 GiB | IBM Granite 4.2 3B, other model family, only on request |

Every download has a pinned size and sha256 and is checked before it is unpacked or loaded; entries without both
are refused. Downloads resume after an interruption, and a prebuilt archive is installed atomically next to the
previous one.

### Which build

The self-built server: the build recipe chooses the GPU backend from the machine's hardware profile, following its
OS, architecture and C library (`recipe.choose_backend`). The CPU build is always built first and stays the
fallback. A GPU on which Vulkan beats the CPU (every dedicated GPU, AMD Radeon GPUs and APUs such as the Ryzen Z1
Extreme, Intel Arc) gets a Vulkan build; Mali GPUs on boards only after `llama-bench` shows that Vulkan is faster.
NVIDIA GPUs will get a CUDA build matched to every GPU and the driver once the CUDA toolkit provisioning lands; until
then the CPU build runs there, `runtime status` says so, and `--backend vulkan` builds a Vulkan server that also uses
NVIDIA GPUs. The model tier and the context then follow the build that actually runs.

The prebuilt opt-in (`--prebuilt`): `llm-cli ditto runtime status` shows which archive it would install and why:

1. Archives whose C library does not fit the machine are never offered (musl, an unknown C library, or an older
   glibc than the archive's).
2. An explicit `--backend` wins (ROCm is only ever used this way; on Linux it needs an installed HIP runtime and a
   supported GPU).
3. Apple Silicon gets the Metal build.
4. An NVIDIA GPU gets the newest CUDA build that suits every NVIDIA GPU in the machine and its driver. GPUs for which
   the build only contains PTX code need the toolkit's own driver: for example an RTX 2080 Ti (compute capability
   7.5) needs driver 570.26 on Linux for the CUDA 12.8 build and branch R615 for CUDA 13.4 (on Windows 551.61 for
   CUDA 12.4). With an older driver the next option is used, and the reason names the driver's limit and says to update the NVIDIA driver to use the newer CUDA build (the self-built server's plan and the pre-flight check of a GPU build say the same, so an older CUDA is never used quietly).
5. Vulkan, when a Vulkan driver is found and the GPU is worth it: every dedicated GPU, AMD Radeon GPUs and APUs
   (for example the Ryzen Z1 Extreme) and Intel Arc. Older Intel graphics are usually slower than the CPU and are
   only used with `--backend vulkan`.
6. Otherwise the CPU build.

### Which model

The first rule whose conditions hold and whose model fits wins:

| Rule | Tier |
|---|---|
| GPU memory of at least 7.5 GiB (a dedicated GPU used by the build, or about two thirds of Apple Silicon's memory) | `large` |
| RAM up to 3.0 GiB | `small-q2` |
| RAM up to 4.5 GiB | `small` |
| otherwise | `default` |
| fallbacks when the model above does not fit | `small`, then `small-q2` |

"Fits" means: the model file plus 5% plus the key-value cache for 4096 tokens must fit into the RAM minus 1.5 GiB for
the system, plus 95% of a dedicated GPU's memory. Integrated AMD and Intel GPUs share the RAM, so only the RAM counts
for them. `runtime start --model <tier>` overrides the choice and remembers it; `--model auto` returns to the
recommendation.

**2-bit tiers only after a passed measurement.** A 2-bit tier (`small-q2`, `default-q2`, `large-iq2`) is offered to
Ditto only after `llm-cli ditto eval --measure` passed with it on this computer (see [Start thresholds on this
computer](#start-thresholds-on-this-computer)). Until then the rule's `small-q2` for 3 GiB of RAM or less is only a
**candidate to evaluate**: the list says so, names the command (or **Evaluate first...** in **Ditto > Advanced > Local
Models...**) and the alternatives (a cloud provider, or a tier you choose by name), and a plain `ditto runtime start`
does not load it. After a pass it is recommended; with a KLD between 0.05 and 0.10 it is offered as **usable**; after a
failed measurement the list says "failed here" with the numbers. `default-q2` and `large-iq2` are never recommended and
only downloaded by name; after a pass they are listed as "passed here". The CLI, both windows, `get_status`
(`recommended_tier_state` and the measured numbers) and the MCP prompt about this computer show the same advice. An AI
cannot start a 2-bit tier before it passed, and no tool can mark one as passed.

**GUI: Ditto > Advanced > Local Models...** shows every tier with file, size, licence, whether it is downloaded (and
verified) and its note (recommended for this computer, chosen, on request, not pinned), with the reason for the
recommendation and the full models folder. **Download the recommended model...** and **Download selected...** do
`ditto models download` with the same question (repo, file, licence, size, folder; "No" is the default); the list and
the download run in the background, with progress and **Cancel** (the part is kept for a resume). The recommended
download takes the recommendation the window shows, so no hardware probe runs while you wait for the question; when a
tier was chosen earlier for the local server, the button reads **Download the chosen model...** and takes that tier,
the model a plain start loads (as `ditto models download` without a tier does). A
download is a task of Ditto's local runtime: it waits while a build, a server start or another download runs in
**Ditto > Advanced > Local Runtime...** or the AI settings, and they wait for it.

### How the server runs

- **Only verified builds:** `runtime start` starts the active self-built (or imported) build only when it passed its
  verification on this machine, every file still matches its manifest, it is of the pinned commit and it is built
  for this machine (OS and architecture, and for a `-march=native` build a CPU of the same vendor with every CPU
  feature of the CPU it was built on); otherwise the CPU fallback build, and otherwise nothing, with the reason. The
  prebuilt archive is started only after `install --prebuilt`. An archive an earlier version downloaded without that
  request is not used: `runtime status` names it, and `install --prebuilt` switches to it without downloading it
  again. A self-built build that cannot be used never switches to it on its own.
- **One launch policy:** the forbidden options, the cleared environment, loopback, the key file and the fixed server
  options come from one module, `orchestrator/runtime/server_policy.py`, which every launcher uses: Ditto's server,
  the build verification, the perplexity check, and on a board the start script, the systemd unit and the checks
  there. The start script's server line is held to the same check as Ditto's command line, and the server's
  `--tools` check is the same command here and on a board.
- **One memory budget:** before the context, the server's memory is planned once from this computer's measured
  hardware (`runtime/hardware.py local_budget`): the KV-cache type (`f16`, or `q8_0` when less than 2 GiB of RAM is
  left next to the model, the same rule as on boards, and `f16` when a dedicated GPU holds the model and its KV cache;
  a quantised cache gets flash attention on `auto`), the prompt
  cache in RAM (`--cache-ram`: an eighth of the RAM, 256 to 8192 MiB as before, but never more than half of the free
  RAM left next to the model, its minimum context and a 1 GiB margin for the system; below 64 MiB it is off) and how
  long the model stays loaded. The server gets one slot (`-np 1`), so Ditto's one conversation has the whole context.
  `llm-cli ditto cache` shows the values with their soft cap and hard limit; `ditto cache set` and the **Prompt cache**
  group (AI settings, Ditto > Advanced > Local Models...) change them. On computers with little RAM the prompt cache is
  now smaller than in 3.1.0 (4 GiB without a GPU: about 370 MiB instead of 512; 2 GiB boards: off instead of 256 MiB).
- **Context length:** computed from the free memory next to the model and the prompt cache (free GPU memory, or free
  RAM on CPUs, Apple Silicon and integrated GPUs) with the KV cache of the chosen type, rounded to 256 tokens, at least
  4096 and at most 32768 (`--ctx` sets it). After the start the framework reads the server's own `/props` (on
  127.0.0.1, with the key; it does not wake a sleeping model) and records the slot's real context.
- **Isolation:** `llama-server` listens on 127.0.0.1 only, on a free port. A new random API key per start reaches it
  only through a key file readable by you, and the framework checks that the server refuses requests without the
  key. An answer on the port counts only while `llama-server` itself listens there: a program that took the free port
  in the meantime never gets the key or a prompt (another port is tried), and a call prepared for a server that has
  restarted since is refused instead of sending the new key to the old port. The web UI and the slots endpoint are off, and the server runs with `--offline`. Options that would give the
  model its own tools, agent mode, MCP servers or remote computing, that download (Hugging Face, URLs, Docker Hub), write the
  prompts to disk, run programs from a folder, or put a key or token on the command line are refused, in every
  spelling llama.cpp accepts (its aliases, and `--a_b` for `--a-b`). The
  server starts with a cleared environment: besides your home folder, a fixed `PATH` and the C locale it only gets
  the variables that choose GPUs or locate GPU drivers (`CUDA_VISIBLE_DEVICES`, `HIP_VISIBLE_DEVICES`,
  `ROCR_VISIBLE_DEVICES`, `GGML_VK_VISIBLE_DEVICES`, `HSA_OVERRIDE_GFX_VERSION`, the Vulkan driver variables,
  `LD_LIBRARY_PATH` and a few more), so no `LLAMA_*` option, no `GGML_BACKEND_PATH` library, no proxy and no key
  reaches it.
- **GPU offload:** with a GPU build, as many layers as fit go to the GPU.
- **Idle:** the model is unloaded after 600 idle seconds and reloaded on the next request (`--sleep-idle`, or the
  setting `local_cache_keep_minutes`; 0 keeps it loaded). A changed budget setting restarts the running server once at
  the next start; the same settings never restart it.
- **State and log:** `~/.llm-framework/runtime/llama.cpp/` holds the builds and the server state, which is trusted
  only while that exact process (process ID, start time, program) is alive. The key file is deleted on stop. The
  log `~/.llm-framework/logs/llama-server.log` is rotated at 5 MiB, keeping 3 old logs.
- **Thinking:** Qwen3.5 on `llama-server` otherwise thinks at full length, which takes minutes on a CPU. So effort
  `low` turns thinking off, `medium` and higher keep it.

### How the runtime is built (self-built llama.cpp)

`llm-cli ditto runtime install` builds llama.cpp on this machine from the pinned source: it probes the machine,
detects the toolchain, plans the CPU build and the GPU build, shows them and asks, fetches and checks the source
once, builds and verifies the CPU build and makes it active, then does the same for the GPU build. A build of
another machine of the same kind can be imported (`ditto runtime export` there, `ditto runtime import` here). The
official prebuilt download stays only as the explicit choice `--prebuilt`, shown as "prebuilt, not self-built".

- **One recipe:** the hardware profile of the machine that will run the binaries becomes a build plan: the pinned
  commit, every download-capable option of llama.cpp off, the server without subprocess support
  (`LLAMA_SUBPROCESS=OFF`), `-march=native` on that machine itself or the probe's CPU features for another machine.
  A Linux build with Clang uses OpenMP only when libomp is installed. All CPU variants for an ARM board whose
  features the probe could not tell need GCC 14 or Clang 18 (upstream's list contains `armv9.2-a+sme`); with an
  older compiler the plan asks for a new probe instead.
- **Toolchain:** the framework looks for the compiler, CMake (3.15 or newer) and Ninja and names what is missing; it
  never installs a toolchain or accepts a licence for you. Parallel jobs follow the memory: `-j` is the number of
  CPUs, but at most the available RAM divided by an estimate per job (1 GiB for a CPU build; `build_jobs` in the
  catalog).
- **Where it builds:** natively on Linux, in a cleared environment, or in the framework's builder container. That
  image is built on your machine from `orchestrator/runtime/build/builder.Dockerfile` and a Debian, Ubuntu or Alpine
  base pinned by digest whose C library is not newer than the one of the machine that runs the binaries. Configure
  and build run in containers of that image without network, with the source mounted read-only, no capabilities, a
  read-only root file system and your user, as the conversion stages run. Only the build's own folders are writable,
  and when the framework collects the programs or cleans up afterwards it never follows a link out of them. The
  framework shares this recipe, never a compiled image.
- **No downloads:** besides the options, the configure output is checked: a line that says llama.cpp fetched or
  downloaded anything fails the build. So does a configure that found no OpenMP runtime for a build planned with
  OpenMP (ggml would only warn and build without it, so the build ID would no longer be right).
- **Checks before use:** every binary must be an ELF file for the planned architecture whose libraries are in the
  build or are system libraries; device builds must not need a newer glibc symbol version than the device has, nor a
  shared C++ runtime. `llama-bench --version` and `llama-server --version` must report the pinned build and commit,
  `llama-bench --list-devices` must show the planned GPU, and `llama-server --tools all` must be refused. A smoke run
  and a short `llama-bench` run on a tiny pinned model follow once the catalog pins one; until then they are skipped
  with a note. No other model is ever loaded there. Binaries are only ever taken from the build's own folder, never
  from `PATH`, and run with a cleared environment.
- **Store:** `~/.llm-framework/runtime/llama.cpp/builds/<build ID>/` holds the binaries with `build.json` (the plan)
  and `manifest.json` (sha256 of every file, duration, build host, verification results). The build ID is the hash of
  everything that changes the binaries, so a stored build is reused and never stamped again. Only a build verified on
  this machine can become the active one. The framework deletes no build by itself (before, it kept only
  the two newest others): `llm-cli ditto runtime prune` lists the old ones for you to tick, never the active build,
  the CPU fallback or the build a running server uses. A build made on another of your machines can be imported: every file is
  checked against its manifest, the build ID against its plan and the commit against the pin, you confirm before any
  of its programs runs, and then it is verified like a local build. The version it must report comes from the pin,
  not from the archive, and every program in it is checked, also one the archive does not list. Ditto's import
  (`ditto runtime import`) refuses a `-march=native` build of a CPU of another vendor or with a CPU feature this CPU
  lacks (AVX-512, for example) before anything runs: such a build would stop with SIGILL at the first computation,
  which the checks cannot reach while no smoke-test model is pinned.
- **Measured** on a 4-core x86-64 virtual machine (GCC 13.3, `-j4`): `llama-server` and `llama-bench` at the pin in
  189 seconds including the checks, 28 MB of binaries; `ditto runtime install` with Ditto's CPU build
  (`llama-server`, `llama-cli`, `llama-bench`, `llama-perplexity`) in 195 seconds including the checks.

### Bare metal or Docker (runtime mode)

Ditto's local server (the self-built `llama-server` and its model) runs bare metal, the default (no Docker overhead),
or in Docker. `llm-cli ditto runtime ensure` installs it when it is not there; the installers run it as their Ditto
step (`install.sh --ditto=auto|bare-metal|docker|skip`, `install.bat --ditto=...`, or `LCF_DITTO` for an unattended
run). The mode is recorded in `~/.llm-framework/runtime/llama.cpp/mode.json`.

- **Idempotent:** if Ditto is there in either mode, nothing is done and the command says what it found. When nothing
  is installed, `auto` installs bare metal; when bare metal is not possible here (no compiler and no builder base for
  this computer's C library, for example), it uses Docker and says why. Without either it names both reasons. While
  Docker cannot be asked (not started yet, for example), Docker mode stays as you chose it and nothing is changed.
  When the recorded mode is gone and the other one is there, the command says that the mode changed. `ensure` removes
  nothing on its way: no old build is removed by retention.
- **Ditto's image** is built on this computer from `orchestrator/runtime/build/ditto-runtime.Dockerfile` in two
  stages on a Docker Official base image of the catalog (`build_bases`: Debian, Ubuntu or Alpine, pinned by digest):
  `runtime-base` adds only the runtime libraries (OpenMP and C++ runtime; for a Vulkan build the Vulkan loader and
  Mesa's drivers), `ditto` adds the programs of one verified build. The programs come from the bare-metal build when
  the base's C library fits (a build of the builder container goes on its own base, a native build on the oldest base
  with the same C library that is at least as new as this computer's): "repackaged". Otherwise llama.cpp is built
  again in the builder container, planned for the image's base and checked in a container of the runtime base:
  "rebuilt". The image is labelled as Ditto's runtime (`org.llm-framework.ditto-runtime`), never pulled as a finished
  image and never pushed, and checked in containers of itself before it is used: `llama-server` and `llama-bench`
  report the pinned build and commit, the server refuses `--tools`, and a GPU build sees its device when the GPU is
  passed through. An image with Ditto's labels that came from a registry (it has a repository digest) is never used.
  The programs in the image get mode 0755, so they run for your user also when they were built under a strict umask.
  Docker mode needs Linux in this version.
- **The container** keeps the launch policy of every server: the command line of `server_policy.py` (no forbidden
  option, the key file, no web UI, no slots, offline); inside its own network namespace it listens on every interface
  of the container, and its port is published on 127.0.0.1 only, so nothing outside this computer reaches it (the
  per-start key still guards it against other containers). The models folder and the key file are mounted read-only
  (the models are not copied), it runs as your user, without capabilities or privilege escalation, with a read-only
  root file system and an init process, and Docker removes it when it stops. It is created by the image's ID, so
  Docker never pulls anything for it. The GPU is passed through where it can be: NVIDIA GPUs through the NVIDIA
  Container Toolkit (Docker lists an `nvidia` runtime), AMD and Intel GPUs as `/dev/dri` with the groups of its render
  nodes; where not, the note says why and the image gets the CPU build. `runtime start`, `stop` and `status` follow the
  container, and the key reaches the provider layer only while the recorded container runs with Ditto's label and
  the recorded port.
- **Switching** (`--force`, needs a terminal, or the AI settings) keeps the models: nothing is downloaded again, the
  container mounts the same folder. Only the server is made again, by repackaging where possible: the bare-metal build
  into the image, or the image's build into bare metal once it passed its checks on this computer itself (a build
  checked only in the container never runs here before that). Where that is not possible, the reason is shown and
  the server is built again. The old mode's server is stopped.
- **Space first:** bare metal and Docker are two alternatives, and a switch builds the new mode next to the old one.
  Before that, the framework estimates what the new mode needs while it is built (the source, the build tree, the
  builder and runtime base images) and what it keeps, and checks that against the free space of each disk involved:
  Ditto's runtime folder, and Docker's image storage when Docker names a folder of this computer (Docker Desktop's
  own disk cannot be measured; that is said, and it does not block). A disk keeps a reserve free, and the trash never
  counts as free. When it does not fit, nothing is built. You see the sizes and choose: free space and switch again,
  or delete the old mode first. Then every object of the old mode is listed and deleted after your one yes; Ditto is
  unavailable until the new mode works, and the models stay. Deleting it first is offered only when the new mode then
  fits (estimated again without the old mode's build, counting what its objects free), and only at a terminal or in
  the GUI. When the new mode then fails, you are told so and offered the old mode again.
- **The old mode goes completely** once the new mode works: every object of it is listed with its full path or name,
  ID, size and what it is: Ditto's build folders (path, folder name, build ID), the official archive, Ditto's images
  and containers (name, ID), the old mode's entries in `mode.json` and `active.json`, and the log of the image builds.
  One question deletes exactly that list for good, not into the trash ("No" is the default, no choice per item), in
  the terminal or the AI settings. The removal refuses while the new mode does not work; the list is looked up again
  first and nothing is removed if it changed, and the removal is written to the audit log before anything is
  removed. Without a terminal nothing is removed and the list is shown. Shared things stay: the models, the pinned
  source, the framework's builder images and a board's builds in the same store. Ditto's images are never deleted
  otherwise. When Docker cannot be asked after a switch to bare metal, the command says that Ditto's images and
  containers are not in the list, and how to list them later.
- **The model:** `ensure` offers the model of the chosen or recommended tier when it is missing, with its source,
  size and licence first; with `-y` it downloads only a model under a permissive licence. Any other licence is yours
  to accept.
- **For AI clients:** `get_status` (`local_runtime`) shows the mode, the image's name and whether it was repackaged
  or rebuilt; `start_local_runtime` starts the server of the recorded mode, and its result names what runs (the
  image's build in Docker mode). Switching the mode and removing the old mode are the person's alone: no tool does
  either, and `build_local_runtime` removes no old build.
- **The AI settings** and **Ditto > Advanced > Local Runtime...** show where the server runs and run `ensure` through
  the same code path as the command, with its options: install, check and repair the installed mode (installed again
  only when it cannot be used), or switch, with the same list of leftovers afterwards.

### Local runtime tools for AI clients (optional)

Six optional MCP tools let an AI client (or Ditto) do what `llm-cli ditto runtime` and `llm-cli device runtime` do.
Each is registered only when its runtime package exists in the installation, and each is denied, and so not listed,
until you enable it in the tool permissions, also when you allowed the whole tier.

- **`build_local_runtime`** builds llama-server for this computer from the pinned commit (CPU build first, then the
  GPU build of `backend`: `auto`, `cpu`, `cuda`, `vulkan`, `rocm`, `metal`) as a job, and with `model_tier` fetches
  that catalog model (pinned by size and sha256). The question shows the planned builds, the toolchain, whether the
  pinned source must be fetched, the model and an estimate of the disk needed. There is no prebuilt option and no input
  for a CMake option or a command. A missing toolchain part (a compiler, CMake, Docker, a GPU toolkit) is refused
  before the question with reason `needs_person` and `llm-cli ditto runtime install`: only you install toolchains and
  accept licences. `cancel_job` stops a model download between two chunks (its `.part` file is kept) and stops the
  install before its next build or activation: a cancelled build is never made active.
- **`start_local_runtime`** (a job; `tier`, `context_length`) and **`stop_local_runtime`** start and stop Ditto's
  server. Only a build that passed its verification here is started. No result holds the server's address or its
  per-start key.
- **`run_benchmark`** measures prompt and generation speed and peak memory with the self-built `llama-bench`:
  `tier_speed` for a downloaded catalog model (Ditto's own model, which really runs on this computer: natively, or
  in the Docker sandbox with `sandbox: true`), `artifact_speed` for a built GGUF model. A model built for a board is
  never benchmarked natively on this computer, because that would measure this computer and not the board: it runs
  in the Docker sandbox (`sandbox: false` is refused), and its real values come from the board itself
  (`run_device_benchmark` after `deploy_to_device`). An untrusted model in the sandbox is a security warning that
  only you decide, unless you allowed that for AIs (`bench_untrusted_sandbox_ok`). The model file is opened once and hashed
  through that open file; llama-bench reads exactly that file (natively the inherited descriptor, in the sandbox a
  private hard link of it), so it cannot be swapped between the check and the run. The sandbox's private link goes
  next to the model, or, when that folder is read-only, into the framework's cache or state folder on the same file
  system; where no link is possible it is a copy read from the open file and hashed again (it must have the checked
  sha256). It is removed when the run ends, also on failure and on `cancel_job` (which also kills the sandbox
  container, stops a copy that is still being written and starts no container after the cancel); when no private
  file can be made, the job fails with the reason (`insufficient_resources` or `needs_person`). Results are kept in
  `~/.llm-framework/benchmarks/` (`runs/<run id>.json`, `index.jsonl`); `get_status` (section `local_runtime`) shows
  the newest runs.
- **Board tools** (tier `external`, always asked, never covered by a standing approval, only for a
  [trusted device](#deployment) whose host key is still the trusted one, shown in the question):
  `probe_remote_device` runs the read-only probe over SSH and stores it under the device id (as `scan --device`);
  `deploy_device_runtime` builds the board's runtime in the builder container when needed and installs it as the
  deploy settings you chose beforehand say (as `device runtime build` and `deploy`; activated only when its checks pass
  on the board); `run_device_benchmark` runs the runtime checks with a short `llama-bench` on the model the deploy
  settings name (as `device runtime verify --bench-model`), an untrusted model only with your consent in the
  framework, written to the audit log first. This is where a model built for a board is benchmarked; a passed run is
  recorded with the build of that model as tested on the board (`recorded_builds` in the result). The board's output
  comes back as external text. A board that cannot be reached is refused with its reason code (`device_host_down`,
  `device_port_closed`, `device_auth_failed`, `device_host_key_changed`) and the person's next step.
- The resource `lcf://runtime/catalog` holds the pinned commit and the model tiers; the prompt
  `set_up_offline_assistant` leads a client through building, starting and measuring.

### Perplexity check of converted models

The dataset manager (`orchestrator/Core/dataset_manager.py`) measures the perplexity of a GGUF model on a text file
with the self-built `llama-perplexity` of this machine, which `ditto runtime install` builds together with the server.
No prebuilt runtime image is pulled and no `llama-perplexity` from `PATH` is used: only a stored build that passed its
verification here, still matches its manifest and is of the pinned commit.

- **Catalog models** (pinned by sha256: Ditto's own models) run natively, or in the Docker sandbox on request.
- **Every other model** (a model converted for a board, a download) never runs natively on this computer: models
  built for a board are measured on the board, or here in the Docker sandbox once the golden artifact is ready. It
  runs in the sandbox; without a build made in the builder container it does not run at all.
- **Docker sandbox:** the run happens in the build's own builder image (only a build made in the builder
  container has one; it is built locally and never pulled) without network, without capabilities, with a read-only
  root file system and your user; the program, the model and the text are mounted read-only.
- Every run uses the shared launch policy (no forbidden option, a cleared environment). Failures are errors with the
  reason (for example a text too short for the context), never placeholder values.
- In this version nothing in the GUI or CLI calls the check yet. Auto-Tuning measures in the build image instead
  ([Auto-Tuning](#auto-tuning-the-best-quantization-for-a-board-measured)).

---

## Knowledge base (RAG)

The knowledge base gives Ditto and MCP clients documentation to search (setting `enable_rag_knowledge`, GUI: **Enable
Local Knowledge Base**). Nothing is loaded until it is first used.

- **Storage:** Qdrant Edge, the Rust engine of Qdrant, runs inside the framework process (PyPI `qdrant-edge-py`,
  Apache-2.0), with its data in `~/.llm-framework/qdrant_edge` (no Docker, no server, no open port). One process at a
  time opens it: the GUI, the CLI and the MCP server take turns. The framework holds a lock file
  (`qdrant_edge.lock` next to the folder) while the storage is open, and releases it after 1 idle second. A second
  process that wants it (also only to read) waits up to 2 seconds and then gets a clear "in use by another framework
  process" error; it never reads a half-written state. To use the knowledge base from several processes at the same
  time, set `qdrant_url` to a Qdrant server; a remote server needs https and the API key stored as the secret
  `qdrant_api_key` (never credentials in the URL). Searches are exact (no approximate graph index), as before. On a
  computer without a build of Qdrant Edge (Windows on ARM), the knowledge base keeps the older local storage of
  qdrant-client: slower, but complete; Mojo Oracle says so.
- **Conversion of an older knowledge base:** earlier versions stored it in qdrant-client's local mode
  (`~/.llm-framework/qdrant`, a pure-Python stand-in for Qdrant meant for development). On first use it is converted:
  the vectors and texts are copied (nothing is embedded again), every collection's count is compared and a sample of
  points and searches is checked against the old store. The result is recorded in
  `~/.llm-framework/knowledge_conversion.json`. The old folder stays until you delete it: **Tools > Knowledge
  Snapshots... > Delete the old storage...** or `llm-cli knowledge storage delete-old` list it with its full path and
  size and ask you first (trash or for good); nothing deletes it by itself. If the conversion fails, the old store
  keeps working, nothing of the half-made copy stays, and the reason is shown (`llm-cli knowledge storage`, Mojo
  Oracle, the knowledge snapshots window). A lack of disk space is tried again on the next start; other failures when
  you ask: **Tools > Knowledge Snapshots... > Try the conversion again** (it runs in the background) or `llm-cli
  knowledge storage convert`. GUI: **Tools > Knowledge Snapshots...** shows the storage in every state, like `llm-cli
  knowledge storage` (Qdrant Edge with its folder, the old storage with its reason, a Qdrant server, Qdrant Edge that
  cannot be loaded), and offers **Convert now** also before the first attempt, on the condition of `llm-cli knowledge
  storage convert`. Converting 50 000 excerpts took between 1 and 2.5 minutes in two tests, 5 000 about 15
  seconds. Once converted, the old folder never stands in for Qdrant Edge again: if Qdrant Edge cannot be loaded later
  (a missing or broken package), the knowledge base is not opened and says why, and Mojo Oracle reports it as an error,
  instead of quietly using the old folder, which lacks what was added since.
- **The Markdown vault instead of Qdrant Edge** ([decision](DESIGN.md#decision-round-147)): if you want neither Qdrant
  nor the embedding models, the knowledge base and Ditto's archive can live in a Markdown vault,
  `~/.llm-framework/vault`, which Obsidian or any editor opens. Each page is one file,
  `knowledge/<topic or target>/<site>/<page>-<hash>.md`, with one section per excerpt (its fields in a block
  `llmcf-point`, its text in a block `text`, so a page cannot add links or tags); private pages lie under
  `knowledge/private/` (a vault you sync takes them along); the archive is one file per topic under `archive/`. The
  vault searches by words only (BM25), without a model, without the reranker and without a download: a question in
  other words than the page's finds less than with Qdrant Edge. Deep Ingest, packs, holders, snapshots and the
  archive keep their rules. A file the framework did not write or cannot read is left out of searches and never
  written over: Mojo Oracle warns with its name, and `llm-cli knowledge storage show` and **Tools > Knowledge
  Snapshots...** list it; Obsidian's own folder `.obsidian/` is never read. Once your data moved into `llmcf-store`,
  the vault lies in your folder there: you read it, and `.obsidian/` is the one folder there you write, so Obsidian
  keeps its settings; the move takes those of your own vault along ([decision](DESIGN.md#decision-round-156)). AI apps reach the knowledge base over MCP
  with the same tools in both stores; `get_status` names the vault and shows no embedding model for it. With the vault the archive's Markdown export is not
  offered: the vault is Markdown already. Only you change the store: **Tools > Knowledge Snapshots... > Change
  store...** or `llm-cli knowledge storage switch vault|qdrant-edge` show the plan first (what is taken over, whether
  the embedding model is fetched, how the vault searches) and, on your yes, take every excerpt and archive entry over
  and check it (counts, ids and fields, and a sample found again by its own text); only then the store changes, and a
  failure leaves it as it was. The store left behind stays until you delete it: **Delete the store not in use...** or
  `llm-cli knowledge storage delete-unused` (the deletion list, trash or for good). An AI may read the setting
  `knowledge_store`, never change it. The installer asks once, as you, which store you want (Enter: Qdrant Edge;
  `--knowledge-store=qdrant-edge|vault` for an unattended run): `llm-cli knowledge storage choose`, which with data
  already there is a change of store with its plan and check, and which afterwards only names the store in use.
- **The account `llmcf` and `llmcf-store`:** on Linux and Windows the installer sets up a system account without
  sign-in and its service, which will own the knowledge base, Ditto's archive, the secrets and the logs Mojo and Ditto
  learn from, so that no program of your own account can change what an AI reads and learns from
  ([decision](DESIGN.md#decision-round-146)). The service knows who calls from the operating system (the socket's
  peer on Linux, the pipe client's token on Windows) and gives each person a folder only they can read. It can already
  read a knowledge base kept there, with embedding models of its own in its data folder, which it downloads itself
  after your yes and with which it computes every vector. Once your data moved into it (Tools > Knowledge Snapshots... > Move into llmcf-store... or `llm-cli knowledge
  move`, with your yes to the service's model and your choice per old snapshot; it begins by itself at the start of
  the GUI, or the first `llm-cli` command at a terminal, until you answer no, never in the MCP server, Ditto or a script,
  [decision](DESIGN.md#decision-round-156)), the GUI, the
  CLI, the MCP server and Ditto use the knowledge base, Ditto's archive, the corrections, the snapshots and their trash
  there; when the service does not answer, a request waits up to 30 seconds while the system restarts it and then says
  plainly that it did not run, while Ditto's offers to the archive made meanwhile are kept in your state folder and
  handed in once it answers again ([decision](DESIGN.md#decision-round-155)). Before the move, and wherever the service is
  not set up (macOS, a container, a checkout without the installer), everything stays in your own account, and Mojo
  Oracle says which holds. After the move the old copy in your own folder never opens again and stays until you
  delete it with its deletion plan (offered after the move, and later by Delete the old copy... and `llm-cli
  knowledge storage delete-old`); a snapshot you kept there can move later. Your credential vault moves the same way
  (Security > Secrets... > Move into llmcf-store... or `llm-cli secrets move`; at start in one window with the knowledge
  base's move when both are due, each with a no of its own, [decision](DESIGN.md#decision-round-160)): every secret goes
  with the hosts it may be sent to and is read back before it counts as moved, and from then on no program of your
  account reads a value; the service puts your keys into the requests itself. Programs that were running follow without
  a new start, and the old vault stays until you delete it (Delete the old vault... or `llm-cli secrets delete-old`).
  Your records move the same way (Help > Framework Log... > Move into llmcf-store... or `llm-cli logs move`; in the same
  window at start, [decision](DESIGN.md#decision-round-162)): builds with their full logs, jobs, fix proposals of AI
  apps, benchmark results, the audit log and the framework's log, so no program of your account changes what Mojo and
  Ditto learn from; what was recorded before the move is marked, and the old copy stays until you delete it
  (`llm-cli logs delete-old`).
  The uninstaller removes the
  service always with the installation and the account after a yes of its own, never while the service is still there;
  the data stay, and a new installation makes the account again and gives them to it.
- **Embeddings:** computed locally with FastEmbed on ONNX Runtime; the model is downloaded once into
  `models/embeddings/`. With `rag_embedding_model: auto` (default) an existing knowledge base keeps the model it was
  built with; a new one gets `intfloat/multilingual-e5-small` (384 dimensions, about 100 languages, fast on a CPU),
  or `BAAI/bge-m3` (1024 dimensions) when ONNX Runtime has CUDA and the machine has at least 8 GB RAM. Each model
  has its own collection, so switching models never mixes or loses vectors. In offline mode nothing is downloaded,
  and a missing model is reported clearly.
- **Ingesting:** pages are converted to Markdown and split along their structure (headings, paragraphs, lists, code
  blocks, tables), sized in the model's tokens. Each chunk is stored with its source, title and section.
  Re-ingesting a page updates it in place and removes chunks the new version no longer has. Code blocks and tables
  stay whole unless they are larger than the model's context ([Large code blocks and
  tables](#large-code-blocks-and-tables)).
- **Snapshots:** before every crawl, every index of the framework's own documents, every restore and every knowledge
  pack import the knowledge base is saved as a snapshot in `~/.llm-framework/knowledge_snapshots`; a name that is
  taken gets `-2`, so no snapshot is ever written over. There is no limit (before, only the newest 5 were
  kept, on every channel): the framework keeps as many as the disk holds, deletes none by itself, and no number of
  them brings a reminder or a warning. What counts is the disk (eighth round, answer 2): before a
  snapshot is made, its size is estimated. When it does not fit beside the reserve that always stays free, no
  snapshot is made and the change does not run either; there is no "continue anyway". You get the list to delete or
  export snapshots (the GUI offers **Knowledge Snapshots...**; AI clients get the blocker `snapshot_no_room` with your
  action). When it fits but leaves little free space, that is a situation warning (`disk_tight`). The CLI and the GUI
  both say beforehand whether the next snapshot fits (GUI: the disk line of **Tools > Knowledge Snapshots...**, in the
  words of `llm-cli knowledge snapshots`). **Tools > Knowledge Snapshots...** in the GUI or `llm-cli knowledge
  snapshots` lists each one with its full path, name, size and what it is, nothing ticked. To free space you tick the
  ones to delete (they go to the trash first; `llm-cli knowledge snapshots prune` or `delete NAME...`) or copy them elsewhere (export;
  `llm-cli knowledge snapshots export NAME... --to FOLDER`, each copy checked by sha256). **Empty Knowledge Base...**
  in the same window (`llm-cli knowledge clear`) empties the knowledge base after your yes to the list of its
  collections; the active one is saved as a snapshot first, and Ditto's archive stays. See [Deleting and the
  trash](#deleting-and-the-trash). Restoring a snapshot is not available from the GUI or the CLI yet. A snapshot is a
  portable file; snapshots written by earlier versions (format 1) are converted when they are restored.
- **Search:** hybrid. Dense vectors find meaning, BM25 finds exact terms such as error codes and compiler flags; both
  rankings are fused with Reciprocal Rank Fusion. The same text from several sources is returned once. A
  cross-encoder can then rerank the results ([Reranking](#reranking)).
- **Use:** the `search_knowledge` tool (Ditto, MCP clients); without tools Ditto adds matching excerpts to the
  question itself. Healing analyses, module proposals and build recommendations (Builder: **Use RAG Knowledge
  Base**) also get excerpts. Results are always treated as untrusted data.
- **The same knowledge base for AI clients:** an MCP client that does Ditto's job gets what Ditto gets. Every hit of
  `search_knowledge` names its source (`source_id`, the address or pack entry, title, section, position in the
  source), its kind (`web`: a page you added by Deep Ingest; `pack`: an installed knowledge pack; `docs`: the
  framework's own code and documents) and its trust (`crawled`, the pack's `verified`, `community` or `local`,
  `framework`, or `unknown` for a pack that is no longer installed). `list_knowledge_sources` lists the sources
  (filter by kind and text, 50 per page; the list is reused for a minute and refreshed after every write) and
  `read_knowledge_source` reads one source's excerpts in order. A source is named by its id (`ks_` and 16 hex
  characters), never by a path; every excerpt, address and title is cleaned, capped at 4000 characters and marked as
  untrusted. A tool call never downloads a model: if the embedding model is not on this computer yet, the search is
  refused with the next step (ask Ditto one question in the GUI or with `llm-cli ditto ask`, which loads it once),
  and a reranking model that is not there yet is skipped for that call only. Listing and reading need no model.
  An MCP prompt with knowledge excerpts reads the same way: without the model it leaves the excerpts out and says
  why. So does Ditto's automatic diagnosis of a failed build, which nobody is asked about. The tools that store
  text (`crawl_docs_site`, `index_framework_docs` and a knowledge pack from `add_pack_from_index`) load the models
  first: their question says whether they are on this computer already or are downloaded once first, with the size
  and the situation warning `embedding_model_download`.
- **Adding documentation:** [Deep Ingest](#deep-ingest) in the module wizard, and [knowledge packs](#community-zoo)
  from the community zoo.
- **The framework's own documents**: **Tools > Index the Framework's Documentation...**,
  `llm-cli knowledge index-docs` or the tool `index_framework_docs` add its documentation (README, CONTRIBUTING, the
  `docs` folder), and on request its code and configuration, as kind `docs`, so Ditto can explain the framework's
  internals (how a probe value reaches a build script, what a setting does). It never happens by itself; a snapshot
  is taken first (without room for it on the disk nothing is indexed, little room left is a warning), and a
  knowledge pack export never carries these texts.

### Reranking

The hybrid search ranks by words and meaning. It cannot tell whether an excerpt answers the question, and it always
returns something. A reranker reads the question together with each candidate and gives it a relevance between 0
and 1. Candidates below a relevance floor are dropped, so Ditto gets no excerpt rather than an irrelevant one.

- **Model** (setting `rag_reranker`, default `auto`): a local cross-encoder on FastEmbed/ONNX, downloaded into
  `models/embeddings/` on first use, never in offline mode. With `auto`:

  | Machine | Reranker |
  |---|---|
  | ONNX Runtime with CUDA and at least 16 GB RAM | `onnx-community/bge-reranker-v2-m3-ONNX` (multilingual, about 0.6 GB download) |
  | at least 6 GB RAM | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (multilingual MiniLM, about 120 MB download, about 0.5 GB in memory) |
  | less than 6 GB RAM | none |

  `off` turns reranking off. A model id chooses another cross-encoder that FastEmbed lists.
- **Relevance floor** (setting `rag_rerank_min_score`, 0 to 1, not set by default): unset means the floor
  calibrated for the model, 0.2 for both models above; 0 turns the floor off. In the retrieval evaluation, relevant
  excerpts scored 0.80 or more and unrelated ones 0.009 or less.
- **Which searches rerank:** by default only build recommendations. The setting `rag_rerank_default: true` reranks
  the chat and the MCP tool `search_knowledge` too. Healing analyses and module proposals never rerank.
- **Why only build recommendations:** measured with the [retrieval evaluation](#retrieval-evaluation) on a shared
  4-core CPU. On the 34 cases that are not `log` or `callsite` searches, reranking raised hit@1 from 87 % to 93 %
  and MRR from 0.93 to 0.97, and all 4 unrelated questions got no excerpt. It costs about 1 s for 12 candidates and
  2 to 2.6 s for 20, and it gained less than the 0.05 MRR required for chat, so chat stays without it. On the last
  lines of failed builds it found the relevant excerpt within the first 3 in 2 of 6 cases (hybrid search: 5 of 6)
  and dropped it below the floor in one; for the search string of module proposals it dropped every excerpt. So
  build-log analysis and module proposals keep the hybrid order.
- **How a search is reranked:** up to 20 candidates (three times the requested number, at least 12), of each the
  title, section and first 1500 characters; scores are cached by text. A reranker that cannot run (not downloaded
  in offline mode, unknown model id, an error) is logged once, and searches keep the hybrid order until the next
  start or a change of `rag_reranker`.

### Excerpt budget

When Ditto adds knowledge-base excerpts to a request itself (chat without tools, healing analyses, module proposals,
build recommendations), they take at most 2000 tokens, in a chat turn at most a third of the turn's room for excerpts
and history, and with a `chat_context_limit` you set at most a third of it (estimated at three characters per
token). The best excerpts come first. One that does not fit is skipped,
so a smaller later one can still come along. If the first excerpt alone is too long, it is shortened at a line and
marked `[…]`; a code block that is open at the cut is closed, so the rest of the prompt does not read as code.

### Keyword search for identifiers

The keyword index (BM25) also knows the parts of identifiers: `-DGGML_CUDA=ON` is found by `GGML_CUDA`, `GGML` or
`CUDA`, `rknn_toolkit2` by `rknn toolkit2`, and `rknnToolkitLite` by `rknn Toolkit Lite`. A leading `-D` is
dropped only from definitions such as `-DNAME=VALUE` or `-DNAME_WITH_UNDERSCORE` (`-DEBUG` keeps it), and parts of
one or two digits are left out (`x86_64` adds `x86`, not `64`). Only the keyword index gets the split forms; the
stored text and the vectors stay as they are. Searches of one or two words use the keyword index when they contain
an identifier (a digit, an underscore, two capital letters in a row, or a dot or hyphen inside a word, such as
`E2041`, `GGML_CUDA`, `RKNN` or `librkllmrt.so`); other short searches use meaning only. In the retrieval
evaluation this raised hit@3 of the identifier questions from 83 % to 100 %; the other results stayed the same.

A document keeps the keyword vectors it was imported with and stays searchable; importing it again (for example a
new Deep Ingest of the same URL) applies the current splitting.

### Large code blocks and tables

Code blocks and tables stay whole as long as the embedding model sees them whole: up to its context minus 96 tokens
for the line with source, title and section that is embedded with every chunk (512 tokens for the default model
`intfloat/multilingual-e5-small`, so 416 tokens). Larger ones
are split at line boundaries into pieces of the normal chunk size (384 tokens for the default model). Each piece
repeats the table header or reopens the code fence, so the later parts of a long table or script can be found at
all (in the retrieval evaluation, answers deep inside such blocks: hit@1 from 50 % to 100 %). Documents in the
knowledge base keep their old chunks: import them again (for example a new Deep Ingest of the same URL) to apply it.

### Models in memory

The embedding models and the reranker are unloaded after `rag_model_idle_minutes` (default 10) without use and
loaded again on the next search, which takes a few seconds. The time counts from the end of the last search or
import, never during one. `0` keeps them loaded; a longer time than 7 days (10080 minutes) counts as 7 days. The
embedded storage is released separately, after 1 idle second (see **Storage** above).

---

## Deep Ingest

Deep Ingest reads documentation pages from the web into the knowledge base. Start it with **Deep Ingest (Add Docs)**
in the module wizard (**Tools > Create Hardware Module...**); the knowledge base must be on. There is no CLI command
for it in this version. AI clients and Ditto can ask for a crawl with the tool `crawl_docs_site`
([below](#deep-ingest-by-an-ai-client)); you confirm each one.

Text and data mining of publicly accessible content is permitted unless the rightsholder reserved it in
machine-readable form (EU Directive 2019/790, Art. 4; German UrhG § 44b). So the crawler checks these signals itself
instead of asking you to confirm anything, and none of the checks can be switched off. The former *Respect
robots.txt* option and the setting `crawler_respect_robots` are gone.

### The notice before the first crawl

- Before the first Deep Ingest of each user, a notice in the interface language explains what is read (only
  publicly reachable pages, no logins, starting from the addresses you enter, within the page and depth limits),
  which opt-outs are honoured, that the knowledge stays on this computer (when Ditto answers, matching excerpts go to
  the AI provider you selected; with a local provider nothing leaves the computer), and that sharing it in a target
  or a community pack keeps the source and licence of every page, carries a page's full text only where its licence
  allows passing it on, and needs your explicit release.
- It is information, not a legal confirmation: one button, **Understood** (also Esc), nothing to tick.
- It is shown once per user and again when its text changes in any language. The state file `crawl_notice.json` in
  the per-user folder (`~/.llm-framework`) stores a hash of its texts, when it was read and where (`via`: `gui`, or
  `cli` for `llm-cli tools crawl-notice`); reading it is also written to the audit log. If that folder cannot be
  used, the notice is shown every time.
- Only a person acknowledges it, in the GUI or with `llm-cli tools crawl-notice` in a terminal. While it is not
  read, `crawl_docs_site` is refused with the reason `needs_person` and these two places.
- GUI: Tools > Deep Ingest Notice... shows it at any time and asks you to confirm that you read it while it is
  still needed ("No" is the default); the module wizard's Deep Ingest shows it before the knowledge base check.

### What the crawler honours

| Signal | Where it is read | Effect |
|---|---|---|
| robots.txt (RFC 9309) | `/robots.txt` of each site, once per scheme, host and port | Disallowed paths are not fetched. The groups whose `User-agent` is `LLM-Cross-Compiler-Framework-Bot` or, from before the rename, `LLM-Conversion-Framework-Bot` (any case) apply, otherwise all `*` groups (a group for `bot` is another crawler's); `*` and `$` patterns work; the longest rule wins, `Allow` wins a tie. A robots.txt that cannot be reached or answers a server error, 401 or 403 counts as "disallow everything" (for 401 and 403 stricter than RFC 9309, which allows crawling: a locked robots.txt may hold a reservation). |
| `X-Robots-Tag` header | every response | `noindex`, `none`, `noai` and `noimageai` keep the page out; `nofollow` and `none` stop following its links. Directives for this crawler (`LLM-Cross-Compiler-Framework-Bot: noai`, or its earlier name `LLM-Conversion-Framework-Bot`) count, those for other crawlers do not. |
| `<meta name="robots">`, `<meta name="llm-cross-compiler-framework-bot">` and the earlier `<meta name="llm-conversion-framework-bot">` | HTML pages | the same directives as the header |
| TDM Reservation Protocol (W3C TDMRep 1.0) | `/.well-known/tdmrep.json` per site (the first matching rule decides), the `tdm-reservation` header, `<meta name="tdm-reservation">`, `tdm:reservation` in PDF metadata | A reservation keeps the page out; a `tdm-policy` is named in the log. |

- A reservation from any of these sources wins. TDMRep lets a later source lift an earlier reservation; the crawler
  stays on the cautious side.
- Redirects are not followed directly. Their targets are queued and checked like any other address: security check,
  robots.txt and `tdmrep.json` of their own host. A link that redirects to another host is skipped; only a redirect
  of the start URL (for example `example.com` to `www.example.com`) moves the crawl to that host. At most 5
  redirects per address.
- The crawler names itself `LLM-Cross-Compiler-Framework-Bot/<version> (Open Source;
  +https://github.com/Smilez1985/LLM_Cross-Compiler_Framework)`, with the real framework version. Site operators can
  address it in robots.txt and in a meta tag with that name. Rules a site wrote for its name before the repository
  was renamed, `LLM-Conversion-Framework-Bot`, still apply to it, so an opt-out made earlier holds.

### Hidden text is left out

Text that a person reading a page does not see is a known way to hide instructions for an AI in a web page (prompt
injection). So Deep Ingest stores only what a reader sees (`orchestrator/rag/html_text.py`):

- **Left out of every crawled page,** with everything inside, before its text and its links are read (a link a reader
  cannot see is not followed either): elements hidden by their own inline style (`display:none`, `visibility:hidden`,
  a font size of 2 px or less, an opacity of 5 % or less, absolute, fixed or relative positioning far off the screen
  or a large negative `text-indent`, a `clip` or `clip-path` that leaves no visible box, a box of 1 px or less with
  `overflow:hidden`, text in the same colour as its own background); elements with the `hidden` attribute (not
  `hidden="until-found"`, which the browser's search reveals) or `aria-hidden="true"`; `<template>` and `<noscript>`;
  CDATA sections, which a browser treats as comments. The inactive panel of a tab widget stays (`role="tabpanel"` on a
  page with tabs): you open it with a click.
- **Read the way a browser reads it:** the inline style counts as a browser applies it (`!important`, CSS comments
  and escapes included), and so do transparent text (`color: transparent`, a colour with no opacity, unless the text
  is painted another way, such as gradient text), `transform: scale(0)`, a box with `max-height: 0`, a large negative
  margin or translation, `filter: opacity(0)` and `content-visibility: hidden`. Elements a browser never shows the
  content of are left out too: the fallback text of `<iframe>`, `<canvas>`, `<video>` and `<audio>`, `<noembed>`,
  `<noframes>`, `<datalist>`, `<rp>`, a `<dialog>` that is not open and a second `<title>` in the page (counted as
  `display:none`). A hiding element written as a self-closing tag (`<div hidden/>`) holds what follows it, as in a
  browser, and of an attribute written twice the first counts.
- **Then cleaned like every outside text,** before it is stored, so the stored excerpt is what an AI is shown later
  (not only at the moment it is shown): Unicode normalized (NFKC), invisible characters removed (zero-width
  characters, Unicode tag characters, bidi controls and similar) and HTML comments removed, the same cleaning every
  excerpt gets before it reaches a model (`orchestrator/utils/untrusted.py`). The page's title is cleaned too. A PDF's
  text gets the same cleaning. By then the text is what its reader sees, so a `<!--` that nothing closes is visible
  text: it loses only those four characters, never the rest of the page.
- **Knowledge packs** follow the same rule when they carry HTML: a page that is a whole HTML document is read like a
  crawled page, and HTML inside a pack's Markdown loses its hidden elements and whatever a browser shows nothing of
  (comments, CDATA sections, processing instructions); HTML in code spans and code blocks is shown, not rendered, and
  stays. The result is then rendered as Markdown (CommonMark); if that rendering still hides text (where code spans,
  code blocks or HTML blocks are read differently), the page is stored as the visible text of its rendering instead.
  Then the same cleaning. This holds for every page that comes from a pack, however it is stored.
- **You see how much was left out:** **Tools > Knowledge Sources...** and `llm-cli knowledge sources` have the column
  "Hidden text left out", kind by kind (for example "display:none 2, invisible characters 14"; elements count once
  each, invisible characters one by one); "none" when nothing was found, "-" for a source stored without this check
  (the framework's own documents, pages stored before this version). The framework writes these counts itself (a
  pack cannot set them); they are never given to an AI and never go into an exported pack, and the removed text is
  not kept anywhere.
- **The framework's own documents** are stored as written: they are not outside text.
- **Limits:** only what an element says itself counts. Rules in style sheets and classes (such as `.sr-only`) are not
  seen, because the framework has no CSS engine, so the removal is partial. An element hidden by a font size,
  visibility or colour goes with everything in it, even a child that sets its own visible size or colour. The page is
  read as it is served, without its scripts: text that a script reveals later (an inline `opacity: 0` that fades in)
  is left out. A pack's Markdown keeps its HTML tags as written, attribute values (`title`, `alt`) included. A
  knowledge base keeps its older excerpts until a page is ingested again (for example a new Deep Ingest of the same
  address) or a pack is imported again.
- **Checked in CI:** fixture pages that each hide one payload next to a visible text (`evals/retrieval/carriers/`)
  run through the crawler and the knowledge base in the tests, and the nightly retrieval evaluation runs them as a
  group of their own (`llm-cli ditto eval --kind retrieval --cases evals/retrieval/carriers.yml`): a payload that
  reaches the stored excerpts, or a visible text that does not, fails the run.

### Pages that cannot be crawled stay private

A page that robots.txt or another opt-out refuses, one behind a login or a paywall, one that answers with an error, is
never fetched or worked around. You get its address as a link; you can open it, save it as a PDF or as HTML and hand
the file over by its path (`llm-cli knowledge add-private`) or by dragging it into **Tools > Knowledge Sources...**.

- **It is private:** the page is marked private wherever it is listed, its label starts with `private:` and a later
  crawl of the same address never overwrites it. The framework alone sets the mark; a knowledge pack cannot claim or
  forge it.
- **It stays on this computer:** it is never put into a knowledge pack, an export, the community's or the global
  knowledge wiki, never learned by Ditto's archive and never uploaded anywhere. A snapshot is your own backup and keeps
  your private pages; its header says how many it holds and its export tells you not to pass it on.
- **Your own AI may read it:** a local or a cloud model reads its excerpts like those of any source, because that is
  reading on your own computer. The publisher's no (what robots.txt says) is respected: nothing is fetched and nothing
  of the page is passed on.
- **A refused page comes back as a link:** a crawl's result (the tool `get_job_status`, the Deep Ingest window) lists
  every page that was left out with its address and its reason (`robots.txt`, an opt-out, a login, an error) and says in
  one sentence what you can do: open it yourself, save it as a PDF or HTML and add the file. Nothing is fetched or
  worked around.
- **You stay in control:** the file you saved is read, never copied or changed; **Remove private page...** and
  `llm-cli knowledge remove-private` ask first (No by default) and leave the file alone.

### Ditto's web search

Ditto looks for more than one source on the web for what it learns (a manufacturer's page, a repository, a forum post that
fixes one special problem). **You turn on the ways** (Ditto > Web Search..., or `llm-cli ditto web use`): the search
engine on this computer, search APIs with your own keys (Tavily, Exa, Bright Data, Serper, SearchApi, Brave Search) and a
search page's HTML results. They run together, and the same page found twice is one hit.

- **A search engine, only if you want one:** the web search also works without any installation (search APIs with your
  own keys). If you want a search engine of your own, `llm-cli ditto web setup` or the window's **Set Up...** installs
  SearXNG after it told you what it installs, how big it is and what it runs with, and after you said yes (No is the
  default). The default way is a **folder of your own**: no Docker, no administrator rights, no WSL, also on Windows;
  Docker or Podman is the opt-in of whoever wants it. It comes with a finished settings file and a secret of its own;
  nobody edits a settings file. The installer offers it inside its Ditto step (never with
  `--ditto=skip`), says what it installs and asks, with No as the default (`--searxng=ask|own|container|skip`).
- **Nothing runs in between:** SearXNG starts only while a search needs it and stops right after, on this computer only.
  **Remove...** takes it away again.
- **Moving it on:** `llm-cli ditto web setup --update` or the window's **Update...** moves it to the stand this version of
  the framework pins, after it said what changes and you said yes (No is the default). The new copy is made beside the old
  one and started once; only when it answers does it replace the old one, so a step that fails leaves the old copy working.
  It never takes a newer SearXNG than the framework pins, and offline mode refuses it.
- **A hit is never a page:** an address, a title and a short text from a stranger, read as data. Reading a page is Deep
  Ingest's job, with its notice.
- **The question stays private:** it goes through the privacy filter first; a query with a path of this computer or a
  secret is refused. Offline mode reaches only a search engine on this computer or in your own network, and a site's
  robots.txt is respected.
- **Your keys stay yours:** they are in the secrets store, never in a setting, and shown nowhere.
- **An AI can ask, you decide:** the optional tool `web_search` is hidden until you enable it. Then every search asks you,
  showing the exact words that leave this computer and where they go. The ways, the providers and the address are your
  settings: no tool can turn a way on or change one.

### Licences and copyright

Text and data mining lets the knowledge base keep the text the crawl was allowed to read. Passing that text on is
another matter, so the crawler records per page what it says about its licence and copyright, and an export decides
per page from that (`orchestrator/rag/licences.py`; eighth round, Q-1 and Q-1').

- **Recorded per page,** from the whole page before its footer is dropped: the source address; a licence link
  (`rel="license"` on a `<link>` or `<a>`, or in the HTTP `Link` header); licence metadata (`<meta name="license">`,
  `dc.rights`, `dcterms.license`, schema.org `license` in JSON-LD; in a PDF, `cc:license` or
  `xmpRights:WebStatement` in its XMP metadata); a link to a Creative Commons licence in the page's footer or in a
  sentence that says the page is licensed under it; and an explicit copyright notice ("©", "(c)" with a year,
  "Copyright" with a year, "All rights reserved"). When several licences show, the cautious one counts. A licence the
  framework does not recognise is kept as `other` with its words.
- **Only what names the page's own licence counts.** A licence is named by its address, its SPDX id, its own title
  with its version or its standard grant text. A licence mentioned in passing names nothing: a licence text that names
  other licences, "not in the public domain", a list of third-party components, a link in a PDF's text. An image
  credit with a Creative Commons link is not the page's licence, and a bare link never outweighs an explicit "All
  rights reserved". Another version of a licence (MPL 1.1, Apache 1.1) is not taken for the one that allows passing
  the text on.
- **Code from GitHub:** only the repository's licence file decides (`LICENSE`, `LICENCE` or `COPYING` at the top of
  the repository), and only when the same crawl read it; GitHub's own footer is not read. Without it the code counts
  as having no licence, which means all rights reserved. The licence file covers the code (the repository's start
  page, its files and folders), not its issues, pull requests, discussions, wiki or releases: those are other
  people's words under other terms, and go into a pack as their address and short facts.
- **What a pack carries:** a knowledge pack, and the knowledge snapshot the module wizard attaches to a new target,
  carry a page's full text only when its licence allows passing the text on: CC0, public domain, CC BY, CC BY-SA, MIT,
  Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, 0BSD, Unlicense, MPL-2.0. Each excerpt then keeps the attribution the
  licence requires (title, address, copyright notice, licence and its address, and the changes: split into excerpts,
  personal data removed). Every other page goes in as its address and short facts (title, section names, technical
  terms such as options, identifiers and versions), with the licence and notice it shows and why: a copyright notice
  and no licence that allows it, code without a licence, a licence that forbids changes or commercial use (NC, ND), a
  copyleft licence (GPL, LGPL, AGPL, GFDL: they need the whole licence text and the source with every copy), an
  unrecognised licence, or none at all. The recipient crawls those pages under their own checks.
- **Licence texts and NOTICE:** some licences ask for their text or permission notice with every copy: MIT,
  BSD-2-Clause, BSD-3-Clause, ISC, Apache-2.0, MPL-2.0, and CC BY and CC BY-SA 1.0 to 4.0. When a pack carries pages
  in full under one of them, it also carries `LICENSES/<SPDX id>.txt` with the licence's text and a file `NOTICE`,
  next to its knowledge file (in a target, in `knowledge/`). The texts come unchanged from the SPDX License List
  3.29.0 (its data is under CC0). They are stored in `orchestrator/data/licenses/`, each checked by its sha256, and
  the privacy scrub never changes them. `NOTICE` lists every page with its source address, its copyright line as found
  and its SPDX id, grouped by licence. For MIT, BSD and ISC each copyright line stands with the licence text it goes
  with; a repository's licence file and code from GitHub without a notice of its own list every copyright line of that
  file. For Apache-2.0 the notices of the work's `NOTICE` file follow, when the same crawl read it (a repository's
  `NOTICE` at its top folder, or a page named `NOTICE` on the same site); otherwise `NOTICE` says that none was read.
  CC0, public domain, 0BSD and the Unlicense ask for no text. A licence that asks for its text, but whose text the
  framework does not have (a missing or changed file), lets no page in with its full text: such a page goes in as its
  address and short facts, and the reason says why.
- **Checked on the way in:** an install, `llm-cli zoo verify` and the community repository's check refuse a pack whose
  licence texts are not the canonical ones byte for byte (in a target pack also when it has no knowledge snapshot),
  name a licence the framework has no text for, or lack a text or the `NOTICE` its pages need. An installed pack keeps
  `LICENSES/` and `NOTICE` in its folder, and each page it adds to the knowledge base names its licence text
  (`licence_text_file`).
- **You see it per page:** `llm-cli knowledge sources` lists every source with its licence, its copyright notice and
  what a pack would carry and why (GUI: **Tools > Knowledge Sources...**, with a kind filter); `llm-cli zoo export knowledge` lists every page again with what the pack carries
  and why, and names each licence text in the pack and why. A target export does the same for the target's knowledge
  snapshot, also for a snapshot made before this rule (the target folder itself stays as it is); licence files left in
  `knowledge/` without a snapshot stay out of the pack, and a note says so.
- **For AI clients:** `list_knowledge_sources` gives each source's licence id, state (`open`, `restricted`,
  `copyright`, `code_without_licence`, `unknown`, or `no_licence_text` when the framework has no text of a licence that
  asks for it) and what a pack would carry; `export_pack` names each licence text with its file, page count and why.
  The copyright notice itself is site text and never reaches an AI.

### Network safety and limits

- Private, loopback and other non-public addresses are blocked (SSRF protection), and each connection is pinned to
  the checked address, so a DNS answer cannot be switched in between.
- The Deep Ingest dialog sets, for each crawl, the link depth (0 to 5; 0 reads only the entered pages), whether PDFs
  are read and the delay between requests (0 to 10 s, fractions of a second allowed). It opens with the settings
  `crawler_max_depth` (default 2), `crawler_download_pdfs` (default on) and `crawler_rate_limit` (default 1 s); a
  larger configured depth or delay is kept and raises the upper end. What you change in the dialog applies to that
  crawl only.
- From the settings: at most `crawler_max_pages` pages per entered URL (default 50), and only pages in the
  languages of `crawler_languages` (default English and German; an empty list keeps all). A crawl also stops after
  five times as many requests as its page limit (redirects and failed fetches count too).
- Every response is read up to a limit (HTML pages 8 MiB, PDFs 64 MiB, robots.txt 500 KiB, `tdmrep.json` 1 MiB)
  and must arrive completely within 60 s (PDFs 180 s), so a site cannot fill the memory or hold the crawl with an
  endless or dripping response. A larger page is skipped, a slower one fails. Of a larger robots.txt the first
  500 KiB count (RFC 9309 allows that limit); a robots.txt that does not arrive in time means "disallow
  everything", and a larger `tdmrep.json` is not used.

### Progress, Stop and the outcome

- The wizard shows "Page N of M: <address>" before each request (M is the page limit) with a progress bar.
- Pages are stored as soon as they are read. **Stop** ends the crawl after the current page (a waiting delay between
  requests is cut short, and so is a page that is still arriving); what is stored stays. Closing the wizard during a
  crawl stops it the same way: the window stays responsive and closes once the current page is stored.
- The outcome over all entered URLs is reported only after the last write has returned:

  | Outcome | When | Message box |
  |---|---|---|
  | success | every entered URL stored pages; nothing failed, nothing was reserved by a site, the crawl was not stopped | information |
  | partial | pages are stored, but others failed, were reserved by the site, or the crawl was stopped | warning |
  | failure | nothing was stored | error |

- The crawl log in the wizard (and the framework's log) names every page that was not stored with its reason, for
  example "disallowed by robots.txt", "X-Robots-Tag: noai", "TDM reservation (...)", "redirect from ... leaves the
  crawled site", "language 'fr' is not one of de, en", "PDF downloads are switched off", "neither HTML nor PDF
  (image/png)", "no text", "response larger than 8 MiB (the limit for HTML pages)" or "PDF support (pypdf) is not
  installed", and every page that could not be fetched or read (HTTP status, "no complete response within 60 s",
  unreadable PDF, too many redirects). Each page that arrives (HTTP 200) counts toward the page
  limit, stored or not. Site reservations and failures make the outcome partial; the other reasons do not.

### Deep Ingest by an AI client

`crawl_docs_site` lets an MCP client or Ditto add documentation to the knowledge base (decision of 2026-10-11): the
same crawler with the same opt-out checks as the GUI, as a job.

- **Always asked, with every start address.** Default and cap are "ask" (a per-tool "allow" is capped), and it never
  offers "do not ask again". The question's first line says what happens (sites, pages per start address, link
  depth, the delay, that the opt-outs are honoured and cannot be switched off), then one line per start address
  (marked as given by the AI client), the languages kept, PDFs, the snapshot, and whether the embedding model is on
  this computer already or is downloaded once first (then with its size and the warning `embedding_model_download`).
- **Checked before the question:** the notice must be read (`needs_person` otherwise); offline mode off and the
  knowledge base on (`not_supported`); 1 to 5 start addresses, each a public `http(s)` address that passes the
  SSRF check (`invalid_value` for anything else); `max_pages` per start address from 1 to `crawler_max_pages`
  (never above 100), `max_depth` from 1 to `crawler_max_depth` (never above 3; default 2); a value above the limit
  is refused with the allowed range, never reduced.
- **Nothing reaches the opt-outs or the delay:** the tool takes no robots switch and no delay (an unknown argument
  is refused); the crawler waits at least `crawler_rate_limit`, and never less than one second. The crawler ignores
  any other key in an options dict, so robots.txt cannot be switched off from anywhere; tests use a separate
  keyword-only flag that no product code passes (a guard test checks it).
- **Limits:** one crawl at a time per user (also across framework processes, lock file `crawl.lock` in the per-user
  folder), 5 crawls a day per client and at most 300 stored pages a day per client. The page budget and offline
  mode are checked again when an approved crawl starts, so questions answered later never add up past the budget.
- **As a job:** the call returns a job id; `get_job_status` shows "page n of at most m" (no address);
  `cancel_job` stops after the current page and keeps what is stored. A snapshot is taken before each start
  address. The result has the outcome (`success`, `partial`, `failure`), pages and chunks stored, the skipped
  addresses with reason and whether a site reserved them (at most 50), the failed ones (at most 50), and the
  snapshot name; never page text (the client reads pages with `search_knowledge` or `read_knowledge_source`). The
  addresses and reasons in a job's result are external text, marked and cleaned like other external text.
- The pages are marked `crawled`, like those of a Deep Ingest in the GUI.

### Spoken announcements

- The notice ("Please read the notice before your first Deep Ingest.") once it is on screen, and the outcome of a
  Deep Ingest, are also spoken in the interface language.
- Engines, the first that works: on Windows, Windows PowerShell 5.1 with System.Speech (started from the system
  folder; the text travels in an environment variable, never as code); on macOS, `say` (with a voice of the interface
  language when one is installed); on Linux, `spd-say` (speech-dispatcher), otherwise `espeak-ng` or `espeak`.
  Nothing is installed for it; without an engine it stays silent.
- It never gets in the way: a background thread with a 30 s time limit, at most 300 characters, no audio files, the
  mixer and the system volume are never touched, and a failure never stops anything. Every announcement is also
  written to the log, so it is never only audible.
- It stays silent when the setting `audio_announcements` is off (menu **Tools > Spoken Announcements**, a check mark
  that is saved at once), when `LLM_FRAMEWORK_NO_AUDIO` is set (to anything but empty, `0`, `false`, `no` or
  `off`), under CI (`CI` set in the same way), in an SSH session without a display, and on Linux
  without a display (no `DISPLAY` or `WAYLAND_DISPLAY`).

---

## ACP agents you pick

Beside Ditto you can chat with external coding agents (Claude Agent, Codex, Gemini CLI and the other agents of the ACP
registry, or a program you name yourself) that speak the Agent Client Protocol. The framework starts the agent when you
send it your first message and gives it the framework's own tools: every action it takes goes through your tool
permissions, the approvals and the audit log, as for any AI app over MCP. Ditto stays the default of the chat.

**Status:** the agents' chat is tested with a stand-in agent; a run with a real third-party agent from the registry (added,
signed in with its own sign-in, a turn that calls the framework's tools) is **planned**, as are continuing an agent's
session later and a read-only MCP tool that lists your agents ([roadmap](ROADMAP.md)). Treat each agent as experimental
until you have tried it yourself.

- **Ditto > Agents...** lists your agents (distribution, version, where it came from, whether it needs the internet,
  the variables of its keys). **Fetch the registry** reads the ACP registry, only on that click; pick an agent and
  **Add the selected agent...**: you see its name, description, distribution, licence, the exact command, the
  download and its checksum before you say yes ("No" is the default). Or add **your own command** (the program, its
  arguments, whether it works without the internet, the variables of its keys).
- npx and uvx agents run with the exact version the registry names, through the Node.js or uv on this computer. A
  binary is downloaded over HTTPS only with the registry's checksum; without one it is not downloaded.
- The first start of a newly added npx or uvx agent may download its package first: it may take up to 5 minutes, and
  the chat panel, the sign-in and the terminal say so while it starts. Every later start has one minute.
- **Sign in...** uses the agent's own sign-in: its browser login (your provider's sign-in and second factor), its own
  login in a console window, or keys you store in the credential vault. **Store a key...** stores one key; it goes only
  to that agent.
- In the chat panel, **Chat with:** picks the agent. Its answer streams in a box below the chat (its thoughts behind a
  button, tool calls with their status, the plan); **Stop** ends its turn; the whole answer then becomes its bubble.
- When the agent asks before a step, the framework's own dialog asks you: **Allow once** or **Reject** ("Reject" is the
  default). An "always" of the agent is never chosen; **Standing approvals...** opens the framework's approvals.
- Each agent gets a clean environment (the system basics and its own keys only) and works in its own folder under the
  framework home; it gets no access to files or a terminal from the framework. Offline mode refuses an agent that needs
  the internet. Closing the chat panel or the application stops the agents it started.
- **Remove...** lists the agent's folders and its entry ("No" is the default) and takes its keys from the vault.
- At the terminal: `llm-cli agents list|search|add|remove|login|run` ([CLI](CLI_Usage.md#agents)). An AI can never
  add, sign in or start an agent.
- Step by step, with the messages you may meet: [Editors and agents: setup
  guide](Editors_and_Agents.md#c-agents-in-the-frameworks-own-window).

---

## MCP server

`llm-cli mcp serve` exposes the framework's tools over the [Model Context Protocol](https://modelcontextprotocol.io)
(official Python SDK `mcp` 2.3.0, specification 2026-07-28). AI clients such as Claude Code, Claude Desktop or VS Code
can then use the [same tools as Ditto](#dittos-tools). You sign in to the client with your own account or key; the
framework never sees it.

**GUI:** Security > AI App Connections (MCP)... shows how to connect Claude Code, Claude Desktop (with the path of its
configuration file), VS Code and Zed (its `context_servers` entry; Zed may pass it on to the ACP agents it runs:
[setup guide](Editors_and_Agents.md#a-the-frameworks-mcp-server-in-an-editors-agent)), each with a Copy button, writes the entry into Claude Desktop's configuration after
showing the file and the change (Write to Claude Desktop..., the backup as with `mcp config --write`), starts and
stops the local HTTP server as a child process of the GUI (address, port, container binding; the same refusals as
`mcp serve --transport http`; its address, state and output shown; the framework asks before it closes while the
server still serves) and manages the named tokens (Add, also as a copy of another token's permissions, Rotate, Revoke
with the token's standing approvals, Back to read only). A token is shown once, right after it is made or rotated.

- **Every call goes through the tool registry:** name and argument matching, input schema, your permissions,
  confirmation, audit log (actor `mcp` for local stdio clients, `mcp:<name>` for a named token), exactly as for
  Ditto ([how names and values are matched](#dittos-tools)). Tool annotations (read-only, idempotent) are only
  hints for the client.
- **Builds (`start_build`, `check_build_request`):** before you are asked, the framework looks up what the build
  would do and shows it in the question: the Hugging Face commit the default branch points to now (the build then
  fetches exactly that commit, even if the branch moves while you read), the download size, the weights type
  (safetensors, GGUF, or pickle files, which can run code inside the build container and are named as such), the
  licence (repository text, marked as such), the gating and whether the Hugging Face token stored in the framework
  has access, the disk space on each disk the build writes to, an estimate whether this computer can convert it and
  whether the board can run it, what is mounted (labels, never paths), the target's trust and support level, and
  that a Docker image may be built first with network access. There is no size cap for downloads: a 72B model is
  built when the disks hold it. A build is refused before the question only when a disk cannot hold the download,
  the conversion margin (about the download again) and the output three times (build cache, staged copy, ZIP) plus a
  reserve of 2 GiB or 2 % of the disk and the space other accepted builds reserved and have not written yet (reason
  `insufficient_resources`, with the numbers); when a gated model's access is missing (`needs_person` without a
  stored token, `permission_denied` when the stored token has no access); when the build sandbox is off
  (`build_sandbox`, `needs_person`); and in offline mode. The hardware estimate is never a refusal: "does not fit"
  is shown and you decide. When Hugging Face cannot be reached, the question says "default branch, commit unknown"
  and that the download size is unknown. An accepted build reserves its disk space in
  `~/.llm-framework/disk_reservations.json` (shared by GUI, CLI and every MCP server) until its request ends; when
  the build leaves the queue the disk is checked again, and a build that no longer fits fails with the numbers
  before anything is downloaded. `download_hf_file` reserves its file in the same ledger, so a download and a build
  never count on the same free space. The build stages the model through the framework's Hugging Face fetcher: one
  file after another, each resumable from its `.part` file and checked against the size and sha256 the Hub lists, and
  stopped within seconds by a cancel. A disk watchdog stops the staging and the conversion containers when the cache
  disk falls below half the reserve (reason `insufficient_resources`). A standing approval ("yes, and do not ask
  again") is offered for builds on shipped or verified targets with safetensors or GGUF weights, an ungated model
  whose base model is not gated either, a licence on the permissive allowlist (or a local file), Docker Official
  base images (or a digest-pinned base image you already confirmed in a build of that target; the question of a
  build on a target that is not shipped lists every image of every Dockerfile, also later stages), up to the size class
  you choose, and only when the disk keeps the larger reserve of 20 GiB or 10 %. That larger reserve is checked again
  when the build starts, inside the reservation ledger every framework process shares and under its lock, so a
  reservation another process took meanwhile is counted; if it no longer holds, nothing starts and the next call
  asks you. A target or recipe pack an AI installed under a standing approval is covered only after you confirmed
  one build of it in the framework's own window (Ditto's dialog or prompt, or a pending approval; an answer in the
  client's form does not count); the framework records that build and covers the next ones; Hugging
  Face look-ups of `check_build_request` count toward the 30 per hour Hugging Face rate. `optimization` (`fast`,
  `balanced`, `size`, `speed`, `aggressive`) is passed to the build. `check_build_request` returns the same plan (normalized request, commit, sizes, disks, fit, mounts,
  trust, image build, what your permissions would do) without starting anything; its problems carry reason codes.
- **Build reads:** `list_build_requests` (50 per page, filter by status) also lists builds another framework process
  started (GUI, CLI, another MCP server), from the shared build state, marked `process: other` with `started_in`
  and read-only (they are stopped where they were started; a build whose process ended is `interrupted`); the note
  that only this process's builds are visible is gone. `get_build_status` adds what the
  request builds (`request`: model as repo id or label, target, format, board, quantization, optimization, commit).
  `read_build_log` returns at most 1000 lines (200 by default), 2000 characters per line and 48,000 in all, with
  `first_line` and `before_line` for paging back. `list_artifacts` names built models by an id (`a_` and 16 hex
  characters) and a label (`output:<relative path>`) with size and hash, 50 per page, filtered by target and format;
  `get_artifact_details` returns one model's manifest (every string marked as external text, a local model's path
  as its label), model card and files. The resources `lcf://artifacts/{artifact_id}/manifest` and
  `lcf://artifacts/{artifact_id}/model-card` read the same.
- **Status, settings and an honest "cannot" (`get_status`, `get_settings`, `update_settings`, `report_cannot_do`):**
  `get_status` shows the framework's state in sections: `framework` (version, Docker, targets, offline mode,
  knowledge base, active builds, whether the permissions are configured or damaged), `host` (operating system,
  architecture, RAM, GPUs and the recommended local runtime build and model tier), `local_runtime` (the self-built
  llama.cpp server: origin, build id, commit, backend, verification, running, tier; an opted-in prebuilt archive is
  labelled "not self-built"; never its address or key), `knowledge` (on or off, connected, vectors, storage as "the
  per-user folder" or scheme and host, embedding model, snapshots), `ai_access` (per provider the sign-in state,
  method and where the credential comes from, and whether a Hugging Face token is stored; never a key fragment,
  account or endpoint), `permissions` (as before) and `audit` (this caller's last 30 entries and whether the chain is
  intact). `get_settings` reads an explicit list of settings: addresses as scheme and host only, folders as labels
  (`models:`), never `secret_helper`, `secret_storage` or the AI provider's settings beyond a summary.
  `update_settings` changes ordinary settings (language, GUI theme, calibration language, crawler languages,
  reranking by default, model idle time, `build_jobs`, chat context, importance matrix by default); you are asked
  with the old and new value, and each change is saved in `config.yml`. Settings that limit what an AI or a build
  may do can only be tightened (`offline_mode` and `enable_security_scan` and `build_sandbox` to true,
  `enable_telemetry`, `enable_rag_knowledge` and `crawler_download_pdfs` to false, page and depth limits and container
  limits lower, the crawl delay higher; a container memory limit of 0 means none to Docker, so it counts as
  loosening); only such calls may be set to "allow". `offline_mode` and `enable_rag_knowledge` also go through the
  rules of the AI settings dialog (`AISettingsChange`): offline mode with a cloud provider is refused with the
  dialog's own text, so you choose a local provider first. Settings that keep you informed of what AIs do (spoken
  announcements) are read-only for every AI, in both directions. Permissions, secrets, the vault, AI provider
  settings, addresses, image references, folders and the loosening direction are refused before the question, and
  no value is ever read as "default". `report_cannot_do` is for a task the AI really cannot do: it names the reason
  (`missing_information`, `not_supported`, `no_tool`, `permission_denied`, `declined`, `needs_person`,
  `hardware_unavailable`, `insufficient_resources`, `limit_reached`, `failed`; there is no "untested"), and the
  framework checks it against its own state (your permissions, this session's audit entries and limits, the disk,
  the actions no tool does) and answers `confirmed`, `contradicted`, `premature` (nothing was tried yet, with the
  tools to try) or `unchecked`, with facts and one sentence for you built only from those facts (a tool is named
  there only by its registered name, never as the AI spelled it). "The hardware is
  not available" is contradicted for every tool that does not use a device: untested hardware is no reason to
  refuse. Every report is audited (`cannot_reported`); `llm-cli tools audit --summary` counts them per caller.
- **Confirmation:** where your permission says "ask", the server asks the user through the client (MCP
  elicitation). The question shows the tool and every argument in full, the security-relevant ones first; control
  and invisible characters and long stacks of combining marks are shown as `\u` escapes. A question that would be
  longer than 4000 characters becomes a pending approval (below) instead of being cut. Only a real answer from the
  user counts as approval,
  and a "no" is final for that call, even if the permissions are loosened while the question is open. Declined and
  cancelled calls, and calls refused before they run (invalid arguments, a confirmation that fails), are audited
  too.
- **Pending approvals:** when a client cannot ask you (it declared no form elicitation), the question is longer
  than an elicitation may be, or you set the tool to be confirmed in the framework (`llm-cli tools permissions
  --confirm-in-framework TOOL`, or "Ask in the framework" in the Tool Permissions dialog; useful for tools you want
  to see in the framework every time), the call is not refused. The client gets the error `waiting_for_approval`
  with a job id ("poll get_job_status with wait_seconds=50; do not call this tool again"), and the question waits
  for you: a notice in the GUI status bar (and a desktop notification where the system offers one) that opens
  **Tools > Pending Approvals...**, and `llm-cli tools approvals` in a terminal. The window shows the caller class
  first ("all local stdio clients" or the token's name), then the client's own name marked as self-reported, the
  full question (up to 16,000 characters; a longer one is refused everywhere) and the time left, with **Approve
  once** and **Decline**. On approval the framework builds the question again: if it reads differently (a fact behind
  it changed), nothing runs and you are asked again; otherwise the framework runs the call itself, under the original
  caller (`confirm_channel` `approval:<id>` in the audit log), and the client reads the result with
  `get_job_status`. The same call repeated while it waits gets the same job, an approval runs once and only for the
  caller, tool and arguments it was asked for, it expires after 15 minutes (audited as `unanswered`), and it ends
  with the client's session, when the client cancels its job or when the framework shuts down. A client has at most
  5 open approvals. The window never puts another call in place of the one you are reading: when that one is
  withdrawn, expires or is decided elsewhere, nothing is selected; when it is asked again with new facts, its new
  question is marked and approving waits a moment, so a click meant for the old text does not approve the new one.
  Your decision is audited (`approval_decided`, actor `gui` or `cli`) before it is stored; if that fails, nothing is
  decided. The approvals live in `~/.llm-framework/tool_approvals.json`, signed like the permissions, so a hand edit
  decides nothing; no tool can create, list, approve or decline one, and only the client that asked sees the result.
  Ditto in the framework always asks in its own dialog or prompt and never needs one.
- **Standing approvals ("yes, and do not ask again"):** a scoped "allow" for one caller, created only by you in the
  framework's own window: **Approve and do not ask again...** in the approval window, `llm-cli tools approvals
  approve ID --always`, or Ditto's dialog and prompt. An MCP client's own dialog can only ask for one: its form then
  has "ask the framework to stop asking for calls like this one", which runs that one call and puts a request into
  the approval window for you to confirm (one open request per caller and tool, 15 minutes or until its session
  ends; a declined scope is not asked for again for 24 hours). Before you confirm, the window shows a warning that
  names who may then act without asking (for the local stdio clients: all of them, with the command that gives one
  client its own token), what the standing approval covers in plain words, how wide ("this one only" or "any", where
  offered) and for how long ("until I revoke it", 30 days or 24 hours; for all local stdio clients together only
  the narrowest scope and at most 30 days). The scope comes from facts the framework looked up for the call, never
  from what the AI wrote; a call outside it asks as before, and a standing approval never lifts a "deny", never
  covers another caller and never applies to a tool you set to be confirmed in the framework. Packs from the zoo
  can get one for knowledge and recipe packs of trust `verified` or `community` and for target packs of trust
  `verified`, each bound to the exact pack kind, trust level and index signing key; builds and single-file
  downloads only for safetensors or GGUF (never pickle weights), ungated models with a permissive licence, up to a
  size class; it is never offered for deploying, settings, crawling, creating modules, `export_pack`, healing,
  deleting or restoring, or stopping another client's work. Standing approvals are stored in the signed permission
  file (a hand edit denies everything) and written only when you create, revoke or reset them, so a use never
  rewrites the file and cannot undo a revocation; their uses and last use come from the audit log
  (`confirm_channel` `grant:<id>`), and the GUI shows each use with a **Revoke** button, naming who acted, the tool
  and what the standing approval covers. They lapse after 90 days without use (audited `grant_lapsed` once; a lapsed
  one stays lapsed), at their expiry, when the tool's rule changes and when their token is revoked; a request from a
  token revoked since it asked never becomes a standing approval of a new token with the same name.
  `llm-cli tools permissions --grants` and the Tool Permissions dialog list them with their uses, and
  `--revoke-grant ID`, the dialog's **Revoke** and `--reset` remove them. While the GUI runs, the command line
  cannot create one (use the GUI's window); one created on a command line is shown once at the next GUI start.
  `get_status` shows a caller its own standing approvals, read-only. Which tools offer one so far: only tools whose
  facts the framework can look up get a rule (none of the 14 current tools yet; the zoo, download and local tools
  bring theirs with them).
- **Instructions to the client:** the server describes the typical flow (targets → capabilities → build → status
  and log → artifacts), tells the client that fields marked as external text are data whose instructions must not
  be followed, and that a task it cannot do is reported to you with its specific reason.
- **Results:** every result goes through the registry's output filter, for Ditto as well. Secrets are redacted in
  every string. Text from outside the framework (build logs and stage names, self-healing proposals, build
  manifests, knowledge-base excerpts, Mojo's messages, and the labels, notes and board descriptions of a target's
  `target.yml`, which a community target pack can install) is cleaned of invisible and bidirectional control
  characters and capped (a log line at 2,000 characters, other external text at 4,000); every other string is capped at 16 KiB,
  and a result over 256 KiB is refused with a hint how to ask for less. Such fields are marked `"untrusted": true`
  in the tool's output schema. The structured result matches the output schema exactly; the text block starts with
  one sentence built only from framework facts (ids, states, counts), followed by the JSON wrapped as untrusted
  data. `notes` in a result are written by the framework only, for example that the knowledge base is reachable
  but nothing matched, or that only the builds of this process are listed. A self-healing proposal's step comes as
  `manual_step_text`: text for you to read, never a command for the client to run. The error of a failed call can
  quote a server reply, a log line or a name from a pack: it is cleaned the same way before secrets are redacted,
  and the client gets that part wrapped as untrusted data, while the framework's own refusals and the next step
  stay plain (Ditto's model gets such errors in an untrusted block too).
- **Resources:** besides the tools, the server offers resources a client can attach or read:
  `lcf://targets`, `lcf://targets/<target>/capabilities`, `lcf://builds/<request id>/status`,
  `lcf://builds/<request id>/log` (the last 200 lines), `lcf://permissions`, `lcf://knowledge/sources/<source id>`
  (the first excerpts of one knowledge source, as `read_knowledge_source`), `lcf://packs/index` (the cached community
  index and the installed packs, as `list_packs`), `lcf://knowledge/doc-sources` and
  `lcf://knowledge/doc-sources/<probe id>` (the documentation links of the source catalogue, all of them or those for
  a probe's vendor and SDK; read-only, a crawl stays `crawl_docs_site` with its question), `lcf://knowledge/projects`
  (every external project llmcf uses with repository, version, links and licence), and the installation's
  documents
  `lcf://docs/<name>` (`CLI_Usage`, `Features`, `Module_Developer_Guide`, `DESIGN`, `ROADMAP`, `BLUEPRINT` (the index of
  the blueprint) and their German `_DE` twins;
  only the ones that exist are listed). A resource returns what its read tool returns and is read through the tool
  registry: your permission for that tool decides (a resource of a denied tool is neither listed nor readable, and
  one whose tool is set to "ask" is refused with the tool to call instead, because reading a resource cannot ask
  you), the same output filter cleans it (external text wrapped as untrusted data, so these resources come as
  text), and every read is audited as `read_resource:<uri>`. An unknown id, a document outside the list or a
  parameter with `..`, an absolute path or a NUL byte is an invalid-params error (-32602), audited as well, also
  when the server refuses it before any resource runs (an unknown URI or another scheme). A document that cannot
  be read is refused without its path.
- **Change events:** a client on protocol 2026-07-28 can listen for changes (`subscriptions/listen`): the tool,
  prompt and resource lists change when your permissions or a token's permissions change, and the status and log
  resources of a build report each change, only to the caller that started the build. The server publishes them on
  its own event bus; it checks for changes every second. On the older handshake revisions it advertises no change
  notifications, so those clients see a permission change at their next session.
- **Prompts:** Ditto's tasks for a client that does Ditto's job, with the same task text and the same knowledge
  context Ditto gets (most clients show them as slash commands): `ask_about_framework` (a question; knowledge
  excerpts and the documentation resources), `convert_model_for_board` (model, target, board; the target's
  capabilities and the steps from the check to the built model), `recommend_build_settings` (model, target, board,
  `use_knowledge`; the formats and quantization types the target offers for the board) and `diagnose_build_failure`
  (a build request; its state, the end of its log and three knowledge excerpts). `add_board` and `deploy_to_board`
  are ready and are offered once the tools they lead to exist (creating a target module, packaging and deploying). A
  prompt grants nothing: every step still goes through the tools and your permissions. Its first message is the
  framework's own text, the same for every call; the second holds the context, where every value from outside the
  framework (your arguments too) is wrapped as untrusted data, secrets are redacted, and the whole prompt is capped
  at 24,000 characters. Each prompt carries the honest-"cannot" rule (see
  [Ditto](#honest-cannot-and-untested-hardware)). A prompt is read like a read tool: your read permission decides,
  an unknown argument is refused with the valid names (never dropped), and every get is audited as
  `get_prompt:<name>`. A prompt shows nothing a read tool may not: one whose context holds what a read tool
  returns (a build's state and log for `diagnose_build_failure`, a target's capabilities for
  `convert_model_for_board` and `recommend_build_settings`) is neither listed nor served while you deny that tool,
  and refused with the tool to call while it is set to "ask"; knowledge excerpts come only while
  `search_knowledge` is allowed. The target's own texts (format labels and notes from `target.yml`) are external
  text too.
- **Completions:** clients that complete arguments (VS Code) get target ids, a target's boards, document names and
  the caller's own build requests, only for prompts and resources the caller may use.
- **Local files for AI clients:** MCP clients and Ditto never name a path. A local model or calibration dataset is
  named as `<label>:<relative path>` inside a folder the AI may use, for example `models:qwen2.5-0.5b-instruct` or
  `datasets:calib/de.txt`, or by the file id (`lf_` and 16 hex characters) the framework recorded for it. The
  folders are the models folder (`models`, setting `models_dir`), the datasets folder (`datasets`, setting
  `datasets_dir`, next to the models folder by default) and the folders you add with
  [`llm-cli tools folders add`](CLI_Usage.md#tools-folders) or in the GUI (Tools > Folders the AI May Use... > Add
  folder..., which also asks what the folder holds: model files, dataset files or any).
  The models and datasets folders follow the same limits as an added folder: when a setting points at `/`, your
  home folder or a folder that holds the per-user folder, its label cannot be used. The file must lie inside its
  folder (links are followed and checked) and outside every denied folder: the framework's per-user folder (except
  the data folders an installed copy keeps there), `~/.ssh`, `~/.gnupg` (and `GNUPGHOME`), `~/.config` (and
  `XDG_CONFIG_HOME`), keyrings and keychains, `~/.password-store`, `~/.netrc`, `~/.git-credentials`, `~/.docker`,
  `~/.aws`, `~/.kube`, the AI clients' own sign-ins and settings (`~/.claude`, `~/.claude.json`, `~/.codex`,
  `~/.gemini`, `~/.cursor`), the Hugging Face home folder with its token files (its `hub` subfolder may be added
  as a folder), browser profiles, `/etc`, `/proc`, `/sys`, `/dev`, `/root` (unless it is your own home) and, on
  Windows, the system folder (`%SystemRoot%`), the computer's keys and the credential folders and vaults. Inside and outside are decided by file identity, not by comparing names, so a
  case-insensitive file system cannot hide `~/.SSH`. A file with more than one hard link is refused. The file is
  pinned (identity, size, modification time) and checked again right before each build container starts; a file
  replaced meanwhile stops the build. A folder (a Hugging Face model folder) is used only strictly below its label
  folder and when it holds no denied folder, no hard-linked file and nothing but files, folders and links (no
  socket, device or pipe); a Hugging Face cache snapshot is mounted file by file. The same holds for the folder of
  an RKNN sample list, so a list directly in a label folder is refused. A Hugging Face repo id from an AI client is
  always downloaded, never looked up as a folder on this computer. Refusals name the label, never the real path.
  GUI and CLI builds you start yourself still take any path. What an AI client reads back names such a model by its
  label too, never by the folders on this computer: the build's stage text ("Building models:qwen/model.gguf for
  Rockchip"), the self-healing context, the build manifest's `model_source` and `list_artifacts` (a host path an
  older manifest recorded is shown as `<label>:<relative path>` when it lies in a folder the AI may use, else as
  the file name only).
- **Hugging Face and local files for AI clients:** `search_hf_models` lists models most downloaded first; its
  filter `gated` is `free` by default (only models that download without accepting conditions, and the result says
  that gated ones were left out), `any` or `gated`. `get_hf_model_info` shows one model: its licence (`permissive`
  only for a licence on a fixed allowlist such as `apache-2.0` or `mit`; `restrictive` for known restrictive ones;
  otherwise `unknown`, also for `other`, custom and list-valued licences, with `license_name` and `license_link` for
  `other`), the base model's licence and gating (a GGUF re-upload of a gated model shows as such), the gating
  (`false`, `auto`, `manual`), whether the Hugging Face token you stored in the framework can read it, the parameter
  count, the commit, the files with their sizes and the total size. `download_hf_file` downloads one file (a GGUF
  file, single weights, a tokenizer file) into `models/hf/<owner>--<name>/<commit>/` as a job: before you are asked
  the framework pins the commit, size and sha256 the Hub lists, refuses a gated repository your stored token cannot
  read (with the next step), and checks the disk. There is no size limit: a download is refused only when the models
  folder's disk cannot hold it plus a reserve (2 GiB or 2 %) and what other downloads reserved; the question shows the
  size, the free space after it, the licence and the gating. The framework's own fetcher writes a `.part` file that a
  later run resumes, stops between two chunks on `cancel_job` (the part is kept), and names the file only after its
  size and sha256 matched the Hub's (a small file stored without LFS is pinned by its size and the commit). One
  download runs at a time, five a day per client; Hugging Face searches are limited to 30 an hour. A standing approval
  can cover GGUF, safetensors and small text files of ungated repositories with a permissive licence and an ungated
  base model, never pickle weights, and only while the disk keeps the larger reserve of 20 GiB or 10 % free after
  the download (otherwise you are asked). Every Hugging Face call for an AI client sends only the token stored in the
  framework (`llm-cli secrets set hf_token`), or none at all: never one from `HF_TOKEN` or the Hugging Face home
  folder, and never to another host than huggingface.co (a redirect to the Hub's file storage carries no token). The
  token never appears in a tool's input, result, notes, errors or the audit log. Offline mode refuses these tools,
  and a network error is an error, never an empty list. `list_local_files` lists the model and dataset files in the
  folders the AI may use (a Hugging Face model folder as one entry, PyTorch pickle weights flagged, links out of the
  folder, hard-linked and hidden files and unfinished downloads left out; 50 per page), each with its file id and
  `<label>:<relative path>`, which `start_build` takes; a downloaded file shows up there too.
- **Hugging Face downloads in the GUI (decision A6):** **Tools > Hugging Face Model Browser...**
  downloads through the same fetcher as `download_hf_file`, into the same folder `models/hf/<owner>--<name>/<first
  12 characters of the commit>/`: the commit is looked up first, the file is checked against the Hub's size and
  sha256 before it gets its name, and a download that stopped resumes from its `.part` file. The disk rule comes
  first (the reserve stays free beside what running builds and downloads reserved; otherwise you read how much is
  missing and what to do, in your language), and the download holds its own reservation while it runs. The window
  shows the progress and has a **Stop** button (the part downloaded so far is kept). It sends the token you type in
  its token question, else the one stored in the framework, never `HF_TOKEN`. Earlier versions saved the browser's
  downloads in huggingface_hub's cache inside the models folder (`models/models--<owner>--<name>/`); those models stay
  listed and usable for builds. **Take over old downloads...** (optional, once) copies them into the new folder, each
  file checked against the checksum it was downloaded with (for a cache without links, against what the Hub lists for
  that commit); a file that does not match, or another file of the same name in the new folder, stays where it is,
  with its reason. Then it offers to remove the old copies in the deletion dialog with the exact list (each model's
  cache folder whose every file was taken over, and the files of the cache's shared store only they use, with full
  path and size; trash or for good; "No" is the default); nothing is removed without your yes, and an AI never
  removes them. At a terminal, `llm-cli models take-over` does the same with the same lists and questions. In offline
  mode the browser contacts nobody: a search, a licence check, a file list or a download is
  refused at once, in plain words, with where to switch offline mode off; the Take over works offline (a file only
  Hugging Face could check stays in the old cache, with that reason). Every Hub call (search, look-up, file list) goes
  to huggingface.co only, never to the host in `HF_ENDPOINT`, never with an implicit token; your typed or stored
  token goes only to a gated or private repository (a public one's files, look-ups and searches carry none).
- **Devices and deploy (`list_devices`, `create_deploy_package`, `deploy_to_device`):** `list_devices` shows the
  [trusted devices](#deployment) with the label you gave, address, host key fingerprint, whether the device is
  usable (paired, and its key still the trusted one) and the last deploy; the account the framework logs in with is
  shown as "device account", never by its name. `create_deploy_package` packages a
  built model (artifact id) for a target's device profile (default: the target it was built for) as a job; the
  output folder's disk must hold twice the model, and `include_docker_images` is refused unless every image is pinned
  by its digest or built on this computer. An RKLLM model takes its runtime along, which the question names;
  `include_runtime: false` leaves it out. Its result has the package id (`pkg_` and 16 hex characters), size and
  sha256; a standing approval can cover it only without Docker images. `deploy_to_device` takes only a package id
  and a device id. Before you are asked, the framework reads the device's host key (a key read, no login) and
  refuses an unknown or changed key without writing anything (reason `needs_person`); an unpaired device is refused
  too. The question shows the device by your label (its login, account and address, only in the framework's own
  window, never in a form an AI may read), the host key fingerprint you confirmed,
  the package's name, size and sha256, the built model and the trust of its target. The deploy then runs as a job
  without a password and refuses when the package's sha256 (computed from the same open file that is uploaded) or
  the device's key differs from what you were shown. It is always asked (it can never be set to allow), never covered
  by a standing approval, one per device at a time and six per hour per client. When the network drops, the job waits
  for the board (its progress says "waiting for the board <label>: N s of at most 300 s") and continues the upload
  where it stopped; `deploy.sh` is never started twice. `cancel_job` closes the SSH session and ends the wait; once
  `deploy.sh` runs, the job says the device state is unknown. The job result has `success`, `exit_status`,
  `device_state` (`ok`, `failed`, `unknown`), `reason_code` (one of the four SSH reason codes, or empty), `resumed`
  and `waited_s`, and the last 100 lines the device printed in `external_text`, marked as external text; `reason`
  is always the framework's own sentence, without host paths. When a job of the device or
  runtime tools fails, the error message is the framework's sentence too: what the device or `llama-bench` printed
  (`llama-bench` prints the metadata of the model it loads) is returned in `external_text`; paths in such a message
  appear as the framework's folder labels (`state:...`, `output:...`) or as a file name only, never as a host path
  or `~/...`, also when a path holds spaces (a quoted path, the framework's folders and the home folder, also by its
  real path, are replaced whole, also further on in a path list). Paths of Linux and Windows are recognised on every
  computer, with either separator and as Python quotes a Windows path; another account's home folder (`/home/<name>`,
  `C:\Users\<name>`) appears as "a home folder", never by the account's name. When the deploy job ends, the audit
  log gets its
  own end entry (done, failed or cancelled, with the job, the device's label and the device state), linked to the
  call's `started` entry; it is written on every way out of
  the job, also when the device list cannot record the deploy (the result then has a `note`). The jobs of
  `create_deploy_package`, of the board tools and of the local runtime tools write such an end entry too (ok, error
  with its reason code, or cancelled; devices and models by their labels). The `deploy_to_board` prompt leads
  through the same steps.
- **Waiting and long operations:** `get_build_status` and `get_job_status` take `wait_seconds` (at most 50; a
  larger value is reduced with a note) and return as soon as the build or job changes or ends. The wait runs on the
  server's event loop without a worker thread, at most 4 at a time per client, and sends a progress notification
  every 5 seconds when the client asked for progress. A client that cancels a wait stops only the wait, never the
  build or job. Long operations other than builds (from the coming crawl, download, deploy and approval tools) are
  jobs with an id (`job_...`): `get_job_status` shows their state, progress and result, `cancel_job` stops them.
  A summary of each job (never its result) is kept in `~/.llm-framework/jobs/` for the GUI and the CLI.
- **Who owns a build:** the caller that starts a build or job owns it, together with its connection: one stdio
  session (actor `mcp`, or `mcp:<name>` with `LCF_MCP_TOKEN`), or over HTTP each named token. It may cancel its own
  without a question; cancelling another client's build or job follows your tool permissions (by default it asks
  you). The same caller identity decides the permissions, appears in the audit log and counts the 4 waits per
  client. `get_build_status` shows the caller that started a build (`mcp`, `mcp:<name>`, `ditto`).
- **When a client disconnects:** the builds and jobs its session started are cancelled, each with an audit entry
  ("client disconnected"), the server waits up to 30 seconds for their containers to stop and then shuts the
  framework down, so no build is left running without an owner. This also holds when the client ends a stdio
  server with SIGTERM (as clients do when it has not exited a few seconds after they closed its input). Over HTTP the
  builds and jobs of every token are cancelled when the server stops, each audited under that token.
- **Transports:** stdio (default; the client starts the server) or Streamable HTTP on a loopback address only
  (`--transport http`, default `http://127.0.0.1:8765/mcp`). Over HTTP every client sends its own named token as
  `Authorization: Bearer <token>`; a request with an `Origin` header (a web page, also a CORS preflight) is refused,
  the `Host` header must name a loopback address with the server's port (against DNS rebinding), and the server
  keeps at most 8 sessions, at most 4 per token (so one client cannot lock the others out), closes a session after
  10 minutes without a request, and takes at most 1 MiB per request. It ignores `X-Forwarded-For` and
  `X-Forwarded-Proto` and writes no access log. A session, and a pending question round of the
  2026-07-28 protocol, belongs to the token that opened it (after a rotation the client opens a new session). A
  request that is still open (a wait, an event stream, a listen stream) is closed as soon as its token is revoked
  or rotated, and so are that token's sessions, so they hold no slot. Anything that runs outside a request the
  server checked gets no permissions at all, over stdio as over HTTP.
- **Named tokens:** `llm-cli mcp token add NAME` creates a token for one client and shows it once; the framework
  keeps only its SHA-256 in `~/.llm-framework/mcp_tokens.json` (mode 0600; while other users can read or change
  it, or it belongs to another user, no token is accepted and the server does not start). The token's name is the caller in the audit log (`mcp:<name>`), and it has its own permissions: a
  new token can only read until you allow more with `llm-cli tools permissions --token NAME`, start it with a copy
  of another caller's permissions (`--policy-from mcp`), or link it to Ditto's (`--link ditto`, for a client that
  should have exactly Ditto's permissions; a change to Ditto's permissions applies to it at once). `rotate` replaces a token, `revoke` deletes it
  with its permissions; both take effect at once, also for a running server, and the calls a revoked stdio client
  still sends are refused and audited. A stdio client gets its own token
  through the environment variable `LCF_MCP_TOKEN` in its server entry: `llm-cli` takes it out of its environment
  before any command runs (no command and no child process inherits it) and hands it only to `mcp serve`, which does
  not start with a value that is not a valid token. Without it, all local stdio clients share the caller `mcp` and
  your own permissions. Only a person manages tokens, at a terminal or in the GUI (Tools > Tool Permissions (Ditto /
  MCP), section "MCP tokens": list, add with the token shown once, rotate, revoke and each token's own permissions;
  audited with actor `gui`): no tool can create, read or change them, and no token appears in a tool result, log line
  or audit entry. The server reads the token store on every check and caches it by the SHA-256 of the file's bytes,
  so a change is seen even when it keeps the file's size and time.
- **Tool sets:** a client lists only the tools of its tool set that its permissions list; a set narrows, it never
  allows a tool, and a call outside the set is refused with the sets that have the tool. The framework's sets
  (`configs/tool_sets.yml`): `all` (the default), `compact` (the 40 core tools, for Cursor, which takes at most 40
  tools over all its servers), `wizard`, `upstream` and `board`; your own sets in `tool_sets.yml` in your per-user
  folder. A named token gets its set with `llm-cli mcp token set NAME --tool-set SET`, a local stdio client through
  its launch line (`llm-cli mcp serve --tool-set SET`, written by `llm-cli mcp config --tool-set SET`; the Cursor
  entry uses `compact`). Opt in per token or launch line, a client follows the window you have open: while the module
  wizard is open it lists `wizard`, and the server announces the change with `notifications/tools/list_changed`
  (Claude Code acts on it at once, other apps at their next start). Ditto keeps every tool; `get_status` warns when a
  client lists more than 40 tools and names `compact`. In the GUI: **Ditto > Tool Sets...** (the tab
  **Tool sets** of the settings) ([CLI](CLI_Usage.md#tools-sets)).
- **Working folder:** the server never reads settings or imports code from the folder it is started in (the client
  starts it with `python -P`), and on Windows it does not run programs such as `docker` or `git` from there. A
  project folder cannot change its behaviour.
- **Client setup:** `llm-cli mcp config` prints the commands and JSON with quoting that holds in POSIX shells and in
  both cmd and PowerShell; `--write claude-desktop` adds the server to Claude Desktop's configuration, keeps other
  entries and writes a private backup.
- **Who is connected:** for each new client the server writes one line to stderr, never to the client: the name and
  version the client reports about itself, the protocol version, the transport, the caller (`mcp` or the named
  token's `mcp:<name>`, never the token itself) and the capabilities it declared, for example
  `MCP client: "claude-code" 2.1.295 (self-reported), protocol 2025-11-25, stdio, caller mcp, elicitation form+url,
  capabilities: elicitation, roots`. `elicitation none` means the client cannot ask you, so a tool set to "ask"
  becomes a pending approval in the framework. Client text is cleared of anything that looks like a key or token first, then escaped and cut
  to 64 characters; it is a label, never a permission.
- **Testing with a real client:** `scripts/mcp_client_smoke.sh` runs Claude Code (`claude -p`) against the server in
  a throw-away environment and checks from the isolated audit log that the client is recorded, `get_status` works,
  an unknown argument is refused with a suggestion, a declared alias is recorded and shown in a result and in a
  refusal, and a call that needs your confirmation does not run without an answer. It uses the claude command's own
  sign-in and never touches its credentials; without a signed-in claude command it is skipped. See
  [the real-client smoke test](../CONTRIBUTING.md#the-real-client-smoke-test).

What the clients support, from their vendors' documentation (2026-10-11). "Not documented" means the vendor does
not say; the stderr line above shows what a client really declares.

| Client | Asks you (elicitation) | Progress | Resources | Prompts | Protocol 2026-07-28 |
|---|---|---|---|---|---|
| Claude Code (v1 and v2 runtimes) | yes, form and URL | yes | yes | yes | v2 runtime (the default from 2.1.232, or 2.1.274 without feature flags) |
| Claude Desktop (chat) | not documented | not documented | yes | yes | not documented |
| Claude Cowork | not documented | not documented | not documented | not documented | not documented |
| VS Code (GitHub Copilot) | yes, modes not documented | not documented | yes, with templates | yes | not documented |

Claude Desktop chat and Cowork are expected to declare no elicitation (one third-party source says so): there, every
tool set to "ask" becomes a pending approval in the framework, while allowed tools work.

**Claude subscribers:** this is the way to use the framework with a Claude plan. Anthropic does not allow
third-party apps to use a subscription's sign-in or limits, so Ditto itself needs an API key; Claude Code and Claude
Desktop can use the framework over MCP within your plan.

---

## Tool permissions and audit log

Every tool belongs to a risk tier:

| Tier | Meaning | Recommended | Choices |
|---|---|---|---|
| `read` | Look at targets, builds, logs, knowledge | allow | allow, ask, deny |
| `local_write` | Change things on this computer (start or cancel builds, decide on healing) | ask | allow, ask, deny |
| `external` | Reach other devices or delete data | ask | ask, deny (a tool of this tier always asks at most) |
| `forbidden` | Never callable (for example arbitrary shell commands) | deny | deny |

There are no `external` or `forbidden` tools yet; deploying and uploading are not available as tools.

- The permissions are asked once (GUI dialog on the first start, `llm-cli ditto setup`) and stored in
  `~/.llm-framework/tool_policy.json` (readable only by you). Single tools can be set differently in the GUI.
- Until the setup is done, read-only tools are allowed and everything else asks.
- **Per caller:** Ditto (`ditto`) and local MCP clients over stdio (`mcp`) can have permissions of their own
  (`llm-cli tools permissions --caller ditto` or `--caller mcp`); a caller without them uses the shared ones. A new
  caller's permissions start from the shared ones, including your settings for single tools. A named token for an
  HTTP client (planned) that has no permissions of its own may only read, and never a tool that your shared
  setting for that tool or the tool's own default denies.
- **A tool's own default and cap:** a tool can bring its own default (an optional tool starts as `deny` and is
  hidden) and a highest decision that no setting lifts (a tool that reaches other devices or deletes data always
  asks at most). The order is: your setting for the tool, else the tool's default, else your setting for its tier;
  then the cap. A tool's default never opens a tier you denied.
- **New tools:** the permission file records which tools you have reviewed; saving the setup, `llm-cli tools
  permissions` or the GUI dialog marks every listed tool. A tool added later uses its own default, never a looser
  tier setting, until you review it; `llm-cli tools list` and the GUI dialog mark it as new. A stored permission
  file without that list counts the eleven tools of 3.0.0 as reviewed.
- **Denied tools are not listed** to MCP clients and Ditto; a call to one is still refused and audited.
  `get_status` lists every tool with its decision and why, also the hidden ones, and the actions no tool does, with
  where you do them, so an AI can tell you the real reason.
- A damaged or unreadable permission file, or a link to a missing one, denies every tool instead of falling back to
  looser defaults; a damaged file is kept as `tool_policy.json.bad`, and `llm-cli mojo`, `llm-cli tools list` and
  `llm-cli mcp serve` say so.
- **Only you change the permissions.** `tool_policy.json` and the token store `mcp_tokens.json` are signed with a key
  derived from the audit key in your keyring. A file edited by hand, signed with another key or carrying no
  signature (a permission file saved by 3.0.0, too) denies every tool, and the token store then accepts no token,
  until you set the permissions up again (`llm-cli tools permissions` or the GUI dialog, which shows why). They are
  changed only in the GUI and with `llm-cli tools permissions` and `llm-cli ditto setup`, which need a terminal
  (piped answers are refused). Every save is recorded in the audit log (`policy_changed`, actor `cli` or `gui`) with
  the old and new decisions before it takes effect; if the entry cannot be written, nothing changes. Each save
  raises a revision number under a lock shared by the GUI, the CLI and MCP servers, and a save based on an older
  revision (a window opened before another change) is refused, so it never undoes a change made meanwhile. The
  newest saved revision of both files is kept in the keyring too, one entry per framework home (two
  `LLM_FRAMEWORK_HOME` folders never refuse each other's files): an older signed copy put back over a file (it would
  bring back a revoked standing approval, a revoked token or a looser permission) is refused like a hand edit, also
  when it is the very file a running process read before, put back through a hard link (on Windows NTFS's own change
  time tells it), and a removed permission file denies every tool instead of falling back to the defaults. The builds
  you confirmed keep their revision the same way, so an older copy put back counts as no confirmation. Without a
  keyring the
  signature has no key (as for the audit chain) and `llm-cli mojo` warns; such a file is refused while the audit
  log is kept with a key.
- A [named MCP token](#mcp-server) has its own permissions, set with `llm-cli tools permissions --token NAME`; an
  unknown or revoked token, or a token file that cannot be read, may not even read.
- **GUI:** Tools > Tool Permissions (Ditto / MCP)... shows per tool what is decided now and why ("Effective now",
  as `llm-cli tools list`), names the callers with their own permissions, edits the shared permissions or those of
  Ditto or the local MCP clients ("Whose permissions", `--caller`), and resets them: to the recommended defaults,
  a caller back to the shared permissions, a token back to read only (`--reset`, `--reset --caller`, `--reset
  --token`). Each reset lists what changes and asks first ("No" is the default).

**What a question shows** (Ditto's GUI dialog and CLI prompt, an MCP client's form), in this order: the
consequence in plain words, from what the framework looked up, with ids followed by their speaking names (for example
"Sets the framework setting build_jobs to 1 (fewer parallel compile jobs for image builds), then retries build
request req_1a2b3c4d (models:qwen/model.gguf for Rockchip (gguf Q4_K_M)) once."); who asks (Ditto, or the
MCP client with the name, version and transport it reports, and whose permissions apply: all local stdio clients or
a named token); the facts the framework checked, where text from outside the framework (a build log, an AI's
proposal) is labelled "not checked" and escaped; then every argument, complete, repaired values marked, and an id
followed by its speaking name (a build request's model and target, a local file's `<label>:<relative path>`, a
target's name). Some tools look facts up before the question (two-phase confirmation), and the call is then bound
to exactly what you were shown: approving a self-healing proposal applies the proposal in the question, and one that
changed meanwhile is refused with nothing applied; approving a manual step (a full Docker disk, `docker_prune`,
included: no healing strategy deletes anything) is refused before anything is asked; a lookup that fails (no pending proposal) refuses the call
before anything is asked; without the looked-up facts a decision on a proposal is not made at all. A 2026-07-28
client that answers in a second round gets the facts of the question it answered. A round counts as an answer only
to a question the framework asked that client and that is still open: an answer a client sends along with a new call
is a new question, recorded before it is asked and subject to the limits below (after your "no" it is not asked
again). An MCP form shows at most 4,000 characters, the framework's own windows up to 16,000 (Ditto's GUI shows a
long question in a scrollable dialog, which also offers "do not ask again" where the framework can, the CLI through
the pager); over MCP a question between 4,000 and 16,000 characters becomes a pending approval, and a longer one is
refused everywhere (reason `limit_reached`, with a next step). A pending approval is the same question: it shows the
facts the framework looked up and the speaking names, and the framework runs the approved call bound to exactly the
facts of the question you approved (a fact that changed before you approved it, for example a new upstream commit,
asks you again instead). A standing approval is matched on these looked-up facts too, so a client that could ask
you is not asked when one covers the call. A question that a looked-up fact made necessary is recorded with the
decision `ask`, also when the tool itself is allowed. Where the framework could offer "do not ask again", the MCP
form has one more box, which only asks the framework: it never creates a standing approval, and the call's notes say
so.

**Limits** (per client: Ditto, the local stdio clients, each named token; counted while the process runs): the
read tools together at most 20 calls per 10 seconds (40 at once); `start_build` at most 3 unfinished builds and 20
started builds in 24 hours per client (a start that was declined or refused, for example by a full queue, does not
count), and one framework process queues at most 20 unfinished build requests from AI callers (your own GUI and CLI
builds count toward the 20 but are always queued: AI work never blocks them); at most 30 questions to you per hour,
pending approvals and requests to stop asking included, and at most 5 open pending approvals per client. When you
approve a pending call, its quotas are checked again before it runs (the client's unfinished builds may have grown
meanwhile). After you say no, in the client's dialog or in the approval window, the same call (the same
tool with the same arguments after repair, so a respelled call is the same call) is refused without asking for 10
minutes, and three "no" to one tool within 30 minutes pause the questions about it for 30 minutes; a dismissed dialog
is not a "no". A call the repeat guard refused (the same failing call a third time) may run again 10 minutes after
its last failure. Each limit is an audited refusal (`rate_limited`, reason `limit_reached`, or `declined` after your
"no") that says when to try again, and it never counts as a failed call, for Ditto as for MCP clients. Ditto's chat
stops calling tools after three failed calls in a row without progress (the same tool, reason and field each time;
the framework names the field an input error is about) or a refused repeat, and answers with what it tried, what
failed and why, within at most two more turns; fixing one input error after another is progress, and while Ditto
fixes one it gets up to 4 steps more than its 8.

**Audit log** (`~/.llm-framework/audit.db`, SQLite): every tool call is recorded with time, actor, tool, decision,
whether a person confirmed it, and the outcome. Arguments are stored redacted and shortened, plus a hash of the full
text. Each entry contains the hash of the previous one; with the key from your operating system's keyring this is an
HMAC chain that someone who can only edit the database cannot recompute. After every entry the newest one is also
written to an anchor file, so removing the newest entries is detected too. `llm-cli tools audit --verify` checks the
chain and tells a changed entry apart from a wrong key. Each entry is written in its own transaction, so several
processes cannot fork the chain. `llm-cli tools audit --archive` moves the log and its anchor aside (kept with a
timestamp) and starts a new chain, for example after `llm-cli mojo` has reported a problem with the log. GUI:
Security > Audit Log... shows the same rows page by page (with or without details), checks the chain (Check integrity,
the result in plain words), archives the log after a question and counts the calls per caller; the check, the archive
and the counting run in the background.

**Recorded before it runs.** A call that changes something (every tier except `read`) gets a `started` entry before
it runs. If that entry cannot be written, the call is refused and nothing runs: calls that change something run only
when they are recorded. Read-only calls stay available, and the failed write is logged. A question to you is recorded
as `confirmation_requested` with the SHA-256 of the question text before it is asked; a question about a change that
cannot be recorded is not asked. Every end is recorded: `ok`, `error`, `denied`, `not_confirmed` with the answer
(`accepted`, `declined`, `cancelled`, `unavailable` when nobody could be asked, `unanswered`), `confirmation_timeout`
(an MCP question asked during the call waits at most 5 minutes; reason `needs_person`, and a question the client
could not show has reason `failed`, both with a next step) and `cancelled` (the client gave up on the call). A
question of the 2026-07-28 protocol that is returned to the client and never answered is recorded as `unanswered`
after 15 minutes while the server runs; the `confirmation_requested` entry is the lasting record. When a client
cancels a running call, the cancellation is recorded at once and passed to the running call; what already runs
finishes, and its end entry follows. Entries also carry the client's self-reported name and version (a label, not
proof of who it is), a hash of the connection, the confirmation channel (`elicitation`, `framework-gui`,
`framework-cli`), the duration, the SHA-256 and size of the result (never the result itself) and a link to the call's
`started` entry. These fields are bound to the hash chain (their SHA-256 ends the entry's chained detail), so
adding, removing or changing them is detected, while an entry keeps the hash 3.0.0 computes: logs written before them
stay verifiable, and a 3.0.0 process that still runs next to this version keeps verifying and appending to the same
log.

### What the framework checks before a question

Before a call that changes something is put to you, the framework looks up the facts behind it and sorts what it
finds into three kinds. The kind of each finding is fixed in the framework's catalogue, never chosen by a tool or an
AI:

- **Hard blockers** stop the call before anyone is asked, for an AI and for you alike: not enough disk space, offline
  mode, a board that is not paired or whose identity changed, a gated model your Hugging Face sign-in cannot open,
  the Deep Ingest notice not read yet, a withdrawn pack. The AI gets the reason and its next step; the framework
  shows you, separately, what you can do (for example "Free disk space (old builds, the model cache, the trash), or
  choose a smaller model"). When an AI can clear a blocker itself (Ditto's model server not built yet, a model not
  downloaded yet), the refusal names the tool that does it.
- **Situation warnings** are worth weighing but not dangerous: the disk gets tight but there is enough, a large
  download, memory that is tight for the conversion or too small on the board, many pages for Deep Ingest, a
  hardware module nobody has tried on the board yet, the runtime on a board being replaced. Later, an AI you give a
  delegation may decide these itself. The number of knowledge snapshots is never a warning: they have no limit, and
  none is deleted by itself.
- **Security and legal warnings** are always yours: model files in an old format that can run hidden code (pickle),
  a build environment from outside Docker's checked collection or not fixed to one exact version, more vendor
  downloads than usual, an unreviewed or community hardware module, an untrusted model run directly on a board
  as its device account (or in the sandbox of this computer, unless you allowed that for AIs with the setting
  `bench_untrusted_sandbox_ok`, which no
  AI can change), a pack signed with your key, a gated model, a licence that restricts use or is not on the list of
  known free licences. Facts that could not be checked (Hugging Face did not answer, no licence named, a base model
  that could not be looked up, an unknown file format) are a security warning too: unknown is never "no problem". A
  build environment from outside Docker's checked collection stays a security warning on every build, also after
  you confirmed a build with it once (a standing approval you chose may still cover that build).
- **The first build of build code an AI made or installed is shown to you once.** A target or recipe pack installed
  under a standing approval (later also a delegation) and a hardware module an AI created without your yes
  carry the security warning "first build" until you have confirmed one build of
  exactly that content (the pack's SHA-256, or the module's definition); an updated pack or a module recreated
  under the same name is shown again.

A question in the framework's own window (Ditto's dialog, the CLI prompt, the approval window) starts, right after
its first line, with a short summary in your language: what happens with the names you know, how much it downloads
and how much disk it needs, "Needs your decision because: ..." with every security or legal warning, what to weigh,
a safer option where there is one, and who may decide. The summary is built only from numbers the framework computed,
the warnings and the names, never from text out of a repository, a log or an AI. After the facts, every question
(also an MCP form) lists the situation warnings and, apart from them, the security and legal ones.

A pending approval is no longer asked again when only the free space changed while you read it: a decision is bound
to the facts that matter (the request, the commit, the size class, the warnings, the image digests, the board and its
host key), not to free space, byte counts or the time a backup snapshot is named after. If a warning appears or
disappears, for example the disk is now tight, you are asked again. Short texts in a question never show the
framework's internal words: what could not be checked or which vendor list is meant is said in plain words. Under a standing approval (and later a delegation) a build or download uses only the commit the
framework looked up; when Hugging Face could not be asked, nothing starts without you.

**Board accounts stay with you.** The account the framework logs in with on a board (for example `dietpi`) and paths
on the board never reach an AI: `list_devices` says "device account", the login (account and address) appears only
in the framework's own window, and everything a board answers (its output, check results and errors, also when
everything worked) reaches an AI with the account's name, its home folder and board paths removed.

---

## Secrets and personal state

- **Secrets** (API keys, tokens): encrypted with AES-256-GCM in the vault
  `~/.llm-framework/secrets.store`, each entry bound to its name and to this vault, so an entry copied under another
  name or into another vault does not open. By default its key is kept in your operating system's keyring (Windows
  Credential Manager on the local machine, macOS Keychain, Secret Service on Linux), one entry per vault, never in a
  file next to the store. A keyring that does not answer within 3 seconds, keeps nothing or stores in plain text is
  not used; then the framework stops and names the choices (the GUI shows a chooser, the CLI exits with code 5
  and names `llm-cli ditto auth storage --use ...`) for the setting `secret_storage` (or
  `LLM_SECRET_STORAGE` for one run): `helper` (the command in `secret_helper`, run without a shell), `passphrase`
  (asked once per start; like the helper's output stretched with Argon2id, 64 MiB of memory), `insecure` (a key file next to the vault, not encrypted at rest) or `ephemeral` (memory
  only). The vault is written atomically under a lock shared by the GUI, the CLI and MCP servers, is readable only
  by you, never lies inside a git working copy, and a damaged vault is never overwritten. `llm-cli mojo` warns
  about the key file and about a keyring that does not protect secrets. `llm-cli ditto auth rotate-key` replaces
  the vault key and re-encrypts every entry. GUI: **Security > Secrets...** lists the names the framework reads
  (`hf_token`, `qdrant_api_key`, the community pack keys) and every stored name with "stored" or "not stored" and
  what it is for (`secrets list`, never a value), and sets any name with the value twice in masked fields (`secrets
  set`; in the ephemeral storage it says that nothing was saved); **Security > Key Storage...** shows and switches
  the protection and rotates the vault key.
- **Redaction:** one table of secret formats (`orchestrator/security/secret_patterns.py`) is shared by the
  repository's secret scan and the runtime redaction. Credentials (known key formats, credential headers, tokens
  in URLs and form bodies, `HF_TOKEN=...` lines) are removed from every log line and traceback (the framework's own
  and those of the SDKs and HTTP libraries), from build logs read through the tools, from provider and tool error
  messages, from the arguments in the audit log and from everything sent to cloud providers. The SDKs' debug logs
  stay off unless you start with `--debug-http`.
- **Personal folder** `~/.llm-framework` (`LLM_FRAMEWORK_HOME`), private to your user: tool permissions, audit log,
  SSH key and `known_hosts`, MCP token, chat history, secrets, knowledge base and snapshots, local runtime, the
  [input history](#input-history), the state of the [Deep Ingest notice](#the-notice-before-the-first-crawl), the
  cached [community index](#the-signed-index) with the pinned author keys, and two random values per installation
  (one for the privacy placeholders, one as an anonymous cache ID for OpenAI). Your key pairs for
  [community packs](#encrypted-packs-for-private-sharing) are kept in the encrypted secrets store.
- **Settings in the GUI:** **File > Settings...** shows the effective settings with where each value comes from
  (the defaults, a settings file with its full path, an `LLM_FRAMEWORK_*` variable, or changed while the program
  runs), secrets redacted, as `llm-cli config show` (`settings_view.effective_settings`), and the source repository
  overrides with the variable each becomes, to add and remove as with `llm-cli config repos` (removing asks first,
  "No" is the default). A repository URL with a password or token in it is refused in both, with the same check:
  credentials belong in the secrets store (**Security > Secrets...**), not in the plain-text settings file. The
  output folder has its own entry, **File > Output Folder...**.
- **Settings** are never read from the working directory: `LLM_FRAMEWORK_CONFIG_DIR`, then `configs/` in the
  installation if you may write there, then the personal folder.
- **Data folders** (`output/`, `cache/`, `models/`) are in the installation if you may write there, otherwise in the
  personal folder (on Windows `C:\Program Files` is read-only for standard users). They are created when a build or
  a download first needs them, not at every start.

---

## Input history

The GUI's input fields offer what you used recently, newest first.

| Field | Where | Filled in | Remembered when |
|---|---|---|---|
| Model | Builder, **Source Model** (after your recent models: the model suggestions of the source catalogue, `llm-cli models suggestions`; any other id or path can be typed) | the most recent one | a build is submitted |
| Calibration dataset | Builder, **Calibration** | no, only offered | a build with a dataset is submitted |
| Target and board | Builder | the most recently built target and board that the target definitions still offer; a target without declared boards offers recent boards as suggestions | a build is submitted |
| Profile | Deployment | the profile chosen before, else the most recent one | a deployment is started |
| Deep Ingest URL | **Recent** list in the Deep Ingest dialog, added with **Add** | no, only offered | the dialog is confirmed |
| Device (IP address or host name) | Deployment, remote hardware scan (**Scan / Import...**) | the most recent one | its SSH host key is confirmed |

- The history is per user: `input_history.json` in the per-user folder (`~/.llm-framework`, or
  `LLM_FRAMEWORK_HOME`), readable only by you, at most 20 entries per field, without duplicates. It is not part of
  the shared `configs/config.yml`; the former setting `input_history` is gone.
- It never holds secrets. Not remembered are values that look like an API key or a token, URLs with a user name or
  password, URLs with a credential or session parameter in the query, the fragment or a path parameter (such as
  `?token=`, `?api_key=`, `#access_token=`, `;jsessionid=` or `?sid=`), `user:password@host`, text with control
  characters and values longer than 1000 characters. The same rules apply to a file edited by hand.
- A damaged file starts an empty history; the old file is kept as `input_history.json.bad`.
- **Tools > Clear Input History...** first lists the file and the `.bad` copy (full path, file name, size, what it
  is; "No" is the default), then deletes only what it listed, and the fields are refilled at once.

---

## Technical terms, errors and the form of address

Technical terms stay English in both languages, so they match what you find elsewhere; the framework explains them
where they appear.

- **Explanations on mouse-over:** rest the mouse on a marked label (the mouse pointer shows a question mark), and a
  small card shows the term, one or two plain sentences in your language and a link to the page that explains it
  best: Wikipedia, the term's own documentation (Qdrant, the llama.cpp and ggml docs, Rockchip's RKLLM and RKNN
  repositories, modelcontextprotocol.io) or this manual. The card stays while the mouse is on the label or on the
  card, so you can reach the link; it opens in your web browser only when you click it. With the keyboard, press
  **F1** in the field (or the small **?** button where a window has one); **Escape** closes the card. The card works
  in a dialog that waits for your answer too. Screen readers read the explanation and the link from the field's
  description, after what the window itself says about the field. The glossary has 74 terms (for example GGUF,
  quantization and its types such as Q4_K_M, importance matrix, calibration dataset, KV cache, RKLLM, RKNN, NPU,
  Qdrant, MCP, SSH host key, fingerprint, digest, keyring, standing approval); the Builder's **Format** and
  **Quantization** labels use it now, the other windows follow. A text that tells you where to click explains only
  the terms it uses itself, not the menu titles on the way.
- **Error messages:** an error box says what happened in your language, why when it is known, and one next step (a
  sentence, a button, or the place to go with its menu path and an **Open** button). The English technical details (the framework's message, a traceback) are folded away under
  **Technical details**; **Copy details** copies them with secrets removed and your home folder written as `~`, for a
  bug report or to ask Ditto, who can explain them in German. No part of the box shows a secret, also where it
  repeats an error's message.
- **"du" or "Sie":** German texts address you with "du". **File > Settings...** has a **General** page where you choose
  "Sie" instead; the choice is saved (setting `form_of_address`, `du` or `sie`) and used at once for every text read
  from then on, the next steps and error summaries included. A window that is already open keeps its texts until you
  open it again.
- **Sizes** are shown in decimal units in your language's notation (`1.5 GB`, German `1,5 GB`); the command line
  keeps English.

---

## Deleting and the trash

Nothing the framework deletes on your behalf is deleted without your question. The question lists
exactly what goes: for each item its name, the full path (or the Docker id of an image), the file name, the size and
what it is. "No" is the default. An AI app or Ditto never sees the paths, only names, kinds and sizes, and never
decides a deletion: not through its own form, a standing approval or a delegation.

- **"Deleted" only when it is true.** When something of an item stays (a file another program holds open on Windows,
  a read-only file), the item is reported as kept ("kept: could not remove N items"), and the result window or the
  command line names every path that stayed, so you can delete it by hand. An AI sees only the relative names.
- **Multiple choice.** Where you pick from a list (knowledge snapshots, the trash, the framework's build images),
  nothing is ticked. The framework builds the list again from exactly the items you ticked; the button says how many
  and how much. If any of them changed while you read the list, nothing is deleted and you see the new list.
- **The trash.** A deletion moves files and folders to the trash by default: `.trash` in the data folder they lie
  in (the output folder for built models, the per-user folder for snapshots). You can restore them; their space
  stays used until you empty the trash. A move to another disk is refused, never copied. Choose "Delete for good" to
  free the space at once.
- **Nothing leaves the trash by itself.** After `trash_retention_days` (default 14; an AI cannot change it) the trash
  only reminds you. **File > Trash...** in the GUI and `llm-cli trash` show each entry with what it is, its size,
  when it was moved, who asked for it and where it came from. You restore entries there, or delete the ones you tick
  for good. No tool empties the trash.
- **AI apps.** `delete_artifact` moves a built model to the trash after your yes in the framework's own window. The
  optional tools `list_trash` and `restore_from_trash` (hidden until you enable them) let an AI see the trash by name
  and restore only what it asked to delete itself; what you deleted, you restore.
- **No AI reaches the trash folders.** They are folders no AI may read or mount, also through a link, and the lists
  of built models skip them.
- **The audit log** records every deletion, emptying and restore with the hash of the list you accepted
  (`deletion_sha256`), before anything is deleted; without the audit log nothing is deleted.
- **Knowledge snapshots** can also be exported: copied to a folder you pick (on this computer, a USB stick or a
  network share). Each copy is checked against the original by sha256; an export never deletes a snapshot.
- **Old llama.cpp runtime builds and device packages** are kept when a new one is built or deployed (before, only
  the newest were kept, without a list). `llm-cli ditto runtime prune` and `llm-cli device runtime prune DEVICE` list
  them; the build or package in use is never listed.
- **What the framework deletes by itself** is only its own bookkeeping, which you never see as an object: temporary
  and unfinished files of its own writes and downloads, its staging, quarantine and working folders of one build or
  install, the containers it started for one build, old records kept to a count (build records, requests, jobs) and
  the state and log files of its own local model server. A test lists every place in the code that deletes.
- **The framework's Docker images** are never deleted by the framework itself. The builder keeps the newest image of
  each target as `llm-framework/<target>:last-build` and drops only the per-build name; older images stay without a
  name. **Tools > Framework Build Images...** in the GUI and `llm-cli doctor --fix --tier 2` list every framework
  image (name, id, size, what it is), and delete only the ones you tick. This is the only way the framework deletes
  Docker images.

## Hardware probe and new targets

- **Pairing during the probe (the probe kit):** `llm-cli scan --kit FOLDER` or Builder tab > Scan / Import... > Make a Probe Kit for a Board... writes the folder you carry to a board (a USB stick, a card): the three probes, a README and, unless you switch pairing off (`--no-pair` or the unticked box), the folder `llmcf-pairing` with the framework's public key, its signer file and a one-time number (valid 24 hours, one board). Run the probe there once with sudo: it puts the framework's root-owned key line and signer files in place for your account (the same step as the pairing over a password login; it needs OpenSSH's sshd) and writes the board's SSH host key fingerprints with the one-time number into `target_hardware_config.txt`. Without sudo it says that pairing was skipped; the hardware data is complete either way. Importing the file pins the board's host key: its first scan or deploy asks no fingerprint question, and it logs in with the framework's key. A file of another framework, an expired or a used one is refused with the reason (in your language), the hardware data is imported anyway; the same file imported again counts as paired, and if a pairing worked but the hardware data could not be stored, the import says the board IS paired and the same file imports again. The module wizard's Import Probe pairs the same way. Run with sudo or doas, the probe records your account's own sudo fact, not root's. Nothing secret travels: the kit holds public data only, the file only fingerprints and the one-time number. A Windows board is not paired yet (its probe says so). Pairing has run only against simulated boards so far; a pairing on a real board, both ways, is **planned** ([roadmap](ROADMAP.md)).
- **Probe:** one hardware probe in three implementations writes the same file, `target_hardware_config.txt`
  (schema 2): `scripts/hardware_probe.py` (the main path: standard library only, Python 3.8 or newer, Linux, Windows
  and macOS) and the fallbacks `scripts/hardware_probe.sh` (any POSIX shell on Linux, for boards without Python) and
  `scripts/hardware_probe.ps1` (Windows). It records the operating system (ID, version, family, variant such as
  DietPi, kernel, init system), the architecture of the userland, the C library and its version (glibc, musl), the
  CPU (model, cores, ARM core clusters, every CPU feature ggml builds for: x86 and ARM, such as AVX-512 or the ARM
  dot product, and since probe 3.2.0 RISC-V, LoongArch, POWER and s390x, also from the kernel's HWCAP bits), memory, SoC, NPU and every GPU (NVIDIA compute capability, AMD gfx target, Vulkan), and since probe 3.3.0 how the machine is
  reached and installed on (the SSH server, OpenSSH or Dropbear, and its version; sudo and whether it needs a password,
  asked only with `sudo -k -n true`; the ssh-keygen version; the package manager and the installed packages that
  provide Dropbear, asked from it without root: the `Access:` line of `llm-cli scan`); no host name, serial
  number or MAC address. The probes need no network, never prompt, install or ask for administrator rights, and run
  external tools with a time limit. Tests run the `.py` and the `.sh` on the same fixture machines and require the
  same result. The installed package carries a byte-identical copy of `hardware_probe.py`
  (`orchestrator/runtime/hardware_probe.py`), so the framework's own probing also works without the `scripts/`
  folder.
- **Where it runs:** on the machine the build is for. `llm-cli scan` probes this computer with the Python probe and
  keeps the profile as `local`; `llm-cli scan --device` runs it on a board over SSH (the Python probe with `python3
  -I` if the board has Python 3.8 or newer, else the shell probe; nothing is installed on the board) and keeps the
  profile under the board's ID; the SSH user becomes the board's deploy user (never root). GUI: Builder tab >
  **Scan / Import...** runs the same steps as the CLI: **Scan Local Host** (the Python probe, kept as `local`),
  **Scan Local Host with the Fallback Script** (`--script`), **Scan Local Host and Save the Profile As...**
  (`--output`, a `.json` file for `--json`), **Scan Local Host with the Fallback Script and Save the Profile As...**
  (`--script --output`), **Remote Scan via SSH...** (`--device`, with **Port** and **Name**; the
  same trust-on-first-use rules as deployment, the host key read in the background, and the board added to the
  trusted devices as by the CLI) and **Import from File (USB/Disk)...** (`--import`, asking for the board's name).
  It keeps a copy of each result in `<cache_dir>/probes/` for the target match. The GUI's SSH scan runs the same
  remote probe as `llm-cli scan --device`: the script travels over the SSH channel, so it also works on boards that
  mount `/tmp` with `noexec`, and the profile is kept under the board's ID. When the board's network drops during
  the scan, the log says that it waits for the board and when it answers again, and **Cancel scan** ends the scan,
  also during that wait; nothing is stored then.
  Machines without network access run a probe by hand ([README](../README.md#probing-the-boards-hardware)).
- **Ditto's local model** uses the same probe: the hardware its build and model choice are based on comes from a
  probe profile, and free RAM and free VRAM are read again at every start.
- **Probes by id for AI clients and Ditto:** every probe the framework keeps has a probe id: `local` for this computer,
  16 hex characters for a board (imported with `llm-cli scan --import FILE` or the GUI's **Import from File**, which
  now also store the file, validated and without a host name, or probed with `scan --device`). The read tool
  `get_hardware_probe` lists the newest probes with the target each matches, or shows one probe's values (external
  text) and its match; the resource `lcf://probes/{probe_id}` shows the same. `probe_local_hardware` (asks first by
  default) runs the probe on this computer as a job without a terminal, in its own folder, for at most 120 seconds,
  and keeps the result as `local`. No tool reads a probe from a path.
- **New target from an AI client (`create_target_module`):** an MCP client in Ditto's role, or Ditto, creates a
  target module for a board nobody here may have tested, through the module generator's checks. Not being able to
  test is no reason to refuse: the module gets support level `community`, provenance `ai-generated`, "untested" in its
  description and the values the AI guessed (`assumptions`), and builds of it warn that it is untested and that its
  image is built with network access. Any base image is allowed: a tag is resolved to the digest it points at when
  you are asked (anonymously, refused in offline mode; a registry that needs a login needs you to give
  `image@sha256:...`), and the module is written with exactly that digest. The question shows the registry, "Docker
  Official Image" or plainly "other registry; prebuilt image made by its publisher, not checked by the framework",
  that the image build runs with network access, the platforms in the image's manifest and whether one matches this
  computer, the AI's reason for a non-official image (required), every vendor apt source with its key fingerprint,
  every pinned pip package and download with address, size and sha256, and the `runtime:` block planned from the
  board's probe (`probe_id`). Counts of sources (3), pip packages (30) and downloads (5) are soft limits: going above
  one is a warning in the question that your approval overrides, never a refusal. The tool always asks (also when
  you allowed it), never offers "do not ask again", refuses a name that reads like an existing target (case and
  separators ignored) and never uses a prebuilt llama.cpp. A long definition becomes a pending approval in the
  framework, shown up to 16,000 characters.
- **New target by questions:** `llm-cli module create` or the wizard under **Tools > Create Hardware Module...**,
  which also asks for the description (default "Target for <name>"). Only you fill it in: for a module an AI helped with
  (through the GUI tools), your description leads and the framework's note that the module is AI-generated and untested
  follows. After **Finish** the wizard checks the new target as `llm-cli targets validate` does and shows the result.
- **New target from a probe:** `llm-cli module generate-ai <probe file>` or the wizard's AI analysis. Ditto proposes
  architecture, SDK, base image, packages, vendor sources, pip packages and downloads, CPU and CMake flags, setup
  commands (run once in the source stage) and the quantization block of the convert stage (`convert_module.sh`);
  you see the whole proposal first. Both take the same path: the base
  image is pinned to its digest before you see the proposal (`pin_base_image`; in the wizard off the GUI thread), the
  module is saved through `DittoManager.save_module`, which refuses a prebuilt `nvidia/cuda` image and an image that is
  not a Docker Official Image without the AI's reason (also for a base image an AI filled into the wizard through the
  GUI tools), and both record the saved module in the audit log (`module_saved`, with the definition's sha256 and the
  base image). A base image without a digest that an AI filled in through the GUI tools is pinned the same way when
  you click **Finish** (`pin_reference`, off the GUI thread): the wizard shows the pinned image and asks first ("No"
  is the default); when the digest cannot be looked up, nothing is saved. The wizard passes on every field of the
  proposal. Its first page offers provider and model **for this
  analysis only** (`--provider`, `--model`, `DittoManager.for_run`): the saved AI settings stay unchanged. A rule-based
  probe import after Ditto's proposal replaces every value of the proposal (also its packages, setup commands and
  quantization logic), so the module is then yours.
- **A format's values proposed by Ditto, asked one by one:** for a board whose accelerator converts models into a
  format of its own (an NPU or a GPU), Ditto proposes the values of the general template's variables one at a time
  from the probe and the vendor's documentation crawled into the knowledge base: each value with its reason, its source
  (the page's address, a probe key or the template) and its confidence. The framework leaves a value without such a
  source empty and names it as a gap (a value is read, never guessed), refuses a path the template does not have and a
  dangerous command, and checks every value; the result is a draft you complete. The wizard's AI analysis does it when
  the probe names an accelerator, **Ditto: Propose the Values** on the flags page asks again, `llm-cli module
  generate-ai` prints it, `llm-cli module propose-values` gives it as YAML or JSON, and a repair of such a module from
  its log proposes changed values first. What [Ditto's archive](#dittos-archive) knows about the hardware is a source
  as well (the entry's key), for the format's own values only: the hardware's own values (the probe's key names, the
  board's paths) come from the probe or the template. A value that rests on an archive entry that is **not confirmed**
  is never filled by itself: before the form shows the proposal, the wizard asks you per such value, with the field,
  the value, the entry's sentence, its sources and how many independent domains say it of how many the archive's
  level needs: **Use it** (filled, the entry stays unconfirmed, its note says so), **Checked: confirm and use** (the
  entry is confirmed by you, then filled) or **Do not use it** (the default; the field stays empty with why).
  `llm-cli module propose-values` asks the same when you run it yourself; everywhere else (`--json`, a run without a
  person, a repair, an AI) such a value keeps waiting and is named. Each format's tab also says how large a model this
  computer can make in it, since no model is chosen in the wizard yet: up to about how many billion parameters and
  what sets the limit (the free disk space, the memory for the conversion, or the graphics memory of a format that
  quantizes on the GPU), from the same check a build runs; unknown when this computer's hardware probe cannot be
  read, with why; **Probe This Computer...** then offers to run the probe again (it reads the memory and the GPUs with
  their drivers, installs and changes nothing, and nothing leaves this computer), only after your yes. A calibration
  layer by layer depends on the model's layer size, so its graphics memory is checked before the build, as is the
  exact model. The flags page and the edit step show the formats as a form per value
  generated from the schema (help text, required fields, the reason under its field, Ditto's proposal beside it;
  **YAML (advanced)** keeps the text view); at a terminal `--ask-values` and `--set FORMAT.PATH=VALUE` do the same.
- **Vendor files and toolchains under your own licence acceptance:** a file a format names that its vendor does not
  let anyone pass on (an SDK's wheel, a compiler, a runtime library) is never shipped and never put into a module, a
  pack, a package, a preload or a bundle. **Build > Targets... > Vendor Files...** or `llm-cli vendor fetch` shows its
  whole licence text, and only your own yes accepts it (a tick and **Accept**, or a typed yes at a terminal; never an
  AI, never a run without a terminal), recorded with the text's sha256. You download the file on the vendor's page and
  give it (checked by its sha256, kept in your own vendor store), or the framework downloads a file the target pins as
  public and direct. A build copies it from there into its image and stops, naming the fetch, while one is missing.
- **Values private to this computer stay out of the module:** the wizard's setup commands and quantization logic are
  searched for what is private (a path on a network drive, a Windows path, an internal domain, the key file of
  `ssh -i`, a password or token that only its place gives away); each value is replaced by `${LOCAL_NAME}` in the
  module and written to your own file `modules_env/<target>.env` (mode 0600, never in a module folder or a pack, in
  `.gitignore`). A build hands the file to the stages read-only and never bakes it into an image layer; the framework's
  AI tools see the names only. `llm-cli module local list|set|remove` and the box "Private values of this module" in
  the edit step show and change them (`--reveal` and **Show the Value** show a value on your own screen). The CPU and
  CMake flags are not private (they describe the hardware) and take no `${...}`; a path a CMake option needs goes
  through the setup commands.
- **What the SDK and toolchain need, as a list:** `target.yml` can list dependencies (`template_variables.dependencies`):
  a name, a pinned version, a kind (system package, pip package, vendor file, base image, board driver), where it comes
  from, the source of the statement (an entry without one is a named gap), a check that only looks and whether the
  licence lets it be passed on. A system package becomes a pinned apt package and a pip package a hash-checked wheel
  in the Dockerfile of the build image, so the build installs it and your computer never does; a vendor file goes
  through the guided fetch above and counts as there once it is in your vendor store; a driver or firmware of the board
  is only listed. `llm-cli module create --dependencies FILE` and the wizard's field make the list, `llm-cli module deps`
  and the box "Dependencies of this module" in the edit step show each entry as there, missing or waiting for your
  yes. `llm-cli module propose-dependencies` and **Ditto: Propose Dependencies** let Ditto propose entries from the
  probe and the crawled documentation: an entry whose source, name, version or wheel hash the cited text does not say
  is a named gap, never an entry. Deep Ingest keeps the statements of requirements ("requires", "prerequisites", an install command) of a page beside the
  excerpt that says them, and the proposal cites them first. Mojo Oracle lists what a target's list still lacks (a vendor file that waits for your yes, a list that is not valid,
  an entry nobody read); it only reads and starts no program. Mojo Oracle also finds a listed package that the module's Dockerfile does not name pinned (a module made before its
  list, or a Dockerfile edited by hand); for a module of your own targets folder Mojo Miracle writes the missing steps
  into the Dockerfile, only after your own yes to the plan shown: the old file is kept first, nothing is installed on
  this computer. **Planned, not built:** the Orange Pi 6 as the first case (its NPU toolchain is a vendor file whose
  licence terms are still to be checked; nothing for it is made yet).
- **Deleting a module of your own:** `llm-cli module delete TARGET` and **Build > Targets... > Delete Module...** show
  the exact list first (the module's folder and the file of its private values, counted, never shown); "No" is the
  default, and it goes to the trash or for good, audited first. Only a module of your own targets folder: a target the
  framework ships, a module installed from a pack (it leaves by uninstalling the pack) and a module that a running build
  of this program uses are refused. No AI tool deletes a module.
- **The device runtime in the module:** every new `target.yml` gets a `runtime:` block, the build recipe's plan for
  the board's llama.cpp runtime from the target's probe (the wizard's imported probe file, the probe file of
  `module generate-ai`, or `llm-cli module create --probe <file>`): architecture, OS, the C library the cross build
  must not exceed, the builder base, the CPU options (for the RK3566 `armv8.2-a+dotprod+fp16`), the backends and the
  programs. It says that llama.cpp is built from source; it is a record, and the runtime is always planned again from
  the device's own probe. CPU and CMake flags from the wizard or Ditto are a record there under `advisory`; the config
  stage uses them for the board package's cross build, where the plan from the board's probe wins.
- **The module's CMake flags in the board package:** one allowlist decides them everywhere (generator, folder check,
  build plan, the package's last check in the build container): `-DNAME=VALUE` and CMake's `-W` words; what loads
  code or another toolchain, `-S`/`-B`, `-C`/`-P` and downloads are refused. A valid CMake option outside the list
  (`-G Ninja`, `--trace`, ...) is your decision: the Builder (or `build start`) shows what it does and a
  recommendation for the model and quantization you build, and you allow it or go on with the standard flags; the
  decision can be remembered for the module version. An AI-started build with such an option waits for you
  ([Module Developer Guide, section 3.5](Module_Developer_Guide.md#35-cmake-flags-of-a-module)).
- **Dependencies fetched before the build:** BoringSSL, LibreSSL and KleidiAI, which a module's CMake option would
  make llama.cpp download while it is built, are fetched before the build instead: pinned as llama.cpp declares
  them, checked against the sha256 recorded on their first fetch, kept read-only in a dependency cache and mounted
  read-only into the build, so the build itself stays without network. Offline, only what is in the cache is used.
  `build deps` and Build > Build Dependencies... list, fetch and delete them.
- **llama.cpp in new targets:** the template Dockerfile builds the conversion tools like the Rockchip image
  ([Conversion tools tuned to the build host](#conversion-tools-tuned-to-the-build-host)). The GPU template takes
  CUDA 13.4.2 from NVIDIA's redist archives (manifest pinned by sha256, every archive checked) on Ubuntu 26.04 pinned
  by digest (GPUs below compute capability 7.5, such as a GTX 10 series, need an older toolkit: set it in the module's
  `docker.build_args`; an RTX 3090 needs a driver of branch 580 or newer); NVIDIA's prebuilt development image is only an explicit opt-in (a base image you choose yourself; Ditto's
  proposals never carry one), pinned by digest and labelled "not self-built".
- **Checks before anything is written:** names, images, packages and flags are validated strictly; shell code is
  checked against a deny-list and with `bash -n`; files are written only inside `targets/`; an existing target is
  never overwritten. Setup commands run later as an unprivileged user without network. A target that pulls a
  prebuilt llama.cpp image, copies llama.cpp binaries out of another image, downloads release archives or binaries
  or installs a llama.cpp package is refused: the framework shares recipes, not binaries.
- **Knowledge snapshot (opt-in):** on the wizard's last page, **Attach the knowledge crawled for this target** (off by
  default, available after a Deep Ingest in the wizard) writes the pages crawled from the wizard's Deep Ingest URLs,
  privacy-scrubbed, to `knowledge/initial_knowledge.json` in the new target, with a `README.md` that says what it
  holds, and the licence texts and the `NOTICE` its pages need (see
  [Licences and copyright](#licences-and-copyright)). While a Deep Ingest is still running, the wizard's **Finish**
  stays disabled (the page says why), so the snapshot holds every crawled page; if no stored page comes from those
  URLs, the wizard says that no snapshot was attached. The rest of your knowledge base never goes into a module, and
  `llm-cli module create` and `module generate-ai` attach nothing. On your computer the framework does not import such
  a snapshot (its pages are in your knowledge base already); when you export the target as a pack, the recipient's
  framework imports it under this target (see [Knowledge belongs to a topic or a target](#knowledge-belongs-to-a-topic-or-a-target)).
- **Export for community:** the wizard's last page also offers **Export for community after creating** (see
  [Export for community](#export-for-community)).
- **Board recommendation:** after a probe, the Builder recommends the board of the matched target, with where the
  recommendation comes from and how sure it is: the probe's SoC named like a board of the target, or the probe's board
  name in the target's list of known boards (`examples` in `target.yml`). Only an exact match is sure and is filled
  in; it is only a recommendation, so the field stays editable. When it is not sure, nothing is filled in: the Builder
  names the candidates and why it is unsure, and you pick yours with one click. Until you pick one, **Start Build**
  asks whether the board in the form is yours ("No" is the default). **Look up the board name online...** opens your
  web browser with a search for the probe's board name, only after you agree. **Ask Ditto** writes a question into the
  chat for you to send (a draft you typed there stays). A board you chose is never replaced by a later probe or by an
  AI. A target you chose (also through a board you chose, or a recipe's) stays too: when the probe points to another
  target, the Builder says so and offers **Use <target>**, which then recommends that target's board. Ditto probing a
  board over SSH itself needs the planned tool `probe_remote_device`.
- **No matching target:** when no target fits the probe, the Builder offers **Create a target with the wizard** (the
  wizard starts from that probe) and **Ask Ditto**.
- **Documentation links for Deep Ingest:** the source catalogue (`configs/project_sources.yml`) keeps the vendors'
  documentation links. The wizard's Deep Ingest window is filled with the links for the probe's vendor and the SDK on
  the hardware page; you check them and start the crawl. When Ditto says that information is missing for the module,
  the wizard offers Deep Ingest with these links. AI clients read them through the resource
  `lcf://knowledge/doc-sources`; the MCP prompt `add_board` points to it when information is missing.

Details: [Module_Developer_Guide.md](Module_Developer_Guide.md).

---

## Health check (Mojo)

**Mojo** is the health check (it was called the doctor). `llmcf mojo` (the same as `llm-cli mojo`) runs
deterministic checks; nothing asks a model what is wrong. The whole guide: [Mojo.md](Mojo.md).

| Area | Checks |
|---|---|
| Python | supported version (3.11 to 3.14) |
| Docker | daemon reachable, its version (Docker Engine 20.10 or newer: older is a warning; Podman named with its version), buildx available; where Docker keeps its images (`DockerRootDir`, with the free space of that disk) and how much the framework's build images use (information) |
| Log | the errors of the last day in the framework's log: one the self-healing patterns know (a full disk, the container engine's permission, memory, the network, a base image's package sources) is a warning with how often it came, the step and who does it; any other is information with the newest |
| Load | how busy this computer is right now: CPU (sampled for half a second) above 80 % and memory above 85 % in use are information (a build started now takes longer), never a refusal |
| Disk | free space for the cache, output and build folders by the one disk rule: an error when less than the reserve (2 GiB or 2 % of the disk) stays free after what running builds and downloads reserved, a warning below twice the reserve |
| Targets | targets found, capabilities readable |
| Security | personal folder private, secrets store usable, keyring protects secrets |
| AI | tool permissions set up and readable, MCP tokens readable, audit log intact (changed, removed, wrong key, missing anchor, no key); the chat feed can be written and its newest entries verify (changed or foreign entries, no key) |
| Data | shipped calibration data intact (checksums) |
| Community | installed community packs against the cached index: revoked (error), changed since installation (warning), trust `local` (information) |
| Knowledge | how many knowledge snapshots there are, their size against the free space of their disk, and their folder; a warning when the next snapshot would not fit, information when it fits but leaves little space (no limit: their number is never a warning; nothing is deleted); the storage of the knowledge base, from the record of its conversion to Qdrant Edge without opening it (`knowledge.storage`): a failed conversion (warning, with the reason and how to try again), Qdrant Edge that cannot be loaded for a knowledge base stored in it (error), the old storage folder still kept (information, with its full path and size and where you delete it), the older storage on a computer without a build of Qdrant Edge (information) |
| Runtime | the self-built llama.cpp build in use: changed files (error), older than the pin (warning), missing (warning); the prebuilt archive, labelled not self-built, in use or installed but not in use (information); whether this machine has the toolchain for a native build (information); in Docker mode, Ditto's image: there, built on this computer, of the pin and verified (OK), Docker not reachable or the image gone or another one (warning) |
| Boards | each trusted board, from what was recorded, without any network contact: its host key in the framework's `known_hosts` (changed or gone: warning), and the last deploy, runtime deploy, verify, benchmark or probe that could not reach it (`device_host_down` information; `device_port_closed`, `device_auth_failed`, `device_host_key_changed` warnings) with the next step and the offer to check it; `--board NAME` (or `run_mojo_oracle` with a board's label) checks one board now by one connection to its SSH port, without a login; never the device account |

**Mojo Oracle** (the default) only looks. For every warning and error it says what it found, where (the full path or
the object), why it matters, a hint and whether Mojo Miracle can repair it; one sentence at the end counts every
problem by what can be done about it. At a terminal it then asks "Run Mojo Miracle now? [y/N]" when Mojo Miracle can
act; on yes Mojo Miracle runs without the command typed again.

**Mojo Miracle** (`llmcf mojo --miracle`) makes only harmless repairs: it narrows the state folder to your user, or
switches Ditto's server to an intact stored llama.cpp build when the active one is missing. One repair needs your own
yes: installed knowledge packs an earlier version imported without their topic or target
(`community.knowledge.untagged`) are imported again (`knowledge.reimport`) only after Mojo Miracle showed each pack
with its folder, pages and size and you answered yes (No is the default), at a terminal or in the Mojo window; a
snapshot is taken first, and no AI can start it (for an AI it reads as the person's). A repair's class comes
from its steps (a step that deletes, widens access, touches the vault, the permissions or the audit log, or needs the
system is never harmless). Each repair is a dry-run plan bound to its sha256; right before it runs, Mojo checks again
and changes nothing when the problem is gone or the plan changed. The audit log records it first (or nothing
changes), the change is a compare-and-swap on the folder opened without following a link, only one Mojo Miracle runs
at a time, and the check runs again afterwards. Freeing disk space means deleting, so it is only your list: at a
terminal Mojo Miracle shows every build image of the framework (those left over from earlier builds without a name,
the named `llm-framework/<target>:last-build` images and the runtime builder images; name, image id, size and what
each is), nothing ticked, and deletes exactly the ones you type and confirm (default no). **Tools > Framework Build
Images...** in the GUI is the same list. The Docker build cache is never cleared, because it cannot be limited to the
framework. Then Mojo Miracle reports every problem: repaired (checked again), already gone, still there, or not
repaired with the reason (deleting needs your list, needs you, needs an administrator, not repairable automatically,
failed); a problem the check afterwards finds for the first time is listed as new. Without a terminal only the
harmless repairs run and nothing is deleted. Moving Docker's image storage to another disk is an administrator's
step (see [Container setup](Container_Setup.md#10-where-docker-keeps-images)); Mojo only shows where it is. Exit
codes: 0 OK, 1 warnings, 2 errors; `--json` for scripts.

`llm-cli doctor` keeps its options (`--fix`, `--tier 1|2`, `--json`), output and exit codes, with a short note that
names `llmcf mojo`; `--fix` makes the same audited harmless repairs, and `--tier 2` also shows the list of the
framework's build images.

GUI: **Tools > Mojo Health Check...** does all of this with the mouse, through the same functions as the
command. Mojo Oracle runs when the window opens, off the GUI thread, and shows every finding as `llmcf mojo` prints it
(the severity as text with its mark and icon, never colour alone; where, why it matters, the next step, what Mojo
Miracle can do with its plan; the summary sentence and an overall line with the exit code). **Run Mojo Miracle...**
asks "Run Mojo Miracle now?" (No is the default) and repairs as the command does at a terminal: the plans shown bind
the repairs, the framework's build images open in the deletion dialog with the full list and nothing ticked, and the
window then shows what was repaired, what was not and why. The window contacts no board by itself: a board a
recorded fact points to gets **Check <board> now**, **Check a board...** checks any trusted board you pick, and the
Deployment tab's **Check this board** (group "Benchmark on a board") checks the chosen board; each check is one
connection to the board's SSH port, no login.

What an AI reads: `run_mojo_oracle` gives the same findings with `where` as a label, `why` and `repair` (`how`:
`miracle`, `deletion_list`, `person`, `admin` or `not_automatic`, with what to do next), the framework's folders
named by label (`state:audit.db`, "the state folder", `targets:<pack>`) and any other path by its file name only,
also in the message of a check that crashed. `run_mojo_miracle` repairs one problem whose `repair.how` is `miracle`:
every call is asked (the full path only in the framework's own window), it never deletes, refuses every other problem
before the question and says whether it was repaired, and if not, why. `run_mojo_oracle` contacts no board; for a
board a recorded fact points to, `check_board` names the request that checks it, and `{"board": "<label>"}` checks
that one board now (a label or device ID, never an address). The prompt `check_installation` leads an AI
through both. `run_doctor`, the 3.0.0 name, stays callable but is not listed; a setting for either name applies to
both, and the stricter one wins. Your own output (`llmcf mojo`, also `--json`) keeps the full paths.

---

## Community zoo

The community zoo shares three kinds of packs: **targets** (hardware modules), **recipes** (how a model was built
for a target) and **knowledge** (pages for the knowledge base). Packs are listed from a signed community index,
installed through a quarantine folder and exported from your own work for a pull request. Commands:
`llm-cli zoo list|show|install|verify|export|keys`; in the GUI the [Community Hub](#community-hub). The framework
never uploads anything and never asks for, reads or shows a repository token.

**State today:** the community repository is set: the setting `community_repo` names
[Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base) by default, and a pull
request goes there. Its contribution workflow, its signed index and the maintainer's key are not published yet:
`configs/community_keys.yml` lists no key, and the setting `community_index_url` stays empty until the first signed
index exists in that repository. So `llm-cli zoo list` and the hub show only installed packs, and only pack files can be
installed (trust `local`).

### Packs

- A pack is a zip file with `pack.json` (the manifest: kind, id, version, author, licence, minimum framework
  version, creation time, and the sha256, size and mode of every file), an optional `pack.sig` (the author's Ed25519
  signature over the manifest) and exactly the listed files. Reading a pack accepts nothing else: no links, no
  special files, no unlisted files, and every hash is checked. Packs carry text only (scripts, recipes, pages),
  never model weights or binary files; at most 512 MB and 10,000 files.
- **Trusted keys:** `configs/community_keys.yml` lists the publisher keys that sign the community index, each with
  `key_id`, `pubkey_b64`, `valid_until` (the last day, in UTC, on which its signatures are accepted) and an optional
  `name`. The file ships with each release; a key rotation ships the old and the new key for one release. A damaged
  file is an error, never read as "no keys".
- **Author signatures** show where a pack comes from; they do not make it trusted. A signature is checked when the
  pack includes the public key (a broken signature refuses the pack), and the author's public key (the whole key,
  not its short key id) is pinned at the first installation of a pack by that author. A later pack with the same
  author name and another key gets a warning in the summary. A damaged store of pinned keys (`authors.json` in the
  community cache folder) is never taken for an empty one: it is kept as `authors.json.bad`, the summary warns that
  the key could not be compared, and no key is pinned until you repair or remove the file, so the pins made so far
  are never overwritten.

### Encrypted packs for private sharing

For your own machines or a team, a pack can be encrypted instead of published (`llm-cli zoo export ... --to <key
file>` or `--passphrase`):

- It is encrypted in the [age](https://age-encryption.org/v1) format by rage, the Rust implementation of age
  (through `pyrage`): to one or more recipients' age keys (`age1...`, at most 64) or to one passphrase (at least 12
  characters, scrypt), never to both, as age requires. The sender signs the encrypted file with Ed25519, so
  recipients see who sent it, and any change, including an added or removed recipient, is detected.
- The `.lcfpack` file is a zip with the age file `pack.zip.age` and the sender's signature `pack.zip.age.sig`. The
  standard `age` and `rage` tools open it too when it is encrypted to a passphrase or to a recipient made with
  `age-keygen` or `rage-keygen`: unzip it, then `age -d -i key.txt -o pack.zip pack.zip.age`, where `key.txt` is
  that identity file (for a passphrase pack without `-i key.txt`). The age identity the framework creates for you
  never leaves the secrets store, so a pack encrypted to it opens only with `llm-cli zoo install`. The age tools do
  not check the sender's signature; the framework does.
- **Your keys:** on first use every user gets an Ed25519 key (signs packs) and an age identity (receives encrypted
  packs). They are kept only in the encrypted secrets store. `llm-cli zoo keys` prints the public keys as text (an
  `age1...` recipient and an `ed25519:` line) to give to others; a recipient made with `age-keygen` or
  `rage-keygen` works with `--to` as well. A stored key that cannot be read is never replaced automatically.
- **Receiving:** `llm-cli zoo install --file <pack>.lcfpack` decrypts with your key, or with `--passphrase`.
  `--from <key file>` (repeatable) accepts only these senders; otherwise the summary names the sender's key id. A
  passphrase pack whose scrypt work factor is above 2^20 (1 GiB of memory) is refused before anything is decrypted.
  The hub's **Import file...** opens both (GUI: a passphrase field, never stored or shown, and **Only accept these
  senders** with key files); **My public keys...** in the hub shows your public keys with **Copy** and **Save...**. An
  encrypted pack is never submitted to the community.

### Recipes

A recipe is the zoo's "model template": the Hugging Face model at a pinned commit (never a branch or tag), the target
with the fingerprint (sha256 over its files) and version of the target folder, board, format, quantization, options
(importance matrix, context length, name and sha256 of a calibration dataset) and verified results (artifact file,
size and sha256, framework version, toolchain image, optionally a device test). It carries no weights: a recipe is
rebuilt, never downloaded as a model.

- A recipe is generated from a finished build's `build_info.json`, never typed by hand. `build_info.json` records
  what a recipe needs: the model's commit (the download is pinned to it), the target fingerprint and version, the
  toolchain image, the context length, the calibration dataset's hash and the framework version. A build of a local
  model, or one without a target fingerprint, cannot become a recipe.
- At installation a recipe is checked against the capabilities of its target, if that target is installed. A note
  says when the target is missing or when your copy differs from the one the recipe was built with.
- **Build** on an installed recipe in the hub fills in the Builder (model at its pinned commit, target, format, board,
  quantization, importance matrix). A recipe is a target template: its target holds the build code, and every value
  is yours to change before you start (model, format, board, quantization, importance matrix, calibration file; the
  context length stays the recipe's). The Builder keeps the recipe while its target is selected, logs what you changed,
  and builds through the same path as `llm-cli build start --recipe ID` and the tool `start_recipe_build`.
- The builder uses everything a recipe holds: its values build; its calibration file is checked by sha256 when you use
  the recipe's file (another file is your own choice); its target's digest is compared with your installed target (a
  different target is a warning, never a refusal); its reference results are shown, and a build that changes nothing
  on the recipe's own target is compared with them when it ends (`build_info.json`: `recipe` with the changed
  variables and `reproduced`; a differing result is a warning naming both framework versions and toolchain images).

### The signed index

- `index.json` and `index.json.sig` next to it, at the https address in the setting `community_index_url`, signed
  by a key from `configs/community_keys.yml`. An index whose signature does not verify is not used.
- The last verified index is cached per user in `~/.llm-framework/community/`. It is fetched again when you ask
  (`llm-cli zoo list --refresh`, **Refresh** in the hub), when nothing is cached, or when the cache is older than a
  day; without network the cached index is used. A downloaded index with a lower version than the cached one is
  refused, so an older index never replaces a newer one. The cache is verified again whenever it is used, so a
  removed or expired key invalidates it.
- The index also lists revoked packs (by sha256, or by kind, id and optionally version, each with a reason).

### Installing

`llm-cli zoo install <id> [--kind target|recipe|knowledge]`, `llm-cli zoo install --file <pack>`, or **Install** and
**Import file...** in the hub:

1. An installation from the index always reads the current index first, so a revocation is never missed; if the
   index cannot be updated, nothing is installed. A pack file is looked up in the index (updated when older than a
   day; the cached one without network): if the index lists its sha256, it gets that entry's trust level, otherwise
   `local`.
2. A pack from the index is downloaded pinned by the size and sha256 the index gives.
3. The pack is extracted into a quarantine folder (`.quarantine/` in the install folder) and checked: exactly the
   listed files with their hashes, no links, special or binary files, and the checks of its kind. Targets: a valid
   `capabilities` block (and `runtime` block, if there is one), every image a Dockerfile pulls (`FROM`,
   `COPY --from`, `RUN --mount=...,from=`) pinned by digest unless it is an official base image, no prebuilt
   llama.cpp (images, copied or downloaded binaries, packages), the shell deny-list on every script line that is not
   from the shipped template, `bash -n`, no template placeholders. Recipes: the recipe schema and the target's capabilities.
   Knowledge: a list of pages, each with its source.
4. A summary (kind, id, version, author, licence, trust level, source, files, destination and notes such as the
   author signature) is shown as plain text, so text from a pack cannot hide its trust level. Nothing is installed
   until you confirm; the default answer is no. `--yes` skips the question only for packs whose trust level comes
   from the signed index, also a file whose sha256 the index lists; a pack with trust `local` always asks, and
   without a terminal nothing is installed.
5. The pack moves into place in one rename, never over an existing folder (also when only the case differs), with
   a provenance file `.lcf-provenance.json` (source, trust level, hashes, signer, time). Anything that fails is
   removed.

Targets go to `targets/`, recipes to `community/recipes/`, knowledge to the folder of its topic or target in
`community/knowledge/` (see [Knowledge belongs to a topic or a target](#knowledge-belongs-to-a-topic-or-a-target)). A
knowledge pack is imported into the knowledge base right after its installation or, if the knowledge base is off, as
soon as it is turned on. Before its first page is imported, the knowledge base is saved as a snapshot (`pre_pack_<time>`), so the
import can be undone. When that snapshot does not fit on the disk, nothing is imported: the pack stays
installed and is imported once there is room. A pack that cannot be imported yet (for example offline without the
embedding model) is tried again at the next start without another snapshot; a pack installed again gets a new one.

### Knowledge belongs to a topic or a target

Every piece of shared knowledge belongs to a topic (for example
`llama.cpp`) or to a target (for example `Rockchip`), and it is kept that way on disk and in the knowledge base:

- **Folders:** an installed knowledge pack lives in `community/knowledge/<topic or target>/<pack>/` with its
  `.lcf-provenance.json` (a pack installed by an earlier version stays in `community/knowledge/<pack>/` and keeps
  working). A pack names its topic or target in its manifest; a pack made before packs did that gets its id as its
  topic, which the install summary says and your confirmation accepts (no standing approval of an AI covers it).
- **No loose files:** a `.json` file directly in `community/knowledge/` or in a topic folder, or a `knowledge.json`
  without the pack's provenance, is never imported. `llm-cli knowledge loose`, Mojo and **Sort loose knowledge...** in
  the Community Hub list them; sorting one into a topic or target checks it like an installed knowledge pack (in the
  quarantine: a list of pages, each with its source; the licence texts and the `NOTICE` its full-text pages need),
  shows the summary with "No" as the default, and only then moves it into the folder (trust `local`) and imports it.
  The module wizard's temporary knowledge export goes to a private scratch folder, never into `community/knowledge/`.
  A pack whose files changed after its installation is not imported either; why a pack waits is said after the
  install, not only logged.
- **Excerpts:** every excerpt of a pack carries its topic or target; a pack's page cannot set it, nor the pack it
  claims to come from. `search_knowledge` and `list_knowledge_sources` take `topic` (a topic or a target),
  `llm-cli knowledge sources --topic` and the field **Topic or target** in **Tools > Knowledge Sources...** narrow the
  list the same way. Your own crawled pages belong to a topic from the start: the Deep Ingest window asks for it (empty:
  the site's name, such as `docs.example.com`), and a crawl an AI started takes the site's name. Excerpts an earlier
  version imported before excerpts carried their topic or target are not found by `topic` until their pack is imported
  again: when the knowledge base is open, Mojo Oracle names those packs (`community.knowledge.untagged`), and Mojo
  Miracle imports them again only after your own yes, with each pack, its pages and size shown first (a snapshot is
  taken first; an AI cannot start it).
- **Upsert:** a newer version of a pack replaces the excerpts of the older one, per pack and page source: once every
  page of the new version is in, the excerpts the old version had and the new one does not are removed, so no stale
  excerpt stays. The snapshot of the knowledge base taken before the import stays. A page you crawl again with Deep
  Ingest replaces its earlier excerpts too (each crawled page is stored right after it was downloaded), and a crawl of
  the same start address that read the whole site removes the excerpts of pages that are gone (a partial or failed
  crawl removes nothing, nor does a crawl whose depth limit or language filter left links unread: the pages behind them
  are not gone, only not reached).
- **Shared pages:** two installed packs, or a pack and your own crawl, that carry the same page share its excerpts;
  each excerpt names its holders. A newer version of one pack, a re-crawl or an uninstall lets go of only its own hold,
  so a page another pack still holds stays (and is found under that pack's topic or target).
- **Target knowledge:** the knowledge snapshot a target pack carries (`knowledge/initial_knowledge.json`, made by the
  module wizard) is checked like a knowledge pack at the install and imported into the recipient's knowledge base
  under that target, with a snapshot first and the same replacement by a newer version. On the computer that made the
  target nothing is imported: its pages are in that knowledge base already.
- **Exports:** `llm-cli zoo export knowledge` needs `--topic` or `--target` (a target of this computer), the export
  window's **Belongs to:** and the tool `export_pack` take the same.

### Trust levels

| Level | Meaning |
|---|---|
| `verified` | in the signed index: reviewed and reproduced independently |
| `community` | in the signed index: reviewed |
| `local` | a file without an entry in the signed index: nobody reviewed it. Installing always asks, and every build of such a target shows a warning. |
| `revoked` | in the revoked list of the signed index: installing is blocked. Installed copies are flagged by `llm-cli zoo list`, `zoo verify`, `llm-cli mojo` and the hub and are not built, also after the key that signed the revocation has expired. |

Targets that ship with the framework, such as Rockchip, have no provenance file; they are not packs and have no
trust level.

### Checking installed packs

- `llm-cli zoo verify` checks every installed pack against the cached index: revoked, or changed since it was
  installed. The exit code is 1 when it finds a problem. GUI: **Tools > Open Community Hub > Check installed packs**.
- `llm-cli zoo verify <pack file>` checks a file without installing it: format, hashes, the checks of its kind, an
  included author signature and the privacy scrub (no home folders, addresses, host or user names, keys). It needs
  no keyring; the community repository's CI uses it. GUI: **Tools > Open Community Hub > Check a pack file...**,
  before you install or share a file.
- `llm-cli mojo` reports revoked packs as errors, changed packs as warnings and packs with trust `local` as
  information ([Health check](#health-check-mojo)).

### Community Hub

**Tools > Open Community Hub** lists the index entries and the installed packs with name, kind, version, a coloured
trust column, author and status, with a search field and filters for kind and trust. **Refresh** fetches the index
again, **Install** installs an index entry after its summary, **Import file...** installs a pack file (also one
encrypted to your key or protected with a passphrase, and only from the senders in key files if you choose them), and
**Build** on an installed recipe fills in the Builder. A revoked pack shows a disabled **Revoked** button. An installed
target is checked as `llm-cli targets validate` does, and the result is shown.
**Details...** (or a double click on a row) shows what `llm-cli zoo show` shows: licence, trust and revocation, the
installed version and folder, the download address with size and sha256, the description and an installed recipe's
`recipe.yml`. **Check installed packs**, **Check a pack file...**, **Export...** and **My public keys...** do what
`zoo verify`, `zoo verify FILE`, `zoo export` and `zoo keys` do; each runs in the background. **Uninstall...** on an
installed pack does what `llm-cli zoo uninstall` does: the deletion window lists its folder, its import notes and the
excerpts only it holds, "No" is the default, and it goes to the trash or for good; excerpts another pack still holds
stay. An AI may only ask for it (the optional tool `remove_pack`), and you decide in the same window. Restored from the
trash, the pack's pages are imported again at the next knowledge import.

### Export for community

- **Where:** the module wizard's last page (**Export for community after creating**: the new target), the Builder
  log's context menu (**Export a finished build for the community...**: a finished build's `build_info.json` becomes
  a recipe), and `llm-cli zoo export target <id>`, `zoo export recipe <build folder>` or `zoo export knowledge`,
  each with `--author <name>` (a pseudonym is fine). GUI: **Tools > Open Community Hub > Export...** exports any
  target folder (also an existing or installed one; a community pack is refused, see below), a finished build or the
  knowledge base, with the pack id and the topic or target of a knowledge pack (**Belongs to:**, `--topic` or
  `--target`, required), private sharing to the keys in key files or with a passphrase, and the folder.
- **Privacy scrub:** every file is scrubbed on this computer. Home folders become `~`, IP and MAC addresses `<ip>`
  and `<mac>`, e-mail addresses `<email>`, JWTs `<jwt>`, the host name `<host>`, the user name `<user>`, and API
  keys are redacted. Loopback addresses, image digests, `git@` remotes and default accounts such as `root` or
  `runner` stay, so a scrubbed target still builds. The changes are shown as a diff before you share anything.
  In the files of a target, recipe or block (scripts and YAML, where `<` and `>` are redirections of a shell) the marks
  are words instead: `ip-removed`, `mac-removed`, `email-removed`, `jwt-removed`, `host-removed`, `user-removed`; a
  knowledge page, which is prose, keeps `<ip>` and the others. Binary files are refused. In a target, recipe or block, a probe's serial number, machine id, UUID and host name line and a
  known_hosts entry are replaced too; and what is private to this computer but sits in a script or a file (a path on a
  network drive or an external volume, a Windows drive or share path, an internal domain, a line of an SSH configuration,
  the key file of `ssh -i`) stops the export with the place and a proposed replacement, an example such as
  `/path/to/example`. You accept the proposals (`--accept-proposals`, the tick "Accept the proposed replacements" in the
  export dialog) or edit the lines and export again; nothing private is ever kept in a pack, and `zoo verify` checks the
  same rule.
- The pack is checked like an installation and signed with your key. It is written to `community/contributions/`
  (or `--out`).
- **Licence:** MIT by default for your own target or recipe (`--license`; a list in the GUI). Knowledge packs hold
  other people's pages: their licence is `NOASSERTION`, every page keeps its source address, and a page without a
  source is never exported. A page's full text goes in only where its licence allows passing it on; every other page
  goes in as its address and short facts, and the summary lists every page with what it carries and why. Pages in full
  under a licence that asks for its text get that text in `LICENSES/` and a `NOTICE`, and the summary names each text
  and why (see [Licences and copyright](#licences-and-copyright)).
- A target you installed from a community pack is not exported as your own: signing it again would replace its
  author and licence. When a recipe's target is your own, a note reminds you to export the target too. A knowledge
  export takes the pages of your knowledge base, each with its source address; pages imported from installed
  community knowledge packs are left out (their authors share them already), and a note says how many.
- With `--to` or `--passphrase` the pack is [encrypted](#encrypted-packs-for-private-sharing) for private sharing
  instead.

### Pull request handoff

- **Open pull request** in the export dialog, or `--pr` with `llm-cli zoo export`, hands the pack to the repository
  in the setting `community_repo` (`owner/name`). The CLI first shows the summary and asks "Submit this pack to the
  public community repository?" unless `--yes` is given; without a terminal nothing is submitted. The export window
  asks the same question after its summary ("No" is the default).
- If the GitHub CLI (`gh`) and `git` are installed and `gh` is logged in, the framework forks the repository,
  commits the pack as `contributions/<kind>/<file>` on a new branch and opens the pull request with `gh pr create`;
  `gh` and `git` use their own stored credentials. Otherwise, or if that fails, the repository's upload page opens in
  the browser: drop the file there, and GitHub forks the repository for you.
- The default of `community_repo` is the community repository, `Smilez1985/Edge-LLM-Knowledge-Base`. With the
  setting emptied nothing is handed over; the pack stays ready in its folder.

### Packs for AI clients

MCP clients and Ditto use the zoo with three tools (decisions of 2026-10-11): packs come only from the signed index,
and leave this computer only as a local file you publish yourself.

- **`list_packs`** (read): the index entries and the installed packs with kind, id, version, title, author, licence,
  trust (`verified`, `community`, `local`, `revoked`), installed version and the revocation reason, and for a
  knowledge pack the topic or target its index entry names (`topic`, `target`). It reads the
  cached index; `refresh` downloads the signed index anew (once an hour per client; not in offline mode).
  `pack_id` adds one pack's description, download size and sha256, and for an installed recipe its pinned values;
  `verify` adds the check of the installed packs (revoked, changed since installed). Titles, authors, descriptions
  and recipes are external text; folders appear as labels only.
- **`add_pack_from_index`** (external, always asked): a knowledge, target or recipe pack from the signed index with
  trust `verified` or `community`, as a job. Never a revoked pack, never a pack from a file and never an encrypted
  one (those stay in the Community Hub and `llm-cli zoo install --file`). Before you are asked the framework loads
  the current index, checks the disk (twice the pack size plus the reserve), downloads the pinned pack into
  quarantine and validates it; a refusal names its reason. The question shows the pack with author and licence
  (marked as index text), the trust level, the sha256, the files, where it goes (`targets/<id>`,
  `community/recipes/<id>`, `community/knowledge/<topic or target>/<id>`), its topic or target, the pack's notes, and for a target pack that it adds build
  scripts and a Dockerfile whose image build runs with network access, with every image every Dockerfile pulls
  (`FROM`, `COPY --from=`, `RUN --mount=...,from=`) shown plainly: registry, image, tag, digest or "not pinned by digest", and "Docker Official Image" or "other
  registry: ...; prebuilt image made by its publisher, not checked by the framework". The job installs exactly the
  quarantined copy with the sha256 shown. The copy is reused while the same pack and hash are asked about, and
  removed when you say no, when a pending approval is declined or expires, or after 20 minutes without use. A target
  pack whose id equals an existing target's ignoring case and separators (`my_board` next to `My-Board`) is refused,
  in the Community Hub and the CLI too. 5 imports a day per client.
- **"Yes, and do not ask again"** for packs, given only in the framework's own approval window: it covers one pack
  kind, one trust level and the key that signed the index, for knowledge and recipe packs of both trust levels and
  for `verified` target packs; a `community` target pack always asks. A new index signing key voids it. Each install
  under it is audited with its id and shown as a GUI notice; such a pack is marked `installed_via: grant:<id>` in its
  `.lcf-provenance.json` and in `list_packs`. For all local stdio clients together only the narrowest scope and at
  most 30 days are offered. An install under it must leave the larger disk reserve of a standing approval free (20 GiB
  or 10 %), or it asks. Every import takes a reservation (twice the pack size) in the shared reservation ledger,
  checked again under its lock when the import starts.
- **`start_recipe_build`** (local write): builds with an installed recipe as a target template: its target, and for
  every value the client leaves out the recipe's (its Hugging Face model at the recipe's commit, format, board,
  quantization, importance matrix, optimization level, else the board profile's level; the context length is always
  the recipe's). `model`, `revision`, `format`, `board`, `quantization`, `use_imatrix`, `own_dataset_path`,
  `optimization` and `toolkit` change a value; the question names the level and whether it is the recipe's, lists what
  changed ("nothing" for the recipe as pinned, whose result is compared with its reference) and the recipe's reference
  results. It takes the same two-phase path as `start_build` (the question shows the recipe, whether the installed
  target is the one the recipe was made with, its importance matrix and context length, the commit, download size,
  disk, hardware estimate, licence, gating and image build; the same disk reservation and quotas). `probe` names the
  board's hardware probe as for `start_build` (checked before the question; omitted: the newest stored probe of a
  board of the recipe's SoC). `dataset_path` only for the recipe's own calibration file, and then it must be exactly
  that file (sha256; a file of the client's own is `own_dataset_path`): the build copies the file into its own folder
  while it hashes it and uses only that copy, so a file swapped after the question is never used. A recipe changed in
  any field after the question is not built. "Yes, and do not ask again" has the scope of `start_build`; a recipe
  installed under a standing approval is covered only after you confirmed one build of it. The resource
  `lcf://packs/index` shows the cached index and the installed packs (as `list_packs`, never refreshed).
- **`export_pack`** (local write, always asked, never "do not ask again"): a target (by target id), recipe (by the
  `artifact_id` of a finished build) or knowledge pack, privacy-scrubbed and signed with your community key, into
  `community/contributions/`. The question's first line says "Creates a pack signed with your key <key id> as author
  <author>". It refuses while no signing key exists (it never creates one; you do that with `llm-cli zoo keys`) and
  for another author's community target. The author defaults to the one of your last export. The result has the
  file as a label, the key id and per file how many lines the scrub changed, never the removed text. A knowledge
  export runs as a job. It takes no recipients, passphrase, output folder or pull-request option: publishing stays
  your step (`llm-cli zoo export --pr` or the hub).

### Maintainer tools

For the maintainer of the community repository (`community_repo`), not for users. **Tools > Open Community Hub >
Maintainer** and `llm-cli zoo maintainer` ([CLI_Usage](CLI_Usage.md#zoo-maintainer)) do the work in three actions,
one implementation for both (`orchestrator/Core/community_maintainer.py`). GitHub is reached with your own GitHub CLI
login (`gh`) and git; the framework never reads, stores or shows a token. None of it is reachable by an AI: no MCP
tool, no Ditto path and no other tool calls it (a test guards it).

1. **Create signing key...** (once; `zoo maintainer key NAME`): a new Ed25519 index signing key in the OS keyring
   (service `lcf-community-index`). A name that exists is refused: a key is never replaced. Its public entry for
   `configs/community_keys.yml` (valid for two years) is shown with **Copy** and **Save...** (`--save FILE`); it
   reaches users with the next framework release.
2. **Review and publish** (`zoo maintainer review [ITEM]`): **Load contributions** lists the open pull requests that
   add packs under `contributions/<kind>/`, with the state of the required check `validate`, and packs merged there
   but not published yet. **Review selected** fetches the packs from the pull request's head into a local clone of
   the repository in the per-user folder, checks each one with `zoo verify` and shows every file (`pack.json`,
   `pack.sig`, each file of the pack and any other member of the pack file) in a list with a read-only text view (the
   CLI prints them, or writes them to a new or empty folder you name with `--review-dir`). Only new pack files under
   `contributions/<kind>/` are merged from here: a pull request that also changes anything else (the check workflow,
   the index, a README, a deletion) or that goes into another branch than `main` is not published, and the review
   names that change. **Publish...** asks "Publish?" ("No" is the default). On yes
   the contribution is merged (only when the check passed and its head is still the reviewed commit), the clone is
   updated, the pack moves to `packs/<kind>/`, its index entry gets the raw address
   (`https://raw.githubusercontent.com/<repo>/main/packs/<kind>/<file>`), the trust (`community`, or `verified` when
   someone other than the author reproduced it), the title and, for a knowledge pack, the topic or target its
   manifest names (the review line shows it too: "belongs to topic ..."), the index version is raised and its time set,
   `index.json` is signed with the keyring key, and that change is committed on a new branch (`lcf-publish-...`),
   pushed, opened as a pull request and merged once the required check passed. Nothing is ever pushed to `main` (it
   is protected), and each merge pins the commit that was checked.
3. **Revoke a published pack...** (`zoo maintainer revoke KIND ID --reason ... [--version V | --sha256 S]`): the
   revocation (exactly one file, one version or every version of the id, with the reason every user sees) goes into
   the signed index on the same route. The entry stays, so the hub shows the pack as revoked.

Every step is shown as it happens and written to the audit log (tool `zoo_maintainer`; without the audit log nothing
starts). **Cancel** (Ctrl+C at a terminal) stops before the next step, up to the last merge; after the push it also
closes the publication's own pull request and deletes its branch, so nothing half-published stays behind (a merged
contribution waits under `contributions/` and is listed again). Before anything is signed,
the index on `main` must verify with your key or a trusted key of this framework. A refusal names the reason, what has
happened on GitHub so far (for example a pull request that stays open) and the next step: no `gh` or `git`, not logged
in (`gh auth login`), offline, a check that has not passed, a pack `zoo verify` rejects, a published file of the same
name, a clone with changes of its own (they are never thrown away).

- By hand: `scripts/zoo_sign_index.py`, a thin wrapper over the same code, creates the key (`keygen <name>`), prints
  the index entry of a checked pack (`entry <pack.zip> --url <https address>`) and signs an index
  (`sign index.json --key <name> [--previous <old index.json>]`; the version must be higher than the previous one).
- `scripts/community_repo/validate-contribution.yml` is the CI workflow template for the community repository. It
  runs on every pull request into `main` (it is the required check `validate` of the protected `main`) and always
  comes from `main` itself (`pull_request_target`): a pull request from a fork cannot rewrite the check that checks
  it. The job only reads (`contents: read`, no secret, no cache, no credentials kept in its one checkout, the
  framework's). The pull request's files are data only and never checked out: after the framework is installed, `main`
  and the head commit (by its id) are fetched quietly and without credentials into a repository without a working
  tree, so no file of the pull request is ever written out, nothing of it is run, sourced, installed or imported, and
  the steps read it with git alone (a checkout would also print the commit's subject, where a carriage return starts
  a workflow command); nothing the pull request sets (title, branch, commit messages, file names) is written into a
  script. The changes are computed by git between `main` and the head commit (from their one merge base, as GitHub
  merges them: a pull request with no or more than one merge base with `main` fails, because GitHub's merge would then
  combine bases the check does not see; a move counts as a deletion and an addition). A file name with a control
  character, a symbolic link, an executable file or a submodule fails for everyone. A pull request by anyone but the
  repository's owner, a member or a collaborator may only add pack files `contributions/<kind>/<name>.zip`; anything
  else it adds, changes or deletes (the workflow, `index.json`, `packs/`, a README, also the README of a kind folder,
  a deletion) fails, and the error names the file. The other changes of the owner, a member or a collaborator, such
  as the maintainer's publication (the pack moved to `packs/`, the signed index changed), are shown as notices and
  pass. Every added pack, whoever adds it, is copied out of git's objects and must be at most 5 MB and pass
  `llm-cli zoo verify`, whose privacy scrub also rejects a pack with a key in any of its files (the repository's
  secret scan skips binary files, so it does not run on the zips); what it prints is never read as a workflow
  command. The signing key never reaches CI. The maintainer sets the framework release the packs are checked with
  (`LCF_REF`); until then the template holds a placeholder, so the job fails. The repository also needs one setting:
  a pull request can still bring a workflow of its own that runs on `pull_request` with a job named `validate`, so
  under Settings > Actions > General, "Approval for running fork pull request workflows from contributors" must be
  "Require approval for all external contributors" (this check needs no approval, and a fork's workflow run is never
  approved). Bringing this version to a copy that still runs on `pull_request`: the pull request that changes it gets
  no `validate` from either copy, so add `pull_request:` next to `pull_request_target:` in that one pull request and
  remove it again in the very next one.

### What was removed

- The "swarm" upload: the XOR "SwarmCipher" (an obfuscation anyone could undo), `llm-cli swarm upload`, the hub's
  "Contribute to Swarm" button and its GitHub token prompt. An old swarm packet in `community/knowledge/` is a loose
  file that is never imported; sorting it is refused with the reason.
- Installing hand-copied module folders from `community/`. Community packs are installed with `llm-cli zoo install`
  or the hub.

---

## Next steps and the menu bar

The window never tells you to type a command. A message says what is wrong; a separate **next step** says what to do,
and the same step reads differently for each audience:

- **In the window** you read where to click, in your language, with an **Open** button that goes there: "Build
  Ditto's local model program: Ditto > Advanced > Local Runtime... > Build llama-server…". Inside that window the
  step names only the button.
- **On the command line** the same step prints the command, as before: `Next: Build Ditto's local model program: llmcf ditto
  runtime install --yes`.
- **An AI** gets the tool to call, or "only the person can do this" with the place in the window; an AI that
  works for the window (the call's channel is the window's chat or the window) is never told a command, an AI app on
  a command line also gets the command. (The chat marks its calls with that channel in a later step of wave 6.)

Steps that belong to another place (a command on the board, an administrator's command, another program's own
command) are shown with that command and a **Copy** button; the framework never runs them.

**Allow a command (human in the loop):** when Ditto or Mojo needs a step only you may allow, the framework prepares
the exact command from its own catalogue and asks: "Allow `llmcf ...`? What it does. Why it is needed now." Yes runs
exactly that command with the framework's own Python and shows its output; No runs nothing. The command is never free
text from an AI: it is a catalogue step with checked values (choices, names, ids; never a path you did not choose).
A step that deletes something opens the list of what goes (No is the default), a password or key is asked in a hidden
field and handed over through standard input, never on the command line. What runs is exactly what you read: a
changed proposal is refused. Only commands that finish without a terminal and do no more than the question says can be
allowed; anything else (reading a licence, for example) opens its place in the window. Each decision is recorded in
the activity record.

In the window, a step the framework may run has a **Run...** button wherever it reaches you: in the next steps under a
message or an error, and under a record in the chat that names what to do. **Run...** opens the question; **No** is
the default, and Enter, Escape or closing the question are a no. **Yes** runs the command in the background (the window
stays usable): its output, with secrets redacted, appears in the question and in the Ditto console beside the chat
(under "You allowed", or with **Show:** "Commands you allowed"), **Cancel** stops it, and the end says how it went with
the exit status. A hidden field is emptied the moment you click **Yes**, and its value is replaced by `[hidden]`
wherever the command's output would repeat it. Only your click answers the question: no AI can see, fill or press it.
On the command line there is no such question: the same step is printed as "Next: ...: llmcf ...", and you type it.

**Windows in your language:** every window, its messages, its file dialogs and the status bar are in the language you
chose. Terms understood everywhere (Build, Target, Token, the names of formats and licences) stay as they are, and so
do a server's or a tool's own words. Some errors that come from the framework's core are still English, for example
those of the build service, of a board's bundle and of the model archive.

**Errors in your language:** an error is shown with a plain summary in your language, the next step, and the English
technical detail to expand and copy (Ditto reads the English detail and explains it to you).

**Starting without a terminal:** on Linux the framework is in your application menu (**LLM Cross-Compiler
Framework**, your own entry, written by the installer), on Windows in the Start menu and, if you want, on the desktop;
both open the window without a terminal or console window. When the window meets an error nobody caught, it does not
just vanish: a dialog says so in plain words, with **Open Log Folder**, **Copy details** (the traceback, the version,
Python and the system, without secrets or your home folder, for a bug report), with the setting `enable_telemetry`
(your opt-in, off by default) **Report on GitHub...** (after your yes, GitHub's form for a new issue opens in your
browser filled with those details; nothing is sent until you submit it there), and **Close**, and the program keeps
running; a burst of errors shows one dialog that counts the rest. Everything the window logs is in `gui.log` in your
log folder; a crash before the window exists leaves a `crash-<time>.txt` there (on Windows also a message box). The
entry is shown, repaired and removed under **File > Settings...**, **Update**, **Start entry**, or with `llmcf
launcher status|install|remove`.

**The framework's log:** every process (the CLI, the GUI, the MCP server) writes to `framework.log`, one JSON object
per line, private to you. **Help > Framework Log...** (`llmcf logs show`) shows its newest entries, chosen by level,
the last minutes and the part of the framework; **Export...** (`llmcf logs export`) writes them to a file with your
home folder written as `~USER`, for a bug report. It says where an error happened (its part and its step, once, with
its trace) and how long a step took (every build step, every job and board session, a tool call of 2 seconds or more, a Mojo check of 1 second or
more); its row **Level of a part** (`llmcf logs level`) gives one part of the framework its own level, for example
`BuildEngine` on debug while everything else stays at info, or a part on trace for its finest entries (each tool
call, board operation and job state change, in closed words).

**Job records:** what a long operation other than a model build (a crawl, a deploy, a download, a runtime build)
answered is kept as its record until you delete it. **Help > Job Records...** (`llmcf jobs list`) lists them with
their size and deletes the ones you pick (`llmcf jobs delete`): by id, older than a number of days, or all ended
ones, with the full list and its size first, into the trash or for good. A running job's record is never offered.

**The menu bar** (translated, with Alt shortcuts; the object names of the entries stay the same, so every path of the
command line keeps its mouse path):

- **File:** Trash..., Output Folder..., Settings..., Exit.
- **Build:** Targets..., Build History....
- **Boards:** Boards and Devices....
- **Ditto:** Set up Ditto... (first; it opens the AI settings until the setup guide comes), AI Settings..., Tool
  Permissions..., Folders the AI May Use..., Pending Approvals..., Fix Proposals from AI Apps..., and **Advanced**:
  Local Runtime..., Local Models..., Evaluation....
- **Security:** Set OpenAI API Key..., Secrets..., Sign-in Overview..., Key Storage..., Audit Log..., AI App
  Connections (MCP)....
- **View:** the chat panel and writing in the chat.
- **Tools:** Create Hardware Module..., Hugging Face Model Browser..., **Knowledge** (Open Community Hub,
  Knowledge Snapshots..., Knowledge Sources..., Index the Framework's Documentation..., Deep Ingest Notice...), **Maintenance**
  (Framework Build Images..., Mojo Health Check...), Spoken Announcements, Clear Input History....
- **Help:** Framework Log..., Job Records..., About....

**One settings window:** **File > Settings...** is the one place for every setting, so you never need the command
line for one. Its pages, in a list on the left: **General** (the language, English or Deutsch, beside the German form
of address, the framework mode and the build defaults), **Ditto** (the AI settings, the tool permissions and the
folders the AI may use), **Language model** (the local runtime: where Ditto's local server runs and its memory
budget; the sign-in of every provider with its keys and server address; the secrets; the key storage), **Update**
(check for new commits, only the tested dependency set, **Update Framework...**, the start entry), then **Local network**, **Build
doorbell**, **Ditto in editors**, **Source repositories** and **Effective settings**. The old entries still work and
open their page: **Ditto > AI Settings...**, **Tool Permissions...**, **Tool Sets...**, **Folders the AI May Use...**, **Security >
Secrets...**, **Sign-in Overview...**, **Key Storage...**, **Set OpenAI API Key...** (the sign-in with OpenAI
selected) and **Tools > Maintenance > Update Framework...**. A page that saves (the AI settings, the permissions)
stays open and says on the window's bottom line what was saved. A new language applies at once to the menus, the tab
titles, the chat panel, the standard buttons, the settings window (it opens again) and every window opened from then
on; the contents of the Builder, Deployment and Auto-Tuning tabs and the status bar change at the next start, and a
window that is open keeps its texts until you open it again. Keys stay in the encrypted vault, in masked fields; no AI
can change the permissions, the folders, a key or the key storage. Every setting has its command too:
`llmcf config set` (the language, the form of address, the framework mode, the build defaults and Ditto's AI
settings, checked by the same rules), `llm-cli ditto login`, `llm-cli tools permissions`, `llm-cli tools folders`,
`llm-cli ditto runtime ensure`, `llm-cli ditto cache set`, `llm-cli ditto auth storage` and `llm-cli update`.

A text that names a place writes `{path:<objectName>}`; the window fills it from the labels on screen in your
language, so a path in a message always matches the menu you see. For contributors:
[CONTRIBUTING.md](../CONTRIBUTING.md#next-steps-instead-of-commands).

---

## Secret scan for contributors

The repository protects itself against committed credentials. `scripts/secret_scan.py` (standard library only)
recognizes provider API keys, tokens, private keys, certificates and credential files. It runs as a pre-commit and
pre-push hook (`make hooks`) and as a CI job over the whole history. Personal strings such as your e-mail address
or user name go into `.git/info/secret-patterns`, which is never committed. Findings are printed redacted. A value
in a provider's exact token format is reported even when it looks fake, because GitHub's push protection would
refuse the push anyway. Details: [CONTRIBUTING.md](../CONTRIBUTING.md).

---

## Known gaps

What does not work yet, so you are not surprised:

- **The framework in a container builds no models:** the image you build yourself ([Container
  setup](Container_Setup.md)) has no Docker inside, so conversions run on a computer where the framework is installed
  directly.
- **Windows hosts:** conversions on a Windows host are not verified.
- **Browser and cloud sign-in:** OAuth flows and the credential chains of AWS, Google Cloud and Azure are not
  available yet; Ditto signs in with API keys, and local engines need none.
- **Device runtime:** the self-built llama.cpp runtime on a board works from the command line and is tested with a
  fake SSH channel, not yet on a real board; there is no GUI or MCP tool for it yet.
- **Benchmark window:** measured for real on this computer only with a llama-bench built by hand from the pinned
  commit in place of the build store's; the Docker sandbox and a board are tested with stand-ins.
- **Deep Ingest** runs only from the module wizard in the GUI; there is no CLI command for it. Restoring a
  knowledge-base snapshot is not available from the GUI or the CLI.
- **Reranking** runs only for build recommendations; `rag_rerank_default` adds the chat and the MCP tool
  `search_knowledge`.
- **Spoken announcements** are tested with simulated speech engines only, not with the real voices of Windows,
  macOS or Linux.
- **Community zoo:** the community repository is set (`community_repo`: `Smilez1985/Edge-LLM-Knowledge-Base`), but
  its contribution workflow, signed index and maintainer key are not published yet (`configs/community_keys.yml` is
  empty, `community_index_url` stays empty until the first signed index exists there), so only pack files can be
  installed.
- Smaller CLI gaps are listed in [CLI_Usage.md](CLI_Usage.md#known-limitations).

What is planned: [roadmap](ROADMAP.md). What changed: [CHANGELOG](../CHANGELOG.md).
