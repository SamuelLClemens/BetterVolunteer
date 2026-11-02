"""The page styles are measured: the label on every level colour used by a reward reads at 4.5:1, each level colour stands out in both themes, and the greyed locked card keeps its text readable; the sheets use tokens and level colours, never raw colours."""

import re
from pathlib import Path

import pytest

from apps.core import colour
from apps.levels.tests.test_palette import (
    EDGE_RATIO,
    FILLS,
    INK,
    TEXT_RATIO,
    THEMES,
    contrast,
)
from apps.rewards import catalog

STATIC = Path(catalog.__file__).parent / "static" / "rewards"
SHEETS = {
    name: (STATIC / name).read_text()
    for name in ("rewards.css", "path.css", "choice.css", "donate.css")
}
TIER_LEVELS = [tier.level for tier in catalog.all_tiers()]
GREY = {
    name: {
        key: colour.theme_colours(name)[key] for key in ("--surface-2", "--text", "--text-muted")
    }
    for name in THEMES
}


@pytest.mark.parametrize("level", TIER_LEVELS, ids=lambda level: f"level-{level.number}")
def test_the_label_is_readable_on_the_level_colour(level):
    assert contrast(INK, FILLS[level.colour]) >= TEXT_RATIO


@pytest.mark.parametrize("name", THEMES)
@pytest.mark.parametrize("level", TIER_LEVELS, ids=lambda level: f"level-{level.number}")
def test_the_lock_and_edge_stand_out_in_both_themes(level, name):
    for surface in ("--bg", "--surface"):
        assert contrast(FILLS[level.colour], THEMES[name][surface]) >= EDGE_RATIO
    assert (
        contrast(FILLS[level.colour], GREY[name]["--surface-2"]) >= EDGE_RATIO
    )  # on the greyed card


@pytest.mark.parametrize("name", THEMES)
def test_the_text_on_a_greyed_locked_card_is_readable(name):
    for text in ("--text", "--text-muted"):
        assert contrast(GREY[name][text], GREY[name]["--surface-2"]) >= TEXT_RATIO


@pytest.mark.parametrize("sheet", SHEETS)
def test_the_sheets_take_their_colours_from_tokens_and_level_colours(sheet):
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", SHEETS[sheet])


def test_the_path_sheet_uses_the_level_colour_and_the_greyed_surface():
    css = SHEETS["path.css"] + SHEETS["choice.css"]
    assert "var(--level)" in css and "var(--level-ink)" in css and "var(--surface-2)" in css
    for needed in ("var(--surface)", "var(--text)", "var(--border)"):
        assert needed in css


@pytest.mark.parametrize("sheet", SHEETS)
def test_the_sheets_use_logical_properties_only(sheet):
    css = SHEETS[sheet]
    assert not re.search(r"(margin|padding|border)-(left|right)|(?<![\w-])(left|right)\s*:", css)
    assert not re.search(r"text-align\s*:\s*(left|right)", css)
