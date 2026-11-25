"""Bring a buddy (slice SO1): a member who is signed up for a day holds one place for a friend for up to 24 hours and shares the day over WhatsApp, text or email. The site sends nothing and keeps no contact: it builds the link and the three ways to share it; the friend opens the link, logs in and takes the place. A day with roles is refused (owner question 207)."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services as events
from apps.events.models import Event
from apps.notify import services as notices
from apps.notify.kinds import BUDDY_JOINED
from apps.orgs.services import RuleError

from . import config, holds, rules, sharing
from .models import Hold


def live_share(user, event):
    """The place this member holds for a friend on this day, if its time has not passed."""
    if not user.is_authenticated:
        return None
    return holds.live().filter(kind="buddy", sharer=user, event=event).first()


def _open(event):
    if not event.org.is_approved or event.is_cancelled or event.has_ended:
        raise RuleError(_("This volunteer day is no longer open."))


@transaction.atomic
def share(user, event):
    """Hold one place on this day for a friend. A second tap returns the same hold."""
    rules.require_buddy(user)
    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    _open(event)
    if event.roles.exists():
        raise RuleError(
            _("This day asks each person to choose a role, so a place cannot be held for a friend.")
        )
    if not events.signed_up(user, event):
        raise RuleError(_("Sign up for this day first. Then you can hold a place for a friend."))
    holds.settle(event)
    existing = live_share(user, event)
    if existing is not None:
        return existing
    open_now = holds.live().filter(kind="buddy", sharer=user).count()
    if open_now >= config.max_open_shares():
        raise RuleError(
            _("You hold %(count)d places for friends already, the most at one time.")
            % {"count": config.max_open_shares()}
        )
    left = event.spots_left
    if left is not None and left < 1:
        raise RuleError(_("No place is free to hold for a friend on this day."))
    return Hold.objects.create(
        kind="buddy",
        event=event,
        sharer=user,
        token=rules.new_token(),
        expires_at=holds.expiry_for(event),
    )


def share_links(url, title, name):
    """The three ways to send the link: WhatsApp, a text message and an email, each a plain address the person's own app opens."""
    text = _("%(name)s saved you a place on %(title)s. Take it here: %(url)s") % {
        "name": name,
        "title": title,
        "url": url,
    }
    subject = _("A place on %(title)s") % {"title": title}
    return sharing.links(text, subject)


def find(token):
    """The buddy hold a link opens, or None for a link that never existed."""
    if not token:
        return None
    return (
        Hold.objects.select_related("event__org", "sharer")
        .filter(kind="buddy", token=token)
        .first()
    )


@transaction.atomic
def claim(user, token):
    """The friend takes the held place: they are signed up exactly as if they had joined the day, and the member who shared it is told."""
    rules.require_buddy(user)
    hold = (
        Hold.objects.select_for_update(of=("self",)).filter(kind="buddy", token=token).first()
        if token
        else None
    )
    if hold is None:
        raise RuleError(_("This link does not work."))
    event = (
        Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=hold.event_id)
    )
    holds.settle(event)
    hold.refresh_from_db()
    if hold.state == "joined":
        raise RuleError(_("This place has already been taken."))
    if hold.state != "held":
        raise RuleError(
            _(
                "This place was not taken in time and is free again. You can still join the day if a place is open."
            )
        )
    if hold.sharer_id == user.pk:
        raise RuleError(_("This is your own link. Send it to a friend."))
    _open(event)
    if events.signed_up(user, event):
        raise RuleError(_("You are already signed up for this day."))
    hold.user, hold.state, hold.settled_at = user, "joined", timezone.now()
    hold.save(update_fields=["user", "state", "settled_at"])
    events.join(user, event)
    notices.send(
        hold.sharer_id,
        BUDDY_JOINED,
        key=f"buddy-{hold.pk}",
        event=event.pk,
        title=event.title,
        name=user.display_name or _("A friend"),
    )
    return event


@transaction.atomic
def cancel(user, hold_id):
    """The member gives the place back before the friend took it; the next person waiting gets it."""
    from apps.volunteers import waiting

    hold = (
        Hold.objects.select_for_update(of=("self",))
        .select_related("event")
        .filter(pk=hold_id, kind="buddy", sharer=user, state="held")
        .first()
    )
    if hold is None:
        raise RuleError(_("This place is no longer held."))
    hold.state, hold.settled_at = "cancelled", timezone.now()
    hold.save(update_fields=["state", "settled_at"])
    waiting.fill(hold.event)
