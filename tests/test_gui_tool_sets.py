"""The tool sets by mouse (DESIGN round 137): the Tool sets tab (list, own sets, a token's choice), the token list's
tool set column, the tool set of the connection entries, and the tracker of the open window."""

import json

import pytest
import yaml
from pydantic import BaseModel

pytest.importorskip("PySide6")

from orchestrator.tools.audit import AuditLog  # noqa: E402
from orchestrator.tools.mcp_tokens import ACTOR_PREFIX, TokenStore  # noqa: E402
from orchestrator.tools.policy import PolicyStore, ToolTier  # noqa: E402
from orchestrator.tools.registry import ToolRegistry, ToolSpec  # noqa: E402
from orchestrator.tools.tool_sets import BASE, Choice, resolver_for  # noqa: E402

TOOLS = ("get_status", "report_cannot_do", "list_targets", "create_target_module", "start_build", "list_devices")


class In(BaseModel):
    text: str = "x"


class Out(BaseModel):
    echoed: str


@pytest.fixture
def registry(tmp_path):
    builtin = tmp_path / "builtin.yml"
    builtin.write_text(yaml.safe_dump({"version": 1, "sets": {
        "all": {"title": "Every tool", "tools": "all"},
        "compact": {"title": "Compact", "tools": ["list_targets", "start_build"]},
        "wizard": {"title": "Wizard", "windows": ["module_wizard"], "tools": ["create_target_module"]},
        "board": {"title": "Boards", "windows": ["deployment"], "tools": ["list_devices"]}}}, sort_keys=False))
    state = tmp_path / "state"
    tokens = TokenStore(state)
    reg = ToolRegistry(PolicyStore(state), AuditLog(state / "audit.db"), tokens=tokens)
    for name in TOOLS:
        reg.register(ToolSpec(name, name, f"{name} for the test", ToolTier.READ, In, Out, lambda i: Out(echoed="x")))
    reg.attach_tool_sets(resolver_for(state, tokens, builtin_path=builtin))
    return reg


@pytest.fixture
def page(qapp, registry, monkeypatch):
    from orchestrator.gui import tool_sets_page
    monkeypatch.setattr(tool_sets_page, "ask", lambda parent, title, text: True)
    monkeypatch.setattr(tool_sets_page, "plain_box", lambda *a, **k: None)
    p = tool_sets_page.ToolSetsPage(registry, lang="en")
    yield p
    p.deleteLater()


def test_the_tab_lists_the_sets_with_their_kind_and_tools(page):
    names = [page.table.item(i, 0).text() for i in range(page.table.rowCount())]
    assert names == ["all", "compact", "wizard", "board"]
    page.select("compact")
    assert "list_targets" in page.txt_tools.toPlainText() and "get_status" in page.txt_tools.toPlainText()
    assert not page.buttons["delete"].isEnabled()  # the framework's sets cannot be deleted
    assert not page.btn_apply.isEnabled() and "No named token yet" in page.lbl_choice.text()


def test_own_set_saved_edited_and_deleted_by_mouse_is_audited(page, registry):
    assert page.save_set("mine", ["start_build"], title="Mine")
    assert page.selected().name == "mine" and page.buttons["delete"].isEnabled()
    assert page.save_set("mine", ["start_build", "list_devices"], title="Mine", create=False)
    assert registry.tool_sets.store.get("mine").holds("list_devices")
    assert page.delete_set("mine")
    assert registry.tool_sets.store.get("mine") is None
    events = [e["tool"] for e in registry.audit.entries(10)]
    assert {"tool_set.create", "tool_set.edit", "tool_set.delete"} <= set(events)
    assert all(e["actor"] == "gui" for e in registry.audit.entries(10) if e["tool"].startswith("tool_set."))


def test_the_editor_checks_the_tools_of_the_set_it_starts_from(qapp, registry):
    from orchestrator.gui.tool_sets_page import ToolSetEditDialog
    from orchestrator.tools.tool_windows import WINDOW_IDS
    current = registry.tool_sets.store.get("wizard")
    dialog = ToolSetEditDialog([s for s in registry.list()], WINDOW_IDS, current=current, lang="en")
    assert set(dialog.tools()) == {"create_target_module", *BASE} and dialog.windows() == ["module_wizard"]
    assert dialog.edt_name.text() == "" and not dialog.edt_name.isReadOnly()
    dialog.deleteLater()


def test_a_tokens_choice_by_mouse_narrows_its_listing(page, registry):
    registry.tokens.add("laptop")
    page.reload()
    assert page.btn_apply.isEnabled() and page.cb_token.currentData() == "laptop"
    page.cb_set.setCurrentIndex(page.cb_set.findData("compact"))
    page.chk_follow.setChecked(True)
    page.btn_apply.click()
    record = registry.tokens.get("laptop")
    assert record.tool_set == "compact" and record.follow_window
    assert {s.name for s in registry.visible(ACTOR_PREFIX + "laptop")} == {"list_targets", "start_build", *BASE}
    assert "compact" in page.lbl_choice.text()


def test_the_token_list_shows_the_tool_set(qapp, registry, monkeypatch):
    from orchestrator.gui.dialogs import ToolPermissionsDialog
    from orchestrator.tools.mcp_tokens import set_token_tool_set
    registry.tokens.add("laptop")
    set_token_tool_set(registry, "laptop", "board", "cli", follow_window=True)
    dialog = ToolPermissionsDialog(registry, lang="en")
    column = list(dialog.TOKEN_COLUMNS).index("tool_set")
    item = dialog.token_table.item(0, column)
    assert item is not None and item.text() == "board, follows the open window"
    dialog.deleteLater()


def test_the_tracker_writes_the_newest_open_window_and_clears_it(qapp, registry):
    from PySide6.QtWidgets import QDialog, QTabWidget, QWidget

    from orchestrator.gui.open_window import OpenWindowTracker
    written = []
    tabs = QTabWidget()
    plain, deploy = QWidget(), QWidget()
    setattr(deploy, "_open_window_tab", "deployment_window")   # the mark the tracker reads (gui/open_window.py)
    tabs.addTab(plain, "a")
    tabs.addTab(deploy, "b")
    tracker = OpenWindowTracker(written.append, tabs)
    qapp.installEventFilter(tracker)
    try:
        tabs.setCurrentIndex(1)
        assert written[-1] == "deployment"
        wizard = QDialog()
        wizard.setObjectName("dlg_module_wizard")
        wizard.show()
        qapp.processEvents()
        assert written[-1] == "module_wizard"
        wizard.hide()
        qapp.processEvents()
        assert written[-1] == "deployment"
        tracker.stop()
        assert written[-1] == ""
    finally:
        qapp.removeEventFilter(tracker)
        tabs.deleteLater()
        wizard.deleteLater()


def test_the_open_window_file_follows_a_tracker_and_a_following_client(qapp, registry, tmp_path):
    from orchestrator.gui.open_window import OpenWindowTracker
    store = registry.tool_sets.store
    tracker = OpenWindowTracker(store.set_open_window)
    tracker._write("module_wizard")
    data = json.loads(store.window_path.read_text())
    assert data["window"] == "module_wizard" and data["pid"] > 0
    registry.tool_sets.launch = Choice("compact", follow_window=True)
    assert {s.name for s in registry.visible("mcp")} == {"create_target_module", *BASE}
    tracker._write("")
    assert not store.window_path.exists()
    assert {s.name for s in registry.visible("mcp")} == {"list_targets", "start_build", *BASE}


def test_the_connection_entries_take_the_chosen_tool_set(qapp, registry, tmp_path):
    from types import SimpleNamespace

    from orchestrator import mcp_server
    from orchestrator.gui.mcp_window import McpConnectionsWindow, McpHttpServer
    from conftest import REPO_ROOT
    framework = SimpleNamespace(tool_registry=registry, config=SimpleNamespace(user_state_dir=tmp_path / "state"))
    window = McpConnectionsWindow(framework, McpHttpServer(framework, REPO_ROOT), lang="en", app_root=REPO_ROOT)
    try:
        assert "--tool-set" not in window.snippet_fields["vscode"].toPlainText()
        assert "compact" in window.snippet_fields["cursor"].toPlainText()
        window.cb_tool_set.setCurrentIndex(window.cb_tool_set.findData("wizard"))
        window.chk_follow_window.setChecked(True)
        vscode = json.loads(window.snippet_fields["vscode"].toPlainText())["servers"][mcp_server.SERVER_NAME]
        assert vscode["args"][-3:] == ["--tool-set", "wizard", "--follow-window"]
        assert window.serve_args() == ["--tool-set", "wizard", "--follow-window"]
    finally:
        window.deleteLater()
