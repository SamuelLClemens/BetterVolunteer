"""What a business's page shows of its approved pledges (BZ4): the words as the business wrote them, under "Stated by the business". Nothing of a draft, a waiting, a rejected, a withdrawn or an ended pledge, and nothing at all while the switch is off."""

from django.utils import timezone

from . import config, discount
from .models import GivingPledge


def listing(business, today=None):
    """The approved pledges of an approved business that have not run out, newest first; an empty list while the switch is off or for a nonprofit."""
    if not config.enabled() or business.kind != "business" or not business.is_approved:
        return []
    today = today or timezone.localdate()
    found = [
        pledge
        for pledge in GivingPledge.objects.filter(organization=business, state="approved")
        if (pledge.ends_on is None or pledge.ends_on >= today)
        and not (config.donation_pledges_enabled() and pledge.kind == "donation")
    ]
    for pledge in found:
        pledge.terms_view = discount.public_view(pledge) if discount.shown(pledge) else None
    return found


def supports(business):
    """True when this business may be named as a supporter of Better Volunteer (BZ8a): its donation pledge is approved, it opted in to showing its name and staff have marked money received outside the site. Never an amount, never a pledge that was only promised."""
    if not config.donation_pledges_enabled() or business.kind != "business":
        return False
    if not business.is_approved:
        return False
    return GivingPledge.objects.filter(
        organization=business,
        kind="donation",
        state="approved",
        show_name=True,
        lines__kind="paid_outside",
    ).exists()
