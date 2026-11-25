"""Places on a day (slice SO1): a place held for a crew member or a friend counts against the day like a signed-up person, on the day's page and in every list; with both switches off nothing changes and nothing is queried."""

import pytest
from django.http import QueryDict
from django.urls import reverse

from apps.crews import signup
from apps.events import services as events
from apps.events.models import Event
from apps.home import feed, firstday
from apps.nearme.find import cards
from apps.nearme.find.filters import Find

from .conftest import make_day

pytestmark = pytest.mark.django_db


def listed_day(day):
    return events.listed().get(pk=day.pk)


def test_while_both_switches_are_off_places_are_counted_as_before(
    day, volunteer, django_assert_num_queries
):
    events.join(volunteer, day)
    shown = listed_day(day)
    assert not hasattr(shown, "held")  # the list query adds nothing
    with django_assert_num_queries(0):
        assert (shown.held_count, shown.spots_left, shown.is_full) == (0, 4, False)


def test_a_list_counts_the_held_places_in_its_own_query(
    crew, day, volunteer, django_assert_num_queries
):
    signup.sign_up(volunteer, crew, day)
    shown = listed_day(day)
    assert shown.held == 2
    with django_assert_num_queries(0):
        assert (shown.held_count, shown.spots_left, shown.is_full) == (2, 2, False)
    plain = Event.objects.get(pk=day.pk)  # a single day asks the holds itself and agrees
    assert (plain.held_count, plain.spots_left) == (2, 2)


def test_the_day_page_and_the_list_say_the_same(crew, day, client, volunteer, outsider):
    signup.sign_up(volunteer, crew, day)
    client.force_login(outsider)
    page = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "2 places on this day are held" in page
    listing = client.get(reverse("events:list")).content.decode()
    assert "2 places left" in listing


def test_a_day_full_of_held_places_is_not_offered_on_the_home_feed_or_first_day(
    crew, org, clock, volunteer, outsider
):
    day = make_day(org, capacity=3)
    assert day in feed.open_days(outsider, clock.now, "US")
    assert day in firstday.days_for(outsider, "US")
    signup.sign_up(volunteer, crew, day)  # one signed up, two held: full
    assert day not in feed.open_days(outsider, clock.now, "US")
    assert day not in firstday.days_for(outsider, "US")


def test_the_find_cards_read_the_held_places_too(crew, day, volunteer, outsider):
    signup.sign_up(volunteer, crew, day)
    found = cards.for_ids([day.pk], Find(QueryDict(""), "US"), outsider)
    assert [card.event.held for card in found] == [2]


def test_a_stranger_cannot_take_a_place_the_day_page_calls_held(
    crew, org, clock, volunteer, outsider
):
    day = make_day(org, capacity=3)
    signup.sign_up(volunteer, crew, day)
    assert Event.objects.get(pk=day.pk).spots_left == 0
    with pytest.raises(Exception, match="full"):
        events.join(outsider, day)
