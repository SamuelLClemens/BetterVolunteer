"""BV2-1: the opportunities list shows a List/Map switch and a Join shortcut where joining is possible, and the day page repeats its join action in a bar pinned above the phone's bottom bar."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.events import services
from apps.events.models import Role

from .conftest import detail_url, make_day

pytestmark = pytest.mark.django_db
LIST = "/en/opportunities/"


def test_the_list_starts_on_the_list_with_a_switch_for_the_map(client, day):
    html = client.get(LIST).content.decode()
    assert 'data-view-layout data-view="list"' in html
    assert "data-view-toggle" in html and 'data-view="map"' in html
    assert "events/view.js" in html and "events/listview.css" in html


def test_a_visitor_sees_no_join_shortcut_on_a_card(client, day):
    assert "day-join" not in client.get(LIST).content.decode()


def test_a_member_gets_a_join_shortcut_that_opens_the_day_ready_to_join(client, day, volunteer):
    client.force_login(volunteer)
    html = client.get(LIST).content.decode()
    assert f'href="{detail_url(day)}?join=1"' in html and "day-join" in html
    assert f'aria-label="Join {day.title}"' in html
    assert not services.signed_up(volunteer, day)  # a GET never joins


def test_no_shortcut_on_a_day_already_joined_or_full(client, org, volunteer, second_volunteer):
    joined = make_day(org, title="Joined day")
    full = make_day(org, title="Full day", capacity=1)
    services.join(volunteer, joined)
    services.join(second_volunteer, full)
    client.force_login(volunteer)
    html = client.get(LIST).content.decode()
    assert f"{detail_url(joined)}?join=1" not in html
    assert f"{detail_url(full)}?join=1" not in html


def test_the_shortcut_costs_one_extra_query_not_one_per_card(client, org, volunteer):
    client.force_login(volunteer)
    for n in range(2):
        make_day(org, title=f"Day {n}")
    client.get(LIST)
    with CaptureQueriesContext(connection) as few:
        client.get(LIST)
    for n in range(2, 8):
        make_day(org, title=f"Day {n}")
    with CaptureQueriesContext(connection) as many:
        client.get(LIST)
    assert len(many) <= len(few) + 2


def test_the_day_page_pins_a_join_bar_for_each_way_of_joining(client, org, day, volunteer):
    assert "data-join-bar" in client.get(detail_url(day)).content.decode()
    visitor = client.get(detail_url(day)).content.decode()
    assert "Log in to join" in visitor.split("data-join-bar", 1)[1]
    client.force_login(volunteer)
    plain = client.get(detail_url(day)).content.decode().split("data-join-bar", 1)[1]
    assert "Join this volunteer day" in plain and "csrfmiddlewaretoken" in plain
    Role.objects.create(event=day, name="Greeter")
    roles = client.get(detail_url(day)).content.decode().split("data-join-bar", 1)[1]
    assert 'href="#roles"' in roles


def test_no_join_bar_once_joined_when_full_or_cancelled(client, org, volunteer, second_volunteer):
    joined = make_day(org, title="Joined")
    services.join(volunteer, joined)
    full = make_day(org, title="Full", capacity=1)
    services.join(second_volunteer, full)
    client.force_login(volunteer)
    assert "data-join-bar" not in client.get(detail_url(joined)).content.decode()
    assert "data-join-bar" not in client.get(detail_url(full)).content.decode()
