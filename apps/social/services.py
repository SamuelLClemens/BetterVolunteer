"""Community rules: the opt-in switch, follow, hide and the lists on the page. Nobody is shown to anyone unless both opted in; an unknown code, a person who did not opt in and a person never met all answer the same, so nothing reveals who is a member."""

from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.accounts.models import User

from . import invite, meet
from .limits import limits
from .models import Follow, Hidden, Preference

HOME_SHOWN = 4  # faces on member home


class Unavailable(LookupError):
    """That person cannot be followed, hidden or shown to this member."""


class LimitReached(ValueError):
    """The member follows as many people as the pilot allows."""


@dataclass(frozen=True)
class Page:
    """Everything the community page draws for one member."""

    preference: Preference
    suggestions: list  # people met who are not followed, newest shared day first
    following: list
    hidden: list  # people this member hid, each with Show again
    followers: int  # a number only: followers are never named
    invite: dict  # url, text, whatsapp, sms
    joined: int  # friends who joined through the invite link


@dataclass(frozen=True)
class Community:
    """What member home shows: whether the switch is on and a few people met."""

    on: bool
    people: list


def preference_for(user):
    """The person's switch, made off (with a fresh random code) the first time it is needed."""
    pref = Preference.objects.filter(user=user).first()
    while pref is None:
        try:
            with transaction.atomic():
                pref = Preference.objects.get_or_create(user=user)[0]
        except IntegrityError:  # another request made it, or a code collided: look again
            pref = Preference.objects.filter(user=user).first()
    return pref


def set_discoverable(user, on):
    """Turn "let people I volunteered beside find me" on or off. Off hides the person at once and deletes nothing: follows and hides come back when it is turned on again."""
    pref = preference_for(user)
    if on and not pref.discoverable:
        pref.discoverable_since = timezone.now()
    pref.discoverable = bool(on)
    pref.save(update_fields=["discoverable", "discoverable_since"])
    return pref


def _target(code):
    pref = Preference.objects.select_related("user").filter(code=code, user__is_active=True).first()
    if pref is None:
        raise Unavailable
    return pref.user


def follow(user, code):
    """Follow someone met: both opted in, neither hid the other, a verified volunteer day shared (no time limit). Following twice is one follow."""
    target = _target(code)
    if target.pk == user.pk or not meet.have_met(user, target):
        raise Unavailable
    if Follow.objects.filter(follower=user, followee=target).exists():
        return
    if Follow.objects.filter(follower=user).count() >= limits().max_following:
        raise LimitReached(
            _(
                "You follow as many people as the pilot allows. Stop following someone to follow another."
            )
        )
    Follow.objects.get_or_create(follower=user, followee=target)


def unfollow(user, code):
    """Stop following; always allowed for a follow the person has."""
    if not Follow.objects.filter(follower=user, followee=_target(code)).delete()[0]:
        raise Unavailable


def hide(user, code):
    """Not now: the two stop seeing each other in suggestions, follow lists and counts. Hiding twice is one hide."""
    target = _target(code)
    if Hidden.objects.filter(user=user, other=target).exists():
        return
    if target.pk == user.pk or not meet.have_met(user, target):
        raise Unavailable
    Hidden.objects.get_or_create(user=user, other=target)


def unhide(user, code):
    """Show again someone this person hid (the other side's own hide, if any, stays)."""
    if not Hidden.objects.filter(user=user, other=_target(code)).delete()[0]:
        raise Unavailable


def following_ids(user):
    """The people followed who are still visible: opted in, active and not hidden either way. Their rows are kept while they are not."""
    return list(
        Follow.objects.filter(
            follower=user,
            followee__is_active=True,
            followee__social_preference__discoverable=True,
        )
        .exclude(followee_id__in=meet.hidden_ids(user))
        .order_by("-created_at", "-id")
        .values_list("followee_id", flat=True)
    )


def follower_count(user):
    """A number: how many visible people follow this member."""
    return (
        Follow.objects.filter(
            followee=user,
            follower__is_active=True,
            follower__social_preference__discoverable=True,
        )
        .exclude(follower_id__in=meet.hidden_ids(user))
        .count()
    )


def _hidden_by(user):
    return list(
        Hidden.objects.filter(
            user=user, other__is_active=True, other__social_preference__discoverable=True
        )
        .order_by("-created_at", "-id")
        .values_list("other_id", flat=True)
    )


def page(user, invite_url):
    """The community page for a member. Until they opt in it holds the switch and the invite and nothing about anyone else; what they follow and hid is kept and returns when they opt in."""
    pref = preference_for(user)
    shown = {"suggestions": [], "following": [], "hidden": [], "followers": 0}
    if pref.discoverable:
        followed = following_ids(user)
        wanted = limits().max_suggestions + len(followed)
        suggested = [pk for pk in meet.met_ids(user, limit=wanted) if pk not in set(followed)][
            : limits().max_suggestions
        ]
        hidden = _hidden_by(user)
        people = {person.pk: person for person in meet.cards(suggested + followed + hidden)}

        def pick(ids):
            return [people[pk] for pk in ids if pk in people]

        shown = {
            "suggestions": pick(suggested),
            "following": pick(followed),
            "hidden": pick(hidden),
            "followers": follower_count(user),
        }
    return Page(
        preference=pref,
        invite=invite.links(invite_url(pref.code)),
        joined=invite.people_joined(user),
        **shown,
    )


def home_card(user):
    """Member home's community card: the switch and up to four people met."""
    on = meet.is_discoverable(user)
    return Community(on, meet.cards(meet.met_ids(user, limit=HOME_SHOWN)) if on else [])


@accounts.exporter("social")
def export(user):
    """Part of "Download my data": the switch, who I follow (names of people still visible), how many I hid and how many friends joined."""
    pref = Preference.objects.filter(user=user).first()
    if pref is None:
        return None
    return {
        "discoverable": pref.discoverable,
        "discoverable_since": pref.discoverable_since.isoformat()
        if pref.discoverable_since
        else None,
        "invite_code": pref.code,
        "following": sorted(
            User.objects.filter(pk__in=following_ids(user)).values_list("display_name", flat=True)
        ),
        "hidden": Hidden.objects.filter(user=user).count(),
        "friends_joined": invite.people_joined(user),
    }
