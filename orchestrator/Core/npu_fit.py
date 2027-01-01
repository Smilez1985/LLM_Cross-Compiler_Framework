"""Whether the model of a package runs on a board: the board's hardware probe decides (DESIGN round 175).

What a model runs on follows from its kind and the board's chip:

- a language model as GGUF runs on the CPU of every board (llama.cpp, built for the CPU features the probe found);
- a language model as RKLLM runs on the NPU, on the chips RKLLM supports only (RK3588, RK3576, RK3562, RV1126B);
- a vision or audio model as RKNN runs on the NPU of every Rockchip chip the target knows, the RK3566 and RK3568 too.

So a language model for an RK3566 or RK3568 is a GGUF model on the CPU, whatever its NPU can do for vision. The verdict
on format and chip is the build's own (Core/build_formats.py format_refusal), the one on the runtime's line is
Core/rkllm_models.py's; this module asks both for a finished package, with the stored probe before the board is
contacted and with a probe taken over the deploy's own connection before anything is uploaded.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import IO, Any, Optional, Union

from orchestrator.Core.build_formats import NPU_FORMATS, format_refusal
from orchestrator.Core.rkllm_models import RUNTIME_KEY, NotRkllm, RkllmModel, package_model, runtime_refusal
from orchestrator.utils.said import said_of

Package = Union[Path, IO[bytes]]


def package_format(package: Package) -> str:
    """The NPU format of the model at the package's top level ("rkllm", "rknn"); "" for a package without one or one
    that cannot be read (its deploy says that on its own)."""
    try:
        with zipfile.ZipFile(package) as zf:
            suffixes = {n.rsplit(".", 1)[-1].lower() for n in zf.namelist() if "/" not in n and "." in n}
    except (OSError, ValueError, zipfile.BadZipFile):
        return ""
    return next((fmt for fmt in NPU_FORMATS if fmt in suffixes), "")


def model_refusal(fmt: str, model: Optional[RkllmModel], profile: Any) -> Optional[str]:
    """Why a model of this format may not go to the board with this probe, or None."""
    return format_refusal(fmt, profile=profile) or (
        runtime_refusal(model, profile.get(RUNTIME_KEY)) if model is not None else None)


def package_refusal(package: Package, profile: Any) -> Optional[str]:
    """model_refusal for the model in a package; also why a file that ends in .rkllm is no model."""
    fmt = package_format(package)
    if not fmt:
        return None
    try:
        model = package_model(package)
    except NotRkllm as e:
        return said_of(e)
    return model_refusal(fmt, model, profile) if profile is not None else None


def board_profile(state_dir: Any, host: str, port: int = 22) -> Any:
    """The stored probe of the board at this address (`state_dir`: the per-user folder), or None."""
    if not state_dir:
        return None
    from orchestrator.runtime.device.devices import stored_profile
    return stored_profile(Path(state_dir), host, port)


def stored_refusal(package: Package, state_dir: Any, host: str, port: int = 22) -> Optional[str]:
    """package_refusal with the stored probe of the board at this address; a board without one is not refused."""
    return package_refusal(package, board_profile(state_dir, host, port)) if package_format(package) else None


__all__ = ["board_profile", "model_refusal", "package_format", "package_refusal", "stored_refusal"]
