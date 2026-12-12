#!/usr/bin/env python3
"""
Tool sets for MCP clients (DESIGN, MCP server, tools and permissions; DESIGN round 137).

A tool set is a named list of tools. What an MCP client lists is the tools of its set that its permissions list: a set
only narrows, never widens, and it never changes a permission. A call to a tool outside the caller's set is refused
(`not_supported`) with a next step that names the sets that have it.

- The framework's sets are in configs/tool_sets.yml (read only): all (the default), compact (the core, at most
  MAX_LISTED_TOOLS for Cursor), wizard, upstream and board. The person's own sets are in the per-user folder
  (tool_sets.yml there), made in the GUI (Ditto > Tool Permissions..., tab Tool Sets) or with `llm-cli tools sets`.
- Every set holds BASE (get_status, report_cannot_do), so an AI can always say what it lacks.
- Which set applies: a named token's own set (`llm-cli mcp token set NAME --tool-set SET`), else the set of the
  process's launch line (`llm-cli mcp serve --tool-set SET`), else all. Ditto, the CLI and the GUI keep every tool.
- Following the open window (opt in per caller, off by default): while the person has a framework window open that a
  set names under `windows`, a caller that follows it lists that window's set instead of its own. The GUI writes the
  open window into gui_window.json in the per-user folder; the MCP server's watcher sends list_changed when it changes.
- A set that does not exist (an own set deleted after a token chose it) or cannot be read leaves only BASE: fail
  closed, never every tool.

No tool, resource or prompt changes a set or a choice: only the person, in the GUI or the CLI.
"""

import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple

import yaml

from orchestrator.utils.atomic import write_private
from orchestrator.utils.file_lock import file_lock
from orchestrator.utils.logging import get_logger

logger = get_logger("ToolSets")

NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?$")  # the same names as tokens
BASE: Tuple[str, ...] = ("get_status", "report_cannot_do")
DEFAULT_SET = "all"
COMPACT_SET = "compact"
BUILTIN_PATH = Path(__file__).resolve().parents[2] / "configs" / "tool_sets.yml"
USER_FILE = "tool_sets.yml"
USER_LOCK = ".tool_sets.lock"
WINDOW_FILE = "gui_window.json"
MAX_FILE_BYTES = 256 * 1024
MAX_SETS = 64
MAX_TITLE = 80
MAX_DESCRIPTION = 300
ALIVE_SECONDS = 1.0  # how long a check of the GUI process is reused


class ToolSetError(ValueError):
    """A set or a change of the sets is not possible; the message is safe to show."""


@dataclass(frozen=True)
class ToolSet:
    """One set: `tools` None holds every tool; BASE is always held."""
    name: str
    title: str
    description: str = ""
    tools: Optional[FrozenSet[str]] = None
    windows: Tuple[str, ...] = ()
    builtin: bool = False

    def holds(self, tool: str) -> bool:
        return self.tools is None or tool in self.tools or tool in BASE

    def listing(self) -> List[str]:
        """The set's tools in a stable order (BASE included); ['all'] for the set of every tool."""
        return ["all"] if self.tools is None else sorted(set(self.tools) | set(BASE))

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "title": self.title, "description": self.description,
                "tools": "all" if self.tools is None else sorted(set(self.tools) | set(BASE)),
                "windows": list(self.windows), "builtin": self.builtin}


def _known_tools() -> FrozenSet[str]:
    from orchestrator.tools.tool_names import KNOWN_TOOLS
    return KNOWN_TOOLS


def _window_ids() -> Tuple[str, ...]:
    from orchestrator.tools.tool_windows import WINDOW_IDS
    return WINDOW_IDS


def check_name(name: str) -> str:
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ToolSetError("A tool set's name has 1 to 32 characters: lower-case letters, digits and '-' "
                           "(not at the start or end).")
    return name


def make_set(name: str, entry: Any, builtin: bool = False) -> ToolSet:
    """A checked ToolSet from one entry of a sets file: every tool a tool of the catalogue, every window one of the
    framework's windows. ToolSetError says what is wrong."""
    check_name(name)
    if not isinstance(entry, dict):
        raise ToolSetError(f"The tool set '{name}' is not a mapping.")
    unknown_keys = sorted(set(entry) - {"title", "description", "tools", "windows"})
    if unknown_keys:
        raise ToolSetError(f"The tool set '{name}' has unknown fields: {', '.join(map(str, unknown_keys))}.")
    title = str(entry.get("title") or name).strip()[:MAX_TITLE]
    description = str(entry.get("description") or "").strip()[:MAX_DESCRIPTION]
    raw = entry.get("tools")
    if raw == "all":
        tools: Optional[FrozenSet[str]] = None
    elif isinstance(raw, list) and raw and all(isinstance(t, str) for t in raw):
        unknown = sorted(set(raw) - _known_tools())
        if unknown:
            raise ToolSetError(f"The tool set '{name}' names tools the framework does not have: "
                               f"{', '.join(unknown)}.")
        tools = frozenset(raw) | frozenset(BASE)
    else:
        raise ToolSetError(f"The tool set '{name}' needs tools: a list of tool names, or 'all'.")
    windows = entry.get("windows") or []
    if not isinstance(windows, list) or not all(isinstance(w, str) for w in windows):
        raise ToolSetError(f"The windows of the tool set '{name}' are a list of window names.")
    unknown = sorted(set(windows) - set(_window_ids()))
    if unknown:
        raise ToolSetError(f"The tool set '{name}' names windows the framework does not have: {', '.join(unknown)}.")
    return ToolSet(name, title, description, tools, tuple(dict.fromkeys(windows)), builtin)


def _read_yaml(path: Path) -> Any:
    with open(path, "rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ToolSetError(f"{path.name} is larger than {MAX_FILE_BYTES // 1024} KiB.")
    return yaml.safe_load(raw.decode("utf-8")) or {}


def parse_sets(data: Any, builtin: bool) -> Dict[str, ToolSet]:
    if not isinstance(data, dict) or data.get("version", 1) != 1:
        raise ToolSetError("The tool sets file is not of version 1.")
    sets = data.get("sets") or {}
    if not isinstance(sets, dict):
        raise ToolSetError("'sets' of the tool sets file is not a mapping.")
    if len(sets) > MAX_SETS:
        raise ToolSetError(f"The tool sets file has more than {MAX_SETS} sets.")
    return {str(name): make_set(str(name), entry, builtin) for name, entry in sets.items()}


def load_builtin(path: Path = BUILTIN_PATH) -> Dict[str, ToolSet]:
    """The framework's own sets; `all` always exists, also when the file is missing."""
    sets = parse_sets(_read_yaml(path), builtin=True) if Path(path).exists() else {}
    sets.setdefault(DEFAULT_SET, ToolSet(DEFAULT_SET, "Every tool", "Every tool the caller's permissions list.",
                                         None, (), True))
    return sets


@dataclass
class OpenWindow:
    """What gui_window.json says: the framework window the person has open now, and the GUI process that wrote it."""
    window: str
    pid: int
    written: str = ""


class ToolSetStore:
    """The framework's sets and the person's own (<per-user folder>/tool_sets.yml, mode 0600, changed under a lock),
    and the open window the GUI writes (<per-user folder>/gui_window.json). Reads are cached by the files' size and
    change time, so the registry can ask for every tool of a listing cheaply."""

    def __init__(self, state_dir: Path, builtin_path: Path = BUILTIN_PATH,
                 alive: Optional[Callable[[int], bool]] = None, clock: Callable[[], float] = time.monotonic):
        self.state_dir = Path(state_dir)
        self.path = self.state_dir / USER_FILE
        self.lock_path = self.state_dir / USER_LOCK
        self.window_path = self.state_dir / WINDOW_FILE
        self.builtin_path = Path(builtin_path)
        self._alive = alive or _pid_alive
        self._clock = clock
        self._lock = threading.RLock()  # own() reads builtin() while it holds the lock
        self._builtin: Optional[Tuple[Any, Dict[str, ToolSet], str]] = None
        self._own: Optional[Tuple[Any, Dict[str, ToolSet], str]] = None
        self._window: Optional[Tuple[Any, Optional[OpenWindow], float, bool]] = None

    # --- reading --------------------------------------------------------------------------------------------------

    @staticmethod
    def _stamp(path: Path) -> Any:
        try:
            st = os.stat(path)
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_size, st.st_ino)

    def builtin(self) -> Dict[str, ToolSet]:
        stamp = self._stamp(self.builtin_path)
        with self._lock:
            if self._builtin is None or self._builtin[0] != stamp:
                try:
                    self._builtin = (stamp, load_builtin(self.builtin_path), "")
                except (OSError, ToolSetError, yaml.YAMLError, UnicodeDecodeError) as e:
                    logger.warning(f"The framework's tool sets cannot be read: {e}")
                    self._builtin = (stamp, load_builtin(Path("/nonexistent")), str(e))
            return self._builtin[1]

    def own_problem(self) -> str:
        """Why the person's own sets cannot be used ("" when they can, or when there are none)."""
        self.own()
        return self._own[2] if self._own else ""

    def own(self) -> Dict[str, ToolSet]:
        """The person's own sets; none when the file is missing or damaged (own_problem says why)."""
        stamp = self._stamp(self.path)
        with self._lock:
            if self._own is None or self._own[0] != stamp:
                self._own = (stamp, *self._read_own(stamp))
            return self._own[1]

    def _read_own(self, stamp: Any) -> Tuple[Dict[str, ToolSet], str]:
        if stamp is None:
            return {}, ""
        try:
            sets = parse_sets(_read_yaml(self.path), builtin=False)
        except (OSError, ToolSetError, yaml.YAMLError, UnicodeDecodeError) as e:
            problem = str(e) if isinstance(e, ToolSetError) else f"{USER_FILE} cannot be read ({type(e).__name__})"
            logger.warning(f"The person's tool sets are not used: {problem}")
            return {}, problem
        clash = sorted(set(sets) & set(self.builtin()))
        if clash:
            problem = f"{USER_FILE} redefines the framework's sets {', '.join(clash)}"
            logger.warning(f"The person's tool sets are not used: {problem}")
            return {}, problem
        return sets, ""

    def all(self) -> Dict[str, ToolSet]:
        """The framework's sets, then the person's own, each group in its file's order."""
        return {**self.builtin(), **self.own()}

    def get(self, name: str) -> Optional[ToolSet]:
        return self.all().get(name)

    def sets_with(self, tool: str) -> List[str]:
        """The sets other than `all` that hold `tool`."""
        return [s.name for s in self.all().values() if s.tools is not None and s.holds(tool)]

    def window_set(self, window: str) -> Optional[ToolSet]:
        """The first set (the framework's before the person's) that names `window`."""
        return next((s for s in self.all().values() if window in s.windows), None)

    # --- the person's changes -------------------------------------------------------------------------------------

    def _write_own(self, sets: Dict[str, ToolSet]) -> None:
        data = {"version": 1, "sets": {}}
        for s in sets.values():
            entry: Dict[str, Any] = {"title": s.title}
            if s.description:
                entry["description"] = s.description
            entry["tools"] = "all" if s.tools is None else sorted(s.tools)
            if s.windows:
                entry["windows"] = list(s.windows)
            data["sets"][s.name] = entry
        header = ("# The person's own tool sets, made in the framework's tool permissions (tab Tool sets) or on its\n"
                  "# command line. A set only narrows what a client lists; it never allows a tool.\n")
        write_private(self.path, header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True))

    def _change(self, change: Callable[[Dict[str, ToolSet]], None]) -> None:
        with file_lock(self.lock_path):
            problem = self.own_problem()
            if problem:
                raise ToolSetError(f"Your tool sets cannot be changed: {problem}. Fix or remove {self.path}.")
            sets = dict(self.own())
            change(sets)
            if len(sets) > MAX_SETS:
                raise ToolSetError(f"At most {MAX_SETS} own tool sets.")
            self._write_own(sets)
        with self._lock:
            self._own = None

    def save(self, name: str, tools: Sequence[str], title: str = "", description: str = "",
             windows: Sequence[str] = (), create: bool = True) -> ToolSet:
        """Creates (`create`) or replaces one of the person's own sets; the framework's sets cannot be changed."""
        check_name(name)
        if name in self.builtin():
            raise ToolSetError(f"'{name}' is one of the framework's tool sets; it cannot be changed. Create a set "
                               "of your own under another name.")
        entry = {"title": title or name, "description": description,
                 "tools": "all" if list(tools) == ["all"] else list(tools), "windows": list(windows)}
        made = make_set(name, entry)

        def change(sets: Dict[str, ToolSet]) -> None:
            if create and name in sets:
                raise ToolSetError(f"A tool set named '{name}' exists already; edit it.")
            if not create and name not in sets:
                raise ToolSetError(f"There is no tool set of yours named '{name}'.")
            sets[name] = made
        self._change(change)
        return made

    def delete(self, name: str) -> ToolSet:
        if name in self.builtin():
            raise ToolSetError(f"'{name}' is one of the framework's tool sets; it cannot be deleted.")
        gone: List[ToolSet] = []

        def change(sets: Dict[str, ToolSet]) -> None:
            if name not in sets:
                raise ToolSetError(f"There is no tool set of yours named '{name}'.")
            gone.append(sets.pop(name))
        self._change(change)
        return gone[0]

    # --- the open window ------------------------------------------------------------------------------------------

    def set_open_window(self, window: str, pid: Optional[int] = None) -> None:
        """Written by the GUI: the framework window the person has open now ("" when none of the windows a set names
        is open)."""
        if window and window not in _window_ids():
            raise ToolSetError(f"'{window}' is not a framework window.")
        if not window:
            try:
                self.window_path.unlink()
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.warning(f"The open window could not be cleared ({type(e).__name__}).")
            return
        write_private(self.window_path, json.dumps({
            "window": window, "pid": int(pid if pid is not None else os.getpid()),
            "written": datetime.now(timezone.utc).isoformat(timespec="seconds")}))

    def open_window(self) -> Optional[OpenWindow]:
        """The open window, or None: no file, a damaged one, or the GUI that wrote it has ended."""
        stamp = self._stamp(self.window_path)
        now = self._clock()
        with self._lock:
            cached = self._window
            if cached is not None and cached[0] == stamp and now - cached[2] < ALIVE_SECONDS:
                return cached[1] if cached[3] else None
        state = self._read_window() if stamp is not None else None
        alive = bool(state is not None and self._alive(state.pid))
        with self._lock:
            self._window = (stamp, state, now, alive)
        return state if alive else None

    def _read_window(self) -> Optional[OpenWindow]:
        try:
            with open(self.window_path, "rb") as f:
                raw = f.read(4097)
            data = json.loads(raw.decode("utf-8")) if len(raw) <= 4096 else None
            if not isinstance(data, dict):
                return None
            window, pid = data["window"], int(data["pid"])
            if window not in _window_ids() or pid <= 0:
                return None
            return OpenWindow(window, pid, str(data.get("written", ""))[:40])
        except (OSError, KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return None

    def signature(self) -> str:
        """What the MCP server's watcher compares: the person's sets and the open window (a list_changed when either
        changes, also when the GUI that wrote the window has ended)."""
        own = self._stamp(self.path)
        window = self.open_window()
        return f"{own}|{window.window if window else ''}"


def _pid_alive(pid: int) -> bool:
    try:
        import psutil
        return psutil.pid_exists(pid)
    except Exception:  # noqa: BLE001 - without a check the window counts as open; the GUI clears it on close
        return True


@dataclass(frozen=True)
class Choice:
    """A caller's choice: its set (None: the default) and whether it follows the open window."""
    tool_set: Optional[str] = None
    follow_window: bool = False


@dataclass
class Effective:
    """The set that applies to a caller now, and why."""
    tool_set: ToolSet
    chosen: str
    reason: str
    missing: bool = False
    window: str = ""


FULL_CALLERS = frozenset({"ditto", "cli", "gui"})  # the framework's own callers keep every tool


@dataclass
class ToolSetResolver:
    """Which set applies to which caller: a named token's own choice, else the launch line's (`launch`), else all.
    Attached to the tool registry (ToolRegistry.attach_tool_sets); the MCP server sets `launch` for its process."""
    store: ToolSetStore
    token_choice: Callable[[str], Optional[Choice]] = field(default=lambda name: None)
    launch: Choice = field(default_factory=Choice)

    def choice(self, actor: str) -> Choice:
        from orchestrator.tools.mcp_tokens import ACTOR_PREFIX
        if actor.startswith(ACTOR_PREFIX):
            own = self.token_choice(actor[len(ACTOR_PREFIX):])
            if own is not None and (own.tool_set or own.follow_window):
                return Choice(own.tool_set or self.launch.tool_set, own.follow_window or self.launch.follow_window)
        return self.launch

    def effective(self, actor: str) -> Optional[Effective]:
        """The set for `actor`, or None for a caller that keeps every tool (Ditto, the CLI, the GUI)."""
        if actor in FULL_CALLERS:
            return None
        choice = self.choice(actor)
        name = choice.tool_set or DEFAULT_SET
        if choice.follow_window:
            window = self.store.open_window()
            if window is not None:
                shown = self.store.window_set(window.window)
                if shown is not None:
                    return Effective(shown, name, f"the open window {window.window}", window=window.window)
        chosen = self.store.get(name)
        if chosen is None:
            problem = self.store.own_problem()
            why = f"the tool set '{name}' does not exist" + (f" ({problem})" if problem else "")
            return Effective(ToolSet(name, name, why, frozenset(BASE)), name, why, missing=True)
        return Effective(chosen, name, "chosen" if choice.tool_set else "the default")

    def hidden(self, tool: str, actor: str) -> str:
        """Why `tool` is outside the caller's set ("" when it is in it)."""
        current = self.effective(actor)
        if current is None or current.tool_set.holds(tool):
            return ""
        return f"it is not in the tool set '{current.tool_set.name}'"

    def refusal_next(self, tool: str) -> str:
        others = self.store.sets_with(tool)
        where = (f"The tool sets {', '.join(others)} have it" if others else "Only the tool set all has it")
        return (f"{where}; the person chooses a client's tool set in the framework (Tool Sets... in its "
                "Ditto menu). Tell the person what you wanted to do.")


def resolver_for(state_dir: Path, tokens: Any = None, builtin_path: Path = BUILTIN_PATH) -> ToolSetResolver:
    """The resolver of a framework home: tokens' choices from the token store (an unreadable store: no choice)."""
    store = ToolSetStore(state_dir, builtin_path)

    def token_choice(name: str) -> Optional[Choice]:
        if tokens is None:
            return None
        try:
            record = tokens.get(name)
        except Exception:  # noqa: BLE001 - the registry refuses such a token anyway
            return None
        if record is None:
            return None
        return Choice(getattr(record, "tool_set", None), bool(getattr(record, "follow_window", False)))
    return ToolSetResolver(store, token_choice)


# --- a person's changes to the sets: one code path for `llm-cli tools sets` and the GUI ------------------------------
# Every function takes the tool registry (its resolver, tokens and audit log) and the person's window as the audit
# actor (cli or gui); none of them is reachable from a tool, a resource or a prompt.

def store_of(registry: Any) -> ToolSetStore:
    resolver = getattr(registry, "tool_sets", None)
    if resolver is None:
        raise ToolSetError("Tool sets are not available (no tool registry).")
    return resolver.store


def tokens_using(registry: Any, name: str) -> List[str]:
    """The named tokens whose own choice is the set `name`."""
    tokens = getattr(registry, "tokens", None)
    if tokens is None:
        return []
    try:
        return [r.name for r in tokens.list() if getattr(r, "tool_set", None) == name]
    except Exception:  # noqa: BLE001 - an unusable token store names none
        return []


def save_own_set(registry: Any, name: str, tools: Sequence[str], actor: str, title: str = "",
                 description: str = "", windows: Sequence[str] = (), create: bool = True,
                 via: Optional[str] = None) -> Tuple[ToolSet, Optional[str]]:
    """Creates (`create`) or replaces one of the person's own sets, audited as tool_set.create or tool_set.edit.
    Returns (the set, why the audit could not record it or None). ToolSetError when nothing was saved."""
    from orchestrator.tools.mcp_tokens import person_change
    store = store_of(registry)
    before = store.own().get(name)
    made = store.save(name, tools, title=title, description=description, windows=windows, create=create)
    problem = person_change(registry, actor, "tool_set.create" if create else "tool_set.edit",
                            {"tool_set": name, "tools": made.listing(), "windows": list(made.windows),
                             "before": before.listing() if before else None, **({"via": via} if via else {})})
    return made, problem


def delete_own_set(registry: Any, name: str, actor: str, via: Optional[str] = None) -> Tuple[List[str],
                                                                                             Optional[str]]:
    """Deletes one of the person's own sets, audited as tool_set.delete. Returns (the tokens that chose it: they list
    only the base tools until the person chooses another set, why the audit could not record it or None)."""
    from orchestrator.tools.mcp_tokens import person_change
    store = store_of(registry)
    users = tokens_using(registry, name)
    gone = store.delete(name)
    problem = person_change(registry, actor, "tool_set.delete",
                            {"tool_set": name, "tools": gone.listing(), "tokens": users,
                             **({"via": via} if via else {})})
    return users, problem


__all__ = ["BASE", "BUILTIN_PATH", "COMPACT_SET", "Choice", "DEFAULT_SET", "Effective", "FULL_CALLERS", "NAME_RE",
           "OpenWindow", "ToolSet", "ToolSetError", "ToolSetResolver", "ToolSetStore", "USER_FILE", "WINDOW_FILE",
           "check_name", "delete_own_set", "load_builtin", "make_set", "parse_sets", "resolver_for", "save_own_set",
           "store_of", "tokens_using"]
