"""robots.txt and the sitemap (L4): both answer 200 outside the language prefixes; robots keeps the admin, sign-in, settings, the members' tools and the unclaimed register pages out and names the sitemap; the sitemap lists public pages in live languages only, each with its versions and the default, and lists what a visitor can really open (docs/LAUNCH.md D3 and D6)."""

import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core import launch, seo, sitemap
from apps.events.tests.conftest import make_day

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("he_live"),
]  # two live languages (data/languages.json has Hebrew as a draft)

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}


def blocked(path, rules):
    """Whether a Disallow line keeps a crawler out of this path (`*` is any text, a rule matches from the start)."""
    return any(
        re.match("".join(".*" if c == "*" else re.escape(c) for c in rule), path) for rule in rules
    )


def rules_of(client):
    text = client.get("/robots.txt").content.decode()
    return [line.split(": ", 1)[1] for line in text.splitlines() if line.startswith("Disallow: ")]


def locs(client):
    root = ET.fromstring(client.get("/sitemap.xml").content)  # noqa: S314  (our own response)
    return [url.find("s:loc", NS).text for url in root.findall("s:url", NS)]


def paths(client):
    return [loc.removeprefix("http://testserver") for loc in locs(client)]


def test_robots_answers_in_plain_text_and_names_the_sitemap(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200 and response["Content-Type"].startswith("text/plain")
    text = response.content.decode()
    assert text.startswith("User-agent: *\n")
    assert text.endswith("Sitemap: http://testserver/sitemap.xml\n")
    assert [f"Disallow: {rule}" for rule in seo.disallowed()] == [
        line for line in text.splitlines() if line.startswith("Disallow")
    ]
    assert client.post("/robots.txt").status_code == 405


def test_robots_names_the_main_address_where_one_is_set(client, settings):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    assert (
        "Sitemap: https://bettervolunteer.org/sitemap.xml\n"
        in client.get("/robots.txt").content.decode()
    )


@pytest.mark.parametrize(
    "path",
    [
        "/en/admin/",
        "/he/admin/login/",
        "/en/accounts/code/",
        "/he/accounts/passkeys/",
        "/en/settings/",
        "/he/settings/notices/",
        "/en/login/?next=/en/hours/",
        "/he/join/",
        "/en/o/riverside-pantry/manage/days/",
        "/en/nonprofits/find/?country=US&q=food",
        "/en/nonprofits/US/530196605/hours/",
        "/en/nonprofits/US/530196605/removal/",
        "/en/nonprofits/US/browse/",
    ],
)
def test_robots_keeps_these_out(client, path):
    assert blocked(path, rules_of(client)), path


@pytest.mark.parametrize("path", ["/en/nonprofits/US/530196605/", "/he/nonprofits/IL/580000000/"])
def test_robots_lets_a_register_page_be_read_only_while_its_switch_is_on(client, path, monkeypatch):
    from apps.orgs.enrich import config  # noqa: PLC0415

    base = config.settings()
    on = base.index_unclaimed
    assert blocked(path, rules_of(client)) is not on
    flipped = replace(base, index_unclaimed=not on)
    monkeypatch.setattr(config, "settings", lambda: flipped)
    assert blocked(path, rules_of(client)) is on


@pytest.mark.parametrize(
    "path",
    [
        "/en/",
        "/he/",
        "/en/nonprofits/",
        "/he/businesses/",
        "/en/opportunities/",
        "/en/opportunities/12/",
        "/en/o/riverside-pantry/",
        "/en/o/riverside-pantry/reviews/",
        "/en/u/vera-1a2b3c/",  # noindex answers for itself; a crawler must be able to read it
        "/images/0123456789abcdef0123456789abcdef/",
        "/static/css/base.css",
        "/sitemap.xml",
        "/manifest.webmanifest",
    ],
)
def test_robots_lets_these_in(client, path):
    assert not blocked(path, rules_of(client)), path


def test_the_sitemap_answers_in_xml_and_lists_live_languages_with_their_versions(client):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200 and response["Content-Type"].startswith("application/xml")
    root = ET.fromstring(response.content)  # noqa: S314  (our own response)
    home = [
        u for u in root.findall("s:url", NS) if u.find("s:loc", NS).text.endswith(("/en/", "/he/"))
    ]
    assert [u.find("s:loc", NS).text for u in home] == [
        "http://testserver/en/",
        "http://testserver/he/",
    ]
    for url in home:
        versions = {link.get("hreflang"): link.get("href") for link in url.findall("x:link", NS)}
        assert versions == {
            "en": "http://testserver/en/",
            "he": "http://testserver/he/",
            "x-default": "http://testserver/en/",
        }
    assert not [
        p for p in paths(client) if p.split("/")[1] not in ("en", "he")
    ]  # no other language
    assert client.post("/sitemap.xml").status_code == 405


def test_the_sitemap_uses_the_main_address_where_one_is_set(client, settings):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    assert "https://bettervolunteer.org/en/" in locs(client)
    assert not [loc for loc in locs(client) if "testserver" in loc]


def test_the_sitemap_lists_the_fixed_pages_and_never_a_page_that_is_not_for_search(client):
    got = paths(client)
    for name in ("", "nonprofits/", "businesses/", "levels/", "plans/", "privacy/", "waitlist/"):
        assert f"/en/{name}" in got and f"/he/{name}" in got, name
    for hidden in (
        "login",
        "join",
        "settings",
        "home",
        "hours",
        "profile",
        "u/",
        "nonprofits/US",
        "nonprofits/IL",
        "admin",
        "notices",
    ):
        assert not [p for p in got if f"/{hidden}" in p], hidden


def test_the_waiting_list_leaves_the_sitemap_once_sign_up_is_open(client, settings):
    assert "/en/waitlist/" in paths(client)
    settings.INVITE_ONLY = False
    assert "/en/waitlist/" not in paths(client)


def test_a_page_that_waits_for_its_gate_is_listed_once_the_gate_opens(
    client, org, pledged, monkeypatch
):
    assert "/en/opportunities/" not in paths(client) and "/en/calendar/" not in paths(client)
    assert "/en/perks/" in paths(client)  # the pledged business has opened it
    assert "/en/donate/" not in paths(client)
    for n in range(5):
        make_day(org, title=f"Day {n}")
    assert {"/en/opportunities/", "/he/opportunities/", "/en/calendar/"} <= set(paths(client))
    real = launch.numbers()
    monkeypatch.setattr(launch, "numbers", lambda: replace(real, money_donations_open=True))
    assert "/en/donate/" in paths(client)


def test_an_approved_organisation_and_its_open_days_are_listed_and_nothing_else(
    client, org, pending_org
):
    open_day = make_day(org, title="Open")
    make_day(org, title="Cancelled", status="cancelled")
    make_day(
        org,
        title="Over",
        starts_at=timezone.now() - timedelta(days=2),
        ends_at=timezone.now() - timedelta(days=1),
    )
    make_day(pending_org, title="Not yet approved")
    got = paths(client)
    assert f"/en/o/{org.slug}/" in got and f"/he/o/{org.slug}/" in got
    assert f"/en/opportunities/{open_day.pk}/" in got
    assert len([p for p in got if re.fullmatch(r"/en/opportunities/\d+/", p)]) == 1
    assert not [p for p in got if f"/o/{pending_org.slug}/" in p]


def test_the_sitemap_stops_at_the_protocol_limit(client, org, monkeypatch):
    for n in range(4):
        make_day(org, title=f"Day {n}")
    monkeypatch.setattr(sitemap, "MAX_ENTRIES", 6)
    assert len(locs(client)) == 6  # whole pages only: three pages in two languages
