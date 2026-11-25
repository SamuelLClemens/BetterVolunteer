"""Who may do what with a crew (slice SO1): starting one, joining by its link (never past 12 people), leaving, and the leader's powers. A crew is for adults only through the one age hook, which says nobody is a minor today."""

import pytest

from apps.crews import config, holds, rules
from apps.crews.models import Crew, CrewMember
from apps.orgs.services import RuleError
from apps.quests import minors

pytestmark = pytest.mark.django_db


def test_a_new_crew_has_its_starter_as_first_member_and_leader(crews_on, volunteer):
    made = rules.create(volunteer, "  Sunday   crew ")
    assert made.name == "Sunday crew"
    assert [place.user for place in made.members.all()] == [volunteer]
    assert rules.leader_of(made) == volunteer and rules.is_leader(volunteer, made)
    assert len(made.invite_token) >= 30


def test_a_crew_needs_a_name_that_fits(crews_on, volunteer):
    with pytest.raises(RuleError, match="name"):
        rules.create(volunteer, "   ")
    with pytest.raises(RuleError, match="at most 60"):
        rules.create(volunteer, "x" * 61)


def test_one_person_is_in_at_most_five_crews(crews_on, volunteer, monkeypatch):
    monkeypatch.setattr(config, "max_crews", lambda: 2)
    rules.create(volunteer, "One")
    rules.create(volunteer, "Two")
    with pytest.raises(RuleError, match="2 crews already"):
        rules.create(volunteer, "Three")


def test_joining_by_the_link_adds_one_place_and_twice_changes_nothing(crew, outsider):
    rules.join(outsider, crew.invite_token)
    rules.join(outsider, crew.invite_token)
    assert crew.members.count() == 4


def test_a_wrong_or_replaced_link_does_not_work(crew, volunteer, outsider):
    with pytest.raises(RuleError, match="does not work"):
        rules.join(outsider, "nonsense")
    old = crew.invite_token
    rules.replace_link(volunteer, crew)
    crew.refresh_from_db()
    assert crew.invite_token != old
    with pytest.raises(RuleError, match="does not work"):
        rules.join(outsider, old)
    rules.join(outsider, crew.invite_token)


def test_a_crew_never_holds_more_than_twelve(crews_on, volunteer, django_user_model):
    full = rules.create(volunteer, "Big crew")
    for number in range(11):
        user = django_user_model.objects.create_user(f"m{number}@example.com", display_name="M")
        rules.join(user, full.invite_token)
    assert full.members.count() == 12
    late = django_user_model.objects.create_user("late@example.com", display_name="Late")
    with pytest.raises(RuleError, match="12 members"):
        rules.join(late, full.invite_token)
    assert full.members.count() == 12


def test_only_the_leader_replaces_the_link_or_removes_a_member(crew, volunteer, second_volunteer):
    with pytest.raises(RuleError, match="leader"):
        rules.replace_link(second_volunteer, crew)
    with pytest.raises(RuleError, match="leader"):
        rules.remove(second_volunteer, crew, volunteer.pk)
    rules.remove(volunteer, crew, second_volunteer.pk)
    assert not CrewMember.objects.filter(crew=crew, user=second_volunteer).exists()
    with pytest.raises(RuleError, match="Use Leave"):
        rules.remove(volunteer, crew, volunteer.pk)


def test_the_leader_passes_to_the_first_member_when_the_starter_leaves(
    crew, volunteer, second_volunteer
):
    rules.leave(volunteer, crew)
    assert rules.leader_of(crew) == second_volunteer


def test_a_crew_with_nobody_left_is_deleted(crews_on, volunteer):
    alone = rules.create(volunteer, "Just me")
    rules.leave(volunteer, alone)
    assert not Crew.objects.filter(pk=alone.pk).exists()


def test_a_crew_is_found_only_by_its_members(crew, volunteer, outsider):
    assert rules.find_for(volunteer, crew.pk) == crew
    assert rules.find_for(outsider, crew.pk) is None
    assert [made.size for made in rules.mine(volunteer)] == [3]


def test_nobody_may_use_crews_while_the_switch_is_off(volunteer):
    assert not rules.may_use(volunteer)
    with pytest.raises(RuleError, match="switched off"):
        rules.create(volunteer, "Nope")


def test_a_minor_cannot_start_or_join_a_crew(crew, volunteer, outsider, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == outsider.pk)
    assert rules.may_use(volunteer) and not rules.may_use(outsider)
    with pytest.raises(RuleError, match="18"):
        rules.join(outsider, crew.invite_token)
    with pytest.raises(RuleError, match="18"):
        rules.create(outsider, "Teens")


def test_a_held_place_goes_back_when_a_member_is_removed(
    crew, org, clock, volunteer, second_volunteer
):
    from apps.crews import signup
    from apps.crews.tests.conftest import make_day

    day = make_day(org, capacity=5)
    signup.sign_up(volunteer, crew, day)
    rules.remove(volunteer, crew, second_volunteer.pk)
    assert holds.live().filter(event=day).count() == 1
