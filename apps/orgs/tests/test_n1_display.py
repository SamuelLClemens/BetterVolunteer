"""N1 nonprofit page layout: a full, a partial and an empty nonprofit in both markets, named sources and their date, the programs label, and the owner's own values winning over imported ones."""

from datetime import UTC, datetime

import pytest
from django.urls import reverse

from apps.media import services as media
from apps.orgs.enrich import show
from apps.orgs.models import Enrichment, RegistryClaim

from .test_enrich_parts import picture

pytestmark = pytest.mark.django_db
US, IL = "990000001", "589990019"
READ = datetime(2026, 11, 19, 9, 0, tzinfo=UTC)
HEADINGS = ("From public records", "Mission", "Programs", "Field of work", "Address", "Sources:")


def row(country="US", identifier=US, sources="irs990", **fields):
    return Enrichment.objects.create(
        country=country, identifier=identifier, fetched_at=READ, sources=sources, **fields
    )


def page(client, country="US", number=US):
    response = client.get(reverse("orgs:listed", args=[country, number]))
    assert response.status_code == 200
    return response.content.decode()


@pytest.fixture
def on(switches):
    switches(show=True, fetch_on_open=False)


def test_a_full_us_nonprofit_shows_every_field_and_names_every_source(client, us_registry, on):
    logo = media.accept_import(picture(), "org_logo", 256)
    cover = media.accept_import(picture(), "org_cover", 800)
    row(sources="irs990,propublica,website", mission="We feed people.",
        address="12 Main Street, Austin, TX 78701", phone="(512) 555-0123", email="hello@example.org",
        website="https://www.example.org/", programs=["Mobile pantry", "School backpacks"],
        logo=logo, cover=cover, images_from="www.example.org")  # fmt: skip
    html = page(client)
    for text in ("We feed people.", "12 Main Street", "(512) 555-0123", "hello@example.org",
                 "https://www.example.org/", "Mobile pantry", "School backpacks", ">Programs<",
                 f"/images/{logo.key}/", f"/images/{cover.key}/", "ProPublica Nonprofit Explorer",
                 "IRS Form 990 filings", "<bdi>www.example.org</bdi>", "Checked on Nov. 19, 2026.",
                 "taken from www.example.org", "public sources"):  # fmt: skip
        assert text in html, text
    assert "Field of work" not in html and "rich-two" in html


def test_a_partial_us_nonprofit_shows_its_category_as_field_of_work(client, us_registry, on):
    row(
        sources="propublica",
        address="45 Field Lane, Dallas, TX 75201",
        programs=["Sports and recreation"],
    )
    html = page(client)
    assert "Field of work" in html and "Sports and recreation" in html and "45 Field Lane" in html
    for absent in (
        "Mission",
        ">Programs<",
        "Phone",
        "Public contact",
        "Website",
        "IRS Form 990",
        "rich-cover",
    ):
        assert absent not in html, absent
    assert "ProPublica Nonprofit Explorer" in html


def test_a_category_line_stays_a_field_of_work_after_a_990_batch(us_registry, on):
    shown = show.view(row(sources="propublica,irs990", programs=["Human services"]))
    assert (
        shown["field"]
        and not show.view(row(identifier="990000002", programs=["Food pantry"]))["field"]
    )


def test_a_full_israeli_nonprofit_names_the_register(client, il_registry, on):
    row(
        "IL",
        IL,
        sources="datagov",
        mission="לסייע למשפחות",
        address="רחוב הדוגמה 12, חיפה",
        programs=["רווחה"],
    )
    html = page(client, "IL", IL)
    for text in ("לסייע למשפחות", "רחוב הדוגמה 12", "רווחה", "Field of work",
                 "Registrar of Amutot on data.gov.il", "https://data.gov.il/dataset/moj-amutot"):  # fmt: skip
        assert text in html, text
    assert ">Programs<" not in html and "ProPublica" not in html


def test_a_partial_israeli_nonprofit_hides_what_it_lacks(client, il_registry, on):
    row("IL", IL, sources="datagov", programs=["ספורט"])
    html = page(client, "IL", IL)
    assert (
        "ספורט" in html
        and "Mission" not in html
        and "rich-facts" not in html
        and "rich-two" not in html
    )


@pytest.mark.parametrize("state", ["empty", "hidden", "none"])
def test_an_empty_nonprofit_shows_no_imported_card(client, us_registry, il_registry, on, state):
    if state == "empty":
        row(state="empty", sources="propublica")
    elif state == "hidden":
        row(mission="We feed people.", address="12 Main Street", hidden=True)
    for country, number in (("US", US), ("IL", IL)):
        html = page(client, country, number)
        for heading in HEADINGS:
            assert heading not in html, (country, heading)
        assert "We feed people." not in html


@pytest.fixture
def owned(org):
    RegistryClaim.objects.create(org=org, country="US", identifier=US, state="matched")
    org.contact_phone, org.contact_email = "(512) 555-0999", "team@example.com"
    org.save()
    return org


def test_on_a_claimed_page_the_owners_contact_wins_and_about_comes_first(client, owned, on):
    row(mission="Imported mission.", address="12 Main Street", phone="(512) 555-0123",
        email="hello@example.org", programs=["Food pantry"])  # fmt: skip
    html = client.get(owned.get_absolute_url()).content.decode()
    assert "(512) 555-0999" in html and "team@example.com" in html and "12 Main Street" in html
    assert (
        "(512) 555-0123" not in html
        and "hello@example.org" not in html
        and "Imported mission." not in html
    )
    assert html.index("We run a shelter.") < html.index("From public records")


def test_an_owner_banner_replaces_the_imported_cover(owned, on):
    cover = media.accept_import(picture(), "org_cover", 800)
    shown = show.view(
        row(cover=cover, programs=["Food pantry"]), org=owned, extras={"banner": "/images/x/"}
    )
    assert shown["cover"] == "" and show.view(Enrichment.objects.get(), org=owned)["cover"]


def test_the_unclaimed_page_shows_the_address_once(client, us_registry, on):
    row(mission="We feed people.", address="12 Main Street, Austin, TX")
    html = page(client)
    assert html.count("<dt>Address</dt>") == 1 and "<dt>Location</dt>" not in html


def test_the_register_location_stays_when_no_address_is_imported(client, us_registry, on):
    row(mission="We feed people.")
    assert "<dt>Location</dt>" in page(client)
