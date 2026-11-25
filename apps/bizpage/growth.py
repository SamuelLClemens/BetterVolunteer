"""Growth numbers for a business's team (slice BZ3; legal item 168, OFF): who used a perk lately, new or returning, how often, and what the perks cost. Counted from rows already stored, the card scans (`Redemption`) and the benefit ledger (`LedgerEntry`); nothing new is tracked. This module returns plain numbers; `report.py` decides what may be shown (no figure under 10 people)."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from django.db.models import BigIntegerField, Count, F, Min, Q, Sum
from django.db.models.functions import Cast
from django.utils import timezone

from apps.benefits.models import LedgerEntry
from apps.rewards.models import Redemption
from apps.rewards.scan import CURRENCY

KINDS = ("released", "reserved", "claimed", "redeemed", "donated", "returned")  # the ledger's lines
TO_A_MEMBER = (
    "reserved",
    "claimed",
    "redeemed",
    "donated",
)  # lines that put a unit in a member's hands
CAME_BACK_FROM = (
    "claimed",
    "donated",
)  # a unit returned from these had a member's name on it; one returned from stock or the pool never did


@dataclass(frozen=True)
class Numbers:
    """Plain counts for one business over one window; none of them is safe to print before the floor is applied."""

    since: datetime
    until: datetime
    days: int
    currency: str  # "" when the business's country has no currency here
    new: int = 0  # members whose first use at this business falls in the window
    returning: int = 0  # members who used a perk in the window and before it
    repeat: int = 0  # members of the window who have used a perk at least twice, ever
    people: int = 0  # different members who used a perk in the window
    visits: int = 0  # uses in the window, by anyone (an account deleted since still counts here)
    costed_people: int = 0  # different members behind the visits whose cost is known
    costed_visits: int = (
        0  # visits with a known cost: a used benefit unit, or a scan with a typed total
    )
    cost: Decimal = Decimal(0)  # what those visits cost the business, in `currency`
    units: dict = field(default_factory=dict)  # ledger kind -> units in the window
    members: dict = field(
        default_factory=dict
    )  # ledger kind -> different members behind those units
    reached: int = 0  # different members who were given, claimed, used or donated a unit


def _uses(business, since, currency):
    """{member id or None: [first use ever, uses ever, uses in the window, costed uses in the window]}, card scans and used units together. None collects the uses of accounts deleted since."""
    scans = (
        Redemption.objects.filter(pledge__org=business)
        .order_by()
        .values("user")
        .annotate(
            first=Min("created_at"),
            ever=Count("pk"),
            window=Count("pk", filter=Q(created_at__gte=since)),
            costed=Count(
                "pk",
                filter=Q(created_at__gte=since, purchase_cents__isnull=False, currency=currency),
            ),
        )
    )
    units = (
        LedgerEntry.objects.filter(offer__business=business, kind="redeemed")
        .order_by()
        .values(user=F("reservation__member"))
        .annotate(
            first=Min("at"),
            ever=Count("pk"),
            window=Count("pk", filter=Q(at__gte=since)),
            costed=Count("pk", filter=Q(at__gte=since, currency=currency)),
        )
    )
    found = {}
    for row in scans:
        found[row["user"]] = [row["first"], row["ever"], row["window"], row["costed"]]
    for row in units:
        mine = found.setdefault(row["user"], [row["first"], 0, 0, 0])
        mine[0] = min(mine[0], row["first"])
        mine[1] += row["ever"]
        mine[2] += row["window"]
        mine[3] += row["costed"]
    return found


def _scan_cost(business, since, currency):
    """The discount given on the totals cashiers typed in the window: purchase times percent, in currency units."""
    total = Redemption.objects.filter(
        pledge__org=business,
        created_at__gte=since,
        purchase_cents__isnull=False,
        currency=currency,
    ).aggregate(
        t=Sum(
            Cast("purchase_cents", BigIntegerField())
            * F("discount_percent"),  # bigint: no overflow
            output_field=BigIntegerField(),
        )
    )["t"]
    return Decimal(total or 0) / 10000  # cents times percent: a hundred of each


def _ledger(business, since, currency):
    """Units and different members for each kind of ledger line in the window, and the fair value of the units used, in one query."""
    parts = {}
    for kind in KINDS:
        only = Q(kind=kind) & (Q(source__in=CAME_BACK_FROM) if kind == "returned" else Q())
        parts[f"{kind}_units"] = Sum("units", filter=only)
        parts[f"{kind}_members"] = Count("reservation__member", filter=only, distinct=True)
    parts["reached"] = Count("reservation__member", filter=Q(kind__in=TO_A_MEMBER), distinct=True)
    parts["used_value"] = Sum("value", filter=Q(kind="redeemed", currency=currency))
    return LedgerEntry.objects.filter(offer__business=business, at__gte=since).aggregate(**parts)


def collect(business, days, now=None):
    """The business's numbers for the `days` before `now`."""
    now = now or timezone.now()
    since = now - timedelta(days=days)
    currency = CURRENCY.get(business.country, "")
    uses = _uses(business, since, currency)
    known = {member: row for member, row in uses.items() if member is not None}
    window = {member: row for member, row in known.items() if row[2] > 0}
    new = sum(1 for row in window.values() if row[0] >= since)
    costed = [row for row in known.values() if row[3] > 0]
    ledger = _ledger(business, since, currency)
    cost = Decimal(ledger["used_value"] or 0)
    if currency:
        cost += _scan_cost(business, since, currency)
    return Numbers(
        since=since,
        until=now,
        days=days,
        currency=currency,
        new=new,
        returning=len(window) - new,
        repeat=sum(1 for row in window.values() if row[1] >= 2),
        people=len(window),
        visits=sum(row[2] for row in uses.values()),
        costed_people=len(costed),
        costed_visits=sum(row[3] for row in uses.values()),
        cost=cost,
        units={kind: ledger[f"{kind}_units"] or 0 for kind in KINDS},
        members={kind: ledger[f"{kind}_members"] for kind in KINDS},
        reached=ledger["reached"],
    )
