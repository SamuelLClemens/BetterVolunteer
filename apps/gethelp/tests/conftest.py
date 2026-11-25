"""Shared fixtures for the Get help tests (slice NP3): the shared nonprofit (City Shelter in Austin, with an owner, an admin, a coordinator and a staff member), nonprofits in any city, a helper that makes a service, and the switches set for one test while the data file stays untouched."""

from dataclasses import replace

import pytest

from apps.events.tests.conftest import volunteer  # noqa: F401  (a signed-in member)
from apps.gethelp import config
from apps.gethelp.models import HelpService
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import (  # noqa: F401  (fixtures shared with the organization tests)
    DETAILS,
    admin_user,
    coordinator,
    english,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)


@pytest.fixture
def help_switch(monkeypatch):
    """`help_switch(services_enabled=True, ...)`: set switches and numbers for one test; each call adds to the earlier ones."""
    base = config.settings()
    changes = {}

    def set_to(**more):
        changes.update(more)
        monkeypatch.setattr(config, "settings", lambda: replace(base, **changes))

    return set_to


@pytest.fixture
def all_on(help_switch):
    help_switch(services_enabled=True, search_enabled=True)


@pytest.fixture
def nonprofit_in(django_user_model):
    """`nonprofit_in("Name", "Brooklyn, NY", country="US")`: an approved nonprofit in that city with an owner of its own."""
    made = []

    def make(name, city, country="US"):
        number = len(made) + 1
        user = django_user_model.objects.create_user(
            f"np3owner{number}@example.com", display_name=f"Owner {number}"
        )
        found = orgs.register(user, {**DETAILS, "name": name, "city": city, "country": country})
        orgs.review(found, "approved", None)
        made.append(found)
        return found

    return make


def make_service(nonprofit, **changes):
    """One service written straight to the table (the rules have their own tests)."""
    fields = {
        "need": "food",
        "name": "Weekly food pantry",
        "summary": "Groceries and hot meals for neighbours.",
        "phone": "(512) 555-0100",
        **changes,
    }
    return HelpService.objects.create(org=nonprofit, **fields)
