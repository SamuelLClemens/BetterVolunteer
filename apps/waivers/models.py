"""The tables of waivers (slice C14): a nonprofit's numbered waiver versions, the days that require one and each volunteer's acceptance (typed full name and date). Versions and acceptances are only added, never changed."""

from django.conf import settings
from django.db import models


class Waiver(models.Model):
    """One numbered version of an organization's waiver; the highest number is the current one."""

    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="waivers")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=120)
    body = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["org", "number"], name="waiver_number")]

    def __str__(self):
        return f"{self.org_id} v{self.number}"


class DayWaiver(models.Model):
    """A row means the day requires its organization's current waiver."""

    event = models.OneToOneField(
        "events.Event", on_delete=models.CASCADE, related_name="waiver_rule"
    )
    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"day {self.event_id} requires a waiver"


class Acceptance(models.Model):
    """A volunteer accepted one version: the full name and the date they typed, and when it was saved."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="waiver_acceptances"
    )
    waiver = models.ForeignKey(Waiver, on_delete=models.CASCADE, related_name="acceptances")
    full_name = models.CharField(max_length=120)
    typed_date = models.DateField()
    accepted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "waiver"], name="waiver_once")]

    def __str__(self):
        return f"{self.user_id} accepted {self.waiver_id}"
