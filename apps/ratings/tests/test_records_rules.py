"""RT1, a nonprofit's side: who may rate or flag, who may be rated or flagged, the marks and reasons, one rating for each nonprofit and volunteer, changes until staff are asked to review, taking a record back, the notice to the volunteer, and nothing while the switch is off or about someone under 18."""

import pytest
from django.utils import timezone

from apps.events.models import SignUp
from apps.events.tests.conftest import make_day
from apps.hours.tests.conftest import member_of
from apps.notify.kinds import RECORD_ABOUT_YOU
from apps.notify.models import Notice
from apps.orgs.models import Membership
from apps.orgs.services import RuleError
from apps.quests import minors
from apps.ratings import config, recording
from apps.ratings.models import VolunteerRecord

from .conftest import GOOD, make_record

pytestmark = pytest.mark.django_db


def test_a_coordinator_rates_a_volunteer_who_has_verified_hours(
    rt_on, served, org, coordinator, volunteer
):
    record = recording.rate(member_of(org, coordinator), volunteer, GOOD)
    assert (record.kind, record.org, record.volunteer) == ("rating", org, volunteer)
    assert (record.author, record.author_role, record.scores) == (coordinator, "coordinator", GOOD)
    assert str(record.overall) == "4.5"  # (5 + 4 + 5 + 4 + 5 + 4) / 6


@pytest.mark.parametrize(
    ("marks", "overall"),
    [
        ([5, 5, 4, 5, 5, 5, 5, 4, 5], "4.8"),  # 43 / 9 = 4.78
        ([5, 4, 4, 4, 4, 4], "4.2"),  # 25 / 6 = 4.17
        ([1, 1, 1, 1, 1, 2], "1.2"),  # 7 / 6 = 1.17
        ([3] * 10, "3.0"),
    ],
)
def test_the_overall_is_the_mean_of_the_marks_to_one_decimal(marks, overall):
    keys = config.category_keys()
    record = VolunteerRecord(kind="rating", scores=dict(zip(keys, marks, strict=False)))
    assert str(record.overall) == overall


def test_a_flag_has_no_overall():
    assert VolunteerRecord(kind="flag", reason="lateness").overall is None


def test_a_rating_needs_verified_hours_but_a_flag_needs_only_a_place_on_the_volunteer_list(
    rt_on, org, coordinator, volunteer
):
    mine = member_of(org, coordinator)
    with pytest.raises(RuleError):
        recording.rate(mine, volunteer, GOOD)  # no hours
    with pytest.raises(RuleError):
        recording.flag(mine, volunteer, "no_show")  # not on the list at all
    day = make_day(org)
    SignUp.objects.create(event=day, user=volunteer)
    with pytest.raises(RuleError):
        recording.rate(mine, volunteer, GOOD)  # a sign-up is not an hour
    assert recording.flag(mine, volunteer, "no_show").reason == "no_show"


def test_a_sign_up_for_a_cancelled_day_does_not_put_anyone_on_the_list(
    rt_on, org, coordinator, volunteer
):
    SignUp.objects.create(event=make_day(org, status="cancelled"), user=volunteer)
    with pytest.raises(RuleError):
        recording.flag(member_of(org, coordinator), volunteer, "no_show")


def test_only_owners_admins_and_coordinators_of_an_approved_nonprofit_record(
    rt_on, served, org, owner, admin_user, coordinator, staff_user, volunteer, pending_org
):
    for person, reason in ((owner, "lateness"), (admin_user, "no_show"), (coordinator, "courtesy")):
        assert recording.flag(member_of(org, person), volunteer, reason).author == person
    with pytest.raises(RuleError, match="Only owners, admins and coordinators"):
        recording.flag(member_of(org, staff_user), volunteer, "left_early")
    waiting_owner = Membership.objects.get(org=pending_org, role="owner")
    with pytest.raises(RuleError, match="approved nonprofit"):
        recording.flag(waiting_owner, volunteer, "left_early")


def test_nobody_rates_or_flags_themselves(rt_on, org, coordinator):
    with pytest.raises(RuleError, match="yourself"):
        recording.flag(member_of(org, coordinator), coordinator, "lateness")


def test_nothing_is_recorded_about_a_minor(rt_on, served, org, coordinator, volunteer, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == volunteer.pk)
    mine = member_of(org, coordinator)
    with pytest.raises(RuleError, match="Nothing can be recorded"):
        recording.rate(mine, volunteer, GOOD)
    with pytest.raises(RuleError, match="Nothing can be recorded"):
        recording.flag(mine, volunteer, "lateness")
    assert not VolunteerRecord.objects.exists()


@pytest.mark.parametrize(
    "scores",
    [
        {key: 5 for key in list(GOOD)[:5]},  # five are fewer than the least a rating needs
        {**GOOD, "reliability": 6},
        {**GOOD, "reliability": 0},
        {**GOOD, "reliability": "five"},
        {**GOOD, "charm": 5},  # not a category
    ],
)
def test_a_rating_needs_enough_categories_and_marks_from_1_to_5(
    rt_on, served, org, coordinator, volunteer, scores
):
    with pytest.raises(RuleError):
        recording.rate(member_of(org, coordinator), volunteer, scores)
    assert not VolunteerRecord.objects.exists()


def test_a_blank_mark_means_not_applicable_and_the_marks_keep_the_files_order(
    rt_on, served, org, coordinator, volunteer
):
    marks = {**GOOD, "safety": "", "initiative": None, "respect": "3"}
    record = recording.rate(member_of(org, coordinator), volunteer, marks)
    expected = [key for key in config.category_keys() if key in GOOD or key == "respect"]
    assert list(record.scores) == expected and record.scores["respect"] == 3


def test_one_rating_for_each_nonprofit_and_volunteer_and_a_change_is_marked_and_told(
    rt_on, served, org, owner, coordinator, volunteer
):
    first = recording.rate(member_of(org, coordinator), volunteer, GOOD)
    assert first.edited_at is None
    again = recording.rate(member_of(org, owner), volunteer, {**GOOD, "teamwork": 2})
    assert (again.pk, again.scores["teamwork"]) == (first.pk, 2) and again.edited_at is not None
    assert VolunteerRecord.objects.filter(kind="rating").count() == 1
    told = Notice.objects.filter(user=volunteer, kind=RECORD_ABOUT_YOU)
    assert told.count() == 2  # posted, then changed
    recording.rate(member_of(org, owner), volunteer, {**GOOD, "teamwork": 2})  # nothing changed
    assert told.count() == 2


def test_a_flag_takes_one_reason_from_the_list_and_a_second_live_flag_with_it_is_refused(
    rt_on, served, org, coordinator, volunteer
):
    mine = member_of(org, coordinator)
    assert recording.flag(mine, volunteer, "lateness").kind == "flag"
    with pytest.raises(RuleError, match="already has a red flag"):
        recording.flag(mine, volunteer, "lateness")
    with pytest.raises(RuleError, match="Choose a reason"):
        recording.flag(mine, volunteer, "dislikes my hat")
    assert recording.flag(mine, volunteer, "no_show").reason == "no_show"


def test_a_flag_changes_until_staff_are_asked_to_review_it_and_can_always_be_taken_back(
    rt_on, served, org, coordinator, volunteer
):
    mine = member_of(org, coordinator)
    record = recording.flag(mine, volunteer, "lateness")
    changed = recording.change_flag(mine, record, "no_show")
    assert (changed.reason, changed.created_at) == ("no_show", record.created_at)
    assert changed.edited_at is not None
    other = recording.flag(mine, volunteer, "left_early")
    with pytest.raises(RuleError, match="already has a red flag"):
        recording.change_flag(mine, other, "no_show")
    VolunteerRecord.objects.filter(pk=record.pk).update(appealed_at=timezone.now())
    with pytest.raises(RuleError, match="asked staff"):
        recording.change_flag(mine, record, "courtesy")
    recording.withdraw(mine, record)  # still allowed
    assert not VolunteerRecord.objects.filter(pk=record.pk).exists()


def test_only_the_author_an_owner_or_an_admin_change_or_take_back_a_record(
    rt_on, served, org, owner, admin_user, coordinator, volunteer, django_user_model
):
    carl = django_user_model.objects.create_user("carl@example.com", display_name="Carl")
    Membership.objects.create(org=org, user=carl, role="coordinator")
    record = make_record(org, volunteer, coordinator)
    with pytest.raises(RuleError, match="Only the person who wrote this"):
        recording.change_flag(member_of(org, carl), record, "no_show")
    with pytest.raises(RuleError, match="Only the person who wrote this"):
        recording.withdraw(member_of(org, carl), record)
    assert recording.change_flag(member_of(org, admin_user), record, "no_show").reason == "no_show"
    recording.withdraw(member_of(org, owner), record)
    assert not VolunteerRecord.objects.exists()


def test_every_write_refuses_while_the_switch_is_off(served, org, coordinator, volunteer):
    mine = member_of(org, coordinator)
    with pytest.raises(RuleError, match="switched off"):
        recording.rate(mine, volunteer, GOOD)
    with pytest.raises(RuleError, match="switched off"):
        recording.flag(mine, volunteer, "lateness")
    record = make_record(org, volunteer, coordinator)
    with pytest.raises(RuleError, match="switched off"):
        recording.withdraw(mine, record)
    assert VolunteerRecord.objects.count() == 1
    assert not Notice.objects.filter(kind=RECORD_ABOUT_YOU).exists()


def test_a_record_holds_no_free_text_from_the_nonprofit():
    """The only words on a record are a reason's key, the volunteer's answer and staff's reason: no note field exists."""
    words = {
        field.name
        for field in VolunteerRecord._meta.get_fields()
        if not field.is_relation and field.get_internal_type() in ("CharField", "TextField")
    }
    assert words == {"author_role", "kind", "reason", "reply", "decision", "decision_note"}


def test_nobody_changes_or_takes_back_a_record_about_themselves(
    rt_on, org, owner, admin_user, coordinator
):
    about_adam = make_record(org, admin_user, coordinator)  # Adam volunteers here, and is an admin
    mine = member_of(org, admin_user)
    with pytest.raises(RuleError, match="yourself"):
        recording.change_flag(mine, about_adam, "no_show")
    with pytest.raises(RuleError, match="about yourself"):
        recording.withdraw(mine, about_adam)
    recording.withdraw(member_of(org, owner), about_adam)  # another owner or admin may
    assert not VolunteerRecord.objects.exists()


def test_changing_a_flag_that_was_taken_back_meanwhile_gives_a_message(
    rt_on, served, org, coordinator, volunteer
):
    mine = member_of(org, coordinator)
    record = recording.flag(mine, volunteer, "lateness")
    stale = VolunteerRecord.objects.get(pk=record.pk)
    record.delete()
    with pytest.raises(RuleError, match="no longer exists"):
        recording.change_flag(mine, stale, "no_show")
