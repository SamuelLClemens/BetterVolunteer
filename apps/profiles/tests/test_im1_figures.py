"""IM1: every number on the Impact panel and the Year page traces to rows already stored, and where nothing is stored the page says "Not measured" instead of an estimate."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.urls import reverse

from apps.benefits.tests.conftest import (  # noqa: F401  (an approved offer of Corner Shop for the reach test)
    make_offer,
    shop,
    shop_owner,
    staff_member,
)
from apps.hours.models import HourEntry
from apps.profiles import impact, impactyear

NOW = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
TODAY = NOW.date()


def entry(user, org, day, minutes, status="verified"):
    return HourEntry.objects.create(
        user=user,
        org=org,
        worked_on=day,
        minutes=minutes,
        status=status,
        decided_at=None if status == "pending" else NOW,
    )


@pytest.fixture
def rows(volunteer, walt, org, other_org):
    """Vera's stored hours: 2 h and 30 min this month and 1 h 30 min last month verified; a waiting, a declined and another member's entry must change nothing."""
    entry(volunteer, org, date(2026, 11, 3), 120)
    entry(volunteer, other_org, date(2026, 11, 3), 30)  # the same day at a second nonprofit
    entry(volunteer, org, date(2026, 10, 20), 90)
    entry(volunteer, org, date(2026, 11, 4), 300, "pending")
    entry(volunteer, org, date(2026, 11, 5), 180, "declined")
    entry(walt, org, date(2026, 11, 3), 600)
    return volunteer


def test_the_panel_counts_equal_the_stored_verified_rows(rows, org, other_org):
    found = impact.build(rows, today=TODAY, now=NOW)
    verified = HourEntry.objects.filter(user=rows, status="verified")
    assert found.month_minutes == 150 == sum(r.minutes for r in verified if r.worked_on.month == 11)
    assert found.minutes == 240 == sum(r.minutes for r in verified)
    assert found.days == 2 == len({r.worked_on for r in verified})
    assert found.nonprofits == 2 == len({r.org_id for r in verified})
    assert found.hours == 4 and found.month_hours == 2


def test_a_member_with_no_verified_hours_gets_zeros_not_estimates(volunteer):
    found = impact.build(volunteer, today=TODAY, now=NOW)
    assert (found.month_minutes, found.minutes, found.days, found.nonprofits) == (0, 0, 0, 0)
    assert found.is_empty


def test_an_uncounted_figure_is_none_so_the_page_cannot_print_a_number(rows, impact_switch):
    impact_switch(views_enabled=False)
    found = impact.build(rows, today=TODAY, now=NOW)
    assert found.profile_views is None and found.reached is None  # the pool is off in the data file


def test_the_page_prints_not_measured_for_each_figure_nothing_stores(client, rows, impact_switch):
    impact_switch(views_enabled=False)
    client.force_login(rows)
    html = client.get(reverse("profiles:impact")).content.decode()
    # Views off, memories and recaps not built, the pool off, no outcome line stored: four lines.
    assert html.count("<dd>Not measured</dd>") == 4
    for guess in ("estimated", "approximately", "about ", "worth $", "value of your time"):
        assert guess not in html


def test_the_page_prints_the_stored_counts(client, rows, monkeypatch):
    from django.utils import timezone  # noqa: PLC0415

    # "This month" must be November 2026, as the rows are: the real date failed from 2026-12-01.
    monkeypatch.setattr(timezone, "now", lambda: NOW)
    client.force_login(rows)
    html = client.get(reverse("profiles:impact")).content.decode()
    assert "2 h 30 min" in html  # this month
    assert '<span class="stat-figure">4</span>' in html  # verified hours in all, rounded down
    assert '<span class="stat-figure">2</span>' in html  # days and nonprofits


def test_views_are_read_from_the_stored_totals_only(rows, impact_switch):
    from apps.profiles.models import ViewDay  # noqa: PLC0415

    ViewDay.objects.create(owner=rows, kind="profile", day=date(2026, 11, 2), count=5)
    ViewDay.objects.create(owner=rows, kind="profile", day=date(2026, 10, 2), count=7)
    impact_switch(views_enabled=True)
    assert impact.build(rows, today=TODAY, now=NOW).profile_views == (5, 12)


def test_members_reached_counts_the_units_of_the_members_own_gifts(
    rows,
    walt,
    make_offer,  # noqa: F811  (the argument names the imported fixture)
    impact_switch,
    monkeypatch,
):
    from apps.benefits import config as benefits  # noqa: PLC0415
    from apps.benefits.models import Reservation  # noqa: PLC0415

    offer = make_offer()
    gift = Reservation.objects.create(
        offer=offer, member=rows, state="passed", held_at=NOW, expires_at=NOW + timedelta(days=1)
    )
    for state in ("claimed", "expired"):  # an expired hold reached nobody
        Reservation.objects.create(
            offer=offer,
            member=walt,
            state=state,
            donor_unit=gift,
            held_at=NOW,
            expires_at=NOW + timedelta(days=1),
        )
    monkeypatch.setattr(benefits, "pool_enabled", lambda: True)
    impact_switch(reach_enabled=False)  # the pool being on does not publish the count: item 254
    assert impact.build(rows, today=TODAY, now=NOW).reached is None
    impact_switch(reach_enabled=True)
    assert impact.build(rows, today=TODAY, now=NOW).reached == 1
    assert impact.reached_members(walt) == 0  # only a member's own gifts are read


def test_the_year_months_equal_the_stored_rows(rows):
    found = impactyear.build(rows, 2026)
    assert found.months[10] == 150 and found.months[9] == 90 and sum(found.months) == 240
    assert (found.minutes, found.days, found.nonprofits) == (240, 2, 2)
    assert found.best_month == 11
    assert impactyear.years_with_hours(rows) == [2026]


def test_a_year_with_no_hours_is_empty_not_filled_in(volunteer):
    found = impactyear.build(volunteer, 2025)
    assert found.is_empty and found.best_month is None and sum(found.months) == 0


def test_the_suggested_day_never_comes_from_both_countries(volunteer, impact_switch):
    assert impact.suggested_day(volunteer, NOW, "") is None  # no market known: no suggestion
    assert impact.suggested_day(volunteer, NOW, None) is None
