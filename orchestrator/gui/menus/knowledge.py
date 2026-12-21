#!/usr/bin/env python3
"""
The knowledge entries of the main window's Tools menu (W1' of 2026-10-16: every action of `llmcf knowledge` and
`llmcf zoo` also by mouse).

Tools > Knowledge Sources... (act_knowledge_sources, new; right below Knowledge Snapshots...) opens the list of every
source of the knowledge base with its kind, licence, copyright notice and what a knowledge pack would carry of it,
filtered by kind (orchestrator/gui/knowledge_sources_window.py). The entries that exist already get their object names
here: Knowledge Snapshots... (act_knowledge_snapshots: the snapshots with the disk line, the storage and its buttons),
Index the Framework's Documentation... (act_knowledge_index_docs) and Community Hub (act_knowledge_hub: the zoo with
Details..., Import file..., Check installed packs, Check a pack file..., Export... and My public keys...; its Maintainer
tab holds `llmcf zoo maintainer key|review|revoke`). The windows load when their entry is first used (lazy loading,
RG1).

CLI_PATHS names, for each `llmcf` command path of this area (and each of its options), the object that does it by
mouse; WINDOW_OBJECTS names, for an object that lives in a window, the menu action that opens that window;
MACHINE_ONLY lists the switches of this area that are for scripts only, with the reason; ARGUMENT_PATHS names the
mouse path of a command whose argument changes what it does (`zoo verify PACK_FILE`).
"""

from typing import Dict

from orchestrator.gui.menus import place
from orchestrator.utils.localization import ui_text

TOOLS_MENU_TITLES = ("Tools",)
ACT_SNAPSHOTS = "act_knowledge_snapshots"
ACT_SOURCES = "act_knowledge_sources"
ACT_HUB = "act_knowledge_hub"
ACT_INDEX_DOCS = "act_knowledge_index_docs"
ACTIONS = (ACT_SNAPSHOTS, ACT_SOURCES, ACT_HUB, ACT_INDEX_DOCS)

CLI_PATHS: Dict[str, str] = {
    # the knowledge base
    "knowledge": ACT_SOURCES,                        # the group lists its commands; its windows are named below
    "knowledge snapshots": ACT_SNAPSHOTS,
    "knowledge snapshots list": ACT_SNAPSHOTS,       # the table, the disk line (next snapshot fits?) and the note
    "knowledge snapshots delete": "btn_knowledge_snapshots_delete",
    "knowledge snapshots prune": "btn_knowledge_snapshots_delete",   # nothing ticked: the person ticks any of them
    "knowledge snapshots export": "btn_knowledge_snapshots_export",
    "knowledge snapshots export --to": "btn_knowledge_snapshots_export",
    # after the move into llmcf-store: the snapshots still in the person's own folder (DESIGN round 156)
    "knowledge snapshots move-old": "btn_knowledge_snapshots_move_old",
    "knowledge snapshots move-old --way": "btn_knowledge_snapshots_move_old",   # the choice per snapshot
    "knowledge snapshots delete-old": "btn_knowledge_snapshots_delete_old",
    "knowledge move": "btn_knowledge_move",          # Move into llmcf-store... (the move's window)
    "knowledge storage": ACT_SNAPSHOTS,              # the storage line, in every state
    "knowledge storage show": ACT_SNAPSHOTS,
    "knowledge storage convert": "btn_knowledge_storage_convert",
    "knowledge storage delete-old": "btn_knowledge_storage_delete_old",
    "knowledge storage switch": "btn_knowledge_storage_switch",
    "knowledge storage choose": "btn_knowledge_storage_switch",   # the installer's first choice; Change store...
    "knowledge storage delete-unused": "btn_knowledge_storage_delete_unused",
    "knowledge clear": "btn_knowledge_clear",        # Tools > Knowledge Snapshots... > Empty Knowledge Base...
    "knowledge index-docs": ACT_INDEX_DOCS,
    "knowledge index-docs --with-code": ACT_INDEX_DOCS,   # the question's check box
    "knowledge sources": ACT_SOURCES,
    "knowledge sources --kind": "cmb_knowledge_sources_kind",
    "knowledge sources --topic": "edt_knowledge_sources_topic",
    # a page that could not be crawled, saved by the person as a PDF or HTML: a private page (never shared)
    "knowledge add-private": "btn_knowledge_private_add",       # the button, or the file dragged into the window
    "knowledge add-private --source": "edt_knowledge_private_source",
    "knowledge remove-private": "btn_knowledge_private_remove",
    # the corrections the person accepted (Ditto proposes, the person decides; DESIGN, Correcting with Ditto)
    "knowledge corrections": "tbl_knowledge_corrections",   # the section Corrections of Knowledge Sources...
    "knowledge corrections list": "tbl_knowledge_corrections",
    "knowledge corrections undo": "btn_knowledge_correction_undo",
    # loose knowledge files: listed and sorted into a topic or target folder in the Community Hub (round 23 item 1)
    "knowledge loose": "btn_zoo_sort",               # the list of the window it opens
    "knowledge sort": "btn_zoo_sort",                # the chosen file, then the summary ("No" default)
    "knowledge sort --topic": "btn_zoo_sort",        # Belongs to: a topic
    "knowledge sort --target": "btn_zoo_sort",       # Belongs to: a target
    # the community zoo
    "zoo": ACT_HUB,
    "zoo list": ACT_HUB,
    "zoo list --kind": "cmb_zoo_kind",
    "zoo list --refresh": "btn_zoo_refresh",
    "zoo show": "btn_zoo_details",                   # also a double click on a row
    "zoo show --kind": "btn_zoo_details",            # the selected row names its kind
    "zoo install": "tbl_zoo_packs",                  # the row's Install button, after the summary ("No" default)
    "zoo install --kind": "tbl_zoo_packs",
    "zoo install --file": "btn_zoo_import",
    "zoo install --from": "btn_zoo_import",          # Only accept these senders: key files
    "zoo install --passphrase": "btn_zoo_import",    # the passphrase field (never stored or shown)
    "zoo verify": "btn_zoo_verify_installed",
    "zoo uninstall": "btn_zoo_uninstall",            # the selected installed pack: the deletion dialog ("No" default)
    "zoo uninstall --kind": "btn_zoo_uninstall",     # the selected row names its kind
    "zoo export": "btn_zoo_export",                  # a target, a finished build (recipe) or the knowledge base
    "zoo export --author": "btn_zoo_export",
    "zoo export --license": "btn_zoo_export",
    "zoo export --model-license": "btn_zoo_export",
    "zoo export --id": "btn_zoo_export",
    "zoo export --topic": "btn_zoo_export",          # a knowledge pack: Belongs to: a topic
    "zoo export --target": "btn_zoo_export",         # a knowledge pack: Belongs to: a target
    "zoo export --to": "btn_zoo_export",             # Encrypt: to the keys in key files
    "zoo export --passphrase": "btn_zoo_export",     # Encrypt: with a passphrase
    "zoo export --accept-proposals": "btn_zoo_export",   # the tick: Accept the proposed replacements
    "zoo export --out": "btn_zoo_export",            # Folder: Choose folder...
    "zoo export --pr": "btn_zoo_export",             # the export window's Open pull request, after the summary
    "zoo keys": "btn_zoo_keys",                      # with Copy and Save...
    # the hub's Maintainer tab: the maintainer of the community repository (gui/community_maintainer.py)
    "zoo maintainer": "pnl_zoo_maintainer",          # the group lists its commands; the tab holds all three
    "zoo maintainer key": "btn_zoo_maint_key",       # the name, then the public entry with Copy and Save...
    "zoo maintainer key --save": "btn_zoo_maint_key",
    "zoo maintainer review": "btn_zoo_maint_load",   # without ITEM: the contributions; with ITEM: Review selected
    "zoo maintainer review --review-dir": "lst_zoo_maint_files",   # every file in the list and its text view
    "zoo maintainer review --key": "edt_zoo_maint_key_name",
    "zoo maintainer review --trust": "cmb_zoo_maint_trust",
    "zoo maintainer review --title": "edt_zoo_maint_title",
    "zoo maintainer revoke": "btn_zoo_maint_revoke",   # the pack, the scope and the reason
    "zoo maintainer revoke --reason": "btn_zoo_maint_revoke",
    "zoo maintainer revoke --version": "btn_zoo_maint_revoke",
    "zoo maintainer revoke --sha256": "btn_zoo_maint_revoke",
    "zoo maintainer revoke --key": "edt_zoo_maint_key_name",
}
# Commands whose argument makes them another action, and the object that does that one.
ARGUMENT_PATHS: Dict[str, str] = {
    "zoo verify PACK_FILE": "btn_zoo_verify_file",
    "zoo maintainer review ITEM": "btn_zoo_maint_review",   # fetch, check, every file; Publish... after the question
}
# Objects that live in a window, and the menu action that opens it.
WINDOW_OBJECTS: Dict[str, str] = {
    "btn_knowledge_snapshots_delete": ACT_SNAPSHOTS,
    "btn_knowledge_snapshots_export": ACT_SNAPSHOTS,
    "btn_knowledge_snapshots_open": ACT_SNAPSHOTS,
    "btn_knowledge_storage_convert": ACT_SNAPSHOTS,
    "btn_knowledge_storage_delete_old": ACT_SNAPSHOTS,
    "btn_knowledge_storage_switch": ACT_SNAPSHOTS,
    "btn_knowledge_storage_delete_unused": ACT_SNAPSHOTS,
    "btn_knowledge_clear": ACT_SNAPSHOTS,
    "btn_knowledge_move": ACT_SNAPSHOTS,
    "btn_knowledge_snapshots_move_old": ACT_SNAPSHOTS,
    "btn_knowledge_snapshots_delete_old": ACT_SNAPSHOTS,
    "tbl_knowledge_snapshots_old": ACT_SNAPSHOTS,
    "lbl_knowledge_snapshots_disk": ACT_SNAPSHOTS,
    "lbl_knowledge_storage": ACT_SNAPSHOTS,
    "cmb_knowledge_sources_kind": ACT_SOURCES,
    "edt_knowledge_sources_topic": ACT_SOURCES,
    "btn_knowledge_private_add": ACT_SOURCES,
    "edt_knowledge_private_source": ACT_SOURCES,
    "btn_knowledge_private_remove": ACT_SOURCES,
    "tbl_knowledge_corrections": ACT_SOURCES,
    "btn_knowledge_corrections_refresh": ACT_SOURCES,
    "btn_knowledge_correction_undo": ACT_SOURCES,
    "btn_zoo_sort": ACT_HUB,
    "btn_knowledge_sources_refresh": ACT_SOURCES,
    "tbl_knowledge_sources": ACT_SOURCES,
    "cmb_zoo_kind": ACT_HUB,
    "btn_zoo_refresh": ACT_HUB,
    "btn_zoo_details": ACT_HUB,
    "tbl_zoo_packs": ACT_HUB,
    "btn_zoo_import": ACT_HUB,
    "btn_zoo_verify_installed": ACT_HUB,
    "btn_zoo_uninstall": ACT_HUB,
    "btn_zoo_verify_file": ACT_HUB,
    "btn_zoo_export": ACT_HUB,
    "btn_zoo_keys": ACT_HUB,
    "pnl_zoo_maintainer": ACT_HUB,
    "btn_zoo_maint_key": ACT_HUB,
    "btn_zoo_maint_load": ACT_HUB,
    "btn_zoo_maint_review": ACT_HUB,
    "btn_zoo_maint_publish": ACT_HUB,
    "btn_zoo_maint_revoke": ACT_HUB,
    "btn_zoo_maint_cancel": ACT_HUB,
    "lst_zoo_maint_files": ACT_HUB,
    "txt_zoo_maint_file": ACT_HUB,
    "edt_zoo_maint_key_name": ACT_HUB,
    "cmb_zoo_maint_trust": ACT_HUB,
    "edt_zoo_maint_title": ACT_HUB,
}
MACHINE_ONLY: Dict[str, str] = {
    "knowledge remove-private --yes": "skips the question; the window always asks (No by default)",
    "knowledge corrections undo --yes": "skips the question; the window always asks (No by default)",
    "knowledge corrections list --json": "machine-readable output; Corrections... shows the same rows",
    "zoo list --json": "machine-readable output; the Community Hub shows the same rows",
    "zoo install --yes": "script switch: the Community Hub shows the summary and asks every time (\"No\" default)",
    "zoo export --yes": "script switch: in the export window the person clicks Open pull request after the summary",
}


def install(window, menubar) -> None:
    """Names the knowledge entries of the Tools menu (act_knowledge_snapshots, act_knowledge_index_docs,
    act_knowledge_hub) and adds Knowledge Sources... (window.act_knowledge_sources) right below Knowledge
    Snapshots...; a Tools menu that does not exist yet is made."""
    tools = place.menu_or_new(menubar, place.MENU_TOOLS, "Tools", TOOLS_MENU_TITLES)
    for attribute, name in (("act_snapshots", ACT_SNAPSHOTS), ("act_framework_docs", ACT_INDEX_DOCS)):
        existing = getattr(window, attribute, None)
        if existing is not None:
            existing.setObjectName(name)
    i18n = getattr(window, "i18n", None)
    hub_text = i18n.t("menu.open_hub", "Community Hub") if i18n is not None else "Community Hub"
    hub = place.entry(tools, hub_text, ACT_HUB, menubar)
    if hub is not None:
        hub.setObjectName(ACT_HUB)
        window.act_knowledge_hub = hub
    action = place.new_action(window, ACT_SOURCES, ui_text("knowledge.menu.sources"),
                              lambda: open_sources_window(window))
    snapshots = getattr(window, "act_snapshots", None)
    place.insert_after(place.menu_holding(menubar, snapshots) or tools, snapshots, action)
    window.act_knowledge_sources = action


def open_sources_window(window):
    """Shows the Knowledge Sources window of the main window (fresh data each time it opens)."""
    from orchestrator.gui.knowledge_sources_window import open_knowledge_sources
    return open_knowledge_sources(window)


__all__ = ["ACTIONS", "ACT_HUB", "ACT_INDEX_DOCS", "ACT_SNAPSHOTS", "ACT_SOURCES", "ARGUMENT_PATHS", "CLI_PATHS",
           "MACHINE_ONLY", "WINDOW_OBJECTS", "install", "open_sources_window"]
