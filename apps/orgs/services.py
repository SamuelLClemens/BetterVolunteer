"""Organization rules: who may see, edit and run a team, registration, approval, invitations and the hand-over when an owner leaves."""

import logging

from django.db import IntegrityError, transaction
from django.db.models import Case, IntegerField, When
from django.dispatch import Signal
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from django.utils.translation import gettext as _

from apps.accounts import services as accounts

from . import documents
from .models import ROLES, Membership, Organization, TeamInvite
from .registry import services as registry

MAX_OWNED = 5  # organizations one person may own: a brake on spam registrations
RESERVED_SLUGS = {"new"}  # path words that sit where a slug would
MANAGERS = ("owner", "admin")
logger = logging.getLogger(__name__)
approved = Signal()  # sent with `org` when an administrator approves an organization; apps that hold work waiting for it listen (hours sends the noted hours, H1)


class RuleError(Exception):
    """A rule stopped the action; the message (already translated) is meant for the person."""


# --- Who may do what -------------------------------------------------------------------------


def role_of(user, org):
    """The person's role in the organization, or None (anonymous people and outsiders)."""
    if not user.is_authenticated:
        return None
    return Membership.objects.filter(org=org, user=user).values_list("role", flat=True).first()


def membership_by_slug(user, slug):
    """The person's membership in the organization with this slug (the key to its manage pages)."""
    return Membership.objects.filter(user=user, org__slug=slug).select_related("org").first()


def memberships_of(user):
    """Memberships in organizations that are still open, oldest first."""
    return Membership.objects.filter(user=user).exclude(org__status="closed").select_related("org")


def may_edit(role):
    return role in MANAGERS


def may_manage_team(role):
    return role in MANAGERS


def assignable_roles(role):
    """Roles this role may give out: owners any, admins coordinators and staff, nobody else any."""
    if role == "owner":
        return [code for code, _label in ROLES]
    return ["coordinator", "staff"] if role == "admin" else []


def landing_org(user):
    """The organization a person who joined as a nonprofit or business starts in: their first open one of that kind."""
    if user.start == "member":
        return None
    mine = memberships_of(user).filter(org__kind=user.start).first()
    return mine.org if mine else None


# --- Registration and approval ----------------------------------------------------------------


def new_slug(name, kind):
    base = slugify(name)[:50] or kind  # names in other scripts fall back to the kind
    if base in RESERVED_SLUGS:
        base += "-org"
    slug, count = base, 1
    while Organization.objects.filter(slug=slug).exists():
        count += 1
        slug = f"{base}-{count}" if count < 20 else f"{base}-{get_random_string(5).lower()}"
    return slug


@transaction.atomic
def register(user, data, check=None):
    """Create an organization (waiting for approval) with this person as its owner.

    `check` is the registry result the registrant confirmed: it is stored for the reviewer and never approves anything.
    """
    if Membership.objects.filter(user=user, role="owner").count() >= MAX_OWNED:
        raise RuleError(
            _("You already run %(count)d organizations. Contact us if you need more.")
            % {"count": MAX_OWNED}
        )
    for _attempt in range(3):  # a second registration with the same name may take the slug first
        try:
            with transaction.atomic():
                org = Organization.objects.create(**data, slug=new_slug(data["name"], data["kind"]))
            break
        except IntegrityError:
            continue
    else:
        raise RuleError(_("We could not register the organization. Please try again."))
    Membership.objects.create(org=org, user=user, role="owner")
    if check and check.asks:
        registry.save_claim(org, check)
    return org


def review(org, status, reviewer, note=""):
    """Record an administrator's decision (approved, rejected, closed) with a note the team can read."""
    org.status, org.status_note = status, note
    org.reviewed_by, org.reviewed_at = reviewer, timezone.now()
    org.save(update_fields=["status", "status_note", "reviewed_by", "reviewed_at"])
    settled(org)


def settled(org):
    """What follows a decision, whether it came from the Approve action or from the edit form: the proof is deleted once the claim is decided (legal item 18), and an approval is announced.

    A listener that fails is logged and never undoes the approval; the listeners keep their own work safe to repeat.
    """
    if org.status != "pending":
        documents.purge(org)
    if org.status == "approved":
        for receiver, answer in approved.send_robust(sender=Organization, org=org):
            if isinstance(answer, Exception):
                logger.error("approval listener %r failed", receiver, exc_info=answer)


# --- The team ---------------------------------------------------------------------------------


def _locked(org):
    """Serialize team changes per organization, so two owners cannot demote each other at once."""
    return Organization.objects.select_for_update().get(pk=org.pk)


def _keep_an_owner(target):
    others = Membership.objects.filter(org=target.org, role="owner").exclude(pk=target.pk)
    if target.role == "owner" and not others.exists():
        raise RuleError(
            _("An organization needs at least one owner. Make someone else an owner first.")
        )


def invite(actor, email, role):
    """Invite an email address to the team. The answer never says whether the address has an account."""
    if role not in assignable_roles(actor.role):
        raise RuleError(_("You cannot invite someone with that role."))
    email = email.strip().lower()
    if Membership.objects.filter(org=actor.org, user__email__iexact=email).exists():
        raise RuleError(_("That person is already on the team."))
    TeamInvite.objects.update_or_create(
        org=actor.org, email=email, defaults={"role": role, "invited_by": actor.user}
    )


def invitations_for(user):
    """Invitations waiting for this person's address (open organizations only)."""
    return (
        TeamInvite.objects.filter(email__iexact=user.email)
        .exclude(org__status__in=["rejected", "closed"])
        .select_related("org")
    )


def accept(user, invite):
    """Join the team with the invited role (an existing role is never changed by an invitation)."""
    Membership.objects.get_or_create(org=invite.org, user=user, defaults={"role": invite.role})
    invite.delete()


def decline(invite):
    invite.delete()


@transaction.atomic
def change_role(actor, target, role):
    _locked(actor.org)
    if target.org_id != actor.org_id or target.role not in assignable_roles(actor.role):
        raise RuleError(_("You cannot change this person's role."))
    if role not in assignable_roles(actor.role):
        raise RuleError(_("You cannot give someone that role."))
    if role != "owner":
        _keep_an_owner(target)
    target.role = role
    target.save(update_fields=["role"])


@transaction.atomic
def remove(actor, target):
    """Remove a person from the team; anyone may remove themselves (except the last owner)."""
    _locked(actor.org)
    if target.org_id != actor.org_id:
        raise RuleError(_("You cannot remove this person."))
    if target.pk != actor.pk and target.role not in assignable_roles(actor.role):
        raise RuleError(_("You cannot remove this person."))
    _keep_an_owner(target)
    target.delete()


def cancel_invite(actor, invite):
    if invite.org_id != actor.org_id:
        raise RuleError(_("You cannot cancel this invitation."))
    invite.delete()


# --- Accounts ---------------------------------------------------------------------------------


def hand_over(user):
    """Before an account is deleted: another team member inherits each organization it solely owned, else it closes."""
    for mine in Membership.objects.filter(user=user, role="owner").select_related("org"):
        others = mine.org.memberships.exclude(user=user)
        if others.filter(role="owner").exists():
            continue
        heir = others.order_by(
            Case(
                When(role="admin", then=0),
                When(role="coordinator", then=1),
                default=2,
                output_field=IntegerField(),
            ),
            "created_at",
        ).first()
        if heir:
            heir.role = "owner"
            heir.save(update_fields=["role"])
        else:
            review(mine.org, "closed", None, "Its last owner deleted their account.")
    TeamInvite.objects.filter(email__iexact=user.email).delete()


@accounts.exporter("organizations")
def export(user):
    """Part of "Download my data": the teams this person is on, the invitations waiting for them and the documents they gave a reviewer."""
    return {
        "teams": [
            {
                "organization": mine.org.name,
                "kind": mine.org.kind,
                "role": mine.role,
                "joined": mine.created_at.isoformat(),
            }
            for mine in Membership.objects.filter(user=user).select_related("org")
        ],
        "invitations": [
            {"organization": invite.org.name, "role": invite.role}
            for invite in invitations_for(user)
        ],
        "documents": documents.export(user),
    }
