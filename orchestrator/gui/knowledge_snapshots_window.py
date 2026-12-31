#!/usr/bin/env python3
"""
The knowledge base's snapshots as the person sees them (Tools > Knowledge Snapshots...).

Every snapshot with its name, when it was taken, its size, what it is and its full path, each with a check box;
nothing is ticked. There is no limit and the framework deletes no snapshot by itself (DESIGN round 6; round
5 f). The person frees space in two ways:

- [Delete ticked...] opens the deletion dialog with exactly the ticked snapshots (full path, file name, size, what
  it is; "No" is the default; the trash or for good) and deletes them only after the person's yes;
- [Export ticked...] copies them to a folder the person picks (this computer, a USB stick, a network share), checks
  every copy by sha256 and changes nothing here.

The window also shows what the snapshots use against the free space of their disk, and beforehand whether the next
snapshot fits (knowledge_snapshots.snapshot_disk, the same words as `llm-cli knowledge snapshots`): when it does not,
a Deep Ingest, a restore and a pack import are refused until there is room. When a snapshot taken before a change does
not fit (eighth round, answer 2), `offer_snapshot_list` says so and opens this window on the person's "Open"; nothing
is ticked and nothing is deleted by itself.

It also says where the knowledge base is stored (DESIGN RG5), in every state (migration.storage_status, the same
status as `llm-cli knowledge storage`): in Qdrant Edge, converted from the storage of earlier versions on first use,
whose old folder is kept until the person deletes it here ([Delete the old storage...] opens the deletion dialog with
that folder's full path and size; "No" is the default); still in the old storage (not converted yet, no Qdrant Edge
for this computer, or its conversion failed, with the reason); on a Qdrant server; or in Qdrant Edge that cannot be
loaded. [Convert now] (not tried yet) or [Try the conversion again] (after a failure) converts it now on the condition
of `llm-cli knowledge storage convert` (RAGManager.convert_storage; DESIGN W1': the CLI is never the person's only
way), in a worker thread that reports through the one WorkerRelay, since a large knowledge base takes minutes.

And it names the store the person chose (DESIGN, The knowledge base's storage: the store, the person's choice):
Qdrant Edge or the Markdown vault, with the last change of store (store_switch.summary_of). [Change store...] looks at
both stores in a worker thread, shows the plan (what is taken over, whether the embedding model is fetched, how the
vault searches) and, on the person's yes, takes everything over and checks it (store_switch.switch, the same as `llm-cli
knowledge storage switch STORE`). [Delete the store not in use...] opens the deletion dialog with the store left
behind ("No" is the default), as `llm-cli knowledge storage delete-unused`.

Once the person's data moved into the store service llmcf-store (store_service/switch_over.py, DESIGN round 155), the
window lists, deletes (into the service's own trash) and exports the snapshots there through the service, shows the
service's disk, and changes the store there (ServiceKnowledge.store_plan and store_switch); the old storage of the
person's own folder is not converted and no store not in use is deleted any more. The old copy in the person's own
folder stays until they delete it: [Delete the old copy...] opens its deletion plan (store_service/move_flow.py, DESIGN
round 156; "No" is the default), as `llm-cli knowledge storage delete-old`. The snapshots still in the person's own
folder (kept at the move) are listed below the service's, each with a check box: [Move ticked into llmcf-store...]
moves them one by one as the person chooses (gui/knowledge_move_dialog.py, as `llm-cli knowledge snapshots
move-old`), [Delete ticked old snapshots...] deletes them with their deletion plan (as `llm-cli knowledge snapshots
delete-old`).

Before the move, where it is offered (move_flow.why_not), [Move into llmcf-store...] opens the move's window
(gui/knowledge_move_dialog.py, as `llm-cli knowledge move`).

Every text is plain text.
"""

import threading
from pathlib import Path
from typing import Any, List, Optional

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QFileDialog, QHeaderView, QLabel,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from orchestrator.Core.deletion import size_text as _size_text
from orchestrator.Core.knowledge_snapshots import (delete_snapshots, export_snapshots, list_snapshots, snapshot_folder,
                                                   snapshot_plan)
from orchestrator.gui.plain import error_text
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language

COLUMNS = ("snapshots.col.name", "snapshots.col.taken", "snapshots.col.size", "snapshots.col.what",
           "snapshots.col.path")


def _in_service(rag: Any) -> bool:
    from orchestrator.store_service.switch_over import in_service
    return in_service(rag)


def _plain(text: str) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class KnowledgeSnapshotsDialog(QDialog):
    """Lists the snapshots in `state_dir`/knowledge_snapshots. `framework`: for deleting (its trash and audit log);
    without it the window lists and exports only."""

    def __init__(self, state_dir, parent=None, framework: Any = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.framework = framework
        self.lang = lang or current_language()
        self.setWindowTitle(self._t("snapshots.title"))
        self.resize(1000, 420)
        self.folder = snapshot_folder(state_dir)
        self.state_dir = Path(state_dir)
        layout = QVBoxLayout(self)
        self.intro = _plain("")
        layout.addWidget(self.intro)
        self.disk = _plain("")
        self.disk.setObjectName("lbl_knowledge_snapshots_disk")
        layout.addWidget(self.disk)
        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setHorizontalHeaderLabels([self._t(c) for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.old_intro = _plain("")
        layout.addWidget(self.old_intro)
        self.old_table = QTableWidget(0, len(COLUMNS), self)   # after the move: the snapshots still in own folder
        self.old_table.setObjectName("tbl_knowledge_snapshots_old")
        self.old_table.setHorizontalHeaderLabels([self._t(c) for c in COLUMNS])
        self.old_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.old_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.old_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.old_table)
        self.note = _plain(self._t("snapshots.note"))
        layout.addWidget(self.note)
        self.storage = _plain("")
        self.storage.setObjectName("lbl_knowledge_storage")
        layout.addWidget(self.storage)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        self.btn_delete = QPushButton(self._t("snapshots.delete").replace("&", "&&"), self)
        self.btn_export = QPushButton(self._t("snapshots.export").replace("&", "&&"), self)
        self.open_folder = QPushButton(self._t("snapshots.open").replace("&", "&&"), self)
        self.btn_old = QPushButton(self._t("storage.old.delete").replace("&", "&&"), self)
        self.btn_convert = QPushButton(self._t("storage.convert").replace("&", "&&"), self)
        self.btn_clear = QPushButton(self._t("knowledge.clear").replace("&", "&&"), self)
        self.btn_switch = QPushButton(self._t("store.switch").replace("&", "&&"), self)
        self.btn_unused = QPushButton(self._t("store.unused.delete").replace("&", "&&"), self)
        self.btn_move = QPushButton(self._t("move.button").replace("&", "&&"), self)
        self.btn_old_move = QPushButton(self._t("old.snapshots.move").replace("&", "&&"), self)
        self.btn_old_snapshots = QPushButton(self._t("old.snapshots.delete").replace("&", "&&"), self)
        for button, slot, name in ((self.btn_move, self._move, "btn_knowledge_move"),
                                   (self.btn_old_move, self._move_old_snapshots, "btn_knowledge_snapshots_move_old"),
                                   (self.btn_old_snapshots, self._delete_old_snapshots,
                                    "btn_knowledge_snapshots_delete_old"),
                                   (self.btn_delete, self._delete, "btn_knowledge_snapshots_delete"),
                                   (self.btn_export, self._export, "btn_knowledge_snapshots_export"),
                                   (self.open_folder, self._open_folder, "btn_knowledge_snapshots_open"),
                                   (self.btn_old, self._delete_old_store, "btn_knowledge_storage_delete_old"),
                                   (self.btn_convert, self._convert, "btn_knowledge_storage_convert"),
                                   (self.btn_clear, self._clear, "btn_knowledge_clear"),
                                   (self.btn_switch, self._switch, "btn_knowledge_storage_switch"),
                                   (self.btn_unused, self._delete_unused_store,
                                    "btn_knowledge_storage_delete_unused")):
            button.setObjectName(name)   # menus/knowledge.py names them in CLI_PATHS
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            buttons.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.snapshots = []
        self.old_snapshots: List[Any] = []   # after the move: the snapshots still in the person's own folder
        self.snapshot_disk = None   # the last disk line's facts (knowledge_snapshots.SnapshotDisk)
        self.storage_status = None  # the last storage line's facts (migration.StorageStatus)
        self._convert_token: Optional[object] = None  # the running conversion's (one at a time)
        self._store_token: Optional[object] = None    # the running look at the stores or change of store
        from orchestrator.gui.worker_relay import worker_relay
        worker_relay().done.connect(self._converted, Qt.ConnectionType.QueuedConnection)
        worker_relay().done.connect(self._store_done, Qt.ConnectionType.QueuedConnection)
        self.reload()

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _service(self) -> Any:
        """The knowledge base in llmcf-store when the person's data moved there, else None (switch_over)."""
        if self.framework is None:
            return None
        from orchestrator.store_service.switch_over import service_knowledge
        return service_knowledge(self.framework)

    def _size(self, n: int) -> str:
        """A size in the window's language (the one formatter, utils/sizes through Core/deletion.size_text)."""
        return _size_text(n, self.lang)

    def reload(self) -> None:
        service, problem = self._service(), ""
        folder = self.folder
        if service is not None:
            from orchestrator.rag.errors import KnowledgeBaseError
            try:
                self.snapshots = service.snapshot_files()
            except KnowledgeBaseError as e:
                self.snapshots, problem = [], error_text(e)
            folder = self._service_folder()
        else:
            self.snapshots = list_snapshots(self.folder)
        total = sum(s.size_bytes for s in self.snapshots)
        intro = self._t("snapshots.intro", n=len(self.snapshots), size=self._size(total), folder=str(folder))
        if problem:
            from orchestrator.gui.plain import one_line
            intro += "\n" + self._t("store.service.problem", reason=one_line(problem))
        self.intro.setText(intro)
        self.disk.setText("" if problem else self._disk_line(total, service))
        self.table.setRowCount(len(self.snapshots))
        for row, snap in enumerate(self.snapshots):
            for column, value in enumerate((snap.name, snap.taken, self._size(snap.size_bytes),
                                            in_language(snap.what, self.lang),
                                            str(snap.path))):
                cell = QTableWidgetItem(value)   # plain text, never rich text
                if column == 0:
                    cell.setFlags(cell.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    cell.setCheckState(Qt.CheckState.Unchecked)   # nothing is preselected
                self.table.setItem(row, column, cell)
        has = bool(self.snapshots)
        self.btn_delete.setEnabled(has and self.framework is not None)
        self.btn_export.setEnabled(has)
        self.open_folder.setEnabled(Path(folder).is_dir())
        self._old_snapshots(service is not None)
        self._storage_line()

    def _old_snapshots(self, moved: bool) -> None:
        """After the move into llmcf-store: the snapshots still in the person's own folder, each with a check box
        (nothing is ticked), to move into the service or to delete (DESIGN round 156)."""
        self.old_snapshots = list_snapshots(self.folder) if moved else []
        shown = bool(self.old_snapshots)
        total = sum(s.size_bytes for s in self.old_snapshots)
        self.old_intro.setText(self._t("old.snapshots.intro", n=len(self.old_snapshots), size=self._size(total))
                               if shown else "")
        self.old_table.setRowCount(len(self.old_snapshots))
        for row, snap in enumerate(self.old_snapshots):
            for column, value in enumerate((snap.name, snap.taken, self._size(snap.size_bytes),
                                            in_language(snap.what, self.lang),
                                            str(snap.path))):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setFlags(cell.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    cell.setCheckState(Qt.CheckState.Unchecked)
                self.old_table.setItem(row, column, cell)
        for widget in (self.old_intro, self.old_table, self.btn_old_move, self.btn_old_snapshots):
            widget.setVisible(shown)
        for button in (self.btn_old_move, self.btn_old_snapshots):
            button.setEnabled(shown and self.framework is not None)

    def _service_folder(self) -> Path:
        """The folder of the snapshots in llmcf-store (in the person's folder there, which they read)."""
        if self.snapshots:
            return Path(self.snapshots[0].path).parent
        from orchestrator.store_service.switch_over import own_folder
        found = own_folder()
        return found / self.folder.name if found is not None else self.folder

    def _storage_line(self) -> None:
        """Where the knowledge base is stored, in every state (migration.storage_status, the same status as `llm-cli
        knowledge storage`; nothing is opened): Qdrant Edge, the old storage with the reason, a Qdrant server, or
        Qdrant Edge that cannot be loaded; the conversion and the old folder. [Convert now] (before any attempt) or
        [Try the conversion again] (after a failed one) is offered on the condition of `llm-cli knowledge storage
        convert` (migration.convert_refusal); [Delete the old storage...] only after the conversion."""
        if self._service() is not None:
            self._service_storage_line()
            return
        from orchestrator.rag import migration
        rag = getattr(self.framework, "rag_manager", None) if self.framework is not None else None
        used = str(getattr(rag, "storage_format", "") or "") or None   # an open knowledge base names its storage
        server = migration.server_configured(getattr(self.framework, "config", None))   # setting qdrant_url
        status = migration.storage_status(self.state_dir, used=used, server=server,
                                          reason=str(getattr(rag, "storage_reason", "") or "") if used else "")
        self.storage_status = status
        from orchestrator.Core import store_switch
        config = getattr(self.framework, "config", None)
        vault = config is not None and store_switch.current_store(config) == store_switch.STORE_VAULT
        can_act = self.framework is not None and callable(getattr(self.framework, "ensure_rag_manager", None))
        can_convert = status.can_convert and can_act and not vault   # the old storage goes to Qdrant Edge only
        if self._convert_token is not None:
            text = self._t("storage.converting")
        elif self._store_token is not None:
            text = self._t("store.switching")
        else:
            text = "\n".join(part for part in ("" if vault else self._storage_text(status, can_convert),
                                                self._store_text(config)) if part)
        self.storage.setText(text)
        self.storage.setVisible(bool(text))
        offered = self.framework is not None and migration.old_store_plan(self.state_dir) is not None
        self.btn_old.setVisible(offered)
        self.btn_old.setEnabled(offered)
        label = "storage.convert" if status.state == "failed" else "storage.convert.now"
        if self._convert_token is None:
            self.btn_convert.setText(self._t(label).replace("&", "&&"))
        self.btn_convert.setVisible(can_convert or self._convert_token is not None)
        self.btn_convert.setEnabled(can_convert and self._convert_token is None)
        busy = self._store_token is not None or self._convert_token is not None
        self.btn_switch.setVisible(can_act)
        self.btn_switch.setEnabled(can_act and not busy)
        unused = bool(config is not None
                      and store_switch.summary_of(self.state_dir, config, files=False)["unused_kept"])
        self.btn_unused.setVisible(can_act and unused)
        self.btn_unused.setEnabled(can_act and unused and not busy)
        from orchestrator.store_service import move_flow
        offered = can_act and not move_flow.why_not(self.framework)   # one try at the service, no waiting
        self.btn_move.setVisible(offered)
        self.btn_move.setEnabled(offered and not busy)

    def _service_storage_line(self) -> None:
        """After the move into llmcf-store: where the knowledge base is kept, and that the old copy in the person's
        folder stays until they delete it ([Delete the old copy...], DESIGN round 156); the change of store is
        offered, converting the old storage and deleting a store not in use are not."""
        from orchestrator.Core import store_switch
        from orchestrator.store_service.switch_over import where
        config = getattr(self.framework, "config", None)
        marker = where(config).marker
        when = str(marker.get("moved_at") or "?")[:16].replace("T", " ")
        if self._store_token is not None:
            text = self._t("store.switching")
        else:
            text = "\n".join((self._t("store.service", store=self._store_name(store_switch.current_store(config)),
                                       when=when), self._t("store.service.old")))
        self.storage.setText(text)
        self.storage.setVisible(True)
        for button in (self.btn_convert, self.btn_unused, self.btn_move):
            button.setVisible(False)
            button.setEnabled(False)
        from orchestrator.store_service import move_flow
        old_copy = move_flow.old_copy_plan(self.framework) is not None
        self.btn_old.setText(self._t("old.copy.delete" if old_copy else "storage.old.delete").replace("&", "&&"))
        self.btn_old.setVisible(old_copy)
        self.btn_old.setEnabled(old_copy)
        self.btn_switch.setVisible(True)
        self.btn_switch.setEnabled(self._store_token is None)

    def _store_text(self, config: Any) -> str:
        """The store in use and the last change of store, in the window's language (store_switch.summary_lines says the
        same at the terminal)."""
        from orchestrator.Core import store_switch
        if config is None:
            return ""
        info = store_switch.summary_of(self.state_dir, config)
        lines = []   # Qdrant Edge is named by the storage line already (_storage_text)
        if info["store"] == store_switch.STORE_VAULT:
            lines.append(self._t("store.used", store=self._store_name(info["store"]), folder=info["folder"]))
        record = info.get("last_switch") or {}
        if record.get("to"):
            checked = record.get("checked") or {}
            lines.append(self._t("store.last", when=str(record.get("switched_at") or "")[:16].replace("T", " "),
                                 source=self._store_name(str(record.get("from"))),
                                 target=self._store_name(str(record.get("to"))),
                                 points=sum(int(v) for v in (record.get("points") or {}).values()),
                                 checked=int(checked.get("points") or 0), found=int(checked.get("searched") or 0)))
        if info.get("unused_kept"):
            lines.append(self._t("store.unused.kept", folder=info["unused_folder"]))
        unreadable, shown = sorted(info.get("unreadable") or {}), store_switch.UNREADABLE_SHOWN
        if unreadable:
            lines.append(self._t("store.unreadable", count=len(unreadable)))
            lines += [f"  {name}" for name in unreadable[:shown]]
            if len(unreadable) > shown:
                lines.append("  " + self._t("store.unreadable.more", count=len(unreadable) - shown))
        return "\n".join(lines)

    def _store_name(self, store: str) -> str:
        return self._t(f"store.name.{store}") if store in ("qdrant-edge", "vault") else store

    def _plan_text(self, plan: Any) -> str:
        """The plan of a change of store in the window's language (SwitchPlan.lines says the same at the terminal)."""
        from orchestrator.Core.rag_manager import COLLECTION_NAME
        from orchestrator.schemas.archive import ARCHIVE_ALIAS
        source, target = self._store_name(plan.source), self._store_name(plan.target)
        lines = [self._t("store.plan.from_to", source=source, target=target),
                 self._t("store.plan.taken", excerpts=plan.points.get(COLLECTION_NAME, 0),
                         entries=plan.points.get(ARCHIVE_ALIAS, 0))]
        held = sum(plan.target_points.values())
        if held:
            lines.append(self._t("store.plan.replaced", target=target, points=held))
        if plan.target == "qdrant-edge":
            model = plan.model or "?"
            lines.append(self._t("store.plan.fetch", model=model, size=f"{plan.model_download_gb:.2f} GB")
                         if plan.model_download_gb else self._t("store.plan.local", model=model))
            lines.append(self._t("store.plan.edge"))
        else:
            lines += [self._t("store.plan.vault"), self._t("store.plan.private")]
        lines.append(self._t("store.plan.kept", source=source))
        return "\n".join(lines)

    def _switch(self) -> None:
        """[Change store...]: the plan in a worker thread (both stores are opened), then the person's yes, then
        store_switch.switch in a worker thread; the results arrive through the WorkerRelay (_store_done)."""
        if self._store_token is not None or self._convert_token is not None:
            return
        from orchestrator.Core import store_switch
        config = getattr(self.framework, "config", None)
        if config is None:
            return
        target = store_switch.STORE_EDGE if store_switch.current_store(config) == store_switch.STORE_VAULT else \
            store_switch.STORE_VAULT
        self._run_store("plan", lambda rag: rag.store_plan(target) if _in_service(rag) else
                        store_switch.plan(rag, target))

    def _run_store(self, phase: str, operation: Any) -> None:
        from orchestrator.gui.worker_relay import worker_relay
        token, relay, framework = object(), worker_relay(), self.framework
        self._store_token = token

        def work() -> None:
            try:
                rag = framework.ensure_rag_manager()
                result = {"phase": phase, "off": True} if rag is None else {"phase": phase, "value": operation(rag)}
            except Exception as e:  # noqa: BLE001 - shown to the person; the store in use stays as it was
                result = {"phase": phase, "error": error_text(e) or type(e).__name__}
            relay.done.emit(token, result)

        threading.Thread(target=work, name=f"knowledge-store-{phase}", daemon=True).start()
        self._storage_line()

    def _store_done(self, token: object, result: Any) -> None:
        if token is not self._store_token:
            return
        from orchestrator.gui.plain import ask, one_line
        from orchestrator.Core import store_switch
        self._store_token = None
        result = result if isinstance(result, dict) else {}
        if result.get("off"):
            self._box("warning", self._t("storage.convert.off"))
        elif result.get("error"):
            self._box("warning", self._t("store.switch.failed", reason=one_line(str(result["error"]))))
        elif result.get("phase") == "plan":
            plan = result.get("value")
            if not isinstance(plan, store_switch.SwitchPlan):
                self._box("warning", self._t("store.switch.failed", reason=type(plan).__name__))
            elif plan.refusal:
                self._box("warning", self._t("store.switch.failed", reason=one_line(plan.refusal)))
            elif ask(self, self._t("store.switch.title"),
                     self._plan_text(plan) + "\n\n" + self._t("store.switch.question",
                                                                 target=self._store_name(plan.target))):
                target = plan.target
                # in llmcf-store the service takes everything over and checks it; the person's channel goes with it
                self._run_store("switch", lambda rag: rag.store_switch(target, actor="gui") if _in_service(rag) else
                                store_switch.switch(rag, target))
                return
        elif result.get("phase") == "switch":
            record = result.get("value") or {}
            self._box("information", self._t("store.switch.done", target=self._store_name(str(record.get("to"))),
                                              points=sum(int(v) for v in (record.get("points") or {}).values())))
        self.reload()

    def _delete_unused_store(self) -> None:
        """The store left behind by a change of store: the deletion dialog with its full path and size, then
        store_switch.delete_unused_store (trash or for good, audited) only on the person's yes."""
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.gui.plain import one_line
        from orchestrator.Core import store_switch
        if self._service() is not None:   # after the move: no store not in use is deleted
            self._box("information", self._t("store.service.old"))
            return
        ensure = getattr(self.framework, "ensure_rag_manager", None)
        rag = ensure() if callable(ensure) else None
        plan = store_switch.unused_store_plan(rag) if rag is not None else None
        if rag is None or plan is None:
            self._box("information", self._t("store.unused.none"))
            self.reload()
            return
        accepted = ask_deletion(self, plan, title=self._t("store.unused.title"), lang=self.lang)
        if accepted is None:
            return
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        rag.close()  # the GUI's own hold on the knowledge base (its lock) is released first
        try:
            result = store_switch.delete_unused_store(rag, accepted, trash=Trash.for_framework(self.framework),
                                                      audit=audit)
        except PlanChanged:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        except (PermissionError, RuntimeError) as e:
            self._box("warning", self._t("deletion.failed", reason=one_line(e)))
            return
        if result.done:
            key = "store.unused.done.trash" if accepted.mode == "trash" else "store.unused.done.permanent"
            self._box("information", self._t(key))
        else:
            lines = [self._t("store.unused.kept.reason", reason=one_line(result.problem))]
            lines += [self._t("deletion.remaining", name=self._t("store.unused.title"), path=path)
                      for path in result.remaining]
            self._box("warning", "\n".join(lines))
        self.reload()

    def _storage_text(self, status: Any, can_convert: bool) -> str:
        """The storage status in the window's language, line by line (the records' own reasons are English)."""
        from orchestrator.gui.plain import one_line
        from orchestrator.rag import migration
        lines = []
        if status.used == "qdrant-edge":
            lines.append(self._t("storage.used.edge", folder=status.folder))
        elif status.used == "old-local":
            lines.append(self._t("storage.used.old", folder=status.folder))
            if status.state == "failed":
                # How it is tried again, in the window's language (the record's own words are English).
                retry = "storage.retry.start" if status.code in migration.TRANSIENT else "storage.retry.person"
                lines.append(self._t("storage.old.failed", reason=one_line(status.failure), retry=self._t(retry)))
            elif status.reason_code in ("engine_missing", "not_converted"):
                lines.append(self._t(f"storage.reason.{status.reason_code}"))
            elif status.reason:
                lines.append(one_line(status.reason))
            if can_convert and status.state != "failed":
                lines.append(self._t("storage.convert.offer"))
        elif status.used == "server":
            lines.append(self._t("storage.used.server"))
            if status.reason_code == "server":   # an old storage stays as it is while the server is set
                lines.append(self._t("storage.reason.server"))
        else:
            reason = self._t("storage.reason.edge_unavailable") if status.reason_code == "edge_unavailable" else \
                one_line(status.reason)
            lines.append(self._t("storage.used.none", reason=reason))
        if status.state == "converted":
            lines.append(self._t("storage.converted", when=status.converted_at[:16].replace("T", " "),
                                 points=status.points))
        if status.old_folder:
            key = "storage.old.folder.kept" if status.state == "converted" else "storage.old.folder"
            lines.append(self._t(key, folder=status.old_folder, size=self._size(status.old_folder_bytes)))
        return "\n".join(lines)

    def _convert(self) -> None:
        """[Try the conversion again]: RAGManager.convert_storage in a worker thread (copy and check take minutes for a
        large knowledge base); the result arrives through the WorkerRelay (_converted). Nothing is deleted."""
        if self._convert_token is not None:
            return
        if self._service() is not None:   # after the move: the old storage is not converted any more
            self._box("information", self._t("store.service.old"))
            return
        from orchestrator.gui.worker_relay import worker_relay
        token, relay, framework = object(), worker_relay(), self.framework
        self._convert_token = token

        def work() -> None:
            try:
                rag = framework.ensure_rag_manager()
                result = rag.convert_storage() if rag is not None else {"off": True}
            except Exception as e:  # noqa: BLE001 - shown to the person; the old storage keeps working
                result = {"error": f"{type(e).__name__}: {error_text(e)}"}
            relay.done.emit(token, result)

        threading.Thread(target=work, name="knowledge-conversion", daemon=True).start()
        self._storage_line()

    def _converted(self, token: object, result: Any) -> None:
        if token is not self._convert_token:
            return
        from orchestrator.gui.plain import one_line
        self._convert_token = None
        result = result if isinstance(result, dict) else {}
        if result.get("off"):
            self._box("warning", self._t("storage.convert.off"))
        elif result.get("used") == "qdrant-edge":
            self._box("information", self._t("storage.convert.done", points=int(result.get("points") or 0)))
        else:
            reason = result.get("reason") or result.get("error") or ""
            self._box("warning", self._t("storage.convert.failed", reason=one_line(str(reason))))
        self.reload()

    def _disk_line(self, total: int, service: Any = None) -> str:
        """What the snapshots use against the free space of their disk, and whether the next snapshot fits
        (knowledge_snapshots.snapshot_disk, the same as `llm-cli knowledge snapshots`: the newest snapshot's size is the
        estimate; in llmcf-store the service's own disk, as it measures it). "" when the disk cannot be read. Said
        beforehand, so the person sees that a Deep Ingest, a restore or a pack import would be refused; nothing is
        deleted by itself."""
        from orchestrator.Core.knowledge_snapshots import SnapshotDisk, newest_knowledge_size, snapshot_disk
        if service is not None:
            from orchestrator.rag.errors import KnowledgeBaseError
            newest = newest_knowledge_size(self.snapshots) or None
            try:
                room: Any = service.snapshot_room(newest)
            except KnowledgeBaseError:
                room = None
            disk = SnapshotDisk(total=total, room=room) if room is not None else None
        else:
            disk = snapshot_disk(self.state_dir, total)
        self.snapshot_disk = disk
        if disk is None:
            return ""
        lines = [self._t("snapshots.disk", size=self._size(disk.total), free=self._size(disk.room.free))]
        size = self._size(disk.room.estimate)
        if disk.verdict == "does_not_fit":
            lines.append(f"{self._t('snapshots.next.no_room', size=size)} {self._t('snapshots.next.step')}")
        elif disk.verdict == "tight":
            lines.append(self._t("snapshots.next.tight", size=size))
        return "\n".join(lines)

    def ticked(self) -> List[str]:
        return [self.snapshots[r].name for r in range(self.table.rowCount())
                if (item := self.table.item(r, 0)) is not None and item.checkState() == Qt.CheckState.Checked]

    def _box(self, kind: str, text: str) -> None:
        from orchestrator.gui.plain import plain_box
        plain_box(self, kind, self._t("snapshots.title"), text)

    def _delete(self) -> None:
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.gui.plain import one_line
        names = self.ticked()
        if not names:
            self._box("information", self._t("trash.nothing_ticked"))
            return
        if self.framework is None:
            self._box("information", self._t("snapshots.no_delete"))
            return
        service = self._service()
        try:
            plan = service.snapshot_plan(names) if service is not None else snapshot_plan(self.folder, names)
        except ValueError:
            plan = None
        if plan is None:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        accepted = ask_deletion(self, plan, title=self._t("snapshots.title"), lang=self.lang)
        if accepted is None:
            return
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        try:
            if service is not None:   # into the service's own trash of the person, recorded there first
                result = service.delete_snapshots(accepted, audit=audit)
            else:
                result = delete_snapshots(self.folder, accepted, trash=Trash.for_framework(self.framework),
                                          audit=audit)
        except PlanChanged:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        except (PermissionError, RuntimeError) as e:
            self._box("warning", self._t("deletion.failed", reason=one_line(e)))
            return
        done = "deletion.done.trash" if accepted.mode == "trash" else "deletion.done.permanent"
        lines = [self._t(done, name=one_line(n)) for n in result.done]
        from orchestrator.Core.deletion import kept_lines
        lines += [one_line(line) for line in kept_lines(result, self.lang)]   # with every path that stayed
        self._box("information", "\n".join(lines))
        self.reload()

    def _delete_old_store(self) -> None:
        """The old storage folder after its conversion: the deletion dialog with its full path and size, then
        migration.delete_old_store (trash or for good, audited) only on the person's yes."""
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.gui.plain import one_line
        from orchestrator.rag import migration
        if self._service() is not None:   # after the move: the old copy in the person's own folder
            from orchestrator.gui.knowledge_move_dialog import delete_old_copy
            delete_old_copy(self, self.framework, self.lang)
            self.reload()
            return
        plan = migration.old_store_plan(self.state_dir) if self.framework is not None else None
        if plan is None:
            self._box("information", self._t("storage.old.none"))
            self.reload()
            return
        accepted = ask_deletion(self, plan, title=self._t("storage.old.title"), lang=self.lang)
        if accepted is None:
            return
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        close = getattr(getattr(self.framework, "rag_manager", None), "close", None)
        if callable(close):
            close()  # the GUI's own hold on the knowledge base (its lock) is released first
        try:
            result = migration.delete_old_store(self.state_dir, accepted, trash=Trash.for_framework(self.framework),
                                                audit=audit)
        except PlanChanged:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        except (PermissionError, RuntimeError) as e:
            self._box("warning", self._t("deletion.failed", reason=one_line(e)))
            return
        if result.done:
            key = "storage.old.done.trash" if accepted.mode == "trash" else "storage.old.done.permanent"
            self._box("information", self._t(key))
        else:
            lines = [self._t("storage.old.kept", reason=one_line(result.problem))]
            lines += [self._t("deletion.remaining", name=self._t("storage.old.title"), path=path)
                      for path in result.remaining]   # what stayed, to delete by hand
            self._box("warning", "\n".join(lines))
        self.reload()

    def _move(self) -> None:
        """The move into llmcf-store in its own window (as `llm-cli knowledge move`); the list follows it."""
        from orchestrator.gui.knowledge_move_dialog import run_move_dialog
        run_move_dialog(self, self.framework, self.lang)
        self.reload()

    def ticked_old(self) -> List[str]:
        return [self.old_snapshots[r].name for r in range(self.old_table.rowCount())
                if (item := self.old_table.item(r, 0)) is not None and item.checkState() == Qt.CheckState.Checked]

    def _move_old_snapshots(self) -> None:
        """The ticked old snapshots into llmcf-store, each as the person chooses (as `llm-cli knowledge snapshots
        move-old`); they stay in the person's folder until deleted."""
        names = self.ticked_old()
        if not names:
            self._box("information", self._t("trash.nothing_ticked"))
            return
        from orchestrator.gui.knowledge_move_dialog import run_move_dialog
        run_move_dialog(self, self.framework, self.lang, snapshots=names)
        self.reload()

    def _delete_old_snapshots(self) -> None:
        """The ticked old snapshots in the person's own folder: their deletion plan, then delete_snapshots (the
        person's own trash or for good, audited) only on the person's yes (as `llm-cli knowledge snapshots
        delete-old`)."""
        from orchestrator.Core.deletion import PlanChanged, kept_lines
        from orchestrator.Core.trash import Trash
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.gui.plain import one_line
        names = self.ticked_old()
        if not names:
            self._box("information", self._t("trash.nothing_ticked"))
            return
        try:
            plan = snapshot_plan(self.folder, names)
        except ValueError:
            plan = None
        if plan is None:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        accepted = ask_deletion(self, plan, title=self._t("snapshots.title"), lang=self.lang)
        if accepted is None:
            return
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        try:
            result = delete_snapshots(self.folder, accepted, trash=Trash.for_framework(self.framework), audit=audit)
        except PlanChanged:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return
        except (PermissionError, RuntimeError) as e:
            self._box("warning", self._t("deletion.failed", reason=one_line(e)))
            return
        done = "deletion.done.trash" if accepted.mode == "trash" else "deletion.done.permanent"
        lines = [self._t(done, name=one_line(n)) for n in result.done]
        lines += [one_line(line) for line in kept_lines(result, self.lang)]
        self._box("information", "\n".join(lines))
        self.reload()

    def _clear(self) -> Optional[Any]:
        """`knowledge clear`: the collections in the deletion dialog ("No" by default), then RAGManager.
        clear_knowledge_base on the person's yes (a snapshot of the active one first, audited). Returns its result."""
        from orchestrator.Core.deletion import PlanChanged
        from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
        from orchestrator.gui.deletion_dialog import ask_deletion
        from orchestrator.gui.plain import one_line
        from orchestrator.rag.errors import KnowledgeBaseError
        ensure = getattr(self.framework, "ensure_rag_manager", None)
        rag = ensure() if callable(ensure) else None
        try:
            plan = rag.clear_plan() if rag is not None else None
        except KnowledgeBaseError as e:
            self._box("warning", self._t("knowledge.clear.failed", reason=one_line(e)))
            return None
        if rag is None or plan is None:
            self._box("information", self._t("knowledge.clear.none"))
            return None
        accepted = ask_deletion(self, plan, title=self._t("knowledge.clear.title"),
                                intro=self._t("knowledge.clear.intro"), lang=self.lang)
        if accepted is None:
            return None
        audit = getattr(getattr(self.framework, "tool_registry", None), "audit", None)
        try:
            result = rag.clear_knowledge_base(accepted, audit=audit)
        except PlanChanged:
            self._box("warning", self._t("deletion.changed"))
            self.reload()
            return None
        except (PermissionError, RuntimeError, SnapshotNoRoom) as e:
            self._box("warning", self._t("knowledge.clear.failed", reason=one_line(e)))
            return None
        if result:
            self._box("information", self._t("knowledge.clear.done", snapshot=result.snapshot or "-"))
        else:
            self._box("warning", self._t("knowledge.clear.failed", reason=result.problem))
        self.reload()
        return result

    def _export(self) -> None:
        from orchestrator.gui.plain import one_line
        names = self.ticked()
        if not names:
            self._box("information", self._t("trash.nothing_ticked"))
            return
        target = QFileDialog.getExistingDirectory(self, self._t("snapshots.export_to"))
        if not target:
            return
        service = self._service()
        try:
            results = (service.export_snapshots(names, Path(target)) if service is not None else
                       export_snapshots(self.folder, names, Path(target)))
        except ValueError as e:
            self._box("warning", one_line(e))
            return
        lines = [self._t("snapshots.exported", name=one_line(r.name), path=one_line(r.copy)) if r.ok else
                 self._t("snapshots.not_exported", name=one_line(r.name), reason=one_line(r.problem))
                 for r in results]
        lines += [self._t("snapshots.private_note", name=one_line(r.name), n=r.private) for r in results
                  if r.ok and r.private]
        self._box("information", "\n".join(lines + [self._t("snapshots.export_note")]))

    def _open_folder(self) -> None:
        folder = self._service_folder() if self._service() is not None else Path(self.folder)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


def offer_snapshot_list(parent, framework: Any, text: str, lang: Optional[str] = None) -> bool:
    """A knowledge snapshot taken before a change did not fit on the disk (eighth round, answer 2): `text` says why in
    plain text, and the person may open the list of snapshots to delete or export the ones they choose (nothing is
    ticked, nothing is deleted by itself, "Close" is the default). True when the list was opened."""
    from orchestrator.gui.plain import plain_box
    lang = lang or current_language()
    answer = plain_box(parent, "warning", ui_text("snapshots.no_room.title", lang),
                       f"{text}\n\n{ui_text('snapshots.no_room.offer', lang)}",
                       buttons=QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Close,
                       default=QMessageBox.StandardButton.Close)
    if answer != QMessageBox.StandardButton.Open:
        return False
    state = getattr(getattr(framework, "config", None), "user_state_dir", None)
    if state is None:
        return False
    KnowledgeSnapshotsDialog(state, parent, framework=framework, lang=lang).exec()
    return True
