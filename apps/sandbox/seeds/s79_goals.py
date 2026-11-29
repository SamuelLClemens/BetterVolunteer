"""Seed: community goals (GM2). Twelve made-up neighbours (Goal Walker 01 to 12, never signed in) gave verified hours at Brooklyn Neighbors Pantry, which sits in the New York metro: 2 hours each on the 1st of this month (24 hours in all) and 3 hours each on the 1st of last month, ten of them (30 hours), so the New York thermometer reads "24 of 500 hours" with "Last month: 30 hours". Corner Bookshop sponsors that thermometer, and Lakeside Inn has a draft for Chicago that staff switch on in the admin (Chicago then shows "Just getting started": no hours there). Dates are counted from the 1st of the month, so a Reset late in a month still lands in this month."""

from django.utils import timezone

from apps.hours.models import HourEntry
from apps.orgs.models import Organization
from apps.quests.goals import month_start, previous_month
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.sponsors.models import SponsoredItem

PANTRY = "Brooklyn Neighbors Pantry"
WALKERS = 12  # Goal Walker 01 to 12
LAST_MONTH_WALKERS = 10
NOTE = "GM2 sandbox hours"  # marks the rows, so a second run adds nothing


def _hours(pantry, first, people, minutes):
    for number in range(1, people + 1):
        HourEntry.objects.get_or_create(
            user=helpers.user(f"goalwalker{number:02d}"),
            org=pantry,
            worked_on=first,
            event=None,
            description=NOTE,
            defaults={
                "minutes": minutes,
                "status": "verified",
                "decided_by": None,
                "decided_at": timezone.now(),
            },
        )


def _sponsors():
    today = timezone.localdate()
    dates = {"starts_on": month_start(today), "ends_on": today.replace(year=today.year + 1)}
    bookshop = Organization.objects.get(name="Corner Bookshop", kind="business")
    inn = Organization.objects.get(name="Lakeside Inn", kind="business")
    SponsoredItem.objects.get_or_create(
        kind="goal", metro="nyc", active=True, defaults={"business": bookshop, **dates}
    )
    SponsoredItem.objects.get_or_create(
        kind="goal", metro="chi", active=False, defaults={"business": inn, **dates}
    )


@seed("community goals: a metro thermometer and its sponsor", order=79)
def community_goals():
    pantry = Organization.objects.get(name=PANTRY, kind="nonprofit")
    first = month_start(timezone.localdate())
    _hours(pantry, first, WALKERS, 120)
    _hours(pantry, previous_month(first), LAST_MONTH_WALKERS, 180)
    _sponsors()
