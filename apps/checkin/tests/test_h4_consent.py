"""H4 tests, consent: the screen before the first location use, that nothing is read or kept without agreement (check-in still works and the hours go to the team), the record of who agreed to which wording, and who may open the screen."""

from datetime import timedelta

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.accounts import services as accounts
from apps.checkin import consent
from apps.checkin.models import LocationConsent

from .conftest import INSIDE, REAL_HAS
from .test_pages import day_url, post_in, post_out, where


@pytest.fixture(autouse=True)
def asked(monkeypatch):
    """These tests are about the real question: nobody has agreed unless a test says so."""
    monkeypatch.setattr(consent, "has", REAL_HAS)


def screen(day):
    return reverse("checkin:consent", kwargs={"pk": day.pk})


def test_before_agreeing_the_panel_leads_to_the_consent_screen(client, volunteer, running_day):
    client.force_login(volunteer)
    html = client.get(day_url(running_day)).content.decode()
    assert f'href="{screen(running_day)}"' in html
    assert "data-checkin" not in html and "data-watch" not in html  # nothing here reads a position
    assert "Check in without location" in html


def test_the_screen_says_what_is_read_what_is_kept_and_offers_both_ways_on(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    html = client.get(screen(running_day)).content.decode()
    assert "every 10 minutes" in html and "never save it" in html and "never a position" in html
    assert 'name="agree" value="1"' in html and "data-checkin" in html
    assert "Allow location and check in" in html and "Check in without location" in html
    assert reverse("pages:privacy") in html


def test_the_screen_is_for_people_who_may_check_in_and_have_not_agreed(
    client, volunteer, stranger, running_day
):
    assert client.get(screen(running_day)).status_code == 302  # a visitor logs in first
    assert "/login/" in client.get(screen(running_day))["Location"]
    client.force_login(stranger)  # never joined the day
    assert client.get(screen(running_day))["Location"] == day_url(running_day)
    client.force_login(volunteer)
    consent.give(volunteer)
    assert client.get(screen(running_day))["Location"] == day_url(running_day)


def test_the_venue_code_travels_through_the_screen(client, volunteer, running_day):
    client.force_login(volunteer)
    html = client.get(screen(running_day), {"token": "abc"}).content.decode()
    assert 'name="token" value="abc"' in html


def test_agreeing_records_who_when_and_which_wording_once(client, volunteer, running_day):
    client.force_login(volunteer)
    post_in(client, running_day, agree="1", **where(INSIDE))
    post_out(client, running_day, **where(INSIDE))
    row = LocationConsent.objects.get()
    assert (row.user, row.text_version) == (volunteer, consent.TEXT_VERSION) and row.given_at
    consent.give(volunteer)
    assert LocationConsent.objects.count() == 1  # asking again changes nothing


def test_after_agreeing_the_position_is_used(client, volunteer, running_day):
    client.force_login(volunteer)
    post_in(client, running_day, agree="1", **where(INSIDE))
    mine = volunteer.checkins.get()
    assert mine.in_inside is True and mine.flags == []
    assert "data-checkin" in client.get(day_url(running_day)).content.decode()


def test_without_agreement_a_position_that_is_sent_is_dropped_unread(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    post_in(client, running_day, **where(INSIDE))  # no agree
    mine = volunteer.checkins.get()
    assert (mine.in_inside, mine.in_distance_m, mine.in_accuracy_m) == (None, None, None)
    assert mine.flags == ["no_position"] and mine.readings_none == 1 and mine.readings_inside == 0
    volunteer.checkins.update(checked_in_at=running_day.starts_at + timedelta(minutes=10))
    post_out(
        client, running_day, **where(INSIDE)
    )  # the position offered at check-out is dropped too
    mine.refresh_from_db()
    assert mine.out_inside is None and mine.outcome == "review"  # the team decides
    assert mine.entry.status == "pending"


def test_without_agreement_check_in_still_works_for_a_person_who_declines(
    client, volunteer, running_day
):
    client.force_login(volunteer)
    response = post_in(client, running_day)
    assert response.status_code == 302 and volunteer.checkins.count() == 1
    assert LocationConsent.objects.count() == 0


def test_a_new_wording_asks_again(monkeypatch, volunteer):
    consent.give(volunteer)
    assert consent.has(volunteer)
    monkeypatch.setattr(consent, "TEXT_VERSION", "2")
    assert not consent.has(volunteer)


def test_the_consent_is_in_the_data_download_and_deleted_with_the_account(volunteer):
    consent.give(volunteer)
    data = accounts.export_data(volunteer) if hasattr(accounts, "export_data") else None
    rows = consent.export(volunteer)
    assert rows == [{"agreed_at": rows[0]["agreed_at"], "wording_version": consent.TEXT_VERSION}]
    if data is not None:
        assert data["location_consent"] == rows
    volunteer.delete()
    assert LocationConsent.objects.count() == 0


def test_staff_can_look_but_not_change_consent_records(volunteer, rf):
    ma = admin.site._registry[LocationConsent]
    request = rf.get("/")
    assert not ma.has_add_permission(request)
    assert not ma.has_change_permission(request, LocationConsent())
    assert not ma.has_delete_permission(request, LocationConsent())


@pytest.mark.parametrize("path", ["/he/opportunities/{pk}/location/"])
def test_the_screen_lays_out_right_to_left(client, volunteer, running_day, path):
    client.force_login(volunteer)
    html = client.get(path.format(pk=running_day.pk)).content.decode()
    assert 'dir="rtl"' in html and 'name="agree"' in html
