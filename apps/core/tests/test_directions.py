"""The three looks of the member home (slice B6): staff only (anonymous visitors, members and any other letter get a 404), not indexed, the same content in all three looks, no inline style or script, tap targets and the sheets loaded only here."""

from pathlib import Path

import pytest
from django.urls import reverse

from apps.core import directions

CSS = Path(__file__).resolve().parents[3] / "static" / "css"
URLS = {key: reverse("core:look_direction", args=[key]) for key in "abc"}


@pytest.fixture
def staff(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("staff@example.com", is_staff=True))


def test_the_urls_are_the_ones_in_the_site_map():
    assert URLS == {k: f"/en/styleguide/directions/{k}/" for k in "abc"}


@pytest.mark.parametrize("key", "abc")
def test_anonymous_visitors_get_a_404(client, key):
    assert client.get(URLS[key]).status_code == 404


@pytest.mark.parametrize("key", "abc")
def test_a_member_who_is_not_staff_gets_a_404(client, django_user_model, key):
    client.force_login(django_user_model.objects.create_user("member@example.com"))
    assert client.get(URLS[key]).status_code == 404


def test_another_letter_gets_a_404_even_for_staff(client, staff):
    assert client.get("/en/styleguide/directions/d/").status_code == 404


@pytest.mark.parametrize("key", "abc")
def test_staff_see_the_look_and_it_is_not_indexed(client, staff, key):
    response = client.get(URLS[key])
    html = response.content.decode()
    assert response.status_code == 200 and response["X-Robots-Tag"] == "noindex"
    assert f"css/look-{key}.css" in html and 'content="noindex"' in html
    assert " style=" not in html and "<script" not in html


def test_every_look_has_the_same_content_in_the_same_order(client, staff):
    pages = [client.get(URLS[key]).content.decode() for key in "abc"]
    marks = [
        "Maya Example",
        "Find a day",
        "Your next volunteer day",
        "A thank-you near you",
        "First steps",
        "One year ago today",
        "You are caught up",
        "Rewards",
    ]
    for html in pages:
        positions = [html.index(mark) for mark in marks]
        assert positions == sorted(positions)
        assert html.count('class="lk-tile ') == 6 and html.count('<a href="#"') >= 5
        assert "Add to calendar" in html and "to Lemon" in html
    assert len(directions.THANK_YOUS) == 6


def test_the_look_sheets_are_loaded_only_by_these_pages():
    for sheet in ("look-base.css", "look-parts.css", "look-a.css", "look-b.css", "look-c.css"):
        assert (CSS / sheet).exists()
        template = Path(__file__).resolve().parents[1] / "templates" / "core" / "base.html"
        assert sheet not in template.read_text()
