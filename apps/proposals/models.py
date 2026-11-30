"""The tables of event proposals (slice EV1): a proposal for a day that a claimed nonprofit may host, each participant's risk acceptance for such a day, and the reports that hide one. No table holds a price, an amount or a reward: hours never convert into money."""

from django.conf import settings
from django.db import models

STATUSES = (
    ("pending", "Waiting for the host"),
    ("accepted", "Accepted"),
    ("declined", "Declined"),
    ("withdrawn", "Withdrawn"),
)


class Proposal(models.Model):
    """One proposed volunteer day. When the host accepts, `event` is the ordinary day it became."""

    proposer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="day_proposals"
    )
    business = models.ForeignKey(  # set when a listed business proposes; empty for a volunteer
        "orgs.Organization",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="day_proposals",
    )
    host = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="hosted_proposals"
    )
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    title = models.CharField(max_length=120)
    description = models.TextField()
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=64)
    venue_name = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=80)
    place_country = models.CharField(max_length=2)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    radius_m = models.PositiveIntegerField()
    capacity = models.PositiveIntegerField(null=True, blank=True)
    host_text_version = models.CharField(max_length=40)  # the host statement accepted at posting
    host_typed_name = models.CharField(max_length=120)
    host_accepted_at = models.DateTimeField()
    event = models.OneToOneField(
        "events.Event",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="proposal",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    hidden = models.BooleanField(
        default=False
    )  # a report hides the day from every list until staff restore it
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.title} ({self.status})"


class RiskAcceptance(models.Model):
    """One participant's tick for one proposed day (18 or older, at their own risk). Only added, never changed."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="risk_acceptances"
    )
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="risk_ticks")
    text_version = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "event"], name="one_risk_tick")]

    def __str__(self):
        return f"{self.user_id} ticked {self.event_id}"


class EventReport(models.Model):
    """A signed-in person's report of a proposed day; the first one hides it until staff look."""

    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "reporter"], name="one_report")]

    def __str__(self):
        return f"report of {self.event_id}"
