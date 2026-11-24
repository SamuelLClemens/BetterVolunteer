"""Who sees what (PV1): the four audiences, connections (mutual, by request and acceptance) and the named lists a member makes of them. The one rule that reads these is services.can_see."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Greatest, Least
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

USER = settings.AUTH_USER_MODEL

# Narrowest first. A stored value the code does not know is read as ONLY_ME (services.audience_of), so a mistake can only hide.
ONLY_ME, CHOSEN, CONNECTIONS, PUBLIC = "only_me", "chosen", "connections", "public"
AUDIENCES = [
    (ONLY_ME, _("Only me")),
    (CHOSEN, _("Chosen connections")),
    (CONNECTIONS, _("Connections")),
    (PUBLIC, _("Public")),
]

ASKED, CONNECTED, DECLINED, ENDED = "asked", "connected", "declined", "ended"
STATES = [
    (ASKED, _("Asked")),
    (CONNECTED, _("Connected")),
    (DECLINED, _("Declined")),  # the asker is never told: to them it still reads as asked
    (ENDED, _("Ended")),  # withdrawn, removed by either person, or ended by a block
]


class Connection(models.Model):
    """The state between two members: one row per pair, whoever asked first. Only CONNECTED counts for an audience, and never while either has blocked the other."""

    asker = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    asked = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    state = models.CharField(max_length=10, choices=STATES, default=ASKED)
    created_at = models.DateTimeField(auto_now_add=True)
    changed_at = models.DateTimeField(default=timezone.now)  # when the state last changed

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Least("asker", "asked"),
                Greatest("asker", "asked"),
                name="audience_one_row_per_pair",
            ),
            models.CheckConstraint(condition=~Q(asker=F("asked")), name="audience_never_oneself"),
        ]
        indexes = [
            models.Index(fields=["asked", "state"], name="audience_asked_state"),
            models.Index(fields=["asker", "state"], name="audience_asker_state"),
        ]

    def __str__(self):
        return f"{self.asker_id} to {self.asked_id}: {self.state}"


class ConnectionList(models.Model):
    """A named list of the owner's connections ("Family", "Food bank crew"). Only the owner ever sees a list, its name or who is on it; an item shared with Chosen connections names one or more lists."""

    owner = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="connection_lists")
    name = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="audience_list_name_once")
        ]

    def __str__(self):
        return self.name


class ListEntry(models.Model):
    """One connection on one of the owner's lists. Ending the connection takes each person off the other's lists."""

    connection_list = models.ForeignKey(
        ConnectionList, on_delete=models.CASCADE, related_name="entries"
    )
    person = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["connection_list", "person"], name="audience_list_entry_once"
            )
        ]

    def __str__(self):
        return f"{self.connection_list_id}: {self.person_id}"


class Shared(models.Model):
    """Abstract: an audience and, for Chosen connections, the owner's lists the item is shared with. A table of things members share inherits it; services.can_see reads it."""

    audience = models.CharField(max_length=16, choices=AUDIENCES, default=ONLY_ME)
    lists = models.ManyToManyField(ConnectionList, blank=True, related_name="+")

    class Meta:
        abstract = True
