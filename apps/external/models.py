"""Days listed from an organisation's own calendar: the feed address an approved organisation adds, and the days read from it. Nothing else in the site points at these rows (a test walks every relation)."""

from django.conf import settings
from django.db import models


class ExternalSource(models.Model):
    """One calendar address an approved organisation gave us. The market is the organisation's country, read when shown."""

    org = models.OneToOneField(
        "orgs.Organization",
        on_delete=models.CASCADE,
        related_name="calendar_feed",
        null=True,
        blank=True,
    )  # empty for a public-data source (`provider`), which names its own market and label
    provider = models.CharField(
        max_length=20, blank=True
    )  # "" = an organisation's calendar; "nps" = National Park Service
    market = models.CharField(max_length=2, blank=True)  # a provider source's country (IL or US)
    label = models.CharField(max_length=80, blank=True)  # a provider source's public name
    url = models.URLField(max_length=500)
    enabled = models.BooleanField(default=True)  # staff can switch one source off at once
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    added_at = models.DateTimeField(auto_now_add=True)
    last_try_at = models.DateTimeField(null=True, blank=True)
    last_ok_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=20, blank=True)  # a short code, never a response body
    last_count = models.PositiveIntegerField(default=0)
    failures = models.PositiveSmallIntegerField(default=0)  # in a row

    def __str__(self):
        return f"{self.display_name} calendar"

    @property
    def display_name(self):
        return self.org.name if self.org_id else self.label

    @property
    def country(self):
        """The market this source's days belong to (M1)."""
        return self.org.country if self.org_id else self.market

    @property
    def home(self):
        """Where a reader goes when an entry names no page of its own: the organisation's site, or the public source's home page."""
        from .providers import get  # noqa: PLC0415

        if self.org_id:
            return self.org.website or self.org.get_absolute_url()
        provider = get(self.provider)
        return provider.home if provider else ""


class ExternalDay(models.Model):
    """One dated opportunity read from a source. No organiser data, no raw payload; reloadable from the source."""

    STATUSES = [
        ("active", "Active"),
        ("withdrawn", "Withdrawn"),  # the source dropped it
        ("hidden", "Hidden"),  # staff hid it; an import never brings it back
        ("removal_requested", "Removal requested"),
    ]
    source = models.ForeignKey(ExternalSource, on_delete=models.CASCADE, related_name="days")
    external_id = models.CharField(
        max_length=64
    )  # a hash of the feed's id and start: unique per source
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=300, blank=True)
    place = models.CharField(max_length=150, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    timezone = models.CharField(max_length=64)
    all_day = models.BooleanField(default=False)
    time_note = models.CharField(
        max_length=40, blank=True
    )  # a start time given without a zone, shown as text
    local_date = models.DateField()  # the day on its own clock; the calendar places it here
    original_url = models.URLField(
        max_length=500, blank=True
    )  # the day's own page when the feed names one
    org_name = models.CharField(
        max_length=120, blank=True
    )  # the organiser a public-data source names (an organisation, never a person)
    organization = models.ForeignKey(
        "orgs.Organization",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )  # the registered nonprofit of that exact name in the same country, when there is one
    city = models.CharField(max_length=80, blank=True)  # city level only
    blurb = models.CharField(max_length=160, blank=True)  # one line in our own words
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUSES, default="active")
    content_hash = models.CharField(max_length=64)
    report_count = models.PositiveSmallIntegerField(
        default=0
    )  # OF4: how many times readers reported this day (a count only, never who or why); staff read it in the admin

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "external_id"], name="one_row_per_feed_day")
        ]
        indexes = [models.Index(fields=["status", "expires_at"], name="external_live")]
        ordering = ["starts_at", "id"]

    def __str__(self):
        return self.title

    @property
    def country(self):
        """The market this entry belongs to: its source's (M1)."""
        return self.source.country

    @property
    def link(self):
        """The outbound address a reader follows: the entry's own page, else its source's home."""
        return self.original_url or self.source.home
