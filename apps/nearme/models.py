"""Near-me search tables: a nonprofit's city point and the causes it chose. The point belongs to the nonprofit (its city), never to a visitor."""

from django.db import models

from apps.orgs.models import Organization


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
