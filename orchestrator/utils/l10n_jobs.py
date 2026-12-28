#!/usr/bin/env python3
"""
Texts of Help > Job Records... (orchestrator/gui/job_records_window.py, `llm-cli jobs list|delete`): the records of
ended jobs, kept until the person deletes them (DESIGN round 145); English and German. LocalizationManager merges
them (localization.TEXT_MODULES); a key that exists already is refused there. Every key has the same {placeholders}
in both languages. The texts address nobody, so the German du and Sie forms read the same. This module imports
nothing from the framework.
"""

TEXTS = {
    "en": {
        "jobs.menu": "Job Records...",
        "jobs.title": "Job Records",
        "jobs.intro": "The records of ended jobs (a crawl, a deploy, a download, a runtime build...): what the job "
                      "status answers for them. They are kept until you delete them here; a running job's record is "
                      "never offered. Every deletion shows the full list with the size first.",
        "jobs.col.job": "Job",
        "jobs.col.kind": "Kind",
        "jobs.col.state": "Ended",
        "jobs.col.when": "When (UTC)",
        "jobs.col.size": "Size",
        "jobs.total": "{count} records, {size} together.",
        "jobs.none": "No record of an ended job is kept.",
        "jobs.unreachable": "The job records cannot be read now: {reason}",
        "jobs.none_matching": "No record of an ended job matches.",
        "jobs.delete_selected": "Delete Selected...",
        "jobs.older": "Older than",
        "jobs.older.suffix": " days",
        "jobs.delete_older": "Delete Older...",
        "jobs.delete_all": "Delete All Ended...",
        "jobs.select_first": "Select the records to delete in the list first.",
        "jobs.deleted": "{count} records deleted or moved to the trash.",
        "jobs.close": "Close",
    },
    "de": {
        "jobs.menu": "Job-Datensätze...",
        "jobs.title": "Job-Datensätze",
        "jobs.intro": "Die Datensätze beendeter Jobs (ein Crawl, ein Deployment, ein Download, ein Laufzeit-Build...): "
                      "was der Job-Status für sie antwortet. Sie bleiben, bis sie hier gelöscht werden; der Datensatz "
                      "eines laufenden Jobs wird nie angeboten. Jedes Löschen zeigt zuerst die ganze Liste mit der "
                      "Größe.",
        "jobs.col.job": "Job",
        "jobs.col.kind": "Art",
        "jobs.col.state": "Endete",
        "jobs.col.when": "Wann (UTC)",
        "jobs.col.size": "Größe",
        "jobs.total": "{count} Datensätze, {size} zusammen.",
        "jobs.none": "Kein Datensatz eines beendeten Jobs ist da.",
        "jobs.unreachable": "Die Job-Datensätze sind gerade nicht lesbar: {reason}",
        "jobs.none_matching": "Kein Datensatz eines beendeten Jobs passt.",
        "jobs.delete_selected": "Ausgewählte löschen...",
        "jobs.older": "Älter als",
        "jobs.older.suffix": " Tage",
        "jobs.delete_older": "Ältere löschen...",
        "jobs.delete_all": "Alle beendeten löschen...",
        "jobs.select_first": "Zuerst die zu löschenden Datensätze in der Liste auswählen.",
        "jobs.deleted": "{count} Datensätze gelöscht oder in den Papierkorb verschoben.",
        "jobs.close": "Schließen",
    },
}
