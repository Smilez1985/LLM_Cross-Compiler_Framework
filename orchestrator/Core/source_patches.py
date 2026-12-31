#!/usr/bin/env python3
"""
A hardware module's own changes of llama.cpp: patch files in modules/patches/ (DESIGN, Ditto, the row "Ditto's archive
keeps the origin of every source", part 5; decision round 138, step 3e).

A patch is a unified diff against the llama.cpp version llmcf builds. It is in the module's folder, so it is part of
the module's digest, of its build image (COPY modules/) and of a shared module. The target stage applies the patches in
the order of their names to a copy of the image's source in the build's work folder, and builds the board's llama-cli
and llama-server from that copy; the image's own source and tools stay as they are, so conversion and quantization run
unpatched. A patch that does not fit stops the build, and the module needs rework like after any failed stage.

`problems` are the checks of a patch without the source: its name and size, that it is a readable diff of text files
with relative paths below llama.cpp's folder, no link or submodule, and nothing in a CMake file that would switch a
download or a subprocess back on (the rule of every llama.cpp build of the framework). Reads and writes nothing.
"""

import re
from pathlib import PurePath, PurePosixPath
from typing import List

from orchestrator.utils import unified_diff
from orchestrator.utils.said import said_of, say

FOLDER = "modules/patches"
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\.patch")
MAX_BYTES = 512 * 1024
MAX_PATCHES = 20

# A link or a submodule: git would write something that is no text file of the source.
_MODE = re.compile(r"^(?:(?:new file|deleted file|new|old) mode|index \S+) (?:120000|160000)\s*$", re.MULTILINE)
_BINARY = re.compile(r"^(?:GIT binary patch|Binary files .* differ)\s*$", re.MULTILINE)
_CMAKE_FETCH = re.compile(r"\b(?:FetchContent_\w+|ExternalProject_\w+|file\s*\(\s*DOWNLOAD)\b", re.IGNORECASE)


def is_patch(rel: str) -> bool:
    """Whether a file of a target folder is a patch of this kind: directly in modules/patches/, with a valid name."""
    folder, _, name = str(rel).replace("\\", "/").rpartition("/")
    return folder == FOLDER and NAME.fullmatch(name) is not None


def rel_of(name: str) -> str:
    """The place of a patch in the target folder by its file name; ValueError for a name a patch cannot have."""
    if NAME.fullmatch(str(name)) is None:
        raise ValueError(say("module.patch.name", name=str(name)[:80]))
    return f"{FOLDER}/{name}"


def patch_name(path: PurePath) -> str:
    """The name a file of the person's gets as a patch of the module: lower case, other characters as '-', ending in
    .patch."""
    stem = re.sub(r"[^a-z0-9._-]+", "-", path.name.lower())
    stem = re.sub(r"\.(?:patch|diff|txt)$", "", stem).strip("-._")
    return f"{stem[:57].rstrip('-._')}.patch"


def _safe(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return bool(parts) and not path.startswith("/") and "\\" not in path and ".." not in parts \
        and ".git" not in parts and ":" not in parts[0]


def _is_cmake(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    return name == "cmakelists.txt" or name.endswith((".cmake", ".cmake.in"))


def problems(rel: str, text: str) -> List[str]:
    """Why the patch file `rel` with `text` cannot be in a module (empty: nothing)."""
    from orchestrator.runtime.build.recipe import refused_option
    if not is_patch(rel):
        return [say("module.patch.name", name=rel)]
    if len(text.encode("utf-8")) > MAX_BYTES:
        return [say("module.patch.large", file=rel, size=MAX_BYTES // 1024)]
    if _BINARY.search(text) or _MODE.search(text):
        return [say("module.patch.text_only", file=rel)]
    try:
        files = unified_diff.parse(text)
    except ValueError as e:
        return [say("module.patch.unreadable", file=rel, why=said_of(e))]
    if not files or not all(hunks for _old, _new, hunks in files):
        return [say("module.patch.no_diff", file=rel)]
    found: List[str] = []
    for old, new, hunks in files:
        for path in (old, new):
            if path != unified_diff.DEV_NULL and not _safe(path):
                found.append(say("module.patch.path", file=rel, path=path[:120]))
        if not _is_cmake(new):
            continue
        for line in (x[1:].strip() for _start, body in hunks for x in body if x.startswith("+")):
            option = re.match(r"(?:set|option)\s*\(\s*(\w+)\s+(?:\"[^\"]*\"\s+)?\"?([^\s\")]+)", line, re.IGNORECASE)
            if _CMAKE_FETCH.search(line) or (option and refused_option(option.group(1), option.group(2))):
                found.append(say("module.patch.fetches", file=rel, path=new, line=line[:120]))
    return found


__all__ = ["FOLDER", "MAX_BYTES", "MAX_PATCHES", "is_patch", "patch_name", "problems", "rel_of"]
