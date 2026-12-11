"""BV-CTRY1: on a one-country site the other country is named or linked nowhere except the country map that is the last block of Settings. Every public page, and what a crawl from them reaches, signed out and signed in, is rendered in each instance mode and searched for the other country's name and host."""

import re
from collections import deque

import pytest

from apps.events.tests.conftest import make_day

pytestmark = pytest.mark.django_db

# What names the other country, by instance mode: its name in English and Hebrew, and its own host.
OTHER = {
    "US": re.compile(r"Israel|il\.bettervolunteer\.org|ישראל", re.I),
    "IL": re.compile(r"United States|\bUSA\b|(?<![\w.])bettervolunteer\.org", re.I),
}
MAP = re.compile(r'<section class="panel settings-map".*?</section>', re.S)
# Copy that names both countries and is the owner's to decide (OWNER DESK, BV-CTRY1): the exact sentences, nothing wider.
KNOWN_COPY = (
    "Opening by invitation in Israel and the United States.",  # the home page's description
    "Better Volunteer opens by invitation in Israel and the United States",  # the home page's invitation card
    "We are opening in Israel and the United States a few spots at a time.",  # the waiting list's intro and description
    '<option value="IL">Israel</option>',  # the waiting list's and the business form's own-country field
    '<option value="US">United States</option>',
)
START = (
    "/en/",
    "/en/nonprofits/",
    "/en/businesses/",
    "/en/levels/",
    "/en/plans/",
    "/en/privacy/",
    "/en/about/",
    "/en/terms/",
    "/en/accessibility/",
    "/en/contact/",
    "/en/opportunities/",
    "/en/find/",
    "/en/jobs/",
    "/en/perks/",
    "/en/donate/",
    "/en/impact/",
    "/en/login/",
    "/en/countries/",
    "/en/settings/",
    "/en/no-such-page/",
)
SKIP = ("/logout", "/market/", "/export", "/delete", "/admin", "/media/", "/static/", "/sitemap")


def _scrub(html):
    html = MAP.sub("", html)
    for sentence in KNOWN_COPY:
        html = html.replace(sentence, "")
    return html


def _crawl(client, mode, limit=160):
    """Render the start pages and the same-site pages they link to, up to `limit`; returns {path: scrubbed html}."""
    seen, pages, queue = set(), {}, deque(START)
    while queue and len(pages) < limit:
        path = queue.popleft()
        if path in seen or any(part in path for part in SKIP) or not path.startswith("/en/"):
            continue
        seen.add(path)
        response = client.get(path, follow=True)
        assert response.status_code < 500, f"{mode} {path} answered {response.status_code}"
        html = response.content.decode(errors="replace")
        pages[path] = _scrub(html)
        queue.extend(re.findall(r'href="(/en/[^"#?]*)', html))
    return pages


def _assert_clean(pages, mode):
    bad = {}
    for path, html in pages.items():
        found = OTHER[mode].findall(html)
        if found:
            bad[path] = sorted(set(found))
    assert not bad, f"{mode} site names the other country outside the Settings map: {bad}"


@pytest.mark.parametrize("mode", ["US", "IL"])
def test_the_other_country_shows_only_in_the_settings_map(client, settings, org, volunteer, mode):
    settings.BV_COUNTRY = mode
    make_day(org, title="Pantry shift")
    pages = _crawl(client, mode)
    assert len(pages) > 15
    _assert_clean(pages, mode)
    client.force_login(volunteer)
    signed_in = _crawl(client, mode)
    assert "/en/settings/" in signed_in
    _assert_clean(signed_in, mode)


@pytest.mark.parametrize(
    ("mode", "name", "host"), [("US", "Israel", "il."), ("IL", "United States", "")]
)
def test_settings_ends_with_the_map_and_it_is_the_way_across(
    client, settings, volunteer, mode, name, host
):
    settings.BV_COUNTRY = mode
    for signed_in in (False, True):
        if signed_in:
            client.force_login(volunteer)
        html = client.get("/en/settings/").content.decode()
        assert html.count('class="panel settings-map"') == 1
        block = MAP.search(html).group(0)
        assert name in block and f'href="https://{host}bettervolunteer.org/"' in block
        assert "settings-map-list" in block and "<script" not in block
        after = html[html.index(block) + len(block) :].split("</main>")[0]
        assert "<section" not in after and "<form" not in after


def test_the_countries_address_leads_to_settings_on_a_one_country_site(client, settings):
    settings.BV_COUNTRY = "US"
    response = client.get("/en/countries/")
    assert response.status_code == 302 and response["Location"] == "/en/settings/"


def test_a_visitor_can_open_settings_and_the_button_is_a_plain_link(client, settings):
    settings.BV_COUNTRY = "IL"
    html = client.get("/en/").content.decode()
    assert 'href="/en/settings/"' in html and 'popovertarget="settings-menu"' not in html
    assert client.get("/en/settings/").status_code == 200
