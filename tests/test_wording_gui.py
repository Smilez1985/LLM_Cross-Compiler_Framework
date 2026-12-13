"""The wording toolkit's GUI parts (wave 6, f-words; DESIGN round 10, V6, Q1, Q7), offscreen.

The hover card explains a technical term while the mouse rests on it, stays while the mouse is on the card and opens
its link only on a click; F1 and a "?" button open it for the keyboard. The error box says what happened in the
person's language, folds the English technical details away (redacted, copyable) and never draws HTML from data.
Empty states, mnemonics and accessible names; the German form of address in File > Settings... and the first-run
hook; the Builder's Format and Quantization labels as the first real places.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

pytest.importorskip("PySide6")   # the GUI's tests; the install without the 'gui' extra skips them
from orchestrator.gui import error_dialog, explain, plain  # noqa: E402
from orchestrator.utils import localization
from orchestrator.utils.l10n_glossary import TERMS

pytestmark = pytest.mark.usefixtures("qapp")
MARKUP = '<b>bold</b> & <a href="https://evil.example">link</a>'


@pytest.fixture
def opened(monkeypatch):
    """Records what would open in the web browser; nothing really opens."""
    urls = []
    monkeypatch.setattr(explain, "_open_url", lambda url: urls.append(url) or True)
    yield urls
    explain.hover_controller().close_card()


@pytest.fixture
def language_state(monkeypatch):
    """The UI language and the form of address are back as they were after the test."""
    instance = localization._instance
    lang = instance.current_lang if instance is not None else None
    monkeypatch.setattr(localization, "_instance", instance)
    monkeypatch.setattr(localization, "_form_of_address", "du")
    yield
    if instance is not None:
        instance.current_lang = lang


def _send(widget, kind):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    return QApplication.sendEvent(widget, QEvent(kind))


def _shown_label(text, *terms):
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    holder = QWidget()
    label = explain.term_label(text, *terms, parent=holder)
    QVBoxLayout(holder).addWidget(label)
    holder.show()
    return holder, label


# --- the hover card -------------------------------------------------------------------------------------------------

def test_the_card_shows_after_resting_stays_on_the_card_and_hides_after_leaving(opened):
    from PySide6.QtCore import QEvent, Qt
    holder, label = _shown_label("Quantization:", "quantization")
    controller = explain.hover_controller()
    _send(label, QEvent.Type.Enter)
    assert controller.show_timer.isActive() and controller.pending is label and controller.card is None
    controller.show_timer.timeout.emit()
    card = controller.card
    assert card is not None and card.isVisible() and card.terms == ["quantization"]
    assert card.windowFlags() & Qt.WindowType.ToolTip and not card.pinned, "a hover card, never a focus-taking window"
    assert card.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert opened == [], "nothing opens before the person clicks"
    _send(label, QEvent.Type.Leave)
    assert controller.hide_timer.isActive()
    _send(card, QEvent.Type.Enter)
    assert not controller.hide_timer.isActive(), "the card stays while the mouse is on it"
    _send(card, QEvent.Type.Leave)
    assert controller.hide_timer.isActive()
    controller.hide_timer.timeout.emit()
    assert controller.card is None
    holder.close()


def test_leaving_before_the_delay_shows_nothing_and_a_click_closes_the_card(opened):
    from PySide6.QtCore import QEvent
    holder, label = _shown_label("KV cache", "kv_cache")
    controller = explain.hover_controller()
    _send(label, QEvent.Type.Enter)
    _send(label, QEvent.Type.Leave)
    assert not controller.show_timer.isActive() and controller.pending is None and controller.card is None
    controller.show_for(label)
    assert controller.owner is label
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(label, QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(2, 2),
                                              label.mapToGlobal(QPointF(2, 2)),
                                              Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                                              Qt.KeyboardModifier.NoModifier))
    assert controller.card is None, "clicking the control itself puts the card away"
    holder.close()


def test_a_widget_deleted_while_waiting_or_showing_is_forgotten(opened):
    import shiboken6
    from PySide6.QtCore import QEvent
    controller = explain.hover_controller()
    holder, label = _shown_label("GGUF", "gguf")
    _send(label, QEvent.Type.Enter)
    assert controller.pending is label
    shiboken6.delete(holder)   # the window closes while the card waits for the delay
    assert controller.pending is None and not controller.show_timer.isActive()
    controller.show_timer.timeout.emit()
    assert controller.card is None
    holder, label = _shown_label("RKLLM", "rkllm")
    controller.show_for(label)
    assert controller.card is not None
    shiboken6.delete(holder)
    assert controller.card is None and controller.owner is None, "the card goes with its window"


def test_the_card_of_a_field_in_a_modal_dialog_can_be_used(opened):
    """Review fix: the card was a window of its own without a parent, so while a modal dialog was open (File >
    Settings..., the deletion list, a wizard, the error box) Qt blocked it like any other window: the mouse could not
    reach it (it went away 400 ms after leaving the label) and its link could not be clicked. The card now belongs to
    the window of the widget it explains."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget
    main = QWidget()
    main.resize(300, 200)
    main.show()
    dialog = QDialog(main)
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    label = explain.term_label("Quantization:", "quantization", parent=dialog)
    QVBoxLayout(dialog).addWidget(label)
    dialog.show()
    assert QTest.qWaitForWindowExposed(dialog)
    controller = explain.hover_controller()
    card = controller.show_for(label)
    assert QTest.qWaitForWindowExposed(card)
    assert card.window() is card and card.windowFlags() & Qt.WindowType.ToolTip, \
        "still a hover card, not part of the dialog"
    assert card.windowHandle().transientParent() is dialog.windowHandle(), \
        "it belongs to the dialog, so the dialog's modality does not block it (mouse, Enter and Leave)"
    link = card.links[0]
    center = link.mapTo(card, link.rect().center())
    QTest.mouseClick(card.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(center.x(),
                                                                                                            center.y()))
    assert opened == [TERMS["quantization"].link], "its link opens on a click, also over a modal dialog"
    dialog.close()
    main.close()


def test_the_link_opens_only_on_a_click_and_only_glossary_links(opened):
    from PySide6.QtWidgets import QPushButton
    card = explain.HoverCard(["qdrant"], lang="en")
    link = card.findChild(QPushButton, "glossary_link_qdrant")
    assert link is not None
    assert "qdrant.tech" in link.text() and link.accessibleDescription() == TERMS["qdrant"].link
    assert link.focusPolicy() != 0 and link.accessibleName() == "Learn more: qdrant.tech"
    assert opened == []
    link.click()
    assert opened == [TERMS["qdrant"].link]
    assert explain.open_link("http://en.wikipedia.org/wiki/SHA-2") is False
    assert explain.open_link("https://evil.example/") is False
    assert opened == [TERMS["qdrant"].link], "an address outside the glossary never opens"


def test_the_card_speaks_the_persons_language_and_shows_text_literally(opened):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel, QPushButton
    card = explain.HoverCard(["npu"], context=MARKUP, lang="de")
    texts = [label.text() for label in card.findChildren(QLabel)]
    assert texts[0] == MARKUP and texts[1] == "NPU" and texts[2].startswith("Neural Processing Unit: ein Teil")
    assert all(label.textFormat() == Qt.TextFormat.PlainText for label in card.findChildren(QLabel))
    link = card.findChild(QPushButton, "glossary_link_npu")
    assert link is not None
    assert link.property(explain.URL_PROPERTY) == "https://de.wikipedia.org/wiki/KI-Beschleuniger"
    assert link.text().startswith("Mehr dazu: de.wikipedia.org")
    assert card.accessibleName() == "Erklärung: NPU"


def test_the_card_replaces_the_tooltip_and_keeps_its_text(opened):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel
    combo = QComboBox()
    combo.setToolTip(plain.plain_tooltip("Pick a type <b>now</b>"))
    explain.explain(combo, "q4_k_m")
    combo.show()
    QApplication.sendEvent(combo, QHelpEvent(QEvent.Type.ToolTip, QPoint(2, 2), combo.mapToGlobal(QPoint(2, 2))))
    card = explain.hover_controller().card
    assert card is not None and card.terms == ["q4_k_m"]
    assert card.findChildren(QLabel)[0].text() == "Pick a type <b>now</b>", "the widget's own tooltip comes first"
    combo.close()


def test_the_card_shows_a_plain_tooltip_exactly_as_the_tooltip_did(opened):
    """Review fix: the card read every tooltip as HTML, so a plain tooltip with angle brackets lost words ("Size < 4 GB
    and <model> name" became "Size name"), while Qt shows such a tooltip as plain text."""
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel
    combo = QComboBox()
    combo.setToolTip("Size < 4 GB and <model> name")
    explain.explain(combo, "gguf")
    combo.show()
    QApplication.sendEvent(combo, QHelpEvent(QEvent.Type.ToolTip, QPoint(2, 2), combo.mapToGlobal(QPoint(2, 2))))
    card = explain.hover_controller().card
    assert card is not None
    assert card.findChildren(QLabel)[0].text() == "Size < 4 GB and <model> name"
    combo.setToolTip("<b>bold</b> words")   # rich text, as Qt itself reads it
    assert explain._tooltip_text(combo) == "bold words"
    combo.close()


def test_marking_keeps_the_widgets_own_description_and_tooltip_for_screen_readers():
    """Review fix: explain() replaced the accessible description, and Qt reads a set description instead of the
    tooltip, so a screen reader lost what the window said about the widget; now that comes first."""
    from PySide6.QtWidgets import QComboBox, QPushButton
    combo = QComboBox()
    combo.setAccessibleDescription("The models this target can build.")
    explain.explain(combo, "q4_k_m")
    assert combo.accessibleDescription().startswith("The models this target can build. About 4.5 bits per weight")
    explain.explain(combo, "q8_0")   # marked again: the own part once, both terms
    description = combo.accessibleDescription()
    assert description.count("The models this target can build.") == 1 and "8 bits per weight" in description
    button = QPushButton("Build")
    button.setToolTip(plain.plain_tooltip("Starts the build <now>"))
    explain.explain(button, "gguf")
    assert button.accessibleDescription().startswith("Starts the build <now> The file format llama.cpp uses")
    assert TERMS["gguf"].link in button.accessibleDescription()


def test_a_retranslated_tooltip_replaces_the_old_one_in_the_description():
    """Review fix: the widget's own part of the description was remembered at the first mark, so after a language
    switch (new tooltip, explain() again in the new language) the screen reader still read the old tooltip. Only a
    description the window set itself is remembered; a tooltip is read anew each time."""
    from PySide6.QtWidgets import QComboBox
    combo = QComboBox()
    combo.setToolTip(plain.plain_tooltip("Pick the quantization type"))
    explain.explain(combo, "q4_k_m", lang="en")
    assert combo.accessibleDescription().startswith("Pick the quantization type About 4.5 bits")
    combo.setToolTip(plain.plain_tooltip("Wähle den Quantization-Typ"))
    explain.explain(combo, "q4_k_m", lang="de")
    description = combo.accessibleDescription()
    assert description.startswith("Wähle den Quantization-Typ Etwa 4,5 Bit") and "Pick the" not in description
    combo.setAccessibleDescription("Eigene Beschreibung des Fensters.")   # the window sets its own text again
    explain.explain(combo, "q4_k_m", lang="de")
    assert combo.accessibleDescription().startswith("Eigene Beschreibung des Fensters. Etwa 4,5 Bit")


def test_only_plain_f1_opens_the_card(opened):
    """Review fix: Shift+F1, Ctrl+F1 and the like were taken too (and kept from window shortcuts); only F1 itself is
    the glossary's key."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QComboBox
    combo = QComboBox()
    explain.explain(combo, "gguf")
    combo.show()
    for modifier in (Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier,
                     Qt.KeyboardModifier.AltModifier):
        QApplication.sendEvent(combo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1, modifier))
        assert explain.hover_controller().card is None, modifier
        override = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_F1, modifier)
        override.ignore()
        QApplication.sendEvent(combo, override)
        assert not override.isAccepted(), modifier
    QApplication.sendEvent(combo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1, Qt.KeyboardModifier.KeypadModifier))
    assert explain.hover_controller().card is not None, "F1 itself, wherever the key sits"
    explain.hover_controller().close_card()
    combo.close()


def test_f1_and_the_help_button_open_a_pinned_card_for_the_keyboard(opened):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QComboBox
    combo = QComboBox()
    label = explain.term_label("&Format:", "model_format", buddy=combo)
    assert label.buddy() is combo and combo.accessibleName() == "Format"
    assert "GGUF runs with llama.cpp" in combo.accessibleDescription()
    combo.show()
    QApplication.sendEvent(combo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier))
    card = explain.hover_controller().card
    assert card is not None and card.pinned and card.windowFlags() & Qt.WindowType.Popup == Qt.WindowType.Popup
    assert card.terms == ["model_format"]
    QApplication.sendEvent(card, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert not card.isVisible()
    button = explain.help_button("kv_cache")
    assert button.text() == "?" and button.accessibleName() == "Explain KV cache"
    assert button.focusPolicy() == Qt.FocusPolicy.StrongFocus
    button.show()
    button.click()
    card = explain.hover_controller().card
    assert card is not None and card.pinned and card.terms == ["kv_cache"]
    combo.close()
    button.close()


def test_f1_on_a_marked_field_wins_over_a_windows_f1_shortcut(opened):
    """Review fix: F1 is the usual shortcut for Help; with a window action on F1 (the shell chain's Help menu) the
    shortcut took the key and the field's card never opened. A marked field claims F1 for itself; elsewhere in the
    window F1 still triggers the action."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QAction, QKeySequence
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QComboBox, QLineEdit, QVBoxLayout, QWidget
    window = QWidget()
    layout = QVBoxLayout(window)
    combo, other = QComboBox(), QLineEdit()
    layout.addWidget(combo)
    layout.addWidget(other)
    label = explain.term_label("Quantization:", "quantization", parent=window, buddy=combo)
    layout.addWidget(label)
    helped = []
    action = QAction("Manual", window)
    action.setShortcut(QKeySequence(Qt.Key.Key_F1))
    action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    action.triggered.connect(lambda: helped.append("manual"))
    window.addAction(action)
    window.show()
    window.activateWindow()
    QTest.qWaitForWindowActive(window, 2000)   # a window shortcut needs the active window
    other.setFocus()
    QTest.keyClick(other, Qt.Key.Key_F1)
    if helped != ["manual"]:
        window.close()
        pytest.skip("this platform plugin does not deliver window shortcuts to an offscreen window")
    combo.setFocus()
    QTest.keyClick(combo, Qt.Key.Key_F1)
    card = explain.hover_controller().card
    assert card is not None and card.pinned and card.terms == ["quantization"], "the field's F1 opens its card"
    assert helped == ["manual"], "and the Help shortcut did not fire for it"
    explain.hover_controller().close_card()
    window.close()


def test_the_keyboard_reaches_a_marked_group_box_and_the_lint_finds_unreachable_labels(opened):
    """A group box (mark_terms_in marks its title) takes no focus: F1 in a field inside it reaches the group's card,
    because the field leaves F1 to its parents; a field marked itself opens its own card. Review fix: a marked label
    that no key reaches (no buddy, no "?" button for its terms) was not found by accessibility_problems."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QLineEdit, QVBoxLayout, QWidget
    from orchestrator.gui import accessible
    window = QWidget()
    outer = QVBoxLayout(window)
    box = QGroupBox("Confirm the SSH host key")
    inner = QVBoxLayout(box)
    field = QLineEdit()
    field.setAccessibleName("Fingerprint shown by the board")
    own = QLineEdit()
    own.setAccessibleName("Address")
    explain.explain(own, "port")
    inner.addWidget(field)
    inner.addWidget(own)
    outer.addWidget(box)
    loose = QLabel("Uses the KV cache")
    loose.setObjectName("lbl_loose")
    outer.addWidget(loose)
    assert explain.mark_terms_in(window) == 2
    window.show()
    QApplication.sendEvent(field, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier))
    card = explain.hover_controller().card
    assert card is not None and card.pinned and card.terms == ["ssh_host_key"]
    explain.hover_controller().close_card()
    QApplication.sendEvent(own, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier))
    card = explain.hover_controller().card
    assert card is not None and card.terms == ["port"], "a field marked itself: its own card"
    explain.hover_controller().close_card()
    assert field.accessibleDescription() == "", "the group's explanation is not read again for every field"
    problems = accessible.accessibility_problems(window)
    assert [p for p in problems if p.startswith("lbl_loose:")] == \
        ["lbl_loose: a marked label that no key reaches needs a buddy or a help button (kv_cache)"]
    outer.addWidget(explain.help_button("kv_cache"))
    assert not [p for p in accessible.accessibility_problems(window) if p.startswith("lbl_loose:")]
    window.close()


def test_explain_marks_the_widget_for_screen_readers_and_refuses_unknown_terms():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel
    label = QLabel("GGUF")
    assert explain.explain(label, "gguf") is label
    assert label.property(explain.TERMS_PROPERTY) == ["gguf"]
    assert TERMS["gguf"].link in label.accessibleDescription()
    assert label.accessibleDescription().startswith("The file format llama.cpp uses")
    assert label.cursor().shape() == Qt.CursorShape.WhatsThisCursor
    explain.explain(label, "llama_cpp", "gguf")
    assert label.property(explain.TERMS_PROPERTY) == ["gguf", "llama_cpp"], "each term once"
    with pytest.raises(KeyError):
        explain.explain(label, "gguff")
    with pytest.raises(ValueError):
        explain.explain(label)


def test_mark_terms_finds_terms_in_labels_buttons_and_group_boxes():
    from PySide6.QtWidgets import QGroupBox, QLabel, QPushButton, QVBoxLayout, QWidget
    window = QWidget()
    layout = QVBoxLayout(window)
    text = QLabel("Build a GGUF with an importance matrix")
    button = QPushButton("&Token")
    box = QGroupBox("Confirm the SSH host key")
    for widget in (text, button, box):
        layout.addWidget(widget)
    assert explain.mark_terms(text) == ["gguf", "imatrix"]
    assert explain.mark_terms(button) == [], "a word with several meanings is never marked by itself"
    assert explain.mark_terms_in(window) == 2
    assert box.property(explain.TERMS_PROPERTY) == ["ssh_host_key"]


@pytest.mark.parametrize("lang", ["en", "de"])
def test_a_marked_term_in_a_text_with_a_menu_path(lang, opened):
    """Merge seam (a0's {path:} places + f-words' hover card): a text that names a place gets the filled mouse path
    in the label, the card and the screen reader's description, and its terms are marked; the menu titles the path
    passes through are not terms of the text (a path under the Ditto menu got Ditto's card before, a place on the
    Deployment tab the card of deployment)."""
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
    from orchestrator.utils.localization import ui_text
    from orchestrator.utils.next_steps import mouse_path
    window = QWidget()
    layout = QVBoxLayout(window)
    off = QLabel(ui_text("storage.convert.off", lang))            # "... Turn it on under {path:act_ditto_settings}."
    off.setToolTip(ui_text("storage.convert.off", lang))
    proposal = QLabel(ui_text("chat.notice.proposal", lang, who="Claude", build="b1"))   # under the Ditto menu
    kept = QLabel(ui_text("save.kept", lang, path="output"))      # {path:btn_deploy_save}, on the Deployment tab
    named = QLabel(f"Ditto: {ui_text('storage.convert.off', lang)}")
    for widget in (off, proposal, kept, named):
        layout.addWidget(widget)
    path = mouse_path("act_ditto_settings", lang)
    assert path.startswith("Ditto > ") and path in off.text() and "{path:" not in off.text()
    expected = ["knowledge_base"] if lang == "en" else []   # German says Wissensdatenbank (not found by name)
    assert explain.mark_terms(off, lang) == expected
    assert explain.mark_terms(proposal, lang) == [] and explain.mark_terms(kept, lang) == []
    assert explain.mark_terms(named, lang)[0] == "ditto", "a term the sentence itself names stays marked"
    explain.explain(off, "knowledge_base", lang=lang)
    assert off.accessibleDescription().startswith(off.toolTip()) and path in off.accessibleDescription()
    assert "{path:" not in off.accessibleDescription()
    window.show()
    card = explain.hover_controller().show_for(off)
    shown = [w.text() for w in card.findChildren(QLabel)]
    assert shown[0] == off.toolTip() and path in shown[0], "the card's context is the tooltip with the filled path"
    assert all("{path:" not in t for t in shown)
    assert card.terms == ["knowledge_base"]


# --- mnemonics and accessible names ---------------------------------------------------------------------------------

def test_mnemonic_text_keeps_the_templates_mnemonic_and_escapes_values():
    from PySide6.QtWidgets import QPushButton
    assert plain.mnemonic_text("&Save {name}", name="A&B") == "&Save A&&B"
    assert plain.mnemonic_text("&Language:") == "&Language:"
    assert plain.mnemonic_text("&Run {x}", x="a\nz") == "&Run a\\u000az", "a value stays on one line"
    assert plain.button_text("Q & A") == "Q && A", "bubble buttons keep having no mnemonic at all"
    button = QPushButton(plain.mnemonic_text("&Save {name}", name="A&B"))
    raw = QPushButton("&Save")
    if raw.shortcut().isEmpty():
        pytest.skip("this platform creates no mnemonics from '&'")
    assert not button.shortcut().isEmpty() and button.shortcut().toString().endswith("S")


def test_accessibility_helpers():
    from PySide6.QtWidgets import QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget
    from orchestrator.gui import accessible
    assert accessible.accessible_text("&Language:") == "Language"
    assert accessible.accessible_text("Q && A") == "Q & A"
    window = QWidget()
    layout = QVBoxLayout(window)
    icon = QToolButton()
    icon.setObjectName("btn_icon")
    field = QLineEdit()
    field.setObjectName("edit_name")
    label = QLabel("&Name:")
    for widget in (label, field, icon):
        layout.addWidget(widget)
    problems = accessible.accessibility_problems(window)
    assert any(p.startswith("btn_icon:") for p in problems) and any(p.startswith("edit_name:") for p in problems)
    accessible.pair(label, field)
    accessible.name_icon_button(icon, "Refresh the list")
    assert field.accessibleName() == "Name" and label.buddy() is field
    assert icon.toolTip().startswith(plain.TOOLTIP_PREFIX)
    assert accessible.accessibility_problems(window) == []


# --- the error box --------------------------------------------------------------------------------------------------

@pytest.fixture
def boxes(monkeypatch):
    shown = []
    monkeypatch.setattr(error_dialog, "_exec", lambda dialog: shown.append(dialog) or 0)
    return shown


def test_the_error_box_says_what_happened_and_folds_the_redacted_details_away(boxes):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    token = "hf_" + "Q7x" * 12   # the shape of a Hugging Face token, made up
    home_file = str(Path.home() / "logs" / "build.log")
    error_dialog.show_error(None, MARKUP, why="The board did not answer.", next_step="Check its network cable.",
                            details=f"ConnectionError: timed out\n token={token}\n see {home_file}", lang="en")
    box = boxes[-1]
    assert box.windowTitle() == "Something did not work"
    assert box.summary.text() == MARKUP and box.summary.textFormat() == Qt.TextFormat.PlainText, "never HTML from data"
    assert box.why.text() == "The board did not answer." and box.next.text() == "Next step: Check its network cable."
    assert box.btn_details.text() == "Technical details" and not box.btn_details.isChecked()
    assert box.details.isHidden(), "the details are folded away"
    assert token not in box.details_text and str(Path.home()) not in box.details_text
    assert "build.log" in box.details_text and "ConnectionError: timed out" in box.details_text
    box.btn_details.click()
    assert not box.details.isHidden() and box.details.toPlainText() == box.details_text
    box.btn_copy.click()
    assert QApplication.clipboard().text() == box.details_text
    assert box.copied.text() == "Copied to the clipboard."


def test_the_error_box_in_german_with_one_button(boxes, language_state):
    calls = []
    plain.plain_error(None, "Der Build ist fehlgeschlagen.", "Das Board antwortet nicht.",
                      action=("&Open log folder", lambda: calls.append("open")), details="Traceback ...", lang="de")
    box = boxes[-1]
    assert box.windowTitle() == "Etwas hat nicht geklappt" and box.btn_details.text() == "Technische Details"
    assert box.btn_copy.text() == "Details kopieren"
    assert box.details_hint.text().startswith("Auf Englisch, ohne Geheimnisse und ohne deinen Home-Ordner")
    assert box.btn_action.text() == "&Open log folder", "the button keeps its mnemonic"
    box.btn_action.click()
    assert calls == ["open"] and box.result() == 1
    localization.set_form_of_address("sie")
    plain.plain_error(None, "x", details="y", lang="de")
    assert "ohne Ihren Home-Ordner" in boxes[-1].details_hint.text(), "the person's form of address"


def test_the_error_box_for_an_exception(boxes):
    try:
        raise ValueError("bad value for the port")
    except ValueError as e:
        setattr(e, "steps", ["Open the board's settings and choose another port."])   # read with getattr
        error_dialog.show_exception(None, e, lang="en")
    box = boxes[-1]
    assert box.summary.text() == "Something did not work" and not box.details.isHidden(), \
        "without a localized summary the facts are visible at once"
    assert "Traceback" in box.details_text and "ValueError: bad value for the port" in box.details_text
    assert box.next.text() == "Next step: Open the board's settings and choose another port."
    error_dialog.show_error(None, "Nothing went wrong in the details.", lang="en")
    assert boxes[-1].btn_details is None, "no details, no toggle"


def test_the_error_box_shows_no_secret_anywhere(boxes):
    """Review fix: only the technical details were redacted; a summary, reason or next step made from an error's
    text (str(e) with a token in it) showed the secret in the box."""
    token = "hf_" + "Z9q" * 12   # the shape of a Hugging Face token, made up
    error_dialog.show_error(None, f"Upload failed: {token}", why=f"The server refused {token}.",
                            next_step=f"Sign in again instead of {token}.", details=f"token={token}", lang="en",
                            steps=None)
    box = boxes[-1]
    for label in (box.summary, box.why, box.next):
        assert token not in label.text() and label.text(), label.objectName()
    assert box.summary.text().startswith("Upload failed: ") and token not in box.details_text
    error_dialog.show_error(None, "x", steps=[f"Paste {token} nowhere."], lang="en")
    assert token not in boxes[-1].next.text() and boxes[-1].next.text().startswith("Next step: Paste ")


def test_the_error_box_never_shows_a_step_object_as_its_repr(boxes, monkeypatch):
    """Review fix: without chain a0's StepsRow the steps were shown as str(step), and a catalogue step (a NextStep
    object) would have shown as "NextStep(id=..., values=...)". A step object is rendered by the catalogue (a0's
    next_steps.rendered for the GUI) or left out; a plain sentence stays as it is."""
    import types as _types

    class Step:   # a catalogue step as chain a0 makes it: not text
        def __init__(self, step_id):
            self.id = step_id

        def __repr__(self):
            return f"NextStep(id={self.id!r}, values={{}})"

    monkeypatch.setitem(__import__("sys").modules, "orchestrator.gui.next_step_widgets", None)
    monkeypatch.setitem(__import__("sys").modules, "orchestrator.utils.next_steps", None)
    error_dialog.show_error(None, "Building failed.", steps=[Step("runtime.install"), "Free some disk space."],
                            lang="en")
    assert boxes[-1].next.text() == "Next step: Free some disk space.", "no renderer: the object is left out"
    error_dialog.show_error(None, "Building failed.", steps=[Step("runtime.install")], lang="en")
    assert boxes[-1].next is None
    calls = []

    def rendered(steps, audience, lang=None, channel=None, here=None):
        calls.append((audience, lang))
        return [_types.SimpleNamespace(text=f"Install the runtime: Ditto > Local Runtime... ({s.id})")
                for s in steps if isinstance(s, Step)]

    fake = _types.ModuleType("orchestrator.utils.next_steps")
    setattr(fake, "rendered", rendered)
    monkeypatch.setitem(__import__("sys").modules, "orchestrator.utils.next_steps", fake)
    error_dialog.show_error(None, "Building failed.", steps=[Step("runtime.install"), "Free some disk space."],
                            lang="de")
    assert boxes[-1].next.text() == ("Nächster Schritt: Install the runtime: Ditto > Local Runtime... "
                                     "(runtime.install)\nNächster Schritt: Free some disk space.")
    assert calls and all(c == ("gui", "de") for c in calls), "the GUI's rendering: a mouse path, never a command"
    assert "NextStep(" not in boxes[-1].next.text()


def test_the_error_box_shows_a0s_error_report_in_german_with_the_english_details(boxes, language_state):
    """Merge seam (Q7): a0's error_report() fills f-words' box. The person reads the German summary, the next step
    as its German mouse path with an [Open] button (a0's StepsRow), never a command, and the English technical
    detail folded away, redacted."""
    from PySide6.QtWidgets import QLabel, QPushButton
    from orchestrator.gui.next_step_widgets import StepsRow
    from orchestrator.utils import next_steps as ns

    class DiskFull(ns.WithSteps, OSError):
        code = "insufficient_resources"

    token = "hf_" + "D1s" * 12   # the shape of a Hugging Face token, made up
    error = DiskFull(f"No space left on device while saving (token={token})").with_steps("images.free")
    error_dialog.show_error(None, lang="de", **ns.error_report(error, "de").dialog_kwargs())
    box = boxes[-1]
    assert box.windowTitle() == "Etwas hat nicht geklappt"
    assert box.summary.text() == "Es ist nicht genug Platz da (Speicherplatz oder Arbeitsspeicher)."
    assert box.next.heading.text() == "Nächster Schritt:" and box.next.lines is None
    assert isinstance(box.next.row, StepsRow) and [r.step_id for r in box.next.row.rows] == ["images.free"]
    shown = [w.text() for w in box.findChildren(QLabel) + box.findChildren(QPushButton)]
    step = next(t for t in shown if t.startswith("Speicherplatz freigeben"))
    assert " > " in step, "the German mouse path"
    assert "Öffnen" in [b.text() for b in box.next.row.buttons]
    assert not any("llmcf" in t or "llm-cli" in t for t in shown), "never a command for the person"
    assert box.details.isHidden() and "DiskFull: No space left on device" in box.details_text, "English, folded"
    assert token not in box.details_text and all(token not in t for t in shown)


def test_the_error_box_keeps_every_plain_sentence_beside_a0s_steps(boxes):
    """Merge fix: f-words gave every step to a0's StepsRow once it existed, but StepsRow reads step ids only, so a
    plain sentence vanished from the box (and its "Next step:" line with it). Sentences stay plain lines, a Line's
    own steps and a bare step id go to the row, and nothing unknown shows as an id."""
    from orchestrator.utils import next_steps as ns
    error_dialog.show_error(None, "Saving failed.", lang="en",
                            steps=["Close the other program first.", ns.NextStep("images.free")])
    box = boxes[-1]
    assert box.next.lines.text() == "Next step: Close the other program first."
    assert box.next.heading.text() == "Next step:" and [r.step_id for r in box.next.row.rows] == ["images.free"]
    error_dialog.show_error(None, "Saving failed.", lang="en",
                            steps=[ns.Line("The disk is full.", steps=["images.free"]), "trash.empty"])
    box = boxes[-1]
    assert box.next.lines.text() == "Next step: The disk is full."
    assert [r.step_id for r in box.next.row.rows] == ["trash.empty", "images.free"]
    error_dialog.show_error(None, "Saving failed.", lang="en", steps=[ns.NextStep("nothing.known")])
    assert boxes[-1].next is None, "a step no version knows shows nothing, never its id"


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_error_box_has_one_title_however_it_is_opened(boxes, lang):
    """Merge seam (review w6-base-v): a0's error_report() titled the box "Something did not work" ("Etwas hat nicht
    geklappt"), f-words' own default "Something went wrong" ("Etwas ist schiefgelaufen"): the same box had two names
    depending on the way a window opened it. One title, in both languages."""
    from orchestrator.utils import next_steps as ns
    from orchestrator.utils.localization import ui_text
    error = OSError("disk gone")
    error_dialog.show_exception(None, error, lang=lang)
    error_dialog.show_error(None, "Saving failed.", lang=lang)
    error_dialog.show_error(None, lang=lang, **ns.error_report(error, lang).dialog_kwargs())
    titles = {box.windowTitle() for box in boxes[-3:]}
    assert titles == {ui_text("words.error.title", lang)} == {ns.error_report(error, lang).title}, titles
    assert ns.error_report(error, lang).details_label == ui_text("words.error.details", lang)


# --- empty states ---------------------------------------------------------------------------------------------------

def test_an_empty_state_has_one_sentence_and_one_button():
    from PySide6.QtWidgets import QTableWidget
    from orchestrator.gui.empty_state import EmptyState, EmptyStateStack
    calls = []
    empty = EmptyState("No boards yet.", "&Scan for a board...", lambda: calls.append("scan"))
    assert empty.sentence.text() == "No boards yet." and empty.button.text() == "&Scan for a board..."
    assert not empty.button.isHidden()
    empty.button.click()
    assert calls == ["scan"]
    empty.set_action(None, None)
    assert empty.button.isHidden()
    stack = EmptyStateStack(QTableWidget(), empty)
    stack.set_empty(True)
    assert stack.is_empty() and stack.currentWidget() is empty
    stack.set_empty(False)
    assert not stack.is_empty()


# --- the German form of address -------------------------------------------------------------------------------------

def test_the_chooser_and_the_dialog_follow_the_chosen_language(language_state):
    from orchestrator.gui.form_of_address import FormOfAddressChooser, LanguageAndFormDialog
    chooser = FormOfAddressChooser("sie", lang="de")
    assert chooser.radio_sie.isChecked() and chooser.form() == "sie"
    assert chooser.radio_du.text() == "du (persönlich, Standard)" and chooser.label.text() == "&Anrede auf Deutsch:"
    seen = []
    chooser.changed.connect(seen.append)
    chooser.radio_du.click()
    assert chooser.form() == "du" and seen[-1] == "du"
    dialog = LanguageAndFormDialog(language="en", form="du")
    assert dialog.windowTitle() == "Language and form of address"
    dialog.combo_language.setCurrentIndex(dialog.combo_language.findData("de"))
    assert dialog.windowTitle() == "Sprache und Anrede" and dialog.language() == "de"
    assert dialog.chooser.radio_sie.text() == "Sie (förmlich)"


def test_the_first_run_hook_asks_saves_and_applies(tmp_path, monkeypatch, language_state):
    from PySide6.QtWidgets import QDialog
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.gui import form_of_address

    def answer(dialog):
        dialog.combo_language.setCurrentIndex(dialog.combo_language.findData("de"))
        dialog.chooser.set_form("sie")
        return QDialog.DialogCode.Accepted

    config = ConfigManager(tmp_path / "cfg")
    monkeypatch.setattr(form_of_address, "_exec", lambda dialog: QDialog.DialogCode.Rejected)
    assert form_of_address.first_run_language_and_form(config) is None
    assert not (tmp_path / "cfg" / "config.yml").exists() and localization.form_of_address() == "du", \
        "Cancel changes nothing"
    monkeypatch.setattr(form_of_address, "_exec", answer)
    assert form_of_address.first_run_language_and_form(config) == ("de", "sie")
    saved = yaml.safe_load((tmp_path / "cfg" / "config.yml").read_text(encoding="utf-8"))
    assert saved["language"] == "de" and saved["form_of_address"] == "sie"
    assert localization.form_of_address() == "sie" and localization.current_language() == "de"
    assert "Sie wählen" in localization.ui_text("term.target")
    localization.set_form_of_address("du")
    assert form_of_address.apply_saved_form(ConfigManager(tmp_path / "cfg")) == "sie", "read back at start-up"
    assert config.set("form_of_address", "Ihr") is False, "only du or sie"


def test_the_chat_texts_follow_the_form_of_address(monkeypatch, language_state):
    """Review fix: the chat bubbles read the language table directly and so always said "du", whatever the person
    chose; they read it through the formal overlay like ui_text."""
    from orchestrator.gui.chat_panel import bubbles
    key = "chat.panel.heading"
    du = bubbles.text(key, "de")
    assert "deine" in du
    monkeypatch.setitem(localization.FORMAL_TEXTS, "de", dict(localization.FORMAL_TEXTS["de"]))
    localization.FORMAL_TEXTS["de"][key] = "Ditto und Ihre KI-Apps"
    assert bubbles.text(key, "de") == du, "du is the default"
    localization.set_form_of_address("sie")
    assert bubbles.text(key, "de") == "Ditto und Ihre KI-Apps"
    assert bubbles.text(key, "en") == localization.LocalizationManager.TRANSLATIONS["en"][key]


def test_file_settings_general_changes_the_form_of_address(tmp_path, language_state):
    from orchestrator.Core.config_manager import ConfigManager
    from orchestrator.gui.settings_window import SettingsDialog
    config = ConfigManager(tmp_path / "cfg")
    dialog = SettingsDialog(SimpleNamespace(config=config), lang="de")
    general = dialog.tabs.widget(0)
    assert general is not None
    assert dialog.tabs.tabText(0) == "Allgemein" and general.objectName() == "tab_settings_general"
    assert dialog.chooser_form.form() == "du"
    language = localization.current_language()
    dialog.chooser_form.radio_sie.click()
    assert config.get("form_of_address") == "sie" and localization.form_of_address() == "sie"
    saved = yaml.safe_load((tmp_path / "cfg" / "config.yml").read_text(encoding="utf-8"))
    assert saved["form_of_address"] == "sie"
    assert "language" not in saved and localization.current_language() == language, "the language stays"
    assert "die Sie ab jetzt öffnen" in dialog.lbl_general_result.text()
    items = [dialog.table_effective.item(r, 0) for r in range(dialog.table_effective.rowCount())]
    assert None not in items
    rows = [item.text() for item in items if item is not None]
    assert "form_of_address" in rows
    dialog.close()


# --- the first real places: the Builder ----------------------------------------------------------------------------

def test_the_builders_format_and_quantization_labels_explain_their_terms(booted_framework, opened):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    from orchestrator.gui.builder_tab import BuilderTab
    tab = BuilderTab(booted_framework)
    assert tab.lbl_format.property(explain.TERMS_PROPERTY) == ["model_format"]
    assert tab.lbl_quant.property(explain.TERMS_PROPERTY) == ["quantization"]
    assert tab.lbl_format.buddy() is tab.format_combo and tab.lbl_quant.buddy() is tab.quant_combo
    assert tab.lbl_quant.text() == "Quantization:", "technical terms stay English"
    tab.show()
    QApplication.sendEvent(tab.quant_combo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F1,
                                                      Qt.KeyboardModifier.NoModifier))
    card = explain.hover_controller().card
    assert card is not None and card.terms == ["quantization"] and opened == []
    explain.hover_controller().close_card()
    tab.close()
    tab.deleteLater()
