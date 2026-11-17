"""Integrity of quest progress (GM1, docs/MASTER-PLAN.md 8.8). The daily cap lives in days.py; this module measures the anomaly share, the verified hours that sit on a day above that cap, against a target of under 2% of hours (docs/VISION.md section 14). Read only; staff run it with `manage.py quest_integrity`. It is a different measure from the staff measures page's check-in flags (`apps/measures`), which count entries a check-in rule sent to review."""

from collections import defaultdict
from dataclasses import dataclass

from apps.hours.models import HourEntry

from . import config


@dataclass(frozen=True)
class Report:
    total_minutes: int  # verified minutes in the period
    flagged_minutes: int  # all verified minutes of the days a person went over the cap
    flagged_days: int  # person-days above the cap
    people: int  # people with at least one flagged day
    target_percent: int

    @property
    def percent(self):
        return 100 * self.flagged_minutes / self.total_minutes if self.total_minutes else 0.0

    @property
    def within_target(self):
        return self.percent < self.target_percent


def report(since):
    """The verified hours worked on or after `since` (a date): how many sit on a flagged day, one person on one date above the daily cap."""
    settings = config.settings()
    per_day = defaultdict(int)
    entries = (
        HourEntry.objects.filter(status="verified", worked_on__gte=since)
        .order_by()
        .values_list("user_id", "worked_on", "minutes")
    )
    for user_id, day, minutes in entries:
        per_day[(user_id, day)] += minutes
    flagged = {
        key: minutes for key, minutes in per_day.items() if minutes > settings.daily_cap_minutes
    }
    return Report(
        sum(per_day.values()),
        sum(flagged.values()),
        len(flagged),
        len({user_id for user_id, _day in flagged}),
        settings.anomaly_target_percent,
    )
