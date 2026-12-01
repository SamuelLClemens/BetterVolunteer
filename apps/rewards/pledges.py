"""The business pledge (G3): who may take it, what it records, and which pledged businesses Perks near me lists (approved businesses with a pledge that has not ended)."""

from dataclasses import dataclass

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core import markets
from apps.orgs import services as orgs

from . import perkdata
from .catalog import base
from .models import Pledge

MAX_SHOWN = 100  # Perks lists at most this many; the filters narrow the rest


def may_pledge(user, org):
    """Owners and admins of a business that is waiting for approval or approved (the pledge is saved at once and shows once the business is approved)."""
    return (
        org.kind == "business"
        and org.status in ("pending", "approved")
        and orgs.may_edit(orgs.role_of(user, org))
    )


def current(org):
    """The business's pledge, live or ended, or None."""
    return Pledge.objects.filter(org=org).first()


def take(user, org, *, category, address, latitude, longitude):
    """Take the pledge, or change the shop details of a live one (the terms and their date stay as accepted). Retaking an ended pledge accepts the terms again at the current base discount."""
    if not may_pledge(user, org):
        raise orgs.RuleError(_("Only an owner or admin of a business can take the pledge."))
    if not perkdata.valid(category):
        raise orgs.RuleError(_("Pick what your business sells."))
    details = {
        "category": category,
        "address": address.strip(),
        "latitude": latitude,
        "longitude": longitude,
    }
    with transaction.atomic():
        pledge = Pledge.objects.select_for_update().filter(org=org).first()
        if pledge is None:
            return Pledge.objects.create(
                org=org, discount_percent=base().discount, accepted_by=user, **details
            )
        for name, value in details.items():
            setattr(pledge, name, value)
        if not pledge.live:
            pledge.discount_percent, pledge.accepted_by = base().discount, user
            pledge.accepted_at, pledge.ended_at = timezone.now(), None
        pledge.save()
        return pledge


def end(user, org):
    """End the pledge: the business leaves Perks and Scan stops, while the redemptions already recorded stay."""
    if org.kind != "business" or not orgs.may_edit(orgs.role_of(user, org)):
        raise orgs.RuleError(_("Only an owner or admin of a business can end the pledge."))
    pledge = current(org)
    if pledge is None or not pledge.live:
        raise orgs.RuleError(_("There is no pledge to end."))
    pledge.ended_at = timezone.now()
    pledge.save(update_fields=["ended_at"])
    return pledge


def listed():
    """The pledges Perks near me shows: approved businesses whose pledge is live, by name."""
    return Pledge.objects.filter(
        org__kind="business", org__status="approved", ended_at__isnull=True
    ).select_related("org")


def live_count(country):
    """How many pledged businesses in one country Perks near me lists: the launch gate of the Perks tab (apps/core/launch.py)."""
    return listed().filter(org__country=country).count()


@dataclass(frozen=True)
class Perks:
    """The result of one Perks search."""

    pledges: list
    total: int
    known: bool  # any business is listed at all (before the filters)
    active: bool  # a filter is applied

    @property
    def capped(self):
        return self.total > len(self.pledges)


def search(params, country=None):
    """Filter the listed pledges by `category` and `place` (a city or part of the address); a bad value is ignored. With `country`, only that market's businesses are listed (slice L5a), and "known" means one of them is."""
    found = listed()
    found = found.filter(org__country=country or markets.default_market())  # never both (M1)
    known = found.exists()
    category = params.get("category", "")
    place = params.get("place", "").strip()[:80]
    if perkdata.valid(category):
        found = found.filter(category=category)
    else:
        category = ""
    if place:
        found = found.filter(Q(org__city__icontains=place) | Q(address__icontains=place))
    return Perks(list(found[:MAX_SHOWN]), found.count(), known, bool(category or place))
