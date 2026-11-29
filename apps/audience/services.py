"""The one rule of who sees what (PV1): `can_see(viewer, item)` answers for every page, list, search, email, sitemap and export that shows something a member shares. The owner always; anyone, a visitor too, a Public item; a connection a Connections item; a connection on one of the item's lists a Chosen connections item. Nothing else opens anything: not staff, not a nonprofit or employer role, not a pending request, not a list entry without the connection, and never while either person has blocked the other."""

from collections import defaultdict
from dataclasses import dataclass

from django.db.models import Q

from apps.messaging.models import Block
from apps.quests import minors

from .models import (
    AUDIENCES,
    CHOSEN,
    CONNECTED,
    CONNECTIONS,
    ONLY_ME,
    PUBLIC,
    Connection,
    ConnectionList,
    ListEntry,
)

KNOWN = frozenset(code for code, _label in AUDIENCES)
WIDTH = {ONLY_ME: 0, CHOSEN: 1, CONNECTIONS: 2, PUBLIC: 3}  # narrowest first
MINOR_WIDEST = CONNECTIONS  # a minor's item is never Public (docs/MASTER-PLAN.md section 19)


@dataclass(frozen=True)
class Item:
    """What the rule reads from anything a member shares; a feature builds one per item (apps/profiles/sections.py builds one per profile section)."""

    owner_id: int
    audience: str
    lists: frozenset = frozenset()  # ids of the owner's lists; read only for Chosen connections
    withdrawn: bool = False  # hidden by our team or the owner's account closed: the owner's alone
    minor: bool = False  # the owner is under 18: Public reads as Connections
    hidden: bool = False  # the owner hid it from everyone else (PV1c), keeping its audience for when they show it again


@dataclass(frozen=True)
class Relation:
    """How a viewer stands to an owner: connected or not, and which of the owner's lists hold the viewer."""

    connected: bool = False
    lists: frozenset = frozenset()


NONE = Relation()


def audience_of(value, minor=False):
    """The audience a stored value means: an unknown or older value (C10's "private") is Only me, and a minor's Public is Connections."""
    audience = value if value in KNOWN else ONLY_ME
    if minor and WIDTH[audience] > WIDTH[MINOR_WIDEST]:
        return MINOR_WIDEST
    return audience


def choices_for(user):
    """The audiences this member may choose, narrowest first: all four, or none wider than Connections for a minor."""
    widest = MINOR_WIDEST if minors.is_minor(user) else PUBLIC
    return [(code, label) for code, label in AUDIENCES if WIDTH[code] <= WIDTH[widest]]


def check(user, audience, lists=()):
    """(audience, sorted list ids) to store for an item of `user`, or ValueError: an audience they may not choose (unknown, or Public for a minor), Chosen connections without lists of their own, or lists with any other audience."""
    if audience not in {code for code, _label in choices_for(user)}:
        raise ValueError(f"Not an audience this member may choose: {audience!r}")
    wanted = {int(pk) for pk in lists or ()}
    if audience != CHOSEN:
        if wanted:
            raise ValueError("Lists go only with Chosen connections")
        return audience, []
    owned = set(
        ConnectionList.objects.filter(owner=user, pk__in=wanted).values_list("pk", flat=True)
    )
    if not wanted or owned != wanted:
        raise ValueError("Chosen connections needs one or more of the member's own lists")
    return audience, sorted(wanted)


def _signed_in(viewer):
    return viewer is not None and viewer.is_authenticated


def relations(viewer, owner_ids):
    """How the viewer stands to each owner, in three queries whatever their number: {owner id: Relation} for the owners they are connected to (read anyone missing as NONE). A visitor, and the viewer as an owner, get nothing."""
    if not _signed_in(viewer):
        return {}
    me, ids = viewer.pk, set(owner_ids) - {viewer.pk}
    if not ids:
        return {}
    pairs = (
        Connection.objects.filter(state=CONNECTED)
        .filter(Q(asker_id=me, asked_id__in=ids) | Q(asked_id=me, asker_id__in=ids))
        .values_list("asker_id", "asked_id")
    )
    connected = {asker if asked == me else asked for asker, asked in pairs}
    if not connected:
        return {}
    blocks = Block.objects.filter(
        Q(blocker_id=me, blocked_id__in=connected) | Q(blocked_id=me, blocker_id__in=connected)
    ).values_list("blocker_id", "blocked_id")
    connected -= {blocker if blocked == me else blocked for blocker, blocked in blocks}
    found = defaultdict(set)
    entries = ListEntry.objects.filter(
        person_id=me, connection_list__owner_id__in=connected
    ).values_list("connection_list__owner_id", "connection_list_id")
    for owner_id, list_id in entries:
        found[owner_id].add(list_id)
    return {pk: Relation(True, frozenset(found[pk])) for pk in connected}


def relation(viewer, owner_id):
    """How the viewer stands to one owner (NONE unless connected)."""
    return relations(viewer, [owner_id]).get(owner_id, NONE)


def can_see(viewer, item, rel=None):
    """True when `viewer` may see `item` (an Item, or anything with the same attributes). Pass `rel`, the viewer's Relation to this item's owner, when checking many items of one owner or a list of owners; otherwise it is read only when the audience needs it."""
    if _signed_in(viewer) and viewer.pk == item.owner_id:
        return True
    if item.withdrawn or getattr(item, "hidden", False):
        return False
    audience = audience_of(item.audience, item.minor)
    if audience == PUBLIC:
        return True
    if audience == ONLY_ME or not _signed_in(viewer):
        return False
    if rel is None:
        rel = relation(viewer, item.owner_id)
    if not rel.connected:
        return False
    return audience == CONNECTIONS or not rel.lists.isdisjoint(item.lists)
