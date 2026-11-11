"""Fixtures for near-me tests: approved nonprofits in made-up cities of both countries, and the switch turned on."""

import pytest
from django.utils import translation

from apps.nearme import config
from apps.orgs import services
from apps.orgs.models import Membership


@pytest.fixture(autouse=True)
def english():
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def on(monkeypatch):
    """The switch ON (the file ships OFF until the owner flips it)."""
    monkeypatch.setattr(config, "settings", lambda: config.Settings(enabled=True))


@pytest.fixture
def owner(db, django_user_model):
    return django_user_model.objects.create_user("olive@example.com", display_name="Olive")


def make_org(owner, name, city, country="US", status="approved", kind="nonprofit"):
    org = services.register(
        owner,
        {
            "kind": kind,
            "name": name,
            "summary": "",
            "description": "",
            "country": country,
            "city": city,
            "website": "",
        },
    )
    if status != "pending":
        services.review(org, status, None)
    return org


@pytest.fixture
def cities(db, owner, django_user_model):
    """Austin and San Marcos (about 45 km apart) and Dallas (about 290 km) in the United States; Tel Aviv, Haifa and Jerusalem in Israel."""
    other = django_user_model.objects.create_user("omar@example.com", display_name="Omar")
    made = {}
    for key, name, city, country in (
        ("austin", "Austin Pantry", "Austin", "US"),
        ("marcos", "San Marcos Shelter", "San Marcos, TX", "US"),
        ("dallas", "Dallas Library Friends", "Dallas", "US"),
        ("telaviv", "Tel Aviv Kitchen", "Tel Aviv", "IL"),
        ("haifa", "Haifa Animals", "חיפה", "IL"),
    ):
        made[key] = make_org(owner if country == "US" else other, name, city, country)
    return made


def member(org, user, role):
    return Membership.objects.create(org=org, user=user, role=role)
