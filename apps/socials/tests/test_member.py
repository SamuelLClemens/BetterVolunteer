"""Who sees a social (SO3): only a signed-in adult who was on the day, only once accepted, only before it starts, only while its business is a partner, never after "Not for me", and nowhere but the day and the recap."""

import pytest
from django.urls import reverse

from apps.rewards import pledges
from apps.socials import member

from .conftest import checked_in, go, minor, propose, was_there

pytestmark = pytest.mark.django_db


def test_a_signed_up_member_sees_it(social, day, volunteer):
    was_there(day, volunteer)
    assert member.for_event(volunteer, day) == [social]


def test_a_checked_in_member_sees_it(social, day, volunteer):
    checked_in(day, volunteer)
    assert member.for_event(volunteer, day) == [social]


def test_a_member_who_was_not_on_the_day_sees_nothing(social, day, volunteer):
    assert member.for_event(volunteer, day) == []


def test_a_visitor_sees_nothing(social, day):
    from django.contrib.auth.models import AnonymousUser

    assert member.for_event(AnonymousUser(), day) == []


@pytest.mark.parametrize("state", ["proposed", "declined", "cancelled"])
def test_the_nonprofit_must_accept_first(socials_on, pledged, shop_owner, day, volunteer, state):
    was_there(day, volunteer)
    propose(pledged, day, shop_owner, state=state)
    assert member.for_event(volunteer, day) == []


def test_a_social_that_started_is_gone(social, day, volunteer, clock):
    was_there(day, volunteer)
    clock.advance(hours=21)
    assert member.for_event(volunteer, day) == []


def test_not_for_me_hides_it_for_good(social, day, volunteer, second_volunteer):
    was_there(day, volunteer, second_volunteer)
    go(day, volunteer, social, "no")
    assert member.for_event(volunteer, day) == []
    assert member.visible(volunteer, social.pk) is None
    assert member.for_event(second_volunteer, day) == [social]


def test_an_ended_pledge_hides_it(social, day, volunteer, pledged):
    was_there(day, volunteer)
    pledges.end(pledged.memberships.get(role="owner").user, pledged)
    assert member.for_event(volunteer, day) == []


def test_a_minor_sees_nothing(social, day, volunteer, monkeypatch):
    was_there(day, volunteer)
    minor(monkeypatch, volunteer)
    assert member.for_event(volunteer, day) == []


def test_an_alcohol_social_stays_hidden_while_the_switch_is_off(
    socials_on, pledged, shop_owner, day, volunteer
):
    was_there(day, volunteer)
    propose(pledged, day, shop_owner, alcohol=True)
    assert member.for_event(volunteer, day) == []


def test_an_alcohol_social_shows_to_adults_once_the_switch_is_on(
    socials_on, alcohol_on, pledged, shop_owner, day, volunteer
):
    was_there(day, volunteer)
    made = propose(pledged, day, shop_owner, alcohol=True)
    assert member.for_event(volunteer, day) == [made]


def test_it_shows_on_the_day_page_and_nowhere_else(client, social, day, volunteer, pledged, org):
    was_there(day, volunteer)
    client.force_login(volunteer)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "After the day: a social" in body and "Corner Shop" in body
    elsewhere = [
        reverse("events:list"),
        pledged.get_absolute_url(),
        org.get_absolute_url(),
        "/",
    ]
    for address in elsewhere:
        response = client.get(address, follow=True)
        assert "After the day: a social" not in response.content.decode(), address


def test_a_member_who_was_not_there_sees_no_panel_on_the_day_page(client, social, day, volunteer):
    client.force_login(volunteer)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "After the day: a social" not in body


def test_the_sponsored_line_shows_only_while_its_switch_is_on(
    client, social, sponsored_on, day, volunteer
):
    social.perk = "A free hot drink"
    social.save()
    was_there(day, volunteer)
    client.force_login(volunteer)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "Sponsored" in body and "A free hot drink" in body


def test_the_sponsored_line_is_not_drawn_while_its_switch_is_off(client, social, day, volunteer):
    social.perk = "A free hot drink"
    social.save()
    was_there(day, volunteer)
    client.force_login(volunteer)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "A free hot drink" not in body
