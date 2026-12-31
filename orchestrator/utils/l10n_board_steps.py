#!/usr/bin/env python3
"""
What reaching, probing and supplying a board says, in English and German: the board session, the deploy settings, the
device runtime with its checks, a board's packages and the hardware probe (orchestrator/remote/session.py,
orchestrator/runtime/device/ and orchestrator/runtime/probe_service.py). Sentences of utils/said.py: a window reads them
in its own language, the command line and the log in English.
"""

TEXTS = {
    "en": {
        "brd.inspect": "the device could not be inspected (exit {status}): {said}",
        "brd.no_uid": "the device did not report a user ID",
        "brd.home": "the device user's home folder is not a plain absolute path (letters, digits, ._/- only)",
        "brd.machine":
            "the device reports the machine {machine}, which the device runtime does not support (aarch64, x86_64)",
        "brd.no_build_id": "the build ID or the tarball's sha256 is missing",
        "brd.needs_checks": "a deployment needs the checks of the new build before it becomes current",
        "brd.root": (
            "the SSH user on the device is root: the runtime never runs as root. Deploy as an unprivileged user "
            "({command})"),
        "brd.other_arch": (
            "the device runs {found}, but the build is for {wanted}: probe the device again ({command} --device) "
            "and build for it"),
        "brd.lacks": "the device lacks {tools}, which the deployment needs",
        "brd.no_systemd": (
            "the deploy settings choose the systemd unit, but the device does not run systemd: switch the deploy "
            "settings to the start script (--install user)"),
        "brd.sudo": (
            "the deploy settings choose the systemd unit, but `sudo -n` does not work for this user on the device "
            "(it needs a password or is not allowed). The framework never asks for it during a deployment: allow "
            "sudo without a password for this user, or switch the deploy settings to the start script (--install "
            "user). Nothing was changed"),
        "brd.staging": "could not create a staging folder in {root} (exit {status}): {said}",
        "brd.sig_send": "the signature could not be sent (exit {status}): {said}",
        "brd.no_checked": "the check on the device gave no checked folder",
        "brd.install": "installing on the device failed (exit {status}): {said}",
        "brd.keygen": "the key could not be created on the device (exit {status}): {said}",
        "brd.activate": "switching to the new build failed (exit {status}): {said}",
        "brd.root_path": "the install folder is not a plain absolute path",
        "brd.list": "the runtime builds on the device could not be listed (exit {status}): {said}",
        "brd.prune_person": "Only the person removes runtime builds from a device, in the GUI or at a terminal.",
        "brd.no_audit_removed": "The audit log is not available, so nothing was removed.",
        "brd.audit_removal": "The audit log cannot record the removal; nothing was removed.",
        "brd.unit_needs": "the systemd unit needs the SSH user and the model path in the deploy settings",
        "brd.unit_write":
            "sudo could not write {path} (exit {status}); the runtime is installed for the start script: {said}",
        "brd.unit_enable": "systemctl could not enable {unit} (exit {status}): {said}",
        "brd.unit_start": "systemctl could not start {unit} (exit {status}): {said}",
        "brd.model_path": "the model path on the device is not a plain absolute path",
        "brd.not_build": "the folder to check is not a build folder of the install folder",
        "brd.bench_path": "the benchmark model path is not a plain absolute path",
        "brd.closed": "the connection to the device is closed",
        "brd.cancelled": "the step was cancelled",
        "brd.silent": "no answer from the device within {seconds} s",
        "brd.ssh_failed": "the SSH connection failed: {why}",
        "brd.upload": "the upload failed (exit {status}): {said}",
        "brd.reach": "Could not reach {host}:{port}: {why}",
        "brd.paramiko": "Reaching a device needs the 'paramiko' package.",
        "brd.files_person": "Only the person removes a board's stored files, in the GUI or at a terminal.",
        "brd.no_trash_removed": "The trash is not available; nothing was removed.",
        "brd.host_user": (
            "HOST must be an address or a host name (e.g. 192.168.1.50, fe80::1 without brackets or myboard.local) "
            "and the user an account name"),
        "brd.no_board": "There is no trusted board {device}.",
        "brd.address": (
            "The new address must be an address or a host name (e.g. 192.168.1.50, fe80::1 without brackets or "
            "myboard.local) and the port a number from 1 to 65535."),
        "brd.other_board": (
            "The new host key is the key of the trusted board {label} ({device}); nothing was changed. Change or "
            "remove that board instead."),
        "brd.settings_damaged": "The deploy settings of device {device} cannot be used: {why}",
        "brd.clock_person": "The answer for the board's clock is the person's; it was not changed.",
        "brd.groups_person":
            "The answer for the groups of the board's GPU and NPU is the person's; it was not changed.",
        "brd.device_no_systemd": (
            "Device {device} does not run systemd (its probe reports {init}); the start script is the way to run "
            "the runtime there. The settings were not changed."),
        "brd.unit_confirm": (
            "The systemd unit needs your confirmation that deployments may use sudo on the device; the settings "
            "were not changed."),
        "brd.not_saved": "Could not save the deploy settings: {why}",
        "brd.contact_cancelled": "The contact with the board was cancelled.",
        "brd.not_trusted":
            "{host}:{port} is not trusted yet: probe it first with {command} --device {host} --user USER.",
        "brd.other_device": (
            "{host}:{port} answers with the host key of another device than {device}; probe it again before "
            "deploying to it."),
        "brd.login": "SSH login to {user}@{host} failed: {why}",
        "brd.ssh_host": (
            "{host} is no host name, address or pattern OpenSSH reads (letters, digits, '.', '-', ':', '_' and the "
            "patterns '*', '?', '!')."),
        "brd.ssh_person": "Only the person changes the framework's SSH settings (the GUI or the CLI).",
        "brd.ssh_line": "The settings hold a line the framework never uses: {lines}",
        "brd.ssh_jump": "A ProxyJump or ProxyCommand is added only with your yes after reading what it does.",
        "brd.ssh_same": "The settings of {host} are already these; nothing was changed.",
        "brd.ssh_stale": "The framework's SSH settings file changed since these settings were read; read them again.",
        "brd.ssh_none": "There is no ~/.ssh/config on this computer.",
        "brd.ssh_unread": "~/.ssh/config cannot be read ({why}).",
        "brd.ssh_no_block": "~/.ssh/config has no Host block for {host}.",
        "brd.stopped": "{what} was cancelled.",
        "brd.no_pin": "configs/llama_runtime.yml has no llama_cpp.source (the pinned commit).",
        "brd.key_read": "The host key of {label} could not be read ({error}).",
        "brd.key_other": "The host key of {label} is not the one the person trusted ({fingerprint}); nothing was done.",
        "brd.key_shown": "The device {label} presents another host key than the one shown; nothing was done.",
        "brd.key_login": "The framework's SSH key does not log in to {label} as {user} ({error}).",
        "brd.no_probe": "There is no hardware probe of {label} yet, so its runtime cannot be planned.",
        "brd.settings_bad": "The deploy settings of {label} cannot be used: {why}",
        "brd.no_user": "No unprivileged SSH user is set for {label}.",
        "brd.settings_undeployable": "The deploy settings of {label} cannot be deployed: {why}",
        "brd.no_plan": "No device runtime can be planned for this device: {why}",
        "brd.plan_changed": (
            "The device's runtime plan changed after the person was asked (its probe, the pin or the recipe "
            "changed); nothing was done."),
        "brd.source": "The pinned llama.cpp source: {why}",
        "brd.build": "The device runtime could not be built: {why}",
        "brd.pack": "The device runtime could not be packaged: {why}",
        "brd.not_deployed": "No runtime is deployed to {label} yet.",
        "brd.no_model": "No model on {label} is named for the benchmark.",
        "brd.root_checks": "The SSH user on the device is root; the checks run as an unprivileged user only.",
        "brd.model_bad": "The model path in the deploy settings cannot be used: {why}",
        "brd.model_unread": "There is no readable model at the path the deploy settings name on {label}.",
        "brd.model_untrusted":
            "The model on the device is not a catalog model and running it was not approved; nothing was loaded.",
        "brd.pk.profile": "expected a parsed HardwareProfile of the device",
        "brd.pk.os": (
            "the device runtime is deployed to Linux devices; this profile describes {os}. A Windows PC builds its "
            "own runtime (native build on that PC)"),
        "brd.pk.cpu": (
            "the device runtime is a CPU build for now (Vulkan on a board only after llama-bench shows it beats "
            "the CPU build, decision D8; no CUDA cross builds)"),
        "brd.pk.purpose": "build {build} is a {purpose} build, not a device runtime",
        "brd.pk.linux": "device tarballs hold Linux builds",
        "brd.pk.unchecked": "build {build} did not pass its checks; it is never packaged",
        "brd.pk.manifest": "build {build} does not match its manifest: {problems}",
        "brd.pk.lacks": "build {build} lacks {name}",
        "brd.pk.licence_read":
            "{project}'s licence text cannot be read from the pinned source ({why}); fetch the source again",
        "brd.pk.licence": "the licence file of the source is not {project}'s MIT licence text",
        "brd.pk.libs": "the build lacks {libs}, which its programs need on the device; build it again",
        "brd.id": "a device ID is 16 lower-case hex characters",
        "brd.pk.person": "Only the person deletes device runtime packages, in the GUI or at a terminal.",
        "brd.no_trash_deleted": "The trash is not available; nothing was deleted.",
        "brd.no_audit_deleted": "The audit log is not available, so nothing was deleted.",
        "brd.audit_deletion": "The audit log cannot record the deletion; nothing was deleted.",
        "brd.not_plain": "not a plain file",
        "brd.pk.record": "a deployment record needs the build ID",
        "brd.bp.count": "1 to {most} packages",
        "brd.bp.name": "not a package of the distribution (NAME or NAME=VERSION): {name}",
        "brd.bp.twice": "a package twice",
        "brd.bp.scope": "not a bundle id: {scope}",
        "brd.bp.facts": "the board did not answer its package facts (an older gate: pair it again)",
        "brd.bp.bundle": "no bundle {bundle} in this framework's store, or its manifest does not read: {why}",
        "brd.bp.clock": (
            "without a bundle only the clock keeper fake-hwclock is installed (a bundle names its own packages: "
            "its blocks' system_packages)"),
        "brd.bp.none": "bundle {scope} names no system packages",
        "brd.bp.only": "bundle {scope} names only {names}",
        "brd.bp.manager": (
            "this board's package manager is {manager}; llmcf-install installs packages only with apt and dpkg "
            "(Debian, Ubuntu, Raspberry Pi OS, Armbian, DietPi)"),
        "brd.bp.family": (
            "the board's last package reading names no Debian-family distribution, release and architecture; name "
            "them (--distribution, --release, --arch)"),
        "brd.bp.never": (
            "the board's packages were never read: name its distribution, release and architecture "
            "(--distribution, --release, --arch), or reach the board once"),
        "brd.bp.other_board":
            "this board preload is for {release} on {arch}; the board runs {board_release} on {board_arch}",
        "brd.bp.folder": "no upload folder could be made on the board",
        "brd.bp.taken": "The board preload was not taken in: {why}.",
        "brd.set.user": "the SSH user must be an account name (letters, digits, '_', '.', '-'; at most 32)",
        "brd.set.root": (
            "the runtime never runs as root: use an unprivileged account on the device (on DietPi, for example, "
            "dietpi)"),
        "brd.set.model":
            "the model path on the device may contain letters, digits and ._+/- only and must not start with '-'",
        "brd.set.model_file": "the model path on the device must name a file without '..' or empty parts",
        "brd.set.install": "install must be one of {known}",
        "brd.set.port": "the port must be a number from {low} to {high}",
        "brd.set.stamp": "sudo_confirmed_at must be a UTC time stamp",
        "brd.set.kv": "the KV cache must be one of {known} (or automatic)",
        "brd.set.clock": "clock_from_pc must be yes or no",
        "brd.set.account": "the server's account must be one of {known}",
        "brd.set.groups": "device_groups must be yes or no",
        "brd.set.clock_stamp": "clock_answered_at must be a UTC time stamp",
        "brd.set.mapping": "the deploy settings are not a mapping",
        "brd.set.unknown": "the deploy settings have unknown fields: {fields}",
        "brd.set.needs_systemd": (
            "the systemd unit needs a device whose probe reports INIT_SYSTEM=systemd (this one reports {init}); "
            "use the start script (install user) or probe the device again"),
        "brd.set.needs_yes": (
            "the systemd unit is written with sudo on the device, which needs your explicit confirmation in the "
            "deploy settings ({command})"),
        "brd.set.needs_model": "the systemd unit serves one model: set its path on the device with --model",
        "brd.rec.label": "a device label has 1 to 64 printable characters",
        "brd.rec.id": "a device id is 16 lower-case hex characters",
        "brd.rec.fingerprint": "the fingerprint does not belong to the device id",
        "brd.rec.host": "the host is not a host name or an IP address",
        "brd.rec.port": "the port is not between 1 and 65535",
        "brd.rec.user": "the user is not an account name",
        "brd.rec.type": "the key type is not an SSH key type",
        "brd.rec.when": "the record does not say when and where the person trusted the device",
        "brd.rec.paired": "paired is true or false",
        "brd.rec.most": "at most {most} devices are kept; remove one first",
        "brd.rec.other": "the new host key belongs to another trusted device",
        "brd.rec.copy": "the copied deploy record does not read back",
        "brd.rec.large": "the device records are too large",
        "brd.other_device_short": "{host}:{port} answers with the host key of another device than {device}.",
        "brd.probe.id": "'{id}' is not a probe id (a probe id is 'local' or 16 hex characters).",
        "brd.probe.damaged": "The stored probe {id} is damaged and cannot be read.",
        "brd.probe.none": "There is no probe {id}.",
        "brd.probe.large": "The probe file is larger than {limit} KiB; it is not a probe file.",
        "brd.probe.file": "The file is not a hardware probe the framework can read: {why}",
        "brd.probe.board_local": "A board's probe cannot be stored as this computer's.",
        "brd.probe.store": "The probe could not be stored: {why}",
        "brd.probe.unread": "The probe file cannot be read: {why}",
        "brd.probe.store_local": "The probe ran, but storing it as this computer's probe failed ({why}).",
        "brd.probe.py_slow": "The Python probe did not finish within {seconds} s.",
        "brd.probe.py_failed": "The Python probe failed ({error}).",
        "brd.probe.no_script": "The fallback probe script is missing from this installation.",
        "brd.probe.slow": "The probe script did not finish within {seconds} s.",
        "brd.probe.failed": "The probe script failed ({error}).",
        "brd.probe.no_file": "The probe script ran but wrote no file.",
        "brd.probe.unreadable": "The probe script wrote a file the framework cannot read: {why}",
        "brd.ses.size": "the device did not say the size of the file (exit {status})",
        "brd.ses.write": "the device could not write the file (exit {status})",
        "brd.ses.key_read": "Could not read the host key of {host}{because}",
        "brd.ses.not_trusted": "The device {host} is not trusted yet: confirm its host key fingerprint first.",
        "brd.other_device_short_at": "{address} answers with the host key of another device than {device}.",
        "brd.ses.other_key":
            "The device {host} now presents another host key than the one shown ({found}, not {shown})",
        "brd.ses.login": "SSH login to {user}@{host} failed{because}",
        "brd.ses.login_key": (
            "The device {host} answered the login with another host key ({found}) than the one checked just before "
            "({checked}): the login was closed."),
        "brd.ses.fp_paramiko": (
            "Checking the host key of {host} against the fingerprint shown needs the 'paramiko' package (OpenSSH "
            "checks it against known_hosts only)."),
        "brd.ses.id_paramiko": (
            "Checking that {host} is the board meant needs the 'paramiko' package (OpenSSH checks the host key "
            "against known_hosts only)."),
        "brd.ses.not_connected": "There is no connection to {host}: the session is not logged in.",
        "brd.ses.gated": (
            "The framework's key on this board runs only llmcf's operations; only llmcf's operations reach a board "
            "whose key runs only the gate."),
        "brd.ses.gated_why": "The framework's key on this board runs only llmcf's operations; {why}.",
        "brd.ses.gated_again": (
            "The framework's key on this board runs only llmcf's operations; this step could not be sent again. "
            "Try it once more."),
        "brd.ses.folder": "Could not create a folder on the device (its answer is in the device output).",
        "brd.ses.wait": "The board did not answer again within {seconds} s ({code})",
        "brd.ses.unknown": (
            "The connection to the board dropped during this step. The board answers again, but whether the step "
            "ran there is unknown, so it is not repeated."),
        "brd.ses.rename": "The file arrived, but could not be renamed on the device.",
        "brd.ses.damaged": "The file arrived damaged twice (its sha256 on the device differs).",
        "brd.ses.upload": "The upload to {host} failed: {why}",
        "brd.ses.folder_gone": "The board answers again, but the upload folder is gone (the board restarted).",
        "brd.ses.job_start": "The job could not be started on the device (its answer is in the device output).",
        "brd.ses.job_follow":
            "The board answers again, but the job cannot be followed (its answer is in the device output).",
        "brd.ses.job_gone": "The board restarted during the job (its folder is gone).",
        "brd.ses.job_slow": "The job did not finish on the device within {seconds} s.",
        "brd.ses.job_lost": "The job on {host} could not be followed: {why}",
        "brd.engine_account":
            "the engines' account could not be set up on the board: {why}. Nothing of the runtime was changed",
        "brd.engine.foreign": "the board already has an account {account} the framework did not make",
        "brd.engine.make": "the board could not make the account {account}",
        "brd.engine.group": "the board could not make the group {group} or add the account to it",
        "brd.engine.cannot_read": (
            "the engines' account ({account}) cannot read the model {model}: put it into {folder}, which every "
            "account on the board can read."),
        "brd.engine.cannot_read_kept": "{why} Nothing of the runtime was changed",
        "brd.engine.bench_model": "of the benchmark",
        "brd.check": "the check on the device failed (exit {status}): {said}",
        "brd.check_unsigned": (
            "the check on the device failed (exit {status}): {said} (the framework could not sign it: its secrets "
            "store, which holds the signing key, is not available)"),
        "brd.do.staging": "creating a private staging folder on the device ...",
        "brd.do.upload": "uploading {name} ...",
        "brd.do.check": "checking the tarball's signature and every file on the device ...",
        "brd.do.install": "installing next to the active build ...",
        "brd.do.key": "creating the API key on the device (umask 077) ...",
        "brd.do.verify": "checking the new build on the device before it becomes active ...",
        "brd.do.unit": "installing the systemd unit {unit} (sudo -n) ...",
        "brd.do.unit_helper": "installing the systemd unit {unit} (sudo -n, llmcf's root helper) ...",
        "brd.do.source": "fetching the pinned llama.cpp source",
        "brd.do.build": "building llama.cpp for {label} in the builder container",
        "brd.do.unsigned": "The runtime is sent unsigned: {why}.",
        "brd.do.preload_scope": "The preload was made for {made}; it is taken in for {scope}.",
        "brd.do.preload_copy": "Copying the board preload ({size} KiB) to the board...",
        "brd.note.same": "this build was already the active one; its files were replaced by the same, checked files",
        "brd.note.stays": "the previous build {build} stays active",
        "brd.note.none_active": "nothing was activated",
        "brd.note.failed_kept": (
            "{state}; the new build failed its checks. It was on the device before, as an older build, so it stays "
            "there with the same, checked files"),
        "brd.note.failed_removed": "{state}; the new build failed its checks and was removed from the device",
        "brd.note.older": (
            "{count} older runtime build(s) stay on the device ({size}); the framework removes none by itself. "
            "Only the person removes them, from the full list: {command}"),
        "brd.note.start": "start the server with: {command}",
        "brd.note.start_kv": "start the server with: {command} (KV cache {kv}, from the deploy settings)",
        "brd.note.old_unit": (
            "a systemd unit of an earlier deployment is still installed ({path}); it starts the new build after "
            "its next restart. To remove it: {command}"),
        "brd.note.running": (
            "a server started with the start script is still running the previous build; restart it to use the new "
            "one ({script} stop, then start)"),
        "brd.note.joined":
            "your account joined {group} (the server's key); a new group counts from your next sign-in on the board",
        "brd.note.joined_devices": (
            "your account joined {group} (the server's key, and the groups of the GPU and the NPU); a new group "
            "counts from your next sign-in on the board"),
        "brd.note.not_joined": "your account could not join {group}: it cannot read the server's key",
        "brd.note.no_devices": (
            "your account is not in the groups of the board's GPU or NPU, so a program you start yourself may only "
            "use the CPU; the board's deploy settings can add it"),
        "brd.note.unit_waits": "{unit} is enabled; it starts once the model is at {model} (then: {command})",
        "brd.c.missing": "missing on the device: {names}",
        "brd.c.key_guarded": (
            "the framework's key runs only llmcf's operations (gate {version}); its line lives in a root-owned "
            "file the account cannot change, and the board runs only what the framework's key signed"),
        "brd.c.key_own_file": (
            "the framework's key runs only llmcf's operations (gate {version}), but its line lives in the "
            "account's own authorized_keys: pair the board again with its password"),
        "brd.c.key_no_signing": (
            "the framework's key runs only llmcf's operations (gate {version}), but the board holds no root-owned "
            "signing key of the framework: pair the board again with its password"),
        "brd.c.key_open": (
            "the framework's key on this board is not restricted (it runs anything the account may run): pair the "
            "board again or deploy to restrict it"),
        "brd.c.version": "{name} --version failed (exit {status}): {said}",
        "brd.c.version_sigill": (
            "{name} --version failed (exit {status}); SIGILL: the CPU baseline of the build is wrong for this CPU: "
            "{said}"),
        "brd.c.other_build":
            "{name} reports build {build}, commit {commit}; the pin is build {pin_build}, commit {pin_commit}",
        "brd.c.list_devices": "llama-bench --list-devices failed (exit {status}): {said}",
        "brd.c.cpu_only": "CPU only",
        "brd.c.planned": "planned {planned}, found {found}",
        "brd.c.tools_ok": "llama-server refuses --tools (built without subprocess support)",
        "brd.c.tools": "llama-server did not refuse --tools (exit {status}): {said}",
        "brd.c.no_model": "no model on the device was given for the short llama-bench run (--bench-model)",
        "brd.c.untrusted": "the model is not a catalog model and running it was not allowed; not loaded (decision D23)",
        "brd.c.bench_failed": "llama-bench failed on the device (exit {status}): {said}",
        "brd.c.bench_sigill": (
            "llama-bench failed on the device (exit {status}); SIGILL: the CPU baseline of the build is wrong for "
            "this CPU: {said}"),
        "brd.c.bench_timeout": (
            "llama-bench failed on the device (exit {status}); the board's time limit of {seconds} s stopped it: "
            "{said}"),
        "brd.c.bench_json": "llama-bench wrote no usable JSON: {why}",
        "brd.c.no_active": "no active build in {folder}",
        "brd.c.p_programs": "the programs do not start",
        "brd.c.p_key": "the server's key cannot be read (group {group})",
        "brd.c.p_model": "the model {model} cannot be read",
        "brd.c.p_not_run": "the check did not run: {said}",
        "brd.c.person": "as your account on the board: {result}",
        "brd.c.p_ok_programs": "the programs start ({folder})",
        "brd.c.p_ok_key": "the server's key can be read",
        "brd.c.p_ok_model": "the model can be read",
        "brd.c.not_measured": "the board was not measured: the short benchmark did not pass",
        "brd.c.unmeasured": "the board could not be measured: {why}",
        "brd.c.limits_unwritten": "{reason}; the limits could not be written to the board for its start script",
        "brd.no_init": "no init system",
        "brd.no_output": "no output",
        "brd.what.contact": "The contact with the device",
        "brd.what.build": "The build",
        "brd.what.deploy": "The deploy",
        "brd.what.checks": "The checks",
        "brd.what.probe": "The probe",
        "brd.what.step": "The step",
        "brd.device_said": "{what} on {label} failed; the details from the device are kept apart as external text.",
        "brd.unusable": "The device {label} cannot be used now ({reason}).",
        "brd.not_known": (
            "{host}:{port} is not trusted yet (its host key is {status}). Trust it with '{command} deploy run' or "
            "'{command} scan --device', which "
            "show the fingerprint for you to compare."),
        "brd.own_account": (
            "The framework signs in to this board as its own account {account} from now on. This step had started "
            "with your account and stopped there: run it again."),
        "brd.server_switched": (
            "The framework reaches the board through {server} on port {port} from now on, as device {device_id}."),
        "brd.switched": (
            "The board now runs OpenSSH on port {port} with the root-owned key line; the framework reaches it "
            "there from now on, as device {device_id}. This step ran over Dropbear and stopped there: run it again."),
        "brd.switched_moved": (
            "The board now runs OpenSSH on port {port} with the root-owned key line; the framework reaches it "
            "there from now on, as device {device_id} (its data moved there from {old_id}). This step ran over "
            "Dropbear and stopped there: run it again."),
        "brd.pk.arch": "the build is for {arch}, not a device architecture",
        "brd.pk.arch_unknown": "an unknown architecture",
        "brd.take.not_in_home": "the file is not in the board account's home",
        "brd.take.no_file": "there is no such file",
        "brd.take.not_tar": "it is not a readable .tar.gz",
        "brd.take.entry": "it holds an entry a board preload never has",
        "brd.take.unpack": "it could not be unpacked",
        "brd.take.kind": "it is not a board preload of packages",
        "brd.take.damaged": "a file does not match its SHA256SUMS (copy it again)",
        "brd.take.no": "the board did not take it",
        "brd.ses.cancelled": "The session was cancelled.",
        "brd.ses.because_local": ": a problem on this computer, not on the board ({detail}; {code}).",
        "brd.ses.via": (
            "The framework's SSH settings reach {host} through a jump host or a proxy command, which only the "
            "OpenSSH client can do, and {why}."),
        "brd.ses.via_none": "this computer has no OpenSSH client (ssh), and paramiko reads no SSH settings file",
        "brd.ses.via_password":
            "OpenSSH never asks for a password: log in with the framework key (pair the board first)",
        "brd.ses.via_bound": (
            "OpenSSH checks the host key against the framework's known_hosts only, so this step, which is bound to "
            "the fingerprint or the board shown, cannot go through it"),
        "brd.probe.fallback": "{why} Using the fallback script.",
        "brd.probe.fallback_detail": "{why} ({detail}) Using the fallback script.",
        "brd.probe.both": "{first} {second}",
    },
    "de": {
        "brd.inspect": "das Gerät ließ sich nicht untersuchen (exit {status}): {said}",
        "brd.no_uid": "das Gerät hat keine Benutzer-ID gemeldet",
        "brd.home": (
            "der Home-Ordner des Benutzers auf dem Gerät ist kein einfacher absoluter Pfad (nur Buchstaben, "
            "Ziffern, ._/-)"),
        "brd.machine":
            "das Gerät meldet die Maschine {machine}, die die Geräte-Runtime nicht unterstützt (aarch64, x86_64)",
        "brd.no_build_id": "die Build-ID oder der sha256 des Tarballs fehlt",
        "brd.needs_checks": "ein Deployment braucht die Prüfungen des neuen Builds, bevor er aktiv wird",
        "brd.root": (
            "der SSH-Benutzer auf dem Gerät ist root: Die Runtime läuft nie als root. Das Deployment braucht einen "
            "Benutzer ohne Root-Rechte ({command})"),
        "brd.other_arch": (
            "das Gerät läuft mit {found}, der Build ist aber für {wanted}: neu proben ({command} --device) und "
            "dafür bauen"),
        "brd.lacks": "dem Gerät fehlt, was das Deployment braucht: {tools}",
        "brd.no_systemd": (
            "die Deploy-Einstellungen wählen die systemd-Unit, das Gerät läuft aber ohne systemd: in den "
            "Deploy-Einstellungen auf das Startskript umstellen (--install user)"),
        "brd.sudo": (
            "die Deploy-Einstellungen wählen die systemd-Unit, `sudo -n` geht für diesen Benutzer auf dem Gerät "
            "aber nicht (es braucht ein Passwort oder ist nicht erlaubt). Das Framework fragt beim Deployment nie "
            "danach: sudo ohne Passwort für diesen Benutzer erlauben oder in den Deploy-Einstellungen auf das "
            "Startskript umstellen (--install user). Geändert wurde nichts"),
        "brd.staging": "in {root} ließ sich kein Zwischenordner anlegen (exit {status}): {said}",
        "brd.sig_send": "die Signatur ließ sich nicht senden (exit {status}): {said}",
        "brd.no_checked": "die Prüfung auf dem Gerät hat keinen geprüften Ordner genannt",
        "brd.install": "die Installation auf dem Gerät ist gescheitert (exit {status}): {said}",
        "brd.keygen": "der Schlüssel ließ sich auf dem Gerät nicht erzeugen (exit {status}): {said}",
        "brd.activate": "der Wechsel auf den neuen Build ist gescheitert (exit {status}): {said}",
        "brd.root_path": "der Installationsordner ist kein einfacher absoluter Pfad",
        "brd.list": "die Runtime-Builds auf dem Gerät ließen sich nicht auflisten (exit {status}): {said}",
        "brd.prune_person": "Nur die Person entfernt Runtime-Builds von einem Gerät, in der GUI oder am Terminal.",
        "brd.no_audit_removed": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts entfernt.",
        "brd.audit_removal": "Das Audit-Log kann die Löschung nicht festhalten; es wurde nichts entfernt.",
        "brd.unit_needs": "die systemd-Unit braucht den SSH-Benutzer und den Modellpfad aus den Deploy-Einstellungen",
        "brd.unit_write": (
            "sudo konnte {path} nicht schreiben (exit {status}); die Runtime ist für das Startskript installiert: "
            "{said}"),
        "brd.unit_enable": "systemctl konnte {unit} nicht aktivieren (exit {status}): {said}",
        "brd.unit_start": "systemctl konnte {unit} nicht starten (exit {status}): {said}",
        "brd.model_path": "der Modellpfad auf dem Gerät ist kein einfacher absoluter Pfad",
        "brd.not_build": "der Ordner zum Prüfen ist kein Build-Ordner des Installationsordners",
        "brd.bench_path": "der Modellpfad des Benchmarks ist kein einfacher absoluter Pfad",
        "brd.closed": "die Verbindung zum Gerät ist geschlossen",
        "brd.cancelled": "der Schritt wurde abgebrochen",
        "brd.silent": "keine Antwort vom Gerät innerhalb von {seconds} s",
        "brd.ssh_failed": "die SSH-Verbindung ist gescheitert: {why}",
        "brd.upload": "der Upload ist gescheitert (exit {status}): {said}",
        "brd.reach": "{host}:{port} ließ sich nicht erreichen: {why}",
        "brd.paramiko": "Ein Gerät zu erreichen braucht das Paket 'paramiko'.",
        "brd.files_person":
            "Nur die Person entfernt die gespeicherten Dateien eines Boards, in der GUI oder am Terminal.",
        "brd.no_trash_removed": "Der Papierkorb ist nicht verfügbar; es wurde nichts entfernt.",
        "brd.host_user": (
            "HOST muss eine Adresse oder ein Hostname sein (z. B. 192.168.1.50, fe80::1 ohne Klammern oder "
            "myboard.local) und der Benutzer ein Kontoname"),
        "brd.no_board": "Es gibt kein vertrautes Board {device}.",
        "brd.address": (
            "Die neue Adresse muss eine Adresse oder ein Hostname sein (z. B. 192.168.1.50, fe80::1 ohne Klammern "
            "oder myboard.local) und der Port eine Zahl von 1 bis 65535."),
        "brd.other_board": (
            "Der neue Host-Schlüssel ist der des vertrauten Boards {label} ({device}); geändert wurde nichts. "
            "Ändere oder entferne stattdessen dieses Board."),
        "brd.settings_damaged": "Die Deploy-Einstellungen des Geräts {device} sind nicht verwendbar: {why}",
        "brd.clock_person": "Die Antwort zur Uhr des Boards gibt die Person; sie wurde nicht geändert.",
        "brd.groups_person":
            "Die Antwort zu den Gruppen von GPU und NPU des Boards gibt die Person; sie wurde nicht geändert.",
        "brd.device_no_systemd": (
            "Das Gerät {device} läuft ohne systemd (seine Probe meldet {init}); dort startet das Startskript die "
            "Runtime. Die Einstellungen wurden nicht geändert."),
        "brd.unit_confirm": (
            "Die systemd-Unit braucht deine Bestätigung, dass Deployments auf dem Gerät sudo verwenden dürfen; die "
            "Einstellungen wurden nicht geändert."),
        "brd.not_saved": "Die Deploy-Einstellungen ließen sich nicht speichern: {why}",
        "brd.contact_cancelled": "Der Kontakt mit dem Board wurde abgebrochen.",
        "brd.not_trusted":
            "{host}:{port} ist noch nicht vertraut: zuerst proben mit {command} --device {host} --user USER.",
        "brd.other_device": (
            "{host}:{port} antwortet mit dem Host-Schlüssel eines anderen Geräts als {device}; vor einem "
            "Deployment neu proben."),
        "brd.login": "Die SSH-Anmeldung an {user}@{host} ist gescheitert: {why}",
        "brd.ssh_host": (
            "{host} ist kein Hostname, keine Adresse und kein Muster, das OpenSSH liest (Buchstaben, Ziffern, '.', "
            "'-', ':', '_' und die Muster '*', '?', '!')."),
        "brd.ssh_person": "Nur die Person ändert die SSH-Einstellungen des Frameworks (in der GUI oder der CLI).",
        "brd.ssh_line": "Die Einstellungen enthalten eine Zeile, die das Framework nie verwendet: {lines}",
        "brd.ssh_jump":
            "Ein ProxyJump oder ProxyCommand kommt nur mit deinem Ja dazu, nachdem du gelesen hast, was er tut.",
        "brd.ssh_same": "Die Einstellungen von {host} sind schon so; geändert wurde nichts.",
        "brd.ssh_stale": (
            "Die Datei mit den SSH-Einstellungen des Frameworks hat sich seit dem Lesen geändert; lies die "
            "Einstellungen neu ein."),
        "brd.ssh_none": "Auf diesem Computer gibt es keine ~/.ssh/config.",
        "brd.ssh_unread": "~/.ssh/config ist nicht lesbar ({why}).",
        "brd.ssh_no_block": "~/.ssh/config hat keinen Host-Block für {host}.",
        "brd.stopped": "{what} wurde abgebrochen.",
        "brd.no_pin": "configs/llama_runtime.yml hat kein llama_cpp.source (den festgelegten Commit).",
        "brd.key_read": "Der Host-Schlüssel von {label} ließ sich nicht lesen ({error}).",
        "brd.key_other": (
            "Der Host-Schlüssel von {label} ist nicht der, dem die Person vertraut hat ({fingerprint}); es wurde "
            "nichts getan."),
        "brd.key_shown":
            "Das Gerät {label} zeigt einen anderen Host-Schlüssel als den angezeigten; es wurde nichts getan.",
        "brd.key_login": "Der SSH-Schlüssel des Frameworks meldet sich an {label} nicht als {user} an ({error}).",
        "brd.no_probe": "Von {label} gibt es noch keine Hardware-Probe, deshalb lässt sich seine Runtime nicht planen.",
        "brd.settings_bad": "Die Deploy-Einstellungen von {label} sind nicht verwendbar: {why}",
        "brd.no_user": "Für {label} ist kein SSH-Benutzer ohne Root-Rechte eingetragen.",
        "brd.settings_undeployable": "Mit den Deploy-Einstellungen von {label} geht kein Deployment: {why}",
        "brd.no_plan": "Für dieses Gerät lässt sich keine Runtime planen: {why}",
        "brd.plan_changed": (
            "Der Plan der Runtime des Geräts hat sich geändert, nachdem die Person gefragt wurde (seine Probe, der "
            "festgelegte Commit oder das Rezept); es wurde nichts getan."),
        "brd.source": "Der festgelegte Quelltext von llama.cpp: {why}",
        "brd.build": "Die Runtime des Geräts ließ sich nicht bauen: {why}",
        "brd.pack": "Die Runtime des Geräts ließ sich nicht verpacken: {why}",
        "brd.not_deployed": "Auf {label} ist noch keine Runtime installiert.",
        "brd.no_model": "Für den Benchmark ist kein Modell auf {label} genannt.",
        "brd.root_checks": (
            "Der SSH-Benutzer auf dem Gerät ist root; die Prüfungen laufen nur unter einem Benutzer ohne "
            "Root-Rechte."),
        "brd.model_bad": "Der Modellpfad in den Deploy-Einstellungen ist nicht verwendbar: {why}",
        "brd.model_unread": "Unter dem Pfad aus den Deploy-Einstellungen gibt es auf {label} kein lesbares Modell.",
        "brd.model_untrusted": (
            "Das Modell auf dem Gerät ist kein Katalogmodell und seine Ausführung wurde nicht genehmigt; es wurde "
            "nichts geladen."),
        "brd.pk.profile": "erwartet wird ein gelesenes HardwareProfile des Geräts",
        "brd.pk.os": (
            "die Geräte-Runtime geht auf Linux-Geräte; dieses Profil beschreibt {os}. Ein Windows-PC baut seine "
            "eigene Runtime (nativer Build auf diesem PC)"),
        "brd.pk.cpu": (
            "die Geräte-Runtime ist vorerst ein CPU-Build (Vulkan auf einem Board erst, wenn llama-bench zeigt, "
            "dass es den CPU-Build schlägt, Entscheidung D8; keine CUDA-Cross-Builds)"),
        "brd.pk.purpose": "Build {build} ist ein Build für {purpose}, keine Geräte-Runtime",
        "brd.pk.linux": "Geräte-Tarballs enthalten Linux-Builds",
        "brd.pk.unchecked": "Build {build} hat seine Prüfungen nicht bestanden; er wird nie verpackt",
        "brd.pk.manifest": "Build {build} passt nicht zu seinem Manifest: {problems}",
        "brd.pk.lacks": "Build {build} fehlt {name}",
        "brd.pk.licence_read": (
            "der Lizenztext von {project} ist aus dem festgelegten Quelltext nicht lesbar ({why}); den Quelltext "
            "neu laden"),
        "brd.pk.licence": "die Lizenzdatei des Quelltexts ist nicht der MIT-Lizenztext von {project}",
        "brd.pk.libs": "dem Build fehlt, was seine Programme auf dem Gerät brauchen: {libs}; neu bauen",
        "brd.id": "eine Geräte-ID besteht aus 16 kleinen Hex-Zeichen",
        "brd.pk.person": "Nur die Person löscht Pakete der Geräte-Runtime, in der GUI oder am Terminal.",
        "brd.no_trash_deleted": "Der Papierkorb ist nicht verfügbar; es wurde nichts gelöscht.",
        "brd.no_audit_deleted": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "brd.audit_deletion": "Das Audit-Log kann die Löschung nicht festhalten; es wurde nichts gelöscht.",
        "brd.not_plain": "keine einfache Datei",
        "brd.pk.record": "ein Deployment-Eintrag braucht die Build-ID",
        "brd.bp.count": "1 bis {most} Pakete",
        "brd.bp.name": "kein Paket der Distribution (NAME oder NAME=VERSION): {name}",
        "brd.bp.twice": "ein Paket kommt doppelt vor",
        "brd.bp.scope": "keine Bundle-ID: {scope}",
        "brd.bp.facts": "das Board hat seine Paketangaben nicht beantwortet (ein älteres Gate: neu koppeln)",
        "brd.bp.bundle":
            "kein Bundle {bundle} im Speicher dieses Frameworks, oder sein Manifest ist nicht lesbar: {why}",
        "brd.bp.clock": (
            "ohne Bundle wird nur der Uhrenhalter fake-hwclock installiert (ein Bundle nennt seine Pakete selbst: "
            "system_packages seiner Blöcke)"),
        "brd.bp.none": "Bundle {scope} nennt keine Systempakete",
        "brd.bp.only": "Bundle {scope} nennt nur {names}",
        "brd.bp.manager": (
            "die Paketverwaltung dieses Boards ist {manager}; llmcf-install installiert Pakete nur mit apt und "
            "dpkg (Debian, Ubuntu, Raspberry Pi OS, Armbian, DietPi)"),
        "brd.bp.family": (
            "die letzte Paketabfrage des Boards nennt keine Distribution der Debian-Familie mit Release und "
            "Architektur; bitte angeben (--distribution, --release, --arch)"),
        "brd.bp.never": (
            "die Pakete des Boards wurden nie gelesen: seine Distribution, sein Release und seine Architektur "
            "angeben (--distribution, --release, --arch) oder das Board einmal erreichen"),
        "brd.bp.other_board": (
            "dieses Board-Preload ist für {release} auf {arch}; auf dem Board läuft {board_release} auf "
            "{board_arch}"),
        "brd.bp.folder": "auf dem Board ließ sich kein Upload-Ordner anlegen",
        "brd.bp.taken": "Das Board-Preload wurde nicht übernommen: {why}.",
        "brd.set.user": "der SSH-Benutzer muss ein Kontoname sein (Buchstaben, Ziffern, '_', '.', '-'; höchstens 32)",
        "brd.set.root": (
            "die Runtime läuft nie als root: nimm ein Konto ohne Root-Rechte auf dem Gerät (unter DietPi zum "
            "Beispiel dietpi)"),
        "brd.set.model": (
            "der Modellpfad auf dem Gerät darf nur Buchstaben, Ziffern und ._+/- enthalten und nicht mit '-' "
            "beginnen"),
        "brd.set.model_file": "der Modellpfad auf dem Gerät muss eine Datei nennen, ohne '..' und ohne leere Teile",
        "brd.set.install": "install muss eines von {known} sein",
        "brd.set.port": "der Port muss eine Zahl von {low} bis {high} sein",
        "brd.set.stamp": "sudo_confirmed_at muss ein UTC-Zeitstempel sein",
        "brd.set.kv": "der KV-Cache muss einer von {known} sein (oder automatisch)",
        "brd.set.clock": "clock_from_pc muss ja oder nein sein",
        "brd.set.account": "das Konto des Servers muss eines von {known} sein",
        "brd.set.groups": "device_groups muss ja oder nein sein",
        "brd.set.clock_stamp": "clock_answered_at muss ein UTC-Zeitstempel sein",
        "brd.set.mapping": "die Deploy-Einstellungen sind keine Zuordnung",
        "brd.set.unknown": "die Deploy-Einstellungen haben unbekannte Felder: {fields}",
        "brd.set.needs_systemd": (
            "die systemd-Unit braucht ein Gerät, dessen Probe INIT_SYSTEM=systemd meldet (dieses meldet {init}); "
            "nimm das Startskript (install user) oder probe das Gerät neu"),
        "brd.set.needs_yes": (
            "die systemd-Unit wird auf dem Gerät mit sudo geschrieben; dafür braucht es deine ausdrückliche "
            "Bestätigung in den Deploy-Einstellungen ({command})"),
        "brd.set.needs_model": "die systemd-Unit bedient ein Modell: seinen Pfad auf dem Gerät mit --model eintragen",
        "brd.rec.label": "ein Gerätename hat 1 bis 64 druckbare Zeichen",
        "brd.rec.id": "eine Geräte-ID besteht aus 16 kleinen Hex-Zeichen",
        "brd.rec.fingerprint": "der Fingerabdruck gehört nicht zur Geräte-ID",
        "brd.rec.host": "der Host ist kein Hostname und keine IP-Adresse",
        "brd.rec.port": "der Port liegt nicht zwischen 1 und 65535",
        "brd.rec.user": "der Benutzer ist kein Kontoname",
        "brd.rec.type": "der Schlüsseltyp ist kein SSH-Schlüsseltyp",
        "brd.rec.when": "der Eintrag sagt nicht, wann und wo die Person dem Gerät vertraut hat",
        "brd.rec.paired": "paired ist true oder false",
        "brd.rec.most": "höchstens {most} Geräte werden behalten; zuerst eines entfernen",
        "brd.rec.other": "der neue Host-Schlüssel gehört zu einem anderen vertrauten Gerät",
        "brd.rec.copy": "der kopierte Deploy-Eintrag ließ sich nicht wieder lesen",
        "brd.rec.large": "die Geräteeinträge sind zu groß",
        "brd.other_device_short": "{host}:{port} antwortet mit dem Host-Schlüssel eines anderen Geräts als {device}.",
        "brd.probe.id": "'{id}' ist keine Proben-ID (sie ist 'local' oder besteht aus 16 Hex-Zeichen).",
        "brd.probe.damaged": "Die gespeicherte Probe {id} ist beschädigt und nicht lesbar.",
        "brd.probe.none": "Es gibt keine Probe {id}.",
        "brd.probe.large": "Die Datei ist größer als {limit} KiB; sie ist keine Probendatei.",
        "brd.probe.file": "Die Datei ist keine Hardware-Probe, die das Framework lesen kann: {why}",
        "brd.probe.board_local": "Die Probe eines Boards lässt sich nicht als die dieses Computers speichern.",
        "brd.probe.store": "Die Probe ließ sich nicht speichern: {why}",
        "brd.probe.unread": "Die Probendatei ist nicht lesbar: {why}",
        "brd.probe.store_local":
            "Die Probe ist gelaufen, ließ sich aber nicht als die dieses Computers speichern ({why}).",
        "brd.probe.py_slow": "Die Python-Probe wurde nicht innerhalb von {seconds} s fertig.",
        "brd.probe.py_failed": "Die Python-Probe ist gescheitert ({error}).",
        "brd.probe.no_script": "Das Ersatzskript der Probe fehlt in dieser Installation.",
        "brd.probe.slow": "Das Probenskript wurde nicht innerhalb von {seconds} s fertig.",
        "brd.probe.failed": "Das Probenskript ist gescheitert ({error}).",
        "brd.probe.no_file": "Das Probenskript ist gelaufen, hat aber keine Datei geschrieben.",
        "brd.probe.unreadable":
            "Das Probenskript hat eine Datei geschrieben, die das Framework nicht lesen kann: {why}",
        "brd.ses.size": "das Gerät hat die Größe der Datei nicht genannt (exit {status})",
        "brd.ses.write": "das Gerät konnte die Datei nicht schreiben (exit {status})",
        "brd.ses.key_read": "Der Host-Schlüssel von {host} ließ sich nicht lesen{because}",
        "brd.ses.not_trusted":
            "Dem Gerät {host} wird noch nicht vertraut: zuerst den Fingerabdruck seines Host-Schlüssels bestätigen.",
        "brd.other_device_short_at": "{address} antwortet mit dem Host-Schlüssel eines anderen Geräts als {device}.",
        "brd.ses.other_key":
            "Das Gerät {host} zeigt jetzt einen anderen Host-Schlüssel als den angezeigten ({found}, nicht {shown})",
        "brd.ses.login": "Die SSH-Anmeldung an {user}@{host} ist gescheitert{because}",
        "brd.ses.login_key": (
            "Das Gerät {host} hat die Anmeldung mit einem anderen Host-Schlüssel ({found}) beantwortet als dem "
            "kurz davor geprüften ({checked}): Die Anmeldung wurde geschlossen."),
        "brd.ses.fp_paramiko": (
            "Den Host-Schlüssel von {host} mit dem angezeigten Fingerabdruck zu vergleichen braucht das Paket "
            "'paramiko' (OpenSSH prüft ihn nur gegen known_hosts)."),
        "brd.ses.id_paramiko": (
            "Zu prüfen, ob {host} das gemeinte Board ist, braucht das Paket 'paramiko' (OpenSSH prüft den "
            "Host-Schlüssel nur gegen known_hosts)."),
        "brd.ses.not_connected": "Es gibt keine Verbindung zu {host}: Die Sitzung ist nicht angemeldet.",
        "brd.ses.gated": (
            "Der Schlüssel des Frameworks führt auf diesem Board nur dessen Vorgänge aus; ein Board, dessen "
            "Schlüssel nur das Gate ausführt, erreichen nur sie."),
        "brd.ses.gated_why":
            "Der Schlüssel des Frameworks führt auf diesem Board nur dessen Vorgänge aus; {why}.",
        "brd.ses.gated_again": (
            "Der Schlüssel des Frameworks führt auf diesem Board nur dessen Vorgänge aus; dieser Schritt "
            "ließ sich nicht noch einmal senden. Bitte noch einmal versuchen."),
        "brd.ses.folder":
            "Auf dem Gerät ließ sich kein Ordner anlegen (seine Antwort steht in der Ausgabe des Geräts).",
        "brd.ses.wait": "Das Board hat innerhalb von {seconds} s nicht wieder geantwortet ({code})",
        "brd.ses.unknown": (
            "Die Verbindung zum Board ist während dieses Schritts abgebrochen. Das Board antwortet wieder; ob der "
            "Schritt dort gelaufen ist, ist unbekannt, deshalb wird er nicht wiederholt."),
        "brd.ses.rename": "Die Datei ist angekommen, ließ sich auf dem Gerät aber nicht umbenennen.",
        "brd.ses.damaged": "Die Datei ist zweimal beschädigt angekommen (ihr sha256 auf dem Gerät weicht ab).",
        "brd.ses.upload": "Der Upload auf {host} ist gescheitert: {why}",
        "brd.ses.folder_gone":
            "Das Board antwortet wieder, der Upload-Ordner ist aber weg (das Board wurde neu gestartet).",
        "brd.ses.job_start":
            "Der Auftrag ließ sich auf dem Gerät nicht starten (seine Antwort steht in der Ausgabe des Geräts).",
        "brd.ses.job_follow": (
            "Das Board antwortet wieder, der Auftrag lässt sich aber nicht verfolgen (seine Antwort steht in der "
            "Ausgabe des Geräts)."),
        "brd.ses.job_gone": "Das Board wurde während des Auftrags neu gestartet (sein Ordner ist weg).",
        "brd.ses.job_slow": "Der Auftrag wurde auf dem Gerät nicht innerhalb von {seconds} s fertig.",
        "brd.ses.job_lost": "Der Auftrag auf {host} ließ sich nicht verfolgen: {why}",
        "brd.engine_account": (
            "das Konto der Engines ließ sich auf dem Board nicht einrichten: {why}. An der Runtime wurde nichts "
            "geändert"),
        "brd.engine.foreign": "auf dem Board gibt es schon ein Konto {account}, das nicht vom Framework stammt",
        "brd.engine.make": "das Board konnte das Konto {account} nicht anlegen",
        "brd.engine.group": "das Board konnte die Gruppe {group} nicht anlegen oder das Konto nicht aufnehmen",
        "brd.engine.cannot_read": (
            "das Konto der Engines ({account}) kann das Modell {model} nicht lesen: Es gehört nach {folder}, wo "
            "jedes Konto auf dem Board lesen darf."),
        "brd.engine.cannot_read_kept": "{why} An der Runtime wurde nichts geändert",
        "brd.engine.bench_model": "des Benchmarks",
        "brd.check": "die Prüfung auf dem Gerät ist gescheitert (exit {status}): {said}",
        "brd.check_unsigned": (
            "die Prüfung auf dem Gerät ist gescheitert (exit {status}): {said} (das Framework konnte nicht "
            "signieren: Sein Tresor mit dem Signaturschlüssel ist nicht verfügbar)"),
        "brd.do.staging": "privater Zwischenordner auf dem Gerät wird angelegt ...",
        "brd.do.upload": "{name} wird hochgeladen ...",
        "brd.do.check": "die Signatur des Tarballs und jede Datei werden auf dem Gerät geprüft ...",
        "brd.do.install": "Installation neben dem aktiven Build ...",
        "brd.do.key": "der API-Schlüssel wird auf dem Gerät erzeugt (umask 077) ...",
        "brd.do.verify": "der neue Build wird auf dem Gerät geprüft, bevor er aktiv wird ...",
        "brd.do.unit": "die systemd-Unit {unit} wird installiert (sudo -n) ...",
        "brd.do.unit_helper": "die systemd-Unit {unit} wird installiert (sudo -n, Root-Helfer von llmcf) ...",
        "brd.do.source": "der festgelegte Quelltext von llama.cpp wird geladen",
        "brd.do.build": "llama.cpp wird im Builder-Container für {label} gebaut",
        "brd.do.unsigned": "Die Runtime wird ohne Signatur gesendet: {why}.",
        "brd.do.preload_scope": "Das Preload wurde für {made} erstellt; es wird für {scope} übernommen.",
        "brd.do.preload_copy": "Das Board-Preload ({size} KiB) wird auf das Board kopiert...",
        "brd.note.same": "dieser Build war schon der aktive; seine Dateien wurden durch dieselben, geprüften ersetzt",
        "brd.note.stays": "der bisherige Build {build} bleibt aktiv",
        "brd.note.none_active": "es wurde nichts aktiviert",
        "brd.note.failed_kept": (
            "{state}; der neue Build hat seine Prüfungen nicht bestanden. Er lag schon als älterer Build auf dem "
            "Gerät und bleibt deshalb dort, mit denselben, geprüften Dateien"),
        "brd.note.failed_removed":
            "{state}; der neue Build hat seine Prüfungen nicht bestanden und wurde vom Gerät entfernt",
        "brd.note.older": (
            "{count} ältere Runtime-Builds bleiben auf dem Gerät ({size}); das Framework entfernt von selbst "
            "keinen. Nur die Person entfernt sie, aus der vollen Liste: {command}"),
        "brd.note.start": "den Server starten mit: {command}",
        "brd.note.start_kv": "den Server starten mit: {command} (KV-Cache {kv}, aus den Deploy-Einstellungen)",
        "brd.note.old_unit": (
            "eine systemd-Unit eines früheren Deployments ist noch installiert ({path}); nach ihrem nächsten "
            "Neustart startet sie den neuen Build. Entfernen mit: {command}"),
        "brd.note.running": (
            "ein mit dem Startskript gestarteter Server läuft noch mit dem bisherigen Build; nach einem Neustart "
            "nutzt er den neuen ({script} stop, dann start)"),
        "brd.note.joined": (
            "dein Konto gehört jetzt zu {group} (der Schlüssel des Servers); eine neue Gruppe zählt ab der "
            "nächsten Anmeldung auf dem Board"),
        "brd.note.joined_devices": (
            "dein Konto gehört jetzt zu {group} (der Schlüssel des Servers, dazu die Gruppen von GPU und NPU); "
            "eine neue Gruppe zählt ab der nächsten Anmeldung auf dem Board"),
        "brd.note.not_joined":
            "dein Konto ließ sich nicht in {group} aufnehmen: Es kann den Schlüssel des Servers nicht lesen",
        "brd.note.no_devices": (
            "dein Konto gehört nicht zu den Gruppen von GPU oder NPU des Boards, ein selbst gestartetes Programm "
            "nutzt also womöglich nur die CPU; die Deploy-Einstellungen des Boards können es aufnehmen"),
        "brd.note.unit_waits":
            "{unit} ist aktiviert; sie startet, sobald das Modell unter {model} liegt (dann: {command})",
        "brd.c.missing": "fehlt auf dem Gerät: {names}",
        "brd.c.key_guarded": (
            "der Schlüssel des Frameworks führt nur dessen Vorgänge aus (Gate {version}); seine Zeile steht "
            "in einer Datei von root, die das Konto nicht ändern kann, und das Board führt nur aus, was der "
            "Schlüssel des Frameworks signiert hat"),
        "brd.c.key_own_file": (
            "der Schlüssel des Frameworks führt nur dessen Vorgänge aus (Gate {version}), seine Zeile steht "
            "aber in der authorized_keys des Kontos selbst: das Board mit seinem Passwort neu koppeln"),
        "brd.c.key_no_signing": (
            "der Schlüssel des Frameworks führt nur dessen Vorgänge aus (Gate {version}), auf dem Board "
            "liegt aber kein Signaturschlüssel des Frameworks, der root gehört: das Board mit seinem Passwort neu "
            "koppeln"),
        "brd.c.key_open": (
            "der Schlüssel des Frameworks ist auf diesem Board nicht eingeschränkt (er führt alles aus, was das "
            "Konto darf): das Board neu koppeln oder ein Deployment machen, dann ist er es"),
        "brd.c.version": "{name} --version ist gescheitert (exit {status}): {said}",
        "brd.c.version_sigill": (
            "{name} --version ist gescheitert (exit {status}); SIGILL: Die CPU-Grundlage des Builds passt nicht zu "
            "dieser CPU: {said}"),
        "brd.c.other_build":
            "{name} meldet Build {build}, Commit {commit}; festgelegt ist Build {pin_build}, Commit {pin_commit}",
        "brd.c.list_devices": "llama-bench --list-devices ist gescheitert (exit {status}): {said}",
        "brd.c.cpu_only": "nur die CPU",
        "brd.c.planned": "geplant {planned}, gefunden {found}",
        "brd.c.tools_ok": "llama-server lehnt --tools ab (ohne Unterprozesse gebaut)",
        "brd.c.tools": "llama-server hat --tools nicht abgelehnt (exit {status}): {said}",
        "brd.c.no_model": "für den kurzen Lauf von llama-bench wurde kein Modell auf dem Gerät genannt (--bench-model)",
        "brd.c.untrusted": (
            "das Modell ist kein Katalogmodell und seine Ausführung wurde nicht erlaubt; nicht geladen "
            "(Entscheidung D23)"),
        "brd.c.bench_failed": "llama-bench ist auf dem Gerät gescheitert (exit {status}): {said}",
        "brd.c.bench_sigill": (
            "llama-bench ist auf dem Gerät gescheitert (exit {status}); SIGILL: Die CPU-Grundlage des Builds passt "
            "nicht zu dieser CPU: {said}"),
        "brd.c.bench_timeout": (
            "llama-bench ist auf dem Gerät gescheitert (exit {status}); die Zeitgrenze des Boards von {seconds} s "
            "hat es beendet: {said}"),
        "brd.c.bench_json": "llama-bench hat kein brauchbares JSON geschrieben: {why}",
        "brd.c.no_active": "kein aktiver Build in {folder}",
        "brd.c.p_programs": "die Programme starten nicht",
        "brd.c.p_key": "der Schlüssel des Servers ist nicht lesbar (Gruppe {group})",
        "brd.c.p_model": "das Modell {model} ist nicht lesbar",
        "brd.c.p_not_run": "die Prüfung ist nicht gelaufen: {said}",
        "brd.c.person": "als dein Konto auf dem Board: {result}",
        "brd.c.p_ok_programs": "die Programme starten ({folder})",
        "brd.c.p_ok_key": "der Schlüssel des Servers ist lesbar",
        "brd.c.p_ok_model": "das Modell ist lesbar",
        "brd.c.not_measured": "das Board wurde nicht gemessen: Der kurze Benchmark wurde nicht bestanden",
        "brd.c.unmeasured": "das Board ließ sich nicht messen: {why}",
        "brd.c.limits_unwritten": "{reason}; die Grenzen ließen sich nicht für das Startskript auf das Board schreiben",
        "brd.no_init": "kein Init-System",
        "brd.no_output": "keine Ausgabe",
        "brd.what.contact": "Der Kontakt mit dem Gerät",
        "brd.what.build": "Der Build",
        "brd.what.deploy": "Das Deployment",
        "brd.what.checks": "Der Prüflauf",
        "brd.what.probe": "Der Probenlauf",
        "brd.what.step": "Der Schritt",
        "brd.device_said":
            "{what} auf {label} ist gescheitert; die Angaben des Geräts stehen getrennt als fremder Text.",
        "brd.unusable": "Das Gerät {label} ist gerade nicht nutzbar ({reason}).",
        "brd.not_known": (
            "{host}:{port} ist noch nicht vertraut (sein Host-Schlüssel ist {status}). Vertraut wird ihm mit "
            "'{command} deploy run' oder '{command} scan --device'; beide zeigen den Fingerabdruck zum Vergleichen."),
        "brd.own_account": (
            "Das Framework meldet sich an diesem Board ab jetzt mit seinem eigenen Konto {account} an. Dieser "
            "Schritt hatte mit deinem Konto begonnen und dort angehalten: bitte noch einmal starten."),
        "brd.server_switched": (
            "Das Framework erreicht das Board ab jetzt über {server} auf Port {port}, als Gerät {device_id}."),
        "brd.switched": (
            "Auf dem Board läuft jetzt OpenSSH an Port {port} mit der Schlüsselzeile, die root gehört; das "
            "Framework erreicht es ab jetzt dort, als Gerät {device_id}. Dieser Schritt lief über Dropbear und hat "
            "dort angehalten: bitte noch einmal starten."),
        "brd.switched_moved": (
            "Auf dem Board läuft jetzt OpenSSH an Port {port} mit der Schlüsselzeile, die root gehört; das "
            "Framework erreicht es ab jetzt dort, als Gerät {device_id} (seine Daten sind von {old_id} dorthin "
            "umgezogen). Dieser Schritt lief über Dropbear und hat dort angehalten: bitte noch einmal starten."),
        "brd.pk.arch": "der Build ist für {arch}, das ist keine Geräte-Architektur",
        "brd.pk.arch_unknown": "eine unbekannte Architektur",
        "brd.take.not_in_home": "die Datei liegt nicht im Home des Board-Kontos",
        "brd.take.no_file": "die Datei gibt es nicht",
        "brd.take.not_tar": "es ist kein lesbares .tar.gz",
        "brd.take.entry": "es enthält einen Eintrag, den ein Board-Preload nie hat",
        "brd.take.unpack": "es ließ sich nicht entpacken",
        "brd.take.kind": "es ist kein Board-Preload mit Paketen",
        "brd.take.damaged": "eine Datei passt nicht zu ihren SHA256SUMS (neu kopieren)",
        "brd.take.no": "das Board hat es nicht angenommen",
        "brd.ses.cancelled": "Die Sitzung wurde abgebrochen.",
        "brd.ses.because_local": ": ein Problem auf diesem Computer, nicht auf dem Board ({detail}; {code}).",
        "brd.ses.via": (
            "Die SSH-Einstellungen des Frameworks erreichen {host} über einen Jump-Host oder ein Proxy-Kommando; "
            "das kann nur der OpenSSH-Client, und {why}."),
        "brd.ses.via_none":
            "dieser Computer hat keinen OpenSSH-Client (ssh), und paramiko liest keine SSH-Einstellungsdatei",
        "brd.ses.via_password": (
            "OpenSSH fragt nie nach einem Passwort: die Anmeldung braucht den Schlüssel des Frameworks (das Board "
            "zuerst koppeln)"),
        "brd.ses.via_bound": (
            "OpenSSH prüft den Host-Schlüssel nur gegen die known_hosts des Frameworks, deshalb geht dieser "
            "Schritt, der an den angezeigten Fingerabdruck oder das angezeigte Board gebunden ist, nicht darüber"),
        "brd.probe.fallback": "{why} Das Ersatzskript wird verwendet.",
        "brd.probe.fallback_detail": "{why} ({detail}) Das Ersatzskript wird verwendet.",
        "brd.probe.both": "{first} {second}",
    },
}

__all__ = ["TEXTS"]
