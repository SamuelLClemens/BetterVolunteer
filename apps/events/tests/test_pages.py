"""Page tests: the opportunities list, a day's page (visitor, member, team), join and leave, and the calendar."""

import json
import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import services

from .conftest import FAR, detail_url, make_day


def get(client, name, **kwargs):
    return client.get(reverse(f"events:{name}", kwargs=kwargs))


def test_the_list_shows_open_days_soonest_first(client, org, pending_org):
    late = make_day(org, title="Later", starts_at=timezone.now() + timedelta(days=9))
    soon = make_day(org, title="Sooner")
    cancelled = make_day(org, title="Cancelled one", status="cancelled")
    gone = make_day(org, title="Over", starts_at=timezone.now() - timedelta(days=3))
    hidden = make_day(pending_org, title="Unapproved")
    html = client.get("/en/opportunities/").content.decode()
    assert html.index(soon.title) < html.index(late.title)
    for left_out in (cancelled, gone, hidden):
        assert left_out.title not in html
    assert "No volunteer opportunities are listed yet" not in html


def test_the_list_keeps_its_empty_state(client, db):
    assert (
        "No volunteer opportunities are listed yet"
        in client.get("/en/opportunities/").content.decode()
    )


def test_a_visitor_sees_the_day_and_is_sent_to_log_in_to_join(client, day):
    html = client.get(detail_url(day)).content.decode()
    assert "Pantry shift" in html and "Community Hall" in html and "Add to calendar" in html
    login = re.search(r'href="([^"]+)">Log in to join', html).group(1).replace("&amp;", "&")
    assert "next=" in login and "join%3D1" in login
    assert "Join this volunteer day" not in html


def test_a_member_joins_with_one_post_and_gets_the_calendar_link(client, day, volunteer):
    client.force_login(volunteer)
    html = client.get(detail_url(day)).content.decode()
    assert "Join this volunteer day" in html
    response = client.post(reverse("events:join", kwargs={"pk": day.pk}), follow=True)
    html = response.content.decode()
    assert "You are signed up" in html and "Add to my calendar" in html
    assert services.signed_up(volunteer, day)
    assert "Leave this volunteer day" in html


def test_a_visitor_who_posts_to_join_is_sent_to_log_in(client, day):
    response = client.post(reverse("events:join", kwargs={"pk": day.pk}))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


def test_coming_back_from_log_in_asks_for_one_tap_and_never_joins_on_a_get(client, day, volunteer):
    client.force_login(volunteer)
    html = client.get(detail_url(day) + "?join=1").content.decode()
    assert "You are signed in. Tap Join to take your place." in html
    assert not services.signed_up(volunteer, day)


def test_a_full_day_shows_it_and_refuses(client, org, volunteer, second_volunteer):
    day = make_day(org, capacity=1)
    services.join(second_volunteer, day)
    client.force_login(volunteer)
    html = client.get(detail_url(day)).content.decode()
    assert "This volunteer day is full." in html and "Join this volunteer day" not in html
    html = client.post(reverse("events:join", kwargs={"pk": day.pk}), follow=True).content.decode()
    assert "This volunteer day is full." in html
    assert not services.signed_up(volunteer, day)


def test_leaving_removes_the_sign_up(client, day, volunteer):
    services.join(volunteer, day)
    client.force_login(volunteer)
    client.post(reverse("events:leave", kwargs={"pk": day.pk}))
    assert not services.signed_up(volunteer, day)


def test_join_and_leave_need_post(client, day):
    assert client.get(reverse("events:join", kwargs={"pk": day.pk})).status_code == 405
    assert client.get(reverse("events:leave", kwargs={"pk": day.pk})).status_code == 405


def test_a_cancelled_day_stays_visible_with_the_reason_for_the_change(client, org, volunteer):
    day = make_day(org, status="cancelled")
    client.force_login(volunteer)
    html = client.get(detail_url(day)).content.decode()
    assert "This volunteer day was cancelled." in html and "Join this volunteer day" not in html
    assert "application/ld+json" not in html


def test_days_of_an_unapproved_organization_are_hidden_from_everyone_but_its_team(
    client, pending_org, volunteer
):
    day = make_day(pending_org)
    assert client.get(detail_url(day)).status_code == 404
    client.force_login(volunteer)
    assert client.get(detail_url(day)).status_code == 404
    assert client.get(reverse("events:ics", kwargs={"pk": day.pk})).status_code == 404
    client.force_login(pending_org.memberships.first().user)
    assert client.get(detail_url(day)).status_code == 200


def test_the_day_carries_job_posting_markup(client, org):
    day = make_day(org, title="Beach </script><b>clean-up", description="Bring gloves & a hat.")
    html = client.get(detail_url(day)).content.decode()
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    assert "</script" not in block and "<b>" not in block
    data = json.loads(block)
    assert data["@type"] == "JobPosting" and data["employmentType"] == "VOLUNTEER"
    assert data["title"] == day.title and data["hiringOrganization"]["name"] == "City Shelter"
    assert data["jobLocation"]["geo"]["latitude"] == 30.2672
    assert data["jobLocation"]["address"]["streetAddress"] == "1 Main Street"
    assert data["validThrough"].endswith("+03:00") or data["validThrough"].endswith("+02:00")


def test_the_team_sees_a_link_to_manage_the_day(client, day, owner, volunteer):
    client.force_login(volunteer)
    assert "Manage this volunteer day" not in client.get(detail_url(day)).content.decode()
    client.force_login(owner)
    assert "Manage this volunteer day" in client.get(detail_url(day)).content.decode()


def test_the_calendar_shows_a_month_and_signed_in_people_get_mine(client, org, volunteer):
    mine = make_day(org, title="Mine day", starts_at=FAR)
    make_day(org, title="Other day", starts_at=FAR + timedelta(days=1))
    services.join(volunteer, mine)
    html = client.get("/en/calendar/?month=2035-05").content.decode()
    assert "Mine day" in html and "Other day" in html and "May 2035" in html
    assert 'href="?month=2035-06"' in html and ">Mine<" not in html
    client.force_login(volunteer)
    html = client.get("/en/calendar/?month=2035-05&mine=1").content.decode()
    assert "Mine day" in html and "Other day" not in html
    assert 'aria-current="true">Mine<' in html


def test_the_calendar_has_a_next_step_when_a_month_is_empty(client, db):
    html = client.get("/en/calendar/?month=2035-05").content.decode()
    assert "No volunteer days are listed this month" in html and 'href="/en/opportunities/"' in html


@pytest.mark.parametrize("junk", ["", "x", "2035-13", "99999-01", "1990-05", "2035-05-01"])
def test_a_bad_month_falls_back_to_the_current_one(client, db, junk):
    assert client.get("/en/calendar/", {"month": junk}).status_code == 200


def test_anonymous_mine_is_ignored(client, org, day):
    html = client.get("/en/calendar/?mine=1").content.decode()
    assert ">Mine<" not in html


@pytest.mark.parametrize("code", ["he", "ar"])
def test_day_pages_lay_out_right_to_left(client, org, day, code):
    for path in (
        f"/{code}/opportunities/{day.pk}/",
        f"/{code}/calendar/",
        f"/{code}/opportunities/",
    ):
        assert f'<html lang="{code}" dir="rtl">' in client.get(path).content.decode()


def test_the_calendar_is_in_the_visitor_navigation(client, db):
    assert 'href="/en/calendar/"' in client.get("/en/").content.decode()
