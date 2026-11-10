"""Recurring volunteer days (L8a): weekly and monthly repeats made at once, on the venue's clock, each one an ordinary day that stands alone."""

from datetime import UTC, date

import pytest

from apps.events import recurrence, services
from apps.events.models import Event
from apps.orgs import services as orgs

from .conftest import make_day, manage_url
from .test_manage import payload

JERUSALEM = Event(timezone="Asia/Jerusalem").tz


def series(start, end, repeat, until):
    """The days of a series as (local date, local hour) pairs, from the first day's local start and end."""
    from datetime import datetime

    first = datetime.fromisoformat(start).replace(tzinfo=JERUSALEM)
    last = datetime.fromisoformat(end).replace(tzinfo=JERUSALEM)
    return recurrence.occurrences(first, last, JERUSALEM, repeat, until)


def local(found):
    return [(s.astimezone(JERUSALEM).date(), s.astimezone(JERUSALEM).hour) for s, _e in found]


def test_a_weekly_day_keeps_its_clock_time_when_the_clocks_change():
    found = series("2035-03-10T10:00", "2035-03-10T13:00", "weekly", date(2035, 4, 7))
    assert [d.isoformat() for d, _h in local(found)] == [
        "2035-03-10", "2035-03-17", "2035-03-24", "2035-03-31", "2035-04-07",
    ]  # fmt: skip
    assert {hour for _d, hour in local(found)} == {10}  # Israel's clocks move on 2035-03-23
    assert (
        found[0][0].astimezone(UTC).hour == 8 and found[2][0].astimezone(UTC).hour == 7
    )  # in UTC it shifts by the hour
    assert all(end.astimezone(JERUSALEM).hour == 13 for _s, end in found)


def test_the_last_day_may_fall_on_the_end_date_and_not_after_it():
    assert len(series("2035-03-10T10:00", "2035-03-10T13:00", "weekly", date(2035, 3, 24))) == 3
    assert len(series("2035-03-10T10:00", "2035-03-10T13:00", "weekly", date(2035, 3, 23))) == 2


def test_a_monthly_day_keeps_its_date_and_a_short_month_takes_its_last_day():
    found = series("2035-01-31T10:00", "2035-01-31T12:00", "monthly", date(2035, 5, 31))
    assert [d.isoformat() for d, _h in local(found)] == [
        "2035-01-31",
        "2035-02-28",
        "2035-03-31",
        "2035-04-30",
        "2035-05-31",
    ]  # fmt: skip  (March is the 31st again: the date is never carried over from February)


def test_a_monthly_day_crosses_the_new_year():
    found = series("2035-11-15T10:00", "2035-11-15T12:00", "monthly", date(2036, 2, 15))
    assert [d.isoformat() for d, _h in local(found)] == [
        "2035-11-15", "2035-12-15", "2036-01-15", "2036-02-15",
    ]  # fmt: skip


def test_a_day_that_ends_after_midnight_keeps_its_length_on_the_wall_clock():
    found = series("2035-05-14T22:00", "2035-05-15T01:00", "weekly", date(2035, 5, 21))
    assert [e.astimezone(JERUSALEM).day for _s, e in found] == [15, 22]


def post(client, org, **changes):
    return client.post(manage_url("new", org), payload(**changes))


WEEKLY = {"repeat": "weekly", "repeat_until": "2035-06-04"}  # 14 May to 4 June: four Mondays


def test_posting_a_weekly_day_makes_four_ordinary_days(client, org, owner):
    client.force_login(owner)
    response = post(client, org, **WEEKLY)
    assert response.status_code == 302 and response["Location"] == manage_url("manage", org)
    days = list(org.events.order_by("starts_at"))
    assert [d.local_start.date().isoformat() for d in days] == [
        "2035-05-14", "2035-05-21", "2035-05-28", "2035-06-04",
    ]  # fmt: skip
    assert {d.title for d in days} == {"Pantry shift"} and {d.status for d in days} == {"published"}
    assert all(sorted(d.cause_slugs) == ["community", "food"] for d in days)
    assert all(d.created_by == owner for d in days)
    page = client.get(response["Location"]).content.decode()
    assert "Volunteer days posted: 4" in page


def test_a_day_that_does_not_repeat_still_posts_one_day(client, org, owner):
    client.force_login(owner)
    response = post(client, org, repeat="none", repeat_until="2035-06-04")  # the date is ignored
    assert org.events.count() == 1
    assert response["Location"] == manage_url("edit", org, pk=org.events.get().pk)
    post(client, org, title="Another", starts_at="2035-05-15T10:00", ends_at="2035-05-15T13:00")
    assert org.events.count() == 2  # leaving the repeat box alone means no repeat


def test_changing_one_day_never_touches_the_others(client, org, owner):
    client.force_login(owner)
    post(client, org, **WEEKLY)
    first, second, third, fourth = org.events.order_by("starts_at")
    edit = payload(title="Moved to the garden", venue_name="Garden", capacity="5")
    edit["starts_at"], edit["ends_at"] = "2035-05-21T16:00", "2035-05-21T18:00"
    assert client.post(manage_url("edit", org, pk=second.pk), edit).status_code == 302
    services.cancel(org.memberships.get(role="owner"), third)
    for event in (first, second, third, fourth):
        event.refresh_from_db()
    assert second.title == "Moved to the garden" and second.capacity == 5
    assert second.local_start.hour == 16 and second.venue_name == "Garden"
    assert third.is_cancelled
    for untouched in (first, fourth):
        assert untouched.title == "Pantry shift" and untouched.venue_name == "Community Hall"
        assert untouched.capacity is None and not untouched.is_cancelled
        assert untouched.local_start.hour == 10


def test_a_full_day_does_not_fill_the_others(org, volunteer):
    owner_role = org.memberships.get(role="owner")
    days = recurrence.create_series(
        owner_role,
        {
            "title": "Pantry shift",
            "description": "",
            "timezone": "UTC",
            "venue_name": "Hall",
            "address": "1 Main Street",
            "city": "Austin",
            "country": "US",
            "radius_m": 150,
            "latitude": "30.267200",
            "longitude": "-97.743100",
            "capacity": 1,
        },  # fmt: skip
        ["food"],
        series("2035-05-14T10:00", "2035-05-14T13:00", "weekly", date(2035, 5, 21)),
    )
    services.join(volunteer, days[0])
    assert days[0].is_full and not days[1].is_full  # fresh from the database: places are per day
    assert services.join(volunteer, days[1]) is None


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"repeat": "weekly", "repeat_until": ""}, "Choose the date the repeats end."),
        ({"repeat": "weekly", "repeat_until": "2035-05-18"}, "comes before the first repeat"),
        ({"repeat": "weekly", "repeat_until": "2035-05-14"}, "comes before the first repeat"),
        ({"repeat": "weekly", "repeat_until": "2036-05-20"}, "at most a year"),
    ],
)
def test_a_repeat_without_a_sensible_end_posts_nothing(client, org, owner, changes, message):
    client.force_login(owner)
    response = post(client, org, **changes)
    assert response.status_code == 200 and message in response.content.decode()
    assert org.events.count() == 0


def test_a_year_of_weekly_days_is_allowed_and_the_next_week_is_not(client, org, owner):
    client.force_login(owner)
    assert post(client, org, repeat="weekly", repeat_until="2036-05-14").status_code == 302
    assert (
        org.events.count() == 53
    )  # 14 May 2035 to 12 May 2036 (a Monday), the last on or before the end date
    assert org.events.count() <= services.MAX_UPCOMING_PER_ORG


def test_a_series_that_would_pass_the_limit_is_refused_whole(client, org, owner, monkeypatch):
    monkeypatch.setattr(services, "MAX_UPCOMING_PER_ORG", 3)
    make_day(org)
    client.force_login(owner)
    response = post(client, org, **WEEKLY)  # four more days on top of one: 5 > 3
    assert response.status_code == 200 and "is the most" in response.content.decode()
    assert org.events.count() == 1


def test_one_failed_day_leaves_no_half_made_series(org, owner, monkeypatch):
    owner_role = org.memberships.get(role="owner")
    real, made = services.create, []

    def flaky(actor, data, causes):
        if len(made) == 2:
            raise orgs.RuleError("boom")
        made.append(real(actor, data, causes))
        return made[-1]

    monkeypatch.setattr(services, "create", flaky)
    data = {
        "title": "T", "description": "", "timezone": "UTC", "venue_name": "Hall",
        "address": "1 Main Street", "city": "Austin", "country": "US", "radius_m": 150,
        "latitude": "30.267200", "longitude": "-97.743100", "capacity": None,
    }  # fmt: skip
    times = series("2035-05-14T10:00", "2035-05-14T13:00", "weekly", date(2035, 6, 4))
    with pytest.raises(orgs.RuleError):
        recurrence.create_series(owner_role, data, [], times)
    assert org.events.count() == 0  # the two made first were rolled back


def test_a_waiting_nonprofit_posts_no_series(client, owner, pending_org):
    client.force_login(pending_org.memberships.get(role="owner").user)
    response = post(client, pending_org, **WEEKLY)
    assert response.status_code == 200 and pending_org.events.count() == 0
    assert "once your organization is approved" in response.content.decode()


def test_staff_cannot_post_a_series(client, org, staff_user):
    client.force_login(staff_user)
    assert post(client, org, **WEEKLY).status_code == 403
    assert org.events.count() == 0


def test_the_new_day_page_offers_the_repeat_and_the_edit_page_does_not(client, org, owner, day):
    client.force_login(owner)
    new = client.get(manage_url("new", org)).content.decode()
    assert 'name="repeat"' in new and 'name="repeat_until"' in new and "Every week" in new
    edit = client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    assert 'name="repeat"' not in edit and 'name="repeat_until"' not in edit


def test_a_repeat_sent_to_the_edit_page_is_ignored(client, org, owner, day):
    client.force_login(owner)
    start = day.local_start.replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M")
    end = day.local_end.replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M")
    data = payload(starts_at=start, ends_at=end, repeat="weekly", repeat_until="2035-06-04")
    assert client.post(manage_url("edit", org, pk=day.pk), data).status_code == 302
    assert org.events.count() == 1
