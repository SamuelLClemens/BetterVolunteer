"""The Israel partner slot (OF3): days read from a feed that a partner organisation publishes in our own small JSON shape (docs/partner-feed.md), at an address a written agreement names. It names no source and stays OFF: the provider's verdict is PARTNER until counsel or the owner has the partner's written approval and a pull request changes it, and the address is empty in data/external_feeds.json until then. Only title, times, place, city and the partner's own page are kept; a description, contact or form is never read, and every text goes through `icsparse.clean`."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from . import netguard
from .icsparse import Day, Result, clean, safe_url

LABEL = "Partner organisation"
ZONE = "Asia/Jerusalem"
MAX_ROWS = 500


def _when(text):
    """An ISO time with a UTC offset (2030-03-02T09:00:00+02:00), or None: a time with no offset is not trusted."""
    try:
        moment = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def parse(text, now, *, horizon_days, max_events, label=LABEL):
    """Days from the feed's JSON; a row with no id, title or trusted time, or outside the window, is skipped and counted."""
    try:
        data = json.loads(text)
    except ValueError:
        raise netguard.FetchError("not_calendar") from None
    rows = data.get("events") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise netguard.FetchError("not_calendar")
    dropped, days, horizon_end = Counter(), [], now + timedelta(days=horizon_days)
    for row in rows[:max_events]:
        if not isinstance(row, dict):
            dropped["no_title_or_time"] += 1
            continue
        title, uid = clean(row.get("title"), 120), str(row.get("id") or "")[:64]
        begins = _when(row.get("start"))
        if not title or not uid or begins is None:
            dropped["no_title_or_time"] += 1
            continue
        finishes = _when(row.get("end"))
        start_utc = begins.astimezone(UTC)
        end_utc = finishes.astimezone(UTC) if finishes and finishes > begins else None
        if (end_utc or start_utc) < now or start_utc > horizon_end:
            dropped["outside_window"] += 1
            continue
        digest = hashlib.sha256(f"{uid}|{start_utc.isoformat()}".encode()).hexdigest()[:40]
        days.append(
            Day(
                external_id=digest,
                title=title,
                summary="",  # the partner's own description is never read or kept
                place=clean(row.get("place"), 150),
                starts_at=start_utc,
                ends_at=end_utc,
                timezone=ZONE,
                all_day=False,
                local_date=start_utc.astimezone(ZoneInfo(ZONE)).date(),
                url=safe_url(row.get("url")),
                org_name=label,
                city=clean(row.get("city"), 60),
            )
        )
    return Result(days=sorted(days, key=lambda d: (d.starts_at, d.external_id)), dropped=dropped)


def fetch_days(now, s):
    """One request to the address named in the settings; nothing is read while it is empty."""
    if not s.partner_il_url:
        raise netguard.FetchError("not_found")
    _final, status, body = netguard.get(
        s.partner_il_url,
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
