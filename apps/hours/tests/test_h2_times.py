"""H2 tests, Start and End: the minutes two clock times imply (midnight, clock changes, the 15-minute and 12-hour limits), how they are stored and shown, who sees them, and that older and check-in entries read as before."""

import json
import re
from datetime import UTC, date, datetime, time, timedelta
from html import unescape
from importlib import import_module

import pytest
from django.urls import reverse

from apps.accounts import services as accounts
from apps.checkin.tests.conftest import arrive, leave, running_day_for
from apps.hours import clock, services
from apps.hours.forms import LogForm
from apps.hours.models import HourEntry
from apps.hours.templatetags.hours import times
from apps.orgs.services import RuleError

from .conftest import log_hours, make_day, member_of, yesterday

JERUSALEM, NEW_YORK = "Asia/Jerusalem", "America/New_York"


def span(day, start, end, tz=JERUSALEM):
    return clock.window_for(
        date.fromisoformat(day), time.fromisoformat(start), time.fromisoformat(end), tz
    )


def timed(user, org, start, end, day=None):
    """Hours logged through the rules with a Start and End, on the nonprofit's clock."""
    day = day or yesterday()
    window = clock.window_for(
        day, time.fromisoformat(start), time.fromisoformat(end), clock.zone_for(org)
    )
    return services.log(user, org, day, window.minutes, "", window=window)


def post(client, org, start, end, path="/en/hours/new/", **fields):
    data = {"org": org.pk, "worked_on": yesterday().isoformat(), "start": start, "end": end}
    return client.post(path, {**data, **fields}, follow=True)


# --- The minutes two times imply -------------------------------------------------------------------


def test_nine_to_a_quarter_past_eleven_is_135_minutes():
    window = span("2026-10-20", "09:00", "11:15")
    assert window.minutes == 135 and window.tz == JERUSALEM
    assert window.starts_at == datetime(2026, 10, 20, 6, 0, tzinfo=UTC)  # Jerusalem is UTC+3 then
    assert window.ends_at == datetime(2026, 10, 20, 8, 15, tzinfo=UTC)


@pytest.mark.parametrize(
    ("start", "end", "minutes"),
    [("22:00", "01:00", 180), ("23:45", "00:00", 15), ("12:00", "12:00", 24 * 60)],
)
def test_an_end_at_or_before_the_start_is_on_the_next_day(start, end, minutes):
    window = span("2026-10-20", start, end)
    assert window.minutes == minutes
    assert window.ends_at.astimezone(clock.ZoneInfo(JERUSALEM)).date() == date(2026, 10, 21)


@pytest.mark.parametrize(
    ("day", "start", "end", "tz", "minutes"),
    [
        ("2026-03-08", "01:00", "04:00", NEW_YORK, 120),  # the clocks go forward at 02:00
        ("2026-11-01", "00:00", "03:00", NEW_YORK, 240),  # and back at 02:00
        ("2026-10-31", "23:00", "03:00", NEW_YORK, 300),  # across midnight and the change
        ("2026-03-27", "01:00", "04:00", JERUSALEM, 120),
        ("2026-10-25", "00:00", "03:00", JERUSALEM, 240),
    ],
)
def test_a_clock_change_day_counts_the_time_that_passed(day, start, end, tz, minutes):
    assert span(day, start, end, tz).minutes == minutes


def test_a_time_the_clocks_skip_is_refused_and_a_repeated_one_is_its_first():
    with pytest.raises(RuleError, match="does not exist"):
        span("2026-03-08", "02:30", "04:00", NEW_YORK)
    with pytest.raises(RuleError, match="does not exist"):
        span("2026-03-08", "01:00", "02:30", NEW_YORK)
    assert span("2026-11-01", "01:30", "03:00", NEW_YORK).starts_at == datetime(
        2026, 11, 1, 5, 30, tzinfo=UTC
    )  # 01:30 daylight time, the first of the two


def test_the_form_offers_every_quarter_hour_and_no_other_minute(client, org, volunteer):
    client.force_login(volunteer)
    page = client.get(f"/en/hours/new/?org={org.slug}").content.decode()
    for name in ("start", "end"):
        select = re.search(rf'<select name="{name}".*?</select>', page, re.S)[0]
        values = re.findall(r'<option value="(\d\d:\d\d)"', select)
        assert len(values) == 96 and {v[3:] for v in values} == {"00", "15", "30", "45"}


def test_a_day_across_a_clock_change_ends_where_the_day_does(org):
    start = datetime(
        2026, 3, 8, 6, 0, tzinfo=UTC
    )  # 01:00 in New York, before the clocks go forward
    day = make_day(org, starts_at=start, ends_at=start + timedelta(hours=2), timezone=NEW_YORK)
    initial = LogForm(event=day).initial
    assert (initial["start"], initial["end"]) == ("01:00", "04:00")  # two hours, not 01:00 to 03:00


def test_the_form_names_the_clock_only_when_it_is_known(client, org, volunteer):
    client.force_login(volunteer)
    page = unescape(client.get(f"/en/hours/new/?org={org.slug}").content.decode())
    assert "Times are on" not in page  # a US nonprofit with no day posted: Eastern time is a guess
    assert clock.zone_for(org) == NEW_YORK and not clock.zone_is_known(org)
    make_day(org, timezone="America/Chicago")
    page = unescape(client.get(f"/en/hours/new/?org={org.slug}").content.decode())
    assert "Times are on the nonprofit's clock (US Central)." in page
    assert clock.zone_for(org) == "America/Chicago" and clock.zone_is_known(org)


# --- The limits ------------------------------------------------------------------------------------


def test_fifteen_minutes_is_the_least_and_twelve_hours_the_most(org, volunteer):
    assert timed(volunteer, org, "09:00", "09:15").minutes == 15
    assert timed(volunteer, org, "08:00", "20:00", yesterday() - timedelta(days=1)).minutes == 720
    with pytest.raises(RuleError, match="at most 12 h"):
        timed(volunteer, org, "08:00", "20:15", yesterday() - timedelta(days=2))
    with pytest.raises(RuleError, match="at most 12 h"):
        timed(volunteer, org, "09:00", "09:00", yesterday() - timedelta(days=3))  # a whole day
    assert HourEntry.objects.count() == 2


def test_the_page_says_when_start_and_end_give_too_long_a_stretch(client, org, volunteer):
    client.force_login(volunteer)
    page = post(client, org, "08:00", "20:15").content.decode()
    assert "One entry can be at most 12 h." in page and not HourEntry.objects.exists()


def test_hours_ahead_of_the_clock_are_refused(client, org, volunteer):
    tomorrow = (yesterday() + timedelta(days=2)).isoformat()
    client.force_login(volunteer)
    page = post(client, org, "23:00", "23:45", worked_on=tomorrow).content.decode()
    assert "Those hours have not happened yet." in page and not HourEntry.objects.exists()
    window = span("2026-10-20", "09:00", "10:00")
    now = window.ends_at - timedelta(minutes=15)
    clock.check_window(volunteer, window, date(2026, 10, 20), 60, now=now)  # a step ahead is fine
    with pytest.raises(RuleError, match="have not happened yet"):
        clock.check_window(
            volunteer, window, date(2026, 10, 20), 60, now=now - timedelta(minutes=1)
        )


def test_timed_hours_may_not_overlap_but_may_touch_or_repeat_a_length(org, volunteer):
    first = timed(volunteer, org, "09:00", "11:00")
    with pytest.raises(RuleError, match="overlap hours you already logged at"):
        timed(volunteer, org, "10:45", "12:00")
    assert timed(volunteer, org, "11:00", "13:00").minutes == 120  # starts when the first ends
    assert timed(volunteer, org, "14:00", "16:00").minutes == 120  # the same length, another time
    services.withdraw(volunteer, first)
    assert timed(volunteer, org, "09:30", "10:30").minutes == 60  # a withdrawn entry blocks nothing


def test_a_window_that_does_not_match_the_minutes_is_a_bug_not_a_message(org, volunteer):
    window = span(yesterday().isoformat(), "09:00", "10:00")
    with pytest.raises(ValueError, match="does not match"):
        services.log(volunteer, org, yesterday(), 45, window=window)
    assert not HourEntry.objects.exists()


# --- Stored and shown ------------------------------------------------------------------------------


def test_nine_to_quarter_past_eleven_stores_135_minutes_and_reads_2_h_15_min(
    client, org, volunteer
):
    client.force_login(volunteer)
    html = post(client, org, "09:00", "11:15").content.decode()
    entry = HourEntry.objects.get()
    assert entry.minutes == 135 and entry.ends_at - entry.starts_at == timedelta(minutes=135)
    assert entry.tz == clock.zone_for(org)
    begin, end = entry.local_times
    assert (begin.time(), end.time()) == (time(9, 0), time(11, 15))
    assert re.search(r"<p><bdi>[^<]+</bdi> · <bdi>2 h 15 min</bdi></p>", html)
    assert (
        f'<p class="entry-times"><bdi>{clock.show(time(9))} – {clock.show(time(11, 15))}</bdi></p>'
        in html
    )


def test_hebrew_reads_the_same_length_and_the_times_on_its_own_clock(client, org, volunteer):
    client.force_login(volunteer)
    html = post(client, org, "09:00", "11:15", path="/he/hours/new/").content.decode()
    assert HourEntry.objects.get().minutes == 135
    assert '<p class="entry-times"><bdi>09:00 – 11:15</bdi></p>' in html
    assert (
        "<bdi>2 ש&#x27; 15 דק&#x27;</bdi></p>" in html
    )  # the length reads in Hebrew since L5b wave 1
    assert "2 h 15 min" not in html


def test_past_midnight_says_the_next_day(client, org, volunteer, at_midday):
    client.force_login(volunteer)
    html = post(client, org, "22:00", "01:00").content.decode()
    assert HourEntry.objects.get().minutes == 180
    assert "(next day)" in html and "<bdi>3 h</bdi>" in html


def test_an_older_entry_looks_unchanged(client, org, volunteer):
    older = log_hours(volunteer, org, minutes=135)  # no Start or End: every entry from before H2
    assert (older.starts_at, older.ends_at, older.tz, older.local_times) == (None, None, None, None)
    client.force_login(volunteer)
    html = client.get(reverse("hours:mine")).content.decode()
    assert re.search(r"<p><bdi>[^<]+</bdi> · <bdi>2 h 15 min</bdi></p>", html)


def test_a_137_minute_check_in_reads_2_h_17_min_before_and_after(client, org, volunteer, at_midday):
    before = HourEntry.objects.create(  # a check-in entry as C7 wrote it, with no clock times
        user=volunteer,
        org=org,
        worked_on=yesterday(),
        minutes=137,
        source="location",
        status="verified",
        auto_rule="geofence",
        decided_at=datetime.now(UTC),
    )
    day = running_day_for(org, volunteer, hours_ago=3)
    arrive(volunteer, day, minutes=3)
    leave(volunteer, day, minutes=140)
    after = HourEntry.objects.exclude(pk=before.pk).get()
    assert (after.minutes, after.source) == (
        137,
        "location",
    )  # the exact minutes, not a quarter hour
    assert after.ends_at - after.starts_at == timedelta(minutes=137) and after.tz == JERUSALEM
    client.force_login(volunteer)
    html = client.get(reverse("hours:mine")).content.decode()
    shown = times(after)  # the page's own filter: past midnight it adds "(next day)"
    assert html.count("<bdi>2 h 17 min</bdi></p>") == 2  # as before, and with its clock times
    assert html.count('<p class="entry-times">') == 1 and f"{shown}</p>" in html
    assert before.local_times is None


def test_the_note_page_keeps_its_list_of_lengths(client, volunteer, us_registry):
    client.force_login(volunteer)
    html = client.get("/en/nonprofits/US/990000001/hours/").content.decode()
    assert 'name="minutes"' in html and 'name="start"' not in html


def test_the_data_export_carries_the_times(org, volunteer):
    older = log_hours(volunteer, org, minutes=60)
    newer = timed(volunteer, org, "09:00", "11:15", yesterday() - timedelta(days=1))
    rows = {
        r["minutes"]: r for r in json.loads(json.dumps(accounts.export_data(volunteer)))["hours"]
    }
    assert (rows[60]["starts_at"], rows[60]["ends_at"], rows[60]["tz"]) == (None, None, None)
    assert rows[135]["starts_at"] == newer.starts_at.isoformat() and rows[135]["tz"] == newer.tz
    assert older.pk != newer.pk


# --- Who sees them ---------------------------------------------------------------------------------


def test_anonymous_people_cannot_log_timed_hours(client, org):
    response = client.post(
        "/en/hours/new/",
        {"org": org.pk, "worked_on": yesterday().isoformat(), "start": "09:00", "end": "10:00"},
    )
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    assert not HourEntry.objects.exists()


def test_the_times_are_seen_by_their_owner_and_the_team_only(
    client, org, rival, volunteer, second_volunteer, coordinator
):
    entry = timed(volunteer, org, "09:00", "11:15")
    shown = clock.show(time(9))
    queue, review = (
        f"/en/o/{org.slug}/manage/verify/",
        f"/en/o/{org.slug}/manage/verify/{entry.pk}/",
    )
    client.force_login(volunteer)
    assert shown in client.get(reverse("hours:mine")).content.decode()
    client.force_login(second_volunteer)  # another volunteer's own page never lists them
    assert shown not in client.get(reverse("hours:mine")).content.decode()
    assert client.get(queue).status_code == 404 and client.get(review).status_code == 404
    client.force_login(rival.memberships.get(role="owner").user)  # another organization's team
    assert client.get(queue).status_code == 404 and client.get(review).status_code == 404
    client.force_login(coordinator)
    assert f"<bdi>{shown} – {clock.show(time(11, 15))}</bdi>" in client.get(queue).content.decode()
    assert "<dt>Time</dt>" in client.get(review).content.decode()
    services.decide(member_of(org, coordinator), entry, "verified")


def test_the_migration_only_adds_three_nullable_columns():
    migration = import_module("apps.hours.migrations.0005_hourentry_start_end_tz").Migration
    added = [
        (op.__class__.__name__, op.model_name, op.name, op.field.null)
        for op in migration.operations
    ]
    assert added == [
        ("AddField", "hourentry", "ends_at", True),
        ("AddField", "hourentry", "starts_at", True),
        ("AddField", "hourentry", "tz", True),
    ]
