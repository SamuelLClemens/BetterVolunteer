"""Review tests: what the admin reviewer sees (match, name difference, conflict), the public badge, and who can see what."""

import pytest
from django.urls import reverse

from apps.orgs import services
from apps.orgs.models import RegistryClaim
from apps.orgs.registry import services as registry

from .conftest import DETAILS, EIN, url

FOOD_BANK = {"official_name": "Example Food Bank Inc", "official_city": "Austin, TX"}


def claim(org, state="matched", country="US", identifier="990000001", **extra):
    return RegistryClaim.objects.create(
        org=org, country=country, identifier=identifier, state=state, **{**FOOD_BANK, **extra}
    )


@pytest.fixture
def boss(client, django_user_model):
    user = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(user)
    return user


# --- Conflicts: two organizations give the same number -------------------------------------------


def test_two_organizations_with_one_number_are_both_flagged_and_neither_is_approved(
    client, us_registry, stranger, owner
):
    payload = {**DETAILS, "country": "US", "identifier": EIN}
    for person, name in ((owner, "City Shelter"), (stranger, "Shelter Two")):
        client.force_login(person)
        client.post(url("new"), {**payload, "name": name, "confirm": "990000001"})
    first, second = (c.org for c in RegistryClaim.objects.order_by("id"))
    assert registry.in_conflict(first) and registry.in_conflict(second)
    assert first.status == second.status == "pending"
    assert "another organization gave this number" in registry.flags(second)


def test_the_second_registrant_is_told_before_confirming_without_naming_anyone(
    client, us_registry, stranger, owner
):
    claim(services.register(owner, DETAILS))
    client.force_login(stranger)
    html = client.post(
        url("new"), {**DETAILS, "country": "US", "identifier": EIN, "name": "Shelter Two"}
    ).content.decode()
    assert "Another organization has already registered with this number" in html
    assert "City Shelter" not in html


def test_a_rejected_or_closed_claim_no_longer_counts(org, other_org):
    claim(org), claim(other_org)
    assert registry.in_conflict(org)
    services.review(other_org, "rejected", None, "Not the same body")
    org.refresh_from_db()
    assert not registry.in_conflict(org)


# --- The public badge ----------------------------------------------------------------------------


def test_a_matched_approved_nonprofit_shows_a_quiet_badge_with_the_last_four_only(client, org):
    claim(org)
    html = client.get(org.get_absolute_url()).content.decode()
    assert (
        "Registered nonprofit (US EIN ending 0001)" in html and "Source: IRS Publication 78" in html
    )
    assert "990000001" not in html and "99-0000001" not in html


def test_the_israeli_equivalent_names_the_amuta_number(client, org):
    org.country = "IL"
    org.save()
    claim(org, country="IL", identifier="589990019")
    assert (
        "Registered nonprofit (IL amuta number ending 0019)"
        in client.get(org.get_absolute_url()).content.decode()
    )


@pytest.mark.parametrize("state", ["unmatched", "inactive"])
def test_no_badge_unless_the_register_found_an_active_body(client, org, state):
    claim(org, state=state)
    assert "Registered nonprofit" not in client.get(org.get_absolute_url()).content.decode()


def test_no_badge_while_the_organization_is_pending_and_its_page_stays_private(client, org, owner):
    claim(org)
    services.review(org, "pending", None)
    assert registry.badge(org) is None
    assert (
        client.get(org.get_absolute_url()).status_code == 404
    )  # anonymous people cannot see a pending page
    client.force_login(owner)
    assert "Registered nonprofit" not in client.get(org.get_absolute_url()).content.decode()


def test_no_badge_after_the_country_changes_or_for_a_business_or_in_a_conflict(org, other_org):
    claim(org)
    assert registry.badge(org)
    org.country = "IL"
    assert registry.badge(org) is None  # the match was for the United States
    org.country = "US"
    claim(other_org, identifier="990000001")  # a second organization with the same number
    assert registry.badge(org) is None
    other_org.registry_claim.delete()
    org.kind = "business"
    assert registry.badge(org) is None


def test_a_page_without_a_claim_has_no_badge(client, org):
    assert "Registered nonprofit" not in client.get(org.get_absolute_url()).content.decode()


# --- Name differences ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("typed", "differs"),
    [
        ("Example Food Bank", False),  # the legal form is left out
        ("EXAMPLE FOOD BANK, INC.", False),
        ("The Example Food Bank of Austin", False),  # contains the official name
        ("Example Foodbank", False),  # close enough
        ("City Shelter", True),
    ],
)
def test_a_name_that_is_not_roughly_the_registers_is_flagged(org, typed, differs):
    assert registry.names_differ(typed, claim(org)) is differs


def test_either_language_of_an_official_name_counts(org):
    both = claim(
        org,
        country="IL",
        identifier="589990019",
        official_name='עמותת דוגמה (ע"ר)',
        official_name_alt="Example Association (R.A.)",
    )
    assert not registry.names_differ("Example Association", both)
    assert registry.names_differ("City Shelter", both)


# --- What the reviewer sees in the admin ------------------------------------------------------


def test_the_review_list_shows_match_name_difference_and_conflict(client, boss, org, other_org):
    claim(org), claim(other_org, state="unmatched", official_name="", official_city="")
    html = client.get(reverse("admin:orgs_organization_changelist")).content.decode()
    assert "Matched · name differs · another organization gave this number" in html
    assert "Not found · another organization gave this number" in html


def test_the_review_list_can_be_filtered_by_the_register_result(client, boss, org, other_org):
    claim(org), claim(other_org, state="unmatched", identifier="990000099")
    html = client.get(
        reverse("admin:orgs_organization_changelist") + "?registry_claim__state__exact=unmatched"
    ).content.decode()
    assert "Corner Cafe" in html and "City Shelter" not in html


def test_the_change_page_shows_the_full_number_the_register_words_and_the_flags(client, boss, org):
    claim(org)
    html = client.get(reverse("admin:orgs_organization_change", args=[org.pk])).content.decode()
    assert "990000001" in html and "Example Food Bank Inc" in html and "Austin, TX" in html
    assert (
        "name differs" in html
        and "does not prove the registrant represents" in html
        and "Matched" in html
    )


def test_the_match_is_text_on_the_change_page_with_nothing_to_edit(client, boss, org):
    claim(org)
    html = client.get(reverse("admin:orgs_organization_change", args=[org.pk])).content.decode()
    assert 'name="registry_claim' not in html and 'name="registry_info' not in html


def test_an_organization_with_no_number_says_so(client, boss, org):
    html = client.get(reverse("admin:orgs_organization_change", args=[org.pk])).content.decode()
    assert "No register number was given." in html


def test_only_staff_see_any_of_it(client, org, owner, stranger):
    claim(org)
    pages = [
        reverse("admin:orgs_organization_changelist"),
        reverse("admin:orgs_organization_change", args=[org.pk]),
    ]
    for person in (
        None,
        owner,
        stranger,
    ):  # anonymous, the organization's own owner, another organization's person
        if person:
            client.force_login(person)
        for page in pages:
            response = client.get(page)
            assert response.status_code == 302 and "/login/" in response["Location"]


def test_the_team_pages_of_another_organization_stay_closed(client, org, other_org, stranger):
    claim(org)
    client.force_login(stranger)  # runs another organization
    assert client.get(url("dashboard", org)).status_code == 404
    assert client.get(url("edit", org)).status_code == 404
    assert "990000001" not in client.get(other_org.get_absolute_url()).content.decode()
