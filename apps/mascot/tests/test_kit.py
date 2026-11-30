"""The shipped kit (TR2): the data file names the character and the first four poses; every pose has a picture in static/brand/mascot/, words for the picture (alt text) in every language and a credit; the folder holds nothing the data file does not name; the pictures are plain, small SVG files; the tag draws one picture and fails safe."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from django.conf import settings
from django.utils import translation

from apps.core import data as core_data
from apps.mascot import kit

from .conftest import draw, replacement

FOLDER = Path(__file__).resolve().parents[3] / "static" / kit.FOLDER
FIRST_FOUR = {"wave", "cheer", "think", "point"}
BANNED = (
    "<script",
    "onload",
    "onclick",
    "<image",
    "href=",
    "<foreignObject",
    "<style",
    "@import",
    "url(http",
)


def poses():
    return kit.settings()["poses"]


def test_the_kit_is_on_and_holds_the_first_four_poses():
    assert kit.enabled() and kit.settings()["name"].strip()
    assert FIRST_FOUR <= set(poses())
    assert kit.keys() == list(poses())


def test_every_pose_has_a_picture_words_for_it_and_a_credit():
    for key, entry in poses().items():
        assert (FOLDER / entry["file"]).is_file(), key
        if entry.get("rtl"):
            assert (FOLDER / entry["rtl"]).is_file(), key
        assert "%(name)s" in entry["alt"]["label"] and entry["alt"]["label"].strip(), key
        assert entry["credit"].strip(), key


def test_the_folder_holds_only_what_the_data_file_names():
    named = {
        name for entry in poses().values() for name in (entry["file"], entry.get("rtl")) if name
    }
    named |= {  # the Israel-facing globe's pictures (switch OFF as shipped) and its header mark
        name
        for entry in poses().values()
        for name in (entry.get("il", {}).get("file"), entry.get("il", {}).get("rtl"))
        if name
    }
    named.add(kit.settings()["il_globe"]["mark"])
    assert {p.name for p in FOLDER.iterdir() if not p.name.startswith(".")} == named


def test_the_pictures_are_plain_small_svg_files():
    files = sorted(FOLDER.glob("*.svg"))
    assert len(files) >= 2 * len(FIRST_FOUR)
    for path in files:
        text = path.read_text(encoding="utf-8")
        root = ET.fromstring(text)  # noqa: S314  (the repository's own files, not untrusted data)
        assert root.tag.endswith("svg") and path.stat().st_size < 40_000, path.name
        assert not [word for word in BANNED if word in text], path.name


@pytest.mark.parametrize("code", [code for code, _name in settings.LANGUAGES])
def test_every_pose_has_alt_text_in_every_language(code):
    with translation.override(code):
        character = kit.name()
        assert character
        for key in poses():
            alt = kit.pose(key).alt
            assert alt.strip() and character in alt, (code, key)


def test_the_hebrew_words_are_translated_and_carry_the_hebrew_name():
    with translation.override("he"):
        alt = kit.pose("wave").alt
    assert alt.startswith("עדיף להתנדב,") and "waves" not in alt


def test_the_tag_draws_one_picture_with_its_words_and_its_size():
    html = draw('{% mascot "wave" %}')
    assert html.count("<img") == 1 and 'src="/static/brand/mascot/wave.svg"' in html
    assert 'alt="Better Volunteer, the globe-headed superhero, waves hello."' in html
    assert 'width="200" height="200" data-pose="wave"' in html and "mascot--md" in html


def test_sizes_come_in_three_and_anything_else_is_medium():
    assert "mascot--sm" in draw('{% mascot "wave" "sm" %}') and "mascot--lg" in draw(
        '{% mascot "wave" "lg" %}'
    )
    assert "mascot--md" in draw('{% mascot "wave" "huge" %}')


def test_a_pose_the_kit_does_not_hold_draws_nothing():
    assert draw('{% mascot "no-such-pose" %}') == ""


def test_the_poses_are_listed_for_the_style_guide():
    assert draw('{% mascot_poses as names %}{{ names|join:"," }}').split(",")[:4] == [
        "wave",
        "cheer",
        "think",
        "point",
    ]


def test_the_switch_hides_the_character_everywhere(replace_kit):
    replace_kit({**replacement(), "enabled": False})
    assert draw('{% mascot "wave" %}') == "" and kit.keys() == []


def test_a_kit_that_forgot_the_words_still_gives_the_name(replace_kit):
    data = replacement()
    del data["poses"]["wave"]["alt"]
    replace_kit(data)
    assert 'alt="Captain Test"' in draw('{% mascot "wave" %}')


def test_the_israeli_instance_can_carry_its_own_data_file_with_no_code_change(
    tmp_path, monkeypatch, settings
):
    """The globe on the Israeli site is still open; when it is decided, `data/countries/il/mascot.json` and new files in the folder are enough."""
    (tmp_path / "countries" / "il").mkdir(parents=True)
    (tmp_path / "mascot.json").write_text(json.dumps(replacement(name="Shared")), encoding="utf-8")
    (tmp_path / "countries" / "il" / "mascot.json").write_text(
        json.dumps(replacement(name="Israeli")), encoding="utf-8"
    )
    monkeypatch.setattr(core_data, "ROOT", tmp_path)
    settings.BV_COUNTRY = "IL"
    assert kit.settings()["name"] == "Israeli"
    settings.BV_COUNTRY = ""
    assert kit.settings()["name"] == "Shared"


def test_a_file_missing_from_the_static_manifest_shows_nothing_instead_of_breaking_the_page(
    monkeypatch,
):
    def refuse(path):
        raise ValueError(f"Missing staticfiles manifest entry for '{path}'")

    monkeypatch.setattr(kit, "static", refuse)
    assert draw('{% mascot "wave" %}') == ""
