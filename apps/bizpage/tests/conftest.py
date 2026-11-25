"""Shared fixtures for the business page tests: Corner Shop approved (Bea owns it, Adam is its admin, Sam is on its staff) and pledged, the switches set for one test, a synthetic picture to upload, and members who used the discount."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.utils.text import slugify

from apps.benefits.tests.conftest import (  # noqa: F401  (an approved offer of Corner Shop, members and the engine for the growth numbers)
    engine_on,
    make_offer,
    members,
    staff_member,
    switch,
)
from apps.bizpage import config
from apps.orgs import services as orgs
from apps.orgs.tests.test_enrich_parts import picture
from apps.rewards import pledges
from apps.rewards.models import Pledge, Redemption
from apps.rewards.tests.conftest import (  # noqa: F401  (fixtures shared with the rewards and sponsors tests)
    PIN,
    admin_user,
    coordinator,
    english,
    org,
    owner,
    pending_shop,
    pledged,
    shop,
    shop_owner,
    staff_user,
    stranger,
)
from apps.sponsors.tests.conftest import BUSINESS, second_shop  # noqa: F401

SWITCHES = {
    "images_enabled": True,
    "contact_enabled": True,
    "directory_enabled": True,
    "tiers_enabled": True,
    "sticker_enabled": True,
}


@pytest.fixture
def page_switch(monkeypatch):
    """Set the switches for one test: `page_switch(images_enabled=True, ...)`; the file stays untouched."""
    base = config.settings()

    def set_to(**changes):
        monkeypatch.setattr(config, "settings", lambda: replace(base, **changes))

    return set_to


@pytest.fixture
def all_on(page_switch):
    page_switch(**SWITCHES)


@pytest.fixture
def upload():
    """`upload(size)`: a synthetic JPEG as an uploaded file."""
    return lambda size=(800, 800): SimpleUploadedFile(
        "p.jpg", picture(size), content_type="image/jpeg"
    )


@pytest.fixture
def served(django_capture_on_commit_callbacks):
    """`with served():` runs what a real commit runs afterwards (a removed picture's file is deleted then)."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


def age(business, days):
    """Make the business's pledge `days` old."""
    Pledge.objects.filter(org=business).update(accepted_at=timezone.now() - timedelta(days=days))


@pytest.fixture
def used_by(django_user_model):
    """`used_by(business, people, uses=1, anonymous=0)`: that many different members used the discount, each `uses` times, plus uses by deleted accounts."""

    def make(business, people, uses=1, anonymous=0):
        pledge = Pledge.objects.get(org=business)
        start = django_user_model.objects.count()
        for i in range(people):
            who = django_user_model.objects.create_user(
                f"member{start + i}@example.com", display_name=f"Member {start + i}"
            )
            for seq in range(uses):
                Redemption.objects.create(
                    pledge=pledge, user=who, token_issued=seq + 1, discount_percent=5
                )
        for seq in range(anonymous):
            Redemption.objects.create(
                pledge=pledge, user=None, token_issued=9000 + seq, discount_percent=5
            )

    return make


@pytest.fixture
def make_business(django_user_model):
    """`make_business(name, city="Brooklyn, NY", country="US", pledge=True, approved=True)`: a business with an owner of its own."""

    def build(name, city="Brooklyn, NY", country="US", pledge=True, approved=True):
        boss = django_user_model.objects.create_user(
            f"{slugify(name)}@example.com", display_name=name
        )
        business = orgs.register(boss, {**BUSINESS, "name": name, "city": city, "country": country})
        if approved:
            orgs.review(business, "approved", None)
        if pledge:
            pledges.take(
                boss, business, category="grocery", address=f"1 Main Street, {city}", **PIN
            )
        return business

    return build
