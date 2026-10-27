"""Reviews of nonprofits and their reports, private ratings of coordinators, and endorsements that stay private until the volunteer accepts them (slice C8)."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.orgs.models import ROLES, Organization

STAR_CHOICES = [(n, str(n)) for n in range(1, 6)]
ASPECTS = [  # the optional marks beside the stars: the field name on Review and its label
    ("impact", _("Impact")),
    ("organization", _("Organisation")),
    ("safety", _("Safety")),
    ("coordination", _("Coordinators")),
]
REVIEW_STATES = [("published", _("Published")), ("hidden", _("Hidden by our team"))]
REPORT_REASONS = [
    ("inaccurate", _("It is not accurate")),
    ("abusive", _("It is abusive or hateful")),
    ("private", _("It shares private information")),
    ("other", _("Something else")),
]
ENDORSEMENT_STATES = [
    ("pending", _("Waiting for the volunteer")),
    ("accepted", _("Accepted")),
    ("declined", _("Declined")),
]


def _one_to_five(field):
    return Q(**{f"{field}__isnull": True}) | Q(**{f"{field}__gte": 1, f"{field}__lte": 5})


class Review(models.Model):
    """A volunteer's review of a nonprofit where they have verified hours. Public once the nonprofit is approved; only staff can hide it."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews"
    )
    stars = models.PositiveSmallIntegerField(choices=STAR_CHOICES)
    impact = models.PositiveSmallIntegerField(null=True, blank=True, choices=STAR_CHOICES)
    organization = models.PositiveSmallIntegerField(null=True, blank=True, choices=STAR_CHOICES)
    safety = models.PositiveSmallIntegerField(null=True, blank=True, choices=STAR_CHOICES)
    coordination = models.PositiveSmallIntegerField(null=True, blank=True, choices=STAR_CHOICES)
    body = models.TextField(max_length=1000, blank=True)
    status = models.CharField(max_length=10, choices=REVIEW_STATES, default="published")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    reply = models.TextField(max_length=600, blank=True)  # the nonprofit answers once, in public
    replied_at = models.DateTimeField(null=True, blank=True)
    replied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["org", "status"])]
        constraints = [
            models.UniqueConstraint(fields=["org", "user"], name="one_review_each"),
            models.CheckConstraint(
                condition=Q(stars__gte=1, stars__lte=5), name="review_stars_in_range"
            ),
            models.CheckConstraint(
                condition=_one_to_five("impact")
                & _one_to_five("organization")
                & _one_to_five("safety")
                & _one_to_five("coordination"),
                name="review_aspects_in_range",
            ),
        ]

    def __str__(self):
        return f"{self.org} · {self.user} · {self.stars} stars"

    @property
    def is_published(self):
        return self.status == "published"

    @property
    def aspect_marks(self):
        """(label, mark) for each aspect the reviewer answered."""
        return [(label, getattr(self, name)) for name, label in ASPECTS if getattr(self, name)]


class ReviewReport(models.Model):
    """A signed-in person's report of a review, for staff to read. A report never hides a review by itself."""

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    reason = models.CharField(max_length=10, choices=REPORT_REASONS)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["review", "reporter"], name="one_report_each")
        ]

    def __str__(self):
        return f"{self.review_id} · {self.reason}"


class CoordinatorRating(models.Model):
    """A volunteer's private rating of a coordinator who verified their hours: approve or not, and a note. Never shown with the volunteer's name."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="coord_ratings")
    coordinator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings_received"
    )
    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings_given"
    )
    approve = models.BooleanField()
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["org", "coordinator", "volunteer"], name="one_rating_each"
            )
        ]

    def __str__(self):
        return f"{self.org} · {self.coordinator} · {'approve' if self.approve else 'not'}"


class Endorsement(models.Model):
    """Skills (and perhaps a recommendation) a coordinator gives a volunteer. Only the volunteer sees it until they accept it; an edit asks them again."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="endorsements")
    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="endorsements"
    )
    endorser = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="endorsements_given"
    )
    endorser_role = models.CharField(max_length=12, choices=ROLES)  # the role when it was written
    skills = models.JSONField(default=list)  # keys listed in data/ratings.json
    recommendation = models.TextField(max_length=600, blank=True)
    status = models.CharField(max_length=10, choices=ENDORSEMENT_STATES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        indexes = [models.Index(fields=["volunteer", "status"])]
        constraints = [
            models.UniqueConstraint(
                fields=["org", "volunteer", "endorser"], name="one_endorsement_each"
            ),
            models.CheckConstraint(
                condition=~Q(status__in=["accepted", "declined"]) | Q(decided_at__isnull=False),
                name="endorsement_decided_has_a_time",
            ),
        ]

    def __str__(self):
        return f"{self.org} · {self.endorser} → {self.volunteer} · {self.status}"

    @property
    def is_accepted(self):
        return self.status == "accepted"
