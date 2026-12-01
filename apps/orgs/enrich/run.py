"""Fills one `Enrichment` row from the free sources (R3): `enrich` is the one entry point the first open of a page and the batch command both call. A claiming owner's words and pictures are never overwritten, and a hidden row is never touched."""

import logging
from datetime import timedelta
from urllib.parse import urlsplit

from django.core.cache import cache
from django.utils import timezone

from apps.media import services as media
from apps.media.encode import ImageError

from ..models import Enrichment
from . import clean, sources
from .config import settings
from .site import Visit

log = logging.getLogger(__name__)
KEPT = "-"  # `images_from` of a row whose owner removed the copied pictures: they are never fetched again


def _merge(row, found, names, country):
    """Put cleaned values into empty slots only (a value already there, from an earlier source or from a batch, stays). The one exception: a lone NTEE category line in `programs` is replaced by real program names from a later batch."""

    def fill(field, value):
        if value and not getattr(row, field):
            setattr(row, field, value)

    fill("mission", clean.mission(found.get("mission", ""), 1000, names))
    fill("address", clean.address(found.get("address", ""), names))
    fill("phone", clean.phone(found.get("phone", ""), country))
    fill("email", clean.email(found.get("email", "")))
    fill("website", clean.website(found.get("website", "")))
    if found.get("programs"):
        lone_category = len(row.programs) == 1 and row.programs[0] in sources.NTEE.values()
        lines = [clean.text(p, 140, names) for p in found["programs"] if p]
        lines = [p for p in lines if p][:6]
        real = [p for p in lines if p not in sources.NTEE.values()]
        if not row.programs or (lone_category and real):
            row.programs = lines if not row.programs else real
    if found.get("revenue") and not row.revenue:
        row.revenue = int(found["revenue"])


def _images(row, visit, found):
    """Copy the logo and the cover the nonprofit's own homepage names, resized, into the private bucket; each slot only when it is empty."""
    cfg = settings()
    host = urlsplit(row.website).hostname or ""
    for slot, want, side, floor in (
        ("logo", "logo", cfg.logo_side, 64),
        ("cover", "cover", cfg.cover_side, 600),
    ):
        if getattr(row, slot) is not None or not found.get(want):
            continue
        data = visit.image(found[want], want, floor, side, cfg.image_max_bytes)
        if data is None:
            continue
        try:
            setattr(row, slot, media.accept_import(data, f"org_{slot}", side))
        except (ImageError, media.Unavailable):
            continue
        row.images_from = host


def enrich(country, identifier, name="", *, site=False, irs=None, timeout=None):
    """The row for one register entry after asking the sources, or None when a source did not answer (nothing is written then, so the next try is not blocked). `irs` is an already-read 990 (dict from `irs990.parse`); `site=True` also visits the nonprofit's own website."""
    row = Enrichment.objects.filter(country=country, identifier=identifier).first()
    if row is not None and row.hidden:
        return row
    row = row or Enrichment(country=country, identifier=identifier)
    names = name.split()
    used = []
    if country == "US":
        base = sources.propublica(identifier, timeout or 4)
        if base is None and not irs:
            return None
        found = (base or {}) | {k: v for k, v in (irs or {}).items() if v}
        if irs:
            used.append("irs990")
        if base:
            used.append("propublica")
    elif country == "IL":
        found = sources.amuta(identifier, timeout or 4)
        if found is None:
            return None
        used.append("datagov") if found else None
    else:
        return None
    _merge(row, found, names, country)
    if site and settings().website_images and row.website and row.images_from != KEPT:
        visit = Visit()
        front = visit.front_page(row.website)
        if front:
            used.append("website")
            _merge(
                row,
                {k: front[k] for k in ("phone", "email")}
                | {"mission": clean.text(front["description"], 600)},
                names,
                country,
            )
            _images(row, visit, front)
    row.sources = ",".join(dict.fromkeys([*filter(None, row.sources.split(",")), *used]))
    row.state = (
        "ok"
        if (row.mission or row.address or row.phone or row.programs or row.logo_id)
        else "empty"
    )
    row.fetched_at = timezone.now()
    row.save()
    return row


def due(row):
    """True when a page should ask the sources again: no row yet, or an empty one older than `retry_days`."""
    if row is None:
        return True
    return (
        row.state == "empty"
        and not row.hidden
        and row.fetched_at < timezone.now() - timedelta(days=settings().retry_days)
    )


def allow_open_fetch():
    """The hourly cap on first-open requests to outside sources, shared by every worker through the cache table. False once `open_per_hour` is used up."""
    key = f"enrich-open-{timezone.now():%Y%m%d%H}"
    cache.add(key, 0, 3700)
    try:
        return cache.incr(key) <= settings().open_per_hour
    except ValueError:
        return False
