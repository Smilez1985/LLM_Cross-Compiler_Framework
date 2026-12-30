#!/usr/bin/env python3
"""
What opens each window of the framework: the objectName of its menu action, of its main-window tab or of the chat dock.
Plain data in the lowest layer, because the next steps (utils/next_steps) read it as well as the tools' window
vocabulary (tools/tool_windows.py, which offers these names too and checks them against its WINDOW_IDS).
"""

from typing import Dict

BUILDER_TAB, DEPLOYMENT_TAB = "builder_tab", "deployment_window"   # menus/deploy.py: the main window's attributes
CHAT_DOCK = "chatDock"                                               # gui/chat_panel/dock.py OBJECT_NAME

WINDOW_OPENERS: Dict[str, str] = {
    "builder": BUILDER_TAB,
    "deployment": DEPLOYMENT_TAB,
    "build_history": "act_build_history",
    "targets": "act_build_targets",
    "boards": "act_boards_devices",
    "board_bundle": "act_boards_bundle",
    "settings": "act_file_settings",
    "trash": "act_file_trash",
    "knowledge_sources": "act_knowledge_sources",
    "web_search": "act_ditto_web_open",
    "ditto_archive": "act_ditto_archive_open",
    "github_upstream": "act_ditto_upstream_open",
    "knowledge_snapshots": "act_knowledge_snapshots",
    "community_hub": "act_knowledge_hub",
    "hf_browser": "act_tools_hf_browser",
    "ditto_runtime": "act_ditto_runtime_open",
    "ditto_models": "act_ditto_models_open",
    "mojo": "act_mojo_health",
    "approvals": "act_tools_approvals",
    "proposals": "act_tools_proposals",
    "ai_settings": "act_ditto_settings",
    "tool_permissions": "act_tools_permissions",
    "module_wizard": "act_tools_module_wizard",
    "chat": CHAT_DOCK,
}


__all__ = ["BUILDER_TAB", "CHAT_DOCK", "DEPLOYMENT_TAB", "WINDOW_OPENERS"]
