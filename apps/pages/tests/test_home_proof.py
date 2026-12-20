"""BV-UI-R2: the Home page shows the Impact page's own totals, only figures at or over the floor of 10 and at most three, or one honest "just starting" line with no number."""

import re

import pytest

from apps.measures import rules
from apps.measures.impact import Tile

pytestmark = pytest.mark.django_db


def fake_page(*cells):
    names = ("Verified volunteer hours", "Volunteer days done", "Nonprofits", "Active members")
    tiles = [Tile(str(i), names[i], cell) for i, cell in enumerate(cells)]
    return lambda country: {"country_name": "United States", "tiles": tiles}


def test_figures_over_the_floor_show_and_a_hidden_one_never_does(client, monkeypatch):
    monkeypatch.setattr(
        "apps.pages.views.impact_page",
        fake_page(rules.Cell("1403", "value"), rules.Cell("13", "value"), rules.count(4)),
    )
    html = client.get("/en/").content.decode()
    assert "Totals in United States" in html
    assert "1403" in html and "Verified volunteer hours" in html and "13" in html
    assert "Nonprofits" not in html.split('id="proof-title"')[1].split("</section>")[0]
    assert "just starting here" not in html
    assert "/en/impact/" in html


def test_at_most_three_figures_show(client, monkeypatch):
    cells = [rules.Cell(str(n), "value") for n in (21, 22, 23, 24)]
    monkeypatch.setattr("apps.pages.views.impact_page", fake_page(*cells))
    html = client.get("/en/").content.decode()
    strip = html.split('id="proof-title"')[1].split("</section>")[0]
    assert strip.count('class="proof-figure"') == 3 and ">24<" not in strip


def test_while_every_total_is_under_the_floor_one_honest_line_and_no_number(client, monkeypatch):
    monkeypatch.setattr(
        "apps.pages.views.impact_page", fake_page(rules.count(3), rules.count(0), rules.count(9))
    )
    html = client.get("/en/").content.decode()
    strip = html.split('id="proof-title"')[1].split("</section>")[0]
    assert "just starting here" in strip and "proof-figure" not in strip
    text = re.sub(r"<[^>]+>", "", strip)  # the words a visitor reads, not the tags
    assert not any(char.isdigit() for char in text)


def test_the_home_page_still_renders_when_the_counts_fail(client, monkeypatch):
    def broken(country):
        raise RuntimeError("the counts are down")

    monkeypatch.setattr("apps.pages.views.impact_page", broken)
    response = client.get("/en/")
    assert response.status_code == 200 and "proof-title" not in response.content.decode()


def test_each_door_has_a_decorative_guide_pose_and_none_while_the_kit_is_off(client, monkeypatch):
    html = client.get("/en/").content.decode()
    assert html.count('class="door-mark" aria-hidden="true"') == 3
    assert html.count('data-pose="') >= 3
    monkeypatch.setattr("apps.mascot.kit.enabled", lambda: False)
    off = client.get("/en/").content.decode()
    assert off.count('<img class="mascot') == 0 and off.count("door-who") == 3
