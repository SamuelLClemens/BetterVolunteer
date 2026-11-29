"""The professional side's two tables (G11): the audience a member gave one part (a part with no row is Only me), and the record links a member made. A link stores only the SHA-256 of its token, so the address cannot be read back from the database; the member sees it once, when it is made."""

from django.conf import settings
from django.db import models

from apps.audience.models import Shared


class PartAudience(Shared):
    """Who sees one professional part (key from parts.PARTS) of one member: PV1's audience and lists, read by the one rule (apps.audience.services.can_see)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="professional_parts"
    )
    key = models.CharField(max_length=20)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "key"], name="professional_one_row_per_part")
        ]

    def __str__(self):
        return f"{self.user_id} · {self.key}: {self.audience}"


class RecordLink(models.Model):
    """One record link: the parts the member ticked (and whether their name shows), valid until `expires_at` unless `revoked_at` is set. Anyone holding the address may read exactly those parts until then."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="record_links"
    )
    token_hash = models.CharField(max_length=64, unique=True)  # SHA-256 of the token, hex
    parts = models.JSONField(default=list)  # part keys ticked when the link was made
    show_name = models.BooleanField(default=False)
    note = models.CharField(
        max_length=40, blank=True
    )  # the member's own label ("For the interview")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.user_id} · until {self.expires_at:%Y-%m-%d}"
