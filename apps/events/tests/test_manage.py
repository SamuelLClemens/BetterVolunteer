"""Organizer page tests: anonymous, other-organization, staff and team access, posting, editing, cancelling and the roster."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.events import services
from apps.events.models import Event

from .conftest import FAR, make_day, manage_url


def payload(**changes):
    data = {
        "title": "Pantry shift",
        "description": "Pack boxes.",
        "causes": ["food", "community"],
        "timezone": "Asia/Jerusalem",
        "starts_at": "2035-05-14T10:00",
        "ends_at": "2035-05-14T13:00",
        "venue_name": "Community Hall",
        "address": "1 Main Street",
        "city": "Austin",
        "country": "US",
        "pin": "30.2672, -97.7431",
        "radius_m": "150",
        "capacity": "",
    }
    return {**data, **changes}


@pytest.mark.parametrize("name", ["manage", "new"])
def test_anonymous_people_are_sent_to_log_in(client, org, name):
    response = client.get(manage_url(name, org))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


def test_other_organizations_look_like_they_do_not_exist(client, org, rival, day):
    client.force_login(rival.memberships.get(role="owner").user)
    assert client.get(manage_url("manage", org)).status_code == 404
    assert client.get(manage_url("new", org)).status_code == 404
    assert client.get(manage_url("edit", org, pk=day.pk)).status_code == 404
    assert client.post(manage_url("cancel", org, pk=day.pk)).status_code == 404
    day.refresh_from_db()
    assert not day.is_cancelled


def test_a_day_is_only_reached_through_its_own_organization(client, org, rival, owner, day):
    client.force_login(rival.memberships.get(role="owner").user)
    assert (
        client.get(manage_url("edit", rival, pk=day.pk)).status_code == 404
    )  # right team, wrong org
    client.force_login(owner)
    assert client.get(manage_url("edit", rival, pk=day.pk)).status_code == 404


def test_businesses_have_no_volunteer_day_pages(client, other_org, stranger):
    client.force_login(stranger)
    assert client.get(manage_url("manage", other_org)).status_code == 404
    assert client.get(manage_url("new", other_org)).status_code == 404


def test_staff_can_look_but_not_change(client, org, staff_user, day):
    client.force_login(staff_user)
    html = client.get(manage_url("manage", org)).content.decode()
    assert "Pantry shift" in html and "Post a volunteer day" not in html
    assert client.get(manage_url("new", org)).status_code == 403
    assert client.post(manage_url("new", org), payload()).status_code == 403
    assert client.get(manage_url("edit", org, pk=day.pk)).status_code == 200
    assert (
        client.post(manage_url("edit", org, pk=day.pk), payload(title="Hacked")).status_code == 403
    )
    assert client.post(manage_url("cancel", org, pk=day.pk)).status_code == 403
    day.refresh_from_db()
    assert day.title == "Pantry shift" and not day.is_cancelled


def test_the_list_names_the_next_step_when_it_is_empty(client, org, owner):
    client.force_login(owner)
    html = client.get(manage_url("manage", org)).content.decode()
    assert "No upcoming volunteer days" in html and "Post your first volunteer day" in html


def test_the_list_shows_upcoming_days_soonest_first(client, org, owner):
    later = make_day(org, title="Later day", starts_at=timezone.now() + timedelta(days=9))
    sooner = make_day(org, title="Sooner day", starts_at=timezone.now() + timedelta(days=2))
    client.force_login(owner)
    html = client.get(manage_url("manage", org)).content.decode()
    assert html.index(sooner.title) < html.index(later.title)


def test_a_coordinator_posts_a_day_on_the_venues_clock(client, org, coordinator):
    client.force_login(coordinator)
    response = client.post(manage_url("new", org), payload())
    event = Event.objects.get()
    assert response.status_code == 302 and response["Location"] == manage_url(
        "edit", org, pk=event.pk
    )
    assert event.starts_at == FAR and event.ends_at == FAR + timedelta(
        hours=3
    )  # 10:00 in Jerusalem is 07:00 UTC
    assert (event.latitude, event.longitude) == (Decimal("30.267200"), Decimal("-97.743100"))
    assert sorted(event.cause_slugs) == ["community", "food"]
    assert event.created_by == coordinator and event.status == "published"


def test_the_form_starts_in_the_organizations_time_zone(client, org, owner):
    client.force_login(owner)
    html = client.get(manage_url("new", org)).content.decode()
    assert '<option value="America/New_York" selected>' in html  # the shelter is in the US


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"ends_at": "2035-05-14T09:00"}, "The day must end after it starts."),
        ({"ends_at": "2035-05-16T13:00"}, "A volunteer day lasts at most 24 hours."),
        (
            {"starts_at": "2020-05-14T10:00", "ends_at": "2020-05-14T12:00"},
            "The day must end in the future.",
        ),
        ({"pin": "somewhere nice"}, "Enter two numbers like 32.0853, 34.7818"),
        ({"pin": "95.0, 10.0"}, "Enter two numbers like 32.0853, 34.7818"),
        ({"radius_m": "5"}, "greater than or equal to 25"),
        ({"radius_m": "5000"}, "less than or equal to 1000"),
        ({"capacity": "0"}, "greater than or equal to 1"),
        ({"title": ""}, "This field is required."),
        ({"causes": ["nonsense"]}, "not one of the available choices"),
    ],
)
def test_a_bad_form_is_explained_next_to_the_field(client, org, owner, changes, message):
    client.force_login(owner)
    response = client.post(manage_url("new", org), payload(**changes))
    assert response.status_code == 200 and message in response.content.decode()
    assert not Event.objects.exists()


@pytest.mark.parametrize(
    "pin", ["32.0853,34.7818", "32.0853 34.7818", " 32.0853; 34.7818 ", "-33.9, 151.2"]
)
def test_pins_pasted_from_maps_apps_are_understood(client, org, owner, pin):
    client.force_login(owner)
    assert client.post(manage_url("new", org), payload(pin=pin)).status_code == 302


def test_a_pending_organization_cannot_post(client, pending_org):
    owner = pending_org.memberships.get().user
    client.force_login(owner)
    assert (
        "You can post volunteer days once your organization is approved."
        in client.get(manage_url("manage", pending_org)).content.decode()
    )
    html = client.post(manage_url("new", pending_org), payload()).content.decode()
    assert "once your organization is approved" in html
    assert not Event.objects.exists()


def test_editing_shows_the_local_time_and_saves_changes(client, org, owner):
    day = make_day(org, starts_at=FAR)
    client.force_login(owner)
    html = client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    assert 'value="2035-05-14T10:00"' in html and 'value="30.267200, -97.743100"' in html
    response = client.post(
        manage_url("edit", org, pk=day.pk), payload(title="Renamed", causes=["arts"], capacity="10")
    )
    assert response.status_code == 302
    day.refresh_from_db()
    assert (day.title, day.capacity, day.cause_slugs, day.starts_at) == (
        "Renamed",
        10,
        ["arts"],
        FAR,
    )


def test_places_cannot_drop_below_the_people_signed_up(
    client, org, owner, volunteer, second_volunteer
):
    day = make_day(org, starts_at=FAR)
    services.join(volunteer, day)
    services.join(second_volunteer, day)
    client.force_login(owner)
    response = client.post(manage_url("edit", org, pk=day.pk), payload(capacity="1"))
    assert "Places cannot be fewer than the people already signed up." in response.content.decode()


def test_a_day_that_ended_is_read_only(client, org, owner):
    day = make_day(org, starts_at=timezone.now() - timedelta(days=2))
    client.force_login(owner)
    html = client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    assert "can no longer be changed" in html
    assert client.post(manage_url("edit", org, pk=day.pk), payload()).status_code == 403


def test_cancelling_marks_the_day_and_needs_post(client, org, coordinator, day):
    client.force_login(coordinator)
    assert client.get(manage_url("cancel", org, pk=day.pk)).status_code == 405
    response = client.post(manage_url("cancel", org, pk=day.pk), follow=True)
    day.refresh_from_db()
    assert day.is_cancelled and "The volunteer day is cancelled." in response.content.decode()
    assert "Cancel this volunteer day" not in response.content.decode()


def test_the_roster_shows_names_only(client, org, owner, day, volunteer):
    services.join(volunteer, day)
    client.force_login(owner)
    html = client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    assert "<li>Vera</li>" in html and "vera@example.com" not in html


def test_the_organization_page_lists_open_days_and_the_dashboard_what_is_next(
    client, org, owner, day
):
    assert "Pantry shift" in client.get(org.get_absolute_url()).content.decode()
    client.force_login(owner)
    soon = make_day(org, title="Tonight", starts_at=timezone.now() + timedelta(hours=5))
    html = client.get(f"/en/o/{org.slug}/manage/").content.decode()
    assert soon.title in html and day.title in html  # the dashboard lists both, soonest first
    assert html.index(soon.title) < html.index(day.title)
    assert f"/en/o/{org.slug}/manage/days/" in html


def test_member_home_shows_the_next_day_joined(client, day, volunteer):
    client.force_login(volunteer)
    assert "You have not joined a volunteer day yet." in client.get("/en/home/").content.decode()
    services.join(volunteer, day)
    html = client.get("/en/home/").content.decode()
    assert "Pantry shift" in html and "You have not joined" not in html
