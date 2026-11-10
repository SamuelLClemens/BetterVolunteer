"""The contact page's messages (slice L6b): what a visitor wrote to the founder, kept for staff to read in the admin. Nothing is sent by email."""

from django.db import models


class ContactMessage(models.Model):
    name = models.CharField(max_length=80)
    email = models.EmailField(max_length=254)
    message = models.TextField(max_length=3000)
    language = models.CharField(max_length=10, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    answered = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.created_at:%Y-%m-%d})"
