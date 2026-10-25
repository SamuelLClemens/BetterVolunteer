"""The page styles are measured: the label on every level colour used by a reward reads at 4.5:1 and each level colour stands out in both themes; the sheet uses tokens and level colours, never raw colours."""

import re
from pathlib import Path

import pytest

from apps.levels.tests.test_palette import (
    EDGE_RATIO,
    FILLS,
    INK,
    TEXT_RATIO,
    THEMES,
    contrast,
)
from apps.rewards import catalog

CSS = (Path(catalog.__file__).parent / "static" / "rewards" / "rewards.css").read_text()
TIER_LEVELS = [tier.level for tier in catalog.all_tiers()]


@pytest.mark.parametrize("level", TIER_LEVELS, ids=lambda level: f"level-{level.number}")
def test_the_label_is_readable_on_the_level_colour(level):
    assert contrast(INK, FILLS[level.colour]) >= TEXT_RATIO


@pytest.mark.parametrize("name", THEMES)
@pytest.mark.parametrize("level", TIER_LEVELS, ids=lambda level: f"level-{level.number}")
def test_the_lock_and_edge_stand_out_in_both_themes(level, name):
    for surface in ("--bg", "--surface"):
        assert contrast(FILLS[level.colour], THEMES[name][surface]) >= EDGE_RATIO


def test_the_sheet_takes_its_colours_from_tokens_and_level_colours():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", CSS)
    assert "var(--level)" in CSS and "var(--level-ink)" in CSS
    for needed in ("var(--surface)", "var(--text)", "var(--border)"):
        assert needed in CSS


def test_the_sheet_uses_logical_properties_only():
    assert not re.search(r"(margin|padding|border)-(left|right)|(?<![\w-])(left|right)\s*:", CSS)
    assert not re.search(r"text-align\s*:\s*(left|right)", CSS)
