Version 3.4.0 · Last updated 2026-11-13

**English** · [Deutsch](CLI_Usage_DE.md)

# Command line (`llm-cli`)

The command line can do everything you need on a server without a screen, in scripts and in CI: check the
installation, convert models, deploy them, set up Ditto and its local model, manage tool permissions, run the
MCP server and share or install community packs. Every command and option below was taken from the real `--help`
output of this version.

Back to the [README](../README.md) · Features in detail: [Features.md](Features.md)

---

## Contents

- [Calling the CLI](#calling-the-cli)
- [Global options, output and exit codes](#global-options-output-and-exit-codes)
- [Overview of all commands](#overview-of-all-commands)
- [mojo](#mojo): health check (Mojo Oracle) and repairs (Mojo Miracle)
- [doctor](#doctor): the old name of `mojo`
- [logs](#logs): the framework's log (`show`, `export`)
- [jobs](#jobs): the records of ended jobs (`list`, `delete`)
- [update](#update): update the framework (git fast-forward, then the installer again)
- [launcher](#launcher): the start entry without a terminal (`status`, `install`, `remove`)
- [knowledge](#knowledge): `snapshots` (`list`, `prune`, `delete`, `export`)
- [targets](#targets): `list`, `validate`
- [build](#build): `start`, `preflight`, `tune`, `save`, `deps`, `status`
- [deploy](#deploy): `list-artifacts`, `package`, `run`, `devices`, `ssh-config`
- [ditto](#ditto): `login`, `logout`, `auth`, `setup`, `ask`, `console`, `eval`, `runtime`, `models`
- [upstream](#upstream): the upstream projects' issues and pull requests on GitHub (`search`, `issue`, `pull`, `rules`)
- [tools](#tools): `list`, `permissions`, `audit`
- [agents](#agents): `list`, `search`, `add`, `remove`, `login`, `run`
- [mcp](#mcp): `serve`, `config`, `token add|list|rotate|revoke`
- [acp](#acp): Ditto as an agent of editors (`config`, `servers`)
- [secrets](#secrets): `set`, `list`
- [module](#module): `create`, `generate-ai`, `edit`, `repair`, `fields`, `propose-values`
- [vendor](#vendor): vendor files that may not be passed on (`list`, `fetch`, `add`)
- [scan](#scan): hardware probe
- [device](#device): `list`, `settings`, `runtime`
- [bundle](#bundle): `plan`, `build`, `list`, `deploy`, `status`, `uninstall`, `rollback`, `delete`, `block`, `harness`
- [config](#config): `show`, `output-folder`, `repos`
- [zoo](#zoo): `list`, `show`, `install`, `verify`, `export`, `keys`, `maintainer`
- [trash](#trash): `list`, `restore`, `empty`
- [models](#models): `take-over`, `list`, `delete`, `bench`, `archive`
- [Known limitations](#known-limitations)

---

## Calling the CLI

| Installation | Command |
|---|---|
| Linux installer (`install.sh`) | `cd /opt/llm-cross-compiler-framework` and then `.venv/bin/python -m orchestrator.cli ...` |
| Windows installer (`install.bat`) | `cd /d "C:\Program Files\LLM-Cross-Compiler-Framework"` and then `.venv\Scripts\python.exe -m orchestrator.cli ...` |
| Development setup (`uv sync`) | `llm-cli ...` |

`python -m orchestrator.cli` needs the installation folder on Python's search path. Either run it from that
folder, or set `PYTHONPATH`. On Linux this alias works from any folder:

```bash
alias llm-cli='PYTHONPATH=/opt/llm-cross-compiler-framework /opt/llm-cross-compiler-framework/.venv/bin/python -m orchestrator.cli'
```

The examples below use `llm-cli`. `llmcf` is the same program under its new name: the development
setup and the framework container have both commands, and `llmcf mojo` does exactly what `llm-cli mojo` does.

### Environment variables

| Variable | Effect |
|---|---|
| `LLM_FRAMEWORK_CONFIG_DIR` | Settings folder (`config.yml`). Default: `configs/` in the installation if writable, otherwise `~/.llm-framework`. The working directory is never used. |
| `LLM_FRAMEWORK_HOME` | Personal state folder. Default: `~/.llm-framework`. If you may not write to the installation folder (for example `C:\Program Files`), the data folders `output/`, `cache/` and `models/` are there too. |
| `LLM_FRAMEWORK_MODELS_DIR` | Models folder; Ditto's local models are in its `ditto/` subfolder. Default: `models/` in the installation if writable, otherwise in the personal folder. |
| `LLM_FRAMEWORK_<KEY>` | Overrides one setting for this run, e.g. `LLM_FRAMEWORK_AI_PROVIDER=local` or `LLM_FRAMEWORK_BUILD_MEMORY_LIMIT=24g`. Only known setting names count. |
| `LLM_SECRET_STORAGE` | How the secrets vault is protected for this run, e.g. `ephemeral` in CI (see [secrets](#secrets)). |
| `OPENAI_CUSTOM_HEADERS`, `ANTHROPIC_CUSTOM_HEADERS` | Removed at startup with a warning, so they cannot replace the stored key; the setting `ai_allow_sdk_env_headers: true` keeps them. |
| `ANTHROPIC_LOG`, `OPENAI_LOG` | `debug` is lowered to `info` unless `--debug-http` is given. |

---

## Global options, output and exit codes

```
llm-cli [OPTIONS] COMMAND [ARGS]...
```

| Option | Meaning |
|---|---|
| `--version` | Print the version and exit (in the GUI: **Help > About**). |
| `-c, --config PATH` | Use this settings file (YAML or JSON, must exist). Its folder becomes the settings folder for this run (a `config.yml` there is read as well), and the file's own values win over it. The usual settings folder is not read then. A file that cannot be read is named on stderr and ignored; the other settings (that `config.yml`, `LLM_FRAMEWORK_*` variables, defaults) still apply. |
| `-v, --verbose` | Log level `DEBUG`. |
| `-q, --quiet` | Log level `ERROR` and no start banner. |
| `--log-level [DEBUG\|INFO\|WARNING\|ERROR]` | Log level (default `INFO`). |
| `--debug-http` | Show the debug output of the HTTP libraries and the AI provider SDKs on stderr, and keep `ANTHROPIC_LOG=debug` / `OPENAI_LOG=debug`. Without it these loggers stay at `INFO` even with `--verbose`, and the two variables are lowered to `info`. |
| `--help` | Help for the CLI, a group or a command, e.g. `llm-cli ditto runtime start --help`. |

Global options go before the command: `llm-cli -q doctor`, not `llm-cli doctor -q`.

Credentials (API keys, tokens, `Authorization`, `x-api-key` and cookie headers, sign-in codes and tokens in
URLs) are redacted in every log line and traceback, also with `--debug-http`.

**Output:** the start banner and log messages go to stderr; results go to stdout, and so do most messages a
command prints itself, including its error messages. For `llm-cli ditto ask` only the answer goes to stdout, the
sign-in commands (`ditto login`, `logout`, `auth`) print errors, warnings and questions to stderr, and for
`llm-cli mcp serve` stdout carries the MCP protocol.

**Exit codes:**

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | The command failed (for example a failed build, a failed deployment, a package that could not be created, a secret that could not be stored, a hardware probe that wrote no file, a damaged audit log, an AI error) |
| 2 | Invalid input: unknown option, an unknown target or an unsupported format/board/quantization combination (`build start`), an unknown provider (`--provider`), an unknown model tier (`ditto models download`), no matching evaluation case (`ditto eval`), a missing pack id, file or source (`zoo install`, `zoo export`), a key file without a usable key or not a text file (`--to`, `--from`), `--from` for a pack that is not encrypted (`zoo install`), `--to` together with `--passphrase` (`zoo export`) |
| 3 | Sign-in: the provider rejected the credential (`ditto login`, `ditto auth status --check`) |
| 4 | Sign-in: the provider or the local server cannot be reached |
| 5 | The credential vault cannot be used (no usable keyring, no passphrase, a damaged vault); the message names the choices. Every command that needs the vault uses it |
| 6 | Sign-in: the method is not available in this version, or the provider was removed |
| 130 | `build start` was interrupted with Ctrl+C (the build was cancelled first) |

`llm-cli mojo` and `llm-cli doctor` use 0 (OK), 1 (warnings) and 2 (errors); `llm-cli ditto eval --min-pass` returns
1 when a run stays below the given share.

---

## Overview of all commands

| Command | What it does |
|---|---|
| `mojo` | Check the installation (Mojo Oracle) and repair what can be repaired safely (Mojo Miracle) |
| `doctor` | The old name of `mojo`, with its options of 3.0.0 |
| `logs show` / `logs export` | The newest entries of the framework's log / the log written to a file |
| `logs move` / `logs delete-old` | Move your records (builds, jobs, logs, audit log) into the store service `llmcf-store` / delete the old copy after it, with your answers at a terminal |
| `jobs list` / `jobs delete` | The records of ended jobs with their size / delete the ones you pick |
| `update` | Update the framework: the checkout you installed from moves forward, then its installer runs again with the newest compatible dependencies |
| `launcher status` / `install` / `remove` | The start entry that opens the GUI without a terminal (the Linux application-menu entry, the Windows Start-menu shortcut): show it, create or repair it, remove your own |
| `knowledge snapshots` | List the knowledge base's snapshots with full path, name, size and what each is; delete the ones you pick, or export them; after the move into `llmcf-store`, move or delete the ones still in your own folder: `move-old`, `delete-old` |
| `knowledge move` | Move your knowledge base and Ditto's archive into the store service `llmcf-store`, with your answers at a terminal |
| `knowledge index-docs` | Add the framework's own documentation (and with `--with-code` its code) to the knowledge base |
| `knowledge storage` | Where the knowledge base is stored (Qdrant Edge or the Markdown vault), the change of store, the conversion of an older one, and the folders left behind: `switch`, `delete-unused`, `convert`, `delete-old` |
| `knowledge loose` / `knowledge sort` | List the loose knowledge files / sort one into a topic or target folder after the pack checks and your confirmation, then import it |
| `trash list` / `restore` / `empty` | What deletions moved to the trash; put entries back; delete the ones you pick for good |
| `models suggestions` | The model suggestions of the source catalogue: exact Hugging Face ids that need no token, small models first |
| `models take-over` | Copy what earlier versions of the Hugging Face browser saved in the Hugging Face cache into the models folder, each file checked, then offer to remove the old copies |
| `models list` / `models delete` | Every downloaded model and every build in one list (the Models tab) / delete rows of it, each through its own deletion |
| `models bench` / `models bench-results` | Measure a GGUF model with llama-bench on this computer (the Benchmark window) / the kept runs |
| `models compare` | Compare the quality of GGUF models of the list by their perplexity on the auto-tuning's evaluation text (Compare Quality... in the Models tab) |
| `models archive write` / `take` / `list` / `delete` | A portable model archive for a computer without a network: write one from a Hugging Face model at its exact commit, take one in after its checks and your yes to its licence, list and delete the ones taken in (Model Archives... in the Models tab) |
| `targets list` / `targets validate` | List hardware targets with their boards and formats / check that a target loads and its capabilities are valid |
| `targets boards` | Each board of a target with its optimization profile and its benchmark rows (measured, published or unmeasured) |
| `build start` / `build status` | Convert and quantize a model / show builds, also those the GUI, the MCP server or another CLI call started |
| `build preflight` | The pre-flight check of a build without starting it: the hardware probes against what the build and the target's SDK need; with `--model` the memory estimate of the model on the board |
| `build tune` | Auto-Tuning: measure a model's quantization types for a board (KL divergence and top-1 agreement against the original), show the reports and build the recommended type |
| `build save` | Save a build that waits in the framework's build folder to the output folder or another folder |
| `build image plan/sources/export/import` | The build container image of a target: can an offline build make it, the build sources in your network, move it to another offline computer as a checked file |
| `build preload write/take` | The build's preload for a computer without any network: scripts for exactly what an offline build lacks, and the archive they write taken in |
| `build source-image list/take` | A target's source images, and the files taken from an image its vendor publishes only as a file |
| `build deps` | List, fetch and delete the dependencies of module CMake options that are fetched before a build |
| `build logs list/show/delete` | The full log of every ended build, kept until you delete it |
| `build interrupted list/continue/delete` | A build that stopped with finished stages kept: continue it, or delete what it left |
| `deploy list-artifacts` / `deploy package` / `deploy run` | List finished builds / pack a build into a ZIP / upload and install it on a board |
| `deploy ssh-config show/edit/import` | The framework's own OpenSSH settings file (read instead of `~/.ssh/config`): show it, set a board's block, copy one block from `~/.ssh/config` |
| `ditto login` / `ditto logout` | Sign Ditto in to a provider (the key from a hidden prompt, stdin or an environment variable, checked before it is stored) / sign out |
| `ditto auth status/methods/balance/storage/rotate-key` | Sign-in state of every provider / the sign-in methods / what is left on the accounts / how the credential vault is protected / a new vault key |
| `ditto setup` | Set the tool permissions (the same choices as the GUI's first-start dialog) |
| `ditto ask` | Ask Ditto one question |
| `ditto console` | What Ditto and AI apps type and do, as the Ditto console beside the chat shows it; `--follow` keeps printing |
| `ditto context` | The context window of Ditto's chat model with its source, the token counting, the compactions (`original`, `undo`) and the cloud cache (`cache`) |
| `ditto archive` | Ditto's archive of what it learned from tool results: `list`, `search`, `show`, `confirm`, `unconfirm`, `delete`, `undo`, `export` as Markdown or as a signed file, `import` of such a file, `files` and `remove-file` for what other computers' files brought, `snapshot` and `restore` of the whole archive, and the `level` that decides when Ditto confirms by itself |
| `ditto eval` | Grade Ditto on fixed test cases, or the knowledge-base search |
| `ditto runtime install/start/status/stop/import/export/prune` | The managed local model server (llama.cpp, built on this machine) for offline mode |
| `ditto runtime ensure` | Install Ditto's local model server when it is not there, bare metal or in Docker; `--force` switches the mode |
| `ditto runtime export-source/import-source` | Carry the pinned llama.cpp source to an air-gapped machine as a git bundle (checked by its commit) |
| `ditto models list/download` | The model tiers for offline mode |
| `ditto cache` / `ditto cache set` | The memory budget of Ditto's local server: prompt cache, keep time, KV cache |
| `upstream search/issue/pull/rules` | The issues and pull requests of the projects llmcf uses, read from GitHub (only the manifest's repositories) |
| `tools list` / `tools permissions` / `tools audit` | The framework tools, their permissions and the audit log |
| `agents list/search/add/remove/login/run` | External ACP agents you pick (Claude Agent, Codex, Gemini CLI, your own program), run with the framework's tools |
| `mcp serve` / `mcp config` | Run the MCP server / show how to connect AI clients |
| `acp` / `acp config` / `acp servers` | Ditto as an agent of editors that speak ACP (the editor starts it) / show the editor entry / the MCP servers editors passed, with your consent per entry |
| `secrets set` / `secrets list` | Store a token (Hugging Face, GitHub) / list the stored names |
| `secrets move` / `secrets delete-old` | Move your vault into the store service `llmcf-store` / delete the old vault after it, with your answers at a terminal |
| `module create` / `module generate-ai` / `module edit` / `module repair` | Create a new hardware target, by questions or from a probe file with Ditto / edit its files with a diff and the checks / repair it after a failed build, by hand or from its error log |
| `module fields` / `module propose-values` | The variables of a target format of the general template / Ditto's proposal of their values from a probe and the crawled vendor documentation, each with its source and confidence |
| `vendor list` / `vendor fetch` / `vendor add` | The vendor files a target names that may not be passed on / show a file's licence and take your own yes / give the file you downloaded, checked by its sha256 |
| `scan` | Run the hardware probe on this computer or, with `--device`, on a board over SSH, or with `--import` store a board's probe file, and print its probe id |
| `device list` / `device settings` | The probed boards / how the runtime is installed on a board (start script or systemd), decided before a deployment |
| `device runtime plan/build/deploy/verify/status` | The self-built llama.cpp runtime of a board: plan it from the board's profile, cross-build it, install it over SSH and check it there |
| `config show` / `config repos` | Show the effective settings and where each comes from / manage source repository overrides |
| `config local-network` | What offline mode counts as local, and what you count as local yourself (a VPN, a host, an address range) |
| `config doorbell` | Your MQTT broker for the build doorbell, and a test doorbell |
| `config output-folder` | Show or set the output folder finished models are saved to |
| `config take-over` | Move what an earlier version kept in the installation folder into your own folders |
| `config set framework_mode` | Your framework mode: private (the default) or enterprise (only OpenSSH with sudo on a board) |
| `config set default_enable_imatrix` | Build defaults: the importance matrix, the calibration text file and the shipped text's languages |
| `config set language` | The language of the program (en or de) and the German form of address (`form_of_address`: du or sie) |
| `config set ai_provider` | Ditto's AI settings (provider, model, address, effort, privacy, fallback chain, knowledge base, offline mode), checked as in the window |
| `config set ai_cache_ttl` | Ditto's cloud cache: Claude's cache lifetime (5m or 1h) and the soft cap `ai_cache_cost_limit` in US dollars |
| `zoo list` / `zoo show` | List the community zoo and the installed packs / show one entry |
| `zoo install` / `zoo verify` | Install a community pack after checks and your confirmation / check installed packs or a pack file |
| `zoo uninstall` | Uninstall an installed pack after the exact list and your confirmation ("No" by default) |
| `zoo export` / `zoo keys` | Make a signed pack of your own target, build or knowledge base (and open a pull request) / show your public keys |
| `zoo maintainer key` / `review` / `revoke` | For the maintainer of the community repository: create the index signing key / review and publish contributions / revoke a published pack |

---

## mojo

```
llm-cli mojo [--oracle | --miracle] [--json] [--board NAME]
```

The health check (it was called `doctor`). **Mojo Oracle** (the default) only looks: it checks Python, the
Docker daemon, its version (Docker Engine 20.10 or newer) and buildx, how busy this computer's CPU and memory are
right now, free disk space for the cache, output and build folders, the targets and their capabilities,
the privacy of the personal folder, the secrets store and the keyring, the tool permissions, the MCP tokens, the audit
log, the chat feed (it can be written, its newest entries verify), the shipped calibration data, the installed community
packs (revoked, changed or imported from a file), the knowledge snapshots (how many, their size against the free space
of their disk, and where; there is no limit, so their number is never a warning), the local llama.cpp runtime (in Docker
mode: Ditto's image) and the boards you trusted. It also says where Docker keeps its images and how much
the framework's build images use (moving that folder is an administrator's step, see [Container
setup](Container_Setup.md#10-where-docker-keeps-images)).

**Boards:** Mojo makes no network contact with a board unless you ask it to. It reports what the framework recorded:
a host key in its `known_hosts` that changed or is gone, and the last deploy, runtime deploy, verify, benchmark or
probe that could not reach a board, with its reason code (`device_host_down`, `device_port_closed`,
`device_auth_failed`, `device_host_key_changed`) and the next step. For a board such a fact points to it asks at a
terminal "Check <board> now? [y/N]"; with `y` it opens one connection to the board's SSH port (no login, no password)
and prints the result. Without a terminal it prints the command instead. `--board NAME` checks one board right away.

For every warning and error it prints what it found, where (the full path or the object), why it matters, a hint and
whether Mojo Miracle can repair it, with the plan of a repair (what changes, before and after, whether it can be
undone). One sentence at the end counts every problem by what can be done about it. When Mojo Miracle can act on a
problem, it asks at a terminal "Run Mojo Miracle now? [y/N]"; with `y` Mojo Miracle runs without the command typed
again, and No (the default) changes nothing.

**Mojo Miracle** makes only harmless repairs: it narrows the state folder to your user, or switches Ditto's server to
an intact stored llama.cpp build when the active one is missing. Each repair is a plan bound to its hash, recorded in
the audit log before it runs (or nothing changes), applied only while nothing changed since the plan (a folder is
opened without following a link), and checked again afterwards; only one Mojo Miracle runs at a time. Freeing disk
space means deleting: at a terminal Mojo Miracle shows the framework's build images (name, image id, size, what each
is; nothing ticked) and deletes exactly those you type and confirm (the default answer is no); the Docker build cache
is never cleared. Then it reports every problem: repaired (checked again), already gone, still there, or not
repaired with the reason (deleting needs your list, needs you, needs an administrator, not repairable automatically,
failed). A problem the check afterwards finds for the first time is listed as new. Details: [Mojo.md](Mojo.md).

When Mojo Miracle ends after Mojo Oracle at a terminal (you answered `y` to "Run Mojo Miracle now?", or ran
`llmcf mojo --miracle` while an earlier `llmcf mojo` at the terminal is still open), the console shows Mojo's crystal
ball, in colour where the console can show colour, and under it "[Mojo] Miracle managed. The oracle is pleased." when
it repaired at least one problem, none is left and nothing new turned up, or "[Mojo] 404 - miracle not found" when
there was nothing to repair. It never shows with `--json`, without a terminal, through the AI tools or in the GUI;
the open Oracle run is a small private note in your personal folder; it expires after one hour, and every Mojo
Miracle run of yours removes it when it ends (also `--miracle --json` and `llm-cli doctor --fix`, which show no logo).

| Option | Meaning |
|---|---|
| `--oracle` | Only look and report what was found (the default); at a terminal it then offers Mojo Miracle. |
| `--miracle` | Repair what can be repaired, then report what was repaired, what was not and why. Without a terminal (a pipe, a script, an AI app) only the harmless repairs run and nothing is deleted. |
| `--json` | Machine-readable output: the keys of `doctor --json` plus `mode`, `summary` and, per finding, `where`, `why`, `repair_id`, `cannot` and `miracle`, and `check_board` (the board, its device ID and the command that checks it) for a board a recorded fact points to; with `--miracle` also `repaired`, `already_gone`, `not_repaired` and `new_problems`. Never asks, never deletes and contacts no board. |
| `--board NAME` | Check this one trusted board now: its label, device ID or address (one connection to its SSH port, no login). Only with `--oracle`. A name that fits no board, or several, lists the trusted boards and exits with 2. |

Disk space: one rule for every check (the framework's disk rule): a disk keeps its reserve free, 2 GiB or 2 % of the disk, whichever is larger, after what running builds and downloads have reserved there. Less than the reserve is an error, less than twice the reserve a warning.

```bash
llmcf mojo
llmcf mojo --miracle
llmcf mojo --oracle --board "Kitchen board"
llm-cli mojo --json > mojo.json
```

In the GUI: **Tools > Mojo Health Check...** runs Mojo Oracle when it opens (**Check again** runs it once more) and
shows every finding as the command prints it: the severity as text with its mark and icon, the area, the message,
where, why it matters, the next step, what Mojo Miracle can do with the steps of its plan, the summary sentence and an
overall line with the exit code. **Run Mojo Miracle...** (`--miracle`) asks "Run Mojo Miracle now?" (No is the
default), applies exactly the plans shown and opens the framework's build images in the deletion dialog (the full
list, nothing ticked), then shows what was repaired, what was not and why. Each board a recorded fact points to gets
**Check <board> now**, and **Check a board...** (`--board`) checks any trusted board you pick (label and address;
two boards that read the same, such as a board set up again with a new host key, also show their device ID): one
connection to its SSH port, no login. The Deployment tab's **Check this board** (group "Benchmark on a board")
checks the chosen board the same way.

---

## doctor

```
llm-cli doctor [--json] [--fix] [--tier 1|2]
```

The old name of [mojo](#mojo); options, output and exit codes stay as in 3.0.0, and a short note on stderr names
`llmcf mojo`.

| Option | Meaning |
|---|---|
| `--json` | Machine-readable output (findings, fixes, exit code). With `--fix --tier 2` it also lists the framework's build images and where Docker keeps them (`framework_images`), but never deletes them. |
| `--fix` | Apply the automatic fixes up to `--tier`, then check again. These are the harmless, audited repairs of Mojo Miracle; a problem still present is shown with the reason. |
| `--tier INTEGER RANGE` | `1` (default): harmless fixes (makes the personal folder private). `2`: also lists every build image of the framework (left over from earlier builds without a name, the named `llm-framework/<target>:last-build` images and the runtime builder images; name, image id, size and what each is), nothing picked. You type the numbers of the ones to delete and confirm exactly those at a terminal (the default answer is no). Without a terminal (a pipe, a script, an AI app) it only lists them. The GUI's **Tools > Framework Build Images...** is the same list. The Docker build cache is never cleared: it cannot be limited to the framework. |

```bash
llm-cli doctor
llm-cli doctor --json > doctor.json
llm-cli doctor --fix --tier 2
```

In the GUI: **Tools > Mojo Health Check...** (the check; **Run Mojo Miracle...** makes the repairs of `--fix`) and
**Tools > Framework Build Images...** (the list of `--tier 2`).

---

## update

```
llm-cli update [--check] [--offline] [--yes]
```

Updates the framework: the git checkout you installed from moves forward (fast-forward only; a checkout with
commits of its own stays as it is and the command says why), then its installer runs again (`install.sh` with sudo,
`install.bat` on Windows). The installer resolves the newest compatible dependencies on every run, audits and checks
them and keeps a way back, so an update is one more run of it. The installed copy has no `.git`; the installer
writes the checkout it ran from into `.install_source` there, and `update` starts from that checkout. On Windows the
installer starts in a console of its own and the command ends at once, since the installer replaces the environment
it runs from.

| Option | Meaning |
|---|---|
| `--check` | Only say how many new commits the checkout's upstream has; nothing changes. |
| `--offline` | Passed to the installer: install the tested dependency set (`uv.lock`) without resolving anew and without trying the network: from your own mirror (`PIP_INDEX_URL`, `PIP_FIND_LINKS`) or a preload, which the installer writes and then waits for ([README](../README.md#a-computer-without-any-network-the-preload)). |
| `--yes` | Do not ask before the update starts (the default answer is no). The installer still asks its own questions. |

```bash
llm-cli update --check
llm-cli update
llm-cli update --offline
```

In the GUI: **File > Settings...**, page **Update** (also **Tools > Maintenance > Update Framework...**): **Check for
Updates** is `--check`, **Only the tested dependency set** is `--offline`, **Update Framework...** checks, asks with
"No" as the default, then runs the update in a terminal; on Windows in the installer's console, and the framework
closes. An AI never starts an update.

---

## logs

```
llm-cli logs show [--level trace|debug|info|warning|error] [--since MINUTES] [--part TEXT] [--lines N] [--json]
llm-cli logs export FILE [--level trace|debug|info|warning|error] [--since MINUTES] [--format json|text]
llm-cli logs level PART trace|debug|info|warning|error|critical
llm-cli logs level PART --reset
llm-cli logs levels [--json]
```

The framework's one log, `framework.log`: what every process (the CLI, the GUI, the MCP server) did and what
failed, one JSON object per line, in `~/.llm-framework/logs` (or in `logs_dir` when you set it to an absolute folder),
with its older files `framework.log.1` to `.3`. `show` prints the newest entries, oldest first (errors red,
warnings yellow); `export` writes the entries to FILE, private to you and with your home folder written as `~USER`,
to read them or to attach them to a bug report. Both read without starting the framework.

| Option | Meaning |
|---|---|
| `--level` | The lowest level: `info` for `show` and `trace` (everything) for `export` by default; `trace` is below `debug`. |
| `--since MINUTES` | Only the last MINUTES minutes; 0 (the default) is all. |
| `--part TEXT` | (`show`) Only the parts of the framework whose name contains TEXT, for example `BuildEngine` or `mojo`. |
| `--lines N` | (`show`) The newest N entries; 50 by default. |
| `--json` | (`show`) The entries as a JSON list, for scripts. |
| `--format json\|text` | (`export`) The file's format; by default from its name: `.json` is JSON, any other name text. |

```bash
llm-cli logs show --level warning --since 60
llm-cli logs export ~/framework-log.json --since 1440
```

The log also says where an error happened and how long a step took: every step of a build, a tool call that took
2 seconds or longer and a Mojo check that took 1 second or longer get an entry with the step and its duration (level
`PERFORMANCE`, shown from `info` on), and an error names its part and its step once, with its trace. Every job and every board session gets an entry with its duration from its start to its end (`and failed` when a job did not end done).

Below `debug`, the level `trace` holds the finest entries, in closed words only: each operation a board session sends (its verb, never its arguments), each tool call (the tool and the kind of caller, for example `mcp`) and each change of a job's state (its id, kind and state). A part writes them only when you set it to `trace`.

`level` gives one part of the framework its own level, saved in your settings (`log_levels`): PART is a name as
`show` prints it (for example `BuildEngine`, `ToolRegistry`, `Mojo`) or the start of one up to a dot
(`orchestrator.Core` covers every part below it); the most specific one wins. `--reset` removes the part's own level,
and `levels` lists the parts that have one. A part set to `debug` or `trace` reaches `framework.log` too, while every other part
stays at its level. Processes started later take the change; a running GUI takes it when you set it in its window or
at its next start. Only you set it; an AI may read it.

```bash
llm-cli logs level BuildEngine debug
llm-cli logs level ToolRegistry trace
llm-cli logs level BuildEngine --reset
```

In the GUI: **Help > Framework Log...** shows the same entries with the same choices (level, last minutes, part,
newest entries), **Export...** writes the entries of that choice to a file (a `.json` name is JSON), **Open Log
Folder** shows the folder, and the row **Level of a part** sets (**Set Level**) and removes (**Reset**) a part's own
level, with the parts that have one beside it.

### logs move

```
llm-cli logs move
```

Moves your records into the store service `llmcf-store` ([decision](DESIGN.md#decision-round-162)): your build requests,
your builds with their full logs, your jobs, the fix proposals of AI apps, your benchmark results, the audit log and
`framework.log`. It is offered where the service is set up and answers and your records did not move yet; a build that
still runs holds it back until its end. Otherwise it says why not. It says how large your records are, then asks ("No"
is the default). The service compares the number and the checksum of everything with what was sent and takes it over in
one step; a move that breaks off leaves everything as it was (exit code 1). A record the service does not take is named
and stays in the old copy.

After the move your records are written and read in the service, by the GUI, the CLI, Mojo, Ditto and AI apps alike, and
programs that were already running follow without a new start. What was recorded before the move is marked as such and
teaches Ditto's archive nothing new. Last the command offers the deletion plan of the old copy ("No" is the default;
later with [`logs delete-old`](#logs-delete-old)). Without a terminal nothing is asked and nothing moves.

**At start, by itself:** as with [`knowledge move`](#knowledge-move), until you answer no; your no is kept in
`records_move_offer.json` in your state folder. A move that failed, a build that held it back, or Ctrl+C at a question is
no answer.

In the GUI: **Help > Framework Log... > Move into llmcf-store...** (shown while the move is offered).

```bash
llm-cli logs move
```

### logs delete-old

```
llm-cli logs delete-old
```

After the move, the deletion plan of the old copy in your own folders: the build requests, the build records and logs,
the jobs, the fix proposals, the benchmark results, the old audit log and the old `framework.log` files. It says which
records are only there because the service did not take them. You choose the items, and the trash or deletion for good;
exactly that is deleted, and it is written to the audit log in the service first. When the old copy changed since the
plan was shown, nothing is deleted. Audit logs you put aside earlier stay. Exit code 1 when something could not be
deleted.

In the GUI: **Help > Framework Log... > Delete the old copy of the records...** (shown after the move while an old copy
is there).

```bash
llm-cli logs delete-old
```

---

## jobs

```
llm-cli jobs list
llm-cli jobs delete JOB_ID... | --older-than DAYS | --all-ended
```

The records of ended jobs: a crawl, a deploy, a package, a download, a runtime build and the other long operations
that are not model builds. Each record is what `get_job_status` answers for that job (its result, error and notes)
and its entry in the job list. They are kept until you delete them ([decision](DESIGN.md#decision-round-145)).
`list` shows every record with its job id, kind, how and when it ended and its size, the total in its title. `delete`
offers the records you name: by id, those of jobs that ended more than DAYS days ago, or all ended ones (with ids and
`--older-than` together: the named ones that are older). It shows the full list with the size first, nothing ticked,
and asks whether to move them to the trash (`llm-cli trash restore` brings one back) or delete them for good, with
"No" as the default; without a terminal nothing is deleted. A running job's record is never offered, also not one
another process runs.

```bash
llm-cli jobs list
llm-cli jobs delete --older-than 30
```

In the GUI: **Help > Job Records...** lists the same records with the total, **Delete Selected...** offers the rows
you selected, **Delete Older...** those older than the days set beside it, and **Delete All Ended...** all of them,
each through the same deletion list.

---

## launcher

```
llm-cli launcher status
llm-cli launcher install
llm-cli launcher remove
```

The start entry that opens the GUI without a terminal. The installer writes it; these commands show, create or
repair, and remove it without installing again.

- **Linux**: your own desktop entry `llm-cross-compiler-framework.desktop` in `~/.local/share/applications` (or
  `$XDG_DATA_HOME/applications`), so the framework is in your application menu. It starts the installation's Python
  in `.venv` with `orchestrator/main.py` by absolute paths, without a shell or an activated environment, and without
  a terminal window. Each person on a computer has their own entry (the installer writes it for whoever runs it).
  Once the installation folder is gone, desktops hide the entry by themselves; `remove` deletes the file.
- **Windows**: the installer puts the shortcut for all accounts into the Start menu (and, if you said yes, on the
  desktop). It starts `pythonw.exe`, so no console window opens. `install` writes a shortcut of your own in your
  Start menu (no administrator rights needed) only when that one is missing or points elsewhere; `remove` removes
  only your own one (the one for all accounts goes with the uninstaller).

| Command | What it does |
|---|---|
| `status` | Where the entry is and whether it is there, up to date, made for another installation, or a file of that name the framework did not write (that one is never changed). |
| `install` | Creates the entry, or repairs it when it no longer fits this installation. |
| `remove` | Removes your own entry, only one the framework wrote. |

Each GUI start also rewrites your Linux entry when it no longer fits this installation, but never creates one you
removed. When the GUI meets an error nobody caught, a dialog says so in plain words, with **Open Log Folder** and
**Copy details** (the traceback, the version, Python and the system, without secrets or your home folder) and, if you
opted in with `llmcf config set enable_telemetry true`, **Report on GitHub...** (after your yes, GitHub's form for a
new issue opens in your browser filled with those details; nothing is sent until you submit it there); the log
is `gui.log` in your log folder (`~/.llm-framework/logs`), and `framework.log` is the one log of every process (the
CLI, the GUI and the MCP server write to it: one JSON object per line, private, rotated when a process starts), in
`~/.llm-framework/logs` too, or in `logs_dir` when you set it to an absolute folder. A crash before the window exists goes into a
`crash-<time>.txt` there.

In the GUI: **File > Settings...**, page **Update**, part **Start entry**: the state is `status`, **Create or Repair**
is `install`, **Remove** is `remove`.

---

## knowledge

### knowledge snapshots

```
llm-cli knowledge snapshots [list]
llm-cli knowledge snapshots prune
llm-cli knowledge snapshots delete NAME...
llm-cli knowledge snapshots export NAME... --to FOLDER
llm-cli knowledge snapshots move-old NAME... [--way recompute|as-is]
llm-cli knowledge snapshots delete-old [NAME...]
```

Before every Deep Ingest, every index of the framework's own documents (`knowledge index-docs`), every
restore and every knowledge pack import, the knowledge base is saved as a snapshot in `knowledge_snapshots/` of the
personal folder, so the change can be undone. Before a snapshot is made, its size is estimated: when it does not fit
on the disk (beside the reserve that always stays free), no snapshot is made and the change does not run either.
`list` (the default) shows every snapshot, oldest first, with its name, when it was taken, its size, what it is (for
example "backup of the knowledge base taken before a Deep Ingest", or "snapshot of Ditto's archive": those of the
[archive](#ditto-archive) lie in the same folder) and its full path. It ends with what the snapshots
use against the free space of that disk, and says when the next snapshot (about the size of the knowledge base's newest) would not fit
or would leave little space. It deletes nothing. The GUI shows the same list under **Tools > Knowledge Snapshots...**,
with a check box for each (none ticked).

There is no limit: the framework keeps as many snapshots as the disk holds, deletes none by itself, and no number of
them brings a reminder or a warning. To free space:

- `prune` lists every snapshot with a number (nothing is picked). You type the numbers to delete (for example `1,3`
  or `2-4`), choose `trash` (the default: you can restore them with [`trash restore`](#trash)) or `permanent`, and
  confirm exactly those (the default answer is no).
- `delete NAME...` lists exactly the named snapshots and asks the same way.
- `export NAME... --to FOLDER` copies the snapshots to an existing folder (on this computer, a USB stick, a network
  share) and checks each copy against the original by sha256. A file of the same name there is never overwritten; a
  copy that does not match is removed again and reported. Exporting never deletes a snapshot. Exit code 1 when a
  snapshot was not exported.

Deleting needs a terminal: without one (a pipe, a script, an AI app) the list is printed and nothing is deleted.
Every deletion is recorded in the audit log before anything is moved or deleted.

In the GUI: **Tools > Knowledge Snapshots...**: the same list, and the disk line says beforehand, in the same words,
whether the next snapshot fits; **Delete ticked…** for `prune` and `delete` (the deletion list, "No" is the default),
**Export ticked…** for `export --to`.

Once your knowledge base moved into the store service `llmcf-store`, the list, the disk line, deleting and exporting are
those of the service: its snapshots in your folder there, its disk as it measures it, and the snapshots you delete go
to its trash ([`trash`](#trash)) ([decision](DESIGN.md#decision-round-155)). The snapshots you kept in your own folder
at the move are listed below them as still there ([decision](DESIGN.md#decision-round-156)): `move-old NAME...` moves
them into the service one by one (`--way recompute`, the default, computes their vectors again with the service's
model; `--way as-is` takes them over as they are; a name taken there already gets a number), and they stay in your
folder until you delete them; `delete-old` deletes them with their deletion plan (into your own trash or for good,
"No" is the default; without NAME you pick from the list). Both need a terminal. In the GUI: the list **Still in your
own folder** with **Move ticked into llmcf-store...** and **Delete ticked old snapshots...**.

```bash
llm-cli knowledge snapshots
llm-cli knowledge snapshots prune
llm-cli knowledge snapshots export pre_ingest_20261001_101500 --to /media/usb/backups
```

### knowledge index-docs

```
llm-cli knowledge index-docs [--with-code]
```

Adds the framework's own documentation (README, CONTRIBUTING and the `docs` folder, in both languages) to
the knowledge base, so Ditto can answer questions about the framework itself, and AI clients find it with
`search_knowledge` (kind `docs`). `--with-code` also adds its code and configuration (many more files, takes
minutes): the shell scripts in the top folder of the installation (`install.sh`, `entrypoint.sh`; not `install.bat`),
the `.py`, `.sh`, `.yml`, `.yaml`, `.json` and `.md` files and Dockerfiles in `orchestrator`, `scripts` and
`Docker Setup`, the targets the framework ships (`targets/_template` and the official targets) and the files in the
top folder of `configs`. Files above 512 KB, links, caches and generated folders are left out, and so are names that
start with a dot. Only what the framework ships is read: never your settings (`config.yml`), targets you or an AI
created, or installed packs. It
never happens by itself: only this command, **Tools > Index the Framework's Documentation...** in the GUI (a question
with "No" as the default and a box for the code) or the MCP tool `index_framework_docs` (asked every time) start it. A
snapshot is taken first, so it can be undone with a restore; a file indexed before is replaced. When the disk has no
room for that snapshot, nothing is indexed and the command says how much space is missing (no "continue anyway"); when
little room is left, it says so and goes on. The first snapshot is checked against the size of the knowledge base
itself, and a snapshot that cannot be written stops the index too. A file it read but did not index (an empty file, an
error) is named with the reason. The knowledge base must be switched on. A knowledge pack you export never carries
these texts: every installation indexes them itself.

In the GUI: **Tools > Index the Framework's Documentation...** (the question's box is `--with-code`).

```bash
llm-cli knowledge index-docs
llm-cli knowledge index-docs --with-code
```

### knowledge sources

```
llm-cli knowledge sources [--kind web|pack|docs|private|other|any] [--topic NAME]
```

Lists what the knowledge base holds: every source with its kind, the licence it names (an SPDX-like id
such as `CC-BY-4.0`, `other` for one the framework does not recognise, `-` for none), its copyright notice, and what a
knowledge pack would carry of it and why: **full text** (its licence allows passing the text on), **link and short
facts** (a copyright notice and no such licence, code without a licence, an unknown licence) or **not exported** (a
page of an installed knowledge pack, the framework's own documents). Addresses, titles and notices are site text and
are shown as plain text. The knowledge base must be switched on. The third column, **Topic or target**, names the topic
or target the excerpts of a knowledge pack or a target pack belong to, and the topic of your own crawl (`-` for other
pages of your own, which get one when you export them); `--topic NAME` lists only the sources of that topic or target (ignoring case).

In the GUI: **Tools > Knowledge Sources...** (the same columns in the same order; the **Kind** filter is `--kind`, the field **Topic or
target** is `--topic`).

```bash
llm-cli knowledge sources
llm-cli knowledge sources --kind web
llm-cli knowledge sources --topic Rockchip
```

### knowledge add-private and knowledge remove-private

```
llm-cli knowledge add-private FILE [--source ADDRESS]
llm-cli knowledge remove-private SOURCE [--yes]
```

A page that cannot be crawled (robots.txt or another opt-out of the site, a login, a paywall, an error) is never fetched
or worked around; you get its address as a link. Open it in your browser, save it as a **PDF** or as **HTML**, and give
the file here: `add-private` reads it the way the crawler reads a page (the text of a PDF, the visible text of an HTML
page) and stores it as a **private page**. `--source` is the page's own address (`https://...`, where the file came from);
without it the file's name is the label, never the folder it lies in. The same file or address again replaces the earlier
version. The file itself is not copied and not changed. Only a PDF (up to 64 MiB, with text; a scan has none) or an HTML
page (up to 8 MiB) is accepted, and a link to a file is not followed.

A private page is marked **private** wherever it is listed (`knowledge sources --kind private`, the kind of
`list_knowledge_sources`, the label starts with `private:`), stays on this computer and is **never shared**: not in a
knowledge pack, not in an export, not in the community's or the global knowledge wiki, not learned by Ditto's archive,
not uploaded anywhere. A snapshot is your own backup and keeps it; its export warns that the file holds private pages and
is not to be passed on. Your own AI model, local or cloud, may read its excerpts like those of any source: that is
reading on your computer; the publisher's no is respected by nothing being fetched and nothing being passed on.

`remove-private` removes one private page by its label (with or without `private:`), asks first (No by default; `--yes`
skips the question) and does not touch the file you saved.

In the GUI: **Tools > Knowledge Sources...**: the button **Add saved page...** (or drag the file onto the window; the
field **Page address** is `--source`) and **Remove private page...**; the **Kind** filter has **Private pages**.

```bash
llm-cli knowledge add-private ~/Downloads/npu-guide.pdf --source https://docs.example.com/npu-guide
llm-cli knowledge sources --kind private
llm-cli knowledge remove-private https://docs.example.com/npu-guide
```

### knowledge corrections

```
llm-cli knowledge corrections [list] [--json]
llm-cli knowledge corrections undo ID [--yes]
```

You change what the knowledge base and Ditto's archive hold only by talking with Ditto: it proposes a correction
(the optional tool `propose_knowledge_correction`) and you accept or decline it in the framework's own window. `list`
(also the group without a subcommand) shows every correction you accepted, newest first: its ID, its state, where (a
source and its excerpt, or an archive key), the wrong words, the corrected words and the ground. The state is
**applied**, **undone**, or **outdated**: the excerpt no longer carries the correction, because its source's text
changed with a new crawl or pack version or the source was removed. `--json` prints the same for scripts.

`undo` gives a corrected excerpt its source's own words back, or puts an archive entry back as it was (a copy the
correction kept of your confirmed text goes again). It asks first ("No" by default; `--yes` skips the question) and is
recorded in the audit log before anything changes; without the audit log nothing is undone. Only an applied correction
can be undone.

In the GUI: **Tools > Knowledge Sources...**, the section **Corrections**, with **Undo Correction...**.

```bash
llm-cli knowledge corrections
llm-cli knowledge corrections undo kc_0123456789ab
```

### knowledge loose and knowledge sort

```
llm-cli knowledge loose
llm-cli knowledge sort NAME --topic NAME | --target NAME
```

Knowledge always belongs to a topic or a target. An installed knowledge pack lives in the folder of its
topic or target, `community/knowledge/<topic or target>/<pack>/`, and a loose knowledge file is never imported: a
`.json` file directly in `community/knowledge/` or in a topic folder, or a `knowledge.json` in a folder without the
pack's `.lcf-provenance.json`. `knowledge loose` lists them (Mojo names them too). `knowledge sort` sorts one of them
(`NAME` as `knowledge loose` prints it) into a topic (a topic folder in use, or a new name) or into a target of this
computer: the file is checked like an installed knowledge pack in the quarantine (a list of pages, each with its
source; the licence texts and the `NOTICE` its full-text pages need are written next to it), the summary is shown,
and only after your **y** at a terminal ("No" is the default) is it moved into the folder (trust `local`) and
imported into the knowledge base, after a snapshot of it. Without a terminal nothing is sorted. The pack is named
after the file (a `knowledge.json` after its folder), with a number added when an installed pack or something in the
chosen folder has that name already; the summary names the folder before you answer. A file in the old "swarm"
format, or one that fails the check, stays where it is with the reason.

In the GUI: **Sort loose knowledge...** in the Community Hub (the list of loose files, **Belongs to:** a topic or a
target, then the summary with "No" as the default).

```bash
llm-cli knowledge loose
llm-cli knowledge sort notes.json --topic llama.cpp
llm-cli knowledge sort board/knowledge.json --target Rockchip
```

### knowledge move

```
llm-cli knowledge move
```

Moves your knowledge base, Ditto's archive and their records into the store service `llmcf-store`
([decision](DESIGN.md#decision-round-156)). It is offered where the service is set up and answers, your data did not
move yet, and no Qdrant server is set (`qdrant_url`, which stays in your own process); otherwise it says why not. It
says what moves and how large your copy is, then asks: the move itself, and the download of the service's embedding
model when it is not on this computer yet ("No" is the default for both). While it runs it shows each phase (handing
over, the service's check by a sample, writing, indexing the framework's own documents, the service's first snapshot);
your own knowledge base is held for the whole move, so another framework program of yours waits and nothing is written
into the old copy meanwhile. After the move every part of the framework uses the service, and the old copy never opens
again (a program that still had it open says to start it again). A knowledge base kept in the Markdown vault takes
Obsidian's settings of your own vault (`.obsidian/`) along into the vault in the service, where that folder is the one
you write; the command says how many files it took.

Then it asks for each snapshot in your own folder: **k**eep it there (the default), **r**ecompute it in the service,
or take it over **a**s it is. One you keep can move later (`knowledge snapshots move-old`) or be deleted
(`knowledge snapshots delete-old`). Last it offers the deletion plan of the old copy ("No" is the default; later with
`knowledge storage delete-old`). Without a terminal nothing is asked and nothing moves. Exit code 1 when the move
failed; it then says why, and nothing changed in the service.

In the GUI: **Tools > Knowledge Snapshots... > Move into llmcf-store...**: the same, with a tick box for the model's
download, a choice per old snapshot, the progress, and **Delete the old copy...** after the move.

**At start, by itself:** while the move is offered, the first `llm-cli` command at a terminal (standard input and
output both terminals) asks these questions before it runs, and the GUI opens this window when it starts. Your no
(no to the move or to the model's download, or the window closed without starting the move) is kept in your state
folder (`knowledge_move_offer.json`), so it is not asked at start again; this command and the window still offer it.
A move that failed, or Ctrl+C at a question, is no answer: it is asked again at the next start. `mcp`, `acp`, Ditto,
scripts and output piped into another program never begin it. When the vault's move is due too
([`secrets move`](#secrets-move)), the command asks for this one first and then for the vault's; the GUI shows both in
one window, each with its tick box, and runs this one first. A no is kept for each apart.

```bash
llm-cli knowledge move
```

### knowledge storage

```
llm-cli knowledge storage [show]
llm-cli knowledge storage switch qdrant-edge|vault
llm-cli knowledge storage choose [qdrant-edge|vault]
llm-cli knowledge storage delete-unused
llm-cli knowledge storage convert
llm-cli knowledge storage delete-old
```

The knowledge base is stored in Qdrant Edge (`~/.llm-framework/qdrant_edge`). A knowledge base of an earlier
version (`~/.llm-framework/qdrant`) is converted on its first use; vectors and texts are copied and checked, nothing is
embedded again. `show` (the default) reads the record of that conversion and opens nothing: when it was converted, how
many excerpts, and the old folder with its full path and size; or, when the conversion failed, why and when it is tried
again (the old store keeps working meanwhile). The first line names the storage really in use: with a Qdrant server
set (`qdrant_url`) that is the server, and the local storage is not used. `convert` converts now, before any attempt or
after a failure that is not tried again by itself; it needs the knowledge base switched on, and it refuses while a
Qdrant server is set (the knowledge base would open the server and convert nothing). `delete-old` lists the old folder
after its conversion and deletes it only after your answer at a terminal (trash by default, or for good; "No" is the
default).
Without a terminal nothing is deleted. Before the conversion, or while it failed, the old folder is the knowledge base
itself and is not offered.

`switch STORE` changes where the knowledge base and Ditto's archive are kept: `qdrant-edge` (the standard) or `vault`,
a Markdown vault (`~/.llm-framework/vault`) searched by words only, without a model. It shows the plan first (the
excerpts and archive entries taken over, whether the target still holds older points, to Qdrant Edge the embedding
model and whether it is fetched, to the vault the search by words and the private pages) and changes the store only
after your yes at a terminal ("No" is the default); without a terminal nothing is changed. Every point is taken over
and checked (counts, ids and fields, a sample found again by its own text); only then the setting `knowledge_store`
changes and is saved, and a failure leaves the store in use as it was (exit code 1). It refuses the store in use and a
Qdrant server (`qdrant_url`). `show` then names the vault and the last change of store, and lists the vault's files the framework cannot read (left out of searches, never written over; Mojo Oracle warns about them too). `delete-unused` lists the store
left behind by a change and deletes it only after your answer at a terminal (trash or for good; "No" is the default).
With the vault `convert` refuses: the old storage is converted to Qdrant Edge only.

`choose [STORE]` is the first choice of store, the one the installers ask (`install.sh` and `install.bat` run it as
you, never as root or as the administrator account). Once you have chosen or changed the store, it only says which one
is in use and how to change it (`switch`). Otherwise it explains both stores and asks (Enter: the store in use,
Qdrant Edge on a new installation); `STORE` answers without a question. Without data in either store the setting
`knowledge_store` is simply set; with data the choice is a `switch` with its plan, its question and its check. Without a
terminal and without `STORE` nothing is chosen, and the installer asks again next time. The choice is kept in
`~/.llm-framework/knowledge_store_choice.json`.

In the GUI: **Tools > Knowledge Snapshots...**: the storage line in every state (`show`: Qdrant Edge, the old storage
with its reason, a Qdrant server, or Qdrant Edge that cannot be loaded); **Convert now** (not tried yet) or **Try the
conversion again** (after a failure) for `convert`, offered on the same condition (not while a Qdrant server is set);
**Delete the old storage...** for `delete-old`; **Change store...** for `switch` and `choose` (the plan, then your yes, in the
background); **Delete the store not in use...** for `delete-unused`, shown only after a change of store.

Once your knowledge base moved into the store service `llmcf-store`, `show` names the service and when the data moved,
`switch` and `choose` change the store there, and `convert` and `delete-unused` only say that they are not offered
after the move; the GUI hides those buttons ([decision](DESIGN.md#decision-round-155)). `delete-old` then lists the
old copy in your own folder (the Qdrant Edge storage, the vault, the storage of earlier versions and the records that
moved with them, each with its full path and size) and deletes it only after your answer at a terminal (trash by
default, or for good; "No" is the default); while another framework program still holds it, nothing is deleted. The
snapshots you kept are not part of it (`knowledge snapshots delete-old`). In the GUI: **Delete the old copy...**
([decision](DESIGN.md#decision-round-156)).

```bash
llm-cli knowledge storage
llm-cli knowledge storage switch vault
llm-cli knowledge storage choose vault
llm-cli knowledge storage delete-old
```

### knowledge clear

```
llm-cli knowledge clear
```

Empties the knowledge base after you confirm the list at a terminal: every collection of it (the active one with its
number of chunks, those of earlier embedding models, each with where it is stored) goes. The active collection is saved
as the snapshot `pre_clear_<time>` first, so `knowledge snapshots` brings it back; without room for that snapshot
nothing is emptied. The emptying is written to the audit log first. Ditto's archive is no collection of the knowledge
base and stays. No AI tool does this. In the GUI: **Tools > Knowledge Snapshots... > Empty Knowledge Base...** (the
deletion dialog, "No" by default).

---

## targets

### targets list

```
llm-cli targets list [-f table|json|yaml]
```

Lists the targets in the configured targets folder. The table shows each target's id, name (for example
"Rockchip Family"), architecture, and the boards and formats its `capabilities:` block declares; a target without
one is marked "no capabilities declared". **The value for `--target` is the id** (for example `Rockchip`); the
target's folder name works as well. `json` and `yaml` give the same data with the quantizations per format.
The column **Build test** is the state of a generated module (made by the wizard, `module create`, an AI, or an
installed pack): *untested* (not built yet, or changed since its last build), *tested* (a build of these files passed
its target stage: the build's id, the date and the framework version) or *needs rework* (its newest build failed in the
module's own part; repair it with [`module repair`](#module-repair)); a shipped target shows "- (shipped)". In `json`
and `yaml` it is the field `build_test`.

| Option | Meaning |
|---|---|
| `-f, --format [table\|json\|yaml]` | Output format (default `table`). |

In the GUI: **Build > Targets...** (the same list, with each target's support level), or **Targets...** next to the
Builder's target list.

### targets boards

```
llm-cli targets boards TARGET_NAME
```

Prints each board of the target with its optimization profile: the recommended quantizations (offered first by the
Builder), the memory profile, the optimization level a build starts from when `--optimization` is not given, the
llama.cpp options and compiler flags the build recipe plans for the board's SoC, the board's CPU and, where the profile
has it, `model sizes:` (which model sizes suit which tasks; guidance, never a limit). Under it come the
board's benchmark rows (model, quantization, values) with their source at the end: `measured by llmcf (board <label>, <date>)`,
`published: <address>` or `unmeasured` (an estimate; never shown as a measurement). The board tests of this
computer's builds come first: the newest passed test per board, model and quantization, measured on the board you
named. A last line names entries in the format before 3.2.0 that were ignored (`N entries in the old format were
ignored: <names>`). After a board come the chips it serves without a profile of their own (`capabilities.variants`),
each as `<chip>: <label>` with a `note:` line: the board it uses, the reason and its source (`rk3582`, `rk3588s` and
`rk3588j` after `rk3588`). `build start --board rk3582` builds `rk3588` and prints a `Note:` line saying so. Exit
code 2 for an unknown target, 1 when its profiles or benchmarks are not valid (`targets validate` names why).

```bash
llm-cli targets boards Rockchip
```

In the GUI: **Build > Targets... > Boards...** (the same text), and the line under the Builder's board list.

### targets validate

```
llm-cli targets validate TARGET_NAME
```

Checks that the target loads (by id or folder name) and that its `capabilities:` block passes the schema that
the GUI, the CLI, the build service and the tools use; every schema error is printed. Its `optimization_profiles:` and
`performance_benchmarks:` are checked too: their schema, their boards and quantizations, no option that downloads, and
every profile against the build recipe's plan for its SoC (a value that differs is named). Exit code 1 if the target is
not found or its capabilities are invalid. A target without capabilities is reported but counts as valid. Entries in
the format before 3.2.0 are not refused; a last line names them: `N entries in the old format were ignored: <names>`
(the GUI's target check says the same).

```bash
llm-cli targets validate Rockchip
```

In the GUI: **Check target** next to the Builder's target list, or **Build > Targets... > Check target** (the same
check; the target.yml is read again). It also runs after the module wizard created a target and after a Community Hub
target install.

---

## build

### build start

```
llm-cli build start -m MODEL -t TARGET [options]
llm-cli build start --recipe ID [options]
```

Converts and quantizes a model for a target in Docker. The request is checked by the build service first, the same
check the Builder tab and AI clients get: an unsupported combination of the target's capabilities, a model that is
neither an existing local folder or file (that looks like a model) nor a Hugging Face ID, or a dataset that is not a
file stops with exit code 2 and the reason, before anything runs. Missing board and quantization are filled with the
target's defaults. A target without a capabilities block is built unchecked.

| Option | Meaning |
|---|---|
| `--recipe ID` | Build with an installed community recipe (`zoo list --kind recipe`) as a target template: its target holds the build code, and every option you leave out takes the recipe's value (the model at the recipe's commit, format, board, quantization, importance matrix, optimization level; the context length is always the recipe's). `--model`, `--format`, `--board`, `--quantization`, `--imatrix/--no-imatrix`, `--dataset/--no-dataset` and `--optimization` change a value; `--target` may only name the recipe's target. A revoked or unreadable recipe stops with exit code 2. |
| `-m, --model TEXT` | **Required** without `--recipe`. Hugging Face ID (e.g. `HuggingFaceTB/SmolLM2-135M-Instruct`), also with its commit as `OWNER/NAME@COMMIT` (a [model archive](#models) taken in), or a local folder or file. |
| `--revision COMMIT` | The 40-character commit of the Hugging Face model. A model archive of that commit taken in is used without any request to Hugging Face; otherwise exactly that commit is fetched. Default: the commit the default branch points to now. |
| `-t, --target TEXT` | **Required** without `--recipe`. Target id as listed by `targets list`, e.g. `Rockchip`, or the target's folder name. Not case-sensitive. An unknown target stops with exit code 2 and the list of known targets. |
| `-f, --format FORMAT` | Output format (default `gguf`): one the target builds, as its `target.yml` capabilities declare it (the formats the Builder tab offers for it). `--help` and the shell completion list what each installed target builds (Rockchip: `gguf`, `rkllm`, `rknn`). A target without capabilities takes any format but `hf`, unchecked. A format the target does not build stops with exit code 2 and names what each installed target builds. Not case-sensitive. |
| `-b, --board TEXT` | Board of the target family, e.g. `rk3588`, `rk3576`, `rk3566`. Default: the target's default board (Rockchip: `rk3588`). Not case-sensitive. |
| `-q, --quantization TEXT` | Quantization, e.g. `Q4_K_M`, `IQ4_XS`, `F16` (GGUF), `w8a8`, `w4a16` (RKLLM), `fp16`, `i8` (RKNN). Default: the format's default for the board. Common spellings such as `INT8` are translated. |
| `-o, --output TEXT` | Folder the finished model (golden artifact) is saved to, relative to the current folder; made when it does not exist. Default: the output folder ([`config output-folder`](#config-output-folder), `~/llmcf/output`). At a terminal without it you are asked, with the output folder as the default; `-` keeps the build in the framework's build folder ([`build save`](#build-save) saves it later). A system folder or the framework's program folder is refused (exit code 2). `--output-dir` is the old name and still works. |
| `--optimization [fast\|balanced\|size\|speed\|aggressive]` | Optimization level, passed to the build scripts as `OPTIMIZATION_LEVEL`. Default: the level of the board's optimization profile (`targets boards`; for example `size` on an RK3566), else `balanced`; with `--recipe` the recipe's level when it names one, else the board profile's. The Rockchip scripts do not use it. |
| `--priority [low\|normal\|high\|urgent\|critical]` | Position in this process's build queue (default `normal`). |
| `--parallel` | Deprecated and hidden from `--help`: it has no effect (one call runs one build) and prints a warning. |
| `-F, --follow` | Print each stage while the build runs, with its percent (the model download: `Fetching model 37 % (1.2 GB of 3.4 GB)`). |
| `--gpu / --no-gpu` | Pass the host's GPU into the container (default off): an NVIDIA GPU when `nvidia-smi` is found, otherwise `/dev/dri` if it exists. Rockchip conversions do not need it. |
| `--imatrix / --no-imatrix` | Importance matrix for GGUF. Left out: on for the types below 5 bits per weight (`Q2_K` to `Q4_K_M`, `Q4_0`, `Q4_1` and every `IQ` type), off for `Q5_*`, `Q6_K`, `Q8_0` and the float types (setting `default_enable_imatrix`, see [config set](#config-set)). Required for `IQ1_S`, `IQ1_M`, `IQ2_XXS`, `IQ2_XS`, `IQ2_S`, `IQ2_M`, `IQ3_XXS`, `IQ3_XS`, `Q2_K_S`: left out, these always get one; `--no-imatrix` is refused for them. |
| `--dataset PATH` | Your own calibration file (must exist): a text file for the GGUF importance matrix or for RKLLM, a list of sample inputs for RKNN `i8`. Without it, the file of the setting `default_calibration_dataset` (GGUF importance matrix and RKLLM), else the shipped calibration text for the importance matrix. |
| `--no-dataset` | No dataset of your own, also when `default_calibration_dataset` names one: the importance matrix uses the shipped calibration text. |
| `--module-flags [allow\|standard]` | Your decision on the module's CMake options that are valid but outside the allowed list (`-G`, `--trace`, ...; [Module Developer Guide, section 3.5](Module_Developer_Guide.md#35-cmake-flags-of-a-module)): allow them, or go on with the standard flags (they are left out). At a terminal without it you are asked, after what each option does and a recommendation for this model and quantization; without a terminal and without it nothing is started (exit 2). A decision remembered for this module version and flag set is used without a question. |
| `--remember-flags` | Remember this decision for this module version and flag set (an AI-started build of the module uses it; a new version or other flags ask again). |
| `--ignore-preflight` | Build even when the [pre-flight check](#build-preflight) says this build cannot succeed. Your decision for this one build, never remembered, and noted in the build's warnings. At a terminal without it you are asked "Build anyway?" (No is the default); without a terminal and without it nothing is started (exit 2). |
| `--preload FILE` | Offline: the archive of [the build's preload](#build-preload), checked and taken in before the build. Without it, an offline build whose image is not here and whose sources are missing writes the preload scripts and asks for the archive's path at a terminal; without a terminal it stops with the steps (exit 2). |
| `--imatrix-file PATH\|hf:OWNER/NAME/FILE` | A given importance matrix (GGUF), used instead of computing one: a file in the GGUF or `.dat` format of llama-imatrix (at most 2 GiB), or a Hugging Face file written `hf:owner/name/path/in/the/repository`, downloaded by the framework's verified fetcher at the commit it resolves, its sha256 checked (online only). It is checked before the build and copied into the build's folder; the convert stage compares its tensor names with the model's and stops with the reason when it covers less than half of the model's weight matrices (a matrix of another model). It turns the importance matrix on. |
| `--tensor-type PATTERN=TYPE` | A per-tensor type for llama-quantize (repeatable, or comma-separated): a regular expression on the tensor's name (the first match wins) and a ggml type, e.g. `ffn_down=q6_k`; `output=TYPE` and `token_embd=TYPE` are the quantizer's own `--output-tensor-type` and `--token-embedding-type`. Only for a type llama-quantize makes (not F16, BF16, F32 or Q8_0); at most 32 entries. The memory estimate counts them; `build_info.json`, the identical-build check and a recipe made from the build (format 3) carry them. Measure such a recipe first with [`build tune start --candidate`](#build-tune). |
| `--toolkit LINE` | The version line of the format's toolkit, where the target has more than one: for `rkllm` `2.x` (RKLLM-Toolkit 2.0.0, the default) or `1.x` (1.3.1). A `.rkllm` model runs only with a board runtime (`librkllmrt`) of its own line; `deploy package` brings that runtime along, so take 1.x only when your own program needs it. The types follow it: `w4a8` and `w4a16` on the RK3588 only with 2.x. The finished model's file and folder name the line (`rkllm2`). With `--recipe` it changes the recipe's line. |
| `--accept-resource-risk` | Your yes to a build this computer's disk or memory does not hold by the check before the build (it may fail late, or swap). At a terminal without it you are asked "Build anyway?" (No is the default); without a terminal and without it nothing is started (exit 2). |

Behaviour:

- Before anything runs, the finished builds are compared with the request (the Builder tab's check): when one has
  100 % the same options (model and its commit, target, board, format, quantization, calibration, optimization, ...),
  you are asked, with its full path: **u** use it, **a** build it again, **c** cancel (`u` is the default). "Use"
  starts nothing and copies the earlier build, with its golden ZIP, into the folder this build would have gone to
  (`--output`, the answer to the prompt or the output folder; `-` copies nothing and names it): the free disk space
  there is checked first (with every running build's and download's reservation), every copy is checked against its
  original by sha256, and the earlier build stays where it is. When the identical build lies there already, nothing
  is copied; when another build lies under that name, it is replaced only after you accepted the full list of what is
  replaced ("No" is the default; into the trash or for good). For a Hugging Face model the current commit is looked
  up once (never in offline mode) when an earlier build could be identical. Without a terminal nothing is asked: the
  earlier build is named and the build starts as given (nothing is skipped by itself).
- The command stays in the foreground until the build has finished. Ctrl+C cancels the build through the build
  service: its running container (image build, security scan or conversion) is stopped, the CLI waits until the
  build has stopped (at most 120 s), says so and exits with code 130. Nothing is written to the output folder. A
  build that is already moving its files into the output folder can no longer be cancelled; the CLI then says that
  it has ended on its own.
- If the build fails with a known problem and a fix the framework can apply itself, the CLI shows the cause and
  asks "Apply this fix and retry the build?". Without a terminal the proposal is dismissed. Manual steps are only
  shown.
- Results: `<output folder>/<target>/<model>/<quantization>/` with the model file, `build_info.json` and
  `Model_Card.md`, and a ZIP of them next to that folder. They appear there only when the build has completed; a
  cancelled or failed build leaves no files there. An earlier finished build of that name is never replaced: the
  new one goes next to it (`Q4_K_M-2`). A folder you chose outside the output folder stays listed by
  `deploy list-artifacts`.
- Gated Hugging Face models need a token: `llm-cli secrets set hf_token`. Only the token stored in the framework is
  sent, and only where Hugging Face needs it (a gated or private repository; a public one's files and look-ups
  carry no token); a token in `HF_TOKEN` or from `hf auth login` is never used.
- In offline mode nothing is downloaded: a Hugging Face model is used from its copy on this computer (an earlier
  build's, the Hugging Face browser's or the old download cache's). Without one nothing starts and the models
  already here are listed with their labels (`models:...` for the models folder, the repository id for an earlier
  build's copy, the path of an earlier build's input); at a terminal you are asked for one of the labels or a
  local path, without one the command ends with exit code 2 and you start it again with `--model`. The target's
  image is neither pulled nor built offline: the image built earlier with the same settings is used.
- A Hugging Face model is downloaded into `<cache_dir>/models/hf/<owner>--<name>/<commit>/`, one folder per commit,
  file by file; only that folder is mounted into the build containers. A second build of the same commit reuses
  it, and a build of another commit never mixes files with it. Ctrl+C stops the download before its next file.
- A full disk is reported as `insufficient_resources` with the free space of the cache and output disks, and
  the download stops when the cache disk falls below half of the space that must stay free (2 GiB or 2 % of the
  disk). The self-healing proposal for a full disk names the framework's folders on that disk with their sizes
  as a manual step; pruning Docker is proposed only when Docker's data root is the full disk.
- A local model file is mounted into the build containers alone, never the folder it lies in; a model that needs
  files next to it (for example ONNX external data) is given as its folder. Ditto and MCP clients cannot name a path
  at all: they use `<label>:<relative path>` inside the [folders the AI may use](#tools-folders).
- The first build of a target builds its Docker image first and takes much longer.
- Right after the request's checks the [pre-flight check](#build-preflight) runs and prints its verdict: one line
  when it passed, else every finding, what it compared and what it could not compare. A build that cannot succeed
  as asked (this computer's NVIDIA driver too old for the CUDA of the target's GPU image in a GPU build, the
  board's NPU driver below what the format needs) starts nothing unless you override it; warnings (a newer CUDA
  minor version, no NVIDIA GPU, a board runtime older than the toolkit) are printed and kept in the build's
  warnings, and the build starts.
- With a board, the memory estimate follows: how much memory the model needs on the board at the chosen type
  (the weights estimated tensor by tensor from the model's `config.json` with llama.cpp's rules for the type, about a
  tenth for the server's buffers and the KV cache of a 2048-token context) against the board's memory (its probe,
  else the most memory the board comes with), with the verdict fits, tight (above three quarters) or does not fit
  (above the memory: only with swap, if at all). It is an estimate, says so, and never stops the build: you decide.
  The model's `config.json` is read from huggingface.co at the commit the build fetches (offline: the copy on this
  computer); without it the estimate is the rougher one from the parameter count. The build records the estimate in
  `build_info.json` (`memory_estimate`, next to the real file size), and the warning after the build counts the same
  KV cache.
- Then the check of this computer: its disk and memory against what the build needs, one line per file system
  (`Disk: needs about ... on the cache disk (estimate); ... free, ... kept free: enough`) and one for the memory of the
  conversion (`host_fit`: the importance matrix runs the model, an NPU export loads it in PyTorch), with fits, tight or
  does not fit. What lands on disk follows the build: a GGUF input needs no conversion margin, nor does a kept F16
  intermediate of the model. When a part does not fit, you decide (`--accept-resource-risk`, or your yes at the
  terminal); the line names the size of the kept F16 intermediates when the disk is short.
- A quantized GGUF build converts the model to F16 once: the importance-matrix job and the build job share that file,
  and after a finished build of a Hugging Face model at a known commit it is kept in the build cache (setting
  `keep_f16_intermediates`, on by default; only while the disk keeps more than twice its reserve free), so the next
  build of the same model, another type, an Auto-Tuning run or the recommended type, quantizes from it without
  converting again. [`build f16`](#build-f16) lists and deletes them. A local model folder's F16 is never kept.
- A GGUF file as `--model`: its own type is read from its header. The same type, or no `--quantization`, passes it
  through (nothing is quantized; it is checked, packaged and tested); another type quantizes it again, and a file that
  is quantized already gets llama-quantize's `--allow-requantize` with the warning that this loses more than quantizing
  its 16-bit original (and that a type with more bits gains nothing). A Hugging Face repository with only GGUF files is
  built from its downloaded file (the Hugging Face browser, or `download_hf_file` for an AI client).
- At the end of every GGUF build the tokenizer and the chat template are checked against the source: the vocabulary
  against the embeddings, the EOS id against `config.json` and `generation_config.json`, the token ids llama.cpp gives a
  fixed text (English, German, code, digits, emoji and the rendered chat) against the source's own `tokenizer.json`, the
  chat template against the source's and rendered with a fixed conversation, and every special token of the template
  read as one token. The result is printed at the end (`Tokenizer and chat template: passed`, or the warnings with the
  first difference) and recorded in `build_info.json` (`tokenizer_check`); it never fails the build. A GGUF input is
  compared with its own header.
- With `--recipe` the command first prints the recipe (author, model and commit, model licence, context length), the
  optimization level and whether it is the recipe's, yours or the board profile's, what you changed from it, its
  reference results (artifact, sha256, framework version, toolchain image, a device test) and, when the installed
  target's files differ from the ones the recipe was made with, a warning. A `--dataset` file with the sha256 the
  recipe pins is the recipe's own; any other file is yours (the variable `dataset`). A recipe that names a calibration
  file needs `--dataset` or `--no-dataset`. A build that changes nothing on the recipe's own target is compared with
  the reference when it ends: `build_info.json` records the recipe, the changed variables and `reproduced` (true or
  false; null when there was nothing to compare), and a differing result is a warning naming both framework versions
  and toolchain images.

In the GUI: the **Builder** tab: model, target (**Targets...** shows every target), format (exactly the formats the
target declares, the list `--format` takes for it; a target without capabilities offers every format, with the note
that nothing is checked), board, quantization,
**Optimization** (all levels, also `FAST`), **Priority**, calibration and GPU, then **Start Build Pipeline**. The
progress panel follows the build (`--follow`), **Cancel Build** stops it (Ctrl+C), and the finished model is offered
in a save dialog at the output folder (`--output`; **File > Output Folder...** sets the default). The question about an
identical earlier build is the same; **Use the existing build** opens the folder dialog at the output folder and
copies it there, as above.

```bash
# GGUF for the RK3566 CPU (default quantization Q4_0 on this board)
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f gguf -b rk3566 --follow

# RKLLM for the RK3576 NPU (default w4a16)
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f rkllm -b rk3576 -F

# 2-bit GGUF: needs the importance matrix
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f gguf -b rk3588 -q IQ2_XS --imatrix -F

# RKNN int8 from a local ONNX model with a sample list
llm-cli build start -m ./detector.onnx -t Rockchip -f rknn -b rk3588 -q i8 --dataset ./samples.txt -F

# Results into a folder of your choice
llm-cli build start -m ./my-model -t Rockchip -o ./builds -F

# A community recipe as a template: its target and values, another quantization
llm-cli build start --recipe smollm2-135m-instruct-rk3588-gguf-q4_k_m -q Q8_0 -F
```

### build preflight

```
llm-cli build preflight -t TARGET [-f FORMAT] [-b BOARD] [--toolkit LINE] [--probe ID] [--gpu] [-m MODEL [-q QUANT] [--tensor-type PATTERN=TYPE ...]] [--json]
```

The pre-flight check of a build, without starting anything; `build start`, the Builder, the build of a recipe, a
continued build and the AI clients' `start_build` run the same check. It compares two probes, each for what it can
tell:

- For a GPU build (`--gpu`), this computer's NVIDIA driver with the CUDA version of the target's GPU image
  (`Dockerfile.gpu`: its `CUDA_VERSION`, or a `CUDA_VERSION` in the target.yml `docker.build_args`, or an
  `nvidia/cuda` base image). The driver reports which CUDA it supports (`nvidia-smi`, the probe's
  `NVIDIA_DRIVER_CUDA_MAX`). A newer CUDA major version than the driver supports stops the build; a newer minor
  version of the same major, no NVIDIA GPU with a working driver, and a target without a GPU image are warnings.
- For an NPU format, the board's NPU driver and runtime (its stored probe: `--probe`, else the newest probe of a
  board of that SoC) with what the format's toolkit needs (the `sdk:` entry of the format in the target's
  capabilities). Rockchip RKNN: a driver below 0.9.2 stops the build, below 0.9.8 is a warning, a `librknnrt` older
  than RKNN-Toolkit2 2.3.2 is a warning; RKLLM: a driver below 0.9.8 is a warning. The board's own
  `librkllmrt` is not compared, because the deploy brings the one the model needs.

A value a probe does not have (the driver version needs root on the board: run the probe there with sudo; no probe of
the board; this computer not probed) is listed under "Not checked", never guessed. Exit code 0 when it passed or found
warnings only, 1 when the build would stop, 2 for a request the build service refuses (an unknown target, a format
the target does not build, a probe of another board). `--json` prints the verdict, the findings, what was compared
and what was not.

With `--model` (a Hugging Face id or a local path) and a board, the [memory estimate](#build-start) of the model at
`--quantization` (default: the board's default type) against the board's memory is printed as well, and `--json`
carries it as `memory_estimate` (its numbers, its verdict and its text). The check of this computer's disk and memory
follows (as in [`build start`](#build-start)), and `--json` carries it as `resources`; `--tensor-type` makes the
estimate count per-tensor types. Both are warnings only and never change the exit code.

```bash
llm-cli build preflight -t Rockchip -f rknn -b rk3588
llm-cli build preflight -t Rockchip -f gguf --gpu --json
llm-cli build preflight -t ARM64 -b bcm2837 -m HuggingFaceTB/SmolLM2-360M-Instruct -q IQ4_XS
```

Only you can build anyway: `build start --ignore-preflight` or your yes at the terminal. An AI client sees a stop as a
security warning of its start question, which only you answer; no standing approval or delegation covers it.

In the GUI: the **Builder** tab, **Pre-flight check** beside the start button shows the same lines and writes them
into the Builder log; the start button asks before a build the check stops (**Build anyway**, Cancel is the default).
The memory estimate is the line under **Quantization**, updated when the model, the board or the type changes.

### build tune

```
llm-cli build tune start -m MODEL -t TARGET [-b BOARD] [--probe ID] [--type TYPE ...] [--candidate TYPE+PATTERN=TYPE,... ...] [--imatrix auto|both] [--chunks N] [--ctx 256|512|1024] [-y] [-F]
llm-cli build tune list [--json]
llm-cli build tune show [RUN] [--json]
llm-cli build tune build [RUN] [--type LABEL] [-F]
```

Auto-Tuning: which GGUF quantization of a model, and whether with the importance matrix, gives the best quality that
still fits a board, measured instead of guessed.

- **`start`** plans the run and prints it (the candidates with their memory verdict, the reference, the evaluation and
  the disk it needs), asks at a terminal (`--yes` starts without asking) and runs it as one build: the model is
  fetched and converted like for `build start`, then every candidate is quantized as a build makes it and compared
  with the original by the KL divergence and the top-1 agreement on a fixed English and German evaluation text, in the
  build image, without network. **Candidates**: the types the board's profile recommends that its memory estimate says
  fit (or are tight), plus every `--type` you name, whatever its estimate (nothing is refused). Types below 5 bits per
  weight are measured with the importance matrix; `--imatrix both` measures them also without. The reference is the
  F16 model, or a Q8_0 made from it when the F16 does not fit into three quarters of this computer's memory.
  `--candidate` adds a per-tensor recipe, `TYPE+PATTERN=TYPE[,PATTERN=TYPE]` (for example
  `Q4_K_M+ffn_down=q6_k,attn_v=q8_0`): the type quantized with those per-tensor types (see `build start
  --tensor-type`), measured against the same reference on the same text, and listed as `Q4_K_M+<id>` (with
  `-imatrix` when the type reads the importance matrix). A run whose model has a kept F16 intermediate quantizes from
  it without converting again, and a run keeps the F16 it converted, as a build does.
  `--chunks` (4 to 48, default 16) and `--ctx` (default 512) set how much text is measured. Ctrl+C cancels it; it is
  continued like an interrupted build and measures only what is missing. Exit code 2 for a request that cannot be
  planned (for example a format other than gguf, or a `--type` the target does not build).
- **`list`** shows the finished runs, newest first, with their recommendation; **`show`** a run's report (default the
  latest): per type the size, the memory verdict, the KL divergence with its uncertainty (up to 0.05 good, up to 0.10
  usable), the top-1 agreement and the tokens per second measured on the board, and the recommendation with its
  reason. A speed is shown only when a board test measured it (`llm-cli device runtime verify --bench-model` after a
  build of that type); a type measured below 8 tokens per second is not recommended.
- **`build`** starts the normal build of the recommended type (or `--type`, any measured candidate, as the report
  names it, for example `Q4_K_M-imatrix`) with the run's model, target and board; its `build_info.json` names the
  tuning run, and `llm-cli zoo export recipe` makes a recipe of it. A per-tensor candidate is built with its per-tensor
  types, and the build records them as measured (`tensor_types_measured: true`).

```bash
llm-cli build tune start -m HuggingFaceTB/SmolLM2-360M-Instruct -t ARM64 -b bcm2712
llm-cli build tune start -m HuggingFaceTB/SmolLM2-135M-Instruct -t ARM64 -b bcm2837 --type Q8_0 --imatrix both -y
llm-cli build tune show
llm-cli build tune build --type Q5_K_M
llm-cli build tune start -m HuggingFaceTB/SmolLM2-135M-Instruct -t ARM64 -b bcm2712 --candidate Q4_K_M+ffn_down=q6_k
```

In the GUI: the **Auto-Tuning** tab (**Plan**, **Start Tuning**, the finished runs with their report and **Build the
Recommended**). An AI client uses the optional tools `start_tuning` and `get_tuning_report`; you answer every tuning run
it starts, no standing approval covers one.

### build save

```
llm-cli build save ARTIFACT [--to FOLDER]
```

Saves a finished build that waits in the framework's build folder (a GUI build you did not save, or
`build start -o -`), the same as **Save...** in the GUI's Deployment tab. `ARTIFACT` is its folder as
`deploy list-artifacts` shows it (`Rockchip/SmolLM2-135M-Instruct/Q4_0`), its full path, or its id (`a_...`).
Without `--to` it goes to the output folder; at a terminal you are asked, with the output folder as the default.

On the same disk the build is moved (renamed, nothing copied). Onto another disk every file is copied, each copy is
checked against its original by sha256 (a model file also against the hash in its manifest), and only then is the
copy in the build folder removed. A link in the build is never followed and not copied; when anything was left out,
the output names it and the copy in the build folder stays. The free space is checked before copying. A name that
is taken is never overwritten (`-2`). If a check fails, nothing is moved (exit code 1). A system folder, the
framework's program folder, its build folder and its per-user folder are refused.

```bash
llm-cli build save Rockchip/SmolLM2-135M-Instruct/Q4_0 --to /mnt/models
```

What a rejected request looks like:

```
$ llm-cli -q build start -m HuggingFaceTB/SmolLM2-135M-Instruct -t Rockchip -f rkllm -b rk3566
Format 'rkllm' does not run on rk3566 (supported: rk3588, rk3576).
$ echo $?
2
```

In the GUI: Deployment tab > **Save...**.

### build logs

```
llm-cli build logs list
llm-cli build logs show REQUEST_ID [--lines N | --all]
llm-cli build logs delete BUILD_ID... | --older-than DAYS | --all-ended
```

The full log of every build stays in your per-user folder (`build_logs/`) until you delete it. Secrets are redacted
before a line is written. A log keeps at most 16 MiB: its first 4 and its last 12, with a line between them that says
how many lines were left out. Logs of builds from before this version do not exist: they were never written to the disk.

| Command | What it does |
|---------|--------------|
| `list` | Every log of an ended build: its build, request, model, quantization, when it was last written and its size. |
| `show REQUEST_ID` | The last 200 lines (`--lines N`, `--all` for every line) of a request, each attempt under its build id, or of one build id; also of a build that still runs in another program. Colour codes and control characters are left out. |
| `delete` | Shows the picked logs with their full paths and sizes and deletes them after your yes at the terminal, into the trash or for good. The log of a running build is never offered; the build's record and files stay. |

In the GUI: Build > **Build History...** > **Logs...**.

### build interrupted

```
llm-cli build interrupted list
llm-cli build interrupted continue BUILD_ID
llm-cli build interrupted delete BUILD_ID
```

A build that stopped before its end (it failed, you cancelled it, a time limit stopped it, or the framework's process
ended) keeps its folder when stages had finished there: started again on the same work folder, the stage runner does
not run a finished stage again. A build with nothing to use again is deleted at once. Right after such a build ended,
`build start` asks at a terminal: continue, delete, or later.

| Command | What it does |
|---------|--------------|
| `list` | Every kept build: its target, its finished stages, its size, its folder, and whether an AI asked about it. |
| `continue BUILD_ID` | Runs the [pre-flight check](#build-preflight) again (a driver can have changed; `--ignore-preflight` or your yes at the terminal continues anyway), then starts the same build again on its kept work folder, as a new build request, and follows it like `build start --follow`: a status line with its stage and percent whenever it changes, Ctrl+C cancels it (its container is stopped, exit code 130), and at the end how it ended, with that end's exit code (0 done, 1 failed, 2 cancelled). Its request shows in `build status` and in `get_build_status` like any started build. |
| `delete BUILD_ID` | Shows the one item (full path, size, what it is) and deletes it after your yes at the terminal. When a stage module left files only the stage account could change, a short clean-up container runs first as that account (no network, no capability). The result says what stayed, with its paths. |

Only you decide. An AI caller (MCP, Ditto) reads the kept build in `get_build_status` with its label and its finished
stages, and its question waits in `list` for you. In the GUI: Build > **Build History...** > **Continue or delete...**.

### build deps

```
llm-cli build deps list
llm-cli build deps fetch NAME
llm-cli build deps delete
```

The dependency cache of module CMake options ([Module Developer Guide, section
3.5](Module_Developer_Guide.md#35-cmake-flags-of-a-module)): what `-DLLAMA_BUILD_BORINGSSL=ON`,
`-DLLAMA_BUILD_LIBRESSL=ON` or `-DGGML_CPU_KLEIDIAI=ON` would download while llama.cpp is built is fetched before the
build instead, pinned as the pinned llama.cpp declares it, checked against the sha256 recorded on its first fetch,
and mounted read-only into the build. A build fetches what its module needs by itself; these commands are for looking
and for fetching while you are online.

| Command | What it does |
|---------|--------------|
| `list` | Every dependency the framework can fetch (BORINGSSL, LIBRESSL, KLEIDIAI): the option that needs it, its source, its pin, whether it is in the cache (with its size) and its recorded sha256. |
| `fetch NAME` | Fetches one now (the name is not case-sensitive), pinned and checked. In offline mode nothing is downloaded (exit code 1, with what to do); an unknown name is exit code 2. |
| `delete` | Lists the cache's entries and deletes the ones you pick, after you confirm the full list at a terminal (the trash or for good). The recorded sha256 stays: fetching the same pin again must give the same content back. |

`build start` names each dependency its module needs (`Build dependency: ...`) before it starts; in offline mode one
that is not in the cache stops it there (exit code 2).

In the GUI: Build > **Build Dependencies...** (Fetch, Delete...).

### build f16

```
llm-cli build f16 list
llm-cli build f16 delete
```

The kept F16 intermediates: the F16 GGUF a quantized GGUF build converted from a Hugging Face model, kept in the
build cache (`<cache_dir>/f16/<key>/`) per model, commit and llama.cpp pin, so the next build of the same model
quantizes from it without converting again (see [`build start`](#build-start)). A build keeps one only while the setting
`keep_f16_intermediates` is on (the default) and the disk keeps more than twice its reserve free with it.

| Command | What it does |
|---------|--------------|
| `list` | Every kept file: model, commit, llama.cpp pin, size, when it was kept and when a build last used it. |
| `delete` | Lists them and deletes the ones you pick, after you confirm the full list at a terminal (the trash or for good). |

An AI client reads their count and size in `get_status` and never deletes them. In the GUI: Build > **F16
Intermediates...** (Delete...).

### build status

```
llm-cli build status [REQUEST_ID] [-a|--all] [--wait SECONDS]
```

Shows builds from the shared build state: every program that builds (CLI, GUI, MCP server) writes a summary of each
build request into the per-user folder (`build_requests/`) and one record per build into the cache folder
(`<cache_dir>/build_records/`) with its request, model, target, format, quantization, status, stage and progress,
so builds that another process started are listed too, including requests still waiting in its queue (column
`Where`: the program that runs it). Without an ID: a table of the 20 newest
builds; with a request ID (`req_...`) or a build ID: the details of each attempt, including the error of a failed
build (credentials redacted) and, for a finished build, its statistics (how long the conversion and the quantization
ran, the size before and after, from its `build_info.json`). A build whose process has ended before the build finished is shown as `interrupted`.
Exit code 1 if the ID is not found. The command needs neither the credential vault nor Docker. On Linux and macOS
the records folder and its records are readable only by the user who built (modes 0700 and 0600), so in a shared
installation each user sees their own builds.

| Option | Meaning |
|---|---|
| `-a, --all` | Show every kept build instead of the 20 newest (the 200 newest finished or interrupted builds are kept). |
| `--wait SECONDS` | With `REQUEST_ID`: wait at most SECONDS until the build has ended (also one the GUI or an MCP client started), then show it and say how it ended. |

How a build ended is its end reason (field `End`): `done` (its end record says done; the only success), `failed`,
`cancelled`, `soft_cap` (an AI-started build ran past its soft cap) or `idle` (a step printed nothing for the idle
timeout). A build ends because its stage runner wrote its end record, never because a clock ran out after that.
`build status REQUEST_ID --wait SECONDS` and `build start --follow` end on it and say it in plain words ("Build
ready", "Error while building: ...", "Build stopped: ..."), with these exit codes:

| Exit code | End reason |
|---|---|
| 0 | done |
| 1 | failed, soft_cap, idle |
| 2 | cancelled (Ctrl+C in `build start` stays 130) |
| 3 | `--wait` only: still running when the wait ended |

A request that waits for a self-healing decision shows its failed first attempt; decide in the program that runs it.
With a request ID, the fix proposals AI clients made for it (`propose_healing_fix`) follow, each marked as
AI-generated with who proposed it (the caller and the client's own, self-reported name) and its manual step, which
the framework never runs. Without an ID, a line says for how many failed builds there are such proposals.

In the GUI: **Build > Build History...**: every build (all of them, as `--all`); **Show details** (or a double click)
shows one build as with `REQUEST_ID`, with its errors, every attempt and its output folder, and the AI clients' fix
proposals.

### build image

The build container image is the Docker image with a target's toolchain that its build stages run in (not the target
artifact, package or bundle that goes to the board). Offline mode builds it only when every source its Dockerfile
needs is on this computer or in your own network; these commands show that, set the sources and move a finished image
to another offline computer.

```
llm-cli build image plan TARGET [--gpu] [--json]
llm-cli build image sources [--apt-mirror URL] [--apt-proxy URL] [--pip-index URL]
llm-cli build image layer [--toolbox build|build-rust|fetch]
llm-cli build image export TARGET --to FILE [--image TAG_OR_ID]
llm-cli build image import FILE [--sha256 HEX] [--target TARGET] [--yes]
```

- `plan` lists the build container images of TARGET on this computer and every source an offline build of a new one
  needs: the base images (on this computer, from a registry in your network, or through a registry mirror of the
  Docker daemon there; every mirror the daemon has is judged), llama.cpp (the repository override in your network or
  the verified local copy of the pinned commit, as `ditto runtime import-source` stores it), apt and pip packages
  (only through the sources below) and every other address the Dockerfile fetches from. Each line says local or not,
  how it is or can be provided and, for you, the host and why. Nothing is pulled, fetched or built. `--json` gives the
  labels only, as an AI reads them (no address, no path).
- `sources` shows or sets the apt mirror (it serves the distribution's paths, such as `/debian`), the apt cache proxy
  (such as apt-cacher-ng) and the pip index in your network, and judges each by the locality rule (your opt-outs of
  `config local-network` count). An address is http or https without a user name, password, token or query; `""`
  clears one. Only you set them: an AI and MCP `update_settings` are refused.
- `layer` shows the framework's runtime layer that every build container runs (its stage runner, the stage
  account's helper and a static busybox and setpriv): whether it matches the shipped copy, how its tools were made
  and which setpriv they hold (`util-linux` or `llmcf-setpriv`), and whether this computer protects a build's end
  folder (Docker Desktop on Windows and macOS does not: such a build is marked "end folder unprotected").
  `--toolbox` chooses how the tools are made once: `build` (the default: both from pinned sources in the framework's
  builder image, with util-linux setpriv), `build-rust` (busybox the same way, and the framework's own Rust uid
  switch llmcf-setpriv built from this repository in a pinned Rust builder image) or `fetch` (pinned prebuilt files
  from the table in the repository: busybox from Debian, setpriv only as llmcf-setpriv from a release of this
  project; while no release is pinned, `fetch` refuses and names `build` and `build-rust`). A toolbox made before
  stays until it is made again. Only you set it: an AI and MCP `update_settings` are refused. The same is in
  **Build > Build Container Images...**.
- `export` writes the newest image of TARGET (or `--image`) with `docker save` into a new FILE and its sha256 into
  `FILE.sha256` next to it; nothing is replaced, and the destination disk must keep its reserve free.
- `import` checks FILE against `--sha256` or `FILE.sha256`, then reads the image's labels: its target and the inputs
  a build of that target here computes must match (an image built for another CPU, another llama.cpp pin or other
  settings is refused, with nothing loaded), then loads it (`docker load`, also under Podman). Exit code 1 on a
  refusal. It asks before loading unless `--yes`.

A build in offline mode uses an image built earlier with the same settings first; without one it builds one from the
sources above, or stops before anything slow and names each source that is not local. Known limit: a pinned IPv6
address of a mirror reaches BuildKit as `NAME=[ADDRESS]`, which needs a recent docker buildx.

In the GUI: **Build > Build Container Images...** (target, the images, **Check offline sources**, the sources in your
network with **Save sources**, **Export to file...** and **Import from file...** with the sha256 field).

### build preload

The build's preload for a computer without any network: when an offline build lacks sources (the build container
image of the target is not here and `build image plan` names sources that are not local), llmcf writes preload
scripts for exactly those, you run one on a computer with a network, and the archive it writes is taken in as local
sources.

```
llm-cli build preload write TARGET [--gpu]
llm-cli build preload take FILE --target TARGET [--sha256 HEX]
llm-cli build start ... --preload FILE
```

- `write` writes `preload.sh` and `preload.ps1` into `llmcf-preload-scripts/build-TARGET/` of your state folder
  (`~/.llm-framework`) and says what they fetch: the base images the plan names (read through the registry's HTTP
  API, every blob checked against its digest, written as a `docker save` archive; no container engine is needed on
  the computer with a network), llama.cpp at the pinned commit (a git bundle; git is needed there), the build image's
  Python packages as the target declares them in `target.yml` `build_preload` (wheels for the image's Python and this
  computer's platform, with their dependencies), the Dockerfile's pinned downloads (size and sha256 checked) and the
  files the target's template takes from source images, and the build image's distribution packages: the
  `apt-get install` packages of every stage of the target's Dockerfile (for this computer's architecture) with their
  dependencies, resolved against what the stage's base image already has (its dpkg status, read from the image on
  this computer or from the one the preload fetches, never run), fetched from the distribution's archive and checked
  against its signed package lists with the archive keys llmcf pins, in the board preload's `packages/` folder. What a
  preload cannot carry is named with its own way: apt packages of a Dockerfile whose installs cannot be read for
  certain or that takes no `ARG APT_PRELOAD` (an apt mirror or cache in your network, `build image sources`), other
  package managers, a base image pinned by digest, a download without a pinned sha256. The scripts need only Python 3 with pip (and git for
  llama.cpp); they write `llmcf-preload-build-TARGET-ARCH-RECIPE.tar.gz` and print its sha256. Make it on a computer
  of the same architecture as this one: pip chooses the packages' dependencies by the markers of the computer that
  downloads.
- `take` checks the archive before anything is changed: only files and folders under `llmcf-preload/`, no links,
  every file in `SHA256SUMS` with its sha256 (as the installer's preload), then the kind `build`, the target, this
  computer's platform, a recipe written here (an archive of another computer's or another build's recipe is refused),
  each image archive naming exactly its base image, llama.cpp by its commit and each download and taken file by its
  pinned sha256, and the distribution packages as a board preload is checked (the archive keys only with a pinned
  fingerprint, each `Release` signed by one of them, of the base's release and architecture, each list against its
  `Release`, each `.deb` against its list, no other file; again with `gpgv` when this computer has it); `--sha256`
  compares the archive's own sha256 too. Then the base images are loaded into the container engine, llama.cpp goes
  into the source store, and the wheels, downloads, taken files and distribution packages are kept in
  `build-preload/` of your state folder for every later offline build of the target; the build installs the packages
  from a file repository in its build context, signed by the pinned keys, with no other package source and no
  network. Exit code 1 on a refusal.
- The runtime layer's tools: when this computer has neither the runtime layer's static busybox and setpriv nor
  their sources, `write` adds those sources (even when the build container image is already here): the builder's
  base image by the digest llmcf pins, the util-linux, busybox and libcap-ng tarballs by their pinned sha256, and the
  builder's distribution packages, checked like the build image's. `take` checks them against the pins of this
  installation (the base image's documents, config and every layer, each tarball, the packages for the release of
  the checked base) and keeps them in `build-preload/runtime-toolbox/` of your state folder; a tampered or missing
  file refuses the whole archive. The next offline build makes both tools from them in the builder image with no
  network (the way `build`, util-linux setpriv), checks and records them as always, and the runtime layer's check
  passes.
- `build start` in offline mode does this by itself: when the image is not here and sources are missing, or the
  runtime layer's tools and their sources are missing, it writes the scripts, says where they are and what they
  fetch, and asks at the terminal for the archive's path (Enter without a path starts nothing); `--preload FILE` gives
  it up front; without a terminal the run stops with the steps (exit code 2).

An archive that holds a file whose licence does not allow passing it on (`redistributable: false` in the template's
`source_images`) is marked `personal=yes`: it is for your own computers; do not share it. In the GUI: the Builder's
**Start Build** in offline mode asks the same in a dialog (**Take in and build**), and **Build > Build Container
Images...** has **Write preload scripts...** and **Take in a preload...**. An AI client names an archive only through
`start_build`'s field `preload`, as a local file reference, and only one made from a recipe written here.

A source image published only as a file (named by the file's sha256 in the template's `source_images`, see below) is
in the recipe by its sha256 and name; the script takes it only from the file you give it: `sh preload.sh
--image-file FILE` (`-ImageFile FILE` in PowerShell; repeat it for several files). Without it the script stops and
names the file it needs.

### build source-image

The images a target's template takes files from (`template_variables.source_images`): an image in a registry pinned by
its digest, which a build with a network reads itself, or an image its vendor publishes only as a file (a `docker
save` archive or an OCI image layout archive, also gzip-compressed), pinned by the file's sha256, which no build can
fetch, so you give it.

```
llm-cli build source-image list --target TARGET
llm-cli build source-image take FILE --target TARGET
```

- `list` shows each source image, how it is named (registry digest, or the file's sha256 and name), its platform and
  how many of its files are in your cache (`build-preload/image-files/` of your state folder).
- `take` checks FILE's sha256 first: it must be one the target names, else nothing in it is read (exit code 1). Then
  the image of the platform is chosen (an OCI layout followed from `index.json`, a `docker save` archive from its
  `manifest.json`; a file without an image for the platform is refused, naming the platforms it has), every document
  and layer is checked against its digest and every layer against the config's `diff_ids` (gzip-compressed and
  uncompressed layers), the layers are read from the top down with whiteouts honoured, and only the named regular
  files are kept, each checked against its sha256. A path with `..`, a link, a device file or a deleted file is
  refused, naming it. Nothing is unpacked, loaded into the container engine or run, and FILE itself is not kept.

An online build whose cache lacks the files of such an image stops before anything slow with this step; offline, the
plan names them as a missing source, and the build's preload can bring them (above). In the GUI: **Build > Build
Container Images...** has **Source images** and **Take from an image file...** (a file dialog). An AI client sees only
the plan's labels and never names the file.

---

## deploy

### deploy list-artifacts

```
llm-cli deploy list-artifacts
```

Lists the finished builds, read from their manifests: in the output folder, in the framework's build folder ("not
saved yet": GUI builds you did not save, and every earlier build, which stay where they are) and in folders you saved
builds to. Each row shows the folder (relative to its folder), where it is, model, format, quantization, board, size
and the full path.

In the GUI: the **Deployment** tab's list **1. Select Golden Artifact** (the same builds, "not saved yet" for one in
the build folder and "tested on" a board after its benchmark there; the tooltip shows the full path); **Refresh**
reads them again.

### deploy package

```
llm-cli deploy package ARTIFACT_NAME --profile PROFILE [--docker|--no-docker] [--runtime|--no-runtime]
```

Creates a ZIP file for the board: the model file, the build's manifest and model card, a generated `deploy.sh` and
`checksums.sha256`. It is written to the output folder as `deploy_<model>_<timestamp>.zip`.

| Argument / option | Meaning |
|---|---|
| `ARTIFACT_NAME` | A build folder as shown by `list-artifacts` (relative to the output folder or the framework's build folder), or any existing path to a build folder or model file. |
| `--profile TEXT` | **Required.** The target, e.g. `Rockchip` (used for device options in Docker mode). |
| `--docker / --no-docker` | Also pack container images (default off). Experimental and not verified in this version; leave it off for a model file. The image (`image_inference_runtime`; a package never carries the knowledge base) must be pinned by its digest (`name@sha256:...`) or built on this computer; an image named only by a tag that was pulled is refused with the reason, and so is the default `llm-framework/inference:local` (a local name) until you have built it here. A failed image export stops the package. A board runs bare metal: `deploy.sh` measures the board's memory before it loads an image, stops below 2 GB with the reason, and notes from 2 to under 4 GB that memory is tight; Docker is never recommended on a board. |
| `--runtime / --no-runtime` | For a `.rkllm` model: also pack the RKLLM runtime of its version, 1.3.1 or 2.0.0 (default on). It is loaded from Rockchip once and then kept on this computer. Leave it out when the board already has a matching one. Other models and Docker packages carry none. [How it works on the board](Features.md#deployment). |

Only model files are deployed without Docker; builds that produced several weight files are refused. A package that
cannot be made prints the reason and exits with 1; the ZIP is written under a temporary name and renamed when it is
complete.

In the GUI: Deployment tab > **Create package only…**: the selected build, the tab's **Profile** and **Use Docker
Containerization?** for `--docker`. Any other build folder or model file (`ARTIFACT` takes any path) joins the list
with **Other build or model file…** > **Build Folder…** or **Model File…**, for this button and for **Deploy to
Target**; with no build selected, the button asks for a model file. No board is contacted, so this is
the way for a board without network. A folder dialog opens at the output folder: OK keeps it, another folder is
checked as for every golden artifact (Cancel makes nothing). The message names the package's full path, or the reason
and the next step; **Cancel** stops the packaging and no partial file stays.

```bash
llm-cli deploy package Rockchip/SmolLM2-135M-Instruct/Q4_0 --profile Rockchip
```

### deploy run

```
llm-cli deploy run PACKAGE_PATH --host HOST --user USER [--port 22] [--password [VALUE] | --password-stdin]
                   [--trust-fingerprint TEXT]
                   [--label TEXT] [--wait SECONDS]
```

Uploads a package over SSH to a private temporary folder on the board, runs `deploy.sh` there and removes the
folder. `deploy.sh` checks the checksums and copies the model to `~/models` (or `$MODEL_DIR`); for GGUF it prints
a matching `llama-server` command if `llama-server` is installed on the board.

| Argument / option | Meaning |
|---|---|
| `PACKAGE_PATH` | The ZIP file from `deploy package`, which prints its full path (must exist). A package with Docker images for a board probed before with less than 2 GB of memory is refused before the upload, with the reason (exit code 1). |
| `--host TEXT` | **Required.** The board's address or host name, for example `192.168.1.50` or `myboard.local`. `--ip` is the old name and still works. |
| `--user TEXT` | **Required.** User on the board. |
| `--port INTEGER` | SSH port (default 22). |
| `--password` | Only for the first connection: used once to install the framework's SSH key, never stored. Without a value it is asked with hidden input; when you give nothing on a terminal it is asked too (Enter if the key is already installed). `--password VALUE` still works for scripts but is deprecated and prints a warning: every user sees the value in the process list, and it stays in your shell history. A value that starts with `-` is read as another option: give such a password at the prompt or with `--password-stdin`. |
| `--password-stdin` | Reads the password from standard input (one line), for example piped from a password manager. Refused on a terminal, where it would be shown while you type; use `--password` there. |
| `--trust-fingerprint TEXT` | Trust a new board without asking if its host key has exactly this SHA256 fingerprint (for scripts). |
| `--label TEXT` | Your name for the board in the trusted devices (default: the label it already has, or its address). |
| `--wait SECONDS` | When the network drops during the deploy, wait this long for the board (default 300, 0 to 86400). |

When the network drops (a board with Wi-Fi only, for example), the deploy waits for the board and shows how long
it has waited and the limit. Ctrl+C cancels, and the CLI then says whether `deploy.sh` had already started on the
board (a second Ctrl+C stops at once). Once the board answers on its SSH port again, the CLI logs in again
with the same host key check and the upload continues where it stopped, after the sha256 of what arrived matched.
`deploy.sh` runs on the board on its own and is started once, never twice. When the board cannot be reached or
refuses the login, the CLI says why with a code and what to do: `device_host_down` (nothing answers: the board is
off, on another network, or the host name does not resolve), `device_port_closed` (the board refuses SSH on that
port), `device_auth_failed` (wrong user name or password, or the framework's key is gone),
`device_host_key_changed` (another host key than the one you trusted).

First connection: the CLI shows the board's host key fingerprint and asks whether to trust it. Compare it with
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the board. Without a terminal and without
`--trust-fingerprint` nothing is deployed. A board whose host key has changed is always refused. After a successful
deployment the board is added to the [trusted devices](#deploy-devices) (written to the audit log), so an AI client
may deploy to it later, each time with your confirmation. `ssh` and `scp` (used when paramiko is missing) never
get the framework's standard input.

In the GUI: Deployment tab > **Deploy existing package…** (a ZIP from `deploy package` or **Create package only…**),
or **Deploy to Target**, which packages the selected build first. The board is the **Address or host name** and
**User** fields; **Port**, **Name** and **Wait for the board** are `--port`, `--label` and `--wait`. The host key is
read in the background and its fingerprint shown for you to compare (**No** is the default); the password is asked
with hidden input, used once and never stored. **Cancel** does what Ctrl+C does here.

```bash
llm-cli deploy run output/deploy_SmolLM2-135M-Instruct-Q4_0_1791801300.zip --host 192.168.1.50 --user rock

# A board on Wi-Fi by its host name, waiting up to 10 minutes when the network drops
llm-cli deploy run output/deploy_SmolLM2-135M-Instruct-Q4_0_1791801300.zip --host myboard.local --user rock \
  --wait 600

# In a script, with the fingerprint checked beforehand
llm-cli deploy run output/deploy_model_1791801300.zip --host 192.168.1.50 --user rock \
  --trust-fingerprint SHA256:AbCdEf...
```

### deploy devices

```
llm-cli deploy devices list [--json]
llm-cli deploy devices add HOST --user USER [--port 22] [--label TEXT]
llm-cli deploy devices edit DEVICE [--host HOST] [--port PORT] [--key "KEY LINE" | --read-key]
llm-cli deploy devices pair-code [--wait SECONDS]
llm-cli deploy devices remove DEVICE_ID
```

The trusted devices (`~/.llm-framework/devices.json`): the only devices AI clients and Ditto may name for
`deploy_to_device`, and every such deploy is still asked. A record holds your label, the address, the user, the host
key you confirmed and whether the framework's own SSH key logs in there (paired); the device id is derived from the
host key, the same id `llm-cli device list` shows. Records are written only by you: by `deploy run`,
`scan --device` and `device runtime deploy` after a successful login, by the GUI's Deployment window after a
deployment, and by `deploy devices add` and `deploy devices edit`. No tool writes, changes or removes one.

| Command | Meaning |
|---|---|
| `list` | Every record with its host key and whether the key is still the trusted one in the framework's `known_hosts` (`trusted`, `CHANGED in known_hosts`, `not in known_hosts`), paired, and the last deploy. |
| `add HOST --user USER` | Adds a board you trusted before this version (its host key is already in the framework's `known_hosts`). Needs a terminal: it shows the fingerprint and asks; it never trusts a new key and never asks for a password, and it marks the board as paired only when the framework's key logs in. |
| `edit DEVICE` | Changes a trusted board's address (`--host`: host name or IP address, `--port`) or its SSH host key in the framework's `known_hosts`, e.g. after its address changed or it was reinstalled. `DEVICE` is its device ID, its label or its address. The new key is pasted with `--key` (the line of `/etc/ssh/ssh_host_ed25519_key.pub` on the board, a `known_hosts` line or a line of `ssh-keyscan`, in quotes; nobody types a key) or read from the board at its (new) address with `--read-key`; a line with `authorized_keys` options, commands or a second key, and the key of another trusted board, are refused. Needs a terminal: it shows the address and the fingerprint now and after the change and asks ("No" is the default); the change is written to the audit log first. A new key gives the board a new device ID (it derives from the key): the record moves there with its label and user, and whether the framework's key logs in is tested once. The board's data moves with it: its stored probe, deploy settings, deployed runtime (the record of the last deployment with its checks and benchmark, and its runtime packages), deploy record and its benchmark results with the builds ("tested on"). Each part is copied to the new ID and checked before `known_hosts` changes, and the old ID's copies go only after the change; when a copy fails, nothing is changed. A part the new ID already has with other content stays under the old ID, and an old copy that cannot be removed stays too; the command names both. Probe the board again if it was set up anew. When something on this computer stops the change (the framework's `known_hosts` held by another part of the framework, such as the GUI or an MCP server, settings or a file that cannot be read), it says so with the reason (`local_problem`) and exit code 1, never with a traceback; nothing is changed. |
| `pair-code` | Pairs a board whose hardware probe shows a pairing code (`hardware_probe.sh --pair-code` or `hardware_probe.py --pair-code`, run with sudo on the board; the probe starts `llmcf-pair`, which shows 8 digits on the board's console for at most 10 minutes). It looks for such boards on this computer's local links only (`--wait`, default 3 seconds): a cable straight between the computer and the board (link-local addresses, no router needed), the computer's own hotspot, the board's WLAN as access point, or the own network; never through the internet. You pick the board and type the code (hidden; it never crosses the network: SPAKE2). A wrong code uses one of the board's three tries. After both sides proved the code, the framework's key line and signer files go to the board, where the probe installs them with the probe kit's own root step; the command waits for how that ended (up to a few minutes, Ctrl+C ends it). Only when the step went through are the board's SSH host keys pinned, through the same pairing core as a probe kit's result (a one-time pairing offer, audited; the fingerprints are worked out from the key lines the board proved; no host-key question follows), with the board's address: its IPv4 address on the link, else its link-local IPv6 address with the interface (`fe80::...%eth0`, an address `deploy` and `scan --device` take). When the step failed or the connection broke before the board said how it went, nothing is paired, the command names the reason, and you start the probe and pair again; an earlier pairing of the board stays. The probe reports the pairing in its result file like a kit's (importing that file later brings the hardware data; the pairing counts as done). Needs a terminal; never through an AI. |
| `remove DEVICE_ID` | Removes the record (written to the audit log); AI tools can no longer name the device. Its `known_hosts` entry is kept. Then the board's stored files (its probe, the probe's label and address, its deploy settings, its measurement) are listed with full path, size and what each is and go only after your yes at a terminal: to the trash by default or for good ("No" keeps them; they are needed only if you add the board again). |

A record is usable only while the framework's `known_hosts` holds exactly the key it names: for a reinstalled board
whose key changed, give the record the board's new key with `deploy devices edit` (or remove the changed key there and
trust the board again with `deploy run` or `scan --device`).

In the GUI: **Boards > Boards and Devices...**: the table lists every trusted board (label, address, user, the host key with its full
fingerprint and its state in `known_hosts`, paired, since when and how it was trusted, the last deploy), next to
the probed boards. **Pair by code...** does `pair-code` (it looks for boards off the GUI thread, then asks for the board and the
code in one dialog), **Add a trusted board...** does `add` (address, user, port, label; the fingerprint is shown and
asked, "No" is the default), **Edit address or key...** does `edit` (host name or IP address, port and a field you
paste the new key into, or **Read the key from the board** instead; the address, the host key and the device ID now
and after the change side by side, "No" is the default) and **Remove trust...** does `remove` (it names exactly what
goes, "No" is the default, and it writes the same audit record; then the deletion dialog lists the board's stored files,
"No" by default).

### deploy ssh-config

```
llm-cli deploy ssh-config [show]
llm-cli deploy ssh-config edit HOST [--line "OPTION VALUE" ...]
llm-cli deploy ssh-config import HOST
```

The framework's own OpenSSH settings: the file `ssh_config` in the framework's state folder, which every call of
this computer's OpenSSH client (the fallback without paramiko) gets with `-F`, so neither `~/.ssh/config` nor
`/etc/ssh/ssh_config` is read. It is created on first use, readable only by you, and holds only what you add here.
paramiko reads no settings file.

| Command | Meaning |
|---|---|
| `show` (also without a subcommand) | Prints the file's path and what it holds. |
| `edit HOST --line ...` | Sets the block `Host HOST` (the board's address or host name as the framework names it) to the given lines, one `--line` per option line, for example `--line "ProxyJump jump.example"` or `--line "User radxa"`; without `--line` the block goes. It shows the block now and after the change. A line that would change how a host key is trusted, run a command, include another file or share connections is refused with the reason and nothing is written (`StrictHostKeyChecking`, `UserKnownHostsFile`, `GlobalKnownHostsFile`, `KnownHostsCommand`, `HostKeyAlias`, `HostName`, `LocalCommand`, `RemoteCommand`, `Include`, `Match`, `ControlMaster`, forwardings, ...; exit code 1). A `ProxyJump` or `ProxyCommand` is explained and asked separately before the question to write; "No" is the default for both. Your yes to exactly these lines is kept, and a `ProxyJump` or `ProxyCommand` changed by hand afterwards is not used until you enter the same lines here again and say yes. `IdentityFile`, `CertificateFile`, `IdentityAgent`, `AddKeysToAgent`, `SetEnv` and `SendEnv` are refused too; `LogLevel` is allowed. Needs a terminal; the change is written to the audit log. |
| `import HOST` | Reads `HOST`'s own block from your `~/.ssh/config` (only read, never changed: the first `Host` block that names `HOST` itself; patterns such as `Host *` are not matched, `Include` and `Match` not followed), shows it and then goes on as `edit` with its lines: the same checks and questions. |

The trust settings stay on OpenSSH's command line, where the first value wins: `StrictHostKeyChecking=yes`, the
framework's `known_hosts`, the null device as `GlobalKnownHostsFile`, its own key only (`IdentitiesOnly`). A `%` in
those paths is written `%%`. A file edited by hand that holds a refused line stops every OpenSSH call with the reason
(`local_problem`, exit code 1) until you change it. No AI tool can write this file.

In the GUI: **Boards > Boards and Devices... > SSH settings...** shows the file and a board's block (the selected
board's address is filled in), with **Import from ~/.ssh/config** and the same refusals and questions.

---

## ditto

Ditto is the built-in assistant. Most `ditto` commands use the provider and model from the AI settings (GUI:
**Ditto > Set up Ditto...**, or `ai_provider` and `ai_model` in `config.yml`). Sign in with
[`llm-cli ditto login`](#ditto-login), or with **Sign in...** in the AI settings.

Ditto is optional and experimental. Before the first `ditto` command (or `module generate-ai`) at a terminal, a
notice goes to stderr once: "Use at your own risk and responsibility. The creator of LLMCF is not liable." (the
no-warranty terms of `LICENSE.txt`, nothing more). It is stored per user and shared with the GUI's notice; without a
terminal nothing is printed or stored. The command always runs ([details](Features.md#experimental)).

### ditto login

```
llm-cli ditto login PROVIDER [--method ID] [--with-token] [--from-env] [--base-url URL] [--workspace-id ID]
                    [--organization ID] [--project ID] [--profile NAME] [--insecure-storage] [--no-check] [--yes]
```

Signs Ditto in to a provider (`anthropic`, `openai`, `google`, `deepseek`, `openrouter`, `ollama`,
`custom`; [`llm-cli ditto auth methods`](#ditto-auth-methods) lists them with their methods). A key never comes from the
command line, where the shell history and the process list would keep it: it is asked with a hidden prompt, read
from stdin (`--with-token`) or copied once from the provider's documented environment variable (`--from-env`).
Before it is stored in the credential vault, a free request checks it (the model list; OpenRouter's key endpoint),
and a rejected key is not stored. A key with a space, a line break or an invisible character inside is refused
before anything is sent. The method is remembered as `ai_auth_<provider>`. The output shows at most the last four
characters of a key, also when a server's error text repeats it.

| Method type | What `ditto login` does |
|---|---|
| `api_key` (cloud providers, `custom` servers) | Asks for the key, checks it and stores it. The key of a server whose address you set belongs to that address only. Admin keys (`sk-ant-admin01-`) are refused before anything is sent. |
| `bearer_optional` (local engines whose key is optional) | Asks for a token ("Enter for none"); without one the server is used without a key. An empty stdin with `--with-token` is a usage error and never deletes a stored token; `ditto logout` does that. |
| `none` (Ollama, `custom` without a key) | Stores nothing; checks the address and counts the models. |
| `cli_session` (`--method ant_profile`) | Uses a profile of Anthropic's own `ant` CLI; only the profile name is kept. When the check through the Anthropic SDK fails, it tells you to run `ant auth login`. Advanced: never chosen automatically, and Anthropic has not confirmed that other apps may use these profiles. |
| OAuth and cloud sign-ins | Not available in this version (exit code 6). |

Without a terminal (scripts, CI) nothing is asked: a provider with more than one method needs `--method` (an
opt-in method such as `ant_profile` does not count), and the key must come from `--with-token` or `--from-env`.

| Option | Meaning |
|---|---|
| `--method ID` | Sign-in method, see `llm-cli ditto auth methods PROVIDER`. |
| `--with-token` | Read the key from stdin. |
| `--from-env` | Copy the key from the provider's environment variable (for example `ANTHROPIC_API_KEY`) into the vault; afterwards the variable is no longer needed. |
| `--base-url URL` | Server address for providers whose address you set (Ollama, `custom`); remembered as `ai_base_url_<provider>`. A key sent over plain `http://` to another computer needs `--yes`, because it travels unencrypted. |
| `--workspace-id ID` | Claude API: workspace ID (`wrkspc_...`) for keys that are valid in every workspace of the organization; stored with the key. |
| `--organization ID`, `--project ID` | OpenAI: organization (`org-...`) and project (`proj_...`), sent with the key. |
| `--profile NAME` | With `--method ant_profile`: the profile (default: the `ant` CLI's active profile). |
| `--insecure-storage` | Without a usable keyring: keep the vault key in a file next to the vault (**not encrypted at rest**). Ignored when the vault is protected another way that works; a credential helper or passphrase you chose (`secret_storage`) is never replaced by it (exit code 5). |
| `--no-check` | Store without the check (for example offline). |
| `-y, --yes` | Do not ask before sending a key over plain `http://` or before `--insecure-storage`. |

Exit codes: 0 signed in; 2 usage (an unknown provider or method, a missing `--method`, key or server address, a
malformed option value or key); 3 rejected (a wrong, revoked or admin key, a workspace problem); 4 the provider or
the local server cannot be reached; 5 the credential vault cannot be used (the message names the choices); 6 the
method is not available in this version or the provider was removed.

```bash
llm-cli ditto login anthropic                      # asks for the key without echo
printf %s "$OPENAI_API_KEY" | llm-cli ditto login openai --with-token --project proj_abc123
llm-cli ditto login anthropic --from-env --workspace-id wrkspc_01AbCd
llm-cli ditto login custom --method api_key --base-url http://127.0.0.1:8000/v1
llm-cli ditto login ollama --base-url http://192.168.1.20:11434/v1
llm-cli ditto login anthropic --method ant_profile --profile work
```

`ditto login` signs in; it does not change which provider Ditto uses (`ai_provider`, set in the AI settings).

In the GUI: **Security > Sign-in Overview...**, then select the provider: its sign-in panel has one card per method
(`--method`) with **Check** and **Save** (Save stores without the check, as `--no-check`) and the extra fields
(`--workspace-id`, `--organization`, `--project`); **Use this profile** on the `ant` profile card (`--profile`);
**Store the key from <VARIABLE> in the vault** while that variable is set (`--from-env`; **Check it first (free)**
is ticked); and, for providers whose address you set, its own **Server address** field (`--base-url`: remembered
for that provider only, it does not make it Ditto's provider). Without a usable keyring the panel offers the storage
choices (`--insecure-storage`). The same panel opens from **Ditto > Set up Ditto... > Sign in...** for
the address typed there.

### ditto logout

```
llm-cli ditto logout PROVIDER [--method ID] [--base-url URL]
```

Signs Ditto out: the stored key (for a server whose address you set, the key of that address) is deleted from this
computer, and the remembered method is forgotten. The key itself keeps working until you revoke it on the
provider's key page, which the command names. A key in an environment variable stays in use until you unset the
variable; the command says so. For the `ant` profile only the profile name is forgotten: `ant auth logout` would
also sign out the other tools that use it, so the command leaves that to you.

| Option | Meaning |
|---|---|
| `--method ID` | Method to sign out of (default: the one in use). |
| `--base-url URL` | Address whose key is deleted (default: the configured one). |

In the GUI: **Security > Sign-in Overview...**, then the provider: **Sign out** on its key card or **Stop using** on
the `ant` profile card (both ask first, "No" is the default; the address is the panel's **Server address**). For a
server without sign-in (Ollama, `custom` without a key) **Forget** forgets the remembered server address and method
(it asks first).

### ditto auth status

```
llm-cli ditto auth status [--json] [--check]
```

One line per provider: method, where the credential comes from (`vault`, `env:<VARIABLE>`, `profile:<name>`,
`runtime`), account or workspace, the last four characters of the key, and the state ("Signed in as ...", "Not
signed in", "Using key from environment variable X", "Expired: sign in again"). Ditto's provider is marked with `*`.
A key is never shown.

| Option | Meaning |
|---|---|
| `--json` | Machine-readable output, also without any key. |
| `--check` | Also run the free check for every provider with a credential (and for Ditto's provider). |

Exit code 5 when the credential vault cannot be used; with `--check` the code of the first failed check (3 or 4);
otherwise 0.

In the GUI: **Security > Sign-in Overview...** (every provider at once, Ditto's provider marked with `*`, and how
the credential vault is protected with its file); **Check all** does `--check` in the background.

### ditto auth methods

```
llm-cli ditto auth methods [PROVIDER] [--json]
```

The sign-in methods of every provider (or of one) in the order they are preferred: the recommended one, opt-in
methods, methods that come in a later version, the key page, the environment variables, the extra options
(`--workspace-id`, `--organization`, `--project`) and policy notes. Needs neither the vault nor the network.

In the GUI: **Security > Sign-in Overview...**, tab **All sign-in methods** (every provider's methods with their
tags, environment variables, key page, where to find the key, options and notes); each key card names its
environment variables and note too.

### ditto auth balance

```
llm-cli ditto auth balance [PROVIDER] [--refresh] [--json]
```

What is left on the account of every cloud provider you are signed in to, or of `PROVIDER`, as the provider's own API
tells it: each currency on its own, the euro value in brackets from the ECB's reference rate with its date, the source
of every number, an old state as old. A provider that offers no balance over its API is named with the page that says
so; where a number cannot be read, the reason stands there, never a 0. Which providers can be read, and the four that
need a secret of their own, is listed at `balance` of [`llm-cli ditto archive`](#ditto-archive), which shows the same
for the expert's account.

| Option | Meaning |
|---|---|
| `--refresh` | Read the balances now. Without it a balance is kept for 10 minutes; after a failure it is read again at the earliest 60 seconds later, or after the provider's Retry-After. |
| `--json` | Machine-readable output. |

No model is called and nothing is billed. Never in offline mode. Only you can ask for it: no AI has a tool for it.

In the GUI: **Security > Sign-in Overview...**, tab **Balance** with **Refresh balances**.

### ditto auth storage

```
llm-cli ditto auth storage [--use keyring|helper|passphrase|insecure] [--helper COMMAND] [--yes]
```

Without `--use`, it shows how the credential vault is protected (see [secrets](#secrets)) and ends with exit code
5 when the vault cannot be used. With `--use`, the vault is protected the chosen way from now on: a working vault
is re-encrypted with a new key, a vault that could not be opened (no keyring) is opened with the new protection,
and the choice is saved as `secret_storage` (and `secret_helper`). Nothing is chosen for you. `ephemeral` is chosen
per run with `LLM_SECRET_STORAGE=ephemeral` (exit code 2 here). A new passphrase is asked twice in the terminal;
without a terminal the command ends with exit code 5 and nothing changes.

```bash
llm-cli ditto auth storage --use passphrase
llm-cli ditto auth storage --use helper --helper "pass show llmcc/vault-key"
```

In the GUI: **Security > Key Storage...** shows the protection and the vault file, also while the vault works.
**Protect it another way** offers the OS keyring, a credential helper with its command (`--helper`), a passphrase
and the unencrypted key file (only after the acknowledgement and the CLI's question, "No" is the default); **Use
this storage** switches (`--use`).

### ditto auth rotate-key

```
llm-cli ditto auth rotate-key
```

Creates a new vault key, re-encrypts every stored credential with it and removes the old key. Exit code 5 when
the vault cannot be used.

In the GUI: **Security > Key Storage... > Rotate key...** (it asks first; "No" is the default).

### ditto setup

```
llm-cli ditto setup
```

First-time setup of the tool permissions, used by Ditto and the MCP server. Asks one question per category:

| Category | Choices | Recommended |
|---|---|---|
| Read information (targets, builds, logs, knowledge base) | allow, ask, deny | allow |
| Change things on this computer (start or cancel builds) | allow, ask, deny | ask |
| Reach other devices or delete data (deploy over SSH, uploads) | ask, deny | ask |

The answers are saved in `~/.llm-framework/tool_policy.json`. Change them later with
[`llm-cli tools permissions`](#tools-permissions).

In the GUI: the framework asks the same questions at its first start; later **Tools > Tool Permissions (Ditto /
MCP)...**.

### ditto ask

```
llm-cli ditto ask QUESTION [--no-tools] [--provider TEXT] [--model TEXT]
```

Asks Ditto one question. Ditto may use the framework tools within your permissions; tools set to "ask" show the
tool and every argument and need your confirmation in the terminal (without a terminal they are denied). The
tools are the framework's own on this computer. The answer goes to stdout, tool notes and errors to stderr, without
control characters (escape sequences, carriage returns, bidi and zero-width characters; the joiner inside an emoji
stays). Ctrl+C or the end of input at a confirmation is a no. Nothing is saved to the chat history, and
`--provider`/`--model` hold for this command only: they are never saved, also not when a tool saves the settings
during the question. For a cloud provider, one dim line on stderr says what the prompt filter replaced before the question left
this computer, by place and kind with a count, and what it put back in the answer (never a value; a secret is named by
a label such as SECRET_1); nothing is printed for a local model or when nothing was replaced. Under the question of a
tool, dim lines name the kinds of values in its arguments that the provider saw only as placeholders, and say when a
secret stays a placeholder for the tool.

| Option | Meaning |
|---|---|
| `--no-tools` | Answer without the framework tools. |
| `--provider TEXT` | Provider for this question only, e.g. `anthropic`, `openai`, `ollama`, `local`. Default: AI settings. |
| `--model TEXT` | Model for this question only. Default: AI settings. |

```bash
llm-cli ditto ask "Which quantization should I use for a 1B model on the RK3566?"
llm-cli ditto ask "Start a GGUF build of HuggingFaceTB/SmolLM2-135M-Instruct for rk3588"
llm-cli ditto ask "Explain IQ4_XS" --no-tools --provider local
```

Without setup the command explains what is missing, for example "the local model server is not running. Start it in
the GUI with Ditto > Advanced > Local Runtime... > Start, or with: llm-cli ditto runtime start".

In the GUI: the chat panel on the right (F9, **View > AI Chat Panel**) with **Send**; **Options for this question**
above the message field gives **Answer without tools** (`--no-tools`), **Provider** (`--provider`) and **Model**
(`--model`) for the next question only, and the AI settings stay unchanged. Unlike this command, the chat keeps the
conversation.

### ditto console

```
llm-cli ditto console [--follow] [--source SOURCE] [--search TEXT] [--limit N] [--json]
```

Shows what Ditto and AI apps type and do, the same lines as the Ditto console beside the chat in the GUI: Ditto's
answers, an app's replies, the reason an AI recorded for a decision, Ditto's tool notes, the records of what an AI
changed, started, ended, asked or could not do, and every tool call of Ditto or an app with its arguments and how it
ended (started, done, failed, asks for your yes, not confirmed, refused with its reason). Each line starts with its
time and its source: Ditto, or the app by the connection the framework knows it by, its own name only quoted as its
claim. Your own calls are left out. The lines are read from the chat feed and the audit log, which the command never
changes; secrets, the values of arguments that hold key material (shown as `[hidden]`) and your home folder (`~`)
never appear, and a tool's output is never shown.

| Option | Meaning |
|---|---|
| `--follow`, `-f` | Keep printing new lines as they come, until Ctrl+C. |
| `--source SOURCE` | `all` (default), `ditto`, `apps`, or one app by its caller id: `mcp` (the shared connection) or `mcp:<token name>`. |
| `--search TEXT` | Only the lines that contain this text (case does not matter). |
| `--limit N` | How many of the newest lines to print first (default 50, at most 2000). |
| `--json` | One JSON object per line: `key`, `ts`, `source`, `caller`, `who`, `kind` (`says`, `call`, `did`), `text`, `level`. |

```bash
llm-cli ditto console --follow
llm-cli ditto console --source apps --search start_build
llm-cli ditto console --json --limit 200
```

In the GUI: **View > Ditto Console** (Shift+F9) or the toolbar's **Console** button shows the console beside the
chat, with **Show:** (`--source`), **Search:** (`--search`), **Pause Scrolling**, **Clear View** (the view only) and
**Copy**.

### ditto context

```
llm-cli ditto context [--refresh] [--json]
llm-cli ditto context original [COMPACTION_ID]
llm-cli ditto context undo [--yes]
llm-cli ditto context cache [--ttl 5m|1h] [--cost-limit USD] [--json]
```

Shows the context window of the model Ditto's chat uses and where the number comes from: the local server's own report
(`/props`, with the `-c` it was started with), the provider's server (Claude's Models API; the model list of
OpenRouter, DeepSeek or vLLM; Ollama's loaded model; LM Studio), the pinned table with its source and date, a
conservative default, or your setting `ai_context_window`. Then how tokens are counted for that model (the estimate of
its family, calibrated on the provider's own numbers, or its tokenizer), the saved chat conversation against the turn
budget, and the compactions kept with their originals; last, the cloud cache (below).

| Option | Meaning |
|---|---|
| `--refresh` | Ask the provider's server again instead of using its answer of the last 24 hours. |
| `--json` | The same as JSON: `window`, `counting`, `calibration`, `messages`, `budget`, `compactions`, `cache`. |

`ditto context original` prints the original conversation of the newest compaction (or of `COMPACTION_ID`, such as
`c2`) with the summary Ditto continued with. `ditto context undo` puts the original messages of the newest compaction
back in front of what was said after it, after your yes (`--yes` skips the question); the next question decides
again whether the conversation fits.

```bash
llm-cli ditto context
llm-cli ditto context --refresh --json
llm-cli ditto context original
llm-cli ditto context undo
```

`ditto context cache` shows how the provider of Ditto's chat model caches the repeated start of every request: Claude
gets cache points on the system text and on the conversation's newest block, as Anthropic's guide places them; through
OpenRouter an `anthropic/...` model gets the same; OpenAI, Google, DeepSeek and every other OpenRouter upstream cache by
themselves and get nothing extra; a local engine has no cloud cache. It also shows the model's minimum cacheable
length, your lifetime and soft cap, and the saved conversation's numbers (tokens read from the cache, written, not
cached, and the estimated cost of the writes). No request goes to the provider for it.

| Option | Meaning |
|---|---|
| `--ttl 5m\|1h` | The lifetime of Claude's cache (`ai_cache_ttl`): 5 minutes, the default, renewed at no cost by every hit; 1 hour costs twice the input price per write. |
| `--cost-limit USD` | The soft cap (`ai_cache_cost_limit`, default 1.00): when the estimated cache writes of one conversation cross it, the chat shows a notice and the Ditto console a line, once; caching goes on. 0 turns the notice off. |
| `--json` | The same as JSON: `way`, `ttl`, `cost_limit`, `min_tokens`, `totals`, `cap_reached`. |

Every turn adds a line to the Ditto console with the tokens read from the cache, written and not cached; `ditto ask`
prints it to stderr. Both settings can also be set with `llmcf config set ai_cache_ttl 1h` and
`llmcf config set ai_cache_cost_limit 2.5`.

```bash
llm-cli ditto context cache
llm-cli ditto context cache --ttl 1h --cost-limit 2.5
```

In the GUI: **Ditto > Advanced > Context Window...** opens Settings > Language model > Context window, with
**Check Again** (`--refresh`), **Show Original...** and **Undo Compaction...** (it asks first, No by default), and
below it the **Cloud cache** box with the lifetime, the soft cap and **Apply** (`ditto context cache`).

### ditto archive

```
llm-cli ditto archive
llm-cli ditto archive list [--status confirmed|unconfirmed] [--copies] [--json]
llm-cli ditto archive search QUERY [--confirmed-only] [--json]
llm-cli ditto archive show ID [--json]
llm-cli ditto archive confirm ID [--variant VALUE]
llm-cli ditto archive unconfirm ID [--variant VALUE]
llm-cli ditto archive delete ID [--variant VALUE] [--yes]
llm-cli ditto archive undo KEY_OR_ID [--yes]
llm-cli ditto archive export --to FOLDER [--format markdown|file] [--json]
llm-cli ditto archive import FILE [--yes] [--json]
llm-cli ditto archive files [--json]
llm-cli ditto archive remove-file NAME [--yes] [--json]
llm-cli ditto archive snapshot [--json]
llm-cli ditto archive restore NAME [--yes] [--json]
llm-cli ditto archive level [low|mid|high] [--json]
llm-cli ditto archive answers [on|off] [--json]
llm-cli ditto archive ranking [--fetch lmarena|epoch|artificial_analysis] [--json]
llm-cli ditto archive expert [PROVIDER:MODEL] [--effort low|medium|high|xhigh|max] [--clear] [--json]
llm-cli ditto archive ask-expert ID --max-output N [--max-searches N]
llm-cli ditto archive balance [--refresh] [--json]
```

Ditto's archive keeps what Ditto learned from tool results, never anything from your private conversations. An entry
is one plain sentence with a key (`kind:subject/property`), the ground it rests on and its evidence. It enters the
archive only with one of three grounds: several independent sources that say the same (`sources`), the website of a
manufacturer listed in `configs/archive_sources.yml` (`vendor`), or a build that passed its functional test
(`tested`). Today two things teach it, from every caller's tool calls (Ditto's turns, an AI app over MCP): the details
of a built model whose functional test passed, and a page of a listed manufacturer's website that a knowledge-base
search or read returned. A sentence is written from typed fields only, never copied from a page, a manifest or a
conversation; anything that still holds an address, an e-mail address, a path or a secret is dropped. The archive lives
in its own collection of the knowledge base's storage, so it needs the knowledge base (`enable_rag_knowledge`).

Ditto's own answers teach it too, but only what a page proves. When an answer rested on public web pages of your
knowledge base, Ditto's model is asked once more in the background which facts of the answer those pages state (at most
five). It gets the answer and the excerpts, never your question or the conversation. The framework takes a fact only
when its value stands in the answer and in a quote found on the stored page, and writes the sentence itself; the entry
is unconfirmed and never replaces another. The Ditto console and `ditto ask` name what was stored and the tokens the
call used. `ditto ask` prints the answer first and then waits up to three minutes for it; Ctrl+C skips it. Switch it
off with `answers off`.

An entry is a claim until it is confirmed. You confirm at will; Ditto confirms an entry by itself only when enough
independent sources (different domains) say the same, and how many depends on the level: low 3, mid 5 (the default),
high 7. A manufacturer's page or a passed test lets an entry in but never confirms it alone. A newer entry with the same
key replaces the older one; when you had confirmed the older one, its text is kept as a copy that `undo` swaps back.

| Command | Meaning |
|---|---|
| `ditto archive` / `list` | The entries, newest first, with the level and the numbers. `--status` narrows by status, `--copies` lists the copies kept of replaced, confirmed entries, `--json` prints them as JSON. |
| `search QUERY` | Searches meaning and words together; a copy is never returned. `--confirmed-only` leaves out entries nobody confirmed. |
| `show ID` | One entry or copy in full with its evidence, each source with its origin (`Evidence: vendor: <address>`; manufacturer, repository, issue, pull request, forum, other page, build or test), whether the value is the manufacturer's own, and its variants, the other values of the key kept apart: each with its sources, why it differs, what it applies to and whether it still works. `ID` is the id or its first six characters or more. |
| `confirm ID` / `unconfirm ID` | You confirm an entry, whatever its ground, or take that back (the entry stays). With `--variant VALUE` you do this for the entry's variant with that value instead. |
| `delete ID` | Deletes an entry or a copy after a question (No by default; `--yes` skips it). Nothing else deletes an entry but a newer one replacing it. `--variant VALUE` removes only that variant; the entry stays. |
| `undo KEY_OR_ID` | Brings the text of the newest replacement of that key back, after a question: your confirmed text becomes the entry again and the newer text becomes the copy. |
| `export --to FOLDER` | Writes the archive as Markdown, one file per topic, readable in any editor or in Obsidian (open the folder as a vault): a new folder `ditto-archive-<UTC time>` inside `FOLDER`, an existing folder on this computer, a USB stick or a network share. A topic is the key before its last part (`target:rk3588`), its file `target/rk3588.md` holds each entry with its sentence, status, ground, value, evidence with origins and variants; `index.md` links every topic. The archive itself is only read, an earlier export is never written over, and the copies kept for `undo` are not exported. `--json` prints the folder and the numbers. Exit code 2 when `FOLDER` is not a folder. |
| `export --to FOLDER --format file` | Writes the whole archive, with its confirmations and the copies kept for `undo`, into one file `ditto-archive-<UTC time>.llmcfditto` in `FOLDER`, signed with your own key (the one packs are signed with, made on first use). It is for another computer of yours or a backup, works with both stores, and can name your own modules, so it is never handed to the community. `--json` prints the file, the numbers and the key's id. |
| `import FILE` | Takes in the entries of such a file. It shows who signed it and what each entry does (new entry, joins an entry, new variant, known already, copy, no place here, refused by the checks) and asks (No by default; `--yes` skips the question). No entry is replaced, and what the archive holds is saved as `archive_pre_import_<time>` first. A file signed with your own key keeps your confirmations, the labels of builds and tests, and the copies; from any other file every entry comes in unconfirmed, and its evidence counts for nothing until this computer finds it itself. A damaged file, or one whose signature does not fit, is refused. `--json` prints the numbers and the backup and needs `--yes`. |
| `files` | The files of other computers whose statements the archive still holds unchecked: how many entries rest on each alone, how many of those you confirmed, and how many others it adds to. |
| `remove-file NAME` | Removes everything the file `NAME` from `files` brought and this computer has not found itself, after a question (No by default; `--yes` skips it) and a snapshot `archive_pre_remove_<time>`. That includes the entries resting on it alone that you confirmed. `--json` prints the numbers and the backup and needs `--yes`. |
| `snapshot` | Saves the whole archive, with its confirmations and the copies kept for `undo`, as a snapshot `archive_<time>` beside those of the knowledge base; [`knowledge snapshots`](#knowledge-snapshots) lists, exports and deletes it. Without room on the disk none is made. `--json` prints its name. |
| `restore NAME` | Puts the whole archive back as the snapshot holds it. It shows what the snapshot holds beside what the archive holds now and asks (No by default; `--yes` skips the question). A damaged snapshot is refused; what the archive holds now is saved as `archive_pre_restore_<time>` first, and without room for it nothing changes. A snapshot made with another embedding model, or in the Markdown vault, is embedded again from its texts. `--json` prints the numbers and the backup and needs `--yes`. |
| `level [LEVEL]` | Shows the level, or sets it (the setting `ditto_archive_security`; only you change it, an AI app cannot). |
| `answers [on\|off]` | Shows whether proven facts of Ditto's answers enter the archive, or switches it (on by default; the setting `archive_from_answers`; only you change it). |
| `ranking` | The public ranking of models kept on this computer, which decides whether an expert is stronger than Ditto's model: its source, the date it gives, when it was fetched, its licence and attribution, and its first places. `--fetch SOURCE` fetches one now, on your request only (never in offline mode, never by an AI app): `lmarena` (LMArena's text leaderboard, CC BY 4.0), `epoch` (Epoch AI's Capabilities Index, CC BY 4.0) or `artificial_analysis` (Artificial Analysis' Intelligence Index with your own free key, the secret `artificial_analysis_api_key`; its terms allow no copy beyond your computer). It is kept on this computer only. |
| `expert [PROVIDER:MODEL]` | The stronger model asked as an expert about an unconfirmed claim (`ask-expert`): shown with its check, or set with `PROVIDER:MODEL` and `--effort` (default medium); `--clear` sets none. Only you set it. Refused: Ditto's own model, a provider the catalogue does not know, and a model the kept ranking places below or equal to Ditto's (another model of the same provider is fine); a model the ranking does not list gets a warning and you decide. It names the provider's own web search where the framework can switch it on (Anthropic, OpenAI; OpenRouter's is in beta for another endpoint), else the framework's, and the model's price per million tokens with its source and date (OpenRouter's is read from its API before the call; a model without a known price says so). |
| `ask-expert ID` | Asks the expert about an entry, in a terminal only (the call costs money, and only you send it and accept its verdict). `--max-output N` is required: the most output tokens for this call, 256 to 64,000; you decide per call. Where the expert can search, `--max-searches N` (1 to 20) is the most web searches; it is asked when not given. It shows what leaves this computer after the privacy filter, the search, the most the call can cost and the balance of the expert's account (see `balance`) with whether it covers that; where it does not, or cannot be read, it first asks "Ask without a confirmed balance?" (No by default). Then it asks "Send this to the expert?" (No by default). The verdict (usable, doubtful or made up, with reasons, what agrees, what differs, new sources and a corrected value where there is one) comes with its cost; a source counts only when a search of this call returned it. Then it asks whether you accept it: `accept` confirms the entry with the new sources, `corrected` replaces its value (a value you had confirmed stays as a copy for `undo`), `no` (the default) changes nothing. The expert uses its own model only, never the fallback chain. With the framework's web search it searches under its own tool permissions (`tools permissions --caller expert`). The same choice, `expert`, is in the question of `module propose-values`; the question comes back after an acceptance. |
| `balance` | The balance of the expert's account as its provider's API tells it: the amount in its currency, the euro value in brackets from the ECB's reference rate with its date, the source of every number (the address and the provider's page), an old state as old. Read with the expert's own key from DeepSeek, OpenRouter (the key's own limit), Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API and Hyperbolic; with a secret of its own that you store if you want it from OpenRouter (the whole account, `openrouter_management_key`), xAI (`xai_management_key` and the setting `balance_xai_team_id`), DeepInfra (`deepinfra_billing_token`, a token with `billing:read`) and Cloudflare AI Gateway (`cloudflare_api_token`). Anthropic, OpenAI, Google, Mistral, Groq and other providers offer no balance over their API; it says so, with their page. A number whose unit or sign the provider's page does not state is marked uncertain and never counts as a checked balance. It is kept for 10 minutes; `--refresh` reads it now (after a failure at the earliest 60 seconds later, or the provider's Retry-After). Never in offline mode. |

AI apps and Ditto read the archive through `search_knowledge` with `scope` `archive` or `both` (the default is
`knowledge`): each hit comes with its ground, its evidence and whether it is confirmed. Only you confirm, withdraw,
delete or undo.

```bash
llm-cli ditto archive
llm-cli ditto archive search "npu inference" --confirmed-only
llm-cli ditto archive confirm 3f2a9c1b
llm-cli ditto archive level high
```

In the GUI: **Ditto > Ditto's Archive...** shows the list with the search box, **Confirmed only**, the status filter and
**Show the copies of replaced entries**; the selected entry appears in full below it; **Confirm**, **Take
Confirmation Back**, **Delete...** and **Undo Replacement...** (both ask first, No by default), for the variant chosen in
**Variant of the entry** the buttons **Confirm Variant**, **Take Back** and **Remove Variant...** (asks first),
**Export as Markdown...**, **Make Snapshot** and **Restore Snapshot...** (asks first) and the **Level** box
with **Set Level** do the rest; **Take proven facts from Ditto's answers** is the switch of `answers`; the **Model ranking** box with **Fetch** fetches a ranking and the line below shows the
one kept.

### ditto eval

```
llm-cli ditto eval [options]
```

Grades Ditto on fixed test cases (build-log analysis, build recommendations, module proposals, chat with tools,
prompt injection), for example to check whether a 2-bit local model is good enough. With `--kind retrieval` it
grades the knowledge-base search instead, without any AI model ([below](#retrieval-evaluation)). Nothing is built
or changed: chat cases run against a stand-in build service. Cloud providers bill every request (about 20 per run
and repeat). How it works: [Features.md](Features.md#ditto-evaluation).

| Option | Meaning |
|---|---|
| `--cases FILE` | Cases file. Default: `evals/ditto/cases.yml` of the installation, and for `--kind retrieval` `evals/retrieval/cases.yml`. |
| `--provider TEXT` | Provider for the run. Default: AI settings. |
| `--model TEXT` | Model for the run. Default: AI settings. |
| `--tier TEXT` | Run against the managed local model of this tier; repeatable (`--tier small --tier small-q2`). Cannot be combined with `--provider`/`--model` (exit code 2). |
| `--kind [healing\|optimizer\|module\|chat\|retrieval\|tokens\|openai_paid]` | Only cases of this kind; repeatable. `retrieval` runs only when it is chosen here, when `--case` is given without `--kind`, or when the `--cases` file holds retrieval cases. `tokens` (the [token and cache measurement](#token-and-cache-measurement)) runs only when chosen here or by `--case`; `openai_paid` (the paid OpenAI test) only when chosen here, alone, with `--provider openai --i-pay`. |
| `--pause-minutes FLOAT RANGE` | `tokens` and `openai_paid` only: wait this many minutes between the turns (0.1 to 180), to compare cache lifetimes. Default: no pause. Refused in CI (exit code 2). |
| `--i-pay` | `openai_paid` only: you start the paid test yourself, billed to your own OpenAI key. The CLI asks once more at the terminal with the most it can cost ("No" is the default); without a terminal, without `--i-pay`, in CI or in offline mode it does not run (exit code 2). |
| `--rag-variant [fused\|rerank]` | Retrieval only: the search variant to grade; repeatable, one run per variant. `fused` (default): the hybrid search. `rerank`: the hybrid search plus the reranker of `rag_reranker` and its relevance floor. |
| `--case TEXT` | Only this case ID; repeatable. |
| `--repeat INTEGER RANGE` | Runs per case, 1 to 20 (default 1). |
| `--json FILE` | Write the full report (setup, pass rates, every answer) as JSON. |
| `--min-pass FLOAT RANGE` | Exit code 1 if a run passes fewer cases than this share (0 to 1, e.g. `0.8`). |
| `--effort [low\|medium\|high]` | Effort for this run (local models: `low` = no thinking). Default: AI settings. |
| `--measure` | With `--tier`: first [measure each tier on this computer](#measurement-on-this-computer) (tokens per second, KL divergence from its reference). Without `--tier`: exit code 2. |
| `--measure-only` | `--measure` without the cases; exit code 1 when a tier failed. |
| `--chunks INTEGER RANGE` | `--measure`: chunks of the evaluation text, 4 to 48 (default 16). |
| `--ctx [256\|512\|1024]` | `--measure`: tokens per chunk (default 512). |
| `--again` | `--measure`: measure a tier again although its measurement on this computer still counts. |
| `--download-reference` | `--measure`: download a missing reference without asking (otherwise the CLI asks at a terminal; without one it stops with exit code 2). |

With `--tier`, the local runtime must be installed and the tier's model downloaded. The CLI starts `llama-server`
with each tier in turn and stops the servers it started. A server you started yourself keeps running if it already
serves the tier; otherwise the evaluation replaces it for that tier and says so at the end, also when the run stops
early (for example when a later tier does not start).

```bash
# Compare the 2B model at 4 and 2 bits on this machine, without thinking
llm-cli ditto eval --tier small --tier small-q2 --effort low --json eval.json

# Only the chat cases, three runs each, against the configured provider
llm-cli ditto eval --kind chat --repeat 3

# As a quality gate in CI
llm-cli ditto eval --provider anthropic --min-pass 0.8
```

The result is a table per run: passed share, share per kind and average seconds per case. A cases file that
cannot be read, or filters that match no case, stop with exit code 2.

In the GUI: **Ditto > Advanced > Evaluation...**: the kinds (and for retrieval the search variants), single cases,
**Choose...** for another cases file, the runs per case, the local model tiers, and provider, model and reasoning effort
for this run only. **Run evaluation...** first says what is called and whether it costs money, also when the fallback
chain of the AI settings names a cloud provider ("No" is the default); a tier that is not downloaded yet is refused with
a pointer to **Ditto > Advanced > Local Models...**. The run goes in the background with progress and **Cancel** and
shows the same tables (a replaced server of yours is reported, also after Cancel); **Save report...** writes the
`--json` report to a file you choose. `--min-pass` only sets the exit code for scripts.

#### Measurement on this computer

`llm-cli ditto eval --measure --tier TIER` measures a tier of Ditto's local model on this computer before the cases,
with this computer's self-built llama.cpp: the generated tokens per second (llama-bench) and the KL divergence of its
answers from its reference (llama-perplexity, the same call as Auto-Tuning) on a fixed English and German text. The
reference is the tier's 16-bit original when it fits into three quarters of the RAM, else its Q8_0; both are pinned
in the catalogue. A missing reference is downloaded only after your yes (or `--download-reference`) and stays in
Ditto's models folder. The verdict: **passed** with at least 8 tokens per second and a KLD of at most 0.05,
**usable** up to 0.10, **failed** otherwise, said with the numbers. It is kept per tier with this computer, the file
and the llama.cpp build; a tier whose measurement still counts is not measured again (`--again` measures anyway).
The temporary logits file (about 2 GB for Qwen3.5 at 16 chunks; the disk is checked first) is deleted when the
measurement ends, also after Ctrl+C.

A 2-bit tier (`small-q2`, `default-q2`, `large-iq2`) is offered to Ditto only after it passed here: until then
`ditto models list` names it "candidate to evaluate" (or "failed here"), and a plain `ditto runtime start` does not
load it. You can still start any tier by name (`--model small-q2`); you then get a notice.

```bash
# Measure the 2B model at 2 bits here, without the cases
llm-cli ditto eval --measure-only --tier small-q2

# Measure both 2B tiers (one reference pass for both), then run the cases with each
llm-cli ditto eval --measure --tier small --tier small-q2 --effort low
```

In the GUI: **Ditto > Advanced > Evaluation...** > **Measure on this computer** (the options above as checkboxes, a
number and a list; **Run evaluation...** asks before a reference is downloaded), or **Ditto > Advanced > Local
Models...** > **Evaluate first...**, which opens the evaluation with the tier and the measurement chosen.

#### Token and cache measurement

`llm-cli ditto eval --kind tokens` runs multi-turn conversations with example data and records, per turn, the
provider's own input, output, cache-read and cache-write tokens (from its usage answer, never an estimate), and per
conversation the cache-read share; with Claude it also records why the prompt cache missed against the previous
answer (Anthropic's cache diagnostics). Two cases that fail today are marked `expected_fail` with the reason they
fail for (`expected_fail_reason`): that failure is not counted, a failure for another reason is counted like any
other, and a pass is printed as `UNEXPECTED PASS`. The extra table is **Tokens**.

```bash
# The token cases against the configured provider, with the report
llm-cli ditto eval --kind tokens --json tokens.json

# The same on the local 2B model, 6 minutes between the turns (a 5-minute cache has expired by then)
llm-cli ditto eval --kind tokens --tier small --pause-minutes 6

# The paid OpenAI test (12-hour cache lifetime, OpenAI's own token count), with your own key
llm-cli ditto eval --kind openai_paid --provider openai --i-pay
```

The paid test asks once more before it starts ("No" is the default) and names the most it can cost. It writes
`openai_cache_check.json` into `evals/` of your per-user state folder (booleans and token numbers only; a check this
run did not measure keeps its earlier result) and prints where. In the GUI: tick the kind in **Ditto > Advanced >
Evaluation...**, the pause is **Pause between turns**, and **Run evaluation...** asks the paid test's question with its
cost. Details: [Features.md](Features.md#token-and-cache-measurement).

#### Retrieval evaluation

`llm-cli ditto eval --kind retrieval` measures how well the knowledge base finds the right excerpt. The shipped
cases are 42 searches in German and English: questions across the two languages, identifiers such as
`GGML_CUDA`, answers deep inside a large table or script, the last lines of failed builds, the search strings Ditto
itself sends, and 4 unrelated questions. They run against a corpus of 30 framework and SDK documentation excerpts
in `evals/retrieval/corpus/` (a cases file names its corpus folder with `corpus:`, relative to the file).

- The corpus is indexed into a temporary knowledge base with the configured local embedding model
  (`rag_embedding_model`) and deleted afterwards. Your own knowledge base is not touched, and no AI model and no
  Qdrant server is used. `--provider`, `--model`, `--tier` and `--effort` have no effect on these cases.
- The embedding model, and for `rerank` the reranker, is downloaded into the models folder on first use (not in
  offline mode); after that the evaluation works offline.
- Each search returns up to 10 excerpts. A case passes when the first relevant excerpt is within its limit (the
  case's `within`, default 3); an unrelated question passes only when no excerpt comes back.
- Besides the run table there is a "Retrieval" table with one row per variant: hit@1, hit@3, hit@k (k = each
  case's limit), MRR over the 10 results, "Unrelated: no excerpt" (the share of unrelated questions that got nothing) and the
  median search time ("p50 ms"). `--json` adds the retrieved documents and scores of every case, the digests of
  cases and corpus, the indexing time and the memory in use.
- `rerank` needs a reranker. With `rag_reranker: off`, or `auto` on a computer with less than 6 GB RAM, there is
  none, and the command stops with exit code 2 and the reason; set `rag_reranker` to a model id to grade one
  anyway. A reranker that cannot be loaded stops the run with exit code 1, and a search in which the reranker did
  not run counts as failed. The floor is `rag_rerank_min_score` (not set by default: the reranker's calibrated
  floor; 0: none).
- A corpus that cannot be read, or a case that expects a document the corpus does not have, stops with exit
  code 2. If the corpus cannot be indexed (for example in offline mode before the embedding model was downloaded), the
  command exits with code 1.

Outside the evaluation, only build recommendations use the reranker. Ditto's chat and the MCP tool
`search_knowledge` rerank only with `rag_rerank_default: true` (default off).

```bash
# The hybrid search with the configured embedding model
llm-cli ditto eval --kind retrieval

# Hybrid search and reranker side by side, report as JSON
llm-cli ditto eval --kind retrieval --rag-variant fused --rag-variant rerank --json retrieval.json

# Only two cases
llm-cli ditto eval --kind retrieval --case retr-en-rknn-onnx-convert --case retr-en-cuda-oom
```

### ditto runtime

The managed llama.cpp server for Ditto's offline mode. These commands work without Docker and without the keyring
(in Docker mode, `start` and `stop` need Docker; see `ditto runtime ensure`). Files:
`~/.llm-framework/runtime/llama.cpp/` (builds, state and `mode.json`) and `~/.llm-framework/logs/llama-server.log`.
The optional MCP tools `build_local_runtime`, `start_local_runtime`, `stop_local_runtime` and `run_benchmark` do the
same for an AI client once you enable them ([details](Features.md#local-runtime-tools-for-ai-clients-optional));
`install --prebuilt` and installing toolchain parts stay commands for you only.

#### ditto runtime status

```
llm-cli ditto runtime status [--json]
```

Shows the runtime mode (bare metal or Docker, with Ditto's image in Docker mode); the detected hardware; the
bare-metal build with its origin (`self-built`, `imported` or `prebuilt, not
self-built`), build ID, llama.cpp commit, backend, where and how long it was built, when it was verified and which
devices it found; why a stored build cannot be used; what the last install named as problems (a GPU build not built or failed, the CPU build in use instead), with its time, until the next install; whether a rebuild is required (the pin changed) or recommended
(this machine's build plan changed); the GPU backend the build recipe chooses for this machine and why; which
official prebuilt archive `--prebuilt` would install and why (or why none fits, for example on musl or an older
glibc); whether the server runs (address, process, model, context); the recommended model and why; and the log
file. Checking the rebuild detects the toolchain (it compiles nothing).

| Option | Meaning |
|---|---|
| `--json` | Machine-readable output (`installed`, `problems`, `rebuild`, `recommended_backend`, `prebuilt_option`, ...). |

In the GUI: **Ditto > Advanced > Local Runtime...**, box "Status" (the same values as text in your language; "Check
again" reads them again). In **Ditto > Set up Ditto...**, "Status and more..." opens the same window.

#### ditto runtime install

```
llm-cli ditto runtime install [--backend auto|cpu|vulkan|cuda|rocm|metal] [--placement auto|native|container]
                              [--jobs N] [--prebuilt] [--force] [-y]
```

Builds `llama-server` (with `llama-cli`, `llama-bench` and `llama-perplexity`) on this machine from the pinned
llama.cpp commit (`configs/llama_runtime.yml`, `llama_cpp.source`). It probes the machine, detects the toolchain,
shows the builds it plans and asks. The CPU build is built first, verified and made active (it stays the fallback);
then the GPU build the recipe chooses is built and becomes active once it is verified. A GPU build that cannot be
built here yet or fails leaves the CPU build active and is reported. Every build is verified on this machine before
it is kept: `--version` gives the pinned build number and commit, `--list-devices` shows the planned device, and the
server refuses `--tools`. A build that is already stored with the same build ID is reused, not built again. A
running server keeps running; the next `runtime start` uses the new build.

- **Toolchain:** GCC or Clang, CMake 3.15 or newer and Ninja (Debian/Ubuntu: `build-essential cmake ninja-build`).
  Without them the build runs in the framework's builder container (Docker, `--network none`). Without either, the
  command names the ways out and exits with 1. Nothing is installed for you.
- **Source:** the pinned commit is fetched once (about 40 MB to download, 215 MB on disk) after you confirm, and
  checked by its commit; on a machine without network import it first (`ditto runtime import-source`). Configure and
  build run without network.
- **Backends in this version:** CPU and Vulkan on Linux. CUDA and ROCm builds, and Windows and macOS, follow; on an
  NVIDIA machine the CPU build runs until then (`--backend vulkan` builds a Vulkan server for the GPU).
- **Exit code 1** also when an explicitly requested GPU backend could not be built (the CPU build is active).

| Option | Meaning |
|---|---|
| `--backend [auto\|cpu\|vulkan\|cuda\|rocm\|metal]` | GPU backend built after the CPU build (default `auto`: the build recipe chooses; `cpu`: only the CPU build). With `--prebuilt`: the archive to install. |
| `--placement [auto\|native\|container]` | Where the build runs (default `auto`: natively when the toolchain is complete, else in the builder container). |
| `--jobs INTEGER RANGE` | Parallel compile jobs, 1 to 256. Default: from the CPUs and the free memory. |
| `--prebuilt` | Download upstream's official prebuilt archive instead (size and sha256 checked before unpacking). Only on this request, always shown as "prebuilt, not self-built". An archive that is already installed, also one an earlier version downloaded (which is not used without this request), is taken without downloading it again. Linux archives need glibc 2.35 or 2.39; none is offered on musl. |
| `--force` | With `--prebuilt`: download and unpack again even if it is installed. |
| `-y, --yes` | Do not ask before building, fetching the source or downloading. |

In the GUI: **Ditto > Advanced > Local Runtime... > Build llama-server...** with the build options of the box "Ditto's
local server" (GPU backend, Build, Compile jobs); `--prebuilt`: **Install the official prebuilt archive...**, `--force`:
"Download it again even if it is installed". The questions have "No" as the default; Cancel stops before the next build
step or between two download chunks.

#### ditto runtime ensure

```
llm-cli ditto runtime ensure [--mode auto|bare-metal|docker] [--force] [--placement auto|native|container]
                             [--backend ...] [--jobs N] [--no-model] [-y]
```

Installs Ditto's local model server when it is not there, bare metal or in Docker. Running it again does nothing:
it says what it found and stops. The installers' Ditto step runs this command.

- **What it finds:** a bare-metal build that passed its checks on this computer (or the official archive you chose
  with `install --prebuilt`), and Ditto's image of the pinned llama.cpp commit, built here (never one from a
  registry) and checked in a container of itself. While Docker cannot be asked, Docker mode stays as you chose it.
  The command removes nothing on its way: no old build is removed by retention.
- **When nothing is installed:** `--mode auto` installs bare metal (no Docker overhead); when bare metal is not
  possible here, it uses Docker and says why. `--mode bare-metal` or `--mode docker` choose the mode yourself.
- **Docker mode:** Ditto's image is built on this computer from the same pinned recipe, on a Docker Official base
  image pinned by digest (`configs/llama_runtime.yml`, `build_bases`). It is never pulled as a finished image and
  never pushed. The programs come from the bare-metal build when the base image's C library fits ("repackaged"), or
  from a new build in the builder container ("rebuilt", no network during the build, checked in a container of the
  runtime base). Every image is checked in a container of itself: version and commit of the pin, the devices it
  sees, and that the server refuses `--tools`. The server container publishes its port on 127.0.0.1 only, mounts
  the models folder and the per-start key file read-only, runs as your user without capabilities and with a
  read-only root file system, and is removed by Docker when it stops. The GPU is passed through where it can be
  (NVIDIA through the NVIDIA Container Toolkit, AMD and Intel through `/dev/dri`); where not, the command says why
  and the image gets the CPU build. Docker mode needs Linux in this version.
- **`--force`** switches to `--mode` although Ditto is installed in the other mode. It needs a terminal (switching is
  your decision). The models stay and are not downloaded again; only the server is made again, repackaged where
  possible: the bare-metal build into the image, or the image's build into bare metal after it passed its checks on
  this computer. Where that is not possible, the command says why and builds again. The server of the old mode is
  stopped.
- **Space first:** bare metal and Docker are two alternatives. Before the new mode is built next to the old one, the
  command estimates what it needs while it is built and what it keeps, and checks that against the free space of
  each disk involved (Ditto's runtime folder; Docker's image storage when Docker names a folder of this computer; the
  temporary folder where the image's build context is made). The estimates are shown. When it does not fit, nothing
  is built. You see the sizes and choose: free space yourself and run the command again, or delete the old mode
  first. For that the command lists every object of the old mode and asks once ("No" is the default); Ditto is
  unavailable until the new mode works, and the models stay. Deleting the old mode first is offered only when the new
  mode then fits: the command estimates it again without the old mode's build (a bare-metal build that is deleted
  cannot be repackaged) and counts the space the old mode's objects free. It asks only at a terminal; without one
  nothing is deleted or built. When the new mode then fails, the command says so and offers to make the old mode
  again.
- **The old mode goes completely:** once the new mode works, every object of the old mode is listed: its build
  folders (full path, folder name, build ID), Ditto's images and containers (name and ID), its entries in `mode.json`
  and `active.json`, and the log of the image builds, each with its size and what it is. One question deletes exactly
  that list for good, not into the trash ("No" is the default, no choice per item). Shared things stay: the models,
  the pinned source, the framework's builder images and a board's runtime builds. Without a terminal nothing is
  removed and the list is shown.
- **The model:** when the model of the chosen or recommended tier is not downloaded yet, its source, size and licence
  are shown first. It is downloaded after your yes, or with `-y` when its licence is permissive (Apache 2.0, MIT,
  BSD); any other licence is yours to accept with `llm-cli ditto models download`. Both modes use the same models
  folder.
- In the framework's own container build (`LCF_CONTAINER_BUILD=1`) Docker mode is not available.

| Option | Meaning |
|---|---|
| `--mode [auto\|bare-metal\|docker]` | `auto` (default): keep what is installed; when nothing is, bare metal, or Docker when bare metal is not possible. |
| `--force` | Switch to `--mode` (bare-metal or docker) after the space check; once the new mode works, every object of the old mode is deleted for good after your one yes. Needs a terminal. |
| `--placement [auto\|native\|container]` | Where a build runs, as for `install`. With Docker mode, `native` puts a native build into the image. |
| `--backend [...]` | GPU backend, as for `install`. |
| `--jobs INTEGER RANGE` | Parallel compile jobs of a build. |
| `--no-model` | Do not offer the model download. |
| `-y, --yes` | Do not ask before fetching the source or downloading a model under a permissive licence (size and licence are still shown). The build itself starts without a question, as the installers need it. Never removes anything. |

```bash
llm-cli ditto runtime ensure                              # installs it if it is not there
llm-cli ditto runtime ensure --mode docker --force        # switch to Docker
llm-cli ditto runtime ensure --mode bare-metal --force    # and back
```

In the GUI: box "Ditto's local server" in **Ditto > Advanced > Local Runtime...** and in **Ditto > Set up Ditto...**:
the mode (Automatic, Bare metal, In Docker), the build options and "Offer Ditto's model afterwards" (unticked:
`--no-model`). The button says Install... (nothing installed), Check and repair... (the installed mode: checked, and
installed again only when it cannot be used; with Automatic chosen it is `--mode auto`, which prefers bare metal when
nothing usable is left) or Switch... (`--force`). Before the pinned source is fetched, the GUI asks the command's
question ("No" by default). One runtime task runs at a time in the whole GUI.

#### ditto runtime import

```
llm-cli ditto runtime import FILE [-y]
```

Imports a `llama-server` build made with `ditto runtime export` on another machine of the same kind (same OS and
architecture, and a C library at least as new). The archive is unpacked safely (size limited first), every file is
checked against its manifest, the build ID against its plan, the plan against the build rules (no download option,
no subprocess support) and the commit against the pin. A build made with `-march=native` is refused when this CPU is
of another vendor or lacks a CPU feature of the CPU that built it (AVX-512, for example): it would stop with SIGILL at
the first computation. Then it shows where the build was made and asks before any of its programs runs; after that
the build is verified here like a local one and becomes the active build (a CPU build also the fallback). Import only
builds you made yourself.

| Option | Meaning |
|---|---|
| `-y, --yes` | Do not ask before running the imported programs for the check. |

In the GUI: **Ditto > Advanced > Local Runtime... > Import a build...** (file dialog; the question before its programs
run has "No" as the default).

#### ditto runtime export

```
llm-cli ditto runtime export FILE
```

Writes the self-built build in use to `FILE` (`.tar.gz`: its programs, `build.json` and `manifest.json`, no logs)
for `ditto runtime import` on another machine of the same kind. The prebuilt archive is never exported.

In the GUI: **Ditto > Advanced > Local Runtime... > Export the build...** (save dialog; `.tar.gz` is added when the name
has no such ending).

#### ditto runtime prune

```
llm-cli ditto runtime prune
```

Lists the old builds of Ditto's server with a number each: older self-built builds and installations of
the prebuilt archive of another llama.cpp version, each with its full path, size and what it is. Nothing is picked.
You type the numbers to delete, choose the trash (the default) or deleting for good, and confirm exactly those
(default no). It needs a terminal; without one it only lists them. The active build, the CPU fallback, the build a
running server was started from and the builds of your boards (`llm-cli device runtime build`, same build store) are
never listed, and a build that became one of them after the list was shown is kept. `runtime install` deletes
nothing: it says how many older builds it kept (before, it kept only the two newest).

In the GUI: **Ditto > Advanced > Local Runtime... > Remove older builds...** (the deletion dialog: full path, file name,
size and what each is; nothing ticked, "No" by default; trash or for good). **File > Trash...** restores what went to
the trash.

#### ditto runtime start

```
llm-cli ditto runtime start [--model TIER] [--ctx N] [--sleep-idle SECONDS]
```

Starts `llama-server` on 127.0.0.1 with a free port and a new API key in a private file, with a cleared environment
and none of the options the shared launch policy forbids. Only a build that passed its verification on this machine,
still matches its manifest and is of the pinned commit is started (the active build, else its CPU fallback), or the
prebuilt archive after `install --prebuilt`; a self-built build that cannot be used never falls back to the prebuilt
archive. The server keeps running after the command returns, until `llm-cli ditto runtime stop`. If the same model
already runs from the same build, it is reused.

| Option | Meaning |
|---|---|
| `--model TEXT` | Model tier (see `ditto models list`); remembered for later starts. `auto`: the recommendation for this machine. |
| `--ctx INTEGER RANGE` | Context length in tokens, 256 to 1048576. Default: computed from free memory, at most 32768. |
| `--sleep-idle INTEGER RANGE` | Unload the model after this many idle seconds (0 = never). Default: 600. |

The model must be downloaded first (`ditto models download`). Ditto uses the server as the provider `local`.

In the GUI: **Ditto > Advanced > Local Runtime... > Start** with Model (as before; "Recommended for this computer" is
`--model auto`; or a tier), Context length (automatic, or 256 and more) and "Unload the model when idle after" (the
default, or seconds; 0 = never). The window names the model chosen earlier.

#### ditto runtime stop

```
llm-cli ditto runtime stop
```

Stops the server started by the framework, including leftovers of a crash. Prints "Not running." if there is none.

```bash
llm-cli ditto runtime status
llm-cli ditto runtime install -y
llm-cli ditto models download -y
llm-cli ditto runtime start --model small --sleep-idle 0
llm-cli ditto runtime stop
```

In the GUI: **Ditto > Advanced > Local Runtime... > Stop**.

#### ditto runtime export-source

```
llm-cli ditto runtime export-source FILE [--mirror URL] [-y]
```

Writes the pinned llama.cpp source (the commit in `configs/llama_runtime.yml`, `llama_cpp.source`) as a git bundle
to `FILE`, plus `FILE.json` with the commit, the tag, the size and SHA256 of the bundle and the framework version.
Carry both files to a machine without internet access and import them there. If the source is not cached yet, it
is fetched first (about 40 MB to download, 215 MB on disk): by commit (by its tag only when the server refuses a
fetch by commit), and either way `git rev-parse HEAD` must give the pinned commit back. The verified tree is kept
read-only in `~/.llm-framework/runtime/llama.cpp/src/<commit>/`; later runs check that nothing in it was changed or
added (files git ignores included) and need no network. A relative `FILE` is relative to the current folder. Needs
`git`.

| Option | Meaning |
|---|---|
| `--mirror URL` | Fetch from this mirror instead of the pinned repository. The commit is checked the same way. |
| `-y, --yes` | Fetch without asking when the source is not cached yet. |

In the GUI: **Ditto > Advanced > Local Runtime... > Export the source...** with the optional field "Mirror"
(`--mirror`); the question before the source is fetched has "No" as the default.

#### ditto runtime import-source

```
llm-cli ditto runtime import-source FILE
```

Imports the pinned llama.cpp source from a bundle of `export-source` into
`~/.llm-framework/runtime/llama.cpp/src/<commit>/`. Git checks every object by its hash, and the checked-out commit
must be the pinned one, whoever made the bundle and with whichever git version. A bundle of another commit, a
bundle that does not match its `FILE.json` (size or SHA256) and a damaged bundle are refused. Needs `git` on the
air-gapped machine too.

```bash
# Online machine
llm-cli ditto runtime export-source llama.cpp-source.bundle -y
# Air-gapped machine (copy llama.cpp-source.bundle and llama.cpp-source.bundle.json first)
llm-cli ditto runtime import-source llama.cpp-source.bundle
```

In the GUI: **Ditto > Advanced > Local Runtime... > Import the source...** (file dialog).

### ditto models

#### ditto models list

```
llm-cli ditto models list
```

Lists the pinned models: tier, file, size, license, whether it is downloaded (and verified), and notes
("recommended", "chosen", "on request"; for a 2-bit tier "candidate to evaluate", "passed here", "usable here",
"failed here" or "not evaluated here", from the [measurement on this computer](#measurement-on-this-computer)). The
line under the table is the recommendation, or "No local model is recommended yet: ..." with the command to
evaluate the candidate.

In the GUI: **Ditto > Advanced > Local Models...** (the same list, with the recommendation for this computer and why).

#### ditto models download

```
llm-cli ditto models download [TIER] [-y]
```

Downloads a model at its pinned Hugging Face revision and checks size and sha256. Without `TIER` the model a plain
`ditto runtime start` loads: the tier chosen earlier with `runtime start --model` ("Chosen earlier with 'runtime start
--model': ..."), else the recommended tier for this machine ("Recommended: ..."; a 2-bit candidate is downloaded to be evaluated and
says so). Interrupted downloads resume.
In offline mode it refuses in plain words and names the Ditto models already on this computer, unless the
download address is in your own network (a local model mirror).

| Argument / option | Meaning |
|---|---|
| `TIER` | `small`, `small-q2`, `default`, `default-q2`, `large`, `large-iq2` or `granite`. |
| `-y, --yes` | Do not ask before downloading. |

```bash
llm-cli ditto models list
llm-cli ditto models download small-q2
```

In the GUI: **Ditto > Advanced > Local Models...** > **Download the recommended model...** (the recommendation the
window shows; the button is on once the list is read; **Download the chosen model...** when a tier was chosen earlier
for the local server), or select a tier and **Download selected...**; the question shows repo, file, licence, size and
folder ("No" is the default), the download runs in the background with progress and **Cancel** (the part downloaded so
far is kept for a resume).

### ditto web

```
llm-cli ditto web [status|use|search|setup]
```

Ditto's web search finds more than one source on the web for what it learns. A **hit** is a public https address, a title
and a short text from a stranger, never a page: to read a page, add it to the knowledge base (Deep Ingest). The question
goes through the privacy filter first, and a query that holds a path of this computer or a secret is refused and sent
nowhere. A site's no (robots.txt) is respected. The ways are yours to turn on, any number together (they run in
parallel, and the same page found twice is one hit):

- **searxng**: the search engine on this computer (no key). `ditto web setup` sets it up for you if you want it, in a folder of your own without Docker; you can also point `--address` at one you run yourself.
- **api**: search APIs with your own keys: Tavily, Exa, Bright Data (SERP API), Serper, SearchApi and Brave Search. A key
  goes into the secrets store (`llm-cli secrets set web_search_tavily_key`, and so on), never into a setting. Each
  provider states its own free allowance and price; look them up on its page.
- **html**: the HTML results of a search page, off until you turn it on.

Each hit says where it comes from: **vendor** (a listed manufacturer's website), **repository**, **forum** or
**other**. In offline mode only a search engine on this computer or in the own network is reached.

| Command | Meaning |
|---|---|
| `ditto web` / `status` | What is set: the ways, each provider with whether its key is saved (never the key), the address. `--json` for scripts. |
| `use` | Chooses what the search uses (yours alone; an AI app can read it, never change it): `--ways searxng,api,html` (or `off`), `--apis tavily,exa,brightdata,serper,searchapi,brave`, `--address URL`, `--zone ZONE` (Bright Data). Without an option it shows what is set. |
| `search QUERY` | Searches with every way that is on: `--count N` (1 to 20, default 10), `--json` for scripts. A way that fails is named with its reason; the others still answer. |
| `setup` | Sets up a search engine (SearXNG) for the web search, only after you said yes: it first says what it installs, what it runs with and how to remove it, and asks (No is the default; `--yes` is for scripts and the installer). `--way own` (the default) installs it in a folder of your own: about 200 MB, your own rights, **no Docker, no administrator rights, no WSL**, also on Windows. `--way container` is the opt-in of whoever wants Docker or Podman. Either way nothing runs in between: SearXNG **starts only while a search needs it** and stops right after, on this computer only (`127.0.0.1`). The settings file is the finished one of the framework (nothing to edit; an existing one is never overwritten), and the secret is made once for this computer. `--no-start` installs without checking that it answers; `--remove` removes it again (the Python folder and the container; the settings file and the secret stay). |

AI apps and Ditto reach the same search through the optional tool `web_search` (enable it in [`tools permissions`](#tools-permissions); you answer every search, and it can use only the ways you turned on). The question and the result are the same as `search` shows.

`ditto web setup --update` moves a search engine that is set up to the stand this version of the framework pins: for the
own Python folder it compares the commit recorded there with the pinned one and says what changes (both commits and a link
to what changed between them), then asks (No is the default; `--yes` answers it for scripts). It fetches the new copy into a
new folder beside the old one, starts it once to check that it answers, and only then switches to it and removes the old
one; when a step fails, the old copy stays as it was and keeps working. For the container it pulls the image again and the
container is made new from it at the next search. The settings file and the secret stay. It never takes a newer SearXNG
than this version of the framework pins (the pin moves with a framework release), and offline mode refuses it.
`--update` and `--remove` cannot be combined.

In the GUI: **Ditto > Web Search...** (the ways and providers as boxes, the keys, the address, **Set Up the Search Engine**,
**Update...**, **Remove...**, the choice between your own Python folder and a container, and a test search with its table;
setting up and updating ask first).

```bash
llm-cli ditto web setup
llm-cli ditto web setup --update
llm-cli ditto web use --ways searxng
llm-cli ditto web search "RK3588 NPU quantization"
```

### ditto cache

#### ditto cache show

```
llm-cli ditto cache [--json]
llm-cli ditto cache show [--json]
```

The memory budget of Ditto's local server, from the measured hardware of this computer: for the prompt cache in RAM
(`local_cache_ram_mib`, `--cache-ram`), the time the model stays loaded without requests (`local_cache_keep_minutes`)
and the KV-cache type (`local_kv_cache`) it shows your saved value (auto or a value), what auto stands for here, what
the next start uses, the soft cap and the hard limit, and why; then what the running server got. `--json` prints the
same as JSON. When the llama.cpp build has no flash attention, which a quantised KV cache needs, an automatic q8_0 or
q4_0 becomes f16 at the start, and both `ditto runtime start` and `ditto cache` say so in a yellow line; a q8_0 or q4_0
you set yourself is kept, and the start fails with a text that names `local_kv_cache` and f16.

#### ditto cache set

```
llm-cli ditto cache set NAME VALUE [--yes-over-cap]
```

| Argument / option | Meaning |
|---|---|
| `NAME` | `local_cache_ram_mib` (or `ram`), `local_cache_keep_minutes` (`keep`), `local_kv_cache` (`kv`), `local_cache_over_cap_ok` (`over-cap-ok`). |
| `VALUE` | `auto` or a whole number (MiB, minutes; `0` minutes keeps the model loaded); for the KV cache `auto`, `f16`, `q8_0` or `q4_0`; for `over-cap-ok` `true` or `false`. |
| `--yes-over-cap` | Set a value above this computer's soft cap without the question. |

A value above the hard limit (more memory than this computer has next to the model) is refused with exit code 2, as
is a value that is no number (there is no `-1` for "no limit"). Above the soft cap you get one warning and the
question "Set it anyway?" ("No" is the default), unless you passed `--yes-over-cap` or set `local_cache_over_cap_ok`.
Only the setting you name is saved; a running server takes it at its next start (it restarts once). An AI client may
only shorten `local_cache_keep_minutes` over MCP and never above the soft cap; `local_cache_ram_mib`,
`local_kv_cache`, `local_cache_over_cap_ok` and 0 minutes are yours alone (a number set by an AI would freeze a value
that may no longer fit this computer).

```bash
llm-cli ditto cache
llm-cli ditto cache set kv q8_0
llm-cli ditto cache set ram auto
```

In the GUI: the **Prompt cache** group in **Ditto > Advanced > Local Models...** and in the AI settings (fields, the
KV-cache choice and **Apply**; above the soft cap the same question).

---

## upstream

```
llm-cli upstream search|issue|pull|rules|fork
llm-cli upstream pr fork|push|open
```

Reads the issues and pull requests of the projects llmcf uses on GitHub, to see whether a problem is known or already
fixed upstream before it is solved again. Only the GitHub repositories of the manifest, and forks of them, are read (`search_knowledge` with
`scope` `projects`, or [The projects Ditto can look up](Features.md#the-projects-ditto-can-look-up)); a repository is
named as `owner/name`, its address or the manifest entry's name (`llama_cpp`). Reading writes nothing to GitHub and
stores nothing. Every text that comes back is a stranger's and is printed as plain text. `upstream pr` proposes a fix
upstream ([below](#upstream-pr)).

| Command | Meaning |
|---|---|
| `search QUERY` | Issues and pull requests that match: `--repository` (without it the three repositories the manifest ranks first for the question; the output names them), `--state all\|open\|closed`, `--kind both\|issue\|pr`, `--limit N` (1 to 20, default 10), `--json`. The question goes through the privacy filter first; a question with a path of this computer or a secret is refused and sent nowhere. GitHub takes at most 256 characters with the repositories. |
| `issue REPOSITORY NUMBER` | An issue's or a pull request's text and its first 30 comments. `--json`. |
| `pull REPOSITORY NUMBER` | A pull request's changed files, its commits and its diff (cut after 100,000 bytes, and it says so). `--json`. |
| `rules REPOSITORY` | The repository's contribution rules: `CONTRIBUTING.md` (in the root or in `.github/`), `AGENTS.md` and the pull-request template under its usual names; the ones missing are named. `--json`. |
| `fork REPOSITORY` | How a fork of one of these projects differs from it: the upstream commit it was made on with its tag and day, its own commits and the ones it is behind, how it lies to the version llmcf uses, and its changes (cut after 80,000 characters, and it says so). The fork is named as `owner/name` or by its address, `--branch` compares another branch than its default one. A repository that is no fork of a project of the manifest is refused. `--json`. |

Without a token GitHub's limits for anonymous reads apply (10 searches a minute, 60 other reads an hour); a token raises
them: `llm-cli secrets set github_token` (a fine-grained token with read-only access to public repositories is enough).
When GitHub asks to wait, the command says for how long, and no call is made before then. Offline mode refuses it.

AI apps and Ditto reach the same reading through the optional tool `search_upstream` (enable it in
[`tools permissions`](#tools-permissions); it asks you before each call, or you allow it for good there; for a fork it always asks).

In the GUI: **Ditto > Upstream Issues...** (the repository, the question, state, kind and the most hits; **Search**; a
hit chosen in the table sets the number for **Read Issue** and **Read Pull Request Diff**; **Read Contribution Rules**).

### upstream pr

Proposes a fix you made here to a project of the manifest, one step at a time. Each step prints the project's stance
on AI pull requests and everything it sends, whole, and asks first (No is the default); it needs a terminal and is
recorded in the audit log (`upstream_pr.fork`, `.push`, `.open`).

| Command | Meaning |
|---|---|
| `fork REPOSITORY` | Your fork of the repository (only its default branch), or the one you have. GitHub makes a new fork in the background: wait a minute before `push`. |
| `push REPOSITORY --base SHA --diff FILE --message TEXT --branch NAME` | The unified diff in `FILE` (`--- a/path`, `+++ b/path`, paths from the repository's root), applied to the files at the full upstream commit `SHA` and written as one commit on the new branch `NAME` of your fork, through GitHub's Git data API (no git, no clone). Everything is read and applied first; a diff that does not apply, a renamed, binary or linked file, a path outside the repository or a workflow file (`.github/workflows/`) is refused before anything is written, and an existing branch is never moved. At most 50 files and 200,000 characters. |
| `open REPOSITORY --branch NAME --title TEXT --body FILE` | The pull request from your branch, with its text from `FILE` (follow the project's pull-request template: `llm-cli upstream rules`); `--base-branch` (default: the repository's default branch). Refused while you have an open pull request in the repository: one at a time. |

`--assistant NAME` (each step) names the AI that wrote the change, for example the model Ditto used: the commit gets
`Assisted-by: NAME` (never `Co-authored-by:`, which a commit message may not hold), the pull request's text gets
"AI usage disclosure: YES" (unless it says so already) and ends with `_Written with NAME_`, and a project that refuses AI
pull requests is refused at once. Leave it out only for a change you wrote yourself.

The stance comes from the manifest (`ai_pull_requests` in `configs/project_sources.yml`, with its source): llama.cpp
accepts AI pull requests that are disclosed, whisper.cpp does not accept predominantly AI-written ones, Rockchip's
repositories say nothing (read their rules first). A step needs a classic GitHub token with `public_repo` (GitHub lets
only classic tokens write to public repositories you do not own): `llm-cli secrets set github_pr_token`, or a classic
token (`ghp_...`) in `github_token` serves both. Offline mode refuses it.

Ditto proposes a fix itself through the optional tool `upstream_pull_request` (enable it in
[`tools permissions`](#tools-permissions)): you confirm every call in the framework's own window, with the whole diff and
text; it is never allowed for good and never delegated. An AI app over MCP names its model in `assistant`.

In the GUI: **Ditto > Upstream Issues...**, tab **Propose a pull request** (the repository with its stance, **AI that
wrote the change** with Ditto's model filled in, **Fork**; the upstream commit, the new branch, the commit message and
the diff, pasted or from **Load Diff File...**, **Push**; the title, the branch to merge into and the text,
**Open Pull Request**).

---

## tools

The framework tools are what Ditto and MCP clients use: 16 read-only tools (`list_targets`,
`get_target_capabilities`, `list_build_requests`, `get_build_status`, `read_build_log`, `list_artifacts`,
`run_mojo_oracle`, `search_knowledge`, `list_knowledge_sources`, `read_knowledge_source`, `search_hf_models`,
`get_hf_model_info`, `list_local_files`, `get_status`, `get_job_status`, `list_devices`), 8 that change things on
this computer (`start_build`, `cancel_build`, `resolve_healing`, `cancel_job`, `propose_healing_fix`,
`download_hf_file`, `create_deploy_package`, `run_mojo_miracle`) and `deploy_to_device`, which reaches a device you
trusted (tier `external`: always asked). `run_doctor`, the 3.0.0 name of `run_mojo_oracle`, stays callable but is
not listed. `gui` reads and fills the open framework window (tier `local_write`; its reading
actions `read_form`, `wizard_state` and `show_window` are decided like read tools, and your setting for `gui` covers
all its actions; see [Features](Features.md)).

### tools list

```
llm-cli tools list [--caller ditto|mcp|expert]
```

Every tool with its tier (`read`, `local_write`), the current permission (`allow`, `ask`, `deny`) and a
description, followed by the tool's own default, the highest decision any setting can give it (`at most`), whether
it is new (not reviewed yet: it uses its own default until you review it) and whether a confirmation may offer a
standing approval. Without `--caller` it shows the shared permissions and names the callers that have their own.
The title says when the permissions are not set up yet.

In the GUI: **Tools > Tool Permissions (Ditto / MCP)...**: the column **Effective now** shows each tool's decision,
with its reason as the tooltip, and a note names the callers that have their own permissions; **Whose permissions**
shows Ditto's, the local MCP clients' or the archive's expert's (`--caller`).

### tools permissions

```
llm-cli tools permissions [--caller ditto|mcp|expert | --token NAME] [--reset]
```

Asks the same three questions as [`ditto setup`](#ditto-setup) and saves the answers. Permissions for single tools
set in the GUI are kept. It first lists every tool with its own default, the highest decision any setting can give
it (`at most`), whether it is new since the last review and whether a confirmation may offer a standing approval;
saving counts every listed tool as reviewed. The GUI dialog shows the same facts.

It needs a person at a terminal, with and without `--reset` (as does `ditto setup`): piped answers are refused with
exit code 2. Every save is audited with actor `cli` and the old and new decisions before it takes effect, and is
refused (exit code 1, nothing changed) when the audit entry cannot be written or when the permissions were saved
elsewhere (the GUI, another terminal) while you answered. A permission file that is damaged, edited by hand or not
signed (one saved by 3.0.0, too) denies every tool until you run this again; the questions then start from "deny".

| Option | Meaning |
|---|---|
| `--caller ditto\|mcp\|expert` | Set the permissions of one caller (Ditto, local MCP clients over stdio, or the expert of Ditto's archive for its web searches) instead of the shared ones. A caller's first permissions start from the shared ones, including the settings for single tools. |
| `--token TEXT` | Set the permissions of this [named MCP token](#mcp-token) instead (not together with `--caller`). Needs a terminal; a token linked to Ditto is asked first whether it should get its own. It lists the same tool facts for that token. Audited with actor `cli`. |
| `--reset` | Back to the recommended defaults (the setup asks again next time). With `--caller`: that caller uses the shared permissions again. With `--token`: back to read only. |

In the GUI: **Tools > Tool Permissions (Ditto / MCP)...** (the same facts per tool, saved with actor `gui`):
**Whose permissions** for `--caller`, **Reset to recommended defaults...** for `--reset`, **Use the shared permissions
again...** for `--reset --caller`, and in the "MCP tokens" section **Permissions...** for `--token` and **Back to read
only...** for `--reset --token` (the token is a new token again, not one with hand-set Allow/Deny). Each reset lists
what changes and asks first ("No" is the default); a change saved elsewhere while you read it is refused. The column
**Ask in the framework** is `--confirm-in-framework`, the list of standing approvals `--grants`, and **Revoke selected
standing approval** `--revoke-grant`.

### tools audit

```
llm-cli tools audit [--limit N] [--details] [--verify] [--archive] [--summary]
```

Shows the most recent tool calls: time, who called (in words: Ditto, all local stdio clients, the MCP token
'<name>', or you in the CLI or GUI, with the client's name as it reported itself), the tool by its title (and the
name the AI wrote when that was a spelling variant), the decision, whether a person confirmed it, the outcome, the
reason code and how the person was asked with their answer (for example `elicitation: declined`).

| Option | Meaning |
|---|---|
| `--limit INTEGER` | Number of entries (default 30). |
| `--details` | Also show what the fool-proof layer repaired (kind and field), the duration, the SHA-256 and size of the result, links to earlier entries and the session hash. |
| `--verify` | Check the chain instead: changed or removed entries, and removal of the newest entries (anchor file). Exit code 0 if intact, otherwise 1. |
| `--summary` | Counts per caller instead: calls, refusals, and the reports that a task cannot be done (`report_cannot_do`) by how the framework checked them: confirmed, contradicted, premature, unchecked. |
| `--archive` | Move the log and its anchor aside (kept as `audit.db.<UTC time>` and `audit.db.<UTC time>.anchor` in the personal folder) and start a new log with the next tool call. Use it when `--verify` or `llm-cli mojo` reports a problem with the log. If the log cannot be moved (for example because it is busy), the command exits with code 1; close the GUI and AI clients and try again. |

```bash
llm-cli tools audit --limit 100
llm-cli tools audit --verify
llm-cli tools audit --summary
llm-cli tools audit --archive
```

In the GUI: **Security > Audit Log...**: the same rows page by page (**Entries per page**, **Newer**, **Older**),
**Details** for `--details`, **Check integrity** for `--verify` (the result in plain words), **Archive...** for
`--archive` (asks first; the old log stays next to the new one) and the tab **Summary per caller** for `--summary`.
The check, the archive and the summary run in the background.

### tools approvals

```
llm-cli tools approvals [list]
llm-cli tools approvals show ID
llm-cli tools approvals approve ID
llm-cli tools approvals decline ID
```

Calls of AI clients that could not ask you themselves (the client has no form elicitation, the question is longer
than 4,000 characters, or you set the tool with `tools permissions --confirm-in-framework TOOL`). `list` (also
without a subcommand) shows each waiting call with its id, tool, caller class, the client's self-reported name and
the time left; `show` prints the full question; `approve` and `decline` show it again and ask "Approve this call?"
or "Decline this call?" before anything is decided. On approval the framework runs the call for the client, under
the client's caller; the client reads the result with `get_job_status`. Every subcommand needs a terminal (exit code
2 otherwise); a decision is refused (exit code 1) when the approval has expired (15 minutes), was already decided,
its client's session has ended, its question changed meanwhile, or the audit log cannot record the decision. On a
headless machine, such as the Docker image, run it in a terminal there (`docker exec -it <container> llm-cli tools
approvals`). The GUI shows the same calls under **Tools > Pending Approvals...**.

In the GUI: **Tools > Pending Approvals...** (**Approve once**, **Approve and do not ask again...** for `--always`
with its scope and duration, **Decline**).

`approve ID --always [--width this|any] [--duration revoke|30d|24h]` approves the call and saves a standing
approval ("do not ask again") within the scope the framework offered for it, after showing the scope and the
warning; `list` marks the calls where it is offered and the requests a client's dialog sent ("asks to stop
asking"), which are approved only with a scope. `--always` is refused while a GUI session of the framework runs:
use its approval window. For all local stdio clients together only `--width this` and `--duration 30d` or `24h`
exist.

| Option of `tools permissions` | Meaning |
|---|---|
| `--confirm-in-framework TOOL` | Always put this tool's questions to you in the framework (the approval window or this command), never in the AI client's own dialog. Repeatable; with `--caller` for one caller. Needs a terminal; audited. |
| `--confirm-anywhere TOOL` | Undo `--confirm-in-framework` for this tool. |
| `--grants` | List the standing approvals of every caller: what each covers, its state (active, expired, lapsed, outdated), when and how it was created, its uses and last use (from the audit log) and its expiry. |
| `--revoke-grant ID` | Revoke one standing approval at once (needs a terminal; audited). `--reset` clears them all, `--reset --caller` those of that caller; revoking a token removes its own. |

### tools folders

```
llm-cli tools folders list
llm-cli tools folders add PATH --label LABEL [--kind model|dataset|any]
llm-cli tools folders remove LABEL
```

The folders whose model and dataset files Ditto and MCP clients may use. They never name a path; they name a file
as `<label>:<relative path>`, for example `models:qwen2.5-0.5b-instruct` or `mymodels:llama/model.gguf`. The models
folder (`models`, setting `models_dir`) and the datasets folder (`datasets`, setting `datasets_dir`) are always
there; `add` lets them use another folder under a label you choose (lowercase letters, digits, `-` and `_`).

- `add` and `remove` need a terminal (piped answers are refused), and `add` shows the folder and asks first:
  files in it can be mounted into builds that run community or AI-written code, and can reach AI clients through
  build logs.
- `add` refuses `/`, your home folder itself, a folder that contains the framework's per-user folder, and a folder
  inside or containing a denied folder (keys, credentials, the Hugging Face token, system folders; the list is in
  [Features](Features.md#mcp-server)). The Hugging Face cache's `hub` subfolder may be added
  (`~/.cache/huggingface/hub`, where `hf download` stores models); the token files next to it stay denied. The same
  limits hold for `models_dir` and `datasets_dir`: if either setting points at `/`, your home folder or a folder
  holding the per-user folder, `list` marks the label as not usable.
- The folder's real path is recorded, and it is the one `add` showed you: if a link points elsewhere while you are
  asked, nothing is added. If it changes later, `list` marks it as not usable and AI clients are refused until you
  run `add` with the same label again.
- Each change is written to the audit log (actor `cli`; `gui` for the same list in the GUI under Tools > Folders
  the AI May Use...); an addition that cannot be recorded does not happen. The list is stored in
  `~/.llm-framework/ai_folders.json`, readable only by you.

```bash
llm-cli tools folders add ~/llm-models --label mymodels --kind model
llm-cli tools folders add ~/.cache/huggingface/hub --label hub
llm-cli tools folders list
llm-cli tools folders remove mymodels
```

In the GUI: **Tools > Folders the AI May Use...**: **Add folder...** asks for the folder, its label and what it holds
(`--kind`: model files, dataset files or any), then shows the same warning; **Remove** for `remove`.

### tools sets

```
llm-cli tools sets list [--json]
llm-cli tools sets show SET [--json]
llm-cli tools sets create NAME [--tool TOOL]... [--from SET] [--title TEXT] [--description TEXT] [--window WINDOW]...
llm-cli tools sets edit NAME [--add TOOL]... [--remove TOOL]... [--title TEXT] [--description TEXT] [--window WINDOW]... [--no-windows]
llm-cli tools sets delete NAME
```

A tool set is a named list of tools. An AI app connected over MCP lists only the tools of its set that its
permissions list: a set narrows what the app sees and never allows a tool. A call to a tool outside the set is
refused (`not_supported`), and the answer names the sets that have it. `get_status` and `report_cannot_do` are in
every set. Ditto keeps every tool.

The framework's sets are in `configs/tool_sets.yml` and cannot be changed: `all` (the default), `compact` (the 40
core tools; for Cursor, which takes at most 40 tools over all its servers), `wizard` (the module wizard), `upstream`
(the projects' issues and pull requests) and `board` (boards and devices). Your own sets are in `tool_sets.yml` in your
per-user folder. Which set applies: a named token's own choice (`mcp token set`), else the launch line's
(`mcp serve --tool-set`), else `all`. A set that no longer exists leaves only `get_status` and `report_cannot_do`.

A set may name windows (`--window module_wizard`): a client that follows the open window lists that set while you
have one of them open. The framework's window then writes the open window into `gui_window.json` in your per-user
folder; the server announces the change with `notifications/tools/list_changed`. Apps that act on it (Claude Code)
see it at once, every other app at its next start.

`create`, `edit` and `delete` need a person at a terminal and are audited (`tool_set.create`, `tool_set.edit`,
`tool_set.delete`). `delete` names the tokens that chose the set and asks first. No tool changes a set or a choice.

```bash
llm-cli tools sets list
llm-cli tools sets create mine --from wizard --tool search_upstream
llm-cli mcp token set laptop --tool-set mine --follow-window
```

`get_status` warns when an app lists more than 40 tools and names `compact`; 40 is not a limit of the framework.

In the GUI: **Ditto > Tool Sets...** opens the tab **Tool sets** on the Ditto page of the settings (next to the tool
permissions); it shows the sets (kind, title, tools, windows, the tokens that chose each) with **New set...**, **Edit...** and
**Delete...**, and the box "Which set an AI app lists" (token, **Tool set**, **Follow the window I have open**,
**Apply**). The token lists show each token's set.

### tools crawl-notice

```
llm-cli tools crawl-notice
```

Shows the one-time Deep Ingest notice (what the crawler reads, which opt-outs it honours, that the knowledge stays on
this computer) and asks whether you have read it. AI clients and Ditto can ask to crawl documentation sites
(`crawl_docs_site`) only after a person read it, here or in the GUI's Deep Ingest; no tool can acknowledge it. It
needs a terminal (piped answers are refused); the acknowledgement is stored with `via: cli` in
`~/.llm-framework/crawl_notice.json` and written to the audit log (actor `cli`). When the notice is already read, it
is shown and nothing changes; after its text changes it must be read again.

In the GUI: **Tools > Deep Ingest Notice...** shows the notice at any time; while it is still needed it asks you to
confirm that you read it ("No" is the default) and records it with `via: gui` (actor `gui`). The module wizard's Deep
Ingest shows it before the first crawl, also while the knowledge base is switched off.

---

## agents

External ACP agents you pick, run with this framework's tools ([Features](Features.md#acp-agents-you-pick)). Every
command that changes something is yours alone: an AI can never add, sign in or start an agent.

| Command | What it does |
|---|---|
| `agents list [--json]` | Your agents: name, distribution, version, where it came from, whether it needs the internet, the variables of its keys |
| `agents search [TEXT] [--refresh] [--json]` | Search the ACP registry as fetched last; `--refresh` fetches it now (HTTPS, refused in offline mode) |
| `agents add ID [--kind npx\|uvx\|binary]` | Add a registry agent after it shows name, description, distribution, licence, the exact command, the download and its checksum and you say yes ("No" is the default); npx and uvx only with an exact version, a binary only with the registry's checksum |
| `agents add --command PATH --name NAME [--arg A]... [--local] [--key VAR]...` | Add your own program (`--local`: it works without the internet and may start in offline mode; `--key`: a variable its key goes into) |
| `agents login NAME [--method ID]` | Sign in with the agent's own sign-in: its browser login, its login command in this terminal, or keys asked hidden and stored in the credential vault |
| `agents login NAME --key VAR` | Store one key for the agent (asked hidden, twice); it goes only to that agent, as `VAR` |
| `agents remove NAME...` | Remove agents after the full list of their folders and entries ("No" is the default); their keys leave the vault |
| `agents run NAME` | Chat with the agent in this terminal: its text and thoughts as they come, tool calls with status, the plan; its permission questions are asked here (allow once or reject, "No" default); Ctrl+C stops its turn, an empty line ends |

The agent runs in its own folder under the framework home with a clean environment (the system basics and its own
keys) and gets the framework's MCP server (`llm-cli mcp serve`) as its only tools. Step by step, with the messages
you may meet: [Editors and agents: setup guide](Editors_and_Agents.md#c-agents-in-the-frameworks-own-window).

---

## mcp

### mcp serve

```
llm-cli mcp serve [--transport stdio|http] [--host HOST] [--port PORT] [--container] [--tool-set SET] [--follow-window]
```

Runs the MCP server. Normally the AI client starts it for you (see `mcp config`). stdout carries the protocol;
logs go to stderr. If the tool permissions are not set up yet, read-only tools work and everything else asks (when
the client cannot ask, the question waits in the framework: see [tools approvals](#tools-approvals)).

While the framework window (the GUI) is open, the tool `gui` reaches its forms through a private bridge that only
your account can use: the client reads and fills them like Ditto, and each field it fills is marked with
its MCP token's name or with the name the client gives itself. When no framework window is open, `gui` answers with
the blocker `gui_not_open` ("Open the framework window."). Nothing needs to be set up for this.

| Option | Meaning |
|---|---|
| `--transport [stdio\|http]` | `stdio` (default): started by the client. `http`: local Streamable HTTP with a named token per client. |
| `--host TEXT` | HTTP only; loopback addresses only (default `127.0.0.1`; also `::1`, `localhost`). |
| `--port INTEGER` | HTTP only (default 8765). |
| `--container` | HTTP inside a container only (Docker, Podman): binds the container's interfaces instead of loopback; refused outside a container. Publish the port to the host's loopback only (`-p 127.0.0.1:8765:8765`); the named token, the `Host` and the `Origin` checks apply as without it. |
| `--tool-set SET` | The [tool set](#tools-sets) the clients of this server list (default `all`). A named token's own set wins. A set that does not exist stops the server before it starts. |
| `--follow-window` | While you have a framework window open that a set names (the module wizard: `wizard`), the clients list that window's set; when it closes, their own again. |

With `--transport http` the server listens on `http://<host>:<port>/mcp`, and every request needs
`Authorization: Bearer <token>` with a [named token](#mcp-token); the server does not start before one exists, and
no token is accepted (nor does the server start) while other users can read or change the token file or it belongs
to another user. Requests with an `Origin` header (web pages, CORS preflights) are refused,
the `Host` header must be `127.0.0.1`, `localhost` or `[::1]` with the server's port, and the server keeps at most
8 sessions, at most 4 of them per token (so one client cannot lock the others out; beyond that a new session is
refused with status 503), closes a session after 10 minutes without a request, and takes at most 1 MiB per request.
It ignores `X-Forwarded-For` and `X-Forwarded-Proto` (no local program can claim another address) and writes no
access log.
A request that is still open (a wait, an event stream) is closed as soon as its token is revoked or rotated, and so
are that token's sessions (a session belongs to the token value that opened it; after `rotate` the client opens a
new one). The old shared token file `mcp_http_token` is no longer accepted.

Over stdio, the environment variable `LCF_MCP_TOKEN` in the client's server entry makes the client the caller of
that named token (`mcp:<name>`, with the token's permissions) instead of the shared caller `mcp`. `llm-cli` takes it
out of its environment before any command runs, whatever the command (no command and no child process inherits it),
and hands it only to `mcp serve`, which exits with code 2 if the value is not a valid token; a running server stops
answering when its token is revoked or rotated.

```bash
llm-cli mcp serve --transport http --port 8765
```

In the GUI: **Security > AI App Connections (MCP)...**, box "Local HTTP server": **Address**, **Port** and **Container
binding** (`--container`), **Start server** and **Stop server**. The GUI runs this command as its own child process,
refuses what the command refuses before it starts it, shows the address, the state and the server's output, and asks
before the framework closes while the server still serves ("No" keeps the framework open; "Yes" stops the server as
Ctrl+C would, after 15 seconds at once). The stdio transport is started by the AI app itself.

### mcp config

```
llm-cli mcp config [--write claude-desktop] [--tool-set SET] [--follow-window]
```

Prints how to connect Claude Code (a `claude mcp add ...` command), Claude Desktop (JSON for its configuration
file), VS Code (JSON for `.vscode/mcp.json`), Zed (JSON for `context_servers` in its `settings.json`; Zed may pass
the server on to the ACP agents it runs, see the [setup guide](Editors_and_Agents.md)) and Cursor (JSON for
`.cursor/mcp.json`, with the tool set `compact`), with the Python and folder of
this installation. Run it with the
framework's own Python so the printed command uses it. The command starts Python with `-P`, so nothing is imported
from the folder the client starts the server in. On Windows the command line is quoted so that cmd and PowerShell
both keep it as it is; if a path contains `%`, `!`, `$`, a backtick or a double quote, only the JSON is shown.

| Option | Meaning |
|---|---|
| `--tool-set SET` | Puts `--tool-set SET` into every launch line (also the one `--write` writes). The Cursor entry uses `compact` unless you name another set: Cursor takes at most 40 tools over all its servers. |
| `--follow-window` | Puts `--follow-window` into every launch line. |
| `--write [claude-desktop]` | Add the server to Claude Desktop's configuration (the path is shown in the output; on Linux `XDG_CONFIG_HOME` is honoured). Other entries are kept and a backup (`.bak`) is written. If the file cannot be written, the command prints the reason and exits with code 1. Restart Claude Desktop afterwards. |

```bash
llm-cli mcp config
llm-cli mcp config --write claude-desktop
```

You sign in to these clients with your own account or key; the framework never sees it.

In the GUI: **Security > AI App Connections (MCP)...** shows the five entries, each with a **Copy** button, and the
path of Claude Desktop's configuration file. **Tool set of these entries** and **Follow the window I have open**
(`--tool-set`, `--follow-window`) change every entry, **Write to Claude Desktop...** and the HTTP server started there. **Write to Claude Desktop...** (`--write claude-desktop`) shows the file,
whether it exists, the change, the entries that are kept and the backup, asks first ("No" is the default) and writes
exactly that; a file changed in the meantime is not overwritten.

### mcp token

```
llm-cli mcp token add NAME [--policy-from CALLER | --link ditto]
llm-cli mcp token list
llm-cli mcp token set NAME [--tool-set SET] [--follow-window | --no-follow-window]
llm-cli mcp token rotate NAME
llm-cli mcp token revoke NAME
```

Named tokens, one per client that connects over HTTP or over stdio with `LCF_MCP_TOKEN`. A token is shown once,
when it is created or rotated; the framework keeps only its SHA-256 in `~/.llm-framework/mcp_tokens.json` (mode
0600). Its name (1-32 lower-case letters, digits and hyphens) is the caller `mcp:<name>` in the audit log, and it has
its own permissions. `add`, `rotate` and `revoke` need a person at a terminal (`add` and `rotate` also print only to
a terminal) and are audited with actor `cli`, without the token. No tool can create, list, change or read tokens. The
GUI does the same in Tools > Tool Permissions (Ditto / MCP), section "MCP tokens" (audited with actor `gui`).

| Command / option | Meaning |
|---|---|
| `add NAME` | Creates a token that can only read, until you allow more with `tools permissions --token NAME`. |
| `--policy-from CALLER` | Starts with a copy of another caller's permissions: `mcp` (local stdio clients), `ditto`, or a token name; `mcp:NAME` always names a token, also one called `mcp` or `ditto`. Later changes of the source do not apply. |
| `--link ditto` | Uses Ditto's permissions by reference, for a client that should have exactly Ditto's permissions: a change to Ditto's permissions applies at once. |
| `list` | Names, audit actors, permissions, tool set, creation and rotation time; never a token or its hash. |
| `set NAME --tool-set SET` | The [tool set](#tools-sets) this token's client lists (`all`: the launch line's set, else every tool). Needs a person at a terminal; audited as `mcp_token.tool_set`. |
| `--follow-window` / `--no-follow-window` | Whether the client lists the set of the framework window you have open (off by default). A launch line's `--follow-window` applies to its tokens too. |
| `rotate NAME` | A new token for the same name and permissions; the old one stops working at once. |
| `revoke NAME` | Deletes the token, its permissions and its standing approvals after a question; its client loses access at once. |

```bash
llm-cli mcp token add laptop                          # read only
llm-cli tools permissions --token laptop              # allow more
llm-cli mcp token add helper --link ditto             # exactly Ditto's permissions
claude mcp add --transport http llm-cross-compiler http://127.0.0.1:8765/mcp --header "Authorization: Bearer <token>"
```

In the GUI: **Security > AI App Connections (MCP)...** and **Tools > Tool Permissions (Ditto / MCP)...**, section "MCP
tokens": **Add...** (read only, a copy of the local stdio clients', Ditto's or another token's own permissions, or
Ditto's by reference), **Rotate**, **Revoke** (the token, its permissions and its standing approvals, after a question
that counts them), **Back to read only...** and **Permissions...**. A token is shown once, right after it is made or
rotated; the list shows names only.

---

## acp

Ditto as an agent of editors that speak the Agent Client Protocol (ACP), such as Zed, JetBrains IDEs, Android Studio,
Neovim or Emacs. The editor starts `llm-cli acp` itself and talks to Ditto over stdin and stdout (version 1). This is an
additional way in: Ditto's chat in the GUI and with `ditto ask` stays as it is. Experimental, like Ditto; the notice is
the first message of every editor session.

```
llm-cli acp [--login]
llm-cli acp config [--json]
llm-cli acp servers list [--json]
llm-cli acp servers enable|disable SERVER
```

| Command / option | Meaning |
|---|---|
| `acp` | Run the agent (the editor does this; stdout carries only the protocol, logs go to stderr). Ditto answers with the AI provider of your AI settings; every tool call runs within your tool permissions and is recorded in the audit log with the channel `acp`. |
| `acp --login` | Sign Ditto in: asks which provider and runs `ditto login` for it. The editor runs this when it offers "Sign Ditto in" (shown while Ditto has no provider set up). Needs a terminal. |
| `acp config` | Print the command line and the `agent_servers` entries for the editor (Zed's `settings.json`, with `"type": "custom"`; a JetBrains IDE's `acp.json`), with the Python and folder of this installation and `-P`, like `mcp config`. `--json`: only the JetBrains entry. |
| `acp servers list` | The MCP servers editors passed to Ditto: name, transport, what would run (secrets redacted, environment variable names only), the editor (as it names itself), last seen, enabled or not. `--json` for scripts. |
| `acp servers enable` / `disable` | Your consent for one entry (by its ID or a name only one entry has). This version connects to no editor MCP server either way: their tools would bypass the framework's permissions and audit log. |

What the editor gets:

- **Permission requests** offer only "allow once" and "reject", with the framework's own question; "do not ask
  again" exists only in the framework's approval window. A deletion or a tool set to "confirm in the framework" is
  never asked in the editor, and a question the editor does not answer (an error, no answer within 10 minutes) waits
  as a pending approval in the framework (`tools approvals`).
- **Folders**: the editor's project folders reach the model only as labels (`project`, `project-2`, ...), every path
  in a prompt as `label:relative/path` or its file name.
- **Progress**: each tool call shows in the editor while it runs; a build Ditto started shows its progress and the
  four build stages. Cancel in the editor ends the turn; nothing more is started.
- **Provider and model** can be chosen per session in the editor; the saved AI settings stay as they are.
- **Slash commands**: `/status`, `/targets`, `/builds`, `/mojo`.
- The editor's file and terminal services are never used.

```bash
llm-cli acp config
llm-cli acp servers list
llm-cli acp servers enable 0123456789abcdef
```

In the GUI: **File > Settings...**, page **Ditto in editors**: the command and the two entries, each with a **Copy**
button, and the recorded editor MCP servers with a consent box each. The sign-in is **Security > Sign-in
Overview...**. Step by step for Zed, JetBrains IDEs and Android Studio: [Editors and agents: setup
guide](Editors_and_Agents.md#b-ditto-as-the-editors-agent).

---

## secrets

API keys and tokens are stored encrypted in the credential vault `secrets.store` in your personal state folder
(`~/.llm-framework`, or `LLM_FRAMEWORK_HOME`). The vault is never placed inside a git working copy. Its key is in
your operating system's keyring by default. Without a usable keyring, commands that need the framework stop with
exit code 5 and list the choices; choose another protection with
[`llm-cli ditto auth storage --use`](#ditto-auth-storage), with the setting `secret_storage` in `config.yml`, or
with the environment variable `LLM_SECRET_STORAGE` for one run:

| `secret_storage` | Where the vault key comes from |
|---|---|
| `keyring` | The operating system's keyring (default). |
| `helper` | The command in the setting `secret_helper`, e.g. `pass show llmcc/vault-key`, run without a shell. |
| `passphrase` | A passphrase asked once per start (at least 8 characters), never read from a file or a variable. |
| `insecure` | A key file next to the vault: **not encrypted at rest**. |
| `ephemeral` | Memory only, nothing is saved (for CI). |

### secrets set

```
llm-cli secrets set KEY [--with-token] [--password TEXT]
```

Stores a secret under the name `KEY`. The value is asked twice without echo, or read from stdin with `--with-token`;
both keep it out of your shell history. Ditto's provider keys are better stored with [`llm-cli ditto login`](#ditto-login),
which also checks them.

| Option | Meaning |
|---|---|
| `--with-token` | Read the value from stdin, e.g. `printf %s "$HF_TOKEN" \| llm-cli secrets set hf_token --with-token`. |
| `--password TEXT` | Deprecated: the value ends up in your shell history and the process list. |

Names the framework uses:

| Name | Used for |
|---|---|
| `cred/anthropic/api_key`, `cred/openai/api_key`, `cred/google/api_key`, `cred/deepseek/api_key`, `cred/openrouter/api_key`, `cred/custom/api_key` | Ditto's providers (better: `llm-cli ditto login <provider>`) |
| `hf_token` | Gated Hugging Face models in builds, and the Hugging Face tools of AI clients (`get_hf_model_info`, `download_hf_file`): read inside the framework only, never passed to an AI; without it they send no token at all (never one from `HF_TOKEN` or the Hugging Face home folder) |
| `qdrant_api_key` | A remote Qdrant server for the knowledge base (setting `qdrant_url`) |
| `community_signing_key`, `community_age_identity` | Your keys for community packs, created on first use by [`llm-cli zoo`](#zoo-keys) or the GUI's community export and import; do not set them by hand |
| `github_token` | Optional: GitHub's higher limits for reading the upstream projects' issues and pull requests ([`llm-cli upstream`](#upstream), the tool `search_upstream`); a fine-grained token with read-only access to public repositories is enough |
| `github_pr_token` | Optional: a classic GitHub token with `public_repo` for a pull request upstream ([`llm-cli upstream pr`](#upstream-pr), the tool `upstream_pull_request`); reading uses it too when no `github_token` is stored, and a classic token in `github_token` serves both |

```bash
llm-cli secrets set hf_token
printf %s "$GITHUB_TOKEN" | llm-cli secrets set github_token --with-token
```

In the GUI: **Security > Secrets...**, **Set a secret**: a name from the list (`hf_token`, `qdrant_api_key`, the
community pack keys) or any other name, the value twice in masked fields, **Store**. In the ephemeral storage the
window says that nothing was saved.

### secrets list

```
llm-cli secrets list
```

Lists the stored names, never the values. Ditto's provider keys are listed as `cred/<provider>/<method>`,
for example `cred/anthropic/api_key`.

In the GUI: **Security > Secrets...** (the known and the stored names, each with "stored" or "not stored" and what
it is for; never a value).

### secrets move

```
llm-cli secrets move
```

Moves your vault (tokens, API keys, sign-ins, your pack keys) into the store service `llmcf-store`
([decision](DESIGN.md#decision-round-160)). It is offered where the service is set up and answers, your vault did not
move yet, can be opened and is kept on disk (not `ephemeral`); otherwise it says why not. It says how many secrets move,
then asks ("No" is the default). Every secret is handed over with the hosts the framework sends it to, and written and
read back in the service; only then does it count as moved. Meanwhile your own vault is held: a change by another
framework program waits and is then made in the service. A value that cannot be read, or one that reads back
differently, stops the move, and your own vault is used as before (exit code 1).

After the move no program of your account reads a value back: the service puts your keys into the requests itself and
sends each only to its hosts. Programs that were already running (the GUI, the MCP server) use the service from then on
without a new start. Last the command offers the deletion plan of the old vault ("No" is the default; later with
[`secrets delete-old`](#secrets-delete-old)). Without a terminal nothing is asked and nothing moves.

**At start, by itself:** as with [`knowledge move`](#knowledge-move): the first `llm-cli` command at a terminal asks,
and the GUI opens the window when it starts, until you answer no; your no is kept in `secrets_move_offer.json` in your
state folder. A move that failed, or Ctrl+C at a question, is no answer. `mcp`, `acp`, Ditto, scripts and output piped
into another program never begin it.

In the GUI: **Security > Secrets... > Move into llmcf-store...** (shown while the move is offered).

```bash
llm-cli secrets move
```

### secrets delete-old

```
llm-cli secrets delete-old
```

After the move, the deletion plan of the old vault in your own folder: the vault file `secrets.store`, the key file next
to it (protection `insecure`) and its record of uses `secrets-audit.log`. You choose the items, and the trash or deletion
for good; exactly that is deleted, and it is written to the audit log first. When the vault file is deleted for good, its
key in the operating system's keyring goes too; while the file is in the trash the key stays, so a restored vault still
opens. `auth.json` (which accounts you signed in with, never a secret) stays, because it is still in use. Exit code 1
when something could not be deleted.

In the GUI: **Security > Secrets... > Delete the old vault...** (shown after the move while an old vault is there).

```bash
llm-cli secrets delete-old
```

---

## module

New hardware targets. The full guide: [Module_Developer_Guide.md](Module_Developer_Guide.md).

### module create

```
llm-cli module create [--name TEXT] [--arch aarch64|x86_64|armv7l|riscv64] [--sdk TEXT] [--probe FILE]
                      [--description TEXT] [--base-image IMAGE] [--packages TEXT] [--cpu-flags TEXT]
                      [--cmake-flags TEXT] [--setup-commands FILE] [--quantization-logic FILE]
                      [--knowledge-root URL]... [--formats FILE] [--set FORMAT.PATH=VALUE]... [--ask-values]
                      [--edit]
```

Creates a new target with the values of the module wizard, as options; what is not given is asked: name,
architecture and SDK, then base Docker image (default `debian:bookworm-slim`), description, system packages (default
`build-essential, cmake, git`) and CPU flags. With `--probe`, name, architecture and SDK are proposed from the probe
as in the wizard and not asked. Every value is checked before files are written, the finished folder must pass the
target validators ([Module Developer Guide](Module_Developer_Guide.md#91-what-the-validators-check)), and an existing
target is never overwritten. The target is marked untested until a run on its board proves it.

| Option | Meaning |
|---|---|
| `--name TEXT` | Name of the new target. With `--probe`: default the probe's board name, else its SoC or CPU, made unique among the targets. |
| `--arch [aarch64\|x86_64\|armv7l\|riscv64]` | CPU architecture. With `--probe`: default the probe's. |
| `--sdk TEXT` | Special SDK, e.g. `CUDA`, `RKNN` (default `None`; with `--probe`: from the probe's accelerators). |
| `--probe FILE` | Hardware probe of the target (the profile [`scan --device`](#scan) writes). It is stored in the probe store as with [`scan --import`](#scan) and the wizard (the command prints its probe id), its SoC becomes the target's board (so the probe finds the target), and the `runtime:` block of the new `target.yml` is the build recipe's plan for the board's llama.cpp runtime from it; a file that is not a probe profile is refused before anything is written. |
| `--description TEXT` | Description of the target. |
| `--base-image IMAGE` | Base image of the build image. |
| `--packages TEXT` | System packages, separated by commas or spaces. |
| `--cpu-flags TEXT` | GCC flags for the board package's cross build (the config stage); the plan from the board's probe comes after them and wins where it decides. |
| `--cmake-flags TEXT` | CMake options of llama.cpp for the same cross build, under the same rule. |
| `--setup-commands FILE` | Commands the source stage runs once before converting (as the unprivileged build user, without network). |
| `--quantization-logic FILE` | The bash `case` branches of the convert stage (`modules/convert_module.sh`). |
| `--knowledge-root URL` | Attach the knowledge base's pages crawled from this address (privacy scrub applied); repeatable. Only these pages are attached. |
| `--formats FILE` | The module's output formats, the general template's variables ([Module Developer Guide](Module_Developer_Guide.md#38-the-general-template-formats-as-variables)): a YAML or JSON list whose entries are a preset name (`gguf`, `rknn`, `rkllm`) or a format's values (its vendor converter with its arguments, the input formats, the output extension, the quantization types, the runtime libraries with their versions and whether they may be passed on, the board paths, its `sdk:` needs, the vendor files that may not be passed on). Every value is checked like the other fields. Without it the module builds GGUF. |
| `--set FORMAT.PATH=VALUE` | Set one value of an output format by its path ([`module fields`](#module-fields) lists them), e.g. `hef.converter.command=/opt/vendor/bin/conv`, `hef.quantizations=int8,int16` or a row of a table, `hef.runtime_libraries.0.version=4.20.0`; a new FORMAT id adds a format. Repeatable, applied after `--formats`. A path the template does not have is refused. |
| `--ask-values` | Ask for each value of each output format at the terminal, with its explanation and the current value as the default (Enter keeps it, `-` clears it); the format's checks run after its last value, and a failing one offers to go through its values again. Without a terminal the command refuses. |
| `--edit` | The wizard's "edit all files" step: the module is made in a private scratch folder, its stage modules, `target.yml` and Dockerfile open in `$EDITOR` one after the other, the diff is shown and the checks run again ([`module edit`](#module-edit)); a failing check offers to open the files again, and the module goes into the targets folder only when every check passes and you say yes. Otherwise nothing is written. |

The target is written to the configured targets folder (setting `targets_dir`; a relative path is relative to the
installation, not the current folder). Its `target.yml` has a `capabilities:` block (support level `community`) with
the probe's board (or, without a probe, the module name) as the only board and GGUF as the only format; add your real
boards and formats there. The build is the four stage modules (`source_module.sh`, `config_module.sh`,
`convert_module.sh`, `target_module.sh`), which the framework's stage runner (`orchestrator/runtime_layer/runner.sh`)
runs in order; a `modules/build.sh` of a target is not used. The command's next steps name the convert and target
stages, where a new target fills in its conversion and quantization
([Module Developer Guide](Module_Developer_Guide.md#6-the-build-stages)), and how to share it
([`zoo export`](#zoo-export)).

In the GUI: **Tools > Create Hardware Module...**: name, architecture, SDK and **Description** on the hardware page,
base image and packages on the Docker page, CPU and CMake flags, quantization logic and setup commands on the flags
page, the knowledge attachment and the community export on the last page; the standard import on the first page reads
a probe file (`--probe`). The output formats on the flags page are a form per value generated from the template's schema (`--set`, `--ask-values`): a tab per format, each field with its explanation as its tooltip, the required ones marked with `*`, the reason of a failing check under its field, and beside each field Ditto's proposed value with its source and confidence; **YAML (advanced)** shows the same values as YAML (`--formats`), and **Ditto: Propose the Values** asks Ditto for them from the imported probe ([`module propose-values`](#module-propose-values)). The last page is the "edit all files" step (`--edit`): the module is made there, not saved
yet, its files listed with their diff; **Finish** runs the checks again, refuses with the reasons while one fails, and
then saves the module. After **Finish** the new target is checked as with `targets validate`.

### module generate-ai

```
llm-cli module generate-ai PROBE_FILE [--provider TEXT] [--model TEXT] [--formats-out FILE]
```

Ditto proposes a target module from a hardware probe file (`target_hardware_config.txt`, see [scan](#scan)). The
whole proposal is printed as JSON, hidden and control characters shown as `\u` escapes; only after you confirm is the
module created (checked again by the module generator) in the configured targets folder. Ditto uses the provider's stored sign-in
([`llm-cli ditto login`](#ditto-login)); the command never asks for a key itself. `module generate-ai` attaches no pages
from the knowledge base; `module create --knowledge-root` and the last page of the GUI wizard do. When the probe file
is a probe profile, the module's `runtime:` block is planned from it; the proposal's CPU and CMake flags go into the
config stage for the board package's cross build, where the plan from the board's probe wins. Ditto is experimental: before the first run at a
terminal the notice on Ditto goes to stderr once ([ditto](#ditto)).

| Option | Meaning |
|---|---|
| `--provider TEXT` | Provider for this run, e.g. `anthropic`, `openai`, `ollama`. Default: AI settings. |
| `--model TEXT` | Model for this run. Default: AI settings. |
| `--dependencies FILE` | What the module's SDK and toolchain need, as data (see [module deps](#module-deps)): a YAML or JSON list of entries with a name, a pinned version, a kind (`system_package`, `pip_package`, `vendor_file`, `base_image`, `board_driver`), an origin, the source of the statement (`excerpt:N`, `probe:KEY` or `template`; none is a named gap), a download address, the wheel's sha256 for a pip package (or a vendor file's own), for a vendor file its licence address and optionally where the build image gets it, a check (a program and its arguments) and whether the licence lets it be passed on. A system package becomes a pinned apt package and a pip package a hash-checked wheel of the module's build image; a vendor file waits for your own licence acceptance; a driver of the board is only listed. |
| `--formats-out FILE` | Write Ditto's proposal of the output formats' values to this YAML file, for review and `module create --formats FILE --ask-values`. |

When the probe names an accelerator of its own (an NPU or a GPU), Ditto also proposes the values of its output format(s), one value at a time, from the probe and the crawled vendor documentation (as [`module propose-values`](#module-propose-values)); the proposal is printed per value with its source and confidence. The module is made with it only when it is complete (no gap, every check passed) and you say yes; otherwise the module builds GGUF and the draft is yours to fill.

```bash
llm-cli scan
llm-cli module generate-ai target_hardware_config.txt --provider local
```

In the GUI: **Tools > Create Hardware Module...**, first page: **AI Auto-Discovery (Ditto)**, with provider and model
**for this analysis only** (`--provider`, `--model`; the saved AI settings stay unchanged). The base image is pinned
to its digest before you see the proposal, and the module is saved through the same function as this command, with the
same refusals.

### module fields

```
llm-cli module fields [--json]
```

The variables of an output format of the general template, generated from its schema: each path (records by index,
`runtime_libraries.N.version`) with its kind (a word, a list of words, a choice, ticks, a table), its choices, whether
it is required and its explanation. These are the fields of the wizard's form, of `--ask-values` and of `--set`.
`--json` gives them to scripts.

### module propose-values

```
llm-cli module propose-values PROBE_FILE [--provider TEXT] [--model TEXT] [--out FILE] [--json]
```

Ditto proposes the values of the output format(s) a board's accelerator needs, one value at a time, from the hardware
probe and the excerpts of the crawled vendor documentation the knowledge base retrieves for it ([Deep
Ingest](#knowledge)): each value with its reason, its source (the page's address, a key of the probe, or the template
itself) and its confidence. The framework checks the answer before you see it: a value whose source is no excerpt
Ditto was given and no key of the probe is left empty and named as a gap (a value is read, never guessed), a value for
a path the template does not have or with a dangerous command is refused, and every value goes through the template's
checks, each reason named at its field. An entry of Ditto's archive is a source too, for the format's own values only
(never the probe's key names or the board's paths); a value that rests on an entry that is not confirmed is asked
before it is used when you run the command yourself: `use` (the entry stays unconfirmed), `confirm` (you checked its
sources: the entry is confirmed, then used), `expert` (while an expert is usable: [`ditto archive
ask-expert`](#ditto-archive) for this entry, then the question again with the entry as you accepted it) or `skip` (the
default: the field stays empty). When the entry has a variant that applies to this hardware, the question comes also for
a confirmed entry: it shows each variant with its reason and state, and `variant1` (`variant2` ...) takes that value
instead. With `--json` or without a person at the command the value keeps waiting and is listed. The result is a draft, never a module: `--out FILE` writes its formats as
YAML for `module create --formats FILE --ask-values`, `--json` prints it whole for scripts (saved to a file, `module
create --formats` takes that file too: each proposed format as its values).

| Option | Meaning |
|---|---|
| `--provider TEXT`, `--model TEXT` | Provider and model for this run. Default: AI settings. |
| `--out FILE` | Write the proposed formats as YAML to this file. |
| `--json` | The proposal as JSON: per format its values, each proposed value with reason, source and confidence, the gaps and the checks. |

```bash
llm-cli module propose-values target_hardware_config.txt --out formats.yml
llm-cli module create --probe target_hardware_config.txt --formats formats.yml --ask-values
```

In the GUI: **Tools > Create Hardware Module...**, flags page, **Ditto: Propose the Values**; Ditto's AI analysis on
the first page proposes them by itself when the probe names an accelerator.

### module propose-dependencies

```
llm-cli module propose-dependencies PROBE_FILE [--provider TEXT] [--model TEXT] [--out FILE] [--json]
```

Ditto proposes the entries of what a board's SDK and toolchain need (see [module deps](#module-deps)), from the hardware
probe and the excerpts of the crawled vendor documentation the knowledge base retrieves for it: each entry with its
reason, its source (the page's address or a key of the probe) and its confidence. The framework checks the answer before
you see it: an entry is read, never guessed. An entry whose source is no excerpt Ditto was given and no key of the probe
is not made, and neither is one whose name or version the cited source does not say, or a pip package whose sha256 the
excerpt does not print; each is named as a gap. An entry with a dangerous command is refused, and every entry goes
through the schema (a pip package needs its sha256, a check is a program that only looks), each reason named. The result
is a draft, never a module and never an install: `--out FILE` writes the entries as YAML, each under a comment with its
source, confidence and reason, for `module create --dependencies FILE`; `--json` prints it whole for scripts.

| Option | Meaning |
|---|---|
| `--provider TEXT`, `--model TEXT` | Provider and model for this run. Default: AI settings. |
| `--out FILE` | Write the proposed entries as YAML to this file. |
| `--json` | The proposal as JSON: the entries with reason, source and confidence, the gaps and the checks. |

```bash
llm-cli module propose-dependencies target_hardware_config.txt --out dependencies.yml
llm-cli module create --probe target_hardware_config.txt --dependencies dependencies.yml
```

In the GUI: **Tools > Create Hardware Module...**, flags page, **Ditto: Propose Dependencies** fills the field
"Dependencies of the SDK and toolchain".

### module edit

```
llm-cli module edit TARGET [--file FILE]... [--apply DIFF_FILE] [--variables FILE] [--set FORMAT.PATH=VALUE]...
                    [--ask-values] [--patch FILE]... [--remove-patch NAME]...
                    [--fork KEY] [--fork-value VALUE]
```

The "edit all files" step for a target of the targets folder (by id or folder name), the place where a module is
repaired by hand. It lists the four stage modules, the slot modules that `target.yml` names in its `stages:` block,
`target.yml`, every Dockerfile and the module's
[patches of llama.cpp](Module_Developer_Guide.md#2-folder-layout); never the framework's stage runner, nor a runner file a target ships
(`modules/build.sh`, `stage_user.sh`), the helper scripts or the crawled knowledge. Each file opens in `$EDITOR`; then
the diff against the saved files is shown, and the checks of a target folder run again on a copy with your changes
([`validate_target_folder`](Module_Developer_Guide.md#91-what-the-validators-check): the shell deny patterns, the
template placeholders, the pinned images, the slots, `bash -n`). While a check fails nothing is saved, with the
reasons; an edit may not drop the marks `untested` and `provenance` of `target.yml`. Only your yes writes the files
(no answer, no terminal: nothing is written).

| Option | Meaning |
|---|---|
| `--file FILE` | Open only this file of the step (e.g. `modules/config_module.sh`, `target.yml`, `Dockerfile`); repeatable. Default: every file, unless `--apply` is given. |
| `--apply DIFF_FILE` | Apply a unified diff first (an AI's proposal, or one written by hand), all or nothing; it is shown and checked like any edit and saved only on your yes. A diff that adds, deletes or renames a file, or touches the runner, is refused; only a patch in `modules/patches/` may be added or deleted by one. |
| `--patch FILE` | Add a patch of llama.cpp to the module (`modules/patches/NAME.patch`, the name made from the file's; one of the same name is replaced); repeatable. A build applies it to its copy of the llama.cpp source and makes the board's `llama-cli` and `llama-server` from it. |
| `--remove-patch NAME` | Take a patch out of the module; repeatable. |
| `--fork KEY` | Take over the fork of llama.cpp a variant of this key in Ditto's archive comes from (`llm-cli ditto archive show`). The framework reads the fork and llama.cpp from GitHub and brings the fork's changes to the llama.cpp version llmcf builds; Ditto writes only the lines both changed. The result is a patch as with `--patch`, shown as a diff with the files Ditto wrote in, and saved only on your yes. The fork is taken over whole, or you read why not. After a completed build with a board package the archive marks the variant as working with that version; how the programs run on the board, the build does not say. |
| `--fork-value VALUE` | With `--fork`: which variant, by its value, when several of the key come from a fork. |
| `--variables FILE` | For a module made from the general template: change its template variables (its output formats, YAML or JSON) first; the files that hold them (`target.yml`'s `template_variables` and capabilities, the block of `config_module.sh`) are made anew from the template, shown as their diff and checked like any edit. A format that would need a file the module does not have is refused (make the module again). Without `--file`, `--apply` or `--variables`, the variables open first in `$EDITOR`, then the files. |
| `--set FORMAT.PATH=VALUE` | Change one value of the module's output formats, as in `module create --set`; repeatable. The files that hold the variables are made anew and shown as their diff. |
| `--ask-values` | Ask for each value of the module's output formats at the terminal, the current value as the default, instead of opening them as YAML. |

```bash
llm-cli module edit my_board --file modules/config_module.sh
llm-cli module edit my_board --apply proposal.diff
```

In the GUI: **Build > Targets...**, select the target, **Edit Files...**: the same files with their diff, **Run the
Checks**, **Apply a Diff...** (`--apply`), **Add llama.cpp Patch...** and **Remove Patch**
(`--patch`, `--remove-patch`), **Take Over a Fork...** (`--fork`) and **Save**, which is refused with the reasons while a check fails. An AI
app or Ditto may propose a change there through the GUI tools, as a diff in the field "proposal": it is applied in the
window, marked and listed with an Undo, and only your **Save** writes it. The template variables are the same form per value as in the wizard (with **YAML (advanced)**); **Apply the Variables** makes the files anew.

### module deps

```
llm-cli module deps TARGET [--in-image IMAGE]
```

What a module's SDK and toolchain need, and whether it is there: the entries of the module's `target.yml`
(`template_variables.dependencies`), each one **there**, **missing**, **waiting for your yes** (a vendor file under its
own licence: fetch it with `llm-cli vendor fetch`; it is **there** once the file is in your vendor store, which keeps it only after your own yes to its licence), **on the board** (a driver or firmware, left to the pre-flight
check, never installed) or **no check given**; an entry without a source is marked as a gap. Each check is a program
and its arguments, started without a shell, and the program is one that only looks (`dpkg`, `dpkg-query`, `pkg-config`,
`test`, `ls`, `stat`, `which`, `ldconfig`, `modinfo`, `lsmod`, `pip`, `pip3`). Nothing is installed here: a system
package is a pinned apt package and a pip package a hash-checked wheel (`--no-deps --require-hashes`, so every package
of a tree is an entry of its own) in the Dockerfile of the module's build image, which a build installs, never your
computer. The exit code is 1 when an entry is missing or waits, 2 when the list is not valid.

| Option | Meaning |
|---|---|
| `--in-image IMAGE` | Asks each check inside this build image (`docker run --rm --network none`), so what the image has is what the build sees. Without it the checks run on this computer. |

In the GUI: the module wizard's field "Dependencies of the SDK and toolchain" (the flags page) makes the list, and the
box "Dependencies of this module" in the edit step (the wizard's last page and **Build > Targets... > Edit Files...**)
shows it with **Check**.

### module local

```
llm-cli module local list TARGET [--reveal]
llm-cli module local set TARGET NAME [--stdin]
llm-cli module local remove TARGET [NAME] [--yes]
```

The values a module keeps private to this computer: a path on a network drive, an internal domain, a key file, a
password. The module holds `${LOCAL_NAME}`; the value lives in your own file `modules_env/<target>.env` of your state
folder (mode 0600, never in a module folder, in `.gitignore`), and a build hands it to the stages. `module create` and
the wizard move such values there by themselves (see [module create](#module-create)); these commands show and change
them. The framework's AI tools see the names only.

| Command / option | Meaning |
|---|---|
| `list TARGET` | The names of the target's values; the values show as `(hidden)`. |
| `list --reveal` | Shows the values too: they are private to this computer, and only you see this terminal. |
| `set TARGET NAME` | Sets or changes one value. `NAME` is `LOCAL_` and capital letters, digits or `_` (exit code 2 otherwise). The value is asked hidden. There is no option that takes it as an argument: the shell would keep it in its history. |
| `set --stdin` | Reads the value from one line of standard input, for scripts. |
| `remove TARGET NAME` | Removes one value (exit code 1 when the target has none of that name). |
| `remove TARGET` | Removes all values of the target after asking (No is the default; without a terminal and without `--yes` nothing is removed, exit code 1). A module that still holds `${LOCAL_NAME}` of a removed value stops at it in its next build (the stage modules run with `set -u`: "unbound variable"). |
| `remove --yes` | Without a `NAME`: removes all values without asking, for scripts. |

In the GUI the same is the box "Private values of this module" in the edit step (the wizard's last page and Build >
Targets... > Edit Files...): Add a Value..., Change the Value..., Show the Value and Remove the Value (asked first).

### module delete

```
llm-cli module delete TARGET
```

Deletes a module of your own: the exact list first (its folder with its size, and the file of its private values with
their number, never a name or a value), then, at a terminal, the choice between the trash (`llm-cli trash restore` brings
back the folder and the values) and deleting for good, and "Delete exactly N items?" with No as the default. Without a
terminal nothing is deleted (exit code 1). The audit log records it first. Only a module of your own targets folder:
a target the framework ships, a module installed from a pack (it leaves by uninstalling the pack) and a module that a
running build of this program uses are refused with the reason (exit code 1). No AI tool deletes a module. The records
and files of builds stay. Afterwards the target registry is read again.

In the GUI: **Build > Targets...**, select the module, **Delete Module...** (enabled for your own modules only): the same list
in the deletion window, the same choice, the same result.

### module repair

```
llm-cli module repair TARGET [--propose] [--apply DIFF_FILE] [--variables FILE] [--file FILE]... [--retry]
```

Repairs a generated module after a failed build. A build of a module that is not shipped marks it: **tested** when its
target stage passed (the board package was made), **needs rework** when it failed in the module's own part (building
its image from its Dockerfile, or its stage modules) and the pattern library does not trace the log to this computer (a
full disk, the container engine's permission, the network, memory). The state is kept in `.lcf-module-test.json`
beside `target.yml`, never in `target.yml` itself, so a recorded result changes nothing a build, a recipe or a pack
check compares; it holds the newest failed build's log (its last 400 lines, secrets redacted) and the history of
results and repairs. `metadata.untested` in `target.yml` stays until a run on the board.

The command shows the state, the failed build with its error and the end of its log, and a repair proposal that waits
(from Ditto, the pattern library or an AI app). The repair runs through the same step as [`module edit`](#module-edit):
the waiting proposal (or your diff) is applied to the files, the files open in `$EDITOR`, the diff is shown and the
checks run again, and only your yes writes the files. The module then stays untested until a build passes, and the
command prints the `llm-cli build start` line that builds the failed build's settings again.

| Option | Meaning |
|---|---|
| `--propose` | Ask the self-healing analysis for a repair from the error log first: the pattern library, then, for a module made from the general template, Ditto's proposal of changed values of its template variables (the log and the module's current values; each changed value with its source and confidence, made into the diff of the files by the edit step's own path), else Ditto (the log cleaned, scrubbed and wrapped as untrusted text; the module's files as untrusted text). A known cause gives a step for you as text (nothing is run); Ditto's answer is a unified diff of the module's files, refused when it does not fit them or names a dangerous command. Needs the framework (and an AI provider for Ditto). |
| `--apply DIFF_FILE` | Apply a unified diff first instead of the waiting proposal, as in `module edit --apply`. |
| `--variables FILE` | Repair by changed template variables instead, as in `module edit --variables`. An AI app proposes the same with `propose_healing_fix` and its field `module_variables` (the changed formats as YAML), which becomes the waiting diff of the files. |
| `--file FILE` | Open this file of the step in `$EDITOR`; repeatable. Without `--propose`, `--apply` or a waiting proposal every file opens. |
| `--retry` | After the repair is saved, start the failed build again with its settings (model, format, quantization, board), after a yes. |

```bash
llm-cli module repair my_board --propose
llm-cli module repair my_board --apply fix.diff --retry
```

In the GUI: **Build > Targets...** shows the column **Build test**; **Edit Files...** on a module that needs rework
shows the failed build's error and log above the files, applies a waiting proposal (marked in the diff, **Undo the
Proposal**), offers **Propose a Repair from the Log** (`--propose`) and, after **Save**, asks to start the failed
build again in the Builder (`--retry`). The Builder shows the state as the tooltip of each target, writes it into the
build log when a build ends, and after a failed build of a module offers to open its files with the error. An AI app
reads the state in `list_targets` and `get_target_capabilities` (`build_test`; with `module_files` also the module's
files and the failed log) and proposes a repair with `propose_healing_fix` and its field `module_diff`; the proposal
waits for you here, and no AI saves it.

## vendor

Vendor files that may not be passed on (an SDK's wheel, a compiler, a runtime library), as a target's output formats
name them in their template variables (`vendor_files`: the vendor's download page, the file name, its sha256 when the
vendor publishes one, the licence's address, and `dest`, where the build image takes it). The framework never ships
such a file and never puts it into a module, a pack, a package, a preload or a bundle: you fetch it under your own
licence acceptance, and it is kept in your own vendor store (the state folder's `vendor-files/`, by its sha256). A
build stages each file with a `dest` from there into its build image, checked again by its sha256; a missing one stops
the build before anything is built and names `vendor fetch` as the next step. The build's preload lists such files as
not carried. An AI reads the facts (`get_target_capabilities`: `vendor_files`) and never accepts a licence or fetches
such a file.

### vendor list

```
llm-cli vendor list TARGET [--json]
```

The vendor files the target names: what each is for, whether it is for the build image or the board, whether its
licence is accepted and whether it is in your vendor store.

### vendor fetch

```
llm-cli vendor fetch TARGET NAME [--file FILE]
```

Shows the file's facts and its whole licence text (from the target folder's `licences/` when the target ships it,
else read from the licence address; offline, or without a text, nothing can be accepted), then asks whether you read
it and accept it yourself. Your yes at the terminal is the acceptance; it is recorded with the channel, your account,
the time and the sha256 of the text you were shown, and a changed text is asked again. There is no option that skips
the question, and without a terminal the command refuses. Then: with `--file`, the file you downloaded is taken in;
for a file the target marks as public and direct (pinned by sha256 and size), the framework downloads it after another
yes; otherwise the command names the vendor's download page and the `vendor add` line.

### vendor add

```
llm-cli vendor add TARGET NAME FILE
```

Gives the file you downloaded, after its licence was accepted: its sha256 must be the one the target names (a mismatch
is refused and nothing is kept); when the vendor publishes none, you are shown the file's own and confirm it at a
terminal, and later builds check that sha256.

```bash
llm-cli vendor fetch my_npu_board vendor_sdk-1.0-py3-none-any.whl
llm-cli vendor add my_npu_board vendor_sdk-1.0-py3-none-any.whl ~/Downloads/vendor_sdk-1.0-py3-none-any.whl
```

In the GUI: **Build > Targets...**, select the target, **Vendor Files...**: the files with their state; **Show the
Licence and Fetch...** shows the whole text, and **Accept** stays off until you tick that you read and accept it
yourself; then **Open the Download Page**, **Add the File...** (checked by its sha256), or **Download It Now** for a
direct file.

---

## scan

```
llm-cli scan [--output TEXT] [--json] [--script]
llm-cli scan --device HOST --user TEXT [--port N] [--password [VALUE] | --password-stdin]
             [--trust-fingerprint TEXT] [--label TEXT]
             [--output TEXT] [--json]
llm-cli scan --import FILE [--label TEXT]
llm-cli scan --kit FOLDER [--no-pair]
```

Runs the hardware probe and keeps its result, the hardware profile (schema 2, described in the
[Module Developer Guide](Module_Developer_Guide.md#11-the-hardware-probe-file)). A build is planned for the machine
that runs the model, so the probe runs on that machine.

- **This computer** (default): the Python probe `scripts/hardware_probe.py` runs inside the CLI. The profile is
  written to the file given with `--output` and stored as this computer's profile
  (`~/.llm-framework/hardware/local.txt`, without volatile values such as free RAM). If the Python probe cannot run,
  the CLI says why and runs the fallback script instead; `--script` uses the script directly
  (`scripts/hardware_probe.sh` with `sh` on Linux, so hosts without bash such as Alpine or BusyBox work too;
  `scripts/hardware_probe.ps1` on Windows).
- **A board over SSH** (`--device`): the first connection shows the board's SSH host key fingerprint and asks you to
  confirm it, as `deploy run` does (`--trust-fingerprint` confirms it without asking); a password is used once to
  install the framework's SSH key and is not stored. The CLI then sends `hardware_probe.py` to `python3 -I` when the
  board has Python 3.8 or newer, otherwise `hardware_probe.sh` to `sh` (any POSIX shell, also BusyBox). The script
  travels over the SSH channel, so nothing is installed on the board and nothing is left there. The result is checked
  like any probe file from outside, written to `--output` and stored under the board's ID
  (`~/.llm-framework/hardware/devices/<id>.txt`; the ID comes from the board's host key) with your label and its
  address. The SSH user becomes the board's deploy user for [`device runtime deploy`](#device) when none is set
  (never root). Where the board has root for it, the scan with a password asks whether the framework gets its own
  account `llmcf-deploy` there ("No" is the default); after a yes it shows that account's new password once and
  signs in as it from then on, also when you still name your own account with `--user`. `deploy run` asks the same.
- **What it prints**: a short summary of the profile (system, CPU, GPU, NPU, Hailo) and, since probe 3.3.0, an
  `Access:` line: the SSH server (OpenSSH or Dropbear) and its version, sudo (without a password, asks for one, absent,
  or the probe ran as root), the ssh-keygen version and whether it can check signatures, the init system, the package
  manager and the installed packages that provide Dropbear (asked from the package manager without root, such as
  `dropbear, dropbear-bin, dropbear-run`). The Builder tab's scan shows the same line; an older probe file has none.
- **A board's probe file** (`--import FILE`): a `target_hardware_config.txt` you copied from a board (written there
  by `scripts/hardware_probe.sh` or `llm-cli scan`) is checked like any probe file from outside, stored under a new
  random ID with your label (default: the board model in the file) and the CLI prints that **probe id** and the
  target that matches it (by the SoC as a board of a target, then by the SoC's or NPU's vendor, within the same
  architecture). An older schema-1 file is converted; what the schema does not know, the host name among it, is
  dropped. AI clients and Ditto name a board's probe only by this id (`get_hardware_probe`, the `add_board`
  prompt); no tool reads a probe from a path.

On this computer the probe runs without a terminal: the fallback script gets its input from `/dev/null`,
`NON_INTERACTIVE=true` and its own working folder (`~/.llm-framework/hardware/work`, never the current folder), and a
probe that takes longer than 120 seconds is stopped. The same service runs the probe for the MCP tool
`probe_local_hardware`.

The probes never ask, install or ask for administrator rights. Exit code 1 if the probe fails or its file cannot be
read, 2 for wrong options.

| Option | Meaning |
|---|---|
| `--output TEXT` | File the profile is written to, relative to the current folder (default `target_hardware_config.txt`); its folder is created. With `--script` the CLI passes it to the script (`hardware_probe.sh --output FILE`, `hardware_probe.ps1 -OutputFile FILE`). |
| `--json` | Write the JSON view (the same keys and values as one object) instead of `KEY=VALUE` lines. |
| `--script` | Use the fallback script instead of the Python probe (this computer only). |
| `--device HOST` | Probe this board over SSH (host name or IP address) instead of this computer. |
| `--user TEXT` | SSH user on the board (needed with `--device`). |
| `--port N` | SSH port of the board (default 22). |
| `--password`, `--password-stdin` | Only for the first connection: used once to install the framework's SSH key, never stored. As for [deploy run](#deploy-run): without a value asked with hidden input (also when you give nothing on a terminal), or one line from a pipe; `--password VALUE` is deprecated and warns. |
| `--trust-fingerprint TEXT` | Trust a new board without asking if its host key has this SHA256 fingerprint. |
| `--label TEXT` | Your name for the board in the profile store (with `--device` or `--import`). |
| `--import FILE` | Store a board's probe file in the probe store and print its probe id (not together with `--device`). A probe kit's pairing in the file is completed: the board's host key is pinned and the probe is stored under the board's ID; a file of another framework, an expired or a used one is refused with the reason, the hardware data is stored anyway. |
| `--kit FOLDER` | Write the probe kit for a board into FOLDER: the three probes, a README and, unless `--no-pair`, the folder `llmcf-pairing` (the framework's public key, its signer file and a one-time number, valid 24 hours for one board). Run the probe there once with sudo to pair the board; without sudo it only reads the hardware. A folder that already holds a README.txt or probe of yours (not an earlier kit's) is refused with their names; nothing is written over. |
| `--no-pair` | With `--kit`: no pairing (the kit only reads the hardware). |

When the board's network drops during `--device` (a board with Wi-Fi only, for example), the scan waits up to
300 s for the board and says so once (`Waiting for the board at ... (Ctrl+C)`); Ctrl+C ends the command at once,
and no profile is stored. A board that does not answer again ends the scan with what that means and the next step, as
`deploy run` says it.

A machine without network access runs a probe by hand, and you import its file
([README](../README.md#probing-the-boards-hardware)).

In the GUI: Builder tab > **Scan / Import...**: **Scan Local Host** (the Python probe, stored as this computer's
profile, as `llm-cli scan` does), **Scan Local Host with the Fallback Script** (`--script`), **Scan Local Host and
Save the Profile As...** (`--output`; a `.json` file gets the JSON view of `--json`), **Scan Local Host with the
Fallback Script and Save the Profile As...** (`--script --output`), **Remote Scan via SSH...**
(`--device` with **Port** and **Name** for `--port` and `--label`; the same remote probe, so boards with `/tmp`
mounted `noexec` work, and the board is added to the trusted devices as by the CLI) and **Import from File
(USB/Disk)...** (`--import`; asks for the board's name, `--label`). The host key and every probe run in the
background; the log on the right shows the result, its notes and where the profile was stored.

```bash
llm-cli scan                                        # this computer, stored as "local"
llm-cli scan --device 192.0.2.10 --user dietpi --label "ZERO 3W" --output zero3w.txt
llm-cli scan --import zero3w.txt --label "ZERO 3W"   # a probe file copied from a board
llm-cli scan --kit /media/stick/probe-kit             # the kit for a board, pairing on
```

---

## device

The boards you probed with `scan --device`, and the self-built llama.cpp runtime on them
([Features](Features.md#runtime-on-the-board-self-built-llamacpp)). `DEVICE` is a board's ID (or its first 4 or
more characters), its label or its stored address, as `device list` shows them. The build needs Docker on your PC;
the board needs SSH, `tar`, `gzip` and `sha256sum` (BusyBox has them), and an unprivileged user.

```
llm-cli device list [--json]
llm-cli device settings DEVICE [--install user|systemd] [--user NAME] [--port N] [--model PATH] [--confirm-sudo]
                               [--kv-cache auto|f16|q8_0|q4_0] [--clock-from-pc yes|no]
                               [--server-account engine|person] [--device-groups yes|no]
llm-cli device clock DEVICE [--set [--yes]]
llm-cli device accounts show DEVICE [--read]
llm-cli device accounts password DEVICE
llm-cli device accounts change-password DEVICE [--own]
llm-cli device accounts remove DEVICE deploy|engine|models [--user NAME]
llm-cli device ssh show DEVICE
llm-cli device ssh switch DEVICE [--to openssh|dropbear] [--user NAME]
llm-cli device ssh use DEVICE
llm-cli device package show DEVICE [--bundle BUNDLE]... [--read]
llm-cli device package install DEVICE [PACKAGE]... [--bundle BUNDLE] [--yes]
llm-cli device package preload write DEVICE [PACKAGE]... [--bundle BUNDLE] --out FOLDER
                                     [--distribution debian|ubuntu|raspbian] [--release CODENAME] [--arch ARCH]
                                     [--archive raspberrypi|armbian]...
llm-cli device package preload take DEVICE FILE [--bundle BUNDLE] [--on-board]
llm-cli device runtime plan DEVICE [--json]
llm-cli device runtime build DEVICE [--jobs N] [--mirror URL] [--yes]
llm-cli device runtime deploy DEVICE [--user NAME] [--password [VALUE] | --password-stdin] [--bench-model PATH]
                              [--allow-untrusted-model] [--server-account engine|person] [--device-groups yes|no]
llm-cli device runtime verify DEVICE [--user NAME] [--bench-model PATH] [--allow-untrusted-model]
llm-cli device runtime status DEVICE [--json]
llm-cli device runtime prune DEVICE [--on-device]
```

### device list

The stored boards: ID, label, address, system (OS, version, architecture, C library and version, init system),
deploy settings and the deployed runtime. `--json` for scripts.

In the GUI: **Boards > Boards and Devices...** (the same rows, merged with the trusted boards).

### device settings

Shows or changes how the runtime is installed on the board. This is decided here, before a deployment; a deployment
never asks.

| Option | Meaning |
|---|---|
| `--install user` | The start script in your home on the board (the default). You start the server with it. |
| `--install systemd` | Also a systemd unit that starts the server at boot. Only for boards whose probe reports `INIT_SYSTEM=systemd`; it needs `--model` and your confirmation, right here, that deployments may run `sudo -n` on the board (asked at a terminal, or `--confirm-sudo`; written to the audit log). Choosing `user` again drops the confirmation. |
| `--user NAME` | The SSH user on the board (root is refused). The start script's server and its checks run as this user; with the systemd unit `--server-account` decides. |
| `--server-account engine\|person` | Who runs the systemd unit's server and the measurements: `engine` (the default), the engines' own account `llmcf-engine` without a login and without a sudo rule, or `person`, your own account on the board. The last choice stays, and an AI's deployment takes it. With the start script the server always runs as your account; the output says why. |
| `--device-groups yes\|no` | `yes`: a deployment with the systemd unit adds your account on the board to the groups of its GPU and NPU, so programs you start yourself can use them, from your next sign-in there. Written to the audit log. |
| `--port N` | The loopback port of the systemd unit's server (1024-65535, default 8080). The start script listens on 8080 unless it gets `--port`; the start command a deployment prints includes this port. |
| `--model PATH` | The model file on the board that the systemd unit serves. A relative path is in your home, or in `/var/lib/llmcf/models` when `llmcf-engine` runs the server: that account cannot read a private home, and every account on the board can read this folder. |
| `--confirm-sudo` | With `--install systemd`: confirm without a question. |
| `--kv-cache auto\|f16\|q8_0\|q4_0` | The KV cache of the board's server (`-ctk`/`-ctv`): `q8_0` needs about half the memory of `f16`, `q4_0` about a quarter with some loss of quality. `auto` (the default) chooses `q8_0` when little memory is left next to the model on the board (from its probe), otherwise `f16`. Choose `f16` to switch the quantized cache off. The systemd unit starts the server with it; for the start script, the deployment prints the start command with it. |
| `--clock-from-pc yes\|no` | Your standing answer for the board's clock: `yes` lets llmcf set it from this computer's time whenever it is off by more than a minute at a contact (a deploy, a bundle install, a check), as root through llmcf-install's clock action (it needs the board's root readiness, `bundle prepare-root`); `no` leaves it with a warning that names the offset. Written to the audit log with the time of the answer. Asked once after you pair a board (`deploy devices pair-code`, a pairing with the board password); see [device clock](#device-clock). |

Exit code 1 when the board does not run systemd or the confirmation is missing (nothing is changed), 2 for a bad
value.

Damaged deploy settings (`device list` shows "damaged; set them again") are never read as the defaults. With an
option, the command names the file with its full path and size and asks whether to set them again, starting from
the defaults ("No" is the default; without a terminal nothing is replaced, exit code 1); the file is overwritten
only when the new settings are saved.

In the GUI: **Boards > Boards and Devices...** **> Settings...** (the current settings in full; install, user, port, model, KV cache, the server's account and the groups; the
same sudo question with "No" as the default, written to the audit log first; for damaged settings the same question
before the form opens with the defaults). The field "Clock from this computer" takes the answer for the board's clock.

### device clock

A board without a battery-backed clock that is offline cannot know the time; its logs and files would carry a wrong
date (llmcf itself checks only hashes and signatures without validity dates, which need no time). At every contact
with a board (a deploy, a bundle install, a check, a probe) llmcf reads the board's time over the login it already
has and compares it with this computer's. Off by more than a minute, it sets it with your standing yes for that
board (`device settings --clock-from-pc yes`), else it prints a warning that names the offset.

`device clock DEVICE` shows the state of the last contact: the offset, whether the board has a working clock of its
own (an RTC that holds a time from 2025 on), what keeps its time across a restart (fake-hwclock or systemd-timesyncd's
clock file), when it was read and set last, and your answer. `--set` reads the clock now and sets it once to this
computer's time after your yes (`--yes`: no question); without a terminal and without `--yes` nothing is set (exit
code 1).

The time is set only as root through llmcf-install's clock action (`llmcf-install clock YYYY-MM-DDTHH:MM:SSZ`, a UTC
time from 2025 to 2099 checked again on the board, never a shell line), run from its root-owned place through its
sudo rule with `sudo -n`, never with a password: the board's root readiness must be set up (`bundle prepare-root`;
a sudo rule written before the clock action is replaced there). llmcf-install writes the time into a working RTC
(`hwclock -w -u`) and saves it for the next start (`fake-hwclock save force`, or systemd-timesyncd's clock file).
Every set, also one that failed, is written to the audit log. After a bundle's root apply on a board without a working
clock, the same yes also sets up keeping its time across a restart (`llmcf-install clock keep`: fake-hwclock where it
is installed, else systemd-timesyncd). A board with neither gets the proposal to install fake-hwclock
([device package](#device-package)).

In the GUI: **Boards > Boards and Devices...** **> Board clock...** (the same state, then the question whether to
set it now; "No" is the default). After pairing a board by code the window asks the question for the standing
answer once.

### device accounts

The framework's own accounts on a board ([Features](Features.md#deployment)): `llmcf-deploy`, which it signs
in with after your yes at pairing, and `llmcf-engine`, which runs the engines.

`device accounts show DEVICE` says which account the framework signs in with, which of the two the board has and whether
the framework made them, who uses `llmcf-engine` (the runtime on its own, a bundle), whether their files still belong
to whom they should, and whether your vault holds the password of `llmcf-deploy`, never the password itself. The board
is asked at each contact of the framework with it, and the last answer is shown; `--read` asks it now.

`device accounts password DEVICE` shows the password of `llmcf-deploy` on that board, which is for sudo there. It does
so only at a terminal, never into a pipe or a file, and that you read it goes into the audit log first: without that
entry nothing is shown.

`device accounts change-password DEVICE` changes it to a new random password, which is shown; with `--own` you type one
twice (12 to 128 ASCII characters, no spaces). The board gets it at once when it answers. If not, the change waits: the
next contact of any kind brings it there, with the old password as proof, and until then the old one is valid there and
stays in your vault. If the board takes neither, somebody changed the password there: `show` says so, the framework does
not try again by itself, and a scan with your own password (`scan --device`) sets the account up again.

`device accounts remove DEVICE WHAT` takes something of the framework off the board. It needs you at a terminal, with
the name of your own account on the board (`--user`, or you are asked) and its password for sudo, once; neither is
stored.
You see the full list of what goes, "No" is the default, and a board has no trash.

- `deploy`: `llmcf-deploy`. The framework first gets its way in through your account, as when a board is paired, and
  signs in there. Only when that works is its own account removed, and its password leaves your vault last. From then on
  the framework signs in as you. The models stay and belong to you.
- `engine`: `llmcf-engine` with the runtime it runs: the model server and its unit, all builds, the server's key, the
  measured limits and the group `llmcf-users`. The models stay. The next `device runtime deploy` sets it up again. While
  a bundle uses the account, or a program of yours runs from the runtime, nothing is removed and you read why.
- `models`: the files in `/var/lib/llmcf/models`; exactly the ones you pick go. A model a running program uses stays.

In the GUI: **Boards > Boards and Devices...** **> Accounts...** (the same state, then what you pick: read it now, show
the password, change it, remove one of the three). An AI reads only whether the framework signs in with its own account
or with yours (`list_devices`), never an account's name and never a password.

### device ssh

The SSH server through which the framework reaches a board, OpenSSH or Dropbear, and the change between them
([Features](Features.md#deployment)).

`device ssh show DEVICE` says which one the framework uses, on which port and with which protection of its key, and what
is known of the other one: running (your fallback), switched off or removed. It reads only the framework's records.

`device ssh switch DEVICE` changes to the other server, or to the one `--to` names. It needs you at a terminal with the
account the framework signs in with on the board, or any account of yours with sudo when that is `llmcf-deploy`
(`--user`, or you are asked), and its password once; it is not stored.

1. You see the plan and say yes ("No" is the default).
2. The new server is installed if it is not there and starts beside the old one, on port 2222, or 22 when the old one
   uses 2222. A server the board had before comes back on its port. A Dropbear the framework installs runs as the
   service `llmcf-dropbear` and takes no login as root.
3. You confirm its host key, unless you did so before.
4. The framework's key is set up there and signs in. When that fails, the framework goes on using the old server.
5. You decide what becomes of the old server: `1` it keeps running as your fallback (the default), `2` it is switched off
   and stays installed, or, for Dropbear and not on Alpine, `3` its packages are removed.

The board gets another device ID, because that comes from the server's host key; its probe, settings, runtime and
password move along.

`device ssh use DEVICE` uses the other server from now on when it runs already and the framework's key signs in there.
It changes nothing on the board and needs no password: the quick way back and forth.

When a board does not answer but its other server does, with the host key you confirmed, a command says so and asks at a
terminal whether to use that one from now on ("No" is the default). A script and an AI only read the next step.
Enterprise mode takes only the way to OpenSSH and never offers Dropbear.

In the GUI: **Boards > Boards and Devices...** **> SSH server...** (the same state, then what you pick). An AI reads
which server a board has and whether the other one runs (`list_devices`); it never switches.

### device package

The system packages of a board's distribution that its bundles need (a block's `system_packages`, which become the
bundle's root action `install_package`) and the clock keeper `fake-hwclock` of a board without a working clock and
without a time keeper. They are installed only as root through llmcf-install's typed action `install_package`, only
when a signed list names them (the bundle's signed manifest, or, without `--bundle`, only `fake-hwclock`), through
apt and dpkg (Debian, Ubuntu, Raspberry Pi OS, Armbian, DietPi; another package manager is named and nothing runs),
without the recommended packages, never removing one. The board's root readiness must be set up (`bundle
prepare-root`; an older sudo rule is replaced there). In a bundle's root apply the same action runs first, before the
accounts and units; the packages stay when the bundle is rolled back or uninstalled.

`device package show DEVICE` shows the board's distribution, release and architecture, its package sources, what its
bundles (`--bundle`) and its clock need, what was missing at the last reading, the board preloads taken in and the last
install; `--read` reads them from the board now (nothing changes).

`device package install DEVICE` shows the plan first (which packages and dependencies would come, and from where),
then asks ("No" is the default; `--yes`: no question; without a terminal nothing is installed, exit code 1). The
source is the board preload taken in for it when there is one, else the board's own package sources (`apt-get
update` and `apt-get install`). In enterprise mode the board's own sources must be the company's internal mirror:
a source outside the own network refuses the online way and points to the board preload. Every install, also one that
failed, is written to the audit log and the board's package record.

**Without a network** (a board in an air-gapped network, in either mode): `device package preload write DEVICE --out
FOLDER` writes `preload.sh` and `preload.ps1` for exactly these packages on the board's distribution, release and
architecture (from its last package reading; for a board never read, name them with `--distribution`, `--release`,
`--arch` and `--archive`). Run one on any computer with a network and Python 3 (Linux, macOS or Windows): it fetches
the distribution's signed `Release` lists (the archive keys only with the fingerprints llmcf pins), resolves the
dependencies, checks every package against the lists and writes `llmcf-preload-packages-...tar.gz`.
`device package preload take DEVICE FILE` checks it here (its files, the signatures, every package) and copies it to
the board over SSH; if you brought the archive to the board by USB, copy it into the board account's home and give its
path there with `--on-board`. Then `device package install` installs from it without any network; llmcf-install checks
the signatures again against the board's own archive keyring and every package against the signed lists, and refuses
the whole preload if one file does not match.

In the GUI: **Boards > Boards and Devices...** **> Board packages...** (the same state; install with the plan and the
question, write a board preload, take one in from this computer or from the board). An AI only reads the board's
package facts and a proposal (`list_devices`); it never installs.

### device runtime plan

Shows the cross build planned from the board's own profile: architecture, C library and version, the builder base
and its GCC, `GGML_CPU_ARM_ARCH` or the x86 features, OpenMP and `libgomp.so.1`, the programs, the build ID, and
whether it is built. `--json` prints the whole plan. Exit code 1 when no plan can be made (for example a board whose
glibc is older than every builder base, or a profile without `LIBC_VERSION`: probe it again).

In the GUI: **Boards > Boards and Devices...** **> Runtime plan**.

### device runtime build

Fetches the pinned llama.cpp source if it is not cached (it asks first; `--yes` does not ask, `--mirror` fetches
from a mirror, `ditto runtime import-source` brings it to a machine without internet), builds the plan in the
builder container without network (`--jobs` sets the parallel jobs; by default they follow the memory), checks the
format of the programs on your PC and packs the tarball into
`~/.llm-framework/runtime/llama.cpp/device/<ID>/llama-runtime-<arch>-<build ID>.tar.gz`. A build that is already
stored is only packed again. Exit code 1 when Docker does not answer, the build fails or its checks fail. Older
packages of the device are kept (before, a build or a deployment removed them); the output says how many,
and `device runtime prune` lists them for you to delete.

In the GUI: **Boards > Boards and Devices...** **> Build runtime...** (parallel jobs, a source mirror and the same source question with "No"
as the default; it runs in the background with its progress, and Cancel stops it after the current step).

### device runtime deploy

Installs the built runtime on the board as the deploy settings say, then checks it there. The board must be the one
the profile was made with (same host key; a new board at the old address is refused) and already trusted;
`--password` pairs a board that has no framework key yet (used once, never stored; without a value it is asked with
hidden input, `--password-stdin` reads it from a pipe, and `--password VALUE` is deprecated and warns). The SSH user
comes from the deploy settings or `--user`.

1. The board is inspected: user ID (root is refused), home folder, architecture (it must match the build), init
   system, and the tools the deployment needs. With the systemd setting, `sudo -n true` must work; otherwise nothing
   is changed. With `--bench-model PATH` the model on the board is recognised by its sha256: a catalog model runs at
   once, any other only after you agree (at a terminal, or `--allow-untrusted-model`), which is written to the audit
   log. This is asked here, before anything changes on the board.
2. The tarball goes over the SSH channel into a private staging folder in
   `~/.local/share/llm-framework/llama.cpp/`, is checked against its sha256 and every file against `SHA256SUMS`, made
   readable only for you and moved next to the active build. With the systemd setting it goes to
   `/usr/local/lib/llmcf/llama.cpp/` instead: llmcf's root helper copies the upload, checks its sha256 and the
   framework's signature itself and installs it root-owned, so every account on the board can run it and none can
   change it. Before the upload the helper sets up `llmcf-engine` and the group `llmcf-users` (your account joins
   it), and the deployment stops when `llmcf-engine` cannot read the model.
3. The start script creates the key `~/.config/llm-framework/llama-server.key` on the board (umask 077); for
   `llmcf-engine` it is `/var/lib/llmcf/home/llmcf-engine/.config/llm-framework/llama-server.key`, readable by
   `llmcf-users`.
4. The new build is checked in its own folder, as the account that will run the server: `--version` against the pin, `--list-devices`, and
   `llama-server` must refuse `--tools`; with `--bench-model` also a short `llama-bench` run on that model.
   With the systemd setting the check `person` follows: signed in anew as your account, the programs must start and the
   server's key and model must be readable; what you could not use fails the deployment.
5. Only a build that passes becomes `current`. A build that fails (for example a `SIGILL` because the CPU baseline
   does not fit the board) is removed again, the previous build stays active, and nothing else changes. After the
   switch every older build stays on the board (before, all but the previous one were removed without
   a question). The output says how many stayed and their size; `device runtime prune DEVICE --on-device` lists
   them for you to remove.
6. With the systemd setting the unit `llm-llama-server.service` is written and enabled with `sudo -n` and started
   when the model is there.

The result is kept in `device/<ID>/deployed.json` (a failed deployment does not change it). Exit code 1 when a step
or a check fails.

When the board's network drops during a step (a board with Wi-Fi only, for example), this command, `device runtime
verify` and `device runtime prune --on-device` wait up to 300 s for the board and say so once (`Waiting for the
board at ... (Ctrl+C)`); Ctrl+C ends the command at once. A board that does not answer again ends the command with
what that means and the next step, as `deploy run` says it.

In the GUI: **Boards > Boards and Devices...** **> Deploy runtime...** (the SSH user, the password asked each time and never stored, a model
for the short benchmark, who runs the server with the last choice preselected, and the groups of the GPU and the NPU; a model that is not a catalog model runs only after an explicit warning with "No" as
the default, and the consent is written to the audit log before it is loaded).

On the board, the start script runs the server:

```bash
~/.local/share/llm-framework/llama.cpp/current/llama-server.sh start ~/models/model.gguf -c 4096 -t 4
~/.local/share/llm-framework/llama.cpp/current/llama-server.sh status
~/.local/share/llm-framework/llama.cpp/current/llama-server.sh stop
curl -s http://127.0.0.1:8080/health   # needs no key; every other request needs "Authorization: Bearer <key>"
```

It listens on 127.0.0.1 (default port 8080, `--port` from 1024 up) with the key file and a cleared environment.
It passes on `-c`, `-t`, `-tb`, `-C`, `--cpu-strict`, `-b`, `-ub`, `-np`, `-ngl`, `-fa`, `-cram`, `-lm`, `-a`,
`--sleep-idle-seconds` and `-ctk`/`-ctv` (only `f16`, `q8_0` or `q4_0`) with checked values and refuses every
other option (exit code 2). `serve` runs in the foreground, `keygen` creates the key, `version` prints the
server's version.

### device runtime verify

Runs the checks of step 4 again on the active build, `current` (also with `--bench-model`), and updates the record.

In the GUI: **Boards > Boards and Devices...** **> Verify...** (also without a model; another SSH user for this check).

A short benchmark with `--bench-model` (here or with `device runtime deploy`) is the proof that a model works on
that board. Its result is recorded with every build of that model in the output folder: the file
`device_tests.json` in the build folder, found by the model's sha256 (also when the file on the board has another
name). It holds the board (your label, the board and SoC model from its probe), the runtime build, the measured
speeds, the KV cache the measurement used (as `llama-bench` reports it) next to the one the board's server is set
to, and whether the checks passed. The Deployment window lists the build as "tested on <board>".
A model that no build of this framework made is recorded nowhere.

The same short benchmark measures the board (its memory with the model); the board's server takes its context, KV
cache and prompt cache from that measurement. A deploy without it says plainly that the board needs its
measurement first: until then the start script does not start the server (exit code 78), and the systemd unit
stays stopped instead of trying again every 10 seconds.

The check lines end with the board's temperature during the checks (read before and after the short benchmark; see
[Features](Features.md#runtime-on-the-board-self-built-llamacpp)). A hot board gets a warning with what helps and a
Mojo Oracle line; it fails no check, so the exit code stays that of the checks. Ctrl+C during the short benchmark
stops `llama-bench` on the board too (the process group the framework started there).

### device runtime status

What is deployed (build, time, start script or systemd, result of the checks) and whether it is still the build the
board's profile, the pin and the recipe call for; if not, build and deploy again.

In the GUI: **Boards > Boards and Devices...** **> Status**.

### device runtime prune

Lists the device's older runtime packages on your PC with a number each (each tarball and its `.sha256` file, with
full path and size). The package of the build deployed last is never listed. Nothing is picked: you type the numbers
to delete, choose the trash (the default) or deleting for good, and confirm exactly those (default no). It needs a
terminal; without one it only lists them. It changes nothing on the board.

With `--on-device` it logs in to the board (as the deploy settings' user, with the framework's key) and lists the
older runtime builds there instead: each with its full path on the board, folder name, size and what it is (the
build active before the last deployment says so). The active build and a build a running program uses are never
listed. You type the numbers, nothing is picked, and you confirm exactly those (default no). A board has no trash,
so they are removed for good. The removal is written to the audit log first, with the folder names only. No AI
can do this: the AI tools only say how many older builds stayed.

In the GUI: **Boards > Boards and Devices...** **> Remove older runtime packages...** and **> Remove older builds on the board...** (the
deletion dialog with the full list, nothing ticked, "No" is the default; the board's list is read in the
background).

For a [trusted device](#deploy-devices), the optional MCP tools `probe_remote_device`, `deploy_device_runtime` and
`run_device_benchmark` run `scan --device`, `device runtime build` with `deploy`, and `device runtime verify
--bench-model` for an AI client, each confirmed by you; the deploy settings are always yours (`device settings`).

```bash
llm-cli scan --device 192.0.2.10 --user dietpi --label "ZERO 3W"
llm-cli device runtime plan "ZERO 3W"
llm-cli device runtime build "ZERO 3W" --yes
llm-cli device runtime deploy "ZERO 3W" --bench-model models/qwen3.5-2b-q4_0.gguf
# The systemd unit instead of the start script, decided before the next deployment
llm-cli device settings "ZERO 3W" --install systemd --model qwen3.5-2b-q4_0.gguf   # in /var/lib/llmcf/models
```

---

## bundle

The board bundle, deploy way 3 ([Features](Features.md#the-board-bundle)): building blocks with their variables and
files, a plan checked against the board's probe, a bundle signed with the framework's key in this framework's store,
and its installer on the board. `DEVICE` is a stored board as in [`device`](#device); `BUNDLE` is a bundle's ID as
`bundle list` shows it; per board it shows the last run, and in brackets the files its installer kept, the steps that failed and those that need root.

In the GUI: **Boards > Board bundle...**: the board, a preset and the building blocks, a table of the variables (each
checked against its type as you type it) and one of the files (**Choose file...**, or an https address with its
sha256 and size), **Plan**, **Build...**, the stored bundles with **Dry run on the board**, **Deploy...**, **Status on
the board**, **Roll back...**, **Uninstall...** and **Delete stored bundles...**, and **New block...**; the same steps
and questions as here, each board run in the background with **Cancel**.

```
llm-cli bundle plan DEVICE [--preset llm|voice|stt] [--block ID]... [--set COMPONENT.NAME=VALUE]...
                    [--file COMPONENT.ROLE=PATH]... [--online COMPONENT.ROLE=URL --sha256 COMPONENT.ROLE=HEX
                    --size COMPONENT.ROLE=BYTES]... [--licence COMPONENT.ROLE=ID]... [--unprivileged-only]
                    [--accept-terms BLOCK]... [--without-measurement] [--accept-memory-risk]
                    [--engines together|in-turn] [--json]
llm-cli bundle build DEVICE (the same choice) [--allow-own]
llm-cli bundle list [--json]
llm-cli bundle deploy BUNDLE [--dry-run] [--skip-root]
llm-cli bundle status BUNDLE
llm-cli bundle uninstall BUNDLE
llm-cli bundle rollback BUNDLE [--root]
llm-cli bundle prepare-root BUNDLE [--remove]
llm-cli bundle delete [BUNDLE]...
llm-cli bundle block list [--json]
llm-cli bundle block new ID --kind KIND --title TEXT [--summary TEXT] [--from BLOCK]
llm-cli bundle block propose (--hf OWNER/NAME [--revision COMMIT] | --from-folder PATH | --task TASK) [--id ID]
                    [--write [DIR]] [--json]
llm-cli bundle harness take-in ID LOCATION --kind git|archive|folder --installer PATH [--ref REF] [--pin PIN]
                    [--title TEXT] [--dry-run-arg=OPTION]... [--assume-yes NAME=VALUE] [--exit-code CODE=done|findings]...
                    [--image-partition N] [--image-path FOLDER]
llm-cli bundle harness dry-run BUNDLE [--component ID]
llm-cli bundle harness run BUNDLE [--component ID] [--assume-yes] [--skip-dry-run]
llm-cli bundle harness attach|stop BUNDLE RUN [--component ID]
llm-cli bundle harness answer BUNDLE RUN [--component ID] [--hidden]
llm-cli bundle harness report BUNDLE [RUN] [--component ID] [--json]
```

### bundle plan

Shows the whole plan before anything is built or sent: each component with its block, trust and variables (each
checked against its type), every file with its role, name, size, source (the local file it is copied from, the
board's runtime package or the pinned online address) and licence, the root actions that run through llmcf-install, the
memory it needs of what the board has, what is sent, and the checks against the board's probe (architecture, init
system, sudo, offline mode, memory: passed, failed, warning or unknown). It contacts no board. A component is named
by its kind (`llm`, `stt`, a second one of the same kind `stt-2`). `--json` gives the plan as labels only: no local
path, no address, no account. Exit 1 when the plan has problems.

A block whose parts come under their own licence terms (for example eSpeak NG in `tts-sherpa-onnx`, or the opt-in
templates `stt-nemo-sherpa` and `stt-kws-gigaspeech` with terms that are not a free licence) is planned with the
problem that its terms are not accepted yet, and the plan prints the terms in full after it. `--accept-terms BLOCK`
accepts exactly the text shown (the acceptance is bound to its sha256; a changed text is not accepted). A block with
a term that is not free is never part of a preset.

A block whose program the framework builds for the board (`llm-llama-server` and `vision-mmproj`: llama.cpp;
`stt-whisper-cpp`: the pinned whisper.cpp) needs that board package. The plan names it when it is not built yet, and
checks each component against the board's probe (`component stt`: the package's architecture against the board's,
the CPU features it was built for, the memory). For `vision-mmproj` the plan also checks that model and projector are
a pair (`vision pair vision`) and counts both in the memory.

`--engines together|in-turn` is your choice of how the bundle's engines (the language model, speech recognition and
vision) share the board's memory; `together` is the default. The plan always shows both numbers in its `engines`
check and in a line in your language: all together (the engines, the rest of the bundle and the reserve against the
board's measured free memory) and in turn (the largest engine with the rest and the reserve). With `in-turn` the
board's gateway loads the engines one after another: before a request goes to an engine that is not running, the
others finish their requests and are stopped, then that engine is started. It needs the gateway and each engine with
autostart (their units); the plan refuses `in-turn` when even the largest engine alone does not fit, and names
`in-turn` when all together does not fit but one at a time does. Only the language model's requests pass the gateway
so far, so in turn a speech or vision engine stays stopped while the model runs. An AI's plan never chooses this.

A bundle the board's memory does not hold (by its measurement, or by the probe's declared memory with
`--without-measurement`) is refused with the numbers, never only because of its size: `--accept-memory-risk` is your
yes to it. The plan then carries the shortfall as a warning and the bundle is built; the board swaps (if it has swap)
and runs much slower, and a language model the measurement says does not fit starts with its block's context
(`--set llm.ctx_size=N` for another). A board's profile only recommends; what you ask of your board is your choice.
An AI's plan never accepts the memory risk.

### bundle build

Plans as `bundle plan`, shows the plan and writes the bundle into this framework's store, signed with the framework's
board key (nothing is sent to the board). An own block that is not signed is used only after your yes at a terminal
("No" is the default; `--allow-own` answers it beforehand); enterprise mode takes only the framework's blocks and
blocks installed from the signed index. A bundle with root actions (autostart: an account, a unit, its memory and
CPU limits) also carries llmcf-install, the framework's root helper, built for the board's architecture (x86_64,
aarch64 or armv7, static) and signed with the bundle: the copy this computer keeps is used, else it is built with
cargo here or in the builder image over the container engine. In offline mode only a kept copy is used; without one
the build stops with the plain reason (build it once online, or choose the unprivileged-only variant).

Before anything is built, `bundle build` at a terminal shows each block's licence terms that are not accepted yet in
full and asks for each ("No" is the default; `--accept-terms` answers it beforehand). When the plan waits for a board
package that is not built yet (whisper.cpp, llama.cpp), it asks whether to build it now ("No" is the default) and
builds it through the same self-build path as `device runtime build` (the pinned commit, the board's architecture, C
library and CPU features; offline only from a kept source), then plans again. Without a terminal it stops with the
plan's problems.

### bundle deploy

Logs in to the bundle's board with the framework's key only (as the board's deploy settings' user, never a
password), sends what the board does not hold yet and runs the installer's dry run first; after it passed, it asks
"Send bundle ... to board ...?" ("No" is the default; without a terminal nothing is installed) and then installs the
unprivileged steps. The installer stops before the root actions; then llmcf-install shows its own plan of them
and asks a second time ("Run the ... root action(s) ... as root now, through llmcf-install?", "No" is the default).
After your yes the board runs it as root through `sudo -n`; when the board's sudo asks for a password, private mode
lets you type the board account's password once for this run (it is sent once and never kept), while enterprise mode
runs root actions only with `sudo -n` and stops with what to allow. llmcf-install checks the bundle's signature
itself against the root-owned signing key of the framework, carries out only the manifest's typed root actions,
changes nothing that is already as it should be, and keeps a journal for rollback and uninstall. `--skip-root` stops
before the root actions (a later deploy runs them). A deploy cut off continues in the same upload folder. `--dry-run`
sends the bundle and runs only the dry run.

### bundle status, uninstall, rollback

`status` asks the installer the board kept which steps are done, and llmcf-install which root actions are in
place (changes nothing). `uninstall` first lists what llmcf-install made as root (from its journal) and asks for that
part, then lists the installer's own steps (newest first) and asks again ("No" is the default each time); when you
keep the root part, the rest stays too. `rollback` shows the status and asks before it undoes the last apply;
`rollback --root` undoes the last run of llmcf-install instead (exactly what its journal says that run made or
changed). A root action that failed after others were done says so; `rollback --root` undoes that run.

### bundle prepare-root

```
llm-cli bundle prepare-root BUNDLE [--remove]
```

Sets up the board's root readiness for the bundle's llmcf-install, like a dependency: it reads what is there (sudo, the root-owned signing key, llmcf-install at `/usr/local/libexec/llmcf/llmcf-install`, its sudo rule `/etc/sudoers.d/llmcf-install`), shows the plan of only what is missing, asks (No is the default) and sets it up as root once: sudo through the board's package manager (a board without sudo: root's password for `su`, private mode only), the program root-owned after its signature and sha256 are checked, the rule checked with `visudo -cf`. A password is typed once and sent on stdin only. The root-owned signing key comes from pairing the board again with its password. `llm-cli bundle deploy` asks the same when the root actions need it; a No ends it with exit 1. `--remove` lists exactly the two files and removes them after a separate yes.

### bundle delete

Lists the stored bundles (or the ones named) with their full path, size and what they are (a bundle a board holds
says so: deleting it here leaves the board as it is). Nothing is ticked: you type the numbers, choose the trash (the
default) or deleting for good, and confirm exactly those (default no). It needs a terminal; without one it only lists
them. The deletion is written to the audit log first; what could not be deleted is reported with every path that
stayed.

For a [trusted device](#deploy-devices), the optional MCP tools `bundle_plan` (the plan as labels only) and
`bundle_deploy` (`bundle deploy` without the dry-run step, confirmed by you in the framework's own window) do this
for an AI client; the files are always your choice.

### bundle harness

Your own agent harness on the board ([Features](Features.md#your-agent-harness-on-the-board)). `take-in` takes it in
at a pin and keeps its tree with one checksum in this computer's per-user folder (`--kind git`: an https link, `--ref`
a branch or tag resolved to its commit, or `--pin` the commit; `archive`: an archive or disk image, `--pin` its
sha256: zip, tar, tar.gz, tar.bz2, tar.xz, tar.zst, a single .gz/.bz2/.xz/.zst file, and with 7-Zip 7z, rar, iso, cpio
and .img/.bin disk images, recognised by their content, not their name; a disk image's ext partition is read in place
(only the harness's folder; `--image-path FOLDER` names it inside the partition, otherwise the installer is searched by
the folders alone), a FAT or NTFS partition through 7-Zip; `--image-partition N` names the partition (0 the first)
when more than one holds the installer, and the take-in says how much of the image it read; an encrypted archive asks
for its password without echo (three tries; without a terminal it is refused); a hard link inside the tree becomes a
file of its own; a .bin that is a script or a program is a harness of
one file, `--installer` its own name; `folder`: a folder; on Windows, which keeps no executable bit, a git checkout
takes the bits from its index, any other folder from the content: a file starting with `#!` or an ELF or Mach-O
program, and the installer, is executable, and the take-in says how many it marked). A format that needs 7-Zip is
refused with its name and the repair when 7-Zip is missing (run the installer again, or install 7-Zip). Write a dry-run option with `=`, as in `--dry-run-arg=--dry-run`. Put it into a bundle
with `bundle build DEVICE --block harness-agent --set harness.harness=ID` (`--set harness.assume_yes=yes` carries its
assume-yes switch, your opt-in); `bundle deploy` places it on the board with the bundle's root actions.

`run` starts with `dry-run` (the installer's own dry run after its question, its output and its report: the report
before; `--skip-dry-run` leaves it out), then asks "Run the installer of harness ... as root ...?" ("No" is the
default; without a terminal nothing starts) and runs it through llmcf-install, which computes the tree checksum again
first. The output comes live as plain text; every line you type is passed to the installer as its answer (`answer
--hidden` types one hidden, for a password the installer asks for). Ctrl+C detaches: the installer goes on on the
board, and `attach BUNDLE RUN` reads on from where this computer read last, as after a dropped connection. `stop`
ends the installer after its question. Once it ended, the report says done, done with findings or failed (by the
harness's exit codes), what changed and what is flagged; `report BUNDLE` lists the runs, `report BUNDLE RUN` shows one
(`--json` for scripts). `--assume-yes` uses the harness's own switch, only when the bundle carries it. The runs need
the board's root readiness (`bundle prepare-root`): a harness run takes no password. When a harness step finds it
missing (or the board's sudo rule is an older one without the harness or clock actions), the command lists what its setup will
do, asks "Set up the root readiness of board ... now?" ("No" is the default; without a terminal nothing is set up),
asks for the board account's password when sudo needs one (once, never kept), carries out the one root-readiness setup
of `bundle prepare-root` (only what is missing: an older sudo rule is replaced, a current one left) and runs the step
again; when the readiness is there already it says so and changes nothing. Your answer and the result are rows of the
audit log.

The records come back in full, never cut off: llmcf-install lists them with their size and sha256 and sends them in
parts of at most 4 MiB; this computer checks its free space first (the framework's one disk rule), reads part by part
into the run's folder, reads on from the last good part after a dropped connection, and makes the report only once
every file's sha256 matches. The report also says whether the installer brought its own account(s) and service
unit(s); the framework never adds an account or a service of its own on top. When it brought neither, the report says
so: an own account and service for a harness are a later roadmap step, only as your opt-in.

The MCP tool `harness_report` (optional) lets an AI read the runs as outcome, numbers and flag codes only (also how
many accounts and service units the installer brought, never their names); it never starts, answers or stops one and
never sets up a board's root readiness.

```bash
llm-cli bundle harness take-in chimera https://git.example.invalid/agents/chimera --kind git --ref entwicklung \
    --installer installer/chimera-install --dry-run-arg=--dry-run --assume-yes CHIMERA_ASSUME_YES=1 \
    --exit-code 0=done --exit-code 1=findings
llm-cli bundle build "ZERO 3W" --block harness-agent --set harness.harness=chimera
llm-cli bundle harness run harness-01234567-20261107120000
```

### bundle block list, block new, block propose

`block list` shows every building block with its kind, status (ready or a documented template) and trust
(framework, indexed, signed, own). `block new` makes your own block (`block.yml` and its guide `README.md`, optionally
from one of the framework's blocks) in `community/blocks/`, not signed: private mode asks before it is used,
enterprise mode takes it only once it is published and installed from the signed index. How to fill it in and
publish it: [Module Developer Guide](Module_Developer_Guide.md#12-bundle-building-blocks).

`block propose` proposes a block from a model: `--hf OWNER/NAME` reads its Hugging Face facts in one lookup (pipeline
task, library, licence, files; `--revision` pins a commit; offline mode refuses it, a gated model needs your stored
token), `--from-folder PATH` reads a local model folder without the network (its `config.json` and the front matter
of its `README.md`), `--task TASK` takes a pipeline task alone. It prints the draft `block.yml` (kind, files by role,
`reach` with conservative limits), the reason of every field (the task, the library, a default, the model files, or
"needs the person"), what a detection-type engine needs to know and where from, what you decide, and the texts AI
clients proposed for that model (marked as AI-generated, never applied). Nothing is written without `--write`: then
it asks at a terminal ("No" by default) and writes the block as your own, unsigned block, into `DIR` or, without
`DIR`, into `community/blocks/`. It stays a template until you fill in its program and start arguments from the
target module. `--json` gives the same as labels. The rules: [Module Developer
Guide](Module_Developer_Guide.md#128-propose-a-block-from-a-model).

```bash
llm-cli bundle block propose --hf example/detector-tiny
llm-cli bundle block propose --from-folder models/whisper-small --write
llm-cli bundle block propose --task object-detection --id detect-cam --write
```

```bash
llm-cli bundle plan "ZERO 3W" --preset stt --file stt.model=models/ggml-base.bin \
    --file stt.program=build/whisper-server --licence stt.model=MIT
llm-cli bundle build "ZERO 3W" --preset stt --file stt.model=models/ggml-base.bin \
    --file stt.program=build/whisper-server --licence stt.model=MIT --unprivileged-only
llm-cli bundle deploy stt-01234567-20261101120000
```

---

## config

### config show

```
llm-cli config show
```

Prints the effective settings as JSON, as the framework reads them: every setting with its `value` and its
`source` (`default`, `file <path>` for `config.yml` or a file given with `-c`, `environment` for an
`LLM_FRAMEWORK_<KEY>` variable). Credentials are redacted: tokens, keys and passwords inside values (for example in
a URL), and every value under a name that looks like a credential, whether an unknown setting (`hf_token`) or a key
inside a setting (`password`, `api_key`). The command needs neither the credential vault nor Docker.

```bash
llm-cli -q config show | jq '.models_dir'
```

AI clients read settings with the MCP tool `get_settings` (an explicit list; addresses as scheme and host, folders
as labels) and change ordinary ones with `update_settings`, which asks you with the old and new value and saves
the change in `config.yml`. Settings that limit what an AI may do can only be tightened that way; permissions,
secrets, the vault, AI provider settings, addresses and folders are changed only by you, here or in the GUI.

In the GUI: **File > Settings...**, page **Effective settings** (read-only; secrets redacted).

### config output-folder

```
llm-cli config output-folder [FOLDER]
```

Without `FOLDER` it shows the output folder (setting `output_dir`, default `~/llmcf/output`) and the
framework's build folder (setting `build_dir`). With `FOLDER` it sets the output folder and saves `config.yml`, for
example to a folder on a big second disk; the folder is made when it does not exist. A system folder, the
framework's program folder, its build folder and its per-user folder are refused (exit code 2), and so is a folder
that holds one of them (such as your home folder), because everything below the output folder is listed. Builds in
the old folder stay where they are and stay listed. An AI cannot change this setting.

```bash
llm-cli config output-folder /mnt/models/llmcf
```

In the GUI: **File > Output Folder...** (also offered in **File > Settings...**).

### config take-over

```
llm-cli config take-over [--yes] [--others]
```

The installation folder is shared by everyone who uses llmcf on the computer, and the framework no longer writes into
it while it runs (only a git checkout your user can write to keeps its data inside). An earlier version kept your
settings and the old vault (`configs/`), `output/`, `cache/`, `models/`, `datasets/`, `logs/`, targets you made or
installed and `community/` there. The command lists each with the place it goes to in your own folders
(`~/.llm-framework` and its `targets/` and `community/`, or the folder a setting names) and moves them after your yes;
`--yes` moves them without asking. Items owned by another account of the computer, or whose owner the system does not
say (Windows), are listed apart and moved only with `--others` (asked again at a terminal). Nothing is overwritten: a
name you already have gets the installation's copy in `from-installation/` in your personal folder. Nothing is deleted:
each item is copied first, and the original stays when the installation cannot be changed by your account (an
administrator may remove it). The first command after the update names this command once; the GUI asks the same
question at its first start, and a no there is not asked again.

### config repos

```
llm-cli config repos [--add NAME URL] [--remove NAME]
```

Without options it lists the source repository overrides (setting `source_repositories`). `--add` and `--remove`
change them and save `config.yml`; if it cannot be saved, the command says so and exits with code 1. `--add`
stores an entry `{url: ...}`; the build engine passes every entry, and plain URLs stored by earlier versions, to
the stage containers as `<NAME>_REPO_OVERRIDE` (`NAME`: the whole name in upper case, every character other than
ASCII letters and digits as `_`, so `llama.cpp`, `llama_cpp` and `llama-cpp` all give `LLAMA_CPP_REPO_OVERRIDE`). A
dotted name is passed under the name earlier versions used as well, its part after the last dot (`sources.llama_cpp`
also gives `LLAMA_CPP_REPO_OVERRIDE`). `--add` refuses a name without any ASCII letter or digit (exit code 2).
`--add` also refuses a URL with a credential in it (`user:password@`, a token as the user name or in a parameter
such as `?private_token=`, exit code 2): `config.yml` is plain text, so keep passwords and tokens in the secrets store
(`llm-cli secrets set NAME`) and enter the URL without them. An entry stored with one before still works; the list,
`config show` and the GUI show it only with the credential replaced by `REDACTED`.

| Option | Meaning |
|---|---|
| `--add TEXT...` | Add an override: `NAME URL`. |
| `--remove TEXT` | Remove the override `NAME`. |

The override of llama.cpp (`LLAMA_CPP_REPO_OVERRIDE`, for example a mirror inside a company network) is where a
target image fetches the pinned llama.cpp commit from: the engine passes it as the build argument `LLAMA_CPP_REPO`
when it is an https address without a user name, password, token or query (otherwise the build log warns and the
image fetches from upstream), and the image still stops unless it got exactly the pinned commit. The build log says
when the override was used or why not. `source_module.sh --clone-llama-cpp`, started by hand in a container with
network, clones from it under the same rule. The other overrides change nothing in a build: its stage containers have
no network.

In the GUI: **File > Settings...**, page **Source repositories**: the list, **Add** (name and URL) and **Remove
selected...** (asks first; "No" is the default).

### config set

```bash
llmcf config set framework_mode enterprise
llmcf config set framework_mode private
llmcf config set default_enable_imatrix false
llmcf config set default_calibration_dataset calib_de.txt
llmcf config set calibration_language de
llmcf config set language de
llmcf config set form_of_address sie
llmcf config set ai_provider ollama
llmcf config set ai_effort high
llmcf config set offline_mode true
llmcf config set ai_cache_ttl 1h
llmcf config set ai_cache_cost_limit 2.5
```

Sets one of your own settings in config.yml. Every setting here is also set in **File > Settings...**, the one
settings window. `framework_mode` is private (the default) or enterprise: enterprise mode takes only OpenSSH with sudo on a board (the root-owned key line) and refuses the weaker Dropbear tier and the home gate, at pairing and at every use of a board paired before. Exit code 2 for a value that is neither. Only you set it; an AI may read it (`get_settings`), never change it. The installers ask the same (`install.sh --mode=private|enterprise`, `install.bat --mode=...`, or `LCF_MODE` for an unattended run).

In the GUI: **File > Settings...**, page **General**, **Framework mode**.

The build defaults, used when a build names none (`build start`, the Builder tab and the AI tools alike):
`default_enable_imatrix` is true (the default) or false: with true a GGUF build of a type below 5 bits per weight
gets an importance matrix, with false only a type that needs one. `default_calibration_dataset` is empty (the
default: the shipped calibration text, [data/calibration](../data/calibration/README.md)) or your own text file, a
name inside the datasets folder (setting `datasets_dir`) or a full path; it is used for the GGUF importance matrix
and for RKLLM, never for RKNN. A file that does not exist yet is saved with a warning, and a build that would read it
is refused until it does; `''` sets the shipped text again. `calibration_language` is `mixed`, `de` or `en`, the
languages of the shipped text. Exit code 2 for a value that is none of these. `--imatrix`, `--no-imatrix`,
`--dataset` and `--no-dataset` of `build start` win over the defaults. An AI may change `default_enable_imatrix` and
`calibration_language` and reads the dataset setting as `datasets:<name>`, never sets it. In the GUI: **File >
Settings...**, page **General**, the box "Build defaults".

The language of the program: `language` is `en` or `de`, `form_of_address` is `du` (the default) or `sie`, the
German form of address. Exit code 2 for another value. A running GUI takes it at its next start; in the GUI, **File >
Settings...**, page **General**, switches the menus, the tab titles, the chat panel and every window opened afterwards
at once (the contents of the Builder, Deployment and Auto-Tuning tabs at the next start).

Ditto's AI settings, checked by the same rules as the window (**File > Settings...**, page **Ditto**, section **AI
settings**; also **Ditto > AI Settings...**): `ai_provider` (a provider id such as `anthropic`, `openai` or
`ollama`), `ai_model`, `ai_base_url` (the server address of a provider whose address you set),
`ai_anthropic_workspace_id`, `ai_effort` (`low`, `medium`, `high`, `max` or `''`), `ai_security_level`,
`ai_fallback_chain` (`provider[:model], ...` or `''`), `offline_mode` and `enable_rag_knowledge` (true or false). What
the window refuses is refused here with exit code 2 (a provider without a key, an address that is no http(s) URL, a
cloud provider in offline mode, ...); a problem the saved settings already have does not block another change. A key
never goes on the command line: sign in with [ditto login](#ditto-login) first, then set the provider. The tool
permissions, the folders an AI may use, the local runtime, the key storage and the update keep their own commands
(`tools permissions`, `tools folders`, `ditto runtime ensure`, `ditto cache set`, `ditto auth storage`, `update`);
the window has a page for each.

Ditto's cloud cache (**File > Settings...**, page **Language model**, section **Context window**, the box **Cloud
cache**; also [ditto context cache](#ditto-context)): `ai_cache_ttl` is `5m` (the default) or `1h`, the lifetime of
Claude's prompt cache, directly and through OpenRouter; `ai_cache_cost_limit` is a soft cap in US dollars (default
1.00, 0 turns it off) on the estimated cache writes of one conversation: crossing it brings a notice, and caching goes
on. Exit code 2 for another value. Only you set them; an AI reads them in `get_status`, never changes them.

### config local-network

```
llm-cli config local-network [--add KIND VALUE | --remove KIND VALUE | --check ADDRESS] [--yes]
```

What offline mode counts as local: this computer, your own network, and what you count as local
yourself. A name counts by the addresses it resolves to (loopback, private and link-local addresses are local; a
`.local` or `.lan` name only when it resolves to such an address; a name with only public addresses is never local;
a name with local and public addresses counts as local, and the framework connects only to its local ones, which
`--check` says), and an address of a Tailscale or Headscale VPN only when its control server and every relay are in
your own network and it belongs to a device of your tailnet (read with the `tailscale` command when it is
installed; a private address behind a device's subnet route counts like a VPN address). Without options the command
lists what you count as local, with what can then leave your network, and the check of this computer's VPN. What
you count as local here counts only for what offline mode may reach: the privacy filter stays on for it.

`--add` counts one more as local: `vpn tailscale` (every Tailscale or Headscale address, also with Tailscale's
servers or outside relays), `host NAME` (for example your reverse proxy's public name, whatever it resolves to) or
`range CIDR` (an address range such as `203.0.113.0/24`, or one address). It prints the plain explanation of what
can then leave your network and asks first ("No" is the default; `--yes` skips the question, the explanation is
printed all the same), then saves `config.yml`. `--remove` stops counting one as local. `--check` shows whether an
address, host name or URL counts as local and why, with the addresses it resolves to. Only you set these: the AI
settings change and MCP `update_settings` refuse them, and an AI can neither read nor set them. Exit code 2 for a
value that is not a VPN, host name or range (an address goes under `range`), 1 when `config.yml` could not be saved.

| Option | Meaning |
|---|---|
| `--add KIND VALUE` | Count a VPN, host or address range as local (asks first). |
| `--remove KIND VALUE` | No longer count it as local. |
| `--check ADDRESS` | Whether an address, host name or URL counts as local, and why. |
| `-y`, `--yes` | Do not ask before `--add`; for scripts. |

In the GUI: **File > Settings...**, page **Local network**: the list with what can then leave your network, **Count as
local...** (kind and value; asks with the explanation, "No" is the default), **Remove** (asks first), the check of
this computer's VPN and **Check** for an address (both in the background).

### config doorbell

```
llm-cli config doorbell [--broker URL] [--username NAME] [--prefix PREFIX] [--ca-file FILE] [--password] [--test]
```

The build doorbell: with a broker set, every build's end is published once to your MQTT broker, on
`<prefix>/v1/build/<request_id>/end` and `<prefix>/v1/events` (QoS 1, not retained); `<prefix>/v1/status` says
`online` while the framework sends and `offline` after it (retained, also as the last will). The message is JSON with
fixed words only:

```json
{"v": 1, "event": "build_ready", "reason": "done", "name": "Build ready", "request_id": "req_1a2b3c4d", "ts": "2026-10-30T12:00:00Z"}
```

`event` is `build_ready`, `build_error` or `build_stopped`, `reason` one of `done`, `failed`, `cancelled`, `soft_cap`,
`idle`; there is never a path, log text or a model's name in it, the details come with `build status REQUEST_ID` or
over MCP. The framework only publishes, it never subscribes. A broker that is down never stops a build; the last
failed send shows up in Mojo. Let the broker's ACLs allow only the framework's user to publish under the prefix.

Without options the command shows the doorbell's settings. `--broker` sets the broker: `mqtt://host:port` only on this
computer, every other broker `mqtts://host:port` with its certificate checked (against the system's CAs or
`--ca-file`); in offline mode only a broker that counts as local ([config local-network](#config-local-network));
`''` switches the doorbell off. `--password` asks for the broker's password and keeps it in the credential vault,
never in `config.yml`. `--test` sends a test doorbell (request id `req_00000000`) and says whether the broker took it.
Only you set these: the AI settings change and MCP `update_settings` refuse them. Exit code 2 for a setting that does
not fit (the setting stays as it was), 1 when the test doorbell was not taken or `config.yml` could not be saved.

| Option | Meaning |
|---|---|
| `--broker URL` | The broker: `mqtt://host:port` (this computer) or `mqtts://host:port`; `''` = off. |
| `--username NAME` | The user name at the broker. |
| `--prefix PREFIX` | The topic prefix (default `llmcf`; 1 to 32 of a-z, 0-9, `_` and `-`). |
| `--ca-file FILE` | The CA file to check the broker's certificate (`''` = the system's CAs). |
| `--password` | Ask for the password and keep it in the credential vault. |
| `--test` | Send a test doorbell now. |

In the GUI: **File > Settings...**, page **Build doorbell**: the same fields, **Save** and **Send a test doorbell** (in
the background).

---

## zoo

The community zoo: hardware targets, recipes and knowledge packs that other users share. A recipe is a "model
template": a model at a pinned commit, built for a target, board, format and quantization, with the hashes of what
came out. The framework never uploads anything by itself; sharing is always a step you start.

**Current state:** the community repository is set: the setting `community_repo` names
[Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base), and `zoo export --pr` hands
packs to it. Its contribution workflow, its signed index and the maintainer's key are not published yet:
`community_index_url` stays empty until the first signed index exists in that repository, and
`configs/community_keys.yml` lists no publisher key. Until then `zoo list` shows only installed packs, installing by ID
stops with a message, and packs are also shared as files (`zoo install --file`).

AI clients and Ditto use the same zoo through the tools `list_packs`, `add_pack_from_index` (signed index only,
always asked), `start_recipe_build` (an installed recipe as a template: its values or the client's changes, with the question of `start_build`)
and `export_pack` (to a local file, always asked); they cannot install a pack from a file, open a pull
request or create your keys ([details](Features.md#packs-for-ai-clients)).

How packs are protected:

- A pack is a zip file with a manifest (`pack.json`: sha256, size and mode of every file) and usually an Ed25519
  signature of its author (`pack.sig`). Packs exported with this framework always have one; for a pack without
  one, the summary says "not signed by its author". A pack carries scripts, recipes and text, never model weights
  or other binary files.
- The list of packs comes from a signed index: `index.json` at `community_index_url` and `index.json.sig` next to
  it, checked with the keys in `configs/community_keys.yml`, each accepted until its expiry date. An index that does
  not verify is not used. The last good index is cached in `~/.llm-framework/community/`, fetched again when it is
  older than a day and never replaced by an older one.
- Installing by ID reads the current index first, so a revocation is never missed, and downloads the pack pinned
  by its size and sha256. Every pack is extracted into a quarantine folder and checked there: exactly the listed
  files with their hashes, no links, the target validators
  ([Module Developer Guide](Module_Developer_Guide.md#91-what-the-validators-check)), and the recipe and knowledge
  formats. Only after you confirm the summary is it moved into place, with a provenance file
  `.lcf-provenance.json`.
- Author signatures show who made a pack. The first key seen for an author name is remembered; a later pack of
  that name signed with another key is shown with a warning.

Trust levels:

| Trust | Meaning |
|---|---|
| `verified` | In the signed index: reviewed and reproduced independently. |
| `community` | In the signed index: reviewed. |
| `local` | A file the signed index does not list. Nobody reviewed it: installing it always asks, and every build of such a target shows a warning. |
| `revoked` | In the index's list of revoked packs. It is not installed; installed copies are flagged by `zoo list`, `zoo verify`, `llm-cli mojo` and the Community Hub and are not built, also after the key that signed the revocation has expired. |

Targets that ship with the framework, such as Rockchip, have no provenance file and do not appear in the zoo.

Installed targets go into the targets folder, recipes into `community/recipes/<id>/` and knowledge packs into the
folder of their topic or target, `community/knowledge/<topic or target>/<id>/` of the installation (a pack installed
by an earlier version stays in `community/knowledge/<id>/`). A knowledge pack is imported into your knowledge base
right after it is installed or, if the knowledge base is off, as soon as it is turned on; every excerpt carries its
topic or target. A pack made before packs named their topic gets its id as its topic, which the summary says and
installing confirms. A newer version of a pack (installed after you removed the older one's folder) replaces the older
version's excerpts. A target pack that carries a knowledge snapshot (`knowledge/initial_knowledge.json`) has it
checked like a knowledge pack and imported under its target, also with a snapshot of the knowledge base first.

In the GUI: **Tools > Open Community Hub** (list, filters by kind and trust, "Import file...", "Build" on an
installed recipe, **Details...**, **Check installed packs**, **Check a pack file...**, **Export...** and **My public
keys...**), the module wizard's last page and the Builder log's context menu ("Export a finished build for the
community...").

### zoo list

```
llm-cli zoo list [--kind target|recipe|knowledge] [--refresh] [--json]
```

Lists the entries of the signed index (the newest version of each) and the installed packs: kind, ID, version,
trust, installed version, author and title. Below the table it says which index was used, or why there is none
(for example "No community index: No community index is configured (setting community_index_url)."); installed
packs are listed in either case.

| Option | Meaning |
|---|---|
| `--kind [target\|recipe\|knowledge]` | Only this kind. |
| `--refresh` | Download the signed index again, even if the cached one is less than a day old. Without network the cached index is used. |
| `--json` | Machine-readable output: a list with `kind`, `id`, `version`, `trust`, `installed_version`, `revoked`, `author` and `title`. |

In the GUI: **Tools > Open Community Hub** (the kind filter is `--kind`, **Refresh** is `--refresh`).

### zoo show

```
llm-cli zoo show PACK_ID [--kind target|recipe|knowledge]
```

Shows one entry: kind, ID, version, author and licence, trust (and why it was revoked), where it is installed, the
download address with size and sha256, for a knowledge pack where it belongs (**Belongs to:** the topic or target
its index entry names), the description, and for an installed recipe its `recipe.yml`. The ID is not
case-sensitive. The command reads only the cached index and the installed packs; run `zoo list --refresh` first to
see new entries. An unknown ID exits with code 1.

| Option | Meaning |
|---|---|
| `--kind [target\|recipe\|knowledge]` | The kind, if the ID exists for several kinds. |

In the GUI: **Tools > Open Community Hub > Details...** for the selected row (or a double click on it).

### zoo install

```
llm-cli zoo install PACK_ID [--kind target|recipe|knowledge] [--yes]
llm-cli zoo install --file FILE [--passphrase] [--from KEY_FILE ...] [--yes]
```

Installs a pack from the signed index (by ID) or from a file. Give exactly one of the two (exit code 2 otherwise).
The command prints a summary to stderr and asks "Install this pack?" (default no). A summary looks like this:

```
target my-board 1.0.0 by <author> (licence MIT)
Trust: community
Source: https://<address of the pack>
Files: 14 (48213 bytes)
Installs to: ~/.llm-framework/targets/my-board
Note: signed by author key 0123456789abcdef (first pack seen from this author)
```

| Argument / option | Meaning |
|---|---|
| `PACK_ID` | An ID from the index (`zoo list`). The newest version is installed. |
| `--kind [target\|recipe\|knowledge]` | Kind of `PACK_ID` (default `target`). A pack file names its own kind. |
| `--file FILE` | Install a pack file someone gave you, or an encrypted pack (`.lcfpack`). Its trust is `local` unless the signed index lists its sha256. Works without network. |
| `--from FILE` | Encrypted packs: accept them only from these senders. The file holds the senders' public keys as `llm-cli zoo keys` prints them; repeatable. Without it, any sender is accepted; the summary always names the sender's key ID. For a pack that is not encrypted the command stops with exit code 2 (a plain pack has no sender; its summary shows the author signature). |
| `--passphrase` | Encrypted packs: ask for the passphrase instead of opening the pack with your own key. |
| `--yes` | Do not ask for a pack whose trust comes from the signed index, also a file the index lists. A file without an index entry is `local` and is always confirmed; without a terminal it is not installed. |

Behaviour:

- Installing by ID needs the network: the index is downloaded again first, and if that fails nothing is installed.
  A revoked pack is refused.
- An encrypted pack (an age file and its sender's signature, see
  [Features](Features.md#encrypted-packs-for-private-sharing)) is checked against the signature before it is
  decrypted. It opens with your own age identity (see [zoo keys](#zoo-keys)) or, with `--passphrase`, with the
  passphrase; a passphrase whose scrypt work factor is above 2^20 is refused. A pack with a passphrase opened
  without `--passphrase` says so; your own identity is read (and created on first use) only for a pack encrypted
  to keys. The Community Hub's **Import file...** opens both: it has a passphrase field and **Only accept these
  senders** key files (`--from`).
- Nothing is installed over an existing folder of the same name, also when only the case differs; remove the old
  folder first.
- Exit code 1: a check failed (the problems are listed and the quarantine folder is removed), you answered no, or
  there is no terminal for a pack that needs the question.

```bash
llm-cli zoo install my-board
llm-cli zoo install smollm2-135m-instruct-rk3588-gguf-q4_k_m --kind recipe
llm-cli zoo install --file contribution-target-my-board-1.0.0.zip
llm-cli zoo install --file target-my-board-1.0.0.lcfpack --from colleague.keys
llm-cli zoo install --file target-my-board-1.0.0.lcfpack --passphrase
```

In the GUI: **Tools > Open Community Hub**: **Install** on a row (`PACK_ID`), or **Import file...** (`--file`, with the
passphrase field and the sender key files); the summary asks with "No" as the default.

A recipe needs its target: install the target first, so the recipe is also checked against the target's
capabilities (without the target, the summary only notes that it is missing). "Build" on an installed recipe in
the Community Hub fills in the Builder, including the model's pinned commit; every field stays yours to change (the
recipe is a target template, kept while its target is selected), and `build start --recipe ID` does the same at the
command line.

### zoo verify

```
llm-cli zoo verify [PACK_FILE]
```

Without an argument it checks every installed community pack against the cached index, without downloading anything:
revoked, changed since it was installed, or licence files that do not match its pages. It prints one line per pack (✔,
or ✘ with the reason), or "No community packs installed.". Exit code 1 if a pack has a problem, otherwise 0.

With `PACK_FILE` it checks a pack file without installing it: format, file list and hashes, the checks of its kind
(for knowledge, and a target's knowledge snapshot, also its licence texts and `NOTICE`), an included author signature,
and that the privacy scrub would not change anything in it. It prints "acceptable" or every problem (exit code 1).
This form works without a keyring; the community repository's CI runs it on every submitted pack.

In the GUI: **Tools > Open Community Hub > Check installed packs** (no argument) and **Check a pack file...**
(`PACK_FILE`).

```bash
llm-cli zoo verify
llm-cli zoo verify community/contributions/contribution-target-my-board-1.0.0.zip
```

### zoo uninstall

```
llm-cli zoo uninstall PACK_ID --kind target|recipe|knowledge
```

Uninstalls an installed community pack. First it lists exactly what goes: the pack's folder with its provenance, its
import notes in the knowledge folder, and (for a knowledge pack or a target pack's knowledge snapshot) how many
excerpts only this pack holds; excerpts another pack or your own crawl also holds stay. Then it asks whether to move
everything to the trash (restorable with `llm-cli trash restore`) or delete it for good, and "Uninstall exactly N items
(size)?" with "No" as the default. Only at a terminal; without one nothing is deleted. A pack whose pages are in the
knowledge base is refused while the knowledge base is off. To install a newer version of a pack, uninstall the old one
first. Exit code 1 when nothing was uninstalled or an item could not be removed.

In the GUI: **Tools > Open Community Hub**, select the installed pack, **Uninstall...**. An AI may only ask for it
(the optional tool `remove_pack`, hidden until you enable it): you see the same list in the framework's own window
and decide, and its request only moves to the trash.

```bash
llm-cli zoo uninstall rk3588-docs --kind knowledge
```

### zoo export

```
llm-cli zoo export target|recipe|knowledge [SOURCE] --author NAME [options]
```

Makes a pack of your own work: a target (`SOURCE`: the target's folder name), a recipe (`SOURCE`: the folder of a
finished build or its `build_info.json`) or your knowledge base (no `SOURCE`). The pack is privacy-scrubbed, checked
the way an installation would check it, signed with your key and written to a folder; nothing is sent. The summary
on stdout shows the file, the key it was signed with, a diff for every file the privacy scrub changed (at most 40
lines per file) and notes.

| Argument / option | Meaning |
|---|---|
| `target\|recipe\|knowledge` | Kind of pack. |
| `SOURCE` | The target's folder name, or a build folder or its `build_info.json`. Required for `target` and `recipe` (exit code 2 without it). |
| `--author TEXT` | **Required.** Name shown as the author; a pseudonym is fine. |
| `--license TEXT` | Licence of the pack as an SPDX ID. Default `MIT`; for knowledge `NOASSERTION`, because the pages keep their owners' terms. |
| `--model-license TEXT` | Recipes: licence ID of the model (default `unknown`). |
| `--id TEXT` | Knowledge: ID of the pack (default `knowledge-` and today's date, e.g. `knowledge-20261011`). |
| `--topic TEXT` / `--target TEXT` | Knowledge: **one of them is required**: the topic its pages belong to (e.g. `llama.cpp`), or a target of this computer. The recipient finds the pages under it. Not for `target` and `recipe` (exit code 2). |
| `--to FILE` | Encrypt the pack for private sharing to the age recipients (`age1...`) in this file: what `llm-cli zoo keys` printed on the recipient's computer, or a public key from `age-keygen`/`rage-keygen`; repeatable. |
| `--passphrase` | Encrypt the pack for private sharing with a passphrase (asked twice, at least 12 characters). Not together with `--to` (exit code 2): age encrypts to keys or to one passphrase. |
| `--out DIRECTORY` | Folder for the pack. Default: `community/contributions/` in the installation. |
| `--accept-proposals` | A target, recipe or block that holds data private to this computer stops the export: a path on a network drive or an external volume, a Windows drive or share path, an internal domain (`nas.lan`, `git.company.internal`), a line of an SSH configuration or the key file of `ssh -i`. The error names every place with a proposed replacement (an example such as `/path/to/example`); this option accepts them all. Without it nothing is changed and no pack is made. Nothing private stays in a pack either way. |
| `--pr` | Hand the pack to a pull request on the community repository (see below). |
| `--yes` | With `--pr`: submit without asking after the summary. |

What goes into the pack:

- **target:** every file of the target folder. Links, special files and binary files are refused, and the target
  validators must pass, which includes a valid `capabilities:` block. The version is `metadata.version` from
  `target.yml` if it has the form `1.2.3` (a suffix such as `-rc1` is allowed), otherwise `1.0.0`. A target you
  installed from the zoo is refused: it remains its author's pack.
- **recipe:** only a finished build of a Hugging Face model whose `build_info.json` records the model's commit and
  the target's fingerprint (builds of this version). If the target is your own, the summary reminds you to export
  it too, or others cannot build the recipe.
- **knowledge:** your pages of the knowledge base (it must be enabled), privacy-scrubbed. Every page keeps its
  source address; pages without one are left out, and so are pages imported from installed community knowledge
  packs (a note says how many). A page goes in with its full text only where its licence allows passing the text on,
  with the attribution the licence requires; every other page goes in as its address and short facts (title, section
  names, technical terms). The summary lists every page with what the pack carries of it and why, and a note counts
  both ([knowledge sources](#knowledge-sources) shows the same before you export). Pages in full under a licence that
  asks for its text or permission notice (MIT, BSD, ISC, Apache-2.0, MPL-2.0, CC BY, CC BY-SA) get the canonical text
  in `LICENSES/<SPDX id>.txt` and a `NOTICE` that lists every page with its source address, copyright line and
  licence; the summary names each licence text and why. A target's knowledge snapshot gets the same in
  `knowledge/`.

The file is called `contribution-<kind>-<id>-<version>.zip`, or `<kind>-<id>-<version>.lcfpack` when it is
encrypted. Your keys are created in the secrets store on first use (see [zoo keys](#zoo-keys)). The recipient of
an encrypted pack opens it with `llm-cli zoo install --file`. A passphrase pack, or one encrypted to a recipient
made with `age-keygen` or `rage-keygen`, also opens without the framework: unzip it, then
`age -d -i key.txt -o pack.zip pack.zip.age` (`key.txt` is that identity file; omit `-i key.txt` for a passphrase;
the `age` or `rage` tool does not check the sender's signature). The age identity of `llm-cli zoo keys` stays in
the secrets store, so packs encrypted to it need `llm-cli zoo install`.

The privacy scrub replaces home folders with `~`, and IP and MAC addresses, e-mail addresses, JWTs, this
computer's host name and your user name with placeholders such as `<ip>` and `<user>`, and it redacts API keys.
Loopback addresses, image digests (`name@sha256:...`) and default accounts such as `/root` stay. Read the diff: a
script whose address was replaced may no longer work.

**Pull request (`--pr`).** After the summary the command asks "Submit this pack to the public community
repository?". If you answer no, or there is no terminal and no `--yes`, nothing is submitted (exit code 1). Then:

- With the GitHub CLI and git installed and `gh` logged in (`gh auth login`), it forks the repository named in the
  setting `community_repo` (`owner/name`), commits the pack to `contributions/<kind>/` on a new branch of your fork
  and opens the pull request with `gh pr create`.
- Otherwise, or if that fails, it opens the repository's upload page
  (`https://github.com/<owner>/<name>/upload/main/contributions/<kind>`) in your browser. Drop the file there;
  GitHub creates the fork for you.

The framework never asks for, reads or shows a token: `gh` and `git` use their own stored sign-in. Encrypted packs
are for private sharing and are never submitted (exit code 1). `community_repo` names the community repository,
`Smilez1985/Edge-LLM-Knowledge-Base`, by default; with the setting emptied the command stops with "No community
repository is configured" and exit code 1, and the pack stays in its folder. Once its contribution workflow is
published, the community repository's CI checks every submitted pack with `llm-cli zoo verify`
([CONTRIBUTING](../CONTRIBUTING.md#contributing-to-the-community-zoo)).

```bash
# A target, checked the way the community repository's CI will check it
llm-cli zoo export target my-board --author "<your name>"
llm-cli zoo verify community/contributions/contribution-target-my-board-1.0.0.zip

# A finished build as a recipe
llm-cli zoo export recipe output/build_20261011_141500/Rockchip/SmolLM2-135M-Instruct/Q4_0 \
  --author "<your name>" --model-license Apache-2.0

# Your knowledge base under an ID of your choice
llm-cli zoo export knowledge --author "<your name>" --id rk3588-notes --target Rockchip

# Encrypted for a colleague, or with a passphrase
llm-cli zoo export target my-board --author "<your name>" --to colleague.keys
llm-cli zoo export target my-board --author "<your name>" --passphrase

# Export and open a pull request
llm-cli zoo export target my-board --author "<your name>" --pr
```

In the GUI: **Tools > Open Community Hub > Export...**: a target (also one you made or installed; a community pack is
refused as here), a finished build's `build_info.json`, or the knowledge base; then the author, licence, **Pack id**
(knowledge, `--id`), **Private sharing** to the keys in key files (`--to`) or with a passphrase typed twice
(`--passphrase`), **Folder** (`--out`), **Create pack** and **Open pull request** (`--pr`: after the summary it asks
the same question, "No" is the default). Also the module wizard's last page and the Builder log's context menu.

### zoo keys

```
llm-cli zoo keys
```

Prints your public keys: an age recipient (`age1...`), to which others encrypt packs for you with
`llm-cli zoo export --to` (its private part stays in the secrets store, so a file encrypted to it with the age tools
cannot be opened), and an `ed25519:` line, which checks your signatures (others use it with
`--from`). They are not secret; save the output to a file and give it to the people you exchange packs with. The
keys are created on first use and kept only in the encrypted secrets store (names `community_signing_key` and
`community_age_identity`). A stored key that cannot be read is never replaced automatically; for a damaged one the
error message names the command that stores a new key.

In the GUI: **Tools > Open Community Hub > My public keys...** (with **Copy** and **Save...**).

```bash
llm-cli zoo keys > my.keys
```

```
# LCF public keys, key id 0123456789abcdef. Not secret: give them to people who send you
# encrypted packs (llm-cli zoo export --to) or check your signed packs.
age1<58 characters>
ed25519:<base64>
```

### zoo maintainer

```
llm-cli zoo maintainer key NAME [--save FILE]
llm-cli zoo maintainer review [ITEM] [--review-dir DIR] [--key NAME] [--trust community|verified] [--title T]
llm-cli zoo maintainer revoke KIND ID --reason TEXT [--version V | --sha256 S] [--key NAME]
```

For the maintainer of the community repository (`community_repo`), not for users. GitHub is reached with
your own GitHub CLI login (`gh`) and git, both installed and logged in (`gh auth login`); the framework never reads,
stores or shows a token. No AI client and no Ditto path reaches these commands. Every step is printed and written to
the audit log; Ctrl+C cancels before the next step, up to the last merge (after the push it also closes the
publication's own pull request and deletes its branch). A refusal says what happened on GitHub so far and the next
step.

- **`key NAME`** (once): a new Ed25519 index signing key in the OS keyring (service `lcf-community-index`). A name that
  exists is refused; a key is never replaced. It prints the entry for `configs/community_keys.yml` (valid for two
  years); `--save FILE` also writes it to a text file (an existing file is refused before any key is made). Choose a
  name that is not your personal name, for example `lcf-community-2026`: it appears in the public entry.
- **`review`** without ITEM lists the open pull requests that add packs under `contributions/<kind>/`, with the state of
  the required check `validate`, and the packs merged there but not published yet (`main:contributions/...`).
- **`review ITEM`** (a pull request number such as `7` or `#7`, or `main:contributions/KIND/FILE.zip`): fetches the
  packs of that commit into the local clone in the per-user folder, checks each one with `zoo verify` and prints every
  file of the pack (`pack.json`, `pack.sig`, each file and any other member of the pack file; hidden characters are
  shown as escapes). A pull request that also changes anything besides new packs under `contributions/<kind>/`, or
  that goes into another branch than `main`, is not published; the review names that change. With
  `--review-dir DIR` the files are written to that new or empty folder instead, for you to read there. Then it asks
  "Publish?" ("No" is the default; without a terminal nothing is published). Yes merges the contribution (only when
  its check passed and its head is the reviewed commit), moves the pack to `packs/<kind>/`, adds its index entry with
  the raw address, the trust (`--trust`, default `community`; `verified` only when someone other than the author
  reproduced the pack) and the title (`--title`, a contribution with one pack; default the pack id), raises the index
  version and time, signs `index.json` with the key (`--key`, default the one used last), commits on a new branch,
  pushes it, opens a pull request, waits for the required check and merges it. Nothing is pushed to `main`.
- **`revoke KIND ID --reason TEXT`**: revokes every version of the id, one version (`--version`) or exactly one file
  (`--sha256`, from the index), with the reason every user sees, after the question "Revoke ...?" ("No" is the
  default); the revocation goes into the signed index the same way. The entry stays, so the hub shows it as revoked.

In the GUI: **Tools > Open Community Hub > Maintainer**: **1. Create signing key...** (with **Copy** and **Save...**),
**2. Review and publish: load contributions**, **Review selected** (file list and a read-only text view), **Trust**,
**Title** and **Publish...**, **3. Revoke a published pack...**, the **Signing key name** and **Cancel**.

```bash
llm-cli zoo maintainer key lcf-community-2026 --save lcf-community-2026.public-key.txt
llm-cli zoo maintainer review
llm-cli zoo maintainer review 7 --review-dir ../review-7
llm-cli zoo maintainer revoke target Rockchip --version 1.0.0 --reason "breaks the RK3588 build"
```

---

## trash

```
llm-cli trash [list]
llm-cli trash restore ID...
llm-cli trash empty ID... | --all | --due
```

What deletions moved to the trash: built models (in the output folder's `.trash`) and knowledge snapshots
(in the personal folder's `.trash`). `list` (the default) shows each entry with its id, what it is, its size, when it
was moved there, who asked for it (`gui`, `cli`, or an AI app such as `mcp:laptop`), its reminder date and where it
came from. Nothing leaves the trash by itself: after `trash_retention_days` (default 14; an AI cannot change it) it
only reminds you.

| Command | Meaning |
|---|---|
| `restore ID...` | Puts entries back where they were; when that place is taken, next to it as `<name>-restored-<time>`. Never through a link. |
| `empty ID...` | Lists exactly these entries and deletes them for good after you confirm at a terminal (default no). |
| `empty --all` / `--due` | Lists every entry, or those past their reminder date, with a number; nothing is picked. You type the numbers, then confirm exactly those. |

No tool and no AI app empties the trash. The GUI shows the same under **File > Trash...**.

Once your knowledge base moved into the store service `llmcf-store`, the snapshots you delete there go to the service's
trash of your data: `list` shows it as a second table, `restore` and `empty` find each id in the trash that holds it, and
`empty` asks for one confirmation per trash. `--due` covers your own trash only, since the service keeps its own reminders
([decision](DESIGN.md#decision-round-155)).

```bash
llm-cli trash
llm-cli trash restore tr_0123456789abcdef
llm-cli trash empty --due
```

---

## models

```
llm-cli models suggestions [--json]
```

Lists the model suggestions of the source catalogue (`configs/project_sources.yml`, sections `tiny_models` and
`models`): exact Hugging Face ids that need no token, small models first, each with the size of its weights, the
recommended quantization, its licence and the day it was checked on the Hub. A gated model is never a suggestion. The
Builder's model list offers the same after your recent models; `--model` of `build start` takes any other Hugging Face
id or a local model too. `--json` prints the list for scripts. AI clients read it as the resource
`lcf://models/suggestions`.

```
llm-cli models take-over
```

Earlier versions of the GUI's Hugging Face browser saved their downloads in huggingface_hub's cache inside
the models folder (`models/models--<owner>--<name>/`); those models stay listed and usable. `take-over` does what
**Take over old downloads...** in **Tools > Hugging Face Model Browser...** does, through the same core calls: it
lists every file still to take over (model, file, size), asks "Copy exactly N files (size)? [y/N]" ("No" is the
default), and copies each file into `models/hf/<owner>--<name>/<first 12 characters of the commit>/`, checked against
the checksum it was downloaded with (for a cache without links, against what Hugging Face lists for that commit; in
offline mode such a file stays, with that reason). The one disk rule comes first, and the copy holds its own
reservation while it runs. Ctrl+C stops between two chunks (the files copied so far stay; the one being copied is not
kept). Each file that stays in the old cache is printed with its reason. Then it shows the full list of old copies
that can go (each model's cache folder whose every file was taken over, and the files of the cache's shared store only
they use, with full path and size), asks trash or for good, and deletes only after "Move/Delete exactly N items
(size) ...? [y/N]" ("No" is the default), audited first. Without a terminal nothing is copied or deleted. No AI tool
does this.

```bash
llm-cli models take-over
```

```
llm-cli models list [--kind KIND] [--search TEXT] [--json]
```

Every model on this computer and every build made from them, in one table, as the GUI's **Models** tab shows it: the
downloads in the models folder and the folders the AI may use, Ditto's models, the Builder's copies of Hugging Face
models, the inputs of earlier builds, the kept F16 intermediates and the finished builds. Each row has its name, kind,
format, quantization type (a GGUF file's own type from its header), size, place, date, target and board, the boards a
build was tested on, its tokenizer check and the newest benchmark here, and the full path. `--kind` is one of
`download`, `ditto`, `copy`, `archive`, `input`, `f16`, `build`; `--search` keeps the rows whose name, type, target, board or path
contain the text; `--json` prints the rows for scripts.

```
llm-cli models delete NAME...
```

Deletes rows of the list, each through its own deletion, as **Delete...** in the Models tab: a build (its folder and
golden ZIP), a download in the models folder, a kept F16 intermediate. NAME is the full path, the label or the name
`models list` shows. The full list comes first (full path, file name, size, what it is), then trash or for good, then
"Delete exactly N items? [y/N]" ("No" is the default), audited first; without a terminal nothing is deleted. Ditto's
models (`ditto models list`), files in your own folders, the Builder's copies and the inputs of earlier builds are not
deleted here. No AI tool does this.

```
llm-cli models bench NAME [--threads N] [--json]
llm-cli models bench-results [--json]
```

`bench` measures a GGUF model of the list with llama-bench on this computer, as **Build > Benchmark...**: prompt
processing (pp512) and generation (tg128) in tokens per second, three repetitions each, with the threads and the
backend. Ditto's catalogue models run natively; every other model only in the Docker sandbox with the llama-bench
built in the builder container (`ditto runtime install --placement container`), because a model made for a board,
measured here, says how fast this computer is, not the board. `--threads` sets llama-bench's threads (0: its own
choice). Ctrl+C stops it. The run is kept; `bench-results` lists the kept runs, newest first. A board is measured with
`device runtime verify DEVICE --bench-model PATH`.

```bash
llm-cli models list --kind build
llm-cli models bench ~/llmcf/models/hf/owner--model-GGUF/0123456789ab/model-q8_0.gguf --threads 4
llm-cli models bench-results
```

```
llm-cli models compare NAME... [--base NAME] [--json]
```

`compare` measures the quality of GGUF models of the list by their perplexity (lower is better) on the auto-tuning's
fixed evaluation text (public-domain prose in English and German, checked by its sha256, never the calibration text),
with the tuning's context of 512 tokens and its 16 chunks, and ranks them; with `--base` (for example the F16 or a Q8_0
of the same model) each gets its ratio to the base. A model whose measurement failed is listed with its reason after
the measured ones. Ditto's catalogue models run natively; every other model only in the Docker sandbox with the
llama-perplexity built in the builder container. It is for models already built; a model not built yet is measured by
the auto-tuning (`build tune start`), which quantizes the candidates itself and compares them by KL divergence. In the
GUI: **Compare Quality...** in the Models tab (tick the models, choose the base, **Compare**).

```bash
llm-cli models compare model-Q4_K_M.gguf model-Q5_K_M.gguf --base model-Q8_0.gguf
```

```
llm-cli models archive write OWNER/NAME [--revision REV] --to FILE
llm-cli models archive take FILE [--sha256 HEX] [--from KEYFILE]...
llm-cli models archive list [--json]
llm-cli models archive delete OWNER/NAME@COMMIT...
```

A model archive (`llmcf-model/1`, a `.llmcfmodel` file) carries one Hugging Face model at its exact commit to a
computer without a network, as **Build > Model Archives...** (also in the Models tab) does. `write`, on a computer with a network,
looks the commit up (`--revision`: a commit or a branch; left out, the default branch now), fetches exactly the files a
build of it stages (no GGUF, ONNX or TensorFlow copies, no pickle weights beside safetensors, no hidden files: the
weights, `config.json`, `generation_config.json`, the tokenizer files, the chat template and the model card) into the
Builder's copy of that commit, and writes the archive: the files stored as they are, a manifest with the licence and
gating of the model and of its base models and a sha256 per file and one over the whole, signed with your own key (the
key packs are signed with; `zoo keys` prints its public half). A gated, restrictive or unknown licence is shown first
and asked at a terminal ("No" is the default; without a terminal nothing is written); a gated model needs your stored
Hugging Face token to have passed its gate. It prints the file's sha256 and the key id. Offline mode refuses it.

`take`, on the computer without a network, checks the archive in a quarantine folder before anything uses it: the
file's sha256 when you give `--sha256`, the zip's layout (no link, folder, encrypted or unlisted member, every size the
manifest's), the manifest, the signature (required; with `--from` the public keys `zoo keys` printed on the writing
computer, it must be that key), then every file's sha256. On any problem nothing stays. Then it shows the repository,
commit, files, size, signer and the licences, and asks "Accept this licence and take the archive in? [y/N]", only at a
terminal; there is no option that skips it. The files go to `models/archives/<owner>--<name>/<commit>/`; the same
commit again is refused. A build then names the model as `OWNER/NAME@COMMIT` (or `--model OWNER/NAME --revision
COMMIT`) and uses these files without any request to Hugging Face, also online. `list` shows the archives taken in
(`--json` for scripts), `delete` removes them through the deletion question (trash or for good, "No" by default). An
archive is never uploaded by any command, and no AI tool writes, takes in or deletes one.

```bash
llm-cli models archive write HuggingFaceTB/SmolLM2-135M-Instruct --revision 12fd25f77366fa6b3b4b768ec3050bf629380bac --to ./smollm2
llm-cli models archive take ./smollm2.llmcfmodel --from ./online-keys.txt
llm-cli build start -m HuggingFaceTB/SmolLM2-135M-Instruct@12fd25f77366fa6b3b4b768ec3050bf629380bac -t ARM64 -f gguf
```

---

## Known limitations

- `build start --optimization` has no effect on Rockchip builds (the scripts have no matching setting);
  `--parallel` is deprecated and has no effect.
- Of the `config repos` overrides only the one of llama.cpp has an effect (where the image fetches the pinned
  commit from); the others reach builds as `<NAME>_REPO_OVERRIDE`, but the Rockchip scripts do not read them.
- `deploy package --docker` is experimental.
- There is no CLI command yet to choose Ditto's provider permanently; use the GUI, `config.yml` or
  `LLM_FRAMEWORK_AI_PROVIDER` (`ditto login` signs in but does not switch the provider). Browser and cloud
  sign-ins (OAuth, AWS, Google Cloud, Azure) come later ([roadmap](ROADMAP.md)).
- The community repository is set (`community_repo`: `Smilez1985/Edge-LLM-Knowledge-Base`), but its contribution
  workflow, signed index and maintainer key are not published yet (`community_index_url` is empty,
  `configs/community_keys.yml` lists no key): `zoo list` shows only installed packs, and `zoo install <id>` stops
  with a message. Packs can be shared as files.
- There is no CLI command for Deep Ingest (adding documentation pages to the knowledge base); it runs in the GUI's
  module wizard (**Tools > Create Hardware Module...**).
