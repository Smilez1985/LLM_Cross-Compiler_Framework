#!/usr/bin/env python3
"""
What pairing a board and the framework's key on it say, in English and German: why a board cannot take the key
(remote/gate.py, remote/own_account.py), the key tiers and the offer (remote/key_tiers.py), the switch to OpenSSH
(remote/openssh_switch.py), a pasted key and a board's new address (remote/trust.py, remote/pairing.py), the short
code (remote/pair_pake.py), the scan and the probe kit (runtime/scan_steps.py, runtime/remote_probe.py) and the notes
about the key after a deployment (runtime/device/board_ops.py). Sentences of utils/said.py: a window reads them in its
own language, the command line and the log in English.
"""

TEXTS = {
    "en": {
        "pair.why.account": "the board account is root or its name is not a plain account name",
        "pair.why.no-signer":
            "the framework has no signing key to give the board (its secrets store is not available)",
        "pair.why.no-signer-store": (
            "the framework has no signing key to give the board: this step ran without the framework's settings, so "
            "it could open the secrets store only as a keyring store (secret_storage keyring); a store protected "
            "with a passphrase or a credential helper (secret_storage passphrase or helper) cannot be opened there"),
        "pair.why.no-sshd":
            "the board's SSH server is not OpenSSH (sshd), which a root-owned key line needs (Match User)",
        "pair.why.no-keygen": "the board has no ssh-keygen to check the framework's signature",
        "pair.why.old-ssh": (
            "the board's ssh-keygen cannot check the framework's signature (OpenSSH 8.1 or later needed) and openssl "
            "(1.1.1 or later) could not check it either"),
        "pair.why.no-verifier": (
            "the board can check the framework's signature neither with ssh-keygen (OpenSSH 8.1 or later) nor with "
            "openssl (1.1.1 or later); install one of them on the board, or switch it to OpenSSH"),
        "pair.why.home-writable": (
            "the account's home folder or its .config folder can be written by others, so a signing key kept there "
            "could be changed"),
        "pair.why.not-root-owned": (
            "llmcf's files were installed, but a folder on their way is not root-owned or can be written by others; "
            "the framework's key was not installed"),
        "pair.why.enterprise": (
            "this framework runs in enterprise mode, which takes only OpenSSH with sudo (the root-owned key line): "
            "the weaker Dropbear tier and the home gate are refused as too insecure there"),
        "pair.why.declined":
            "you declined every way of putting the framework's key on this board; it keeps using your password",
        "pair.why.sshd-config":
            "sshd did not accept its configuration with llmcf's Match block (sshd -t); nothing was changed",
        "pair.why.sshd-match":
            "sshd's configuration already names another key file for this account; nothing was changed",
        "pair.why.reload": "sshd could not be reloaded; its earlier configuration was put back",
        "pair.why.no-sh": "the board has no /bin/sh",
        "pair.why.home": "the account's home folder is not a plain path",
        "pair.why.read-only": "the account's home folder or its ~/.ssh cannot be written (a read-only system)",
        "pair.why.sh": "the board's /bin/sh cannot read the gate",
        "pair.why.tmp": "the board cannot make a private temporary folder",
        "pair.why.no-sudo": "the board has no sudo",
        "pair.why.not-root":
            "the probe did not run with sudo, so it could not put the framework's key and signing key in place",
        "pair.why.no-visudo": "the board has no visudo to check the sudo rules",
        "pair.why.sudoers": "visudo did not accept the sudo rules",
        "pair.why.sudo":
            "sudo refused (it needs a password the framework was not given, or the account may not use it)",
        "pair.why.gated":
            "the framework's key on this board already runs only llmcf's gate, which never runs a setup step",
        "pair.why.unknown": "the board gave no answer the framework knows",
        "pair.why.own-foreign": (
            "the board already has an account or a group named {account} that the framework did not make; it is "
            "never taken over"),
        "pair.why.own-tools": "the board lacks what an account is made with (useradd or adduser, chpasswd, mkfifo)",
        "pair.why.own-password": "the board did not take the password of {account}; what was made was removed again",
        "pair.why.own-make": "the board could not make the account {account}; what was made was removed again",
        "pair.why.own-groups":
            "the account {account} belongs to a group with more rights than it may have (sudo, docker or the like)",
        "pair.why.own-other-key": (
            "{account} on this board already carries the key of another framework; replacing it ends that "
            "framework's access"),
        "pair.why.own-vault": (
            "the password of {account} could not be kept in the vault, so the account was removed again; your own "
            "board account stays in use"),
        "pair.why.own-no-vault":
            "the vault that would keep the account's password is not open; nothing was changed on the board",
        "pair.why.own-person":
            "the board did not take your account and its password over SSH; nothing was changed on the board",
        "pair.why.own-audit": "your answer could not be written to the audit log; nothing was changed on the board",
        "pair.why.own-login": (
            "the framework could not sign in as {account} with its key (an AllowUsers or AllowGroups line of the "
            "board's sshd that leaves the account out is the usual cause); the account was removed again and your "
            "own board account stays in use"),
        "pair.why.own-keep":
            "the account {account} could not be removed from the board; a program of it may still run",
        "pair.why.own-tier": "the account {account} needs root on the board once (OpenSSH or Dropbear with sudo)",
        "pair.why.own-gated": (
            "the board let the framework in with its key only, not with your password, so the root step could not "
            "run; your own board account stays in use"),
        "pair.switch.no-manager": "the board has no package manager the switch knows (apt, dnf, zypper, pacman, apk)",
        "pair.switch.install": "the package manager could not install the SSH server (its output stays on the board)",
        "pair.switch.lists": (
            "the package manager could not read its package lists (apt-get update or apk update failed; its output "
            "stays on the board)"),
        "pair.switch.no-package-db": (
            "pacman has no package database yet: update the board's system first (sudo pacman -Syu), then pair "
            "again; the framework never runs pacman -Sy itself (a partial upgrade, which Arch does not support)"),
        "pair.switch.install-timeout": (
            "the installation of the SSH server gave no answer in time; it may still be running on the board, so wait "
            "for it to end, then start the step again"),
        "pair.switch.host-key": (
            "you did not trust the new SSH server's host key; it keeps running on its port next to the old one"),
        "pair.switch.selinux": (
            "SELinux keeps the SSH server from the switch's port, and semanage (package policycoreutils-python-utils) "
            "could not allow it"),
        "pair.switch.no-sshd": "OpenSSH's sshd is not there after the installation",
        "pair.switch.sshd-config": "sshd did not accept its configuration (sshd -t); it was not started",
        "pair.switch.start": "the board's init system could not start or stop the SSH server",
        "pair.switch.no-answer": (
            "the new SSH server did not answer on its port in time; the current session stays as it is"),
        "pair.switch.no-packages": (
            "no package of the board's package manager provides Dropbear (it may have been installed by hand), so "
            "nothing was removed"),
        "pair.switch.remove": (
            "the package manager did not remove Dropbear's packages (its output stays on the board); they stay "
            "installed"),
        "pair.switch.dependents":
            "removing Dropbear's packages would also remove other packages, so nothing was removed",
        "pair.switch.remove-timeout":
            "the removal of Dropbear gave no answer in time; it may still be running on the board",
        "pair.switch.needs_sudo": "{why} (the switch needs sudo once)",
        "pair.alpine": (
            "on Alpine, Dropbear is stopped and switched off but not removed: apk would also remove the libraries "
            "that only Dropbear pulled in, so its packages stay installed"),
        "pair.off.no-manager":
            "the board has no package manager the framework knows, so Dropbear's program stays installed",
        "pair.off.nothing": "nothing was removed",
        "pair.off.timeout": (
            "The removal of Dropbear gave no answer in time; it may still be running on the board, so Dropbear may "
            "already be stopped and its packages removed. OpenSSH keeps running."),
        "pair.off.failed": "Dropbear could not be turned off ({why}); it keeps running next to OpenSSH.",
        "pair.off.removed": (
            "Dropbear is off: stopped, disabled, and its packages ({packages}) removed with the board's package "
            "manager; their configuration files stay on the board."),
        "pair.off.alpine": "Dropbear is off: {note}.",
        "pair.off.stays": "Dropbear is off (stopped and disabled by the init system); {note}.",
        "pair.plan.install": "Install {server} with the board's package manager, once with sudo: {commands}.",
        "pair.plan.prepare": "{first}, then {second}",
        "pair.plan.there": "OpenSSH's sshd is installed on the board already: nothing is installed.",
        "pair.plan.start": (
            "Let sshd answer on port {port} next to Dropbear (with llmcf's file {file} when its configuration names "
            "another port), make missing host keys (ssh-keygen -A), check the configuration (sshd -t) and start sshd."),
        "pair.plan.session": "Your current session stays open until the new SSH server answers on its port.",
        "pair.plan.key": (
            "The new sshd has host keys of its own: you confirm its fingerprint like a new board's, then the board "
            "is paired there with the root-owned key line, and it is reached on port {port} from then on."),
        "pair.plan.dropbear": "Dropbear stays as it is; removing it is a separate question afterwards.",
        "pair.plan.alpine": (
            "Only if you say yes to that question: the init system stops and switches off Dropbear. On Alpine it is "
            "not removed: apk would also remove the libraries that only Dropbear pulled in, so its packages stay "
            "installed."),
        "pair.plan.remove": (
            "Only if you say yes to that question: the init system stops and disables Dropbear, then the board's "
            "package manager removes only the packages that provide it{going} with remove, never purge or "
            "autoremove, so its configuration stays."),
        "pair.plan.initramfs": (
            "dropbear-initramfs stays installed (it unlocks an encrypted disk at boot), and with it dropbear-bin, "
            "which it needs."),
        "pair.plan.dietpi": (
            "On DietPi, both steps use apt, DietPi's package manager underneath, like on any Debian system; DietPi's "
            "own software list is not used or changed."),
        "pair.ask.done_openssh": (
            "OpenSSH answers on port {port} and the framework's key is paired there with the root-owned key line."),
        "pair.ask.done_dropbear": (
            "Dropbear answers on port {port} and the framework's key signs in there (Dropbear tier)."),
        "pair.server.openssh": "OpenSSH",
        "pair.server.dropbear": "Dropbear",
        "pair.server.unknown": "an SSH server the framework does not know yet",
        "pair.switch.no-dropbear": "Dropbear's program is not there after the installation",
        "pair.switch.dropbear-verify": (
            "the board has no tool that can check the framework's signature (ssh-keygen or openssl), and without that "
            "check the framework never puts its key on Dropbear"),
        "pair.switch.sign-in": "the framework could not sign in at the new SSH server with its key",
        "pair.switch.host-key-changed": (
            "the new SSH server shows another host key than the one you confirmed for it earlier; check the "
            "board first"),
        "pair.off.kept": (
            "{server} is off: stopped and disabled. It stays installed, so the way back needs no download."),
        "pair.off.not_off": "{server} could not be switched off ({why}); it keeps running.",
        "pair.plan.dropbear_there": "Dropbear is installed on the board already: nothing is installed.",
        "pair.plan.dropbear_back": (
            "Start the board's own Dropbear service again; it answers on port {port}, as before."),
        "pair.plan.dropbear_start": (
            "Start Dropbear on port {port} next to OpenSSH as a service of its own ({service}); no configuration "
            "file of "
            "the board's distribution is changed, and it takes no login as root."),
        "pair.plan.dropbear_key": (
            "Dropbear has a host key of its own: you confirm its fingerprint like a new board's. The framework's "
            "key then "
            "works there on the Dropbear tier, one step weaker than OpenSSH: its line stands in the account's own "
            "authorized_keys. The board is reached on port {port} from then on."),
        "pair.plan.openssh_stays": "OpenSSH stays as it is; what becomes of it is a separate question afterwards.",
        "pair.old.ask": "The framework reaches the board through {new} on port {port} now. What becomes of {server}?",
        "pair.old.keep": "Keep {server} running on port {port} as the fallback",
        "pair.old.off": "Switch {server} off; it stays installed, so the way back needs no download",
        "pair.old.remove": (
            "Remove Dropbear: stop it, then remove only the packages that provide it ({going}), without purge or "
            "autoremove"),
        "pair.old.kept": (
            "{server} keeps running on port {port}, and the framework's key signs in there: it is your fallback."),
        "pair.old.kept_no_key": (
            "{server} keeps running on port {port}, but the framework's key does not sign in there, so it is no "
            "fallback "
            "for the framework. Your own login there is not touched."),
        "pair.tier.root": (
            "root-owned key line (OpenSSH with sudo): the board account cannot change the framework's key line, its "
            "gate or its signing key"),
        "pair.tier.dropbear": (
            "Dropbear tier, one step weaker: the gate and the signing key are root-owned, but the key line is in the "
            "account's own authorized_keys, so the account itself could edit it (a stolen key cannot)"),
        "pair.tier.home": (
            "home gate, weaker protection: no sudo, so the gate and the signing key live in the account's home; a "
            "stolen key still runs only llmcf's operations, but anything running as the account could change them"),
        "pair.tier.password": "no framework key: the board is reached with your password each time",
        "pair.tier.unrestricted": "unrestricted key from an earlier pairing: it runs anything the account may run",
        "pair.tier_name.dropbear": "Dropbear tier, one step weaker",
        "pair.tier_name.home": "home gate, weaker protection",
        "pair.choice.openssh": (
            "switch the board to OpenSSH (installed with sudo if it is not there; Dropbear stays until you say so "
            "separately), then pair with the root-owned key line"),
        "pair.choice.dropbear": "use the Dropbear tier (one step weaker than OpenSSH)",
        "pair.choice.home": "use the home gate (weaker protection, no sudo)",
        "pair.choice.password": "use no framework key: keep logging in with the password",
        "pair.sentence": "{text}.",
        "pair.upgrade": (
            "To reach the root-owned key line, pair the board again with its password (a scan of the board with its "
            "password, in the CLI or the GUI) and choose the switch to OpenSSH; the board account needs sudo."),
        "pair.use_refused": (
            "Enterprise mode refuses to use this board: the framework's key there is the {name}, which enterprise "
            "mode counts as too insecure (it needs OpenSSH with sudo and the root-owned key line). Nothing was done "
            "on the board. Ways on: pair the board again with its password and choose the switch to OpenSSH (the "
            "board account needs sudo), which gives it the root-owned key line; or choose password login at that "
            "pairing; or switch the framework to private mode in its settings (only you can)."),
        "pair.offer.refused": (
            "Enterprise mode refuses {names}: they count as too insecure there; enterprise mode needs OpenSSH with "
            "sudo."),
        "pair.offer.line": "{number}. {text}",
        "pair.offer.proposed": "{text} (proposed from the board's probe)",
        "pair.name.root": "root-owned key line",
        "pair.name.dropbear": "Dropbear tier",
        "pair.name.home": "home gate",
        "pair.name.password": "password login",
        "pair.name.openssh": "switch to OpenSSH",
        "pair.offer.disagrees": (
            "The board's stored probe proposed the {name}, but the board says otherwise now; the choices follow what "
            "the board says now."),
        "pair.choice_unknown": "{choice} is not a way to put the framework's key on a board",
        "pair.choice_not_offered": "this board does not offer {choice} ({text})",
        "pair.told.enterprise": (
            "This framework runs in enterprise mode, which takes only OpenSSH with sudo (the root-owned key line): "
            "the weaker Dropbear tier and the home gate are refused as too insecure there."),
        "pair.told.declined":
            "You declined every way of putting the framework's key on this board; it keeps using your password.",
        "pair.no_gate": (
            "This board cannot take llmcf's command gate with the root-owned key line ({why}), so the framework's "
            "key was not installed and nothing on the board changed. The framework never installs a weaker key on "
            "its own: fix that on the board and pair again, or choose another way when you are asked."),
        "pair.switch_stopped": (
            "The switch of this board to {server} stopped ({why}). {old} and your current way in stay as they "
            "were; what the "
            "switch had installed already stays on the board."),
        "pair.other_ways": "You can choose another way when you pair the board again with its password: {ways}.",
        "pair.no_paramiko": "SSH needs the 'paramiko' package.",
        "pair.bad_public_line":
            "The framework's public key line is not a plain SSH public key; nothing was installed.",
        "pair.no_tier": "{tier} is not a tier the framework installs; nothing was installed.",
        "pair.not_installed": "Could not install the framework key: {said}",
        "pair.host_key_changed": (
            "The host key of {address} has CHANGED. This can be a reinstalled device - or someone in between. Check "
            "the device, then remove its line from the framework's known_hosts file to trust it again."),
        "pair.key.long": "The pasted text is too long for a host key.",
        "pair.key.empty": "No host key was pasted.",
        "pair.key.lines": "The pasted text holds more than one line; paste the one key line.",
        "pair.key.no_line": (
            "The pasted text is not an SSH host key line (for example the line of the board's "
            "/etc/ssh/ssh_host_ed25519_key.pub)."),
        "pair.key.several": "The pasted line holds more than one key; paste the one key line.",
        "pair.key.no_paramiko": "Reading a host key needs the 'paramiko' package.",
        "pair.key.unreadable": "The pasted host key cannot be read ({error}).",
        "pair.key.other_type": "The pasted key data is of another type than its line says.",
        "pair.key.no_client": "this computer has no OpenSSH client (ssh), which a board behind a jump host needs",
        "pair.key.jump":
            "the key of {host} could not be read through its jump host (the jump host or the board cannot be reached)",
        "pair.move.address": "The new address is not a host name or an IP address with a port from 1 to 65535.",
        "pair.move.no_key": (
            "The framework's known_hosts no longer holds the board's trusted key for its address; paste the board's "
            "host key or read it from the board."),
        "pair.move.same": "Nothing would change: the board already has this address and this host key.",
        "pair.move.no_audit": "The change could not be written to the audit log; nothing was changed.",
        "pair.move.audit": "The change could not be written to the audit log ({error}); nothing was changed.",
        "pair.move.stale": (
            "The framework's known_hosts changed since the change was shown; nothing was changed. Look at the board "
            "again."),
        "pair.move.not_saved": "The framework's known_hosts could not be written ({error}).",
        "pair.code.digits": "The code is the 8 digits the board shows on its console.",
        "pair.code.no_pynacl": "Pairing by code needs the 'pynacl' package.",
        "pair.code.start": "The pairing could not start (SPAKE2).",
        "pair.code.side": "The board's SPAKE2 message is not one of side A.",
        "pair.code.message": "The board's SPAKE2 message is not valid.",
        "pair.code.sealed": "A sealed message of the board does not open.",
        "pair.code.closed": "The board closed the connection.",
        "pair.code.large": "The board sent a frame that is too large.",
        "pair.code.content": "The pairing content is too large.",
        "pair.code.no_json": "The board's answer is not a JSON object.",
        "pair.code.no_end": "The board did not say how its root step ended.",
        "pair.code.not_local": (
            "The board's address is not on a local link; pairing by code works only over a cable, the computer's or "
            "the board's WLAN, or the own network."),
        "pair.code.no_answer": "The board does not answer on its pairing port ({error}).",
        "pair.code.other": "The other side is not a pairing board of this framework.",
        "pair.code.wrong":
            "The code was wrong: the board did not accept it (each wrong code uses one of its three tries).",
        "pair.code.refused": "The board did not take the pairing content.",
        "pair.code.broke": "The connection to the board broke ({error}).",
        "pair.probe.too_much": "the device sent more than {limit} bytes",
        "pair.probe.timeout": "no answer within {seconds} s",
        "pair.probe.lost": "the SSH connection failed: {error}",
        "pair.probe.missing": "{script} is missing from this installation: {error}",
        "pair.probe.status": "{script} exited with status {status}",
        "pair.probe.unreadable": "{script} sent a file the framework cannot read: {error}",
        "pair.scan.login": "Could not log in to {board}: {error}",
        "pair.scan.probe": "The probe on {host} failed: {error}",
        "pair.scan.cancelled": "The scan of {host} was cancelled.",
        "pair.scan.save": "Could not save the profile: {error}",
        "pair.kit.unpaired": "Pairing is not in this kit: {why}. The probe kit reads the hardware only.",
        "pair.kit.foreign": (
            "The folder already holds files of yours the probe kit would replace: {files}. Choose an empty folder "
            "(or the folder of an earlier probe kit); nothing was written."),
        "pair.key_root": (
            "The framework's key on this board now runs only llmcf's operations (its command gate), its line lives "
            "in a root-owned file the account cannot change, and the board runs only runtimes and packages signed "
            "with the framework's key; the account's own login and its other keys stay as they were."),
        "pair.own_login": (
            "remove the framework key's line with your own login on the board as root (the file {folder}/ACCOUNT, "
            "and on a board paired before 3.3.0 its line ending in llm-cross-compiler-framework in "
            "~/.ssh/authorized_keys), then pair the board again with its password"),
        "pair.older_gate": (
            "llmcf's command gate on this board is older than this framework's; operations the old gate does not "
            "know are refused there. A restricted key cannot update its own gate: pair the board again with its "
            "password. If the board takes no password over SSH, first {how}."),
        "pair.no_root_helper": (
            "the deploy settings choose the systemd unit, but llmcf's root helper and its exact sudo rules are not "
            "on the board, and the framework's key runs only llmcf's operations, which cannot install them. Switch "
            "the deploy settings to the start script (--install user), or {how} (the account's sudo -n must work "
            "then). Nothing was changed"),
        "pair.not_restricted_yet": (
            "The framework's key on this board is NOT restricted yet: the deploy setting systemd needs llmcf's root "
            "helper and its exact sudo rules first, and they could not be installed ({why}). The key still runs "
            "anything this account may run; fix that on the board and deploy again, or switch the deploy settings to "
            "the start script (--install user) and deploy again to restrict it."),
        "pair.helper_there": (
            "llmcf's root helper and its exact sudo rules are installed on the board (the systemd unit needs no "
            "other sudo rights)."),
        "pair.not_restricted": (
            "The framework's key on this board is NOT restricted: its line and llmcf's signing key could not be put "
            "in root-owned places ({why}). It still runs anything this account may run; fix that on the board and "
            "pair it again with the board's password."),
    },
    "de": {
        "pair.why.account": "das Konto auf dem Board ist root oder sein Name ist kein einfacher Kontoname",
        "pair.why.no-signer": (
            "das Framework hat keinen Signierschlüssel, den es dem Board geben kann (sein Tresor ist nicht "
            "erreichbar)"),
        "pair.why.no-signer-store": (
            "das Framework hat keinen Signierschlüssel, den es dem Board geben kann: Dieser Schritt lief ohne die "
            "Einstellungen des Frameworks und konnte den Tresor deshalb nur mit dem Schlüsselbund öffnen "
            "(secret_storage keyring); ein Tresor mit Passphrase oder Credential-Helper (secret_storage passphrase "
            "oder helper) lässt sich dort nicht öffnen"),
        "pair.why.no-sshd": (
            "der SSH-Server des Boards ist nicht OpenSSH (sshd), das eine root-eigene Schlüsselzeile braucht (Match "
            "User)"),
        "pair.why.no-keygen": "das Board hat kein ssh-keygen, um die Signatur des Frameworks zu prüfen",
        "pair.why.old-ssh": (
            "das ssh-keygen des Boards kann die Signatur des Frameworks nicht prüfen (OpenSSH ab 8.1 nötig), und "
            "openssl (ab 1.1.1) konnte es auch nicht"),
        "pair.why.no-verifier": (
            "das Board kann die Signatur des Frameworks weder mit ssh-keygen (OpenSSH ab 8.1) noch mit openssl (ab "
            "1.1.1) prüfen; installiere eines davon auf dem Board oder stelle es auf OpenSSH um"),
        "pair.why.home-writable": (
            "das Home des Kontos oder sein Ordner .config ist für andere beschreibbar, ein Signierschlüssel dort "
            "könnte also geändert werden"),
        "pair.why.not-root-owned": (
            "llmcfs Dateien wurden installiert, aber ein Ordner auf ihrem Weg gehört nicht root oder ist für andere "
            "beschreibbar; der Schlüssel des Frameworks wurde nicht installiert"),
        "pair.why.enterprise": (
            "dieses Framework läuft im Enterprise-Modus, der nur OpenSSH mit sudo nimmt (die root-eigene "
            "Schlüsselzeile): Die schwächere Dropbear-Stufe und das Home-Gate sind dort als zu unsicher abgelehnt"),
        "pair.why.declined": (
            "du hast jeden Weg abgelehnt, den Schlüssel des Frameworks auf dieses Board zu bringen; es nutzt weiter "
            "dein Passwort"),
        "pair.why.sshd-config":
            "sshd hat seine Konfiguration mit llmcfs Match-Block nicht angenommen (sshd -t); nichts wurde geändert",
        "pair.why.sshd-match": (
            "die Konfiguration von sshd nennt für dieses Konto schon eine andere Schlüsseldatei; nichts wurde "
            "geändert"),
        "pair.why.reload": "sshd ließ sich nicht neu laden; seine frühere Konfiguration wurde zurückgelegt",
        "pair.why.no-sh": "das Board hat keine /bin/sh",
        "pair.why.home": "das Home des Kontos ist kein einfacher Pfad",
        "pair.why.read-only":
            "das Home des Kontos oder sein ~/.ssh ist nicht beschreibbar (ein schreibgeschütztes System)",
        "pair.why.sh": "die /bin/sh des Boards kann das Gate nicht lesen",
        "pair.why.tmp": "das Board kann keinen privaten temporären Ordner anlegen",
        "pair.why.no-sudo": "das Board hat kein sudo",
        "pair.why.not-root": (
            "die Probe lief nicht mit sudo und konnte den Schlüssel und den Signierschlüssel des Frameworks deshalb "
            "nicht ablegen"),
        "pair.why.no-visudo": "das Board hat kein visudo, um die sudo-Regeln zu prüfen",
        "pair.why.sudoers": "visudo hat die sudo-Regeln nicht angenommen",
        "pair.why.sudo": (
            "sudo hat abgelehnt (es braucht ein Passwort, das das Framework nicht bekam, oder das Konto darf es "
            "nicht benutzen)"),
        "pair.why.gated": (
            "der Schlüssel des Frameworks auf diesem Board führt schon nur llmcfs Gate aus, das nie einen "
            "Einrichtungsschritt ausführt"),
        "pair.why.unknown": "das Board gab keine Antwort, die das Framework kennt",
        "pair.why.own-foreign": (
            "auf dem Board gibt es schon ein Konto oder eine Gruppe namens {account}, die nicht vom Framework "
            "stammt; sie wird nie übernommen"),
        "pair.why.own-tools": "dem Board fehlt, womit man ein Konto anlegt (useradd oder adduser, chpasswd, mkfifo)",
        "pair.why.own-password":
            "das Board hat das Passwort von {account} nicht angenommen; was angelegt war, wurde wieder entfernt",
        "pair.why.own-make":
            "das Board konnte das Konto {account} nicht anlegen; was angelegt war, wurde wieder entfernt",
        "pair.why.own-groups": (
            "das Konto {account} gehört zu einer Gruppe mit mehr Rechten, als es haben darf (sudo, docker oder "
            "Ähnliches)"),
        "pair.why.own-other-key": (
            "{account} trägt auf diesem Board schon den Schlüssel eines anderen Frameworks; ihn zu ersetzen beendet "
            "dessen Zugang"),
        "pair.why.own-vault": (
            "das Passwort von {account} konnte nicht im Tresor abgelegt werden, deshalb wurde das Konto wieder "
            "entfernt; dein eigenes Konto auf dem Board bleibt in Gebrauch"),
        "pair.why.own-no-vault": (
            "der Tresor, der das Passwort des Kontos aufbewahren würde, ist nicht offen; auf dem Board wurde nichts "
            "geändert"),
        "pair.why.own-person": (
            "das Board hat dein Konto mit seinem Passwort über SSH nicht angenommen; auf dem Board wurde nichts "
            "geändert"),
        "pair.why.own-audit":
            "deine Antwort konnte nicht ins Audit-Log geschrieben werden; auf dem Board wurde nichts geändert",
        "pair.why.own-login": (
            "das Framework konnte sich mit seinem Schlüssel nicht als {account} anmelden (meist nennt eine Zeile "
            "AllowUsers oder AllowGroups im sshd des Boards das Konto nicht); das Konto wurde wieder entfernt, und "
            "dein eigenes Konto auf dem Board bleibt in Gebrauch"),
        "pair.why.own-keep":
            "das Konto {account} ließ sich nicht vom Board entfernen; vielleicht läuft noch ein Programm davon",
        "pair.why.own-tier": "das Konto {account} braucht einmal root auf dem Board (OpenSSH oder Dropbear mit sudo)",
        "pair.why.own-gated": (
            "das Board ließ das Framework nur mit seinem Schlüssel hinein, nicht mit deinem Passwort, deshalb konnte "
            "der Root-Schritt nicht laufen; dein eigenes Konto auf dem Board bleibt in Gebrauch"),
        "pair.switch.no-manager":
            "das Board hat keine Paketverwaltung, die die Umstellung kennt (apt, dnf, zypper, pacman, apk)",
        "pair.switch.install": (
            "die Paketverwaltung konnte den SSH-Server nicht installieren (ihre Ausgabe bleibt auf dem Board)"),
        "pair.switch.lists": (
            "die Paketverwaltung konnte ihre Paketlisten nicht lesen (apt-get update oder apk update schlug fehl; "
            "die Ausgabe bleibt auf dem Board)"),
        "pair.switch.no-package-db": (
            "pacman hat noch keine Paketdatenbank: Aktualisiere zuerst das System des Boards (sudo pacman -Syu) und "
            "kopple dann neu; das Framework führt pacman -Sy nie selbst aus (ein Teil-Upgrade, das Arch nicht "
            "unterstützt)"),
        "pair.switch.install-timeout": (
            "die Installation des SSH-Servers hat nicht rechtzeitig geantwortet; sie läuft vielleicht noch auf dem "
            "Board: Warte, bis sie fertig ist, und starte den Schritt dann noch einmal"),
        "pair.switch.host-key": (
            "du hast dem Host-Schlüssel des neuen SSH-Servers nicht vertraut; er läuft auf seinem Port neben dem alten "
            "weiter"),
        "pair.switch.selinux": (
            "SELinux lässt den SSH-Server nicht an den Port der Umstellung, und semanage (Paket "
            "policycoreutils-python-utils) konnte es nicht erlauben"),
        "pair.switch.no-sshd": "der sshd von OpenSSH ist nach der Installation nicht da",
        "pair.switch.sshd-config": "sshd hat seine Konfiguration nicht angenommen (sshd -t); er wurde nicht gestartet",
        "pair.switch.start": "das Init-System des Boards konnte den SSH-Server nicht starten oder anhalten",
        "pair.switch.no-answer": (
            "der neue SSH-Server hat auf seinem Port nicht rechtzeitig geantwortet; die laufende Sitzung bleibt, "
            "wie sie "
            "ist"),
        "pair.switch.no-packages": (
            "kein Paket der Paketverwaltung des Boards liefert Dropbear (vielleicht wurde es von Hand installiert), "
            "deshalb wurde nichts entfernt"),
        "pair.switch.remove": (
            "die Paketverwaltung hat die Pakete von Dropbear nicht entfernt (ihre Ausgabe bleibt auf dem Board); sie "
            "bleiben installiert"),
        "pair.switch.dependents":
            "mit den Paketen von Dropbear würden auch andere Pakete entfernt, deshalb wurde nichts entfernt",
        "pair.switch.remove-timeout":
            "das Entfernen von Dropbear hat nicht rechtzeitig geantwortet; vielleicht läuft es auf dem Board noch",
        "pair.switch.needs_sudo": "{why} (die Umstellung braucht einmal sudo)",
        "pair.alpine": (
            "unter Alpine wird Dropbear angehalten und abgeschaltet, aber nicht entfernt: apk würde auch die "
            "Bibliotheken entfernen, die nur Dropbear mitgebracht hat, deshalb bleiben seine Pakete installiert"),
        "pair.off.no-manager": (
            "das Board hat keine Paketverwaltung, die das Framework kennt, deshalb bleibt das Programm von Dropbear "
            "installiert"),
        "pair.off.nothing": "nichts wurde entfernt",
        "pair.off.timeout": (
            "Das Entfernen von Dropbear hat nicht rechtzeitig geantwortet; vielleicht läuft es auf dem Board noch, "
            "Dropbear kann also schon angehalten und entfernt sein. OpenSSH läuft weiter."),
        "pair.off.failed": "Dropbear ließ sich nicht abschalten ({why}); es läuft neben OpenSSH weiter.",
        "pair.off.removed": (
            "Dropbear ist aus: angehalten, abgeschaltet und seine Pakete ({packages}) mit der Paketverwaltung des "
            "Boards entfernt; ihre Konfigurationsdateien bleiben auf dem Board."),
        "pair.off.alpine": "Dropbear ist aus: {note}.",
        "pair.off.stays": "Dropbear ist aus (vom Init-System angehalten und abgeschaltet); {note}.",
        "pair.plan.install": "{server} mit der Paketverwaltung des Boards installieren, einmal mit sudo: {commands}.",
        "pair.plan.prepare": "{first}, dann {second}",
        "pair.plan.there": "Der sshd von OpenSSH ist auf dem Board schon installiert: Nichts wird installiert.",
        "pair.plan.start": (
            "sshd neben Dropbear auf Port {port} antworten lassen (mit llmcfs Datei {file}, wenn seine Konfiguration "
            "einen anderen Port nennt), fehlende Host-Schlüssel erzeugen (ssh-keygen -A), die Konfiguration "
            "prüfen (sshd -t) und sshd starten."),
        "pair.plan.session": "Deine laufende Sitzung bleibt offen, bis der neue SSH-Server auf seinem Port antwortet.",
        "pair.plan.key": (
            "Der neue sshd hat eigene Host-Schlüssel: Du bestätigst seinen Fingerabdruck wie bei einem neuen Board, "
            "dann wird das Board dort mit der root-eigenen Schlüsselzeile gekoppelt und ab da über Port {port} "
            "erreicht."),
        "pair.plan.dropbear": "Dropbear bleibt, wie es ist; ob es entfernt wird, ist danach eine eigene Frage.",
        "pair.plan.alpine": (
            "Nur wenn du auf diese Frage Ja sagst: Das Init-System hält Dropbear an und schaltet es ab. Unter Alpine "
            "wird es nicht entfernt: apk würde auch die Bibliotheken entfernen, die nur Dropbear mitgebracht hat, "
            "deshalb bleiben seine Pakete installiert."),
        "pair.plan.remove": (
            "Nur wenn du auf diese Frage Ja sagst: Das Init-System hält Dropbear an und schaltet es ab, dann "
            "entfernt die Paketverwaltung des Boards nur die Pakete, die es liefern{going}, mit remove, nie mit "
            "purge oder autoremove; seine Konfiguration bleibt also."),
        "pair.plan.initramfs": (
            "dropbear-initramfs bleibt installiert (es entsperrt beim Booten eine verschlüsselte Platte) und mit ihm "
            "dropbear-bin, das es braucht."),
        "pair.plan.dietpi": (
            "Unter DietPi nutzen beide Schritte apt, die Paketverwaltung unter DietPi, wie auf jedem Debian-System; "
            "die eigene Software-Liste von DietPi wird nicht benutzt oder geändert."),
        "pair.ask.done_openssh": (
            "OpenSSH antwortet auf Port {port}, und der Schlüssel des Frameworks ist dort mit der root-eigenen "
            "Schlüsselzeile gekoppelt."),
        "pair.ask.done_dropbear": (
            "Dropbear antwortet auf Port {port}, und der Schlüssel des Frameworks meldet sich dort an "
            "(Dropbear-Stufe)."),
        "pair.server.openssh": "OpenSSH",
        "pair.server.dropbear": "Dropbear",
        "pair.server.unknown": "einen SSH-Server, den das Framework noch nicht kennt",
        "pair.switch.no-dropbear": "das Programm von Dropbear ist nach der Installation nicht da",
        "pair.switch.dropbear-verify": (
            "das Board hat kein Werkzeug, das die Signatur des Frameworks prüfen kann (ssh-keygen oder openssl), "
            "und ohne "
            "diese Prüfung legt das Framework seinen Schlüssel nie bei Dropbear ab"),
        "pair.switch.sign-in": "das Framework konnte sich am neuen SSH-Server nicht mit seinem Schlüssel anmelden",
        "pair.switch.host-key-changed": (
            "der neue SSH-Server zeigt einen anderen Host-Schlüssel als den, den du früher für ihn bestätigt "
            "hast; sieh "
            "zuerst nach dem Board"),
        "pair.off.kept": (
            "{server} ist aus: angehalten und abgeschaltet. Es bleibt installiert, der Weg zurück braucht also keinen "
            "Download."),
        "pair.off.not_off": "{server} ließ sich nicht abschalten ({why}); es läuft weiter.",
        "pair.plan.dropbear_there": "Dropbear ist auf dem Board schon installiert: Nichts wird installiert.",
        "pair.plan.dropbear_back": (
            "Den eigenen Dropbear-Dienst des Boards wieder starten; er antwortet wie früher auf Port {port}."),
        "pair.plan.dropbear_start": (
            "Dropbear auf Port {port} neben OpenSSH als eigenen Dienst starten ({service}); keine "
            "Konfigurationsdatei der "
            "Distribution wird geändert, und er nimmt keine Anmeldung als root an."),
        "pair.plan.dropbear_key": (
            "Dropbear hat einen eigenen Host-Schlüssel: Du bestätigst seinen Fingerabdruck wie bei einem neuen "
            "Board. Der "
            "Schlüssel des Frameworks arbeitet dort dann auf der Dropbear-Stufe, eine Stufe schwächer als "
            "OpenSSH: Seine "
            "Zeile steht in der eigenen authorized_keys des Kontos. Das Board ist ab dann auf Port {port} erreichbar."),
        "pair.plan.openssh_stays": "OpenSSH bleibt, wie es ist; was daraus wird, ist danach eine eigene Frage.",
        "pair.old.ask": "Das Framework erreicht das Board jetzt über {new} auf Port {port}. Was wird aus {server}?",
        "pair.old.keep": "{server} auf Port {port} als Rückfall weiterlaufen lassen",
        "pair.old.off": "{server} abschalten; es bleibt installiert, der Weg zurück braucht also keinen Download",
        "pair.old.remove": (
            "Dropbear entfernen: anhalten, dann nur die Pakete entfernen, die es liefern ({going}), ohne purge und "
            "autoremove"),
        "pair.old.kept": (
            "{server} läuft auf Port {port} weiter, und der Schlüssel des Frameworks meldet sich dort an: Das ist dein "
            "Rückfall."),
        "pair.old.kept_no_key": (
            "{server} läuft auf Port {port} weiter, aber der Schlüssel des Frameworks kann sich dort nicht "
            "anmelden. Für "
            "das Framework ist es also kein Rückfall. Deine eigene Anmeldung dort bleibt unberührt."),
        "pair.tier.root": (
            "root-eigene Schlüsselzeile (OpenSSH mit sudo): Das Konto auf dem Board kann weder die Schlüsselzeile "
            "des Frameworks noch sein Gate oder seinen Signierschlüssel ändern"),
        "pair.tier.dropbear": (
            "Dropbear-Stufe, eine Stufe schwächer: Gate und Signierschlüssel gehören root, aber die Schlüsselzeile "
            "steht in der eigenen authorized_keys des Kontos, das Konto selbst könnte sie also ändern (ein "
            "gestohlener Schlüssel nicht)"),
        "pair.tier.home": (
            "Home-Gate, schwächerer Schutz: kein sudo, deshalb liegen Gate und Signierschlüssel im Home des Kontos; "
            "ein gestohlener Schlüssel führt weiter nur llmcfs Vorgänge aus, aber alles, was als das Konto läuft, "
            "könnte sie ändern"),
        "pair.tier.password": "kein Schlüssel des Frameworks: Das Board wird jedes Mal mit deinem Passwort erreicht",
        "pair.tier.unrestricted":
            "unbeschränkter Schlüssel aus einer früheren Kopplung: Er führt alles aus, was das Konto darf",
        "pair.tier_name.dropbear": "Dropbear-Stufe, eine Stufe schwächer",
        "pair.tier_name.home": "Home-Gate, schwächerer Schutz",
        "pair.choice.openssh": (
            "das Board auf OpenSSH umstellen (mit sudo installiert, wenn es fehlt; Dropbear bleibt, bis du es "
            "getrennt sagst), dann mit der root-eigenen Schlüsselzeile koppeln"),
        "pair.choice.dropbear": "die Dropbear-Stufe nehmen (eine Stufe schwächer als OpenSSH)",
        "pair.choice.home": "das Home-Gate nehmen (schwächerer Schutz, kein sudo)",
        "pair.choice.password": "keinen Schlüssel des Frameworks nehmen: weiter mit dem Passwort anmelden",
        "pair.sentence": "{text}.",
        "pair.upgrade": (
            "Zur root-eigenen Schlüsselzeile kommst du so: Kopple das Board mit seinem Passwort neu (ein Scan des "
            "Boards mit seinem Passwort, im CLI oder in der GUI) und wähle die Umstellung auf OpenSSH; das Konto auf "
            "dem Board braucht sudo."),
        "pair.use_refused": (
            "Der Enterprise-Modus lehnt dieses Board ab: Der Schlüssel des Frameworks dort ist auf dieser Stufe: "
            "{name}. Das gilt im Enterprise-Modus als zu unsicher (er braucht OpenSSH mit sudo und die root-eigene "
            "Schlüsselzeile). Auf dem Board wurde nichts getan. So geht es weiter: Kopple das Board mit seinem "
            "Passwort neu und wähle die Umstellung auf OpenSSH (das Konto auf dem Board braucht sudo), dann bekommt "
            "es die root-eigene Schlüsselzeile; oder wähle bei dieser Kopplung die Anmeldung mit Passwort; oder "
            "stelle das Framework in seinen Einstellungen auf den privaten Modus um (das kannst nur du)."),
        "pair.offer.refused":
            "Der Enterprise-Modus lehnt das ab: {names}. Das gilt dort als zu unsicher; er braucht OpenSSH mit sudo.",
        "pair.offer.line": "{number}. {text}",
        "pair.offer.proposed": "{text} (Vorschlag aus der Probe des Boards)",
        "pair.name.root": "die root-eigene Schlüsselzeile",
        "pair.name.dropbear": "die Dropbear-Stufe",
        "pair.name.home": "das Home-Gate",
        "pair.name.password": "die Anmeldung mit Passwort",
        "pair.name.openssh": "die Umstellung auf OpenSSH",
        "pair.offer.disagrees": (
            "Die gespeicherte Probe des Boards schlug {name} vor, aber das Board sagt jetzt etwas anderes; die "
            "Auswahl folgt dem, was das Board jetzt sagt."),
        "pair.choice_unknown": "{choice} ist kein Weg, den Schlüssel des Frameworks auf ein Board zu bringen",
        "pair.choice_not_offered": "dieses Board bietet {choice} nicht an ({text})",
        "pair.told.enterprise": (
            "Dieses Framework läuft im Enterprise-Modus, der nur OpenSSH mit sudo nimmt (die root-eigene "
            "Schlüsselzeile): Die schwächere Dropbear-Stufe und das Home-Gate sind dort als zu unsicher abgelehnt."),
        "pair.told.declined": (
            "Du hast jeden Weg abgelehnt, den Schlüssel des Frameworks auf dieses Board zu bringen; es nutzt weiter "
            "dein Passwort."),
        "pair.no_gate": (
            "Dieses Board kann llmcfs Befehls-Gate nicht mit der root-eigenen Schlüsselzeile aufnehmen ({why}), "
            "deshalb wurde der Schlüssel des Frameworks nicht installiert und auf dem Board nichts geändert. Das "
            "Framework nimmt nie von selbst einen schwächeren Schlüssel: Behebe das auf dem Board und kopple neu, "
            "oder wähle einen anderen Weg, wenn du gefragt wirst."),
        "pair.switch_stopped": (
            "Die Umstellung dieses Boards auf {server} hielt an ({why}). {old} und dein jetziger Zugang bleiben, "
            "wie sie "
            "waren; was die Umstellung schon installiert hatte, bleibt auf dem Board."),
        "pair.other_ways":
            "Du kannst einen anderen Weg wählen, wenn du das Board mit seinem Passwort neu koppelst: {ways}.",
        "pair.no_paramiko": "SSH braucht das Paket „paramiko“.",
        "pair.bad_public_line": (
            "Die öffentliche Schlüsselzeile des Frameworks ist kein einfacher öffentlicher SSH-Schlüssel; nichts "
            "wurde installiert."),
        "pair.no_tier": "{tier} ist keine Stufe, die das Framework installiert; nichts wurde installiert.",
        "pair.not_installed": "Der Schlüssel des Frameworks ließ sich nicht installieren: {said}",
        "pair.host_key_changed": (
            "Der Host-Schlüssel von {address} hat sich GEÄNDERT. Das kann ein neu installiertes Gerät sein, oder "
            "jemand sitzt dazwischen. Prüfe das Gerät und entferne dann seine Zeile aus der Datei known_hosts des "
            "Frameworks, um ihm wieder zu vertrauen."),
        "pair.key.long": "Der eingefügte Text ist zu lang für einen Host-Schlüssel.",
        "pair.key.empty": "Es wurde kein Host-Schlüssel eingefügt.",
        "pair.key.lines": "Der eingefügte Text hat mehr als eine Zeile; füge nur die eine Schlüsselzeile ein.",
        "pair.key.no_line": (
            "Der eingefügte Text ist keine Zeile eines SSH-Host-Schlüssels (zum Beispiel die Zeile aus "
            "/etc/ssh/ssh_host_ed25519_key.pub des Boards)."),
        "pair.key.several":
            "Die eingefügte Zeile enthält mehr als einen Schlüssel; füge nur die eine Schlüsselzeile ein.",
        "pair.key.no_paramiko": "Um einen Host-Schlüssel zu lesen, braucht es das Paket „paramiko“.",
        "pair.key.unreadable": "Der eingefügte Host-Schlüssel lässt sich nicht lesen ({error}).",
        "pair.key.other_type": "Die eingefügten Schlüsseldaten haben einen anderen Typ, als ihre Zeile sagt.",
        "pair.key.no_client":
            "dieser Computer hat keinen OpenSSH-Client (ssh), den ein Board hinter einem Jump-Host braucht",
        "pair.key.jump": (
            "der Schlüssel von {host} ließ sich nicht über seinen Jump-Host lesen (der Jump-Host oder das Board ist "
            "nicht erreichbar)"),
        "pair.move.address": "Die neue Adresse ist kein Hostname und keine IP-Adresse mit einem Port von 1 bis 65535.",
        "pair.move.no_key": (
            "Die Datei known_hosts des Frameworks enthält den vertrauten Schlüssel des Boards für seine Adresse "
            "nicht mehr; füge den Host-Schlüssel des Boards ein oder lies ihn vom Board."),
        "pair.move.same": "Es würde sich nichts ändern: Das Board hat diese Adresse und diesen Host-Schlüssel schon.",
        "pair.move.no_audit": "Die Änderung konnte nicht ins Audit-Log geschrieben werden; nichts wurde geändert.",
        "pair.move.audit":
            "Die Änderung konnte nicht ins Audit-Log geschrieben werden ({error}); nichts wurde geändert.",
        "pair.move.stale": (
            "Die Datei known_hosts des Frameworks hat sich geändert, seit die Änderung gezeigt wurde; nichts wurde "
            "geändert. Sieh dir das Board noch einmal an."),
        "pair.move.not_saved": "Die Datei known_hosts des Frameworks ließ sich nicht schreiben ({error}).",
        "pair.code.digits": "Der Code sind die 8 Ziffern, die das Board auf seiner Konsole zeigt.",
        "pair.code.no_pynacl": "Das Koppeln per Code braucht das Paket „pynacl“.",
        "pair.code.start": "Die Kopplung konnte nicht beginnen (SPAKE2).",
        "pair.code.side": "Die SPAKE2-Nachricht des Boards ist keine der Seite A.",
        "pair.code.message": "Die SPAKE2-Nachricht des Boards ist nicht gültig.",
        "pair.code.sealed": "Eine versiegelte Nachricht des Boards lässt sich nicht öffnen.",
        "pair.code.closed": "Das Board hat die Verbindung geschlossen.",
        "pair.code.large": "Das Board hat einen zu großen Nachrichtenblock geschickt.",
        "pair.code.content": "Der Kopplungsinhalt ist zu groß.",
        "pair.code.no_json": "Die Antwort des Boards ist kein JSON-Objekt.",
        "pair.code.no_end": "Das Board hat nicht gesagt, wie sein Root-Schritt ausging.",
        "pair.code.not_local": (
            "Die Adresse des Boards liegt nicht an einer lokalen Verbindung; das Koppeln per Code geht nur über ein "
            "Kabel, das WLAN des Computers oder des Boards oder das eigene Netz."),
        "pair.code.no_answer": "Das Board antwortet auf seinem Kopplungsport nicht ({error}).",
        "pair.code.other": "Die Gegenseite ist kein Board, das mit diesem Framework koppelt.",
        "pair.code.wrong": (
            "Der Code war falsch: Das Board hat ihn nicht angenommen (jeder falsche Code verbraucht einen seiner "
            "drei Versuche)."),
        "pair.code.refused": "Das Board hat den Kopplungsinhalt nicht angenommen.",
        "pair.code.broke": "Die Verbindung zum Board brach ab ({error}).",
        "pair.probe.too_much": "das Gerät hat mehr als {limit} Byte geschickt",
        "pair.probe.timeout": "keine Antwort innerhalb von {seconds} s",
        "pair.probe.lost": "die SSH-Verbindung schlug fehl: {error}",
        "pair.probe.missing": "{script} fehlt in dieser Installation: {error}",
        "pair.probe.status": "{script} endete mit Status {status}",
        "pair.probe.unreadable": "{script} hat eine Datei geschickt, die das Framework nicht lesen kann: {error}",
        "pair.scan.login": "Die Anmeldung an {board} ging nicht: {error}",
        "pair.scan.probe": "Die Probe auf {host} schlug fehl: {error}",
        "pair.scan.cancelled": "Der Scan von {host} wurde abgebrochen.",
        "pair.scan.save": "Das Profil ließ sich nicht speichern: {error}",
        "pair.kit.unpaired": "Die Kopplung ist nicht in diesem Kit: {why}. Das Probe-Kit liest nur die Hardware.",
        "pair.kit.foreign": (
            "Im Ordner liegen schon Dateien von dir, die das Probe-Kit ersetzen würde: {files}. Wähle einen leeren "
            "Ordner (oder den Ordner eines früheren Probe-Kits); nichts wurde geschrieben."),
        "pair.key_root": (
            "Der Schlüssel des Frameworks auf diesem Board führt jetzt nur noch llmcfs Vorgänge aus (sein "
            "Befehls-Gate), seine Zeile steht in einer root-eigenen Datei, die das Konto nicht ändern kann, und das "
            "Board führt nur Runtimes und Pakete aus, die mit dem Schlüssel des Frameworks signiert sind; die eigene "
            "Anmeldung des Kontos und seine anderen Schlüssel bleiben, wie sie waren."),
        "pair.own_login": (
            "entferne die Schlüsselzeile des Frameworks mit deiner eigenen Anmeldung auf dem Board als root (die "
            "Datei {folder}/KONTO, und auf einem vor 3.3.0 gekoppelten Board seine Zeile, die auf "
            "llm-cross-compiler-framework endet, in ~/.ssh/authorized_keys), dann kopple das Board mit seinem "
            "Passwort neu"),
        "pair.older_gate": (
            "llmcfs Befehls-Gate auf diesem Board ist älter als das dieses Frameworks; Vorgänge, die das alte Gate "
            "nicht kennt, werden dort abgelehnt. Ein beschränkter Schlüssel kann sein eigenes Gate nicht erneuern: "
            "Kopple das Board mit seinem Passwort neu. Nimmt das Board kein Passwort über SSH an, dann zuerst: {how}."),
        "pair.no_root_helper": (
            "in den Deploy-Einstellungen steht die systemd-Unit, aber llmcfs Root-Helfer und seine genauen "
            "sudo-Regeln sind nicht auf dem Board, und der Schlüssel des Frameworks führt nur llmcfs Vorgänge aus, "
            "die sie nicht installieren können. Stelle die Deploy-Einstellungen auf das Startskript um (--install "
            "user), oder: {how} (das sudo -n des Kontos muss dann gehen). Nichts wurde geändert"),
        "pair.not_restricted_yet": (
            "Der Schlüssel des Frameworks auf diesem Board ist noch NICHT beschränkt: Die Deploy-Einstellung systemd "
            "braucht zuerst llmcfs Root-Helfer und seine genauen sudo-Regeln, und die ließen sich nicht installieren "
            "({why}). Der Schlüssel führt weiter alles aus, was dieses Konto darf; behebe das auf dem Board und "
            "deploye neu, oder stelle die Deploy-Einstellungen auf das Startskript um (--install user) und deploye "
            "neu, um ihn zu beschränken."),
        "pair.helper_there": (
            "llmcfs Root-Helfer und seine genauen sudo-Regeln sind auf dem Board installiert (die systemd-Unit "
            "braucht keine anderen sudo-Rechte)."),
        "pair.not_restricted": (
            "Der Schlüssel des Frameworks auf diesem Board ist NICHT beschränkt: Seine Zeile und llmcfs "
            "Signierschlüssel ließen sich nicht an root-eigene Orte legen ({why}). Er führt weiter alles aus, was "
            "dieses Konto darf; behebe das auf dem Board und kopple es mit dem Passwort des Boards neu."),
    },
}
