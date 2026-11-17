"""The one thing quests store: the causes a member chose to follow, private to the member. Quests, stamps, the rhythm and the level-up are worked out from verified hours each time and never stored."""

from django.conf import settings
from django.db import models


class MemberCause(models.Model):
    """One cause (a slug from apps/events/data/causes.json) a member follows. Only that member sees it; deleting the account deletes it and "Download my data" includes it."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followed_causes"
    )
    cause = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cause"]
        constraints = [models.UniqueConstraint(fields=["user", "cause"], name="one_followed_cause")]

    def __str__(self):
        return f"{self.user_id} {self.cause}"
