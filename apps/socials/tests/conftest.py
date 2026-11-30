"""Shared fixtures for the socials tests (slice SO3): each switch set on its own with the data file untouched, the pinned clock of the crews tests, a day that ended 27 hours ago at a nonprofit in Austin, a partner business (Corner Shop with a live pledge), an accepted social 20 hours ahead and helpers that put people on the day."""

from datetime import timedelta

import pytest
from django.urls import reverse

from apps.checkin.models import CheckIn
from apps.crews.tests.conftest import (  # noqa: F401  (the clock, the crew and its people)
    NOW,
    Clock,
    clock,
    crew,
    crews_on,
    third,
)
from apps.events.models import SignUp
from apps.events.tests.conftest import (  # noqa: F401  (the people and nonprofits of the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    org,
    other_org,
    owner,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.hours.tests.conftest import at_midday  # noqa: F401  (the clock fixture needs it by name)
from apps.rewards.tests.conftest import pledged  # noqa: F401  (Corner Shop with a live pledge)
from apps.socials import config
from apps.socials.models import Social
from apps.sponsors.tests.conftest import shop, shop_owner  # noqa: F401  (the business and its owner)


def _on(monkeypatch, *names):
    for name in names:
        monkeypatch.setattr(config, name, lambda: True)


@pytest.fixture
def socials_on(monkeypatch):
    _on(monkeypatch, "socials_enabled")


@pytest.fixture
def alcohol_on(monkeypatch):
    _on(monkeypatch, "alcohol_enabled")


@pytest.fixture
def sponsored_on(monkeypatch):
    _on(monkeypatch, "sponsored_enabled")


@pytest.fixture
def day(org, clock):  # noqa: F811  (the imported fixtures are the arguments)
    """A day that ended 27 hours ago (three hours long) at the nonprofit in Austin."""
    start = clock.now - timedelta(hours=30)
    return make_day(
        org, starts_at=start, ends_at=start + timedelta(hours=3), title="Evening coat sort"
    )


@pytest.fixture
def future_day(org, clock):  # noqa: F811
    """A day that starts in two days, for a business that plans ahead."""
    return make_day(org, starts_at=clock.now + timedelta(days=2), title="Garden morning")


def propose(business, event, boss, **fields):
    """A social written straight to the table (the rules are tested in test_hosting)."""
    data = {
        "event": event,
        "org": business,
        "created_by": boss,
        "starts_at": NOW + timedelta(hours=20),
        "place": "Corner Shop reading corner",
        "capacity": 10,
        "state": "accepted",
    }
    return Social.objects.create(**{**data, **fields})


@pytest.fixture
def social(socials_on, pledged, shop_owner, day):  # noqa: F811
    """Corner Shop's accepted social after the day, 20 hours ahead, room for 10."""
    return propose(pledged, day, shop_owner)


def was_there(day, *users):
    for user in users:
        SignUp.objects.get_or_create(event=day, user=user)


def checked_in(day, user, outcome="verified"):
    CheckIn.objects.create(
        user=user,
        event=day,
        checked_in_at=day.starts_at,
        checked_out_at=day.ends_at,
        in_method="qr",
        out_method="qr",
        outcome=outcome,
    )


def go(day, user, social, answer):
    from apps.socials.models import Reply

    Reply.objects.update_or_create(social=social, user=user, defaults={"answer": answer})


def minor(monkeypatch, *users):
    """These people are under 18: the one check says so (through the module, as every part of the slice calls it)."""
    from apps.quests import minors  # noqa: PLC0415

    young = {user.pk for user in users}
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk in young)


def manage_url(business):
    return reverse("socials:manage", kwargs={"org": business.slug})
