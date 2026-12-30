#!/usr/bin/env python3
"""
The files a person brings or shares: vendor files with their licences (Core/vendor_files.py), model archives
(Core/model_archive.py) and the folders an AI may use (tools/local_files.py).
"""

TEXTS = {
    "en": {
        "vendor.facts.dest": "In the build image at {path}",
        "vendor.facts.board": "Only for the board (you install it there).",
        "vendor.none": "none",
        "vendor.facts.direct": "The vendor's file: {url}",
        "vendor.facts.page": "The vendor's download page: {url}",
        "vendor.person.accept": (
            "Only the person accepts a vendor's licence, in the GUI or at a terminal; an AI never accepts a licence "
            "or fetches a file that may not be passed on."),
        "vendor.person.give": (
            "Only the person gives a vendor file, in the GUI or at a terminal; an AI never accepts a licence or "
            "fetches a file that may not be passed on."),
        "vendor.person.download": (
            "Only the person lets the framework download a vendor file, in the GUI or at a terminal; an AI never "
            "accepts a licence or fetches a file that may not be passed on."),
        "vendor.for.image": "build image",
        "vendor.for.board": "board",
        "vendor.unknown": "{target} names no vendor file {name} (it names: {names}).",
        "vendor.facts.file": "Vendor file {name} of target {target} (format {format})",
        "vendor.facts.for": "For: {purpose}",
        "vendor.facts.licence": "Licence: {url}",
        "vendor.facts.sha256": "Published sha256: {sha256}",
        "vendor.facts.no_sha256": "The vendor publishes no sha256: you confirm the file's own after downloading it.",
        "vendor.facts.stays": (
            "The framework never passes this file on: it stays in your own vendor store, never in a module, pack, "
            "package, preload or bundle."),
        "vendor.licence.unread": "The licence text of {name} could not be read from {url}: {why}",
        "vendor.licence.unread.next":
            "Read it on the vendor's page; without the text shown here nothing can be accepted.",
        "vendor.licence.none": (
            "The licence text of {name} is not in the target folder and was not read from {url}; without the text "
            "there is nothing to accept."),
        "vendor.licence.none.next": "Connect to the network (or switch offline mode off) and fetch it again.",
        "vendor.declined": "The licence of {name} was not accepted; nothing was fetched.",
        "vendor.not_accepted":
            "The licence of {name} is not accepted yet; its text is shown first and your own yes accepts it.",
        "vendor.wrong_sha256": (
            "{name}: its sha256 is {sha256}, not the {wanted} the target names; the file was not kept. Download it "
            "again from the vendor's page."),
        "vendor.wrong_size": "{name}: it has {size} bytes, not the {wanted} the target names; the file was not kept.",
        "vendor.unconfirmed": (
            "{name}: the vendor publishes no sha256, and you did not confirm the file's own ({sha256}); the file was "
            "not kept."),
        "vendor.kept": "{name} is in your vendor store (sha256 {sha256}).",
        "vendor.no_file": "{name} is not a file.",
        "vendor.by_hand": "{name} is behind the vendor's page ({url}): download it there yourself and give the file.",
        "vendor.changed": "{name} in your vendor store no longer matches its sha256; give the file again.",
        "vendor.missing": (
            "The build image of {target} needs vendor files that are not in your vendor store yet: {names}. They may "
            "not be passed on, so you fetch them yourself under their licence; nothing was built."),
        "vendor.missing.next": "Fetch each of them under its licence (the next steps say where).",
        "modarch.layout.missing": "{name}: missing",
        "modarch.layout": "The archive does not match its manifest:",
        "modarch.layout.line": "{text}\n- {problem}",
        "modarch.item.what": (
            "the files of {repo} at commit {commit} taken in from a model archive {day}; a build of this commit no "
            "longer finds them"),
        "modarch.stopped": "Stopped; nothing was written or taken in.",
        "modarch.no_id": "'{repo}' is not a Hugging Face model id (owner/name).",
        "modarch.no_commit": "The commit of {repo} could not be found out on Hugging Face; nothing was written.",
        "modarch.not_convertible":
            "{repo} at commit {commit} has no config.json and weights a conversion could use; nothing was written.",
        "modarch.no_size": "Hugging Face lists no size for a file of {repo}; nothing was written.",
        "modarch.ask_licence":
            "The licence of {repo} must be shown to the person and confirmed before the archive is written.",
        "modarch.exists": "{path} exists already; choose another file name.",
        "modarch.no_folder": "The folder {path} does not exist.",
        "modarch.no_plain": "{name} is not a plain file in the Builder's copy; nothing was written.",
        "modarch.changed": "{name} changed while the archive was written; nothing was written.",
        "modarch.member.large": "{name} is too large.",
        "modarch.member.unread": "{name} cannot be read: {why}",
        "modarch.no_manifest": "Not a model archive: it has no {name}.",
        "modarch.bad_manifest": "The archive's manifest is not valid: {why}",
        "modarch.layout.twice": "a member is listed twice",
        "modarch.layout.folder": "{name}: a folder member",
        "modarch.layout.link": "{name}: symbolic link",
        "modarch.layout.special": "{name}: special file",
        "modarch.layout.encrypted": "{name}: encrypted",
        "modarch.layout.method": "{name}: compressed with a method that is not read here",
        "modarch.layout.unlisted": "{name}: not in the manifest",
        "modarch.layout.size": "{name}: size differs from the manifest",
        "modarch.unread": "{path} cannot be read.",
        "modarch.no_file": "{path} is not a file.",
        "modarch.too_large": "{name} is larger than a model archive may be.",
        "modarch.wrong_sha256": "{name} has sha256 {sha256}, not the {wanted} you gave; it is not taken in.",
        "modarch.no_zip": "Not a model archive (zip file): {why}",
        "modarch.unsigned": "The archive is not signed; an unsigned model archive is not taken in.",
        "modarch.signature.unread": "The archive's signature cannot be read: {why}",
        "modarch.signature.no_key": "The archive's signature carries no public key, so it cannot be checked.",
        "modarch.signature.other": "The archive is signed with key {signer}, which is not one of the keys you gave.",
        "modarch.taken": "The archive of {repo} at commit {commit} is taken in already.",
        "modarch.unpack": "{name} cannot be extracted: {why}",
        "modarch.content": "{name}: content differs from the manifest; nothing was taken in.",
        "modarch.person.take":
            "Only the person takes a model archive in and accepts its licence, in the GUI or at a terminal.",
        "modarch.declined": "The licence was not accepted; the archive was not taken in.",
        "modarch.item": "Model archive of {repo} at {commit}",
        "modarch.person.delete": "Only the person deletes model archives, in the GUI or at a terminal.",
        "modarch.list": "the list of model archives",
        "modarch.no_trash": "The trash is not available; nothing was deleted.",
        "modarch.no_audit": "The audit log is not available, so nothing was deleted.",
        "modarch.audit_failed": "The audit log cannot record the deletion; nothing was deleted.",
        "folders.why.state": "it is the framework's own folder (permissions, audit log, credentials)",
        "folders.why.trash": "it is the framework's trash (only you restore or empty it)",
        "folders.why.ssh": "it holds SSH keys",
        "folders.why.gpg": "it holds GPG keys",
        "folders.why.config": "it holds application settings and credentials",
        "folders.why.keyring": "it holds the keyring",
        "folders.why.passwords": "it holds passwords",
        "folders.why.registry": "it holds registry credentials",
        "folders.why.cloud": "it holds cloud credentials",
        "folders.why.cluster": "it holds cluster credentials",
        "folders.why.keychain": "it holds the keychain",
        "folders.why.browser": "it holds a browser profile",
        "folders.why.cookies": "it holds cookies",
        "folders.why.ai_sign_in": "it holds an AI client's sign-in",
        "folders.why.ai_settings": "it holds an AI client's settings",
        "folders.why.hf_home": "that folder holds your Hugging Face token",
        "folders.why.hf_token": "it is your Hugging Face token",
        "folders.why.hf_tokens": "it holds your Hugging Face tokens",
        "folders.why.system": "it is a system folder",
        "folders.why.computer_keys": "it holds the computer's keys",
        "folders.why.windows": "it holds Windows credentials",
        "folders.why.admin_home": "it is the administrator's home folder",
        "folders.why.windows_keys": "it holds Windows credential keys",
        "folders.unsafe.root": "The root folder cannot be shared with AI clients.",
        "folders.unsafe.home": "Your home folder itself cannot be shared with AI clients; add a subfolder.",
        "folders.unsafe.state": "This folder contains the framework's own per-user folder; add a subfolder.",
        "folders.next": "{text} Next: {next}",
        "folders.setting.root": (
            "the folder of the setting {setting} is the root folder and cannot be shared with AI clients; the user "
            "sets it to a subfolder"),
        "folders.now.root": "the folder is the root folder and cannot be shared with AI clients any more",
        "folders.setting.home": (
            "the folder of the setting {setting} is the home folder and cannot be shared with AI clients; the user "
            "sets it to a subfolder"),
        "folders.now.home": "the folder is the home folder and cannot be shared with AI clients any more",
        "folders.setting.state": (
            "the folder of the setting {setting} contains the framework's own per-user folder and cannot be shared "
            "with AI clients; the user sets it to a subfolder"),
        "folders.now.state":
            "the folder contains the framework's own per-user folder and cannot be shared with AI clients any more",
        "folders.problem.changed": (
            "it changed since it was added (it now leads to another folder); the user confirms it again with "
            "'{command}'"),
        "folders.list_broken": "{path} cannot be used ({why}); no added folder is available.",
        "folders.no_folder": "{path} does not exist.",
        "folders.not_folder": "{path} is not a folder.",
        "folders.denied": "{path} cannot be shared: {why}.",
        "folders.contains": "{path} contains a folder that is never shared ({inner}: {why}).",
        "folders.bad_label": (
            "'{label}' is not a valid label (lowercase letters, digits, '-' and '_', starting with a letter, at most "
            "32 characters)."),
        "folders.builtin_label": "'{label}' is the built-in label of the {label} folder setting.",
        "folders.bad_kind": "Kind must be one of {kinds}.",
        "folders.moved":
            "{path} changed while you were asked (it now leads to {real}); nothing was added. Run the command again.",
        "folders.no_audit": "the audit log is not available",
        "folders.unavailable": "Local files are not available here (no per-user folder).",
        "folders.fixed": "Folders cannot be added or removed here (no per-user folder).",
        "folders.problem.not_yet": "the folder does not exist yet",
        "folders.problem.gone": "it does not exist any more",
    },
    "de": {
        "vendor.facts.dest": "Im Build-Image unter {path}",
        "vendor.facts.board": "Nur für das Board (dort installierst du sie).",
        "vendor.none": "keine",
        "vendor.facts.direct": "Die Datei des Herstellers: {url}",
        "vendor.facts.page": "Die Download-Seite des Herstellers: {url}",
        "vendor.person.accept": (
            "Nur die Person nimmt die Lizenz eines Herstellers an, im Fenster oder auf der Kommandozeile; eine KI "
            "nimmt nie eine Lizenz an und holt nie eine Datei, die nicht weitergegeben werden darf."),
        "vendor.person.give": (
            "Nur die Person gibt eine Hersteller-Datei an, im Fenster oder auf der Kommandozeile; eine KI nimmt nie "
            "eine Lizenz an und holt nie eine Datei, die nicht weitergegeben werden darf."),
        "vendor.person.download": (
            "Nur die Person lässt das Framework eine Hersteller-Datei herunterladen, im Fenster oder auf der "
            "Kommandozeile; eine KI nimmt nie eine Lizenz an und holt nie eine Datei, die nicht weitergegeben werden "
            "darf."),
        "vendor.for.image": "Build-Image",
        "vendor.for.board": "Board",
        "vendor.unknown": "{target} nennt keine Hersteller-Datei {name} (genannt sind: {names}).",
        "vendor.facts.file": "Hersteller-Datei {name} des Targets {target} (Format {format})",
        "vendor.facts.for": "Wofür: {purpose}",
        "vendor.facts.licence": "Lizenz: {url}",
        "vendor.facts.sha256": "Veröffentlichter sha256: {sha256}",
        "vendor.facts.no_sha256": (
            "Der Hersteller veröffentlicht keinen sha256: Du bestätigst den der Datei selbst, wenn du sie "
            "heruntergeladen hast."),
        "vendor.facts.stays": (
            "Das Framework gibt diese Datei nie weiter: Sie bleibt in deinem eigenen Hersteller-Speicher, nie in "
            "einem Modul, Pack, Paket, Preload oder Bundle."),
        "vendor.licence.unread": "Der Lizenztext von {name} ließ sich nicht von {url} lesen: {why}",
        "vendor.licence.unread.next":
            "Lies ihn auf der Seite des Herstellers; ohne den hier angezeigten Text lässt sich nichts annehmen.",
        "vendor.licence.none": (
            "Der Lizenztext von {name} liegt nicht im Target-Ordner und wurde nicht von {url} gelesen; ohne den Text "
            "gibt es nichts anzunehmen."),
        "vendor.licence.none.next":
            "Stell die Verbindung zum Netz her (oder schalte den Offline-Modus aus) und hol sie noch einmal.",
        "vendor.declined": "Die Lizenz von {name} wurde nicht angenommen; nichts wurde geholt.",
        "vendor.not_accepted": (
            "Die Lizenz von {name} ist noch nicht angenommen; zuerst wird ihr Text gezeigt, und dein eigenes Ja "
            "nimmt sie an."),
        "vendor.wrong_sha256": (
            "{name}: Der sha256 ist {sha256}, nicht der vom Target genannte {wanted}; die Datei wurde nicht "
            "behalten. Lade sie noch einmal von der Seite des Herstellers herunter."),
        "vendor.wrong_size":
            "{name}: Die Datei hat {size} Bytes, nicht die vom Target genannten {wanted}; sie wurde nicht behalten.",
        "vendor.unconfirmed": (
            "{name}: Der Hersteller veröffentlicht keinen sha256, und du hast den der Datei ({sha256}) nicht "
            "bestätigt; die Datei wurde nicht behalten."),
        "vendor.kept": "{name} liegt in deinem Hersteller-Speicher (sha256 {sha256}).",
        "vendor.no_file": "{name} ist keine Datei.",
        "vendor.by_hand": (
            "{name} liegt hinter der Seite des Herstellers ({url}): Lade die Datei dort selbst herunter und gib sie "
            "an."),
        "vendor.changed":
            "{name} in deinem Hersteller-Speicher passt nicht mehr zu ihrem sha256; gib die Datei noch einmal an.",
        "vendor.missing": (
            "Das Build-Image von {target} braucht Hersteller-Dateien, die noch nicht in deinem Hersteller-Speicher "
            "liegen: {names}. Sie dürfen nicht weitergegeben werden, deshalb holst du sie selbst unter ihrer Lizenz; "
            "nichts wurde gebaut."),
        "vendor.missing.next": "Hol jede davon unter ihrer Lizenz (die nächsten Schritte sagen, wo).",
        "modarch.layout.missing": "{name}: fehlt",
        "modarch.layout": "Das Archiv passt nicht zu seinem Manifest:",
        "modarch.layout.line": "{text}\n- {problem}",
        "modarch.item.what": (
            "die Dateien von {repo} beim Commit {commit}, am {day} aus einem Modell-Archiv übernommen; ein Build "
            "dieses Commits findet sie dann nicht mehr"),
        "modarch.stopped": "Angehalten; nichts wurde geschrieben oder übernommen.",
        "modarch.no_id": "„{repo}“ ist keine Hugging-Face-Modell-ID (Besitzer/Name).",
        "modarch.no_commit":
            "Der Commit von {repo} ließ sich auf Hugging Face nicht herausfinden; nichts wurde geschrieben.",
        "modarch.not_convertible": (
            "{repo} beim Commit {commit} hat keine config.json mit Gewichten, die eine Umwandlung nutzen könnte; "
            "nichts wurde geschrieben."),
        "modarch.no_size": "Hugging Face nennt für eine Datei von {repo} keine Größe; nichts wurde geschrieben.",
        "modarch.ask_licence": (
            "Die Lizenz von {repo} muss der Person gezeigt und von ihr bestätigt werden, bevor das Archiv "
            "geschrieben wird."),
        "modarch.exists": "{path} gibt es schon; wähl einen anderen Dateinamen.",
        "modarch.no_folder": "Den Ordner {path} gibt es nicht.",
        "modarch.no_plain": "{name} ist in der Kopie des Builders keine normale Datei; nichts wurde geschrieben.",
        "modarch.changed": "{name} hat sich geändert, während das Archiv geschrieben wurde; nichts wurde geschrieben.",
        "modarch.member.large": "{name} ist zu groß.",
        "modarch.member.unread": "{name} lässt sich nicht lesen: {why}",
        "modarch.no_manifest": "Kein Modell-Archiv: Es enthält keine {name}.",
        "modarch.bad_manifest": "Das Manifest des Archivs ist nicht gültig: {why}",
        "modarch.layout.twice": "ein Eintrag steht doppelt darin",
        "modarch.layout.folder": "{name}: ein Ordner-Eintrag",
        "modarch.layout.link": "{name}: symbolische Verknüpfung",
        "modarch.layout.special": "{name}: Gerätedatei oder Ähnliches",
        "modarch.layout.encrypted": "{name}: verschlüsselt",
        "modarch.layout.method": "{name}: mit einem Verfahren komprimiert, das hier nicht gelesen wird",
        "modarch.layout.unlisted": "{name}: steht nicht im Manifest",
        "modarch.layout.size": "{name}: Größe weicht vom Manifest ab",
        "modarch.unread": "{path} lässt sich nicht lesen.",
        "modarch.no_file": "{path} ist keine Datei.",
        "modarch.too_large": "{name} ist größer, als ein Modell-Archiv sein darf.",
        "modarch.wrong_sha256": (
            "{name} hat den sha256 {sha256}, nicht den von dir angegebenen {wanted}; das Archiv wird nicht "
            "übernommen."),
        "modarch.no_zip": "Kein Modell-Archiv (Zip-Datei): {why}",
        "modarch.unsigned": "Das Archiv ist nicht signiert; ein unsigniertes Modell-Archiv wird nicht übernommen.",
        "modarch.signature.unread": "Die Signatur des Archivs lässt sich nicht lesen: {why}",
        "modarch.signature.no_key":
            "Die Signatur des Archivs enthält keinen öffentlichen Schlüssel, deshalb lässt sie sich nicht prüfen.",
        "modarch.signature.other":
            "Das Archiv ist mit dem Schlüssel {signer} signiert, der keiner der von dir angegebenen ist.",
        "modarch.taken": "Das Archiv von {repo} beim Commit {commit} ist schon übernommen.",
        "modarch.unpack": "{name} lässt sich nicht entpacken: {why}",
        "modarch.content": "{name}: Der Inhalt weicht vom Manifest ab; nichts wurde übernommen.",
        "modarch.person.take": (
            "Nur die Person übernimmt ein Modell-Archiv und nimmt seine Lizenz an, im Fenster oder auf der "
            "Kommandozeile."),
        "modarch.declined": "Die Lizenz wurde nicht angenommen; das Archiv wurde nicht übernommen.",
        "modarch.item": "Modell-Archiv von {repo} beim Commit {commit}",
        "modarch.person.delete": "Nur die Person löscht Modell-Archive, im Fenster oder auf der Kommandozeile.",
        "modarch.list": "die Liste der Modell-Archive",
        "modarch.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde gelöscht.",
        "modarch.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "modarch.audit_failed": "Das Audit-Log kann die Löschung nicht festhalten; nichts wurde gelöscht.",
        "folders.why.state": "er gehört dem Framework selbst (Berechtigungen, Audit-Log, Zugangsdaten)",
        "folders.why.trash": "er ist der Papierkorb des Frameworks (nur du stellst daraus wieder her oder leerst ihn)",
        "folders.why.ssh": "darin liegen SSH-Schlüssel",
        "folders.why.gpg": "darin liegen GPG-Schlüssel",
        "folders.why.config": "darin liegen Einstellungen und Zugangsdaten von Programmen",
        "folders.why.keyring": "darin liegt der Schlüsselbund",
        "folders.why.passwords": "darin liegen Passwörter",
        "folders.why.registry": "darin liegen Zugangsdaten für Registrys",
        "folders.why.cloud": "darin liegen Cloud-Zugangsdaten",
        "folders.why.cluster": "darin liegen Cluster-Zugangsdaten",
        "folders.why.keychain": "darin liegt der Schlüsselbund",
        "folders.why.browser": "darin liegt ein Browser-Profil",
        "folders.why.cookies": "darin liegen Cookies",
        "folders.why.ai_sign_in": "darin liegt die Anmeldung eines KI-Clients",
        "folders.why.ai_settings": "darin liegen die Einstellungen eines KI-Clients",
        "folders.why.hf_home": "in dem Ordner liegt dein Hugging-Face-Token",
        "folders.why.hf_token": "es ist dein Hugging-Face-Token",
        "folders.why.hf_tokens": "darin liegen deine Hugging-Face-Tokens",
        "folders.why.system": "es ist ein Systemordner",
        "folders.why.computer_keys": "darin liegen die Schlüssel des Computers",
        "folders.why.windows": "darin liegen Windows-Zugangsdaten",
        "folders.why.admin_home": "es ist der Home-Ordner des Administrators",
        "folders.why.windows_keys": "darin liegen die Schlüssel der Windows-Zugangsdaten",
        "folders.unsafe.root": "Der Wurzelordner lässt sich nicht für KI-Clients freigeben.",
        "folders.unsafe.home":
            "Dein Home-Ordner selbst lässt sich nicht für KI-Clients freigeben; füg einen Unterordner hinzu.",
        "folders.unsafe.state":
            "Dieser Ordner enthält den Ordner, den das Framework für dich führt; füg einen Unterordner hinzu.",
        "folders.next": "{text} Weiter: {next}",
        "folders.setting.root": (
            "der Ordner aus der Einstellung {setting} ist der Wurzelordner und lässt sich nicht für KI-Clients "
            "freigeben; stell dort einen Unterordner ein"),
        "folders.now.root": "der Ordner ist der Wurzelordner und lässt sich nicht mehr für KI-Clients freigeben",
        "folders.setting.home": (
            "der Ordner aus der Einstellung {setting} ist der Home-Ordner und lässt sich nicht für KI-Clients "
            "freigeben; stell dort einen Unterordner ein"),
        "folders.now.home": "der Ordner ist der Home-Ordner und lässt sich nicht mehr für KI-Clients freigeben",
        "folders.setting.state": (
            "der Ordner aus der Einstellung {setting} enthält den Ordner, den das Framework für dich führt, und "
            "lässt sich nicht für KI-Clients freigeben; stell dort einen Unterordner ein"),
        "folders.now.state": (
            "der Ordner enthält den Ordner, den das Framework für dich führt, und lässt sich nicht mehr für "
            "KI-Clients freigeben"),
        "folders.problem.changed": (
            "er hat sich geändert, seit er hinzugefügt wurde (er führt jetzt zu einem anderen Ordner); bestätige ihn "
            "noch einmal mit „{command}“"),
        "folders.list_broken": "{path} lässt sich nicht verwenden ({why}); kein hinzugefügter Ordner ist verfügbar.",
        "folders.no_folder": "{path} gibt es nicht.",
        "folders.not_folder": "{path} ist kein Ordner.",
        "folders.denied": "{path} lässt sich nicht freigeben: {why}.",
        "folders.contains": "{path} enthält einen Ordner, der nie freigegeben wird ({inner}: {why}).",
        "folders.bad_label": (
            "„{label}“ ist kein gültiger Name (Kleinbuchstaben, Ziffern, „-“ und „_“, am Anfang ein Buchstabe, "
            "höchstens 32 Zeichen)."),
        "folders.builtin_label": "„{label}“ ist der eingebaute Name des Ordners aus der Einstellung {label}.",
        "folders.bad_kind": "Die Art muss eine von diesen sein: {kinds}.",
        "folders.moved": (
            "{path} hat sich geändert, während du gefragt wurdest (führt jetzt zu {real}); nichts wurde hinzugefügt. "
            "Füg den Ordner noch einmal hinzu."),
        "folders.no_audit": "das Audit-Log ist nicht verfügbar",
        "folders.unavailable": "Lokale Dateien sind hier nicht verfügbar (das Framework hat keinen Ordner für dich).",
        "folders.fixed":
            "Ordner lassen sich hier nicht hinzufügen oder entfernen (das Framework hat keinen Ordner für dich).",
        "folders.problem.not_yet": "den Ordner gibt es noch nicht",
        "folders.problem.gone": "es gibt ihn nicht mehr",
    },
}
