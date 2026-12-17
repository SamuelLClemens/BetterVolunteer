"""FD1: every filter of the Find page works from the address alone (a plain GET through the Django client, no JavaScript), the counts say what choosing a value adds, and the card says why it shows."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from .fd1 import DALLAS, SAN_MARCOS, at, counts, day, titles

pytestmark = pytest.mark.django_db
Z = "America/Chicago"


@pytest.fixture
def world(cities, owner, on):
    """Nine upcoming US opportunities (and one in Israel that must never show) with known times and attributes."""
    org = cities["austin"]
    mk = {
        "sat": day(org, "Saturday pantry", ["food"], starts_at=at(Z, 6, 10), good_for=",groups,access,", spoken=",en,"),
        "tue": day(org, "Evening animals", ["animals"], starts_at=at(Z, 2, 18), ends_at=at(Z, 2, 19), spoken=",es,"),
        "sun": day(org, "Long garden", ["environment"], starts_at=at(Z, 7, 14), ends_at=at(Z, 7, 19)),
        "rep1": day(org, "Weekly reading", ["education"], starts_at=at(Z, 3, 9, weeks=1), ends_at=at(Z, 3, 10, weeks=1)),
        "rep2": day(org, "Weekly reading", ["education"], starts_at=at(Z, 3, 9, weeks=2), ends_at=at(Z, 3, 10, weeks=2)),
        "web": day(org, "Online tutoring", ["education"], remote=True, venue_name="Online", city="", pin=(0, 0), starts_at=at(Z, 4, 19), ends_at=at(Z, 4, 20)),
        "role": day(org, "Ongoing website help", ["education"], skills=["tutoring"], ongoing=True, need="skills", starts_at=timezone.now(), ends_at=timezone.now() + timedelta(days=60)),
        "marcos": day(cities["marcos"], "San Marcos shelter shift", ["food"], pin=SAN_MARCOS, city="San Marcos, TX", starts_at=at(Z, 6, 9)),
        "dallas": day(cities["dallas"], "Dallas library hour", ["education"], pin=DALLAS, city="Dallas", starts_at=at(Z, 3, 12)),
        "israel": day(cities["telaviv"], "Tel Aviv day", ["food"], country="IL", city="Tel Aviv", timezone="Asia/Jerusalem", starts_at=at(Z, 6, 10)),
    }  # fmt: skip
    return mk


def find(client, market="US", **query):
    client.cookies["bv_market"] = market
    return client.get(reverse("nearme:find"), {"tab": "opportunities", **query})


def test_the_list_is_one_market_and_soonest_first_with_ongoing_roles_last(client, world):
    response = find(client)
    assert response.status_code == 200
    shown = titles(response)
    assert "Tel Aviv day" not in shown and len(shown) == 9
    assert shown[-1] == "Ongoing website help"
    assert (
        shown[0] == "Evening animals" or shown[0] == "Weekly reading"
    )  # tue (week 2) or wed (week 1)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"cause": "animals"}, {"Evening animals"}),
        ({"cause": ["animals", "environment"]}, {"Evening animals", "Long garden"}),
        ({"online": "1"}, {"Online tutoring"}),
        ({"dow": "weekend"}, {"Saturday pantry", "Long garden", "San Marcos shelter shift"}),
        ({"part": "evening"}, {"Evening animals", "Online tutoring"}),
        ({"part": "morning"}, {"Saturday pantry", "Weekly reading", "San Marcos shelter shift"}),
        ({"commit": "ongoing"}, {"Ongoing website help"}),
        ({"commit": "repeating"}, {"Weekly reading"}),
        ({"length": "long"}, {"Long garden"}),
        ({"good": "groups"}, {"Saturday pantry"}),
        ({"good": ["groups", "access"]}, {"Saturday pantry"}),
        ({"lang": "es"}, {"Evening animals"}),
        ({"lang": ["es", "en"]}, {"Evening animals", "Saturday pantry"}),
    ],
)
def test_each_filter_narrows_from_the_address_alone(client, world, query, expected):
    assert set(titles(find(client, **query))) == expected


def test_a_typed_place_and_a_distance_narrow_and_sort_nearest_first(client, world):
    near = find(client, near="78701", within="10")
    assert "San Marcos shelter shift" not in titles(near) and "Dallas library hour" not in titles(
        near
    )
    wide = find(client, near="78701", within="50")
    assert titles(wide)[-1] == "San Marcos shelter shift" and "Dallas library hour" not in titles(
        wide
    )
    card = wide.context["page"].cards[0]
    assert "from" in card.why[0] and "mi" in card.away
    assert "Online tutoring" not in titles(wide)  # an online day has no place


def test_dates_are_read_on_the_venues_clock(client, world):
    saturday = at(Z, 6, 10).astimezone(world["sat"].tz).date().isoformat()
    one = find(client, **{"from": saturday, "to": saturday})
    assert set(titles(one)) == {"Saturday pantry", "San Marcos shelter shift"}


def test_skills_show_once_a_fifth_of_the_opportunities_name_one(client, world, monkeypatch):
    assert "skill" not in find(client).context["facets"]  # 1 of 9 is about 11 percent
    from apps.nearme.find import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings(skills_min_share=0.1))
    shown = find(client)
    assert counts(shown, "skill")["tutoring"] == 1
    assert titles(find(client, skill="tutoring")) == ["Ongoing website help"]


def test_families_and_teens_stay_off_while_the_switch_is_off(client, world, monkeypatch):
    from apps.nearme.find import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings())  # the code default: both off
    response = find(client, good=["teens", "families"])
    assert response.context["find"].good == [] and len(titles(response)) == 9
    assert set(counts(response, "good")) == {"groups", "access"}


def test_families_on_and_teens_off_in_the_shipped_data(client, world):
    """The owner switched families on on 2026-11-17 and teens off on 2026-11-19 (legal item 115)."""
    response = find(client, good=["teens", "families"])
    assert set(response.context["find"].good) == {"families"}
    assert set(counts(find(client), "good")) <= {
        "groups",
        "access",
        "families",
    }  # a value with no result is left out (BV-FIND2)
    assert "teens" not in counts(find(client), "good")


def test_counts_show_what_choosing_a_value_adds(client, world):
    plain = find(client)
    assert counts(plain, "cause")["education"] == 5 and counts(plain, "commit") == {
        "one": 6,
        "repeating": 2,
        "ongoing": 1,
    }
    assert (
        counts(plain, "dow") == {"weekday": 5, "weekend": 3}
        and plain.context["facets"]["online"] == 1
    )
    chosen = find(client, cause="food")  # the cause's own counts ignore the cause filter itself
    assert counts(chosen, "cause")["education"] == 5 and counts(chosen, "dow")["weekend"] == 2
    assert "weekday" not in counts(chosen, "dow")  # no result, so not offered (BV-FIND2)


def test_every_card_says_why_it_shows(client, world):
    response = find(client, cause="food", near="Austin", within="25")
    for card in response.context["page"].cards:
        assert len(card.why) >= 2
    assert any(
        "Your cause: " in line for card in response.context["page"].cards for line in card.why
    )
    html = response.content.decode()
    assert "Why you see this" in html and "Your cause: " in html


def test_a_bad_value_is_ignored_and_never_an_error(client, world):
    response = find(
        client,
        cause="nope",
        dow="x",
        part="x",
        commit="x",
        within="999",
        good="x",
        **{"from": "no"},
    )
    assert response.status_code == 200 and len(titles(response)) == 9
    assert find(client, near="zzzzz").context["find"].unknown_place


def test_the_page_is_private_and_never_reads_a_position(client, world):
    response = find(client, lat="30.2", lng="-97.7")
    assert "no-store" in response["Cache-Control"] and "private" in response["Cache-Control"]
    assert "lat=" not in response.context["find"].query() and len(titles(response)) == 9


def test_the_month_view_is_the_old_calendar_with_the_filters(client, world):
    saturday = at(Z, 6, 10).astimezone(world["sat"].tz)
    month = saturday.strftime("%Y-%m")
    response = find(
        client, view="month", cause="food", month=month, day=saturday.date().isoformat()
    )
    assert response.context["view"] == "month" and response.context["weeks"]
    assert response.context["month_count"] == 2  # the two food days of that Saturday
    assert {e.title for e in response.context["selected_days"]} == {
        "Saturday pantry",
        "San Marcos shelter shift",
    }
    html = response.content.decode()
    assert 'class="cal"' in html and "cause=food" in html  # the month's own links keep the filter


def test_every_filter_has_a_field_in_the_plain_form_and_the_page_runs_no_script_of_its_own(
    client, world, monkeypatch
):
    from apps.nearme.find import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings(skills_min_share=0.1))
    html = find(client).content.decode()
    form = html[
        html.index('class="filters find-form"') : html.index(
            "</form>", html.index('class="filters find-form"')
        )
    ]
    for name in (
        "tab",
        "near",
        "within",
        "online",
        "cause",
        "from",
        "to",
        "dow",
        "part",
        "commit",
        "length",
        "need",
        "good",
        "skill",
        "lang",
    ):
        assert f'name="{name}"' in form, name
    assert 'method="get"' in form and "<script" not in form and "style=" not in form
    assert "onclick" not in html
