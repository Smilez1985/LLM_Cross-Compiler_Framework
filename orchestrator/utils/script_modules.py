#!/usr/bin/env python3
"""
The standard-library programs of scripts/ that the framework also uses as modules.

The preload scripts carry these programs to a board or into a build image, so they stay plain files of scripts/ and are
not a package of the framework. Each one is loaded once by its path, whoever asks for it first (Core/build_preload.py,
runtime/device/board_packages.py), so every caller works with the same module object.
"""

import importlib.util
import threading
from pathlib import Path
from types import ModuleType
from typing import Dict

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
_LOADED: Dict[str, ModuleType] = {}
_LOCK = threading.Lock()


def script_module(name: str) -> ModuleType:
    """scripts/<name>.py of this installation, loaded once (ImportError when the file cannot be loaded as a module)."""
    with _LOCK:
        module = _LOADED.get(name)
        if module is None:
            path = SCRIPTS / f"{name}.py"
            spec = importlib.util.spec_from_file_location(f"llmcf_{name}", path)
            if spec is None or spec.loader is None:
                raise ImportError(f"{path} cannot be loaded as a module")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _LOADED[name] = module
        return module


__all__ = ["SCRIPTS", "script_module"]
