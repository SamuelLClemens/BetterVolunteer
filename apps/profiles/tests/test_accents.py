"""The accent set (PV1c) is measured, not trusted: for each accent in both themes the text colour reads at 7:1 on every surface, the ink on the fill reads at 7:1, the fill stands 3:1 off the page, and the sheet holds exactly the accents a member may choose."""

import re
from pathlib import Path

import pytest

from apps.core import colour
from apps.profiles import look

SHEET = Path(__file__).resolve().parents[1] / "static" / "profiles" / "accents.css"
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
ACCENT = re.compile(r'\[data-accent="([\w-]+)"\]')
VALUE = re.compile(r"(--[a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;")


def rules():
    """(accent, theme, {token: hex}) for each rule of the sheet; a rule under the dark choice or the system's dark mode is dark."""
    found = []
    for selector, body in RULE.findall(SHEET.read_text(encoding="utf-8")):
        named = ACCENT.search(selector)
        if not named:
            continue
        dark = 'data-theme="dark"' in selector or ':not([data-theme="light"])' in selector
        found.append((named[1], "dark" if dark else "light", dict(VALUE.findall(body))))
    return found


def colours(accent, theme):
    (values,) = {
        tuple(sorted(v.items())) for name, which, v in rules() if (name, which) == (accent, theme)
    }  # the two dark rules (system and chosen) agree
    return dict(values)


def test_the_sheet_holds_exactly_the_accents_on_offer_in_both_themes():
    seen = [(name, theme) for name, theme, _values in rules()]
    assert sorted(seen) == sorted(
        [(key, "light") for key in look.ACCENTS] + [(key, "dark") for key in look.ACCENTS] * 2
    )


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("accent", list(look.ACCENTS))
def test_each_accent_reads_at_seven_to_one_and_stands_off_the_page(accent, theme):
    values = colours(accent, theme)
    assert set(values) == {"--accent", "--accent-text", "--on-accent", "--hover-tint"}
    page = colour.theme_colours(theme)
    for surface in colour.SURFACES:
        ratio = colour.contrast(values["--accent-text"], page[surface])
        assert ratio >= colour.READING_RATIO, (accent, theme, surface, round(ratio, 2))
    assert colour.contrast(values["--on-accent"], values["--accent"]) >= colour.READING_RATIO
    assert colour.contrast(values["--accent"], page["--bg"]) >= colour.EDGE_RATIO


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_button_on_hover_moves_away_from_its_ink(theme):
    """The hover mixes the fill toward --hover-tint, so the tint must be on the far side of the fill from the ink: the ink then reads at least as well on hover."""
    for accent in look.ACCENTS:
        values = colours(accent, theme)
        ink, fill, tint = (
            colour.luminance(values[k]) for k in ("--on-accent", "--accent", "--hover-tint")
        )
        assert (ink - fill) * (tint - fill) < 0, (accent, theme)
