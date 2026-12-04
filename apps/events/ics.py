"""An iCalendar (.ics) file for one volunteer day, so it can be added to any calendar app (RFC 5545)."""

import re

from django.utils.timezone import now

STAMP = "%Y%m%dT%H%M%SZ"
_NOT_IN_A_LINK = re.compile(r"[\x00-\x20\x7f]")


def escape(text):
    """Text values: backslash, semicolon, comma and line breaks are escaped."""
    text = (text or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")


def link(address):
    """A URI value: it is not escaped as text is, so anything that could end the line or start a new one (control characters, spaces) is removed; an address from another site is never trusted to be clean."""
    return _NOT_IN_A_LINK.sub("", address or "")


def fold(line):
    """Lines are at most 75 bytes; the rest continues after a CRLF and one space (never inside a character)."""
    out, current = [], ""
    for char in line:
        limit = 75 if not out else 74  # continuation lines start with a space
        if len((current + char).encode("utf-8")) > limit:
            out.append(current)
            current = ""
        current += char
    out.append(current)
    return "\r\n ".join(out)


def build(event, url, host, site=True):
    """The calendar text for a day; times are UTC, so no time zone definition is needed."""
    shown = (event.venue_name, event.address if site else "", event.city)
    where = ", ".join(part for part in shown if part)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Better Volunteer//Volunteer days//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:day-{event.pk}@{host}",
        f"DTSTAMP:{now().strftime(STAMP)}",
        f"LAST-MODIFIED:{event.updated_at.strftime(STAMP)}",
        f"SEQUENCE:{int(event.updated_at.timestamp())}",
        f"DTSTART:{event.starts_at.strftime(STAMP)}",
        f"DTEND:{event.ends_at.strftime(STAMP)}",
        f"SUMMARY:{escape(event.title)}",
        f"DESCRIPTION:{escape(f'{event.org.name}. {event.description}'.strip())}",
        f"LOCATION:{escape(where)}",
        *([f"GEO:{event.latitude:.6f};{event.longitude:.6f}"] if site and not event.remote else []),
        f"URL:{url}",
        f"STATUS:{'CANCELLED' if event.is_cancelled else 'CONFIRMED'}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(fold(line) for line in lines) + "\r\n"
