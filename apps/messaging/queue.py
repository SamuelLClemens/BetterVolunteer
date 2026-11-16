"""Messages written to a nonprofit (slice M2 follow-up): write to a register entry, release the queue to the team once the nonprofit is claimed and approved, and invite an unclaimed nonprofit's public contact address to claim and read it. Message text is never logged or emailed."""

import hashlib
import hmac
import logging

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from apps.notify import mail
from apps.notify.limits import base_url
from apps.orgs import services as orgs
from apps.orgs import supply
from apps.orgs.models import Enrichment, Membership, Organization, RegistryClaim
from apps.orgs.registry import listing

from . import hiding, notices, services
from .demand import line_for as demand_line
from .models import Block, Message, NonprofitInvite, QueuedMessage

logger = logging.getLogger(__name__)
TEAM = ("owner", "admin")


def write(sender, country, identifier, name, body, market):
    """Queue a message for a register entry; when its nonprofit is already claimed and approved the queue is released at once. Returns the claimed organization or None. Same refusals as `services.queue_for_nonprofit`."""
    services.queue_for_nonprofit(sender, country, identifier, name, body, market)
    _state, org = listing.state(country, identifier)
    if org is not None:
        release(org)
    return org


@transaction.atomic
def release(org):
    """Hand every waiting message for this approved nonprofit to its owners and admins, once: `released_at` marks each row, so a second call (or a second approval) delivers nothing again. The silent block applies to each team member as it does to any member. Returns how many queued messages were released."""
    claim = RegistryClaim.objects.filter(org=org).first()
    if claim is None or org.kind != "nonprofit" or not org.is_approved:
        return 0
    team = [
        m.user
        for m in Membership.objects.filter(
            org=org, role__in=TEAM, user__is_active=True
        ).select_related("user")
    ]
    rows = list(
        QueuedMessage.objects.select_for_update()
        .filter(country=claim.country, identifier=claim.identifier, released_at__isnull=True)
        # MS1: a hidden member's messages wait and reach no one
        .exclude(sender_id__in=hiding.hidden_ids())
    )
    now = timezone.now()
    for row in rows:
        for user in team:
            if row.sender_id == user.pk:
                continue
            blocked = (
                row.sender_id is not None
                and Block.objects.filter(blocker=user, blocked_id=row.sender_id).exists()
            )
            Message.objects.create(
                sender_id=row.sender_id,
                recipient=user,
                market=row.country,
                body=row.body,
                org_name=org.name[:200],
                delivered=not blocked,
            )
            if not blocked:
                notices.tell_new_message(user)  # MS1
        row.released_at = now
        row.save(update_fields=["released_at"])
    return len(rows)


@receiver(orgs.approved, sender=Organization)
def on_approved(sender, org, **kwargs):
    release(org)


# --- The invitation ------------------------------------------------------------------------


def address_of(country, identifier):
    """The public contact address a site itself published for this entry, or ''."""
    row = Enrichment.objects.filter(country=country, identifier=identifier, hidden=False).first()
    address = (row.email if row else "").strip()
    try:
        validate_email(address)
    except ValidationError:
        return ""
    return address


def _compose(country, identifier, count, address):
    entry = listing.lookup(country, identifier)
    name = entry[1].name if entry else ""
    with translation.override(settings.LANGUAGE_CODE):
        link = base_url() + reverse(
            "orgs:listed", kwargs={"country": country, "number": identifier}
        )
        subject = settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + _(
            "People are writing to %(name)s on Better Volunteer"
        ) % {"name": name}
        body = ngettext(
            "%(count)s volunteer has written to %(name)s on Better Volunteer, a free site where volunteers log and verify their hours.",
            "%(count)s volunteers have written to %(name)s on Better Volunteer, a free site where volunteers log and verify their hours.",
            count,
        ) % {"count": count, "name": name}
        demand = [demand_line(country, identifier)] if supply.enabled() else []
        text = "\n\n".join(
            [
                body,
                *demand,
                _(
                    "To read the messages, claim your page. We check the official register and review every claim before the page is handed over."
                ),
                link,
                _("This is the only email we send about these messages. You do not need to reply."),
            ]
        )
    return EmailMessage(subject, text, settings.DEFAULT_FROM_EMAIL, [address])


def address_key(address):
    """A keyed hash of an address, so "this address was written to" is kept without keeping the address (SU1)."""
    return hmac.new(
        settings.SECRET_KEY.encode(), address.strip().lower().encode(), hashlib.sha256
    ).hexdigest()


def deliver(country, identifier, address, make_message, kind):
    """The send both invitations share, once per register entry AND once per address (a body that runs several nonprofits writes to one address once): returns "sent", "already" (this entry was invited), "address_used" (another entry already wrote to this address), "over_ceiling" (the day's email limit; a later run tries again) or "failed". The row is made before the send and removed when the send does not happen."""
    key = address_key(address)
    if NonprofitInvite.objects.filter(country=country, identifier=identifier).exists():
        return "already"
    if NonprofitInvite.objects.filter(address_key=key).exists():
        return "address_used"
    try:
        with transaction.atomic():
            invite_row = NonprofitInvite.objects.create(
                country=country, identifier=identifier, kind=kind, address_key=key
            )
    except IntegrityError:  # the unique keys: someone invited it, or wrote to this address, already (or is doing so now)
        return "already"
    if not mail.reserve():
        invite_row.delete()
        return "over_ceiling"
    try:
        make_message().send()
    except Exception:
        mail.give_back()
        invite_row.delete()
        logger.exception("invitation to %s %s was refused", country, identifier)
        return "failed"
    NonprofitInvite.objects.filter(pk=invite_row.pk).update(state="sent")
    return "sent"


def invite(country, identifier):
    """Email the public contact address of one unclaimed nonprofit that has messages waiting. Returns "sent", or why not: "nothing" (no waiting message), "claimed", "no_address", "already" (invited before), "address_used" (another entry already wrote to this address), "over_ceiling" (the day's email limit; a later run tries again) or "failed". Keyed on the register entry and on the address: a nonprofit is emailed once, however often this runs."""
    waiting = (
        QueuedMessage.objects.filter(
            country=country, identifier=identifier, released_at__isnull=True
        )
        # MS1: a hidden member's messages are not counted
        .exclude(sender_id__in=hiding.hidden_ids())
        .count()
    )
    if not waiting:
        return "nothing"
    if listing.state(country, identifier)[0] != "unclaimed":
        return "claimed"
    address = address_of(country, identifier)
    if not address:
        return "no_address"
    return deliver(
        country,
        identifier,
        address,
        lambda: _compose(country, identifier, waiting, address),
        "messages",
    )


def invite_all():
    """One pass over every nonprofit with waiting messages. Returns a count per outcome."""
    outcome = {}
    waiting = (
        QueuedMessage.objects.filter(released_at__isnull=True)
        .values("country", "identifier")
        .annotate(n=Count("id"))
        .order_by("country", "identifier")
    )
    for row in waiting:
        result = invite(row["country"], row["identifier"])
        outcome[result] = outcome.get(result, 0) + 1
        if result == "over_ceiling":
            break
    return outcome


def try_invite(country, identifier):
    """The invitation right after a message is queued; whatever goes wrong here never undoes the queued message."""
    try:
        return invite(country, identifier)
    except Exception:
        logger.exception("invitation step failed for %s %s", country, identifier)
        return "failed"
