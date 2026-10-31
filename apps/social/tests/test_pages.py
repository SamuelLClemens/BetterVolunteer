"""Community pages: a visitor is sent to log in and nothing changes, the page shows names only after both opted in and never an email, nonprofit, date or place, and every button answers the same 404 for every reason."""

import re

import pytest
from django.urls import reverse

from apps.social import services
from apps.social.models import Follow, Hidden, Preference

from .conftest import code_of, opt_in, past_day, worked


def html_of(response):
    """The page without its per-request CSRF values, so two answers can be compared."""
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", response.content.decode())


def test_a_visitor_is_sent_to_log_in_and_nothing_changes(
    client, shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    code = code_of(second_volunteer)
    response = client.get(reverse("social:people"))
    assert response.status_code == 302 and "/login/" in response.url
    for name, kwargs in (
        ("optin", {}),
        ("follow", {"code": code}),
        ("unfollow", {"code": code}),
        ("hide", {"code": code}),
        ("unhide", {"code": code}),
    ):
        response = client.post(reverse(f"social:{name}", kwargs=kwargs), {"discoverable": "off"})
        assert response.status_code == 302 and "/login/" in response.url, name
    assert Follow.objects.count() == 0 and Hidden.objects.count() == 0
    assert Preference.objects.filter(discoverable=True).count() == 2


def test_the_buttons_answer_only_to_post(client, volunteer):
    client.force_login(volunteer)
    for name, kwargs in (("optin", {}), ("follow", {"code": "abc"}), ("hide", {"code": "abc"})):
        assert client.get(reverse(f"social:{name}", kwargs=kwargs)).status_code == 405


def test_a_member_sees_the_switch_off_and_no_names_until_they_opt_in(
    client, shared_day, volunteer, second_volunteer
):
    opt_in(second_volunteer)
    client.force_login(volunteer)
    response = client.get(reverse("social:people"))
    html = response.content.decode()
    assert response.status_code == 200 and response["X-Robots-Tag"] == "noindex, nofollow"
    assert "Let people I volunteered beside find me" in html
    assert "Turn on to see who you volunteered beside" in html
    assert "Walt" not in html and second_volunteer.email not in html
    assert code_of(second_volunteer) not in html


def test_a_person_who_did_not_opt_in_is_never_drawn(
    client, shared_day, volunteer, second_volunteer
):
    opt_in(volunteer)
    client.force_login(volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "No one to suggest yet" in html and "Walt" not in html


def test_a_suggestion_names_the_person_and_level_and_nothing_else(
    client, shared_day, org, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    client.force_login(volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "Walt" in html and "Follow" in html and "Not now" in html
    day = shared_day
    for secret in (
        second_volunteer.email,
        org.name,
        day.title,
        day.venue_name,
        day.address,
        day.city,
        day.starts_at.date().isoformat(),
        day.starts_at.strftime("%B %d").replace(" 0", " "),
        day.starts_at.strftime("%b %d").replace(" 0", " "),
    ):
        assert secret not in html, secret


def test_follow_unfollow_hide_and_show_again_through_the_buttons(
    client, shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    client.force_login(volunteer)
    walt = code_of(second_volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert reverse("social:follow", kwargs={"code": walt}) in html
    response = client.post(reverse("social:follow", kwargs={"code": walt}))
    assert response.status_code == 302 and response.url == reverse("social:people")
    html = client.get(reverse("social:people")).content.decode()
    assert "Stop following" in html and reverse("social:unfollow", kwargs={"code": walt}) in html
    assert "People following you: 0" in html
    client.post(reverse("social:unfollow", kwargs={"code": walt}))
    client.post(reverse("social:hide", kwargs={"code": walt}))
    html = client.get(reverse("social:people")).content.decode()
    assert "Show again" in html and "People you hid: 1" in html
    assert services.page(volunteer, str).suggestions == []
    client.post(reverse("social:unhide", kwargs={"code": walt}))
    assert services.page(volunteer, str).suggestions != []


def test_the_follower_sees_a_number_and_never_a_name(
    client, shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    client.force_login(second_volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "People following you: 1" in html
    following = html.split('id="following-title"')[1].split('id="invite-title"')[0]
    assert "Vera" not in following, "the follower is a number in this section, never a name"
    services.hide(second_volunteer, code_of(volunteer))
    html = client.get(reverse("social:people")).content.decode()
    assert "People following you: 0" in html, "a person Walt hid no longer counts"


@pytest.mark.parametrize("name", ["follow", "hide", "unfollow", "unhide"])
def test_every_reason_for_refusing_is_the_same_404(
    client, name, shared_day, volunteer, second_volunteer, stranger
):
    opt_in(volunteer, stranger)  # Walt did not opt in; Stan opted in but never met Vera
    client.force_login(volunteer)
    answers = [
        client.post(reverse(f"social:{name}", kwargs={"code": code}))
        for code in (
            code_of(second_volunteer),
            code_of(stranger),
            "nosuchcode1",
            code_of(volunteer),
        )
    ]
    assert [answer.status_code for answer in answers] == [404] * 4
    assert len({html_of(answer) for answer in answers}) == 1
    assert Follow.objects.count() == 0 and Hidden.objects.count() == 0


def test_the_switch_takes_only_on_or_off_and_off_keeps_what_was_followed(
    client, shared_day, volunteer, second_volunteer
):
    client.force_login(volunteer)
    client.post(reverse("social:optin"), {"discoverable": "maybe"})
    assert not services.preference_for(volunteer).discoverable
    client.post(reverse("social:optin"), {"discoverable": "on"})
    assert services.preference_for(volunteer).discoverable
    assert services.preference_for(volunteer).discoverable_since is not None
    opt_in(second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    client.post(reverse("social:optin"), {"discoverable": "off"})
    assert not services.preference_for(volunteer).discoverable and Follow.objects.count() == 1
    html = client.get(reverse("social:people")).content.decode()
    assert "Walt" not in html and "kept" in html


def test_a_name_is_escaped(client, shared_day, volunteer, second_volunteer):
    second_volunteer.display_name = "<b>Walt</b>"
    second_volunteer.save()
    opt_in(volunteer, second_volunteer)
    client.force_login(volunteer)
    html = client.get(reverse("social:people")).content.decode()
    assert "&lt;b&gt;Walt&lt;/b&gt;" in html and "<b>Walt</b>" not in html


def test_the_page_is_bounded_in_queries_however_many_people_were_met(
    client, org, volunteer, django_user_model, django_assert_max_num_queries
):
    from apps.orgs.tests.conftest import make_user

    day = past_day(org)
    worked(volunteer, day)
    opt_in(volunteer)
    for index in range(8):
        person = make_user(django_user_model, f"guest{index}")
        worked(person, day)
        opt_in(person)
    client.force_login(volunteer)
    with django_assert_max_num_queries(25):
        html = client.get(reverse("social:people")).content.decode()
    assert html.count('class="card person') == 8


def test_member_home_shows_faces_only_after_opting_in(
    client, shared_day, volunteer, second_volunteer
):
    client.force_login(volunteer)
    html = client.get(reverse("home:index")).content.decode()
    assert "Walt" not in html and "Choose who can find you" in html
    opt_in(volunteer)
    html = client.get(reverse("home:index")).content.decode()
    assert "After a volunteer day beside someone" in html and "Walt" not in html
    opt_in(second_volunteer)
    html = client.get(reverse("home:index")).content.decode()
    assert "Walt" in html and reverse("social:people") in html
    assert "Invite a friend" in html


def test_the_page_lays_out_for_right_to_left(client, shared_day, volunteer, second_volunteer):
    opt_in(volunteer, second_volunteer)
    client.force_login(volunteer)
    response = client.get(reverse("social:people").replace("/en/", "/he/", 1))
    assert response.status_code == 200 and 'dir="rtl"' in response.content.decode()
