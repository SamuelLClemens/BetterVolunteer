"""Starting and finishing a money donation (BZ8b scaffold, OFF). Rules: a signed-in adult member gives a whole amount inside the limits of data/giving.json, in the currency of the instance's country, through the registered provider only; the provider's answer, never the browser's, marks a payment paid; a gift changes nothing for the donor (rule 8). No money moves while the gate of `pay.py` is shut or no provider is registered."""

import uuid
from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.quests import minors
from apps.rewards.scan import CURRENCY
from apps.sponsors import payments
from apps.sponsors.models import Payment

from . import config, receipt
from .models import Donation


def to_minor(text):
    """ "12.50" or "12" to 1250; anything else (a sign, an exponent, three decimals) is refused in words a donor can read."""
    text = str(text).strip()
    try:
        value = Decimal(text)
    except InvalidOperation:
        value = None
    if (
        value is None
        or not text.replace(".", "", 1).isdigit()
        or value != value.quantize(Decimal("0.01"))
    ):
        raise ValidationError(_("Enter an amount such as 10 or 10.50."))
    return int(value * 100)


def check_amount(amount):
    """The amount in minor units, or a ValidationError in words a donor can read."""
    limits = config.settings()
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValidationError(_("Enter the amount as a whole number of cents or agorot."))
    if not limits.donation_min_minor <= amount <= limits.donation_max_minor:
        raise ValidationError(_("That amount is outside what this page takes."))
    return amount


def _begin(user, country, amount, provider):
    if not getattr(user, "is_authenticated", False) or minors.is_minor(user):
        raise PermissionDenied
    amount = check_amount(amount)
    with transaction.atomic():
        payment = Payment.objects.create(
            kind=Payment.DONATION,
            user=user,
            amount=amount,
            currency=CURRENCY[country],
            provider=provider.name,
            reference=uuid.uuid4().hex,
        )
        donation = Donation.objects.create(
            user=user, country=country, payment=payment, receipt_wording=receipt.PLACEHOLDER
        )
    return donation


def start_checkout(user, country, amount, return_url):
    """A pending donation and the provider's own page to pay on (https only); the site shows no card field."""
    provider = payments.active()
    if provider is None:
        raise PermissionDenied
    donation = _begin(user, country, amount, provider)
    payment = donation.payment
    checkout = provider.start(
        reference=payment.reference,
        amount=payment.amount,
        currency=payment.currency,
        description=_("Donation to Better Volunteer"),
        return_url=return_url,
    )
    if not checkout.url.startswith("https://"):
        _settle(payment, paid=False)
        raise ValidationError(_("The payment page could not be opened. Nothing was charged."))
    return checkout.url


def start_wallet(user, country, amount):
    """A pending donation for the browser's wallet sheet; returns what the sheet needs: reference, amount, currency."""
    provider = payments.wallet_provider()
    if provider is None:
        raise PermissionDenied
    payment = _begin(user, country, amount, provider).payment
    return payment


def finish_wallet(user, reference, details):
    """Ask the provider to charge what the wallet returned; only its answer marks the payment paid. `details` is passed through and never stored or logged."""
    provider = payments.wallet_provider()
    payment = Payment.objects.filter(
        reference=reference,
        kind=Payment.DONATION,
        user=user,
        provider=getattr(provider, "name", ""),
    ).first()
    if provider is None or payment is None:
        raise PermissionDenied
    if payment.status != Payment.PENDING:
        return payment
    result = provider.complete_wallet(
        reference=payment.reference,
        amount=payment.amount,
        currency=payment.currency,
        details=details,
    )
    return _settle(payment, paid=bool(result.paid))


def _settle(payment, paid):
    payment.status = Payment.PAID if paid else Payment.FAILED
    payment.paid_at = timezone.now() if paid else None
    payment.save(update_fields=["status", "paid_at"])
    return payment
