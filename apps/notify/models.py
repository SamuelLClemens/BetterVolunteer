"""Notify tables: the add-only notice log, one row per email choice turned off, the member's language for emails, and each UTC day's email count."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

EMAIL_STATES = [
    ("none", "This kind sends no email"),
    ("queued", "Waiting to be emailed"),
    ("sending", "Being emailed now"),
    ("sent", "Emailed"),
    ("opted_out", "The member turned this kind's email off"),
    ("over_ceiling", "Skipped: the day's email ceiling was reached"),
    ("failed", "The mail server refused it; not retried"),
]


class Notice(models.Model):
    """One notice for one member. Add-only: a notice is marked read and never edited or deleted (it goes only with the member's account).

    `facts` holds the few values the text is drawn from (a nonprofit's public name, a length, a date, the number of an entry), never
    a note's text or another member's detail; the words are written when the notice is shown, in the reader's language (`kinds.py`).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notices"
    )
    kind = models.CharField(max_length=40)
    key = models.CharField(
        max_length=80, blank=True
    )  # names what the notice is about, so a job that runs twice makes it once
    facts = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True, blank=True)
    email = models.CharField(max_length=12, choices=EMAIL_STATES, default="none")
    emailed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "read_at"], name="notify_unread")]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "kind", "key"],
                condition=~Q(key=""),
                name="notify_once_per_key",
            )
        ]

    def __str__(self):
        return f"{self.kind} #{self.pk}"


class EmailOptOut(models.Model):
    """The member turned this kind's email off. Email is on for every kind until a row exists; the notice in the app stays regardless."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notice_email_off"
    )
    kind = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "kind"], name="notify_one_opt_out")]

    def __str__(self):
        return f"{self.kind} email off for user {self.user_id}"


class Recipient(models.Model):
    """The language a member last used, so an email is written in it (the account has no language setting of its own)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notice_recipient"
    )
    language = models.CharField(max_length=10)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.language} for user {self.user_id}"


class EmailDay(models.Model):
    """What notice email did on one UTC day. Sign-in emails are not counted here (Resend's own dashboard has the total)."""

    day = models.DateField(primary_key=True)
    sent = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)  # over the ceiling: in-app only
    failed = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-day"]

    def __str__(self):
        return f"{self.day}: {self.sent} sent"
