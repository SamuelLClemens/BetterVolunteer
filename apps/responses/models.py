"""A sign-up or role request a nonprofit's team has to answer, with the times that make a response median (slice N1)."""

from django.conf import settings
from django.db import models

from apps.events.models import Event
from apps.orgs.models import Organization

KINDS = [("signup", "Sign-up"), ("role_request", "Role request")]
# "" = still open; "withdrawn" = the person left first (not a response, never counted).
RESPONSES = [
    ("", "Open"),
    ("approved", "Approved"),
    ("declined", "Declined"),
    ("seen", "Seen"),
    ("messaged", "Messaged"),
    ("withdrawn", "Withdrawn"),
]


class Intake(models.Model):
    """One person's sign-up or role request at one nonprofit. `created_at` and `responded_at` are real timestamps written by the rules; the median is read from them and nothing else. Only the team of `org` reads these rows."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="intakes")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="intakes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=12, choices=KINDS)
    created_at = models.DateTimeField()
    response = models.CharField(max_length=10, choices=RESPONSES, blank=True, default="")
    responded_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    nudged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["org", "response", "created_at"], name="intake_org_open")]

    def __str__(self):
        return f"{self.user} · {self.event} · {self.kind}"
