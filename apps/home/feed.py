"""The member home feed, drawn only from records that exist today and newest first: the person's verified hours, open volunteer days from nonprofits they know, and level-ups. Repeated entries collapse: hours in a row with one nonprofit are one bubble, and so are the open days of one nonprofit."""

from dataclasses import dataclass, replace
from datetime import datetime

from django.db.models import Case, Count, IntegerField, Q, When
from django.utils import timezone

from apps.core import markets
from apps.crews import holds
from apps.events.models import Event, SignUp
from apps.hours.models import HourEntry
from apps.levels import ladder
from apps.levels.ladder import Level

FEED_SHOWN = 8
HOURS_SHOWN = (
    4  # bubbles for the latest verified hours (entries in a row with one nonprofit share a bubble)
)
LEVEL_UPS_SHOWN = 2  # the latest levels reached
DAYS_SHOWN = 3  # open volunteer days offered at most, one bubble per nonprofit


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
    entries: int = 1  # verified entries a "member" bubble adds up (a run with the same nonprofit)
    more: int = 0  # other open days of the same nonprofit that a "nonprofit" bubble stands for


def verified_entries(user):
    """(minutes, decided time, nonprofit name) of every verified entry, oldest decision first."""
    entries = HourEntry.objects.filter(user=user, status="verified")
    return list(
        entries.order_by("decided_at", "id").values_list("minutes", "decided_at", "org__name")
    )


def collapse_hours(entries):
    """One "member" bubble for each run of verified entries with the same nonprofit: the time added up, the number of entries and the latest decision."""
    bubbles = []
    for minutes, decided_at, org_name in entries:
        if bubbles and bubbles[-1].org_name == org_name:
            last = bubbles[-1]
            bubbles[-1] = replace(
                last, when=decided_at, minutes=last.minutes + minutes, entries=last.entries + 1
            )
        else:
            bubbles.append(FeedItem("member", decided_at, minutes, org_name))
    return bubbles


def collapse_days(days):
    """One "nonprofit" bubble for each nonprofit, for its first open day, with the number of its other open days."""
    bubbles = {}
    for day in days:
        if day.org_id in bubbles:
            bubbles[day.org_id] = replace(bubbles[day.org_id], more=bubbles[day.org_id].more + 1)
        else:
            bubbles[day.org_id] = FeedItem(
                "nonprofit", day.created_at, org_name=day.org.name, event=day
            )
    return list(bubbles.values())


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


def open_days(user, now, country=None):
    """Open days with room, from nonprofits the person joined or logged hours with first, then the soonest (a few more than the feed shows, so that collapsing a nonprofit's days still leaves several nonprofits).

    Nothing records where a member lives yet, so "nearby" has no meaning until a home area exists;
    days the person already joined are left out (they appear under Now and Next). With `country` (the visitor's market, M1) only that country's days are suggested; a caller with no market resolves it first (`build` does)."""
    joined = SignUp.objects.filter(user=user)
    known = Q(org_id__in=joined.values("event__org_id")) | Q(
        org_id__in=HourEntry.objects.filter(user=user).values("org_id")
    )
    days = holds.annotate_held(
        Event.objects.filter(org__status="approved", status="published", ends_at__gt=now)
        .filter(**({"country": country} if country else {}))
        .exclude(pk__in=joined.values("event_id"))
        .annotate(
            taken=Count("signups"),
            known=Case(When(known, then=1), default=0, output_field=IntegerField()),
        )
        .select_related("org")
        .order_by("-known", "starts_at", "id")
    )[: DAYS_SHOWN * 2]
    return [day for day in days if not day.is_full]


def build(user, entries=None, now=None, country=None):
    """The feed for one person: at most FEED_SHOWN bubbles, newest first, in two queries; the open days suggested are the market's (`country`)."""
    now = now or timezone.now()
    entries = verified_entries(user) if entries is None else entries
    items = collapse_hours(entries)[-HOURS_SHOWN:]
    items += level_ups(entries)[-LEVEL_UPS_SHOWN:]
    items += collapse_days(open_days(user, now, country or markets.default_market()))[:DAYS_SHOWN]
    items.sort(key=lambda item: item.when, reverse=True)
    return items[:FEED_SHOWN]
