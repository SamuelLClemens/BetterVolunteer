"""Hours a volunteer logs for a nonprofit, each one decided by a named team member, and the audit trail of every step."""

from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.events.models import Event
from apps.orgs.models import Organization

MAX_ENTRY_MINUTES = 12 * 60  # one entry covers one stretch of one day

STATUSES = [
    ("pending", _("Waiting")),
    ("verified", _("Verified")),
    ("declined", _("Declined")),
    ("withdrawn", _("Withdrawn")),
    (
        "corrected",
        _("Corrected"),
    ),  # H3: a verified entry a verified correction replaced; kept as history
]
ACTIVE = (
    "pending",
    "verified",
)  # the entries that count against the limits; the others are history
SOURCES = [
    ("manual", _("Logged by hand")),
    ("location", _("Checked in by location")),  # C7 writes these two
    ("qr", _("Checked in by QR code")),
    ("team", _("Checked in by the team")),  # P2: a team member scanned the volunteer's card
    ("sheet", _("Entered from the paper sheet")),  # P3
]
AUTO_RULES = [  # the rule that verified an entry without a person: named on the entry and in its trail
    ("geofence", _("Inside the venue radius at check-in and at check-out")),
    ("qr_geofence", _("Scanned the venue's code, and inside the radius at check-in and check-out")),
    (
        "checkin_window",
        _("Inside the venue radius for the whole time, from a clean check-in (position readings)"),
    ),  # H4
    (
        "recovered_checkout",
        _("Check-out missed; ended at the last position reading inside the venue radius"),
    ),  # H4
]
ACTIONS = [
    ("submitted", _("Submitted")),
    ("flagged", _("Flagged for review")),  # by the check-in rules (C7), never by a person
    ("verified", _("Verified")),
    ("declined", _("Declined")),
    ("withdrawn", _("Withdrawn")),
    (
        "edited",
        _("Edited"),
    ),  # H3: the volunteer changed a waiting entry; one line per field, old and new value in the note
    (
        "asked",
        _("Asked to correct"),
    ),  # H3: on a verified entry, when its volunteer asks for new values
    ("corrected", _("Corrected")),  # H3: on a verified entry, when the team verified the correction
]


class HourEntry(models.Model):
    """One stretch of volunteering at one nonprofit. It counts toward totals only once a team member verifies it."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hour_entries"
    )
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="hour_entries")
    event = models.ForeignKey(
        Event, null=True, blank=True, on_delete=models.SET_NULL, related_name="hour_entries"
    )  # the volunteer day this was spent on, when there was one
    worked_on = models.DateField()
    minutes = models.PositiveIntegerField()
    description = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=10, choices=SOURCES, default="manual")
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # who verified or declined; empty when that person later deleted their account
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)  # why it was declined
    auto_rule = models.CharField(
        max_length=20, choices=AUTO_RULES, blank=True
    )  # set when a check-in rule verified it: no person decided it
    noted_on = models.DateField(
        null=True, blank=True
    )  # the day the volunteer wrote this down as a note at a register entry (H1), when it began as one
    starts_at = models.DateTimeField(
        null=True, blank=True
    )  # H2: when the stretch began and ended (UTC) and the name of the clock it was told on (`Event.timezone`'s names);
    ends_at = models.DateTimeField(
        null=True, blank=True
    )  # all three are empty for hours logged by length only, which is every entry from before H2, and `minutes` stays the truth
    tz = models.CharField(max_length=40, null=True, blank=True)  # noqa: DJ001  (nullable like its two companions: the new column writes nothing into existing rows)
    corrects = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="corrections"
    )  # H3: the verified entry this one asks to correct; that one keeps counting until this one is verified, then it is marked Corrected

    class Meta:
        ordering = ["-worked_on", "-id"]
        indexes = [
            models.Index(fields=["org", "status"]),
            models.Index(fields=["user", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(minutes__gte=1, minutes__lte=MAX_ENTRY_MINUTES),
                name="hours_minutes_in_range",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=["verified", "declined"]) | Q(decided_at__isnull=False),
                name="hours_decided_has_a_time",
            ),
            models.UniqueConstraint(
                fields=["user", "event"],
                condition=Q(event__isnull=False, status__in=ACTIVE, corrects__isnull=True),
                name="hours_one_entry_per_day_joined",
            ),  # a correction sits beside the entry it replaces until it is decided (H3); `check_new` still allows one entry per day
            models.UniqueConstraint(
                fields=["corrects"],
                condition=Q(corrects__isnull=False, status="pending"),
                name="hours_one_open_correction",
            ),
        ]

    def __str__(self):
        return f"{self.user} · {self.org} · {self.worked_on} · {self.minutes} min · {self.status}"

    @property
    def is_pending(self):
        return self.status == "pending"

    @property
    def is_automatic(self):
        return self.status == "verified" and bool(self.auto_rule)

    @property
    def local_times(self):
        """(start, end) on the clock of the place the hours were given, or None for hours logged by length only."""
        if not (self.starts_at and self.ends_at and self.tz):
            return None
        zone = ZoneInfo(self.tz)
        return self.starts_at.astimezone(zone), self.ends_at.astimezone(zone)


class HourAudit(models.Model):
    """One step in an entry's life, kept as it happened: who did what, and when. Rows are only ever added."""

    entry = models.ForeignKey(HourEntry, on_delete=models.CASCADE, related_name="trail")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    action = models.CharField(max_length=10, choices=ACTIONS)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.entry_id} · {self.action} · {self.created_at:%Y-%m-%d %H:%M}"


REPORT_STATUSES = [
    ("reported", _("Self-reported")),
    ("withdrawn", _("Withdrawn")),
    (
        "sent",
        _("Sent for verification"),
    ),  # became an ordinary entry once the nonprofit joined (`entry`)
]


class SelfReportedHours(models.Model):
    """Hours a volunteer says they gave at a register entry nobody has claimed (G1b).

    Only the volunteer sees them and they count toward nothing: levels, Active status and benefits read `HourEntry`,
    and this row becomes one only when the nonprofit has joined and the volunteer sends it (`selfreport.send`).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="self_reported_hours"
    )
    country = models.CharField(max_length=2)
    identifier = models.CharField(
        max_length=20
    )  # the register number, with no link to the register table: a monthly load may drop the row
    org_name = models.CharField(max_length=200)  # the register's name when the hours were noted
    worked_on = models.DateField()
    minutes = models.PositiveIntegerField()
    description = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=REPORT_STATUSES, default="reported")
    created_at = models.DateTimeField(auto_now_add=True)
    send_on_join = models.BooleanField(
        default=False
    )  # "Send to the team when it joins" (H1): the column default is off, so a note written before the box existed is never sent for its volunteer; `selfreport.report` and the form turn it on for a new note unless the volunteer unticks it
    entry = models.OneToOneField(
        HourEntry, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )  # the ordinary entry this became

    class Meta:
        ordering = ["-worked_on", "-id"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["country", "identifier"], name="reported_by_number"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(minutes__gte=1, minutes__lte=MAX_ENTRY_MINUTES),
                name="reported_minutes_in_range",
            ),
        ]

    def __str__(self):
        return f"{self.user} · {self.country} {self.identifier} · {self.worked_on} · {self.minutes} min · {self.status}"
