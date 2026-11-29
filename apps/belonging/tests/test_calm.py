"""The calm list (SO2): newest first with no ranking, and it always ends with "You are caught up", whether it is empty, holds one item, many, or hit its cap. Each source is read through its own rule: a recap shared with connections reaches only a connection who can see it, never across a block or between an adult and a minor; news comes only from approved nonprofits the member follows; the window and the market limit the list; a switch that is off removes its items."""

import re
from datetime import timedelta

import pytest
from django.urls import reverse

from apps.belonging import calm, config
from apps.belonging.models import DayOutcome, OrgFollow, Recap
from apps.messaging.models import Block

from .conftest import connect, make_day, minor

pytestmark = pytest.mark.django_db
ADDRESS = "belonging:calm"


def open_list(client, user, market="US"):
    client.force_login(user)
    client.cookies["bv_market"] = market
    return client.get(reverse(ADDRESS))


def lines(response):
    """The classes of the items of the list, in order."""
    block = re.search(r'<ol class="bl-calm">(.*?)</ol>', response.content.decode(), re.S).group(1)
    return re.findall(r'<li class="([^"]*)"', block)


def recap_for(user, day, ago, shared="only_me"):
    return Recap.objects.create(
        user=user,
        event=day,
        checked_out_at=day.ends_at - timedelta(days=ago) + timedelta(days=ago),
        shared_with=shared,
    )


def past_day(org, clock, days_ago, **fields):
    start = clock.now - timedelta(days=days_ago, hours=3)
    return make_day(org, starts_at=start, ends_at=start + timedelta(hours=3), **fields)


def test_the_page_is_a_404_while_the_switch_is_off(client, volunteer):
    assert open_list(client, volunteer).status_code == 404


def test_a_visitor_is_sent_to_log_in(client, calm_on):
    response = client.get(reverse(ADDRESS))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_an_empty_list_ends_with_you_are_caught_up(client, calm_on, volunteer):
    response = open_list(client, volunteer)
    assert response.status_code == 200
    assert lines(response) == ["bl-end bl-caught-up"]
    assert "You are caught up" in response.content.decode()
    assert (
        "no-store" in response["Cache-Control"] and response["X-Robots-Tag"] == "noindex, nofollow"
    )


def test_one_item_and_the_end_line_last(client, calm_on, recaps_on, clock, org, volunteer):
    day = past_day(org, clock, 1, title="Soup prep")
    recap_for(volunteer, day, 0)
    response = open_list(client, volunteer)
    assert lines(response) == ["card bl-entry", "bl-end bl-caught-up"]
    assert "Soup prep" in response.content.decode()


def test_many_items_come_newest_first_and_the_last_line_ends_the_list(
    client, calm_on, recaps_on, clock, org, volunteer
):
    for number in (3, 1, 5, 2, 4):
        day = past_day(org, clock, number, title=f"Day number {number}")
        Recap.objects.create(
            user=volunteer, event=day, checked_out_at=clock.now - timedelta(days=number)
        )
    response = open_list(client, volunteer)
    page = response.content.decode()
    places = [page.index(f"Day number {number}") for number in (1, 2, 3, 4, 5)]
    assert places == sorted(places)
    kinds = lines(response)
    assert kinds[-1] == "bl-end bl-caught-up" and kinds.count("card bl-entry") == 5


def test_a_capped_list_says_older_items_are_not_shown_and_still_ends_the_list(
    client, calm_on, recaps_on, clock, org, volunteer, monkeypatch
):
    monkeypatch.setattr(config, "calm_max", lambda: 2)
    for number in (1, 2, 3):
        day = past_day(org, clock, number, title=f"Day number {number}")
        Recap.objects.create(
            user=volunteer, event=day, checked_out_at=clock.now - timedelta(days=number)
        )
    response = open_list(client, volunteer)
    page = response.content.decode()
    assert lines(response) == [
        "card bl-entry",
        "card bl-entry",
        "bl-note help",
        "bl-end bl-caught-up",
    ]
    assert "Older items from these days are not shown." in page
    assert "Day number 3" not in page


def test_what_is_older_than_the_window_is_left_out(
    client, calm_on, recaps_on, clock, org, volunteer
):
    old = past_day(org, clock, 15, title="Fifteen days back")
    fresh = past_day(org, clock, 13, title="Thirteen days back")
    Recap.objects.create(user=volunteer, event=old, checked_out_at=clock.now - timedelta(days=15))
    Recap.objects.create(user=volunteer, event=fresh, checked_out_at=clock.now - timedelta(days=13))
    page = open_list(client, volunteer).content.decode()
    assert "Thirteen days back" in page and "Fifteen days back" not in page


def test_the_member_own_recap_leads_to_it(client, calm_on, recaps_on, clock, org, volunteer):
    day = past_day(org, clock, 1)
    recap_for(volunteer, day, 0)
    page = open_list(client, volunteer).content.decode()
    assert reverse("belonging:recap", kwargs={"event": day.pk}) in page


@pytest.fixture
def friend_recap(calm_on, recaps_on, clock, org, volunteer, second_volunteer):
    """Walt shared his recap of a day with his connections, and Vera is one of them."""
    connect(volunteer, second_volunteer)
    day = past_day(org, clock, 1, title="Shared soup day")
    return Recap.objects.create(
        user=second_volunteer,
        event=day,
        checked_out_at=clock.now - timedelta(days=1),
        shared_with="connections",
    )


def test_a_connection_sees_a_recap_shared_with_connections(client, friend_recap, volunteer):
    page = open_list(client, volunteer).content.decode()
    assert "Walt volunteered with" in page and "Shared soup day" in page


def test_a_recap_kept_to_its_owner_reaches_nobody(client, friend_recap, volunteer):
    Recap.objects.update(shared_with="only_me")
    assert "Walt" not in open_list(client, volunteer).content.decode()


def test_somebody_who_is_not_a_connection_sees_nothing(client, friend_recap, third):
    assert "Walt" not in open_list(client, third).content.decode()


@pytest.mark.parametrize("blocker_is_viewer", [True, False])
def test_a_block_either_way_hides_it(
    client, friend_recap, volunteer, second_volunteer, blocker_is_viewer
):
    pair = (volunteer, second_volunteer) if blocker_is_viewer else (second_volunteer, volunteer)
    Block.objects.create(blocker=pair[0], blocked=pair[1])
    assert "Walt" not in open_list(client, volunteer).content.decode()


def test_nothing_passes_between_an_adult_and_a_minor(
    client, friend_recap, volunteer, second_volunteer, monkeypatch
):
    minor(monkeypatch, second_volunteer)
    assert "Walt" not in open_list(client, volunteer).content.decode()


def test_the_shared_recap_shows_no_hours_and_no_other_person(
    client, friend_recap, volunteer, third
):
    Recap.objects.create(
        user=third, event=friend_recap.event, checked_out_at=friend_recap.checked_out_at
    )
    page = open_list(client, volunteer).content.decode()
    assert (
        "Xena" not in page and "hours" not in page.lower().split("calm list")[-1].split("</ol>")[0]
    )


@pytest.fixture
def followed(calm_on, follows_on, recaps_on, clock, org, volunteer):
    OrgFollow.objects.create(user=volunteer, org=org)
    return org


def test_a_followed_nonprofit_shows_its_new_days_and_its_reported_numbers(
    client, followed, clock, volunteer
):
    posted = make_day(followed, title="Garden morning")
    done = past_day(followed, clock, 2, title="Pack-out")
    DayOutcome.objects.create(event=done, count=600, what="meals packed")
    page = open_list(client, volunteer).content.decode()
    assert f"{followed.name} posted a volunteer day: Garden morning." in page
    assert f"The team at {followed.name} reports: 600 meals packed (Pack-out)." in page
    assert reverse("events:detail", kwargs={"pk": posted.pk}) in page


def test_a_nonprofit_that_is_not_followed_shows_nothing(
    client, calm_on, follows_on, recaps_on, clock, org, volunteer
):
    make_day(org, title="Garden morning")
    assert "Garden morning" not in open_list(client, volunteer).content.decode()


def test_a_nonprofit_that_is_no_longer_approved_shows_nothing(client, followed, volunteer):
    make_day(followed, title="Garden morning")
    followed.status = "closed"
    followed.save()
    assert "Garden morning" not in open_list(client, volunteer).content.decode()


def test_news_follows_the_market_and_never_shows_the_other_country(
    client, followed, clock, volunteer
):
    make_day(followed, title="Brooklyn shelves", country="US")
    make_day(followed, title="Tel Aviv shelves", country="IL")
    us = open_list(client, volunteer, "US").content.decode()
    il = open_list(client, volunteer, "IL").content.decode()
    assert "Brooklyn shelves" in us and "Tel Aviv shelves" not in us
    assert "Tel Aviv shelves" in il and "Brooklyn shelves" not in il


def test_a_switch_that_is_off_removes_its_items(client, calm_on, clock, org, volunteer, follows_on):
    OrgFollow.objects.create(user=volunteer, org=org)
    day = past_day(org, clock, 1, title="Soup prep")
    Recap.objects.create(user=volunteer, event=day, checked_out_at=clock.now - timedelta(days=1))
    make_day(org, title="Garden morning")
    page = open_list(client, volunteer).content.decode()
    assert (
        "Garden morning" in page and "Soup prep" not in page
    )  # recaps are off: only the news shows


def test_following_off_removes_the_news(client, calm_on, recaps_on, clock, org, volunteer):
    OrgFollow.objects.create(user=volunteer, org=org)
    make_day(org, title="Garden morning")
    assert "Garden morning" not in open_list(client, volunteer).content.decode()


def test_a_minor_gets_a_404(client, calm_on, volunteer, monkeypatch):
    minor(monkeypatch, volunteer)
    assert open_list(client, volunteer).status_code == 404


def test_the_builder_takes_the_market_as_an_argument(calm_on, recaps_on, clock, org, volunteer):
    day = past_day(org, clock, 1, country="IL")
    Recap.objects.create(user=volunteer, event=day, checked_out_at=clock.now - timedelta(days=1))
    assert (
        calm.build(volunteer, "US").entries == [] and len(calm.build(volunteer, "IL").entries) == 1
    )
