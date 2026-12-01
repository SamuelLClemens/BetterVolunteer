"""Member home page tests: a login is needed; a new member is welcomed; the three columns hold the level, hours, Log hours, Now and Next, feed and calendar; nothing is drawn that does not work yet; the page is bounded in queries and lays out right to left."""

import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.checkin import consent
from apps.home import services
from apps.home.tests.conftest import give_hours, later_day, make_day, running_day
from apps.orgs.models import TeamInvite

pytestmark = pytest.mark.django_db


def page(client, user, lang="en"):
    client.force_login(user)
    response = client.get(f"/{lang}/home/")
    assert response.status_code == 200
    return response.content.decode()


def test_visitors_are_sent_to_log_in(client):
    assert client.get("/en/home/")["Location"] == "/en/login/?next=/en/home/"


def test_only_safe_methods_are_allowed(client, member):
    client.force_login(member)
    assert client.post("/en/home/").status_code == 405


def test_home_is_marked_current_in_the_member_navigation(client, member):
    assert 'href="/en/home/" aria-current="page"' in page(client, member)


@pytest.mark.parametrize("code", ["he", "ar"])
def test_home_lays_out_right_to_left(client, member, code):
    assert f'<html lang="{code}" dir="rtl">' in page(client, member, code)


# --- A brand-new member ----------------------------------------------------------------------------


def test_a_new_member_sees_a_welcome_with_three_steps_and_the_way_to_the_first_level(
    client, member
):
    html = page(client, member)
    assert "Three steps to your first verified hour" in html
    for href in ("/en/opportunities/", "/en/calendar/", "/en/levels/"):
        assert f'<a href="{href}">' in html
    assert "<bdi>8 h to Apple</bdi>" in html
    assert "Better Volunteer member" in html
    assert 'class="home-figure">0<' in html
    assert "Total verified hours" in html
    assert "No volunteer day today." in html and "You have not joined a volunteer day yet." in html
    assert "Nothing here yet" in html  # the feed's empty state names the next step


def test_the_welcome_goes_away_once_the_member_has_started(client, member, org):
    give_hours(member, org, 9)
    html = page(client, member)
    assert "Three steps to your first verified hour" not in html
    assert "Better Volunteer member" in html and "level Better Volunteer member" not in html


def test_the_page_greets_by_name_with_initials_and_a_settings_gear(client, member):
    html = page(client, member)
    assert '<h1 id="page-title">Vera</h1>' in html
    assert 'class="avatar avatar-lg" aria-hidden="true">V<' in html
    assert f'href="{reverse("accounts:settings")}" aria-label="Settings"' in html


# --- A member with hours, a day today and a day later -----------------------------------------------


@pytest.fixture
def busy(member, org):
    give_hours(member, org, 270)  # level 8, Green apple
    running_day(org, member, title="Pantry shift")
    later_day(org, member, title="Garden day")
    return member


def test_the_left_column_has_the_level_the_hours_and_the_links(client, busy):
    html = page(client, busy)
    assert (
        "Level 8, Green apple" in html
        and "Better Volunteer member" in html
        and "level Better Volunteer member" not in html
    )
    assert 'class="home-figure">270<' in html
    assert f'href="{reverse("hours:mine")}#verified-title"' in html
    assert f'href="{reverse("hours:mine")}">Logged hours' in html
    assert (
        '<a class="btn btn-outline" href="/en/rewards/">Rewards</a>' in html
    )  # its page exists since D2


def test_the_hours_figure_keeps_quarter_hours(client, member, org):
    give_hours(member, org, 2.25)
    assert 'class="home-figure">2.25<' in page(client, member)


def test_the_rewards_button_appears_once_that_page_exists(client, busy, monkeypatch):
    monkeypatch.setattr(services, "url_if_exists", lambda name, **kwargs: "/en/rewards/")
    assert '<a class="btn btn-outline" href="/en/rewards/">Rewards</a>' in page(client, busy)


def test_progress_toward_the_next_level_is_shown(client, busy):
    html = page(client, busy)
    assert 'class="thermo-bar level-9"' in html and '<progress class="thermo" max="100"' in html
    assert re.search(r'value="\d+"', html)
    assert "<bdi>20 h to Kiwi</bdi>" in html  # Kiwi at 290 h, 270 h done


def test_the_log_form_is_a_closed_details_that_posts_to_the_log_page(client, busy):
    html = page(client, busy)
    details = re.search(r'<details class="card home-log"(.*?)</details>', html, re.S)[0]
    assert '<details class="card home-log">' in details  # not open: closed on phones
    assert f'action="{reverse("hours:new")}"' in details
    for name in ("org", "worked_on", "start", "end"):
        assert f'name="{name}"' in details
    assert "Log these hours" in details


def test_the_compact_form_posts_what_the_log_page_accepts(client, busy, org):
    form = re.search(r'<details class="card home-log"(.*?)</details>', page(client, busy), re.S)[0]
    assert 'name="description"' not in form  # optional, left out of the compact form
    day = (timezone.localdate() - timedelta(days=1)).isoformat()
    when = {"worked_on": day, "start": "09:00", "end": "10:00"}
    response = client.post(reverse("hours:new"), {"org": org.pk, **when})
    assert response.status_code == 302 and response["Location"] == reverse("hours:mine")
    bad = client.post(reverse("hours:new"), when)
    assert (
        bad.status_code == 200 and "This field is required." in bad.content.decode()
    )  # inline error


def test_now_has_a_one_tap_check_in_for_a_day_that_is_running(client, busy):
    consent.give(
        busy
    )  # location checks agreed to (H4); before that the same card leads to the consent screen
    html = page(client, busy)
    now = re.search(
        r'<section class="card home-card" aria-labelledby="now-title">(.*?)</section>', html, re.S
    )[0]
    assert "Pantry shift" in now
    day = busy.signups.get(event__title="Pantry shift").event
    assert f'action="{reverse("checkin:in", kwargs={"pk": day.pk})}"' in now
    assert "Check in</button>" in now
    assert '<script src="/static/checkin/checkin.js" defer></script>' in html


def test_next_lists_the_day_joined_for_later(client, busy):
    html = page(client, busy)
    nxt = re.search(
        r'<section class="card home-card" aria-labelledby="next-title">(.*?)</section>', html, re.S
    )[0]
    assert "Garden day" in nxt and "Pantry shift" not in nxt


def test_the_feed_shows_each_kind_of_bubble(client, busy, org):
    make_day(org, title="Beach clean-up")
    html = page(client, busy)
    assert "feed-row is-member" in html and "verified with City Shelter in 23 entries." in html
    assert "feed-row is-nonprofit" in html and "Volunteers wanted: Beach clean-up" in html
    assert "feed-row is-levelup level-8" in html and "You reached level 8: Green apple." in html
    assert "coming soon" not in html and "Sharing with your community" not in html


def test_there_is_no_dead_post_box_and_invite_a_friend_is_a_link_not_a_box(client, busy):
    html = page(client, busy)
    assert "<textarea" not in html
    for text in ("Post :", ">Post<", "Your Community", "View more"):
        assert text not in html
    assert (
        f'href="{reverse("social:people")}#invite"' in html
    )  # C12: the invite lives on the people page


def test_the_small_calendar_links_to_the_full_one(client, busy):
    html = page(client, busy)
    assert f'<a href="{reverse("events:calendar")}?month=' in html and "&amp;mine=1" in html
    assert (
        'class="minical-cell is-today"' in html
        or 'class="minical-cell is-outside is-today"' in html
    )
    assert "Meet people while volunteering" in html


# --- Organisations, invitations and the strict page rules --------------------------------------------


def test_a_member_who_runs_an_organisation_sees_a_row_of_links(client, owner, org):
    html = page(client, owner)
    assert 'aria-label="Your organisations"' in html
    assert (
        f'<a href="{reverse("orgs:dashboard", kwargs={"org": org.slug})}">City Shelter</a>' in html
    )


def test_a_plain_member_has_no_organisations_row(client, member):
    assert "Your organisations" not in page(client, member)


def test_a_team_invitation_can_still_be_accepted_or_declined_here(client, member, org, owner):
    invite = TeamInvite.objects.create(org=org, email=member.email, role="staff", invited_by=owner)
    html = page(client, member)
    assert f'action="{reverse("orgs:invitation", kwargs={"pk": invite.pk})}"' in html
    assert 'value="accept"' in html and 'value="decline"' in html


def test_the_page_has_no_inline_styles_or_scripts(client, busy):
    html = page(client, busy)
    assert not re.search(r"\sstyle=", html)
    assert not re.search(r"<script(?![^>]*\ssrc=)", html)
    assert not re.search(r"\son(click|load|submit)=", html)


def test_the_page_stays_within_a_bounded_number_of_queries(
    client, busy, org, owner, django_assert_max_num_queries
):
    for n in range(4):
        later_day(org, busy, days=4 + n)
        make_day(org, title=f"Open {n}")
    TeamInvite.objects.create(org=org, email=busy.email, role="staff", invited_by=owner)
    client.force_login(busy)
    with django_assert_max_num_queries(
        21
    ):  # one more since AV1 (the member's built avatar), one since H4 (has this person agreed to location checks), one since E4 (the unread count in the header) and three since M2 (a verified address, unread messages, the sum in the menu)
        assert client.get("/en/home/").status_code == 200
