"""Shared fixtures for organization tests: synthetic people at example.com and organizations in each state."""

import pytest
from django.urls import reverse
from django.utils import translation

from apps.orgs import services
from apps.orgs.models import Membership

DETAILS = {
    "kind": "nonprofit",
    "name": "City Shelter",
    "summary": "Beds and meals",
    "description": "We run a shelter.",
    "country": "US",
    "city": "Austin",
    "website": "",
}


def make_user(django_user_model, name):
    return django_user_model.objects.create_user(f"{name}@example.com", display_name=name.title())


@pytest.fixture(autouse=True)
def english():
    """A page request leaves its language active; reverse() must start from English in every test."""
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def owner(db, django_user_model):
    return make_user(django_user_model, "olive")


@pytest.fixture
def admin_user(db, django_user_model):
    return make_user(django_user_model, "adam")


@pytest.fixture
def coordinator(db, django_user_model):
    return make_user(django_user_model, "cora")


@pytest.fixture
def staff_user(db, django_user_model):
    return make_user(django_user_model, "sam")


@pytest.fixture
def stranger(db, django_user_model):
    return make_user(django_user_model, "stan")


@pytest.fixture
def org(owner, admin_user, coordinator, staff_user):
    """An approved nonprofit with one person in every role."""
    org = services.register(owner, DETAILS)
    for user, role in ((admin_user, "admin"), (coordinator, "coordinator"), (staff_user, "staff")):
        Membership.objects.create(org=org, user=user, role=role)
    services.review(org, "approved", None)
    return org


@pytest.fixture
def other_org(stranger):
    """Someone else's organization, to prove one organization's people cannot touch another's."""
    org = services.register(stranger, {**DETAILS, "name": "Corner Cafe", "kind": "business"})
    services.review(org, "approved", None)
    return org


def url(name, org=None, **kwargs):
    return reverse(f"orgs:{name}", kwargs={"org": org.slug, **kwargs} if org else kwargs)
