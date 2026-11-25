"""The directory of businesses that give back (BZ1; item 165): a pledged business appears in its metro with its tier and logo, one country at a time (M1), only live pledges of approved businesses, ordered by tier then name, and in the sitemap only while the switch is on."""

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.orgs.models import Organization
from apps.rewards import pledges

from .. import pictures
from .conftest import age

DIRECTORY = "/en/give-back/"


def read(client, path=DIRECTORY):
    return client.get(path).content.decode()


def test_the_directory_answers_404_while_its_switch_is_off(client, pledged):
    assert client.get(DIRECTORY).status_code == 404
    assert "give-back" not in client.get("/sitemap.xml").content.decode()


def test_a_pledged_business_appears_in_its_metro_with_its_tier_and_logo(
    client, pledged, shop_owner, upload, all_on
):
    pledged.city = "Brooklyn, NY"
    pledged.save()
    pictures.replace(shop_owner, pledged, pictures.LOGO, upload())
    html = read(client)  # a visitor, signed out
    pledged.refresh_from_db()
    assert '<h2 id="area-nyc">New York City</h2>' in html
    assert f'<a href="/en/o/{pledged.slug}/">Corner Shop</a>' in html
    assert 'class="chip tier tier-supporter">Supporter</span>' in html
    assert f'<img class="biz-logo" src="/images/{pledged.logo.key}/"' in html
    assert "give-back" in client.get("/sitemap.xml").content.decode()


def test_a_business_without_a_logo_shows_its_first_letter(client, pledged, all_on):
    assert 'class="biz-logo biz-initial" aria-hidden="true">C</span>' in read(client)


def test_a_business_in_no_listed_metro_is_listed_under_other_places(client, pledged, all_on):
    html = read(client)  # Austin is in no listed metro
    assert '<h2 id="area-other">Other places</h2>' in html and "Corner Shop" in html


def test_a_higher_tier_comes_first_then_the_name(
    client, pledged, second_shop, shop_owner, used_by, all_on
):
    pledges.take(
        shop_owner,
        second_shop,
        category="grocery",
        address="2 Main Street",
        latitude=1,
        longitude=1,
    )
    Organization.objects.filter(pk=pledged.pk).update(name="Aardvark Books", city="Chicago, IL")
    Organization.objects.filter(pk=second_shop.pk).update(name="Zebra Cafe", city="Chicago, IL")
    age(second_shop, 95)
    used_by(second_shop, 10)  # Zebra Cafe is a Partner, Aardvark Books a Supporter
    html = read(client)
    assert html.index("Zebra Cafe") < html.index("Aardvark Books")
    assert "tier-partner" in html and "tier-supporter" in html


def test_only_live_pledges_of_approved_businesses_are_listed(
    client, pledged, make_business, shop_owner, all_on
):
    make_business("Ended Deli")
    make_business("Waiting Deli", approved=False)
    ended = Organization.objects.get(name="Ended Deli")
    pledges.end(ended.memberships.get(role="owner").user, ended)
    html = read(client)
    assert "Corner Shop" in html and "Ended Deli" not in html and "Waiting Deli" not in html


def test_one_country_at_a_time(client, pledged, make_business, all_on):
    make_business("Haifa Bakery", city="Haifa", country="IL")
    html = read(client)
    assert "Corner Shop" in html and "Haifa Bakery" not in html
    client.cookies["bv_market"] = "IL"
    html = read(client)
    assert "Haifa Bakery" in html and "Corner Shop" not in html
    assert '<h2 id="area-hfa">Haifa</h2>' in html
    assert "Haifa Bakery" in read(
        client, DIRECTORY + "?metro=nyc"
    )  # another country's metro is ignored
    client.cookies["bv_market"] = "US"
    assert "Haifa Bakery" not in read(client, DIRECTORY + "?metro=hfa")


def test_a_chosen_metro_is_listed_in_full_and_the_page_says_when_it_cut(
    client, make_business, page_switch
):
    page_switch(directory_enabled=True, directory_limit=1)
    for name, city in (
        ("Bagel One", "Brooklyn, NY"),
        ("Bagel Two", "Queens, NY"),
        ("Deep Dish", "Chicago, IL"),
    ):
        make_business(name, city=city)
    html = read(client)
    assert "Showing 1 of 2." in html and "Bagel Two" not in html and "Deep Dish" in html
    html = read(client, DIRECTORY + "?metro=nyc")
    assert "Bagel One" in html and "Bagel Two" in html and "Deep Dish" not in html
    assert "Showing" not in html and 'aria-current="page"' in html
    assert "New York City <bdi>(2)</bdi>" in html and "Chicago <bdi>(1)</bdi>" in html


def test_an_unknown_metro_is_ignored_and_an_empty_one_says_so(client, make_business, all_on):
    make_business("Bagel One")
    assert "Bagel One" in read(client, DIRECTORY + "?metro=nowhere")
    assert "No business in this area has taken the pledge yet" in read(
        client, DIRECTORY + "?metro=bos"
    )


def test_an_empty_directory_says_so(client, db, all_on):
    html = read(client)
    assert client.get(DIRECTORY).status_code == 200
    assert "No business in your country has taken the pledge yet" in html


def test_the_cost_does_not_grow_with_the_number_of_businesses(client, make_business, all_on):
    make_business("Bagel One")

    def queries():
        with CaptureQueriesContext(connection) as seen:
            assert client.get(DIRECTORY).status_code == 200
        return len(seen)

    queries()  # the first request may do one-time work
    one = queries()
    for index in range(2, 7):
        make_business(f"Bagel {index}")
    assert queries() == one


def test_perks_near_me_links_to_the_directory_only_while_it_is_on(client, pledged, page_switch):
    assert "Businesses that give back" not in read(client, "/en/perks/")
    page_switch(directory_enabled=True)
    assert 'href="/en/give-back/"' in read(client, "/en/perks/")
