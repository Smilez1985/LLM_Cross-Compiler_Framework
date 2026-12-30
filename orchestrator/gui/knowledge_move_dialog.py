#!/usr/bin/env python3
"""
The move of the person's knowledge base into the store service llmcf-store in the GUI, part (2d-3a) of step 2 of the
account llmcf (docs/DESIGN.md, Secrets, sign-in and accounts, step (2d); decision round 156), the same way as `llm-cli
knowledge move` (store_service/move_flow.py does the work, this window only asks and shows):

- what moves, and the yes to the service's embedding model when it is not on this computer yet (a tick box; nothing
  moves without it);
- the choice per old snapshot in the person's own folder (keep, recompute in the service, take over as it is; keep is
  the default: one kept stays in the person's folder and can move or be deleted later);
- [Start the move]: the move in a worker thread that reports through the one WorkerRelay, with its progress;
- after a move that succeeded, [Delete the old copy...]: the deletion plan of the old copy in the person's own folder
  ("No" is the default), now or later in Tools > Knowledge Snapshots...

Part (2d-3c), the move started by itself: at the first start of the GUI after the update, `offer_move_at_start` opens
this window by itself (with one line saying so) whenever the move is offered here and the person has not answered no.
Closing it without starting the move is that no (kept by store_service/move_flow.decline_at_start, so it is not asked
at start again); a move that began and failed is no answer and the window opens again at the next start.

With `snapshots` the window moves only those old snapshots (after the move: Tools > Knowledge Snapshots... > Move
ticked into llmcf-store...), as `llm-cli knowledge snapshots move-old`.

The vault's move (part 3e-3 of step 3, decision round 160; store_service/vault_move_flow.py does the work) and the
records' (part 4e-3 of step 4, decision round 162; store_service/records_move_flow.py) use this window too: when more
than one move is due at start, the one window offers them all, each with its tick box, and runs the knowledge base's
first, then the vault's, then the records'; a no is kept for each apart (closed without starting: all; one unticked:
that one). When only one is due, or the person opens one of them (Security > Secrets... or Help > Framework Log... >
Move into llmcf-store...), only that one is shown.

Every text is plain text.
"""

import threading
from typing import Any, Dict, List, Optional, Sequence, Set

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from orchestrator.Core.deletion import size_text
from orchestrator.gui.plain import error_text
from orchestrator.utils.localization import current_language, ui_text
from orchestrator.utils.said import say

KEEP = "keep"
WAYS = (KEEP, "recompute", "as_is")
KNOWLEDGE, VAULT, RECORDS = "knowledge", "vault", "records"   # the moves this window can hold, in the order they run
MOVES = (KNOWLEDGE, VAULT, RECORDS)
_OLD = {KNOWLEDGE: "old.copy", VAULT: "old.vault", RECORDS: "old.records"}   # the texts of the old copy's deletion


def _plain(text: str) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def delete_old_copy(parent: Optional[QWidget], framework: Any, lang: Optional[str] = None,
                    what: str = KNOWLEDGE) -> bool:
    """The old copy in the person's own folder after the move (`what`: of the knowledge base, the vault or the
    records): its deletion plan in the deletion dialog ("No" is the default), then the flow's delete_old_copy
    (the trash or for good, audited) only on the person's yes. True when everything the person accepted is gone."""
    from orchestrator.Core.deletion import PlanChanged
    from orchestrator.Core.trash import Trash
    from orchestrator.gui.deletion_dialog import ask_deletion
    from orchestrator.gui.plain import one_line, plain_box
    flow = _flow(what)
    lang = lang or current_language()
    title = ui_text(f"{_OLD[what]}.title", lang)
    plan = flow.old_copy_plan(framework)
    if plan is None:
        plain_box(parent, "information", title, ui_text(f"{_OLD[what]}.none", lang))
        return False
    accepted = ask_deletion(parent, plan, title=title, lang=lang)
    if accepted is None:
        return False
    audit = getattr(getattr(framework, "tool_registry", None), "audit", None)
    try:
        result = flow.delete_old_copy(framework, accepted, trash=Trash.for_framework(framework), audit=audit)
    except PlanChanged:
        plain_box(parent, "warning", title, ui_text("deletion.changed", lang))
        return False
    except (PermissionError, RuntimeError) as e:
        plain_box(parent, "warning", title, ui_text("deletion.failed", lang, reason=one_line(e)))
        return False
    done = "deletion.done.trash" if accepted.mode == "trash" else "deletion.done.permanent"
    lines = [ui_text(done, lang, name=one_line(name)) for name in result.deleted]
    lines += [ui_text("old.copy.kept", lang, name=one_line(name), reason=one_line(problem))
              for name, problem in result.problems.items()]
    lines += [ui_text("deletion.remaining", lang, name=title, path=path) for path in result.remaining]
    plain_box(parent, "information" if result.done else "warning", title, "\n".join(lines))
    return result.done


def _flow(what: str) -> Any:
    """The flow of a move, without a window (store_service)."""
    from orchestrator.store_service import move_flow, records_move_flow, vault_move_flow
    return {KNOWLEDGE: move_flow, VAULT: vault_move_flow, RECORDS: records_move_flow}[what]


class KnowledgeMoveDialog(QDialog):
    """The move into llmcf-store (module text); with `snapshots` only those old snapshots move. `moves`: what the window
    offers (of MOVES)."""

    def __init__(self, framework: Any, parent=None, lang: Optional[str] = None,
                 snapshots: Optional[Sequence[str]] = None, at_start: bool = False,
                 moves: Sequence[str] = (KNOWLEDGE,)):
        super().__init__(parent)
        from orchestrator.store_service import move_flow
        self.framework = framework
        self.lang = lang or current_language()
        self.only_snapshots = snapshots is not None
        self.setWindowTitle(self._t("move.title"))
        self.resize(820, 440)
        knowledge = KNOWLEDGE in moves
        self.offer = move_flow.offer(framework) if knowledge and not self.only_snapshots else None
        # the moves that need nothing but the person's yes, each with its offer (None: not offered here now)
        self.offers: Dict[str, Any] = {what: _flow(what).offer(framework) for what in (VAULT, RECORDS)
                                       if what in moves and not self.only_snapshots}
        layout = QVBoxLayout(self)
        if self.only_snapshots:
            wanted = list(snapshots or ())
            self.old = [s for s in move_flow.old_snapshots(framework) if s.name in wanted]
            intro = self._t("old.snapshots.way")
        elif self.offer is None:
            self.old = []
            intro = (move_flow.why_not(framework) or self._t("move.failed", reason="-")) if knowledge else ""
        else:
            self.old = list(self.offer.old_snapshots)
            intro = self._t("move.intro", store=self.offer.store, size=size_text(self.offer.own_bytes, self.lang))
        shown = self.shown()
        several = len(shown) > 1
        if at_start and shown:
            self.at_start = _plain(self._t("move.at_start.several" if several else "move.at_start"
                                           if shown[0] == KNOWLEDGE else f"{shown[0]}.move.at_start"))
            self.at_start.setObjectName("lbl_knowledge_move_at_start")
            layout.addWidget(self.at_start)
        self.ticks = {what: QCheckBox(self._t(f"move.tick.{what}"), self) for what in MOVES}
        for what, tick in self.ticks.items():
            tick.setObjectName(f"chk_move_{what}")
            tick.setChecked(True)   # [Start the move] is the yes; without a tick a move stays out of it
            tick.setVisible(several and what in shown)
        self.intro = _plain(intro)
        self.intro.setVisible(bool(intro))
        layout.addWidget(self.ticks[KNOWLEDGE])
        layout.addWidget(self.intro)
        self.model = QCheckBox(self._t("move.model", gb=f"{getattr(self.offer, 'download_gb', 0.0):.1f}"), self)
        self.model.setObjectName("chk_knowledge_move_model")
        self.model.setChecked(False)   # the download is the person's yes
        self.model_needed = bool(getattr(self.offer, "download_needed", False))
        self.model.setVisible(self.model_needed)
        layout.addWidget(self.model)
        self.snapshot_note = _plain(self._t("move.snapshots"))
        self.snapshot_note.setVisible(bool(self.old) and not self.only_snapshots)
        layout.addWidget(self.snapshot_note)
        self.table = QTableWidget(len(self.old), 4, self)
        self.table.setObjectName("tbl_knowledge_move_snapshots")
        self.table.setHorizontalHeaderLabels([self._t("snapshots.col.name"), self._t("snapshots.col.taken"),
                                              self._t("snapshots.col.size"), self._t("move.title")])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.ways: List[QComboBox] = []
        for row, snap in enumerate(self.old):
            for column, value in enumerate((snap.name, snap.taken, size_text(snap.size_bytes, self.lang))):
                self.table.setItem(row, column, QTableWidgetItem(value))
            way = QComboBox(self.table)
            for key in WAYS[1:] if self.only_snapshots else WAYS:
                way.addItem(self._t(f"move.way.{key}"), key)
            self.ways.append(way)
            self.table.setCellWidget(row, 3, way)
        self.table.setVisible(bool(self.old))
        layout.addWidget(self.table)
        self.intros: Dict[str, QLabel] = {}
        for what in (VAULT, RECORDS):
            offer = self.offers.get(what)
            label = self.intros[what] = _plain("")
            label.setObjectName(f"lbl_{what}_move")
            if offer is None and what in moves:
                label.setText(_flow(what).why_not(framework) or self._t("move.failed", reason="-"))
            elif what == VAULT and offer is not None:
                label.setText(self._t("vault.move.intro", n=offer.count, file=offer.file))
            elif offer is not None:
                label.setText(self._t("records.move.intro", size=size_text(offer.own_bytes, self.lang)))
            label.setVisible(what in moves)
            layout.addWidget(self.ticks[what])
            layout.addWidget(label)
        self.progress = _plain("")
        self.progress.setObjectName("lbl_knowledge_move_progress")
        layout.addWidget(self.progress)
        self.result_label = _plain("")
        self.result_label.setObjectName("lbl_knowledge_move_result")
        layout.addWidget(self.result_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        self.btn_start = QPushButton(self._t("move.start.snapshots" if self.only_snapshots else "move.start")
                                     .replace("&", "&&"), self)
        self.btn_start.setObjectName("btn_knowledge_move_start")
        self.btn_start.setEnabled(self.only_snapshots and bool(self.old) or bool(shown))
        self.btn_old = QPushButton(self._t("old.copy.delete").replace("&", "&&"), self)
        self.btn_old.setObjectName("btn_knowledge_move_old_copy")
        self.old_buttons = {KNOWLEDGE: self.btn_old}   # offered after a move that succeeded
        for what in (VAULT, RECORDS):
            button = self.old_buttons[what] = QPushButton(self._t(f"{_OLD[what]}.delete").replace("&", "&&"), self)
            button.setObjectName(f"btn_{what}_move_old_copy")
        self.btn_start.clicked.connect(self.start)
        for button in (self.btn_start, *self.old_buttons.values()):
            button.setAutoDefault(False)
            buttons.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        for what, button in self.old_buttons.items():
            button.clicked.connect(lambda _=False, what=what: self._delete_old(what))
            button.setVisible(False)   # after addButton, which shows it
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.done_moves: Dict[str, dict] = {}     # the service's marker of each move that is done
        self.began: Set[str] = set()              # the moves that began (of MOVES; not only old snapshots)
        self._token: Optional[object] = None      # the running move (one at a time)
        self._step: Optional[object] = None       # its progress lines
        from orchestrator.gui.worker_relay import worker_relay
        worker_relay().done.connect(self._relayed, Qt.ConnectionType.QueuedConnection)

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    @property
    def moved(self) -> Optional[dict]:
        """The service's marker of the knowledge base's move, None while it did not move here."""
        return self.done_moves.get(KNOWLEDGE)

    def shown(self) -> List[str]:
        """The moves the window offers, in the order they run."""
        offers = {KNOWLEDGE: self.offer, **self.offers}
        return [what for what in MOVES if offers.get(what) is not None]

    def chosen(self) -> List[tuple]:
        """(name, way) of every old snapshot that moves (not kept), in the listed order."""
        return [(snap.name, str(way.currentData())) for snap, way in zip(self.old, self.ways)
                if way.currentData() != KEEP]

    def _taken(self) -> List[str]:
        """The moves [Start the move] runs now: offered, ticked and not done, the knowledge base's first."""
        return [what for what in self.shown() if what not in self.done_moves and self.ticks[what].isChecked()]

    def start(self) -> None:
        """The move (or only the old snapshots) in a worker thread; nothing without the model's yes when it is
        needed."""
        if self._token is not None:
            return
        taken = self._taken()
        if not taken and not self.only_snapshots:
            self.result_label.setText(self._t("move.nothing_ticked"))
            return
        knowledge = KNOWLEDGE in taken
        if knowledge and self.model_needed and not self.model.isChecked():
            self.result_label.setText(self._t("move.model_needed"))
            return
        from orchestrator.gui.worker_relay import worker_relay
        from orchestrator.store_service import move_flow
        token, step = object(), object()
        self._token, self._step = token, step
        self.began.update(taken)
        self.btn_start.setEnabled(False)
        for tick in self.ticks.values():
            tick.setEnabled(False)
        self.result_label.setText("")
        relay, framework = worker_relay(), self.framework
        model = self.model_needed
        chosen = self.chosen()
        lang = self.lang

        only_snapshots = self.only_snapshots

        def report(phase: str, done: int, total: int) -> None:
            relay.done.emit(step, move_flow.phase_text(phase, done, total))

        def move_other(what: str, lines: List[str]) -> Optional[dict]:
            """The vault's or the records' move, on its own: it also runs when one before it failed."""
            from orchestrator.gui.plain import one_line
            from orchestrator.store_service import records_move_flow, vault_move_flow
            flow = _flow(what)
            try:
                found = flow.run_move(framework, lambda phase, done, total: relay.done.emit(
                    step, flow.phase_text(phase, done, total)))
            except Exception as e:  # noqa: BLE001 - the window must hear of every end
                told = (move_flow.NoMove, vault_move_flow.VaultMoveFailed, records_move_flow.RecordsMoveFailed)
                reason = error_text(e) if isinstance(e, told) else type(e).__name__
                lines.append(ui_text(f"{what}.move.failed", lang, reason=one_line(reason)))
                return None
            count = records_move_flow.moved_count(found) if what == RECORDS else found.get("count", 0)
            lines.append(ui_text(f"{what}.move.done", lang, n=count))
            left_out = records_move_flow.not_taken_text(found) if what == RECORDS else ""
            if left_out:
                lines.append(ui_text("records.move.not_taken", lang, what=one_line(left_out)))
            return found

        def work() -> None:
            lines: List[str] = []
            markers = {KNOWLEDGE: move_knowledge(lines) if knowledge or only_snapshots else None}
            for what in taken:
                if what != KNOWLEDGE:
                    markers[what] = move_other(what, lines)
            relay.done.emit(token, {"markers": markers, "lines": lines})

        def move_knowledge(lines: List[str]) -> Optional[dict]:
            from orchestrator.gui.plain import one_line
            from orchestrator.rag.errors import KnowledgeBaseError
            marker = None
            try:
                if not only_snapshots:
                    if model:
                        relay.done.emit(step, ui_text("move.model.preparing", lang))
                        if not move_flow.prepare_model(framework):
                            raise KnowledgeBaseError(say("storesvc.model_not_ready"))
                    marker = move_flow.run_move(framework, report)
                    points = sum(int(n) for n in dict(marker.get("points") or {}).values())
                    lines.append(ui_text("move.done", lang, points=points, snapshot=marker.get("snapshot") or "-"))
                    if marker.get("settings_carried"):
                        lines.append(ui_text("move.settings", lang, files=marker["settings_carried"]))
            except Exception as e:  # noqa: BLE001 - the window must hear of every end (MoveFailed, NoMove, ...)
                reason = error_text(e) if isinstance(e, (KnowledgeBaseError, move_flow.NoMove)) else type(e).__name__
                lines.append(ui_text("move.failed", lang, reason=one_line(reason)))
                return None
            for name, way in chosen:
                try:
                    found = move_flow.move_old_snapshot(framework, name, way, "gui", report)
                    lines.append(ui_text("move.snapshot.done", lang, name=name, moved_as=found.get("moved_as") or name))
                except Exception as e:  # noqa: BLE001 - each snapshot on its own; the others still move
                    reason = error_text(e) if isinstance(e, (KnowledgeBaseError, ValueError, PermissionError,
                                                      move_flow.NoMove)) else type(e).__name__
                    lines.append(ui_text("move.snapshot.failed", lang, name=name, reason=one_line(reason)))
            return marker
        threading.Thread(target=work, name="knowledge-move", daemon=True).start()

    def _relayed(self, token: object, result: Any) -> None:
        if token is self._step and self._token is not None:
            self.progress.setText(str(result))
            return
        if token is not self._token:
            return
        self._token = self._step = None
        self.progress.setText("")
        lines = list(result.get("lines") or [])
        self.done_moves.update({what: marker for what, marker in (result.get("markers") or {}).items() if marker})
        for what, button in self.old_buttons.items():
            offered = what in self.done_moves and _flow(what).old_copy_plan(self.framework) is not None
            button.setVisible(offered)
            if offered:
                lines.append(self._t("move.old_copy.offer" if what == KNOWLEDGE else f"{what}.move.old.offer"))
        self.result_label.setText("\n".join(lines))
        left = {what for what in self.shown() if what not in self.done_moves and not _flow(what).moved(self.framework)}
        for what, tick in self.ticks.items():
            tick.setEnabled(what in left)
        self.btn_start.setEnabled(bool(left))

    def _delete_old(self, what: str) -> None:
        if delete_old_copy(self, self.framework, self.lang, what):
            self.old_buttons[what].setVisible(False)


def offer_move_at_start(window, lang: Optional[str] = None) -> Optional[dict]:
    """At the start of the GUI (parts 2d-3c, 3e-3 and 4e-3): the move's window opens by itself with every move that is
    offered here and to which the person has not answered no (due_at_start of each flow). A move that was not started in it
    is a no to that move, which is kept: it is not offered at start again. The service's marker when the knowledge base
    moved, else None; never raises."""
    framework = getattr(window, "framework", None)
    try:
        due = [what for what in MOVES if framework is not None and _flow(what).due_at_start(framework)]
        if not due:
            return None
        dialog = KnowledgeMoveDialog(framework, window, lang=lang, at_start=True, moves=due)
        shown = dialog.shown()
        if not shown:   # no longer offered (the service stopped answering): asked at the next start
            dialog.deleteLater()
            return None
        dialog.exec()
        for what in shown:
            if what not in dialog.began:
                _flow(what).decline_at_start()
        return dialog.moved
    except Exception:  # noqa: BLE001 - the move at start never stops the GUI's start
        import logging
        logging.getLogger(__name__).debug("The move at start was not offered.", exc_info=True)
        return None


def run_move_dialog(parent, framework: Any, lang: Optional[str] = None,
                    snapshots: Optional[Sequence[str]] = None) -> Optional[dict]:
    """Opens the move's window (module text); the service's marker when the knowledge base moved, else None."""
    dialog = KnowledgeMoveDialog(framework, parent, lang=lang, snapshots=snapshots)
    dialog.exec()
    return dialog.moved


def run_one_move_dialog(parent, framework: Any, what: str, lang: Optional[str] = None) -> Optional[dict]:
    """Opens the window for one move alone (VAULT, RECORDS); the service's marker when it is done, else None."""
    dialog = KnowledgeMoveDialog(framework, parent, lang=lang, moves=(what,))
    dialog.exec()
    return dialog.done_moves.get(what)


__all__ = ["KNOWLEDGE", "KnowledgeMoveDialog", "MOVES", "RECORDS", "VAULT", "delete_old_copy", "offer_move_at_start",
           "run_move_dialog", "run_one_move_dialog"]
