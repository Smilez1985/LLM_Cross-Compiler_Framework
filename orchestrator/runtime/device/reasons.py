#!/usr/bin/env python3
"""
The old import path of the SSH reason codes (N6): they live in orchestrator/remote/reasons.py now. This name is that
module itself (not a copy of its names), so `from orchestrator.runtime.device import reasons`, the patches tests make
on it (reasons.check_port) and every caller of orchestrator.remote.reasons reach the same functions. The framework's
own code imports orchestrator.remote.reasons; this path stays for callers outside it.

A type checker does not follow the swap in sys.modules: for it the names come from the moved module under
TYPE_CHECKING, which never runs (the module stays that one object at run time).
"""

import sys
from typing import TYPE_CHECKING

from orchestrator.remote import reasons as _reasons

if TYPE_CHECKING:
    from orchestrator.remote.reasons import *  # noqa: F401,F403

sys.modules[__name__] = _reasons
