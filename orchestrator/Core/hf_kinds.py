#!/usr/bin/env python3
"""
The fixed values the framework gives a Hugging Face repository, as types.

One place for the gating mode, the licence class, whether a licence restricts use and whether the stored token can
read a repository, so the look-up (hf_hub, hf_lookup), the model archive and the
build tools' output agree, and a type checker reads every value as one of them (DESIGN round 140, step 4c). It
imports nothing but typing: a schema can name these types without loading the Hugging Face code.
"""

from typing import Literal

# The Hub's gating mode: false (downloads without conditions), auto (conditions accepted at once) or manual (the
# repository owner approves each request).
Gating = Literal["false", "auto", "manual"]
# The same, and "unknown" for a repository whose facts could not be read.
GatingFact = Literal["false", "auto", "manual", "unknown"]
# A licence on the allowlist (permissive), one known to restrict use (restrictive), anything else (unknown).
LicenceClass = Literal["permissive", "restrictive", "unknown"]
# Whether a licence restricts use: false only on the permissive allowlist, true for a known restrictive one.
Restrictive = Literal["true", "false", "unknown"]
# Whether the token stored in the framework can read a repository (not_needed: an ungated public one).
TokenAccess = Literal["yes", "no", "no_token", "not_needed"]

__all__ = ["Gating", "GatingFact", "LicenceClass", "Restrictive", "TokenAccess"]
