#!/usr/bin/env python3
"""
The file of Ditto's archive (DESIGN, Ditto, the archive's rows; decision round 173): `ditto-archive-<UTC
time>.llmcfditto`, the person's whole archive for their other computer or as a backup.

A zip with exactly three members: the manifest `llmcf-ditto.json` (format `llmcf-ditto/1`, time, llmcf's version, the
counts, the size and the sha256 of the entries), its signature `llmcf-ditto.sig` and the entries and copies
`entries.jsonl`, one per line, without vectors, so both stores write and read the same file. The signature is made with
the person's own key (community_pack.UserKeys, in the store service once the vault moved there) over the manifest's
bytes with a purpose prefix of its own: it never verifies as a pack's or a model archive's.

The file is no pack: nothing offers to upload it, and the hand-off to the community refuses it (`is_archive_file`). It
can name the person's own modules and holds short quotes of pages.

`read` checks a file completely before anything uses it and says who signed it: `own` (the key of this computer's
vault), `foreign` (another key) or `unsigned`. A signature that does not fit the file is a refusal, never "unsigned".
What each entry does here is Core/archive_import.py's; the file's name in the archive (`ArchiveFile.name`) is worked
out from its time and its entries' sha256, never taken from the file's name on the disk.
"""

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from orchestrator.Core.archive_rules import ArchiveError
from orchestrator.schemas.archive import ArchiveEntry
from orchestrator.utils.said import said_of, say

SUFFIX = ".llmcfditto"
FORMAT = "llmcf-ditto/1"
MANIFEST, SIGNATURE, ENTRIES = "llmcf-ditto.json", "llmcf-ditto.sig", "entries.jsonl"
MAX_FILE = 16 * 1024 * 1024          # the file: it travels to the store service in one message
MAX_ENTRIES_BYTES = 128 * 1024 * 1024   # the entries, unpacked
MAX_ENTRIES = 20_000
MAX_SMALL = 64 * 1024                # the manifest and the signature
SIGNED = Literal["own", "foreign", "unsigned"]
# Worked out on each computer from its own tables, so never part of the file.
_WORKED_OUT = {"independent_sources", "origins"}


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal["llmcf-ditto/1"] = "llmcf-ditto/1"
    created: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
    llmcf: str = Field(min_length=1, max_length=64)
    entries: int = Field(ge=0)
    copies: int = Field(ge=0)
    size: int = Field(ge=0, le=MAX_ENTRIES_BYTES)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class WrittenFile:
    """A written file, for the person: where it is and what it holds."""
    path: Path
    entries: int
    copies: int
    signer: str


@dataclass(frozen=True)
class ArchiveFile:
    """A file that was read: its name in the archive, who signed it and its entries (None for a line that is none)."""
    name: str
    created: str
    llmcf: str
    signature: SIGNED
    signer: str
    entries: Tuple[Optional[ArchiveEntry], ...]


def file_name(created: str) -> str:
    """The file's name without its suffix, from its time: ditto-archive-20261231T101500Z."""
    return "ditto-archive-" + created.replace("-", "").replace(":", "")


def is_archive_file(path: Path) -> bool:
    """Whether `path` is a file of Ditto's archive, whatever its name."""
    path = Path(path)
    if path.name.lower().endswith(SUFFIX):
        return True
    try:
        with zipfile.ZipFile(path) as zf:
            return MANIFEST in zf.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def _line(entry: ArchiveEntry) -> str:
    fields = entry.model_dump(mode="json", exclude=_WORKED_OUT | {"manufacturer"})
    for claim in fields["competing"]:
        for name in _WORKED_OUT:
            claim.pop(name)
        for fact in (claim["reason"], claim["state_fact"], *claim["applies_to"]):
            if fact is not None:
                fact.pop("origin")
    return json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write(entries: Iterable[ArchiveEntry], destination: Path, key: Any) -> WrittenFile:
    """Writes `entries` (copies among them) signed with the person's `key` into the existing folder `destination`. The
    file is complete or not there: written under a `.part` name, checked again as an import reads it, then renamed.
    ArchiveError while the archive is empty, when it is larger than a file may be, or when the file is there
    already."""
    from orchestrator import __version__
    from orchestrator.Core.community_pack import _zip_info, sign_ditto_archive
    from orchestrator.utils.atomic import remove_file, replace_file
    folder = Path(destination).expanduser()
    if not folder.is_dir():
        raise ArchiveError(say("kb.no_folder", folder=folder))
    every = sorted(entries, key=lambda e: (e.key, e.kind == "copy", e.copied_at or "", e.id))
    if not every:
        raise ArchiveError(say("kb.arch.snap_empty"))
    body = "".join(_line(e) + "\n" for e in every).encode("utf-8")
    if len(every) > MAX_ENTRIES or len(body) > MAX_ENTRIES_BYTES:
        raise ArchiveError(say("kb.file.too_large"))
    copies = sum(1 for e in every if e.kind == "copy")
    manifest = Manifest(created=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), llmcf=__version__,
                        entries=len(every) - copies, copies=copies, size=len(body),
                        sha256=hashlib.sha256(body).hexdigest())
    head = json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True).encode("utf-8")
    signature = sign_ditto_archive(head, key)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in ((MANIFEST, head), (SIGNATURE, signature.model_dump_json().encode("utf-8")), (ENTRIES, body)):
            zf.writestr(_zip_info(name), data)
    data = buffer.getvalue()
    read(data, key.public_key())   # refuses what an import would refuse, before the person relies on the file
    path = folder / (file_name(manifest.created) + SUFFIX)
    if path.exists():
        raise ArchiveError(say("kb.file.exists", path=path))
    part = path.with_name(path.name + ".part")
    try:
        part.write_bytes(data)
        replace_file(part, path)
    except BaseException:
        remove_file(part)
        raise
    return WrittenFile(path, manifest.entries, copies, signature.key_id)


def load(path: Path) -> bytes:
    """The bytes of the file at `path`; ArchiveError when it cannot be read or is larger than such a file may be."""
    path = Path(path).expanduser()
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_FILE + 1)
    except OSError as e:
        raise ArchiveError(say("kb.file.unread", path=path, why=said_of(e))) from None
    if len(data) > MAX_FILE:
        raise ArchiveError(say("kb.file.too_large"))
    return data


def _members(data: bytes) -> Dict[str, bytes]:
    """The members of the zip, each read whole within its limit: exactly the ones a file of the archive has."""
    limits = {MANIFEST: MAX_SMALL, SIGNATURE: MAX_SMALL, ENTRIES: MAX_ENTRIES_BYTES}
    found: Dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if not any(i.filename == MANIFEST for i in infos):
                raise ArchiveError(say("kb.file.other"))
            for info in infos:
                limit = limits.get(info.filename, -1)
                if info.filename in found or info.file_size > limit or info.flag_bits & 0x1:
                    raise ArchiveError(say("kb.file.damaged"))
                with zf.open(info) as member:
                    found[info.filename] = member.read(limit + 1)
                if len(found[info.filename]) > limit:
                    raise ArchiveError(say("kb.file.damaged"))
    except zipfile.BadZipFile:
        raise ArchiveError(say("kb.file.other")) from None
    except ArchiveError:
        raise
    except Exception:  # noqa: BLE001 - a member that cannot be unpacked, whatever zipfile and zlib raise for it
        raise ArchiveError(say("kb.file.damaged")) from None
    if ENTRIES not in found:
        raise ArchiveError(say("kb.file.damaged"))
    return found


def _manifest(raw: bytes) -> Manifest:
    try:
        fields = json.loads(raw)
        if isinstance(fields, dict) and str(fields.get("format") or "").startswith("llmcf-ditto/") \
                and fields["format"] != FORMAT:
            raise ArchiveError(say("kb.file.newer", format=str(fields["format"])[:40]))
        return Manifest.model_validate(fields)
    except (ValueError, ValidationError):
        raise ArchiveError(say("kb.file.damaged")) from None


def _signed(head: bytes, raw: Optional[bytes], own: Optional[Any]) -> Tuple[SIGNED, str]:
    """(who signed the manifest, the key's id); ArchiveError for a signature that does not fit it."""
    from orchestrator.Core.community_pack import PackError, PackSignature, verify_ditto_archive
    if raw is None:
        return "unsigned", ""
    try:
        signature = PackSignature.model_validate_json(raw)
        carried = signature.embedded_key()
        if carried is None:
            raise ArchiveError(say("kb.file.signature"))
        signer = verify_ditto_archive(head, signature, [carried])
    except (PackError, ValidationError, ValueError):
        raise ArchiveError(say("kb.file.signature")) from None
    mine = own is not None and own.public_bytes_raw() == carried.public_bytes_raw()
    return ("own" if mine else "foreign"), signer


def _entry(line: str) -> Optional[ArchiveEntry]:
    try:
        return ArchiveEntry.model_validate_json(line)
    except ValidationError:
        return None


def read(data: bytes, own: Optional[Any] = None) -> ArchiveFile:
    """The file `data`, checked completely; `own` is the public half of the person's signing key here (None without
    one). ArchiveError for anything that is no whole file of an archive."""
    if len(data) > MAX_FILE:
        raise ArchiveError(say("kb.file.too_large"))
    members = _members(data)
    manifest, body = _manifest(members[MANIFEST]), members[ENTRIES]
    signature, signer = _signed(members[MANIFEST], members.get(SIGNATURE), own)
    digest = hashlib.sha256(body).hexdigest()
    if len(body) != manifest.size or digest != manifest.sha256:
        raise ArchiveError(say("kb.file.damaged"))
    try:
        lines = body.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        raise ArchiveError(say("kb.file.damaged")) from None
    lines = lines[:-1] if lines and not lines[-1] else lines
    if len(lines) != manifest.entries + manifest.copies or len(lines) > MAX_ENTRIES:
        raise ArchiveError(say("kb.file.damaged"))
    entries: List[Optional[ArchiveEntry]] = [_entry(line) for line in lines]
    name = f"{file_name(manifest.created)}-{digest[:8]}"
    return ArchiveFile(name, manifest.created, manifest.llmcf, signature, signer, tuple(entries))


__all__ = ["ArchiveFile", "MAX_FILE", "Manifest", "SUFFIX", "WrittenFile", "file_name", "is_archive_file", "load",
           "read", "write"]
