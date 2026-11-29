"""The people a member may thank or see on a day (SO2): those met on that day by the rule of People you may have met (both opted in, hours verified on the day, neither hid the other, a crowded day counts for nothing), minus anyone blocked either way and anyone of the other age class. A card names a person only because they opted in."""

from django.db.models import Q

from apps.accounts.models import User
from apps.messaging.models import Block
from apps.social import meet

from . import access


def blocked_between(user, ids):
    """The ids among `ids` that have a block either way with `user` (a silent block: neither side is told)."""
    rows = Block.objects.filter(
        Q(blocker=user, blocked_id__in=ids) | Q(blocked=user, blocker_id__in=ids)
    ).values_list("blocker_id", "blocked_id")
    return {pk for pair in rows for pk in pair} - {user.pk}


def met_on(user, event):
    """Cards of the people `user` met on `event`, in the order of People you may have met."""
    ids = meet.met_ids_on(user, event)
    if not ids:
        return []
    found = User.objects.in_bulk(ids)
    apart = blocked_between(user, ids)
    kept = [
        pk for pk in ids if pk in found and pk not in apart and access.same_class(user, found[pk])
    ]
    return meet.cards(kept, viewer=user)
