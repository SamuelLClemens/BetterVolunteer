"""Measures that read the verified hours of one country (docs/MASTER-PLAN.md section 13): the north star, the second verified day of first-timers and, from the same entries, the pilot measures on automatic verification, verification time and fraud flags. Each figure is counted by metro inside the country."""

from collections import Counter, defaultdict
from datetime import timedelta
from statistics import median

from django.db.models import Min

from apps.hours.models import HourAudit, HourEntry

from . import places, rules, windows

PLACE = (
    "event_id",
    "event__city",
    "event__remote",
    "org__city",
    "org__registry_claim__official_city",
)  # the fields places.of_entry reads, for a values() query


def _verified(country, **filters):
    return HourEntry.objects.filter(status="verified", org__country=country, **filters).order_by()


def _metro(country, row):
    return places.of_entry(
        country,
        row["event_id"],
        row["event__city"],
        row["event__remote"],
        row["org__city"],
        row["org__registry_claim__official_city"],
    )


def north_star(country, win):
    """Verified minutes per metro in the last full calendar month."""
    minutes = Counter()
    rows = _verified(country, worked_on__gte=win.month_start, worked_on__lt=win.month_end)
    for row in rows.values("minutes", *PLACE):
        minutes[_metro(country, row)] += row["minutes"]
    return minutes


def auto_share(country, win):
    """Verified entries of the last 90 days per metro: Ratio(those a check-in rule verified, all verified)."""
    pairs = defaultdict(lambda: [0, 0])
    for row in _verified(country, worked_on__gte=win.recent).values("auto_rule", *PLACE):
        pair = pairs[_metro(country, row)]
        pair[1] += 1
        pair[0] += bool(row["auto_rule"])
    return {metro: rules.Ratio(*pair) for metro, pair in pairs.items()}


def verify_time(country, win):
    """Verified entries of the last 90 days per metro: the median hours from submission to decision."""
    spans = defaultdict(list)
    rows = _verified(country, worked_on__gte=win.recent, decided_at__isnull=False)
    for row in rows.values("created_at", "decided_at", *PLACE):
        hours = (row["decided_at"] - row["created_at"]).total_seconds() / 3600
        spans[_metro(country, row)].append(hours)
    return {
        metro: rules.Median(median(values) if values else None, len(values))
        for metro, values in spans.items()
    }


def fraud_share(country, win):
    """Entries of the last 90 days per metro, any status: Ratio(those a check-in rule flagged for review, all)."""
    flagged = set(
        HourAudit.objects.filter(
            action="flagged",
            entry__org__country=country,
            entry__worked_on__gte=win.recent,
        ).values_list("entry_id", flat=True)
    )
    pairs = defaultdict(lambda: [0, 0])
    entries = HourEntry.objects.filter(org__country=country, worked_on__gte=win.recent)
    for row in entries.order_by().values("id", *PLACE):
        pair = pairs[_metro(country, row)]
        pair[1] += 1
        pair[0] += row["id"] in flagged
    return {metro: rules.Ratio(*pair) for metro, pair in pairs.items()}


def second_day(country, win):
    """First-timers per metro of their first verified day (that day fell 60 to 150 days ago): Ratio(those with a second verified day within 60 days of it, all first-timers)."""
    firsts = {
        row["user_id"]: row["first"]
        for row in _verified(country)
        .values("user_id")
        .annotate(first=Min("worked_on"))
        .filter(first__gte=win.cohort_first, first__lte=win.cohort_last)
    }
    if not firsts:
        return {}
    last_day = max(firsts.values()) + timedelta(days=windows.FIRST_DAY_WINDOW)
    rows = _verified(
        country,
        user_id__in=list(firsts),
        worked_on__gte=min(firsts.values()),
        worked_on__lte=last_day,
    ).order_by("id")
    metro_of, repeated = {}, set()
    for row in rows.values("user_id", "worked_on", *PLACE):
        user, day, first = row["user_id"], row["worked_on"], firsts[row["user_id"]]
        if day == first:
            metro = _metro(country, row)
            if metro and user not in metro_of:
                metro_of[user] = metro
        elif first < day <= first + timedelta(days=windows.FIRST_DAY_WINDOW):
            repeated.add(user)
    pairs = defaultdict(lambda: [0, 0])
    for user, metro in metro_of.items():
        pairs[metro][1] += 1
        pairs[metro][0] += user in repeated
    return {metro: rules.Ratio(*pair) for metro, pair in pairs.items()}
