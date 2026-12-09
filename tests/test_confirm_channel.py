"""The mark of the channel a confirm callback asks through (orchestrator/tools/confirm_channel.py)."""

import subprocess
import sys

from conftest import REPO_ROOT
from orchestrator.tools.confirm_channel import FRAMEWORK, asks_through, channel_of


def test_the_mark_keeps_the_callback_and_names_its_channel():
    def confirm(spec, inp):
        return True
    marked = asks_through("elicitation")(confirm)
    assert marked is confirm and marked(None, None) is True
    assert channel_of(marked) == "elicitation"


def test_a_callback_without_a_mark_is_the_framework_s_and_no_callback_has_no_channel():
    assert channel_of(lambda spec, inp: True) == FRAMEWORK == "framework"
    assert channel_of(None) == ""


def test_a_method_marked_in_its_class_keeps_the_mark_on_every_instance():
    class Window:
        @asks_through("framework-gui")
        def confirm(self, spec, inp):
            return False
    assert channel_of(Window().confirm) == "framework-gui"


def test_the_framework_s_callbacks_carry_their_channels():
    from orchestrator import cli
    assert channel_of(cli._ditto_confirm) == "framework-cli"


def test_the_module_loads_nothing_heavy():
    """The CLI marks its callback when it loads; the mark must not pull in the registry or pydantic."""
    code = ("import sys; import orchestrator.tools.confirm_channel; "
            "print(sorted(m for m in sys.modules if m.startswith(('pydantic', 'orchestrator.tools.registry'))))")
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
