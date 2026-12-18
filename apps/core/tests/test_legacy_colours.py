"""Browsers that cannot evaluate light-dark() (Safari and Chrome before 2024, older phones) still read the page: the sRGB fallback holds both themes, and the page head, band and hero, which are dark in both, carry the dark theme's colours as plain values (dark ink on the ink was the 'both too dark' report); each of the three tracks (TR1) reads in both."""

import re
from pathlib import Path

import pytest

from apps.core import colour

ROOT = Path(__file__).resolve().parents[3]
EXEMPT = ("--plan-", "--shadow")  # plan bands carry their own ink; shadows are not colours


def sheets():
    skip = {".venv", ".claude", "vendor", ".shots", "node_modules", "staticfiles"}
    # Relative to ROOT: a session runs inside .claude/worktrees, and its siblings' copies must not count.
    # bundle.css is generated from sheets this list already holds (scripts/build_css.py).
    return [
        path
        for path in ROOT.rglob("*.css")
        if not skip & set(path.relative_to(ROOT).parts) and path.name != "bundle.css"
    ]


@pytest.mark.parametrize("theme", ("light", "dark"))
def test_a_browser_without_light_dark_still_reads_every_pair(theme):
    rows = colour.legacy_report(theme)
    assert len(rows) >= len(colour.TEXT_PAIRS) + len(colour.BAND_PAIRS)
    assert [row[:2] for row in rows if row[2] < row[3]] == []


@pytest.mark.parametrize("theme", ("light", "dark"))
@pytest.mark.parametrize("track", colour.TRACKS)
def test_each_track_reads_without_light_dark_too(theme, track):
    """TR1: its ink on its fill, its text colour on every surface and both on a band's ink, as a browser without light-dark() draws them."""
    mine = [row for row in colour.legacy_report(theme) if f"-track-{track}" in row[0]]
    assert len(mine) >= 3 + len(
        colour.SURFACES
    )  # ink, text on each surface, fill and text on the band's ink
    assert [row[:2] for row in mine if row[2] < row[3]] == []


@pytest.mark.parametrize("theme", ("light", "dark"))
@pytest.mark.parametrize("track", colour.TRACKS)
def test_a_tracks_colours_in_a_dark_region_are_the_dark_themes(theme, track):
    """The page head, band and hero take the dark values of the track's fill, ink and text colour as plain values."""
    region, dark = colour.legacy_colours(theme, region=True), colour.theme_colours("dark")
    fill, ink, text = f"--track-{track}", f"--on-track-{track}", f"--track-{track}-text"
    for token in (fill, ink, text):
        assert abs(int(region[token][1:], 16) - int(dark[token][1:], 16)) < 0x030303, token
    assert colour.contrast(region[ink], region[fill]) >= colour.READING_RATIO
    for token in (fill, text):
        assert colour.contrast(region[token], region["--c-ink"]) >= colour.READING_RATIO


def test_without_the_shared_rule_the_old_failure_is_real():
    """The page head's dark ink on its ink: what a browser without light-dark() drew before the shared rule."""
    page = colour.legacy_colours("light", region=False)
    assert colour.contrast(page["--text"], page["--c-ink"]) < 1.5


@pytest.mark.parametrize("theme", ("light", "dark"))
def test_the_regions_that_are_always_dark_read_the_dark_text_in_either_theme(theme):
    region = colour.legacy_colours(theme, region=True)
    dark = colour.theme_colours("dark")
    for token in ("--text", "--text-muted", "--link", "--accent-text", "--focus"):
        assert abs(int(region[token][1:], 16) - int(dark[token][1:], 16)) < 0x030303
        for ground in ("--c-ink", "--duo-dark"):
            assert colour.contrast(region[token], region[ground]) >= colour.READING_RATIO


def test_the_fallback_matches_the_dark_theme_too():
    dark, fallback = colour.theme_colours("dark"), colour.legacy_colours("dark")
    assert sorted(set(dark) - set(fallback)) == []
    for name, value in dark.items():
        for index in (1, 3, 5):
            assert (
                abs(int(value[index : index + 2], 16) - int(fallback[name][index : index + 2], 16))
                <= 2
            ), name


def test_the_shared_rule_covers_every_token_that_changes_with_the_theme():
    """A new light-dark() token (or an alias of one) must be named in the always-dark rule, or a region would take its light value."""
    selectors, declarations = colour.always_dark_rule()
    assert selectors == [".band", ".hero"]
    css = colour.TOKENS_CSS.read_text().split("@supports not", 1)[0]
    raw = dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", css))
    changing = {name for name, value in raw.items() if "light-dark(" in value}
    changing |= {
        name
        for name, value in raw.items()
        if re.fullmatch(r"var\((--[a-z0-9-]+)\)", value.strip())
        and re.fullmatch(r"var\((--[a-z0-9-]+)\)", value.strip()).group(1) in changing
    }
    missing = sorted(name for name in changing - set(declarations) if not name.startswith(EXEMPT))
    assert missing == []


def test_color_scheme_dark_is_declared_only_in_the_shared_rule():
    """A region with its own `color-scheme: dark` would keep the light text token in a browser without light-dark()."""
    allowed = {
        "tokens.css",
        "styleguide.css",
    }  # the style guide's dark preview panel sets its own, light panel beside it
    found = [
        str(path.relative_to(ROOT))
        for path in sheets()
        # the declaration only: the media feature prefers-color-scheme sets no scheme (accents.css reads it for plain dark values)
        if path.name not in allowed
        and re.search(r"(?<!prefers-)color-scheme:\s*dark", path.read_text())
    ]
    assert found == []
