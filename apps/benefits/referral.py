"""Referral partners and nominations (G6): which nonprofits may nominate a member for first access to donated units, the member's consent, and who has that priority now. A nomination stores only the member, the partner, its state and its end date, never a reason, and a member's refusal is final (docs/VISION.md section 8)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs import services as orgs
from apps.orgs.models import Membership

from . import config
from .models import Nomination, ReferralPartner

MANAGERS = ("owner", "admin")  # who at a partner nominates, as for offers


class Refused(ValueError):
    """The request cannot be done; the message is a sentence for the person."""


def partner_of(org):
    """The live referral partner row of an approved nonprofit, or None."""
    if org.kind != "nonprofit" or not org.is_approved:
        return None
    return ReferralPartner.objects.filter(org=org, ended_at__isnull=True).first()


def may_nominate(user, org):
    """An owner or admin of an approved nonprofit that staff made a referral partner."""
    return partner_of(org) is not None and orgs.role_of(user, org) in MANAGERS


def _live(now):
    """Nominations a member has accepted and that have not ended, from a partner that is still approved and still a referral partner."""
    return Nomination.objects.filter(
        state="active",
        expires_at__gt=now,
        partner__status="approved",
        partner__referral_partner__ended_at__isnull=True,
    )


def priority_ids(now=None):
    """The members who have first access to donated units now."""
    return set(_live(now or timezone.now()).values_list("member_id", flat=True))


def is_priority(user, now=None):
    return _live(now or timezone.now()).filter(member=user).exists()


def waiting_for(user, now=None):
    """The nominations waiting for this member's answer, soonest due first."""
    rows = Nomination.objects.filter(
        member=user,
        state="offered",
        expires_at__gt=now or timezone.now(),
        partner__status="approved",
        partner__referral_partner__ended_at__isnull=True,
    )
    return list(rows.select_related("partner").order_by("expires_at", "pk"))


def active_for(user, now=None):
    return list(_live(now or timezone.now()).filter(member=user).select_related("partner"))


def open_count(org, now=None):
    """Unanswered nominations this partner has out."""
    return Nomination.objects.filter(
        partner=org, state="offered", expires_at__gt=now or timezone.now()
    ).count()


def offer(user, org, email, now=None):
    """Ask the member who owns this address to accept a nomination. Nothing tells the partner whether the address belongs to a member, a member already asked or an answer already given: the caller says the same thing every time. A partner at its open limit is refused; so is anyone who may not nominate."""
    now = now or timezone.now()
    if not may_nominate(user, org):
        raise PermissionDenied
    address = (email or "").strip().lower()
    try:
        validate_email(address)
    except ValidationError as error:
        raise Refused(
            _("Type the member's email address, for example name@example.com.")
        ) from error
    if open_count(org, now) >= config.settings().open_limit:
        raise Refused(
            _("You have many requests waiting for an answer. Wait for some to be answered.")
        )
    member = get_user_model().objects.filter(email=address, is_active=True).first()
    if member is None or Membership.objects.filter(user=member, org=org).exists():
        return
    until = now + timedelta(days=config.settings().offer_days)
    try:
        with transaction.atomic():
            row = Nomination.objects.select_for_update().filter(member=member, partner=org).first()
            if row is None:
                Nomination.objects.create(member=member, partner=org, expires_at=until)
            elif row.state == "ended" or (
                row.state in ("offered", "active") and row.expires_at <= now
            ):
                row.state, row.expires_at = "offered", until
                row.save(update_fields=["state", "expires_at"])
    except IntegrityError:
        return  # two requests at once: the first one stands


def respond(user, nomination, action, now=None):
    """The member answers: `accept` (a request still waiting; it then lasts nomination_days), `decline` (a request waiting) or `stop` (an accepted nomination). A refusal or a stop is final for that partner. Returns the nomination."""
    now = now or timezone.now()
    with transaction.atomic():
        row = Nomination.objects.select_for_update().get(pk=nomination.pk, member=user)
        waiting = row.state == "offered" and row.expires_at > now
        running = row.state == "active" and row.expires_at > now
        if action == "accept" and waiting:
            row.state = "active"
            row.expires_at = now + timedelta(days=config.settings().nomination_days)
        elif action == "decline" and waiting:
            row.state = "declined"
        elif action == "stop" and running:
            row.state = "declined"
        else:
            raise Refused(_("That request is no longer waiting for an answer."))
        row.save(update_fields=["state", "expires_at"])
        return row


def end(user, org, nomination, now=None):
    """An owner or admin of the partner ends a nomination (waiting or accepted); the member simply stops having the priority."""
    if orgs.role_of(user, org) not in MANAGERS:
        raise PermissionDenied
    with transaction.atomic():
        row = Nomination.objects.select_for_update().get(pk=nomination.pk, partner=org)
        if row.state in ("offered", "active"):
            row.state = "ended"
            row.save(update_fields=["state"])
        return row


def partner_view(org, now=None):
    """What a partner reads about its nominations: accepted ones with the member's name, and how many requests are waiting. Never an email, a reason or a declined member."""
    now = now or timezone.now()
    rows = _live(now).filter(partner=org).select_related("member").order_by("expires_at", "pk")
    return {
        "active": [
            {
                "pk": row.pk,
                "name": row.member.display_name or _("A member"),
                "until": row.expires_at,
            }
            for row in rows
        ],
        "waiting": open_count(org, now),
    }
