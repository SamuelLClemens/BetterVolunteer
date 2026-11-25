"""A crew's level (slice SO1): it grows from the verified hours the crew's members worked together, on the days the crew signed up for. Only verified hours count (the rule of quests), only hours on a crew day worked by a member who took a place on it, and a member who leaves keeps what they added. The thresholds are `level_hours` in data/crews.json (DRAFT)."""

from dataclasses import dataclass

from django.db.models import Exists, OuterRef, Sum

from apps.hours.models import HourEntry

from . import config
from .models import Hold


@dataclass(frozen=True)
class Standing:
    level: int  # 1 or more
    minutes: int  # shared verified minutes
    next_level: int | None  # None at the top
    minutes_to_next: int  # 0 at the top


def shared_minutes(crew):
    """Verified minutes worked on the crew's days by members who took a place on them."""
    took = Hold.objects.filter(
        kind="crew",
        state="joined",
        crew_day__crew=crew,
        event_id=OuterRef("event_id"),
        user_id=OuterRef("user_id"),
    )
    total = (
        HourEntry.objects.filter(status="verified")
        .filter(Exists(took))
        .aggregate(total=Sum("minutes"))["total"]
    )
    return total or 0


def standing(crew):
    """The crew's level, its shared hours in minutes and how far the next level is."""
    minutes = shared_minutes(crew)
    needed = [hours * 60 for hours in config.level_hours()]
    level = 1
    for number, threshold in enumerate(needed, start=1):
        if minutes >= threshold:
            level = number
    if level >= len(needed):
        return Standing(level, minutes, None, 0)
    return Standing(level, minutes, level + 1, needed[level] - minutes)
