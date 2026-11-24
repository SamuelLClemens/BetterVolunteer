"""The Outbox: every email the sandbox would have sent, kept as made-up mail in the database."""

from django.db import models


class SandboxEmail(models.Model):
    """One message the site handed to the mail backend (sign-in codes, reminders, digests, invitations)."""

    sent_at = models.DateTimeField(auto_now_add=True)
    sender = models.CharField(max_length=200)
    recipients = models.TextField()  # comma separated
    subject = models.CharField(max_length=300)
    body = models.TextField()

    class Meta:
        ordering = ["-sent_at", "-id"]

    def __str__(self):
        return f"{self.subject} to {self.recipients}"
