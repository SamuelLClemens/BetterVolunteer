"""Volunteer days from the National Park Service events API (US, public data): one request a page to developer.nps.gov, only events the Service itself types "Volunteer Event", read defensively and kept as short entries that link to the park's own page. Nothing is scraped; the key is read from NPS_API_KEY (the public DEMO_KEY when unset) and never stored or shown."""

import hashlib
import json
import os
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

from . import netguard
from .icsparse import Day, Result, clean, safe_url

API = "https://developer.nps.gov/api/v1/events"
HOME = "https://www.nps.gov/"
LABEL = "National Park Service"
MARKET = "US"
PAGE_SIZE = 50
MAX_PAGES = 6
VOLUNTEER_TYPE = "Volunteer Event"


def _key():
    return os.environ.get("NPS_API_KEY", "").strip() or "DEMO_KEY"


def _list(value):
    return value if isinstance(value, list) else []


def _date(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def _time_note(times):
    """'9:00 AM to 12:00 PM, park time' from the first time block, or ''."""
    first = next((t for t in _list(times) if isinstance(t, dict)), {})
    start, end = clean(first.get("timestart"), 12), clean(first.get("timeend"), 12)
    if not start:
        return ""
    return f"{start} to {end}, park time" if end else f"{start}, park time"


def _dates(event, today, horizon_end, cap):
    """The dates an event falls on: its listed dates, else its first to last day (a short run only)."""
    listed = [_date(d) for d in _list(event.get("dates"))]
    days = [d for d in listed if d]
    if not days:
        first, last = _date(event.get("datestart")), _date(event.get("dateend"))
        if first and last and 0 <= (last - first).days < 30:
            days = [first + timedelta(n) for n in range((last - first).days + 1)]
    cancelled = {_date(d) for d in _list(event.get("cancelleddatelist"))}
    return sorted(d for d in set(days) if today <= d <= horizon_end and d not in cancelled)[:cap]


def parse(text, now, *, horizon_days, max_events, max_instances):
    """Days from one page of the API's JSON. Skips (and counts) what is not a volunteer day or lacks a title or date."""
    dropped, days = Counter(), []
    try:
        payload = json.loads(text)
        events = payload["data"] if isinstance(payload, dict) else None
    except (ValueError, KeyError):
        raise netguard.FetchError("not_calendar") from None
    if not isinstance(events, list):
        raise netguard.FetchError("not_calendar")
    today, horizon_end = now.date(), (now + timedelta(days=horizon_days)).date()
    for event in events[:max_events]:
        if not isinstance(event, dict) or VOLUNTEER_TYPE not in _list(event.get("types")):
            dropped["not_volunteer"] += 1
            continue
        title = clean(event.get("title"), 120)
        uid = str(event.get("id") or event.get("eventid") or "")[:64]
        if not title or not uid:
            dropped["no_title_or_id"] += 1
            continue
        park = clean(event.get("parkfullname"), 80)
        where = clean(event.get("location"), 100)
        place = ", ".join(p for p in (park, where) if p)[:150]
        site = str(event.get("sitecode") or "").lower()
        url = safe_url(event.get("infourl")) or safe_url(event.get("regresurl"))
        url = url or (f"{HOME}{site}/" if site.isalnum() else HOME)
        note = _time_note(event.get("times"))
        for day in _dates(event, today, horizon_end, max_instances):
            start = datetime(day.year, day.month, day.day, tzinfo=UTC)
            days.append(
                Day(
                    external_id=hashlib.sha256(f"{uid}|{day}".encode()).hexdigest()[:40],
                    title=title,
                    summary="",  # the Service's own description is not kept (our own line is made from the facts)
                    place=place,
                    starts_at=start,
                    ends_at=start + timedelta(days=1),
                    timezone="UTC",
                    all_day=True,
                    local_date=day,
                    url=url,
                    org_name=park or LABEL,
                    time_note=note,
                )
            )
    result = Result(days=sorted(days, key=lambda d: (d.starts_at, d.external_id)), dropped=dropped)
    result.seen = len(events)
    return result


def fetch_days(now, s):
    """All upcoming volunteer days: up to MAX_PAGES requests, then the parsed result. The API's own `q` narrows the pages; the type decides."""
    days, dropped = [], Counter()
    for page in range(1, MAX_PAGES + 1):
        query = urlencode(
            {
                "q": "volunteer",
                "dateStart": now.date().isoformat(),
                "pageSize": PAGE_SIZE,
                "pageNumber": page,
                "api_key": _key(),
            }
        )
        _url, status, body = netguard.get(
            f"{API}?{query}",
            accept="application/json",
            agent=netguard.USER_AGENT,
            max_bytes=s.max_bytes,
            timeout=s.timeout_seconds,
            redirects=s.max_redirects,
        )
        if status != 200:
            raise netguard.FetchError("not_found" if status in (404, 410) else "refused")
        result = parse(
            body.decode("utf-8", errors="replace"),
            now,
            horizon_days=s.horizon_days,
            max_events=PAGE_SIZE,
            max_instances=s.max_instances_per_event,
        )
        days += result.days
        dropped.update(result.dropped)
        if result.seen < PAGE_SIZE:  # a short page is the last one
            break
    unique = {d.external_id: d for d in days}
    return Result(
        days=sorted(unique.values(), key=lambda d: (d.starts_at, d.external_id)), dropped=dropped
    )
