"""Revenue rules (S1): the switches are OFF in the file, the sponsor draw (market, dates, placements, causes, one count per day), the ad-free membership, and the payment adapter with a fake provider only."""

import datetime
import json

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from apps.events import causes
from apps.sponsors import adfree, ads, catalog, config, payments
from apps.sponsors.config import Switches
from apps.sponsors.models import (
    AdFreeMembership,
    Payment,
    Sponsor,
    SponsorDay,
)
from apps.sponsors.tests.fakes import FakeProvider

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def make_sponsor(**fields):
    base = {
        "name": "Corner Shop",
        "headline": "Thanks from Corner Shop",
        "line": "10% off for volunteers",
        "url": "https://shop.example.com/",
        "market": "US",
        "causes": "",
        "on_home": True,
        "on_calendar": True,
        "on_nonprofit": True,
        "starts_on": TODAY - datetime.timedelta(days=1),
        "ends_on": TODAY + datetime.timedelta(days=30),
        "active": True,
    }
    return Sponsor.objects.create(**(base | fields))


@pytest.fixture
def ads_on(monkeypatch):
    monkeypatch.setattr(config, "switches", lambda: Switches(ads_enabled=True, adfree_enabled=True))


@pytest.fixture
def fee_set(monkeypatch):
    monkeypatch.setattr(adfree.catalog, "ad_free_fee", lambda: catalog.Price(3, "USD", "month"))


@pytest.fixture
def fake_provider():
    provider = FakeProvider()
    payments._registry.clear()
    payments.register(provider)
    yield provider
    payments._registry.clear()


def request_for(user=None, market="US"):
    request = RequestFactory().get("/en/")
    request.user = user or _anonymous()
    request._bv_market = market
    return request


def _anonymous():
    from django.contrib.auth.models import AnonymousUser

    return AnonymousUser()


def test_both_switches_are_off_in_the_file_and_read_as_off():
    data = json.loads(config.SOURCE.read_text(encoding="utf-8"))
    assert data["ads_enabled"] is False and data["adfree_enabled"] is False
    assert config.switches() == Switches()


def test_no_sponsor_is_drawn_while_ads_are_off(monkeypatch):
    make_sponsor()
    monkeypatch.setattr(config, "switches", lambda: Switches())
    assert ads.visible(request_for(), "home") is None
    assert SponsorDay.objects.count() == 0


def test_a_sponsor_is_drawn_in_its_market_only_and_inside_its_dates(ads_on):
    make_sponsor(name="US shop", headline="US")
    make_sponsor(name="Israel shop", headline="IL", market="IL")
    make_sponsor(name="Later", headline="later", starts_on=TODAY + datetime.timedelta(days=2))
    make_sponsor(name="Ended", headline="ended", ends_on=TODAY - datetime.timedelta(days=1))
    make_sponsor(name="Off", headline="off", active=False)
    assert ads.visible(request_for(market="US"), "home").headline == "US"
    assert ads.visible(request_for(market="IL"), "home").headline == "IL"


def test_a_placement_switched_off_for_a_sponsor_is_not_drawn_there(ads_on):
    make_sponsor(on_calendar=False, on_home=True)
    assert ads.visible(request_for(), "calendar") is None
    assert ads.visible(request_for(), "home") is not None


def test_a_sponsor_with_causes_shows_only_where_one_of_them_is_on_the_page(ads_on):
    slug = causes.choices()[0][0]
    make_sponsor(headline="for a cause", causes=slug)
    assert ads.visible(request_for(), "nonprofit") is None
    assert ads.visible(request_for(), "nonprofit", causes=(slug,)).headline == "for a cause"
    assert ads.visible(request_for(), "nonprofit", causes=("no-such",)) is None


def test_the_least_drawn_sponsor_goes_first_so_slots_rotate(ads_on):
    first = make_sponsor(headline="first")
    make_sponsor(headline="second")
    ads.count(first, "home")
    assert ads.visible(request_for(), "home").headline == "second"


def test_a_count_is_one_row_per_sponsor_placement_and_day(ads_on):
    sponsor = make_sponsor()
    ads.count(sponsor, "home")
    ads.count(sponsor, "home")
    ads.count(sponsor, "calendar")
    rows = {(r.placement, r.shown) for r in SponsorDay.objects.filter(sponsor=sponsor)}
    assert rows == {("home", 2), ("calendar", 1)}
    with pytest.raises(IntegrityError), transaction.atomic():
        SponsorDay.objects.create(sponsor=sponsor, placement="home", day=TODAY)


def test_an_ad_free_member_is_shown_no_sponsor(ads_on, django_user_model):
    make_sponsor()
    member = django_user_model.objects.create_user("ad@example.com")
    AdFreeMembership.objects.create(user=member)
    assert ads.visible(request_for(user=member), "home") is None
    AdFreeMembership.objects.filter(user=member).update(ended_at=timezone.now())
    assert ads.visible(request_for(user=member), "home") is not None


def test_sponsor_admin_refuses_a_plain_link_an_unknown_cause_and_reversed_dates():
    from apps.sponsors.admin import SponsorForm

    base = {
        "name": "Shop",
        "headline": "Hi",
        "line": "",
        "url": "https://shop.example.com/",
        "market": "US",
        "causes": "",
        "on_home": True,
        "on_calendar": False,
        "on_nonprofit": False,
        "starts_on": TODAY,
        "ends_on": TODAY + datetime.timedelta(days=5),
        "active": True,
    }
    assert SponsorForm(data=base).is_valid()
    assert not SponsorForm(data=base | {"url": "http://shop.example.com/"}).is_valid()
    assert not SponsorForm(data=base | {"causes": "no-such-cause"}).is_valid()
    reversed_dates = base | {"ends_on": TODAY - datetime.timedelta(days=1)}
    assert not SponsorForm(data=reversed_dates).is_valid()
    with pytest.raises(ValidationError):
        Sponsor(**(base | {"url": "http://x.example.com/", "ends_on": TODAY})).full_clean()


def test_the_fee_is_none_while_the_price_is_null():
    assert catalog.ad_free_fee() is None
    assert adfree.can_start() is False


def test_a_fee_starts_only_with_a_price_a_provider_and_the_switch(
    ads_on, fee_set, fake_provider, django_user_model
):
    member = django_user_model.objects.create_user("pay@example.com")
    url = adfree.start_fee(member, "https://bettervolunteer.org/en/ad-free/")
    assert url.startswith("https://pay.example.test/checkout/")
    payment = Payment.objects.get(user=member)
    assert (payment.kind, payment.amount, payment.currency, payment.status) == (
        Payment.FEE,
        300,
        "USD",
        Payment.PENDING,
    )
    assert fake_provider.calls[0]["reference"] == payment.reference
    assert fake_provider.calls[0]["amount"] == 300
    adfree.record_paid(payment)
    adfree.record_paid(payment)  # a second confirmation changes nothing
    assert AdFreeMembership.objects.filter(user=member, ended_at__isnull=True).count() == 1
    assert Payment.objects.get(pk=payment.pk).status == Payment.PAID


def test_no_provider_means_no_payment_and_no_row(ads_on, fee_set, django_user_model):
    member = django_user_model.objects.create_user("none@example.com")
    with pytest.raises(adfree.RuleError):
        adfree.start_fee(member, "https://bettervolunteer.org/en/ad-free/")
    assert Payment.objects.count() == 0


def test_a_donation_row_uses_the_same_record_and_never_starts_membership(django_user_model):
    donor = django_user_model.objects.create_user("gift@example.com")
    payment = Payment.objects.create(
        kind=Payment.DONATION,
        user=donor,
        amount=1000,
        currency="USD",
        provider="fake",
        reference="d" * 32,
    )
    adfree.record_paid(payment)
    assert Payment.objects.get(pk=payment.pk).status == Payment.PAID
    assert not AdFreeMembership.objects.filter(user=donor).exists()


def test_the_fake_provider_is_the_only_provider_in_tests():
    payments._registry.clear()
    assert payments.active() is None
