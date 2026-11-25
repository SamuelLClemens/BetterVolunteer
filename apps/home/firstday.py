"""Pick your first day (slice L9): the open days in a new member's market, their own city first, or nothing, in which case the page promises to tell them when a day opens."""

from django.db.models import Case, Count, IntegerField, Q, When
from django.utils import timezone

from apps.crews import holds
from apps.events.models import Event

SHOWN = 3


def days_for(user, market):
    """Up to `SHOWN` upcoming open days with room, in the member's country (the one they joined from; else the visitor's market, M1), days in their city first, then the soonest."""
    country = user.country or market
    city = (user.city or "").strip()
    here = Q(city__iexact=city) if city else Q(pk__in=[])
    days = holds.annotate_held(
        Event.objects.filter(
            org__status="approved", status="published", ends_at__gt=timezone.now(), country=country
        )
        .exclude(signups__user=user)
        .annotate(
            taken=Count("signups"),
            near=Case(When(here, then=0), default=1, output_field=IntegerField()),
        )
        .select_related("org")
        .order_by("near", "starts_at", "id")
    )[: SHOWN * 3]
    return [day for day in days if not day.is_full][:SHOWN]
