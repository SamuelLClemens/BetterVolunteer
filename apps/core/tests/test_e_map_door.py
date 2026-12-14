"""Package E, the map door: with `map_enabled` off the Countries page has no map; on, it draws one self-hosted picture (no script, no inline style, no request of its own) with a ring for each live country linking to its own host, or to this site's home on this country's own site, left to right on a Hebrew page too; the generated land file is what scripts/make_world_map.py writes."""

import importlib.util
import re
from dataclasses import replace
from pathlib import Path

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.core import bridge, data

pytestmark = pytest.mark.django_db
ROOT = Path(__file__).resolve().parents[3]
SITES = {"US": "https://bettervolunteer.org/", "IL": "https://il.bettervolunteer.org/"}


@pytest.fixture
def on(monkeypatch):
    shipped = bridge.settings()
    monkeypatch.setattr(bridge, "settings", lambda: replace(shipped, map_enabled=True))


def page(path="/en/countries/", **extra):
    response = Client().get(path, **extra)
    assert response.status_code == 200
    return response.content.decode()


def the_map(html):
    return html.split('<figure class="world-map"')[1].split("</figure>")[0]


def rings(html):
    return re.findall(r'<a href="([^"]*)" tabindex="-1" class="wm-site">', the_map(html))


def test_with_the_switch_off_there_is_no_map():
    html = page()
    assert 'class="world-map"' not in html and "worldmap.css" not in html


def test_the_two_country_site_draws_a_ring_for_each_live_country(on, settings):
    settings.BV_COUNTRY = ""
    html = page()
    assert html.count('class="world-map"') == 1 and "worldmap.css" in html
    assert sorted(rings(html)) == sorted(SITES.values())
    assert "Live now: United States, Israel. Every other country: not yet." in html


@pytest.mark.parametrize("code", ["US", "IL"])
def test_on_a_countrys_own_site_its_ring_is_the_home_page(on, settings, code):
    settings.BV_COUNTRY = code
    other = "IL" if code == "US" else "US"
    assert sorted(rings(page("/en/settings/"))) == sorted(
        ["/en/", SITES[other]]
    )  # BV-CTRY1: Settings holds it


def test_the_map_is_a_picture_with_no_script_style_or_request_of_its_own(on):
    drawing = the_map(page())
    assert (
        "<script" not in drawing
        and "style=" not in drawing
        and " on" not in drawing.lower().replace(" one", "")
    )
    assert "http" not in drawing.replace(SITES["US"], "").replace(SITES["IL"], "")
    assert 'aria-hidden="true"' in drawing and 'focusable="false"' in drawing
    assert drawing.count('tabindex="-1"') == len(rings(page()))  # keyboards use the cards


def test_the_hebrew_page_keeps_the_drawing_left_to_right(on, settings):
    settings.BV_COUNTRY = "IL"
    html = page("/he/settings/")
    assert '<html lang="he" dir="rtl"' in html
    assert '<div class="world-map-frame" dir="ltr">' in the_map(html)


def test_the_map_reads_nothing_from_the_database(settings, monkeypatch):
    settings.BV_COUNTRY = "US"
    client = Client()
    shipped = bridge.settings()
    monkeypatch.setattr(bridge, "settings", lambda: replace(shipped, sites={}))
    client.get("/en/settings/")
    with CaptureQueriesContext(connection) as without:
        client.get("/en/settings/")
    monkeypatch.setattr(bridge, "settings", lambda: shipped)
    with CaptureQueriesContext(connection) as with_map:
        assert "wm-ring" in client.get("/en/settings/").content.decode()
    assert len(with_map) == len(without)


def test_a_bad_host_in_the_table_draws_no_ring_for_it(on, settings, monkeypatch):
    settings.BV_COUNTRY = "US"
    real = data.load
    monkeypatch.setattr(
        data,
        "load",
        lambda name, country=None: (
            {**real(name, country), "host": "evil.example.com/x"}
            if (name, country) == ("market", "IL")
            else real(name, country)
        ),
    )
    assert rings(page("/en/settings/")) == ["/en/"]


def test_the_land_file_is_what_the_script_writes(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "make_world_map", ROOT / "scripts" / "make_world_map.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    out = tmp_path / "land.html"
    monkeypatch.setattr(script, "OUT", out)
    monkeypatch.setattr(script, "ROOT", tmp_path)
    script.main()
    shipped = ROOT / "apps" / "core" / "templates" / "core" / "_world_land.html"
    assert out.read_text(encoding="utf-8") == shipped.read_text(encoding="utf-8")


@pytest.mark.shipped_bridge
@pytest.mark.parametrize("path", ["/en/", "/en/nonprofits/", "/en/businesses/"])
def test_every_page_that_draws_the_map_links_its_stylesheet(path):
    """BV-UI4: without worldmap.css the home, nonprofit and business pages drew the map as black blobs."""
    html = page(path)
    assert 'class="world-map"' in html and "worldmap.css" in html
