"""The Israel-facing globe (slice IL globe, switch `il_globe` in data/mascot.json, OFF as shipped): with the switch OFF every page names today's pictures on every instance; with it ON only the Israeli instance (BV_COUNTRY=IL) changes, in its four poses and the header logo mark, and the words for the pictures stay the same; the drawing script is deterministic and draws land and sea only."""

import copy
import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from django.template import Context, Template
from django.utils import translation

from apps.mascot import kit

from .conftest import POSES, draw

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "static" / kit.FOLDER
COUNTRIES = ("", "US", "IL")
LOGO = "/static/core/img/logo-interim-96.png"


def script():
    spec = importlib.util.spec_from_file_location(
        "make_il_globe", ROOT / "scripts" / "make_il_globe.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def shipped():
    return copy.deepcopy(kit.settings())


@pytest.fixture
def switch(monkeypatch, shipped):
    """`switch(True)`: the same data file as shipped with the Israel-facing globe turned on."""

    def apply(on):
        data = copy.deepcopy(shipped)
        data["il_globe"]["enabled"] = on
        monkeypatch.setattr(kit, "settings", lambda: data)

    return apply


def seen(language="en"):
    """Everything a page can ask the kit for: each pose's address, mirror flag and words, and the header mark."""
    with translation.override(language):
        return (
            [(p.url, p.alt, p.mirrored) for p in (kit.pose(key) for key in POSES)],
            Template(
                "{% load mascot static %}{% static 'core/img/logo-interim-96.png' as l %}{% brand_mark l %}"
            )
            .render(Context())
            .strip(),
        )


def test_the_switch_ships_off_and_the_shipped_kit_names_every_picture(shipped):
    entry = shipped["il_globe"]
    assert entry["enabled"] is False and (FOLDER / entry["mark"]).is_file()
    for key in POSES:
        for name in shipped["poses"][key]["il"].values():
            assert (FOLDER / name).is_file(), (key, name)


@pytest.mark.parametrize("language", ["en", "he"])
def test_with_the_switch_off_every_instance_names_exactly_todays_pictures(
    settings, switch, language
):
    switch(False)
    results = {}
    for country in COUNTRIES:
        settings.BV_COUNTRY = country
        results[country] = seen(language)
    assert results[""] == results["US"] == results["IL"]
    urls = [url for url, _alt, _mirrored in results["IL"][0]]
    assert all("-il" not in url for url in urls) and results["IL"][1] == LOGO


@pytest.mark.parametrize("language", ["en", "he"])
def test_with_the_switch_on_only_the_israeli_instance_changes(settings, switch, language):
    switch(False)
    settings.BV_COUNTRY = "IL"
    before = seen(language)
    switch(True)
    for country in ("", "US"):
        settings.BV_COUNTRY = country
        assert seen(language) == before  # the US site and the plain instance never change
    settings.BV_COUNTRY = "IL"
    after = seen(language)
    assert after != before
    for (old_url, old_alt, _), (new_url, new_alt, _) in zip(before[0], after[0], strict=True):
        assert "-il" in new_url and new_url != old_url
        assert new_alt == old_alt  # the words for the picture do not change
    assert after[1] == "/static/brand/mascot/mark-il.svg"


def test_the_israeli_pictures_follow_the_reading_direction(settings, switch):
    switch(True)
    settings.BV_COUNTRY = "IL"
    with translation.override("en"):
        assert kit.pose("wave").url.endswith("/wave-il.svg")
    with translation.override("he"):
        pose = kit.pose("wave")
    assert pose.url.endswith("/wave-il-rtl.svg") and not pose.mirrored


def test_the_tag_and_the_header_use_the_same_kit(settings, switch):
    switch(True)
    settings.BV_COUNTRY = "IL"
    assert "/wave-il.svg" in draw('{% mascot "wave" %}')
    assert 'alt="Better Volunteer, the globe-headed superhero, waves hello."' in draw(
        '{% mascot "wave" %}'
    )


@pytest.mark.django_db
def test_a_real_page_changes_its_header_mark_only_on_the_israeli_instance(client, settings, switch):
    pages = {}
    for on in (False, True):
        switch(on)
        for country in ("US", "IL"):
            settings.BV_COUNTRY = country
            pages[(on, country)] = client.get("/", follow=True).content.decode()
    assert "logo-interim-96.png" in pages[(False, "US")] == pages[(True, "US")]
    assert pages[(False, "IL")].count("logo-interim-96.png") >= 1
    assert "mark-il.svg" in pages[(True, "IL")] and "mark-il.svg" not in pages[(False, "IL")]


def test_a_mark_missing_from_the_manifest_keeps_todays_logo(settings, switch, monkeypatch):
    switch(True)
    settings.BV_COUNTRY = "IL"

    def refuse(path):
        raise ValueError(path)

    monkeypatch.setattr(kit, "static", refuse)
    assert kit.mark(LOGO) == LOGO


def test_the_shipped_pictures_are_what_the_script_draws_and_it_is_deterministic(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    module = script()
    module.draw_all(first, module.ROOT / "static/brand/logo-small-black-body-red-cape.svg")
    module.draw_all(second, module.ROOT / "static/brand/logo-small-black-body-red-cape.svg")
    names = sorted(p.name for p in first.iterdir())
    assert names == sorted(
        [f"{k}-il{s}.svg" for k in POSES for s in ("", "-rtl")] + ["mark-il.svg"]
    )
    for name in names:
        text = (first / name).read_text(encoding="utf-8")
        assert text == (second / name).read_text(encoding="utf-8")
        assert text == (FOLDER / name).read_text(encoding="utf-8"), (
            name
        )  # regenerate when this fails
        root = ET.fromstring(text)  # noqa: S314  (the repository's own files)
        assert not [e for e in root.iter() if e.tag.endswith(("text", "tspan"))], name


def test_the_coast_is_recorded_as_public_domain():
    import json

    cut = json.loads((ROOT / "scripts/il_globe_coast.json").read_text(encoding="utf-8"))
    assert "Natural Earth" in cut["source"] and "public domain" in cut["source"]
    assert len(cut["rings"]) > 20
