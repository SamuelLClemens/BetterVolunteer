"""BV-CTRY1: on a one-country site the other country is named or linked nowhere except the country map that is the last block of Settings. Every public page, and what a crawl from them reaches, signed out and signed in, is rendered in each instance mode and searched for the other country's name and host."""

import re
from collections import deque

import pytest

from apps.core import markets
from apps.events.tests.conftest import make_day

pytestmark = [pytest.mark.django_db, pytest.mark.shipped_bridge]

# What names the other country, by site: its name in English and Hebrew, its own host, and its words (BV-SEP1).
# "USA" is the live American site (BV_COUNTRY unset, the shipped data/bridge.json); "US" and "IL" are instances.
# The Hebrew word for a nonprofit, עמותה, is not on this list: the owner keeps it on the American site (2026-12-20, BV-LANG4), because
# it is the ordinary Hebrew word and names no country. The English "amuta" stays listed. Nothing else is exempt.
_ISRAEL = r"Israel|il\.bettervolunteer\.org|ישראל|Jerusalem|ירושלים|\bamuta\b|₪|\bNIS\b"
_USA = (
    r"United States|(?-i:\bUSA\b)|(?<![\w.])bettervolunteer\.org|ארצות הברית|ארה\"ב|American|אמריקאי"
    r"|(?-i:\bEIN\b|\bIRS\b)|\$|\bUS\$"
)
OTHER = {
    "USA": re.compile(_ISRAEL, re.I),
    "US": re.compile(_ISRAEL, re.I),
    "IL": re.compile(_USA, re.I),
}
MAP = re.compile(r'<section class="panel settings-map".*?</section>', re.S)
# Copy that names both countries: none is allowed any more (BV-SEP1).
KNOWN_COPY = ()
STARTS = (
    "/{lang}/",
    "/{lang}/nonprofits/",
    "/{lang}/businesses/",
    "/{lang}/levels/",
    "/{lang}/plans/",
    "/{lang}/privacy/",
    "/{lang}/about/",
    "/{lang}/terms/",
    "/{lang}/accessibility/",
    "/{lang}/contact/",
    "/{lang}/opportunities/",
    "/{lang}/find/",
    "/{lang}/jobs/",
    "/{lang}/perks/",
    "/{lang}/donate/",
    "/{lang}/impact/",
    "/{lang}/login/",
    "/{lang}/countries/",
    "/{lang}/settings/",
    "/{lang}/waitlist/",
    "/{lang}/no-such-page/",
)
SKIP = ("/logout", "/market/", "/export", "/delete", "/admin", "/media/", "/static/", "/sitemap")


def _set_mode(settings, mode):
    settings.BV_COUNTRY = "" if mode == "USA" else mode


def _languages(mode):
    """Every language the market offers, live or draft (BV-LANG4: the menu list left Hebrew out of the American crawl while it was a draft)."""
    market = "US" if mode == "USA" else mode
    return markets.offered(market)


def _scrub(html):
    html = MAP.sub("", html)
    for sentence in KNOWN_COPY:
        html = html.replace(sentence, "")
    # The page's own head carries the site's address in links and tags; only words and the other host matter here.
    return html


FULL_CRAWL = (
    "en",
    "he",
)  # the other languages are crawled from the start pages and one link deep, to keep the run short


def _crawl(client, mode, lang, limit=None):
    """Render the start pages and the same-site pages they link to, up to `limit`; returns {path: scrubbed html}."""
    limit = limit or (160 if lang in FULL_CRAWL else 30)
    seen, pages = set(), {}
    queue = deque(path.format(lang=lang) for path in STARTS)
    while queue and len(pages) < limit:
        path = queue.popleft()
        if path in seen or any(part in path for part in SKIP) or not path.startswith(f"/{lang}/"):
            continue
        seen.add(path)
        response = client.get(path, follow=True)
        assert response.status_code < 500, f"{mode} {path} answered {response.status_code}"
        html = response.content.decode(errors="replace")
        pages[path] = _scrub(html)
        queue.extend(re.findall(rf'href="(/{lang}/[^"#?]*)', html))
    return pages


def _assert_clean(pages, mode, label=None):
    bad = {}
    for path, html in pages.items():
        found = OTHER[mode].findall(html)
        if found:
            bad[path] = sorted(set(found))
    assert not bad, f"{label or mode} site names the other country outside the country map: {bad}"


@pytest.mark.parametrize("mode", ["USA", "US", "IL"])
def test_the_other_country_shows_only_in_the_country_map(client, settings, org, volunteer, mode):
    _set_mode(settings, mode)
    make_day(org, title="Pantry shift")
    codes = _languages(mode)
    assert "en" in codes or mode == "IL"
    for lang in codes:
        pages = _crawl(client, mode, lang)
        assert len(pages) > (15 if lang in FULL_CRAWL else 10), (
            f"{mode} {lang}: only {len(pages)} pages reached"
        )
        _assert_clean(pages, mode, f"{mode}/{lang}")
    client.force_login(volunteer)
    for lang in codes:
        signed_in = _crawl(client, mode, lang)
        assert f"/{lang}/settings/" in signed_in
        _assert_clean(signed_in, mode, f"{mode}/{lang} signed in")


@pytest.mark.parametrize(
    ("mode", "name", "host"),
    [("USA", "Israel", "il."), ("US", "Israel", "il."), ("IL", "United States", "")],
)
def test_the_map_ends_settings_and_every_landing_page(
    client, settings, volunteer, mode, name, host
):
    _set_mode(settings, mode)
    for path in ("/en/settings/", "/en/", "/en/nonprofits/", "/en/businesses/"):
        for signed_in in (False, True):
            if signed_in:
                client.force_login(volunteer)
            elif path != "/en/settings/" and client.get(path).status_code != 200:
                continue
            response = client.get(path)
            if response.status_code != 200:  # a signed-in member's landing page is their home
                continue
            html = response.content.decode()
            assert html.count('class="panel settings-map"') == 1, path
            block = MAP.search(html).group(0)
            assert name in block and f'href="https://{host}bettervolunteer.org/"' in block
            assert "settings-map-list" in block and "<script" not in block
            after = html[html.index(block) + len(block) :].split("</main>")[0]
            assert "<section" not in after and "<form" not in after, path
        client.logout()


@pytest.mark.parametrize("mode", ["USA", "US", "IL"])
def test_no_country_switch_and_no_all_countries_link(client, settings, mode):
    _set_mode(settings, mode)
    html = client.get("/en/").content.decode()
    assert 'class="market"' not in html and "All countries" not in html


@pytest.mark.parametrize("mode", ["USA", "US", "IL"])
def test_the_forms_never_offer_the_other_country(client, settings, mode):
    _set_mode(settings, mode)
    own = "IL" if mode == "IL" else "US"
    other = "US" if mode == "IL" else "IL"
    for path in ("/en/waitlist/", "/en/join/", "/en/businesses/"):
        html = client.get(path, follow=True).content.decode()
        assert f'<option value="{other}"' not in html, path
    html = client.get("/en/waitlist/").content.decode()
    assert f'<option value="{own}"' in html
    posted = client.post(
        "/en/waitlist/",
        {
            "email": "x@example.com",
            "door": "member",
            "country": other,
            "language": "en",
            "consent": "on",
        },
    )
    assert posted.status_code == 200  # the form is shown again, nothing was kept


@pytest.mark.parametrize("mode", ["USA", "US", "IL"])
def test_sitemap_and_robots_name_only_this_country(client, settings, mode):
    _set_mode(settings, mode)
    other = "US" if mode == "IL" else "IL"
    sitemap = client.get("/sitemap.xml").content.decode()
    robots = client.get("/robots.txt").content.decode()
    assert "/countries/" not in sitemap
    assert f"/{other}" not in robots and f"/{other}/" not in sitemap


def test_the_countries_address_leads_to_settings_on_a_one_country_site(client, settings):
    for mode in ("USA", "US", "IL"):
        _set_mode(settings, mode)
        response = client.get("/en/countries/")
        assert response.status_code == 302 and response["Location"] == "/en/settings/"


def test_a_visitor_can_open_settings_and_the_button_is_a_plain_link(client, settings):
    settings.BV_COUNTRY = "IL"
    html = client.get("/en/").content.decode()
    assert 'href="/en/settings/"' in html and 'popovertarget="settings-menu"' not in html
    assert client.get("/en/settings/").status_code == 200


def test_the_guard_exempts_only_the_hebrew_word_for_nonprofit():
    """BV-LANG4 (owner, 2026-12-20): עמותה stays on the American site; every other Israel marker still fails the guard."""
    israel = OTHER["US"]
    assert not israel.search("עמותה")
    assert not israel.search("הקמת עמותה חדשה")
    for marker in (
        "ישראל",
        "ירושלים",
        "Israel",
        "amuta",
        "₪",
        "מספר עמותה ישראל",
        "il.bettervolunteer.org",
    ):
        assert israel.search(marker), marker
    with pytest.raises(AssertionError, match="names the other country"):
        _assert_clean({"/he/x/": "<p>עמותה בישראל</p>"}, "US")
    _assert_clean({"/he/x/": "<p>עמותה</p>"}, "US")


@pytest.mark.parametrize("mode", ["USA", "US"])
def test_the_american_crawl_reads_hebrew_pages_and_finds_the_word(client, settings, mode):
    """The crawl reaches Hebrew on the American site (it did not while Hebrew was a draft) and the page may say עמותה."""
    _set_mode(settings, mode)
    assert "he" in _languages(mode)
    pages = _crawl(client, mode, "he")
    assert len(pages) > 15
    _assert_clean(pages, mode, f"{mode}/he")
    assert any("עמותה" in html for html in pages.values())
