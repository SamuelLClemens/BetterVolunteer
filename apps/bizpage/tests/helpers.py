"""Test helpers for the growth numbers (BZ3): made-up members, card scans and used benefit units written straight to the rows, each at a chosen time."""

from datetime import timedelta
from decimal import Decimal

from apps.benefits.models import LedgerEntry, Reservation
from apps.rewards.models import Pledge, Redemption
from apps.rewards.scan import CURRENCY


def people(django_user_model, count, prefix="guest"):
    """`count` made-up members at example.com."""
    return [
        django_user_model.objects.create_user(
            f"{prefix}{i}@example.com", display_name=f"{prefix.title()} {i}"
        )
        for i in range(count)
    ]


def scan(business, member, when, token=1, cents=None):
    """One card scan of `member` at `business` at `when`, with an optional typed total in cents."""
    pledge = Pledge.objects.get(org=business)
    row = Redemption.objects.create(
        pledge=pledge,
        user=member,
        token_issued=token,
        discount_percent=10,
        purchase_cents=cents,
        currency=CURRENCY.get(business.country, "") if cents is not None else "",
    )
    Redemption.objects.filter(pk=row.pk).update(created_at=when)
    return row


def use_unit(offer, member, when, actor=None):
    """One unit of `offer` held, claimed and used by `member`, three ledger lines at `when`; `member` None is an account deleted since."""
    hold = Reservation.objects.create(
        offer=offer,
        member=member,
        state="redeemed",
        held_at=when - timedelta(hours=3),
        expires_at=when + timedelta(hours=60),
        claimed_at=when - timedelta(hours=1),
        finished_at=when,
    )
    for kind, source, target in (
        ("reserved", "pool", "held"),
        ("claimed", "held", "claimed"),
        ("redeemed", "claimed", "redeemed"),
    ):
        LedgerEntry.objects.create(
            offer=offer,
            reservation=hold,
            kind=kind,
            source=source,
            target=target,
            units=1,
            value=Decimal(offer.value_per_unit),
            currency=offer.currency,
            actor=actor,
            at=when,
        )
    return hold
