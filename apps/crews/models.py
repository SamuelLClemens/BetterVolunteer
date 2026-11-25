"""The tables of crews and bring a buddy (slice SO1): a crew and its members, the days a crew signed up for together, and the held places (a crew member's or a buddy's) that lapse after 24 hours."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

HOLD_STATES = [
    ("held", "Held"),
    ("joined", "Joined"),
    ("lapsed", "Lapsed"),
    ("cancelled", "Cancelled"),
]
HOLD_KINDS = [("crew", "Crew"), ("buddy", "Buddy")]


class Crew(models.Model):
    """A small private group (2 to 12 people) that signs up for volunteer days together; only its members can see it."""

    name = models.CharField(max_length=60)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="crews_started",
    )
    invite_token = models.CharField(
        max_length=40, unique=True
    )  # the invite link; its leader can replace it
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class CrewMember(models.Model):
    """One person's place in a crew. Leaving deletes the row; nothing else about the person is kept with the crew."""

    crew = models.ForeignKey(Crew, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="crew_places"
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [models.UniqueConstraint(fields=["crew", "user"], name="one_place_in_a_crew")]

    def __str__(self):
        return f"{self.user} in {self.crew}"


class CrewDay(models.Model):
    """A volunteer day a crew signed up for together; the verified hours its members work on it are the crew's shared hours."""

    crew = models.ForeignKey(Crew, on_delete=models.CASCADE, related_name="days")
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="crew_days")
    signed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["crew", "event"], name="one_crew_sign_up_per_day")
        ]

    def __str__(self):
        return f"{self.crew} on {self.event}"


class Hold(models.Model):
    """One place held on a volunteer day, so nobody else can take it while its person decides.

    kind "crew": held for a crew member until they confirm (their own tap signs them up). kind "buddy": held for a friend of a
    member who is signed up, until the friend opens the link and takes it. A hold counts against the day's places only while
    its state is "held" and `expires_at` has not passed; after that it lapses, whether or not a job has marked it yet.
    """

    kind = models.CharField(max_length=5, choices=HOLD_KINDS)
    event = models.ForeignKey("events.Event", on_delete=models.CASCADE, related_name="holds")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="holds",
    )  # crew: the member it is held for; buddy: the friend, once they took it
    crew_day = models.ForeignKey(
        CrewDay, null=True, blank=True, on_delete=models.CASCADE, related_name="holds"
    )
    sharer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="buddy_shares",
    )  # buddy: the member who shared the day
    token = models.CharField(max_length=40, blank=True)  # buddy: the link's secret
    state = models.CharField(max_length=9, choices=HOLD_STATES, default="held")
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(
        null=True, blank=True
    )  # when it joined, lapsed or was cancelled

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["event", "state", "expires_at"], name="hold_event_live")]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                condition=Q(state="held", user__isnull=False),
                name="one_live_hold_each",
            ),
            models.UniqueConstraint(
                fields=["event", "sharer"],
                condition=Q(kind="buddy", state="held"),
                name="one_live_buddy_share_each",
            ),
            models.UniqueConstraint(
                fields=["token"], condition=Q(kind="buddy"), name="one_buddy_token"
            ),
            models.CheckConstraint(
                condition=~Q(kind="crew") | Q(user__isnull=False, crew_day__isnull=False),
                name="crew_hold_has_member_and_day",
            ),
            models.CheckConstraint(
                condition=~Q(kind="buddy") | (Q(sharer__isnull=False) & ~Q(token="")),
                name="buddy_hold_has_sharer_and_token",
            ),
        ]

    def __str__(self):
        return f"{self.kind} hold on {self.event_id} ({self.state})"

    @property
    def is_live(self):
        """Held and not yet past its time: the only state in which it takes a place."""
        return self.state == "held" and self.expires_at > timezone.now()
