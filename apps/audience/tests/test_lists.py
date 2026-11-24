"""Named lists (PV1): the owner's alone, connections only, a name once per member in any case, the DRAFT limits, and taking someone off or deleting a list narrows what a Chosen item reaches, never widens it."""

import pytest

from apps.audience import lists
from apps.audience.connections import RuleError
from apps.audience.models import CHOSEN, ConnectionList
from apps.audience.services import Item, can_see


def test_a_list_is_made_once_per_name_in_any_case(world):
    crew = lists.create(world.owner, "  Food   bank crew ")
    assert crew.name == "Food bank crew"
    for name in ("food BANK crew", "family", "", "   ", "x" * 41):
        with pytest.raises(RuleError):
            lists.create(world.owner, name)
    assert lists.create(world.member, "Family").owner == world.member  # another member's own


def test_rename_keeps_names_apart(world):
    crew = lists.create(world.owner, "Crew")
    with pytest.raises(RuleError):
        lists.rename(world.owner, crew.pk, "FAMILY")
    assert lists.rename(world.owner, crew.pk, "Food bank crew").name == "Food bank crew"
    assert lists.rename(world.owner, crew.pk, "food bank CREW").name == "food bank CREW"


def test_only_a_connection_can_be_on_a_list(world):
    assert lists.add(world.owner, world.family.pk, world.connection).person == world.connection
    for person in (world.member, world.staff, world.nonprofit, world.employer):
        with pytest.raises(RuleError):
            lists.add(world.owner, world.family.pk, person)
    assert [p.display_name for p in lists.people_on(world.owner, world.family.pk)] == [
        "Cody",
        "Lisa",
    ]


def test_nobody_else_reads_or_changes_a_members_list(world):
    for change in (
        lambda: lists.add(world.listed, world.family.pk, world.owner),
        lambda: lists.rename(world.listed, world.family.pk, "Mine now"),
        lambda: lists.people_on(world.listed, world.family.pk),
    ):
        with pytest.raises(RuleError):
            change()
    assert not lists.delete(world.listed, world.family.pk)
    assert not lists.take_off(world.listed, world.family.pk, world.listed)
    assert ConnectionList.objects.get(pk=world.family.pk).name == "Family"


def test_the_draft_limits_hold(world, numbers):
    numbers(max_lists=2, max_per_list=1)
    lists.create(world.owner, "Crew")
    with pytest.raises(RuleError):
        lists.create(world.owner, "Neighbours")
    with pytest.raises(RuleError):
        lists.add(world.owner, world.family.pk, world.connection)  # Lisa fills it


def test_taking_someone_off_or_deleting_the_list_narrows_a_chosen_item(world):
    shared = Item(world.owner.pk, CHOSEN, frozenset({world.family.pk}))
    assert can_see(world.listed, shared)
    assert lists.take_off(world.owner, world.family.pk, world.listed)
    assert not can_see(world.listed, shared)
    lists.add(world.owner, world.family.pk, world.listed)
    assert lists.delete(world.owner, world.family.pk)
    assert not can_see(world.listed, shared) and can_see(world.owner, shared)


def test_lists_of_counts_who_is_on_each(world):
    lists.create(world.owner, "Crew")
    assert [(named.name, named.size) for named in lists.lists_of(world.owner)] == [
        ("Crew", 0),
        ("Family", 1),
    ]
