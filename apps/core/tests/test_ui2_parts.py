"""BV-UI2 shared parts: the style guide shows every part four times, the sheet is linked after the older ones, the header's way in is the tinted button (never the one filled primary), the logo markup is untouched, and the new sheet uses logical properties only."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

CSS = (Path(__file__).resolve().parents[3] / "static" / "css" / "parts-v4.css").read_text()
PARTS = (
    "btn-quiet",
    "chip-filter",
    "mark",
    "day-card",
    "date-block",
    "fact-list",
    "row-list",
    "empty",
)


@pytest.fixture
def staff(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("staff@example.com", is_staff=True))


def test_the_style_guide_shows_every_part_in_all_four_modes(client, staff):
    html = client.get(reverse("core:styleguide")).content.decode()
    for part in PARTS:
        assert html.count(f'class="{part}') + html.count(f" {part}") >= 4, part
    assert html.count('class="btn btn-primary"') >= 4


def test_every_part_has_a_rule_in_the_new_sheet():
    for part in PARTS:
        assert f".{part}" in CSS, part


def test_the_new_sheet_comes_after_the_older_parts_in_the_bundle():
    bundle = (Path(__file__).resolve().parents[3] / "static" / "css" / "bundle.css").read_text()
    assert (
        bundle.index("---- static/css/parts-v3.css")
        < bundle.index("---- static/css/parts-v4.css")
        < bundle.index("---- static/css/forms.css")
    )


def test_the_visitors_way_in_is_tinted_and_the_logo_markup_is_unchanged(client):
    html = client.get("/en/").content.decode()
    header = re.search(r"<header class=\"topbar\">.*?</header>", html, re.S).group(0)
    assert 'class="btn btn-quiet"' in header and "btn-primary" not in header
    assert 'class="brand-logo"' in header and 'width="40" height="40"' in header


def test_the_new_sheet_uses_logical_properties_only_and_no_raw_colours():
    assert not re.search(
        r"(margin|padding|border)-(left|right)|\b(left|right):|text-align:\s*(left|right)", CSS
    )
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", CSS)
