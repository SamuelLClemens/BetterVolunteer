"""Rewards rules: a new member (all locked), exactly at a threshold, in the middle, at the top, the filters, that only verified hours count, and which saved choice shows on which tier."""

from apps.rewards import catalog, services

from .conftest import give_hours

FIRST = catalog.all_tiers()[0].level.minutes  # 8 verified hours
TOTAL = len(catalog.all_tiers())


def states(minutes):
    return [reward.state for reward in services.rewards_for(minutes)]


def test_a_new_member_has_every_reward_locked_and_the_first_is_next():
    rewards = services.rewards_for(0)
    assert states(0) == ["next"] + ["locked"] * (TOTAL - 1) and TOTAL == 20
    assert rewards[0].minutes_to_go == FIRST and rewards[0].percent == 0


def test_a_minute_short_of_a_threshold_is_still_locked():
    first = services.rewards_for(FIRST - 1)[0]
    assert first.state == "next" and first.minutes_to_go == 1 and first.percent == 99


def test_exactly_at_a_threshold_unlocks_it_and_makes_the_next_one_next():
    rewards = services.rewards_for(FIRST)
    assert rewards[0].state == "unlocked" and rewards[0].minutes_to_go == 0
    assert rewards[1].state == "next" and rewards[1].percent == 0
    assert rewards[1].minutes_to_go == rewards[1].level.minutes - FIRST


def test_a_member_at_level_five_has_five_unlocked_and_level_six_next():
    rewards = services.rewards_for(100 * 60)  # level 5, Cherry (80 h); level 6 starts at 120 h
    assert [r.level.number for r in rewards if not r.locked] == [1, 2, 3, 4, 5]
    upcoming = next(r for r in rewards if r.state == "next")
    assert upcoming.level.number == 6 and upcoming.minutes_to_go == (120 - 100) * 60
    assert upcoming.percent == 50  # from 80 h (level 5) to 120 h (level 6): 20 of 40 hours
    assert [r.state for r in rewards[5:]] == ["next"] + ["locked"] * (TOTAL - 6)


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
    give_hours(volunteer, org, 220)  # level 8, Green apple
    everything = services.overview(volunteer, "all")
    unlocked, locked = (
        services.overview(volunteer, "unlocked"),
        services.overview(volunteer, "locked"),
    )
    assert len(everything.rewards) == TOTAL == everything.counts["all"]
    assert [r.level.number for r in unlocked.rewards] == list(range(1, 9))
    assert [r.level.number for r in locked.rewards] == list(range(9, 21))
    assert unlocked.counts == locked.counts == everything.counts
    assert everything.counts["unlocked"] + everything.counts["locked"] == TOTAL
    assert locked.rewards[0].state == "next" and everything.upcoming.level.number == 9


def test_an_unknown_filter_shows_everything(volunteer):
    assert services.clean_filter("bogus") == "all" and services.clean_filter(None) == "all"
    assert services.overview(volunteer, "bogus").show == "all"
    assert len(services.overview(volunteer, "bogus").rewards) == TOTAL


def test_a_choice_shows_on_an_unlocked_tier_and_the_switch_fills_the_rest_with_donate():
    rewards = services.rewards_for(40 * 60, {1: "claim"}, switch=True)  # level 3
    assert [(r.choice, r.by_switch) for r in rewards[:3]] == [
        ("claim", False),
        ("donate", True),
        ("donate", True),
    ]
    assert all(r.choice == "" for r in rewards[3:])  # a locked tier carries no choice


def test_with_the_switch_off_nothing_is_chosen_until_the_member_chooses():
    rewards = services.rewards_for(40 * 60, {2: "donate"})
    assert [(r.choice, r.by_switch) for r in rewards[:3]] == [
        ("", False),
        ("donate", False),
        ("", False),
    ]


def test_a_saved_choice_on_a_level_not_reached_is_kept_but_not_shown():
    rewards = services.rewards_for(8 * 60, {5: "claim"})
    assert rewards[4].locked and rewards[4].choice == ""
