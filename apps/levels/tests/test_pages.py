"""Levels pages: the public ladder, the member card (own card only) and the business verify page that shows a level, never a name or an email, and rejects expired or tampered tokens."""

import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.levels import services
from apps.levels.models import Card

from .conftest import give_hours

LADDER, CARD = "/en/levels/", "/en/card/"


def verify_url(token):
    return reverse("card_verify", args=[token])


def fresh_token(user, now=None):
    return services.make_token(services.card_for(user), now)


def test_a_visitor_sees_every_level_locked_and_a_prompt_to_join(client):
    html = client.get(LADDER).content.decode()
    assert html.count('class="level-badge level-') == 20 and html.count("is-locked") >= 20
    assert (
        "Request an invitation" in html
        and 'href="/en/waitlist/?as=member">Request an invitation</a>' in html
    )
    assert (
        "Your level" not in html.split('<ol class="ladder">')[0]
    )  # no personal block for a visitor


def test_every_badge_names_its_fruit_in_text_and_in_its_label(client):
    html = client.get(LADDER).content.decode()
    assert 'aria-label="Level 7, Grape, locked"' in html and "Level 7 · Grape" in html
    assert 'aria-label="Level 20, Watermelon, locked"' in html


def test_a_member_sees_unlocked_levels_their_own_and_the_way_to_the_next(client, climber):
    client.force_login(climber)
    html = client.get(LADDER).content.decode()
    assert html.count("is-unlocked") == 3 and html.count("is-current") == 1
    assert (
        len(re.findall(r'class="level-badge level-\d+" role', html)) == 3 + 1 + 1
    )  # and the standing badge
    assert 'aria-label="Level 4, Blueberry"' in html and "<bdi>72 h</bdi> verified in all" in html
    assert "Blueberry level Better Volunteer" in html
    assert "more to reach level 5, Cherry" in html and 'aria-current="true"' in html


def test_a_new_member_is_a_better_volunteer_with_every_fruit_still_locked(client, volunteer):
    client.force_login(volunteer)
    html = client.get(LADDER).content.decode()
    assert html.count("is-current") == 0 and html.count("is-unlocked") == 0
    assert html.count("is-locked") >= 20 and "Your level" in html
    assert len(re.findall(r'class="level-badge level-\d+', html)) == 20  # no badge of their own
    assert "Better Volunteer · <bdi>0 h</bdi> verified in all" in html
    assert "<bdi>8 h</bdi> more to reach level 1, Apple" in html
    assert "Everyone who joins is a Better Volunteer" in html


@pytest.mark.parametrize("code", ["he", "ar"])
def test_the_ladder_lays_out_right_to_left(client, code):
    assert f'<html lang="{code}" dir="rtl">' in client.get(f"/{code}/levels/").content.decode()


def test_the_ladder_only_answers_safe_methods(client):
    assert client.post(LADDER).status_code == 405


def test_anonymous_people_are_sent_to_log_in_for_the_card(client, db):
    response = client.get(CARD)
    assert response.status_code == 302 and response["Location"] == "/en/login/?next=/en/card/"
    assert not Card.objects.exists()


def test_the_card_shows_the_members_own_name_level_and_number_and_no_email(client, climber):
    client.force_login(climber)
    html = client.get(CARD).content.decode()
    number = services.display_number(services.card_for(climber))
    assert "Vera" in html and number in html and 'aria-label="Level 4, Blueberry"' in html
    assert "vera@example.com" not in html
    assert number.replace("-", "") != str(Card.objects.get(user=climber).pk)


def test_a_member_only_ever_sees_their_own_card(client, volunteer, stranger):
    client.force_login(volunteer)
    mine = services.display_number(services.card_for(volunteer))
    theirs = services.display_number(services.card_for(stranger))
    html = client.get(CARD).content.decode()
    assert mine in html and theirs not in html


def test_an_organization_owner_has_their_own_card_not_the_volunteers(
    client, owner, other_org, volunteer
):
    client.force_login(other_org.memberships.get().user)
    html = client.get(CARD).content.decode()
    assert "Stan" in html and "Vera" not in html
    assert services.display_number(services.card_for(volunteer)) not in html


def test_the_card_is_never_cached_and_only_answers_safe_methods(client, volunteer):
    client.force_login(volunteer)
    assert "no-store" in client.get(CARD)["Cache-Control"]
    assert client.post(CARD).status_code == 405


def test_the_link_on_the_card_opens_the_business_check(client, climber):
    client.force_login(climber)
    html = client.get(CARD).content.decode()
    link = html.split('<p class="check-link" dir="ltr"><a href="')[1].split('"')[0]
    client.logout()
    page = client.get(link[link.index("/v/") :])
    body = page.content.decode()
    assert page.status_code == 200 and "Valid card" in body
    assert "Vera" not in body and 'aria-label="Level 4, Blueberry"' in body
    assert "your first name" not in html  # the card page says what the link shows
    assert "vera@example.com" not in body and "72 h" not in body  # no email, and no hours total


def test_the_check_page_shows_only_a_level_to_anyone_including_other_organizations(
    client, climber, other_org
):
    token = fresh_token(climber)
    for who in (None, other_org.memberships.get().user):
        client.logout()
        if who is not None:
            client.force_login(who)
        body = client.get(verify_url(token)).content.decode()
        assert "Vera" not in body and "Level 4" in body
        assert "example.com" not in body and "Lee" not in body


def test_an_expired_card_is_rejected_and_names_nobody(client, climber):
    token = fresh_token(climber, timezone.now() - timedelta(minutes=11))
    response = client.get(verify_url(token))
    body = response.content.decode()
    assert response.status_code == 410 and "Expired card" in body
    assert "Vera" not in body and "Level 4" not in body and "Valid card" not in body


def test_a_tampered_card_is_rejected(client, climber):
    token = fresh_token(climber)
    response = client.get(verify_url(token[:-2] + "xx"))
    body = response.content.decode()
    assert response.status_code == 400 and "Not a valid card" in body
    assert "Vera" not in body and "Valid card" not in body


def test_the_check_page_is_not_indexed_or_cached(client, climber):
    response = client.get(verify_url(fresh_token(climber)))
    assert "noindex" in response["X-Robots-Tag"] and "no-store" in response["Cache-Control"]


def test_the_short_link_has_no_language_prefix_and_takes_the_visitors_language(
    client, climber, he_live
):
    token = fresh_token(climber)
    assert verify_url(token).startswith("/v/")
    response = client.get(verify_url(token), headers={"accept-language": "he"})
    assert '<html lang="he" dir="rtl">' in response.content.decode()


def test_pasting_a_code_or_the_whole_link_goes_to_its_check(client, climber):
    token = fresh_token(climber)
    for pasted in (token, f"  https://bettervolunteer.org/v/{token}?x=1 "):
        response = client.get("/v/", {"code": pasted})
        assert response.status_code == 302 and response["Location"] == verify_url(token)
    assert 'name="code"' in client.get("/v/").content.decode()


def test_a_pasted_value_that_cannot_be_a_code_is_rejected_without_an_error(client):
    response = client.get("/v/", {"code": "one/two"})
    assert response.status_code == 400 and "Not a valid card" in response.content.decode()


def test_a_deleted_account_leaves_no_card_and_its_old_token_is_rejected(client, volunteer):
    token = fresh_token(volunteer)
    volunteer.delete()
    assert client.get(verify_url(token)).status_code == 400


def test_member_home_shows_the_level_and_links_to_the_card_and_the_ladder(client, climber):
    client.force_login(climber)
    html = client.get("/en/home/").content.decode()
    assert 'aria-label="Level 4, Blueberry"' in html and "h to Cherry</bdi>" in html
    assert 'href="/en/card/"' in html and 'href="/en/levels/"' in html


def test_the_card_starts_with_no_fruit_and_the_level_rises_with_verified_hours(
    client, volunteer, org
):
    client.force_login(volunteer)
    new = client.get(CARD).content.decode()
    assert "Better Volunteer" in new and 'aria-label="Level' not in new
    give_hours(volunteer, org, 8)
    assert 'aria-label="Level 1, Apple"' in client.get(CARD).content.decode()
    give_hours(volunteer, org, 12)
    assert 'aria-label="Level 2, Avocado"' in client.get(CARD).content.decode()


def test_the_business_check_names_a_new_member_a_better_volunteer_with_no_fruit(client, volunteer):
    body = client.get(verify_url(fresh_token(volunteer))).content.decode()
    assert "Valid card" in body and "Better Volunteer" in body and 'aria-label="Level' not in body


def test_member_home_shows_a_new_member_as_a_better_volunteer(client, volunteer):
    client.force_login(volunteer)
    html = client.get("/en/home/").content.decode()
    assert "Better Volunteer" in html and "<bdi>8 h to Apple</bdi>" in html


def test_the_card_draws_the_link_as_a_qr_code(client, climber):
    client.force_login(climber)
    html = client.get(CARD).content.decode()
    assert 'class="check-qr" role="img" aria-label="QR code of the card link"' in html
    assert "<svg" in html.split('class="check-qr"')[1].split("</div>")[0]
