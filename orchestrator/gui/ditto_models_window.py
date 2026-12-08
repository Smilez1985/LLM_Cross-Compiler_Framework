#!/usr/bin/env python3
"""
Ditto > Local Models...: `llm-cli ditto models list` and `llm-cli ditto models download [TIER]` by mouse (W1').

The table shows every tier of Ditto's pinned model catalogue with its file, size, licence, whether it is downloaded,
and which one is recommended for this computer (and why), chosen earlier for the local server, only on request or not
pinned: runtime/ditto_models.models_overview, the same call as the CLI. "Download the recommended model..." and
"Download selected..." download at the pinned revision with LocalLLMRuntime.download_model (size and sha256 checked),
after the CLI's question with repo, file, licence, size and folder ("No" is the default button).

Reading the catalogue probes the hardware, and a download takes minutes: both run in a plain worker thread whose
progress and result come back on the application's worker relay. "Download the recommended model..." takes the
recommendation the window shows (read with the list, so no probe runs on the GUI thread) and is off until it is read;
when a tier was chosen earlier for the local server it reads "Download the chosen model..." and takes that tier, the
model a plain start loads (as `ditto models download` without a tier does). Cancel stops a download between two pieces and keeps
the `.part` file for a later resume. A 2-bit tier is offered to Ditto only after it passed the measurement on this
computer (runtime/tier_advice.py): the label above the table then says recommended, usable, a candidate to evaluate or
failed, the Note column says the same per tier, and "Evaluate first..." opens Ditto > Evaluation... with that tier
and the measurement chosen (`llm-cli ditto eval --measure --tier TIER` by mouse). Closing the window hides it; a running download goes on and the window shows it
again when it is opened. A download is a task of Ditto's local runtime: it waits while another one runs (a build,
a server start or a download in Ditto > Local Runtime... or the AI settings), and they wait for it
(runtime_mode_box.job_begins). Every text is plain text; the person sees the full models folder; nothing goes to
an AI.
"""

import threading
import time
from typing import Any, Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QProgressBar, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from orchestrator.gui.plain import ask, button_text, one_line, plain_box, plain_label
from orchestrator.gui.runtime_mode_box import job_begins, job_ends, job_running
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.runtime.ditto_models import gib, model_to_download, models_overview
from orchestrator.utils.localization import current_language, ui_text

COLUMNS = ("tier", "file", "size", "license", "status", "note")
PROGRESS_EVERY = 0.2   # seconds between two progress updates on the GUI thread


class LocalModelsWindow(QDialog):
    """Ditto's model catalogue with Download (the recommended tier or the selected one)."""

    def __init__(self, framework: Any, parent: Optional[QWidget] = None,
                 runtime_factory: Optional[Callable[[], Any]] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.setObjectName("dlg_ditto_models")
        self.framework = framework
        self.lang = lang or current_language()
        self._factory = runtime_factory or self._runtime
        self.view: Any = None
        self._load_token: Optional[object] = None
        self._job: Optional[object] = None          # the token of the running download (one at a time)
        self._progress_token: Optional[object] = None
        self._stop = threading.Event()
        self.setWindowTitle(self._t("ditto_models.title"))
        self.resize(980, 460)

        layout = QVBoxLayout(self)
        self.lbl_intro = plain_label("", self)
        layout.addWidget(self.lbl_intro)
        self.lbl_recommended = plain_label("", self)
        self.lbl_recommended.setObjectName("lbl_ditto_models_recommended")
        layout.addWidget(self.lbl_recommended)
        self.table = QTableWidget(0, len(COLUMNS), self)
        self.table.setObjectName("tbl_ditto_models")
        self.table.setHorizontalHeaderLabels([self._t(f"ditto_models.col.{c}") for c in COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, stretch=1)
        # The server's memory budget with the KV-cache choice (`ditto cache`; the same group as in the AI settings).
        from orchestrator.gui.prompt_cache_box import PromptCacheBox
        self.prompt_cache = PromptCacheBox(framework, self, runtime_factory=self._factory, lang=self.lang)
        layout.addWidget(self.prompt_cache)

        self.progress = QProgressBar(self)
        self.progress.setObjectName("pb_ditto_models")
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.lbl_busy = plain_label("", self)
        self.lbl_busy.setObjectName("lbl_ditto_models_busy")
        layout.addWidget(self.lbl_busy)

        row = QHBoxLayout()
        self.btn_recommended = self._button("ditto_models.download_recommended",
                                            "btn_ditto_models_download_recommended", self.download_recommended)
        self.btn_recommended.setEnabled(False)   # on once the list (with the recommendation) is read
        self.btn_download = self._button("ditto_models.download", "btn_ditto_models_download", self.download_selected)
        self.btn_refresh = self._button("ditto_models.refresh", "btn_ditto_models_refresh", self.refresh)
        self.btn_evaluate = self._button("ditto_models.evaluate", "btn_ditto_models_evaluate", self.evaluate_first)
        self.btn_evaluate.setEnabled(False)   # on once the list (with the advice) is read
        self.btn_cancel = self._button("ditto_models.cancel", "btn_ditto_models_cancel", self.cancel)
        self.btn_cancel.setVisible(False)
        self.btn_close = self._button("ditto_models.close", "btn_ditto_models_close", self.close)
        for button in (self.btn_recommended, self.btn_download, self.btn_evaluate, self.btn_refresh):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_close)
        layout.addLayout(row)
        worker_relay().done.connect(self._on_relay, Qt.ConnectionType.QueuedConnection)
        self.refresh()

    # --- building blocks --------------------------------------------------------------------------------------------

    def _t(self, key: str, **values: Any) -> str:
        return ui_text(key, self.lang, **values)

    def _button(self, key: str, name: str, slot: Callable[[], Any]) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: slot())
        return button

    def _runtime(self) -> Any:
        from orchestrator.runtime.llama_server import LocalLLMRuntime
        return LocalLLMRuntime.from_framework(self.framework)   # the models folder the CLI and Ditto use

    def _tell(self, kind: str, text: str) -> None:
        plain_box(self, kind, self._t("ditto_models.title"), text)

    def _start(self, work: Callable[[], Any], name: str) -> object:
        """Runs `work` in a worker thread; its result (or the exception) comes back on the relay with the token."""
        token, relay = object(), worker_relay()

        def run() -> None:
            try:
                result: Any = (True, work())
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                result = (False, e)
            relay.done.emit(token, result)

        threading.Thread(target=run, name=name, daemon=True).start()
        return token

    # --- the list (`ditto models list`) -----------------------------------------------------------------------------

    def refresh(self) -> None:
        """Reads the catalogue and the recommendation again (in a worker thread: it probes the hardware)."""
        self.lbl_recommended.setText(self._t("ditto_models.loading"))
        factory = self._factory
        self._load_token = self._start(lambda: models_overview(factory()), "ditto-models-list")

    def _show(self, view: Any) -> None:
        self.view = view
        self.lbl_intro.setText(self._t("ditto_models.intro", folder=str(view.folder)))
        key = {"usable": "ditto_models.usable", "candidate": "ditto_models.candidate",
               "failed": "ditto_models.failed_here"}.get(getattr(view, "state", "recommended"),
                                                         "ditto_models.recommended")
        text = self._t(key, tier=one_line(view.recommended.tier), why=one_line(view.why))
        if view.preferred and view.preferred != view.recommended.tier:
            text += "\n" + self._t("ditto_models.chosen", tier=one_line(view.preferred))
        self.lbl_recommended.setText(text)
        # Without a selection the download is the model a plain start loads: the tier chosen earlier, if any.
        self.btn_recommended.setText(button_text(self._t(
            "ditto_models.download_chosen" if view.preferred else "ditto_models.download_recommended")))
        selected = self.selected_tier() or view.recommended.tier
        self.table.setRowCount(len(view.rows))
        for index, row in enumerate(view.rows):
            m = row.model
            cells = (m.tier, m.file, gib(m.size), m.license, self._t(f"ditto_models.state.{row.state}"),
                     ", ".join(self._t(f"ditto_models.note.{note}") for note in row.notes()))
            for column, value in enumerate(cells):
                item = QTableWidgetItem(one_line(value))
                item.setData(Qt.ItemDataRole.UserRole, m.tier)
                self.table.setItem(index, column, item)
            if m.tier == selected:
                self.table.selectRow(index)
        self.btn_recommended.setEnabled(self._job is None)
        self.btn_evaluate.setEnabled(True)

    def selected_tier(self) -> Optional[str]:
        items = self.table.selectedItems()
        return items[0].data(Qt.ItemDataRole.UserRole) if items else None

    # --- evaluate first (`ditto eval --measure --tier TIER`) ---------------------------------------------------------

    def evaluation_tier(self) -> Optional[str]:
        """The tier "Evaluate first..." measures: the selected tier when it is a 2-bit tier, else the advice's
        candidate (or failed tier); None when there is nothing to evaluate."""
        view = self.view
        if view is None:
            return None
        selected = self.selected_tier()
        for row in view.rows:
            if row.tier == selected and getattr(row.model, "needs_eval", False):
                return row.tier
        if getattr(view, "state", "recommended") in ("candidate", "failed", "usable") or \
                getattr(view.recommended, "needs_eval", False):
            return view.recommended.tier
        return None

    def evaluate_first(self) -> Optional[Any]:
        """Opens Ditto > Evaluation... with the tier and the measurement chosen; the person starts it there."""
        if self.view is None:
            self._tell("information", self._t("ditto_models.loading"))
            return None
        tier = self.evaluation_tier()
        if tier is None:
            self._tell("information", self._t("ditto_models.evaluate.none"))
            return None
        window = self._open_evaluation()
        if window is not None:
            window.preset_measure(tier)
        return window

    def _open_evaluation(self) -> Optional[Any]:
        """The main window's Ditto > Evaluation... (menus/ditto_models.open_eval), or one of its own without one."""
        host = self.parent()
        if host is not None and hasattr(host, "framework"):
            from orchestrator.gui.menus.ditto_models import open_eval
            return open_eval(host)
        from orchestrator.gui.ditto_eval_window import EvaluationWindow
        window = getattr(self, "_evaluation", None)
        if window is None:
            window = self._evaluation = EvaluationWindow(self.framework, self, runtime_factory=self._factory,
                                                         lang=self.lang)
        window.show()
        return window

    # --- download (`ditto models download [TIER]`) ------------------------------------------------------------------

    def download_recommended(self) -> bool:
        return self._download(None)

    def download_selected(self) -> bool:
        tier = self.selected_tier()
        if tier is None:
            self._tell("information", self._t("ditto_models.select_first"))
            return False
        return self._download(tier)

    def _download(self, tier: Optional[str]) -> bool:
        """Asks the CLI's question (repo, file, licence, size, folder; No by default), then downloads in a worker
        thread. True when the download was started. Without a tier it is the tier chosen earlier for the local server,
        else the recommendation the window shows: the recommendation probes the hardware (seconds), so it is read with
        the list in a worker thread, never here."""
        if self._job is not None:
            self._tell("information", self._t("ditto_models.busy"))
            return False
        if job_running():   # one runtime task in the whole GUI: the same model file, the same folder
            self._tell("information", self._t("ditto_runtime.busy"))
            return False
        view = self.view
        if tier is None and view is None:
            self._tell("information", self._t("ditto_models.loading"))
            return False
        chosen = None
        try:
            rt = self._factory()
            if tier is None and view.preferred:   # the model a plain start loads (`ditto models download`)
                model, why, chosen = model_to_download(rt, view.preferred)[0], None, view.preferred
            elif tier is None:
                model, why = model_to_download(rt, view.recommended.tier)[0], view.why
            else:
                model, why = model_to_download(rt, tier)
            ready = rt.model_ready(model)
        except KeyError as e:   # the catalogue changed since the list was read: the known tiers
            self._tell("warning", self._t("ditto_models.failed", reason=one_line(e.args[0] if e.args else e)))
            return False
        except Exception as e:  # noqa: BLE001 - e.g. no per-user folder: plain text
            self._tell("warning", self._t("ditto_models.failed", reason=one_line(e)))
            return False
        if ready:
            self._tell("information", self._t("ditto_models.ready", file=one_line(model.file)))
            return False
        if model.pinned:   # an unpinned model is refused by the download itself, before anything is fetched
            values = dict(repo=one_line(model.repo), file=one_line(model.file), license=one_line(model.license),
                          size=gib(model.size), folder=str(rt.models_dir))
            if chosen is not None:
                question = self._t("ditto_models.question_chosen", tier=one_line(chosen), **values)
            elif why is not None and tier is None and view is not None and not getattr(view, "offered", True):
                # a 2-bit candidate: downloaded to be evaluated, not offered to Ditto yet
                question = self._t("ditto_models.question_candidate", why=one_line(why), **values)
            elif why is not None:
                question = self._t("ditto_models.question_recommended", why=one_line(why), **values)
            else:
                question = self._t("ditto_models.question", **values)
            if not ask(self, self._t("ditto_models.title"), question):
                return False
        return self._run_download(rt, model)

    def _run_download(self, rt: Any, model: Any) -> bool:
        guard = object()
        if not job_begins(guard):   # another runtime task began while the question was open
            self._tell("information", self._t("ditto_runtime.busy"))
            return False
        self._stop = threading.Event()
        stop, relay = self._stop, worker_relay()
        progress_token = self._progress_token = object()
        last = [0.0]

        def progress(name: str, done: int, total: Optional[int]) -> None:
            now = time.monotonic()
            if now - last[0] >= PROGRESS_EVERY or (total and done >= total):
                last[0] = now
                relay.done.emit(progress_token, (name, done, total))

        def download() -> Any:
            try:
                return rt.download_model(model.tier, progress=progress, stop=stop)
            finally:
                job_ends(guard)   # by the worker thread, also when this window is gone

        self._set_busy(True, self._t("ditto_models.downloading", file=one_line(model.file)))
        self._job = self._start(download, "ditto-models-download")
        return True

    def cancel(self) -> None:
        if self._job is not None:
            self._stop.set()
            self.lbl_busy.setText(self._t("ditto_models.cancelling"))

    def _set_busy(self, busy: bool, text: str = "") -> None:
        for button in (self.btn_download, self.btn_refresh):
            button.setEnabled(not busy)
        self.btn_recommended.setEnabled(not busy and self.view is not None)
        self.btn_cancel.setVisible(busy)
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)
        self.lbl_busy.setText(text)

    # --- results from the workers -----------------------------------------------------------------------------------

    def _on_relay(self, token: object, result: Any) -> None:
        if token is self._progress_token and self._job is not None:
            name, done, total = result
            if total:
                self.progress.setRange(0, 1000)
                self.progress.setValue(int(done * 1000 / total))
            self.lbl_busy.setText(self._t("ditto_models.progress", name=one_line(name), done=gib(done),
                                          total=gib(total)))
        elif token is self._load_token:
            self._load_token = None
            ok, value = result
            if ok:
                self._show(value)
            else:
                self.lbl_recommended.setText(self._t("ditto_models.load_failed", reason=one_line(value)))
        elif token is self._job:
            self._job = self._progress_token = None
            self._set_busy(False)
            ok, value = result
            from orchestrator.utils.download import DownloadStopped
            if ok:
                self.lbl_busy.setText(self._t("ditto_models.saved", path=str(value)))
            elif isinstance(value, DownloadStopped):   # the .part file stays for a resume
                self.lbl_busy.setText(self._t("ditto_models.cancelled"))
            else:   # a disk that cannot hold the model in the person's language (disk_plan.person_reason)
                from orchestrator.Core.disk_plan import person_reason
                reason = person_reason(value, self.lang) if isinstance(value, BaseException) else value
                self.lbl_busy.setText(self._t("ditto_models.failed", reason=one_line(reason)))
                self._tell("warning", self.lbl_busy.text())
            self.refresh()

    @property
    def busy(self) -> bool:
        return self._job is not None


__all__ = ["COLUMNS", "LocalModelsWindow"]
