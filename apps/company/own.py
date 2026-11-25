"""What a colleague sees about themselves on their own page (slice BZ2): their own verified hours this year against the paid volunteer hours the business states, and what their counted hours add to the grant pledge. It is their own data, shown only to them; the business never sees it."""

from datetime import date
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from apps.bizpage.report import money
from apps.hours.models import HourEntry

from . import config, goals
from .counts import MINOR_UNITS, counted
from .models import Grant


def summary(place, now=None):
    """The colleague's own figures: minutes this year, the stated paid hours, minutes counted for the team since they ticked, and the grant those add up to."""
    today = timezone.localdate(now)
    business = place.business
    year = (
        HourEntry.objects.filter(
            user=place.member,
            status="verified",
            worked_on__gte=date(today.year, 1, 1),
            worked_on__lte=today,
            org__country=business.country,
        ).aggregate(total=Sum("minutes"))["total"]
        or 0
    )
    mine = {
        "year_minutes": year,
        "vto_hours": goals.time_off(business),
        "counted_minutes": 0,
        "pledged": "",
    }
    if place.counting_since is None:
        return mine
    own = counted(business, place.counting_since, today).filter(user=place.member)
    mine["counted_minutes"] = own.aggregate(total=Sum("minutes"))["total"] or 0
    if config.settings().grants_enabled:
        total, currency = Decimal(0), ""
        for grant in Grant.objects.filter(business=business, started_on__lte=today).filter(
            Q(ended_on__isnull=True) | Q(ended_on__gte=place.counting_since)
        ):
            low, high = (
                max(place.counting_since, grant.started_on),
                min(today, grant.ended_on or today),
            )
            minutes = (
                counted(business, low, high)
                .filter(user=place.member)
                .aggregate(total=Sum("minutes"))["total"]
                or 0
            )
            total += Decimal(grant.per_hour) * minutes / 60 / MINOR_UNITS
            currency = grant.currency
        mine["pledged"] = money(total, currency) if currency else ""
    return mine
