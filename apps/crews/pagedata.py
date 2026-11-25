"""What the crew page draws (slice SO1): the members, the crew's level from its shared verified hours, the invitation link with its three ways to share, and the days the crew signed up for with what each member did about their place."""

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from . import config, level, rules, sharing
from .models import CrewDay, Hold

DAYS_SHOWN = 8


def name_of(user):
    return user.display_name or _("A member")


def _state(hold, now):
    """What a member did about a place: took it, still holds it, gave it back, or let it lapse."""
    if hold.state == "joined":
        return "joined"
    if hold.state == "held" and hold.expires_at > now:
        return "held"
    return "gave_back" if hold.state == "cancelled" else "lapsed"


def days(crew):
    """The crew's latest days, each with its members' states."""
    rows = list(CrewDay.objects.filter(crew=crew).select_related("event__org")[:DAYS_SHOWN])
    by_day = {}
    for hold in Hold.objects.filter(crew_day__in=rows).select_related("user").order_by("id"):
        by_day.setdefault(hold.crew_day_id, []).append(hold)
    now = timezone.now()
    shown = []
    for row in rows:
        people = [
            {"name": name_of(hold.user), "state": _state(hold, now), "until": hold.expires_at}
            for hold in by_day.get(row.pk, [])
        ]
        shown.append({"event": row.event, "people": people})
    return shown


def context(request, crew):
    """The crew page for a member of `crew`."""
    user = request.user
    places = list(crew.members.select_related("user"))
    leader = rules.leader_of(crew)
    invite_url = request.build_absolute_uri(
        reverse("crews:join", kwargs={"token": crew.invite_token})
    )
    text = _("%(name)s invites you to join the crew %(crew)s on Better Volunteer: %(url)s") % {
        "name": name_of(user),
        "crew": crew.name,
        "url": invite_url,
    }
    standing = level.standing(crew)
    return {
        "crew": crew,
        "members": [
            {
                "user": place.user,
                "name": name_of(place.user),
                "leader": leader is not None and place.user_id == leader.pk,
                "me": place.user_id == user.pk,
            }
            for place in places
        ],
        "is_leader": leader is not None and leader.pk == user.pk,
        "standing": standing,
        "hours": round(standing.minutes / 60, 1),
        "hours_to_next": round(standing.minutes_to_next / 60, 1),
        "invite_url": invite_url,
        "share": sharing.links(text, _("Join my crew on Better Volunteer")),
        "full": len(places) >= config.max_size(),
        "size": len(places),
        "max_size": config.max_size(),
        "min_size": config.min_size(),
        "days": days(crew),
    }
