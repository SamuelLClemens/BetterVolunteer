"""CS1 instance mode (docs/MASTER-PLAN.md 6.1, 6.2): BV_COUNTRY decides the market, hides and ignores the switch and the cookie, and the data loader reads the country's file first. Unset, today's two-market behaviour holds (also proved by test_markets.py and test_market_defaults.py, unchanged)."""

import json

import pytest
from django.test import Client, RequestFactory
from django.urls import reverse

from apps.core import data, markets

pytestmark = pytest.mark.django_db


def request(accept="", cookie=None):
    made = RequestFactory().get("/en/", HTTP_ACCEPT_LANGUAGE=accept)
    if cookie:
        made.COOKIES["bv_market"] = cookie
    return made


@pytest.mark.parametrize("code", ["US", "IL"])
def test_an_instance_is_its_country_whatever_the_browser_and_the_cookie_say(settings, code):
    settings.BV_COUNTRY = code
    other = "IL" if code == "US" else "US"
    for accept in ("", "he-IL", "en-US", "ru"):
        assert markets.of(request(accept, cookie=other)) == code
    assert markets.chosen(request(cookie=other)) is None
    assert markets.default_market() == code and markets.others() == (other,)


def test_unset_keeps_both_markets(settings):
    settings.BV_COUNTRY = ""
    assert markets.others() == () and markets.default_market() == "US"
    assert markets.of(request("he-IL")) == "IL" and markets.of(request(cookie="IL")) == "IL"


def test_the_setting_refuses_a_country_that_is_not_served(monkeypatch):
    import importlib  # noqa: PLC0415

    from config.settings import base  # noqa: PLC0415

    monkeypatch.setenv("BV_COUNTRY", "fr")
    with pytest.raises(ValueError, match="BV_COUNTRY"):
        importlib.reload(base)
    monkeypatch.setenv("BV_COUNTRY", " il ")
    assert importlib.reload(base).BV_COUNTRY == "IL"
    monkeypatch.delenv("BV_COUNTRY")
    assert importlib.reload(base).BV_COUNTRY == ""


@pytest.mark.parametrize("code", ["US", "IL"])
def test_the_switch_is_hidden_and_a_press_sets_no_cookie(settings, code):
    other = "IL" if code == "US" else "US"
    settings.BV_COUNTRY = code
    client = Client()
    page = client.get("/en/").content.decode()
    assert 'class="market"' not in page and f'value="{other}"' not in page
    sent = client.post(reverse("market"), {"market": other, "next": "/en/"})
    assert sent.status_code == 302 and "bv_market" not in sent.cookies
    assert client.get("/en/").context["market"] == code


def test_unset_still_draws_the_switch_in_settings(settings):
    settings.BV_COUNTRY = ""
    assert 'class="market"' in Client().get("/en/settings/").content.decode()


def test_the_loader_reads_the_countrys_file_before_the_shared_one(settings, tmp_path, monkeypatch):
    shared = tmp_path / "shared.json"
    monkeypatch.setattr(data, "ROOT", tmp_path)
    (tmp_path / "countries" / "il").mkdir(parents=True)
    (tmp_path / "launch.json").write_text(json.dumps({"who": "shared"}))
    (tmp_path / "countries" / "il" / "launch.json").write_text(json.dumps({"who": "il"}))
    data._read.cache_clear()
    settings.BV_COUNTRY = ""
    assert data.load("launch") == {"who": "shared"} and data.load("launch", "IL") == {"who": "il"}
    settings.BV_COUNTRY = "IL"
    assert data.load("launch") == {"who": "il"}
    settings.BV_COUNTRY = "US"  # no US file: the shared one answers
    assert data.load("launch") == {"who": "shared"} and not shared.exists()
    data._read.cache_clear()


def test_the_shipped_core_files_load_for_both_countries():
    for name in ("markets", "languages", "launch"):
        for code in ("", "US", "IL"):
            assert isinstance(data.load(name, code), dict)
