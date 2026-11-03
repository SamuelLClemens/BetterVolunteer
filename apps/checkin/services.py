"""Check-in rules: who may check in and out and when, the position check at each end (the position is never kept), the risk flags, and what happens to the hours."""

from dataclasses import dataclass
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.events import geo
from apps.events.models import Event
from apps.hours import automatic, clock
from apps.hours.models import ACTIVE, HourEntry
from apps.hours.services import MIN_ENTRY_MINUTES, format_duration
from apps.orgs.services import RuleError

from . import readings, risk, rotating
from .models import NO_POSITION, ORDER, OUTSIDE, REPEAT, SPEED, CheckIn

EARLY = timedelta(minutes=30)  # check-in opens this long before a day starts
LATE = timedelta(hours=2)  # and a person may still check out this long after it ends
MAX_ACCURACY_M = (
    150  # a position vaguer than this (a cell tower, a stale fix) is treated as not shared
)


@dataclass(frozen=True)
class State:
    """Where one person stands with one volunteer day: soon, ready, here, lapsed, done or closed."""

    kind: str
    event: Event
    checkin: CheckIn | None = None
    reason: str = ""  # why check-in is closed or not open yet, in the reader's language

    @property
    def active(self):
        """The day's page leads with check-in or check-out (or what came of it) instead of the calendar link."""
        return self.kind in ("ready", "here", "lapsed", "done")


def _clock(event, moment):
    local = moment.astimezone(event.tz)
    return f"{date_format(local, 'TIME_FORMAT')} {local.tzname()}"


def state_for(user, event, now=None):
    """The person's check-in state for a day; only people who joined an approved, running day can use it."""
    now = now or timezone.now()
    if event.is_cancelled:
        return State("closed", event, reason=_("This volunteer day was cancelled."))
    if not event.org.is_approved or not event.signups.filter(user=user).exists():
        return State("closed", event, reason=_("Join this volunteer day before you check in."))
    mine = CheckIn.objects.filter(user=user, event=event).first()
    if mine is not None:
        if not mine.is_open:
            return State("done", event, mine, _("You already checked out of this volunteer day."))
        if now > event.ends_at + LATE:
            reason = _("The time to check out has passed. Log your hours by hand.")
            return State("lapsed", event, mine, reason)
        return State("here", event, mine, _("You are already checked in."))
    if HourEntry.objects.filter(user=user, event=event, status__in=ACTIVE).exists():
        return State("closed", event, reason=_("You already logged hours for this volunteer day."))
    if now < event.starts_at - EARLY:
        reason = _("Check-in opens at %(time)s.") % {"time": _clock(event, event.starts_at - EARLY)}
        return State("soon", event, reason=reason)
    if now > event.ends_at:
        reason = _("This volunteer day has ended. If you were there, log your hours by hand.")
        return State("closed", event, reason=reason)
    return State("ready", event)


# --- The position check ---------------------------------------------------------------------------


def measure(event, reading):
    """(inside, distance in metres, accuracy in metres) for a position; `inside` is None when none was usable.

    The coordinates are used here and nowhere else: only these three figures are kept."""
    if reading is None:
        return None, None, None
    accuracy = None if reading.accuracy is None else round(reading.accuracy)
    if accuracy is not None and accuracy > MAX_ACCURACY_M:
        return None, None, accuracy
    distance = round(geo.distance_m(event.latitude, event.longitude, reading.lat, reading.lng))
    return geo.inside(event, reading.lat, reading.lng), distance, accuracy


def _position_flags(inside):
    return [] if inside else [NO_POSITION if inside is None else OUTSIDE]


def _method(event, token):
    """How the person proved they were there: the venue's rotating code if they sent one, else their location."""
    if not token:
        return "location"
    if rotating.event_pk(token) != event.pk:
        raise RuleError(_("That code has expired. Scan the code on the screen again."))
    return "qr"


# --- Checking in and out -------------------------------------------------------------------------


def _lock(user):
    get_user_model().objects.select_for_update().get(
        pk=user.pk
    )  # one person's check-ins, one at a time


@transaction.atomic
def check_in(user, event, reading=None, token="", now=None):
    """Start a check-in. Only the first outcome is decided here: the flags raised now; hours follow at check-out."""
    now = now or timezone.now()
    _lock(user)
    state = state_for(user, event, now)
    if state.kind != "ready":
        raise RuleError(state.reason or _("You cannot check in to this volunteer day."))
    method = _method(event, token)
    inside, distance, accuracy = measure(event, reading)
    flags = _position_flags(inside)
    if risk.impossible_speed(user, event, now):
        flags.append(SPEED)
    if risk.repeated_reading(user, event, distance, accuracy):
        flags.append(REPEAT)
    return CheckIn.objects.create(
        event=event,
        user=user,
        checked_in_at=now,
        in_method=method,
        in_inside=inside,
        in_distance_m=distance,
        in_accuracy_m=accuracy,
        flags=flags,
        **readings.counts(inside, now),
    )


@transaction.atomic
def check_out(user, event, reading=None, token="", now=None, at=None):
    """Finish a check-in and settle its hours: verified by the geofence rule when nothing was flagged,
    otherwise waiting in the team's queue. `at` is the time the person left when it was recorded earlier."""
    now = now or timezone.now()
    _lock(user)
    mine = (
        CheckIn.objects.select_for_update().filter(user=user, event=event, outcome="open").first()
    )
    if mine is None:
        raise RuleError(_("You have not checked in to this volunteer day."))
    if now > event.ends_at + LATE:
        raise RuleError(_("The time to check out has passed. Log your hours by hand."))
    when = min(at, now) if at else now
    method = _method(event, token)
    inside, distance, accuracy = measure(event, reading)
    raised = _position_flags(inside)
    if risk.repeated_reading(user, event, distance, accuracy):
        raised.append(REPEAT)
    if risk.out_of_order(mine.checked_in_at, when):
        raised.append(ORDER)
    mine.flags = list(dict.fromkeys([*mine.flags, *raised]))
    mine.checked_out_at, mine.out_method, mine.out_inside = when, method, inside
    mine.out_distance_m, mine.out_accuracy_m = distance, accuracy
    readings.tally(mine, inside, when)
    _settle(mine, event)
    mine.save()
    return mine


def _no_hours(mine, note):
    mine.outcome, mine.note = "no_hours", note


def _settle(mine, event):
    """Turn a finished check-in into hours: credit the time inside the day's window, then verify or send for review."""
    start = max(mine.checked_in_at, event.starts_at)
    minutes = int((min(mine.checked_out_at, event.ends_at) - start).total_seconds() // 60)
    if ORDER in mine.flags:
        return _no_hours(
            mine,
            _(
                "The check-out is dated before the check-in, so no hours were recorded. Log your hours by hand if you were there."
            ),
        )
    if minutes < MIN_ENTRY_MINUTES:
        note = _("You were there for less than %(time)s, so no hours were recorded.")
        return _no_hours(mine, note % {"time": format_duration(MIN_ENTRY_MINUTES)})
    clean = not mine.flags and mine.in_inside is True and mine.out_inside is True
    by_code = mine.in_method == "qr"
    rule = ("qr_geofence" if by_code else "geofence") if clean else ""
    try:
        mine.entry = automatic.record(
            mine.user,
            event.org,
            event,
            start.astimezone(event.tz).date(),
            minutes,
            "qr" if by_code else "location",
            rule,
            mine.flag_labels,
            window=clock.after(start, minutes, event.timezone),
        )
    except RuleError as error:
        return _no_hours(mine, str(error))
    mine.outcome = "verified" if rule else "review"


# --- What the pages list ---------------------------------------------------------------------------


def now_for(user, now=None):
    """The state of a day the person joined that is open for check-in or check-out right now, or None."""
    now = now or timezone.now()
    days = (
        Event.objects.filter(
            signups__user=user,
            status="published",
            org__status="approved",
            starts_at__lte=now + EARLY,
            ends_at__gte=now - LATE,
        )
        .select_related("org")
        .order_by("starts_at")
    )
    states = (state_for(user, day, now) for day in days)
    return next((state for state in states if state.kind in ("ready", "here")), None)


def live_days(org, now=None):
    """The organization's days that are open for check-in or just finished, each with who is here, who left and who has not come."""
    now = now or timezone.now()
    days = org.events.filter(
        status="published", starts_at__lte=now + EARLY, ends_at__gte=now - LATE
    ).order_by("starts_at")
    board = []
    for event in days:
        rows = list(event.checkins.select_related("user", "entry"))
        board.append(
            {
                "event": event,
                "rows": rows,
                "here": sum(1 for row in rows if row.is_open),
                "left": sum(1 for row in rows if not row.is_open),
                "missing": max(0, event.signups.count() - len(rows)),
                "flagged": sum(1 for row in rows if row.flags),
            }
        )
    return board


@accounts.exporter("checkins")
def export(user):
    """Part of "Download my data": each check-in with what was kept (never a position, only the checks' results)."""
    return [
        {
            "volunteer_day": row.event.title,
            "checked_in_at": row.checked_in_at.isoformat(),
            "checked_out_at": row.checked_out_at.isoformat() if row.checked_out_at else None,
            "method_in": row.in_method,
            "method_out": row.out_method,
            "inside_at_check_in": row.in_inside,
            "inside_at_check_out": row.out_inside,
            "distance_from_venue_pin_m": [row.in_distance_m, row.out_distance_m],
            "position_readings": {
                "inside": row.readings_inside,
                "outside": row.readings_outside,
                "unusable": row.readings_none,
                "last_inside_at": row.last_inside_at.isoformat() if row.last_inside_at else None,
            },
            "flags": row.flags,
            "outcome": row.outcome,
        }
        for row in CheckIn.objects.filter(user=user).select_related("event")
    ]
