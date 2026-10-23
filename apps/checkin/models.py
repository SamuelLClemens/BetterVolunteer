"""One person's check-in at one volunteer day: when they came and left, what each position check said (never the position), the flags raised and the hours that followed."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.events.models import Event
from apps.hours.models import HourEntry

METHODS = [("location", _("Location")), ("qr", _("Code at the venue"))]
OUTCOMES = [
    ("open", _("Here now")),
    ("verified", _("Verified")),
    ("review", _("Waiting for review")),
    ("no_hours", _("No hours")),
]

OUTSIDE = "outside_radius"
NO_POSITION = "no_position"
SPEED = "impossible_speed"
REPEAT = "repeated_position"
ORDER = "checkout_before_checkin"
FLAG_LABELS = {
    OUTSIDE: _("Outside the venue radius"),
    NO_POSITION: _("Position not shared or too vague"),
    SPEED: _("Too far from the previous check-in to have travelled in the time"),
    REPEAT: _("Same position reading as earlier check-ins"),
    ORDER: _("Check-out time is before the check-in"),
}


class CheckIn(models.Model):
    """Arrival and departure at a volunteer day. The phone's position is checked once at each end and then
    dropped: only inside or outside, the distance from the venue pin and the phone's accuracy are kept."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="checkins")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="checkins"
    )
    checked_in_at = models.DateTimeField()
    checked_out_at = models.DateTimeField(null=True, blank=True)
    in_method = models.CharField(max_length=10, choices=METHODS)
    out_method = models.CharField(max_length=10, choices=METHODS, blank=True)
    in_inside = models.BooleanField(null=True)  # empty: no usable position was shared
    in_distance_m = models.PositiveIntegerField(null=True, blank=True)
    in_accuracy_m = models.PositiveIntegerField(null=True, blank=True)
    out_inside = models.BooleanField(null=True)
    out_distance_m = models.PositiveIntegerField(null=True, blank=True)
    out_accuracy_m = models.PositiveIntegerField(null=True, blank=True)
    flags = models.JSONField(default=list, blank=True)  # codes from FLAG_LABELS
    outcome = models.CharField(max_length=10, choices=OUTCOMES, default="open")
    note = models.CharField(max_length=300, blank=True)  # why no hours followed
    entry = models.OneToOneField(
        HourEntry, null=True, blank=True, on_delete=models.SET_NULL, related_name="checkin"
    )

    class Meta:
        ordering = ["checked_in_at", "id"]
        indexes = [models.Index(fields=["user", "checked_in_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event"], name="checkin_one_per_person_per_day"
            ),
            models.CheckConstraint(
                condition=Q(outcome="open", checked_out_at__isnull=True)
                | (~Q(outcome="open") & Q(checked_out_at__isnull=False)),
                name="checkin_open_until_checked_out",
            ),
        ]

    def __str__(self):
        return f"{self.user} · {self.event} · {self.outcome}"

    @property
    def is_open(self):
        return self.outcome == "open"

    @property
    def flag_labels(self):
        return [FLAG_LABELS[code] for code in self.flags if code in FLAG_LABELS]
