"""Near-me pages: the logo on a card, the team's causes page, and that nothing about a visitor is kept."""

from types import SimpleNamespace

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.media import services as media
from apps.nearme import models, places, search
from apps.nearme.models import OrgCause
from apps.orgs.models import Enrichment, RegistryClaim
from apps.orgs.tests.test_enrich_parts import picture

from .conftest import member

pytestmark = pytest.mark.django_db


def test_a_matched_nonprofits_logo_shows_on_its_card(cities, monkeypatch):
    org = cities["austin"]
    RegistryClaim.objects.create(org=org, country="US", identifier="990000001", state="matched")
    logo = media.accept_import(picture(), "org_logo", 256)
    Enrichment.objects.create(
        country="US", identifier="990000001", fetched_at=timezone.now(), logo=logo
    )
    monkeypatch.setattr(search.show, "settings", lambda: SimpleNamespace(show=True))
    card = search.near("US", "", places.locate("US", "Austin"), 5).cards[0]
    assert card.logo == f"/images/{logo.key}/"
    Enrichment.objects.update(hidden=True)  # an owner or staff withdrew what was imported
    assert search.near("US", "", places.locate("US", "Austin"), 5).cards[0].logo == ""


def test_the_team_picks_causes_and_only_owners_and_admins_may(
    client, cities, owner, django_user_model
):
    org = cities["austin"]
    url = reverse("nearme:causes", args=[org.slug])
    client.force_login(owner)
    assert client.get(url).status_code == 200
    assert client.post(url, {"causes": ["food", "children"]}).status_code == 302
    assert set(OrgCause.objects.filter(org=org).values_list("cause", flat=True)) == {
        "food",
        "children",
    }
    assert (
        client.post(
            url, {"causes": ["food", "children", "education", "housing", "health", "x"]}
        ).status_code
        == 200
    )
    assert OrgCause.objects.filter(org=org).count() == 2  # nothing changed
    helper = django_user_model.objects.create_user("coral@example.com", display_name="Coral")
    member(org, helper, "coordinator")
    client.force_login(helper)
    assert client.get(url).status_code == 200
    assert client.post(url, {"causes": []}).status_code == 403
    client.logout()
    assert client.get(url).status_code == 302  # to log in
    stranger = django_user_model.objects.create_user("sam@example.com", display_name="Sam")
    client.force_login(stranger)
    assert client.get(url).status_code == 404


def test_no_table_holds_anything_about_a_visitor():
    for model in (models.OrgPlace, models.OrgCause):
        names = {f.name for f in model._meta.get_fields()}
        assert not names & {"user", "session", "ip", "ip_address", "visitor", "query"}
    assert {f.name for f in models.OrgPlace._meta.get_fields()} == {
        "id",
        "org",
        "country",
        "latitude",
        "longitude",
    }
