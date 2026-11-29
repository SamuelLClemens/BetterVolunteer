"""The tables of recaps, kudos, follows and day chat (slice SO2): a recap made at check-out, the number a nonprofit reports for a day, kudos between people who met, the nonprofits a member follows and whether connections may see they are going, and a day's chat messages with their reports."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.audience.models import CONNECTIONS, ONLY_ME

USER = settings.AUTH_USER_MODEL
RECAP_AUDIENCES = [(ONLY_ME, "Only me"), (CONNECTIONS, "Connections")]


class DayOutcome(models.Model):
    """What a nonprofit's team reports a day achieved: a number and what it counts ("600", "meals packed"). The site does not check it, so every page says the team reports it."""

    event = models.OneToOneField("events.Event", on_delete=models.CASCADE, related_name="outcome")
    count = models.PositiveIntegerField()
    what = models.CharField(max_length=60)
    recorded_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    recorded_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(count__gte=1, count__lte=1_000_000), name="outcome_count_in_range"
            )
        ]

    def __str__(self):
        return f"{self.count} {self.what}"


class Recap(models.Model):
    """One member's recap of one day, made when their check-out was saved. `shared_with` is its audience: Only me until the member shares it with their connections."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="recaps")
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="recaps")
    checked_out_at = models.DateTimeField()
    shared_with = models.CharField(max_length=12, choices=RECAP_AUDIENCES, default=ONLY_ME)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-checked_out_at", "-id"]
        indexes = [
            models.Index(fields=["shared_with", "checked_out_at"], name="recap_shared_recent")
        ]
        constraints = [
            models.UniqueConstraint(fields=["user", "event"], name="one_recap_per_person_per_day")
        ]

    def __str__(self):
        return f"recap of day {self.event_id}"


class Kudos(models.Model):
    """One tap of thanks from the fixed list, from a member to a person they met on a day. The receiver sees the kind and the day, never the giver."""

    giver = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="kudos_given")
    receiver = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="kudos_received")
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="kudos")
    kind = models.CharField(max_length=24)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["giver", "receiver", "event"], name="one_kudos_per_pair_per_day"
            ),
            models.CheckConstraint(condition=~Q(giver=F("receiver")), name="kudos_not_to_self"),
        ]

    def __str__(self):
        return f"kudos {self.kind} on day {self.event_id}"


class OrgFollow(models.Model):
    """A member follows a nonprofit. Private: the nonprofit sees no follower, no list and no count."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="org_follows")
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="followers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "org"], name="follow_a_nonprofit_once")
        ]

    def __str__(self):
        return f"{self.user_id} follows organisation {self.org_id}"


class Preference(models.Model):
    """One row per member, made when they first choose. `show_going` (off by default): connections who opted in see how many connections are going to a day."""

    user = models.OneToOneField(USER, on_delete=models.CASCADE, related_name="belonging_preference")
    show_going = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"preference of {self.user_id}"


class ChatMessage(models.Model):
    """One message in a day's chat, written by someone signed up for the day. Staff can hide it; nothing else edits it."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="chat_messages"
    )
    author = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="chat_messages")
    body = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["event", "created_at"], name="chat_by_day")]

    def __str__(self):
        return f"chat message {self.pk} on day {self.event_id}"


class ChatReport(models.Model):
    """A member's report of a chat message, with a reason from the fixed list. Once per member and message; staff settle it in the admin."""

    reporter = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=24)
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=12, blank=True)  # "hidden" or "reviewed", once settled
    settled_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["reporter", "message"], name="chat_report_once")
        ]

    def __str__(self):
        return f"report of chat message {self.message_id} · {self.reason}"
