"""Company volunteering (slice BZ2): a business's claimed work email domains, its colleagues' opt-in places on the team with their consent, team days with nonprofits, challenges, paid volunteer time and the volunteer grant pledge. Nothing here stores a work address, an hour or a name of a figure: counts are worked out from the hours table each time a page is drawn, and the money of a grant is paid outside the site."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class WorkDomain(models.Model):
    """A business's claim on one work email domain; colleagues whose confirmed address ends in a checked domain may join its team. Staff check each claim in the admin; one business at a time holds a domain."""

    business = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="work_domains"
    )
    domain = models.CharField(max_length=253, unique=True)  # lower case, without www
    checked = models.BooleanField(default=False)  # staff looked at the claim
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["domain"]

    def __str__(self):
        return self.domain


class Employee(models.Model):
    """One member's place on one business's volunteering team: opt-in, one team for each person. `counting_since` is the consent: the day from which the member's verified hours count in the team's figures (empty: nothing counts). Stopping empties it, and starting again sets it to that day, so hours worked while it was empty never count."""

    business = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="employees"
    )
    member = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company_team"
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    counting_since = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["joined_at", "id"]

    def __str__(self):
        return f"Team place at business {self.business_id}"  # never the member: no name is listed with a place


class TeamDay(models.Model):
    """A business team's wish to bring colleagues to one volunteer day of a nonprofit; the nonprofit's team accepts or declines. Accepting holds no places: colleagues sign up on the day's page as anyone does."""

    STATES = [
        ("proposed", _("Waiting for the nonprofit")),
        ("accepted", _("Accepted")),
        ("declined", _("Declined")),
        ("withdrawn", _("Withdrawn by the business")),
    ]

    business = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="team_days"
    )
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="team_days")
    expected = models.PositiveSmallIntegerField()  # how many colleagues the business hopes to bring
    state = models.CharField(max_length=10, choices=STATES, default="proposed")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "event"], name="one_team_day_per_business_and_day"
            ),
            models.CheckConstraint(
                condition=Q(expected__gte=1), name="team_day_expects_at_least_one"
            ),
        ]

    def __str__(self):
        return f"Team day {self.pk}: {self.state}"


class Challenge(models.Model):
    """A goal a business sets its team: a number of verified hours between two days. Its progress is worked out from the counted hours, under the floor of 10 people."""

    business = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="challenges"
    )
    name = models.CharField(max_length=60)
    goal_hours = models.PositiveIntegerField()
    starts_on = models.DateField()
    ends_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ends_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_on__gte=F("starts_on")), name="challenge_ends_on_or_after_start"
            ),
            models.CheckConstraint(condition=Q(goal_hours__gte=1), name="challenge_goal_is_hours"),
        ]

    def __str__(self):
        return self.name


class Policy(models.Model):
    """What a business states about its team's volunteering: the paid volunteer hours it offers each colleague a year (0 or no row: none stated). The site shows it and compares it with verified hours; it neither enforces nor records pay."""

    business = models.OneToOneField(
        "orgs.Organization", on_delete=models.CASCADE, related_name="company_policy"
    )
    vto_hours = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"{self.vto_hours} paid hours a year"


class Grant(models.Model):
    """A business's volunteer grant pledge (item 152): an amount for each verified hour its counted colleagues work at a nonprofit of its own country, paid by the business to the nonprofit outside the site. The site stores and shows it and never moves money. A change of rate ends this row and starts another, so past hours keep the rate they were worked under."""

    business = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="volunteer_grants"
    )
    per_hour = models.PositiveIntegerField()  # the smallest unit of `currency` (cents, agorot)
    currency = models.CharField(max_length=3)
    started_on = models.DateField()
    ended_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-started_on", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["business"],
                condition=Q(ended_on__isnull=True),
                name="one_live_volunteer_grant_per_business",
            ),
            models.CheckConstraint(condition=Q(per_hour__gte=1), name="grant_pays_something"),
            models.CheckConstraint(
                condition=Q(ended_on__isnull=True) | Q(ended_on__gte=F("started_on")),
                name="grant_ends_on_or_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.per_hour} {self.currency} for each verified hour"

    @property
    def live(self):
        return self.ended_on is None
