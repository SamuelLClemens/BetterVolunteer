"""Tests for entries from public-data sources: the organiser matched to a registered nonprofit (exact, same country, never a shared name), personal data scrubbed, the countries kept apart on the list, Find, the month and the .ics feed, and the card's "From" line and Log hours link."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.template.loader import render_to_string
from django.utils import timezone

from apps.events import feed
from apps.external import config, importer, matching, services
from apps.external.icsparse import Day, Result
from apps.external.models import ExternalDay, ExternalSource
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS


def test_scrub_removes_emails_and_phone_numbers_but_keeps_dates():
    text = "Trail day 2030-03-10, call (212) 555-0100 or +972 3 555 0100, mail a.b@example.com"
    assert matching.scrub(text) == "Trail day 2030-03-10, call or , mail"


def test_em_dashes_in_imported_text_become_commas():
    dash = chr(0x2014)
    spaced = "Open house " + dash + " free " + dash + " all ages"
    tight = "most extensive" + dash + "and most secret" + dash + "fortification"
    assert matching.plain(spaced) == "Open house, free, all ages"
    assert matching.plain(tight) == "most extensive, and most secret, fortification"
    assert matching.scrub(spaced) == "Open house, free, all ages"
    assert dash not in matching.plain(None) and matching.plain(None) == ""


def test_fold_ignores_case_accents_and_punctuation():
    assert matching.fold("The Food Bank, Inc.") == matching.fold("the  food bank inc")
    assert matching.fold("Café Olé") == "cafe ole"


@pytest.fixture
def on(monkeypatch, settings):
    settings.BV_COUNTRY = ""
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))


def soon(days=3):
    return timezone.now().replace(microsecond=0) + timedelta(days=days)


def fake(*days):
    """The NPS reader answers with these days (no network)."""
    return lambda now, s: Result(days=list(days), dropped={})


def a_day(uid="a", org_name="City Shelter", title="Trail day", place="Main gate"):
    start = soon()
    return Day(
        uid,
        title,
        "",
        place,
        start,
        start + timedelta(hours=3),
        "UTC",
        False,
        start.date(),
        "https://www.nps.gov/exam/",
        org_name=org_name,
        city="Springfield",
    )


@pytest.mark.django_db
def test_an_exact_name_in_the_same_country_is_linked(on, org, monkeypatch):
    monkeypatch.setattr("apps.external.nps.fetch_days", fake(a_day(org_name="city shelter")))
    importer.run_all(force=True)
    day = ExternalDay.objects.get()
    assert day.organization_id == org.pk and day.org_name == "city shelter"


@pytest.mark.django_db
def test_a_shared_name_or_another_country_is_never_linked(on, org, stranger, monkeypatch):
    twin = orgs.register(stranger, {**DETAILS, "city": "Elsewhere"})
    orgs.review(twin, "approved", None)
    monkeypatch.setattr("apps.external.nps.fetch_days", fake(a_day()))
    importer.run_all(force=True)
    assert ExternalDay.objects.get().organization_id is None
    assert matching.directory("IL") == {}


@pytest.mark.django_db
def test_no_personal_data_is_stored_from_a_source(on, monkeypatch):
    noisy = a_day(
        org_name="Friends (call 212-555-0100)",
        title="Clean-up, ann@example.com",
        place="Gate 3, +1 212 555 0100",
    )
    monkeypatch.setattr("apps.external.nps.fetch_days", fake(noisy))
    importer.run_all(force=True)
    day = ExternalDay.objects.get()
    words = ("title", "summary", "place", "org_name", "city", "blurb", "time_note", "original_url")
    text = " ".join(str(getattr(day, f) or "") for f in words)
    assert "555" not in text and "@" not in text
    assert day.summary == "" and day.blurb.startswith("A volunteer day with Friends")


def put(market, provider, title):
    source, _made = ExternalSource.objects.get_or_create(
        provider=provider,
        defaults={"url": f"https://{provider}.example.org/", "market": market, "label": provider},
    )
    start = soon()
    return ExternalDay.objects.create(
        source=source,
        external_id=title,
        title=title,
        starts_at=start,
        ends_at=start + timedelta(hours=2),
        timezone="UTC",
        local_date=start.date(),
        original_url="https://example.org/day",
        expires_at=start + timedelta(days=2),
        last_seen_at=timezone.now(),
        org_name="Org",
        city="Town",
        blurb="A volunteer day with Org.",
    )


@pytest.mark.django_db
def test_m1_the_list_the_feed_and_find_follow_the_country(on, monkeypatch, client):
    monkeypatch.setattr(config, "providers_on", lambda: ["nps", "ilsource"])
    put("US", "nps", "US day")
    put("IL", "ilsource", "IL day")
    assert [d.title for d in services.listed("US")] == ["US day"]
    assert [d.title for d in services.listed("IL")] == ["IL day"]
    us = feed.build("US", "example.org", lambda p: p)
    il = feed.build("IL", "example.org", lambda p: p)
    assert "US day" in us and "IL day" not in us and "IL day" in il and "US day" not in il
    assert "From nps." in us and "URL:https://example.org/day" in us
    client.cookies["bv_market"] = "US"
    assert "US day" in client.get("/en/find/?tab=opportunities").content.decode()
    client.cookies["bv_market"] = "IL"
    page = client.get("/en/find/?tab=opportunities").content.decode()
    assert "US day" not in page


@pytest.mark.django_db
def test_the_card_says_from_and_offers_log_hours(on, org):
    day = put("US", "nps", "Trail day")
    day.organization = org
    day.save()
    html = render_to_string("external/_card.html", {"day": day})
    assert "From nps." in html and f"/hours/new/?org={org.slug}" in html
    assert 'href="https://example.org/day"' in html
    day.organization = None
    html = render_to_string("external/_card.html", {"day": day})
    assert "/hours/new/?q=Org" in html
