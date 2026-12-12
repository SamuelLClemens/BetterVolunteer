"""BV-UI3: the Find list in the new look: a day card with a date block, one filled button in the empty state, the chips as parts."""

import pytest
from django.urls import reverse

from .fd1 import at, day

pytestmark = pytest.mark.django_db
Z = "America/Chicago"


def get(client, **query):
    client.cookies["bv_market"] = "US"
    return client.get(reverse("nearme:find"), query).content.decode()


def test_card_is_a_day_card_with_a_date_block(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    html = get(client)
    assert 'class="day-card find-card"' in html
    assert 'class="date-block"' in html
    assert "Austin pantry" in html


def test_empty_state_has_one_filled_button_and_no_other_country(client, cities, on):
    html = get(client)
    assert html.count('class="btn btn-primary"') == 1
    assert "Tell us when more opens near you" in html
    assert "Israel" not in html.split('class="find-head')[1]


def test_filters_in_use_are_filter_chips(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    html = get(client, online="1")
    assert "chip-filter" in html
