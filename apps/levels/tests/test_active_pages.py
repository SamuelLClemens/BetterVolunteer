"""Active on the pages (G2): the member card and the business check show Active or Not active, the check stays nameless and hours-free, and each person sees only their own status."""

from django.urls import reverse

from apps.levels import services

from .conftest import give_hours
from .test_active import EIGHT, log

CARD = "/en/card/"


def check_page(client, user):
    token = services.make_token(services.card_for(user))
    return client.get(reverse("card_verify", args=[token]))


def test_the_card_of_an_active_member_says_active(client, climber):
    client.force_login(climber)
    html = client.get(CARD).content.decode()
    assert '<span class="chip chip-active">' in html and "Active</span>" in html
    assert "You are Active: you have at least 8 verified hours in the last 365 days" in html
    assert "not Active" not in html and "Find a volunteer day" not in html


def test_the_card_of_a_lapsed_member_says_not_active_and_what_is_left(client, volunteer, org):
    log(volunteer, org, 5 * 60, days_ago=400)  # old hours do not count
    log(volunteer, org, 90, days_ago=20)
    client.force_login(volunteer)
    html = client.get(CARD).content.decode()
    assert '<span class="chip chip-idle">Not active</span>' in html
    assert "You are not Active yet. <bdi>6 h 30 min</bdi> more of verified volunteering" in html
    assert 'href="/en/opportunities/">Find a volunteer day' in html and "chip-active" not in html


def test_each_member_sees_only_their_own_status_on_the_card(client, volunteer, stranger, org):
    give_hours(volunteer, org, 10)
    client.force_login(stranger)
    assert "chip-idle" in client.get(CARD).content.decode()
    client.force_login(volunteer)
    assert "chip-active" in client.get(CARD).content.decode()


def test_an_anonymous_visitor_still_cannot_open_a_card(client, db):
    assert client.get(CARD).status_code == 302


def test_the_business_check_shows_active_without_a_name_or_hours(client, climber):
    response = check_page(client, climber)
    body = response.content.decode()
    assert response.status_code == 200 and "Valid card" in body
    assert '<p class="verdict-state">Active</p>' in body and "verdict-valid" in body
    assert "does not apply" not in body and "Not active" not in body
    assert "Only the level and whether the member is Active are shown." in body
    assert "Vera" not in body and "vera@example.com" not in body and "72 h" not in body


def test_the_business_check_says_not_active_for_a_lapsed_member(client, volunteer, org):
    log(volunteer, org, EIGHT, days_ago=366)  # a year and a day ago: Apple, but lapsed
    response = check_page(client, volunteer)
    body = response.content.decode()
    assert response.status_code == 200 and "Valid card" in body
    assert '<p class="verdict-state">Not active</p>' in body and "verdict-idle" in body
    assert "the base member discount does not apply" in body
    assert 'aria-label="Level 1, Apple"' in body  # the level is never lost
    assert "Vera" not in body and "vera@example.com" not in body and "8 h" not in body


def test_a_new_member_is_not_active_at_the_business_check(client, volunteer):
    body = check_page(client, volunteer).content.decode()
    assert '<p class="verdict-state">Not active</p>' in body and 'aria-label="Level' not in body


def test_the_check_is_the_same_for_a_visitor_and_another_organizations_owner(
    client, climber, other_org
):
    token = services.make_token(services.card_for(climber))
    url = reverse("card_verify", args=[token])
    visitor = client.get(url).content.decode()
    client.force_login(other_org.memberships.get().user)
    owner_view = client.get(url).content.decode()
    shown = lambda html: html.split('<section class="section verify"')[1].split("</section>")[0]  # noqa: E731
    assert '<p class="verdict-state">Active</p>' in visitor
    assert shown(visitor) == shown(
        owner_view
    )  # signing in changes nothing about what the card shows


def test_an_expired_or_invalid_card_says_nothing_about_active(client, climber):
    for token in (
        services.make_token(services.card_for(climber), now=None)[:-2] + "xx",
        "garbage",
    ):
        body = client.get(reverse("card_verify", args=[token])).content.decode()
        assert "Active" not in body and "Not active" not in body


def test_the_chip_carries_its_meaning_in_text_not_colour_alone(client, stranger, climber):
    for who, word in ((stranger, "Not active"), (climber, "Active")):
        client.force_login(who)
        html = client.get(CARD).content.decode()
        assert f"{word}</span>" in html.split('class="member-status"')[1].split("</p>")[0]
