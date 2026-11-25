"""Seed: growth numbers and sponsored items (BZ3): neighbours scan their card at Sunrise Cafe at chosen times, so its page shows new customers, a repeat rate, visits and a cost, with one figure under the floor and hidden; Corner Bookshop sponsors a Harvest Table day and the GivingTuesday quest, and Lakeside Inn has a draft for staff to switch on. Nothing here touches the benefit engine, so the Clock's results stay as they were."""

from datetime import timedelta

from django.utils import timezone

from apps.events.models import Event
from apps.orgs.models import Organization
from apps.rewards.models import Pledge, Redemption
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.sponsors.models import SponsoredItem

CREW = 24  # neighbours 1 to 24 are Sunrise Cafe's customers
THIS_SEASON = 15  # neighbours 1 to 15 first came 25 days ago; 16 to 24 first came 130 days ago and again 12 days ago
TYPED_TOTALS = 12  # the cashier typed a total of 20.00 for the first twelve first scans
BACK_AGAIN = 6  # neighbours 1 to 6 came a second time 8 days ago


def _scan(pledge, who, days_ago, token, cents=None):
    """One card scan `days_ago` days ago (written once: a second run adds nothing)."""
    row, made = Redemption.objects.get_or_create(
        pledge=pledge,
        user=who,
        token_issued=token,
        defaults={
            "discount_percent": pledge.discount_percent,
            "purchase_cents": cents,
            "currency": "USD" if cents is not None else "",
        },
    )
    if made:
        Redemption.objects.filter(pk=row.pk).update(
            created_at=timezone.now() - timedelta(days=days_ago)
        )


def _scans():
    cafe = Organization.objects.get(name="Sunrise Cafe", kind="business")
    pledge = Pledge.objects.get(org=cafe)
    for number in range(1, CREW + 1):
        who = helpers.user(f"neighbour{number:02d}")
        if number <= THIS_SEASON:
            _scan(pledge, who, 25, 1, 2000 if number <= TYPED_TOTALS else None)
        else:
            _scan(pledge, who, 130, 1)
            _scan(pledge, who, 12, 2)
        if number <= BACK_AGAIN:
            _scan(pledge, who, 8, 2)


def _sponsored():
    """Corner Bookshop sponsors a day (the nonprofit agreed) and a quest; Lakeside Inn's request for the other day waits for staff."""
    food = Organization.objects.get(name="Harvest Table Food Bank")
    bookshop = Organization.objects.get(name="Corner Bookshop", kind="business")
    inn = Organization.objects.get(name="Lakeside Inn", kind="business")
    today = timezone.localdate()
    dates = {"starts_on": today - timedelta(days=30), "ends_on": today + timedelta(days=365)}
    pack = Event.objects.get(org=food, title="Sort and pack donations")
    lunch = Event.objects.get(org=food, title="Serve lunch")
    SponsoredItem.objects.get_or_create(
        kind="day",
        event=pack,
        active=True,
        defaults={"business": bookshop, "host_agreed": True, **dates},
    )
    SponsoredItem.objects.get_or_create(
        kind="quest",
        quest="giving-tuesday",
        active=True,
        defaults={"business": bookshop, "host_agreed": False, **dates},
    )
    SponsoredItem.objects.get_or_create(
        kind="day",
        event=lunch,
        active=False,
        defaults={"business": inn, "host_agreed": False, **dates},
    )


@seed("growth numbers and sponsored items", order=68)
def growth_and_sponsors():
    _scans()
    _sponsored()
