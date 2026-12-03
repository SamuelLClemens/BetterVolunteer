"""The shared record of every promise a business makes to members (BZ4): `GivingPledge` and its add-only log `PledgeLine`. No field takes hours or an hourly rate (apps/giving/tests/test_no_hours_to_money.py)."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.orgs.models import Organization

# The closed list of kinds: no cash, no crypto, no points, and nothing that turns hours into money.
KINDS = [
    ("item", "A free item"),
    ("service", "A free service"),
    ("gift_card", "Gift cards"),
    ("discount_total", "A discount total"),
    ("donation", "A donation to running costs"),
]
AUDIENCES = [
    ("all", "All members"),
    ("level_up", "This level and above"),
    ("level_exact", "This level only"),
]
STATES = [
    ("draft", "Draft"),
    ("pending", "Waiting for staff"),
    ("approved", "Approved"),
    ("rejected", "Not approved"),
    ("withdrawn", "Withdrawn"),
    ("ended", "Ended"),
]
CADENCES = [("once", "Once"), ("yearly", "Every year")]
LINE_KINDS = [
    ("created", "Created"),
    ("submitted", "Sent to staff"),
    ("approved", "Approved"),
    ("rejected", "Not approved"),
    ("changed", "Changed"),
    ("withdrawn", "Withdrawn"),
    ("paid_outside", "Paid outside the site"),
    ("ended", "Ended"),
]


class GivingPledge(models.Model):
    """One promise a business states in its own words. The site shows it as "Stated by the business", never checks the amount, never holds money or a card code, and never gives the business a member's details."""

    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="giving_pledges"
    )
    country = models.CharField(
        max_length=5
    )  # the business's country when the pledge was made (CS1)
    kind = models.CharField(max_length=14, choices=KINDS)
    title = models.CharField(max_length=120)
    terms = models.TextField(max_length=2000)  # printed as the business wrote it
    currency = models.CharField(max_length=3, blank=True)  # only for a kind that states an amount
    face_value_minor = models.PositiveBigIntegerField(
        null=True, blank=True
    )  # one gift card, in cents or agorot
    total_minor = models.PositiveBigIntegerField(
        null=True, blank=True
    )  # a stated total, in cents or agorot
    extra_percent = models.PositiveSmallIntegerField(
        null=True, blank=True
    )  # BZ7: a discount total's own percent beyond the base discount, 1 to 100
    member_limit_minor = models.PositiveBigIntegerField(
        null=True, blank=True
    )  # BZ7: the most one member may be given, stated only, never counted per member
    cadence = models.CharField(
        max_length=6, blank=True, choices=CADENCES
    )  # BZ8a: a donation is given once or yearly
    show_name = models.BooleanField(
        default=False
    )  # BZ8a: the business opts in to "Supports Better Volunteer" after staff mark it received
    units = models.PositiveIntegerField(
        null=True, blank=True
    )  # items, services or cards, never a count of hours
    audience = models.CharField(max_length=11, choices=AUDIENCES, default="all")
    level = models.PositiveSmallIntegerField(
        default=0
    )  # 0 for all members, else 1 to 20: a threshold, never a price
    metro = models.CharField(
        max_length=20, blank=True
    )  # a metro of data/metros.json; "" is the whole country
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    draw = models.BooleanField(default=False)  # BZ9: one prize drawn at the close, not first come
    state = models.CharField(max_length=10, choices=STATES, default="draft")
    state_note = models.CharField(max_length=300, blank=True)  # why staff did not approve
    offer = models.OneToOneField(
        "benefits.Offer", null=True, blank=True, on_delete=models.SET_NULL, related_name="pledge"
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["organization", "state"], name="giving_pledge_org_state")]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(audience="all", level=0)
                    | Q(audience__in=("level_up", "level_exact"), level__range=(1, 20))
                ),
                name="giving_pledge_level_matches_audience",
            ),
            models.CheckConstraint(
                condition=Q(starts_on__isnull=True)
                | Q(ends_on__isnull=True)
                | Q(ends_on__gte=F("starts_on")),
                name="giving_pledge_dates_in_order",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.organization})"

    @property
    def is_public(self):
        return self.state == "approved"


class PledgeOption(models.Model):
    """One size or choice of an item pledge (BZ5), such as "M" with 40 units. The business picks the labels; a member only chooses among them and never types one. The labels add up to the pledge's units."""

    pledge = models.ForeignKey(GivingPledge, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=30)
    units = models.PositiveIntegerField()

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["pledge", "label"], name="giving_option_label_once"),
            models.CheckConstraint(condition=Q(units__gte=1), name="giving_option_has_units"),
        ]

    def __str__(self):
        return f"{self.label} ({self.units})"


class PledgeLine(models.Model):
    """One entry of a pledge's add-only log. The note never holds personal data; the actor is dropped, not the line, when an account is deleted."""

    pledge = models.ForeignKey(GivingPledge, on_delete=models.CASCADE, related_name="lines")
    kind = models.CharField(max_length=12, choices=LINE_KINDS)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    day = models.DateField(auto_now_add=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.get_kind_display()} ({self.pledge_id})"


class Donation(models.Model):
    """The site's record of one gift of money to Better Volunteer (BZ8b scaffold, OFF). The money itself is the `sponsors.Payment` row the provider's answer writes; this row holds who gave, the country, an optional pledge it settles and which receipt wording applied. No card, bank or wallet detail is ever stored. A gift buys nothing: no field here is read by offers, ranking, tiers or support (rule 8)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # dropped, not the row, when an account is deleted
    country = models.CharField(max_length=5)  # the instance's market when the gift began (CS1)
    pledge = models.ForeignKey(
        GivingPledge, null=True, blank=True, on_delete=models.SET_NULL, related_name="donations"
    )  # a yearly donation pledge may be settled by several gifts
    payment = models.OneToOneField(
        "sponsors.Payment", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    receipt_wording = models.CharField(
        max_length=20, default="placeholder"
    )  # which wording applies; only "placeholder" exists until counsel answers items 567 and 587
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"Donation {self.pk} ({self.country})"


from .draw_models import Draw, DrawEntry, DrawResult  # noqa: E402,F401  (a prize draw's tables, BZ9)
