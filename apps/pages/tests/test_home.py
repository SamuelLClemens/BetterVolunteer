"""Landing page tests: brand name per language, translated tagline, the three doors and the pilot note."""

import pytest


def test_english_landing_shows_tagline_doors_and_pilot_note(client):
    html = client.get("/en/").content.decode()
    for text in (
        "Better Volunteer",
        "Amplify Your Altruism",
        "How will you take part?",
        "Volunteers",
        "Nonprofits",
        "Businesses",
        "accounts are by invitation",
    ):
        assert text in html


@pytest.mark.parametrize("code", ["en", "he"])
def test_doors_lead_to_each_audience_in_the_same_language(client, code):
    html = client.get(f"/{code}/").content.decode()
    assert html.count('class="door for-') == 3
    for page in ("opportunities", "nonprofits", "businesses"):
        assert f'href="/{code}/{page}/"' in html


def test_hebrew_home_uses_the_hebrew_name(client):
    assert "עדיף להתנדב" in client.get("/he/").content.decode()


@pytest.mark.parametrize(
    ("code", "tagline"),
    [
        ("es", "Amplifica tu altruismo"),
        ("ru", "Усильте свой альтруизм"),
        ("fr", "Amplifiez votre altruisme"),
        ("ar", "عزّز إيثارك"),
    ],
)
def test_tagline_is_translated(client, code, tagline):
    assert tagline in client.get(f"/{code}/").content.decode()


def test_home_shows_the_crowd_hero_from_static_files(client):
    html = client.get("/en/").content.decode()
    assert "pages/img/hero-crowd.jpg" in html
    assert "pages/img/hero-crowd-960.jpg" in html
    assert "local/hero.jpg" not in html
