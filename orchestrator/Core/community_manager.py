#!/usr/bin/env python3
"""
LLM Cross-Compiler Framework - Community Manager (the model zoo)

Community packs (targets, recipes, knowledge; format in community_pack.py) are listed from the community index,
installed through a quarantine and exported from your own work for a pull request.

Trust root: index.json plus index.json.sig, signed by a key from configs/community_keys.yml. An index whose
signature does not verify is not used (fail closed). The last verified index is cached in the per-user folder
and is never replaced by an older one (rollback). Author signatures in packs are provenance only: the author's
public key is pinned on first use and a change is shown.

Install: download pinned by the index (size and sha256), extract into <install folder>/.quarantine/ (exactly the
listed files, every hash checked), validators (target: validate_target_folder; recipe: schema and the target's
capabilities; knowledge: shape), a summary with the trust level for the user to confirm, then an atomic rename
into place with .lcf-provenance.json. Anything that fails is removed.

Trust levels: verified and community (signed index), local (a file without a signed index entry: always
confirmed, a warning on every build) and revoked (the signed revoked list: install blocked; installed copies are
flagged by zoo list and verify, doctor and the hub, and never built). Shipped targets carry no provenance and are
not packs.

The framework never uploads anything and never asks for or reads a repository token: a contribution is handed to
the browser or to an installed GitHub CLI, which keeps its own credentials.

Knowledge always belongs to a topic or a target (DESIGN round 23 items 1, 2 and 8). An installed knowledge pack
lives in the folder of its topic or target, community/knowledge/<topic or target>/<pack>/ (a pack installed before
topic folders stays in community/knowledge/<pack>/), and its pages reach the knowledge base with that topic or target
on every excerpt. A loose knowledge file (a .json file in community/knowledge/ or in a topic folder, or a
knowledge.json without the pack's provenance) is never imported: it is listed (loose_knowledge; Mojo, `llmcf knowledge
loose`, the Community Hub's Sort loose knowledge...) and the person sorts it into a topic or target folder through the
checks of an installed pack (prepare_sort: quarantine, the knowledge validator, the licence files, the person's
"Yes"); only then is it imported, as a pack of trust local. A newer version of a pack replaces the excerpts of the
older one (every excerpt carries the installed pack's content digest; what this import did not write is removed once
every page is in). The knowledge snapshot a target pack carries (knowledge/initial_knowledge.json) is imported into the
recipient's knowledge base under that target, with the same checks, the same snapshot first and the same replacement.

Knowledge leaves this computer only as the licences allow (eighth round, Q-1 and Q-1'; share_pages): a page goes into
a knowledge pack, or into a target's knowledge snapshot, with its full text only when its licence allows passing the
text on, and keeps the attribution its licence requires. A page with a copyright notice and no such licence, code
without a licence, and a page whose licence is unknown go out as their address and short facts; the recipient crawls
them under their own checks. The export lists every page with what it carries and why.

A pack that carries pages in full under a licence that asks for its text or permission notice (MIT, BSD, ISC,
Apache-2.0, MPL-2.0, CC BY, CC BY-SA) ships, next to its knowledge file, LICENSES/<SPDX id>.txt with the canonical
text of each such licence and a NOTICE listing every page with its source address, its copyright line as found and
its licence (rag/pack_licences.py). The install, `zoo verify` and verify_file check them; the canonical texts are never
changed by the privacy scrub.
"""

import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Dict, Iterable, List, Literal, Mapping, Optional, Sequence, Tuple

import yaml
from packaging.version import InvalidVersion, Version
from pydantic import Field, ValidationError, field_validator, model_validator

from orchestrator.Core.community_pack import (ID_PATTERN, LICENSE_PATTERN, MAX_PACK_BYTES, PACK_KINDS,
                                              PROVENANCE_NAME, SHA256_PATTERN, UTC_TIME_PATTERN, VERSION_PATTERN,
                                              Kind, PackError, PackManifest, PackSignature, Strict, UserKeys,
                                              belongs_text, build_manifest, check_belongs, check_topic, decrypt_pack, encrypt_pack,
                                              is_encrypted_pack, list_files, load_trusted_keys, local_sha256,
                                              read_manifest, read_pack, scrub, sign_manifest, tree_sha256, utc_now,
                                              verify_index, verify_manifest, write_pack)
from orchestrator.rag import licence_texts, licences, pack_licences
from orchestrator.security import export_review
from orchestrator.rag.licences import FULL_TEXT, LINK_AND_FACTS, SharePlan
from orchestrator.utils.download import DownloadError, PinnedDownloader, sha256_file, with_reason
from orchestrator.utils.file_lock import file_lock
from orchestrator.utils.helpers import ensure_directory, redact_secrets
from orchestrator.utils.logging import get_logger
from orchestrator.utils.atomic import remove_tree
from orchestrator.utils.said import bullets, joined, redacted, said_of, say

if TYPE_CHECKING:
    from orchestrator.tools.spec import DeletionMode

KINDS = PACK_KINDS
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
INDEX_MAX_BYTES = 8 * 1024 * 1024
# A cached index older than this is fetched again when it is used, so revocations reach every user.
INDEX_MAX_AGE = 24 * 3600
KNOWLEDGE_FILE = "knowledge.json"
RECIPE_FILE = "recipe.yml"
# The excerpts of a target pack's knowledge snapshot name it as their origin_pack with this prefix ("target:Rockchip"):
# a knowledge pack's id cannot hold ':' (ID_PATTERN), so the two never meet.
TARGET_ORIGIN = "target:"
# Where the import markers of the target packs' knowledge snapshots live (inside community/knowledge/, hidden)
TARGET_MARKERS = ".targets"
# Excerpt fields the import sets itself: a page of a pack never sets them (it could claim another pack, topic or
# target, or keep an older version's excerpts from being replaced).
ORIGIN_FIELDS = ("origin_pack", "origin_sha256", "topic", "target")
LOOSE_AUTHOR = "a file on this computer"   # the author a sorted loose knowledge file is installed under
LOOSE_SOURCE = "loose file "   # the provenance source of a sorted loose file, before its label


class TrustLevel(str, Enum):
    VERIFIED = "verified"    # signed index: reviewed, reproduced independently
    COMMUNITY = "community"  # signed index: reviewed
    LOCAL = "local"          # a file without a signed index entry
    REVOKED = "revoked"      # in the signed revoked list


class IndexEntry(Strict):
    kind: Kind
    id: str = Field(pattern=ID_PATTERN)
    version: str = Field(pattern=VERSION_PATTERN)
    title: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=1000)
    author: str = Field(min_length=1, max_length=100)
    license: str = Field(pattern=LICENSE_PATTERN)
    trust: Literal["verified", "community"] = "community"
    url: str = Field(pattern=r"^https://\S+$", max_length=1000)
    size: int = Field(gt=0, le=MAX_PACK_BYTES)
    sha256: str = Field(pattern=SHA256_PATTERN)
    # A knowledge pack: the topic or target of its manifest, so the listing and the details say where it belongs
    # before it is downloaded (written by the maintainer's publish; left out when unset, as an older entry has it).
    topic: Optional[str] = None
    target: Optional[str] = None

    @field_validator("topic", "target")
    @classmethod
    def _topic_name(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else check_topic(value)

    @model_validator(mode="after")
    def _belongs(self):
        check_belongs(self.kind, self.topic, self.target)
        return self

    def belongs(self) -> str:
        """Where its knowledge belongs (community_pack.belongs_text); "" for a target or recipe pack."""
        return belongs_text(self.kind, self.topic, self.target)


class Revocation(Strict):
    """A revoked pack: by its sha256, or by kind and id (one version, or every version)."""
    kind: Kind
    id: str = Field(pattern=ID_PATTERN)
    version: Optional[str] = Field(default=None, pattern=VERSION_PATTERN)
    sha256: Optional[str] = Field(default=None, pattern=SHA256_PATTERN)
    reason: str = Field(min_length=1, max_length=300)

    def matches(self, kind: str, pack_id: str, version: Optional[str], sha256: Optional[str]) -> bool:
        if self.sha256 is not None:
            return self.sha256 == sha256
        return (self.kind == kind and self.id.casefold() == pack_id.casefold()
                and self.version in (None, version))


def _version_key(version: str):
    try:
        return Version(version)
    except InvalidVersion:
        return Version("0")


class CommunityIndex(Strict):
    schema_version: Literal[1] = 1
    version: int = Field(ge=1)  # grows with every signed index
    generated: str = Field(pattern=UTC_TIME_PATTERN)
    entries: List[IndexEntry] = Field(default_factory=list, max_length=20_000)
    revoked: List[Revocation] = Field(default_factory=list, max_length=20_000)

    @model_validator(mode="after")
    def _unique(self):
        keys = [(e.kind, e.id.casefold(), e.version) for e in self.entries]
        if len(keys) != len(set(keys)):
            raise ValueError("an entry is listed twice")
        return self

    def revocation(self, kind: str, pack_id: str, version: Optional[str], sha256: Optional[str]) -> Optional[Revocation]:
        return next((r for r in self.revoked if r.matches(kind, pack_id, version, sha256)), None)

    def latest(self, kind: str, pack_id: str) -> Optional[IndexEntry]:
        found = [e for e in self.entries if e.kind == kind and e.id.casefold() == pack_id.casefold()]
        return max(found, key=lambda e: _version_key(e.version)) if found else None

    def by_sha256(self, sha256: str) -> Optional[IndexEntry]:
        return next((e for e in self.entries if e.sha256 == sha256), None)


class Provenance(Strict):
    """.lcf-provenance.json next to an installed pack."""
    kind: Kind
    id: str = Field(pattern=ID_PATTERN)
    version: str = Field(pattern=VERSION_PATTERN)
    trust: Literal["verified", "community", "local"]
    source: str = Field(max_length=1000)
    pack_sha256: str = Field(pattern=SHA256_PATTERN)
    content_sha256: str = Field(pattern=SHA256_PATTERN)
    index_version: Optional[int] = None
    author: str = Field(max_length=100)
    signer: Optional[str] = None   # author key id (provenance only)
    sender: Optional[str] = None   # key id of the sender of an encrypted pack
    installed_at: str
    # "grant:<id>" or "delegation:<id>" when an AI client installed it without the person answering the question
    # (MCP add_pack_from_index under a standing approval or a delegation): builds of it stay outside every build
    # standing approval until the person confirmed one build of it.
    installed_via: Optional[str] = Field(default=None, pattern=r"^(grant:g_|delegation:d_)[0-9a-f]{16}$")
    # A knowledge pack: the topic or the target it belongs to (the pack's own, or the one taken from the id of a pack
    # made before topics and confirmed by the person). Absent for other kinds and for packs installed before it.
    topic: Optional[str] = None
    target: Optional[str] = None
    # The pack's digest with the modes as this computer's file system keeps them (community_pack.local_sha256), only
    # where that differs from content_sha256: Windows keeps no execute bit, so a pack's 0o755 scripts read as 0o644
    # there (installed_unchanged)
    local_sha256: Optional[str] = Field(default=None, pattern=SHA256_PATTERN)

    @field_validator("topic", "target")
    @classmethod
    def _topic_name(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else check_topic(value)

    def to_json(self) -> str:
        """The provenance file's text; the fields added later only when set, so the file of a target or recipe pack
        stays what earlier versions write and read."""
        return self.model_dump_json(indent=2, exclude={name for name in ("topic", "target", "local_sha256")
                                                       if getattr(self, name) is None})

    def installed_unchanged(self, digest: str) -> bool:
        """Whether `digest` (tree_sha256 of the installed folder) is the installed content: the pack's own digest, or
        that digest with the modes this computer's file system kept at the install."""
        return digest in {self.content_sha256, self.local_sha256}


@dataclass
class IndexState:
    index: CommunityIndex
    source: str     # "fetched" or "cached"
    note: str = ""
    signer: str = ""  # key id of the trusted key that verified a fetched index ("" for a cached one)


@dataclass
class ZooItem:
    kind: str
    id: str
    version: str
    title: str
    author: str
    license: str
    trust: TrustLevel
    installed_version: Optional[str] = None
    revoked: Optional[str] = None  # reason
    path: Optional[Path] = None
    entry: Optional[IndexEntry] = None
    description: str = ""


@dataclass
class ZooDetails:
    """One zoo entry as `llm-cli zoo show` and the Community Hub's Details... show it: the item (licence, trust and
    revocation, installed version and folder, download URL, size and sha256, description) and an installed recipe's
    recipe.yml as written."""
    item: ZooItem
    recipe_text: Optional[str] = None

    def lines(self) -> List[str]:
        i = self.item
        lines = [f"{i.kind} {i.id} {i.version} by {i.author} ({i.license or 'licence unknown'})",
                 f"Trust: {i.trust.value}" + (f" - revoked: {i.revoked}" if i.revoked else ""),
                 f"Installed: {i.installed_version or 'no'}" + (f" in {i.path}" if i.path else "")]
        if i.entry:
            lines += [f"Download: {i.entry.url} ({i.entry.size} bytes, sha256 {i.entry.sha256})"]
            if i.entry.belongs():
                lines.append(f"Belongs to: {i.entry.belongs()}")
        if i.description:
            lines.append(i.description)
        if self.recipe_text is not None:
            lines += ["", self.recipe_text]
        return lines


@dataclass
class PreparedInstall:
    """A pack extracted and validated in quarantine, waiting for the user's decision (finish or discard)."""
    manifest: PackManifest
    trust: TrustLevel
    quarantine: Path
    destination: Path
    provenance: Provenance
    notes: List[str] = field(default_factory=list)
    author_key: Optional[str] = None  # the checked author signature's public key (base64), pinned on first use
    # A knowledge pack: the topic or target it is sorted under; topic_from_id: the pack names neither (made before
    # topics), so its topic is its id, which installing confirms.
    topic: Optional[str] = None
    target: Optional[str] = None
    topic_from_id: bool = False
    # A loose knowledge file being sorted (prepare_sort): moved into the pack folder by finish_install.
    loose_file: Optional[Path] = None
    loose_label: str = ""
    # Pages that reach the knowledge base with it: a knowledge pack's, or those of a target pack's knowledge snapshot.
    knowledge_pages: int = 0

    @property
    def imports_knowledge(self) -> bool:
        """Whether finish_install imports pages into the knowledge base (a snapshot of it first): a knowledge pack, or
        a target pack with a knowledge snapshot."""
        return self.manifest.kind == "knowledge" or self.knowledge_pages > 0

    def lines(self) -> List[str]:
        """What installing means, one sentence a line, before the person decides."""
        m = self.manifest
        warning = "packs.sum.loose" if self.loose_file is not None else \
            "packs.sum.local" if self.trust == TrustLevel.LOCAL else ""
        lines = [say("packs.sum.pack", kind=m.kind, id=m.id, version=m.version, author=m.author, licence=m.license),
                 say("packs.sum.trust", trust=say(f"hub.trust.{self.trust.value}"))]
        if warning:
            lines.append(say(warning))
        lines += [say("packs.sum.source", source=self.provenance.source),
                  say("packs.sum.files", count=len(m.files), size=sum(f.size for f in m.files))]
        if self.target:
            lines.append(say("packs.sum.target", target=self.target))
        elif self.topic:
            lines.append(say("packs.sum.topic_from_id" if self.topic_from_id else "packs.sum.topic", topic=self.topic))
        if self.loose_file is not None:
            lines.append(say("packs.sum.moves", file=self.loose_label, folder=self.destination))
        else:
            lines.append(say("packs.sum.installs", folder=self.destination))
        return lines + [say("packs.sum.note", note=n) for n in self.notes]

    def summary(self) -> str:
        """The same in English, for the command line and the question an AI's install asks."""
        return "\n".join(self.lines())


@dataclass(frozen=True)
class LooseKnowledge:
    """A loose knowledge file (DESIGN round 23 item 1), never imported until the person sorts it into a topic or
    target folder (CommunityManager.prepare_sort). label: its place below community/knowledge/ ('/'-separated), the
    name `llmcf knowledge sort` takes."""
    path: Path
    label: str
    size: int


def derived_topic(pack_id: str) -> str:
    """The topic of a knowledge pack that names none (made before topics): its id, as a topic name."""
    name = re.sub(r"[^A-Za-z0-9._-]", "-", str(pack_id or "")).strip(".")[:64].rstrip(".")
    try:
        return check_topic(name)
    except ValueError:
        return "knowledge"


def knowledge_scope(prov: "Provenance") -> Tuple[str, str]:
    """("target", name) or ("topic", name) of an installed knowledge pack; for a pack installed before topics, its
    topic is its id."""
    if prov.target:
        return "target", prov.target
    return "topic", prov.topic or derived_topic(prov.id)


def _count_pages(path: Path) -> int:
    """The pages (entries) of a knowledge file that is a list; 0 when it cannot be read."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return 0
    return len(data) if isinstance(data, list) else 0


@dataclass
class _KnowledgeImport:
    """One installed pack whose pages sync_knowledge_base imports: a knowledge pack, or a target pack's knowledge
    snapshot."""
    label: str              # what the person reads ("knowledge pack X", "the knowledge of target pack Y")
    file: Path              # its pages
    folder: Path            # the installed pack folder, checked against its provenance before the import
    expected: str           # the provenance's content digest (also on every excerpt: origin_sha256)
    marker: Path            # written once every page is in
    origin: str             # origin_pack of its excerpts
    tags: Dict[str, str]    # {"topic": ...} or {"target": ...}
    legacy_origins: Tuple[str, ...] = ()   # the origin_pack an earlier, unsorted import of the same file used
    provenance: Optional["Provenance"] = None   # the installed pack's (installed_unchanged)


@dataclass(frozen=True)
class UntaggedImport:
    """An installed pack whose excerpts were imported before excerpts carried their pack's digest and topic or target
    (CommunityManager.untagged_imports): what importing it again means, shown before the person decides."""
    label: str        # "knowledge pack X", "the knowledge of target pack Y"
    folder: Path      # the installed pack folder (the person sees it; an AI reads the label)
    excerpts: int     # its excerpts without topic or target
    pages: int        # the pages the import reads again
    size: int         # bytes of its pages file
    belongs: str      # "topic X" / "target X": where they belong after the import


@dataclass(frozen=True)
class PageShare:
    """One page of a knowledge export: its (scrubbed) address and title, and how it is shared and why."""
    source: str
    title: str
    plan: SharePlan

    def line(self) -> str:
        how = "full" if self.plan.shared_as == FULL_TEXT else "link"
        if self.plan.licence:
            return say(f"packs.page.{how}.licence", source=self.source, licence=self.plan.licence,
                       why=self.plan.reason)
        return say(f"packs.page.{how}", source=self.source, why=self.plan.reason)


def share_counts(shares: Sequence[PageShare]) -> str:
    """'N page(s) with their full text, M page(s) as link and short facts'."""
    full = sum(1 for s in shares if s.plan.shared_as == FULL_TEXT)
    return say("packs.shares", full=full, link=len(shares) - full)


def _page_meta(records: Sequence[dict]) -> Dict[str, Any]:
    """The metadata of one page from its chunks: the first value of each field."""
    meta: Dict[str, Any] = {}
    for record in records:
        for key, value in (record.get("metadata") or {}).items():
            if key not in meta and value not in (None, ""):
                meta[key] = value
    return meta


def _repo_copyrights(groups: Mapping[str, Sequence[dict]],
                     metas: Mapping[str, Dict[str, Any]]) -> Dict[Tuple[str, str], str]:
    """{(crawl start address, repository): the copyright line of the repository's licence file} from the licence files
    the crawls read: its notice when one was recorded, otherwise the first one in its text. Code without a notice of
    its own goes out with this line, as MIT, BSD and ISC ask."""
    found: Dict[Tuple[str, str], str] = {}
    for source, meta in metas.items():
        if meta.get("licence_file") and meta.get("code_repo"):
            line = licences.clean(meta.get("copyright") or "") or \
                licences.copyright_notice(pack_licences.joined_text(groups[source]))
            if line:
                found.setdefault((str(meta.get("root_url") or ""), str(meta["code_repo"])), line)
    return found


def _scrubbed(source: str, content: str, metadata: Dict[str, Any]) -> dict:
    # the statements of requirements are derived from the excerpt's own text (rag/requirements.py): a pack carries the
    # text, scrubbed, and the install derives them again, so the derived list never travels
    return {"source": scrub(source), "content": scrub(content),
            "metadata": {k: scrub(v) if isinstance(v, str) else v for k, v in metadata.items()
                         if k != "requirements"}}


def share_pages(records: Iterable[dict]) -> Tuple[List[dict], List[PageShare]]:
    """Knowledge entries ({source, content, metadata}, one per chunk) as a pack may carry them, privacy-scrubbed
    (home folders, addresses, host and user names, secrets), and per page what is carried and why (Q-1'):
    * full text only when the page's licence allows passing the text on (rag/licences.py), each chunk with its licence
      and, when the licence requires it, the attribution (title, address, copyright notice, licence, the changes made);
      code without a notice of its own takes the copyright line of its repository's licence file (copyright_found
      says so), and a licence that asks for its text names its file in the pack (licence_text_file: LICENSES/<id>.txt,
      written by pack_licences.write next to the knowledge file);
    * otherwise one entry with the address and short facts (title, section names, technical terms), the licence and
      copyright notice the page shows, and why; the recipient crawls the page under their own checks.
    Code takes its repository's licence only from a licence file the same crawl read. A page without its source is
    never shared. Entries that are already address and short facts (a target's snapshot) stay as they are."""
    groups: Dict[str, List[dict]] = {}
    for record in records:
        source, content = record.get("source"), record.get("content")
        if isinstance(source, str) and source.strip() and isinstance(content, str) and content.strip():
            groups.setdefault(source, []).append(record)
    metas = {source: _page_meta(chunks) for source, chunks in groups.items()}
    repos = licences.repo_licences(metas.values())
    repo_notices = _repo_copyrights(groups, metas)
    pages: List[dict] = []
    shares: List[PageShare] = []
    for source, chunks in groups.items():
        meta = metas[source]
        title = str(meta.get("title") or "")
        if meta.get("shared_as") == LINK_AND_FACTS:
            plan = SharePlan(LINK_AND_FACTS, str(meta.get("licence_state") or "unknown"),
                             str(meta.get("licence") or ""),
                             str(meta.get("share_reason") or "") or say("packs.why.linked"))
            pages += [_scrubbed(source, c["content"], dict(c.get("metadata") or {})) for c in chunks]
        else:
            plan = licences.plan_for(meta, repos)
            if plan.shared_as == FULL_TEXT:
                extra: Dict[str, Any] = {"licence": plan.licence, "shared_as": FULL_TEXT, "share_reason": plan.reason}
                if not licences.clean(meta.get("copyright") or "") and meta.get("code_repo"):
                    if meta.get("licence_file"):   # the licence file itself: its own line, found on the page
                        line = licences.copyright_notice(pack_licences.joined_text(chunks))
                        extra.update({"copyright": line} if line else {})
                    else:
                        line = repo_notices.get((str(meta.get("root_url") or ""), str(meta["code_repo"])))
                        extra.update({"copyright": line, licences.COPYRIGHT_FOUND_KEY: licences.FROM_LICENCE_FILE}
                                     if line else {})
                if licence_texts.needs_text(plan.licence):
                    extra[licence_texts.TEXT_FILE_KEY] = licence_texts.text_path(plan.licence)
                if plan.attribution_required:
                    extra["attribution"] = licences.attribution(source, title, {**meta, **extra}, plan)
                pages += [_scrubbed(source, c["content"], {**(c.get("metadata") or {}), **extra}) for c in chunks]
            else:
                facts = licences.short_facts(source, title, [str((c.get("metadata") or {}).get("section") or "")
                                                             for c in chunks], [c["content"] for c in chunks], plan)
                kept = {key: meta[key] for key in ("title", "root_url", "licence", "licence_url", "licence_found",
                                                   "licence_text", "copyright", "code_repo") if meta.get(key)}
                kept.update(shared_as=LINK_AND_FACTS, licence_state=plan.state, share_reason=plan.reason)
                pages.append(_scrubbed(source, facts, kept))
        shares.append(PageShare(scrub(source), scrub(title), plan))
    pages = [page for page in pages if page["source"] and page["content"]]
    return pages, shares


def private_place(f: "export_review.Finding", where: str, *, with_original: bool) -> str:
    """One private datum for the person; the original only where the person is the reader (never for an AI)."""
    kind = say(f"packs.private.{f.kind}")
    if with_original:
        return say("packs.finding.original", file=where, line=f.line, kind=kind, original=f.original,
                   proposal=f.proposal)
    return say("packs.finding", file=where, line=f.line, kind=kind, proposal=f.proposal)


class PackReviewNeeded(PackError):
    """The export stopped at data that is private to this computer and cannot be replaced without changing a script or
    a file (a path on a network drive, an internal domain, an SSH configuration line, the key file of `ssh -i`). The
    message names the places with the proposed replacements and never the originals (an AI that reads an error must not
    get them); `details()` is for the person, who accepts the proposals (`zoo export --accept-proposals`, the tick of
    the export dialog), or edits or removes the lines and exports again. Nothing private is ever kept in a pack."""

    def __init__(self, pending: List[Tuple[str, "export_review.Finding"]]):
        self.pending = pending
        places = [private_place(f, rel, with_original=False) for rel, f in pending[:20]]
        if len(pending) > 20:
            places.append(say("packs.review.more", count=len(pending) - 20))
        super().__init__(say("packs.review", count=len(pending), places=bullets(places),
                             option="zoo export --accept-proposals"))

    def places(self) -> List[str]:
        """The same places with the originals, for the person in the dialog."""
        return [private_place(f, rel, with_original=True) for rel, f in self.pending]

    def details(self) -> str:
        """places() in English, for the person at the terminal."""
        return "\n".join(self.places())


@dataclass
class ExportResult:
    path: Path
    manifest: PackManifest
    signer: str
    changes: List[Tuple[str, str]]   # (file, diff of what the privacy scrub changed)
    notes: List[str] = field(default_factory=list)
    encrypted: bool = False
    shares: List[PageShare] = field(default_factory=list)   # a knowledge pack: every page, what it carries and why
    # The licence texts the pack ships (LICENSES/, with a NOTICE), each with its pages and why
    licence_texts: List[pack_licences.IncludedText] = field(default_factory=list)

    def summary(self) -> str:
        """lines() in English, for the command line."""
        return "\n".join(self.lines())

    def lines(self) -> List[str]:
        """What the export wrote, for the person's review before the pack is passed on."""
        m = self.manifest
        lines: List[str] = [
            say("packs.out.encrypted" if self.encrypted else "packs.out.contribution", path=self.path),
            say("packs.out.pack", kind=m.kind, id=m.id, version=m.version, author=m.author, licence=m.license,
                count=len(m.files), signer=self.signer),
            say("packs.out.scrubbed", count=len(self.changes)) if self.changes else say("packs.out.clean")]
        for name, diff in self.changes:
            lines += [f"--- {name}", diff]
        if self.shares:
            lines.append(say("packs.out.shares"))
            lines += [say("said.bullet", text=share.line()) for share in self.shares]
        if self.licence_texts:
            lines.append(say("packs.out.texts", version=licence_texts.list_version()))
            lines += [say("said.bullet", text=text.line()) for text in self.licence_texts]
            lines.append(say("said.bullet", text=say("packs.out.notice")))
        elif any(share.plan.shared_as == FULL_TEXT for share in self.shares):
            lines.append(say("packs.out.no_texts"))
        return lines + [say("packs.sum.note", note=n) for n in self.notes]


def read_provenance(folder: Path) -> Optional[Provenance]:
    path = Path(folder) / PROVENANCE_NAME
    if path.is_symlink() or not path.is_file():
        return None
    try:
        return Provenance.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        return None


def read_recipe(folder: Path):
    """The one reader of a recipe pack's recipe.yml (installed, or staged for its install check): the Recipe.
    Raises OSError (FileNotFoundError when it is missing), yaml.YAMLError, RecipeFormatError (a recipe format this
    version does not read, naming the llmcf version it needs: Core/recipe_optimization.py) or
    pydantic.ValidationError; each caller says what that means for it (the install check names it, the listings show
    no values, BuildService.installed_recipe refuses the build)."""
    from orchestrator.Core import recipe_optimization
    return recipe_optimization.read(yaml.safe_load((Path(folder) / RECIPE_FILE).read_text(encoding="utf-8")))


def trust_of_folder(folder: Path, index: Optional[CommunityIndex]) -> Tuple[Optional[TrustLevel], str]:
    """(trust, reason) of an installed pack folder; (None, "") for a folder without provenance (shipped or own)."""
    prov = read_provenance(folder)
    if prov is None:
        return None, ""
    revoked = index.revocation(prov.kind, prov.id, prov.version, prov.pack_sha256) if index else None
    if revoked is not None:
        return TrustLevel.REVOKED, revoked.reason
    return TrustLevel(prov.trust), ""


def _content_digests(folder: Path) -> Tuple[str, Optional[str]]:
    """(tree_sha256 of the folder as this computer reads it, the installed pack's own content digest when the folder
    is unchanged since its install, else None)."""
    digest = tree_sha256(Path(folder))
    prov = read_provenance(Path(folder))
    return digest, (prov.content_sha256 if prov is not None and prov.installed_unchanged(digest) else None)


def installed_digest(folder: Path) -> str:
    """The content digest of a target (or another pack) folder as a build record and a recipe name it: for an
    installed pack unchanged since its install (Provenance.installed_unchanged), the pack's own digest, also where this
    computer's file system did not keep its modes (Windows keeps no execute bit, so a pack's 0o755 scripts read as
    0o644 there); otherwise tree_sha256 of the folder. The one rule of the builder, the build service, the recipe tools
    and the recipe install check (same_content). Raises PackError (a link or special file) and OSError."""
    digest, own = _content_digests(folder)
    return own or digest


def same_content(folder: Path, expected: Optional[str]) -> bool:
    """Whether `folder` holds the content `expected` names (a recipe's target.pack_sha256): the digest the folder
    gives on this computer, or the pack's own digest of an installed pack unchanged since its install, so a recipe
    bound to a target pack made on Linux verifies on Windows too. Raises PackError and OSError."""
    return bool(expected) and expected in _content_digests(folder)


def build_trust_check(target_path: Path, cache_dir: Optional[Path]) -> Optional[str]:
    """For the builder: raises PackError for a revoked target; returns a warning for a local one."""
    index = CommunityManager.read_cached_index(cache_dir, revocations=True) if cache_dir else None
    trust, reason = trust_of_folder(target_path, index)
    if trust == TrustLevel.REVOKED:
        raise PackError(say("packs.revoked.target", target=target_path.name, why=reason, folder=target_path))
    if trust == TrustLevel.LOCAL:
        return (say("packs.trust.local", target=target_path.name))
    if trust is None and ai_generated_target(target_path):
        return (say("packs.trust.ai", target=target_path.name))
    return None


def ai_generated_target(target_path: Path) -> bool:
    """Whether a target folder's target.yml marks it as AI-generated (create_target_module, Ditto's proposal)."""
    try:
        meta = yaml.safe_load((Path(target_path) / "target.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return False
    return isinstance(meta, dict) and isinstance(meta.get("metadata"), dict) and \
        meta["metadata"].get("provenance") == "ai-generated"


# Target folders the framework ships, in its own targets folder: trust "shipped".
SHIPPED_TARGET_FOLDERS = frozenset({"Rockchip", "ARM64"})
SHIPPED_TARGETS_DIR = Path(__file__).resolve().parents[2] / "targets"


def own_target_trust(target_path: Path) -> str:
    """The trust of a target folder without provenance (no installed pack): "ai-generated" when its target.yml marks it
    so, "shipped" for a folder the framework ships in its own targets folder, else "own" (made on this computer by the
    module wizard or `llm-cli module create`, or copied by hand). The one rule of list_targets and the build plan."""
    folder = Path(target_path)
    if ai_generated_target(folder):
        return "ai-generated"
    try:
        shipped = folder.name in SHIPPED_TARGET_FOLDERS and folder.resolve().parent == SHIPPED_TARGETS_DIR
    except OSError:
        shipped = False
    return "shipped" if shipped else "own"


CHANGED = "packs.changed"   # the key of the problem verify_installed names


def changed_text(prov: Optional["Provenance"]) -> str:
    """Why an installed pack whose files changed since its install (the problem CHANGED of verify_installed) is not
    used as it is, and how to go on: the knowledge import's waiting reason and Mojo say it. The content check against
    the signed digest is the security gate and stays: an edited pack is never imported or taken for the signed one."""
    kind = prov.kind if prov is not None else "pack"
    return say(f"packs.changed.{kind}" if kind in ("target", "knowledge") else "packs.changed.pack")


def _folder_key(path: Path) -> str:
    """An installed pack's folder as a key (sync_knowledge_base's waiting packs): the same folder gives the same key,
    also in another spelling of its case where the file system ignores case (Windows)."""
    return os.path.normcase(os.path.abspath(str(path)))


def _file_stamp(path: Path) -> str:
    """Size and modification time of a knowledge pack's file: another file (a pack installed again) is another
    stamp."""
    try:
        st = Path(path).stat()
    except OSError:
        return ""
    return f"{st.st_size}:{st.st_mtime_ns}"


def _read_text(path: Path) -> Optional[str]:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None


AUTHORS_FILE = "authors.json"  # the author keys pinned on first use (community cache folder)


class AuthorKeysDamaged(Exception):
    """The store of pinned author keys exists but cannot be read; it is kept as authors.json.bad, never replaced."""


class CommunityManager:

    def __init__(self, framework_manager, session=None, keys=None):
        self.logger = get_logger("CommunityManager")
        self.framework = framework_manager
        if hasattr(framework_manager, 'info') and hasattr(framework_manager.info, 'installation_path'):
            self.app_root = Path(framework_manager.info.installation_path)
        else:
            self.app_root = Path(".").resolve()
        self.config = getattr(framework_manager, 'config', None)
        resolve = getattr(framework_manager, "resolve_path", None)
        # Installed packs and the person's own blocks and contributions: community/ in the per-user folder for an
        # installed copy (which is never written to), in the installation for a developer checkout (as before).
        # data_root holds it (the board bundle's block catalog reads <data_root>/community/blocks).
        from orchestrator.Core.config_manager import ConfigManager
        self.data_root = ConfigManager.default_data_root() or self.app_root
        self.community_dir = self.data_root / "community"
        self.knowledge_dir = self.community_dir / "knowledge"
        self.recipes_dir = self.community_dir / "recipes"
        # board bundle building blocks (orchestrator/runtime/bundle/blocks.py community_dir: the same folder)
        self.blocks_dir = self.community_dir / "blocks"
        self.contributions_dir = self.community_dir / "contributions"
        # The same folders the build engine and the target manager use: target packs are installed into the
        # person's own targets folder (targets_dir here); target_roots also holds the shipped targets, read for
        # exports, name checks and packs installed before.
        targets = self._cfg("targets_dir", "targets")
        shipped = resolve(targets) if callable(resolve) else self.app_root / str(targets)
        own_targets = str(self._cfg("user_targets_dir", "") or "")
        self.targets_dir = (resolve(own_targets) if callable(resolve) else self.app_root / own_targets) \
            if own_targets else shipped
        self.target_roots: List[Path] = [Path(shipped)] + ([Path(self.targets_dir)]
                                                            if Path(self.targets_dir) != Path(shipped) else [])
        self._session = session
        self._keys = keys  # tests pass their own; otherwise configs/community_keys.yml
        # The last knowledge pack import (sync_knowledge_base): the snapshot taken first, or why nothing was imported;
        # last_sync_waiting: why each installed pack that stays pending waits (by its folder); last_sync_no_room: the
        # snapshot taken first did not fit, so no pack was imported (finish_install narrows last_sync_problem to the
        # pack it installed)
        self.last_sync_problem, self.last_sync_snapshot = "", None
        self.last_sync_waiting: Dict[str, str] = {}
        self.last_sync_no_room = False
        # Directories are created when something is written, not at every CLI/GUI start.

    def _cfg(self, key: str, default: Any = None) -> Any:
        get = getattr(self.config, "get", None)
        return get(key, default) if callable(get) else default

    @property
    def cache_dir(self) -> Path:
        state = getattr(self.config, "user_state_dir", None)
        return (Path(state) if state else self.community_dir / ".state") / "community"

    def _downloads(self) -> PinnedDownloader:
        """The pinned downloader on the one disk rule (A4): the reserve stays free beside what running builds and
        downloads of any process reserved (the ledger in the per-user folder, when there is one)."""
        from orchestrator.Core.disk_plan import ReservationLedger, download_rule
        state = getattr(self.config, "user_state_dir", None)
        ledger = ReservationLedger(Path(state)) if isinstance(state, (str, Path)) and str(state) else None
        return PinnedDownloader(self._session, logger=self.logger, space=download_rule(ledger=ledger))

    def _install_root(self, kind: str) -> Path:
        return {"target": self.targets_dir, "recipe": self.recipes_dir, "knowledge": self.knowledge_dir,
                "block": self.blocks_dir}[kind]

    # --- index ------------------------------------------------------------------------------------------------
    @classmethod
    def _verify_index(cls, data: bytes, sig: bytes, keys, now: Optional[datetime] = None) -> CommunityIndex:
        return cls._verify_signed_index(data, sig, keys, now)[0]

    @staticmethod
    def _verify_signed_index(data: bytes, sig: bytes, keys,
                             now: Optional[datetime] = None) -> Tuple[CommunityIndex, str]:
        """The verified index and the key id of the trusted key that verified it."""
        try:
            signature = PackSignature.model_validate_json(sig)
        except ValidationError:
            raise PackError(say("packs.index.sig")) from None
        signer = verify_index(data, signature, keys, now=now)  # before anything of the index is parsed
        try:
            return CommunityIndex.model_validate_json(data), str(signer or "")
        except ValidationError as e:
            raise PackError(say("packs.index.invalid", why=said_of(e))) from None

    @classmethod
    def read_cached_index(cls, cache_dir: Path, keys=None, *, revocations: bool = False) -> Optional[CommunityIndex]:
        """The cached index, verified again (an expired or removed key invalidates it); None if absent or bad.
        For revocations only, a key that expired after the index was fetched still counts: a revocation never
        stops applying because the framework was not updated."""
        try:
            path = cache_dir / "index.json"
            data, sig = path.read_bytes(), (cache_dir / "index.json.sig").read_bytes()
            fetched = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) if revocations else None
            return cls._verify_index(data, sig, load_trusted_keys() if keys is None else keys, now=fetched)
        except (OSError, PackError):
            return None

    def cached_index(self, *, revocations: bool = False) -> Optional[CommunityIndex]:
        return self.read_cached_index(self.cache_dir, self._keys, revocations=revocations)

    def _cache_is_fresh(self) -> bool:
        try:
            return time.time() - (self.cache_dir / "index.json").stat().st_mtime < INDEX_MAX_AGE
        except OSError:
            return False

    def load_index(self, refresh: bool = False) -> IndexState:
        """The verified community index: fetched when refresh is set, nothing is cached or the cache is older than
        a day, otherwise the cache. Without network the cached index is used. A fetched index that does not
        verify, or is older than the cached one, raises PackError and changes nothing."""
        cached = self.cached_index()
        if cached is not None and not refresh and self._cache_is_fresh():
            return IndexState(cached, "cached")
        url = str(self._cfg("community_index_url", "") or "")
        if not url:
            if cached is not None:
                return IndexState(cached, "cached", say("packs.index.no_url"))
            raise PackError(say("packs.index.unset"))
        keys = load_trusted_keys() if self._keys is None else self._keys
        if not keys:
            raise PackError(say("packs.index.no_keys"))
        downloads = self._downloads()
        try:
            data = downloads.get_bytes(url, INDEX_MAX_BYTES, "index.json")
            sig = downloads.get_bytes(url + ".sig", 4096, "index.json.sig")
        except DownloadError as e:
            if cached is not None:
                return IndexState(cached, "cached", say("buildplan.index.cached", why=said_of(e)))
            raise PackError(said_of(e)) from None
        index, signer = self._verify_signed_index(data, sig, keys)
        if cached is not None and index.version < cached.version:
            raise PackError(say("packs.index.older", version=index.version, cached=cached.version))
        ensure_directory(self.cache_dir)
        for name, content in (("index.json", data), ("index.json.sig", sig)):
            tmp = self.cache_dir / f".{name}.{secrets.token_hex(4)}"
            tmp.write_bytes(content)
            os.replace(tmp, self.cache_dir / name)
        return IndexState(index, "fetched", signer=signer)

    # --- installed packs --------------------------------------------------------------------------------------
    def installed(self) -> List[Tuple[Path, Provenance]]:
        found = []
        for kind in KINDS:
            if kind == "knowledge":   # in topic and target folders (_knowledge_layout)
                found += self._knowledge_layout()[0]
                continue
            # target packs: the person's own targets folder, and packs an earlier version installed beside the
            # shipped targets (until they are moved, install_migration)
            roots = self._target_roots() if kind == "target" else [self._install_root(kind)]
            for root in roots:
                if not root.is_dir():
                    continue
                for folder in sorted(root.iterdir()):
                    prov = None if folder.is_symlink() or not folder.is_dir() else read_provenance(folder)
                    if prov is not None and prov.kind == kind:
                        found.append((folder, prov))
        return found

    def _target_roots(self) -> List[Path]:
        """Every targets folder: the shipped targets, then the person's own (one folder in a developer checkout)."""
        roots = [Path(r) for r in getattr(self, "target_roots", None) or [self.targets_dir]]
        return roots if Path(self.targets_dir) in roots else [Path(self.targets_dir)]

    # --- the knowledge folder: topic and target folders, loose files ------------------------------------------------
    def _knowledge_layout(self) -> Tuple[List[Tuple[Path, Provenance]], List[Path]]:
        """The knowledge folder as it is laid out: every installed knowledge pack (a folder with its provenance, in
        community/knowledge/<topic or target>/<pack>/, or community/knowledge/<pack>/ for a pack installed before topic
        folders) and every loose knowledge file (a .json file in community/knowledge/ or in a topic or target folder,
        and a knowledge.json in a folder without a provenance). Hidden entries (the quarantine, the markers of the
        target packs' knowledge) and links are left out; nothing below the second level is read."""
        root = self.knowledge_dir
        packs: List[Tuple[Path, Provenance]] = []
        loose: List[Path] = []
        if not root.is_dir() or root.is_symlink():
            return packs, loose

        def entries(folder: Path) -> List[Path]:
            try:
                return sorted((p for p in folder.iterdir() if not p.name.startswith(".") and not p.is_symlink()),
                              key=lambda p: p.name.casefold())
            except OSError:
                return []

        def provenance(folder: Path) -> Optional[Provenance]:
            prov = read_provenance(folder)
            return prov if prov is not None and prov.kind == "knowledge" else None

        for first in entries(root):
            if first.is_file():
                if first.suffix.lower() == ".json":
                    loose.append(first)
                continue
            if not first.is_dir():
                continue
            prov = provenance(first)
            if prov is not None:   # installed before topic folders
                packs.append((first, prov))
                continue
            for second in entries(first):   # a topic or target folder
                if second.is_file():
                    if second.suffix.lower() == ".json":
                        loose.append(second)
                    continue
                if not second.is_dir():
                    continue
                prov = provenance(second)
                if prov is not None:
                    packs.append((second, prov))
                elif (second / KNOWLEDGE_FILE).is_file() and not (second / KNOWLEDGE_FILE).is_symlink():
                    loose.append(second / KNOWLEDGE_FILE)
        return packs, loose

    def ignored_links(self) -> List[str]:
        """The links in the knowledge folder that _knowledge_layout leaves out (the folder itself, or an entry of its
        first two levels), as labels below community/; what they hold is neither listed nor imported (links_note).
        Reads the folder only."""
        root = self.knowledge_dir
        if root.is_symlink():
            return ["knowledge"]
        found: List[str] = []
        if not root.is_dir():
            return found
        try:
            for first in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
                if first.name.startswith("."):
                    continue
                if first.is_symlink():
                    found.append(f"knowledge/{first.name}")
                elif first.is_dir() and read_provenance(first) is None:
                    found += [f"knowledge/{first.name}/{second.name}" for second in sorted(first.iterdir())
                              if second.is_symlink() and not second.name.startswith(".")]
        except OSError:
            pass
        return found

    def links_note(self) -> str:
        """What the listings and Mojo say about ignored links ("" when there are none)."""
        links = self.ignored_links()
        if not links:
            return ""
        what = say("packs.links.folder") if links == ["knowledge"] else \
            say("packs.links.some", count=len(links), names=", ".join("community/" + link for link in links[:5]))
        return say("packs.links", what=what)

    def loose_knowledge(self) -> List[LooseKnowledge]:
        """Every loose knowledge file (DESIGN round 23 item 1): not imported until the person sorts it into a topic
        or target folder (prepare_sort). Reads the folder only."""
        found = []
        for path in self._knowledge_layout()[1]:
            try:
                size = path.stat().st_size
            except OSError:
                continue
            found.append(LooseKnowledge(path, path.relative_to(self.knowledge_dir).as_posix(), size))
        return found

    def knowledge_topics(self) -> List[str]:
        """The topic and target folders of community/knowledge/ (for the person's choice when sorting), sorted."""
        return sorted({folder.parent.name for folder, _ in self._knowledge_layout()[0]
                       if folder.parent != self.knowledge_dir}, key=str.casefold)

    def _knowledge_group(self, group: str, chosen: bool = False) -> Path:
        """The folder of a topic or target below community/knowledge/: the one there already (ignoring case, as
        Windows and macOS do), or the new one. PackError when that name is a pack installed before topic folders: it
        names that pack and the way out (uninstall it or install it again, which moves it into its topic folder);
        `chosen`: the person chose the topic here (sorting a loose file), so another name is a way out too."""
        root = self.knowledge_dir
        existing = next((p for p in (root.iterdir() if root.is_dir() else ())
                         if p.name.casefold() == group.casefold() and p.is_dir() and not p.is_symlink()), None)
        old = read_provenance(existing) if existing is not None else None
        if old is not None:
            raise PackError(say(
                "packs.group.taken_choose" if chosen else "packs.group.taken",
                group=say("sources.topic.target" if old.target else "sources.topic.topic", name=group),
                kind=old.kind, id=old.id, version=old.version, folder=existing)).with_steps("pack.remove")
        return existing or root / group

    def _knowledge_destination(self, pack_id: str, topic: Optional[str], target: Optional[str]) -> Path:
        """community/knowledge/<topic or target>/<pack id>; PackError when a knowledge pack of that name is installed
        already (pack names are unique across all topics: the knowledge base names a pack's excerpts by it), when
        something of that name is in the topic's folder already (refused before the person is asked, as for every
        other kind), or when the topic's folder is a pack installed before topic folders."""
        group = target or topic or derived_topic(pack_id)
        installed = self._knowledge_layout()[0]
        taken = next((folder for folder, _ in installed if folder.name.casefold() == pack_id.casefold()), None)
        if taken is not None:
            raise PackError(say("packs.exists.knowledge", folder=taken, name=taken.name, id=pack_id))
        folder = self._knowledge_group(group)
        if folder.is_dir() and any(p.name.casefold() == pack_id.casefold() for p in folder.iterdir()):
            raise PackError(say("packs.exists", folder=folder / pack_id, id=pack_id))
        return folder / pack_id

    def _knowledge_choice(self, topic: Optional[str], target: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
        """A topic or a target the person chose for knowledge (an export, a sorted file): exactly one, a valid name,
        and a target that exists here (its folder's name). Raises PackError with what to give."""
        topic = (topic or "").strip() or None
        target = (target or "").strip() or None
        if bool(topic) == bool(target):
            raise PackError(say("packs.belongs.one"))
        try:
            check_topic(topic or target or "")
        except ValueError as e:
            raise PackError(said_of(e)) from None
        if target:
            folder = self._target_folder(target) if re.fullmatch(ID_PATTERN, target) else None
            if folder is None:
                raise PackError(say("packs.belongs.no_target", target=target)).with_steps("hub.open")
            target = folder.name
        return topic, target

    def prepare_sort(self, name: str, *, topic: Optional[str] = None,
                     target: Optional[str] = None) -> PreparedInstall:
        """A loose knowledge file (its label from loose_knowledge) sorted into a topic or target folder, checked like
        an installed knowledge pack: copied into the quarantine as the pack's knowledge.json, the licence texts and the
        NOTICE its pages need written next to it (rag/pack_licences.py, as an export writes them), then the knowledge
        validator and the licence check (_validate). finish_install moves it into place (trust local), removes the
        loose file and imports its pages; discard keeps the loose file as it is. Raises PackError."""
        loose = next((item for item in self.loose_knowledge() if item.label == str(name or "").replace("\\", "/")),
                     None)
        if loose is None:
            raise PackError(say("packs.sort.unknown", file=name)).with_steps("knowledge.loose")
        topic, target = self._knowledge_choice(topic, target)
        if loose.size > MAX_PACK_BYTES:
            raise PackError(say("packs.sort.large", file=loose.label))
        data = loose.path.read_bytes()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            parsed = None
        if isinstance(parsed, dict) and parsed.get("swarm_encrypted"):
            raise PackError(say("packs.sort.swarm", file=loose.label))
        stem = loose.path.parent.name if loose.path.name == KNOWLEDGE_FILE else loose.path.stem
        base = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("._-")[:56] or "knowledge"
        try:   # the pack's folder name: never one Windows reserves for a device (aux, con, nul, ...)
            check_topic(base)
        except ValueError:
            base = f"{base}-knowledge"
        # a free name: no installed pack has it, nor anything in the folder it goes to (the file's own folder may be
        # there), so the move after the person's Yes is never refused
        taken = {folder.name.casefold() for folder, _ in self._knowledge_layout()[0]}
        group = self._knowledge_group(target or topic or "", chosen=True)
        if group.is_dir():
            taken |= {p.name.casefold() for p in group.iterdir()}
        pack_id, count = base, 1
        while pack_id.casefold() in taken:
            count += 1
            pack_id = f"{base}-{count}"
        destination = self._knowledge_destination(pack_id, topic, target)
        quarantine = self._new_quarantine("knowledge", pack_id)
        try:
            root = quarantine / "pack"
            root.mkdir()
            (root / KNOWLEDGE_FILE).write_bytes(data)
            notes: List[str] = []
            problems = self._check_knowledge(root)
            if not problems and isinstance(parsed, list):   # a pack that passed is a list of pages; the licence texts its full-text pages need, as an export writes them
                files = pack_licences.write(root, [e for e in parsed if isinstance(e, dict)])
                notes += files.notes()
            manifest = build_manifest(root, kind="knowledge", id=pack_id, version="1.0.0", author=LOOSE_AUTHOR,
                                      license="NOASSERTION", topic=topic, target=target)
            problems = problems or self._validate(manifest, root, notes)
            if problems:
                raise PackError(say("packs.sort.rejected", file=loose.label, problems=bullets(problems[:20])))
            prov = Provenance(kind="knowledge", id=pack_id, version="1.0.0", trust=TrustLevel.LOCAL.value,
                              source=f"{LOOSE_SOURCE}{loose.label}"[:1000],
                              pack_sha256=hashlib.sha256(data).hexdigest(),
                              content_sha256=manifest.content_sha256(), author=LOOSE_AUTHOR, installed_at=utc_now(),
                              topic=topic, target=target)
            pages = len(parsed) if isinstance(parsed, list) else 0
            notes.insert(0, say("packs.sort.pages", count=pages, group=belongs_text("knowledge", topic, target)))
            return PreparedInstall(manifest, TrustLevel.LOCAL, quarantine, destination, prov, notes, None,
                                   topic=topic, target=target, loose_file=loose.path, loose_label=loose.label,
                                   knowledge_pages=pages)
        except BaseException:
            remove_tree(quarantine)
            raise

    def listing(self, refresh: bool = False) -> Tuple[List[ZooItem], str]:
        """list_items() of the current index, and a note on which index was used (or why there is none)."""
        links = self.links_note()
        try:
            state = self.load_index(refresh)
        except PackError as e:
            return self.list_items(None), joined((say("packs.index.none", why=said_of(e)), links))
        note = state.note or say("packs.index.version", version=state.index.version,
                                 source=say(f"packs.index.{state.source}"))
        return self.list_items(state.index), joined((note, links))

    def list_items(self, index: Optional[CommunityIndex] = None) -> List[ZooItem]:
        """Index entries (latest version each) and installed packs, with their trust level. Installed packs are
        checked against the cached revocations when no index is given (also after its key expired)."""
        items: Dict[Tuple[str, str], ZooItem] = {}
        for entry in index.entries if index is not None else []:
            key = (entry.kind, entry.id.casefold())
            if key in items and _version_key(items[key].version) >= _version_key(entry.version):
                continue
            revoked = index.revocation(entry.kind, entry.id, entry.version, entry.sha256) if index is not None else None
            trust = TrustLevel.REVOKED if revoked else TrustLevel(entry.trust)
            items[key] = ZooItem(entry.kind, entry.id, entry.version, entry.title or entry.id, entry.author,
                                 entry.license, trust, revoked=revoked.reason if revoked else None, entry=entry,
                                 description=entry.description)
        revocations = index if index is not None else self.cached_index(revocations=True)
        for folder, prov in self.installed():
            found, reason = trust_of_folder(folder, revocations)
            trust = found or TrustLevel.LOCAL   # installed() lists folders with a provenance, which always has one
            item = items.setdefault((prov.kind, prov.id.casefold()), ZooItem(
                prov.kind, prov.id, prov.version, prov.id, prov.author, "", trust))
            item.installed_version, item.path = prov.version, folder
            if trust == TrustLevel.REVOKED:
                item.trust, item.revoked = trust, reason
        return sorted(items.values(), key=lambda i: (i.kind, i.id.casefold()))

    def details(self, pack_id: str, kind: Optional[str] = None) -> List[ZooDetails]:
        """Every entry `pack_id` (any case) of the cached index and the installed packs, only of `kind` when given,
        with an installed recipe's recipe.yml (`llm-cli zoo show`, the Community Hub's Details...). Reads only; an
        empty list when there is none."""
        found = []
        for item in self.list_items(self.cached_index()):
            if item.id.casefold() != str(pack_id).casefold() or (kind and item.kind != kind):
                continue
            recipe = item.path / RECIPE_FILE if item.kind == "recipe" and item.path else None
            text = recipe.read_text(encoding="utf-8") if recipe is not None and recipe.is_file() else None
            found.append(ZooDetails(item, text))
        return found

    def exportable_targets(self) -> List[str]:
        """The target ids in the targets folder that `llm-cli zoo export target` can be asked for (a folder with a
        target.yml; the template and hidden folders left out), sorted. An installed community pack is listed too: the
        export refuses it with the reason (its author shares it already)."""
        names = {p.name for root in self._target_roots() if root.is_dir() for p in root.iterdir()
                 if p.is_dir() and not p.is_symlink() and not p.name.startswith((".", "_"))
                 and re.fullmatch(ID_PATTERN, p.name) and (p / "target.yml").is_file()}
        return sorted(names, key=str.casefold)

    def exportable_blocks(self) -> List[str]:
        """The person's own board bundle blocks in community/blocks/ (a folder with block.yml and no provenance: an
        installed pack is its author's to share), sorted: what `llm-cli zoo export block` can be asked for."""
        from orchestrator.Core.community_pack import PROVENANCE_NAME
        if not self.blocks_dir.is_dir():
            return []
        return sorted((p.name for p in self.blocks_dir.iterdir()
                       if p.is_dir() and not p.is_symlink() and not p.name.startswith((".", "_"))
                       and re.fullmatch(ID_PATTERN, p.name) and (p / "block.yml").is_file()
                       and not (p / PROVENANCE_NAME).exists()), key=str.casefold)

    # --- install ----------------------------------------------------------------------------------------------
    def _new_quarantine(self, kind: str, pack_id: str) -> Path:
        # Inside the install folder, so the final rename stays on one file system (atomic).
        folder = ensure_directory(self._install_root(kind) / ".quarantine")
        return Path(tempfile.mkdtemp(prefix=f"{pack_id}.", dir=folder))

    def prepare_install(self, kind: str, pack_id: str, progress=None) -> PreparedInstall:
        """Downloads the pack the index pins and checks it in quarantine."""
        if kind not in KINDS or not re.fullmatch(ID_PATTERN, str(pack_id)):
            raise PackError(say("packs.id.invalid", kind=kind, id=repr(pack_id)))
        # The download needs the network anyway: always the current index, so a revocation is never missed.
        state = self.load_index(refresh=True)
        if state.source != "fetched":
            raise PackError(say("packs.index.not_updated", why=state.note))
        entry = state.index.latest(kind, pack_id)
        if entry is None:
            raise PackError(say("packs.index.no_pack", kind=kind, id=pack_id))
        revoked = state.index.revocation(kind, entry.id, entry.version, entry.sha256)
        if revoked is not None:
            raise PackError(say("packs.revoked.pack", kind=kind, id=entry.id, version=entry.version,
                                why=revoked.reason))
        quarantine = self._new_quarantine(kind, entry.id)
        try:
            archive = self._downloads().fetch(entry.url, quarantine / "pack.zip", entry.size, entry.sha256, progress)
            prepared = self._prepare(archive, quarantine, TrustLevel(entry.trust), entry.url, state.index,
                                     expected=(kind, entry.id, entry.version))
            m = prepared.manifest
            if (entry.topic or entry.target) and (entry.topic, entry.target) != (m.topic, m.target):
                # the listing said where it belongs before the download: the pack must say the same
                raise PackError(say("packs.index.belongs", entry=entry.belongs(),
                                    pack=belongs_text(m.kind, m.topic, m.target)))
            return prepared
        except BaseException as e:
            remove_tree(quarantine)
            if isinstance(e, DownloadError):   # a disk refusal keeps its numbers for the Community Hub (A4)
                raise with_reason(PackError(said_of(e)), e) from None
            raise

    def prepare_install_file(self, path: Path, *, identity=None, passphrase: Optional[str] = None,
                             trusted_senders=None) -> PreparedInstall:
        """A pack from a file, or an encrypted pack shared privately (opened with the passphrase if one is given,
        otherwise with identity or your own age identity). Its trust comes from the cached index when the index
        lists its sha256; otherwise it is local."""
        path = Path(path)
        if path.stat().st_size > MAX_PACK_BYTES + 2 * 1024 * 1024:
            raise PackError(say("packs.file.large", file=path.name))
        data = path.read_bytes()
        sender = None
        if is_encrypted_pack(data):
            # Your own age identity is read (and made on first use) only for a pack encrypted to keys, after its
            # signature was checked: a passphrase pack opened without the passphrase asks for it.
            # With the vault in the store service the pack's payload is opened there (part 3e-2): the identity
            # never comes into this process.
            from orchestrator.Core.person_keys import user_keys
            from orchestrator.Core.secret_send import in_service
            own = passphrase is None and identity is None
            secrets = self._secrets() if own else None
            if own and in_service(secrets):
                data, sender = decrypt_pack(data, passphrase=passphrase, trusted_senders=trusted_senders,
                                            opener=user_keys(secrets).decrypt)
            else:
                own_identity = UserKeys(secrets).age_identity if own else None
                data, sender = decrypt_pack(data, identity=identity, passphrase=passphrase,
                                            trusted_senders=trusted_senders, identity_loader=own_identity)
        elif trusted_senders is not None:
            raise PackError(say("packs.senders.plain"))
        try:
            index = self.load_index().index  # updated when older than a day, for the latest revocations
        except PackError:  # offline, no index configured, or a download that does not verify
            index = self.cached_index()
        digest = hashlib.sha256(data).hexdigest()
        entry = index.by_sha256(digest) if index else None
        probe = read_manifest(data)
        revoked = index.revocation(probe.kind, probe.id, probe.version, digest) if index else None
        if revoked is not None:
            raise PackError(say("packs.revoked.pack", kind=probe.kind, id=probe.id, version=probe.version,
                                why=revoked.reason))
        quarantine = self._new_quarantine(probe.kind, probe.id)
        try:
            archive = quarantine / "pack.zip"
            archive.write_bytes(data)
            trust = TrustLevel(entry.trust) if entry else TrustLevel.LOCAL
            return self._prepare(archive, quarantine, trust, path.name, index if entry else None, sender=sender,
                                 expected=(entry.kind, entry.id, entry.version) if entry else None)
        except BaseException:
            remove_tree(quarantine)
            raise

    def _prepare(self, archive: Path, quarantine: Path, trust: TrustLevel, source: str,
                 index: Optional[CommunityIndex], expected: Optional[tuple] = None,
                 sender: Optional[str] = None) -> PreparedInstall:
        contents = read_pack(archive, quarantine / "pack")
        m = contents.manifest
        if expected is not None and (m.kind, m.id.casefold(), m.version) != (expected[0], expected[1].casefold(),
                                                                              expected[2]):
            raise PackError(say("packs.index.differs"))
        notes = [n for n in (self._author_note(m, contents.signature),
                             say("packs.author.sent", signer=sender) if sender else None) if n]
        problems = self._validate(m, quarantine / "pack", notes)
        if problems:
            raise PackError(say("packs.rejected", kind=m.kind, id=m.id, problems=bullets(problems[:20])))
        root = self._install_root(m.kind)
        topic, target, from_id, pages = None, None, False, 0
        if m.kind == "knowledge":
            # Its topic or target folder; a pack made before topics names neither: its id, which installing confirms
            topic, target = m.topic, m.target
            if not (topic or target):
                topic, from_id = derived_topic(m.id), True
            destination = self._knowledge_destination(m.id, topic, target)
            if target and self._target_folder(target) is None:
                notes.append(say("packs.note.target_missing", target=target))
            pages = _count_pages(quarantine / "pack" / KNOWLEDGE_FILE)
        else:
            if any(p.name.casefold() == m.id.casefold() for p in root.iterdir() if p.name != ".quarantine"):
                raise PackError(say("packs.exists.version", folder=root / m.id, id=m.id, version=m.version))
            destination = root / m.id
        if m.kind == "target":
            from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
            pages = _count_pages(quarantine / "pack" / KNOWLEDGE_SNAPSHOT)
            if pages:
                notes.append(say("packs.note.snapshot", count=pages, target=m.id))
            # Target names resolve to the first match ignoring case (G43): a pack never captures another target's
            # name, also not with other separators (my_board next to My-Board).
            from orchestrator.Core.module_generator import target_name_collision
            names = [m.id]
            try:
                meta = (yaml.safe_load((quarantine / "pack" / "target.yml").read_text(encoding="utf-8")) or {})
                declared = (meta.get("metadata") or {}).get("id") if isinstance(meta, dict) else None
                if isinstance(declared, str) and declared:
                    names.append(declared)
            except (OSError, yaml.YAMLError, AttributeError):
                pass
            taken = target_name_collision([root, *self._target_roots()], *names)
            if taken is not None:
                raise PackError(say("packs.target.taken", id=m.id, existing=taken))
        signature = contents.signature
        checked = signature is not None and signature.pubkey is not None  # verified in _author_note
        if trust is TrustLevel.REVOKED:   # the callers give an index entry's trust or local, never this one
            raise PackError(say("packs.revoked.not_installed", id=m.id))
        prov = Provenance(kind=m.kind, id=m.id, version=m.version, trust=trust.value, source=source[:1000],
                          pack_sha256=sha256_file(archive),  # in pieces: an archive may have 512 MB
                          content_sha256=m.content_sha256(), index_version=index.version if index else None,
                          author=m.author, signer=signature.key_id if checked else None, sender=sender,
                          installed_at=utc_now(), topic=topic, target=target)
        return PreparedInstall(m, trust, quarantine, destination, prov, notes,
                               signature.pubkey if checked else None, topic=topic, target=target,
                               topic_from_id=from_id, knowledge_pages=pages)

    def _author_note(self, manifest: PackManifest, signature: Optional[PackSignature]) -> Optional[str]:
        """Author signatures are provenance: checked when the public key is included, the public key pinned per
        author on first use (finish_install) and a different key reported."""
        if signature is None:
            return say("packs.author.none")
        key = signature.embedded_key()
        if key is None:
            return say("packs.author.unchecked", signer=signature.key_id)
        verify_manifest(manifest, signature, [key])  # a broken signature means a changed pack: refused
        try:
            pinned = self._authors().get(manifest.author)
        except AuthorKeysDamaged:
            return (say("packs.author.store", signer=signature.key_id, file=AUTHORS_FILE, author=manifest.author))
        if pinned and pinned != signature.pubkey:  # the whole key: a 64-bit key id can be matched on purpose
            return (say("packs.author.other", signer=signature.key_id, author=manifest.author))
        return say("packs.author.signed" if pinned else "packs.author.first", signer=signature.key_id)

    def _authors(self) -> Dict[str, str]:
        """The pinned author keys ({} when none was pinned yet). A store that exists but cannot be read is never
        taken for an empty one (the next pin would overwrite every key pinned on first use): it is kept as
        authors.json.bad and AuthorKeysDamaged is raised."""
        path = self.cache_dir / AUTHORS_FILE
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:  # unreadable, or not text
            self._keep_damaged(path)
            raise AuthorKeysDamaged(f"{AUTHORS_FILE} cannot be read ({type(e).__name__})") from None
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in data.items()):
            self._keep_damaged(path)
            raise AuthorKeysDamaged(f"{AUTHORS_FILE} is damaged (not a map of author names to keys)")
        return dict(data)

    def _keep_damaged(self, path: Path) -> None:
        """A copy of a damaged key store next to it (authors.json.bad; an older, different copy is kept too, as
        authors.json.<time>.bad). The same damage is kept once: an install reads the store twice (the summary, then
        the pin), and a copy named by the time alone was made again when the second read fell into the next second."""
        bad = path.with_name(path.name + ".bad")
        try:
            if bad.exists():
                damage = path.read_bytes()
                if any(old.read_bytes() == damage for old in path.parent.glob(f"{path.name}*.bad") if old.is_file()):
                    return
                stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
                bad = path.with_name(f"{path.name}.{stamp}.bad")
                count = 1
                while bad.exists():   # another damage in the same second: never overwrite a kept copy
                    count += 1
                    bad = path.with_name(f"{path.name}.{stamp}-{count}.bad")
            shutil.copy2(path, bad)
            self.logger.warning(f"The store of pinned author keys is damaged; a copy is kept as {bad.name}.")
        except OSError as e:
            self.logger.warning(f"The damaged store of pinned author keys could not be copied: {e}")

    def _validate(self, manifest: PackManifest, root: Path, notes: List[str], exporting: bool = False) -> List[str]:
        """The problems of a pack in `root` (empty: none); notes for the person's summary. exporting: the export's own
        check, whose summary names the licence texts already (no second note about them)."""
        from orchestrator.Core.module_generator import validate_target_folder
        names = {f.path for f in manifest.files}
        licence_notes = [] if exporting else notes
        if manifest.kind == "target":
            # Its knowledge snapshot reaches the recipient's knowledge base: the knowledge pack's validator too
            from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
            snapshot = self._check_knowledge(root, KNOWLEDGE_SNAPSHOT) if (root / KNOWLEDGE_SNAPSHOT).exists() else []
            if not exporting:   # the export names it from the target's own folder (_stage_target)
                self._own_runner_note(root, notes)
            return (validate_target_folder(root) + snapshot
                    + self._check_licence_files(root, "target", licence_notes))
        if manifest.kind == "block":   # a board bundle building block: block.yml and its guide, checked as a block
            from orchestrator.runtime.bundle.blocks import check_block_folder
            return check_block_folder(root)
        allowed = {RECIPE_FILE if manifest.kind == "recipe" else KNOWLEDGE_FILE, "README.md"}
        if manifest.kind == "knowledge":   # the licence texts and the NOTICE its pages need (_check_licence_files)
            allowed |= {licence_texts.NOTICE_NAME} | {n for n in names if n.startswith(licence_texts.LICENSES_DIR + "/")}
        problems = [say("packs.file.not_allowed", file=name, kind=manifest.kind) for name in sorted(names - allowed)]
        if manifest.kind == "recipe":
            return problems + self._check_recipe(root, manifest, notes)
        knowledge = self._check_knowledge(root)
        return problems + knowledge + ([] if knowledge else self._check_licence_files(root, "knowledge",
                                                                                    licence_notes))

    @staticmethod
    def _check_licence_files(root: Path, kind: str, notes: List[str]) -> List[str]:
        """The licence texts and the NOTICE of a knowledge pack, or of a target pack's knowledge snapshot
        (pack_licences.check): its problems; a note names the texts kept with the pack."""
        from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
        rel = KNOWLEDGE_FILE if kind == "knowledge" else KNOWLEDGE_SNAPSHOT
        path = Path(root) / rel
        try:
            entries = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        except (OSError, ValueError, UnicodeDecodeError):
            entries = None
        if not isinstance(entries, list):
            # No pages to check (a knowledge pack's file: _check_knowledge says why); the licence texts next to it are
            # still checked, so a text that is not the canonical one never comes in with a target pack.
            entries = []
        folder = path.parent
        prefix = "" if folder == Path(root) else f"{folder.relative_to(root).as_posix()}/"
        problems, found = pack_licences.check(folder, [e for e in entries if isinstance(e, dict)], prefix)
        notes += found
        return problems

    @staticmethod
    def _own_runner_note(folder: Path, notes: List[str]) -> None:
        """A target that ships its own stage runner (modules/build.sh, modules/stage_user.sh): no build runs it, the
        framework's runtime layer does; the person's summary says so (runtime_layer.own_runner_note)."""
        from orchestrator.Core.runtime_layer import own_runner_note
        note = own_runner_note(folder)
        if note and note not in notes:
            notes.append(note)

    def _target_folder(self, target_id: str) -> Optional[Path]:
        return next((p for root in self._target_roots() if root.is_dir() for p in root.iterdir()
                     if p.name.casefold() == target_id.casefold() and p.is_dir() and not p.is_symlink()), None)

    def _check_recipe(self, root: Path, manifest: PackManifest, notes: List[str]) -> List[str]:
        from orchestrator.Core.recipe_optimization import RecipeFormatError
        from orchestrator.schemas.targets import TargetCapabilities
        try:
            recipe = read_recipe(root)
        except FileNotFoundError:
            return [say("packs.file.missing", file=RECIPE_FILE)]
        except RecipeFormatError as e:   # a later format: the sentence names the llmcf version it needs
            return [say("packs.file", file=RECIPE_FILE, why=said_of(e))]
        except (yaml.YAMLError, ValidationError) as e:
            return [say("packs.file.invalid", file=RECIPE_FILE, why=str(e).splitlines()[0][:200])]
        problems: List[str] = []
        if recipe.id != manifest.id:
            problems.append(say("packs.recipe.id", file=RECIPE_FILE, id=recipe.id))
        folder = self._target_folder(recipe.target.id)
        if folder is None:
            notes.append(say("packs.note.recipe_target", target=recipe.target.id))
            return problems
        try:
            caps = TargetCapabilities.model_validate((yaml.safe_load((folder / "target.yml").read_text(
                encoding="utf-8")) or {}).get("capabilities"))
            problems += recipe.check_target(caps)
        except (OSError, yaml.YAMLError, ValidationError, AttributeError):
            notes.append(say("packs.note.recipe_unchecked", target=recipe.target.id))
        try:
            if not same_content(folder, recipe.target.pack_sha256):
                notes.append(say("packs.note.recipe_differs", target=recipe.target.id))
        except (PackError, OSError):
            pass
        return problems

    @staticmethod
    def _check_knowledge(root: Path, rel: str = KNOWLEDGE_FILE) -> List[str]:
        """The knowledge validator: `rel` below root (a knowledge pack's knowledge.json, a target pack's knowledge
        snapshot, a loose file being sorted) is a list of {source, content, metadata} pages, each with its source."""
        path = Path(root).joinpath(*rel.split("/"))
        try:
            if path.is_symlink():
                return [say("packs.file.is_link", file=rel)]
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return [say("packs.file.missing", file=rel)]
        except (OSError, ValueError, UnicodeDecodeError):
            return [say("packs.file.no_json", file=rel)]
        # Every page keeps where it came from: shared knowledge is never without its source.
        good = isinstance(data, list) and all(
            isinstance(e, dict) and isinstance(e.get("source"), str) and e["source"].strip()
            and isinstance(e.get("content"), str) and isinstance(e.get("metadata", {}), dict) for e in data)
        return [] if good else [say("packs.file.no_pages", file=rel, fields="{source, content, metadata}")]

    def finish_install(self, prepared: PreparedInstall) -> Path:
        """Moves the checked pack into place (atomic rename) with its provenance; the quarantine is removed."""
        try:
            pack = prepared.quarantine / "pack"
            # The pack's digest with the modes as this file system keeps them (the same file system as the
            # destination), kept where it is not the pack's own (Windows: no execute bit); the files' contents stay
            # the manifest's, so a file changed later still makes the installed pack "changed"
            try:
                local = local_sha256(pack, prepared.manifest)
            except PackError:   # never a reason to refuse an install that was checked (read_pack wrote no link)
                local = None
            if local and local != prepared.provenance.content_sha256:
                prepared.provenance = prepared.provenance.model_copy(update={"local_sha256": local})
            (pack / PROVENANCE_NAME).write_text(prepared.provenance.to_json(), encoding="utf-8")
            dest = prepared.destination
            if prepared.manifest.kind == "knowledge":
                # its topic or target folder; a pack name is unique across all of them
                self._knowledge_destination(dest.name, prepared.topic, prepared.target)
                ensure_directory(dest.parent)
            if any(p.name.casefold() == dest.name.casefold() for p in dest.parent.iterdir()):
                raise PackError(say("packs.exists.dest", folder=dest))
            os.rename(pack, dest)  # never merges into an existing folder
        finally:
            remove_tree(prepared.quarantine)
        if prepared.author_key:
            self._pin_author(prepared.manifest.author, prepared.author_key)
        if prepared.loose_file is not None:
            self._remove_sorted(prepared)
        if prepared.manifest.kind == "knowledge":
            # The marker of an earlier version (its folder was deleted to remove it) would skip this one.
            (self.knowledge_dir / f"{dest.name}.imported").unlink(missing_ok=True)
            self.sync_knowledge_base()
            self.last_sync_problem = self._waits(dest)
        elif prepared.manifest.kind == "target":
            (self.knowledge_dir / TARGET_MARKERS / f"{dest.name}.imported").unlink(missing_ok=True)
            if prepared.knowledge_pages:   # its knowledge snapshot, under its target
                self.sync_knowledge_base()
                self.last_sync_problem = self._waits(dest)
        return dest

    def _waits(self, folder: Path) -> str:
        """After an import: why the pack installed in `folder` is not (completely) in the knowledge base: the snapshot
        taken first did not fit (then no pack was imported), or that pack's own reason; "" when it is in. Another pack
        that waits is not this pack's problem (sync_knowledge_base names every one when the knowledge base starts)."""
        if self.last_sync_no_room:
            return self.last_sync_problem
        return self.last_sync_waiting.get(_folder_key(folder), "")

    def _remove_sorted(self, prepared: PreparedInstall) -> None:
        """The loose file a sort moved into its pack folder: removed when it is still the file that was checked (it is
        the pack's knowledge.json now), and its folder when that is left empty. A file changed meanwhile stays, and so
        does the file when its copy in the pack folder is not the checked one."""
        loose = prepared.loose_file
        if loose is None:   # a pack that was not sorted from a loose file
            return
        try:
            if sha256_file(prepared.destination / KNOWLEDGE_FILE) != prepared.provenance.pack_sha256:
                self.logger.warning(f"{prepared.loose_label} was not removed: its copy in the pack folder is not the "
                                    "checked file.")
                return
            if sha256_file(loose) != prepared.provenance.pack_sha256:
                self.logger.warning(f"{prepared.loose_label} changed after it was checked; it stays where it is.")
                return
            loose.unlink()
            parent = loose.parent
            if parent != self.knowledge_dir and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
        except OSError as e:
            self.logger.warning(f"{prepared.loose_label} was sorted but could not be removed: {e}")

    def _pin_author(self, author: str, pubkey: str) -> None:
        """Pins an author's public key on first use. The GUI, the CLI and another CLI call may install at the same
        time: read and write under the shared lock, so no process drops a key another one pinned."""
        target = self.cache_dir / AUTHORS_FILE
        with file_lock(self.cache_dir / "authors.json.lock"):
            try:
                authors = self._authors()
            except AuthorKeysDamaged as e:
                # Refused rather than starting a new store: every key pinned on first use would be lost.
                self.logger.warning(f"The key of author '{author}' was not pinned: {e} (kept as {AUTHORS_FILE}.bad). "
                                    f"Repair or remove {AUTHORS_FILE} in the community cache folder; until then no "
                                    "author key is pinned.")
                return
            if author in authors:
                return
            authors[author] = pubkey
            tmp = self.cache_dir / f".authors.json.{os.getpid()}.tmp"
            tmp.write_text(json.dumps(authors, indent=2), encoding="utf-8")
            os.replace(tmp, target)  # readers without the lock never see half a file

    @staticmethod
    def discard(prepared: PreparedInstall) -> None:
        remove_tree(prepared.quarantine)

    # --- uninstall ----------------------------------------------------------------------------------------------
    def _installed_pack(self, kind: str, pack_id: str) -> Tuple[Path, Provenance]:
        found = next(((folder, prov) for folder, prov in self.installed()
                      if prov.kind == kind and prov.id.casefold() == str(pack_id).casefold()), None)
        if found is None:
            raise PackError(say("packs.not_installed", kind=kind, id=pack_id)).with_steps("hub.open")
        return found

    def _pack_knowledge(self, folder: Path, prov: Provenance) -> Tuple[Optional[str], List[Path]]:
        """(the holder of an installed pack's excerpts or None, its import markers that exist): a knowledge pack's,
        or a target pack's knowledge snapshot's."""
        from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
        if prov.kind == "knowledge":
            holder, base = folder.name, self.knowledge_dir / folder.name
        elif prov.kind == "target" and (folder / KNOWLEDGE_SNAPSHOT).is_file():
            holder, base = f"{TARGET_ORIGIN}{folder.name}", self.knowledge_dir / TARGET_MARKERS / folder.name
        else:
            return None, []
        markers = [base.with_name(base.name + suffix) for suffix in (".imported", ".snapshotted")]
        return holder, [m for m in markers if m.is_file() and not m.is_symlink()]

    def uninstall_plan(self, kind: str, pack_id: str, rag_manager=None,
                       mode_offered: Sequence["DeletionMode"] = ("trash", "permanent")):
        """What uninstalling an installed pack (knowledge, target or recipe) deletes, as the person sees it before
        anything goes (Core/deletion.py): its folder with its provenance, its import markers, and, said with the
        folder, the excerpts only it holds in the knowledge base (those another pack or your own crawl also holds
        stay). A pack whose pages are in the knowledge base is refused while the knowledge base is off: its excerpts
        must go with it. Raises PackError."""
        from orchestrator.Core.deletion import plan_of
        from orchestrator.Core.trash import tree_size
        from orchestrator.tools.spec import DeletionItem
        folder, prov = self._installed_pack(kind, pack_id)
        holder, markers = self._pack_knowledge(folder, prov)
        what = say("listed.pack.what", kind=kind, id=prov.id, version=prov.version)
        if holder is not None:
            if rag_manager is None and hasattr(self.framework, "get_component"):
                rag_manager = self.framework.get_component("rag_manager")
            if rag_manager is None or not callable(getattr(rag_manager, "holding", None)):
                raise PackError(say("packs.base.off", kind=kind, id=prov.id))
            try:
                held = rag_manager.holding(holder)
            except Exception as e:  # noqa: BLE001 - the knowledge base's own words can name its folder
                raise PackError(say("packs.base.unread", why=type(e).__name__)) from None
            what = say("listed.pack.held", text=what, alone=held["alone"], pages=held["alone_pages"],
                       shared=held["shared"])
        items = [DeletionItem(kind="pack",
                              speaking_name=say("listed.pack", kind=kind, id=prov.id, version=prov.version),
                              full_path=str(folder), file_name=folder.name, size_bytes=tree_size(folder), what=what)]
        items += [DeletionItem(kind="pack",
                               speaking_name=say("listed.pack.note", kind=kind, id=prov.id, note=m.suffix[1:]),
                               full_path=str(m), file_name=m.name, size_bytes=tree_size(m),
                               what=say("listed.pack.note.what"))
                  for m in markers]
        return plan_of(items, tuple(mode_offered))

    def uninstall(self, kind: str, pack_id: str, accepted, trash=None, audit=None, rag_manager=None):
        """Uninstalls exactly the plan the person accepted (uninstall_plan; Core/deletion.py): the plan is built again
        and must be the accepted one (PlanChanged otherwise: nothing is deleted), the deletion is audited before
        anything goes, the folder and the import notes go to the trash (Core/trash.py) or for good, and the pack lets go
        of its excerpts in the knowledge base (RAGManager.release_holder: those another pack or your crawl holds stay).
        Only the person (PermissionError otherwise). Returns a deletion.DeletionResult."""
        from orchestrator.Core.deletion import DeletionResult, note_kept, require_person, require_same
        accepted = require_person(accepted)
        if rag_manager is None and hasattr(self.framework, "get_component"):
            rag_manager = self.framework.get_component("rag_manager")
        try:
            current = self.uninstall_plan(kind, pack_id, rag_manager, accepted.plan.mode_offered)
        except PackError:
            current = None
        require_same(accepted, current, say("listed.list.pack", kind=kind, id=pack_id))
        if accepted.mode == "trash" and trash is None:
            raise RuntimeError(say("packs.un.no_trash"))
        if audit is None or not callable(getattr(audit, "record", None)):
            raise RuntimeError(say("packs.un.no_audit"))
        folder, prov = self._installed_pack(kind, pack_id)
        holder, _markers = self._pack_knowledge(folder, prov)
        try:
            audit.record(accepted.actor, "community", "framework", "person", "pack_uninstalled", approved=True,
                         arguments={"kind": kind, "pack_id": prov.id, "version": prov.version,
                                    "bytes": accepted.plan.total_bytes, "mode": accepted.mode},
                         detail=f"{kind} pack {prov.id} " + ("moved to the trash" if accepted.mode == "trash"
                                                             else "deleted for good"),
                         extra=accepted.audit_extra())
        except Exception:  # noqa: BLE001 - the reason could name a host path
            raise RuntimeError(say("packs.un.unrecorded")) from None
        result = DeletionResult()
        root = self._install_root(kind)
        for item in accepted.plan.items:
            path = Path(item.full_path)
            base = root if path == folder else self.knowledge_dir
            try:
                if accepted.mode == "trash" and trash is not None:   # checked above: trash mode needs the trash
                    entry = trash.move("pack", path, base, "knowledge" if base == self.knowledge_dir else kind,
                                       item.speaking_name, accepted, accepted.actor)
                    result.trash_ids.append(entry.id)
                else:
                    if path.is_symlink():
                        raise OSError("a link")
                    if note_kept(result, item.speaking_name, path, remove_tree(path)):
                        continue   # something stays: kept, with its paths for the person
                    result.freed_bytes += item.size_bytes
            except Exception as e:  # noqa: BLE001 - that item stays and is reported
                result.failed.append((item.speaking_name, type(e).__name__ if isinstance(e, OSError) else said_of(e)))
                continue
            result.done.append(item.speaking_name)
        if holder is not None and not folder.exists():   # the pack is gone: its hold on its excerpts goes too
            if rag_manager is None:
                result.failed.append((say("packs.excerpts", kind=kind, id=prov.id),
                                      say("packs.excerpts.no_base")))
            elif not rag_manager.release_holder(holder):
                result.failed.append((say("packs.excerpts", kind=kind, id=prov.id),
                                      say("packs.excerpts.unwritten")))
            else:
                # the pack's import notes may come back from the trash with it: this note makes the next import
                # store its pages again, since they left the knowledge base now
                note = self._released_note(holder)
                try:
                    from orchestrator.utils.atomic import write_file
                    ensure_directory(note.parent)
                    write_file(note, datetime.now().isoformat())   # never a cut note after a crash
                except OSError as e:
                    self.logger.warning(f"Could not note that {kind} pack {prov.id} left the knowledge base: {e}")
                self._reimport_shared(rag_manager, getattr(rag_manager, "last_released", None) or (), holder)
        return result

    def _released_note(self, origin: str) -> Path:
        """The note an uninstall leaves for a pack whose excerpts left the knowledge base (`origin`: its holder): while
        it is there, the pack's import note does not count, so a pack restored from the trash with its notes is
        imported again; the import removes it."""
        if origin.startswith(TARGET_ORIGIN):
            return self.knowledge_dir / TARGET_MARKERS / f"{origin[len(TARGET_ORIGIN):]}.released"
        return self.knowledge_dir / f"{origin}.released"

    # --- verify -----------------------------------------------------------------------------------------------
    def verify_installed(self) -> List[Tuple[Path, Provenance, Optional[TrustLevel], List[str]]]:
        """Each installed pack with its trust and problems: revoked, changed since it was installed, or licence files
        that do not match its pages (pack_licences.check)."""
        index = self.cached_index(revocations=True)
        results = []
        for folder, prov in self.installed():
            trust, reason = trust_of_folder(folder, index)
            problems: List[str] = [say("packs.is_revoked", why=reason)] if trust == TrustLevel.REVOKED else []
            try:
                if not prov.installed_unchanged(tree_sha256(folder)):
                    problems.append(say(CHANGED))
            except PackError as e:
                problems.append(said_of(e))
            if prov.kind in ("knowledge", "target"):   # its licence texts and NOTICE (pack_licences.check)
                problems += self._check_licence_files(folder, prov.kind, [])
            results.append((folder, prov, trust, problems))
        return results

    def verify_file(self, path: Path) -> Tuple[PackManifest, List[str]]:
        """Checks a pack file without installing it (community repository CI): format, hashes, the validators
        and the privacy scrub. Returns the manifest and the problems (empty: the pack is acceptable)."""
        work = Path(tempfile.mkdtemp(prefix="lcf-verify-"))
        try:
            contents = read_pack(Path(path), work / "pack")
            notes: List[str] = []
            problems = self._validate(contents.manifest, work / "pack", notes)
            embedded = contents.signature.embedded_key() if contents.signature is not None else None
            if contents.signature is not None and embedded is not None:
                verify_manifest(contents.manifest, contents.signature, [embedded])
            for rel, file in list_files(work / "pack"):
                if licence_texts.canonical_file(rel, file.read_bytes()):
                    continue  # a canonical licence text is checked byte for byte instead (_check_licence_files)
                text = file.read_text(encoding="utf-8", errors="replace")
                if scrub(text, words=contents.manifest.kind != "knowledge") != text:
                    problems.append(say("packs.file.personal", file=rel))
                elif contents.manifest.kind != "knowledge":
                    private = export_review.findings(text)
                    if private:
                        what = sorted({f.kind for f in private})
                        problems.append(say("packs.file.private", file=rel, line=private[0].line,
                                            kinds=joined((say(f"packs.private.{kind}") for kind in what),
                                                         by="comma")))
            return contents.manifest, problems
        finally:
            remove_tree(work)

    # --- export -----------------------------------------------------------------------------------------------
    def _secrets(self):
        sm = getattr(self.framework, "secrets_manager", None)
        if sm is None and hasattr(self.framework, "get_component"):
            sm = self.framework.get_component("secrets_manager")
        return sm

    def export_pack(self, kind: str, source: Optional[str] = None, *, author: str, license: Optional[str] = None,
                    pack_id: Optional[str] = None, model_license: str = "unknown",
                    root_urls: Optional[Iterable[str]] = None, recipients: Sequence = (),
                    passphrase: Optional[str] = None, out_dir: Optional[Path] = None,
                    topic: Optional[str] = None, target: Optional[str] = None,
                    accept_proposals: bool = False) -> ExportResult:
        """A scrubbed pack signed with your key: kind target (source: target id), recipe (source: a build's
        build_info.json) or knowledge (optionally only the pages of root_urls). With recipients or a passphrase
        it is encrypted for private sharing. Nothing is uploaded. The licence defaults to MIT for your own work;
        knowledge holds other people's pages, so it is NOASSERTION there, every page keeps its source, and a page goes
        in with its full text only where its licence allows it (share_pages; the result lists every page). A knowledge
        pack names the topic or the target its pages belong to (exactly one; a target must exist here)."""
        if kind not in KINDS:
            raise PackError(say("packs.kind.unknown", kind=repr(kind)))
        if kind == "knowledge":
            topic, target = self._knowledge_choice(topic, target)
        elif topic or target:
            raise PackError(say("packs.belongs.kind", kind=kind))
        license = license or ("NOASSERTION" if kind == "knowledge" else "MIT")
        out_dir = ensure_directory(Path(out_dir) if out_dir else self.contributions_dir)
        staging = Path(tempfile.mkdtemp(prefix=".export-", dir=out_dir))
        root, notes, shares, texts = staging / "pack", [], [], []
        try:
            root.mkdir()
            version = "1.0.0"
            if kind == "target":
                pack_id, version = self._stage_target(str(source or ""), root, notes, shares, texts)
            elif kind == "recipe":
                pack_id = self._stage_recipe(Path(str(source or "")), root, author, model_license, notes)
            elif kind == "block":
                pack_id, version = self._stage_block(str(source or ""), root, notes)
            else:
                pack_id = pack_id or f"knowledge-{datetime.now():%Y%m%d}"
                pages, left_out, shares = self.knowledge_share(root_urls)
                if left_out:
                    notes.append(say("packs.note.left_out", count=left_out))
                if not pages:
                    raise PackError(say("packs.base.nothing"))
                (root / KNOWLEDGE_FILE).write_text(json.dumps(pages, indent=2), encoding="utf-8")
                files = pack_licences.write(root, pages)
                texts += files.texts
                notes.append(say("packs.note.sources"))
                notes.append(share_counts(shares))
                notes += files.notes()
                notes.append(say("packs.note.belongs", group=belongs_text(kind, topic, target)))
            changes = self._scrub_tree(root, review=kind != "knowledge", accept=accept_proposals)
            manifest = build_manifest(root, kind=kind, id=pack_id, version=version, author=author, license=license,
                                      topic=topic, target=target)
            problems = self._validate(manifest, root, notes, exporting=True)
            if problems:
                raise PackError(say("packs.would_reject", problems=bullets(problems[:20])))
            from orchestrator.Core.person_keys import user_keys
            key = user_keys(self._secrets()).signing_key()   # the vault's, or the one in the store service
            signature = sign_manifest(manifest, key)
            data = write_pack(root, manifest, signature)
            encrypted = bool(recipients) or passphrase is not None
            if encrypted:
                data = encrypt_pack(data, sender=key, recipients=recipients, passphrase=passphrase)
            name = f"{kind}-{pack_id}-{version}.lcfpack" if encrypted else f"contribution-{kind}-{pack_id}-{version}.zip"
            out = out_dir / name
            tmp = staging / name
            tmp.write_bytes(data)
            os.replace(tmp, out)
            return ExportResult(out, manifest, signature.key_id, changes, notes, encrypted, shares, texts)
        finally:
            remove_tree(staging)

    def _stage_block(self, block_id: str, root: Path, notes: List[str]) -> Tuple[str, str]:
        """The person's own board bundle block (community/blocks/<id>) into the export folder: block.yml and its
        guide; its id and version from block.yml."""
        from orchestrator.runtime.bundle.blocks import BLOCK_FILE, GUIDE_FILE, BlockError, parse_block
        if block_id not in self.exportable_blocks():
            raise PackError(say("packs.block.unknown", id=block_id, folder=self.blocks_dir))
        folder = self.blocks_dir / block_id
        try:
            block = parse_block((folder / BLOCK_FILE).read_text(encoding="utf-8"), folder)
        except (BlockError, OSError, UnicodeDecodeError) as e:
            raise PackError(say("packs.block.failed", id=block_id, why=said_of(e))) from None
        for name in (BLOCK_FILE, GUIDE_FILE):
            if (folder / name).is_file():
                shutil.copy2(folder / name, root / name, follow_symlinks=False)
        notes.append(say("packs.note.block"))
        return block.id, block.version

    def _stage_target(self, target_id: str, root: Path, notes: List[str], shares: List[PageShare],
                      texts: List[pack_licences.IncludedText]) -> Tuple[str, str]:
        folder = self._target_folder(target_id) if re.fullmatch(ID_PATTERN, target_id) else None
        if folder is None:
            raise PackError(say("packs.target.unknown", target=target_id, folder=self.targets_dir))
        prov = read_provenance(folder)
        if prov is not None:  # re-signing it would replace its author and licence with yours
            raise PackError(say("packs.target.foreign", target=folder.name, author=prov.author, source=prov.source))
        self._own_runner_note(folder, notes)
        if (folder / "knowledge").is_dir():
            notes.append(say("packs.note.web"))
        for rel, path in list_files(folder):  # links and special files are refused
            dest = root.joinpath(*rel.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest, follow_symlinks=False)  # a link appearing meanwhile is refused below
        snapshot_shares, snapshot_texts = self._share_snapshot(root, notes)
        shares += snapshot_shares
        texts += snapshot_texts
        try:
            meta = (yaml.safe_load((folder / "target.yml").read_text(encoding="utf-8")) or {}).get("metadata") or {}
        except (OSError, yaml.YAMLError, AttributeError):
            meta = {}
        version = str(meta.get("version", ""))
        return folder.name, version if re.fullmatch(VERSION_PATTERN, version) else "1.0.0"

    @staticmethod
    def _share_snapshot(root: Path, notes: List[str]) -> Tuple[List[PageShare], List[pack_licences.IncludedText]]:
        """The knowledge snapshot of a staged target as the licences allow (share_pages): a snapshot made before this
        rule, with every page's full text, goes out with full text only where a page's licence allows it; the licence
        texts and the NOTICE it needs are written next to it (knowledge/LICENSES/, knowledge/NOTICE), made anew from
        the snapshot as the pack carries it. Returns every page with what the pack carries of it and why, and the
        licence texts."""
        from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
        snapshot = root / KNOWLEDGE_SNAPSHOT
        folder = snapshot.parent
        if not snapshot.is_file():
            # Licence files left from a removed snapshot would carry its pages' addresses and copyright lines: they
            # stay out of the pack (only the export's temporary copy is changed, never the target folder).
            stale = [f"{folder.relative_to(root).as_posix()}/{name}" for name in
                     (licence_texts.NOTICE_NAME, licence_texts.LICENSES_DIR) if (folder / name).exists()]
            if remove_tree(folder / licence_texts.LICENSES_DIR):
                raise PackError(say("packs.export.stale", folder=folder.relative_to(root).as_posix(),
                                    name=licence_texts.LICENSES_DIR))
            (folder / licence_texts.NOTICE_NAME).unlink(missing_ok=True)
            if stale:
                notes.append(say("packs.note.stale", names=", ".join(stale), snapshot=KNOWLEDGE_SNAPSHOT))
            return [], []
        try:
            entries = json.loads(snapshot.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            raise PackError(say("packs.snapshot.unread", file=KNOWLEDGE_SNAPSHOT)) from None
        if not isinstance(entries, list):
            raise PackError(say("packs.snapshot.no_list", file=KNOWLEDGE_SNAPSHOT))
        pages, shares = share_pages(e for e in entries if isinstance(e, dict))
        text = json.dumps(pages, indent=2)
        if text != snapshot.read_text(encoding="utf-8"):
            snapshot.write_text(text, encoding="utf-8")
        # The staged copy's licence files are made anew (the folder's own copy of them may be older than the rule);
        # only the export's temporary copy is changed, never the target folder.
        if remove_tree(folder / licence_texts.LICENSES_DIR):
            raise PackError(say("packs.export.stale", folder=folder.relative_to(root).as_posix(),
                                    name=licence_texts.LICENSES_DIR))
        (folder / licence_texts.NOTICE_NAME).unlink(missing_ok=True)
        files = pack_licences.write(folder, pages, prefix=f"{folder.relative_to(root).as_posix()}/")
        notes.append(say("packs.file", file=KNOWLEDGE_SNAPSHOT, why=share_counts(shares)))
        notes += [say("packs.file", file=KNOWLEDGE_SNAPSHOT, why=note) for note in files.notes()]
        return shares, files.texts

    def _stage_recipe(self, build_info: Path, root: Path, author: str, model_license: str,
                      notes: List[str]) -> str:
        from orchestrator.Core import recipe_optimization
        try:
            info = json.loads(build_info.read_text(encoding="utf-8"))
            # with the build's optimization level (format 2), else format 1 as before
            recipe = recipe_optimization.from_build_info(info, author=author, license=model_license)
        except (OSError, ValueError, ValidationError) as e:
            raise PackError(say("packs.recipe.failed", file=build_info, why=said_of(e))) from None
        folder = self._target_folder(recipe.target.id)
        if folder is not None and read_provenance(folder) is None:
            try:
                official = (yaml.safe_load((folder / "target.yml").read_text(encoding="utf-8")) or {}).get(
                    "capabilities", {}).get("support_level") == "official"
            except (OSError, yaml.YAMLError, AttributeError):
                official = False
            if not official:
                notes.append(say("packs.note.own_target", target=recipe.target.id,
                                 command=f"zoo export target {recipe.target.id}"))
        (root / RECIPE_FILE).write_text(recipe.to_yaml(), encoding="utf-8")
        return recipe.id

    @staticmethod
    def _scrub_tree(root: Path, review: bool = False, accept: bool = False) -> List[Tuple[str, str]]:
        """Applies the privacy scrub to every file in place; returns a diff per changed file. Binary files are
        refused: packs carry scripts, recipes and text. With `review` (a target, recipe or block pack, never crawled
        pages) the data that is certainly personal (a probe's serial number, machine id, host name) is replaced too,
        and what is private but sits in a script or a file (export_review) stops the export with PackReviewNeeded,
        unless the person accepted the proposals."""
        changes = []
        pending: List[Tuple[str, "export_review.Finding"]] = []
        for rel, path in list_files(root):
            data = path.read_bytes()
            if licence_texts.canonical_file(rel, data):
                continue  # a canonical licence text stays byte for byte (no personal data; the check compares it)
            try:
                if b"\0" in data:
                    raise UnicodeDecodeError("utf-8", data, 0, 1, "NUL byte")
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                raise PackError(say("packs.file.binary", file=rel)) from None
            cleaned = scrub(text, words=review)   # a script or file of a pack gets shell-safe words
            if review:
                cleaned = export_review.certain(cleaned)
                asked = export_review.to_review(cleaned)
                if asked and accept:
                    cleaned = export_review.apply(cleaned, asked)
                else:
                    pending += [(rel, f) for f in asked]
            if cleaned != text:
                path.write_bytes(cleaned.encode("utf-8"))
                diff = list(difflib.unified_diff(text.splitlines(), cleaned.splitlines(), lineterm="", n=0))[2:]
                changes.append((rel, "\n".join(diff[:40] + (["..."] if len(diff) > 40 else []))))
        if pending:
            raise PackReviewNeeded(pending)
        return changes

    # --- knowledge base ---------------------------------------------------------------------------------------
    @staticmethod
    def _service_answers(rag_manager: Any) -> bool:
        """True for the person's own knowledge base; for one behind a service (the one in llmcf-store:
        knowledge_client.ServiceKnowledge.answering) whether it answers now, without the wait a request has."""
        if callable(getattr(type(rag_manager), "answering", None)):
            return bool(rag_manager.answering())
        return True

    def sync_knowledge_base(self, rag_manager=None) -> int:
        """Imports the knowledge packs not imported yet, and the knowledge snapshots of installed target packs (also
        those installed while the knowledge base was off; the framework calls this when the knowledge base starts).
        Returns the number of pages imported. Loose knowledge files are never imported (loose_knowledge, prepare_sort),
        nor a pack whose files changed since it was installed; each excerpt carries its pack's topic or target, and a
        newer version of a pack replaces the excerpts of the older one (_import_pages). Why a pack stays pending is in
        `last_sync_problem`, never only in the log.

        Before the first page is imported, the knowledge base is saved as a snapshot (pre_pack_<time>), so the import
        can be undone (eighth round, N13). When that snapshot does not fit on the disk, nothing is imported (the packs
        stay installed and are imported once there is room); `last_sync_problem` says why, `last_sync_snapshot` names
        the snapshot taken. A pack that cannot be imported yet is tried again at the next start without another
        snapshot; a pack installed again gets one."""
        self.last_sync_problem, self.last_sync_snapshot = "", None
        self.last_sync_waiting, self.last_sync_no_room = {}, False
        if rag_manager is None and hasattr(self.framework, "get_component"):
            rag_manager = self.framework.get_component("rag_manager")
        if not rag_manager:
            return 0

        imported_count = 0
        waiting = self.last_sync_waiting   # installed folder -> why its pack waits
        # Only installed packs, never a loose file (DESIGN round 23 item 1: loose_knowledge lists them, the person
        # sorts them, prepare_sort); a pack whose files changed since it was installed is not imported either.
        pending = []
        for item in self._knowledge_imports():
            if item.marker.exists() and not self._released_note(item.origin).exists():
                continue   # imported (a pack restored from the trash after an uninstall is imported again)
            try:
                digest = tree_sha256(item.folder)
                unchanged = (item.provenance.installed_unchanged(digest) if item.provenance is not None
                             else digest == item.expected)
            except PackError:
                unchanged = False
            if not unchanged:
                waiting[_folder_key(item.folder)] = say("packs.sync.changed", pack=item.label,
                                                        why=changed_text(item.provenance))
                continue
            pending.append(item)
        # A pack that cannot be imported yet stays pending and is tried again at every start: its snapshot is taken
        # once (<pack>.snapshotted names the file it was taken for), never one per start (none is deleted by itself)
        fresh = [(item.marker.with_suffix(".snapshotted"), _file_stamp(item.file), item) for item in pending]
        fresh = [(mark, stamp) for mark, stamp, item in fresh
                 if _read_text(mark) != stamp or self._released_note(item.origin).exists()]
        if pending and not self._service_answers(rag_manager):
            # the knowledge base is in llmcf-store and the service does not run: the packs stay pending and are
            # imported at the next start, instead of each request waiting for it (DESIGN round 155)
            self.last_sync_problem = (say("packs.sync.no_service"))
            self.logger.warning(f"Knowledge packs not imported: {self.last_sync_problem}")
            return 0
        if fresh and callable(getattr(rag_manager, "create_snapshot", None)):
            from orchestrator.Core.knowledge_snapshots import SnapshotNoRoom
            try:
                self.last_sync_snapshot = rag_manager.create_snapshot(f"pre_pack_{int(time.time())}",
                                                                      "a knowledge pack is imported")
            except SnapshotNoRoom as e:  # no snapshot, no import: there is no "continue anyway"
                self.last_sync_problem, self.last_sync_no_room = said_of(e), True
                self.logger.warning(f"Knowledge packs not imported: {e}")
                return 0
            for mark, stamp in fresh:
                try:
                    ensure_directory(mark.parent)
                    mark.write_text(stamp, encoding="utf-8")
                except OSError as e:
                    self.logger.warning(f"Could not note the snapshot taken before {mark.stem}: {e}")
        for item in pending:
            try:
                count, problem = self._import_pages(item, rag_manager)
                imported_count += count
                if problem:
                    waiting[_folder_key(item.folder)] = problem
                    continue
                ensure_directory(item.marker.parent)
                item.marker.write_text(datetime.now().isoformat(), encoding="utf-8")
                self._released_note(item.origin).unlink(missing_ok=True)
            except Exception as e:  # noqa: BLE001 - one pack never stops the others; the person reads why
                waiting[_folder_key(item.folder)] = say("packs.sync.failed", pack=item.label, why=redacted(said_of(e)))
                self.logger.error(f"Knowledge import failed for {item.label}: {e}")
        if waiting:
            self.last_sync_problem = joined(waiting.values(), by="semicolon")
            self.logger.warning(f"Knowledge packs not imported: {self.last_sync_problem}")
        return imported_count

    def untagged_imports(self, rag_manager=None) -> List["UntaggedImport"]:
        """The installed packs (imported already) whose excerpts lack their pack's digest and topic or target: imported
        by an earlier version. search_knowledge(topic=...) and the Topic or target column miss them until they are
        imported again (import_again). Reads the knowledge base only when it is open (`rag_manager`, or the
        framework's): [] when it is off or not open."""
        if rag_manager is None:
            rag_manager = getattr(self.framework, "rag_manager", None)
        counter = getattr(rag_manager, "untagged", None)
        if not callable(counter):
            return []
        found = []
        for item in self._knowledge_imports():
            if not item.marker.exists():
                continue   # not imported yet: the next import stores the fields anyway
            try:
                counts = counter(item.origin)
            except Exception as e:  # noqa: BLE001 - a knowledge base that cannot be read lists nothing
                self.logger.warning(f"Could not read the excerpts of {item.label}: {e}")
                return []
            if not counts.get("excerpts"):
                continue
            try:
                data = json.loads(item.file.read_text(encoding="utf-8"))
                pages, size = (len(data) if isinstance(data, list) else 0), item.file.stat().st_size
            except (OSError, ValueError):
                pages, size = int(counts.get("pages") or 0), 0
            scope, name = next(iter(item.tags.items()))
            found.append(UntaggedImport(item.label, item.folder, int(counts["excerpts"]), pages, size,
                                        say(f"sources.topic.{scope}", name=name)))
        return found

    def import_again(self, folder: Path, rag_manager=None) -> int:
        """Imports one installed pack again (the person's yes in Mojo Miracle, knowledge.reimport): its marker goes, so
        sync_knowledge_base takes a snapshot first and imports its pages with their digest and topic or target; the
        excerpts it held before are replaced in place, those of pages it no longer has are released. Returns the
        pages imported; why it did not finish is in `last_sync_problem`. PackError when it is no installed pack."""
        if rag_manager is None:
            rag_manager = getattr(self.framework, "rag_manager", None)
        item = next((i for i in self._knowledge_imports() if _folder_key(i.folder) == _folder_key(Path(folder))),
                    None)
        if item is None:
            raise PackError(say("packs.sync.gone", folder=folder))
        if not rag_manager:
            raise PackError(say("packs.sync.off"))
        for mark in (item.marker, item.marker.with_suffix(".snapshotted")):
            mark.unlink(missing_ok=True)   # the import then takes its snapshot first, as for a new pack
        pages = self.sync_knowledge_base(rag_manager)
        if not item.marker.exists():   # not finished: it stays pending and is tried again at the next start
            raise PackError(self.last_sync_waiting.get(_folder_key(item.folder)) or self.last_sync_problem
                            or say("packs.sync.not_again", pack=item.label))
        return pages

    def _knowledge_imports(self) -> List[_KnowledgeImport]:
        """Every installed pack whose pages belong in the knowledge base: the knowledge packs (each under its topic or
        target) and the target packs with a knowledge snapshot (under their target). A loose knowledge file is never
        one of them."""
        from orchestrator.Core.module_generator import KNOWLEDGE_SNAPSHOT
        items = []
        installed = self._knowledge_layout()[0]
        names = {folder.name.casefold() for folder, _ in installed}
        for folder, prov in installed:
            scope, name = knowledge_scope(prov)
            # A sorted loose file that earlier versions imported unsorted: its excerpts named the file (a .json in
            # community/knowledge/) or its folder (<folder>/knowledge.json); the sorted pack replaces them. A name an
            # installed pack has (or the origin of a target pack's knowledge) names that pack's excerpts, never these.
            legacy: Tuple[str, ...] = ()
            if prov.trust == TrustLevel.LOCAL.value and prov.source.startswith(LOOSE_SOURCE):
                parts = prov.source[len(LOOSE_SOURCE):].split("/")
                old = parts[0] if len(parts) == 1 or (len(parts) == 2 and parts[1] == KNOWLEDGE_FILE) else ""
                legacy = (old,) if old and old.casefold() not in names and not old.startswith(TARGET_ORIGIN) else ()
            items.append(_KnowledgeImport(say("packs.label.knowledge", name=folder.name),
                                          folder / KNOWLEDGE_FILE, folder,
                                          prov.content_sha256, self.knowledge_dir / f"{folder.name}.imported",
                                          folder.name, {scope: name}, legacy, prov))
        for folder in [f for root in self._target_roots() if root.is_dir() for f in sorted(root.iterdir())]:
            prov = None if folder.is_symlink() or not folder.is_dir() else read_provenance(folder)
            snapshot = folder / KNOWLEDGE_SNAPSHOT
            if prov is None or prov.kind != "target" or not snapshot.is_file() or snapshot.is_symlink():
                continue
            items.append(_KnowledgeImport(say("packs.label.target", name=folder.name), snapshot, folder,
                                          prov.content_sha256,
                                          self.knowledge_dir / TARGET_MARKERS / f"{folder.name}.imported",
                                          f"{TARGET_ORIGIN}{folder.name}", {"target": folder.name}, (), prov))
        return items

    def _import_pages(self, item: _KnowledgeImport, rag_manager) -> Tuple[int, str]:
        """Imports one pack's pages: (pages imported, why it stays pending, "" when it is done). Every excerpt carries
        the pack (origin_pack), its content digest (origin_sha256) and its topic or target; a page's own metadata
        never sets them. Once every page is in, the excerpts of an older version of the pack (another digest) are
        removed: a newer version replaces the old one, per pack and page source, never per piece (a pack may store a
        page in pieces, each ingested without replace)."""
        self.logger.info(f"Importing {item.label}...")
        data = json.loads(item.file.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return 0, say("packs.sync.no_list", pack=item.label)
        imported = failed = 0
        for entry in data:
            if not isinstance(entry, dict):
                continue
            # A page with origin_pack is outside text: the knowledge base stores it cleaned (hidden HTML, invisible
            # characters and HTML comments left out; RAGManager.ingest_document)
            if rag_manager.ingest_document(entry.get("source", ""), entry.get("content", ""),
                                           self._page_meta(item, entry)):
                imported += 1
            elif str(entry.get("content") or "").strip():
                failed += 1  # refused, e.g. offline without the embedding model
        if failed:  # importing again updates the pages already stored in place
            self.logger.warning(f"{item.label}: {failed} page(s) not imported; trying again when the knowledge base "
                                "starts next time.")
            return imported, say("packs.sync.some", pack=item.label, count=failed)
        remove = getattr(rag_manager, "remove_pack_leftovers", None)
        released: set = set()
        if callable(remove):
            for origin in (item.origin, *item.legacy_origins):
                if remove(origin, item.expected) is False:
                    return imported, say("packs.sync.older", pack=item.label)
                released |= set(getattr(rag_manager, "last_released", None) or ())
        self._reimport_shared(rag_manager, released, item.origin)
        return imported, ""

    @staticmethod
    def _page_meta(item: _KnowledgeImport, entry: dict) -> dict:
        """The metadata one page of a pack is stored with: its own (without the fields only the import sets), the
        pack (origin_pack), its content digest (origin_sha256) and its topic or target."""
        meta = entry.get("metadata")
        meta = {k: v for k, v in (meta.items() if isinstance(meta, dict) else ()) if k not in ORIGIN_FIELDS}
        meta.update(origin_pack=item.origin, origin_sha256=item.expected, **item.tags)
        return meta

    def _reimport_shared(self, rag_manager, sources: Iterable[str], released_by: str) -> int:
        """After `released_by` let go of the excerpts of `sources` and nobody else was named as holding them: the other
        imported packs that carry one of these pages store it again. An excerpt stored before excerpts named their
        holders (3.1.0) names only the pack that wrote it last, so the other pack's hold was not known; its own copy of
        the page comes back from its own pages. Returns the pages stored again; a pack that cannot be read is
        skipped (logged)."""
        gone = {str(s) for s in sources if s}
        if not gone or rag_manager is None:
            return 0
        again = 0
        for item in self._knowledge_imports():
            if item.origin == released_by or not item.marker.exists():
                continue   # a pack not imported yet stores every page at its own import
            try:
                data = json.loads(item.file.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.logger.warning(f"Could not read {item.label} to keep its shared pages: {e}")
                continue
            for entry in data if isinstance(data, list) else ():
                if isinstance(entry, dict) and str(entry.get("source") or "") in gone and \
                        rag_manager.ingest_document(entry.get("source", ""), entry.get("content", ""),
                                                    self._page_meta(item, entry)):
                    again += 1
        if again:
            self.logger.info(f"{again} shared page(s) stored again for the packs that still carry them.")
        return again

    def _knowledge_pages(self, root_urls: Optional[Iterable[str]] = None) -> Tuple[List[dict], int]:
        """knowledge_share without the list of pages."""
        pages, left_out, _ = self.knowledge_share(root_urls)
        return pages, left_out

    def knowledge_share(self, root_urls: Optional[Iterable[str]] = None) -> Tuple[List[dict], int, List[PageShare]]:
        """Your pages of the knowledge base as a pack may carry them (share_pages: privacy-scrubbed, full text only
        where a page's licence allows it), with root_urls only those crawled from these URLs; how many pages imported
        from installed community knowledge packs were left out (re-sharing them would sign them under your name); and
        every page with what it carries and why. The framework's own documents are never exported either: every
        installation indexes them itself (llm-cli knowledge index-docs). The knowledge base keeps a page as several
        chunks: pages are counted by their source."""
        rag_manager = self.framework.get_component("rag_manager") if hasattr(self.framework, "get_component") \
            else None
        try:
            records = list(rag_manager.export_records()) if rag_manager else []
        except Exception as e:
            self.logger.error(f"Knowledge export failed: {e}")
            records = []
        if root_urls is not None:
            roots = {str(u) for u in root_urls}
            records = [r for r in records if (r.get("metadata") or {}).get("root_url") in roots]
        from orchestrator.Core.rag_manager import REMOVED_FIELD, source_kind
        from orchestrator.rag.private import shareable
        records = [r for r in records
                   if source_kind({**(r.get("metadata") or {}), "source": r.get("source", "")}) != "docs"]
        # A private page (the person's saved copy of a page that could not be crawled) never leaves this computer:
        # this is the one place every knowledge export and every pack of kind knowledge passes.
        records = [r for r in records if shareable({**(r.get("metadata") or {}), "source": r.get("source", "")})]
        # What this installation left out of a page (REMOVED_FIELD) is its own provenance, not part of the page.
        own = [{**r, "metadata": {k: v for k, v in (r.get("metadata") or {}).items() if k != REMOVED_FIELD}}
               for r in records if not (r.get("metadata") or {}).get("origin_pack")]
        pages, shares = share_pages(own)   # scrubbed, also URLs with tokens in the query
        left_out = {str(r.get("source") or "") for r in records if (r.get("metadata") or {}).get("origin_pack")}
        return pages, len(left_out), shares

    def export_knowledge_base(self, output_name_prefix: str = "knowledge_export",
                              root_urls: Optional[Iterable[str]] = None,
                              out_dir: Optional[Path] = None) -> Optional[str]:
        """Writes your pages of the knowledge base (_knowledge_pages) as JSON into out_dir, or into a new private
        scratch folder (only your account can read it; the caller moves the file and removes the folder), and returns
        its path, or None when there is nothing. Never into community/knowledge/: a file there would be a loose
        knowledge file. It stays on this computer; sharing it is a separate step."""
        pages, _ = self._knowledge_pages(root_urls)
        if not pages:
            return None
        folder = Path(out_dir) if out_dir is not None else Path(tempfile.mkdtemp(prefix="lcf-knowledge-"))
        export_path = ensure_directory(folder) / f"{output_name_prefix}_{datetime.now():%Y%m%d_%H%M%S}.json"
        export_path.write_text(json.dumps(pages, indent=2), encoding="utf-8")
        return str(export_path)


# --- Pull request handoff -------------------------------------------------------------------------------------

def tool_error_detail(error: BaseException) -> str:
    """What a failed gh or git call said, for the person: git and gh output can name a remote with credentials in it,
    so a user name or token in an address is removed and known secret formats are redacted (the last 300
    characters). The pull request handoff and the maintainer actions (community_maintainer.py) show it this way."""
    raw = getattr(error, "stderr", "") or error
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    detail = redact_secrets(re.sub(r"(\w+://)[^/\s@'\"]+@", r"\1", str(raw)))
    return detail.strip()[-300:]


def submit_contribution(path: Path, repo: str, kind: str, *, runner: Callable = subprocess.run,
                        which: Callable = shutil.which, opener: Callable = webbrowser.open) -> str:
    """Hands an exported pack to a pull request on the community repository (owner/name). With an installed and
    logged-in GitHub CLI: fork, commit on a new branch and `gh pr create` (gh and git use their own stored
    credentials). Otherwise, or if that fails, the repository's upload page opens in the browser, where GitHub
    forks for you. The framework never sees a token. Returns what happened. A file of Ditto's archive is the person's
    own and no pack: it is refused, whatever its name."""
    from orchestrator.Core.archive_file import is_archive_file
    path = Path(path)
    if not REPO_RE.fullmatch(str(repo or "")):
        raise PackError(say("packs.pr.unset", path=path))
    if kind not in KINDS:
        raise PackError(say("packs.kind.unknown", kind=repr(kind)))
    if is_archive_file(path):
        raise PackError(say("packs.pr.ditto", name=path.name))
    upload = f"https://github.com/{repo}/upload/main/contributions/{kind}"
    gh, git = which("gh"), which("git")
    note: str = ""
    if gh and git:
        try:
            if runner([gh, "auth", "status"], capture_output=True, text=True, timeout=60,
                      stdin=subprocess.DEVNULL).returncode == 0:
                return _submit_with_gh(path, repo, kind, gh, git, runner)
            note = say("packs.pr.login", command="gh auth login")
        except (subprocess.SubprocessError, OSError) as e:
            note = say("packs.pr.failed", why=tool_error_detail(e))
    opener(upload)
    return joined((note, say("packs.pr.browser", url=upload, file=path.name, folder=path.parent)))


def _submit_with_gh(path: Path, repo: str, kind: str, gh: str, git: str, runner: Callable) -> str:
    def run(cmd, cwd=None):
        # stdin=DEVNULL: over stdio the MCP server's stdin is the protocol stream; gh and git never read it (G25)
        return runner(cmd, cwd=cwd, capture_output=True, text=True, timeout=600, check=True, stdin=subprocess.DEVNULL)

    work = Path(tempfile.mkdtemp(prefix="lcf-contribution-"))
    try:
        login = run([gh, "api", "user", "--jq", ".login"]).stdout.strip()
        if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", login):
            raise subprocess.SubprocessError("unexpected answer from 'gh api user'")
        run([gh, "repo", "fork", repo, "--clone", "--", "--depth=1"], cwd=work)  # origin: your fork
        clone = work / repo.split("/", 1)[1]
        branch = re.sub(r"[^A-Za-z0-9._-]+", "-", f"contribution-{path.stem}")[:80]
        rel = f"contributions/{kind}/{path.name}"
        ensure_directory(clone / "contributions" / kind)
        shutil.copy2(path, clone / rel)
        run([git, "-C", str(clone), "switch", "-c", branch])
        run([git, "-C", str(clone), "add", "--", rel])
        run([git, "-C", str(clone), "commit", "-m", f"Add {kind} pack {path.name}"])
        run([git, "-C", str(clone), "push", "--set-upstream", "origin", branch])
        body = (f"Community {kind} pack exported with LLM Cross-Compiler Framework (signed, privacy scrub "
                "applied). Please review.")
        pr = run([gh, "pr", "create", "--repo", repo, "--head", f"{login}:{branch}", "--title",
                  f"Add {kind} pack {path.stem}", "--body", body], cwd=clone)
        return say("packs.pr.opened", url=pr.stdout.strip())
    finally:
        remove_tree(work)
