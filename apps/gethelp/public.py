"""What a nonprofit's public page shows of its services (slice NP3; legal items 91 (a) and 182 to 185): every visible listing, in its own words, none while the switch is off, for a business or while the page waits for approval."""

from . import listing, services
from .models import HelpService


def listings(org):
    """The listings of one nonprofit's page, by need then name; empty unless the switch is on and the nonprofit is approved."""
    if not services.listable(org):
        return []
    rows = HelpService.objects.filter(org=org, hidden=False).order_by("need", "name")
    return listing.build_many(rows, org=org)
