"""Community goals (slice GM2): one thermometer for each launch metro of a country, of the verified volunteer hours worked in the calendar month (by the date the hours were worked on, so it starts again at zero on the 1st with no job and no stored total). Only verified hours at approved nonprofits of the metro count; one person's minutes of one date in one metro are capped like every quest (`config.daily_cap_minutes`). A total is shown only from 10 hours and 10 volunteers (`rules.FLOOR`), otherwise it stays hidden and the bar stays empty, so neither a number nor a bar width gives away a smaller group. Nothing here is stored, and no person is named or ranked."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from django.db.models import Sum

from apps.hours.models import HourEntry
from apps.measures.rules import FLOOR
from apps.orgs import metros
from apps.orgs.models import Organization

from . import config, goalsconfig


def month_start(day):
    return day.replace(day=1)


def next_month(first):
    return date(first.year + (first.month == 12), first.month % 12 + 1, 1)


def previous_month(first):
    return date(first.year - (first.month == 1), (first.month - 2) % 12 + 1, 1)


@dataclass(frozen=True)
class Thermometer:
    """One metro's month. `hours` and `last_hours` are None while hidden (under the floor)."""

    metro: metros.Metro
    month: date  # the first day of the month shown
    goal_hours: int
    hours: int | None
    last_hours: (
        int | None
    )  # the month before, once it ended (the thermometer starts again, this stays)
    percent: int  # of the goal, 0 while hidden, at most 100

    @property
    def resets_on(self):
        return next_month(self.month)

    @property
    def reached(self):
        return self.hours is not None and self.hours >= self.goal_hours


def _shown(minutes, people):
    """Whole hours when the group is big enough to show, else None."""
    hours = minutes // 60
    return hours if hours >= FLOOR and people >= FLOOR else None


def _org_metros(country):
    """{organization id: metro id} for the approved nonprofits of the country that sit in a metro."""
    found = {}
    rows = Organization.objects.filter(country=country, kind="nonprofit", status="approved")
    for org_id, city in rows.values_list("id", "city"):
        metro_id = metros.metro_id_of(country, city)
        if metro_id:
            found[org_id] = metro_id
    return found


def counted(country, first, until):
    """{(metro id, first day of month): [minutes, people]} of the verified hours worked from `first` up to (not including) `until`: one person's minutes of one date in one metro are capped, then added."""
    placed = _org_metros(country)
    if not placed:
        return {}
    rows = (
        HourEntry.objects.filter(
            status="verified", org__in=list(placed), worked_on__gte=first, worked_on__lt=until
        )
        .order_by()
        .values("org_id", "user_id", "worked_on")
        .annotate(total=Sum("minutes"))
    )
    per_day = defaultdict(int)
    for row in rows:
        per_day[(placed[row["org_id"]], row["user_id"], row["worked_on"])] += row["total"]
    cap = config.settings().daily_cap_minutes
    totals = defaultdict(lambda: [0, set()])
    for (metro_id, user_id, worked_on), minutes in per_day.items():
        slot = totals[(metro_id, month_start(worked_on))]
        slot[0] += min(minutes, cap)
        slot[1].add(user_id)
    return {key: [minutes, len(people)] for key, (minutes, people) in totals.items()}


def build(country, today, sponsored=()):
    """The thermometers of `country` for the month of `today`: each metro that shows a total this month or last, and each in `sponsored` (a sponsor is named even while its total is hidden). Metros keep the order of data/metros.json."""
    first = month_start(today)
    last = previous_month(first)
    totals = counted(country, last, next_month(first))
    shown = []
    for metro in metros.for_country(country):
        now = totals.get((metro.id, first), [0, 0])
        before = totals.get((metro.id, last), [0, 0])
        hours, last_hours = _shown(*now), _shown(*before)
        if hours is None and last_hours is None and metro.id not in sponsored:
            continue
        goal = goalsconfig.goal_hours(metro.id)
        percent = 0 if hours is None else min(100, hours * 100 // goal)
        shown.append(Thermometer(metro, first, goal, hours, last_hours, percent))
    return shown
