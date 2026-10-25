"""Rewards rules: a new member (all locked), exactly at a threshold, in the middle, at the top, the filters, and that only verified hours count."""

from apps.rewards import catalog, services

from .conftest import give_hours

FIRST = catalog.all_tiers()[0].level.minutes  # 8 verified hours
TOTAL = len(catalog.all_tiers())


def states(minutes):
    return [reward.state for reward in services.rewards_for(minutes)]


def test_a_new_member_has_every_reward_locked_and_the_first_is_next():
    rewards = services.rewards_for(0)
    assert states(0) == ["next"] + ["locked"] * (TOTAL - 1)
    assert rewards[0].minutes_to_go == FIRST and rewards[0].percent == 0


def test_a_minute_short_of_a_threshold_is_still_locked():
    first = services.rewards_for(FIRST - 1)[0]
    assert first.state == "next" and first.minutes_to_go == 1 and first.percent == 99


def test_exactly_at_a_threshold_unlocks_it_and_makes_the_next_one_next():
    rewards = services.rewards_for(FIRST)
    assert rewards[0].state == "unlocked" and rewards[0].minutes_to_go == 0
    assert rewards[1].state == "next" and rewards[1].percent == 0
    assert rewards[1].minutes_to_go == rewards[1].level.minutes - FIRST


def test_a_member_at_level_six_has_three_unlocked_and_level_seven_next():
    rewards = services.rewards_for(80 * 60)  # level 6, Date
    assert [r.level.number for r in rewards if not r.locked] == [1, 3, 5]
    upcoming = next(r for r in rewards if r.state == "next")
    assert upcoming.level.number == 7 and upcoming.minutes_to_go == (105 - 80) * 60
    assert upcoming.percent == 44  # from 60 h (level 5) to 105 h (level 7): 20 of 45 hours
    assert [r.state for r in rewards[3:]] == ["next"] + ["locked"] * (TOTAL - 4)


def test_the_top_level_has_everything_unlocked_and_nothing_next():
    rewards = services.rewards_for(2080 * 60)
    assert all(not r.locked and r.minutes_to_go == 0 for r in rewards)
    assert "next" not in states(2080 * 60)


def test_hours_still_to_go_count_down_to_each_tiers_own_threshold():
    rewards = services.rewards_for(0)
    assert [r.minutes_to_go for r in rewards] == [r.level.minutes for r in rewards]


def test_only_verified_hours_unlock_rewards(volunteer, org):
    give_hours(volunteer, org, 400, status="pending")
    give_hours(volunteer, org, 400, status="declined")
    assert services.overview(volunteer).counts["unlocked"] == 0
    give_hours(volunteer, org, 8)
    assert services.overview(volunteer).counts["unlocked"] == 1


def test_the_filters_split_all_into_unlocked_and_locked(volunteer, org):
    give_hours(volunteer, org, 780)  # level 20, Nectarine: tiers 1 to 18 are unlocked
    everything = services.overview(volunteer, "all")
    unlocked, locked = (
        services.overview(volunteer, "unlocked"),
        services.overview(volunteer, "locked"),
    )
    assert len(everything.rewards) == TOTAL == everything.counts["all"]
    assert [r.level.number for r in unlocked.rewards] == [1, 3, 5, 7, 9, 12, 15, 18]
    assert [r.level.number for r in locked.rewards] == [21, 24, 27, 30]
    assert unlocked.counts == locked.counts == everything.counts
    assert everything.counts["unlocked"] + everything.counts["locked"] == TOTAL
    assert locked.rewards[0].state == "next" and everything.upcoming.level.number == 21


def test_an_unknown_filter_shows_everything(volunteer):
    assert services.clean_filter("bogus") == "all" and services.clean_filter(None) == "all"
    assert services.overview(volunteer, "bogus").show == "all"
    assert len(services.overview(volunteer, "bogus").rewards) == TOTAL
