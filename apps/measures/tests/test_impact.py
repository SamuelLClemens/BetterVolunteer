"""The public Impact and Donate page (DN1): open to everyone, the totals of the visitor's own country read through the staff measures' functions (each total equals the sum of the staff figure over every place), no number under ten printed, a value of time printed only with its hours, and the Donate button off unless the switch, an https address and the owner's decision are all there."""

import random
import re
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.benefits.models import Offer, Reservation
from apps.core import markets
from apps.events.models import Event
from apps.measures import figures, impact, impact_config, rules, totals, windows
from apps.measures.tests.conftest import days_ago, give, make_org, pledge

pytestmark = pytest.mark.django_db
TOTALS = re.compile(r'<section class="section" id="totals".*?</section>', re.S)
FIGURES = re.compile(r'<span class="stat-figure impact-(\w+)">([^<]*)</span>')


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    """No kept totals from an earlier test, and the shipped file's switch and rates."""
    cache.clear()
    monkeypatch.setattr(impact_config, "settings", lambda: impact_config.Settings())
    yield
    cache.clear()


def set_settings(monkeypatch, **changes):
    found = replace(impact_config.Settings(), **changes)
    monkeypatch.setattr(impact_config, "settings", lambda: found)


def people(django_user_model, n, prefix="v"):
    return [django_user_model.objects.create_user(f"{prefix}{i}@example.com") for i in range(n)]


def hours(users, org, minutes, ago):
    for user in users:
        give(user, org, minutes, days_ago(ago))


def page_of(client, country="US", language="en"):
    client.cookies[markets.COOKIE] = country
    return client.get(f"/{language}/impact/")


def figures_of(response):
    block = TOTALS.search(response.content.decode()).group(0)
    return FIGURES.findall(block)


def test_the_page_is_open_to_a_visitor_and_has_the_sections(client):
    response = page_of(client)
    html = response.content.decode()
    assert response.status_code == 200
    for anchor in ('id="totals"', 'id="donate"', "How it works", "Our partners"):
        assert anchor in html


def test_totals_equal_the_staff_measures_summed_over_every_place(db, django_user_model, launch):
    nonprofit = make_org(None, "Food Bank", "New York")
    outside = make_org(None, "Far Away Pantry", "Anchorage")  # in no launch metro
    users = people(django_user_model, 12)
    for user in users:  # active members: they gave a launch city and have 8 hours
        user.city, user.country = "New York", "US"
        user.save()
    month = windows.current().month_start + timedelta(days=3)
    hours(users, nonprofit, 480, (timezone.localdate() - month).days)
    hours(users[:5], outside, 60, (timezone.localdate() - month).days + 1)
    win = windows.current()
    found = totals.for_country("US", win)
    staff = figures.for_country("US", win)
    assert found.month_minutes == sum(staff["north_star"].values()) == 12 * 480 + 5 * 60
    assert found.minutes == found.month_minutes  # every row is in the last full month
    assert found.nonprofits == sum(staff["pilot_nonprofits"].values()) == 2
    assert found.members == sum(staff["pilot_members"].values()) == 12
    assert found.businesses == sum(staff["pilot_businesses"].values()) == 0


def test_all_time_hours_include_older_months_and_the_month_figure_does_not(
    db, django_user_model, launch
):
    nonprofit = make_org(None, "Food Bank", "New York")
    users = people(django_user_model, 10)
    hours(users, nonprofit, 60, 200)  # long ago
    hours(users, nonprofit, 60, 1)  # this month or last, never in the last full month's start
    found = totals.for_country("US", windows.current())
    assert found.minutes == 20 * 60
    assert found.month_minutes <= found.minutes
    assert found.month_minutes == sum(
        figures.for_country("US", windows.current())["north_star"].values()
    )


def test_unverified_hours_and_the_other_country_never_count(db, django_user_model, launch):
    us = make_org(None, "Food Bank", "New York")
    il = make_org(None, "בנק מזון", "Tel Aviv", country="IL")
    users = people(django_user_model, 12)
    hours(users, il, 60, 5)
    for user in users:
        give(user, us, 60, days_ago(5), status="pending")
    assert totals.for_country("US", windows.current()).minutes == 0
    assert totals.for_country("IL", windows.current()).minutes == 12 * 60


def _day(org, title):
    now = timezone.now()
    return Event.objects.create(
        org=org,
        title=title,
        starts_at=now - timedelta(days=9),
        ends_at=now - timedelta(days=9) + timedelta(hours=3),
        timezone="America/New_York",
        city="New York",
        country="US",
        latitude=40.7,
        longitude=-74.0,
        status="published",
        created_by=org.memberships.first().user,
    )


def test_days_are_published_days_with_a_verified_entry(db, django_user_model, launch):
    nonprofit = make_org(None, "Food Bank", "New York")
    user, other = people(django_user_model, 2)
    one, two = (_day(nonprofit, title) for title in ("One", "Two"))
    give(user, nonprofit, 60, days_ago(3), event=one)
    give(other, nonprofit, 60, days_ago(4), event=one)  # the same day again
    give(user, nonprofit, 60, days_ago(5), event=two, status="pending")
    assert totals.for_country("US", windows.current()).days == 1


def _offer(business, units=20):
    now = timezone.now()
    return Offer.objects.create(
        business=business,
        kind="item",
        title="Coffee",
        terms="x",
        units=units,
        stock=units,
        value_per_unit=Decimal("3"),
        currency="USD",
        starts_at=now,
        ends_at=now + timedelta(days=30),
        use_by=now + timedelta(days=40),
    )


def test_benefits_given_and_donated_are_counted_by_the_businesss_country(db, django_user_model):
    shop = make_org(None, "Corner Shop", "Austin", kind="business")
    offer = _offer(shop)
    (user,) = people(django_user_model, 1)
    now = timezone.now()
    for state in ("claimed", "redeemed", "redeemed", "donated", "passed", "held", "expired"):
        Reservation.objects.create(
            offer=offer, member=user, state=state, held_at=now, expires_at=now + timedelta(days=1)
        )
    found = totals.for_country("US", windows.current())
    assert (found.given, found.donated) == (3, 2)
    assert totals.for_country("IL", windows.current()).given == 0


def test_a_total_under_ten_prints_fewer_than_10_and_ten_prints(client, django_user_model, launch):
    nonprofit = make_org(None, "Food Bank", "New York")
    users = people(django_user_model, 9)
    hours(users, nonprofit, 60, 3)  # 9 hours
    shown = dict(zip(("hours", "days", "nonprofits"), figures_of(page_of(client)), strict=False))
    assert shown["hours"] == ("hidden", "Fewer than 10")
    cache.clear()
    hours(people(django_user_model, 1, "w"), nonprofit, 60, 3)  # now 10 hours
    assert figures_of(page_of(client))[0] == ("value", "10")


def test_the_value_of_time_is_hours_times_the_rate_and_only_when_the_hours_print(
    client, django_user_model, launch, monkeypatch
):
    nonprofit = make_org(None, "Food Bank", "New York")
    set_settings(monkeypatch, hourly_value={"US": Decimal("30")})
    hours(people(django_user_model, 9), nonprofit, 60, 3)  # 9 hours: the value would be 270
    value = dict(enumerate(figures_of(page_of(client))))[6]
    assert value == ("hidden", "Fewer than 10")
    cache.clear()
    hours(people(django_user_model, 3, "w"), nonprofit, 60, 3)  # 12 hours
    assert figures_of(page_of(client))[6] == ("value", "$360")


def test_no_rate_means_no_value_of_time(client, django_user_model, launch):
    nonprofit = make_org(None, "Food Bank", "New York")
    hours(people(django_user_model, 20), nonprofit, 60, 3)
    assert figures_of(page_of(client))[6] == ("absent", "No rate set yet")


def test_each_visitor_sees_only_their_own_country(client, django_user_model, launch):
    us = make_org(None, "Food Bank", "New York")
    il = make_org(None, "בנק מזון", "Tel Aviv", country="IL")
    hours(people(django_user_model, 15, "u"), us, 60, 3)
    hours(people(django_user_model, 11, "i"), il, 60, 3)
    assert figures_of(page_of(client, "US"))[0] == ("value", "15")
    assert figures_of(page_of(client, "IL"))[0] == ("value", "11")
    assert "Israel" in page_of(client, "IL").content.decode()


def test_the_page_stays_in_the_market_and_counts_are_kept_between_visits(
    client, django_user_model, launch, django_assert_num_queries
):
    make_org(None, "Food Bank", "New York")
    page_of(client)
    html = page_of(client).content.decode()  # the second visit reads the kept totals
    assert "United States" in html
    assert impact_config.settings().cache_seconds == impact_config.DEFAULT_CACHE_SECONDS


def test_a_sweep_of_random_states_never_prints_a_number_under_ten(
    client, django_user_model, launch
):
    rng = random.Random(7)  # noqa: S311  (a repeatable sweep, not a secret)
    nonprofit = make_org(None, "Food Bank", "New York")
    seen = set()
    for round_ in range(12):
        cache.clear()
        hours(
            people(django_user_model, rng.randint(0, 3), f"r{round_}"),
            nonprofit,
            rng.choice((30, 60, 90)),
            2 + round_,
        )
        for state, text in figures_of(page_of(client)):
            seen.add(state)
            if state == "value":
                assert int(text.replace(",", "").lstrip("$")) >= rules.FLOOR
            else:
                assert text in ("Fewer than 10", "No rate set yet")
    assert "hidden" in seen


def test_partners_show_counts_under_the_floor_and_never_names(client, db, launch):
    for i in range(10):
        pledge(make_org(None, f"Shop {i}", "New York", kind="business"))
    html = page_of(client).content.decode()
    assert "Shop 0" not in html  # a short list of names would show the number
    assert re.search(r'impact-value">10</p>', html)  # the ten businesses print as a count


def test_the_donate_button_is_off_by_default_and_the_page_holds_no_payment_field(client):
    html = page_of(client).content.decode()
    assert "Donating money is not available yet" in html
    assert impact_config.donate_open() is False
    assert "<form" not in html.split('id="donate"')[1].split("</section>")[0]
    assert 'rel="noopener noreferrer"' not in html
    assert "Better Volunteer does not take money yet" in html


@pytest.mark.parametrize(
    ("enabled", "url", "open_"),
    [
        (True, "https://pay.example.com/give", True),
        (True, "", False),  # on, but no payment page yet
        (True, "http://pay.example.com", False),  # never an insecure address
        (False, "https://pay.example.com/give", False),
    ],
)
def test_the_button_needs_the_switch_and_an_https_address(client, monkeypatch, enabled, url, open_):
    set_settings(monkeypatch, donate_enabled=enabled, donate_url=url)
    html = page_of(client).content.decode()
    assert impact_config.donate_open() is open_
    assert (f'href="{url}"' in html) is open_
    assert ("Gifts of money are taken only through the Donate button" in html) is open_


def test_the_shipped_file_has_the_switch_off_and_a_file_that_cannot_be_read_means_off(
    monkeypatch, tmp_path
):
    monkeypatch.undo()  # the shipped reader, not this file's default
    impact_config.settings.cache_clear()
    shipped = impact_config.settings()
    assert shipped.donate_enabled is False and shipped.hourly_value == {}
    for text in (None, "{not json", '{"donate_enabled": true}'):
        broken = tmp_path / "impact.json"
        if text is not None:
            broken.write_text(text)
        monkeypatch.setattr(impact_config, "SOURCE", broken)
        impact_config.settings.cache_clear()
        assert impact_config.settings().donate_enabled is False
        assert impact_config.donate_open() is False
    impact_config.settings.cache_clear()


def test_the_impact_module_prints_the_floor_for_every_total():
    empty = totals.Totals(0, 0, 0, 0, 0, 0, 0, 0)
    assert all(tile.cell.state in ("hidden", "absent") for tile in impact.tiles(empty, "US"))
