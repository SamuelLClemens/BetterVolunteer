"""A crew signs up for a volunteer day together (slice SO1): the member who taps is signed up at once and a place is held for every other member for up to 24 hours, so nobody is signed up without their own tap. All or nothing: if the day cannot take the whole crew, nothing is held. A day with roles is refused here (each person must choose a role; owner question 207)."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services as events
from apps.events.models import Event, SignUp
from apps.notify import services as notices
from apps.notify.kinds import CREW_DAY_HELD
from apps.orgs.services import RuleError

from . import config, holds, rules
from .models import CrewDay, Hold


@transaction.atomic
def sign_up(user, crew, event):
    """Sign the crew up for the day. Returns the CrewDay.

    The tapping member joins the day at once. Every other active member who is neither signed up nor holding a place already gets
    a place held until they take it themselves; the hold lapses after the hold hours, and never later than the day's start.
    """
    rules.require(user)
    if not crew.members.filter(user=user).exists():
        raise RuleError(_("You are not in this crew."))
    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    if not event.org.is_approved or event.is_cancelled or event.has_ended:
        raise RuleError(_("This volunteer day is no longer open."))
    if event.roles.exists():
        raise RuleError(
            _(
                "This day asks each person to choose a role, so a crew cannot sign up together on it."
            )
        )
    if CrewDay.objects.filter(crew=crew, event=event).exists():
        raise RuleError(_("Your crew is already signed up for this day."))
    holds.settle(event)
    people = [place.user for place in crew.members.select_related("user") if place.user.is_active]
    if len(people) < config.min_size():
        raise RuleError(
            _(
                "A crew signs up together from %(count)d members. Invite someone with the crew's link first."
            )
            % {"count": config.min_size()}
        )
    signed = set(
        SignUp.objects.filter(event=event, user__in=people).values_list("user_id", flat=True)
    )
    holding = set(
        holds.live().filter(event=event, user__in=people).values_list("user_id", flat=True)
    )
    to_hold = [p for p in people if p.pk != user.pk and p.pk not in signed and p.pk not in holding]
    needed = len(to_hold) + (0 if user.pk in signed else 1)
    left = event.spots_left
    if left is not None and needed > left:
        raise RuleError(
            _("Your crew needs %(need)d places and only %(left)d are free on this day.")
            % {"need": needed, "left": left}
        )
    if user.pk not in signed:
        events.join(user, event)
    day = CrewDay.objects.create(crew=crew, event=event, signed_by=user)
    now = timezone.now()
    expires = holds.expiry_for(event, now)
    Hold.objects.bulk_create(
        [
            Hold(
                kind="crew",
                event=event,
                user=person,
                crew_day=day,
                state="held" if person in to_hold else "joined",
                expires_at=expires,
                settled_at=None if person in to_hold else now,
            )
            for person in people
            if person.pk not in holding
        ]
    )
    for person in to_hold:
        notices.send(
            person.pk,
            CREW_DAY_HELD,
            key=f"crewday-{day.pk}",
            event=event.pk,
            title=event.title,
            crew=crew.name,
            hours=config.hold_hours(),
        )
    return day
