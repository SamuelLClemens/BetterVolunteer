"""RT1, the volunteer's side and staff's: the volunteer answers a record and asks staff to review it once; staff keep it or remove it with a reason the volunteer reads, and a removed record shows to nobody."""

import pytest

from apps.notify.kinds import APPEAL_DECIDED
from apps.notify.models import Notice
from apps.orgs.services import RuleError
from apps.ratings import answering, config, records
from apps.ratings.models import VolunteerRecord

from .conftest import make_record

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_user(
        "sol@example.com", display_name="Sol", is_staff=True, is_superuser=True
    )


@pytest.fixture
def record(rt_on, served, org, coordinator, volunteer):
    return make_record(org, volunteer, coordinator)


def test_the_volunteer_saves_replaces_and_clears_an_answer(record, volunteer):
    answering.reply(volunteer, record, "  The bus changed.  ")
    record.refresh_from_db()
    assert record.reply == "The bus changed." and record.replied_at is not None
    answering.reply(volunteer, record, "A second answer")
    record.refresh_from_db()
    assert record.reply == "A second answer"
    answering.reply(volunteer, record, "   ")
    record.refresh_from_db()
    assert (record.reply, record.replied_at) == ("", None)


def test_an_answer_is_at_most_the_limit(record, volunteer):
    limit = config.reply_max()
    answering.reply(volunteer, record, "x" * limit)
    with pytest.raises(RuleError, match=str(limit)):
        answering.reply(volunteer, record, "x" * (limit + 1))


def test_only_the_volunteer_answers_or_asks_for_a_review(record, coordinator, second_volunteer):
    for person in (coordinator, second_volunteer):
        with pytest.raises(RuleError):
            answering.reply(person, record, "hello")
        with pytest.raises(RuleError):
            answering.appeal(person, record)
    record.refresh_from_db()
    assert record.reply == "" and record.appealed_at is None


def test_a_review_is_asked_for_once(record, volunteer):
    answering.appeal(volunteer, record)
    record.refresh_from_db()
    assert record.appeal_state == "open"
    with pytest.raises(RuleError, match="already asked"):
        answering.appeal(volunteer, record)


def test_staff_keep_a_record_with_a_reason_and_the_volunteer_is_told(
    record, volunteer, staff, coordinator
):
    answering.appeal(volunteer, record)
    answering.decide(staff, record, "upheld", "The coordinator's account is dated and consistent.")
    record.refresh_from_db()
    assert (record.decision, record.decided_by, record.appeal_state) == ("upheld", staff, "upheld")
    assert record.decided_at is not None and record.decision_note.startswith("The coordinator")
    assert Notice.objects.filter(user=volunteer, kind=APPEAL_DECIDED).count() == 1
    assert records.may_read(volunteer, record) and records.may_read(
        coordinator, record
    )  # it stands
    answering.reply(volunteer, record, "I still disagree")  # and the volunteer may still answer
    with pytest.raises(RuleError, match="already asked"):
        answering.appeal(volunteer, record)


def test_staff_remove_a_record_and_it_shows_to_nobody(record, volunteer, staff, coordinator, org):
    answering.appeal(volunteer, record)
    answering.decide(staff, record, "removed", "Not enough to stand.")
    record.refresh_from_db()
    assert not records.may_read(volunteer, record) and not records.may_read(coordinator, record)
    assert records.about(volunteer) == [] and records.of_org(org) == []
    assert [row.pk for row in records.removed_for(volunteer)] == [record.pk]
    with pytest.raises(RuleError):
        answering.reply(volunteer, record, "thanks")


def test_a_decision_needs_a_request_a_reason_a_staff_member_and_the_switch(
    record, volunteer, staff, coordinator, monkeypatch
):
    with pytest.raises(RuleError, match="has not asked"):
        answering.decide(staff, record, "upheld", "x")
    answering.appeal(volunteer, record)
    with pytest.raises(RuleError, match="Only staff"):
        answering.decide(coordinator, record, "upheld", "x")
    with pytest.raises(RuleError, match="Write the reason"):
        answering.decide(staff, record, "upheld", "   ")
    with pytest.raises(RuleError, match="Choose to keep"):
        answering.decide(staff, record, "maybe", "x")
    with pytest.raises(RuleError, match="characters"):
        answering.decide(staff, record, "upheld", "x" * (config.decision_note_max() + 1))
    monkeypatch.setattr(config, "volunteer_ratings_enabled", lambda: False)
    with pytest.raises(RuleError, match="switched off"):
        answering.decide(staff, record, "upheld", "x")
    record.refresh_from_db()
    assert record.decision == ""


def test_a_second_decision_is_refused(record, volunteer, staff):
    answering.appeal(volunteer, record)
    answering.decide(staff, record, "upheld", "Kept.")
    with pytest.raises(RuleError, match="already decided"):
        answering.decide(staff, record, "removed", "Changed my mind.")
    record.refresh_from_db()
    assert record.decision == "upheld"


def test_a_record_that_was_taken_back_meanwhile_gives_a_message_not_an_error(
    record, volunteer, staff
):
    stale = VolunteerRecord.objects.get(pk=record.pk)
    record.delete()
    with pytest.raises(RuleError):
        answering.reply(volunteer, stale, "hello")
    with pytest.raises(RuleError):
        answering.appeal(volunteer, stale)
    with pytest.raises(RuleError, match="no longer exists"):
        answering.decide(staff, stale, "upheld", "x")
