"""A member's card number: random, never the database id. The level itself is computed from verified hours, not stored."""

from django.conf import settings
from django.db import models


class Card(models.Model):
    """One card per person, created the first time they open it; deleting the account deletes it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_card"
    )
    number = models.CharField(max_length=12, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.number
