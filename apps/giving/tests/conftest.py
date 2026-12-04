"""Shared fixtures for the giving pledge tests (BZ4): Corner Shop approved (Bea owns it, Adam is its admin, Sam is on its staff), a staff member, the switch set for one test and a pledge made through the rules."""

from dataclasses import replace

import pytest

from apps.benefits.tests.conftest import (  # noqa: F401  (fixtures shared with the benefit tests)
    engine_on,
    members,
    staff_member,
    switch,
)
from apps.giving import config, services
from apps.sponsors.tests.conftest import (  # noqa: F401  (fixtures shared with the sponsors tests)
    admin_user,
    coordinator,
    english,
    org,
    owner,
    pending_shop,
    second_shop,
    shop,
    shop_owner,
    staff_user,
    stranger,
)


@pytest.fixture
def giving_on(monkeypatch):
    """Switch the feature on for one test (the data file stays untouched); `giving_on(max_units=5)` changes a number too."""
    base = config.settings()

    def set_to(**changes):
        monkeypatch.setattr(
            config,
            "settings",
            lambda: replace(base, pledges_enabled=True, **{"winners_enabled": False, **changes}),
        )  # winners_enabled is ON in the data file (owner, 2026-12-04), so a test starts with it off unless it asks

    set_to()
    return set_to


@pytest.fixture
def make_pledge(shop, shop_owner, giving_on):  # noqa: F811
    """`make_pledge(state="draft", **fields)`: a pledge of Corner Shop; default a free shirt for level 1 and above."""

    def build(state="draft", by=None, business=None, staff=None, **fields):
        values = {
            "kind": "item",
            "title": "A free shirt",
            "terms": "One per member. Made-up terms.",
            "units": 40,
            "audience": "level_up",
            "level": 1,
        }
        values.update(fields)
        pledge = services.create(by or shop_owner, business or shop, **values)
        if state in ("pending", "approved"):
            services.submit(by or shop_owner, pledge)
        if state == "approved":
            services.approve(staff, pledge)
        pledge.refresh_from_db()
        return pledge

    return build
