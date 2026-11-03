"""Hours a clean check-in vouches for (H4): a hand-logged entry that sits inside the time the person's own position readings put them at the venue verifies by a named rule, and a missed check-out is offered the last reading inside as its end; anything else waits for the team."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.hours import automatic, clock
from apps.hours.models import ACTIVE, HourEntry
from apps.hours.services import MIN_ENTRY_MINUTES

from . import services
from .models import CheckIn
from .policy import policy

STEP = timedelta(minutes=clock.STEP)
MINIMUM = timedelta(minutes=MIN_ENTRY_MINUTES)


def _minute(moment):
    return moment.replace(second=0, microsecond=0)


def clean(checkin):
    """Inside at check-in (and at check-out when there was one) and nothing flagged: no outside reading, no impossible trip, nothing vague."""
    return (
        checkin.in_inside is True
        and not checkin.flags
        and (checkin.is_open or checkin.out_inside is True)
    )


def lapsed(checkin, now):
    """A check-in nobody checked out of, with the time to do so over."""
    return checkin.is_open and now > checkin.event.ends_at + services.LATE


def evidence(checkin, now):
    """(begin, end): the stretch of the day's window that a clean check-in's own position puts the person at the venue, or None.

    A finished check-in vouches from the check-in to the check-out. One never checked out of vouches until the last reading inside plus the allowed margin, and only once the time to check out is over (before that the person should check out). Never beyond the day's window, as credit at check-out."""
    if not clean(checkin):
        return None
    event = checkin.event
    if checkin.is_open:
        if not lapsed(checkin, now) or checkin.last_inside_at is None:
            return None
        end = checkin.last_inside_at + policy().recover
    else:
        end = checkin.checked_out_at
    begin, end = (
        _minute(max(checkin.checked_in_at, event.starts_at)),
        _minute(min(end, event.ends_at)),
    )
    return (begin, end) if end - begin >= MINIMUM else None


def _candidates(entry):
    """The person's check-ins this entry can be about: the day it names, else the days of that nonprofit that were on during the whole entry."""
    rows = CheckIn.objects.filter(
        user_id=entry.user_id, event__org_id=entry.org_id, checked_in_at__lt=entry.ends_at
    ).select_related("event")
    if entry.event_id:
        return rows.filter(event_id=entry.event_id)
    return rows.filter(event__starts_at__lte=entry.starts_at, event__ends_at__gte=entry.ends_at)


def _close(checkin, entry):
    """A missed check-out ends with the entry that was logged for it: the team sees the check-in beside it."""
    checkin.checked_out_at, checkin.out_method, checkin.entry = entry.ends_at, "recovered", entry
    checkin.outcome = "verified" if entry.status == "verified" else "review"
    checkin.save(update_fields=["checked_out_at", "out_method", "entry", "outcome"])


@transaction.atomic
def settle(entry, now=None):
    """Right after a hand-logged entry with clock times was saved: verify it by a named rule when it sits inside a clean check-in's evidence (`checkin_window`, or `recovered_checkout` for a check-out that was missed), and close a missed check-out with it. The limits applied when it was logged. Returns the rule, or "" when the team decides."""
    now = now or timezone.now()
    if entry.source != "manual" or entry.status != "pending" or entry.corrects_id:
        return ""
    if entry.starts_at is None:
        return ""
    for checkin in _candidates(entry).select_for_update(of=("self",)):
        span = evidence(checkin, now)
        fits = span is not None and entry.starts_at >= span[0] and entry.ends_at <= span[1]
        rule = ("recovered_checkout" if checkin.is_open else "checkin_window") if fits else ""
        if rule:
            automatic.verify(entry, rule)
        same_day = checkin.event_id == entry.event_id or (rule and entry.event_id is None)
        if lapsed(checkin, now) and same_day and entry.ends_at > checkin.checked_in_at:
            _close(checkin, entry)
        if rule:
            return rule
    return ""


@dataclass(frozen=True)
class Offer:
    """What a missed check-out can be ended with: the last reading inside the venue and the times that stay within it."""

    reading: datetime  # the last position reading inside the venue
    start: str  # "09:15" on the venue's clock, for the log form
    end: str


def _grid(moment, tz, how):
    local = moment.astimezone(tz)
    base = local.replace(minute=local.minute // clock.STEP * clock.STEP, second=0, microsecond=0)
    if how == "down" or base == local:
        return base
    if how == "up":
        return base + STEP
    return base + STEP if local - base >= base + STEP - local else base


def offer(user, event, now=None):
    """For a person whose check-out was missed: the last reading inside the venue and the Start and End, in the form's quarter hours, that it vouches for; None when it vouches for less than the minimum or hours were already logged for the day."""
    now = now or timezone.now()
    mine = (
        CheckIn.objects.filter(user=user, event=event, outcome="open")
        .select_related("event")
        .first()
    )
    if mine is None or HourEntry.objects.filter(user=user, event=event, status__in=ACTIVE).exists():
        return None
    span = evidence(mine, now)
    if span is None:
        return None
    taken = HourEntry.objects.filter(
        user=user, status__in=ACTIVE, starts_at__lt=span[1], ends_at__gt=span[0]
    )
    if taken.exists():  # hours were already logged for this time, whichever way
        return None
    start = _grid(span[0], event.tz, "up")
    end = _grid(min(mine.last_inside_at, span[1]), event.tz, "nearest")
    if end > span[1]:
        end -= STEP
    if end - start < MINIMUM:
        return None
    return Offer(mine.last_inside_at, start.strftime("%H:%M"), end.strftime("%H:%M"))
