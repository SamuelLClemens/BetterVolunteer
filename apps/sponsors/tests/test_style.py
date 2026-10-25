"""The plan colours are measured, not eyeballed: the name on its band reads at 4.5:1 and the stars stand out from the page at 3:1, in the light and the dark theme; the sheet takes colours only from tokens."""

import re
from pathlib import Path

import pytest

from apps.levels.tests.test_palette import EDGE_RATIO, TEXT_RATIO, THEMES, TOKENS, contrast
from apps.sponsors import catalog

CSS = (Path(catalog.__file__).parent / "static" / "sponsors" / "plans.css").read_text()
LIGHT_BLOCK = TOKENS.split(":root {", 1)[1].split("@media", 1)[0]
DARK_BLOCK = TOKENS.split(':root[data-theme="dark"] {', 1)[1]
MEDIA_BLOCK = TOKENS.split("@media (prefers-color-scheme: dark) {", 1)[1].split(
    ':root[data-theme="dark"]', 1
)[0]
BLOCKS = {"light": LIGHT_BLOCK, "dark": DARK_BLOCK}


def tokens(block, colour):
    """The band, ink and mark colours of one plan colour in a theme block."""
    found = {}
    for part in ("", "-ink", "-mark"):
        match = re.search(rf"--plan-{colour}{part}:\s*(#[0-9a-f]{{6}});", block)
        assert match, f"--plan-{colour}{part} is missing"
        found[part or "band"] = match.group(1)
    return found


@pytest.mark.parametrize("theme", BLOCKS)
@pytest.mark.parametrize("colour", catalog.COLOURS)
def test_the_name_reads_on_its_band(theme, colour):
    found = tokens(BLOCKS[theme], colour)
    assert contrast(found["-ink"], found["band"]) >= TEXT_RATIO


@pytest.mark.parametrize("theme", BLOCKS)
@pytest.mark.parametrize("colour", catalog.COLOURS)
def test_the_stars_and_ring_stand_out_from_the_page(theme, colour):
    found = tokens(BLOCKS[theme], colour)
    for surface in ("--bg", "--surface"):
        assert contrast(found["-mark"], THEMES[theme][surface]) >= EDGE_RATIO


@pytest.mark.parametrize("colour", catalog.COLOURS)
def test_the_dark_values_are_the_same_whether_by_system_or_by_choice(colour):
    assert tokens(MEDIA_BLOCK, colour) == tokens(DARK_BLOCK, colour)


def test_every_colour_in_the_file_has_tokens_and_a_rule():
    for plan in catalog.all_plans():
        assert f".plan-{plan.colour} {{" in CSS
        tokens(LIGHT_BLOCK, plan.colour)


def test_the_sheet_takes_its_colours_from_tokens():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", CSS)
    for needed in ("var(--plan)", "var(--plan-on)", "var(--plan-edge)", "var(--surface)"):
        assert needed in CSS


def test_the_sheet_uses_logical_properties_only():
    assert not re.search(
        r"\b(margin|padding|border)-(left|right|top|bottom)\b|\b(left|right):|text-align:\s*(left|right)",
        CSS,
    )
