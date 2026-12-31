#!/usr/bin/env python3
"""
The Boards menu of the main window (W1' of 2026-10-16: every action of `llmcf deploy devices` and `llmcf device` also
by mouse).

Boards > Boards and Devices... (act_boards_devices) opens one window for every board (orchestrator/gui/
boards_window.py): the stored and the trusted boards in one table, with Add a trusted board..., Edit address or
key..., Remove trust..., Settings..., Runtime plan, Status, Build runtime..., Deploy runtime..., Verify..., Remove older runtime packages...,
Remove older builds on the board... and Check this board (Mojo). Boards > Board bundle... (act_boards_bundle) opens
the board bundle window (orchestrator/gui/bundle_window.py: `llmcf bundle` by mouse), Boards > Board harness...
(act_boards_harness) the person's harness run (orchestrator/gui/harness_window.py: `llmcf bundle harness` by mouse). The
menu sits after the Build
menu (after File while there is none). The window and the board modules load when the entry is first used (lazy loading, RG1).

CLI_PATHS names, for each `llmcf` command path of this area, the object that does it by mouse; WINDOW_OBJECTS names,
for an object that lives in a window, the menu action that opens that window. MACHINE_ONLY lists the switches of this
area that are for scripts only, with the reason (the integrator lists them once).
"""

from typing import Dict

from orchestrator.gui.menus import place
from orchestrator.utils.localization import ui_text

MENU_NAME = place.MENU_BOARDS
ACTION_NAME = "act_boards_devices"
BUNDLE_ACTION = "act_boards_bundle"
HARNESS_ACTION = "act_boards_harness"
# `llmcf bundle harness ...` by mouse: the objects of the Board harness window (gui/harness_window.py)
HARNESS_PATHS: Dict[str, str] = {
    "bundle harness take-in": "btn_harness_take_in",
    **{f"bundle harness take-in {o}": "btn_harness_take_in"
       for o in ("--kind", "--installer", "--ref", "--pin", "--title", "--dry-run-arg", "--assume-yes",
                 "--exit-code", "--image-partition",
                 "--image-path")},
    "bundle harness dry-run": "btn_harness_dry_run",
    "bundle harness dry-run --component": "cmb_harness_bundle",
    "bundle harness run": "btn_harness_run",
    "bundle harness run --component": "cmb_harness_bundle",
    "bundle harness run --assume-yes": "chk_harness_assume_yes",
    "bundle harness run --skip-dry-run": "chk_harness_skip_dry",
    "bundle harness attach": "btn_harness_attach",               # the run chosen in lst_harness_runs
    "bundle harness attach --component": "cmb_harness_bundle",
    "bundle harness answer": "btn_harness_send",                 # the answer field, then Send
    "bundle harness answer --component": "cmb_harness_bundle",
    "bundle harness answer --hidden": "chk_harness_hidden",
    "bundle harness stop": "btn_harness_stop",
    "bundle harness stop --component": "cmb_harness_bundle",
    "bundle harness report": "btn_harness_report",               # without a run: the list of runs in the window
    "bundle harness report --component": "cmb_harness_bundle",
}
# `llmcf bundle ...` by mouse: the objects of the Board bundle window (gui/bundle_window.py)
BUNDLE_PATHS: Dict[str, str] = {
    "bundle plan": "btn_bundle_plan",
    "bundle plan --preset": "cmb_bundle_preset",
    "bundle plan --block": "lst_bundle_blocks",
    "bundle plan --set": "tbl_bundle_vars",
    "bundle plan --file": "tbl_bundle_files",
    "bundle plan --online": "tbl_bundle_files",
    "bundle plan --sha256": "tbl_bundle_files",
    "bundle plan --size": "tbl_bundle_files",
    "bundle plan --licence": "tbl_bundle_files",
    "bundle plan --unprivileged-only": "chk_bundle_unprivileged",
    # a block's licence terms: Build... shows them in full and asks before anything of the block is built
    "bundle plan --accept-terms": "btn_bundle_build",
    "bundle build --accept-terms": "btn_bundle_build",
    "bundle plan --without-measurement": "chk_bundle_unmeasured",
    "bundle build --without-measurement": "chk_bundle_unmeasured",
    # the person's yes to a bundle the board's memory does not hold (a warning then), never an AI's
    "bundle plan --accept-memory-risk": "chk_bundle_memory_risk",
    "bundle build --accept-memory-risk": "chk_bundle_memory_risk",
    # the engines all together or in turn: the person's choice (checked: in turn), never an AI's
    "bundle plan --engines": "chk_bundle_in_turn",
    "bundle build --engines": "chk_bundle_in_turn",
    "bundle build": "btn_bundle_build",
    "bundle build --preset": "cmb_bundle_preset",
    "bundle build --block": "lst_bundle_blocks",
    "bundle build --set": "tbl_bundle_vars",
    "bundle build --file": "tbl_bundle_files",
    "bundle build --online": "tbl_bundle_files",
    "bundle build --sha256": "tbl_bundle_files",
    "bundle build --size": "tbl_bundle_files",
    "bundle build --licence": "tbl_bundle_files",
    "bundle build --unprivileged-only": "chk_bundle_unprivileged",
    "bundle list": "tbl_bundle_store",
    "bundle deploy": "btn_bundle_deploy",
    "bundle deploy --dry-run": "btn_bundle_dry_run",
    "bundle status": "btn_bundle_status",
    "bundle status --bench": "btn_bundle_gateway_bench",
    "bundle uninstall": "btn_bundle_uninstall",
    "bundle rollback": "btn_bundle_rollback",
    "bundle rollback --root": "btn_bundle_root_rollback",     # llmcf-install's last run, after its own question
    "bundle prepare-root": "btn_bundle_prepare_root",           # the board's root readiness, after its plan and a yes
    "bundle prepare-root --remove": "btn_bundle_unprepare_root",  # its exact files, then a separate yes
    # the Deploy... window asks the root actions' own question after the apply; its No stops before them
    "bundle deploy --skip-root": "btn_bundle_deploy",
    "bundle delete": "btn_bundle_delete",
    "bundle block list": "lst_bundle_blocks",
    "bundle block new": "btn_bundle_block_new",
    "bundle block new --kind": "btn_bundle_block_new",
    "bundle block new --title": "btn_bundle_block_new",
    "bundle block new --summary": "btn_bundle_block_new",
    "bundle block new --from": "btn_bundle_block_new",
    # a block proposed from a model: the review dialog with the reasons, saved as an own block by the person
    "bundle block propose": "btn_bundle_block_propose",
    "bundle block propose --hf": "btn_bundle_block_propose",
    "bundle block propose --revision": "btn_bundle_block_propose",
    "bundle block propose --from-folder": "btn_bundle_block_propose",
    "bundle block propose --task": "btn_bundle_block_propose",
    "bundle block propose --id": "btn_bundle_block_propose",
    "bundle block propose --write": "btn_bundle_block_propose",
}

CLI_PATHS: Dict[str, str] = {
    "deploy devices": ACTION_NAME,
    "deploy devices list": ACTION_NAME,              # the table: label, address, user, key, paired, since, last
    "deploy devices add": "btn_boards_add",
    "deploy devices add --user": "btn_boards_add",
    "deploy devices add --port": "btn_boards_add",
    "deploy devices add --label": "btn_boards_add",
    "deploy devices pair-code": "btn_boards_pair_code",   # the boards found, the code typed by the person
    "deploy devices pair-code --wait": "btn_boards_pair_code",
    "deploy devices remove": "btn_boards_remove_trust",
    # Q5: host name or IP address, port and the host key (pasted, or read from the board with the dialog's check box)
    "deploy devices edit": "btn_boards_edit",
    "deploy devices edit --host": "btn_boards_edit",
    "deploy devices edit --port": "btn_boards_edit",
    "deploy devices edit --key": "btn_boards_edit",
    "deploy devices edit --read-key": "btn_boards_edit",
    # round 25 Q4: the framework's own OpenSSH settings (the file shown whole, a board's block set or imported)
    "deploy ssh-config": "btn_boards_ssh",
    "deploy ssh-config show": "btn_boards_ssh",
    "deploy ssh-config edit": "btn_boards_ssh",
    "deploy ssh-config edit --line": "btn_boards_ssh",
    "deploy ssh-config import": "btn_boards_ssh",            # its dialog's Import from ~/.ssh/config
    "device": ACTION_NAME,
    "device list": ACTION_NAME,                      # the table: system, deploy settings, deployed runtime
    "device settings": "btn_boards_settings",
    "device settings --install": "btn_boards_settings",
    "device settings --user": "btn_boards_settings",
    "device settings --port": "btn_boards_settings",
    "device settings --model": "btn_boards_settings",
    "device settings --kv-cache": "btn_boards_settings",
    "device settings --clock-from-pc": "btn_boards_settings",
    "device settings --server-account": "btn_boards_settings",
    "device settings --device-groups": "btn_boards_settings",
    "device clock": "btn_boards_clock",
    "device clock --set": "btn_boards_clock",
    # llmcf's own accounts there (Accounts...: the state, the password shown and changed)
    "device accounts": "btn_boards_accounts",
    "device accounts show": "btn_boards_accounts",
    "device accounts show --read": "btn_boards_accounts",
    "device accounts password": "btn_boards_accounts",
    "device accounts change-password": "btn_boards_accounts",
    "device accounts change-password --own": "btn_boards_accounts",
    "device accounts remove": "btn_boards_accounts",
    "device accounts remove --user": "btn_boards_accounts",
    # the board's SSH server (SSH server...: which one is used, the switch, the other one)
    "device ssh": "btn_boards_ssh_server",
    "device ssh show": "btn_boards_ssh_server",
    "device ssh switch": "btn_boards_ssh_server",
    "device ssh switch --to": "btn_boards_ssh_server",
    "device ssh switch --user": "btn_boards_ssh_server",
    "device ssh use": "btn_boards_ssh_server",
    # the board's system packages (Board packages...: the state, Install..., the board preload's Write and Take in)
    "device package": "btn_boards_packages",
    "device package show": "btn_boards_packages",
    "device package show --bundle": "btn_boards_packages",
    "device package show --read": "btn_boards_packages",
    "device package install": "btn_boards_packages",
    "device package install --bundle": "btn_boards_packages",
    "device package install --yes": "btn_boards_packages",
    "device package preload": "btn_boards_packages",
    "device package preload write": "btn_boards_packages",
    "device package preload write --bundle": "btn_boards_packages",
    "device package preload write --out": "btn_boards_packages",
    "device package preload write --distribution": "btn_boards_packages",
    "device package preload write --release": "btn_boards_packages",
    "device package preload write --arch": "btn_boards_packages",
    "device package preload write --archive": "btn_boards_packages",
    "device package preload take": "btn_boards_packages",
    "device package preload take --bundle": "btn_boards_packages",
    "device package preload take --on-board": "btn_boards_packages",
    "device runtime": ACTION_NAME,
    "device runtime plan": "btn_boards_plan",
    "device runtime build": "btn_boards_build",
    "device runtime build --jobs": "btn_boards_build",
    "device runtime build --mirror": "btn_boards_build",
    "device runtime prune": "btn_boards_prune",
    "device runtime prune --on-device": "btn_boards_prune_board",
    "device runtime deploy": "btn_boards_deploy",
    "device runtime deploy --user": "btn_boards_deploy",
    "device runtime deploy --password": "btn_boards_deploy",
    "device runtime deploy --bench-model": "btn_boards_deploy",
    "device runtime deploy --allow-untrusted-model": "btn_boards_deploy",
    "device runtime deploy --server-account": "btn_boards_deploy",
    "device runtime deploy --device-groups": "btn_boards_deploy",
    "device runtime verify": "btn_boards_verify",
    "device runtime verify --user": "btn_boards_verify",
    "device runtime verify --bench-model": "btn_boards_verify",
    "device runtime verify --allow-untrusted-model": "btn_boards_verify",
    "device runtime status": "btn_boards_status",
}
# Objects that live in the Boards window, and the menu action that opens it. The window's Check this board (Mojo)
# (btn_boards_check) does what `llmcf mojo --oracle --board NAME` does for the selected board; the Mojo menu module
# names its own objects for that path.
WINDOW_OBJECTS: Dict[str, str] = {name: ACTION_NAME for name in set(CLI_PATHS.values()) if name != ACTION_NAME}
WINDOW_OBJECTS["btn_boards_check"] = ACTION_NAME
WINDOW_OBJECTS.update({name: BUNDLE_ACTION for name in set(BUNDLE_PATHS.values())})
WINDOW_OBJECTS.update({name: HARNESS_ACTION for name in set(HARNESS_PATHS.values())})
CLI_PATHS.update(BUNDLE_PATHS)
CLI_PATHS.update(HARNESS_PATHS)
MACHINE_ONLY: Dict[str, str] = {
    "deploy devices list --json": "machine-readable output; the window shows the same rows",
    "device list --json": "machine-readable output; the window shows the same rows",
    "device runtime plan --json": "machine-readable output; Runtime plan shows the plan",
    "device runtime status --json": "machine-readable output; Status shows the same facts",
    "device runtime build --yes": "script switch: the window asks the source question instead",
    "device settings --confirm-sudo": "script switch: the window asks the sudo question instead",
    "device clock --yes": "script switch: the window asks before it sets the clock",
    "device runtime deploy --password-stdin": "script switch: the window asks for the password each time",
    "bundle plan --json": "machine-readable output; Plan shows the same plan in the window",
    "bundle list --json": "machine-readable output; the window lists the same stored bundles",
    "bundle block list --json": "machine-readable output; the window lists the same blocks",
    "bundle block propose --json": "machine-readable output; Propose from model... shows the same proposal",
    "bundle build --allow-own": "script switch: the window asks before an own unsigned block is used",
    "bundle harness report --json": "machine-readable output; Report shows the same report in the window",
}
BUILD_MENU_TITLES = ("Build", "Bauen")


def _after(menubar):
    """The menu the Boards menu follows: the Build menu, else the first menu (File)."""
    build = place.find_menu(menubar, place.MENU_BUILD, BUILD_MENU_TITLES)
    if build is not None:
        return build
    menus = place.menus(menubar)
    return menus[0] if menus else None


def install(window, menubar) -> None:
    """Adds the Boards menu with Boards and Devices... (window.act_boards_devices); finds an existing Boards menu by
    its object name."""
    menu = place.find_menu(menubar, MENU_NAME)
    if menu is None:
        from PySide6.QtWidgets import QMenu
        menu = QMenu(ui_text("boards.menu"), menubar)
        menu.setObjectName(MENU_NAME)
        place.place_menu_after(menubar, _after(menubar), menu)
    action = place.new_action(window, ACTION_NAME, ui_text("boards.menu.devices"), lambda: open_boards_window(window))
    menu.addAction(action)
    bundle = place.new_action(window, BUNDLE_ACTION, ui_text("boards.menu.bundle"), lambda: open_bundle_window(window))
    menu.addAction(bundle)
    harness = place.new_action(window, HARNESS_ACTION, ui_text("boards.menu.harness"),
                               lambda: open_harness_window(window))
    menu.addAction(harness)
    window.menu_boards = menu
    window.act_boards_devices = action
    window.act_boards_bundle = bundle
    window.act_boards_harness = harness


def open_boards_window(window):
    """Shows the Boards window of the main window (fresh data each time it opens)."""
    from orchestrator.gui.boards_window import open_boards
    return open_boards(window)


def open_bundle_window(window):
    """Shows the Board bundle window of the main window (fresh data each time it opens)."""
    from orchestrator.gui.bundle_window import open_bundle
    return open_bundle(window)


def open_harness_window(window):
    """Shows the Board harness window of the main window (fresh data each time it opens)."""
    from orchestrator.gui.harness_window import open_harness
    return open_harness(window)


__all__ = ["ACTION_NAME", "BUNDLE_ACTION", "CLI_PATHS", "HARNESS_ACTION", "MACHINE_ONLY", "MENU_NAME", "WINDOW_OBJECTS", "install",
           "open_boards_window", "open_bundle_window", "open_harness_window"]
