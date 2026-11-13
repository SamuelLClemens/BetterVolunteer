"""Sponsored slots: choose one sponsor for a placement and count the draw. The market comes from the visitor's market (markets.of), the cause from the page, and the count is per sponsor, placement and day only. Nothing about the visitor is stored, set in a cookie or sent to anyone."""

from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import markets

from . import adfree, config
from .models import PLACEMENTS, Sponsor, SponsorDay

KEYS = tuple(key for key, _label in PLACEMENTS)


def visible(request, placement, causes=()):
    """The sponsor to show in this slot, or None. None while ads are OFF, for a placement that does not exist, and for an ad-free member."""
    if not config.switches().ads_enabled or placement not in KEYS:
        return None
    user = request.user
    if user.is_authenticated and adfree.is_ad_free(user):
        return None
    return pick(markets.of(request), placement, causes, timezone.localdate())


def pick(market, placement, causes, today):
    """A sponsor live today in this market and placement. Among those, the one drawn least today goes first, so the slots rotate; a sponsor with causes shows only where one of them is on the page."""
    rows = (
        Sponsor.objects.filter(
            active=True,
            market=market,
            starts_on__lte=today,
            ends_on__gte=today,
            **{f"on_{placement}": True},
        )
        .annotate(
            drawn=Coalesce(
                Sum("days__shown", filter=Q(days__placement=placement, days__day=today)), 0
            )
        )
        .order_by("drawn", "id")
    )
    wanted = set(causes)
    for sponsor in rows:
        mine = set(sponsor.cause_slugs())
        if not mine or (wanted and mine & wanted):
            return sponsor
    return None


def count(sponsor, placement, today=None):
    """Add one draw to the day's count for this sponsor and placement."""
    row, _created = SponsorDay.objects.get_or_create(
        sponsor=sponsor, placement=placement, day=today or timezone.localdate()
    )
    SponsorDay.objects.filter(pk=row.pk).update(shown=F("shown") + 1)
