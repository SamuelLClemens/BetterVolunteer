"""Endorsement rules: coordinators endorse volunteers with verified hours, nothing is public until the volunteer accepts, an edit asks again, and the volunteer can change their mind."""

import pytest

from apps.orgs.services import RuleError
from apps.ratings import config, endorse
from apps.ratings.models import Endorsement

from .conftest import member_of, verified


def give(org, coordinator, volunteer, skills=("reliable",), text=""):
    return endorse.endorse(member_of(org, coordinator), volunteer, list(skills), text)


def test_an_endorsement_is_public_only_after_the_volunteer_accepts_it(
    org, volunteer, served, coordinator
):
    endorsement = give(org, coordinator, volunteer, ("reliable", "teamwork"), "A rock.")
    assert endorsement.status == "pending"
    assert endorse.public_view(volunteer) is None
    assert [e.pk for e in endorse.of_volunteer(volunteer)["waiting"]] == [endorsement.pk]

    endorse.answer(endorsement, True, endorse.version_of(endorsement))
    view = endorse.public_view(volunteer)
    assert view["skills"] == [("Reliable", 1), ("Teamwork", 1)]
    assert view["recommendations"] == [{"text": "A rock.", "name": "Cora", "role": "Coordinator"}]

    endorse.answer(endorsement, False)  # the volunteer changes their mind
    assert endorse.public_view(volunteer) is None
    assert [e.pk for e in endorse.of_volunteer(volunteer)["hidden"]] == [endorsement.pk]


def test_a_changed_endorsement_waits_for_the_volunteer_again(org, volunteer, served, coordinator):
    endorsement = give(org, coordinator, volunteer, ("reliable",))
    endorse.answer(endorsement, True, endorse.version_of(endorsement))
    same = give(org, coordinator, volunteer, ("reliable",))
    assert same.status == "accepted"  # nothing changed, so nothing to ask
    changed = give(org, coordinator, volunteer, ("reliable",), "Now with words")
    assert changed.pk == endorsement.pk and changed.status == "pending"
    assert endorse.public_view(volunteer) is None


def test_words_changed_while_the_volunteer_reads_are_never_accepted_unseen(
    org, volunteer, served, coordinator
):
    endorsement = give(org, coordinator, volunteer, ("reliable",), "Good")
    seen = endorse.version_of(endorsement)
    give(org, coordinator, volunteer, ("reliable",), "Something else entirely")
    with pytest.raises(RuleError):
        endorse.answer(endorsement, True, seen)
    endorsement.refresh_from_db()
    assert endorsement.status == "pending"
    endorse.answer(endorsement, False)  # hiding needs no version
    endorsement.refresh_from_db()
    assert endorsement.status == "declined"


def test_a_declined_endorsement_cannot_be_sent_again_by_the_endorser(
    org, volunteer, served, coordinator
):
    endorsement = give(org, coordinator, volunteer)
    endorse.answer(endorsement, False)
    with pytest.raises(RuleError):
        give(org, coordinator, volunteer, ("teamwork",))


def test_staff_may_not_endorse(org, volunteer, served, staff_user):
    with pytest.raises(RuleError):
        endorse.endorse(member_of(org, staff_user), volunteer, ["reliable"])


def test_the_rules_for_who_can_be_endorsed_and_for_what(
    org, volunteer, served, coordinator, admin_user, second_volunteer
):
    with pytest.raises(RuleError):  # no verified hours here
        give(org, coordinator, second_volunteer)
    verified(coordinator, org, admin_user)  # even with verified hours of their own, not oneself
    with pytest.raises(RuleError):
        endorse.endorse(member_of(org, coordinator), coordinator, ["reliable"])
    with pytest.raises(RuleError):  # a skill that is not in the list
        give(org, coordinator, volunteer, ("juggling",))
    with pytest.raises(RuleError):  # too many
        give(org, coordinator, volunteer, config.skill_keys()[: config.max_skills() + 1])
    with pytest.raises(RuleError):  # nothing to say
        give(org, coordinator, volunteer, (), "  ")
    assert not Endorsement.objects.exists()


def test_a_recommendation_alone_is_enough(org, volunteer, served, coordinator):
    assert give(org, coordinator, volunteer, (), "Always on time.").skills == []


def test_skills_count_across_endorsers(org, volunteer, served, coordinator, admin_user):
    verified(volunteer, org, admin_user, minutes=30)
    for person in (coordinator, admin_user):
        mine = member_of(org, person)
        done = endorse.endorse(mine, volunteer, ["reliable"])
        endorse.answer(done, True, endorse.version_of(done))
    assert endorse.public_view(volunteer)["skills"] == [("Reliable", 2)]


def test_the_endorser_can_take_it_back_and_the_list_of_volunteers_shows_who_is_new(
    org, volunteer, served, coordinator
):
    give(org, coordinator, volunteer)
    mine = member_of(org, coordinator)
    assert list(endorse.given_by(mine)) == [volunteer.pk]
    assert [person.pk for person in endorse.volunteers_of(org)] == [volunteer.pk]
    assert endorse.withdraw(mine, volunteer) is True
    assert endorse.withdraw(mine, volunteer) is False
    assert endorse.given_by(mine) == {}


def test_the_volunteer_is_told_in_the_app_and_not_by_email(org, volunteer, served, coordinator):
    from apps.notify.models import Notice  # noqa: PLC0415

    give(org, coordinator, volunteer, ("reliable",))
    notice = Notice.objects.get(user=volunteer, kind="endorsement_offered")
    assert notice.email == "none" and notice.facts == {"org": org.name}
    give(org, coordinator, volunteer, ("reliable",))  # nothing changed: no second notice
    assert Notice.objects.filter(kind="endorsement_offered").count() == 1
    give(org, coordinator, volunteer, ("reliable",), "New words")  # a change asks again
    assert Notice.objects.filter(kind="endorsement_offered").count() == 2
