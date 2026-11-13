"""The Find query for opportunities, done in the database so that it stays quick at ten thousand upcoming opportunities: one market's published, upcoming days of approved nonprofits (the M1 rule), narrowed by each filter. A filter is one `Q` per value (`value_q`), so the same piece narrows the list and counts its values. Times of day, weekdays and dates are read on the venue's own clock, one condition per time zone in use."""

from datetime import timedelta
from math import cos, radians
from zoneinfo import ZoneInfo

from django.db.models import (
    DurationField,
    Exists,
    ExpressionWrapper,
    F,
    FloatField,
    OuterRef,
    Q,
)
from django.db.models.functions import ExtractHour, ExtractIsoWeekDay, TruncDate
from django.db.models.lookups import GreaterThan, GreaterThanOrEqual, In, LessThan, LessThanOrEqual
from django.utils import timezone

from apps.events.models import Event, EventCause, RoleSkill
from apps.nearme import places

from . import config

KM_PER_DEGREE = 111.195
HOURS = {"morning": (0, 12), "afternoon": (12, 17), "evening": (17, 24)}
LENGTH_LIMITS = {
    "short": (None, 2),
    "half": (2, 4),
    "long": (4, None),
}  # hours; the calendar's own cut-offs


def base(market, upcoming=True, cancelled=False):
    """Published, upcoming days of approved nonprofits of one country: the whole of what the list may show. The Month view also shows past days and cancelled ones (a cancelled day stays on its date, marked, so people who joined see it)."""
    # the venue's country, as Explore and the old calendar read it (an organisation of one country may post a day in another)
    rows = Event.objects.filter(country=market, org__status="approved")
    if upcoming:
        rows = rows.filter(ends_at__gt=timezone.now())
    return rows if cancelled else rows.filter(status="published")


class Scope:
    """One request's market and the time zones its opportunities use (looked up once)."""

    def __init__(self, market):
        self.market = market
        self._zones = None

    @property
    def zones(self):
        if self._zones is None:
            rows = base(self.market).order_by().values_list("timezone", flat=True).distinct()
            self._zones = sorted(set(rows))
        return self._zones

    def local(self, make):
        """A condition on the venue's clock, as one Q for every zone in use (and none at all when nothing is listed)."""
        found = Q(pk__in=[])
        for name in self.zones:
            found |= Q(timezone=name) & Q(make(ZoneInfo(name)))
        return found & Q(ongoing=False)  # an ongoing role has no day or time to match


def box_circle(place, radius_km):
    """Points inside a radius of a typed place, for a table with `latitude` and `longitude`: a box (so an index can help) and a flat-map circle."""
    south, north, west, east = places.box(place.latitude, place.longitude, radius_km)
    squeeze = cos(radians(place.latitude))
    flat = ExpressionWrapper(
        (F("latitude") - place.latitude) ** 2 + ((F("longitude") - place.longitude) * squeeze) ** 2,
        output_field=FloatField(),
    )
    degrees = radius_km / KM_PER_DEGREE
    return Q(latitude__range=(south, north), longitude__range=(west, east)) & Q(
        LessThanOrEqual(flat, degrees**2)
    )


def _circle(place, radius_km):
    """The same for opportunities: online days (no real pin) are never inside."""
    return box_circle(place, radius_km) & Q(remote=False)


def flat_distance(place):
    squeeze = cos(radians(place.latitude))
    return ExpressionWrapper(
        (F("latitude") - place.latitude) ** 2 + ((F("longitude") - place.longitude) * squeeze) ** 2,
        output_field=FloatField(),
    )


def value_q(find, scope, name, value):
    """The Q for one value of one filter."""
    if name == "cause":
        return Q(Exists(EventCause.objects.filter(event=OuterRef("pk"), cause__in=[value])))
    if name == "skill":
        return Q(Exists(RoleSkill.objects.filter(role__event=OuterRef("pk"), skill__in=[value])))
    if name == "good":
        return Q(good_for__contains=f",{value},")
    if name == "lang":
        return Q(spoken__contains=f",{value},")
    if name == "online":
        return Q(remote=True)
    if name == "need":
        return Q(need=value)
    if name == "commit":
        if value == "ongoing":
            return Q(ongoing=True)
        again = Event.objects.filter(
            org=OuterRef("org"),
            title=OuterRef("title"),
            ends_at__gt=timezone.now(),
            status="published",
        ).exclude(pk=OuterRef("pk"))
        return Q(ongoing=False) & (Q(Exists(again)) if value == "repeating" else ~Q(Exists(again)))
    if name == "length":
        low, high = LENGTH_LIMITS[value]
        span = ExpressionWrapper(F("ends_at") - F("starts_at"), output_field=DurationField())
        found = Q(ongoing=False)
        if low is not None:
            found &= Q(GreaterThan(span, timedelta(hours=low)))
        if high is not None:
            found &= Q(LessThanOrEqual(span, timedelta(hours=high)))
        return found
    if name == "part":
        low, high = HOURS[value]
        return scope.local(
            lambda tz: (
                Q(GreaterThanOrEqual(ExtractHour("starts_at", tzinfo=tz), low))
                & Q(LessThan(ExtractHour("starts_at", tzinfo=tz), high))
            )
        )
    if name == "dow":
        weekend = list(config.settings().weekend.get(find.market, (6, 7)))
        days = weekend if value == "weekend" else [d for d in range(1, 8) if d not in weekend]
        return scope.local(lambda tz: Q(In(ExtractIsoWeekDay("starts_at", tzinfo=tz), days)))
    if name in ("from", "to"):
        day = find.date_from if name == "from" else find.date_to
        if name == "from":
            return scope.local(
                lambda tz: Q(GreaterThanOrEqual(TruncDate("starts_at", tzinfo=tz), day))
            )
        return scope.local(lambda tz: Q(LessThanOrEqual(TruncDate("starts_at", tzinfo=tz), day)))
    raise ValueError(name)


def apply(rows, find, scope, skip=()):
    """The rows narrowed by every filter in use except the names in `skip` (a facet's own filter is skipped when its values are counted). Several values of cause, skill and language mean any of them; several Good for values mean all of them."""
    for name in ("cause", "skill", "lang"):
        values = getattr(find, name)
        if values and name not in skip:
            joined = Q(pk__in=[])
            for value in values:
                joined |= value_q(find, scope, name, value)
            rows = rows.filter(joined)
    if find.good and "good" not in skip:
        for value in find.good:
            rows = rows.filter(value_q(find, scope, "good", value))
    for name in ("commit", "length", "need", "part", "dow"):
        value = getattr(find, name)
        if value and name not in skip:
            rows = rows.filter(value_q(find, scope, name, value))
    if find.date_from and "from" not in skip:
        rows = rows.filter(value_q(find, scope, "from", None))
    if find.date_to and "to" not in skip:
        rows = rows.filter(value_q(find, scope, "to", None))
    if find.online and "online" not in skip:
        rows = rows.filter(value_q(find, scope, "online", True))
    elif find.near_on and "near" not in skip:
        rows = rows.filter(_circle(find.place, find.radius_km))
    return rows


def order(rows, find):
    """Nearest first from a typed place, otherwise soonest first; ongoing roles come after the dated days."""
    if find.near_on:
        return rows.order_by(flat_distance(find.place), "starts_at", "id")
    return rows.order_by("ongoing", "starts_at", "id")
