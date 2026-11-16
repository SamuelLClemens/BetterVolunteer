"""Messaging tables (slice M2). A member's message, drafts kept until sent, the silent block, a report of a received message, the day's send count and a message queued for an unclaimed nonprofit. Nothing here is deleted by the app."""

from django.conf import settings
from django.db import models

USER = settings.AUTH_USER_MODEL


class Message(models.Model):
    """One message from a member to a member. `delivered` is False when the recipient had blocked the sender: the row stays (the sender's Sent list shows it like any other) but the recipient never sees it. `market` is the sender's market (IL or US); lists follow the visitor's market and never mix. A deleted sender's link is cleared and the text stays for the recipient."""

    sender = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    recipient = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    market = models.CharField(max_length=5)
    body = models.TextField(max_length=4000)
    org_name = models.CharField(
        max_length=200, blank=True
    )  # set when it was written to a nonprofit and released to its team
    delivered = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["recipient", "market", "-created_at"], name="msg_inbox")]

    def __str__(self):
        return f"message {self.pk} · {self.created_at:%Y-%m-%d}"


class Block(models.Model):
    """`blocker` does not want to hear from `blocked`. The blocked member is never told."""

    blocker = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    blocked = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="msg_block_once")
        ]

    def __str__(self):
        return f"{self.blocker_id} blocks {self.blocked_id}"


class Draft(models.Model):
    """The words a member typed and did not send (a refusal, the daily limit or the Save draft button keeps them). `target` is "u:<handle>" for a member or "r:<country>:<identifier>" for a nonprofit; one draft per member and target."""

    author = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    target = models.CharField(max_length=80)
    body = models.TextField(max_length=4000)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["author", "target"], name="msg_draft_one")]

    def __str__(self):
        return f"draft {self.pk}"


class MessageReport(models.Model):
    """A recipient's report of a message they received, with a reason from data/messaging.json. Once per member and message; staff read it in the admin."""

    reporter = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=24)
    created_at = models.DateTimeField(auto_now_add=True)
    # MS1: staff settled it, hidden or reviewed
    settled_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=12, blank=True)  # "hidden" or "reviewed", once settled
    settled_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["reporter", "message"], name="msg_report_once")
        ]

    def __str__(self):
        return f"report of message {self.message_id} · {self.reason}"


class SendDay(models.Model):
    """How many sends a member attempted on one UTC day (a blocked send counts like any other)."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "day"], name="msg_one_day_each")]

    def __str__(self):
        return f"{self.user_id} · {self.day} · {self.count}"


class QueuedMessage(models.Model):
    """A message to a nonprofit nobody has claimed yet. It waits here; the invitation to claim and read it is a later slice (`released_at` stays empty until then). The register entry is kept by country and number, not by link, because the register is reloaded."""

    sender = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    country = models.CharField(max_length=5)
    identifier = models.CharField(max_length=40)
    org_name = models.CharField(max_length=200)
    body = models.TextField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["country", "identifier"], name="msg_queue_by_org")]

    def __str__(self):
        return f"queued for {self.org_name} · {self.created_at:%Y-%m-%d}"


class NonprofitInvite(models.Model):
    """The one invitation email sent to an unclaimed nonprofit's public contact address, so a nonprofit is invited once whatever runs again. The row is made before the send and removed when the send does not happen, so only a sent email keeps its row. The address itself is not kept here."""

    country = models.CharField(max_length=5)
    identifier = models.CharField(max_length=40)
    state = models.CharField(max_length=10, default="sending")
    created_at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(
        max_length=10, default="messages"
    )  # SU1: "messages" (someone wrote to it) or "outreach" (a shortlisted nonprofit); the daily cap counts outreach
    address_key = models.CharField(
        max_length=64, blank=True
    )  # SU1: a keyed hash of the address written to (never the address), so one address is written to once whatever entries share it

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["country", "identifier"], name="msg_invite_once"),
            models.UniqueConstraint(
                fields=["address_key"],
                condition=~models.Q(address_key=""),
                name="msg_invite_address_once",
            ),
        ]

    def __str__(self):
        return f"invitation {self.country} {self.identifier} · {self.state}"


class SendingLine(models.Model):
    """One line each time staff hide or show a member's sending (MS1). The newest line of a member says whether their sending is hidden now. Add-only: the app never edits or deletes a line; deleting the account removes its lines."""

    member = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    hidden = models.BooleanField()
    reason = models.CharField(max_length=24, blank=True)
    by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["member", "id"], name="msg_sending_by_member")]

    def __str__(self):
        return f"sending {'hidden' if self.hidden else 'shown'} for member {self.member_id}"
