"""What a business's team's verified hours add up to (slice BZ2; items 90 and 175), before any floor: the colleagues on the team, the ones whose hours count, their verified hours at nonprofits of the business's own country, the nonprofits, the people at team days, the paid volunteer time used, the challenges and the grant pledged. Only verified hours worked from the day a colleague ticked "Count my verified hours" are read, and nothing is stored: `report.py` applies the floor of 10 people to what is returned here."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from apps.hours.models import HourEntry

from . import config
from .models import Challenge, Employee, Grant, Policy, TeamDay

GOALS_SHOWN = 6  # challenges listed: the running ones and those that ended in the last 90 days
MINOR_UNITS = 100  # a grant's amounts are stored in cents or agorot


@dataclass(frozen=True)
class Goal:
    name: str
    goal_hours: int
    starts_on: date
    ends_on: date
    people: int
    minutes: int


@dataclass(frozen=True)
class Numbers:
    since: date
    until: date
    days: int
    joined: int = 0  # colleagues on the team
    counting: int = 0  # of them, the ones whose hours count
    people: int = 0  # colleagues with a counted verified hour in the window
    minutes: int = 0
    nonprofits: int = 0
    team_day_people: int = 0  # colleagues with a counted hour at the day of an accepted team day
    vto_hours: int = 0  # the paid hours a year the business states (0: none stated)
    vto_minutes: int = (
        0  # counted minutes this calendar year, each colleague's capped at that allowance
    )
    pledged: Decimal = Decimal(0)  # the grant these hours add up to, in the grant's currency
    currency: str = ""
    goals: tuple = ()


def counted(business, first, last):
    """The verified hours that count for the business's team from `first` to `last`: entries of colleagues who ticked, at nonprofits of the business's country, from the day each ticked."""
    return HourEntry.objects.filter(
        status="verified",
        user__company_team__business=business,
        user__company_team__counting_since__isnull=False,
        worked_on__gte=F("user__company_team__counting_since"),
        org__country=business.country,
    ).filter(worked_on__gte=first, worked_on__lte=last)


def _sum(rows):
    found = rows.order_by().aggregate(
        minutes=Sum("minutes"),
        people=Count("user", distinct=True),
        nonprofits=Count("org", distinct=True),
    )
    return found["minutes"] or 0, found["people"], found["nonprofits"]


def _vto(business, today):
    policy = Policy.objects.filter(business=business).first()
    if policy is None or not policy.vto_hours:
        return 0, 0
    cap = policy.vto_hours * 60
    year = counted(business, date(today.year, 1, 1), today)
    each = year.order_by().values("user").annotate(total=Sum("minutes"))
    return policy.vto_hours, sum(min(row["total"], cap) for row in each)


def goals(business, today):
    """The challenges listed for the business with their counted hours so far."""
    rows = Challenge.objects.filter(
        business=business, ends_on__gte=today - timedelta(days=90)
    ).order_by("ends_on", "id")[:GOALS_SHOWN]
    goals = []
    for row in rows:
        minutes, people = 0, 0
        if row.starts_on <= today:
            minutes, people, _orgs = _sum(counted(business, row.starts_on, min(row.ends_on, today)))
        goals.append(Goal(row.name, row.goal_hours, row.starts_on, row.ends_on, people, minutes))
    return tuple(goals)


def _pledged(business, first, today):
    """The grant the counted hours add up to over the window, each stretch at the rate it was worked under."""
    total, currency = Decimal(0), ""
    grants = Grant.objects.filter(business=business, started_on__lte=today).filter(
        Q(ended_on__isnull=True) | Q(ended_on__gte=first)
    )
    for grant in grants:
        low, high = max(first, grant.started_on), min(today, grant.ended_on or today)
        minutes, _people, _orgs = _sum(counted(business, low, high))
        total += Decimal(grant.per_hour) * minutes / 60 / MINOR_UNITS
        currency = grant.currency
    return total, currency


def collect(business, now=None):
    """The team's numbers over the last `window_days` days (nothing under any floor yet)."""
    current = config.settings()
    today = timezone.localdate(now)
    first = today - timedelta(days=current.window_days - 1)
    team = Employee.objects.filter(business=business).aggregate(
        joined=Count("pk"), counting=Count("pk", filter=Q(counting_since__isnull=False))
    )
    minutes, people, nonprofits = _sum(counted(business, first, today))
    at_days = TeamDay.objects.filter(business=business, state="accepted").values("event_id")
    _m, day_people, _o = _sum(counted(business, first, today).filter(event_id__in=at_days))
    vto_hours, vto_minutes = _vto(business, today)
    pledged, currency = (
        _pledged(business, first, today) if current.grants_enabled else (Decimal(0), "")
    )
    return Numbers(
        since=first,
        until=today,
        days=current.window_days,
        joined=team["joined"],
        counting=team["counting"],
        people=people,
        minutes=minutes,
        nonprofits=nonprofits,
        team_day_people=day_people,
        vto_hours=vto_hours,
        vto_minutes=vto_minutes,
        pledged=pledged,
        currency=currency,
        goals=goals(business, today),
    )


def headline(business, now=None):
    """Only what the public section needs: the counted hours, the people behind them and the nonprofits, over the window."""
    current = config.settings()
    today = timezone.localdate(now)
    first = today - timedelta(days=current.window_days - 1)
    minutes, people, nonprofits = _sum(counted(business, first, today))
    return Numbers(
        since=first,
        until=today,
        days=current.window_days,
        people=people,
        minutes=minutes,
        nonprofits=nonprofits,
    )
