"""Scan (G3): a cashier checks a member's card and records one redemption. An expired, unknown or Not active card is refused, the card link of one scan cannot be recorded twice, and the business sees when and how much, never who."""

import re
from dataclasses import dataclass
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.levels import services as levels
from apps.orgs import services as orgs
from apps.orgs.models import Membership

from . import perkdata
from .models import Pledge, Redemption

CURRENCY = {
    "IL": "ILS",
    "US": "USD",
}  # by the business's country; elsewhere an amount carries no currency
RECENT = 20  # redemptions listed on the Scan page
AMOUNT = re.compile(
    r"^\d{1,9}(?:\.\d{1,2})?$"
)  # digits with up to two decimals: no sign, no exponent


def token_in(text):
    """The card token from pasted text: the bare code, or the whole link."""
    text = (text or "").strip().split("?")[0].rstrip("/")
    return text.rsplit("/v/", 1)[-1] if "/v/" in text else text


def open_pledge(org):
    """The live pledge of an approved business, or None: the only kind of business that may scan."""
    if org.kind != "business" or org.status != "approved":
        return None
    return Pledge.objects.filter(org=org, ended_at__isnull=True).first()


def shops_for(user):
    """The approved businesses with a live pledge whose team the person is on, for the Record button after a camera scan."""
    return [
        mine.org
        for mine in Membership.objects.filter(
            user=user, org__kind="business", org__status="approved", org__pledge__ended_at=None
        ).select_related("org")
        if open_pledge(mine.org)
    ]


@dataclass(frozen=True)
class Verdict:
    """What a cashier is told about a card: `reason` is "ok", "not_active", "own_card", "expired" or "invalid"."""

    check: levels.Check
    reason: str

    @property
    def ok(self):
        return self.reason == "ok"


def verdict(user, code):
    result = levels.check(token_in(code))
    if not result.valid:
        return Verdict(result, result.status)
    if not result.membership.active:
        return Verdict(result, "not_active")
    if result.user_id == user.id:
        return Verdict(result, "own_card")  # nobody records a discount for their own card
    return Verdict(result, "ok")


def refusal(reason):
    return {
        "not_active": _(
            "This member is not Active at the moment, so the base member discount does not apply. Nothing was recorded."
        ),
        "own_card": _("You cannot record your own card."),
        "expired": _(
            "This card link has expired. Ask the member to open their card again and share the new link."
        ),
        "invalid": _(
            "This code was not recognised. Check that the whole link or code was copied, or ask the member to open their card again."
        ),
    }[reason]


def parse_amount(text):
    """The purchase total typed by the cashier as whole cents, or None when left empty. A comma or a point may mark the decimals."""
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    amount = Decimal(text) if AMOUNT.match(text) else Decimal(0)
    if amount <= 0:
        raise orgs.RuleError(_("Type the purchase total as a number, like 24.50."))
    if amount > perkdata.max_purchase():
        raise orgs.RuleError(_("That total looks too large. Check it and type it again."))
    return int(amount * 100)


def record(user, org, code, amount_text=""):
    """Record one redemption for this card link, or say why not (RuleError, already translated)."""
    if orgs.role_of(user, org) is None:
        raise orgs.RuleError(_("Only people on the business's team can scan cards."))
    pledge = open_pledge(org)
    if pledge is None:
        raise orgs.RuleError(
            _("Scan works once the business is approved and has taken the pledge.")
        )
    result = verdict(user, code)
    if not result.ok:
        raise orgs.RuleError(refusal(result.reason))
    cents = parse_amount(amount_text)
    try:
        with transaction.atomic():
            return Redemption.objects.create(
                pledge=pledge,
                user_id=result.check.user_id,
                token_issued=result.check.issued,
                purchase_cents=cents,
                currency=CURRENCY.get(org.country, "") if cents is not None else "",
                discount_percent=pledge.discount_percent,
                recorded_by=user,
            )
    except IntegrityError:  # the same card link twice: a double tap, or the link shown again
        raise orgs.RuleError(
            _("This card link was already recorded. Ask the member to open their card again.")
        ) from None


def recent(org, limit=RECENT):
    """The latest redemptions of a business, newest first."""
    return list(Redemption.objects.filter(pledge__org=org)[:limit])


@accounts.exporter("redemptions")
def export(user):
    """Part of "Download my data": where a business recorded the member's card, when and the optional total (never who recorded it)."""
    rows = Redemption.objects.filter(user=user).select_related("pledge__org")
    return [
        {
            "business": row.pledge.org.name,
            "when": row.created_at.isoformat(),
            "discount_percent": row.discount_percent,
            "purchase": f"{Decimal(row.purchase_cents) / 100:.2f}"
            if row.purchase_cents is not None
            else None,
            "currency": row.currency,
        }
        for row in rows
    ] or None
