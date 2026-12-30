#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Community Hub

Browses the community zoo (the signed index plus installed packs) with a trust column and filters, installs a
pack after showing its summary, and "Build" fills the Builder from an installed recipe. CommunityExportDialog
makes a scrubbed pack signed with your key and hands it to a pull request. Nothing is uploaded from here and no
repository token is ever asked for.

Every `llm-cli zoo` action has its mouse path here (DESIGN W1'), each calling the same core function as the CLI:
Details... (zoo show: CommunityManager.details), Import file... with a passphrase or the key files of the only senders
to accept (zoo install --file --passphrase / --from: prepare_install_file), Check installed packs (zoo verify:
verify_installed), Check a pack file... (zoo verify FILE: verify_file), Export... (zoo export target|recipe|knowledge
with --id, --topic/--target, --to, --passphrase, --out: export_pack), Sort loose knowledge... (knowledge loose and
knowledge sort: loose_knowledge, prepare_sort; a loose knowledge file is never imported until it is sorted into a topic
or target folder, DESIGN round 23 item 1) and My public keys... (zoo keys: UserKeys.export_public). Downloads,
checks, exports and the keys run off the GUI thread; passphrases are never stored or shown.

The second tab, Maintainer (gui/community_maintainer.py), holds the maintainer's actions on the community repository
(`llmcf zoo maintainer key|review|revoke`): create the index signing key, review and publish contributions, revoke a
published pack.
"""

from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtGui import Qt as QtText
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
    QWidget
)

from orchestrator.gui.plain import button_text, error_text, lines_text, one_line, plain_box, plain_label, plain_tooltip
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language, said_of, say

PACK_FILTER = "filter.pack"   # the text's key

TRUST_COLORS = {"verified": "#4CAF50", "community": "#2196F3", "local": "#FF9800", "revoked": "#F44336"}


def _community(window: Any) -> Any:
    """The window's community manager (DESIGN round 140). Every action checks for it on the status line before it
    starts, so the steps after that check, a worker's among them, read it here; a missing one is a fault then."""
    manager = window.comm_manager
    if manager is None:
        raise RuntimeError(say("hub.no_manager"))
    return manager


class _Task(QThread):
    """Runs one call off the GUI thread (downloads, checks, gh)."""
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs

    def run(self):
        try:
            self.done.emit(self.fn(*self.args, **self.kwargs))
        except Exception as e:   # a disk that cannot hold a download in the person's language
            from orchestrator.Core.disk_plan import person_reason
            self.failed.emit(person_reason(e))


class CommunityHubWindow(QMainWindow):
    installed = Signal(str)  # kind of a pack that was just installed

    def __init__(self, framework_manager, parent=None, on_build_recipe: Optional[Callable] = None):
        super().__init__(parent)
        self.framework_manager = framework_manager
        self.comm_manager = getattr(framework_manager, 'community_manager', None)
        self.on_build_recipe = on_build_recipe
        self.lang = current_language()
        self.all_items = []
        self.shown_items = []   # the table's rows, in order
        self._details_for = ""
        self._install_note = ""   # what the last install did; kept in the status line after the list is read again
        self._tasks = set()
        self.setWindowTitle(ui_text("menu.open_hub"))
        self.resize(1000, 600)
        self._init_ui()
        self.refresh_list()

    def _init_ui(self):
        # Two tabs: the packs (everyone) and the maintainer's actions on the community repository (Maintainer).
        self.tabs = QTabWidget()
        self.tabs.setObjectName("tab_zoo")
        self.setCentralWidget(self.tabs)
        central = QWidget()
        self.tabs.addTab(central, ui_text("zoo.maint.tab.packs", self.lang))
        layout = QVBoxLayout(central)
        intro = QLabel(ui_text("hub.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        hbox = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(ui_text("hub.search"))
        self.search_edit.textChanged.connect(self.filter_list)
        hbox.addWidget(self.search_edit, 1)
        self.kind_filter = QComboBox()
        self.kind_filter.setAccessibleName(ui_text("hub.filter.kind"))
        for value in ("", "target", "recipe", "knowledge"):
            self.kind_filter.addItem(ui_text(f"hub.kind.{value or 'all'}"), value)
        self.kind_filter.currentIndexChanged.connect(self.filter_list)
        hbox.addWidget(self.kind_filter)
        self.trust_filter = QComboBox()
        self.trust_filter.setAccessibleName(ui_text("hub.filter.trust"))
        for value in ("", "verified", "community", "local", "revoked"):
            self.trust_filter.addItem(ui_text(f"hub.trust.{value or 'any'}"), value)
        self.trust_filter.currentIndexChanged.connect(self.filter_list)
        hbox.addWidget(self.trust_filter)
        self.refresh_btn = QPushButton(ui_text("zoo.refresh"))   # the next step hub.refresh names this label
        self.refresh_btn.clicked.connect(lambda: self.refresh_list(refresh=True))
        hbox.addWidget(self.refresh_btn)
        self.import_btn = QPushButton(ui_text("main.hub.import"))
        self.import_btn.setToolTip(plain_tooltip(ui_text("hub.import.tip")))
        self.import_btn.clicked.connect(self.import_file)
        hbox.addWidget(self.import_btn)
        layout.addLayout(hbox)
        # The object names CLI_PATHS uses (orchestrator/gui/menus/knowledge.py).
        for widget, name in ((self.kind_filter, "cmb_zoo_kind"), (self.trust_filter, "cmb_zoo_trust"),
                             (self.refresh_btn, "btn_zoo_refresh"), (self.import_btn, "btn_zoo_import")):
            widget.setObjectName(name)

        actions = QHBoxLayout()
        self.details_btn = self._action_button("zoo.details", self.show_details, "btn_zoo_details")
        self.verify_btn = self._action_button("zoo.verify_installed", self.verify_installed,
                                              "btn_zoo_verify_installed")
        self.verify_file_btn = self._action_button("zoo.verify_file", self.verify_file, "btn_zoo_verify_file")
        self.export_btn = self._action_button("zoo.export", self.export_pack, "btn_zoo_export")
        self.sort_btn = self._action_button("zoo.sort", self.sort_loose, "btn_zoo_sort")
        self.keys_btn = self._action_button("zoo.keys", self.show_keys, "btn_zoo_keys")
        self.uninstall_btn = self._action_button("zoo.uninstall", self.uninstall_selected, "btn_zoo_uninstall")
        for button in (self.details_btn, self.verify_btn, self.verify_file_btn, self.export_btn, self.sort_btn,
                       self.uninstall_btn):
            actions.addWidget(button)
        actions.addStretch()
        actions.addWidget(self.keys_btn)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 7)
        self.table.setObjectName("tbl_zoo_packs")
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.cellDoubleClicked.connect(lambda _row, _column: self.show_details())
        self.table.setHorizontalHeaderLabels(
            [ui_text(f"hub.col.{c}") for c in ("name", "kind", "version", "trust", "author", "status", "action")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet("QTableWidget { background-color: #1e1e1e; color: #eee; gridline-color: #333; } "
                                 "QHeaderView::section { background-color: #333; color: white; }")
        layout.addWidget(self.table)
        self.status_label = QLabel(ui_text("status.ready"))
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)  # errors quote pack contents
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        from orchestrator.gui.community_maintainer import MaintainerPanel
        self.maintainer_panel = MaintainerPanel(self.framework_manager, self, self.lang)
        self.tabs.addTab(self.maintainer_panel, ui_text("zoo.maint.tab", self.lang))

    def _action_button(self, key: str, slot, name: str) -> QPushButton:
        button = QPushButton(button_text(ui_text(key, self.lang)))
        button.setObjectName(name)
        button.setToolTip(plain_tooltip(ui_text(f"{key}.tip", self.lang)))
        button.clicked.connect(lambda _checked=False: slot())
        return button

    def _run(self, fn, on_done, *args, **kwargs) -> _Task:
        # Finished threads are dropped here, never from their own finished signal (that runs in the thread).
        self._tasks = {t for t in self._tasks if not t.isFinished()}
        task = _Task(fn, *args, **kwargs)
        task.done.connect(on_done)
        task.failed.connect(self.on_error)
        self._tasks.add(task)
        task.start()
        return task

    def closeEvent(self, event):
        for task in self._tasks:
            task.wait(30000)
        self.maintainer_panel.shutdown()
        super().closeEvent(event)

    def refresh_list(self, refresh: bool = False):
        if not self.comm_manager:
            self.status_label.setText(ui_text("hub.no_manager"))
            return
        self.status_label.setText(ui_text("hub.loading"))
        self._run(self._load, self.on_load_finished, refresh)

    def _load(self, refresh: bool):
        return _community(self).listing(refresh)

    def on_load_finished(self, result):
        self.all_items, note = result
        self.filter_list()
        self.status_label.setText("\n".join(t for t in (self._install_note, in_language(note, self.lang)) if t))
        self._install_note = ""

    def on_error(self, err):
        self.status_label.setText(ui_text("hub.error", reason=err))
        QMessageBox.warning(self, "Community Hub", QtText.convertFromPlainText(str(err)))  # quotes pack names

    def filter_list(self, *_):
        text = self.search_edit.text().lower()
        kind, trust = self.kind_filter.currentData(), self.trust_filter.currentData()
        self.populate_table([i for i in self.all_items if (not kind or i.kind == kind)
                             and (not trust or i.trust.value == trust)
                             and text in f"{i.title} {i.id} {i.author}".lower()])

    def populate_table(self, items):
        self.table.setRowCount(0)
        self.shown_items = list(items)
        for item in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            name = QTableWidgetItem(item.title)
            # The description comes from the index or the pack: plain text, never rendered as HTML.
            name.setToolTip(QtText.convertFromPlainText(item.description or item.id,
                                                        Qt.WhiteSpaceMode.WhiteSpaceNormal))
            trust = QTableWidgetItem(ui_text(f"hub.trust.{item.trust.value}"))
            trust.setForeground(QColor(TRUST_COLORS.get(item.trust.value, "#eee")))
            status = (ui_text("hub.status.revoked", reason=item.revoked) if item.revoked else
                      ui_text("hub.status.installed", version=item.installed_version) if item.installed_version
                      else ui_text("hub.status.available"))
            for column, cell in enumerate((name, QTableWidgetItem(ui_text(f"hub.one.{item.kind}")),
                                           QTableWidgetItem(item.version), trust,
                                           QTableWidgetItem(item.author), QTableWidgetItem(status))):
                self.table.setItem(row, column, cell)
            btn = QPushButton()
            if item.revoked:
                btn.setText(ui_text("hub.revoked"))
                btn.setEnabled(False)
            elif item.kind == "recipe" and item.path is not None:
                btn.setText(ui_text("hub.build"))
                btn.setToolTip(ui_text("hub.build.tip"))
                btn.clicked.connect(lambda checked=False, it=item: self.build_recipe(it))
            elif item.installed_version:
                btn.setText(ui_text("hub.installed"))
                btn.setEnabled(False)
            else:
                btn.setText(ui_text("hub.install"))
                btn.clicked.connect(lambda checked=False, it=item: self.install_item(it))
            btn.setAccessibleName(f"{btn.text()} {ui_text(f'hub.one.{item.kind}')} {item.id}")
            self.table.setCellWidget(row, 6, btn)

    def install_item(self, item):
        self.status_label.setText(ui_text("hub.downloading", kind=item.kind, id=item.id))
        self._run(_community(self).prepare_install, self.confirm_install, item.kind, item.id)

    def selected_item(self):
        row = self.table.currentRow()
        return self.shown_items[row] if 0 <= row < len(self.shown_items) else None

    def show_details(self):
        """Details... (or a double click on a row): CommunityManager.details for the selected pack, the facts of
        `llm-cli zoo show ID --kind KIND`, in a worker thread (it reads the cached index and the installed folder)."""
        item = self.selected_item()
        if item is None:
            self.status_label.setText(ui_text("zoo.choose_first", self.lang))
            return
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        self._details_for = item.id
        self.status_label.setText(ui_text("zoo.details.loading", self.lang, kind=item.kind, id=item.id))
        self._run(self.comm_manager.details, self._show_details, item.id, item.kind)

    def _set_actions_enabled(self, enabled: bool) -> None:
        """The hub's buttons and the pack table, off while an uninstall runs (no second action on the same packs)."""
        for widget in (self.details_btn, self.verify_btn, self.verify_file_btn, self.export_btn, self.sort_btn,
                       self.keys_btn, self.uninstall_btn, self.refresh_btn, self.import_btn, self.table):
            widget.setEnabled(enabled)

    def uninstall_selected(self):
        """Uninstall...: the selected installed pack's exact list (CommunityManager.uninstall_plan: its folder, its
        import notes, the excerpts only it holds) in the deletion dialog, "No" by default, to the trash or for good;
        then CommunityManager.uninstall, the same as `llm-cli zoo uninstall ID --kind KIND`, in a worker thread (it
        removes excerpts from the knowledge base and moves folders: seconds), with the hub's buttons off until the
        result is back on the GUI thread."""
        from orchestrator.Core.community_pack import PackError
        from orchestrator.gui.deletion_dialog import ask_deletion
        item = self.selected_item()
        if item is None:
            self.status_label.setText(ui_text("zoo.choose_first", self.lang))
            return
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        if not item.installed_version:
            self.status_label.setText(ui_text("zoo.uninstall.not_installed", self.lang, id=item.id))
            return
        try:
            plan = self.comm_manager.uninstall_plan(item.kind, item.id)
        except PackError as e:
            self.on_error(error_text(e))
            return
        accepted = ask_deletion(self, plan, title=ui_text("zoo.uninstall.title", self.lang, kind=item.kind,
                                                          id=item.id), lang=self.lang)
        if accepted is None:
            return
        audit = getattr(getattr(self.framework_manager, "tool_registry", None), "audit", None)
        self._set_actions_enabled(False)
        self.status_label.setText(ui_text("zoo.uninstall.running", self.lang, kind=item.kind, id=item.id))
        self._tasks = {t for t in self._tasks if not t.isFinished()}
        task = _Task(self._uninstall, item, accepted, audit)
        task.done.connect(lambda outcome, it=item, acc=accepted: self._uninstalled(it, acc, outcome))
        task.failed.connect(self._uninstall_failed)
        self._tasks.add(task)
        task.start()

    def _uninstall(self, item, accepted, audit):
        """The worker's part of Uninstall...: ("done", result), ("changed", None) when the list no longer matches
        what is on disk, or ("failed", reason)."""
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.trash import Trash
        try:
            trash = Trash.for_framework(self.framework_manager) if accepted.mode == "trash" else None
            return "done", _community(self).uninstall(item.kind, item.id, accepted, trash=trash, audit=audit)
        except PlanChanged:
            return "changed", None
        except (PermissionError, RuntimeError) as e:
            return "failed", error_text(e)

    def _uninstall_failed(self, error: str) -> None:
        self._set_actions_enabled(True)
        self.on_error(ui_text("deletion.failed", self.lang, reason=one_line(error)))

    def _uninstalled(self, item, accepted, outcome) -> None:
        """On the GUI thread: the buttons on again, then what became of each entry."""
        self._set_actions_enabled(True)
        state, value = outcome
        if state == "changed":
            self.on_error(ui_text("deletion.changed", self.lang))
            self.refresh_list()
            return
        if state == "failed":
            self.on_error(ui_text("deletion.failed", self.lang, reason=one_line(value)))
            return
        result = value
        self.status_label.setText(ui_text("status.ready"))
        done = "deletion.done.trash" if accepted.mode == "trash" else "deletion.done.permanent"
        lines = [ui_text(done, self.lang, name=one_line(n)) for n in result.done]
        from orchestrator.Core.deletion import kept_lines
        lines += [one_line(line) for line in kept_lines(result, self.lang)]   # with every path that stayed
        self.refresh_list()
        plain_box(self, "warning" if result.failed else "information",
                  ui_text("zoo.uninstall.title", self.lang, kind=item.kind, id=item.id), "\n".join(lines))
        if item.kind == "target" and getattr(self.framework_manager, "target_manager", None):
            self.framework_manager.target_manager.initialize()
        self.installed.emit(item.kind)

    def _show_details(self, found):
        if not found:
            self.status_label.setText(ui_text("zoo.details.none", self.lang, id=self._details_for))
            return
        from orchestrator.gui.community_dialogs import PackDetailsDialog
        self.status_label.setText(ui_text("status.ready"))
        PackDetailsDialog(found, self, self.lang).exec()

    def import_file(self):
        """Import file...: the pack file, its passphrase (a password field; never stored or shown) and the key files of
        the only senders to accept, then prepare_install_file in a worker thread and the summary with "No" as the
        default (`llm-cli zoo install --file FILE [--passphrase] [--from KEYFILE...]`)."""
        from orchestrator.gui.community_dialogs import ImportPackDialog, key_file_problem
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        dialog = ImportPackDialog(self, self.lang)
        if not dialog.exec():
            return
        path, passphrase, key_files = dialog.take()
        senders = None
        if key_files:   # the CLI's --from: Ed25519 keys of the senders, read the same way (read_public_key_files)
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            from orchestrator.Core.community_pack import KeyFileError, PackError, read_public_key_files
            try:
                senders = read_public_key_files(key_files, Ed25519PublicKey)
            except KeyFileError as e:
                self.on_error(key_file_problem(e, self.lang))
                return
            except (PackError, OSError) as e:
                self.on_error(error_text(e))
                return
        self.status_label.setText(ui_text("zoo.import.checking", self.lang, name=path.name))
        self._run(self._prepare_file, self.confirm_install, path, [passphrase] if passphrase else [], senders)

    def _prepare_file(self, path: Path, secret: list, senders):
        """In the worker: prepare_install_file with the passphrase, which is dropped right after the call."""
        passphrase = secret.pop() if secret else None
        return _community(self).prepare_install_file(path, passphrase=passphrase, trusted_senders=senders)

    def verify_installed(self):
        """Check installed packs: CommunityManager.verify_installed (`llm-cli zoo verify`) in a worker thread; every
        installed pack with its problems (revoked, changed since it was installed, licence files). Nothing changes."""
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        self.status_label.setText(ui_text("zoo.verify.checking", self.lang))
        self._run(self.comm_manager.verify_installed, self._show_verified)

    def _show_verified(self, results):
        from orchestrator.gui.community_dialogs import VerifyResultsDialog
        bad = sum(1 for *_, problems in results if problems)
        self.status_label.setText(ui_text("zoo.verify.summary", self.lang, n=len(results), bad=bad) if results
                                  else ui_text("zoo.verify.none", self.lang))
        VerifyResultsDialog(results, self, self.lang).exec()

    def verify_file(self):
        """Check a pack file...: CommunityManager.verify_file (`llm-cli zoo verify FILE`: format, hashes, validators,
        privacy scrub) before installing or sharing it, in a worker thread. Nothing is installed."""
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        path, _ = QFileDialog.getOpenFileName(self, ui_text("zoo.verify_file.choose", self.lang), "",
                                              ui_text(PACK_FILTER, self.lang))
        if not path:
            return
        self.status_label.setText(ui_text("zoo.verify_file.checking", self.lang, name=Path(path).name))
        self._run(self._verify_file, self._show_file_verified, Path(path))

    def _verify_file(self, path: Path):
        return _community(self).verify_file(path)

    def _show_file_verified(self, result):
        manifest, problems = result
        values = dict(kind=manifest.kind, id=one_line(manifest.id), version=manifest.version)
        if problems:
            text = ui_text("zoo.verify_file.bad", self.lang, problems="\n".join(f"- {one_line(p, self.lang)}"
                                                                                        for p in problems),
                           **values)
        else:
            text = ui_text("zoo.verify_file.ok", self.lang, **values)
        self.status_label.setText(text.splitlines()[0])
        plain_box(self, "warning" if problems else "information", ui_text("zoo.verify_file.choose", self.lang), text)

    def export_pack(self):
        """Export...: what to export (a target folder, a finished build's build_info.json or the knowledge base), then
        CommunityExportDialog (author, licence, pack id, encryption, folder): `llm-cli zoo export KIND SOURCE`."""
        from orchestrator.gui.community_dialogs import ExportSourceDialog
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        blocks = self.comm_manager.exportable_blocks() if hasattr(self.comm_manager, "exportable_blocks") else ()
        dialog = ExportSourceDialog(self.comm_manager.exportable_targets(), self._build_start(), self, self.lang,
                                    blocks=blocks)
        if not dialog.exec():
            return
        kind, source = dialog.values()
        CommunityExportDialog(self.framework_manager, kind, source, self).exec()

    def sort_loose(self):
        """Sort loose knowledge...: the loose knowledge files and the topic or target for one (SortKnowledgeDialog),
        then CommunityManager.prepare_sort in a worker thread and the summary with "No" as the default; "Yes" moves it
        into its folder and imports it (`llm-cli knowledge loose`, `llm-cli knowledge sort NAME --topic|--target`)."""
        from orchestrator.gui.community_dialogs import SortKnowledgeDialog
        if not self.comm_manager:
            self.on_error(ui_text("hub.no_manager", self.lang))
            return
        dialog = SortKnowledgeDialog(self.comm_manager.loose_knowledge(), self.comm_manager.knowledge_topics(),
                                     self.comm_manager.exportable_targets(), self, self.lang)
        if not dialog.exec():
            return
        name, topic, target = dialog.values()
        self.status_label.setText(ui_text("zoo.sort.checking", self.lang, name=one_line(name)))
        self._run(self.comm_manager.prepare_sort, self.confirm_install, name, topic=topic, target=target)

    def _build_start(self) -> str:
        """Where the build_info.json chooser opens: the output folder, as the Builder's export does."""
        config = getattr(self.framework_manager, "config", None)
        start = config.get("output_dir", "output") if config is not None and hasattr(config, "get") else ""
        resolve = getattr(self.framework_manager, "resolve_path", None)
        return str(resolve(start)) if callable(resolve) and start else str(start or "")

    def show_keys(self):
        """My public keys...: UserKeys.export_public (`llm-cli zoo keys`) in a worker thread (the secrets store may
        take a moment), then the keys with Copy and Save... The private keys are never shown."""
        self.status_label.setText(ui_text("zoo.keys.loading", self.lang))
        self._run(self._public_keys, self._show_keys)

    def _public_keys(self) -> str:
        from orchestrator.Core.person_keys import user_keys
        return user_keys(getattr(self.framework_manager, "secrets_manager", None)).export_public()

    def _show_keys(self, text: str):
        from orchestrator.gui.community_dialogs import PublicKeysDialog
        self.status_label.setText(ui_text("status.ready"))
        PublicKeysDialog(text, self, self.lang).exec()

    def confirm_install(self, prepared):
        from orchestrator.Core.community_manager import TrustLevel
        local = prepared.trust == TrustLevel.LOCAL
        title = (ui_text("zoo.sort.title", self.lang) if getattr(prepared, "loose_file", None) is not None
                 else ui_text("hub.install.title"))
        box = QMessageBox(QMessageBox.Icon.Warning if local else QMessageBox.Icon.Question, title,
                          lines_text(prepared.lines(), self.lang),
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        # The summary quotes the pack (author, notes): as HTML it could hide the trust level and the warning.
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setDefaultButton(QMessageBox.StandardButton.No)  # deny by default
        if box.exec() != QMessageBox.StandardButton.Yes:
            _community(self).discard(prepared)
            self.status_label.setText(ui_text("hub.not_installed"))
            return
        # In the background like the download and the checks: a knowledge pack is imported into the knowledge base
        # here (a snapshot first, then every page), which takes minutes. A failure arrives in on_error.
        self.status_label.setText(ui_text("zoo.install.installing", self.lang, kind=prepared.manifest.kind,
                                          id=one_line(prepared.manifest.id)))
        self._run(self._finish_install, self._installed, prepared)

    def _finish_install(self, prepared):
        """In the worker: CommunityManager.finish_install (`llm-cli zoo install` after the person's "Yes")."""
        return prepared, _community(self).finish_install(prepared)

    def _installed(self, result):
        prepared, dest = result
        tm = getattr(self.framework_manager, "target_manager", None)
        if prepared.manifest.kind == "target" and tm is not None:
            tm.initialize()
        # a knowledge pack, a sorted loose file or a target pack's knowledge snapshot reached the knowledge base
        imports = getattr(prepared, "imports_knowledge", prepared.manifest.kind == "knowledge")
        problem = getattr(self.comm_manager, "last_sync_problem", "") if imports else ""
        lines = [ui_text("zoo.sort.done", self.lang, name=one_line(getattr(prepared, "loose_label", "")),
                         folder=str(dest))
                 if getattr(prepared, "loose_file", None) is not None else
                 ui_text("packs.installed_in", self.lang, kind=prepared.manifest.kind,
                         id=one_line(prepared.manifest.id), folder=dest)]
        snapshot = getattr(self.comm_manager, "last_sync_snapshot", None) if imports else None
        if snapshot and not problem:   # N13, as `llm-cli zoo install` says it: saved first, so it can be undone
            lines.append(ui_text("zoo.install.snapshot", self.lang, name=one_line(snapshot)))
        # Only the snapshot that did not fit is a question of disk space (below); any other reason the pack waits is
        # said here, as `llm-cli zoo install` says it
        no_room = bool(problem) and getattr(self.comm_manager, "last_sync_no_room", True)
        if problem and not no_room:
            lines.append(ui_text("zoo.install.waiting", self.lang, why=one_line(problem, self.lang)))
        self._install_note = "\n".join(lines)
        self.status_label.setText(self._install_note)
        if prepared.manifest.kind == "target" and tm is not None:   # `llm-cli targets validate` on it, shown
            from orchestrator.gui.targets_window import show_target_check
            show_target_check(self, self.framework_manager, Path(dest).name, lang=self.lang,
                              intro=ui_text("bld.check.after_install", self.lang))
        if no_room:  # installed, but not imported: the snapshot taken first did not fit (N13)
            from orchestrator.gui.knowledge_snapshots_window import offer_snapshot_list
            offer_snapshot_list(self, self.framework_manager, in_language(problem, self.lang))
        self.installed.emit(prepared.manifest.kind)
        self.refresh_list()

    def build_recipe(self, item):
        """Build on an installed recipe: read through BuildService.installed_recipe, the one path that builds a
        recipe, so a recipe the community index revoked after the list was shown (or one that cannot be read) is
        refused now, not only by the button the list disabled. The Builder is filled in; its Start Build checks the
        recipe again (BuildService.start_recipe)."""
        from orchestrator.Core.build_service import BuildService, BuildServiceError
        framework = self.framework_manager
        service = getattr(framework, "build_service", None) or BuildService(framework)
        try:
            recipe, _provenance = service.installed_recipe(item.id)
        except BuildServiceError as e:
            self.on_error(error_text(e))
            return
        if self.on_build_recipe is None:
            self.on_error(ui_text("hub.no_builder"))
            return
        self.on_build_recipe(recipe)
        self.status_label.setText(ui_text("hub.recipe_filled", id=recipe.id))




class CommunityExportDialog(QDialog):
    """Export for community: a scrubbed pack signed with your key, a summary of what the privacy scrub changed,
    then (only when you click it) a pull request through the GitHub CLI or the browser. The same export as `llm-cli zoo
    export KIND SOURCE` (CommunityManager.export_pack): a knowledge pack takes its pack id (--id); private sharing
    encrypts the pack to the age keys in key files (--to) or with a passphrase (--passphrase, typed twice, never stored
    or shown); the folder can be chosen (--out). An encrypted pack is for private sharing and is never submitted."""

    ENCRYPT = ("none", "keys", "passphrase")

    def __init__(self, framework_manager, kind: str, source: Optional[str], parent=None):
        super().__init__(parent)
        self.framework_manager, self.kind, self.source = framework_manager, kind, source
        self.comm_manager = getattr(framework_manager, "community_manager", None)
        self.lang = current_language()
        self.export_result = None
        self._task = None
        self._export_task = None
        self.recipient_files: list = []
        self.out_dir: Optional[Path] = getattr(self.comm_manager, "contributions_dir", None)
        self.setObjectName("dlg_zoo_export")
        self.setWindowTitle(ui_text(f"hub.export.title.{kind}"))
        self.resize(780, 600)
        layout = QVBoxLayout(self)
        note = QLabel(ui_text("hub.export.note"))
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.author_edit = QLineEdit()
        self.author_edit.setObjectName("edt_zoo_export_author")
        self.author_edit.setPlaceholderText(ui_text("hub.export.author.hint"))
        form.addRow(ui_text("hub.export.author"), self.author_edit)
        self.license_combo = QComboBox()
        self.license_combo.setObjectName("cmb_zoo_export_license")
        self.license_combo.setEditable(True)
        # Knowledge holds other people's pages: NOASSERTION, as `llm-cli zoo export knowledge` defaults to.
        self.license_combo.addItems((["NOASSERTION"] if kind == "knowledge" else [])
                                    + ["MIT", "Apache-2.0", "CC-BY-4.0", "CC0-1.0"])
        form.addRow(ui_text("hub.export.licence"), self.license_combo)
        self.model_license_edit = QLineEdit("unknown")
        if kind == "recipe":
            form.addRow(ui_text("hub.export.model_licence"), self.model_license_edit)
        self.id_edit = QLineEdit()
        self.id_edit.setObjectName("edt_zoo_export_id")
        self.id_edit.setPlaceholderText(self._t("zoo.export.id.hint"))
        self.scope = None   # a knowledge pack's topic or target (DESIGN round 23 item 1: --topic / --target)
        if kind == "knowledge":
            form.addRow(plain_label(self._t("zoo.export.id"), wrap=False), self.id_edit)
            from orchestrator.gui.community_dialogs import ScopeChooser
            cm = self.comm_manager
            self.scope = ScopeChooser(self, self.lang, cm.knowledge_topics() if cm else [],
                                      cm.exportable_targets() if cm else [], "zoo_export")
            form.addRow(plain_label(self._t("knowledge.scope"), wrap=False), self.scope.scope)
            form.addRow(plain_label(self._t("knowledge.scope.name"), wrap=False), self.scope.name)
        self.encrypt_combo = QComboBox()
        self.encrypt_combo.setObjectName("cmb_zoo_export_encrypt")
        for mode in self.ENCRYPT:
            self.encrypt_combo.addItem(self._t(f"zoo.export.encrypt.{mode}"), mode)
        self.encrypt_combo.currentIndexChanged.connect(lambda _index: self._encryption_changed())
        form.addRow(plain_label(self._t("zoo.export.encrypt"), wrap=False), self.encrypt_combo)
        keys_row = QHBoxLayout()
        self.recipients_label = plain_label(self._t("zoo.export.recipients.none"))
        keys_row.addWidget(self.recipients_label, 1)
        self.recipients_btn = QPushButton(button_text(self._t("zoo.export.recipients.choose")))
        self.recipients_btn.setObjectName("btn_zoo_export_recipients")
        self.recipients_btn.clicked.connect(self.choose_recipients)
        keys_row.addWidget(self.recipients_btn)
        form.addRow(plain_label(self._t("zoo.export.recipients"), wrap=False), keys_row)
        self.passphrase_edit = QLineEdit()
        self.passphrase_edit.setObjectName("edt_zoo_export_passphrase")
        self.passphrase_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(plain_label(self._t("zoo.export.passphrase"), wrap=False), self.passphrase_edit)
        self.passphrase2_edit = QLineEdit()
        self.passphrase2_edit.setObjectName("edt_zoo_export_passphrase2")
        self.passphrase2_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(plain_label(self._t("zoo.export.passphrase2"), wrap=False), self.passphrase2_edit)
        folder_row = QHBoxLayout()
        self.folder_label = plain_label(str(self.out_dir or ""))
        folder_row.addWidget(self.folder_label, 1)
        self.choose_folder_btn = QPushButton(button_text(self._t("zoo.export.folder.choose")))
        self.choose_folder_btn.setObjectName("btn_zoo_export_folder")
        self.choose_folder_btn.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.choose_folder_btn)
        form.addRow(plain_label(self._t("zoo.export.folder"), wrap=False), folder_row)
        # The CLI's --accept-proposals: a target, recipe or block with data private to this computer stops the export
        # with a proposed replacement for each place; this takes them all (Core/community_manager.PackReviewNeeded)
        self.accept_check = QCheckBox(self._t("zoo.export.accept"))
        self.accept_check.setObjectName("chk_zoo_export_accept")
        self.accept_check.setToolTip(plain_tooltip(self._t("zoo.export.accept.tip")))
        form.addRow(self.accept_check)
        layout.addLayout(form)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet("font-family: Consolas, Monospace;")
        layout.addWidget(self.output, 1)
        buttons = QHBoxLayout()
        self.create_btn = QPushButton(ui_text("hub.export.create"))
        self.create_btn.setObjectName("btn_zoo_export_create")
        self.create_btn.clicked.connect(self.create_pack)
        self.pr_btn = QPushButton(ui_text("hub.export.pr"))
        self.pr_btn.setObjectName("btn_zoo_export_pr")
        self.pr_btn.setEnabled(False)
        self.pr_btn.clicked.connect(self.submit)
        self.folder_btn = QPushButton(ui_text("hub.export.folder"))
        self.folder_btn.setObjectName("btn_zoo_export_show_folder")
        self.folder_btn.setEnabled(False)
        self.folder_btn.clicked.connect(self.show_folder)
        close_btn = QPushButton(ui_text("hub.close"))
        close_btn.clicked.connect(self.reject)
        for b in (self.create_btn, self.pr_btn, self.folder_btn):
            buttons.addWidget(b)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
        self._encryption_changed()

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _encryption_changed(self) -> None:
        mode = self.encrypt_combo.currentData()
        self.recipients_btn.setEnabled(mode == "keys")
        for edit in (self.passphrase_edit, self.passphrase2_edit):
            edit.setEnabled(mode == "passphrase")
            if mode != "passphrase":
                edit.clear()

    def choose_recipients(self) -> None:
        from orchestrator.gui.community_dialogs import KEY_FILE_FILTER
        files, _ = QFileDialog.getOpenFileNames(self, self._t("zoo.keyfile.choose"), "",
                                                self._t(KEY_FILE_FILTER))
        if files:
            self.recipient_files = list(files)
            self.recipients_label.setText("\n".join(self.recipient_files))

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, self._t("zoo.export.folder.title"), str(self.out_dir or ""))
        if folder:
            self.out_dir = Path(folder)
            self.folder_label.setText(folder)

    def _warn(self, text: str) -> None:
        plain_box(self, "warning", ui_text("hub.export"), text)

    def create_pack(self):
        """CommunityManager.export_pack with the same arguments as `llm-cli zoo export`, in a worker thread (a
        knowledge pack reads the whole knowledge base); the passphrase leaves the fields at once and is dropped right
        after the call."""
        author = self.author_edit.text().strip()
        if not author:
            self._warn(ui_text("hub.export.no_author"))
            return
        if self.comm_manager is None:
            self.output.setPlainText(ui_text("hub.no_manager"))
            return
        topic, target = self.scope.values() if self.scope is not None else (None, None)
        if self.scope is not None and not (topic or target):
            self._warn(self._t("knowledge.scope.missing"))
            return
        mode = self.encrypt_combo.currentData()
        recipients, secret = [], []
        if mode == "keys":   # the CLI's --to: the age recipients in the key files (read_public_key_files)
            if not self.recipient_files:
                self._warn(self._t("zoo.export.no_recipients"))
                return
            import pyrage

            from orchestrator.Core.community_pack import KeyFileError, PackError, read_public_key_files
            from orchestrator.gui.community_dialogs import key_file_problem
            try:
                recipients = read_public_key_files(self.recipient_files, pyrage.x25519.Recipient)
            except KeyFileError as e:
                self._warn(key_file_problem(e, self.lang))
                return
            except (PackError, OSError) as e:
                self._warn(error_text(e))
                return
        elif mode == "passphrase":   # the CLI's --passphrase, asked twice
            first, second = self.passphrase_edit.text(), self.passphrase2_edit.text()
            self.passphrase_edit.clear()
            self.passphrase2_edit.clear()
            if not first:
                self._warn(self._t("zoo.export.passphrase_empty"))
                return
            if first != second:
                self._warn(self._t("zoo.export.passphrase_differs"))
                return
            secret = [first]
        arguments = dict(author=author, license=self.license_combo.currentText().strip() or None,
                         pack_id=(self.id_edit.text().strip() or None) if self.kind == "knowledge" else None,
                         model_license=self.model_license_edit.text().strip() or "unknown", recipients=recipients,
                         out_dir=self.out_dir, accept_proposals=self.accept_check.isChecked())
        if self.kind == "knowledge":
            arguments.update(topic=topic, target=target)
        self.create_btn.setEnabled(False)
        self.pr_btn.setEnabled(False)
        self.output.setPlainText(self._t("zoo.export.creating"))
        self._export_task = _Task(self._export, arguments, secret)
        self._export_task.done.connect(self._created)
        self._export_task.failed.connect(self._not_created)
        self._export_task.start()

    def _export(self, arguments: dict, secret: list):
        passphrase = secret.pop() if secret else None
        from orchestrator.Core.community_manager import PackReviewNeeded
        try:
            return _community(self).export_pack(self.kind, self.source, passphrase=passphrase, **arguments)
        except PackReviewNeeded as e:   # the person reads this: the places with the originals and the proposals
            raise ValueError(ui_text("hub.export.where", self.lang, reason=said_of(e),
                                     places=lines_text(e.places(), self.lang))) from None

    def _created(self, result):
        self.export_result = result
        text = lines_text(result.lines(), self.lang) + ui_text("hub.export.review")
        if result.encrypted:
            text += "\n" + self._t("zoo.export.encrypted_no_pr")
        self.output.setPlainText(text)
        self.create_btn.setEnabled(True)
        self.pr_btn.setEnabled(not result.encrypted)   # encrypted packs are for private sharing only
        self.folder_btn.setEnabled(True)

    def _not_created(self, error: str):
        self.output.setPlainText(ui_text("hub.export.failed", reason=error))
        self.create_btn.setEnabled(True)

    def submit(self):
        """Open pull request: after the summary, the question of `llm-cli zoo export --pr` ("No" is the default):
        publishing is a release of its own. Then submit_contribution in a worker thread."""
        from orchestrator.Core.community_manager import submit_contribution
        from orchestrator.gui.plain import ask
        if self.export_result is None or self.export_result.encrypted:
            self.output.appendPlainText("\n" + self._t("zoo.export.encrypted_no_pr"))
            return
        if not ask(self, self._t("zoo.export.submit.title"), self._t("zoo.export.submit.ask")):
            self.output.appendPlainText("\n" + self._t("zoo.export.submit.no", path=str(self.export_result.path)))
            return
        config = getattr(self.framework_manager, "config", None)
        repo = config.get("community_repo", "") if config is not None else ""
        self.pr_btn.setEnabled(False)
        self.output.appendPlainText(ui_text("hub.export.submitting"))
        self._task = _Task(submit_contribution, self.export_result.path, repo, self.kind)
        self._task.done.connect(self._submitted)
        self._task.failed.connect(self._not_submitted)
        self._task.start()

    def _submitted(self, message: str):
        self.output.appendPlainText(in_language(message, self.lang))
        self.pr_btn.setEnabled(True)

    def _not_submitted(self, error: str):
        self.output.appendPlainText(ui_text("hub.export.not_submitted", reason=error))
        self.pr_btn.setEnabled(True)

    def done(self, result):
        for edit in (self.passphrase_edit, self.passphrase2_edit):   # a typed passphrase never stays in the window
            edit.clear()
        for task in (self._task, self._export_task):
            if task is not None:
                task.wait(30000)
        super().done(result)

    def show_folder(self):
        if self.export_result is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.export_result.path.parent)))
