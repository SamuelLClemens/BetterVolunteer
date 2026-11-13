"""Near-me for volunteer days and pledged businesses (slice N2): the same bounded, one-country query as `search.near`, for upcoming published days (filtered by cause, nearest first) and for live Perks pledges (nearest first). A box on the venue's pin cuts the candidates before the exact distance is worked out; nothing about the visitor is read, kept or logged."""

from dataclasses import dataclass
from math import cos, radians

from django.db.models import Exists, ExpressionWrapper, F, FloatField, OuterRef
from django.utils import timezone

from apps.events.models import Event, EventCause
from apps.rewards.models import Pledge

from . import config, places
from .models import OrgCause
from .search import Result


@dataclass
class Item:
    """One day or one pledged business in the list: where it is, how far away, and a line of text."""

    title: str
    url: str
    org: str
    place: str
    lat: float
    lng: float
    km: float | None = None
    when: object = None  # a day's start, in the venue's clock
    note: str = ""  # a pledge's category and discount
    away: str = ""


def _flat(model_lat, model_lng, origin):
    squeeze = cos(radians(origin.latitude))
    return ExpressionWrapper(
        (F(model_lat) - origin.latitude) ** 2 + ((F(model_lng) - origin.longitude) * squeeze) ** 2,
        output_field=FloatField(),
    )


def _measure(rows, origin, radius_km, point):
    pairs = sorted(
        (places.distance_km(origin.latitude, origin.longitude, *point(row)), row.pk, row)
        for row in rows
    )
    return [(km, row) for km, _pk, row in pairs if km <= radius_km]


def _day_item(row, km=None):
    return Item(
        row.title,
        row.get_absolute_url(),
        row.org.name,
        row.city,
        float(row.latitude),
        float(row.longitude),
        km,
        when=row.local_start,
    )


def _day_rows(country, cause):
    found = Event.objects.filter(
        status="published",
        ends_at__gt=timezone.now(),
        country=country,
        org__status="approved",
        org__country=country,
        private_site=False,  # a private site's pin never reaches a map (OP1)
        remote=False,
    ).select_related("org")
    if cause:
        found = found.filter(
            Exists(EventCause.objects.filter(event=OuterRef("pk"), cause=cause))
            | Exists(OrgCause.objects.filter(org=OuterRef("org_id"), cause=cause))
        )
    return found


def days(country, cause, origin=None, radius_km=0):
    """Upcoming days of one country on one cause: nearest first from a typed place, otherwise soonest first (each carries its pin so the page can sort by the browser's position)."""
    cap, limit = config.settings().max_candidates, config.settings().max_results
    found = _day_rows(country, cause)
    if origin is None:
        rows = list(found.order_by("starts_at", "id")[: cap + 1])
        items = [_day_item(row) for row in rows[:cap]]
        return Result(items, len(items), len(items), capped=len(rows) > cap)
    south, north, west, east = places.box(origin.latitude, origin.longitude, radius_km)
    rows = list(
        found.filter(latitude__range=(south, north), longitude__range=(west, east)).order_by(
            _flat("latitude", "longitude", origin), "starts_at"
        )[:cap]
    )
    inside = _measure(rows, origin, radius_km, lambda r: (float(r.latitude), float(r.longitude)))
    return Result(
        [_day_item(row, km) for km, row in inside[:limit]],
        len(inside),
        len(rows),
        len(inside) > limit,
    )


def _pledge_item(row, km=None):
    return Item(
        row.org.name,
        row.org.get_absolute_url(),
        row.org.name,
        row.address,
        float(row.latitude),
        float(row.longitude),
        km,
        note=f"{row.category_label} · {row.discount_text}",
    )


def perks(country, origin=None, radius_km=0):
    """Live pledges of approved businesses of one country: nearest first from a typed place, otherwise by name."""
    cap, limit = config.settings().max_candidates, config.settings().max_results
    found = Pledge.objects.filter(
        ended_at__isnull=True, org__status="approved", org__country=country
    ).select_related("org")
    if origin is None:
        rows = list(found.order_by("org__name", "pk")[: cap + 1])
        items = [_pledge_item(row) for row in rows[:cap]]
        return Result(items, len(items), len(items), capped=len(rows) > cap)
    south, north, west, east = places.box(origin.latitude, origin.longitude, radius_km)
    rows = list(
        found.filter(latitude__range=(south, north), longitude__range=(west, east)).order_by(
            _flat("latitude", "longitude", origin), "pk"
        )[:cap]
    )
    inside = _measure(rows, origin, radius_km, lambda r: (float(r.latitude), float(r.longitude)))
    return Result(
        [_pledge_item(row, km) for km, row in inside[:limit]],
        len(inside),
        len(rows),
        len(inside) > limit,
    )
