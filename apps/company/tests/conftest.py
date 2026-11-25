"""Shared fixtures for the company volunteering tests (slice BZ2): the shared business (Corner Shop, Bea owns it, Adam is admin, Sam is staff) and nonprofit (City Shelter), the switches set for one test, colleagues on a team and verified hours written straight to the table."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.company import config
from apps.company.models import Employee, WorkDomain
from apps.events.tests.conftest import make_day  # noqa: F401  (a volunteer day for team-day tests)
from apps.hours.models import HourEntry
from apps.rewards.tests.conftest import (  # noqa: F401  (fixtures shared with the rewards and bizpage tests)
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    second_volunteer,
    shop,
    shop_owner,
    staff_user,
    stranger,
    volunteer,
)
from apps.sponsors.tests.conftest import second_shop  # noqa: F401  (a second business of the same owner)

ALL = {
    "join_enabled": True,
    "team_enabled": True,
    "public_enabled": True,
    "team_days_enabled": True,
    "grants_enabled": True,
}


@pytest.fixture
def company_switch(monkeypatch):
    """`company_switch(join_enabled=True, ...)`: set the switches and numbers for one test; the data file stays untouched."""
    base = config.settings()

    def set_to(**changes):
        monkeypatch.setattr(config, "settings", lambda: replace(base, **changes))

    return set_to


@pytest.fixture
def all_on(company_switch):
    company_switch(**ALL)


@pytest.fixture
def domain(shop):  # noqa: F811  (the imported `shop` fixture is the argument)
    """Corner Shop's checked work domain."""
    return WorkDomain.objects.create(business=shop, domain="acme.example.com", checked=True)


def put_hours(user, nonprofit, minutes=120, days_ago=3, event=None, status="verified"):
    """One entry of `user` at `nonprofit`, `days_ago` days back."""
    decided = status in ("verified", "declined")
    return HourEntry.objects.create(
        user=user,
        org=nonprofit,
        event=event,
        worked_on=timezone.localdate() - timedelta(days=days_ago),
        minutes=minutes,
        status=status,
        decided_at=timezone.now() if decided else None,
    )


@pytest.fixture
def colleagues(django_user_model):
    """`colleagues(business, count, counting_days=30)`: that many made-up colleagues on the team; their hours count from `counting_days` days ago, or never when it is None."""
    made = []

    def make(business, count, counting_days=30):
        people = []
        for _i in range(count):
            number = len(made) + 1
            user = django_user_model.objects.create_user(
                f"colleague{number}@example.com", display_name=f"Colleague {number}"
            )
            since = (
                None
                if counting_days is None
                else timezone.localdate() - timedelta(days=counting_days)
            )
            Employee.objects.create(business=business, member=user, counting_since=since)
            made.append(user)
            people.append(user)
        return people

    return make
