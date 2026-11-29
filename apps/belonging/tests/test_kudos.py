"""Kudos (SO2): one tap from the fixed list to a person met on the day. Both were there and opted in, nobody is blocked, both are adults or both minors, one kudos for a pair and a day, no free text, and the receiver sees the kind and never the giver. Every refusal that could tell something about a stranger says the same words."""

import pytest
from django.urls import reverse

from apps.belonging import config, kudos
from apps.belonging.models import Kudos
from apps.messaging.models import Block

from .conftest import code_of, findable, finish, minor

pytestmark = pytest.mark.django_db
NEUTRAL = "You cannot send kudos to this person for this day."


@pytest.fixture
def met(recaps_on, kudos_on, clock, day, volunteer, second_volunteer):
    """Vera and Walt both checked out of the day and both opted in to People you may have met."""
    for person in (volunteer, second_volunteer):
        finish(person, day)
    findable(volunteer, second_volunteer)
    return day


def give(client, giver, day, receiver, kind="teammate"):
    client.force_login(giver)
    address = reverse("belonging:kudos", kwargs={"event": day.pk, "code": code_of(receiver)})
    return client.post(address, {"kind": kind}, follow=True)


def words(response):
    return " ".join(str(message) for message in response.context["messages"])


def test_one_tap_sends_kudos_and_the_receiver_sees_the_kind_not_the_giver(
    client, met, volunteer, second_volunteer
):
    response = give(client, volunteer, met, second_volunteer)
    assert (
        "Kudos sent." in words(response)
        and "Kudos sent: Great teammate" in response.content.decode()
    )
    row = Kudos.objects.get()
    assert (row.giver, row.receiver, row.kind) == (volunteer, second_volunteer, "teammate")
    client.force_login(second_volunteer)
    own = client.get(reverse("belonging:recap", kwargs={"event": met.pk})).content.decode()
    assert "Kudos you received for this day" in own and "Great teammate" in own
    assert "Vera sent" not in own and "from Vera" not in own


def test_a_second_kudos_for_the_same_pair_and_day_is_refused(
    client, met, volunteer, second_volunteer
):
    give(client, volunteer, met, second_volunteer)
    again = give(client, volunteer, met, second_volunteer, kind="thanks")
    assert "You already sent kudos to this person for this day." in words(again)
    assert Kudos.objects.count() == 1


def test_only_the_fixed_list_is_accepted(client, met, volunteer, second_volunteer):
    for kind in ("", "free text", "<b>x</b>"):
        response = give(client, volunteer, met, second_volunteer, kind=kind)
        assert "Choose one kind of kudos from the list." in words(response)
    assert not Kudos.objects.exists()
    assert {slug for slug, _label in config.kudos_kinds()} >= {"teammate", "thanks"}


def test_the_page_offers_each_kind_as_a_button(client, met, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("belonging:recap", kwargs={"event": met.pk})).content.decode()
    assert "Send kudos" in page and page.count('name="kind"') == len(config.kudos_kinds())


@pytest.mark.parametrize("case", ["not found", "not opted in", "never met", "blocked", "blocker"])
def test_every_refusal_that_tells_about_a_stranger_says_the_same(
    client, met, volunteer, second_volunteer, third, case
):
    if case == "not found":
        client.force_login(volunteer)
        response = client.post(
            reverse("belonging:kudos", kwargs={"event": met.pk, "code": "nobody-here"}),
            {"kind": "teammate"},
            follow=True,
        )
    elif case == "not opted in":
        finish(third, met)  # was there, did not opt in: the code exists but the person is not shown
        response = give(client, volunteer, met, third)
    elif case == "never met":
        findable(third)  # opted in but did not work the day
        response = give(client, volunteer, met, third)
    elif case == "blocked":
        Block.objects.create(blocker=volunteer, blocked=second_volunteer)
        response = give(client, volunteer, met, second_volunteer)
    else:
        Block.objects.create(blocker=second_volunteer, blocked=volunteer)
        response = give(client, volunteer, met, second_volunteer)
    assert NEUTRAL in words(response)
    assert not Kudos.objects.exists()


def test_a_giver_without_a_recap_cannot_send_kudos(client, met, volunteer, second_volunteer):
    from apps.belonging.models import Recap  # noqa: PLC0415

    Recap.objects.filter(user=volunteer).delete()
    assert NEUTRAL in words(give(client, volunteer, met, second_volunteer))


def test_nothing_passes_between_an_adult_and_a_minor(
    client, met, volunteer, second_volunteer, monkeypatch
):
    minor(monkeypatch, second_volunteer)
    assert NEUTRAL in words(give(client, volunteer, met, second_volunteer))
    assert not Kudos.objects.exists()
    page = client.get(reverse("belonging:recap", kwargs={"event": met.pk})).content.decode()
    assert "Walt" not in page  # the other age class is not even listed


def test_kudos_off_is_a_404_and_sends_nothing(
    client, recaps_on, clock, day, volunteer, second_volunteer
):
    for person in (volunteer, second_volunteer):
        finish(person, day)
    findable(volunteer, second_volunteer)
    client.force_login(volunteer)
    address = reverse(
        "belonging:kudos", kwargs={"event": day.pk, "code": code_of(second_volunteer)}
    )
    assert client.post(address, {"kind": "teammate"}).status_code == 404
    assert not Kudos.objects.exists()


def test_received_counts_the_kinds_without_naming_anyone(
    met, volunteer, second_volunteer, third, fourth
):
    Kudos.objects.create(giver=volunteer, receiver=second_volunteer, event=met, kind="teammate")
    Kudos.objects.create(giver=third, receiver=second_volunteer, event=met, kind="teammate")
    Kudos.objects.create(
        giver=fourth, receiver=second_volunteer, event=met, kind="gone"
    )  # no longer listed
    assert kudos.received(second_volunteer, met) == ["Great teammate (2)"]
