"""R3 parts: cleaning, the 990 reader, the homepage reader, the JSON sources and the import of a picture (synthetic data only)."""

import io

import pytest
from PIL import Image

from apps.media import services as media
from apps.orgs.enrich import clean, irs990, page, sources

FILING = b"""<?xml version="1.0"?>
<Return xmlns="http://www.irs.gov/efile"><ReturnHeader><Filer><EIN>990000001</EIN>
<BusinessName><BusinessNameLine1Txt>EXAMPLE FOOD BANK INC</BusinessNameLine1Txt></BusinessName>
<PhoneNum>5125550123</PhoneNum><USAddress><AddressLine1Txt>12 MAIN STREET NW</AddressLine1Txt>
<CityNm>AUSTIN</CityNm><StateAbbreviationCd>TX</StateAbbreviationCd><ZIPCd>787010000</ZIPCd></USAddress></Filer></ReturnHeader>
<ReturnData><IRS990><MissionDesc>WE FEED PEOPLE WHO ARE HUNGRY.</MissionDesc><WebsiteAddressTxt>WWW.EXAMPLE.ORG</WebsiteAddressTxt>
<CYTotalRevenueAmt>250000</CYTotalRevenueAmt><Desc>FOOD PANTRY - SEE SCHEDULE O</Desc>
<ProgSrvcAccomActy2Grp><Desc>Weekend meals</Desc></ProgSrvcAccomActy2Grp></IRS990></ReturnData></Return>"""


def test_a_990_gives_mission_contact_address_programs_and_size():
    found = irs990.parse(FILING)
    assert found["mission"] == "WE FEED PEOPLE WHO ARE HUNGRY."
    assert clean.website(found["website"]) == "https://www.example.org/"
    assert clean.phone(found["phone"]) == "(512) 555-0123"
    assert clean.address(found["address"]) == "12 Main Street NW, Austin, TX 78701"
    assert found["programs"] == ["Food pantry", "Weekend meals"] and found["revenue"] == 250000


@pytest.mark.parametrize(
    "bomb", [b'<!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>', b"<Return><unclosed>", b""]
)
def test_a_filing_with_an_entity_or_broken_markup_is_refused(bomb):
    assert irs990.parse(bomb) == {}


def test_text_is_plain_capped_and_sentence_cased():
    assert clean.text("<b>Hello</b> &amp; welcome", 50) == "Hello & welcome"
    assert (
        clean.text("WE FEED THE CITY OF AUSTIN.", 80, ["Austin"]) == "We feed the city of Austin."
    )
    assert clean.text("word " * 100, 20).endswith("…") and len(clean.text("word " * 100, 20)) <= 21
    assert clean.text("ניהול~ החזקה", 50) == "ניהול, החזקה"


@pytest.mark.parametrize(
    ("raw", "wanted"),
    [("example.org", "https://example.org/"), ("http://A.Example.org/x?y=1", "https://a.example.org/"),
     ("javascript:alert(1)", ""), ("https://127.0.0.1/", ""), ("https://user:pw@example.org", "https://example.org/"), ("", "")],
)  # fmt: skip
def test_a_website_is_reduced_to_an_https_front_page(raw, wanted):
    assert clean.website(raw) == wanted


def test_a_phone_and_an_email_must_look_right():
    assert clean.phone("tel:<script>") == "" and clean.phone("+972 2 555 0123") == "+972 2 555 0123"
    assert clean.email("Info@Example.org") == "info@example.org"
    assert clean.email("noreply@example.org") == "" and clean.email("not an address") == ""


HOME = """<html><head><meta property="og:image" content="/cover.jpg"><meta name="description" content="We help.">
<link rel="apple-touch-icon" href="/touch.png"><script type="application/ld+json">{"@type":"NGO","telephone":"512-555-0123"}</script>
</head><body><a href="mailto:hello@example.org?subject=x">mail</a></body></html>"""


def test_a_front_page_names_its_pictures_and_public_contact():
    found = page.parse(HOME, "https://example.org/")
    assert (
        found["cover"] == "https://example.org/cover.jpg"
        and found["logo"] == "https://example.org/touch.png"
    )
    assert (found["email"], found["phone"], found["description"]) == (
        "hello@example.org",
        "512-555-0123",
        "We help.",
    )


def test_a_logo_that_is_also_the_cover_is_kept_once():
    html = '<meta property="og:image" content="/a.png"><link rel="apple-touch-icon" href="/a.png">'
    assert page.parse(html, "https://example.org/")["cover"] == ""


def test_the_json_sources_say_none_when_a_source_does_not_answer(monkeypatch):
    monkeypatch.setattr(sources, "_json", lambda url, timeout: None)
    assert sources.propublica("990000001") is None and sources.amuta("589990019") is None
    monkeypatch.setattr(sources, "_json", lambda url, timeout: {"organization": None})
    assert sources.propublica("990000001") == {}


def picture(size=(1400, 700)):
    out = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "SECRET CAMERA"
    Image.new("RGB", size, (200, 30, 30)).save(out, "JPEG", exif=exif)
    return out.getvalue()


@pytest.mark.django_db
def test_a_copied_picture_is_resized_cleaned_and_owned_by_nobody():
    image = media.accept_import(picture(), "org_cover", 800)
    assert image.owner is None and image.kind == "org_cover"
    stored = Image.open(media.open(image))
    assert max(stored.size) == 800 and not stored.getexif()
    assert b"SECRET CAMERA" not in media.open(image).read()
    with pytest.raises(media.ImageError):
        media.accept_import(b"<svg onload=alert(1)/>", "org_logo")
