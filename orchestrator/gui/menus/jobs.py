#!/usr/bin/env python3
"""
The records of ended jobs in the main window's menus (W1': every action of `llm-cli jobs` also by mouse; DESIGN
round 145, "alle hybrid").

Help > Job Records... opens orchestrator/gui/job_records_window.py: every ended job's record with its size, and its
deletion by id (the rows selected), older than N days, or all ended ones. The window loads when the entry is first
used, not with the main window (lazy loading).
"""

from typing import Dict, Optional

from orchestrator.gui.menus import place
from orchestrator.gui.plain import one_line, plain_box
from orchestrator.utils.localization import ui_text

HELP_MENU = "Help"   # a title is only the fallback: the menus are found by their object names

CLI_PATHS: Dict[str, str] = {
    "jobs list": "act_job_records",                     # Help > Job Records...: every record and the total size
    "jobs delete": "btn_jobs_delete_selected",          # Job Records > Delete Selected... (the ids of the rows)
    "jobs delete --older-than": "spin_jobs_older",      # Job Records > Older than N days, Delete Older...
    "jobs delete --all-ended": "btn_jobs_delete_all",   # Job Records > Delete All Ended...
}
WINDOW_OBJECTS: Dict[str, str] = {name: "act_job_records" for name in (
    "tbl_job_records", "lbl_job_records_status", "btn_jobs_delete_selected", "spin_jobs_older",
    "btn_jobs_delete_older", "btn_jobs_delete_all")}


def install(window, menubar) -> None:
    """Adds Help > Job Records... (window.act_job_records); MENU_LAYOUT puts it below Framework Log..."""
    menu = place.menu_or_new(menubar, place.MENU_HELP, HELP_MENU)
    action = place.new_action(window, "act_job_records", ui_text("jobs.menu"), lambda: open_job_records(window))
    menu.addAction(action)
    window.act_job_records = action


def open_job_records(window) -> Optional[object]:
    """Help > Job Records...: the records of ended jobs (Core/job_service.py), as `jobs list|delete`."""
    from orchestrator.gui.job_records_window import JobRecordsDialog
    try:
        dialog = JobRecordsDialog(window.framework, window)
    except Exception as e:  # noqa: BLE001 - e.g. no job folder; plain text (SEC-M2)
        plain_box(window, "critical", ui_text("jobs.title"), one_line(str(e)))
        return None
    dialog.exec()
    return dialog


__all__ = ["CLI_PATHS", "WINDOW_OBJECTS", "install", "open_job_records"]
