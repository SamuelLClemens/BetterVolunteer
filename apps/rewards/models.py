"""The business pledge (G3): one pledge per business, with the shop's category and pin, and the redemptions a cashier records by scanning an Active member's card; and a member's saved choices for their own benefits (Donate my benefits, and Claim or Donate for each unlocked level)."""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.html import format_html

from apps.orgs.models import Organization

from . import perkdata


class Pledge(models.Model):
    """A business's promise to give every Active member the base discount. It shows on Perks near me once the business is approved and until the pledge ends. Ending keeps the row and its redemptions."""

    org = models.OneToOneField(Organization, on_delete=models.CASCADE, related_name="pledge")
    category = models.CharField(max_length=20)  # a slug of apps/rewards/data/perks.json
    address = models.CharField(max_length=160)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)  # the shop's pin
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    discount_percent = models.PositiveSmallIntegerField()  # the base discount when it was accepted
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    accepted_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["org__name"]

    def __str__(self):
        return f"{self.org} · {self.discount_percent}%"

    @property
    def live(self):
        return self.ended_at is None

    @property
    def category_label(self):
        return perkdata.label(self.category)

    @property
    def discount_text(self):
        """The percent as one unit, so a right-to-left line cannot split the sign from the number."""
        return format_html("<bdi>{}%</bdi>", self.discount_percent)


class Redemption(models.Model):
    """One scan of an Active member's card at a business. The business sees when and how much, never who; the member stays here so the data export can list it, and a deleted account leaves the row without a person."""

    pledge = models.ForeignKey(Pledge, on_delete=models.CASCADE, related_name="redemptions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    token_issued = (
        models.PositiveBigIntegerField()
    )  # when the card link was made: one link, one redemption
    purchase_cents = models.PositiveIntegerField(
        null=True, blank=True
    )  # optional, before the discount
    currency = models.CharField(max_length=3, blank=True)
    discount_percent = models.PositiveSmallIntegerField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["pledge", "user", "token_issued"], name="one_redemption_per_card_link"
            )
        ]

    def __str__(self):
        return f"{self.pledge.org} · {self.created_at:%Y-%m-%d %H:%M}"

    @property
    def discount_text(self):
        return format_html("<bdi>{}%</bdi>", self.discount_percent)

    @property
    def purchase(self):
        """The typed total in currency units, or None when the cashier left it empty."""
        return None if self.purchase_cents is None else Decimal(self.purchase_cents) / 100


class DonateSetting(models.Model):
    """A member's one switch, "Donate my benefits": off until they turn it on. Only a saved wish: nothing is handed over yet, and the pool (G6) will honour it. Deleted with the account."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="donate_setting"
    )
    donate_all = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} · {'on' if self.donate_all else 'off'}"


class BenefitChoice(models.Model):
    """What a member chose to do with the benefit of one level they have unlocked: claim it or donate it. Changeable at any time; kept when the level is no longer reached, so a choice is never lost."""

    CLAIM, DONATE = "claim", "donate"
    CHOICES = ((CLAIM, "Claim"), (DONATE, "Donate"))

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="benefit_choices"
    )
    level = models.PositiveSmallIntegerField()  # a fruit level number of data/levels.json
    choice = models.CharField(max_length=6, choices=CHOICES)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["level"]
        constraints = [
            models.UniqueConstraint(fields=["user", "level"], name="one_choice_per_member_level")
        ]

    def __str__(self):
        return f"{self.user} · level {self.level} · {self.choice}"
