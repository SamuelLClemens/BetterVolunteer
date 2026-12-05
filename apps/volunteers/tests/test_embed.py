"""The widget and the badge (NP2 part 2): any site may frame them while the strict policy stays otherwise, only an approved nonprofit shows, its own causes only, and only its team gets the codes."""

import pytest
from django.urls import reverse
from django.utils.html import escape

from apps.events import causes
from apps.nearme.models import OrgCause
from apps.orgs.models import Organization

from .conftest import with_settings


@pytest.fixture
def embed_on(monkeypatch):
    with_settings(monkeypatch, embed_enabled=True)


def widget(slug):
    return reverse("volunteers:embed_widget", args=[slug])


def badge(slug):
    return reverse("volunteers:embed_badge", args=[slug])


def snippet(slug):
    return reverse("volunteers:snippet", args=[slug])


def test_the_widget_and_badge_are_404_while_the_switch_is_off(client, org):
    assert client.get(widget(org.slug)).status_code == 404
    assert client.get(badge(org.slug)).status_code == 404


def test_the_widget_shows_its_own_name_and_causes_only(client, org, rival, embed_on):
    OrgCause.objects.create(org=org, cause="food")
    OrgCause.objects.create(org=rival, cause="animals")
    html = client.get(widget(org.slug)).content.decode()
    assert org.name in html and escape(str(causes.label("food"))) in html
    assert rival.name not in html and escape(str(causes.label("animals"))) not in html


def test_the_framed_pages_keep_the_strict_policy_and_may_be_framed_anywhere(client, org, embed_on):
    for url in (widget(org.slug), badge(org.slug)):
        response = client.get(url)
        policy = response["Content-Security-Policy"]
        assert "frame-ancestors *" in policy and "script-src 'self'" in policy
        assert "unsafe-inline" not in policy and not response.has_header("X-Frame-Options")
        assert response["Cross-Origin-Resource-Policy"] == "cross-origin"
        html = response.content.decode()
        assert "<script" not in html and "style=" not in html


def test_the_badge_links_to_the_nonprofit_page_in_a_new_tab(client, org, embed_on):
    html = client.get(badge(org.slug)).content.decode()
    assert reverse("orgs:page", args=[org.slug]) in html and 'target="_blank"' in html


def test_a_business_a_pending_registration_and_an_unknown_name_are_404(
    client, rival, pending_org, embed_on
):
    Organization.objects.filter(pk=rival.pk).update(kind="business")
    assert client.get(widget(rival.slug)).status_code == 404
    assert client.get(badge(pending_org.slug)).status_code == 404
    assert client.get(widget("no-such-nonprofit")).status_code == 404


def test_only_the_team_gets_the_codes(client, org, owner, coordinator, volunteer, rival, embed_on):
    assert client.get(snippet(org.slug)).status_code == 302
    client.force_login(volunteer)
    assert client.get(snippet(org.slug)).status_code == 404
    client.force_login(rival.memberships.first().user)
    assert client.get(snippet(org.slug)).status_code == 404
    for member in (owner, coordinator):
        client.force_login(member)
        html = client.get(snippet(org.slug)).content.decode()
        assert widget(org.slug) in html and badge(org.slug) in html


def test_the_codes_stay_hidden_while_the_switch_is_off(client, org, owner):
    client.force_login(owner)
    assert client.get(snippet(org.slug)).status_code == 404


def test_the_team_page_offers_share_links_for_the_page_address(client, org, owner, embed_on):
    client.force_login(owner)
    html = client.get(snippet(org.slug)).content.decode()
    page = reverse("orgs:page", args=[org.slug])
    assert "https://www.facebook.com/sharer/sharer.php?u=" in html and "wa.me/?text=" in html
    assert "mailto:?subject=" in html and page.replace("/", "%2F") in html


def test_the_volunteer_list_links_to_the_team_pages_only_while_switched_on(
    client, org, owner, monkeypatch
):
    client.force_login(owner)
    with_settings(monkeypatch, embed_enabled=True, demand_enabled=True)
    html = client.get(reverse("volunteers:list", args=[org.slug])).content.decode()
    assert snippet(org.slug) in html and reverse("volunteers:demand", args=[org.slug]) in html
    with_settings(monkeypatch, embed_enabled=False, demand_enabled=False)
    html = client.get(reverse("volunteers:list", args=[org.slug])).content.decode()
    assert snippet(org.slug) not in html and "team-links" not in html
