"""Volunteer days (a place, a time window and a geofence), what they serve and who signed up."""

from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _

from apps.core import country
from apps.orgs.models import COUNTRIES, Organization

STATUSES = [("published", _("Open")), ("cancelled", _("Cancelled"))]
TIMEZONES = [
    ("Asia/Jerusalem", _("Israel")),
    ("America/New_York", _("US Eastern")),
    ("America/Chicago", _("US Central")),
    ("America/Denver", _("US Mountain")),
    ("America/Phoenix", _("US Arizona")),
    ("America/Los_Angeles", _("US Pacific")),
    ("America/Anchorage", _("US Alaska")),
    ("Pacific/Honolulu", _("US Hawaii")),
    ("Europe/London", _("United Kingdom")),
    ("Europe/Berlin", _("Central Europe")),
    ("UTC", _("UTC")),
]
NEEDS = [
    ("general", _("No experience needed")),
    ("physical", _("Physical work")),
    ("people", _("Working with people")),
    ("skills", _("A particular skill")),
]  # what a day asks of volunteers; empty means the team did not say (calendar filter "Need")
DEFAULT_TIMEZONE = {code: country.default_time_zone(code) for code in country.codes()}  # CS4
MIN_RADIUS, MAX_RADIUS, DEFAULT_RADIUS = 25, 1000, 150  # metres around the venue pin
MODES = [
    ("instant", _("Instant: people are confirmed at once")),
    ("approval", _("By approval: your team confirms each person")),
]
CHECKS = [
    ("", _("None")),
    ("background", _("Background check (United States)")),
    ("police", _("Police certificate (Israel)")),
]  # shown as the nonprofit's own requirement; we never ask for, hold or check the document (OP1)
ENTRY_KINDS = [("pending", _("Waiting for approval")), ("waiting", _("On the waiting list"))]


class Event(models.Model):
    """One volunteer day posted by a nonprofit. Public once its organization is approved."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="published")
    need = models.CharField(max_length=10, choices=NEEDS, blank=True, default="")
    starts_at = models.DateTimeField()  # stored in UTC; shown in `timezone`, the venue's clock
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=40, choices=TIMEZONES, default="UTC")
    venue_name = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=5, choices=COUNTRIES, default="IL")
    latitude = models.DecimalField(max_digits=9, decimal_places=6)  # the venue pin
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    radius_m = models.PositiveIntegerField(default=DEFAULT_RADIUS)  # the geofence around the pin
    capacity = models.PositiveIntegerField(null=True, blank=True)  # None: no limit
    ongoing = models.BooleanField(
        default=False
    )  # OP1: no fixed day; starts_at is the posting time, ends_at the date it stops being offered
    remote = models.BooleanField(
        default=False
    )  # OP1: done online; the pin is 0, 0 and is never shown or used
    private_site = models.BooleanField(
        default=False
    )  # OP1: the exact address shows only to confirmed volunteers and the team
    schedule = models.CharField(
        max_length=120, blank=True
    )  # OP1: when an ongoing role needs people, in words
    good_for = models.CharField(
        max_length=60, blank=True, default=""
    )  # FD1: who it suits, as ",groups,access," (apps/find/options.py `pack`); filtered on the Find page
    spoken = models.CharField(
        max_length=80, blank=True, default=""
    )  # FD1: language codes spoken there, as ",en,he,"; filtered on the Find page
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["starts_at", "id"]
        indexes = [
            models.Index(fields=["starts_at"]),
            models.Index(
                fields=["org", "title"], name="event_org_title", condition=Q(status="published")
            ),  # FD1: "repeating" asks whether the same nonprofit has another open day with this title
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")), name="event_ends_after_it_starts"
            )
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("events:detail", kwargs={"pk": self.pk})

    @property
    def tz(self):
        return ZoneInfo(self.timezone)

    @property
    def local_start(self):
        return self.starts_at.astimezone(self.tz)

    @property
    def local_end(self):
        return self.ends_at.astimezone(self.tz)

    @property
    def is_cancelled(self):
        return self.status == "cancelled"

    @property
    def has_ended(self):
        return self.ends_at <= now()

    @property
    def taken_count(self):
        """People signed up (the list views annotate `taken` to avoid one query per day)."""
        taken = getattr(self, "taken", None)
        return self.signups.count() if taken is None else taken

    @property
    def spots_left(self):
        """Places still free, or None when the day has no limit."""
        return None if self.capacity is None else max(0, self.capacity - self.taken_count)

    @property
    def is_full(self):
        return self.capacity is not None and self.taken_count >= self.capacity

    @property
    def map_url(self):
        lat, lng = f"{self.latitude:.6f}", f"{self.longitude:.6f}"
        return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lng}#map=17/{lat}/{lng}"

    @property
    def pinnable(self):
        """True when the card may carry the venue pin: not online, and not a private site."""
        return not (self.remote or self.private_site)

    @property
    def cause_slugs(self):
        return [item.cause for item in self.causes.all()]


class EventCause(models.Model):
    """One cause (a slug from data/causes.json) that a volunteer day serves."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="causes")
    cause = models.CharField(max_length=40)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["event", "cause"], name="one_row_per_cause")]

    def __str__(self):
        return f"{self.event} · {self.cause}"


class SignUp(models.Model):
    """A person who joined a volunteer day. Leaving deletes the row; hours and check-in build on it (C6, C7)."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="signups")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="signups"
    )
    role = models.ForeignKey(
        "events.Role", null=True, blank=True, on_delete=models.SET_NULL, related_name="signups"
    )  # OP1: the role this person signed up for; empty for a day without roles
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="one_signup_each")]

    def __str__(self):
        return f"{self.user} · {self.event}"


class DayMessage(models.Model):
    """One message a team sent to the people signed up for a day (L8b). Added to and never changed: it is the record the sending limits count, and the team sees what it sent."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    body = models.CharField(max_length=500)
    recipients = models.PositiveIntegerField()  # people it went to when it was sent
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.event} · {self.created_at:%Y-%m-%d}"


class Role(models.Model):
    """One role on an opportunity (OP1): spots, the skills it asks for and what a volunteer should know before signing up."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="roles")
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    spots = models.PositiveIntegerField(null=True, blank=True)  # None: no limit
    min_age = models.PositiveSmallIntegerField(null=True, blank=True)
    mode = models.CharField(max_length=10, choices=MODES, default="instant")
    training = models.CharField(max_length=200, blank=True)
    screening = models.CharField(max_length=12, choices=CHECKS, blank=True, default="")
    physical = models.CharField(max_length=200, blank=True)
    accessibility = models.CharField(max_length=200, blank=True)
    languages = models.CharField(max_length=120, blank=True)
    bring = models.CharField(max_length=200, blank=True)
    group_max = models.PositiveSmallIntegerField(
        null=True, blank=True
    )  # the most people one group may send
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.event} · {self.name}"

    @property
    def taken_count(self):
        taken = getattr(self, "taken", None)
        return self.signups.count() if taken is None else taken

    @property
    def spots_left(self):
        return None if self.spots is None else max(0, self.spots - self.taken_count)

    @property
    def is_full(self):
        return self.spots is not None and self.taken_count >= self.spots

    @property
    def required(self):
        return [item.skill for item in self.skills.all() if item.required]

    @property
    def nice(self):
        return [item.skill for item in self.skills.all() if not item.required]


class RoleSkill(models.Model):
    """One skill (a key from data/skills.json) a role asks for: required, or nice to have."""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="skills")
    skill = models.CharField(max_length=40)
    required = models.BooleanField(default=True)

    class Meta:
        ordering = ["-required", "id"]
        constraints = [models.UniqueConstraint(fields=["role", "skill"], name="one_row_per_skill")]

    def __str__(self):
        return f"{self.role} · {self.skill}"


class RoleEntry(models.Model):
    """A person who asked for a role that needs approval, or who waits for a place in a full one (OP1). Not a sign-up: nothing counts (places, hours, check-in) until the person is confirmed and a SignUp exists."""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="entries")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="role_entries"
    )
    kind = models.CharField(max_length=10, choices=ENTRY_KINDS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["role", "user"], name="one_entry_each")]

    def __str__(self):
        return f"{self.user} · {self.role} · {self.kind}"
