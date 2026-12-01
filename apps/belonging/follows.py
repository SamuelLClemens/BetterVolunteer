"""Following nonprofits and showing you are going (SO2). A member follows an approved nonprofit privately: the nonprofit sees no follower, no list and no count. "Going" is a choice each person makes for themselves (off by default): connections who also opted in see how many of their connections are going to a day, as a number and never as names, and a blocked pair never counts."""

from django.utils.translation import gettext as _

from apps.accounts.models import User
from apps.audience import services as audience
from apps.core import markets
from apps.events.models import SignUp
from apps.orgs.models import Organization
from apps.orgs.services import RuleError

from . import access
from .models import OrgFollow, Preference


def followable(slug):
    """The approved nonprofit with this slug, or None: anything else, and (CS1) another country's nonprofit on a deploy that serves one country, looks like no such page."""
    found = Organization.objects.filter(slug=slug, status="approved", kind="nonprofit").first()
    here = markets.instance()
    if found is not None and here and found.country != here:
        return None
    return found


def follow(user, org):
    """Follow a nonprofit. Following twice changes nothing."""
    if not access.may_follow(user):
        raise RuleError(_("Following is switched off."))
    if org.kind != "nonprofit" or not org.is_approved:
        raise RuleError(_("This nonprofit cannot be followed."))
    OrgFollow.objects.get_or_create(user=user, org=org)


def unfollow(user, org):
    OrgFollow.objects.filter(user=user, org=org).delete()


def is_following(user, org):
    return user.is_authenticated and OrgFollow.objects.filter(user=user, org=org).exists()


def followed(user, market=None):
    """The approved nonprofits the member follows, by name; with a market (M1) only that country's."""
    rows = Organization.objects.filter(followers__user=user, status="approved", kind="nonprofit")
    rows = rows.filter(country=market or markets.default_market())  # never both (M1)
    return rows.order_by("name", "pk")


def followed_ids(user):
    return list(followed(user).values_list("pk", flat=True))


def shows_going(user):
    return Preference.objects.filter(user=user, show_going=True).exists()


def set_going(user, on):
    """Choose whether connections who chose the same can see which days you are going to."""
    Preference.objects.update_or_create(user=user, defaults={"show_going": bool(on)})


def going_count(viewer, event):
    """How many of the viewer's connections are signed up for this day, when both chose to show it: a number, never names."""
    if not access.may_going(viewer) or not shows_going(viewer):
        return 0
    signed = set(
        SignUp.objects.filter(event=event).exclude(user=viewer).values_list("user_id", flat=True)
    )
    open_ids = set(
        Preference.objects.filter(user_id__in=signed, show_going=True).values_list(
            "user_id", flat=True
        )
    )
    related = audience.relations(viewer, open_ids)  # connected and not blocked either way
    people = User.objects.in_bulk(related.keys())
    return sum(
        1
        for pk, person in people.items()
        if person.is_active and related[pk].connected and access.same_class(viewer, person)
    )
