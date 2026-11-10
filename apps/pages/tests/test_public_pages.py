"""Pages that wait for sign-off (L6b): every file ships OFF and complete data alone does not open a page; with the switch and the data a page shows, joins the sitemap and the footer; the legal pages print their version and date; the contact form keeps a message, stops a script and a flood."""

import copy
import json

import pytest

from apps.core import sitemap
from apps.pages import public
from apps.pages.models import ContactMessage

LEGAL_OK = {
    "enabled": True,
    "version": "1.0",
    "approved_on": "2026-12-01",
    "approved_by": "Counsel",
    "sections": [{"heading": {"en": "Use"}, "body": [{"en": "Be kind."}]}],
}


@pytest.fixture
def data(monkeypatch):
    """Copies of the two files that a test may switch on."""
    about = copy.deepcopy(json.loads(public.ABOUT.read_text("utf-8")))
    legal = copy.deepcopy(json.loads(public.LEGAL.read_text("utf-8")))
    monkeypatch.setattr(public, "_about", lambda: about)
    monkeypatch.setattr(public, "_legal", lambda: legal)
    return about, legal


def test_every_page_ships_off_and_names_its_legal_item():
    for name in public.NAMES:
        assert public._entry(name)["enabled"] is False
        assert public._entry(name)["legal_item"] == 42
    assert public.open_pages() == set()


@pytest.mark.django_db
@pytest.mark.parametrize("name", public.HIDDEN)
def test_a_closed_page_is_a_404_in_no_sitemap_or_footer(client, name):
    assert client.get(f"/en/{name}/").status_code == 404
    assert f"/{name}/" not in client.get("/en/").content.decode()
    assert f"/en/{name}/" not in client.get("/sitemap.xml").content.decode()


def test_the_switch_alone_does_not_open_a_page_with_missing_data(data):
    about, legal = data
    about["about"]["enabled"] = about["contact"]["enabled"] = True
    for name in ("terms", "privacy", "accessibility"):
        legal[name]["enabled"] = True
    assert public.open_pages() == set()
    legal["terms"].update({**LEGAL_OK, "approved_on": "soon"})
    assert not public.is_open("terms")  # the date must be a date
    legal["terms"]["approved_by"] = ""
    legal["terms"]["approved_on"] = "2026-12-01"
    assert not public.is_open("terms")  # counsel's name is required


@pytest.mark.django_db
def test_an_open_legal_page_shows_its_text_version_and_date_and_is_listed(client, data):
    _, legal = data
    legal["terms"].update(LEGAL_OK)
    page = client.get("/en/terms/")
    html = page.content.decode()
    assert page.status_code == 200 and "Be kind." in html
    assert "Version 1.0, approved" in html and "Dec. 1, 2026" in html
    assert "/en/terms/" in client.get("/sitemap.xml").content.decode()
    assert "/en/terms/" in client.get("/en/").content.decode()  # the footer link


@pytest.mark.django_db
def test_the_full_privacy_notice_follows_the_location_part(client, data):
    _, legal = data
    legal["privacy"].update(LEGAL_OK)
    html = client.get("/en/privacy/").content.decode()
    assert "Your location when you check in" in html and "Be kind." in html


@pytest.mark.django_db
def test_about_needs_a_mission_and_named_people(client, data):
    about, _ = data
    about["about"].update(enabled=True, mission={"en": "We thank volunteers."})
    assert client.get("/en/about/").status_code == 404  # nobody is named yet
    about["about"]["people"] = [{"name": "Sample Person", "role": {"en": "Founder"}}]
    html = client.get("/en/about/").content.decode()
    assert "Sample Person" in html and "Founder" in html and "We thank volunteers." in html


@pytest.mark.django_db
def test_contact_keeps_a_message_and_a_script_gets_the_same_answer(client, data):
    about, _ = data
    about["contact"].update(enabled=True, address="hello@example.com")
    form = {
        "name": "Sample Sender",
        "email": "Sender@Example.com",
        "message": "Hello",
        "consent": "on",
    }
    page = client.get("/en/contact/")
    assert page.status_code == 200 and "hello@example.com" in page.content.decode()
    done = client.post("/en/contact/", form)
    assert done.status_code == 302 and done.url.endswith("/contact/thanks/")
    saved = ContactMessage.objects.get()
    assert saved.email == "sender@example.com" and saved.language == "en"
    trap = client.post("/en/contact/", {**form, "wl_extra": "x"})
    assert trap.status_code == 302 and ContactMessage.objects.count() == 1
    assert client.post("/en/contact/", {**form, "consent": ""}).status_code == 200
    assert ContactMessage.objects.count() == 1


@pytest.mark.django_db
def test_contact_stops_a_flood(client, data):
    about, _ = data
    about["contact"].update(enabled=True, address="hello@example.com")
    form = {"name": "A", "email": "a@example.com", "message": "x", "consent": "on"}
    statuses = {client.post("/en/contact/", form).status_code for _ in range(12)}
    assert 429 in statuses


def test_the_sitemap_lists_each_page_under_its_name():
    names = {name for name, _ in sitemap.PAGES}
    assert {"pages:about", "pages:terms", "pages:accessibility", "pages:contact"} <= names
