"""The level colours are measured, not eyeballed: the badge ink reads at 4.5:1 on every fill, and each fill and the page text stand out in both themes."""

import re
from pathlib import Path

import pytest

from apps.core import colour
from apps.levels import ladder

LEVELS_CSS = (Path(ladder.__file__).parents[2] / "static" / "css" / "palette.css").read_text()
FILLS = dict(re.findall(r"^\s*(--level-\d+):\s*(#[0-9a-f]{6});", LEVELS_CSS, re.M))
INK = colour.theme_colours("light")["--c-ink"]
TEXT_RATIO, EDGE_RATIO = colour.TEXT_RATIO, colour.EDGE_RATIO
contrast = colour.contrast
THEMES = {
    name: {key: colour.theme_colours(name)[key] for key in ("--bg", "--surface", "--text")}
    for name in ("light", "dark")
}


def test_all_twenty_fills_are_declared():
    assert sorted(FILLS, key=lambda name: int(name.split("-")[-1])) == [
        f"--level-{n}" for n in range(1, 21)
    ]
    assert len(set(FILLS.values())) == 20


@pytest.mark.parametrize("level", ladder.all_levels(), ids=lambda level: f"level-{level.number}")
def test_the_badge_label_is_readable_on_its_fill(level):
    assert contrast(INK, FILLS[level.colour]) >= TEXT_RATIO


@pytest.mark.parametrize("name", THEMES)
@pytest.mark.parametrize("level", ladder.all_levels(), ids=lambda level: f"level-{level.number}")
def test_each_fill_and_lock_stand_out_from_the_page_and_the_cards(level, name):
    for surface in ("--bg", "--surface"):
        assert contrast(FILLS[level.colour], THEMES[name][surface]) >= EDGE_RATIO


@pytest.mark.parametrize("name", THEMES)
def test_the_locked_label_is_readable_on_the_card(name):
    assert contrast(THEMES[name]["--text"], THEMES[name]["--surface"]) >= TEXT_RATIO
