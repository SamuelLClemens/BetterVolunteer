"""Part of "Download my data" (slice SO1): the crews the member belongs to and the places held for them or shared by them. Other members' names and hours are never here, and a buddy link's secret is not kept in the file."""

from django.db.models import Q

from apps.accounts import services as accounts

from .models import CrewMember, Hold


@accounts.exporter("crews")
def export(user):
    places = CrewMember.objects.filter(user=user).select_related("crew")
    holds = Hold.objects.filter(Q(user=user) | Q(sharer=user)).select_related("event")
    if not places.exists() and not holds.exists():
        return None
    return {
        "crews": [
            {"name": place.crew.name, "joined": place.joined_at.isoformat()} for place in places
        ],
        "held_places": [
            {
                "kind": hold.kind,
                "day": hold.event.title,
                "state": hold.state,
                "held_until": hold.expires_at.isoformat(),
                "shared_by_me": hold.sharer_id == user.pk,
            }
            for hold in holds
        ],
    }
