"""The level colours are measured, not eyeballed: the badge ink reads at 4.5:1 on every fill, and each fill and the page text stand out in both themes."""

import re
from pathlib import Path

import pytest

from apps.levels import ladder

ROOT = Path(__file__).resolve().parents[3]
TOKENS = (ROOT / "static" / "css" / "tokens.css").read_text()
LEVELS_CSS = (Path(ladder.__file__).parent / "static" / "levels" / "levels.css").read_text()
FILLS = dict(re.findall(r"^\s*(--level-\d+):\s*(#[0-9a-f]{6});", LEVELS_CSS, re.M))
INK = re.search(r"--c-ink:\s*(#[0-9a-f]{6});", TOKENS).group(1)
TEXT_RATIO, EDGE_RATIO = 4.5, 3.0  # WCAG 2.2 AA for text, and for a graphic that carries meaning


def luminance(colour):
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def theme(block):
    """--bg, --surface and --text of one theme block in tokens.css."""
    return {
        name: re.search(rf"{name}:\s*(#[0-9a-f]{{6}});", block).group(1)
        for name in ("--bg", "--surface", "--text")
    }


LIGHT = theme(TOKENS.split(":root {", 1)[1].split("@media", 1)[0])
DARK = theme(TOKENS.split(':root[data-theme="dark"] {', 1)[1])
THEMES = {"light": LIGHT, "dark": DARK}


def test_all_thirty_fills_are_declared():
    assert sorted(FILLS, key=lambda name: int(name.split("-")[-1])) == [
        f"--level-{n}" for n in range(1, 31)
    ]
    assert len(set(FILLS.values())) == 30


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
