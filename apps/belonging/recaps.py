"""Recaps (SO2): the recap of a day is made when the member's check-out is saved, so it exists at check-out and always inside the two hours the plan allows. Only a check-out whose hours were recorded or wait for the team makes one (not "no hours"), only inside `recap_window_minutes` of the time it happened (a recovered check-out from long ago makes none), and never twice for the same person and day."""

from datetime import timedelta

from django.utils import timezone

from apps.notify import services as notices
from apps.notify.kinds import RECAP_READY

from . import access, config
from .models import Recap

OUTCOMES = ("verified", "review")  # the check-out outcomes that make a recap


def make(checkin):
    """The recap for a finished check-in, or None when none is due. Tells the member in the app, once."""
    if checkin.outcome not in OUTCOMES or checkin.checked_out_at is None:
        return None
    late = timezone.now() - checkin.checked_out_at
    if late > timedelta(minutes=config.recap_window()):
        return None
    user = checkin.user
    if not access.may_recap(user):
        return None
    recap, made = Recap.objects.get_or_create(
        user=user, event=checkin.event, defaults={"checked_out_at": checkin.checked_out_at}
    )
    if made:
        notices.send(
            user.pk,
            RECAP_READY,
            key=f"recap-{checkin.event_id}",
            event=checkin.event_id,
            title=checkin.event.title,
        )
    return recap


def find_for(user, event_id):
    """The member's own recap of a day, or None: nobody else's recap opens here."""
    if not user.is_authenticated:
        return None
    return Recap.objects.filter(user=user, event_id=event_id).select_related("event__org").first()
