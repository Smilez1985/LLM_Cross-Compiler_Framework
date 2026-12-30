#!/usr/bin/env python3
"""
What the harnesses and a board's root readiness say, in English and German: taking a harness in and reading its archive
or disk image (runtime/bundle/harness.py, utils/archives.py, utils/ext4_read.py), its run on the board
(runtime/bundle/harness_run.py) and what llmcf-install needs there (runtime/bundle/readiness.py). Sentences of
utils/said.py: a window reads them in its own language, the command line and the log in English.
"""

TEXTS = {
    "en": {
        "harn.f.id": "id: 2 to 40 lower-case letters, digits and hyphens, starting with a letter",
        "harn.f.title": "title: 1 to 80 printable characters",
        "harn.f.kind": "kind is one of {kinds}",
        "harn.f.location": "location: an https link to the repository, without a user name or password",
        "harn.f.pin_commit": "pin: the full 40-character commit",
        "harn.f.ref": "ref: a branch or tag name",
        "harn.f.ref_git": "ref is for a git repository only",
        "harn.f.pin_sha": "pin: the archive's sha256 (64 hex characters)",
        "harn.f.pin_folder": "a folder has no pin; its tree checksum is taken at intake",
        "harn.f.partition": "image_partition: for a disk image only, the partition's number (0 the first)",
        "harn.f.image_path": "image_path: for a disk image only, the harness's folder inside the partition",
        "harn.f.dry_run": "dry_run_args: up to 8 options such as --dry-run",
        "harn.f.assume_yes": "assume_yes: NAME=value, such as CHIMERA_ASSUME_YES=1",
        "harn.f.exit_codes": "exit_codes: codes 0 to 255, each meaning done or findings",
        "harn.f.relative": "{field}: a path inside the harness, such as installer/install.sh",
        "harn.link_leaves": "{path}: a link that leaves the harness",
        "harn.too_large": "the harness is larger than {mb} MB",
        "harn.no_file": "{path}: not a file (a device or another special file)",
        "harn.too_many": "the harness has more than {count} files",
        "harn.tree_retake": "the stored tree does not match what was taken in; take the harness in again",
        "harn.not_packed": "the harness is not packed for a bundle yet; the person's own plan packs it",
        "harn.cannot_pack": "the harness cannot be packed for the board: {error}",
        "harn.hard_no_file": "{path}: a hard link to an entry that is not a file",
        "harn.arch.unread": "archive: it cannot be read: {error}",
        "harn.arch.not_taken": "the archive cannot be taken in: {error}",
        "harn.arch.hard_missing": "{path}: a hard link to an entry the archive does not have",
        "harn.arch.outside": "{path}: an archive entry outside the harness",
        "harn.arch.zip_link": "{path}: a link in a zip archive",
        "harn.one.name": (
            "a harness of one file keeps its file's name, and {name} is not one the framework takes: rename the file "
            "to letters, digits, '.', '_' and '-'"),
        "harn.one.installer": "installer: a harness of one file is that file itself: give the installer {name}",
        "harn.one.neither": "archive: a compressed file that holds neither a tar archive nor a script or a program",
        "harn.arch.zstd":
            "a zstd-compressed file: {error} (this Python reads zstd from 3.14 on; a newer 7-Zip reads it too)",
        "harn.img.inside": "archive: a disk image inside this file, which is not read this way",
        "harn.img.one_fs": "image_partition: this file has one file system and no partitions to choose from",
        "harn.arch.zstd_streams": "archive: a zstd file that holds more than one stream",
        "harn.img.many": "the disk image has more than {count} partitions",
        "harn.img.count": "image_partition: the image has {count} partitions (0 to {last})",
        "harn.img.several": (
            "the disk image holds {installer} more than once ({where}); name the partition (image_partition) and the "
            "folder (image_path) to take"),
        "harn.img.none": "no partition of the disk image holds {installer} (it has {count})",
        "harn.img.path": "image_path: {folder}/{installer} is not a file in partition {number} of the disk image",
        "harn.img.path_part": "image_path: {folder}/{installer} is not a file in partition {number}",
        "harn.img.search": (
            "the search for {installer} read {count} folders of partition {number} without an end; name the folder "
            "(image_path)"),
        "harn.img.twice": "{path}: a folder reached twice (a damaged or crafted image)",
        "harn.img.name": "{folder}/{name}: a name this framework does not take",
        "harn.img.unread": "the disk image cannot be read: {error}",
        "harn.img.not_taken": "partition {number} of the disk image cannot be taken in: {error}",
        "harn.img.both": (
            "image_partition: partitions {first} and {second} of the disk image both hold {installer}; name the one "
            "to take (its number, 0 the first)"),
        "harn.img.no_part": "no partition of the disk image holds {installer}{more}",
        "harn.git.modes": "the modes of the harness's files cannot be read from git: {error}",
        "harn.git.link": "{path}: a link in the repository that cannot be read",
        "harn.git.no_ref": "{repository} has no branch or tag {ref}",
        "harn.git.not_taken": "the repository cannot be taken in: {error}",
        "harn.git.other": "the repository gave commit {got}, not {want}",
        "harn.git.folder": "the git folder of the harness's checkout could not be removed",
        "harn.arch.missing": "archive: the file is not there",
        "harn.arch.sha": "archive: its sha256 is not the one given",
        "harn.no_folder": "folder: it is not there",
        "harn.no_installer": "installer: {installer} is not a file in the harness",
        "harn.tree": "the stored tree does not match what was taken in",
        "harn.run.several": "bundle {bundle} has several harness components; name one: {names}",
        "harn.run.not_allowed": "bundle {bundle} lets no harness run (no root action run_harness)",
        "harn.run.no_harness": "component {component} carries no harness",
        "harn.run.mode": "not a mode of a harness run: {mode} (dry, run or run-yes)",
        "harn.run.no_dry":
            "harness {harness} names no dry run of its own; the report before is what the bundle says about it",
        "harn.run.no_yes": (
            "bundle {bundle} carries no assume-yes switch of harness {harness} (that is the person's opt-in when the "
            "bundle is built); its questions are answered live"),
        "harn.run.output": "the board's answer to reading the installer's output did not read",
        "harn.run.damaged": "the installer's output came back damaged; attach again",
        "harn.run.gap": "the installer's output on the board does not continue where it was read",
        "harn.run.answer": "an answer is one line of plain text",
        "harn.run.index": "the board's index of the records did not read",
        "harn.run.part": "the board's answer to reading a part of the records did not read",
        "harn.run.part_damaged": "a part of the records came back damaged; read the report again",
        "harn.run.record":
            "the record {name} did not arrive whole (its sha256 differs); read the report again: it is read anew",
        "harn.run.no_ready": "The board's root readiness cannot be set up here: {problem}.",
        "harn.arc.no_path": "Security: an entry of the archive's listing has no path",
        "harn.arc.no_field": "Security: a line of the archive's listing that is no field: {line}",
        "harn.arc.twice":
            "Security: an entry of the archive's listing names {field} twice (a name with a line break?)",
        "harn.arc.absolute": "Security: an absolute path in the archive: {path}",
        "harn.arc.outside": "Security: a path out of the folder in the archive: {path}",
        "harn.arc.hard_out": "Security: a hard link out of the folder in the archive: {path} -> {target}",
        "harn.arc.hard_missing": "Security: a hard link to an entry the archive does not have: {path} -> {target}",
        "harn.arc.special": "Security: a device, FIFO or socket in the archive: {path}",
        "harn.arc.link_out": "Security: a link out of the folder in the archive: {path} -> {target}",
        "harn.arc.many": "the archive has more than {count} files",
        "harn.arc.large": "the archive unpacks to more than {mb} MB",
        "harn.arc.unlisted": "Security: 7-Zip wrote what the listing did not name: {path}",
        "harn.ext.table": "the disk image's partition table names a partition beyond the end of the file",
        "harn.ext.gpt_header": "the disk image's GPT header is not one this framework reads",
        "harn.ext.gpt": "the disk image's GPT names a partition beyond the end of the file",
        "harn.ext.beyond": "the file system points beyond its partition (a damaged or crafted image)",
        "harn.ext.ends": "the image ends inside the file system",
        "harn.ext.no_fs": "no ext2/3/4 file system there",
        "harn.ext.block_size": "the file system's block size is not one this framework reads",
        "harn.ext.superblock": "the ext file system's superblock is damaged",
        "harn.ext.inode": "an inode number out of range ({number})",
        "harn.ext.inline": "a file stored inline in its inode, which this framework does not read",
        "harn.ext.extents_deep": "an extent tree deeper than ext4 allows (a damaged or crafted image)",
        "harn.ext.extents": "a damaged extent tree",
        "harn.ext.block_map": "a block map that points to itself (a damaged or crafted image)",
        "harn.ext.file_large": "a file larger than {mb} MB",
        "harn.ext.no_dir": "not a directory",
        "harn.ext.dir": "a damaged directory",
        "harn.ext.not_there": "{path}: not there in the file system",
        "harn.arc.unread": "7-Zip cannot read it: {why}",
        "harn.arc.not_extracted": "7-Zip could not extract it: {why}",
        "harn.arc.code": "exit code {code}",
        "harn.arc.wrong_password": "the password is not right",
        "harn.arc.encrypted": "the archive is encrypted and needs its password",
        "harn.ext.features": "the ext file system uses features this framework does not read: {features}",
        "harn.img.place": "partition {number}, folder {folder}",
        "harn.img.unread_one": "{number} ({error})",
        "harn.img.unread_more": "; partitions that could not be read: {parts}",
        "harn.run.no_component": "bundle {bundle} has no harness component",
        "harn.run.no_component_named": "bundle {bundle} has no harness component {component}",
        "harn.run.no_component_next":
            "Build a bundle with the block harness-agent and its variable harness set to the harness's id.",
        "harn.run.not_ready": "the board's root readiness is not set up",
        "harn.run.not_ready_next": (
            "Set up the board's root readiness for bundle {bundle} first (its Prepare root step), then apply the "
            "bundle's root actions, which place the harness."),
        "harn.run.silent": "llmcf-install did not answer (exit {status})",
        "harn.run.disk_next": (
            "Free space on this computer, then read the report again: what arrived stays and the rest is read on "
            "from there."),
        "harn.run.head": "Harness {harness} ({mode}) run {run} of bundle {bundle}, component {component}: {status}",
        "harn.run.head_code": "{head}, exit code {code}",
        "harn.run.is_starting": "starting",
        "harn.run.is_running": "running",
        "harn.run.is_ended": "ended",
        "harn.run.dropped_records": (
            "the connection to the board dropped while the records came; reading on from what arrived "
            "({tries}/{most})"),
        "harn.run.dropped": (
            "the connection to the board dropped; attaching again from byte {offset} ({tries}/{most}) - the "
            "installer goes on there"),
        "harn.miss.sudo": "the board has no sudo",
        "harn.miss.signers": "the board holds no root-owned signing key of the framework",
        "harn.miss.helper": "llmcf-install is not at its root-owned place {helper}",
        "harn.miss.helper-update": "llmcf-install at {helper} is not this bundle's (it is updated with the same yes)",
        "harn.miss.dropin": "no sudo rule lets the board account run llmcf-install without a password ({rule})",
        "harn.miss.dropin-update": (
            "the sudo rule {rule} is an older one without the harness, clock or package actions (it is replaced with "
            "the same yes)"),
        "harn.signers_how": (
            "pair the board again with its password (a scan of the board with its password, in the CLI or the GUI) "
            "and take the root-owned key line; it puts the framework's signing key in root-owned files"),
        "harn.why.via": "not a way to reach root",
        "harn.why.bundle": "not a bundle id",
        "harn.why.account": "the board account is root or its name is not a plain account name",
        "harn.why.home": "the board account's home folder is not a plain path",
        "harn.why.no-sudo": "the board has no sudo, and root's password through su was not chosen",
        "harn.why.no-su": "the board has neither sudo nor su",
        "harn.why.su-refused": "su did not take root's password (nothing was changed)",
        "harn.why.no-manager": (
            "the board has no package manager the framework knows (apt, dnf, zypper, pacman, apk) to install sudo "
            "with"),
        "harn.why.no-package-db":
            "pacman has no package database yet: update the board's system first (sudo pacman -Syu)",
        "harn.why.lists": "the package manager could not read its package lists",
        "harn.why.install": "the package manager could not install sudo (its output stays on the board)",
        "harn.why.no-signer": "the board holds no root-owned signing key of the framework: {how}",
        "harn.why.needs-password": "sudo asks for a password on this board",
        "harn.why.sudo-refused": "sudo did not take the password (nothing more was changed)",
        "harn.why.no-bundle": "the bundle's llmcf-install is not on the board yet (deploy the bundle first)",
        "harn.why.tmp": "the board could not make a private folder",
        "harn.why.not-signed":
            "the bundle's llmcf-install on the board is not signed with the framework's signing key",
        "harn.why.helper-sha": "the bundle's llmcf-install on the board is not the one this framework built",
        "harn.why.helper-changed": "llmcf-install changed while it was put in place; it was removed again",
        "harn.why.sudo": "sudo refused a step (nothing more was changed)",
        "harn.why.no-visudo": "the board has no visudo to check the sudo rule",
        "harn.why.sudoers": "visudo did not accept the sudo rule; it was not moved in",
        "harn.why.dropin": (
            "the sudo rule is in place, but sudo does not read it (the board's sudoers has no includedir for "
            "/etc/sudoers.d)"),
        "harn.why.enterprise-su":
            "enterprise mode reaches root only through the board account's sudo, never through su",
        "harn.why.unknown": "the board gave no answer the framework knows",
        "harn.enterprise_sudo":
            "enterprise mode needs OpenSSH with sudo on the board (the root-owned key line); the board has no sudo",
        "harn.plan.there": (
            "The board's root readiness is there: sudo, the root-owned signing key, llmcf-install at {helper} and "
            "its sudo rule {rule}."),
        "harn.plan.there_window": (
            "The board's root readiness is there: sudo, the root-owned signing key, llmcf-install at {helper} and "
            "the root window of llmcf's own account."),
        "harn.plan.sudo": (
            "Install sudo with the board's package manager, as root once through su (root's password, typed by you, "
            "sent on stdin only): {commands}."),
        "harn.plan.signers": (
            "The board holds no root-owned signing key of the framework, which llmcf-install checks the bundle "
            "against. This setup never writes it: {how}; then deploy again."),
        "harn.plan.helper_put": (
            "Put {program} of this bundle at {helper}, root-owned (0755): copied from the bundle on the board after "
            "its signature is checked against the root-owned signing key and its sha256 against the one this "
            "framework built, and checked again in place."),
        "harn.plan.helper_replace": (
            "Replace {program} of this bundle at {helper}, root-owned (0755): copied from the bundle on the board "
            "after its signature is checked against the root-owned signing key and its sha256 against the one this "
            "framework built, and checked again in place."),
        "harn.plan.rule_write": (
            "Write the sudo rule {rule} (root-owned, 0440, checked with visudo -cf before it is moved in): the board "
            "account may run only {helper} with its actions (plan, apply, status, rollback, uninstall, "
            "plan-uninstall, and the harness run's start, read, answer, stop and records), without a password; "
            "nothing else."),
        "harn.plan.rule_replace": (
            "Replace the older sudo rule {rule} (root-owned, 0440, checked with visudo -cf before it is moved in): "
            "the board account may run only {helper} with its actions (plan, apply, status, rollback, uninstall, "
            "plan-uninstall, and the harness run's start, read, answer, stop and records), without a password; "
            "nothing else."),
        "harn.plan.root_nopass": "Root is reached once through the board account's sudo without a password.",
        "harn.plan.root_window": (
            "Root is reached once through the board account's sudo in a root window, which the framework opens with "
            "that account's password from your vault and closes at the end."),
        "harn.plan.root_password": (
            "Root is reached once through the board account's sudo with your password, typed once and sent on stdin "
            "only (never kept)."),
        "harn.plan.after_window": (
            "Afterwards the root actions run llmcf-install from that root-owned place only (in a root window after "
            "your yes), never from the account's own folders."),
        "harn.plan.after_rule": (
            "Afterwards the root actions run llmcf-install from that root-owned place only (sudo -n through the "
            "rule), never from the account's own folders."),
        "harn.done.set_up": "The board's root readiness is set up ({done}).",
        "harn.done.nothing": "The board's root readiness is set up (nothing was missing).",
        "harn.done.failed": "The board's root readiness could not be set up: {why}.",
        "harn.done.stopped": "The board's root readiness could not be set up: {why}. Done before it stopped: {done}.",
        "harn.done.sudo": "sudo installed",
        "harn.done.helper": "llmcf-install put at {helper}",
        "harn.done.helper_again": "llmcf-install at {helper} replaced",
        "harn.done.rule": "sudo rule {rule} written",
        "harn.done.rule_again": "older sudo rule {rule} replaced",
        "harn.gone.not": "The root readiness was not removed: {why}.",
        "harn.gone.done": "Removed: {paths}.",
        "harn.gone.nothing": "Nothing was there to remove.",
        "harn.declined": (
            "Nothing was set up. The root actions of bundle {bundle} cannot run on board {board} until its root "
            "readiness is there: {missing}. Set it up when you deploy again (say yes to its question), or on its own "
            "with the root readiness step of the CLI or of the Board bundle window."),
    },
    "de": {
        "harn.f.id": "id: 2 bis 40 Kleinbuchstaben, Ziffern und Bindestriche, am Anfang ein Buchstabe",
        "harn.f.title": "title: 1 bis 80 druckbare Zeichen",
        "harn.f.kind": "kind ist eines von {kinds}",
        "harn.f.location": "location: ein https-Link zum Repository, ohne Benutzernamen oder Passwort",
        "harn.f.pin_commit": "pin: der vollständige Commit mit 40 Zeichen",
        "harn.f.ref": "ref: ein Branch- oder Tag-Name",
        "harn.f.ref_git": "ref gibt es nur bei einem Git-Repository",
        "harn.f.pin_sha": "pin: der sha256 des Archivs (64 Hex-Zeichen)",
        "harn.f.pin_folder": "ein Ordner hat keinen pin; seine Prüfsumme wird bei der Aufnahme gebildet",
        "harn.f.partition": "image_partition: nur bei einem Disk-Image, die Nummer der Partition (0 ist die erste)",
        "harn.f.image_path": "image_path: nur bei einem Disk-Image, der Ordner des Harness in der Partition",
        "harn.f.dry_run": "dry_run_args: bis zu 8 Optionen wie --dry-run",
        "harn.f.assume_yes": "assume_yes: NAME=Wert, zum Beispiel CHIMERA_ASSUME_YES=1",
        "harn.f.exit_codes": "exit_codes: Codes von 0 bis 255, jeder heißt done oder findings",
        "harn.f.relative": "{field}: ein Pfad innerhalb des Harness, zum Beispiel installer/install.sh",
        "harn.link_leaves": "{path}: ein Link, der aus dem Harness hinausführt",
        "harn.too_large": "der Harness ist größer als {mb} MB",
        "harn.no_file": "{path}: keine Datei (ein Gerät oder eine andere Sonderdatei)",
        "harn.too_many": "der Harness hat mehr als {count} Dateien",
        "harn.tree_retake":
            "der gespeicherte Baum passt nicht zu dem, was aufgenommen wurde; nimm den Harness noch einmal auf",
        "harn.not_packed": "der Harness ist noch nicht für ein Bundle gepackt; der eigene Plan der Person packt ihn",
        "harn.cannot_pack": "der Harness lässt sich nicht für das Board packen: {error}",
        "harn.hard_no_file": "{path}: ein harter Link auf einen Eintrag, der keine Datei ist",
        "harn.arch.unread": "archive: Es lässt sich nicht lesen: {error}",
        "harn.arch.not_taken": "das Archiv lässt sich nicht aufnehmen: {error}",
        "harn.arch.hard_missing": "{path}: ein harter Link auf einen Eintrag, den das Archiv nicht hat",
        "harn.arch.outside": "{path}: ein Archiveintrag außerhalb des Harness",
        "harn.arch.zip_link": "{path}: ein Link in einem Zip-Archiv",
        "harn.one.name": (
            "ein Harness aus einer Datei behält ihren Namen, und {name} nimmt das Framework nicht: Gib der Datei "
            "einen Namen aus Buchstaben, Ziffern, '.', '_' und '-'"),
        "harn.one.installer":
            "installer: Ein Harness aus einer Datei ist diese Datei selbst: Gib als Installer {name} an",
        "harn.one.neither":
            "archive: eine komprimierte Datei, die weder ein Tar-Archiv noch ein Skript oder Programm enthält",
        "harn.arch.zstd": (
            "eine mit zstd komprimierte Datei: {error} (dieses Python liest zstd ab 3.14; ein neueres 7-Zip liest es "
            "auch)"),
        "harn.img.inside": "archive: ein Disk-Image in dieser Datei, das so nicht gelesen wird",
        "harn.img.one_fs": "image_partition: Diese Datei hat ein Dateisystem und keine Partitionen zur Auswahl",
        "harn.arch.zstd_streams": "archive: eine zstd-Datei mit mehr als einem Datenstrom",
        "harn.img.many": "das Disk-Image hat mehr als {count} Partitionen",
        "harn.img.count": "image_partition: Das Image hat {count} Partitionen (0 bis {last})",
        "harn.img.several": (
            "das Disk-Image enthält {installer} mehr als einmal ({where}); nenne die Partition (image_partition) und "
            "den Ordner (image_path), die genommen werden sollen"),
        "harn.img.none": "keine Partition des Disk-Images enthält {installer} (es hat {count})",
        "harn.img.path": "image_path: {folder}/{installer} ist keine Datei in Partition {number} des Disk-Images",
        "harn.img.path_part": "image_path: {folder}/{installer} ist keine Datei in Partition {number}",
        "harn.img.search": (
            "die Suche nach {installer} hat {count} Ordner von Partition {number} gelesen, ohne fertig zu werden; "
            "nenne den Ordner (image_path)"),
        "harn.img.twice": "{path}: ein Ordner, der zweimal erreicht wird (ein beschädigtes oder manipuliertes Image)",
        "harn.img.name": "{folder}/{name}: ein Name, den dieses Framework nicht nimmt",
        "harn.img.unread": "das Disk-Image lässt sich nicht lesen: {error}",
        "harn.img.not_taken": "Partition {number} des Disk-Images lässt sich nicht aufnehmen: {error}",
        "harn.img.both": (
            "image_partition: Die Partitionen {first} und {second} des Disk-Images enthalten beide {installer}; "
            "nenne die, die genommen werden soll (ihre Nummer, 0 ist die erste)"),
        "harn.img.no_part": "keine Partition des Disk-Images enthält {installer}{more}",
        "harn.git.modes": "die Dateirechte des Harness lassen sich nicht aus Git lesen: {error}",
        "harn.git.link": "{path}: ein Link im Repository, der sich nicht lesen lässt",
        "harn.git.no_ref": "{repository} hat keinen Branch oder Tag {ref}",
        "harn.git.not_taken": "das Repository lässt sich nicht aufnehmen: {error}",
        "harn.git.other": "das Repository lieferte den Commit {got}, nicht {want}",
        "harn.git.folder": "der Git-Ordner des ausgecheckten Harness ließ sich nicht entfernen",
        "harn.arch.missing": "archive: Die Datei ist nicht da",
        "harn.arch.sha": "archive: Der sha256 ist nicht der angegebene",
        "harn.no_folder": "folder: Er ist nicht da",
        "harn.no_installer": "installer: {installer} ist keine Datei im Harness",
        "harn.tree": "der gespeicherte Baum passt nicht zu dem, was aufgenommen wurde",
        "harn.run.several": "Bundle {bundle} hat mehrere Harness-Bestandteile; nenne einen: {names}",
        "harn.run.not_allowed": "Bundle {bundle} lässt keinen Harness laufen (keine Root-Aktion run_harness)",
        "harn.run.no_harness": "Bestandteil {component} hat keinen Harness",
        "harn.run.mode": "kein Modus eines Harness-Laufs: {mode} (dry, run oder run-yes)",
        "harn.run.no_dry":
            "Harness {harness} nennt keinen eigenen Probelauf; der Bericht vorab ist das, was das Bundle darüber sagt",
        "harn.run.no_yes": (
            "Bundle {bundle} hat keinen Schalter, mit dem Harness {harness} alles annimmt (das entscheidet die "
            "Person, wenn das Bundle gebaut wird); seine Fragen werden live beantwortet"),
        "harn.run.output": "die Antwort des Boards auf das Lesen der Installer-Ausgabe war nicht lesbar",
        "harn.run.damaged": "die Ausgabe des Installers kam beschädigt an; häng dich noch einmal an",
        "harn.run.gap": "die Ausgabe des Installers auf dem Board geht nicht dort weiter, wo zuletzt gelesen wurde",
        "harn.run.answer": "eine Antwort ist eine Zeile einfacher Text",
        "harn.run.index": "der Index der Aufzeichnungen auf dem Board war nicht lesbar",
        "harn.run.part": "die Antwort des Boards auf das Lesen der Aufzeichnungen war nicht lesbar",
        "harn.run.part_damaged": "ein Teil der Aufzeichnungen kam beschädigt an; lies den Bericht noch einmal",
        "harn.run.record": (
            "die Aufzeichnung {name} kam nicht vollständig an (ihr sha256 ist anders); lies den Bericht noch einmal: "
            "Sie wird neu gelesen"),
        "harn.run.no_ready": "Die Root-Bereitschaft des Boards lässt sich hier nicht einrichten: {problem}.",
        "harn.arc.no_path": "Sicherheit: Ein Eintrag in der Liste des Archivs hat keinen Pfad",
        "harn.arc.no_field": "Sicherheit: eine Zeile in der Liste des Archivs, die kein Feld ist: {line}",
        "harn.arc.twice":
            "Sicherheit: Ein Eintrag in der Liste des Archivs nennt {field} zweimal (ein Name mit Zeilenumbruch?)",
        "harn.arc.absolute": "Sicherheit: ein absoluter Pfad im Archiv: {path}",
        "harn.arc.outside": "Sicherheit: ein Pfad im Archiv, der aus dem Ordner hinausführt: {path}",
        "harn.arc.hard_out":
            "Sicherheit: ein harter Link im Archiv, der aus dem Ordner hinausführt: {path} -> {target}",
        "harn.arc.hard_missing":
            "Sicherheit: ein harter Link auf einen Eintrag, den das Archiv nicht hat: {path} -> {target}",
        "harn.arc.special": "Sicherheit: ein Gerät, FIFO oder Socket im Archiv: {path}",
        "harn.arc.link_out": "Sicherheit: ein Link im Archiv, der aus dem Ordner hinausführt: {path} -> {target}",
        "harn.arc.many": "das Archiv hat mehr als {count} Dateien",
        "harn.arc.large": "das Archiv wird entpackt größer als {mb} MB",
        "harn.arc.unlisted": "Sicherheit: 7-Zip hat geschrieben, was die Liste nicht nennt: {path}",
        "harn.ext.table": "die Partitionstabelle des Disk-Images nennt eine Partition hinter dem Dateiende",
        "harn.ext.gpt_header": "den GPT-Kopf des Disk-Images liest dieses Framework nicht",
        "harn.ext.gpt": "die GPT des Disk-Images nennt eine Partition hinter dem Dateiende",
        "harn.ext.beyond": "das Dateisystem zeigt hinter seine Partition (ein beschädigtes oder manipuliertes Image)",
        "harn.ext.ends": "das Image endet mitten im Dateisystem",
        "harn.ext.no_fs": "dort ist kein Dateisystem ext2/3/4",
        "harn.ext.block_size": "die Blockgröße des Dateisystems liest dieses Framework nicht",
        "harn.ext.superblock": "der Superblock des ext-Dateisystems ist beschädigt",
        "harn.ext.inode": "eine Inode-Nummer außerhalb des Bereichs ({number})",
        "harn.ext.inline": "eine Datei, die in ihrem Inode liegt; das liest dieses Framework nicht",
        "harn.ext.extents_deep":
            "ein Extent-Baum, der tiefer ist, als ext4 erlaubt (ein beschädigtes oder manipuliertes Image)",
        "harn.ext.extents": "ein beschädigter Extent-Baum",
        "harn.ext.block_map":
            "eine Block-Liste, die auf sich selbst zeigt (ein beschädigtes oder manipuliertes Image)",
        "harn.ext.file_large": "eine Datei, die größer als {mb} MB ist",
        "harn.ext.no_dir": "kein Verzeichnis",
        "harn.ext.dir": "ein beschädigtes Verzeichnis",
        "harn.ext.not_there": "{path}: im Dateisystem nicht da",
        "harn.arc.unread": "7-Zip kann es nicht lesen: {why}",
        "harn.arc.not_extracted": "7-Zip konnte es nicht entpacken: {why}",
        "harn.arc.code": "Exit-Code {code}",
        "harn.arc.wrong_password": "das Passwort stimmt nicht",
        "harn.arc.encrypted": "das Archiv ist verschlüsselt und braucht sein Passwort",
        "harn.ext.features": "das ext-Dateisystem nutzt Funktionen, die dieses Framework nicht liest: {features}",
        "harn.img.place": "Partition {number}, Ordner {folder}",
        "harn.img.unread_one": "{number} ({error})",
        "harn.img.unread_more": "; Partitionen, die sich nicht lesen ließen: {parts}",
        "harn.run.no_component": "Bundle {bundle} hat keinen Harness-Bestandteil",
        "harn.run.no_component_named": "Bundle {bundle} hat keinen Harness-Bestandteil {component}",
        "harn.run.no_component_next":
            "Baue ein Bundle mit dem Baustein harness-agent, dessen Variable harness die ID des Harness hat.",
        "harn.run.not_ready": "die Root-Bereitschaft des Boards ist nicht eingerichtet",
        "harn.run.not_ready_next": (
            "Richte zuerst die Root-Bereitschaft des Boards für Bundle {bundle} ein (der Schritt „Root "
            "vorbereiten“), dann wende die Root-Aktionen des Bundles an, die den Harness ablegen."),
        "harn.run.silent": "llmcf-install hat nicht geantwortet (exit {status})",
        "harn.run.disk_next": (
            "Schaffe Platz auf diesem Computer und lies den Bericht dann noch einmal: Was angekommen ist, bleibt, "
            "und der Rest wird von dort weitergelesen."),
        "harn.run.head": "Harness {harness} ({mode}), Lauf {run} von Bundle {bundle}, Bestandteil {component}: "
                         "{status}",
        "harn.run.head_code": "{head}, Exit-Code {code}",
        "harn.run.is_starting": "startet",
        "harn.run.is_running": "läuft",
        "harn.run.is_ended": "beendet",
        "harn.run.dropped_records": (
            "die Verbindung zum Board brach ab, während die Aufzeichnungen kamen; es geht dort weiter, wo sie "
            "angekommen sind ({tries}/{most})"),
        "harn.run.dropped": (
            "die Verbindung zum Board brach ab; neuer Anschluss ab Byte {offset} ({tries}/{most}), der Installer "
            "läuft dort weiter"),
        "harn.miss.sudo": "das Board hat kein sudo",
        "harn.miss.signers": "das Board hat keinen root-eigenen Signierschlüssel des Frameworks",
        "harn.miss.helper": "llmcf-install liegt nicht an seinem root-eigenen Ort {helper}",
        "harn.miss.helper-update":
            "llmcf-install unter {helper} ist nicht das dieses Bundles (es wird mit demselben Ja erneuert)",
        "harn.miss.dropin":
            "keine sudo-Regel lässt das Konto auf dem Board llmcf-install ohne Passwort ausführen ({rule})",
        "harn.miss.dropin-update": (
            "die sudo-Regel {rule} ist eine ältere ohne die Aktionen für Harness, Uhr oder Pakete (sie wird mit "
            "demselben Ja ersetzt)"),
        "harn.signers_how": (
            "kopple das Board mit seinem Passwort neu (ein Scan des Boards mit seinem Passwort, im CLI oder in der "
            "GUI) und nimm die root-eigene Schlüsselzeile; das legt den Signierschlüssel des Frameworks in "
            "root-eigene Dateien"),
        "harn.why.via": "kein Weg zu root",
        "harn.why.bundle": "keine Bundle-ID",
        "harn.why.account": "das Konto auf dem Board ist root oder sein Name ist kein einfacher Kontoname",
        "harn.why.home": "das Home des Kontos auf dem Board ist kein einfacher Pfad",
        "harn.why.no-sudo": "das Board hat kein sudo, und das Root-Passwort über su wurde nicht gewählt",
        "harn.why.no-su": "das Board hat weder sudo noch su",
        "harn.why.su-refused": "su hat das Root-Passwort nicht angenommen (nichts wurde geändert)",
        "harn.why.no-manager": (
            "das Board hat keine Paketverwaltung, die das Framework kennt (apt, dnf, zypper, pacman, apk), um sudo "
            "zu installieren"),
        "harn.why.no-package-db":
            "pacman hat noch keine Paketdatenbank: Aktualisiere zuerst das System des Boards (sudo pacman -Syu)",
        "harn.why.lists": "die Paketverwaltung konnte ihre Paketlisten nicht lesen",
        "harn.why.install": "die Paketverwaltung konnte sudo nicht installieren (ihre Ausgabe bleibt auf dem Board)",
        "harn.why.no-signer": "das Board hat keinen root-eigenen Signierschlüssel des Frameworks: {how}",
        "harn.why.needs-password": "sudo fragt auf diesem Board nach einem Passwort",
        "harn.why.sudo-refused": "sudo hat das Passwort nicht angenommen (mehr wurde nicht geändert)",
        "harn.why.no-bundle": "das llmcf-install des Bundles ist noch nicht auf dem Board (deploye zuerst das Bundle)",
        "harn.why.tmp": "das Board konnte keinen privaten Ordner anlegen",
        "harn.why.not-signed":
            "das llmcf-install des Bundles auf dem Board ist nicht mit dem Signierschlüssel des Frameworks signiert",
        "harn.why.helper-sha":
            "das llmcf-install des Bundles auf dem Board ist nicht das, das dieses Framework gebaut hat",
        "harn.why.helper-changed":
            "llmcf-install hat sich geändert, während es abgelegt wurde; es wurde wieder entfernt",
        "harn.why.sudo": "sudo hat einen Schritt abgelehnt (mehr wurde nicht geändert)",
        "harn.why.no-visudo": "das Board hat kein visudo, um die sudo-Regel zu prüfen",
        "harn.why.sudoers": "visudo hat die sudo-Regel nicht angenommen; sie wurde nicht abgelegt",
        "harn.why.dropin": (
            "die sudo-Regel liegt an ihrem Ort, aber sudo liest sie nicht (die sudoers-Datei des Boards hat kein "
            "includedir für /etc/sudoers.d)"),
        "harn.why.enterprise-su":
            "der Enterprise-Modus erreicht root nur über das sudo des Kontos auf dem Board, nie über su",
        "harn.why.unknown": "das Board gab keine Antwort, die das Framework kennt",
        "harn.enterprise_sudo": (
            "der Enterprise-Modus braucht OpenSSH mit sudo auf dem Board (die root-eigene Schlüsselzeile); das Board "
            "hat kein sudo"),
        "harn.plan.there": (
            "Die Root-Bereitschaft des Boards ist da: sudo, der root-eigene Signierschlüssel, llmcf-install unter "
            "{helper} und seine sudo-Regel {rule}."),
        "harn.plan.there_window": (
            "Die Root-Bereitschaft des Boards ist da: sudo, der root-eigene Signierschlüssel, llmcf-install unter "
            "{helper} und das Root-Fenster für llmcfs eigenes Konto."),
        "harn.plan.sudo": (
            "sudo mit der Paketverwaltung des Boards installieren, einmal als root über su (das Root-Passwort gibst "
            "du ein, es geht nur über stdin): {commands}."),
        "harn.plan.signers": (
            "Das Board hat keinen root-eigenen Signierschlüssel des Frameworks, gegen den llmcf-install das Bundle "
            "prüft. Diese Einrichtung schreibt ihn nie: {how}; dann deploye noch einmal."),
        "harn.plan.helper_put": (
            "{program} dieses Bundles unter {helper} ablegen, root-eigen (0755): aus dem Bundle auf dem Board "
            "kopiert, nachdem seine Signatur gegen den root-eigenen Signierschlüssel und sein sha256 gegen das von "
            "diesem Framework gebaute geprüft sind, und am Ort noch einmal geprüft."),
        "harn.plan.helper_replace": (
            "{program} unter {helper} durch das dieses Bundles ersetzen, root-eigen (0755): aus dem Bundle auf dem "
            "Board kopiert, nachdem seine Signatur gegen den root-eigenen Signierschlüssel und sein sha256 gegen das "
            "von diesem Framework gebaute geprüft sind, und am Ort noch einmal geprüft."),
        "harn.plan.rule_write": (
            "Die sudo-Regel {rule} schreiben (root-eigen, 0440, vor dem Ablegen mit visudo -cf geprüft): Das Konto "
            "auf dem Board darf nur {helper} mit seinen Aktionen (plan, apply, status, rollback, uninstall, "
            "plan-uninstall und beim Harness-Lauf start, read, answer, stop und records) ohne Passwort ausführen; "
            "sonst nichts."),
        "harn.plan.rule_replace": (
            "Die ältere sudo-Regel {rule} ersetzen (root-eigen, 0440, vor dem Ablegen mit visudo -cf geprüft): Das "
            "Konto auf dem Board darf nur {helper} mit seinen Aktionen (plan, apply, status, rollback, uninstall, "
            "plan-uninstall und beim Harness-Lauf start, read, answer, stop und records) ohne Passwort ausführen; "
            "sonst nichts."),
        "harn.plan.root_nopass": "root wird einmal über das sudo des Kontos auf dem Board erreicht, ohne Passwort.",
        "harn.plan.root_window": (
            "root wird einmal über das sudo des Kontos auf dem Board erreicht, in einem Root-Fenster, das das "
            "Framework mit dem Passwort dieses Kontos aus deinem Tresor öffnet und am Ende schließt."),
        "harn.plan.root_password": (
            "root wird einmal über das sudo des Kontos auf dem Board erreicht, mit deinem Passwort, das du einmal "
            "eingibst und das nur über stdin geht (nie gespeichert)."),
        "harn.plan.after_window": (
            "Danach führen die Root-Aktionen llmcf-install nur von diesem root-eigenen Ort aus (in einem "
            "Root-Fenster nach deinem Ja), nie aus den eigenen Ordnern des Kontos."),
        "harn.plan.after_rule": (
            "Danach führen die Root-Aktionen llmcf-install nur von diesem root-eigenen Ort aus (sudo -n über die "
            "Regel), nie aus den eigenen Ordnern des Kontos."),
        "harn.done.set_up": "Die Root-Bereitschaft des Boards ist eingerichtet ({done}).",
        "harn.done.nothing": "Die Root-Bereitschaft des Boards ist eingerichtet (nichts fehlte).",
        "harn.done.failed": "Die Root-Bereitschaft des Boards ließ sich nicht einrichten: {why}.",
        "harn.done.stopped":
            "Die Root-Bereitschaft des Boards ließ sich nicht einrichten: {why}. Vor dem Abbruch erledigt: {done}.",
        "harn.done.sudo": "sudo installiert",
        "harn.done.helper": "llmcf-install unter {helper} abgelegt",
        "harn.done.helper_again": "llmcf-install unter {helper} ersetzt",
        "harn.done.rule": "sudo-Regel {rule} geschrieben",
        "harn.done.rule_again": "ältere sudo-Regel {rule} ersetzt",
        "harn.gone.not": "Die Root-Bereitschaft wurde nicht entfernt: {why}.",
        "harn.gone.done": "Entfernt: {paths}.",
        "harn.gone.nothing": "Es war nichts zu entfernen.",
        "harn.declined": (
            "Nichts wurde eingerichtet. Die Root-Aktionen von Bundle {bundle} können auf Board {board} erst laufen, "
            "wenn seine Root-Bereitschaft da ist: {missing}. Richte sie ein, wenn du noch einmal deployst (sag Ja "
            "auf die Frage dazu), oder für sich mit dem Schritt zur Root-Bereitschaft im CLI oder im Fenster der "
            "Board-Bundles."),
    },
}
