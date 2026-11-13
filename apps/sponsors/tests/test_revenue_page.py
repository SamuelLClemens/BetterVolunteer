"""The revenue pages (S1): slots on the landing page, the calendar list and nonprofit pages, nothing at all while OFF, no script or tracking in the markup, the ad-free page 404 while OFF, and the Hebrew page."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import causes
from apps.sponsors import config
from apps.sponsors.config import Switches
from apps.sponsors.models import AdFreeMembership, Sponsor, SponsorDay

from .test_revenue import make_sponsor

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def ads_on(monkeypatch):
    monkeypatch.setattr(config, "switches", lambda: Switches(ads_enabled=True, adfree_enabled=True))


def test_nothing_is_shown_while_the_switches_are_off(client):
    make_sponsor(headline="Hidden sponsor")
    response = client.get("/en/")
    assert response.status_code == 200
    assert b"Hidden sponsor" not in response.content
    assert b"sponsor-slot" not in response.content
    assert Sponsor.objects.count() == 1 and SponsorDay.objects.count() == 0


def test_the_ad_free_page_is_a_404_while_off(client, django_user_model):
    member = django_user_model.objects.create_user("off@example.com")
    client.force_login(member)
    assert client.get("/en/ad-free/").status_code == 404


def test_the_landing_page_shows_one_labelled_sponsor_and_counts_the_draw(client, ads_on):
    make_sponsor(headline="Thanks from Corner Shop")
    response = client.get("/en/")
    html = response.content.decode()
    assert "Sponsored" in html
    assert 'rel="sponsored noopener nofollow"' in html
    assert "https://shop.example.com/" in html
    assert SponsorDay.objects.get(placement="home").shown == 1
    client.get("/en/")
    assert SponsorDay.objects.get(placement="home").shown == 2


def test_the_markup_has_no_script_inline_style_or_tracking(client, ads_on):
    make_sponsor()
    html = client.get("/en/").content.decode()
    slot = html[html.index('class="sponsor-slot"') : html.index("</aside>")]
    assert "<script" not in slot and "style=" not in slot
    assert "utm_" not in slot and "?" not in slot.split('href="')[1].split('"')[0]
    assert "bv_" not in client.get("/en/").cookies


def test_the_calendar_list_shows_a_sponsor_in_the_visitors_market(client, ads_on):
    make_sponsor(headline="US calendar sponsor")
    make_sponsor(headline="Israel only", market="IL")
    response = client.get(reverse("events:calendar") + "?view=list")
    assert response.status_code == 200
    assert b"US calendar sponsor" in response.content
    assert b"Israel only" not in response.content


def test_a_member_with_the_ad_free_membership_sees_no_slot(client, ads_on, django_user_model):
    make_sponsor(headline="Gone for members")
    member = django_user_model.objects.create_user("free@example.com")
    AdFreeMembership.objects.create(user=member)
    client.force_login(member)
    assert b"Gone for members" not in client.get("/en/").content


def test_the_ad_free_page_says_the_fee_is_not_set_and_offers_no_payment(
    client, ads_on, django_user_model
):
    member = django_user_model.objects.create_user("page@example.com")
    client.force_login(member)
    response = client.get("/en/ad-free/")
    assert response.status_code == 200
    assert b"The fee is not set yet" in response.content
    assert b"continue-to-payment" not in response.content.lower()
    assert b"Continue to payment" not in response.content


def test_the_ad_free_page_needs_a_sign_in(client, ads_on):
    response = client.get("/en/ad-free/")
    assert response.status_code == 302


def test_a_nonprofit_slot_uses_the_causes_on_the_page(client, ads_on, org):
    slug = causes.choices()[0][0]
    org.causes.create(cause=slug)
    make_sponsor(headline="Cause sponsor", causes=slug)
    response = client.get(reverse("orgs:page", kwargs={"org": org.slug}))
    assert response.status_code == 200
    assert b"Cause sponsor" in response.content


def test_the_slot_follows_the_chosen_market_on_the_hebrew_page(client, ads_on):
    make_sponsor(headline="Israel page sponsor", market="IL")
    client.cookies["bv_market"] = "IL"
    response = client.get("/he/")
    assert response.status_code == 200
    assert b"Israel page sponsor" in response.content
