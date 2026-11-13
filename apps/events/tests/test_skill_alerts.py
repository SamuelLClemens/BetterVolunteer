"""Skill alerts (OP1): a new role that asks for a skill tells opted-in members of the same country who declared it, once, within the daily cap."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.events import roles
from apps.events.models import SignUp
from apps.notify.models import Notice
from apps.orgs.services import membership_by_slug
from apps.profiles import skilllist

from .conftest import make_day


@pytest.fixture
def runner(org, owner):
    return membership_by_slug(owner, org.slug)


@pytest.fixture
def driver(volunteer):
    volunteer.country = "US"
    volunteer.save()
    skilllist.save(volunteer, ["driving"], True)
    return volunteer


def alerts(user):
    return Notice.objects.filter(user=user, kind="role_skill")


def test_a_member_with_the_skill_gets_exactly_one_notice(runner, org, driver):
    role = roles.add_role(runner, make_day(org), {"name": "Driver"}, ["driving", "first-aid"], [])
    assert alerts(driver).count() == 1
    assert alerts(driver).get().facts["skills"] == ["driving"]
    from apps.events.skillalerts import notify_role

    assert notify_role(role) == 0 and alerts(driver).count() == 1  # a second run tells no one twice


def test_the_notice_reads_and_leads_to_the_day(runner, org, driver):
    from apps.notify import services as notices

    day = make_day(org)
    roles.add_role(runner, day, {"name": "Driver"}, ["driving"], [])
    shown = notices.show(alerts(driver).get())
    assert "Driver" in shown.title and "Driving and delivery" in shown.body
    assert shown.url == day.get_absolute_url()


@pytest.mark.parametrize(
    "why", ["no-alerts", "other-country", "no-skill", "nice-only", "joined", "inactive"]
)
def test_nobody_else_is_told(runner, org, driver, why):
    required, nice = ["driving"], []
    if why == "no-alerts":
        skilllist.save(driver, ["driving"], False)
    elif why == "other-country":
        driver.country = "IL"
        driver.save()
    elif why == "no-skill":
        skilllist.save(driver, ["gardening"], True)
    elif why == "nice-only":
        required, nice = [], ["driving"]
    elif why == "inactive":
        driver.is_active = False
        driver.save()
    day = make_day(org)
    if why == "joined":
        SignUp.objects.create(event=day, user=driver)
    roles.add_role(runner, day, {"name": "Driver"}, required, nice)
    assert not alerts(driver).exists()


def test_the_nonprofits_own_team_is_not_alerted(runner, org, owner):
    owner.country = "US"
    owner.save()
    skilllist.save(owner, ["driving"], True)
    roles.add_role(runner, make_day(org), {"name": "Driver"}, ["driving"], [])
    assert not alerts(owner).exists()


def test_the_daily_cap_holds_and_resets_after_a_day(runner, org, driver):
    for number in range(4):
        roles.add_role(
            runner, make_day(org, title=f"Day {number}"), {"name": "Driver"}, ["driving"], []
        )
    assert alerts(driver).count() == 2  # data/skills.json: two a day
    alerts(driver).update(created_at=timezone.now() - timedelta(days=2))
    roles.add_role(runner, make_day(org, title="Later"), {"name": "Driver"}, ["driving"], [])
    assert alerts(driver).count() == 3


def test_a_copy_of_a_day_does_not_alert_again(runner, org, driver):
    day = make_day(org)
    roles.add_role(runner, day, {"name": "Driver"}, ["driving"], [])
    roles.duplicate(runner, day)
    assert alerts(driver).count() == 1


def test_a_cancelled_day_alerts_no_one(runner, org, driver):
    day = make_day(org, status="cancelled")
    roles.add_role(runner, day, {"name": "Driver"}, ["driving"], [])
    assert not alerts(driver).exists()


def test_the_member_can_turn_the_email_off_like_any_notice(driver):
    from apps.notify import services as notices

    notices.save_choices(driver, set())
    assert ("role_skill", False) in [(kind.slug, on) for kind, on in notices.choices(driver)]
