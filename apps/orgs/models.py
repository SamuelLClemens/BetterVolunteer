"""Organizations (nonprofits and businesses), the people who run them with a role, and pending team invitations."""

from django.conf import settings
from django.core.validators import URLValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

KINDS = [("nonprofit", _("Nonprofit")), ("business", _("Business"))]
STATUSES = [
    ("pending", _("Waiting for approval")),
    ("approved", _("Approved")),
    ("rejected", _("Not approved")),
    ("closed", _("Closed")),
]
ROLES = [
    ("owner", _("Owner")),
    ("admin", _("Admin")),
    ("coordinator", _("Coordinator")),
    ("staff", _("Staff")),
]
COUNTRIES = [("IL", _("Israel")), ("US", _("United States")), ("other", _("Another country"))]


class Organization(models.Model):
    """A nonprofit or a business that people run. Its public page shows once an administrator approves it."""

    kind = models.CharField(max_length=10, choices=KINDS)
    name = models.CharField(max_length=120)
    slug = models.SlugField(
        max_length=60, unique=True
    )  # fixed at registration, so links keep working
    summary = models.CharField(max_length=160, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    country = models.CharField(max_length=5, choices=COUNTRIES, default="IL")
    city = models.CharField(max_length=80, blank=True)
    website = models.URLField(blank=True, validators=[URLValidator(schemes=["http", "https"])])
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    status_note = models.CharField(
        max_length=300, blank=True
    )  # shown to the team (why, or what to fix)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("orgs:page", kwargs={"org": self.slug})

    @property
    def is_approved(self):
        return self.status == "approved"


class Membership(models.Model):
    """One person's role in one organization."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=12, choices=ROLES, default="staff")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["org", "user"], name="one_role_per_person")]

    def __str__(self):
        return f"{self.user} · {self.org} · {self.role}"


class TeamInvite(models.Model):
    """An email address invited to join a team; the person sees it after logging in with that address."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="invites")
    email = models.EmailField()  # stored lower case
    role = models.CharField(max_length=12, choices=ROLES, default="staff")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["org", "email"], name="one_invite_per_email")
        ]

    def __str__(self):
        return f"{self.email} · {self.org} · {self.role}"
