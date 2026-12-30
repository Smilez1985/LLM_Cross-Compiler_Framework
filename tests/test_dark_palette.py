#!/usr/bin/env python3
"""The windows are readable whatever the desktop's colours are: Qt's palette is as dark as the main window's stylesheet
(gui/dark_palette.py)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

ROOT = Path(__file__).resolve().parents[1]


def _luminance(colour) -> float:
    def part(value):
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    return 0.2126 * part(colour.redF()) + 0.7152 * part(colour.greenF()) + 0.0722 * part(colour.blueF())


def contrast(a, b) -> float:
    """WCAG 2's contrast ratio."""
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_every_text_stands_out_from_its_background():
    from PySide6.QtGui import QPalette

    from orchestrator.gui.dark_palette import dark_palette
    palette, role = dark_palette(), QPalette.ColorRole
    for text, ground in ((role.WindowText, role.Window), (role.Text, role.Base), (role.Text, role.AlternateBase),
                         (role.ButtonText, role.Button), (role.ToolTipText, role.ToolTipBase),
                         (role.HighlightedText, role.Highlight), (role.Link, role.Window), (role.Link, role.Base),
                         (role.LinkVisited, role.Window), (role.PlaceholderText, role.Base)):
        assert contrast(palette.color(text), palette.color(ground)) >= 4.5, (text, ground)


def test_the_application_uses_it_for_every_window():
    """In a process of its own: a palette belongs to the whole application, here the test run's."""
    code = ("from PySide6.QtWidgets import QApplication, QCheckBox, QDialog\n"
            "from orchestrator.gui.dark_palette import use_dark_palette\n"
            "app = QApplication([])\n"
            "light = QDialog().palette().window().color().lightness()\n"
            "use_dark_palette(app)\n"
            "check = QCheckBox()\n"
            "check.ensurePolished()   # a palette for one class of widgets applies from here on\n"
            "box = check.palette()\n"
            "print(light, QDialog().palette().window().color().lightness(),\n"
            "      box.base().color().lightness() - box.window().color().lightness())\n")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    before, after, box = map(int, out.stdout.split())
    assert before > 200, "the offscreen platform is a light desktop"
    assert after < 60 and box >= 40


def test_the_gui_sets_it_before_its_first_window():
    source = (ROOT / "orchestrator" / "gui" / "app.py").read_text(encoding="utf-8")
    assert source.index("use_dark_palette(app)") < source.index("LanguageSelectionDialog()")
    assert source.index("use_dark_palette(app)") < source.index("PassphrasePrompt(app)")
