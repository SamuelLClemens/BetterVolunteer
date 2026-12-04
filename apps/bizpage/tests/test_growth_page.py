"""The growth section of a business page and its CSV (BZ3): only the team of an approved business reads them, only while the switch is on, every figure is under the floor of 10 people, and nothing names a member."""

import csv
import io
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.orgs.models import Organization

from .. import growth
from .helpers import people, scan

pytestmark = pytest.mark.django_db
LATELY = timezone.now() - timedelta(days=5)


@pytest.fixture
def busy(pledged, django_user_model, page_switch):
    """Corner Shop with 12 new volunteer-customers this season and the growth switch on."""
    page_switch(growth_enabled=True)
    for token, member in enumerate(people(django_user_model, 12, "guest"), 1):
        scan(pledged, member, LATELY, token)
    return pledged


def page(client, business):
    return client.get(business.get_absolute_url()).content.decode()


def table(response):
    """The CSV as rows, without the byte order mark."""
    return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_the_team_reads_the_growth_numbers_on_its_page(client, busy, shop_owner):
    client.force_login(shop_owner)
    html = page(client, busy)
    assert 'id="growth-title"' in html and "Only your team sees this" in html
    assert "<dt>New volunteer-customers</dt><dd>12</dd>" in html
    assert '<dt>Returning volunteer-customers</dt><dd class="is-hidden">Fewer than 10</dd>' in html
    assert reverse("bizpage:growth_csv", args=[busy.slug]) in html


@pytest.mark.parametrize("who", ["admin_user", "shop_owner"])
def test_an_owner_or_admin_reads_it(client, busy, request, who):
    client.force_login(request.getfixturevalue(who))
    assert "growth-title" in page(client, busy)


def test_other_team_members_do_not(client, busy, staff_user):
    client.force_login(staff_user)
    assert "growth-title" not in page(client, busy)
    assert client.get(reverse("bizpage:growth_csv", args=[busy.slug])).status_code == 403


def test_nobody_else_reads_it(client, busy, stranger, make_business):
    assert "growth-title" not in page(client, busy)  # a visitor
    client.force_login(stranger)
    assert "growth-title" not in page(client, busy)  # a member of no business
    boss = make_business("Other Shop").memberships.get(role="owner").user
    client.force_login(boss)
    assert "growth-title" not in page(client, busy)  # the owner of another business


def test_nothing_is_counted_while_the_switch_is_off(
    client, busy, shop_owner, page_switch, monkeypatch
):
    page_switch()  # every switch off
    monkeypatch.setattr(growth, "collect", lambda *a, **k: pytest.fail("counted while off"))
    client.force_login(shop_owner)
    assert "growth-title" not in page(client, busy)
    assert client.get(reverse("bizpage:growth_csv", args=[busy.slug])).status_code == 404


def test_a_page_not_yet_approved_shows_no_numbers(client, page_switch, pending_shop):
    page_switch(growth_enabled=True)
    client.force_login(pending_shop.memberships.get(role="owner").user)
    response = client.get(pending_shop.get_absolute_url())
    assert response.status_code == 200 and "growth-title" not in response.content.decode()


def test_a_nonprofit_page_is_unchanged(client, org, owner, page_switch):
    page_switch(growth_enabled=True)
    client.force_login(owner)
    assert "growth-title" not in page(client, org)
    assert client.get(reverse("bizpage:growth_csv", args=[org.slug])).status_code == 404


def test_no_member_is_named_on_the_page_or_in_the_file(client, busy, shop_owner):
    client.force_login(shop_owner)
    html = page(client, busy)
    sheet = client.get(reverse("bizpage:growth_csv", args=[busy.slug])).content.decode("utf-8-sig")
    for text in (html, sheet):
        assert "Guest " not in text and "guest" not in text.lower().replace("growth", "")
        assert "@example.com" not in text.replace("hello@example.com", "")


def test_the_dashboard_links_to_the_numbers_while_they_are_on(
    client, busy, shop_owner, page_switch
):
    client.force_login(shop_owner)
    dashboard = reverse("orgs:dashboard", args=[busy.slug])
    html = client.get(dashboard).content.decode()
    assert f'href="{busy.get_absolute_url()}#growth-title">Growth numbers</a>' in html
    page_switch()
    assert "Growth numbers" not in client.get(dashboard).content.decode()


def test_the_csv_holds_the_page_figures_and_hides_what_the_page_hides(client, busy, shop_owner):
    client.force_login(shop_owner)
    response = client.get(reverse("bizpage:growth_csv", args=[busy.slug]))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert response["Content-Disposition"].startswith('attachment; filename="growth-corner-shop-')
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = table(response)
    assert rows[0] == ["Growth numbers", "Corner Shop"] and rows[4] == ["Figure", "Value"]
    assert ["New volunteer-customers", "12"] in rows
    assert ["Returning volunteer-customers", "Fewer than 10"] in rows
    assert ["Units claimed", "Fewer than 10"] in rows


def test_the_csv_is_for_the_team_only(client, busy, stranger, admin_user):
    url = reverse("bizpage:growth_csv", args=[busy.slug])
    assert client.get(url).status_code == 302  # a visitor is sent to log in
    client.force_login(stranger)
    assert client.get(url).status_code == 404
    client.force_login(admin_user)
    assert client.get(url).status_code == 200


def test_a_business_name_that_could_run_as_a_formula_is_made_plain_text(client, busy, shop_owner):
    Organization.objects.filter(pk=busy.pk).update(name="=HYPERLINK(1)")
    client.force_login(shop_owner)
    rows = table(client.get(reverse("bizpage:growth_csv", args=[busy.slug])))
    assert rows[0][1] == "'=HYPERLINK(1)"
