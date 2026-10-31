"""Badges: data/badges.json is the founder's draft (DRAFT first, tiers rising, every name listed for translation), and a tier is earned from the best a member has reached."""

import json
from datetime import date, timedelta

from apps.profiles import badges


def monday(weeks_from_start=0):
    return date(2026, 3, 2) + timedelta(weeks=weeks_from_start)  # 2 March 2026 is a Monday


def test_the_file_is_marked_draft_first_and_every_name_is_listed_for_translation():
    data = json.loads(badges.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    listed = {str(name) for name in badges.NAMES}
    for item in data["badges"]:
        assert item["name"] in listed
        assert {tier["name"] for tier in item["tiers"]} <= listed


def test_each_badge_has_rising_tiers_and_a_unique_slug():
    items = badges.all_badges()
    assert [b.slug for b in items] == [
        "regular",
        "first-responder",
        "mentor",
        "connector",
        "giver",
        "reviewer",
    ]
    for badge in items:
        assert [t.at for t in badge.tiers] == sorted({t.at for t in badge.tiers})
        assert len(badge.tiers) >= 2


def test_only_regular_and_connector_can_be_earned_today_and_the_rest_name_the_slice_they_wait_for():
    waiting = {b.slug: b.needs for b in badges.all_badges() if not badges.buildable(b.measure)}
    assert {"regular", "connector"}.isdisjoint(waiting) and len(waiting) == 4
    assert all(waiting.values())


def test_weeks_in_a_row_counts_calendar_weeks_with_a_verified_hour():
    assert badges.weeks_in_a_row([]) == 0
    assert badges.weeks_in_a_row([monday()]) == 1
    assert badges.weeks_in_a_row([monday(), monday() + timedelta(days=3)]) == 1  # same week
    assert badges.weeks_in_a_row([monday(w) for w in range(5)]) == 5
    assert badges.weeks_in_a_row([monday(0), monday(1), monday(3), monday(4), monday(5)]) == 3


def test_a_sunday_and_the_next_monday_are_neighbouring_weeks():
    sunday = monday() + timedelta(days=6)
    assert badges.weeks_in_a_row([sunday, sunday + timedelta(days=1)]) == 2


def test_no_badge_below_four_weeks_then_bronze_silver_and_gold():
    assert badges.earned({"weeks_in_a_row": 3}) == []
    bronze = badges.earned({"weeks_in_a_row": 4})[0]
    assert (bronze.badge.slug, bronze.tier.name, bronze.next_tier.name) == (
        "regular",
        "Bronze",
        "Silver",
    )
    assert badges.earned({"weeks_in_a_row": 12})[0].tier.name == "Silver"
    gold = badges.earned({"weeks_in_a_row": 40})[0]
    assert gold.tier.name == "Gold" and gold.next_tier is None


def test_a_measure_that_is_not_built_never_earns_anything():
    values = {"benefits_donated": 99, "reviews_written": 99}
    assert badges.earned(values) == [] and badges.next_goal(values) is None


def test_connector_is_earned_from_friends_who_joined_but_never_sets_the_goal():
    assert badges.earned({"people_invited": 0}) == []
    one = badges.earned({"people_invited": 1})[0]
    assert (one.badge.slug, one.tier.name, one.next_tier.name) == ("connector", "Bronze", "Silver")
    assert badges.next_goal({"people_invited": 0}) is None, "the goal sentence is about weeks only"


def test_the_next_goal_is_the_nearest_unreached_tier():
    badge, tier, value = badges.next_goal({"weeks_in_a_row": 0})
    assert (badge.slug, tier.name, tier.at, value) == ("regular", "Bronze", 4, 0)
    assert badges.next_goal({"weeks_in_a_row": 30}) is None
