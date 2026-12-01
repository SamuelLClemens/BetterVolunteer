"""V1 milestones between level 5 and level 10: only verified hours move one, each hours milestone sits strictly between two levels, each one names a pose of the guide, a broken one hides only itself, and the member home shows a milestone only when no level-up is being celebrated."""

from datetime import timedelta

import pytest
from django.urls import reverse

from apps.levels import ladder
from apps.mascot import kit
from apps.quests import config, days, milestones, services

from .conftest import NOW, TODAY, ago, hour
from .test_data import DATA

LEVEL_5 = ladder.get(5).hours
OLD = NOW - timedelta(days=60)  # a decision long past: the level-up of level 5 is no longer recent


def road(user):
    return milestones.road(days.rows(user), TODAY)


def give(user, org, on, hours, **fields):
    """`hours` hours in entries of at most 10 hours (an entry holds at most 12), one a day back from `on`."""
    left, back = hours * 60, 0
    while left:
        chunk = min(left, 600)
        hour(user, org, on - timedelta(days=back), minutes=chunk, **fields)
        left, back = left - chunk, back + 1


def at_level_5(user, org):
    """Level 5 with one hour to spare, reached two months ago."""
    give(user, org, ago(70), (LEVEL_5 + 1), decided=OLD)


def test_every_milestone_of_the_file_is_well_formed_and_counted():
    assert len(milestones.defined()) == len(DATA["milestones"]) >= 10
    poses = set(kit.settings()["poses"])
    for item in DATA["milestones"]:
        assert item["pose"] in poses and item["label"] and item["text"]["label"]


def test_hours_milestones_lie_strictly_between_level_5_and_level_10_and_never_on_a_level():
    thresholds = {level.hours for level in ladder.all_levels()}
    for milestone in milestones.defined():
        if milestone.kind == "hours":
            assert LEVEL_5 < milestone.at < ladder.get(10).hours and milestone.at not in thresholds
    hours = [m.at for m in milestones.defined() if m.kind == "hours"]
    levels = [level.hours for level in ladder.all_levels()[4:10]]
    assert all(any(a < h < b for h in hours) for a, b in zip(levels, levels[1:], strict=False))


def test_below_level_5_and_from_level_10_there_is_no_road(volunteer, org):
    give(volunteer, org, ago(3), (LEVEL_5 - 1))
    assert road(volunteer) is None
    give(volunteer, org, ago(2), ladder.get(10).hours - LEVEL_5 + 1)
    assert road(volunteer) is None


def test_a_verified_hour_crosses_the_milestone_on_its_decision_day(volunteer, org):
    at_level_5(volunteer, org)
    found = road(volunteer)
    assert found.reached == () and found.next_hours.at == 100 and found.celebrating is None
    give(volunteer, org, ago(4), 20, decided=NOW - timedelta(days=2))
    found = road(volunteer)
    assert [r.milestone.key for r in found.reached] == ["hours-100"]
    assert found.celebrating.reached_on == TODAY - timedelta(days=2)
    assert found.next_hours.at == 140


@pytest.mark.parametrize("status", ["pending", "declined", "withdrawn", "corrected"])
def test_hours_that_are_not_verified_never_move_a_milestone(volunteer, org, status):
    at_level_5(volunteer, org)
    give(volunteer, org, ago(4), 40, status=status)
    for back in range(1, 30):  # a day in each of 29 more months
        hour(volunteer, org, ago(31 * back), minutes=60, status=status)
    found = road(volunteer)
    assert found.reached == () and found.hours == LEVEL_5 + 1 and found.months == 1


def test_a_months_milestone_is_reached_by_months_with_a_verified_day(volunteer, org):
    """The 4 hours a month member: about 20 months to level 5, then a goal every few months."""
    at_level_5(volunteer, org)
    for back in range(3, 26):  # 23 more months, each with one verified hour, decided in turn
        hour(volunteer, org, ago(31 * back), minutes=60, decided=NOW - timedelta(days=back))
    found = road(volunteer)
    assert found.months == 24
    assert found.latest.milestone.key == "months-24" and found.latest.recent
    assert found.next_months.at == 30


def test_the_window_closes_after_level_up_days(volunteer, org):
    at_level_5(volunteer, org)
    window = config.settings().level_up_days
    give(volunteer, org, ago(30), 20, decided=NOW - timedelta(days=window + 1))
    assert road(volunteer).latest and road(volunteer).celebrating is None


def test_a_broken_milestone_hides_only_itself(volunteer, org, set_quests):
    good = {
        "id": "g",
        "kind": "hours",
        "at": 100,
        "pose": "wave",
        "label": "G",
        "text": {"label": "T"},
    }
    broken = [
        {**good, "id": "on-a-level", "at": 120},
        {**good, "id": "outside", "at": 50},
        {**good, "id": "no-kind", "kind": "days"},
        {**good, "id": "no-text", "text": "T"},
        {**good, "id": "a-word", "at": "100"},
    ]
    set_quests(milestones=(good, *broken))
    assert [m.key for m in milestones.defined()] == ["g"] and config.settings().enabled


def test_a_level_up_wins_and_the_milestone_shows_once_it_is_old(client, volunteer, org):
    give(volunteer, org, ago(70), (LEVEL_5 - 1), decided=OLD)
    give(volunteer, org, ago(3), 22, decided=NOW - timedelta(days=1))
    journey = services.home_card(volunteer, TODAY)
    assert journey.celebrating and journey.milestone_moment is None
    client.force_login(volunteer)
    assert "100 verified hours" not in client.get("/en/home/").content.decode()


def test_the_member_home_and_the_quests_page_show_the_milestone(client, volunteer, org):
    at_level_5(volunteer, org)
    give(volunteer, org, ago(4), 20, decided=NOW - timedelta(days=1))
    client.force_login(volunteer)
    home = client.get("/en/home/").content.decode()
    assert "100 verified hours" in home and 'data-pose="point"' in home
    page = client.get(reverse("quests:index")).content.decode()
    assert "On the road to level 10" in page and "101 of 140 verified hours" in page
