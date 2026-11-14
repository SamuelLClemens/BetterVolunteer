"""The reminder the day before (L8b): every person signed up for a day that starts tomorrow, on the venue's own clock, gets one notice. A job that runs twice, or late, tells each person once."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.notify import services as notices
from apps.notify.kinds import DAY_REMINDER

from .messaging import facts_of
from .models import Event

LOOKAHEAD = timedelta(hours=50)  # wider than a day, so every time zone's "tomorrow" is inside it


def due(now, ahead=1):
    """Open days of approved nonprofits that have not started and whose date on their own clock is `ahead` days after today's there (1: tomorrow; NP2's confirmation asks for 2)."""
    days = Event.objects.select_related("org").filter(
        status="published",
        org__status="approved",
        starts_at__gt=now,
        starts_at__lte=now + LOOKAHEAD + timedelta(days=ahead - 1),
    )
    return [
        day
        for day in days
        if day.starts_at.astimezone(ZoneInfo(day.timezone)).date()
        == now.astimezone(ZoneInfo(day.timezone)).date() + timedelta(days=ahead)
    ]


def remind(now=None):
    """Make the notices. Returns (days, notices made)."""
    now = now or timezone.now()
    days, made = 0, 0
    for day in due(now):
        days += 1
        facts = facts_of(day)
        for user_id in day.signups.values_list("user_id", flat=True):
            if notices.send(user_id, DAY_REMINDER, key=f"r{day.pk}", **facts):
                made += 1
    return days, made
