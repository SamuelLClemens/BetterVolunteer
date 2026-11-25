"""The public Get help page: 404 until both switches are on, the country's crisis lines in every state, one country at a time, the listings with their marking line and how to reach them, and the links that keep the visitor's choices."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.gethelp import config
from apps.gethelp.models import HelpService

from .conftest import make_service

pytestmark = pytest.mark.django_db
MARKING = "Listed by the nonprofit, not checked by Better Volunteer."
PUBLIC_MARKING = "From the nonprofit&#x27;s public sources, not checked by Better Volunteer."


def get(client, query="", market=None):
    if market:
        client.cookies["bv_market"] = market
    return client.get(reverse("gethelp:search") + query)


def test_the_page_answers_404_until_both_switches_are_on(client, help_switch):
    assert get(client).status_code == 404
    help_switch(search_enabled=True)
    assert get(client).status_code == 404  # services are off
    help_switch(services_enabled=True, search_enabled=False)
    assert get(client).status_code == 404
    help_switch(search_enabled=True)
    assert get(client).status_code == 200


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?need=",
        "?need=food",
        "?need=housing&metro=nyc",
        "?need=bogus&metro=zzz&language=xx&access=nope",
        "?fbclid=abc",
    ],
)
def test_signed_out_the_us_crisis_line_shows_in_every_state(client, all_on, query):
    page = get(client, query).content.decode()
    assert "988 Suicide &amp; Crisis Lifeline" in page and 'href="tel:988"' in page
    assert "1201" not in page and "ERAN" not in page
    assert "local emergency number" in page


@pytest.mark.parametrize("query", ["", "?need=food", "?need=legal&metro=tlv"])
def test_the_israeli_market_shows_eran_and_never_the_american_line(client, all_on, query):
    page = get(client, query, market="IL").content.decode()
    assert "ERAN" in page and 'href="tel:1201"' in page
    assert "988" not in page


def test_a_country_without_crisis_lines_has_no_search(client, all_on, help_switch):
    only_us = tuple(item for item in config.settings().crisis if item[0] == "US")
    help_switch(crisis=only_us)
    assert get(client, market="US").status_code == 200
    assert get(client, market="IL").status_code == 404


def test_each_listing_shows_its_words_how_to_reach_it_and_who_wrote_it(
    client, all_on, nonprofit_in
):
    pantry = nonprofit_in("Brooklyn Neighbors", "Brooklyn, NY")
    make_service(
        pantry,
        eligibility="Anyone who lives in Kings County.",
        languages=["en", "es"],
        access=["wheelchair", "transit"],
        email="hello@pantry.example.org",
        website="https://pantry.example.org/hours",
        how_to_reach="Tuesdays 9 to 12, no appointment.",
    )
    page = get(client, "?need=food").content.decode()
    for text in (
        "Weekly food pantry",
        "Groceries and hot meals for neighbours.",
        "Who can use it",
        "Anyone who lives in Kings County.",
        "English, Spanish",
        "Wheelchair accessible, Near public transport",
        'href="tel:5125550100"',
        "(512) 555-0100",
        'href="mailto:hello@pantry.example.org"',
        'href="https://pantry.example.org/hours"',
        'rel="nofollow ugc noopener noreferrer"',
        "Tuesdays 9 to 12, no appointment.",
        MARKING,
        "Last updated",
        "New York City",
        f'href="/en/o/{pantry.slug}/"',
    ):
        assert text in page
    assert "Not updated for a long time" not in page


def test_a_row_from_public_sources_says_so_and_links_its_source(client, all_on, org):
    make_service(org, source="public", source_url="https://register.example.org/entry/7")
    page = get(client, "?need=food").content.decode()
    assert PUBLIC_MARKING in page and MARKING not in page
    assert 'href="https://register.example.org/entry/7"' in page


def test_a_listing_unchanged_for_a_long_time_says_to_check_first(client, all_on, org):
    row = make_service(org)
    HelpService.objects.filter(pk=row.pk).update(updated_at=timezone.now() - timedelta(days=400))
    assert (
        "Not updated for a long time. Check before you go."
        in get(client, "?need=").content.decode()
    )


def test_the_need_and_area_links_keep_the_other_choices(client, all_on, nonprofit_in):
    make_service(
        nonprofit_in("Brooklyn Neighbors", "Brooklyn, NY"), languages=["es"], access=["quiet"]
    )
    page = get(client, "?need=food&metro=nyc&language=es&access=quiet").content.decode()
    assert 'href="?need=housing&amp;metro=nyc&amp;language=es&amp;access=quiet"' in page
    assert 'href="?need=food&amp;language=es&amp;access=quiet"' in page  # All areas
    assert 'href="?need=&amp;metro=nyc&amp;language=es&amp;access=quiet"' in page  # Anything
    assert 'aria-current="page">Food' in page and "New York City" in page
    assert "<details" in page and " open>" in page  # a chosen language keeps the filters open


def test_before_a_choice_the_page_asks_for_one_and_lists_nothing(client, all_on, org):
    make_service(org)
    page = get(client).content.decode()
    assert "Choose what you need" in page and "Weekly food pantry" not in page
    assert "Language and accessibility" not in page  # the filters wait for a first search


def test_a_search_with_no_match_says_so_and_keeps_the_crisis_line(client, all_on):
    page = get(client, "?need=housing").content.decode()
    assert "No service is listed for this yet" in page and "988" in page


def test_the_count_and_the_cap_are_stated(client, all_on, org, help_switch):
    help_switch(max_results=1)
    make_service(org, name="One")
    make_service(org, name="Two")
    page = get(client, "?need=").content.decode()
    assert "2 services are listed." in page and "Showing the first 1." in page


def test_the_footer_links_to_the_search_only_while_it_is_on(client, help_switch):
    home = reverse("pages:home")
    assert reverse("gethelp:search") not in client.get(home).content.decode()
    help_switch(services_enabled=True, search_enabled=True)
    page = client.get(home).content.decode()
    assert f'href="{reverse("gethelp:search")}">Get help</a>' in page
    help_switch(search_enabled=False)
    assert reverse("gethelp:search") not in client.get(home).content.decode()


def test_a_chosen_area_with_no_match_for_the_need_stays_so_all_areas_is_one_tap_away(
    client, all_on, nonprofit_in
):
    make_service(nonprofit_in("Brooklyn Neighbors", "Brooklyn, NY"))
    page = get(client, "?need=housing&metro=nyc").content.decode()
    assert "No service is listed for this yet" in page
    assert 'aria-current="page">New York City <bdi>(0)</bdi>' in page
    assert 'href="?need=housing">All areas</a>' in page
    nothing = get(client, "?need=housing").content.decode()  # no area chosen: no "Where?" at all
    assert "Where?" not in nothing


def test_a_link_that_is_not_http_or_https_is_never_drawn_even_if_a_row_holds_one(
    client, all_on, org
):
    make_service(
        org,
        website="javascript:alert(1)",
        source="public",
        source_url="data:text/html,<script>alert(1)</script>",
    )
    page = get(client, "?need=food").content.decode()
    assert "Weekly food pantry" in page and "javascript:" not in page and "data:text" not in page
    assert 'href=""' not in page  # no empty link either
