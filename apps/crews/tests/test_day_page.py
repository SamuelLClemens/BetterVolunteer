"""Crews on a volunteer day's page (slice SO1): signing a crew up, taking or giving back a held place, and holding a place for a friend, all through the real pages."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.crews import buddy, signup
from apps.crews.models import Hold
from apps.events import services as events
from apps.events.models import Role

pytestmark = pytest.mark.django_db


def detail(day):
    return reverse("events:detail", kwargs={"pk": day.pk})


def page(client, day):
    return client.get(detail(day)).content.decode()


def test_nothing_of_crews_is_drawn_while_both_switches_are_off(client, day, volunteer):
    client.force_login(volunteer)
    assert "crew-panel" not in page(client, day) and "crew" not in page(client, day).lower()


def test_the_day_page_loads_the_crews_stylesheet_only_while_a_switch_is_on(client, crews_on, day):
    assert "crews/crews.css" in client.get(detail(day)).content.decode()


def test_a_member_with_a_crew_is_offered_the_sign_up(client, crew, day, volunteer):
    client.force_login(volunteer)
    body = page(client, day)
    assert "Sign up with Saturday pals (3 members)" in body
    assert reverse("crews:sign_up", kwargs={"pk": crew.pk, "event": day.pk}) in body


def test_pressing_the_button_signs_the_crew_up_and_each_member_sees_their_place(
    client, crew, day, volunteer, second_volunteer
):
    client.force_login(volunteer)
    response = client.post(reverse("crews:sign_up", kwargs={"pk": crew.pk, "event": day.pk}))
    assert response.status_code == 302 and response["Location"] == detail(day)
    assert events.signed_up(volunteer, day) and not events.signed_up(second_volunteer, day)
    assert "Your crew is signed up for this day" in page(client, day)
    walt = Client()
    walt.force_login(second_volunteer)
    body = page(walt, day)
    assert "Take my held place" in body and "A place is held for you until" in body
    assert "This volunteer day is full" not in body


def test_taking_and_giving_back_a_held_place(client, crew, day, volunteer, second_volunteer, third):
    signup.sign_up(volunteer, crew, day)
    client.force_login(second_volunteer)
    client.post(reverse("crews:confirm", kwargs={"event": day.pk}))
    assert events.signed_up(second_volunteer, day)
    assert "You are in" in page(client, day) and "Take my held place" not in page(client, day)
    client.force_login(third)
    client.post(reverse("crews:release", kwargs={"event": day.pk}))
    assert Hold.objects.get(user=third).state == "cancelled"
    assert "Take my held place" not in page(client, day)


def test_a_stranger_sees_only_that_places_are_held(client, crew, day, volunteer, outsider):
    signup.sign_up(volunteer, crew, day)
    client.force_login(outsider)
    body = page(client, day)
    assert "2 places on this day are held" in body
    assert "Saturday pals" not in body and "Walt" not in body and "Xena" not in body


def test_a_member_without_a_crew_is_pointed_to_start_one(client, crew, day, outsider, volunteer):
    link = reverse("crews:mine")
    client.force_login(outsider)
    body = page(client, day)
    assert "Volunteer with friends: start a crew" in body and link in body
    assert "Sign up with" not in body  # no crew yet, so no button
    client.force_login(volunteer)  # a member of a crew is not told again
    assert "start a crew" not in page(client, day)


def test_a_day_with_roles_offers_no_crew_or_buddy_buttons(client, crew, day, volunteer, buddy_on):
    Role.objects.create(event=day, name="Sorter", spots=3)
    client.force_login(volunteer)
    body = page(client, day)
    assert "Sign up with" not in body and "Hold a place for a friend" not in body


def test_a_member_holds_a_place_for_a_friend_and_gets_the_three_links(
    client, both_on, day, volunteer
):
    events.join(volunteer, day)
    client.force_login(volunteer)
    assert "Hold a place for a friend" in page(client, day)
    client.post(reverse("crews:buddy_share", kwargs={"event": day.pk}))
    hold = Hold.objects.get(kind="buddy")
    body = page(client, day)
    assert reverse("crews:buddy_claim", kwargs={"token": hold.token}) in body
    assert (
        "https://wa.me/?text=" in body and "sms:?&amp;body=" in body and "mailto:?subject=" in body
    )
    assert "Hold a place for a friend" not in body  # one live share a day


def test_the_friend_opens_the_link_logs_in_and_takes_the_place(
    client, both_on, day, volunteer, second_volunteer
):
    events.join(volunteer, day)
    link = reverse("crews:buddy_claim", kwargs={"token": buddy.share(volunteer, day).token})
    stranger = Client()
    body = stranger.get(link).content.decode()
    assert "Log in to take the place" in body and "Pantry shift" in body and "Vera" not in body
    sent = stranger.post(link)  # a visitor is sent to log in and comes back to this page
    assert sent.status_code == 302 and reverse("accounts:login") in sent["Location"]
    client.force_login(second_volunteer)
    assert "Take the place" in client.get(link).content.decode()
    taken = client.post(link)
    assert taken.status_code == 302 and taken["Location"] == detail(day)
    assert events.signed_up(second_volunteer, day)
    assert "already been taken" in client.get(link).content.decode()


def test_the_sharer_may_give_the_place_back_from_the_day_page(client, both_on, day, volunteer):
    events.join(volunteer, day)
    hold = buddy.share(volunteer, day)
    client.force_login(volunteer)
    client.post(reverse("crews:buddy_cancel", kwargs={"hold": hold.pk}))
    hold.refresh_from_db()
    assert hold.state == "cancelled"
    other = Client()
    other.force_login(volunteer)
    assert other.post(reverse("crews:buddy_cancel", kwargs={"hold": hold.pk})).status_code == 302


def test_only_the_sharer_may_cancel_a_buddy_place(
    client, both_on, day, volunteer, second_volunteer
):
    events.join(volunteer, day)
    hold = buddy.share(volunteer, day)
    client.force_login(second_volunteer)
    assert client.post(reverse("crews:buddy_cancel", kwargs={"hold": hold.pk})).status_code == 404
    hold.refresh_from_db()
    assert hold.state == "held"
