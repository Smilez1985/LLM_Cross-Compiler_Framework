#!/usr/bin/env python3
"""
Ditto > Upstream Issues...: `llm-cli upstream search`, `issue`, `pull`, `rules` and `pr` by mouse (GUI parity;
DESIGN, the round-135 row, DESIGN round 136).

The person searches the issues and pull requests of the manifest's GitHub repositories (one chosen, or the three the
manifest ranks first for the question), reads one issue with its comments, a pull request's changed files and diff, or a
repository's contribution rules. The same functions decide what is sent and where as for the command line and Ditto's
tool search_upstream (github_upstream.target: the question through the privacy filter, only the manifest's
repositories). Every text that comes back is a stranger's and is shown as plain text, never as rich text or a page.

Each read runs in a plain worker thread whose result comes back on the application's worker relay; the window stays
usable. The tab Read writes nothing to GitHub and stores nothing. The token is entered in Security > Secrets...
(github_token); the window only says whether one is saved. The tab Propose a pull request (gui/upstream_pr_page.py) is
`llm-cli upstream pr` by mouse: fork, push and open, each after the person's yes.
"""

import threading
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from orchestrator.Core import github_upstream as gh
from orchestrator.gui.archive_variant_text import difference_lines
from orchestrator.gui.plain import button_text, one_line, plain_box, plain_label
from orchestrator.gui.upstream_pr_page import UpstreamPullRequestPage
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.utils.localization import current_language, ui_text

HIT_COLUMNS = ("repository", "number", "kind", "state", "title", "updated", "address")


class DittoUpstreamWindow(QDialog):
    """The projects' issues and pull requests on GitHub: search, one issue, a pull request's diff, the rules."""

    def __init__(self, framework: Any, parent: Optional[QWidget] = None,
                 reader_factory: Optional[Callable[[], Any]] = None, lang: Optional[str] = None):
        super().__init__(parent)
        self.setObjectName("dlg_ditto_upstream")
        self.framework = framework
        self.lang = lang or current_language()
        self._factory = reader_factory or (lambda: gh.reader_for(framework))
        self._jobs: Dict[object, Callable[[bool, Any], None]] = {}
        self.hits: List[Any] = []
        self.setWindowTitle(self._t("upstream.title"))
        self.resize(1000, 720)

        outer = QVBoxLayout(self)
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName("tabs_upstream")
        outer.addWidget(self.tabs)
        read_page = QWidget(self)
        read_page.setObjectName("page_upstream_read")
        self.tabs.addTab(read_page, self._t("upstream.tab.read"))
        layout = QVBoxLayout(read_page)
        layout.addWidget(plain_label(self._t("upstream.intro"), self))
        self.lbl_token = plain_label("", self)
        self.lbl_token.setObjectName("lbl_upstream_token")
        layout.addWidget(self.lbl_token)

        where = QHBoxLayout()
        where.addWidget(plain_label(self._t("upstream.repository"), self, wrap=False))
        self.cb_repo = QComboBox(self)
        self.cb_repo.setObjectName("cb_upstream_repo")
        self.cb_repo.setAccessibleName(self._t("upstream.repository"))
        where.addWidget(self.cb_repo, stretch=1)
        where.addWidget(plain_label(self._t("upstream.state"), self, wrap=False))
        self.cb_state = self._choices("cb_upstream_state", "upstream.state", gh.STATES)
        where.addWidget(self.cb_state)
        where.addWidget(plain_label(self._t("upstream.kind"), self, wrap=False))
        self.cb_kind = self._choices("cb_upstream_kind", "upstream.kind", ("both", "issue", "pr"))
        where.addWidget(self.cb_kind)
        layout.addLayout(where)

        search = QHBoxLayout()
        self.edt_query = QLineEdit(self)
        self.edt_query.setObjectName("edt_upstream_query")
        self.edt_query.setMaxLength(200)
        self.edt_query.setPlaceholderText(self._t("upstream.query.placeholder"))
        self.edt_query.setAccessibleName(self._t("upstream.query.placeholder"))
        self.edt_query.returnPressed.connect(self.search)
        search.addWidget(self.edt_query, stretch=1)
        self.spn_limit = QSpinBox(self)
        self.spn_limit.setObjectName("spn_upstream_limit")
        self.spn_limit.setRange(1, gh.MAX_RESULTS)
        self.spn_limit.setValue(10)
        self.spn_limit.setAccessibleName(self._t("upstream.limit"))
        search.addWidget(self.spn_limit)
        self.btn_search = self._button("upstream.search", "btn_upstream_search", self.search)
        search.addWidget(self.btn_search)
        layout.addLayout(search)

        one = QHBoxLayout()
        one.addWidget(plain_label(self._t("upstream.number"), self, wrap=False))
        self.spn_number = QSpinBox(self)
        self.spn_number.setObjectName("spn_upstream_number")
        self.spn_number.setRange(1, 10_000_000)
        self.spn_number.setAccessibleName(self._t("upstream.number"))
        one.addWidget(self.spn_number)
        self.btn_issue = self._button("upstream.issue", "btn_upstream_issue", self.read_issue)
        one.addWidget(self.btn_issue)
        self.btn_pull = self._button("upstream.pull", "btn_upstream_pull", self.read_pull)
        one.addWidget(self.btn_pull)
        self.btn_rules = self._button("upstream.rules", "btn_upstream_rules", self.read_rules)
        one.addWidget(self.btn_rules)
        one.addStretch(1)
        layout.addLayout(one)

        fork = QHBoxLayout()
        fork.addWidget(plain_label(self._t("upstream.fork"), self, wrap=False))
        self.edt_fork = self._line("edt_upstream_fork", "upstream.fork.placeholder")
        fork.addWidget(self.edt_fork, stretch=2)
        self.edt_fork_branch = self._line("edt_upstream_fork_branch", "upstream.fork.branch.placeholder")
        fork.addWidget(self.edt_fork_branch, stretch=1)
        self.btn_fork = self._button("upstream.fork.read", "btn_upstream_fork", self.read_fork)
        fork.addWidget(self.btn_fork)
        layout.addLayout(fork)

        self.table = QTableWidget(0, len(HIT_COLUMNS), self)
        self.table.setObjectName("tbl_upstream_hits")
        self.table.setHorizontalHeaderLabels([self._t(f"upstream.col.{c}") for c in HIT_COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._take_selected)
        self.table.cellDoubleClicked.connect(lambda *_: self.read_issue())
        layout.addWidget(self.table, stretch=1)

        self.txt_text = QPlainTextEdit(self)          # plain text only: a stranger's text never becomes rich text
        self.txt_text.setObjectName("txt_upstream_text")
        self.txt_text.setReadOnly(True)
        self.txt_text.setAccessibleName(self._t("upstream.title"))
        layout.addWidget(self.txt_text, stretch=1)
        self.lbl_result = plain_label("", self)
        self.lbl_result.setObjectName("lbl_upstream_result")
        layout.addWidget(self.lbl_result)

        # A pull request where the person (or Ditto, through its tool) fixed something (`llm-cli upstream pr`).
        self.pr_page = UpstreamPullRequestPage(framework, self, lang=self.lang)
        self.tabs.addTab(self.pr_page, self._t("upstream.pr.tab"))

        worker_relay().done.connect(self._done, Qt.ConnectionType.QueuedConnection)
        self.refresh()

    # --- helpers ------------------------------------------------------------------------------------------------

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _button(self, key: str, name: str, slot: Callable[[], None]) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: slot())
        return button

    def _line(self, name: str, placeholder: str) -> QLineEdit:
        edit = QLineEdit(self)
        edit.setObjectName(name)
        edit.setMaxLength(200)
        edit.setPlaceholderText(self._t(placeholder))
        edit.setAccessibleName(self._t(placeholder))
        edit.returnPressed.connect(self.read_fork)
        return edit

    def _choices(self, name: str, prefix: str, values) -> QComboBox:
        box = QComboBox(self)
        box.setObjectName(name)
        box.setAccessibleName(self._t(prefix))
        for value in values:
            box.addItem(self._t(f"{prefix}.{value}"), value)
        return box

    def _in_worker(self, work: Callable[[], Any], then: Callable[[bool, Any], None]) -> None:
        """Runs `work` in a worker thread; `then(ok, value)` runs in the GUI thread with its result or its error."""
        token, relay = object(), worker_relay()
        self._jobs[token] = then

        def run() -> None:
            try:
                result: Any = (True, work())
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                result = (False, e)
            relay.done.emit(token, result)

        threading.Thread(target=run, name="upstream-window", daemon=True).start()

    def _done(self, token: object, payload: Any) -> None:
        job = self._jobs.pop(token, None)
        if job is not None:
            ok, value = payload
            job(ok, value)

    def _tell(self, text: str) -> None:
        plain_box(self, "warning", self._t("upstream.title"), text)

    def _fail(self, value: Any) -> None:
        self.lbl_result.setText("")
        reason = one_line(value) if isinstance(value, gh.UpstreamError) else one_line(type(value).__name__)
        self._tell(self._t("upstream.failed", reason=reason))

    # --- what is set ----------------------------------------------------------------------------------------------

    def refresh(self) -> None:
        """The token's state, offline mode and the manifest's repositories (read again on every opening)."""
        from orchestrator.utils.locality import offline_mode
        chosen = self.cb_repo.currentData()
        self.cb_repo.clear()
        self.cb_repo.addItem(self._t("upstream.repository.ranked"), "")
        try:
            names = sorted(gh.manifest_repositories())
        except Exception:  # noqa: BLE001 - a manifest that cannot be read leaves only the ranked choice
            names = []
        for name in names:
            self.cb_repo.addItem(name, name)
        index = self.cb_repo.findData(chosen) if chosen else -1
        self.cb_repo.setCurrentIndex(max(0, index))
        text = self._t("upstream.token.saved" if gh.read_secret(self.framework) else "upstream.token.none")
        if offline_mode(getattr(self.framework, "config", None)):
            text += " " + self._t("upstream.offline")
        self.lbl_token.setText(text)
        page = getattr(self, "pr_page", None)
        if page is not None:
            page.refresh()

    def _take_selected(self) -> None:
        """A hit chosen in the table sets the repository and the number for Read Issue and Read Pull Request Diff."""
        rows = {index.row() for index in self.table.selectedIndexes()}
        if len(rows) != 1:
            return
        hit = self.hits[rows.pop()]
        index = self.cb_repo.findData(hit.repository)
        if index >= 0:
            self.cb_repo.setCurrentIndex(index)
        self.spn_number.setValue(max(1, int(hit.number)))

    def _repository(self) -> str:
        return str(self.cb_repo.currentData() or "")

    # --- reading ------------------------------------------------------------------------------------------------

    def search(self) -> None:
        """Searches the issues and pull requests (`llm-cli upstream search`); the hits are plain text."""
        question = self.edt_query.text().strip()
        if not question:
            self._tell(self._t("upstream.needs.query"))
            return
        repository, state = self._repository(), str(self.cb_state.currentData())
        kind, limit = str(self.cb_kind.currentData()), int(self.spn_limit.value())
        self.lbl_result.setText(self._t("upstream.searching"))

        def work() -> Any:
            sent, repos = gh.target(self.framework, repository, question)
            return self._factory().search(sent, repos, state, kind, limit)

        def then(ok: bool, value: Any) -> None:
            if not ok:
                self.hits = []
                self._fill()
                self._fail(value)
                return
            self.hits = list(value.hits)
            self._fill()
            where = ", ".join(value.repositories)
            self.lbl_result.setText(self._t("upstream.found", n=len(self.hits), total=value.total, repositories=where)
                                    if self.hits else self._t("upstream.nohit", repositories=where))
        self._in_worker(work, then)

    def _fill(self) -> None:
        self.table.setRowCount(len(self.hits))
        for row, hit in enumerate(self.hits):
            values = (hit.repository, str(hit.number), self._t(f"upstream.kind.name.{hit.kind}"), hit.state, hit.title,
                      hit.updated, hit.address)
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(one_line(value)))   # plain text, never rich text

    def _read(self, work: Callable[[Any, str], Any], show: Callable[[Any], str]) -> None:
        repository = self._repository()
        if not repository:
            self._tell(self._t("upstream.needs.repository"))
            return
        self.lbl_result.setText(self._t("upstream.searching"))

        def run() -> Any:
            _, repos = gh.target(self.framework, repository)
            return work(self._factory(), repos[0])

        def then(ok: bool, value: Any) -> None:
            if not ok:
                self._fail(value)
                return
            self.txt_text.setPlainText(show(value))
            self.lbl_result.setText(self._t("upstream.read", repository=repository))
        self._in_worker(run, then)

    def read_issue(self) -> None:
        """One issue or pull request with its first comments (`llm-cli upstream issue`)."""
        number = int(self.spn_number.value())
        self._read(lambda reader, repo: reader.issue(repo, number), self.issue_text)

    def read_pull(self) -> None:
        """A pull request's changed files and diff (`llm-cli upstream pull`)."""
        number = int(self.spn_number.value())
        self._read(lambda reader, repo: reader.pull(repo, number), self.pull_text)

    def read_rules(self) -> None:
        """The repository's contribution rules (`llm-cli upstream rules`)."""
        self._read(lambda reader, repo: reader.rules(repo), self.rules_text)

    def read_fork(self) -> None:
        """How a fork of a manifest project differs from it (`llm-cli upstream fork`)."""
        wanted, branch = self.edt_fork.text().strip(), self.edt_fork_branch.text().strip()
        if not wanted:
            self._tell(self._t("upstream.needs.fork"))
            return
        self.lbl_result.setText(self._t("upstream.searching"))

        def work() -> Any:
            from orchestrator.Core.archive_origins import GitHubFork
            from orchestrator.Core.upstream_pages import read_differences
            return read_differences(self._factory(), GitHubFork(*gh.fork_name(wanted, branch)))

        def then(ok: bool, value: Any) -> None:
            if not ok:
                self._fail(value)
                return
            page, found = value
            self.txt_text.setPlainText("\n".join(difference_lines(found, self.lang)) + "\n\n" + page.text)
            self.lbl_result.setText(self._t("upstream.read", repository=found.repository))
        self._in_worker(work, then)

    # --- the texts ------------------------------------------------------------------------------------------------

    def issue_text(self, issue: Any) -> str:
        state = issue.state + (f", {self._t('upstream.text.merged')}" if issue.merged else "")
        parts = [self._t("upstream.text.issue", kind=self._t(f"upstream.kind.name.{issue.kind}"), number=issue.number,
                         state=state, author=issue.author, created=issue.created, title=issue.title,
                         address=issue.address, text=issue.text)]
        parts += [self._t("upstream.text.comment", author=c.author, created=c.created, text=c.text)
                  for c in issue.comments]
        if issue.comments_total > len(issue.comments):
            parts.append(self._t("upstream.text.more", shown=len(issue.comments), total=issue.comments_total))
        return "\n\n".join(parts)

    def pull_text(self, pull: Any) -> str:
        lines = [self._t("upstream.text.pull", number=pull.number, state=pull.state, title=pull.title,
                         files=pull.files_total)]
        lines += [f"  {f.status:9} +{f.additions} -{f.deletions}  {f.name}" for f in pull.files]
        lines.append(self._t("upstream.text.commits", count=pull.commits_total))
        lines += [f"  {c.sha[:12]}  {c.message.partition(chr(10))[0]}" for c in pull.commits]
        text = "\n".join(lines) + "\n\n" + pull.diff
        return text + ("\n\n" + self._t("upstream.text.cut") if pull.diff_cut else "")

    def rules_text(self, rules: Any) -> str:
        if not rules.files:
            return self._t("upstream.text.norules")
        parts = [f"=== {f.path}\n{f.text}" + ("\n..." if f.cut else "") for f in rules.files]
        if rules.missing:
            parts.append(self._t("upstream.text.missing", paths=", ".join(rules.missing)))
        return "\n\n".join(parts)


__all__ = ["DittoUpstreamWindow", "HIT_COLUMNS"]
