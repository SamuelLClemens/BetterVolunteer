"""The subscribe feed of one country (package D, docs/calendar-design.md): its observances for the next 12 months as all-day events, its upcoming public volunteer days and the days listed elsewhere ("From <source>", apps/external). No personal data and no per-user token: the same file for everyone."""

from datetime import timedelta

from django.http import Http404, HttpResponse
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.core import markets
from apps.external import services as elsewhere
from apps.nearme.find import query
from apps.nearme.find.filters import Find

from . import observances
from .ics import STAMP, escape, fold, link

DAY = "%Y%m%d"
MAX_DAYS = 200  # public volunteer days in one feed
MAX_LISTED = 200  # days listed elsewhere in one feed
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
        *([f"URL:{link(item.link)}"] if item.link else []),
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


def _listed(day, host, stamp):
    """Lines for one day listed elsewhere: title, date or times, place and city, "From <source>" and its own page; never a description copied from the source or a contact."""
    if day.all_day:
        when = [
            f"DTSTART;VALUE=DATE:{day.local_date:{DAY}}",
            f"DTEND;VALUE=DATE:{day.local_date + timedelta(days=1):{DAY}}",
        ]
    else:
        end = day.ends_at or day.starts_at + timedelta(hours=1)
        when = [f"DTSTART:{day.starts_at.strftime(STAMP)}", f"DTEND:{end.strftime(STAMP)}"]
    place = ", ".join(p for p in (day.place, day.city) if p)
    note = " ".join(p for p in (f"From {day.source.display_name}.", day.blurb, day.time_note) if p)
    return [
        "BEGIN:VEVENT",
        f"UID:listed-{day.pk}@{host}",
        f"DTSTAMP:{stamp}",
        *when,
        f"SUMMARY:{escape(day.title)}",
        f"DESCRIPTION:{escape(note)}",
        *([f"LOCATION:{escape(place)}"] if place else []),
        f"URL:{link(day.link)}",
        "END:VEVENT",
    ]


def public_days(code, find=None):
    """The country's upcoming public days: published, of an approved nonprofit, not a reported proposal, at most MAX_DAYS; narrowed by the Find filters when `find` names any (CG1)."""
    rows = query.base(code).select_related("org")
    if find is not None and find.narrowing:
        rows = query.apply(rows, find, query.Scope(code))
    return rows.order_by("starts_at", "id")[:MAX_DAYS]


def build(code, host, absolute, language=None, find=None):
    """The calendar text for a country; `absolute` turns a path into a full address. With filters (`find`, CG1) only the public days that match are listed: observances and days listed elsewhere have no cause, place or time to match, so they are left out, as on the calendar page."""
    narrowed = find is not None and find.narrowing
    stamp = timezone.now().strftime(STAMP)
    today = markets.today(code)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//Better Volunteer//Calendar {code}//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Better Volunteer",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
    ]
    if not narrowed:
        for item in observances.between(code, today, today + timedelta(days=AHEAD), language):
            lines += _observance(item, host, stamp)
    for event in public_days(code, find):
        lines += _day(event, absolute(event.get_absolute_url()), host, stamp)
    if not narrowed:
        for day in elsewhere.listed(code)[:MAX_LISTED]:  # M1: only this country's
            lines += _listed(day, host, stamp)
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


@require_safe
@cache_control(public=True, max_age=3600)
def feed(request, code):
    """`/<lang>/calendar/<cc>.ics`: one country's feed; 404 for an unknown code and, on a one-country instance, for the other country."""
    code = code.upper()
    if code not in markets.MARKETS or (markets.instance() and code != markets.instance()):
        raise Http404
    find = Find(
        request.GET, code
    )  # CG1: the same filters as the calendar page; never Mine, never anything about the person
    body = build(code, request.get_host().split(":")[0], request.build_absolute_uri, find=find)
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'inline; filename="better-volunteer-{code.lower()}.ics"'
    return response
