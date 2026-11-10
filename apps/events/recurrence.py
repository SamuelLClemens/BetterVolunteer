"""Recurring volunteer days (L8a): a nonprofit posts a day and repeats it every week or every month until a date.

Every repeat is an ordinary day, made at once. Nothing links the days afterwards (no series row, no shared field), so changing, cancelling or filling one never touches another: that is the rule this slice keeps.
"""

import calendar
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.timezone import make_aware
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.orgs.services import RuleError

from . import services

REPEATS = [
    ("none", gettext_lazy("Does not repeat")),
    ("weekly", gettext_lazy("Every week")),
    ("monthly", gettext_lazy("Every month, on the same date")),
]
MAX_SPAN_DAYS = 366  # the last repeat falls at most a year after the first day


def occurrences(first_start, first_end, tz, repeat, until):
    """[(starts, ends)] for the days of a series, the first included, each on the venue's own clock.

    A weekly day keeps its weekday and clock time all year (so it does not move when the clocks change); a monthly one keeps its date, and a month too short for it (the 31st) takes its last day. The last day starts on or before the local date `until`."""
    local = first_start.astimezone(tz).replace(tzinfo=None)
    length = (
        first_end.astimezone(tz).replace(tzinfo=None) - local
    )  # on the wall clock, not in seconds
    found, step = [], 0
    while True:
        if repeat == "weekly":
            begin = local + timedelta(weeks=step)
        else:
            index = local.month - 1 + step
            year, month = local.year + index // 12, index % 12 + 1
            day = min(local.day, calendar.monthrange(year, month)[1])
            begin = local.replace(year=year, month=month, day=day)
        if begin.date() > until:
            return found
        found.append((make_aware(begin, tz), make_aware(begin + length, tz)))
        step += 1


@transaction.atomic
def create_series(actor, data, causes, times):
    """Post every day of a series (the `times` from `occurrences`), all or none, and return the days. Each one is made by `services.create`, so every rule of posting a day applies to each."""
    open_days = actor.org.events.filter(ends_at__gt=timezone.now()).count()
    if open_days + len(times) > services.MAX_UPCOMING_PER_ORG:
        raise RuleError(
            _(
                "That would make %(total)d upcoming days, and %(most)d is the most. Choose an earlier end date, or cancel a day you no longer need."
            )
            % {"total": open_days + len(times), "most": services.MAX_UPCOMING_PER_ORG}
        )
    return [
        services.create(actor, {**data, "starts_at": starts, "ends_at": ends}, causes)
        for starts, ends in times
    ]
