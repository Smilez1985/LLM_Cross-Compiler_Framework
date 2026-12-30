#!/usr/bin/env python3
"""
Texts of the pairing during the hardware probe, both ways (the probe kit's result file and the short code), English
and German: why a pairing was refused (remote/pairing.py PairingRefused.text), what the board said when it did not
pair (BOARD_REASONS), and what the CLI and the GUI tell the person after a pairing or when the probe could not be
stored after it. LocalizationManager merges them (localization.TEXT_MODULES); a key that exists already is refused
there, so these never replace another text.

Every key has the same {placeholders} in both languages (tests/test_pair_integration.py). German terms: "koppeln"
(pair), "Kopplung" (pairing), "Host-Key", "Einmal-Zahl" (nonce). This module imports nothing from the framework.
"""

TEXTS = {
    "en": {
        # PairingRefused, by its kind
        "pairing.refused.channel": "Only you can pair a board, in the CLI or the GUI; an AI cannot.",
        "pairing.refused.invalid": "The pairing in this result cannot be used: it is damaged or incomplete. The "
                                   "hardware data is kept.",
        "pairing.refused.skipped": "The board did not pair: {why}.",
        "pairing.refused.failed": "The board did not pair: {why}.",
        "pairing.refused.unknown": "Pairing refused: this result does not belong to an open pairing of this "
                                   "framework (made for another framework, or the offer was withdrawn). The hardware "
                                   "data is kept.",
        "pairing.refused.expired": "Pairing refused: the pairing offer has expired (a probe kit is valid for 24 "
                                   "hours); make a new probe kit. The hardware data is kept.",
        "pairing.refused.used": "Pairing refused: this pairing was already completed once; a probe kit pairs one "
                                "board once. The hardware data is kept.",
        "pairing.refused.audit": "The pairing could not be written to the audit log; nothing was paired.",
        "pairing.refused.no-key": "The framework has no public key or no signing key to offer the board; nothing "
                                  "was made.",
        # what the board said when it did not pair (PAIR_REASON)
        "pairing.board.not-root": "the probe did not run with sudo, so pairing was skipped (the hardware data is "
                                  "complete)",
        "pairing.board.no-kit": "the probe found no pairing files next to it",
        "pairing.board.opted-out": "pairing was switched off for this probe",
        "pairing.board.windows": "pairing of a Windows board is not there yet (the hardware data is complete)",
        "pairing.board.account": "the probe could not tell which board account to pair (run it with sudo or doas "
                                 "from that account)",
        "pairing.board.no-host-keys": "the board has no SSH host key the probe could read",
        "pairing.board.not-heard": "the framework did not confirm the pairing before the connection ended; pair the "
                                   "board again",
        "pairing.board.interrupted": "the hardware probe on the board ended before the root step did; run it and "
                                     "pair again",
        "pairing.board.timeout": "the board's root step did not end in time; run the hardware probe and pair again",
        "pairing.board.not-written": "the board could not write the framework's pairing content to its temporary "
                                     "folder",
        # the words of the root step itself (remote/pairing.py ROOT_STEP_REASONS)
        "pairing.board.no-signer": "the framework sent no signing key the board could install",
        "pairing.board.no-sshd": "the board's SSH server is not OpenSSH, which a root-owned key line needs",
        "pairing.board.no-verifier": "the board can check the framework's signature neither with ssh-keygen (OpenSSH "
                                     "8.1 or later) nor with openssl (1.1.1 or later); install one of them there",
        "pairing.board.old-ssh": "the board's ssh-keygen cannot check the framework's signature (OpenSSH 8.1 or later "
                                 "needed), and openssl could not check it either",
        "pairing.board.reload": "the board's SSH server could not be reloaded; its earlier configuration was put back",
        "pairing.board.sh": "the board's shell could not run the root step",
        "pairing.board.sshd-config": "the board's SSH server did not accept its configuration with the framework's "
                                     "part; nothing was changed",
        "pairing.board.sshd-match": "the board's SSH configuration already names another key file for this account; "
                                    "nothing was changed",
        "pairing.board.sudo": "the root step could not write the framework's files on the board as root",
        "pairing.board.tmp": "the board cannot make a private temporary folder",
        "pairing.board.other": "the board's pairing step answered '{word}'; nothing of the framework's key was "
                               "changed there",
        # after a pairing
        "pairing.import.already": "Already paired: this board's host key was pinned by this pairing before (device "
                                  "{device_id}); the hardware data was imported again.",
        "pairing.import.store_failed": "The board IS paired (device {device_id}, its host key is pinned), but its "
                                       "hardware data could not be stored ({reason}). Import the same result file "
                                       "again: only the hardware data is imported then.",
        "pairing.code.done": "Paired with {board}: the board proved {count} SSH host key(s) with the code (device "
                             "{device_id}); no host-key question follows. The board's probe installs the "
                             "framework's key and signer files now; its console says when it is done.",
        "pairing.code.address": "Reach the board at {address}.",
        # the framework's own account on the board (runtime/device/own_pairing.py)
        "pairing.own.title": "An account of its own for the framework?",
        "pairing.own.ask": "Shall the framework get its own account {account} on this board?\n\n"
                           "Yes: it signs in there with its key as {account} and no longer as {user}. The account gets "
                           "a random password, which you see once and the vault keeps. With it the framework opens "
                           "root "
                           "on the board for its own work and closes it again at the end. Your account, its password "
                           "and the root password stay as they are.\n\n"
                           "No: the framework goes on signing in as {user}. Choose this if you want to deploy packages "
                           "with Docker images: {account} may not use Docker.",
        "pairing.own.again": "The framework already signs in to this board as its own account {account}.\n\n"
                             "Set that account up again? It gets a new password, and llmcf's programs on the board are "
                             "renewed. You need this when the sign-in or the password no longer works, or when the "
                             "framework says that something on the board is too old.",
        "pairing.own.dropbear": "This board's SSH server is Dropbear. It cannot refuse a password for a single "
                                "account, "
                                "so there the new password also signs in over SSH. Its length is the protection.",
        "pairing.own.replace": "{account} on this board already carries the key of another framework. Replace it? That "
                               "framework then no longer reaches the board.",
        "pairing.own.board_password": "Password of your account {user} on the board. It is used once to make the "
                                      "account and never stored.",
        "pairing.own.no_password": "No password was given, so the account was not made. The framework signs in as "
                                   "{user}.",
        "pairing.own.password": "The password of {account} on this board. The vault keeps it; the framework never "
                                "shows "
                                "it to an AI. Write it down if you want to have it yourself.",
        "pairing.own.password_label": "Password:",
        "pairing.own.copy": "Copy",
        "pairing.own.memory_only": "Your vault keeps secrets only until the framework ends. Write the password down "
                                   "now, "
                                   "or pair the board again next time.",
        "pairing.own.done": "The framework signs in to this board as {account} from now on. Its key is no longer in "
                            "the "
                            "account {user}.",
        "pairing.own.left": "The framework's earlier key in the account {user} could not be removed: {reason}.",
        "pairing.own.failed": "The account {account} was not made: {reason}. The framework signs in as {user}.",
    },
    "de": {
        # das eigene Konto des Frameworks auf dem Board (runtime/device/own_pairing.py)
        "pairing.own.title": "Ein eigenes Konto für das Framework?",
        "pairing.own.ask": "Soll das Framework auf diesem Board ein eigenes Konto {account} bekommen?\n\n"
                           "Ja: Es meldet sich dort mit seinem Schlüssel als {account} an und nicht mehr als {user}. "
                           "Das Konto bekommt ein zufälliges Passwort, das du einmal siehst und das der Tresor "
                           "aufbewahrt. Damit öffnet das Framework für seine eigene Arbeit Root auf dem Board und "
                           "schließt es am Ende wieder. Dein Konto, sein Passwort und das Root-Passwort bleiben, wie "
                           "sie sind.\n\n"
                           "Nein: Das Framework meldet sich weiter als {user} an. Nimm das, wenn du Pakete mit "
                           "Docker-Images aufspielen willst: {account} darf Docker nicht benutzen.",
        "pairing.own.again": "Das Framework meldet sich auf diesem Board schon mit seinem eigenen Konto {account} an."
                             "\n\nDieses Konto neu einrichten? Es bekommt ein neues Passwort, und llmcfs Programme auf "
                             "dem Board werden erneuert. Das brauchst du, wenn die Anmeldung oder das Passwort nicht "
                             "mehr funktioniert oder wenn das Framework sagt, dass auf dem Board etwas zu alt ist.",
        "pairing.own.dropbear": "Der SSH-Server dieses Boards ist Dropbear. Er kann ein Passwort nicht für ein "
                                "einzelnes "
                                "Konto ablehnen, deshalb kann man sich dort mit dem neuen Passwort auch über SSH "
                                "anmelden. Der Schutz ist seine Länge.",
        "pairing.own.replace": "{account} trägt auf diesem Board schon den Schlüssel eines anderen Frameworks. "
                               "Ersetzen? "
                               "Jenes Framework erreicht das Board dann nicht mehr.",
        "pairing.own.board_password": "Passwort deines Kontos {user} auf dem Board. Es wird einmal benutzt, um das "
                                      "Konto "
                                      "anzulegen, und nie gespeichert.",
        "pairing.own.no_password": "Du hast kein Passwort eingegeben, deshalb wurde das Konto nicht angelegt. Das "
                                   "Framework meldet sich als {user} an.",
        "pairing.own.password": "Das Passwort von {account} auf diesem Board. Der Tresor bewahrt es auf; das Framework "
                                "zeigt es nie einer KI. Schreib es dir auf, wenn du es selbst haben willst.",
        "pairing.own.password_label": "Passwort:",
        "pairing.own.copy": "Kopieren",
        "pairing.own.memory_only": "Dein Tresor behält Geheimnisse nur, bis das Framework endet. Schreib das Passwort "
                                   "jetzt auf, oder kopple das Board beim nächsten Mal neu.",
        "pairing.own.done": "Das Framework meldet sich auf diesem Board ab jetzt als {account} an. Sein Schlüssel "
                            "liegt "
                            "nicht mehr im Konto {user}.",
        "pairing.own.left": "Der frühere Schlüssel des Frameworks im Konto {user} ließ sich nicht entfernen: {reason}.",
        "pairing.own.failed": "Das Konto {account} wurde nicht angelegt: {reason}. Das Framework meldet sich als "
                              "{user} "
                              "an.",
        "pairing.refused.channel": "Nur du kannst ein Board koppeln, im CLI oder in der GUI; eine KI kann es nicht.",
        "pairing.refused.invalid": "Die Kopplung in diesem Ergebnis ist nicht verwendbar: Sie ist beschädigt oder "
                                   "unvollständig. Die Hardware-Daten bleiben erhalten.",
        "pairing.refused.skipped": "Das Board wurde nicht gekoppelt: {why}.",
        "pairing.refused.failed": "Das Board wurde nicht gekoppelt: {why}.",
        "pairing.refused.unknown": "Kopplung abgelehnt: Dieses Ergebnis gehört zu keiner offenen Kopplung dieses "
                                   "Frameworks (für ein anderes Framework gemacht, oder das Angebot wurde "
                                   "zurückgezogen). Die Hardware-Daten bleiben erhalten.",
        "pairing.refused.expired": "Kopplung abgelehnt: Das Kopplungsangebot ist abgelaufen (ein Probe-Kit gilt 24 "
                                   "Stunden); erstelle ein neues Probe-Kit. Die Hardware-Daten bleiben erhalten.",
        "pairing.refused.used": "Kopplung abgelehnt: Diese Kopplung wurde schon einmal abgeschlossen; ein Probe-Kit "
                                "koppelt ein Board einmal. Die Hardware-Daten bleiben erhalten.",
        "pairing.refused.audit": "Die Kopplung konnte nicht ins Audit-Log geschrieben werden; nichts wurde "
                                 "gekoppelt.",
        "pairing.refused.no-key": "Das Framework hat keinen öffentlichen Schlüssel oder keinen Signierschlüssel, den "
                                  "es dem Board anbieten kann; nichts wurde erstellt.",
        "pairing.board.not-root": "Die Probe lief nicht mit sudo, also wurde die Kopplung übersprungen (die "
                                  "Hardware-Daten sind vollständig)",
        "pairing.board.no-kit": "Die Probe fand keine Kopplungsdateien neben sich",
        "pairing.board.opted-out": "Die Kopplung war für diese Probe abgeschaltet",
        "pairing.board.windows": "Ein Windows-Board zu koppeln gibt es noch nicht (die Hardware-Daten sind "
                                 "vollständig)",
        "pairing.board.account": "Die Probe konnte nicht erkennen, welches Board-Konto gekoppelt werden soll "
                                 "(starte sie mit sudo oder doas aus diesem Konto)",
        "pairing.board.no-host-keys": "Das Board hat keinen SSH-Host-Key, den die Probe lesen konnte",
        "pairing.board.not-heard": "Das Framework hat die Kopplung nicht bestätigt, bevor die Verbindung endete; "
                                   "kopple das Board neu",
        "pairing.board.interrupted": "Die Hardware-Probe auf dem Board endete vor dem Root-Schritt; starte sie und "
                                     "kopple neu",
        "pairing.board.timeout": "Der Root-Schritt des Boards wurde nicht rechtzeitig fertig; starte die "
                                 "Hardware-Probe und kopple neu",
        "pairing.board.not-written": "Das Board konnte den Kopplungsinhalt des Frameworks nicht in seinen temporären "
                                     "Ordner schreiben",
        "pairing.board.no-signer": "Das Framework hat keinen Signierschlüssel geschickt, den das Board installieren "
                                   "konnte",
        "pairing.board.no-sshd": "Der SSH-Server des Boards ist nicht OpenSSH, das eine Schlüsselzeile in "
                                 "root-Besitz braucht",
        "pairing.board.no-verifier": "Das Board kann die Signatur des Frameworks weder mit ssh-keygen (OpenSSH ab "
                                     "8.1) noch mit openssl (ab 1.1.1) prüfen; installiere dort eines davon",
        "pairing.board.old-ssh": "ssh-keygen auf dem Board kann die Signatur des Frameworks nicht prüfen (OpenSSH ab "
                                 "8.1 nötig), und openssl konnte es auch nicht",
        "pairing.board.reload": "Der SSH-Server des Boards ließ sich nicht neu laden; seine frühere Konfiguration "
                                "wurde wiederhergestellt",
        "pairing.board.sh": "Die Shell des Boards konnte den Root-Schritt nicht ausführen",
        "pairing.board.sshd-config": "Der SSH-Server des Boards hat seine Konfiguration mit dem Teil des Frameworks "
                                     "nicht angenommen; nichts wurde geändert",
        "pairing.board.sshd-match": "Die SSH-Konfiguration des Boards nennt für dieses Konto schon eine andere "
                                    "Schlüsseldatei; nichts wurde geändert",
        "pairing.board.sudo": "Der Root-Schritt konnte die Dateien des Frameworks auf dem Board nicht als root "
                              "schreiben",
        "pairing.board.tmp": "Das Board kann keinen privaten temporären Ordner anlegen",
        "pairing.board.other": "Der Kopplungsschritt des Boards antwortete '{word}'; am Schlüssel des Frameworks "
                               "wurde dort nichts geändert",
        "pairing.import.already": "Schon gekoppelt: Der Host-Key dieses Boards wurde durch diese Kopplung schon "
                                  "gepinnt (Gerät {device_id}); die Hardware-Daten wurden erneut importiert.",
        "pairing.import.store_failed": "Das Board IST gekoppelt (Gerät {device_id}, sein Host-Key ist gepinnt), aber "
                                       "seine Hardware-Daten konnten nicht gespeichert werden ({reason}). Importiere "
                                       "dieselbe Ergebnisdatei noch einmal: Dann werden nur die Hardware-Daten "
                                       "importiert.",
        "pairing.code.done": "Mit {board} gekoppelt: Das Board hat {count} SSH-Host-Key(s) mit dem Code bewiesen "
                             "(Gerät {device_id}); es folgt keine Host-Key-Frage. Die Probe des Boards legt jetzt "
                             "den Schlüssel und die Signer-Dateien des Frameworks ab; ihre Konsole sagt, wenn sie "
                             "fertig ist.",
        "pairing.code.address": "Das Board ist unter {address} erreichbar.",
    },
}
