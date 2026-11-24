"""Shared fixtures for the benefit engine tests: synthetic people at example.com, an approved business (Corner Shop) run by Bea with Adam as admin, Active members with verified hours, offers made through the inventory rules, and the engine switched on for one test."""

from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.benefits import config, engine, inventory, pool
from apps.benefits.models import Nomination, ReferralPartner
from apps.events.tests.conftest import (  # noqa: F401  (people and a nonprofit shared with the organization tests)
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)
from apps.levels.tests.conftest import give_hours
from apps.orgs.tests.conftest import make_user
from apps.sponsors.tests.conftest import (  # noqa: F401  (Corner Shop and Corner Bakery, approved; New Deli, waiting)
    pending_shop,
    second_shop,
    shop,
    shop_owner,
)

DAY0 = datetime.combine(
    timezone.localdate(), time(0), tzinfo=UTC
)  # today, 00:00 on the site's clock
NOON = DAY0 + timedelta(hours=12)


def days(n, hours=12):
    """`n` days after DAY0 at `hours` o'clock."""
    return DAY0 + timedelta(days=n, hours=hours)


@pytest.fixture
def switch(monkeypatch):
    """Set the engine's settings for one test: `switch(enabled=True, ...)`; the file stays untouched."""
    base = config.settings()

    def set_to(**changes):
        monkeypatch.setattr(config, "settings", lambda: replace(base, **changes))

    return set_to


@pytest.fixture
def engine_on(switch):
    """The engine on, gift cards capped at 100 a year in each currency (the file keeps it off, no cap)."""
    switch(enabled=True, cash_yearly_cap={"USD": Decimal("100"), "ILS": Decimal("400")})


@pytest.fixture
def staff_member(db, django_user_model):
    user = make_user(django_user_model, "stella")
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    return user


@pytest.fixture
def members(db, django_user_model, request):
    """`members(n, hours=8, city="Austin")`: Active members of the United States with verified hours at City Shelter (Austin); 8 hours is level 1 (one claim a month)."""
    made, nonprofit = [], request.getfixturevalue("org")

    def build(n, hours=8, city="Austin", country="US", name="m"):
        people = []
        for _ in range(n):
            user = make_user(django_user_model, f"{name}{len(made) + 1}")
            user.city, user.country = city, country
            user.save(update_fields=["city", "country"])
            if hours:
                give_hours(user, nonprofit, hours)
            made.append(user)
            people.append(user)
        return people

    return build


@pytest.fixture
def make_offer(request, staff_member):
    """`make_offer(**fields)`: an approved offer of Corner Shop. Default: 10 items worth 5.00, started four days ago (every early access window is over), ending in ten days, usable for ten more."""

    corner, boss = request.getfixturevalue("shop"), request.getfixturevalue("shop_owner")

    def build(state="approved", business=None, by=None, **fields):
        values = {
            "kind": "item",
            "title": "Free coffee",
            "terms": "One per visit. Made-up terms.",
            "units": 10,
            "value_per_unit": Decimal("5.00"),
            "starts_at": DAY0 - timedelta(days=4),
            "ends_at": DAY0 + timedelta(days=10),
            "use_by": DAY0 + timedelta(days=20),
        }
        values.update(fields)
        offer = inventory.create(by or boss, business or corner, **values)
        if state != "draft":
            inventory.submit(by or boss, offer)
        if state == "approved":
            inventory.approve(staff_member, offer)
        offer.refresh_from_db()
        return offer

    return build


@pytest.fixture
def pool_on(switch):
    """The engine and the Community Pool on, gift cards capped (the file keeps both off)."""
    switch(
        enabled=True,
        pool_enabled=True,
        cash_yearly_cap={"USD": Decimal("100"), "ILS": Decimal("400")},
    )


@pytest.fixture
def partner(org):  # noqa: F811  (the fixture argument names the imported fixture)
    """City Shelter, an approved nonprofit, made a referral partner by staff."""
    return ReferralPartner.objects.create(org=org)


def released(offer, when=NOON):
    """Release the offer's share for the day of `when` and read it again."""
    engine.release(offer, when)
    offer.refresh_from_db()
    return offer


def donated_unit(donor, offer, when=NOON):
    """The donor holds a unit of the offer and donates it to the Community Pool; returns the donor's row."""
    hold, why = engine.reserve(donor, offer, when)
    assert hold is not None, why
    assert pool.donate(donor, hold, when, actor=donor) == (True, "")
    hold.refresh_from_db()
    return hold


def nominate(member, nonprofit, when=NOON, days=183):
    """A nomination the member accepted, ending `days` after `when`."""
    return Nomination.objects.create(
        member=member, partner=nonprofit, state="active", expires_at=when + timedelta(days=days)
    )
