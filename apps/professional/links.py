"""Record links (G11): an address a member makes for an employer or anyone, that shows the parts they tick until an expiry they set, and that they can revoke at once. Only the SHA-256 of the token is stored, so the address is shown once. An unknown, expired, revoked, withdrawn or minor's link and a link while the switch is off all answer the same way (None), so the page never confirms that a link ever existed."""

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.quests import minors

from . import access, config, parts
from .models import RecordLink

NOTE_MAX = 40


class Refused(ValueError):
    """The member's request cannot be done; the message is for them."""


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def live(user, now=None):
    """The member's links that still open (not revoked, not expired), newest first."""
    now = now or timezone.now()
    return RecordLink.objects.filter(user=user, revoked_at__isnull=True, expires_at__gt=now)


@transaction.atomic
def create(user, wanted, days, show_name=False, note=""):
    """(link, token) for the parts ticked, working for `days` days from now. The token is returned once and never stored. Refused: the switch off, a minor (a link is open to anyone holding it, wider than a minor's profile ever is), no part ticked, a part that may not show, days outside 1 to the maximum, or too many live links."""
    if not config.record_link_enabled():
        raise Refused(_("Record links are switched off."))
    if minors.is_minor(user):
        raise Refused(_("A record link is never made for someone under 18."))
    chosen = [key for key in parts.available() if key in set(wanted)]
    if not chosen:
        raise Refused(_("Tick at least one part for the link to show."))
    maximum = config.number("link_max_days")
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= maximum:
        raise Refused(_("Choose from 1 to %(days)s days.") % {"days": maximum})
    # Serialise this member's link count: lock their row so two requests cannot both pass the limit.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    if live(user).count() >= config.number("links_per_member"):
        raise Refused(_("You have the most links allowed. Revoke one first."))
    token = secrets.token_urlsafe(24)
    link = RecordLink.objects.create(
        user=user,
        token_hash=_hash(token),
        parts=chosen,
        show_name=bool(show_name),
        note=(note or "").strip()[:NOTE_MAX],
        expires_at=timezone.now() + timedelta(days=days),
    )
    return link, token


def revoke(user, pk):
    """End one of the member's own links now. True when a live link was ended; someone else's or an ended one changes nothing."""
    return bool(
        RecordLink.objects.filter(user=user, pk=pk, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
    )


def resolve(token, now=None):
    """The link this token opens right now, or None for every reason it should not: switch off, unknown, revoked, expired, a closed account, a profile our team hid, or an owner who is a minor."""
    if not config.record_link_enabled() or not token:
        return None
    link = RecordLink.objects.select_related("user").filter(token_hash=_hash(token)).first()
    now = now or timezone.now()
    if link is None or link.revoked_at is not None or link.expires_at <= now:
        return None
    if access.withdrawn(link.user) or minors.is_minor(link.user):
        return None
    return link
