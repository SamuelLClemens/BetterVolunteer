"""The one next step on member home (BV-NEXT1): one filled button that fits the person, no empty Now and Next pair, and check-out still at hand after a day has ended."""

import re
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.checkin.models import CheckIn
from apps.home import services
from apps.home.tests.conftest import give_hours, join, later_day, make_day, running_day

pytestmark = pytest.mark.django_db

FIND = "Find a volunteer day"
OPEN = "Open your next volunteer day"


def page(client, user):
    client.force_login(user)
    html = client.get("/en/home/").content.decode()
    return html[html.index("<main") : html.index("</main>")]


def filled(html):
    """The words of every filled button, in page order."""
    found = re.findall(r'<(a|button) class="btn btn-primary"[^>]*>(.*?)</\1>', html, re.S)
    return [re.sub(r"<[^>]+>", "", words).strip() for _, words in found]


def check_in(user, day, out=None):
    return CheckIn.objects.create(
        event=day,
        user=user,
        checked_in_at=day.starts_at,
        checked_out_at=out,
        in_method="location",
        outcome="review" if out else "open",
    )


# --- What the page draws ---------------------------------------------------------------------------


def test_a_new_member_has_one_button_to_find_a_day(client, member):
    html = page(client, member)
    assert filled(html) == [FIND]
    assert html.count(FIND) == 2  # the button and the first step of the welcome
    assert 'id="now-title"' not in html and 'id="next-title"' not in html


def test_a_member_with_nothing_ahead_gets_one_card_and_the_button(client, member, org):
    give_hours(member, org, 9)
    html = page(client, member)
    assert filled(html) == [FIND] and html.count(FIND) == 1
    assert html.count("No volunteer day ahead.") == 1 and 'id="now-title"' not in html


def test_a_day_ahead_is_what_the_button_opens(client, member, org):
    day = later_day(org, member, title="Garden day")
    html = page(client, member)
    assert filled(html) == [OPEN] and FIND not in html
    assert f'<a class="btn btn-primary" href="{day.get_absolute_url()}">' in html
    assert 'id="now-title"' not in html and "is-two" not in html


def test_on_the_day_the_only_filled_button_is_check_in(client, member, org):
    running_day(org, member, title="Pantry shift")
    later_day(org, member, title="Garden day")
    html = page(client, member)
    assert filled(html) == ["Check in"]
    assert "home-pair is-two" in html


def test_after_checking_in_the_only_filled_button_is_check_out(client, member, org):
    check_in(member, running_day(org, member))
    assert filled(page(client, member)) == ["Check out"]


def test_after_checking_out_the_button_moves_on_to_the_day_ahead(client, member, org):
    check_in(member, running_day(org, member), out=timezone.now())
    assert filled(page(client, member)) == [FIND]
    later_day(org, member, title="Garden day")
    assert filled(page(client, member)) == [OPEN]


def test_an_online_day_is_opened_not_checked_in_to(client, member, org):
    running_day(org, member, remote=True)
    assert filled(page(client, member)) == [OPEN]


# --- The rule --------------------------------------------------------------------------------------


def test_a_day_that_has_ended_stays_until_the_time_to_check_out_is_over(member, org):
    day = running_day(org, member)
    check_in(member, day)
    home = services.build(member, now=day.ends_at + timedelta(hours=1))
    assert home.today == [day] and (home.step.kind, home.step.state.kind) == ("panel", "here")
    over = services.build(member, now=day.ends_at + timedelta(hours=3))
    assert over.today == [] and over.step == services.Step("find")


def test_a_day_that_has_ended_goes_away_when_the_member_never_checked_in(member, org):
    day = running_day(org, member)
    assert services.build(member, now=day.ends_at + timedelta(minutes=5)).today == []


def test_a_day_to_check_in_to_comes_before_one_that_is_done(member, org):
    done, ready = running_day(org, member, title="A"), running_day(org, member, title="B")
    check_in(member, done, out=timezone.now())
    home = services.build(member)
    assert home.today == [ready, done] and home.step.day == ready


def test_before_check_in_opens_the_button_opens_the_day(member, org):
    start = timezone.now() + timedelta(hours=1)
    day = join(member, make_day(org, starts_at=start, ends_at=start + timedelta(hours=2)))
    step = services.next_step(member, [day], [], timezone.now())
    assert (step.kind, step.day, step.state.kind) == ("open", day, "soon")
