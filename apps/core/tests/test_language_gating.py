"""Language gating (L5a, docs/LAUNCH.md D3): data/languages.json is the one source of live languages; hreflang and the sitemap list only live ones, a draft language stays reachable with noindex, and the menu lists the drafts too while `menu_drafts` is on (owner, 2026-12-17; tests of that menu: test_language_menu.py) and only live ones with it off. scripts/check_i18n.py fails when a live language is below 100%."""

import importlib.util
import json
from pathlib import Path

import pytest
from django.conf import settings

from apps.core import languages, markets
from apps.core.tests.head import Head

ROOT = Path(settings.BASE_DIR)
pytestmark = pytest.mark.django_db


def load_guard():
    spec = importlib.util.spec_from_file_location("check_i18n", ROOT / "scripts" / "check_i18n.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_shipped_files_agree_and_only_english_is_live_until_l5b_has_translated_hebrew():
    shipped = json.loads((ROOT / "data" / "languages.json").read_text(encoding="utf-8"))[
        "languages"
    ]
    assert set(shipped) == {code for code, _name in settings.LANGUAGES}
    assert languages.live_languages() == ("en",)
    assert (
        shipped["he"]["status"] == "draft"
    )  # 100% translated since L5b wave 1; draft until a native review (the step that makes it live changes this line and the one above)
    for code in markets.MARKETS:
        offered = markets.offered(code)
        assert offered and all(lang in shipped for lang in offered)
    assert markets.offered("IL")[0] == "he" and markets.offered("US")[0] == "en"


def test_the_live_languages_follow_the_menu_order_of_the_settings(he_live):
    assert languages.live_languages() == ("en", "he")


def test_each_markets_menu_lists_its_own_live_languages_default_first(he_live, drafts_hidden):
    # Every market offers every language (owner, 2026-12-20): the US list is its own order, Hebrew included once it is live.
    assert markets.live_in("IL") == ("he", "en") and markets.live_in("US") == ("en", "he")
    assert markets.menu_languages("US", "en") == ("en", "he")
    assert markets.menu_languages("US", "he") == (
        "en",
        "he",
    )  # the page's own language stays listed
    assert markets.menu_languages("US", "fr") == ("en", "he")  # a draft one never does
    assert markets.default_language("IL") == "he" and markets.default_language("US") == "en"


def test_an_israeli_visitor_sees_hebrew_and_english_and_a_us_visitor_english(
    client, he_live, drafts_hidden
):
    client.cookies["bv_market"] = "IL"
    assert [a["code"] for a in client.get("/en/").context["alternates"]] == ["he", "en"]
    client.cookies["bv_market"] = "US"
    assert [a["code"] for a in client.get("/en/").context["alternates"]] == ["en", "he"]


def test_with_the_drafts_hidden_one_is_in_no_menu_even_on_its_own_page(client, drafts_hidden):
    context = client.get("/he/").context
    assert [a["code"] for a in context["alternates"]] == ["en"]
    html = client.get("/he/").content.decode()
    assert 'hreflang="he"' not in html  # the menu and the footer link each language with hreflang


def test_a_draft_language_stays_reachable_but_noindex_in_header_and_head(client):
    response = client.get("/he/")
    assert response.status_code == 200 and 'dir="rtl"' in response.content.decode()
    assert response["X-Robots-Tag"] == "noindex"
    head = Head(response.content.decode())
    assert head.meta["robots"] == "noindex" and head.link("canonical") is None
    assert not head.alternates()
    assert client.get("/he/privacy/")["X-Robots-Tag"] == "noindex"


def test_a_language_that_is_live_is_indexable(client, he_live):
    response = client.get("/he/")
    assert "X-Robots-Tag" not in response
    head = Head(response.content.decode())
    assert "robots" not in head.meta and head.link("canonical") == "http://testserver/he/"
    assert set(head.alternates()) == {"en", "he", "x-default"}


def test_robots_and_the_sitemap_never_name_a_draft_language_and_robots_lets_it_be_read(client):
    robots = client.get("/robots.txt").content.decode()
    assert (
        "Disallow: /he/" not in robots and "Disallow: /fr/" not in robots
    )  # the noindex must be readable
    sitemap = client.get("/sitemap.xml").content.decode()
    assert "/en/" in sitemap
    for code, _name in settings.LANGUAGES:
        if code != "en":
            assert f"/{code}/" not in sitemap and f'hreflang="{code}"' not in sitemap


def test_a_page_with_no_language_in_its_address_is_never_sent_to_a_draft_language(client):
    for accept in ("he", "fr, de;q=0.8", "ar-EG,ar;q=0.9", "zh-CN,zh;q=0.9"):
        assert client.get("/", HTTP_ACCEPT_LANGUAGE=accept)["Location"] == "/en/"


def test_an_israeli_browser_with_hebrew_live_is_sent_to_hebrew_a_us_one_to_english(client, he_live):
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="he-IL,he;q=0.9,en;q=0.5")["Location"] == "/he/"
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")["Location"] == "/en/"
    # nothing in the list is live: the market of the cookie decides (Israel's first live language)
    client.cookies["bv_market"] = "IL"
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="fr")["Location"] == "/he/"


# The guard (scripts/check_i18n.py) --------------------------------------------------------------

GOOD_MARKETS = {"default": "US", "markets": {"US": {"languages": ["en", "es"]}}}


def run_guard(languages_data, pending, markets_data=GOOD_MARKETS):
    codes = list(markets_data["markets"])
    docs = {
        "data/languages.json": json.dumps({"languages": languages_data}),
        "data/markets.json": json.dumps({"default": markets_data["default"], "markets": codes}),
    }
    for code, entry in markets_data["markets"].items():  # CS4: one file for each market
        docs[f"data/countries/{code.lower()}/market.json"] = json.dumps(entry)
    return load_guard().check_languages(docs.__getitem__, list(docs), pending)


def test_the_guard_fails_when_a_live_language_is_below_100_percent():
    data = {"en": {"status": "live"}, "he": {"status": "live", "reviewed_on": "2026-12-01"}}
    errors = run_guard(data | {"es": {"status": "draft"}}, {"he": 3})
    assert any("he is live but 3 strings" in error for error in errors)
    assert run_guard(data | {"es": {"status": "draft"}}, {"he": 0}) == []


def test_a_draft_language_may_be_untranslated_but_a_live_one_needs_its_review_date():
    draft = {"en": {"status": "live"}, "es": {"status": "draft"}, "he": {"status": "draft"}}
    assert run_guard(draft, {"he": 1323, "es": 1662}) == []
    unreviewed = {"en": {"status": "live"}, "es": {"status": "live"}}
    assert any("without reviewed_on" in error for error in run_guard(unreviewed, {"es": 0}))


def test_the_guard_checks_the_two_files_agree():
    live_en = {"en": {"status": "live"}, "es": {"status": "draft"}}
    assert any(
        "must be live" in e
        for e in run_guard({"en": {"status": "draft"}, "es": {"status": "draft"}}, {})
    )
    assert any(
        "must be live or draft" in e for e in run_guard(live_en | {"es": {"status": "soon"}}, {})
    )
    unknown = {"default": "US", "markets": {"US": {"languages": ["en", "klingon"]}}}
    assert any("does not list" in e for e in run_guard(live_en, {}, unknown))
    assert any(
        "has no catalogue" in e for e in run_guard(live_en | {"xx": {"status": "draft"}}, {})
    )
    assert any(
        "default must be" in e for e in run_guard(live_en, {}, {"default": "FR", "markets": {}})
    )


def test_the_guard_runs_on_the_real_catalogues_and_passes():
    guard = load_guard()
    files = [str(p.relative_to(ROOT)) for p in ROOT.glob("apps/*/locale/*/LC_MESSAGES/django.po")]
    files += ["data/languages.json", "data/markets.json"]
    files += [f"data/countries/{code}/market.json" for code in ("us", "il")]
    errors, _note = guard.check_i18n(
        files, lambda rel: (ROOT / rel).read_text(encoding="utf-8"), False
    )
    assert errors == []
