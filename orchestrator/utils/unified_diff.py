#!/usr/bin/env python3
"""
Unified diffs, read and applied in memory: the one parser and hunk applier of the framework (the edit step of a hardware
module, Core/module_edit.py, and the upstream pull request, Core/github_pull_request.py; DESIGN round 135).

`parse` returns each file's old and new name (without the `a/` and `b/` prefixes; `/dev/null` for an added or deleted
file) and its hunks; `apply_hunks` applies the hunks of one file to its text, all or nothing: a hunk whose context is
not at its line is looked for once more in the whole text and taken only where it fits exactly once, else ValueError.
`make` writes
the diff between two texts. Nothing here reads or writes a file.
"""

import difflib
import re
from typing import Iterable, List, Tuple

from orchestrator.utils.said import say

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
DEV_NULL = "/dev/null"

Hunk = Tuple[int, List[str]]                      # (old start, the hunk's lines with their tag)
FilePatch = Tuple[str, str, List[Hunk]]           # (old name, new name, hunks)


def strip_prefix(name: str) -> str:
    """A file name of a `---` or `+++` line without its time stamp and its `a/` or `b/` prefix."""
    name = name.split("\t", 1)[0].strip()
    if name == DEV_NULL:
        return name
    return name[2:] if name[:2] in ("a/", "b/") else name


def parse(text: str) -> List[FilePatch]:
    """[(old name, new name, [(old start, [hunk lines])])] of a unified diff."""
    patches: List[FilePatch] = []
    lines = str(text).splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            old, new = strip_prefix(line[4:]), strip_prefix(lines[i + 1][4:])
            hunks: List[Hunk] = []
            i += 2
            while i < len(lines) and lines[i].startswith("@@"):
                m = HUNK.match(lines[i])
                if not m:
                    raise ValueError(say("github.hunk.header", line=lines[i].strip()[:80]))
                old_count = int(m.group(2)) if m.group(2) is not None else 1
                new_count = int(m.group(4)) if m.group(4) is not None else 1
                body: List[str] = []
                i += 1
                seen_old = seen_new = 0
                while i < len(lines) and (seen_old < old_count or seen_new < new_count or
                                          lines[i].startswith("\\")):
                    current = lines[i]
                    if current.startswith("\\"):
                        if body:   # "\ No newline at end of file": the line before has no line end
                            body[-1] = body[-1].rstrip("\n").rstrip("\r")
                        i += 1
                        continue
                    tag = current[:1]
                    if tag not in (" ", "-", "+") and current.strip() == "":
                        current, tag = " " + current, " "   # an empty context line some tools write without a space
                    if tag not in (" ", "-", "+"):
                        raise ValueError(say("github.hunk.short", line=m.group(1), file=old))
                    seen_old += tag in (" ", "-")
                    seen_new += tag in (" ", "+")
                    body.append(current)
                    i += 1
                hunks.append((int(m.group(1)), body))
            patches.append((old, new, hunks))
            continue
        i += 1
    return patches


def apply_hunks(rel: str, text: str, hunks: Iterable[Hunk]) -> str:
    """The text with the hunks applied; ValueError naming `rel` when a hunk does not match."""
    lines = text.splitlines(keepends=True)
    offset = 0
    for start, body in hunks:
        old = [b[1:] for b in body if b[:1] in (" ", "-")]
        new = [b[1:] for b in body if b[:1] in (" ", "+")]
        at = max(start - 1, 0) + offset if old else start + offset
        if lines[at:at + len(old)] != old:
            found = [k for k in range(len(lines) - len(old) + 1) if lines[k:k + len(old)] == old] if old else []
            if len(found) != 1:
                raise ValueError(say("github.hunk.no_match", file=rel, line=start))
            at = found[0]
        lines[at:at + len(old)] = new
        offset += len(new) - len(old)
    return "".join(lines)


def make(before: str, after: str, old: str, new: str) -> str:
    """The unified diff from `before` to `after`; `old` and `new` are the names on its `---` and `+++` lines."""
    lines = difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True), old, new)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in lines)


__all__ = ["DEV_NULL", "FilePatch", "HUNK", "Hunk", "apply_hunks", "make", "parse", "strip_prefix"]
