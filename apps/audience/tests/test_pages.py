"""Connections pages (PV1b): signed in and the member's own; Ask by profile handle or by the code of People you may have met, with the same refusal for anyone the asker may not reach; Accept, Decline, Withdraw and Remove act only on the member's own side of a row; a decline is never told; a request shows the asker's name and makes one nameless notice a day; every other name follows the one rule."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.audience import connections
from apps.audience.models import ASKED, CONNECTED, DECLINED, ENDED, Connection
from apps.messaging.models import Block
from apps.notify.models import Notice
from apps.profiles import sections
from apps.profiles import services as profiles
from apps.social.tests.conftest import code_of, opt_in, past_day, worked

PAGES = ("audience:connections", "audience:lists")
POSTS = ("audience:accept", "audience:decline", "audience:withdraw", "audience:remove")
UNKNOWN = "You can ask people you volunteered beside, or whose profile you can open."


def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


def page(user):
    response = signed_in(user).get(reverse("audience:connections"))
    assert response.status_code == 200 and response["X-Robots-Tag"] == "noindex, nofollow"
    return response.content.decode()


def ask(user, **fields):
    response = signed_in(user).post(reverse("audience:ask"), fields, follow=True)
    return response.content.decode()


def notices(user):
    return Notice.objects.filter(user=user, kind="connection_asked").count()


@pytest.mark.parametrize("name", PAGES)
def test_a_visitor_is_sent_to_log_in(client, db, name):
    response = client.get(reverse(name))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


@pytest.mark.parametrize("name", POSTS)
def test_every_answer_needs_a_post_and_a_sign_in(client, world, name):
    row = Connection.objects.get(asker=world.owner, asked=world.connection)
    assert client.post(reverse(name, args=[row.pk])).status_code == 302
    assert signed_in(world.owner).get(reverse(name, args=[row.pk])).status_code == 405
    assert Connection.objects.get(pk=row.pk).state == CONNECTED


def test_the_page_lists_only_the_members_own_people(world):
    html = page(world.owner)
    assert "Cody" not in html and "Lisa" not in html  # names that are Only me read as below
    assert '<p class="conn-name">A Better Volunteer</p>' in html and "Family" in html
    assert (
        "Mona" not in html
        and "example.com" not in html
        and "<script" not in html.replace("<script src=", "")
    )


def test_a_connections_name_shows_where_the_name_reaches_the_member(world):
    sections.set_section(world.connection, sections.NAME, "connections")
    assert "Cody" in page(world.owner)
    sections.set_section(world.connection, sections.NAME, "only_me")
    assert "Cody" not in page(world.owner)


def test_people_who_met_and_opted_in_see_each_others_names(world, org):
    day = past_day(org)
    worked(world.owner, day)
    worked(world.connection, day)
    opt_in(world.owner, world.connection)
    assert "Cody" in page(
        world.owner
    )  # the owner's decision of 2026-11-24: the opt-in shares the name


def test_asking_by_handle_sends_a_request_and_one_nameless_notice_a_day(world):
    profiles.set_visibility(world.owner, "public")
    handle = profiles.profile_for(world.owner).handle
    assert "Your request was sent." in ask(world.member, handle=handle, next="/en/connections/")
    assert connections.between(world.member, world.owner).state == ASKED
    assert notices(world.owner) == 1
    notice = Notice.objects.get(user=world.owner, kind="connection_asked")
    assert "Mona" not in str(notice.facts)
    ask(world.member, handle=handle)  # asking again changes nothing
    assert notices(world.owner) == 1 and "Mona" in page(world.owner)  # asking shows the name


def test_an_unknown_handle_and_a_private_profile_read_the_same(world):
    private = profiles.profile_for(world.owner).handle  # Only me: Mona may not open it
    first, second = ask(world.member, handle="nosuchhandle"), ask(world.member, handle=private)
    assert UNKNOWN in first and UNKNOWN in second
    assert ask(world.member, code="nosuchcode").count(UNKNOWN) == 1
    assert connections.between(world.member, world.owner) is None and notices(world.owner) == 0


def test_a_closed_account_reads_like_an_unknown_handle(world):
    profiles.set_visibility(world.owner, "public")
    handle = profiles.profile_for(world.owner).handle
    world.owner.is_active = False
    world.owner.save(update_fields=["is_active"])
    assert UNKNOWN in ask(world.member, handle=handle)


def test_asking_someone_who_blocked_you_reads_as_sent_and_tells_them_nothing(world):
    profiles.set_visibility(world.owner, "public")
    Block.objects.create(blocker=world.owner, blocked=world.member)
    html = ask(world.member, handle=profiles.profile_for(world.owner).handle)
    assert "Your request was sent." in html
    assert connections.between(world.member, world.owner).state == DECLINED
    assert notices(world.owner) == 0 and "Mona" not in page(world.owner)


def test_people_met_are_asked_by_their_code(world, org):
    day = past_day(org)
    worked(world.owner, day)
    worked(world.member, day)
    opt_in(world.owner, world.member)
    assert "Your request was sent." in ask(world.member, code=code_of(world.owner))
    assert connections.between(world.member, world.owner).state == ASKED


def test_accept_and_decline_answer_only_a_request_made_to_the_member(world):
    Connection.objects.create(asker=world.member, asked=world.owner, state=ASKED)
    row = Connection.objects.get(asker=world.member)
    for name in ("audience:accept", "audience:decline"):  # neither the asker nor anyone else
        for other in (world.member, world.connection):
            assert signed_in(other).post(reverse(name, args=[row.pk])).status_code == 404
    signed_in(world.owner).post(reverse("audience:decline", args=[row.pk]))
    assert Connection.objects.get(pk=row.pk).state == DECLINED
    assert "Requests you sent" in page(world.member)  # the asker is never told
    assert signed_in(world.owner).post(reverse("audience:accept", args=[row.pk])).status_code == 404


def test_accepting_connects_the_two(world):
    Connection.objects.create(asker=world.member, asked=world.owner, state=ASKED)
    row = Connection.objects.get(asker=world.member)
    html = signed_in(world.owner).post(reverse("audience:accept", args=[row.pk]), follow=True)
    assert "You are now connected." in html.content.decode()
    assert Connection.objects.get(pk=row.pk).state == CONNECTED


def test_withdraw_is_the_askers_alone(world):
    Connection.objects.create(asker=world.member, asked=world.owner, state=DECLINED)
    row = Connection.objects.get(asker=world.member)
    assert (
        signed_in(world.owner).post(reverse("audience:withdraw", args=[row.pk])).status_code == 404
    )
    signed_in(world.member).post(reverse("audience:withdraw", args=[row.pk]))
    assert Connection.objects.get(pk=row.pk).state == ENDED


def test_remove_is_either_persons_and_nobody_elses(world):
    row = Connection.objects.get(asker=world.owner, asked=world.connection)
    for other in (world.member, world.listed, world.staff):
        assert signed_in(other).post(reverse("audience:remove", args=[row.pk])).status_code == 404
    assert Connection.objects.get(pk=row.pk).state == CONNECTED
    signed_in(world.connection).post(reverse("audience:remove", args=[row.pk]))
    assert Connection.objects.get(pk=row.pk).state == ENDED


def test_the_next_address_never_leaves_the_site(world):
    profiles.set_visibility(world.owner, "public")
    handle = profiles.profile_for(world.owner).handle
    response = signed_in(world.member).post(
        reverse("audience:ask"), {"handle": handle, "next": "https://evil.example.com/"}
    )
    assert response["Location"] == reverse("audience:connections")


def test_a_profile_page_offers_ask_to_connect_and_then_where_they_stand(world):
    profiles.set_visibility(world.owner, "public")
    address = reverse(
        "profiles:detail", kwargs={"handle": profiles.profile_for(world.owner).handle}
    )
    html = signed_in(world.member).get(address).content.decode()
    assert "Ask to connect" in html and "Asking shows your name to this member." in html
    ask(world.member, handle=profiles.profile_for(world.owner).handle)
    assert "Asked to connect" in signed_in(world.member).get(address).content.decode()
    assert "Connected" in signed_in(world.connection).get(address).content.decode()
    visitor = Client().get(address).content.decode()
    assert "Ask to connect" not in visitor
