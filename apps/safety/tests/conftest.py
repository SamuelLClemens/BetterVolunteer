"""Shared fixtures for report and hide tests: synthetic people at example.com (Olive owns a public profile and an image, Otto and Rita are other members, Sam is staff), a registered visibility rule that says yes, and the helpers that file and read reports."""

import pytest

from apps.media import visibility
from apps.media.tests.conftest import (  # noqa: F401  (fixtures shared with the media tests)
    english,
    other,
    owner,
    settle,
    staff,
    storage,
    stored,
)
from apps.messaging.tests.conftest import ann, bob, on  # noqa: F401  (members and the switch for the E3b tests)
from apps.profiles import services as profiles
from apps.safety import hide


@pytest.fixture
def rita(db, django_user_model):
    return django_user_model.objects.create_user("rita@example.com", display_name="Rita")


@pytest.fixture
def public(request):
    """Olive's profile, made public by her."""
    olive = request.getfixturevalue("owner")
    profiles.set_visibility(olive, "public")
    return profiles.profile_for(olive)


@pytest.fixture
def open_rule():
    """A visibility rule for kind "photo" that lets everyone in, as E1b's rule will for a public profile; removed after the test."""
    before = dict(visibility._rules)
    visibility.register("photo", lambda image, viewer: True)
    yield
    visibility._rules.clear()
    visibility._rules.update(before)


@pytest.fixture
def hide_it(request):
    """`hide_it(item)` hides an item as Sam, with the first reason on the list."""
    sam = request.getfixturevalue("staff")
    return lambda item, reason="offensive", note="": hide.set_hidden(item, True, reason, sam, note)


def report_url(handle):
    return f"/en/u/{handle}/report/"


def image_report_url(key):
    return f"/en/report/image/{key}/"
