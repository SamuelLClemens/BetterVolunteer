"""Measures that read the volunteer days of one country (docs/MASTER-PLAN.md section 13): the upcoming opportunities and the nonprofits behind them, the show-up rate of sign-ups and the share of spots filled. A day counts in the metro of its place."""

from collections import Counter, defaultdict

from django.db.models import Count, Q

from apps.events.models import Event, Role, SignUp
from apps.hours.models import HourEntry

from . import places, rules

DAY = ("city", "remote", "org__city", "org__registry_claim__official_city")


def _metro(country, row, prefix=""):
    return places.of_day(
        country,
        row[prefix + "city"],
        row[prefix + "remote"],
        row[prefix + "org__city"],
        row[prefix + "org__registry_claim__official_city"],
    )


def _ended(country, win):
    """The published days of one country that ended in the last 90 days."""
    return Event.objects.filter(
        country=country,
        status="published",
        ends_at__gte=win.recent_start,
        ends_at__lte=win.now,
    )


def opportunities(country, win):
    """Upcoming days and ongoing roles of approved nonprofits per metro: (count, distinct nonprofits)."""
    rows = (
        Event.objects.filter(
            org__status="approved", status="published", country=country, ends_at__gt=win.now
        )
        .filter(Q(ongoing=True) | Q(starts_at__lte=win.ahead))
        .order_by()
        .values("org_id", *DAY)
    )
    count, nonprofits = Counter(), defaultdict(set)
    for row in rows:
        metro = _metro(country, row)
        count[metro] += 1
        nonprofits[metro].add(row["org_id"])
    return count, {metro: len(ids) for metro, ids in nonprofits.items()}


def show_up(country, win):
    """Sign-ups for the days that ended in the last 90 days, per metro of the day: Ratio(those whose person has verified hours on that day, all sign-ups)."""
    days = _ended(country, win)
    came = set(
        HourEntry.objects.filter(status="verified", event__in=days).values_list(
            "event_id", "user_id"
        )
    )
    fields = ("event_id", "user_id") + tuple("event__" + name for name in DAY)
    pairs = defaultdict(lambda: [0, 0])
    for row in SignUp.objects.filter(event__in=days).order_by().values(*fields):
        pair = pairs[_metro(country, row, prefix="event__")]
        pair[1] += 1
        pair[0] += (row["event_id"], row["user_id"]) in came
    return {metro: rules.Ratio(*pair) for metro, pair in pairs.items()}


def spots(country, win):
    """Days that ended in the last 90 days with a set number of spots (the day's limit, else the sum of its roles' limits when every role has one), per metro: Ratio(sign-ups up to the spots, spots)."""
    days = _ended(country, win)
    role_limits = defaultdict(list)
    for row in Role.objects.filter(event__in=days).order_by().values("event_id", "spots"):
        role_limits[row["event_id"]].append(row["spots"])
    taken = dict(
        SignUp.objects.filter(event__in=days)
        .order_by()
        .values("event_id")
        .annotate(n=Count("id"))
        .values_list("event_id", "n")
    )
    pairs = defaultdict(lambda: [0, 0])
    for row in days.order_by().values("id", "capacity", *DAY):
        limits = role_limits.get(row["id"], [])
        if row["capacity"] is not None:
            total = row["capacity"]
        elif limits and None not in limits:
            total = sum(limits)
        else:
            continue
        pair = pairs[_metro(country, row)]
        pair[1] += total
        pair[0] += min(taken.get(row["id"], 0), total)
    return {metro: rules.Ratio(*pair) for metro, pair in pairs.items()}
