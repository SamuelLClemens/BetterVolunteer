"""BV-UI-R5: a matched nonprofit's imported logo shows beside its name on the Opportunities and Find cards, and only when its own page would show it."""

import pytest
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.media import services as media
from apps.orgs.models import Enrichment, RegistryClaim

from .test_enrich_parts import picture

pytestmark = pytest.mark.django_db
NUMBER = "990000001"
PAGES = ("/en/opportunities/", "/en/find/")


@pytest.fixture
def listed_day(org):
    RegistryClaim.objects.create(org=org, country="US", identifier=NUMBER, state="matched")
    make_day(org, title="Pantry shift")
    logo = media.accept_import(picture(), "org_logo", 256)
    Enrichment.objects.create(
        country="US", identifier=NUMBER, fetched_at=timezone.now(), sources="irs990", logo=logo
    )
    return logo


@pytest.mark.parametrize("page", PAGES)
def test_the_logo_shows_beside_the_name_while_the_switch_is_on(client, listed_day, switches, page):
    switches(show=True)
    html = client.get(page).content.decode()
    assert 'class="org-mark"' in html and f"/images/{listed_day.key}/" in html
    assert 'width="24" height="24"' in html  # the picture's size is fixed, so the card never jumps


@pytest.mark.parametrize("page", PAGES)
def test_nothing_shows_when_the_switch_is_off(client, listed_day, switches, page):
    switches(show=False)
    assert 'class="org-mark"' not in client.get(page).content.decode()


@pytest.mark.parametrize("page", PAGES)
def test_a_hidden_row_or_an_unmatched_claim_shows_no_logo(client, listed_day, switches, page):
    switches(show=True)
    Enrichment.objects.update(hidden=True)
    assert 'class="org-mark"' not in client.get(page).content.decode()
    Enrichment.objects.update(hidden=False)
    RegistryClaim.objects.update(state="unmatched")
    assert 'class="org-mark"' not in client.get(page).content.decode()


def test_an_organisation_without_a_claim_shows_the_card_as_before(client, org, switches):
    switches(show=True)
    make_day(org, title="Pantry shift")
    html = client.get("/en/opportunities/").content.decode()
    assert "Pantry shift" in html and 'class="org-mark"' not in html
