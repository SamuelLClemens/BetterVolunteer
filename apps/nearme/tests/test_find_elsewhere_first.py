"""Find with no day posted on Better Volunteer but days listed elsewhere: the listed days come first and no heading says the page is empty; with a posted day or a filter the order is as before."""

import pytest
from django.urls import reverse

from apps.external import config as external_config
from apps.external.tests.test_opportunities import put

from .fd1 import at, day

pytestmark = pytest.mark.django_db


@pytest.fixture
def feeds(monkeypatch, settings):
    settings.BV_COUNTRY = ""
    monkeypatch.setattr(external_config, "providers_on", lambda: ["nps"])


def page(client, **query):
    client.cookies["bv_market"] = "US"
    return client.get(reverse("nearme:find"), query).content.decode()


def test_listed_days_lead_when_nothing_is_posted(on, feeds, client):
    put("US", "nps", "Trail sweep")
    html = page(client)
    assert html.index("Listed elsewhere") < html.index("Posted on Better Volunteer")
    assert "No days are posted on Better Volunteer yet" in html
    assert "No opportunities are listed yet" not in html
    assert "0 opportunities" not in html
    assert "Trail sweep" in html


def test_a_posted_day_keeps_the_count_first(on, feeds, cities, client):
    put("US", "nps", "Trail sweep")
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at("America/Chicago", 6, 10))
    html = page(client)
    assert "1 opportunity" in html
    assert html.index("Austin pantry") < html.index("Listed elsewhere")
    assert "Posted on Better Volunteer" not in html


def test_nothing_listed_anywhere_keeps_the_empty_words(on, feeds, client):
    html = page(client)
    assert "No opportunities are listed yet" in html
    assert "Listed elsewhere" not in html


def test_israel_has_no_listed_days_and_keeps_the_empty_words(on, feeds, client):
    put("US", "nps", "Trail sweep")
    client.cookies["bv_market"] = "IL"
    html = client.get(reverse("nearme:find")).content.decode()
    assert "Trail sweep" not in html
    assert "No days are posted on Better Volunteer yet" not in html
