"""Refresh a calendar feed: fetch it safely, read it, store the days that are open to people, mark the ones the source dropped, and expire old rows. Writes only external_* rows; stores no raw payload."""

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import config, icsparse, netguard, nps
from .models import ExternalDay, ExternalSource

logger = logging.getLogger(__name__)
KEEP_AFTER_LAST_SEEN = timedelta(days=7)


def _decode(body):
    text = body.decode("utf-8-sig", errors="replace")
    if not text.lstrip().upper().startswith("BEGIN:VCALENDAR"):
        raise netguard.FetchError("not_calendar")
    return text


def _store(source, parsed, now):
    """Upsert the parsed days (soonest first, up to the cap) and withdraw the active days the source no longer lists."""
    s = config.settings()
    seen = set()
    for day in parsed.days[: s.max_active_days]:
        seen.add(day.external_id)
        expires = min(
            (day.ends_at or day.starts_at) + timedelta(days=1), now + KEEP_AFTER_LAST_SEEN
        )
        fields = {
            "title": day.title,
            "summary": day.summary,
            "place": day.place,
            "starts_at": day.starts_at,
            "ends_at": day.ends_at,
            "timezone": day.timezone,
            "all_day": day.all_day,
            "time_note": getattr(day, "time_note", ""),
            "local_date": day.local_date,
            "original_url": day.url,
            "content_hash": day.content(),
            "last_seen_at": now,
            "expires_at": expires,
        }
        row, made = ExternalDay.objects.get_or_create(
            source=source, external_id=day.external_id, defaults=fields
        )
        if made:
            continue
        if row.status in ("hidden", "removal_requested"):  # staff's decision stands
            ExternalDay.objects.filter(pk=row.pk).update(last_seen_at=now)
            continue
        for name, value in fields.items():
            setattr(row, name, value)
        row.status = "active"
        row.save()
    stale = source.days.filter(status="active").exclude(external_id__in=seen)
    stale.update(status="withdrawn")
    return len(seen)


def refresh(source, now=None):
    """Read one source now. Returns its short result code ("ok" or an error code); a failure keeps the days already stored (they expire by their own dates)."""
    now = now or timezone.now()
    source.last_try_at = now
    try:
        market = source.country
        if market not in icsparse.FALLBACK_ZONES:
            raise netguard.FetchError(
                "no_market"
            )  # the site has two markets: another country is never listed
        s = config.settings()
        if source.provider == "nps":
            if market != nps.MARKET:
                raise netguard.FetchError("no_market")
            parsed = nps.fetch_days(now, s)
        else:
            parsed = icsparse.parse(
                _decode(netguard.fetch(source.url)),
                market,
                now,
                horizon_days=s.horizon_days,
                max_events=s.max_events,
                max_instances=s.max_instances_per_event,
            )
        with transaction.atomic():
            source.last_count = _store(source, parsed, now)
        source.last_ok_at, source.last_error, source.failures = now, "", 0
        code = "ok"
    except netguard.FetchError as error:
        source.last_error, code = error.code, error.code
        source.failures = min(source.failures + 1, 250)
    except Exception:  # a bug or odd input must not stop the other feeds
        logger.exception("Feed %s failed", source.pk)
        source.last_error, code = "error", "error"
        source.failures = min(source.failures + 1, 250)
    source.save(update_fields=["last_try_at", "last_ok_at", "last_error", "last_count", "failures"])
    return code


def provider_sources():
    """The public-data sources whose switch is on, made on first use (one row each: US National Park Service)."""
    rows = []
    for name in config.providers_on():
        row, _ = ExternalSource.objects.get_or_create(
            provider=name,
            defaults={"url": nps.API, "market": nps.MARKET, "label": nps.LABEL},
        )
        rows.append(row)
    return rows


def due(now=None):
    """Sources to refresh in the daily run: enabled and not tried within the refresh interval; an organisation's calendar only while R1b is on and the organisation is approved, a public-data source only while its own switch is on."""
    now = now or timezone.now()
    cutoff = now - timedelta(hours=config.settings().refresh_hours)
    sources = provider_sources()
    if config.enabled():
        sources += ExternalSource.objects.filter(
            enabled=True, provider="", org__status="approved"
        ).select_related("org")
    return sorted(
        (s for s in sources if s.enabled and (s.last_try_at is None or s.last_try_at <= cutoff)),
        key=lambda s: (s.last_try_at is not None, s.last_try_at or now, s.id),
    )


def clean_up(now=None):
    """Delete rows 30 days after they expired or were withdrawn. Returns how many."""
    now = now or timezone.now()
    gone = now - timedelta(days=config.settings().delete_after_days)
    return ExternalDay.objects.filter(expires_at__lt=gone).delete()[0]


def run_all(now=None):
    """The daily run: refresh each due source, then clean up. Returns {code: count}."""
    results = {}
    for source in due(now):
        code = refresh(source, now)
        results[code] = results.get(code, 0) + 1
    results["deleted"] = clean_up(now)
    return results
