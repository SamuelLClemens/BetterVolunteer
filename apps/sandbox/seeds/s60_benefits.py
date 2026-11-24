"""Seed: the cafes' offers for the benefit engine (G4a, G5): one approved and live in each country and one waiting for staff; the Clock's Benefits job then holds units for the members who may receive them."""

from decimal import Decimal

from apps.benefits import inventory
from apps.benefits.models import Offer
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed

OFFERS = [  # (business, owner key, clock, title, kind, units, value per unit, approved)
    (
        "Sunrise Cafe",
        "business",
        "America/Chicago",
        "Free coffee and a pastry",
        "item",
        28,
        "6.00",
        True,
    ),
    (
        "Sunrise Cafe",
        "business",
        "America/Chicago",
        "20% off a catering order",
        "discount",
        6,
        "25.00",
        False,
    ),
    ("קפה אביב", "aviv", "Asia/Jerusalem", "קפה ומאפה חינם", "item", 28, "22.00", True),
]


@seed("benefits: the cafes' offers", order=60)
def offers():
    staff = helpers.user("staff")
    for name, owner_key, tz, title, kind, units, value, approved in OFFERS:
        business = Organization.objects.get(name=name, kind="business")
        if Offer.objects.filter(business=business, title=title).exists():
            continue
        owner = helpers.user(owner_key)
        offer = inventory.create(
            owner,
            business,
            kind=kind,
            title=title,
            terms="Made-up terms: one per visit, show the code at the counter.",
            units=units,
            value_per_unit=Decimal(value),
            starts_at=helpers.at(-4, 8, tz),  # every early access window is already over
            ends_at=helpers.at(14, 20, tz),
            use_by=helpers.at(30, 20, tz),
        )
        inventory.submit(owner, offer)
        if approved:
            inventory.approve(staff, offer)
