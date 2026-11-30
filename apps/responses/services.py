"""The rules of response accountability (slice N1): a request opens when someone signs up or asks for a role, closes when the team answers (approve, decline, message the day, or mark it seen) and is withdrawn when the person leaves first. The median reads only real timestamps."""

from collections import namedtuple
from datetime import timedelta
from statistics import median as _median

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from apps.orgs.services import RuleError

from . import config
from .models import Intake

ANSWERERS = ("owner", "admin", "coordinator")  # who may mark a request seen
Measure = namedtuple(
    "Measure", "count seconds"
)  # answers in the window, their median (None when none)


def may_answer(role):
    return role in ANSWERERS


def opened(user, event, kind, now=None):
    """Start the clock for this person on this day. A second request that is still open is not made. Returns the row or None."""
    now = now or timezone.now()
    if Intake.objects.filter(user=user, event=event, kind=kind, response="").exists():
        return None
    if kind == "signup":
        request = Intake.objects.filter(user=user, event=event, kind="role_request")
        # the sign-up that an approval makes is the same request, not a second one
        if (
            request.filter(response="").exists()
            or request.filter(
                response="approved", responded_at__gte=now - timedelta(minutes=1)
            ).exists()
        ):
            return None
    return Intake.objects.create(
        org_id=event.org_id, event=event, user=user, kind=kind, created_at=now
    )


def answered(user, event, response, by=None, kinds=None, now=None):
    """Close this person's open requests on this day with a response. Returns how many closed."""
    found = Intake.objects.filter(user=user, event=event, response="")
    if kinds:
        found = found.filter(kind__in=kinds)
    return found.update(response=response, responded_at=now or timezone.now(), responded_by=by)


def answered_day(event, by=None, now=None):
    """The team wrote to everyone signed up for the day: every open sign-up of the day was answered."""
    found = Intake.objects.filter(event=event, kind="signup", response="")
    if by is not None:
        found = found.exclude(user=by)
    return found.update(response="messaged", responded_at=now or timezone.now(), responded_by=by)


def withdrawn(user, event, kind):
    """The person left before an answer: the request leaves the inbox and counts in no median."""
    return Intake.objects.filter(user=user, event=event, kind=kind, response="").update(
        response="withdrawn"
    )


@transaction.atomic
def seen(mine, intake, now=None):
    """A team member marks a request seen: the one step for a sign-up that needs no decision. Role requests are decided on the day's page."""
    if intake.org_id != mine.org_id or not may_answer(mine.role):
        raise RuleError(_("Your role cannot answer requests."))
    if intake.kind != "signup":
        raise RuleError(_("Approve or decline a role request on the day's page."))
    if intake.response:
        return intake
    intake.response, intake.responded_at, intake.responded_by = (
        "seen",
        now or timezone.now(),
        mine.user,
    )
    intake.save(update_fields=["response", "responded_at", "responded_by"])
    return intake


def inbox(org, now=None):
    """The open requests of days that have not ended or been cancelled, oldest first."""
    now = now or timezone.now()
    return list(
        Intake.objects.filter(org=org, response="", event__ends_at__gt=now)
        .exclude(event__status="cancelled")
        .select_related("event", "user")
    )


def measure(org, now=None):
    """Answers in the window and their median wait in seconds, from real timestamps. Withdrawn requests are not answers."""
    now = now or timezone.now()
    since = now - timedelta(days=config.settings().window_days)
    waits = [
        (answer - asked).total_seconds()
        for asked, answer in Intake.objects.filter(
            org=org, responded_at__isnull=False, responded_at__gte=since
        )
        .exclude(response="withdrawn")
        .values_list("created_at", "responded_at")
    ]
    return Measure(len(waits), _median(waits) if waits else None)


def words(seconds):
    """A wait in plain words: under an hour, hours (under 2 days), then days."""
    hours = seconds / 3600
    if hours < 1:
        return _("less than an hour")
    if hours < 48:
        count = round(hours)
        return ngettext("%(count)d hour", "%(count)d hours", count) % {"count": count}
    count = round(hours / 24)
    return ngettext("%(count)d day", "%(count)d days", count) % {"count": count}


def badge_line(org, now=None):
    """The public line, or None. Needs the switch, an approved nonprofit and enough answers; a median rounds UP to the next bucket so the line never promises a quicker reply than the measured one."""
    cfg = config.settings()
    if not cfg.badge_enabled or org.kind != "nonprofit" or not org.is_approved:
        return None
    found = measure(org, now)
    if found.count < cfg.badge_min_responses:
        return None
    hours = found.seconds / 3600
    for bucket in cfg.badge_buckets:
        if hours <= bucket:
            return _("Usually replies within %(time)s") % {"time": words(bucket * 3600)}
    return _("Usually replies in more than %(time)s") % {
        "time": words(cfg.badge_buckets[-1] * 3600)
    }
