#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Main Entry Point (v2.3.0)
DIREKTIVE: Goldstandard, Startup Logic, I18n.

Launches the GUI Application (moved here from orchestrator/main.py, which stays as the launchers' entry point and
prints how to install the optional 'gui' extra when PySide6 is missing).
- Sets up Python Path.
- Initializes Configuration.
- Handles First-Run Language Selection.
- Boots the Main Window.
"""

import sys
import os
from pathlib import Path
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QDialog

# Adjust path to ensure modules are found
# Structure: root/orchestrator/gui/app.py -> resolve -> parents[2] is root
current_dir = Path(__file__).resolve().parent
root_dir = current_dir.parents[1]
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Core Imports
from orchestrator.Core.config_manager import ConfigManager
from orchestrator.Core.vault_key import set_passphrase_prompt
from orchestrator.llm.sdk_env import guard_sdk_environment
from orchestrator.utils.crash_report import (add_gui_log, guard_streams,
                                             log_folder, windowless_children)
from orchestrator.utils.logging import setup_logging

# GUI Imports
# Note: These will fail if files are missing. We wrap them for better error messages.
try:
    from orchestrator.gui.main_window import MainOrchestrator
    from orchestrator.gui.dialogs import LanguageSelectionDialog
    from orchestrator.gui.sign_in import PassphrasePrompt
    from orchestrator.gui.localization import get_instance as get_i18n
except ImportError as e:
    print(f"CRITICAL ERROR: Missing GUI components.\n{e}")
    print("Please ensure 'orchestrator/gui/main_window.py', 'dialogs.py' and 'gui/localization.py' exist.")
    sys.exit(1)

def save_language(cfg_mgr: ConfigManager, language: str) -> bool:
    """Saves the first-run language choice to config.yml in the effective config folder (other settings there
    are kept). False if it could not be written."""
    return bool(cfg_mgr.set("language", language)) and bool(cfg_mgr.save_user_config())


def start_without_terminal(cfg_mgr: ConfigManager, app) -> Path:
    """What a start from the menu or a shortcut needs once Qt runs (docs/DESIGN.md, starting without a terminal):
    gui.log in the log folder, the crash dialog for every error nobody caught, the window matched to the desktop
    entry, and the person's existing entry rewritten when it no longer fits this installation. Returns the log
    folder."""
    from orchestrator.gui import crash_dialog
    from orchestrator.store_service.log_switch import add_framework_log
    from orchestrator.utils import launcher
    folder = log_folder(cfg_mgr)
    add_gui_log(folder)
    add_framework_log(cfg_mgr)   # the one log of every process (once per process)
    from orchestrator.utils.crash_report import telemetry_enabled
    crash_dialog.install(folder, telemetry=lambda: telemetry_enabled(cfg_mgr))
    QGuiApplication.setDesktopFileName(launcher.ENTRY_ID)
    try:
        launcher.refresh()
    except Exception:  # noqa: BLE001 - a start entry never stops the window from opening
        pass
    return folder


def main():
    # Without a console (pythonw.exe, a desktop launcher) sys.stdout and sys.stderr can be None; console programs the
    # window starts open no console window of their own (utils/crash_report.py). Both are no-ops with a console.
    guard_streams()
    windowless_children()
    # High DPI Scaling for modern screens
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    # Determine App Root
    app_root = root_dir
    from orchestrator.Core.request_store import set_program
    set_program("gui")  # shown with this window's builds in the shared build state

    # 1. Load Config (User Preferences) from the effective config folder: LLM_FRAMEWORK_CONFIG_DIR, else the
    # installation's configs/ if this user may write there, else the per-user folder (C:\Program Files is
    # read-only for standard users). The framework started below uses the same folder.
    cfg_mgr = ConfigManager()

    # Before Qt or the framework start threads: SDK environment guard (orchestrator/llm/sdk_env.py).
    debug_http = "--debug-http" in sys.argv[1:]
    for warning in guard_sdk_environment(cfg_mgr.get("ai_allow_sdk_env_headers", False), debug_http):
        print(f"Warning: {warning}", file=sys.stderr)
    # The SDK logger levels follow the flag too; the framework's later setup_logging() keeps the choice.
    setup_logging(debug_http=debug_http)

    app = QApplication([arg for arg in sys.argv if arg != "--debug-http"])
    app.setApplicationName("LLM Cross-Compiler")
    from orchestrator.gui.dark_palette import use_dark_palette
    use_dark_palette(app)   # before the first window: the dialogs are readable on a light desktop too
    start_without_terminal(cfg_mgr, app)
    # Offline mode's locality rule never looks a name up or runs the tailscale command on the GUI thread
    # (utils/locality.py: the windows check addresses in a worker thread first).
    from orchestrator.utils.locality import mark_ui_thread
    mark_ui_thread()
    # A vault protected by a passphrase asks for it in a dialog (also when it opens in a worker thread).
    set_passphrase_prompt(PassphrasePrompt(app))

    language = cfg_mgr.get("language")
    # The schema default 'en' is always loaded, so a first run is detected by where the value came from.
    language_value = cfg_mgr.config_values.get("language")
    first_run = language_value is None or language_value.source.source_type == "default"

    # 2. First Run / Language Selection
    if first_run:
        # Initialize I18n with default English for the dialog
        get_i18n("en")
        
        dlg = LanguageSelectionDialog()
        if dlg.exec() == QDialog.DialogCode.Accepted:
            language = dlg.selected_lang
            if not save_language(cfg_mgr, language):
                print(f"Warning: Could not save language preference to {cfg_mgr.config_dir}", file=sys.stderr)
        else:
            # User cancelled setup
            sys.exit(0)
    
    # 3. Initialize Global Localization with selected language. After the first-run dialog the instance exists in
    # English already: the chosen language applies now (also to Qt's own buttons), not only after a restart.
    i18n = get_i18n(language)
    if getattr(i18n, "current_lang", language) != language:
        i18n.set_language(language)
    from orchestrator.gui.form_of_address import apply_saved_form
    apply_saved_form(cfg_mgr)   # German "du" (the default) or "Sie": File > Settings..., General

    # 4. Start Main GUI
    try:
        # MainOrchestrator usually initializes the full FrameworkManager internally
        # We pass app_root so it knows where it runs
        window = MainOrchestrator(app_root)
        window.show()
        
        sys.exit(app.exec())
    except Exception as e:
        # The main window could not be built: the crash dialog (logged, Open log folder, Copy details), then exit 1.
        from orchestrator.gui import crash_dialog
        crash_dialog.report_now(e, "the start of the main window")
        sys.exit(1)

if __name__ == "__main__":
    main()
