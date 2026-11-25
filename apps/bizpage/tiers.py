"""Badge tiers (slice BZ1; legal item 166, OFF): Supporter, Partner and Champion, worked out from rows already stored each time a page is drawn and kept nowhere. The rules are DRAFT numbers in data/business_page.json; only the label ever shows, never a count."""

from dataclasses import dataclass

from django.db.models import Count
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.benefits.models import Offer
from apps.rewards.models import Pledge, Redemption

from . import config

LABELS = {"supporter": _("Supporter"), "partner": _("Partner"), "champion": _("Champion")}


@dataclass(frozen=True)
class Tier:
    id: str
    rank: int  # 1 is the lowest tier

    @property
    def label(self):
        return str(LABELS[self.id])


def months_between(start, end):
    """Whole months from `start` to `end` (a month is full on the same day of the next month), never under 0."""
    months = (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day)
    return max(months, 0)


def of_many(businesses, now=None):
    """{business id: Tier} for the businesses whose pledge is live and who reach a tier. Empty while the switch is off or no rules are set, so no caller can show a tier by mistake. Three queries however many businesses."""
    current = config.settings()
    if not current.tiers_enabled or not current.tiers:
        return {}
    pledges = list(
        Pledge.objects.filter(org__in=businesses, ended_at__isnull=True).only(
            "id", "org_id", "accepted_at"
        )
    )
    if not pledges:
        return {}
    now = now or timezone.now()
    people = dict(
        Redemption.objects.filter(pledge__in=[p.pk for p in pledges], user__isnull=False)
        .order_by()
        .values_list("pledge")
        .annotate(n=Count("user", distinct=True))
    )
    offers = dict(
        Offer.objects.filter(business__in=[p.org_id for p in pledges], state="approved")
        .order_by()
        .values_list("business")
        .annotate(n=Count("pk"))
    )
    found = {}
    for pledge in pledges:
        months = months_between(pledge.accepted_at, now)
        reached = [
            rank
            for rank, rule in enumerate(current.tiers, 1)
            if months >= rule.months
            and people.get(pledge.pk, 0) >= rule.people
            and offers.get(pledge.org_id, 0) >= rule.offers
        ]
        if reached:
            found[pledge.org_id] = Tier(current.tiers[max(reached) - 1].id, max(reached))
    return found


def of(business, now=None):
    """The business's tier, or None."""
    return of_many([business], now).get(business.pk)
