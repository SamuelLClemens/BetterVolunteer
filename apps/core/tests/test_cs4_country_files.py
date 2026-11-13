"""CS4: what differs between countries sits in data/countries/<cc>/ files read through apps/core/data.py: the languages a market offers (market.json), distances, the week and time zones (country.json) and the days of rest (holidays.json); the Hebrew calendar that makes the Israeli days; and the Israeli Hebrew default living in the Israeli market file."""

import importlib.util
from datetime import date, timedelta
from pathlib import Path

import pytest

from apps.core import country, data, hebcal, languages, markets

ROOT = Path(__file__).resolve().parents[3]
CODES = ("US", "IL")


def test_every_country_has_its_own_market_and_country_file():
    for code in CODES:
        market = data.load("market", code)
        offered = market["languages"]
        assert offered and all(languages.statuses().get(lang) for lang in offered)
        assert market["host"].endswith("bettervolunteer.org") and market["brand"]
        facts = data.load("country", code)
        assert facts["distance"]["unit"] in ("mi", "km") and facts["time_zones"]
    assert country.codes() == tuple(sorted(CODES))


def test_the_languages_a_market_offers_come_from_its_market_file():
    shared = data.load("markets", "")
    assert shared["markets"] == list(CODES) and "languages" not in shared
    for code in CODES:
        assert markets.offered(code) == tuple(data.load("market", code)["languages"])
    assert markets.offered("IL")[0] == "he" and markets.offered("US")[0] == "en"


@pytest.mark.parametrize("code", ["", "US", "IL"])
def test_both_markets_are_read_whichever_country_the_deploy_serves(settings, code):
    settings.BV_COUNTRY = code
    assert markets.config()["markets"].keys() == {"US", "IL"}
    assert country.distance("IL").unit == "km" and country.distance("US").unit == "mi"


def test_the_israeli_hebrew_default_lives_in_the_israeli_market_file(settings, monkeypatch):
    assert data.load("market", "IL")["default_may_be_draft"] is True
    assert "default_may_be_draft" not in data.load("market", "US")
    assert "default_may_be_draft" not in data.load("markets", "")
    settings.BV_COUNTRY = "IL"
    assert markets.draft_default("IL") and markets.default_language("IL") == "he"
    settings.BV_COUNTRY = "US"
    assert not markets.draft_default("IL") and not markets.draft_default("US")
    settings.BV_COUNTRY = "IL"  # the key is what does it: take it out of the Israeli entry
    entry = {**data.load("market", "IL")}
    entry.pop("default_may_be_draft")
    config = {**markets.config(), "markets": {**markets.config()["markets"], "IL": entry}}
    monkeypatch.setattr(markets, "config", lambda: config)
    assert not markets.draft_default("IL") and markets.default_language("IL") == "en"


def test_units_week_and_time_zones_are_each_countrys_own():
    assert (country.distance("US").unit, country.distance("IL").unit) == ("mi", "km")
    assert country.distance("IL").radii == (5, 10, 25, 50) and country.distance("US").default == 25
    assert country.first_weekday("US") == country.first_weekday("IL") == 6  # Sunday
    assert country.weekend("US") == (6, 7) and country.weekend("IL") == (5, 6)
    assert country.time_zones("IL") == ("Asia/Jerusalem",)
    assert country.default_time_zone("US") == "America/New_York"
    assert {"America/Los_Angeles", "America/Phoenix", "Pacific/Honolulu"} <= set(
        country.time_zones("US")
    )


def test_a_code_with_no_file_reads_as_the_united_states_and_has_no_days_of_rest():
    for code in ("", "XX", None):
        assert country.distance(code).unit == "mi" and country.default_time_zone(code)
    assert country.rest("US") is None and country.rest("") is None and country.rest("XX") is None


def test_the_loader_serves_the_countries_units_to_near_me_and_jobs():
    from apps.jobs import config as jobs
    from apps.nearme import config as nearme

    assert nearme.Settings().units == jobs.Settings().units == country.units()
    assert country.units()["IL"] == ("km", (5, 10, 25, 50), 25)


def test_israel_has_days_of_rest_and_eves_are_the_days_before():
    rest = country.rest("IL")
    assert rest.weekly == 6 and rest.from_hour == 16 and len(rest.days) > 40
    assert rest.eves == tuple(day - timedelta(days=1) for day in rest.days)
    assert list(rest.days) == sorted(rest.days) and date(2027, 4, 22) in rest.days  # Pesach


# The Hebrew calendar, against dates the calendars print --------------------------------------

KNOWN = [  # (Hebrew year, month, day, the Gregorian date); month 1 is Nisan, 7 is Tishri
    (5783, 7, 1, date(2022, 9, 26)),
    (5784, 7, 1, date(2023, 9, 16)),
    (5785, 7, 1, date(2024, 10, 3)),
    (5786, 7, 1, date(2025, 9, 23)),
    (5787, 7, 1, date(2026, 9, 12)),
    (5787, 7, 10, date(2026, 9, 21)),
    (5787, 7, 15, date(2026, 9, 26)),
    (5783, 1, 15, date(2023, 4, 6)),
    (5784, 1, 15, date(2024, 4, 23)),
    (5785, 1, 15, date(2025, 4, 13)),
    (5786, 1, 15, date(2026, 4, 2)),
    (5787, 1, 15, date(2027, 4, 22)),
    (5784, 3, 6, date(2024, 6, 12)),
    (5786, 3, 6, date(2026, 5, 22)),
    (5787, 3, 6, date(2027, 6, 11)),
]


@pytest.mark.parametrize(("year", "month", "day", "expected"), KNOWN)
def test_the_hebrew_calendar_reproduces_dates_known_from_printed_calendars(
    year, month, day, expected
):
    assert hebcal.gregorian(year, month, day) == expected


@pytest.mark.parametrize(
    ("year", "expected"),
    [(5784, date(2024, 5, 14)), (5785, date(2025, 5, 1)), (5786, date(2026, 4, 22))],
)
def test_independence_day_moves_the_way_the_law_moves_it(year, expected):
    assert (
        hebcal._independence(year) == expected
    )  # a Monday goes to Tuesday, a Saturday to Thursday


def test_the_shipped_file_is_what_the_script_writes_from_the_hebrew_calendar():
    spec = importlib.util.spec_from_file_location(
        "make_holidays", ROOT / "scripts" / "make_holidays.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    shipped = (ROOT / "data" / "countries" / "il" / "holidays.json").read_text(encoding="utf-8")
    assert shipped == script.render()


def test_the_list_of_days_of_rest_does_not_run_out_within_a_year():
    last = date.fromisoformat(data.load("holidays", "IL")["last"])
    assert last >= date.today() + timedelta(days=365), (
        "run `uv run python scripts/make_holidays.py` to move the list on"
    )
