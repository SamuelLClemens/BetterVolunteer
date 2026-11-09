"""The waiting list: one row per address, with what the person chose, the wording they agreed to and the steps they passed (sent, confirmed, invited, joined)."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import DOORS

COUNTRIES = [("IL", _("Israel")), ("US", _("United States")), ("other", _("Another country"))]


class Entry(models.Model):
    """An address that asked to be told when Better Volunteer opens to it. No IP address, name or free text beyond the optional city and organisation is kept."""

    email = models.EmailField(unique=True)  # lower case
    door = models.CharField(max_length=10, choices=DOORS)
    country = models.CharField(max_length=5, choices=COUNTRIES)
    language = models.CharField(max_length=10)
    city = models.CharField(max_length=80, blank=True)
    org_name = models.CharField(max_length=120, blank=True)
    category = models.CharField(
        max_length=30, blank=True
    )  # a founding partner's category (slug of apps/rewards perks.json)
    org_number = models.CharField(max_length=40, blank=True)
    consent_version = models.CharField(max_length=10)
    consent_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    token_hash = models.CharField(
        max_length=64, blank=True
    )  # hash of the confirmation link's secret
    confirm_sent_at = models.DateTimeField(
        null=True, blank=True
    )  # empty while waiting for room in the day's ceiling
    confirmed_at = models.DateTimeField(null=True, blank=True)
    invited_at = models.DateTimeField(null=True, blank=True)
    joined_at = models.DateTimeField(null=True, blank=True)
    user = models.OneToOneField(  # the account this address became; the row goes with it
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="waitlist_entry",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "waiting list"
        constraints = [
            models.UniqueConstraint(
                fields=["token_hash"], condition=~Q(token_hash=""), name="waitlist_one_token"
            )
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)
