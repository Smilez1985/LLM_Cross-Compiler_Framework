#!/usr/bin/env python3
"""
Plain-text helpers for every window that shows text the framework did not write itself (delegation design 5.2 R1,
SEC-M2).

Qt guesses whether a text is rich text (Qt.AutoText) in labels, message boxes and tooltips: a model's answer, a file
name or an app's self-reported name that starts with a tag would then be drawn as HTML, with links, images and
styles. Everything here keeps text literal:

* `plain_label()`   a QLabel in Qt.PlainText, selectable, word-wrapped, with no link interaction.
* `plain_box()`     a QMessageBox in Qt.PlainText (the static QMessageBox helpers guess the format); `ask()` is the
                    yes/no question with "No" as the default.
* `plain_tooltip()` a tooltip whose text is shown exactly as given (escaped inside a rich-text container, so Qt's
                    guess can never turn it into markup).
* `button_text()`   a button label with every "&" doubled: a name with an ampersand never becomes a keyboard
                    mnemonic (bubble buttons have none at all, so no key approves anything).
* `mnemonic_text()` a label that keeps the mnemonic of its fixed template and escapes "&" in inserted values.
* `plain_error()`   the error box: what happened, why, one next step, technical details (gui/error_dialog.py).
* `notify()`        a desktop notification with framework text only, markup characters replaced (some systems draw
                    a notification body as markup).
* `display_text()`  multi-line text with hidden characters shown as escapes, line by line; `one_line()` the same
                    for a value that must stay on one line (a parameter can never start a line of its own).
* `error_text()`    why something failed, in the window's language (never str(error)).
"""

import html
from typing import Any, Iterable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QMessageBox, QWidget

from orchestrator.tools.confirmation import visible
from orchestrator.utils.said import in_language, said_of

# A tooltip from plain_tooltip() starts with this container; the panel's test recognizes escaped tooltips by it.
TOOLTIP_PREFIX = "<p style='white-space:pre-wrap'>"
TOOLTIP_SUFFIX = "</p>"
_MARKUP = str.maketrans({"<": "\u2039", ">": "\u203a", "&": "\uff06"})   # look-alikes: never markup on any system

KINDS = {
    "question": QMessageBox.Icon.Question,
    "information": QMessageBox.Icon.Information,
    "warning": QMessageBox.Icon.Warning,
    "critical": QMessageBox.Icon.Critical,
    "none": QMessageBox.Icon.NoIcon,
}


def display_text(value: Any) -> str:
    """`value` as the person sees it: line breaks kept, tabs kept, every other hidden character (bidi overrides,
    zero-width characters, line and paragraph separators, control characters) shown as an escape."""
    text = value if isinstance(value, str) else str(value)
    text = text.replace("\r\n", "\n")
    return "\n".join("\t".join(visible(part) for part in line.split("\t")) for line in text.split("\n"))


def error_text(error: BaseException, lang: Optional[str] = None) -> str:
    """Why something failed, as a window shows it: the message of `error` in `lang` (None: the UI language) when it was
    raised with a sentence of the core (utils/said.py), else its own text; line breaks stay. str(error) would show the
    English sentence in every window."""
    return in_language(said_of(error), lang)


def next_text(error: BaseException, lang: Optional[str] = None) -> str:
    """What the person can do about a refusal of the core (its `next`; "" when it says none), in `lang` (None: the UI
    language) when it is a sentence of utils/said.py."""
    return in_language(getattr(error, "next", "") or "", lang)


def lines_text(lines: Iterable[Any], lang: Optional[str] = None, by: str = "\n") -> str:
    """Sentences of the core under one another (`by` between them), each in `lang` (None: the UI language)."""
    return by.join(in_language(line, lang) for line in lines)


def problems_text(error: BaseException, lang: Optional[str] = None) -> str:
    """Why the build service refused: each of its `problems` on a line of its own, else its message."""
    return lines_text(getattr(error, "problems", None) or [said_of(error)], lang)


def one_line(value: Any, lang: Optional[str] = None) -> str:
    """`value` on one line: every line break and hidden character shown as an escape (a parameter can never pose
    as a line of the framework's own text, design 5.2 R2). A sentence of the core, or an exception raised with one
    (utils/said.py), in `lang` (None: the UI language)."""
    return visible(in_language(said_of(value) if isinstance(value, BaseException) else value, lang))


def plain_label(text: str = "", parent: Optional[QWidget] = None, *, wrap: bool = True,
                selectable: bool = True) -> QLabel:
    """A label that shows `text` literally: plain text, never a link, selectable with mouse and keyboard."""
    label = QLabel(parent)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setOpenExternalLinks(False)
    label.setWordWrap(wrap)
    flags = Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard \
        if selectable else Qt.TextInteractionFlag.NoTextInteraction
    label.setTextInteractionFlags(flags)
    label.setText(text)
    return label


def editable_field(combo: QComboBox) -> QLineEdit:
    """The text field of an editable combo box (for its placeholder or its edits); ValueError for a box that is not
    editable, which has none."""
    field = combo.lineEdit()
    if field is None:
        raise ValueError(f"the combo box {combo.objectName() or '(unnamed)'} is not editable")
    return field


def _exec(box: QMessageBox) -> int:
    """Shows the box modally (tests replace this to answer without a window)."""
    return box.exec()


def plain_box(parent: Optional[QWidget], kind: str, title: str, text: str, *,
              buttons: QMessageBox.StandardButton = QMessageBox.StandardButton.Ok,
              default: Optional[QMessageBox.StandardButton] = None, details: str = "") -> QMessageBox.StandardButton:
    """A message box whose text is plain text, whatever it contains. `kind`: question, information, warning,
    critical or none. Returns the button the person chose (the Escape button when the box was closed)."""
    box = QMessageBox(KINDS[kind], title, "", buttons, parent if isinstance(parent, QWidget) else None)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText(text)
    if details:
        box.setDetailedText(details)   # always plain text in Qt
    if default is not None:
        box.setDefaultButton(default)
        if default == QMessageBox.StandardButton.No and buttons & QMessageBox.StandardButton.No:
            box.setEscapeButton(QMessageBox.StandardButton.No)
    result = _exec(box)
    try:
        return QMessageBox.StandardButton(result)
    except ValueError:
        return QMessageBox.StandardButton.NoButton


def ask(parent: Optional[QWidget], title: str, text: str) -> bool:
    """A yes/no question in plain text with "No" as the default and the Escape answer; True only for "Yes"."""
    answer = plain_box(parent, "question", title, text, buttons=QMessageBox.StandardButton.Yes
                       | QMessageBox.StandardButton.No,
                       default=QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


def plain_tooltip(text: Any) -> str:
    """A tooltip that shows `text` exactly: hidden characters escaped, then every character that could be markup
    escaped inside a rich-text container. setToolTip() is only ever called with this (a source test checks it)."""
    escaped = html.escape(display_text(text), quote=False)
    return f"{TOOLTIP_PREFIX}{escaped}{TOOLTIP_SUFFIX}"


def button_text(template: str, **params: Any) -> str:
    """A button label from a template and parameters (each on one line, hidden characters escaped) with every "&"
    doubled, so neither a name nor the label itself creates a keyboard mnemonic."""
    text = template.format(**{k: one_line(v) for k, v in params.items()}) if params else template
    return text.replace("&", "&&")


def mnemonic_text(template: str, **params: Any) -> str:
    """A label for a menu entry, button, check box or form label that keeps the keyboard mnemonic of its fixed
    template ("&Save", "&Language:") while every "&" in an inserted value is doubled, so a name never creates one.
    Bubbles that approve something use button_text() instead: they have no mnemonic at all."""
    if not params:
        return template
    return template.format(**{k: one_line(v).replace("&", "&&") for k, v in params.items()})


def plain_error(parent: Optional[QWidget], what: str, why: str = "", steps: Any = None,
                action: Any = None, **options: Any) -> int:
    """The error box for the person (Q7): what happened, why, one next step (catalogue steps, or one button
    `action=(label, callable)`), and the English technical details to expand and copy; plain text only. See
    gui/error_dialog.py show_error() for the options (details, next_step, title, lang)."""
    from orchestrator.gui.error_dialog import show_error
    return show_error(parent, what, why=why, steps=steps, action=action, **options)


def notification_text(text: Any) -> str:
    """Framework text for a desktop notification: one line per line, hidden characters escaped, and the characters
    some systems read as markup replaced by look-alikes."""
    return display_text(text).translate(_MARKUP)


def notify(tray: Any, title: str, body: str) -> str:
    """Shows a desktop notification through `tray` (a QSystemTrayIcon) with framework text only; returns the body
    as shown."""
    shown = notification_text(body)
    tray.showMessage(notification_text(title), shown)
    return shown


__all__ = ["TOOLTIP_PREFIX", "display_text", "next_text", "lines_text", "problems_text",
           "one_line", "plain_label", "editable_field", "plain_box",
           "ask", "plain_tooltip",
           "button_text", "mnemonic_text", "plain_error", "notification_text", "notify"]
