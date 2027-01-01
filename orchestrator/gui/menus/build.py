#!/usr/bin/env python3
"""
Menu wiring of the build chain of the GUI parity wave (W1': every action a person can start with the CLI is also
startable with the mouse):

  Build > Targets...        llm-cli targets list / targets validate   (orchestrator/gui/targets_window.py)
  Build > Build History...  llm-cli build status [--all] [REQUEST_ID] (orchestrator/gui/build_history_window.py)
  File > Settings...        llm-cli config show / config set / config repos / config local-network / config doorbell
                            (orchestrator/gui/settings_window.py; also the pages Ditto, Language model and Update)

The Build menu sits right after File; Settings... sits above File > Exit. Every window calls the same core function
as the CLI. CLI_PATHS names, for every command of this area, the QAction or button that starts it by mouse (its
objectName); tests/test_cli_gui_parity.py of the integrator checks that each exists in the main window.
"""

from typing import Dict, Optional

from PySide6.QtWidgets import QMenu

from orchestrator.gui.menus import place
from orchestrator.gui.plain import one_line, plain_box
from orchestrator.utils.localization import current_language, ui_text

# CLI command path -> objectName of the QAction or button that does it by mouse. Machine-only switches are in
# MACHINE_ONLY below.
CLI_PATHS: Dict[str, str] = {
    "targets list": "act_build_targets",
    "targets validate": "btn_builder_check_target",           # also Build > Targets... > Check target
    "targets boards": "act_build_targets",                    # Build > Targets... > Boards...
    "module create": "act_tools_module_wizard",               # Tools > Create Hardware Module...
    "module create --name": "act_tools_module_wizard",
    "module create --arch": "act_tools_module_wizard",
    "module create --sdk": "act_tools_module_wizard",
    "module create --probe": "act_tools_module_wizard",       # its intro page: import a probe file
    "module create --description": "act_tools_module_wizard",   # the hardware page
    "module create --base-image": "act_tools_module_wizard",    # the Docker page
    "module create --packages": "act_tools_module_wizard",      # the Docker page
    "module create --cpu-flags": "act_tools_module_wizard",     # the flags page
    "module create --cmake-flags": "act_tools_module_wizard",   # the flags page
    "module create --setup-commands": "act_tools_module_wizard",       # the flags page: build-time setup
    "module create --quantization-logic": "act_tools_module_wizard",   # the flags page: quantization logic
    "module create --knowledge-root": "act_tools_module_wizard",       # the last page: attach the crawled knowledge
    "module create --formats": "act_tools_module_wizard",              # the flags page: the output formats
    "module generate-ai": "act_tools_module_wizard",          # its intro page: the AI import (Ditto)
    "module generate-ai --provider": "act_tools_module_wizard",   # "for this analysis only" provider
    "module generate-ai --model": "act_tools_module_wizard",      # "for this analysis only" model
    "module create --edit": "act_tools_module_wizard",        # the last page: edit all files
    # the flags page's form per value of the output formats (gui/format_form.py) and Ditto's proposal of the values
    "module create --set": "act_tools_module_wizard",
    "module create --ask-values": "act_tools_module_wizard",
    "module fields": "act_tools_module_wizard",
    "module generate-ai --formats-out": "act_tools_module_wizard",
    "module propose-values": "act_tools_module_wizard",          # the flags page: Ditto: Propose the Values
    "module propose-values --provider": "act_tools_module_wizard",
    "module propose-values --model": "act_tools_module_wizard",
    "module propose-dependencies": "act_tools_module_wizard",    # the flags page: Ditto: Propose Dependencies
    "module propose-dependencies --provider": "act_tools_module_wizard",
    "module propose-dependencies --model": "act_tools_module_wizard",
    "module propose-dependencies --out": "act_tools_module_wizard",   # the field's YAML holds the same
    "module propose-values --out": "act_tools_module_wizard",    # the form's YAML (advanced) view holds the same
    # Build > Targets... > Edit Files...: the edit step for an existing target (its Apply a Diff... button)
    "module edit": "btn_targets_edit",
    "module edit --file": "btn_targets_edit",
    "module edit --apply": "btn_targets_edit",
    "module edit --patch": "btn_targets_edit",         # Add llama.cpp Patch... in the step
    "module edit --remove-patch": "btn_targets_edit",
    "module edit --fork": "btn_targets_edit",          # Take Over a Fork... in the step
    "module edit --fork-value": "btn_targets_edit",
    "module edit --variables": "btn_targets_edit",   # the step's variables, shown first
    "module edit --set": "btn_targets_edit",           # the step's form per value
    "module edit --ask-values": "btn_targets_edit",
    # the same step's box of the module's private values (gui/module_edit.py: Add, Change, Show, Remove)
    "module local list": "btn_targets_edit",
    "module local list --reveal": "btn_targets_edit",   # its Show the Value
    "module local set": "btn_targets_edit",             # its Add a Value... and Change the Value...
    "module local remove": "btn_targets_edit",          # its Remove the Value (asked first, No is the default)
    "module deps": "btn_targets_edit",                  # its box "Dependencies of this module" with Check
    "module create --dependencies": "act_tools_module_wizard",   # the flags page: the dependencies field
    "module delete": "btn_targets_delete",              # Build > Targets... > Delete Module... (asked first, No is the default)
    # Build > Targets... > Vendor Files...: the guided fetch of vendor files (gui/vendor_files_window.py)
    "vendor list": "btn_targets_vendor",
    "vendor fetch": "btn_targets_vendor",
    "vendor fetch --file": "btn_targets_vendor",   # its Add the File... after the licence
    "vendor add": "btn_targets_vendor",
    # the same step for a generated module that needs rework: the failed build's error and log above the files, a
    # waiting proposal applied, Propose a Repair from the Log, and after the save the question to build again
    "module repair": "btn_targets_edit",
    "module repair --propose": "btn_targets_edit",   # its button Propose a Repair from the Log
    "module repair --apply": "btn_targets_edit",     # its button Apply a Diff...
    "module repair --variables": "btn_targets_edit",   # the step's variables, shown first
    "module repair --file": "btn_targets_edit",
    "module repair --retry": "btn_targets_edit",
    "build start": "btn_builder_start",
    "build start --model": "combo_builder_model",
    "build start --revision": "combo_builder_model",          # typed as owner/name@commit (a model archive's label)
    "build start --target": "combo_builder_target",
    "build start --format": "combo_builder_format",
    "build start --board": "combo_builder_board",
    "build start --probe": "btn_deploy_scan",                 # the probe the tab imported or scanned last
    "build start --quantization": "combo_builder_quantization",
    "build start --output": "act_file_output_folder",         # and the save dialog after every finished build
    "build start --toolkit": "combo_builder_toolkit",        # shown for a format with more than one version
    "build start --optimization": "combo_builder_optimization",
    "build start --priority": "combo_builder_priority",
    "build start --follow": "panel_builder_progress",
    "build start --gpu": "chk_builder_gpu",
    "build start --imatrix": "chk_builder_imatrix",
    "build start --dataset": "combo_builder_dataset",
    # its entry "(no dataset of your own: the shipped text)", offered while default_calibration_dataset names a file
    "build start --no-dataset": "combo_builder_dataset",
    # the question about the module's CMake options outside the allowlist opens when Start Build is pressed
    "build start --module-flags": "btn_builder_start",
    "build start --remember-flags": "btn_builder_start",
    # the pre-flight check: the Builder's own button, and its question (Build anyway) when Start Build is pressed
    "build start --ignore-preflight": "btn_builder_start",
    "build start --preload": "btn_builder_start",       # offline: its dialog asks for the archive (PreloadDialog)
    # a recipe as a target template: the Community Hub's Build on an installed recipe fills the Builder, whose fields
    # stay the variables (the Community Hub, then the row's Build button)
    "build start --recipe": "act_knowledge_hub",
    "build preflight": "btn_builder_preflight",
    "build preflight --target": "combo_builder_target",
    "build preflight --format": "combo_builder_format",
    "build preflight --board": "combo_builder_board",
    "build preflight --probe": "btn_deploy_scan",
    "build preflight --gpu": "chk_builder_gpu",
    # the memory estimate of the model at the type: the Builder's line under the quantization (lbl_builder_memory_estimate)
    "build preflight --model": "combo_builder_model",
    "build preflight --quantization": "combo_builder_quantization",
    "build preflight --toolkit": "combo_builder_toolkit",
    "build preflight --tensor-type": "txt_builder_tensor_types",
    # the large models (DESIGN, the row "Large models"): the Builder's fields and its question before the start
    "build start --imatrix-file": "txt_builder_imatrix_file",
    "build start --tensor-type": "txt_builder_tensor_types",
    "build start --accept-resource-risk": "btn_builder_start",   # its question about this computer's disk and memory
    "build save": "btn_deploy_save",                          # Deployment tab > Save...
    "build save --to": "btn_deploy_save",                     # its folder dialog chooses the folder
    # Build > Build Dependencies...: the dependency cache of module CMake options (runtime/build/deps.py)
    "build deps list": "act_build_deps",
    "build deps fetch": "btn_build_deps_fetch",
    "build deps delete": "btn_build_deps_delete",
    # Build > F16 Intermediates...: the kept F16 intermediates of GGUF builds (Core/f16_cache.py)
    "build f16 list": "act_build_f16",
    "build f16 delete": "btn_f16_delete",
    "build status": "act_build_history",
    "build status --all": "act_build_history",
    # Build > Build History... > Continue or delete...: an interrupted build with finished stages kept
    "build interrupted list": "act_build_history",
    "build interrupted continue": "btn_history_interrupted",
    "build interrupted delete": "btn_history_interrupted",
    "build interrupted continue --ignore-preflight": "btn_history_interrupted",   # its Continue anyway question
    # Build > Build History... > Logs...: the kept logs of ended builds (Core/build_logs.py)
    "build logs list": "btn_history_logs",
    "build logs show": "btn_history_logs",                    # its Show Log, the whole log
    "build logs show --lines": "btn_history_logs",
    "build logs show --all": "btn_history_logs",
    "build logs delete": "btn_history_logs",                  # its Delete Selected..., Older..., All...
    "build logs delete --older-than": "btn_history_logs",
    "build logs delete --all-ended": "btn_history_logs",
    # the Builder's progress panel follows a build until its end record and says how it ended
    "build status --wait": "panel_builder_progress",
    # the Auto-Tuning tab (orchestrator/gui/tuning_tab.py): Plan, Start Tuning, the finished runs and their report
    "build tune start": "btn_tuning_start",
    "build tune start --model": "txt_tuning_model",
    "build tune start --target": "cmb_tuning_target",
    "build tune start --board": "cmb_tuning_board",
    "build tune start --probe": "btn_deploy_scan",            # the probe the Deployment tab imported or scanned last
    "build tune start --type": "txt_tuning_types",
    "build tune start --imatrix": "cmb_tuning_imatrix",
    "build tune start --chunks": "spin_tuning_chunks",
    "build tune start --candidate": "txt_tuning_recipes",
    "build tune start --yes": "btn_tuning_plan",              # the tab shows the plan first, Start Tuning starts it
    "build tune start --follow": "panel_builder_progress",    # the run is a build: the Builder's progress panel
    "build tune list": "lst_tuning_runs",
    "build tune show": "txt_tuning_report",
    "build tune build": "btn_tuning_build",
    "build tune build --type": "combo_builder_quantization",  # another measured type: chosen in the Builder
    "build tune build --follow": "panel_builder_progress",
    "config show": "act_file_settings",
    # File > Settings... > General: the framework mode (private or enterprise), the person's alone
    "config set": "act_file_settings",
    "config output-folder": "act_file_output_folder",
    "config repos": "act_file_settings",
    "config repos --add": "act_file_settings",
    "config repos --remove": "act_file_settings",
    # File > Settings... > Local network: what offline mode counts as local, and the person's opt-outs
    "config local-network": "act_file_settings",
    # File > Settings... > Build doorbell (orchestrator/gui/doorbell_settings.py)
    "config doorbell": "act_file_settings",
    "config doorbell --broker": "act_file_settings",
    "config doorbell --username": "act_file_settings",
    "config doorbell --prefix": "act_file_settings",
    "config doorbell --ca-file": "act_file_settings",
    "config doorbell --password": "act_file_settings",
    "config doorbell --test": "act_file_settings",
    "config local-network --add": "act_file_settings",
    "config local-network --remove": "act_file_settings",
    "config local-network --check": "act_file_settings",
}
# The objects of this area that live in a window, with the menu action that opens it (the parity test opens it).
WINDOW_OBJECTS: Dict[str, str] = {"btn_build_deps_fetch": "act_build_deps", "btn_build_deps_delete": "act_build_deps",
                                   "btn_f16_delete": "act_build_f16",
                                   "btn_history_interrupted": "act_build_history",
                                   "btn_history_logs": "act_build_history",
                                   "btn_targets_edit": "act_build_targets",
                                   "btn_targets_vendor": "act_build_targets",
                                   "btn_targets_delete": "act_build_targets"}
# The switches of this area that are for scripts only, with the reason (as the other menu modules list theirs; the
# hidden, deprecated build start --parallel is not offered at all).
MACHINE_ONLY: Dict[str, str] = {
    "targets list --format": "json or yaml output for scripts; Build > Targets... shows the same rows as a table",
    "config local-network --yes": "skips the question with the explanation, for scripts; the window always asks",
    "build preflight --json": "machine-readable output for scripts; the Builder's Pre-flight check shows the same lines",
    "build tune start --ctx": "the tab measures 512 tokens per chunk, llama-perplexity's own context; another one is "
                              "for comparisons by script",
    "build tune list --json": "machine-readable output for scripts; the Auto-Tuning tab lists the same runs",
    "build tune show --json": "the report as JSON for scripts; the Auto-Tuning tab shows the same report",
    "module fields --json": "the template's fields as JSON for scripts; the wizard's form shows the same fields",
    "module deps --in-image": "runs each check inside a named build image, for scripts and CI; the box checks on this "
                              "computer",
    "module local set --stdin": "reads the value from one line of standard input, for scripts; the box asks for it "
                                "hidden in a dialog of its own",
    "module local remove --yes": "removes all values of a target without asking, for scripts; the box asks before "
                                 "it removes one",
    "module propose-dependencies --json": "the proposal as JSON for scripts; the wizard's field holds each entry with a "
                                          "comment that names its source, confidence and reason",
    "module propose-values --json": "the proposal as JSON for scripts; the wizard's form shows each value beside "
                                    "its field",
    "vendor list --json": "machine-readable output for scripts; Vendor Files... shows the same rows as a table",
    # what an earlier version wrote into the installation folder (Core/install_migration.py)
    "config take-over": "the GUI asks the same question once at its first start after the change; the command "
                        "moves what was declined there",
    "config take-over --yes": "moves your own items without asking, for scripts; the GUI always asks",
    "config take-over --others": "the GUI asks about another account's items in a question of its own",
}


def install(window, menubar) -> None:
    """Adds the Build menu after File and File > Settings... above Exit; names the existing entries of this area."""
    lang = current_language()
    file_menu = place.menu_holding(menubar, getattr(window, "act_output_folder", None)) \
        or place.find_menu(menubar, place.MENU_FILE, (window.i18n.t("menu.file", "File"),))

    build_menu = QMenu(ui_text("bld.menu", lang), menubar)
    build_menu.setObjectName(place.MENU_BUILD)
    place.place_menu_after(menubar, file_menu, build_menu)
    window.menu_build = build_menu
    window.act_build_targets = place.new_action(window, "act_build_targets", ui_text("bld.menu.targets", lang),
                                                lambda: open_targets(window))
    window.act_build_history = place.new_action(window, "act_build_history", ui_text("bld.menu.history", lang),
                                                lambda: open_build_history(window))
    window.act_build_deps = place.new_action(window, "act_build_deps", ui_text("bld.menu.deps", lang),
                                             lambda: open_build_deps(window))
    build_menu.addAction(window.act_build_targets)
    build_menu.addAction(window.act_build_history)
    build_menu.addAction(window.act_build_deps)
    window.act_build_f16 = place.new_action(window, "act_build_f16", ui_text("bld.menu.f16", lang),
                                            lambda: open_build_f16(window))
    build_menu.addAction(window.act_build_f16)

    window.act_file_settings = place.new_action(window, "act_file_settings", ui_text("bld.menu.settings", lang),
                                                lambda: open_settings(window))
    if file_menu is not None:
        place.insert_before(file_menu, place.entry(file_menu, window.i18n.t("menu.exit", "Exit"), "act_file_exit"),
                            window.act_file_settings)

    place.name_entry(getattr(window, "act_output_folder", None), "act_file_output_folder")
    tools = place.find_menu(menubar, place.MENU_TOOLS, ("Tools",))
    place.name_entry(place.entry(tools, "Create Hardware Module...", "act_tools_module_wizard", menubar),
                     "act_tools_module_wizard")


def _refresh_target_lists(window) -> None:
    builder = getattr(window, "builder_tab", None)
    if builder is not None:
        builder._refresh_targets()
    deployment = getattr(window, "deployment_window", None)
    if deployment is not None:
        deployment.refresh_data()


def open_targets(window, select: Optional[str] = None):
    """Build > Targets...: every target and the check of one (BuildService.list_targets, TargetManager.validate)."""
    from orchestrator.gui.targets_window import open_targets_dialog
    builder = getattr(window, "builder_tab", None)
    if select is None and builder is not None:
        select = builder.target_combo.currentData()
    return open_targets_dialog(window, window.framework, select=select,
                               on_reload=lambda: _refresh_target_lists(window),
                               on_retry=builder.retry_build if builder is not None else None)


def open_build_history(window):
    """Build > Build History...: every build of every framework process and its details (build_history)."""
    from orchestrator.gui.build_history_window import BuildHistoryDialog
    builder = getattr(window, "builder_tab", None)

    def follow_continued(request_id: str) -> None:
        """A continued interrupted build shows its progress in the Builder tab, as a started build does."""
        if builder is None:
            return
        tabs = getattr(window, "tabs", None)
        if tabs is not None:
            tabs.setCurrentWidget(builder)
        builder.track_build(request_id)
    try:
        dialog = BuildHistoryDialog(window.framework, window, on_continued=follow_continued)
    except Exception as e:  # noqa: BLE001 - e.g. no cache folder; plain text (SEC-M2)
        plain_box(window, "critical", ui_text("bld.history.title"), one_line(e))
        return None
    dialog.exec()
    return dialog


def open_build_deps(window):
    """Build > Build Dependencies...: the dependency cache (runtime/build/deps.py), as `build deps list|fetch|delete`."""
    from orchestrator.gui.build_deps_window import BuildDependenciesDialog
    try:
        dialog = BuildDependenciesDialog(window.framework, window)
    except Exception as e:  # noqa: BLE001 - e.g. no cache folder; plain text (SEC-M2)
        plain_box(window, "critical", ui_text("bld.deps.title"), one_line(e))
        return None
    dialog.exec()
    return dialog


def open_build_f16(window):
    """Build > F16 Intermediates...: the kept F16 intermediates (Core/f16_cache.py), as `build f16 list|delete`."""
    from orchestrator.gui.f16_window import F16IntermediatesDialog
    try:
        dialog = F16IntermediatesDialog(window.framework, window)
    except Exception as e:  # noqa: BLE001 - e.g. no cache folder; plain text (SEC-M2)
        plain_box(window, "critical", ui_text("bld.f16.title"), one_line(e))
        return None
    dialog.exec()
    return dialog


def open_settings(window, page: Optional[str] = None, section: Optional[str] = None,
                  provider: Optional[str] = None):
    """File > Settings...: the one settings window (orchestrator/gui/settings_window.py), at `page` and `section`
    when given (the old entries open their page this way), with `provider` selected on Language model > Sign-in. It
    is modal and freed when it closes; after a change of the language or the form of address it opens again at the
    same page in the new texts. The main window's settings_closed() runs afterwards (the chat reads Ditto's access
    again)."""
    from PySide6.QtCore import Qt
    from orchestrator.Core.config_manager import take_saved_settings
    from orchestrator.gui.settings_window import SettingsDialog
    # what the CLI or an MCP server saved meanwhile is shown, not this process's older copy
    take_saved_settings(getattr(getattr(window, "framework", None), "config", None))
    notice, dialog = "", None
    while True:
        try:
            dialog = SettingsDialog(window.framework, window,
                                    choose_output_folder=getattr(window, "_choose_output_folder", None),
                                    page=page, section=section, notice=notice)
            if provider:
                dialog.select_provider(provider)
        except Exception as e:  # noqa: BLE001 - plain text (SEC-M2)
            plain_box(window, "critical", ui_text("bld.settings.title"), one_line(e))
            return None
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()
        if not dialog.reopen:
            break
        page, section, notice = dialog.reopen
        provider = None
    closed = getattr(window, "settings_closed", None)
    if callable(closed):
        closed()
    return dialog


__all__ = ["CLI_PATHS", "MACHINE_ONLY", "WINDOW_OBJECTS", "install", "open_build_deps", "open_build_f16",
           "open_build_history", "open_settings",
           "open_targets"]
