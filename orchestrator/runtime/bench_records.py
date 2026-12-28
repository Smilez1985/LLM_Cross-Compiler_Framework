#!/usr/bin/env python3
"""
The benchmark results of this computer in the person's state folder: benchmarks/runs/<run_id>.json and the append-only
benchmarks/index.jsonl (what a result holds: bench.py). They are used until the person's records moved into the store
service (store_service/records_switch.py). A module of its own, so whoever only reads results imports no runtime.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.utils.atomic import write_private


class OwnBenchmarks:
    """The results in the person's state folder (module text)."""

    def __init__(self, state_dir: Path):
        self.root = Path(state_dir) / "benchmarks"

    def keep(self, data: Dict[str, Any], *, source: str = "computer") -> bool:
        """Keeps one result (a BenchRun's fields). One measured on a board (`source`: board) is kept with the builds of
        its model only (runtime/device/tested.py)."""
        if source != "computer":
            return False
        runs = self.root / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        write_private(runs / f"{data['run_id']}.json", json.dumps(data, indent=2, sort_keys=True) + "\n")
        # the model's label too: the Models tab finds the newest run of a download by it (Core/model_library.py)
        line = {k: data[k] for k in ("run_id", "kind", "model", "sha256", "build_id", "where", "prompt_ts", "gen_ts",
                                     "at")}
        with open(self.root / "index.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")
        return True

    def run_record(self, run_id: str) -> Optional[Dict[str, Any]]:
        """The kept record of one run (runs/<run_id>.json, with llama-bench's rows in `records`), None when there is
        none or it cannot be read."""
        if not re.fullmatch(r"bench_[0-9a-f]{12}", str(run_id or "")):
            return None
        try:
            data = json.loads((self.root / "runs" / f"{run_id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def latest(self, limit: int = 5) -> List[Dict[str, Any]]:
        """The newest runs from the index (for status displays)."""
        try:
            lines = (self.root / "index.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out = []
        for text in reversed(lines[-200:]):
            try:
                row = json.loads(text)
            except ValueError:
                continue
            if isinstance(row, dict):
                out.append(row)
            if len(out) >= limit:
                break
        return out


__all__ = ["OwnBenchmarks"]
