"""Near-me search tables: a nonprofit's city point and the causes it chose. The point belongs to the nonprofit (its city), never to a visitor."""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.orgs.models import COUNTRIES, Organization


class OrgPlace(models.Model):
    """Where a nonprofit's city is, rounded to two decimals; empty when the city is not in data/places.json."""

    org = models.OneToOneField(Organization, on_delete=models.CASCADE, related_name="place")
    country = models.CharField(
        max_length=5
    )  # copied from the organization so one index serves the search
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["country", "latitude"], name="nearme_by_country_lat")]

    def __str__(self):
        return f"{self.org_id} {self.country}"


class OrgCause(models.Model):
    """One cause (a slug from apps/events/data/causes.json) a nonprofit says it serves."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="causes")
    cause = models.CharField(max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "cause"], name="one_cause_per_org")]
        indexes = [models.Index(fields=["cause", "org"], name="nearme_by_cause")]

    def __str__(self):
        return f"{self.org_id} {self.cause}"


def new_token():
    return secrets.token_urlsafe(24)


class SavedSearch(models.Model):
    """One saved set of opportunity filters of one member in one country (FD1, the Find page). The filters are a query string (`Find.canonical`), never a position: a browser position is never sent. Stopping keeps the row (`stopped_at`) so the member can switch it on again; deleting the account deletes it."""

    CADENCES = [("daily", "Daily"), ("weekly", "Weekly")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    country = models.CharField(max_length=5, choices=COUNTRIES)
    query = models.CharField(max_length=500)
    cadence = models.CharField(max_length=8, choices=CADENCES, default="weekly")
    token = models.CharField(max_length=40, unique=True, default=new_token)
    created_at = models.DateTimeField(auto_now_add=True)
    last_checked_at = models.DateTimeField(
        default=timezone.now
    )  # opportunities posted after this are "new" to the member
    last_sent_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "country", "query"], name="find_one_each")
        ]

    def __str__(self):
        return f"{self.cadence} search of user {self.user_id}"

    @property
    def active(self):
        return self.stopped_at is None
