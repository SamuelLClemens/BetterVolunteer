"""Unclaimed page tests (G1): search by name, other-language name and number; the page for a register entry; the claim that starts from it and reaches the admin."""

import pytest
from django.db import OperationalError
from django.urls import reverse

from apps.orgs import services
from apps.orgs.models import Organization, RegistryClaim, RegistryEntry
from apps.orgs.registry import listing

from .conftest import AMUTA_STRUCK_OFF, DETAILS, EIN, _entry, url

FOOD_BANK = "990000001"  # "Example Food Bank Inc", Austin, TX (conftest us_registry)
YOUTH = "990000002"  # "Example Youth League", Dallas, TX
IL_AMUTA = "589990019"  # a Hebrew name with an English one (conftest il_registry)


def listed(number=FOOD_BANK, country="US"):
    return url("listed", country=country, number=number)


def claim_for(org, identifier=FOOD_BANK, state="matched"):
    return RegistryClaim.objects.create(
        org=org,
        country="US",
        identifier=identifier,
        state=state,
        official_name="Example Food Bank Inc",
    )


def result_names(response):
    return [entry.name for entry in response.context["results"]]


# --- Search ---------------------------------------------------------------------------------------


def test_anyone_finds_an_unclaimed_nonprofit_by_a_part_of_its_name(client, us_registry):
    response = client.get(url("find"), {"country": "US", "q": "food BANK"})
    assert response.status_code == 200
    assert result_names(response) == ["Example Food Bank Inc"]
    assert f'href="{listed()}"' in response.content.decode()


def test_every_word_must_match_and_results_come_in_name_order(client, us_registry):
    both = client.get(url("find"), {"country": "US", "q": "example"})
    assert result_names(both) == ["Example Food Bank Inc", "Example Youth League"]
    none = client.get(url("find"), {"country": "US", "q": "example shelter"})
    assert result_names(none) == []


def test_the_register_number_finds_it_with_or_without_dashes(client, us_registry):
    for typed in (EIN, FOOD_BANK):
        response = client.get(url("find"), {"country": "US", "q": typed})
        assert result_names(response) == ["Example Food Bank Inc"]


def test_the_other_language_name_is_searched_too(client, il_registry):
    client.cookies["bv_market"] = "IL"
    for typed in ("Example Association", "דוגמה"):
        response = client.get(url("find"), {"country": "IL", "q": typed})
        assert [entry.identifier for entry in response.context["results"]] == [IL_AMUTA]


def test_a_struck_off_organization_is_not_found(client, il_registry):
    client.cookies["bv_market"] = "IL"
    response = client.get(url("find"), {"country": "IL", "q": AMUTA_STRUCK_OFF})
    assert result_names(response) == []
    assert "Nothing found" in response.content.decode()


def test_a_search_stays_inside_the_visitors_market(client, us_registry, il_registry):
    for market, other in (("IL", "US"), ("US", "IL")):
        client.cookies["bv_market"] = market
        for asked in (market, other, None):  # a country in the address changes nothing (M1)
            query = {"q": "example", **({"country": asked} if asked else {})}
            response = client.get(url("find"), query)
            assert {entry.country for entry in response.context["results"]} == {market}
            assert [code for code, _label in response.context["countries"]] == [market]


def test_short_text_and_no_text_search_nothing(client, us_registry):
    empty = client.get(url("find"), {"country": "US"})
    assert empty.context["results"] == [] and "Nothing found" not in empty.content.decode()
    short = client.get(url("find"), {"country": "US", "q": "ex"})
    assert short.context["too_short"] and short.context["results"] == []


def test_a_search_with_no_hit_offers_to_register_by_hand(client, us_registry):
    html = client.get(url("find"), {"country": "US", "q": "zzz nothing"}).content.decode()
    assert "Nothing found" in html and "kind=nonprofit&amp;country=US" in html


def test_only_the_first_twenty_are_shown(client, db):
    RegistryEntry.objects.bulk_create(
        _entry("US", f"98000{n:04d}", f"Sample Pantry {n:02d}", "Austin, TX", 1, 1)
        for n in range(25)
    )
    response = client.get(url("find"), {"country": "US", "q": "sample pantry"})
    assert len(response.context["results"]) == 20 and response.context["more"]
    assert "Showing the first 20" in response.content.decode()


def test_a_search_that_runs_out_of_time_says_so(client, us_registry, monkeypatch):
    def boom(*_args, **_kwargs):
        raise OperationalError("canceling statement due to statement timeout")

    monkeypatch.setattr(listing.transaction, "atomic", boom)
    response = client.get(url("find"), {"country": "US", "q": "example"})
    assert response.status_code == 200 and response.context["slow"]
    assert "took too long" in response.content.decode()


def test_a_country_that_is_switched_off_is_not_offered(client, us_registry, il_registry, settings):
    settings.REGISTRY_COUNTRIES = ["US"]
    response = client.get(url("find"), {"country": "IL", "q": "example"})
    assert response.context["country"] == "US" and response.context["countries"][0][0] == "US"
    assert client.get(listed(IL_AMUTA, "IL")).status_code == 404


def test_with_no_register_loaded_the_page_offers_the_manual_registration(client, db):
    response = client.get(url("find"))
    assert response.status_code == 200 and response.context["countries"] == []
    assert "not available yet" in response.content.decode()


def test_search_pages_are_not_for_search_engines(client, us_registry):
    response = client.get(url("find"), {"country": "US", "q": "example"})
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert '<meta name="robots" content="noindex, nofollow">' in response.content.decode()


# --- The page of one register entry ---------------------------------------------------------------


def test_an_unclaimed_page_names_the_nonprofit_and_offers_one_action(client, us_registry):
    response = client.get(listed())
    html = response.content.decode()
    assert response.status_code == 200
    assert "Example Food Bank Inc" in html and "Austin, TX" in html and "Unclaimed" in html
    assert "ending 0001" in html and "IRS" in html
    assert html.count("I work here") >= 1
    assert (
        f'href="{reverse("orgs:new")}?kind=nonprofit&amp;country=US&amp;number={FOOD_BANK}"' in html
    )


def test_an_unclaimed_page_is_noindex_and_creates_nothing(client, us_registry):
    before = Organization.objects.count()
    response = client.get(listed())
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert '<meta name="robots" content="noindex, nofollow">' in response.content.decode()
    assert Organization.objects.count() == before


def test_the_page_shows_both_names_when_the_register_gives_two(client, il_registry):
    html = client.get(listed(IL_AMUTA, "IL")).content.decode()
    assert "Example Association (R.A.)" in html and "חיפה" in html


@pytest.mark.parametrize(
    ("country", "number"),
    [
        ("US", "990000099"),  # a valid number the register does not hold
        ("US", "12"),  # not the shape of an EIN
        ("US", "abc"),
        ("IL", AMUTA_STRUCK_OFF),  # struck off: not offered for claiming
        ("FR", "990000001"),  # no adapter
        ("us", "990000099"),
    ],
)
def test_pages_that_are_not_an_active_entry_are_404(
    client, us_registry, il_registry, country, number
):
    assert client.get(listed(number, country)).status_code == 404


def test_the_page_is_read_only(client, us_registry):
    assert client.post(listed()).status_code == 405


def test_a_lower_case_country_in_the_address_still_finds_the_page(client, us_registry):
    assert client.get(listed(FOOD_BANK, "us")).status_code == 200


def test_a_claimed_page_sends_people_to_the_nonprofits_own_page(client, us_registry, org):
    claim_for(org)
    response = client.get(listed())
    assert response.status_code == 302 and response["Location"] == org.get_absolute_url()


def test_a_waiting_claim_hides_the_button_and_never_names_the_claimant(client, us_registry, owner):
    pending = services.register(owner, {**DETAILS, "name": "Secret Claimant Group"})
    claim_for(pending)
    html = client.get(listed()).content.decode()
    assert "A claim is waiting for review" in html and "I work here" not in html
    assert "Secret Claimant Group" not in html


@pytest.mark.parametrize("status", ["rejected", "closed"])
def test_a_page_whose_claim_failed_is_unclaimed_again(client, us_registry, owner, status):
    failed = services.register(owner, DETAILS)
    claim_for(failed)
    services.review(failed, status, None)
    html = client.get(listed()).content.decode()
    assert "Unclaimed" in html and "I work here" in html


# --- The claim ------------------------------------------------------------------------------------


def test_a_signed_out_visitor_joins_first_and_comes_straight_back(client, us_registry):
    claim = client.get(listed()).context["claim_url"]
    response = client.get(claim)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("accounts:join"))
    assert "next=" in response["Location"] and "number%3D990000001" in response["Location"]


def test_the_claim_form_arrives_filled_in_from_the_register(client, us_registry, stranger):
    client.force_login(stranger)
    form = client.get(client.get(listed()).context["claim_url"]).context["form"]
    assert form.initial["identifier"] == FOOD_BANK
    assert form.initial["name"] == "Example Food Bank Inc" and form.initial["city"] == "Austin, TX"
    assert form.initial["kind"] == "nonprofit" and form.initial["country"] == "US"


@pytest.mark.parametrize(
    "query",
    [
        {"kind": "business", "country": "US", "number": FOOD_BANK},
        {"kind": "nonprofit", "country": "US", "number": "990000099"},  # not in the register
        {"kind": "nonprofit", "country": "US", "number": "x" * 40},
        {"kind": "nonprofit", "country": "IL", "number": AMUTA_STRUCK_OFF},  # struck off
    ],
)
def test_only_an_active_entry_fills_the_form(client, us_registry, il_registry, stranger, query):
    client.force_login(stranger)
    form = client.get(url("new"), query).context["form"]
    assert "identifier" not in form.initial and "name" not in form.initial


def test_a_claim_from_the_page_reaches_the_admin_and_the_page_shows_waiting(
    client, us_registry, stranger, django_user_model
):
    client.force_login(stranger)
    form = client.get(client.get(listed()).context["claim_url"]).context["form"]
    payload = {
        **{key: form.initial[key] for key in ("kind", "name", "country", "city", "identifier")},
        "summary": "",
        "description": "",
        "website": "",
    }
    assert client.post(url("new"), payload).status_code == 200  # the register confirms first
    done = client.post(url("new"), {**payload, "confirm": FOOD_BANK})
    assert done.status_code == 302
    org = Organization.objects.get(name="Example Food Bank Inc")
    assert org.status == "pending" and org.registry_claim.identifier == FOOD_BANK
    assert org.registry_claim.state == "matched"

    client.logout()
    assert "A claim is waiting for review" in client.get(listed()).content.decode()
    boss = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(boss)
    changelist = client.get(reverse("admin:orgs_organization_changelist"))
    assert "Example Food Bank Inc" in changelist.content.decode()
    services.review(org, "approved", boss)
    assert client.get(listed())["Location"] == org.get_absolute_url()
