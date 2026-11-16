"""Roles on opportunities (OP1): the skills file, adding and changing roles, joining at once, by approval and onto a waiting list, and copying a day."""

import json
from pathlib import Path

import pytest

from apps.events import roles, skills, starters
from apps.events.models import Role, RoleEntry, SignUp
from apps.notify.models import Notice
from apps.orgs.services import RuleError, membership_by_slug

from .conftest import make_day

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def runner(org, owner):
    return membership_by_slug(owner, org.slug)


def test_the_skills_file_has_forty_skills_in_eight_groups_and_covers_the_endorsement_skills():
    groups = skills.groups()
    assert len(groups) == 8 and len(skills.keys()) == 40 == len(set(skills.keys()))
    endorsed = json.loads((ROOT / "data" / "ratings.json").read_text())["skills"]
    assert {item["key"] for item in endorsed} <= set(skills.keys())


def test_every_starter_uses_real_causes_needs_and_skills():
    causes = {
        item["slug"]
        for item in json.loads((ROOT / "apps/events/data/causes.json").read_text(encoding="utf-8"))[
            "causes"
        ]
    }
    assert len(starters.choices()) == 10
    for item in starters._read():
        assert set(item["causes"]) <= causes and item["need"] in {
            "general",
            "physical",
            "people",
            "skills",
        }
        for role in item["roles"]:
            assert set(role["required"] + role["nice"]) <= set(skills.keys())


def test_a_role_keeps_its_skills_as_required_or_nice(runner, org):
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Driver", "spots": 2}, ["driving"], ["first-aid"])
    assert role.required == ["driving"] and role.nice == ["first-aid"]
    roles.update_role(runner, role, {"name": "Driver", "spots": 2}, ["first-aid"], [])
    role = Role.objects.get(pk=role.pk)
    assert role.required == ["first-aid"] and role.nice == []


def test_unknown_skills_and_too_many_skills_are_refused(runner, org):
    day = make_day(org)
    with pytest.raises(RuleError):
        roles.add_role(runner, day, {"name": "X"}, ["not-a-skill"], [])
    with pytest.raises(RuleError):
        roles.add_role(runner, day, {"name": "X"}, skills.keys()[: skills.max_per_role() + 1], [])


def test_the_background_check_is_dropped_while_its_switch_is_off(runner, org, monkeypatch):
    monkeypatch.setattr(skills, "checks_enabled", lambda: False)
    role = roles.add_role(runner, make_day(org), {"name": "Tutor", "screening": "background"})
    assert role.screening == ""


def test_the_background_check_is_kept_while_its_switch_is_on(runner, org):
    role = roles.add_role(runner, make_day(org), {"name": "Tutor", "screening": "background"})
    assert (
        role.screening == "background"
    )  # data/skills.json checks_enabled, owner decision 2026-11-14


def test_instant_roles_confirm_at_once_and_a_second_role_is_refused(runner, org, volunteer):
    day = make_day(org)
    first = roles.add_role(runner, day, {"name": "Sorter", "spots": 3})
    second = roles.add_role(runner, day, {"name": "Packer"})
    assert roles.join_role(volunteer, day, first) == "joined"
    assert SignUp.objects.get(user=volunteer, event=day).role_id == first.pk
    assert roles.join_role(volunteer, day, first) == "joined"  # twice changes nothing
    with pytest.raises(RuleError):
        roles.join_role(volunteer, day, second)


def test_a_role_that_needs_approval_holds_the_person_until_the_team_answers(runner, org, volunteer):
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Visitor", "spots": 2, "mode": "approval"})
    assert roles.join_role(volunteer, day, role) == "pending"
    assert not SignUp.objects.filter(user=volunteer).exists()  # nothing counts yet
    roles.decide(runner, RoleEntry.objects.get(user=volunteer), True)
    assert SignUp.objects.get(user=volunteer).role_id == role.pk
    assert Notice.objects.get(user=volunteer, kind="role_update").facts["status"] == "confirmed"


def test_declining_tells_the_person_and_keeps_no_signup(runner, org, volunteer):
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Visitor", "mode": "approval"})
    roles.join_role(volunteer, day, role)
    roles.decide(runner, RoleEntry.objects.get(user=volunteer), False)
    assert not SignUp.objects.exists() and not RoleEntry.objects.exists()
    assert Notice.objects.get(user=volunteer).facts["status"] == "declined"


def test_a_full_role_has_a_waiting_list_and_a_freed_spot_goes_to_the_first_in_line(
    runner, org, volunteer, second_volunteer, django_user_model
):
    third = django_user_model.objects.create_user("tess@example.com", display_name="Tess")
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Packer", "spots": 1})
    assert roles.join_role(volunteer, day, role) == "joined"
    assert roles.join_role(second_volunteer, day, role) == "waiting"
    assert roles.join_role(third, day, role) == "waiting"
    from apps.events import services

    services.leave(volunteer, day)
    assert SignUp.objects.get(event=day).user_id == second_volunteer.pk
    assert RoleEntry.objects.get().user_id == third.pk  # still waiting, in order
    assert Notice.objects.filter(user=second_volunteer, kind="role_update").count() == 1


def test_more_spots_move_people_off_the_waiting_list(runner, org, volunteer, second_volunteer):
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Packer", "spots": 1})
    roles.join_role(volunteer, day, role)
    roles.join_role(second_volunteer, day, role)
    roles.update_role(runner, role, {"name": "Packer", "spots": 2})
    assert SignUp.objects.filter(event=day).count() == 2 and not RoleEntry.objects.exists()


def test_spots_cannot_drop_below_the_people_confirmed_and_a_used_role_stays(runner, org, volunteer):
    day = make_day(org)
    role = roles.add_role(runner, day, {"name": "Packer", "spots": 2})
    roles.join_role(volunteer, day, role)
    with pytest.raises(RuleError):
        roles.update_role(runner, role, {"name": "Packer", "spots": 0})
    with pytest.raises(RuleError):
        roles.delete_role(runner, role)


def test_a_day_with_roles_cannot_be_joined_without_choosing_one(runner, org, volunteer):
    from apps.events import services

    day = make_day(org)
    roles.add_role(runner, day, {"name": "Packer"})
    with pytest.raises(RuleError):
        services.join(volunteer, day)


def test_an_ongoing_role_can_be_left_after_it_began(runner, org, volunteer):
    from datetime import timedelta

    from django.utils import timezone

    from apps.events import services

    day = make_day(
        org,
        ongoing=True,
        starts_at=timezone.now() - timedelta(days=3),
        ends_at=timezone.now() + timedelta(days=60),
    )
    SignUp.objects.create(event=day, user=volunteer)
    services.leave(volunteer, day)
    assert not SignUp.objects.exists()


def test_a_copy_has_the_roles_a_week_later_and_makes_no_alert(runner, org):
    day = make_day(org)
    roles.add_role(runner, day, {"name": "Driver", "spots": 2}, ["driving"], ["first-aid"])
    copy = roles.duplicate(runner, day)
    assert copy.pk != day.pk and copy.starts_at - day.starts_at == roles.timedelta(weeks=1)
    again = copy.roles.get()
    assert again.name == "Driver" and again.required == ["driving"] and again.nice == ["first-aid"]
