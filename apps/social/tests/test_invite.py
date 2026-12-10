"""Invite a friend: the links carry no name or contact, the landing page is the same for every code, a friend who joins in that browser counts for the inviter (a number, never a name) and earns the Connector badge, and nothing is lost when the friend leaves."""

import re
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.conftest import BORN
from apps.profiles import badges
from apps.profiles import services as profiles
from apps.social import invite, services
from apps.social.models import Referral

from .conftest import code_of


def landing(code):
    return reverse("social:invite", kwargs={"code": code})


def join(client, email="newcomer@example.com"):
    return client.post(
        reverse("accounts:join"), {"email": email, "door": "member", "confirm_age": "on", **BORN}
    )


def html_of(response):
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", response.content.decode())


def test_the_links_carry_a_page_link_and_no_name_hours_or_contact(volunteer):
    url = f"https://example.test{landing(code_of(volunteer))}"
    links = invite.links(url)
    assert (
        url in links["text"]
        and "Vera" not in links["text"]
        and volunteer.email not in links["text"]
    )
    whatsapp, sms = urlparse(links["whatsapp"]), links["sms"]
    assert (whatsapp.scheme, whatsapp.netloc, whatsapp.path) == ("https", "wa.me", "/")
    assert unquote(parse_qs(whatsapp.query)["text"][0]) == links["text"]
    assert (
        sms.startswith("sms:?&body=") and unquote(sms.removeprefix("sms:?&body=")) == links["text"]
    )
    assert "reward" not in links["text"].lower() and "discount" not in links["text"].lower()


def test_the_invite_box_shows_the_message_and_both_links(client, volunteer):
    client.force_login(volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "Send by WhatsApp" in html and "Send by text message" in html
    assert "https://wa.me/?text=" in html and 'href="sms:?&amp;body=' in html
    assert f"http://testserver{landing(code_of(volunteer))}" in html
    assert "Friends who joined with your link: 0" in html
    assert "open by invitation" in html, "the invitation list still applies"
    assert "pilot" not in html.lower()


def test_the_landing_page_is_the_same_for_every_code_and_names_nobody(client, volunteer):
    known = client.get(landing(code_of(volunteer)))
    unknown = client.get(landing("nosuchcode1"))
    assert known.status_code == unknown.status_code == 200
    code = code_of(
        volunteer
    )  # the page echoes the address it was asked for, and nothing else differs
    assert html_of(known).replace(code, "CODE") == html_of(unknown).replace("nosuchcode1", "CODE")
    assert known["X-Robots-Tag"] == "noindex, nofollow"
    html = known.content.decode()
    assert "Vera" not in html and volunteer.email not in html and "Join" in html


def test_only_a_real_code_is_remembered(client, volunteer):
    client.get(landing("nosuchcode1"))
    assert invite.SESSION_KEY not in client.session
    client.get(landing(code_of(volunteer)))
    assert client.session[invite.SESSION_KEY] == code_of(volunteer)


def test_a_member_who_opens_a_link_is_told_they_are_already_in(client, volunteer, second_volunteer):
    client.force_login(second_volunteer)
    html = client.get(landing(code_of(volunteer))).content.decode()
    assert "You are already a member" in html


def test_a_friend_who_joins_in_that_browser_counts_for_the_inviter(client, settings, volunteer):
    settings.INVITE_ONLY = False
    client.get(landing(code_of(volunteer)))
    assert join(client).status_code == 302
    friend = User.objects.get(email="newcomer@example.com")
    assert Referral.objects.get().inviter == volunteer and Referral.objects.get().invitee == friend
    assert invite.people_joined(volunteer) == 1
    assert invite.SESSION_KEY not in client.session, "the code is used once"


def test_a_sign_up_with_no_link_or_an_unknown_one_counts_for_nobody(client, settings, volunteer):
    settings.INVITE_ONLY = False
    client.get(landing("nosuchcode1"))
    join(client, "one@example.com")
    client.logout()
    join(client, "two@example.com")
    assert Referral.objects.count() == 0


def test_nobody_counts_for_themselves_or_twice(volunteer, second_volunteer):
    own = SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)})
    assert invite.record_signup(own, volunteer) is None
    first = invite.record_signup(
        SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)}), second_volunteer
    )
    again = invite.record_signup(
        SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)}), second_volunteer
    )
    assert first == again and Referral.objects.count() == 1
    assert invite.record_signup(SimpleNamespace(session={}), second_volunteer) is None


def test_the_inviter_sees_a_number_and_no_name(client, volunteer, second_volunteer):
    invite.record_signup(
        SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)}), second_volunteer
    )
    client.force_login(volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "Friends who joined with your link: 1" in html
    assert "Walt" not in html and second_volunteer.email not in html


def test_one_friend_earns_the_connector_badge_and_it_survives_the_friend_leaving(
    volunteer, second_volunteer
):
    def earned_slugs():
        view = profiles.build(profiles.profile_for(volunteer))
        return {item.badge.slug: item.tier.name for item in view.earned}

    assert "connector" not in earned_slugs()
    invite.record_signup(
        SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)}), second_volunteer
    )
    assert earned_slugs()["connector"] == "Bronze"
    second_volunteer.delete()
    row = Referral.objects.get()
    assert row.invitee is None and row.inviter == volunteer, "the row stays, with no person"
    assert earned_slugs()["connector"] == "Bronze"
    assert services.export(volunteer)["friends_joined"] == 1


def test_connector_is_buildable_and_the_goal_sentence_still_speaks_of_weeks():
    assert badges.buildable("people_invited") and badges.buildable("weeks_in_a_row")
    assert not badges.buildable("benefits_donated")
    assert badges.next_goal({"weeks_in_a_row": 0, "people_invited": 0})[0].slug == "regular"


def test_deleting_the_inviter_deletes_their_referrals(volunteer, second_volunteer):
    invite.record_signup(
        SimpleNamespace(session={invite.SESSION_KEY: code_of(volunteer)}), second_volunteer
    )
    volunteer.delete()
    assert Referral.objects.count() == 0
    assert User.objects.filter(pk=second_volunteer.pk).exists(), "the friend stays"


@pytest.mark.parametrize("code", ["short", "x" * 40])
def test_odd_codes_are_just_unknown(client, db, code):
    assert client.get(landing(code)).status_code == 200
