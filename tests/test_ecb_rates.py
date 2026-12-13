"""
The ECB's euro reference rates (orchestrator/Core/ecb_rates.py; DESIGN, Ditto as the pilot in the module wizard, step
3d; research: docs/recherche/Balance.md): the Data Portal's CSV read by its column names and the rules of the design
(EUR as the denominator, a daily SP00 rate, status A, a positive number, a date not after today, one row per currency),
the framework's own user agent, 12 hours fresh, a refresh at most every 600 seconds, an old rate kept with its date and
the reason after a failed fetch, the provider's Retry-After, nothing in offline mode, and never a rate of 1.
"""

import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from orchestrator.Core import ecb_rates as er

HEADER = ("KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,"
          "OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,TITLE")
# the two rows the Data Portal answered on 2026-12-02 (measured; docs/recherche/Balance.md, section 4)
CNY = 'EXR.D.CNY.EUR.SP00.A,D,CNY,EUR,SP00,A,2026-12-02,7.2306,A,F,,,P1D,"Chinese yuan renminbi/Euro"'
USD = 'EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2026-12-02,1.0856,A,F,,,P1D,"US dollar/Euro"'
NOW = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)


def csv(*rows):
    return "\n".join([HEADER, *rows]) + "\n"


class TestTheReader:

    def test_the_rows_of_the_currencies_asked(self):
        rates = er.parse(csv(CNY, USD), {"USD", "CNY"}, date(2026, 12, 2))
        assert rates["USD"].per_euro == Decimal("1.0856") and rates["USD"].date == "2026-12-02"
        assert rates["CNY"].per_euro == Decimal("7.2306")

    @pytest.mark.parametrize("row", [
        USD.replace(",EUR,", ",GBP,"),                     # not quoted against the euro
        USD.replace("D,USD", "M,USD"),                     # not a daily rate
        USD.replace(",SP00,", ",SP01,"),                   # not the reference rate
        USD.replace(",1.0856,A,", ",1.0856,E,"),           # not a normal value
        USD.replace("1.0856", "0"), USD.replace("1.0856", "-1"), USD.replace("1.0856", "NaN"),
        USD.replace("2026-12-02", "2026-12-03"),           # a date after today
    ])
    def test_a_row_that_breaks_a_rule_is_not_taken(self, row):
        assert er.parse(csv(row), {"USD"}, date(2026, 12, 2)) == {}

    def test_two_rows_of_one_currency_make_it_unknown_never_a_guess(self):
        assert "USD" not in er.parse(csv(USD, USD.replace("1.0856", "1.09")), {"USD"}, date(2026, 12, 2))

    def test_the_columns_are_read_by_name(self):
        with pytest.raises(er.RatesError, match="columns"):
            er.parse("KEY,VALUE\nx,1\n", {"USD"})

    def test_an_amount_becomes_euro_by_dividing_and_eur_needs_no_rate(self):
        rates = er.Rates(er.parse(csv(CNY, USD), {"USD", "CNY"}, date(2026, 12, 2)))
        euro = rates.to_euro(Decimal("6.60"), "USD")
        assert euro is not None and euro.quantize(Decimal("0.01")) == Decimal("6.08")
        assert rates.to_euro(Decimal("5"), "EUR") == Decimal("5")
        assert rates.to_euro(Decimal("5"), "JPY") is None, "no rate: no euro value, never a rate of 1"
        dollar = rates.convert(Decimal("72.306"), "CNY", "USD")
        assert dollar is not None and dollar.quantize(Decimal("0.0001")) == Decimal("10.8560")
        assert "1 EUR = 1.0856 USD" in rates.note("USD") and rates.note("EUR") == ""


class Fetch:
    def __init__(self, *answers):
        self.answers, self.urls = list(answers), []

    def __call__(self, url):
        self.urls.append(url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer.encode()


class TestTheRules:

    def test_kept_while_fresh_and_written_for_this_user_alone(self, tmp_path):
        fetch = Fetch(csv(USD))
        first = er.rates_for(tmp_path, ["USD"], now=NOW, get=fetch)
        assert first.rates["USD"].per_euro == Decimal("1.0856") and not first.old and first.problem == ""
        assert fetch.urls == [er.API.format(currencies="USD")]
        again = er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(hours=11), get=fetch)
        assert again.rates["USD"].per_euro == Decimal("1.0856") and len(fetch.urls) == 1
        if os.name == "posix":
            assert oct(er.rates_file(tmp_path).stat().st_mode & 0o777) == "0o600"

    def test_after_12_hours_a_fresh_rate_and_a_refresh_at_most_every_600_seconds(self, tmp_path):
        fetch = Fetch(csv(USD), csv(USD.replace("1.0856", "1.09")), csv(USD.replace("1.0856", "1.10")))
        er.rates_for(tmp_path, ["USD"], now=NOW, get=fetch)
        er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(seconds=300), refresh=True, get=fetch)
        assert len(fetch.urls) == 1, "a refresh within 600 seconds is not sent"
        er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(seconds=601), refresh=True, get=fetch)
        later = er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(hours=13), get=fetch)
        assert len(fetch.urls) == 3 and later.rates["USD"].per_euro == Decimal("1.10")

    def test_a_failure_keeps_the_old_rate_with_its_date_and_waits(self, tmp_path):
        fetch = Fetch(csv(USD), er.RatesError("HTTP 503", "120"))
        er.rates_for(tmp_path, ["USD"], now=NOW, get=fetch)
        failed = er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(hours=13), get=fetch)
        assert failed.rates["USD"].per_euro == Decimal("1.0856") and failed.old
        assert "could not be fetched now (HTTP 503)" in failed.problem and "(old)" in failed.note("USD")
        er.rates_for(tmp_path, ["USD"], now=NOW + timedelta(hours=13, seconds=90), get=fetch)
        assert len(fetch.urls) == 2, "the server's Retry-After of 120 seconds is kept"

    def test_offline_mode_fetches_nothing_and_shows_no_rate(self, tmp_path, monkeypatch):
        from orchestrator.utils import locality
        monkeypatch.setattr(locality, "offline_mode", lambda config: True)
        rates = er.rates_for(tmp_path, ["USD"], config=SimpleNamespace(get=lambda k, d=None: d), now=NOW,
                             get=lambda url: pytest.fail("reached out"))
        assert rates.rates == {} and "Offline mode" in rates.problem

    def test_the_framework_fetches_with_its_own_user_agent(self, monkeypatch):
        from orchestrator.utils import download
        sent = {}

        def get_bytes(self, url, max_bytes, name="", headers=None):
            sent.update(headers or {})
            return csv(USD).encode()
        monkeypatch.setattr(download.PinnedDownloader, "get_bytes", get_bytes)
        er._download(er.API.format(currencies="USD"))
        assert sent["User-Agent"].startswith("llmcf/"), "the ECB answers 503 to the user agents of AI tools"
