"""What a crew keeps private (slice SO1): the invitation page names no member, pages that carry a secret are never cached or indexed, secrets stay out of the admin and the data export, and an account that is deleted takes its crew places and held places with it."""

import json

import pytest
from django.contrib import admin
from django.test import Client
from django.urls import reverse

from apps.accounts import services as accounts
from apps.crews import buddy, rules, signup
from apps.crews.models import Crew, CrewMember, Hold
from apps.events import services as events

pytestmark = pytest.mark.django_db


def test_the_invitation_page_shows_only_the_crew_name_and_its_size(client, crew, outsider):
    client.force_login(outsider)
    body = client.get(reverse("crews:join", kwargs={"token": crew.invite_token})).content.decode()
    assert "Saturday pals" in body and "3 of 12" in body
    assert "Vera" not in body and "Walt" not in body and "Xena" not in body


def test_pages_that_carry_a_secret_are_never_cached_or_indexed(
    client, crew, both_on, day, volunteer, outsider
):
    events.join(volunteer, day) if not events.signed_up(volunteer, day) else None
    hold = buddy.share(volunteer, day)
    asks = [
        (volunteer, reverse("crews:page", kwargs={"pk": crew.pk})),
        (outsider, reverse("crews:join", kwargs={"token": crew.invite_token})),
        (outsider, reverse("crews:buddy_claim", kwargs={"token": hold.token})),
        (None, reverse("crews:buddy_claim", kwargs={"token": hold.token})),
        (None, reverse("crews:buddy_claim", kwargs={"token": "nonsense"})),
    ]
    for person, url in asks:
        visitor = Client()
        if person is not None:
            visitor.force_login(person)
        response = visitor.get(url)
        assert response["X-Robots-Tag"] == "noindex", url
        assert "no-store" in response["Cache-Control"], url


def test_the_data_export_lists_crews_and_places_without_any_secret(
    crew, both_on, day, volunteer, outsider
):
    signup.sign_up(volunteer, crew, day)
    hold = buddy.share(volunteer, day)
    data = accounts._exporters["crews"](volunteer)
    assert [row["name"] for row in data["crews"]] == ["Saturday pals"]
    assert {row["kind"] for row in data["held_places"]} == {"crew", "buddy"}
    text = json.dumps(data)
    assert crew.invite_token not in text and hold.token not in text
    assert accounts._exporters["crews"](outsider) is None


def test_the_admin_never_shows_a_secret():
    assert "invite_token" in admin.site._registry[Crew].exclude
    assert "token" in admin.site._registry[Hold].exclude


def test_deleting_an_account_takes_its_places_and_holds_with_it(
    crew, both_on, day, volunteer, second_volunteer
):
    signup.sign_up(volunteer, crew, day)
    assert Hold.objects.filter(kind="crew", state="held").count() == 2  # Walt's and Xena's
    second_volunteer.delete()
    assert crew.members.count() == 2
    assert Hold.objects.filter(kind="crew", state="held").count() == 1  # only Xena's is left
    volunteer.delete()  # the starter: the crew goes on and its leadership passes
    crew.refresh_from_db()
    assert crew.created_by is None and rules.leader_of(crew) is not None
    assert CrewMember.objects.filter(crew=crew).count() == 1
