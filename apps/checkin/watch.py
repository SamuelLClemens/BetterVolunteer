"""One reading while a person is checked in (H4): the open day's page sends its position every few minutes, it is compared with the venue here and dropped; only the counts and the time of the last reading inside are kept."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from . import readings, services
from .models import LEFT, CheckIn
from .policy import policy


@transaction.atomic
def record(user, event, reading, now=None):
    """Compare one position with the day's venue for the person's open check-in and add it to its counts. An outside reading beyond the allowed number flags the stay, so its hours go to the team. A reading that comes too soon after the others is ignored. Returns the check-in."""
    now = now or timezone.now()
    mine = (
        CheckIn.objects.select_for_update().filter(user=user, event=event, outcome="open").first()
    )
    if mine is None:
        raise RuleError(_("You have not checked in to this volunteer day."))
    if now > event.ends_at + services.LATE:
        raise RuleError(_("The time to check out has passed. Log your hours by hand."))
    if readings.too_many(mine, now):
        return mine
    inside, _distance, _accuracy = services.measure(event, reading)  # the position stops here
    readings.tally(mine, inside, now)
    fields = ["readings_inside", "readings_outside", "readings_none", "last_inside_at"]
    if (
        inside is False
        and mine.readings_outside > policy().outside_allowed
        and LEFT not in mine.flags
    ):
        mine.flags = [*mine.flags, LEFT]
        fields.append("flags")
    mine.save(update_fields=fields)
    return mine
