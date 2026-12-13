"""Tool sets for MCP clients (DESIGN round 137): the framework's sets, the person's own, the choice per token and per
launch line, following the open window, fail closed for an unknown set, the refusal's next step, and the watcher."""

from pathlib import Path
from typing import cast

import pytest
import yaml
from pydantic import BaseModel

from orchestrator.tools.audit import AuditLog
from orchestrator.tools.framework_tools import KNOWN_TOOLS, MAX_LISTED_TOOLS, listed_warning
from orchestrator.tools.mcp_tokens import ACTOR_PREFIX, TokenStore, TokenStoreError, set_token_tool_set
from orchestrator.tools.policy import PolicyStore, ToolTier
from orchestrator.tools.registry import ToolContext, ToolError, ToolRegistry, ToolSpec
from orchestrator.tools.tool_sets import (BASE, BUILTIN_PATH, COMPACT_SET, DEFAULT_SET, Choice, ToolSetError,
                                          ToolSetStore, load_builtin, resolver_for)
from orchestrator.tools.tool_windows import WINDOW_IDS

TOOLS = ("get_status", "report_cannot_do", "list_targets", "create_target_module", "start_build", "list_devices",
         "search_knowledge")


class In(BaseModel):
    text: str = "x"


class Out(BaseModel):
    echoed: str


BUILTIN = {"version": 1, "sets": {
    "all": {"title": "Every tool", "tools": "all"},
    "compact": {"title": "Compact", "tools": ["list_targets", "start_build", "search_knowledge"]},
    "wizard": {"title": "Wizard", "windows": ["module_wizard"], "tools": ["list_targets", "create_target_module"]},
    "board": {"title": "Boards", "windows": ["boards"], "tools": ["list_devices"]},
}}


class Alive:
    def __init__(self):
        self.pids = set()

    def __call__(self, pid):
        return pid in self.pids


@pytest.fixture
def builtin(tmp_path):
    path = tmp_path / "builtin.yml"
    path.write_text(yaml.safe_dump(BUILTIN, sort_keys=False))
    return path


@pytest.fixture
def registry(tmp_path, builtin):
    state = tmp_path / "state"
    tokens = TokenStore(state)
    reg = ToolRegistry(PolicyStore(state), AuditLog(state / "audit.db"), tokens=tokens)
    for name in TOOLS:
        reg.register(ToolSpec(name, name, f"{name} for the test", ToolTier.READ, In, Out,
                              lambda i: Out(echoed=i.text)))
    resolver = resolver_for(state, tokens, builtin_path=builtin)
    resolver.store._alive = Alive()
    resolver.store._clock = lambda: 0.0  # the liveness cache is bypassed by the stamp check in these tests
    reg.attach_tool_sets(resolver)
    return reg


def listed(reg, actor):
    return {s.name for s in reg.visible(actor)}


# --- the framework's sets ----------------------------------------------------------------------------------------

def test_the_framework_sets_name_only_catalogue_tools_and_windows_and_compact_fits_cursor():
    sets = load_builtin(BUILTIN_PATH)
    assert {DEFAULT_SET, COMPACT_SET, "wizard", "upstream", "board"} <= set(sets)
    assert sets[DEFAULT_SET].tools is None
    for s in sets.values():
        assert s.builtin
        if s.tools is not None:
            assert s.tools <= KNOWN_TOOLS, (s.name, sorted(s.tools - KNOWN_TOOLS))
            assert set(BASE) <= s.tools
        assert set(s.windows) <= set(WINDOW_IDS)
    compact = sets[COMPACT_SET].tools
    assert compact is not None and len(compact) <= MAX_LISTED_TOOLS
    assert sets["wizard"].windows == ("module_wizard",) and sets["upstream"].holds("search_upstream")


def test_a_set_with_an_unknown_tool_or_window_is_refused(tmp_path):
    path = tmp_path / "bad.yml"
    path.write_text(yaml.safe_dump({"version": 1, "sets": {"x": {"tools": ["no_such_tool"]}}}))
    with pytest.raises(ToolSetError, match="no_such_tool"):
        load_builtin(path)
    path.write_text(yaml.safe_dump({"version": 1, "sets": {"x": {"tools": ["start_build"], "windows": ["nowhere"]}}}))
    with pytest.raises(ToolSetError, match="nowhere"):
        load_builtin(path)


# --- who lists what ----------------------------------------------------------------------------------------------

def test_by_default_every_caller_lists_every_tool(registry):
    for actor in ("mcp", "ditto"):
        assert listed(registry, actor) == set(TOOLS)


def test_the_launch_set_narrows_a_stdio_client_and_ditto_keeps_every_tool(registry):
    registry.tool_sets.launch = Choice(COMPACT_SET)
    assert listed(registry, "mcp") == {"list_targets", "start_build", "search_knowledge", *BASE}
    assert listed(registry, "ditto") == set(TOOLS)
    rows = {r["tool"]: r["listed"] for r in registry.permissions("mcp")}
    assert rows["list_devices"] is False and rows["start_build"] is True


def test_a_token_set_wins_over_the_launch_set(registry):
    registry.tokens.add("laptop")
    registry.tool_sets.launch = Choice(COMPACT_SET)
    set_token_tool_set(registry, "laptop", "board", actor="cli")
    assert registry.tokens.get("laptop").tool_set == "board"
    assert {s.name for s in registry.visible(ACTOR_PREFIX + "laptop")} == {"list_devices", *BASE}
    set_token_tool_set(registry, "laptop", DEFAULT_SET, actor="cli")
    assert registry.tokens.get("laptop").tool_set is None
    assert {s.name for s in registry.visible(ACTOR_PREFIX + "laptop")} == {"list_targets", "start_build",
                                                                           "search_knowledge", *BASE}


def test_choosing_an_unknown_set_is_refused_and_audited_when_done(registry):
    registry.tokens.add("laptop")
    with pytest.raises(TokenStoreError, match="no tool set named"):
        set_token_tool_set(registry, "laptop", "nope", actor="cli")
    assert set_token_tool_set(registry, "laptop", "wizard", actor="gui", follow_window=True) is None
    entry = registry.audit.entries(1)[0]
    assert (entry["actor"], entry["tool"]) == ("gui", "mcp_token.tool_set")


def test_a_call_outside_the_set_is_refused_with_the_sets_that_have_it(registry):
    registry.tool_sets.launch = Choice("board")
    with pytest.raises(ToolError) as e:
        registry.call("start_build", {}, ToolContext("mcp"))
    assert e.value.code == "not_supported" and "tool set 'board'" in str(e.value)
    assert "compact" in e.value.next and "Tool Sets..." in e.value.next
    assert registry.call("get_status", {}, ToolContext("mcp")).echoed == "x"


def test_a_deleted_own_set_leaves_only_the_base_tools(registry):
    store = registry.tool_sets.store
    store.save("mine", ["start_build"], title="Mine")
    registry.tokens.add("laptop")
    set_token_tool_set(registry, "laptop", "mine", actor="cli")
    assert listed(registry, ACTOR_PREFIX + "laptop") == {"start_build", *BASE}
    store.delete("mine")
    assert listed(registry, ACTOR_PREFIX + "laptop") == set(BASE)
    assert "does not exist" in registry.tool_sets.effective(ACTOR_PREFIX + "laptop").reason


def test_a_damaged_own_sets_file_is_not_used_and_cannot_be_changed(registry):
    store = registry.tool_sets.store
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text("version: 1\nsets: [broken\n")
    assert store.own() == {} and store.own_problem()
    with pytest.raises(ToolSetError, match="cannot be changed"):
        store.save("mine", ["start_build"])


def test_own_sets_cannot_take_a_framework_name(registry):
    with pytest.raises(ToolSetError, match="framework's tool sets"):
        registry.tool_sets.store.save(COMPACT_SET, ["start_build"])
    with pytest.raises(ToolSetError, match="framework's tool sets"):
        registry.tool_sets.store.delete(DEFAULT_SET)


# --- following the open window -----------------------------------------------------------------------------------

def test_a_following_caller_lists_the_open_window_set_while_its_gui_runs(registry):
    store = registry.tool_sets.store
    registry.tool_sets.launch = Choice(COMPACT_SET, follow_window=True)
    store.set_open_window("module_wizard", pid=4242)
    assert listed(registry, "mcp") == {"list_targets", "start_build", "search_knowledge", *BASE}  # GUI not alive
    store._alive.pids.add(4242)
    store._window = None
    assert listed(registry, "mcp") == {"list_targets", "create_target_module", *BASE}
    # A token's own choice only adds to the launch line's: the process follows the window, so the token does too.
    registry.tokens.add("laptop")
    set_token_tool_set(registry, "laptop", COMPACT_SET, actor="cli", follow_window=False)
    assert "create_target_module" in listed(registry, ACTOR_PREFIX + "laptop")
    store.set_open_window("")
    assert listed(registry, "mcp") == {"list_targets", "start_build", "search_knowledge", *BASE}


def test_a_window_no_set_names_keeps_the_chosen_set(registry):
    store = registry.tool_sets.store
    store._alive.pids.add(1)
    registry.tool_sets.launch = Choice("board", follow_window=True)
    store.set_open_window("settings", pid=1)
    assert listed(registry, "mcp") == {"list_devices", *BASE}


def test_the_window_file_names_only_framework_windows(registry):
    with pytest.raises(ToolSetError):
        registry.tool_sets.store.set_open_window("../etc")


def test_the_watcher_sees_a_change_of_the_own_sets_and_of_the_open_window(registry):
    store = registry.tool_sets.store
    store._alive.pids.add(7)
    first = store.signature()
    store.save("mine", ["start_build"])
    second = store.signature()
    store.set_open_window("boards", pid=7)
    store._window = None
    third = store.signature()
    assert len({first, second, third}) == 3


def test_the_mcp_server_watcher_includes_the_tool_sets(registry, tmp_path):
    pytest.importorskip("mcp")
    from types import SimpleNamespace

    from orchestrator.mcp_server import CallerBus, ServerEvents
    events = ServerEvents(registry, SimpleNamespace(), bus=CallerBus())
    before = events._files()
    registry.tool_sets.store.save("mine", ["start_build"])
    assert events._files() != before


# --- the warning -------------------------------------------------------------------------------------------------

def test_the_listed_warning_is_only_a_threshold_and_names_compact():
    assert listed_warning(MAX_LISTED_TOOLS) == ""
    text = listed_warning(MAX_LISTED_TOOLS + 3)
    assert "Cursor" in text and "compact" in text and str(MAX_LISTED_TOOLS + 3) in text


def test_own_sets_file_is_private(registry):
    import os
    import stat
    store = registry.tool_sets.store
    store.save("mine", ["start_build", "list_devices"], title="Mine", windows=["boards"])
    assert Path(store.path).exists()
    if os.name == "posix":
        assert not stat.S_IMODE(os.stat(store.path).st_mode) & 0o077
    again = ToolSetStore(store.state_dir, store.builtin_path).get("mine")
    assert again is not None
    assert again.tools == frozenset({"start_build", "list_devices", *BASE}) and again.windows == ("boards",)


def test_every_window_a_framework_set_follows_is_tracked_by_the_gui():
    from orchestrator.tools.tool_windows import WINDOW_DIALOGS, WINDOW_TABS
    tracked = set(WINDOW_DIALOGS.values()) | set(WINDOW_TABS.values())
    named = {w for s in load_builtin(BUILTIN_PATH).values() for w in s.windows}
    assert named <= tracked, sorted(named - tracked)
    assert tracked <= set(WINDOW_IDS)


# --- the command line ----------------------------------------------------------------------------------------------

@pytest.fixture
def cli_run(registry, monkeypatch):
    from types import SimpleNamespace

    from click.testing import CliRunner

    from orchestrator import cli as cli_module
    from orchestrator.Core.framework import FrameworkManager

    class Ctx(cli_module.FrameworkContext):
        def require_framework(self):
            self.framework_manager = cast(FrameworkManager, SimpleNamespace(tool_registry=registry))   # a stand-in
            return self

    def invoke(*args, terminal=True, input=None):
        monkeypatch.setattr(cli_module, "_interactive", lambda: terminal)
        monkeypatch.setattr(cli_module, "_stdout_is_terminal", lambda: terminal)
        return CliRunner().invoke(cli_module.cli, list(args), obj=Ctx(), input=input)
    return invoke


def test_cli_lists_and_shows_the_sets(cli_run):
    import json as json_module
    listing = cli_run("tools", "sets", "list", "--json", terminal=False)
    assert listing.exit_code == 0, listing.output
    names = [s["name"] for s in json_module.loads(listing.stdout)]
    assert names == ["all", "compact", "wizard", "board"]
    shown = cli_run("tools", "sets", "show", "wizard", "--json", terminal=False)
    data = json_module.loads(shown.stdout)
    assert data["windows"] == ["module_wizard"] and "create_target_module" in data["tools"]
    assert cli_run("tools", "sets", "show", "nope", terminal=False).exit_code == 2


def test_cli_changes_need_a_terminal_and_are_audited(cli_run, registry):
    refused = cli_run("tools", "sets", "create", "mine", "--tool", "start_build", terminal=False)
    assert refused.exit_code == 2 and registry.tool_sets.store.get("mine") is None
    made = cli_run("tools", "sets", "create", "mine", "--from", "wizard", "--tool", "start_build")
    assert made.exit_code == 0, made.output
    mine = registry.tool_sets.store.get("mine")
    assert mine.holds("create_target_module") and mine.holds("start_build") and mine.windows == ("module_wizard",)
    edited = cli_run("tools", "sets", "edit", "mine", "--remove", "start_build", "--no-windows")
    assert edited.exit_code == 0, edited.output
    assert not registry.tool_sets.store.get("mine").holds("start_build")
    assert cli_run("tools", "sets", "edit", "compact", "--add", "list_devices").exit_code == 1
    registry.tokens.add("laptop")
    chosen = cli_run("mcp", "token", "set", "laptop", "--tool-set", "mine", "--follow-window")
    assert chosen.exit_code == 0, chosen.output
    assert "mine, follows the open window" in cli_run("mcp", "token", "list", terminal=False).output
    deleted = cli_run("tools", "sets", "delete", "mine", input="y\n")
    assert deleted.exit_code == 0 and "laptop" in deleted.output
    events = [e["tool"] for e in registry.audit.entries(20)]
    assert {"tool_set.create", "tool_set.edit", "tool_set.delete", "mcp_token.tool_set"} <= set(events)


def test_serve_refuses_an_unknown_launch_set(registry):
    pytest.importorskip("mcp")
    from types import SimpleNamespace

    from orchestrator import mcp_server
    framework = SimpleNamespace(tool_registry=registry)
    with pytest.raises(ValueError, match="no tool set named 'nope'"):
        mcp_server.launch_tool_set(framework, "nope")
    mcp_server.launch_tool_set(framework, "board", follow_window=True)
    assert registry.tool_sets.launch == Choice("board", True)
    assert mcp_server.serve_arguments("all") == [] and mcp_server.serve_arguments("board", True) == [
        "--tool-set", "board", "--follow-window"]
