"""A member's card number: random, never the database id. The level itself is computed from verified hours, not stored."""

from django.conf import settings
from django.db import models


class Card(models.Model):
    """One card per person, created the first time they open it; deleting the account deletes it."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_card"
    )
    number = models.CharField(max_length=12, unique=True)
    version = models.PositiveIntegerField(
        default=1
    )  # P1: a printed card's QR carries NUMBER and VERSION; reissuing raises it and the old card reads "replaced"
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.number


class CardReissue(models.Model):
    """One reissue of a card (P1): which version it replaced and who did it. Add-only; the number never changes."""

    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="reissues")
    replaced_version = models.PositiveIntegerField()
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )  # the member, or the team member who did it
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"card {self.card_id} · v{self.replaced_version}"
