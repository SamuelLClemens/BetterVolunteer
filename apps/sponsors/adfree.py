"""The ad-free membership: who has it, the fee read from data/plans.json, and what a paid payment does. A fee starts only through the payment adapter (apps/sponsors/payments.py) and is current only after the provider confirms it here."""

import uuid

from django.utils import timezone

from . import catalog, config, payments
from .models import AdFreeMembership, Payment

PROVIDER_NAME_MAX = 20


class RuleError(Exception):
    """A rule refused the action; the message is for the member."""


def is_ad_free(user):
    return AdFreeMembership.objects.filter(user=user, ended_at__isnull=True).exists()


def fee():
    """The ad-free fee as catalog.Price, or None while the price is not set (price null in data/plans.json)."""
    return catalog.ad_free_fee()


def minor_units(price):
    """Whole currency units to minor units (two decimals for every currency this site uses)."""
    return price.amount * 100


def can_start():
    return config.switches().adfree_enabled and fee() is not None and payments.active() is not None


def start_fee(user, return_url):
    """Open the fee at the active provider and keep a pending Payment. Refused while the switch, the price or a provider is missing."""
    if not config.switches().adfree_enabled:
        raise RuleError("The ad-free membership is not available.")
    price = fee()
    provider = payments.active()
    if price is None or provider is None:
        raise RuleError("Payment is not available yet.")
    if is_ad_free(user):
        raise RuleError("You already have the ad-free membership.")
    reference = uuid.uuid4().hex
    checkout = provider.start(
        reference=reference,
        amount=minor_units(price),
        currency=price.currency,
        description="Better Volunteer: ad-free membership",
        return_url=return_url,
    )
    Payment.objects.create(
        kind=Payment.FEE,
        user=user,
        amount=minor_units(price),
        currency=price.currency,
        provider=provider.name[:PROVIDER_NAME_MAX],
        reference=reference,
    )
    return checkout.url


def record_paid(payment):
    """A provider has confirmed the payment: mark it paid once and, for a fee, start the membership. Calling it again changes nothing."""
    if payment.status == Payment.PAID:
        return
    payment.status = Payment.PAID
    payment.paid_at = timezone.now()
    payment.save(update_fields=["status", "paid_at"])
    if payment.kind == Payment.FEE and payment.user_id:
        AdFreeMembership.objects.get_or_create(user_id=payment.user_id)
