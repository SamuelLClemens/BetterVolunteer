"""The seed: made-up only, idempotent, deterministic, and it covers what each test person needs; the teen hook is a marked gap, not a faked minor."""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from apps.levels import services as levels
from apps.sandbox import registry, seeding
from apps.sandbox.people import BY_KEY, PEOPLE

pytestmark = pytest.mark.django_db


def counts():
    return {
        m._meta.label: m.objects.count()
        for m in apps.get_models()
        if m._meta.app_label not in {"sessions", "contenttypes", "auth", "admin"}
        and m._meta.app_label != "sandbox"
    }


def test_the_seed_is_idempotent(seeded):
    before = counts()
    seeding.run()
    assert counts() == before


def test_only_made_up_people_exist(seeded):
    emails = list(get_user_model().objects.values_list("email", flat=True))
    assert len(emails) == len(BY_KEY)
    assert all(e.endswith("@example.com") for e in emails)


def test_each_test_person_has_what_they_exercise(seeded):
    from apps.jobs.models import JobOpening
    from apps.orgs.models import Membership
    from apps.rewards.models import Pledge

    user = lambda key: get_user_model().objects.get(email=BY_KEY[key].email)  # noqa: E731
    assert levels.standing(user("seasoned")).level.number >= 15
    assert levels.standing(user("new")).level.number == 0
    assert Membership.objects.filter(user=user("coordinator"), org__kind="nonprofit").exists()
    assert Pledge.objects.filter(org__memberships__user=user("business")).exists()
    assert JobOpening.objects.filter(org__memberships__user=user("lead")).count() == 3
    assert user("staff").is_staff
    assert {"new", "seasoned", "coordinator", "business", "lead", "staff"} <= {
        p.key for p in PEOPLE
    }


def test_the_fresh_volunteer_has_no_record_of_any_kind(seeded):
    """TR2: Finn Fresh is the brand-new member, so the welcome card and the empty lists can be tested in one tap."""
    from apps.events.models import SignUp
    from apps.hours.models import HourEntry

    finn = get_user_model().objects.get(email=BY_KEY["fresh"].email)
    assert (
        not HourEntry.objects.filter(user=finn).exists()
        and not SignUp.objects.filter(user=finn).exists()
    )
    assert levels.standing(finn).level.number == 0


def test_both_countries_are_seeded(seeded):
    from apps.events.models import Event
    from apps.orgs.models import Organization

    assert set(Organization.objects.values_list("country", flat=True)) == {"US", "IL"}
    assert set(Event.objects.values_list("country", flat=True)) == {"US", "IL"}


def test_the_teen_is_a_marked_hook_not_a_faked_minor(seeded):
    assert "teen" in registry.PENDING_PEOPLE and "teen" not in BY_KEY
    assert not get_user_model().objects.filter(email__icontains="teen").exists()


def test_a_later_slice_adds_a_seed_in_one_function(seeded):
    ran = []
    step = registry.Seed("later slice", 99, lambda: ran.append(1))
    registry.SEEDS.append(step)
    try:
        seeding.run()
    finally:
        registry.SEEDS.remove(step)
    assert ran == [1]
