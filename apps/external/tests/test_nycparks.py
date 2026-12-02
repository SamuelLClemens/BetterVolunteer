"""Tests for the NYC Parks source on a recorded payload (no network): only volunteer rows, only the columns we keep, New York time, a doubled title kept once, the switch and the US market."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from apps.external import config, importer, netguard, nycparks, services
from apps.external.models import ExternalDay

NOW = datetime(2030, 3, 1, 12, 0, tzinfo=UTC)


def row(guid="2312971", title="Volunteer Forest Restoration", categories="Volunteer", **extra):
    """One row shaped like the dataset's JSON (w3wp-dpdi), including the columns we must never keep."""
    base = {
        "guid": guid,
        "title": title,
        "link": {"url": "http://www.nycgovparks.org/events/2030/03/02/forest-restoration"},
        "registration_url": {"url": "https://forms.example.com/sign-up"},
        "parkids": "X092",
        "parknames": "Van Cortlandt Park",
        "location": "Woodlawn Playground (in Van Cortlandt Park)",
        "starttime": "2030-03-02T09:00:00.000",
        "endtime": "2030-03-02T12:00:00.000",
        "categories": categories,
        "coordinates": "40.90, -73.87",
        "contact_phone": "718-555-0100",
        "description": "Call Jane at 718-555-0100 or jane@example.com",
    }
    return {**base, **extra}


def parse(*rows):
    return nycparks.parse(json.dumps(list(rows)), NOW, horizon_days=180, max_events=500)


def test_only_volunteer_rows_in_new_york_time():
    r = parse(row(), row("2", "Concert", categories="Arts | Music"))
    assert [d.title for d in r.days] == ["Volunteer Forest Restoration"]
    assert r.dropped["not_volunteer"] == 1
    day = r.days[0]
    assert day.starts_at == datetime(2030, 3, 2, 14, 0, tzinfo=UTC)  # 9 AM in New York (EST)
    assert day.ends_at == datetime(2030, 3, 2, 17, 0, tzinfo=UTC)
    assert (
        day.timezone == "America/New_York"
        and not day.all_day
        and str(day.local_date) == "2030-03-02"
    )
    assert day.url == "https://www.nycgovparks.org/events/2030/03/02/forest-restoration"
    assert day.org_name == "NYC Parks" and day.city == "Bronx" and day.summary == ""
    assert day.place == "Woodlawn Playground (in Van Cortlandt Park)"


def test_a_category_list_and_a_doubled_title():
    r = parse(
        row(
            title="Fall into Volunteering!Fall into Volunteering! Alley Park",
            categories="Nature | Volunteer",
        )
    )
    assert r.days[0].title == "Fall into Volunteering! Alley Park"


def test_defensive_parsing():
    junk = [
        None,
        5,
        "x",
        {},
        row(title=""),
        row(guid=""),
        row(starttime="soon"),
        row(categories=None),
    ]
    assert parse(*junk).days == []
    for bad in ("not json", "{}", '{"data": []}'):
        with pytest.raises(netguard.FetchError):
            nycparks.parse(bad, NOW, horizon_days=180, max_events=500)
    past = parse(row(starttime="2030-02-27T09:00:00.000", endtime="2030-02-27T10:00:00.000"))
    assert past.days == []


def test_the_request_names_only_the_columns_we_keep(monkeypatch):
    asked = []

    def get(url, **kw):
        asked.append(url)
        return url, 200, json.dumps([row()]).encode()

    monkeypatch.setattr(netguard, "get", get)
    result = nycparks.fetch_days(NOW, config.Settings())
    query = parse_qs(urlsplit(asked[0]).query)
    columns = query["$select"][0].split(",")
    assert asked[0].startswith("https://data.cityofnewyork.us/resource/w3wp-dpdi.json?")
    assert (
        "description" not in columns
        and "contact_phone" not in columns
        and "registration_url" not in columns
    )
    assert len(result.days) == 1


@pytest.fixture
def parks_on(monkeypatch, settings):
    settings.BV_COUNTRY = ""
    monkeypatch.setattr(
        config, "settings", lambda: replace(config.Settings(), nycparks_enabled=True)
    )


@pytest.fixture
def api(monkeypatch):
    box = {"rows": [row()], "asked": []}

    def get(url, **kw):
        box["asked"].append(url)
        return url, 200, json.dumps(box["rows"]).encode()

    monkeypatch.setattr(netguard, "get", get)
    return box


@pytest.mark.django_db
def test_import_lists_in_the_us_only_and_keeps_no_personal_data(parks_on, api, monkeypatch):
    from django.utils import timezone

    monkeypatch.setattr(timezone, "now", lambda: NOW)
    assert importer.run_all(NOW)["ok"] == 1
    day = ExternalDay.objects.get()
    assert day.source.provider == "nycparks" and day.country == "US"
    assert [d.pk for d in services.listed("US")] == [day.pk] and services.count("IL") == 0
    text = " ".join(str(getattr(day, f.attname) or "") for f in ExternalDay._meta.concrete_fields)
    for private in ("555-0100", "jane", "Jane", "forms.example.com"):
        assert private not in text
    assert day.blurb == "A volunteer day with NYC Parks in Bronx."


@pytest.mark.django_db
def test_a_day_expires_after_it_ends(parks_on, api, monkeypatch):
    from django.utils import timezone

    monkeypatch.setattr(timezone, "now", lambda: NOW)
    importer.run_all(NOW)
    day = ExternalDay.objects.get()
    assert day.expires_at == day.ends_at + timedelta(days=1)
    monkeypatch.setattr(timezone, "now", lambda: day.ends_at + timedelta(minutes=1))
    assert services.count("US") == 0  # over: no longer listed, before any clean-up runs


def test_the_israeli_deploy_never_fetches_nyc_parks(monkeypatch, settings):
    monkeypatch.setattr(
        config, "settings", lambda: replace(config.Settings(), nycparks_enabled=True)
    )
    settings.BV_COUNTRY = "IL"
    assert config.providers_on() == []
    settings.BV_COUNTRY = "US"
    assert config.providers_on() == ["nycparks"]
