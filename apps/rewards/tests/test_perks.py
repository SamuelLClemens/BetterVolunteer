"""Perks near me (G3): open to everyone, lists only approved businesses with a live pledge, carries the pin the map and Closest to me read, and filters by what they sell and where."""

import pytest
from django.urls import reverse

from apps.orgs import services as orgs
from apps.rewards import pledges
from apps.rewards.models import Pledge

from .conftest import PIN

pytestmark = pytest.mark.django_db


def perks(client, **query):
    return client.get(reverse("rewards:perks"), query)


def test_an_empty_page_names_the_next_step(client):
    response = perks(client)
    page = response.content.decode()
    assert response.status_code == 200
    assert "No perks are listed yet" in page and "pilot" not in page.lower()
    assert reverse("pages:businesses") in page and "data-map" not in page


def test_a_pledged_business_is_listed_with_its_pin_for_the_map(client, pledged):
    page = perks(client).content.decode()
    assert "Corner Shop" in page and "Groceries" in page and "5%" in page
    assert 'data-lat="30.267200"' in page and 'data-lng="-97.743100"' in page  # the card is the pin
    assert "data-map" in page and "data-nearby" in page and "1 Main Street, Austin" in page
    assert reverse("orgs:page", kwargs={"org": pledged.slug}) in page


def test_the_map_page_may_reach_the_tile_host_and_no_other_page_may(client, pledged, settings):
    assert settings.MAP_TILES_ORIGIN in perks(client)["Content-Security-Policy"]
    assert (
        settings.MAP_TILES_ORIGIN
        not in client.get(reverse("rewards:mine"))["Content-Security-Policy"]
    )


def test_a_business_waiting_for_approval_is_not_listed_until_it_is_approved(client, pending_shop):
    owner_of_pending = pending_shop.memberships.get().user
    pledges.take(owner_of_pending, pending_shop, category="food", address="2 Oak Street", **PIN)
    assert "Deli" not in perks(client).content.decode()
    orgs.review(pending_shop, "approved", None)
    assert "New Deli" in perks(client).content.decode()


def test_an_ended_pledge_leaves_the_list(client, pledged, shop_owner):
    pledges.end(shop_owner, pledged)
    assert "Corner Shop" not in perks(client).content.decode()


def test_a_closed_or_rejected_business_is_not_listed(client, pledged):
    orgs.review(pledged, "rejected", None, "no")
    assert Pledge.objects.count() == 1 and "Corner Shop" not in perks(client).content.decode()


def test_filter_by_category_and_place_and_ignore_a_bad_category(client, pledged):
    assert "Corner Shop" in perks(client, category="grocery").content.decode()
    other = perks(client, category="food").content.decode()
    assert "Corner Shop" not in other and "No businesses match these filters" in other
    assert "Corner Shop" in perks(client, place="austin").content.decode()  # the city
    assert "Corner Shop" in perks(client, place="main street").content.decode()  # the address
    assert "Corner Shop" not in perks(client, place="Haifa").content.decode()
    assert "Corner Shop" in perks(client, category="casino").content.decode()  # ignored


def test_a_member_is_offered_the_card_and_a_visitor_the_invitation_button(
    client, pledged, volunteer
):
    page = perks(client).content.decode()
    assert f'href="{reverse("waitlist:join")}?as=member">Request an invitation</a>' in page
    client.force_login(volunteer)
    assert reverse("levels:card") in perks(client).content.decode()


def test_the_page_costs_a_few_queries_however_many_businesses(
    client, pledged, django_assert_max_num_queries
):
    with django_assert_max_num_queries(6):
        perks(client)


def test_visitors_find_perks_in_the_header_and_members_in_the_account_menu(
    client, volunteer, pledged
):
    assert reverse("rewards:perks") in client.get(reverse("pages:home")).content.decode()
    client.force_login(volunteer)
    assert reverse("rewards:perks") in client.get(reverse("home:index")).content.decode()


def test_the_rewards_page_leads_to_perks(client, volunteer):
    client.force_login(volunteer)
    assert reverse("rewards:perks") in client.get(reverse("rewards:mine")).content.decode()
