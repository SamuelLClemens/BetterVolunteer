"""The Community Pool's people (G6): the nonprofits that staff made referral partners, and a partner's nomination of a member for first access to donated units, which the member accepts and which lasts about six months. A nomination stores the member, the partner, its state and its end date, never a reason (docs/VISION.md section 8)."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.orgs.models import Organization

User = settings.AUTH_USER_MODEL
NOMINATION_STATES = [
    ("offered", _("Waiting for the member")),
    ("active", _("Accepted")),
    ("declined", _("Declined by the member")),
    ("ended", _("Ended by the partner")),
]


class ReferralPartner(models.Model):
    """A nonprofit that staff made a referral partner: its owners and admins may nominate members for the Community Pool, with the member's consent. Ending the role keeps the row; nominations made through it stop counting."""

    org = models.OneToOneField(
        Organization, on_delete=models.CASCADE, related_name="referral_partner"
    )
    granted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    since = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.org} (referral partner)"

    @property
    def live(self):
        return self.ended_at is None

    def clean(self):
        if self.org_id and self.org.kind != "nonprofit":
            raise ValidationError(_("Only a nonprofit can be a referral partner."))


class Nomination(models.Model):
    """One partner's nomination of one member for first access to donated units. Offered by the partner, then accepted or declined by the member; once accepted it ends at `expires_at`. Only the member, the partner, the state and the end date are stored, never why. Deleted with the member's account."""

    member = models.ForeignKey(User, on_delete=models.CASCADE, related_name="nominations")
    partner = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="nominations")
    state = models.CharField(max_length=8, choices=NOMINATION_STATES, default="offered")
    expires_at = models.DateTimeField()  # offered: the answer is due; active: the priority ends

    class Meta:
        ordering = ["pk"]
        indexes = [models.Index(fields=["state", "expires_at"], name="benefits_nomination_live")]
        constraints = [
            models.UniqueConstraint(fields=["member", "partner"], name="benefits_one_nomination")
        ]

    def __str__(self):
        return f"{self.partner}: {self.state}"
