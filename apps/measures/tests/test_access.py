"""Who may open the measures page: staff only. A visitor, a member and a member on another language's address get the same 404 a missing page gets, the shipped switch is ON (the owner's decision of 2026-11-17), and the page is in no sitemap or robots file."""

from pathlib import Path

import pytest
from django.urls import reverse

from apps.measures import config

URL = "/en/measures/"
SITE_MAP = Path(__file__).resolve().parents[3] / "docs" / "SITEMAP.md"


def test_the_url_is_the_one_in_the_site_map():
    assert reverse("measures:staff") == URL
    assert "`/measures/`" in SITE_MAP.read_text(encoding="utf-8")


def test_the_shipped_switch_is_on():
    assert config.settings().enabled is True


def test_a_visitor_gets_the_404_a_missing_page_gets(client, on):
    response = client.get(URL)
    missing = client.get("/en/no-such-page-here/")
    assert response.status_code == 404
    assert missing.status_code == 404
    assert b"Measures" not in response.content


def test_a_member_who_is_not_staff_gets_a_404(client, member, on):
    response = client.get(URL)
    assert response.status_code == 404
    assert b"Measures" not in response.content


def test_the_hebrew_address_answers_the_same_way(client, member, on):
    assert client.get("/he/measures/").status_code == 404


def test_staff_get_a_404_while_the_switch_is_off(client, staff, off):
    assert client.get(URL).status_code == 404


def test_staff_open_the_page_when_the_switch_is_on(client, staff, on):
    response = client.get(URL)
    assert response.status_code == 200
    assert response["X-Robots-Tag"] == "noindex"
    assert "no-store" in response["Cache-Control"]


@pytest.mark.django_db
def test_the_page_is_in_no_sitemap_and_no_robots_file(client):
    assert b"measures" not in client.get("/sitemap.xml").content
    assert b"measures" not in client.get("/robots.txt").content
