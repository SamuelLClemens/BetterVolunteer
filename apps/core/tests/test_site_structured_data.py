"""Site-wide search data (site audit of 2026-12-02): the Organization and WebSite JSON-LD is built OFF behind data/seo.json; while ON a public page carries one block with the name, home address and logo, and no person or street; a missing page or a draft language carries none; /favicon.ico is sent on to the logo the page head names."""

import json
import re

import pytest

from apps.core import data, seo

pytestmark = pytest.mark.django_db
BLOCK = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setattr(seo, "structured_data_on", lambda: True)


def blocks(response):
    return [json.loads(text) for text in BLOCK.findall(response.content.decode())]


def test_the_shipped_file_has_the_switch_off_and_the_home_page_has_no_site_data(client):
    assert data.load("seo")["structured_data"] is False
    assert seo.structured_data_on() is False
    assert blocks(client.get("/en/")) == []


def test_a_file_that_cannot_be_read_means_off(monkeypatch):
    def broken(name, country=None):
        raise ValueError(name)

    monkeypatch.setattr(data, "load", broken)
    assert seo.structured_data_on() is False


@pytest.mark.usefixtures("switched_on")
def test_while_on_a_public_page_names_the_organisation_and_the_website_once(client):
    found = blocks(client.get("/en/"))
    assert len(found) == 1
    org, site = found[0]["@graph"]
    assert org["@type"] == "Organization" and org["name"] == "Better Volunteer"
    assert org["url"].endswith("/") and org["logo"].endswith(".png")
    assert site["@type"] == "WebSite" and site["publisher"] == {"@id": org["@id"]}
    assert site["inLanguage"] == "en"
    assert not {"founder", "employee", "address", "sameAs", "email", "telephone"} & set(org)


@pytest.mark.usefixtures("switched_on")
def test_while_on_a_missing_page_carries_none(client):
    assert blocks(client.get("/en/no-such-page/")) == []


def test_the_text_cannot_close_the_script_tag(monkeypatch):
    from apps.events.schema import as_script  # noqa: PLC0415

    text = str(as_script({"name": "</script><b>"}))
    assert "</script>" not in text and "<b>" not in text


def test_favicon_ico_is_sent_on_to_the_logo(client):
    response = client.get("/favicon.ico")
    assert response.status_code == 302
    assert "logo-interim-96" in response["Location"] and response["Location"].endswith(".png")
