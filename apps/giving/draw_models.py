"""The tables of a prize draw (BZ9): `Draw` (one per pledge, its window, published method, seed commitment and state), `DrawEntry` (one equal entry per member, deleted after the close) and `DrawResult` (each round's member and answer). No field holds a reason, a weight or a score."""

from django.conf import settings
from django.db import models
from django.db.models import Q

DRAW_STATES = [
    ("open", "Open for entries"),
    ("drawn", "Drawn, waiting for an answer"),
    ("awarded", "Accepted"),
    ("unclaimed", "Nobody accepted"),
    ("cancelled", "Cancelled"),
]
RESULT_STATES = [
    ("offered", "Offered"),
    ("accepted", "Accepted"),
    ("declined", "Declined"),
    ("expired", "Not answered in time"),
]


class Draw(models.Model):
    """The draw of one pledge's single prize. `seed_commit` (SHA-256 of the seed) is shown from the moment entries open; `seed` is shown only after the draw, so anyone holding the entry digest can repeat it."""

    pledge = models.OneToOneField(
        "giving.GivingPledge", on_delete=models.CASCADE, related_name="prize_draw"
    )
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    method = models.CharField(max_length=40)  # the version of the published method (draw.METHOD)
    seed_commit = models.CharField(max_length=64)
    seed = models.CharField(max_length=64)  # never shown before drawn_at
    state = models.CharField(max_length=10, choices=DRAW_STATES, default="open")
    drawn_at = models.DateTimeField(null=True, blank=True)
    winners_count = models.PositiveSmallIntegerField(default=1)
    entries_count = models.PositiveIntegerField(null=True, blank=True)  # recorded at the draw
    entries_digest = models.CharField(max_length=64, blank=True)  # recorded at the draw
    entries_deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["closes_at", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(closes_at__gt=models.F("opens_at")), name="giving_draw_window"
            ),
            models.CheckConstraint(condition=Q(winners_count=1), name="giving_draw_one_prize"),
        ]

    def __str__(self):
        return f"Draw: {self.pledge.title}"


class DrawEntry(models.Model):
    """One member's one entry. Nothing else is stored: no hours, level, claims or donations."""

    draw = models.ForeignKey(Draw, on_delete=models.CASCADE, related_name="entries")
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="draw_entries"
    )
    entered_at = models.DateTimeField()

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["draw", "member"], name="giving_draw_one_entry"),
        ]

    def __str__(self):
        return f"Entry {self.pk} in draw {self.draw_id}"


class DrawResult(models.Model):
    """One round of a draw: round 1 is the draw at the close, each later round a recorded second draw after the prize was declined or not answered in time."""

    draw = models.ForeignKey(Draw, on_delete=models.CASCADE, related_name="results")
    round = models.PositiveSmallIntegerField()
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="draw_results",
    )
    state = models.CharField(max_length=10, choices=RESULT_STATES, default="offered")
    offered_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    answered_at = models.DateTimeField(null=True, blank=True)
    reservation = models.OneToOneField(
        "benefits.Reservation",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="draw_result",
    )

    class Meta:
        ordering = ["draw", "round"]
        constraints = [
            models.UniqueConstraint(fields=["draw", "round"], name="giving_draw_one_per_round"),
            models.UniqueConstraint(fields=["draw", "member"], name="giving_draw_once_a_member"),
            models.UniqueConstraint(
                fields=["draw"],
                condition=Q(state__in=("offered", "accepted")),
                name="giving_draw_one_live_result",
            ),
        ]

    def __str__(self):
        return f"Round {self.round} of draw {self.draw_id}: {self.state}"
