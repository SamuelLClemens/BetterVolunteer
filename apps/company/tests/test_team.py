"""A colleague's consent: ticking counts only the hours from that day, unticking hides every hour at once, ticking again never brings back what was worked before it, and leaving deletes the place; also "Download my data" and deleting the account."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts import services as accounts
from apps.company import counts, team
from apps.company.models import Employee

from .conftest import put_hours

pytestmark = pytest.mark.django_db


def test_a_new_place_counts_nothing(shop, org, colleagues):
    (who,) = colleagues(shop, 1, counting_days=None)
    put_hours(who, org, days_ago=1)
    assert counts.collect(shop).minutes == 0


def test_ticking_counts_only_hours_from_that_day(shop, org, colleagues):
    (who,) = colleagues(shop, 1, counting_days=None)
    put_hours(who, org, 60, days_ago=10)
    put_hours(who, org, 90, days_ago=2)
    team.set_counting(
        Employee.objects.get(member=who), True, today=timezone.localdate() - timedelta(days=5)
    )
    assert counts.collect(shop).minutes == 90  # the hour ten days ago was before the tick


def test_ticking_again_keeps_the_first_day(shop, colleagues):
    (who,) = colleagues(shop, 1, counting_days=None)
    place = Employee.objects.get(member=who)
    first = timezone.localdate() - timedelta(days=9)
    team.set_counting(place, True, today=first)
    team.set_counting(place, True, today=timezone.localdate())
    place.refresh_from_db()
    assert place.counting_since == first


def test_unticking_hides_every_hour_at_once(shop, org, colleagues):
    people = colleagues(shop, 3)
    for who in people:
        put_hours(who, org, 60, days_ago=4)
    assert counts.collect(shop).minutes == 180
    team.set_counting(Employee.objects.get(member=people[0]), False)
    assert counts.collect(shop).minutes == 120


def test_ticking_again_never_brings_back_the_history(shop, org, colleagues):
    (who,) = colleagues(shop, 1)
    put_hours(who, org, 60, days_ago=6)  # worked while it counted
    place = Employee.objects.get(member=who)
    team.set_counting(place, False)
    put_hours(who, org, 60, days_ago=3)  # worked while it did not count
    assert counts.collect(shop).minutes == 0
    team.set_counting(
        Employee.objects.get(member=who), True, today=timezone.localdate() - timedelta(days=1)
    )
    assert counts.collect(shop).minutes == 0  # neither the old hour nor the one in the gap
    put_hours(who, org, 45, days_ago=0)
    assert counts.collect(shop).minutes == 45


def test_leaving_deletes_the_place_and_the_choice(shop, org, colleagues):
    (who,) = colleagues(shop, 1)
    put_hours(who, org)
    team.leave(who)
    assert Employee.objects.count() == 0
    assert counts.collect(shop).minutes == 0
    assert team.place_of(who) is None


def test_a_visitor_has_no_place(shop):
    from django.contrib.auth.models import AnonymousUser

    assert team.place_of(AnonymousUser()) is None


def test_download_my_data_names_the_place_and_never_a_work_address(shop, colleagues):
    (who,) = colleagues(shop, 1)
    data = accounts.export_data(who)["company"]
    assert data["business"] == "Corner Shop"
    assert data["hours_count_since"] == (timezone.localdate() - timedelta(days=30)).isoformat()
    assert "@" not in str(data)


def test_download_my_data_is_empty_for_a_member_on_no_team(volunteer):
    assert accounts.export_data(volunteer)["company"] is None


def test_deleting_the_account_deletes_the_place(shop, colleagues):
    (who,) = colleagues(shop, 1)
    who.delete()
    assert Employee.objects.count() == 0
