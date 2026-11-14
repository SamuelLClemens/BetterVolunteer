"""Other opportunities (R1a): both data files are valid, the two switches ship ON by the owner's decision of 2026-11-14 and hide the page when both are off (404, no sitemap entry, no link), and with a switch on each market sees only its own platforms and national days, expired days drop out and every link opens the source's own page in a new tab."""

import json
from datetime import date

import pytest
from django.test import override_settings

from apps.core import languages, markets
from apps.pages import elsewhere

TODAY = date(2026, 11, 10)


def switch(monkeypatch, links=None, days=None):
    """Turn a switch on for one test, on a copy of the real data."""
    if links is not None:
        kept_links = {**json.loads(elsewhere.LINKS.read_text("utf-8")), "enabled": links}
        monkeypatch.setattr(elsewhere, "_links", lambda: kept_links)
    if days is not None:
        kept_days = {**json.loads(elsewhere.DAYS.read_text("utf-8")), "enabled": days}
        monkeypatch.setattr(elsewhere, "_days", lambda: kept_days)


def test_both_switches_ship_on_by_the_owners_decision_and_name_their_legal_item():
    assert elsewhere._links()["enabled"] is True and elsewhere._links()["legal_item"] == 60
    assert elsewhere._days()["enabled"] is True and elsewhere._days()["legal_item"] == 59
    assert elsewhere.is_open()


def test_every_entry_has_a_date_link_expiry_market_and_a_line_in_each_live_language():
    data = json.loads(elsewhere.DAYS.read_text("utf-8"))
    assert data["days"], "the file lists at least one day"
    for entry in data["days"]:
        assert entry["link"].startswith("https://") and entry["source"]
        first = date.fromisoformat(entry["date"])
        last = date.fromisoformat(entry.get("through") or entry["date"])
        assert first <= last <= date.fromisoformat(entry["expires"]), entry["id"]
        assert entry["markets"] and set(entry["markets"]) <= set(markets.MARKETS)
        for field in ("title", "summary"):
            for code in languages.live_languages():
                assert entry[field].get(code), f"{entry['id']} {field} lacks {code}"
    ids = [entry["id"] for entry in data["days"]]
    assert len(ids) == len(set(ids))


def test_every_platform_has_a_name_link_and_a_line_in_each_live_language():
    data = json.loads(elsewhere.LINKS.read_text("utf-8"))
    assert set(data["markets"]) == set(markets.MARKETS)
    for market, entries in data["markets"].items():
        assert entries, market
        for entry in entries:
            assert entry["name"] and entry["link"].startswith("https://")
            assert all(entry["text"].get(code) for code in languages.live_languages())


@pytest.mark.django_db
def test_the_page_is_hidden_while_both_switches_are_off(client, monkeypatch):
    switch(monkeypatch, links=False, days=False)
    assert client.get("/en/other-opportunities/").status_code == 404
    assert "/other-opportunities/" not in client.get("/sitemap.xml").content.decode()
    for url in ("/en/", "/en/opportunities/"):
        assert "other-opportunities" not in client.get(url).content.decode()


@pytest.mark.django_db
def test_one_switch_is_enough_and_shows_only_its_own_part(client, monkeypatch):
    switch(monkeypatch, links=True, days=False)
    html = client.get("/en/other-opportunities/").content.decode()
    assert "Where to look" in html and "Coming up" not in html
    switch(monkeypatch, links=False, days=True)
    html = client.get("/en/other-opportunities/").content.decode()
    assert "Coming up" in html and "Where to look" not in html


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("market", "seen", "unseen"),
    [
        ("US", ["Idealist", "JustServe", "National Public Lands Day"], ["Ruach Tova"]),
        ("IL", ["Ruach Tova", "Good Deeds Day"], ["Idealist", "National Public Lands Day"]),
    ],
)
def test_a_visitor_sees_only_their_markets_platforms_and_days(
    client, monkeypatch, market, seen, unseen
):
    switch(monkeypatch, links=True, days=True)
    client.cookies[markets.COOKIE] = market
    html = client.get("/en/other-opportunities/").content.decode()
    assert all(name in html for name in seen)
    assert not any(name in html for name in unseen)
    assert "not by Better Volunteer" in html


@pytest.mark.django_db
def test_every_link_opens_the_sources_own_page_in_a_new_tab(client, monkeypatch):
    switch(monkeypatch, links=True, days=True)
    html = client.get("/en/other-opportunities/").content.decode()
    external = [line for line in html.split("<a ") if 'href="https://' in line.split(">")[0]]
    assert len(external) >= 4
    for anchor in external:
        head = anchor.split(">")[0]
        assert 'target="_blank"' in head and 'rel="noopener nofollow"' in head


def test_a_day_leaves_the_list_after_its_expiry(monkeypatch):
    switch(monkeypatch, days=True)
    titles = lambda today: [d.title for d in elsewhere.coming_up("US", "en", today)]  # noqa: E731
    assert "GivingTuesday" in titles(date(2026, 12, 1))
    assert "GivingTuesday" not in titles(date(2026, 12, 2))
    assert titles(date(2026, 11, 10))[0] == "GivingTuesday"  # soonest first
    assert elsewhere.coming_up("US", "en", date(2030, 1, 1)) == []


def test_a_switch_that_is_off_returns_nothing(monkeypatch):
    switch(monkeypatch, links=False, days=False)
    assert elsewhere.platforms("US", "en") == [] and elsewhere.coming_up("US", "en", TODAY) == []


@pytest.mark.django_db
def test_the_door_and_an_empty_explore_page_link_to_it_once_it_is_open(client, monkeypatch):
    switch(monkeypatch, links=True)
    with override_settings(LAUNCH_GATE_SECONDS=0):
        assert 'href="/en/other-opportunities/"' in client.get("/en/").content.decode()
        assert (
            'href="/en/other-opportunities/"' in client.get("/en/opportunities/").content.decode()
        )
    assert "/other-opportunities/" in client.get("/sitemap.xml").content.decode()


@pytest.mark.django_db
def test_a_broken_entry_is_refused(monkeypatch):
    bad = {
        "enabled": True,
        "markets": {"US": [{"name": "X", "link": "http://x.example", "text": {"en": "x"}}]},
    }
    monkeypatch.setattr(elsewhere, "_links", lambda: bad)
    with pytest.raises(ValueError, match="https"):
        elsewhere.platforms("US", "en")
