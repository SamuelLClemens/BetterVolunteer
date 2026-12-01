"""The monthly impact digest (IM1; switch `digest_enabled`, OFF until legal item 151b): one notice and email per member per calendar month at most, and at least `digest_gap_days` after the last. It rides on the daily job `notify_openings`, so no new schedule exists. It never crowds the day's other notice emails: it has its own daily budget and never uses the last `keep_free_emails` of the ceiling, and members it cannot reach today are reached on a later day (their slot in the month spreads the sending). Safe to run more than once a day."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.core import markets
from apps.hours.models import HourEntry
from apps.notify import mail
from apps.notify import services as notices
from apps.notify.limits import limits
from apps.notify.models import EmailDay, EmailOptOut, Notice
from apps.quests import minors

from . import impact, impactconfig, impactyear, viewcount
from .impactkind import IMPACT_DIGEST

SLOTS = 28  # a member's day of the month to be written to is 1 to 28, from their account number


def slot(user_id):
    """The day of the month (1 to 28) from which this member is written to: spreads a month's sending evenly."""
    return user_id % SLOTS + 1


def budget(now):
    """How many digests this run may make: its own daily number less those already made today (a second run the same day adds nothing past it), and never the last `keep_free_emails` of the ceiling."""
    sent = EmailDay.objects.filter(day=mail.today()).values_list("sent", flat=True).first() or 0
    left = limits().emails_per_day - impactconfig.number("keep_free_emails") - sent
    made = Notice.objects.filter(kind=IMPACT_DIGEST, created_at__date=mail.today()).count()
    return max(min(impactconfig.number("digest_per_day") - made, left), 0)


def candidates(now):
    """Members due a digest today: active, with an address, not staff, in this deploy's country, not opted out, with a verified day lately, not written to this month or within the gap, and whose slot has come."""
    today = now.date()
    lately = today - timedelta(days=impactconfig.number("active_days"))
    gap = now - timedelta(days=impactconfig.number("digest_gap_days"))
    recent = Notice.objects.filter(user=OuterRef("pk"), kind=IMPACT_DIGEST, created_at__gt=gap)
    this_month = Notice.objects.filter(
        user=OuterRef("pk"), kind=IMPACT_DIGEST, key=f"impact-{today:%Y-%m}"
    )
    opted_out = EmailOptOut.objects.filter(user=OuterRef("pk"), kind=IMPACT_DIGEST)
    active = HourEntry.objects.filter(user=OuterRef("pk"), status="verified", worked_on__gte=lately)
    users = (
        get_user_model()
        .objects.filter(is_active=True, is_staff=False, start="member")
        .exclude(email="")
        .exclude(country__in=markets.others())
        .filter(Exists(active))
        .exclude(Exists(recent))
        .exclude(Exists(this_month))
        .exclude(Exists(opted_out))
        .order_by("pk")
    )
    return [
        user
        for user in users.iterator()
        if slot(user.pk) <= today.day and not minors.is_minor(user)
    ]


def facts_for(user, now):
    """The few values the email is written from: all read through the Impact reader, so each is a stored figure."""
    today = now.date()
    found = impact.build(
        user, today=today, now=now, country=user.country or markets.default_market()
    )
    last_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    facts = {"month": last_month}
    if today.month == 12:  # December: the year, the same one email of the month
        year = impactyear.build(user, today.year)
        facts = {"year": today.year, "minutes_year": year.minutes}
    else:
        facts["minutes_month"] = impact.month_minutes(
            user, today.replace(day=1) - timedelta(days=1)
        )
    if not found.thermometer.at_top:
        facts |= {
            "next_fruit": found.thermometer.next_fruit,
            "hours_to_next": found.thermometer.hours_to_next,
        }
    if found.profile_views is not None and "year" not in facts:
        facts["views"] = viewcount.totals(user, date.fromisoformat(last_month + "-01"))[
            0
        ]  # last month's, like the hours
    if found.reached:
        facts["reached"] = found.reached
    if found.suggestion:
        facts["day_title"] = found.suggestion.title[:120]
    return facts


def send_due(now=None):
    """Make the digests that are due and within today's budget; returns how many were made."""
    if not impactconfig.digest_enabled():
        return 0
    now = now or timezone.now()
    made, room = 0, budget(now)
    for user in candidates(now):
        if made >= room:
            break  # the rest are reached tomorrow: nothing is lost, the month key stops a repeat
        facts = facts_for(user, now)
        if not facts.get("minutes_year" if "year" in facts else "minutes_month"):
            continue  # nothing verified in the period: no email (saying nothing is better than "0 hours")
        if notices.send(user.pk, IMPACT_DIGEST, key=f"impact-{now.date():%Y-%m}", **facts):
            made += 1
    return made
