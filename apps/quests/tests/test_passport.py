"""GM1 cause passport: one stamp per cause from verified days, hours logged by hand carry no cause, Explorer at five causes."""

from apps.events import causes as cause_list
from apps.quests import days, passport

from .conftest import ago, day_of, hour

SLUGS = [slug for slug, _label in cause_list.choices()]


def stamps_of(user):
    return passport.build(days.verified_days(days.rows(user), with_causes=True))


def test_the_passport_lists_every_cause_and_a_new_member_has_no_stamp(volunteer):
    book = stamps_of(volunteer)
    assert book.total == len(SLUGS) == 13
    assert (book.earned, book.explorer, book.to_explorer) == (0, False, 5)


def test_a_verified_day_stamps_each_cause_of_that_day(volunteer, org):
    hour(volunteer, org, ago(3), event=day_of(org, "food", "health"))
    book = stamps_of(volunteer)
    stamped = {stamp.slug: stamp for stamp in book.stamps if stamp.earned}
    assert set(stamped) == {"food", "health"}
    assert stamped["food"].first_on == ago(3) and stamped["food"].days == 1


def test_a_second_day_of_a_cause_adds_to_its_stamp_not_a_new_one(volunteer, org):
    hour(volunteer, org, ago(9), event=day_of(org, "food"))
    hour(volunteer, org, ago(2), event=day_of(org, "food"))
    stamp = next(s for s in stamps_of(volunteer).stamps if s.slug == "food")
    assert (stamp.days, stamp.first_on) == (2, ago(9))
    assert stamps_of(volunteer).earned == 1


def test_hours_logged_by_hand_carry_no_cause_and_earn_no_stamp(volunteer, org):
    hour(volunteer, org, ago(3))
    assert stamps_of(volunteer).earned == 0


def test_explorer_comes_at_five_causes(volunteer, org):
    for index, slug in enumerate(SLUGS[:4]):
        hour(volunteer, org, ago(index + 1), event=day_of(org, slug))
    four = stamps_of(volunteer)
    assert (four.earned, four.explorer, four.to_explorer) == (4, False, 1)
    hour(volunteer, org, ago(20), event=day_of(org, SLUGS[4]))
    five = stamps_of(volunteer)
    assert (five.earned, five.explorer, five.to_explorer) == (5, True, 0)


def test_stamps_follow_the_members_own_verified_days_only(volunteer, second_volunteer, org):
    hour(second_volunteer, org, ago(1), event=day_of(org, "food"))
    assert stamps_of(volunteer).earned == 0


def test_followed_causes_are_marked_on_the_stamps():
    built = passport.build((), followed=("arts",))
    assert [s.slug for s in built.stamps if s.followed] == ["arts"]
