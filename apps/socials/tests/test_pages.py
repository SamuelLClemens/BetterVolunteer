"""The team's page for socials (SO3): who may open it, what the business sees (counts only, hidden under 10, no names or emails), what the nonprofit decides, and the link on the organization page."""

from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from apps.socials import config
from apps.socials.models import Social

from .conftest import go, manage_url, propose, was_there

pytestmark = pytest.mark.django_db


def guests(social, day, how_many, django_user_model):
    for number in range(how_many):
        user = django_user_model.objects.create_user(
            f"guest{number}@example.com", display_name=f"Guest Person {number}"
        )
        go(day, user, social, "going")


def test_a_visitor_is_sent_to_log_in(client, socials_on, pledged):
    response = client.get(manage_url(pledged))
    assert response.status_code == 302 and "login" in response["Location"]


def test_a_member_of_another_organization_gets_a_404(client, socials_on, pledged, stranger):
    client.force_login(stranger)
    assert client.get(manage_url(pledged)).status_code == 404


def test_the_owner_opens_the_business_page(client, social, shop_owner, pledged):
    client.force_login(shop_owner)
    response = client.get(manage_url(pledged))
    assert response.status_code == 200
    assert (
        "Corner Shop reading corner" not in response.content.decode()
    )  # the place is shown to the people of the day only


def test_a_business_without_the_pledge_is_told_why(client, socials_on, shop, shop_owner):
    client.force_login(shop_owner)
    assert "Only a business with the pledge" in client.get(manage_url(shop)).content.decode()


def test_the_business_creates_a_social_from_the_page(client, socials_on, pledged, shop_owner, day):
    client.force_login(shop_owner)
    start = (day.ends_at + timedelta(hours=40)).astimezone(ZoneInfo(day.timezone))
    response = client.post(
        manage_url(pledged),
        {
            "action": "create",
            "day": day.pk,
            "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
            "place": "Corner Shop reading corner",
            "capacity": "12",
        },
    )
    assert response.status_code == 302
    made = Social.objects.get()
    assert made.state == "proposed" and made.capacity == 12 and made.org == pledged


def test_a_bad_social_saves_nothing(client, socials_on, pledged, shop_owner, day):
    client.force_login(shop_owner)
    client.post(
        manage_url(pledged),
        {"action": "create", "day": day.pk, "starts_at": "x", "place": "a", "capacity": "2"},
    )
    assert not Social.objects.exists()


def test_the_business_sees_fewer_than_10_under_the_floor(
    client, social, shop_owner, pledged, day, django_user_model
):
    guests(social, day, 9, django_user_model)
    client.force_login(shop_owner)
    body = client.get(manage_url(pledged)).content.decode()
    assert "People coming: Fewer than 10" in body
    assert "Guest Person" not in body and "guest0@example.com" not in body


def test_the_business_sees_the_number_from_10_but_never_a_name(
    client, social, shop_owner, pledged, day, django_user_model
):
    guests(social, day, 10, django_user_model)
    client.force_login(shop_owner)
    body = client.get(manage_url(pledged)).content.decode()
    assert "People coming: 10" in body and "People coming: Fewer than 10" not in body
    assert "Guest Person" not in body and "guest3@example.com" not in body


def test_the_nonprofit_accepts_from_its_page(
    client, socials_on, pledged, shop_owner, owner, org, day
):
    made = propose(pledged, day, shop_owner, state="proposed")
    client.force_login(owner)
    body = client.get(manage_url(org)).content.decode()
    assert "Corner Shop" in body and "Accept" in body
    client.post(manage_url(org), {"action": "accept", "social": made.pk})
    made.refresh_from_db()
    assert made.state == "accepted" and made.decided_by == owner


def test_the_nonprofit_declines_from_its_page(
    client, socials_on, pledged, shop_owner, owner, org, day
):
    made = propose(pledged, day, shop_owner, state="proposed")
    client.force_login(owner)
    client.post(manage_url(org), {"action": "decline", "social": made.pk})
    made.refresh_from_db()
    assert made.state == "declined"


def test_a_business_cannot_accept_its_own_social(client, socials_on, pledged, shop_owner, day):
    made = propose(pledged, day, shop_owner, state="proposed")
    client.force_login(shop_owner)
    client.post(manage_url(pledged), {"action": "accept", "social": made.pk})
    made.refresh_from_db()
    assert made.state == "proposed"


def test_another_nonprofit_cannot_decide(
    client, socials_on, pledged, shop_owner, other_org, stranger, day
):
    made = propose(pledged, day, shop_owner, state="proposed")
    client.force_login(stranger)
    client.post(manage_url(other_org), {"action": "accept", "social": made.pk})
    made.refresh_from_db()
    assert made.state == "proposed"


def test_the_organization_page_links_to_it_only_while_on(client, pledged, shop_owner, monkeypatch):
    client.force_login(shop_owner)
    address = reverse("orgs:edit", kwargs={"org": pledged.slug})
    assert "manage/socials" not in client.get(address).content.decode()
    monkeypatch.setattr(config, "socials_enabled", lambda: True)
    assert "manage/socials" in client.get(address).content.decode()


def test_the_page_never_carries_a_members_name_or_email(
    client, social, shop_owner, pledged, day, volunteer
):
    was_there(day, volunteer)
    go(day, volunteer, social, "going")
    client.force_login(shop_owner)
    body = client.get(manage_url(pledged)).content.decode()
    assert volunteer.email not in body and volunteer.display_name not in body
