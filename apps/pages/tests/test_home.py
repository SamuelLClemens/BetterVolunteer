"""Home page tests: brand name per language, translated tagline, audience cards and the pilot note."""

import pytest


def test_english_home_shows_tagline_cards_and_pilot_note(client):
    html = client.get("/en/").content.decode()
    for text in (
        "Better Volunteer",
        "Amplify Your Altruism",
        "Volunteers",
        "Nonprofits",
        "Businesses",
    ):
        assert text in html
    assert "accounts are by invitation" in html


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


def test_archived_hero_is_never_served_outside_local_development(client):
    assert "local/hero.jpg" not in client.get("/en/").content.decode()
