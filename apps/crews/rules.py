"""Who may do what with a crew (slice SO1): start one, join by its link, leave, and, for its leader, replace the link or remove a member. Every refusal is a RuleError whose words are shown to the person. Nobody is a minor today (`minors.is_minor`, no age band exists), so no age is read here."""

import secrets

from django.db import transaction
from django.db.models import Count
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError
from apps.quests import minors

from . import config, holds
from .models import Crew, CrewMember


def new_token():
    """A secret for an invite link or a buddy link: long enough that nobody guesses it."""
    return secrets.token_urlsafe(24)


def may_use(user):
    """Crews are for a signed-in member who is not a minor, while the switch is on."""
    return bool(config.crews_enabled() and user.is_authenticated and not minors.is_minor(user))


def may_buddy(user):
    """Bringing a buddy is for a signed-in member who is not a minor, while its switch is on."""
    return bool(config.buddy_enabled() and user.is_authenticated and not minors.is_minor(user))


def _require_person(user):
    if not user.is_authenticated:
        raise RuleError(_("Log in to continue."))
    if minors.is_minor(user):
        raise RuleError(_("Crews and buddies are for members aged 18 and over."))


def require(user):
    """The crew rules: a signed-in adult member, and the crews switch on."""
    _require_person(user)
    if not config.crews_enabled():
        raise RuleError(_("Crews are switched off."))


def require_buddy(user):
    """The buddy rules: a signed-in adult member, and the buddy switch on."""
    _require_person(user)
    if not config.buddy_enabled():
        raise RuleError(_("Bringing a buddy is switched off."))


def mine(user):
    """The member's crews with their size, by name."""
    ids = CrewMember.objects.filter(user=user).values("crew")
    return Crew.objects.filter(pk__in=ids).annotate(size=Count("members")).order_by("name", "id")


def find_for(user, pk):
    """The crew if this person is in it, else None: a crew is invisible to everyone else (the page answers 404)."""
    if not user.is_authenticated:
        return None
    return Crew.objects.filter(pk=pk, members__user=user).first()


def leader_of(crew):
    """The person who started the crew while they are in it, else the member who joined first."""
    members = list(crew.members.select_related("user"))
    for place in members:
        if place.user_id == crew.created_by_id:
            return place.user
    return members[0].user if members else None


def is_leader(user, crew):
    leader = leader_of(crew)
    return leader is not None and leader.pk == user.pk


@transaction.atomic
def create(user, name):
    """Start a crew; the person is its first member and its leader."""
    require(user)
    name = " ".join((name or "").split())
    if not name:
        raise RuleError(_("Give your crew a name."))
    if len(name) > config.name_max():
        raise RuleError(
            _("A crew name has at most %(count)d characters.") % {"count": config.name_max()}
        )
    if CrewMember.objects.filter(user=user).count() >= config.max_crews():
        raise RuleError(
            _("You are in %(count)d crews already, the most one person can be in.")
            % {"count": config.max_crews()}
        )
    crew = Crew.objects.create(name=name, created_by=user, invite_token=new_token())
    CrewMember.objects.create(crew=crew, user=user)
    return crew


def by_token(token):
    """The crew an invite link belongs to, or None for a link that never existed or was replaced."""
    return Crew.objects.filter(invite_token=token).first() if token else None


@transaction.atomic
def join(user, token):
    """Join the crew an invite link opens. Joining twice changes nothing; a crew that holds 12 people refuses the 13th."""
    require(user)
    crew = Crew.objects.select_for_update().filter(invite_token=token).first() if token else None
    if crew is None:
        raise RuleError(_("This invitation link does not work. Ask the crew for a new one."))
    if CrewMember.objects.filter(crew=crew, user=user).exists():
        return crew
    if crew.members.count() >= config.max_size():
        raise RuleError(
            _("This crew already has %(count)d members, the most a crew holds.")
            % {"count": config.max_size()}
        )
    if CrewMember.objects.filter(user=user).count() >= config.max_crews():
        raise RuleError(
            _("You are in %(count)d crews already, the most one person can be in.")
            % {"count": config.max_crews()}
        )
    CrewMember.objects.create(crew=crew, user=user)
    return crew


@transaction.atomic
def leave(user, crew):
    """Leave a crew: held places for the person on its days go back to everyone, and a crew with nobody left is deleted."""
    place = CrewMember.objects.filter(crew=crew, user=user).first()
    if place is None:
        return
    holds.cancel_for(user, crew)
    place.delete()
    if not crew.members.exists():
        crew.delete()


def _require_leader(actor, crew):
    if not is_leader(actor, crew):
        raise RuleError(_("Only the crew's leader can do this."))


@transaction.atomic
def remove(actor, crew, user_id):
    """The leader takes a member out of the crew."""
    _require_leader(actor, crew)
    place = crew.members.filter(user_id=user_id).select_related("user").first()
    if place is None:
        raise RuleError(_("This person is not in the crew."))
    if place.user_id == actor.pk:
        raise RuleError(_("Use Leave to leave your own crew."))
    holds.cancel_for(place.user, crew)
    place.delete()


@transaction.atomic
def replace_link(actor, crew):
    """The leader replaces the invite link: the old one stops working at once."""
    _require_leader(actor, crew)
    crew.invite_token = new_token()
    crew.save(update_fields=["invite_token"])
    return crew
