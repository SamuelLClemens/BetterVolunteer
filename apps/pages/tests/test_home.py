"""Landing page tests: brand name per language, the slogan and the outcome line, the three doors, one closing action and no pilot wording."""

import pytest

from apps.core import launch


@pytest.mark.django_db
def test_english_landing_shows_the_slogan_the_outcome_line_and_the_doors(client):
    html = client.get("/en/").content.decode()
    for text in (
        "Better Volunteer",
        "Amplify Your Altruism",
        "A network of volunteers, nonprofits and businesses building stronger communities",
        "Volunteers",
        "Nonprofits",
        "Businesses",
        "Request an invitation",
    ):
        assert text in html
    assert "pilot" not in html.lower() and "How will you take part?" not in html


@pytest.mark.django_db
def test_the_slogan_is_the_headline_and_the_page_has_one_h1(client):
    html = client.get("/en/").content.decode()
    assert html.count("<h1") == 1
    assert '<h1 id="hero-title" class="hero-title">Amplify Your Altruism</h1>' in html


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["en", "he"])
def test_doors_lead_to_each_audience_in_the_same_language(client, code):
    html = client.get(f"/{code}/").content.decode()
    assert html.count('class="door for-') == 3
    # No market has days yet, so the volunteers' door leads to the waiting list (L3).
    for page in ("waitlist", "nonprofits", "businesses"):
        assert f'href="/{code}/{page}/' in html


@pytest.mark.django_db
def test_the_closing_band_is_one_action_and_log_in(client):
    html = client.get("/en/").content.decode()
    band = html.split('id="join"')[1].split("</section>")[0]
    assert band.count("btn btn-primary") == 1 and "Request an invitation" in band
    assert 'href="/en/login/"' in band and band.count("<p") == 1
    assert "Join the revolution" in band and "opens by invitation in the United States" in band


@pytest.mark.django_db
def test_the_guide_waves_beside_the_three_2018_headlines(client):
    html = client.get("/en/").content.decode()
    way = html.split('aria-labelledby="way-title"')[1].split("</section>")[0]
    assert 'data-pose="wave"' in way and "A new way to volunteer" in way
    for headline in (
        "Get more out of volunteering",
        "Reach more volunteers",
        "Do more for the community",
    ):
        assert f"<strong>{headline}</strong>" in way


@pytest.mark.django_db
@pytest.mark.parametrize("days", [True, False])
def test_the_hero_searches_only_when_there_are_days_to_find(client, monkeypatch, days):
    monkeypatch.setattr(launch.Gates, "days", property(lambda self: days))
    hero = client.get("/en/").content.decode().split('class="hero"')[1].split("</section>")[0]
    assert ('role="search"' in hero) is days
    assert ('href="/en/waitlist/?as=member"' in hero) is not days


@pytest.mark.django_db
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
@pytest.mark.django_db
def test_tagline_is_translated(client, code, tagline):
    assert tagline in client.get(f"/{code}/").content.decode()


@pytest.mark.django_db
def test_home_shows_the_crowd_hero_as_four_static_layers(client):
    html = client.get("/en/").content.decode()
    for layer in ("sky", "crowd-mid", "crowd-dark", "crowd-black"):
        assert f"pages/img/hero-{layer}-960.webp" in html
        assert f"pages/img/hero-{layer}-1440.webp" in html
    assert 'class="hero-art" aria-hidden="true"' in html
    assert "local/hero.jpg" not in html
