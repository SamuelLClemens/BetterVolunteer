"""The near-me query: approved nonprofits of ONE country (M1), by cause and by distance from a typed place, each with its logo, causes and next upcoming day. At most `max_results` are returned and every step is bounded: a box on the indexed point cuts the candidates, the exact distance is worked out only for those."""

from dataclasses import dataclass, field
from math import cos, radians

from django.db.models import Exists, ExpressionWrapper, F, FloatField, OuterRef
from django.urls import reverse
from django.utils import timezone

from apps.events import causes as cause_names
from apps.events.models import Event, EventCause
from apps.orgs.enrich import show
from apps.orgs.models import Enrichment, Organization, RegistryClaim

from . import config, places
from .models import OrgCause, OrgPlace

KM_PER_MILE = 1.609344


@dataclass
class Card:
    org: Organization
    lat: float | None
    lng: float | None
    km: float | None = None
    logo: str = ""
    causes: list = field(default_factory=list)
    day: Event | None = None


@dataclass
class Result:
    cards: list
    total: int  # how many matched before the cap
    candidates: int  # how many were looked at (the list a browser sorts itself holds this many)
    capped: bool = False


def _upcoming_days():
    return Event.objects.filter(
        status="published", ends_at__gt=timezone.now(), private_site=False, remote=False
    )


def _base(country, cause):
    """OrgPlace rows of approved nonprofits in one country, narrowed to a cause the nonprofit chose or one of its upcoming days serves."""
    found = OrgPlace.objects.filter(
        country=country, org__status="approved", org__kind="nonprofit", org__country=country
    )
    chosen = (
        [cause] if cause and isinstance(cause, str) else list(cause or [])
    )  # FD1: several causes mean any of them
    if chosen:
        days = EventCause.objects.filter(
            cause__in=chosen, event__org=OuterRef("org_id"), event__in=_upcoming_days()
        )
        found = found.filter(
            Exists(OrgCause.objects.filter(org=OuterRef("org_id"), cause__in=chosen)) | Exists(days)
        )
    return found


def _fill(cards, country):
    """Logos, causes and the next day for the cards in a fixed number of queries (4)."""
    ids = [card.org.pk for card in cards]
    logos = {}
    if show.settings().show:
        claims = RegistryClaim.objects.filter(org_id__in=ids, state="matched", country=country)
        by_number = {claim.identifier: claim.org_id for claim in claims}
        rows = Enrichment.objects.filter(
            country=country, identifier__in=list(by_number), hidden=False
        ).select_related("logo")
        logos = {by_number[row.identifier]: show._url(row.logo) for row in rows}
    chosen, soon = {}, {}
    for row in OrgCause.objects.filter(org_id__in=ids).order_by("cause"):
        chosen.setdefault(row.org_id, []).append(row.cause)
    firsts = (
        _upcoming_days()
        .filter(org_id__in=ids, org__country=country)
        .order_by("org_id", "starts_at")
    )
    for day in firsts:
        soon.setdefault(day.org_id, day)
    for card in cards:
        card.logo = logos.get(card.org.pk, "")
        card.causes = [str(cause_names.label(slug)) for slug in chosen.get(card.org.pk, [])]
        card.causes = [name for name in card.causes if name]
        card.day = soon.get(card.org.pk)


def _cards(rows, country):
    orgs = Organization.objects.in_bulk([row.org_id for row in rows])
    cards = [
        Card(orgs[row.org_id], row.latitude, row.longitude) for row in rows if row.org_id in orgs
    ]
    _fill(cards, country)
    return cards


def near(country, cause, origin, radius_km, limit=None):
    """Nonprofits within `radius_km` of a typed place, nearest first, capped. `origin` is a `places.Place`."""
    limit = limit or config.settings().max_results
    south, north, west, east = places.box(origin.latitude, origin.longitude, radius_km)
    squeeze = cos(
        radians(origin.latitude)
    )  # a degree of longitude is shorter away from the equator
    flat = (F("latitude") - origin.latitude) ** 2 + (
        (F("longitude") - origin.longitude) * squeeze
    ) ** 2
    rows = list(
        _base(country, cause)
        .filter(latitude__range=(south, north), longitude__range=(west, east))
        .order_by(
            ExpressionWrapper(flat, output_field=FloatField()), "org_id"
        )  # the nearest few hundred, by a flat-map distance; the exact one is worked out below
        .only("org_id", "latitude", "longitude")[: config.settings().max_candidates]
    )
    measured = sorted(
        (
            (
                places.distance_km(origin.latitude, origin.longitude, row.latitude, row.longitude),
                row,
            )
            for row in rows
        ),
        key=lambda pair: (pair[0], pair[1].org_id),
    )
    inside = [pair for pair in measured if pair[0] <= radius_km]
    cards = _cards([row for _km, row in inside[:limit]], country)
    for card, (km, _row) in zip(cards, inside[:limit], strict=False):
        card.km = km
    return Result(cards, len(inside), len(rows), capped=len(inside) > limit)


def anywhere(country, cause):
    """With no place given: the first `max_candidates` of the country's nonprofits (oldest first, an indexed order), shown by name. When the browser's position is used the page sorts these itself (the position never reaches the server), so each card carries its point."""
    cap = config.settings().max_candidates
    rows = list(_base(country, cause).select_related("org").order_by("org_id")[: cap + 1])
    capped = (
        len(rows) > cap
    )  # one more than the cap is read, so no count of the whole table is needed
    rows = sorted(rows[:cap], key=lambda row: (row.org.name.casefold(), row.org_id))
    return Result(_cards(rows, country), len(rows), len(rows), capped=capped)


def href(card):
    return reverse("orgs:page", kwargs={"org": card.org.slug})
