"""Making `index_unclaimed` effective (slice A2): robots.txt, the sitemap and the ask-for-removal form."""

import pytest
from django.urls import reverse

from apps.orgs.models import Enrichment, RemovalRequest

from .test_enrich_pages import IL, US, listed, row

pytestmark = pytest.mark.django_db
WIDE = "Disallow: /*/nonprofits/*/*/\n"


def robots(client):
    return client.get("/robots.txt").content.decode() + "\n"


def sitemap(client):
    return client.get("/sitemap.xml").content.decode()


def test_robots_keeps_register_pages_out_while_the_switch_is_off(client, switches):
    switches(index_unclaimed=False)
    assert WIDE in robots(client)


def test_robots_opens_register_pages_but_not_browse_or_the_removal_form(client, switches):
    switches(index_unclaimed=True)
    text = robots(client)
    assert WIDE not in text
    assert "Disallow: /*/nonprofits/*/browse/" in text
    assert "Disallow: /*/nonprofits/*/*/removal/" in text
    assert "Disallow: /*/nonprofits/*/*/hours/" in text
    assert "Disallow: /*/nonprofits/find/" in text  # unchanged


def test_the_sitemap_lists_only_unclaimed_pages_with_real_content(
    client, us_registry, il_registry, switches
):
    switches(show=True, index_unclaimed=True)
    row()  # real
    row(country="IL", identifier=IL)
    Enrichment.objects.filter(country="IL").update(hidden=True)  # withdrawn
    text = sitemap(client)
    assert f"/en/nonprofits/US/{US}/" in text
    assert f"/nonprofits/IL/{IL}/" not in text


def test_the_sitemap_leaves_out_register_pages_while_the_switch_is_off(
    client, us_registry, switches
):
    switches(show=True, index_unclaimed=False)
    row()
    assert "/nonprofits/US/" not in sitemap(client)


def test_the_sitemap_leaves_out_a_page_without_a_mission_or_with_an_unregistered_number(
    client, us_registry, switches
):
    switches(show=True, index_unclaimed=True)
    row(mission="")
    row(identifier="990000999")  # not in the register
    assert "/nonprofits/US/" not in sitemap(client)


def test_the_removal_form_keeps_a_request_for_staff_and_hides_nothing_itself(
    client, us_registry, switches
):
    switches(show=True)
    row()
    url = reverse("orgs:removal", args=["US", US])
    assert f'href="{url}"' in listed(client).content.decode()
    page = client.get(url)
    assert page.status_code == 200 and page.headers["X-Robots-Tag"] == "noindex, nofollow"
    sent = client.post(url, {"note": "Please remove the phone.", "email": "A@Example.com"})
    assert sent.status_code == 200 and "Thank you" in sent.content.decode()
    request = RemovalRequest.objects.get()
    assert (request.country, request.identifier, request.email) == ("US", US, "a@example.com")
    assert Enrichment.objects.get().hidden is False


def test_the_removal_form_ignores_a_script_and_a_page_that_is_not_listed(
    client, us_registry, switches
):
    switches(show=True)
    from apps.waitlist.views import HONEYPOT  # noqa: PLC0415

    url = reverse("orgs:removal", args=["US", US])
    assert client.post(url, {HONEYPOT: "x", "note": "spam"}).status_code == 200
    assert RemovalRequest.objects.count() == 0
    assert client.get(reverse("orgs:removal", args=["US", "990000999"])).status_code == 404


def test_staff_hide_the_details_from_the_requests_list(
    client, us_registry, switches, staff_user, django_user_model
):
    switches(show=True)
    row()
    RemovalRequest.objects.create(country="US", identifier=US)
    from django.contrib import admin as django_admin  # noqa: PLC0415
    from django.test import RequestFactory  # noqa: PLC0415

    from apps.orgs.admin import RemovalRequestAdmin  # noqa: PLC0415

    model_admin = RemovalRequestAdmin(RemovalRequest, django_admin.site)
    request = RequestFactory().post("/")
    request.user, request._messages = staff_user, type("M", (), {"add": lambda *a, **k: None})()
    model_admin.hide_imported_details(request, RemovalRequest.objects.all())
    assert Enrichment.objects.get().hidden is True and RemovalRequest.objects.get().handled
    assert "We feed people." not in listed(client).content.decode()
