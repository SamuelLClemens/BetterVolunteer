"""The "your next day" email (V2; switch `next_day_enabled` in data/quests.json, OFF until legal item 620): after a verified hour, one notice and email with the member's next volunteer day, the next day they joined or else one open day of their country (`impact.suggested_day`, M1). It rides on the daily job `notify_openings` after the impact digest. It never crowds the day's other notice emails: its own daily number, never the last `next_day_keep_free_emails` of the ceiling, and at most one every `next_day_gap_days` to a member. Nobody under 18, opted out, staff, inactive or of another market is ever written to. Safe to run more than once a day."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import markets
from apps.events.models import SignUp
from apps.hours.models import HourEntry
from apps.notify import mail
from apps.notify import services as notices
from apps.notify.limits import limits
from apps.notify.models import EmailDay, EmailOptOut, Notice

from . import config, minors
from .nextdaykind import NEXT_DAY


def budget(now):
    """How many this run may make: its own daily number less those made today, and never the last emails of the ceiling."""
    settings = config.settings()
    sent = EmailDay.objects.filter(day=mail.today()).values_list("sent", flat=True).first() or 0
    left = limits().emails_per_day - settings.next_day_keep_free_emails - sent
    made = Notice.objects.filter(kind=NEXT_DAY, created_at__date=mail.today()).count()
    return max(min(settings.next_day_per_day - made, left), 0)


def candidates(now):
    """Members due one: active, with an address, not staff, of this deploy's country, not opted out, with an hour verified lately and nothing of this kind within the gap; never a minor."""
    settings = config.settings()
    lately = now - timedelta(days=settings.next_day_after_days)
    gap = now - timedelta(days=settings.next_day_gap_days)
    verified = (
        HourEntry.objects.filter(user=OuterRef("pk"), status="verified")
        .annotate(when=Coalesce("decided_at", "created_at"))
        .filter(when__gte=lately)
    )
    recent = Notice.objects.filter(user=OuterRef("pk"), kind=NEXT_DAY, created_at__gt=gap)
    opted_out = EmailOptOut.objects.filter(user=OuterRef("pk"), kind=NEXT_DAY)
    users = (
        get_user_model()
        .objects.filter(is_active=True, is_staff=False, start="member")
        .exclude(email="")
        .exclude(country__in=markets.others())
        .filter(Exists(verified))
        .exclude(Exists(recent))
        .exclude(Exists(opted_out))
        .order_by("pk")
    )
    return [user for user in users.iterator() if not minors.is_minor(user)]


def next_day(user, now):
    """(the day, whether the member joined it): their next joined day, else one open day of their country; (None, False) when there is neither."""
    from apps.profiles import impact  # the Impact reader builds on quests, so it is read here

    joined = (
        SignUp.objects.filter(
            user=user,
            event__status="published",
            event__org__status="approved",
            event__ongoing=False,
            event__starts_at__gt=now,
        )
        .select_related("event__org")
        .order_by("event__starts_at", "event_id")
        .first()
    )
    if joined:
        return joined.event, True
    found = impact.suggested_day(user, now, user.country or markets.instance())
    return found, False


def facts_for(day, joined):
    """The few values the email is written from: the day's number, title, nonprofit and date at the venue."""
    on = day.starts_at.astimezone(ZoneInfo(day.timezone)).date()
    return {
        "day": day.pk,
        "title": day.title[:120],
        "org": day.org.name[:120],
        "on": on.isoformat(),
        "joined": joined,
    }


def send_due(now=None):
    """Make the notices that are due and within today's budget; returns how many were made."""
    if not config.settings().next_day_enabled:
        return 0
    now = now or timezone.now()
    made, room = 0, budget(now)
    for user in candidates(now):
        if made >= room:
            break  # the rest are reached on a later run while their hour is still recent
        day, joined = next_day(user, now)
        if day is None:
            continue  # no day to name: no email
        key = f"next-{timezone.localdate(now):%Y-%m-%d}"
        if notices.send(user.pk, NEXT_DAY, key=key, **facts_for(day, joined)):
            made += 1
    return made
