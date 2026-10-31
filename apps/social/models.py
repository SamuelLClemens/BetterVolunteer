"""Community tables: the one opt-in switch (with a random code), who follows whom, suggestions a person hid, and friends who joined through an invite link."""

import secrets

from django.conf import settings
from django.db import models
from django.db.models import F, Q


def new_code():
    """Twelve random characters: never the name, the email or the id of anyone."""
    return secrets.token_urlsafe(9)


class Preference(models.Model):
    """One row per person, made the first time they open the community page. Off by default: nobody is shown to anyone until the person turns it on."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_preference"
    )
    code = models.CharField(
        max_length=16, unique=True, default=new_code
    )  # in the invite link, and in the address of a follow or hide button
    discoverable = models.BooleanField(default=False)
    discoverable_since = models.DateTimeField(
        null=True, blank=True
    )  # when the person last turned it on
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code


class Follow(models.Model):
    """One person follows another they have met. Turning the switch off hides the row from both sides and deletes nothing."""

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_following"
    )
    followee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_followers"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "followee"], name="social_follow_once"),
            models.CheckConstraint(
                condition=~Q(follower=F("followee")), name="social_follow_not_self"
            ),
        ]

    def __str__(self):
        return f"{self.follower_id} follows {self.followee_id}"  # ids, never names or emails


class Hidden(models.Model):
    """`user` chose Not now for `other`: neither sees the other in a suggestion, a follow list or a count. `user` can show them again."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_hidden"
    )
    other = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "other"], name="social_hidden_once"),
            models.CheckConstraint(condition=~Q(user=F("other")), name="social_hidden_not_self"),
        ]

    def __str__(self):
        return f"{self.user_id} hid {self.other_id}"


class Referral(models.Model):
    """A friend who joined in the browser that had opened an invite link. The inviter is told only how many. If the friend later deletes their account the row stays without a person, so a badge earned is never lost."""

    inviter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_referrals"
    )
    invitee = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="social_referred_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.inviter_id} invited {self.invitee_id}"
