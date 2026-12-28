"""
Texts of the framework's log by mouse: Help > Framework Log... (`llm-cli logs show` and `llm-cli logs export`),
English and German. LocalizationManager merges them (localization.TEXT_MODULES); every key has the same
{placeholders} in both languages. German addresses the person with "du". Imports nothing.
"""

TEXTS = {
    "en": {
        "logs.menu": "Framework Log...",
        "logs.title": "Framework Log",
        "logs.intro": "What every process of the framework (the CLI, this window, the MCP server) did and what "
                      "failed: {path}",
        "logs.level": "Level:",
        "logs.level.debug": "Debug and up",
        "logs.level.trace": "Everything (trace)",
        "logs.level.info": "Information and up",
        "logs.level.warning": "Warnings and errors",
        "logs.level.error": "Errors only",
        "logs.since": "Last minutes (0: all):",
        "logs.part": "Part of the framework contains:",
        "logs.lines": "Newest entries:",
        "logs.refresh": "Show",
        "logs.reading": "Reading the log...",
        "logs.count": "{n} entries.",
        "logs.none": "No entries for this choice.",
        "logs.only_waiting": "Only what still waits on this computer: {reason}",
        "logs.export": "Export...",
        "logs.export.tip": "Writes the entries of this choice to a file (private, your home folder written as ~USER), "
                           "to read or to attach to a bug report.",
        "logs.export.title": "Export the framework's log",
        "logs.export.filter": "JSON (*.json);;Text (*.txt)",
        "logs.export.done": "{n} entries written to {path}.",
        "logs.export.failed": "The log could not be written to {path}: {reason}",
        "logs.folder": "Open Log Folder",
        "logs.part_level": "Level of a part:",
        "logs.part_level.part": "Part, for example BuildEngine or orchestrator.Core",
        "logs.part_level.set": "Set Level",
        "logs.part_level.reset": "Reset",
        "logs.part_level.tip": "Gives this part of the framework (a name as the entries show it, or the start of one "
                               "up to a dot) its own log level, saved in your settings. Only you set it; an AI may "
                               "read it.",
        "logs.part_level.none": "No part has its own level.",
        "logs.part_level.list": "Own levels: {levels}",
        "logs.part_level.failed": "The level was not set: {reason}",
        "records.move.button": "Move into llmcf-store...",
        "records.move.at_start": "Offered at start after the update: your records can move into the store service "
                                 "llmcf-store now. If you close this window without starting the move, it is not asked "
                                 "at start again; {path:btn_logs_move} offers it at any time.",
        "records.move.intro": "Your records ({size} in your own folders) move into the store service llmcf-store: your "
                              "build requests, your builds with their logs, your jobs, the fix proposals of AI apps, "
                              "your benchmark results, the audit log and the framework's log. Everything is handed "
                              "over and compared there. After it no program of your account changes what Mojo, Ditto "
                              "and AI apps read in them. Your old copy stays as it is until you delete it.",
        "records.move.done": "Moved: your records are kept in llmcf-store now ({n} entries compared).",
        "records.move.not_taken": "Not taken by the service, still in your old copy only: {what}",
        "records.move.failed": "Your records were not moved: {reason}",
        "records.move.old.offer": "The old copy of your records stays in your own folders. [Delete the old copy of the "
                                  "records...] shows its deletion plan, now or later in {path:btn_logs_delete_old}.",
        "old.records.delete": "Delete the old copy of the records...",
        "old.records.title": "The old copy of your records",
        "old.records.none": "There is no old copy of your records in your own folders (it is deleted already).",
    },
    "de": {
        "logs.menu": "Framework-Log...",
        "logs.title": "Framework-Log",
        "logs.intro": "Was jeder Prozess des Frameworks (die CLI, dieses Fenster, der MCP-Server) getan hat und was "
                      "fehlschlug: {path}",
        "logs.level": "Stufe:",
        "logs.level.debug": "Debug und höher",
        "logs.level.trace": "Alles (Trace)",
        "logs.level.info": "Informationen und höher",
        "logs.level.warning": "Warnungen und Fehler",
        "logs.level.error": "Nur Fehler",
        "logs.since": "Letzte Minuten (0: alle):",
        "logs.part": "Teil des Frameworks enthält:",
        "logs.lines": "Neueste Einträge:",
        "logs.refresh": "Anzeigen",
        "logs.reading": "Lese das Log...",
        "logs.count": "{n} Einträge.",
        "logs.none": "Keine Einträge für diese Auswahl.",
        "logs.only_waiting": "Nur was noch auf diesem Rechner wartet: {reason}",
        "logs.export": "Exportieren...",
        "logs.export.tip": "Schreibt die Einträge dieser Auswahl in eine Datei (privat, dein Home-Ordner als ~USER "
                           "geschrieben), zum Lesen oder als Anhang eines Fehlerberichts.",
        "logs.export.title": "Das Log des Frameworks exportieren",
        "logs.export.filter": "JSON (*.json);;Text (*.txt)",
        "logs.export.done": "{n} Einträge nach {path} geschrieben.",
        "logs.export.failed": "Das Log konnte nicht nach {path} geschrieben werden: {reason}",
        "logs.folder": "Log-Ordner öffnen",
        "logs.part_level": "Stufe eines Teils:",
        "logs.part_level.part": "Teil, zum Beispiel BuildEngine oder orchestrator.Core",
        "logs.part_level.set": "Stufe setzen",
        "logs.part_level.reset": "Zurücksetzen",
        "logs.part_level.tip": "Gibt diesem Teil des Frameworks (ein Name, wie die Einträge ihn zeigen, oder sein "
                               "Anfang bis zu einem Punkt) eine eigene Log-Stufe, gespeichert in deinen Einstellungen. "
                               "Nur du setzt sie; eine KI darf sie lesen.",
        "logs.part_level.none": "Kein Teil hat eine eigene Stufe.",
        "logs.part_level.list": "Eigene Stufen: {levels}",
        "logs.part_level.failed": "Die Stufe wurde nicht gesetzt: {reason}",
        "records.move.button": "In llmcf-store umziehen...",
        "records.move.at_start": "Nach dem Update beim Start angeboten: Deine Aufzeichnungen können jetzt in den "
                                 "Speicherdienst llmcf-store umziehen. Schließt du dieses Fenster, ohne den Umzug zu "
                                 "starten, wird beim Start nicht mehr gefragt; {path:btn_logs_move} bietet ihn "
                                 "jederzeit an.",
        "records.move.intro": "Deine Aufzeichnungen ({size} in deinen eigenen Ordnern) ziehen in den Speicherdienst "
                              "llmcf-store um: deine Build-Anfragen, deine Builds mit ihren Logs, deine Jobs, die "
                              "Lösungsvorschläge der KI-Apps, deine Benchmark-Ergebnisse, das Audit-Log und das Log "
                              "des Frameworks. Alles wird übergeben und dort verglichen. Danach ändert kein Programm "
                              "deines Kontos, was Mojo, Ditto und KI-Apps darin lesen. Deine alte Kopie bleibt, wie "
                              "sie ist, bis du sie löschst.",
        "records.move.done": "Umgezogen: Deine Aufzeichnungen liegen jetzt in llmcf-store ({n} Einträge verglichen).",
        "records.move.not_taken": "Vom Dienst nicht angenommen, nur noch in deiner alten Kopie: {what}",
        "records.move.failed": "Deine Aufzeichnungen sind nicht umgezogen: {reason}",
        "records.move.old.offer": "Die alte Kopie deiner Aufzeichnungen bleibt in deinen eigenen Ordnern. [Alte Kopie "
                                  "der Aufzeichnungen löschen...] zeigt ihren Löschplan, jetzt oder später unter "
                                  "{path:btn_logs_delete_old}.",
        "old.records.delete": "Alte Kopie der Aufzeichnungen löschen...",
        "old.records.title": "Die alte Kopie deiner Aufzeichnungen",
        "old.records.none": "In deinen eigenen Ordnern gibt es keine alte Kopie deiner Aufzeichnungen (sie ist schon "
                            "gelöscht).",
    },
}
