"""The ladder data: 20 fruit levels in order, alphabetical from Apple to Watermelon, uneven hours that only rise from one day to a full-time year, a colour for each, and the level reached for any number of minutes."""

import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

from apps.levels import ladder

CSS = Path(ladder.__file__).parents[2] / "static" / "css" / "palette.css"


def test_the_data_file_is_marked_draft_first():
    data = json.loads(ladder.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    assert "_about" in data


def test_there_are_twenty_levels_numbered_in_order():
    levels = ladder.all_levels()
    assert [level.number for level in levels] == list(range(1, 21))


def test_the_fruits_run_alphabetically_from_apple_to_watermelon():
    fruits = [level.fruit for level in ladder.all_levels()]
    assert fruits == sorted(fruits, key=str.lower)
    assert fruits[0] == "Apple" and fruits[1] == "Avocado" and fruits[-1] == "Watermelon"


def test_level_one_is_one_volunteering_day_and_hours_only_rise():
    levels = ladder.all_levels()
    assert levels[0].hours == 8  # 8 hours is 1 day: nobody has a fruit before it
    assert all(later.hours > earlier.hours for earlier, later in pairwise(levels))


def test_the_top_level_is_a_full_time_working_year():
    assert ladder.all_levels()[-1].hours == 40 * 52  # 2080 hours


def test_the_hours_are_spaced_unevenly_and_not_by_a_formula():
    hours = [level.hours for level in ladder.all_levels()]
    gaps = [later - earlier for earlier, later in pairwise(hours)]
    assert len(set(gaps)) >= 12  # many different step sizes
    assert max(gaps) / min(gaps) > 10  # the first steps are a fraction of the last
    assert sum(gaps[-5:]) > sum(gaps[:5]) * 5  # the climb gets longer, not shorter


@pytest.mark.parametrize("hours", [40, 80, 160, 480, 1040])
def test_the_founders_milestones_are_levels(hours):
    # a work week, two weeks, four weeks, twelve weeks and half a year of full-time work
    assert hours in {level.hours for level in ladder.all_levels()}


@pytest.mark.parametrize("field", ["fruit", "emoji", "colour"])
def test_every_level_is_different(field):
    values = [getattr(level, field) for level in ladder.all_levels()]
    assert all(values) and len(set(values)) == 20


def test_every_colour_is_a_custom_property_in_the_stylesheet():
    declared = set(re.findall(r"^\s*(--level-\d+):", CSS.read_text(), re.M))
    assert {level.colour for level in ladder.all_levels()} == declared
    assert len(declared) == 20


def test_minutes_are_hours_times_sixty():
    assert ladder.get(12).minutes == ladder.get(12).hours * 60 == 590 * 60


@pytest.mark.parametrize(
    ("minutes", "expected"),
    [(0, 0), (479, 0), (480, 1), (1199, 1), (1200, 2), (1040 * 60 - 1, 14), (1040 * 60, 15)]
    + [(2080 * 60 - 1, 19), (2080 * 60, 20), (99999 * 60, 20)],
)
def test_the_level_reached_for_verified_minutes(minutes, expected):
    assert ladder.level_for(minutes).number == expected


def test_below_the_first_fruit_a_person_is_a_better_volunteer_with_no_fruit():
    start = ladder.level_for(0)
    assert start is ladder.START and start.number == 0 and start.hours == 0
    assert start.fruit == "" and start.fruit_name == "" and start.display_name == "Better Volunteer"
    assert ladder.get(1).display_name == "Apple level Better Volunteer"


def test_get_returns_none_outside_the_ladder():
    assert ladder.get(0) is None and ladder.get(21) is None and ladder.get(20).number == 20
