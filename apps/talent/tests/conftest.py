"""Shared fixtures for talent search's tests: an approved nonprofit (City Shelter) and an approved business (Corner Cafe) with their teams, a member in Boston with a proved email, the two switches set one test at a time, and opting a member in. Synthetic people at example.com only."""

import pytest
from allauth.account.models import EmailAddress

from apps.orgs.models import Membership
from apps.orgs.tests.conftest import (  # noqa: F401  (the organizations and people shared with the organization tests)
    admin_user,
    coordinator,
    english,
    make_user,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)
from apps.professional.tests.conftest import endorsement, verified_day  # noqa: F401
from apps.talent import choices, config


@pytest.fixture
def switches(monkeypatch):
    """Set the DRAFT values of data/talent.json for one test: switches(employer_search_enabled=True). Both switches stay off unless named."""

    def setter(**changes):
        off = {"employer_search_enabled": False, "nonprofit_search_enabled": False}
        monkeypatch.setattr(config, "_data", lambda: {**config.DEFAULTS, **off, **changes})

    setter()
    return setter


@pytest.fixture
def both_on(switches):
    switches(employer_search_enabled=True, nonprofit_search_enabled=True)


def proved(user):
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user


@pytest.fixture
def member(db, django_user_model):
    user = make_user(django_user_model, "mia")
    user.country, user.city = "US", "Boston"
    user.save(update_fields=["country", "city"])
    return user


@pytest.fixture
def employer(other_org, stranger):  # noqa: F811  (the shared fixtures above)
    """The owner of an approved business (Corner Cafe), with a proved email."""
    return proved(stranger)


@pytest.fixture
def recruiter(org, coordinator):  # noqa: F811  (the shared fixtures above)
    """A coordinator of an approved nonprofit (City Shelter), with a proved email."""
    return proved(coordinator)


@pytest.fixture
def cafe_staff(other_org, django_user_model):  # noqa: F811  (the shared fixtures above)
    user = proved(make_user(django_user_model, "cal"))
    Membership.objects.create(org=other_org, user=user, role="staff")
    return user


def opt_in(user, *, work=False, nonprofits=False, parts=(), area=False, name=False):
    """Store a member's choices as the page would (the switches must be on for the flag to stick)."""
    return choices.save(
        user,
        work=work,
        nonprofits=nonprofits,
        employer_parts=list(parts),
        nonprofit_parts=list(parts),
        share_area=area,
        show_name=name,
    )


@pytest.fixture
def messaging_on(monkeypatch):
    """Messaging's own switch on (it is off in data/messaging.json); talent messages keep its rules."""
    from dataclasses import replace

    from apps.messaging import config as messaging_config

    real = messaging_config.settings()
    monkeypatch.setattr(messaging_config, "settings", lambda: replace(real, enabled=True))
