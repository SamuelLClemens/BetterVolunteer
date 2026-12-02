"""The benefit engine's tables (G4a, G5): a business's offers with their unit balances, the units held for and claimed by members, the append-only ledger of every unit that moved, and a member's benefits-safe setting."""

from functools import reduce
from operator import or_

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from apps.orgs.models import Organization

KINDS = [
    ("discount", _("Discount")),
    ("item", _("Item")),
    ("service", _("Service")),
    ("room_night", _("Room night")),
    ("flight", _("Flight or upgrade")),
    ("sponsored_day", _("Sponsored volunteer day")),
    ("gift_card", _("Gift card")),
]  # the guardrail order (docs/VISION.md 11.1): a discount first, goods and services next, gift cards last
STATES = [
    ("draft", _("Draft")),
    ("pending", _("Waiting for staff")),
    ("approved", _("Approved")),
    ("rejected", _("Not approved")),
    ("withdrawn", _("Withdrawn")),
]
LEVEL_RULES = [("up", "This level and above"), ("exact", "This level only")]
CLAIM_MODES = [("paced", "Paced"), ("open", "Open")]
BUCKETS = ("stock", "pool", "held", "claimed", "redeemed", "donated", "returned")
BUCKET_CHOICES = [
    ("stock", _("Not released yet")),
    ("pool", _("Released, free")),
    ("held", _("Held for a member")),
    ("claimed", _("Claimed")),
    ("redeemed", _("Used")),
    ("donated", _("Donated")),
    ("returned", _("Returned to the business")),
]
HOLD_STATES = [
    ("held", _("Held for you")),
    ("claimed", _("Claimed")),
    ("redeemed", _("Used")),
    ("expired", _("Expired")),
    ("donated", _("Donated")),
    ("passed", _("Given to a member")),  # a donated unit that now has another member's hold (G6)
    ("lapsed", _("Went back to the business")),  # a donated unit nobody used before the offer ended
    ("returned", _("Returned to the business")),
]
TAKEN = (
    "held",
    "claimed",
    "redeemed",
    "donated",
    "passed",
    "lapsed",
    "returned",
)  # count toward a member's limits
ENTRY_KINDS = [
    ("released", _("Released")),
    ("reserved", _("Held for a member")),
    ("claimed", _("Claimed")),
    ("redeemed", _("Used")),
    ("expired", _("Expired")),
    ("donated", _("Donated")),
    ("returned", _("Returned to the business")),
]
MOVES = {  # each kind of line and the balances it may move units between: (from, to)
    "released": (("stock", "pool"),),
    "reserved": (("pool", "held"), ("donated", "held")),  # donated: a Community Pool unit (G6)
    "claimed": (("held", "claimed"),),
    "redeemed": (("claimed", "redeemed"),),
    "expired": (("held", "pool"), ("held", "donated")),  # a Community Pool unit goes back to it
    "donated": (("held", "donated"),),
    "returned": (
        ("stock", "returned"),
        ("pool", "returned"),
        ("claimed", "returned"),
        ("donated", "returned"),
    ),
}
User = settings.AUTH_USER_MODEL


class Offer(models.Model):
    """What a business gives into the benefit pool: a kind, units of one value, an area, a lowest level, dates, a per-member limit and terms. Staff approve it before any unit is released.

    The seven balances always add up to `units` and none goes below zero (database checks): only `ledger.move` changes them, under the row lock, and the ledger replays to the same numbers."""

    business = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="offers")
    kind = models.CharField(max_length=16, choices=KINDS)
    title = models.CharField(max_length=120)
    terms = models.TextField(max_length=2000)  # printed with every unit (docs/VISION.md 11.6)
    units = models.PositiveIntegerField()
    value_per_unit = models.DecimalField(
        max_digits=10, decimal_places=2
    )  # fair market value of one unit, for the value ledger (docs/VISION.md 11.2)
    currency = models.CharField(max_length=3)  # follows the business's country
    metro = models.CharField(
        max_length=20, blank=True
    )  # a metro of data/metros.json in the business's country; "" is the whole country
    min_level = models.PositiveSmallIntegerField(default=0)
    level_rule = models.CharField(
        max_length=5, choices=LEVEL_RULES, default="up"
    )  # BZ4: "up" is this level and above, "exact" is this level only; a level is a threshold on verified hours, never a price
    claim_mode = models.CharField(
        max_length=6, choices=CLAIM_MODES, default="paced"
    )  # BZ4: "open" (the whole stock is claimable at once by any member who passes the gate, first come first served; BZ5)
    categories = models.JSONField(default=list, blank=True)  # slugs of apps/rewards/data/perks.json
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()  # nothing is released or held from this moment
    use_by = models.DateTimeField()  # a claimed unit is used by then, or it returns to the business
    per_member_limit = models.PositiveSmallIntegerField(default=1)
    state = models.CharField(max_length=10, choices=STATES, default="draft")
    state_note = models.CharField(max_length=300, blank=True)  # why staff did not approve
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    stock = models.PositiveIntegerField(default=0)
    pool = models.PositiveIntegerField(default=0)
    held = models.PositiveIntegerField(default=0)
    claimed = models.PositiveIntegerField(default=0)
    redeemed = models.PositiveIntegerField(default=0)
    donated = models.PositiveIntegerField(default=0)
    returned = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["starts_at", "pk"]
        indexes = [models.Index(fields=["state", "ends_at"], name="benefits_offer_live")]
        constraints = [
            models.CheckConstraint(condition=Q(units__gte=1), name="benefits_offer_has_units"),
            models.CheckConstraint(
                condition=Q(value_per_unit__gte=0), name="benefits_offer_value_not_negative"
            ),
            models.CheckConstraint(
                condition=Q(per_member_limit__gte=1), name="benefits_offer_limit_positive"
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")) & Q(use_by__gte=F("ends_at")),
                name="benefits_offer_dates_in_order",
            ),
            models.CheckConstraint(
                condition=Q(**{f"{name}__gte": 0 for name in BUCKETS}),
                name="benefits_offer_no_negative_balance",
            ),
            models.CheckConstraint(
                condition=Q(units=reduce(lambda a, b: a + b, (F(name) for name in BUCKETS))),
                name="benefits_offer_balances_add_up",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.business})"


class Reservation(models.Model):
    """One unit of an offer held for one member: claimed before `expires_at`, or it returns to the pool; a claimed unit is used at the business by the offer's use-by time, or it returns to the business."""

    offer = models.ForeignKey(Offer, on_delete=models.PROTECT, related_name="reservations")
    member = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="benefit_holds"
    )  # cleared when the account is deleted; the unit stays accounted for
    state = models.CharField(max_length=10, choices=HOLD_STATES, default="held")
    donor_unit = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="given_on"
    )  # a hold made from the Community Pool: the donor's row whose unit this is (G6)
    option_label = models.CharField(
        max_length=30, blank=True
    )  # BZ5: the size or choice the member picked for an item; "" for an offer with none
    held_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    claimed_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)  # used, expired or returned
    finished_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # the team member who recorded the use

    class Meta:
        ordering = ["held_at", "pk"]
        indexes = [
            models.Index(fields=["member", "held_at"], name="benefits_hold_member"),
            models.Index(fields=["state", "expires_at"], name="benefits_hold_due"),
            models.Index(fields=["offer", "state"], name="benefits_hold_offer"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(expires_at__gt=F("held_at")), name="benefits_hold_expires_after"
            )
        ]

    def __str__(self):
        return f"{self.offer.title}: {self.state}"


class EntryQuerySet(models.QuerySet):
    """Ledger lines are only ever added: bulk changes and deletes are refused (deleting an account clears `actor` through Django's own base manager)."""

    def update(self, **kwargs):
        raise TypeError("the benefit ledger is append-only")

    def delete(self):
        raise TypeError("the benefit ledger is append-only")


class LedgerEntry(models.Model):
    """One movement of units between two balances of an offer. Append-only: a line is never changed or deleted; the balances are the sum of the lines (`ledger.replay`)."""

    offer = models.ForeignKey(Offer, on_delete=models.PROTECT, related_name="ledger")
    reservation = models.ForeignKey(
        Reservation, null=True, blank=True, on_delete=models.PROTECT, related_name="ledger"
    )
    kind = models.CharField(max_length=10, choices=ENTRY_KINDS)
    source = models.CharField(max_length=10, choices=BUCKET_CHOICES)
    target = models.CharField(max_length=10, choices=BUCKET_CHOICES)
    units = models.PositiveIntegerField()
    value = models.DecimalField(max_digits=12, decimal_places=2)  # units times the value per unit
    currency = models.CharField(max_length=3)
    actor = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # None: the engine itself
    day = models.DateField(null=True, blank=True)  # a release: the day it was for
    at = models.DateTimeField()

    objects = EntryQuerySet.as_manager()

    class Meta:
        ordering = ["at", "pk"]
        verbose_name_plural = "ledger entries"
        indexes = [models.Index(fields=["offer", "at"], name="benefits_entry_offer")]
        constraints = [
            models.CheckConstraint(condition=Q(units__gte=1), name="benefits_entry_moves_units"),
            models.CheckConstraint(
                condition=reduce(
                    or_,
                    (
                        Q(kind=kind, source=source, target=target)
                        for kind, pairs in MOVES.items()
                        for source, target in pairs
                    ),
                ),
                name="benefits_entry_known_move",
            ),
            models.UniqueConstraint(
                fields=["offer", "day"],
                condition=Q(kind="released"),
                name="benefits_one_release_a_day",
            ),
        ]

    def __str__(self):
        return f"{self.kind} {self.units} ({self.source} to {self.target})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("the benefit ledger is append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("the benefit ledger is append-only")


class Preference(models.Model):
    """A member's own benefit setting. Benefits-safe mode shows discounts and goods only, never cash equivalents (docs/VISION.md section 8): off by default, and nothing asks why. The row is also the lock that keeps one member's claims in order."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="benefit_preference")
    benefits_safe = models.BooleanField(default=False)
    changed_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"benefits-safe {'on' if self.benefits_safe else 'off'}"


from .pool_models import Nomination, ReferralPartner  # noqa: E402,F401  (the Community Pool's tables, G6)
