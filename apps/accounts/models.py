"""Custom user (email is the identifier; sign-in is by passkey or emailed code) and the pilot invitation list."""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

# The three doors on the landing page; the one a person joins through is saved as their start.
DOORS = [
    ("member", _("Volunteer")),
    ("nonprofit", _("Nonprofit")),
    ("business", _("Business")),
]


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Users must have an email address")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)  # None gives an unusable password (passwordless sign-in)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if not (extra["is_staff"] and extra["is_superuser"]):
            raise ValueError("A superuser needs is_staff and is_superuser")
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=80, blank=True)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)
    start = models.CharField(max_length=10, choices=DOORS, default="member")
    adult_confirmed_at = models.DateTimeField(
        null=True, blank=True
    )  # when they confirmed they are 18+
    birth_date = models.DateField(
        null=True, blank=True
    )  # BVA-16: asked at sign-up; empty for older accounts. Personal data: read only through apps/accounts/age.py and the person's own export, never shown to others
    city = models.CharField(max_length=80, blank=True)  # L9: optional, asked at sign-up
    country = models.CharField(
        max_length=5, blank=True
    )  # L9: the market (IL or US) they joined from; empty for older accounts

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.display_name or self.email


class Invitation(models.Model):
    """An email address allowed to join during the pilot (add them in the admin)."""

    email = models.EmailField(unique=True)
    note = models.CharField(max_length=200, blank=True)  # who it is for, e.g. the organisation
    created_at = models.DateTimeField(auto_now_add=True)
    # L9: a waiting-list invitation carries a one-click link. Only a hash of its secret is kept; the row stays after
    # the link expires or is used (a past `expires_at` stops the invitation working, `claimed_at` records the join).
    token_hash = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)  # empty: never expires (added by hand)
    sent_at = models.DateTimeField(null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["email"]
        constraints = [
            models.UniqueConstraint(
                fields=["token_hash"],
                condition=~models.Q(token_hash=""),
                name="invitation_one_token",
            )
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        """Usable: no expiry (added by hand) or an expiry still ahead."""
        return self.expires_at is None or self.expires_at > timezone.now()


class SignInLink(models.Model):
    """One emailed sign-in link. Only a hash of the token is kept; it works once and expires (`links.py`)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sign_in_links")
    email = models.EmailField()  # the address the link was sent to
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.email} ({'used' if self.used_at else 'open'})"


class AssistedMember(models.Model):
    """A volunteer a nonprofit's team signed up at its own table (P2): no email, no password, only a display name, the nonprofit that did it and the version of the consent wording read aloud. Add-only; the person may claim the account later by an address (item 492)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="assisted")
    org = models.ForeignKey(
        "orgs.Organization", on_delete=models.CASCADE, related_name="assisted_members"
    )
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name="+"
    )  # the team member at the table; empty once that person deletes their account
    consent_version = models.CharField(max_length=20)
    consented_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.display_name} · {self.org_id}"
