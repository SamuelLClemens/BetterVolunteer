"""Sponsors: a business's chosen plan and its change log (D1); sponsor slots, their daily counts, ad-free memberships and payment records (S1, OFF in data/revenue.json)."""

from django.conf import settings
from django.core.validators import URLValidator
from django.db import models
from django.utils import timezone

from apps.orgs.models import COUNTRIES


class SponsorshipChoice(models.Model):
    """The plan one business wants. The key points into data/plans.json, which the founder owns, so it is text, not a foreign key."""

    org = models.OneToOneField(
        "orgs.Organization", on_delete=models.CASCADE, related_name="sponsorship_choice"
    )
    plan = models.CharField(max_length=20)
    chosen_at = models.DateTimeField(default=timezone.now)
    chosen_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    def __str__(self):
        return f"{self.org} -> {self.plan}"


class SponsorshipChange(models.Model):
    """One line per choice or change: who moved a business from which plan to which, and when. Never edited."""

    org = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="sponsorship_changes"
    )
    from_plan = models.CharField(max_length=20, blank=True)  # empty for the first choice
    to_plan = models.CharField(max_length=20)
    changed_at = models.DateTimeField(default=timezone.now)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-changed_at", "-id"]

    def __str__(self):
        return f"{self.org}: {self.from_plan or 'none'} -> {self.to_plan}"


PLACEMENTS = (
    ("home", "Landing page"),
    ("calendar", "Calendar list"),
    ("nonprofit", "Nonprofit page"),
)


class Sponsor(models.Model):
    """A sponsor's creative and link for the Sponsored slots (slice S1). Text only: no image, script or tracking pixel from the sponsor. Staff manage it in the admin; a slot shows only inside its dates, market, placements and causes."""

    name = models.CharField(max_length=80)  # the sponsor's name, as its agreement gives it
    headline = models.CharField(max_length=80)
    line = models.CharField(max_length=160, blank=True)
    url = models.URLField(max_length=300, validators=[URLValidator(schemes=["https"])])
    market = models.CharField(max_length=5, choices=COUNTRIES)
    causes = models.CharField(
        max_length=200, blank=True
    )  # comma-separated slugs from data/causes.json; empty means every cause
    on_home = models.BooleanField(default=False)
    on_calendar = models.BooleanField(default=False)
    on_nonprofit = models.BooleanField(default=False)
    starts_on = models.DateField()
    ends_on = models.DateField()
    active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")),
                name="sponsor_ends_on_or_after_start",
            )
        ]

    def __str__(self):
        return f"{self.name}: {self.headline}"

    def cause_slugs(self):
        return [slug for slug in self.causes.split(",") if slug]

    def placement_keys(self):
        return [key for key, _label in PLACEMENTS if getattr(self, f"on_{key}")]


class SponsorDay(models.Model):
    """How many times one sponsor's slot was drawn on one placement on one day. A count only: no person, cookie, address or page view is kept."""

    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="days")
    placement = models.CharField(max_length=12, choices=PLACEMENTS)
    day = models.DateField()
    shown = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sponsor", "placement", "day"], name="one_count_per_sponsor_placement_day"
            )
        ]

    def __str__(self):
        return f"{self.sponsor_id} {self.placement} {self.day}: {self.shown}"


class AdFreeMembership(models.Model):
    """A member's ad-free membership: one row per member, current while ended_at is empty. Hides every Sponsored slot for that member. Deleted with the account. Named apart from the organisation Membership."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ad_free"
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} · {'ad-free' if self.ended_at is None else 'ended'}"


class Payment(models.Model):
    """A money record written from a payment provider's answer: an ad-free fee or a donation (no tax claim is made). Amounts in minor units (cents, agorot). Never holds card, bank or identity-document details."""

    FEE, DONATION = "fee", "donation"
    KINDS = ((FEE, "Ad-free fee"), (DONATION, "Donation"))
    PENDING, PAID, FAILED = "pending", "paid", "failed"
    STATUSES = ((PENDING, "Pending"), (PAID, "Paid"), (FAILED, "Failed"))

    kind = models.CharField(max_length=10, choices=KINDS)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    amount = models.PositiveIntegerField()  # minor units
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    provider = models.CharField(max_length=20)
    reference = models.CharField(max_length=40, unique=True)  # this site's id, sent to the provider
    created_at = models.DateTimeField(default=timezone.now)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.kind} {self.amount} {self.currency} · {self.status}"
