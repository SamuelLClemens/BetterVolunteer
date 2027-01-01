"""What the team's figures count and where the floor of 10 people hides them: only verified hours of colleagues who ticked, from the day they ticked, at nonprofits of the business's country, inside the window. A figure that rests on fewer than 10 people reads "Fewer than 10" and no name is ever in the report."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.company import counts, report
from apps.company.models import Challenge, Grant, Policy, TeamDay
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS

from .conftest import make_day, put_hours

pytestmark = pytest.mark.django_db


def figures(business):
    built = report.of(business)
    return {str(row.label): row.cell for _title, rows in built.groups for row in rows}


def test_nine_people_are_hidden_and_ten_are_shown(shop, org, colleagues):
    team = colleagues(shop, 9)
    for who in team:
        put_hours(who, org, 120)
    shown = figures(shop)
    for label in (
        "Colleagues on the team",
        "Colleagues who volunteered",
        "Verified hours",
        "Nonprofits helped",
    ):
        assert shown[label].state == "hidden", label
        assert str(shown[label].text) == "Fewer than 10"
    put_hours(colleagues(shop, 1)[0], org, 120)
    shown = figures(shop)
    assert shown["Colleagues on the team"].text == "10"
    assert shown["Colleagues who volunteered"].text == "10"
    assert shown["Verified hours"].text == "20"
    assert shown["Nonprofits helped"].text == "1"


def test_only_colleagues_who_ticked_are_counted(shop, org, colleagues):
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    for who in colleagues(shop, 5, counting_days=None):
        put_hours(who, org, 600)
    shown = figures(shop)
    assert shown["Colleagues on the team"].text == "15"
    assert shown["Colleagues whose hours count"].text == "10"
    assert shown["Colleagues who volunteered"].text == "10"
    assert shown["Verified hours"].text == "10"  # the five who did not tick add nothing


def test_only_verified_hours_count(shop, org, colleagues):
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
        for status in ("pending", "declined", "withdrawn", "corrected"):
            put_hours(who, org, 240, days_ago=2 + len(status), status=status)
    assert figures(shop)["Verified hours"].text == "10"


def test_hours_at_another_countrys_nonprofit_are_left_out(shop, org, colleagues, stranger):
    israeli = orgs.register(
        stranger, {**DETAILS, "name": "Haifa Shelter", "country": "IL", "city": "Haifa"}
    )
    orgs.review(israeli, "approved", None)
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
        put_hours(who, israeli, 600, days_ago=2)
    shown = figures(shop)
    assert shown["Verified hours"].text == "10" and shown["Nonprofits helped"].text == "1"


def test_hours_before_the_window_are_left_out(shop, org, colleagues, company_switch):
    company_switch(window_days=30)
    for who in colleagues(shop, 10, counting_days=200):
        put_hours(who, org, 60, days_ago=3)
        put_hours(who, org, 600, days_ago=100)
    assert figures(shop)["Verified hours"].text == "10"


def test_nonprofits_helped_counts_each_once(shop, org, other_org, colleagues):
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
        put_hours(who, other_org, 60, days_ago=5)
    assert figures(shop)["Nonprofits helped"].text == "2"


def test_people_at_team_days_are_counted_apart_and_hidden_under_ten(shop, org, colleagues):
    day = make_day(org)
    TeamDay.objects.create(business=shop, event=day, expected=12, state="accepted")
    team = colleagues(shop, 10)
    for who in team[:9]:
        put_hours(who, org, 60, event=day)
    put_hours(team[9], org, 60)  # a tenth colleague volunteered, but not at the team day
    shown = figures(shop)
    assert shown["Colleagues who volunteered"].text == "10"
    assert shown["Colleagues at team days"].state == "hidden"
    put_hours(team[9], org, 60, days_ago=4, event=day)
    assert figures(shop)["Colleagues at team days"].text == "10"


def test_a_declined_or_waiting_team_day_adds_nothing(shop, org, colleagues):
    day = make_day(org)
    TeamDay.objects.create(business=shop, event=day, expected=12, state="declined")
    for who in colleagues(shop, 10):
        put_hours(who, org, 60, event=day)
    assert figures(shop)["Colleagues at team days"].state == "hidden"


def test_paid_volunteer_time_is_a_share_of_the_allowance_and_hidden_under_ten(
    shop, org, colleagues
):
    Policy.objects.create(business=shop, vto_hours=4)
    team = colleagues(shop, 9)
    # The allowance is per calendar year: hours from days ago fall in last year in early January.
    for who in team:
        put_hours(who, org, 120, days_ago=0)
    assert figures(shop)["Share of them used this year"].state == "hidden"
    assert (
        figures(shop)["Paid volunteer hours offered each year"].text == "4"
    )  # a fact of the policy
    last = colleagues(shop, 1)[0]
    put_hours(last, org, 600, days_ago=0)  # ten hours: capped at the four offered
    assert figures(shop)["Share of them used this year"].text == "55%"  # (9 x 2 + 4) of 40 hours


def test_a_challenge_shows_its_progress_only_from_ten_people(shop, org, colleagues):
    today = timezone.localdate()
    Challenge.objects.create(
        business=shop,
        name="Spring",
        goal_hours=100,
        starts_on=today - timedelta(days=10),
        ends_on=today + timedelta(days=10),
    )
    team = colleagues(shop, 10)
    for who in team[:9]:
        put_hours(who, org, 120)
    assert figures(shop)["Spring: goal 100 hours"].state == "hidden"
    put_hours(team[9], org, 120)
    assert figures(shop)["Spring: goal 100 hours"].text == "20 hours"


def test_the_pledged_grant_follows_each_stretch_at_its_rate(shop, org, colleagues, company_switch):
    company_switch(grants_enabled=True)
    today = timezone.localdate()
    Grant.objects.create(
        business=shop,
        per_hour=1000,
        currency="USD",
        started_on=today - timedelta(days=60),
        ended_on=today - timedelta(days=11),
    )
    Grant.objects.create(
        business=shop, per_hour=2000, currency="USD", started_on=today - timedelta(days=10)
    )
    for who in colleagues(shop, 10):
        put_hours(who, org, 60, days_ago=20)  # under $10
        put_hours(who, org, 60, days_ago=5)  # under $20
    assert counts.collect(shop).pledged == Decimal(10 * 10 + 10 * 20)
    assert figures(shop)["Volunteer grant pledged"].text == "$300"


def test_no_grant_row_while_the_switch_is_off(shop, org, colleagues):
    Grant.objects.create(
        business=shop, per_hour=1000, currency="USD", started_on=timezone.localdate()
    )
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    assert "Volunteer grant pledged" not in figures(shop)


def test_the_report_names_nobody_and_prints_no_total_of_hidden_parts(shop, org, colleagues):
    team = colleagues(shop, 12)
    for who in team:
        put_hours(who, org, 60)
    built = report.of(shop)
    text = " ".join(
        str(part)
        for _t, rows in built.groups
        for row in rows
        for part in (row.label, row.cell.text)
    )
    assert not any(who.display_name in text for who in team)
    assert [str(title) for title, _rows in built.groups] == ["Colleagues", "Volunteering"]
    assert [str(row.label) for _t, rows in built.groups for row in rows] == [
        "Colleagues on the team",
        "Colleagues whose hours count",
        "Colleagues who volunteered",
        "Verified hours",
        "Nonprofits helped",
        "Colleagues at team days",
    ]


def test_the_public_headline_needs_ten_people(shop, org, colleagues):
    team = colleagues(shop, 9)
    for who in team:
        put_hours(who, org, 120)
    assert report.public(counts.headline(shop)) is None
    put_hours(colleagues(shop, 1)[0], org, 120)
    assert report.public(counts.headline(shop)) == {
        "people": 10,
        "hours": 20,
        "nonprofits": 1,
        "days": 365,
    }


def test_the_team_figures_cost_a_fixed_number_of_queries(
    shop, org, colleagues, company_switch, django_assert_max_num_queries
):
    company_switch(grants_enabled=True)
    Policy.objects.create(business=shop, vto_hours=8)
    for who in colleagues(shop, 12):
        put_hours(who, org, 60)
    with django_assert_max_num_queries(10):
        report.of(shop)
