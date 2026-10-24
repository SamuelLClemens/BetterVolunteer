"""Registration with a register number: hit, miss, not active, a bad number, a country with no register, and the confirmation step."""

import pytest

from apps.orgs.models import Organization, RegistryClaim

from .conftest import AMUTA, AMUTA_MISSING, AMUTA_STRUCK_OFF, DETAILS, EIN, EIN_MISSING, url

PAYLOAD = {**DETAILS, "country": "US", "identifier": EIN}


@pytest.fixture
def signed_in(client, stranger):
    client.force_login(stranger)
    return client


def confirm(client, payload, **extra):
    """The second step: the same details plus the confirm button, whose value is the number as normalised."""
    return client.post(
        url("new"), {**payload, "confirm": payload["identifier"].replace("-", ""), **extra}
    )


def test_the_box_carries_the_label_and_help_of_the_chosen_country(
    signed_in, us_registry, il_registry
):
    us = signed_in.get(url("new") + "?country=US").content.decode()
    assert "EIN (Employer Identification Number)" in us and "12-3456789" in us
    il = signed_in.get(url("new") + "?country=IL").content.decode()
    assert "Amuta registration number" in il and "58-012345-6" in il
    assert 'data-registry="' in il  # the script that follows the country choice


def test_the_box_stays_generic_where_there_is_no_register(signed_in):
    html = signed_in.get(url("new") + "?country=US").content.decode()  # US, but nothing loaded yet
    assert "Registry number (optional)" in html and "data-registry" not in html


def test_a_hit_shows_the_official_name_and_city_and_saves_nothing_yet(signed_in, us_registry):
    response = signed_in.post(url("new"), PAYLOAD)
    html = response.content.decode()
    assert response.status_code == 200
    assert "Example Food Bank Inc" in html and "Austin, TX" in html and "IRS Publication 78" in html
    assert "Yes, this is our organization" in html and "No, change the number" in html
    assert not Organization.objects.exists()


def test_confirming_a_hit_registers_it_with_the_match_kept_for_the_reviewer(signed_in, us_registry):
    response = confirm(signed_in, PAYLOAD)
    org = Organization.objects.get()
    claim = org.registry_claim
    assert response.status_code == 302 and org.status == "pending"  # a match never approves
    assert (claim.state, claim.country, claim.identifier) == ("matched", "US", "990000001")
    assert (claim.official_name, claim.official_city) == ("Example Food Bank Inc", "Austin, TX")
    assert org.name == "City Shelter"  # what the registrant typed stays


def test_the_registrant_may_take_the_official_name_and_city(signed_in, us_registry):
    confirm(signed_in, PAYLOAD, use_official="1")
    org = Organization.objects.get()
    assert (org.name, org.city) == ("Example Food Bank Inc", "Austin, TX")


def test_changing_the_number_goes_back_to_the_form_with_everything_kept(signed_in, us_registry):
    response = signed_in.post(url("new"), {**PAYLOAD, "change": "1"})
    html = response.content.decode()
    assert response.status_code == 200 and 'value="City Shelter"' in html and EIN in html
    assert "Is this your organization?" not in html and not Organization.objects.exists()


def test_a_confirmation_for_another_number_is_not_accepted(signed_in, us_registry):
    response = signed_in.post(url("new"), {**PAYLOAD, "confirm": "990000002"})
    assert response.status_code == 200 and not Organization.objects.exists()


def test_a_miss_says_so_kindly_and_still_allows_registration(signed_in, us_registry):
    payload = {**PAYLOAD, "identifier": EIN_MISSING}
    html = signed_in.post(url("new"), payload).content.decode()
    assert "We could not find that number" in html and "you can still register" in html
    assert "Register anyway" in html and not Organization.objects.exists()
    assert confirm(signed_in, payload).status_code == 302
    claim = Organization.objects.get().registry_claim
    assert (
        claim.state == "unmatched" and claim.identifier == "990000099" and claim.official_name == ""
    )


def test_a_body_the_register_lists_as_not_active_is_said_so_and_flagged(signed_in, il_registry):
    payload = {**PAYLOAD, "country": "IL", "identifier": AMUTA_STRUCK_OFF}
    html = signed_in.post(url("new"), payload).content.decode()
    assert "not active" in html and "Register anyway" in html
    assert "Use this name and city" not in html  # not offered for a body that is not active
    confirm(signed_in, payload)
    assert Organization.objects.get().registry_claim.state == "inactive"


def test_an_israeli_number_matches_with_dashes_and_shows_both_names(signed_in, il_registry):
    html = signed_in.post(
        url("new"), {**PAYLOAD, "country": "IL", "identifier": AMUTA}
    ).content.decode()
    assert "Example Association (R.A.)" in html and "amuta number" in html and "589990019" in html


@pytest.mark.parametrize(
    ("country", "number"),
    [("US", "12-345"), ("US", "abc"), ("IL", "589990018"), ("IL", AMUTA_MISSING[:-1])],
)
def test_a_number_of_the_wrong_shape_is_an_inline_error_and_nothing_is_saved(
    signed_in, us_registry, il_registry, country, number
):
    response = signed_in.post(url("new"), {**PAYLOAD, "country": country, "identifier": number})
    html = response.content.decode()
    assert (
        response.status_code == 200 and 'class="errorlist"' in html and "does not look like" in html
    )
    assert not Organization.objects.exists()


def test_a_valid_israeli_number_that_is_not_listed_is_a_miss_not_an_error(signed_in, il_registry):
    html = signed_in.post(
        url("new"), {**PAYLOAD, "country": "IL", "identifier": AMUTA_MISSING}
    ).content.decode()
    assert "We could not find that number" in html


@pytest.mark.parametrize("country", ["other", "US"])
def test_no_register_means_the_manual_flow_exactly_as_before(signed_in, us_registry, country):
    payload = {**PAYLOAD, "country": country, "identifier": "" if country == "US" else EIN}
    if country == "other":  # a country with no adapter: any number typed is ignored
        payload["identifier"] = "anything at all"
    assert signed_in.post(url("new"), payload).status_code == 302
    assert not RegistryClaim.objects.exists() and Organization.objects.get().status == "pending"


def test_a_country_whose_list_was_never_loaded_registers_without_a_check(signed_in):
    assert signed_in.post(url("new"), PAYLOAD).status_code == 302
    assert not RegistryClaim.objects.exists()


def test_a_country_switched_off_in_settings_is_not_checked(signed_in, us_registry, settings):
    settings.REGISTRY_COUNTRIES = ["IL"]
    assert signed_in.post(url("new"), PAYLOAD).status_code == 302
    assert not RegistryClaim.objects.exists()


def test_a_business_is_never_checked_against_a_nonprofit_register(signed_in, us_registry):
    assert signed_in.post(url("new"), {**PAYLOAD, "kind": "business"}).status_code == 302
    assert not RegistryClaim.objects.exists()


def test_visitors_still_join_first(client, us_registry):
    response = client.post(url("new"), PAYLOAD)
    assert response.status_code == 302 and response["Location"].startswith("/en/join/")
    assert not Organization.objects.exists()
