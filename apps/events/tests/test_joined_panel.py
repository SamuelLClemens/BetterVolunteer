"""The "You are in" panel on a joined day's page (BV-JOINED1): who sees it, what it says for a plain day, a full day, a day with roles, an online day and a private site, and when it gives way."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events import services
from apps.events.models import Role, RoleEntry, SignUp

from .conftest import detail_url, make_day

pytestmark = pytest.mark.django_db
PANEL = 'id="joined"'


def page(client, day, user=None):
    if user:
        client.force_login(user)
    return client.get(detail_url(day)).content.decode()


def panel(html):
    """The panel alone: from its first tag to the end of the day's head."""
    return html[html.index(PANEL) : html.index("</section>", html.index(PANEL))]


def test_a_joined_day_says_so_once_with_the_place_the_next_steps_and_the_calendar(
    client, day, volunteer
):
    services.join(volunteer, day)
    html = page(client, day, volunteer)
    body = panel(html)
    for words in ("You are in", "Community Hall", "1 Main Street", "Check-in opens at"):
        assert words in body
    assert 'data-pose="cheer"' in body and body.count("btn btn-primary") == 1
    assert "Add to my calendar" in body and 'href="#leave-title"' in body
    assert 'id="leave-title"' in html  # the link to leaving lands on a real place
    assert html.count("Check-in opens at") == 1 and "You are signed up" not in html
    assert "events/joined.css" in html


def test_the_person_who_takes_the_last_place_is_in_and_not_told_the_day_is_full(
    client, org, volunteer, second_volunteer
):
    day = make_day(org, capacity=1)
    services.join(volunteer, day)
    html = page(client, day, volunteer)
    assert PANEL in html
    assert "This volunteer day is full" not in html and "Join the waiting list" not in html
    other = page(client, day, second_volunteer)
    assert PANEL not in other and "This volunteer day is full" in other


def test_a_day_with_roles_names_the_persons_role_and_what_to_bring(client, day, volunteer):
    mine = Role.objects.create(event=day, name="Greeter", bring="A warm coat")
    Role.objects.create(event=day, name="Driver", bring="A licence")
    SignUp.objects.create(event=day, user=volunteer, role=mine)
    body = panel(page(client, day, volunteer))
    assert "Greeter" in body and "A warm coat" in body
    assert "Driver" not in body and "A licence" not in body


@pytest.mark.parametrize("kind", ["pending", "waiting"])
def test_a_person_who_only_asked_for_a_role_is_not_in_yet(client, day, volunteer, kind):
    role = Role.objects.create(event=day, name="Greeter")
    RoleEntry.objects.create(role=role, user=volunteer, kind=kind)
    assert PANEL not in page(client, day, volunteer)


def test_an_online_day_names_no_place_and_no_check_in(client, org, volunteer):
    day = make_day(org, remote=True, venue_name="Online", address="", city="")
    services.join(volunteer, day)
    body = panel(page(client, day, volunteer))
    assert "Online" in body and "There is no check-in online" in body
    assert "Check-in opens at" not in body and "Open on a map" not in body


def test_a_private_address_shows_only_to_the_person_who_is_in(
    client, org, volunteer, second_volunteer
):
    day = make_day(org, private_site=True)
    services.join(volunteer, day)
    assert "1 Main Street" in panel(page(client, day, volunteer))
    assert "1 Main Street" not in page(client, day, second_volunteer)


def test_a_visitor_and_a_member_who_has_not_joined_see_no_panel(client, day, volunteer):
    for user in (None, volunteer):
        html = page(client, day, user)
        assert PANEL not in html and "events/joined.css" not in html


@pytest.mark.parametrize(
    ("fields", "instead"),
    [
        ({"status": "cancelled"}, "This volunteer day was cancelled."),
        ({"starts_at": timedelta(days=-2)}, "This volunteer day has ended."),
        ({"starts_at": timedelta(minutes=-10)}, "Check in"),
    ],
)
def test_the_panel_gives_way_to_a_cancelled_an_ended_and_a_running_day(
    client, org, volunteer, fields, instead
):
    if "starts_at" in fields:
        fields = {"starts_at": timezone.now() + fields["starts_at"]}
    day = make_day(org, **fields)
    SignUp.objects.create(event=day, user=volunteer)
    html = page(client, day, volunteer)
    assert PANEL not in html and instead in html
