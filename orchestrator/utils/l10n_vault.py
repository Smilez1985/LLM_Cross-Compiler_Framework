#!/usr/bin/env python3
"""
Why the vault with the credentials cannot be opened, written or protected as chosen, in English and German: the
sentences of Core/vault_key.py and Core/secrets_manager.py (utils/said.py: the command line, the log and JSON are
English, a window shows its own language).
"""

TEXTS = {
    "en": {
        "vaulterr.keyring_unavailable": (
            "Your system keyring is locked or not available ({reason}). Choose how to protect your credentials "
            "with the setting secret_storage (config.yml, or LLM_SECRET_STORAGE for one run): {choices}."),
        "vaulterr.choices": (
            "helper: a credential helper command, e.g. secret_helper: \"pass show llmcc/vault-key\"; passphrase: a "
            "passphrase you enter once per start; insecure: a key file next to the vault (NOT encrypted at rest); "
            "ephemeral: memory only, nothing is stored (CI; keys from environment variables)"),
        "vaulterr.probe_timeout": "it did not answer within {seconds} s",
        "vaulterr.probe_forgets": "it does not keep what is stored in it",
        "vaulterr.probe_no_backend": "no keyring backend ({error})",
        "vaulterr.probe_plaintext": "its backend {backend} stores secrets without encryption",
        "vaulterr.key_file": "The key file {path} cannot be read ({error}).",
        "vaulterr.key_damaged": "The vault key kept by the {mode} storage is damaged.",
        "vaulterr.key_not_kept": "The {mode} storage does not keep the vault key.",
        "vaulterr.kdf_invalid": "The key derivation recorded in the vault is invalid ({error}).",
        "vaulterr.kdf_unavailable": (
            "The vault key cannot be derived on this computer: Argon2id is not available or needs {mib} MiB of "
            "memory ({error})."),
        "vaulterr.wrong_passphrase": "The passphrase is wrong; the credential vault was not changed.",
        "vaulterr.helper_mismatch": (
            "The output of the credential helper does not open the credential vault; it was not changed. Check "
            "secret_helper."),
        "vaulterr.passphrases_differ": "The passphrases do not match; nothing was changed.",
        "vaulterr.passphrase_needed": (
            "The credential vault is protected by a passphrase, but none was entered (a run without a terminal "
            "cannot ask for it). Start it from a terminal or the GUI, or choose another secret_storage: {choices}."),
        "vaulterr.passphrase_short": "The passphrase is too short (8 characters or more); nothing was changed.",
        "vaulterr.helper_unparsed": "secret_helper cannot be parsed ({error}).",
        "vaulterr.helper_empty": (
            "secret_storage is 'helper' but secret_helper is empty. Set the command, e.g. secret_helper: \"pass "
            "show llmcc/vault-key\"."),
        "vaulterr.helper_missing": "The credential helper '{name}' was not found.",
        "vaulterr.helper_timeout": "The credential helper '{name}' did not finish within {seconds} s.",
        "vaulterr.helper_no_start": "The credential helper '{name}' cannot be started ({error}).",
        "vaulterr.helper_failed": "The credential helper '{name}' failed (exit code {code}).",
        "vaulterr.helper_failed_why": "The credential helper '{name}' failed (exit code {code}): {detail}",
        "vaulterr.helper_silent": "The credential helper '{name}' printed nothing.",
        "vaulterr.unknown_mode": "Unknown secret_storage '{mode}'. Choose one of: {modes}.",
        "vaulterr.not_opened": "The credential vault cannot be opened ({error}).",
        "vaulterr.not_written": "The credential vault {path} cannot be written.",
        "vaulterr.in_git_tree": (
            "The secrets store {path} would be inside the git work tree {tree}, where a commit could publish it. "
            "Set LLM_FRAMEWORK_HOME to a folder outside any repository."),
        "vaulterr.not_open_yet": "The credential vault is not open yet.",
        "vaulterr.service_protects": "The store service protects this vault itself; its protection is not chosen.",
        "vaulterr.choose_mode": (
            "Choose keyring, helper, passphrase or insecure; ephemeral is chosen per run "
            "(LLM_SECRET_STORAGE=ephemeral) and protects no vault."),
        "vaulterr.mode_unusable": "The {mode} storage cannot be used ({error}).",
        "vaulterr.mode_mismatch": (
            "The credential vault {path} is protected with '{protection}', but secret_storage is '{mode}'. Set "
            "secret_storage back to '{protection}' (and change it with the CLI), or move the file aside to start a "
            "new vault (you will need to sign in again)."),
        "vaulterr.key_missing": (
            "The key of the credential vault {path} is missing from the {mode} storage, so the vault cannot be "
            "read; it was not changed. Restore the key, or move the file aside and sign in again."),
        "vaulterr.key_wrong": (
            "The credential vault {path} cannot be opened with the key of the {mode} storage; it was not changed. "
            "Restore it, or move it aside and sign in again."),
        "vaulterr.lock_held":
            "{path} is held by another process (GUI, CLI or MCP server); try again when it has finished.",
    },
    "de": {
        "vaulterr.keyring_unavailable": (
            "Der Schlüsselbund des Systems ist gesperrt oder nicht verfügbar ({reason}). Wie die Zugangsdaten "
            "geschützt werden, legt die Einstellung secret_storage fest (config.yml, oder LLM_SECRET_STORAGE für "
            "einen Lauf): {choices}."),
        "vaulterr.choices": (
            "helper: ein Hilfsbefehl für Zugangsdaten, z. B. secret_helper: \"pass show llmcc/vault-key\"; "
            "passphrase: eine Passphrase, einmal pro Start eingegeben; insecure: eine Schlüsseldatei neben dem "
            "Tresor (NICHT verschlüsselt gespeichert); ephemeral: nur im Arbeitsspeicher, nichts wird gespeichert "
            "(CI; Schlüssel aus Umgebungsvariablen)"),
        "vaulterr.probe_timeout": "er hat nicht innerhalb von {seconds} s geantwortet",
        "vaulterr.probe_forgets": "er behält nicht, was in ihm gespeichert wird",
        "vaulterr.probe_no_backend": "kein Schlüsselbund-Backend ({error})",
        "vaulterr.probe_plaintext": "sein Backend {backend} speichert Secrets unverschlüsselt",
        "vaulterr.key_file": "Die Schlüsseldatei {path} lässt sich nicht lesen ({error}).",
        "vaulterr.key_damaged": "Der Tresorschlüssel in der Ablage {mode} ist beschädigt.",
        "vaulterr.key_not_kept": "Die Ablage {mode} behält den Tresorschlüssel nicht.",
        "vaulterr.kdf_invalid": "Die im Tresor vermerkte Schlüsselableitung ist ungültig ({error}).",
        "vaulterr.kdf_unavailable": (
            "Der Tresorschlüssel lässt sich auf diesem Computer nicht ableiten: Argon2id ist nicht verfügbar oder "
            "braucht {mib} MiB Speicher ({error})."),
        "vaulterr.wrong_passphrase": "Die Passphrase ist falsch; der Tresor wurde nicht verändert.",
        "vaulterr.helper_mismatch": (
            "Die Ausgabe des Hilfsbefehls öffnet den Tresor nicht; er wurde nicht verändert. Zu prüfen ist die "
            "Einstellung secret_helper."),
        "vaulterr.passphrases_differ": "Die Passphrasen stimmen nicht überein; geändert wurde nichts.",
        "vaulterr.passphrase_needed": (
            "Der Tresor ist mit einer Passphrase geschützt, aber es wurde keine eingegeben (ein Lauf ohne Terminal "
            "kann nicht danach fragen). Es hilft ein Start aus einem Terminal oder der GUI oder ein anderer Wert "
            "für secret_storage: {choices}."),
        "vaulterr.passphrase_short": "Die Passphrase ist zu kurz (mindestens 8 Zeichen); geändert wurde nichts.",
        "vaulterr.helper_unparsed": "secret_helper lässt sich nicht auswerten ({error}).",
        "vaulterr.helper_empty": (
            "secret_storage ist „helper“, aber secret_helper ist leer. Dort gehört der Befehl hin, z. B. "
            "secret_helper: \"pass show llmcc/vault-key\"."),
        "vaulterr.helper_missing": "Der Hilfsbefehl „{name}“ wurde nicht gefunden.",
        "vaulterr.helper_timeout": "Der Hilfsbefehl „{name}“ war nach {seconds} s nicht fertig.",
        "vaulterr.helper_no_start": "Der Hilfsbefehl „{name}“ lässt sich nicht starten ({error}).",
        "vaulterr.helper_failed": "Der Hilfsbefehl „{name}“ ist fehlgeschlagen (Exit-Code {code}).",
        "vaulterr.helper_failed_why": "Der Hilfsbefehl „{name}“ ist fehlgeschlagen (Exit-Code {code}): {detail}",
        "vaulterr.helper_silent": "Der Hilfsbefehl „{name}“ hat nichts ausgegeben.",
        "vaulterr.unknown_mode": "Unbekannter Wert „{mode}“ für secret_storage. Möglich sind: {modes}.",
        "vaulterr.not_opened": "Der Tresor lässt sich nicht öffnen ({error}).",
        "vaulterr.not_written": "Der Tresor {path} lässt sich nicht schreiben.",
        "vaulterr.in_git_tree": (
            "Der Tresor {path} läge im Git-Arbeitsverzeichnis {tree}, wo ihn ein Commit veröffentlichen könnte. "
            "LLM_FRAMEWORK_HOME muss auf einen Ordner außerhalb jedes Repositorys zeigen."),
        "vaulterr.not_open_yet": "Der Tresor ist noch nicht geöffnet.",
        "vaulterr.service_protects": "Der Speicherdienst schützt diesen Tresor selbst; sein Schutz ist nicht wählbar.",
        "vaulterr.choose_mode": (
            "Wählbar sind keyring, helper, passphrase oder insecure; ephemeral gilt nur für einen Lauf "
            "(LLM_SECRET_STORAGE=ephemeral) und schützt keinen Tresor."),
        "vaulterr.mode_unusable": "Die Ablage {mode} ist nicht nutzbar ({error}).",
        "vaulterr.mode_mismatch": (
            "Der Tresor {path} ist mit „{protection}“ geschützt, secret_storage steht aber auf „{mode}“. Entweder "
            "kommt secret_storage zurück auf „{protection}“ (und wird dann mit der CLI geändert), oder die Datei "
            "wird beiseitegelegt, dann beginnt ein neuer Tresor (und jede Anmeldung ist noch einmal nötig)."),
        "vaulterr.key_missing": (
            "Der Schlüssel des Tresors {path} fehlt in der Ablage {mode}, deshalb ist der Tresor nicht lesbar; er "
            "wurde nicht verändert. Es hilft, den Schlüssel wiederherzustellen oder die Datei beiseitezulegen und "
            "sich neu anzumelden."),
        "vaulterr.key_wrong": (
            "Der Tresor {path} lässt sich mit dem Schlüssel der Ablage {mode} nicht öffnen; er wurde nicht "
            "verändert. Es hilft, ihn wiederherzustellen oder ihn beiseitezulegen und sich neu anzumelden."),
        "vaulterr.lock_held": (
            "{path} wird gerade von einem anderen Prozess benutzt (GUI, CLI oder MCP-Server); ein neuer Versuch "
            "geht, sobald er fertig ist."),
    },
}

__all__ = ["TEXTS"]
