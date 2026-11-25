"""Team days: a business asks for one open day of a nonprofit in its own country, the nonprofit's owners, admins and coordinators accept or decline, and nobody else can answer, ask or read."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.company import teamdays
from apps.company.models import TeamDay
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS

from .conftest import make_day

pytestmark = pytest.mark.django_db


def test_a_business_asks_for_an_open_day_of_a_nonprofit(shop, shop_owner, org):
    day = make_day(org)
    row = teamdays.propose(shop_owner, shop, day.pk, "12")
    assert (row.business, row.event, row.expected, row.state) == (shop, day, 12, "proposed")


def test_staff_and_strangers_and_nonprofits_cannot_ask(shop, staff_user, stranger, org, owner):
    day = make_day(org)
    for who, business in ((staff_user, shop), (stranger, shop), (owner, org)):
        with pytest.raises(orgs.RuleError):
            teamdays.propose(who, business, day.pk, 5)
    assert TeamDay.objects.count() == 0


@pytest.mark.parametrize("expected", ["0", "-3", "abc", "", "201"])
def test_a_wrong_number_of_colleagues_is_refused(shop, shop_owner, org, expected):
    day = make_day(org)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, day.pk, expected)


def test_only_days_in_the_businesss_country_that_are_open_and_to_come(
    shop, shop_owner, org, stranger
):
    israeli = orgs.register(
        stranger, {**DETAILS, "name": "Haifa Shelter", "country": "IL", "city": "Haifa"}
    )
    orgs.review(israeli, "approved", None)
    wrong_country = make_day(israeli, country="IL")
    cancelled = make_day(org, status="cancelled", title="Cancelled")
    past = make_day(
        org,
        title="Past",
        starts_at=timezone.now() - timedelta(days=3),
        ends_at=timezone.now() - timedelta(days=3, hours=-3),
    )
    for day in (wrong_country, cancelled, past):
        with pytest.raises(orgs.RuleError):
            teamdays.propose(shop_owner, shop, day.pk, 5)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, 999999, 5)  # not a day at all


def test_a_day_of_an_unapproved_nonprofit_is_not_offered(shop, shop_owner, django_user_model):
    boss = django_user_model.objects.create_user("pending@example.com")
    pending = orgs.register(boss, {**DETAILS, "name": "Pending Pantry"})
    day = make_day(pending)
    assert day not in teamdays.choices(shop)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, day.pk, 5)


def test_a_request_may_not_ask_for_more_places_than_are_left(shop, shop_owner, org):
    day = make_day(org, capacity=4)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, day.pk, 5)
    assert teamdays.propose(shop_owner, shop, day.pk, 4).expected == 4


def test_a_day_is_asked_about_once(shop, shop_owner, org):
    day = make_day(org)
    teamdays.propose(shop_owner, shop, day.pk, 5)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, day.pk, 6)
    assert day not in teamdays.choices(shop)


def test_a_withdrawn_request_may_be_asked_again_but_a_declined_one_may_not(
    shop, shop_owner, org, owner
):
    day = make_day(org)
    row = teamdays.propose(shop_owner, shop, day.pk, 5)
    teamdays.withdraw(shop_owner, shop, row.pk)
    assert day in teamdays.choices(shop)
    again = teamdays.propose(shop_owner, shop, day.pk, 7)
    assert (again.pk, again.state, again.expected, again.decided_by) == (
        row.pk,
        "proposed",
        7,
        None,
    )
    teamdays.decide(owner, org, again.pk, False)
    assert day not in teamdays.choices(shop)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, day.pk, 5)


def test_only_so_many_requests_may_wait(shop, shop_owner, org, company_switch):
    company_switch(open_team_days=2)
    for number in range(2):
        teamdays.propose(shop_owner, shop, make_day(org, title=f"Day {number}").pk, 3)
    with pytest.raises(orgs.RuleError):
        teamdays.propose(shop_owner, shop, make_day(org, title="Day 3").pk, 3)


@pytest.mark.parametrize("who", ["owner", "admin_user", "coordinator"])
def test_the_nonprofits_runners_accept_or_decline(shop, shop_owner, org, request, who):
    first = teamdays.propose(shop_owner, shop, make_day(org, title="One").pk, 5)
    second = teamdays.propose(shop_owner, shop, make_day(org, title="Two").pk, 5)
    person = request.getfixturevalue(who)
    assert teamdays.decide(person, org, first.pk, True).state == "accepted"
    declined = teamdays.decide(person, org, second.pk, False)
    assert (declined.state, declined.decided_by) == ("declined", person)


def test_staff_strangers_and_the_business_cannot_answer(
    shop, shop_owner, org, staff_user, stranger
):
    row = teamdays.propose(shop_owner, shop, make_day(org).pk, 5)
    for who in (staff_user, stranger, shop_owner):
        with pytest.raises(orgs.RuleError):
            teamdays.decide(who, org, row.pk, True)
    row.refresh_from_db()
    assert row.state == "proposed"


def test_another_nonprofits_team_cannot_answer(shop, shop_owner, org, other_org, owner):
    row = teamdays.propose(shop_owner, shop, make_day(org).pk, 5)
    from apps.orgs.models import Membership

    Membership.objects.filter(user=owner, org=other_org).delete()
    other_owner = other_org.memberships.get(role="owner").user
    with pytest.raises(orgs.RuleError):
        teamdays.decide(other_owner, other_org, row.pk, True)  # not its day
    with pytest.raises(orgs.RuleError):
        teamdays.decide(other_owner, org, row.pk, True)  # not its team


def test_an_answered_or_ended_request_cannot_be_answered_again(shop, shop_owner, org, owner):
    row = teamdays.propose(shop_owner, shop, make_day(org).pk, 5)
    teamdays.decide(owner, org, row.pk, True)
    with pytest.raises(orgs.RuleError):
        teamdays.decide(owner, org, row.pk, False)
    late = TeamDay.objects.create(business=shop, event=make_day(org, title="Late"), expected=2)
    type(late.event).objects.filter(pk=late.event.pk).update(
        starts_at=timezone.now() - timedelta(hours=4), ends_at=timezone.now() - timedelta(hours=1)
    )
    with pytest.raises(orgs.RuleError):
        teamdays.decide(owner, org, late.pk, True)


def test_the_business_may_withdraw_a_waiting_or_accepted_request(
    shop, shop_owner, org, owner, staff_user
):
    row = teamdays.propose(shop_owner, shop, make_day(org).pk, 5)
    with pytest.raises(orgs.RuleError):
        teamdays.withdraw(staff_user, shop, row.pk)
    teamdays.decide(owner, org, row.pk, True)
    teamdays.withdraw(shop_owner, shop, row.pk)
    row.refresh_from_db()
    assert row.state == "withdrawn"


def test_the_inbox_and_the_lists_follow_the_state(shop, shop_owner, org, owner):
    first = teamdays.propose(shop_owner, shop, make_day(org, title="One").pk, 5)
    teamdays.propose(shop_owner, shop, make_day(org, title="Two").pk, 5)
    teamdays.decide(owner, org, first.pk, True)
    waiting, accepted = teamdays.inbox(org)
    assert [row.event.title for row in waiting] == ["Two"] and [
        row.event.title for row in accepted
    ] == ["One"]
    assert teamdays.waiting_count(org) == 1
    assert [row.event.title for row in teamdays.upcoming_accepted(shop)] == ["One"]
    assert len(teamdays.for_business(shop)) == 2
