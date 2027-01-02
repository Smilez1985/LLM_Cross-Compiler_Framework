# Changelog

All notable changes to this project are documented in this file: only finished work, wired, tested and
committed together with its code. German version: [CHANGELOG_DE.md](CHANGELOG_DE.md).

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html). One point differs on
purpose: there is no `[Unreleased]` section. Every entry starts with its time stamp and version
(`` `YYYY-MM-DD HH:MM UTC` · `vX.Y.Z` ``) and is written under the version it lands in. Planned work is listed in the
[roadmap](docs/ROADMAP.md), not here; how the framework is built and why is in the [design](docs/DESIGN.md).

## [3.4.0] - 2027-01-02

### Added
- `2027-01-02 00:38 UTC` · `v3.4.0` **More Orange Pi boards have their profile** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-174)): the generic ARM64 target builds GGUF models and llama.cpp for four more chips, `sun60i-a733` (Orange Pi 4 Pro, Zero 3W, Zero 4), `sun55i-t527` (4A), `rk3399` (4, 4B, 4 LTS, 800) and `sun50i-h6` (3, 3 LTS, Lite 2, One Plus, and the H5 and A64 boards). Radxa's Cubie boards with the same chips use them too. The lists of known boards also name the CM5 Tablet, Tab, 900, AI Max, 4 Ultra, Zero 3W Pro, CM4, 400, Zero 3 Plus and 3 Plus. The NPUs of the A733 and T527 are not used. Built from each chip's data, not yet run on one of these boards.
- `2027-01-01 22:18 UTC` · `v3.4.0` **An RKLLM model brings its runtime to the board** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-175)): a package with a `.rkllm` model carries the RKLLM runtime of its version, 1.3.1 or 2.0.0, with Rockchip's licence. `deploy.sh` puts it into a folder of its own beside the models, so both versions work side by side and the board's own libraries stay untouched, and prints the command that starts a program with it. Leave it out with `deploy package --no-runtime`, the box in the Deployment tab or `include_runtime` in the AI's tool. Before a model for the NPU is uploaded, the framework probes the board: a model whose format does not run on its chip, for example RKLLM on an RK3566, is refused with the way on. Checked with Rockchip's released libraries, not yet on a board.
- `2027-01-01 19:19 UTC` · `v3.4.0` **An RKLLM model goes to a board only when the board's runtime can load it** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-175)): the version is read from every `.rkllm` file, your own or somebody else's, and compared with the board's last hardware probe. When the runtime is of the other major version, a deploy is refused before anything is packaged or uploaded, in the GUI, in `llm-cli deploy run` and for an AI before it asks you, and the text names both versions. `deploy.sh` checks the board's libraries once more before it installs the model; `RKLLM_RUNTIME` names one in another folder. A runtime that is not known is a note, not a refusal. Checked against Rockchip's released libraries, not yet on a board.
- `2027-01-01 17:26 UTC` · `v3.4.0` **RKLLM models are built with RKLLM-Toolkit 2.0.0 or 1.3.1, whichever fits the board** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-175)): a model runs only with a board runtime of the same major version, so the Builder, `build start --toolkit` and `build preflight --toolkit`, recipes and the AI's tools let you pick the line; without a choice a build takes 2.0.0. With 2.x the RK3588 gets the 4-bit types `w4a8` and `w4a16`. The check before a build warns about a board runtime of the other line and about an NPU driver below 0.9.8. File, folder and `build_info.json` name the version, and a recipe keeps it. No conversion with 2.0.0 has been run on a real model yet.
- `2027-01-01 12:24 UTC` · `v3.4.0` **Ditto's question before a tool shows what the AI provider did not see** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-114)): with a cloud provider, the dialog underlines the arguments the provider knew only as placeholders, and a line names their kinds with a count. A secret's placeholder is underlined as well, because the tool gets the placeholder and not the value. `llm-cli ditto ask` prints the same lines under its question.
- `2026-12-31 22:27 UTC` · `v3.4.0` **Ditto's archive goes to another computer as a signed file, and an import never replaces an entry** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-173)): Export as File... in the archive's window, or `llm-cli ditto archive export --to FOLDER --format file`, writes the whole archive into one file signed with your own key. Import File... or `llm-cli ditto archive import FILE` first shows who signed the file and what each entry would do, and saves what the archive holds as a snapshot. A file signed with your own key keeps your confirmations; the other computer needs the same signing key in its vault. From any other file every entry comes in unconfirmed, names the file, and its sources count for nothing until this computer finds them itself. Remove a File's Entries... or `llm-cli ditto archive remove-file NAME` takes out what such a file brought. The file is yours and is never handed to the community; no AI exports or imports one.
- `2026-12-31 18:08 UTC` · `v3.4.0` **Ditto's archive can be saved as a snapshot and restored** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-173)): Make Snapshot in the archive's window, or `llm-cli ditto archive snapshot`, saves the whole archive with your confirmations and the copies kept for undoing. Restore Snapshot... or `llm-cli ditto archive restore NAME` puts it back: you see what the snapshot holds beside what the archive holds now and are asked first, the file is checked, and what it replaces is saved as a snapshot before. It also works after a change of the embedding model or of the store; the texts are then embedded again. The snapshots lie beside those of the knowledge base, which are listed, exported and deleted in the same window. Only you make and restore one, never an AI.
- `2026-12-31 13:38 UTC` · `v3.4.0` **Ditto's archive learns the proven facts of Ditto's own answers** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-172)): when an answer rested on public web pages of your knowledge base, Ditto's model is asked once more in the background which facts those pages state, at most five. The framework takes only a fact whose value stands in the answer and in a quote it finds on the stored page, and writes the sentence itself; the entry is unconfirmed and never replaces another. Your question and the conversation are not sent for it. The Ditto console and `llm-cli ditto ask` name what was stored and the tokens used. It is on by default; Take proven facts from Ditto's answers in the archive's window or `llm-cli ditto archive answers off` switches it off.
- `2026-12-31 09:36 UTC` · `v3.4.0` **A fork of llama.cpp can be taken over into a hardware module, on llmcf's version** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): when a variant in Ditto's archive comes from a fork, Take Over a Fork... in the edit window of a module, or `llm-cli module edit --fork`, brings the fork's changes to the llama.cpp version llmcf builds and adds them as a patch. The framework merges them; Ditto writes only the lines that the fork and llama.cpp both changed, and you see in which files. Nothing is saved before your yes, and a fork is taken over whole or you read why not. After a completed build with a board package the archive marks the variant as working with that version; how the programs run on the board, the build does not say. With this the variants of Ditto's archive are complete.
- `2026-12-31 08:47 UTC` · `v3.4.0` **A hardware module can carry its own patches of llama.cpp** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): patch files in `modules/patches/` are checked with the module, applied by the target stage to a copy of the llama.cpp source, and the board's `llama-cli` and `llama-server` are built from it; the package names each patch with its SHA256. Conversion and quantization stay unpatched, and a patch that does not fit stops the build. Add and remove them with Add llama.cpp Patch... and Remove Patch in the edit window, or `llm-cli module edit --patch` and `--remove-patch`. It is the basis for rebuilding a fork on llmcf's current version.
- `2026-12-31 07:42 UTC` · `v3.4.0` **Ditto's archive knows how a fork differs from its upstream** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): when a value comes from a fork of a project llmcf uses, its variant shows the upstream commit the fork was made on with tag and day, how far it is ahead and behind, whether it was made for an older version than llmcf's, the changed files and its newest commits. The fork is stored as a public page with its changes, so that Ditto can quote the change that explains the value. Being made for an older version never counts as broken. Ditto > Upstream Issues... and `llm-cli upstream fork` show the differences to you, `search_upstream` to Ditto, which asks you before each fork. It ran against a simulated GitHub, not yet against the real one.
- `2026-12-31 05:12 UTC` · `v3.4.0` **An issue or a pull request can be a source of Ditto's archive** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): when Ditto proposes a claim from one of a project llmcf uses, or of a fork of one, the framework reads it from GitHub, stores it in the knowledge base as a public page and checks the quote against it; a page that does not hold the quote is not stored. The archive shows whether it was open, closed or merged, with the day it was read. Your setting for `search_upstream` decides whether GitHub is read, a fork is asked each time, and in offline mode nothing is read. Ditto > Upstream Issues... and `llm-cli upstream pull` now show a pull request's commits too.
- `2026-12-31 04:29 UTC` · `v3.4.0` **A different value in Ditto's archive is a variant with its reason** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): a value that differs from the manufacturer's stays beside the entry with why it differs, what it applies to (a board, a chip, a kernel, a distribution, a version) and whether it still works. Ditto records each only with a quote from a stored page and asks for the reasons still unknown in the questions of the hardware probe. You see the variants in Ditto > Ditto's Archive..., in `llm-cli ditto archive show`, in the Markdown export and through `search_knowledge`, and you confirm, take back or remove one on its own (`--variant VALUE`). When a variant applies to your hardware, Ditto names it before it uses the entry's value, in the module wizard and in `llm-cli module propose-values`, and you take it instead with one click.
- `2026-12-30 23:46 UTC` · `v3.4.0` **Switch a board between OpenSSH and Dropbear at any time** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [decision](docs/DESIGN.md#decision-round-171)): Boards > Boards and Devices... > SSH server... and `llm-cli device ssh` change the SSH server without pairing the board again; on a board with Dropbear the upgrade to OpenSSH comes first. The new server starts beside the old one, you confirm its host key, and only after the framework's key signed in there you decide whether the old one keeps running as your fallback, is switched off, or Dropbear is removed. When the server in use does not answer but the fallback does, the framework asks you whether to use it; it never changes by itself. It ran with a real OpenSSH, a real Dropbear and a real sudo in both directions; no board has run it yet.
- `2026-12-30 13:35 UTC` · `v3.4.0` **Every window speaks the language you chose** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): about 450 texts that stood in English in the code of the windows are now English and German: the AI settings, the tool permissions and the folders the AI may use, Deep Ingest, the Builder, Deployment, the Community Hub with its export, the Hugging Face browser, the approvals, the main window's status bar and notices, and the file dialogs. A few sentences from the framework's core are still English and follow next. A test refuses a new text written in a window's code.
- `2026-12-30 12:38 UTC` · `v3.4.0` **DeepSeek as a provider of its own, and the balance of every provider you are signed in to** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-169)): pick DeepSeek in the AI settings or sign in with `llm-cli ditto login deepseek`; `deepseek-flash` is the default, `deepseek-v4-pro` is suggested beside it. The sign-in card says that DeepSeek processes and stores data in the People's Republic of China and uses them to improve its models, with its policy as the source; the privacy filter applies. A rejected key names the key page, an empty balance the page to top it up, and you can change to DeepSeek in the middle of a conversation with tools. **Balance:** the new tab in Security > Sign-in Overview... and `llm-cli ditto auth balance [PROVIDER]` show what is left on each cloud account, with the source of every number and the euro value in brackets; a provider that tells no balance over its API is named with its page. A German window shows the balances and the providers' names and notes in German. Only you read it, never an AI. Not tried with a paid key yet: checked against the examples on DeepSeek's own pages.
- `2026-12-30 08:04 UTC` · `v3.4.0` **The Linux uninstaller also removes the installation itself** ([design](docs/DESIGN.md#installer-platforms-and-dependencies), [decision](docs/DESIGN.md#decision-round-168)): `sudo ./scripts/uninstall.sh` shows the installation folder with everything in it, the launcher and your menu entry, and removes them only after your yes. Files the installer did not bring are named; you back them up into your home, keep them or let them go. Only after that yes come the service, the account and the packages, so without an answer nothing is removed any more; until now the service went at once. Your folder `~/.llm-framework` has a question of its own: keep, set aside or remove. An installation under the old name is asked about separately, the group `llmcf` goes when nobody is left in it, and the data in `/var/lib/llmcf` stay. What could not be removed is listed at the end, with exit code 1.
- `2026-12-29 19:33 UTC` · `v3.4.0` **The framework's accounts and models can be removed from a board** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-166)): `llm-cli device accounts remove` and Boards > Boards and Devices... > Accounts... remove `llmcf-deploy`, `llmcf-engine` with the runtime it runs, or the models you pick. Each needs your own account on the board and its password once; you see the full list first, and "No" is the default. Before `llmcf-deploy` goes, the framework gets its way in through your account and signs in there; when that does not work, nothing is removed. The models stay and belong to you. `llmcf-engine` stays while a bundle uses it or a program of yours runs from the runtime. No right for a removal is kept on the board, so neither the framework's key nor an AI can start one.
- `2026-12-29 18:37 UTC` · `v3.4.0` **The framework's accounts on a board are shown, and their password can be read and changed** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-166)): `llm-cli device accounts` and Boards > Boards and Devices... > Accounts... say which account the framework signs in with, which accounts it has on the board, who uses them, whether their files still belong to whom they should and whether your vault holds the password of `llmcf-deploy`. You can show that password again, only at a terminal or in the window and always with an entry in the audit log, and change it to a new random one or one you type. The board gets the new password at once when it answers, else at the next contact, with the old one as proof; until then the old one stays valid and stored. Mojo warns when a file belongs to somebody else or the password is missing. An AI reads only whether the framework signs in with its own account or with yours.
- `2026-12-29 16:50 UTC` · `v3.4.0` **The framework can get its own account on a board** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): when a board is paired, a scan and a deploy ask in the CLI and the GUI whether the framework signs in as its own account `llmcf-deploy` instead of yours; "No" is the default. The account gets a random password for each board, which you see once and your vault keeps. The framework uses it to open root for its own work, with a deadline the board enforces, and closes it at the end; your account, your password and the root password are not changed. Your account's key line goes only after the new account signed in, and a step that fails is taken back. A board paired with the probe kit or by code is asked at its first sign-in. Packages with Docker images still go to the board with your own account, since the new one may not use Docker.
- `2026-12-28 14:45 UTC` · `v3.4.0` **Your records move into `llmcf-store`** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): the first start of the GUI or the first `llm-cli` command at a terminal offers it, in one window with the moves of your knowledge base and your vault when they are due, until you answer no; at any time it is Help > Framework Log... > Move into llmcf-store... or `llm-cli logs move`. Afterwards you get the deletion plan of the old copy in your own folders (also `llm-cli logs delete-old`), the trash or for good; it names what the service did not take. Mojo says where your records are and what still waits on your disk to be handed in. From the move on no program of your account can change the builds, jobs, logs and audit entries Mojo and Ditto learn from.
- `2026-12-28 14:24 UTC` · `v3.4.0` **Every part of the framework finds your records in `llmcf-store` once they moved** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): builds and their logs, jobs, fix proposals, benchmark results, the audit log and the framework's log are then written and read there, by the GUI, the CLI, Mojo, Ditto and AI apps alike, and a program that runs during the move follows it. While the service does not answer, no build or job starts without its record, and you read why; what only reports waits on your disk and is handed in later; lists and Mojo say that they could not read the records instead of showing none. A build that could not start is no longer left as queued. This takes effect with the move, which the next part offers.
- `2026-12-28 13:18 UTC` · `v3.4.0` **`llmcf-store` can take over your earlier records** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): your build requests, builds with their full logs, jobs, fix proposals, benchmark results, audit log and `framework.log` can move into the service, compared by number and checksum and marked as from before the service. The earlier audit log stays readable behind the new one, together with what its check found. Your own copy is not changed. The framework does not offer the move yet; that comes with the last part of this step.
- `2026-12-28 11:10 UTC` · `v3.4.0` **`llmcf-store` can keep the framework's log** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): Mojo and Ditto act on what stands in `framework.log`, so in the service no program of your account can change a line that is there. Each program writes its entries first to a small private file in your state folder and hands them in every 2 seconds, an error at once; logging never waits for the service. What a crash or an outage leaves behind, the next program hands in. The framework itself keeps writing its log in your own account until your records move, the last part of this step.
- `2026-12-28 00:12 UTC` · `v3.4.0` **`llmcf-store` can keep your jobs, the fix proposals of AI apps and your benchmark results** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): an ended job, a proposal and a result never change there. The service checks a fix proposal again for dangerous commands, so no program can slip one past the framework. A benchmark measured while the service does not answer waits in your state folder and is handed in later; a job whose program crashed is shown as failed instead of running forever. Only you delete these records. The framework itself keeps them in your own account until your records move, a later part of this step.
- `2026-12-27 19:01 UTC` · `v3.4.0` **`llmcf-store` can keep the records of your builds with their full logs, and Ditto's archive can check against them** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): only the program that opened a build's record can continue it, and an ended one never changes. A build never waits for the service while it runs: what the service did not take yet lies in your state folder and is handed in later, also after a crash. For a lesson from a build, the archive compares what the service's own record of that build says, so a changed file in your account teaches Ditto nothing false. Only you delete a record with its log, never that of a running build. The framework itself keeps its build records in your own account until your records move, a later part of this step; the check begins then too.
- `2026-12-27 18:38 UTC` · `v3.4.0` **The full log of every build is kept until you delete it** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): until now a build's log was gone when the program that ran it closed. Each line is now written to your per-user folder while the build runs, with secrets redacted. A log keeps at most 16 MiB, its first 4 and its last 12, and says how many lines it left out between them. `llm-cli build logs list`, `show` and `delete` and **Build History... > Logs...** list, show and delete them; only you delete one, into the trash or for good, and never that of a running build. AI apps read the log of a build another program ran with `read_build_log`, which only gave its status before.
- `2026-12-27 16:49 UTC` · `v3.4.0` **`llmcf-store` can keep the audit log of the tool calls; the first part of the step for the records Mojo and Ditto learn from** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): the log lies in your folder in the service as a chain whose key only the service has, so no program of your account can change or remove an entry, only add one. Each entry carries the service's own time, and its arguments are redacted and cut before they leave the program that made the call. A call that changes something still runs only once its start is recorded; when the service does not answer for 30 seconds, it does not run. The end of a call waits in your state folder instead and is handed in later, marked as late and written only once. Only you put the log aside, and the new one names the old. The framework itself keeps writing its log in your own account until your records move, a later part of this step.
- `2026-12-27 10:45 UTC` · `v3.4.0` **Your credential vault moves into `llmcf-store` with your yes; the secrets' step is complete** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-160)): the GUI offers the move when it starts, and the first `llm-cli` command at a terminal asks for it, until you answer no. When your knowledge base's move is due too, one window offers both, each with its tick box and a no of its own; the knowledge base goes first. You find it at any time under Security > Secrets... > Move into llmcf-store... and as `llm-cli secrets move`. Your own vault is held while it moves. Programs that are already running use the service from then on without a new start, a change that waited is made in the service, and the old vault takes no change any more. After the move, Delete the old vault... and `llm-cli secrets delete-old` show its deletion plan: to the trash or for good, recorded in the audit log first, nothing without your yes. Its key leaves the system's keyring only when the vault file is deleted for good, so a restored one still opens. Mojo Oracle says where your vault is, and now names the command for the knowledge base's move too. The MCP server, Ditto and scripts never begin the move.
- `2026-12-26 22:51 UTC` · `v3.4.0` **Once your vault moved into `llmcf-store`, your AI providers and your Qdrant server are used with your keys there; the last part of the switch** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-160)): your process no longer reads your AI provider keys, your sign-ins or your Qdrant key. It passes a stand-in instead, which is no secret, and the service puts your key into each request and sends it only to the hosts it was stored for (`x-api-key` for Claude, Bearer for OpenAI-compatible APIs, `api-key` for Qdrant). A sign-in is renewed inside the service. The expert's balance check with the call's own key goes through the service too. A key you store after the move gets the hosts of its server address, else of its provider. This also fixes the case where a sign-in saved after the move without an address got no hosts at all. A key you type into the sign-in check is still checked over your own connection. With your own vault nothing changes. Every part of the framework now uses the service once your vault moved; the move itself does not start by itself yet.
- `2026-12-26 20:07 UTC` · `v3.4.0` **Once your vault moved into `llmcf-store`, Hugging Face is used with your token there; the switch's part for Hugging Face** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-160)): your process passes a stand-in instead of your Hugging Face token, which is no secret. Model look-ups, the build plan, the Builder, the browser's downloads, the archive and the AI tools all use it. A request with the stand-in goes through the service, which puts your token in its place and sends it only to huggingface.co. A redirect to the Hub's file storage goes out over your own connection, without the stand-in and without your token. When the token is sent stays as before: only for gated or private repositories, or after Hugging Face refused a request without it. With your own vault nothing changes. The AI providers and Qdrant follow in the next part, and the move still begins only after it.
- `2026-12-26 17:35 UTC` · `v3.4.0` **Once your vault moved into `llmcf-store`, GitHub, the web search, the model ranking, the balance check and your keys use it there; the first half of the switch** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-160)): at its start the framework sees from the marker of the move whether your vault is in the service, and then uses it there. If the place cannot be told, it uses the service, never the old copy. A call that needs a secret names it, and the service adds it and sends the call, so your process never holds the value. This covers GitHub's reader and the pull-request writer, the search APIs, the ranking's key and the balance keys of their own. Your signing key and age identity are used in the service for packs, boards, archives and `llm-cli zoo keys`. The status and the Hugging Face dialog check only whether a token is stored. The balance check notices a new key by a tag the service gives in its list, never by the key itself. A secret you store after the move gets the hosts its use sends it to, as at the move. With your own vault everything works as before. Hugging Face, the AI providers and Qdrant follow in the next parts, and the move still begins only after them.
- `2026-12-26 13:51 UTC` · `v3.4.0` **`llmcf-store` can take over your vault with each secret bound to its hosts; the first part of the vault's move** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-160)): your process hands every secret and sign-in of your vault to the service in parts. Each one is bound to the hosts its use sends it to at the move, read from the tables of the parts that send it (Hugging Face, GitHub, the search, rating and balance APIs, your Qdrant server, each provider's address or the address a sign-in was stored for). The names handed out, the pack keys and your own names move without hosts. The service compares the count and the sha256, writes every entry, reads each back, and only then marks the vault as moved. Every moved name is an entry of its own in your audit, never with its value. Your own vault stays as it is. Nothing starts the move by itself yet, and nothing uses the moved vault before the switch.
- `2026-12-26 11:20 UTC` · `v3.4.0` **`llmcf-store` hands out a secret only for an ACP agent's keys and the doorbell's password, each time recorded; the fourth part of step (3)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-159)): the one request that returns a secret's value serves only these two uses and only their names (`acp/<agent>/<VARIABLE>`, `mqtt_password`); every other name is refused, and so is a secret bound to hosts, which leaves the service only through its forwarder. Every handout, also a refused one or one of a name that is not stored, is an entry of its own in your audit, never with the value. Starting an agent and the doorbell read their secret through one function that works with your own vault and with the one in the service, under the same rules. Nothing switches over yet: the framework uses its own vault until the vault's move (part 3e).
- `2026-12-26 03:33 UTC` · `v3.4.0` **`llmcf-store` signs and decrypts with your keys itself, and only their public halves leave it; the third part of step (3)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-159)): your signing key (packs, what is sent to boards, model archives) and your age identity (packs encrypted to you) are kept in your vault in the service and made there on first use; a damaged key is never replaced. The service gives your public keys, signs the bytes it is given, and opens the payload of a pack encrypted to you after your process checked the sender's signature; large data goes up in parts and is taken only when its size and sha256 match. Every signature and decryption is in the summary of uses, every key made an entry of its own, never a key or the data. The framework's signing of packs, boards and model archives works unchanged with the key in the service. Nothing switches over yet: the framework uses its own vault until the vault's move (part 3e).
- `2026-12-25 15:27 UTC` · `v3.4.0` **`llmcf-store` sends calls over HTTP with your secret itself, and only to the host it was stored for; the second part of step (3)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-159)): a call that needs a secret names it, and the service adds it and sends the call: only to a host and port the secret was bound to when it was stored, only to addresses checked when the connection opens (never a cloud metadata service; plain http only inside your own network), never following a redirect. The answer streams back while it arrives, with the secret taken out, so a host that echoes the request cannot hand it to your programs. A sign-in's access token is renewed in the service before it runs out. The record of your secrets notes the first use of each secret by each process, then a count per hour, and every refused call and every renewal, never a value. Sign-ins that need each request signed (AWS, Google service accounts) are refused: no provider of the framework uses them yet, and their signing comes into the service with the provider that needs it. Nothing switches over yet: the framework sends its calls itself until the vault's move (part 3e).
- `2026-12-25 08:08 UTC` · `v3.4.0` **`llmcf-store` keeps a vault of secrets for each person, and no answer of it carries a value; the first part of step (3)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-159)): the service keeps your vault in your folder there, encrypted, and its key in a folder of its own that you cannot reach: on Linux a file only the account `llmcf` reads, on Windows a file protected in addition with DPAPI of that account. Secrets are stored, listed with the hosts they were stored for, deleted and their status asked over the service's protocol; a value never comes back. A secret can be bound to its hosts when it is stored (a changed host needs the secret again). Every change is recorded in your folder with who made it, the name and the hosts, never the value. A key file that cannot be protected or opened is never replaced by an unprotected one; the service says why the vault cannot be used. Nothing switches over yet: the framework keeps its vault in your own account until the vault's move (part 3e); the forwarder for calls over HTTP, the cryptography in the service and the two handouts come before it (parts 3b to 3d).
- `2026-12-25 03:14 UTC` · `v3.4.0` **The move into `llmcf-store` begins by itself when you start the GUI or the CLI; part (2d), and with it step (2), is complete** ([CLI](docs/CLI_Usage.md#knowledge-move), [design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-156)): while the move is offered, the GUI opens its window when it starts (after the offer to take over what an earlier version left in the installation folder), with a line saying it opened by itself, and the first `llm-cli` command at a terminal asks the move's questions before it runs. Your no (closing the window without starting the move, or no at the terminal) is kept in your state folder, so it is not asked at start again; Tools > Knowledge Snapshots... > Move into llmcf-store... and `llm-cli knowledge move` still offer it. A move that failed, or Ctrl+C at a question, is no answer and is asked again at the next start. The MCP server, the editors' agent (`llm-cli acp`), Ditto, scripts and output piped into another program never begin it.
- `2026-12-21 18:05 UTC` · `v3.4.0` **Obsidian keeps its settings in your vault in `llmcf-store`; the second part of the last piece of part (2d)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-156)): once your knowledge base is kept in the Markdown vault in the service, the vault's `.obsidian/` folder is the one place there you write. The service makes it as soon as the vault is there and sets its rights again on every call: on Linux an ACL gives you and the service everything and the group `llmcf` and others nothing; on Windows you get modify beside what the folder inherits. Something else in its place is left as it is and named, and the service never reads what is in the folder. A move into the vault (Tools > Knowledge Snapshots... > Move into llmcf-store... or `llm-cli knowledge move`) takes Obsidian's settings of your own vault along, only into an empty folder and without links, and says how many files it took. Mojo Oracle warns (`store.folder`) when the folder cannot be made writable for you.
- `2026-12-21 14:04 UTC` · `v3.4.0` **Move your knowledge base into `llmcf-store` yourself, and delete the old copy when you want; the first part of the last piece of part (2d)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-156)): Tools > Knowledge Snapshots... > Move into llmcf-store... and `llm-cli knowledge move` offer the move wherever the service is set up and answers and your data did not move yet. They say what moves, ask for your yes to the move and to the service's embedding model when it still has to be downloaded ("No" is the default), show each phase, and ask for each snapshot in your own folder whether it is kept (the default), recomputed in the service or taken over as it is. Your own knowledge base is held for the whole move, so nothing is written into it meanwhile; once the data moved, the old copy never opens again in any program, and a running framework switches to the service at its next use. A snapshot you kept stays listed as still in your own folder and can move later (`llm-cli knowledge snapshots move-old`, Move ticked into llmcf-store...) or be deleted (`llm-cli knowledge snapshots delete-old`, Delete ticked old snapshots...). The old copy (the Qdrant Edge storage, the vault, the storage of earlier versions and the records that moved) has its own deletion plan, offered after the move and at any time later by Delete the old copy... and `llm-cli knowledge storage delete-old`: into the trash or for good, audited first, and nothing is deleted while another framework program still holds it.
- `2026-12-20 23:41 UTC` · `v3.4.0` **Ditto's offers to the archive wait for `llmcf-store` instead of being lost** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-155)): once your data moved into the service, an offer Ditto's archive learns from a tool result or the end of a build is kept in your own state folder when the service did not answer for 30 seconds, and handed in once it answers again: the oldest first, each checked by the service with every rule of the archive as it would have been at once. While offers wait, a new one is kept without the 30 seconds; the framework asks the service again every minute and after each start. Only one of your processes hands them in at a time, an offer leaves the folder only after the service took it, and at most 1000 are kept. Your own actions and an AI's calls are never kept: they say that they did not run. Mojo Oracle says how many offers wait (`store.waiting`).
- `2026-12-20 21:00 UTC` · `v3.4.0` **Once your data moved, the framework uses `llmcf-store`; the second piece of part (2d)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-155)): the GUI, the CLI, the MCP server and Ditto use the knowledge base, Ditto's archive, the corrections, the snapshots and their trash in the service as soon as the marker of the move is in your folder there. Your own process reads that marker, so the decision needs no running service; where it cannot be read and the service does not answer, the framework never falls back to the old copy in your account. Tools > Knowledge Snapshots... and `llm-cli knowledge snapshots` list, delete and export the service's snapshots with its disk line, an AI's restore measures the service's disk, and File > Trash... and `llm-cli trash` show your own trash and the service's trash of your deleted snapshots side by side. A knowledge pack, a source found by its id and your actions on Ditto's archive (with the channel they come from) work as before. When the service does not answer, a request waits up to 30 seconds while the system restarts it and then says plainly that it did not run; a call that broke off after it was sent is never repeated. Knowledge packs are not imported at start while the service does not answer. Converting the old storage and deleting a store not in use are not offered after the move: the old copy in your folder stays as it is until a later version offers its removal. Nothing starts the move yet.
- `2026-12-20 15:14 UTC` · `v3.4.0` **Your knowledge base can move into `llmcf-store`, checked; the first piece of part (2d)** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-153)): your own process hands the service what your account holds, in parts: the knowledge base and Ditto's archive with their vectors, your record of corrections and the record of your last change of store. The service compares the counts and content hashes with what was sent, then computes about 2 % of the vectors itself, drawn at random so the sender cannot know which: when every one matches it keeps the vectors handed over, when one differs it computes all of them. It writes them, checks every point by its id and fields and a sample by a search for its own text, indexes the framework's own documents itself from its installation (those points never leave your process), makes its first snapshot and only then marks your data as moved; anything that does not match moves nothing, and a new move starts afresh. The Markdown vault moves its pages without vectors. Your old snapshots move one by one as you choose: they stay in your folder, move with vectors the service computes, or move as they are. Nothing in your own account is changed. Mojo Oracle says whether your data moved, when, how and with which first snapshot. Nothing starts the move yet, and the framework keeps using the knowledge base in your own account until the switch.
- `2026-12-19 18:42 UTC` · `v3.4.0` **Corrections and the Markdown export of Ditto's archive go through `llmcf-store`; part (2c), Ditto's archive, is complete** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the last piece of part (2c). A correction Ditto proposes for an archive entry (delete it, or correct it with its value, its sentence and public https sources) is checked in the service and carried out only on the entry you were shown and accepted; if the entry changed since, nothing changes. The entry as it was stays in your record of corrections, so your Undo puts it back in the service, and a copy the correction kept of your confirmed text goes away again. The Markdown export of the archive is written by your own process into the folder you choose, with the framework's one Markdown writer, from the entries the service hands over in parts, so the service never writes into a folder of yours; with the Markdown vault it is refused as before (the archive is Markdown there already). Until the switch (2d) the framework keeps using the archive in your own account.
- `2026-12-19 16:42 UTC` · `v3.4.0` **Your actions on Ditto's archive go through `llmcf-store`** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the second piece of part (2c). Confirming an entry, taking a confirmation back, deleting an entry or a copy, undoing a replacement and accepting the expert's verdict are carried out by the service, with the archive's own rules (the same value merges the expert's public sources; another value with its sentence replaces the entry and keeps your confirmed one as a copy with Undo; a sentence with an address, a path or a secret is refused). Only you do them, in the framework's window or at the terminal: any other caller is refused, and the refusal is recorded. Each action is written to your record of changes before anything changes, so an action the record cannot take changes nothing, and its outcome is recorded after. The archive's corrections and the Markdown export follow; until the switch (2d) the framework keeps using the archive in your own account.
- `2026-12-19 13:23 UTC` · `v3.4.0` **Ditto's archive is read and fed through `llmcf-store`** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the first piece of part (2c). The service keeps Ditto's archive in your knowledge base inside the service and checks every rule of it there: the key, the three grounds, the cleaners, nothing private, the independent sources by your level `ditto_archive_security` (low, mid or high, sent with each request and checked), and the manufacturer as the one source of truth. You read the overview, the entries (in parts), one entry, the entries of keys, the copies of a key and the search through it, and an id from its first characters; Ditto's offers go to the service, which stores, merges, replaces, keeps a competing claim or drops each one with its reason, and records each in your record of changes with the key and how it ended, the sentence only by its length and sha256. An archive that cannot be reached is "unavailable" for an offer, never an error; each entry is read back with the archive's own checks. The service's change of store takes over the archive it holds as well. Your actions on entries (confirming, withdrawing, deleting, undoing), the expert's acceptance, the archive's corrections and the Markdown export follow; until the switch (2d) the framework keeps using the archive in your own account.
- `2026-12-18 17:26 UTC` · `v3.4.0` **The change of store goes through `llmcf-store`; part (2b), writing, is complete** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the last piece of part (2b). The service takes your knowledge base over into the other store (Qdrant Edge or the Markdown vault), one to one, and checks it as before: every point with its fields, and a sample found again by its own text. The setting `knowledge_store` stays yours, in your `config.yml`: the service never changes it. Your GUI or CLI changes and saves it once the service has taken everything over, and the service records the change only when your next request carries the new store; a setting that cannot be saved leaves the store in use and records nothing. Only you change the store, never an AI. To Qdrant Edge the service fetches its embedding model first when the plan says so. A request for another store than the one before makes the service let go of the store it has open, so every request reads the store its setting names. Ditto's archive comes into the service with part (2c); the switch-over of your GUI, CLI and Ditto to the service is part (2d).
- `2026-12-18 13:42 UTC` · `v3.4.0` **Emptying the knowledge base goes through `llmcf-store`** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the sixth piece of part (2b). The service lists every collection emptying would delete and empties exactly those you accepted in the framework's own window, only when they are still what you saw; only you empty it, in the GUI or at a terminal, never an AI or a standing grant. The active collection is saved as the snapshot `pre_clear_<time>` first, which brings it back; without room for that snapshot nothing is emptied, with the same text and next step as before. The emptying is recorded before anything goes. The client's `clear_plan` and `clear_knowledge_base` have the same results as before, so the GUI and `llm-cli knowledge clear` need no change when they switch over (part 2d). Left of part (2b): the change of store.
- `2026-12-18 09:05 UTC` · `v3.4.0` **The knowledge base's snapshots are exported from `llmcf-store` as a stream, each copy checked by sha256** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the fifth piece of part (2b). The service hands each snapshot you export over in parts, with its sha256; your GUI or CLI writes the copy into the folder you chose (on this computer, a USB stick, a network share) through the framework's one export, checks it against the service's sha256, removes a copy that does not match and never overwrites a file that is there already. The room at the destination counts what your running builds and downloads reserved, and a snapshot with excerpts of private pages is named as not to be passed on, as before. So the export works even where you cannot read your folder under the account `llmcf` (a file system without ACLs). The client's `ServiceKnowledge.export_snapshots` is used by the snapshot window and `llm-cli knowledge snapshots export` with the switch-over (part 2d). Left of part (2b): clearing and the change of store.
- `2026-12-18 06:31 UTC` · `v3.4.0` **The knowledge base's snapshots are listed, restored and deleted in `llmcf-store`, with a trash of its own** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-151)): the fourth piece of part (2b). The service lists your snapshots with their path in your folder, tells the room for the next one in the same words as the snapshot listings, and restores one after a backup of what the knowledge base holds now; cancelling before the knowledge base is replaced leaves it as it was, and without room for the backup nothing changes. It deletes exactly the snapshots you accepted in the framework's own window, only when they are still what you saw, records the deletion first, and moves them into its own trash for you (in your folder under the account `llmcf`, which only llmcf writes) or deletes them for good; that trash is listed, restored from and emptied through the service, each step recorded, and only you restore what you deleted. The client's `ServiceTrash` has the methods of the framework's trash, so the Trash window and `llm-cli trash` can show it with the switch-over (part 2d). Left of the snapshots: the export.
- `2026-12-17 22:15 UTC` · `v3.4.0` **Corrections of the knowledge base go through `llmcf-store`, with their record and their undo** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the third piece of part (2b). The service checks a correction Ditto proposed again and carries it out only on the excerpt's text you were shown and accepted; a text that changed since is refused and nothing changes. The record of your corrections (`knowledge_corrections.json`) is kept by the service in your folder, so only llmcf writes it. Only you undo a correction, in the GUI or at a terminal, never an AI; the undo is written to the record of changes before anything changes, and without that record nothing is undone. The client `ServiceCorrections` has the same methods and results as before, so the corrections window, the terminal and Ditto's tool need no change when they switch over (part 2d). Corrections of Ditto's archive come into the service with the archive (part 2c).
- `2026-12-16 12:06 UTC` · `v3.4.0` **Deep Ingest with `llmcf-store` crawls in a child process of your GUI or CLI** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the second piece of part (2b). The service's client `ServiceKnowledge.ingest_url` starts the crawler as its own process under your account (`python -m orchestrator.store_service.crawl_child`), which reads the pages and hands each to the service; it reports its progress per page, stops after the current page when you stop it, and a crash of the crawler stops neither your window nor the service: it is a failure with its exit code and the last lines of its error output without secrets, and the pages stored stay. The service takes the snapshot before the crawl (`knowledge.snapshot_create`, refused with the same text as before when it does not fit on the disk). Deep Ingest itself is one function for both ways (`Core/rag_manager.deep_ingest`), so with and without the service it has the same snapshot first, the same result and the same removal of pages that are gone. Nothing uses the service's way before the move of your data (part 2d).
- `2026-12-16 09:30 UTC` · `v3.4.0` **`llmcf-store` stores documents, pages and the framework's own documents, and records every change** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): the first piece of part (2b), writing the knowledge base inside the service. A document or a pack's page (`knowledge.ingest_document`) and a page the crawler read (`knowledge.ingest_page`) come from your process and are always stored as outside text, cleaned, whatever the request says; none of them can pass for one of the framework's own documents, which the service reads itself from the installation it runs from (`knowledge.index_docs`, with a snapshot first and progress per file). A crawl or a pack lets go of its excerpts (`knowledge.release`, `knowledge.pack_leftovers`), and `knowledge.holding` and `knowledge.untagged` count what it holds. Every change is recorded in your folder of the service (`knowledge-audit.sqlite`, the framework's audit log with its hash chain), with you, the request's fields and the outcome; a text only by its length and sha256. A long call ends after its current step when you stop it (`knowledge.stop`) or your process goes away. The client `ServiceKnowledge` offers these with `RAGManager`'s methods and results; nothing in the framework uses it before the move of your data (part 2d).
- `2026-12-16 01:21 UTC` · `v3.4.0` **`llmcf-store` reads the knowledge base kept in its folders, with embedding models of its own** ([Features](docs/Features.md#knowledge-base-rag), [Mojo](docs/Mojo.md#the-account-llmcf-and-llmcf-store), [design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-149)): part (2a) of the second step towards data that no program of your own account can change. The service speaks protocol 2: a long request or answer comes as parts of at most 1 MiB each (at most 64 MiB in all), and while a call is at work the service sends progress at least every 5 seconds, so the caller's time limit counts from the last message and a download of minutes is not cut off. It keeps one knowledge base for each person, in that person's folder, and answers the search, the status, the sources, a source's text, the snapshots and the count (`knowledge.*`). Its embedding models are its own, in `.models` under its data folder; it computes every vector itself and downloads a model itself, only after your yes and through the framework's own Hugging Face fetcher, which is why the Linux unit now allows IP sockets besides its Unix socket (`RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`). Every request carries the settings of the knowledge base you chose; the service takes only these, each checked, never `qdrant_url` and never a secret. The client `ServiceKnowledge` offers `RAGManager`'s reading methods; no part of the framework uses it before the move of your data (part 2d), so your knowledge base stays in your own account until then. Mojo Oracle now names a service that speaks another protocol (updated framework, service not restarted) as the administrator's to restart, instead of telling you to use your own account.
- `2026-12-15 11:47 UTC` · `v3.4.0` **The installers set up the account `llmcf` and its service `llmcf-store`, and ask once where the knowledge base is kept** ([Features](docs/Features.md#knowledge-base-rag), [Mojo](docs/Mojo.md#the-account-llmcf-and-llmcf-store), [CLI](docs/CLI_Usage.md#knowledge-storage), [design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-146)): the first of five steps towards data that no program of your own account can change. On Linux `install.sh` creates a system account `llmcf` without sign-in (its main group is the existing group `llmcf` of the shared installation), the folder `/var/lib/llmcf` (0711, the account's) and a hardened systemd service `llmcf-store` with its socket `/run/llmcf/store.sock` (0660, group `llmcf`). On Windows `install.bat` creates a local account `llmcf` with a random password kept with DPAPI in `%ProgramData%\llmcf-service` (used again on every run), the right to log on as a service and every other sign-in denied, the folder `%ProgramData%\llmcf`, and the service through NSSM (installed with winget for the whole machine when it is missing) on the pipe `\\.\pipe\llmcf-store`; a `.venv` on a Python of one person gets no service, with the way to fix it. The service knows who calls from the operating system and gives each person a folder only they can read (a POSIX ACL; `icacls`). It answers who you are and its version in this step; the knowledge base, Ditto's archive, the secrets and the logs move into it in the next steps, and until then everything stays in your own account. The installers then run `llm-cli knowledge storage choose` as you (never as root or the administrator account): Qdrant Edge or the Markdown vault, asked once with Qdrant Edge as the default, `--knowledge-store=qdrant-edge|vault` or `LCF_KNOWLEDGE_STORE` for an unattended run; with data already there the choice is the change of store with its plan and check. Mojo Oracle checks the service, the account's folder, who the service takes you for, its version and your folder (`store.*`). A failure never stops an installation. The uninstallers remove the service (it is written down in the installation's manifest) and name what they leave: the account and the data.
- `2026-12-14 18:30 UTC` · `v3.4.0` **AI apps reach the knowledge base in both stores with the same tools, and you see the vault's files that cannot be read** ([Features](docs/Features.md#knowledge-base-rag), [Mojo](docs/Mojo.md#the-storage-of-the-knowledge-base), [CLI](docs/CLI_Usage.md#knowledge-storage), [design](docs/DESIGN.md#the-knowledge-bases-storage-qdrant-edge), [decision](docs/DESIGN.md#decision-round-147)): every knowledge tool over MCP (search with its scopes, sources, reading a source, the archive, corrections, indexing the framework's documents, the knowledge pack export and restoring a snapshot) is now tested in Qdrant Edge and in the Markdown vault. A file of the vault the framework cannot read, in the knowledge base or in Ditto's archive, is left out of searches and never written over, as before; now Mojo Oracle warns with its name and what to do (`knowledge.vault`), and `llm-cli knowledge storage show` and Tools > Knowledge Snapshots... list it. A `vault.json` of a newer version is an error in Mojo Oracle. With the vault, Mojo Oracle no longer speaks of Qdrant Edge's engine or a conversion to it, and `get_status` names the vault and shows no embedding model or reranker for it; an AI gets only the number of unreadable files, never their names.
- `2026-12-14 14:34 UTC` · `v3.4.0` **You correct the knowledge base and Ditto's archive by talking with Ditto, and you decide each change** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#knowledge-corrections), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-147)): you tell Ditto what is wrong, it finds the statement and proposes the correction with the new optional tool `propose_knowledge_correction`, and the framework's own window shows you exactly what changes before you accept or decline it; an AI app's own form, a standing approval or a delegation never decides it. One excerpt of a page is corrected in place: only the wrong words are replaced and embedded again, the source's own words stay beside the correction in the excerpt, and the page's other excerpts and their holders stay as they were; an archive entry is deleted or replaced by the corrected value with a public source, as your confirmation. Search results, `read_knowledge_source` and Ditto's context name a corrected excerpt as your correction, a pack export carries the page's own words with a note of it, a new crawl of the same text gets the correction again, and one whose text changed shows it as outdated. `llm-cli knowledge corrections` and the section Corrections of Tools > Knowledge Sources... list every correction with its state and undo one, recorded in the audit log first. The same in Qdrant Edge and in the Markdown vault.
- `2026-12-14 10:23 UTC` · `v3.4.0` **The knowledge base and Ditto's archive can live in a Markdown vault instead of Qdrant Edge, and you change the store with everything taken over and checked** ([Features](docs/Features.md#knowledge-base-rag), [CLI](docs/CLI_Usage.md#knowledge-storage), [design](docs/DESIGN.md#the-knowledge-bases-storage-qdrant-edge), [decision](docs/DESIGN.md#decision-round-147)): a person who wants neither Qdrant nor the embedding models had no knowledge base. Now the store layer has a third backend beside Qdrant Edge and a Qdrant server, the Markdown vault (`rag/vault_store.py`, folder `vault/` in the per-user folder, which Obsidian opens): one file per page with one section per excerpt (the fields in a block `llmcf-point`, the text in a block `text` whose fence no page text can close), private pages under `knowledge/private/`, the archive one file per topic under `archive/`. It searches by words only (BM25 with the identifier expansion, `rag/words.py`), without a model, the reranker or a download. A file the framework did not write or cannot read is named in the status and never written over; `.obsidian/` is never read; a vault of a newer version is refused. Snapshots of Qdrant Edge restore into the vault; a vault snapshot (the same portable file, without vectors) restores into the vault only. The setting `knowledge_store` is the person's alone. `llm-cli knowledge storage switch qdrant-edge|vault` and **Tools > Knowledge Snapshots... > Change store...** show the plan, and on your yes read every point of the knowledge base and the archive, write it to the other store (embedding it for Qdrant Edge), and check counts, ids, fields and a sample of 16 found again by its own text, before the setting changes and the change is recorded (`knowledge_store_switch.json`); a failure leaves the store in use as it was. The store left behind stays until you delete it (`knowledge storage delete-unused`, **Delete the store not in use...**: the deletion list, audited). With the vault the archive's Markdown export is not offered and the old storage's conversion refuses. Still planned: correcting with Ditto, MCP in both stores checked by tests, and the account `llmcf` with `llmcf-store`. Tests: `tests/test_vault_store.py` (words and BM25, the file format and its fences, paths of pages and private pages, search without a model, changed and broken files, `.obsidian/`, the manifest, snapshots in both directions, the archive in the vault, the change both ways with the same ids, a failed check, refusals, the person-only deletion, the terminal and the window in both languages), `tests/test_deletion.py` (the new deletion sites).
- `2026-12-13 17:31 UTC` · `v3.4.0` **What a job's record alone held stays with the work where you need it: the runtime's install problems and the bundle's report** ([Features](docs/Features.md#the-board-bundle), [CLI](docs/CLI_Usage.md#ditto-runtime-status), [design](docs/DESIGN.md#purpose-and-principles), [decision](docs/DESIGN.md#decision-round-145)): what an install of the local runtime named as problems (a GPU build not built or failed, the CPU build in use instead) is kept with the runtime's active build, with its time, and `ditto runtime status`, the runtime window's **Last install** row and the tools status for AI apps show it until the next install; an install without problems clears it. A bundle run on a board keeps, in the board's entry, the result of its installer report and only its useful lines: the files kept beside your changes, the steps that failed and those that need root (at most 30); `bundle list` and the stored bundles in the window show them in brackets after the last run. The rest of a report stays in the installer's log on the board, and everything else a job's record holds stays in that record.
- `2026-12-13 11:23 UTC` · `v3.4.0` **Ditto's archive exports as Markdown, one file per topic** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-145)): `llm-cli ditto archive export --to FOLDER` and **Export as Markdown...** in the archive window write the archive into a new folder `ditto-archive-<UTC time>`: `index.md` links every topic, and each topic (`target:rk3588`) is one file (`target/rk3588.md`) with each entry's sentence, status, ground, value, evidence with origins and the other values kept apart, readable in any editor or as an Obsidian vault. The archive is only read and stays the one store, an earlier export is never written over, a half-written export is removed, and the copies kept for undo are left out. The import and the archive's snapshots are still on the roadmap.
- `2026-12-13 08:16 UTC` · `v3.4.0` **A failed build teaches, and the next build hears it before it starts** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#build-pipeline-and-target-modules), [decision](docs/DESIGN.md#decision-round-145)): a build that fails with a cause the self-healing patterns know keeps its fingerprint (target, format, quantization and the target's pins, a digest of its folder), shown in `get_build_status` as `failed_with`, and Ditto's archive learns it as a lesson whatever the build's end (before, only a healed build that ended done taught it). The pre-flight check of the next build with the same fingerprint names each lesson as a warning with the patterns' step, and says when that step healed such a build; Ditto and AI apps read it in the build plan. It never stops the build, and without the archive the check says the lessons were not looked at (`Core/build_lessons.py`).
- `2026-12-13 06:01 UTC` · `v3.4.0` **Docker on a board goes by its memory** ([Features](docs/Features.md#deployment), [design](docs/DESIGN.md#deployment-to-boards), [decision](docs/DESIGN.md#decision-round-145)): a board runs bare metal, and Docker is only your opt-in. Below 2 GB of memory a Docker package's `deploy.sh` stops before it loads an image and says why, from 2 to under 4 GB it notes that memory is tight for a container engine beside the model, from 4 GB Docker runs but is never recommended. The memory is rounded up to whole GB as boards are sold (a 2 GB board measures about 1.8 GiB). A board probed before is checked on your computer too: `llm-cli deploy run` and the Deployment tab refuse a Docker package for it before anything is uploaded, and the tab unticks and locks its Docker group with the reason beside it (`Core/docker_offer.py`).
- `2026-12-13 03:48 UTC` · `v3.4.0` **You delete the records of ended jobs by hand, in the CLI and the GUI** ([CLI](docs/CLI_Usage.md#jobs), [design](docs/DESIGN.md#purpose-and-principles), [decision](docs/DESIGN.md#decision-round-145)): a job's record (what `get_job_status` answers for a crawl, a deploy, a download, a runtime build and the like, and its entry in the job list) stays until you delete it. `llm-cli jobs list` shows every record with its kind, how and when it ended and its size, the total first; `llm-cli jobs delete` offers them by id, older than N days (`--older-than`) or all ended ones (`--all-ended`), with the full list, nothing ticked, into the trash or for good and "No" as the default. **Help > Job Records...** does the same by mouse (Delete Selected..., Delete Older..., Delete All Ended...). A running job's record is never offered, also not one another process runs, and a deleted record no longer answers from memory either. The trash takes a job record (kind `job_record`). New tests in `tests/test_job_records.py`.
- `2026-12-13 03:48 UTC` · `v3.4.0` **Installing again writes only what changed and keeps what you changed on the board** ([Features](docs/Features.md#deployment), [design](docs/DESIGN.md#deployment-to-boards), [decision](docs/DESIGN.md#decision-round-145)): the board bundle's installer reads what it wrote from its journal. A file still as it wrote it gets the new version; a file you changed since (the start script, a model), or one it never wrote, stays, and the new version goes beside it as `<name>.llmcf-new` with a `kept` line that says so; a runtime folder changed after its unpack likewise. Its dry run says `would-keep`, a third run changes nothing and sends no file again, and undoing (rollback, uninstall) keeps your file and removes only its `.llmcf-new`. A package's `deploy.sh` copies the model only when the board's copy has another sha256 and, with the Docker images opted in, loads an image only when the board's Docker lacks its id (read from the image file's own manifest) and replaces its own container `llm-node` (now labelled `org.llmcf.package`) instead of failing on the second run; a container of that name it did not start is never removed, `deploy.sh` stops and says so. New tests in `tests/test_board_bundle.py` and `tests/test_deploy_docker_model.py` run both for real, the latter with a stand-in Docker that keeps its images and containers.
- `2026-12-13 01:35 UTC` · `v3.4.0` **The type checker ty is a CI gate over the whole Python code** ([decision](docs/DESIGN.md#decision-round-140)): after the tests' own 3,196 findings were fixed, ty reports 0 over `orchestrator`, `scripts`, `tests` and `targets`, and the CI job "Types (ty)" keeps it there: `ty==1.2.0` pinned in the dev group (`uv.lock`, `requirements-dev.txt`), the settings in `pyproject.toml` `[tool.ty]` (Python 3.11, the folders imported by file name, the imports that exist only in a target's build container), the dependencies installed as the test jobs install them, and any finding, a warning included, fails the job. `tests/test_type_check_step.py` keeps the job, the exact pin and the whole scope (no rule switched off, no file left out). The tests check a value before they use it and type or cast a stand-in with the reason; seven lines that pass a wrong value on purpose, to see it refused, say so beside `# ty: ignore`. Where a test showed a declaration narrower than what the code takes, the declaration was widened: the MCP and ACP launch lines and the SSH settings argument take a Windows path, `check_port` a port as text, `format_size` a missing size, `scrub` and the image reference readers a missing text, a job refusal's external text any value, the source fetcher whisper.cpp's pin, a tool handler a plain dict its output model validates; a download error declares the reason code and next step it carries. How to run it: CONTRIBUTING, section 5.
- `2026-12-12 00:59 UTC` · `v3.4.0` **A deploy continues in the upload folder of the same package; what earlier runs left on the board goes** ([Features](docs/Features.md#deployment), [design](docs/DESIGN.md#purpose-and-principles), [decision](docs/DESIGN.md#decision-round-144)): a deploy that ends before `deploy.sh` started (cancelled after the upload, the connection given up, an error) leaves its upload folder on the board; the next deploy of the same package (same name and sha256) continues in it and sends nothing again when the whole package arrived, a half upload resumes at what arrived, and a deploy of any other package removes it first. A folder in which the installation began is never continued in. The upload folder of another bundle on the board goes as soon as its run provably ended. Before a run on the board makes its folder (a package or runtime deploy, a bundle run, a preload, a benchmark), the folders of llmcf's earlier runs in which nothing changed for over four hours are removed (a benchmark's after sixteen minutes, as before); a board whose gate does not know this yet removes nothing until it is paired again. A finished job's record is no longer removed when the job list is limited: it stays until it is checked for each kind of job that its answers are in the work's own result as well ([roadmap](docs/ROADMAP.md)).
- `2026-12-11 23:02 UTC` · `v3.4.0` **Every run cleans up after itself: containers of a crashed process, finished jobs in memory** ([design](docs/DESIGN.md#purpose-and-principles), [decision](docs/DESIGN.md#decision-round-144)): a build's container that a killed framework process left running (it kept writing into the build folder a resumed build would use) is removed when the next build starts; every such container names its process in a label, and only a container of a provably ended process of this computer goes. Ditto's server and the search engine outlive every process and are never touched. A finished job no longer holds memory for the life of the process: its whole outcome is written to its private record when it ends, its object leaves memory an hour later, and `get_job_status` reads the record back with the same answer. Half-written job files of a crashed process are removed. Whether a process still runs is now answered in one place: a build whose process cannot be inspected is no longer offered for deletion as interrupted.
- `2026-12-11 21:12 UTC` · `v3.4.0` **The framework's log gets the level trace and the duration of every job and board session** ([CLI](docs/CLI_Usage.md#logs), [design](docs/DESIGN.md#mojo-the-health-check), [decision](docs/DESIGN.md#decision-round-143)): every job, from its creation to its end however it ends, and every board session, from its login to its close, get an entry with their duration (level `PERFORMANCE`, `and failed` when a job did not end done). Below `debug`, the new level `trace` holds the finest entries in closed words only: each operation a board session sends (its verb, never its arguments), each tool call (the tool and the kind of caller) and each change of a job's state. A part writes them when you set it to trace (`llm-cli logs level PART trace`, or Help > Framework Log...), and `llm-cli logs show --level trace`, the window's level "Everything (trace)" and `read_framework_log` read them. `llm-cli logs export` without `--level` now starts at `trace`, so it still exports everything; `debug` no longer includes trace entries. The framework's loggers are now one class of their own that declares these methods instead of having them attached at run time, and a duration that starts and ends in different places is the caller's own span, so nothing is left behind when it never ends.
- `2026-12-06 23:03 UTC` · `v3.4.0` **Ditto's archive knows where each source comes from and takes the manufacturer as the standard** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): every source of an entry now shows its origin, worked out by the framework from its address: the manufacturer, a repository, an issue, a pull request, a forum, another page, a build or a test. The manufacturer of a key about a project is that project's repository in the project manifest; for a chip or a target it is the vendor of `configs/archive_sources.yml` whose chips or targets name it, with its websites and now also its GitHub owners (`repositories:`, filled for Rockchip, Hailo, Axelera AI, NVIDIA, AMD and Intel). A manufacturer's page about another chip counts as another page. When the manufacturer's own page gives a value, it becomes the entry's value, and the value it replaces is kept apart, never lost (a value you had confirmed also stays as a copy with **Undo Replacement...**). Another value beside the manufacturer's no longer holds back Ditto's confirmation; two different values from the manufacturer still wait for you. The archive window, `llm-cli ditto archive show` and `search_knowledge` show the origins, whether the value is the manufacturer's own, and the other values. New tests in `tests/test_archive_origins.py`.
- `2026-12-04 17:08 UTC` · `v3.4.0` **Ditto proposes a fix upstream as a pull request, you confirm every step** ([Features](docs/Features.md#the-projects-issues-and-pull-requests), [CLI](docs/CLI_Usage.md#upstream-pr), [research](docs/recherche/GitHub_Access.md), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): where Ditto or you fixed a problem here, the fix goes back to the project in three steps: fork (your fork), push (the diff as one commit on a new branch of your fork, applied to the files at a stated upstream commit through GitHub's Git data API, no git and no clone) and open (the pull request). Ditto does it through the new optional tool `upstream_pull_request`, which asks on every call in the framework's own window with the whole diff and text and is never allowed for good or delegated; you do it with `llm-cli upstream pr fork|push|open` or in the new tab **Propose a pull request** of **Ditto > Upstream Issues...**. The manifest names each project's stance on AI pull requests with its source (llama.cpp accepts them disclosed, whisper.cpp refuses them, Rockchip's repositories say nothing, `scripts/validate_ssot.py` checks it): an AI's change to a project that refuses AI is refused before anything is sent, and a change an AI wrote gets `Assisted-by: <model>` in its commit and the AI disclosure with `_Written with <model>_` in its text. At most one open pull request of yours per repository; a diff that does not apply, a workflow, binary or linked file is refused before anything is written, and a branch is never moved. The new secret `github_pr_token` takes a classic token with `public_repo` (a classic token in `github_token` serves both). The unified diff parser of the module edit step moved to `utils/unified_diff.py`, shared by both.
- `2026-12-04 16:20 UTC` · `v3.4.0` **Tool sets: each AI app lists the tools you choose for it** ([Features](docs/Features.md#mcp-server), [CLI](docs/CLI_Usage.md#tools-sets), [research](docs/recherche/MCP_Tool_Sets.md), [design](docs/DESIGN.md#mcp-server-tools-and-permissions)): an AI app connected over MCP lists only the tools of its tool set that its permissions list; a set narrows and never allows a tool, a call outside it is refused with the sets that have the tool, and `get_status` and `report_cannot_do` are in every set. The framework's sets are `all` (the default), `compact` (the 40 core tools, for Cursor, which takes at most 40 tools over all its servers), `wizard`, `upstream` and `board`; you make your own with `llm-cli tools sets create|edit|delete` or in the new tab **Tool sets** of the settings, opened by **Ditto > Tool Sets...**. A named token gets its set with `llm-cli mcp token set NAME --tool-set SET` (the token lists show it), a local app through its launch line: `llm-cli mcp serve --tool-set SET`, written by `llm-cli mcp config --tool-set SET` and by **Security > AI App Connections (MCP)...**, which now also prints an entry for Cursor with `compact`. If you opt in (`--follow-window`), an app follows the window you have open: the module wizard brings `wizard`, Upstream Issues `upstream`, Boards, the board bundle and the Deployment tab `board`, and the server announces it with `tools/list_changed` (Claude Code acts on it at once, other apps at their next start). Ditto keeps every tool. 40 is no longer a limit of the framework: `get_status` and the tool permissions only warn when an app lists more and name `compact`.
- `2026-12-03 23:30 UTC` · `v3.4.0` **Ditto and you read the upstream projects' issues and pull requests** ([Features](docs/Features.md#the-projects-issues-and-pull-requests), [CLI](docs/CLI_Usage.md#upstream), [research](docs/recherche/GitHub_Access.md), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): `llm-cli upstream search|issue|pull|rules` and **Ditto > Upstream Issues...** search the issues and pull requests of the manifest's GitHub repositories (one, or the three the manifest ranks first for the question), show an issue with its comments, a pull request's files and diff, and a repository's contribution rules. Only the manifest's repositories are read, nothing is written or stored, the question goes through the privacy filter, every text is a stranger's, GitHub's limits and its requests to wait are kept, and offline mode asks no one. AI apps and Ditto reach it through the optional tool `search_upstream` (hidden until you enable it, then asked before each call or allowed for good by you). The optional secret `github_token` raises GitHub's limits. Proposing a fix upstream as a pull request stays planned.
- `2026-12-03 23:15 UTC` · `v3.4.0` **Research: tool sets for MCP clients instead of a second server for the wizard** ([research](docs/recherche/MCP_Tool_Sets.md)): where the 40-tool cap comes from (Cursor, across all servers) and the limits of VS Code and Claude Code, that a server cannot plug servers in or out at a client, what the MCP revision 2026-07-28 lets a tool list depend on, which clients act on `tools/list_changed`, what the framework has already, and three options. Nothing decided or built.
- `2026-12-03 18:35 UTC` · `v3.4.0` **Ditto can look up every external project llmcf uses** ([Features](docs/Features.md#the-projects-ditto-can-look-up), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): `search_knowledge` with `scope` `projects` finds a project by its name, repository, section or note, without a knowledge base, and returns its repository, the version llmcf uses, its links, its licence, its status and its note; AI apps read the whole list as the resource `lcf://knowledge/projects`. The list is the source catalogue `configs/project_sources.yml`, which now states the licence of every entry with a repository (read from the project's LICENSE file or registry page), has a section `framework_tools` (ggml, KleidiAI, SearXNG, hadolint, the SPDX licence list, chimera, rag4ll) and whisper.cpp at its `ggml-org` repository (v1.9.5), plus the entries of `configs/detailed_project_sources.yml` it lacks, plus the new generated `configs/project_dependencies.yml`: the 129 Python packages of `uv.lock`, the 141 crates of `rust/Cargo.lock`, the 19 Python packages of the target images and the 11 GitHub Actions of the CI, each with version, registry page, repository and licence as PyPI and crates.io state them (the Actions' licences stay empty until GitHub's API is reachable). `scripts/dependency_manifest.py` writes it on request (`--offline`, `--check`). `tests/test_project_manifest.py` fails when a GitHub repository the code, targets, configuration, scripts, Rust workspace or workflows name is missing, an entry with a repository has no licence, or the generated list differs from the lock files, Dockerfiles and workflows. The old `ggerganov` addresses of llama.cpp, whisper.cpp and ggml in both catalogues now point to `ggml-org`. The secret scan reads the generated list like a lock file: its four-part version numbers are versions, not addresses.
- `2026-12-03 16:40 UTC` · `v3.4.0` **Research: Ditto and the upstream projects on GitHub** ([research](docs/recherche/GitHub_Access.md), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): how issues and pull requests are read over GitHub's REST API and at which limits (without a token too), which token a fork, a push and a pull request need (a classic token with `public_repo` for a project you do not own), and what llama.cpp, whisper.cpp, the Rockchip toolkits and GitHub itself allow for AI-assisted pull requests (llama.cpp with disclosure and a person's yes at each step, whisper.cpp not for predominantly AI-written ones). With the decisions for Ditto: a read-only tool for the projects llmcf uses, asked or allowed for good as you choose; optional read and pull-request tokens in the key management; a pull request only after a local fix and where the project allows it. Planned in the roadmap.
- `2026-12-03 14:10 UTC` · `v3.4.0` **Research: Samsung Research's LittleBit for boards with little memory** ([research](docs/recherche/LittleBit.md), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): what the method does (each weight matrix as two binarized low-rank factors with scales, down to about 0.1 bit per weight; Llama2-13B under 0.9 GB), how a model is made (quantization-aware training with distillation on an NVIDIA GPU), its quality against FP16 and other low-bit methods, and the gap to a board: LittleBit runs on CUDA only, so a board needs a runtime of llmcf's own, written from the paper. Its code is non-commercial (CC BY-NC 4.0), so llmcf never copies, forks or ships it; the installer is to fetch it from Samsung's repository on your yes to its licence. The project now stands in the source catalogue `configs/project_sources.yml` with its repository, papers and licence, the first entry of the manifest of every external project Ditto is to read; both are planned in the roadmap.
- `2026-12-02 23:50 UTC` · `v3.4.0` **The expert's dialog shows the balance of its account, with the euro from the ECB** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [research](docs/recherche/Balance.md), [design](docs/DESIGN.md#targets-hardware-and-templates)): before you ask the expert, the dialog shows the balance of the account the call is billed to, where the provider tells it over its API, in its currency with the euro value in brackets from the European Central Bank's reference rate and its date, and whether it covers the most the call can cost. DeepSeek, OpenRouter, Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API and Hyperbolic are read with the expert's own key; OpenRouter's whole account, xAI, DeepInfra and Cloudflare AI Gateway with a key of their own that you store among the secrets if you want it (and xAI's team id as the setting `balance_xai_team_id`). Anthropic, OpenAI, Google, Mistral, Groq and others offer no balance over their API: the dialog says so, with their page as the source. Where the balance does not cover the call or is not known, **Ask the Expert** waits until you tick **Ask without a confirmed balance**, and the terminal asks the same (No by default). `llm-cli ditto archive balance [--refresh] [--json]` and the archive window's **Balance** line with **Refresh** show it any time. A number whose unit or sign the provider's page does not state is marked uncertain and never counts; the balance is kept for 10 minutes and the rate for 12 hours, after a failure the next try waits at least 60 seconds, and nothing is fetched in offline mode. This completes Ditto as the pilot in the module wizard.
- `2026-12-02 20:45 UTC` · `v3.4.0` **Research: which AI providers tell an account's balance over their API, and the ECB's rates** ([research](docs/recherche/Balance.md), [design](docs/DESIGN.md#targets-hardware-and-templates)): DeepSeek, OpenRouter (per key), Moonshot/Kimi, SiliconFlow, Novita, Venice, AI/ML API and Hyperbolic document a balance endpoint for the normal key; OpenRouter's whole account, DeepInfra, xAI and Cloudflare AI Gateway need a key or permission of their own; Anthropic, OpenAI, Google, Mistral, Groq, Together, Fireworks and others document none, only spend or cost reports, and show the balance in their web console. Each with its address, its answer, its unit and its source; what the documentation leaves open is marked as such. The ECB's Data Portal API serves the daily reference rates (USD and CNY among them); it answers 503 only to the user agents of AI tools, so a first check that used one looked like an outage. With the maintainer's decisions for the expert's dialog: every provider with a documented endpoint in one step, the others named with the source, extra keys only as the person's own secrets.
- `2026-12-02 00:50 UTC` · `v3.4.0` **Ask the expert about an unconfirmed claim** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#targets-hardware-and-templates)): **Ask the Expert...** in Ditto's archive window (for a selected entry nobody confirmed) and in the module wizard's question before an unconfirmed claim is used, `llm-cli ditto archive ask-expert ID --max-output N [--max-searches N]` in a terminal, and the choice `expert` in the question of `module propose-values`. You type the most output tokens and, where the expert can search, the most web searches for each call (no default); you then see what leaves this computer after the privacy filter, the search and the most the call can cost, and only your click (or yes, No by default) sends it. The verdict comes with its cost; **Accept** confirms the entry with the new sources, **Accept the Corrected Value** replaces its value (a value you had confirmed stays as a copy you can bring back). In the module wizard the question comes back with the verdict afterwards and you choose whether to use the value; nothing is filled by the acceptance itself. The expert's searches with the framework's web search run under tool permissions of their own: `llm-cli tools permissions --caller expert` and **Whose permissions** in the tool permissions dialog, apart from Ditto's.
- `2026-12-01 21:05 UTC` · `v3.4.0` **The expert can search with its provider's own web search, as often as you allow** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#targets-hardware-and-templates)): an expert from Anthropic or OpenAI searches with the provider's own web search for the call (USD 10 per 1,000 searches on both, checked 2026-12-01); an OpenRouter expert keeps the framework's web search, because OpenRouter's own is in beta and documented only for an endpoint the framework does not use, and `llm-cli ditto archive expert` and the archive window now say so. You set the most searches for each call beside the output limit, and the estimate counts all of them; the framework's own search stops at the same number. A source the expert names counts only when a search of that call returned it; any other address is dropped and named, and whether it searched is what the call did, not what the model says. The expert's call now uses its own model alone: a refusal or an outage ends it with the reason instead of moving on to another model, whose verdict would not be the expert's. The dialog's **Ask the Expert...** and `llm-cli ditto archive ask-expert` come next (see the [roadmap](docs/ROADMAP.md)).
- `2026-12-01 01:35 UTC` · `v3.4.0` **The core of asking the expert about an archive claim** ([design](docs/DESIGN.md#targets-hardware-and-templates)): the framework can now build the call to the expert you chose for a claim too few sources back and show it before it is made: the claim with its sources, exactly what leaves this computer after the privacy filter, whether the expert can search (the framework's web search while it is on, else from its knowledge alone, which its verdict then says) and the most the call can cost for the output limit you set for it. Only you can make the call; the expert answers with a verdict (usable, doubtful or made up) with its reasons, what agrees, what differs and new public sources, and the cost is computed from its answer. Accepting a verdict is your confirmation of the entry: the same value takes the new sources into its evidence, a corrected value replaces it, and a value you had confirmed is kept as a copy with Undo. The dialog's **Ask the Expert...** and `llm-cli ditto archive ask-expert` that make this usable come next (see the [roadmap](docs/ROADMAP.md)).
- `2026-11-30 00:31 UTC` · `v3.4.0` **What the expert costs, from the providers' own prices** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#targets-hardware-and-templates)): `llm-cli ditto archive expert` and the archive window now show the chosen expert's price per million tokens with its source and the date it was checked. The prices come from each provider's pricing page (Anthropic, OpenAI, Google; checked 2026-11-30, including Gemini 3.8 Flash's change on 2027-01-01 and Claude Haiku 5.5's price for prompts over 100,000 tokens) or, for OpenRouter, from its own model list, read before a call and never in offline mode. The framework can now estimate a call before it (the counted prompt and the whole output limit, plus the price per web search) and compute its cost after it; a model without a known price says so, never a guess.
- `2026-11-29 16:35 UTC` · `v3.4.0` **Choose the expert of Ditto's archive** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#targets-hardware-and-templates)): the stronger model that will be asked about a claim too few sources back is your setting alone, `archive_expert` (provider:model) with `archive_expert_effort` (default medium), set with `llm-cli ditto archive expert PROVIDER:MODEL --effort LEVEL` or in the archive window (**Expert** with **Set Expert**). Ditto's own model, a provider the catalogue does not know and a model the fetched ranking places below or equal to Ditto's are refused and nothing changes; another model of the same provider is fine; a model the ranking does not list gets a warning and you decide. Whether a provider has its own web search is now written down per provider with its source, checked on 2026-11-29: Anthropic, OpenAI and OpenRouter have one through the framework, Google's belongs to its own API only.
- `2026-11-29 05:48 UTC` · `v3.4.0` **A public ranking of models, fetched when you ask** ([Features](docs/Features.md#dittos-archive), [CLI](docs/CLI_Usage.md#ditto-archive), [design](docs/DESIGN.md#targets-hardware-and-templates)): whether an expert is stronger than Ditto's model will never be llmcf's own opinion. `llm-cli ditto archive ranking --fetch SOURCE` and the archive window's **Model ranking** box with **Fetch** read LMArena's text leaderboard or Epoch AI's Capabilities Index (both CC BY 4.0), or Artificial Analysis' Intelligence Index with your own free key (the secret `artificial_analysis_api_key`, listed in **Security > Secrets...**). It is fetched only on your request, never in offline mode and never by an AI app, kept on this computer only (never in the repository) and shown with its source, its date, its licence and the attribution; a model is matched to the catalogue only through a table written by hand, so a model it does not list is said so, never guessed.
- `2026-11-28 22:17 UTC` · `v3.4.0` **The module wizard offers to probe this computer when it cannot say how large a model fits** ([Features](docs/Features.md#hardware-probe-and-new-targets), [design](docs/DESIGN.md#targets-hardware-and-templates)): when this computer's hardware probe could not be read, each format's line says why, and **Probe This Computer...** offers to run the probe again: it reads the memory and the GPUs with their drivers, installs and changes nothing, and nothing leaves this computer. It runs only after your yes (No is the default), then every format is checked again.
- `2026-11-28 19:49 UTC` · `v3.4.0` **The module wizard says how large a model this computer can make in each format** ([Features](docs/Features.md#hardware-probe-and-new-targets), [design](docs/DESIGN.md#targets-hardware-and-templates)): no model is chosen in the wizard yet, so each format's tab shows the largest model this computer can make in it, up to about how many billion parameters, and what sets the limit: the free disk space, the memory for the conversion, or the graphics memory of a format that quantizes on the GPU. The numbers come from the same check a build runs, searched by size; without this computer's hardware probe the line says unknown, and a calibration layer by layer, whose graphics memory follows the model's layer size, is checked before the build, as is the exact model.
- `2026-11-28 17:58 UTC` · `v3.4.0` **Ditto's archive fills the module wizard's format values, and an unconfirmed claim waits for your yes** ([Features](docs/Features.md#hardware-probe-and-new-targets), [CLI](docs/CLI_Usage.md#module-propose-values), [design](docs/DESIGN.md#targets-hardware-and-templates)): when Ditto proposes the values of a board's output format, what its archive knows about the hardware is a source of its own beside the vendor's pages and the probe, for the format's own values only (the probe's key names and the board's paths never come from the archive), and a value must be what the entry says. A value that rests on an entry that is not confirmed is never filled by itself: the wizard asks you per such value before the form shows the proposal, with the entry's sentence, its sources and how many independent domains say it: use it, confirm it once you checked its sources and use it, or leave the field empty (the default). `llm-cli module propose-values` asks the same when you run it yourself; with `--json`, in a repair or for an AI the value keeps waiting and is named.
- `2026-11-27 20:47 UTC` · `v3.4.0` **Empty the knowledge base, and compare the quality of models you already built** ([CLI](docs/CLI_Usage.md#knowledge-clear), [Features](docs/Features.md#comparing-the-quality-of-built-models)): `llm-cli knowledge clear` and **Tools > Knowledge Snapshots... > Empty Knowledge Base...** empty the knowledge base after your yes to the list of its collections (with their chunks and where they are stored); the active one is saved as a snapshot first, and without room for it nothing is emptied; Ditto's archive stays. `llm-cli models compare NAME... [--base NAME]` and **Compare Quality...** in the Models tab rank GGUF models by their perplexity on the auto-tuning's evaluation text, each with its ratio to the base; Ditto's models run on this computer, every other model only in the Docker sandbox.
- `2026-11-27 17:07 UTC` · `v3.4.0` **The framework's log says where an error happened and how long a step took, and a part can have its own level** ([CLI](docs/CLI_Usage.md#logs), [design](docs/DESIGN.md#mojo-the-health-check)): every step of a build, a tool call of 2 seconds or more and a Mojo check of 1 second or more get an entry with the step and its duration (level `PERFORMANCE`, shown from `info` on), and an error names its part and its step once, with its trace; a Mojo check that crashes is logged before it becomes its finding. `llm-cli logs level PART LEVEL` (`--reset`, `llm-cli logs levels`) and the row **Level of a part** in **Help > Framework Log...** give one part of the framework its own level, saved in your settings; a part on debug reaches `framework.log` while every other part stays at its level. Only you set it; an AI may read it.
- `2026-11-26 23:50 UTC` · `v3.4.0` **Ditto's archive learns what fixed a known build error** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#mojo-the-health-check)): when a build fails with a cause the self-healing patterns know and then ends done after the patterns' step (the framework's automatic step in the same run, or yours with the same build done within 7 days), `get_build_status` shows what healed it (`healed`) and the archive keeps one entry per target and cause, with the build as evidence and only the patterns' own words. Builds you run in the GUI or with `llm-cli` teach it too, so Ditto finds the known fix the next time the error comes.
- `2026-11-26 22:10 UTC` · `v3.4.0` **Mojo reads the errors in the framework's log** ([Mojo](docs/Mojo.md), [design](docs/DESIGN.md#mojo-the-health-check)): Mojo Oracle now has a check of the framework's log: the errors of the last 24 hours that the self-healing patterns know (a full disk, the container engine's permission, memory, the network, a base image's package sources) are one warning per cause, with how often it came, the step and who does it (you, your deletion list, an administrator); every other error is counted in one piece of information with the newest. It only reads. Ditto and AI apps see these findings through Mojo Oracle, also without the optional log tool. Step 4 of "One log the person and Ditto read". 5 new tests (`tests/test_mojo_logs_check.py`).
- `2026-11-26 21:40 UTC` · `v3.4.0` **Ditto and AI apps can read the framework's log, once you enable it** ([Features](docs/Features.md#dittos-tools), [design](docs/DESIGN.md#mojo-the-health-check)): the optional read-only tool `read_framework_log` gives the newest entries of `framework.log` with the filters of `llmcf logs show` (level, last minutes, part, how many; the last day from warning up by default), each with its time, level, part, program, message and an error's type and last trace lines. Paths reach the AI only as the framework's folder labels or file names, secrets are redacted, and every text is marked untrusted. It is hidden until you enable it (the clients' tool list holds the 40 core tools); the known errors of the log will reach Mojo Oracle without it (step 4). Step 3 of "One log the person and Ditto read". 4 new tests (`tests/test_framework_log_tool.py`).
- `2026-11-26 19:50 UTC` · `v3.4.0` **Read and export the framework's log** ([CLI](docs/CLI_Usage.md#logs), [design](docs/DESIGN.md#mojo-the-health-check)): `llm-cli logs show` prints the newest entries of `framework.log` and its older files (choose the lowest level, the last minutes, a part of the framework and how many; `--json` for scripts), and `llm-cli logs export FILE` writes them to a file, private to you and with your home folder written as `~USER`, to read or to attach to a bug report; both work without starting the framework. By mouse: **Help > Framework Log...** with the same choices, **Export...** and **Open Log Folder**. This is step 2 of "One log the person and Ditto read". 7 new tests (`tests/test_framework_log_reading.py`).
- `2026-11-26 19:10 UTC` · `v3.4.0` **One log of every process: `framework.log`** ([CLI](docs/CLI_Usage.md), [design](docs/DESIGN.md#mojo-the-health-check)): every process that starts the framework (the CLI, the GUI, the MCP server) now writes to `framework.log` in `~/.llm-framework/logs` (or in `logs_dir` when you set it to an absolute folder; never into the folder you start it from), one JSON object per line with the time, the level, the part of the framework, the message, an error's type and trace, and the program and process that wrote it. The file is private to you (0600 from its first byte), every secret is redacted as in every log, and it is rotated when a process starts and the file is over 5 MB (three old files kept). `gui.log` stays the GUI's readable log. This is step 1 of "One log the person and Ditto read" ([roadmap](docs/ROADMAP.md)). 8 new tests (`tests/test_framework_log.py`).
- `2026-11-24 19:35 UTC` · `v3.4.0` **A self-healing proposal says where its step runs** ([Features](docs/Features.md#self-healing)): the healing dialog, the CLI's question and an AI client's fix proposal now name where the step runs, "this computer" or "the board" (the analysis gave it, but it was not shown, and a client's proposal showed the bare word HOST or DEVICE). 3 new tests (`tests/test_ai_safety.py`, `tests/test_client_proposals.py`).
- `2026-11-24 19:20 UTC` · `v3.4.0` **Report an unexpected error on GitHub from the crash dialog, if you opt in** ([Features](docs/Features.md#next-steps-and-the-menu-bar), [CLI](docs/CLI_Usage.md)): with the setting `enable_telemetry` (off by default; `llmcf config set enable_telemetry true`), the crash dialog has **Report on GitHub...**: after your yes, GitHub's form for a new issue opens in your browser filled with the same details as **Copy details** (secrets removed, your home folder written as `~`; a long traceback keeps its end). Nothing is sent until you submit the form there. The setting existed but did nothing; the old report builder now uses the crash dialog's details and scrub instead of its own. 4 new tests (`tests/test_start_without_terminal.py`).
- `2026-11-24 19:00 UTC` · `v3.4.0` **Reply to an entry of the chat** ([Features](docs/Features.md#the-chat-panel)): "Reply to this" in the context menu of a saved entry (on its text or beside it) refers your next message to that entry: the composer shows "About: <sender>, <time>", Escape or **Remove** takes it away, and the reference is saved with your message. The chip, the reference and its sending were there; nothing set it until now. 5 new tests (`tests/test_chat_reply.py`).
- `2026-11-24 17:35 UTC` · `v3.4.0` **The enterprise mode switches on its groundwork** ([design](docs/DESIGN.md#installer-platforms-and-dependencies), [roadmap](docs/ROADMAP.md)): ConfigManager's advanced mode, the enterprise mode's groundwork from before it was renamed, now follows `framework_mode` in one place (`advanced_mode_for`): in enterprise mode it is on from the start and at once after a change of the mode, so settings only enterprise may set are read and can be set, the history of changed settings is kept and the folders `secrets`, `compliance` and `audit` are created, private to you, in the settings folder; in private mode it stays off and those settings go back to their defaults. Its features (secrets management with HashiCorp Vault and CyberArk Conjur, compliance, audit) are wired one by one when the enterprise mode needs them. 7 new tests (`tests/test_enterprise_groundwork.py`).
- `2026-11-24 15:20 UTC` · `v3.4.0` **Mojo checks the Docker version and how busy your computer is** ([Mojo](docs/Mojo.md), [design](docs/DESIGN.md#mojo-the-health-check)): Mojo Oracle now names the version of the container engine the framework builds with (asked of the engine itself, else of the docker command) and warns about a Docker Engine older than 20.10, with the way to a newer one or to rootless Podman; Podman is named with its version. A new check `load` says how busy the CPU (sampled for half a second) and the memory are right now: above 80 % or 85 % in use it is information that a build started now takes longer, with the free memory; nothing is refused or changed. These are the checks of 2025 in `utils/validation.py`, now public and wired. 12 new tests (`tests/test_mojo_load_and_version.py`).
- `2026-11-24 14:30 UTC` · `v3.4.0` **Mojo Miracle continues where a stopped repair left off** ([design](docs/DESIGN.md#mojo-the-health-check)): a repair that stops part-way (a step whose state changed meanwhile, a file that could not be written) now remembers how many steps of its plan it did, with the plan's sha256, in your state folder (`mojo/progress.json`, private). When you run Mojo Miracle again and the problem's plan is the same, it starts after those steps instead of doing them again, and says so: the audit log's start row ("continues after 1 of 3 steps an earlier run did"), `llmcf mojo --miracle` (its line and `--json`), the Mojo window (a row "Steps") and `run_mojo_miracle` (`steps_done`, `steps_total`, `continued_after`). A plan made from a changed state starts at its first step, and the record goes once the problem is repaired or gone. 8 new tests (`tests/test_mojo_engine.py`, `tests/test_mojo_window.py`).
- `2026-11-24 11:20 UTC` · `v3.4.0` **A format can quantize on the GPU, and the check before a build compares your graphics memory** ([Module Developer Guide](docs/Module_Developer_Guide.md#38-the-general-template-formats-as-variables), [design](docs/DESIGN.md#targets-hardware-and-templates)): every format of the general template and of a target's capabilities now says where its converter quantizes, `quantize_on: cpu` (the default; llama.cpp, RKNN, RKLLM) or `gpu`, and for the GPU `gpu_memory: model` (the whole model) or `layer` (calibrated layer by layer, as AWQ, GPTQ and EXL3), so the wizard can make a target for such a format before any target uses one; its form shows both fields and Ditto's proposal can fill them from the vendor's pages. For such a format the check before a build adds a line for this computer's graphics memory from the hardware probe (the whole model at 16 bit, or one layer with the calibration's activations, estimated from the model's config.json), and without a GPU with memory of its own it does not fit; the Builder shows the line, and Ditto's warning names the graphics memory and a format of the target that quantizes on the CPU. A CPU format is checked as before.
- `2026-11-24 11:05 UTC` · `v3.4.0` **Switch Ditto on and off, everywhere or in one window** ([Features](docs/Features.md#experimental), [design](docs/DESIGN.md#targets-hardware-and-templates)): once Ditto is set up, the switch "Ditto" in the tool bar turns it on and off for every window, and the Builder and the module wizard each have a switch "Ditto in this window" that turns it off there alone. Off, the window's Ditto buttons (Ask Ditto for Config, the board advice's Ask Ditto, the wizard's AI import and its proposals of the format values and the dependencies) are disabled and say which switch is off, and an answer that arrives later fills nothing; the main switch off, the chat says Ditto is off and keeps the question. The Builder's check box "Enable Ditto AI Optimization" became its switch, so Ask Ditto for Config is ready without ticking it first. Both settings (`ditto_enabled`, `ditto_off_in`) are remembered and only you change them; no AI can. Without Ditto set up nothing changes.
- `2026-11-24 08:55 UTC` · `v3.4.0` **Take a smaller model Ditto proposes with one click, and Ditto says whether this computer can build it** ([Features](docs/Features.md#ditto-the-assistant), [design](docs/DESIGN.md#targets-hardware-and-templates)): when a model fits the board at no type, the smaller models of its family that fit now stand under "Ask Ditto for Config" with one button each (the model, its type, its need and the board's memory). Only your click fills the model and its type into the build form, marked like every fill of Ditto's, and Undo brings your own model back as your choice; if you changed the model since Ditto's answer, the click fills nothing and says so. The form takes your click as your consent for the model you had chosen (`GuiForm.fill(..., consent=...)`, only from the window's own code, never from an AI's call). Ditto also gets this computer's check before a build for every format the target offers (disk, memory of the conversion, and the graphics memory when the build uses the GPU; `BuildService.host_for`, the same check the Builder shows before a build) as a fact, and the log shows the check of the chosen build; when a part does not fit, a warning says what works instead, each from the framework's checks: the same build without the importance matrix, another format this computer can build, else a computer with more memory or disk or a smaller model. Nothing is taken out of the choice for it: you decide when you start the build, as before. The framework has no format that is quantized on the GPU yet (its pipelines are GGUF, RKLLM and RKNN), so a check of the graphics memory per layer comes with the first such format.
- `2026-11-24 02:34 UTC` · `v3.4.0` **When a model is too large for the board, Ditto names smaller ones of its family that fit** ([Features](docs/Features.md#ditto-the-assistant), [design](docs/DESIGN.md#targets-hardware-and-templates)): with the warning of Ask Ditto for Config come up to three smaller models of the same publisher and series (for Qwen3.5-9B-Instruct the 4B, 2B, 0.8B), found with the public Hugging Face search, each checked with its own config.json and the same memory estimate, and only those that fit, with the type and its need. Ditto never switches the model by itself; offline there is the warning alone. Second step of Ditto as the pilot; new tests in `tests/test_ditto.py` and `tests/test_memory_estimate.py`.
- `2026-11-24 01:29 UTC` · `v3.4.0` **Ask Ditto for Config only proposes what fits the board** ([Features](docs/Features.md#ditto-the-assistant), [design](docs/DESIGN.md#targets-hardware-and-templates)): with a board chosen, Ditto first gets the framework's memory estimate for every type the board offers. A type that does not fit is not offered to it, the estimates of the others are given to it as facts, and the Builder log shows the estimate of the chosen type. When none fits, Ditto is not asked at all: you get the smallest type with a warning that the model is too large for the board. These numbers come only from the framework, never from the model's answer. First step of Ditto as the pilot; new tests in `tests/test_ditto.py` and `tests/test_memory_estimate.py`.
- `2026-11-24 00:04 UTC` · `v3.4.0` **The hardware probe says what Ditto should search for** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): `get_hardware_probe` now returns `research_questions`, filled from fixed templates with the probe's SoC, NPU, board, distribution and GPU (for example "rockchip rk3566 datasheet", "Radxa ZERO 3 debian 12 kernel", "NVIDIA GeForce RTX 3090 compute capability"). Only those keys are read, each value must match a strict pattern, so a host name, an address or a serial number can never be part of a question; each search still asks you as before. New tests in `tests/test_research_questions.py`.
- `2026-11-23 21:45 UTC` · `v3.4.0` **Ditto can propose a claim about a stored page, and fixed rules check it** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): the optional tool `propose_archive_claim` (hidden until you enable it, then no question per claim) takes a key, a typed value, a sentence, the address of a web page already in the knowledge base and a quote. The framework checks it against the stored page: the quote must be on it, the value in the quote (a number with its unit, a version as written), the page a public web page; it sets the ground itself. One page enters unconfirmed and waits for more; two domains with the same passage count once. Another value for the same key from a page never replaces the entry: it is kept as a competing claim, and while there is one Ditto confirms neither. `search_knowledge` shows the value and the competing values. Asking you before an unconfirmed claim is used and the research from the hardware probe follow. New tests in `tests/test_archive_claims.py`.
- `2026-11-23 20:15 UTC` · `v3.4.0` **Ditto's archive recognises the same claim in other words** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): an entry can carry a typed value (text, number, version or flag), normalized so that "6.0 TOPS" and "6 tops", "v1.09.5" and "1.9.5" or "yes" and "true" are the same; case counts only inside code. An offer with the same key and value as a stored entry adds its sources to it instead of replacing it, so the same statement from 3, 5 or 7 independent domains lets Ditto confirm the entry by itself; the first wording stays. A value that is not of its type, or holds private data, is dropped. Entries of phase 1 keep working without a value; the claim of a green-tested build is the flag `true`. This is part 1 of the archive's phase 2; the web research that offers such claims follows. New tests in `tests/test_ditto_archive.py`.
- `2026-11-23 16:31 UTC` · `v3.4.0` **Every pinned version of the repository in one list, offline** ([design](docs/DESIGN.md#mojo-the-health-check)): `python scripts/versions_report.py` (`--json`) lists the base image of every `FROM` of every Dockerfile, every GitHub Action with its commit SHA and version, the tools of the workflows (zig, cargo-deny, cargo-zigbuild), the Rust toolchain, the llama.cpp and whisper.cpp pins, the newest CUDA toolkit and the builder bases of the catalogue, each with whether it is pinned exactly; a Debian or Ubuntu base older than the newest base of its distribution in the catalogue says so. Mojo Oracle's new check `versions` reports such a base in your own targets folder as information, the change being yours after a build on the board. Nothing is fetched; the online check against upstream releases is still planned. It shows that the Rockchip image, the ARM64 target and the CPU template use `debian:bookworm-slim` without a digest. New tests in `tests/test_versions_inventory.py`.
- `2026-11-23 17:00 UTC` · `v3.4.0` **You are told when your NVIDIA driver is too old for the newest CUDA** ([Features](docs/Features.md#local-runtime-and-model-tiers), [design](docs/DESIGN.md#targets-hardware-and-templates)): three places already compared the driver with a CUDA version, and each now says in the same words to update the NVIDIA driver to use the newer CUDA build. The self-built server used to throw away the reason when an older toolkit fitted, so it ran quietly on the older CUDA; its backend reason and the plan's notes now say which newer toolkit the driver kept away. The prebuilt archives' reason gets the same ending, and the pre-flight check of a GPU build also names the other way: an older toolkit of the catalogue in the target's `docker.build_args`. Nothing new beside them: the comparison still uses the catalogue's driver values and the probe's CUDA maximum. New tests in `tests/test_build_recipe.py`, `tests/test_runtime.py` and `tests/test_preflight.py`.
- `2026-11-23 15:00 UTC` · `v3.4.0` **Mojo Miracle writes the missing steps of a module's dependency list into its Dockerfile, after your yes** ([Module Developer Guide](docs/Module_Developer_Guide.md#311-what-the-sdk-and-toolchain-need-as-a-list), [design](docs/DESIGN.md#targets-hardware-and-templates)): Mojo Oracle now also finds a listed system or pip package that the Dockerfile of a module does not name pinned (`dependencies.<target>.steps`: a module made before its list, or a Dockerfile edited by hand). For a module of your own targets folder Mojo Miracle writes the missing steps (the pinned apt packages as one step, the pip packages as the hash-checked wheel step the module generator writes) after the comment line of the module's own pip packages; it shows the plan first and writes only after your own yes (at a terminal or in the Mojo window, never for an AI). The old file is kept in the state folder first, the write is a compare-and-swap on the file's sha256 and replaces the file whole. A Dockerfile outside your own targets folder, or without that place, stays yours to change. Nothing is installed on your computer, no licence is accepted, nothing is deleted. 15 new tests (`tests/test_mojo_dependency_steps.py`). The dependency list as a whole is now built; the Orange Pi 6 is its own roadmap row.
- `2026-11-23 13:00 UTC` · `v3.4.0` **Mojo Oracle lists what a target's dependency list still lacks** ([Module Developer Guide](docs/Module_Developer_Guide.md#311-what-the-sdk-and-toolchain-need-as-a-list), [design](docs/DESIGN.md#targets-hardware-and-templates)): a new check of every Oracle run (`orchestrator/Core/mojo/checks/dependencies.py`) reads the list of each target and reports a list that is not valid (`dependencies.<target>.invalid`, with the step "Check the target"), a vendor file that waits for your yes (`dependencies.<target>.vendor`, a warning with one step "Fetch the vendor file ... under its licence" per file: the guided fetch stays yours, so there is no repair) and an entry nobody read (`dependencies.<target>.gaps`, information). It only reads and starts no program or container; whether a package is in a build image stays what `llm-cli module deps TARGET --in-image IMAGE` shows. 7 new tests (`tests/test_mojo_dependencies.py`). Miracle's repair of a missing package and the Orange Pi 6 are still to do.
- `2026-11-23 12:00 UTC` · `v3.4.0` **Deep Ingest keeps what a page says an SDK requires, and Ditto's proposal of the dependency entries cites it first** ([Module Developer Guide](docs/Module_Developer_Guide.md#311-what-the-sdk-and-toolchain-need-as-a-list), [design](docs/DESIGN.md#targets-hardware-and-templates)): when a page is stored, the sentences and lines that say what an SDK needs ("requires", "prerequisites", "depends on", "must be installed", and the install commands of a package manager) are kept beside the excerpt that says them, in the page's own words on one line (at most 8 per excerpt), found by plain rules and with no model. The proposal of a target's dependency entries puts those statements first in each excerpt it gives Ditto, so they always fit the excerpt's budget; an entry that cites one is still checked against the excerpt's text. The field is derived by the framework: no community pack can set it, an export never carries it, and for a page stored earlier or a pack's page the proposal derives the statements again from the excerpt. 17 new tests (`tests/test_requirement_facts.py`). Mojo's finding and Miracle's repair for a missing dependency and the Orange Pi 6 are still to do. This change and the ones before it wait for one finished CI run before they are pushed: every push cancels the run before it, and the Windows run takes about an hour.
- `2026-11-23 08:00 UTC` · `v3.4.0` **A vendor file of the dependency list is there once it is in your vendor store** ([CLI](docs/CLI_Usage.md#module-deps), [design](docs/DESIGN.md#targets-hardware-and-templates)): a `vendor_file` entry now carries the address of its licence (the licence is read first), optionally the file's sha256 and where the build image gets it, and goes through the same guided fetch as a format's vendor files, so `llm-cli vendor` and the vendor window work on it. `llm-cli module deps` and the edit step's box show it as **there** ("in your vendor store") when you accepted the licence and the file is in your store, which keeps a file only after that yes, and as **waiting for your yes** otherwise; another person's store does not count. 7 new tests (`tests/test_target_dependencies.py`). The CI of the two earlier commits had failed once in its Windows run: a new test used a Windows temp path as a check word, which the schema refuses (a check names a program of the Linux build image); the test now does not depend on the host.
- `2026-11-22 23:30 UTC` · `v3.4.0` **Ditto proposes what a board's SDK and toolchain need, and an entry is read, never guessed** ([CLI](docs/CLI_Usage.md#module-propose-dependencies), [design](docs/DESIGN.md#targets-hardware-and-templates)): `llm-cli module propose-dependencies PROBE_FILE` and the wizard's **Ditto: Propose Dependencies** read the entries from the hardware probe and the numbered excerpts of the crawled vendor documentation, each with its reason, its source and its confidence. The framework checks the answer before you see it: an entry whose source is no excerpt Ditto was shown and no key of the probe, one whose name or version the cited source does not say, and a pip package whose sha256 the excerpt does not print are named as gaps and never become an entry, so no guessed package or hash reaches a Dockerfile; a dangerous command is refused and the schema's reasons are shown. The result is YAML, each entry under a comment with its source, confidence and reason, which the wizard's field takes (marked as Ditto's, with its Undo) and `module create --dependencies` reads; nothing is made or installed from it. Deep Ingest's facts of requirements and Mojo's repairs are still to do. 25 new tests (`tests/test_dependency_proposal.py`, `tests/test_dependency_proposal_gui.py`).
- `2026-11-22 23:00 UTC` · `v3.4.0` **A module lists what its SDK and toolchain need, and the wizard shows whether it is there** ([CLI](docs/CLI_Usage.md#module-deps), [design](docs/DESIGN.md#targets-hardware-and-templates)): `target.yml` gets `template_variables.dependencies`, a list of entries with a name, a pinned version, a kind (system package, pip package, vendor file, base image, board driver), where it comes from, the source of the statement (an entry without one is a named gap), a check and whether the licence lets it be passed on. A system package becomes a pinned apt package and a pip package a hash-checked wheel (`--no-deps --require-hashes`, so every package of a tree is an entry of its own) in the Dockerfile of the module's build image, so it is installed by the build and never on your computer; a vendor file waits for your own licence acceptance, a driver of the board is only listed for the pre-flight check. A check is a program of a short list that only looks, started without a shell. `llm-cli module deps TARGET` lists each entry as there, missing, waiting for your yes or on the board (`--in-image` asks inside the build image), `llm-cli module create --dependencies FILE` and the wizard's field make the list, and the edit step has a box with **Check**. Ditto's proposal of the entries, Deep Ingest's facts of requirements and Mojo's repairs are still to do. 36 new tests (`tests/test_target_dependencies.py`).
- `2026-11-22 22:00 UTC` · `v3.4.0` **The scrub puts words a script can hold in the files of a pack, not `<ip>` and `<user>@<host>`** ([design](docs/DESIGN.md#community-recipes-and-packs)): the marks the privacy scrub left (`<ip>`, `<mac>`, `<email>`, `<jwt>`, `<host>`, `<user>`) are redirections in a shell script, so an export of a script with `ssh dev@board` produced a script that did not run. In the files of a target, recipe or block pack the scrub now writes `ip-removed`, `mac-removed`, `email-removed`, `jwt-removed`, `host-removed` and `user-removed`; the export and `zoo verify` use them for these packs, and they are fixed points of the scrub, so a pack that carries them passes its own check. A knowledge page keeps the readable marks. With this, the release check of what is shared and the wizard's local layer are complete, and their roadmap row leaves. 6 new tests (`tests/test_scrub_words.py`, one of them runs `bash -n` on a scrubbed script).
- `2026-11-22 21:00 UTC` · `v3.4.0` **The chat underlines in your sent question and in the answer what the filter replaced** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): after an answer from a cloud provider, the stretches of your question and of the answer (with its values put back) that the prompt filter had replaced carry the wavy underline, next to the symbol that lists them by place and kind. The bubbles stay plain text: a bubble with such a stretch gets a read-only plain-text document in place of its label, so no rich-text API is used. A value that the chat already shows as REDACTED in your bubble has nothing to mark there. The marks go with the symbol (a click, the next question). The marks in a tool's confirmation are still to do. The CI of the earlier commit failed in the run without the GUI extra because a new test file imported Qt before checking for it; it skips now. 4 new tests.
- `2026-11-22 19:00 UTC` · `v3.4.0` **The chat tells you quietly what the filter replaces before a question leaves your computer, and what it put back** ([CLI](docs/CLI_Usage.md#ditto-ask), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): for a cloud provider, a small symbol at the edge of the chat panel. While you type, the stretches of your field that the filter will replace are underlined with a wavy line and the symbol's mouse-over lists them by place and kind with a count, so you see it before anything is sent; after the answer the symbol lists the whole request by place (your input, history, system prompt, tool results, knowledge excerpts, tool arguments) and what was put back in the answer. A secret is named by a short label (SECRET_1), never by its value or the placeholder that was sent; nothing is shown for a local model or when nothing is replaced. A click, an empty field or the next question hides it. `llm-cli ditto ask` prints one dim line on standard error with the same list. The marks in the sent message, the answer and a tool's confirmation are still to do (the bubbles are plain-text labels). 24 new tests (`tests/test_filter_report.py`, `tests/test_filter_notice.py`, `tests/test_llm.py`).
- `2026-11-22 17:30 UTC` · `v3.4.0` **A secret in a prompt gets a placeholder that comes back in the answer you read** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): until now every secret was redacted for good before a prompt went to a cloud provider, so an answer that needs the value (a configuration file Ditto writes) could not have it. Now the filter replaces each secret (a key format, and a password or token that only its place gives away) by `<SECRET_...>`, built as the placeholders of personal data are, so a re-sent history stays identical and filtering twice changes nothing. The request that leaves holds no value; the text of the answer gets the value back; the history, a tool's arguments and the structured result keep the placeholder, so a secret never travels on through them. Credential headers and query parameters are still hidden for good, a web query never carries a secret or its placeholder, and a pack's scrub still redacts for good. No tool of the framework takes a secret from the model's arguments (a board is reached with the framework's own paired key), so the credential by name waits for the first tool that needs one. 241 new tests (`tests/test_secret_placeholders.py` and `tests/test_llm.py`: every kind of the pattern table in four contexts, the placeholder's stability, where the value comes back).
- `2026-11-22 16:00 UTC` · `v3.4.0` **The wizard's local layer for private values is finished: the CPU and CMake flags stay plain and public** ([design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): the flags describe the hardware and the target, so they belong to the target, not to the person, and are no secret. They keep refusing `${...}`, are judged by the checks, recorded in `target.yml` and shared by a pack. A private path that a CMake option needs goes through the setup commands, which take `${LOCAL_NAME}`. With this decision the layer's row leaves the roadmap: the file, the mount, the stage runner's export, the wizard's move, the command `module local` and the box in the edit step are built.
- `2026-11-22 15:10 UTC` · `v3.4.0` **A module of your own can be deleted: `llm-cli module delete TARGET` and the button "Delete Module..." in Build > Targets...** ([CLI](docs/CLI_Usage.md#module-delete), [design](docs/DESIGN.md#targets-hardware-and-templates)): until now nothing in the framework removed a module, so a module deleted by hand in a file manager also left its file of private values behind and skipped every protection of the other deletions. Now the exact list comes first, the same list every deletion uses: the module's folder with its size and the file of its private values with the number of values, never a name or a value. "No" is the default; the module goes to the trash (`llm-cli trash restore` brings back the folder and the values) or for good, the audit log records it first, and a list that changed meanwhile deletes nothing. Only a module of your own targets folder can go: a target the framework ships and a module installed from a pack are refused with the reason (a pack leaves by uninstalling it), and so is a module that a running build of this program uses. The button is enabled for your own modules only. It is yours alone: no tool of an AI, no delegation and no standing approval deletes a module (a test reads the tool folder for it). The target registry is read again afterwards, so the Builder's lists lose the module. The records and files of builds stay (their own list), as does the vendor store. 24 tests (`tests/test_module_delete.py`) cover the list, the refusals, trash and for good, the restore, every actor, a changed list, the audit first, the values staying with a module whose folder cannot go, the command and the button.
- `2026-11-22 14:30 UTC` · `v3.4.0` **See and change a module's private values: `llm-cli module local list|set|remove`, and a box in the edit step** ([CLI](docs/CLI_Usage.md#module-local), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): `list TARGET` names the values and hides them (`--reveal` shows them on your own terminal); `set TARGET NAME` asks the value hidden, or reads one line from standard input with `--stdin`, and has no option that takes it as an argument (the shell would keep it in its history); `remove TARGET NAME` removes one value, `remove TARGET` all of them after asking (No is the default). In the GUI it is the box "Private values of this module" of the existing edit step, the wizard's last page and Build > Targets... > Edit Files...: the names with hidden values, Add a Value..., Change the Value..., Show the Value and Remove the Value (asked first, No is the default); the box is there when the module has values or holds a `${LOCAL_NAME}`. No second wizard and no new window. The framework's AI tools still see the names only. Tests in `tests/test_modules_env.py`: the command's three parts, no value in a list, the hidden prompt, no `--value`, the question before a removal, the box's add, change, show and remove, the refusal of a name that is no local name, and the parity of the command with its mouse path. No command removes the file of a module that was deleted by hand (there is no command that deletes a module); `module local remove TARGET` does.
- `2026-11-22 12:00 UTC` · `v3.4.0` **The module wizard takes the values private to your computer out of a module and puts them in your own file** ([design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): when a module is made (the wizard, `llm-cli module create`, `create_target_module`, Ditto's module), the setup commands and the quantization logic are searched with the rules the framework already has: a path on a network drive or an external volume, a Windows path, an internal domain, the key file of `ssh -i`, and every secret of the pattern table, also those that only their place gives away (`--password X`, `sshpass -p`, `DB_PASSWORD=...`, a password on standard input). Each value becomes `${LOCAL_PATH_1}`, `${LOCAL_SSH_KEY_1}`, `${LOCAL_HOST_1}`, `${LOCAL_PASSWORD_1}` or `${LOCAL_SECRET_1}` in the module and goes to `modules_env/<target>.env` of your state folder (mode 0600); the same value keeps one name, a name in use is never taken, and a longer path is a value of its own. A value inside single quotes is written so that the variable still expands (`'dev:'"${LOCAL_PASSWORD_1}"''`); a script with the values replaced prints what the original printed (tested with bash). The command, the wizard's last message and the tool's result name each variable and what it is, never a value. The file is written last, so a module that is refused leaves none, and the values never reach the data the templates are filled from. What the file cannot hold stays where it is for the export to stop at (a private key block over several lines); the flags and the package list are not changed (they refuse `${...}`). So a module made this way has nothing left in its files that the export review would stop at. Tests: `tests/test_private_values.py` (28: each kind found and replaced, the report without a value, only the shell fields, names kept and never reused, the bash round trip, the generator with its file and a folder without any value, no file after a refusal, the export review finding nothing). Not built yet: a command and a window to see and change the values, and the removal of the file when its module is deleted (ROADMAP).
- `2026-11-21 21:30 UTC` · `v3.4.0` **A module can keep values private to this computer in a file of its own, and a build hands it to the stages without putting a value into the module or the image** ([design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): the file `modules_env/<target>.env` in your state folder (mode 0600, never in a module folder, `modules_env/` in `.gitignore`) holds `LOCAL_NAME=value` lines (`orchestrator/Core/modules_env.py`: names, one-line values, an atomic private write, a build's own copy). Every build container (the build, the importance-matrix job and the tuning) gets the copy read-only at `/build-cache/local`, named by `LOCAL_ENV_FILE` (as the board's probe is handed over); the stage runner reads it line by line without evaluating anything, skips a line that is no `LOCAL_NAME=value` and a name outside `LOCAL_[A-Z][A-Z0-9_]*`, and exports the variables to the stage modules; a changed file is an input of the stages (only its digest enters theirs), and a missing file stops the build with the reason. A module holds `${LOCAL_SDK_DIR}` in its setup commands or quantization logic, never the value. A value is not merged into the module's text, because the module is copied into the image layers, which are cached and can be exported. The build's log names the variables, never a value. The runtime layer's scripts changed, so its manifest and the shipped history have the new digest. Tests: `tests/test_modules_env.py` (the file, its rules, the mount in the build and the importance-matrix container and none without values, the runner with a value full of quotes, `$(...)` and backticks that nothing evaluates). Not built yet: the wizard moving a private value it finds into the file, and a command and a window to see and change the values (ROADMAP).
- `2026-11-20 14:10 UTC` · `v3.4.0` **Data that is private to this computer no longer goes into a pack: the export stops at it, with a proposed replacement** ([CLI](docs/CLI_Usage.md#zoo-export), [Features](docs/Features.md#export-for-community), [design](docs/DESIGN.md#community-recipes-and-packs)): a measurement planted 19 local data in a module the way the module wizard makes one, and 15 survived the pack scrub. Now a probe's serial number, machine id, UUID and host name line and a known_hosts entry are replaced without asking, and what is private but sits in a script or a file stops the export of a target, recipe or block: a path on a network drive or an external volume, a Windows drive or share path, an internal domain (`nas.lan`, `git.company.internal`), a line of an SSH configuration and the key file of `ssh -i`. The error names every place with a proposed replacement, an example such as `/path/to/example`, `host.example.com` or `~/.ssh/id_example`, and never the original (an AI reads errors too; the person gets the originals in the terminal and in the dialog). The person accepts the proposals (`zoo export --accept-proposals`, the tick "Accept the proposed replacements") or edits the lines; there is no option that keeps a private original, and the tool `export_pack` of an AI has none either. `zoo verify` and the community repository's check apply the same rule, so a pack that passes the export passes the check. What the shape cannot tell (a folder below `/opt`, `/srv` or `/data`, a name in a comment) is not guessed; that is the wizard's local layer (ROADMAP). Crawled pages in a knowledge pack are other people's public text and are not reviewed. Found by the tests and fixed: the first proposals `<serial>` and `<host>` were syntax errors in a build script (now `serial-removed`, `host-removed`), and a path with a space (`C:\\Program Files`) was taken for a private one. Tests: `tests/test_export_review.py` (13 private shapes found and gone after their proposal, 5 certain ones replaced, 21 harmless texts left alone, no overlap, the standard library only, linear time) and five export tests in `tests/test_zoo.py` (stop with proposals and no original in the message, accept, certain data, the check of a pack, no review of knowledge).
- `2026-11-20 11:20 UTC` · `v3.4.0` **Secrets that only their place gives away are redacted too: passwords and tokens in the flags of a command, in configuration without quotes and on standard input** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): a first measurement put 24 such samples through the redaction, the privacy filter for cloud providers and the pack scrub, and 12 of 15 first samples got through, while all 19 key formats of the pattern table were gone in every context (76 of 76). Fifteen rules in the one table (`orchestrator/security/secret_patterns.py`), runtime redaction only, so the repository scan reports nothing new: `--password`, `--token`, `--passphrase` and the like, `sshpass -p`, `mysql -pSECRET`, `curl -u user:pass`, a `.netrc` password, `SSHPASS=`, `PGPASSWORD=` and `MYSQL_PWD=`, `password:` in YAML, properties and JSON (also a short one, and one inside a string), a token or key in YAML with 12 characters and a digit or a capital, `chpasswd`, `echo ... | sudo -S`, `wpa_passphrase` and `psk=`, `openssl -passin pass:` and the password flag of a container registry login. A reference (`$VAR`, `<placeholder>`), a flag and words such as `required` or `null` stay, `max_token: 1024` too, and a value that an earlier rule already replaced keeps that rule's marker. Found by the tests and fixed at the root: the first version of two rules read to the end of the line for every `curl` or `mysql` (8 seconds on a line of 220 KB, now bounded to 200 characters), and the first version of the key rule clobbered the Google rule's `AIza-REDACTED` and had a capital-or-digit check that the case-insensitive flag switched off. Tests: `tests/test_secret_by_place.py` (24 secrets in their places through the redaction, the privacy filter and the pack scrub; 24 harmless texts unchanged; the repository scan reports none of them; the time stays linear) and a sample per rule in `tests/test_secret_scan.py`. Not yet built: the placeholders that give a secret back where the person looks, and the private data in the pack export (both on the roadmap).
- `2026-11-18 22:44 UTC` · `v3.4.0` **The knowledge base's storage is released after 1 second without use, and a second process waits up to 2 seconds** ([Features](docs/Features.md#knowledge-base-rag), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): the numbers were 30 seconds of idle time and 5 seconds of waiting, so a second process (the GUI, the CLI or an MCP server) that asked within 30 seconds after the first one's last use was turned away with "in use by another framework process" although the first was only idle. The look found no reason for them but the old storage, which opened in 3 to 19 seconds; Qdrant Edge reopens in tens of milliseconds (measured with the real engine: 22 ms at 1 000 excerpts, 63 ms at 20 000, closing 5 to 17 ms, `optimize()` under 1 ms). The wait stays longer than the idle time, so a process that asks while the other one is idle always gets the storage; it is turned away only when the other is in use without a pause of a second, and the message names the idle time. One process at a time, the lock file and the clear error stay. Tests: `tests/test_rag.py` (the two values and their relation, the error text, and a second manager that gets the storage by waiting while the first is idle; with a wait that is too short that test fails with the user's error).
- `2026-11-18 19:25 UTC` · `v3.4.0` **Linux writes down what the installer installed, and `scripts/uninstall.sh` removes exactly that** ([README](README.md#installation), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): until now only Windows knew what its installer had installed, and Linux had no uninstaller. `install.sh` now notes each package it installs and writes them into `install-manifest.json` in the installation folder, one entry per component (Python, 7-Zip, Docker, Podman, rsync, git and GNU tar) with the package manager as its kind (apt, dnf, zypper, pacman, apk): **only a package that was not installed before the call and is installed after it**, so a package that was there before is never written down, not even beside one that was missing. It also writes when the run stops with an error. `sudo ./scripts/uninstall.sh` (or `--dry-run` without root) shows the entries and asks: what only the framework uses once, each package on its own with a warning and No as the answer. A package is removed only with the tool that **refuses when another package needs it** (`dpkg -r`, `rpm -e`, `pacman -R`, and for apk the reverse dependencies are read first), never with `apt-get remove`, `dnf remove` or `apk del`, which remove the dependents too; a refusal says why and how to do it by hand. Packages that only came as dependencies stay (the script names `apt autoremove` as the person's own choice). The installation folder, the launcher, the group `llmcf`, the menu entry and the person's folder are not removed yet; the script names them, and the roadmap has a row for them. Tests: `tests/test_install_manifest_linux.py` (bash with fakes for the package tools), `tests/test_uninstall_packages.py`.
- `2026-11-18 16:33 UTC` · `v3.4.0` **The installers keep a container engine that already answers instead of installing Podman beside it** ([README](README.md#installation), [Features](docs/Features.md#podman-instead-of-docker), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): until now `install.sh` set up rootless Podman even where a Docker service or Docker Desktop worked, and `install.bat` set up Podman beside Docker Desktop. Now both ask the engine first, the way the framework itself asks (`docker --context default version`, as the person and within 20 seconds on Linux): an engine that answers stays, nothing is installed for it, nothing is written to the install manifest (so the uninstaller never touches it), and the installer says which engine it found. Podman keeps its own path (sub-ids and the person's service), `--engine=podman` or `--engine=docker` turns the rule off, and `--rootful` keeps its meaning. A kept Docker service behind the group `docker` is named with what it means and changed in no way. On Windows a `docker` that is installed but does not answer (Docker Desktop is not running) gets a note to start it, and no Podman beside it; where Podman is there, its machine is started as before. The dry run and the offline check follow the same rule. A fake `docker` in a real pwsh found that `Select-Object -First 1` ends docker early and leaves its exit code unsure, so the output is read whole. Tests: `tests/test_install_engine_kept.py`.
- `2026-11-18 16:20 UTC` · `v3.4.0` **SearXNG can be moved on to the framework's pinned stand: `ditto web setup --update`** ([CLI](docs/CLI_Usage.md#ditto-web), [Features](docs/Features.md#dittos-web-search), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): the search engine in your own Python folder is pinned to one commit of SearXNG, and until now a newer pin meant installing it again by hand. `llm-cli ditto web setup --update` (and the window's **Update...**) compares the commit recorded in the folder with the pinned one, says what changes (both commits and a link to what changed between them) and asks, with No as the default. It fetches the new copy into a new folder beside the old one, starts it once on a free port to see that it answers, and only then switches the record to it and removes the old one; a step that fails removes the new copy and leaves the old one as it was, so the search engine keeps working. For this, every stand now lives in its own folder `stands/<first 12 letters of its commit>` and `installed.json` names the one in use (a virtual environment cannot be moved, so a new stand is never renamed into place); an installation made earlier works as it is and is moved by its first update. The container way pulls the image again and the container is made new from it at the next search. The settings file and the secret stay, a newer SearXNG than the framework pins is never taken from the network by itself, and offline mode refuses the command. Tests: `tests/test_searxng_native.py` (the stands and the update, with every failing step), `test_searxng_engine.py`, `test_web_search_cli_gui.py`.
- `2026-11-18 16:40 UTC` · `v3.4.0` **The secret-scan git hooks are on in every Claude Code session** ([CONTRIBUTING](CONTRIBUTING.md#6-secret-scan-and-git-hooks)): the hooks that stop a commit or a push with a credential in it work only after `core.hooksPath` is set, which a fresh clone does not have, and a cloud session starts in one. A SessionStart hook (`.claude/hooks/session-start.sh`, registered in `.claude/settings.json`) now sets it at every start, resume, clear and compact, quietly when it is set already, and installs nothing. The reason: test values with the shape of a key (a key header and made-up token formats, in the tests of the web search) reached the public branch `gate`, because the hooks were off there; the CI secret scan found them, nothing was real, and the history of `gate` was rewritten to remove them. Tests: `tests/test_session_start_hook.py` (with a real commit that is refused).
- `2026-11-18 14:20 UTC` · `v3.4.0` **The installer writes down what it installed itself, and the uninstaller removes exactly that** ([README](README.md#installation), [design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): until now the Windows uninstaller knew only the installation folders. `install.bat` now writes `install-manifest.json` in the installation's folder (the shape rag4ll uses) for the programs it installed with winget: Python, 7-Zip, Podman or Docker Desktop, **only when they were missing** (the installer installs "if not exist"). A Python or a 7-Zip that was there before is never written down and so never removed, because other programs may need it. The framework writes the search engine it sets up into the person's own manifest, and takes it out when it is removed. `scripts\Uninstall-LLM-Cross-Compiler-Framework.bat` calls `orchestrator.Core.uninstall_components` before it removes anything: it lists what the installer installed, asks once for what only the framework uses, and asks about each system program on its own, with a warning and No as the answer; `--dry-run` only shows. A manifest it cannot read is never overwritten, and nothing outside what the manifest names is removed. The PowerShell part of `install.bat` is checked in CI with PowerShell's parser and PSScriptAnalyzer errors (`scripts/Check-PowerShell.ps1`). Tests: `tests/test_install_manifest.py`, `test_install_bat_manifest.py` (with a real `pwsh`).
- `2026-11-18 12:10 UTC` · `v3.4.0` **The installer offers the search engine for Ditto's web search, inside its Ditto step** ([README](README.md#installation), [Features](docs/Features.md#dittos-web-search), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): `install.sh` and `install.bat` take `--searxng=ask|own|container|skip` (`LCF_SEARXNG` for an unattended run). The default `ask` says what the search engine installs (about 200 MB in a folder of your own, no Docker, no administrator rights, it runs only while a search needs it) and asks, with No as the default; without a terminal it sets up nothing and says how to do it later. A yes runs `llm-cli ditto web setup --way own --yes` as the person, never as root; `container` is only for whoever wants Docker or Podman. It is never asked with `--ditto=skip`, offline, in the framework's container build or for root, and a failure never stops the installation. Tests: `tests/test_runtime_mode.py`.
- `2026-11-18 10:30 UTC` · `v3.4.0` **Ditto and AI apps can ask the web search: the optional tool `web_search`** ([Features](docs/Features.md#dittos-web-search), [CLI](docs/CLI_Usage.md#ditto-web), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): hidden until you enable it, and you answer every search with the exact words that leave this computer (after the privacy filter, with no placeholder in them) and where they go; a question with a path of this computer or a secret is refused before it is shown and sent nowhere. It returns addresses, titles and short texts of strangers with their origin (manufacturer, repository, forum, other), never a page, marked as external text. The ways, the providers and the address are your settings and no input changes them. At most 60 a day, no standing approval. The tool catalogue has 17 optional tools now; the 40 core tools are unchanged. Tests: `tests/test_web_search_tool.py`, `test_tool_catalogue.py`.
- `2026-11-17 15:40 UTC` · `v3.4.0` **The search engine for the web search is your choice: your own Python folder without Docker, or a container, and it starts only for a search** ([CLI](docs/CLI_Usage.md#ditto-web), [Features](docs/Features.md#dittos-web-search), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): `llm-cli ditto web setup` (and **Set Up...** in the window) now says what it installs (about 200 MB, your own rights, no Docker, no administrator rights, no WSL), how it runs and how to remove it, and asks, with No as the default; `--yes` is for scripts. The default way installs SearXNG's pinned commit in a Python folder of your own (it works on Linux, macOS and Windows: `.github/workflows/searxng-native.yml` proves it on all three; on Windows a stand-in `pwd.py` answers the Linux-only module SearXNG imports, and the archive is unpacked without four web-server templates that Windows cannot store); `--way container` is the opt-in of whoever wants Docker or Podman. SearXNG starts for a search (the first start waits until it answers) and stops right after the last search that needed it, one that you started yourself is never stopped, and the container is no longer restarted by the engine. `--remove` takes it away again; the new setting `web_search_engine` (yours alone) records the way. Tests: `tests/test_searxng_engine.py`, `test_searxng_native.py`, `test_searxng_setup.py`, `test_web_search.py`, `test_web_search_cli_gui.py`.
- `2026-11-15 22:20 UTC` · `v3.4.0` **Ditto's web search: the command and the window, with a search engine set up for you** ([CLI](docs/CLI_Usage.md#ditto-web), [Features](docs/Features.md#dittos-web-search), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): `llm-cli ditto web` (and **Ditto > Web Search...**) searches with every way you turned on, together and merged: a search engine on this computer, search APIs with your own keys (Tavily, Exa, Bright Data, Serper, SearchApi, Brave Search) and a search page's HTML results. A hit is an address, a title and a short text, never a page, and says whether it comes from a manufacturer, a repository, a forum or elsewhere. The question goes through the privacy filter (a query with a path or a secret is refused), a site's robots.txt is respected, offline mode reaches only a search engine on this computer or in your network, and a way that fails is named while the others answer. `ditto web setup` copies the finished SearXNG settings file from the repository (`configs/searxng/settings.yml`; nothing to edit), makes a secret once for this computer and starts SearXNG with Docker or Podman on this computer only. The choice (`web_search_ways`, `web_search_apis`, `web_search_url`, `web_search_brightdata_zone`) is yours alone; keys stay in the secrets store. Not yet: the tool for Ditto and the installer step. Tests: `tests/test_web_search.py`, `test_searxng_setup.py`, `test_web_search_cli_gui.py`.
- `2026-11-15 13:40 UTC` · `v3.4.0` **The test suite warns when a test would change the computer it runs on** ([CONTRIBUTING](CONTRIBUTING.md), [design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `tests/host_guard.py` puts a check in front of every program a test starts; a real package manager that installs, removes or upgrades, a real service command (`systemctl start`, `service ... restart`) or a daemon such as `sshd` prints a `HostChangeWarning` that names the test and the command and says to put a stub on the test's own `PATH`. The test is never failed and the command is never stopped (warn, never break); a program inside a temporary folder of the run counts as a stub. Tests: `tests/test_host_guard.py`.
- `2026-11-15 09:10 UTC` · `v3.4.0` **A page a crawl left out comes back as a link, with what you can do** ([Features](docs/Features.md#pages-that-cannot-be-crawled-stay-private)): the result of a crawl (`get_job_status`, `llm-cli` crawls, the Deep Ingest window) lists every skipped page with its address and reason, and now adds one sentence: nothing is fetched or worked around; open the address yourself, save it as a PDF or HTML and add the file as a private page (`llm-cli knowledge add-private`). Nothing is said when nothing was left out. Test: `tests/test_crawl_tool.py`.
- `2026-11-14 22:55 UTC` · `v3.4.0` **Pages that cannot be crawled stay private** ([CLI](docs/CLI_Usage.md#knowledge-add-private-and-knowledge-remove-private), [Features](docs/Features.md#pages-that-cannot-be-crawled-stay-private), [design](docs/DESIGN.md#knowledge-base-and-deep-ingest)): a page the crawler may not fetch is given to you as a link; save it as a PDF or as HTML and add the file with `llm-cli knowledge add-private FILE [--source ADDRESS]` or by dragging it into **Tools > Knowledge Sources...** (button **Add saved page...**, **Remove private page...**, kind filter **Private pages**). It is stored as a private page: marked private in every list (kind and trust `private`, label `private:...`), never overwritten by a crawl, never put into a knowledge pack, an export, the community's or the global knowledge wiki, never learned by Ditto's archive; one function, `shareable`, is asked by every way out. A snapshot keeps it, counts it in its header and warns on export. Your own AI model, local or cloud, may read it. `llm-cli knowledge remove-private SOURCE [--yes]` removes one and never touches your file. Tests: `tests/test_private_pages.py`, `test_private_pages_cli.py`, `test_private_pages_gui.py`.
- `2026-11-14 20:03 UTC` · `v3.4.0` **Kneron's chips for Ditto's archive, from its own SoC page** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): the KL520, KL530, KL630, KL720 and KL730 that Kneron's SoC page names, and its pages `www.kneron.com` and `doc.kneron.com`, which the maintainer confirmed as Kneron's own.
- `2026-11-14 19:24 UTC` · `v3.4.0` **More manufacturers for Ditto's archive, with the chips their pages name** ([Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): `configs/archive_sources.yml` now also lists Qualcomm (Hexagon, Dragonwing), Intel (Core Ultra NPU), NXP (Neutron), Google Coral, Kneron, DeepX, MemryX, Amlogic and SpacemiT, and every Orange Pi model of its hardware page with its chips (Rockchip RK3588, RK3566 and others, CIX CD8180, Allwinner A733 and T527, Ky X1, Sophgo BM1688, Ascend 310, H-series); a page of any of them that a knowledge-base search returns teaches the archive that the manufacturer's own page exists for those chips. An entry's sentence may now be 600 characters long (it was 400), because one vendor names about twenty chips.
- `2026-11-13 22:45 UTC` · `v3.4.0` **Ditto's archive: what Ditto learned from tool results, with its ground, a level and Undo** ([CLI](docs/CLI_Usage.md#ditto-archive), [Features](docs/Features.md#dittos-archive), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): `llm-cli ditto archive` and **Ditto > Ditto's Archive...** list, search, confirm, withdraw, delete and undo the entries of a searchable archive that lives in its own collection of the knowledge base's storage; Ditto and AI apps read it through the new argument `scope` of `search_knowledge` (`knowledge`, `archive` or `both`), so the catalogue keeps its 40 listed tools. Every successful tool call of every caller can teach it: a built model whose functional test passed (only target, board, format and quantization the target declares make an entry) and a page of a listed manufacturer's website (Radxa, Rockchip, Orange Pi, CIX, Hailo, Axelera AI, SunFounder, NVIDIA, AMD, Apple, Banana Pi, each with the chips its pages name in `configs/archive_sources.yml`). An entry is one plain sentence from typed fields, never copied text; anything with an address, an e-mail address, a path or a secret is dropped. A newer entry replaces the older one with the same key; a text you confirmed is kept as a copy that Undo swaps back. Ditto confirms an entry by itself only with 3, 5 or 7 independent sources (different domains) by your setting `ditto_archive_security` (default mid; only you change it); comparing the same statement across domains is still to do.
- `2026-11-13 06:30 UTC` · `v3.4.0` **Cloud caching the provider's way: Claude's cache points, a lifetime setting and a soft cost cap** ([CLI](docs/CLI_Usage.md#ditto-context), [Features](docs/Features.md#the-context-window-counting-and-compaction), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): Ditto's requests to Claude carry two cache points where Anthropic's prompt caching guide puts them (the system text, which closes the stable start of tools and system, and the automatic point on the conversation's newest block), both with the same lifetime; through OpenRouter an `anthropic/...` model gets the same, every other upstream nothing extra; OpenAI and Google cache by themselves, local engines get nothing. Tools stay sorted and the system text holds no time stamp, so the start stays byte for byte the same across turns. `ai_cache_ttl` is 5 minutes by default or 1 hour; `ai_cache_cost_limit` (1.00 USD by default) is a soft cap on the estimated cache writes of one conversation, priced from a pinned table with its sources: crossing it brings a notice and a console line, once, and caching goes on. The cache numbers of every answer are read from each provider's own usage fields (Anthropic's 1-hour part included, OpenRouter's written tokens), shown as a did line in the Ditto console and by `ditto ask`, summed per conversation, and shown by `llm-cli ditto context` (`ditto context cache --ttl --cost-limit`), the new Cloud cache box under Settings > Language model > Context window, and `get_status` (read-only). `llmcf config set ai_cache_ttl` and `ai_cache_cost_limit` are new keys. A request's own `cache_ttl` now defaults to the setting instead of a fixed 5 minutes.
- `2026-11-13 03:39 UTC` · `v3.4.0` **The runtime layer's tools from the build's preload, on a computer that never had a network** ([CLI](docs/CLI_Usage.md#build-preload), [Features](docs/Features.md#calls-retries-and-fallback), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): an offline build on a computer without the runtime layer's static busybox and setpriv was refused, naming three ways that all need the network once. Now the build's preload also carries what the way `build` needs when this computer has neither the tools nor their sources, also when the build container image is already here: `preload.sh` and `preload.ps1` fetch the builder's base image by the digest llmcf pins (with its documents, every blob checked), the util-linux, busybox and libcap-ng tarballs by their pinned sha256 and the builder's distribution packages checked against the signed lists, needing neither llmcf nor a container engine there. `llm-cli build preload take` (and Take in a preload... in the GUI) checks all of it against this installation's pins, never against the archive's own words, refuses a tampered or missing file and keeps the rest in `build-preload/runtime-toolbox/`; the next offline build loads the checked base, builds both tools in the builder image with the network `none` and records them as always, and the layer check passes. The builder's Dockerfile takes its base and the preload's packages as build arguments. A build's preload now also brings the installed packages that apt upgrades together with a package of the same source (xz-utils took liblzma5 along in debian:13-slim, and the build failed without its .deb).
- `2026-11-12 16:02 UTC` · `v3.4.0` **Ditto's real context window per model, counted tokens, a turn budget and a compaction you can undo** ([CLI](docs/CLI_Usage.md#ditto-context), [Features](docs/Features.md#the-context-window-counting-and-compaction), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): every chat turn now fits the real context window of the model Ditto talks to. The window comes from one function with its source named: Ditto's local server is started with the context its measured memory leaves (`-c`) and `/props` confirms it; Claude's Models API (`max_input_tokens`), the model lists of OpenRouter (`context_length`) and vLLM (`max_model_len`), Ollama's loaded model (`/api/ps`), LM Studio and llama.cpp servers are asked, an answer kept for 24 hours; else a table in the repository with source and date (Claude's models), else a conservative default of 32768 tokens (the window Ditto's chat with its tools is built for), or your setting `ai_context_window`. Tokens are estimated per model family with ratios measured on llama.cpp's tokenizers (`scripts/measure_token_ratio.py`) and calibrated by every answer's own usage; near the window the exact count is asked where it is free (the local llama.cpp server's `/apply-template` and `/tokenize`, Claude's `count_tokens`). Explicit rules decide each turn: room for the answer (the request asks for no more), a margin, the system text, tools and question (a question that does not fit is refused with the numbers), excerpts and history; past 75 % the newest turns stay word for word and the older ones are summarized into a note of decisions, open tasks and facts. Inside a turn, before every follow-up request of the tool loop, the request is counted again: a tool result too large for the window is cut to its share with a marker saying how to get the rest, then older results of the turn become short notes while the latest stay whole, each said in the console. The original is kept in the conversation file: Ditto > Advanced > Context Window... (Settings > Language model > Context window) and `llm-cli ditto context` show the window, its source, the counting and the compactions, `ditto context original` the original, `ditto context undo` brings it back; what was compacted or cut is a line of Ditto's in the Ditto console. `chat_context_limit` now defaults to 0 (automatic) and stays your ceiling when set. AI apps read the window, read-only, in `get_status`.
- `2026-11-12 09:44 UTC` · `v3.4.0` **Vendor files and toolchains that may not be passed on: fetched under your own licence acceptance** ([CLI](docs/CLI_Usage.md#vendor), [Module Developer Guide](docs/Module_Developer_Guide.md#39-values-proposed-by-ditto-a-form-per-value-vendor-files-under-their-licence), [design](docs/DESIGN.md#targets-hardware-and-templates)): a format's `vendor_files` now name, besides the vendor's download page and the licence address, the file's sha256 and size when the vendor publishes them, where the build image takes it (`dest`, `executable`), whether the address is the public file itself (`direct`) and a licence text the target ships (`licence_file`). `llm-cli vendor fetch TARGET NAME` and **Build > Targets... > Vendor Files...** show the whole licence text; only your own yes accepts it (a tick and **Accept**, or a typed yes; no option skips it, a run without a terminal refuses, an AI never accepts), recorded with the channel, the account, the time and the sha256 of the text. The file you downloaded (`vendor add`, **Add the File...**) is checked by its sha256 (a mismatch is refused and nothing is kept; without a published sha256 you confirm the file's own) and kept in your own vendor store, never in a module, pack, package, preload or bundle; a direct pinned file is downloaded by the framework after your yes. A build stages each file with a `dest` from the store into its image, checked again, and stops before building, naming the fetch, while one is missing; the build's preload lists such files as not carried. `get_target_capabilities` gives AIs the facts (`vendor_files`), no tool accepts or fetches.
- `2026-11-12 09:44 UTC` · `v3.4.0` **Ditto proposes a target format's values from the probe and the vendor's documentation, and the wizard asks them as a form per value** ([CLI](docs/CLI_Usage.md#module-propose-values), [Features](docs/Features.md#hardware-probe-and-new-targets), [Module Developer Guide](docs/Module_Developer_Guide.md#39-values-proposed-by-ditto-a-form-per-value-vendor-files-under-their-licence), [design](docs/DESIGN.md#targets-hardware-and-templates)): for a board with an accelerator of its own, Ditto proposes the general template's variables one value at a time from the hardware probe and the excerpts of the crawled vendor documentation, each with its reason, its source (the page's address, a probe key or the template) and its confidence; the framework leaves a value without such a source empty and names it as a gap, drops a path the template does not have, refuses a dangerous command and checks every value, so the result is a draft you complete. The wizard's AI analysis proposes them when the probe names an accelerator, **Ditto: Propose the Values** asks again, `llm-cli module generate-ai` prints them (and uses them only when complete and you say yes; `--formats-out FILE`), `llm-cli module propose-values PROBE [--out FILE] [--json]` gives them as data, and the repair analysis of such a module proposes changed values from the failed build's log before a diff of the files. The wizard's flags page and the edit step show the formats as a form generated from the schema (a tab per format, the help text, required fields, the reason of a failing check under its field, Ditto's proposal beside it, **YAML (advanced)** for the text); at a terminal `module create|edit --ask-values` asks each value, `--set FORMAT.PATH=VALUE` sets one, and `llm-cli module fields --json` lists the fields. Tested with a stand-in model on the provider layer; no format other than GGUF was built on its hardware yet.
- `2026-11-12 04:56 UTC` · `v3.4.0` **A portable model archive for a computer without a network** ([CLI](docs/CLI_Usage.md#models), [Features](docs/Features.md#a-model-archive-for-a-computer-without-a-network), [design](docs/DESIGN.md#hugging-face)): `llm-cli models archive write OWNER/NAME --to FILE` (or Write a Model Archive... in the Models tab's Model Archives... window) writes one Hugging Face model at its exact commit into a `.llmcfmodel` file (`llmcf-model/1`): the files a build of it stages (weights, `config.json`, `generation_config.json`, the tokenizer files, the chat template, the model card; no ONNX, GGUF or hidden files), the licence and gating of the model and of its base models, a sha256 per file and one over the whole, signed with your own key with a purpose prefix of its own, written through a `.part` file. `llm-cli models archive take FILE` (or Take in a Model Archive...) checks it in quarantine before anything uses it (the file's sha256 with `--sha256`, the zip's layout, the manifest, the required signature, with `--from` the writing computer's key, every file's sha256) and takes it in only after your yes to its licence, at a terminal or in the window; nothing of a failed check stays. A build names the model as `OWNER/NAME@COMMIT` (or the new `build start --revision COMMIT`) and mounts the archive's files into its network-less sandbox without any request to Hugging Face, offline and online; offline mode's model list, the Models tab (kind `archive`) and `models archive list|delete` show and remove them. An archive is never uploaded and no AI tool reaches it. The build's preload is recorded as the tool pack: no second structure. Tested with a real model: a 272.6 MB archive of a 135M-parameter chat model written online, taken in on a second installation in offline mode, and converted to F16 GGUF from the archive's files in a process without a network.
- `2026-11-12 01:00 UTC` · `v3.4.0` **A vendor image published only as a file as a source image** ([CLI](docs/CLI_Usage.md#build-source-image), [Module Developer Guide](docs/Module_Developer_Guide.md#38-the-general-template-formats-as-variables), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): a target's `source_images` can name an image its vendor publishes only as a file to download (a `docker save` archive, legacy or the OCI layout Docker 25 and later write, or an OCI image layout archive, also gzip-compressed) by `archive:` with the file's sha256 (optionally the image's config digest and the file's name) instead of a registry digest; never by a path. You give the file with `llm-cli build source-image take FILE --target TARGET`, **Take from an image file...** in **Build > Build Container Images...** (next to **Source images**, the list of a target's source images and their files in your cache), or the build's preload script with `--image-file FILE` (`-ImageFile` in PowerShell). The image reader checks the file's sha256 before anything in it is read, chooses the image of the platform (a file without one is refused, naming what it has; two need the config digest), checks every document and layer against its digest and every layer against the config's `diff_ids` (gzip-compressed and uncompressed layers; zstd is refused), and then reads the layers with the same code as a registry image's: from the top down, whiteouts honoured, only named regular files taken, each against its sha256, a path with `..`, a link or a device file refused. Nothing is unpacked, loaded into the container engine or run, and the file is not kept. Offline the plan names a missing image file as a source with that step; an online build without its files stops before anything slow. Also fixed: the file buttons of Build Container Images (**Take in a preload...**, **Import from file...**, **Export to file...**) did nothing when clicked.
- `2026-11-11 20:17 UTC` · `v3.4.0` **The build image's distribution packages in the build's preload** ([CLI](docs/CLI_Usage.md#build-preload), [Features](docs/Features.md#calls-retries-and-fallback), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): an offline build whose image installs packages with apt no longer needs a package mirror. The build's preload scripts (`llm-cli build preload write`, the dialog of an offline Start Build, **Build > Build Container Images...**) now also fetch the packages every stage of the target's Dockerfile installs, read from its `apt-get install` lines for this computer's architecture (`orchestrator/Core/image_packages.py`; a line it cannot read for certain, such as a `case` or an unknown variable, is named, never guessed), with their dependencies resolved against what the stage's base image already has (its os-release and dpkg status, read from the image's layers without running it, on this computer or from the image the preload fetches), checked against the distribution's signed `Release` and package lists with the archive keys pinned by fingerprint, in the board preload's `packages/` folder inside the build's preload (`scripts/deb_preload.py` now travels in the scripts). `build preload take` checks that folder as a board preload is checked, and again with `gpgv` against a keyring of the pinned keys only when this computer has it; a changed list or `.deb` is refused. An offline build then stages the packages into its build context as a file repository (`Signed-By` the pinned keys, never `trusted=yes`), and ARM64's and Rockchip's Dockerfiles take it with the new source argument `APT_PRELOAD`: the image's own sources are set aside, apt checks every signature, list and package again, and the image gets its sources back afterwards. Tried for real: ARM64's preload made from the written script (139 packages), taken in, and both stages' apt steps built with `--network none` through BuildKit and the legacy builder; a changed `.deb` in the build context was refused by apt. The template's Dockerfiles take the same steps, so every target the module wizard generates is covered too: they now choose the cross compilers in plain tests the reader evaluates (the same choice as their former `case`, checked for every build architecture and triplet).
- `2026-11-11 18:44 UTC` · `v3.4.0` **System packages on a board, from its own network or a board preload** ([CLI](docs/CLI_Usage.md#device-package), [Features](docs/Features.md#runtime-on-the-board-self-built-llamacpp), [design](docs/DESIGN.md#deployment-to-boards)): llmcf-install has a typed root action `install_package`: it installs packages of the board's distribution only when a signed list names them (a bundle's root action `install_package`, made from a block's new field `system_packages` and run before the accounts and units; without a bundle only the clock keeper `fake-hwclock`), through apt and dpkg, non-interactively, without the recommended packages, never removing one (another package manager is named and nothing runs). The plan comes first, then the person's yes in `llm-cli device package install` or the Boards window's *Board packages...*; every install is written to the audit log, the board's package record and llmcf-install's own log on the board; an AI reads the facts and a proposal in `list_devices` only. As a rule the board's own sources; in enterprise mode only when every source is in the own network (the internal mirror). Without a network, `llm-cli device package preload write` writes `preload.sh`/`preload.ps1` (`scripts/deb_preload.py` inside, standard library only) that fetch exactly those packages with their dependencies for the board's distribution, release and architecture, checked against the distribution's signed `Release` and package lists with the archive keys pinned by fingerprint (its own RSA OpenPGP check, so Windows needs no gpg); `preload take` checks the archive and copies it over SSH (or takes one brought by USB, `--on-board`), and llmcf-install checks every `Release.gpg` again with the board's `gpgv` against its own archive keyring, every list and every `.deb`, before apt installs exactly those files with no source. A board without a working clock and without a time keeper gets `fake-hwclock` proposed (`device clock`, *Board clock...*). The board's root readiness writes the sudo rule again with the new action. Tried for real in Debian 12 containers: `fake-hwclock` online, then air-gapped from a real preload (with `curl` and 15 dependencies across the release and its security suite from a signed bundle's list), and a changed list, a changed `.deb` and a changed `Release` refused.
- `2026-11-11 14:14 UTC` · `v3.4.0` **Allow a command in the window: Run..., the question, and its output in the Ditto console** ([Features](docs/Features.md#next-steps-and-the-menu-bar), [design](docs/DESIGN.md#gui-and-the-persons-path)): a next step the framework may run (a framework command that needs no terminal and does no more than its question says) gets **Run...** in the rows of next steps under a message or an error and under chat records that name their steps. It asks "Allow `llmcf ...`? What it does. Why now." with **No** as the default; No, Enter, Escape and closing run nothing. **Yes** runs exactly the catalogue's command in a worker thread; its redacted output streams into the question and into the Ditto console ("You allowed", filter "Commands you allowed"), **Cancel** stops it, and the end shows the exit status. A password or key is asked in a hidden field, emptied at once, handed over only through standard input and replaced by `[hidden]` in any output; a changed proposal is refused; every decision is recorded in the activity record. A deleting step goes to its own deletion list, and a step that needs a terminal opens its place. No AI can answer the question.
- `2026-11-11 13:51 UTC` · `v3.4.0` **The Ditto console beside the chat: what Ditto and AI apps type and do, live** ([CLI](docs/CLI_Usage.md#ditto-console), [Features](docs/Features.md#the-ditto-console), [design](docs/DESIGN.md#gui-and-the-persons-path)): a second area of the main window, beside the chat, shows in order what Ditto and external AI apps type (Ditto's answers, an app's replies, recorded reasons, tool notes) and do (every tool call with its arguments and how it ended: started, done, failed, a question asked, confirmed or not, refused with its reason; the activity rows of what an AI changed, started and ended), each line with its time and its source. It reads the chat feed and the audit log that exist already, never writes to them, scrubs secrets, key-material arguments and the home folder, and never shows a tool's output. **View > Ditto Console** (Shift+F9) and the toolbar's **Console** button show or hide it (hidden at the first start); the line between chat and console resizes both by dragging, and their sizes and visibility are remembered in `gui_state.json`. **Show:** by source, **Search:**, **Pause Scrolling**, **Clear View** (the view only) and **Copy**; a burst of calls is shown in batches from a reader thread into a ring buffer of 2,000 lines. `llm-cli ditto console` prints the same lines (`--follow`, `--source`, `--search`, `--limit`, `--json`).
- `2026-11-11 10:00 UTC` · `v3.4.0` **Starting without a terminal: an application-menu entry on Linux, a Windows shortcut without a console window, and a crash dialog** ([CLI](docs/CLI_Usage.md#launcher), [Features](docs/Features.md#next-steps-and-the-menu-bar), [design](docs/DESIGN.md#gui-and-the-persons-path)): on Linux the installer writes each person's own desktop entry (`~/.local/share/applications/llm-cross-compiler-framework.desktop`, `Terminal=false`, the installation's Python and `orchestrator/main.py` by absolute paths, no shell, no `PATH`, no activated environment; `TryExec` hides it once the installation is gone), in every kind of run and for a second person too, never with `--headless`; a GUI start rewrites an entry that no longer fits this installation but never creates one the person removed, and a file of that name the framework did not write is never touched. On Windows the shortcut goes into the Start menu of all accounts and, after a question that Enter answers with yes (`--no-desktop-shortcut`, `LCF_DESKTOP_SHORTCUT=0`), on the public desktop; both start `pythonw.exe` instead of a batch file with a console (`start_framework.bat` stays for troubleshooting), and the uninstaller removes the Start-menu shortcuts too. Without a console the GUI replaces missing standard streams with the null device and starts console programs without a console window. An error nobody caught shows one crash dialog at a time (a short plain message, Open Log Folder, Copy details with the traceback, version, Python and system scrubbed of secrets and the home folder, Close) and is logged to `gui.log` in the log folder; a crash before Qt exists goes into a `crash-<time>.txt` there and, on Windows without a console, a native message box. `llm-cli launcher status|install|remove` and File > Settings..., Update, "Start entry" show, repair and remove the entry without reinstalling.
- `2026-11-11 09:07 UTC` · `v3.4.0` **The Models tab lists every downloaded model and every build, and the Benchmark window measures them** ([CLI](docs/CLI_Usage.md#models), [Features](docs/Features.md#the-models-tab-every-model-and-build-in-one-list), [design](docs/DESIGN.md#gui-and-the-persons-path)): the Models tab, a placeholder until now, is one table of the downloads, Ditto's models, the Builder's copies, the inputs of earlier builds, the kept F16 intermediates and the finished builds, with format, quantization type (read from a GGUF file's header), size, place, date, target and board, the boards a build was tested on, its tokenizer check and the newest benchmark here; a filter by kind, a search field and Refresh; Open Folder, Build Info..., Deploy..., Benchmark... and Delete..., which deletes through each thing's own deletion with the exact list and "No" as the default (a build through the artifact store, which only an AI's request reached before, a download of the models folder, an F16 intermediate). Build > Benchmark... replaces the unfinished benchmark window: llama-bench on this computer (Ditto's models natively, every other model only in the Docker sandbox) or on a paired board, the threads, Cancel, the results as a table and the kept runs below. `llm-cli models list|delete|bench|bench-results` do the same at the command line; an AI keeps reading the same rows through `list_artifacts` and `list_local_files`.
- `2026-11-11 04:56 UTC` · `v3.4.0` **One settings window: File > Settings... holds every setting** ([CLI](docs/CLI_Usage.md#config-set), [Features](docs/Features.md#next-steps-and-the-menu-bar), [design](docs/DESIGN.md#gui-and-the-persons-path)): the window's pages are now in a list on the left: General (the language, English or Deutsch, beside the German form of address, applied at once), Ditto (the AI settings, the tool permissions, the folders the AI may use), Language model (the local runtime, the sign-in with the keys, the secrets, the key storage), Update (check for updates, only the tested dependency set, Update Framework...), then the pages it had. The existing windows are moved there as pages, not copied, and the old entries open their page: Ditto > AI Settings..., Tool Permissions..., Folders the AI May Use..., Security > Secrets..., Sign-in Overview..., Key Storage..., Set OpenAI API Key... (the sign-in with OpenAI selected) and Tools > Maintenance > Update Framework.... A new language switches the menus, the tab titles, the chat panel, Qt's buttons, the settings window and every window opened afterwards at once; the contents of the Builder, Deployment and Auto-Tuning tabs follow at the next start, as the page says. `llmcf config set` now also takes `language`, `form_of_address` and Ditto's AI settings (`ai_provider`, `ai_model`, `ai_base_url`, `ai_anthropic_workspace_id`, `ai_effort`, `ai_security_level`, `ai_fallback_chain`, `offline_mode`, `enable_rag_knowledge`), checked by the same rules as the window; keys stay with `llm-cli ditto login`.
- `2026-11-11 03:45 UTC` · `v3.4.0` **Large models: disk and memory checked first, one F16 per model, GGUF as input, per-tensor recipes measured, the importance matrix from a file or Hugging Face, the tokenizer checked after every build** ([CLI](docs/CLI_Usage.md#build-start), [Features](docs/Features.md#large-models-disk-and-memory-first-one-f16-gguf-input-per-tensor-recipes-the-tokenizer-checked), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): before a build `llm-cli build start`, `build preflight` and the Builder show this computer's disk and the conversion's memory against what the build needs, and a part that does not fit is your decision (`--accept-resource-risk`, or your yes); a quantized GGUF build converts to F16 once for its importance-matrix and build jobs and keeps that F16 per model, commit and llama.cpp pin for the next build (setting `keep_f16_intermediates`; `llm-cli build f16 list|delete`, Build > F16 Intermediates...); a GGUF file is passed through at its own type or quantized again with `--allow-requantize` and a warning (measured: Q4_K_M from a Q8_0 file 0.0904 KL divergence against 0.0855 from the F16); `--tensor-type PATTERN=TYPE` sets llama-quantize's per-tensor types, counted by the memory estimate and carried by a recipe (format 3), and Auto-Tuning measures such a recipe (`--candidate`, measured: Q4_K_M with `ffn_down=q6_k` 0.0665 against 0.0855); `--imatrix-file PATH|hf:owner/name/path` uses a given importance matrix, compared with the model's tensors; every GGUF build ends with a tokenizer and chat-template check against its source, shown and kept in `build_info.json`. The AI's `start_build` and `start_tuning` take the same options, `get_status` counts the kept F16 files, and only the person deletes them.
- `2026-11-10 21:23 UTC` · `v3.4.0` **2-bit models only after a passed measurement** ([CLI](docs/CLI_Usage.md#ditto-models-list), [Features](docs/Features.md#which-model), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): the 2-bit tiers (`small-q2`, `default-q2`, `large-iq2`) are offered to Ditto only after `ditto eval --measure` passed with them on this computer. With 3 GiB of RAM or less the recommendation now names the 2B model at 2-bit only as a candidate to evaluate, with the command (or "Evaluate first..." in Ditto > Local Models...) and the alternatives; a plain `ditto runtime start` does not load it, a start by name gets a notice, and a failed measurement is said plainly with its numbers. The 4B and 9B at 2-bit stay never recommended and are downloaded only by name. The CLI, both windows, `get_status` (`recommended_tier_state` and the numbers) and the MCP prompt about this computer show the same advice; an AI cannot start a 2-bit tier before it passed, and no tool can mark one as passed.
- `2026-11-10 21:23 UTC` · `v3.4.0` **Ditto's local model is measured on your computer: at least 8 tokens per second and close to its original** ([CLI](docs/CLI_Usage.md#measurement-on-this-computer), [Features](docs/Features.md#start-thresholds-on-this-computer), [design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)): `llm-cli ditto eval --measure --tier TIER` (and `--measure-only`, `--chunks`, `--ctx`, `--again`, `--download-reference`) and the group "Measure on this computer" in Ditto > Evaluation... measure each tier with this computer's self-built llama.cpp: the generated tokens per second (llama-bench) and the KL divergence from the tier's reference on the fixed evaluation text (llama-perplexity with Auto-Tuning's one invocation, now in `Core/tuning.perplexity_args`). The reference is the tier's 16-bit original, or its Q8_0 when the original does not fit into three quarters of the RAM; both are pinned per tier in the catalogue with size and sha256 and downloaded only after your yes. Passed: at least 8 tokens/s and a KLD of at most 0.05; usable up to 0.10; failed otherwise, said with the numbers. The result is kept per tier with a fingerprint of this computer, the model file and the llama.cpp build, so it is not measured again until one of them changes; the temporary logits file is deleted afterwards, also on Cancel. Measured here: the 2B model at 4 bits 13.9 tokens/s and KLD 0.030 (passed), at 2 bits 14.1 tokens/s and KLD 0.338 (failed).
- `2026-11-10 20:02 UTC` · `v3.4.0` **Auto-Tuning: the best quantization of a model for a board, measured** ([CLI](docs/CLI_Usage.md#build-tune), [Features](docs/Features.md#auto-tuning-the-best-quantization-for-a-board-measured), [design](docs/DESIGN.md#targets-hardware-and-templates)): the Auto-Tuning tab (no longer "coming soon"), `llm-cli build tune start|list|show|build` and the optional AI tools `start_tuning` and `get_tuning_report` measure which GGUF type, and whether with the importance matrix, gives the best quality that still fits the board. A tuning run is one build: the model is converted to F16, every candidate (the board profile's types that fit its memory estimate, plus every type you name; nothing is refused) is quantized with the build image's pinned llama.cpp as a build makes it and compared with the original by the KL divergence and the top-1 agreement on a new fixed public-domain evaluation text in English and German (`data/evaluation`, never the calibration text), in the build sandbox; the reference's logits are recorded once, a Q8_0 reference is used when the F16 does not fit this computer's memory, and the disk the run needs is checked and reserved. The report recommends the lowest KL divergence among the types that fit (at most 0.10; a speed a board test measured must be at least 8 tokens per second) and shows the measured board speed when there is one; **Build the Recommended** or `llm-cli build tune build` starts the normal build of that type, which names the run in its `build_info.json`. An AI's tuning run is asked every time; no standing approval covers one.
- `2026-11-10 18:45 UTC` · `v3.4.0` **The memory a model needs on the board, estimated before the build starts** ([CLI](docs/CLI_Usage.md#build-start), [Features](docs/Features.md#targets-and-capabilities), [design](docs/DESIGN.md#targets-hardware-and-templates)): the Builder (a line under the quantization, updated when the model, the board or the type changes), `llm-cli build start` (printed before the build), `llm-cli build preflight --model MODEL [--quantization TYPE]` (also as `memory_estimate` in `--json`) and the AI's start question (a fact, and the board's fit) now show how much memory the model needs on the board at the chosen type against the board's memory (its probe, else the most memory the board comes with), before anything is downloaded. The weights are estimated tensor by tensor from the model's `config.json` with llama.cpp's own rules for each type (embeddings and output at 6 or 8 bits, the more-bits layers of the _M mixes, the fallback of a row the block does not divide): against published GGUF files of five models from 135M to 8B parameters they are within 1 %; without the model's shape the estimate is the rougher one from the parameter count and says so. About a tenth for the server's buffers and the KV cache of a 2048-token context (q8_0 on a board with little room) come on top. The verdict uses the thresholds of the warning after the build, so the two agree: above the memory it runs only with swap, if at all; above three quarters it is tight. It is a warning, never a refusal: you decide. The build records the estimate in `build_info.json` next to the real file size, and the warning after the build counts the same KV cache. In the AI's start question a board that does not fit is now said as "only with swap, if at all" instead of "will not run". One table of bits per weight serves the estimate and the disk rule.
- `2026-11-10 16:45 UTC` · `v3.4.0` **A board without a clock gets the time from your PC** ([CLI](docs/CLI_Usage.md#device-clock), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): at every contact with a board (a deploy, a bundle install, a check, a probe) llmcf reads the board's time over the login it already has, with its clock of its own (RTC) and what keeps its time across a restart. Off by more than a minute, it sets it from this computer's time, only with your standing yes for that board (asked once after you pair it in the CLI or the GUI; `llm-cli device settings DEVICE --clock-from-pc yes|no` or the board's settings in the Boards window change it; no AI gives it), as root only through llmcf-install's new typed action `clock` with a checked UTC time stamp and its sudo rule (`sudo -n`), written to the audit log; without the yes a warning names the offset. llmcf-install also writes the time into a working RTC and saves it for the next start (fake-hwclock or systemd-timesyncd's clock file), and after a bundle's root apply on a board without a working clock it sets up keeping the time across a restart. `llm-cli device clock DEVICE [--set]` and the Boards window's *Board clock...* show the state and set it once by hand. The board's root readiness takes the clock action; a sudo rule written before it is replaced there.
- `2026-11-10 16:44 UTC` · `v3.4.0` **An offline build writes its own preload for exactly what it lacks, and takes only the named files from vendor images** ([CLI](docs/CLI_Usage.md#build-preload), [Module Developer Guide](docs/Module_Developer_Guide.md#38-the-general-template-formats-as-variables), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): in offline mode, when the build container image of a target is not on this computer and its offline plan names sources that are not local, `llm-cli build start` and the Builder's Start Build write `preload.sh` and `preload.ps1` for exactly those into `llmcf-preload-scripts/build-TARGET/` of the person's state folder, say what they fetch and wait for the archive's path (a prompt at the terminal, a dialog in the GUI, `--preload FILE`; without a terminal the run stops with the steps, exit code 2). The scripts run on any computer with Python 3 and pip (git for llama.cpp) and write one archive in the installer's preload format, of kind `build`: the missing base images, read through the registry's HTTP API without a container engine (every blob checked against its digest) and written as `docker save` archives; llama.cpp at the pinned commit as a git bundle; the build image's Python packages as the target declares them in `target.yml` `build_preload` (Rockchip and ARM64 do, the module generator writes it for a generated module), fetched as wheels for the image's Python and platform; the Dockerfile's pinned downloads; and the files taken from source images. What it cannot carry (apt packages, other package managers, a base image pinned by digest) is named with its own way. `llm-cli build preload take FILE` (also Build > Build Container Images... and `start_build`'s new field `preload` for an AI, as a local file reference) checks the archive first (the installer's checks, then the kind, target, platform, a recipe written on this computer, each image archive naming exactly its base image, llama.cpp by its commit, every pinned sha256), loads the images, puts llama.cpp into the source store and keeps the wheels and files for every later offline build, which stages them into the build context (`PIP_FIND_LINKS` and `PIP_NO_INDEX`, new in the target Dockerfiles; not inputs of the image). The new template variable `source_images` names a vendor's or a community's image pinned by digest and the files to take (path, sha256, destination, whether it may be passed on): the image is never run, its layers are read from the top down with whiteouts honoured until every named file is found, each copy is checked against its sha256 and the rest discarded, and the template's Dockerfile copies them into llmcf's own image; a file that may not be passed on stays with the person (their cache and their own preload, marked `personal=yes`). `install.sh` refuses a build's preload and the build an installer's. Not verified here: a real offline build from a real preload (tested with an in-memory registry and synthetic layers).
- `2026-11-10 15:30 UTC` · `v3.4.0` **The installer names a wrong clock instead of a proxy, and sets it with your yes** ([installation](README.md#when-https-fails-a-wrong-clock), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): when `install.sh`'s check of the package index or its download of Docker's signing key fails on the certificate or the TLS handshake (curl's exit codes 35, 60 and the like, wget's 5), the clock is compared with the server's `Date` header, fetched once more without the certificate check and read for its date only. A clock off by more than five minutes is named with both times and the fix (`timedatectl set-ntp true`; on a computer that also starts Windows, `timedatectl set-local-rtc 1` or Windows set to UTC), and at a terminal the installer offers to set it (`timedatectl set-ntp true`, then one more check), only after your yes; only a right clock leads to the proxy hint. `install.bat` gets the HTTPS check of the package index it did not have, before anything is installed, with the same diagnosis and Windows' time service (`w32tm /resync`) as the offer. Offline nothing is checked.
- `2026-11-10 15:30 UTC` · `v3.4.0` **A computer without any network installs llmcf from a preload** ([installation](README.md#a-computer-without-any-network-the-preload), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): `preload.sh` and `preload.ps1`, on a computer with a network, write `llmcf-preload-VERSION-TARGET-pyX.Y.tar.gz` with the lock's packages for a chosen target (`--target`, `--python`, `--glibc`; the lock's markers evaluated for the target; a wheel where there is one, else the hash-pinned source archive with setuptools and wheel to build it offline), uv, the list of system packages the installer would install there, and `SHA256SUMS`, and print the archive's sha256 (`scripts/preload_lock.py`, standard library and pip only). `install.sh --offline` without a preload writes `preload.sh` and `preload.ps1` for exactly this computer into `llmcf-preload-scripts/` (they run without the checkout), says what they fetch and waits for the archive's path; `--preload FILE` and `--preload-sha256 HEX` give it up front (`install.bat --preload=FILE`, `LCF_PRELOAD`). The archive is refused for a link, a path outside its folder, a file that does not match `SHA256SUMS`, or a platform, glibc, Python or lock that does not fit, before anything changes; the packages are installed with `pip --no-index` against the lock's hashes. Offline the installers never try the network and call no package manager or winget: a missing Python or rsync stops with the packages named, a missing container engine or 7-Zip is named and the installation goes on, and Ditto's runtime is left for later. The build's own preload is not part of this.
- `2026-11-10 15:30 UTC` · `v3.4.0` **A second person on the computer gets only their own part of the installation** ([installation](README.md#several-people-on-one-computer), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): the installers record who installed (`.lcf-installed-by`) and what (`.lcf-installed-state`: the version and a sha256 over the shipped files). When another account runs `install.sh` and both are its checkout's, nothing is copied and no `.venv` is built: the account joins the group `llmcf` (created when missing), gets its own `~/.llm-framework` (only for itself), and the container engine, framework mode and Ditto are set up for it; another version is an update of the shared part that leaves everyone's folders. Once the checkout's framework declares that it writes nothing into the install folder (`INSTALL_READ_ONLY = True` in `orchestrator/__init__.py`), `install.sh` hands the shared part to `root:llmcf` (readable and runnable for the group, writable by none, nothing for others; an earlier version's personal files keep their owner); until then the folder goes to the installing account as before. On Windows a second account gets no new copy either, and the shortcut moves to the public desktop.
- `2026-11-10 14:28 UTC` · `v3.4.0` **One general target template: a module's output formats are variables, and the template's stages call the declared converter** ([Module Developer Guide](docs/Module_Developer_Guide.md#38-the-general-template-formats-as-variables), [CLI](docs/CLI_Usage.md#module-create), [design](docs/DESIGN.md#targets-hardware-and-templates)): a module declares each format it builds (its vendor converter with its arguments as words and the placeholders `{input}`, `{output}`, `{quant}` and the like, the input formats, the output extension, the quantization types, the runtime libraries with their versions, their path in the build image and whether they may be passed on, the paths on the board, the format's `sdk:` needs and the vendor files that may not be passed on); no stage code is typed by hand. The values are kept in `target.yml` under `template_variables:` and written into the config stage as data; the convert stage checks the input against the declared inputs and runs the converter with its arguments as one array, and the target stage packages the model with the libraries the vendor allows passing on and `RUNTIME.txt`, `MANIFEST.json` and `SHA256SUMS` naming every library, the others with where you fetch them under your own licence acceptance. GGUF with llama.cpp is the template's built-in format and builds as before; the Rockchip helpers are copied only when a format names them. Every value is checked like the other fields (the shell deny patterns, https addresses, plain words), and the folder check refuses a config block that is not what `target.yml` declares. Give the formats with `llm-cli module create --formats FILE`, the field `formats` of `create_target_module` (shown in its question) or the field **Output formats** on the wizard's flags page; the edit step shows a module's variables first (`llm-cli module edit --variables FILE`, above the files in the GUI), and a repair may be changed variable values (`llm-cli module repair --variables FILE`, `module_variables` of `propose_healing_fix`), which become a diff of the files that only your Save writes.
- `2026-11-10 13:12 UTC` · `v3.4.0` **A generated module is tested by its build, and repaired by hand or from its error log after a failed one** ([Module Developer Guide](docs/Module_Developer_Guide.md#37-tested-by-a-build-repaired-after-a-failed-one), [CLI](docs/CLI_Usage.md#module-repair), [design](docs/DESIGN.md#targets-hardware-and-templates)): every target that is not shipped (made by the module wizard, `llm-cli module create`, an AI, or an installed pack) has a build test. A build whose target stage passed marks it tested (the build's id, the date, the framework version); a build that failed in the module's own part (its build image, its stage modules) marks it for rework with the failed build's error and the last 400 lines of its log (secrets redacted), unless the pattern library traces the failure to the computer (a full disk, the container engine's permission, the network, memory). The state lives in `.lcf-module-test.json` beside `target.yml`, a reserved name that never enters a pack or the target's digest, so a recorded result does not rebuild the build image, break a recipe or mark a pack changed; `metadata.untested` stays until a run on the board. When the module's files change after a build, it is untested again. `llm-cli targets list` (column **Build test**, `build_test` in json), Build > Targets..., the Builder's tooltip and build log, and the AI tools `list_targets` and `get_target_capabilities` show the state. The repair: `llm-cli module repair TARGET` or **Edit Files...** shows the failed build's error and log next to the files; `--propose` or **Propose a Repair from the Log** asks the pattern library, then Ditto (the log cleaned, scrubbed and wrapped as untrusted text, the module's files as untrusted text) for a unified diff, refused when it does not fit the files or names a dangerous command; an AI app proposes one with `propose_healing_fix` and its new field `module_diff` after reading the files and the log with `get_target_capabilities` and `module_files`. The proposal waits in the record and is applied in the edit step, marked, with **Undo the Proposal**; only the person's Save writes it, after the checks, and the repair goes into the module's history; the failed build is then offered again with its settings (the Builder's question, `--retry`). After a failed build the Builder offers to open the module's files with the error. The edit step's Undo of an AI's proposal now takes the proposal back (it kept the proposed text).
- `2026-11-10 12:06 UTC` · `v3.4.0` **Edit all files of a hardware module, with a diff and the checks, before it is saved** ([Module Developer Guide](docs/Module_Developer_Guide.md#36-edit-all-files-before-the-module-is-saved), [CLI](docs/CLI_Usage.md#module-edit), [design](docs/DESIGN.md#targets-hardware-and-templates)): the module wizard has a last page, "Edit all files": the module is made in a private scratch folder, its four stage modules, the slot modules of `target.yml`, `target.yml` and the Dockerfile are listed (never the framework's stage runner nor a target's own `build.sh` or `stage_user.sh`), each editable as plain text with its diff against the generated version, and Finish runs `validate_target_folder` again (shell deny patterns, placeholders, pinned images, slots, `bash -n`) and moves the module into the targets folder only when every check passes, refusing with the reasons otherwise; an edit cannot drop the `untested` and `provenance` marks. `llm-cli module create --edit` does the same with `$EDITOR`, and `llm-cli module edit <target>` (`--file`, `--apply DIFF`) and Build > Targets... > Edit Files... open the same step for a module of the targets folder, the place of a repair by hand. An AI proposes a change as a unified diff in the step's field "proposal" of the GUI tools (applied in the step, marked, with Undo, never over a file the person edited) or as a diff the person applies; only the person's Finish, Save or yes writes anything.
- `2026-11-10 11:44 UTC` · `v3.4.0` **Research and a measurement: rotating the weights before quantization (QuaRot, SpinQuant) makes GGUF models worse, so llmcf does not build it for GGUF** ([research](docs/recherche/Rotation.md), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): which rotations fold into the weights without a runtime change (R1 and R2) and which need one, what llama.cpp and RKLLM support (llama.cpp already rotates a quantized KV cache itself at the pin), the papers' numbers and why they do not carry over to block-wise k-quants, SpinQuant's non-commercial licence, and a measurement with the build image's llama.cpp: Llama 3.2 1B and SmolLM2-360M rotated (equal to the original in float), quantized with an importance matrix computed on the rotated model from the shipped calibration text, came out 1.4 to 3.8 times further from the F16 model (KL divergence on WikiText-2) at Q4_K_M, IQ4_XS and Q4_0, and up to 27 % larger. The roadmap item is narrowed to RKLLM, where it starts with a measurement.
- `2026-11-10 10:03 UTC` · `v3.4.0` **Chips served by another chip's profile are named in the board lists, and the Zero 2 W's profile says which model sizes suit which tasks** ([README](README.md#generic-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Features](docs/Features.md#targets-and-capabilities), [CLI](docs/CLI_Usage.md#targets-boards), [design](docs/DESIGN.md#targets-hardware-and-templates)): a target can declare chips without a board of their own (`capabilities.variants` in `target.yml`: the board each uses, the reason and its source, checked by the schema). The Rockchip target names the RK3582 (Radxa names the rk3588 platform for RKNN and RKLLM on it), the RK3588S (the RK3588's cores and NPU in a smaller package) and the RK3588J (the industrial-grade RK3588), each pointing to `rk3588`. The Builder lists them after their board with the reason as the entry's tooltip, `llm-cli targets boards` prints them with a note line, and `list_targets` and `get_target_capabilities` carry them as `variants`. Choosing a chip chooses its board: `--board rk3582`, the Builder's entry, an AI's request and a probe whose SoC is the chip build `rk3588`, and the CLI's note line, the Builder's log and the AI's start question say so. A board profile can carry `model_sizes`, guidance that never refuses anything: on the Raspberry Pi Zero 2 W models of about 135M to 360M parameters run smoothly and suit narrow tasks (switching a light or the watering through an MQTT trigger, recognising a command, a fixed tool call), not chat or writing code, and from about 1B the memory warning applies and you decide. It shows as the board's tooltip in the Builder, a line of `targets boards` and a fact of the start question; a 135M-class model builds for the Zero 2 W without a memory warning.
- `2026-11-10 08:43 UTC` · `v3.4.0` **A board's memory is a warning you decide, never a cap; Radxa's ROCK 5 boards find their board** ([README](README.md#generic-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [CLI](docs/CLI_Usage.md#bundle-plan), [design](docs/DESIGN.md#targets-hardware-and-templates)): a board's profile only recommends. After a build, a model larger than the board's memory (its probe's, else the most the board comes with) gets a warning with the numbers (it will swap and run much slower), never a stop; the board's start script names `-c` as your way to run a model its measurement says does not fit; and the board bundle, which refused a bundle the memory could not hold, takes it after your own `--accept-memory-risk` (`llm-cli bundle plan|build`) or the new checkbox in the Board bundle window, as a warning with the numbers. An AI's plan never accepts it. Radxa's ROCK 5B, 5B+, 5T, 5 ITX, 5A, 5C, CM5 and the RK3582 boards ROCK 5C Lite, E52C and E54C are named under `rk3588` (an RK3582 is the board `rk3588`, as Radxa says for RKNN and RKLLM), the ROCK 4D under `rk3576`, and their probes map to them.
- `2026-11-10 07:53 UTC` · `v3.4.0` **Board profiles for the Raspberry Pi Zero 2 W and the boards of Orange Pi and Banana Pi** ([README](README.md#generic-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Features](docs/Features.md#targets-and-capabilities), [design](docs/DESIGN.md#targets-hardware-and-templates)): the generic ARM64 target gets four boards, each named after the SoC its probe reports: `bcm2837` (Raspberry Pi Zero 2 W; the Raspberry Pi 3 reports the same SoC), `sun50i-h618` and `sun50i-h616` (Allwinner H618 and H616: Orange Pi Zero 3, Zero 2W, Zero 2, Banana Pi BPI-M4 Berry, BPI-M4 Zero) and `sm1` (Amlogic S905X3: Banana Pi BPI-M5, BPI-M2 Pro), each with its build flags (`-march=armv8-a` on the Cortex-A53, `-march=armv8.2-a+dotprod+fp16` on the Cortex-A55), its order of quantizations and its memory profile. The Zero 2 W's 512 MB get the smallest types first (`IQ4_XS` as the default, then `IQ3_M`, `IQ2_M`, `Q4_0`) and the level `size`; the board measurement decides the context there and refuses a model that does not fit. Orange Pi's and Banana Pi's Rockchip boards are named in the Rockchip boards of their SoC, and a probe now finds its board when the kernel names an RK3588S (`rk3588s` is the board `rk3588`) or only the board's name is known: in the Builder, `llm-cli scan --import`, the stored probe a build takes and the AI tools. Left out until their facts can be checked: the Orange Pi 4A, RK3399, Allwinner H6/A64/H5 and Amlogic G12B boards. The Raspberry Pi Zero 3 W stays on the roadmap until it is released.
- `2026-11-10 07:02 UTC` · `v3.4.0` **A generic ARM64 CPU target with tuned board defaults for the Raspberry Pi 4 and 5** ([README](README.md#generic-arm64-cpu-raspberry-pi-orange-pi-banana-pi), [Features](docs/Features.md#targets-and-capabilities), [design](docs/DESIGN.md#targets-hardware-and-templates)): the target `ARM64` builds GGUF models and cross-builds `llama-cli` and `llama-server` for 64-bit ARM boards that need no vendor SDK. Its boards are the SoC the board's hardware probe reports: `bcm2711` (Raspberry Pi 4, Pi 400, Compute Module 4: Cortex-A72, `-march=armv8-a`) and `bcm2712` (Raspberry Pi 5, Pi 500, Compute Module 5: Cortex-A76 with dot product and FP16, `-march=armv8.2-a+dotprod+fp16`), each with its optimization profile: the build recipe's options (`GGML_NATIVE` OFF, never `-mfpu`), the quantizations offered first in the order that fits the board (Raspberry Pi 5: `Q4_K_M`, `Q4_0`, `IQ4_NL`, `Q5_K_M`, `Q6_K`, `Q8_0`, all repacked for llama.cpp's dot product kernels; Raspberry Pi 4: `Q4_K_M`, `Q4_0`, `IQ4_XS`, `Q5_K_M`), the memory profile and the optimization level. Every build also makes the board package, from the board's stored probe or, without one, from the CPU features every chip of the board has; a probed Raspberry Pi finds its target and board by itself, and the pre-flight check asks nothing of the board. The Builder, `llm-cli targets list`, `targets boards`, `build start -t ARM64` and the AI tools offer it.
- `2026-11-10 05:44 UTC` · `v3.4.0` **A recipe records the build's optimization level, and the level is one of its variables** ([CLI](docs/CLI_Usage.md#build-start), [design](docs/DESIGN.md#community-recipes-and-packs)): a recipe made from a finished build now keeps the level it was built with (`options.optimization`, taken from `build_info.json`) and is written as recipe format 2; a recipe without a level stays format 1, byte for byte as before, so older llmcf versions still read it. This version reads both, and a recipe in a later format is refused with a sentence naming the llmcf version it needs. A recipe build takes your level (`--optimization` with `build start --recipe`, the Builder's optimization field, the tool's `optimization`), else the recipe's, else the board profile's; a level other than the recipe's counts as a changed variable, so the result is not compared with the recipe's reference. The Builder starts with the recipe's level, and the CLI's summary and the AI's start question name the level and whether it is the recipe's. The whole rule is one module, `orchestrator/Core/recipe_optimization.py`.
- `2026-11-10 05:05 UTC` · `v3.4.0` **Recipes are target templates: their values are yours to change, and the build uses everything a recipe holds** ([CLI](docs/CLI_Usage.md#build-start), [design](docs/DESIGN.md#community-recipes-and-packs)): a community recipe's target holds the build code, and model, format, board, quantization, importance matrix and calibration file are variables with the recipe's tested values as the start (the context length stays the recipe's; deployment was never part of a recipe). Every recipe build goes one path, `BuildService.start_recipe`, with the build defaults' rule and the pre-flight check: the Builder keeps a recipe from the Community Hub while its target is selected and builds your changes through it (before, a changed model dropped the recipe and any other change built without its pins), `llm-cli build start --recipe ID` takes `--model`, `--format`, `--board`, `--quantization`, `--imatrix/--no-imatrix` and `--dataset/--no-dataset` as the variables, and the tool `start_recipe_build` of MCP clients and Ditto takes `model`, `revision`, `format`, `board`, `quantization`, `use_imatrix` and `own_dataset_path`, with the changed variables and the recipe's reference in its question. Nothing a recipe states is ignored: a calibration file with the sha256 the recipe pins is checked as the recipe's, any other file is your own choice (in the Builder it was refused); a target whose files differ from the recipe's is a warning on every path; and a build that changes nothing on the recipe's own target is compared with the recipe's reference result: `build_info.json` records `recipe` (id, digest, changed variables, target same or different, `reproduced`), and a differing artifact is a warning naming both framework versions and toolchain images. The recipe format is unchanged; every installed recipe keeps working.
- `2026-11-10 04:00 UTC` · `v3.4.0` **A build that cannot succeed stops before it starts: the pre-flight check** ([CLI](docs/CLI_Usage.md#build-preflight), [design](docs/DESIGN.md#build-pipeline-and-target-modules)): every build start (`llm-cli build start`, the Builder, a recipe build, a continued interrupted build, and `start_build` and `start_recipe_build` of MCP clients and Ditto) first compares the hardware probes with what the build needs. For a GPU build, this computer's NVIDIA driver with the CUDA version of the target's GPU image: a newer CUDA major version than the driver supports stops the build, a newer minor version, no NVIDIA GPU or a target without a GPU image is a warning. For an NPU format, the board's NPU driver and runtime with what the format's toolkit needs, from a new `sdk:` entry of the format in the target's capabilities (Rockchip RKNN: a driver below 0.9.2 stops, below 0.9.8 warns, a `librknnrt` older than RKNN-Toolkit2 2.3.2 warns; RKLLM: a `librkllmrt` older than RKLLM-Toolkit 1.3.1 warns). A value a probe does not have is listed as not checked, never guessed. Only you can build anyway, for that one build: `--ignore-preflight` or your yes at the terminal (No is the default), **Build anyway** in the Builder (Cancel is the default); an AI client sees a stop as a security warning of its start question, which only you answer, and no standing approval or delegation covers it. Overrides and warnings stay in the build's warnings. New: `llm-cli build preflight` (exit 0, 1 when the build would stop, `--json`), the Builder's **Pre-flight check** button, and the pre-flight result in `check_build_request`. The old unused `ConsistencyManager` class, which read keys the probe no longer writes and assumed CUDA 11.8, is replaced by the check.
- `2026-11-10 03:53 UTC` · `v3.4.0` **The importance matrix and the calibration text are build defaults, in the Builder, the CLI and the AI tools** ([design](docs/DESIGN.md#build-pipeline-and-target-modules), [CLI](docs/CLI_Usage.md#config-set)): a GGUF build of a type below 5 bits per weight (`Q2_K` to `Q4_K_M`, `Q4_0`, `Q4_1` and every `IQ` type, so also the boards' default types) now gets an importance matrix unless it says no; `Q5_*`, `Q6_K`, `Q8_0` and the float types do not, and a type that needs one always gets it. The setting `default_enable_imatrix` (now `true`) turns the default off; `default_calibration_dataset` (now empty: the shipped German, English and tool-use text; before `wiki.train.raw`, a file nobody had) names your own text file for the GGUF importance matrix and RKLLM, never for RKNN. One rule, `orchestrator/Core/build_defaults.py`, applied by the build service to every request that leaves them out: `llm-cli build start` (`--imatrix`, `--no-imatrix`, `--dataset` and the new `--no-dataset` win), the Builder tab (its box follows format and quantization until you tick it, the empty dataset field names the default), and `start_build` and `check_build_request` for MCP clients and Ditto (the check and the question show the resolved values, your file only as `datasets:<name>`; the start uses the importance matrix the question showed). A missing default file refuses the build and names the setting; a community recipe keeps its own pins. You change the defaults with `llmcf config set default_enable_imatrix|default_calibration_dataset|calibration_language` or in File > Settings..., General, "Build defaults".
- `2026-11-10 01:16 UTC` · `v3.4.0` **The board's vision engine runs RKNN detection models on the NPU through a model card, reached through the gateway** ([design](docs/DESIGN.md#build-plan-the-vision-engine-llmcf-detect), [block guide](orchestrator/runtime/bundle/blocks/vision-rknn-detect/README.md)): step 1 of the vision engine. `llmcf-detect`, a new program of the Rust workspace on the gateway's HTTP stack, loads Rockchip's `librknnrt.so` at its start by its absolute path (the board's own copy or the pinned 2.5.0 download, checked by its SHA256; never shipped), checks the model against its card's SHA256 before the runtime reads it, the board's SoC, the runtime's version against the toolkit that converted the model and the driver's (below 0.9.2 refused, below 0.9.8 a warning), and every output against the card, and answers on 127.0.0.1 only: `POST /api/detect` (a form with `image` and optional `options`), `POST /api/detect/image` and `GET /api/detect/events` through the gateway, as JSON (`llmcf-vision-result/1`) in the image's pixels. The model card `llmcf-model-card/1` (`<name>.card.json` next to the `.rknn`) is written by the Rockchip target module at conversion from the model's own configuration, checked by the same rules in Python and Rust with shared test vectors, recorded with the build and paired with the model in the bundle plan. The six detection kinds (YOLO with anchors, anchor-free, DFL, NMS-free, NMS in the model, SSD priors with landmarks) compare their thresholds in the quantised domain and read NCHW and NHWC alike; JPEG and PNG are decoded in Rust after a header check (more than 40 megapixels refused); a folder of still images next to the model can play as the engine's source, only the latest frame counted. The new framework block `vision-rknn-detect` (port 8093, 96 MB plus twice the model) takes the program from the framework, built for aarch64 with glibc 2.31 by zig through cargo-zigbuild, both pinned; CI builds it, checks its ELF and runs its tests on x86_64 and on an arm64 runner, against a simulated NPU that only test builds have. The cameras, the runtime's download and the first run on a real board come next.
- `2026-11-09 22:49 UTC` · `v3.4.0` **The secret scan also refuses personal data on the lines a commit adds** ([contributing](CONTRIBUTING.md#6-secret-scan-and-git-hooks), [design](docs/DESIGN.md#repository-layers-and-consolidation)): before a commit (`--staged`) and before a push (`--push`), `scripts/secret_scan.py` checks every line the commits add, and only those, for host addresses outside the documentation, private and other non-routable ranges, e-mail addresses outside the domains reserved for examples, home folders of an account that is no example name, and the paths of an AI session's sandbox, which are always reported. The rules are one standard-library module, `orchestrator/security/personal_data.py`, with a stricter level for the blueprint's scrub test, which now uses it too. Tokens and keys are checked as before, the local `.git/info/secret-patterns` keeps working, findings are shown redacted, and the tracked-files mode and `--history` do not check personal data. The tests generate their samples at run time and fail when a rule misses one.
- `2026-11-09 13:44 UTC` · `v3.4.0` **Research on Rockchip's NPU runtime, vision models and cameras for the planned vision engine** ([research](docs/recherche/RKNN_Vision.md), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): where `librknnrt.so` comes from (rknn-toolkit2 2.5.0 pinned to its commit, with the SHA256 of each file; the model zoo, rknn-llm, the old rknpu2 and Radxa's apt packages), its licence (no explicit right to pass the binary on, so the framework never ships it), the version rules between toolkit, runtime and kernel driver; the vision models of Rockchip's model zoo and Hailo's examples with their outputs and post-processing, and the post-processing kinds that cover all of them; which cameras work on Rockchip boards and how (ISP, 3A service and IQ file for CSI cameras, the board overlays, USB and RTSP) and how frames are captured (V4L2, MPP, RGA). The research documents now live in `docs/recherche/` (before: `docs/research/`).
- `2026-11-09 09:49 UTC` · `v3.4.0` **Update the framework from the CLI and the menu** ([CLI](docs/CLI_Usage.md#update)): `llm-cli update [--check] [--offline] [--yes]` and **Tools > Maintenance > Update Framework...** move the git checkout you installed from forward (fast-forward only) and run its installer again, which installs the newest compatible dependencies, checked, with a way back. The installers now write the checkout they ran from into `.install_source` in the installed copy (which has no `.git`), and the update starts from there. The menu entry asks with "No" as the default and runs the update in a terminal, where the installer asks its questions and sudo the password; on Windows the installer gets a console of its own and the framework closes, since the installer replaces the environment it runs from. An AI never starts an update.
- `2026-11-08 21:27 UTC` · `v3.4.0` **Every installer run installs the newest compatible dependencies, checked, with a way back** ([installation](README.md#installation), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): `install.sh` and `install.bat`, on every install and every update, resolve the newest versions inside the ranges of `pyproject.toml` with uv (only versions released at least 5 days ago), audit them with pip-audit, install them with their hashes and check the new environment (`scripts/fresh_deps.py selfcheck`: pip check, every dependency and the core modules import, `llm-cli --help`). When the index cannot be reached, pip-audit finds a known vulnerability or cannot run, or the install or the check fails, they install the tested set the repository ships (`uv.lock`) instead and say why; the earlier `.venv` waits aside until the new one passed and comes back unchanged when even the tested set fails. `--offline` (or `LCF_OFFLINE=1`) installs the tested set without resolving. uv and pip-audit come hash-pinned from the new export `requirements-resolve.txt` into a temporary tool environment.
- `2026-11-08 21:27 UTC` · `v3.4.0` **A weekly dependency update run** ([contributing](CONTRIBUTING.md#2-dependencies)): `.github/workflows/deps-update.yml` (Tuesdays and by hand) runs `uv lock --upgrade` with the 5-day cooldown, makes the exports again, and runs pip-audit and the whole test matrix; only when all are green does it push `deps/update` and open a pull request to `development`. Nothing is merged automatically.
- `2026-11-08 20:10 UTC` · `v3.4.0` **A bundle block proposed from a model, confirmed by you** ([Features](docs/Features.md#the-board-bundle), [block guide](docs/Module_Developer_Guide.md#128-propose-a-block-from-a-model), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `llm-cli bundle block propose --hf OWNER/NAME [--revision COMMIT]`, `--from-folder PATH` or `--task TASK`, and Propose from model... in the Board bundle window, read the model's Hugging Face pipeline task, library, files and licence (one lookup, offline mode and the token rules as for every Hugging Face call; a local model folder without the network, from its `config.json` and model card) and propose a block: its kind, its files by role and how the gateway reaches it (`reach`): chats, vision chats with images, embeddings, transcription and speech through the OpenAI adapters; object detection, image classification, segmentation, keypoints and video as a form with a JSON answer and a camera event stream; any other task as a generic JSON route that needs you. The limits come from conservative defaults, every field shows its reason (the task, the library, a default, the model files, or "needs the person"), and for a detection-type model the draft notes what the engine needs to know (input size, classes, pre- and post-processing) and where it should come from. You review it, may change it, and save it as your own unsigned block (`--write` after your yes at a terminal, or Save in the review dialog); nothing is written before. AI clients get the optional read-only tool `propose_bundle_block` (the facts, the draft and the reasons; no path, no token) and may add a note that you see marked as AI-generated; no AI writes or signs a block.
- `2026-11-08 18:36 UTC` · `v3.4.0` **The board's gateway is a universal adapter: a new engine needs a block, not a new gateway** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned), [block guide](docs/Module_Developer_Guide.md#127-how-the-gateway-reaches-a-block-reach)): a building block may say in a new `reach` section how the gateway reaches its engine: its routes (a path under `/v1/` or `/api/`, the method, the protocol, the engine's own path, a body cap, a timeout, whether the answer may stream, the magic types of a binary body or the fields of a form). The bundle generator makes the gateway's route table from the blocks you chose, puts it into the signed bundle as `routes.json` and passes it as one `--routes` argument; the plan shows it line by line. `llmcf-gateway` reads it strictly (every key known, 64 KiB at most, the same rules as the framework, shared test vectors) and serves each route through its protocol: the OpenAI adapters it had (chat, also with images to the vision engine, completions, models, speech to text) plus new strict checks for embeddings and speech output, and a generic checked passthrough: `http-json` (one JSON object), `http-multipart` (only the declared fields, a file recognized by its bytes and sent under a fixed name), `http-sse` (an event stream, ended when the engine is silent longer than the route's timeout) and `http-binary` (a body of a declared type such as jpeg or wav). Every route goes through the same fair queue, memory guard and engine scheduler, is counted on its own in `/metrics` and listed in `/health`; its content is never logged, and the runtime's key goes only to an engine whose block makes one. The framework's language model, whisper and vision blocks declare exactly the routes they had, a block without `reach` keeps the routes of its kind, and two blocks that want the same route refuse the plan. Measured (x86_64 release build, generated route table): 3.3 to 3.6 MB resident at rest, the same as before within the noise of the measurement.
- `2026-11-08 16:55 UTC` · `v3.4.0` **Speech and images through the board's gateway** ([Features](docs/Features.md#the-board-bundle), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `llmcf-gateway` now takes OpenAI's `POST /v1/audio/transcriptions` and sends it to the bundle's whisper.cpp server (its own form at `/inference`, the file under a fixed name), with its own audio cap (25 MB by default, apart from the 256 KB JSON cap), a bounded multipart parser, the audio's type read from its bytes (wav, mp3, flac, ogg Vorbis; webm, Opus and mp4 refused with the reason, since the board's whisper-server has no ffmpeg) and a 501 that names the block when the bundle has no whisper server. A chat request whose user message carries images as `image_url` parts goes unchanged to the bundle's vision llama-server: data URLs only (an image address is refused: the board never fetches from the internet for a client), png, jpeg or gif checked by their bytes, capped per image (2 MB), per request (4 MB) and in count (4), each image counted with 768 tokens against the vision model's context. Both go through the same fair queue, memory guard and engine scheduler as the language model's requests; `/health` lists the routes with their engines, `/metrics` counts requests, refusals and body bytes per route, never content.
- `2026-11-08 16:55 UTC` · `v3.4.0` **In turn the engines no longer start at boot** ([design](docs/DESIGN.md#deployment-to-boards)): with the engines in turn, their units are installed but not enabled (the root action `install_unit` with `on_demand`, checked the same way by the framework and by llmcf-install, shared test vectors); the gateway starts the language model at its own start and each other engine when a request needs it. A unit an earlier bundle enabled is disabled without being stopped; an uninstall stops a unit the gateway started before it removes it. Together keeps every unit starting at boot.
- `2026-11-08 15:33 UTC` · `v3.4.0` **The board's gateway loads the engines in turn when they do not fit together, as you choose** ([Features](docs/Features.md#the-board-bundle), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned), [CLI](docs/CLI_Usage.md#bundle-plan)): the bundle plan always shows, in its new check `engines` and in a line in your language, whether the language model, speech recognition and vision fit the board all together (the engines, the rest of the bundle and the reserve against the board's measured free memory) and whether they fit one after another (the largest engine with the rest and the reserve). Whether they run together or in turn is your choice: `llm-cli bundle plan|build --engines together|in-turn` or the new checkbox in **Boards > Board bundle...**; an AI's plan never chooses it. In turn, `llmcf-gateway` gets each engine with its unit and its memory from the plan (`--engine llm=llmcf-llm.service:MB`, `--engines in-turn`) and, before a request goes to an engine that is not running, lets the others finish their requests (never stopping one with a request in flight), stops them, starts that engine and waits for its health (at most 120 seconds; then 503 with Retry-After); the switches follow the fair queue's order, and an engine stays loaded at least 30 seconds. The plan refuses in turn when even the largest engine alone does not fit. `/health` lists the engines and their state, `/metrics` the switches and the time requests waited for them. The block's `idle_stop_minutes` now reaches the gateway. Only the language model's requests pass the gateway so far, so in turn a speech or vision engine stays stopped while the model runs, until the gateway's speech and image routes are there.
- `2026-11-08 15:33 UTC` · `v3.4.0` **The gateway may start and stop exactly its bundle's engines** ([design](docs/DESIGN.md#deployment-to-boards)): a new root action of the manifest, `allow_unit_control`, checked the same way by the framework and by llmcf-install (shared test vectors): the gateway's account may start, stop and restart exactly the llm, whisper and vision units of its own bundle, nothing else, no pattern. llmcf-install writes it as a polkit rule where the board's polkit reads rules (0.106 or later), else as a sudoers file with exactly one `systemctl start|stop|restart` line per unit, checked with `visudo -c`, plus `NoNewPrivileges=no` for the gateway's unit, which sudo needs; a board with neither is refused before anything changes. Running it again changes nothing; rollback and uninstall take it away. The bundle adds it when the gateway and at least one engine have autostart.
- `2026-11-07 19:36 UTC` · `v3.4.0` **The model's server goes before the gateway, and gets its memory from the measurement** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): with autostart, llmcf-install now writes `OOMScoreAdjust` into a unit's drop-in (-500 for the gateway, 500 for the llm, whisper and vision servers) and, on a measured board, `MemoryHigh` and `MemoryMax` of the llm unit from the server's measured need (need plus 5 % and plus 10 %) instead of the block's 2048 MB. The gateway's own limit stays 64 MB until the board's measurement records the gateway's peak memory; then it follows from that peak, the queue and the bodies in flight. A limit you set always wins. The manifest's `set_cgroup` takes the two new values, checked the same way by the framework and by llmcf-install; a drop-in without them is unchanged.
- `2026-11-07 19:36 UTC` · `v3.4.0` **A memory guard in the board's gateway** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): while the board's free memory (MemAvailable) is below a floor or its memory pressure (`/proc/pressure/memory`, "some avg10") is above a limit, new requests wait in the gateway's queue and go to the model once memory recovers, so the kernel's out-of-memory killer is not reached through the gateway; nothing is refused for it, only a wait that ends gets 503. One log line per change, with numbers only. The bundle sets the floor to half the board's measured reserve (64 MB without a measurement); `memory_floor_mb` and `memory_psi_max` (50) are variables of the block, 0 turns a check off.
- `2026-11-07 19:36 UTC` · `v3.4.0` **The board's gateway lets requests wait their turn instead of refusing them** ([Features](docs/Features.md#the-board-bundle), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): a request that finds the model busy (all places in flight taken) waits in a fair queue in `llmcf-gateway` instead of getting 429: the clients take turns (a client's own bearer key, else the board account the kernel names for its connection, else its address), at most `queue_wait_seconds` (120; then 503 with Retry-After) and at most `queue_max` waiting (32; then 429 with Retry-After). A client that hangs up while it waits frees its place at once; a streamed answer holds its place until its end; the body is still read within 30 seconds once the place is taken. `/metrics` shows the waiting requests, the wait times, timeouts and a full queue; `/health` shows the queue. Both settings are variables of the block `gateway-llmcf`. Measured (x86_64 release build): 3.1 MB resident at rest, 7.4 MB at the peak with 64 parallel clients all waiting.
- `2026-11-07 17:29 UTC` · `v3.4.0` **Disk images read in place, encrypted archives with your password, hard links inside a harness** ([Features](docs/Features.md#your-agent-harness-on-the-board), [design](docs/DESIGN.md#deployment-to-boards), [CLI](docs/CLI_Usage.md#bundle-harness)): a disk image is no longer extracted whole. An ext2/3/4 partition (a board's rootfs) is read in place by the framework's own read-only reader (`orchestrator/utils/ext4_read.py`: MBR and GPT, extents and the old block map, htree folders, symlinks, 64-bit; no root, no loop device, no third-party package): first only its folders to find the installer, then only the harness's folder, which the new `--image-path` (and the window's field) can name; a FAT or NTFS partition goes through 7-Zip one at a time, after the disk check with its exact size. The take-in says how much of the image it read. An encrypted archive (7z with or without encrypted names, zip) asks you for its password, at the command line without echo and in **Boards > Board harness...** in a password field, three tries at most; it reaches 7-Zip only on its standard input, never on its command line, is used for this one take-in and never kept, logged, audited or shown; without a terminal, and for an AI, it is refused. A hard link inside the harness (tar or 7-Zip) becomes a file of its own with its target's content, so the checksum and llmcf-install need nothing new; one that points out of the tree or to nothing is refused.
- `2026-11-07 16:15 UTC` · `v3.4.0` **A harness in every common format, recognised by its content; 7-Zip set up by the installers** ([Features](docs/Features.md#your-agent-harness-on-the-board), [design](docs/DESIGN.md#deployment-to-boards), [CLI](docs/CLI_Usage.md#bundle-harness)): `llm-cli bundle harness take-in --kind archive` and **Boards > Board harness...** read the format from the file's first bytes, never its name: zip, tar, tar.gz/.tgz, tar.bz2, tar.xz, tar.zst (where Python reads zstd) and a single .gz, .bz2 or .xz file through Python itself; 7z, rar, iso, cpio, SquashFS, zstd otherwise and disk images (.img or .bin with MBR or GPT partitions holding ext4, FAT or NTFS) through 7-Zip. Every 7-Zip archive is listed first and every entry checked (absolute paths, `..`, links out of the tree, hard links, devices, FIFOs, the file and size caps, a field named twice in the listing), then extracted into a quarantine folder under the one disk rule with an argument list only, stdin closed and a time limit; what was written is compared with the listing and the tree is checked again. A disk image takes the partition that holds the installer, or the one named with `--image-partition` when several do. A .bin that is no archive but a script or a program (a makeself installer) is a harness of one file whose installer is the file itself. The pin of an archive is always its file's sha256. Where 7-Zip is needed and missing, the refusal names the format and the repair. `install.sh` installs 7-Zip from the family's package manager (`7zip`; apt and dnf try `p7zip` next), `install.bat` with `winget install -e --id 7zip.7zip`, each only when none is there and never stopping the installation; `install.sh --dry-run` names the package.
- `2026-11-07 12:42 UTC` · `v3.4.0` **Your own agent harness on the board, run as root through llmcf-install** ([design](docs/DESIGN.md#deployment-to-boards)): `llm-cli bundle harness take-in` takes your harness in at a pin (a commit, an archive's sha256 or a folder's tree) and keeps its tree with one checksum; the block `harness-agent` puts the tree into a bundle with its checksum in the signed manifest and the root action `run_harness`, and llmcf-install unpacks it root-owned on the board and checks the checksum (the same algorithm in Python and Rust, with shared test vectors). `bundle harness dry-run` and `run` start the harness's own installer as root through llmcf-install after your yes (the dry run first, "No" the default), its output live as plain text, its questions answered by you one by one (never kept), detached from the SSH session: Ctrl+C or a dropped connection leaves it running and `attach` reads on from the last byte read; `stop` ends it. The report says done, done with findings or failed by the harness's exit codes, what changed (packages, accounts, ports, files) and what is flagged. The same by mouse in **Boards > Board harness...**; an AI only reads the scrubbed report with the optional MCP tool `harness_report`, and never starts, answers or stops a run.
- `2026-11-07 08:21 UTC` · `v3.4.0` **CodeQL code scanning** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `.github/workflows/codeql.yml` scans Python, Rust and the workflows on every push and pull request to `main` and `development`, weekly and by hand, with the `security-extended` queries and without compiling anything. Its actions are pinned by commit like every other workflow, the checkout keeps no credentials, the job has only `contents: read` and `security-events: write`, and a running analysis is never cancelled. The results are in the repository's Security tab.
- `2026-11-07 08:16 UTC` · `v3.4.0` **A dev container for GitHub Codespaces** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `.devcontainer/devcontainer.json` sets up Python 3.13 with uv and the locked dependencies (the GUI extra and the dev group), Rust and Docker, with Qt offscreen. Tests and builds run there without a local setup; boards, GPUs and NPUs stay on your computer.

### Changed
- `2026-12-29 16:10 UTC` · `v3.4.0` **You can use what a board bundle brings under your own account** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): every account on the board may read and run the root-owned copy of a bundle's component, and none may change it. Your account joins the group `llmcf-users`, which may read the engine's key. At the end `llmcf-install` signs in anew as you and says what you could not read; the run then counts as failed.
- `2026-12-29 15:18 UTC` · `v3.4.0` **The board's model server runs as an account of its own, and you can use everything a deploy brings** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): with the systemd unit the server, the checks and the measurements run as `llmcf-engine`, which has no login and no sudo rule, or as your own account when you choose it (`--server-account`, in the deploy's and the settings' window too; the last choice stays, and an AI's deploy takes it). The runtime then lies root-owned in `/usr/local/lib/llmcf/llama.cpp/`: the board's root helper checks the framework's signature itself before it installs it, every account can run it and none can change it. Your account joins the group `llmcf-users`, which reads the server's key, and with your yes (`--device-groups`) the groups of the GPU and the NPU. At the end a deploy signs in anew as your account and fails when you could not use the programs, the key or the model. The model belongs in `/var/lib/llmcf/models`; a deploy says so before the upload when `llmcf-engine` cannot read it. With the start script everything stays in your home, as before.
- `2026-12-29 00:01 UTC` · `v3.4.0` **The engines of a board bundle run as their own account `llmcf-engine`** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-163)): the units of the engines and of the gateway that start with the board used the account `llmcf` unless you named another one. They now use `llmcf-engine`, which `llmcf-install` makes without a login and without a sudo rule. So an engine is kept apart by name from `llmcf`, the store service's account on the host, and from the account the framework signs in to the board with. The variable `user` of a block still takes another account, and vision detection keeps `llmcf-vision`.
- `2026-12-28 14:55 UTC` · `v3.4.0` **Dependabot's updates taken onto `development`: Qdrant Edge 0.10, cryptography 51, uv 0.14 and others** ([contributing](CONTRIBUTING.md#2-dependencies), [design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): the lock comes from `uv lock --upgrade` past the 5-day cooldown, with the four exports and the dependency manifest made again, which Dependabot's own pull requests leave out; pip-audit finds nothing new. A knowledge base written with Qdrant Edge 0.9 was read with 0.10 and back, with every entry and the same hits. Among the others: anthropic 2.25.0, openai 3.76.1, mcp 2.4.1, qdrant-client 1.21.0, filelock 4.7.0, pypdf 7.4.2 and ShellCheck 0.12.
- `2026-12-23 00:49 UTC` · `v3.4.0` **A green dependency update lands on `development` by fast-forward, without a branch or pull request** ([decision](docs/DESIGN.md#decision-round-158), [contributing](CONTRIBUTING.md)): the weekly run's tests and pip-audit passed, but GitHub does not let the workflow open a pull request. Now every job checks out the same commit of `development`, and the last one commits the update on it and pushes without force, so it lands only as a fast-forward; then it starts CI, CodeQL and Security on `development`. A cooldown exception the run drops takes its comment along. This brings uv 0.13.17, anthropic 2.22.0, openai 3.72.0, huggingface-hub 2.8.0 and further updates.
- `2026-12-19 22:31 UTC` · `v3.4.0` **Dependabot's updates taken onto `development`, with the newest versions past the 5-day cooldown and ty 1.5.0** ([contributing](CONTRIBUTING.md#2-dependencies), [design](docs/DESIGN.md#tests-ci-and-the-windows-hazards), [decision](docs/DESIGN.md#decision-round-152)): Dependabot's two pull requests were red, because they raise versions but leave what follows from them. The lock now comes from `uv lock --upgrade` with the four exports and the dependency manifest made again; among others filelock 4.6.0 (the open Dependabot alerts for filelock are all fixed from 4.3.0), huggingface_hub 2.7.0, fastembed 0.10.0 (`fastembed>=0.10.0,<0.11`; the models the knowledge base uses are unchanged in it), anthropic 2.21.0, openai 3.69.0, pydantic 2.14.4, pypdf 7.4.0, PySide6 6.12.1 and the ACP SDK 1.1.0. CI and the dev container use uv 0.13.15, the resolve group's uv, and the Actions setup-uv 10.4.2 and CodeQL 4.39.7 (GHSA-r4rr-x8p7-qv2x). The type checker is ty 1.5.0, the newest release, taken inside its cooldown through a dated `exclude-newer-package` entry in `pyproject.toml` that ends on 2026-12-22. It found one gap: an agent's sign-in notice of ACP's unstable surface (`auth/status_update`) is now accepted and changes nothing, since the framework signs in to no agent. The ACP SDK 1.1.0 follows ACP's schema 1.35, whose client side keeps only `mcp/message` of MCP over ACP: the client's answers to `mcp/connect`, `mcp/disconnect` and the MCP notification, which nothing sends any more, are gone; `mcp/message` is refused as before.
- `2026-12-15 15:14 UTC` · `v3.4.0` **The uninstallers remove the account `llmcf` too, after a yes of its own; the persons' data stay** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-146)): the installers write the account into the installation's manifest when it is their own (on Linux by its comment, on Windows by its description; an account `llmcf` without it is never touched), and the uninstaller asks for it after the service, with No as the answer, never while the service is still there. On Linux it is removed with `userdel`; the group `llmcf` of the shared installation, which `userdel` takes along when no one else is in it, comes back with its number, and `/var/lib/llmcf` then belongs to root, so an account made later with the same number never owns the data. On Windows its user rights in the local security policy, its SID in the rights of the data, the service's log, the installation and its Python, its entry for the sign-in screen and its kept password go with it. A new installation makes the account again: on Windows it has a new SID, so the installer now gives the account its right on each person's folder on every run (those folders cut the rights inherited from the root, and an account made anew would no longer have reached them). The uninstallers name the account at the end only while it is there. Two tests of the previous entry failed on Windows because they changed `os.name`, which `pathlib` reads as well; they now choose the system the code asks about in one place.
- `2026-12-15 13:14 UTC` · `v3.4.0` **The uninstallers always remove the service `llmcf-store`, which the installers now write into the installation's manifest** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-146)): the service runs the installation's Python and a new installation sets it up again, so it goes with the installation, first and without a question of its own (on Linux its systemd unit, on Windows the NSSM service and its copy of NSSM; `sc.exe` when the manifest cannot be read). Only the framework's own service can be named in a manifest. The account `llmcf` and the persons' data stay, and the uninstallers say how to remove them by hand.
- `2026-12-15 08:26 UTC` · `v3.4.0` **filelock 4.4.2 and uv 0.13.13, the newest versions past the 5-day cooldown; CI checks the lock with the same uv that writes it** ([contributing](CONTRIBUTING.md#2-dependencies)): the maintainer wants the newest version wherever possible. `pyproject.toml` asks for `filelock>=4.4.2,<5` (it allowed 4.2.8, which has 30 known vulnerabilities fixed in 4.3.0) and `uv>=0.13.13,<0.14` in the resolve group; the lock, the four exports and `configs/project_dependencies.yml` take both. CI's `uv lock --check` and the dev container used uv 0.11.32, while the scheduled update run writes the lock with the uv of the resolve group (0.13.9 until now), and the two write the lock in different formats (revision 3 and 5): the lock in the repository came from the older uv, each update run's lock from the newer one, so the tested lock depended on who had written it last. CI and the dev container now use uv 0.13.13, the version of the resolve group, and a test keeps the three equal. The 5-day cooldown stays: filelock 4.5.x and 4.6.x and uv 0.13.14 and 0.13.15 are younger and come with the weekly update run once it has passed. pip-audit finds no known vulnerability; nothing else in the lock changes.
- `2026-12-08 17:07 UTC` · `v3.4.0` **The runtime layer's source tarballs have a second address and are on the newest releases** ([design](docs/DESIGN.md#build-pipeline-and-target-modules), [decision](docs/DESIGN.md#decision-round-141)): busybox and util-linux are fetched from Debian's original tarballs on deb.debian.org when their own server does not answer (since 2026-12-06 four of seven CI runs failed only because busybox.net timed out); a mirror is entered only after a byte comparison, and the one sha256 pin decides for every address, so a mirror can never bring other bytes. When no address gives the file, the error names each address and why. The way `build`, the CI's `scripts/runtime_toolbox.py` and the toolbox sources of a build's preload all try the addresses in order. busybox moves from 1.37.0 to 1.38.0 and util-linux from 2.40.4 to 2.42.4; libcap-ng 0.8.5 is the newest and has no second source with the same bytes. The three pins now stand in `python scripts/versions_report.py` as `source-pin`. A toolbox preload made before this change asks for its sources again, since the pins changed.
- `2026-12-03 22:40 UTC` · `v3.4.0` **The vision engine without tokio** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `llmcf-detect` serves HTTP with `tiny_http` 0.12 and the standard library's threads, as the maintainer's project chimera does: each request on a thread of its own, at most 16 at once (one more gets 503), the inference on the request's thread, the source on a thread of its own, the newest result shared through a mutex and a condition variable, and the event stream written by the engine itself as chunks flushed one by one (tiny_http's own chunked writer holds 8 KiB back, which would delay every event). tokio, hyper, hyper-util, http-body-util and bytes left the engine; the gateway keeps them, because tiny_http offers TLS only with rustls 0.20. Answers, status codes, limits and the event stream are as before; the end-to-end tests through the gateway pass unchanged. tiny_http sets no read timeouts of its own: the engine listens only on loopback, and the gateway, its only client, keeps its timeouts. The generated dependency list names tiny_http and its four crates.
- `2026-11-27 20:47 UTC` · `v3.4.0` **Removing a board's trust offers its stored files too, and new dead code fails the CI** ([CLI](docs/CLI_Usage.md#deploy-devices), [CONTRIBUTING](CONTRIBUTING.md#5-lint-and-security-checks)): after `llm-cli deploy devices remove` or **Remove trust...** the board's stored probe, deploy settings and measurement are listed and go after your yes, to the trash or for good ("No" keeps them). The CI's lint runs `scripts/dead_code.py` (vulture over `orchestrator` and `scripts`): an unused function, method or class fails it unless `configs/vulture_allowlist.py` lists it with its reason.
- `2026-11-27 14:08 UTC` · `v3.4.0` **The roadmap lists only what is still open** ([roadmap](docs/ROADMAP.md)): every part that is built left its row, as the roadmap's own rule says; each one is in this changelog under the version it landed in. Among others the one log (steps 1 to 5), the work-off of dead code and second systems, the enterprise mode's switch, the gateway's speech and image routes and its scheduler, the harness take-in, Ditto as the pilot (steps 1 to 4), the archive's phase 2 part 1, the placeholders for secrets and the filter's report. What is left of a row stays, with its design link.
- `2026-11-26 18:40 UTC` · `v3.4.0` **Each task in one place** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): what had a second implementation beside the first now goes through the first: sizes through `utils/sizes.format_size` (the knowledge snapshots and the chat panel had formatters of their own: the snapshot window, the CLI's snapshot and export lines and Mojo's knowledge lines now show kB, MB and GB as everywhere else, in the window's language; "Clear chat" shows the exact bytes with the size), the per-user folder through `disk_plan.state_dir`, Mojo's line about Podman through `docker_engine.podman_note`, one `one_line` in the core (`feed_words`), the download options a build keeps OFF through `recipe.download_options_off`, and what the LLM client retries through each error's own `retryable` flag. 6 new tests (`tests/test_one_place_each.py`).
- `2026-11-24 16:55 UTC` · `v3.4.0` **The deploy trusts a board's key through its deployment manager again** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): `llmcf deploy run` and the Deployment tab read the board's host key with `DeploymentManager.host_key_status` and store a key you trusted with `DeploymentManager.trust_host` and your channel's `PersonChannel`, which trust on first use (`pairing.first_use`) now takes as the writer it calls; it ends in the same writer with the same audit row as before, and a key a pairing pinned keeps its answer "pinned". `trust_host` is no longer deprecated, and only the CLI and the GUI's host-key step call it; the builder's probe reads and trusts as before. What you see does not change. 8 new tests (`tests/test_deploy_trust_step.py`).
- `2026-11-24 11:32 UTC` · `v3.4.0` **The CI's lint also refuses unused imports** ([CONTRIBUTING](CONTRIBUTING.md#5-lint-and-security-checks)): Ruff in `ci.yml` checks `F401` besides syntax errors and undefined names, so an import nothing uses can no longer stay. The unused imports in `orchestrator/` and `tests/` are gone, each checked: none stood for a missing check (the Builder's and the deploy's host keys are checked through `gui/host_key.py` and `remote/trust.py`). Gone too are the eight imports that modules kept only so that tests could replace `shutil.disk_usage`, `os.stat` or `threading` through them (`runtime/bench.py`, `gui/chat_window.py`, `Core/mojo/checks/disk.py`, `Core/self_healing_manager.py`, `Core/hf_hub.py`, `tools/tools_status.py`, and `runtime/llama_server.py`, which had none marked): the tests replace them directly now.
- `2026-11-23 15:02 UTC` · `v3.4.0` **A push to `development` or `main` no longer cancels a running workflow run, and the backup branch `gate` is gone** ([CONTRIBUTING](CONTRIBUTING.md#9-commits-and-pull-requests), [design](docs/DESIGN.md#repository-layers-and-consolidation)): `ci.yml`, `security.yml`, `docker.yml`, `framework-container.yml` and `retrieval-eval.yml` set `cancel-in-progress` to false on `development` and `main` (pull requests and other branches still cancel the older run), after a push had cancelled a run minutes before the end of its Windows job. GitHub still keeps only one pending run per group, so a push waits until no run of the repository is running or waiting. `gate` was deleted: finished work goes straight to `development`, and the remote holds only `main`, `development` and `deps/update`.
- `2026-11-23 13:30 UTC` · `v3.4.0` **The GPU template and the prebuilt CUDA opt-in keep working for the next CUDA and Ubuntu release** ([Module Developer Guide](docs/Module_Developer_Guide.md#52-cuda-in-the-gpu-template), [design](docs/DESIGN.md#targets-hardware-and-templates)): the opt-in took only `-devel-ubuntu22.04` and `-ubuntu24.04` images; it now takes any digest-pinned `nvidia/cuda:X.Y.Z-devel-ubuntuYY.MM` image (the `-cudnn-devel` variant too) whose Ubuntu release has a pinned base in `configs/llama_runtime.yml`, and a refusal names the releases the catalogue pins instead of a fixed list. The GPU template's base images, `CUDA_VERSION`, manifest sha256, components, redist address and opt-in example are now pin places beside the llama.cpp pin (`scripts/llama_cpp_pin.py check --local` lists them): each must be the newest of the catalogue that fits (the newest Ubuntu base; the newest toolkit for x86-64 Linux whose nvcc takes that base's gcc), so a newer one in the catalogue makes a test fail until the template follows. New tests in `tests/test_build_recipe.py` and `tests/test_target_template.py`.
- `2026-11-23 16:00 UTC` · `v3.4.0` **The GPU template follows the newest versions that work: Ubuntu 26.04 and CUDA 13.4.2** ([Module Developer Guide](docs/Module_Developer_Guide.md#52-cuda-in-the-gpu-template), [design](docs/DESIGN.md#targets-hardware-and-templates)): `targets/_template/Dockerfile.gpu` builds on Ubuntu 26.04 (glibc 2.43, gcc 15.2, Python 3.14) pinned by digest in both stages and takes CUDA 13.4.2 from NVIDIA's redist archives (the newest toolkit of the catalogue), instead of Ubuntu 22.04 and CUDA 12.9.1; `configs/llama_runtime.yml` gets the build base `ubuntu-26.04`, and Dependabot's pull request for it is fixed on this branch as decided on 2026-11-09. The explicit opt-in of a prebuilt NVIDIA image now takes `-devel-ubuntu22.04` and `-devel-ubuntu24.04` images pinned by digest; the generator sets `CUDA_VERSION` from the image's tag and puts the runtime stage on the same Ubuntu release (the Python environment is copied over and must match). CUDA 13 does not serve GPUs below compute capability 7.5 (GTX 10 series, Pascal, Volta): an older toolkit goes into the module's `docker.build_args`. Not verified by a GPU build here. The rule "the newest that works" holds for everything that has a version number (ROADMAP row "Step 7").
- `2026-11-23 14:00 UTC` · `v3.4.0` **The Agent Client Protocol SDK 1.0.0 (Dependabot's pull request), used the way its authors intend** ([design](docs/DESIGN.md#acp-agent-ditto-in-editors)): the range of `agent-client-protocol` is now `>=1.0.0,<2`. The 1.0.0 SDK dropped its helper functions (`acp.helpers`, `acp.text_block`) because its models fill their type fields themselves; the framework now builds every message directly from `acp.schema`, with no adapter. Sign-in methods follow the published ACP v1: `terminal` and `agent` (the default); the `env_var` method of the 0.12 SDK is not part of v1, so the agents window no longer asks for keys for it and the command line no longer prompts for them (**Store a key...** and `llm-cli agents login NAME --variable VARIABLE` stay). The SDK reads a method sent without `type` as a terminal one too, so the client counts `type` only when the agent sent it: no login command is started that nobody offered. The ACP tests pass on 1.0.0 (the tests' fake agent builds its messages on the SDK's classes); 4 new tests (`tests/test_acp_sign_in_methods.py`).
- `2026-11-23 13:30 UTC` · `v3.4.0` **Python dependencies: the minor and patch group (Dependabot's pull request, with the lock files regenerated)**: anthropic 2.10.0, click 8.5.1, paho-mqtt 2.2.0, pydantic 2.14.3, pydantic-core 2.50.4, ruff 0.17.5 and uv 0.13.9. Dependabot changes only `uv.lock`, which fails the lock check; `uv.lock` was made again with the pinned uv and the four requirements exports from it. The full suite passes with these versions.
- `2026-11-10 16:02 UTC` · `v3.4.0` **One llmcf installation for several people, now switched on** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): the framework declares that it writes nothing into an installed copy (`INSTALL_READ_ONLY = True` in `orchestrator/__init__.py`), so `install.sh` hands the installation to `root:llmcf`, readable and runnable for the group and writable by none of its members, and a second account on the computer gets only its own part.
- `2026-11-10 15:17 UTC` · `v3.4.0` **Several people can use one installation: the framework no longer writes into an installed copy** ([README](README.md#where-your-files-are), [CLI](docs/CLI_Usage.md#config-take-over), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): an installed copy (no `.git`) is shared by everyone who uses llmcf on the computer and stays as the installer left it, also when your account could write to it. Your config folder, the framework's build folder, the cache, models, datasets and logs are in `~/.llm-framework` (`LLM_FRAMEWORK_HOME`; on Windows `%USERPROFILE%\.llm-framework`) by default; targets you make (module wizard, `llm-cli module create`, Ditto, `create_target_module`) and target packs you install go to your own targets folder `~/.llm-framework/targets` (new setting `user_targets_dir`), and recipe, knowledge and block packs and your own blocks to `~/.llm-framework/community/`. The target registry, the Builder, `llm-cli targets list`, builds and the AI tools read your targets after the shipped ones, and a new target never takes a shipped target's id or name; another person's targets are theirs alone. Only a git checkout your account can write to (a developer's working copy) keeps its data inside, as before. What an earlier version kept in the installation folder (`configs/config.yml` and the old vault, `output/`, `cache/`, `models/`, `datasets/`, `logs/`, targets the installation does not ship, `community/`) is offered once: the GUI asks at its first start (your own items in one question, items that may belong to another account in a second, No the default of both, a no not asked again), the first CLI command names `llm-cli config take-over` (`--yes`, `--others`), which moves them at any time. Nothing is overwritten (a name you already have gets the copy in `from-installation/`) and nothing is deleted (each item is copied first; the original stays when the installation is read-only). The container image keeps your targets in the volume (`LLM_FRAMEWORK_USER_TARGETS_DIR=/data/targets`). The installer's half of a shared installation (the group `llmcf`, the shared part owned by root) is still planned.
- `2026-11-09 23:40 UTC` · `v3.4.0` **The dev tools include pytest-xdist** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `python -m pytest -n auto` spreads a local run or a Codespace over every core; it is in `pyproject.toml`, `uv.lock` and `requirements-dev.txt`, so it is there after every rebuild from the lock. CI still runs the suite one test after another. Tests no longer depend on what ran before them in the same process: each gets the CLI's shared console new (wide unless it sets `COLUMNS`), since one made by an earlier test kept that test's width and cut a later test's table, and the GUI bridge's stale-socket test makes itself a short folder, since below a long temporary path the socket went elsewhere, and so does the test that makes a GPG key, whose agent socket's path was otherwise too long; the framework-docs GUI test takes its worker's report before it ends, which had otherwise shown up in a later knowledge test.
- `2026-11-09 22:54 UTC` · `v3.4.0` **The build plan of the vision engine is in the design** ([design](docs/DESIGN.md#build-plan-the-vision-engine-llmcf-detect), [roadmap](docs/ROADMAP.md)): before `llmcf-detect` is built, the design says how: one Rust program on the board behind the gateway, Rockchip's NPU runtime loaded by its absolute path behind a trait with a simulated NPU for the tests, a model card written by the Rockchip target module and checked in Python and Rust, the post-processing kinds in groups, the frame sources with only the latest frame, JSON, events and MJPEG video through the block `vision-rknn-detect`, the board installer's setup as typed root actions, the build for aarch64 with glibc 2.31 and the tests without a board, and the security. The roadmap's row "Vision on the NPU" is now four steps and the rows that wait for a board.
- `2026-11-09 20:23 UTC` · `v3.4.0` **The disk-image reader stays as an unused feature** ([design](docs/DESIGN.md#deployment-to-boards)): a harness is always set up from its repository, so nothing uses the reader of disk images today; it works and stays, and the design describes how it would take a harness out of an image if one were ever needed.
- `2026-11-09 19:25 UTC` · `v3.4.0` **The design answers the roadmap's open questions; CodeQL keeps its findings as files** ([design](docs/DESIGN.md#decision-round-69), [roadmap](docs/ROADMAP.md)): planned in the design, each at its component: one settings window, File > Settings..., for the language, Ditto's options, the language model with its keys and sign-in, and the update, with the old menu entries opening its pages and every setting still possible through the CLI, since everything in llmcf is possible through both the GUI and the CLI; a harness taken out of a container image and installed bare metal on the board; the leak scan as a script of the repository that itself holds nothing that looks like a secret and still lets nothing through; Raspberry Pi camera modules on Rockchip boards through the board maker's camera overlay, and the Raspberry Pi AI Camera (IMX500) on Raspberry Pi targets through Raspberry Pi's own stack and on Rockchip boards as a port checked first; unfinished work backed up regularly to the temporary branch `gate`; the idempotent installers as the updaters for everything, the host's installer for llmcf and its dependencies and the bundle's installer for what it installs on a board, with the planned update orchestrator dropped (it was never imported). The design also states that Ditto and Mojo live only in llmcf and may check and repair a board over SSH but never run on it, that the board's gateway adds no speech behaviour of its own and passes streams on as streams, that disk images have no use case (a harness is set up cleanly from its repository; the built reader stays unless the maintainer removes it), and that Qdrant Edge stays a version range. The roadmap's open questions are answered, one new one asks whether to remove the disk-image reader, and rows for the settings window, the container-image harness, the leak scan and the AI Camera are added. Built: CodeQL also keeps its findings as SARIF files in the workflow artifact `codeql-sarif-<language>` for 14 days; the secrets manager's log lines no longer name the stored entry, which CodeQL had found as clear-text logging of sensitive data; the dev container's Docker in Docker uses `"moby": false` and installs Docker CE from Docker's own repository, since Debian trixie has no moby packages.
- `2026-11-09 19:00 UTC` · `v3.4.0` **The design answers six early questions, and decisions are written as explanations** ([design](docs/DESIGN.md#decision-round-68), [roadmap](docs/ROADMAP.md)): the licence and the page's opt-out decide what of public content is kept and shared, as built; the community's knowledge is planned as a download the person switches on, beside the signed packs, with a signed field of the community index through which the maintainer chooses the offer at any time; the host keeps Python 3.11 to 3.14 with no pin to 3.12; airllm is planned as an option after an evaluation; each model keeps its own context window with compaction, with no fixed 1M default; the 2B model at 2-bit, like every 2-bit tier, is to be offered only after a passed evaluation. The six questions left the roadmap's open questions, and its rows for the 2-bit gate, airllm and the knowledge download were added or widened. The design's documentation component now says that every decision is written at its component as coherent text with what, how and why, never as keywords.
- `2026-11-09 18:47 UTC` · `v3.4.0` **Dependabot may propose every Ubuntu release** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `.github/dependabot.yml` no longer ignores major and minor Ubuntu bumps; LTS or not no longer matters. A bump that breaks the GPU template's pairing with CUDA turns CI red and is fixed on its branch before it is merged. Planned with it: Deep Ingest under a delegation, only for the start addresses it names.
- `2026-11-09 18:19 UTC` · `v3.4.0` **The decisions of 13 December 2025 to 11 October 2026 are in the design, and the whole conversation is evaluated** ([design](docs/DESIGN.md#decision-before-rounds), [roadmap](docs/ROADMAP.md#open-questions-for-the-maintainer)): every decision from the start of the conversation up to the numbered rounds that `docs/DESIGN.md` did not state, or stated only in part, now stands at its component (what, how, why): among them that the person never has to write a prompt for Ditto's work, a 2-bit model only after a passed evaluation, a large context and prompt caching as the default where the provider offers them, nothing built on MCP sampling, the first targets with the Ryzen Z1 Extreme on Windows and Linux (ROCm also through unofficial workarounds) and the NVIDIA extras (vLLM AWQ and GPTQ, EXL3, a native Windows deploy), newly researched formats as candidates, LoRA adapters, an own lean LoRA trainer with ideas from Unsloth only within its licence, large models, the pre-flight check, targets found by id or folder name, the probe's shell fallbacks, sign-in per access type with a device code, a custom server's key bound to its address, healing knowledge shared through the community without personal data, `docker.yml`, the adversarial review, and the working rules (foreign code only read, never run; ask for a credential; no removal of unfinished code without consent; numbered questions; a pause after a handover). The roadmap has the new rows and six open questions where an early answer and today's design differ (public content and licences, a community archive downloaded by itself, the old Python 3.12 pin, airllm, a fixed 1M context, the 2B model at 2-bit). The decision log has one entry for the time before the rounds, the first round's entry gives its six questions and answers from the conversation, and the log's introduction says that the conversation is evaluated completely, from 13 December 2025 to 9 November 2026.
- `2026-11-09 17:55 UTC` · `v3.4.0` **The decision log is rebuilt from the conversation of 11 October to 6 November** ([design](docs/DESIGN.md#decision-log)): the design's decision log had reconstructed the rounds of these weeks from the repository, said their questions and answers were lost and had no entry for many of them. Every round of that time now has its own entry taken from the conversation: the date, each question with its options and the assistant's recommendation, the maintainer's answer (short ones quoted in German), the decisions that followed, what the assistant decided without an objection, and what a later round replaced. Entries that described a round wrongly are corrected, decision sets without a number stand under their date, and the log's introduction says that the conversation is evaluated back to 11 October and that only what lies before is still taken from the repository.
- `2026-11-09 17:49 UTC` · `v3.4.0` **The components state every decision of 11 October to 6 November** ([design](docs/DESIGN.md#components-and-decisions), [roadmap](docs/ROADMAP.md#open-questions-for-the-maintainer)): each decision of that time that `docs/DESIGN.md` did not state, or stated differently, now stands at its component (what, how, why): among them the build image's container modes, the offer when no target fits, the board runtime's place as a deploy setting, the runtime's CUDA sources and build defaults, the secret scan's exact-format rule, per-client limits, the archive's Undo copy, the Windows board port after the Linux points, periodic board backups, the build service's behaviour toward the person, and the working rules (German with the maintainer, no pedantry about names, confidential review of the maintainer's documents and a licence check of third-party code, no engine-wide prune, one test folder per chain, the CI limits, Dependabot on `development`, red runs as alarms, the Windows rules for chains). What the design called built but the code does not have is now marked planned with its roadmap row: starting without a terminal, the Ditto console, the Models tab, Auto-Tuning and the prebuilt signed gateway. The roadmap gains the rows for what is not built yet and two open questions: Dependabot's rule for the GPU template's Ubuntu, and whether a delegation may answer a Deep Ingest question.
- `2026-11-09 14:52 UTC` · `v3.4.0` **The design is the build plan and records every decision of 6 to 9 November and the working rules** ([design](docs/DESIGN.md#documentation-and-the-blueprint), [roadmap](docs/ROADMAP.md#open-questions-for-the-maintainer)): `docs/DESIGN.md` now describes the target system, including what is decided but not built yet (marked planned, with its roadmap row); what is not in it was never decided. Written in: the working rules for branches, commits, pushes, CI, leaks, deleting, test environments and the recreated repository; main moves by fast-forward only, on the maintainer's word; the blueprint comes before the build; the vision engine's camera set-up by the makers' instructions, its outputs, its image path without GStreamer and its delivery steps; the harness take-in's refusals, clean environment and report list; the updater. The roadmap has the tests on real hardware as rows and a new status "open question" for what the maintainer has not answered yet. References in code and tests name the design's decision log ("DESIGN round N"); the changelog still lists only finished work.
- `2026-11-09 13:45 UTC` · `v3.4.0` **The decision log's six rounds of 7 and 8 November restored from the conversation** ([design](docs/DESIGN.md#decision-log)): the design's decision log had one combined, reconstructed entry for these rounds; each now has its own entry with the questions put to the maintainer, the answers and the decisions the assistant recorded on its own, and the design and the roadmap state what was missing: polkit as a dependency of the board installer, the engines measured together with the hardware split and lazy loading on small boards, the size cap of the KV state on disk, separate programs only for seldom used parts of the gateway, and the camera open only to the vision engine's own account.
- `2026-11-09 13:25 UTC` · `v3.4.0` **The decisions log lives in the design, one entry per round** ([design](docs/DESIGN.md#decision-log)): the maintainer's decisions log was kept outside the repository and is lost; it is now the section Decision log of `docs/DESIGN.md` (German: Entscheidungsprotokoll in `docs/DESIGN_DE.md`), which grows with every new round. Each round has an entry with the anchor `decision-round-N`, the same in both languages: what it decided and the components of the design where that now stands. The entries so far were rebuilt only from what the repository says (the references in code and tests, the commit messages, this changelog and the design); where a round's question and answer could not be recovered, the entry says so. The rule in the design's documentation component says the same, and `tests/test_docs.py` checks that both languages have the same entries and that every round a reference in the repository names has its entry.
- `2026-11-09 05:51 UTC` · `v3.4.0` **The updater runs the installer** ([roadmap](docs/ROADMAP.md)): `orchestrator/utils/updater.py` no longer writes its own restart script or looks for `Setup_LLM-Framework.exe`; `UpdateManager.run(*flags)` brings a git checkout forward (fast-forward only) and starts this platform's installer (`install.sh` with sudo, `install.bat`) with the person's flags, such as `--offline`. The installer resolves the newest compatible dependencies on every run, so an update is one more run of it. `check_for_updates()` counts the upstream's new commits.
- `2026-11-08 21:27 UTC` · `v3.4.0` **Dependencies are ranges, not old pins, with a 5-day cooldown; the lock is up to date** ([contributing](CONTRIBUTING.md#2-dependencies)): every dependency in `pyproject.toml` is a range from the tested version up to the next major (up to the next minor for fastembed, Qdrant Edge, the ACP SDK, ruff, ShellCheck and uv, whose minor releases break); `anthropic`, `openai`, `mcp`, `fastembed`, PyNaCl, aiomqtt and Paho lose their exact pins, only `pyrage` stays exact. `[tool.uv] exclude-newer = "5 days"` holds for every lock, and Dependabot waits as long. The lock moves forward: pypdf 7.0.0 (security fixes; the framework's use of it is unchanged and now tested on a real PDF), filelock 4.2.9, importlib-metadata 10.1.0, soupsieve 4.0, starlette 1.10.0, grpcio 1.85.1, onnxruntime 1.31.1 and others; pip-audit finds no known vulnerability.
- `2026-11-08 18:36 UTC` · `v3.4.0` **Block kinds are open, every engine is scheduled by its id** ([block guide](docs/Module_Developer_Guide.md#122-blockyml)): a block's kind may be any kind of its own (2 to 32 lower-case letters, digits and `-`, such as `detect`), and every kind but gateway and harness is an engine treated like the language model, speech and vision: its memory in the plan's engine check, its unit started and stopped by the gateway (up to 15 engine units, checked the same way by the framework and by llmcf-install), together or in turn. The gateway's `--engine` takes the engine's component id (`detect=llmcf-detect.service:MB:PORT`). **New block...** and `llm-cli bundle block new --kind` take such a kind. The plan of a language model, speech and vision bundle stays the same.
- `2026-11-08 18:36 UTC` · `v3.4.0` **The gateway block 2.0.0 passes the route table instead of the speech and vision options** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): the block `gateway-llmcf` gets the file `routes.json` (role config, listed with its sha256 in the signed manifest and checked like every file of the bundle) and starts the gateway with `--routes` instead of `--stt-port`, `--max-audio-mb`, `--vision-port` and `--vision-ctx-size`; the gateway refuses those options next to `--routes` and, without `--routes`, keeps serving the routes it always served from its options.
- `2026-11-08 16:55 UTC` · `v3.4.0` **The gateway's unit has room for uploads; a start may have 96 arguments** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): with speech or vision, the gateway unit's memory limit grows by the audio uploads and images of the requests in flight (114 MB instead of 64 with speech and the default caps, measured: 53 MB peak with two 24 MB uploads in flight), and from its measurement the same way. A component's start may carry 96 arguments instead of 48 (the gateway with its speech and vision options and three engines), in the framework and in llmcf-install alike.
- `2026-11-07 16:15 UTC` · `v3.4.0` **A plain folder is taken in on Windows again: the executable bits derived from the content** ([design](docs/DESIGN.md#deployment-to-boards)): where nothing records the executable bit (a plain folder on Windows, a zip made on Windows, a FAT image), a file that starts with `#!` or is an ELF or Mach-O program, and the installer, is executable, the same way every time, and recorded in `modes.json` as before. The take-in says that the bits were derived and names how many files (and which) it marked; `harness.json`, what an AI may read, keeps only the count. A git checkout's index still gives the modes, and Linux keeps its file system's own modes, so the shared tree vectors and llmcf-install are unchanged. This replaces the refusal of a plain folder on Windows from 15:09.
- `2026-11-07 15:09 UTC` · `v3.4.0` **A harness gives the same tree checksum and pack on Windows as on Linux** ([design](docs/DESIGN.md#deployment-to-boards)): Windows keeps no executable bit, so the take-in records the modes from the source itself (git's file modes, the archive's members) beside the tree and uses them there instead of the file system; the checkout's read-only `.git` folder is removed through the framework's one removal, which clears the read-only attribute. A plain folder is refused on Windows with its repair (take the harness in by its git link or as an archive); a folder that is a git checkout takes the modes from its index. Linux is unchanged.
- `2026-11-07 14:30 UTC` · `v3.4.0` **A harness step offers the board's missing root readiness instead of only naming it** ([design](docs/DESIGN.md#deployment-to-boards)): when `llm-cli bundle harness` or **Boards > Board harness...** finds the board's root readiness missing, or an older sudo rule without the harness actions, it lists what the setup does, asks you ("No" is the default), and on yes carries out the one root-readiness setup of `bundle prepare-root` (only what is missing: an older sudo rule is replaced, a current one left) and goes on with the step. A second time changes nothing and says so. Your answer and the result are rows of the audit log; an AI never sets it up.
- `2026-11-07 14:30 UTC` · `v3.4.0` **Harness records come back in full, in checked parts** ([design](docs/DESIGN.md#deployment-to-boards)): the 24 MiB cap on a run's records is gone. llmcf-install lists the record files with size and sha256 and sends them in parts of at most 4 MiB; the host checks its free space first (the one disk rule), reads part by part into the run's folder, reads on from the last good part after a dropped connection, checks every file's sha256 and only then makes the report, reading even a large trace line by line.
- `2026-11-07 14:30 UTC` · `v3.4.0` **The harness report says whether the installer brought its own account and service** ([design](docs/DESIGN.md#deployment-to-boards)): a harness like Chimera makes its own system accounts and systemd units, so llmcf never nests an account or a service of its own around it. The report (English and German) names the accounts and service units the installer brought; the scrubbed view an AI reads has only their counts. When it brought neither, the report says so and points to the roadmap: an own account and service for a harness only as your opt-in.
- `2026-11-07 09:13 UTC` · `v3.4.0` **The Ubuntu 22.04 build base on Dependabot's new digest, in the GPU template and the catalog together** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): Dependabot moved the digest in `targets/_template/Dockerfile.gpu` only, and the template test, which compares it with `configs/llama_runtime.yml`, failed. The catalog has the new digest, and a new test compares every pinned build base in a Dockerfile with the catalog and names both lines and the fix when they differ.
- `2026-11-07 08:16 UTC` · `v3.4.0` **Dependency updates: anthropic 2.4.0, openai 3.45.0, pydantic 2.14.2, filelock 4.2.8, actions/download-artifact 8.0.2** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): the Dependabot updates, with `requirements.txt`, `requirements-gui.txt` and `requirements-dev.txt` exported again from `uv.lock`. anthropic 2.x sends an API key as `Authorization: Bearer` instead of the `x-api-key` header; the framework sets no such header itself, so only the tests that read the key from the header changed.

### Removed
- `2026-12-27 03:35 UTC` · `v3.4.0` **What the credential vault still read from versions never shipped** ([decision](docs/DESIGN.md#decision-round-161)): the earlier vault formats and key forms, the entries under the keyring service `llm-conversion-framework`, the audit key kept in the vault, the names `anthropic_api_key`, `openai_api_key`, `gemini_api_key`, `openrouter_api_key` and `custom_api_key` for the providers' keys, and the take-over of a `secrets.store` in the config folder (also by `install.sh` and `llm-cli config take-over`). A provider's key is stored as `cred/<provider>/api_key`, for example `llm-cli secrets set cred/openai/api_key`; better with `llm-cli ditto login`, which also checks it.
- `2026-12-09 02:05 UTC` · `v3.4.0` **`untrusted_text(n)`, replaced by a type a type checker reads** ([decision](docs/DESIGN.md#decision-round-140)): the tool output models write external text as `Annotated[str, Untrusted(n)]` (or `UntrustedText`); the marker itself puts `"untrusted": true` and its description into the output schema, so every schema an AI client reads is unchanged (all 674 compared). The call form, which no type checker reads as a type, was then used by nothing and is removed after your decision.
- `2026-12-08 00:45 UTC` · `v3.4.0` **A Docker check that never ran, and a fallback that could not work** ([decision](docs/DESIGN.md#decision-round-140)): after your decision. `Orchestrator.initialize()` checked Docker only when the build engine had a `check_docker` method, which it never had, and the CLI called it only without a build engine, which never happens; Docker is checked where it matters: when the build engine starts (`validation.check_docker_environment`), in Mojo and in a build's pre-flight check. The builder tab's stand-in classes for `PriorityLevel`, `OptimizationLevel` and `ModelFormat` when Core cannot be imported are gone too: they had none of the values the tab uses, and the tab imports Core a few lines further down anyway.
- `2026-11-27 21:39 UTC` · `v3.4.0` **Fourteen old ways replaced by a better one, each compared first** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): after your decision, and only where the replacement solves the task better: the CLI's `model_format_from_string` (an unknown format is refused instead of falling back to GGUF) and `_ensure_package`, the deployment manager's `create_deployment_package` with its shared error, `_remote_install_cmd` and `_remote_start_cmd`, the deploy window's `_make_package`, `proposal_from_text` (`parse_formats` also says why a text is no valid YAML), the knowledge stores' `delete_stale` and `delete_origin_stale` (the holder model never removes a chunk another holder keeps), `system_ssh_options` (an old name), the dialogs `SecretInputDialog` (the Secrets window asks twice and stores off the GUI thread) and `confirm_host_key` (the host key check reads off the GUI thread), the local server's `restart` and `validate_ip_address` (`valid_host` also takes host names and IPv6 zones).
- `2026-11-27 20:47 UTC` · `v3.4.0` **Five validation errors nothing raised** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): the subclasses `ConfigurationValidationError`, `SystemValidationError`, `PathValidationError`, `SecurityValidationError` and `DependencyValidationError` of `utils/validation.ValidationError`, after your decision; `ValidationError` itself stays.
- `2026-11-26 18:05 UTC` · `v3.4.0` **Code nothing called, removed after your decision per case** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `utils/telemetry.py` (the crash dialog's **Report on GitHub...** does its work, `utils/crash_report.issue_link`; the scrub of the home folder in every spelling moved to `crash_report.hide_home`); the deprecated delegates `build_end.seal_of` and `new_end_key` with the key check of `read_end_record` (no key exists in a build container; the end folder is the record's trust), `ModuleGenerator._write_build_script`, `openssh_switch.disable_dropbear` (`remove_dropbear`), `tools/mcp_env.installation_root` and `launch_command` (`utils/stdio_programs`), `sandbox.stage_runner_problem` (`runner_text_problem`), `BuildEngine._offline_image` and `DatasetManager.generate_synthetic_dataset`; the old platform, Docker Compose and e-mail checks of `utils/validation.py` (the port check stays); and residues without a caller: `DefaultDatasetMissing`, `ModelMetadata`, `DatasetManager.detect_domain` and `save_dataset`, `hf_hub.file_at_commit` (`repository_file`), `DeploymentManager._connection_lost`, `acp_hosts.python_executable`, `MaintainerError.with_state`, `next_steps.protect_paths`, `remote._hex16_glob`, `ggml_cpu_options.by_probe_key`, `Project.purposes`, `ProviderPreset.reject_key_prefixes` and `located_by_address` (`is_local`), `recipe.module_flag_refusals`, `AuthMethodSpec.needs_key`, and in the GUI `_key_method`, `_open_secret_dialog`, `select_key`, `select_model` and `forget_person_choices`. Nothing you use changes. The tests that only kept a delegate alive went with it; the checks of the scrub now test `crash_report.hide_home`.

### Fixed
- `2027-01-02 01:50 UTC` · `v3.4.0` **On Linux a person's account named `llmcf` no longer becomes the service account** ([installation](README.md#linux)): the installer took any existing account of that name, so the service `llmcf-store` would have run with the rights of that person's own programs. It also took other people into that person's own group `llmcf`, which could have let them read the person's home folder. An account `llmcf` the installer did not create now stays untouched on Linux and Windows, and the installer uses the name `llmccf` for its own account and group ([decision](docs/DESIGN.md#decision-round-176)). If that name is taken too, no service is set up and Mojo says why. The uninstallers suggest deleting an account only when it is the installer's own.
- `2027-01-02 01:50 UTC` · `v3.4.0` **`sudo ./install.sh` starts from a fresh checkout, and the offline dry run no longer promises too much** ([installation](README.md#linux)): `install.sh` was not executable in git, so the README's command failed with "command not found". `./install.sh --dry-run --offline` now ends with exit code 1 when Python or `rsync` is missing, as the installation would.
- `2027-01-02 01:42 UTC` · `v3.4.0` **The Linux installer adds `python3-venv` where a fitting Python lacks it** ([installation](README.md#linux)): a fresh Ubuntu 26.04 brings Python 3.14 without `ensurepip`, so the installation failed in its third step, after the program files were copied, and the message pointed to a proxy. The installer now checks in the first step that Python can make a virtual environment and installs only the missing package, which the install manifest then lists for the uninstaller. The dry run names the package, and `--offline` stops at once and says what to bring. If Python still cannot make the environment, the message says so and no longer blames the network.
- `2027-01-02 00:38 UTC` · `v3.4.0` **A board with an Allwinner chip is found on its maker's own kernel** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-174)): those kernels name the chip otherwise than mainline Linux, for example `sun50iw9p1` for the H616 and H618, so a probe of an Orange Pi Zero 2 or Zero 3 on Orange Pi's 4.9 or 5.4 kernel did not find its board by the chip. The target knows both names now, and the temperature reading names the chip's family there too.
- `2027-01-01 22:18 UTC` · `v3.4.0` **RKLLM and its chips** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-175)): an RK3588S and an RK3582 were not recognised as chips RKLLM runs on, and the source catalogue named the RK3566 and RK3568, where it does not run. Both now come from one list, and the catalogue points to RKLLM 2.0.0 and RKNN-Toolkit2 2.3.2 with working links.
- `2027-01-01 19:19 UTC` · `v3.4.0` **The hardware probe reads the versions of Rockchip's runtimes, and a board on another SSH port is recognized** ([design](docs/DESIGN.md#targets-hardware-and-templates), [decision](docs/DESIGN.md#decision-round-175)): the check before a build compared the board's `librkllmrt` and `librknnrt` with the toolkit, but no probe had ever written their versions, so it never found a difference. Probe 3.6.0 reads both from the libraries; probe your Rockchip boards again. The check that refuses Docker images for a board below 2 GB of memory before the upload did not find the stored probe of a board whose SSH server listens on a port other than 22; now it does.
- `2027-01-01 14:36 UTC` · `v3.4.0` **The hardware probe reads an ARM board that starts with ACPI, such as the Orange Pi 6** ([design](docs/DESIGN.md#targets-hardware-and-templates), [guide](docs/Module_Developer_Guide.md#1110-arm-boards-without-a-device-tree-probe-350)): such a board has no device tree, and the probe left out its SoC, its name, its GPU and its NPU without saying so. Probe 3.5.0 takes the SoC from the devices the firmware lists and the board's name from SMBIOS (never a serial number), names the GPU and the NPU of the CIX P1, says `no_driver:NPU_DEVICE` when the NPU is there without its driver, and warns with `not_determined:SOC_MODEL` when it does not know the SoC. Mali GPUs that a device tree keeps in its `soc` node are found as well. The MemryX MX3 is now known by MemryX's own ids; the probe had looked for an id of the Linux Foundation. Not run on the board yet.
- `2026-12-31 18:08 UTC` · `v3.4.0` **The window of the knowledge snapshots says in your language what each snapshot is** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): the column stood in English in the German window.
- `2026-12-31 18:08 UTC` · `v3.4.0` **The move into `llmcf-store` works with an empty knowledge base and a filled archive** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-173)): it stopped at the first snapshot of the knowledge base, which an empty one cannot have.
- `2026-12-31 04:29 UTC` · `v3.4.0` **A new value of an archive entry keeps the other values** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer), [decision](docs/DESIGN.md#decision-round-138)): when a build's result or the expert's corrected value took an entry's place, the values kept apart beside it were dropped with their sources. They stay now. Confirming an entry or taking that back also no longer shows a copied page as a second independent source.
- `2026-12-30 23:46 UTC` · `v3.4.0` **The switch to OpenSSH works on a board whose sudo asks for a password** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [decision](docs/DESIGN.md#decision-round-171)): the file with OpenSSH's port stayed empty there, so OpenSSH did not answer on its port. The file's content no longer goes the way of the password.
- `2026-12-30 23:46 UTC` · `v3.4.0` **Over Dropbear the framework finds Alpine's service manager and package manager** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [decision](docs/DESIGN.md#decision-round-171)): a session over Dropbear leaves `/sbin` out of its search path; every step that needs a program from there now looks into it.
- `2026-12-30 22:55 UTC` · `v3.4.0` **The question before an AI's call in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): Ditto's dialog, the approvals window and the audit log's list show in a German window who asks for a tool, what it does, what the framework checked and what needs you in German, with the tool's title and the reasons of a build plan. What an AI or the internet wrote stays as it is, escaped and marked with where it comes from. The answer, its hash and the audit log stay bound to the English question, which the command line and an app's own form show.
- `2026-12-30 22:55 UTC` · `v3.4.0` **A package's `deploy.sh` copies to a board with Dropbear too** ([guide](docs/Module_Developer_Guide.md)): copying a finished package by hand used `scp`, which a board with Dropbear does not have. The script now sends the files through `ssh` alone, still checks them on the board against `SHA256SUMS`, and signs in twice instead of three times. The framework's own deployment never needed `scp`.
- `2026-12-30 22:03 UTC` · `v3.4.0` **Web search, doorbell, packages, jobs and benchmarks in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a web search finds no way or its engine cannot be installed, what is wrong with the doorbell's address, a setting's value, a saved page or a repository of your own, why a package, a job, a benchmark or a perplexity check does not go through, why the runtime layer's tools or an image's digest cannot be had, and why a board does not open root, move to its new device ID or use a line of its SSH settings are German in a German window. The command line, JSON, the build log and what an AI reads stay English.
- `2026-12-30 21:41 UTC` · `v3.4.0` **The module wizard in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what is wrong with a module, a target folder, a board or a CMake flag, the explanation of every field in the form, what Ditto proposes with its source and its gaps, and a proposed repair with its checks are German in a German window. The comments beside proposed dependencies are too. The command line, the build log and what an AI reads stay English, and so do the words an AI wrote itself.
- `2026-12-30 21:23 UTC` · `v3.4.0` **Coding agents, GitHub and who may use the tools in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a coding agent cannot be added or started, why an issue or a pull request on GitHub does not go through, what is wrong with an MCP token, the tool permissions or a tool set, and why a tool is allowed or denied are German in a German window. Commit messages, pull request texts, the command line and what an AI reads stay English.
- `2026-12-30 21:23 UTC` · `v3.4.0` **The Community Hub in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a pack is refused, what installing it means, what an export wrote or stopped at, which licences go with it, and why a page goes out in full or only as a link are German in a German window. The command line, a pack's own files and an AI keep reading English.
- `2026-12-30 20:58 UTC` · `v3.4.0` **Deletion lists and the trash in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what each thing on a deletion list is, what depends on it, and why a deletion did not happen are German in a German window, for models, builds, bundles, modules, packs, agents, Docker images, logs, records and the knowledge base; the trash shows the same names later. An AI, the audit log and the command line keep the English names.
- `2026-12-30 20:52 UTC` · `v3.4.0` **Vendor files, model archives and folders for AI in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): the facts beside a vendor's licence and why a vendor file is refused, why a model archive is not written or taken in, and why a folder cannot be shared with AI are German in a German window.
- `2026-12-30 20:44 UTC` · `v3.4.0` **Build container images and the preload in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): where each source of an offline build comes from and how to provide it, why an image or a preload is refused, what a preload fetches and what it brought, the files taken from an image, and the state of the runtime layer are German in a German window. What a preload's own recipe says, the command line, JSON and the log stay English.
- `2026-12-30 20:33 UTC` · `v3.4.0` **Starting a build and Auto-Tuning in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why the build service refuses a model, a target, a board, a format or a recipe, what a recipe says about its reference, what is wrong with per-tensor types, what Podman cannot do, the plan, the report and the recommendation of an Auto-Tuning run, and what an interrupted build left are German in a German window. A report made before this change is shown in English where it kept only English; the command line, JSON and the log stay English.
- `2026-12-30 20:14 UTC` · `v3.4.0` **The checks before a build and saving a model in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what the pre-flight check finds and compares, whether this computer's disk and memory are enough, why a format is not built for a board, what a module's own CMake options do with the recommendation, what is wrong with an importance matrix you give, and why a folder is refused for a finished model or an earlier build, with what to do about it, are German in a German window. What a build keeps in its record, the command line, JSON and the log stay English.
- `2026-12-30 19:46 UTC` · `v3.4.0` **A building block of your own and a hardware probe file in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what is wrong in a block.yml, its folder, its routes or a model card, why an installed block is not used, every reason of a block proposed from a model, and why a hardware probe file or a board's stored settings and measurement cannot be read are German in a German window. Field names, a licence's text and what the framework writes into a block's files stay as they are; the command line, JSON and the log stay English.
- `2026-12-30 19:35 UTC` · `v3.4.0` **Board bundles and missing disk space in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): a bundle's plan with its components, checks, notes, warnings and problems, why it cannot be built, the steps of a run on a board and what its last run left are German in a German window, and so is the refusal when a build, a download, a bundle or a snapshot does not fit on a disk. What the installer on the board reports stays as it is; the command line, JSON and the log stay English.
- `2026-12-30 19:20 UTC` · `v3.4.0` **Harnesses and a board's root readiness in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a harness, its archive or its disk image is not taken in, why a run cannot start or be read, the head of its report, and the plan, the reasons and the result of setting up or removing a board's root readiness are German in a German window. What the installer prints stays as it is; the command line, JSON and the log stay English.
- `2026-12-30 19:10 UTC` · `v3.4.0` **The pairing of a board in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a board cannot take the framework's key and what else you can choose, the plan of the switch to OpenSSH and of the removal of Dropbear, a pasted host key or a new address that cannot be used, a wrong pairing code, a failed scan and the notes about the key after a deployment are German in a German window. The command line, JSON and the log stay English.
- `2026-12-30 18:39 UTC` · `v3.4.0` **The steps at a board in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a board does not answer or its login fails, what is wrong with its deploy settings, how the delivery of its runtime goes on, what the checks there found and why its system packages or a hardware probe did not work is German in a German window. What the board itself prints stays as it is; the command line, JSON and the log stay English.
- `2026-12-30 18:21 UTC` · `v3.4.0` **The knowledge base, Ditto's archive and the trash in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why the knowledge base does not open, what a crawl or an indexing did, why a snapshot, a restore, a correction or a change of store is refused and what goes wrong with the archive, a deletion or the trash is German in a German window, also when the store service does the work. The command line, JSON and the log stay English.
- `2026-12-30 17:50 UTC` · `v3.4.0` **The store service in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why `llmcf-store` cannot be reached or refuses something, what goes wrong with a secret or a request it sends for you, and the progress and reasons of the moves of your knowledge base, vault and records are German in a German window. The service answers in English and names the sentence, so the window reads it in its own language. The command line, JSON and the log stay English.
- `2026-12-30 17:27 UTC` · `v3.4.0` **Build plans and downloads in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why no build of llama.cpp fits a computer or a board, why a CUDA toolkit does not fit, which CPU features a build cannot use, what goes wrong with a build dependency or a download, also from Hugging Face, is German in a German window. Every window now reads an error in its own language; an error the core still raises as plain English text appears in English until it has its texts. The command line, JSON, the log and the files the framework writes stay English.
- `2026-12-30 17:17 UTC` · `v3.4.0` **Ditto's local server in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why a context has its size, which model fits this computer and why, the plan of a build with every line it shows while it runs, why a build, an import or a start failed, and what a switch between bare metal and Docker did, needs and leaves are German in a German window. What the last install could not finish stays readable in either language. The command line, JSON and the log stay English, as do the outputs of git, CMake and llama.cpp.
- `2026-12-30 16:39 UTC` · `v3.4.0` **Standing approvals and the archive's expert in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what a standing approval covers and the warning before it, the plan, the price and the verdict of the expert of Ditto's archive, whether the balance covers the call, and the model ranking are German in a German window, with a decimal comma in the amounts; the list of standing approvals in Tool Permissions names their state in your language too. The command line, the log and JSON stay English.
- `2026-12-30 16:01 UTC` · `v3.4.0` **Refused AI settings and vault problems in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): why an AI setting is not saved (a missing key or model, an address that is not allowed in offline mode, the limits of the prompt cache) and why the vault with your credentials cannot be opened, for example a locked keyring with the choices you have, is German in a German window; the command line, the log and JSON stay English.
- `2026-12-30 15:13 UTC` · `v3.4.0` **Sign-in, provider and Ditto errors in your language** ([design](docs/DESIGN.md#gui-and-the-persons-path), [decision](docs/DESIGN.md#decision-round-170)): what goes wrong at a sign-in, at the check of a key, at a request to an AI provider or in an answer of Ditto is German in a German window; the command line, the log and JSON stay English. These messages also name the menu entry that exists: **Ditto > Set up Ditto...** instead of Tools > Configure AI Agent, and **Ditto > Advanced > Local Runtime...**; the guides say the same.
- `2026-12-30 14:10 UTC` · `v3.4.0` **The windows are readable on a light desktop** ([design](docs/DESIGN.md#gui-and-the-persons-path)): the framework's dialogs had white labels, but their background, check boxes, lists and tables took the colours of the desktop, so on a light one the text could not be read, and in the main window the titles of groups were black on dark. Every window now has the same dark colours whatever the desktop uses.
- `2026-12-30 01:36 UTC` · `v3.4.0` **Cancel ends a pairing by code on Windows too** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [decision](docs/DESIGN.md#decision-round-167)): Windows does not wake a waiting connection when it is shut down from elsewhere, so after Cancel in the Boards window the wait for the board's root step went on for minutes there. Now the wait itself looks for the Cancel and ends within a quarter of a second on every system.
- `2026-12-29 23:14 UTC` · `v3.4.0` **A pairing by code is kept only when the board's root step went through** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [decision](docs/DESIGN.md#decision-round-167)): the framework used to pin a board's host keys as soon as the board had its content, before the board had installed it, so a board whose root step then failed stayed trusted without carrying the framework's key. Now `llmcf-pair` keeps the session open while the probe runs the root step and tells the framework how it ended (pairing protocol 2). When it failed, was skipped, or the connection broke before that, nothing is paired, you read the reason in English or German, and you pair again; an earlier pairing of the board stays. The probe claims a pairing only when the framework confirmed it. `llm-cli deploy devices pair-code` and **Pair by code...** say that this can take a few minutes, and Cancel ends the wait at once. The line `llmcf-pair` prints when it ends no longer lands in a profile the probe writes to standard output.
- `2026-12-29 18:37 UTC` · `v3.4.0` **A board's password in your vault stays with the board when its host key changes** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-166)): the password of the framework's own account is kept under the board's device ID, which comes from the host key. When you confirmed a new key for a board, its other data moved to the new ID and the password stayed behind, so the framework could no longer open root there. It moves now too, read back before the old entry goes.
- `2026-12-29 16:50 UTC` · `v3.4.0` **Pairing a board again with its password now renews it** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): the framework's key signed in before the password was tried, and that key opens only llmcf's command gate, so the root step was refused and an old gate stayed old. The framework now signs in with the password alone for this. A board that takes no password over SSH keeps the key it has.
- `2026-12-29 16:50 UTC` · `v3.4.0` **A board paired again keeps its real key tier** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): a board on the Dropbear tier or with the home gate was recorded as the root-owned tier when it was paired a second time, which enterprise mode would have accepted. The board now says itself which tier its key has.
- `2026-12-29 16:10 UTC` · `v3.4.0` **A board where sudo asks for a password no longer counts as ready** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-165)): the check for a bundle's root steps, the board's clock and its packages asked sudo whether it allows the command. sudo also says yes when it would ask for a password first, so the step was offered as ready and then failed. The check now reads whether the rule asks for one. The deploy accepts a board whose only free sudo rule is the one for llmcf's root helper.
- `2026-12-28 17:05 UTC` · `v3.4.0` **A closed main window stops looking for builds and fix proposals** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): its clock went on until the program ended, asked a framework that was already shut down and began a new thread every ten seconds to read the records of other processes. It stops with the window now.
- `2026-12-28 14:56 UTC` · `v3.4.0` **Checks in the installer, the build scripts and CI no longer fail by chance** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): a program piped into `grep -q` can be stopped while it still writes, and the check then says no although grep found its text. The new ShellCheck names such places. In `install.sh` it could take an installed package, GNU tar or your membership in the group `llmcf` for missing; in CI it could have let a tool pass that is not a static program. The values are now read first and then compared, a commit id and a release version must match as a whole, and CI refuses a new such pipe.
- `2026-12-28 14:46 UTC` · `v3.4.0` **The audit log takes every entry the framework writes** ([design](docs/DESIGN.md#secrets-sign-in-and-accounts), [decision](docs/DESIGN.md#decision-round-162)): it refuses an entry with an outcome, an answer or a way of asking it does not know, and several parts of the framework used one. So a generated target module, the knowledge store not in use, the store from before a change of format and the old copies after a move into `llmcf-store` could not be deleted ("the audit log cannot record the deletion"), and Mojo Miracle could not apply a repair that needs your own yes. Without an entry, though the action itself ran, stayed: a board's clock set by a tool or a deploy with your standing yes, a board's host key confirmed by its fingerprint, the checks of a build's runtime layer, and starts, stops and reports of a harness run. All of them are recorded now, and a refused entry is written to the framework's log as an error.
- `2026-12-22 21:08 UTC` · `v3.4.0` **The weekly dependency update can take uv forward** ([decision](docs/DESIGN.md#tests-ci-and-the-windows-hazards), [contributing](CONTRIBUTING.md)): CI read uv at a version written into the workflow and the dev container installed a named uv, so every update run that brought a newer uv failed on the check that all three use one uv, and the run may not change a workflow. CI now reads the uv version from `uv.lock`, the dev container installs uv hash-checked from `requirements-resolve.txt`.
- `2026-12-22 19:01 UTC` · `v3.4.0` **The weekly dependency update runs its tests as CI does, so it can open its pull request again** ([decisions on tests and CI](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `deps-update.yml` ran the suite serially, and since 2026-11-24 its test jobs reached their limits of 60 and 90 minutes and were cancelled; since 2026-11-17 no run had opened its pull request. It now runs the suite on every core (`-n auto`) with the same limits and environment as `ci.yml`, and with `fail-fast: false`, so one failing job no longer cancels the others and a run shows every failure an update brings. A test compares both workflows.
- `2026-12-22 07:11 UTC` · `v3.4.0` **The framework's container image starts its `llm-cli` again** ([Container setup](docs/Container_Setup.md#2-build-the-image)): `install.sh` lets only the group `llmcf` read and run the shared installation in `/opt/llm-cross-compiler-framework`, and it puts the container user `lcf` into that group, but the image started as `USER uid:gid`. With an explicit group Docker sets no further groups, so `lcf` ran without `llmcf` and every `llm-cli` stopped with "Permission denied" (the build itself checks as root and passed). The image now starts as the user id alone: the primary group comes from the user's entry as before, and `llmcf` applies too. The workflow's smoke test checks that the container user is in `llmcf`, and a test keeps `USER` without a group.
- `2026-12-12 15:41 UTC` · `v3.4.0` **The framework's own code reads without a ty finding: `orchestrator`, `scripts` and `targets` are at 0** ([decision](docs/DESIGN.md#decision-round-140)): the last 205 findings outside the tests are fixed where they are. Where a value could be missing, the code now says so instead of failing on None: a kind of a board's stored data without an English word is named by its own key instead of failing the sentence (`board_move.kind_words`), a build removed between the check and the write of Ditto's Docker-mode record is the store's own error, the healing tool without a build service is refused as not supported, the benchmark and the deep-ingest notice without loaded settings say why, a recipe from a build that recorded no target says so, the token count of `model_check` without llama-completion's count line gives a reason, a board's SSH settings line the pattern does not read is still listed, `transport.available()` answers before paramiko was looked up, an image archive part that is no file is refused, and a deleted agent entry is refused when its key is set. Closed words are types the code shares: the model input formats (`schemas/targets.InputFormat`, which the module template now imports instead of a second list), an upstream item's kind (`github_upstream.ItemKind`), a web search hit's origin and a search way's status (`HitOrigin`, `WayStatus`, the origins tuple taken from them), the deletion modes and the accepting channel (`DeletionMode`, `AcceptingActor`, one `MODES` for the deletion and the module deletion), a profile's architecture (`ProfileArch`), and the speech engines' run arguments (`announce.RunExtra`). Two loaders of the `scripts` folder are one (`utils/script_modules.script_module`), the three readers of a target's `target.yml` in the module flags are one, and a next step's target path is read through `next_steps.target_path`. The pairing functions return the `PairOutcome` they always returned. Every schema is unchanged; the tests' own findings are the next stage before ty joins the lint job.
- `2026-12-12 00:59 UTC` · `v3.4.0` **A second Hugging Face download right after the first is no longer refused as running** ([decision](docs/DESIGN.md#decision-round-144)): the limit of one download at a time counted the job's thread, which still keeps the job's record after the download ended; it counts the download's work itself now.
- `2026-12-10 04:57 UTC` · `v3.4.0` **The balance readers, the knowledge tools, the GUI tool, the framework prompts and the preload lock read without a ty finding, and the log reads what a record may lack only when it is there** ([decision](docs/DESIGN.md#decision-round-140)): a balance read from a provider's answer is read once into a name before it is shown. A knowledge source's kind and its trust are the named `SourceKind` and `Trust` (`schemas/knowledge_kinds.py`, in the bottom layer) the knowledge base's rule, the sources list and the AI tools share; a pack's trust level reaches a hit through one table, any other word is "unknown"; a project's part is the named `Part` of the project manifest; what the archive did with an offer is the named `RecordOutcome`, and `propose_claim` answers through one table which outcome it reports, a claim that stored nothing being the error it already was. The GUI tool reads the form of `fill_form` and the window of `show_window` through one check each, with the refusal its input check already gave, and moving through a wizard without pages is refused instead of failing on None. A framework prompt about a target or a build says the build service is not available instead of failing on None. The log reads an exception's type and a record's measured time only when they are there, and exports from the file of the framework's log handler only when it has one. The preload lock refuses a glibc that is no 2.NN where it reads it, and a module beside it that cannot be loaded. Every schema is unchanged.
- `2026-12-10 02:55 UTC` · `v3.4.0` **The memory estimate, the archive, the board session, the board's operations, the version pins and the pinned HTTP connections read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): a model's shape gives the per-tensor estimate and the KV cache their dimensions through one check each (`Dense`, `KvDims`), and an estimate whose need or memory is not known is a fit of "unknown". The archive's ground and a claim's value type are the named `Ground` and `ValueType` of `schemas/archive.py`; `check()` turns an offered candidate into the `Checked` one the archive stores, and a stored point's ground and confirmer are read only as one of their named words. A board session reads its transport through one check: a step on a session that is not logged in, or no longer, is the failure `not_connected` instead of an error on None, and a script that is no operation reaches no gated board. The board's root helper renders its unit from named sentinel values, a board without the framework's signer gets no self-test signature to sign, and the key's status words are read as name and value. The version pins compare the catalogue's versions, already checked, through `version_key`. The pinned HTTP connections tell the checker that their mixin only ever joins urllib3's connections; where urllib3's own declarations reject its connection and pool classes, the line says so. Every schema is unchanged.
- `2026-12-10 02:01 UTC` · `v3.4.0` **The hardware probe, the MCP server, the build recipe, the runtime catalogue, the community packs and the credential vault read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the probe asks Windows only on Windows, reads an enum key's values through one helper and checks pairing content as an object before it reads it (both copies of `hardware_probe.py` stay byte-identical). The MCP server keeps the facts it has about an error (the call is already audited, the session's token ended) in two weak sets beside the errors instead of as attributes on the SDK's exceptions, ends a closed session's builds only through a build service that has them, and declares on its server the open questions and the event publisher; the three functions whose signature it builds keep `__signature__`, which `inspect.signature` reads, with `# ty: ignore` and the reason. The build recipe and the catalogue compare versions they already checked through `version_key`, which names a value that is no version; a CMake version that cannot be read and a profile's `LIBC_VERSION` that is no version are named instead of failing on None. The community maintainer reads gh and git through one check each and refuses to merge a contribution without a pull request; an index entry and a revocation are validated from their words; installing never records a revoked pack; uninstalling a pack without the knowledge base says its excerpts stay. The credential vault reads its key provider through one check. A key of the probe schema reads its pattern and limits through one check each. Every schema is unchanged.
- `2026-12-09 23:47 UTC` · `v3.4.0` **The knowledge base, the deploy, Ditto's runtime mode, the network rule and the build service read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the knowledge store's base class names every method its two backends implement (`records_where`, `retrieve`, `query`, `payloads` and the rest), and a point may be written without a keyword vector, as both backends already took it; an idle timer that would run without its function says so; a fastembed model gets its name from the common base, and where it loads from is one typed set of fastembed's arguments; a deep crawl's message is added to, not changed in place. A deploy reads its board session through one check, and its result before the session opened says nothing was sent; packaging without a framework says Docker is not there instead of failing on None. Ditto's runtime mode reads the image of a Docker mode it found through one check, compares C library versions through one key, and names a failed build's log only when the build ran. The VPN check builds its verdict in one place. The Debian preload's stanzas are typed, and a signature with an unknown hash is refused before it is hashed. A build's end reason is the named `EndReason` (`schemas/end_reasons.py`, in the bottom layer) its record, its status and the job schema share; the program that runs another process's build is `StartedIn`; the refusals' blocker, lines and question are declared on `BuildServiceError`; a client's fix proposal is validated from its words. Every schema is unchanged.
- `2026-12-09 22:49 UTC` · `v3.4.0` **The build engine, the build orchestrator, the local runtime and the bundle generator read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the build engine reads its container engine through one check (`BuildEngine._docker`), so a build step without Docker or Podman stops with that reason instead of an `AttributeError` on None; an importance-matrix job without a calibration text says so instead of handing the container an empty path; a recipe build compares its target with the recipe it was given; a job's type may be None, the target's default, as the engine already took it; a continued build without its kept configuration and a healing step without a healing manager name the fault; the request's mappings are handed on as copies by one helper. The local runtime reads its state and manifest files only when they are JSON objects, builds from source only with a pinned source, verifies a model only with its pinned size and sha256, and sets up the Windows job object only on Windows. In the bundle blocks a file's role and mode, a block's trust and a harness's exit-code outcome are each one named `Literal` (`FileRole`, `FileMode`, `FileSource`, `BlockTrust`, `HarnessOutcome`) the manifest, the blocks and the generator share, the tuples read from them; a harness part is validated from its record on disk; a harness run reads its harness through one check (`harness_part`). Every schema is unchanged.
- `2026-12-09 20:53 UTC` · `v3.4.0` **The AI providers, the error box, the main window, the community hub, the module editor and the MCP server window read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the OpenAI and OpenAI-compatible clients are built with their arguments named (no `**` of a mixed dict; no HTTP client given is the SDK's own, as before); a stop reason of every provider is the typed `StopReason`; a paused Anthropic answer without its native turn and a JSON repair without an output model name the fault instead of ending in an `AttributeError`; the AI settings read the three memory-budget values one by one (a test checks they are exactly the ones `_CACHE_FIELDS` lists). The community hub and its export dialog read the community manager through one check, so a worker that finds none says so; the next-step part of the error box is a widget class of its own (its lines, heading and step row), and its details toggle and copy note act only where the box has details; the F1 check reads key events only; the MCP HTTP server starts with its process flags named (0 outside Windows), and the console check of Windows runs only there; the main window offers the storage choice only for a real start error, checks the tool registry and the approval notice before it reads them, posts proposal notices only with the chat window open, and answers a healing approval with "no longer pending" when no orchestrator is running; the module editor reads the shown module through one check and keeps a local value only for an open module's target; a pack manifest is validated from the caller's words (`model_validate`, the same refusals). Every schema is unchanged.
- `2026-12-09 18:33 UTC` · `v3.4.0` **A worker's result signal has a name of its own, and a community pack's decryption reads without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): thirteen workers of the build tab, the Deployment tab and the Hugging Face browser declared their result signal as `finished`, which hid `QThread.finished`, the end of the thread itself, so anything connected to `worker.finished` got the result with other arguments instead; each result signal is now named for what it reports (`scanned`, `answered`, `recommended`, `deployed`, `packaged`, `ended`, `found`, `listed`, `downloaded`, `taken_over`, `removed`), the agent chat's bridge says `ended` too, and no old name is left. `tests/test_qt_signal_names.py` now also fails a class that declares a signal again under a Qt signal's name. The decryption of a community pack checks the passphrase or the key before age runs and opens the payload in one place (`_opened`), with the same messages as before; pyrage's types come from `pyrage-stubs`, new in the dev group as a range up to the next major like every other dependency, locked at 1.4.0, pyrage's own version.
- `2026-12-09 16:54 UTC` · `v3.4.0` **The build tab, the build form, the target wizard and the AI dialogs read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the text field of an editable combo box is read through `gui/plain.editable_field`, which names a box that is not editable instead of handing back `None` (twelve places in eight windows); the MCP token list (`TokenListMixin`) declares its tool registry and the window it belongs to, and shows its questions and messages over that window; "Folders the AI may use" and `llm-cli tools folders add`/`remove` take the store of added folders from `LocalFiles.folder_store()`, which refuses in plain words where there is no per-user folder instead of failing on a missing store; the build form's field reads and writes its input by the input's own type, and the formats form reads its tabs as format tabs; the target wizard's proposal of formats and of dependencies reads the probe file when the person clicks, so a probe chosen while the AI works is not the one it reads; the build tab keeps the running scan in one declared attribute and configures an SSH scan before it is stored there.
- `2026-12-09 14:55 UTC` · `v3.4.0` **A chat feed row's closed words are types, so ty reads the feed without a finding** ([decision](docs/DESIGN.md#decision-round-140)): the kind of a row, its sender role, the origin of a parameter, the kind of its AI text, an AI's answer, its level and where it was asked are each one named `Literal` in `Core/chat_feed` (`FeedKind`, `SenderRole`, `ParamOrigin`, `AiTextKind`, `FeedAnswer`, `FeedLevel`, `AskedIn`); the row model, `FeedRows.entry()`, `activity_entry()`, `write()`, the activity rows, the chat panel and the agent chat's notices take them, so a misspelt word is a finding before it is a refused row; `FEED_KINDS` is read from `FeedKind` instead of being a second list; the kind of a warning (`CallWarning.kind`) is a `WarningKind`; a row that has no id after its insert is a database error, which the store reports as a failed write, instead of a `TypeError`. Every schema is unchanged.
- `2026-12-09 13:04 UTC` · `v3.4.0` **The chat panel reads without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): building a row of the chat feed and writing it are two classes now: `Core/chat_feed.FeedRows` builds a row (redacted, cleaned, marked by origin) and `FeedWriter`, a `FeedRows` with a store, writes it; the chat panel without a feed and the activity rows of a process without one build with `FeedRows` instead of a writer handed `None` as its store, and Ditto's earlier chat is taken in through `RowSink`, which the feed and the panel's stand-in both are; the program of a row is one `Literal` (`FeedProgram`, read with `feed_program_of`). Every bubble of a feed row derives from `FeedBubble`, whose entry is never `None` (only the waiting question is built without a row), and `register_bubble` takes only such a class; the feed view groups routine decisions from the bubbles themselves; a row of the feed holds a bubble or the separator and names the mistake when it is given neither. The note what was put back in an answer reads the typed counts (`FilterReport.restored()`); `as_data()` stays as what the tests read. The panel no longer asks a missing tool registry for a title, and a clear touches the feed only when there is one.
- `2026-12-09 11:06 UTC` · `v3.4.0` **The AI services' errors and the board windows read without a ty finding** ([decision](docs/DESIGN.md#decision-round-140)): the harness window took the file opener and the password form of an encrypted bundle from the bundle window's class; both now live in the base the board windows share (`gui/boards_window.BoardSteps`), and the base names what each window brings (its framework, language, busy line, cancel button and output); the harness window writes the lines of a take-in (executable bits derived from the content, how much of a disk image was read) in the window's language like every other line of it; in the bundle window a typed value or a chosen file whose table row has no first cell yet is left alone instead of ending in an `AttributeError`, and the block catalogue is read only once it is loaded; the key of a running local server stays a wrapped secret from its read to the credential, instead of being plain text in between; the values an AI service's error and a sign-in message carry are `TypedDict`s (`llm/errors`, `llm/auth/errors.MessageValues`, `CauseValues`), so a misspelt value is a finding instead of a missing placeholder; the steps of the board window that need a chosen board return at once without one, instead of carrying `None` on.
- `2026-12-09 08:15 UTC` · `v3.4.0` **The tool registry's contracts are types, so ty reads the tools without a finding** ([decision](docs/DESIGN.md#decision-round-140)): a tool's spec is generic over its input and output models (`ToolSpec[In, Out]`), so its `prepare`, `discard`, `notes`, `summary` and `reads` are checked against the tool's own models; a job's refusal is a `JobRefusal` with its reason code and external text as fields, instead of attributes added to a `ValueError` (four tools); the job kinds and states, the sections of `get_status`, the width and place of a standing approval, the licence and token-access states of a Hugging Face model and the result of a cannot-report are each one `Literal` type that the schemas and the checks share (every output schema unchanged); options several tools or results share are `TypedDict`s (the board tools, a measurement's limits, a step's facts, the build quota, a call's confirmation in the audit log, a listed local file); the repeat guard keeps its failures as a dataclass; the policy and the audit log take any `PolicySubject` (a tool, or a resource or prompt read as one). Two things now behave as intended: the ACP client answers MCP over ACP (`mcp/connect`, `mcp/disconnect`, `mcp/message`) itself with `method_not_found` and a notice to the person, like the file system and the terminal (a test checks it has every method of the SDK's `Client`); a local folder that vanishes while a file in it is resolved is refused as missing instead of being pinned without its identity.
- `2026-12-09 06:15 UTC` · `v3.4.0` **The command line states what it relies on, so ty reads it without a finding** ([decision](docs/DESIGN.md#decision-round-140)): after `require_framework()` a command reads the booted framework as `ctx.manager`, which is never `None` (before that it names the mistake); `llm-cli launcher install` no longer ends in an `AttributeError` when the start entry it reports is not listed; a board step that failed without an underlying error shows its own sentence instead of `None`; `llm-cli models take-over` says so when the framework has no model manager; `build start` checks again that a target is named before it resolves one; the confirm callbacks of the terminal, the window and an editor carry their channel through `tools/confirm_channel.asks_through` (the registry reads it with `channel_of`); the gating mode and the licence class of a Hugging Face model are one type each (`Core/hf_kinds.py`), used by the look-up, the model archive and the build tools (every output schema unchanged); `--optimization` is tested to offer exactly the levels the schema knows; the source bundle's manifest is a `TypedDict`; an agent host is any object with the three methods (`acp_client.Host`).
- `2026-12-09 03:05 UTC` · `v3.4.0` **No GUI class hides a method of its Qt base any more** ([decision](docs/DESIGN.md#decision-round-140)): Qt calls some of these methods itself, and an attribute of the same name made them something else for every caller. `QObject.thread()` was hidden by the worker thread of the command dialog and the host-key check (now `worker_thread`); `QObject.event()`, which Qt calls for every event an object gets, by the signals of Ditto's agent bridge and the deployment worker (now `agent_event`, `deploy_event`); `QDialog.result()` by the outcome of the command dialog, the export dialog, the expert dialog, the vendor files dialog and the model comparison (now `run_result`, `export_result`, `expert_result`, `lbl_result`, `report`); `QWidget.window()` by the window key of Ditto's switch box (now `window_key`). The test that already kept Qt's signals free (`tests/test_qt_signal_names.py`) now reads every GUI class for Qt's methods too, also for names a class sets in its own body. The `--debug-http` log handler refuses another stream with a clear message instead of an `AttributeError` from the property; the context managers are typed as generators; the lowest log level comes from `logging.getLevelNamesMapping()` instead of the deprecated name lookup; a test's assertion that checked a string literal (always true) now checks only what it means to; ty reads the code for Python 3.11, the oldest version the framework supports.
- `2026-12-08 00:45 UTC` · `v3.4.0` **What the type checker ty found as a fault is fixed at its root, first step** ([decision](docs/DESIGN.md#decision-round-140)): ty 1.2.0 reads every file of `orchestrator`, `scripts`, `tests` and `targets`; this step fixes its findings that are faults or can become ones. A dialog's accepted entry no longer hides Qt's `accepted` signal (`ClaimQuestionDialog`, `ExpertDialog`: now `accepted_entry`; a test reads every GUI class for it). The evaluation's stand-in for the build service takes every parameter of the real one, so a call with `for_person` or `dataset_sha256` no longer ends in a `TypeError` (a test compares the signatures). The keyring's legacy copy can no longer ask for the name `None`; the credential helper, the MCP long poll, the embedding fetch, the OpenSSH session, a resource without a read tool and a form field without a setter check the value before they call it; a probe without the NPU fields, a stage line without its band and a knowledge pack that is no list end without a crash. A field read from a file the framework does not control (31 places, `record.get(k) if isinstance(record.get(k), dict) else {}`) now goes through `utils/fields.list_field` and `dict_field`: read once, and empty when it is missing or of another type. Return types and defaults that said something else than the code (`Optional` defaults, the auth errors, the dependency inventory as a `TypedDict`) say what the code does; `compression.zstd` is imported behind a check of the Python version, `pyrage` as `community_pack` imports it.
- `2026-12-07 18:50 UTC` · `v3.4.0` **The board installer's tests no longer start a fake program while another test writes one**: in a full run one test reported that the fake `systemctl` could not run; with the tests on several threads, a process started by one test can hold a script another test is just writing open for writing, and Linux then refuses to run it ("Text file busy"). Writing a test file and starting a process now take turns; the tests still run side by side. The installer itself is unchanged.
- `2026-12-07 16:52 UTC` · `v3.4.0` **The weekly dependency update writes the generated manifest of the dependencies too** ([contributing](CONTRIBUTING.md#2-dependencies), [design](docs/DESIGN.md#installer-platforms-and-dependencies)): every update changes `uv.lock`, but `configs/project_dependencies.yml`, the list Ditto looks projects up in, stayed as it was, so the run's tests failed and it never opened its pull request. After the exports it now runs `scripts/dependency_manifest.py` (PyYAML installed hash-pinned from the new export; the registries are asked for the facts of new entries only), checks the result and carries the file into the audit, the tests and the pull request. Everywhere else the script still runs only on request ([decision](docs/DESIGN.md#decision-round-139)).
- `2026-12-07 01:24 UTC` · `v3.4.0` **The weekly dependency update runs through again**: a test built an `openai.APIConnectionError` with a stand-in for the request, which newer openai releases read more of (its headers), so the update run failed since 2026-11-17 and never opened its pull request. The test now gives it a real request of the SDK's HTTP library.
- `2026-12-05 06:45 UTC` · `v3.4.0` **The Windows test job runs on every core** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): it ran the whole suite in one process, which had grown from about 55 to about 90 minutes, and a run was cancelled at its 90-minute limit with 99% done. It now runs with pytest-xdist on every core of the runner, like the Linux jobs and a local run.
- `2026-12-04 18:30 UTC` · `v3.4.0` **The module wizard checks a format's largest model once per change** ([Features](docs/Features.md#hardware-probe-and-new-targets)): a typed change of the formats waits for a pause before its check; a check started directly (or after **Probe This Computer...**) left that wait running, so the same check ran a second time and replaced a line already shown. A direct check now answers the waiting change too.
- `2026-11-29 03:53 UTC` · `v3.4.0` **Every question of the command line checks the same way whether you can answer it** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `llm-cli` had two definitions of this check (the second replaced the first) and a dozen commands that asked standard input themselves; one of them stopped with an error instead of asking nothing when standard input was closed. Now every question goes through the one check: a terminal on standard input, and none when it is gone, closed or replaced.
- `2026-11-28 00:28 UTC` · `v3.4.0` **The history's secret scan fits its time again** ([CONTRIBUTING](CONTRIBUTING.md#5-lint-and-security-checks)): `scripts/secret_scan.py --history` checked every line of every version of a file anew; the design and feature documents, over a megabyte each, are hundreds of versions that share most of their lines, and the CI's scan ran into its 10-minute limit. Each line is now checked once per scan (the same findings at every place), about six times faster.
- `2026-11-27 21:39 UTC` · `v3.4.0` **The levels per part are kept, and the GUI takes what another program saved** ([CLI](docs/CLI_Usage.md#logs)): `llm-cli logs level` and the Framework Log window's row now write `log_levels` to `config.yml` (it was set for the running program only and lost at its next start). A running GUI takes the settings an AI app changed through `update_settings` in another program as soon as its activity row arrives, and File > Settings... and Help > Framework Log... read `config.yml` again when they open, so a change made with `llm-cli` shows there without a restart.
- `2026-11-27 19:27 UTC` · `v3.4.0` **Code that only tests called is wired where the design puts it** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): a build's record now carries how it ended (reason, exit status and stage), as `build_info.json` does; the Ditto console looks at once when you open it instead of after its poll interval; moving your credentials to the system keyring checks the keyring again, so unlocking it first is enough without a restart, and after leaving a passphrase or a credential helper its keys are forgotten in the running program too.
- `2026-11-24 18:40 UTC` · `v3.4.0` **`module create --formats` takes a proposal saved with `module propose-values --json`** ([CLI](docs/CLI_Usage.md#module-propose-values)): the file was refused (its fields `id`, `complete` and `proposed` were read as values of a format); now each proposed format is taken as its values, by the one reader of formats the wizard and the tools use too. The YAML of `--out FILE` is read as before. 3 new tests (`tests/test_saved_format_proposal.py`).
- `2026-11-23 11:00 UTC` · `v3.4.0` **README and Features checked against the roadmap: what has not run on real hardware yet now says so** ([Features](docs/Features.md#the-board-bundle), [README](README.md#generic-arm64-cpu-raspberry-pi-orange-pi-banana-pi)): the roadmap lists what is planned; the documents were checked against it, and five places read as if the thing were proven. The board bundle (its installer, the root helper, the gateway, the engines) and the vision engine `llmcf-detect` on a Rockchip NPU are built and tested against fake SSH channels, simulated boards and a simulated NPU, and have not run on a real board; the camera and video paths and the other kinds of vision models are planned, and the block proposal's routes for them are declarations only. The generic ARM64 target's profiles (Raspberry Pi 4 and 5, the Zero 2 W, the Allwinner and Amlogic boards) are built from the chips' data and tested in the framework's tests, with no measured tokens per second yet. The agents of the ACP chat are tested with a stand-in agent; a run with a real third-party agent is planned. Pairing a board has run only against simulated boards. Each of these places now carries a status line that names the planned part and points to the roadmap. The sections on the self-built runtime's GPU builds, the community zoo, the uninstallers and "what comes next" already said what is planned and were left as they were.
- `2026-11-23 09:30 UTC` · `v3.4.0` **The documents say what the code delivers: the privacy filter, the scrub, the wizard's new parts, and a wrong promise about a removed private value** ([Features](docs/Features.md#privacy-filter-for-cloud-providers), [Module Developer Guide](docs/Module_Developer_Guide.md#310-values-private-to-this-computer-stay-out-of-the-module), [README](README.md)): the privacy filter's text said a secret is "never restored"; since the placeholders it is put back in the answer text you read (and only there), and the text now also describes the filter notice and its marks. The scrub's text named `<ip>` and `<user>` for every file; the files of a target, recipe or block pack get `ip-removed`, `user-removed` and the other words. The module wizard's documents did not mention the private local layer (`modules_env`, `module local`), `module delete`, the dependency list (`module deps`, `--dependencies`, `module propose-dependencies`, the vendor store) at all; they do now, in the Module Developer Guide (sections 3.10 to 3.12), the Features list and the README, and each part that is still only planned (the credential by name for a tool, the filter marks in a tool's confirmation, Deep Ingest's facts of requirements, Mojo's and Miracle's repairs of a missing dependency, the Orange Pi 6) says so. The command's help, the window's question and two documents promised that a module still holding `${LOCAL_NAME}` of a removed value "gets an empty variable"; the stage modules run with `set -u`, so the stage stops there with "unbound variable", which is what they say now.
- `2026-11-13 01:40 UTC` · `v3.4.0` **A model folder written by `hf download --local-dir` builds, and an input the stage account cannot read is named** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): the download tool's bookkeeping in `.cache/huggingface/` (a file of it readable only by its owner) was mounted with the model, and the stage account's input check refused the whole model folder without naming the file. The bookkeeping now stays out of the model's mount (the folder is bound entry by entry without it; nothing of the model is left out), and the check names the first entry it cannot read or open, relative to the input (`input-model/sub/file`), in the build log.
- `2026-11-13 01:40 UTC` · `v3.4.0` **A framework update that changes the runtime layer no longer stops every build** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): the layer the earlier version assembled was refused as changed until Mojo Miracle restored it. Every assembly now writes an assembly record beside the layer (protected like it), and the shipped copy carries the history of its manifests; a layer that matches its record byte for byte, with the toolbox's tools and a manifest the history knows under the record's version, gets the verdict `earlier` and is assembled again by the next build, shown as a build warning and audited (`reassembled`). A layer changed by hand, an unknown manifest, or a missing or unprotected record stays refused as before. A layer assembled before records were kept is refused once more; the first build that finds a layer intact writes its record.
- `2026-11-13 01:02 UTC` · `v3.4.0` **A module made by the module wizard, built for real in its build image: offline builds of target images and the F16 step of every first build work again** ([design](docs/DESIGN.md#targets-hardware-and-templates)): a module made by `llm-cli module create` from a Raspberry Pi 4 probe had its build image built in offline mode from the build's preload, converted SmolLM2-135M-Instruct, quantized it to Q4_K_M (105 MB), made the board package with llama-cli and llama-server for aarch64 and was marked tested. Two faults stopped it and are fixed: the verified llama.cpp copy staged into the build context lost its executable bits, so the Dockerfile's check (`git status` must be clean) refused every offline build of a target image (`build_image.stage_llama_copy` keeps the bit); and the folder of the build's own F16 intermediate (`work/f16`) was not one the stage account may write, so the convert stage of a model's first build failed with "Permission denied" (`stage_user.sh` makes it writable like the work folder's others, and a root host gives it the work folder's owner). Found and planned in the roadmap: the runtime layer's tools in the build's preload, a framework update that changes the runtime layer, and a model folder written by `hf download --local-dir`.
- `2026-11-12 05:51 UTC` · `v3.4.0` **A build and a model archive leave out what training left in a repository** ([design](docs/DESIGN.md#hugging-face)): TensorBoard logs (`runs/`, `events.out.tfevents.*`), `trainer_state.json` and saved checkpoints (`checkpoint-*/`) are no longer staged or archived; no conversion reads them. SmolLM2-135M-Instruct's archive carried such logs.
- `2026-11-12 04:44 UTC` · `v3.4.0` **A build preload's distribution packages are taken in on Windows too** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): gpg reads a `--keyring` name without a forward slash as a file in its home folder, and a Windows path has only backslashes, so the gpgv that Git for Windows brings checked against a keyring that was not there and refused every preload. gpgv now runs in its own home folder (`--homedir .`) and gets every file by its bare name, so no drive letter reaches it at all (that gpgv reads `C:/...` as a URL and a `--homedir C:/...` as a folder below the current one), and a refusal names gpgv's own reason.
- `2026-11-11 18:53 UTC` · `v3.4.0` **The Linux test jobs no longer fail when GitHub's runners cannot reach `*.ubuntu.com`** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): `scripts/ci_qt_libraries.sh` installs only the Qt libraries the runner image lacks, from the runner's own sources first and then from official Ubuntu mirrors on other hosts, checked by apt against the same Ubuntu archive keyring. The runners had lost the DNS of `*.ubuntu.com` for hours, and every Linux test job failed in its setup. Also on Windows, a process started with pipes but without a console window (a CI runner, a service) no longer counts as one started by pythonw.exe: it never gets a native message box nobody can close, and its children keep their console handling. The Linux test jobs now run the suite on every core (serially they had grown past 45 minutes and were cancelled at their limit although every test passed), and a test report GitHub cannot take no longer fails a job.
- `2026-11-10 20:47 UTC` · `v3.4.0` **The convert stage's comment on the importance matrix file says what the pinned llama.cpp does**: `llama-imatrix -o imatrix.dat` writes the GGUF imatrix format (with a warning about the name), not the legacy one; `llama-quantize --imatrix` reads it, so builds were not affected. Changed in the template and the Rockchip and ARM64 targets alike.
- `2026-11-10 18:57 UTC` · `v3.4.0` **A preload made with `preload.ps1` on Windows is accepted**: the script carries each file in a PowerShell here-string, which leaves out the last line break, so `sources.json` lost its final newline and a build's preload was refused as "not the recipe the manifest names"; every part is now written back byte for byte, in the installer's and in the build's script. The build preload's tests also write the recipe as exact bytes, which Windows had turned into CRLF.
- `2026-11-10 17:56 UTC` · `v3.4.0` **The test that parses `preload.ps1` with PowerShell works**: it passed `[ref]` a variable that did not exist yet, which PowerShell refuses, so the runners that have PowerShell failed it before the file was parsed.
- `2026-11-10 17:08 UTC` · `v3.4.0` **Two tests that failed only in CI**: the shared-installation test runs the CLI with UTF-8 output (it dropped every `PYTHON*` variable, so Windows' code page could not print the CLI's marks), and the GUI bridge test waits until the second window both runs and has stopped waiting, which happen a moment apart.
- `2026-11-10 15:21 UTC` · `v3.4.0` **The build test record's tests run on Windows and without the GUI extra**: the check that the record is private by its POSIX mode runs only where files have POSIX modes, and the Builder test takes the Qt application fixture, so it is skipped in an install without PySide6.
- `2026-11-10 14:24 UTC` · `v3.4.0` **A bare `pytest` collects only `tests/`** (`testpaths` in `pyproject.toml`): CI runs pytest without a path, and it collected the framework module `orchestrator/Core/module_test.py` as a test file (its name matches pytest's pattern), imported it from its own folder and so read `orchestrator` as `orchestrator/Core/orchestrator.py`; every test that imported the framework afterwards failed to load.
- `2026-11-10 11:21 UTC` · `v3.4.0` **The template's config stage no longer sets `GGML_NEON` or `GGML_FP16`** ([guide](docs/Module_Developer_Guide.md#6-the-build-stages)): llama.cpp has neither option at the pin (NEON is the ARMv8-A baseline, FP16 a tag of `GGML_CPU_ARM_ARCH`), so CMake ignored them. A test checks every `-DGGML_*`/`-DLLAMA_*` a stage module sets against llama.cpp's option list at the pin (`tests/fixtures/llama_cpp_cmake_options.txt`).
- `2026-11-10 10:49 UTC` · `v3.4.0` **A target made by the module wizard, `llm-cli module create` or an AI is found by the probe it was made from** ([design](docs/DESIGN.md#targets-hardware-and-templates)): its board is the probe's SoC (with the probe's board name as label) instead of the module name; every generated target is marked untested until a run on its board proves it, not only an AI's; `list_targets` and the build plan give it the same trust (`own`, `ai-generated`); its build image gets GCC for the module's system, which the board package's cross build needs; the wizard's texts are English and German, its summary is plain text, and its flags page says the cross build uses the flags. The wizard's import proposes the module name from the probe's board (else its SoC or CPU, unique among your targets) instead of "Generic_Target", the SDK from the current probe schema, and no flags (the build recipe plans them from the board's probe; it proposed `-DGGML_NEON=ON`, which is no llama.cpp option); it no longer adds cross-compiler packages. Texts that called the flags "never applied" now say what is true: the config stage uses them for the board package's cross build, where the plan from the board's probe wins, and the `runtime:` block keeps them as a record. `llm-cli module create` takes every value of the wizard as an option (`--description`, `--base-image`, `--packages`, `--cpu-flags`, `--cmake-flags`, `--setup-commands`, `--quantization-logic`, `--knowledge-root`), stores `--probe` in the probe store as the wizard does and proposes name, architecture and SDK from it ([CLI](docs/CLI_Usage.md#module-create)).
- `2026-11-10 02:44 UTC` · `v3.4.0` **The vision engine's end-to-end test no longer downloads a Rust toolchain into a test's home**: without its programs from CI's Rust job it builds them only when the pinned toolchain is installed, and skips with that reason otherwise, as the tests of llmcf-install already did (the check is `missing_rust_toolchain` in `tests/conftest.py`, used by both). In CI's test jobs rustup had fetched the whole toolchain into the redirected home, which broke the run's disk budget.
- `2026-11-09 23:40 UTC` · `v3.4.0` **No AI sandbox paths in the handover files**: the review findings of 2026-10-10 named the working folder of an AI session (with its session id) nine times; they now say `<scratchpad>/`. The extended leak scan found them.
- `2026-11-09 21:59 UTC` · `v3.4.0` **The last CodeQL finding is resolved in the test** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): the paramiko trap in `tests/test_security_quick_fixes.py` passes the secret on unnamed, so the test proves the same and CodeQL no longer reads it as clear-text logging.
- `2026-11-09 21:16 UTC` · `v3.4.0` **CodeQL's findings are fixed in the code** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): a licence address now counts only on the licence's own site, compared as a parsed host (before, a host that only ended in the same letters, such as `notgnu.org`, or a Creative Commons name in another site's query counted); the pairing's IPv6 mDNS question is sent from a socket bound to this computer's link-local address on that link instead of all interfaces; the language-model client no longer keeps a hash of an API key to reuse adapters, it compares the key itself in constant time; the secrets manager's last log line that named the stored entry no longer does; the board tier "password" is named `TIER_PLAIN_LOGIN` in the code (its stored word stays `password`). Without a change of behaviour: modes that others may read or run come from `orchestrator/utils/modes.py`, built from the `stat` bits, and the tests' from `tests/file_modes.py`; the tests compare host names as parsed hosts (`tests/hosts.py`); a test HTTPS server allows TLS 1.2 and newer only; the Rust gateway tests escape what they show of a received text when they fail; `llmcf-pair` builds its counter nonce from the counter and writes its HKDF keys into the cipher's key type, with known-answer tests that pin keys and frames.
- `2026-11-09 08:01 UTC` · `v3.4.0` **A pending tool approval no longer vanishes for an instant on Windows**: while one window or the approval watcher replaced `tool_approvals.json`, another reading it got a sharing error, took the file as damaged and saw no approval for that moment. A reader now waits until the writer has replaced the file: the writer puts a done marker (`.tool_approvals.replacing`) next to the file right before the replace and removes it right after, and a reader waits while it is there, at most 2 seconds, without taking a lock and, as a fallback, tries again for a moment on Windows, as writing already did (`orchestrator/utils/atomic.py`, `read_text`).
- `2026-11-08 15:33 UTC` · `v3.4.0` **Two components with the same account get their units in one run** ([design](docs/DESIGN.md#deployment-to-boards)): with autostart on two components that run as the same account (the default `llmcf`), llmcf-install made the account for the first and then failed on the second (`useradd`: the account exists). The second now finds it made in the same run and goes on.
- `2026-11-08 01:20 UTC` · `v3.4.0` **The Windows installer runs again** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): `install.bat` stopped before it did anything, with and without administrator rights ("Invalid variable reference"), because one message wrote `$InstallDir:`, which PowerShell reads as a drive-qualified variable like `$env:`. It is now `${InstallDir}:`, and `tests/test_powershell_variable_refs.py` checks `install.bat` and every PowerShell script for a plain variable followed by a colon.

### Security
- `2026-12-29 10:08 UTC` · `v3.4.0` **The vision engine's HTTP library without the header injection (RUSTSEC-2026-0729)** ([security model](docs/DESIGN.md#security-model), [design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `tiny_http` up to 0.12.1 accepts line breaks in header values; `llmcf-detect` now uses 0.12.2, which refuses them. The engine was not open to it: the only header it sets itself is `Content-Type` with a fixed value, it passes no request header on, and only the board's gateway talks to it. The crate `log` leaves the tree with the update. cargo-deny in CI had reported the advisory.
- `2026-12-27 03:35 UTC` · `v3.4.0` **The credential vault uses AES-256-GCM, and each entry is bound to its name and its vault** ([design](docs/DESIGN.md#architecture-overview), [decision](docs/DESIGN.md#decision-round-161)): the vault's format is now version 3. Every API key, token and sign-in is encrypted with a 256-bit key and a new random nonce each time (before: Fernet, AES-128-CBC with HMAC-SHA256). An entry copied under another name or into another vault does not open, nor does a changed one. A key from your passphrase or credential helper is stretched with Argon2id (3 passes, 64 MiB of memory) in place of scrypt. The vault in the store service `llmcf-store` uses the same format. A vault of any other version is refused with its reason and never changed.
- `2026-12-22 20:24 UTC` · `v3.4.0` **The account balance keeps nothing derived from an API key, and a GitHub address is recognised by its host** ([decisions on secrets](docs/DESIGN.md#secrets-sign-in-and-accounts), [CodeQL](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): the kept balance was named after a short SHA-256 hash of the key; it is now named by the way and its address only, a state named by a key hash is dropped from the file, and another key in the same process reads the balance again at once. The project manifest and the generated dependency manifest take an address as a GitHub repository only when its host is github.com, no longer when "github.com/" appears anywhere in it. The tests compare host names as parsed hosts and unpack archives with the framework's checked `safe_extract_tar`. Every mode others may read, run or (for llmcf-store's socket, the group) connect to is a named mode (`orchestrator/utils/modes.py`, new `GROUP_CONNECT` 0660); the privacy filter's tests no longer name a typed secret `password`; `llmcf-install` names a file in the board account's home as `~/...` in its report, without the account's folder. This fixes all 32 open CodeQL findings without changing what the code does.
- `2026-12-22 10:52 UTC` · `v3.4.0` **pillow's `ImageMath` crash (GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940) is passed over only until pillow 13.1.0 is out** ([security model](docs/DESIGN.md#security-model), [decision](docs/DESIGN.md#decision-round-157)): every pillow up to 13.0.0 is affected and the fixed 13.1.0 is not released yet; pillow comes only through fastembed, and llmcf never calls `ImageMath`. pip-audit passes over a finding only as an entry of `[[tool.llmcf.audit-exception]]` in `pyproject.toml` and only while every pin of its package is below the entry's `fixed-in`; `scripts/fresh_deps.py` builds the arguments for CI, the scheduled update run and the installers' fresh resolve and says what it passes over. The exception ends with its fix: `security.yml` fails once 13.1.0 is on PyPI, and the tests fail once the lock pins it, so the newest pillow is taken and the entry removed. The installers' fresh resolve also no longer read an array of tables in `pyproject.toml` as dates of the cooldown's exceptions.
- `2026-12-09 04:05 UTC` · `v3.4.0` **The vision engine and the board programs are built with a serde that is still published**: crates.io withdrew (yanked) serde, serde_core and serde_derive 1.0.229, which `llmcf-detect` pins and serde_json brings into `llmcf-gateway`, `llmcf-install` and `llmcf-pair`; the pin and the lock file now hold 1.0.230, the version that replaces it, and `configs/project_dependencies.yml` lists it, so the build and the dependency check (`cargo-deny`) pass again. Nothing else changes.
- `2026-12-07 18:46 UTC` · `v3.4.0` **The board programs parse JSON with serde_json 1.0.157 (RUSTSEC-2026-0650)**: a crafted JSON value could get around serde_json's nesting limit of 128 and overflow the stack; the gateway, the vision engine, the board installer and the pairing helper read JSON from the network or from files with it. The exact pin of all four moves from 1.0.128 to 1.0.157, the first fixed version (it takes `zmij` in place of `ryu` for printing numbers, MIT, same author); fmt, clippy, the workspace tests and cargo-deny pass.
- `2026-12-07 01:24 UTC` · `v3.4.0` **filelock 4.3.2 fixes 30 known vulnerabilities of 4.2.9** ([contributing](CONTRIBUTING.md#2-dependencies)): pip-audit found 30 advisories in filelock 4.2.9 (two processes holding the same lock, a lock file another local account can remove or redirect, timeouts overrun), all fixed in 4.3.0. The cooldown exceptions for pypdf, filelock and openai had passed their dates but stayed in `pyproject.toml`, because the weekly update run that drops them failed on one test (below), so they held filelock back; they are dropped now and the lock takes filelock 4.3.2, the newest version past the 5-day cooldown. Nothing else in the lock changes.
- `2026-12-02 21:55 UTC` · `v3.4.0` **The gateway and the vision engine are built with a pin-project-lite that is still published**: crates.io withdrew (yanked) pin-project-lite 0.2.1 to 0.2.18, which tokio and hyper pulled into `llmcf-gateway` and `llmcf-detect`; the lock file now holds 0.2.19, so the build and the dependency check (`cargo-deny`) pass again. Nothing else changes.
- `2026-12-01 03:25 UTC` · `v3.4.0` **The board installer is built with a SHA-2 library that is still published**: crates.io withdrew (yanked) sha2 0.11.2, which ed25519-dalek 3.0.0 pulled into `llmcf-install`; the lock file now holds 0.11.3, the version that replaces it, so the build and the dependency check (`cargo-deny`) pass again. Nothing else changes.
- `2026-11-29 22:40 UTC` · `v3.4.0` **The board installer verifies signatures with the fixed curve library** ([design](docs/DESIGN.md#security-model)): RUSTSEC-2026-0620 concerns curve25519-dalek up to 5.0.0, only its AVX-512 backend. `llmcf-install` now uses ed25519-dalek 3.0.0 with curve25519-dalek 5.1.0, where it is fixed. `llmcf-pair` keeps curve25519-dalek 4.1.3 through spake2 0.4.0, which has no stable release on 5.x yet; that path is not affected (4.x selects AVX-512 only on a nightly compiler, and the framework builds with its pinned stable toolchain and no AVX-512 target feature), and cargo-deny's exception for it says so and goes when spake2 moves to 5.x.
- `2026-11-29 14:44 UTC` · `v3.4.0` **Who you are is checked in one place, and only you continue an interrupted build** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): whether a call is yours (the framework's window or the terminal) was decided by ten constants of their own and about twenty checks written out inline; now every check goes through one function that refuses everything else by default. The check of an interrupted build also let the actor of the framework's own window count as you, which only a deletion an AI asked for carries; continuing such a build, and its question to an AI, now count only your own answer, as the build's design said. Nothing else changes.
- `2026-11-28 02:40 UTC` · `v3.4.0` **The login to a board is bound to the host key checked just before it** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): a board session reads the board's host key over a connection of its own and checks it against the trusted key, the fingerprint you were shown and the board meant; the login is a second connection. The key of that logged-in connection must now be the same key; another one closes the login at once with the message of a changed host key, before any command runs. Over OpenSSH, which checks the key itself against the framework's known_hosts, nothing changes.
- `2026-11-13 12:07 UTC` · `v3.4.0` **No Soup Sieve before 4.0 anywhere: CVE-2026-126190 is gone from the lock, and pip-audit ignores nothing** ([design](docs/DESIGN.md#security-model), [contributing](CONTRIBUTING.md#2-dependencies)): `pyproject.toml` replaces every requirement on Soup Sieve with `soupsieve>=4.0 ; python_full_version >= '3.11.5'`, so `uv.lock`, `requirements.txt` and `requirements-gui.txt` pin only 4.0, and on Python before 3.11.5 (Debian 12 and Raspberry Pi OS bring 3.11.2; the minimum stays 3.11) Soup Sieve is not installed at all. Beautiful Soup needs it only for CSS selectors, which llmcf never runs; `find()` works without it, and its one warning about it is silenced by its exact text. The tested lock, the offline preload and the fresh resolve (which locks the same `pyproject.toml`, so the resolver keeps the rule) all follow; the fresh resolve on such a Python had always fallen back to the tested lock, because its pip-audit found 2.10. The installers' self-check allows in `pip check` only that one missing dependency, and only before 3.11.5. `security.yml` drops its ignored finding, and a test keeps the list of ignores empty and refuses a Soup Sieve before 4.0 in the lock or an export. Checked on CPython 3.11.3 (tested lock and fresh set installed as the installer does, self-check, the licence tests) and 3.11.18.
- `2026-11-13 02:07 UTC` · `v3.4.0` **llmcf never runs a CSS selector, so Soup Sieve's CVE-2026-126190 cannot reach it** ([design](docs/DESIGN.md#security-model)): a licence file's view on a fetched page is looked up with Beautiful Soup's `find()` instead of six CSS selectors, with the same results. The fixed Soup Sieve 4.0 needs Python 3.11.5, so the lock keeps 2.10 for older 3.11 (Debian 12 brings 3.11.2); pip-audit ignores this one finding with its reason, and a test refuses any CSS selector in framework code. Also the non-GUI test job runs on every core: serially it had grown past its limit of 30 minutes.
- `2026-11-10 13:06 UTC` · `v3.4.0` **A pending approval runs only on the yes to the question asked now, also when two looks or an older copy of the file meet** ([design](docs/DESIGN.md#components-and-decisions)): the process that holds a call waiting for your approval looks for your answer in a watch thread and when asked to look; two looks at the same moment could decide on a stale view. A look that had read an older copy of `tool_approvals.json` put back over the file (with your yes to an earlier question) while another look asked that question again could start the call on that yes, which you had not given to the question asked then; another order could ask the question again with facts already out of date. Now every asking gets a new random value that the holding process keeps in memory too, and the call starts, or the question is asked again, only through a compare-and-swap under the writers' lock: the file must still hold the record as the look read it, and the process must still ask what it asked when the look began. A stale view never starts anything; at worst you are asked once more. Readers still take no lock, so nothing waits longer on Windows.

## [3.3.0] - 2026-11-06

### Added
- `2026-11-06 19:06 UTC` · `v3.3.0` **Pairing during the hardware probe: a probe kit that pairs the board, without a network and without a fingerprint question** ([Features](docs/Features.md#hardware-probe-and-new-targets), [design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [CLI](docs/CLI_Usage.md#scan)): `llm-cli scan --kit FOLDER` (GUI: Builder tab > Scan / Import... > Make a Probe Kit for a Board...) writes the folder you carry to a board: the probes and, unless you switch it off (`--no-pair`, or untick the box), the framework's public key, its signer file and a one-time number valid for 24 hours. Run once with sudo on the board, the probe (3.4.0, `.py` and `.sh`) puts the framework's root-owned key line and signer files in place, as the pairing over a password login does, and writes the board's SSH host key fingerprints with the one-time number into its result; without sudo it says that pairing was skipped and the hardware data is complete. Importing the result (`scan --import`, Import from File) pins the board's host key and marks it paired: its first login asks no fingerprint question. A result of another framework, an expired or a used one is refused plainly and the hardware data is imported anyway; an old probe file stays readable. The pairing core (`complete_pairing`) is the one end of the short-code pairing too. AI tools only read how many kits wait and which boards were paired this way (`list_devices`). Pairing a Windows board is not there yet (its probe says so).
- `2026-11-06 18:56 UTC` · `v3.3.0` **Pairing a board by a code during the hardware probe, over a cable, a hotspot or the own network** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [CLI](docs/CLI_Usage.md#deploy-devices)): the probe run with sudo and `--pair-code` starts `llmcf-pair`, the framework's new static Rust program for boards, which shows an 8-digit code on the board's console and announces itself by mDNS on the local links for at most 10 minutes; `llm-cli deploy devices pair-code` and **Boards > Boards and Devices... > Pair by code...** find it, you type the code, and SPAKE2 proves both ends without the code or a password crossing the network (3 wrong codes end the window, no session outlasts it, only private and link-local peers). The board's SSH host keys are pinned without a host-key question, the framework's key line and signer files go to the board. Local links (cable without router, the computer's hotspot, the board as access point) are listed and labelled; `llmcf-pair` is built, checked static and released with the other tools; PyNaCl is a direct exact pin.
- `2026-11-06 18:23 UTC` · `v3.3.0` **Editors and agents: a setup guide, and Zed entries to copy** ([guide](docs/Editors_and_Agents.md), [design](docs/DESIGN.md#acp-agent-ditto-in-editors)): one guide for Android Studio, Zed and JetBrains IDEs covers the framework's MCP server in an editor's ACP agents, Ditto as the editor's agent, and the agents you pick in the framework's own window (Claude Agent, Codex, Gemini CLI or your own program: registry or own command, sign-in through the agent's own login, keys in the credential vault, offline mode, the checksum rule, what the agent sees), with a troubleshooting table of the framework's own messages; what no primary source confirms is marked as unconfirmed. `llm-cli mcp config` and **Security > AI App Connections (MCP)...** now also give Zed's `context_servers` entry, and `llm-cli acp config` and **File > Settings...** > **Ditto in editors** give a separate Zed `agent_servers` entry with `"type": "custom"` beside the JetBrains `acp.json` entry (`--json` still prints the JetBrains one), all from the same launch command as before. Every `llm-cli` line of the guide is checked against the real argument parser by the tests.
- `2026-11-02 07:58 UTC` · `v3.3.0` **ACP agents you pick: Claude Agent, Codex, Gemini CLI or your own program, with the framework's tools** ([Features](docs/Features.md#acp-agents-you-pick), [design](docs/DESIGN.md#acp-client-agents-the-person-picks)): beside Ditto (the chat's default, unchanged) the chat panel's **Chat with:** picks an external agent that speaks the Agent Client Protocol (version 1, stdio). **Ditto > Agents...** fetches the ACP registry on your click only, adds a registry agent after showing its name, description, distribution, licence, the exact command, the download and its checksum ("No" is the default), adds your own program, signs in with the agent's own sign-in (its browser login, its login in a console window, or keys in the credential vault), stores a key and removes an agent through the deletion list. The agent's answer streams into the panel (thoughts collapsed, tool calls with status, the plan, Stop), its permission questions are answered in the framework's own dialog (allow once or reject; "always" only opens the approvals). The agent gets exactly one MCP server, the framework's own (`llm-cli mcp serve`, labelled `acp-client:<agent name>` in the log and the audit), so every action goes through your permissions, the approvals and the audit log. At the terminal: `llm-cli agents list|search|add|remove|login|run`. An AI can never add, sign in or start an agent; offline mode refuses an agent that needs the internet; closing the panel or the application stops the agents it started (only their own processes).
- `2026-11-02 07:55 UTC` · `v3.3.0` **Ditto in editors: llmcf as an ACP agent** ([design](docs/DESIGN.md#acp-agent-ditto-in-editors), [CLI](docs/CLI_Usage.md#acp)): editors that speak the Agent Client Protocol (Zed, JetBrains IDEs, Android Studio, Neovim, Emacs) start `llm-cli acp` and chat with Ditto, which drives the framework with its own tools. An additional way in; Ditto's chat panel and `ditto ask` stay as they are. Every turn is Ditto's chat turn and every tool call goes through the tool registry (your permissions, confirmations, pending approvals, audit log with the channel `acp` and the editor's self-reported name, output filter). Permission requests in the editor offer only "allow once" and "reject" with the framework's own question; a deletion or a tool set to "confirm in the framework" is never asked there, and a question the editor does not answer becomes a pending approval in the framework. The editor's project folders reach the model only as labels (`project`, `project-2`), every path in a prompt as `label:relative/path` or its file name. Each tool call shows in the editor while it runs, a build Ditto started shows its progress and the four build stages, Cancel ends the turn, provider and model can be chosen per session (never saved), slash commands `/status`, `/targets`, `/builds`, `/mojo`; the experimental notice is the first message of every session. While Ditto has no provider, the editor offers "Sign Ditto in", which runs the framework's own sign-in (`llm-cli acp --login`). MCP servers an editor passes are recorded and shown (`llm-cli acp servers list`, `enable`, `disable`; environment values never kept, a secret given as an argument such as `--api-key VALUE` or `--token=VALUE` redacted) and none is used. The editor's file and terminal services are never used. `llm-cli acp config` prints the command and the editor's `agent_servers` entry; File > Settings... > Ditto in editors shows both with Copy buttons and the recorded servers with a consent box each. stdout carries only the protocol. The shared stdio helpers of the MCP server moved to `orchestrator/utils/stdio_programs.py` (their old names stay).
- `2026-11-01 17:50 UTC` · `v3.3.0` **The board is measured, never guessed** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): the benchmark on a board (`llm-cli device runtime verify --bench-model`, the Boards and Deployment windows, the AI's `run_device_benchmark`, a deploy with a benchmark model) now also measures the board over its gate: free memory, swap, zram, CPUs and clock at rest (before and after), and the build's own llama-server with the model at two context steps (resident memory, free memory under load, clock, the model's training context; numbers only). The record (`<id>.limits.json`, versioned) gives the board's limits: a reserve from the measured RAM and the swing at rest, the KV cache per token, the KV-cache type by the boards' rule, the prompt cache and the context that fits. They are written to the board (`~/.config/llm-framework/board-limits`) and the start script takes context, KV cache, prompt cache and the reserve from them; without a measurement and without `-c` it refuses to start the server, with another model than the measured one or with a larger KV-cache type than the measured one (without `-c`) neither; a second `start` of a running server still says "already running". The board bundle plans the language model by the measured limits (its context, KV-cache type and memory) with a plain reason, refuses an unmeasured board unless the person says yes (`bundle plan|build --without-measurement`, the window's checkbox; never an AI), and notes a bundle without a model on the board as the person's choice. `device runtime status`, `device list --json`, the AI's `list_devices` and the benchmark's result show the measured numbers (labels only for an AI). Behaviour changes on purpose: `llama-server.sh serve MODEL` without `-c` needs the board's measurement now.
- `2026-11-01 17:20 UTC` · `v3.3.0` **Board bundle components the framework builds itself: whisper.cpp, vision with `--mmproj`, licence terms before anything is used** ([design](docs/DESIGN.md#deployment-to-boards)): whisper.cpp (pinned at v1.9.5 by commit in `configs/llama_runtime.yml`) is built for a board through the same self-build path as llama.cpp (one path for both projects, `orchestrator/runtime/build/projects.py`): the board's architecture, C library and CPU features, every option that could download something off, the package kept with its record. `stt-whisper-cpp` takes that package; when it is not built yet, `bundle build` and Build... in Boards > Board bundle... ask whether to build it now ("No" is the default) and plan again. Its server starts only on 127.0.0.1 and never with `--convert` (which runs ffmpeg through a shell). `vision-mmproj` is a ready block now: the llama.cpp runtime's start script takes `--mmproj`, the plan checks that model and projector are a pair (their GGUF headers) and counts both in the memory, and a runtime package packed before is packed again from the kept source. Every plan checks each component against the board's probe (`component <id>`: architecture, CPU features, memory). A block whose parts come under their own licence terms shows them in full and is used only after you accept them (`--accept-terms BLOCK` at the command line; the acceptance is bound to the text); a block with terms that are not a free licence is an opt-in, never part of a preset: the new templates `stt-nemo-sherpa` (NVIDIA NeMo models) and `stt-kws-gigaspeech` (a wake word trained on GigaSpeech); `tts-sherpa-onnx` lists onnxruntime and eSpeak NG. The MCP tool `bundle_plan` says when a package or an acceptance is missing, and leaves both to you. A wake word is not offered: whisper.cpp's server has none. `llm-cli bundle build` asks about a missing package only at a terminal and prints the plan once either way, and a damaged model or projector file is named by its role in the plan, never by its file name.
- `2026-11-01 17:06 UTC` · `v3.3.0` **llmcf-gateway, the board's token-saving gateway, as a bundle component** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): a Rust program (`rust/llmcf-gateway`, tokio and hyper with exact pins, `forbid(unsafe_code)`, static musl for x86_64, aarch64 and armv7) gives an OpenAI-compatible front in front of the bundle's llama-server: strict JSON checks, the context budget from the llm component's context size, `cache_prompt` and slot hints, a repeated system prompt sent once, Ditto's duplicate tool result rule (tested against the same vectors as the host), size, rate and in-flight limits, `/health` and `/metrics`, logs without prompt text. Loopback by default; `bind lan` only with TLS 1.3 (rustls with ring, its own certificate made on the board, a bearer token for network clients), never plain HTTP. The block `gateway-llmcf` is ready: the framework builds the program itself (`from: framework`, `root_helper.ensure_helper(crate=...)`, with cargo here or in the builder image over the framework's container engine; an AI's read-only `bundle_plan` only takes a kept one and builds nothing), the plan takes the llm component's port and context size, autostart gives it its own small unit and cgroup through llmcf-install. `llm-cli bundle status` and the Board bundle window check it (health and one tiny completion, the TLS fingerprint pinned at the first check), `--bench` / Status with gateway bench measure it; `bundle list` shows the result.
- `2026-11-01 16:32 UTC` · `v3.3.0` **The board's root readiness for llmcf-install, set up like a dependency** ([design](docs/DESIGN.md#components-and-decisions)): when a bundle's root actions wait, `llmcf bundle deploy`, the new `llmcf bundle prepare-root BUNDLE` and the Board bundle window (Prepare root...) read what llmcf-install needs on the board (sudo, the root-owned signing key, llmcf-install at `/usr/local/libexec/llmcf/llmcf-install`, a sudo rule `/etc/sudoers.d/llmcf-install`), show the plan of only what is missing and, after your yes (No is the default), set it up as root once: sudo through the board's package manager (a board without sudo: root's password for `su`, private mode only; an unknown distribution is refused), the program root-owned after its signature and sha256 are checked, the rule (only that program, only its actions, no password) checked with `visudo -cf` before it is moved in. A password is typed once and sent on stdin only. The root actions then run llmcf-install from that root-owned place through the rule (`sudo -n`), never from the account's own folders, which closes the check-then-run gap of the user-owned `.run` copy; a bundle with another llmcf-install updates it through the same yes. A complete deploy ends with exit 0; a declined or failed setup with exit 1 and what is missing and how to set it up. `--remove` (Remove root readiness... in the window) lists exactly the two files and removes them after a separate yes. The MCP tool `bundle_deploy` only reads the readiness (`root_readiness`, fixed words); an AI never sets it up.
- `2026-11-01 13:11 UTC` · `v3.3.0` **llmcf-install, the root helper of the board bundle** ([design](docs/DESIGN.md#deployment-to-boards)): the bundle's root actions (a component's account, its autostart unit, its memory and CPU limits, its root-owned files) now run, in private and in enterprise mode alike, only through one Rust helper in the new Cargo workspace `rust/` (toolchain pinned, `Cargo.lock` committed, three exact-pinned crates, `#![forbid(unsafe_code)]`, static musl builds for x86_64, aarch64 and armv7). It checks the signed manifest's signature itself against the root-owned signing key of the framework only (`/etc/llmcf/allowed_signers`, else `/etc/llmcf/signing_key.pem`, both root-owned and not writable by others), checks the manifest by the same rules as the framework (one shared vector file, `tests/data/bundle_manifest_vectors.json`), carries out only the typed root actions, each only when it is not in place yet, and keeps a journal in `/var/lib/llmcf/install/<bundle id>/`, so `status`, a rollback of its last run and the uninstall are exact; `plan` and `plan-uninstall` change nothing. It starts no shell, opens no network and takes no path from the environment; its test mode `--root` exists only in a test build (the CI job `rust` checks the release build refuses it). `llm-cli bundle build` and the Board bundle window build it for the board's architecture (cargo here, or the builder image over the container engine) or reuse the copy kept with its version and sha256; in offline mode only a kept copy is used, and without one the build stops with the plain reason. The bundle carries it signed; the board's new gate operation `bundle-root` runs it through `sudo -n` after the person's own yes for exactly these actions; in private mode the person may type the board account's password once instead (sent on stdin, never kept), enterprise mode runs root actions only with `sudo -n`. `llm-cli bundle deploy` asks a second time for the root actions (`--skip-root` stops before them), `bundle status` adds their status, `bundle uninstall` removes the root part first with its own question, and `bundle rollback --root` undoes the last run of llmcf-install (on a board where it cannot run as root, without a root-owned signing key or without sudo, it made nothing, so status, rollback and uninstall of the installer stay as before; a status whose sudo password nobody types keeps the installer's status with a note); the Board bundle window has the same questions, a password field in private mode and the button "Roll back root actions...". An AI never starts a root action: the MCP tool `bundle_deploy` runs the unprivileged installer only.
- `2026-11-01 12:39 UTC` · `v3.3.0` **A release workflow for the framework's static Rust tools** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): `.github/workflows/release-tools.yml` runs only on a pushed tag `tools-v<version>`, never on a push to a branch. It builds llmcf-setpriv (and llmcf-install once it is part of `rust/`) statically for x86_64, aarch64 and armv7, checks that each file is static, writes `SHA256SUMS`, creates a GitHub build provenance attestation for every file (signed keyless through the workflow's own identity: no secret key) and uploads them to the GitHub release of the tag as `<tool>-<version>-<arch>`. Nothing is tagged or released yet, so the way `fetch` still refuses with "no release yet"; once the maintainer publishes a release, its URL and sha256 go into the pinned table.
- `2026-11-01 12:23 UTC` · `v3.3.0` **llmcf-setpriv: the runtime layer's uid switch as the framework's own small Rust program** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): `rust/llmcf-setpriv` (a new Cargo workspace `rust/` with a pinned toolchain, one exactly pinned dependency and a committed `Cargo.lock`) takes exactly the setpriv options the runtime layer's scripts use, with the same names and meaning (`--reuid`, `--regid`, `--groups`, `--clear-groups`, `--inh-caps`, `--ambient-caps`, `--bounding-set`, `--no-new-privs`), so the scripts stay as they are; every other option and every user or group name is refused (no name is ever looked up). It sets the groups, the group ids, the user ids, no_new_privs and the capability sets in that order, checks afterwards that the ids, the groups and the rights are exactly the asked ones and that becoming root again fails, stops before the program otherwise, and starts the program directly, never through a shell. Static musl programs for x86_64, aarch64 and armv7. The CI job "Runtime layer tools" builds it, runs its own tests as root on the real kernel and runs the runtime layer's real-kernel tests a second time with it as the layer's uid switch.
- `2026-11-01 08:13 UTC` · `v3.3.0` **Module Developer Guide: bundle building blocks** ([guide](docs/Module_Developer_Guide.md#12-bundle-building-blocks)): a new chapter on writing a block: where blocks come from and which trust each mode takes (framework, indexed, signed, own), the whole `block.yml` with its fields, start arguments and files, every variable type with its bounds, the guide's `## Models` section with the examples of speech recognition (a ggml whisper model), vision (the model's own `mmproj` projector) and speech output (a model in the layout sherpa-onnx reads), and publishing a block as a signed community pack.
- `2026-11-01 08:05 UTC` · `v3.3.0` **The board bundle for AI callers: `bundle_plan` and `bundle_deploy`** ([Features](docs/Features.md#the-board-bundle)): two optional tools, hidden until you enable them. `bundle_plan` (read) plans a preset or blocks with their variables for a trusted board and gives the plan as labels only (components, variable values without accounts, file roles, formats and sizes, root actions by type, memory, the checks against the board's probe, problems and warnings without any path or address) together with the blocks it may choose from; the files are always your choice in Boards > Board bundle.... `bundle_deploy` (external) sends a bundle you built to its trusted board and installs its unprivileged steps; you confirm every call in the framework's own window, it never gets a standing approval and no delegation covers it; it logs in with the framework's key only and the host key you were shown, refuses a bundle changed since it was built or with a block revoked since then, and its result names no account and no path. Both read the block catalog with the verified community index and its revocations. The plan's labels carry its notes too, so an AI is told that the root actions wait for llmcf-install even while the files are still to choose.
- `2026-11-01 07:55 UTC` · `v3.3.0` **Boards > Board bundle...: the board bundle by mouse** ([Features](docs/Features.md#the-board-bundle)): one window with the board, a preset and the building blocks (documented templates listed but not choosable), a table of each component's variables (every value checked against its type as it is typed), a table of its files (a local file through Choose file..., or an https item with its sha256 and size, and the licence), the unprivileged-only switch, Plan (the full plan in the output pane), Build... (an own unsigned block only after your yes), the stored bundles with Dry run on the board, Deploy..., Status on the board, Roll back..., Uninstall... (each change after the installer's own list and a question whose default is "No") and Delete stored bundles... (the deletion dialog with the full list, nothing ticked), and New block... for an own block. Every plan, build and board run is a step in the background with a busy line and Cancel, through the step runner the Boards window uses; the board is reached as its deploy user with the framework's key only. The Community Hub's export now points there when you have no block of your own yet.
- `2026-11-01 07:45 UTC` · `v3.3.0` **`llm-cli bundle`: the board bundle at the command line** ([CLI](docs/CLI_Usage.md#bundle)): `bundle plan DEVICE` shows the whole plan before anything is built or sent (each component with its block and checked variables, every file with its source and size, the root actions that need llmcf-install, and the checks against the board's probe: architecture, init system, sudo, offline mode, memory, each passed, failed, warning or unknown; `--json` as labels only), `bundle build` writes the signed bundle into the store (an own unsigned block only after your yes, "No" by default), `bundle deploy` sends it with the framework's key only and runs the installer's dry run, then asks before the apply ("No" by default; `--dry-run` stops after the dry run), `bundle status`, `bundle uninstall` and `bundle rollback` use the installer the board kept (uninstall and rollback ask first), `bundle list` shows the stored bundles with where each board's last run stands, and `bundle block list` / `bundle block new` list the blocks and make an own one. Root actions still stop the installer: they need llmcf-install, which is not there yet; the unprivileged-only variant skips them. `bundle delete` removes stored bundles only from the full list you tick (full path, size, a note when a board holds that bundle), into the trash or for good, audited first, through Core/deletion.py and the trash; what stayed is reported with its paths. `bundle deploy` (and Deploy... in the window, and `bundle_deploy`) refuses a stored bundle with a block the signed index revoked since the bundle was built, before anything is sent; status, rollback and uninstall of what a board holds stay possible.
- `2026-11-01 06:08 UTC` · `v3.3.0` **The board bundle: building blocks, a signed manifest and an idempotent installer of the unprivileged steps** ([design](docs/DESIGN.md#deployment-to-boards)): a bundle is made from building blocks (one folder each with `block.yml` and its guide `README.md`): the framework ships `llm-llama-server` (the board's self-built llama.cpp runtime package of deploy way 2 with one GGUF model) and `stt-whisper-cpp` (whisper.cpp's server with a ggml whisper model), and speech output (sherpa-onnx), vision (`--mmproj`), the gateway and an agent harness as documented templates. Each block has typed variables (port, memory limit, threads, account, autostart, ...) with defaults and bounds, and names the files it needs with their formats, sizes and licences. The generator checks the person's choice against the board's probe (architecture, memory, init system, sudo) and every file (its first bytes, a program's ELF architecture, its sha256; an online item only pinned, and in offline mode only from the own network), writes the manifest (schema `llmcf-bundle/1`, JSON or YAML, every value checked against its type, root steps only as typed actions such as create_user or install_unit), the installer's steps as tab-separated data and the one fixed installer program, and signs all three with the framework's board key. On the board the new gate operations `bundle-run` and `bundle-kept` check the three signatures in a folder of their own before the installer runs; the installer checks every file's sha256 and the free space first, then runs each step only when it is not done yet (a second run changes nothing, a run cut off continues at its step), shows a dry run, a status, rolls back the last run and uninstalls only its own steps, and stops before root actions with the plain words that they need llmcf-install, unless the person chose the unprivileged-only variant. The board keeps the signed installer before the first step, so a deploy cut off can also be rolled back or uninstalled; a second deploy of an installed bundle sends none of the files the board holds already (the installer's status says which). Its report names the bundle's own folders, never the account's home. Uploads go through the gate's own file operations. Blocks are community packs of their own kind `block` (export, signed install, checked before install); enterprise mode takes only the framework's blocks and blocks from the signed index, private mode an own unsigned block after a warning. An installed block counts as indexed or signed only while it is exactly what was installed (a changed one is your own), and a block the signed index revoked is not used. It is usable through `llm-cli bundle`, Boards > Board bundle... and the MCP tools `bundle_plan` and `bundle_deploy` (the entries below); root actions still need llmcf-install, which is not there yet, so a bundle with autostart stops before them.
- `2026-11-01 00:23 UTC` · `v3.3.0` **An interrupted build can be continued, or what it left deleted** ([CLI](docs/CLI_Usage.md#build-interrupted)): a build that stopped before its end (a failure, a Cancel, a time limit, the framework's process ending) now keeps its folder when stages had finished there, and asks you: continue it (the same build on its kept work folder; the stage runner does not run a finished stage again), or delete what it left. The GUI asks in Build > Build History... > Continue or delete..., the command line right after `build start` at a terminal and in `llm-cli build interrupted list/continue/delete`. An AI caller never decides: `get_build_status` names the kept build by its label and its finished stages, and its question waits for you. Deleting goes only through the framework's deletion list (full path, size, your yes, audited first, an honest result with what stayed); when a stage module left files only the stage account could change, a short clean-up container runs first as that account, without network or any capability, checked like every stage container. A build with nothing to use again is deleted at once, as before. A build that still runs (in this program or another one: the GUI, a terminal, the MCP server) is never offered as interrupted: its build record and its live process say so. When the build engine cannot take a continued build right now (every build slot busy), you get that reason plainly and the build stays kept.
- `2026-11-01 00:03 UTC` · `v3.3.0` **Mojo checks the runtime layer and puts a changed one back** ([Mojo](docs/Mojo.md#3-what-mojo-miracle-repairs)): Mojo Oracle now checks the framework's runtime layer on this computer: whether it matches the shipped copy, whether the shipped copy matches its manifest, how its static busybox and setpriv were made (and the way the setting `runtime_layer_toolbox` names), and whether this computer protects a build's end folder (on Windows and macOS with Docker Desktop, and without the build sandbox, it says "End folder unprotected"). A changed layer, which refuses every build, gets the harmless Mojo Miracle repair `runtime_layer.restore`: each changed file is put back from the shipped copy or the toolbox, one checked step per file, the replaced file kept aside, written to the audit log with time and who asked, and checked again afterwards. An AI reads only the fixed texts and the layer's own file names; a file someone put into the layer folder is counted, never named. A build's result (`build_info.json`, `end`) now records the mode its modules ran in (`sandbox` or `legacy`) and every check it passed (the shipped copy, the toolbox, the layer's files, the container's inspect check and the end folder).
- `2026-10-31 23:25 UTC` · `v3.3.0` **You choose private or enterprise mode in the installer, in File > Settings... and with `llmcf config set framework_mode`** ([design](docs/DESIGN.md#components-and-decisions)): `install.sh` and `install.bat` ask for the framework mode (Enter keeps the default, private) or take `--mode=private|enterprise` (`LCF_MODE` for unattended runs; without either and without a terminal, or on Windows with the input redirected, the mode stays as it is); File > Settings..., tab General, shows the mode with what it means and changes it; `llmcf config set framework_mode enterprise` does the same in the terminal. The mode is now saved to config.yml (before, a mode set at runtime was lost at the next start). An AI can read it and never change it.
- `2026-10-31 19:14 UTC` · `v3.3.0` **The hardware probe records how a board is reached: SSH server, sudo, ssh-keygen, package manager** ([design](docs/DESIGN.md#targets-hardware-and-templates)): probe 3.3.0 (`.py`, `.sh`, `.ps1`) writes `SSH_SERVER` (OpenSSH, Dropbear, another or none, found by the listener of port 22, the running processes, an enabled service or the installed program, without network or root; a Dropbear behind an `sshd` link counts as Dropbear) with `SSH_SERVER_VERSION`, `SSH_SERVER_SOURCE` and `SSH_SERVERS_INSTALLED`; `SUDO` (root, without a password, with a password, absent; asked only with `sudo -k -n true`, which never prompts and ignores credentials cached in the terminal); `SSH_KEYGEN` and its version (signatures need OpenSSH 8.1); `PACKAGE_MANAGER` and DietPi's `DIETPI_SOFTWARE`, beside the init system. Only fixed words and versions are written, never a path or an account. `HardwareProfile.access()` returns them as one record (none for an older probe, whose files stay readable); `llm-cli scan` prints an `Access:` line, the Builder tab's scan logs it, and the MCP tool `get_hardware_probe` returns `access`. The pairing and a later board installer take their plan from these facts (most private DietPi boards run Dropbear).
- `2026-10-30 13:28 UTC` · `v3.3.0` **Ditto follows up on its own builds** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  in the framework window, when a build ends that Ditto started or waited for (`get_build_status` with
  `wait_seconds`), Ditto gets one turn of its own for it: the chat says "Ditto looks at how its build ... ended", and
  Ditto checks the result with `get_build_status` and `read_build_log` and proposes or runs the next step within its
  permissions and approvals. The turn's input is a fixed framework note with the end's fixed words and the request id
  only. While your own turn runs, the build's turn waits and follows it; other builds give no turn, nor does one that
  Ditto only cancelled (your own build that Ditto stopped); at most three such turns in a row without a message from
  you, so a chain of builds never loops.
- `2026-10-30 13:26 UTC` · `v3.3.0` **Every CPU feature ggml can use is found by the probe and planned by the build recipe** ([design](docs/DESIGN.md#targets-hardware-and-templates)):
  the hardware probe 3.2.0 (`.py`, `.sh`, `.ps1`) also writes the CPU features of RISC-V (RVV, Zfh, Zvfh, Zicbop,
  Zihintpause, Zvfbfwma, Zba, XTheadVector), LoongArch (LSX, LASX), POWER (VSX, the POWER generation) and s390x
  (VXE, VXE2, NNPA), read from `/proc/cpuinfo` and the kernel's HWCAP bits; an older probe file gets them as OFF
  outside its system and UNKNOWN on it, with a note to probe again. `orchestrator/runtime/build/ggml_cpu_options.py`
  lists every CPU option of the pinned llama.cpp as planned or not usable with the reason, and
  `tests/test_cpu_feature_coverage.py` fails when a new pin adds one. The build plan (`cpu_features`), the board
  package's `MANIFEST.json` (`hardware.cpu_features`), `llm-cli runtime device plan`, the Boards window and the
  deploy facts over MCP name the features the build uses and those the board has but the build cannot use, each
  with its reason (SME with a compiler older than GCC 14 or Clang 18, BF16 on ARM, which the pin has no kernel
  for, and a tag without the one it builds on, such as `+sve2` without `+sve` or `+i8mm` on an armv8.0 board).
  A board of a system the recipe does not plan yet is refused with the features its probe found.
- `2026-10-30 13:17 UTC` · `v3.3.0` **A doorbell on your own MQTT broker for every build's end** ([design](docs/DESIGN.md#mcp-server-tools-and-permissions)):
  when you set a broker (`llm-cli config doorbell --broker mqtts://HOST:PORT`, or File > Settings... > Build
  doorbell), every build's end is published once to `<prefix>/v1/build/<request_id>/end` and `<prefix>/v1/events`
  (QoS 1, not retained), and `<prefix>/v1/status` says online or offline (retained, also as the last will). The
  payload is `{v, event, reason, name, request_id, ts}` with fixed words only (build_ready, build_error,
  build_stopped; done, failed, cancelled, soft_cap, idle), never a path, log text or a model's name; the framework
  only publishes and never subscribes. A broker that is down never blocks or fails a build: the doorbell has its own
  thread, a bounded queue and timeouts, logs what went wrong without the password, and Mojo shows the last failed
  send. **Send a test doorbell** (`config doorbell --test` and the button in the settings) sends one through the same
  code. The settings (`mqtt_broker_url`, `mqtt_username`, `mqtt_topic_prefix`, default `llmcf`, and `mqtt_ca_file`)
  are yours alone, the password is kept only in the credential vault (`mqtt_password`), plain `mqtt://` works only on
  this computer (the name `localhost` or a loopback address; a name under `.localhost` goes to the system resolver
  and needs `mqtts://` like every other broker) and every other broker needs `mqtts://` with its certificate checked;
  in offline mode only a local broker, and the connection goes only to the addresses the locality rule checked (the
  local ones of a name with local and public addresses; the loopback addresses for `localhost`), never to whatever
  the system resolver answers later; the certificate is still checked against the broker's name. A program that ends right after a build (every `llm-cli build start`) still
  sends its doorbell and writes its chat row first, at most 15 s more. New dependencies, pinned with hashes: aiomqtt 2.5.1 (BSD-3-Clause) and paho-mqtt 2.1.0 (EPL-2.0 or
  EDL-1.0), loaded only when a doorbell is sent.
- `2026-10-30 12:56 UTC` · `v3.3.0` **Every build's end in the chat, once** ([design](docs/DESIGN.md#mcp-server-tools-and-permissions)):
  when a build ends, the chat feed gets exactly one row for it (deduplicated by its request id), for every build, also
  the person's own (from the framework; an AI's build in the AI's name as before): "Build ready.", "Error while
  building: ..." with the reason as a fixed word (a stage failed, the soft cap, the idle timeout) or "Build stopped.".
  The row holds only the end reason, the AI that cancelled it and the request id, never log text, a model's name or a
  path; the details come over MCP (`get_build_status`, `read_build_log`).
- `2026-10-30 12:55 UTC` · `v3.3.0` **Every waiter ends on the build's end reason** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  `llm-cli build status REQUEST_ID --wait SECONDS` waits for a build of any program (the shared build state) and
  ends on its end reason; `build start --follow` too. Both say it in plain words ("Build ready", "Error while
  building: ...", "Build stopped: ...") and exit with 0 (done), 1 (failed, soft_cap, idle), 2 (cancelled) or, for
  `--wait`, 3 (still running). The Builder's progress line says how the build ended. `get_build_status` has the new
  field `end_reason` (None while the build runs) and its long poll, like Ditto's waits, returns at once when it is
  set; `get_job_status` gives a runtime build job (`build_local_runtime`) the same `end_reason`. Build history (CLI
  and GUI) shows it as the field "End".
- `2026-10-30 12:45 UTC` · `v3.3.0` **A build ends on its done marker** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  the stage runner (`build.sh` of every target, and the runner the module generator writes) writes ONE end record as
  its very last step, `stages/<job>/build.end` in the work folder (`status done|failed`, `exit`, `stage`, `job`, the
  inputs digest and a UTC time), "done" only after the last stage's marker; a failing stage, a refused loop and every
  other end write "failed" through the same writer. The build engine reads it: once it says done the step's clock is
  switched off, so neither the idle timeout nor an AI build's soft cap can stop the build after the marker; the
  container gets 30 s to exit by itself, then the framework stops it and the build is still done. A container that
  exits 0 without the record is a failed build ("the build ended without its end record"), never a silent success.
  Every build has one end reason from a fixed vocabulary (done, failed, cancelled, soft_cap, idle), kept in its build
  record and, for a finished build, as `end` (reason, exit, stage) in `build_info.json`. A record behind a link (the
  record, its job folder or the stages folder: the container writes the work folder) never counts, and a stale one
  is never removed through such a link.

### Changed
- `2026-11-06 20:41 UTC` · `v3.3.0` **The two pairing ways meet in one core and one install** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package), [CLI](docs/CLI_Usage.md#deploy)): pairing by code now makes a pairing offer first and ends in the same pairing core as the probe kit (one audit row, one pin; the board's host key fingerprints are worked out from the key lines it proved, never taken from the board's own words). On the board, `hardware_probe.sh` and `hardware_probe.py --pair-code` install what the framework sent with the probe kit's very root step, and the result file reports the pairing like a kit's. The paired board is kept with its address: its IPv4 address on the link when it has one, else its link-local IPv6 address with the interface (`fe80::...%eth0`, now accepted as a board address). Run with sudo or doas, the probe records the calling account's own sudo fact (`password` when it cannot be checked) and finds the account through doas too (Alpine); the shell probe's root step stops after 300 seconds like the Python probe's. The module wizard's probe import pairs like Import from File. When a pairing worked but the hardware data could not be stored, the CLI and the GUI say the board IS paired; importing the same file again stores the data (a result paired before is no refusal any more). Refusals and pairing-by-code errors come in your language (English, German).
- `2026-11-02 10:16 UTC` · `v3.3.0` **The two ACP directions share one set of rules** ([design](docs/DESIGN.md#acp-client-agents-the-person-picks)): the ACP client and Ditto as an ACP agent now clean outside text, recognise a secret name and redact secret command-line values with the same helpers (`orchestrator/Core/acp_common.py`): a form an agent asks is also declined when a field is named `pass`, `pwd`, `auth`, `session`, a cookie or a passphrase, and an editor's MCP server keeps no value after `--pin`, `--otp` or `--passphrase` either (and, as before, none after a flag or variable whose name holds `pass`, `pwd`, `auth` or `session`, such as `--dbpass`). The MCP entry an agent gets is the framework's one launch command (`orchestrator/utils/stdio_programs.py`), the same as every copyable MCP entry; the framework's home goes along only when you run the framework from another home than the default one. The first start of a newly added npx or uvx agent may take up to 5 minutes (it may download its package first) and says so while it starts; later starts keep one minute. An editor MCP server you enabled is asked again when its command or the names of its variables change. An agent that had to be killed is also reaped (no leftover process entry), and the sign-in in Ditto > Agents... closes the agent it started without blocking the window.
- `2026-11-01 17:20 UTC` · `v3.3.0` **`stt-whisper-cpp` 2.0.0 takes the framework's own whisper.cpp build** ([Features](docs/Features.md#the-board-bundle)): the block no longer takes a `whisper-server` you pick; it takes the board package the framework builds. The old way stays as the block `stt-whisper-cpp-program`, whose plan warns that its program was not built by the framework. A choice with `--block stt-whisper-cpp` and `--file stt.program=...` must name `stt-whisper-cpp-program` now.
- `2026-11-01 16:11 UTC` · `v3.3.0` **On Alpine, turning Dropbear off never removes it** ([design](docs/DESIGN.md#components-and-decisions)): after your separate yes in the switch to OpenSSH, Alpine boards are disable-only: `apk del` would also remove the libraries that only Dropbear pulled in, so the init system stops and switches Dropbear off and its packages stay (before, `apk del` ran when its simulation named only Dropbear's packages). The plan, the question and the report say in plain words that Dropbear is stopped and switched off but not removed, and why; the refusal keeps the reason `dependents`, and the audit row names the package tool.
- `2026-11-01 13:11 UTC` · `v3.3.0` **The bundle's manifest rules are stricter, and its installer hands over to llmcf-install**: a manifest now names a unit `llmcf-<name>.service` and a root file `llmcf-<name>.conf`, takes the board's system and init system only as short fixed words, holds at most 64 root actions, refuses an `install_unit` without a start, a `set_cgroup` for a unit no `install_unit` of the bundle makes, a `place_root_file` for a file its component does not have and a unit drop-in without its unit (the same rules in Python and Rust). A bundle with root actions is built only with llmcf-install for its board, and the unprivileged installer keeps the helper with its signature in `.kept/` beside itself. Where it stops before the root actions it no longer says they need a helper that is not there yet; the CLI and the window go on with llmcf-install's plan and the second question.
- `2026-11-01 12:34 UTC` · `v3.3.0` **The runtime layer's uid switch: a third way with the framework's own llmcf-setpriv, and the fetch way takes only that** ([CLI](docs/CLI_Usage.md#build-image)): the setting `runtime_layer_toolbox` now has three ways: `build` (still the default: busybox and util-linux setpriv built here from pinned sources), `build-rust` (busybox the same way, and llmcf-setpriv built here from this repository in a pinned Rust builder image) and `fetch` (busybox from Debian as before; setpriv only as llmcf-setpriv from a release of this project, pinned by name, release and sha256, never a prebuilt util-linux setpriv, which is C and is only ever built on your computer). No release is pinned yet, so `fetch` refuses with "no release yet" and names `build` and `build-rust`. The toolbox record now says which setpriv it holds; `llm-cli build image layer`, **Build > Build Container Images...** (which offers the three ways) and Mojo show it. A toolbox made by the last recipe is read as the util-linux one it is, so an offline computer keeps its tools; an older one is made again online, and the layer assembled from the old tools is now assembled again with the new ones instead of refusing the build as changed, when it held exactly the shipped scripts and the old tools; a layer changed by hand is still refused as changed (Mojo Miracle restores it).
- `2026-11-01 09:57 UTC` · `v3.3.0` **A continued interrupted build shows its progress like a started build** ([CLI](docs/CLI_Usage.md#build-interrupted)): `llm-cli build interrupted continue BUILD_ID` now follows the build with the same follow loop as `build start --follow` (a status line with its stage and percent whenever it changes, Ctrl+C cancels it and stops its container, then how it ended, with that end's exit code) instead of printing one line that told you to use `build status`. The continued build runs as a build request of the one build path, on its kept work folder, so the GUI's Continue (Build > Build History... > Continue or delete...) hands it to the Builder tab's progress panel, and `get_build_status` (MCP) reads its stage and percent like any started build's. Only you continue a build; an AI caller's answer is still refused.
- `2026-11-01 09:46 UTC` · `v3.3.0` **Dropbear is removed through the board's own package manager, never DietPi's software store** ([design](docs/DESIGN.md#components-and-decisions)): after your separate yes in the switch to OpenSSH, Dropbear is stopped and disabled by the init system first, then only the packages that provide the SSH server are removed with the board's package manager (`apt-get remove`, `pacman -R`, `apk del`, `dnf`/`zypper remove`; on Debian and DietPi `dropbear`, `dropbear-bin`, `dropbear-run` as installed), never purged and never autoremoved, so their configuration stays; `dropbear-initramfs` is never removed, and the `dropbear-bin` it needs stays with it. When the package manager would take other packages with them, or fails, nothing is removed and you are told so; a board without a known package manager gets the init system's disable only, with a plain note. The plan names the packages, the report says what happened, the audit row records it. The pairing's board facts and the hardware probe record which installed packages provide Dropbear, asked without root (`DROPBEAR_PACKAGES`, shown on the `Access:` line of `llm-cli scan`, in the Builder tab's scan and in `get_hardware_probe`); `dietpi-software` is no longer a package manager anywhere, and a probe file with the earlier `DIETPI_SOFTWARE` stays readable with that key ignored. `openssh_switch.disable_dropbear` is deprecated and delegates to `remove_dropbear`.
- `2026-10-31 23:54 UTC` · `v3.3.0` **A target pack says when its own stage runner is ignored, and the module guide shows the runtime layer** ([guide](docs/Module_Developer_Guide.md#6-the-build-stages)): installing or exporting a target pack that ships `modules/build.sh` or `modules/stage_user.sh` now names them in the summary with the note that they are ignored and the framework's stage runner is used (its stage modules, `target.yml` and Dockerfile stay as they are). The Module Developer Guide describes the `stages:` slots of `target.yml`, the end folder that replaces the sealed end record, and the stage modules started by hand through the runtime layer's runner; a target needs no `build.sh` any more.
- `2026-10-31 23:40 UTC` · `v3.3.0` **You choose how the runtime layer's two tools are made, and CI builds them for real** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): the new setting `runtime_layer_toolbox` says whether the static busybox and setpriv of the runtime layer are built here from pinned sources (`build`, the default; needs the network once, then they are kept and used offline) or fetched as pinned prebuilt files (`fetch`). Only you set it, with `llm-cli build image layer --toolbox build|fetch` or in **Build > Build Container Images...** (an AI and MCP `update_settings` are refused); `llm-cli build image layer` and the window also show whether the layer matches the shipped copy, how its tools were made and whether this computer protects a build's end folder. The way `fetch` reads its URLs and sha256 values from one pinned table in the repository (`orchestrator/runtime_layer/toolbox/prebuilt.json`); Debian ships no static setpriv, so while the table has no entry for it (its proposed source is a release of this project), `fetch` refuses plainly and names `build` instead of switching ways by itself. A new CI job builds both tools the way `build`, runs the runtime layer's tests on the real kernel with them and uploads them with their SHA256SUMS as a workflow artifact. Both tools are linked statically against musl (libcap-ng is a third pinned source): a static glibc setpriv loaded the host's or the image's own NSS modules for its id lookups and crashed on Ubuntu ("passwd: files systemd") with a floating point exception, so a build in an Ubuntu-based image would have failed the same way.
- `2026-10-31 23:14 UTC` · `v3.3.0` **A deploy with the board's password offers the key tiers like the scan, and the switch to OpenSSH works for stored boards too** ([design](docs/DESIGN.md#components-and-decisions)): `llmcf deploy run`, the Deployment tab, the Boards window's deploy and the CLI's device runtime steps with a password now ask, for a board that cannot take the root-owned key line, the same questions as the scan (the switch to OpenSSH, the Dropbear tier, the home gate, password login; No by default) instead of stopping with an error. After the switch the board's stored probe, deploy settings, deployed runtime, deploy record and benchmark results move to its new device ID and its record follows to the new port; the step that ran over Dropbear stops and says to run it again there.
- `2026-10-31 23:05 UTC` · `v3.3.0` **Pairing proposes the key tier from the board's stored probe and checks the board again before it acts** ([design](docs/DESIGN.md#components-and-decisions)): a board with a stored probe (its SSH server, sudo, ssh-keygen) gets the fitting way marked as proposed in the CLI and asked first in the GUI, still with No as the default; pairing still tries the root-owned key line on the board first and reads the board's facts again, and when the board says otherwise now, you are told and only what the board offers now is asked. The proposal and whether the probe agreed are written to the audit log.
- `2026-10-31 15:25 UTC` · `v3.3.0` **Dependency updates: openai 3.40.0, fastembed 0.9.1, qdrant-edge-py 0.9.0, pytest 9.2.0, ruff 0.17.3** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): the Dependabot group update, with `requirements.txt`, `requirements-gui.txt` and `requirements-dev.txt` exported again from `uv.lock` (Dependabot changes the lock only). fastembed 0.9.1 allows Pillow 13 itself, so the `[tool.uv]` override of its Pillow cap is gone; the lock keeps Pillow 13.0.0. openai 3.40 no longer puts an error body that is a list (Gemini's OpenAI-compatible endpoint) into its message, so a rejected Gemini key showed only “rejected the request (400)”: the provider's text is now read from the body itself, and the key error with its AI Studio link is back.
- `2026-10-31 11:22 UTC` · `v3.3.0` **The installers set up a container engine without root rights by default** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): `install.sh` now sets up rootless Podman for you (the distribution's `podman`, `podman-docker` where it fits, a sub-id range for your account where you have none, and your `podman.socket`), or rootless Docker with `--engine=docker` or where Podman cannot be installed (Docker CE from Docker's repository with the checked key, `docker-ce-rootless-extras`, the root service off, `dockerd-rootless-setuptool.sh` as you). Docker as root with the group `docker` comes only with `--rootful`, after a warning that your account then has root-equivalent rights permanently; before, every installation did that. If you are in the group `docker` (exactly that group, not `docker-users`), the installer says so and leaves it to you. A `docker.sock` that is only `podman-docker`'s link to Podman's socket does not count as your rootless Docker. `install.sh --dry-run` shows the rootless plan per distribution. On Windows `install.bat` sets up Podman with a rootless machine (winget), Docker Desktop only with `--rootful`, and names `docker-users`; an unknown `--engine` value stops it before anything is installed, as in `install.sh`.
- `2026-10-31 11:09 UTC` · `v3.3.0` **The framework prefers a rootless container engine** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): when several engines are there, it now talks to your rootless Docker, then to your rootless Podman, before a Docker daemon that runs as root (before, any Docker daemon came first); a `DOCKER_HOST` you set still wins. Your rootless Docker is now found by itself (its socket was not set as `DOCKER_HOST` before, so the framework looked at the system's socket), also when the framework starts without `XDG_RUNTIME_DIR` (then under `/run/user/<uid>`, as Podman's socket already was). Mojo's line about Podman's limits (no NVIDIA GPU request, no BuildKit) is an info now, with the way to rootless Docker (`sudo ./install.sh --engine=docker`) instead of Docker as root, and a Podman `DOCKER_HOST` counts as left over only while your rootless Docker runs.
- `2026-10-31 01:59 UTC` · `v3.3.0` **The pip cache is switched off in CI for now** ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): the
  setup-python steps of `ci.yml`, `security.yml` and `retrieval-eval.yml` no longer use `cache: pip` (each says why in a
  comment), because the account's cache and egress quota ran out and a job hung at the cache restore. The ROADMAP row
  "Bring the pip cache back in CI once the quota allows" brings it back.
- `2026-10-30 18:21 UTC` · `v3.3.0` **A leftover folder that cannot be removed stops the step that would use it**
  ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): a build whose staging folder from an earlier attempt
  stays (its files would be published with the new artifacts), a pack export whose copy keeps a stale licence folder,
  and a knowledge-base conversion whose half-built copy from an earlier attempt stays now stop with a plain reason
  instead of going on with what was left.
- `2026-10-30 14:55 UTC` · `v3.3.0` **Your board tests show up in the target's benchmarks, and ignored old entries are named** ([design](docs/DESIGN.md#targets-hardware-and-templates)):
  the newest passed board test of a build per board, model and quantization now joins the target's benchmark rows
  in `list_targets`, `get_target_capabilities`, `llm-cli targets boards` and **Build > Targets... > Boards...**, marked
  `measured by llmcf (board <your label>, <date>)` (labels only, never a path, an address or a device id). Entries in
  the format before 3.2.0 are still not refused, but `llm-cli targets validate`, `llm-cli targets boards` and the
  GUI's target check (also after the module wizard and a Community Hub install) now say so in one line: `N entries
  in the old format were ignored: <names>`.
- `2026-10-30 14:32 UTC` · `v3.3.0` **A build container image exported on one computer is accepted on another** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  the image's inputs label no longer holds anything of the computer that built it (your user and group id, the
  number of build jobs, the address llama.cpp was fetched from), and the image is no longer built with your user id:
  the build runs as your user when the container starts, as before. An image exported with `llm-cli build image
  export` on one computer is now taken by `import` on another one with the same target version and settings; an
  image that holds something else (another target folder, Dockerfile, llama.cpp pin or CPU tuning) is still
  refused. Images built before 3.3.0 carry the old label: each target's image is built once more.
- `2026-10-30 14:28 UTC` · `v3.3.0` **The idle timeout, the prompt cache size and the KV-cache type are yours alone** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  an AI can no longer change `build_idle_timeout`, `local_cache_ram_mib` or `local_kv_cache`, in either direction
  (before, it could lower them over MCP). A lower idle timeout can stop your own long builds, and a number in place
  of "auto" freezes a value that may no longer fit this computer later. Every AI channel (MCP `update_settings`,
  Ditto, the GUI tools) refuses them with a plain text that says why; `get_settings` still shows them, marked
  read-only. `build_timeout` and `local_cache_keep_minutes` stay as they were: an AI may only lower them. You change
  all of them as before, in the settings, the Prompt cache group and `llm-cli ditto cache set`.
- `2026-10-30 12:56 UTC` · `v3.3.0` **A build's chat row names how it ended, not its folder** ([design](docs/DESIGN.md#mcp-server-tools-and-permissions)):
  the row of an AI's build said "finished and was saved as <folder label>" or "finished with errors: N done, M failed";
  it now says "Build ready.", "Error while building: ..." or "Build stopped." with the end reason as its only value
  (the folder label could carry a model's name).
- `2026-10-30 12:55 UTC` · `v3.3.0` **`build start --follow` exits with 2 for a cancelled build** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  a build cancelled elsewhere (the GUI, an AI) ended the follow with exit code 1 like a failure; it now ends with 2,
  the exit code of the end reason cancelled. Ctrl+C in the command itself stays 130.

### Deprecated
- `2026-10-31 23:20 UTC` · `v3.3.0` **A target's own stage runner and the end record's key** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): `targets/*/modules/build.sh` and `modules/stage_user.sh` only hand over to the framework's runtime layer (for a start by hand) and will be removed in a later version; the module generator writes neither any more, and a target generated from the template gets the `stages:` block in its `target.yml` instead. `build_end.new_end_key` writes no key (and `seal_of` only checks the record of an older build), `utils/sandbox.stage_runner_problem` refuses nothing any more (no build runs a target's runner; `runner_text_problem` keeps the old description), `utils/build_context.FRAMEWORK_STAGE_HELPER` is the runtime layer's helper, and the image's `entrypoint.sh` hands the build sandbox over to the layer's entrypoint (and refuses without the layer). A module started by hand still runs the build up to its stage, through the framework's runner.

### Fixed
- `2026-11-01 19:53 UTC` · `v3.3.0` **A bundle on a measured board uses the measurement for the gateway and for every component** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): the gateway took the llm block's default context (4096 tokens) as its budget while the llm component got the board's measured context, and a bundle without a language model was checked against the probe's declared RAM although the board was measured. The gateway now takes the same measured context as the llm component (a context you give wins for both), and every component, with or without a language model, is checked against the memory the board's measurement leaves; a component larger than that is refused plainly.
- `2026-11-01 19:46 UTC` · `v3.3.0` **The gateway check no longer moves the time of the board's last installer run** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `bundle status` with a gateway wrote its check into the board's record with the record's own time, so `bundle list` showed a status read as the last run on the board. The check keeps its own time now.
- `2026-11-01 19:44 UTC` · `v3.3.0` **The board's gateway no longer waits forever for a request body** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): `llmcf-gateway` took one of its two places for requests in flight and then read the body without a time limit, so a client that sent its headers and stopped kept the model from everyone else. The body must now arrive within 30 seconds, else the answer is 408 and the place is free again.
- `2026-11-01 19:41 UTC` · `v3.3.0` **A board's runtime package is packed again only when the bundle needs its newer start script** ([design](docs/DESIGN.md#deployment-to-boards)): every caller of the runtime package (the device runtime deploy, any bundle) packed a package made by an older framework again as soon as the pinned source was cached, and each check unpacked the whole tarball. Now only a bundle with a vision component (its `--mmproj`) asks for the current start script; every other caller keeps the package that is there, and the check reads a package once. An AI's read-only `bundle_plan` never packs it again either: its plan names the older package, and the person's plan packs it.
- `2026-11-01 19:36 UTC` · `v3.3.0` **The board's settings show the KV-cache type of its measurement** ([design](docs/DESIGN.md#deployment-to-boards)): `llm-cli device settings` and the Boards window's Settings... showed the automatic type from the board's RAM although the board was measured, and a board test recorded that type, while the deploy took the measured one. Every place now takes the same type as the deploy (with the board's measurement when there is one).
- `2026-11-01 19:31 UTC` · `v3.3.0` **An unmeasured board's server unit no longer restarts every 10 seconds** ([design](docs/DESIGN.md#deployment-to-boards)): the start script refused a board without its measurement with the code of every refusal, so the systemd unit of `llm-cli device runtime deploy` started it again and again. The measurement refusals now end with their own exit code 78, which the unit does not restart; too little free memory right now is still tried again. The deploy (command line, Boards window, the AI's `deploy_device_runtime`) now says plainly that the board needs its measurement, the benchmark on the board, first.
- `2026-11-01 16:06 UTC` · `v3.3.0` **The installers keep the current framework mode on an empty answer** ([design](docs/DESIGN.md#components-and-decisions)): on an update, Enter alone at the mode question of `install.sh` and `install.bat` set private mode, also over an enterprise installation. The installers now read the current mode first (with the earlier installation's own Python and the mode's one reader, as the installing person) and show it as the default (`[P/e]` private, `[p/E]` enterprise); Enter keeps it. A fresh install, or a mode that cannot be read, keeps private as the default; `--mode` and `LCF_MODE` still answer without asking.
- `2026-11-01 06:27 UTC` · `v3.3.0` **A maintainer key's public entry keeps its key id as text** ([design](docs/DESIGN.md#community-packs-format-trust-and-exchange)): the entry for `configs/community_keys.yml` wrote its values bare, so a key id of hex digits only (about one key in thirty) was read back as a number and the entry was refused; the values are quoted now.
- `2026-10-31 23:16 UTC` · `v3.3.0` **The switch to OpenSSH works on socket-activated sshd, and Dropbear's removal on DietPi has a fallback** ([design](docs/DESIGN.md#components-and-decisions)): on systems where `ssh.socket` starts sshd (Ubuntu 22.10 and later) the switch now reloads systemd after its port file and restarts `ssh.socket`, so the new sshd answers on its port instead of the switch waiting in vain; Dropbear is removed with dietpi-software (its ID in one place, to be confirmed on a real board) and, when that tool is missing or refuses, its service is stopped and disabled instead.
- `2026-10-31 11:07 UTC` · `v3.3.0` **You can always read and remove what a build wrote** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  a tool in a stage module that wrote a 0600 file or a 0555 folder (as the stage account) left files you could not
  read and folders the clean-up could not remove. The stage runner and the stage account now share one group, the
  runner's (yours on the host): after every module, also a failed one, the stage account gives what it wrote in the
  build's folders to that group, readable and writable, with its folders setgid and never sticky (a sticky folder a
  tool made kept you from removing what was in it). Nothing is chowned, and no account gets a new right.
- `2026-10-31 02:14 UTC` · `v3.3.0` **A deletion you accepted says "deleted" only when it is true** ([design](docs/DESIGN.md#deletion-and-the-trash)):
  Ditto's mode switch ignored what the removal of a build folder left behind and reported it as deleted (and forgot
  the build); emptying the trash, the build dependencies and Ditto's old runtime builds did the same or only said
  "OSError", and the old Hugging Face downloads and the old knowledge base storage said "a file in it could not be
  deleted" without naming it. Now an item of which anything stays is kept with a plain reason ("kept: could not
  remove N items", the names relative to the item), and the GUI's result box and the CLI name every path that stayed,
  so you can delete it by hand. Knowledge snapshots, deploy packages and pack uninstalls report the same way. What an
  AI reads keeps relative names only, never a host path.
- `2026-10-31 01:58 UTC` · `v3.3.0` **The doorbell's last send error never keeps the broker's user name**
  ([design](docs/DESIGN.md#mcp-server-tools-and-permissions)): Mojo's doorbell line keeps the broker's address
  (`scheme://host:port`) and the last send error, also where an AI reads it, so the person can see which broker failed
  and why (decided for transparency). The kept error replaced only the password; an error that named the user name
  (an MQTT "not authorised" text, for example) kept it in `doorbell_status.json`, Mojo's line and the log. The user
  name is now replaced by `***` like the password.
- `2026-10-30 18:21 UTC` · `v3.3.0` **The framework's own folders no longer stay behind on Windows**
  ([design](docs/DESIGN.md#tests-ci-and-the-windows-hazards)): they were removed with
  `shutil.rmtree(ignore_errors=True)`, which on Windows gives up on a read-only file without a word. The llama.cpp
  runtime's staging and previous-version folders, a build's staging folder and the security scan's temporary image
  archive, the Community Hub's quarantine, export and review folders, the bench's private model copy, the knowledge
  base's half-built conversion copy and a half-written target module now go through the one removal helper
  (`orchestrator/utils/atomic.remove_tree`): read-only files are made writable and removed, a pass is repeated on
  Windows, and what still cannot be removed is logged by name. Only what is inside the removed folder is changed: the
  folder around it (a model folder, the Hugging Face cache) keeps its permissions, and a folder that cannot be opened
  is made accessible and removed (or ends in that list) instead of stopping the clean-up with an error.
- `2026-10-30 16:38 UTC` · `v3.3.0` **A git dependency is kept without its git metadata on Windows too**
  ([design](docs/DESIGN.md#security-model)): git keeps its objects read-only, and the dependency pre-fetch removed
  `.git` with `shutil.rmtree(ignore_errors=True)`, which on Windows failed without a word: `.git` stayed in the cached
  copy and in its sha256, and the work and staging folders stayed on the disk. They are now removed like every
  read-only tree (`remove_tree`), and a dependency whose `.git` still stands is refused instead of kept.
- `2026-10-30 15:11 UTC` · `v3.3.0` **`llm-cli ditto cache`, `ditto cache set` and `ditto models list` say plainly when they cannot work it
  out**: when the memory budget or the model choice for this computer cannot be computed (a probe that fails, a model
  the catalogue lacks, a damaged file), they print one red line with the reason (secrets redacted) and exit with 1,
  instead of a Python traceback.
- `2026-10-30 15:08 UTC` · `v3.3.0` **Uninstalling a pack in the Community Hub no longer freezes the window**: **Uninstall...** removes the pack's
  excerpts from the knowledge base and moves its folders in a worker thread, as the hub's other actions do; the hub's
  buttons and the pack list are off while it runs, and the result box comes when it is done (before, the window did
  not answer until the knowledge base was rewritten).
- `2026-10-30 15:05 UTC` · `v3.3.0` **Ditto's server starts on a llama.cpp build without flash attention** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  a quantised KV cache (q8_0, q4_0) needs flash attention, and a build or backend without it made the server exit
  during startup whenever `local_kv_cache` was auto and the boards' rule chose a quantised cache. The start now tries
  once more with f16, plans the context for it, and that server goes straight to f16 from then on; `llm-cli ditto
  runtime start`, `llm-cli ditto cache`, the Prompt cache group of the GUI and Mojo (`runtime.kv_cache.fallback`) say
  so. A q8_0 or q4_0 you set yourself is never replaced: the start fails with a text that names `local_kv_cache` and
  f16.
- `2026-10-30 15:02 UTC` · `v3.3.0` **Ditto's healing prompt names the framework's folders by label** ([design](docs/DESIGN.md#self-healing-approval)):
  a path in the framework's output, build or installation folder now reaches the AI as `output:<path inside>`,
  `builds:...` or `framework:...`, and any other path on this computer by its file name, as `read_build_log` already
  had it (before, the healing prompt only shortened the home folder, so an output folder elsewhere was named whole).
- `2026-10-30 14:58 UTC` · `v3.3.0` **An AI client is told that it reads the build log cleaned**: the description of the tool `read_build_log` and of
  the build-log resource now say that the log an AI reads has its colour codes and progress redraws removed and its
  repeated lines collapsed, with every failure line kept, and that you see the raw log (before, an AI could take the
  cleaned lines for the whole log).
- `2026-10-30 14:47 UTC` · `v3.3.0` **The token measurement of the Ditto evaluation counts what it should** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  Ditto's summary of a long conversation (compaction) is a request of its own, so it no longer takes or moves the
  chain of Anthropic's cache diagnostics: the next real turn is compared with the last real turn. A case marked
  `expected_fail` now names the reason it fails for today (`expected_fail_reason`, one of a fixed list); a failure for
  another reason is an ordinary failure, counted in the pass rates and listed as `failed_otherwise`, never hidden as
  expected. `openai_cache_check.json` is merged per check: a run that measured one check keeps the other check's
  earlier result instead of dropping it.
- `2026-10-30 14:39 UTC` · `v3.3.0` **Pairing a board behind a jump host reads its key through the jump** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)):
  when the framework's own SSH settings reach a board through a `ProxyJump` or `ProxyCommand`, the key the board
  presents is now read through this computer's OpenSSH with those settings (before, a direct connection was tried,
  which cannot reach such a board) and shown to you with its fingerprint as for every board; nothing is trusted
  before your yes. A jump host this computer's SSH does not trust yet is named plainly: pair the jump host first. A
  board reached directly is read as before.
- `2026-10-30 14:34 UTC` · `v3.3.0` **The note an uninstall leaves is never cut by a crash** ([design](docs/DESIGN.md#community-recipes-and-packs)):
  when a pack's excerpts leave the knowledge base, its uninstall writes the note `<pack>.released` atomically
  (through the new `utils/atomic.write_file`: a temporary file next to it, synced, then put in its place), so a
  computer that stops during the write leaves the note whole or not at all. The modes of the file and its folder
  stay as they were, and on Windows the line ends are written once (the temporary file is opened in binary mode).
- `2026-10-30 14:19 UTC` · `v3.3.0` **A missing OpenSSH on Windows is a problem on this computer, not a board that is
  down** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): Windows' process start names no file when the
  program is missing (POSIX names it), so the error read as `device_host_down` and the person was sent to the board.
  `SystemSshTransport` now names the program, and the contact fails with `local_problem` as on Linux.
- `2026-10-30 14:19 UTC` · `v3.3.0` **The base images of a pack are listed in the same order on every system**
  ([design](docs/DESIGN.md#community-packs-format-trust-and-exchange)): Windows sorts its paths without case and with
  backslashes, so `docker/arm.dockerfile` came before `Dockerfile` there; `pack_base_images` now sorts by the relative
  POSIX path.
- `2026-10-30 14:15 UTC` · `v3.3.0` **The llama.cpp runtime builds read the idle timeout you set** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  the build of Ditto's own llama.cpp server (`llm-cli ditto runtime install`, the tool `build_local_runtime`) and the
  build of a board's runtime (`llm-cli device runtime build`, the Boards window, the tool `deploy_device_runtime`)
  stop a step that prints nothing after `build_idle_timeout`, as the stage containers of a model build do (before,
  they always waited the built-in 1800 seconds, whatever the setting said).
- `2026-10-30 13:26 UTC` · `v3.3.0` **RK3566, RK3568 and RK3588 board packages are built with dotprod and fp16 again** ([design](docs/DESIGN.md#targets-hardware-and-templates)):
  the config stage of the Rockchip target and of the module template planned `-mcpu` from the core's name and
  `-march=armv8-a`, a second ARM planner beside the build recipe, so the packages lost the board's dotprod and fp16
  (and `GGML_NEON`, which is no option of ggml). It now plans `-march` and `GGML_CPU_ARM_ARCH` from the probe's
  features as the build recipe does (`armv8.2-a+dotprod+fp16` on these boards), and a table test runs both on the
  same profiles.
- `2026-10-30 12:45 UTC` · `v3.3.0` **A person's Cancel no longer counts as a restart of the loop protection** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  a stage stopped from outside counted towards `STAGE_RESTART_LIMIT`, also when the person (or an AI) cancelled the
  build, so three cancels refused the next build as a loop. The framework's cancel now writes a note into the stage
  folder before it stops the container, and the stage runner gives back the start of the stage that was running; a
  stop from outside without the note still counts.

### Security
- `2026-11-06 19:06 UTC` · `v3.3.0` **Only you pair a board, and the probe's result file holds no secret** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): a pairing offer, a probe kit and the completion of a pairing are refused for any channel but the CLI and the GUI, and no module an AI can reach names these steps (tests); the offer's one-time number is kept only as its hash, owner-only; it pairs once and expires after 24 hours; the kit carries only public data (no private key, no password), and the result file only the board's host key fingerprints and the one-time number (never the comment of a host key line); every pairing is written to the audit log before anything is pinned (no record, no pairing); a kit is never written over files of yours: when the chosen folder already holds a README.txt or a probe that is not an earlier kit's, nothing is written or offered and the files are named.
- `2026-11-02 07:58 UTC` · `v3.3.0` **An ACP agent runs with a clean environment, its own keys only, and downloads only with the registry's checksum** ([design](docs/DESIGN.md#acp-client-agents-the-person-picks)): an agent you start gets `PATH`, `HOME`, the locale and the desktop's display variables (so its browser sign-in reaches your screen; on Windows the system basics) and only its own keys from the credential vault, no other variable of the framework (no token, no other agent's key, no proxy credentials), and works in its own folder under the framework home; registry settings that change what runs (`PATH`, `LD_*`, `NODE_OPTIONS`, `PYTHON*`, ...) are refused. npx and uvx agents run only with an exact version; a binary is downloaded only over HTTPS with the registry's sha256 (else refused), through the pinned downloader and the disk rule. The framework offers the agent no file system and no terminal access, and never selects an agent's "always" permission (an agent that offers no "allow once" can only be rejected, and the audit records what was sent). A form whose message asks for a secret is declined too; an agent whose start fails is stopped.
- `2026-11-01 22:10 UTC` · `v3.3.0` **llmcf-gateway takes rustls 0.23.46 with the fixes for RUSTSEC-2026-0346 to 0349** ([design](docs/DESIGN.md#on-the-board-gateway-voice-and-mcp-planned)): the board gateway's TLS library moves from 0.23.45 to 0.23.46 (exact pin in `rust/llmcf-gateway/Cargo.toml` and `rust/Cargo.lock`). The four advisories cover session values in `Debug` output, data after an ECH rejection, Brotli certificate decompression before authentication and a ServerHello that downgrades later connections to classical key exchange; the gateway serves TLS on the LAN, so it takes the fixed release. `cargo deny` in CI checks every Rust release against the advisory database.
- `2026-10-31 23:20 UTC` · `v3.3.0` **Every build runs on the framework's runtime layer; a target's own stage runner never runs** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): both stage containers of a build (the importance matrix and the build) now get the framework's runtime layer read-only at `/llmcf` (its stage runner, the stage account's helper, its entrypoint, a static busybox and a static setpriv), checked file by file against the shipped copy before every build: a changed layer refuses the build, and Mojo Miracle restores it. The host sets the container's entrypoint and command itself and refuses a container whose inspect shows another entrypoint or command, a mount inside the read-only layer or inside the end folder, or a missing or writable layer mount. The order of the stages comes from `target.yml` (`stages:` with three fixed slots: before convert, between convert and target, after target; `benchmark` is refused there), and a `modules/build.sh` that a target or a pack ships is ignored with a plain note, shown and written to the audit log. No key exists in the container any more: the end record lives in an end folder only the runner's uid may write, and a build is done only by that record plus the container's real exit status plus the inspect check; on a host whose mounts keep no owner or mode (Docker Desktop on Windows and macOS) the build runs and is marked plainly "end folder unprotected". What the host hands the runner alone (its ids, the end folder, the stage order, the target's label) no longer reaches a stage module, and the stage account's check of the build's inputs no longer depends on the runner's working folder. `build_info.json` (`end`) records the end folder's protection and the runtime layer's verdict, toolbox way, checks passed and stage order. The remaining limit is a bug of the kernel or of the container engine.
- `2026-10-31 23:00 UTC` · `v3.3.0` **Enterprise mode refuses a weaker-tier board when it is used, and every board list shows its key tier** ([design](docs/DESIGN.md#components-and-decisions)): a deploy, a runtime deploy, a verify, a probe or a benchmark of a board whose framework key sits on the Dropbear tier or the home gate now stops right after the login in enterprise mode, in the CLI, the Boards window, the Deployment tab, a scan with the framework's key (`llmcf scan --device` without a password, the Builder tab's remote scan) and an AI's tools alike, and says the ways on (pair the board again with its password and choose the switch to OpenSSH or password login, or switch to private mode); before, only Mojo warned. A board recorded as "password login" is asked on the board again, since a weaker framework key from before may still be there and log in. Each of these paths takes the mode from its own framework. The Boards window has a Key tier column, and `llmcf device list` shows the tier beside `llmcf deploy devices list`, the ones enterprise mode refuses marked.
- `2026-10-31 19:20 UTC` · `v3.3.0` **Dropbear boards, boards without sudo and boards with an old ssh-keygen get a framework key again, in tiers you choose** ([design](docs/DESIGN.md#components-and-decisions)): when a board cannot take the root-owned key line, pairing reads its facts (SSH server, sudo, ssh-keygen and openssl, system family) and asks you, with "No" as the default: switch it to OpenSSH (installed with the board's package manager if missing, its package lists read first as the installer does, plan first, your session kept until the new sshd answers, then the root-owned key line; Dropbear off only after a separate yes), the Dropbear tier (gate and signing key root-owned, one step weaker), the home gate (no sudo, weaker protection) or password login. Enterprise mode (the new setting framework_mode, private by default, yours alone) refuses the weaker tiers. Where ssh-keygen is older than 8.1 or missing, the board checks the framework's signature with openssl. Every step goes to the audit log; each board's tier shows in `llmcf deploy devices list` and the Boards window, and Mojo names a weaker tier with the way up (a warning in enterprise mode).
- `2026-10-31 15:20 UTC` · `v3.3.0` **A stolen board key runs nothing new: root-owned key line, signed runtimes and packages only** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): pairing's root step (once, with the board's password for sudo) puts llmcf's gate, the framework key's line and the framework's signing key in root-owned places the board account cannot change (sshd `Match User` with `/etc/ssh/llmcf_keys/%u`, checked with `sshd -t` and `sshd -T` before sshd is reloaded; your other keys keep working) and moves an earlier line out of `~/.ssh/authorized_keys`. Every runtime tarball and package is signed with your own signing key (the one that signs your packs) right before it is sent, and the board checks that signature with `ssh-keygen` in a copy of its own before anything is unpacked or run; uploads can no longer write into a build, and run-program and the benchmark jobs refuse the forbidden options and `--log-file` on the board itself. `verify` reports where the key lives and whether the board checks signatures. A board without OpenSSH's sshd or sudo gets no key, with the reason; rotate by pairing again, revoke by removing `/etc/ssh/llmcf_keys/<account>` as root. Pairing from a scan, a board step or a deploy in the CLI, the GUI or an AI's deploy signs with your framework's secrets store as your `secret_storage` says, so a passphrase or helper store gives the board its signing key too (a step without a framework says plainly that it can open only a keyring store); the root-owned key line has `no-user-rc`, so sshd runs no `~/.ssh/rc` of the account before the gate; and runtime-check takes a tarball only from the staging folder the framework made.
- `2026-10-31 11:30 UTC` · `v3.3.0` **The framework's key on a board runs only llmcf's operations** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): pairing installs llmcf's command gate on the board (a small POSIX sh program in `~/.config/llm-framework/llmcf-gate`) and puts the framework key's line in `authorized_keys` behind it as the forced command, with `no-pty`, `no-port-forwarding`, `no-agent-forwarding` and `no-X11-forwarding`; the person's own login and other keys stay as they were. The gate runs only the framework's operations, each a fixed verb with checked arguments (paths without `..`, writes only inside llmcf's own folders, hex IDs, numbers), and refuses everything else, SFTP included, with one plain line. The hardware probe runs only when its script is one of the framework's own. Uploads go through the gate's file operations and still resume after a drop. The systemd unit is written by llmcf's root helper, which its exact sudo rules (a sudoers file checked with `visudo -cf`) allow and nothing else. An unrestricted framework key is restricted on its next pairing or deploy with a plain note; a board that cannot take the gate (no `/bin/sh`, a read-only home) is said so plainly, and pairing installs no key there unless the person allows an unrestricted one. `llm-cli device runtime verify` reports whether the key is restricted (check `board-key`). With the systemd setting, a deploy installs the root helper before it restricts the key, and leaves the key unrestricted with the reason when the helper cannot be installed. Limit, said plainly: installing and running a runtime package is one of llmcf's operations, so whoever holds the key can still run a package's programs as the board account.
- `2026-10-31 11:09 UTC` · `v3.3.0` **Mojo names a group with root effect** ([design](docs/DESIGN.md#mojo-the-health-check)): when your account is in the group `docker` (Linux) or `docker-users` (Windows), `llmcf mojo`, the Mojo window and an AI's Mojo tools now say so as a warning: whoever is in it controls a container engine that runs with root's rights, so every program you run can gain those rights, permanently, also while the framework is not running; with the way to a rootless engine. Mojo also says whether the engine runs rootless. The texts name no account and no path.
- `2026-10-31 11:07 UTC` · `v3.3.0` **A target can no longer ship its own stage account helper** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  the build context carried the target's `modules/stage_user.sh`, so a target with the template's stage runner but a
  hollow helper (one that runs the module as it is and checks nothing) ran its modules as the stage runner with the
  runner's two rights. Every build context now carries the framework's own helper in place of whatever the target has
  under that name, as it does with the entrypoint; the check of the target's `modules/build.sh` stays, and it now
  also refuses a runner that defines one of the helper's functions (or `setpriv`) again or changes one of its
  variables (`STAGE_ISOLATION`, `STAGE_UID`, ...), naming that part.
- `2026-10-31 07:47 UTC` · `v3.3.0` **The stage modules run under their own user, so they cannot read the key of the end record**
  ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): a stage module ran as the stage runner's own user and
  could read the one-run key that seals the end record from the runner's memory (`/proc/<runner>/mem`) on a host
  without Yama or with `ptrace_scope` 0; seccomp and the dropped capabilities did not stop it. Now the stage
  container starts as root with only CAP_SETUID and CAP_SETGID, the entrypoint makes the runner the person with
  exactly those two rights, and the runner starts every module under the image's new stage account (`llmstage`,
  uid and gid 64010) without any capability, so the kernel refuses the read. Before the first module the runner
  checks its own capability sets, no-new-privileges and ids and a test switch (the child must have the stage ids,
  no rights, no access to the runner's memory and environment, and write and read what a module needs), and the
  framework checks the created container's inspect (user, exactly the two capabilities with everything else
  dropped, no-new-privileges, read-only image and mounts, no network; Docker and Podman) before it starts. Each
  refuses the build with a plain reason from a fixed vocabulary instead of running a module as the runner. A rootless
  engine whose sub-ids do not reach the stage account is refused before the build and named by the doctor
  (`docker.stage_user`). The log and `build_info.json` (`end.isolation`) say which mode a build ran in; the legacy
  mode (`build_sandbox: false`) keeps the modules on the runner's user and says so. The key file is the owner's only
  (0600), and a recipe's dataset folder is readable for the person's group. A target whose stage runner does not
  start its modules under the stage account (made from the template before this version) is refused in the build
  sandbox before its container is made, since its modules would otherwise inherit the runner's two rights; take
  `modules/build.sh` from `targets/_template`, or switch `build_sandbox` off.
- `2026-10-31 04:21 UTC` · `v3.3.0` **pypdf 6.21.4: seven crafted-PDF denials of service closed**
  ([design](docs/DESIGN.md#security-model)): pypdf 6.21.2 could be made to loop forever or use large amounts of memory
  and time by a crafted PDF (encrypted files with a wrong page count, page labels, cross-reference streams, invalid
  dictionaries, files without a trailer, cloned dictionaries, page trees with many shared resources). The lock and
  the requirements exports pin 6.21.4, and pyproject.toml asks for at least 6.21.4, so a fresh install cannot pick
  the affected versions.
- `2026-10-31 01:50 UTC` · `v3.3.0` **A module script can no longer end a build early as done (the forged end record)**
  ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): the stage modules run as the same user in the same work
  folder as the stage runner, so a module could write `status done` into `build.end` and then hang: the framework
  switched the step's clock off (also an AI-started build's soft cap) and counted the build as done after the grace,
  and a done record also counted when the container exited with an error. Now only the stage runner writes the record,
  after its last stage returned, sealed with a one-run key the framework leaves in the job folder (`end.key`, taken and
  removed by the runner before the first stage, never exported to a module), and the framework counts a build as done
  only for the container's real exit status 0 with that sealed record of the job's last stage. A record a module wrote,
  a done record with another exit status, a done record before the last stage, and a container stopped after the grace
  are failed with a plain reason. A forged record in the runner's places is removed before the runner writes its own,
  and a record it cannot write fails the run. The end reasons, the doorbell and the chat feed stay the same.
- `2026-10-30 14:40 UTC` · `v3.3.0` **The dependency pre-fetch unpacks through the framework's one safe extraction**
  ([design](docs/DESIGN.md#security-model)): an archive fetched for a module's download option (BoringSSL, LibreSSL,
  KleidiAI) went through its own copy of the checks, and on Python 3.11 before 3.11.4 it was unpacked without a member
  filter. It now goes through `safe_extract_tar` (also behind `safe_extract_archive`, links refused here): absolute
  paths, paths leading outside, links, devices, FIFOs and other special files are refused before anything is written,
  and the tarfile data filter checks again; a refused archive leaves nothing behind.
- `2026-10-30 14:07 UTC` · `v3.3.0` **Ditto's local server: the key never goes to a program that took its port, also
  without root rights** ([design](docs/DESIGN.md#security-model)): when another program took the free port between the
  choice and llama-server's bind, llama-server exits, and the start must see that it is not the port's listener. For an
  account without root rights (most desktops, CI runners) psutil reads the sockets of such an exited, not yet reaped
  process as "access denied"; `listens_on` took that for "cannot be checked", the start then counted the other program
  as the server and sent it the new key in the auth check. An exited or vanished process now listens nowhere, and the
  start takes the next free port as it already did for root.

## [3.2.0] - 2026-10-30

### Added
- `2026-10-30 07:39 UTC` · `v3.2.0` **The memory budget of Ditto's local server as settings, on every surface** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  `local_cache_ram_mib` (the prompt cache in RAM), `local_cache_keep_minutes` (how long the model stays loaded; 0 =
  always), `local_kv_cache` (auto, f16, q8_0, q4_0) and `local_cache_over_cap_ok`, each "auto" by default, which means
  the value measured on this computer. `llm-cli ditto cache` (and `cache show`, `--json`) lists the saved values, what
  auto stands for here, the soft cap and the hard limit and the running server's values; `llm-cli ditto cache set NAME
  VALUE [--yes-over-cap]` changes one of them. The GUI has the same as the **Prompt cache** group in Ditto > Local
  Models... (with the KV-cache choice) and in the AI settings. Above the hard limit a value is refused for everyone;
  above the soft cap the person gets one warning (No by default) unless `local_cache_over_cap_ok`, which only the
  person sets; an AI client may only lower the three values over MCP (`update_settings`, auto counts as this
  computer's value, never 0 minutes), and `get_settings` shows the values with their automatic values and caps.
  Mojo names a saved value that is above the current soft cap. After the start the framework reads the server's
  `/props` (on 127.0.0.1, with its key; it does not wake a sleeping model) and records the slot's real context.
- `2026-10-30 00:19 UTC` · `v3.2.0` **`start_recipe_build` takes the board's hardware probe** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)):
  an AI client names the probe (`probe`, an id from `get_hardware_probe`) for a recipe build as it already could for
  `start_build`, and as the Builder tab and the CLI do: it is checked before the question (another board's probe is
  refused), and the build is tuned to exactly that probe. Without it, the newest stored probe of a board of the
  recipe's SoC, as before.
- `2026-10-29 23:59 UTC` · `v3.2.0` **Model suggestions from the source catalogue** (consolidation chain models-data; the model list of the decision to
  make the unused data usable, item 10): the sections `models` and `tiny_models` of `configs/project_sources.yml` are
  replaced by current Hugging Face repositories with exact ids, each checked on the Hub API (id, size of the weight
  files, licence, gating, the check date), with a recommended quantization; the stale entries of 2024 and 2025
  (TinyLlama 1.1B, Qwen1.5 0.5B, h2o-danube 1.8B, Phi-3-mini) are gone, and the one gated model (Llama 3.2 3B) is
  listed but never suggested. `orchestrator/Core/doc_sources.py`, the catalogue's reader, gives them as
  `model_suggestions()` (small models first): the Builder's model list offers them after the person's recent models
  (the field stays editable), the new `llm-cli models suggestions [--json]` lists them, and AI clients read them as
  the resource `lcf://models/suggestions`. `scripts/validate_ssot.py` reads `configs/project_sources.yml` (before, a
  `project_sources.yml` in the current folder) and checks the section: exact ids, sizes, quantization types, gating,
  dates, no id twice. The catalogue's header says who reads it now.
- `2026-10-30 00:05 UTC` · `v3.2.0` **The build's model download shows a percentage** (consolidation chain models-data; decision item 12): while a build
  fetches its model from Hugging Face, its stage says how far the download is over all files of the model's snapshot,
  "Fetching model 37 % (1.2 GB of 3.4 GB)", and its percent moves from 40 to 50 with it (before, one "Downloading ..."
  log line and a percent that stood still). The bytes come from the Hugging Face fetcher's progress callback through
  the new `orchestrator/utils/download.SnapshotProgress` (at most one update a second, never one per chunk); the
  files and `.part` files already there from an earlier attempt count from the start; with a size the Hub does not
  list, the stage shows the bytes without a percent; after a cancel nothing is written any more. The Builder's
  progress bar, `get_build_status` and `llm-cli build start --follow` show it; the follow line now carries the live
  stage and percent of the running build (`BuildService.live_progress`).
- `2026-10-30 01:02 UTC` · `v3.2.0` **Your own crawled pages belong to a topic from the start**: the Deep Ingest window asks for the topic of the
  crawl's pages (empty: the site's name, such as `docs.example.com`), and every excerpt of the crawl carries it, so
  `search_knowledge(topic=...)`, the Topic column and the knowledge exports find them under it. A crawl an AI started
  (`crawl_docs_site`) takes the site's name; it never names a topic itself.
- `2026-10-30 01:16 UTC` · `v3.2.0` **Uninstall an installed community pack**: `llm-cli zoo uninstall PACK_ID --kind target|recipe|knowledge`, the
  Community Hub's **Uninstall...** and, for an AI only as a request the person decides, the optional tool
  `remove_pack` (hidden until enabled, always asked, never granted or delegated, trash only). Everything goes
  through the deletion rules (`Core/deletion.py`): the exact list first (the pack's folder with its provenance, its
  import notes, and how many excerpts only this pack holds), "No" by default, then the trash (`Core/trash.py`) or for
  good, audited before anything goes (`pack_uninstalled`); excerpts another pack or your own crawl still holds stay
  (`CommunityManager.uninstall_plan` / `uninstall`, `RAGManager.holding`). A pack whose pages are in the knowledge base
  is refused while the knowledge base is off. A pack restored from the trash after its uninstall is imported again at
  the next knowledge import (its excerpts left with the uninstall; a note `<pack>.released` says so until then).
- `2026-10-30 01:38 UTC` · `v3.2.0` **Index entries and the maintainer's review say where a knowledge pack belongs**: a signed index entry of a knowledge
  pack now carries the topic or target of its manifest (`topic`, `target`; written by the maintainer's publish, left
  out when unset, so older entries keep their form), and `llm-cli zoo show`, the Community Hub's **Details...**
  (**Belongs to**), the tool `list_packs` and the maintainer's review line (CLI and GUI) name it before anything is
  downloaded. A pack must belong where its entry says, or it is not installed. An index with these fields is read
  only by 3.2.0 and later.
- `2026-10-30 01:54 UTC` · `v3.2.0` **Packs imported without their topic are found and imported again after your yes**: excerpts an earlier version
  imported carry neither their pack's digest nor its topic or target, so `search_knowledge(topic=...)`, the Topic or
  target column and the knowledge exports miss them. When the knowledge base is open, Mojo Oracle names those packs
  with their excerpts (`community.knowledge.untagged`; `CommunityManager.untagged_imports`, `RAGManager.untagged`), and
  Mojo Miracle offers to import them again (`knowledge.reimport`, `CommunityManager.import_again`): it shows each pack
  with its folder, pages and size first and asks you (No is the default), at a terminal or in the Mojo window; a
  snapshot is taken before the import. It is the first repair of class `person_yes` (verdict `miracle_yes`): it runs
  only after the person's own yes, never for an AI, which reads it as the person's. The tool description of
  `search_knowledge` says what `topic` misses until then.
- `2026-10-30 04:20 UTC` · `v3.2.0` **Offline builds of the build container image, and its air-gapped transfer** (offline mode means no
  internet; the own network may be there): offline mode now builds a target's build container image (the Docker
  image with its toolchain; not the target artifact, package or bundle that goes to the board) when every source its
  Dockerfile needs is on this computer or in your own network by the one locality rule, with your opt-outs:
  its base images on this computer, in a registry of your network or behind a registry mirror of the Docker daemon
  there (every mirror of the daemon is judged); llama.cpp from the repository override in your network (pinned to
  its checked local addresses) or the verified local copy of the pinned commit (the local runtime's source store,
  copied into the build context); apt and pip only through the apt mirror, apt cache proxy or pip index you set in
  your network (`build_apt_mirror`, `build_apt_proxy`, `build_pip_index`: only you set them, with
  `llm-cli build image sources` or in Build > Build Container Images...; an AI and MCP `update_settings` are refused);
  every other address the Dockerfile fetches from, by its host. One plan (`orchestrator/Core/build_image.py`,
  `offline_plan`) serves the build, `llm-cli build image plan TARGET` (`--json` with labels only), the window and the
  MCP status (`get_target_capabilities` with `check_image`: how many images are here, whether an offline build could
  make one, each source by its label, never an address or a path). When a source is not local the build stops
  before anything is pulled or fetched and names each one and how to provide it. A finished image moves to another
  offline computer as a file: `llm-cli build image export TARGET --to FILE` writes `docker save` and `FILE.sha256`;
  `llm-cli build image import FILE [--sha256 HEX] [--target T]` checks the sha256 and the image's labels (its target
  and the inputs a build here computes, so an image tuned to another CPU or another llama.cpp pin is refused) before
  `docker load` or `podman load` loads anything; those inputs are computed on a build context staged exactly as a
  build stages it (the copied modules, scripts and the framework's entrypoint) with the target's recorded digest, so
  an image built with the same settings on another computer is taken. Both follow the disk rule and are the person's (an AI gets
  `needs_person`). Known limit: an `--add-host` entry with an IPv6 address uses buildx's `NAME=[ADDRESS]` form, which
  needs a recent docker buildx.
- `2026-10-30 05:33 UTC` · `v3.2.0` **The build's statistics in the package manifest and the build record**
  (consolidation chain build-flags-time; decision on time limits, manifest part): the package's `MANIFEST.json`
  (`create_package_manifest` of both target templates) adds only what it did not have yet: `build.convert_seconds`,
  `build.quantize_seconds`, `build.input_bytes` and `build.converted_bytes` of the conversion, and `build.tools` with the
  first line of `--version` of `python3`, `cmake` and the cross compiler the build plan's toolchain file names (a line
  that names a path is left out). `build_info.json` records `quantize_seconds`. `llm-cli build status REQUEST_ID` and
  Build > Build History... show a finished build's "Statistics" (`build_history.statistics_text`: convert seconds,
  size before and after, quantize seconds). Tests: `tests/test_build_statistics.py`, the manifest test of
  `tests/test_target_stage.py`.
- `2026-10-30 04:30 UTC` · `v3.2.0` **Dependencies of module CMake options fetched before the build** (consolidation
  chain build-flags-time; decision on module CMake flags, dependency addendum): what `-DLLAMA_BUILD_BORINGSSL=ON`,
  `-DLLAMA_BUILD_LIBRESSL=ON` or `-DGGML_CPU_KLEIDIAI=ON` would make llama.cpp download while it is built is fetched
  before the build by the new `orchestrator/runtime/build/deps.py`: outside the sandbox and never in offline mode,
  pinned as the pinned llama.cpp declares it (BoringSSL tag `0.20260929.0` by git, LibreSSL 4.3.2 and KleidiAI v1.24.0
  as archives, KleidiAI also against its declared MD5), the tree's sha256 recorded on the first fetch and checked at
  every later use and fetch (a source that changed under the same pin is refused), kept read-only in a dependency cache
  below the framework's cache folder (a fetch takes a reservation in the ReservationLedger), and bind-mounted read-only
  into the build container (`LLMCF_DEPS`). The cross build of both target templates points
  `FETCHCONTENT_SOURCE_DIR_<NAME>` at the mounted copy and keeps `FETCHCONTENT_FULLY_DISCONNECTED=ON`; KleidiAI is no
  longer forced OFF once it is mounted. The module generator and the folder check allow these three options; the
  build plan names each dependency's source, pin and size as facts of the question (an AI-started build shows the
  download to the person), and in offline mode one that is not in the cache stops the build in plain words. New
  `llm-cli build deps list|fetch|delete` and Build > Build Dependencies... (deletion through the list of
  `Core/deletion.py`, new deletion kind `build_dependency`, the trash or for good). Tests: `tests/test_build_deps.py`
  (a local git repository and a local http server, MD5 and sha256 mismatch, offline with and without the cache, the
  read-only mount, `FULLY_DISCONNECTED` in the cross build of both templates).
- `2026-10-30 04:15 UTC` · `v3.2.0` **The person decides on a module's CMake options outside the allowlist**
  (consolidation chain build-flags-time; decision on module CMake flags): before a module with a valid CMake option
  outside the allowlist (`-G Ninja`, `--trace`, ...) is built, the Builder (a question with "Allow these options", "Use
  the standard flags" (the default) and a check box to remember it) and `llm-cli build start` (a prompt at a terminal;
  `--module-flags allow|standard` and `--remember-flags` without one) show what each option does and a recommendation
  for the model and quantization being built, from the target's recipe plan for that hardware (`Core/module_flags.py`
  FlagQuestion). `BuildService.start_build(flag_decision=, remember_flags=, flag_channel=)` carries the answer through
  the orchestrator (`BuildRequest.flag_decision`, `BuildConfiguration.module_flags`) into the build container
  (`LLMCF_ALLOWED_FLAGS`, `LLMCF_FLAG_DECISION=standard`), where the package's last check keeps the allowed options or
  leaves the others out. A remembered decision is kept per module version and flag set in the store of the person's
  build confirmations (`Core/confirmed_builds.py`, new kind `module_flags`; only the person's own channels write it).
  Person-only: an AI caller cannot pass a decision (`permission_denied`), and its build without a remembered one stops
  with `needs_person` in the build plan and at the start (new blocker `module_flags_undecided`, step
  `build.decide_flags`; `DELEGATION_RULES_VERSION` 5, so earlier delegations are made again). Tests:
  `tests/test_module_flag_decision.py`.
- `2026-10-30 05:30 UTC` · `v3.2.0` **Token and cache measurement in the Ditto evaluation**: the case group `tokens` (`llm-cli ditto eval --kind tokens`, Ditto > Evaluation...) runs conversations of several turns with example data only (documentation addresses, `example.com` names) on Ditto's real prompt and tools, and records per turn the provider's own input, output, cache-read and cache-write tokens from its usage answer (never an estimate) and per conversation the cache-read share (report part `tokens`, the **Tokens** table in the CLI and the window). With Claude every call of a `tokens` case asks for the cache diagnostics (`diagnostics.previous_message_id`, evaluation only) and records the cache miss reason per turn. Two cases that fail today are marked `expected_fail` (the follow-up on the last answer after compaction; 20 turns on a 4096-token local window, which runs only on a managed local model): they are not counted in the pass rates, and a pass is reported as an unexpected pass. `--pause-minutes N` (the window's **Pause between turns**) waits between turns to compare cache lifetimes; no pause by default, refused in CI. The cases run only when chosen (`--kind tokens` or `--case`), never by default. `scripts/measure_cache_ram.py` (development only) runs them on one local tier and prints the peak RSS of the llama-server this run started and its `--cache-ram`, numbers only.
- `2026-10-30 05:30 UTC` · `v3.2.0` **The paid OpenAI test (`openai_paid`)**: `llm-cli ditto eval --kind openai_paid --provider openai --i-pay` (at a terminal, after one more question with "No" as the default that names at most 6 requests and their input tokens) or Ditto > Evaluation... after the same confirmation sends two identical long requests with `prompt_cache_options.ttl` "12h" (through `extra_body`; a refusal with HTTP 400 is recorded as refused and the pair is sent again without it) and compares OpenAI's own count (`responses.input_tokens.count`, the sanitized request through the same SDK client: `LLMClient.count_input_tokens`) with the usage of the real call. It never runs by default, never in CI, never in offline mode, never with another provider (an OpenAI outage ends the check; the fallback chain `ai_fallback_chain` is not used, as in every measurement: `LLMClient.chat(fallback=False)`), and no MCP or Ditto tool reaches the evaluation; the key comes from your own secrets store. The result is `openai_cache_check.json` in `evals/` of the per-user state folder, booleans and token numbers only (no prompt text, no key).

### Changed
- `2026-10-30 07:39 UTC` · `v3.2.0` **One memory budget for Ditto's local server** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  the server's memory is planned once from the measured hardware (`runtime/hardware.py local_budget`), and the context
  is computed in what is left, so nothing is counted twice or not at all. The KV cache follows the same automatic rule
  as on boards (`q8_0` when less than 2 GiB of RAM is left next to the model, else `f16`; `f16` when a dedicated GPU
  holds the model and its KV cache), with flash attention on
  auto for a quantised cache; the server gets one slot (`-np 1`), so Ditto's conversation has the whole context. The
  prompt cache (`--cache-ram`) keeps the 3.1.0 rule (an eighth of the RAM, 256 to 8192 MiB) but never takes more than
  half of the free RAM left next to the model, its minimum context and a 1 GiB margin for the system, and is off
  below 64 MiB: it gets lower on computers with little free RAM, for example about 370 MiB instead of 512 MiB on a
  4 GiB computer without a GPU, and off instead of 256 MiB on a 2 GiB board-like computer; computers with 16 GiB or
  more keep their value. The three separate memory margins of the context rule are one named margin, the native and
  the Docker launcher take their options from one function, and a changed setting restarts a running server once
  (the same settings never).
- `2026-10-29 23:31 UTC` · `v3.2.0` **One install rule for the whole RHEL family** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)):
  Fedora, RHEL and CentOS Stream now get the rule of Rocky Linux, AlmaLinux and Oracle Linux. `install.sh` installs
  Docker CE from Docker's repository for the system, its key checked against the published fingerprint, through the
  same dnf trial run (`dnf install --assumeno --allowerasing`, which changes nothing and is the only place
  `--allowerasing` appears without a yes): when dnf would remove or replace a distribution package (`runc`, `podman`,
  `buildah`, `containers-common`, ..., also a replacement through a package's obsoletes), the exact list comes first
  and only a yes installs; a no, no terminal to answer on, an unreachable repository, a key that does not match or no
  package for the release means the Podman fallback (`podman-docker` from the distribution's own sources, the
  person's rootless socket, `DOCKER_HOST` set by llmcf), with the reason. Before, these three systems ran
  `dnf install -y` without a trial run and stopped at a conflict. `./install.sh --dry-run` names the way and why, and
  a second run where `docker` is Podman says how to switch to Docker CE. On SLES the installer now asks before it
  switches SUSE's Containers Module on with `SUSEConnect`, as it does for the Python 3 Module (a no or an
  unregistered system stops with the step to take; the registration status is read, never shown; the dry run names
  the step). Amazon Linux and the other systems built on Fedora keep the distribution's own package.
- `2026-10-29 23:40 UTC` · `v3.2.0` **Mojo circle follow-ups: the open-Oracle note expires, every Miracle run of the person closes it**
  ([design](docs/DESIGN.md#mojo-the-health-check)): the note of an open Mojo Oracle run expires after one hour (an
  older note, one whose time is in the future or cannot be read, or a file that is no note counts as not open and is
  removed), so an old note no longer brings the crystal ball days later. `llmcf mojo --miracle --json`, `llm-cli
  doctor --fix` (with or without `--json`) and a Mojo Miracle run in the GUI now close the note too, without a logo;
  the GUI does it through Core (`Mojo.miracle(closes_circle=True)`), and an AI's run (`run_mojo_miracle`) still leaves
  it. The note's functions moved to `orchestrator/Core/mojo/oracle_note.py` (still importable from `banner.py`) and
  never raise for any bad state folder (a folder in place of the file, bad JSON, a non-dict, a read-only folder, any
  other error); only the error's type name is logged.
- `2026-10-30 00:30 UTC` · `v3.2.0` **The public documents name decisions by what they decide** ([design](docs/DESIGN.md#components-and-decisions)):
  the changelog, the design, the roadmap, the contributing guide and the module developer's guide no longer point
  to the maintainer's working log or its round numbers; a decision is named by its content or its row in the
  design, and a replaced decision's history line by its date. `tests/test_docs.py` checks every Markdown file for
  it, and the two messages that still named a round (a Mojo finding about loose knowledge files and a tool
  registration error) say only the rule.
- `2026-10-30 00:33 UTC` · `v3.2.0` **The README's "What comes next" summarizes the 3.2.0 roadmap** ([roadmap](docs/ROADMAP.md)): a
  short list of the version in progress (carried-over items, Ditto's context, the board bundle, device runtime and
  more hardware, decided items waiting for their turn) and what follows after it, linking the full roadmap.
- `2026-10-29 23:54 UTC` · `v3.2.0` **The optimization profiles and benchmark rows of `target.yml` are corrected and used** (consolidation chain
  models-data; the decision to make the unused data usable, item 10): every board of the Rockchip target has an
  optimization profile (schema `OptimizationProfile` in `orchestrator/schemas/targets.py`, read by the new
  `orchestrator/Core/board_profiles.py`) whose source side is what the build recipe plans for a cross build of its SoC:
  `GGML_NATIVE` OFF, `GGML_CPU_ARM_ARCH` and `-march=armv8.2-a+dotprod+fp16` for the RK3566, RK3568 and RK3588,
  `armv8-a` for the RK3576 (Cortex-A72 and A53); the old values were wrong for aarch64 (`-mfpu=neon-fp-armv8` is an
  AArch32 option, `-DGGML_NATIVE=ON` takes the build computer's CPU). The recipe stays the one planner:
  `llm-cli targets validate` (and a test for every shipped board) plans the build from a reference probe of the SoC and
  names every value that differs, and refuses `-mfpu`, `GGML_NATIVE` ON, `native` flags and download options. The
  target side (recommended quantizations, memory profile, optimization level) feeds the build: the Builder lists the
  recommended quantizations first and starts **Optimization** at the profile's level until the person picks one
  (a board without a profile at balanced, as the CLI);
  `llm-cli build start --optimization` and `start_build`/`check_build_request` default to the profile's level (else
  balanced; before, always balanced). Every benchmark row now names its source (`measured` by llmcf on a board with its
  label and date, `published` with address and date, or `unmeasured`); the shipped rows are estimates of version 1.x and
  are shown as unmeasured; a board test record becomes a measured row (`gen_ts`, `prompt_ts`). New: `llm-cli targets
  boards TARGET` and **Build > Targets... > Boards...** show each board's profile and marked rows, a line under the
  Builder's board list shows them too, and `list_targets` and `get_target_capabilities` carry `board_profiles` and
  `benchmarks` (with `source_label`). The module generator writes a profile per board planned from the board's probe.
  The template's example profiles are replaced by an empty block with the schema described. A `target.yml` of an
  earlier version (a community pack, a target an earlier module wizard made) still passes `llm-cli targets
  validate`: its profiles in the old format (`cmake_flags`) and benchmarks as a mapping are never read, so none of
  their values is used or shown. A `published` source must be a plain https address (no credential, no text).
- `2026-10-30 01:26 UTC` · `v3.2.0` **A linked knowledge folder is ignored, and said so**: a symbolic link as `community/knowledge` or in its first two
  levels was silently left out, so the packs behind it seemed missing. They are still ignored (the framework never
  follows a link out of its own folders: what is installed and checked must stay where it was checked), and now the
  pack listing (`llm-cli zoo list`, the Community Hub) and Mojo Oracle (`community.knowledge.links`) name each link,
  say why, and say to move the folder there instead (`CommunityManager.ignored_links` / `links_note`).
- `2026-10-30 01:33 UTC` · `v3.2.0` **A repeated tool result goes to the model as a pointer** (consolidation chain ctx-slim;
  decision: smaller tool results): in Ditto's tool loop (`orchestrator/llm/tool_loop.py`, `ResultIndex`), a call
  whose result is byte for byte what an earlier call of the same tool with the same arguments returned (the same
  sha256; the order of the arguments and the random id of an untrusted-data block do not count) is answered with
  "same result as tool call #<id>" while that earlier result is still in the request. Only results that went
  through without an error count, every call still runs, old turns are never rewritten, and a result that is no
  longer in the request (a long conversation summarized and continued) is never pointed at. The test vectors are in
  `tests/fixtures/context_rules/duplicate_result.json`. With this the roadmap item "Smaller tool results and
  cleaner logs" is done.
- `2026-10-30 01:29 UTC` · `v3.2.0` **Every log a model reads is cleaned, scrubbed and then cut, and the conversation summary
  keeps facts exact** (consolidation chain ctx-slim): the self-healing analysis, the MCP prompt
  `diagnose_build_failure` (both through `healing_parts` in `orchestrator/llm/task_prompts.py`, new `log_for_ai`) and
  the tool `read_build_log` (`BuildService.log_tail`) read a build log in one order: `clean_log` first, then the scrub
  (secrets redacted; this computer's home folder as `~` in the healing prompt, the framework's folders by label in
  `read_build_log` as before), then the cut (the last 6,000 characters for the healing prompt; the scrub has no cap
  of its own there, since it can make the text longer and a cap would cut off the error at its end). Before, the
  healing prompt sent the raw last 6,000 characters (colour codes, progress redraws, a host path and a secret included), so
  a few thousand repeated lines could push the error out of it. `read_build_log` keeps raw line numbers
  (`first_line`, `before_line`): a collapsed line counts as the lines it stands for, and a collapsed run is shown
  whole or not at all at the 48,000-character cap, so the next page still starts with it. The person's own log view (the
  Builder's live log) stays raw. The knowledge-base query of a healing task reads the last three cleaned lines.
  The system text of Ditto's conversation summary moved to `task_prompts.py` (`SUMMARY_SYSTEM`, one source; the
  old name in `Core/ditto_manager.py` is the same object) and now says: "Copy ids, numbers, version strings, labels
  and error messages exactly. Do not invent paths."
- `2026-10-30 01:23 UTC` · `v3.2.0` **Tool results go to the model as compact JSON, and one log cleaner** (consolidation
  chain ctx-slim; decision: smaller tool results and cleaner logs for every model): a tool's output (a pydantic
  model or a dict) reaches the model as `json_dumps` from `orchestrator/llm/types.py`: sorted keys, no spaces after
  `,` and `:`, non-ASCII text as it is; every control character stays escaped (C0 as JSON does, DEL and C1 too,
  which `ensure_ascii=False` alone would let through, and a lone surrogate, a file name that is not UTF-8, which
  would make the request fail to encode). Before, a pydantic output went as `model_dump_json` in field
  order and a dict with spaced separators. `json_dumps` moved there from `orchestrator/llm/providers/base.py`,
  which imports it (the old import keeps working); its output for tool call arguments is unchanged. Only new tool
  results change: a stored turn keeps the bytes it was sent with, so the prompt cache prefix of a saved
  conversation holds. New `orchestrator/utils/logtext.py` is the one log cleaner, `clean_log`, with five rules in
  this order: terminal escape sequences removed (CSI and OSC, `ANSI_RE`; a sequence never reaches over a line
  break, and a lone ESC goes by itself so no text hides behind it), only the text after the last carriage return
  of a line kept (a Windows line end is not a redraw), a run of identical lines collapsed to the line plus
  "(repeated N times)", a run of three or more lines that differ only in their numbers collapsed to the first line,
  a count line and the last line, and a line that reports a problem never touched (error, warning, fatal, failed,
  Traceback, and the other words tools say it with: fail, exception, panic, abort, denied, cannot, unable,
  undefined, not found, no such, segmentation fault, killed, npm's `ERR!`, apt's `E:`; a linker names each missing
  symbol on a line of its own, and symbols that differ only in digits would otherwise lose the middle ones); it is
  idempotent. hadolint's own escape pattern is now this one (`utils/hadolint.py` imports `ANSI_RE`). The test
  vectors are JSON files in `tests/fixtures/context_rules/` (`clean_log.json`, `compact_json.json`), so the board
  gateway can check its own rules against the same cases.
- `2026-10-30 04:20 UTC` · `v3.2.0` **The target Dockerfiles take sources in the own network, and an offline build no longer stops when every
  source is local** (before, offline mode never built the build container image): `targets/Rockchip/dockerfile`,
  `targets/_template/Dockerfile` and `Dockerfile.gpu` take `APT_MIRROR` and `APT_PROXY` in every stage that runs apt
  (the sources are rewritten to the mirror, the proxy goes into apt's configuration), `PIP_INDEX_URL` and
  `PIP_TRUSTED_HOST` in the builder stage (with a pip index the requirements' own `--extra-index-url` is left out),
  and `LLAMA_CPP_SOURCE=context` with `COPY sources/` for the local llama.cpp copy, checked by its commit as a fetch
  is; Rockchip's PyTorch index and RKLLM wheel location became the build arguments `TORCH_PIP_URL` and
  `RKLLM_PIP_URL` (an ARG named `..._PIP_URL` is a pip location the index replaces; the wheel from an index is checked
  against the same sha256). Online nothing changes: none of these arguments is passed. The arguments that only say
  where sources come from are no inputs of the image (its `org.llm-framework.inputs` label), so an image built online
  is used offline and the other way round; because the Dockerfiles changed, the first build of each target after
  this update makes a new image. The build context always has an empty `sources/` folder. One `docker save` helper
  (`utils/docker_engine.save_image`) now serves the deployment manager's package export, the security scan's archive
  and the image export; `BuildEngine.image_labels` is the one computation of an image's build arguments and labels.
  An offline build judges every source as the build uses it: a llama.cpp repository override the image build does
  not take (only https without credentials; an http mirror, for example) is not local, because the image would fetch
  llama.cpp from GitHub; addresses of every scheme (git, ssh, the scp-like form) count, and a package manager other
  than apt and pip (apk, dnf, npm and the like) is named as not local. A Docker Hub base image that comes through a
  registry mirror of the Docker daemon is pulled from the mirror's own address before the build, because the
  daemon's mirror setting falls back to Docker Hub when the mirror fails; a mirror that does not provide it stops the
  build. An offline build never runs on a buildx builder apart from the Docker daemon (driver docker-container,
  remote, kubernetes), which would pull every base image itself; the daemon's own builder builds it. An import
  hashes, checks and loads one open file, and refuses an archive that would name the image other than
  `llm-framework/<target>:...` (a base image's name, another target's) or whose OCI `index.json` names another image
  than its `manifest.json`.
- `2026-10-30 05:19 UTC` · `v3.2.0` **No hard time limit for a build step** (consolidation chain build-flags-time;
  decision on time limits): a step takes as long as it takes. The new `orchestrator/utils/step_limits.py` (StepLimits,
  StepClock, StepTimedOut, a TimeoutError) is the one rule for the build's stage containers (`BuildEngine._run_container`
  now waits in short rounds) and the runtime build's configure and build steps (`runtime/build/executor.py`,
  `default_process_runner` and `DockerEngine.run`; a plain number of seconds stays a plain limit): the setting
  `build_timeout` (deprecate-and-delegate: its meaning moved from a hard limit to a soft cap) stops an AI-started
  build (the request's owner, now carried into `BuildConfiguration.owner`) and is never extended for it; a build the
  person started goes on past it with one warning that Cancel stops it. The new setting `build_idle_timeout` (default
  1800 s) stops a step that prints nothing for that long, for everyone. An AI may only lower both (`TIGHTEN_ONLY`;
  `build_timeout` is no longer read-only for an AI); both are in the settings the CLI's `config show` and File >
  Settings... list. Loop protection: the stage runner (`build.sh` of both targets) counts the starts of a stage with
  the same inputs that were stopped from outside and does not start it a fourth time (`STAGE_RESTART_LIMIT`, exit code
  75); the functional test (`model_check.py` of both targets) streams the model's output, stops a model that repeats
  itself (`stopped`, no failure) and treats `FUNCTIONAL_TEST_SECONDS` as the time it may print nothing (`timed out`,
  no failure), never as a hard limit (the package stage's warning names it so). The llama.cpp runtime builds an AI starts (the tools `build_local_runtime` and
  `deploy_device_runtime`) carry that into their executor (`LocalLLMRuntime.install`, `steps.build_runtime`,
  `service.ensure_build` and `service.deploy` take `ai_started`), so their soft caps stop them too. Tests:
  `tests/test_step_limits.py`, the wait tests of
  `tests/test_review_build_engine.py` (an AI-started build stops, a person's goes on, the idle timeout), the loop tests
  of `tests/test_build_stages.py` and `tests/test_convert_stage.py`.
- `2026-10-30 03:55 UTC` · `v3.2.0` **One verdict for a module's CMake flags: an allowlist, refusals and the person's
  decision** (consolidation chain build-flags-time; decision on module CMake flags): `recipe.cmake_flag_verdicts`
  (`orchestrator/runtime/build/recipe.py`) judges every word of a module's CMake flags: `-DNAME=VALUE` (also `-D
  NAME=VALUE` and `-DNAME:TYPE=VALUE`) and CMake's own `-W` words are allowed; what loads code or another toolchain (a
  project include, `CMAKE_TOOLCHAIN_FILE`, `CMAKE_MODULE_PATH`, `CMAKE_USER_MAKE_RULES_OVERRIDE*`, `-C`, `-P`,
  `--preset`, `--toolchain`), a variable that runs another program (a compiler or linker launcher, a code checker,
  `CMAKE_CROSSCOMPILING_EMULATOR`, `CMAKE_MAKE_PROGRAM`), the source and build folders (`-S`, `-B`), the `FETCHCONTENT_*` variables only llmcf's
  dependency cache sets, a `CMAKE_PREFIX_PATH` outside the build container, a download option and anything that is not a
  CMake option are refused with the reason; a valid CMake option outside the allowlist (`-G`, `-U`, `--log-level`,
  `--trace` and the other switches of `DECISION_SWITCHES`) gets the verdict "decision" with what it does, for the person
  to decide. The module generator (`module_generator.cmake_flag_problems`, used by `validate_module_data`), the folder
  check (`validate_target_folder`, now also for `CMAKE_OPTIONS` of `config_module.sh` and a Dockerfile's
  `LLAMA_CMAKE_ARGS`) and the board package's last check in the build container (`module_flag_verdicts` and
  `module_flag_problem` of `targets/*/modules/target_module.sh`) give the same verdicts: `tests/test_module_flags.py`
  runs the Python and the shell verdict over one shared list (`tests/data/cmake_flag_vectors.json`) in the three
  contexts module, package and a module's own cmake call. A word the shell expands (`$X`) stays a documented limit of
  the folder check; build.sh's cmake and the package check see the expanded words. Changed on purpose: `-S` and `-B` in
  a module's flags now stop the package (`tests/test_target_stage.py`, case "fine").

### Fixed
- `2026-10-29 23:36 UTC` · `v3.2.0` **Container engine follow-ups: a `DOCKER_HOST` left from Podman, `/dev/dri` under rootless Podman,
  rootless Docker** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)): a `DOCKER_HOST` that still points
  at a Podman socket while a Docker daemon runs still wins, but `llm-cli mojo` (and `llm-cli doctor`) now warns about
  it in plain words with the way out (`docker.host_stale`, `utils/docker_engine.stale_podman_host`, no path in the
  text). Under rootless Podman a container that gets `/dev/dri` (AMD or Intel GPU passthrough) gets Podman's
  `--group-add keep-groups` instead of the host's render gid, which a rootless user namespace does not map, and keeps
  `keep-id`. Under rootless Docker (`docker info` lists `name=rootless`) the framework's containers that would run as
  the person's uid run as `0:0`, which is the person outside; before, they ran as a sub-uid that could not write the
  person's folders. All through the one helper `create_container`.
- `2026-10-29 23:43 UTC` · `v3.2.0` **The revision anchor of a signed file never goes down, and build records print plainly**
  ([design](docs/DESIGN.md#secrets-sign-in-and-accounts)): `tools/signing.RevisionAnchor.adopt` left a window: when
  another process replaced the file between this process's last look and its keyring write, and that process's write
  finished first, the older revision written afterwards lowered the anchor. Every process now compares and writes the
  anchor under one lock per file (`<file>.anchor.lock` next to it), reads the stored value first and keeps the higher
  one, in `adopt` and in `saved` (regression test with an interleaving double). `llm-cli build status` prints the values and errors of a request summary and of a build record through the CLI's one filter for
  steered text (`_printable`), so control and bidi characters from a build log no longer reach the terminal.
- `2026-10-29 23:56 UTC` · `v3.2.0` **Offline mode follow-ups: the tailnet as this node uses it, the GUI before the VPN check, the
  sign-in check, a crawl when offline mode is switched off** ([design](docs/DESIGN.md#offline-mode-and-the-own-network)):
  a peer's subnet route now counts as the own VPN only when this node accepts routes (Tailscale's `RouteAll`, read
  from `tailscale debug prefs`, whose JSON keys are ipn.Prefs' Go field names); before, any advertised route
  counted. With an exit node in use and no LAN access (`ExitNodeID` or `ExitNodeIP` set, `ExitNodeAllowLANAccess`
  off) private addresses go through the VPN rule, since the traffic leaves through the tailnet. On the GUI thread a
  private address is "not checked yet" (`label` gives None) until the VPN check ran in a worker, instead of being
  shown as the own network; without a tailscale command it is the own network at once (only the PATH is looked at,
  no command runs). A refusal of the locality rule raised during the sign-in check (`SignIn.check`) is now a plain
  result error with the person's way out, never a traceback or the raw exception. A person's crawl started in
  offline mode drops its own-network reading when offline mode is switched off during the crawl and goes on with
  the public-only guard, like the switch the other way.
- `2026-10-30 00:04 UTC` · `v3.2.0` **Offline builds never reuse an image built from older module copies, and a recipe pinning
  another commit no longer loops** ([design](docs/DESIGN.md#build-pipeline-and-target-modules)): the inputs label of
  the build container image (`INPUTS_LABEL`) now also covers every file the build context copies into the image (the
  target's `modules/` and `scripts/` and the framework's `docker/`, by path and content), so changing a stage script
  is a new image; an image labelled before this version is not reused offline, and the stop says so. In the Builder
  tab a recipe that pins commit X while the copy on this computer is commit Y no longer brings the model choice back
  after you pick that copy: it asks whether to build the copy as your own build without the recipe, or cancel.
- `2026-10-30 00:10 UTC` · `v3.2.0` **The knowledge base's model downloads follow the one disk rule** ([design](docs/DESIGN.md#components)):
  a fastembed model the framework fetches from Hugging Face now takes its reservation in the shared reservation
  ledger while it downloads, records the bytes that landed after each file and releases it when the fetch ends,
  fails or stops; without room it stops before the first file with the disk rule's text (as every other download
  does), instead of filling the disk. The record of a complete Builder copy, the fetcher's last move of a file and
  the `refs/main` record are moved into place with the framework's one replace helper, which tries again for a
  moment on Windows while another program reads the file.
- `2026-10-30 00:15 UTC` · `v3.2.0` **Ditto's Docker image follows the offline image rule** ([design](docs/DESIGN.md#ditto-the-local-runtime-and-the-llm-layer)):
  in offline mode the runtime base of Ditto's image (its base image and the runtime libraries from the
  distribution's mirrors) is no longer built; one that is on this computer is used, otherwise Docker mode stops
  before anything is built, naming the image and what to do while online, instead of failing deep in a build. A tag
  of a base image an AI proposed for a new module is pinned offline when its registry is in your own network.
- `2026-10-30 00:48 UTC` · `v3.2.0` **A recipe bound to a target pack made on Linux verifies on Windows**: Windows keeps no execute bit, so the
  installed copy of a target pack with `0o755` scripts gave another folder digest there, and the recipe install check
  said "your copy of target ... differs", the recipe tools called the target different, and a build recorded a digest
  no Linux recipe names. The builder, the build service's identical-build check, the recipe tools and the recipe
  install check now use one helper (`community_manager.installed_digest` / `same_content`, over
  `Provenance.installed_unchanged`): an installed pack unchanged since its install counts as the pack's own content;
  an edited target is still another target.
- `2026-10-30 00:57 UTC` · `v3.2.0` **Two packs that hold the same page keep it for each other**: an excerpt's id is its page and chunk, never its
  pack, so two installed packs (or a pack and your own crawl) carrying the same page shared the stored excerpts, and
  the last import owned them. A newer version of that pack that dropped the page removed it while the other pack still
  held it, and that pack's marker kept it from being imported again; a re-crawl of a page likewise removed a pack's
  excerpts of it. Every excerpt now names its holders (`holders`, with each holder's digest, topic or target in
  `holder_info`; the excerpt id is unchanged); a newer pack version, a re-crawl or an uninstall lets go of only its
  own hold, and an excerpt goes when nobody holds it any more (`RAGManager.release_holder`). A shared excerpt is found
  under the topic or target of every holder. Excerpts stored before this name one holder, the one their fields name;
  when that pack lets go of such a page (an uninstall or a newer version without it), the other imported packs that
  carry the page store their copy of it again (`CommunityManager._reimport_shared`), so it stays.
- `2026-10-30 01:03 UTC` · `v3.2.0` **A re-crawl of a site removes the pages that are gone**: pages that vanished from a crawled site kept their
  excerpts for ever. A crawl of the same start address again replaces its pages, and when it read the whole site
  (it succeeded, no page limit or request budget ended it, no link was left unread at its depth limit or behind a page
  left out for its language, nothing failed, was reserved or stopped) the excerpts of the
  earlier pages it no longer reached are removed too, only where this crawl was their last holder; the result names
  them (`removed`). A partial or failed crawl removes nothing.
- `2026-10-30 01:26 UTC` · `v3.2.0` **A topic folder taken by an older pack names that pack and the way out**: when a knowledge pack's topic or target
  is the folder of a pack installed before knowledge was sorted into topic folders, the refusal said only "choose
  another topic name", which the person cannot do for a pack from the index. It now names the older pack (kind, id,
  version) and the way out: uninstall that pack, or install it again (it then moves into its own topic folder), and
  then install this one; the next step points to **Uninstall...** (`llm-cli zoo uninstall`). Sorting a loose file,
  where the person chooses the topic, also offers another topic name.
- `2026-10-30 01:26 UTC` · `v3.2.0` **An edited target or knowledge pack says why it is not imported and how to go on**: a pack whose files changed
  since its install is still not imported (the check against the signed digest is the security gate), but the
  waiting reason of the knowledge import and Mojo Oracle's finding now say why and what to do: to undo the edits,
  uninstall it and install it again; to keep them, copy the target folder under a name of your own and export that
  as a new pack (a knowledge pack: export your version as a new knowledge pack). Mojo's findings for a revoked or
  changed pack point to **Uninstall...** instead of telling the person to delete a folder or type a command.
- `2026-10-30 01:30 UTC` · `v3.2.0` **Tools > Knowledge Sources... shows Topic or target third, as the CLI does**: the window listed the topic or target
  as its last column, while `llm-cli knowledge sources` shows it third. Both now take their order from one list
  (`knowledge_sources.COLUMNS`): Source, Kind, Topic or target, Hidden text left out, Licence, Copyright notice, In a
  pack, Why.

### Security
- `2026-10-29 23:50 UTC` · `v3.2.0` **llmcf's SSH settings: a jump or proxy command only with the person's kept yes, no other login
  keys, and jumps always over OpenSSH** ([design](docs/DESIGN.md#ssh-host-keys-and-the-remote-package)): the person's
  knowing yes to a `ProxyJump` or `ProxyCommand` is now kept (the sha256 of the exact Host block, in
  `ssh_config.accepted.json` next to the file, written by `person_steps.save_ssh_block`), and `ssh_config.prepare`
  refuses before every OpenSSH call a `ProxyJump` or `ProxyCommand` that no kept yes covers: one changed by hand after
  the yes, one before the first Host block, or one written before this version (such a line must be confirmed once
  again). The refusal says what the line does and how the person accepts it (the same lines again in SSH settings...
  or with `deploy ssh-config edit`, which now accepts them as they are with a yes). `IdentityFile`, `CertificateFile`,
  `IdentityAgent` and `AddKeysToAgent` are refused as a new kind (`keys`: they would choose, load or hand out login
  keys other than the framework's own key), `SetEnv` and `SendEnv` as session changes; `LogLevel` stays allowed.
  paramiko reads no settings file, so a board whose block names a jump or a proxy command now goes through the
  OpenSSH transport (`RemoteSession`, the deploy), and where that cannot be (no `ssh`, a one-time password, a step
  bound to the fingerprint shown) the step is refused in plain words (`needs_openssh`) instead of connecting
  directly past the jump. Such a board's SSH port is not checked directly from this computer (it answers only
  through the jump host), neither before the deploy nor while waiting for the board to come back: the login through
  the jump tells. A deploy bound to the fingerprint shown to such a board says that the jump, which only OpenSSH
  takes, is why it cannot go (not a missing paramiko).
- `2026-10-30 00:24 UTC` · `v3.2.0` **The benchmark container runs without network or capabilities** ([design](docs/DESIGN.md#installer-platforms-and-dependencies)):
  the benchmark window's llama-bench container gets `network_mode="none"`, no capabilities and no new privileges
  (it only reads a model from the cache and prints numbers). A test now pins the two places that start a container
  with docker-py's `containers.run` (the Trivy scan and the benchmark), so a new container cannot bypass the one
  container helper unnoticed.
- `2026-10-30 03:55 UTC` · `v3.2.0` **A module's cmake call starts from a fresh cache and ignores a toolchain from the
  environment** (consolidation chain build-flags-time; build-safety leftover): build.sh's cmake (the check of every
  cmake call of a module's own scripts) adds `--fresh` to a configure run when the image's CMake knows it, so a
  `CMakeCache.txt` left in the module's build folder cannot set an option without a word on the command line, and clears
  a `CMAKE_TOOLCHAIN_FILE` environment variable unless the build plan set exactly that file. Tests:
  `tests/test_module_flags.py` (fresh cache, environment toolchain cleared, the plan's toolchain kept).

## [3.1.0] - 2026-10-29

### Added
- `2026-10-24 00:06 UTC` · `v3.1.0` **Mojo closes the circle: the crystal ball after Mojo Miracle** (decision and its addendum): when Mojo
  Miracle ends after Mojo Oracle at a terminal (the answer `y` to "Run Mojo Miracle now?", or `llmcf mojo --miracle`
  while an earlier Oracle run at the terminal is still open), `llmcf mojo` shows a large ASCII crystal ball, in colour
  where the console can show colour (rich's console decides: no colour without a terminal, with `NO_COLOR` or on a
  console that cannot show it), and under it "[Mojo] Miracle managed. The oracle is pleased." when at least one problem
  was repaired, none is left and the check afterwards found nothing new, or "[Mojo] 404 - miracle not found" when there
  was nothing to repair (no problem, or every one already gone). Any other outcome (a problem left or declined, a new
  one) shows no logo. The open Oracle run is one small private file next to Mojo Miracle's lock in the per-user state
  folder of the `LLM_FRAMEWORK_HOME` in use (no path, no account name); every Miracle run at a terminal removes it when
  it ends, whatever its outcome. Never with `--json`, without a terminal, through `run_mojo_oracle` and
  `run_mojo_miracle` or in the GUI: nothing AI-facing changes. The drawing (pure ASCII, 60 columns) and its colour mask
  live in `orchestrator/Core/mojo/banner.py`, one place to swap them; a test checks that they have the same shape.
- `2026-10-23 17:39 UTC` · `v3.1.0` **Hardware probe 3.1.0: L2 cache, Vulkan instance version, OpenCL platforms, the Hailo keys and the vendor
  runtimes** (consolidation chain probe-keys, O-PREP and O-HAILO, HAILO_PLAN.md section 2):
  `scripts/hardware_probe.py` (and its package copy), `hardware_probe.sh` and `hardware_probe.ps1` write, validated by
  `configs/hardware_probe_schema.yml`, `CPU_L2_CACHE_KB` (the largest level-2 cache), `VULKAN_INSTANCE_VERSION`
  (vulkaninfo, else the loader's file name or `vulkan-1.dll`) and `OPENCL_PLATFORMS` (`<name>:<OpenCL version>` of
  clinfo); the nine Hailo keys `HAILO_FAMILY`, `HAILO_ARCH`, `HAILO_DEVICES`, `HAILO_INTERFACE`, `HAILO_DRIVER`,
  `HAILO_DRIVER_VERSION`, `HAILO_FW_VERSION`, `HAILORT_VERSION` and `HAILO_PYHAILORT_VERSION` (files first:
  `/sys/module`, the sysfs classes, nodes, PCI and USB ids; then `hailortcli -v`, `scan` and `fw-control identify`,
  never `--extended`, only its architecture and firmware lines read, device ids never written) with the new warning
  code `version_mismatch`; and for the targets prepared for others (O-PREP) `JETSON_L4T_VERSION`,
  `JETSON_JETPACK_VERSION`, `CUDA_TOOLKIT_VERSION`, `TENSORRT_VERSION`, `OPENVINO_VERSION`, `INTEL_GPU_DEVICE`,
  `INTEL_GPU_DRIVER`, `INTEL_NPU_DEVICE` and `ROCM_GFX_TARGETS`, each read only when it is there; nothing is installed
  or run with sudo. The quick probe of free RAM and the GPUs at every start of the local runtime and for a build's
  estimate runs no new tool (clinfo and the vendor runtime files are read by the full probe only), and NUL bytes and
  CRLF line ends give the same values in all three probes. `HardwareProfile.hailo()` returns the Hailo facts as one typed value (`HailoFacts`); `llm-cli
  scan` (also `--device` and `--import`) prints them in a "Hailo:" line, also next to a Rockchip NPU; target matching,
  the board recommendation, the documentation links and deploy read the same value once the Hailo targets of
  HAILO_PLAN section 3 exist. The `.py` and the `.sh` run on the fixture
  machines of HAILO_PLAN 6.1 (identify and scan outputs of Hailo's documentation and of the current format strings,
  the version mismatch on stderr, sysroot trees) with a fake `hailortcli` and agree; the Module Developer Guide
  (section 11.6) says how a stage module and the framework use the keys.
- `2026-10-23 08:49 UTC` · `v3.1.0` **`llm-cli models take-over`: the Take over of old Hugging Face downloads at a terminal** (consolidation chain
  hf-online): headless installations had no way to take over what earlier versions of the GUI's Hugging Face browser
  saved in huggingface_hub's cache inside the models folder. The command runs the same core calls as **Take over old
  downloads...** in **Tools > Hugging Face Model Browser...** (`ModelManager.old_downloads`, `take_over`,
  `old_copies_plan`, `delete_old_copies`): the full list of the files still to take over, the yes question with "No"
  as the default, the copy (each file checked, under the one disk rule; Ctrl+C stops between two chunks), each file
  that stays with its reason, then the full list of old copies that can go, trash or for good, and the deletion only
  after your yes ("No" is the default), audited first. Without a terminal nothing is copied or deleted. A copy that
  fails (a disk that cannot hold the copies, a file in use by another `llm-cli` or the GUI) ends with one plain line,
  "Nothing was taken over: ..." with the reason, as the window shows it, never with a traceback. The GUI parity test
  names its mouse path (`orchestrator/gui/menus/existing.py`: `btn_hf_take_over` in the browser). Tests:
  `tests/test_hf_takeover.py` `TestTheCommandLinesTakeOver`.
- `2026-10-22 14:37 UTC` · `v3.1.0` **A trusted board's address and host key are editable by you**: `llm-cli deploy devices
  edit DEVICE [--host] [--port] [--key "KEY LINE" | --read-key]` and **Edit address or key...** in **Boards > Boards
  and Devices...** change the board's host name or IP address, its SSH port or its host key in the framework's
  `known_hosts`, for example after its address changed or it was reinstalled. Nobody types a key: it is pasted (the
  line of `/etc/ssh/ssh_host_ed25519_key.pub` on the board, a `known_hosts` line or a line of `ssh-keyscan`) or read
  from the board at its new address; a line with `authorized_keys` options, commands or a second key is refused.
  You see the address, the host key and the device ID now and after the change
  side by side (in the window) and answer with "No" as the default; the change is written to the audit log before
  anything changes and refused when `known_hosts` changed meanwhile. A new key gives the board a new device ID: its
  record moves there with its name and user, and whether the framework's key logs in is tested once; the key of
  another trusted board is refused, naming that board, so its record is never overwritten. The board's data moves
  with its new key (P6; `orchestrator/runtime/device/board_move.py`): its stored probe, deploy
  settings, deployed runtime (the record of the last deployment with its checks and benchmark, and its runtime
  packages), deploy record and its benchmark results with the builds ("tested on"). Every part is copied to the new
  device ID and checked (read back, the runtime packages as hard links or as copies with the same sha256) before
  `known_hosts` changes, and the old ID's copies go only after the change; when a copy fails or the change is refused
  (no audit row, `known_hosts` changed meanwhile) or ends any other way before `known_hosts` changes (its lock held by
  another process, a Ctrl+C), the copies go again and nothing has changed. Once `known_hosts` holds the new key, the
  old copies go also when a Ctrl+C ends the login test after it, so the board's data is never left twice. What the new
  ID already holds with other content is never overwritten (it stays under the old ID; the probe and its label and
  address move or stay together), an old copy that cannot be removed stays too, and the CLI and the window name both,
  also when the board's record could not be written; both also say to probe a board that was set up anew again (its
  moved probe may be old). The work runs
  in the background; the texts are English and German. No tool, the MCP server, Ditto or the device runtime steps can
  reach it (`orchestrator/remote/pairing.py` `replace_key`, an import-graph test).
- `2026-10-17 12:38 UTC` · `v3.1.0` **Next steps instead of commands, allow-to-run proposals and translated, regrouped menus** (wave 6, chain a0;
  decision V1, V2, Q2, Q7): the Qt-free catalogue `orchestrator/utils/next_steps/` holds every next step
  the wave-6 audit names (104 steps in nine area modules found by themselves, English and German texts), and one
  renderer turns a step into the command for the command line (`Next: ... llmcf ...`), the menu path in the person's
  language for the window (`StepsRow` with Open, Copy for a board's, an administrator's or another program's command,
  Open page) and the tool or the place for an AI (`ToolContext.channel`: an AI working for the window is never told a
  command). `proposal()` builds an allow-to-run command from a catalogue step and checked values (the exact command,
  what it does and why, localized), `run_proposal()` runs exactly that command with the framework's own Python and
  streams its lines (deletions open the deletion list, secrets go through stdin, other places are only shown, each
  decision can be recorded; every value of every proposal is checked by its kind, a proposal that differs from the
  catalogue's in any word the person read is refused, only commands that finish without a terminal and do no more
  than their question says are runnable, and an AI never reads a board's login or a path from a step); `error_report()` gives the error box a localized summary, the next step and the English
  technical detail. Carriers: `ToolError(steps=...)` rendered for the caller's channel at the registry boundary,
  `BlockerSpec.step`, `WithSteps` on the core exceptions, `Line`, `Finding.steps`, `_say_error` in the CLI. The menus:
  the AI administration in the Ditto menu ("Set up Ditto..." first), runtime, models and evaluation under Ditto >
  Advanced, Tools with Knowledge and Maintenance; translated titles with mnemonics, every entry named and labelled
  where it is created, one layout table, `retranslate_menus()`. The hand-written menu paths of the texts (30 keys in
  English and German) became `{path:<objectName>}`, filled from the live labels; `tests/test_no_command_texts.py`
  guards the texts, their "Sie" forms included, and counts the rest against a baseline that only goes down. The
  catalogue's German texts follow the chosen form of address: a module's `FORMAL` table holds the "Sie" form of each
  text that differs.
- `2026-10-17 06:42 UTC` · `v3.1.0` **What Ditto and AI apps do becomes entries of the chat feed, in every process** (wave 6, decision U1,
  consequence b): `orchestrator/Core/activity.py` writes one signed entry per event, from the process that did the work
  (the GUI, `llm-cli`, every stdio MCP server and the HTTP child): a call that changed something (the new registry event
  `call_done`, entry kind `ai_action`), the end of every job kind (a finish listener of the job service), the end of a
  build (the orchestrator; who cancelled it, the saved folder as a label), uses of standing approvals, pending approvals
  and their end, and refused work (`blocked`). The person's own calls make no entries; the sender is the trusted caller
  id, an app's own name only its claim; entries hold closed values only and name the window that shows the result
  (`orchestrator/tools/tool_windows.py`: the closed window list, a window for every tool that changes something, checked
  by a registry-wide test, for every job kind, and what opens each window) plus the step ids of the next-step catalogue
  (never a text key that looks like one); `refs.asked_in` marks Ditto's turns in the GUI's own chat. It fails open, and
  the same refusal is written once in 30 seconds. `ActivityProducer.add_listener` hands the GUI its own process's
  entries at once, and `ConfigManager.reload_user_config` takes settings another process saved, except values this
  process holds itself (reported as conflicts).
- `2026-10-17 11:20 UTC` · `v3.1.0` **Technical terms explained on mouse-over, a plain error box, and "du" or "Sie" in German** (wave 6): a glossary of 74 technical terms (`orchestrator/utils/l10n_glossary.py`, for example GGUF,
  quantization and its types, importance matrix, KV cache, RKLLM, RKNN, Qdrant, MCP, SSH host key, fingerprint,
  digest, keyring), each with a short explanation in English and German and a link to the page that explains it best
  (Wikipedia, the term's own documentation such as qdrant.tech or the llama.cpp docs, or this manual). Resting the
  mouse on a marked label shows a hover card with the explanation; it stays while the mouse is on it, and its link
  opens in the web browser only when you click it. F1 on the field opens the same card for the keyboard. The Builder's
  **Format** and **Quantization** labels are the first; the other windows follow (a menu path in a text is not
  searched for terms). A new error box says what happened in your language, why, and one next step (a sentence, or
  the place with its menu path and an **Open** button), with the English **Technical details** folded away (secrets
  and your home folder removed) to copy into a bug report or ask Ditto about. German texts say "du";
  **File > Settings...** now has a **General** tab where you choose "Sie" instead (setting `form_of_address`), used
  at once, also for the next steps. Sizes in the deletion
  dialog follow your language ("1,5 GB" in German).
- `2026-10-22 19:07 UTC` · `v3.1.0` **Maintainer actions for the community repository** (decision 2026-10-22: the maintainer's work as a few clicks
  instead of a manual): **Tools > Open Community Hub > Maintainer** and `llm-cli zoo maintainer key|review|revoke`,
  one implementation in `orchestrator/Core/community_maintainer.py` (`scripts/zoo_sign_index.py` is now a thin wrapper
  over it). **Create signing key** (once) puts the index signing key into the OS keyring (a name that exists is
  refused) and shows its public entry for `configs/community_keys.yml`, saved as a text file you choose. **Review and
  publish** lists the open pull requests of `community_repo` that add packs (and packs merged under `contributions/`
  but not published yet), fetches a pack from the pull request's head, checks it with `zoo verify` and shows every
  file (GUI: a file list with a read-only text view; CLI: printed, or written to a folder you name with
  `--review-dir`; every member of the pack file), then asks "Publish?" ("No" is the default); a pull request that
  changes anything besides new packs under `contributions/<kind>/`, or goes into another branch than `main`, is not
  published, and the review names that change. Yes merges the contribution (only when its required
  check `validate` passed and its head is the reviewed commit), updates a local clone in the per-user folder, moves
  the pack to `packs/<kind>/`, adds its index entry with the raw address, raises the index version and time, signs
  the index with the keyring key, commits on a new branch, pushes it, opens a pull request, waits for the required
  check and merges it; nothing is ever pushed to `main`. **Revoke a published pack** adds a revocation (one file, one
  version or every version, with the reason) the same way. Every step is reported and written to the audit log,
  Cancel (Ctrl+C at a terminal) stops before the next step up to the last merge (after the push it closes the
  publication's own pull request and deletes its branch, so nothing half-published stays), and a refusal says what
  happened so far and the next step (no `gh`, not logged in, offline, a check that has not passed, a rejected pack, a
  clone with changes of its own). The index on `main` must verify with your key or a trusted key before anything is signed on
  top of it. gh and git use your own login; the framework never reads, stores or shows a token. The person only: no
  MCP tool, Ditto or other AI path reaches it (guard test). The check workflow template
  `scripts/community_repo/validate-contribution.yml` now runs on every pull request (no paths filter; a pull request
  without a pack passes), as the community repository's copy does, because its protected `main` requires it. Its
  messages name a framework step as its command at a terminal and as its place in the window (the next-step
  catalogue's `hub.refresh`, `maint.review` and `audit.verify`, and the settings by their menu path), never a command
  in the window; the Community Hub's **Refresh** button is now translated.
- `2026-10-17 02:35 UTC` · `v3.1.0` **`tests/test_cli_gui_parity.py`: every person-facing CLI command and option has a mouse path**:
  the test walks the whole command tree of `llm-cli` (294 paths: commands, subcommands and options) and reads
  `CLI_PATHS`, `MACHINE_ONLY` and the window and tab tables of every module in `orchestrator/gui/menus/`. It fails
  when a command or option has neither a mouse path nor a machine-only reason, when a table names a command that does
  not exist or that two modules claim, and, in an offscreen main window, when a named object is missing or a menu
  action cannot be reached from the menu bar (every window is opened from its menu entry; window and tab objects are
  checked inside the window or tab their entry opens). Today 238 paths have a mouse path, 37 are machine-only with
  their reason, none is missing. The paths that existed before wave 5 without an area module (File > Trash...,
  `ditto setup`, `--version` in Help > About) are named in `orchestrator/gui/menus/existing.py`; the menus of every
  area are found by their object names through one helper (`orchestrator/gui/menus/place.py`), so a translated menu
  title never adds a second menu. CONTRIBUTING names the rule.
- `2026-10-16 20:14 UTC` · `v3.1.0` **Tools > Mojo Health Check... in the GUI** (every action of the command line also by mouse): the
  Mojo window runs Mojo Oracle when it opens, off the GUI thread, and shows every finding as `llmcf mojo` prints it
  (the severity as text with its mark and icon, never colour alone; where with the full path, why it matters, the
  next step, what Mojo Miracle can do with the steps of its plan; the summary sentence and an overall line with the
  exit code). **Run Mojo Miracle...** asks "Run Mojo Miracle now?" ("No" is the default) and runs Mojo Miracle with
  the GUI as your channel: the plans shown bind the repairs, the framework's build images open in the deletion dialog
  with the full list and nothing ticked, and the window shows what was repaired, what was not and why. No board is
  contacted by itself: a board a recorded fact points to gets **Check <board> now**, and **Check a board...** checks
  any trusted board you pick (by label and address, and also by device ID where two boards read the same; one
  connection to its SSH port, no login). The command and the window share the same
  core functions (`Core/mojo/boards.py`, the person's view in `Core/mojo/views.py`, `docker_objects.offer_image_list`),
  so the output of `llmcf mojo` stays as it was.
- `2026-10-16 20:14 UTC` · `v3.1.0` **Check this board in the Deployment tab** (group "Benchmark on a board"): checks the chosen board
  as `llmcf mojo --oracle --board` does, in the background (one connection to its SSH port, no login), and shows its
  finding with the next step under the row; a problem is also said in a message.
- `2026-10-16 20:23 UTC` · `v3.1.0` **Boards > Boards and Devices...: every `deploy devices` and `device` command by mouse** (W1'): a new Boards
  menu opens one window for every board you probed or trusted, with the board's account, the full host-key
  fingerprint and its state in `known_hosts`, since when it is trusted, the last deploy, its system, deploy settings
  and deployed runtime. Its buttons call the same core functions as the CLI (new `runtime/device/person_steps.py`
  and `steps.py`; the CLI calls them too, its output unchanged), with the same checks, refusals, questions ("No" is
  the default) and audit records: Add a trusted board..., Remove trust... (until now only the CLI could withdraw a
  board's permission for AI deploys), Settings... (with the systemd sudo question), Runtime plan, Status, Build
  runtime... (jobs, mirror, the source question, Cancel), Deploy runtime... (the password asked each time, never
  stored; an untrusted benchmark model only after an explicit warning), Verify... (also without a model),
  Remove older runtime packages... and Remove older builds on the board... (the deletion dialog with the full list)
  and Check this board (Mojo). Every board contact and build runs in the background. The AI's runtime tools build
  and install with the same steps. Damaged deploy settings ("damaged; set them again") can now be set again, in the
  window and with `device settings`, after a question that names the file with its full path and size.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Tools > Tool Permissions (Ditto / MCP)...: every `tools list` and `tools permissions` option by mouse** (W1'):
  a column "Effective now" shows each tool's decision with its reason (as `tools list` prints them) and a note
  names the callers that have permissions of their own; "Whose permissions" shows and edits the shared permissions
  or the own section of Ditto or the local MCP clients (`--caller`); "Reset to recommended defaults..." (`--reset`),
  "Use the shared permissions again..." (`--reset --caller`) and "Back to read only..." for a token (`--reset
  --token`: a new token again, not one with hand-set Allow/Deny) list what changes and ask first ("No" is the
  default; a change saved elsewhere meanwhile is refused). A new token can start as a copy of another token's own
  permissions (`mcp token add --policy-from TOKEN`). The CLI and the GUI share the core functions
  (`policy.with_section`, `reset_policy`, `reset_changes`, `mcp_tokens.add_token`, `copied_policy`,
  `set_token_policy`, `reset_token_policy`, `revoke_token`); the CLI's output is unchanged.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Security > Audit Log...: every `tools audit` option by mouse** (W1'): the audit log's rows as the CLI shows
  them (shared `tools/audit_view.py`), page by page with "Entries per page", "Newer" and "Older"; "Details"
  (`--details`); "Check integrity" (`--verify`) with the result in plain words; "Archive..." (`--archive`) after a
  question, nothing deleted; and the tab "Summary per caller" (`--summary`). The check, the archive and the summary
  run in the background. `AuditLog.entries` takes an offset and `AuditLog.count` gives the size, for paging.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Security > AI App Connections (MCP)...: every `mcp config`, `mcp serve --transport http` and `mcp token` action
  by mouse** (W1'): the entries for Claude Code, Claude Desktop (with the path of its configuration file) and VS
  Code, each with a Copy button; "Write to Claude Desktop..." shows the file, whether it exists, the change, the
  entries that are kept and the backup, asks first and writes exactly that (`mcp_server.plan_claude_desktop_config`,
  a file changed meanwhile is refused); the local HTTP server (address, port, container binding) as a child process
  of the GUI with the CLI's own entry and refusals, its address, state and output shown, stopped on request or when
  the framework closes after a question ("No" keeps it open) by closing its input, so it ends as on Ctrl+C on every
  system, also on Windows without a console (`mcp_server.stop_when_input_ends`; Ctrl+Break or SIGTERM follows only
  after 5 seconds, an immediate end after 15); and the token list (Add, also as a copy of another
  token's permissions, Rotate, Revoke, Back to read only, Permissions). A token is shown once, right after it is
  made or rotated.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Tools > Deep Ingest Notice... and the kind of an AI folder** (W1'): the Deep Ingest notice has its own entry and
  can be read at any time (`tools crawl-notice`; acknowledged on the person's yes, "No" is the default, with the
  CLI's function `crawl_notice.acknowledge_and_audit`); the module wizard shows it before the knowledge base check.
  Tools > Folders the AI May Use... > Add folder... asks what the folder holds (model files, dataset files or any:
  `tools folders add --kind`).
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Sign-in Overview...: every `ditto login`, `ditto logout` and `ditto auth status|methods` path by
  mouse** (W1'): one window shows every provider's sign-in at once (method, source, account or the last four
  characters of a key, status, Ditto's provider marked) and how the credential vault is protected with its file;
  **Check all** runs the free check of every provider with a credential (`--check`) in the background; the tab
  **All sign-in methods** lists every provider's methods with their environment variables and notes. Selecting a
  provider shows its sign-in panel with its own **Server address** field: an address typed there (or given by the AI
  settings) is remembered for that provider only and no longer only through the AI settings, which also made the
  provider Ditto's (`login --base-url`). The key card names the method's environment variables and note and offers
  **Store the key from <VARIABLE> in the vault** while one is set (`login --from-env`, checked first unless you
  untick it; new `SignIn.env_variable()` / `SignIn.env_key()`, which the CLI calls too); a server without sign-in
  (Ollama, `custom` without a key) has **Forget** (`logout`: the remembered address and method). It asks before
  signing out or forgetting ("No" is the default). The framework never reads, stores or forwards Claude subscription
  credentials and never starts the claude command.
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Key Storage...: `ditto auth storage` and `ditto auth rotate-key` by mouse** (W1'): how the vault is
  protected and its file, also while it works (until now the GUI showed it only when it failed); **Protect it another
  way** switches between the OS keyring (new as a GUI choice, so the way back to the keyring no longer needs the
  CLI), a credential helper with its command, a passphrase and the unencrypted key file (after the acknowledgement
  and the CLI's question, "No" is the default); **Rotate key...** asks first ("No" is the default). The vault is
  re-encrypted in the background with the same core functions as the CLI.
- `2026-10-16 21:18 UTC` · `v3.1.0` **Security > Secrets...: `secrets list` and `secrets set` by mouse** (W1'): the names the framework reads
  (`hf_token`, `qdrant_api_key`, the community pack keys) and every stored name with "stored" or "not stored" and
  what it is for, never a value; **Set a secret** takes a name from the list or any other name and the value twice
  in masked fields. The CLI and the window call the same new `Core/secret_entries.py` (`store_secret`,
  `secret_entries`; the CLI's output is unchanged): in the ephemeral storage both say that nothing was saved, and so
  does Security > Set OpenAI API Key, which said "stored" there.
- `2026-10-16 23:00 UTC` · `v3.1.0` **Deployment tab: every `deploy package` and `deploy run` option by mouse** (W1', GUI parity): **Create package
  only…** makes the package of the selected build for the chosen profile without contacting any board, with Docker
  images for a board without network if you tick Docker, and **Other build or model file…** adds any build folder or
  model file to the build list (the CLI takes any path, too); the folder dialog opens at
  the output folder as for every golden artifact, and the message names the package's full path or the reason and
  the next step (`llm-cli deploy package`, the same core step). **Deploy existing package…** uploads a ZIP made
  earlier (`deploy run PACKAGE_PATH`). The new **Port**, **Name** and **Wait for the board** fields are `--port`,
  `--label` and `--wait` for both deploy buttons. The board's host key is now read in the background and its
  fingerprint shown with "No" as the default; a failed package in **Deploy to Target** says why; the success message
  names the full package path, how often the deploy waited for the board, and the trusted board's name.
- `2026-10-16 23:00 UTC` · `v3.1.0` **Builder tab > Scan / Import...: every `llm-cli scan` option by mouse** (W1', GUI parity): **Scan Local Host** now
  runs the CLI's own step, the Python probe, and stores the result as this computer's probe (probe id `local`, the one
  AI clients and Ditto name), with its notes and the "run the probe again" warning in the log; **Scan Local Host with
  the Fallback Script** (`--script`), **Scan Local Host and Save the Profile As...** (`--output`; a `.json` file
  gets the JSON view, `--json`) and both together are new. **Remote Scan via SSH...** gets **Port** and **Name** fields and, like `scan
  --device`, writes the board's trusted, paired record (audited), so the board appears in the benchmark list and AI
  deploys can name it; the CLI and the GUI share one core step (`scan_steps.scan_device`). **Import from File** asks
  for the board's name (`--label`).
- `2026-10-16 20:29 UTC` · `v3.1.0` **Build > Targets...** (GUI parity, every CLI action by mouse): every target with its ID (the value for `--target`),
  name, architecture, boards, formats and support level, or "no capabilities declared" (or that its capabilities block
  is invalid), from the query of `llm-cli targets list`. **Check target** (there and next to the Builder's target list,
  beside the new **Targets...** button) checks the selected target as `llm-cli targets validate` does, through one core
  function (`TargetManager.validate`, which the CLI now calls too) with its `target.yml` read again, and names each
  schema error by field. The same check runs after the module wizard created a target and after a Community Hub target
  install, and its result is shown.
- `2026-10-16 20:29 UTC` · `v3.1.0` **Build > Build History...**: every build of every program (GUI, CLI, MCP server), all of them as `llm-cli build
  status --all`, failed, cancelled, interrupted and queued ones included; **Show details** (or a double click) shows
  one build as `build status REQUEST_ID`: its request with errors and notes, every attempt with its output folder
  (full path) and error, and the AI clients' fix proposals, marked AI-generated. The CLI and the window read one query
  (`orchestrator/Core/build_history.py`). The status bar now names this window instead of a command for builds of
  other programs.
- `2026-10-16 20:29 UTC` · `v3.1.0` **File > Settings...**: the effective settings with where each value comes from, secrets redacted (as `llm-cli config
  show`), and the source repository overrides with the variable each becomes, to add and remove (as `llm-cli config
  repos`; removing asks first, "No" is the default). Both use one core module (`orchestrator/Core/settings_view.py`)
  that the CLI now calls too; a save that fails leaves the setting unchanged in the running program as well.
- `2026-10-16 20:29 UTC` · `v3.1.0` **The Builder offers what the CLI offers**: a target without capabilities gets every format of `--format` (not only
  GGUF, RKLLM and RKNN), with the note that its boards, formats and quantizations are not checked (for a target whose
  capabilities block is invalid the note says so, and **Check target** names each error); the optimization level
  `FAST`; a **Priority** list (`--priority`, default normal; a failed critical build stops the pipeline).
- `2026-10-16 20:29 UTC` · `v3.1.0` **Module wizard: description, and provider and model for one analysis**: the hardware page has a **Description** field
  (`llm-cli module create` asks for one; empty gives "Target for <name>"). Only you fill it: for a module an AI helped
  with, your description leads and the framework's note that the module is AI-generated and untested follows. The first
  page offers provider and model **for this analysis only** (`module generate-ai --provider --model`): Ditto runs on
  them through `DittoManager.for_run`, which the CLI's `generate-ai` now uses too, and the saved AI settings stay
  unchanged. `for_run` uses the same provider check and settings overlay as the chat panel's choice for one
  question and Ditto > Evaluation... (`orchestrator/Core/ai_override.py`): one code path for every such choice.
- `2026-10-16 20:19 UTC` · `v3.1.0` **Ditto > Local Runtime...: every `llm-cli ditto runtime` command by mouse** (W1'): one window shows what `ditto
  runtime status` shows (hardware, mode, the build in use and its checks, problems and the rebuild advice, the
  self-built plan, the prebuilt option, the server with address, model and context, the recommended and the chosen
  model, the log file) and does `install` (**Build llama-server...** with GPU backend, where the build runs and
  compile jobs; **Install the official prebuilt archive...** with "Download it again"), `ensure` (mode Automatic,
  Bare metal or In Docker, the same build options, and the model offer afterwards with its size and licence, unticked
  like `--no-model`), **Start** (model tier or the recommendation, context length, idle unload; the model chosen
  earlier is named) and **Stop**, **Import a build...** and **Export the build...**, **Remove older builds...** (the
  deletion dialog with the full list, nothing ticked, "No" by default), **Export the source...** (with an optional
  mirror) and **Import the source...**. The same core functions as the CLI run (the status overview, the model offer
  and the llama.cpp pin now are core functions the CLI calls too; its output is unchanged); builds, downloads, Docker
  and the server start run in the background with a progress line and Cancel where the command can be interrupted;
  every question the CLI asks is asked with the same words and "No" as the default (also the one before the pinned
  source is fetched); one runtime task runs at a time in the whole GUI. The box "Ditto's local server"
  (here and in the AI settings) no longer refuses the installed mode: **Check and repair...** checks it and installs it
  again only when it cannot be used (an old llama.cpp build after an update, for example), and installs and switches
  now take the build options; the switch keeps the space check and the complete removal of the old mode. Its new
  button **Status and more...** opens the window from the AI settings. A stopped local server and a declined source
  fetch now name the GUI path next to the command.
- `2026-10-16 21:23 UTC` · `v3.1.0` **Tools > Knowledge Snapshots... says beforehand whether the next snapshot fits, and shows the storage in every
  state** (W1'): the disk line now says, in the words of `llm-cli knowledge snapshots`, when the next snapshot (about
  the size of the newest) would not fit, so Deep Ingest, a restore and a pack import would be refused, or would leave
  little space. The storage line is shown in every state, as `llm-cli knowledge storage` shows it (Qdrant Edge with its
  folder, the old storage with its reason, a Qdrant server, Qdrant Edge that cannot be loaded), and **Convert now** is
  offered also before the first attempt, on the condition of `llm-cli knowledge storage convert`. The CLI and the
  window call the same new core functions (`knowledge_snapshots.snapshot_disk`, `migration.storage_status`,
  `storage_lines` and `convert_refusal`); the CLI's output is unchanged apart from a set Qdrant server (see Fixed).
- `2026-10-16 21:23 UTC` · `v3.1.0` **Tools > Knowledge Sources...: every source of the knowledge base by mouse** (W1'): a new window lists every
  source with its kind, the licence and copyright notice it shows, and what a knowledge pack would carry of it (full
  text, link and short facts, not exported) and why, with a kind filter (web pages, knowledge pack pages, framework
  documents, other). It reads the list in the background through the new `knowledge_sources` core module, which
  `llm-cli knowledge sources` uses too, so both show the same words. The menu wiring lives in
  `orchestrator/gui/menus/knowledge.py`, whose `CLI_PATHS` names the mouse path of every `knowledge` and `zoo`
  command.
- `2026-10-16 21:23 UTC` · `v3.1.0` **Community Hub: every `llm-cli zoo` action by mouse** (W1'): **Details...** (or a double click) shows what `zoo
  show` shows (licence, trust, installed folder, download address, size, sha256, an installed recipe's `recipe.yml`);
  **Import file...** takes a passphrase (never stored or shown) and the key files of the only senders to accept, as
  `zoo install --file --passphrase / --from` does; **Check installed packs** and **Check a pack file...** run `zoo
  verify` with and without a file; **Export...** exports any target folder (also an existing or installed one), a
  finished build or the knowledge base with its pack id, plain or encrypted to the keys in key files or with a
  passphrase, into a folder you choose; **My public keys...** shows `zoo keys` with Copy and Save.... Each calls the
  core function of the CLI (new: `CommunityManager.details`, `exportable_targets`, `read_public_key_files`,
  `needs_passphrase`) in the background; questions keep "No" as the default, and an encrypted pack is never submitted.
- `2026-10-16 21:39 UTC` · `v3.1.0` **Ditto > Local Models...: `llm-cli ditto models list` and `download` by mouse** (W1'): every tier of Ditto's
  pinned catalogue with file, size, licence, whether it is downloaded (and verified) and its note (recommended for
  this computer, chosen, on request, not pinned), the reason for the recommendation and the full models folder;
  **Download the recommended model...** or **Download selected...** after the CLI's question (repo, file, licence,
  size, folder; "No" by default), in the background with progress and **Cancel** (the part is kept for a resume). The
  recommended download takes the recommendation the window shows (read with the list in the background), so no
  hardware probe runs on the GUI thread. The catalogue rows and the model a download is for are core functions the CLI
  calls too (its output is unchanged). The runtime install question of the AI settings names this window instead of
  the CLI command. A download is a task of Ditto's local runtime: it waits while a build, a server start or another
  download runs in Ditto > Local Runtime... or the AI settings, and they wait for it.
- `2026-10-16 21:39 UTC` · `v3.1.0` **Ditto > Evaluation...: `llm-cli ditto eval` by mouse** (W1'): kinds and retrieval variants (fused, rerank),
  single cases, another cases file, runs per case, several local tiers, or provider, model and reasoning effort for
  this run only (the saved AI settings stay unchanged); a question before the run says what is called and whether it
  costs money, also when the fallback chain of the AI settings names a cloud provider, and that retrieval downloads
  its models on first use ("No" by default); a tier that is not downloaded yet is refused with a pointer to Ditto >
  Local Models... (starting it would stop your server first); a run of local tiers is a task of Ditto's local
  runtime and waits while another one runs; the run goes in the background with progress and
  **Cancel** (before the next attempt; Cancel while indexing loads no reranker), the window shows the CLI's tables,
  and **Save report...** writes its JSON report. The run itself (case selection, the tier loop with the server
  restore, the retrieval runs, the tables and the report) moved into `orchestrator/evals/eval_run.py`, which the CLI
  calls too; its output and exit codes are unchanged, except that a server of yours replaced by a tier is now also
  reported when the run stops early (a later tier that does not start in the CLI, Cancel in the window).
- `2026-10-16 21:39 UTC` · `v3.1.0` **Chat panel: options for one question** (W1', `llm-cli ditto ask --no-tools/--provider/--model` by mouse):
  **Options for this question** above the message field give **Answer without tools**, a provider and a model for the
  next question only. The saved AI settings stay unchanged (the question goes to a Ditto with these values over the
  settings, `orchestrator/Core/ai_override.py`, which also checks the provider like the CLI), the panel says what the
  question used, and the options are reset after it is sent; feed, questions and approvals work as before.
- `2026-10-16 15:23 UTC` · `v3.1.0` **`llm-cli knowledge storage` and the old knowledge base storage in the deletion list**: `llm-cli
  knowledge storage` shows where the knowledge base is stored, when an older one was converted (how many excerpts,
  what was checked) or why its conversion failed, and the old folder with its full path and size; it reads the record
  only, and its first line names the storage really in use. `convert`, and **Tools > Knowledge Snapshots... > Try the
  conversion again** in the GUI (in the background), try the conversion again now. `delete-old`, and **Tools >
  Knowledge Snapshots... > Delete the old storage...** in the GUI, list the old folder after its conversion and delete
  it only after your yes (trash or for good; "No" is the default; audited as `old_store_deleted`); nothing deletes it
  by itself, and an AI never can. Mojo Oracle reports a failed conversion (with the reason and both ways to try again)
  and an old folder that is still kept.
- `2026-10-16 08:50 UTC` · `v3.1.0` **A deploy tells you about an old Qdrant sidecar on the board**: packages with Docker images from earlier versions
  started the container `qdrant-sidecar`, which nothing uses any more. After a successful deploy (`llm-cli deploy
  run`, the Deployment window, the AI tool `deploy_to_device`) the framework looks with `docker ps` (for at most 20
  seconds) whether it is still on the board and, if so, says it is running or stopped and how to remove it there.
  Mojo Oracle shows a line for that board from the last deploy. The framework never stops or removes the container.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Where finished models go: the output folder and a save dialog** (eighth round, answer 3): finished builds
  (golden artifacts) are saved to the output folder (setting `output_dir`, default `~/llmcf/output`; on Windows in
  your user folder), which you set once with **File > Output Folder...** or `llm-cli config output-folder PATH`, for
  example to a folder on a big second disk; an AI cannot change it. When a build you started in the GUI has finished,
  the system's folder dialog opens at the output folder for every golden artifact: OK saves it there or in the folder
  you pick; Cancel saves nothing elsewhere and deletes nothing, the build stays in the framework's build folder
  (setting `build_dir`) and **Save...** in the Deployment tab or `llm-cli build save` saves it later. `llm-cli build
  start --output PATH` (at a terminal without it: a prompt with the output folder as the default, `-` keeps it in the
  build folder); without a terminal, and for Ditto and MCP clients, builds go to the output folder. Saving renames on
  the same disk; onto another disk every file is copied, checked by sha256 and only then removed from the build
  folder (a link is never followed; when anything was not copied, the result names it and the build folder keeps its
  copy); the free space is checked first, taken names get `-2`, and system folders (on Windows also the program
  folders, ProgramData, the recovery and boot folders and every disk's recycle bin), the program folder, the build
  folder and the per-user folder are refused (as the output folder also a folder that holds one of them, such as your
  home folder). The Deployment tab, `deploy list-artifacts` and `list_artifacts` list
  the output folder, the build folder (earlier builds stay there), earlier output folders after you changed it and
  folders you saved to; `start_build` tells an AI where the build will be.
- `2026-10-16 01:03 UTC` · `v3.1.0` **Identical builds are named before building** (eighth round, N11): `check_build_request` (`earlier_builds`, with a
  note) and the GUI's builder form report a finished build with 100 % the same chosen options: the model and its
  exact commit (a local model by every weights file's name, size and time), the target and the sha256 of its folder,
  board, format, quantization, importance matrix and calibration data, optimization, context length, GPU use and
  task. Other weights or another quantization is never identical. You use it or build again (**Use the existing
  build** / **Build again** / **Cancel**); `start_build`'s question says when it builds an identical build again.
  Nothing is skipped by itself. Every build records its options in `build_info.json` (`build_options` with their
  sha256).
- `2026-10-16 01:03 UTC` · `v3.1.0` **Disk check before every knowledge snapshot, and a snapshot before every knowledge pack import** (eighth round,
  answer 2, N13): before a snapshot is made, its size is estimated. When it does not fit beside the reserve that always
  stays free, no snapshot is made and the change does not run (Deep Ingest, a restore, a pack import, the index of the
  framework's own documents); there is no "continue anyway". AI clients get the blocker `snapshot_no_room` with your
  action before the question; the GUI offers **Knowledge Snapshots...** to delete or export snapshots. When it fits but
  leaves little space, a situation warning (`disk_tight`). A knowledge pack import now saves the knowledge base first
  (`pre_pack_<time>`); without room nothing is imported and the pack is imported later. A pack that cannot be imported
  yet is tried again at the next start without another snapshot, and a name that is taken gets `-2`, so no snapshot is
  ever written over. Mojo Oracle's knowledge line (with where, why and that only your list frees the room) and
  `llm-cli knowledge snapshots` show what the snapshots use against the free space. Mojo also checks the free space
  of the framework's build folder. Nothing is deleted by itself.
- `2026-10-15 21:27 UTC` · `v3.1.0` **Deleting with the full list, and the trash** (delegation design 3.10): every deletion of
  something you can see asks first in the framework's own window (the GUI's deletion dialog, or a table and a question
  at a terminal) and lists each item with its name, full path or Docker id, file name, size and what it is; "No" is
  the default. Where you pick from a list, nothing is ticked, the list is built again from exactly what you ticked
  (its hash is audited as `deletion_sha256`), and the button names how many and how much. Deleting moves files and
  folders to the trash by default (`.trash` in their data folder; a move to another disk is refused, never copied).
  Nothing leaves the trash by itself: after `trash_retention_days` (default 14, not changeable by an AI) it only
  reminds you. **File > Trash...** and `llm-cli trash list|restore|empty` restore entries or delete the ones you tick
  for good; no tool empties the trash, and no AI reaches the trash folders. The optional tools `list_trash` and
  `restore_from_trash` (hidden until you enable them) let an AI see the trash by name and restore only what it asked
  to delete itself. Knowledge snapshots are deleted with `llm-cli knowledge snapshots prune|delete` or **Tools >
  Knowledge Snapshots...** (tick boxes), or exported with `knowledge snapshots export NAME... --to FOLDER` (each copy
  checked by sha256; an export never deletes). **Tools > Framework Build Images...** lists the framework's Docker
  images for you to tick, as `llm-cli doctor --fix --tier 2` does; the self-healing dialog for a full Docker disk opens
  it. `llm-cli doctor` says where Docker keeps its images and how much the framework's images use; moving that folder
  is an administrator's step ([Container setup](docs/Container_Setup.md#10-where-docker-keeps-images)).
- `2026-10-12 17:38 UTC` · `v3.1.0` **The facts catalogue and the per-tool classification** (delegation design 4.1-4.6, `orchestrator/tools/
  facts_catalog.py`, texts in `orchestrator/utils/l10n_facts.py`): every finding before a question has a fixed kind.
  Hard blockers (disk full, offline mode, an unpaired board or a changed host key, a gated model without access, the
  Deep Ingest notice not read, a withdrawn pack, ...) refuse before any question with their reason code, a next step for
  the AI and, apart from it, what the person can do; a blocker an AI can clear names the tool that clears it. Situation
  warnings (a tight disk, a large download, memory that is tight or too small, many pages, an untested module, a
  replaced board runtime; never the number of knowledge snapshots, which have no limit) come with a rule for an AI;
  security and legal warnings (pickle weights, a base image outside the Docker Official Images or not pinned, vendor
  downloads above the soft cap, an unreviewed or community target, the first build of AI-made build code, an untrusted
  model run natively on a board or in the sandbox the person has not allowed for AIs (`bench_untrusted_sandbox_ok`),
  signing as the person, gated models, licences) always stay with the person, a base image outside the Docker Official
  Images also after a confirmed build with it, and facts that could not be checked are the security warning
  `facts_unknown`, never "no problem" (the person reads in plain words what could not be checked, never an internal
  code). Builds, recipe builds, downloads, pack imports and exports, Deep Ingest, deploy packages and deploys, board
  tools, the local runtime, benchmarks, module creation and settings raise them. A decision is bound to the facts'
  decision digest, which leaves out free space and byte counts; a build or download under a standing approval (and later
  a delegation) uses only the commit its look-up resolved (blocker `commit_required` when Hugging Face could not be
  asked). The AI's view of the facts (`delegation.ai_view`) never carries a fact only the person sees. Warning codes are
  stable identifiers.
- `2026-10-12 10:42 UTC` · `v3.1.0` **A real-client smoke test** (`scripts/mcp_client_smoke.sh`, checker `scripts/mcp_smoke_check.py`): runs Claude Code
  (`claude -p`, four scripted prompts) against the framework's stdio server in a throw-away environment (home, Hugging
  Face home, XDG folders, per-user folder, secrets in memory only, the null keyring backend, no window system; the
  server runs under `env -i`, so it gets none of the caller's variables) and checks from the isolated audit database,
  never from the model's answer: the client line, `get_status`, an unknown argument refused with a suggestion, a
  declared alias recorded on a call that ran and on a refused one and shown to the client in both (read from the tool
  results of the client's JSON output), and a call that needs a confirmation not run without an answer (a question put
  to the person, or an end for want of an answer; a refusal before any question, such as a denied permission, does not
  count). It exits with 77 (skipped) when the claude command is missing or not signed in, never reads, copies or passes
  Claude credentials or tokens, removes its temporary folder (the client's log of the server and its temporary files
  included) and needs no Docker; a manual or optional CI check (CONTRIBUTING, "The real-client smoke test").
- `2026-10-12 09:16 UTC` · `v3.1.0` **`start_recipe_build` and the resource `lcf://packs/index`** (MCP design T9): an AI client builds an installed
  community recipe exactly as pinned (the model at the recipe's commit, target, format, board, quantization,
  importance matrix, context length) through the two-phase path of `start_build` (same question, disk reservation,
  quotas and standing-approval scope; `BuildService.start_recipe`). A calibration dataset is taken only when the
  recipe names one and must be exactly that file; the question shows the importance matrix and context length, and
  a recipe changed in any field after the question is not built. The resource
  shows the cached index and the installed packs as `list_packs` does, never refreshed.
- `2026-10-12 09:16 UTC` · `v3.1.0` **A confirmed build unlocks a build standing approval for packs installed under one** (MCP design 6.10): a target
  or recipe pack an AI installed under a standing approval is asked about until the person confirms one build of it
  in the framework's own window (an elicitation answer, a standing approval's own use or "allow" never count); the
  framework records that build (`confirmed_builds.json` in the per-user folder, signed like the permission file: a
  hand edit, another key or a missing signature counts as no confirmation) and the build standing approval
  covers the next builds. A digest-pinned base image outside the Docker Official Images counts once a build with
  exactly that image was confirmed; a tag never does. The build standing approval's rule version is now 2, so
  standing approvals made under the narrower rule lapse. Until that first confirmed build the question carries the
  security warning "first build" (the person sees AI-made or AI-installed build code once, design question Q1), also
  for a hardware module an AI created without the person's yes (bound to its definition's sha256: one recreated under
  the same name is shown again).
- `2026-10-12 09:20 UTC` · `v3.1.0` **A deploy's end in the audit log**: when a `deploy_to_device` job ends (done, failed or cancelled), its own end
  entry with the job, the device's label and the device state is written, linked to the call's `started` entry.
- `2026-10-12 07:24 UTC` · `v3.1.0` **Optional tools `delete_artifact` and `restore_knowledge_snapshot`** (MCP design T10): delete one built model
  (folder and golden ZIP) by id and sha256, or replace the knowledge base with an earlier snapshot as a job. Both are
  destructive: denied by default and hidden until you enable them (allowing the whole external class does not),
  every call asked, never a standing approval. A deletion is decided only by you in the framework's own window
  (Ditto's dialog or prompt, or a pending approval for an MCP client), never in the client's own form, never under
  a standing approval or a delegation; the registry refuses any tool that deletes and could be confirmed another
  way. That window lists each item (the folder and its golden ZIP) with its speaking name, full path, file name, size
  and what it is; an AI sees labels and sizes only, and Ditto's command line without a terminal prints only the call
  and its arguments. A deletion is refused outside the output folder and the framework's build folder (a model you
  saved to another folder is yours to remove), while a build of any
  framework program writes into the folder or is queued for it, after the build changed, and when the folder is not
  the one the question named. A restore always saves the current knowledge base first (`pre_restore_<time>`), also
  outside MCP, and deletes no snapshot; it stays outside every standing approval. `delete_artifact` moves the model
  and its golden ZIP to the trash, where you can restore them (see "Deleting with the full list, and the trash").
- `2026-10-16 00:39 UTC` · `v3.1.0` **The MCP server inside a container you built** (`llm-cli mcp serve --transport http --container`): binds the
  container's interfaces, and only inside a container; the named token, Host and Origin checks stay the same. Publish
  the port to the host's loopback only (`-p 127.0.0.1:8765:8765`).
- `2026-10-12 14:23 UTC` · `v3.1.0` **The framework in a container, built on your own computer**: no framework image is published or
  pulled. `scripts/build_container_image.sh` (`make build`) checks Docker, BuildKit and the checkout, stages exactly
  the files the repository ships and builds `Docker Setup/Dockerfile` with a local tag (`lcf-framework:local`; a
  name with a registry is refused), then prints how to run it. The Dockerfile runs the same installation as on bare
  metal (`install.sh`, which leaves out only the Docker engine and the `docker` group with `LCF_CONTAINER_BUILD=1`
  and uses `runuser` where `sudo` is missing) on Debian 13 slim pinned by digest, for a non-root user with your ids,
  with the sources as a read-only build mount (no secret in any layer) and everything personal in the volume
  `/data` (settings, vault, audit log, tokens, models, builds, datasets, logs); headless CLI and MCP server by
  default (with the GLib library Qt's core needs, which the CLI imports), the GUI's desktop libraries only with
  `--gui` (everything Qt's xcb platform plugin loads); a group with your group id that Debian has already is reused.
  The build ends with a check that the command line imports and every system library Qt loads is there, and stops
  naming what is missing. A build from the repository folder itself is refused. The compose file never pulls the image (`pull_policy:
  never`), and every `docker run` the builder prints or the CI runs says `--pull never`; it publishes no port and
  drops all capabilities; AI clients reach the MCP server over stdio (`docker exec -i lcf-framework llm-cli mcp
  serve`, from another computer over SSH to the host). Targets you create and packs you install stay in the
  container's program folder: `make down` only stops, and `make up`, `make gui` and `make clean` never replace or
  remove a container that holds files of yours outside the volume; they list each one with full path, file name,
  size and what it is (`make kept-files`, `scripts/container_kept_files.sh`). The target files' `docker.registry`
  and `docker.tags` are documented as local image names only. Guide: `docs/Container_Setup.md`.
- `2026-10-12 06:38 UTC` · `v3.1.0` **Shared build state** (MCP design T11): every framework program (the GUI, a CLI call, each MCP server) writes a
  summary of each build request into the per-user folder (`build_requests/`), so the GUI status bar, `llm-cli build
  status`, `list_build_requests` and `get_build_status` see the same builds whichever program started them, also a
  request that still waits in another program's queue. Each summary names the model by its repo id or label (never a
  host path), the caller class that started it (never an MCP session key) and the program that runs it (`started_in`,
  column `Where`); errors are redacted. A request whose program ended before it finished is shown as interrupted.
  Builds of another program stay read-only. The note that only this process's builds are visible is gone.
- `2026-10-10 21:50 UTC` · `v3.1.0` **Ditto uses the framework tools**: in the chat (GUI) and with `llm-cli ditto ask "<question>"`, Ditto can
  list targets, check capabilities, start and cancel builds, read logs, search the knowledge base and run the
  doctor, always within your tool permissions. Tools that need a confirmation show their title and every
  argument (a dialog in the GUI, a prompt in the CLI; denied without a terminal).
- `2026-10-10 21:50 UTC` · `v3.1.0` **AI settings**: providers from `configs/llm_providers.yml`, a model list loaded live from the provider
  (free text still works), effort, privacy level for cloud providers, offline mode and a fallback chain.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Provider layer for AI** (`orchestrator/llm`): one client for every provider, built on the official
  `anthropic` and `openai` SDKs (OpenAI-compatible servers through `openai`). Providers are data
  (`configs/llm_providers.yml`): model and effort per task, retries, a fallback chain, structured answers
  validated against schemas, and a privacy filter for cloud providers (setting `ai_security_level`): secrets
  are always redacted; addresses, e-mail addresses, logins, user names, host names and serial numbers are
  replaced by stable placeholders that are mapped back locally in the answer.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Local knowledge base** on local embeddings (FastEmbed, ONNX on the CPU) and an embedded Qdrant store: no
  vector-database server and no cloud embeddings needed, and it works offline once its models are downloaded.
  Before every ingest, every restore and every knowledge pack import it saves a snapshot in `knowledge_snapshots/`
  of the per-user folder; a snapshot that does not fit on the disk stops the change (see "Disk check before every
  knowledge snapshot"). There
  is no limit: it keeps as many as the disk holds, deletes none by itself, on any channel, and no number
  of them brings a reminder or a warning. `llm-cli knowledge snapshots` (in the GUI: Tools > Knowledge Snapshots...)
  lists each one with its full path, name, size and what it is, so you delete (to the trash first) or export (copy
  elsewhere, checked by sha256) the ones you tick.
- `2026-10-12 02:57 UTC` · `v3.1.0` **The knowledge base Ditto uses, for AI clients** (MCP tools `list_knowledge_sources` and
  `read_knowledge_source`, resource `lcf://knowledge/sources/<source id>`): a client that does Ditto's job sees what
  the knowledge base holds and reads one source's excerpts in order. `search_knowledge` now gives every excerpt its
  provenance (source id, address or pack, title, section, kind `web`/`pack`/`docs`, trust, date added, position) and
  takes `kind` and `rerank`. Sources are named by ids, never by paths; all their text is marked untrusted. A tool call
  never downloads the embedding or reranking model: without the embedding model the search is refused with the next
  step instead of starting a download of about a gigabyte, and the refusal names no folder.
- `2026-10-12 05:51 UTC` · `v3.1.0` **Deep Ingest for AI clients** (MCP tool `crawl_docs_site`, decision of 2026-10-11): an AI client or Ditto can add
  documentation sites to the knowledge base, as a job, with exactly the GUI's crawler and opt-out checks (robots.txt,
  robots directives incl. `noai`, TDMRep). You are asked every time (never "do not ask again", a per-tool "allow" is
  capped) and the question lists every start address. Refused while you have not read the one-time Deep Ingest
  notice (`needs_person`), in offline mode or with the knowledge base off; 1-5 public `http(s)` start addresses,
  checked before the question; `max_pages` up to the setting and 100, `max_depth` up to the setting and 3, at least
  one second between requests; one crawl at a time per user, 5 a day and 300 stored pages a day per client (the budget and offline mode are
  checked again when an approved crawl starts).
  `cancel_job` stops after the current page and keeps what is stored; the result has counts and the skipped or
  failed addresses with reasons, never page text or a folder of this computer. New: `llm-cli tools crawl-notice` shows the notice in a terminal
  and records that you read it.
- `2026-10-12 06:09 UTC` · `v3.1.0` **The community zoo for AI clients** (MCP tools `list_packs`, `add_pack_from_index`, `export_pack`): a client lists
  the signed index and the installed packs (details, verification; `refresh` once an hour), adds a knowledge, target
  or recipe pack from the signed index (trust verified or community, never revoked, never from a file) after you
  saw the summary checked in quarantine, for a target pack with every image its Dockerfiles pull (`FROM`, `COPY --from=`,
  `RUN --mount=...,from=`) shown plainly (registry, digest or "not pinned", Docker Official Image or another registry) and that its image build runs with network, and exports a
  pack to a local file signed with your key (always asked; refused without an existing key; returns scrub counts,
  never the removed text). A quarantined copy is reused for the same pack and hash and removed on a "no", a declined
  or expired approval, or after 20 minutes. "Yes, and do not ask again" covers one pack kind, trust level and index
  key (knowledge and recipe packs, `verified` target packs); packs installed under it are marked `installed_via`; an install under it must leave the larger disk reserve
  (20 GiB or 10 %) free, or it asks.
  No tool publishes a pull request.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Fix proposals from AI clients** (MCP tool `propose_healing_fix`): a client that analyses a failed build hands its
  summary, cause, manual step and confidence to the framework. It passes the same checks as Ditto's own analysis,
  including the dangerous-command filter, is confirmed by you like any local change, is accepted only for a failed
  build (at most 10 per build) and is shown as AI-generated with who proposed it (the caller and the client's
  self-reported name) in `get_build_status`, `llm-cli build status <request>` and the GUI (**Tools > Fix Proposals from
  AI Clients...**). The framework never runs it, and `resolve_healing` refuses to apply it. The prompt
  `diagnose_build_failure` leads to the tool.
- `2026-10-12 03:49 UTC` · `v3.1.0` **Hugging Face and local files for AI clients** (MCP tools `search_hf_models`, `get_hf_model_info`,
  `download_hf_file`, `list_local_files`): the search filters gated models with `gated: free` by default (`any`,
  `gated`) and says what it left out; the model details show the licence (permissive only on an allowlist; `other`
  with its name and link; the base model's licence and gating), the gating mode, whether the token you stored can
  read the repository (checked inside the framework), parameters, commit, files and size; `download_hf_file` fetches
  one file into `models/hf/<owner>--<name>/<commit>/` as a job, pinned to the commit and checked against the Hub's
  sha256 before it gets its name, resumable, stopped by `cancel_job` (the part is kept), with no size limit but a
  disk check; `list_local_files` lists the model and dataset files in the folders the AI may use by id and label.
  AI calls send only the stored token, or none at all (never `HF_TOKEN` or the Hugging Face home folder's token), and
  only to huggingface.co; the token never appears in inputs, results or the audit log. The prompt
  `convert_model_for_board` leads to these tools.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Reranking of knowledge-base results**: a local multilingual cross-encoder (FastEmbed/ONNX, about 120 MB,
  downloaded on first use, never in offline mode) reads the question together with each candidate and drops the
  ones below a relevance floor, so Ditto gets no excerpt rather than irrelevant ones. Build recommendations use
  it. Settings: `rag_reranker` (`auto`: from 6 GB RAM, the larger bge-reranker-v2-m3 with CUDA and 16 GB; `off`;
  or a model id), `rag_rerank_min_score` (unset: the model's calibrated floor; 0: none) and `rag_rerank_default`
  (also rerank chat and MCP searches; off). A reranker that cannot run is logged, and searches keep their order
  until the next start or a change of `rag_reranker`.
  `llm-cli ditto eval --kind retrieval --rag-variant rerank` grades it: on the 34 questions hit@1 93 % and MRR
  0.97 (hybrid search: 87 % and 0.93), and all 4 unrelated questions get no excerpt (floor 0.2: relevant excerpts
  scored 0.80 or more, unrelated ones 0.009 or less). It takes about 1 s for 12 candidates and 2-2.6 s for 20 on
  a shared 4-core CPU and gained less than the 0.05 MRR required for chat, so chat stays without it by default.
  Build-log analysis and module proposals keep the hybrid order: on the last lines of failed builds the reranker
  found the relevant excerpt within 3 in 2 of 6 cases (hybrid search: 5 of 6) and dropped it below the floor in
  one, and for the module search string it dropped every excerpt.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Keyword search understands identifiers**: `-DGGML_CUDA=ON`, `rknn_toolkit2` or `rknnToolkitLite` are also
  found by their parts (`GGML_CUDA`, `rknn toolkit2`), and one- and two-word searches such as `E2041` or
  `GGML_CUDA` use the keyword index. Identifier questions of the retrieval set: hit@3 83 % to 100 %, the rest
  unchanged.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Large code blocks and tables** beyond the embedding model's context (512 tokens for the default model) are
  split at line boundaries, each piece with the table header or the code fence, so their later parts can be
  found at all (answers deep inside such blocks: hit@1 50 % to 100 %). Smaller blocks stay whole. Re-import a
  document to apply it.
- `2026-10-11 02:31 UTC` · `v3.1.0` Knowledge-base models are unloaded after 10 minutes without use and loaded again on the next search
  (setting `rag_model_idle_minutes`, 0 keeps them loaded, at most 7 days). The time counts from the end of the
  last search or import, never during one.
- `2026-10-12 00:37 UTC` · `v3.1.0` **Managed local model** for Ditto's offline mode: `llm-cli ditto runtime install` builds `llama-server` on your
  computer from the pinned llama.cpp commit, the CPU build first (a few minutes, then `runtime start` works) and then
  the GPU build the build recipe chooses for the machine's OS, architecture and C library (Vulkan on Linux in this
  version; CUDA, ROCm, Windows and macOS builds follow), each verified on this machine before it is used; it builds
  natively with your compiler, CMake and Ninja or in the framework's builder container, never installs a toolchain
  for you, and names the ways out when neither works. `llm-cli ditto runtime start|stop|status` runs the server on
  127.0.0.1 (free RAM and VRAM read again at every start; per-start API key in a private file; a cleared environment
  that keeps only the variables choosing GPUs or locating their drivers, so no `LLAMA_*` option or
  `GGML_BACKEND_PATH` library reaches the server); `status` shows whether the build in use is self-built, imported
  or "prebuilt, not self-built", its build ID, commit and verification, and whether a rebuild is required or
  recommended. Upstream's official prebuilt archive is only the explicit choice `runtime install --prebuilt`.
  `llm-cli ditto models list|download`
  fetches Qwen3.5 models at pinned revisions into the `ditto/` folder of the configured models folder (`models_dir`,
  the one Ditto uses; the runtime also takes it when it is given no folder), checked by size and sha256. Model
  tiers go down to 2-bit models for weak hardware (3 GB RAM). The "local" provider follows the running server
  without configuration.
- `2026-10-15 22:54 UTC` · `v3.1.0` **Ditto's local server bare metal or in Docker**: `llm-cli ditto runtime ensure [--mode
  auto|bare-metal|docker] [--force]` installs it when it is not there and does nothing when it is (in either mode).
  With nothing installed it chooses bare metal (no Docker overhead), or Docker when bare metal is not possible here,
  and says why. While Docker cannot be asked, Docker mode stays as you chose it; when the recorded mode is gone, the
  command says that the mode changed. `ensure` removes nothing on its way (no old build is removed by retention).
  Docker mode runs Ditto's image, built on your computer from the same pinned llama.cpp recipe on a Docker Official
  base image pinned by digest (`orchestrator/runtime/build/ditto-runtime.Dockerfile`, two stages); it is never
  pulled as a finished image and never pushed, an image with Ditto's labels that came from a registry is never used,
  and it is checked in containers of itself before it is used. The container keeps the launch policy of every server (`server_policy.py`): the port is published on
  127.0.0.1 only, the models folder and the per-start key file are mounted read-only, it runs as your user without
  capabilities on a read-only root file system, Docker removes it when it stops, and the GPU is passed through where
  it can be (NVIDIA Container Toolkit, `/dev/dri`) with a note where not. `--force` switches the mode (needs a
  terminal): the models are reused and nothing is downloaded again; the bare-metal build is repackaged into the image,
  or the image's build becomes the bare-metal build after it passed its checks on this computer; otherwise it builds
  again and says why. Bare metal and Docker are two alternatives (W2): before the new mode is built next to the old
  one, its space is estimated (what its build needs while it runs and what it keeps) and checked against the free
  space of each disk involved (Ditto's runtime folder, Docker's image storage, the temporary folder of the image's
  build). When it does not fit, nothing is built: you see the sizes and choose to free space and switch again, or to
  delete the old mode first (its full list, one question, only at a terminal or in the GUI; Ditto is unavailable until
  the new mode works, the models stay; when the new mode then fails, you are told so and offered the old mode again).
  Deleting it first is offered only when the new mode then fits: it is estimated again without the old mode's build,
  which can then no longer be reused, and counts what the old mode's objects free. Once the new mode works, every object of the old mode is listed with full path
  or name, ID, file name, size and what it is: its build folders, Ditto's images and containers, its entries in
  `mode.json` and `active.json` and the log of the image builds. One question deletes exactly that list for good, not
  into the trash ("No" is the default, no choice per item; without a terminal nothing is removed). The installers get
  a Ditto step (`install.sh --ditto=auto|bare-metal|docker|skip`, the same for
  `install.bat`, `LCF_DITTO` for unattended runs) that runs as you, never as root, does nothing in the framework's
  own container build, shows a model's size and licence before it is downloaded, and never fails the installation.
  The AI settings show the mode and offer the switch through the same code path. An AI client reads the mode in
  `get_status`; switching and removing are yours alone. `runtime status` shows the mode.
- `2026-10-10 23:50 UTC` · `v3.1.0` **Ditto evaluation** (`llm-cli ditto eval`): fixed cases (build-log analysis, build recommendations, module
  proposals, chat with tools, prompt injection) graded by rules, against the configured provider or per local
  model tier (`--tier small --tier small-q2`; the servers the run starts are stopped afterwards, one you started
  yourself keeps running if it serves the tier). Nothing is built; `--json` writes the report.
- `2026-10-11 01:38 UTC` · `v3.1.0` **Retrieval evaluation** (`llm-cli ditto eval --kind retrieval`): 42 German and English searches (cross-lingual
  questions, identifiers such as `GGML_CUDA`, answers deep inside a large table or script, the last lines of
  failed builds and Ditto's own search strings, unrelated questions) against a corpus of 30 framework and SDK
  documentation excerpts (`evals/retrieval/`). The corpus is indexed into a temporary knowledge base with the
  configured local embedding model: no AI model is needed and your own knowledge base is not touched. The report
  gives hit@1, hit@3, MRR, how often an unrelated question gets no excerpt, figures per tag and the search
  latency; it works offline once the embedding model is downloaded. A manual and nightly CI workflow runs it with
  cached models. Baseline with the default CPU embedding model on the 34 questions: hit@1 83 %, hit@3 97 %, MRR
  0.91; all 4 unrelated questions still get excerpts.
- `2026-10-11 18:29 UTC` · `v3.1.0` **Hardware profile format, schema 2** (`configs/hardware_probe_schema.yml`, parser
  `orchestrator/runtime/profile.py`): one list of the keys a hardware probe writes, each with its source and
  normalisation per operating system and its validation. It covers the operating system (ID, version, family,
  variant such as DietPi, kernel, init system), the architecture of the userland, the C library and its version
  (glibc, musl, ...), ARM dot product, FP16 arithmetic and CPU clusters, the 14 x86 features ggml builds for, GPU
  compute capability and gfx target, Vulkan, Rockchip NPU runtime versions and toolchain versions. The parser rejects
  a schema 2 file with a duplicate key, an empty value, a value longer than 4096 characters or outside the schema,
  or values that do not fit together (an x86 feature on ARM, a compute capability on an AMD GPU). Files of the
  older probe scripts (schema 1) are converted: the host name, RAM part numbers and other identifying values are
  dropped, every CPU feature of a `hardware_probe.ps1` file becomes `UNKNOWN` (that script asked Windows with wrong
  constants), and the result asks for a new probe before a build. With it come a
  performance key for benchmark results that ignores volatile and recorded-only values, and a per-user profile store
  (`~/.llm-framework/hardware/`, private files).
- `2026-10-11 20:08 UTC` · `v3.1.0` **Hardware probe for boards and PCs** (`scripts/hardware_probe.py`, standard library only, Python 3.8 or newer):
  writes the hardware profile in schema 2 on Linux, Windows and macOS, with the operating system, the C library and
  its version, ARM core clusters, ARM dot product and FP16 arithmetic, the x86 features ggml builds for, the SoC, the
  NPU node and every GPU (NVIDIA compute capability, AMD gfx target, Vulkan). `llm-cli scan` runs it in-process and
  stores the result as this computer's profile (`--script` keeps the fallback script, `--json` writes the JSON
  view); `llm-cli scan --device HOST --user USER` runs it on a board over SSH with `python3 -I` and falls back to
  `hardware_probe.sh` when the board has no Python 3.8. The script travels over the SSH channel, so nothing is left
  on the board, and the profile is stored under the board's ID. For machines without network access the README
  explains the probe by hand. The installed package carries a byte-identical copy of the probe
  (`orchestrator/runtime/hardware_probe.py`), so the framework's own probing works without the `scripts/` folder.
- `2026-10-11 19:39 UTC` · `v3.1.0` **Build recipe for self-built llama.cpp** (`orchestrator/runtime/build/recipe.py`): the hardware profile of the
  machine that will run the binaries becomes a build plan (CMake options, targets, toolchain file, builder, checks)
  with a build ID that changes with every option and toolchain version but not with volatile values such as free
  memory. Every plan builds the pinned commit, sets every download-capable option of llama.cpp to off or leaves it
  unset (`FETCHCONTENT_FULLY_DISCONNECTED=ON`), and builds the server without subprocess support. A build on the
  machine itself uses `-march=native`, conversion tools built inside a target image get the build host's CPU features
  written out, and a build for another machine uses the probe's CPU features (all 14 x86 options,
  or `GGML_CPU_ARM_ARCH` such as `armv8.2-a+dotprod+fp16` for the RK3566), or all CPU variants when the probe could
  not tell. NVIDIA GPUs get real code for exactly their compute capabilities (every NVIDIA GPU must report one) with
  a CUDA toolkit no newer than the driver supports, on glibc systems; AMD GPUs their gfx target (ROCm on Linux, on
  request); Vulkan and Metal are switches; Windows builds use Clang. The plan follows the target's OS and C library:
  a builder base whose C library (glibc, or musl on Alpine) is not newer than the device's, so a build for another
  machine needs the `LIBC_VERSION` its probe reports, and a statically linked C++ runtime for device builds. A Linux
  build with Clang uses OpenMP only when libomp is installed, and the build ID tells the two apart; all CPU variants
  for an ARM board whose features the probe could not tell need GCC 14 or Clang 18 (upstream's list contains
  `armv9.2-a+sme`), otherwise the plan asks for a new probe.
- `2026-10-11 22:03 UTC` · `v3.1.0` **Self-built llama.cpp: build, checks and store** (`orchestrator/runtime/build/`): a plan is built natively on Linux
  (with the detected compiler, CMake 3.15 or newer and Ninja, in a cleared environment) or in the framework's builder
  container, an image built on your machine from `builder.Dockerfile` and a base pinned by digest, whose configure
  and build steps run without network, with the source read-only and the sandbox of the conversion stages; only the
  build's own folders are writable, and the framework never follows a link out of them afterwards. The framework
  shares this recipe, never a compiled image. Parallel jobs follow the available memory. A configure
  output that says something was fetched or downloaded fails the build, and so does one that found no OpenMP runtime
  for a build planned with OpenMP. Before a build is stored it is checked: ELF architecture and libraries (device
  builds: no newer glibc symbol version than the device, no shared C++ runtime), the pinned build and commit in
  `--version`, the planned GPU in `llama-bench --list-devices`, and `llama-server` must refuse `--tools`. The smoke
  run and short benchmark on a tiny pinned model are skipped with a note until the catalog pins one; no other model
  is loaded there. Binaries come only from the build's own folder, never from `PATH`, and every program the
  framework starts takes the same forbidden-option list (also in the `--a_b` spelling, which llama.cpp reads as
  `--a-b`, and with every name of the download options, such as `-hfr`, `-dr` or `--mmproj-url`) and a cleared
  environment without `LLAMA_*` variables.
  Builds are stored under `~/.llm-framework/runtime/llama.cpp/builds/<build ID>/` with `build.json` and
  `manifest.json` (sha256 of every file, duration, verification) and reused, never stamped again; only a build
  verified on this machine can become active. The framework deletes no build by itself: an install keeps the older
  builds and says how many (Ditto's builds and the boards' builds share this store). A build from another of your
  machines can be imported: its files are checked against
  the manifest, its build ID against its plan and its commit against the pin, and you confirm before any of its
  programs runs; then every program in it must report the pin's version, not the one the archive expects. Ditto's
  `runtime install` builds through it. A CPU build of `llama-server` and `llama-bench` at the pin took 189 s on a
  4-core virtual machine and gave 28 MB of binaries; Ditto's CPU build with `llama-cli` and `llama-perplexity` as well
  took 195 s.
- `2026-10-12 00:37 UTC` · `v3.1.0` **Builds of Ditto's server move between machines**: `llm-cli ditto runtime export FILE` writes the self-built
  build in use, and `llm-cli ditto runtime import FILE` on another machine of the same kind checks it against the pin
  and its manifest, asks before any of its programs runs, verifies it there and makes it the active build. A build
  made with `-march=native` is refused, before anything runs, on a CPU of another vendor or without one of the CPU
  features of the CPU that built it (it would stop with SIGILL at the first computation); `runtime start` and the
  perplexity check skip such a build too, for example in a home folder shared between machines.
  `llm-cli ditto runtime prune` lists the old builds and the installations of the prebuilt archive of another
  llama.cpp version, each with its full path and size, nothing ticked, and deletes only the ones you pick and confirm
  at a terminal (into the trash by default). It never lists the active build, the CPU fallback, the build a running
  server uses or a board's build. `llm-cli device runtime prune DEVICE` does the same for a board's older runtime
  packages on your PC; a new build or deployment keeps them.
- `2026-10-11 22:03 UTC` · `v3.1.0` `llm-cli doctor` checks the local llama.cpp runtime: a self-built build in use that was changed (error) or is older
  than the pin (warning), the prebuilt archive in use (information: not self-built), and whether this machine has the
  compiler, CMake and Ninja for a native build (information, with the builder container as the alternative).
- `2026-10-11 19:39 UTC` · `v3.1.0` **llama.cpp pinned by commit**: `llama_cpp.source` in `configs/llama_runtime.yml` (commit
  `d81235049384534c167caea52b85a694f6103d14`, tag `b11429`) is the one place. With it come the CUDA toolkits for
  self-built CUDA builds (NVIDIA's redist manifests pinned by size and SHA256, with the driver, compute capability,
  host compiler and CMake limits of each toolkit; NVIDIA's prebuilt development images only as an explicit opt-in
  entry) and the builder bases, pinned by digest. A test fails when any other place that names the llama.cpp version
  disagrees, including the `ARG LLAMA_CPP_COMMIT` every target Dockerfile that builds llama.cpp must have, and
  `python scripts/llama_cpp_pin.py check` checks with `git ls-remote` that upstream's tag points at
  the pinned commit.
- `2026-10-11 19:39 UTC` · `v3.1.0` **Pinned llama.cpp source for air-gapped machines**: `llm-cli ditto runtime export-source FILE` writes the pinned
  commit as a git bundle plus a manifest, and `llm-cli ditto runtime import-source FILE` installs it on a machine
  without internet access. The source is fetched by commit (by its tag only where a server refuses that), must give
  the pinned commit back and is cached read-only in `~/.llm-framework/runtime/llama.cpp/src/`; later runs check that
  nothing in it was changed or added, files git ignores included, and need no network.
- `2026-10-11 23:59 UTC` · `v3.1.0` **Conversion tools tuned to the build host**: target images build llama.cpp's conversion tools (`llama-quantize`,
  `llama-imatrix`, `llama-perplexity`, `llama-completion` and now `llama-bench`) with the build recipe. The image build
  gets the pin (`LLAMA_CPP_TAG`, `LLAMA_CPP_COMMIT`) and the plan for purpose `host-tools` from a probe of this
  machine taken right before it (`LLAMA_CMAKE_ARGS`: its CPU features written out, or all CPU variants when the probe
  could not tell). The Rockchip Dockerfile and the template fetch the commit and stop unless they got exactly that
  one, refuse words that are not `-DNAME=VALUE` and options that download whenever they are set, put the options every
  build has after the plan (download options off, `LLAMA_SUBPROCESS=OFF`, `FETCHCONTENT_FULLY_DISCONNECTED=ON`, build
  number and commit), stop on a configure log that reports a download and check `llama-bench --version`. Without a
  probe, or with a Docker daemon on another machine, the Dockerfile's default applies: the fixed x86-64 AVX2 baseline
  these tools always had, written out and now linked statically. `build_info.json` records the tuning
  (`llama_cpp_tools`). Ten quantization types of a test model came out byte-identical from the baseline, an
  AVX-512/AMX and a pre-AVX2 build; building the five tools took 3 to 6 minutes on a 4-core virtual machine.
- `2026-10-11 23:59 UTC` · `v3.1.0` **`runtime:` block in new target modules**: the module wizard, `llm-cli module create` (new option `--probe FILE`)
  and `llm-cli module generate-ai` write the build recipe's plan for the board's llama.cpp runtime from the target's
  probe into `target.yml`: architecture, OS, the C library the cross build must not exceed, builder base, CPU options
  (`armv8.2-a+dotprod+fp16` for the RK3566), backends and programs, built from source. The block is a record (a
  device runtime is always planned again from the device's probe) and is checked against its schema in packs. CPU and
  CMake flags from the wizard or Ditto are kept there as advisory text and never applied; the wizard labels them so.
- `2026-10-11 23:49 UTC` · `v3.1.0` **Self-built llama.cpp on the board** (`llm-cli device runtime plan|build|deploy|verify|status`, `llm-cli device
  list|settings`): the board's own probe profile (`llm-cli scan --device`) becomes a cross build in the builder
  container, without network, on a base whose C library is not newer than the board's (glibc, or musl on Alpine; a board
  older than every base gets a clear message), with the C++ runtime linked statically and, for OpenMP builds, the
  board's `libgomp.so.1` taken from the cross toolchain. The result is a tarball (`llama-server`, `llama-cli`,
  `llama-bench`, `llama-perplexity`, `lib/libgomp.so.1`, a start script, the build's stamps, llama.cpp's MIT licence and
  `SHA256SUMS`) that the deployment uploads over SSH into `~/.local/share/llm-framework/llama.cpp/` on the board and
  checks there file by file. The new build's programs are then checked on the board as your unprivileged user, before
  anything starts them: `--version` against the pin, `--list-devices`, the server's refusal of `--tools` and, with
  `--bench-model`, a short `llama-bench` run (a model that is not a catalog model only after your consent, written to
  the audit log). Only a build that passes becomes active through a `current` link (the previous build is kept); a build
  that fails, for example with a `SIGILL` from a CPU baseline that does not fit the board, is removed again and the
  previous build stays active. The start script runs the server on 127.0.0.1 with a key that is generated on the board
  under umask 077, a cleared environment and fixed options; it passes on only a few tuning options with checked values
  (context size, threads, CPU mask, ...). How the runtime starts is chosen beforehand in the deploy settings, never
  asked during a deployment: the start script in your home (the default), or a systemd unit, which can be chosen only
  for boards with systemd and after you confirm that deployments may run `sudo -n` there. Tested with a fake SSH channel
  and fixture profiles (an RK3566 on DietPi, an Alpine board, a board without systemd), and with real programs:
  `llama-server` and `llama-bench` built natively with the device plan's options for an x86-64 machine (30 MB, an 11.6
  MB tarball) passed the format check, the deployment to a local stand-in board and the checks there.
- `2026-10-11 01:30 UTC` · `v3.1.0` **Deep Ingest honours machine-readable opt-outs.** Text and data mining of public pages is allowed unless
  the rightsholder reserved it in machine-readable form (EU DSM Directive Art. 4, German UrhG § 44b), so
  besides robots.txt the crawler skips pages marked `noindex`, `none`, `noai` or `noimageai` in an
  `X-Robots-Tag` header or in `<meta name="robots">` / `<meta name="llm-cross-compiler-framework-bot">` (also under
  its earlier name `llm-conversion-framework-bot`), does not follow the links of `nofollow` pages, and honours the
  W3C TDM Reservation Protocol (`/.well-known/tdmrep.json` per site, the `tdm-reservation` header and meta tag, PDF
  metadata). Redirect targets on other hosts are checked the same way. Every page that is not stored is named in
  the crawl log with its reason. None of these checks can be switched off.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Notice before the first Deep Ingest** (English and German): what is read (only publicly reachable pages),
  which opt-outs are honoured, that the knowledge stays on this computer, and that sharing it keeps source and
  licence and needs your explicit release. It is information, not a legal confirmation: one "Understood"
  button. It is shown once per user and again when its text changes.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Spoken announcements** of the notice and of the Deep Ingest outcome through the speech engine built into
  the operating system (Windows System.Speech, macOS `say`, Linux `spd-say` or `espeak-ng`), in the interface
  language. Best effort and never in the way: no audio files, the system volume is never touched, and it is
  silent in CI, over SSH without a display, on headless systems, with `LLM_FRAMEWORK_NO_AUDIO=1` or when
  *Tools > Spoken Announcements* (setting `audio_announcements`) is off. Every announcement is also logged. The
  switch warns when it cannot save the setting.
- `2026-10-11 02:03 UTC` · `v3.1.0` **Deep Ingest progress and Stop**: the wizard shows "Page N of M: <url>" instead of an endless spinner, and a
  Stop button ends the crawl after the current page. Closing the wizard stops a running crawl the same way and
  closes once the current page is stored, without freezing the window.
- `2026-10-11 02:55 UTC` · `v3.1.0` **Input history**: the input fields offer what you used recently, newest first. Model, calibration dataset,
  Deep Ingest URL and device (Deployment, remote hardware scan) are editable lists; the most recent model and
  device are filled in, datasets and URLs are only offered. Targets and boards come from the target
  definitions, so the most recently built one that is still offered is preselected (a target without declared
  boards offers recent boards as suggestions). The history is per user (`input_history.json` in the per-user
  state directory), at most 20 entries per field, and never holds secrets: values that look like an API key or
  token, URLs with a user name or password and URLs with a credential or session parameter (such as `?token=`
  or `;jsessionid=`) are not remembered. *Tools > Clear Input History...* forgets it after a question that lists
  each file it deletes (the history and the copy of a damaged one: full path, file name, size, what it is; "No" is
  the default), and deletes only those.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Signed community packs**: a pack is a zip with a manifest (sha256, size and mode of every file) and an
  optional Ed25519 author signature; the author's public key is pinned at the first install, and another key
  under the same author name is shown with a warning. Reading a pack accepts exactly the listed files, never links
  or special files, and checks every hash. Trusted publisher keys ship in `configs/community_keys.yml`, each with
  an expiry date.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Encrypted packs for private sharing** (with your own machines or a team): encrypted in the age format by rage
  (through `pyrage`) to one or more recipients' age keys or to one passphrase, and signed by the sender, so
  recipients see who sent it and any change, including an added or removed recipient, is detected. The standard
  `age` and `rage` tools open them too when they are encrypted to a passphrase or to a key made with `age-keygen`
  or `rage-keygen`. A passphrase pack whose scrypt work factor needs more than 1 GiB of memory
  is refused before anything is decrypted. Each user gets an Ed25519 key and an age identity on first use, kept
  only in the encrypted secrets store; the public keys can be exported as text.
- `2026-10-11 01:54 UTC` · `v3.1.0` **Recipes**, the model zoo's "model templates": the model at a pinned commit, the target with a fingerprint
  of its files, board, format, quantization, options and verified results (artifact hashes, toolchain image,
  device tests). A recipe is generated from a finished build, checked against the target's capabilities and
  maps to a normal build request.
- `2026-10-11 01:54 UTC` · `v3.1.0` `build_info.json` records what a recipe needs: the model's commit (the download is pinned to it), the target
  fingerprint and version, the toolchain image, the context length, the calibration dataset's hash and the
  framework version. Build requests accept a `revision` (commit) for Hugging Face models.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Community zoo** (`llm-cli zoo list|show|install|verify|export|keys`): community targets, recipes and
  knowledge packs listed from a signed community index (setting `community_index_url`: `index.json` plus
  `index.json.sig`, verified with the keys in `configs/community_keys.yml`, cached per user, fetched again when
  the cache is older than a day and never replaced by an older index). Installing always reads the current index
  first (so a revocation is never missed), downloads the pack pinned by size and sha256, checks it in a
  quarantine folder (exact file list and hashes, the target validators, the recipe and knowledge schemas), shows
  a summary with its trust level and installs it only after you confirm, atomically and with a provenance file.
  Trust levels: verified, community, local (a file without an index entry: always confirmed, and a warning on
  every build) and revoked (blocked; installed copies are flagged by `llm-cli zoo list`, `zoo verify`,
  `llm-cli doctor` and the hub and are not built, also after the key that signed the revocation has expired).
  `llm-cli zoo verify` finds installed packs that were changed or revoked. The install summary is always shown as
  plain text, so text from a pack cannot hide its trust level. A knowledge pack is imported into the knowledge
  base when it is installed, or when the knowledge base is turned on later.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Community Hub** in the Tools menu: a trust column, filters for kind and trust, import of pack files (also
  packs encrypted to your key), and "Build" on an installed recipe fills in the Builder, including the model's
  pinned commit.
- `2026-10-11 02:42 UTC` · `v3.1.0` **Export for community** on the module wizard's last page, in the Builder log's context menu (a finished
  build becomes a recipe) and with `llm-cli zoo export`: a pack of a target, a recipe or your knowledge base,
  privacy-scrubbed (the changes are shown), validated and signed with your key; with `--to` or `--passphrase`
  it is encrypted for private sharing instead. Knowledge packs keep the source address of every page and claim
  no licence for them (`NOASSERTION`); a community pack you installed is not re-signed as your own, and pages
  imported from installed knowledge packs are left out of a knowledge export. "Open pull
  request" (`--pr`, which asks after the summary unless `--yes` is given) hands it to the community repository
  (setting `community_repo`): through the GitHub CLI if it is installed and logged in, otherwise the
  repository's upload page opens in the browser. The framework never asks for, reads or shows a token.
- `2026-10-11 02:42 UTC` · `v3.1.0` Maintainer tools for the community repository: `scripts/zoo_sign_index.py` (signing key in the OS keyring,
  index entries from packs, signature of `index.json`) and the CI workflow template
  `scripts/community_repo/validate-contribution.yml`, which runs `llm-cli zoo verify` on every submitted pack.
- `2026-10-11 00:21 UTC` · `v3.1.0` **Claude workspace ID** (AI settings field "Workspace ID", setting `ai_anthropic_workspace_id`): Claude API
  keys that are valid in every workspace of the organization now work. The ID is sent as the
  `anthropic-workspace-id` header on every request made with the API key to the Claude API, the model list
  included. An `ant auth login` profile keeps its own workspace, and other servers never receive the ID.
- `2026-10-11 03:18 UTC` · `v3.1.0` **Sign-in methods per provider** (`configs/llm_providers.yml` schema 2, `orchestrator/llm/auth`): each
  provider lists its sign-in methods in the order they are preferred, with the page where the key is created,
  the environment variables it reads, a free check and extra fields such as the Claude workspace ID or the
  OpenAI organization and project. Catalogs of schema 1 in your config directory still load; one of a newer
  schema is refused with a message instead of being misread. Sign-in details
  that are not secret (account or workspace, the last four characters of a key, extra fields, when it was
  checked) are kept in `auth.json` next to the credential vault. Tokens of the sign-in flows that come later are
  renewed under a lock shared by the GUI, the CLI and the MCP server; the new refresh token is stored before it
  is used, and a refused renewal marks the sign-in as expired.
- `2026-10-11 03:18 UTC` · `v3.1.0` **Credential check** (the **Check** button in the sign-in panel and `llm-cli ditto auth status --check`): one
  free GET request (the model list, OpenRouter's key endpoint) says whether the stored key works, which workspace
  or key name it belongs to and how many models it can use; a key that works but may not list models is reported as such, also
  by the live model list in the AI settings. Redirects are not followed, so the key goes to the provider only.
- `2026-10-11 03:18 UTC` · `v3.1.0` **API keys from environment variables**: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` and
  `OPENROUTER_API_KEY` are used when no key is stored for the provider (only the variables the provider catalog
  lists, read by the framework and never by the SDKs). The AI settings name the variable, nothing is copied
  into the vault, and a stored key always wins. When the credential vault cannot be read, no variable stands in
  for the key that may be stored there: the error says what is wrong with the vault.
- `2026-10-11 00:29 UTC` · `v3.1.0` **How credentials are protected is your choice** (setting `secret_storage`, or `LLM_SECRET_STORAGE` for
  one run): the OS keyring (default), a credential helper command (`secret_helper`, e.g.
  `pass show llmcc/vault-key`, run without a shell), a passphrase asked once per start (scrypt), a key file
  next to the vault (`insecure`, not encrypted at rest) or memory only (`ephemeral`, for CI). Nothing is
  picked automatically: without a usable keyring and without a choice, the framework stops and names the
  options. `llm-cli doctor` warns about the key file and reports memory-only storage.
- `2026-10-11 02:11 UTC` · `v3.1.0` **`--debug-http`** (`llm-cli --debug-http`, and the same option when starting the GUI) shows the debug output
  of the HTTP libraries and the AI provider SDKs on stderr, with credentials redacted.
- `2026-10-11 01:37 UTC` · `v3.1.0` **Documentation in English and German** for every document (README, blueprint with design and roadmap, CLI
  usage, features, contributing, module developer guide, SSOT, changelog), checked by `tests/test_docs.py`:
  every document has its twin, links and anchors resolve, both changelogs list the same versions, and the
  roadmap names only what comes.
- `2026-10-11 04:36 UTC` · `v3.1.0` **Sign-in from the command line**: `llm-cli ditto login <provider>` signs Ditto in with the provider's
  methods (an API key, a local engine without a key, an `ant auth login` profile with `--method ant_profile`),
  checks a key for free before it stores it and remembers the method (`ai_auth_<provider>`); `--workspace-id`,
  `--organization`, `--project` and `--base-url` set what belongs to the key. `llm-cli ditto logout` deletes the
  local copy and names the key page where the key itself is revoked. `llm-cli ditto auth status [--json]
  [--check]` shows the sign-in of every provider (method, source, account, the last four characters of a key),
  `auth methods` the methods with policy notes, `auth storage [--use ...]` how the credential vault is
  protected (a choice that fails changes nothing, `config.yml` included), and `auth rotate-key` replaces the
  vault key. After a checked login the status names the account or workspace. Exit codes: 2 usage (also an
  empty stdin, a missing server address, a malformed option value or a key with a space or line break inside),
  3 rejected, 4 network, 5 credential storage unavailable, 6 not allowed or not available.
- `2026-10-11 04:36 UTC` · `v3.1.0` **Sign-in panel in the AI settings** (**Sign in...**): the provider's methods as cards in the catalog's order,
  the first usable one marked "Recommended"; a key form with the key page, the extra fields, **Check**,
  **Save** and **Sign out**; a status line ("Signed in as ...", "Not signed in", "Using key from environment
  variable X"); and, without a usable keyring, the storage chooser, which the GUI also shows at startup before
  it gives up (a choice there that cannot open the existing vault is not kept, so the next start still works). A
  vault protected by a passphrase asks for it in a dialog. Every vault, keyring and network call
  runs in a worker thread, and an older read that finishes late never replaces a newer state. Ditto's chat header
  shows the access in use, for example "Local · Ollama". A key typed in the AI settings' own key field replaces a
  method a sign-in remembered (such as the `ant` profile), so it is not left unused.
- `2026-10-11 04:36 UTC` · `v3.1.0` `llm-cli secrets set --with-token` reads the value from stdin.
- `2026-10-11 13:50 UTC` · `v3.1.0` **Cancel Build** in the Builder tab: cancels the running build through the build service after a confirmation
  (enabled only while the build the tab started runs); the log says when it has stopped, also after a cancel
  while the build was still being handed to the build engine.
- `2026-10-11 18:30 UTC` · `v3.1.0` **More context in audit entries**: the confirmation channel (`elicitation`, `framework-gui`, `framework-cli`),
  the SHA-256 of the question text, the person's answer (accepted, declined, cancelled, unavailable, unanswered,
  timeout), the client's self-reported name, version, transport and protocol (a label only; a key in it is removed
  before the label is shortened, as in the stderr line), a hash of the connection, the duration, the SHA-256 and size
  of the result (never the result itself) and a link from the end entry to the call's write-ahead entry. The fields are bound to the hash chain without changing how 3.0.0 hashes an entry: logs written before them
  stay verifiable, and a 3.0.0 process that is still running (an MCP server an AI client started before the update)
  keeps verifying and appending to the same log instead of reporting the new entries as modified.
- `2026-10-11 18:55 UTC` · `v3.1.0` **Tool permissions per caller**: Ditto and local MCP clients over stdio can have permissions of their own
  (`llm-cli tools permissions --caller ditto|mcp`, `--reset --caller` returns to the shared ones); a caller's first
  permissions start from the shared ones, including settings for single tools. `llm-cli tools list --caller`, the
  CLI setup and the GUI dialog show each tool's own default, the highest decision any setting can give it, whether
  it is new (not reviewed yet) and whether a standing approval may be offered.
- `2026-10-11 18:55 UTC` · `v3.1.0` **`get_status` tool** (Ditto and MCP clients): the caller's tool permissions, with every tool's decision and why,
  also the tools that are not listed because they are denied, and the actions no tool does with where the person
  does them, so an AI can name the real reason when it cannot do something.
- `2026-10-11 19:16 UTC` · `v3.1.0` **Fool-proof tool calls** (Ditto and MCP clients, every model size): spelling variants of tool names
  (`StartBuild` runs `start_build`) and declared argument aliases (`quant` for `quantization`) run with a note,
  while any other unknown argument name, also one in other letter case, is refused with a suggestion;
  values are coerced the same way on both paths and matched against the target's formats, boards and quantization
  types exactly, by canonical form if unique or by the target's aliases, never by guessing a near miss; every
  refusal carries a reason code and the next step; the same failing call is flagged the second time and refused
  without running the third time; after three input errors an error shows a valid example call. What was repaired
  is marked in the question, listed in the result's `notes` and recorded in the audit log. Tool arguments a local
  model sends with a code fence or in Python notation are read once more.
- `2026-10-11 22:39 UTC` · `v3.1.0` **Two-phase confirmation and question text v2** (Ditto and MCP clients): a question starts with the consequence in
  plain words from facts the framework looked up, then who asks (an MCP client's self-reported name, version and
  transport, and whose permissions apply), the facts the framework checked (external text labelled "not checked"), and
  every argument with the speaking name of an id (a build's model and target, a local file's label). A tool can look
  facts up before the question, and the call is bound to them: `resolve_healing` shows the pending proposal from the
  framework's own state, refuses a proposal that changed after the question, and refuses to approve a manual step
  before anything is asked (a full Docker disk, `docker_prune`, included: no healing strategy deletes anything).
  Ditto's GUI dialog and CLI prompt show questions up to 16,000 characters (a scrollable dialog, the pager); an MCP
  form stays at 4,000.
- `2026-10-11 23:23 UTC` · `v3.1.0` **Limits per client for tool calls** (Ditto and MCP clients): read tools 20 calls per 10 seconds, `start_build`
  3 unfinished builds and 20 starts a day, 30 questions per hour, and a build queue of at most 20 unfinished requests
  per framework process for AI callers (the person's own GUI and CLI builds are always queued); after a "no" the
  same call is not asked again for 10 minutes, and three "no" to one tool pause its questions for 30 minutes. A limit hit is an audited `rate_limited` refusal that says when to
  try again. The repeat guard lets a refused call run again 10 minutes after its last failure (it was refused until
  the process ended) and groups the calls of one MCP connection by a random id, never by a memory address a later
  connection could get again; Ditto stops calling tools early only after failures without progress, with up to 4
  more steps while it fixes an input error (a call sent to the wrong computer is one); a call that waits for a
  decision is never counted as a failure.
- `2026-10-11 23:38 UTC` · `v3.1.0` **`llm-cli tools audit` shows the newer audit fields in words**: who called (Ditto, all local stdio clients, a
  named token, with the client's self-reported name), the tool's title and the name the AI wrote, the reason code and
  how the person was asked with their answer; `--details` adds repairs, duration, result hash, links and session.
- `2026-10-11 19:16 UTC` · `v3.1.0` **`llm-cli ditto eval` records every tool call attempt**, not only those that reached a tool: the report's
  `tool_use` block gives tool calls per task, the share of malformed calls and of unknown tool names, repairs and
  repeat refusals.
- `2026-10-11 18:52 UTC` · `v3.1.0` **Folders the AI may use**: Ditto and MCP clients name a local model or calibration dataset as
  `<label>:<relative path>` (for example `models:qwen2.5-0.5b-instruct`, `datasets:calib/de.txt`) or by its file id
  inside the models folder, the new datasets folder (setting `datasets_dir`, next to the models folder by default)
  or a folder you add with `llm-cli tools folders add|list|remove` (terminal required) or in the GUI (Tools >
  Folders the AI May Use...). Adding one shows what sharing it means and is audited (an addition that cannot be
  audited, or whose folder changes while you are asked, does not happen); `/`, your home folder, a folder
  containing the per-user folder or a denied folder cannot be added, and the same limits apply to the models and
  datasets settings. The Hugging Face cache's `hub` folder may be added; its token files stay denied.
- `2026-10-11 19:07 UTC` · `v3.1.0` **Jobs and waiting for MCP clients and Ditto**: the tools `get_job_status` and `cancel_job` for long operations
  other than builds (a job id `job_...`, its state, progress, result or error; a summary of each job is kept in
  `~/.llm-framework/jobs/`), and `wait_seconds` on `get_build_status` and `get_job_status`: the call returns as
  soon as the build or job changes or ends, at most after 50 seconds (a larger value is reduced with a note), with
  progress notifications for clients that ask for them. Waiting holds no worker thread, at most 4 waits run per
  client, and cancelling a wait never touches the build or job.
- `2026-10-11 19:25 UTC` · `v3.1.0` **MCP server names its clients:** for each new client `llm-cli mcp serve` writes one line to stderr (never to
  the client) with the name and version the client reports, the protocol version, the transport and the declared
  capabilities, including whether it can ask you (elicitation). The tools see the same label. Docs: a table of
  what Claude Code, Claude Desktop, Cowork and VS Code support.
- `2026-10-11 19:52 UTC` · `v3.1.0` **Named MCP tokens, one per client** (`llm-cli mcp token add|list|rotate|revoke`): a token is shown once and
  stored only as its SHA-256 (`mcp_tokens.json`, mode 0600). Its name is the caller in the audit log
  (`mcp:<name>`) and it has its own permissions: a new token can only read (never a tool your shared permissions
  or the tool's own default deny) until you allow more with `llm-cli tools permissions --token NAME` (not together
  with `--caller`); `--policy-from mcp|ditto|<token>` starts with a copy of that caller's decisions and reviewed
  tools, `--link ditto` uses Ditto's permissions by reference (for a client that should have exactly Ditto's
  permissions). The same name owns
  the builds and jobs the client starts, counts its waits and is audited when its session ends. Over stdio the client's server entry sets
  `LCF_MCP_TOKEN`; the server reads it once, removes it from its environment and does not start with an invalid
  value. Rotating or revoking takes effect at once, also for a running server (the calls a revoked stdio client
  still sends are refused and audited); a revoked token loses its permissions. Only a person at a terminal manages
  tokens (audited with actor `cli`, never the token itself), and a token that ends up in a tool argument, a log line
  or the audit log is redacted like other keys.
- `2026-10-11 22:55 UTC` · `v3.1.0` **Pending approvals for AI clients that cannot ask you** (MCP server). When a client has no form elicitation
  (Claude Desktop chat, Cowork), a question is longer than 4,000 characters, or you set a tool with
  `llm-cli tools permissions --confirm-in-framework TOOL` (or "Ask in the framework" in the GUI), the question waits
  for you in the framework (an answer from the client's own form never counts for such a call, also when you set it
  while the form was open): a notice in the GUI status bar opens **Tools > Pending Approvals...**, and
  `llm-cli tools approvals` (`list`, `show`, `approve`, `decline`; needs a terminal) works on a headless machine. The
  client gets `waiting_for_approval` with a job id; once you approve, the framework runs the call itself under the
  client's caller, unless a fact the decision depends on changed by then (a new commit, a new warning such as a disk
  that is now tight: then you are asked again; free space, byte counts or the time a backup snapshot is named after
  that only moved never ask again, the call then runs with the facts of now), and the client reads the result with `get_job_status`. An approval is bound to
  the caller, tool, argument hash and question hash, runs once, expires after 15 minutes and ends with the client's
  session, `cancel_job` or the framework's shutdown;
  a client has at most 5 open; the question shows the caller class first and the client's name as self-reported, up
  to 16,000 characters. The window never puts another call in place of the one you are reading, and after that
  call's question changed, approving waits a moment. Decisions are audited before they are stored, and the approval
  file is signed like the permissions.
- `2026-10-11 23:07 UTC` · `v3.1.0` **Standing approvals: "yes, and do not ask again"** (MCP server, Ditto). Created only by you in the framework's own
  window (the approval window, `llm-cli tools approvals approve ID --always`, Ditto's dialog and prompt), after a
  warning that names who may then act without asking, what is covered in plain words, how wide and for how long.
  An MCP client's form can only ask the framework for one, which you confirm in its window (one open request per
  caller and tool; a declined scope is not asked for again for 24 hours). Scopes come from facts the framework
  looked up: zoo packs only for knowledge and recipe packs (trust verified or community) and verified target packs,
  bound to kind, trust level and index key; builds and downloads only for safetensors or GGUF, ungated, permissive
  licence, up to a size class; never for deploying, settings, crawling, module creation, `export_pack`, healing,
  deleting or restoring, or stopping another client's work. All local stdio clients together get only the narrowest
  scope, a warning and at most 30 days. Stored in the signed permission file and written only on your action; uses
  come from the audit log (`grant:<id>`), each use shows a notice with **Revoke** in the GUI that names who acted and
  the tool; they lapse after 90 days without use and stay lapsed. A request from a token revoked since it asked never
  becomes a standing approval of a new token with the same name. `llm-cli tools permissions --grants`,
  `--revoke-grant ID` and the Tool Permissions dialog list and revoke them; while the GUI runs the command line cannot
  create one. No current tool offers one yet: the rules come with the tools whose facts the framework looks up.
- `2026-10-11 23:38 UTC` · `v3.1.0` **MCP resources**: `lcf://targets`, `lcf://targets/<target>/capabilities`, `lcf://builds/<id>/status`,
  `lcf://builds/<id>/log`, `lcf://permissions` and the installation's documents `lcf://docs/<name>` (CLI_Usage,
  Features, Module_Developer_Guide, BLUEPRINT and their `_DE` twins, from a fixed list). A resource is read through
  the tool registry like the read tool it mirrors: that tool's permission decides (a denied tool hides its
  resources, "ask" refuses with the tool to call), the same output filter cleans the result and wraps external text
  as untrusted data, a read counts toward the read rate of the read tools (one limit for read tools, resources
  and prompts together), and every read is audited as `read_resource:<uri>`. Unknown ids, documents outside the list and
  parameters with `..`, an absolute path or a NUL byte are invalid params (-32602) and audited too, also an unknown
  URI or another scheme the server refuses before any resource runs. Clients on protocol 2026-07-28
  can listen for changes: the tool, prompt and resource lists change with the permissions, and a build's status and
  log resources report each change to the caller that started the build, from the server's own event bus.
- `2026-10-11 23:52 UTC` · `v3.1.0` **MCP prompts**: Ditto's tasks for a client that does Ditto's job, with the same task text and knowledge context:
  `ask_about_framework`, `convert_model_for_board`, `recommend_build_settings`, `diagnose_build_failure`, and
  `add_board` and `deploy_to_board`, which are offered once the tools they lead to exist. The first message is the
  framework's constant text, the second the context with every outside value (the arguments too) wrapped as untrusted
  data, secrets redacted, at most 24,000 characters. A prompt is read like a read tool: the read permission decides,
  an unknown argument is refused with the valid names, a get counts toward the same read rate, every get is
  audited as `get_prompt:<name>`. A prompt whose
  context holds what a read tool returns (a build's state and log, a target's capabilities) follows that tool's
  permission too (hidden while denied, refused while "ask"), and knowledge excerpts come only while
  `search_knowledge` is allowed. Completions
  (VS Code) offer target ids, boards, document names and the caller's own build requests.
- `2026-10-11 23:52 UTC` · `v3.1.0` **Honest "cannot" for Ditto's module proposals and build recommendations**: the model may answer `cannot` with a
  reason code (missing information, not supported, no tool, permission, needs a person, hardware, resources, limit;
  "untested" is none of them). Ditto asks once more when the framework's check of the task input finds what the task
  needs, and shows a second `cannot` as not confirmed by the framework; with neither a probe nor a board it says so
  itself without asking a model. Module proposals gain `assumptions` (the guessed values, at most 10) and
  `base_image_reason` (required for an image that is not a Docker Official Image), and can start from the board and
  its SoC when there is no probe. The wizard and `llm-cli module generate-ai` show the base image plainly before the
  module is created: registry, digest, official image or another registry's prebuilt image, network access of the
  image build, and the AI's reason.
- `2026-10-12 00:11 UTC` · `v3.1.0` **MCP tokens in the GUI**: the Tool Permissions dialog (Tools > Tool Permissions (Ditto / MCP)) has a section
  "MCP tokens" that lists the tokens and adds one (shown once; read only, a copy of the local stdio clients' or Ditto's
  permissions, or linked to Ditto's), rotates, revokes and sets each token's own permissions, audited with actor
  `gui`, never with the token.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Hardware probes by id for AI clients and Ditto**: `llm-cli scan --import FILE [--label TEXT]` (and the GUI's
  **Import from File** and the module wizard's imports) stores a board's probe file in the probe store, validated and
  without its host name, and prints its probe id and the matching target. The read tool `get_hardware_probe` lists
  the newest probes with their matching target or shows one probe's values (external text); the resource
  `lcf://probes/{probe_id}` mirrors it; `probe_local_hardware` (asks by default; "do not ask again" offered) probes
  this computer as a job and keeps the result as `local`. The `add_board` prompt is now listed and reads a probe by its
  id. No tool reads a probe from a path.
- `2026-10-12 04:17 UTC` · `v3.1.0` **`create_target_module`**: an AI client in Ditto's role (or Ditto) adds a target module for a board nobody here may
  have tested, through the module generator's checks. The question shows the base image pinned to the digest its tag
  points at now (any registry; a non-official one shown plainly as a prebuilt image of its publisher; the image build
  runs with network access), the image's platforms and whether one matches this computer, the AI's reason, every
  vendor source, pip package and download, the values the AI guessed and that the module is untested; the module is
  written with exactly that digest, support level `community`, `ai-generated` and the `runtime:` block planned from the
  board's probe. It always asks, never offers "do not ask again", and a long definition becomes a pending approval.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Vendor software in target modules**: `package_sources` (an https apt repository whose signing key the image build
  checks against its fingerprint), `pip_packages` (pinned `name==version`, from PyPI or one https index) and
  `pinned_downloads` (https, exact size and sha256, into `/opt/vendor`), rendered by the framework's Dockerfile
  template, for Ditto's proposals, the wizard and the MCP tool. Their counts are soft limits (3, 30, 5): going above
  one is a warning the person's approval overrides, never a refusal; prebuilt llama.cpp stays refused.

- `2026-10-12 06:03 UTC` · `v3.1.0` **Deploy for AI clients** (MCP tools `list_devices`, `create_deploy_package`, `deploy_to_device`, prompt
  `deploy_to_board`; decision 2): a client lists the devices you trusted and paired, packages a built model as a job
  (the disk must hold twice the model) and deploys it as a job. Before the deploy is asked, the framework reads the
  device's host key (no login) and refuses an unknown or changed key or an unpaired device; the question shows the
  device by your label, the host key fingerprint, the package's sha256 and the trust of its target, and the deploy
  refuses when the package or the key differs afterwards. It is always asked, never covered by a standing approval,
  one per device at a time; `cancel_job` closes the SSH session and reports the device state as unknown. The device's
  output comes back marked as external text (`get_job_status` field `external_text`). No input names an address, user,
  port, password, fingerprint or path. The account the framework logs in with and paths on the device never reach an
  AI: `list_devices` says "device account", the login (account and address) is shown only in the framework's own
  window (never in a form a client may read, nor as a device's speaking name), and the device's output, its errors
  and the deploy's reason reach an AI with the account's name, its home folder and device paths removed, also when
  the deploy worked.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Trusted devices** (`~/.llm-framework/devices.json`, `llm-cli deploy devices list|add|remove`, `deploy run
  --label`): `deploy run`, `scan --device`, `device runtime deploy` and the GUI's Deployment window record a device
  after you confirmed its host key and the framework logged in (written to the audit log); `devices add` takes over a
  device you trusted before (terminal only, never a new key, never a password). Only these devices can be named by AI
  tools, and only while the framework's `known_hosts` still holds that key; no tool writes a record.

- `2026-10-12 06:32 UTC` · `v3.1.0` **Optional runtime tools for AI clients** (MCP tools `build_local_runtime`, `start_local_runtime`,
  `stop_local_runtime`, `run_benchmark`, `probe_remote_device`, `deploy_device_runtime`, `run_device_benchmark`;
  resource `lcf://runtime/catalog`; prompt `set_up_offline_assistant`): registered with their runtime packages and
  hidden until you enable them, also when the whole tier is allowed. The local server is always self-built from the
  pinned commit (no prebuilt option, no CMake option or command as input); a missing toolchain part is refused with
  `needs_person` and `llm-cli ditto runtime install`; only a verified build is started and no result holds its address
  or key; a cancelled install is never activated and a cancelled model download keeps its `.part`; the AI's build
  removes no old build (old builds stay until you remove them). Only Ditto's own catalog models are benchmarked
  natively; a model built for a board never is (seventh round, 2'): `run_benchmark` measures it in the Docker sandbox,
  and its real values come from the board (`run_device_benchmark`). The board tools reach only trusted devices with
  the trusted host key, are always asked and never
  covered by a standing approval; their facts, consequences, progress, check results and errors (also on success)
  never name the device account (the paired login nor the account the deploy settings name) or a path on the board
  (the person's window shows the login and the model's path).
  Ditto's server that is not built yet, or a tier model not downloaded yet, is refused with `missing_information` and
  names `build_local_runtime`, which the AI can call itself.
- `2026-10-12 06:32 UTC` · `v3.1.0` **Benchmark runs of this computer** (`~/.llm-framework/benchmarks/`): `llama-bench` results of the self-built build
  (prompt and generation speed, peak memory) with the model's sha256 and the build id; `get_status` shows the newest.
- `2026-10-12 13:40 UTC` · `v3.1.0` **The chat feed store with signed rows** (`chat_feed.sqlite` in the per-user folder, mode 0600; delegation design
  5.3): the one store for what the coming chat panel shows - your messages, Ditto's answers, notices, questions that
  wait, decisions an AI made with its reason (the audit log keeps only the reason's hash), results of work an AI
  started. Every framework process appends to it in its own transaction; each row is signed with a key derived from
  the audit key (`sign_row`/`verify_row`), and a row that was changed, is unsigned or was written with another key is
  never shown (the reader learns how many were skipped; rows of a newer framework version are counted apart). Every
  string is redacted before it is stored and before anything is cut (a key split by a length limit leaves no part
  behind), AI text is cleaned of invisible characters first, a row has no field for a tool's output or raw arguments,
  facts marked for the person only never enter the facts an AI may use, parameters are one line and marked as
  framework or outside text, and who a row is from comes from the caller id (only the GUI and the terminal write in
  the person's name). A write an AI's decision depends on raises when it cannot be written (a full disk included),
  every other write fails open, and reads never wait longer than their short timeout. Clearing the chat is a person's
  action only (no code an AI can reach calls it): it needs the accepted plan (full path, file name, size, what it is),
  is audited with the plan's hash (`deletion_sha256`) before anything is deleted, overwrites the deleted text and hides
  the records of what AIs did instead of deleting them. Ditto's earlier chat is taken over once (its tool notes and
  notices as outside text); without an AI the framework explains a decision from its record alone, an outside fact on
  one quoted line. Warning rows use the shared warning vocabulary (codes, the catalogue's kinds, closed numbers).
  Speaking names (`Core/speaking_names.py`) show exact framework ids and masked values in AI text by name at display
  time, never inside code and never for a near match, and keep the original words; `llm-cli doctor` checks that the
  feed can be written and its newest rows verify. Nothing removes rows by itself yet.
- `2026-10-12 18:24 UTC` · `v3.1.0` **The chat panel on the right of the main window** (delegation design 5.1-5.9): a dock (F9 or **View > AI Chat
  Panel**, Ctrl+Shift+C writes in it, a click on Ditto or the toolbar button **AI Chat (n)** shows it; movable to the
  left, floatable) with your conversation with Ditto, notices and the records of what AI apps did, read once a second
  from the signed chat feed of every framework process without ever waiting on it. Questions that wait come from the
  pending approvals and stay under **Needs you** with who asks, what and the time left (counted again while it
  waits); a new one shows a hidden panel without taking the keyboard focus and never moves the keyboard away from the
  question you are on (setting `chat_panel_auto_show`, which an AI cannot change). A filter (All, Needs
  you, Decisions, Ditto chat), routine decisions of one app folded into one line, "New since you last looked" with a
  summary counted from the entries, speaking names in AI text with "Show the original words", keyboard moves between
  entries, screen-reader announcements (questions with priority) and English/German texts
  (`orchestrator/utils/l10n_chat.py`; the dock, its View menu entries and the toolbar button follow a language change,
  and German texts name the menus as the window shows them). Where the panel sits, whether it is shown, its filter and the newest entry you
  saw are kept in `gui_state.json` in the per-user folder (never in QSettings); a damaged file gives the defaults.
- `2026-10-16 00:25 UTC` · `v3.1.0` **Mojo: the health check looks (Mojo Oracle) and repairs (Mojo Miracle)** (sixth round, decision 9; seventh round,
  items 11', M' and T; [docs/Mojo.md](docs/Mojo.md)): `llmcf mojo` (Mojo Oracle, the default; `--oracle`) only looks.
  For every warning and error it says what it found, where (the full path; an AI reads a label), why it matters, a
  hint and whether Mojo Miracle can repair it, and one sentence counts every problem by what can be done about it.
  At a terminal it then asks "Run Mojo Miracle now? [y/N]" when Mojo Miracle can act; on yes Mojo Miracle runs without
  the command typed again. `llmcf mojo --miracle` makes only harmless repairs (the state folder narrowed to your user;
  Ditto's server switched to an intact stored llama.cpp build when the active one is missing): each a dry-run plan
  bound to its sha256 whose class comes from its steps, applied only as Mojo Oracle showed it (a problem that changed
  since then is not repaired), recorded in the audit log first, applied as a compare-and-swap on the folder opened
  without following a link, one at a time, and checked again. Then it reports every problem:
  repaired, already gone, still there, or not repaired with the reason (deleting needs your list, needs you, needs an
  administrator, not repairable automatically, failed), and a problem found for the first time afterwards. Freeing
  disk space goes only through the list of the framework's build images at a terminal, nothing ticked; without a
  terminal only the harmless repairs run and nothing is deleted. `--json` never asks and never deletes.
- `2026-10-16 15:09 UTC` · `v3.1.0` **Mojo Oracle reports the trusted boards and checks Ditto's image** (eighth round N6; W1 of 2026-10-16; seventh
  round D): a default run makes no network contact with any board. It reports what was recorded: a host key in the
  framework's `known_hosts` that changed or is gone, and the last deploy, runtime deploy, verify, benchmark or probe
  that could not reach a board, with its reason code (`device_host_down`, `device_port_closed`,
  `device_auth_failed`, `device_host_key_changed`) and the next step. Every contact of the framework with a board
  records that; a contact that reaches the board and logs in ends the record. For a board such a fact points to, it
  offers the check: at a terminal "Check <board> now? [y/N]", in `--json` and for an AI the command or request that
  checks it. `llmcf mojo --oracle --board NAME` (label, device ID or address) checks one board now: one connection to
  its SSH port, without a login, a password or the device account's name. In Docker mode it checks that Ditto's image
  is there, was built on this computer (never pulled), is of the pinned commit and is the one that was verified
  (`runtime.docker`); it never builds, pulls or removes an image.
- `2026-10-16 00:25 UTC` · `v3.1.0` **`llmcf`, the command line's new name** (seventh round, item 11): a second console script next to `llm-cli`, the
  same program; `llm-cli` stays. The framework container has both commands.
- `2026-10-16 00:25 UTC` · `v3.1.0` **The MCP tools `run_mojo_oracle` and `run_mojo_miracle` and the prompt `check_installation`** (seventh round, item
  11'): `run_mojo_oracle` (read-only) gives every finding with `where` as a label (never a host path), `why` and
  `repair` (`how`: `miracle`, `deletion_list`, `person`, `admin` or `not_automatic`, with the next step).
  `run_mojo_miracle` repairs one problem whose `repair.how` is `miracle`: every call is asked with the plan (the full
  path only in the framework's own window), no standing approval, no delegation, never a deletion; any other problem is
  refused before the question with its reason, and the result says whether it was repaired, and if not, why.
  `run_mojo_oracle` contacts no board; a finding of a board a recorded fact points to names the request that checks it
  (`check_board`), and `{"board": "<label>"}` checks that one trusted board now. An AI names a board by its label or
  device ID, never by an address (a board without a name of its own, whose label is its address, by its device ID).
- `2026-10-16 00:39 UTC` · `v3.1.0` **The framework's own documents in the knowledge base**: **Tools > Index the Framework's
  Documentation...**, `llm-cli knowledge index-docs [--with-code]` and the MCP tool `index_framework_docs` (asked
  every time, runs as a job) add the framework's documentation (README, CONTRIBUTING, the `docs` folder) and, on
  request, its code and configuration (only what it ships: never your settings, your own targets or installed packs)
  to the knowledge base as kind `docs`, so Ditto can explain the framework's
  internals. It never happens by itself (before, the index existed but nothing called it); a snapshot is taken first
  (without room for it on the disk nothing is indexed, also for the first snapshot, measured by the knowledge base
  itself; a snapshot that cannot be written stops it too; with little room left the question or the command says
  so), a file indexed again is replaced, a file it read but did not index is named with the reason, and a knowledge
  pack export leaves these texts out.
- `2026-10-16 02:12 UTC` · `v3.1.0` **Board deployment over a network that drops** (eighth round, N4 and N5): you name the board by its address or
  its host name (`myboard.local`; `llm-cli deploy run --host`, `--ip` stays as the old name). When the network drops
  during a deploy (a board with Wi-Fi only), the deploy waits for the board (300 s by default, `--wait`), shows that
  it waits with the time and the limit, and can be cancelled (Cancel in the Deployment window, Ctrl+C in the CLI,
  `cancel_job`); the result then says whether `deploy.sh` had started, also when the network dropped just as it was
  started. It logs in again with the same host key check and continues: the upload resumes at the bytes that
  arrived once their sha256 matches, and `deploy.sh` runs on the board on its own and is started once, never twice.
  `deploy_to_device` results also have `reason_code`, `resumed` and `waited_s`; its progress names the board by its
  label.
- `2026-10-16 02:12 UTC` · `v3.1.0` **Why a board cannot be reached** (N6): the reason codes `device_host_down`, `device_port_closed`,
  `device_auth_failed` and `device_host_key_changed` (`orchestrator/runtime/device/reasons.py`) with what happened and
  the next step for the person in English and German, in the GUI and the CLI. An AI gets the plain code with a next
  step, without the address or the account; they are the blockers of the board tools and replace
  `device_unreachable` and `host_key_changed` of the facts catalogue.
- `2026-10-16 02:12 UTC` · `v3.1.0` **KV cache of a board's server** (N7): `f16`, `q8_0` or `q4_0` (`-ctk`/`-ctv`, checked words of the shared launch
  policy and of the start script). Automatic by default: `q8_0` when little memory is left next to the model on the
  board (from its probe), otherwise `f16`; you can always choose a type, and `f16` switches it off. Chosen with
  `llm-cli device settings --kv-cache` or in the Deployment window (a saved choice the window does not show is kept
  unless you choose there); the systemd unit and the start command take it from the board's deploy settings, a
  package made in the Deployment window names it in the start command of its `deploy.sh`, and the question of
  `deploy_device_runtime` names it.
- `2026-10-16 02:12 UTC` · `v3.1.0` **"Tested on board X"** (N3): a passed benchmark on the board (`llm-cli device runtime verify` or `deploy` with
  `--bench-model`, `run_device_benchmark`, and the new "Benchmark on a board" part of the Deployment window) is
  recorded with every build of that model in the output folder, the framework's build folder and the folders builds
  were saved to (`device_tests.json`, found by the model's sha256), with the KV cache the measurement used next to the
  one the board's server is set to. The Deployment window lists such a build as "tested on <board>", and after a
  deploy of a GGUF model it fills in the board and the model for that measurement.
- `2026-10-16 16:20 UTC` · `v3.1.0` **The AI's hands in the window: the GUI tool `gui`, for Ditto and for AI apps alike** (`orchestrator/tools/tools_gui.py`,
  `orchestrator/tools/gui_surface.py`, `orchestrator/tools/gui_bridge.py`, `orchestrator/gui/form_surface.py`): the
  build form, the target module wizard (page by page) and the AI settings dialog register their fields, and an AI reads
  what you entered and fills fields visibly. One tool with an `action` field (`read_form`, `fill_form`,
  `wizard_state`, `wizard_open`, `wizard_fill`, `wizard_next`, `wizard_back`, `wizard_docs`, `show_window`)
  replaces the five GUI tools of the development version, so an MCP client lists exactly 40 tools, the most some
  clients take. Ditto and every MCP client use the same tool and the same code (`GuiCore`, in the GUI process): Ditto
  directly, an MCP client's server over a private bridge to the open window. Only this account reaches the bridge: an
  AF_UNIX socket in the 0700 folder `gui_bridge` of the per-user folder (on Windows a named pipe with a random name), a
  random key in `gui_bridge/bridge.json` (0600) that both sides prove before anything is sent, the peer's account
  checked on Linux, and JSON messages only. The first framework window serves AI apps; another open window takes over
  when it closes. When no framework window is open, `gui` is refused with the new blocker
  `gui_not_open` ("Open the framework window."; delegation rules version 4); it stays listed. Reading actions are
  decided like read tools, the others like a tool that changes something (asked by default); your setting for `gui`
  applies per caller (Ditto, the local stdio clients, each named token), a new token cannot use it, and a question a
  client cannot show becomes a pending approval. Secrets are only "set" or "not set" and never filled; local files reach
  the AI as labels, and no home folder (also not another account's) reaches it by name; a field you are editing or a
  value you chose is never overwritten; a fill that would change your choice through the form's own logic is undone
  completely. Every filled field names who filled it: Ditto in purple, an AI app in another colour with its MCP token's
  name or its own name in quotes as its claim (an app never looks like Ditto); **Undo the AI changes** takes back every
  AI change and is audited with who had filled. Nothing is submitted: Start Build, the wizard's Finish and Save stay
  your clicks, and a module an AI filled is marked AI-generated, so its first build is shown to you once. The AI
  settings never let an AI change the provider, the address, the privacy level or the fallback chain. Every call goes
  through the caller's own tool registry (permissions, limits, audit entry with the caller).
- `2026-10-16 00:55 UTC` · `v3.1.0` **The board recommendation from the hardware probe** (`orchestrator/runtime/board_recommendation.py`): after a probe
  the Builder recommends the matched target's board with its source (the probe's SoC, or the probe's board name in the
  target's list of known boards) and how sure it is. Only an exact match is filled in; otherwise the candidates and
  the reason are shown and you pick; until you pick, **Start Build** asks whether the board in the form is yours. A
  board you chose is never replaced by a later probe or an AI, and a target you chose (also through a board you chose,
  or a recipe's) stays too: the probe's target is then offered with one click. **Ask Ditto for Config** fills the
  build form the same way as Ditto's GUI tools (marked, undoable, your own values stay; the log names each value it
  did not fill and why), and a model or dataset file you picked in the file dialog counts as your choice. The online
  look-up of the board name opens your browser only after you agree. When no target fits, the Builder offers **Create
  a target with the wizard** (starting from that probe) and **Ask Ditto** (a question in the chat that you send; a
  draft you typed there stays).
- `2026-10-16 00:55 UTC` · `v3.1.0` **Documentation links for Deep Ingest** (`orchestrator/Core/doc_sources.py`): the source catalogue's `docs_*` links
  for the probe's vendor and the SDK fill the wizard's Deep Ingest window; you check them and start the crawl. When
  Ditto says that information is missing for a module, the wizard offers Deep Ingest with these links. AI clients read
  them through the read-only resources `lcf://knowledge/doc-sources` and `lcf://knowledge/doc-sources/{probe_id}`; the
  MCP prompt `add_board` points to them when information is missing. The catalogue's header and the documents now say
  that these links are read at run time.
- `2026-10-16 00:55 UTC` · `v3.1.0` **Build progress and the live build log in the Builder** (`orchestrator/gui/builder_parts.py`): a progress bar with
  the step and the percent from the build service (the running build's own step, see Fixed), and the build's log live
  below it (secrets redacted, full paths, plain text, each line once, at most 20,000 lines in view; an AI that reads the
  log gets the folders by label), with a search box and a filter for Info, Warnings or Errors. Lines the service no
  longer returns are noted.
- `2026-10-16 08:38 UTC` · `v3.1.0` **Ditto is marked experimental** (eighth round, Q-2; `orchestrator/utils/ditto_notice.py`): Ditto stays optional.
  The chat panel and the AI settings show an **Experimental** badge, and a notice says once per user, in English or
  German: "Use at your own risk and responsibility. The creator of LLMCF is not liable." It repeats the no-warranty
  terms of `LICENSE.txt` and adds nothing to them. In the GUI it stays at the top of the chat panel until you click
  **Understood** and blocks nothing; a hidden panel shows itself once for it (without the focus), because the Builder
  and the module wizard use Ditto without the panel. `llm-cli ditto` and `llm-cli module generate-ai` print it once
  on stderr at a terminal (without a terminal nothing is printed or stored). README and Features say the same.
- `2026-10-16 09:37 UTC` · `v3.1.0` **Licence and copyright of every crawled page** (eighth round, Q-1 and Q-1'; `orchestrator/rag/licences.py`):
  Deep Ingest records per page, before the footer is dropped, a licence link (`rel="license"`, the HTTP `Link`
  header), licence metadata (`<meta name="license">`, `dc.rights`, `dcterms.license`, schema.org `license`; in a PDF
  its XMP metadata), a Creative Commons link in the footer or in a sentence that licenses the page, and an explicit
  copyright notice; for code from GitHub the repository's licence file when the same crawl read it (otherwise the
  code has no known licence; it never covers issues, pull requests, discussions, the wiki or releases). Only what
  names the page's own licence counts: its address, SPDX id, own title with version or standard grant text, never a
  licence named in passing, an image credit, a link in a PDF's text or another version; a bare link never outweighs
  "All rights reserved". `llm-cli knowledge sources`
  lists every source with its licence, its notice and what a knowledge pack would carry of it and why;
  `list_knowledge_sources` gives AI clients the licence id, its state and the share in fixed words only (the notice is
  site text and never reaches an AI).

### Changed
- `2026-10-29 21:26 UTC` · `v3.1.0` **The blueprint is three files: the design, the roadmap and the changelog, and every decision is in the design**: `docs/BLUEPRINT.md` held the design and the roadmap in one document; it is split word
  for word into `docs/DESIGN.md` (what the framework is, every component, and every decision with what it says, how the
  code does it and why) and `docs/ROADMAP.md` (what comes, only "in progress" and "planned"), each with its German twin,
  and `docs/BLUEPRINT.md` stays as a short index whose table sends every old anchor to its new place. The changelog has
  no `[Unreleased]` section any more: each of its entries was checked against the code and is part of this version 3.1.0
  (`pyproject.toml` and `orchestrator.__version__` say 3.1.0), planned parts moved to the roadmap, and every entry of
  every version starts with the time stamp and version of the commit that first wrote it (`` `YYYY-MM-DD HH:MM UTC` ·
  `vX.Y.Z` ``, the German entry with the stamp of its English twin); every version has its link. The design carries
  every decision of the maintainer at the component it concerns (what, how, why; a replaced decision as one history
  line) and says that the decisions log lives outside the repository. The "(unreleased)" marks are gone from every
  document, and the version lines say 3.1.0. The MCP resources `lcf://docs/DESIGN` and `lcf://docs/ROADMAP` (and `_DE`)
  sit beside `lcf://docs/BLUEPRINT`, which returns the index. `tests/test_docs.py` checks the three files and the index,
  that no section is undated, the stamp of every entry (its version is its section's, its date not after the section's),
  the same sections, types, counts and stamps in English and German, only the six types with the newest version first
  and a link per version, no "done" row in the roadmap and no roadmap row that is also a changelog entry, every relative
  link and anchor, a scrub of the three files (no address outside the documentation ranges, no e-mail address, no home
  folder, no token-like string) and a "Decisions" block in every component of the design.
- `2026-10-23 22:37 UTC` · `v3.1.0` **Offline mode: your opt-outs count only for what it may reach, a name with local and public addresses counts by
  its local ones, and your own crawl reads your own network**: the locality rule now
  answers two questions with one API, `check_reach` (may offline mode reach this: your opt-outs count) and
  `check_location` (where does this server stand: they never count). The privacy filter and a provider's local/cloud
  label ask the second, so a public host you count as local keeps the privacy filter on, online and offline, and
  keeps its label (`ProviderPreset.is_local` and `is_local_url` no longer take the settings); the explanations of
  **File > Settings... > Local network** and `llm-cli config local-network` say so. A name that resolves to
  addresses in your network and on the internet (a home router that also registers a global IPv6 address) now
  counts as local, and every connection goes only to its checked local addresses (the provider client, the
  local-only download adapter, git's `http.curloptResolve` pin, the crawler); it was refused before. A Deep Ingest
  you start in offline mode reads sites on this computer and in your own network (it refused before); an AI's
  `crawl_docs_site` stays refused in offline mode. With your own Headscale, an address of the VPN counts as local only
  for this computer or a device of the tailnet (`tailscale status --json`), and a private address behind a device's
  subnet route counts like a VPN address. A lookup and the VPN check are kept 5 minutes and dropped after a failed
  connection, instead of for the whole run.
- `2026-10-23 23:28 UTC` · `v3.1.0` **Offline mode: a build uses a model already on this computer, and Docker images come only from this computer or
  your own network** (consolidation chain hf-local). A build you start in
  offline mode no longer downloads its model from Hugging Face (`BuildEngine._stage_model` did not read offline mode;
  only AI builds and the GUI's commit check refused): a model named by its Hugging Face id is used from its complete
  copy on this computer without any connection (`orchestrator/Core/local_models.py` `local_copy`: the Builder's own
  copy, which its staging now records as complete; a model folder the Hugging Face browser downloaded; the old
  huggingface_hub cache). Without one nothing starts and the models already here are listed with their labels (the
  models folder and the folders shared with the AI by their local-file references, the Builder's copies by their
  repository id, the inputs of earlier builds by their path): `llm-cli build start` prints them and takes a listed label
  or a local path with `--model` (asked at a terminal, exit code 2 without one), the Builder tab opens a choice with an
  open dialog for a model file or folder of your own, and an AI's build plan names the labels only (no host path; a
  file pick is yours only). `llm-cli ditto models download` (and Ditto > Local Models...) in offline mode refuses in
  plain words and names the Ditto models already here; a local model mirror still serves it. A package with Docker
  images (`deploy package --docker`, the Deployment tab, the AI's `create_deploy_package` with
  `include_docker_images`) no longer pulls a digest-pinned image from outside your own network in offline mode: it
  uses images already here or a registry the one locality rule counts as local, and otherwise stops naming the image
  (`utils/image_ref.offline_pull_refusal`). The target image is neither pulled nor built in offline mode: the image of
  the target built earlier from the same settings is used (new label `org.llm-framework.inputs`), and without one the
  build stops naming the base images and the step to take while online. The build's security scan in offline mode
  runs Trivy without any network and with the vulnerability database it already has (`--skip-db-update`,
  `--offline-scan`); its image is pulled only from a registry in your own network, otherwise the scan is skipped
  with a warning (before, the scan pulled `aquasec/trivy` from Docker Hub and Trivy downloaded its database).
  Tests: `tests/test_offline_models.py`, `tests/test_offline_images.py`, `tests/test_review_build_engine.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **The framework's own OpenSSH settings file; OpenSSH reads neither `~/.ssh/config` nor `/etc/ssh/ssh_config`**: every call of this computer's OpenSSH client (the fallback without paramiko) gets
  `-F` with `ssh_config` in the framework's state folder from the one command-line builder
  (`orchestrator/remote/transport.py` `openssh_options`), created owner-only on first use and holding only what you
  add: `llm-cli deploy ssh-config show|edit HOST --line ...|import HOST` and **Boards > Boards and Devices... > SSH
  settings...** show it, set a board's `Host` block, or copy one block from your own `~/.ssh/config` after showing it
  (that file is only read). The trust options stay first on the command line, where the first value wins, and lines
  that would change them, run a command, include a file or share connections are refused with the reason
  (`StrictHostKeyChecking`, `UserKnownHostsFile`, `GlobalKnownHostsFile`, `KnownHostsCommand`, `HostKeyAlias`,
  `HostName`, `LocalCommand`, `RemoteCommand`, `Include`, `Match`, `ControlMaster`, forwardings, ...); a `ProxyJump` or
  `ProxyCommand` is added only after you read what it does and say yes ("No" is the default), audited. A hand-edited
  file with a refused line stops every OpenSSH call with the reason (`local_problem`). No AI tool writes the file
  (`orchestrator/remote/ssh_config.py`; written only by `person_steps.save_ssh_block` for the CLI and the GUI);
  paramiko reads no settings file. A `%` in the framework's own key and `known_hosts` paths is written `%%` where
  OpenSSH expands tokens, so a state folder with `%` in its name works (a real `sshd` test); on Windows the `-F` path
  is given with forward slashes. Connection sharing (`ControlMaster`) stays off; it is on the roadmap as an option.
  Tests: `tests/test_ssh_config.py`, `tests/test_remote_system_ssh.py` (the pinned command lines now start with `-F`).
- `2026-10-23 23:48 UTC` · `v3.1.0` **The board's temperature during the checks on it, with a warning when it is hot**: a
  runtime deploy's checks, `llm-cli device runtime verify` and the benchmark (CLI, Boards window, Deployment tab, the
  AI's tools) read the board's thermal zones (temperature, type, trip points) and, on a Raspberry Pi, `vcgencmd` with
  one read-only command over the session they already have, before the short `llama-bench` run and after it; nothing
  is installed. The limit is the zone's own passive (else hot) trip point, else a careful default per SoC family (80 °C
  for a Raspberry Pi and other boards, 85 °C for Rockchip), never above the critical trip point less 10 °C; the
  firmware's soft temperature limit counts as hot. The check lines name the temperature; a hot board gets a warning in
  your language with what helps (a heatsink or a fan, fewer threads, a smaller quantization, a pause between runs) and
  a Mojo line: Mojo Oracle warns about a board that was hot at its last checks (recorded with the board's facts in
  `device_deploys.json`) until a cooler reading replaces it. A hot board fails no check. An AI gets the same facts in
  English (`temperature`, `temperature_note`) without a path or an account. No key of the hardware probe
  (`orchestrator/runtime/device/thermal.py`; `VerifyReport.heat`). Tests: `tests/test_board_heat.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **A cancelled benchmark stops on the board too** (the wave-3 trust-followups open item): `llama-bench` runs on the
  board on its own; a Cancel in the Boards window or of an AI's job, Ctrl+C at a terminal and the
  follower's own time limit now stop exactly the process (its process group where the board has `setsid`) the
  framework started there, by the PID it recorded in the run's folder, never a program found by its name; when the
  Cancel closed the connection, one new login with the same host-key check stops it (`RemoteSession.for_cleanup`).
  Where the board has a working `timeout`, the board's own limit (900 s) wraps the run too, and the check names it
  when it ended the run. The clean-up of the run's folder stays as before. Tests: `tests/test_bench_stop.py`.
- `2026-10-23 23:48 UTC` · `v3.1.0` **One audit sink for the person's board rows**: the CLI, the GUI (the Deployment tab, its
  hardware scan, the Boards window) and the person's consents behind the service's steps write their device, trust
  and consent rows through `person_steps.device_audit` (the tool registry's log, else the per-user `audit.db`); the
  Boards window's `audit` and the CLI's consent row no longer open their own. A test pins that each surface writes
  each row exactly once (`tests/test_audit_sink.py`).
- `2026-10-23 23:48 UTC` · `v3.1.0` **A busy `deploy devices edit` in the Boards window says why, as the CLI does**: a change of a board's address or
  host key that another part of the framework holds (`LockTimeout`), or that a file on this computer stops, used to
  show "The step failed: <message>"; it now shows the CLI's plain reason (`local_problem`, "something on this
  computer") through the shared step error text, with nothing changed. The texts of the other steps stay as they were
  (pinned).
- `2026-10-23 23:48 UTC` · `v3.1.0` **The Docker branch of a package's `deploy.sh` hands the model to the inference container**: it installs the model
  as the native branch does (into `$MODEL_DIR`, by default `~/models`) and starts the container with that folder
  mounted read-only at `/models` and `MODEL_FILE` naming the model there; before, the container started without the
  model. The generated script is run in a test with a stand-in `docker` (`tests/test_deploy_docker_model.py`).
- `2026-10-29 15:08 UTC` · `v3.1.0` **The board's hardware probe drives every build; NPU formats only with its NPU**: a build request names the board's probe by its id (`llm-cli build start --probe ID`, `BuildRequestIn.probe`;
  the Builder tab the probe it imported or scanned last, also for a recipe it builds as pinned,
  `BuildService.start_recipe(probe=...)`); without one the newest stored probe of a board of the
  request's SoC is used, and a probe of another board is refused: another board of the target, a board of another
  SoC (an RK3588S counts as an RK3588) or a system of another architecture than the target's (this PC's probe for a
  Rockchip board); the Builder tab uses its probe only for the target the probe matched. The build engine writes it into the build's folder
  and mounts it read-only into every build container, the importance-matrix job too, as `HARDWARE_CONFIG_FILE`: the
  config stage plans the build for that board, and the probe's sha256 is part of an identical build. Formats follow
  the probe through one verdict (`build_formats.format_refusal`): RKLLM and RKNN only when the probe shows the
  Rockchip NPU, else GGUF; RKLLM only for the RK3588, RK3576, RK3562 and RV1126B (not the RK3566 or RK3568) and only
  on an x86_64 build computer (RKLLM-Toolkit 1.3.1 ships Linux x86_64 wheels only); GGUF and RKNN (rknn-toolkit2
  2.3.2 has aarch64 wheels) also natively on an ARM build computer. The build service refuses with the reason after
  the target's own refusal; the Builder tab offers only the formats left.
- `2026-10-29 15:08 UTC` · `v3.1.0` **`GGML_AVX512` only with the whole AVX-512 set; the template plans x86 like the build recipe**:
  `GGML_AVX512` compiles for AVX-512 F, CD, VL, DQ and BW, but the probe's `SUPPORTS_AVX512` is AVX-512 F alone, so a
  Xeon Phi (Knights Landing) got `-mavx512bw` and illegal instructions. The build recipe and both config stages now
  use it only when the probe's CPU flags name every part, else the AVX2 plan (`recipe.AVX512_SET`,
  `avx512_missing`; recipe version 4). The template's config stage has Rockchip's x86 block byte for byte: explicit
  features for another PC, `-march=native` only for this build machine.
- `2026-10-29 15:08 UTC` · `v3.1.0` **Every `cmake` call of a module is checked, and a target's Dockerfile too**: `build.sh` checks the words of each
  `cmake` call of the modules (also in their setup, conversion and packaging commands) as the shell expanded them
  with `module_flag_problem --alone` of `target_module.sh` before cmake runs, and a refused call does not start
  cmake; before, only the module's `CMAKE_FLAGS` of the package's cross build were checked. `validate_target_folder`
  also reads a target's Dockerfile lines that the template's Dockerfiles do not have for a llama.cpp option that
  downloads. The verdicts stay in that one function. A project include (`CMAKE_PROJECT_INCLUDE`,
  `CMAKE_PROJECT_INCLUDE_BEFORE`, `CMAKE_PROJECT_<name>_INCLUDE`, `CMAKE_PROJECT_TOP_LEVEL_INCLUDES`) runs a script
  that can switch any option back on, so it is refused like `-C` and `-P` (`recipe.refused_option`, both verdicts).
- `2026-10-29 15:08 UTC` · `v3.1.0` **Rockchip image in two stages; the template's format helpers are real**: the `builder` stage
  builds llama.cpp's tools and the three venvs with every pin; the image gets the venvs and the source tree with its
  tools at the same paths and only what the build stages run (no `build-essential`, `python3-dev`, `python3-venv` or
  `curl`), keeping the `llmbuilder` user and the entrypoint; hadolint has one warning fewer. On an arm64 build computer
  the RKLLM venv is left out with the reason in `/opt/venv-rkllm/NOT_INSTALLED`, which `rkllm_module.sh` and the
  entrypoint's test report. The template's `rknn_module.sh` and `rkllm_module.sh` cloned toolkits at their newest
  commit and installed wheels during the build (which has no network) and converted nothing: they are now Rockchip's
  helpers, using the image's venv and refusing plainly without it.
- `2026-10-23 17:16 UTC` · `v3.1.0` **`install.sh` on every Linux family, through the family's own package manager** (decision PKG): the
  installer finds the family from `ID` and `ID_LIKE` in `/etc/os-release` with the hardware probe's table and installs
  what it needs (Python 3.11 to 3.14, `rsync`, Docker) with `apt`, `dnf`, `zypper`, `pacman` or `apk`, under the
  distribution's real package names; before, it knew only `apt` (Python and `rsync` too: `rsync` was installed with
  `apt-get` and a failure went unnoticed). Python: the distribution's `python3`, and where that is older than 3.11 (RHEL
  8/9 and their rebuilds, openSUSE Leap 15) a numbered one (`python3.13`, `python3.12`, ...; `python313`, `python312`,
  ...), with which the virtual environment is then made. Docker: Docker's apt repository as before; on Fedora, RHEL and
  CentOS Stream Docker's rpm repository, its key trusted only with the fingerprint Docker's install guide publishes
  (`060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`, pinned in the script with its source, checked like the apt key),
  the repository file naming only that checked key and dnf checking every package; where Docker publishes no repository,
  the distribution's own package (`moby-engine` on other Fedora-based systems, `docker` on Amazon Linux, openSUSE and
  SLES, where the Containers Module is switched on with `SUSEConnect`, and on Arch, Manjaro and EndeavourOS with
  `docker-buildx`; `docker` from Alpine's community repository). Rocky Linux, AlmaLinux, Oracle Linux and the other
  RHEL rebuilds get Docker CE from Docker's RHEL repository (decision: the framework needs BuildKit, for
  example for Hailo), with the same key check and the RHEL version from `PLATFORM_ID` or `VERSION_ID`; Podman
  (`podman-docker` from the distribution, the person's `podman.socket` switched on) is only the fallback, when Docker
  publishes nothing for the architecture, the repository cannot be reached, the key does not match, dnf finds no
  package or the install fails. Before the key is trusted, `dnf install --assumeno --allowerasing` works out what dnf
  would remove or replace for Docker CE (`podman-docker`; on RHEL 8 rebuilds also `runc`, `podman`, `buildah`, ...),
  without changing anything: the installer names exactly these packages and asks the person on the terminal, and
  only a yes uses `--allowerasing`; a no (or no terminal) removes nothing, takes back the repository file and key it
  wrote, and gives the Podman fallback. Fedora, RHEL and CentOS Stream keep their way exactly (no trial run, no
  question, `dnf install -y` without `--allowerasing`; a conflict stops with the reason): the question and the fallback
  were decided for the rebuilds only (consolidation review install-followups-v). The
  dry run names both ways and why; a second run where `docker` is Podman says how to switch. Checked for real in
  Rocky Linux 9.8 containers (Docker CE fresh; with `podman-docker` and a no; with `podman-docker` and a yes). SLES:
  when no Python 3.11 to 3.14 is there, the installer offers to switch on SUSE's Python 3 Module
  (`SUSEConnect -p sle-module-python3/<version>/<arch>`, the identifier checked in SUSE Customer Center's package
  search) and asks first; an unregistered system stops naming the registration step, and the Python hint names the
  module (dry-run line too). No package
  manager is told to skip a signature or to take a key on its own, and `pacman -Sy` (a partial upgrade) never runs. On
  Alpine the framework itself cannot run (onnxruntime, part of its pinned packages, has no musl build): the installer
  stops after Docker and points to the framework image, whose build script also needs `git` and GNU `tar` there
  (busybox's `tar` has no `--null`): the installer adds them with `apk add git tar` (only what is missing; the dry run
  names it). Any other family (Gentoo, Void, NixOS, ...) stops naming the
  family and the manual pages when something must be installed. A `docker-ce.repo` of the person's own in which
  Docker's repository is switched off is never replaced or removed (the installer stops before it changes anything and
  says how to switch it on), and where the `docker` command is Podman (a second run, or `podman-docker` installed
  earlier) the installer takes Podman's way instead of the `docker` group. New: `./install.sh --dry-run` shows the plan
  (family, package manager, packages, repositories, key fingerprints) without changing, downloading or calling
  anything and without root, exit code 0 or 1 as the installation would end. Tests run the installer against the
  `/etc/os-release` files of real distributions with fake package managers (`tests/test_install_distros.py`).
- `2026-10-23 22:32 UTC` · `v3.1.0` **Podman instead of Docker: the framework finds it and refuses what it cannot do**: when
  `DOCKER_HOST` is not set and no Docker daemon answers, the framework sets `DOCKER_HOST` to the person's Podman socket
  for itself and the programs it starts (`orchestrator/utils/docker_engine.py`, one helper for the build engine, the
  builder image, Ditto's container, the one Docker check and `scripts/build_container_image.sh`; a `DOCKER_HOST` the
  person set always wins). Under Podman (checked with Podman 5.8.2 and buildah 1.43.1): images are built through
  Podman's API rather than `docker buildx`; a GPU build with an NVIDIA GPU is refused before it is queued, because
  Podman's Docker-compatible interface drops Docker's GPU request without a word, and Ditto's container then says why
  it runs on the CPU; features that need BuildKit are refused with the reason and the way to Docker CE;
  `scripts/build_container_image.sh` builds with `DOCKER_BUILDKIT=0`. `llm-cli mojo` names the engine
  (`docker.daemon`) and lists Podman's limits (`docker.engine`). Every container of the framework is created through
  `create_container` (the build stages, the llama.cpp builder, Ditto's containers): under rootless Podman, which the
  fallback always is, one that runs as the person gets Podman's `keep-id`; without it such a container sees the
  person's folders as root's and every build stopped with "Permission denied" (found and checked against Podman
  5.8.9 rootless in the consolidation review install-followups-v).
- `2026-10-23 17:39 UTC` · `v3.1.0` **Hardware probe: version 3.1.0, wider Hailo detection** (consolidation chain probe-keys): `PROBE_TOOL_VERSION` is
  3.1.0 in all three probes (new keys are a schema change; the Hailo plan's default). The
  new keys are never required or `ON`/`OFF` keys, so a profile of probe 3.0.0 is read and stored as before (tested on
  every schema 2 fixture). `NPU_DEVICE` also accepts the Hailo master driver's nodes `/dev/h1x-<N>` and `/dev/h1x`,
  `NPU_MODEL` is filled for a Hailo (`hailo-8l`, `hailo-10h`), and `SUPPORTS_HAILO` is also `ON` for the USB
  Hailo-10H, an entry of a Hailo sysfs class and a device `hailortcli scan` lists; `HAILO_FAMILY` and `HAILO_ARCH`
  enter the performance key. A board whose probe sees a Hailo without `hailortcli` now gets `HAILO_FAMILY`,
  `HAILO_INTERFACE`, `HAILO_DEVICES` and the warning `not_determined:HAILO_ARCH`. The 60-second cap of the Hailo part
  in `hardware_probe.sh` no longer depends on `date +%s` (not POSIX; some busybox builds lack it): without it the
  whole seconds since boot from `/proc/uptime` are the clock. `hardware_probe.ps1` no longer names its Hailo loop
  variable `$arch`: PowerShell names ignore case, so it overwrote the script's `ARCH` value. `hardware_probe.sh` no longer uses
  `ls | grep` for the DRM nodes (ShellCheck clean at warning level).
- `2026-10-23 17:59 UTC` · `v3.1.0` **Offline mode reaches only this computer and your own network, and you decide what that includes**: one network-locality rule (`orchestrator/utils/locality.py`) decides every
  reach-out of offline mode. A server name counts by every address it resolves to: loopback, private (RFC 1918,
  `fc00::/7`) and link-local addresses are local, a `.local`, `.lan`, `.fritz.box` or single-label name only when it
  resolves to such an address (it counted by its ending before, also with a public address; the privacy filter's
  local label follows the same rule), and a name with local and public addresses counts by its local ones (entry
  below). A Tailscale address
  (`100.64.0.0/10`, `fd7a:115c:a1e0::/48`) counts as local only when the VPN is Headscale in your own network with
  only own DERP relays, read with the `tailscale` command (`debug prefs`, `debug derp-map`); a public name such as a
  reverse proxy's is not local. You can count a VPN, a host or an address range as local in **File > Settings... >
  Local network** or with `llm-cli config local-network` (new), each with a plain explanation of what can then leave
  your network (settings `offline_local_vpns`, `offline_local_hosts`, `offline_local_ranges`); only you can: the AI
  settings change and MCP `update_settings` refuse them, and an AI can neither read nor set them. The lookup uses
  the system resolver only, with a 2 s timeout, once per run and never on the GUI thread (the AI settings dialog
  checks a server name or a Tailscale address in a worker before it saves, and a dialog closed meanwhile saves
  nothing), and the connection that follows goes only to the checked addresses, tried in turn as the system's own
  connection would (a link-local one with its zone; a `localhost` name to the loopback addresses, never where a DNS
  server points it), and through no proxy (the provider client of offline mode uses none from the environment;
  runtime downloads through a local-only adapter; git with `http.curloptResolve`, an empty `http.proxy` and no
  redirects). Ollama at an address outside your
  network is now refused in offline mode (its preset counted as local whatever its address), and the runtime's
  downloads and the pinned source come in offline mode only from your own network (a local mirror): `device runtime
  build`, `ditto runtime install` and `export-source`, the Boards window and Ditto > Local Runtime fetched from
  GitHub or Hugging Face before. The person's Deep Ingest reads only the own network in offline mode (entry
  below), and an AI's crawl reads nothing then.
  `build_local_runtime`, `deploy_device_runtime` and `add_pack_from_index` look at offline mode again after the
  person's answer, as `download_hf_file` does. Refusals name the host, why it is not local and the opt-out. The
  local/cloud labels of the bundled providers do not change. Every reader of the setting now asks the one offline
  check, `locality.offline_mode` (`hf_hub.offline` and the other getters delegate; behaviour and texts unchanged).
- `2026-10-23 17:18 UTC` · `v3.1.0` **`llm-cli build start --format` offers what the installed targets build**: instead of
  every format of the engine (`tensorrt`, `coreml`, ... that no target builds), `--format` takes a format the target
  builds, as its `target.yml` capabilities declare it, the list the Builder tab's format box offers
  (`build_formats.offered_formats`, one list for both; a target without capabilities takes every format but `hf`,
  unchecked, as before). `--help` and the shell completion list what each installed target builds, read from the
  targets when they are shown; a format the target does not build stops with exit code 2 in plain words naming what
  each installed target builds (`build_formats.format_problem`). The format is no longer case-sensitive, and the
  start panel names it as the target spells it, the format the build runs with (`-f RKLLM` shows `rkllm`), never
  read as markup.
- `2026-10-23 17:18 UTC` · `v3.1.0` **"Use the existing build" copies it into the chosen folder, and `llm-cli build start` asks too**: `build start` checks for a finished build with 100 % the same options before anything runs, as the
  Builder tab does (`BuildService.earlier_builds`, the commit looked up once when it could be identical), and asks the
  same question at a terminal (use it, build it again, cancel; without a terminal it builds as given). "Use" now copies
  the earlier build with its golden ZIP into the folder the build would have gone to (`--output`, the prompt's answer
  or the output folder; in the GUI the folder dialog that opens at the output folder), where it was only named before:
  `artifact_output.plan_copy` and `copy_artifact`, the one disk rule before the copy, every copy checked by sha256,
  the earlier build left where it is. The identical build there already (the same manifest, and each of its model
  files there with its size) is not copied again; anything else under that name, also a folder whose model file was
  deleted or changed, is replaced only after you accepted the full list of what is replaced ("No" is the default; to
  the trash or for good; written to the audit log first) and only by a complete copy (one that left a link out keeps
  a name of its own).
- `2026-10-23 17:05 UTC` · `v3.1.0` **The Deployment tab's Docker table decides what the package carries**: the table in
  **Use Docker Containerization?** no longer shows mock-up choices that did nothing (Llama.cpp (CPU), RKLLM (NPU),
  TensorRT (GPU)); it lists the containers a package with Docker images carries for the chosen profile, from the one
  list `llm-cli deploy package --docker` packs (`deployment_manager.package_containers`): the inference engine with its
  image (setting `image_inference_runtime`) and the hardware access the profile's target gives it on the board. Every
  container is ticked, which packs exactly what `--docker` packs; an unticked container stays out of the package
  (`package_docker_config(docker, containers)`, through `make_package` and the one deploy step
  `person_steps.deploy_build`), and with none ticked **Deploy to Target** and **Create package only...** say why and
  do nothing. An empty `hardware:` block in a `target.yml` (or an empty `npu:` or `gpu:` block, e.g. with its lines
  commented out) gives no device access, as no block does, instead of keeping the tab from opening; the Builder tab's
  probe import reads such a block (and an empty `cpu:` block) the same way when it suggests a target, instead of
  stopping there.
- `2026-10-23 09:33 UTC` · `v3.1.0` **Knowledge always belongs to a topic or a target**: an installed knowledge pack
  lives in `community/knowledge/<topic or target>/<pack>/` (packs installed earlier stay where they are), and every
  excerpt it brings carries its topic or target. A knowledge pack names its topic or target in its manifest:
  `llm-cli zoo export knowledge` needs `--topic` or `--target` (a target of this computer), as do the export window
  (**Belongs to:**) and the tool `export_pack`; a pack made before that still verifies and installs, with its id as its
  topic, which the summary says and only your confirmation accepts (no standing approval covers it).
  `search_knowledge` and `list_knowledge_sources` take `topic`, `llm-cli knowledge sources --topic` and the new field
  and column **Topic or target** in **Tools > Knowledge Sources...** narrow the list. A loose knowledge file is listed
  (`llm-cli knowledge loose`, Mojo, **Sort loose knowledge...** in the Community Hub) and sorted into a topic or
  target folder (`llm-cli knowledge sort NAME --topic|--target`) through the checks of an installed pack, then
  imported. The knowledge snapshot of a target pack (`knowledge/initial_knowledge.json`) is checked like a knowledge
  pack and imported into the recipient's knowledge base under that target, with a snapshot first; the README the
  module wizard writes next to it says so. The module wizard's temporary knowledge export goes to a private scratch
  folder instead of `community/knowledge/`.
- `2026-10-23 08:53 UTC` · `v3.1.0` **One deploy step for a build and one flow for a board's runtime, for the CLI, the GUI and the AI** (consolidation
  chain c3-deploy-flow). `llmcf deploy run` and the Deployment tab's Deploy and Deploy existing package... now go
  through one core step, `person_steps.deploy_build`: the package, the deploy, then the board's trusted record. The
  tab now makes its package the way `llmcf deploy package` and Create package only... do (`make_package`): a Docker
  package carries the inference image's name, and Cancel also stops the packaging between its steps (no package
  stays). The reason a package cannot be made comes back with the result instead of the shared
  `DeploymentManager.last_package_error`, which no framework code reads any more (`create_deployment_package` keeps
  it for older callers). The tab's trusted record is audited as the CLI audits it: without the registry's audit log
  it now writes its row to the per-user audit log, where it wrote none before. The GUI's question about a new host
  key (before the tab's deploy and in the Hardware scan) writes the trust's row the same way, as `llmcf deploy run` and
  `llmcf scan --device` do. `llmcf device runtime deploy`, the
  Boards window's Deploy runtime... and the AI's `deploy_device_runtime` run one flow, `steps.deploy_runtime_flow`.
  It logs in, writes the board's trusted record (person only), reads the board and refuses root before any question,
  asks about the benchmark model with its consent (person only), installs, closes the session and records "tested
  on". Each caller hands over its login and its words as hooks. The AI's hooks hold no trusted record, no question
  and no early root refusal, so its results are unchanged; a test checks this. What the CLI prints and the windows
  show is otherwise unchanged.
- `2026-10-23 00:01 UTC` · `v3.1.0` **The GUI's Hugging Face browser downloads into the models folder's `hf/` folder, checked, like an AI's download**
  (maintainer decision A6; consolidation chain hf). New location: `<models folder>/hf/<owner>--<name>/<first 12
  characters of the commit>/<file>`, the same folder as an AI's `download_hf_file` (the Builder keeps staging whole
  models in `cache/models/hf/`); before,
  the browser saved through huggingface_hub into that library's cache (`<models folder>/models--<owner>--<name>/`,
  links to blobs named by their checksum). One code path: `ModelManager.download_file` now calls
  `orchestrator/Core/hf_hub.py` `download_for_person`, which looks up the commit first, fetches exactly that commit's
  file with the framework's fetcher (`HubFetcher`: resumable `.part` file, the Hub's size and sha256 checked before the
  file gets its name, the token only to huggingface.co, never an implicit `HF_TOKEN`) and applies the one disk rule
  first (`Core/disk_plan` reserve plus what running builds and downloads reserved; a refusal in the person's language)
  and holds its own reservation in the per-user ledger while it runs, so a build started meanwhile counts its space.
  The token the person types in the browser is used, else the one stored in the framework (`hf_token`), else none.
  The window shows the progress and has a Stop button (the part downloaded so far is kept; downloading again resumes
  it). Models in the old cache stay listed for AI callers and usable for builds. The new button **Take over old
  downloads...** (`orchestrator/Core/hf_takeover.py`, optional and one-time) copies them into the new folder, each
  file checked against the checksum it was downloaded with (the blob's name: the LFS sha256 or the git blob id; for
  a cache without links what the Hub lists for that commit), under the disk rule with its own reservation; a file
  that does not match, or another file of the same name in the new folder, stays where it is with its reason. Then it
  offers to remove the old copies only in the deletion dialog with the exact list (each model's cache folder whose
  every file was taken over, and the files of the cache's shared store only they use, with full path and size; a
  folder that holds a file the Take over cannot list is never offered; trash or for good; "No" is the default),
  audited first; nothing is deleted without that yes. Every step runs in a worker thread. The texts are in
  `orchestrator/utils/l10n_hf.py` (English and German). In offline mode the browser refuses before any request
  (see Fixed).
- `2026-10-22 16:50 UTC` · `v3.1.0` **A build is the four stage modules again, and `build.sh` only runs them** (maintainer decision U9; consolidation
  chain build4). `targets/Rockchip/modules/build.sh` is a stage runner over `source_module.sh` (the toolchain
  sources the image was built from), `config_module.sh` (normalizes the request, refuses what the target cannot
  build and writes the build plan), `convert_module.sh` (the model in full precision, the importance matrix, RKLLM
  and RKNN through their format helpers `rkllm_module.sh` and `rknn_module.sh`) and `target_module.sh`
  (quantization, `build_info.json`); the dispatcher's work moved into the stage it belongs to, and a GGUF, RKLLM or
  RKNN build produces the same files with the same names as before (`tests/test_build_stages.py` pins commands,
  outputs, `SHA256SUMS`, the environment variables read and the exit codes, before and after). New: after every
  stage that really finished, a resume marker in the build's work folder (`stages/<job>/`) with a digest of the
  stage's inputs (request, model revision and files, quantization, target, format, calibration data, the image's
  llama.cpp pin and the SHA-256 of every module and script) and the files it wrote; run again on the same work
  folder with the same inputs, finished stages are skipped, and a changed input or a missing file runs that stage
  and every later one again (`build.sh --fresh` ignores the markers, `--to STAGE` stops after a stage). Each stage
  prints a progress line (`=== Stage 3/4: convert ===`, `... done in 41 s`, `... resumed`, `... failed (exit 1)`),
  and the build status, the Builder and `llm-cli build status` show the stage ("Running modules: convert (3/4)")
  with its share of the progress bar. The engine passes the Hugging Face commit of the model as `MODEL_REVISION`.
  An optional `modules/rotate_module.sh` runs between convert and target, the slot for a rotation such as
  SpinQuant (no algorithm is shipped). Benchmarks stay on the board: no stage runs `benchmark_module.sh`, which
  says so in its header and points to `llm-cli device runtime verify --bench-model`. The 1.x functions of the
  modules are reachable again (tested with stub toolchains): a board's hardware profile (`build.sh --hardware-config FILE`) gives the
  CMake toolchain and the board package with cross-compiled `llama-cli` and `llama-server`, and
  `source_module.sh --clone-llama-cpp` (also the entrypoint mode `source --clone-llama-cpp`), started by hand,
  clones llama.cpp at a given commit; four latent faults of
  those 1.x paths were fixed on the way (an undefined cross-compile function, CMake flags passed as one quoted
  word, a profile check that ended the script under `set -e`, writes into the read-only cache folder). What they
  did and that a build no longer needs (building llama.cpp tools inside the build: the image has them; the old
  `convert.py` fallback: the pinned llama.cpp has no such file) is not run again. Each module also runs on its own
  with its 1.x options, as in the maintainer's design: `convert_module.sh --input DIR --output FILE --model-name NAME`
  writes the F16 GGUF to FILE, `target_module.sh --input FILE.gguf --quantization TYPE --model-name NAME` quantizes
  that GGUF without converting it again and keeps it (1.x defaults Q4_K_M and the file's name), and
  `config_module.sh --hardware-config FILE` writes the toolchain and the plan without a model; a path given as an
  option is made absolute. The config stage reads the file the hardware probe writes on the board (its `ARCH` and
  `CPU_MODEL`; the 1.x names `ARCHITECTURE_FULL` and `CPU_MODEL_NAME` still come first): a real probe file got the
  generic ARMv8-A flags and an x86_64 one the aarch64 cross compilers, because the stage read only the 1.x names.
  Now a Cortex-A55, A72 (RK3576) or A76 gets its CPU flags, an x86_64 profile its AVX2 and AVX512 GGML flags, and a
  system the image has no compiler for (a 32-bit OS on a board writes `ARCH=armv7`) is refused before anything is
  planned, instead of getting programs that cannot run there. The resume digest also covers the output folder and
  the hardware profile that the config stage reads when none is named, and a late stage line of a finished container no longer takes back the
  build's next step.
- `2026-10-23 00:37 UTC` · `v3.1.0` **The convert stage detects, checks, counts and tests what it converts, and leaves nothing half-written**
  (the maintainer's design of the 1.x convert module, decision U9 addendum; consolidation chain how2-convert).
  `scripts/model_check.py` (the Rockchip target and the template ship the same file; it needs only the image's
  Python and its standard library) detects the input: a Hugging Face folder with SafeTensors or PyTorch weights, a
  GGUF file (nothing is converted, the target stage quantizes it), an ONNX model, a single weights file or a folder
  of GGUF files. What the build's format cannot use is refused with the reason before anything slow runs: an ONNX
  model for GGUF ("llama.cpp has no converter from ONNX to GGUF") or RKLLM names the format rknn for the NPU (on the
  RK3566 the NPU runs voice and vision models, the LLM runs on the CPU as a GGUF), and a single weights file asks
  for the model's folder. Before, such an input reached the converter and failed there with a traceback. The input's
  integrity is checked (its JSON files, every SafeTensors header against the file size as the safetensors library
  checks it, the shards an index lists, PyTorch archives, a GGUF header; only the weights the converter reads, so
  a staged repository's leftover `pytorch_model.bin.index.json` beside its SafeTensors is no reason to refuse it),
  and so is every GGUF the converter wrote
  (every tensor's data inside the file, as llama.cpp's loader checks it); the 1.x warnings about a missing config,
  tokenizer or weights stay. A short functional test runs the written GGUF with `llama-completion`, the one-shot
  generator that was `llama-cli` in 1.x (`llama-cli` itself when an image has only that): 8 tokens, at most 120 s,
  offline. A run that ends with an error or crashes (llama.cpp aborts on a tensor it cannot use) fails the stage
  with the tool's last lines; a timeout or a run stopped from outside (the out-of-memory killer) is a note; it is
  skipped with a note when the image has neither tool, for an embedding model, for the NPU formats and
  in the `imatrix` job. The statistics (input and output size, ratio, duration of the conversion, the test's result;
  the input counts the weights the converter reads, not a second copy such as Mistral's `consolidated.safetensors`)
  go into the log and into `build_info.json` as `conversion` (numbers and words, no paths), which the build engine
  keeps when it completes the manifest. A file a converter replaces (the `--output` file of 1.x, an earlier result)
  is kept as `FILE.convert-backup` until the new one passed its checks; a failed or stopped stage removes what it
  wrote and puts the backups back, and after a killed run the next start of the stage does (an earlier file the
  person put back by hand stays). A second build into the same output folder finds the RKLLM or RKNN model the
  format helper wrote over the first one's file of the same name. The modules stay
  callable on their own with their 1.x options. The characterization tests compare `build_info.json` without the new
  key, and their stub toolchains write GGUF and SafeTensors files with valid headers (`tests/model_files.py`).
- `2026-10-22 16:50 UTC` · `v3.1.0` **New targets get working stage modules, and the entrypoint modes run the stage runner.** The template's
  `build.sh` is the same runner as Rockchip's (a test keeps them equal), and its four stage modules take the
  wizard's values: the setup commands run once in the source stage (what they export reaches the later stages, also
  on a resume), the quantization logic is the convert stage's case, the packaging commands run in the target stage,
  and both may still use `$QUANT` next to `$QUANT_TYPE`, as with the dispatcher.
  The module generator writes the template's convert and target modules instead of "Placeholder" scripts that ended
  with exit code 0; a stage without a template stops the build with the reason. `entrypoint.sh pipeline INPUT NAME
  [QUANTIZATION] [PROFILE]` and the modes `source`, `config`, `convert` and `target` run `build.sh` (the latter up
  to that stage, with the 1.x module options). The `modules:` blocks of both `target.yml` files, the wizard, the
  `create_target_module` tool, Ditto's module prompt, `llm-cli module create` (whose next steps no longer call the
  modules legacy files) and the guides name the stage each part belongs to; the roadmap item to remove the
  four-module scripts is done differently (they are the build).
- `2026-10-23 02:26 UTC` · `v3.1.0` **The config stage checks its plan, and the target stage makes the deploy-ready package of version 1.x again**
  (U9 addendum; Rockchip and the template). With a board's hardware profile the config stage
  finds the planned compilers in the image (nothing is planned when one is missing), builds and links a small C and
  C++ program with the planned flags (and runs them when they are for this machine), checks with the ELF header that
  they are for the board's system, lets `cmake -P` read the generated toolchain file and checks the plan
  `build_config.sh` in a clean shell before it keeps it. The build jobs are capped at the board's cores (`CPU_CORES`,
  or `CPU_CORES_LOGICAL` of the probe file), and a 32-bit ARM system is refused with the plain reason (the boards
  have 64-bit CPUs, the image only the aarch64 cross compilers; install the 64-bit system and probe again), also
  `ARCH=armv8l` of a 1.x probe file (a 32-bit system on a 64-bit CPU); the template refuses every profile that is not
  of the module's system, also one of a system it does not know. With a
  profile, the target stage of a GGUF build makes the package in `output/packages/`: the model, `llama-cli` and `llama-server`
  for the board, the toolchain file and the profile, a model card, `test_model.sh` (checks the files and that the
  machine runs the package's programs, a 32-bit Arm package also on a 64-bit Arm kernel, then a short answer from the
  model), `deploy.sh` (`USER@HOST [DEST]` over `ssh` and `scp` with `StrictHostKeyChecking=yes`, or
  on the board itself to `/opt/llm`), `MANIFEST.json` with every build detail and `SHA256SUMS`; the model is run once
  on this machine, the programs must be for the board, and every file must match its checksum before the package is
  kept. That run is the convert stage's functional test (`scripts/model_check.py test`, one implementation since the
  merge of both chains): a run that ends with an error or crashes on the model stops the package; a timeout, a stop
  from outside (the out-of-memory killer), a tool this machine's CPU cannot run or that does not start in the image,
  and an embedding model are notes the manifest names, as in the convert stage (before, the package had a test of its
  own that refused these, so a build could pass its convert stage and then fail its package for the same reason, and
  an embedding model got no package). Their cross build turns off every llama.cpp option that can download something, as
  every llama.cpp build of
  the framework does (`DOWNLOAD_OPTIONS_OFF` of `orchestrator/runtime/build/recipe.py`): at the pin
  `LLAMA_USE_PREBUILT_UI` is on by default and fetched `llama-server`'s web UI from a Hugging Face bucket in a
  container with network. `build.sh --package` (also `target_module.sh` started by hand and the entrypoint modes `target` and
  `pipeline`) makes it without a profile too, with the target's plain defaults, which the manifest names; the
  framework's own deployment stays `llm-cli deploy` over its SSH session. Every quantization method of the pinned
  `llama-quantize` is listed and accepted (new: `Q1_0`, `Q2_0` and the short names `Q3_K`, `Q4_K`, `Q5_K`), and
  `IQ2_M`, `IQ3_XXS`, `IQ3_XS` and `Q2_K_S`, which `llama-quantize` refuses without an importance matrix, are refused
  before converting unless IMatrix is on. `source_module.sh --clone-llama-cpp` clones the framework's pin when no
  `LLAMA_CPP_COMMIT` is given and checks the checkout; its `LLAMA_CPP_PIN_TAG` and `LLAMA_CPP_PIN_COMMIT` are pin
  places that `tests/test_build_recipe.py` checks. The `config repos` override of llama.cpp
  (`LLAMA_CPP_REPO_OVERRIDE`) now takes effect: the image fetches the pinned commit from it (build argument
  `LLAMA_CPP_REPO`) when it is an https address without a credential, and still stops unless it got exactly that
  commit; the docs said it had no effect.
- `2026-10-23 10:13 UTC` · `v3.1.0` **The board package keeps the framework's build rules: the disk rule, no downloads, the CPU of the PC it is for**
  (maintainer decisions of consolidation stage C, wave 3; chain build-safety; Rockchip and the template). The package
  copies the model next to the build's own, and by-hand and pipeline runs always package; now the target stage
  checks the one disk rule first (`scripts/board_package.py room`: the disk of `output/packages/` must hold what the
  package copies and keep 2 GiB or 2 % of it free, the reserve of `orchestrator/Core/disk_plan.py`), for the model
  before the functional test and the cross build and for every copied file just before the copy, and stops with the
  rule's words ("Not enough disk space for the package for the board: output disk: 1.2 GB needed, 2.5 GB free, 2.1
  GB must stay free. Free disk space ...") and no package. The image has no framework, so the script carries the
  rule's numbers and words (a test compares them); the per-user reservations are not visible in a build container. A
  module's CMake flags can no longer switch a llama.cpp download back on: the module generator refuses such
  `cmake_flags` (wizard, AI proposals, MCP, CLI; `-DLLAMA_USE_PREBUILT_UI=ON`, `-DLLAMA_CURL=ON`,
  `-DGGML_CUDA_CCCL_VERSION=...`, `-DFETCHCONTENT_FULLY_DISCONNECTED=OFF`, `-DLLAMA_SUBPROCESS=ON` and the like) with
  the build recipe's reason (`recipe.refused_option`, the rule `check_download_options` applies to every plan), the
  folder check of generated modules, exports and community packs refuses them in every script line that is not the
  template's (in every spelling the shell hands cmake: `-D NAME=VALUE`, `-DNAME:TYPE=VALUE`, quoted), and the
  package's cross build passes the framework's options after the module's flags, so they always win. What no later
  option turns off stops the package before anything slow, with the reason and no package: a module flag that sets
  an option of the recipe's `NEVER_SET` (it downloads whenever it is set) or makes CMake run a script (`-C`, an
  initial cache, or `-P`, which can set any option; the generator refuses these in `cmake_flags` as well). A quoted
  value that keeps a download off (`-DLLAMA_BUILD_TESTS="OFF"`) is no longer refused. Its `llama-server` is built
  without subprocesses now (`LLAMA_SUBPROCESS=OFF`, decision D22), as every server
  of the framework; before, the package's server had them. An x86_64 hardware profile is planned with
  `-march=native` only when it is of this build machine itself (the same CPU model and CPU flags as `/proc/cpuinfo`
  here); a profile of another PC gets the CPU features of its probe, as the build recipe plans a build for another
  machine (all 14 GGML x86 options explicit, their compiler flags on `-march=x86-64`, a feature the probe did not
  confirm left out, and for a 1.x probe file the features its CPU flags name). Before, every x86_64 profile got
  `-march=native`, so an AVX-512 build machine gave an AVX2-only PC programs it cannot run.
- `2026-10-17 17:14 UTC` · `v3.1.0` **The code is arranged in layers, and a test keeps them** (consolidation; maintainer decision of 2026-10-17: one
  repository, layers enforced by a test). `tests/test_layering.py` maps every module of `orchestrator/` to a layer
  (bottom, remote, kernel, domain, tool definitions, adapters), reads every import (also inside functions, under
  `TYPE_CHECKING` and lazy ones) and fails on an import that points upward, on one adapter importing another, on
  PySide6, click/rich, mcp/uvicorn or paramiko outside their home, and on a larger import cycle; today's exceptions
  stand with their reason in `tests/data/layering_allowlist.json`, which may only shrink. Shared helpers moved out
  of the tool modules to the layer that needs them, and the old names stay: path labels for AIs to
  `orchestrator/security/paths.py` (with `scrub_for_ai`, the one status scrub of AI-facing texts, and the
  home-folder patterns the GUI tool, the pack export and the privacy masks share), the private atomic writers to
  `orchestrator/utils/atomic.py`, the one-time notices to `orchestrator/utils/notice_store.py`, Docker image
  references to `orchestrator/utils/image_ref.py`, the SSRF-safe HTTP adapter to `orchestrator/security/http.py`, the
  audit key to `Core/vault_key.audit_key`, a pack's base images to `Core/community_pack.py`, the snapshot check before
  an index to `Core/knowledge_snapshots.py` and the audit of a saved module to `Core/module_generator.py`. Nothing
  changes for the person; the Core no longer imports tool definitions for these, and the largest import cycle shrank
  from 81 to 9 modules.
- `2026-10-22 14:37 UTC` · `v3.1.0` **One read-only host-key store and the person's trust writers** (consolidation chain c2-remote-trust):
  `orchestrator/remote/trust.py` (`TrustStore`: `status`, `status_of`, `check` with a `KeyCheck`,
  `read_presented_key`; the host-key errors moved there) is what the nine copies of "read the key and check it"
  use, each keeping only its policy (the person may trust, an AI is refused); `orchestrator/remote/pairing.py` holds
  the person's writers, and the three trust-on-first-use flows (`llm-cli deploy run`, `llm-cli scan --device`, the
  GUI's host-key question) are one decision with a prompt per channel, "No" by default as before. A key you trust
  now is written to the audit log in the same step (`host_key_trusted`), also when the login after it fails; before,
  only the board's record after a successful login was audited. The Deployment tab binds the deploy to the key you
  confirmed in its question and records the board with it, so one GUI deploy opens four connections to the board's
  SSH port instead of five. The old names in `orchestrator/utils/ssh_trust.py` keep working.
- `2026-10-17 16:08 UTC` · `v3.1.0` **The code that talks to a board starts its own package, `orchestrator/remote/`** (consolidation chain
  c2-remote-base; nothing changes for the person or an AI). The existing implementations moved there instead of
  getting a second copy: the host check of the remote probe, the store and known_hosts forms and the reading of a
  stored address (`address.py`), the reason codes of `orchestrator/runtime/device/reasons.py` with the code every
  caller records (`reasons.py`, `reach_code`; the old path is the same module), the one-line tail of a board's answer,
  the deploy's kept output lines and the three copies of a running deploy's text for the Deployment tab, `llm-cli
  deploy run` and the deploy tool (`text.py`). The copies of the user check (five), the host check (three), the
  reason-code fallback (six) and the reach record for Mojo (six, now `record_reach`) call the one implementation;
  the board steps' errors share `RemoteFailure`. paramiko is imported on first use only, so `orchestrator/utils/
  ssh_trust.py` and everything that imports it load no SSH library, and the deploy and the Builder tab ask with a
  real import whether SSH works (a broken installation counted as present there and as missing at the login).
- `2026-10-22 14:18 UTC` · `v3.1.0` **One board session for every contact with a board, `orchestrator/remote/session.py`** (consolidation chain
  c2-remote-session, finding 2 of the architecture audit). What only the deploy's board session could do (log in again
  with the host key checked as at the first login, wait for a board whose network dropped, resume an upload at what
  arrived, follow an installation that runs on the board on its own) is now `RemoteSession`, over one `Transport`
  interface (`orchestrator/remote/transport.py` `ParamikoTransport`), so the runtime deploy, the probe and the on-board
  benchmark can use the same steps next (chain c2-remote-callers). The deploy keeps its package and deploy.sh's job and
  is a thin adapter: its results, reasons and device states are the same, pinned by `tests/test_remote_session.py`
  against the session before the move. Its credentials are typed: `KeyOnly()` (every AI path) can never reach the key
  installation, only the person's `OneTimePassword` can pair. Every login reads and checks the board's host key
  through the one read-only trust store (`orchestrator/remote/trust.py` `TrustStore.check`, with the fingerprint the
  person was shown), like every other host-key check. `RemoteShell` and the probe read a board's answer with
  the transport's one bounded reader, `ssh_trust.connect` and `paramiko_quiet` delegate to the transport, and the
  reason codes read paramiko's error types through it (paramiko now has the transport as its only home in the remote
  layer). Every command of the deploy now has the time limit and the output cap the device runtime's commands had
  (120 s of silence, 1 MiB; a sha256 check on the board waits at least 900 s and longer for a large package), and the
  session keeps the connection alive every 15 s: a board that stops answering in the middle of a command no longer
  holds the deploy. Such a command counts as a network drop (paramiko's connection still stands then until TCP gives
  up): the deploy waits for the board as after any drop, logs in again with the host key checked again and continues
  the upload or follows the installation again, at most 20 times, instead of ending with "could not be followed".
- `2026-10-22 22:51 UTC` · `v3.1.0` **The OpenSSH fallback of the deploy is a second transport, not a second deploy** (decision A5, consolidation
  chain c2-remote-system, finding 3 of the architecture audit). Where paramiko cannot be imported, `deploy_package`
  now runs the same board session as with paramiko, over this computer's OpenSSH client
  (`orchestrator/remote/transport.py` `SystemSshTransport`): the deploy waits for a board whose network dropped (its
  wait time, the waiting events, Cancel), resumes the upload at the bytes whose sha256 on the board matches, starts
  `deploy.sh` once on the board on its own (detached, behind a marker) and follows it again after a drop, instead of
  an upload with `scp` and an installation tied to the SSH session that a drop killed. `deploy run` and the Deployment
  tab still read the board's host key with paramiko before they deploy, so without paramiko they stop there, as
  before. Every OpenSSH call comes from one builder (`openssh_argv`, `openssh_options`; `ssh_trust.system_ssh_options`
  is its old name): the framework key and known_hosts only, never a question and never a new key, as before, now also
  a login time limit (`ConnectTimeout`) and keepalive (`ServerAliveInterval`, `ServerAliveCountMax`), each command as
  one `sh -c` with a time limit (which also holds while the command's input is written) and an output cap, and
  `UserKnownHostsFile` in quotes: a state folder with a space in its path (a Windows account name such as "Jane Doe")
  split the framework's known_hosts into two files that do not exist, so every board's key counted as unknown.
  `GlobalKnownHostsFile` is the null device (`/dev/null`, `NUL` on Windows): OpenSSH no longer also reads this
  computer's system-wide known_hosts, so a key another program or an administrator put there never lets a board in
  that you did not confirm in the framework (`StrictHostKeyChecking=yes` stays). A password is no longer dropped
  silently: OpenSSH never asks for one, so the deploy logs in with the framework key and
  its result says the password was not used. A deploy bound to a fingerprint you were shown is still refused without
  paramiko, and so is a board session that must also check which board answers (its device ID). The framework's SSH key is made private to your account when it is created and before OpenSSH uses it
  (`orchestrator/utils/atomic.py` `owner_only`: group and other bits off on Linux and macOS, on Windows a protected ACL
  for your account alone, which OpenSSH for Windows requires of a private key). A key file OpenSSH still refuses
  (others may read it, or it is damaged) is reported as a problem on this computer (`local_problem`, never kept with
  the board), not as the board refusing the login, although OpenSSH then goes on without the key and ends with the
  board's "Permission denied". Tested against a real `sshd` as well (`tests/test_remote_system_ssh.py`).
- `2026-10-22 23:26 UTC` · `v3.1.0` **The runtime deploy, the checks on the board, the on-board benchmark and the probe go through the one board
  session** (consolidation chain c2-remote-callers). A Wi-Fi drop no longer ends them with "the SSH connection
  failed": `runtime/device/remote.py` `RemoteShell` is a facade over `RemoteSession`, so the session waits for the
  board (N5), logs in again with the host key checked again and goes on. The runtime tarball goes over SFTP into its
  private staging folder and continues at what arrived (a board without SFTP gets it on a command's stdin as before);
  the checks only read and run again; a step that must not run twice ends with a clear sentence once the board answers
  again, and the staging folder is still removed; a board that does not answer again ends every later step at once
  with its reason code. The short llama-bench run starts on the board on its own (`run_detached`) and is followed again
  after a drop, never started twice (work keeps running while nobody watches; a board without nohup runs
  it attached as before); `RemoteSession.follow` follows a job started before. Its private folder
  (`<install folder>/.bench.XXXXXXXX`) goes afterwards, also after a failure or a Ctrl+C at the terminal; one that a
  Cancel in the Boards window or an AI's `cancel_job` left (the Cancel closes the connection, so the board cannot be
  reached then) goes with the board's next benchmark once no run can follow its job any more: nothing in it changed
  for longer than the benchmark's time limit (`sweep_bench_folders`, as the local benchmark removes the sandbox folders
  a crash left). The probe sends its read-only commands again after a drop. The AI path (`runtime/device/service.py`) opens a `KeyOnly` session (decision 2), with the same
  refusals and texts as before; the person's board steps (`person_steps.connect_stored`, the CLI's
  `device runtime deploy|verify|prune --on-device`, the Boards window) open one with the person's one-time password
  when one is typed, and `scan --device` hands its login to a session. The CLI and the Boards window say when the
  board's network dropped and when it answers again (EN/DE), each wait anew (also after an upload that started
  again from the beginning), an AI's job shows it by the board's label (`probe_remote_device`'s job too, which showed
  no wait at all: the tool now passes the session's events as the deploy and benchmark tools do). So does the Builder
  tab's **Remote Scan via SSH...** in its log, with a **Cancel scan** button while the scan runs, as the Boards window
  has one: it ends a wait for the board at once (not after 300 s) and nothing is stored (`scan_steps.scan_device` takes the caller's
  `CancelToken` and `on_event`). The CLI's wait line of `device runtime deploy|verify|prune --on-device` and of
  `scan --device` (which waited silently under its spinner) names the key that ends it, " (Ctrl+C)", as
  `deploy run`'s does; a Ctrl+C during the runtime deploy's wait now ends the
  command as a Ctrl+C (the staging folder's clean-up, which cannot reach the board then, no longer replaces it with
  "the connection to the device is closed"), and a board that does not answer again ends these commands (also
  `scan --device`) with the plain reason and its next step (`_print_reason`, as `deploy run` prints it), not with a
  sentence that only names
  the reason code. One
  `CancelToken` replaces the four "hold the client so Cancel can close it" copies, and closing a session ends its
  waits. The person's board steps, `scan --device` and Mojo ask `remote.transport.available()` whether SSH works, and
  the GUI's messages for a problem on this computer (local_problem) now also name what failed there (the system's
  words and the file's name, never its folder or an account). Kept as before (review of the chain): a command that
  stays silent while its connection still answers (`exit 0` on it) is busy on the board, not cut off, so its time
  limit ends it at once with "no answer from the device within N s", without a second login, a second run on the
  board or a line that the network dropped; the tarball is made under umask 077 before the SFTP upload writes into it,
  also the copy sent again after a damaged arrival, so it is the user's only as with `umask 077 && cat >`; a drop
  just as the deploy asks whether the board has SFTP waits for the board and uploads over SFTP instead of ending the
  deploy; and the board session's sentences an AI gets as external text name the board by its label, never its
  address (D0).
- `2026-10-17 15:50 UTC` · `v3.1.0` **One file hash and one disk watchdog** (architecture consolidation c1-hashing and c1-disk, maintainer rule R0: the
  existing implementation first). The 24 copies of the file sha256 (15 named helpers, 9 loops; the loop of
  `utils/network.py` left with that module, see below) run through the oldest one's module,
  `orchestrator/utils/helpers.py` (where `calculate_file_checksum` was), which gained one hashing loop with optional
  cancel and progress callbacks, hashing of an open handle or its first bytes (the deploy's resume check),
  copy-while-hashing (the recipe dataset, saved artifacts, the benchmark sandbox's model copy), a case-insensitive
  constant-time compare, a hash cache with a lock (the benchmark tool's had none), the `SHA256SUMS` writer and the
  `.sha256` sidecar. Every old name stays as a delegate with its error mode (an error, None or an empty text) and link
  rule; `tests/test_hashing.py` pins each of them and refuses a new hash loop beside the one implementation. The disk
  watchdog's texts and checks moved from the build engine into `orchestrator/Core/disk_plan.py` (`low_disk_text`,
  `disk_full_text`, `is_disk_full`, `low_disk_floor`, `free_space`, `nearest_existing` and `DiskWatchdog`, which the
  container watchdog and the staging watcher now are); the build engine keeps its old method names as delegates, the
  texts are unchanged and keep "No space left on device", which the self-healing pattern (now built from the same
  phrases) matches. Margins are unchanged.
- `2026-10-22 15:43 UTC` · `v3.1.0` **One disk rule for every free-space check** (architecture consolidation c3-disk-callers, maintainer decision A4).
  Every check measures through `orchestrator/Core/disk_plan.py` (`room`, the one check of a disk, which `check_disk`
  and `require` build on) and keeps the reserve free that builds keep, 2 GiB or 2 % of the disk (20 GiB or 10 % under
  a standing approval), beside what accepted calls of any process reserved in the ledger of the per-user folder: the
  local runtime's archive and model downloads and the community zoo's pack downloads (256 MiB before), the benchmark
  sandbox's model copy and the knowledge-base conversion (512 MiB before), the knowledge snapshot export (no margin
  before), Mojo's disk check (fixed 5 and 20 GB before; now an error below the reserve and a warning below twice the
  reserve, in decimal GB like every other size), the AI's disk fact and the checks of the deployment package and the
  runtime build tools. A download that a running build leaves no room for is refused with the numbers and the next
  step (try again once that build or download has finished, or free disk space); the Local Runtime, Local Models and
  Community Hub windows say so in English or German, and a reservation of a program that has ended never blocks (the
  ledger drops it). A deployment package holds its space in the ledger while it is made, as an AI's Hugging Face
  download does; when another call took the space while the person was asked, both are refused the same way, naming
  the download or the package (the text said "this build"). The self-healing diagnosis after a full disk still names the disks below the reserve without
  counting reservations, because it looks for the disk that ran full. The downloader in `orchestrator/utils/
  download.py` takes its caller's disk rule (`space`), so the bottom layer imports nothing above it. A running AI
  build records what of its reservation has landed on disk (`ReservationLedger.landed`, through `LandedMeter`: the
  growth of its staged download, its build folder and its staging folder, after each stage and in every round of its
  disk watchdogs), so other checks no longer count those bytes twice, once in the free space and once in the
  reservation.
- `2026-10-17 15:58 UTC` · `v3.1.0` **The GUI is an optional extra; the command line, the MCP server and the core run without Qt.** PySide6 is the
  extra `gui` in `pyproject.toml` (the hash-pinned `requirements-gui.txt`, an export of `uv.lock` like
  `requirements.txt`). The Linux and Windows installers install it as before; `sudo ./install.sh --headless`
  (`LCF_HEADLESS=1`) and the framework image without `--gui` leave out Qt and its system libraries (the headless image
  no longer installs libglib, and its build refuses an installation with Qt). The texts every process reads
  (`ui_text`, `tr`, `current_language`, the one table `TRANSLATIONS` in `orchestrator/utils/localization.py`) no longer
  import Qt; the window's language object (`LocalizationManager`, `get_instance`) lives in
  `orchestrator/gui/localization.py`, and the old import path still finds it. The GUI starts in
  `orchestrator/gui/app.py`; `orchestrator/main.py` stays the launchers' entry point and, without the extra, says how
  to install it instead of a traceback. The next-step catalogue reads its labels from the one text table instead of a
  second reader of the `l10n_*` modules. A CI job runs the Qt-free checks and the whole suite without PySide6.
- `2026-10-17 15:58 UTC` · `v3.1.0` **Qt's own buttons speak the window's language**: German dialogs showed Qt's standard buttons in English ("Close",
  "Cancel", "Yes", "No"). The window now installs Qt's own translation (`qtbase_de`, shipped with PySide6) with its
  language and swaps it when the language changes; an open dialog follows.
- `2026-10-17 15:58 UTC` · `v3.1.0` **The Builder shows the build container's CPU and memory**, under the progress bar while a stage container runs
  ("Build container: CPU 251 % · memory 2.0 GB of 8.0 GB"), and the build log warns once when the container uses 90 %
  of its memory limit (Docker's, or the WSL2 / Docker Desktop VM's), with what to do. The figures came from the Docker
  manager's older build path, which nothing called any more; they are now sampled by the one build path (the build
  engine, `BuildService.live_resources`, read from the orchestrator the build service works on, like the build's
  status), and the rest of that older path (start, monitor, stop, a healing trigger
  and six Qt signals nothing listened to) was removed because the one build path does all of it. The AI's build status is unchanged.
- `2026-10-17 16:17 UTC` · `v3.1.0` **One AI-settings change service for every channel** (`orchestrator/llm/settings_change.py`,
  `AISettingsChange`): the rules the AI settings dialog kept to itself (known providers in the fallback chain, no
  cloud provider in offline mode, a key required and not an admin key, the workspace ID's form, the server address,
  a model, the plain-http question for a key, the key stored for its address, the settings written, the knowledge
  base started and Ditto reloaded) now live in one Qt-free place. The dialog keeps only its message boxes and its
  question; sign-in and `llmcf ditto login` use the same address rules, and MCP `update_settings` the same
  tighten-only rule, which moved there from the tool module (`direction_problem`, still importable from
  `orchestrator.tools.tools_status`). `AISettingsChange.current()` and `with_setting()` are ready for a change of
  one setting at a time (the coming `llmcf config set`), and `problems_of_settings()` runs every rule for such a
  change. MCP `update_settings` uses it for the two AI settings an AI may change: offline mode with a cloud provider
  is now refused with the dialog's text (before, only the direction was checked, so an AI could switch offline mode
  on while a cloud provider was set), checked again when the person has answered; a problem the saved settings
  already have (such as a missing key) refuses nothing. The refusal names folders by their label and files by their
  name only: an unreadable provider list (`llm_providers.yml`) no longer shows the AI the config folder's path.
- `2026-10-17 15:44 UTC` · `v3.1.0` **One build-submission path for the CLI, the GUI and AI callers**: `llmcf build start` and the Builder tab's
  **Start Build** queue their build through `BuildService.start_build`, the path the MCP server and Ditto already
  used, instead of building their own orchestrator request each. The CLI and the GUI therefore check a request the
  same way before anything starts: a request without a model, a local model that does not exist (or does not look
  like a model), a calibration dataset that is not a file and a revision for a local model are refused with the
  reason (the CLI exits with code 2, the GUI shows it in a message box) instead of failing later in the build. What
  each window sets stays as it was: the CLI's priority, optimization and destination prompt, the GUI's priority,
  parallel builds and build folder, a target without capabilities built unchecked, and the person's own builds are
  never refused by the queue limit for AI callers. The CLI's follow loop reads the build through the same service.
  The Builder's check for an earlier build with the same options now also covers a target without capabilities
  (before, the service refused to compare such a request and the Builder only logged that).
- `2026-10-17 18:03 UTC` · `v3.1.0` **One implementation per job, the older one where it is adequate.** Every item of the
  unwired audit was checked against its history (`git log -S`) and is wired or removed with proof: the chat's link
  question is `bubbles.confirm_open_link` (the panel's unused copy is gone); the zero-cost credential check is
  `SignIn.check` (`LLMClient.check_credentials` is gone, its test runs through `SignIn.check`). Mojo's Python and Docker
  checks run on the framework's original checks in `orchestrator/utils/validation.py`: `validate_python_version` and
  `check_docker_environment`, which the build engine's start uses as well (findings and log lines unchanged; its buildx
  question runs through `helpers.execute_command`, so it closes stdin, opens no console window on Windows and, as the
  engine's original did, never stops the start, also not for output it cannot decode). Importing `validation.py` no
  longer checks the host. The module keeps the SSRF guard and the checks no newer code does, and loses what newer code
  does better: the system and Docker reports (Mojo), the disk check (the one disk rule), the config validator
  (`ConfigSchema`), the image and target name rules (the module generator's), the writability test
  (`ConfigManager.writable_dir`) and `validate_url`. Older helpers are used by their newer copies again:
  `helpers.execute_command` runs the hardware and toolchain probes, `helpers.safe_json_load` reads the local runtime's
  and the knowledge store's state files, `llama_server.managed_endpoint` finds the local server for the chat client,
  `LLMOrchestrator.list_workflows` (now a plain method) replaces reads of its private table in the main window,
  `TargetIn` and `TargetCapabilitiesOut` are the bases of the target tool's models (`TargetIn` lives in
  `schemas/targets.py` and the tool result `TargetCapabilitiesOut` in `tools/tools_targets.py`, so importing the target
  tools loads no tool hub and `schemas/` defines no tool result; `framework_tools` keeps the names), `grant_facts`
  decides a build plan's standing approval, `ChatHistory.in_state_dir` loads the chat panel's history, `PROFILE_FILE_NAME` names the
  script probe's file and `TUNINGS` guards what `build_info.json` records. Removed: the texts of the v2 GUI and seven
  newer duplicate texts (EN and DE; the older key stays), the menu name aliases `BUILD_MENU_NAMES` and
  `TOOLS_MENU_NAMES`, `utils/network.py` (NetworkGuard pinged 8.8.8.8 and waited without limit; `PinnedDownloader`
  resumes, retries within bounds and checks the pin), `scripts/quick_smoke_test.py` (it required paths that do not
  exist; CONTRIBUTING now names `llmcf mojo`, `make test` and the real-client smoke test), and the leftovers
  `check_command_exists`, `is_admin`, `canonical_key`, `_with_message`, `BoardOut`, `is_probe_id`, `SOURCE_KINDS`,
  `snapshot_listing`, `_write_profile_file`, `TokenStore.policy_of`, `deploy_artifact` (callers use `deploy_package`),
  `WIDTH_LABELS` and `REQUEST_TTL`. CONTRIBUTING (EN/DE) states the rule: use what exists before building it again.
- `2026-10-22 18:00 UTC` · `v3.1.0` **Community packs go to the community repository
  [Smilez1985/Edge-LLM-Knowledge-Base](https://github.com/Smilez1985/Edge-LLM-Knowledge-Base)**: the maintainer chose
  it (2026-10-22), and it is now the default of the setting `community_repo`, so "Open pull request" in the export
  window and `llm-cli zoo export --pr` hand a pack to it instead of stopping with "No community repository is
  configured". Its contribution workflow, its signed index and the maintainer's key are not published yet:
  `community_index_url` stays empty until the first signed index exists in that repository, so the zoo still installs
  pack files only. If you empty the setting yourself, nothing is handed over, as before. A test keeps the default and
  checks it against the setting's rule and the handoff's.
- `2026-10-17 10:54 UTC` · `v3.1.0` **The repository and the product identifiers carry the name LLM Cross-Compiler Framework.** The repository is now
  `Smilez1985/LLM_Cross-Compiler_Framework` (GitHub forwards the old address `Smilez1985/llm_conversion_framework`),
  and what was still named after the LLM Conversion Framework follows: the links in the crawler's user agent, in the
  error report and in the community repository's workflow; the install folders (Linux
  `/opt/llm-cross-compiler-framework`, Windows `C:\Program Files\LLM-Cross-Compiler-Framework` with the desktop
  shortcut **LLM-Cross-Compiler-Framework**, and the program folder of the framework image); the Python distribution
  `llm-cross-compiler-framework`; the Windows scripts `scripts/Uninstall-LLM-Cross-Compiler-Framework.bat` and
  `scripts/start-llm_cross_compiler_framework.bat`; the crawler's product token `LLM-Cross-Compiler-Framework-Bot`
  (robots.txt groups, `X-Robots-Tag` scopes and meta tags written for `LLM-Conversion-Framework-Bot` still apply, so
  an opt-out a site made earlier holds); and the keyring service `llm-cross-compiler-framework` (vault keys, the audit
  key and the revision anchors still under `llm-conversion-framework` are read and copied to the new name on first
  use, the old entries are never removed, and the vault's stored check value keeps its text, so every existing vault
  opens). How an existing installation moves: an installation in the old folder is never changed or deleted.
  `install.sh` copies the files of yours from its `configs/` that the new installation does not have (`config.yml`, a
  hand-written `framework.yml`, and `secrets.store`, the credential vault of a version before 3.0.0, which the
  framework then takes over; never over an existing file, never through a link), says what it did not take over
  (builds, cache, models, your own targets and packs), that AI apps connected over MCP start the old installation until
  they are set up from the new one, and how to remove the old folder after looking inside. `install.bat` names the old
  folder, the AI apps and the uninstaller, which now finds both installations, lists for each one what it removes and
  asks first (no answer: nothing is removed). `make` keeps a container built before
  the rename while it holds files of yours in the old program folder. See
  [README: An installation from before the rename](README.md#an-installation-from-before-the-rename).
- `2026-10-16 15:21 UTC` · `v3.1.0` **Faster start: heavy parts load when they are first used** (maintainer decision RG1, lazy loading): `llm-cli`, the
  MCP server and the GUI imported the whole framework at start. Now a CLI command imports the framework, the build
  engine and the managers only when it uses them; the framework imports its managers when it boots, and the knowledge
  base only when it is switched on; Qt is loaded outside the GUI only when a signal of the Docker manager is used; the
  crawler (with its HTML and PDF parsers), numpy, Mojo's checks, the provider layer of `orchestrator.llm` and the parts
  of `orchestrator.runtime` load with their first use, also when the knowledge base is on; `--help` loads no rich. The
  host check that ran when the URL checks were imported took a one-second CPU sample and looked up two programs, results
  it never showed; it now runs only the checks whose errors it reports (disk, memory, Python, platform), so its disk
  warning appears when the URL checks are first used, not at every start. Measured on the same machine with a temporary
  home, before and after, in alternating runs (median of 5): `llm-cli --help` 3.15 s and 140 MB to 0.25 s and 27 MB;
  `llm-cli mcp serve` until it answers `initialize` 4.77 s and 191 MB to 2.67 s and 118 MB (2.69 s and 118 MB with the
  knowledge base on); the GUI main window 3.97 s and 210 MB to 2.66 s and 177 MB. The boot still checks Docker as
  before, so `mcp serve` and the GUI still load the Docker SDK. Commands, results and messages are unchanged. A
  framework part that cannot be imported (a broken installation) now ends the boot with its cause, like other boot
  errors: the CLI prints "Failed to initialize framework: ..." and exits with 1 instead of a traceback, and `--help`
  still works. Tests start the CLI, `mcp serve` (also with the knowledge base on) and the GUI in a fresh interpreter and
  check that the crawler, the embedding libraries, the provider SDKs, Qt, Mojo's checks (its board check too), the
  knowledge base's storage and the private bridge to the open window are not loaded and that no licence text of the
  knowledge packs is read; the MCP server loads the bridge with the first call of its `gui` tool, and the GUI starts it
  with its window.
- `2026-10-16 15:23 UTC` · `v3.1.0` **The local knowledge base is stored in Qdrant Edge**: the Rust engine of Qdrant runs in the
  framework process (new dependency `qdrant-edge-py` 0.8.0, Apache-2.0, exact pin; wheels for Linux x86_64 and
  aarch64, Windows x86_64 and macOS, one wheel for every Python from 3.10) instead of qdrant-client's local mode, a
  Python re-implementation meant for development. The data moves to `~/.llm-framework/qdrant_edge`. Collections per
  embedding model, ids, payloads, filters, replacing a source, the reranker, the excerpt budget and the snapshots
  behave as before; the dense search stays exact and the fused scores stay the same (RRF k = 2). Only one process
  opens the storage at a time: the framework's lock file `qdrant_edge.lock` keeps the GUI, the CLI and the MCP server
  from writing it at once, a second process waits up to 5 seconds and then gets a clear "in use" error. An older
  knowledge base is converted on first use: vectors and texts are copied (nothing is embedded again), counts and a
  sample of points and searches are checked against the old store, and the conversion is recorded in
  `knowledge_conversion.json`; the old folder `qdrant` stays until you delete it. A failed conversion leaves the old
  store working and says why. Once converted, the old folder never stands in again: if Qdrant Edge cannot be loaded
  later (a missing or broken package), the knowledge base is refused with the reason and Mojo Oracle reports an error,
  instead of quietly using the old folder, which lacks what was added since. Measured twice with 50 000 synthetic
  excerpts: a search takes 12 to 14 ms instead of 2.5 to 4.9 s, opening about 1 s instead of 11 to 19 s, memory 410 to
  520 MB instead of 1.6 to 2 GB; the conversion took 68 to 159 s (5 000 excerpts: 13.5 s).
  qdrant-client stays for an optional Qdrant server (`qdrant_url`) and to read the old storage. Qdrant Edge has no
  build for Windows on ARM; there the knowledge base keeps qdrant-client's local mode, and Mojo Oracle says so.
- `2026-10-16 15:23 UTC` · `v3.1.0` **Knowledge snapshots name the storage they came from (format 2)**: a snapshot stays a portable file, the same for
  every storage. Snapshots of format 1, written by earlier versions, restore into Qdrant Edge and are converted that
  way; a newer format, a vector of the wrong dimension or a broken keyword vector is refused before anything changes.
- `2026-10-16 09:39 UTC` · `v3.1.0` **The identical-build check no longer blocks the builder window** (eighth round, N11): before a build, the check asked
  Hugging Face for the model's current commit on the window's own thread, so the window stopped responding on a slow
  network (up to 10 seconds). The look-up now runs in the background; Start waits meanwhile and the form stays usable.
  The build submits exactly the values that were checked.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Builds in the old default folder keep their id and packages are found there** (eighth round, answer 3): since the
  output folder setting, the framework's build folder is no longer the output folder, so a build there got a new id, and
  the AI tool `deploy_to_device` no longer found the deploy packages in it by their id. The id a build had before still
  reaches it (feed rows, pending approvals and AI callers that kept it), unless another build has that id now. Packages
  are looked up in the output folder first, then in the build folder and in earlier output folders you had set.
- `2026-10-16 09:39 UTC` · `v3.1.0` **`get_status` names the build folder's disk** (eighth round, answer 3): the disk fact named the cache and the output
  folder only, not the build folder where a build is written first. Now it names all three; folders on one disk are
  named together, by label only.
- `2026-10-16 09:39 UTC` · `v3.1.0` **The tools that store text say when the search model is downloaded first** (next-fixes 119): the situation warning
  `embedding_model_download` was declared but never shown. Now `crawl_docs_site`, `index_framework_docs` and a knowledge
  pack from `add_pack_from_index` check, without downloading or loading anything, whether the knowledge base's models
  are on this computer. Their question says so, with the size and the warning when a download is needed or cannot be
  ruled out. An MCP prompt with knowledge excerpts never starts the download: like `search_knowledge` it reads with the
  models on this computer only and says when they are missing. Ditto's automatic diagnosis of a failed build, which
  nobody is asked about, reads the same way.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Repair hints for AI callers name Mojo**: refusals and errors that AI callers read sent them to
  `llm-cli doctor`. They now name the tool `run_mojo_oracle` (or `llmcf mojo` in a terminal). The note about missing
  builder images keeps `llm-cli doctor --fix --tier 2`, which builds them.
- `2026-10-16 15:09 UTC` · `v3.1.0` **Ditto's old runtime mode goes completely** (W2 of 2026-10-16): after a switch between bare metal and
  Docker, only the old mode's build folders, images and containers were listed, and the build folders went to the trash.
  Now every object of the old mode is listed, also its entries in `mode.json` and `active.json` and the log of the image
  builds, and the list is deleted for good, not into the trash, so nothing of the old mode stays. It is offered only
  after the new mode works, and the removal refuses while it does not. One question confirms the whole list ("No" by
  default).
- `2026-10-16 09:39 UTC` · `v3.1.0` **The address checks agree on IPv6 in brackets**: `deploy run --host [fe80::1]` passed the CLI's check, but the deploy
  refused the address. Now every place that takes a board's address (deploy, `scan --device`, `deploy devices add`, the
  GUI's probe and Deployment window) refuses an IPv6 address in brackets before anything is sent. Write it without
  brackets (`fe80::1`); the port has its own option.
- `2026-10-16 09:39 UTC` · `v3.1.0` **The per-user folder is made private when it is created** (next-fixes 118): every read of the settings set
  `~/.llm-framework` to mode 0700 without a word, so Mojo's `state.permissions` finding almost never showed. Now the
  folder gets 0700 when the framework creates it; an existing folder keeps its mode, Mojo Oracle reports one that
  others can read, and Mojo Miracle repairs it after your yes.
- `2026-10-16 08:50 UTC` · `v3.1.0` **A board deployment keeps every older runtime build**: `llm-cli device runtime deploy` and the AI
  tool `deploy_device_runtime` removed all older runtime builds on the board except the previous one, without a
  question. Now every older build stays. The result says how many stayed and their size, and
  `llm-cli device runtime prune DEVICE --on-device` lists them for you: full path on the board, folder name, size and
  what each is, nothing ticked, "No" by default. Only the builds you tick are removed, for good (a board has no
  trash), after an audit entry with the folder names only. The active build and one a running program uses are never
  listed. An AI only reads how many builds stayed and that only you remove them. Deploying a build again that is
  already on the board keeps it there, also when its checks fail.
- `2026-10-16 01:03 UTC` · `v3.1.0` **The output folder is `~/llmcf/output`; the old output folder is the framework's build folder** (eighth round,
  answer 3): the setting `output_dir` now names the folder finished models are saved to (default `~/llmcf/output`,
  before the installation's or the per-user folder's `output/`). That old folder is the new setting `build_dir`: GUI
  builds wait there until they are saved, and every earlier build stays there and stays listed. CLI builds without
  `--output` no longer add a `build_<date>_<time>` folder (a later build goes next to an earlier one instead). The
  container image sets `LLM_FRAMEWORK_BUILD_DIR=/data/builds`.
- `2026-10-15 21:27 UTC` · `v3.1.0` **The builder no longer deletes images** (released in 3.0.0): every build ended by removing its
  image and pruning the framework's dangling images. Now the build's image is named
  `llm-framework/<target>:last-build` (the next build of that target reuses it) and only its per-build name is
  dropped, after the new name is seen on the image. The image that had that name before stays without a name and is
  listed for you to delete (Tools > Framework Build Images..., `llm-cli doctor --fix --tier 2`). Nothing in the
  framework prunes Docker objects; Docker images are deleted only when you tick them.
- `2026-10-15 21:06 UTC` · `v3.1.0` **No default names a registry image any more** (sixth round): no framework image is published, so the
  defaults name local images. `image_inference_runtime` is `llm-framework/inference:local`; a deployment package
  takes it only once you built it on this computer, as for every image without a digest. `docker_registry` is empty
  (nothing reads it). The experimental benchmark window uses `llm-framework/builder:local` and stops with a message
  when that image is not here, instead of letting Docker pull it. The `docker` block of `targets/_template/target.yml`
  and `targets/Rockchip/target.yml` names a local image without a registry (`registry: ""`); comments say that nothing
  reads `registry` or `tags`. `prebuilt_llama.KNOWN_PREBUILT_IMAGES` keeps the former `ghcr.io` names as a detection
  list.
- `2026-10-15 20:23 UTC` · `v3.1.0` **uv replaces Poetry for the dependency lock** (sixth round, decision 14): `pyproject.toml` uses the standard
  `[project]` table (the dev tools in `[dependency-groups]`), `uv.lock` replaces `poetry.lock`, and `requirements.txt`
  and `requirements-dev.txt` are hash-pinned `uv export` outputs whose first lines name the command. No version
  changed: all 121 pins are those of the former `poetry.lock`; the exports only leave out the hashes of wheels for
  Python versions outside 3.11 to 3.14. The installers keep installing the hash-pinned `requirements.txt` of the
  checked-out framework and now insist on the hashes (`--require-hashes`, no fallback to unpinned packages);
  `install.bat` stops when pip fails instead of going on. Dependabot updates `uv.lock`, the new CI job "Lock files"
  checks that `uv.lock` and both exports match, and `make test` and the development setup use uv (`uv sync`).
- `2026-10-12 17:38 UTC` · `v3.1.0` **Questions show a short summary and the warning classes** (delegation design 4.5, LAY-L2): a question in the
  framework's own window (Ditto's dialog, the CLI prompt, the approval window) starts, after its first line, with 3 to 6
  lines in the person's language (English or German): what happens with speaking names, how much it downloads and how
  much disk it needs, "Needs your decision because: ..." with every security or legal warning, the situation warnings
  to weigh, a safer option and who may decide. The summary is built only from computed numbers, the warnings and
  speaking names, never from repository, log or AI text. Every question, an MCP form included, lists "Situation:" and
  "Needs you (security / legal):" after the facts it checked.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Refused MCP calls carry their reason code as structured content** (`{"error": {"code", "field", "blocker"}}`,
  framework facts only, the text unchanged; `blocker` names the facts catalogue's hard fact that refused the call
  before any question, such as `disk_full`). A client reads the code and field from it instead of guessing them from
  the words; an unknown code is sent as `failed`, and a field that is not a plain argument name is left out.
- `2026-10-12 09:20 UTC` · `v3.1.0` **`ArtifactStore` (`delete_artifact`) uses only public `BuildService` methods** (`output_folder`,
  `artifact_entries`, `busy_output_folders`, `ArtifactStore.for_service`).
- `2026-10-12 05:51 UTC` · `v3.1.0` **The Deep Ingest notice records who read it again**: its state file stores where it was acknowledged (`via`:
  `gui` or `cli`), and reading it is written to the audit log (actor `gui` or `cli`). Only a person acknowledges it;
  `CrawlNotice.acknowledge` refuses any other channel.
- `2026-10-12 06:09 UTC` · `v3.1.0` **A target pack never takes another target's name**: installing a target pack whose id (or declared target id)
  equals an existing target's ignoring case and separators is refused, in the Community Hub, the CLI and over MCP.
- `2026-10-12 07:38 UTC` · `v3.1.0` **Builds and downloads share one disk reservation; staging through the framework's fetcher** (MCP phase T
  leftovers): `download_hf_file` reserves its disk space in the cross-process ledger builds use. A build stages its
  Hugging Face model through the framework's fetcher (resumable `.part` files, each file checked against the Hub's
  size and sha256, stopped within seconds by a cancel) instead of `hf_hub_download`, and refuses when the commit
  cannot be resolved. A disk watchdog stops staging and the conversion containers when the cache disk falls below
  half the reserve. `start_build` offers a standing approval within the design's scope (shipped or verified target,
  safetensors or GGUF, ungated model and base model, permissive licence, official base image, size class) only when
  the disk keeps the larger reserve. `report_cannot_do` counts only the current session's calls, and Hugging Face
  look-ups of `check_build_request` count toward the 30 per hour rate.
- `2026-10-12 05:23 UTC` · `v3.1.0` **One Hugging Face classification for builds and downloads**: `check_build_request` and `start_build` now read a model's licence, gating and files with the same rules as `get_hf_model_info` and `download_hf_file` (licences such as GPL, DeepSeek or Qwen research were "unknown" on the build path and "restrictive" on the download path), and both keep the same disk reserve.
- `2026-10-12 00:11 UTC` · `v3.1.0` **MCP over HTTP**: one token holds at most 4 of the 8 sessions, so one client cannot lock the others out; a session
  closes after 10 minutes without a request (the SDK's default is 30); a request still open when its token is revoked
  or rotated (a wait, an event stream, a listen stream) is closed at once, and so are that token's sessions: a
  session belongs to the token value that opened it, so after a rotation the client opens a new one and the old
  ones hold neither its share nor the server's slots.
- `2026-10-11 23:52 UTC` · `v3.1.0` **Ditto's task texts** (chat with tools, healing analysis, module proposal, build recommendation) live in one
  module, `orchestrator/llm/task_prompts.py`, shared with the MCP prompts, and each carries the honest-"cannot" rule:
  name the specific reason, never claim a result you did not get, and untested hardware is no reason to refuse. The
  module task no longer limits base images to `debian:*` and `ubuntu:*`: it prefers a Docker Official Image with the
  vendor's packages and gives its reason for any other image. A module Ditto proposed says in its description that it
  is untested on real hardware and names the assumptions, also one created in the module wizard from Ditto's
  proposal.
- `2026-10-10 21:50 UTC` · `v3.1.0` **Ditto runs on the new provider layer** (official anthropic and openai SDKs) instead of LiteLLM, and the
  built-in Transformers model for offline mode is gone (offline mode uses local providers: Ollama, the
  managed llama-server, a server on your network). Healing analyses, module proposals and build
  recommendations are validated structured answers; an invalid answer is an error and is never applied.
- `2026-10-10 21:50 UTC` · `v3.1.0` **Chat history** is append-only and kept per user; a long conversation is summarized into a new one.
  Histories of earlier versions are migrated.
- `2026-10-11 00:21 UTC` · `v3.1.0` Provider errors are explained in plain language, e.g. a Claude API key that needs a workspace ID, a
  workspace the key cannot use, a key that is wrong, revoked or expired, or an `ant auth login` profile that
  needs a new sign-in.
- `2026-10-11 03:18 UTC` · `v3.1.0` More provider errors say what happened and what to do next, with a code for the GUI and the CLI: no credits
  or a spend limit in the Claude Console, a rejected OpenAI key or a used-up OpenAI quota, a Gemini key that
  Google refuses, an OpenRouter key at its credit limit, a local server that is not running or needs a key,
  Ollama without its ollama.com sign-in, a locked keyring and an unreadable vault. A Claude spend cap is no
  longer retried like a rate limit.
- `2026-10-11 00:21 UTC` · `v3.1.0` **Claude API sign-in**: a stored API key is always used first. An `ant auth login` profile is used only when
  you choose it (`ai_auth_anthropic: ant_profile`); before, a profile on disk silently took the place of the
  stored key, and with it the account that is billed. The earlier name `oauth` still means the profile, in the
  setting and in a provider catalog in your config directory.
- `2026-10-10 23:50 UTC` · `v3.1.0` Ditto's prompts: build failures are attributed to the build machine or the device correctly, build
  recommendations know which inputs each format accepts (an ONNX model is not sent to GGUF), questions about
  targets and builds are answered from the tools, and module proposals use compiler flags rather than the
  CPU feature list.
- `2026-10-10 23:50 UTC` · `v3.1.0` Local model: effort "low" turns thinking off (Qwen3.5 on llama-server otherwise thinks at full length, which
  takes minutes on a CPU); "medium" and up keep it.
- `2026-10-10 22:57 UTC` · `v3.1.0` Dependencies: `anthropic` 1.13.0, `openai` 3.28.0 (was 2.54.0), `fastembed` 0.8.1 (local embeddings, ONNX on
  the CPU) and `pyrage` 1.4.0 (age encryption of privately shared community packs) are pinned exactly; pip-audit
  reports no known vulnerabilities.
- `2026-10-11 02:31 UTC` · `v3.1.0` **Ditto's knowledge excerpts fit the context**: they take at most a third of `chat_context_limit`; an excerpt
  that does not fit is skipped and a too long first one is shortened at a line (an open code block is closed).
- `2026-10-11 02:03 UTC` · `v3.1.0` **Deep Ingest outcome**: it said "Deep Ingest complete" even when every URL failed. It now reports success
  (everything stored), partial (some pages stored; others failed, were reserved by the site or the crawl was
  stopped) or failure (nothing stored), each with its own message, only after the last write has returned.
  Pages are stored as soon as they are read, so a stopped or interrupted crawl keeps what it already stored,
  and pages that could not be fetched are listed in the crawl log.
- `2026-10-11 01:30 UTC` · `v3.1.0` The crawler's User-Agent reports the real framework version (it said 1.6.0).
- `2026-10-11 01:30 UTC` · `v3.1.0` Deep Ingest: a link that redirects to another host is skipped like any other external link; only a
  redirect of the start URL can move the crawl to another host.
- `2026-10-11 01:54 UTC` · `v3.1.0` Knowledge exports, and with them the knowledge snapshot of new target modules, are scrubbed: home folders,
  IP and MAC addresses, e-mail addresses, JWTs, the host name and the user name are removed, besides API keys.
  Image digests (`name@sha256:...`) and the paths of default accounts such as `/root` or `/home/runner` stay
  as they are, so a scrubbed target still builds.
- `2026-10-11 02:42 UTC` · `v3.1.0` The knowledge snapshot of a new target module is opt-in (a check box on the wizard's last page) and holds only
  the pages crawled for that target in the wizard, all of them: Finish stays disabled while a crawl runs. Before,
  the whole local knowledge base went into every module. A `README.md` next to it says what it holds and that the
  framework does not import it; when nothing could be attached, the wizard says so.
- `2026-10-11 02:42 UTC` · `v3.1.0` Target modules created with the wizard, `llm-cli module create` or Ditto get a `capabilities:` block (support
  level community: their boards, and GGUF with the types their build script handles), so the Builder, the CLI
  and AI clients check their build settings. Generation fails if a template placeholder is left anywhere except in
  the knowledge snapshot, whose crawled pages may contain text such as `YYYY-MM-DD`.
- `2026-10-11 00:29 UTC` · `v3.1.0` **Credential vault format v2**: every entry carries a key id and the vault key can be rotated (every entry
  is re-encrypted, the old key is removed; an interrupted rotation is completed at the next start). Each
  vault keeps its key in its own keyring entry, so rotating it or changing its storage never touches another
  vault (for example of another `LLM_FRAMEWORK_HOME` folder); a store of an earlier version moves to its own
  entry at its first rotation. Provider keys are stored as credential records under
  `cred/<provider>/api_key`; stores and key names of earlier versions are read as before and converted on
  the next change.
- `2026-10-11 00:29 UTC` · `v3.1.0` Reading a secret is written to the secrets audit log once per process and name, not on every access.
- `2026-10-11 04:36 UTC` · `v3.1.0` Commands that need the credential vault exit with code 5 when it cannot be used (no usable keyring, no
  passphrase, a damaged vault) instead of 1, and name the choices, including
  `llm-cli ditto auth storage --use ...`.
- `2026-10-11 04:36 UTC` · `v3.1.0` Error messages and hints name `llm-cli ditto login <provider>` instead of `llm-cli secrets set <key name>`;
  `llm-cli module generate-ai` uses the stored sign-in and never asks for a key itself.
- `2026-10-11 20:08 UTC` · `v3.1.0` `scripts/hardware_probe.sh` and `scripts/hardware_probe.ps1` write schema 2, the same keys as the Python probe
  (tests run the `.sh` and the `.py` on the same fixture machines). Both are non-interactive by default: the package
  install prompt of the `.sh` needs `--install-tools` (it now offers `vulkan-tools`, the only helper the probe uses),
  and the `.ps1` restarts elevated only with `-Elevate`. The `.sh` runs in any POSIX shell (dash, BusyBox ash), and
  `llm-cli scan --script` and the GUI's scan of this PC run it with `sh`, so hosts without bash work; it reads
  `/proc` and `/sys` directly instead of `lspci` and `lsusb`, and writes all GPUs; the `.ps1` reads the usable memory
  instead of the sum of the memory slots.
- `2026-10-11 23:59 UTC` · `v3.1.0` Target images build the llama.cpp pin of `configs/llama_runtime.yml` by commit (`b11429`, `d8123504`): the engine
  passes tag and commit, and the image checks the commit. The setting `llama_cpp_version` defaults to the pin's tag
  instead of a written `v0.6.0` and no longer changes what is built (another value gives a warning in the build log).
  The Dockerfiles, the `target.yml` build arguments and `configs/project_sources.yml` (which still said `b4009`) name
  the same tag and commit.
- `2026-10-11 23:59 UTC` · `v3.1.0` The target template builds llama.cpp's conversion tools with the same steps as the Rockchip image, so a generated
  module no longer stops with "llama.cpp converter not found". The GPU template takes CUDA 12.9.1 from NVIDIA's redist
  archives (the manifest pinned by sha256, every component checked) on Ubuntu 22.04 pinned by digest, instead of the
  unpinned `nvidia/cuda:12.2.2` images; NVIDIA's prebuilt development image is an explicit opt-in pinned by digest (a
  base image you choose yourself; Ditto's proposals never carry one, since a probe file could steer them) and labelled
  `org.llm-framework.cuda-source=prebuilt-image`, "not self-built" in the logs. The wizard no longer fills in an
  `nvidia/cuda` image for NVIDIA hardware.
- `2026-10-11 23:49 UTC` · `v3.1.0` `deploy.sh` of a GGUF package no longer suggests a `llama-server` found on the board's `PATH`: it names the start
  script of the self-built device runtime when that is installed, and otherwise how to deploy it
  (`llm-cli device runtime build` and `deploy`). `llm-cli scan --device` keeps the SSH user as the board's deploy
  user (never root).
- `2026-10-12 00:37 UTC` · `v3.1.0` The perplexity check of the dataset manager runs the self-built `llama-perplexity` of this machine instead of
  pulling `ghcr.io/smilez1985/llm-runtime`: catalog models (Ditto's own) natively or in the Docker sandbox; every
  other model, such as one converted for a board, only in the Docker sandbox (the build's own locally built image, no
  network), never natively on this computer. A failed measurement is an error with the reason instead of the
  values 999.99 or 888.88.
- `2026-10-11 18:40 UTC` · `v3.1.0` **MCP results**: the text block of a tool result starts with one sentence built only from framework facts (ids,
  states, counts), followed by the JSON wrapped as untrusted data; output schemas mark every field with external
  text (`"untrusted": true`); results carry `notes` written by the framework (for example "the knowledge base is
  reachable; no excerpt matched" or that only the builds of this process are listed); a pending self-healing
  proposal's `suggested_step` is now `manual_step_text`, text for the person to read. The server instructions say
  how to treat marked fields and that a task the client cannot do is reported with its specific reason.
- `2026-10-11 18:55 UTC` · `v3.1.0` **MCP clients see only the tools they may use**: tools your permissions deny are left out of the tool list (the same
  tools Ditto gets for the same permissions); a call to one is still refused and audited. `destructiveHint` follows
  each tool's own flag instead of its tier (`resolve_healing` stays marked destructive: it changes a setting and
  retries a build), and tools that reach other devices ask the client to show its own prompt on every call
  (`anthropic/requiresUserInteraction`).
- `2026-10-11 18:52 UTC` · `v3.1.0` A local model file is mounted into the build containers alone, no longer together with the folder it lies in
  (a model that needs files next to it, such as ONNX external data, is given as its folder). An RKNN sample list
  next to a model file now gets its own folder mount.
- `2026-10-11 19:07 UTC` · `v3.1.0` MCP and Ditto: builds belong to the caller that started them (an MCP connection, each named token over HTTP,
  Ditto). Cancelling its own build
  with `cancel_build` no longer asks; cancelling another client's build follows the tool permissions (by default it
  asks). A per-tool setting still wins, a tier you denied stays denied, and a damaged permission file still denies.
  `get_build_status` shows the caller class that started a build.
- `2026-10-11 19:52 UTC` · `v3.1.0` **MCP over HTTP needs a named token per client.** The one shared per-user token of 3.0.0
  (`~/.llm-framework/mcp_http_token`) is no longer accepted: create a token per client with
  `llm-cli mcp token add NAME`, give it to the client, and delete the old file. `llm-cli mcp serve --transport http`
  does not start before a named token exists.
- `2026-10-11 22:55 UTC` · `v3.1.0` **A client that cannot ask you is no longer refused** for a tool set to "ask": the call waits for your approval in
  the framework instead (see Added); before, it failed with a hint how to allow the tool.
- `2026-10-11 22:32 UTC` · `v3.1.0` **Confirm your tool permissions once after the update.** The permission file is signed now, and one saved by 3.0.0
  carries no signature, so every tool is denied until you set the permissions up again (the GUI shows the dialog at
  the first start and says why; `llm-cli tools permissions`). `llm-cli tools permissions`, also with `--reset`, and
  `llm-cli ditto setup` need a person at a terminal: piped answers are refused.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Targets for AI callers**: `list_targets` shows each target's trust (`shipped`, a pack's trust, `ai-generated`,
  `own`) and whether it is untested; `get_target_capabilities` adds the trust, an AI-created target's assumptions and
  base image reason (external text) and, with `check_files`, the problems the module and pack checks find in its
  files. AI-created targets carry `provenance: ai-generated` and `untested: true` in `target.yml`, and builds of them
  warn that they are untested and that their image is built with network access.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Probing and AI modules without a terminal**: the local probe (`llm-cli scan`, `probe_local_hardware`) runs the
  fallback script with input from `/dev/null`, `NON_INTERACTIVE=true` and its own working folder, and stops after 120
  seconds. `llm-cli module generate-ai` pins the base image to its digest before it asks; it and the wizard record the
  saved module in the audit log (`module_saved`), and the wizard passes on every field of Ditto's proposal.

- `2026-10-12 03:20 UTC` · `v3.1.0` **MCP: builds are asked about with what the framework looked up** (design T1):
  `start_build` shows the Hugging Face commit it will build (and builds exactly that commit), the download size,
  weights type, licence, gating and the stored token's access, the space on each disk with the conversion margin and
  the output counted three times, an estimate whether this computer and the board can take it, mounts, target trust
  and the image build. No size cap: a build is refused only when a disk cannot hold it beside a reserve and the space
  other accepted builds reserved (`insufficient_resources`, with the numbers); reservations are kept in
  `~/.llm-framework/disk_reservations.json` and checked again when a build leaves the queue. New read tool
  `check_build_request`: the same plan as a dry run. `start_build` takes `optimization`.
- `2026-10-12 03:20 UTC` · `v3.1.0` **MCP: build reads by id and label**: `list_artifacts` names built models by an id and `output:<relative path>`
  with size and hash (paged, filtered), new `get_artifact_details` returns the manifest (external text), model card
  and files, with the resources `lcf://artifacts/{id}/manifest` and `/model-card`; `list_build_requests` (paged)
  and `get_build_status` also show builds of other framework processes from their build records, read-only;
  `get_build_status` says what the request builds; `read_build_log` returns at most 1000 lines and pages back with
  `before_line`.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Hugging Face models are staged one folder per commit**, `<cache_dir>/models/hf/<owner>--<name>/<commit>/`, file
  by file under a lock; only that folder is mounted into the build containers (no longer the whole model cache),
  a cancel stops the download before the next file, and the download stops when the cache disk falls below half
  its reserve. A full disk is reported as `insufficient_resources` with the free space.

- `2026-10-12 03:34 UTC` · `v3.1.0` **MCP: framework status and settings** (design T2): `get_status` shows the sections
  framework, host, local runtime (a prebuilt archive labelled "not self-built"), knowledge base, AI access (states
  only, never a key fragment, account or endpoint), permissions and this caller's audit entries; new `get_settings`
  (an explicit read list, addresses as scheme and host, folders as labels) and `update_settings` (ordinary settings
  with a question showing old and new value, saved in `config.yml`; settings that limit an AI only tightened, and
  only those may be allowed without a question, and a container memory limit of 0, which Docker reads as none,
  counts as loosening; `crawler_download_pdfs` only switched off; settings that keep you informed of what AIs do,
  such as spoken announcements, read-only for every AI, and `update_settings` is not registered if it could reach
  one; permissions, secrets, vault, AI provider settings, addresses and folders refused before the
  question; no value is read as "default").
- `2026-10-12 03:34 UTC` · `v3.1.0` **MCP: honest "cannot" checked by the framework**: new `report_cannot_do` takes a reason code
  (no "untested") and what is missing, checks it against the caller's permissions, this session's audit entries and
  limits, the disk and the actions no tool does, and answers confirmed, contradicted, premature (with the tools to
  try first) or unchecked, with a sentence built only from framework facts (a tool only by its registered name); "the hardware is not available" is
  contradicted for every tool that uses no device. Reports are audited as `cannot_reported`;
  `llm-cli tools audit --summary` counts them per caller.

- `2026-10-12 06:03 UTC` · `v3.1.0` **Packaging and deploying say why they failed**: `DeploymentManager` returns the reason (no Docker, an image not
  pinned, the host key changed, the exit status of `deploy.sh`) instead of `None` or `False` with a log line (G23);
  `llm-cli deploy package` prints it. A package is written under a temporary name and renamed when complete.

- `2026-10-12 18:24 UTC` · `v3.1.0` **The AI Chat tab moved into the chat panel**: the main window no longer has the tab; everything it did works in
  the panel (Ditto's turns in a worker thread, the confirmation dialog of Ditto's tools, the access line, the saved
  conversation in `chat_history.json`, which is taken into the chat feed once). `gui/chat_window.py` keeps
  `ChatWorker`, `describe_access` and `ChatWindow` (now the panel) with the old attribute names. Enter sends, Shift+Enter
  adds a line. The status-bar notices for a fix proposal of an AI client and for a use of a standing approval also
  arrive in the chat.
- `2026-10-12 18:24 UTC` · `v3.1.0` **"Clear chat" lists what it deletes before it asks**: the former "Clear History" deleted Ditto's whole chat history
  after a plain "Are you sure?". The question now lists, for Ditto's conversation (`chat_history.json` as the file holds
  it now, also when another window or the terminal saved it since) and for the conversation rows of the chat feed, the
  full path, the file name, the size and what it is, says how many records of what AI apps did are only hidden (never
  deleted), and has "No, keep everything" as the default. Both parts are written to the audit log (`feed_cleared`, with
  the hash of what was shown) before anything is deleted. Nothing is deleted without the audit log (also when there is
  no chat feed), when the chat or Ditto's conversation changed while you were asked, or when the window holds a
  conversation its file does not show.
- `2026-10-16 00:25 UTC` · `v3.1.0` **The doctor is Mojo now** (released in 3.0.0; sixth round, decision 9): the code moved into
  `orchestrator/Core/mojo/` (`orchestrator/Core/doctor.py` re-exports every name it had); finding codes, exit codes
  and JSON keys stay, and the JSON adds `where`, `why`, `repair_id` and `cannot` per finding. `llm-cli doctor` keeps
  its options and output and prints a short note on stderr that names `llmcf mojo`. `doctor --fix` now makes the
  audited harmless repairs of Mojo Miracle instead of an unrecorded change of the folder's mode, and says why a
  problem is still present (for example: the audit log cannot record the repair, so nothing was changed); `--tier 2`
  still shows the list of the framework's build images. The tool `run_doctor` stays callable but is no longer listed; a
  setting for `run_doctor` or `run_mojo_oracle` applies to both, and the stricter one wins. `make mojo` next to
  `make doctor`.
- `2026-10-16 09:37 UTC` · `v3.1.0` **Knowledge packs carry a page's full text only where its licence allows it, with the licence texts it asks for**
  (eighth round, Q-1 and Q-1'; W3 of 2026-10-16): a knowledge pack and the knowledge snapshot the module wizard
  attaches to a target keep the full text of a page only under a licence that allows passing it on (CC0, public
  domain, CC BY, CC BY-SA, MIT, Apache-2.0, BSD, ISC, 0BSD, Unlicense, MPL-2.0), with the attribution it requires
  (title, address, copyright notice, licence, the changes made). A page with a copyright notice and no such licence,
  code without a licence, an NC, ND or copyleft licence, an unrecognised licence and a page without any go in as their
  address and short facts (title, section names, technical terms); the recipient crawls them under their own checks.
  Before, every page went in with its full text. Pages in full under a licence that asks for its text or permission
  notice (MIT, BSD, ISC, Apache-2.0, MPL-2.0, CC BY, CC BY-SA) come with that licence's text in
  `LICENSES/<SPDX id>.txt` and a `NOTICE` (in a target, in `knowledge/`). The texts ship unchanged from the SPDX
  License List 3.29.0 (data under CC0) in `orchestrator/data/licenses/`, each checked by its sha256; the privacy scrub
  never changes them. `NOTICE` lists every page with its source address, its copyright line as found and its SPDX id;
  for MIT, BSD and ISC the copyright line stands with the licence text (a repository's licence file, and code from
  GitHub that takes its line from it, list every copyright line of that file), and for Apache-2.0 the notices of the
  work's `NOTICE` file follow when the crawl read it. A page whose licence asks for its text and has no canonical text
  in the framework goes in as its address and short facts, and says why (state `no_licence_text`). The install,
  `zoo verify` and the community repository's check refuse a pack whose licence files do not match its pages (a target
  pack's licence texts also without a snapshot); an installed pack keeps them. A target export leaves out licence
  files that `knowledge/` holds without a snapshot, and says so. The export summary lists every page with what it
  carries and why and names each licence text and why (CLI, GUI; `export_pack` gives licence ids, files and page
  counts), a note counts both, and a target export applies the rule to a snapshot made before it too. The one-time
  Deep Ingest notice says so, so it is shown once more.

### Deprecated
- `2026-10-15 20:45 UTC` · `v3.1.0` `--password VALUE` on `deploy run`, `scan --device` and `device runtime deploy`: every user sees the value in the
  process list, and it stays in the shell history. It still works and prints a warning; use `--password` without a
  value (hidden prompt) or `--password-stdin`.
- `2026-10-11 04:36 UTC` · `v3.1.0` `llm-cli secrets set --password`: a value on the command line ends up in the shell history and the process
  list. Use the hidden prompt or `--with-token`.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli build start --parallel`: it never had an effect (one call runs one build). It is hidden from the help
  and prints a warning. `--optimization` stays; its help now says that the Rockchip target ignores it.
- `2026-10-23 09:38 UTC` · `v3.1.0` `DeploymentManager.trust_host`: the old writer of a confirmed host key, without an audit
  row, that nothing in the framework calls. It is now a thin delegate to `orchestrator/remote/pairing.py`
  `trust_presented_key`, the one writer, which stores the key under its lock and writes the trust's audit row in the
  same step. Only the person can use it: it takes the channel's `pairing.PersonChannel` (`cli` or `gui`, with the
  audit log), which only the person's channels can make, because no module an AI can reach imports `pairing`. Without
  one it trusts nothing and raises `PermissionError`; every call warns with `DeprecationWarning`. The guard in
  `tests/test_remote_trust.py` is tighter now: the deploy module names no trust writer at all.

### Removed
- `2026-10-17 15:24 UTC` · `v3.1.0` The Builder tab's unused `LocalProbeWorker`, a second runner of the fallback probe script (its own subprocess call
  without a time limit, with the inherited stdin, in the GUI's working folder). Every local scan runs the script
  through `HardwareProbes.run_local` (the one runner `llmcf scan --script` and the scan menu use); its tests moved
  there.
- `2026-10-15 20:23 UTC` · `v3.1.0` The stale copy `Docker Setup/pyproject.toml` (version 1.6.0, read by nothing): the container image is built from
  the repository's own `pyproject.toml` and `requirements.txt`.
- `2026-10-10 21:50 UTC` · `v3.1.0` Ditto's generated filler calibration data (builds use the shipped calibration text or your own dataset).
- `2026-10-10 22:57 UTC` · `v3.1.0` `litellm` and `tiktoken`, and with them 19 indirect packages (aiohttp, boto3, jinja2 and others).
- `2026-10-11 02:55 UTC` · `v3.1.0` The unused setting `input_history` (the input history is personal and lives in the per-user state directory,
  not in the shared `configs/config.yml`).
- `2026-10-11 03:30 UTC` · `v3.1.0` The *Respect robots.txt* option of the Deep Ingest dialog and the setting `crawler_respect_robots`: robots.txt
  is a machine-readable opt-out like the others, so it is always honoured.
- `2026-10-11 01:54 UTC` · `v3.1.0` The "swarm" upload: the XOR "SwarmCipher" (obfuscation anyone could undo), `llm-cli swarm upload`, the
  Community Hub's "Contribute to Swarm" button and its GitHub token prompt. The framework never asks for or
  stores a repository token. Old swarm packets in `community/knowledge/` are skipped with a warning.
- `2026-10-11 02:42 UTC` · `v3.1.0` Installing hand-copied module folders from `community/`: community packs are installed with
  `llm-cli zoo install` or the Community Hub.
- `2026-10-11 00:21 UTC` · `v3.1.0` **The Claude subscription provider `claude_code`** (Ditto through `claude -p` on Claude Pro/Max plan
  limits): Anthropic does not allow other apps to use Claude subscription limits without approval. A saved
  `ai_provider: claude_code` (or `ClaudeCode`, `Claude Code`), the same name in the fallback chain or in
  `--provider`, now stops with a message, shown once in the AI settings, that names the alternatives: a Claude
  API key (Max and Team plans include monthly API credits for a linked Console organization), Claude on
  Bedrock, Vertex or Foundry, or using the framework from Claude Code itself (`llm-cli mcp config`). It never
  switches to the Claude API on its own. A `claude_code` preset left in a provider catalog in your config
  directory is skipped with a warning; the other providers keep working.
- `2026-10-11 15:48 UTC` · `v3.1.0` The setting `preferred_tiny_model` of the removed Transformers offline mode. A `config.yml` that still contains
  it loads as before; the value is ignored and kept in the file.
- `2026-10-11 13:54 UTC` · `v3.1.0` Leftovers of the removed Transformers offline mode and of the Qdrant container: the tiny-model download of the
  model manager (it read `source_repositories['tiny_models']`) and `DockerManager.ensure_qdrant_service` (the
  knowledge base uses embedded Qdrant), and the Qdrant sidecar of device packages: a package with `--docker` and the
  knowledge base on no longer ships the Qdrant image, an empty `data/qdrant` folder and `QDRANT_HOST`, because nothing
  on the device used them (the knowledge base serves Ditto on this computer), and the deployment window no longer
  offers "Qdrant Sidecar". The setting `image_qdrant` is ignored with a log line.
- `2026-10-16 00:39 UTC` · `v3.1.0` Unused code: `orchestrator/Core/transparency_manager.py` (RepE: it needed a transformers model in the framework's
  own process, which neither the managed llama-server nor a cloud provider gives) and `scripts/ci_image_audit.sh`
  (called by nothing; it ran an unpinned `dive` image with the Docker socket mounted). The Docker workflow writes the
  Rockchip image's size and its layers into the job summary instead, with the runner's own docker CLI.

### Fixed
- `2026-10-29 15:08 UTC` · `v3.1.0` **An unquoted vendor id of a `target.yml` matches the probe again**: YAML reads `vendor_id: 0x1e60` without quotes
  as the integer 7776, and the target suggestion of a probe import compared it with the probe's `0x1e60` and matched
  nothing. `target_manager.hardware_id` gives one spelling for an integer and for hex text in any letter case, for
  the target's vendor and device ids and the probe's.
- `2026-10-24 00:54 UTC` · `v3.1.0` **The pinned llama.cpp source's git opens no console window and reads any output** (port follow-up):
  `runtime/build/source.Git` started git without `CREATE_NO_WINDOW`, so on Windows a console window flashed up when
  the Boards window built a board's runtime or Ditto's runtime export ran it from the GUI, and git output that was
  not UTF-8 ended in a `UnicodeDecodeError` traceback instead of the plain refusal. Git now starts as
  `utils/helpers.execute_command` starts a console program: the same creation flags (`helpers.windowless_flags`),
  output decoded with replacement characters, stdin closed; the options of offline mode are unchanged. Regression
  tests: `tests/test_build_source.py` `test_git_starts_like_the_one_helper_starts_a_console_program`,
  `test_a_message_that_is_not_utf8_is_reported_never_a_traceback`.
- `2026-10-23 17:21 UTC` · `v3.1.0` **`llm-cli deploy devices edit` gives the plain reason instead of a traceback**: it caught only the board steps'
  own errors, so the framework's `known_hosts` held by another process (a `LockTimeout` of `pairing.replace_key`),
  settings that could not be read after you said yes, or a file that could not be read before the question ended in
  a traceback. Each now prints the `local_problem` reason with its next step (`_print_reason`) and what failed, exits
  with code 1 and changes nothing.
- `2026-10-23 17:18 UTC` · `v3.1.0` **Removing old Hugging Face downloads works with the real audit log**: the audit log refuses outcomes it does not
  know, and the deletion of old downloads (Take over, `hf_takeover.delete_old_copies`) recorded
  `old_downloads_deleted`, which it did not know, so the deletion stopped with "The audit log cannot record the
  deletion" (the tests used a stand-in log). It is a known outcome now, as is `earlier_build_replaced` of "Use".
- `2026-10-23 09:15 UTC` · `v3.1.0` **hadolint findings at build time are shown, not thrown away**: the build reported
  every outcome of its Dockerfile check as "Hadolint check skipped (tool not found or failed)" and dropped what
  hadolint found. `BuildEngine._validate_dockerfile_hadolint` now runs hadolint through the new
  `orchestrator/utils/hadolint.py` (in the Dockerfile's folder on its file name, without colours, at most 60 s) and
  tells the cases apart: not installed (a note in the build log with where to get it, no warning any more),
  findings (a summary line, then each finding in plain words, for example "hadolint, Dockerfile: line 30, DL3008
  (warning): ...", in the build log and as a progress warning, at most 10 warnings), no findings (said in the log),
  and a run without a result (a crash, a time-out: one warning with what hadolint wrote). The check stays advisory:
  the build always goes on. CONTRIBUTING's local hadolint command pins the image by digest
  (`hadolint/hadolint:v2.15.1@sha256:32dac941...`, FRESHNESS_PLAN F-5) and lists all five Dockerfiles CI lints.
- `2026-10-23 09:33 UTC` · `v3.1.0` **A newer version of a knowledge pack left the old version's excerpts behind**: pack
  pages are stored piece by piece without replacing, so a changed or dropped page kept its old excerpts. Every excerpt
  now carries the installed pack's content digest; once every page of the new version is in, the excerpts of the
  older one are removed (`RAGManager.remove_pack_leftovers`), per pack and page source, never those of other packs or
  your own pages; a sorted loose file also replaces the excerpts an earlier version imported from it unsorted. The
  snapshot before the import stays. A pack page that failed to import used to be written only to
  the log; why a pack waits is now said after the install (`last_sync_problem`): only why the installed pack waits
  (another pack that waits is named when the knowledge base starts), and the Community Hub offers the list of
  snapshots to delete only when the snapshot taken first did not fit. A sorted loose file gets a name that is free in
  its folder before you are asked (also when the file lay in a folder of that topic), never a Windows device name,
  and its sort never removes the excerpts of an installed pack of the same name or of a target pack. A knowledge pack
  whose folder exists already is refused before the question, as other packs are. Windows keeps no execute bit, so
  an installed pack with scripts made on Linux or macOS (every target the module wizard makes) never matched its
  digest there: its knowledge snapshot would never be imported and **Check installed packs** called it changed. The
  provenance now also holds the pack's digest with the modes as the file system keeps them (only where it differs;
  the contents stay the manifest's, so a file changed later is still caught), and both checks accept it. Crawled
  pages already replaced their earlier excerpts and are stored right after their download (unchanged).
- `2026-10-23 09:22 UTC` · `v3.1.0` **`ditto models download` without a tier fetches the model a plain `runtime start` loads** (chain port-runtime,
  from the review of the managed llama-server): `runtime start` loads the tier chosen earlier with `--model`, but
  the download without a tier fetched the recommendation for this computer, so after choosing another tier the next
  start still failed with "not downloaded". The download now takes the tier chosen earlier ("Chosen earlier with
  'runtime start --model': ..."), else the recommendation as before (`runtime/ditto_models.model_to_download`). The
  GUI's **Ditto > Local Models...** does the same: with a tier chosen earlier its button reads **Download the chosen
  model...** and asks about that tier. Docs: README, `docs/CLI_Usage.md`, `docs/Features.md` (EN/DE). Regression
  tests: `tests/test_runtime.py` `test_model_download_defaults_to_the_model_runtime_start_loads`,
  `tests/test_ditto_models_core.py` `test_without_a_tier_the_download_is_the_model_runtime_start_loads`,
  `tests/test_gui_ditto_models.py` `test_without_a_selection_the_download_is_the_model_the_server_loads`.
- `2026-10-23 09:18 UTC` · `v3.1.0` **A machine whose GPU has no Vulkan driver gets the CPU build** (chain port-runtime, from the review of the managed
  llama-server): when `vulkaninfo` ran but listed only a software renderer (llvmpipe, lavapipe), the hardware probe
  still set `VULKAN=ON` because a Vulkan loader, a display adapter (Windows) or `vulkan-1.dll` was there, so the
  official prebuilt choice and the self-built plan picked the Vulkan build, which would only have found llvmpipe.
  Such a `vulkaninfo` now means `VULKAN=OFF`; the loader, the adapters and the DLL count only when `vulkaninfo` is
  missing or fails. The same in the three probes: `orchestrator/runtime/hardware_probe.py` (with its byte-identical
  copy `scripts/hardware_probe.py`), `scripts/hardware_probe.sh` and `scripts/hardware_probe.ps1`. Regression tests:
  `tests/test_runtime.py` `test_vulkaninfo_with_only_a_software_renderer_means_no_gpu_driver`,
  `test_windows_vulkaninfo_with_only_a_software_renderer`, `tests/test_hardware_probe.py`
  `test_a_software_renderer_only_means_no_vulkan` (the .sh and the .py on the same machine).
- `2026-10-23 09:06 UTC` · `v3.1.0` **`runtime start --model` and `--sleep-idle` count also while a server runs** (chain port-runtime, from the review
  of the managed llama-server): a start that found the running server already serving the chosen model returned
  before the choice was recorded, so `runtime start --model X` (or `--model auto`, and the GUI's model choice) on a
  running server was forgotten and the next plain start loaded the recommendation again. The choice is now recorded
  under the runtime lock in both cases (an evaluation run, `remember=False`, still keeps the earlier one). An
  explicit idle time (`--sleep-idle`, the GUI's field) that differs from the running server's was ignored; the
  server now records its effective idle time and is started again when another one is asked for (a build without
  the option always runs with 0 and is not restarted for it). Both on bare metal and in Docker mode. Regression
  tests: `tests/test_runtime.py` `test_choosing_a_tier_is_remembered_when_the_running_server_is_reused`,
  `test_an_explicit_idle_time_restarts_a_server_started_with_another`,
  `test_an_idle_time_the_build_cannot_use_restarts_nothing`, `tests/test_runtime_mode.py`
  `test_a_reused_container_remembers_the_tier_and_another_idle_time_restarts_it`.
- `2026-10-23 09:02 UTC` · `v3.1.0` **The local runtime's lock is not held for minutes any more** (chain port-runtime, from the review of the managed
  llama-server): `ditto runtime install --prebuilt` (and the GUI's **Install the official prebuilt archive…**)
  downloaded the archives while it held the runtime lock, so a `runtime start` or `runtime stop` elsewhere waited for
  the whole download (a CUDA build is hundreds of MB), up to the lock's 15 minutes. The archives are now downloaded
  outside the lock (each file has its own); under the lock the install checks again whether another process
  installed the same build meanwhile (then it is used as it is), whether a server runs from it, and fetches the
  archives again if a concurrent install removed them; a running server is still refused before anything is
  downloaded, and the folders an interrupted install left behind are still removed (under the lock) before the space
  for unpacking is checked (review of port-runtime: the check had moved in front of that removal). The exit handler of a server tied to its process (`start(tie_to_process=True)`) waits at most 5 s for
  the lock and then still ends the exact process it started (pid, start time and program checked), instead of
  keeping the exiting process alive behind another start. Regression tests: `tests/test_runtime.py`
  `test_downloads_do_not_hold_the_runtime_lock`, `test_an_install_finished_meanwhile_by_another_process`,
  `test_the_leftovers_of_an_interrupted_install_are_removed_before_the_space_check`,
  `test_exit_handler_does_not_wait_for_a_busy_lock`.
- `2026-10-23 08:56 UTC` · `v3.1.0` **A pinned download that cannot work says why at once** (chain port-runtime, from the review of the managed
  llama-server; `orchestrator/utils/download.py` `PinnedDownloader`, shared by the local runtime's builds and models and
  the community zoo): a TLS certificate that could not be verified was retried five times with backoff like a dropped
  connection and ended in "did not complete after 5 attempts"; it now ends at once with "the TLS certificate of <host>
  could not be verified" (only the host, never the possibly signed download URL; after a redirect the host that failed,
  such as a release CDN, not the first one, review of port-runtime; behind a proxy that inspects TLS its CA certificate
  belongs in `REQUESTS_CA_BUNDLE`). A connection that ends during its TLS handshake (a flapping link, a proxy) or whose
  TLS record breaks on the way is no certificate problem: it is retried and resumed like any dropped connection (review
  of stage C wave 3). Any other request error (too many redirects, an invalid URL) and a `.part` file that cannot be
  written (a full disk, no permission) used to escape as a raw exception; they now end with a clear message, and the
  part is kept for a resume. The Hugging Face fetcher (`hf_hub.HubFetcher`: the browser's, the Builder's and an AI's
  downloads) ran its own copy of the range download without these fixes; it now runs the same one and adds only what is
  the Hub's own (the token only for huggingface.co, the refusal of another host and of HTTP 401 and 403), so a size on
  the server other than the one the Hub lists is refused there before anything is written too (stage C wave 3).
  Regression tests: `tests/test_runtime.py` `TestDownloads`, `tests/test_hf_tools.py` `TestTheFetcherSaysWhyAtOnce`.
- `2026-10-23 08:52 UTC` · `v3.1.0` **The local runtime no longer fails on Windows while another window reads its files** (chain port-runtime, from
  the review of the managed llama-server): Windows refuses to replace or delete a file that another process has open
  at that moment. The GUI's LLMClient reads `server.json` and the server's key file, and a process waiting for the
  runtime lock reads the lock file, so a start, stop or install in another window could end with "The process cannot
  access the file". The runtime's state files (also those of the build store and the runtime mode) are now replaced
  with `utils/atomic.replace_file`, and `server.json`, the key files and the lock files of `utils/download.FileLock`
  (the runtime lock, the build store's lock and the per-download locks) are deleted with the new
  `utils/atomic.remove_file`; both try again for a moment on Windows, never elsewhere. The downloaded archives of
  `ditto runtime install --prebuilt` go through `remove_file` too, and one that still cannot be deleted (a second
  process installing the same build hashes it, a virus scanner reads it) no longer fails a finished install: it stays
  in the downloads folder, with a warning in the log. Regression tests: `tests/test_atomic.py`,
  `tests/test_runtime.py` `test_windows_sharing_violations_are_retried`,
  `test_an_archive_that_cannot_be_deleted_fails_no_finished_install`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Ditto's tool calls and their results always pair up** (port of the kept worktree ditto-rewire-verified): every
  provider rejects a conversation that goes on after an unanswered tool call, so every later question on such a
  history failed. An answer cut off at the length limit while calling a tool left the call unanswered; the tool
  loop now answers it with an error result (the call never runs), and a history an earlier version saved with an
  open call at its end is closed by appended results before the next question (earlier turns stay unchanged). A
  saved conversation whose calls and results do not pair up (an OpenAI-compatible server may have accepted one)
  starts anew with the notice that it could not be read, and a `transcript` or `messages` value that is no list no
  longer breaks loading the chat. One implementation in `orchestrator/llm/tool_loop.py` (`CALL_NOT_RUN`,
  `open_tool_calls`, `close_open_calls`, `conversation_is_consistent`). Regression tests: `tests/test_ditto.py`
  `TestToolCallsAndResultsPairUp`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **A failed Ditto turn after tools ran says so**: when the provider fails or the model declines after tools already
  ran in the turn, the message names them and says that Ditto will not remember the turn, so you check what they did
  (a build may have started) before asking again. A refusal in the tool loop takes the same path. Regression test:
  `tests/test_ditto.py` `test_a_failed_turn_after_tools_ran_names_them_and_says_it_is_not_remembered`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **A conversation with tool turns asked without tools continues as a new one**: the chat panel's **Answer without
  tools** sent the earlier tool calls and results without tool definitions, which Claude rejects. Such a conversation
  is now summarized into a new one, like a long one, and the notice says why (`ChatReply.new_conversation_reason`,
  `chat.notice.new_conversation_no_tools`). Regression tests: `tests/test_ditto.py`
  `test_a_conversation_with_tool_turns_asked_without_tools_continues_as_a_new_one`, `tests/test_chat_panel.py`
  `test_the_new_conversation_notice_says_why`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Ctrl+C at Ditto's confirmation in the terminal is a no**: `llm-cli ditto ask` crashed without stdin, and Ctrl+C or
  the end of input at the confirmation or at the y/a/n prompt of a standing approval reached the model as a failed
  tool call ("Abort") with no `not_confirmed` row in the audit log. Both are now an audited no; `module generate-ai`
  reports a probe that cannot be read (a folder, no permission) or a module that cannot be saved instead of a
  traceback. Regression tests: `tests/test_ditto.py` `TestConfirmations`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Offline mode refuses a custom server outside this computer and the local network at save**: the AI settings
  (dialog, sign-in, MCP `update_settings`) refused only cloud presets in offline mode, so a custom server with a
  public address was saved and refused only when Ditto was asked. `AISettingsChange.problems()` now uses the LLM
  layer's own rule (`preset.is_local(address)`). Regression tests: `tests/test_ai_settings_change.py` and
  `tests/test_dialogs.py` `test_offline_mode_accepts_a_custom_server_only_on_the_local_network`.
- `2026-10-23 08:44 UTC` · `v3.1.0` **In offline mode the Hugging Face browser no longer contacts Hugging Face** (consolidation chain hf-online): its
  search, licence check, file list and download went online with offline mode on, while an AI caller's calls were
  refused. **Tools > Hugging Face Model Browser...** now refuses before any request, before a worker starts or a token
  is asked for, in plain words in your language: offline mode is on, nothing is searched, checked or downloaded,
  then the words every other offline refusal shows you: switch offline mode off (Ditto > AI Settings...), or use a
  model already on this computer.
  `ModelManager` refuses the same way for every caller (`hf_hub.offline_refusal`, the refusal `HubClient` gives an
  AI; `hf_hub.person_text` gives a window or the command line the person's words). **Take over old downloads...**
  works offline: a file whose checksum only Hugging Face could give (a cache without links) stays in the old cache
  with the reason "offline mode is on", and Hugging Face is not asked; `llm-cli models take-over` behaves the same.
  An AI's `download_hf_file` looks again after your answer (review of stage C wave 3): offline mode switched on while
  its question was open refuses the download with the same refusal, before anything is reserved or requested.
  Regression tests: `tests/test_hf_online.py` `TestOfflineMode`, `TestTheBrowserWindowOffline`, `tests/test_hf_tools.py`
  `test_offline_mode_switched_on_while_the_person_is_asked_refuses_before_any_request`.
- `2026-10-22 23:41 UTC` · `v3.1.0` **A model from the old Hugging Face download cache works in a build again** (A6, "stay usable"): the GUI's Hugging
  Face browser used to save into huggingface_hub's own cache inside the models folder, where a file is a link to a
  blob named by its checksum. A build of such a GGUF file mounted it under that checksum name, so the build no longer
  saw a `.gguf` file (`config_module.sh` tells a GGUF input by its suffix) and tried to convert it; a cached model
  folder chosen by its path in the Builder was mounted whole, and its links to the blobs outside it did not resolve
  inside the container. A link to a cache blob (a file named by its checksum) now keeps its link's name in the build
  (`tools/local_files.py` `mount_plan` and the Builder's local path), and a person's folder whose links lead to cache
  blobs is bound file by file, as an AI caller's reference already was (`file_binds`, `linked_folder_binds`). Every
  other link, and a folder with any other link (or one the binder refuses: broken, to a folder, a second name for
  one file), is mounted exactly as before: a link's own name would change the build's model name, and a link out of
  a person's folder is never followed into the container. Regression tests: `tests/test_hf_gui_download.py`
  `TestTheOldCacheIsUsableForABuild`.
- `2026-10-22 13:58 UTC` · `v3.1.0` **A problem on this computer is no longer "the board does not answer"**: every contact with a board counted an
  error that was none of the four reason codes as `device_host_down`. A full or read-only disk, or no permission on
  the framework's own files (its SSH key, known_hosts), therefore told the person to switch the board on, the deploy
  waited for the board in vain, and the board was recorded as down for Mojo. Such an error now has its own reason,
  `local_problem` ("Something on this computer stopped the contact, not the board"), with its next step in English
  and German (free disk space, check the state folder and the security software of this computer), the AI's next step
  and Mojo's check of the installation as the catalogue step (`orchestrator/remote/reasons.py` `is_local`,
  `LOCAL_PROBLEM`, `CODES`). It is never recorded with the board. The deploy's reason names the file without its
  folder, and a home folder or a folder with this computer's account name only by its kind, since that name is an
  account's name and the reason reaches an AI (the account's names are USER, USERNAME and the name of every home
  folder `orchestrator/security/paths.py` `home_folders` knows, also USERPROFILE); the CLI also prints the error
  itself. It is no blocker of the
  delegation rules, so no delegation is outdated.
- `2026-10-22 13:44 UTC` · `v3.1.0` **A deploy works on a board whose account uses another login shell**: sshd hands every command to the board
  account's login shell. The deploy's commands (the private folder, the hash checks, the start of the installation
  that runs on its own and the polls of its end) and the installation of the framework key went there as they were,
  so on an account whose login shell is fish, csh or another shell that is not POSIX, their `&&`, `||`, `2>/dev/null`
  and `$?` meant something else or nothing. Every one of them now reaches the board as one `sh -c '...'`
  (`orchestrator/remote/transport.py` `sh_command`, the form the device runtime and the board probe already used),
  so the board's sh reads the script whatever the login shell is.
- `2026-10-22 17:32 UTC` · `v3.1.0` **The framework's `known_hosts` is written like every other private file**: trusting a board's host key (and the
  change of a board's address or key) wrote the file through a temporary file that stayed behind when writing failed
  (for example on a full disk), and on Windows the trust failed when another program had the file open at that
  moment. The temporary file now goes again, and the replace is the one of `orchestrator/utils/atomic.py`, tried again
  for a moment on Windows (`orchestrator/utils/ssh_trust.py` `save_host_keys`).
- `2026-10-17 15:50 UTC` · `v3.1.0` **A deploy keeps waiting while the board's SSH server starts again**: after the network dropped, the deploy waits
  for the board (N5). When the board answered again but its SSH server was still starting, the connection opened and
  dropped (a reset, an abort, a broken pipe or EOF in the key exchange); none of these had a reason code, so the deploy
  gave up at once instead of waiting on. While it waits, such a drop now means "not back yet" and the wait goes on
  (`orchestrator/remote/reasons.py`, `reach_code(..., while_waiting=True)`). The deploy's first contact also uses the
  rule every other path uses: a connection error that is none of the four codes means the board does not answer
  (`device_host_down`, recorded for Mojo) instead of an empty code.
- `2026-10-17 15:47 UTC` · `v3.1.0` **The language chosen at the first start applies at once**: the first-start dialog ran with the window's texts in
  English, and choosing German left them English (also Qt's own buttons) until the next start. The window now
  switches to the chosen language before it opens (`orchestrator/gui/app.py`).
- `2026-10-22 13:47 UTC` · `v3.1.0` **Dependabot no longer proposes another Ubuntu release for the GPU template**: `targets/_template/Dockerfile.gpu`
  builds on the Ubuntu release its CUDA redist archives and the build-base catalogue are pinned to (decision D6),
  so a bump to 25.10 broke the tests. `.github/dependabot.yml` ignores Ubuntu release changes (major and minor);
  a test keeps the rule.
- `2026-10-22 13:45 UTC` · `v3.1.0` **The nightly retrieval evaluation runs again**: the workflow `.github/workflows/retrieval-eval.yml` started the
  framework on a GitHub runner, which has no system keyring, without saying how the credential vault is kept, so the
  framework refused to start (exit code 5) every night. The job now sets `LLM_SECRET_STORAGE=ephemeral` (memory
  only; the evaluation needs no credentials), and a test fails when a workflow step starts the framework without it.
- `2026-10-17 01:49 UTC` · `v3.1.0` **A board whose home folder has a long path can be deployed to**: the device runtime refused a board user's home
  folder longer than 200 characters (and its staging folder and models below 400), so a home on a deep mount point
  stopped the deployment with "not a plain absolute path". The characters are checked as before; the length is now
  only a sanity bound far below the system limit (1024 characters for a folder, 1536 for a file in it, one place in
  `runtime/device/launcher.py`). The device tests also pass under a long temporary folder (as on the Windows
  runner).
- `2026-10-17 01:49 UTC` · `v3.1.0` **A damaged store of pinned author keys is copied once, not twice**: an install reads the store twice (for its
  summary, then to pin the key), and the second copy of the same damage was made again when that read fell into the
  next second, because the copy was named by the time alone. An identical copy is now kept once, and a different
  damage in the same second gets its own name instead of replacing a kept copy.
- `2026-10-16 21:52 UTC` · `v3.1.0` **Revoking an MCP token in the GUI also removes its standing approvals, and a caller's new own section keeps the
  tools asked in the framework only**: the GUI's Revoke deleted the token but left its standing approvals (grants of
  `mcp:NAME`) in the permissions file, listed until revoked one by one (they no longer applied); the token, its
  permissions and its standing approvals now go in one core function shared with `llm-cli mcp token revoke`.
  `llm-cli tools permissions --caller ditto|mcp` built a caller's new section without the shared list of tools whose
  questions are put to you in the framework only, so those questions could reach the AI client's own dialog again for
  that caller; the new section now starts from that list too, as `--confirm-in-framework` did.
- `2026-10-16 23:31 UTC` · `v3.1.0` **The list of tools asked in the framework only is no longer dropped by a re-run, a copy or a token's first own
  permissions**: running `llm-cli tools permissions --caller ditto|mcp` again for a caller that already had permissions
  of its own rebuilt its section without that list; a token made as a copy of Ditto's or the local MCP clients'
  permissions (`llm-cli mcp token add --policy-from`, or Add... in the GUI) got none; and a new token, which follows
  the shared list, lost it at its first `tools permissions --token NAME` (or Permissions... in the GUI), which started
  from an empty list. Each time, the questions about those tools could reach the AI client's own dialog again. The
  permissions shown and copied for a caller now carry the list that applies to it (`ToolRegistry.policy`).
- `2026-10-16 23:47 UTC` · `v3.1.0` **The token list speaks the window's language, and "Start server" says why it cannot start**: the section "MCP
  tokens (one per client)" in Security > AI App Connections (MCP)... and in Tools > Tool Permissions (Ditto / MCP)...
  was English only (title, note, columns, buttons, the questions when adding and rotating); it is English and German
  now, and Rotate and the question about a linked token are plain text with "No" as the default. An installation path
  that PYTHONPATH cannot hold made "Start server" fail without any message; the window now says why, and nothing is
  started.
- `2026-10-16 22:46 UTC` · `v3.1.0` **Community Hub and knowledge storage: installs in the background, the pull request question, a Qdrant server**
  (W1' review): installing a pack (Install, Import file...) moved it into place on the GUI thread after your "Yes",
  which for a knowledge pack meant a snapshot of the knowledge base and the import of every page with the window
  frozen; it now runs in the background, and the status line names the snapshot taken first, as `llm-cli zoo install`
  does. **Open pull request** in the export window handed the pack to a public pull request at once; it now asks the
  question of `llm-cli zoo export --pr` first ("Submit this pack to the public community repository?", "No" is the
  default). With a Qdrant server set (`qdrant_url`), `llm-cli knowledge storage` and **Tools > Knowledge
  Snapshots...** named the local storage and offered to convert it, which opened the server and converted nothing;
  both now name the server, and the conversion is refused while it is set. A passphrase typed into **Import file...**
  or the export window no longer stays in the hidden window after Cancel or Close.
- `2026-10-16 01:03 UTC` · `v3.1.0` **A build no longer replaces an earlier build of the same name**: in 3.0.0 a completed build moved its files into
  the folder `<target>/<model>/<quantization>` and replaced the files of an earlier build there (for example one for
  another board), so a finished golden artifact was lost without being asked. A later build now goes next to it
  (`Q4_K_M-2`, with its own ZIP); the earlier build stays whole.
- `2026-10-15 17:14 UTC` · `v3.1.0` **The self-healing "Docker cleanup" deletes nothing any more** (released in 3.0.0): approving the
  proposal for a full Docker disk (`docker_prune`, in the GUI dialog, at the CLI prompt or through `resolve_healing`)
  removed the framework's dangling images without showing them and cleared the whole build cache of the Docker
  daemon, other projects' too. It is now a manual step: the proposal points to the framework's list of its build
  images (the dialog's **Free Docker space...**, **Tools > Framework Build Images...**, `llm-cli doctor --fix --tier
  2`), which deletes only the images you tick and confirm, and an approval is refused before anything is asked. No code of the framework clears Docker's build cache any more.
- `2026-10-12 18:37 UTC` · `v3.1.0` **`llm-cli doctor --fix --tier 2` no longer deletes without a list** (released in 3.0.0): it cleared the
  whole build cache of the Docker daemon, other projects' too, and deleted the framework's dangling images without
  showing them. The build cache is no longer touched (it cannot be limited to the framework). Tier 2 now lists every
  build image of the framework (without a name, named `llm-framework/<target>:last-build`, runtime builders), each with
  its name, image id, size and what it is, nothing picked, and deletes exactly the ones you pick, by image id or name
  and without a prune, only after your yes at a terminal (the default answer is no). Without a terminal
  and with `--json` it only lists them; the deletion is audited first and refused when the list changed in between,
  and an image that got a name meanwhile (a build of another framework process) is kept. No tool, resource or prompt
  reaches it, so an AI app or Ditto can neither run it nor get it under a delegation. The disk findings say what tier
  2 lists instead of promising a cleanup.
- `2026-10-12 10:42 UTC` · `v3.1.0` **A repair is named however the call ends** (finding of a real Claude Code 2.1.296 run over stdio, protocol
  2026-07-28): a declared alias the call used (`quant` read as `quantization`) was recorded in the audit log, but a
  call refused before or instead of the question (too little disk space found by the look-up, a limit, an invalid
  value, a denied permission, a "no", a question nobody answered in time, the repeat guard) told the client nothing
  about it, so the model never learned the right argument name. Every refusal and error after a repair now carries
  the same notes as a successful result: at the end of the text ("Notes: ...") and, over MCP, in the structured
  error (`{"error": {"code", "field", "notes"}}`), and on Ditto's in-process path. A
  refusal of the normalizer after an alias (an invalid value, an unknown argument next to it) records the alias in
  the audit log too. A registry-wide test runs every tool that declares aliases through every kind of refusal on
  both paths. The repair a tool's look-up makes (`download_hf_file` with a file name in other letter case) is a
  repair like the others: over MCP its note was lost even from a successful result (the look-up runs before the
  question with a context of its own), a refusal after it (too little disk space) never named it, and the audit log
  did not record it; now it is named in the result and in every refusal after it on every path and recorded with
  kind and field only. A pending approval's job that ends declined or refused names the call's repairs in
  `get_job_status` (`error.notes`), as its result's notes do.
- `2026-10-12 09:16 UTC` · `v3.1.0` **The larger disk reserve of a standing approval is checked under the ledger's lock** for `start_build`,
  `start_recipe_build`, `download_hf_file` and `add_pack_from_index`: the reservation is taken with the 20 GiB /
  10 % reserve inside the reservation ledger every framework process shares, so a reservation another process took
  between the question and the start is counted (before, only a snapshot at question time). `add_pack_from_index`
  now takes a ledger reservation at all and counts other calls' reservations before the question.
- `2026-10-12 09:39 UTC` · `v3.1.0` **The build question lists every base image of the target**: before, a build on a target that is not shipped
  showed only the first `FROM` of its top-level Dockerfile, so a vendor image pulled by a later stage (`COPY
  --from`, `RUN --mount=...,from=`) or by another Dockerfile was never shown, yet a confirmed build remembered it as
  confirmed for the build standing approval. Every image of every Dockerfile is now shown one by one (registry,
  digest, official or not), also for a shipped target that pulls an image outside the Docker Official Images.
- `2026-10-12 09:16 UTC` · `v3.1.0` **The GitHub CLI and git of the pull-request handoff never read stdin** (`stdin=DEVNULL`, G25): over stdio the
  MCP server's stdin is the protocol stream.
- `2026-10-12 09:20 UTC` · `v3.1.0` **The module wizard's AI import and the AI settings' model lists hand their results to the GUI through the one
  worker relay**: the wizard no longer emits from a plain thread on an unparented `WizardSignals` object it created
  (a closed wizard could take it along), and the AI settings' own relay is folded into `WorkerRelay`.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Deep Ingest Stop texts** (wizard button, tooltip and the `crawl.stopping` message in English and German) say
  that Stop also abandons a page that is still arriving, instead of "after the current page".
- `2026-10-12 09:20 UTC` · `v3.1.0` **A damaged `authors.json` no longer loses the author keys pinned on first use**: it is kept as
  `authors.json.bad`, the install summary warns that the key could not be compared, and no key is pinned (the file
  is never overwritten) until it is repaired or removed.
- `2026-10-12 07:15 UTC` · `v3.1.0` **Digest-pinned images in a deployment package start on an air-gapped board**: an image pulled by its digest has
  no tag, so it was saved without a name, came back as `<none>` after `docker load`, and `deploy.sh` could not start
  it by its digest reference without a registry. It is now packed under `<repository>:lcf-<12 hex of the digest>`
  and started by that name (an image built here keeps its own tag), and `deploy.sh` starts every packed image with
  `--pull never`, so a board where an image is missing stops instead of pulling one from a registry.
- `2026-10-12 03:49 UTC` · `v3.1.0` **Hugging Face look-ups no longer hide failures**: the model manager behind the GUI's Hugging Face browser returned
  an empty search result, an empty file list or a "not restrictive" licence when Hugging Face could not be reached;
  it now reports the error. A licence counts as permissive only on a fixed allowlist: `other`, custom, list-valued
  and unknown licences are shown as unknown, and the browser asks before downloading such a model. A file the
  browser downloads comes from the commit it resolved first, not from a branch that may move meanwhile.
- `2026-10-11 23:38 UTC` · `v3.1.0` MCP questions of the 2026-07-28 protocol are kept per caller and session (one client's answer no longer closes
  another client's identical question), an unanswered one is recorded as `unanswered` by a timer also when no
  further request arrives, and the ones still open when a session ends are recorded as `client_disconnected`; the
  permission check of a long-poll no longer reads the policy file on the server's event loop; every refusal with
  the reason `failed` now carries a next step, and the build service's input refusals carry their own reason code;
  an MCP confirmation that failed or got no answer in time is recorded with a reason code (`failed`,
  `needs_person`) and its refusal names a next step.
- `2026-10-12 00:42 UTC` · `v3.1.0` Two-phase confirmation, the same on both paths: an MCP question too long for a form is recorded with reason
  `limit_reached` and answer `unavailable` and names a next step, as in Ditto's windows; a question that a looked-up
  fact made necessary is recorded with the decision `ask` (it said `allow`); `resolve_healing` decides nothing
  without the facts of its question, and the first line of its question names the build, not only its id; a local
  model or dataset an AI named that vanished before the build is named by its label in the refusal, never by its
  real path.
- `2026-10-12 00:54 UTC` · `v3.1.0` Limits, the same on both paths: Ditto's early stop sees which field an input error is about (the registry dropped
  it, so a model that fixed one field after another was stopped and its correct call was not run); a refusal of the
  question limits (after a "no", a paused tool, too many questions) is no failed call on Ditto's path either (it
  turned into "Stop retrying" there while an MCP client kept getting the plain refusal); a start that was refused, for
  example by a full queue, no longer uses up one of the 20 builds a day; after the stop note a model that keeps
  calling tools gets at most two more turns instead of the rest of its budget.
- `2026-10-11 23:52 UTC` · `v3.1.0` Module wizard: a base image Ditto proposed was replaced by `debian:bookworm-slim` or `ubuntu:22.04` when its name
  merely contained "debian" or "ubuntu" (for example a vendor image on `nvcr.io`), so another image than the proposed
  one would have been built. The proposed image is now kept as it is and shown with its registry, and the messages
  with the AI's text (also Ditto's errors and refusals) are shown as plain text instead of rich text.
- `2026-10-11 23:38 UTC` · `v3.1.0` MCP server: on protocol 2026-07-28 it advertised change notifications for tools, prompts and resources and
  resource subscriptions, but never sent one. It now advertises them only together with the events it publishes,
  and without events it is built with subscriptions turned off.
- `2026-10-11 19:07 UTC` · `v3.1.0` MCP server: a client that disconnects no longer leaves its builds running with nobody to clean up. The builds
  and jobs its session started are cancelled, each with an audit entry ("client disconnected"), the server waits
  up to 30 seconds for their containers to stop, and `llm-cli mcp serve` then shuts the framework down. A SIGTERM
  from the client (how clients end a stdio server that has not exited after they closed its input) no longer ends
  the process before this cleanup.
- `2026-10-11 02:01 UTC` · `v3.1.0` Secrets store: a store of an earlier version that cannot be decrypted is reported by `llm-cli doctor`
  instead of being merged unreadable into the per-user store.
- `2026-10-11 01:34 UTC` · `v3.1.0` Reading or storing a secret no longer fails in a container whose user has no name (no `USER` variable and
  no passwd entry).
- `2026-10-11 01:34 UTC` · `v3.1.0` On Windows, saving a secret no longer fails when another process or a virus scanner has the store open for
  a moment.
- `2026-10-16 05:55 UTC` · `v3.1.0` On Windows, a build of a local model lands in the output folder again (released in 3.0.0): the build folder was
  named after the model's part behind the last `/`, which for a Windows path such as `C:\models\my-model` is the
  whole path, so the build went into the model's own folder (`C:\models\my-model\<quantization>`) and no listing
  found it. The folder is named after the last part at `/` or `\` on every system.
- `2026-10-11 01:44 UTC` · `v3.1.0` `llm-cli secrets set` says where the secret went (the encrypted vault, or memory only with `ephemeral`)
  instead of always "Keyring". The GUI names the encrypted credential vault as well (the secret dialog, the API key
  field and its error message in the AI settings, the token check box of the Hugging Face browser).
- `2026-10-11 01:30 UTC` · `v3.1.0` The CLI and the CLI guides no longer tell you to put the GitHub token on the command line, where the shell
  history keeps it (that form did not work either). `llm-cli secrets set <name>` asks for the value with a
  hidden prompt.
- `2026-10-11 14:39 UTC` · `v3.1.0` The Deep Ingest dialog opens with the settings `crawler_max_depth`, `crawler_download_pdfs` and
  `crawler_rate_limit` (depth 0 and delays below a second possible, larger values kept); before, its fixed values
  (2, PDFs on, 1 s) always overrode them.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli --help` and the CLI's description named version 2.4.0; every version string now comes from the
  package version.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli build status` lists builds that the GUI, the MCP server or another CLI call started: every build engine
  writes one record per build into `<cache_dir>/build_records/` (status, stage, progress, the error redacted), and
  a build whose program ended before it finished is shown as interrupted. The command needs neither the credential
  vault nor Docker; `--all` lists every kept build instead of the 20 newest. On Linux and macOS the records are
  readable only by the user who built (folder 0700, files 0600). A record names the build's outcome before its build
  slot is free, so whoever sees the build ended reads the outcome there, never the stage before it.
- `2026-10-11 13:50 UTC` · `v3.1.0` Ctrl+C in `llm-cli build start` cancels the build through the build service: its container is stopped, the CLI
  waits until the build has stopped (also when it was still being handed to the build engine), says so and exits
  with code 130. Before, the build and its container kept running.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli scan --output FILE` reaches the hardware probe (`hardware_probe.sh --output`,
  `hardware_probe.ps1 -OutputFile`), which always wrote `target_hardware_config.txt` into the current folder. On
  Windows without administrator rights the CLI waits for the probe's elevated restart instead of reporting at once
  that no file was written.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli module create` writes into the configured targets folder (`targets_dir`, relative to the installation)
  instead of `targets/` in the current folder; its next steps name `modules/build.sh`, the script builds run,
  instead of the legacy `config_module.sh`.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli config show` prints the effective settings (`config.yml`, a `-c` file, `LLM_FRAMEWORK_*` variables,
  defaults), each with its source and with credentials redacted, instead of the CLI's built-in defaults.
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli config repos --add` stores the `{url: ...}` entry that the build engine passes on as
  `<NAME>_REPO_OVERRIDE`; plain URLs stored by earlier versions are passed on as well. The name comes from the
  whole entry name (`llama.cpp` and `llama_cpp` both give `LLAMA_CPP_REPO_OVERRIDE`, the name the target scripts
  read; `llama.cpp` gave `CPP_REPO_OVERRIDE`). `--add` and `--remove` exit with code 1 when `config.yml` cannot
  be saved, instead of reporting success; `--add` refuses a name without any ASCII letter or digit (exit code 2).
- `2026-10-11 16:38 UTC` · `v3.1.0` A settings file given with `-c` that cannot be read no longer drops the `LLM_FRAMEWORK_*` variables as well: it
  is named on stderr and ignored, and the other settings apply.
- `2026-10-11 16:42 UTC` · `v3.1.0` The GUI's hardware scan of this PC (**Scan / Import...**) writes its result into `<cache_dir>/probes/` instead of
  the GUI's working folder, and the module wizard's *Auto-fill from Probe Result* reads it there.
- `2026-10-11 23:49 UTC` · `v3.1.0` The GUI's SSH scan of a board (**Scan / Import...**) failed on boards that mount `/tmp` with `noexec`: it copied
  `hardware_probe.sh` there and ran it. It now sends the probe over the SSH channel like `llm-cli scan --device`
  (the Python probe with Python 3.8 or newer, else the shell probe), writes nothing on the board, and keeps the
  profile under the board's ID.
- `2026-10-12 00:25 UTC` · `v3.1.0` Deploying a model package to a board failed where `/tmp` is mounted `noexec` (the package is unpacked there and
  `deploy.sh` was executed from it) and on boards without bash (the script started with `#!/bin/bash`). `deploy.sh`
  is now a plain POSIX `sh` script and is run with `sh deploy.sh`.
- `2026-10-11 16:55 UTC` · `v3.1.0` Deployment from the GUI writes the package into the configured output folder (`output_dir`, relative to the
  installation) instead of `output/` in the working folder.
- `2026-10-11 16:50 UTC` · `v3.1.0` The AI settings dialog warns when the settings could not be saved to `config.yml` (they apply until the program
  ends); before, only the log said so.
- `2026-10-11 16:55 UTC` · `v3.1.0` Windows: the uninstaller (`scripts/Uninstall-LLM-Cross-Compiler-Framework.bat`) finds the installation. `install.bat`
  now writes the marker with the installation folder that the uninstaller reads, next to `install.bat`, where the
  uninstaller looks for it; before, no installer wrote it and the uninstaller always reported that nothing was
  installed. When PowerShell reports no script path (the PowerShell part of `install.bat` runs through
  `Invoke-Expression`), `install.bat` uses the current folder, which its batch part has set to its own. The start script
  `scripts/start-llm_cross_compiler_framework.bat` also works from `scripts\` (it looked for `orchestrator\main.py`
  and `.venv` there).
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli targets list` shows each target's id (the value for `--target`), name, boards and formats from its
  capabilities instead of placeholders; `llm-cli targets validate` checks the capabilities block against the
  schema and prints every error (exit code 1).
- `2026-10-11 13:50 UTC` · `v3.1.0` `llm-cli deploy package`, `secrets set` and `scan` exit with code 1 when they fail (they exited with 0).
- `2026-10-11 13:50 UTC` · `v3.1.0` The help of `llm-cli doctor --tier` names only fixes that exist (tier 1 makes the personal folder private; there
  is no folder fix).
- `2026-10-11 13:50 UTC` · `v3.1.0` A target whose `metadata.id` differs from its folder name builds: the CLI, the build service, the orchestrator
  and the build engine resolve targets through one id -> folder map (before, the orchestrator skipped such a target
  with "Nothing to build"), and `-t` takes the id or the folder name.
- `2026-10-11 13:50 UTC` · `v3.1.0` The setting `max_concurrent_builds` sets the number of build slots (it had no effect; the engine always used 2).
- `2026-10-11 13:31 UTC` · `v3.1.0` Audit log: when several processes (GUI, CLI, MCP servers) wrote the first entries of a new log at the same
  moment, the log could be reported as damaged ("The audit anchor file was missing when entry 2 was written").
  The anchor of a new log is now written before its first entry becomes visible to other processes.
- `2026-10-11 13:46 UTC` · `v3.1.0` The CLI, the GUI and the MCP server no longer create empty `cache/`, `models/` and `output/` folders in the
  installation at every start, also when `LLM_FRAMEWORK_CONFIG_DIR` or `LLM_FRAMEWORK_HOME` point elsewhere; a
  build or a download creates the folders it uses. The repository's `.gitignore` covers `output/`, `cache/`,
  `models/` and `logs/`, so build results and downloads cannot be committed.
- `2026-10-11 13:46 UTC` · `v3.1.0` The language chosen at the first start of the GUI is saved in the effective config folder
  (`LLM_FRAMEWORK_CONFIG_DIR`, the installation's `configs/` if writable, otherwise the per-user folder) instead
  of always in the installation's `configs/`.
- `2026-10-11 15:00 UTC` · `v3.1.0` Saving a setting (for example the first-run language or the AI settings) no longer overwrites a `config.yml`
  that cannot be read (a YAML error, or no `key: value` settings) with only the changed values; the file stays as
  it is and the error is logged.
- `2026-10-11 15:58 UTC` · `v3.1.0` A number in `config.yml` that does not fit its setting (`.inf` for a whole number, or `.inf`/`.nan` for a decimal
  one) is ignored with a warning and the default applies; before, `.inf` for a whole number stopped reading the
  file, so every setting after it was ignored too.
- `2026-10-11 13:46 UTC` · `v3.1.0` Windows: with the framework in `C:\Program Files`, which standard users cannot write to, the settings and the
  data folders `output/`, `cache/` and `models/` are in the per-user folder (`%USERPROFILE%\.llm-framework`).
  The writability check no longer trusts `os.access`, which ignores folder permissions on Windows. The installer
  no longer creates an unused data folder in the public documents folder with a desktop shortcut to it.
- `2026-10-16 05:47 UTC` · `v3.1.0` Windows: a target module made with the module wizard, `llm-cli module create` or `create_target_module`
  (released in 3.0.0) had Windows line endings (CRLF) in its `modules/build.sh`, its other scripts, its Dockerfiles
  and its `target.yml`, so bash stopped in the Linux build container at the first line (`$'\r': command not
  found`). Its scripts, Dockerfiles and `target.yml` are now written with LF on every host. A Windows checkout of the
  repository also keeps LF in every text file (`.gitattributes`: the build container Dockerfiles, Python scripts,
  LICENSE files and git hooks were not covered), except the Windows-only `.bat` and `.ps1` scripts.
- `2026-10-16 05:47 UTC` · `v3.1.0` Windows: the calibration text for the importance matrix (released in 3.0.0) was written with Windows line
  endings, so `llama-imatrix` computed it from other text than on Linux and macOS; it is now written with LF on
  every host.
- `2026-10-11 13:46 UTC` · `v3.1.0` `install.sh` checks the connection over HTTPS to the package index (`pypi.org` or `PIP_INDEX_URL`) instead of
  pinging 8.8.8.8, which many networks block. It loads one small project page, not the whole index, does not show
  credentials contained in `PIP_INDEX_URL`, and stops with a clear message when started with `sh` instead of bash.
  It no longer creates an unused data folder in root's home folder. Running it again removes only files that an
  earlier run copied (listed in `.lcf-installed-files`) and the repository no longer ships; before, its
  `rsync --delete` deleted everything in `/opt` the repository does not ship: targets made with the module wizard
  or `llm-cli module create`, installed community packs, and the builds, cache, models and `configs/config.yml`.
  A list that cannot be made stops it before anything is copied or removed, a stale link is removed itself, never
  the file it points to, and the copy of `install.sh` in `/opt` copies and removes nothing. Installed from a folder
  without version control (an unpacked archive), it skips only the top-level `build/` and `dist/` folders, no longer
  every folder named `build` (among them the framework's own `orchestrator/runtime/build/`). When the Python
  environment cannot be set up (no `venv` module, a pinned package the index does not offer), it stops with a
  message; before, it reported the installation as finished with an empty environment.
- `2026-10-12 14:23 UTC` · `v3.1.0` `make build`, `make up`, `make gui`, `make down` and `Docker Setup/docker-compose.yml` work: the compose file built
  from an `orchestrator/Dockerfile` that never existed, and the Makefile called the old `docker-compose` with it and
  the missing `scripts/setup_linux.sh`. The Makefile uses `docker compose` (v2) and the builder; `make setup` and
  `make test-container` are gone (they needed the missing files; tests run with `make test`), and so are the compose
  services with unpinned third-party images and the Docker socket (socket proxy, ctop, Trivy). `make audit` scans an
  archive of the image with the pinned Trivy version, without the Docker socket. `make clean` no longer deletes the
  data volume, `output/` and `cache/` without asking: it removes only containers that hold nothing of yours outside
  the volume and shows what holds data.
- `2026-10-11 13:46 UTC` · `v3.1.0` Deployment packages take user profiles, voice templates and prompts only from the config folder, never from a
  `config/` folder in the working directory.
- `2026-10-11 14:01 UTC` · `v3.1.0` The Hugging Face model browser can be opened again: **Tools > Hugging Face Model Browser...** (no menu led to it).
  Its licence check no longer freezes the window, and pressing Enter during a search or double-clicking another
  model during a download no longer crashes the GUI.
- `2026-10-11 14:09 UTC` · `v3.1.0` `scripts/sync_ssot.py` uses the real file `configs/detailed_project_sources.yml` (it created a copy named
  `detailed_project.sources.yml` instead) and works from any folder. It lists the differences, and with `--write`
  it changes only those values; comments and layout stay (it rewrote the whole file with `yaml.dump`).
- `2026-10-11 14:09 UTC` · `v3.1.0` The header of `configs/project_sources.yml` says who reads the file (no part of the framework while it runs; the
  two SSOT scripts), and its outdated roadmap section (v2.2 to v2.4) is gone.
- `2026-10-11 14:17 UTC` · `v3.1.0` Generated target modules (module wizard, `llm-cli module create`, `llm-cli module generate-ai`): the template
  `build.sh` follows the Rockchip dispatcher. It uses llama.cpp's `convert_hf_to_gguf.py` and
  `build/bin/llama-quantize`, writes the F16 intermediate into the work folder instead of `/tmp` (a 1 GB tmpfs in
  the sandbox), and stops with an error instead of copying the model unchanged. Its packaging step no longer copies
  a `build/` folder that does not exist, which made every build of a generated module fail at the end.
- `2026-10-11 14:23 UTC` · `v3.1.0` Secret scan with the pre-commit tool: its pre-push stage scans the commits being pushed (`--push`, which now
  reads the pushed commit from `PRE_COMMIT_TO_REF`) like `.githooks/pre-push`, instead of the whole history. The
  pre-commit check (`--staged`) also scans a file that replaced a symlink and files whose names contain a line
  break or start like `0:`, which it skipped before.
- `2026-10-11 20:08 UTC` · `v3.1.0` `hardware_probe.ps1` asked Windows for the wrong CPU features: constant 40 (AVX2) as AVX-512 and 37 (SSE4.1) as
  NEON, so nearly every PC claimed AVX-512 and NEON. It now asks the documented constants (AVX 39, AVX2 40, AVX-512 F
  41, BMI2 60; on ARM NEON 29, dot product 43, i8mm 66, FP16 67, SVE 46, SME 70) and writes `UNKNOWN` where Windows
  cannot tell. It also no longer assigns the read-only `$PID`, which aborted the probe when a Rockchip board was
  attached over USB.
- `2026-10-11 20:08 UTC` · `v3.1.0` `hardware_probe.sh` saw neither the ARM dot product nor FP16 arithmetic, wrote the x86 `f16c` flag as FP16 support
  on ARM, recognised only RK3588 and RK3566 and kept only the first GPU; it now writes the ARM features, the core
  clusters, every SoC of the device tree and all GPUs.
- `2026-10-11 18:30 UTC` · `v3.1.0` **Unanswered, timed-out and cancelled confirmations are audited** (MCP server): a question asked during the call
  (classic protocol) waits at most 5 minutes and is then recorded as `confirmation_timeout`, a question of the
  2026-07-28 protocol that is never answered is recorded as `unanswered` after 15 minutes, and a call the client
  cancels, also while its question is open, is recorded as `cancelled`. Before, these ended without an audit entry,
  and a question could stay open without limit.
- `2026-10-11 18:30 UTC` · `v3.1.0` **A client's cancel reaches a running call at once** (MCP server): the call is recorded as cancelled and the
  running handler is told immediately; what already runs finishes and its end entry follows. Before, the
  cancellation arrived only after the handler had finished, and nothing was recorded.
- `2026-10-11 19:16 UTC` · `v3.1.0` **Unknown arguments are no longer dropped over MCP**: `quant` instead of `quantization` built the target's
  default quantization and reported success, while Ditto's path refused the same call. Both paths now run the same
  normalizer on the raw arguments, MCP clients get the tools' closed input schemas (`additionalProperties: false`)
  instead of open ones, JSON text in a list field is accepted on both paths, and unknown tool names are audited
  (before: on neither path).
- `2026-10-11 22:15 UTC` · `v3.1.0` **The tests no longer touch the real home folder.** A test run had written SSH and Hugging Face files there
  (`~/.ssh`, `~/.cache/huggingface`). Before anything imports the framework, `tests/conftest.py` now points `HOME`,
  `USERPROFILE`, the `XDG_*` folders, `HF_HOME`, `HF_TOKEN_PATH` and the other per-user folder variables into a
  temporary folder (each test gets its own), removes credentials such as `HF_TOKEN` and `SSH_AUTH_SOCK` and the
  desktop session bus from the environment, gives every test a keyring file in its own home instead of the operating
  system's keyring (Secret Service, macOS Keychain, Windows Credential Manager), and fails the run when the real
  home's key, token, keyring or framework folders changed (it compares their listings and never opens a file).
- `2026-10-12 01:44 UTC` · `v3.1.0` **Pending approvals show the two-phase question and run bound to it.** A call that waits for you in the
  framework shows the same question as any other window: the facts the framework looked up, the speaking names of
  its ids, who asks. When you approve it, the facts are looked up again; if a fact the decision depends on changed (a
  new upstream commit, for example; free space alone never counts), you are asked again, otherwise the call runs bound
  to the facts you saw. An MCP
  question between 4,000 and 16,000 characters now becomes a pending approval instead of a refusal, a standing
  approval is matched on the looked-up facts on the MCP path too (a client that could ask is not asked when one covers
  the call), Ditto's scrollable dialog for long questions also offers "do not ask again", and an approved call's
  quotas are checked again before it runs.
- `2026-10-12 04:17 UTC` · `v3.1.0` **Target names that read alike**: a new target (module generator, wizard, `create_target_module`) whose name equals an
  existing target's id or folder ignoring case and separators (`rockchip`, `Rock-Chip` next to `Rockchip`) is refused,
  so it can never capture the name of another target.
- `2026-10-12 04:17 UTC` · `v3.1.0` **A GPU-template module builds the base image it names**: a module on the GPU template with a base image other than
  the default (for example a vendor toolchain image) silently kept the template's Ubuntu base; now both stages start
  from it, and the generator checks that the builder stage starts from the module's base image. Image references
  with a registry port (`registry.example:5000/img@sha256:...`) are accepted.

- `2026-10-12 03:20 UTC` · `v3.1.0` **`start_build` over MCP ignored the optimization level** (always balanced, G26), and **two builds of different
  commits of one model shared a staging folder** (and `a/b__c` and `a__b/c` collided, G38).
- `2026-10-12 03:20 UTC` · `v3.1.0` **A full disk always proposed pruning Docker** (G40): the proposal is now a manual step naming the framework's
  folders on the full disk with their sizes, and pruning Docker is proposed only when Docker's data root is full.
- `2026-10-12 10:35 UTC` · `v3.1.0` **A sandbox benchmark of a model in a read-only folder failed with a generic error**: `run_benchmark` with
  `sandbox=true` made its private link of the checked model only next to the model. It now falls back to a private
  folder in the framework's own cache or state folder on the same file system, else to a copy read from the checked
  open file and hashed again (its sha256 must be the checked one); only when nothing works does it refuse, with the
  reason (`insufficient_resources` or `needs_person`). The private folder is removed when the run ends, also on
  failure and on `cancel_job`, which now also kills the sandbox container, stops a copy that is still being written
  and starts no container after the cancel; a folder a crash left behind is removed by a later run.
- `2026-10-12 10:35 UTC` · `v3.1.0` **Job ends in the audit log**: when recording a finished deploy in the device list failed, `deploy_to_device` wrote
  no end entry although the deploy had happened; the end entry is now written on every way out of the job (the
  result then says that the device list did not record it). `create_deploy_package`, the board runtime jobs
  (`probe_remote_device`, `deploy_device_runtime`, `run_device_benchmark`) and the local runtime jobs
  (`build_local_runtime`, `start_local_runtime`, `run_benchmark`) now write job-end entries too (ok, error with its
  reason code, or cancelled), linked to the call's started entry and naming devices and models by their labels. The
  deploy and runtime tools reach built models through the public `BuildService.artifact_entry` instead of a private
  method.
- `2026-10-16 00:39 UTC` · `v3.1.0` **The catalogue of upstream projects is consistent** (`configs/detailed_project_sources.yml` and
  `configs/project_sources.yml`, shipped in 3.0.0): every size multiplier has one baseline (FP16 = 1.0x, computed from
  the bits per weight) instead of FP32 for some formats and Q8_0 for others, and the example sizes follow from it; the
  tokens-per-second table and the speed-up factors without a source are removed; the Hailo note no longer states "not
  for LLM inference" as a fact but says to check Hailo's current documentation; the old TensorRT-LLM pin v0.10.0 is
  marked as not checked against current releases.
- `2026-10-16 02:19 UTC` · `v3.1.0` **Build progress counts the running build** (released in 3.0.0): `get_build_status` said 0 % for a request with
  one build until the build ended, and named only the request's stage. The percent and the step now include the
  running build's own progress (preparing, image, model, modules, archive); a request that still runs never says
  100 %.

### Security
- `2026-10-23 22:37 UTC` · `v3.1.0` **Every reach-out of offline mode now goes through the locality rule**:
  a Qdrant server (`qdrant_url`) is judged by it, a cloud Qdrant is refused in plain words, and qdrant-client
  connects only to the checked addresses without a proxy and without its own version request; the sign-in
  **Check**, `ditto login --check` and the AI settings' sign-in panel refuse a provider offline mode may not reach
  before any socket opens; the llama.cpp repository override of an image build (`LLAMA_CPP_REPO_OVERRIDE`) and the
  pin-bump check (`scripts/llama_cpp_pin.py`) reach only a mirror in your own network, pinned like the source fetch
  (offline mode builds no target image, so the image built earlier with the same override is used); an international mirror host is refused
  until it is written in its `xn--` form (Python and git's curl convert a few characters differently). A crawl never
  reads an IPv4 link-local address or a cloud metadata service (AWS, Google, Azure, Oracle, OpenStack, Akamai/Linode,
  Alibaba, Scaleway, Tencent, from their documentation; also IPv4-mapped, NAT64 and 6to4 spellings, and a name with
  one such address among others). Online, a custom server labelled local by its address (its prompts go without the
  privacy filter) is reached only at its checked local addresses, so a DNS answer that changes cannot send them to a
  public host; a turn without the privacy filter always gets that pinned client, also when the name's answer changed
  between the turn's check and its connection. The pinned clients leave out only the proxy: an own CA named in
  `SSL_CERT_FILE` or `SSL_CERT_DIR` stays trusted, as with the SDK's own client. A Qdrant server opened online is
  opened again under the rule once offline mode is switched on (a cloud Qdrant is refused then), and a crawl that
  started online reads nothing more once offline mode is switched on.
- `2026-10-23 23:28 UTC` · `v3.1.0` **Hugging Face tokens leave this computer only where Hugging Face needs one, and no library sends one by itself**
  (consolidation chain hf-local). Every look-up, file list and file of a public repository used
  to carry the token stored in the framework (or typed in the browser) to huggingface.co; now none of them does, also
  with a token stored. The token goes only to a gated or private repository, only to huggingface.co: from its
  repository information (`hf_hub.needs_token`: gated or private) or after the Hub answered 401/403 to a request
  without it, then one request with it (`hf_hub.tokenless_first`, `HubFetcher(token_needed=...)`), for the Builder's
  staging, the build plan's look-up, the GUI's commit check, the Hugging Face browser, the Take over and every AI
  caller; searches and listings never carry it. The process runs with huggingface_hub's
  `HF_HUB_DISABLE_IMPLICIT_TOKEN` and `HF_HUB_DISABLE_TELEMETRY` on, set when the package `orchestrator` is imported
  and also after a library imported huggingface_hub first (`orchestrator/utils/hf_env.py`; huggingface_hub 1.33 reads
  both once, in `huggingface_hub.constants`): no library sends `HF_TOKEN` or the Hugging Face home folder's token file
  by itself, and huggingface_hub's daily agent-harnesses registry request to the host in `HF_ENDPOINT` stops (its user
  agent asks `detect_agent()` only while telemetry is on). The knowledge base's fastembed models no longer come
  through fastembed's own download with huggingface_hub's defaults: the framework fetches them through its verified
  fetcher into fastembed's cache, without any token and only from huggingface.co (`hf_hub.fetch_snapshot`, handed to
  the embedders by the Core), and fastembed loads that folder without contacting anybody; in offline mode only a copy
  that is there. Regression tests: `tests/test_hf_tokens.py` (`HF_ENDPOINT` on another host with `HF_TOKEN` set: no
  request carries a token anywhere but huggingface.co; a public file without an Authorization header; the fastembed
  path without a token; offline mode without a socket; the agent-harnesses request), `tests/test_hf_online.py`.
- `2026-10-23 09:15 UTC` · `v3.1.0` **`install.sh` installs Docker only with a checksum**: when Docker was missing, the
  installer downloaded `get.docker.com` and ran it as root without any check. Now Docker comes only from Docker's
  official apt repository on Debian, Ubuntu and Raspberry Pi OS (32-bit gets Debian's armhf packages, as Docker's guide
  says from Engine 29 on). Systems built on Ubuntu or Debian (`ID_LIKE`: Linux Mint, Pop!_OS, LMDE and the like), which
  `get.docker.com` served as well, get the packages of the release they are built on, as before (`UBUNTU_CODENAME`;
  `DEBIAN_CODENAME` or `/etc/debian_version`, which also gives Debian testing its codename). The signing key is read
  into a throwaway keyring and trusted only when the download holds exactly one key whose primary fingerprint is the one
  Docker's install guide publishes (`9DC8 5822 9FC7 DD38 854A E2D8 8D81 803C 0EBF CD88`, pinned in the script with its
  source); apt then checks every package against the signed package lists. Nothing is written before the check, and the
  check starts no gpg-agent that would outlive the installer. An apt source for Docker that is already there is kept as
  it is; a commented-out or `Enabled: no` one (as a release upgrade of Ubuntu leaves it) does not count. A system
  without a package manager the installer uses (the other families: see Changed), ARMv6 (Raspberry Pi 1, Zero), a key
  that does not match or cannot be downloaded, and a failing apt stop in plain words with Docker's manual install link;
  a new apt source that breaks `apt-get update` is taken back. No downloaded script runs any more. Tests run the
  installer in a sandbox with fake curl, apt-get, dpkg and uname and a real gpg key made for the test; `install.sh` is
  ShellCheck-clean (the two findings of the base are fixed too).
- `2026-10-23 09:15 UTC` · `v3.1.0` **The installers no longer download pip without a checksum**: `install.sh` and `install.bat` ran
  `pip install --upgrade pip` before the hash-checked install, which fetched the newest pip from the package index
  unchecked (on Windows as Administrator). The virtual environment now keeps the pip that comes with Python, which
  is enough for `--require-hashes --no-deps`; the installer test holds every pip call to the hash-pinned export.
  `install.bat` downloads nothing else unchecked (winget checks the Python installer against its manifest's SHA256).
- `2026-10-23 09:33 UTC` · `v3.1.0` **Loose knowledge files are no longer imported without the pack checks**: every `.json`
  file in `community/knowledge/` and every `knowledge.json` in a folder without the pack's provenance was imported
  into the knowledge base at each start, with no manifest, signature, quarantine or validator. Only installed packs
  are imported now, and only while their files match what was installed; a loose file waits until the person sorts it
  through the checks of an installed pack. A pack's page can no longer set the fields the import sets itself
  (`origin_pack`, `origin_sha256`, `topic`, `target`), and a topic or target reaches an AI client only as a plain name.
- `2026-10-23 09:15 UTC` · `v3.1.0` **A restarted local model server's new key never goes to its old port** (chain port-runtime, from the review of the
  managed llama-server): every start gives the server a new port and a new key. `LLMClient` resolved the target
  (with the URL) and then built the adapter with a credential that read the server's state again, so a restart in
  between paired the old URL with the new key and sent it to whatever listened on the old port by then. The adapter
  now reads URL and key of the local server once, together, and refuses when the URL changed since the target was
  resolved ("the local model server was stopped or restarted; try again", an outage for the fallback chain), so
  nothing is built or sent for the old port (`orchestrator/llm/client.py` `adapter`; the credential resolver takes
  that key, `CredentialResolver.resolve(..., runtime_key=...)`). Regression test: `tests/test_runtime.py`
  `test_a_new_key_never_goes_to_the_port_of_the_previous_server`.
- `2026-10-23 09:12 UTC` · `v3.1.0` **Another program on the local model server's port never receives its key or a prompt** (chain port-runtime,
  from the review of the managed llama-server): `runtime start` chose a free port, started llama-server on it and
  took any answer of `/health` on that port for the server. A program that took the port between the choice and
  llama-server's bind (another process of any user on this computer) was then sent the new key by the key check,
  and the endpoint handed to Ditto pointed at it, so it would also have received the prompts. An answer now counts
  only while llama-server itself listens on the port (its connection table through psutil); otherwise llama-server
  exits at once (it found the port taken), the start stops it and tries another port, and nothing is sent to the
  other program. Where the connection table cannot be read, a server that keeps running for 10 s has bound its
  port and is used as before. Bare metal only: in Docker mode Docker binds the published port itself, and a taken
  port fails the start. Review of port-runtime: `server.json` is written right after the launch and LLMClient in
  every other process (the GUI, the MCP server) reads it, so while the check still ran a chat sent there got the
  other program's port with the new key. The record is now marked (`"port_unconfirmed": true`) until llama-server is
  listed as the port's listener (it binds before it loads the model, so the endpoint is still handed out while the
  model loads), and `read_endpoint` hands a marked record to no one; a start that ended before the check leaves a
  server the next start stops. Regression tests: `tests/test_runtime.py`
  `test_a_program_answering_on_the_chosen_port_never_gets_the_key`,
  `test_an_unreliable_connection_table_does_not_block_the_start`,
  `test_other_processes_get_no_endpoint_before_the_port_is_confirmed`,
  `test_a_server_that_holds_its_port_is_handed_out_while_it_loads`,
  `test_a_start_that_died_before_the_port_was_confirmed_leaves_no_server_behind`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **A provider or model chosen for one command never becomes a saved setting** (port of the kept worktree
  ditto-rewire-verified): `llm-cli ditto ask --provider/--model` and the effort of `ditto eval` were set as ordinary
  runtime values, which `save_user_config` writes, so a settings save during the command (the `update_settings` tool
  you confirm) saved the one-command choice as the AI settings. They are now set with the settings source `cli`,
  which is never saved and which a reload from `config.yml` does not replace (reason `command_line`). A provider other
  than the saved one also drops the saved provider's model, per-task models, server address and sign-in method for
  the question or run (`Core/ai_override.override_values(..., ditto=...)`, shared by the CLI, the module wizard, the
  chat panel's **For this question** and **Ditto > Evaluation...**), so a saved Ollama or custom address never
  receives another provider's requests; a model applies to every task. Regression tests: `tests/test_ditto.py`
  `test_one_command_provider_and_model_are_never_saved`, `test_the_eval_effort_is_never_saved`,
  `tests/test_ditto_models_core.py` `TestOneRunProviderSwitch`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **Model output cannot steer the terminal**: `llm-cli ditto ask` printed the answer, error texts quoting a provider
  or a tool, and tool lines (a made-up tool name, a handler's error) as they came, so escape sequences steered by a
  build log or a web page could rewrite the screen, the window title or the clipboard. Control characters (C0 with
  carriage return, DEL, C1) and format characters (bidi controls, zero-width characters) are removed there and from
  the line of `module generate-ai` that says the AI's base image cannot be pinned; the zero-width joiner inside an
  emoji sequence stays, as in the cleaning of outside text (`utils/untrusted`), and umlauts, CJK and other scripts are
  shown as they are. The `module generate-ai` proposal and its facts show hidden characters as escapes
  (`tools.confirmation.visible`). The self-healing proposal a build shows at the terminal (summary, cause, fix) and
  the AI clients' fix proposals in `llm-cli build status` go through the same cleaning (`cli._printable`); before,
  they only had their markup escaped, and the client proposals lost format characters but kept ESC, C1 and BEL.
  Regression tests: `tests/test_ditto.py`
  `test_ditto_ask_keeps_control_characters_of_the_model_out_of_the_terminal`,
  `test_the_terminal_text_keeps_every_script_and_emoji_as_they_are`,
  `test_generate_ai_keeps_control_characters_of_the_base_image_out_of_the_pin_error` and the tests next to them,
  `tests/test_ai_safety.py` `test_the_proposal_loses_its_control_characters_and_keeps_its_text`,
  `tests/test_client_proposals.py` `test_cli_prints_the_proposal_without_control_characters`.
- `2026-10-23 10:01 UTC` · `v3.1.0` **The AI settings dialog's model list never sends a key to the saved provider's address**: choosing another
  provider before typing its address (a saved Ollama on the local network, then **custom**) listed models at the
  saved provider's server with the other provider's key. The address field now always counts for the list, an empty
  one meaning the provider's own endpoint, also over the provider's own address from `llm-cli ditto login
  --base-url` (which the field shows and the save replaces), so a key typed for a new address never goes to the old
  one. Regression tests: `tests/test_dialogs.py` `test_model_list_never_sends_a_key_to_the_saved_providers_url`,
  `test_model_list_sends_a_typed_key_only_to_the_typed_address`.
- `2026-10-23 03:09 UTC` · `v3.1.0` **The Hugging Face token goes only to huggingface.co, also when `HF_ENDPOINT` names another host** (review of
  chain hf): huggingface_hub sends its API calls to the host in the `HF_ENDPOINT` environment variable (a mirror).
  The commit lookup of the GUI browser's download and the Hub list of **Take over old downloads...** sent the token
  the person typed or stored there, and so did every search and lookup of an AI caller, while the fetcher sends it
  only to huggingface.co. Every Hub API call of `orchestrator/Core/hf_hub.py` (`HubClient`) and of the browser's
  download and Take over (`ModelManager`) now goes through `hf_hub.hub_api`, pinned to huggingface.co. Regression
  tests: `tests/test_hf_gui_download.py` `TestTheTokenGoesOnlyToHuggingFace`.
- `2026-10-23 11:57 UTC` · `v3.1.0` **No Hugging Face call of the framework's own code sends a token to the host in `HF_ENDPOINT` or an implicit
  `HF_TOKEN` any more** (consolidation chain hf-online). Outside `hf_hub` four callers still made their own
  `HfApi()`: the Builder's staging of a Hugging Face model, the build plan's look-up (`hf_lookup.look_up`) and the
  GUI's commit check of an identical build (`BuildService.model_commit`) sent the token stored in the framework to
  the host in `HF_ENDPOINT`, and the Hugging Face browser's search, licence check and file list
  (`ModelManager.search_huggingface_models`, `check_license`, `list_repo_files`) sent the implicit token (`HF_TOKEN`
  or the Hugging Face home folder's token file) there. Every one of them now goes through `hf_hub.hub_api`
  (huggingface.co only; the token the person typed in the browser, else the one stored in the framework, else none),
  and every file list is read by `hf_hub.hub_file` (the Builder's `_hub_files` delegates to it). The browser's search
  and licence check use the stored token where they used the implicit one. A mirror named in `HF_ENDPOINT` is no
  longer used by any of these calls either, as for the browser's downloads since A6; fastembed, the knowledge
  base's embedding library, fetched its models with huggingface_hub's own defaults until its models came through
  the framework's fetcher (the entry "Hugging Face tokens leave this computer only where Hugging Face needs one"). A redirect of an API answer to another host is followed without the token. Regression tests:
  `tests/test_hf_online.py` drives every caller through huggingface_hub's own HTTP client with `HF_ENDPOINT` naming
  another host and `HF_TOKEN` set, and fails on a token sent to that host, on the implicit token, on a token that
  follows a redirect to another host and on an `HfApi` made outside `hf_hub`.
- `2026-10-22 15:49 UTC` · `v3.1.0` **No other account's home folder or name reaches an AI through a file URL or a space** (D0; default of
  2026-10-17). The path labels for AIs (`security.paths.label_paths`, also inside `device_text`) left the path of a
  `file:///` URL as it was when it named another account's home folder (`file:///home/<name>/...`,
  `file:///C:/Users/<name>/...`, `file://localhost/...`, `file://server/Users/<name>`); its path is now labelled like
  any other (the file name, a known folder's label, "a home folder"), and the URL keeps its `file://`; so does a
  version-control file URL as pip and uv write it (`git+file:///home/<name>/pkg`, also `svn+`, `hg+`, `bzr+`), which
  keeps its scheme. An account name
  with a space was cut at the space ("a home folder Doe"): this computer's own account name is now taken whole after
  any root, and after another account's Windows home folder the following words that start with a capital letter or
  a digit belong to the name (a POSIX account name has no space, so `/home/pi Failed` keeps its next word).
- `2026-10-17 16:42 UTC` · `v3.1.0` **The GUI tool hides this computer's home folder in every spelling**: a form value an AI reads through the `gui`
  tool (Ditto or an AI app) showed the home folder as `~` only when it was written exactly as `Path.home()` gives it.
  Named by HOME or USERPROFILE (the MSYS form `/c/Users/<name>`), with the other separator, in another case
  (`c:/users/<name>`) or with doubled backslashes as Python quotes a path, it reached the AI with the account name.
  `tools_gui._no_home` now uses the shared `security.paths.shorten_home` (the one the runtime and deploy tools use)
  before the pattern for other accounts' home folders. The problem report (`utils/telemetry.py`, the GitHub issue
  link) replaced only `os.path.expanduser("~")` letter by letter; it now replaces every spelling through the same
  `security.paths` functions and keeps its `~USER` marker.
- `2026-10-17 15:44 UTC` · `v3.1.0` **Every place takes the same SSH user names**: the deploy (`llm-cli deploy run`, **Deploy to Target** in the
  Deployment tab) and `llm-cli deploy devices add` checked the user name without `re.ASCII`, so Python's case folding
  let a long s (`ſ`) or the Kelvin sign pass as `s` and `k`, and the deploy's `match()` also let a trailing line break
  through. Such a deploy ran, and the board's trusted record then refused the same name without a word, so AI tools
  could not name the board. One check now serves every place (`orchestrator/remote/address.py`, `valid_user`: ASCII
  only, the whole name, root only where it is allowed): the deploy, adding a board, the Deployment tab, the
  trusted-board records, the deploy settings, the systemd unit and the account names an AI never reads
  (`device_text`). Adding a board no longer loads the build engine and the Docker SDK for this check. The board scan
  (`llm-cli scan --device`, **Remote Scan via SSH...** in the Builder tab) checks the name the same way before the
  board is contacted, with the refusal in the person's language; before, such a name reached the board's login.
- `2026-10-17 18:19 UTC` · `v3.1.0` **The AI settings dialog refuses a server address with a user name or password in it**, as sign-in and
  `llmcf ditto login` already did (the same address rule from `AISettingsChange`): before, such an address (or one
  with a space or a backslash, which parsers can read as two different hosts) was saved to `config.yml` as typed.
- `2026-10-17 15:51 UTC` · `v3.1.0` **A community recipe built from the GUI is checked when it is built, as over MCP**: the Community Hub's **Build**
  button and the Builder tab's **Start Build** go through `BuildService.installed_recipe` and
  `BuildService.start_recipe`, the path `start_recipe_build` uses. A recipe the community index revoked after the
  Hub's list was shown, or one that can no longer be read, is refused at the click and again at Start Build; before,
  only the Build button the list had disabled stood in the way, and the GUI parsed `recipe.yml` itself. A build that
  keeps every value of the recipe now pins its calibration dataset: a file other than the one the recipe's sha256
  names is refused, and the build engine checks the copy it uses. A recipe that changed since it filled the form is
  refused too. Changing a value of the recipe in the form still builds your own values at the recipe's commit,
  after the same revocation check; so does a calibration dataset for a recipe that names none, or none for a recipe
  that names one, as before.
- `2026-10-17 16:54 UTC` · `v3.1.0` **Text hidden from a reader never reaches the knowledge base** (recon P1): text that a web page hides from the person
  reading it (inline `display:none` or `visibility:hidden`, a font size or opacity near zero, off-screen or clipped
  boxes, text in its own background colour, the `hidden` attribute, `aria-hidden="true"`, `<template>`, `<noscript>`,
  and a CDATA section, which the converter even turned into page text) reached the knowledge base unchanged and with
  it any instruction for an AI it carried. Deep Ingest now drops those
  elements before it reads a page's text and links (one rule, `hidden_kind` in `rag/html_text.py`, which the
  crawler's boilerplate step uses, so a link a reader cannot see is not followed either); the inactive panel of a tab
  widget stays. A page is read the way a browser reads it: the inline style with `!important`, CSS comments and
  escapes, transparent text (not gradient text), `scale(0)`, `max-height: 0`, large negative margins and
  translations, `filter: opacity(0)` and `content-visibility: hidden`; the fallback text of `<iframe>`, `<canvas>`,
  `<video>` and `<audio>`, `<noembed>`, `<noframes>`, `<datalist>`, `<rp>`, a closed `<dialog>` and a second
  `<title>`; a hiding element written as a self-closing tag (`<div hidden/>`) holds what follows it, and of an
  attribute written twice the first counts. Every outside text is then stored already cleaned the way a model's view
  of it is (NFKC, invisible and tag characters and HTML comments removed; `utils/untrusted.clean_untrusted`, the
  existing cleaning, now also reporting what it removed), not only cleaned when it is shown: crawled pages and PDFs
  (`RAGManager.ingest_page`), and every knowledge pack page, whose HTML is read like a crawled page or, inside
  Markdown, loses its hidden elements (code spans and code blocks stay; where a CommonMark rendering of the result
  still hides text, the visible text of that rendering is stored instead). A `<!--` that nothing closes in text
  already extracted loses only those characters, not the rest of the page. How much was left out, by kind, is the
  page's new provenance field `hidden_removed`, which only the framework writes: **Tools > Knowledge Sources...** and
  `llm-cli knowledge sources` show it in the new column "Hidden text left out"; it never reaches an AI and never goes
  into an exported pack. The
  framework's own documents are stored as written. Fixture pages that each hide one payload
  (`evals/retrieval/carriers/`) run through the crawler and the knowledge base in the tests and as their own group in
  the nightly retrieval evaluation (`llm-cli ditto eval --kind retrieval --cases evals/retrieval/carriers.yml`), which
  fails when a payload reaches the stored excerpts; the evaluation now indexes its corpus as outside text too.
  Pages stored before keep their excerpts until they are ingested again.
- `2026-10-22 21:55 UTC` · `v3.1.0` **A pull request can no longer rewrite the community repository's required check**: the check workflow template
  `scripts/community_repo/validate-contribution.yml` ran on `pull_request`, so a pull request from a fork ran its own
  edited copy: it could make the check pass and add a bad pack, or change `.github/`, `index.json`, `packs/` or a
  README, which the check never looked at (it listed only `contributions/`). The maintainer actions refused such a
  pull request, but a merge on the GitHub web page was not stopped. The check now runs on `pull_request_target`
  (opened, synchronize, reopened; pull requests into `main`), so the copy on `main` always checks, with
  `contents: read` only, no secret, no cache and `persist-credentials: false` on its one checkout, the framework's.
  The pull request's head commit is data only and never checked out (a checkout of it under `pull_request_target` is
  the known dangerous pattern, and actions/checkout prints its subject, where a carriage return would start a
  workflow command): after the framework is installed, `main` and the head commit are fetched by its id, quietly and
  without credentials, into a repository without a working tree, nothing of it is run, sourced, installed or
  imported, git alone reads it, and no value of the pull request (title, branch, body, commit messages, file names) is
  written into a `run:` script; it comes through `env`. git computes the changes between `main` and the head
  (`--raw -z --no-renames`, from their one merge base, as GitHub merges them; a pull request with no or more than one
  merge base fails, since GitHub's merge would then combine bases the check does not see, so a history that merges
  two lines of `main` again could undo a publication unseen). A file name with a control character, a symbolic link
  (a link named `x.zip` can no longer make the check read another file), an executable file or a submodule fails for
  everyone. Anyone but the owner, a member or a collaborator (`author_association`) may only add
  `contributions/<kind>/<name>.zip`, the paths the maintainer actions review; any other added, changed or deleted
  file fails with its name, the README of a kind folder included (it passed as a notice before). The owner's, a
  member's or a collaborator's other changes are notices, so the maintainer actions' own publication and revocation
  pull requests keep passing. Every added pack is still checked as before (at most 5 MB, `llm-cli zoo verify`), now
  from the blob of the head commit, and what zoo verify prints is never read as a workflow command. The CI's lint job
  also runs actionlint over the template. Tests run the real steps in bash against local git repositories with a stub
  `llm-cli` (including the maintainer actions' publication through the fake GitHub, a commit message with a carriage
  return and a history with two merge bases) and guard the workflow's structure. The community repository's copy is
  changed by its maintainer (the template says how to switch a copy that still runs on `pull_request`, and names the
  setting the repository needs as well: fork pull request workflows only with approval, because a pull request can
  still bring a workflow of its own with a job named `validate`).
- `2026-10-22 17:46 UTC` · `v3.1.0` **Dependencies on the newest versions that fit, with the advisories of 2026-10 fixed**: `uv lock --upgrade` moved
  every dependency to the newest version its range allows (among them pypdf 6.21.2, certifi 2026.10.19, paramiko
  5.1.0, qdrant-client 1.20.0, filelock 4.2.4), and Pillow goes to 13.0.0, which fixes 35 advisories of 12.3.0.
  fastembed (up to 0.9.0) still declares Pillow < 13; the framework uses only its text models and never decodes an
  image with Pillow, so `pyproject.toml` overrides that cap (`[tool.uv] override-dependencies`), and the installers
  and CI install the complete hash-pinned export with `--no-deps` so pip does not resolve it again: `requirements-gui.txt`
  (with the optional extra `gui`), `requirements.txt` (headless) and `requirements-dev.txt`, in the installers, the
  test, headless, lint and security jobs, the nightly retrieval evaluation and the community repository's workflow
  template. A test removes the
  override's reason as soon as fastembed allows Pillow 13 itself. The CI's `astral-sh/setup-uv` goes to v10.3.0
  (Dependabot PR #8). Checked with the full test suite and a real retrieval evaluation (88 % of the cases pass).
  Later the same day: anthropic 1.15.0, openai 3.35.1, fastembed 0.9.0 (it still caps Pillow, so the override
  stays), the build backend uv_build up to 0.13, and the Ubuntu 22.04 base of the GPU template and of the build-base
  catalogue (`configs/llama_runtime.yml`) to its current digest, both together (Dependabot PRs #10 to #12, applied by
  hand: Dependabot moved the template only and leaves the hash-pinned exports to us). Dependabot now opens its pull
  requests against `development`, where the work lands, instead of `main`.
- `2026-10-17 03:07 UTC` · `v3.1.0` **A base image an AI fills into the module wizard is pinned to its digest too**: `llm-cli module generate-ai` and
  the `create_target_module` tool write an AI's base image with the digest its tag points at, and so did the
  wizard for Ditto's own proposal; a base image an AI filled in through the GUI tools (Ditto in the chat or an AI
  app) was saved as a bare tag such as `ubuntu:24.04`. **Finish** now looks the digest up off the GUI thread (the same
  lookup, `ditto_manager.pin_reference`), shows the pinned image and asks first ("No" is the default); the module is
  saved through `DittoManager.save_module` with exactly that image. When the digest cannot be looked up (offline
  mode, no registry), nothing is saved and the window says why and what to do. The field keeps the AI's value and
  its mark.
- `2026-10-17 01:41 UTC` · `v3.1.0` **A source repository URL no longer takes a password or token**: `llm-cli config repos --add` and **File >
  Settings... > Add** stored a URL exactly as typed, so `https://user:password@...`, a token as the user name or a
  parameter such as `?private_token=` ended up in plain text in `config.yml`. Both now refuse such a URL through one
  core check (`settings_view.url_credential` in `add_repo_override`; exit code 2 in the CLI) with a plain reason that
  points to the secrets store (`llm-cli secrets set`, **Security > Secrets...**); a plain account name such as the
  one of an SSH address is no credential. An entry stored with one before still reaches the builds and is shown
  only with the credential replaced by `REDACTED` (the list, `config show`, File > Settings...).
- `2026-10-16 20:29 UTC` · `v3.1.0` **The module wizard saves Ditto's proposal the way `llm-cli module generate-ai` does**: it saved an AI-made module
  through the module generator alone, so DittoManager.save_module's checks were skipped (the refusal of any prebuilt
  `nvidia/cuda` image in an AI proposal, and the AI's reason required for an image that is not a Docker Official
  Image), and it did not pin the proposed base image to its digest. Now the proposal's base image is pinned in the
  analysis worker before you see it (`pin_base_image`, the CLI's function), and the module is saved through
  `DittoManager.save_module` and audited as on the command line; a base image an AI filled into the wizard through the
  GUI tools takes the same path. A prebuilt image you choose yourself stays your explicit opt-in. A rule-based probe
  import after Ditto's proposal now also replaces Ditto's packages, setup commands and quantization logic: they stayed
  in their fields and went into a module saved as yours, unmarked and not audited.
- `2026-10-16 09:39 UTC` · `v3.1.0` **Pairing a board sends only a checked key line** (bandit B601): the command that adds the framework's public key
  to the board's `authorized_keys` is fixed, and its one value, the key line, was shell-quoted. Now the line must also
  be a plain SSH public key (type, key, an optional simple comment); anything else is refused before the command is
  sent.
- `2026-10-16 01:03 UTC` · `v3.1.0` **`get_build_status` and `get_build_log` name finished builds by label, never by host path**: in 3.0.0 the status
  of a build request, and log lines such as "Golden Artifact created", gave AI clients the full path of each finished
  build (with the user name in it). The status now gives `output:<target>/<model>/<quantization>` (or `builds:`,
  `saved:`, a file name elsewhere), and a log line with a path on this computer names the framework's folders by
  label and any other path by its file name (also below `/home/`, `/media/`, `/Users/` and `C:\Users\`, for example a
  local model on a USB disk); your own windows keep the full path.
- `2026-10-15 21:27 UTC` · `v3.1.0` **No deletion without your confirmation in the framework** (WP7): every code path that deletes a built
  model, a knowledge snapshot, a trash entry, a framework image, an old llama.cpp runtime build or a board's runtime
  package takes only the plan you accepted in the GUI or at a terminal, builds it again from what is on disk right before, and deletes nothing when it changed or when the audit
  log cannot record it first. An AI's `delete_artifact` only moves to the trash; emptying the trash and deleting for
  good stay with you. A source sweep lists every place in the code that deletes, with how it is covered; a new one
  fails it until it is decided.
- `2026-10-15 20:45 UTC` · `v3.1.0` **Device passwords no longer belong on the command line** (sixth-round design 4.3): `deploy run`, `scan --device`
  and `device runtime deploy` ask with hidden input when `--password` has no value, and `--password-stdin` reads one
  line from a pipe (refused on a terminal, where the password would be shown while you type). paramiko's loggers are
  held at INFO or higher while a login authenticates, so a password never reaches a log, also at DEBUG.
- `2026-10-15 20:45 UTC` · `v3.1.0` **The Trivy scan no longer gets the Docker socket** (released in 3.0.0): the scanner container had the host's Docker
  socket, which gives root rights on this computer even when mounted read-only. The builder now saves the image to an
  archive in a private folder (0700) of the build, and Trivy reads only that file, read-only, without capabilities and
  with `no-new-privileges`. The log says when the archive is saved and removed again; without room for it on the cache
  disk the scan is skipped with a warning that names the sizes. When Docker refuses the scan, the warning names the
  archive by the label of the cache folder (`cache:...`), never by its path on this computer.
- `2026-10-15 20:45 UTC` · `v3.1.0` **The loopback MCP HTTP listener ignores proxy headers and writes no access log:** uvicorn trusted
  `X-Forwarded-For` and `X-Forwarded-Proto` from 127.0.0.1, so every local program could claim another address.
  `mcp serve --transport http` now runs with `proxy_headers=False` and `access_log=False`.
- `2026-10-15 20:45 UTC` · `v3.1.0` **The installer says what the `docker` group means:** `install.sh` still adds you to the group without asking
  (seventh round, item 6) and now says plainly that its members control the Docker service, which runs as root, so
  every program running as your user can get root rights; it also names the command that undoes it.
- `2026-10-12 18:37 UTC` · `v3.1.0` **`run_doctor` gives AI clients no host path** (released in 3.0.0): the findings an AI read named the per-user
  folder, the audit log, pack folders, the disk folders and whatever path a crashed check's error quoted, user name
  included. What an AI reads now names the framework's folders by label (`state:audit.db`, "the state folder",
  `targets:<pack>`) and any other path by its file name only, secrets redacted; `llm-cli doctor` (also `--json`)
  keeps the full paths for you.
- `2026-10-12 09:16 UTC` · `v3.1.0` **`run_benchmark` runs the very file it hashed**: the model is opened once, hashed through the open file and
  handed to llama-bench as that open file (an inherited descriptor natively, a private hard link in the sandbox),
  so a catalog model cannot be swapped for another model between the check and a native run.
- `2026-10-12 09:20 UTC` · `v3.1.0` **Board and local runtime tool errors name no host path**: paths in their messages appear as the framework's
  folder labels (`state:...`, `cache:...`, `output:...`, `models:...`) or as a file name only, never as a host path
  or `~/...` (also after a colon, as in `file:/...` or `user@board:/...`, and inside a `file:///` URL).
- `2026-10-12 05:51 UTC` · `v3.1.0` **robots.txt can no longer be switched off through crawl options**: the crawler takes only its own option keys
  (pages, depth, delay, PDFs, languages) and ignores any other key, including `respect_robots`, with a log line; the
  switch for tests with a fake web is a separate keyword-only flag that no product code passes (a guard test checks
  it). Strings in a job's result (for example the addresses a crawl skipped and the sites' reasons) are now cleaned,
  capped and marked as external text like the rest of a job's status.
- `2026-10-12 07:15 UTC` · `v3.1.0` **Device and benchmark failures no longer carry outside text or host paths into an AI's context**: when a job of
  `probe_remote_device`, `deploy_device_runtime`, `run_device_benchmark` or `run_benchmark` failed, the error message
  held the device's stderr or `llama-bench`'s last output (which prints the metadata of the GGUF it loads, text an
  untrusted model controls) unmarked; a failed mktemp on the device put its stderr into `deploy_to_device`'s plain
  `reason`; and a packaging or deploy failure could name the build folder, the output folder or the home folder. The
  message and `reason` are now the framework's own sentences without host paths, and what the device or the program
  printed is returned in `get_job_status.external_text`, marked as external text (also for failed jobs).
- `2026-10-12 08:09 UTC` · `v3.1.0` **A cancelled `restore_knowledge_snapshot` job no longer replaces the knowledge base** (MCP design T10): a cancel
  (`cancel_job`, or the end of the session) marked the job cancelled at once while the restore went on. The restore
  now checks for the cancel after the backup and before the knowledge base is replaced, and leaves it as it was.
- `2026-10-12 08:09 UTC` · `v3.1.0` **A local model folder with pickle weights is no longer matched by a build standing approval** (design 6.10):
  pickle files beside a safetensors file (the whole folder is mounted into the build) counted as safetensors. Pickle
  weights anywhere in the folder now make it "pickle", so the person is asked.
- `2026-10-12 08:09 UTC` · `v3.1.0` **Every base model of a merged model is checked for gating** (design 6.10): a card naming several base models had
  only the first one looked up, so a gated second base model did not keep the build or download out of a standing
  approval. Each one is looked up now; a gated one, or one that cannot be looked up, keeps it out.
- `2026-10-12 04:22 UTC` · `v3.1.0` **The dangerous-command filter can no longer be bypassed with invisible or full-width characters** (Ditto's
  healing analyses and recommendations, and fix proposals of AI clients): it checks the text also as the GUI and
  the CLI show it (normalized, invisible characters and joiners removed), so `r<zero-width space>m -rf ~` or
  full-width letters no longer pass and then appear as a readable command. A client's proposal is kept in that
  cleaned form; the GUI's status bar notice names the build by its speaking name and shows the client's name
  cleaned.
- `2026-10-12 05:11 UTC` · `v3.1.0` **The base image lookup of a new target module stays on public addresses**: a registry (any public host an AI names
  in `base_os`) could redirect the anonymous digest lookup or its token request into the local network, because
  redirects were followed without a check. Every redirect is now followed by hand and must be https and public like
  the first address, connections go only to the address that was checked, and a registry's pull token is never sent
  to another host.
- `2026-10-12 05:11 UTC` · `v3.1.0` **`create_target_module` plans the `runtime:` block from exactly the probe the person was shown**: a probe replaced
  between the question and the write (for example `local` probed again while a pending approval waited) stops the
  write instead of being used.
- `2026-10-12 05:11 UTC` · `v3.1.0` **A failed `probe_local_hardware` job names no host path**: when the probe could not be stored, the job's error
  (which the AI client reads) carried the per-user folder's full path; it now gives only the reason, and
  `llm-cli scan` still shows the full error in the terminal.
- `2026-10-12 05:11 UTC` · `v3.1.0` **Ditto's module path follows the same base image rule as the MCP tool**: `llm-cli module generate-ai` refuses a base
  image that is not a Docker Official Image without the AI's `base_image_reason`, as `create_target_module` does.
  The counts of vendor sources, pip packages and downloads have no hard limit any more anywhere (they were refused
  above 20, 200 and 50); only the soft limits with their warning remain.
- `2026-10-11 22:39 UTC` · `v3.1.0` **AI clients never see the host path of a local model they named** (MCP clients and Ditto): the build's stage
  text, the self-healing context, the build manifest's `model_source` and `list_artifacts` name it by its
  `<label>:<relative path>` (an older manifest's host path by its label, else by the file name only).
- `2026-10-12 00:42 UTC` · `v3.1.0` **An MCP client can no longer skip a question's record and limits by sending an answer along with its call**
  (2026-07-28 rounds): a round counts as an answer only to a question the framework asked that client and that is
  still open. Before, any call that carried some answer was asked without the write-ahead `confirmation_requested`
  entry and without the 10-minute wait after a "no", the pause after three "no" and the questions-per-hour count.
- `2026-10-12 01:05 UTC` · `v3.1.0` Ditto's build recommendation and the `recommend_build_settings` prompt give the model the target's formats,
  quantization types and format notes (text from `target.yml`, which a community target pack installs) inside an
  untrusted block; before, they stood as plain text next to the instructions.
- `2026-10-12 00:11 UTC` · `v3.1.0` `LCF_MCP_TOKEN` is taken out of the environment by `llm-cli` itself before any command runs and handed only to
  `mcp serve`; before, only `mcp serve` removed it, so every other command and its child processes inherited it.
- `2026-10-12 00:11 UTC` · `v3.1.0` MCP server: whatever runs outside a request that the server checked gets the deny-all caller, also on a stdio
  server, which before fell back to its own caller.
- `2026-10-12 00:11 UTC` · `v3.1.0` The MCP token store is cached by the SHA-256 of the file's bytes instead of its identity, size and modification
  time, so a running server cannot keep accepting a revoked or rotated token after a same-size change within the time
  stamp's resolution.
- `2026-10-10 23:50 UTC` · `v3.1.0` Ditto discards a healing fix or a build recommendation that contains a dangerous command (a download piped
  into a shell, deleting the root or home folder, world-writable permissions, overwriting a disk), whatever a
  build log or a model name told the model.
- `2026-10-10 23:50 UTC` · `v3.1.0` Requests to local model servers on 127.0.0.1 never go through an HTTP(S) proxy from the environment.
- `2026-10-12 00:37 UTC` · `v3.1.0` Local model downloads are refused unless size and sha256 are pinned; the official prebuilt server archive (only
  with `runtime install --prebuilt`) is verified the same way, installed atomically, and never offered on musl or on
  an older glibc than the one it was built against.
- `2026-10-12 00:37 UTC` · `v3.1.0` One launch policy for every llama.cpp program the framework starts (`orchestrator/runtime/server_policy.py`):
  Ditto's server, the build checks, the perplexity check, the start script and systemd unit on a board and the
  checks there share one list of forbidden options (tools, agent mode, MCP, web UI, remote compute, downloads, a
  prompt log on disk, a port another process may bind as well (`--reuse-port`), a key or token on the command line,
  in every spelling llama.cpp accepts, also `--a_b` for `--a-b`) and a cleared environment, and every server listens on 127.0.0.1 only and reads its key from a private
  file, held to the same server options (Ditto's command line is checked again right before the start, the start
  script's when it is generated). `runtime start` starts only a build that
  passed its verification on this machine, still matches its manifest and is of the pinned commit (else its CPU
  fallback, else nothing); a self-built build that cannot be used never falls back to the prebuilt archive on its
  own, and an official archive an earlier version downloaded is used only after `runtime install --prebuilt` (which
  takes it without downloading it again).
- `2026-10-11 03:30 UTC` · `v3.1.0` Deep Ingest reads robots.txt as RFC 9309 describes it, with one cautious deviation. Rules with `*` or `$` (such
  as `Disallow: /*.pdf$`), an `Allow` listed before a longer `Disallow`, every `User-agent: *` group after the
  first and a file that starts with a byte order mark used to be ignored, so the crawler fetched pages the site had
  excluded. Its groups are found by the exact product token `LLM-Cross-Compiler-Framework-Bot` or its earlier name
  `LLM-Conversion-Framework-Bot` (any case), so a group for `bot` no longer overrides `*`, and each scheme, host and
  port has its own robots.txt. The deviation: a robots.txt that answers 401 or 403 means "disallow everything", where
  RFC 9309 would allow crawling; a reservation the crawler cannot read still counts.
- `2026-10-11 16:13 UTC` · `v3.1.0` Deep Ingest reads every response up to a limit (HTML pages 8 MiB, PDFs 64 MiB, robots.txt 500 KiB,
  `tdmrep.json` 1 MiB) and within a deadline for the whole request (60 s, PDFs 180 s). Before, a site could send an
  endless or dripping response that filled the memory or held the crawl, and Stop or closing the wizard, forever:
  the HTTP timeout only bounds each socket read. A larger page is skipped and a slower one fails, each named in the
  crawl log; Stop no longer waits for a page that is still arriving.
- `2026-10-11 02:42 UTC` · `v3.1.0` Community packs are installed only through a quarantine folder after their checks: an id without paths, exactly
  the listed files with their hashes, no links, special or binary files, every image a Dockerfile pulls (`FROM`,
  `COPY --from`, `RUN --mount=...,from=`, also in a lowercase `dockerfile`) pinned by digest unless it is an
  official base image, the shell deny-list on every script line that is not from the shipped template, and
  `bash -n`. A copy of the shipped Rockchip target passes these checks. A pack appears under its final name only
  when it is complete, never over an existing target (also when only the case differs). Before, a link in a
  community module could copy any file of the user into `targets/`.
- `2026-10-11 01:54 UTC` · `v3.1.0` The Docker build context never follows symbolic links or special files of a target, a linked Dockerfile is
  refused, and a build's target name cannot contain a path.
- `2026-10-11 00:21 UTC` · `v3.1.0` `OPENAI_CUSTOM_HEADERS` and `ANTHROPIC_CUSTOM_HEADERS` are dropped at startup of the CLI, the GUI and the MCP
  server, with a warning, unless the setting `ai_allow_sdk_env_headers` is true (a quoted `"false"` counts as
  false; settings that cannot be read count as false): they could replace the stored API key and reach every
  server, local ones included. The OpenAI and OpenAI-compatible adapters also send the stored key as an
  explicit `Authorization` header.
- `2026-10-11 02:06 UTC` · `v3.1.0` The debug output of the provider SDKs and HTTP libraries (request options, prompts, headers) stays off unless
  `--debug-http` is given: their loggers never go below INFO, even with `--log-level DEBUG`, and
  `ANTHROPIC_LOG=debug` / `OPENAI_LOG=debug` are lowered to `info`.
- `2026-10-11 00:21 UTC` · `v3.1.0` Claude Admin API keys (`sk-ant-admin01-`) are refused before any request is sent, also when they were stored
  with surrounding spaces.
- `2026-10-11 00:29 UTC` · `v3.1.0` The credential vault is changed under a cross-process lock: the GUI, the CLI and an MCP server writing at
  the same time no longer lose each other's changes.
- `2026-10-11 00:29 UTC` · `v3.1.0` A keyring that keeps nothing (such as `keyring.backends.null`) or does not answer within 3 seconds is no
  longer used; before, secrets stored with it were unreadable after the next start. A keyring backend that
  stores without encryption (`keyrings.alt`) is not used either: that is `secret_storage: insecure`, and
  only you can choose it.
- `2026-10-11 00:29 UTC` · `v3.1.0` On Windows the vault key stays on the local machine instead of roaming with the user profile.
- `2026-10-11 00:29 UTC` · `v3.1.0` The secrets store refuses a location inside a git work tree (set `LLM_FRAMEWORK_HOME` elsewhere).
- `2026-10-11 01:34 UTC` · `v3.1.0` Secret names with line breaks or control characters are refused, and the secrets audit log escapes them,
  so a name (or a user name) cannot forge audit entries.
- `2026-10-11 00:59 UTC` · `v3.1.0` **Credentials are redacted in every log**: the framework's own, those of the provider SDKs and HTTP libraries
  (anthropic, openai, httpx, httpcore, urllib3, botocore, google.auth, azure, msal), tracebacks and the extra
  fields of the JSON log format. Redacted are the values of credential headers (`Authorization`, `x-api-key`,
  `api-key`, `x-goog-api-key`, `Cookie`, `Set-Cookie`, also in JSON with escaped quotes), sign-in and key
  parameters in URLs and form-encoded token requests (`code`, `state`, `key`, `access_token`, `token`, ...)
  and every known key format.
- `2026-10-11 01:30 UTC` · `v3.1.0` Redaction also finds credentials by their context, whatever their format: a bearer token quoted in a server's
  error message, token-shaped values of `api_key`, `secret`, `token` or `password` fields, and environment
  lines such as `HF_TOKEN=...` or `export OPENAI_API_KEY=...`. Tokenizer settings in build logs (for example
  `"pad_token": "<|...|>"`) stay readable.
- `2026-10-11 01:30 UTC` · `v3.1.0` Redaction can no longer be slowed down by crafted text: an error message or build log with a long run of
  `sk-` took minutes to redact before.
- `2026-10-11 00:59 UTC` · `v3.1.0` **One table of secret formats** (`orchestrator/security/secret_patterns.py`) for the secret scan and for
  runtime redaction, which knew only five formats before. New: Unsloth Studio keys (`sk-unsloth-`), Bedrock
  short-term keys (`bedrock-api-key-`), LocalAI keys (`lai-`), age secret keys (`AGE-SECRET-KEY-1...`),
  Hugging Face organization tokens (`api_org_`), Stripe test keys (`sk_test_`, `rk_test_`),
  `Authorization: Bearer` lines and quoted values assigned to `api_key`, `secret` or `token` (a lower-case name
  such as `"community_signing_key"` is not reported). Runtime redaction now also covers JWTs, private key blocks,
  passwords in URLs, routable GitLab tokens in full, xAI and Replicate tokens that contain `_` or `-`, and keys
  right after a letter of another script (`令牌hf_...`, `éAKIA...`). The secret scan reports a value in the exact
  format of a token that GitHub push protection blocks (for example `hf_` followed by 34 letters, `ghp_` followed
  by 36 letters and digits) even when it looks like a placeholder or its line carries `secret-scan: allow`, and
  also in text files over 5 MB, which the other rules skip: GitHub refuses such a push however fake the value is
  and ignores the marker. Tests build such values at runtime. Only `--history` skips the two documented test
  mocks that old commits still contain, listed in `.secret-scan-allow` by the sha256 of the exact value, never
  the value itself; every other mode still reports them. A listed mock hides nothing else: a longer value of
  another format around it is still reported, the other rules also read the line without it, and a line of the
  list with a control or invisible character is malformed (exit code 2), so a comment cannot hide an entry.
- `2026-10-11 00:59 UTC` · `v3.1.0` API keys held in memory by Ditto's provider layer show as `<redacted>` in `str()` and `repr()` and cannot be
  pickled.
- `2026-10-11 03:18 UTC` · `v3.1.0` A key of a custom OpenAI-compatible server belongs to the address it was saved for (scheme, host and port):
  after the base URL changes it is no longer sent. A key saved by an earlier version is bound to the address it
  is next used with. Claude Admin API keys are also refused for a Claude API preset in your own provider
  catalog that does not list them.
- `2026-10-11 03:45 UTC` · `v3.1.0` Sign-in hardening: the key hint in the AI settings never binds a key of an earlier version to an address that
  is still being typed; signing out also removes such a key; the credential check sends a key bound to one
  address to that address only; a key variable of a local engine in your own catalog goes only to the address
  the catalog gives. A non-secret field (workspace ID, project) can no longer be declared with a credential
  header such as `Authorization` or `x-api-key`, where it would replace the stored key. A failed token renewal
  names only the kind of failure, and a vendor message that quotes the refresh token is shown without it. A key
  of an earlier version is bound to the address before a check with typed fields sends it there.
- `2026-10-11 04:36 UTC` · `v3.1.0` Sign-in never takes a secret from the command line (`ditto login` has no option for a key, and an unknown
  provider name or `--method` value that looks like a key is not echoed), shows a key only as its last four
  characters (also in `auth status --json`, and as `REDACTED` when a server's error text or account name repeats
  it, in Ditto's chat errors too), asks before a key goes over plain `http://` to another computer (also in the
  sign-in panel and the AI settings' key field; `--yes` in scripts) and never chooses how the vault is protected:
  `--insecure-storage` never replaces a protection that works, nor a credential helper or passphrase you chose. A
  key with a space, a line break or an invisible character inside is refused before anything is sent or stored.
- `2026-10-11 13:50 UTC` · `v3.1.0` The Builder log shows every message as plain text, so names from community recipes, Ditto's answers or build
  output cannot render as HTML (links, images, formatting).
- `2026-10-11 20:08 UTC` · `v3.1.0` Hardware profiles carry no identifying values: the probe scripts no longer write the host name, the RAM part
  numbers or the CPU id, the serial line of `/proc/cpuinfo` and the serial attribute of USB devices are never read,
  and free text is reduced to printable ASCII. Values read on a board are validated before they are written, and the
  SSH scan treats the board's answer as untrusted (size limit, strict parser).
- `2026-10-11 18:30 UTC` · `v3.1.0` **Calls that change something run only when they are recorded** (Ditto and MCP clients): before such a call
  runs, a `started` entry is written to the audit log; if it cannot be written, the call is refused, and a question
  about it is not asked. Read-only calls stay available. Before, a failed audit write was only logged and the call
  ran anyway, and the only entry was written after the handler, so a crash in the middle of a change left no trace.
- `2026-10-11 18:40 UTC` · `v3.1.0` **Every tool result is filtered centrally** (Ditto and MCP clients): secrets are redacted in every string of a
  result, external text (build logs and stage names, healing proposals, build manifests, knowledge excerpts, doctor
  messages, target labels and notes from `target.yml`) is cleaned of invisible and bidirectional control characters
  and capped, other strings are capped at 16 KiB, and a result over 256 KiB is refused with a hint how to ask for
  less. The error of a failed call is cleaned the same way before secrets are redacted, and an MCP client gets the
  part that quotes external text wrapped as untrusted data, as Ditto's model does. Before, only errors, warnings
  and log lines were redacted, only knowledge excerpts were cleaned, log lines and results had no size limit, and
  an MCP client got error text from a tool unmarked.
- `2026-10-11 18:55 UTC` · `v3.1.0` **New tools never inherit a loosened tier setting, and a tool's cap holds**: the permission file records the
  tools you have reviewed, and a tool added later uses its own default (or the recommended tier setting) until you
  review it, so allowing a tier once no longer allows every tool added to it later. A tool's own default (for
  example `deny` for an optional tool) holds even when its tier is allowed, but never opens a tier you denied, and a
  tool that reaches other devices or deletes data always asks at most. Before, a per-tool setting could allow such a
  tool without a question. A permission file from 3.0.0 counts its eleven tools as reviewed; 3.0.0 itself reads a
  file saved by this version as damaged and denies every tool.
- `2026-10-11 18:52 UTC` · `v3.1.0` MCP and Ditto: `start_build` no longer accepts a path for `model` or `dataset_path` (an MCP client could mount
  any readable file, such as `~/.ssh/id_ed25519`, into a build and read it back through the log). Only references
  inside the folders the AI may use are accepted; the resolved file must lie inside its folder and outside every
  denied folder (keys, credentials, AI clients' own sign-ins, the Hugging Face token, the framework's per-user
  folder, system folders), decided by file identity so a case-insensitive file system cannot hide one. Hard-linked
  files are refused, a folder is used only strictly below its label folder and without a denied folder, a
  hard-linked file, a socket, a device or a pipe inside, and the file is checked again right before each build
  container starts. A Hugging Face repo id from an AI caller is no longer looked up as a local path, neither by the
  build service nor by the build engine (which mounted a folder of that name below its working directory).
  Refusals name the label, never the real path.
- `2026-10-11 19:52 UTC` · `v3.1.0` **MCP over HTTP is closed to web pages and DNS rebinding.** In 3.0.0 a page served from any port on localhost
  passed the Origin check (only the token stopped it), the Host check accepted a loopback name with any port, and
  all HTTP clients shared one token and one audit actor. Now every request with an `Origin` header (also a CORS
  preflight) is refused before the token is checked, the `Host` header must be a loopback name with the server's
  own port (in the framework and again in the SDK), the server keeps at most 8 sessions (was 10,000) and takes at
  most 1 MiB per request (was 4 MiB), a session and a pending question round of the 2026-07-28 protocol only answer
  the token that opened them, and no token is accepted (and the server does not start) while other users can read or
  change the token file or it belongs to another user.
- `2026-10-11 23:59 UTC` · `v3.1.0` **No prebuilt llama.cpp in targets**: generated modules, community exports and target packs in quarantine are
  refused when a Dockerfile pulls a prebuilt llama.cpp image (by its name, also pinned by digest, or one of the
  framework's former runtime images) or copies llama.cpp binaries out of another image (also through a build stage
  that only names it), or when a Dockerfile, script (also one without a known suffix that starts with `#!`) or YAML
  file downloads llama.cpp release archives or binaries (also through a pipeline such as `curl ... | tar -x`), uses a
  prebuilt `llama-cpp-python` wheel index or installs a llama.cpp package: the framework shares recipes, not binaries. `nvidia/cuda` images no longer count as
  official base images and need a digest, and a llama.cpp image is refused as a module's base image.
- `2026-10-11 23:49 UTC` · `v3.1.0` The llama.cpp server on a board listens on 127.0.0.1 only and needs a key that is generated on the board and
  never leaves it. A deployment reaches only the board whose host key the profile was made with, runs as an
  unprivileged user (root is refused), and uses sudo only for a systemd unit you allowed in the deploy settings,
  never with a password prompt. Every value read from the board (home folder, user ID, architecture) is checked
  before it reaches a command.
- `2026-10-11 22:32 UTC` · `v3.1.0` **Only a person changes what an AI may do.** The tool permissions (`tool_policy.json`) and the MCP token store
  (`mcp_tokens.json`) are signed with a key derived from the audit key in the OS keyring. A file edited by hand,
  damaged, signed with another key or unsigned denies every tool, and the token store accepts no token, until a
  person sets them up again; `llm-cli doctor` reports it. Before, anyone who could write the per-user folder could
  allow every tool or add a token, and nothing noticed. Every change of the permissions is recorded in the audit log
  with the old and new decisions (actor `cli` or `gui`) before it takes effect, and is refused when the entry cannot
  be written. Saves take a revision number under a lock shared by the GUI, the CLI and MCP servers; a save based on
  an older revision is refused, so a window opened earlier can no longer undo a change made meanwhile. The newest
  saved revision of each file is kept in the keyring as well, so an older signed copy put back over it (a revoked
  standing approval or token would return) and a removed permission file deny everything too. An older copy of the
  token store is refused also when its bytes are the very ones a running MCP server or the GUI read before: the
  parsed tokens are cached by the SHA-256 of the file's bytes, and before, such a copy brought the revoked token
  back in that process. The revision is read before the file, so a token change saved meanwhile in another window
  never looks like an older copy. On Linux and macOS an older copy of either file is refused also when it is the
  very file a running process read before, put back through a hard link kept to it (the same inode, size and
  modification time): the revision in the keyring is read again also when the file's change time (ctime) moved. On
  Windows, where st_ctime is the creation time (which a hard link keeps), NTFS's own change time is used for this
  (GetFileInformationByHandleEx, no new dependency); before, a running process there still accepted the file put
  back. Where Windows gives no change time for the file (a file system that keeps none), the revision is read on
  every look instead of that check being skipped. Each framework home keeps its own revisions: two LLM_FRAMEWORK_HOME folders of one account shared one
  keyring entry, so a save in one made the other home's file an "older copy" (every tool denied, no token accepted).
  The default home (~/.llm-framework) keeps the entry of the versions before; another folder gets an entry named by
  a digest of the folder (no path in it). A home whose entry is still empty anchors the revision of the genuinely
  signed file it accepts at its first look, so an older copy put back afterwards is refused from then on, not only
  after the next save; it never writes when another process saved a newer file meanwhile (that would lower the kept
  revision below the other save). The builds the person confirmed (`confirmed_builds.json`) keep a revision in the keyring the
  same way: an older signed copy put back brought back a confirmation a later one had replaced (a module an AI
  recreated with its earlier content, a pack reinstalled in an earlier version), so a build standing approval covered
  it without the person; such a copy now holds no confirmation and the person is asked again. The pending approvals
  and the trash's list need none: a yes put back runs nothing unless it answers the question the holding process asks
  now, and an entry leaves the trash's list only once its item has left the trash folder. Regression tests:
  `tests/test_policy_signing.py` `TestOlderCopiesAndRemovedFiles`
  (`test_on_windows_the_ntfs_change_time_tells_the_very_file_put_back`,
  `test_the_ntfs_change_time_moves_when_the_file_is_put_back` on Windows,
  `test_two_framework_homes_keep_their_own_revision`,
  `test_a_home_without_a_kept_revision_anchors_the_file_it_accepts`), `tests/test_confirmed_builds.py`
  `test_an_older_copy_put_back_brings_no_replaced_confirmation_back`,
  `tests/test_approvals_two_phase.py` `test_an_older_copy_with_an_earlier_yes_runs_nothing_the_person_did_not_approve`,
  `tests/test_trash.py` `test_an_older_index_put_back_brings_nothing_back_to_restore_or_empty`.
  Without a keyring the signature has no key, as for the audit chain; such a file is refused while the audit log is
  kept with a key.
- `2026-10-12 01:44 UTC` · `v3.1.0` **Pending approvals and requests to stop asking are questions like any other.** They count toward the 30
  questions per hour; a "no" in the approval window stops the same call from being put to you again for 10 minutes
  and counts toward pausing the tool, as a "no" in the client's dialog does; a recent "no", a paused tool or a used-up
  hour refuses a new pending approval; and the limit of 5 open pending approvals is an audited refusal that never
  counts as a failed call. Before, a client that could not ask could queue questions without these limits.

- `2026-10-12 03:20 UTC` · `v3.1.0` **No implicit Hugging Face token**: builds sent `token=None` to huggingface_hub when no token was stored, so a token
  from `HF_TOKEN` or the Hugging Face home folder was used without the person giving it to the framework (G37).
  Every Hugging Face call of a build now sends the stored token or `token=False`.
- `2026-10-12 03:20 UTC` · `v3.1.0` **Image builds never read the MCP protocol stream**: `docker buildx build` ran with the server's stdin, which over
  stdio is the protocol stream (G25); it now gets `stdin=DEVNULL`.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Deployment packages take images only pinned by digest or built here**: the default inference image was
  `...:latest` and a failed pull by tag was swallowed, so a package could carry whatever the registry served (G17).
  An image now goes into a package only as `name@sha256:...` or when it was built on this computer; a tag is refused
  with the reason, a missing pinned image is pulled by its digest only, and a failed export stops the package.
- `2026-10-12 06:03 UTC` · `v3.1.0` **Deploys never forward the MCP protocol stream**: without paramiko, `ssh` and `scp` ran with the framework's
  stdin, which over MCP stdio is the protocol stream (G25); they now get `stdin=DEVNULL`.
- `2026-10-12 10:35 UTC` · `v3.1.0` **A recipe's calibration dataset is checked and used as one**: `start_recipe_build` checked the dataset's sha256
  when the call was committed, but the build opened the path again later, so a file swapped in between was used. The
  build engine now opens the file once (never through a link), copies its bytes into the build's own folder while it
  hashes them, and uses only that copy, and only when its sha256 is the one the recipe pins (an RKNN sample list keeps
  its folder, with the checked list laid over its own name).
- `2026-10-12 10:35 UTC` · `v3.1.0` **Paths with spaces in errors toward an AI or the person**: a path with a space (a folder such as `My Models`, or a
  home folder whose user name holds one) was cut at the first space, so the label was wrong and a piece of the user
  name or of the host path could remain. Quoted paths, the framework's folders and the home folder (also by its real
  path when it is a link) are now replaced whole, a known folder further on in a path list (`/usr/bin:/home/...`) or
  in a quoted text with more than one path starts a path of its own, and a space continues a path when the next word
  is clearly part of it (or, inside a known folder, the longer path exists), so the error names a label or the file
  name only.

- `2026-10-12 18:24 UTC` · `v3.1.0` **No rich text for untrusted text in the chat panel and the windows it touches** (design 5.2 R1-R7, SEC-M2): every
  text of the panel is a plain-text label (no rich-text widget or call exists in `gui/chat_panel/`, a source test
  checks it, also in the approvals window, the settings dialogs and the main window); hidden characters are shown as
  escapes; a value from outside the framework is quoted and stays on its line, so a file name cannot pose as a line of
  the framework's own text; nothing is clickable inline (an address opens only after a question showing it whole); an
  app's look comes from its caller id, never from its own name, and an app calling itself Ditto, the framework or the
  system is shown as calling itself so. Only rows from Ditto get Ditto's picture, and a notice about what an app did
  stands under that app's trusted name; a tool name Ditto's model made up is quoted, never shown as the framework's
  words; guillemets in AI text are shown as escapes, so only the
  framework writes a speaking name «like this». Message boxes, tooltips, desktop notifications and button labels of
  the new and touched windows go through `gui/plain.py` (plain-text boxes, escaped tooltips, notifications without
  markup characters, no keyboard mnemonic from an "&" in a name); no key on a chat entry approves or clicks anything.

## [3.0.0] - 2026-10-10
**Repair, security and MCP release.** The build pipeline works end to end again (verified with real
conversions), every known dependency vulnerability is gone, AI clients can drive the framework over the
Model Context Protocol, and conversion containers run in a sandbox.

### Added
- `2026-10-10 16:48 UTC` · `v3.0.0` **MCP server** (`llm-cli mcp serve`, official SDK `mcp` 2.3.0, spec 2026-07-28): Claude Code, Claude
  Desktop or VS Code can list targets, check capabilities, start/cancel builds, read logs and artifacts,
  search the knowledge base, run the doctor and decide on self-healing proposals. stdio by default;
  optional Streamable HTTP on loopback with a per-user bearer token. `llm-cli mcp config` prints the client
  setup, `--write claude-desktop` adds it to Claude Desktop.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Tool registry with permissions and audit log** shared by Ditto and the MCP server: typed tools with risk
  tiers (read, local write, external, forbidden), permissions asked once at Ditto's first setup (GUI dialog,
  `llm-cli ditto setup`, `llm-cli tools permissions`), confirmations via MCP elicitation, and an HMAC-chained
  audit log (`llm-cli tools audit --verify`).
- `2026-10-10 16:48 UTC` · `v3.0.0` **Target capabilities** (`capabilities:` block in `target.yml`, pydantic schema): boards, formats,
  quantizations per board, defaults and calibration needs. GUI, CLI, build service and MCP tools offer and
  validate exactly what a target declares.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Build service**: one typed entry point for builds (validate, start, status, cancel, logs, artifacts).
- `2026-10-10 16:48 UTC` · `v3.0.0` **`llm-cli doctor`**: deterministic health checks (Docker, disk, targets, security, tool permissions,
  calibration data) with fix hints, tiered automatic fixes and JSON output (inspired by "Mojo" in rag4ll).
- `2026-10-10 16:48 UTC` · `v3.0.0` **Curated calibration text** (`data/calibration`, MIT, checksummed German/English/tool-use sets) for
  importance matrices.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Build manifests**: every build completes `build_info.json` with its model files and SHA256 hashes; the
  deployment window lists builds from these manifests.
- `2026-10-10 16:48 UTC` · `v3.0.0` **Real build cancellation and per-stage timeouts**.
- `2026-10-10 16:48 UTC` · `v3.0.0` **SSH trust on first use**: host key fingerprints are confirmed by the user and stored in the framework's
  own `known_hosts`; a framework Ed25519 key is installed on the device once ("pairing").
- `2026-10-10 16:48 UTC` · `v3.0.0` **Real CI workflows** (lint, tests on Ubuntu 3.11-3.14 and Windows, bandit, pip-audit, Docker build and
  smoke tests including the sandbox) and Dependabot.
- `2026-10-10 16:48 UTC` · `v3.0.0` Python 3.14 support; per-user state directory `~/.llm-framework` (`LLM_FRAMEWORK_HOME`).

### Changed
- `2026-10-10 16:48 UTC` · `v3.0.0` **Rockchip pipeline rebuilt** and verified end to end: llama.cpp v0.6.0 (GGUF incl. IQ types and
  importance matrix), RKLLM-Toolkit 1.3.1 and RKNN-Toolkit2 2.3.2, each in its own venv; models are staged on
  the host (Hugging Face repo or local path), format dispatch `gguf`/`rkllm`/`rknn`, board-aware defaults.
- `2026-10-10 16:48 UTC` · `v3.0.0` Image builds use BuildKit when available and report the real cause of failures; per-build images are
  removed after the build.
- `2026-10-10 16:48 UTC` · `v3.0.0` The calibration dataset is separate from the importance matrix (imatrix for GGUF only, dataset passed to
  RKLLM/RKNN directly).
- `2026-10-10 16:48 UTC` · `v3.0.0` The stored Hugging Face token reaches builds (one shared build engine).
- `2026-10-10 16:48 UTC` · `v3.0.0` Relative data paths resolve against the installation directory, not the working directory.
- `2026-10-10 16:48 UTC` · `v3.0.0` Self-healing: proposals wait for an explicit decision (GUI dialog, CLI prompt or MCP tool); only fixed,
  framework-defined fixes are applied (fewer compile jobs after an out-of-memory image build, cleanup of
  framework images); AI suggestions are advice only.
- `2026-10-10 16:48 UTC` · `v3.0.0` Ditto: errors and refusals raise instead of being shown as answers; API keys are passed per call;
  knowledge-base text, logs and probe files go into the user turn as sanitized untrusted blocks.
- `2026-10-10 16:48 UTC` · `v3.0.0` Dependencies updated with hashed pins (Poetry 2 lock, `requirements*.txt`); `pyside6-essentials` instead
  of the full PySide6; `pydantic` and `mcp` added.
- `2026-10-10 16:48 UTC` · `v3.0.0` Installers and the smoke test require Python 3.11-3.14.
- `2026-10-10 16:48 UTC` · `v3.0.0` Single version source (`orchestrator.__version__`).
- `2026-10-10 20:56 UTC` · `v3.0.0` **Configuration is never read from the working directory** any more: `LLM_FRAMEWORK_CONFIG_DIR`, then the
  installation's `configs/`, then `~/.llm-framework` (`framework.yml` in the current directory is ignored).
- `2026-10-10 20:56 UTC` · `v3.0.0` The secrets store lives in the per-user folder (`~/.llm-framework/secrets.store`, copied over once from the
  old location); the audit log key has its own keyring entry.
- `2026-10-10 20:56 UTC` · `v3.0.0` Capabilities: `default_board` (the board the build scripts use when none is given), per-format quantization
  aliases (e.g. `INT8` -> `Q8_0`), case-insensitive board names; CLI, build service and GUI submit exactly the
  values they validated. IMatrix without an own dataset is valid again (shipped calibration text).
- `2026-10-10 20:56 UTC` · `v3.0.0` `build start -o` resolves against the working directory, the configured default against the installation;
  `deploy list-artifacts` and `deploy package` read the build manifests in the configured output folder.

### Removed
- `2026-10-10 16:48 UTC` · `v3.0.0` LangChain, python-dotenv, pywin32 and winshell dependencies.
- `2026-10-10 16:48 UTC` · `v3.0.0` The stored SSH password (`target_password`) and its menu item: devices use the framework key.
- `2026-10-10 16:48 UTC` · `v3.0.0` Ditto's generated calibration filler (it downloaded a URL that returns 404 and fell back to repeated
  sentences).

### Fixed
- `2026-10-10 16:48 UTC` · `v3.0.0` Many crashes and dead paths: build status enum, GUI builds stopping when a slot returned, healing dialog,
  chat window (sent each question twice, crashed on every message with PySide6 6.12), module wizard import,
  CLI hard exits and log levels, deployment of folders and archives.
- `2026-10-10 16:48 UTC` · `v3.0.0` RKNN: dataset mounts no longer replace the model mount; JSON datasets keep their suffix; stale artifacts of
  other boards are never deployed.
- `2026-10-10 16:48 UTC` · `v3.0.0` Entrypoint restart loop when the host user is root; checksums with Windows line endings.
- `2026-10-10 20:56 UTC` · `v3.0.0` Cancelling a build can no longer be undone by a later stage (security scan, image build and stage
  containers are stopped); only real read timeouts count as timeouts; a retry after a healing fix keeps its own
  build id and log; a damaged audit database or per-user folder no longer stops the framework from starting.
- `2026-10-10 00:00 UTC` · `v3.0.0` Audit log: removed newest entries stay detectable after later calls; no false tamper alarms after a failed
  commit, a failed anchor write or a write with another key; auditing goes on after the database was moved
  aside; `llm-cli tools audit --archive` starts a new chain and keeps the old one checkable.
- `2026-10-10 00:00 UTC` · `v3.0.0` Secrets: the store of an earlier version is taken over exactly once (also into an existing per-user store),
  and a damaged one is reported; a running MCP server sees secrets that another process added or deleted;
  nothing is written into the working directory any more (secrets audit log, model folder).
- `2026-10-10 00:00 UTC` · `v3.0.0` Tool permissions: a deeply nested or dangling permission file denies every tool like other damage.
- `2026-10-10 00:00 UTC` · `v3.0.0` MCP: an explicit "no" stays final even if the permissions change meanwhile; every refusal is audited; errors
  while writing the Claude Desktop config are reported without a traceback; `XDG_CONFIG_HOME` is honoured on
  Linux; `-v` no longer puts log lines on the protocol channel.
- `2026-10-10 00:00 UTC` · `v3.0.0` Builds: a cancelled build leaves no manifest or archive behind; a finished build frees its slot before its end
  state is visible; links in the output folder are never followed; the GUI sends no board for a target without
  capabilities unless one was typed.

### Security
- `2026-10-10 16:48 UTC` · `v3.0.0` **Sandboxed conversion containers**: host user instead of root, no network, no capabilities,
  no-new-privileges, read-only image filesystem, process/memory limits.
- `2026-10-10 16:48 UTC` · `v3.0.0` Crawler: SSRF protection with DNS-rebinding-safe connection pinning, robots.txt per RFC 9309, redirect and
  request limits.
- `2026-10-10 16:48 UTC` · `v3.0.0` Module generation: strict validation of names, images, packages, flags and shell code (deny-list,
  `bash -n`), confinement to `targets/`, no overwriting of existing targets.
- `2026-10-10 16:48 UTC` · `v3.0.0` Chat output is escaped; links open only after confirmation.
- `2026-10-10 16:48 UTC` · `v3.0.0` Archive extraction blocks path traversal, links and devices; secrets are redacted in logs.
- `2026-10-10 16:48 UTC` · `v3.0.0` pip-audit reports no known vulnerabilities (279 before); GitHub Actions pinned by commit SHA.
- `2026-10-10 20:56 UTC` · `v3.0.0` A project folder can no longer change the settings of an MCP server started inside it (e.g. source
  repositories of the build toolchain).
- `2026-10-10 20:56 UTC` · `v3.0.0` A damaged secrets store is never overwritten; secrets are written atomically with mode 0600.
- `2026-10-10 20:56 UTC` · `v3.0.0` Audit log: one write transaction per entry (no forked chains with several processes), key id per log,
  an anchor file that reveals removed newest entries.
- `2026-10-10 20:56 UTC` · `v3.0.0` A damaged tool permission file denies every tool instead of falling back to looser defaults.
- `2026-10-10 20:56 UTC` · `v3.0.0` MCP: confirmations show every argument in full (too long: refused), only a real answer of the user counts as
  approval, declined and cancelled calls are audited, client snippets are quoted, and the Claude Desktop config
  backup is private.
- `2026-10-10 00:00 UTC` · `v3.0.0` The MCP launch command written into client configs never imports code from the folder the client starts it
  in (`python -P`); Windows snippets are quoted for cmd and PowerShell; invisible and combining characters in
  confirmation texts are shown escaped; tool error messages are redacted before they reach a client.
- `2026-10-10 22:50 UTC` · `v3.0.0` **Secret scan** (`scripts/secret_scan.py`, standard library only): provider API keys, tokens, private keys,
  certificates and credential files are refused by a pre-commit and a pre-push hook (`make hooks`) and by a CI
  job over the whole history. Personal strings (e-mail address, user name) go into the never-committed
  `.git/info/secret-patterns`; findings are printed redacted.

## [2.4.0] - 2026-01-14
**Reconstructed entry.** Versions 2.0 to 2.4 were developed without changelog entries; this summary is
taken from source headers and the git history (2025-12-13 to 2026-01-14).

### Added
- `2026-01-14 00:00 UTC` · `v2.4.0` Self-healing manager (regex heuristics plus AI analysis of build logs).
- `2026-01-14 00:00 UTC` · `v2.4.0` Offline mode for Ditto with small local models, telemetry (opt-in), updater, community hub.
- `2026-01-14 00:00 UTC` · `v2.4.0` IMatrix "Smart Calibration" for GGUF quantization.
- `2026-01-14 00:00 UTC` · `v2.4.0` Single source of truth for project sources (`configs/project_sources.yml`, `SSOT_ARCHITECTURE.md`,
  `validate_ssot.py`, `sync_ssot.py`).
- `2026-01-14 00:00 UTC` · `v2.4.0` German voice models (GLaDOS, Thorsten) in the source catalog; transparency manager (experimental).

### Changed
- `2026-01-14 00:00 UTC` · `v2.4.0` Container images configurable centrally; security hardening of the GUI windows.

## [1.7.0] - 2025-12-10
**Hardware & Deployment Update.** Bridges the gap between build and run by introducing a zero-dependency deployment manager and full Intel hardware support.

### Added
- `2025-12-10 00:00 UTC` · `v1.7.0` **Deployment Manager:** Integrated SSH/SCP client to deploy artifacts directly to edge devices. Features a "Zero-Dependency" mode (using system binaries or Paramiko) and a "Network Guard" ping-loop for connection stability.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Intel Ecosystem:** Full support for Intel IPEX-LLM and OpenVINO. `hardware_probe` now detects Intel Arc GPUs, iGPUs, and NPU accelerators (Meteor Lake).
- `2025-12-10 00:00 UTC` · `v1.7.0` **Live Monitoring:** Real-time CPU and RAM usage visualization of the build container directly in the GUI (replacing external tools like `ctop`).
- `2025-12-10 00:00 UTC` · `v1.7.0` **Visual Identity:** "Ditto" comes to life! Added dynamic avatar states in the Wizard (Thinking, Reading, Success, Error) to improve user experience.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Auto-Documentation:** The builder now automatically generates a `Model_Card.md` containing SHA256 hashes and usage instructions, bundled into the Golden Artifact ZIP.

### Changed
- `2025-12-10 00:00 UTC` · `v1.7.0` **Hardware Probe:** Massively expanded `hardware_probe.sh` and `.ps1` to detect AVX512-VNNI and AMX flags essential for Intel optimization.
- `2025-12-10 00:00 UTC` · `v1.7.0` **GUI:** Added "Deploy" button to Main Window (active after successful build) and a secure `DeploymentDialog` that keeps credentials in RAM only.
- `2025-12-10 00:00 UTC` · `v1.7.0` **Builder:** Updated artifact handling to deterministically identify model files and create a standardized ZIP package ("Golden Artifact").

## [1.6.0] - 2025-12-06
**Deep Ingest Release.** Empowers the AI Agent "Ditto" to recursively crawl, filter, and learn from external documentation websites and PDFs.

### Added
- `2025-12-06 00:00 UTC` · `v1.6.0` **Deep Crawler Engine:** Integrated `LangChain` based Recursive URL Loader to parse entire documentation sites (not just single pages).
- `2025-12-06 00:00 UTC` · `v1.6.0` **PDF Intelligence:** Native PDF parsing support using `pypdf`, enabling Ditto to read data sheets and technical manuals.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Smart Filtering:** Implemented language detection (ignoring non-English content) and navigation/footer removal for cleaner knowledge.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Knowledge Snapshots:** The Module Generator now automatically extracts learned knowledge from Qdrant and bundles it as `knowledge.json` within the target module for sharing.
- `2025-12-06 00:00 UTC` · `v1.6.0` **GUI Dialogs:** New `URLInputDialog` for batch-adding documentation links with configuration for crawl depth and page limits.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Legal Compliance:** Mandatory "Robots.txt" respect and user disclaimer checkbox before crawling.

### Changed
- `2025-12-06 00:00 UTC` · `v1.6.0` **Wizard Workflow:** Integrated "Deep Ingest" step into the module creation wizard with live progress logging.
- `2025-12-06 00:00 UTC` · `v1.6.0` **RAG Manager:** Expanded `ingest_url` to handle recursive crawling results and PDF streams.
- `2025-12-06 00:00 UTC` · `v1.6.0` **Config Manager:** Added settings for `crawler_max_depth`, `crawler_max_pages`, and input history.

## [1.5.0] - 2025-12-01
**Expert Knowledge Release.** Transforms the AI Agent "Ditto" from a passive reader into an active expert system using local RAG technology.

### Added
- `2025-12-01 00:00 UTC` · `v1.5.0` **Local RAG (Experimental):** Integration of Qdrant Vector Database to enable semantic search over hardware documentation instead of naive scraping.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Dynamic Sidecar Architecture:** Qdrant runs as an on-demand container. It is only downloaded and started if the user explicitly enables "Knowledge Base" to save resources.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Community Brain:** New workflow to share indexed knowledge snapshots via Git. Users can import community-curated knowledge packs (`community/knowledge/*.json`) for offline intelligence.
- `2025-12-01 00:00 UTC` · `v1.5.0` **RAGManager:** New core component (`orchestrator/Core/rag_manager.py`) handling document ingestion, chunking, and vector retrieval.

### Changed
- `2025-12-01 00:00 UTC` · `v1.5.0` **Ditto Agent:** Updated `_fetch_documentation` logic to prioritize vector search results over raw URL downloads for higher precision in module generation.
- `2025-12-01 00:00 UTC` · `v1.5.0` **DockerManager:** Added logic to dynamically spawn/stop the `llm-qdrant` container based on user configuration.
- `2025-12-01 00:00 UTC` · `v1.5.0` **GUI:** Added "Enable Local Knowledge Base" toggle in AI Settings dialog.

### Security
- `2025-12-01 00:00 UTC` · `v1.5.0` **Data Privacy:** Vector data remains strictly local (127.0.0.1). No external cloud vector store is used.
- `2025-12-01 00:00 UTC` · `v1.5.0` **Sanitization:** Export tools for community knowledge automatically strip potential sensitive paths or API keys before creating snapshots.

## [1.4.0] - 2025-11-30
**Smart Calibration Release.** Introduces a context-aware quantization pipeline with Human-in-the-Loop verification to ensure enterprise-grade model quality on NPU targets.

### Added
- `2025-11-30 00:00 UTC` · `v1.4.0` **Smart Calibration:** Automated workflow to detect if a model requires calibration data (e.g., INT8) and generate/select it.
- `2025-11-30 00:00 UTC` · `v1.4.0` **DatasetManager:** New core component (`orchestrator/Core/dataset_manager.py`) for deterministic domain detection and dataset validation.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Human-in-the-Loop:** Added `DatasetReviewDialog` to allow users to verify and edit AI-generated calibration data before build execution.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Ditto AI Upgrade:** Expanded Ditto's capabilities to generate synthetic domain-specific training data (Code, Chat, Medical) based on SSOT knowledge.

### Changed
- `2025-11-30 00:00 UTC` · `v1.4.0` **Build Pipeline:** Updated `builder.py` and `docker_manager.py` to inject calibration datasets (`dataset.json`) into the build container.
- `2025-11-30 00:00 UTC` · `v1.4.0` **Rockchip Modules:** Updated `rkllm_module.sh` and `rknn_module.sh` (and their Python wrappers) to accept and utilize external calibration datasets for higher quantization accuracy.
- `2025-11-30 00:00 UTC` · `v1.4.0` **GUI:** `MainWindow` now intelligently prompts for datasets when selecting sensitive quantization modes (INT8/W8A8).
- `2025-11-30 00:00 UTC` · `v1.4.0` **Policy:** Removed heuristic guessing for model domains; introduced strict metadata checks or user prompts.

## [1.3.0] - 2025-11-29
**Production Ready Release.** Focuses on full internationalization, security hardening, and closing the loop between GUI and Build Engine.

### Added
- `2025-11-29 00:00 UTC` · `v1.3.0` **I18n Support:** Full English/German localization for GUI and Wizard.
- `2025-11-29 00:00 UTC` · `v1.3.0` **LocalizationManager:** Centralized service for dynamic language switching (`orchestrator/utils/localization.py`).
- `2025-11-29 00:00 UTC` · `v1.3.0` **GUI Enhancements:**
    - New Dropdowns for **Task** (LLM, Voice, VLM) and **Quantization** (INT8, INT4, FP16).
    - Added **"Use GPU"** checkbox for NVIDIA Passthrough.
    - Integrated Language Selection Dialog on first start.
    - **SecretsManager:** AES-256 encryption for sensitive API keys.

### Changed
- `2025-11-29 00:00 UTC` · `v1.3.0` **Refactoring:** Centralized text resources in `LocalizationManager`.
- `2025-11-29 00:00 UTC` · `v1.3.0` **Dependencies:** Added `litellm`, `rich`, `psutil` and `cryptography` to core requirements.
- `2025-11-29 00:00 UTC` · `v1.3.0` **Docker:** Removed static builder services in favor of dynamic spawning.

## [1.2.0] - 2025-11-29
**AI Integration Release.** Introduces the Ditto Agent for automated hardware discovery and target generation.

### Added
- `2025-11-29 00:00 UTC` · `v1.2.0` **Ditto AI Agent:** Automated analysis of hardware probes and documentation fetching from SSOT.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Smart Dispatcher:** Implemented dynamic `build.sh` template handling Task and Hardware routing.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Templates:** Added `rkllm_module` and `rknn_module` templates for Rockchip NPU support.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Security:** Added `trivy-infra-scanner` for automated container vulnerability auditing.
- `2025-11-29 00:00 UTC` · `v1.2.0` **NetworkGuard:** Robust connectivity checks and secure downloads.

### Changed
- `2025-11-29 00:00 UTC` · `v1.2.0` **Hardware Probe:** Hardened Windows detection using Native API (C# Injection) for reliable CPU flags.
- `2025-11-29 00:00 UTC` · `v1.2.0` **Pipeline:** Decoupled Python generation logic from Bash scripts.

## [1.1.0] - 2025-11-28
**Architecture Refactoring.** Decouples the core builder from specific target logic to enable universal cross-compilation.

### Changed
- `2025-11-28 00:00 UTC` · `v1.1.0` **Architecture:** Removed hardcoded `TargetArch` enums; Builder is now target-agnostic.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Clean Code:** Extracted inline Python code from Bash scripts into standalone files.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Builder:** Switched to dynamic volume mounting for module execution.

### Fixed
- `2025-11-28 00:00 UTC` · `v1.1.0` **Stability:** Fixed list/set type errors in Windows installer.
- `2025-11-28 00:00 UTC` · `v1.1.0` **Cross-Compilation:** Added missing cross-compilers (`gcc-aarch64`) to Docker templates.

## [1.0.0] - 2025-11-20
**Initial Release.** Establishes the core framework structure and basic Rockchip support.

### Added
- `2025-11-20 00:00 UTC` · `v1.0.0` Core Framework structure (Orchestrator, Builder, Docker Manager).
- `2025-11-20 00:00 UTC` · `v1.0.0` Basic support for Rockchip RK3588/RK3566 cross-compilation.
- `2025-11-20 00:00 UTC` · `v1.0.0` CLI (`llm-cli`) and GUI (`llm-gui`) entry points.

[3.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v2.4.0...v3.0.0
[2.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.7.0...v2.4.0
[1.7.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Smilez1985/LLM_Cross-Compiler_Framework/releases/tag/v1.0.0
