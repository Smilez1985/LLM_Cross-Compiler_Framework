#!/usr/bin/env python3
"""
The public ranking of models that decides whether an expert is stronger than Ditto's own model (DESIGN, Ditto as the
pilot in the module wizard, step 3c-1; the maintainer's decisions of 2026-11-23, 2026-11-28 and 2026-11-29): never a
ranking the framework makes up.

Three sources, one read on the person's request only (never by an AI, never in offline mode):

- Artificial Analysis' Intelligence Index through its free API (GET /api/v2/language/models/free with the person's
  own key in x-api-key, 100 requests a day; attribution required; its terms allow no copy beyond this computer);
- LMArena's text leaderboard (lmarena-ai/leaderboard-dataset on Hugging Face, config text, split latest, the rows of
  category overall, read as JSON through Hugging Face's rows API; CC BY 4.0);
- Epoch AI's Capabilities Index (epoch_capabilities_index/eci_scores.csv in Epoch AI's benchmark data; CC BY 4.0).

The rows are kept on this computer only (ranking_file, written atomically and readable by this user alone), with the
source, its licence, the attribution, the date the source gives and the date it was fetched; never in the repository.
configs/model_ranking_aliases.yml maps a source's model name to the catalogue's exact provider:model, written by
hand. compare() names both ranks, the source and its date: an expert ranked below or equal to Ditto's model is
refused, a model the ranking or the alias table does not list gets a warning and the person decides.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

import yaml
from orchestrator.utils.actors import require_person as person_only
from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import Number, in_language, said_of, say

ALIASES_FILE = Path(__file__).resolve().parents[2] / "configs" / "model_ranking_aliases.yml"
RANKING_FILE = "model_ranking.json"
SECRET = "artificial_analysis_api_key"     # the person's key for Artificial Analysis, in the framework's secrets
MAX_BYTES = 8 * 1024 * 1024                # one page of a source (the Epoch AI archive is about 2.4 MB)
PAGE_ROWS = 100                            # Hugging Face's rows API gives at most 100 rows per request
MAX_PAGES = 20
ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}:[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


@dataclass(frozen=True)
class Source:
    id: str
    label: str
    url: str
    licence: str
    attribution: str
    needs_key: bool = False


SOURCES: Dict[str, Source] = {
    "lmarena": Source(
        "lmarena", "LMArena text leaderboard (overall)",
        "https://datasets-server.huggingface.co/filter?dataset=lmarena-ai/leaderboard-dataset&config=text"
        "&split=latest", "CC BY 4.0",
        "Source: LMArena, lmarena-ai/leaderboard-dataset on Hugging Face, CC BY 4.0"),
    "epoch": Source(
        "epoch", "Epoch AI Capabilities Index", "https://epoch.ai/data/benchmark_data.zip", "CC BY 4.0",
        "Source: Epoch AI, 'Capabilities & benchmarking', https://epoch.ai/benchmarks, CC BY 4.0"),
    "artificial_analysis": Source(
        "artificial_analysis", "Artificial Analysis Intelligence Index",
        "https://artificialanalysis.ai/api/v2/language/models/free",
        "Artificial Analysis Terms of Use and Data Platform Terms (no copy beyond this computer)",
        "Source: Artificial Analysis, https://artificialanalysis.ai/", needs_key=True),
}


class RankingError(Exception):
    """A source that could not be read or understood; the message is the person's."""


@dataclass
class Row:
    name: str
    score: float
    detail: str = ""     # what else the source says (its own rank, an index version, a date)


@dataclass
class Ranking:
    source: str
    rows: List[Row]
    source_date: str = ""       # the date the source gives (its publication), "" when it gives none
    fetched: str = ""           # when this computer fetched it (UTC, ISO 8601)
    version: str = ""           # the index's version where the source names one

    @property
    def meta(self) -> Source:
        return SOURCES[self.source]

    def position(self, name: str) -> Optional[int]:
        """1-based place of `name` by score (ties share the better place)."""
        scores = sorted((r.score for r in self.rows), reverse=True)
        mine = next((r.score for r in self.rows if r.name == name), None)
        return None if mine is None else scores.index(mine) + 1

    def as_json(self) -> Dict[str, Any]:
        meta = self.meta
        return {"source": self.source, "label": meta.label, "licence": meta.licence, "attribution": meta.attribution,
                "source_date": self.source_date, "fetched": self.fetched, "version": self.version,
                "rows": [asdict(r) for r in self.rows]}


def require_person(actor: Any) -> str:
    """`actor` when it is the person in the GUI or at the terminal; PermissionError for an AI (utils/actors)."""
    return person_only(actor, "Fetching a model ranking")


def _number(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _name(value: Any) -> str:
    text = " ".join(str(value or "").split())
    return text[:160] if text and all(ch.isprintable() for ch in text) else ""


def parse_artificial_analysis(pages: List[bytes]) -> Ranking:
    """The free models list: per model its `slug` and its Intelligence Index; a model without an index is left out."""
    rows, version = [], ""
    for raw in pages:
        try:
            data = json.loads(raw)
        except ValueError:
            raise RankingError(say("ranking.said.aa_no_json")) from None
        if not isinstance(data, dict) or not isinstance(data.get("data"), list):
            raise RankingError(say("ranking.said.aa_no_list"))
        version = str(data.get("intelligence_index_version") or version)
        for item in data["data"]:
            evaluations = item.get("evaluations") if isinstance(item, dict) else None
            score = _number((evaluations or {}).get("artificial_analysis_intelligence_index"))
            name = _name(item.get("slug")) if isinstance(item, dict) else ""
            if name and score is not None:
                rows.append(Row(name, score, _name(item.get("name"))))
    return Ranking("artificial_analysis", rows, version=version)


def parse_lmarena(pages: List[bytes]) -> Ranking:
    """The rows of category overall: `model_name` and its `rating`, with its own `rank`."""
    rows, published = [], ""
    for raw in pages:
        try:
            data = json.loads(raw)
        except ValueError:
            raise RankingError(say("ranking.said.hf_no_json")) from None
        for item in (data.get("rows") if isinstance(data, dict) else None) or []:
            row = item.get("row") if isinstance(item, dict) else None
            if not isinstance(row, dict) or row.get("category") != "overall":
                continue
            name, score = _name(row.get("model_name")), _number(row.get("rating"))
            if name and score is not None:
                rank = _number(row.get("rank"))
                rows.append(Row(name, score, f"rank {int(rank)}" if rank is not None else ""))
                published = max(published, str(row.get("leaderboard_publish_date") or "")[:10])
    return Ranking("lmarena", rows, source_date=published)


def parse_epoch(archive: bytes) -> Ranking:
    """`Model` and its `eci` from epoch_capabilities_index/eci_scores.csv; the newest `date` is the source's date."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            text = z.read("epoch_capabilities_index/eci_scores.csv").decode("utf-8")
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError):
        raise RankingError(say("ranking.said.epoch_no_index")) from None
    reader = csv.DictReader(io.StringIO(text))
    if not {"Model", "eci"} <= set(reader.fieldnames or []):
        raise RankingError(say("ranking.said.epoch_no_columns"))
    rows, newest = [], ""
    for row in reader:
        name, score = _name(row.get("Model")), _number(row.get("eci"))
        if name and score is not None:
            rows.append(Row(name, score, str(row.get("date") or "")[:10]))
            newest = max(newest, str(row.get("date") or "")[:10])
    return Ranking("epoch", rows, source_date=newest)


def fetch(source: str, actor: str, *, key: Optional[str] = None, config: Any = None,
          get: Optional[Callable[[str, Dict[str, str]], bytes]] = None) -> Ranking:
    """One source read now, on the person's request (`actor`); offline mode refuses it (utils/locality). `key`: the
    person's key for a source that needs one. `get(url, headers) -> bytes` stands in for the download in tests."""
    require_person(actor)
    meta = SOURCES.get(source)
    if meta is None:
        raise RankingError(say("ranking.said.unknown_source", source=repr(source), known=", ".join(SOURCES)))
    from orchestrator.utils.locality import LocalityRefused, check_reach, offline_mode
    if offline_mode(config):
        verdict = check_reach(meta.url, config)
        if not verdict.local:
            raise LocalityRefused(verdict, say("ranking.said.fetching", label=meta.label))
    if meta.needs_key and not key:
        raise RankingError(say("ranking.said.needs_key", label=meta.label, secret=SECRET))
    if get is None:
        from orchestrator.utils.download import DownloadError, PinnedDownloader
        downloader = PinnedDownloader()

        def get(url: str, headers: Dict[str, str]) -> bytes:
            try:
                return downloader.get_bytes(url, MAX_BYTES, meta.label, headers=headers or None)
            except DownloadError as e:
                raise RankingError(say("ranking.said.not_fetched", label=meta.label, reason=said_of(e))) from None
    if source == "artificial_analysis":
        pages = []
        for page in range(1, MAX_PAGES + 1):
            raw = get(f"{meta.url}?page={page}", {"x-api-key": key or ""})
            pages.append(raw)
            try:
                more = bool(json.loads(raw).get("pagination", {}).get("has_more"))
            except (ValueError, AttributeError):
                more = False
            if not more:
                break
        ranking = parse_artificial_analysis(pages)
    elif source == "lmarena":
        pages = []
        where = quote("\"category\"='overall'", safe="")
        for page in range(MAX_PAGES):
            raw = get(f"{meta.url}&where={where}&offset={page * PAGE_ROWS}&length={PAGE_ROWS}", {})
            pages.append(raw)
            try:
                total = int(json.loads(raw).get("num_rows_total") or 0)
            except (ValueError, AttributeError):
                total = 0
            if (page + 1) * PAGE_ROWS >= total:
                break
        ranking = parse_lmarena(pages)
    else:
        ranking = parse_epoch(get(meta.url, {}))
    if not ranking.rows:
        raise RankingError(say("ranking.said.no_scores", label=meta.label))
    ranking.fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return ranking


def ranking_file(state_dir: Path) -> Path:
    return Path(state_dir) / RANKING_FILE


def save(state_dir: Path, ranking: Ranking) -> Path:
    """Keeps `ranking` as the one fetched last on this computer (atomic, readable by this user alone)."""
    from orchestrator.utils.atomic import write_private
    path = ranking_file(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_private(path, json.dumps(ranking.as_json(), indent=1, ensure_ascii=False))
    return path


def load(state_dir: Path) -> Optional[Ranking]:
    """The ranking fetched last on this computer; None when there is none or it cannot be read."""
    try:
        data = json.loads(ranking_file(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("source") not in SOURCES:
        return None
    rows = [Row(_name(r.get("name")), float(r["score"]), str(r.get("detail") or ""))
            for r in data.get("rows") or [] if isinstance(r, dict) and _number(r.get("score")) is not None
            and _name(r.get("name"))]
    return Ranking(data["source"], rows, str(data.get("source_date") or ""), str(data.get("fetched") or ""),
                   str(data.get("version") or ""))


def aliases(path: Path = ALIASES_FILE) -> Dict[str, Dict[str, str]]:
    """Per source the names it uses and the catalogue's provider:model of each (configs/model_ranking_aliases.yml)."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out: Dict[str, Dict[str, str]] = {}
    for source in SOURCES:
        table = data.get(source) or {}
        out[source] = {str(name): str(model) for name, model in table.items() if ID_RE.match(str(model))}
    return out


@dataclass
class Standing:
    model: str                     # provider:model
    name: str = ""                 # the source's name of its best-scored variant ("" when not listed)
    score: Optional[float] = None
    place: Optional[int] = None

    @property
    def listed(self) -> bool:
        return self.score is not None


@dataclass
class Comparison:
    """Ditto's model and the expert in one ranking: `state` stronger (the expert ranks above), refused (below or
    equal), unknown (one of them is not listed, or no ranking was fetched: the person decides after the warning)."""
    state: str
    ditto: Standing
    expert: Standing
    ranking: Optional[Ranking] = None
    notes: List[str] = field(default_factory=list)

    def lines(self, lang: Optional[str] = "en") -> List[str]:
        """The comparison as the person reads it, in `lang` (None: the UI language; the commands: English)."""
        return [in_language(line, lang) for line in self.said_lines()]

    def said_lines(self) -> List[str]:
        out: List[str] = []
        r = self.ranking
        if r is None:
            out.append(say("ranking.said.none"))
        else:
            out.append(say("ranking.said.head", label=r.meta.label, attribution=r.meta.attribution, **_dates(r)))
            for who, s in (("ditto", self.ditto), ("expert", self.expert)):
                out.append(say(f"ranking.said.{who}_listed", model=s.model, place=s.place, count=len(r.rows),
                               name=s.name, score=Number(f"{s.score:g}")) if s.score is not None
                           else say(f"ranking.said.{who}_unlisted", model=s.model))
        return out + list(self.notes)


def standing(ranking: Ranking, table: Dict[str, str], model: str) -> Standing:
    names = [name for name, target in table.items() if target == model]
    listed = [r for r in ranking.rows if r.name in names]
    if not listed:
        return Standing(model)
    best = max(listed, key=lambda r: r.score)
    return Standing(model, best.name, best.score, ranking.position(best.name))


def compare(ranking: Optional[Ranking], ditto_model: str, expert_model: str,
            table: Optional[Dict[str, Dict[str, str]]] = None) -> Comparison:
    """Whether `expert_model` ranks above `ditto_model` (both provider:model) in `ranking`; the same model is refused
    without a ranking (another model of the same provider is allowed)."""
    if ditto_model == expert_model:
        return Comparison("refused", Standing(ditto_model), Standing(expert_model), ranking,
                          [say("ranking.said.same_model")])
    if ranking is None:
        return Comparison("unknown", Standing(ditto_model), Standing(expert_model), None,
                          [say("ranking.said.you_decide")])
    names = (table or aliases()).get(ranking.source, {})
    ditto, expert = standing(ranking, names, ditto_model), standing(ranking, names, expert_model)
    if ditto.score is None or expert.score is None:   # not listed
        missing = [s.model for s in (ditto, expert) if not s.listed]
        return Comparison("unknown", ditto, expert, ranking,
                          [say("ranking.said.missing", model=missing[0]) if len(missing) == 1 else
                           say("ranking.said.missing_both", model=missing[0], other=missing[1])])
    if expert.score <= ditto.score:
        return Comparison("refused", ditto, expert, ranking,
                          [say("ranking.said.weaker")])
    return Comparison("stronger", ditto, expert, ranking)


def state_dir_of(framework: Any) -> Path:
    """The per-user folder the ranking is kept in (disk_plan.state_dir, else the runtime's default)."""
    from orchestrator.Core.disk_plan import state_dir
    from orchestrator.runtime.profile import default_state_dir
    return state_dir(framework) or Path(default_state_dir())


def fetch_for_person(framework: Any, source: str, actor: str) -> Ranking:
    """`llm-cli ditto archive ranking --fetch SOURCE` and the archive window's Fetch: the person's key from the
    framework's secrets where the source needs one, the offline rule from its settings; kept on this computer."""
    require_person(actor)
    from orchestrator.Core.secret_send import in_service, stored
    key = None
    get: Optional[Callable[[str, Dict[str, str]], bytes]] = None
    if source in SOURCES and SOURCES[source].needs_key:
        secrets = getattr(framework, "secrets_manager", None)
        if in_service(secrets):   # the vault in the store service sends the key itself (part 3e-2)
            if stored(secrets, SECRET):
                key = IN_SERVICE
                get = _service_get(secrets, SOURCES[source].label)
        else:
            key = secrets.get_secret(SECRET) if secrets is not None else None
    ranking = fetch(source, actor, key=key, config=getattr(framework, "config", None), get=get)
    save(state_dir_of(framework), ranking)
    return ranking


IN_SERVICE = "(kept in the store service)"   # the key's stand-in where the service sends it


def _service_get(secrets: Any, label: str) -> Callable[[str, Dict[str, str]], bytes]:
    """`get` of fetch() for a key kept in the store service: the request goes through its forwarder, which puts the
    key into x-api-key (Core/secret_send.py)."""
    from orchestrator.Core.secret_send import SendFailed, send

    def never(*_args: Any) -> Any:
        raise RankingError(say("ranking.said.key_in_service"))

    def get(url: str, headers: Dict[str, str]) -> bytes:
        rest = {k: v for k, v in headers.items() if k.lower() != "x-api-key"}
        try:
            sent = send(secrets, SECRET, "GET", url, request=never, headers=rest,
                        put={"header": "x-api-key", "prefix": ""}, limit=MAX_BYTES)
        except SendFailed as e:
            raise RankingError(say("ranking.said.not_fetched", label=label, reason=said_of(e))) from None
        if sent is None:
            raise RankingError(say("ranking.said.needs_key", label=label, secret=SECRET))
        if sent.status != 200:
            raise RankingError(say("ranking.said.not_fetched", label=label, reason=f"HTTP {sent.status}"))
        return sent.body
    return get


def _dates(ranking: Ranking) -> Dict[str, str]:
    return {"when": ranking.source_date or say("ranking.said.no_date"),
            "fetched": ranking.fetched[:10] or say("ranking.said.no_time"),
            "version": say("ranking.said.version", version=ranking.version) if ranking.version else ""}


def summary_lines(ranking: Optional[Ranking], top: int = 5, lang: Optional[str] = "en") -> List[str]:
    """The kept ranking as the person reads it, in `lang` (None: the UI language; the commands: English): its source,
    dates, licence and attribution, and its first places."""
    if ranking is None:
        return [ui_text("ranking.said.none", lang)]
    meta = ranking.meta
    out = [in_language(say("ranking.said.summary", label=meta.label, count=len(ranking.rows), **_dates(ranking)), lang),
           ui_text("ranking.said.licence", lang, attribution=meta.attribution, licence=meta.licence)]
    for row in sorted(ranking.rows, key=lambda r: -r.score)[:top]:
        out.append(f"  {ranking.position(row.name)}. {row.name} ({in_language(Number(f'{row.score:g}'), lang)})")
    return out


__all__ = ["ALIASES_FILE", "Comparison", "RANKING_FILE", "Ranking", "RankingError", "Row", "SECRET",
           "SOURCES", "Source", "Standing", "aliases", "compare", "fetch", "load", "parse_artificial_analysis",
           "fetch_for_person", "parse_epoch", "parse_lmarena", "ranking_file", "require_person", "save", "standing",
           "state_dir_of", "summary_lines"]
