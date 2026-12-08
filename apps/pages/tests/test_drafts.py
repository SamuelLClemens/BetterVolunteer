"""Hidden drafts of About, Terms and Privacy (BV-L1): off by default, so unreachable, unlinked and unlisted; on (in a test only) they carry the DRAFT mark and stay out of search."""

import re

import pytest

from apps.pages import drafts

PATHS = [f"/en/draft/{name}/" for name in drafts.NAMES]


def test_the_switch_ships_off():
    assert drafts.DRAFTS.exists()
    assert drafts._data()["enabled"] is False
    assert all(drafts.page(name) is None for name in drafts.NAMES)


@pytest.mark.django_db
@pytest.mark.parametrize("path", PATHS)
def test_off_the_page_is_a_404(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.django_db
def test_off_nothing_links_to_a_draft_or_lists_it(client):
    for page in (
        "/en/",
        "/en/privacy/",
        "/en/nonprofits/",
        "/en/businesses/",
        "/sitemap.xml",
        "/robots.txt",
    ):
        body = client.get(page).content.decode()
        assert "/draft/" not in body, page


@pytest.mark.django_db
@pytest.mark.parametrize("path", PATHS)
def test_off_other_languages_and_unknown_names_are_404(client, path):
    assert client.get(path.replace("/en/", "/he/")).status_code == 404
    assert client.get("/en/draft/accessibility/").status_code == 404


@pytest.fixture
def on(monkeypatch):
    data = dict(drafts._data(), enabled=True)
    monkeypatch.setattr(drafts, "_data", lambda: data)


@pytest.mark.django_db
@pytest.mark.parametrize("path", PATHS)
def test_on_the_page_shows_the_draft_mark_and_stays_out_of_search(client, on, path):
    response = client.get(path)
    assert response.status_code == 200
    html = response.content.decode()
    assert "DRAFT, not signed" in html
    assert "not reviewed by a lawyer" in html
    assert "noindex" in response["X-Robots-Tag"]
    assert chr(0x2014) not in html


@pytest.mark.django_db
def test_on_a_draft_is_still_not_linked_or_listed_and_other_languages_stay_closed(client, on):
    assert client.get("/he/draft/terms/").status_code == 404
    assert "/draft/" not in client.get("/en/").content.decode()
    assert "/draft/" not in client.get("/sitemap.xml").content.decode()


def test_every_choice_marker_in_the_text_is_listed_and_every_listed_choice_is_used():
    data = drafts._data()
    text = " ".join(
        [data["pages"][n]["lead"] for n in drafts.NAMES]
        + [p for n in drafts.NAMES for s in data["pages"][n]["sections"] for p in s["body"]]
    )
    used = set(re.findall(r"\[CHOICE ([A-Z]\d)\]", text))
    assert used == set(data["choices"])
