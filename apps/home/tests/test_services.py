"""Member home rules: a new member, hours and levels, days today and later, the feed, the organisations a member runs, the small calendar and what stays out."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import services as days
from apps.events.tests.conftest import FAR
from apps.home import feed, services
from apps.home.tests.conftest import give_hours, join, later_day, make_day, running_day
from apps.levels import ladder

pytestmark = pytest.mark.django_db


def test_a_new_member_has_nothing_yet_and_is_welcomed(member):
    home = services.build(member)
    assert home.is_new
    assert home.standing.level.number == 0
    assert home.standing.next_level.number == 1
    assert home.standing.minutes_to_next == ladder.get(1).minutes
    assert home.verified_hours == 0
    assert (home.today, home.later, home.organisations, home.invites) == ([], [], [], [])
    assert home.rewards_url == reverse("rewards:mine")


def test_verified_hours_set_the_level_the_number_and_the_progress(member, org):
    give_hours(member, org, 20)
    home = services.build(member)
    assert not home.is_new
    assert home.verified_hours == 20
    assert home.standing.level.number == 2  # Avocado from 20 hours
    assert home.standing.next_level.number == 3
    assert home.standing.minutes_to_next == (40 - 20) * 60


def test_hours_that_are_not_verified_do_not_count_but_end_the_welcome(member, org):
    give_hours(member, org, 5, status="pending")
    give_hours(member, org, 5, status="declined")
    home = services.build(member)
    assert home.verified_hours == 0
    assert home.standing.level.number == 0
    assert not home.is_new  # they have started: something is waiting for the nonprofit


def test_a_day_joined_that_is_running_is_today(member, org):
    day = running_day(org, member)
    home = services.build(member)
    assert home.today == [day]
    assert home.later == []
    assert not home.is_new


def test_a_day_joined_for_later_is_next_not_today(member, org):
    day = later_day(org, member)
    home = services.build(member)
    assert home.today == []
    assert home.later == [day]
    assert home.more_later == 0


def test_only_the_next_days_are_listed_and_the_rest_are_counted(member, org):
    days = [later_day(org, member, days=n, title=f"Shift {n}") for n in (2, 3, 4, 5)]
    home = services.build(member)
    assert home.later == days[: services.NEXT_SHOWN]
    assert home.more_later == 2


def test_a_cancelled_a_finished_or_unapproved_day_is_not_shown(member, org, pending_org):
    cancelled = later_day(org, member)
    cancelled.status = "cancelled"
    cancelled.save()
    past = timezone.now() - timedelta(days=2)
    join(member, make_day(org, starts_at=past, ends_at=past + timedelta(hours=3)))
    later_day(pending_org, member)
    home = services.build(member)
    assert (home.today, home.later) == ([], [])


def test_another_persons_days_and_hours_are_never_shown(member, second_volunteer, org):
    later_day(org, second_volunteer)
    give_hours(second_volunteer, org, 50)
    home = services.build(member)
    assert (home.today, home.later, home.verified_hours) == ([], [], 0)
    assert [item for item in home.feed if item.kind != "nonprofit"] == []


def test_a_member_who_also_runs_an_organisation_gets_the_row(owner, org, member):
    assert [m.org for m in services.build(owner).organisations] == [org]
    assert services.build(member).organisations == []


def test_the_day_is_today_on_the_venue_clock(member, org):
    """A day that begins tomorrow in Jerusalem is later even when it is still the same date in UTC."""
    now = datetime(2035, 5, 14, 20, 0, tzinfo=UTC)  # 23:00 in Jerusalem
    tomorrow = make_day(org, starts_at=now + timedelta(hours=2), ends_at=now + timedelta(hours=5))
    assert tomorrow.local_start.date() == date(2035, 5, 15)
    assert services.split_today([tomorrow], now) == ([], [tomorrow])
    tonight = make_day(org, starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=1))
    assert services.split_today([tonight], now) == ([tonight], [])


def test_a_link_exists_only_once_its_page_does():
    assert services.url_if_exists("rewards:mine") == reverse("rewards:mine")
    assert services.url_if_exists("nowhere:none") == ""
    assert services.url_if_exists("home:index") == reverse("home:index")


# --- The small calendar ------------------------------------------------------------------------------


def test_the_small_calendar_shades_today_and_dots_the_days_joined(member, org):
    day = make_day(org, starts_at=FAR, ends_at=FAR + timedelta(hours=3))
    join(member, day)
    make_day(org, starts_at=FAR + timedelta(days=1), ends_at=FAR + timedelta(days=1, hours=3))
    month = services.month_calendar(member, date(2035, 5, 14))
    cells = {cell.day: cell for week in month.weeks for cell in week}
    assert cells[date(2035, 5, 14)].is_today
    assert [cell.day for cell in cells.values() if cell.is_today] == [date(2035, 5, 14)]
    assert cells[date(2035, 5, 14)].count == 1
    assert cells[date(2035, 5, 15)].count == 0  # a day the member did not join has no dot
    assert cells[date(2035, 5, 14)].url == (
        reverse("events:calendar") + "?month=2035-05&day=2035-05-14&mine=1#day-panel"
    )
    assert cells[date(2035, 5, 15)].url is None
    assert month.url == reverse("events:calendar") + "?month=2035-05&mine=1"


def test_the_calendar_reads_days_without_loading_their_causes(
    member, org, django_assert_num_queries
):
    join(member, make_day(org, starts_at=FAR, ends_at=FAR + timedelta(hours=3)))
    with django_assert_num_queries(1):
        found = days.days_between(
            member, date(2035, 5, 1), date(2035, 5, 31), only_mine=True, with_causes=False
        )
    assert list(found) == [date(2035, 5, 14)]


# --- The feed ---------------------------------------------------------------------------------------


def test_the_feed_has_the_members_own_verified_hours_and_level_ups(member, org):
    give_hours(member, org, 10)
    kinds = [item.kind for item in feed.build(member)]
    assert kinds.count("member") == 1
    assert kinds.count("levelup") == 1
    item = next(item for item in feed.build(member) if item.kind == "levelup")
    assert item.level.number == 1
    assert next(i for i in feed.build(member) if i.kind == "member").org_name == org.name


def test_level_ups_are_found_where_the_running_total_crosses_a_level():
    day = datetime(2026, 5, 1, tzinfo=UTC)
    entries = [
        (5 * 60, day, "A"),
        (5 * 60, day + timedelta(days=1), "A"),
        (10 * 60, day + timedelta(days=2), "A"),
    ]
    found = feed.level_ups(entries)
    assert [(item.level.number, item.when) for item in found] == [
        (1, day + timedelta(days=1)),  # 10 h reaches Apple (8 h)
        (2, day + timedelta(days=2)),  # 20 h reaches Avocado (20 h)
    ]


def test_one_entry_that_crosses_several_levels_is_one_level_up():
    entries = [(40 * 60, datetime(2026, 5, 1, tzinfo=UTC), "A")]
    assert [item.level.number for item in feed.level_ups(entries)] == [3]  # 40 h is Banana


def test_the_feed_offers_open_days_from_known_nonprofits_first(member, org, rival):
    soon = timezone.now() + timedelta(days=1)
    unknown = make_day(rival, title="Hill day", starts_at=soon, ends_at=soon + timedelta(hours=3))
    give_hours(member, org, 2)
    known = make_day(
        org,
        title="Pantry day",
        starts_at=soon + timedelta(days=5),
        ends_at=soon + timedelta(days=5, hours=3),
    )
    days = [item.event for item in feed.build(member) if item.kind == "nonprofit"]
    assert days == [known, unknown]


def test_the_feed_leaves_out_joined_cancelled_full_finished_and_unapproved_days(
    member, second_volunteer, org, pending_org
):
    joined = later_day(org, member, title="Joined")
    cancelled = later_day(org, second_volunteer, title="Cancelled")
    cancelled.status = "cancelled"
    cancelled.save()
    full = later_day(org, second_volunteer, title="Full", capacity=1)
    later_day(pending_org, second_volunteer, title="Unapproved")
    gone = timezone.now() - timedelta(days=1)
    make_day(org, title="Finished", starts_at=gone, ends_at=gone + timedelta(hours=2))
    open_day = make_day(org, title="Open")
    shown = [item.event for item in feed.build(member) if item.kind == "nonprofit"]
    assert joined not in shown and cancelled not in shown and full not in shown
    assert shown == [open_day]


def test_the_feed_is_newest_first_and_short(member, org):
    for _ in range(12):
        give_hours(member, org, 1)
    for n in range(5):
        make_day(org, title=f"Open {n}")
    items = feed.build(member)
    assert len(items) <= feed.FEED_SHOWN
    assert [item.when for item in items] == sorted((item.when for item in items), reverse=True)
    assert sum(item.kind == "nonprofit" for item in items) <= feed.DAYS_SHOWN


def test_the_feed_is_empty_when_there_is_nothing_to_say(member):
    assert feed.build(member) == []


def test_hours_in_a_row_with_one_nonprofit_are_one_bubble_with_the_time_added_up(member, org):
    for _ in range(3):
        give_hours(member, org, 2)
    bubbles = [item for item in feed.build(member) if item.kind == "member"]
    assert [(item.org_name, item.minutes, item.entries) for item in bubbles] == [
        (org.name, 6 * 60, 3)
    ]


def test_hours_with_another_nonprofit_in_between_stay_apart(member, org, rival):
    give_hours(member, org, 1)
    give_hours(member, rival, 1)
    give_hours(member, org, 1)
    bubbles = [item for item in feed.build(member) if item.kind == "member"]
    assert [item.org_name for item in bubbles] == [org.name, rival.name, org.name]
    assert [item.entries for item in bubbles] == [1, 1, 1]


def test_the_open_days_of_one_nonprofit_are_one_bubble_that_counts_the_others(member, org, rival):
    for n in range(3):
        make_day(org, title=f"Pantry {n}", starts_at=timezone.now() + timedelta(days=n + 1))
    make_day(rival, title="Hill day", starts_at=timezone.now() + timedelta(days=9))
    bubbles = [item for item in feed.build(member) if item.kind == "nonprofit"]
    assert [(item.event.title, item.more) for item in bubbles] == [("Hill day", 0), ("Pantry 0", 2)]


def test_the_home_page_says_how_many_entries_and_days_a_bubble_stands_for(
    client, member, org, rival
):
    for _ in range(2):
        give_hours(member, org, 1)
    for n in range(3):
        make_day(rival, title=f"Hill {n}", starts_at=timezone.now() + timedelta(days=n + 1))
    client.force_login(member)
    html = client.get("/en/home/").content.decode()
    assert "verified with City Shelter in 2 entries." in html
    assert "More days from this nonprofit: 2" in html
    assert html.count("Volunteers wanted:") == 1
