"""Direction and motion (TR2): a right-to-left page shows the pose facing left (the kit's own drawing, else the picture mirrored by the style sheet) with the globe and the letters the right way round, and nothing moves unless the visitor has not asked for less motion."""

import re
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import translation

from apps.mascot import kit

from .conftest import draw, replacement

CSS = (Path(__file__).resolve().parents[1] / "static" / "mascot" / "mascot.css").read_text(
    encoding="utf-8"
)
FLIPPED = "matrix(-1 0 0 1 200 0)"  # how the left-facing drawings turn the body and cape


def block(css, header):
    """(the text between the braces of the first block that starts with `header`, the css without that block)."""
    start = css.index(header)
    depth = 0
    for at in range(css.index("{", start), len(css)):
        depth += (css[at] == "{") - (css[at] == "}")
        if depth == 0:
            return css[css.index("{", start) + 1 : at], css[:start] + css[at + 1 :]
    raise AssertionError(header)


@pytest.mark.django_db
def test_a_right_to_left_page_gets_the_left_facing_drawing_and_no_mirror_on_top(client):
    english = client.get("/en/no-such-page/").content.decode()
    hebrew = client.get("/he/no-such-page/").content.decode()
    assert 'src="/static/brand/mascot/think.svg"' in english and "-rtl.svg" not in english
    assert 'dir="rtl"' in hebrew and 'src="/static/brand/mascot/think-rtl.svg"' in hebrew
    assert "mascot--flip" not in hebrew and "mascot--flip" not in english


def test_a_pose_with_only_a_right_facing_picture_is_mirrored_in_right_to_left_and_only_there(
    replace_kit,
):
    replace_kit(replacement())
    with translation.override("he"):
        assert "mascot--flip" in draw('{% mascot "wave" %}')
    with translation.override("ar"):
        assert "mascot--flip" in draw('{% mascot "wave" %}')
    with translation.override("en"):
        assert "mascot--flip" not in draw('{% mascot "wave" %}')


def test_a_kit_with_a_left_facing_drawing_uses_it_for_right_to_left_and_never_mirrors_it(
    replace_kit,
):
    replace_kit(replacement(left_facing=True))
    with translation.override("he"):
        html = draw('{% mascot "wave" %}')
    assert "hero-wave-left.png" in html and "mascot--flip" not in html
    with translation.override("en"):
        assert "hero-wave.png" in draw('{% mascot "wave" %}')


def test_the_style_sheet_mirrors_a_flipped_picture():
    assert re.search(r"\.mascot--flip\s*\{[^}]*transform:\s*scaleX\(-1\)", CSS)


def test_every_left_facing_drawing_keeps_the_globe_and_the_letters_unmirrored():
    """Only the body, cape and extras are turned; the globe (Americas) and the BV monogram are placed again, not flipped."""
    folder = Path(__file__).resolve().parents[3] / "static" / kit.FOLDER
    for key, entry in kit.settings()["poses"].items():
        left = (folder / entry["rtl"]).read_text(encoding="utf-8")
        right = (folder / entry["file"]).read_text(encoding="utf-8")
        assert FLIPPED in left and FLIPPED not in right, key
        for kept in ('<g id="head"', '<g id="monogram"'):
            inside = left.split(kept)[1]
            assert FLIPPED not in inside.split("</g>")[0], (key, kept)


def test_nothing_moves_unless_the_visitor_has_not_asked_for_less_motion():
    inside, outside = block(CSS, "@media (prefers-reduced-motion: no-preference)")
    assert "animation: mascot-float" in inside
    assert "animation" not in outside and "transition" not in outside


def test_the_float_leaves_transform_alone_so_the_mirror_survives_it():
    keyframes, _rest = block(CSS, "@keyframes mascot-float")
    assert "translate:" in keyframes and "transform" not in keyframes


@pytest.mark.django_db
def test_the_style_guide_shows_every_pose_in_all_four_modes(client, style_staff):
    client.force_login(style_staff)
    html = client.get(reverse("core:styleguide")).content.decode()
    for key in kit.keys():
        assert html.count(f'data-pose="{key}"') == 4, key
        assert html.count(f"/{key}.svg") == 2 and html.count(f"/{key}-rtl.svg") == 2, key
