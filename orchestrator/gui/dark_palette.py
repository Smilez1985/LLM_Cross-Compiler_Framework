#!/usr/bin/env python3
"""
The window's dark colours for everything Qt draws itself.

The main window's stylesheet is dark and its rules reach the dialogs it opens (white labels), but a dialog's background,
a check box, a group's title, a list and a table take their colours from the application's palette, which follows the
desktop. On a light desktop that was white text on light grey. The palette is therefore the application's, and dark,
whatever the desktop uses: one place, set once before the first window (gui/app.py).
"""

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

# The stylesheet's own colours (gui/main_window.py), so a window looks the same whoever draws it.
_WINDOW, _FIELD, _BUTTON, _TEXT = "#2b2b2b", "#1e1e1e", "#444444", "#ffffff"
_GREYED, _HINT = "#8c8c8c", "#a0a0a0"
_BOX = "#666666"   # an empty check box or radio button, which would vanish in a field's colour
_ACCENT, _LINK = "#1976d2", "#64b5f6"


def dark_palette() -> QPalette:
    palette = QPalette(QColor(_BUTTON), QColor(_WINDOW))
    role = QPalette.ColorRole
    for name, colour in ((role.Window, _WINDOW), (role.WindowText, _TEXT), (role.Base, _FIELD),
                         (role.AlternateBase, "#262626"), (role.Text, _TEXT), (role.Button, _BUTTON),
                         (role.ButtonText, _TEXT), (role.BrightText, "#ff5252"), (role.ToolTipBase, "#3a3a3a"),
                         (role.ToolTipText, _TEXT), (role.PlaceholderText, _HINT), (role.Highlight, _ACCENT),
                         (role.HighlightedText, _TEXT), (role.Link, _LINK), (role.LinkVisited, "#b39ddb")):
        palette.setColor(name, QColor(colour))
    for name in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, name, QColor(_GREYED))
    return palette


def use_dark_palette(app: Any) -> None:
    """Dark for every window of `app`: the platform's own parts (title bar, native style) and Qt's palette."""
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setPalette(dark_palette())
    boxes = dark_palette()
    boxes.setColor(QPalette.ColorRole.Base, QColor(_BOX))
    for name in ("QCheckBox", "QRadioButton"):
        app.setPalette(boxes, name)


__all__ = ["dark_palette", "use_dark_palette"]
