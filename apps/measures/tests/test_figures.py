"""The figures, counted from rows in the test database: the north star takes verified hours of the last full month only, a day counts in the metro of its place, a remote day in none, the two countries never add up, and each share counts the people it names."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events.models import Role, SignUp
from apps.events.tests.conftest import make_day
from apps.measures import figures, rules, services, windows
from apps.measures.tests.conftest import days_ago, flag, give, make_org, pledge
from apps.rewards.models import Redemption

pytestmark = pytest.mark.django_db


def figures_for(country):
    return figures.for_country(country, windows.current())


def last_month(win):
    """A day inside the last full calendar month."""
    return win.month_start + timedelta(days=4)


def members(django_user_model, count, prefix, **fields):
    return [
        django_user_model.objects.create_user(f"{prefix}{i}@example.com", **fields)
        for i in range(count)
    ]


def past_day(org, days, **fields):
    """A day of the volunteer calendar that ended `days` days ago (three hours long)."""
    start = timezone.now() - timedelta(days=days)
    return make_day(
        org,
        starts_at=start,
        ends_at=start + timedelta(hours=3),
        city=fields.pop("city", "New York, NY"),
        country=fields.pop("country", "US"),
        **fields,
    )


def test_the_north_star_counts_verified_hours_of_the_last_full_month(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    (vera,) = members(django_user_model, 1, "vera")
    win = windows.current()
    give(vera, nyc, 600, last_month(win))
    for status in ("pending", "declined", "withdrawn", "corrected"):
        give(vera, nyc, 300, last_month(win), status=status)
    give(vera, nyc, 120, win.month_end)  # this month is not a full month yet
    assert figures_for("US")["north_star"]["nyc"] == 600


def test_a_day_counts_in_the_metro_of_its_city_and_a_remote_day_in_none(owner, django_user_model):
    boston = make_org(owner, "Harbour Kitchen", "Boston, MA")
    (vera,) = members(django_user_model, 1, "vera")
    win = windows.current()
    brooklyn_day = make_day(boston, city="Brooklyn, NY", country="US")
    remote_day = make_day(boston, city="", remote=True, country="US")
    give(vera, boston, 300, last_month(win), event=brooklyn_day)
    give(vera, boston, 300, last_month(win), event=remote_day)
    minutes = figures_for("US")["north_star"]
    assert minutes["nyc"] == 300
    assert "bos" not in minutes or minutes["bos"] == 0


def test_the_countries_never_add_up(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY", country="US")
    tel_aviv = make_org(owner, "Kitchen TLV", "Tel Aviv", country="IL")
    (vera,) = members(django_user_model, 1, "vera")
    win = windows.current()
    give(vera, nyc, 600, last_month(win))
    give(vera, tel_aviv, 720, last_month(win))
    assert dict(figures_for("US")["north_star"]) == {"nyc": 600}
    assert dict(figures_for("IL")["north_star"]) == {"tlv": 720}


def test_show_up_is_the_sign_ups_with_verified_hours_on_that_day(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    day = past_day(nyc, 4)
    users = members(django_user_model, 12, "sam")
    for user in users:
        SignUp.objects.create(event=day, user=user)
    for user in users[:10]:
        give(user, nyc, 180, days_ago(4), event=day)
    assert figures_for("US")["show_up"]["nyc"] == rules.Ratio(10, 12)


def test_spots_filled_are_capped_at_the_limit_of_each_day(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    limited = past_day(nyc, 5, capacity=20)
    roles_day = past_day(nyc, 6)
    for name, spots in (("Pack", 6), ("Sort", 6)):
        Role.objects.create(event=roles_day, name=name, spots=spots)
    unlimited = past_day(nyc, 7)
    crowd = members(django_user_model, 37, "crowd")
    for user in crowd[:15]:
        SignUp.objects.create(event=limited, user=user)
    for user in crowd[15:27]:
        SignUp.objects.create(event=roles_day, user=user)
    for user in crowd[27:37]:
        SignUp.objects.create(event=unlimited, user=user)
    assert figures_for("US")["spots"]["nyc"] == rules.Ratio(15 + 12, 20 + 12)


def test_a_second_verified_day_within_60_days_counts_for_first_timers(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    first_timers = members(django_user_model, 12, "first")
    for user in first_timers:
        give(user, nyc, 180, days_ago(100))
    for user in first_timers[:10]:
        give(user, nyc, 180, days_ago(70))
    too_recent = members(django_user_model, 1, "late")[0]
    give(too_recent, nyc, 180, days_ago(10))
    assert figures_for("US")["second_day"]["nyc"] == rules.Ratio(10, 12)


def test_active_members_are_counted_by_their_city(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    active = members(django_user_model, 12, "act", city="New York, NY", country="US")
    for user in active:
        give(user, nyc, 480, days_ago(300))
    quiet = members(django_user_model, 3, "quiet", city="New York, NY", country="US")
    for user in quiet:
        give(user, nyc, 420, days_ago(300))
    expired = members(django_user_model, 1, "old", city="New York, NY", country="US")[0]
    give(expired, nyc, 480, days_ago(400))
    assert figures_for("US")["pilot_members"]["nyc"] == 12


def test_claimed_nonprofits_and_pledged_businesses_are_counted_now():
    for i in range(12):
        make_org(None, f"Shelf {i}", "New York, NY")
    for i in range(9):
        pledge(make_org(None, f"Deli {i}", "New York, NY", kind="business"))
    ended = pledge(make_org(None, "Closed Deli", "New York, NY", kind="business"))
    ended.ended_at = timezone.now()
    ended.save()
    assert figures_for("US")["pilot_nonprofits"]["nyc"] == 12
    assert figures_for("US")["pilot_businesses"]["nyc"] == 9


def test_redemptions_count_last_full_month_and_the_repeat_rate_counts_the_last_90_days(
    owner, django_user_model
):
    shop = pledge(make_org(owner, "Corner Shop", "New York, NY", kind="business"))
    win = windows.current()
    scanners = members(django_user_model, 10, "scan")
    for index, user in enumerate(scanners):
        earlier = Redemption.objects.create(
            pledge=shop, user=user, token_issued=index * 10 + 1, discount_percent=5
        )
        Redemption.objects.create(
            pledge=shop, user=user, token_issued=index * 10 + 2, discount_percent=5
        )
        Redemption.objects.filter(pk=earlier.pk).update(
            created_at=windows.at_midnight(last_month(win))
        )
    figure = figures_for("US")
    assert figure["redemptions"]["nyc"] == 10
    assert figure["repeat"]["nyc"] == rules.Ratio(10, 10)


def test_verification_time_and_automatic_share_read_the_verified_entries(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    vera = members(django_user_model, 1, "vera")[0]
    for index in range(12):
        give(
            vera,
            nyc,
            60,
            days_ago(index + 1),
            auto_rule="geofence" if index < 10 else "",
            created_at=timezone.now() - timedelta(hours=6),
        )
    figure = figures_for("US")
    assert figure["pilot_auto"]["nyc"] == rules.Ratio(10, 12)
    assert figure["pilot_verify"]["nyc"].sample == 12
    assert round(figure["pilot_verify"]["nyc"].hours) == 6


def test_the_fraud_share_counts_every_entry_of_the_last_90_days(owner, django_user_model):
    nyc = make_org(owner, "Pantry NYC", "New York, NY")
    vera = members(django_user_model, 1, "vera")[0]
    for index in range(20):
        entry = give(
            vera,
            nyc,
            60,
            days_ago(index + 1),
            status="verified" if index < 10 else "pending",
        )
        if index < 10:
            flag(entry)
    assert figures_for("US")["pilot_fraud"]["nyc"] == rules.Ratio(10, 20)


def test_the_page_hides_a_count_of_nine_in_the_real_database(launch):
    for i in range(9):
        make_org(None, f"Shelf {i}", "New York, NY")
    page = services.page()
    us = page["sections"][0]
    row = next(r for group in us.groups for r in group.rows if r.key == "pilot_nonprofits")
    assert str(row.cells[0].text) == "Fewer than 10"
    assert row.cells[0].state == "hidden"
