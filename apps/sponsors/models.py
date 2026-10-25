"""A business's chosen sponsorship plan, and an append-only line for every change of it (no payment is taken in this slice)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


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
