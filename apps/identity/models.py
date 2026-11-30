"""The one table of identity checks (slice ID1): only the outcome is kept (verified or not, over 18, the date, the provider, its reference and, for a check in person, the team member and the kind of document); never a name, a document number, a date of birth or an image."""

from django.conf import settings
from django.db import models

METHODS = [("provider", "Provider"), ("in_person", "In person")]
STATES = [("pending", "Pending"), ("verified", "Verified"), ("declined", "Declined")]


class IdentityCheck(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="identity_checks"
    )  # deleting the account deletes its outcomes (legal item 517 may change this)
    method = models.CharField(max_length=10, choices=METHODS)
    state = models.CharField(max_length=10, choices=STATES, default="pending")
    over_18 = models.BooleanField(null=True)  # None: the check did not establish an age
    checked_on = models.DateField(null=True, blank=True)
    provider = models.CharField(max_length=20, blank=True)
    reference = models.CharField(max_length=80, blank=True, db_index=True)  # the provider's session
    moment = models.CharField(
        max_length=20, blank=True
    )  # why it was asked (docs/PLAN.md, decision 3)
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # the team member who saw the document (in person)
    org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    document_type = models.CharField(
        max_length=20, blank=True
    )  # in person: the kind, never its number
    provider_deleted_at = models.DateTimeField(
        null=True, blank=True
    )  # when the provider's session was deleted
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.user_id} {self.method} {self.state}"
