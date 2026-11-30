"""The waiting list of a full volunteer day (NP2): a person waits, and when a place frees up the first in line is signed up at once and told, with no step for the team. A day with roles keeps its role waiting lists (apps/events/roles.py)."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services
from apps.events.messaging import facts_of
from apps.events.models import Event, SignUp
from apps.notify import services as notices
from apps.orgs.services import RuleError
from apps.waivers import rules as waivers

from . import config
from .kinds import SPOT_OPENED
from .models import DayWaiter

NONE = {"can": False, "on": False, "place": 0, "count": 0}


def state(user, event):
    """What the day's page needs: may this person wait (`can`), do they (`on`), their place in line (`place`) and how many wait (`count`)."""
    ids = list(event.waiters.values_list("user_id", flat=True))
    if not ids and not event.is_full:
        return NONE
    on = user.is_authenticated and user.pk in ids
    open_day = event.org.is_approved and not event.is_cancelled and not event.has_ended
    can = (
        open_day
        and event.is_full
        and not on
        and not event.roles.exists()
        and not services.signed_up(user, event)
    )
    return {"can": can, "on": on, "place": ids.index(user.pk) + 1 if on else 0, "count": len(ids)}


@transaction.atomic
def wait(user, event):
    """Put this person on the day's waiting list; "joined" if they already hold a place."""
    from apps.crews import holds  # imported late: crews builds on the day rules

    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    if not event.org.is_approved or event.is_cancelled or event.has_ended:
        raise RuleError(_("This volunteer day is no longer open."))
    holds.settle(event)  # SO1: a lapsed hold frees a place, so the day may no longer be full
    if event.roles.exists():
        raise RuleError(_("Choose one of this day's roles."))
    if SignUp.objects.filter(user=user, event=event).exists():
        return "joined"
    if not event.is_full:
        raise RuleError(_("There is a place free. Join the day instead."))
    if DayWaiter.objects.filter(user=user, event=event).exists():
        return "waiting"
    if event.waiters.count() >= config.settings().waiting_max:
        raise RuleError(_("The waiting list for this day is full."))
    DayWaiter.objects.create(user=user, event=event)
    return "waiting"


def unwait(user, event):
    DayWaiter.objects.filter(user=user, event=event).delete()


@transaction.atomic
def fill(event):
    """A place may have freed up: sign up the people at the front of the list while there is room, tell each one, and return how many moved in. A day with roles, a cancelled day and a finished day are left alone."""
    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    if event.is_cancelled or event.has_ended or event.roles.exists():
        return 0
    moved = 0
    for waiter in event.waiters.select_related("user"):
        if event.is_full:
            break
        user = waiter.user
        if not waivers.accepted(user, event):
            continue  # C14: stays on the list until the waiver is accepted
        open_days = SignUp.objects.filter(user=user, event__ends_at__gt=timezone.now()).count()
        if user.is_active and open_days < services.MAX_UPCOMING_SIGNUPS:
            _signup, made = SignUp.objects.get_or_create(user=user, event=event)
            if made:
                notices.send(user.pk, SPOT_OPENED, key=f"w{waiter.pk}", **facts_of(event))
                moved += 1
        waiter.delete()
    return moved
