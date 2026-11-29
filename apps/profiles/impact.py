"""The Impact panel (IM1): one reader for every number the panel, the monthly email and the Year page print. Each figure comes from rows already stored (verified hours, quest and level rules, the benefit pool's own rows, the daily view totals); where nothing is stored it is `None` and the page prints "Not measured", never an estimate. Only the member's own figures: nothing here reads another member's name, hours or identity."""

from dataclasses import dataclass
from datetime import date

from django.db.models import Sum
from django.utils import timezone

from apps.benefits import config as benefits
from apps.benefits.models import Reservation
from apps.home import feed
from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.quests import minors
from apps.quests import services as quests

from . import impactconfig, services, thermometer, viewcount

REACHED_STATES = ("held", "claimed", "redeemed")  # a donated unit a member holds, claimed or used


@dataclass(frozen=True)
class Impact:
    """What the panel shows one member on one day. A figure that is `None` is "Not measured"."""

    today: date
    month_minutes: int  # verified minutes worked this calendar month
    minutes: int  # verified minutes in all
    days: int
    nonprofits: int
    thermometer: thermometer.Thermometer
    journey: object  # quests.services.Journey (first steps and the monthly rhythm), or None while quests are off for the member
    profile_views: tuple | None  # (this month, in all), or None while views are not counted
    reached: (
        int | None
    )  # members a donated benefit of theirs reached, or None while the pool is off
    suggestion: object  # an open volunteer day (events.models.Event) or None

    @property
    def month_hours(self):
        return self.month_minutes // 60

    @property
    def hours(self):
        return self.minutes // 60

    @property
    def is_empty(self):
        return not self.minutes


def month_minutes(user, today):
    """Verified minutes the member worked in the calendar month of `today`."""
    return (
        HourEntry.objects.filter(
            user=user, status="verified", worked_on__year=today.year, worked_on__month=today.month
        ).aggregate(n=Sum("minutes"))["n"]
        or 0
    )


def reached_members(user):
    """How many members a benefit this member donated has reached (a member who deleted their account is no longer counted). Only the member's own donations are read."""
    return (
        Reservation.objects.filter(donor_unit__member=user, state__in=REACHED_STATES)
        .exclude(member=None)
        .values("member")
        .distinct()
        .count()
    )


def suggested_day(user, now, country):
    """One open volunteer day for the member (nonprofits they know first, then the soonest), from their country only (M1)."""
    if not country:
        return None  # no market known: never a day of both countries (M1)
    days = feed.open_days(user, now, country)
    return days[0] if days else None


def build(user, today=None, now=None, country=None, suggest=True):
    """Everything the panel prints for `user`, from stored rows only."""
    now = now or timezone.now()
    today = today or timezone.localdate(now)
    stats = services.stats_for(user)
    return Impact(
        today=today,
        month_minutes=month_minutes(user, today),
        minutes=stats.minutes,
        days=stats.days,
        nonprofits=stats.nonprofits,
        thermometer=thermometer.build(levels.standing_for(stats.minutes)),
        journey=quests.home_card(user, today) if minors.may_use(user) else None,
        profile_views=viewcount.totals(user, today) if impactconfig.views_enabled() else None,
        reached=reached_members(user)
        if impactconfig.reach_enabled() and benefits.pool_enabled()
        else None,
        suggestion=suggested_day(user, now, country) if suggest else None,
    )
