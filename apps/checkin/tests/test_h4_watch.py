"""H4 tests, readings while checked in: each is compared with the venue and dropped, only counts and the last time inside are kept, an outside reading sends the hours to the team, a reading stream faster than the page's is ignored, and no coordinate is stored anywhere."""

import re
from datetime import timedelta

import pytest
from django.db import connection
from django.urls import reverse

from apps.accounts import services as accounts
from apps.checkin import services, watch
from apps.checkin.forms import Reading
from apps.checkin.policy import Policy, policy
from apps.orgs.services import RuleError

from .conftest import INSIDE, OUTSIDE, VAGUE, arrive, leave
from .test_pages import day_url, post_in, post_out, where


def at(day, minutes):
    return day.starts_at + timedelta(minutes=minutes)


def test_the_check_in_is_the_first_reading(volunteer, running_day):
    mine = arrive(volunteer, running_day, INSIDE)
    assert (mine.readings_inside, mine.readings_outside, mine.readings_none) == (1, 0, 0)
    assert mine.last_inside_at == mine.checked_in_at


def test_a_reading_inside_adds_to_the_counts_and_moves_the_last_time(volunteer, running_day):
    arrive(volunteer, running_day, INSIDE)
    mine = watch.record(volunteer, running_day, INSIDE, now=at(running_day, 25))
    assert (mine.readings_inside, mine.last_inside_at) == (2, at(running_day, 25))
    assert mine.flags == []


def test_unusable_readings_are_counted_and_flag_nothing(volunteer, running_day):
    arrive(volunteer, running_day, INSIDE)
    watch.record(volunteer, running_day, None, now=at(running_day, 25))  # the phone shared nothing
    mine = watch.record(volunteer, running_day, VAGUE, now=at(running_day, 35))  # 900 m off
    assert (mine.readings_inside, mine.readings_none, mine.last_inside_at) == (
        1,
        2,
        at(running_day, 5),
    )
    assert mine.flags == []


def test_a_reading_outside_flags_the_stay_and_the_hours_go_to_the_team(volunteer, running_day):
    arrive(volunteer, running_day, INSIDE)
    mine = watch.record(volunteer, running_day, OUTSIDE, now=at(running_day, 25))
    assert mine.readings_outside == 1 and mine.flags == ["left_venue"]
    watch.record(volunteer, running_day, OUTSIDE, now=at(running_day, 35))
    assert volunteer.checkins.get().flags == ["left_venue"]  # flagged once
    done = leave(volunteer, running_day, INSIDE)  # back inside at the end
    assert done.outcome == "review" and done.entry.status == "pending"
    assert "A position reading during the stay was outside the venue radius" in done.flag_labels


def test_the_allowed_number_of_outside_readings_comes_from_the_founders_file(
    monkeypatch, volunteer, running_day
):
    monkeypatch.setattr(watch, "policy", lambda: Policy(policy().every, policy().recover, 1))
    arrive(volunteer, running_day, INSIDE)
    assert watch.record(volunteer, running_day, OUTSIDE, now=at(running_day, 25)).flags == []
    assert watch.record(volunteer, running_day, OUTSIDE, now=at(running_day, 35)).flags == [
        "left_venue"
    ]


def test_a_clean_stay_still_verifies_at_check_out_and_counts_the_last_reading(
    volunteer, running_day
):
    arrive(volunteer, running_day, INSIDE)
    watch.record(volunteer, running_day, INSIDE, now=at(running_day, 65))
    done = leave(volunteer, running_day, INSIDE)
    assert done.outcome == "verified" and done.entry.auto_rule == "geofence"
    assert (done.readings_inside, done.last_inside_at) == (3, at(running_day, 120))


def test_readings_that_come_faster_than_the_page_sends_them_are_ignored(volunteer, running_day):
    arrive(volunteer, running_day, INSIDE)
    for _ in range(40):  # a script, not a page that waits ten minutes
        watch.record(volunteer, running_day, INSIDE, now=at(running_day, 6))
    mine = volunteer.checkins.get()
    assert mine.readings_inside <= 3 and mine.last_inside_at == at(running_day, 6)


def test_only_an_open_check_in_takes_readings(volunteer, running_day):
    with pytest.raises(RuleError):
        watch.record(volunteer, running_day, INSIDE, now=at(running_day, 25))  # not checked in
    arrive(volunteer, running_day, INSIDE)
    with pytest.raises(RuleError):
        watch.record(volunteer, running_day, INSIDE, now=running_day.ends_at + timedelta(hours=3))
    leave(volunteer, running_day, INSIDE)
    with pytest.raises(RuleError):
        watch.record(volunteer, running_day, INSIDE, now=at(running_day, 130))  # already out


# --- The page's request ----------------------------------------------------------------------


def reading_url(day):
    return reverse("checkin:reading", kwargs={"pk": day.pk})


def test_a_reading_posted_by_the_page_is_counted_and_nothing_comes_back(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    response = client.post(reading_url(running_day), where(INSIDE))
    assert response.status_code == 204 and response.content == b""
    assert volunteer.checkins.get().readings_inside == 2


def test_the_page_sends_nothing_usable_when_the_phone_shares_nothing(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    assert client.post(reading_url(running_day), {}).status_code == 204
    assert volunteer.checkins.get().readings_none == 1


def test_who_may_send_a_reading(client, volunteer, stranger, running_day):
    assert client.post(reading_url(running_day), where(INSIDE)).status_code == 401  # a visitor
    client.force_login(stranger)  # signed in, never checked in to this day
    assert client.post(reading_url(running_day), where(INSIDE)).status_code == 409
    client.force_login(volunteer)
    assert client.get(reading_url(running_day)).status_code == 405  # POST only
    assert client.post(reading_url(running_day), where(INSIDE)).status_code == 409  # not checked in


def test_without_agreement_no_reading_is_taken(client, monkeypatch, volunteer, running_day):
    from apps.checkin import consent

    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    monkeypatch.setattr(consent, "has", lambda user: False)
    assert client.post(reading_url(running_day), where(INSIDE)).status_code == 403
    assert volunteer.checkins.get().readings_inside == 1


def test_one_person_cannot_add_readings_to_anothers_check_in(
    client, volunteer, second_volunteer, running_day
):
    from apps.events.models import SignUp

    SignUp.objects.create(event=running_day, user=second_volunteer)
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    client.force_login(second_volunteer)
    assert client.post(reading_url(running_day), where(OUTSIDE)).status_code == 409
    assert volunteer.checkins.get().readings_outside == 0 and volunteer.checkins.get().flags == []


def test_the_open_page_is_told_how_often_to_read_and_when_the_next_one_is_due(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    html = client.get(day_url(running_day)).content.decode()
    assert f'data-watch="{reading_url(running_day)}"' in html and 'data-every="10"' in html
    first = int(re.search(r'data-first="(\d+)"', html)[1])
    assert (
        590 <= first <= 600
    )  # ten minutes after the check-in's own reading, which was a moment ago
    assert (
        "data-watching hidden" in html
    )  # shown by the script, so the page never claims what it cannot do


def test_a_person_who_did_not_agree_is_not_watched(client, monkeypatch, volunteer, running_day):
    from apps.checkin import consent

    monkeypatch.setattr(consent, "has", lambda user: False)
    client.force_login(volunteer)
    post_in(client, running_day)
    html = client.get(day_url(running_day)).content.decode()
    assert "data-watch" not in html and "data-checkin" not in html
    assert "checked in without location" in html and "Check out" in html


def test_the_data_download_shows_the_counts_and_no_position(volunteer, running_day):
    arrive(volunteer, running_day, INSIDE)
    watch.record(volunteer, running_day, OUTSIDE, now=at(running_day, 25))
    row = services.export(volunteer)[0]
    assert row["position_readings"]["inside"] == 1 and row["position_readings"]["outside"] == 1
    assert "lat" not in str(row).lower()
    assert "location_consent" in accounts.export_data(volunteer)


# --- No coordinate is stored anywhere ------------------------------------------------------------

SECRET = Reading(30.26731, -97.74297, 12)  # inside the radius, and a pair that appears nowhere else


def test_no_coordinate_is_stored_anywhere(client, volunteer, running_day):
    """Check in, read twice, check out; then look in every column of every table for the pair that was sent."""
    client.force_login(volunteer)
    post_in(client, running_day, **where(SECRET))
    volunteer.checkins.update(checked_in_at=at(running_day, 10))
    client.post(reading_url(running_day), where(SECRET))
    watch.record(volunteer, running_day, SECRET, now=at(running_day, 45))
    post_out(client, running_day, **where(SECRET))
    mine = volunteer.checkins.get()
    assert mine.outcome == "verified" and mine.readings_inside == 4  # the readings did arrive
    names = {field.name for field in mine._meta.get_fields()}
    assert not {"lat", "lng", "latitude", "longitude", "position", "coords"} & names
    needles = (
        "30.26731",
        "97.74297",
    )  # the pair as sent: long enough never to be a timestamp by chance
    with connection.cursor() as cursor:
        for table in connection.introspection.table_names():
            cursor.execute(f'SELECT * FROM "{table}"')  # noqa: S608  (table names come from the database itself)
            for row in cursor.fetchall():
                text = " ".join(str(value) for value in row)
                assert not any(needle in text for needle in needles), table
