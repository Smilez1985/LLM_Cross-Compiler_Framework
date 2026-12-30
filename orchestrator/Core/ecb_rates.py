#!/usr/bin/env python3
"""
The European Central Bank's euro reference rates, for the euro value beside an account's balance (DESIGN, Ditto as the
pilot in the module wizard, step 3d; decisions of 2026-11-23 and 2026-12-02; research: docs/recherche/Balance.md).

The rates come from the ECB itself, without a key, through the ECB Data Portal API
(`GET https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=1&format=csvdata`), with
the framework's own user agent (`llmcf/<version>`): the ECB answers 503 to the user agents of AI tools. A rate is quoted
from the euro's side (`OBS_VALUE` units of the currency per euro), so an amount becomes euro by dividing.

A row is taken only when the columns it needs are there by name and `CURRENCY_DENOM` is EUR, `CURRENCY` one asked for,
`FREQ` D, `EXR_TYPE` SP00, `OBS_STATUS` A, `OBS_VALUE` a finite number above 0 and `TIME_PERIOD` a date not after
today; one row per currency, a second one or a missing one makes that currency's rate unknown, never a guess.

Kept in `ecb_rates.json` of the per-user folder (atomic, 0600): fresh for 12 hours, a refresh on the person's request at
most every 600 seconds; after a failed fetch the next one waits at least 60 seconds (and the server's Retry-After); when
the source fails, the old rate stays with its date and the reason it is old; without a rate there is no euro number
(never a rate of 1, never an estimate). In offline mode nothing is fetched and no rate is shown: a rate kept or made up
locally would only falsify the numbers.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from orchestrator.utils.localization import ui_text
from orchestrator.utils.said import pack, said_of, say, unpack

API = "https://data-api.ecb.europa.eu/service/data/EXR/D.{currencies}.EUR.SP00.A?lastNObservations=1&format=csvdata"
SOURCE_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
RATES_FILE = "ecb_rates.json"
FRESH = timedelta(hours=12)
REFRESH_EVERY = timedelta(seconds=600)
RETRY_AFTER_FAILURE = timedelta(seconds=60)
MAX_BYTES = 256 * 1024
_CURRENCY = re.compile(r"^[A-Z]{3}$")
NEEDED_COLUMNS = ("CURRENCY", "CURRENCY_DENOM", "FREQ", "EXR_TYPE", "OBS_STATUS", "OBS_VALUE", "TIME_PERIOD")


class RatesError(RuntimeError):
    """The ECB's rates could not be read; the message is safe to show."""

    def __init__(self, message: str, retry_after: Optional[str] = None):
        super().__init__(message)
        self.retry_after = retry_after


@dataclass
class Rate:
    currency: str
    per_euro: Decimal          # units of `currency` per 1 EUR
    date: str                  # the ECB's reference date (TIME_PERIOD)


@dataclass
class Rates:
    """The rates known for the currencies asked, with when they were fetched and why they may be old or missing."""
    rates: Dict[str, Rate] = field(default_factory=dict)
    fetched: str = ""          # when the kept rates were fetched (ISO, UTC)
    old: bool = False          # older than FRESH, or kept after a failed fetch
    problem: str = ""          # why a rate is old or missing ("" when none)

    def to_euro(self, amount: Decimal, currency: str) -> Optional[Decimal]:
        """`amount` of `currency` in euro, or None when no rate is known (never a rate of 1 for another currency)."""
        if currency == "EUR":
            return amount
        rate = self.rates.get(currency)
        return amount / rate.per_euro if rate is not None else None

    def convert(self, amount: Decimal, currency: str, to: str) -> Optional[Decimal]:
        """`amount` of `currency` in `to`, through the euro; None when a rate is missing."""
        euro = self.to_euro(amount, currency)
        if euro is None:
            return None
        if to == "EUR":
            return euro
        rate = self.rates.get(to)
        return euro * rate.per_euro if rate is not None else None

    def note(self, currency: str, lang: str = "en") -> str:
        """The source line of the euro value of `currency` in `lang` ("" for EUR)."""
        rate = self.rates.get(currency)
        if currency == "EUR" or rate is None:
            return ""
        day, per_euro = rate.date, str(rate.per_euro)
        if lang == "de":
            day, per_euro = ".".join(reversed(day.split("-"))), per_euro.replace(".", ",")
        return (ui_text("balance.said.rate", lang, date=day, rate=per_euro, currency=currency)
                + (ui_text("balance.said.old", lang) if self.old else ""))


def parse(text: str, wanted: Iterable[str], today: Optional[date] = None) -> Dict[str, Rate]:
    """The rates of `wanted` in the Data Portal's CSV, by the rules above; a currency with no row or with two rows is
    left out (unknown). RatesError when the columns the reader needs are missing."""
    today = today or datetime.now(timezone.utc).date()
    wanted = {c for c in wanted if _CURRENCY.match(c) and c != "EUR"}
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or any(c not in reader.fieldnames for c in NEEDED_COLUMNS):
        raise RatesError("The ECB's answer does not have the columns the rates are read from.")
    found: Dict[str, List[Rate]] = {}
    for row in reader:
        currency = (row.get("CURRENCY") or "").strip()
        if (currency not in wanted or row.get("CURRENCY_DENOM") != "EUR" or row.get("FREQ") != "D"
                or row.get("EXR_TYPE") != "SP00" or row.get("OBS_STATUS") != "A"):
            continue
        try:
            value = Decimal((row.get("OBS_VALUE") or "").strip())
            when = date.fromisoformat((row.get("TIME_PERIOD") or "").strip())
        except (InvalidOperation, ValueError):
            continue
        if not value.is_finite() or value <= 0 or when > today:
            continue
        found.setdefault(currency, []).append(Rate(currency, value, when.isoformat()))
    return {c: rows[0] for c, rows in found.items() if len(rows) == 1}


def rates_file(state_dir: Path) -> Path:
    return Path(state_dir) / RATES_FILE


def _load(state_dir: Path) -> Dict[str, Any]:
    try:
        data = json.loads(rates_file(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(state_dir: Path, data: Dict[str, Any]) -> None:
    from orchestrator.utils.atomic import write_private
    write_private(rates_file(state_dir), json.dumps(data, indent=1, sort_keys=True))


def _kept(data: Dict[str, Any]) -> Dict[str, Rate]:
    out = {}
    for currency, item in (data.get("rates") or {}).items():
        try:
            value = Decimal(str(item["value"]))
            when = date.fromisoformat(str(item["date"])).isoformat()
        except (KeyError, TypeError, InvalidOperation, ValueError):
            continue
        if _CURRENCY.match(str(currency)) and value.is_finite() and value > 0:
            out[currency] = Rate(currency, value, when)
    return out


def _when(text: Any) -> Optional[datetime]:
    try:
        moment = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _wait_of(retry_after: Optional[str]) -> timedelta:
    try:
        seconds = int(str(retry_after).strip())
    except (TypeError, ValueError):
        return RETRY_AFTER_FAILURE
    return max(RETRY_AFTER_FAILURE, timedelta(seconds=min(seconds, 86_400)))


def user_agent() -> str:
    from orchestrator import __version__
    return f"llmcf/{__version__}"


def _download(url: str) -> bytes:
    from orchestrator.utils.download import DownloadError, PinnedDownloader
    try:
        return PinnedDownloader().get_bytes(url, MAX_BYTES, say("buildplan.dl.what.rates"),
                                            headers={"User-Agent": user_agent(), "Accept": "text/csv"})
    except DownloadError as e:
        raise RatesError(said_of(e), getattr(e, "retry_after", None)) from None


def rates_for(state_dir: Path, currencies: Iterable[str], *, config: Any = None, refresh: bool = False,
              now: Optional[datetime] = None, get: Optional[Callable[[str], bytes]] = None) -> Rates:
    """The rates of `currencies` (EUR needs none) by the rules above: the kept ones while fresh, else fetched now
    (`refresh`: the person asked, at most every 600 s); `get(url) -> bytes` stands in for the download in tests."""
    now = now or datetime.now(timezone.utc)
    wanted = sorted({c for c in currencies if _CURRENCY.match(str(c)) and c != "EUR"})
    if not wanted:
        return Rates()
    from orchestrator.utils.locality import check_reach, offline_mode
    if offline_mode(config) and not check_reach(API, config).local:
        return Rates(problem=say("balance.said.rate_offline"))
    data = _load(state_dir)
    kept = _kept(data)
    fetched, tried = _when(data.get("fetched")), _when(data.get("tried"))
    retry_at = _when(data.get("retry_at"))
    missing = [c for c in wanted if c not in kept]
    stale = fetched is None or now - fetched >= FRESH
    due = bool(missing) or stale or (refresh and (tried is None or now - tried >= REFRESH_EVERY))
    problem = unpack(data.get("problem"))
    if due and (retry_at is None or now >= retry_at):
        url = API.format(currencies="+".join(sorted(set(wanted) | set(kept))))
        data["tried"] = now.isoformat(timespec="seconds")
        try:
            raw = (get or _download)(url)
            found = parse(raw.decode("utf-8", errors="replace"), set(wanted) | set(kept), now.date())
            if not found:
                raise RatesError(say("balance.said.rate_none"))
        except RatesError as e:
            problem = say("balance.said.rate_failed", reason=said_of(e))
            data["retry_at"] = (now + _wait_of(e.retry_after)).isoformat(timespec="seconds")
            data["problem"] = pack(problem)
        else:
            kept.update(found)
            fetched, problem = now, ""
            data.update({"rates": {c: {"value": str(r.per_euro), "date": r.date} for c, r in kept.items()},
                         "fetched": now.isoformat(timespec="seconds"), "problem": "", "retry_at": ""})
        _save(state_dir, data)
    elif due and retry_at is not None:
        problem = problem or say("balance.said.rate_failed_before")
    rates = {c: kept[c] for c in wanted if c in kept}
    old = fetched is None or now - fetched >= FRESH or bool(problem)
    unknown = [c for c in wanted if c not in rates]
    if unknown and not problem:
        problem = say("balance.said.rate_unknown", currencies=", ".join(unknown))
    return Rates(rates, fetched.isoformat(timespec="seconds") if fetched else "", old and bool(rates), problem)


__all__ = ["API", "FRESH", "RATES_FILE", "REFRESH_EVERY", "Rate", "Rates", "RatesError", "SOURCE_PAGE", "parse",
           "rates_file", "rates_for", "user_agent"]
