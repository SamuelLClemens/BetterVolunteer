"""The window sticker (slice BZ1; legal item 167, OFF): what the printable page shows for a business, and the QR code that opens its public page. The address in the code is the page's plain address with nothing added."""

from apps.checkin import rotating
from apps.rewards import pledges

from . import pictures, tiers


def blocker(business):
    """Why there is no sticker yet: "approval" (the page is not public, so the code would lead nowhere), "pledge" (no live pledge, so nothing to promise), or "" when it can be made."""
    if not business.is_approved:
        return "approval"
    pledge = pledges.current(business)
    return "" if pledge is not None and pledge.live else "pledge"


def build(request, business):
    """The sticker's parts for a business that has none of the blockers: the pledge, the logo and tier while those are on, and the QR code of the page's plain address."""
    url = request.build_absolute_uri(business.get_absolute_url())
    return {
        "pledge": pledges.current(business),
        "tier": tiers.of(business),
        "logo": pictures.logo_address(business),
        "qr": rotating.svg(url),
        "address": url.split("://", 1)[-1],
    }
