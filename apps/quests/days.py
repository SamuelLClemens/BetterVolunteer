"""A member's verified days, the one place quests, stamps, the rhythm and the level-up moment read hours from. Only rows with status "verified" are read, so waiting, declined, withdrawn and corrected hours (and hours noted at an unclaimed page, which live in another table) can never move anything. One person's minutes on one date are capped (integrity, daily_cap_minutes), and a day carries the causes of the volunteer days it was spent on; hours logged by hand carry no cause, so they earn no stamp."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from django.db.models.functions import Coalesce

from apps.events.models import EventCause
from apps.hours.models import HourEntry

from . import config


@dataclass(frozen=True)
class Day:
    on: date
    minutes: int  # verified minutes of this date, at most the daily cap
    raw_minutes: int  # the same before the cap
    by_cause: dict = field(
        default_factory=dict
    )  # cause slug -> verified minutes of this date on volunteer days of that cause, before the cap

    @property
    def causes(self):
        return frozenset(self.by_cause)

    def minutes_for(self, cause=""):
        """The minutes that count for one quest: the day's, or only those on days of one cause; never above the daily cap."""
        total = self.by_cause.get(cause, 0) if cause else self.raw_minutes
        return min(total, config.settings().daily_cap_minutes)


def rows(user):
    """(worked_on, minutes, event_id, when) of each verified entry, oldest decision first, in one query. `when` is the decision time, else the time the entry was made."""
    return list(
        HourEntry.objects.filter(user=user, status="verified")
        .annotate(when=Coalesce("decided_at", "created_at"))
        .order_by("when", "id")
        .values_list("worked_on", "minutes", "event_id", "when")
    )


def verified_days(entries, with_causes=False):
    """The days of those rows in date order; with `with_causes` each day knows the causes it was spent on (one more query)."""
    causes = defaultdict(set)
    if with_causes:
        events = {event for _day, _minutes, event, _when in entries if event}
        if events:
            found = EventCause.objects.filter(event__in=events).values_list("event_id", "cause")
            for event, cause in found:
                causes[event].add(cause)
    per_day = defaultdict(lambda: [0, defaultdict(int)])
    for day, minutes, event, _when in entries:
        slot = per_day[day]
        slot[0] += minutes
        for cause in causes.get(event, ()):
            slot[1][cause] += minutes
    cap = config.settings().daily_cap_minutes
    return tuple(
        Day(day, min(raw, cap), raw, dict(per_cause))
        for day, (raw, per_cause) in sorted(per_day.items())
    )
