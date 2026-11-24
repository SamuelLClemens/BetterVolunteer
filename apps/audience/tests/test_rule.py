"""The one rule (PV1): for each audience and each viewer of section 19 (visitor, member, connection, listed connection, employer, nonprofit, owner, staff), exactly who sees an item; then what never opens anything: an unknown value, a withdrawn item, a minor's Public, a request that is not a connection, a block, a list without the connection, another owner's list."""

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.audience import services
from apps.audience.models import (
    ASKED,
    AUDIENCES,
    CHOSEN,
    CONNECTED,
    CONNECTIONS,
    DECLINED,
    ENDED,
    ONLY_ME,
    PUBLIC,
    Connection,
    ConnectionList,
    ListEntry,
)
from apps.audience.services import Item, can_see
from apps.messaging.models import Block
from apps.quests import minors

from .conftest import SEES, VIEWERS, connect


def item(world, audience, **fields):
    return Item(world.owner.pk, audience, frozenset({world.family.pk}), **fields)


def seen_by(world, it):
    return {name for name in VIEWERS if can_see(world.viewers[name], it)}


def test_every_viewer_of_section_19_is_in_the_table():
    assert set(SEES) == set(VIEWERS) and len(VIEWERS) == 8


@pytest.mark.parametrize("viewer", VIEWERS)
@pytest.mark.parametrize("audience", [code for code, _label in AUDIENCES])
def test_each_viewer_sees_exactly_the_audiences_meant_for_them(world, viewer, audience):
    assert can_see(world.viewers[viewer], item(world, audience)) is (audience in SEES[viewer])


@pytest.mark.parametrize("value", ["private", "friends", "", "PUBLIC", None])
def test_an_unknown_or_older_value_reads_as_only_me(world, value):
    assert seen_by(world, item(world, value)) == {"owner"}


@pytest.mark.parametrize("audience", [PUBLIC, CONNECTIONS, CHOSEN])
def test_a_withdrawn_item_is_its_owners_alone(world, audience):
    assert seen_by(world, item(world, audience, withdrawn=True)) == {"owner"}


def test_a_minors_public_item_reads_as_connections(world):
    seen = seen_by(world, item(world, PUBLIC, minor=True))
    assert seen == {"owner", "connection", "listed"}


def test_a_minor_may_never_choose_public(world, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == world.owner.pk)
    assert [code for code, _label in services.choices_for(world.owner)] == [
        ONLY_ME,
        CHOSEN,
        CONNECTIONS,
    ]
    with pytest.raises(ValueError):
        services.check(world.owner, PUBLIC)
    assert services.check(world.member, PUBLIC) == (PUBLIC, [])


@pytest.mark.parametrize("state", [ASKED, DECLINED, ENDED])
def test_a_request_or_an_ending_is_not_a_connection(world, state):
    Connection.objects.filter(asker=world.owner, asked=world.connection).update(state=state)
    assert not can_see(world.connection, item(world, CONNECTIONS))
    Connection.objects.filter(asker=world.owner, asked=world.connection).update(state=CONNECTED)
    assert can_see(world.connection, item(world, CONNECTIONS))


@pytest.mark.parametrize("owner_blocks", [True, False])
def test_a_block_either_way_closes_what_the_connection_opened(world, owner_blocks):
    pair = (world.owner, world.listed) if owner_blocks else (world.listed, world.owner)
    Block.objects.bulk_create(
        [Block(blocker=pair[0], blocked=pair[1])]
    )  # no signal: the rule alone
    assert Connection.objects.filter(state=CONNECTED, asker=world.listed).exists()
    for audience in (CONNECTIONS, CHOSEN):
        assert not can_see(world.listed, item(world, audience))
    assert can_see(world.listed, item(world, PUBLIC))  # a visitor sees it anyway


def test_a_list_entry_without_the_connection_opens_nothing(world):
    ListEntry.objects.create(connection_list=world.family, person=world.member)
    assert not can_see(world.member, item(world, CHOSEN))


def test_a_list_of_another_owner_opens_nothing(world):
    """Cody is on Mona's list called Family, and connected to both; Iris's Chosen item names her own Family only."""
    connect(world.member, world.connection)
    theirs = ConnectionList.objects.create(owner=world.member, name="Family")
    ListEntry.objects.create(connection_list=theirs, person=world.connection)
    assert not can_see(world.connection, item(world, CHOSEN))
    assert can_see(world.connection, Item(world.member.pk, CHOSEN, frozenset({theirs.pk})))


def test_chosen_with_no_lists_reaches_nobody_but_the_owner(world):
    assert seen_by(world, Item(world.owner.pk, CHOSEN)) == {"owner"}


def test_one_relation_read_serves_many_items_and_many_owners(world, django_assert_num_queries):
    with django_assert_num_queries(3):
        found = services.relations(world.listed, [world.owner.pk, world.member.pk])
    assert found == {world.owner.pk: services.Relation(True, frozenset({world.family.pk}))}
    assert services.relation(world.listed, world.owner.pk) == found[world.owner.pk]
    with django_assert_num_queries(0):
        rel = found[world.owner.pk]
        assert all(can_see(world.listed, item(world, a), rel) for a in (CHOSEN, CONNECTIONS))
        assert services.relations(AnonymousUser(), [world.owner.pk]) == {}
        assert services.relations(world.owner, [world.owner.pk]) == {}


def test_check_keeps_lists_only_with_chosen_and_only_the_members_own(world):
    assert services.check(world.owner, CHOSEN, [str(world.family.pk)]) == (
        CHOSEN,
        [world.family.pk],
    )
    theirs = ConnectionList.objects.create(owner=world.member, name="Crew")
    for audience, lists in (
        (CHOSEN, []),
        (CHOSEN, [theirs.pk]),
        (CHOSEN, [world.family.pk, theirs.pk]),
        (CONNECTIONS, [world.family.pk]),
        ("everyone", []),
    ):
        with pytest.raises(ValueError):
            services.check(world.owner, audience, lists)
