"""GM1 integrity (docs/MASTER-PLAN.md 8.8): only verified hours move any quest, stamp, rhythm month or level-up; a person's minutes of one date are capped; the anomaly share is measured against its target."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command

from apps.events.models import Role, RoleSkill, SignUp
from apps.levels import ladder
from apps.profiles.models import MemberSkill
from apps.quests import (
    days,
    integrity,
    levelup,
    passport,
    rhythm,
    seasonal,
    services,
    skillquests,
    steps,
)

from .conftest import NOW, TODAY, ago, day_of, hour

UNVERIFIED = ["pending", "declined", "withdrawn", "corrected"]
MLK = {
    "id": "x",
    "countries": ["US"],
    "label": "x",
    "text": {"label": "x"},
    "min_minutes": 60,
    "window": {"kind": "fixed", "month": 10, "day": 20, "before_days": 1, "after_days": 1},
}


@pytest.mark.parametrize("status", UNVERIFIED)
def test_unverified_hours_never_move_anything(status, volunteer, org, set_quests):
    """The hours sit on a food day, inside a seasonal window, long enough for the first level: and still nothing moves."""
    set_quests(seasonal=(MLK,))
    event = day_of(org, "food")
    hour(
        volunteer,
        org,
        ago(1),
        minutes=ladder.get(1).minutes,
        status=status,
        event=event,
        source="location",
    )
    entries = days.rows(volunteer)
    verified = days.verified_days(entries, with_causes=True)
    assert entries == [] and verified == ()
    assert passport.build(verified).earned == 0
    assert rhythm.build(verified, TODAY).months == 0
    assert levelup.current(entries, TODAY) is None
    assert [quest.done for quest in seasonal.seasonal(verified, "US", TODAY)] == [False]
    assert not steps.first_steps(volunteer)[4].done  # the first check-in


@pytest.mark.parametrize("status", UNVERIFIED)
def test_unverified_hours_never_finish_a_skill_quest(status, volunteer, org, set_quests):
    day = day_of(org)
    role = Role.objects.create(event=day, name="Teacher")
    RoleSkill.objects.create(role=role, skill="teaching")
    SignUp.objects.create(event=day, user=volunteer, role=role)
    MemberSkill.objects.create(user=volunteer, skill="teaching")
    hour(volunteer, org, ago(1), status=status, event=day)
    assert [quest.done for quest in skillquests.skill_quests(volunteer)] == [False]


def test_the_same_hours_move_everything_once_verified(volunteer, org, set_quests):
    set_quests(seasonal=(MLK,))
    event = day_of(org, "food")
    hour(volunteer, org, ago(0), minutes=ladder.get(1).minutes, event=event, source="location")
    entries = days.rows(volunteer)
    verified = days.verified_days(entries, with_causes=True)
    assert passport.build(verified).earned == 1
    assert rhythm.build(verified, TODAY).months == 1
    assert levelup.current(entries, TODAY).level.number == 1
    assert [quest.done for quest in seasonal.seasonal(verified, "US", TODAY)] == [True]
    assert steps.first_steps(volunteer)[4].done


def test_a_journey_of_only_unverified_hours_is_empty(volunteer, org):
    day = day_of(org, "food", "health")
    hour(volunteer, org, ago(1), status="pending", event=day)
    journey = services.build(volunteer, "US", TODAY)
    assert journey.passport.earned == 0 and journey.rhythm.months == 0 and journey.level_up is None


def test_one_dates_minutes_are_capped(volunteer, org, set_quests):
    set_quests(daily_cap_minutes=480)
    hour(volunteer, org, ago(2), minutes=420)
    hour(volunteer, org, ago(2), minutes=420, event=day_of(org))
    (day,) = days.verified_days(days.rows(volunteer))
    assert (day.raw_minutes, day.minutes) == (840, 480)
    assert day.minutes_for() == 480


def test_a_quest_that_needs_more_than_the_cap_is_never_done_in_one_day(volunteer, org, set_quests):
    rule = {**MLK, "min_minutes": 600}
    set_quests(daily_cap_minutes=480, seasonal=(rule,))
    event = day_of(org, "food")
    hour(volunteer, org, ago(0), minutes=500, event=event)
    hour(volunteer, org, ago(0), minutes=500)
    verified = days.verified_days(days.rows(volunteer), with_causes=True)
    assert [quest.done for quest in seasonal.seasonal(verified, "US", TODAY)] == [False]


def seed_hours(user, organization, per_person):
    for offset, minutes in enumerate(per_person):
        hour(user, organization, ago(offset + 1), minutes=minutes)


def test_the_anomaly_share_counts_the_hours_of_days_above_the_cap(
    volunteer, second_volunteer, org, set_quests
):
    set_quests(daily_cap_minutes=480, anomaly_target_percent=2)
    seed_hours(volunteer, org, [120] * 10)  # 20 h on ten ordinary days
    hour(second_volunteer, org, ago(1), minutes=400)
    hour(second_volunteer, org, ago(1), minutes=200)  # 10 h on one date: flagged
    report = integrity.report(ago(30))
    assert (report.flagged_days, report.people) == (1, 1)
    assert report.total_minutes == 1800 and report.flagged_minutes == 600
    assert round(report.percent, 1) == 33.3 and not report.within_target


def test_the_anomaly_share_is_within_target_when_nothing_is_flagged(volunteer, org):
    seed_hours(volunteer, org, [120, 180])
    report = integrity.report(ago(30))
    assert report.flagged_days == 0 and report.percent == 0 and report.within_target


def test_the_anomaly_report_ignores_unverified_and_old_hours(volunteer, org):
    hour(volunteer, org, ago(1), minutes=700, status="pending")
    hour(volunteer, org, NOW.date() - timedelta(days=200), minutes=700)
    assert integrity.report(ago(30)).total_minutes == 0


def test_the_integrity_command_prints_counts_and_no_name(volunteer, org):
    seed_hours(volunteer, org, [120])
    out = StringIO()
    call_command("quest_integrity", "--days", "30", stdout=out)
    text = out.getvalue()
    assert "Share 0.00%" in text and "within the target" in text
    assert volunteer.email not in text
