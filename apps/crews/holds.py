"""Held places (slice SO1): how many a day has, when a hold lapses, and what happens to a place that comes free. A hold counts against a day only while it is "held" and its time has not passed, so a lapse frees the place at once whether or not a job has marked the row; marking it (`settle`) tells the person and offers the place to the day's waiting list. With both switches off nothing here queries."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events.models import Event
from apps.notify import services as notices
from apps.notify.kinds import HOLD_LAPSED
from apps.orgs.services import RuleError

from . import config
from .models import Hold


def live():
    """Holds that take a place right now: held, and their time has not passed."""
    return Hold.objects.filter(state="held", expires_at__gt=timezone.now())


def live_count(event):
    """Places held on this day now: 0, without a query, while both switches are off or the day is unsaved."""
    if event.pk is None or not config.any_enabled():
        return 0
    return live().filter(event_id=event.pk).count()


def annotate_held(queryset):
    """`held` (the live holds of each day) on a list of days, counted in the same query so a list page costs no query per card. Unchanged while both switches are off."""
    if not config.any_enabled():
        return queryset
    counted = (
        live()
        .filter(event=OuterRef("pk"))
        .order_by()
        .values("event")
        .annotate(n=Count("pk"))
        .values("n")
    )
    return queryset.annotate(held=Coalesce(Subquery(counted, output_field=IntegerField()), 0))


def expiry_for(event, now=None):
    """When a hold made now lapses: the hold hours from now, but never after the day starts (or ends, once it has started)."""
    now = now or timezone.now()
    limit = event.starts_at if event.starts_at > now else event.ends_at
    return min(now + timedelta(hours=config.hold_hours()), limit)


def own_live(user, event):
    """The place held for this person on this day, if its time has not passed."""
    return live().filter(event=event, user=user).first()


def _tell(hold):
    """The member whose place lapsed, or the sharer whose buddy did not take it, is told once."""
    who = hold.user_id if hold.kind == "crew" else hold.sharer_id
    notices.send(
        who,
        HOLD_LAPSED,
        key=f"hold-{hold.pk}",
        event=hold.event_id,
        title=hold.event.title,
        source=hold.kind,
    )


def settle(event):
    """Mark this day's holds whose time has passed as lapsed, tell the people and offer the freed places to the waiting list. Returns how many lapsed. With both switches off it opens no transaction and runs no query."""
    return _settle(event) if config.any_enabled() else 0


@transaction.atomic
def _settle(event):
    # imported late: the waiting list builds on the day rules that call this module
    from apps.volunteers import waiting

    now = timezone.now()
    due = list(
        Hold.objects.select_for_update(of=("self",))
        .select_related("event")
        .filter(event=event, state="held", expires_at__lte=now)
    )
    for hold in due:
        hold.state, hold.settled_at = "lapsed", now
        hold.save(update_fields=["state", "settled_at"])
        _tell(hold)
    if due:
        waiting.fill(event)
    return len(due)


def lapse_due():
    """The daily job (and the sandbox Clock): settle every day that has a held place past its time. Returns how many lapsed."""
    if not config.any_enabled():
        return 0
    ids = (
        Hold.objects.filter(state="held", expires_at__lte=timezone.now())
        .order_by()
        .values_list("event_id", flat=True)
        .distinct()
    )
    return sum(settle(Event.objects.get(pk=pk)) for pk in list(ids))


def convert_own(user, event):
    """The person's own held place is about to become their sign-up, so it stops counting first. True when there was one."""
    if not config.any_enabled():
        return False
    hold = own_live(user, event)
    if hold is None:
        return False
    hold.state, hold.settled_at = "joined", timezone.now()
    hold.save(update_fields=["state", "settled_at"])
    return True


@transaction.atomic
def confirm(user, event):
    """Take the held place: the person is signed up exactly as if they had joined the day (every rule of joining still applies)."""
    from apps.events import services  # imported late: the day rules call back into this module

    if own_live(user, event) is None:
        raise RuleError(_("No place is held for you on this day, or its time has run out."))
    services.join(user, event)


@transaction.atomic
def release(user, event):
    """The person hands their held place back; the next person waiting gets it."""
    from apps.volunteers import waiting

    hold = own_live(user, event)
    if hold is None:
        raise RuleError(_("No place is held for you on this day."))
    hold.state, hold.settled_at = "cancelled", timezone.now()
    hold.save(update_fields=["state", "settled_at"])
    waiting.fill(event)


@transaction.atomic
def cancel_for(user, crew):
    """A member left or was removed: the places held for them on this crew's days go back to everyone."""
    from apps.volunteers import waiting

    now = timezone.now()
    rows = list(
        Hold.objects.select_for_update(of=("self",))
        .select_related("event")
        .filter(state="held", user=user, crew_day__crew=crew)
    )
    for hold in rows:
        hold.state, hold.settled_at = "cancelled", now
        hold.save(update_fields=["state", "settled_at"])
    for event in {hold.event for hold in rows}:
        waiting.fill(event)
