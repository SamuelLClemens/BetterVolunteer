"""Shared fixtures for the SO2 tests: each switch set on its own with the data file untouched, the clock of the crews tests (pinned at midday, and also moving the clock the day model imported by name), the people of the event tests with two more, a day that is running, and helpers that check people in and out and put them in People you may have met."""

import pytest

from apps.audience.tests.conftest import connect  # noqa: F401  (two members connected, written straight to the table)
from apps.belonging import config
from apps.checkin.tests.conftest import (  # noqa: F401  (the helpers and the consent fixture of the check-in tests)
    INSIDE,
    OUTSIDE,
    agreed,
    arrive,
    leave,
    running_day_for,
)
from apps.crews.tests.conftest import (  # noqa: F401  (the clock fixture of the crews tests, built on at_midday)
    NOW,
    Clock,
    clock,
)
from apps.events.models import SignUp
from apps.events.tests.conftest import (  # noqa: F401  (fixtures shared with the day tests)
    admin_user,
    coordinator,
    english,
    make_day,
    make_user,
    org,
    other_org,
    owner,
    pending_org,
    second_volunteer,
    staff_user,
    stranger,
    volunteer,
)
from apps.hours.tests.conftest import at_midday  # noqa: F401  (the clock fixture needs it by name)
from apps.social import services as social


def _on(monkeypatch, *names):
    for name in names:
        monkeypatch.setattr(config, name, lambda: True)


@pytest.fixture
def recaps_on(monkeypatch):
    _on(monkeypatch, "recaps_enabled")


@pytest.fixture
def kudos_on(monkeypatch):
    _on(monkeypatch, "kudos_enabled")


@pytest.fixture
def chat_on(monkeypatch):
    _on(monkeypatch, "chat_enabled")


@pytest.fixture
def follows_on(monkeypatch):
    _on(monkeypatch, "follows_enabled")


@pytest.fixture
def going_on(monkeypatch):
    _on(monkeypatch, "going_enabled")


@pytest.fixture
def calm_on(monkeypatch):
    _on(monkeypatch, "calm_enabled")


@pytest.fixture
def all_on(recaps_on, kudos_on, chat_on, follows_on, going_on, calm_on):
    """Every switch on."""


@pytest.fixture
def third(db, django_user_model):
    return make_user(django_user_model, "xena")


@pytest.fixture
def fourth(db, django_user_model):
    return make_user(django_user_model, "yara")


@pytest.fixture
def day(org, clock, volunteer):  # noqa: F811  (the imported fixtures are the arguments)
    """A three-hour day that began two hours before the pinned clock, with Vera signed up."""
    return running_day_for(org, volunteer, title="Pantry shift")


def join_day(day, *users):
    for user in users:
        SignUp.objects.get_or_create(event=day, user=user)


def finish(user, day):
    """Check `user` in and out cleanly: a verified entry, and (with recaps on) a recap, made at the pinned clock's time."""
    join_day(day, user)
    arrive(user, day)
    return leave(user, day)


def findable(*users):
    """Put people in People you may have met."""
    for user in users:
        social.set_discoverable(user, True)


def code_of(user):
    return social.preference_for(user).code


def minor(monkeypatch, *users):
    """These people are under 18: the one check says so (through the module, as every part of the slice calls it)."""
    from apps.quests import minors  # noqa: PLC0415

    young = {user.pk for user in users}
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk in young)
