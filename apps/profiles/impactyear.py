"""Year in volunteering (IM1): a member's verified hours in one calendar year, month by month, with the days, nonprofits and causes behind them and the level they began and ended the year at. Every figure is a sum or a count of the member's own verified rows; nothing is estimated and nothing about anyone else is read."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from django.db.models import Count, Sum

from apps.events import causes as cause_list
from apps.events.models import EventCause
from apps.hours.models import HourEntry
from apps.levels import services as levels

TOP_CAUSES = 3


@dataclass(frozen=True)
class Year:
    year: int
    months: tuple  # twelve verified-minute totals, January first
    minutes: int
    days: int
    nonprofits: int
    top_causes: (
        tuple  # (label, minutes) of the causes most hours went to, from days that carry a cause
    )
    level_start: int  # the level number on 1 January (0: no fruit yet)
    level_end: int  # the level number on 31 December, or today for the year under way
    best_month: int | None  # 1 to 12, or None when the year has no hours

    @property
    def month_rows(self):
        """(the month's first day, minutes, hours of the best month for the meter's top) for the table."""
        top = max(self.months) // 60 or 1
        return tuple(
            (date(self.year, number + 1, 1), minutes, minutes // 60, top)
            for number, minutes in enumerate(self.months)
        )

    @property
    def hours(self):
        return self.minutes // 60

    @property
    def month_hours(self):
        return tuple(minutes // 60 for minutes in self.months)

    @property
    def is_empty(self):
        return not self.minutes

    @property
    def levels_gained(self):
        return self.level_end - self.level_start


def _rows(user):
    return HourEntry.objects.filter(user=user, status="verified")


def years_with_hours(user):
    """The calendar years in which the member has a verified day, newest first."""
    dates = _rows(user).dates("worked_on", "year", order="DESC")
    return [found.year for found in dates]


def build(user, year):
    """The member's year, in a handful of queries."""
    inside = _rows(user).filter(worked_on__year=year)
    months = [0] * 12
    for month, minutes in inside.values_list("worked_on__month").annotate(n=Sum("minutes")):
        months[month - 1] = minutes
    total = inside.aggregate(n=Sum("minutes"), orgs=Count("org", distinct=True))
    days = inside.values("worked_on").distinct().count()
    before = (
        _rows(user).filter(worked_on__lt=date(year, 1, 1)).aggregate(n=Sum("minutes"))["n"] or 0
    )
    through = before + (total["n"] or 0)
    per_cause = defaultdict(int)
    entries = set(inside.filter(event__isnull=False).values_list("pk", "event_id", "minutes"))
    causes_of = defaultdict(set)
    for cause, event in EventCause.objects.filter(
        event_id__in={event for _pk, event, _m in entries}
    ).values_list("cause", "event_id"):
        causes_of[event].add(cause)
    for _pk, event, minutes in entries:
        for cause in causes_of.get(event, ()):
            per_cause[cause] += minutes
    top = sorted(per_cause.items(), key=lambda item: (-item[1], item[0]))[:TOP_CAUSES]
    best = max(range(12), key=lambda i: months[i]) + 1 if total["n"] else None
    return Year(
        year=year,
        months=tuple(months),
        minutes=total["n"] or 0,
        days=days,
        nonprofits=total["orgs"],
        top_causes=tuple((cause_list.label(slug), minutes) for slug, minutes in top),
        level_start=levels.standing_for(before).level.number,
        level_end=levels.standing_for(through).level.number,
        best_month=best,
    )
