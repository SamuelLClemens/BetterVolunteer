"""Read an iCalendar file defensively (slice R1b). The file is untrusted: every size is capped, text is stripped of markup, a day without a trustworthy time zone or with a rule we do not understand is dropped (and counted), never guessed. No raw payload is kept."""

import hashlib
import html
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

MAX_LINES = 50000
MAX_LINE = 4000
FALLBACK_ZONES = {"IL": "Asia/Jerusalem", "US": "America/New_York"}  # only for times written in UTC
_TAGS = re.compile(r"<[^>]*>")
_CONTROL = re.compile(r"[\x00-\x1f\x7f‪-‮⁦-⁩]")
_SPACE = re.compile(r"\s+")
_ESCAPES = {"n": " ", "N": " ", ",": ",", ";": ";", "\\": "\\"}


@dataclass
class Day:
    external_id: str
    title: str
    summary: str
    place: str
    starts_at: datetime
    ends_at: datetime | None
    timezone: str
    all_day: bool
    local_date: date
    url: str
    org_name: str = ""  # the organiser a public-data source names (never a person)
    city: str = ""  # city level only
    time_note: str = ""  # a start time given without a zone, shown as text

    def content(self):
        """What the importer compares to see whether a stored day changed."""
        parts = (self.title, self.summary, self.place, self.starts_at, self.ends_at, self.url)
        parts += (self.org_name, self.city, self.time_note)
        return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


@dataclass
class Result:
    days: list
    dropped: Counter
    truncated: bool = False


def clean(text, limit):
    """Plain text of at most `limit` characters: escapes undone, markup and control characters removed, spaces folded."""
    text = re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(1)), text or "")
    text = _TAGS.sub(
        " ", html.unescape(_TAGS.sub(" ", text))
    )  # tags written as &lt;b&gt; are stripped too
    text = _SPACE.sub(" ", _CONTROL.sub(" ", html.unescape(text))).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def safe_url(value):
    """An http(s) address of a page, or ""."""
    value = (value or "").strip()
    try:
        parts = urlsplit(value)
        ok = parts.scheme in ("http", "https") and parts.hostname and not parts.username
    except ValueError:
        return ""
    return (
        value
        if ok and len(value) <= 500 and not _CONTROL.search(value) and " " not in value
        else ""
    )


def _unfold(text):
    lines = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n", MAX_LINES):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] = (lines[-1] + raw[1:])[:MAX_LINE]
        else:
            lines.append(raw[:MAX_LINE])
    return lines[:MAX_LINES]


def _prop(line):
    quoted = False
    for i, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        elif char == ":" and not quoted:
            name, *params = line[:i].split(";")
            pairs = (p.partition("=") for p in params)
            return name.upper(), {k.upper(): v.strip('"') for k, _s, v in pairs}, line[i + 1 :]
    return None


def _events(lines, max_events):
    """(list of {PROPERTY: [(params, value)]}, calendar's X-WR-TIMEZONE, truncated)."""
    events, current, nested, zone, truncated = [], None, 0, "", False
    for line in lines:
        prop = _prop(line)
        if not prop:
            continue
        name, params, value = prop
        if name == "BEGIN":
            if current is None and value.upper() == "VEVENT":
                if len(events) >= max_events:
                    truncated = True
                    break
                current = {}
            elif current is not None:
                nested += 1
        elif name == "END" and current is not None:
            if nested:
                nested -= 1
            elif value.upper() == "VEVENT":
                events.append(current)
                current = None
        elif current is not None and not nested:
            current.setdefault(name, []).append((params, value))
        elif current is None and name == "X-WR-TIMEZONE":
            zone = value.strip()
    return events, zone, truncated


def _zone(name):
    try:
        return ZoneInfo(name)
    except (ValueError, OSError, KeyError):
        return None


def _when(params, value, fallback):
    """(UTC instant, zone name, all day, local date) for a DTSTART or DTEND, or None when no trustworthy zone."""
    value = value.strip()
    try:
        if params.get("VALUE", "").upper() == "DATE" or len(value) == 8:
            day = datetime.strptime(value, "%Y%m%d").date()
            return datetime(day.year, day.month, day.day, tzinfo=UTC), "UTC", True, day
        if value.endswith("Z"):
            instant = datetime.strptime(value[:-1], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
            local = instant.astimezone(
                fallback[0]
            )  # the instant is exact; the zone only decides the date shown
            return instant, fallback[1], False, local.date()
        zone = _zone(params.get("TZID", ""))
        if zone is None:
            return None
        naive = datetime.strptime(value, "%Y%m%dT%H%M%S")
        return naive.replace(tzinfo=zone).astimezone(UTC), params["TZID"], False, naive.date()
    except ValueError:
        return None


def _rule(text):
    """{FREQ, INTERVAL, COUNT, UNTIL, BYDAY} of a rule we can expand, or None."""
    rule = dict(p.partition("=")[::2] for p in text.upper().split(";") if p)
    if rule.get("FREQ") not in ("DAILY", "WEEKLY", "MONTHLY") or set(rule) - {
        "FREQ",
        "INTERVAL",
        "COUNT",
        "UNTIL",
        "WKST",
        "BYDAY",
    }:
        return None
    try:
        rule["INTERVAL"] = min(max(int(rule.get("INTERVAL", "1")), 1), 52)
        rule["COUNT"] = int(rule["COUNT"]) if "COUNT" in rule else None
    except ValueError:
        return None
    return rule


def _starts(first, rule, horizon_end, cap):
    """Local naive start of each repeat from `first` (a datetime) until the rule or the horizon ends."""
    freq, step, count = rule["FREQ"], rule["INTERVAL"], rule["COUNT"]
    until = rule.get("UNTIL")
    out, k = [], 0
    while len(out) < cap and k < 5000:
        if freq == "MONTHLY":
            month = first.month - 1 + k * step
            year, month = first.year + month // 12, month % 12 + 1
            try:
                current = first.replace(year=year, month=month)
            except ValueError:  # no 31st in this month: the rule skips it
                k += 1
                continue
        else:
            current = first + timedelta(days=k * step * (7 if freq == "WEEKLY" else 1))
        k += 1
        if (count and k > count) or current > horizon_end:
            break
        if until and current.strftime("%Y%m%d") > until[:8]:
            break
        out.append(current)
    return out


def parse(text, market, now, *, horizon_days, max_events, max_instances):
    """Read a calendar file into days that are open to people from `now` to the horizon."""
    dropped, days = Counter(), []
    events, zone_name, truncated = _events(_unfold(text), max_events)
    zone = _zone(zone_name)
    fallback = (
        (zone, zone_name) if zone else (ZoneInfo(FALLBACK_ZONES[market]), FALLBACK_ZONES[market])
    )
    horizon_end = now + timedelta(days=horizon_days)
    skipped, wanted = set(), []
    for (
        event
    ) in events:  # first pass: instances the feed took out (changed or cancelled) must not show
        uid = event.get("UID", [({}, "")])[0][1]
        for key in ("RECURRENCE-ID", "EXDATE"):
            for params, value in event.get(key, []):
                for part in value.split(","):
                    when = _when(params, part, fallback)
                    if when:
                        skipped.add((uid, when[0]))
        cancelled = event.get("STATUS", [({}, "")])[0][1].strip().upper() == "CANCELLED"
        if cancelled:
            dropped["cancelled"] += 1
        else:
            wanted.append((uid, event))
    for uid, event in wanted:
        _expand(uid, event, fallback, now, horizon_end, skipped, days, dropped, max_instances)
    days.sort(key=lambda d: (d.starts_at, d.external_id))
    return Result(days, dropped, truncated)


def _expand(uid, event, fallback, now, horizon_end, skipped, days, dropped, max_instances):
    def first(name):
        return event[name][0] if event.get(name) else ({}, "")

    title = clean(first("SUMMARY")[1], 120)
    start = _when(*first("DTSTART"), fallback) if event.get("DTSTART") else None
    if not title or start is None:
        dropped["no_title" if not title else "no_time"] += 1
        return
    instant, zone_name, all_day, local_day = start
    end = _when(*first("DTEND"), fallback) if event.get("DTEND") else None
    length = end[0] - instant if end and end[0] > instant else None
    if all_day and length is None:
        length = timedelta(days=1)
    rule = None
    if event.get("RRULE"):
        rule = _rule(first("RRULE")[1])
        weekday = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")[local_day.weekday()]
        if rule is None or rule.get("BYDAY", weekday) != weekday or "RECURRENCE-ID" in event:
            dropped["unsupported_rule"] += 1
            return
        rule["UNTIL"] = rule.get("UNTIL", "")
    zone = ZoneInfo("UTC") if all_day else _zone(zone_name) or fallback[0]
    local = instant.astimezone(zone).replace(tzinfo=None)
    repeats = (
        _starts(local, rule, horizon_end.replace(tzinfo=None) + timedelta(days=1), max_instances)
        if rule
        else [local]
    )
    summary, place = clean(first("DESCRIPTION")[1], 300), clean(first("LOCATION")[1], 150)
    url = safe_url(first("URL")[1])
    for naive in repeats:
        begins = naive.replace(tzinfo=zone).astimezone(UTC)
        finishes = begins + length if length else None
        if (uid, begins) in skipped and rule is not None:
            continue
        if (finishes or begins) < now or begins > horizon_end:
            continue
        digest = hashlib.sha256(f"{uid}|{begins.isoformat()}".encode()).hexdigest()[:40]
        days.append(
            Day(
                digest,
                title,
                summary,
                place,
                begins,
                finishes,
                zone_name,
                all_day,
                naive.date(),
                url,
            )
        )
