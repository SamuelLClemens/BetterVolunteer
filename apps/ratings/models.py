"""Reviews of nonprofits and their reports, private ratings of coordinators, endorsements that stay private until the volunteer accepts them (slice C8), and a nonprofit's private ratings of volunteers and red flags (slice RT1)."""

from decimal import ROUND_HALF_UP, Decimal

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
RECORD_KINDS = [("rating", _("Rating")), ("flag", _("Red flag"))]
DECISIONS = [("upheld", _("Staff kept it")), ("removed", _("Staff removed it"))]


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


class VolunteerRecord(models.Model):
    """A nonprofit's rating of a volunteer, or a red flag about one (slice RT1). Private: only the volunteer and the recording nonprofit's owners, admins and coordinators read it (`records.may_read`), and staff only once the volunteer asked them to review it. A flag's end and a rating's overall are worked out from these columns when read, never stored."""

    org = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="volunteer_records"
    )
    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="records_about_me"
    )
    author = models.ForeignKey(  # the team member who wrote it; the nonprofit keeps the record if they leave
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    author_role = models.CharField(max_length=12, choices=ROLES)  # their role when they wrote it
    kind = models.CharField(max_length=6, choices=RECORD_KINDS)
    scores = models.JSONField(default=dict, blank=True)  # a rating: {category key: 1 to 5}
    reason = models.CharField(max_length=30, blank=True)  # a flag: a key of `flag_reasons`
    created_at = models.DateTimeField(auto_now_add=True)  # posted; a flag's months count from here
    edited_at = models.DateTimeField(null=True, blank=True)  # the team's latest change
    reply = models.TextField(max_length=600, blank=True)  # the volunteer's answer, read by the team
    replied_at = models.DateTimeField(null=True, blank=True)
    appealed_at = models.DateTimeField(null=True, blank=True)  # the volunteer asked staff to review
    decision = models.CharField(max_length=8, blank=True, choices=DECISIONS)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decision_note = models.TextField(max_length=300, blank=True)  # staff's words to the volunteer

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["volunteer", "kind"]),
            models.Index(fields=["org", "kind"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["org", "volunteer"],
                condition=Q(kind="rating"),
                name="one_volunteer_rating_each",
            ),
            models.CheckConstraint(
                condition=Q(kind="rating", reason="") | Q(kind="flag", reason__gt=""),
                name="record_kind_fits_its_fields",
            ),
            models.CheckConstraint(
                condition=Q(decision="") | Q(appealed_at__isnull=False, decided_at__isnull=False),
                name="record_decision_follows_an_appeal",
            ),
        ]

    def __str__(self):
        return f"{self.org} -> {self.volunteer} · {self.kind}"

    @property
    def is_flag(self):
        return self.kind == "flag"

    @property
    def appeal_state(self):
        """ "none", "open" (waiting for staff), "upheld" or "removed"."""
        if self.decision:
            return self.decision
        return "open" if self.appealed_at else "none"

    @property
    def overall(self):
        """A rating's overall: the mean of the categories rated, to one decimal. None for a flag or an empty rating."""
        marks = [int(mark) for mark in self.scores.values()] if self.kind == "rating" else []
        if not marks:
            return None
        return (Decimal(sum(marks)) / len(marks)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
