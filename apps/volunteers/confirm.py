"""The confirmation two days before a day (NP2, the no-show tools of docs/MASTER-PLAN.md 7.3): everyone signed up for a day that starts that far ahead, on the venue's own clock, is asked once whether they still come, with one tap to say they cannot. A job that runs twice, or late, asks each person once."""

from django.utils import timezone

from apps.events import reminders
from apps.events.messaging import facts_of
from apps.notify import services as notices

from . import config
from .kinds import DAY_CONFIRM


def send(now=None):
    """Make the notices. Returns (days, notices made)."""
    now = now or timezone.now()
    days, made = 0, 0
    for day in reminders.due(now, config.settings().confirm_days_ahead):
        days += 1
        for user_id in day.signups.values_list("user_id", flat=True):
            facts = {**facts_of(day), "user": user_id}
            if notices.send(user_id, DAY_CONFIRM, key=f"c{day.pk}", **facts):
                made += 1
    return days, made
