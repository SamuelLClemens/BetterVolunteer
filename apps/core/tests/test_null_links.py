"""BV-NULL: no page serves an address that ends in /null, /undefined or /None, and no element that carries an address lacks it (a link-preview robot reads a missing attribute as the text "null" and asks for `<page directory>null`)."""

from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest

PAGES = [
    "/en/",
    "/en/levels/",
    "/en/find/",
    "/en/find/?tab=nonprofits",
    "/en/find/?tab=opportunities&view=month",
    "/en/nonprofits/",
    "/en/nonprofits/US/browse/",
    "/en/jobs/",
    "/en/privacy/",
    "/en/opportunities/",
    "/he/levels/",
]
URL_ATTRS = ("href", "src", "action", "srcset", "imagesrcset", "xlink:href", "poster", "data")
BAD_TAILS = ("null", "undefined", "none")


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.bad, self.missing = [], []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        got = dict(attrs)
        for name in URL_ATTRS:
            value = got.get(name)
            if value is None:
                continue
            for piece in value.split(","):
                path = urlsplit(piece.strip().split(" ")[0]).path.rstrip("/").lower()
                if path.rsplit("/", 1)[-1] in BAD_TAILS:
                    self.bad.append((tag, name, value))
        # An element that carries an address must carry it in every attribute a reader may look at.
        if tag == "use" and not (got.get("href") and got.get("xlink:href")):
            self.missing.append((tag, got))
        if tag in ("img", "script") and "src" in got and not got["src"]:
            self.missing.append((tag, got))
        if tag == "a" and "href" in got and not (got["href"] or "").strip():
            self.missing.append((tag, got))


@pytest.mark.django_db
@pytest.mark.parametrize("path", PAGES)
def test_no_page_serves_a_null_address_or_an_element_without_one(client, path):
    response = client.get(path)
    assert response.status_code in (200, 404), path
    scan = Scan()
    scan.feed(response.content.decode())
    assert not scan.bad, scan.bad
    assert not scan.missing, scan.missing


@pytest.mark.django_db
def test_the_icons_are_there_and_each_carries_its_address_twice(client):
    """`<use href>` alone reads as no address to a reader that looks for `xlink:href`."""
    html = client.get("/en/levels/").content.decode()
    assert "<use " in html
    scan = Scan()
    scan.feed(html)
    assert not scan.missing
