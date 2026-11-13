"""Job openings of nonprofits and the reports members send about them. An opening links out to the nonprofit's own page or contact; nothing about an applicant is stored."""

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.events import causes
from apps.orgs.models import COUNTRIES, Organization

KINDS = [
    ("full_time", _("Full-time")),
    ("part_time", _("Part-time")),
    ("internship", _("Internship")),
    ("contract", _("Contract")),
]
STATUSES = [("open", _("Open")), ("closed", _("Closed")), ("hidden", _("Hidden by our team"))]


class JobOpening(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="jobs")
    title = models.CharField(max_length=120)
    summary = models.TextField(max_length=1000)
    cause = models.CharField(max_length=40, blank=True)  # a slug of apps/events/data/causes.json
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=5, choices=COUNTRIES)  # the nonprofit's, copied on save
    latitude = models.FloatField(null=True, blank=True)  # the city's point (nearme places)
    longitude = models.FloatField(null=True, blank=True)
    remote = models.BooleanField(default=False)
    kind = models.CharField(max_length=12, choices=KINDS)
    apply_url = models.URLField(max_length=500, blank=True)  # https only; the nonprofit's own page
    contact = models.CharField(
        max_length=200, blank=True
    )  # or how to reach the nonprofit, plain text
    posted_on = models.DateField(default=timezone.localdate)
    expires_on = models.DateField()
    status = models.CharField(max_length=8, choices=STATUSES, default="open")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-posted_on", "-id"]
        indexes = [models.Index(fields=["country", "status", "expires_on"], name="jobs_by_country")]

    def __str__(self):
        return f"{self.title} ({self.org_id})"

    def get_absolute_url(self):
        return reverse("jobs:detail", kwargs={"pk": self.pk})

    @property
    def cause_name(self):
        return causes.label(self.cause) if self.cause else ""

    @property
    def is_live(self):
        return self.status == "open" and self.expires_on >= timezone.localdate()


class JobReport(models.Model):
    """One member's report about one opening; the reason comes from data/jobs.json. Once per member and opening."""

    job = models.ForeignKey(JobOpening, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    reason = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job", "reporter"], name="one_job_report_each")
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.job_id} {self.reason}"
