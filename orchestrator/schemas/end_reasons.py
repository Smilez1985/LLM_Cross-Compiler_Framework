#!/usr/bin/env python3
"""
How a build ended, as a type.

One place for the end reasons, so the build's own rule (Core/build_end.py, which also documents each reason), its
record, its status (schemas/build.py) and a build job (schemas/jobs.py) name exactly the same values (DESIGN round
140). It imports nothing but typing, so it stays in the bottom layer the schemas belong to.
"""

from typing import Literal

EndReason = Literal["done", "failed", "cancelled", "soft_cap", "idle"]

__all__ = ["EndReason"]
