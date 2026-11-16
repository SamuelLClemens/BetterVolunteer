"""NP1: the team's public contact and banner, off by default (legal item 66); the edit page links to a preview; an unapproved page shows neither to the public."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.orgs import profile

from .conftest import url
from .test_enrich_parts import picture


@pytest.fixture
def switch(monkeypatch):
    monkeypatch.setattr(profile, "enabled", lambda: True)


def test_everything_is_off_when_the_switch_is_off(client, org, owner, monkeypatch):
    monkeypatch.setattr(profile, "enabled", lambda: False)
    client.force_login(owner)
    html = client.get(url("edit", org)).content.decode()
    assert "Public contact email" not in html and "banner picture" not in html
    assert client.get(url("banner", org)).status_code == 404
    org.contact_email = "hello@example.com"
    org.save()
    assert "hello@example.com" not in client.get(org.get_absolute_url()).content.decode()


def test_the_switch_ships_on_as_the_owner_decided():
    assert (
        profile.enabled() is True
    )  # data/org_profile.json, legal item 66, owner decision 2026-11-14


def test_the_edit_page_links_to_the_public_page_as_a_preview(client, org, owner):
    client.force_login(owner)
    html = client.get(url("edit", org)).content.decode()
    assert "See how your public page looks" in html and org.get_absolute_url() in html


def test_the_owner_saves_a_contact_and_the_public_sees_it(client, org, owner, switch):
    client.force_login(owner)
    data = {
        "name": org.name,
        "summary": org.summary,
        "description": org.description,
        "country": "US",
        "city": "Austin",
        "website": "",
        "contact_email": "hello@example.com",
        "contact_phone": "+1 512 555 0100",
    }
    assert client.post(url("edit", org), data).status_code == 302
    client.logout()
    html = client.get(org.get_absolute_url()).content.decode()
    assert "mailto:hello@example.com" in html and "tel:+1 512 555 0100" in html


def test_a_coordinator_cannot_edit_the_contact(client, org, coordinator, switch):
    client.force_login(coordinator)
    assert client.post(url("edit", org), {"name": "X"}).status_code == 403


def test_the_banner_is_public_once_approved_and_removable(
    client, org, owner, switch, django_capture_on_commit_callbacks
):
    client.force_login(owner)
    upload = SimpleUploadedFile("b.jpg", picture((1600, 600)), content_type="image/jpeg")
    with django_capture_on_commit_callbacks(execute=True):
        assert client.post(url("banner", org), {"banner": upload}).status_code == 302
    org.refresh_from_db()
    key = org.banner.key
    client.logout()
    assert f"/images/{key}/" in client.get(org.get_absolute_url()).content.decode()
    assert client.get(f"/images/{key}/").status_code == 200
    client.force_login(owner)
    with django_capture_on_commit_callbacks(execute=True):
        client.post(url("banner", org), {"action": "remove"})
    org.refresh_from_db()
    assert org.banner is None
    assert client.get(f"/images/{key}/").status_code == 404


def test_a_pending_nonprofit_shows_no_banner_to_the_public(client, waiting, owner, switch):
    client.force_login(owner)
    upload = SimpleUploadedFile("b.jpg", picture((1600, 600)), content_type="image/jpeg")
    client.post(url("banner", waiting), {"banner": upload})
    waiting.refresh_from_db()
    client.logout()
    assert client.get(f"/images/{waiting.banner.key}/").status_code == 404


def test_a_stranger_cannot_change_a_banner(client, org, stranger, switch):
    client.force_login(stranger)
    assert client.post(url("banner", org), {"action": "remove"}).status_code == 404
