"""The BZ3 seed (growth numbers and sponsored items): Sunrise Cafe's page shows exactly the figures `docs/TESTING.md` promises, one under the floor and hidden, and the sponsors show on the day, the business page and the quest card while a draft stays quiet."""

from dataclasses import replace

import pytest
from django.contrib.auth import get_user_model

from apps.bizpage import report
from apps.events.models import Event
from apps.orgs.models import Organization
from apps.sandbox.people import BY_KEY
from apps.sponsors import config
from apps.sponsors.models import SponsoredItem

pytestmark = pytest.mark.django_db


@pytest.fixture
def forced(monkeypatch):
    """The two sponsored switches as the sandbox forces them ON (the test settings read the file unforced); Sponsored slots stay off."""
    both = {"sponsored_days_enabled": True, "sponsored_quests_enabled": True}
    monkeypatch.setattr(config, "switches", lambda: replace(config.Switches(), **both))


@pytest.fixture
def cafe(seeded):
    return Organization.objects.get(name="Sunrise Cafe", kind="business")


def figures(business):
    built = report.of(business, 90)
    return {str(row.label): row.cell for _title, rows in built.groups for row in rows}


def test_sunrise_cafe_shows_the_figures_the_test_list_promises(cafe):
    shown = figures(cafe)
    assert (
        shown["New volunteer-customers"].text == "16"
    )  # 15 neighbours and Sam, whose scan the seed made today
    assert shown["Returning volunteer-customers"].state == "hidden"  # 9 neighbours: under the floor
    assert shown["Repeat rate"].text == "60%"  # 6 came back this season and 9 are returning, of 25
    assert shown["Visits"].text == "31"
    assert shown["Perk cost"].text == "$12.92"  # 5% of 12 totals of 20.00 and Sam's 18.50
    assert shown["Cost for each visit"].text == "$0.99"
    assert shown["Members reached"].state == "hidden"  # nobody holds enough units for the floor


def test_the_cafe_is_still_only_a_supporter_so_the_earlier_test_lines_hold(cafe, monkeypatch):
    from apps.bizpage import config as page_config
    from apps.bizpage import tiers

    base = page_config.settings()
    monkeypatch.setattr(page_config, "settings", lambda: replace(base, tiers_enabled=True))
    assert tiers.of(cafe).id == "supporter"  # 25 members used the discount, but the pledge is new


def test_the_seed_made_two_live_sponsors_and_one_draft(seeded):
    live = SponsoredItem.objects.filter(active=True, kind__in=("day", "quest"))  # GM2 adds a goal
    assert {(item.business.name, item.kind) for item in live} == {
        ("Corner Bookshop", "day"),
        ("Corner Bookshop", "quest"),
    }
    assert all(item.host_agreed for item in live.filter(kind="day"))
    draft = SponsoredItem.objects.get(active=False, kind="day")
    assert (draft.business.name, draft.event.title, draft.host_agreed) == (
        "Lakeside Inn",
        "Serve lunch",
        False,
    )
    assert draft.created_by is None and not hasattr(draft, "price")


def test_the_seeded_sponsors_show_in_the_sandbox_while_the_slots_stay_off(seeded, web, forced):
    assert config.switches().ads_enabled is False  # the sandbox never turns Sponsored slots on
    pack = Event.objects.get(title="Sort and pack donations")
    html = web.get(pack.get_absolute_url()).content.decode()
    assert 'rel="sponsored">by Corner Bookshop</a>' in html
    lunch = Event.objects.get(title="Serve lunch")
    assert "sponsored-by" not in web.get(lunch.get_absolute_url()).content.decode()  # the draft
    shop = Organization.objects.get(name="Corner Bookshop")
    page = web.get(shop.get_absolute_url()).content.decode()
    assert "Sponsored by this business" in page and "Sort and pack donations" in page
    assert "GivingTuesday" in page


def test_no_new_person_was_made(seeded):
    assert get_user_model().objects.count() == len(BY_KEY)
