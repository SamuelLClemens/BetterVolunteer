"""Seed: company volunteering (BZ2): Sunrise Cafe's team has 14 made-up colleagues, 12 of whom count their hours (one ticked three days ago, so the hours before that never count) and two who do not; 11 counted colleagues volunteered at Riverside Garden Collective, 9 of them at the day of an accepted team day, so one figure shows and one stays under the floor; the cafe pledges a volunteer grant, offers paid volunteer hours and runs a challenge; a second team day waits for Riverside's answer. Nothing here gives a colleague the 8 hours that make a member Active, and no offer is touched, so the Clock's results stay as they were."""

from datetime import timedelta

from django.utils import timezone

from apps.company.models import Challenge, Employee, Grant, Policy, TeamDay, WorkDomain
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.people import COLLEAGUES
from apps.sandbox.registry import seed

COUNTING = 12  # colleagues 1 to 12 ticked "Count my verified hours"
LATE = 12  # colleague 12 ticked only three days ago, after the team day
AT_THE_TEAM_DAY = (
    9  # colleagues 1 to 9 worked at the day of the accepted team day (150 minutes each)
)
ELSEWHERE = (10, 11)  # colleagues 10 and 11 worked another day, not at a team day (90 minutes each)


def _hours(who, org, day, minutes, event, decider):
    HourEntry.objects.get_or_create(
        user=who,
        org=org,
        worked_on=day,
        event=event,
        defaults={
            "minutes": minutes,
            "description": "Team volunteering",
            "status": "verified",
            "decided_by": decider,
            "decided_at": timezone.now(),
        },
    )


@seed("company volunteering and volunteer grants", order=70)
def company():
    today = timezone.localdate()
    cafe = Organization.objects.get(name="Sunrise Cafe", kind="business")
    garden = Organization.objects.get(name="Riverside Garden Collective")
    gus = helpers.user("gus")
    walk = Event.objects.get(org=garden, title="Tree walk and weeding (past day)")
    planting = Event.objects.get(org=garden, title="Plant the spring beds")
    WorkDomain.objects.get_or_create(
        business=cafe, domain="sunrisecafe.example.com", defaults={"checked": True}
    )
    Policy.objects.update_or_create(business=cafe, defaults={"vto_hours": 16})
    if not Grant.objects.filter(business=cafe).exists():
        Grant.objects.create(
            business=cafe, per_hour=1000, currency="USD", started_on=today - timedelta(days=60)
        )
    Challenge.objects.get_or_create(
        business=cafe,
        name="Spring giving",
        defaults={
            "goal_hours": 50,
            "starts_on": today - timedelta(days=45),
            "ends_on": today + timedelta(days=45),
        },
    )
    TeamDay.objects.get_or_create(
        business=cafe,
        event=walk,
        defaults={
            "expected": 12,
            "state": "accepted",
            "decided_by": gus,
            "decided_at": timezone.now(),
        },
    )
    TeamDay.objects.get_or_create(business=cafe, event=planting, defaults={"expected": 10})
    for number in range(1, COLLEAGUES + 1):
        who = helpers.user(f"colleague{number:02d}")
        since = today - timedelta(days=3 if number == LATE else 60) if number <= COUNTING else None
        Employee.objects.get_or_create(
            business=cafe, member=who, defaults={"counting_since": since}
        )
        if number in ELSEWHERE:
            _hours(who, garden, today - timedelta(days=20), 90, None, gus)
        elif number == LATE or number > COUNTING or number <= AT_THE_TEAM_DAY:
            _hours(who, garden, walk.local_start.date(), 150 if number != LATE else 120, walk, gus)
