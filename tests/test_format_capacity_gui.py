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
    assert wizard.refresh_capacity() is True
    tab = wizard.formats_form.tabs.widget(0)
    assert "checking" in tab.capacity.text() and tab.capacity.isVisibleTo(wizard.formats_form)
    deadline = time.monotonic() + 10
    while "7.0 billion" not in tab.capacity.text() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert "7.0 billion" in tab.capacity.text() and asked == [("rkllm", False)]
    wizard.framework_manager = None
    assert wizard.refresh_capacity() is False and not tab.capacity.isVisibleTo(wizard.formats_form)
