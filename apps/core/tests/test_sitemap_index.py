"""The sitemap index (L4b): one plain file while every page fits in one, else an index of numbered files of at most the limit, with no page cut off or split; the register is read in key ranges; a number with nothing to list answers 404; robots.txt names the index only."""

import json
import re
import xml.etree.ElementTree as ET
from datetime import date

import pytest
from django.utils import timezone

from apps.core import sitemap, sitemap_register
from apps.events.tests.conftest import make_day
from apps.orgs.enrich import config
from apps.orgs.models import (
    Enrichment,
    RegistryClaim,
    RegistryEntry,
    RegistryKind,
    RegistryStatus,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("he_live")]
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
FIELDS = {"mission": "We feed people.", "address": "12 Main Street, Austin, TX 78701"}
SIZE_LIMIT = 50 * 1024 * 1024  # the protocol's 50 MB, uncompressed


@pytest.fixture
def register_on(tmp_path, monkeypatch):
    """The R3 switches `show` and `index_unclaimed` on, in a copy of data/enrichment.json."""
    data = json.loads(config.SOURCE.read_text(encoding="utf-8")) | {
        "show": True,
        "index_unclaimed": True,
    }
    path = tmp_path / "enrichment.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(config, "SOURCE", path)
    config.settings.cache_clear()
    yield
    config.settings.cache_clear()


def entry(pk, number=None, status=RegistryStatus.ACTIVE, **extra):
    """A register entry and its enriched row, the row with the given primary key (so a test chooses its key ranges)."""
    number = number or f"99000{pk:04d}"
    RegistryEntry.objects.create(
        country="US",
        identifier=number,
        name=f"Example Nonprofit {pk}",
        status=status,
        kind=RegistryKind.PUBLIC_CHARITY,
        loaded_at=date(2026, 10, 1),
    )
    Enrichment.objects.create(
        pk=pk,
        country="US",
        identifier=number,
        fetched_at=timezone.now(),
        sources="irs990",
        **(FIELDS | extra),
    )
    return number


def parse(response):
    return ET.fromstring(response.content)  # noqa: S314  (our own response)


def locs(response):
    return [e.text for e in parse(response).iter(SM + "loc")]


def path_of(loc):
    return loc.removeprefix("http://testserver")


def test_everything_fits_in_one_plain_file_and_its_numbered_file_answers_too(
    client, org, register_on
):
    make_day(org, title="Open")
    entry(1)
    root = client.get("/sitemap.xml")
    assert parse(root).tag == SM + "urlset"
    assert "/en/nonprofits/US/990000001/" in "".join(locs(root))
    assert locs(client.get("/sitemap-pages-1.xml")) + locs(
        client.get("/sitemap-register-1.xml")
    ) == locs(root)  # the same pages, in the same order


def test_past_the_limit_the_sitemap_is_an_index_and_the_files_hold_every_page_once(
    client, org, register_on, monkeypatch
):
    for n in range(4):
        make_day(org, title=f"Day {n}")
    for pk in (1, 2, 7, 8):  # keys in ranges 1 and 3 of three keys; range 2 holds none
        entry(pk)
    everything = locs(client.get("/sitemap.xml"))  # still one file at the real limit
    monkeypatch.setattr(sitemap, "MAX_ENTRIES", 6)  # three pages in two languages
    root = client.get("/sitemap.xml")
    assert parse(root).tag == SM + "sitemapindex"
    names = [path_of(loc) for loc in locs(root)]
    head = [n for n in names if n.startswith("/sitemap-pages-")]
    assert head == [f"/sitemap-pages-{n}.xml" for n in range(1, len(head) + 1)]
    assert len(head) > 1  # the head pages alone overflow three pages a file
    assert names[len(head) :] == ["/sitemap-register-1.xml", "/sitemap-register-3.xml"]
    got = []
    for name in names:
        response = client.get(name)
        assert response.status_code == 200 and response["Content-Type"].startswith(
            "application/xml"
        )
        urls = locs(response)
        assert 0 < len(urls) <= 6
        assert sorted(re.sub(r"/(en|he)/", "/", u) for u in urls[::2]) == sorted(
            re.sub(r"/(en|he)/", "/", u) for u in urls[1::2]
        )  # a page keeps all its languages in one file
        got += urls
    assert sorted(got) == sorted(everything) and len(got) == len(set(got))


def test_a_number_with_nothing_to_list_answers_404(client, org, register_on, monkeypatch):
    entry(1)
    entry(7)
    monkeypatch.setattr(sitemap, "MAX_ENTRIES", 6)
    for name in (
        "/sitemap-register-2.xml",  # a range without a page
        "/sitemap-register-99.xml",  # past the end
        "/sitemap-pages-99.xml",
    ):
        assert client.get(name).status_code == 404, name
    for name in ("/sitemap-pages-0.xml", "/sitemap-pages-01.xml", "/sitemap-other-1.xml"):
        assert client.get(name).status_code == 404, name
    assert client.post("/sitemap-pages-1.xml").status_code == 405


def test_the_register_part_is_empty_while_the_switch_is_off(
    client, register_on, tmp_path, monkeypatch
):
    entry(1)
    off = tmp_path / "off.json"
    off.write_text(
        json.dumps(
            json.loads(config.SOURCE.read_text(encoding="utf-8")) | {"index_unclaimed": False}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "SOURCE", off)
    config.settings.cache_clear()
    assert client.get("/sitemap-register-1.xml").status_code == 404
    assert "/nonprofits/US/" not in client.get("/sitemap.xml").content.decode()


def test_the_register_rules_are_unchanged(client, org, register_on):
    entry(1)  # listed
    entry(2, status=RegistryStatus.INACTIVE)  # struck off the register
    claimed = entry(3)
    RegistryClaim.objects.create(org=org, country="US", identifier=claimed, state="matched")
    entry(4, hidden=True)  # withdrawn
    entry(5, state="empty")
    entry(6, mission="")
    entry(7, address="")  # a mission alone is not real content
    got = "".join(locs(client.get("/sitemap-register-1.xml")))
    assert "/nonprofits/US/990000001/" in got
    for pk in (2, 3, 4, 5, 6, 7):
        assert f"/nonprofits/US/99000000{pk}/" not in got, pk


def test_a_register_file_is_read_with_a_fixed_number_of_queries(
    register_on, django_assert_max_num_queries
):
    for pk in range(1, 41):
        entry(pk)
    with django_assert_max_num_queries(2):  # the rows stream; nothing is looked up for each one
        found = list(sitemap_register.pages([], 0, 100))
    assert len(found) == 40


def test_the_ranges_keep_their_numbers_whatever_other_ranges_hold(register_on):
    entry(2)
    entry(8)
    assert sitemap_register.ranges([], 3) == [1, 3]
    entry(5)
    assert sitemap_register.ranges([], 3) == [1, 2, 3]  # the others did not move


@pytest.mark.parametrize("count", [1, 2, 10])
def test_a_file_holds_pages_so_that_neither_limit_is_passed(monkeypatch, count):
    codes = ["en", "he", "ar", "ru", "es", "fr", "pt-br", "de", "zh-hans", "hi"][:count]
    monkeypatch.setattr(sitemap, "live_languages", lambda: codes)
    per = sitemap.per_file()
    assert per * count <= sitemap.MAX_ENTRIES
    biggest = "x" * 60  # a long organisation address
    one = sitemap._urlset("https://bettervolunteer.org", [("orgs:page", {"org": biggest})])
    page_bytes = len(one.encode()) - len(sitemap.HEAD) - len("</urlset>\n")
    assert per * page_bytes < SIZE_LIMIT, (count, per, page_bytes)
    if count == 1:
        assert per == 50_000


def test_robots_names_the_index_only(client):
    text = client.get("/robots.txt").content.decode()
    assert text.count("Sitemap:") == 1 and text.endswith("Sitemap: http://testserver/sitemap.xml\n")
    assert "sitemap-" not in text


def test_a_pending_claim_still_lists_the_page_and_a_skipped_country_does_not(
    client, pending_org, register_on, monkeypatch
):
    number = entry(1)
    RegistryClaim.objects.create(org=pending_org, country="US", identifier=number, state="pending")
    entry(2)
    assert "/nonprofits/US/990000001/" in "".join(locs(client.get("/sitemap-register-1.xml")))
    monkeypatch.setattr(sitemap, "_skipped", lambda: ["US"])
    assert client.get("/sitemap-register-1.xml").status_code == 404
    assert sitemap_register.ranges(["US"], 5) == []
