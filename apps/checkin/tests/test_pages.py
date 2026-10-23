"""Check-in page tests: the day's panel, check-in and check-out posts, the venue code page, the team's code screen and live board, and the hours pages for what check-in creates."""

import json
from datetime import timedelta

import pytest
from django.urls import reverse

from apps.accounts import services as accounts
from apps.checkin import rotating, services
from apps.checkin.models import CheckIn
from apps.events.models import SignUp
from apps.hours.models import HourEntry

from .conftest import INSIDE, OUTSIDE, arrive, leave, make_day, running_day_for


def day_url(day):
    return reverse("events:detail", kwargs={"pk": day.pk})


def post_in(client, day, **data):
    return client.post(reverse("checkin:in", kwargs={"pk": day.pk}), data)


def post_out(client, day, **data):
    return client.post(reverse("checkin:out", kwargs={"pk": day.pk}), data)


def where(reading):
    return {"lat": reading.lat, "lng": reading.lng, "accuracy": reading.accuracy}


# --- The volunteer's side ----------------------------------------------------------------------


def test_the_day_leads_with_check_in_for_a_person_who_joined(client, volunteer, running_day):
    client.force_login(volunteer)
    html = client.get(day_url(running_day)).content.decode()
    assert f'action="{reverse("checkin:in", kwargs={"pk": running_day.pk})}"' in html
    assert 'name="lat"' in html and "data-checkin" in html and "Check in" in html
    assert "Add to my calendar" not in html  # one primary action


def test_visitors_and_people_who_did_not_join_see_no_check_in(
    client, volunteer, stranger, running_day
):
    assert "data-checkin" not in client.get(day_url(running_day)).content.decode()
    client.force_login(stranger)
    assert "data-checkin" not in client.get(day_url(running_day)).content.decode()


def test_before_check_in_opens_the_day_says_when(client, org, volunteer):
    day = make_day(org, starts_at=running_day_for(org, volunteer).ends_at + timedelta(hours=2))
    SignUp.objects.create(event=day, user=volunteer)
    client.force_login(volunteer)
    html = client.get(day_url(day)).content.decode()
    assert "Check-in opens at" in html and "data-checkin" not in html
    assert "Add to my calendar" in html


def test_check_in_and_out_are_post_only_and_visitors_log_in_first(client, volunteer, running_day):
    for name in ("checkin:in", "checkin:out"):
        url = reverse(name, kwargs={"pk": running_day.pk})
        assert client.get(url).status_code == 405
        response = client.post(url)
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
        assert "next=" in response["Location"]
    assert not CheckIn.objects.exists()


def test_a_full_visit_through_the_pages_verifies_the_hours(client, volunteer, running_day):
    client.force_login(volunteer)
    response = post_in(client, running_day, **where(INSIDE))
    assert response["Location"] == day_url(running_day)
    assert "You are checked in" in client.get(day_url(running_day)).content.decode()
    html = client.get(day_url(running_day)).content.decode()
    assert (
        "Check out" in html
        and f'action="{reverse("checkin:out", kwargs={"pk": running_day.pk})}"' in html
    )
    CheckIn.objects.update(
        checked_in_at=running_day.starts_at + timedelta(minutes=5)
    )  # time passes
    post_out(client, running_day, **where(INSIDE))
    page = client.get(day_url(running_day)).content.decode()
    assert "Your 1 h 55 min are verified and now count" in page
    entry = HourEntry.objects.get()
    assert entry.status == "verified" and entry.auto_rule == "geofence"
    mine = client.get(reverse("hours:mine")).content.decode()
    assert "automatically on" in mine and "Inside the venue radius" in mine


def test_a_check_in_without_a_position_works_and_is_reviewed(client, volunteer, running_day):
    client.force_login(volunteer)  # what a browser without JavaScript or location posts
    post_in(client, running_day, lat="", lng="", accuracy="")
    mine = CheckIn.objects.get()
    assert mine.in_inside is None and mine.flags == ["no_position"]


@pytest.mark.parametrize(
    "junk",
    [
        {"lat": "abc", "lng": "1"},
        {"lat": "95", "lng": "0"},
        {"lat": "10"},
        {"lat": "nan", "lng": "nan"},
    ],
)
def test_nonsense_positions_are_treated_as_none_not_an_error(client, volunteer, running_day, junk):
    client.force_login(volunteer)
    assert post_in(client, running_day, **junk).status_code == 302
    assert CheckIn.objects.get().in_inside is None


def test_leaving_far_away_tells_the_volunteer_the_team_will_review(client, volunteer, running_day):
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))
    CheckIn.objects.update(checked_in_at=running_day.starts_at + timedelta(minutes=5))
    post_out(client, running_day, **where(OUTSIDE))
    page = client.get(day_url(running_day)).content.decode()
    assert "waiting for the team to review" in page
    assert HourEntry.objects.get().status == "pending"


def test_the_member_home_now_card_opens_check_in(client, volunteer, running_day):
    client.force_login(volunteer)
    html = client.get(reverse("home:index")).content.decode()
    assert running_day.title in html and day_url(running_day) in html and "Check in" in html
    arrive(volunteer, running_day)
    assert "Check out" in client.get(reverse("home:index")).content.decode()
    leave(volunteer, running_day)
    assert (
        "No volunteer day is happening right now"
        in client.get(reverse("home:index")).content.decode()
    )


# --- The venue's code --------------------------------------------------------------------------


def test_the_code_link_works_with_and_without_a_language_prefix(client, volunteer, running_day):
    token = rotating.make(running_day)
    short = client.get(f"/c/{token}")
    assert short.status_code == 302 and short["Location"] == f"/en/c/{token}"
    client.force_login(volunteer)
    html = client.get(f"/en/c/{token}").content.decode()
    assert running_day.title in html and f'value="{token}"' in html and "Check in" in html


def test_a_scan_by_a_visitor_asks_them_to_log_in_and_returns_to_the_day(client, running_day):
    html = client.get(f"/en/c/{rotating.make(running_day)}").content.decode()
    assert "Log in to check in" in html and "next=" in html and "data-checkin" not in html


def test_a_forged_or_old_code_says_it_has_expired(client, volunteer, running_day, monkeypatch):
    client.force_login(volunteer)
    forged = client.get("/en/c/12:abc:def")
    assert forged.status_code == 410 and "This code has expired" in forged.content.decode()
    token = rotating.make(running_day)
    real = rotating.signing.time.time()
    monkeypatch.setattr(rotating.signing.time, "time", lambda: real + rotating.MAX_AGE_SECONDS + 5)
    assert client.get(f"/en/c/{token}").status_code == 410


def test_posting_a_code_checks_in_by_code_and_an_old_one_is_refused(client, volunteer, running_day):
    client.force_login(volunteer)
    post_in(client, running_day, token="stale", **where(INSIDE))
    assert not CheckIn.objects.exists()
    post_in(client, running_day, token=rotating.make(running_day), **where(INSIDE))
    assert CheckIn.objects.get().in_method == "qr"


def test_a_scan_by_someone_who_did_not_join_says_so(client, stranger, running_day):
    client.force_login(stranger)
    html = client.get(f"/en/c/{rotating.make(running_day)}").content.decode()
    assert "Join this volunteer day before you check in" in html and "data-checkin" not in html


# --- Accounts ----------------------------------------------------------------------------------


def test_the_data_export_lists_check_ins_without_any_position(volunteer, running_day):
    arrive(volunteer, running_day)
    leave(volunteer, running_day)
    data = json.loads(json.dumps(accounts.export_data(volunteer)))["checkins"]
    assert (
        len(data) == 1
        and data[0]["outcome"] == "verified"
        and data[0]["inside_at_check_in"] is True
    )
    assert "30.267" not in json.dumps(data) and "97.743" not in json.dumps(data)


def test_deleting_an_account_deletes_its_check_ins(volunteer, running_day):
    arrive(volunteer, running_day)
    leave(volunteer, running_day)
    volunteer.delete()
    assert not CheckIn.objects.exists() and not HourEntry.objects.exists()
    assert services.live_days(running_day.org)[0]["rows"] == []
