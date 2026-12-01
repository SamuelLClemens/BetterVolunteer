"""The subscribe feed of one country (package D, docs/calendar-design.md): its observances for the next 12 months as all-day events and its upcoming public volunteer days. No personal data and no per-user token: the same file for everyone."""

from datetime import timedelta

from django.http import Http404, HttpResponse
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.core import markets
from apps.nearme.find import query

from . import observances
from .ics import STAMP, escape, fold

DAY = "%Y%m%d"
MAX_DAYS = 200  # public volunteer days in one feed
AHEAD = 365  # days of observances


def _observance(item, host, stamp):
    """All-day lines for one observance; the end date is the day after (RFC 5545)."""
    note = item.summary
    if item.estimated:
        note = f"{note} ({item.estimated})".strip()
    return [
        "BEGIN:VEVENT",
        f"UID:obs-{item.id}-{item.start:{DAY}}@{host}",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{item.start:{DAY}}",
        f"DTEND;VALUE=DATE:{item.end + timedelta(days=1):{DAY}}",
        f"SUMMARY:{escape(item.title)}",
        *([f"DESCRIPTION:{escape(note)}"] if note else []),
        *([f"URL:{item.link}"] if item.link else []),
        "TRANSP:TRANSPARENT",
        "END:VEVENT",
    ]


def _day(event, url, host, stamp):
    """Lines for one public volunteer day: title, times, city and its page; never an address, a contact or who joined."""
    return [
        "BEGIN:VEVENT",
        f"UID:day-{event.pk}@{host}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{event.starts_at.strftime(STAMP)}",
        f"DTEND:{event.ends_at.strftime(STAMP)}",
        f"SUMMARY:{escape(event.title)}",
        f"DESCRIPTION:{escape(event.org.name)}",
        *([f"LOCATION:{escape(event.city)}"] if event.city else []),
        f"URL:{url}",
        "END:VEVENT",
    ]


def public_days(code):
    """The country's upcoming public days: published, of an approved nonprofit, not a reported proposal, at most MAX_DAYS."""
    rows = query.base(code).exclude(proposal__hidden=True).select_related("org")
    return rows.order_by("starts_at", "id")[:MAX_DAYS]


def build(code, host, absolute, language=None):
    """The calendar text for a country; `absolute` turns a path into a full address."""
    stamp = timezone.now().strftime(STAMP)
    today = timezone.localdate()
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//Better Volunteer//Calendar {code}//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Better Volunteer",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
    ]
    for item in observances.between(code, today, today + timedelta(days=AHEAD), language):
        lines += _observance(item, host, stamp)
    for event in public_days(code):
        lines += _day(event, absolute(event.get_absolute_url()), host, stamp)
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


@require_safe
@cache_control(public=True, max_age=3600)
def feed(request, code):
    """`/<lang>/calendar/<cc>.ics`: one country's feed; 404 for an unknown code and, on a one-country instance, for the other country."""
    code = code.upper()
    if code not in markets.MARKETS or (markets.instance() and code != markets.instance()):
        raise Http404
    body = build(code, request.get_host().split(":")[0], request.build_absolute_uri)
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'inline; filename="better-volunteer-{code.lower()}.ics"'
    return response
