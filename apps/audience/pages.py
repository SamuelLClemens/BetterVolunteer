"""What the connections and list pages show of each person (PV1b), by the one rule. A connection, a person on a list or a request the member sent shows its name only where the other's Name section reaches the member, or where both opted in to People you may have met and met (C12; the owner's decision of 2026-11-24); a request the member received always shows the asker's name, because asking shows it (the owner's decision of 2026-11-24). Never an email. A person is addressed by the row between the two, never by a user id."""

from dataclasses import dataclass

from django.db import transaction
from django.db.models import Q
from django.utils.translation import gettext as _

from apps.profiles import sections
from apps.social import meet

from . import connections, lists
from .models import CONNECTED, Connection, ListEntry


@dataclass(frozen=True)
class Person:
    """One person as the member's own pages draw them."""

    row: int  # the Connection row id: the address of this person's buttons
    name: str  # "A Better Volunteer" when the member may not see the name
    initials: str  # "" when the name is not shown
    handle: str  # "" unless the member may open the other's profile
    other_id: int  # for the code that draws the page; never put in a page


def _initials(name):
    return "".join(word[0] for word in name.split()[:2]).upper()


def _people(viewer, pairs, always_named=False):
    """Person for each (row, other user) pair, in a fixed number of queries; sorted by the name shown, so a hidden name never shows its place in the order."""
    others = [other for _row, other in pairs]
    seen = sections.many(viewer, [other.pk for other in others]) if others else {}
    met = set() if always_named or not others else set(meet.met_ids(viewer, window=False))
    found = []
    for row, other in pairs:
        handle, keys = seen.get(other.pk, ("", frozenset()))
        named = always_named or sections.NAME in keys or other.pk in met
        name = other.display_name.strip() if named else ""
        found.append(
            Person(row.pk, name or _("A Better Volunteer"), _initials(name), handle, other.pk)
        )
    return sorted(found, key=lambda person: (not person.initials, person.name.lower(), person.row))


def connected_pairs(user):
    """(row, other user) for each of the member's connections: active accounts that neither person has blocked."""
    people = {person.pk: person for person in connections.connections_of(user)}
    rows = Connection.objects.filter(Q(asker=user) | Q(asked=user), state=CONNECTED)
    pairs = []
    for row in rows:
        other_id = row.asked_id if row.asker_id == user.pk else row.asker_id
        if other_id in people:
            pairs.append((row, people[other_id]))
    return pairs


@dataclass(frozen=True)
class Page:
    waiting: list  # requests waiting for the member's answer, asker named
    connected: list
    sent: list  # requests the member sent, a declined one included (it still reads as asked)
    lists: list  # the member's lists, each with `size`


def page(user):
    """The member's Connections page."""
    incoming, outgoing = connections.incoming(user), connections.outgoing(user)
    return Page(
        waiting=_people(user, [(row, row.asker) for row in incoming], always_named=True),
        connected=_people(user, connected_pairs(user)),
        sent=_people(user, [(row, row.asked) for row in outgoing]),
        lists=lists.lists_of(user),
    )


def list_page(user, list_id):
    """(the list, [(Person, on the list)]) for one of the member's lists: every connection, ticked when on it. RuleError when the list is not theirs."""
    named = lists.own(user, list_id)
    on = set(ListEntry.objects.filter(connection_list=named).values_list("person_id", flat=True))
    people = _people(user, connected_pairs(user))
    return named, [(person, person.other_id in on) for person in people]


@transaction.atomic
def save_people(user, list_id, row_ids):
    """Make exactly the connections whose rows are in `row_ids` the people on one of the member's lists; a row that is not one of their connections is ignored. Returns (added, taken off). RuleError: not their list, or the list would be too full."""
    named = lists.own(user, list_id)
    wanted_rows = {int(pk) for pk in row_ids if str(pk).isdigit()}
    by_row = {row.pk: other for row, other in connected_pairs(user)}
    wanted = {by_row[pk].pk: by_row[pk] for pk in wanted_rows if pk in by_row}
    on = set(ListEntry.objects.filter(connection_list=named).values_list("person_id", flat=True))
    gone = on - set(wanted)
    for person_id in gone:
        ListEntry.objects.filter(connection_list=named, person_id=person_id).delete()
    added = 0
    for person_id, person in wanted.items():
        if person_id not in on:
            lists.add(user, named.pk, person)
            added += 1
    return added, len(gone)
