#!/usr/bin/env python3
"""
The Markdown form of Ditto's archive's export (DESIGN, Ditto's archive, the export; maintainer, round 145, item 5).

The export writes the archive's entries as Markdown, one file per topic, readable in any editor or in Obsidian. A topic
is the part of an entry's key before its last slash, ``kind:subject`` (for example ``target:rk3588`` or
``failure:rk3588``); its file is ``<kind>/<subject>.md`` in the export's folder, and ``index.md`` links every topic.
Each entry of a topic is one section: its sentence, status, ground, value, the manufacturer whose own page states it,
the evidence with each source's origin, the other values of its key kept apart, and its id.

The archive stays the one store: the export is a copy for reading, written into a new folder inside the folder the
person chooses (``ditto-archive-<UTC time>``, never over an earlier export), first under a ``.part`` name and renamed
when every file is written. Copies kept for undoing a replacement are not exported (they are the archive's undo state);
the index says how many were left out. Only what the archive holds is written: it never holds a private page or the
person's own talk, so neither can reach the export.
"""

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, Union

from orchestrator.Core.archive_origins import origin_words
from orchestrator.Core.archive_variants import lines as variant_lines
from orchestrator.schemas.archive import ArchiveEntry, CompetingClaim
from orchestrator.utils.atomic import remove_tree
from orchestrator.utils.said import say

PREFIX = "ditto-archive-"
PART = ".part"
INDEX = "index.md"
# file names Windows refuses whatever their extension (an export may be copied to a USB stick or a share)
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_SPACES = re.compile(r"\s+")
# Markdown that would turn a stored sentence into a link, an HTML tag or a table cell; a line start that would make it
# a heading, a quote or a list
_INLINE = re.compile(r"([\\<>\[\]|])")
_BLOCK_START = re.compile(r"^(#|>|[-+*](?=\s)|\d+[.)](?=\s)|=+$|-+$)")


@dataclass(frozen=True)
class MarkdownExport:
    """What one export wrote: its folder, the topics (one file each), the entries and the copies left out."""
    folder: Path
    topics: int
    entries: int
    copies_left_out: int


def topic_of(key: str) -> Tuple[str, str]:
    """The topic of an entry's key as (kind, subject): ``target:rk3588/npu_tops`` is ("target", "rk3588")."""
    kind, _, rest = key.partition(":")
    return kind, rest.split("/", 1)[0]


def topic_path(kind: str, subject: str) -> str:
    """The topic's file inside the export, relative and with forward slashes: ``<kind>/<subject>.md``."""
    reserved = subject.split(".", 1)[0].lower() in _RESERVED or subject.endswith(".")
    stem = f"{subject}_" if reserved else subject
    return f"{kind}/{stem}.md"


def plain(text: object) -> str:
    """A stored text as one line of Markdown that shows exactly that text: no link, tag, table or heading of its own."""
    line = _INLINE.sub(r"\\\1", _SPACES.sub(" ", str(text or "")).strip())
    return "\\" + line if _BLOCK_START.match(line) else line


def _evidence(item: str, holder: Union[ArchiveEntry, CompetingClaim]) -> str:
    origin = origin_words(holder.origins.get(item, ""), holder.states.get(item, ""), holder.unchecked.get(item, ""))
    # an address is a public https address without <, >, quotes or spaces (schemas/archive.valid_evidence)
    shown = f"<{item}>" if item.startswith("https://") else f"`{item}`"
    return f"- {origin}: {shown}"


def _section(entry: ArchiveEntry) -> List[str]:
    prop = entry.key.split("/", 1)[1] if "/" in entry.key else entry.key
    status = entry.status + (f", by {entry.confirmed_by}" if entry.confirmed_by else "")
    lines = [f"## {plain(prop)}", "", plain(entry.text), "",
             f"- Key: `{entry.key}`",
             f"- Status: {status}",
             f"- Ground: {entry.ground}; {entry.independent_sources} independent source(s)"]
    if entry.value is not None:
        lines.append(f"- Value ({entry.value_type or 'text'}): {plain(entry.value)}")
    if entry.manufacturer:
        lines.append(f"- The value is the manufacturer's own: {plain(entry.manufacturer)}")
    lines.append(f"- Created {entry.created or '-'}; updated {entry.updated or '-'}")
    lines.append(f"- Id: `{entry.id}`")
    if entry.evidence:
        lines += ["", "Evidence:", ""] + [_evidence(item, entry) for item in entry.evidence]
    for claim in entry.competing:
        status = claim.status + (f" by {claim.confirmed_by}" if claim.confirmed_by else "")
        lines += ["", f"Variant, kept apart: {plain(claim.value)} ({claim.independent_sources} independent "
                      f"source(s), {status}): {plain(claim.text)}", ""]
        lines += [f"- {plain(line)}" for line in variant_lines(claim)]
        lines += [_evidence(item, claim) for item in claim.evidence]
    return lines + [""]


def topic_file(kind: str, subject: str, entries: List[ArchiveEntry], stamp: str) -> str:
    """The Markdown of one topic: properties for Obsidian (front matter), a heading and one section per entry."""
    confirmed = sum(1 for e in entries if e.status == "confirmed")
    head = ["---", f'topic: "{kind}:{subject}"', f"kind: {kind}", f'subject: "{subject}"', f"entries: {len(entries)}",
            f"confirmed: {confirmed}", f"exported: {stamp}", "---", "", f"# {plain(f'{kind}:{subject}')}", "",
            f"[All topics](../{INDEX})", ""]
    body: List[str] = []
    for entry in sorted(entries, key=lambda e: e.key):
        body += _section(entry)
    return "\n".join(head + body)


def index_file(topics: Dict[Tuple[str, str], List[ArchiveEntry]], stamp: str, copies: int,
               overview: Optional[Dict[str, object]] = None) -> str:
    """The Markdown of the index: what the export holds and one link per topic, grouped by kind."""
    total = sum(len(v) for v in topics.values())
    lines = ["---", f"exported: {stamp}", f"topics: {len(topics)}", f"entries: {total}", "---", "",
             "# Ditto's archive", "",
             f"Exported {stamp}: {total} entr{'y' if total == 1 else 'ies'} in {len(topics)} "
             f"topic{'' if len(topics) == 1 else 's'}, one file per topic. This is a copy for reading; the archive "
             "itself is unchanged."]
    if overview:
        lines.append(f"Level {overview.get('level')}: Ditto confirms an entry by itself with {overview.get('needed')} "
                     "independent sources (different domains); the person confirms at will.")
    if copies:
        lines.append(f"{copies} cop{'y' if copies == 1 else 'ies'} kept for undoing a replacement "
                     f"{'is' if copies == 1 else 'are'} not in the export.")
    kinds: Dict[str, List[str]] = {}
    for kind, subject in sorted(topics):
        count = len(topics[(kind, subject)])
        kinds.setdefault(kind, []).append(f"- [{plain(subject)}]({topic_path(kind, subject)}) ({count})")
    for kind, links in kinds.items():
        lines += ["", f"## {plain(kind)}", ""] + links
    return "\n".join(lines) + "\n"


def _new_folder(destination: Path, stamp: str) -> Path:
    base = PREFIX + stamp.replace(":", "").replace("-", "")
    name, n = base, 1
    while os.path.lexists(destination / name) or os.path.lexists(destination / (name + PART)):
        n += 1
        name = f"{base}-{n}"
    return destination / name


def write_markdown(entries: Iterable[ArchiveEntry], destination: Path, *,
                   overview: Optional[Dict[str, object]] = None, now: Optional[datetime] = None) -> MarkdownExport:
    """Writes the archive's `entries` (copies are left out) as Markdown into a new folder inside `destination`, an
    existing folder. ValueError when `destination` is not a folder; OSError when the disk refuses (the unfinished
    `.part` folder is removed again, nothing else is touched)."""
    destination = Path(destination)
    if not destination.is_dir():
        raise ValueError(say("kb.no_folder", folder=destination))
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    stamp = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    everything = list(entries)
    kept = [e for e in everything if e.kind == "entry"]
    topics: Dict[Tuple[str, str], List[ArchiveEntry]] = {}
    for entry in kept:
        topics.setdefault(topic_of(entry.key), []).append(entry)
    final = _new_folder(destination, stamp)
    part = final.with_name(final.name + PART)
    try:
        part.mkdir()
        for (kind, subject), members in topics.items():
            path = part / topic_path(kind, subject)
            path.parent.mkdir(exist_ok=True)
            path.write_text(topic_file(kind, subject, members, stamp), encoding="utf-8", newline="\n")
        (part / INDEX).write_text(index_file(topics, stamp, len(everything) - len(kept), overview),
                                  encoding="utf-8", newline="\n")
        part.rename(final)
    except OSError:
        remove_tree(part, label="the unfinished archive export")   # the export's own folder; what stays is logged
        raise
    return MarkdownExport(folder=final, topics=len(topics), entries=len(kept),
                          copies_left_out=len(everything) - len(kept))


__all__ = ["INDEX", "MarkdownExport", "PREFIX", "index_file", "plain", "topic_file", "topic_of", "topic_path",
           "write_markdown"]
