"""Report and hide records (E3a): a member's report of a profile or an image, the add-only line for each time staff hide or show an item, how a report was settled, and each member's count of reports sent today. Reports and hide lines are never edited or deleted by the app."""

from django.conf import settings
from django.db import models
from django.db.models import Q

PROFILE, IMAGE = "profile", "image"
KINDS = [(PROFILE, "Profile"), (IMAGE, "Image")]


def _one_item_at_most(name):
    """An item link is cleared (never moved) when its owner deletes the account, so a row holds one item or none."""
    return models.CheckConstraint(
        condition=~(Q(profile__isnull=False) & Q(image__isnull=False)), name=name
    )


class Report(models.Model):
    """One member's report of one profile or image, with a reason from data/safety.json and an optional short note (untrusted text: always escaped, never emailed). It stays with its item; a deleted reporter's link is cleared, a deleted owner's item link and the note are cleared."""

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=10, choices=KINDS)
    profile = models.ForeignKey(
        "profiles.Profile", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    image = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reason = models.CharField(max_length=24)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "profile"], name="safety_report_once_profile"
            ),
            models.UniqueConstraint(fields=["reporter", "image"], name="safety_report_once_image"),
            _one_item_at_most("safety_report_one_item"),
        ]

    def __str__(self):
        return f"{self.kind} · {self.reason} · {self.created_at:%Y-%m-%d}"


class Resolution(models.Model):
    """How a report was settled, once: staff hid its item, or marked it reviewed with no action. Add-only; who and when are kept."""

    HIDDEN, NO_ACTION = "hidden", "no_action"
    OUTCOMES = [(HIDDEN, "Item hidden"), (NO_ACTION, "Reviewed, no action")]

    report = models.OneToOneField(Report, on_delete=models.CASCADE, related_name="resolution")
    outcome = models.CharField(max_length=10, choices=OUTCOMES)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.report_id} · {self.outcome}"


class HideLine(models.Model):
    """One change of an item's hidden state: who, when, from, to and why. The newest line of an item is its state (hidden or shown); older lines are the audit trail. Hiding deletes nothing."""

    kind = models.CharField(max_length=10, choices=KINDS)
    profile = models.ForeignKey(
        "profiles.Profile", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    image = models.ForeignKey(
        "media.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    from_hidden = models.BooleanField()
    to_hidden = models.BooleanField()
    reason = models.CharField(max_length=24)
    note = models.CharField(
        max_length=300, blank=True
    )  # staff's own words; never shown to the owner or sent in a notice
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [_one_item_at_most("safety_hideline_one_item")]

    def __str__(self):
        return f"{self.kind} {'hidden' if self.to_hidden else 'shown'} · {self.at:%Y-%m-%d}"


class ReportDay(models.Model):
    """How many reports a member sent on one UTC day, counting every send (so the limit says nothing about what exists)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "day"], name="safety_one_day_each")]

    def __str__(self):
        return f"{self.user_id} · {self.day} · {self.count}"


class RestrictionLine(models.Model):
    """One change of a member's posting limit (E3b): who, when, on or off, and why. The newest line of a member is their state; older lines are the audit trail. A limit stops new entries, reviews and delivered messages; it deletes nothing and the member is told nothing."""

    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    restricted = models.BooleanField()
    reason = models.CharField(max_length=24)
    note = models.CharField(
        max_length=300, blank=True
    )  # staff's own words; never shown to the member
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.member_id} {'limited' if self.restricted else 'free'} · {self.at:%Y-%m-%d}"
