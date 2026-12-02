"""Volunteer days from NYC Parks' "Public Events - Upcoming 14 Days" dataset on NYC Open Data (US, public data, Socrata id w3wp-dpdi): one request to data.cityofnewyork.us asking only for the columns we keep (never the description, the contact phone or the instructor), only rows NYC Parks itself files under "Volunteer", read defensively, each linking to the event's own page on nycgovparks.org."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from . import netguard
from .icsparse import Day, Result, clean, safe_url

API = "https://data.cityofnewyork.us/resource/w3wp-dpdi.json"
HOME = "https://www.nycgovparks.org/events/volunteer"
LABEL = "NYC Parks"
MARKET = "US"
ZONE = "America/New_York"
COLUMNS = "guid,title,link,parknames,parkids,location,starttime,endtime,categories"
MAX_ROWS = 500
BOROUGHS = {"M": "Manhattan", "X": "Bronx", "B": "Brooklyn", "Q": "Queens", "R": "Staten Island"}


def _once(title):
    """A title typed twice in a row ("Fall in!Fall in! more") kept once."""
    for size in range(len(title) // 2, 7, -1):
        head = title[:size]
        if title[size:].startswith(head):
            return (head + title[2 * size :]).strip()
    return title


def _local(text):
    """A naive local time such as 2030-03-10T09:00:00.000, read in New York time, or None."""
    try:
        naive = datetime.fromisoformat(str(text)[:19])
    except ValueError:
        return None
    return naive.replace(tzinfo=ZoneInfo(ZONE)) if naive.tzinfo is None else None


def _url(value):
    """The address inside a Socrata URL column ({"url": ...}); http on nycgovparks.org is read as https."""
    url = value.get("url") if isinstance(value, dict) else None
    url = safe_url(url)
    if url.startswith("http://www.nycgovparks.org/"):
        url = "https://" + url[len("http://") :]
    return url


def parse(text, now, *, horizon_days, max_events):
    """Days from the dataset's JSON rows; skips (and counts) a row that is not a volunteer event or lacks a title, an id or a time."""
    dropped, days = Counter(), []
    try:
        rows = json.loads(text)
    except ValueError:
        raise netguard.FetchError("not_calendar") from None
    if not isinstance(rows, list):
        raise netguard.FetchError("not_calendar")
    horizon_end = now + timedelta(days=horizon_days)
    for row in rows[:max_events]:
        if not isinstance(row, dict):
            dropped["not_volunteer"] += 1
            continue
        kinds = [k.strip() for k in str(row.get("categories") or "").split("|")]
        if "Volunteer" not in kinds:
            dropped["not_volunteer"] += 1
            continue
        title = _once(clean(row.get("title"), 160))[:120]
        uid = str(row.get("guid") or "")[:64]
        begins = _local(row.get("starttime"))
        if not title or not uid or begins is None:
            dropped["no_title_or_time"] += 1
            continue
        finishes = _local(row.get("endtime"))
        finishes = finishes if finishes and finishes > begins else None
        start_utc = begins.astimezone(UTC)
        end_utc = finishes.astimezone(UTC) if finishes else None
        if (end_utc or start_utc) < now or start_utc > horizon_end:
            dropped["outside_window"] += 1
            continue
        park, where = clean(row.get("parknames"), 80), clean(row.get("location"), 120)
        place = where if park and park in where else ", ".join(p for p in (park, where) if p)
        borough = BOROUGHS.get(str(row.get("parkids") or "")[:1].upper(), "New York City")
        days.append(
            Day(
                external_id=hashlib.sha256(f"{uid}|{start_utc.isoformat()}".encode()).hexdigest()[
                    :40
                ],
                title=title,
                summary="",  # NYC Parks' own description is never requested or kept
                place=place[:150],
                starts_at=start_utc,
                ends_at=end_utc,
                timezone=ZONE,
                all_day=False,
                local_date=begins.date(),
                url=_url(row.get("link")) or HOME,
                org_name=LABEL,
                city=borough,
            )
        )
    return Result(days=sorted(days, key=lambda d: (d.starts_at, d.external_id)), dropped=dropped)


def fetch_days(now, s):
    """One request: the volunteer rows of the next 14 days, only the columns listed in COLUMNS."""
    query = urlencode(
        {
            "$select": COLUMNS,
            "$where": "categories like '%Volunteer%'",
            "$order": "starttime",
            "$limit": MAX_ROWS,
        }
    )
    _final, status, body = netguard.get(
        f"{API}?{query}",
        accept="application/json",
        agent=netguard.USER_AGENT,
        max_bytes=s.max_bytes,
        timeout=s.timeout_seconds,
        redirects=s.max_redirects,
    )
    if status != 200:
        raise netguard.FetchError("not_found" if status in (404, 410) else "refused")
    return parse(
        body.decode("utf-8", errors="replace"),
        now,
        horizon_days=s.horizon_days,
        max_events=MAX_ROWS,
    )
