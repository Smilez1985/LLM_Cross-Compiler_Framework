"""
The line of this computer's largest model per format in the module wizard's form (gui/format_form.capacity_text) and
the wizard's check of it off the GUI thread (ModuleWizard.refresh_capacity, BuildService.largest_model); the numbers
themselves are tests/test_format_capacity.py's.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from orchestrator.Core.build_resources import LARGEST_MODEL, LargestModel  # noqa: E402
from test_gui_build import wizard  # noqa: E402,F401


def test_the_line_says_how_large_and_what_sets_it(qapp):
    from orchestrator.gui.format_form import capacity_text
    model = LargestModel(disk=900 * 10 ** 9, memory=int(7.74e9))
    assert capacity_text(model, "en") == ("This computer can make this format from models up to about 7.7 billion "
                                          "parameters (set by the memory for the conversion). Before a build the "
                                          "exact model is checked again.")
    assert "7,7 Milliarden" in capacity_text(model, "de") and "Arbeitsspeicher" in capacity_text(model, "de")
    assert "about 12 billion" in capacity_text(LargestModel(disk=10 ** 12, memory=int(11.7e9)), "en")
    assert "unknown" in capacity_text(LargestModel(hardware_known=False), "en")
    assert "checking" in capacity_text(None, "en")
    assert "cannot make this format: the graphics memory" in capacity_text(
        LargestModel(disk=10 ** 12, memory=10 ** 11, gpu=0), "en")
    assert "every size" in capacity_text(LargestModel(disk=LARGEST_MODEL, memory=LARGEST_MODEL), "en")
    layer = capacity_text(LargestModel(disk=10 ** 12, memory=10 ** 10, layer=True, quantize_on="gpu"), "en")
    assert "follows the model's layer size" in layer


def test_the_wizard_shows_it_per_format_off_the_gui_thread(wizard, qapp):  # noqa: F811
    import threading
    import time
    asked = []

    def largest_for(values):
        asked.append((values["id"], threading.current_thread() is threading.main_thread()))
        return LargestModel(disk=10 ** 12, memory=int(7e9))
    wizard.framework_manager = SimpleNamespace(build_service=SimpleNamespace(largest_model=largest_for))
    wizard.formats_edit.setPlainText("- id: rkllm\n  label: RKLLM\n")
    assert wizard._capacity_timer.isActive()   # the typed change waits for its pause
    assert wizard.refresh_capacity() is True
    assert not wizard._capacity_timer.isActive()   # the direct check answers it: no second check of the same text
    tab = wizard.formats_form.tabs.widget(0)
    assert "checking" in tab.capacity.text() and tab.capacity.isVisibleTo(wizard.formats_form)
    deadline = time.monotonic() + 10
    while "7.0 billion" not in tab.capacity.text() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert "7.0 billion" in tab.capacity.text() and asked == [("rkllm", False)]
    wizard.framework_manager = None
    assert wizard.refresh_capacity() is False and not tab.capacity.isVisibleTo(wizard.formats_form)


def test_unknown_says_why_and_offers_the_probe_only_on_yes(wizard, qapp, monkeypatch):  # noqa: F811
    import time
    from orchestrator.gui import plain
    answers = ["no", "yes"]
    asked = []

    def box(parent, kind, title, text, **kw):
        asked.append(text)
        return wizard_box_answer(answers.pop(0))
    monkeypatch.setattr(plain, "plain_box", box)
    probed = []
    state = {"known": False}

    def largest_for(values):
        if state["known"]:
            return LargestModel(disk=10 ** 12, memory=int(5e9))
        return LargestModel(hardware_known=False, problem="nvidia-smi timed out")

    def probe_again():
        probed.append(True)
        state["known"] = True
    wizard.framework_manager = SimpleNamespace(build_service=SimpleNamespace(largest_model=largest_for,
                                                                             probe_host_again=probe_again))
    wizard.formats_edit.setPlainText("- id: rkllm\n  label: RKLLM\n")
    tab = wizard.formats_form.tabs.widget(0)
    wizard.on_capacity({"rkllm": largest_for({})})
    assert "unknown" in tab.capacity.text() and "nvidia-smi timed out" in tab.capacity.text()
    assert tab.btn_probe.isVisibleTo(wizard.formats_form)
    emitted = []
    wizard.formats_form.probeRequested.connect(lambda: emitted.append(True))
    tab.btn_probe.click()
    assert emitted and asked and "Nothing is installed or changed" in asked[0]
    assert probed == [], "No (the default) runs nothing"
    assert wizard.probe_this_computer() is True
    deadline = time.monotonic() + 10
    while "5.0 billion" not in tab.capacity.text() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert probed == [True] and "5.0 billion" in tab.capacity.text()
    assert not tab.btn_probe.isVisibleTo(wizard.formats_form)


def wizard_box_answer(word):
    from PySide6.QtWidgets import QMessageBox
    return QMessageBox.StandardButton.Yes if word == "yes" else QMessageBox.StandardButton.No
