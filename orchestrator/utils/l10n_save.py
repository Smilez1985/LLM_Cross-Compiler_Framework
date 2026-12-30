#!/usr/bin/env python3
"""
What saving a finished build and using an earlier one says, in English and German: why a folder is refused, why nothing
was saved or copied, what to do about it, and the notes of a copy (Core/artifact_output.py). Sentences of utils/said.py:
a window reads them in its own language, the command line and an AI in English.
"""

TEXTS = {
    "en": {
        "saving.next.folder_for": "Choose a folder for the finished model.",
        "saving.next.other_eg": "Choose another folder (for example the output folder or a folder on another disk).",
        "saving.next.folder": "Choose a folder.",
        "saving.next.existing": "Choose an existing folder.",
        "saving.next.other": "Choose another folder.",
        "saving.next.writable": "Choose a folder you can write to.",
        "saving.next.disks": "Check the disks, then try again.",
        "saving.next.list": "Look at the list of builds again.",
        "saving.next.unsaved": "Choose a build that is not saved yet.",
        "saving.next.finished": "Choose a finished build.",
        "saving.next.space_model":
            "Free space there or choose a folder on another disk; the model stays in the build folder.",
        "saving.next.space_build":
            "Free space there or choose a folder on another disk; the earlier build stays where it is.",
        "saving.next.disk": "Check the disk there, then try again.",
        "saving.next.replace": "Accept replacing it, or choose another folder.",
        "saving.next.for_good": "Delete for good instead, or choose another folder.",
        "saving.next.started": "Choose another folder, or try again once the framework has started.",
        "saving.next.inside": "Choose a folder inside it that holds none of them, for example ~/llmcf/output.",
        "saving.own.build": "the framework's build folder",
        "saving.own.state": "the framework's per-user folder",
        "saving.own.program": "the framework's program folder",
        "saving.system_tree": "{path} is a system folder or lies inside one ({folder})",
        "saving.system_exact": "{path} is a system folder; choose a folder inside it",
        "saving.homes": "{path} holds the home folders of every user; choose a folder inside your own",
        "saving.in_program": "{path} lies inside the framework's program folder; keep programs and models apart",
        "saving.in_builds": "{path} lies inside the framework's build folder, where builds wait to be saved",
        "saving.in_state": "{path} lies inside the framework's own per-user folder",
        "saving.in_trash": "{path} lies inside a trash folder of the framework",
        "saving.none": "No folder was given.",
        "saving.not_there": "Not saved there: {why}.",
        "saving.file": "{path} is a file, not a folder.",
        "saving.missing": "{path} does not exist.",
        "saving.no_create": "{path} cannot be created ({why}).",
        "saving.no_write": "You cannot write to {path}.",
        "saving.link": "{name} (a link; links are never followed)",
        "saving.no_plain": "{name} (not a plain file)",
        "saving.mismatch": (
            "The copy of {name} does not match its original (sha256); nothing was saved and the artifact stays where "
            "it was."),
        "saving.no_move": "Not saved: {folder} could not be moved ({why}); it stays where it was.",
        "saving.no_move_zip": "Not saved: {file} could not be moved ({why}); the model stays where it was.",
        "saving.gone": "{path} is no longer there.",
        "saving.not_in_builds":
            "{path} does not lie in the framework's build folder; only a build waiting there is saved.",
        "saving.unfinished": "{path} is not a finished build (no {file}).",
        "saving.copy_failed_model": "Not saved: the copy failed ({why}); the model stays in the build folder.",
        "saving.both_left": "Could not remove the build folder's copy of {what}; the model is in both places now.",
        "saving.unlisted_saved": "It is not listed by the framework ({why}); it is saved in {folder}.",
        "saving.nested": "Not copied: {target} and the earlier build {source} lie inside each other.",
        "saving.exists": "{path} exists already; nothing was copied.",
        "saving.no_trash": "The trash is not available; nothing was copied or replaced.",
        "saving.no_audit": "The audit log is not available, so nothing was copied or replaced.",
        "saving.copy_failed_build": "Not copied: the copy failed ({why}); the earlier build stays where it is.",
        "saving.incomplete":
            "The copy is not complete, so nothing was replaced: {target} stays as it is, and the copy is in {folder}.",
        "saving.unlisted": "It is not listed by the framework ({why}); it is in {folder}.",
        "saving.what_lies": "what lies at {path}",
        "saving.changed": "{why} The copy is in {folder}.",
        "saving.no_record":
            "The audit log cannot record the replacement; nothing was replaced. The copy is in {folder}.",
        "saving.stopped": "{why} Nothing more was replaced; the copy is in {folder}.",
        "saving.no_delete": "{path} could not be deleted ({why}); the copy is in {folder}.",
        "saving.no_name": "The copy could not take the name {name} ({why}); it is in {folder}.",
        "saving.not_output": "Not the output folder: {why}.",
        "saving.no_settings": "the settings file could not be written",
        "saving.holds": "{path} holds {what}",
        "saving.no_space_model": "Not saved: not enough disk space there; the model {why}.",
        "saving.no_space_build": "Not copied: not enough disk space there; the copy {why}.",
        "saving.skipped_kept":
            "Not copied: {files}. The build folder's copy stays in {folder}, so the model is in both places now.",
        "saving.skipped": "Not copied: {files}.",
        "saving.left": "{path} ({why})",
    },
    "de": {
        "saving.next.folder_for": "Wähle einen Ordner für das fertige Modell.",
        "saving.next.other_eg": (
            "Wähle einen anderen Ordner (zum Beispiel den Ausgabeordner oder einen Ordner auf einer anderen "
            "Festplatte)."),
        "saving.next.folder": "Wähle einen Ordner.",
        "saving.next.existing": "Wähle einen vorhandenen Ordner.",
        "saving.next.other": "Wähle einen anderen Ordner.",
        "saving.next.writable": "Wähle einen Ordner, in den du schreiben kannst.",
        "saving.next.disks": "Prüfe die Festplatten und versuch es dann noch einmal.",
        "saving.next.list": "Sieh noch einmal in die Liste der Builds.",
        "saving.next.unsaved": "Wähle einen Build, der noch nicht gespeichert ist.",
        "saving.next.finished": "Wähle einen fertigen Build.",
        "saving.next.space_model": (
            "Schaffe dort Platz oder wähle einen Ordner auf einer anderen Festplatte; das Modell bleibt im "
            "Build-Ordner."),
        "saving.next.space_build": (
            "Schaffe dort Platz oder wähle einen Ordner auf einer anderen Festplatte; der frühere Build bleibt, wo "
            "er ist."),
        "saving.next.disk": "Prüfe die Festplatte dort und versuch es dann noch einmal.",
        "saving.next.replace": "Nimm das Ersetzen an oder wähle einen anderen Ordner.",
        "saving.next.for_good": "Lösche stattdessen endgültig oder wähle einen anderen Ordner.",
        "saving.next.started":
            "Wähle einen anderen Ordner oder versuch es noch einmal, sobald das Framework gestartet ist.",
        "saving.next.inside": "Wähle darin einen Ordner, der keinen davon enthält, zum Beispiel ~/llmcf/output.",
        "saving.own.build": "den Build-Ordner des Frameworks",
        "saving.own.state": "den Benutzerordner des Frameworks",
        "saving.own.program": "den Programmordner des Frameworks",
        "saving.system_tree": "{path} ist ein Systemordner oder liegt in einem ({folder})",
        "saving.system_exact": "{path} ist ein Systemordner; wähle einen Ordner darin",
        "saving.homes": "{path} enthält die Home-Ordner aller Benutzer; wähle einen Ordner in deinem eigenen",
        "saving.in_program": "{path} liegt im Programmordner des Frameworks; halte Programme und Modelle getrennt",
        "saving.in_builds":
            "{path} liegt im Build-Ordner des Frameworks, wo Builds darauf warten, gespeichert zu werden",
        "saving.in_state": "{path} liegt im eigenen Benutzerordner des Frameworks",
        "saving.in_trash": "{path} liegt in einem Papierkorb-Ordner des Frameworks",
        "saving.none": "Es wurde kein Ordner angegeben.",
        "saving.not_there": "Dort wurde nicht gespeichert: {why}.",
        "saving.file": "{path} ist eine Datei, kein Ordner.",
        "saving.missing": "{path} gibt es nicht.",
        "saving.no_create": "{path} lässt sich nicht anlegen ({why}).",
        "saving.no_write": "In {path} kannst du nicht schreiben.",
        "saving.link": "{name} (ein Link; Links wird nie gefolgt)",
        "saving.no_plain": "{name} (keine einfache Datei)",
        "saving.mismatch": (
            "Die Kopie von {name} stimmt nicht mit ihrem Original überein (sha256); nichts wurde gespeichert, und "
            "das Ergebnis bleibt, wo es war."),
        "saving.no_move": "Nicht gespeichert: {folder} ließ sich nicht verschieben ({why}); er bleibt, wo er war.",
        "saving.no_move_zip":
            "Nicht gespeichert: {file} ließ sich nicht verschieben ({why}); das Modell bleibt, wo es war.",
        "saving.gone": "{path} ist nicht mehr da.",
        "saving.not_in_builds":
            "{path} liegt nicht im Build-Ordner des Frameworks; gespeichert wird nur ein Build, der dort wartet.",
        "saving.unfinished": "{path} ist kein fertiger Build (keine {file}).",
        "saving.copy_failed_model":
            "Nicht gespeichert: Das Kopieren ist fehlgeschlagen ({why}); das Modell bleibt im Build-Ordner.",
        "saving.both_left":
            "Die Kopie {what} im Build-Ordner ließ sich nicht entfernen; das Modell ist jetzt an beiden Orten.",
        "saving.unlisted_saved": "Das Framework listet es nicht auf ({why}); es ist in {folder} gespeichert.",
        "saving.nested": "Nicht kopiert: {target} und der frühere Build {source} liegen ineinander.",
        "saving.exists": "{path} gibt es schon; nichts wurde kopiert.",
        "saving.no_trash": "Der Papierkorb ist nicht verfügbar; nichts wurde kopiert oder ersetzt.",
        "saving.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts kopiert oder ersetzt.",
        "saving.copy_failed_build":
            "Nicht kopiert: Das Kopieren ist fehlgeschlagen ({why}); der frühere Build bleibt, wo er ist.",
        "saving.incomplete": (
            "Die Kopie ist nicht vollständig, deshalb wurde nichts ersetzt: {target} bleibt, wie es ist, und die "
            "Kopie liegt in {folder}."),
        "saving.unlisted": "Das Framework listet es nicht auf ({why}); es liegt in {folder}.",
        "saving.what_lies": "was unter {path} liegt",
        "saving.changed": "{why} Die Kopie liegt in {folder}.",
        "saving.no_record":
            "Das Audit-Log kann das Ersetzen nicht aufzeichnen; nichts wurde ersetzt. Die Kopie liegt in {folder}.",
        "saving.stopped": "{why} Mehr wurde nicht ersetzt; die Kopie liegt in {folder}.",
        "saving.no_delete": "{path} ließ sich nicht löschen ({why}); die Kopie liegt in {folder}.",
        "saving.no_name": "Die Kopie konnte den Namen {name} nicht annehmen ({why}); sie liegt in {folder}.",
        "saving.not_output": "Nicht als Ausgabeordner: {why}.",
        "saving.no_settings": "die Einstellungsdatei ließ sich nicht schreiben",
        "saving.holds": "{path} enthält {what}",
        "saving.no_space_model": "Nicht gespeichert: Dort ist nicht genug Speicherplatz; das Modell {why}.",
        "saving.no_space_build": "Nicht kopiert: Dort ist nicht genug Speicherplatz; die Kopie {why}.",
        "saving.skipped_kept": (
            "Nicht kopiert: {files}. Die Kopie im Build-Ordner bleibt in {folder}, das Modell ist also jetzt an "
            "beiden Orten."),
        "saving.skipped": "Nicht kopiert: {files}.",
        "saving.left": "{path} ({why})",
    },
}
