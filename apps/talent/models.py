"""Talent search's tables (slice TL1): a member's own choices (whether each kind of searcher may find them and which professional parts each sees), the messages and invitations sent to them, and a business's count of messages for the day."""

from django.conf import settings
from django.db import models

USER = settings.AUTH_USER_MODEL


class Openness(models.Model):
    """One member's choices. Nobody is ever found without a row whose flag is on. `ref` is the only name a searcher holds for the member (never the account number or the profile handle); it changes each time the member turns a flag off, so a reference kept from before opens nothing."""

    user = models.OneToOneField(USER, on_delete=models.CASCADE, related_name="talent")
    open_to_work = models.BooleanField(default=False)
    open_to_nonprofits = models.BooleanField(default=False)
    employer_parts = models.JSONField(default=list, blank=True)  # keys of professional.parts
    nonprofit_parts = models.JSONField(default=list, blank=True)
    share_area = models.BooleanField(default=False)  # the metro area of the member's city
    show_name = models.BooleanField(default=False)
    ref = models.CharField(max_length=32, unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"talent choices {self.pk}"


class Contact(models.Model):
    """A message from a business or an invitation from a nonprofit to a member who is open to it. `delivered` is False when the member had blocked the sender or our team hid the sender's sending: the row stays and the sender sees nothing different. The member sees only delivered rows."""

    MESSAGE, INVITATION = "message", "invitation"
    KINDS = ((MESSAGE, "message"), (INVITATION, "invitation"))

    kind = models.CharField(max_length=10, choices=KINDS)
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    org_name = models.CharField(max_length=120)  # as it was when sent
    sender = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    member = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    role = models.CharField(max_length=120, blank=True)  # an invitation's role
    body = models.TextField(max_length=4000)
    delivered = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["member", "kind", "-created_at"], name="talent_inbox")]

    def __str__(self):
        return f"talent {self.kind} {self.pk} · {self.created_at:%Y-%m-%d}"


class OrgDay(models.Model):
    """How many messages one business sent in one UTC day, blocked ones included, so the cap says nothing about a block."""

    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "day"], name="talent_org_day")]

    def __str__(self):
        return f"talent day {self.day}"
