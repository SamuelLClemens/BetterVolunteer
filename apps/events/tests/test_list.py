"""Opportunities page tests: open without an account, honest empty states, filters, the map markup and its policy, and right-to-left layout."""

import re
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import EventCause

from .conftest import make_day

pytestmark = pytest.mark.django_db


def test_opportunities_open_without_an_account(client):
    response = client.get("/en/opportunities/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "Volunteer opportunities near you" in html
    assert "No volunteer days are open yet" in html and "pilot" not in html.lower()
    assert 'href="/en/waitlist/?as=member"' in html and "Tell me when days open near me" in html
    assert 'href="/en/nonprofits/"' in html
    assert "How Better Volunteer works" in html


def test_with_nothing_listed_there_is_no_filter_map_or_script(client):
    html = client.get("/en/opportunities/").content.decode()
    for part in ('role="search"', "data-map", "maplibre", "map.js", "nearby.js"):
        assert part not in html


def test_explore_is_marked_as_the_current_section(client, org):
    for n in range(5):  # a visitor's menu lists Explore once the market has 5 upcoming days
        make_day(org, title=f"Day {n}")
    html = client.get("/en/find/").content.decode()  # FD1: Explore leads to the Find page
    assert 'href="/en/find/" aria-current="page"' in html


@pytest.mark.parametrize("code", ["he", "ar"])
def test_opportunities_lay_out_right_to_left(client, code):
    html = client.get(f"/{code}/opportunities/").content.decode()
    assert f'<html lang="{code}" dir="rtl">' in html


def test_only_safe_methods_are_allowed(client):
    assert client.post("/en/opportunities/").status_code == 405


def test_the_list_is_a_plain_form_and_a_list_that_work_without_the_map(client, org):
    first, second = make_day(org, title="Pantry shift"), make_day(org, title="Beach walk")
    html = client.get("/en/opportunities/").content.decode()
    assert re.search(r'<form class="filters" method="get" action="/en/opportunities/"', html)
    assert "2 volunteer days coming up" in html
    for day in (first, second):
        assert f'href="/en/opportunities/{day.pk}/"' in html
    # the map box holds its place from the first paint (no layout shift); the tools wait for the script
    assert re.search(r"<div class=\"nearby-map\" data-map role", html)
    assert re.search(r"<div class=\"nearby-tools\" data-nearby hidden", html)


def test_map_and_list_show_the_same_days(client, org):
    for number in range(4):
        make_day(org, title=f"Day {number}", starts_at=timezone.now() + timedelta(days=number + 1))
    html = client.get("/en/opportunities/?q=day").content.decode()
    pins = re.findall(
        r'<li class="card day[^"]*" data-day data-lat="([^"]+)" data-lng="([^"]+)"', html
    )
    links = re.findall(r'<h3><a href="/en/opportunities/\d+/">', html)
    assert len(pins) == len(links) == 4  # the script pins exactly the cards on the page


def test_pins_are_plain_numbers_in_every_language(client, org):
    make_day(org)
    for code in ("en", "de", "fr", "ru", "he", "ar"):
        html = client.get(f"/{code}/opportunities/").content.decode()
        assert 'data-lat="30.267200" data-lng="-97.743100"' in html  # never "30,267200"


def test_a_filter_narrows_the_list_and_offers_a_way_back(client, org):
    EventCause.objects.create(event=make_day(org, title="Food day"), cause="food")
    make_day(org, title="Tree day")
    html = client.get("/en/opportunities/?cause=food").content.decode()
    assert "Food day" in html and "Tree day" not in html
    assert "1 volunteer day matches" in html
    assert 'class="filters-more" open' in html  # the chosen filter stays visible
    assert 'option value="food" selected' in html
    assert "Clear all filters" in html


def test_no_match_says_so_and_keeps_the_filters(client, org):
    make_day(org, title="Food day")
    html = client.get("/en/opportunities/?q=zebra").content.decode()
    assert "No volunteer days match these filters" in html
    assert 'role="search"' in html
    assert "data-map" not in html  # nothing to pin
    assert "No volunteer days are open yet" not in html


def test_a_long_result_tells_people_to_narrow_it(client, org, monkeypatch):
    monkeypatch.setattr("apps.events.search.MAX_SHOWN", 1)
    make_day(org, title="One")
    make_day(org, title="Two")
    html = client.get("/en/opportunities/").content.decode()
    assert "Showing the first 1. Narrow your search to see the rest." in html


def test_titles_are_escaped_in_the_list_the_popups_copy(client, org):
    make_day(org, title="<b>Bold</b> & co")
    html = client.get("/en/opportunities/").content.decode()
    assert "<b>Bold</b>" not in html
    assert "&lt;b&gt;Bold&lt;/b&gt; &amp; co" in html


def test_only_this_page_may_reach_the_tile_server(client, org):
    make_day(org)
    policy = client.get("/en/opportunities/")["Content-Security-Policy"]
    assert "connect-src 'self' https://tiles.openfreemap.org" in policy
    assert "img-src 'self' data: https://tiles.openfreemap.org" in policy
    assert "script-src 'self';" in policy and "unsafe" not in policy
    for path in ("/en/calendar/", f"/en/opportunities/{make_day(org).pk}/", "/en/"):
        other = client.get(path)["Content-Security-Policy"]
        assert "openfreemap" not in other


def test_the_page_does_not_query_once_per_day(client, org, django_assert_max_num_queries):
    for number in range(12):
        day = make_day(org, title=f"Day {number}")
        EventCause.objects.create(event=day, cause="food")
    with django_assert_max_num_queries(8):
        assert client.get("/en/opportunities/").status_code == 200
