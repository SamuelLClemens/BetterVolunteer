"""A credential a member holds (PS1): the signed Open Badges 3.0 text of one badge or level, issued by the member's own country, with the audience the member chose (apps.audience). And the record that a credential from the other country was recognised here. Nothing is stored about who opened an address."""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.audience.models import Shared

USER = settings.AUTH_USER_MODEL
BADGE, LEVEL = "badge", "level"
KINDS = [(BADGE, "Badge"), (LEVEL, "Level")]


def new_token():
    return secrets.token_urlsafe(18)


class Credential(Shared):
    """One credential, issued once per achievement: the same address after a re-issue. The signed text is a snapshot; opening the address checks it again against the member's record."""

    owner = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="credentials")
    kind = models.CharField(max_length=8, choices=KINDS)
    code = models.CharField(max_length=60)  # "regular:gold" for a badge tier, "7" for a level
    name = models.CharField(max_length=120)  # English, as signed
    issuer_country = models.CharField(max_length=2)  # the market of the member when it was issued
    token = models.CharField(max_length=32, unique=True, default=new_token)  # the public address
    jwt = models.TextField()  # the signed credential
    issued_at = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "kind", "code"], name="credentials_one_each")
        ]
        ordering = ["kind", "code"]

    def __str__(self):
        return f"{self.owner_id}: {self.name}"


class Recognised(models.Model):
    """A credential of the other country that this member presented and this site accepted, kept for as long as it is valid. Holds the facts, never the signed text."""

    owner = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="recognised")
    issuer_country = models.CharField(max_length=2)
    jti = models.CharField(max_length=80, unique=True)  # the credential's own id: once only
    kind = models.CharField(max_length=8, choices=KINDS)
    code = models.CharField(max_length=60)
    name = models.CharField(max_length=120)
    level = models.PositiveSmallIntegerField(default=0)  # the fruit level of a level credential
    valid_until = models.DateTimeField()
    recognised_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-recognised_at"]

    def __str__(self):
        return f"{self.owner_id}: {self.name} ({self.issuer_country})"
