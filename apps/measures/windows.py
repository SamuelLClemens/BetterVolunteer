"""The dates every measure counts over, read once from the clock: the last full calendar month, the last 90 days, the days ahead and the first-timers' window. One reading serves the whole page, so every figure refers to the same moment."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from django.utils import timezone

from apps.core import launch
from apps.levels import services as levels

RECENT_DAYS = 90  # the look-back of the show-up, spots, verification, fraud and repeat measures
FIRST_DAY_WINDOW = 60  # a second verified day counts when it falls this many days after the first


@dataclass(frozen=True)
class Windows:
    today: date
    now: datetime
    month_start: date  # the first day of the last full calendar month
    month_end: date  # the first day of this month: the end of that month, exclusive
    recent: date  # 90 days back, by the day worked
    recent_start: datetime  # 90 days back, by the moment a day ended or a card was scanned
    ahead: datetime  # the end of the metro window (the days that start before it count)
    ahead_days: int
    active_since: date  # the first day that counts toward Active: 365 days back
    cohort_first: date  # first-timers: a first verified day from 150 days back...
    cohort_last: date  # ...to 60 days back, so that the 60 days after it have ended


def current():
    now = timezone.now()
    today = timezone.localdate(now)
    this_month = today.replace(day=1)
    ahead_days = launch.numbers().metro_window_days
    return Windows(
        today=today,
        now=now,
        month_start=(this_month - timedelta(days=1)).replace(day=1),
        month_end=this_month,
        recent=today - timedelta(days=RECENT_DAYS),
        recent_start=now - timedelta(days=RECENT_DAYS),
        ahead=now + timedelta(days=ahead_days),
        ahead_days=ahead_days,
        active_since=levels.window_start(today),
        cohort_first=today - timedelta(days=RECENT_DAYS + FIRST_DAY_WINDOW),
        cohort_last=today - timedelta(days=FIRST_DAY_WINDOW),
    )


def at_midnight(day):
    """The first moment of a day in UTC, for a filter on a stored moment."""
    return datetime.combine(day, time.min, tzinfo=UTC)
