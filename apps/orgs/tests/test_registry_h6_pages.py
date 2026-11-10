"""H6 page tests: a subordinate the IRS Publication 78 lacks has an unclaimed page, an Israeli public-benefit company and an endowment are found by name, and every page names its own source."""

import pytest
from django.urls import reverse

from apps.orgs import services
from apps.orgs.models import (
    Organization,
    RegistryClaim,
    RegistryEntry,
    RegistryKind,
    RegistryStatus,
)
from apps.orgs.registry import listing
from apps.orgs.registry import services as registry

from .conftest import DETAILS, _entry, url

CHAPEL, GROUP_HALL = (
    "990100001",
    "990100002",
)  # BMF entries Publication 78 lacks: a church, a group-ruling subordinate
COMPANY, ENDOWMENT = "519990014", "599990017"
BMF_NAME = "IRS Exempt Organizations Business Master File"


@pytest.fixture
def h6_registry(db):
    """What a load of the two new lists leaves: US subordinates and a church, an Israeli company and an endowment (synthetic names and numbers)."""
    active = RegistryStatus.ACTIVE
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", CHAPEL, "EXAMPLE HILLSIDE CHAPEL", "Austin, TX", active, RegistryKind.CHURCH),
            _entry("US", GROUP_HALL, "EXAMPLE POST 12 HALL", "Dallas, TX", active, RegistryKind.GROUP_SUBORDINATE),
            _entry("IL", COMPANY, 'בית ספר לדוגמה בע"מ (חל"צ)', "נס ציונה", active, RegistryKind.COMPANY, "Example School Ltd (CC)"),
            _entry("IL", ENDOWMENT, 'הקדש לדוגמה-קרן לב"י', "", active, RegistryKind.ENDOWMENT),
        ]
    )  # fmt: skip


def listed(number, country):
    return url("listed", country=country, number=number)


def names(found):
    return [entry.name for entry in found]


# --- Found by name, the way the Log hours page searches ------------------------------------------


def test_a_subordinate_missing_from_publication_78_has_an_unclaimed_page(client, h6_registry):
    response = client.get(listed(GROUP_HALL, "US"))
    html = response.content.decode()
    assert response.status_code == 200 and "EXAMPLE POST 12 HALL" in html and "Unclaimed" in html
    assert f"Group-ruling subordinate (EIN ending {GROUP_HALL[-4:]})" in html
    assert f"Source: {BMF_NAME}" in html and "IRS Publication 78" not in html
    assert (
        response["X-Robots-Tag"] == "noindex, nofollow"
    )  # unclaimed pages stay out of search engines


def test_a_church_is_found_by_name_and_by_number_and_says_what_it_is(client, h6_registry):
    found = client.get(url("find"), {"country": "US", "q": "hillside chapel"})
    assert names(found.context["results"]) == ["EXAMPLE HILLSIDE CHAPEL"]
    assert names(client.get(url("find"), {"country": "US", "q": CHAPEL}).context["results"]) == [
        "EXAMPLE HILLSIDE CHAPEL"
    ]
    assert "Church (EIN ending 0001)" in client.get(listed(CHAPEL, "US")).content.decode()


def test_a_public_benefit_company_and_an_endowment_are_found_by_name(h6_registry):
    for typed, expected in (
        ("בית ספר לדוגמה", COMPANY),
        ("לדוגמה בעמ", COMPANY),
        ("Example School", COMPANY),
        ("הקדש לדוגמה", ENDOWMENT),
        ("קרן לבי", ENDOWMENT),
    ):
        _joined, entries, _more, _slow = listing.find_all(typed, "IL")
        assert [entry.identifier for entry in entries] == [expected], typed


def test_the_israeli_page_names_the_kind_the_number_and_the_licence(client, h6_registry):
    company = client.get(listed(COMPANY, "IL")).content.decode()
    assert "Public-benefit company (company number ending 0014)" in company
    assert "Source: Registrar of Amutot, Ministry of Justice (data.gov.il)" in company
    endowment = client.get(listed(ENDOWMENT, "IL")).content.decode()
    assert "Public endowment (endowment file number ending 0017)" in endowment
    assert (
        "Source: Registrar of Endowments, Ministry of Justice (data.gov.il), Creative Commons Attribution"
        in endowment
    )
    assert "Location" not in endowment  # the endowment register gives no city


def test_a_hebrew_page_for_an_endowment_opens(client, h6_registry):
    response = client.get(f"/he/nonprofits/IL/{ENDOWMENT}/")
    assert response.status_code == 200 and "הקדש לדוגמה" in response.content.decode()


def test_a_number_not_active_in_the_register_has_no_page(client, h6_registry):
    RegistryEntry.objects.filter(identifier=ENDOWMENT).update(status=RegistryStatus.INACTIVE)
    assert client.get(listed(ENDOWMENT, "IL")).status_code == 404
    assert listing.find_all("הקדש לדוגמה", "IL")[1] == []


# --- Claiming and the badge ---------------------------------------------------------------------


def claim(org, number, country="US", state="matched"):
    return RegistryClaim.objects.create(
        org=org, country=country, identifier=number, state=state, official_name="Official"
    )


def test_a_claimed_subordinate_sends_everyone_to_the_nonprofits_own_page(
    client, h6_registry, org, stranger
):
    claim(org, GROUP_HALL)
    for visitor in (None, stranger):  # anonymous and another person, as for any register entry
        if visitor:
            client.force_login(visitor)
        response = client.get(listed(GROUP_HALL, "US"))
        assert response.status_code == 302 and response["Location"] == org.get_absolute_url()


def test_a_waiting_claim_on_a_church_hides_the_button_and_the_claimant(client, h6_registry, owner):
    waiting = services.register(owner, {**DETAILS, "name": "Secret Claimant Group"})
    claim(waiting, CHAPEL)
    html = client.get(listed(CHAPEL, "US")).content.decode()
    assert "A claim is waiting for review" in html and "Secret Claimant Group" not in html


def test_the_badge_of_a_matched_nonprofit_names_the_list_its_number_came_from(h6_registry, org):
    claim(org, GROUP_HALL)
    assert registry.badge(org) == {
        "text": f"Registered nonprofit (US EIN ending {GROUP_HALL[-4:]})",
        "source": BMF_NAME,
    }
    Organization.objects.filter(pk=org.pk).update(country="IL")
    RegistryClaim.objects.filter(org=org).update(country="IL", identifier=COMPANY)
    badge = registry.badge(Organization.objects.get(pk=org.pk))
    assert badge["text"] == "Registered nonprofit (IL company number ending 0014)"


def test_the_registry_check_names_the_source_of_what_it_found_and_of_what_it_did_not(
    client, stranger, h6_registry
):
    client.force_login(stranger)
    payload = {**DETAILS, "country": "IL", "identifier": ENDOWMENT}
    found = client.post(url("new"), payload).content.decode()
    assert "endowment file number" in found and "Creative Commons Attribution" in found
    missed = client.post(url("new"), {**payload, "identifier": "599990025"}).content.decode()
    assert "Registrar of Amutot" in missed and "Registrar of Endowments" in missed


def test_the_search_page_reaches_a_company_without_any_reload_of_the_sources(client, h6_registry):
    client.cookies["bv_market"] = "IL"
    response = client.get(reverse("orgs:find"), {"q": "בית ספר"})
    assert names(response.context["results"]) == ['בית ספר לדוגמה בע"מ (חל"צ)']
