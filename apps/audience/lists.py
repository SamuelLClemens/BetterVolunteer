"""Named lists of a member's connections (PV1), such as "Family" or "Food bank crew". Only the owner sees a list, its name and who is on it, and only a connection can be on one. An item shared with Chosen connections names lists, so deleting a list narrows what the item reached and never widens it."""

from django.db import transaction
from django.db.models import Count
from django.utils.translation import gettext as _

from . import limits, services
from .connections import RuleError
from .models import ConnectionList, ListEntry

NAME_LENGTH = 40


def lists_of(owner):
    """The member's lists by name, each with `size`, the number of people on it."""
    rows = ConnectionList.objects.filter(owner=owner).annotate(size=Count("entries"))
    return list(rows.order_by("name", "pk"))  # Meta.ordering does not apply to a grouped query


def _clean(name):
    name = " ".join((name or "").split())
    if not name or len(name) > NAME_LENGTH:
        raise RuleError(_("Give the list a name of up to 40 characters."))
    return name


def own(owner, list_id):
    """One of the member's lists, or RuleError when it is not theirs (or does not exist: the same answer)."""
    found = ConnectionList.objects.filter(owner=owner, pk=list_id).first()
    if found is None:
        raise RuleError(_("This list is not yours."))
    return found


def _name_taken(owner, name, but=None):
    return ConnectionList.objects.filter(owner=owner, name__iexact=name).exclude(pk=but).exists()


@transaction.atomic
def create(owner, name):
    """A new empty list. RuleError: no name or a long one, a name the member already uses (any case), or too many lists."""
    name = _clean(name)
    if ConnectionList.objects.filter(owner=owner).count() >= limits.limits().max_lists:
        raise RuleError(_("You have as many lists as you can keep. Delete one first."))
    if _name_taken(owner, name):
        raise RuleError(_("You already have a list with this name."))
    return ConnectionList.objects.create(owner=owner, name=name)


@transaction.atomic
def rename(owner, list_id, name):
    named, name = own(owner, list_id), _clean(name)
    if _name_taken(owner, name, but=named.pk):
        raise RuleError(_("You already have a list with this name."))
    named.name = name
    named.save(update_fields=["name"])
    return named


def delete(owner, list_id):
    """Delete one of the member's lists. Items shared with it alone now reach nobody but the member. True when there was one."""
    deleted, _rows = ConnectionList.objects.filter(owner=owner, pk=list_id).delete()
    return bool(deleted)


@transaction.atomic
def add(owner, list_id, person):
    """Put a connection on one of the member's lists. RuleError: not their list, not a connection, or the list is full."""
    named = own(owner, list_id)
    if not services.relation(owner, person.pk).connected:
        raise RuleError(_("Only your connections can be on a list."))
    if named.entries.count() >= limits.limits().max_per_list:
        raise RuleError(_("This list is full."))
    entry, _created = ListEntry.objects.get_or_create(connection_list=named, person=person)
    return entry


def take_off(owner, list_id, person):
    """Take someone off one of the member's lists. True when they were on it."""
    deleted, _rows = ListEntry.objects.filter(
        connection_list__owner=owner, connection_list_id=list_id, person=person
    ).delete()
    return bool(deleted)


def people_on(owner, list_id):
    """Who is on one of the member's lists, by name."""
    named = own(owner, list_id)
    entries = named.entries.select_related("person").order_by("person__display_name", "pk")
    return [entry.person for entry in entries]
