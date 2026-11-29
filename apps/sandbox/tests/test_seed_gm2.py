"""The GM2 seed (community goals): the New York thermometer shows exactly what `docs/TESTING.md` promises, Corner Bookshop is named on it, Lakeside Inn's draft for Chicago stays quiet, and the seed is safe to run twice."""

from dataclasses import replace

import pytest
from django.utils import timezone

from apps.orgs.models import Organization
from apps.quests import goals, goalsconfig
from apps.sandbox.registry import SEEDS
from apps.sponsors import config, sponsored
from apps.sponsors.models import SponsoredItem

pytestmark = pytest.mark.django_db


@pytest.fixture
def forced(monkeypatch):
    monkeypatch.setattr(goalsconfig, "enabled", lambda: True)
    both = {"sponsored_goals_enabled": True}
    monkeypatch.setattr(config, "switches", lambda: replace(config.Switches(), **both))


def nyc():
    return next(t for t in goals.build("US", timezone.localdate()) if t.metro.id == "nyc")


def test_the_new_york_thermometer_holds_what_the_test_list_promises(seeded):
    found = nyc()
    assert (found.hours, found.last_hours, found.goal_hours, found.percent) == (24, 30, 500, 4)
    assert [t.metro.id for t in goals.build("US", timezone.localdate())] == ["nyc"]


def test_corner_bookshop_is_named_and_lakeside_inns_draft_is_quiet(seeded, forced, settings):
    settings.BV_SANDBOX = True  # the sandbox waives only the Sponsored slots switch
    live = sponsored.live("goal", timezone.localdate())
    assert set(live) == {"nyc"} and live["nyc"].business.name == "Corner Bookshop"
    draft = SponsoredItem.objects.get(kind="goal", metro="chi")
    assert draft.active is False and draft.business == Organization.objects.get(name="Lakeside Inn")


def test_the_seed_is_safe_to_run_twice(seeded):
    from apps.hours.models import HourEntry

    before = (HourEntry.objects.count(), SponsoredItem.objects.count())
    next(s for s in SEEDS if s.name.startswith("community goals")).run()
    assert (HourEntry.objects.count(), SponsoredItem.objects.count()) == before
