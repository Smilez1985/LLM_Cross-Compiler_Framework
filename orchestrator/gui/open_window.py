#!/usr/bin/env python3
"""
Which framework window the person has open, for AI apps that follow it (DESIGN, MCP server, tools and permissions;
DESIGN round 137).

An application-wide event filter watches the dialogs of tool_windows.WINDOW_DIALOGS (shown, hidden, closed) and the
main window's tabs of WINDOW_TABS. The open window is the dialog shown last that is still visible, else the main
window's current tab when it is one of those. Each change is written into gui_window.json in the per-user folder
(tool_sets.ToolSetStore.set_open_window, with this process's id); when the GUI ends the file is removed. The MCP
server's watcher reads it and sends list_changed; an AI app that follows the open window then lists that window's set.

Only the window's id is written, never what it shows. The file is the person's state: no tool writes it.
"""

from typing import Any, Callable, List, Optional

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget

from orchestrator.tools.tool_windows import WINDOW_DIALOGS, WINDOW_TABS
from orchestrator.utils.logging import get_logger

logger = get_logger("OpenWindow")
WATCHED = (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Close)


class OpenWindowTracker(QObject):
    """Writes the open framework window on every change (see the module text)."""

    def __init__(self, write: Callable[[str], None], tabs: Any = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._write = write
        self._tabs = tabs
        self._open: List[QWidget] = []   # tracked dialogs in the order they were shown
        self.current = ""
        if tabs is not None:
            tabs.currentChanged.connect(lambda _index: self.update())

    def eventFilter(self, obj, event):  # noqa: N802 - Qt's name
        if event.type() in WATCHED and isinstance(obj, QWidget) and obj.objectName() in WINDOW_DIALOGS:
            if event.type() == QEvent.Type.Show:
                self._forget(obj)
                self._open.append(obj)
                obj.destroyed.connect(lambda _=None, o=obj: self._gone(o))
            else:
                self._forget(obj)
            self.update()
        return False

    def _forget(self, obj: QWidget) -> None:
        self._open = [w for w in self._open if w is not obj]

    def _gone(self, obj: QWidget) -> None:
        self._forget(obj)
        self.update()

    def window(self) -> str:
        """The open window now: the newest visible tracked dialog, else the main window's tracked tab, else ""."""
        for widget in reversed(self._open):
            try:
                if widget.isVisible():
                    return WINDOW_DIALOGS[widget.objectName()]
            except RuntimeError:   # its C++ object is gone
                continue
        if self._tabs is not None:
            try:
                current = self._tabs.currentWidget()
            except RuntimeError:
                return ""
            name = getattr(current, "_open_window_tab", "") if current is not None else ""
            return WINDOW_TABS.get(name, "")
        return ""

    def update(self) -> None:
        now = self.window()
        if now == self.current:
            return
        self.current = now
        try:
            self._write(now)
        except Exception as e:  # noqa: BLE001 - the window still works; AI apps keep their own set
            logger.warning(f"The open window could not be written ({type(e).__name__}: {e}).")

    def stop(self) -> None:
        """The GUI ends: no window is open any more."""
        self._open.clear()
        self.current = "-"   # forces the write
        self._tabs = None
        self.update()


def install(window: Any) -> Optional[OpenWindowTracker]:
    """Installs the tracker for the main window (its tabs of WINDOW_TABS are marked by attribute name) and returns
    it; None without a tool registry with tool sets."""
    registry = getattr(getattr(window, "framework", None), "tool_registry", None)
    resolver = getattr(registry, "tool_sets", None)
    app = QApplication.instance()
    if resolver is None or app is None:
        return None
    tabs = getattr(window, "tabs", None)
    for attribute in WINDOW_TABS:
        page = getattr(window, attribute, None)
        if page is not None:
            page._open_window_tab = attribute
    tracker = OpenWindowTracker(resolver.store.set_open_window, tabs, window)
    tracker.current = "-"   # a file an ended GUI left behind is replaced (or removed) at once
    app.installEventFilter(tracker)
    tracker.update()
    return tracker


__all__ = ["OpenWindowTracker", "install"]
