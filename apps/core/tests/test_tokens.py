"""The design tokens are measured, not eyeballed: every oklch() colour is inside sRGB, every text pair reaches 7:1 (WCAG AAA) and every graphic pair 3:1 in both themes, the hex fallback matches the light theme, each of the three tracks (TR1) is measured in both themes, and no sheet uses an undefined token."""

import re
from pathlib import Path

import pytest

from apps.core import colour

ROOT = Path(__file__).resolve().parents[3]
THEMES = ("light", "dark")


def show(theme, rows):
    print(f"\ncontrast, {theme} theme")
    for first, second, ratio, floor in rows:
        flag = "ok " if ratio >= floor else "LOW"
        print(f"  {flag} {ratio:5.2f}  (needs {floor})  {first} on {second}")


@pytest.mark.parametrize("theme", THEMES)
def test_text_and_graphic_pairs_meet_wcag_aa(theme):
    rows = colour.report(theme)
    show(theme, rows)
    assert [row[:2] for row in rows if row[2] < row[3]] == []


@pytest.mark.parametrize("theme", THEMES)
def test_every_text_colour_reaches_seven_to_one_on_every_surface_it_sits_on(theme):
    rows = [row for row in colour.report(theme) if row[3] == colour.READING_RATIO]
    assert len(rows) >= len(colour.TEXT_PAIRS) + len(colour.BAND_PAIRS)
    assert colour.READING_RATIO == 7.0
    assert [row[:2] for row in rows if row[2] < 7.0] == []


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("track", colour.TRACKS)
def test_each_track_is_measured_in_both_themes(theme, track):
    """TR1: the ink on the track's fill, its text and bar colour on every surface, and its fill and text colour on a band's ink all reach 7:1."""
    wanted = {
        (f"--on-track-{track}", f"--track-{track}"),
        *((f"--track-{track}-text", surface) for surface in colour.SURFACES),
        (f"--track-{track} (dark, in a band)", "--c-ink"),
        (f"--track-{track}-text (dark, in a band)", "--c-ink"),
    }
    rows = {row[:2]: row for row in colour.report(theme)}
    assert wanted <= set(rows)
    assert [pair for pair in sorted(wanted) if rows[pair][2] < colour.READING_RATIO] == []


def _declared_primary(track):
    """The token that `--primary` points at for a track page, read from the rule that sets it (the :root rule for a volunteer)."""
    css = re.sub(r"/\*.*?\*/", "", colour.TOKENS_CSS.read_text(), flags=re.S)
    if track == "volunteer":
        selector = r":root\s*"
    else:
        selector = (
            r'\[data-track="'
            + track
            + r'"\],\s*\[data-track="'
            + track
            + r'"\] :is\(\.band, \.hero\)\s*'
        )
    block = re.search(selector + r"\{([^{}]*)\}", css)
    assert block is not None, track
    return re.search(r"--primary:\s*var\((--[a-z-]+)\)", block.group(1)).group(1)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("track", colour.TRACKS)
def test_the_filled_action_reads_at_4_5_to_1_on_every_track(theme, track):
    """BV-UI1: `--on-primary` on `--primary` for each track in both themes, 6 pairs in all, each at least 4.5:1 (these pairs are in fact above 7:1 as the track text colours are)."""
    found = colour.theme_colours(theme)
    source = _declared_primary(track)
    assert source == f"--track-{track}-text"
    ratio = colour.contrast(found["--on-primary"], found[source])
    print(f"\n  {ratio:5.2f}  --on-primary on --primary ({track}, {theme})")
    assert ratio >= colour.TEXT_RATIO


def test_the_filled_action_in_a_dark_region_is_the_brand_sky_and_still_reads():
    """BV-UI-R3: in the hero and the band the volunteer fill is the saturated brand sky (not the pale link blue), with its ink at 4.5:1 and the fill 3:1 against the region's own background."""
    found = colour.theme_colours("dark")
    _selectors, declarations = colour.always_dark_rule()
    source = re.search(r"var\((--[a-z-]+)\)", declarations["--primary"]).group(1)
    assert source == "--track-volunteer"
    assert colour.contrast(found["--on-primary"], found[source]) >= colour.TEXT_RATIO
    assert colour.contrast(found[source], found["--bg"]) >= 3.0


def test_the_new_roles_are_set_where_the_fallback_and_the_dark_regions_can_find_them():
    css = colour.TOKENS_CSS.read_text()
    fallback = colour.fallback_colours()
    assert {"--primary", "--on-primary", "--ink-panel", "--on-ink-panel"} <= set(fallback)
    selectors, declarations = colour.always_dark_rule()
    assert {"--primary", "--on-primary"} <= set(declarations)
    for name in ("--t-1", "--t-6", "--s-8", "--r-1", "--r-3", "--tap"):
        assert re.search(rf"{name}:\s*[0-9]", css)


def test_the_ink_panel_carries_light_text_at_seven_to_one():
    found = colour.theme_colours("light")
    assert colour.contrast(found["--on-ink-panel"], found["--ink-panel"]) >= colour.READING_RATIO


def test_every_oklch_colour_is_inside_srgb():
    assert colour.gamut_errors() == []


def test_the_hex_fallback_matches_the_light_theme():
    light, fallback = colour.theme_colours("light"), colour.fallback_colours()
    assert sorted(set(light) - set(fallback)) == []
    for name, value in light.items():
        for index in (1, 3, 5):
            assert (
                abs(int(value[index : index + 2], 16) - int(fallback[name][index : index + 2], 16))
                <= 2
            )


def test_the_theme_can_be_chosen_as_well_as_followed():
    css = colour.TOKENS_CSS.read_text()
    assert "color-scheme: light dark;" in css
    assert ':root[data-theme="dark"]' in css
    assert ':root[data-theme="light"]' in css


def test_no_sheet_uses_a_token_nobody_defines():
    sheets = [
        path
        for path in ROOT.rglob("*.css")
        if not {".venv", "vendor", ".shots", "node_modules"} & set(path.parts)
    ]
    defined = set()
    for path in sheets:
        defined |= set(re.findall(r"(--[a-z0-9-]+)\s*:", path.read_text()))
    missing = {}
    for path in sheets:
        for name in re.findall(r"var\((--[a-z0-9-]+)", path.read_text()):
            if name not in defined:
                missing.setdefault(name, path.name)
    assert missing == {}


def test_placeholders_use_the_muted_text_token_not_the_browsers_grey():
    """The browser's own placeholder grey measured 4.4:1 on the paper page and 4.1:1 on the dark one."""
    base = (ROOT / "static" / "css" / "base.css").read_text()
    rule = re.search(r"::placeholder\s*\{([^}]*)\}", base)
    assert rule is not None
    assert "color: var(--text-muted)" in rule.group(1)
    assert "opacity: 1" in rule.group(1)
