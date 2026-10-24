"""The member home feed, drawn only from records that exist today and newest first: the person's verified hours, open volunteer days from nonprofits they know, and level-ups."""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Case, Count, IntegerField, Q, When
from django.utils import timezone

from apps.events.models import Event, SignUp
from apps.hours.models import HourEntry
from apps.levels import ladder
from apps.levels.ladder import Level

FEED_SHOWN = 8
HOURS_SHOWN = 4  # the latest verified entries
LEVEL_UPS_SHOWN = 2  # the latest levels reached
DAYS_SHOWN = 3  # open volunteer days offered at most


@dataclass(frozen=True)
class FeedItem:
    """One speech bubble. `kind` is "member" (the person's own verified hours, blue), "nonprofit"
    (an open volunteer day, purple) or "levelup" (a level reached, celebratory)."""

    kind: str
    when: datetime  # when it happened or was posted: the feed runs newest first
    minutes: int = 0
    org_name: str = ""
    event: Event | None = None
    level: Level | None = None


def verified_entries(user):
    """(minutes, decided time, nonprofit name) of every verified entry, oldest decision first."""
    entries = HourEntry.objects.filter(user=user, status="verified")
    return list(
        entries.order_by("decided_at", "id").values_list("minutes", "decided_at", "org__name")
    )


def level_ups(entries):
    """The moments the running total of verified minutes reached a new level, oldest first.

    One entry that lifts the person over two levels is one level-up, to the higher level."""
    total, reached, found = 0, 0, []
    for minutes, decided_at, _org in entries:
        total += minutes
        level = ladder.level_for(total)
        if level.number > reached:
            reached = level.number
            found.append(FeedItem("levelup", decided_at, level=level))
    return found


def open_days(user, now):
    """Open days with room, from nonprofits the person joined or logged hours with first, then the soonest.

    Nothing records where a member lives yet, so "nearby" has no meaning until a home area exists;
    days the person already joined are left out (they appear under Now and Next)."""
    joined = SignUp.objects.filter(user=user)
    known = Q(org_id__in=joined.values("event__org_id")) | Q(
        org_id__in=HourEntry.objects.filter(user=user).values("org_id")
    )
    days = (
        Event.objects.filter(org__status="approved", status="published", ends_at__gt=now)
        .exclude(pk__in=joined.values("event_id"))
        .annotate(
            taken=Count("signups"),
            known=Case(When(known, then=1), default=0, output_field=IntegerField()),
        )
        .select_related("org")
        .order_by("-known", "starts_at", "id")[: DAYS_SHOWN * 2]
    )
    return [day for day in days if not day.is_full][:DAYS_SHOWN]


def build(user, entries=None, now=None):
    """The feed for one person: at most FEED_SHOWN bubbles, newest first, in two queries."""
    now = now or timezone.now()
    entries = verified_entries(user) if entries is None else entries
    items = [
        FeedItem("member", decided_at, minutes, org_name)
        for minutes, decided_at, org_name in entries[-HOURS_SHOWN:]
    ]
    items += level_ups(entries)[-LEVEL_UPS_SHOWN:]
    items += [
        FeedItem("nonprofit", day.created_at, org_name=day.org.name, event=day)
        for day in open_days(user, now)
    ]
    items.sort(key=lambda item: item.when, reverse=True)
    return items[:FEED_SHOWN]
