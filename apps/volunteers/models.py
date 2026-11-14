"""What a nonprofit's team keeps about a volunteer (tags and a private note) and the waiting list of a full volunteer day (slice NP2)."""

from django.conf import settings
from django.db import models

from apps.events.models import Event
from apps.orgs.models import Organization


class VolunteerNote(models.Model):
    """Tags and a private note that one nonprofit's team keeps about one person. Only that team reads it: the person, other nonprofits and visitors never do. It goes with the nonprofit or with the person's account."""

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="volunteer_notes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    tags = models.CharField(
        max_length=160, blank=True, default=""
    )  # ",driver,kitchen,": short lower-case words, matched whole
    note = models.CharField(max_length=500, blank=True, default="")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["org", "user"], name="one_note_row_per_person")
        ]

    def __str__(self):
        return f"{self.org} · {self.user}"


class DayWaiter(models.Model):
    """A person waiting for a place on a full volunteer day that has no roles (a day with roles has role waiting lists, `events.RoleEntry`). When a place frees up the first in line is signed up at once."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="waiters")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="day_waits"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="one_wait_each")]

    def __str__(self):
        return f"{self.user} · {self.event}"
