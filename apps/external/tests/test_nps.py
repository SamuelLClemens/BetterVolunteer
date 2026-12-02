"""Tests for the National Park Service source: defensive parsing, the switch, country separation, the network guard, and a repeat run that changes nothing."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from django.core.management import call_command

from apps.external import config, importer, netguard, nps, services
from apps.external.models import ExternalDay, ExternalSource

NOW = datetime(2030, 3, 1, 12, 0, tzinfo=UTC)
LIMITS = {"horizon_days": 180, "max_events": 50, "max_instances": 60}


def ev(uid="A1", title="Trail day", types=("Volunteer Event",), dates=None, **extra):
    base = {
        "id": uid,
        "title": title,
        "types": list(types),
        "dates": dates if dates is not None else ["2030-03-10"],
        "datestart": "2030-03-10",
        "dateend": "2030-03-10",
        "parkfullname": "Example National Park",
        "location": "Main gate",
        "description": "<p>Bring <b>gloves</b>.</p>",
        "infourl": "https://www.nps.gov/exam/trail.htm",
        "sitecode": "exam",
        "times": [{"timestart": "09:00 AM", "timeend": "12:00 PM"}],
    }
    return {**base, **extra}


def page(*events):
    return json.dumps({"total": str(len(events)), "data": list(events)})


@pytest.fixture
def nps_on(monkeypatch):
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))


@pytest.fixture
def api(monkeypatch):
    """The network answers with box['body'] for every page; box['asked'] lists the addresses fetched."""
    box = {"body": page(ev()), "status": 200, "asked": []}

    def get(url, **kw):
        box["asked"].append(url)
        return url, box["status"], box["body"].encode()

    monkeypatch.setattr(netguard, "get", get)
    return box


def test_only_volunteer_events_become_days():
    r = nps.parse(page(ev(), ev("B", "Tour", types=("Guided Tour",))), NOW, **LIMITS)
    assert [d.title for d in r.days] == ["Trail day"] and r.dropped["not_volunteer"] == 1
    day = r.days[0]
    assert (
        day.all_day and str(day.local_date) == "2030-03-10" and day.time_note.startswith("09:00 AM")
    )
    assert day.summary == "" and day.org_name == "Example National Park"
    assert day.url == "https://www.nps.gov/exam/trail.htm"


def test_defensive_parsing():
    junk = [
        None,
        5,
        "x",
        {},
        ev(title=""),
        ev(uid=""),
        ev(dates=["no", 7, None], datestart="x"),
        ev(types="Volunteer Event"),
    ]
    assert nps.parse(page(*junk), NOW, **LIMITS).days == []
    for bad in ("not json", "[]", '{"data": 5}', "{}"):
        with pytest.raises(netguard.FetchError):
            nps.parse(bad, NOW, **LIMITS)


def test_dates_window_cancelled_and_cap():
    many = [f"2030-03-{d:02d}" for d in range(2, 29)]
    r = nps.parse(
        page(ev(dates=many, cancelleddatelist=["2030-03-03"])),
        NOW,
        horizon_days=180,
        max_events=50,
        max_instances=5,
    )
    assert [str(d.local_date) for d in r.days] == [
        "2030-03-02",
        "2030-03-04",
        "2030-03-05",
        "2030-03-06",
        "2030-03-07",
    ]
    past = nps.parse(page(ev(dates=["2030-02-20", "2031-01-01"])), NOW, **LIMITS)
    assert past.days == []  # yesterday and beyond the horizon are not listed


def test_text_is_plain_and_link_is_safe():
    r = nps.parse(
        page(ev(title="<script>x</script>Plant\x00 trees", infourl="javascript:alert(1)")),
        NOW,
        **LIMITS,
    )
    assert r.days[0].title == "x Plant trees" and r.days[0].url == "https://www.nps.gov/exam/"


@pytest.mark.django_db
def test_switch_off_does_nothing(api, capsys):
    call_command("refresh_external_feeds")
    assert api["asked"] == [] and not ExternalSource.objects.exists()
    assert "off" in capsys.readouterr().out and services.count("US") == 0


@pytest.mark.django_db
def test_import_lists_in_us_only_and_counts_for_the_gate(nps_on, api):
    api["body"] = page(ev(dates=[(NOW + timedelta(days=3)).strftime("%Y-%m-%d")]))
    results = importer.run_all(NOW)
    assert results["ok"] == 1 and "api_key=" in api["asked"][0]
    source = ExternalSource.objects.get(provider="nps")
    assert source.org is None and source.market == "US" and ExternalDay.objects.count() == 1
    assert [d.title for d in services.listed("US")] == ["Trail day"] and services.count("US") == 1
    assert services.count("IL") == 0  # M1: the other country never sees it


@pytest.mark.django_db
def test_rerun_is_idempotent_and_withdraws_dropped_days(nps_on, api, monkeypatch):
    from django.utils import timezone

    monkeypatch.setattr(timezone, "now", lambda: NOW)
    api["body"] = page(ev(dates=["2030-03-10", "2030-03-11"]))
    importer.run_all(NOW)
    first = list(ExternalDay.objects.order_by("id").values_list("id", "external_id", "status"))
    asked = len(api["asked"])
    importer.run_all(NOW + timedelta(hours=21))
    assert len(api["asked"]) == asked  # a public source is read about once a week
    importer.run_all(NOW + timedelta(hours=157), force=True)  # by hand (--now) it is read again
    assert (
        list(ExternalDay.objects.order_by("id").values_list("id", "external_id", "status")) == first
    )
    assert len(first) == 2 and ExternalSource.objects.count() == 1
    api["body"] = page(ev(dates=["2030-03-10"]))
    importer.run_all(NOW + timedelta(hours=157 + 21), force=True)
    assert sorted(ExternalDay.objects.values_list("status", flat=True)) == ["active", "withdrawn"]


@pytest.mark.django_db
def test_failed_read_keeps_days_and_stores_only_a_code(nps_on, api):
    importer.run_all(NOW)
    api["status"] = 503
    importer.run_all(NOW + timedelta(hours=157))  # the weekly read fails
    source = ExternalSource.objects.get(provider="nps")
    assert (
        source.last_error == "refused" and source.failures == 1 and ExternalDay.objects.count() == 1
    )
    # still listed through the retry: the grace outlives one failed weekly read
    assert ExternalDay.objects.get().expires_at > NOW + timedelta(hours=157 + 21 + 24)
    asked = len(api["asked"])
    # a failed weekly read is tried again the next day
    importer.run_all(NOW + timedelta(hours=157 + 21))
    assert len(api["asked"]) > asked


@pytest.mark.django_db
def test_a_provider_source_in_another_country_is_refused(nps_on, api):
    source = ExternalSource.objects.create(provider="nps", url=nps.API, market="IL", label="x")
    assert importer.refresh(source, NOW) == "no_market" and api["asked"] == []


@pytest.mark.django_db
def test_the_network_guard_still_applies(nps_on, monkeypatch):
    def refuse(host):
        raise netguard.FetchError("blocked")

    monkeypatch.setattr(
        netguard, "resolve", refuse
    )  # the name points inside: refused before any request
    source = ExternalSource.objects.create(provider="nps", url=nps.API, market="US", label="x")
    assert importer.refresh(source, NOW) == "blocked"
    assert (
        nps.API.startswith("https://developer.nps.gov/")
        and netguard.check_url(nps.API)[0] == "developer.nps.gov"
    )


def test_key_comes_from_the_environment_and_never_into_stored_text(monkeypatch):
    monkeypatch.setenv("NPS_API_KEY", "k-test")
    assert nps._key() == "k-test"
    monkeypatch.delenv("NPS_API_KEY")
    assert nps._key() == "DEMO_KEY"
