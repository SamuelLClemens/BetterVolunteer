"""M1: a sitemap, a digest or a list called without a country shows this site's own country, never both (the audit of 2026-12-01)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core import markets
from apps.events.tests.conftest import make_day
from apps.home import feed
from apps.orgs.models import Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def pair(org):
    """The USA nonprofit of `org` with a day, and an Israeli one with a day (the clock says Jerusalem)."""
    il = Organization.objects.create(
        name="Example Haifa Cleanup", kind="nonprofit", status="approved", country="IL"
    )
    us_day = make_day(org, title="Example Austin day", country="US")
    il_day = make_day(il, title="Example Haifa day", country="IL", city="Haifa")
    return org, il, us_day, il_day


def test_the_feed_without_a_country_suggests_the_sites_own_days(pair, volunteer, monkeypatch):
    seen = []
    monkeypatch.setattr(
        feed, "open_days", lambda user, now, country=None: seen.append(country) or []
    )
    feed.build(volunteer, now=timezone.now())
    assert seen == [markets.default_market()] == ["US"]


def test_the_digest_of_a_member_with_no_country_reads_the_sites_country(monkeypatch, volunteer):
    from apps.profiles import digest, impact

    seen = {}
    monkeypatch.setattr(impact, "build", lambda *a, **k: seen.update(k) or _Stop())
    volunteer.country = ""
    with pytest.raises(_Stopped):
        digest.facts_for(volunteer, timezone.now())
    assert seen["country"] == markets.default_market() == "US"


class _Stopped(Exception):
    pass


class _Stop:
    def __getattr__(self, _name):
        raise _Stopped


def test_days_between_without_a_country_is_one_country(pair, volunteer):
    from apps.events import services

    today = timezone.now().date()
    found = services.days_between(volunteer, today, today + timedelta(days=10))
    assert {d.country for days in found.values() for d in days} == {"US"}
