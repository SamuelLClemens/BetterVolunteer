"""The tables of the journal (slice JR1): an entry with its audience, the photos in it, our team's mark that a day takes no photos, and a report about an entry's words."""

from django.conf import settings
from django.db import models

from apps.audience.models import Shared

USER = settings.AUTH_USER_MODEL


class Entry(Shared):
    """One journal entry of one member: words, optionally tied to a day they worked (verified hours) and to a nonprofit. Only me until the member shares it (`audience`, `lists` from PV1). `photos_agreed` is the member's tick "Everyone shown agreed", kept while photos go beyond Only me. `hidden_at` is our team's hide: the owner still sees the entry, nobody else does."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="memories")
    body = models.TextField()
    day = models.ForeignKey(
        "events.Event", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    photos_agreed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "-created_at"], name="memories_entry_user_made")]
        verbose_name_plural = "entries"

    def __str__(self):
        return f"Entry {self.pk}"

    @property
    def hidden(self):
        return self.hidden_at is not None


class Photo(models.Model):
    """One photo of an entry: a stored image of kind "journal" (re-encoded without location data by `apps.media`)."""

    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="photos")
    image = models.ForeignKey("media.Image", null=True, on_delete=models.SET_NULL, related_name="+")
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"Photo {self.pk} of entry {self.entry_id}"


class NoPhotos(models.Model):
    """Our team's mark, set in the admin, that one opportunity refuses photos tied to it (shelters, health care, children). The rule also reads the causes the opportunity serves (data/memories.json)."""

    event = models.OneToOneField(
        "events.Event", on_delete=models.CASCADE, related_name="no_photos_mark"
    )
    marked_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "No photos mark"
        verbose_name_plural = "No photos marks"

    def __str__(self):
        return f"No photos: {self.event}"


class EntryReport(models.Model):
    """A member's report about the words of a shared entry. Staff read it in the admin and hide the entry or mark it reviewed; the author is told nothing. A photo is reported through the image report of `apps.safety`."""

    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        USER, null=True, on_delete=models.SET_NULL, related_name="+"
    )  # empty when the reporter later deleted their account
    reason = models.CharField(max_length=40)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=10, blank=True)  # "hidden" or "reviewed"
    settled_by = models.ForeignKey(
        USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["entry", "reporter"], name="one_report_per_reporter")
        ]

    def __str__(self):
        return f"Report {self.pk} on entry {self.entry_id}"
