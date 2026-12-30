#!/usr/bin/env python3
"""
The tab Pull request of Ditto > Upstream Issues...: `llm-cli upstream pr fork|push|open` by mouse (GUI parity; DESIGN,
the round-135 row, DESIGN round 136; Core/github_pull_request.py).

The person proposes a fix to a repository of the manifest, one step at a time: Fork, Push (the diff as one commit on a
new branch of the fork, on a stated upstream commit) and Open (the pull request). The tab shows the project's stance on
AI pull requests and whether a token that may write is saved; the field "AI that wrote the change" starts with Ditto's
model and names it in the commit and the pull request (empty: the change is the person's own). Each step first shows
what will be sent, whole, with No as the default, and runs in a worker thread; the step is audited
(tools_upstream_pr.person_step, the one way for the command line and this tab). The token is entered in
Security > Secrets... (github_pr_token); the tab only says whether one is saved.
"""

import threading
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from orchestrator.Core import github_pull_request as pr
from orchestrator.Core import github_upstream as gh
from orchestrator.gui.plain import ask, button_text, one_line, plain_box, plain_label
from orchestrator.gui.worker_relay import worker_relay
from orchestrator.utils.localization import current_language, ui_text

SHOWN_CAP = 6000            # characters of a diff or text in the question; the field holds all of it


class UpstreamPullRequestPage(QWidget):
    """Fork, push and open, each after the person's yes."""

    def __init__(self, framework: Any, parent: Optional[QWidget] = None, lang: Optional[str] = None,
                 step: Optional[Callable[..., Any]] = None):
        super().__init__(parent)
        self.setObjectName("page_upstream_pr")
        self.framework = framework
        self.lang = lang or current_language()
        self._step = step or self._person_step
        self._jobs: Dict[object, Callable[[bool, Any], None]] = {}

        layout = QVBoxLayout(self)
        layout.addWidget(plain_label(self._t("upstream.pr.intro"), self))
        self.lbl_token = plain_label("", self)
        self.lbl_token.setObjectName("lbl_upstream_pr_token")
        layout.addWidget(self.lbl_token)

        form = QFormLayout()
        self.cb_repo = QComboBox(self)
        self.cb_repo.setObjectName("cb_upstream_pr_repo")
        self.cb_repo.setAccessibleName(self._t("upstream.repository"))
        self.cb_repo.currentIndexChanged.connect(lambda _i: self.show_stance())
        form.addRow(self._t("upstream.repository"), self.cb_repo)
        self.lbl_stance = plain_label("", self)
        self.lbl_stance.setObjectName("lbl_upstream_pr_stance")
        form.addRow(self._t("upstream.pr.stance"), self.lbl_stance)
        self.edt_assistant = self._line("edt_upstream_pr_assistant", "upstream.pr.assistant", pr.ASSISTANT_CAP)
        form.addRow(self._t("upstream.pr.assistant"), self.edt_assistant)
        layout.addLayout(form)

        fork_row = QHBoxLayout()
        self.btn_fork = self._button("upstream.pr.fork", "btn_upstream_pr_fork", self.fork)
        fork_row.addWidget(self.btn_fork)
        fork_row.addStretch(1)
        layout.addLayout(fork_row)

        push = QFormLayout()
        self.edt_base = self._line("edt_upstream_pr_base", "upstream.pr.base", 40)
        push.addRow(self._t("upstream.pr.base"), self.edt_base)
        self.edt_branch = self._line("edt_upstream_pr_branch", "upstream.pr.branch", 100)
        push.addRow(self._t("upstream.pr.branch"), self.edt_branch)
        self.edt_message = self._text("edt_upstream_pr_message", "upstream.pr.message", 60)
        push.addRow(self._t("upstream.pr.message"), self.edt_message)
        diff_row = QHBoxLayout()
        self.txt_diff = self._text("txt_upstream_pr_diff", "upstream.pr.diff", 140)
        diff_row.addWidget(self.txt_diff, stretch=1)
        self.btn_diff_file = self._button("upstream.pr.diff_file", "btn_upstream_pr_diff_file", self.load_diff)
        diff_row.addWidget(self.btn_diff_file, alignment=Qt.AlignmentFlag.AlignTop)
        push.addRow(self._t("upstream.pr.diff"), diff_row)
        layout.addLayout(push)
        push_row = QHBoxLayout()
        self.btn_push = self._button("upstream.pr.push", "btn_upstream_pr_push", self.push)
        push_row.addWidget(self.btn_push)
        push_row.addStretch(1)
        layout.addLayout(push_row)

        opening = QFormLayout()
        self.edt_title = self._line("edt_upstream_pr_title", "upstream.pr.title", pr.TITLE_CAP)
        opening.addRow(self._t("upstream.pr.title"), self.edt_title)
        self.edt_base_branch = self._line("edt_upstream_pr_base_branch", "upstream.pr.base_branch", 100)
        self.edt_base_branch.setPlaceholderText(self._t("upstream.pr.base_branch.default"))
        opening.addRow(self._t("upstream.pr.base_branch"), self.edt_base_branch)
        self.txt_body = self._text("txt_upstream_pr_body", "upstream.pr.body", 120)
        opening.addRow(self._t("upstream.pr.body"), self.txt_body)
        layout.addLayout(opening)
        open_row = QHBoxLayout()
        self.btn_open = self._button("upstream.pr.open", "btn_upstream_pr_open", self.open_pull_request)
        open_row.addWidget(self.btn_open)
        open_row.addStretch(1)
        layout.addLayout(open_row)

        self.lbl_result = plain_label("", self)
        self.lbl_result.setObjectName("lbl_upstream_pr_result")
        layout.addWidget(self.lbl_result)
        layout.addStretch(1)

        worker_relay().done.connect(self._done, Qt.ConnectionType.QueuedConnection)
        self.refresh()

    # --- helpers ------------------------------------------------------------------------------------------------

    def _t(self, key: str, **values) -> str:
        return ui_text(key, self.lang, **values)

    def _button(self, key: str, name: str, slot: Callable[[], object]) -> QPushButton:
        button = QPushButton(button_text(self._t(key)), self)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: slot())
        return button

    def _line(self, name: str, key: str, cap: int) -> QLineEdit:
        field = QLineEdit(self)
        field.setObjectName(name)
        field.setMaxLength(cap)
        field.setAccessibleName(self._t(key))
        return field

    def _text(self, name: str, key: str, height: int) -> QPlainTextEdit:
        field = QPlainTextEdit(self)
        field.setObjectName(name)
        field.setAccessibleName(self._t(key))
        field.setMinimumHeight(height)
        return field

    def _person_step(self, action: str, repository: str, **values: str) -> Any:
        from orchestrator.tools.tools_upstream_pr import person_step
        registry = getattr(self.framework, "tool_registry", None)
        return person_step(self.framework, registry, "gui", action, repository, **values)

    def _done(self, token: object, payload: Any) -> None:
        job = self._jobs.pop(token, None)
        if job is not None:
            ok, value = payload
            job(ok, value)

    def _tell(self, text: str) -> None:
        plain_box(self, "warning", self._t("upstream.pr.tab"), text)

    # --- what is set ----------------------------------------------------------------------------------------------

    def refresh(self) -> None:
        """The manifest's repositories, the token that may write, Ditto's model as the assistant."""
        chosen = self.cb_repo.currentData()
        self.cb_repo.blockSignals(True)
        self.cb_repo.clear()
        try:
            names = sorted(gh.manifest_repositories())
        except Exception:  # noqa: BLE001 - a manifest that cannot be read leaves the box empty
            names = []
        for name in names:
            self.cb_repo.addItem(name, name)
        index = self.cb_repo.findData(chosen) if chosen else self.cb_repo.findData("ggml-org/llama.cpp")
        self.cb_repo.setCurrentIndex(max(0, index))
        self.cb_repo.blockSignals(False)
        if not self.edt_assistant.text():
            self.edt_assistant.setText(pr.assistant_of(self.framework))
        self.lbl_token.setText(self._t("upstream.pr.token.saved" if pr.pr_secret(self.framework)
                                       else "upstream.pr.token.none"))
        self.show_stance()

    def repository(self) -> str:
        return str(self.cb_repo.currentData() or "")

    def assistant(self) -> str:
        return self.edt_assistant.text().strip()

    def show_stance(self) -> None:
        repository = self.repository()
        if not repository:
            self.lbl_stance.setText("")
            return
        try:
            self.lbl_stance.setText(one_line(pr.stance(repository).text(), self.lang))
        except gh.UpstreamError as e:
            self.lbl_stance.setText(one_line(e))

    def load_diff(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, self._t("upstream.pr.diff_file"), "",
                                              self._t("upstream.pr.diff_filter"))
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as handle:
                self.txt_diff.setPlainText(handle.read(pr.DIFF_CAP + 1))
        except (OSError, UnicodeDecodeError) as e:
            self._tell(self._t("upstream.pr.failed", reason=type(e).__name__))

    # --- the steps ------------------------------------------------------------------------------------------------

    def _question(self, lines) -> str:
        said = pr.stance(self.repository())
        head = [one_line(said.text(), self.lang),
                self._t("upstream.pr.named", assistant=self.assistant()) if self.assistant()
                else self._t("upstream.pr.own")]
        text = "\n\n".join([*head, *lines])
        return text if len(text) <= SHOWN_CAP else text[:SHOWN_CAP] + "\n" + self._t("upstream.pr.cut")

    def _run(self, action: str, lines, then: Callable[[Any], str], **values: str) -> bool:
        """Checks, the question (No is the default), then the step in a worker thread. False when nothing ran."""
        repository = self.repository()
        if not repository:
            self._tell(self._t("upstream.needs.repository"))
            return False
        try:
            pr.require_stance(repository, pr.check_assistant(self.assistant()))
            question = self._question(lines())
        except gh.UpstreamError as e:
            self._tell(one_line(e))
            return False
        if not ask(self, self._t("upstream.pr.tab"), question):
            self.lbl_result.setText(self._t("upstream.pr.nothing"))
            return False
        self.lbl_result.setText(self._t("upstream.searching"))
        token, relay = object(), worker_relay()

        def finish(ok: bool, value: Any) -> None:
            if not ok:
                self.lbl_result.setText("")
                reason = one_line(value) if isinstance(value, (gh.UpstreamError, PermissionError)) else type(
                    value).__name__
                self._tell(self._t("upstream.pr.failed", reason=reason))
                return
            result, problem = value
            text = then(result)
            if problem:
                text += " " + self._t("upstream.pr.audit_problem", reason=one_line(problem, self.lang))
            self.lbl_result.setText(text)
        self._jobs[token] = finish
        assistant = self.assistant()

        def work() -> None:
            try:
                outcome: Any = (True, self._step(action, repository, assistant=assistant, **values))
            except BaseException as e:  # noqa: BLE001 - shown to the person as text
                outcome = (False, e)
            relay.done.emit(token, outcome)

        threading.Thread(target=work, name="upstream-pr", daemon=True).start()
        return True

    def fork(self) -> bool:
        return self._run("fork", lambda: [self._t("upstream.pr.ask.fork")],
                         lambda r: self._t("upstream.pr.forked", fork=r.fork, address=r.address))

    def push(self) -> bool:
        diff, message = self.txt_diff.toPlainText(), self.edt_message.toPlainText()
        base, branch = self.edt_base.text().strip(), self.edt_branch.text().strip()

        def lines():
            planned, _ = pr.plan_diff(diff)
            pr.check_sha(base)
            pr.check_branch(branch)
            files = "\n".join(f"{f.change} +{f.added} -{f.removed} {f.path}" for f in planned)
            return [self._t("upstream.pr.ask.push", branch=branch, base=base), files,
                    pr.commit_message(message, self.assistant()), diff]
        return self._run("push", lines, lambda r: self._t("upstream.pr.pushed", commit=r.commit[:12],
                                                          address=r.address),
                         base=base, diff=diff, message=message, branch=branch)

    def open_pull_request(self) -> bool:
        branch, title = self.edt_branch.text().strip(), self.edt_title.text().strip()
        body, base_branch = self.txt_body.toPlainText(), self.edt_base_branch.text().strip()

        def lines():
            pr.check_branch(branch)
            pr.check_text(title, "title", pr.TITLE_CAP)
            into = base_branch or self._t("upstream.pr.base_branch.default")
            return [self._t("upstream.pr.ask.open", branch=branch, into=into), title,
                    pr.pull_body(body, self.assistant())]
        return self._run("open", lines, lambda r: self._t("upstream.pr.opened", number=r.number, address=r.address),
                         branch=branch, title=title, body=body, base_branch=base_branch)


__all__ = ["UpstreamPullRequestPage"]
