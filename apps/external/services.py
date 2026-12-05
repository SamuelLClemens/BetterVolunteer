"""Rules for calendar feeds (slice R1b): who may add one, what is listed to visitors, and what is counted. Days from a feed reach the launch gate of Explore and Calendar only; hours, levels, sign-ups, reminders, the L9 release rule and every business number read `events.Event` and never this module."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.waitlist import throttle

from . import config, importer, matching, netguard
from .icsparse import FALLBACK_ZONES
from .models import ExternalDay, ExternalSource

MESSAGES = {
    "bad_url": lambda: _("Use the https address of your calendar (an .ics link)."),
    "not_calendar": lambda: _("That address did not give us a calendar file."),
    "too_big": lambda: _("That calendar file is too large."),
}


def may_manage(user, org):
    """An owner or admin of an approved nonprofit in one of the two markets, while the switch is on."""
    role = orgs.role_of(user, org)
    return (
        config.enabled()
        and org.kind == "nonprofit"
        and org.is_approved
        and org.country in FALLBACK_ZONES
        and orgs.may_edit(role)
    )


def dashboard_url(org, role):
    """The address of the feed page for the dashboard, or "" when it is not offered."""
    ok = config.enabled() and org.kind == "nonprofit" and org.is_approved
    if ok and org.country in FALLBACK_ZONES and orgs.may_edit(role):
        return reverse("external:feed", kwargs={"org": org.slug})
    return ""


def normalise(text):
    """The address as typed, with `webcal://` (what calendar apps copy) read as https."""
    text = (text or "").strip()
    if text.lower().startswith("webcal://"):
        text = "https://" + text[9:]
    return text


def _explain(code):
    make = MESSAGES.get(code)
    return (
        make() if make else _("We could not read that calendar. Check the address and try again.")
    )


def save(user, org, text):
    """Keep the address and read it once now. Returns (source, code). A different address withdraws the days of the old one."""
    if not may_manage(user, org):
        raise RuleError(_("You cannot change this organization's calendar."))
    if not throttle.hit("feed-add", user.pk, config.settings().add_tries_per_hour, 3600):
        raise RuleError(_("Too many tries. Please wait an hour."))
    url = normalise(text)
    try:
        netguard.check_url(url)
    except netguard.FetchError as error:
        raise RuleError(_explain(error.code)) from None
    source, made = ExternalSource.objects.get_or_create(
        org=org, defaults={"url": url, "added_by": user}
    )
    if not made and source.url != url:
        source.days.filter(status="active").update(status="withdrawn")
        source.url, source.added_by, source.failures, source.last_error = url, user, 0, ""
        source.save(update_fields=["url", "added_by", "failures", "last_error"])
    source.enabled = True
    source.save(update_fields=["enabled"])
    return source, importer.refresh(source)


def explain(code):
    return "" if code == "ok" else _explain(code)


def refresh_now(user, org):
    """Read the calendar again now, at most once every few minutes."""
    source = getattr(org, "calendar_feed", None) if may_manage(user, org) else None
    if source is None:
        raise RuleError(_("You cannot change this organization's calendar."))
    wait = timedelta(minutes=config.settings().manual_refresh_minutes)
    if source.last_try_at and timezone.now() - source.last_try_at < wait:
        raise RuleError(_("The calendar was read a moment ago. Please try again in a few minutes."))
    if not throttle.hit("feed-refresh", user.pk, 10, 3600):
        raise RuleError(_("Too many tries. Please wait an hour."))
    return source, importer.refresh(source)


def remove(user, org):
    """Stop listing from this calendar: the address and its days go at once."""
    if not orgs.may_edit(orgs.role_of(user, org)):
        raise RuleError(_("You cannot change this organization's calendar."))
    ExternalSource.objects.filter(org=org).delete()


def listed(market, dedupe=True):
    """Days that people may see in this market: active, not expired, source on; from an organisation's calendar only while R1b is on, its organisation approved and in this country; from a public-data source only while its switch is on and its market is this one (M1: never the other country)."""
    if market not in FALLBACK_ZONES or not config.anything_on():
        return ExternalDay.objects.none()
    now = timezone.now()
    allowed = Q(pk__in=[])
    if config.enabled():
        allowed |= Q(
            source__provider="", source__org__status="approved", source__org__country=market
        )
    if config.providers_on():
        allowed |= Q(source__provider__in=config.providers_on(), source__market=market)
    days = ExternalDay.objects.filter(
        allowed, status="active", expires_at__gt=now, source__enabled=True
    ).filter(Q(ends_at__gt=now) | Q(ends_at__isnull=True, starts_at__gt=now - timedelta(days=1)))
    return (
        (days.exclude(pk__in=duplicates(days)) if dedupe else days)
        .select_related("source__org", "organization")
        .order_by("starts_at", "id")
    )


def duplicates(days):
    """OF4: the ids of days that repeat another one: the same title on the same date and place from another source (the earliest row stays), or the same title on the same date from the nonprofit that also posted it here. Titles and places are compared folded (case, accents and punctuation ignored)."""
    from apps.events.models import Event  # noqa: PLC0415  (no model import at load, as in matching)

    rows = list(
        days.values_list("pk", "source_id", "title", "place", "local_date", "organization_id")
    )
    posted = set()
    wanted = {r[5] for r in rows if r[5]}
    if wanted:
        for org_id, title, starts_at, zone in Event.objects.filter(
            org_id__in=wanted, status="published"
        ).values_list("org_id", "title", "starts_at", "timezone"):
            posted.add((org_id, matching.fold(title), starts_at.astimezone(ZoneInfo(zone)).date()))
    first, drop = {}, set()
    for pk, source_id, title, place, local_date, org_id in sorted(rows):
        key = (matching.fold(title), local_date, matching.fold(place))
        if key in first and first[key] != source_id:
            drop.add(pk)
        else:
            first.setdefault(key, source_id)
        if org_id and (org_id, matching.fold(title), local_date) in posted:
            drop.add(pk)
    return drop


def report(pk):
    """A reader reports an imported day: only a count goes up, for staff to see (nothing about the reader or the reason is kept). Returns False when no such day is listed."""
    return bool(
        ExternalDay.objects.filter(pk=pk, status="active").update(
            report_count=F("report_count") + 1
        )
    )


def upcoming(market, limit=None):
    limit = limit or config.settings().shown_per_page
    return list(listed(market)[:limit])


def in_month(market, year, month, only_date=None):
    """The days on a month's calendar (or one date), by the day's own date."""
    days = listed(market).filter(local_date__year=year, local_date__month=month)
    if only_date:
        days = days.filter(local_date=only_date)
    return list(days[: config.settings().shown_per_page])


def count(market):
    """How many days a market has from feeds: used by the launch gate only (apps/core/launch.py)."""
    return listed(
        market, dedupe=False
    ).count()  # no duplicate pass here: the gate runs on every page, so it stays one query
