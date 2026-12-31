#!/usr/bin/env python3
"""
Ditto > Upstream Issues...: `llm-cli upstream` by mouse (GUI parity): the issues and pull requests of the projects
llmcf uses, read from GitHub, and a pull request upstream (gui/ditto_upstream_window.py, gui/upstream_pr_page.py;
DESIGN, the round-135 row).

install() puts the entry into the menu bar's Ditto menu (found by its object name "menu_ditto") and keeps the action and
the window on the main window (act_ditto_upstream, ditto_upstream_window). The window is not modal; a second click shows
the same window again.

CLI_PATHS names, for every `llm-cli upstream ...` command and option, the object the person clicks or fills instead;
WINDOW_OBJECTS names the menu action that opens the window an object lives in; MACHINE_ONLY lists the switches that only
make machine output, with the reason.
"""

from typing import Any, Dict

from orchestrator.gui.menus import place
from orchestrator.gui.menus.ditto_runtime import ditto_menu
from orchestrator.utils.localization import ui_text

UPSTREAM_ACTION = "act_ditto_upstream_open"

CLI_PATHS: Dict[str, str] = {
    "upstream search": "btn_upstream_search",                  # the question box and its button
    "upstream search --repository": "cb_upstream_repo",        # the manifest's repositories, or the three ranked first
    "upstream search --state": "cb_upstream_state",
    "upstream search --kind": "cb_upstream_kind",
    "upstream search --limit": "spn_upstream_limit",
    "upstream issue": "btn_upstream_issue",                    # the repository box and the number
    "upstream pull": "btn_upstream_pull",
    "upstream rules": "btn_upstream_rules",
    "upstream fork": "btn_upstream_fork",                      # the fork's name or address in its own field
    "upstream fork --branch": "edt_upstream_fork_branch",
    # a pull request upstream (DESIGN round 135): the tab Propose a pull request of the same window
    "upstream pr": "page_upstream_pr",
    "upstream pr fork": "btn_upstream_pr_fork",               # with the repository box of the tab
    "upstream pr fork --assistant": "edt_upstream_pr_assistant",
    "upstream pr push": "btn_upstream_pr_push",
    "upstream pr push --base": "edt_upstream_pr_base",
    "upstream pr push --diff": "txt_upstream_pr_diff",        # pasted, or Load Diff File...
    "upstream pr push --message": "edt_upstream_pr_message",
    "upstream pr push --branch": "edt_upstream_pr_branch",
    "upstream pr push --assistant": "edt_upstream_pr_assistant",
    "upstream pr open": "btn_upstream_pr_open",
    "upstream pr open --branch": "edt_upstream_pr_branch",
    "upstream pr open --title": "edt_upstream_pr_title",
    "upstream pr open --body": "txt_upstream_pr_body",
    "upstream pr open --base-branch": "edt_upstream_pr_base_branch",
    "upstream pr open --assistant": "edt_upstream_pr_assistant",
}
WINDOW_OBJECTS: Dict[str, str] = {
    **{name: UPSTREAM_ACTION for name in CLI_PATHS.values()},
    "edt_upstream_query": UPSTREAM_ACTION,
    "edt_upstream_fork": UPSTREAM_ACTION,
    "spn_upstream_number": UPSTREAM_ACTION,
    "tbl_upstream_hits": UPSTREAM_ACTION,
    "txt_upstream_text": UPSTREAM_ACTION,
    "lbl_upstream_token": UPSTREAM_ACTION,    # the token: Security > Secrets... (llm-cli secrets set github_token)
    "lbl_upstream_result": UPSTREAM_ACTION,
    "cb_upstream_pr_repo": UPSTREAM_ACTION,
    "lbl_upstream_pr_stance": UPSTREAM_ACTION,
    "lbl_upstream_pr_token": UPSTREAM_ACTION,   # the token: Security > Secrets... (github_pr_token)
    "btn_upstream_pr_diff_file": UPSTREAM_ACTION,
    "lbl_upstream_pr_result": UPSTREAM_ACTION,
}
MACHINE_ONLY: Dict[str, str] = {
    "upstream search --json": "machine output for scripts; the table shows the same hits",
    "upstream issue --json": "machine output for scripts; the text box shows the same issue",
    "upstream pull --json": "machine output for scripts; the text box shows the same files and diff",
    "upstream fork --json": "machine output for scripts; the text box shows the same differences",
    "upstream rules --json": "machine output for scripts; the text box shows the same rules",
}


def open_upstream(window: Any) -> Any:
    """Ditto > Upstream Issues... (the same window again on a second click)."""
    from orchestrator.gui.plain import error_text, plain_box
    existing = getattr(window, "ditto_upstream_window", None)
    try:
        if existing is None:
            from orchestrator.gui.ditto_upstream_window import DittoUpstreamWindow
            existing = DittoUpstreamWindow(window.framework, window)
            window.ditto_upstream_window = existing
        else:
            existing.refresh()
    except Exception as e:  # noqa: BLE001 - plain text (SEC-M2)
        plain_box(window, "critical", ui_text("upstream.title"), error_text(e))
        return None
    existing.show()
    existing.raise_()
    existing.activateWindow()
    return existing


def install(window: Any, menubar: Any) -> None:
    """Ditto > Upstream Issues... in the main window's menu bar."""
    menu = ditto_menu(window, menubar)
    action = place.new_action(window, UPSTREAM_ACTION, ui_text("upstream.menu"), lambda: open_upstream(window))
    menu.addAction(action)
    window.act_ditto_upstream = action


__all__ = ["CLI_PATHS", "MACHINE_ONLY", "UPSTREAM_ACTION", "WINDOW_OBJECTS", "install", "open_upstream"]
