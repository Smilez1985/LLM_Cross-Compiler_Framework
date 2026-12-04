#!/usr/bin/env python3
"""Validate configs/project_sources.yml (the source catalogue): its YAML, its top-level keys, the docs_workflow link of
every entry with an address, and the model suggestions (sections models and tiny_models, read by the Builder, the CLI
and the MCP resource lcf://models/suggestions: orchestrator/Core/doc_sources.model_problems). Without PATH it also
checks configs/tool_sets.yml, the framework's tool sets for MCP clients (every tool a tool of the catalogue, every
window a framework window, compact at most MAX_LISTED_TOOLS; DESIGN round 137). Exit code 1 on an error.

    python scripts/validate_ssot.py [PATH]
"""

import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT = REPO_ROOT / "configs" / "project_sources.yml"
REQUIRED_KEYS = ['metadata', 'build_tools', 'inference_backends', 'hardware_targets']


def check_docs(d, path=""):
    """Entries with an address but no docs_workflow link (warnings)."""
    issues = []
    for k, v in d.items():
        current_path = f"{path}.{k}" if path else k
        if isinstance(v, dict):
            if 'repo_url' in v or 'url' in v:
                if 'docs_workflow' not in v:
                    issues.append(f"Missing docs_workflow: {current_path}")
            issues.extend(check_docs(v, current_path))
    return issues


def validate_ssot(path: Path = DEFAULT) -> int:
    """Checks the catalogue at `path`; returns the exit code (0 valid, 1 an error)."""
    sys.path.insert(0, str(REPO_ROOT))
    from orchestrator.Core.doc_sources import model_problems

    if not path.exists():
        print(f"ERROR: {path.name} not found")
        return 1
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        print(f"ERROR: YAML syntax error: {e}")
        return 1
    if not isinstance(data, dict):
        print("ERROR: the catalogue is not a mapping")
        return 1
    print("YAML syntax valid")

    missing = [k for k in REQUIRED_KEYS if k not in data]
    if missing:
        print(f"ERROR: missing required keys: {missing}")
        return 1
    print("All required keys present")

    issues = check_docs(data)
    if issues:
        print("Warnings:")
        for issue in issues:
            print(f"   - {issue}")
    else:
        print("All entries have docs_workflow")

    problems = model_problems(data)
    if problems:
        print("ERROR: the model suggestions are not valid:")
        for problem in problems:
            print(f"   - {problem}")
        return 1
    count = sum(len(data.get(s) or {}) for s in ("tiny_models", "models"))
    print(f"Model suggestions valid ({count} entries)")

    print(f"\n{path.name} is valid")
    print("\nStats:")
    print(f"  - Inference backends: {len(data.get('inference_backends', {}))}")
    print(f"  - Hardware targets: {len(data.get('hardware_targets', {}))}")
    return 0


def validate_tool_sets(path: Path = REPO_ROOT / "configs" / "tool_sets.yml") -> int:
    """Checks the framework's tool sets; returns the exit code (0 valid, 1 an error)."""
    sys.path.insert(0, str(REPO_ROOT))
    from orchestrator.tools.framework_tools import MAX_LISTED_TOOLS
    from orchestrator.tools.tool_sets import COMPACT_SET, DEFAULT_SET, ToolSetError, load_builtin
    try:
        sets = load_builtin(path)
    except (OSError, ToolSetError, yaml.YAMLError) as e:
        print(f"ERROR: {path.name}: {e}")
        return 1
    problems = [f"the set {name} is missing" for name in (DEFAULT_SET, COMPACT_SET) if name not in sets]
    compact = sets.get(COMPACT_SET)
    if compact is not None and (compact.tools is None or len(compact.tools) > MAX_LISTED_TOOLS):
        problems.append(f"{COMPACT_SET} holds more than {MAX_LISTED_TOOLS} tools")
    if problems:
        print(f"ERROR: {path.name}: " + "; ".join(problems))
        return 1
    print(f"{path.name} is valid ({len(sets)} tool sets)")
    return 0


if __name__ == '__main__':
    if len(sys.argv) > 1:
        sys.exit(validate_ssot(Path(sys.argv[1])))
    sys.exit(validate_ssot(DEFAULT) or validate_tool_sets())
