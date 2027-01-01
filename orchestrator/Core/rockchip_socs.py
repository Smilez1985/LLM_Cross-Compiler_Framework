"""Which Rockchip chips run which of Rockchip's NPU model formats (checked at the sources, docs/recherche).

RKLLM (language models: RKLLM-Toolkit and the runtime librkllmrt) and RKNN (vision and audio models: RKNN-Toolkit2 and
the runtime librknnrt) are two separate products with their own lists of chips. RKNN runs on every chip the Rockchip
target knows; RKLLM only on the ones below. A leaf module: every layer may ask it.
"""

import re

# The SoCs RKLLM-Toolkit converts for (the README's "Support Platform", the same in 1.3.1 and 2.0.0)
RKLLM_SOCS = ("rk3588", "rk3576", "rk3562", "rv1126b")
# Chips with a number of their own that are one of these (targets/Rockchip/target.yml, variants: a test compares them)
RKLLM_SAME_CHIP = {"rk3582": "rk3588"}


def rkllm_soc(soc: str) -> bool:
    """Whether RKLLM runs on this chip: one of RKLLM_SOCS, a variant with a letter behind the number (rk3588s, rk3588s2,
    rv1126bp) or one of RKLLM_SAME_CHIP. The RK3566 and RK3568 are not among them: their NPU runs RKNN models only, and
    a language model runs on their CPU."""
    name = str(soc or "").strip().lower()
    name = RKLLM_SAME_CHIP.get(name, name)
    return any(re.fullmatch(f"{known}(?:[a-z][a-z0-9]?)?", name) for known in RKLLM_SOCS)


__all__ = ["RKLLM_SAME_CHIP", "RKLLM_SOCS", "rkllm_soc"]
