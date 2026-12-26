#!/usr/bin/env python3
"""
Hugging Face for AI callers (MCP design 2.4, work package T6): search with the gated filter, one lookup per model
(licence, gating, access of the stored token, files, size, commit), and one cancellable, resumable fetcher checked
against the Hub's sha256. The person's own downloads in the GUI's Hugging Face browser go through the same fetcher into
the same folders (download_for_person, DESIGN round 11 A6): one code path for both.

Rules that hold for every call here:

- Only the token the person stored in the framework (`hf_token` in the vault) is used, and it is read here, inside the
  framework. Without one every call passes `token=False`, so huggingface_hub never falls back to an implicit token
  (`HF_TOKEN`, the Hugging Face home folder's token file, an OIDC exchange) the person never gave the framework; the
  process also runs with HF_HUB_DISABLE_IMPLICIT_TOKEN and HF_HUB_DISABLE_TELEMETRY (orchestrator/__init__.py), so
  no other library that uses huggingface_hub sends one either. The token never appears in a result, a note, an error
  or the audit log, and it is sent only to huggingface.co: every API call goes there (hub_api; never to the host in
  HF_ENDPOINT), and a redirect to the Hub's file storage carries no token (requests drops the header on a cross-host
  redirect, and the fetcher refuses any other host).
- The token goes only where Hugging Face needs one (DESIGN round 25 Q2): searches, listings and the files of a
  public repository are fetched without it. A repository whose information says it is gated or private
  (needs_token), or a request the Hub answered with 401 or 403 without a token (refused_without_token), gets it:
  then one request with the token (tokenless_first; HubFetcher's token_needed).
- Offline mode refuses before any network request (offline_refusal, the one refusal: AI callers, the GUI's browser
  and the Take over's Hub list; a person reads it in plain words with person_text); a network error is an error,
  never an empty list.
- A licence is "permissive" only on a fixed allowlist; `other`, custom, list-valued and unknown licences are
  "unknown", and the base model's licence and gating are reported too (a GGUF re-upload of a gated model shows as such).
- Once the person's vault moved into the store service llmcf-store (part 3e-2b), the framework never holds the token:
  stored_token gives the stand-in hf_service.SERVICE_TOKEN instead, which every caller passes on as before, and the
  requests that carry it go through the service's forwarder (hub_api installs huggingface_hub's routed client,
  HubFetcher mounts the forwarding adapter); a redirect to the Hub's file storage goes out without it.
- The person's own download (download_for_person) sends the token the person typed in the browser's token question
  or stored in the framework, never an implicit one either; in offline mode the browser refuses it before any request
  (ModelManager), like its search, licence check and file list.
- The one lookup of a model (HubClient.info) also keeps its pipeline task and library (`pipeline_tag`,
  `library_name`) as plain words; a local model folder gives the same facts without the Hub (folder_facts: its
  config.json and README front matter, its files, never its path). runtime/bundle/propose.py proposes a block from
  them.
- A download lands in `<models_dir>/hf/<owner>--<name>/<commit[:12]>/<filename>`: one folder per commit (Hugging Face
  forbids `--` in repository ids, so the encoding cannot collide). The file is written to a `.part` file that a
  later run resumes, under a lock per file, and gets its name only after its size and sha256 matched what the Hub
  lists for that commit. A stop event ends the transfer between two chunks and keeps the `.part` file.
"""

import re
import threading
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar
from urllib.parse import quote, urlparse

from orchestrator.Core.hf_kinds import Gating, Restrictive, TokenAccess
from orchestrator.tools.grants import PERMISSIVE_LICENSES
from orchestrator.utils.download import DownloadError, IntegrityError, PinnedDownloader, _Retry, sha256_file
from orchestrator.utils.atomic import replace_file
from orchestrator.utils.helpers import digest_matches

HUB_HOST = "huggingface.co"
HUB_URL = f"https://{HUB_HOST}"
REPO_ID = re.compile(r"^[A-Za-z0-9][\w.-]*/[\w.-]+$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
MAX_FILES = 2000
# Licence names that are known to restrict use (the old keyword check of ModelManager, kept and widened).
RESTRICTIVE_KEYWORDS = ("non-commercial", "noncommercial", "cc-by-nc", "research-only", "llama", "gemma",
                        "creativeml-openrail", "openrail", "gpl", "agpl", "deepseek", "qwen-research")
GATING: Dict[Any, Gating] = {False: "false", None: "false", "false": "false", True: "auto", "auto": "auto",
                             "manual": "manual"}
TOKEN_NEXT = ("Ask the person to accept the model's conditions on huggingface.co with their account, then to store a "
              "token with 'llm-cli secrets set hf_token' or in the GUI.")
OFFLINE_NEXT = "Offline mode is on; only the person can switch it off (setting offline_mode)."


class HubError(ValueError):
    """A refusal or failure meant for the person and the calling model, with a reason code and the next step. It
    never names the token or a folder of this computer. `blocker`: the facts catalogue's code of a hard fact that
    refuses the call before any question (offline_mode, disk_full, ...), "" otherwise."""

    def __init__(self, message: str, code: str = "failed", next: str = "", blocker: str = ""):
        super().__init__(message)
        self.code, self.next, self.blocker = code, next, blocker
        # The look-up's repairs a tool adds to its refusal (orchestrator.tools.normalize.Repair; registry.repairs_of)
        self.repairs: List[Any] = []


class DownloadStopped(DownloadError):
    """The download was stopped (cancel_job); its .part file is kept for a later run."""


def classify_license(value: Any) -> Tuple[str, Restrictive]:
    """(licence as shown, restrictive: "false" only on the permissive allowlist, "true" for a known restrictive one,
    "unknown" otherwise: missing, `other`, custom, a list)."""
    if isinstance(value, (list, tuple)):
        shown = ", ".join(str(v) for v in value)[:200]
        return shown or "unknown", "unknown"
    if not isinstance(value, str) or not value.strip():
        return "unknown", "unknown"
    name = value.strip()[:200]
    lowered = name.lower()
    if lowered in PERMISSIVE_LICENSES:
        return name, "false"
    if any(k in lowered for k in RESTRICTIVE_KEYWORDS):
        return name, "true"
    return name, "unknown"


def gating(value: Any) -> Gating:
    """The Hub's gating mode: false (downloads without conditions), auto (conditions accepted at once) or manual
    (the repository owner approves each request)."""
    found = GATING.get(value if not isinstance(value, str) else value.lower())
    if found is not None:
        return found
    return "manual" if value else "false"


def folder_name(repo: str) -> str:
    """`<owner>--<name>`: Hugging Face forbids `--` in repository ids, so two repositories never share a folder."""
    owner, _, name = repo.partition("/")
    return f"{owner}--{name}"


def safe_filename(name: str) -> bool:
    """A repository file name that is a plain relative path (never resolved outside its commit folder)."""
    if not name or len(name) > 300 or "\x00" in name or "\\" in name or name.startswith("/"):
        return False
    parts = PurePosixPath(name).parts
    return bool(parts) and all(p not in ("", ".", "..") for p in parts)


def download_path(models_dir: Path, repo: str, commit: str, name: str) -> Path:
    """Where file `name` of `repo` at `commit` lands: `<models_dir>/hf/<owner>--<name>/<commit[:12]>/<name>`. The one
    layout of every Hugging Face file the framework downloads for a person or an AI (download_hf_file, the GUI's
    Hugging Face browser, the Take over of the old cache, Core/hf_takeover.py)."""
    return Path(models_dir) / "hf" / folder_name(repo) / commit[:12] / name


@dataclass
class HubFile:
    name: str
    size: Optional[int]
    sha256: Optional[str] = None  # the LFS sha256; None for a small file stored without LFS


def hub_file(sibling: Any) -> HubFile:
    """One entry of model_info(files_metadata=True).siblings with its size and LFS sha256 (what the fetcher checks a
    download against). The one parser of the Hub's file list: HubClient.info, repository_file, the Take over's Hub
    list, hf_lookup.look_up and the Builder's staging (BuildEngine._hub_files) read it here."""
    lfs = getattr(sibling, "lfs", None)
    sha = getattr(lfs, "sha256", None) if lfs is not None and not isinstance(lfs, dict) else \
        (lfs.get("sha256") if isinstance(lfs, dict) else None)
    size = getattr(sibling, "size", None)
    return HubFile(str(sibling.rfilename), int(size) if isinstance(size, int) else None,
                   str(sha).lower() if sha else None)


@dataclass
class ModelFacts:
    """What the framework looked up for one model at one commit (repository text marked by the caller)."""
    repo: str
    commit: str
    license: str
    license_restrictive: Restrictive
    license_name: str = ""
    license_link: str = ""
    gated: Gating = "false"
    token_access: TokenAccess = "not_needed"
    parameters: Optional[int] = None
    files: List[HubFile] = field(default_factory=list)
    total_bytes: int = 0
    files_truncated: bool = False
    base_model: str = ""
    base_license: str = ""
    base_license_restrictive: str = ""
    base_gated: Optional[str] = None  # None: no base model named, or it could not be looked up
    private: bool = False             # a private repository: read with the stored token only
    # the model's Hugging Face pipeline task and library (model_info's pipeline_tag and library_name, else the model
    # card's; a local folder: its config.json or README front matter): plain lower-case words, "" when not known
    pipeline_tag: str = ""
    library_name: str = ""
    source: str = "hub"               # hub, or folder (folder_facts: a local model folder, no Hub)
    folder_name: str = ""             # the local folder's own name (never its path)
    classes: Optional[int] = None     # a local folder's config.json: the number of its id2label entries
    image_size: Optional[int] = None  # a local folder's config.json or preprocessor_config.json: the input size

    @property
    def needs_token(self) -> bool:
        """Hugging Face needs the token for this repository's files (gated or private): the fetcher sends it then."""
        return self.gated != "false" or self.private

    def file(self, name: str) -> Optional[HubFile]:
        return next((f for f in self.files if f.name == name), None)


RE_TASK_WORD = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$", re.ASCII)
MAX_CARD_BYTES = 64 * 1024
MAX_CONFIG_BYTES = 1024 * 1024


def task_word(value: Any) -> str:
    """A pipeline task or library name as the framework keeps it: a plain lower-case word (external text), else ""."""
    text = str(value).strip().lower() if isinstance(value, str) else ""
    return text if RE_TASK_WORD.fullmatch(text) else ""


def _json_file(path: Path) -> Dict[str, Any]:
    import json
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONFIG_BYTES:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def front_matter(path: Path) -> Dict[str, Any]:
    """The YAML front matter of a model card (README.md between two '---' lines), read safely; {} without one."""
    import yaml
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        with open(path, "rb") as f:
            text = f.read(MAX_CARD_BYTES).decode("utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    try:
        data = yaml.safe_load(text[3:end])
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def _size_of(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and 0 < value <= 100000:
        return value
    if isinstance(value, dict):
        sizes = [v for k, v in value.items() if k in ("height", "width", "shortest_edge", "longest_edge")
                 and isinstance(v, int) and not isinstance(v, bool) and 0 < v <= 100000]
        return max(sizes) if sizes else None
    if isinstance(value, (list, tuple)) and value and all(isinstance(v, int) and not isinstance(v, bool)
                                                          for v in value):
        return max(value) if 0 < max(value) <= 100000 else None
    return None


def folder_facts(folder: Path) -> ModelFacts:
    """The facts of a local model folder, without the Hub (no network): its files (plain relative names and sizes,
    no link followed, at most MAX_FILES), its pipeline task and library from its config.json or its README's front
    matter (`pipeline_tag`, `library_name`), its licence from the front matter, and for the rules of
    runtime/bundle/propose.py the number of classes (config.json id2label) and the input size (config.json
    image_size, preprocessor_config.json size). Never its path: the folder's own name only. ValueError when it is
    no folder."""
    import os
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("That is no folder.")
    files: List[HubFile] = []
    truncated = False
    for root, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            path = Path(root) / name
            if name.startswith(".") or path.is_symlink() or not path.is_file():
                continue
            if len(files) >= MAX_FILES:
                truncated = True
                break
            files.append(HubFile(path.relative_to(folder).as_posix(), path.stat().st_size))
        if truncated:
            break
    config = _json_file(folder / "config.json")
    card = front_matter(folder / "README.md")
    licence, restrictive = classify_license(card.get("license"))
    facts = ModelFacts(repo="", commit="", license=licence, license_restrictive=restrictive, source="folder",
                       folder_name=folder.name[:100], files=files, files_truncated=truncated,
                       pipeline_tag=task_word(config.get("pipeline_tag") or card.get("pipeline_tag")),
                       library_name=task_word(config.get("library_name") or card.get("library_name")))
    facts.total_bytes = sum(f.size or 0 for f in files)
    labels = config.get("id2label")
    if isinstance(labels, dict) and 0 < len(labels) <= 100000:
        facts.classes = len(labels)
    facts.image_size = _size_of(config.get("image_size")) or \
        _size_of(_json_file(folder / "preprocessor_config.json").get("size"))
    return facts


def _error_name(e: BaseException) -> str:
    return e.__class__.__name__


def stored_token(secrets: Any) -> Optional[str]:
    """The `hf_token` the person stored in the framework's vault `secrets`, or None (none stored, or a vault that
    cannot be read). With the vault in the store service, hf_service.SERVICE_TOKEN when one is stored there: the
    stand-in every caller passes on, never the token itself (part 3e-2b)."""
    from orchestrator.Core.secret_send import in_service, stored
    if secrets is None:
        return None
    if in_service(secrets):
        from orchestrator.Core.hf_service import SECRET, SERVICE_TOKEN
        return SERVICE_TOKEN if stored(secrets, SECRET) else None
    try:
        value = secrets.get_secret("hf_token")
    except Exception:  # noqa: BLE001 - a locked vault is "no token"
        return None
    return value if isinstance(value, str) and value.strip() else None


def hub_api(token: Any = False):
    """huggingface_hub's HfApi with `token` (False: none at all) and pinned to huggingface.co: without the pin
    huggingface_hub sends every call, with the token, to the host in HF_ENDPOINT, and an HfApi made without a token
    sends the implicit one (HF_TOKEN, the Hugging Face home folder's token file). The one Hub API of the framework:
    HubClient, the GUI browser's search, licence check, file list, download and Take over (ModelManager), the build
    plan's look-up (hf_lookup.look_up), the GUI's commit check of an identical build (BuildService.model_commit) and
    the Builder's staging all come through here; tests/test_hf_online.py fails on an HfApi made anywhere else."""
    from huggingface_hub import HfApi
    from orchestrator.Core.hf_service import SERVICE_TOKEN
    if token == SERVICE_TOKEN:   # the token kept in the store service: its requests go through the forwarder
        install_hub_client()
    return HfApi(endpoint=HUB_URL, token=token or False)


_HUB_CLIENT = {"installed": False}
_HUB_CLIENT_LOCK = threading.Lock()


def install_hub_client() -> None:
    """huggingface_hub's client factory with hf_service.hub_client, once per process (part 3e-2b): requests that
    carry the stand-in for the token in the store service go through its forwarder, every other one through the
    library's own client unchanged."""
    with _HUB_CLIENT_LOCK:
        if _HUB_CLIENT["installed"]:
            return
        from huggingface_hub import utils as hub_utils
        from huggingface_hub.utils import _http as hub_http
        from orchestrator.Core.hf_service import hub_client
        hub_utils.set_client_factory(hub_client(hub_http.default_client_factory))
        _HUB_CLIENT["installed"] = True


T = TypeVar("T")


def needs_token(info: Any) -> bool:
    """Hugging Face needs a token for this repository: its information (model_info) says it is gated (any gating mode)
    or private. Public files and listings are fetched without one."""
    return gating(getattr(info, "gated", False)) != "false" or getattr(info, "private", False) is True


def refused_without_token(error: BaseException) -> bool:
    """The Hub answered a request with 401 or 403 (a private repository, which huggingface_hub reports as
    RepositoryNotFoundError, or a gated one, GatedRepoError): the one other case in which the token is sent."""
    try:
        from huggingface_hub.errors import GatedRepoError
    except ImportError:  # pragma: no cover - huggingface_hub is a dependency
        GatedRepoError = ()
    if GatedRepoError and isinstance(error, GatedRepoError):
        return True
    return getattr(getattr(error, "response", None), "status_code", None) in (401, 403)


def tokenless_first(call: Callable[[Any], T], token: Optional[str]) -> T:
    """`call(False)`: the request without a token. Only when Hugging Face refused it (refused_without_token) and there
    is a token, one request more with it (`call(token)`); the callers build that request with hub_api, so it goes to
    huggingface.co only. Every other answer, and a refusal without a token to send, is the caller's as it came."""
    try:
        return call(False)
    except Exception as e:  # noqa: BLE001 - only a refusal is asked again, with the token
        if not token or not refused_without_token(e):
            raise
    return call(token)


def offline(config: Any) -> bool:
    """Offline mode (the setting offline_mode) of `config` (a ConfigManager, a dict or a stand-in with get); False
    when it cannot be read. The check of every Hugging Face caller (HubClient, ModelManager). Deprecated name: it
    delegates to the framework's one offline check, utils/locality.offline_mode."""
    from orchestrator.utils.locality import offline_mode
    return offline_mode(config)


def offline_refusal() -> "HubError":
    """The refusal of a Hugging Face call in offline mode, raised before any network request: reason code
    not_supported, the facts catalogue's blocker offline_mode and the AI's next step; a person reads person_text."""
    return HubError("Hugging Face is not used in offline mode.", code="not_supported", next=OFFLINE_NEXT,
                    blocker="offline_mode")


def person_text(error: BaseException, lang: Optional[str] = None) -> str:
    """What a window or the command line shows a person for a failed Hugging Face call, in the person's language:
    offline mode in plain words (what is refused, hf.offline, and what the person can do: the facts catalogue's
    action for the blocker offline_mode, the words every other offline refusal shows the person), a disk that cannot
    hold it (disk_plan.person_reason), any other error as its own text."""
    if getattr(error, "blocker", "") == "offline_mode":
        from orchestrator.tools.facts_catalog import person_action_text
        from orchestrator.utils.localization import ui_text
        return " ".join(t for t in (ui_text("hf.offline", lang), person_action_text("offline_mode", lang)) if t)
    from orchestrator.Core.disk_plan import person_reason
    return person_reason(error, lang)


def hub_error(e: BaseException, what: str, with_token: Any) -> "HubError":
    """A failed Hub call as the HubError a person and an AI read: a gated repository the token cannot read, a missing
    revision or repository, or the Hub not reachable. `with_token`: whether a token was sent (permission_denied rather
    than needs_person), or a callable that tells it, asked only for a gated repository. Never names the token."""
    try:
        from huggingface_hub.errors import (GatedRepoError, RepositoryNotFoundError, RevisionNotFoundError)
    except ImportError:  # pragma: no cover - huggingface_hub is a dependency
        GatedRepoError = RepositoryNotFoundError = RevisionNotFoundError = ()
    if isinstance(e, HubError):
        return e
    if GatedRepoError and isinstance(e, GatedRepoError):
        return HubError(f"{what}: the repository is gated and the stored token has no access.",
                        code="permission_denied" if (with_token() if callable(with_token) else with_token)
                        else "needs_person", next=TOKEN_NEXT)
    if RevisionNotFoundError and isinstance(e, RevisionNotFoundError):
        return HubError(f"{what}: that revision does not exist.", code="unknown_id",
                        next="Call get_hf_model_info without a revision for the current commit.")
    if RepositoryNotFoundError and isinstance(e, RepositoryNotFoundError):
        return HubError(f"{what}: no such repository (or a private one the stored token cannot read).",
                        code="unknown_id", next="Check the repository id; search_hf_models finds models.")
    return HubError(f"{what}: Hugging Face could not be reached or answered with an error ({_error_name(e)}).",
                    code="failed", next="Try again later; tell the person if it keeps failing.")


class HubClient:
    """The Hub as AI callers use it. `api_factory(token)` gives an HfApi (tests replace it)."""

    def __init__(self, framework, api_factory: Optional[Callable[[Any], Any]] = None):
        self.framework = framework
        self._api_factory = api_factory

    # --- the stored token, never an implicit one ---------------------------------------------------------------

    def token(self) -> Optional[str]:
        """The stored token (stored_token: the stand-in once the vault moved into the store service), or None."""
        return stored_token(getattr(self.framework, "secrets_manager", None))

    def token_arg(self):
        """The stored token, or False: huggingface_hub then sends no token at all (never one from HF_TOKEN or the
        Hugging Face home folder)."""
        return self.token() or False

    def api(self, token: Any = None):
        """The Hub's API with `token` (False: none at all), or with the stored token when `token` is None."""
        token = self.token_arg() if token is None else token
        if self._api_factory is not None:
            return self._api_factory(token)
        return hub_api(token)

    def offline(self) -> bool:
        return offline(getattr(self.framework, "config", None))

    def check_online(self) -> None:
        if self.offline():
            raise offline_refusal()

    def _failed(self, e: BaseException, what: str) -> HubError:
        return hub_error(e, what, lambda: bool(self.token()))

    # --- search -------------------------------------------------------------------------------------------------

    def search(self, query: str, limit: int = 20, gated_mode: str = "free") -> List[Dict[str, Any]]:
        """Models matching `query`, most downloaded first. gated_mode free (only models that download without
        accepting conditions), gated (only gated ones) or any."""
        self.check_online()
        flag = {"free": False, "gated": True, "any": None}[gated_mode]
        try:  # a listing is public: never with the token
            models = list(self.api(False).list_models(search=query, limit=limit, sort="downloads", gated=flag,
                                                      expand=["gated", "downloads", "likes", "tags"], token=False))
        except Exception as e:  # noqa: BLE001 - every failure is an error, never an empty list
            raise self._failed(e, "The search failed") from None
        found = []
        for m in models:
            mode = gating(getattr(m, "gated", False))
            if gated_mode == "free" and mode != "false":
                continue  # the Hub filters already; a model it lets through anyway is still left out
            licence = next((t.split(":", 1)[1] for t in (getattr(m, "tags", None) or []) if
                            isinstance(t, str) and t.startswith("license:")), "unknown")
            found.append({"id": str(getattr(m, "id", "") or getattr(m, "modelId", "")), "gated": mode,
                          "downloads": int(getattr(m, "downloads", 0) or 0), "likes": int(getattr(m, "likes", 0) or 0),
                          "license": licence})
        return found

    # --- one model ----------------------------------------------------------------------------------------------

    def access(self, repo: str, mode: str) -> TokenAccess:
        """Whether the stored token can read a gated repository, checked here: yes, no, no_token or not_needed."""
        if mode == "false":
            return "not_needed"
        if not self.token():
            return "no_token"
        try:
            self.api().auth_check(repo, token=self.token_arg())
            return "yes"
        except Exception as e:  # noqa: BLE001
            try:
                from huggingface_hub.errors import GatedRepoError, RepositoryNotFoundError
                if isinstance(e, (GatedRepoError, RepositoryNotFoundError)):
                    return "no"
            except ImportError:  # pragma: no cover
                pass
            raise self._failed(e, "The access check failed") from None

    def info(self, repo: str, revision: Optional[str] = None, with_files: bool = True) -> ModelFacts:
        self.check_online()
        if not REPO_ID.match(repo or ""):
            raise HubError(f"'{repo}' is not a Hugging Face repository id (owner/name).", code="invalid_value",
                           next="Give owner/name, e.g. Qwen/Qwen2.5-0.5B-Instruct.")
        if revision is not None and not COMMIT.match(revision):
            raise HubError("A revision is a 40-character commit hash.", code="invalid_value",
                           next="Leave revision out for the current commit.")
        sent: List[Any] = []

        def model_info(token: Any):
            sent.append(token)
            return self.api(token).model_info(repo, revision=revision, files_metadata=with_files, token=token)
        try:  # without the token; with it only when the Hub refused that (a private repository)
            info = tokenless_first(model_info, self.token())
        except Exception as e:  # noqa: BLE001
            raise self._failed(e, f"The lookup of {repo} failed") from None
        card = getattr(info, "card_data", None)
        card_get = (lambda k: card.get(k)) if hasattr(card, "get") else (lambda k: getattr(card, k, None))
        raw_licence = card_get("license") if card is not None else None
        if raw_licence is None:
            raw_licence = next((t.split(":", 1)[1] for t in (getattr(info, "tags", None) or [])
                                if isinstance(t, str) and t.startswith("license:")), None)
        licence, restrictive = classify_license(raw_licence)
        facts = ModelFacts(repo=repo, commit=str(getattr(info, "sha", "") or ""), license=licence,
                           license_restrictive=restrictive, gated=gating(getattr(info, "gated", False)),
                           private=getattr(info, "private", False) is True or bool(sent and sent[-1]))
        facts.pipeline_tag = task_word(getattr(info, "pipeline_tag", None)
                                       or (card_get("pipeline_tag") if card is not None else None))
        facts.library_name = task_word(getattr(info, "library_name", None)
                                       or (card_get("library_name") if card is not None else None))
        if licence.lower() == "other" and card is not None:
            facts.license_name = str(card_get("license_name") or "")[:200]
            facts.license_link = str(card_get("license_link") or "")[:500]
        safetensors = getattr(info, "safetensors", None)
        total = getattr(safetensors, "total", None) if safetensors is not None else None
        facts.parameters = int(total) if isinstance(total, (int, float)) and total > 0 else None
        siblings = list(getattr(info, "siblings", None) or [])
        facts.files_truncated = len(siblings) > MAX_FILES
        for s in siblings[:MAX_FILES]:
            facts.files.append(hub_file(s))
        facts.total_bytes = sum(f.size or 0 for f in facts.files)
        facts.token_access = "yes" if facts.private and facts.gated == "false" else self.access(repo, facts.gated)
        base = card_get("base_model") if card is not None else None
        base = base[0] if isinstance(base, (list, tuple)) and base else base
        if isinstance(base, str) and REPO_ID.match(base) and base != repo:
            facts.base_model = base
            try:
                base_info = tokenless_first(lambda token: self.api(token).model_info(base, token=token), self.token())
                base_card = getattr(base_info, "card_data", None)
                base_raw = (base_card.get("license") if hasattr(base_card, "get")
                            else getattr(base_card, "license", None)) if base_card is not None else None
                facts.base_license, facts.base_license_restrictive = classify_license(base_raw)
                facts.base_gated = gating(getattr(base_info, "gated", False))
            except Exception:  # noqa: BLE001 - unknown is shown as unknown, and keeps the file out of every grant
                facts.base_license, facts.base_license_restrictive, facts.base_gated = "unknown", "unknown", None
        return facts


# --- the fetcher ---------------------------------------------------------------------------------------------------

def _is_hub(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host == HUB_HOST or host.endswith(".huggingface.co") or host.endswith(".hf.co")


class HubFetcher(PinnedDownloader):
    """One file of one commit, resumable and stoppable. The token goes only into the request to huggingface.co, and
    only where Hugging Face needs it: from the first request when the repository is gated or private (`token_needed`,
    the caller read it from the repository's information: needs_token), otherwise only after the Hub refused a request
    without it (401/403), then one request with it."""

    def __init__(self, token: Optional[str] = None, stop: Optional[threading.Event] = None, session=None,
                 sleep=None, logger=None, *, token_needed: bool = True):
        if sleep is None:  # the downloader's own default wait
            super().__init__(session=session, logger=logger)
        else:
            super().__init__(session=session, logger=logger, sleep=sleep)
        self._token = token
        self._send_token = bool(token) and token_needed
        self.stop = stop or threading.Event()
        from orchestrator.Core.hf_service import SERVICE_TOKEN, mount_fetcher
        if token == SERVICE_TOKEN:   # the token kept in the store service: its requests go through the forwarder
            mount_fetcher(self.session)

    @staticmethod
    def url(repo: str, commit: str, filename: str) -> str:
        return f"{HUB_URL}/{repo}/resolve/{commit}/{quote(filename)}"

    # The range download itself is PinnedDownloader._download_range, the one implementation (its retries, its refusal
    # of a size on the server other than the Hub lists, the TLS host in the error, and a clear error for any other
    # request error or a .part file that cannot be written); the fetcher adds only what is Hugging Face's own.

    def _request_headers(self, url: str, have: int) -> Dict[str, str]:
        headers = super()._request_headers(url, have)
        if self._send_token and self._token and urlparse(url).hostname == HUB_HOST:
            headers["Authorization"] = f"Bearer {self._token}"   # never to the file storage a redirect leads to
        return headers

    def _range(self, url: str, part: Path, have: int, size: int, name: str, progress) -> None:
        """The range download; a refusal (401/403) of a request without the token is asked once more with it."""
        try:
            self._download_range(url, part, have, size, name, progress, self.stop)
        except HubError as e:
            if e.code != "permission_denied" or self._send_token or not self._token:
                raise
            self._send_token = True   # Hugging Face needs it after all: one request with the token
            self._download_range(url, part, have, size, name, progress, self.stop)

    def _check_response(self, r: Any, name: str) -> None:
        if not str(r.url).startswith("https://") or not _is_hub(str(r.url)):
            raise self.error("Refusing a download that left Hugging Face's own servers.")
        if r.status_code in (401, 403):
            raise HubError(f"Hugging Face refused {name} (HTTP {r.status_code}).", code="permission_denied",
                           next=TOKEN_NEXT)

    def _stopped(self, name: str) -> Exception:
        return DownloadStopped(f"The download of {name} was stopped; the part already downloaded is kept.")

    def fetch_file(self, repo: str, commit: str, file: HubFile, dest: Path, progress=None,
                   attempts: int = 5) -> Tuple[Path, str]:
        """Downloads `file` of `repo` at `commit` to `dest` (resuming its .part file); returns the path and its
        sha256. A file with an LFS sha256 must match it; a small file without one is pinned by its size and commit,
        its sha256 computed after the download."""
        if not COMMIT.match(commit or ""):
            raise IntegrityError("No commit pinned; refusing to download.")
        if not isinstance(file.size, int) or file.size < 0:
            raise IntegrityError(f"The Hub lists no size for {file.name}; refusing to download it.")
        url = self.url(repo, commit, file.name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.lock_class(dest.with_name(f".{dest.name}.lock"), sleep=self._sleep):
            if dest.is_file() and dest.stat().st_size == file.size:
                digest = sha256_file(dest)
                if file.sha256 is None or digest_matches(digest, file.sha256):
                    return dest, digest  # complete and verified by an earlier run
            part = dest.with_name(dest.name + ".part")
            if file.size == 0:
                part.write_bytes(b"")
            for attempt in range(1, attempts + 1):
                have = part.stat().st_size if part.exists() else 0
                if have > file.size:
                    part.unlink()
                    have = 0
                if have == file.size and part.exists():
                    break
                try:
                    self._range(url, part, have, file.size, file.name, progress)
                    if part.exists() and part.stat().st_size >= file.size:
                        break
                except _Retry as e:
                    if self.logger:
                        self.logger.warning(f"Download of {file.name} interrupted ({e}), attempt {attempt}/{attempts}")
                if attempt == attempts:
                    raise self.error(f"Download of {file.name} did not complete after {attempts} attempts; start it "
                                     "again to resume.")
                self._sleep(min(2 ** attempt, 15))
            actual = part.stat().st_size
            digest = sha256_file(part)
            if actual != file.size or (file.sha256 is not None and not digest_matches(digest, file.sha256)):
                part.unlink(missing_ok=True)
                raise IntegrityError(f"{file.name} does not match what Hugging Face lists for commit {commit[:12]} "
                                     f"(expected {file.size} bytes" + (f", sha256 {file.sha256}" if file.sha256 else "")
                                     + f"; got {actual} bytes, sha256 {digest}). It was deleted and is not used.")
            replace_file(part, dest)   # tried again for a moment on Windows while a reader has `dest` open
            return dest, digest


# --- fastembed's models (DESIGN round 25 Q2: through the framework's fetcher into fastembed's cache) --------------

def cache_folder(cache_dir: Path, repo: str) -> Path:
    """`<cache_dir>/models--<owner>--<name>`: where huggingface_hub's cache layout (the one fastembed reads) keeps a
    repository."""
    return Path(cache_dir) / f"models--{folder_name(repo)}"


def cached_snapshot(cache_dir: Path, repo: str, required: Any) -> Optional[Path]:
    """The folder of `repo`'s current files in huggingface_hub's cache layout (`refs/main` names the commit, its files in
    `snapshots/<commit>/`) when every one of `required` is there; None otherwise. Reads only, never asks anybody: also
    a copy fastembed downloaded itself is found."""
    storage = cache_folder(cache_dir, repo)
    try:
        commit = (storage / "refs" / "main").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    if not COMMIT.match(commit):
        return None
    folder = storage / "snapshots" / commit
    names = list(required)
    return folder if names and all(safe_filename(n) and (folder / n).is_file() for n in names) else None


def _still_to_write(folder: Path, files: List["HubFile"]) -> int:
    """The bytes the fetcher still writes into `folder` for `files`: nothing for a file there complete, the rest of a
    resumable `.part` file, the whole size otherwise."""
    need = 0
    for file in files:
        size = int(file.size or 0)
        dest = folder / file.name
        part = dest.with_name(dest.name + ".part")
        try:
            if dest.is_file() and dest.stat().st_size == size:
                continue
            have = part.stat().st_size if part.is_file() else 0
        except OSError:
            have = 0
        need += size - have if 0 <= have <= size else size
    return need


def fetch_snapshot(cache_dir: Path, repo: str, required: Any, optional: Any = (), *, offline: bool = False,
                   stop: Optional[threading.Event] = None, api: Any = None, fetcher: Any = None, ledger: Any = None,
                   owner: str = "knowledge", disk_usage: Any = None) -> Optional[Path]:
    """The files fastembed loads for one model, in fastembed's cache (huggingface_hub's layout, so a copy fastembed
    downloaded itself is used as it is): the folder holding `required` (the model file and its extra files) and those
    of `optional` (config and tokenizer files) the repository has. A model already there is used without asking
    anybody; in offline mode only that (None when it is not there: the caller says the model is not on this computer).
    Otherwise it is fetched like every Hugging Face download of the framework: the repository's current commit looked
    up on huggingface.co (hub_api, never the host in HF_ENDPOINT), each file through HubFetcher (resumable, checked
    against the Hub's size and sha256 before it gets its name), without any token: fastembed's models are public, and a
    gated or private repository is refused here. HubError (and the fetcher's errors) when it cannot be done.
    The one disk rule comes first, as for every download (Core/disk_plan room with the reserve and what other calls
    reserved in `ledger`, the per-user ReservationLedger): disk_plan.InsufficientSpace with its text when the files do
    not fit; while they download they hold their own reservation in the ledger, recorded as landed as each file
    arrives and released when the fetch ends, fails or stops. `api` (a factory per token), `fetcher` and `disk_usage`
    stand in for the Hub and the disk in tests."""
    required = [str(n) for n in required]
    found = cached_snapshot(cache_dir, repo, required)
    if found is not None or offline:
        return found
    if not REPO_ID.match(repo or "") or not all(safe_filename(n) for n in required):
        raise HubError(f"'{repo}' cannot be fetched as a model of the knowledge base.", code="invalid_value")
    try:
        info = _api_for(api or hub_api)(False).model_info(repo, files_metadata=True, token=False)
    except Exception as e:  # noqa: BLE001 - every failure is the caller's error message
        raise hub_error(e, f"The lookup of {repo} failed", False) from None
    commit = str(getattr(info, "sha", "") or "")
    if not COMMIT.match(commit):
        raise HubError(f"The commit of {repo} could not be found out on Hugging Face; nothing was downloaded.")
    if needs_token(info):
        raise HubError(f"{repo} is gated or private; the knowledge base's models are downloaded only from public "
                       "repositories, without a token.", code="not_supported")
    files = {f.name: f for f in (hub_file(s) for s in getattr(info, "siblings", None) or [])}
    missing = [n for n in required if n not in files]
    if missing:
        raise HubError(f"{repo} has no file {missing[0]} at commit {commit[:12]}; nothing was downloaded.",
                       code="unknown_id")
    names = required + [str(n) for n in optional if str(n) in files and str(n) not in required and safe_filename(n)]
    folder = cache_folder(cache_dir, repo) / "snapshots" / commit
    from orchestrator.Core.disk_plan import LandedMeter, refusal, room
    need = _still_to_write(folder, [files[n] for n in names])
    what = f"download the knowledge base model {repo}"
    problem = refusal([room(Path(cache_dir), need, label="models", what=what, ledger=ledger,
                            disk_usage=disk_usage)], "the download") if need else None
    if problem is not None:
        raise problem
    reservation = reserve_space(ledger, Path(cache_dir), need, owner, repo, need_label="models", what=what,
                                key=f"{repo}/{commit}", disk_usage=disk_usage)
    meter = LandedMeter(ledger, reservation.rid) if isinstance(reservation, LedgerReservation) else None
    if meter is not None:
        meter.watch(folder)
    try:
        fetcher = fetcher or HubFetcher(stop=stop)
        for name in names:
            fetcher.fetch_file(repo, commit, files[name], folder / name)
            if meter is not None:
                meter.report()
    finally:
        reservation.release()
    refs = cache_folder(cache_dir, repo) / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    temporary = refs / ".main.tmp"
    temporary.write_text(commit, encoding="utf-8")
    replace_file(temporary, refs / "main")
    return folder


# --- disk space ----------------------------------------------------------------------------------------------------

_RESERVED: Dict[str, int] = {}
_RESERVED_LOCK = threading.Lock()


def reserve_bytes(total: int) -> int:
    """The reserve a file system keeps free: 2 GiB or 2 % of its size, whichever is larger (design 6.5; the one rule
    of disk_plan, shared with the build tools)."""
    from orchestrator.Core.disk_plan import reserve_for
    return reserve_for(int(total))


def standing_reserve_bytes(total: int) -> int:
    """The larger reserve a call under a standing approval must leave: 20 GiB or 10 %, whichever is larger (design
    6.5, disk_plan's rule); a call that does not leave it asks the person instead."""
    from orchestrator.Core.disk_plan import reserve_for
    return reserve_for(int(total), standing=True)


def disk_check(folder: Path, needed: int, ledger: Any = None) -> Dict[str, int]:
    """Free space, reserve and space other accepted calls reserved on the file system of `folder`: with `ledger`
    (disk_plan.ReservationLedger in the per-user folder) every process's downloads and builds, the same ledger builds
    use; without one only this process's downloads. `fits`: the normal reserve is left; `fits_standing`: the larger
    reserve of a standing approval is left too. The numbers are disk_plan.room's (the one disk rule); OSError when the
    disk cannot be measured."""
    from orchestrator.Core.disk_plan import room
    check = room(Path(folder), int(needed), ledger=ledger)
    if ledger is None:
        with _RESERVED_LOCK:
            check.reserved_by_others = sum(_RESERVED.values())
    # `after`: what stays free after this and every reservation; `tight`: it fits, but with less than twice the
    # reserve left (DiskCheck's verdict, a situation warning of the facts catalogue)
    return {"free": check.free, "reserve": check.reserve, "reserved": check.reserved_by_others,
            "needed": check.needed, "fits": check.fits, "after": check.after, "tight": check.verdict == "tight",
            "fits_standing": check.after >= standing_reserve_bytes(check.total)}


class Reservation:
    """Space reserved for one accepted download until it ends (in this process)."""

    def __init__(self, key: str, size: int):
        self.key = key
        with _RESERVED_LOCK:
            _RESERVED[key] = int(size)

    def release(self) -> None:
        with _RESERVED_LOCK:
            _RESERVED.pop(self.key, None)


class LedgerReservation:
    """Space reserved in the ledger every process of this user shares (disk_plan.ReservationLedger), until release()."""

    def __init__(self, ledger: Any, rid: str):
        self.ledger, self.rid = ledger, rid

    def release(self) -> None:
        self.ledger.release(self.rid)


def reserve_space(ledger: Any, folder: Path, size: int, owner: str, label: str, *, need_label: str, what: str,
                  key: str, standing: bool = False, disk_usage: Any = None, call: str = "the download",
                  estimate: bool = False):
    """The space an accepted call (a download, a package) will write into `folder`, held until it ends: in the ledger
    (checked again under its lock, so two calls prepared together cannot both take the same space; a call under a
    standing approval must leave the larger reserve), or, without a ledger or bytes, this process's Reservation under
    `key`. Released with release(). When the space is gone meanwhile: disk_plan.InsufficientSpace as the one disk
    rule refuses (disk_plan.refusal): `call` named ("the download", "the deployment package"), its size marked as an
    estimate with `estimate`, the plain next step in the message and as `next`, and the person's `steps`."""
    if ledger is None or not size:
        return Reservation(key, int(size))
    from orchestrator.Core.disk_plan import DiskNeed, InsufficientSpace, refusal
    try:
        rid, _ = ledger.reserve([DiskNeed(need_label, Path(folder), int(size), what)], owner, label,
                                standing=standing, disk_usage=disk_usage)
    except InsufficientSpace as e:
        raise (refusal(e.checks, call, estimate=estimate) or e) from None
    return LedgerReservation(ledger, rid)


# --- the person's own download (the GUI's Hugging Face browser, DESIGN round 11 A6) -------------------------------

def _api_for(api: Any) -> Callable[[Any], Any]:
    """`api` as a factory of the Hub's API per token: a factory as it is, an API object (a test's stand-in) for every
    token (each call names its token, so the object's own does not decide)."""
    return api if callable(api) and not hasattr(api, "model_info") else (lambda _token: api)


def repository_file(api: Any, repo: str, filename: str, token: Any = False,
                    revision: Optional[str] = None) -> Tuple[str, HubFile, int, bool]:
    """(commit, file, size, token needed): the commit (`revision`, else the current one) of `repo` and its file
    `filename` with the size and LFS sha256 the Hub lists for that commit (what HubFetcher checks the download
    against; the size also on its own, as it is always known here), and
    whether Hugging Face needs the token for the file (the repository is gated or private: needs_token, or the
    look-up was refused without the token). `api`: the Hub's API, or a factory of it per token (hub_api); `token`:
    the person's token or False (never an implicit one), sent only when the Hub refuses the look-up without it.
    HubError when the repository, the commit or the file is not there or the Hub lists no size."""
    if not REPO_ID.match(repo or ""):
        raise HubError(f"'{repo}' is not a Hugging Face repository id (owner/name).", code="invalid_value")
    if not safe_filename(filename):
        raise HubError("That file name cannot be used as a file on this computer.", code="invalid_value")
    api_for, sent = _api_for(api), []

    def model_info(t: Any):
        sent.append(t)
        return api_for(t).model_info(repo, revision=revision, files_metadata=True, token=t)
    try:
        info = tokenless_first(model_info, token or None)
    except Exception as e:  # noqa: BLE001 - every failure is the person's error message
        raise hub_error(e, f"The lookup of {repo} failed", bool(token)) from None
    commit = str(getattr(info, "sha", "") or "")
    if not COMMIT.match(commit):
        raise HubError(f"The commit of {repo} could not be found out on Hugging Face; nothing was downloaded.")
    file = next((hub_file(s) for s in getattr(info, "siblings", None) or [] if str(s.rfilename) == filename), None)
    if file is None:
        raise HubError(f"{repo} has no file '{filename}' at commit {commit[:12]}.", code="unknown_id")
    if file.size is None:
        raise HubError(f"Hugging Face lists no size for {filename}; it is not downloaded.", code="invalid_value")
    return commit, file, file.size, needs_token(info) or bool(sent and sent[-1])


def download_for_person(models_dir: Path, repo: str, filename: str, *, api: Any, token: Optional[str] = None,
                        ledger: Any = None, stop: Optional[threading.Event] = None,
                        progress: Optional[Callable[[str, int, int], None]] = None, owner: str = "gui",
                        disk_usage: Any = None) -> Path:
    """One file the person chose in the GUI's Hugging Face browser, through the same verified fetcher as the AI's
    download_hf_file (one code path): pinned to the commit looked up first (repository_file), into
    download_path(models_dir, ...), resumable from its `.part` file, checked against the Hub's size and sha256 before
    it gets its name, stopped between two chunks by `stop` (DownloadStopped; the part stays). The one disk rule comes
    first (Core/disk_plan room with the reserve and what other calls reserved in `ledger`): disk_plan.InsufficientSpace
    with its checks when the file does not fit, so the window shows disk_plan.person_reason in the person's language.
    While it runs the download holds its own reservation in the ledger (released when it ends, fails or stops), so a
    build or another download started meanwhile counts its space. `api`: the Hub's API or a factory of it per token
    (hub_api); `token` (typed or stored) goes only where Hugging Face needs it (repository_file, HubFetcher's
    token_needed). Returns the file's path."""
    from orchestrator.Core.disk_plan import refusal, room
    commit, file, size, needed = repository_file(api, repo, filename, token or False)
    dest = download_path(models_dir, repo, commit, filename)
    part = dest.with_name(dest.name + ".part")
    try:
        done = dest.is_file() and dest.stat().st_size == size
        have = part.stat().st_size if part.is_file() else 0
    except OSError:
        done, have = False, 0
    if have > size:
        have = 0  # the fetcher starts such a part again from its first byte
    need = 0 if done else size - have
    what = f"download {filename}"
    # Nothing to write (the file is there complete and only checked): nothing for the disk rule to refuse.
    problem = refusal([room(Path(models_dir), need, label="models", what=what, ledger=ledger,
                            disk_usage=disk_usage)], "the download") if need else None
    if problem is not None:
        raise problem
    reservation = reserve_space(ledger, Path(models_dir), need, owner, f"{repo}/{filename}", need_label="models",
                                what=what, key=f"{repo}/{commit}/{filename}", disk_usage=disk_usage)
    try:
        fetcher = HubFetcher(token=token or None, stop=stop, token_needed=needed)
        path, _digest = fetcher.fetch_file(repo, commit, file, dest, progress=progress)
    finally:
        reservation.release()
    return path

