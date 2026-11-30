"""The tables of after-good socials (slice SO3): a social a partner business hosts after a volunteer day, and a member's reply to it. The country is never stored here: it is the day's. The replies are private to the member (no admin page)."""

from django.conf import settings
from django.db import models
from django.db.models import Q

STATES = [
    ("proposed", "Waiting for the nonprofit"),
    ("accepted", "Accepted"),
    ("declined", "Declined by the nonprofit"),
    ("cancelled", "Cancelled by the business"),
]
ANSWERS = [("going", "Going"), ("no", "Not for me")]


class Social(models.Model):
    """One social: a business, a day, a place and time, a size limit. It shows to members only once the day's nonprofit accepted it."""

    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="socials")
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="socials")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    starts_at = models.DateTimeField()
    place = models.CharField(max_length=120)
    capacity = models.PositiveSmallIntegerField()
    perk = models.CharField(max_length=120, blank=True)  # one plain line; shown as Sponsored
    alcohol = models.BooleanField(default=False)
    state = models.CharField(max_length=9, choices=STATES, default="proposed")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "org"],
                condition=~Q(state__in=("declined", "cancelled")),
                name="one_live_social_per_business_and_day",
            )
        ]

    def __str__(self):
        return f"{self.org} after {self.event}"


class Reply(models.Model):
    """One member's answer to a social. "no" hides the social from that member for good; "going" counts against the size limit. Deleted `reply_keep_days` after the social."""

    social = models.ForeignKey(Social, on_delete=models.CASCADE, related_name="replies")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_replies"
    )
    answer = models.CharField(max_length=5, choices=ANSWERS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["social", "user"], name="one_reply_each_per_social")
        ]

    def __str__(self):
        return f"{self.user} {self.answer} {self.social_id}"
