"""Refresh a calendar feed: fetch it safely, read it, store the days that are open to people, mark the ones the source dropped, and expire old rows. Writes only external_* rows; stores no raw payload."""

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import config, icsparse, matching, netguard, providers
from .models import ExternalDay, ExternalSource

logger = logging.getLogger(__name__)
KEEP_AFTER_LAST_SEEN = timedelta(days=7)
GRACE = timedelta(days=3)  # a public-data entry outlives one late or failed weekly read


def keep_after_last_seen(source):
    """How long an entry stays once its source stops confirming it: a week for a daily calendar, the read interval plus a grace for a weekly public source."""
    if source.provider:
        return timedelta(hours=config.settings().provider_refresh_hours) + GRACE
    return KEEP_AFTER_LAST_SEEN


def blurb(org_name, city, label):
    """One line in our own words, made only from the entry's facts (never the source's description)."""
    if org_name and city:
        line = f"A volunteer day with {org_name} in {city}."
    elif org_name:
        line = f"A volunteer day with {org_name}."
    else:
        line = f"A volunteer day listed by {label}."
    return line if len(line) <= 160 else line[:159].rstrip() + "…"


def _decode(body):
    text = body.decode("utf-8-sig", errors="replace")
    if not text.lstrip().upper().startswith("BEGIN:VCALENDAR"):
        raise netguard.FetchError("not_calendar")
    return text


def _store(source, parsed, now):
    """Upsert the parsed days (soonest first, up to the cap) and withdraw the active days the source no longer lists."""
    s = config.settings()
    public = bool(source.provider)
    names = matching.directory(source.country) if public else {}
    keep = keep_after_last_seen(source)
    seen = set()
    for day in parsed.days[: s.max_active_days]:
        seen.add(day.external_id)
        expires = min((day.ends_at or day.starts_at) + timedelta(days=1), now + keep)
        org_name = matching.scrub(day.org_name)[:120] if public else ""
        city = matching.scrub(day.city)[:80]
        fields = {
            "title": matching.scrub(day.title)[:120] or "Volunteer day",
            "summary": ""
            if public
            else matching.plain(day.summary),  # a public source's own text is never kept
            "place": matching.scrub(day.place)[:150],
            "org_name": org_name,
            "organization_id": names.get(matching.fold(org_name)) if org_name else None,
            "city": city,
            "blurb": blurb(org_name, city, source.display_name) if public else "",
            "starts_at": day.starts_at,
            "ends_at": day.ends_at,
            "timezone": day.timezone,
            "all_day": day.all_day,
            "time_note": day.time_note,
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
        if source.provider:
            provider = providers.get(source.provider)
            if provider is None or market != provider.market:
                raise netguard.FetchError("no_market")
            parsed = provider.fetch_days(now, s)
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
    """The public-data sources whose switch is on and whose market this deploy serves, made on first use (one row each; apps/external/providers.py)."""
    rows = []
    for name in config.providers_on():
        p = providers.get(name)
        row, _ = ExternalSource.objects.get_or_create(
            provider=name, defaults={"url": p.api, "market": p.market, "label": p.label}
        )
        rows.append(row)
    return rows


def _due(source, now, cutoff, weekly):
    """A calendar is due after the refresh interval; a public source after a week since its last good read, retried daily after a failure."""
    if not source.enabled:
        return False
    if source.last_try_at is not None and source.last_try_at > cutoff:
        return False
    return not source.provider or source.last_ok_at is None or source.last_ok_at <= weekly


def due(now=None, force=False):
    """Sources to refresh in the daily run: enabled and not tried within the refresh interval (a public source: about once a week); an organisation's calendar only while R1b is on and the organisation is approved, a public-data source only while its own switch is on. `force` reads every public source now (by hand, for a check)."""
    now = now or timezone.now()
    s = config.settings()
    cutoff = now - timedelta(hours=s.refresh_hours)
    weekly = now - timedelta(hours=s.provider_refresh_hours)
    sources = provider_sources()
    if config.enabled():
        sources += ExternalSource.objects.filter(
            enabled=True, provider="", org__status="approved"
        ).select_related("org")
    return sorted(
        (
            x
            for x in sources
            if (force and x.provider and x.enabled) or _due(x, now, cutoff, weekly)
        ),
        key=lambda s: (s.last_try_at is not None, s.last_try_at or now, s.id),
    )


def clean_up(now=None):
    """Delete rows 30 days after they expired or were withdrawn. Returns how many."""
    now = now or timezone.now()
    gone = now - timedelta(days=config.settings().delete_after_days)
    return ExternalDay.objects.filter(expires_at__lt=gone).delete()[0]


def run_all(now=None, force=False):
    """The daily run: refresh each due source, then clean up. Returns {code: count}."""
    results = {}
    for source in due(now, force):
        code = refresh(source, now)
        results[code] = results.get(code, 0) + 1
    results["deleted"] = clean_up(now)
    return results
