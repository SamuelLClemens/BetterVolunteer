"""Hours rules: who may log and decide, the integrity limits, the totals, and the audit trail that records every step."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.events.models import Event
from apps.orgs.models import Organization
from apps.orgs.services import RuleError

from . import clock
from .models import ACTIVE, MAX_ENTRY_MINUTES, HourAudit, HourEntry

DECIDERS = (
    "owner",
    "admin",
    "coordinator",
)  # staff see their organization's hours but do not decide them
MIN_ENTRY_MINUTES = 15
MAX_DAY_MINUTES = 16 * 60  # all of one person's active entries on one date, across organizations
MAX_BACKDATE_DAYS = 60  # hours older than this cannot be logged: nobody can check them any more
OVERDUE_DAYS = 7  # a waiting entry this old is listed first and marked overdue
MAX_PENDING_PER_ORG = 10  # a brake on spam: waiting entries one person may have with one nonprofit
MAX_PENDING = 30  # and in all
QUEUE_SHOWN = 200
DECIDED_SHOWN = 30


def format_duration(minutes):
    """A length of time as words, for example 2 h 30 min (translated); used for totals and entries."""
    hours, rest = divmod(minutes, 60)
    if not rest:
        return _("%(hours)d h") % {"hours": hours}
    if not hours:
        return _("%(minutes)d min") % {"minutes": rest}
    return _("%(hours)d h %(minutes)d min") % {"hours": hours, "minutes": rest}


# --- Who may do what -----------------------------------------------------------------------------


def takes_hours(org):
    """Only approved nonprofits receive and verify hours; a business has no such pages."""
    return org.kind == "nonprofit" and org.is_approved


def may_decide(role):
    return role in DECIDERS


def open_orgs():
    """The nonprofits a volunteer may log hours with."""
    return Organization.objects.filter(kind="nonprofit", status="approved")


# --- Checks shared by the form and the rules -----------------------------------------------------


def check_date(worked_on, today=None):
    """Not in the future (a day of slack covers people ahead of UTC) and not too long ago, counted from `today` (a note's own day when it is sent later, H1)."""
    today = today or timezone.now().date()
    if worked_on > today + timedelta(days=1):
        raise RuleError(_("Hours can only be logged for days that have started."))
    if worked_on < today - timedelta(days=MAX_BACKDATE_DAYS):
        raise RuleError(
            _("Hours older than %(days)d days cannot be logged. Ask the organization to help.")
            % {"days": MAX_BACKDATE_DAYS}
        )


def check_minutes(minutes):
    if minutes < MIN_ENTRY_MINUTES:
        raise RuleError(_("Log at least %(time)s.") % {"time": format_duration(MIN_ENTRY_MINUTES)})
    if minutes > MAX_ENTRY_MINUTES:
        raise RuleError(
            _("One entry can be at most %(time)s. Log long days as separate entries.")
            % {"time": format_duration(MAX_ENTRY_MINUTES)}
        )


def _check_event(user, org, event, worked_on, minutes):
    """Hours on a volunteer day need a sign-up, a day that happened, and no more time than the day lasted."""
    if event.org_id != org.pk or not event.signups.filter(user=user).exists():
        raise RuleError(_("You can only log hours for a volunteer day you joined."))
    if event.is_cancelled or event.starts_at > timezone.now():
        raise RuleError(_("Hours can only be logged for a volunteer day that took place."))
    if not event.local_start.date() <= worked_on <= event.local_end.date():
        raise RuleError(_("The date is not the date of that volunteer day."))
    length = (event.ends_at - event.starts_at).total_seconds() // 60
    if minutes > length:
        raise RuleError(
            _("That volunteer day lasted %(time)s, so you cannot log more than that for it.")
            % {"time": format_duration(int(length))}
        )


# --- Logging, withdrawing and deciding -----------------------------------------------------------


def _audit(entry, actor, action, note=""):
    HourAudit.objects.create(entry=entry, actor=actor, action=action, note=note)


def check_new(user, org, worked_on, minutes, event=None, noted_on=None, window=None):
    """Every limit on new hours, as a RuleError the person can read; `noted_on` is the day a note was written, from which its 60 days run (H1); a `window` (H2, `clock.Window`) must be the one the date and minutes describe and clashes with no timed hours. Writes nothing, so a waiting note can be asked."""
    if not takes_hours(org):
        raise RuleError(_("This organization is not taking hours yet."))
    check_date(worked_on, noted_on)
    check_minutes(minutes)
    if window is not None:
        clock.check_window(user, window, worked_on, minutes)
    mine = HourEntry.objects.filter(user=user, status__in=ACTIVE)
    if event is not None:
        _check_event(user, org, event, worked_on, minutes)
        if mine.filter(event=event).exists():
            raise RuleError(_("You already logged hours for that volunteer day."))
    same = mine.filter(org=org, worked_on=worked_on, minutes=minutes)
    if window is not None:
        same = same.filter(
            starts_at__isnull=True
        )  # timed hours are told apart by the overlap check
    if same.exists():
        raise RuleError(_("You already logged exactly these hours."))
    on_day = mine.filter(worked_on=worked_on).aggregate(total=Sum("minutes"))["total"] or 0
    if on_day + minutes > MAX_DAY_MINUTES:
        raise RuleError(
            _("A day has room for at most %(time)s of volunteering, and you have logged %(done)s.")
            % {"time": format_duration(MAX_DAY_MINUTES), "done": format_duration(on_day)}
        )
    waiting = mine.filter(status="pending")
    if waiting.count() >= MAX_PENDING or waiting.filter(org=org).count() >= MAX_PENDING_PER_ORG:
        raise RuleError(
            _("Too many of your hours are waiting. Please wait for them to be decided.")
        )


@transaction.atomic
def log(user, org, worked_on, minutes, description="", event=None, noted_on=None, window=None):
    """Record hours a volunteer says they gave; they wait for a team member of the organization. `noted_on` marks hours that began as a note at a register entry (H1); `window` keeps the Start and End they were told with (H2)."""
    # one person's entries, one at a time
    get_user_model().objects.select_for_update().get(pk=user.pk)
    check_new(user, org, worked_on, minutes, event, noted_on, window)
    entry = HourEntry.objects.create(
        user=user,
        org=org,
        event=event,
        worked_on=worked_on,
        minutes=minutes,
        description=description.strip()[:200],
        noted_on=noted_on,
        **(window._asdict() if window else {}),
    )
    _audit(entry, user, "submitted", _("Noted before the nonprofit joined.") if noted_on else "")
    return entry


@transaction.atomic
def withdraw(user, entry):
    """Take back hours that no one has decided yet."""
    entry = HourEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.user_id != user.pk:
        raise RuleError(_("These are not your hours."))
    if entry.status != "pending":
        raise RuleError(_("Only hours that are still waiting can be withdrawn."))
    entry.status = "withdrawn"
    entry.save(update_fields=["status"])
    _audit(entry, user, "withdrawn")


@transaction.atomic
def decide(actor, entry, verdict, note=""):
    """Verify or decline waiting hours. `actor` is the person's membership in the entry's organization.

    Nobody decides their own hours, and every decision names the person who made it."""
    entry = HourEntry.objects.select_for_update(of=("self",)).select_related("org").get(pk=entry.pk)
    if entry.org_id != actor.org_id:
        raise RuleError(_("These hours belong to another organization."))
    if not may_decide(actor.role):
        raise RuleError(_("Only owners, admins and coordinators can verify hours."))
    if not takes_hours(entry.org):
        raise RuleError(_("This organization is not taking hours yet."))
    if entry.user_id == actor.user_id:
        raise RuleError(_("You cannot decide your own hours. Another person on the team must."))
    if entry.status != "pending":
        raise RuleError(_("These hours were already decided."))
    note = note.strip()[:300]
    if verdict == "declined" and not note:
        raise RuleError(_("Say why you are declining, so the volunteer knows what to fix."))
    entry.status, entry.decided_by, entry.decided_at = verdict, actor.user, timezone.now()
    entry.decision_note = note if verdict == "declined" else ""
    entry.save(update_fields=["status", "decided_by", "decided_at", "decision_note"])
    _audit(entry, actor.user, verdict, entry.decision_note)
    return entry


# --- What each page lists ------------------------------------------------------------------------


def of_user(user):
    return HourEntry.objects.filter(user=user).select_related(
        "org", "event", "decided_by", "checkin"
    )


def days_to_log(user):
    """Days this person joined that took place within the backdating window and have no hours yet."""
    now = timezone.now()
    logged = HourEntry.objects.filter(user=user, event__isnull=False, status__in=ACTIVE)
    return (
        Event.objects.filter(
            signups__user=user,
            starts_at__lte=now,
            ends_at__gte=now - timedelta(days=MAX_BACKDATE_DAYS),
            org__status="approved",
        )
        .exclude(status="cancelled")
        .exclude(pk__in=logged.values("event_id"))
        .select_related("org")
        .order_by("-starts_at")[:10]
    )


def totals_for_user(user, since=None):
    """Verified and waiting minutes for a person: only verified hours count toward totals.

    With `since` (a date) the same read also returns `recent`: the verified minutes worked on or after it (the Active window, G2)."""
    recent = {"recent": Sum("minutes", filter=Q(status="verified", worked_on__gte=since))}
    return HourEntry.objects.filter(user=user).aggregate(
        verified=Sum("minutes", filter=Q(status="verified")),
        pending=Sum("minutes", filter=Q(status="pending")),
        organizations=Count("org", filter=Q(status="verified"), distinct=True),
        **(recent if since else {}),
    )


def totals_for_org(org):
    """Verified minutes and volunteers, and how many entries wait (and how many of those are overdue)."""
    cutoff = timezone.now() - timedelta(days=OVERDUE_DAYS)
    return HourEntry.objects.filter(org=org).aggregate(
        verified=Sum("minutes", filter=Q(status="verified")),
        volunteers=Count("user", filter=Q(status="verified"), distinct=True),
        waiting=Count("id", filter=Q(status="pending")),
        overdue=Count("id", filter=Q(status="pending", created_at__lte=cutoff)),
    )


def queue(org):
    """(overdue, waiting) entries for this organization, oldest first."""
    cutoff = timezone.now() - timedelta(days=OVERDUE_DAYS)
    pending = list(
        org.hour_entries.filter(status="pending")
        .select_related("user", "event", "checkin")
        .order_by("created_at", "id")[:QUEUE_SHOWN]
    )
    return [e for e in pending if e.created_at <= cutoff], [
        e for e in pending if e.created_at > cutoff
    ]


def recently_decided(org):
    return (
        org.hour_entries.filter(status__in=["verified", "declined"])
        .select_related("user", "decided_by", "checkin")
        .order_by("-decided_at", "-id")[:DECIDED_SHOWN]
    )


# --- Accounts ------------------------------------------------------------------------------------


@accounts.exporter("hours")
def export(user):
    """Part of "Download my data": every entry with what happened to it."""
    return [
        {
            "organization": entry.org.name,
            "date": entry.worked_on.isoformat(),
            "minutes": entry.minutes,
            "description": entry.description,
            "status": entry.status,
            "noted_on": entry.noted_on.isoformat() if entry.noted_on else None,
            "starts_at": entry.starts_at.isoformat() if entry.starts_at else None,
            "ends_at": entry.ends_at.isoformat() if entry.ends_at else None,
            "tz": entry.tz,
            "decided_at": entry.decided_at.isoformat() if entry.decided_at else None,
            "decision_note": entry.decision_note,
            "trail": [
                {"action": step.action, "at": step.created_at.isoformat()}
                for step in entry.trail.all()
            ],
        }
        for entry in HourEntry.objects.filter(user=user)
        .select_related("org")
        .prefetch_related("trail")
    ]
