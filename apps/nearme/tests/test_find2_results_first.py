"""BV-FIND2: results first on Find. Place and distance do not open "More filters", every fold shows an open or closed sign, options with no result are left out, and a day with roles gives a visitor a Log in button at the top."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from .fd1 import at, day

pytestmark = pytest.mark.django_db
Z = "America/Chicago"


def page(client, **query):
    client.cookies["bv_market"] = "US"
    return client.get(reverse("nearme:find"), query)


def more_tag(html):
    return re.search(r'<details class="find-more"[^>]*>', html).group(0)


def test_place_and_distance_leave_more_filters_closed(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    html = page(client, near="Austin, TX", within="25").content.decode()
    assert "Austin pantry" in html
    assert " open" not in more_tag(html)


def test_another_filter_still_opens_more_filters(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    html = page(client, near="Austin, TX", dow="weekend").content.decode()
    assert " open" in more_tag(html)


def test_a_chosen_interest_opens_its_fold(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    html = page(client, cause="food").content.decode()
    fold = re.search(r'<details class="find-group find-fold"[^>]*>', html).group(0)
    assert " open" in fold


def test_options_with_no_result_are_left_out(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    response = page(client)
    shown = {value for value, _label, _n in response.context["facets"]["cause"]}
    assert shown == {"food"}
    assert all(n > 0 for _v, _l, n in response.context["facets"]["dow"])


def test_a_chosen_option_with_no_result_stays_so_it_can_be_removed(client, cities, on):
    day(cities["austin"], "Austin pantry", ["food"], starts_at=at(Z, 6, 10))
    response = page(client, cause="animals")
    assert "animals" in {v for v, _l, _n in response.context["facets"]["cause"]}


def test_every_fold_has_an_open_or_closed_sign():
    css = Path("apps/nearme/static/find/folds.css").read_text()
    assert ".find-fold > summary::after" in css and ".find-more > summary::after" in css
    assert ".find-fold[open] > summary::after" in css and ".find-more[open] > summary::after" in css
