"""The ladder data: 30 distinct levels in order, hours that only rise, a colour for each, and the level reached for any number of minutes."""

import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

from apps.levels import ladder

CSS = Path(ladder.__file__).parent / "static" / "levels" / "levels.css"


def test_the_data_file_is_marked_draft_first():
    data = json.loads(ladder.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    assert "_about" in data


def test_there_are_thirty_levels_numbered_in_order():
    levels = ladder.all_levels()
    assert [level.number for level in levels] == list(range(1, 31))


def test_level_one_starts_at_zero_and_hours_only_rise():
    levels = ladder.all_levels()
    assert levels[0].hours == 0
    assert all(later.hours > earlier.hours for earlier, later in pairwise(levels))


def test_the_curve_is_gentle_at_the_start_and_a_lifetime_at_the_end():
    levels = ladder.all_levels()
    assert levels[4].hours <= 20  # level 5 comes within a handful of volunteer days
    assert levels[-1].hours >= 1500  # level 30 is a long-term goal


@pytest.mark.parametrize("field", ["name", "fruit", "emoji", "colour"])
def test_every_level_is_different(field):
    values = [getattr(level, field) for level in ladder.all_levels()]
    assert all(values) and len(set(values)) == 30


def test_every_colour_is_a_custom_property_in_the_stylesheet():
    declared = set(re.findall(r"^\s*(--level-\d+):", CSS.read_text(), re.M))
    assert {level.colour for level in ladder.all_levels()} == declared
    assert len(declared) == 30


def test_minutes_are_hours_times_sixty():
    assert ladder.get(12).minutes == ladder.get(12).hours * 60


@pytest.mark.parametrize(
    ("minutes", "expected"),
    [(0, 1), (179, 1), (180, 2), (359, 2), (360, 3), (72 * 60, 12), (2000 * 60 - 1, 29)]
    + [(2000 * 60, 30), (99999 * 60, 30)],
)
def test_the_level_reached_for_verified_minutes(minutes, expected):
    assert ladder.level_for(minutes).number == expected


def test_get_returns_none_outside_the_ladder():
    assert ladder.get(0) is None and ladder.get(31) is None and ladder.get(30).number == 30
