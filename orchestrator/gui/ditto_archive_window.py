#!/usr/bin/env python3
"""
Ditto > Ditto's Archive...: `llm-cli ditto archive list`, `search`, `show`, `confirm`, `unconfirm`, `delete`, `undo`,
`ask-expert`, `export`, `import`, `files`, `remove-file`, `snapshot`, `restore` and `level` by mouse (GUI parity;
DESIGN, Ditto, the archive's rows).

The table lists Ditto's archive entries (or, with "Show the copies of replaced entries", the copies kept of replaced,
person-confirmed entries) with their status, ground, independent sources, key and sentence; the search box and "Confirmed
only" search them like the CLI's search; the status filter narrows the list. The detail below the table shows the
selected entry in full with its evidence. Confirm, Take Confirmation Back, Delete... and Undo Replacement... are the
person's alone (the tools of an AI have no such action): Delete and Undo ask first ("No" is the default). The level
decides how many independent sources Ditto needs to confirm an entry by itself (low 3, mid 5, high 7); it is the
person's setting `ditto_archive_security`, written by the same function as the CLI's `ditto archive level`. The second
row of buttons concerns the whole archive: the export as Markdown, a snapshot of it and the restore of one, which shows
what the snapshot holds beside what the archive holds now and asks first. The third row is the archive as a file: Export
as File... writes it signed with the person's own key, Import File... shows who signed a file and what each of its
entries would do before it asks (gui/archive_import_dialog.py), Remove a File's Entries... takes out what a file of
another computer brought.

Reading the archive can load the embedding model, so every action runs in a plain worker thread whose result comes back
on the application's worker relay; the window stays usable. Every text is plain text; an entry's sentence and evidence
are shown as they are stored, on one line in the table, and nothing here goes to an AI.
"""

import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
                               QInputDialog, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from orchestrator.Core import answer_facts
from orchestrator.Core.deletion import size_text
from orchestrator.gui.archive_variant_text import about_lines, evidence_line, foreign_lines, head_line
from orchestrator.gui.plain import ask, button_text, one_line, plain_box, plain_label
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.schemas.archive import LEVELS, SETTING, normalize_level
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import in_language

COLUMNS = ("status", "ground", "sources", "key", "text", "updated")
FOUND_LIMIT = 50   # the most entries a search shows


def _person_archive(framework, actor: str):
    from orchestrator.store_service.switch_over import person_archive
    return person_archive(framework, actor)


class DittoArchiveWindow(QDialog):
    """Ditto's archive: the list, the search, the person's actions and the level."""

    def __init__(self, framework: Any, parent: Optional[QWidget] = None,
                 archive_factory: Optional[Callable[[], Any]] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.setObjectName("dlg_ditto_archive")
        self.framework = framework
        self.lang = lang or current_language()
        # the person's own actions carry this window's channel to llmcf-store once their data moved there
        self._factory = archive_factory or (lambda: _person_archive(framework, "gui"))
        self.entries: List[Any] = []           # what the table shows now
        self.copies: List[Any] = []            # every copy kept (to know which entry can be undone)
        self._jobs: Dict[object, Callable[[bool, Any], None]] = {}
        self.setWindowTitle(self._t("archive.title"))
        self.resize(1040, 620)

        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self._t("archive.intro"), self))
        self.lbl_overview = plain_label("", self)
        self.lbl_overview.setObjectName("lbl_archive_overview")
        layout.addWidget(self.lbl_overview)

        search = QHBoxLayout()
        self.edt_search = QLineEdit(self)
        self.edt_search.setObjectName("edt_archive_search")
        self.edt_search.setPlaceholderText(self._t("archive.search.placeholder"))
        self.edt_search.setAccessibleName(self._t("archive.search.placeholder"))
        self.edt_search.returnPressed.connect(self.refresh)
        search.addWidget(self.edt_search, stretch=1)
        self.btn_search = self._button("archive.search", "btn_archive_search", self.refresh)
        search.addWidget(self.btn_search)
        self.chk_confirmed_only = QCheckBox(button_text(self._t("archive.confirmed_only")), self)
        self.chk_confirmed_only.setObjectName("chk_archive_confirmed_only")
        self.chk_confirmed_only.toggled.connect(lambda _=False: self.refresh())
        search.addWidget(self.chk_confirmed_only)
        layout.addLayout(search)

        filters = QHBoxLayout()
        self.cb_status = QComboBox(self)
        self.cb_status.setObjectName("cb_archive_status")
        self.cb_status.setAccessibleName(self._t("archive.col.status"))
        for value in ("", "unconfirmed", "confirmed"):
            self.cb_status.addItem(self._t(f"archive.status.{value or 'all'}"), value)
        self.cb_status.currentIndexChanged.connect(lambda _=0: self.refresh())
        filters.addWidget(self.cb_status)
        self.chk_copies = QCheckBox(button_text(self._t("archive.show_copies")), self)
        self.chk_copies.setObjectName("chk_archive_copies")
        self.chk_copies.toggled.connect(lambda _=False: self.refresh())
        filters.addWidget(self.chk_copies)
        filters.addStretch(1)
        layout.addLayout(filters)

        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setObjectName("tbl_archive_entries")
        self.table.setHorizontalHeaderLabels([self._t(f"archive.col.{c}") for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._selected)
        layout.addWidget(self.table, stretch=1)
        self.lbl_detail = plain_label(self._t("archive.detail.empty"), self)
        self.lbl_detail.setObjectName("lbl_archive_detail")
        layout.addWidget(self.lbl_detail)
        # the variants of the selected entry (`ditto archive confirm|unconfirm|delete --variant`)
        variants = QHBoxLayout()
        self.lbl_variant = plain_label(self._t("archive.variant.label"), self, wrap=False)
        variants.addWidget(self.lbl_variant)
        self.cb_variant = QComboBox(self)
        self.cb_variant.setObjectName("cb_archive_variant")
        self.cb_variant.setAccessibleName(self._t("archive.variant.label"))
        self.cb_variant.currentIndexChanged.connect(lambda _=0: self._enable())
        variants.addWidget(self.cb_variant, stretch=1)
        self.btn_variant_confirm = self._button("archive.variant.confirm", "btn_archive_variant_confirm",
                                                lambda: self.change_variant("confirm"))
        self.btn_variant_unconfirm = self._button("archive.variant.unconfirm", "btn_archive_variant_unconfirm",
                                                  lambda: self.change_variant("unconfirm"))
        self.btn_variant_delete = self._button("archive.variant.delete", "btn_archive_variant_delete",
                                               lambda: self.change_variant("delete"))
        for button in (self.btn_variant_confirm, self.btn_variant_unconfirm, self.btn_variant_delete):
            variants.addWidget(button)
        layout.addLayout(variants)
        self.lbl_state = plain_label("", self)
        self.lbl_state.setObjectName("lbl_archive_state")
        layout.addWidget(self.lbl_state)

        level = QHBoxLayout()
        level.addWidget(plain_label(self._t("archive.level.label"), self, wrap=False))
        self.cb_level = QComboBox(self)
        self.cb_level.setObjectName("cb_archive_level")
        self.cb_level.setAccessibleName(self._t("archive.level.label"))
        for value in LEVELS:
            self.cb_level.addItem(self._t(f"archive.level.{value}"), value)
        self.cb_level.setCurrentIndex(LEVELS.index(normalize_level(self._config_get(SETTING))))
        level.addWidget(self.cb_level)
        self.btn_level = self._button("archive.level.apply", "btn_archive_level_apply", self.apply_level)
        level.addWidget(self.btn_level)
        self.chk_answers = QCheckBox(button_text(self._t("archive.answers")), self)
        self.chk_answers.setObjectName("chk_archive_answers")
        self.chk_answers.setToolTip(self._t("archive.answers.tip"))
        self.chk_answers.setChecked(answer_facts.enabled(self.framework.config))
        self.chk_answers.clicked.connect(self.apply_answers)
        level.addWidget(self.chk_answers)
        level.addStretch(1)
        layout.addLayout(level)

        # the model ranking of the expert (`ditto archive ranking`; Core/model_ranking.py): fetched on this click only
        from orchestrator.Core.model_ranking import SOURCES
        ranking = QHBoxLayout()
        ranking.addWidget(plain_label(self._t("archive.ranking.label"), self, wrap=False))
        self.cb_ranking_source = QComboBox(self)
        self.cb_ranking_source.setObjectName("cb_archive_ranking_source")
        self.cb_ranking_source.setAccessibleName(self._t("archive.ranking.label"))
        for source in SOURCES:   # the open ones first, then the one that needs the person's key
            self.cb_ranking_source.addItem(self._t(f"archive.ranking.source.{source}"), source)
        ranking.addWidget(self.cb_ranking_source)
        self.btn_ranking_fetch = self._button("archive.ranking.fetch", "btn_archive_ranking_fetch", self.fetch_ranking)
        ranking.addWidget(self.btn_ranking_fetch)
        ranking.addStretch(1)
        layout.addLayout(ranking)
        self.lbl_ranking = plain_label("", self)
        self.lbl_ranking.setObjectName("lbl_archive_ranking")
        layout.addWidget(self.lbl_ranking)
        self.show_ranking()

        # the expert (`ditto archive expert`; Core/archive_expert.py): the person's choice, checked before it is set
        from orchestrator.Core.archive_expert import EFFORT_SETTING, EFFORTS, SETTING as EXPERT_SETTING
        expert = QHBoxLayout()
        expert.addWidget(plain_label(self._t("archive.expert.label"), self, wrap=False))
        self.edt_expert = QLineEdit(self)
        self.edt_expert.setObjectName("edt_archive_expert")
        self.edt_expert.setPlaceholderText("anthropic:claude-opus-5-5")
        self.edt_expert.setAccessibleName(self._t("archive.expert.label"))
        self.edt_expert.setText(str(self._config_get(EXPERT_SETTING) or ""))
        expert.addWidget(self.edt_expert, stretch=1)
        self.cb_expert_effort = QComboBox(self)
        self.cb_expert_effort.setObjectName("cb_archive_expert_effort")
        self.cb_expert_effort.setAccessibleName(self._t("archive.expert.effort"))
        self.cb_expert_effort.addItem(self._t("archive.expert.effort_default"), "")
        for value in EFFORTS:
            self.cb_expert_effort.addItem(value, value)
        found = self.cb_expert_effort.findData(str(self._config_get(EFFORT_SETTING) or ""))
        self.cb_expert_effort.setCurrentIndex(max(found, 0))
        expert.addWidget(self.cb_expert_effort)
        self.btn_expert_set = self._button("archive.expert.set", "btn_archive_expert_set", self.set_expert)
        expert.addWidget(self.btn_expert_set)
        layout.addLayout(expert)
        self.lbl_expert = plain_label("", self)
        self.lbl_expert.setObjectName("lbl_archive_expert")
        layout.addWidget(self.lbl_expert)

        # the balance of the expert's account (`ditto archive balance`; Core/account_balance.py, Core/ecb_rates.py)
        balance = QHBoxLayout()
        balance.addWidget(plain_label(self._t("archive.balance.label"), self, wrap=False))
        balance.addStretch(1)
        self.btn_balance_refresh = self._button("archive.balance.refresh", "btn_archive_balance_refresh",
                                                lambda: self.show_balance(refresh=True))
        balance.addWidget(self.btn_balance_refresh)
        layout.addLayout(balance)
        self.lbl_balance = plain_label("", self)
        self.lbl_balance.setObjectName("lbl_archive_balance")
        layout.addWidget(self.lbl_balance)

        row = QHBoxLayout()
        self.btn_confirm = self._button("archive.confirm", "btn_archive_confirm", self.confirm)
        self.btn_unconfirm = self._button("archive.unconfirm", "btn_archive_unconfirm", self.unconfirm)
        self.btn_delete = self._button("archive.delete", "btn_archive_delete", self.delete)
        self.btn_undo = self._button("archive.undo", "btn_archive_undo", self.undo)
        self.btn_ask_expert = self._button("archive.ask_expert", "btn_archive_ask_expert", self.ask_expert)
        self.btn_export = self._button("archive.export", "btn_archive_export", self.export_markdown)
        self.btn_snapshot = self._button("archive.snap.make", "btn_archive_snapshot", self.make_snapshot)
        self.btn_restore = self._button("archive.snap.restore", "btn_archive_restore", self.restore_snapshot)
        self.btn_refresh = self._button("archive.refresh", "btn_archive_refresh", self.refresh)
        self.btn_close = self._button("archive.close", "btn_archive_close", self.close)
        for button in (self.btn_confirm, self.btn_unconfirm, self.btn_delete, self.btn_undo, self.btn_ask_expert):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        row = QHBoxLayout()   # what concerns the whole archive, not the selected entry
        for button in (self.btn_export, self.btn_snapshot, self.btn_restore, self.btn_refresh):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        row = QHBoxLayout()   # the archive as a file, for another computer or as a backup
        self.btn_export_file = self._button("archive.file.export", "btn_archive_export_file", self.export_file)
        self.btn_import_file = self._button("archive.file.import", "btn_archive_import_file", self.import_file)
        self.btn_remove_file = self._button("archive.file.remove", "btn_archive_remove_file", self.remove_file)
        for button in (self.btn_export_file, self.btn_import_file, self.btn_remove_file):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self.btn_close)
        layout.addLayout(row)
        self._enable()
        worker_relay().done.connect(self._on_relay, Qt.ConnectionType.QueuedConnection)
        self.refresh()
        self.show_expert()   # after the relay is connected: its answer comes through it
        self.show_balance()

    # --- building blocks ----------------------------------------------------------------------------------------------

    def _t(self, key: str, **values: Any) -> str:
        return ui_text(key, self.lang, **values)

    def _button(self, key: str, name: str, slot: Callable[[], Any]) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: slot())
        return button

    def _config_get(self, key: str) -> Any:
        getter = getattr(getattr(self.framework, "config", None), "get", None)
        return getter(key) if callable(getter) else None

    def _tell(self, kind: str, text: str) -> None:
        plain_box(self, kind, self._t("archive.title"), text)

    def _start(self, work: Callable[[], Any], then: Callable[[bool, Any], None]) -> None:
        """Runs `work` in a worker thread; `then(ok, value_or_error)` runs in the GUI thread with its result."""
        token, relay = object(), worker_relay()
        self._jobs[token] = then

        def run() -> None:
            try:
                result: Any = (True, work())
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                result = (False, e)
            relay.done.emit(token, result)

        threading.Thread(target=run, name="ditto-archive", daemon=True).start()

    def _on_relay(self, token: object, result: Any) -> None:
        then = self._jobs.pop(token, None)
        if then is not None:
            ok, value = result
            then(ok, value)

    # --- the list and the search (`ditto archive list`, `ditto archive search`) --------------------------------------

    def refresh(self) -> None:
        """Reads the archive again with the search, the filter and the checkboxes as they are (in a worker thread)."""
        query = self.edt_search.text().strip()
        status = self.cb_status.currentData() or ""
        copies = self.chk_copies.isChecked()
        confirmed_only = self.chk_confirmed_only.isChecked()
        # with the Markdown vault the archive is Markdown already: no export (DESIGN, decision of round 146)
        self.btn_export.setVisible(str(self._config_get("knowledge_store") or "") != "vault")
        self.lbl_state.setText(self._t("archive.loading"))
        factory = self._factory

        def read():
            archive = factory()
            if archive is None:
                raise RuntimeError(self._t("archive.failed", reason="-"))
            overview, kept = archive.overview(), archive.entries(kind="copy")
            if query and not copies:
                found = [h.entry for h in archive.search(query, limit=FOUND_LIMIT, confirmed_only=confirmed_only)]
            else:
                found = archive.entries(status="confirmed" if confirmed_only and not status else status,
                                        kind="copy" if copies else "entry")
            return overview, found, kept

        self._start(read, self._show)

    def _show(self, ok: bool, value: Any) -> None:
        if not ok:
            self.lbl_state.setText(self._t("archive.failed", reason=one_line(value, self.lang)))
            return
        overview, found, kept = value
        self.entries, self.copies = list(found), list(kept)
        self.lbl_overview.setText(self._t("archive.overview", entries=overview["entries"],
                                          confirmed=overview["confirmed"], copies=overview["copies"],
                                          level=self._t(f"archive.level.{overview['level']}"),
                                          needed=overview["needed"]))
        self.lbl_state.setText("" if self.entries else self._t("archive.empty"))
        self.table.setRowCount(len(self.entries))
        for index, e in enumerate(self.entries):
            cells = (self._state_text(e), self._t(f"archive.ground.{e.ground}"), str(e.independent_sources), e.key,
                     e.text, e.updated)
            for column, text in enumerate(cells):
                item = QTableWidgetItem(one_line(text))
                item.setData(Qt.ItemDataRole.UserRole, e.id)
                self.table.setItem(index, column, item)
        self._selected()

    def _state_text(self, entry: Any) -> str:
        if entry.kind == "copy":
            return self._t("archive.state.copy")
        if entry.status == "confirmed":
            return self._t("archive.state.confirmed", who=self._t(f"archive.who.{entry.confirmed_by or 'person'}"))
        return self._t("archive.state.unconfirmed")

    # --- the selected entry (`ditto archive show`) -------------------------------------------------------------------

    def selected_entry(self) -> Optional[Any]:
        items = self.table.selectedItems()
        wanted = items[0].data(Qt.ItemDataRole.UserRole) if items else None
        return next((e for e in self.entries if e.id == wanted), None)

    def _selected(self) -> None:
        entry = self.selected_entry()
        self._fill_variants(entry)
        if entry is None:
            self.lbl_detail.setText(self._t("archive.detail.empty"))
        else:
            who = (self._t(f"archive.who.{entry.confirmed_by}") if entry.confirmed_by
                   else self._t("archive.detail.nothing"))
            evidence = "\n".join(evidence_line(entry, item, self.lang) for item in entry.evidence) \
                or self._t("archive.detail.nothing")
            text = self._t("archive.detail", entry=one_line(entry.key), text=one_line(entry.text),
                           ground=self._t(f"archive.ground.{entry.ground}"), sources=entry.independent_sources,
                           who=who, evidence=evidence)
            text = "\n".join([text, *foreign_lines(entry, self.lang)])
            if entry.manufacturer:
                text += "\n" + self._t("archive.detail.maker", maker=one_line(entry.manufacturer))
            for claim in entry.competing:
                text += "\n" + "\n".join(self._variant_lines(claim))
            if entry.kind == "copy":
                text += "\n" + self._t("archive.detail.copy", when=one_line(entry.copied_at or ""))
            self.lbl_detail.setText(text)
        self._enable()

    def _variant_lines(self, claim: Any) -> List[str]:
        """A variant in full: its value and sources, why it differs, what it applies to and whether it works."""
        return [head_line(claim, self.lang),
                *(f"  {line}" for line in (*foreign_lines(claim, self.lang), *about_lines(claim, self.lang))),
                *(f"  {evidence_line(claim, item, self.lang)}" for item in claim.evidence)]

    def _fill_variants(self, entry: Optional[Any]) -> None:
        """The box of the selected entry's variants (none for a copy); the one chosen before stays chosen."""
        before = self.cb_variant.currentData()
        claims = entry.competing if entry is not None and entry.kind == "entry" else []
        self.cb_variant.clear()
        for claim in claims:
            self.cb_variant.addItem(one_line(claim.value), claim.value)
        found = self.cb_variant.findData(before)
        if found > 0:
            self.cb_variant.setCurrentIndex(found)

    def selected_variant(self) -> Optional[Any]:
        """The chosen variant of the selected entry, None without one."""
        entry, value = self.selected_entry(), self.cb_variant.currentData()
        if entry is None or entry.kind != "entry":
            return None
        return next((c for c in entry.competing if c.value == value), None)

    def _enable(self) -> None:
        entry = self.selected_entry()
        is_entry = entry is not None and entry.kind == "entry"
        self.btn_confirm.setEnabled(is_entry and entry.status != "confirmed")
        self.btn_unconfirm.setEnabled(is_entry and entry.status == "confirmed")
        self.btn_delete.setEnabled(entry is not None)
        self.btn_undo.setEnabled(entry is not None and any(c.key == entry.key for c in self.copies))
        self.btn_ask_expert.setEnabled(is_entry and entry.status != "confirmed")
        variant = self.selected_variant()
        self.cb_variant.setEnabled(variant is not None)
        self.btn_variant_confirm.setEnabled(variant is not None and variant.confirmed_by != "person")
        self.btn_variant_unconfirm.setEnabled(variant is not None and variant.status == "confirmed")
        self.btn_variant_delete.setEnabled(variant is not None)

    # --- the person's actions (`ditto archive confirm`, `unconfirm`, `delete`, `undo`) -------------------------------

    def _act(self, work: Callable[[Any], Any], done_key: str, entry: Any) -> None:
        factory = self._factory

        def run():
            return work(factory())

        def finished(ok: bool, value: Any) -> None:
            if ok:
                self.lbl_state.setText(self._t(done_key, entry=one_line(entry.key)))
                self.refresh()
            else:
                self._tell("warning", self._t("archive.failed", reason=one_line(value, self.lang)))
        self._start(run, finished)

    def confirm(self) -> None:
        entry = self.selected_entry()
        if entry is None:
            self._tell("information", self._t("archive.select_first"))
            return
        self._act(lambda archive: archive.confirm(entry.id), "archive.done", entry)

    def unconfirm(self) -> None:
        entry = self.selected_entry()
        if entry is None:
            self._tell("information", self._t("archive.select_first"))
            return
        self._act(lambda archive: archive.unconfirm(entry.id), "archive.done", entry)

    def change_variant(self, action: str) -> None:
        """The person's action on the chosen variant: confirm, take back, or remove it (asked first)."""
        entry, claim = self.selected_entry(), self.selected_variant()
        if entry is None or claim is None:
            self._tell("information", self._t("archive.variant.none"))
            return
        if action == "delete" and not ask(self, self._t("archive.title"), self._t(
                "archive.variant.delete.ask", entry=one_line(entry.key), value=one_line(claim.value),
                text=one_line(claim.text))):
            return
        self._act(lambda archive: getattr(archive, f"{action}_variant")(entry.id, claim.value),
                  "archive.deleted" if action == "delete" else "archive.done", entry)

    def delete(self) -> None:
        entry = self.selected_entry()
        if entry is None:
            self._tell("information", self._t("archive.select_first"))
            return
        if not ask(self, self._t("archive.title"), self._t("archive.delete.ask", entry=one_line(entry.key),
                                                          text=one_line(entry.text))):
            return
        self._act(lambda archive: archive.delete(entry.id), "archive.deleted", entry)

    def undo(self) -> None:
        entry = self.selected_entry()
        if entry is None:
            self._tell("information", self._t("archive.select_first"))
            return
        if not any(c.key == entry.key for c in self.copies):
            self._tell("information", self._t("archive.undo.none"))
            return
        if not ask(self, self._t("archive.title"), self._t("archive.undo.ask", entry=one_line(entry.key))):
            return
        self._act(lambda archive: archive.undo(entry.key), "archive.done", entry)

    # --- the export in its Markdown form (`ditto archive export`) -----------------------------------------------------

    def export_markdown(self, folder: Optional[str] = None) -> None:
        """Writes the archive as Markdown, one file per topic, into a new folder inside the folder the person chooses
        (Core/archive_markdown.py); the archive is only read."""
        target = folder if folder is not None else QFileDialog.getExistingDirectory(self, self._t("archive.export.to"))
        if not target:
            return
        factory = self._factory
        self.lbl_state.setText(self._t("archive.export.running"))
        self.btn_export.setEnabled(False)

        def run():
            archive = factory()
            if archive is None:
                raise RuntimeError("-")
            return archive.export_markdown(target)

        def finished(ok: bool, value: Any) -> None:
            self.btn_export.setEnabled(True)
            if not ok:
                self.lbl_state.setText("")
                self._tell("warning", self._t("archive.export.failed", reason=one_line(value, self.lang)))
                return
            text = self._t("archive.export.done", entries=value.entries, topics=value.topics, folder=str(value.folder))
            if value.copies_left_out:
                text += " " + self._t("archive.export.copies", copies=value.copies_left_out)
            self.lbl_state.setText(text)
            self._tell("information", text)
        self._start(run, finished)

    # --- snapshots of the whole archive (`ditto archive snapshot`, `ditto archive restore`) -------------------------

    def _snapshot_step(self, text: str, work: Callable[[Any], Any], then: Callable[[Any], None],
                       failed: str = "archive.snap.failed") -> None:
        """One step with a snapshot or a file off the GUI thread, their buttons off meanwhile; a failure is told and
        ends it."""
        factory = self._factory
        self.lbl_state.setText(self._t(text))
        self._snapshot_buttons(False)

        def run():
            archive = factory()
            if archive is None:
                raise RuntimeError("-")
            return work(archive)

        def finished(ok: bool, value: Any) -> None:
            self._snapshot_buttons(True)
            self.lbl_state.setText("")
            if ok:
                then(value)
            else:
                self._tell("warning", self._t(failed, reason=one_line(value, self.lang)))
        self._start(run, finished)

    def _snapshot_buttons(self, on: bool) -> None:
        for button in (self.btn_snapshot, self.btn_restore, self.btn_export_file, self.btn_import_file,
                       self.btn_remove_file):
            button.setEnabled(on)

    def make_snapshot(self) -> None:
        """Saves the whole archive as a snapshot; the window of the snapshots lists, exports and deletes it."""
        self._snapshot_step("archive.snap.making", lambda archive: archive.create_snapshot(),
                            lambda name: self.lbl_state.setText(self._t("archive.snap.made", name=name)))

    def restore_snapshot(self) -> None:
        """The person chooses a snapshot of the archive, sees what it holds beside what the archive holds now, and after
        a yes (No by default) the snapshot replaces the archive."""
        self._snapshot_step("archive.snap.reading", lambda archive: archive.snapshots(), self._choose_snapshot)

    def _choose_snapshot(self, files: List[Any]) -> None:
        if not files:
            self._tell("information", self._t("archive.snap.none"))
            return
        labels = [self._t("archive.snap.item", taken=f.taken, size=size_text(f.size_bytes, self.lang), name=f.name,
                          what=in_language(f.what, self.lang)) for f in files]
        label, chosen = QInputDialog.getItem(self, self._t("archive.title"), self._t("archive.snap.choose"), labels, 0,
                                             False)
        if not chosen or label not in labels:
            return
        name = files[labels.index(label)].name
        self._snapshot_step("archive.snap.reading",
                            lambda archive: (archive.look_at_snapshot(name), archive.overview()), self._ask_restore)

    def _ask_restore(self, found: Any) -> None:
        look, now = found
        question = self._t("archive.snap.ask", name=look.name, entries=look.entries, confirmed=look.confirmed,
                           copies=look.copies, now=now["entries"], now_confirmed=now["confirmed"],
                           now_copies=now["copies"])
        if look.embeds_again:
            question += " " + self._t("archive.snap.again")
        if ask(self, self._t("archive.title"), question):
            self._snapshot_step("archive.snap.restoring", lambda archive: archive.restore_snapshot(look.name),
                                self._restored)

    def _restored(self, done: Any) -> None:
        text = self._t("archive.snap.restored", name=done.name, entries=done.entries, copies=done.copies)
        if done.backup:
            text += " " + self._t("archive.snap.backup", backup=done.backup)
        self._tell("information", text)
        self.refresh()

    # --- the archive as a file (`ditto archive export --format file`, `import`, `files`, `remove-file`) -------------

    def _file_step(self, text: str, work: Callable[[Any], Any], then: Callable[[Any], None]) -> None:
        self._snapshot_step(text, work, then, "archive.file.failed")

    def export_file(self) -> None:
        """Writes the whole archive as one signed file into the folder the person chooses."""
        target = QFileDialog.getExistingDirectory(self, self._t("archive.file.export.to"))
        if not target:
            return
        framework = self.framework

        def work(archive: Any) -> Any:
            from orchestrator.Core import archive_file
            from orchestrator.Core.person_keys import user_keys
            key = user_keys(framework.secrets_manager).signing_key()
            return archive_file.write(archive.entries(kind=""), Path(target), key)

        def written(done: Any) -> None:
            self._tell("information", self._t("archive.file.exported", path=str(done.path), entries=done.entries,
                                              copies=done.copies))
        self._file_step("archive.file.exporting", work, written)

    def import_file(self) -> None:
        """The person chooses a file, sees who signed it and what each entry would do, and decides."""
        from orchestrator.Core import archive_file
        chosen, _kind = QFileDialog.getOpenFileName(self, self._t("archive.file.choose"), "",
                                                    f"{self._t('archive.file.kind')} (*{archive_file.SUFFIX})")
        if not chosen:
            return

        def look(archive: Any) -> Any:
            data = archive_file.load(Path(chosen))
            return data, archive.look_at_file(data)
        self._file_step("archive.file.reading", look, self._ask_import)

    def _ask_import(self, found: Any) -> None:
        from orchestrator.gui.archive_import_dialog import ArchiveImportDialog
        data, look = found
        dialog = ArchiveImportDialog(look, self, self.lang)
        try:
            yes = dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            dialog.deleteLater()
        if yes:
            self._file_step("archive.file.taking", lambda archive: archive.take_file(data), self._taken)

    def _taken(self, done: Any) -> None:
        from orchestrator.gui.archive_import_dialog import count_lines
        lines = [self._t("archive.file.taken", name=done.look.name), *count_lines(done.look, self.lang)]
        if done.backup:
            lines.append(self._t("archive.snap.backup", backup=done.backup))
        self._tell("information", "\n".join(lines))
        self.refresh()

    def remove_file(self) -> None:
        """The person chooses a file of another computer whose statements the archive still holds unchecked, and after a
        yes (No by default) everything it brought goes."""
        from orchestrator.Core.archive_foreign import files
        self._file_step("archive.loading", lambda archive: files(archive.entries()), self._choose_file)

    def _choose_file(self, found: List[Any]) -> None:
        if not found:
            self._tell("information", self._t("archive.file.none"))
            return
        labels = [self._t("archive.file.item", name=f.name, alone=f.alone, beside=f.beside) for f in found]
        label, chosen = QInputDialog.getItem(self, self._t("archive.title"), self._t("archive.file.which"), labels, 0,
                                             False)
        if not chosen or label not in labels:
            return
        file = found[labels.index(label)]
        if ask(self, self._t("archive.title"), self._t("archive.file.remove.ask", name=file.name, alone=file.alone,
                                                       confirmed=file.confirmed, beside=file.beside)):
            self._file_step("archive.file.removing", lambda archive: archive.forget_file(file.name), self._removed)

    def _removed(self, done: Any) -> None:
        self._tell("information", self._t("archive.file.removed", name=done.name, removed=done.removed,
                                          changed=done.changed)
                   + " " + self._t("archive.snap.backup", backup=done.backup))
        self.refresh()

    def ask_expert(self) -> None:
        """Ask the Expert... for the selected unconfirmed entry (`ditto archive ask-expert`; gui/expert_dialog.py);
        the list is read again after an acceptance."""
        from orchestrator.gui.expert_dialog import ask_expert
        entry = self.selected_entry()
        if entry is None:
            self._tell("information", self._t("archive.select_first"))
            return
        if ask_expert(self, self.framework, entry, self.lang).accepted_entry is not None:
            self.refresh()

    # --- the model ranking (`ditto archive ranking`) ------------------------------------------------------------------

    def show_ranking(self) -> None:
        """The ranking kept on this computer, as `ditto archive ranking` prints it."""
        from orchestrator.Core import model_ranking
        kept = model_ranking.load(model_ranking.state_dir_of(self.framework))
        self.lbl_ranking.setText("\n".join(model_ranking.summary_lines(kept, lang=self.lang)))

    def fetch_ranking(self) -> None:
        """Fetch: the chosen source on this click only (the person's; off the GUI thread), kept on this computer."""
        from orchestrator.Core import model_ranking
        source = self.cb_ranking_source.currentData()
        self.btn_ranking_fetch.setEnabled(False)
        self.lbl_ranking.setText(self._t("archive.ranking.fetching"))

        def finished(ok: bool, value: Any) -> None:
            self.btn_ranking_fetch.setEnabled(True)
            self.show_ranking()
            if not ok:
                self._tell("warning", self._t("archive.ranking.failed", reason=one_line(value, self.lang)))
        self._start(lambda: model_ranking.fetch_for_person(self.framework, source, "gui"), finished)

    # --- the expert (`ditto archive expert`) --------------------------------------------------------------------------

    def show_expert(self) -> None:
        """The expert set now and its check (off the GUI thread: the check resolves Ditto's model)."""
        from orchestrator.Core import archive_expert
        self._start(lambda: archive_expert.check_for(self.framework),
                    lambda ok, value: self.lbl_expert.setText("\n".join(value.lines(self.lang)) if ok
                                                              else one_line(value, self.lang)))

    def show_balance(self, refresh: bool = False) -> None:
        """The balance of the expert's account with its euro value (off the GUI thread: it may ask the provider and
        the ECB); Refresh is the person's request for a fresh one, at most as often as the rules allow."""
        from orchestrator.Core import account_balance, ecb_rates
        from orchestrator.Core.model_ranking import state_dir_of
        framework, lang = self.framework, self.lang or current_language()
        self.btn_balance_refresh.setEnabled(False)
        self.lbl_balance.setText(self._t("archive.balance.reading"))

        def read():
            balances = account_balance.balances_for(framework, "gui", refresh=refresh)
            rates = ecb_rates.rates_for(state_dir_of(framework), account_balance.currencies_of(balances),
                                        config=getattr(framework, "config", None), refresh=refresh)
            return account_balance.lines(balances, rates, lang)

        def finished(ok: bool, value: Any) -> None:
            self.btn_balance_refresh.setEnabled(True)
            self.lbl_balance.setText("\n".join(value) if ok else self._t("archive.balance.failed",
                                                                          reason=one_line(value, self.lang)))
        self._start(read, finished)

    def set_expert(self) -> None:
        """Set Expert: the model typed (empty: none) and the effort chosen, through the one writer the CLI uses."""
        from orchestrator.Core import archive_expert
        model, effort = self.edt_expert.text().strip(), self.cb_expert_effort.currentData() or ""
        self.btn_expert_set.setEnabled(False)

        def finished(ok: bool, value: Any) -> None:
            self.btn_expert_set.setEnabled(True)
            if not ok:
                self._tell("warning", self._t("archive.expert.refused", reason=one_line(value, self.lang)))
            self.show_expert()
            self.show_balance()   # the new expert's account
        self._start(lambda: archive_expert.set_expert(self.framework, model, effort, "gui"), finished)

    # --- the level (`ditto archive level`) -----------------------------------------------------------------------------

    def apply_answers(self, on: bool) -> None:
        """Whether Ditto's answers teach the archive (`ditto archive answers`): the one function of the CLI."""
        try:
            saved = answer_facts.set_enabled(self.framework.config, on)
        except ValueError as e:
            self.chk_answers.setChecked(answer_facts.enabled(self.framework.config))
            self._tell("warning", one_line(e))
            return
        self.lbl_state.setText(self._t("archive.answers.on" if on else "archive.answers.off"))
        if not saved:
            self._tell("warning", self._t("archive.answers.not_saved"))

    def apply_level(self) -> None:
        """Writes the chosen level with the one function the CLI uses (the person's setting, never an AI's)."""
        from orchestrator.Core.ditto_archive import set_level
        level = self.cb_level.currentData()
        try:
            saved = set_level(self.framework.config, level)
        except ValueError as e:
            self._tell("warning", one_line(e))
            return
        self.lbl_state.setText(self._t("archive.level.saved", level=self._t(f"archive.level.{level}")))
        if not saved:
            self._tell("warning", self._t("archive.level.not_saved"))
        self.refresh()
