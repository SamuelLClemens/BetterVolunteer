"""Connections (PV1): asked of someone you met on a verified day or whose profile you can open, accepted to count; a decline the asker never learns of; withdraw, remove and a silent block end it, and asking again waits; a daily limit; the export holds names, never an email."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts import services as accounts
from apps.audience import connections
from apps.audience.connections import RuleError
from apps.audience.models import ASKED, CONNECTED, DECLINED, ENDED, Connection, ListEntry
from apps.audience.services import relation
from apps.messaging.models import Block
from apps.profiles import services as profiles
from apps.social.tests.conftest import opt_in, past_day, worked


@pytest.fixture
def pair(world):
    """Mona may ask Iris: Iris's profile is public. They are not connected."""
    profiles.set_visibility(world.owner, "public")
    return world.member, world.owner


def state(a, b):
    return connections.between(a, b).state


def test_asking_needs_a_reason_to_know_the_person(world):
    with pytest.raises(RuleError):  # Iris's profile is Only me and they never met
        connections.ask(world.member, world.owner)
    assert connections.between(world.member, world.owner) is None
    profiles.set_visibility(world.owner, "public")
    assert connections.ask(world.member, world.owner).state == ASKED


def test_people_who_met_on_a_verified_day_may_ask(world, org):
    day = past_day(org)
    worked(world.member, day)
    worked(world.owner, day)
    opt_in(world.member, world.owner)
    assert connections.ask(world.member, world.owner).state == ASKED


def test_an_accepted_request_is_a_connection_both_ways(pair):
    mona, iris = pair
    connections.ask(mona, iris)
    assert connections.incoming(iris)[0].asker == mona
    assert [row.asked for row in connections.outgoing(mona)] == [iris]
    assert not relation(mona, iris.pk).connected  # a request is not a connection
    assert connections.accept(iris, mona)
    assert relation(mona, iris.pk).connected and relation(iris, mona.pk).connected
    assert mona in connections.connections_of(iris) and iris in connections.connections_of(mona)
    assert connections.incoming(iris) == [] and connections.outgoing(mona) == []


def test_asking_back_connects_at_once(pair, world):
    mona, iris = pair
    connections.ask(mona, iris)
    assert connections.ask(iris, mona).state == CONNECTED
    assert Connection.objects.count() == 3  # the world's two and this one


def test_a_decline_is_never_told_and_stops_a_second_request(pair):
    mona, iris = pair
    connections.ask(mona, iris)
    assert connections.decline(iris, mona)
    assert connections.incoming(iris) == []
    assert [row.asked for row in connections.outgoing(mona)] == [iris]  # still reads as asked
    assert connections.ask(mona, iris).state == DECLINED  # the same row, nothing new for Iris
    assert connections.incoming(iris) == [] and not relation(mona, iris.pk).connected
    assert not connections.accept(iris, mona)  # nothing waits to be accepted
    assert connections.ask(iris, mona).state == CONNECTED  # Iris changed her mind


def test_withdraw_ends_the_request_and_asking_again_waits(pair, numbers):
    mona, iris = pair
    numbers(ask_again_days=30)
    connections.ask(mona, iris)
    assert connections.withdraw(mona, iris) and state(mona, iris) == ENDED
    assert connections.incoming(iris) == [] and connections.outgoing(mona) == []
    with pytest.raises(RuleError):
        connections.ask(mona, iris)
    Connection.objects.update(changed_at=timezone.now() - timedelta(days=31))
    assert connections.ask(mona, iris).state == ASKED


def test_either_person_ends_a_connection_and_leaves_the_others_lists(world):
    iris, lisa = world.owner, world.listed
    assert ListEntry.objects.filter(person=lisa).exists()
    assert connections.remove(lisa, iris)
    assert state(iris, lisa) == ENDED and not relation(lisa, iris.pk).connected
    assert not ListEntry.objects.filter(person=lisa).exists()
    assert not connections.remove(iris, lisa)  # nothing left to end
    with pytest.raises(RuleError):
        connections.ask(iris, lisa)  # the wait after an ending


def test_a_silent_block_ends_the_connection_and_later_requests_go_nowhere(world, numbers):
    iris, lisa = world.owner, world.listed
    profiles.set_visibility(iris, "public")
    Block.objects.create(blocker=iris, blocked=lisa)
    assert state(iris, lisa) == ENDED and not ListEntry.objects.filter(person=lisa).exists()
    numbers(ask_again_days=0)
    assert connections.ask(lisa, iris).state == DECLINED  # Lisa sees "asked", Iris sees nothing
    assert connections.incoming(iris) == [] and len(connections.outgoing(lisa)) == 1
    with pytest.raises(RuleError):
        connections.ask(iris, lisa)  # Iris is told: she blocked Lisa herself
    assert lisa not in connections.connections_of(iris)


def test_a_block_left_beside_a_connection_still_hides_it_from_the_lists(world):
    Block.objects.bulk_create([Block(blocker=world.connection, blocked=world.owner)])
    assert world.connection not in connections.connections_of(world.owner)
    assert world.owner not in connections.connections_of(world.connection)


def test_a_daily_limit_on_requests(world, numbers):
    numbers(asks_per_day=1)
    profiles.set_visibility(world.owner, "public")
    profiles.set_visibility(world.connection, "public")
    connections.ask(world.member, world.owner)
    with pytest.raises(RuleError):
        connections.ask(world.member, world.connection)


def test_oneself_and_closed_accounts_are_refused(world, pair):
    mona, iris = pair
    with pytest.raises(RuleError):
        connections.ask(mona, mona)
    iris.is_active = False
    iris.save(update_fields=["is_active"])
    with pytest.raises(RuleError):
        connections.ask(mona, iris)
    assert iris not in connections.connections_of(world.connection)


def test_download_my_data_lists_names_and_never_an_email(world, pair):
    mona, iris = pair
    connections.ask(mona, iris)
    part = accounts.export_data(iris)["connections"]
    assert part["connections"] == ["Cody", "Lisa"]
    assert part["requests_received"] == ["Mona"] and part["requests_sent"] == []
    assert part["lists"] == [{"name": "Family", "people": ["Lisa"]}]
    assert "@" not in str(part)
    assert accounts.export_data(world.staff).get("connections") is None


def test_deleting_an_account_deletes_its_connections_and_lists(world):
    world.owner.delete()
    assert not Connection.objects.exists() and not ListEntry.objects.exists()
