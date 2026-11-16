"""Messaging follow-ups (slice B): the buttons and the Inbox item, writing to a nonprofit, releasing the queue on approval, and the invitation email."""

import pytest
from django.urls import reverse

from apps.messaging import queue, services
from apps.messaging.models import Block, Draft, Message, QueuedMessage, SendDay

from .conftest import (
    IL_NUMBER,
    US_NUMBER,
    as_member,
    claim,
    handle,
    limits,
    member,
)

pytestmark = pytest.mark.django_db


def listed(number=US_NUMBER, country="US"):
    return reverse("orgs:listed", kwargs={"country": country, "number": number})


def write_url(number=US_NUMBER, country="US"):
    return reverse("messaging:compose_nonprofit", kwargs={"country": country, "number": number})


def say(client, text, number=US_NUMBER, country="US", action="send"):
    return client.post(write_url(number, country), {"body": text, "action": action})


# --- The buttons and the Inbox item ---------------------------------------------------------


def test_the_nonprofit_button_shows_only_while_on_and_in_the_visitors_market(
    client, off, monkeypatch, registry, ann
):
    as_member(client, ann)
    assert write_url() not in client.get(listed()).content.decode()  # switch off
    limits(monkeypatch)
    assert write_url() in client.get(listed()).content.decode()
    assert "Message this nonprofit" in client.get(listed()).content.decode()
    as_member(client, ann, market="IL")
    assert (
        write_url() not in client.get(listed()).content.decode()
    )  # a US entry in the Israel market


def test_the_nonprofit_button_is_on_a_claimed_nonprofits_page(client, on, registry, ann, bob):
    org = claim(bob)
    as_member(client, ann)
    page = client.get(org.get_absolute_url()).content.decode()
    assert (
        reverse("messaging:compose_org", kwargs={"org": org.slug}) in page and US_NUMBER not in page
    )
    waiting = claim(bob, number="990000002", approve=False)
    assert "Message this nonprofit" not in client.get(waiting.get_absolute_url()).content.decode()


def test_the_profile_link_shows_for_others_not_for_yourself(client, on, ann, bob):
    from apps.profiles import services as profiles  # noqa: PLC0415
    from apps.profiles.models import PUBLIC  # noqa: PLC0415

    profile = profiles.profile_for(bob)
    profile.visibility = PUBLIC
    profile.save()
    as_member(client, ann)
    page = client.get(reverse("profiles:detail", kwargs={"handle": handle(bob)}))
    assert reverse("messaging:compose", kwargs={"handle": handle(bob)}) in page.content.decode()
    as_member(client, bob)
    page = client.get(reverse("profiles:detail", kwargs={"handle": handle(bob)}))
    assert "Send a message" not in page.content.decode()


def test_the_inbox_item_and_its_unread_count(client, on, ann, bob):
    services.send(bob, handle(ann), "hello", "US")
    as_member(client, ann)
    html = client.get(reverse("events:list")).content.decode()
    inbox = f'href="{reverse("messaging:inbox")}">Inbox <span class="chip account-count">1</span>'
    assert reverse("messaging:inbox") in html
    assert (
        inbox in html
    )  # the Inbox item carries its unread count; the notice count is another item
    client.get(reverse("messaging:detail", kwargs={"pk": Message.objects.get().pk}))
    assert inbox not in client.get(reverse("events:list")).content.decode()


def test_no_inbox_item_while_off_or_for_an_unverified_address(
    client, off, monkeypatch, django_user_model, ann
):
    as_member(client, ann)
    assert reverse("messaging:inbox") not in client.get(reverse("events:list")).content.decode()
    limits(monkeypatch)
    carl = member(django_user_model, "carl", verified=False)
    as_member(client, carl)
    assert reverse("messaging:inbox") not in client.get(reverse("events:list")).content.decode()


# --- Writing to a nonprofit -----------------------------------------------------------------


def test_a_message_to_an_unclaimed_nonprofit_waits(client, on, registry, ann):
    as_member(client, ann)
    response = say(client, "Can I help on Saturdays?")
    assert response.status_code == 302 and response["Location"] == listed()
    row = QueuedMessage.objects.get()
    assert (row.country, row.identifier, row.sender) == ("US", US_NUMBER, ann)
    assert row.released_at is None and not Message.objects.exists()


def test_a_message_to_a_claimed_nonprofit_reaches_its_team_at_once(client, on, registry, ann, bob):
    org = claim(bob)
    as_member(client, ann)
    assert say(client, "Hello team").status_code == 302
    delivered = Message.objects.get()
    assert (delivered.recipient, delivered.sender, delivered.org_name) == (bob, ann, org.name)
    assert QueuedMessage.objects.get().released_at is not None
    as_member(client, bob)
    page = client.get(reverse("messaging:inbox")).content.decode()
    assert "Hello team" in page and f"to {org.name}" in page


def test_a_claimed_nonprofit_is_written_to_by_its_own_address(client, on, registry, ann, bob):
    org = claim(bob)
    url = reverse("messaging:compose_org", kwargs={"org": org.slug})
    as_member(client, ann)
    assert client.get(url).status_code == 200
    assert client.post(url, {"body": "Hi", "action": "send"})["Location"] == org.get_absolute_url()
    assert Message.objects.get().recipient == bob
    waiting = claim(bob, number="990000002", approve=False)
    assert (
        client.get(reverse("messaging:compose_org", kwargs={"org": waiting.slug})).status_code
        == 404
    )
    as_member(client, ann, market="IL")
    assert client.get(url).status_code == 404


def test_the_other_markets_register_and_the_public_lists_are_not_writable(
    client, on, registry, ann
):
    as_member(client, ann, market="US")
    assert client.get(write_url(IL_NUMBER, "IL")).status_code == 404
    assert say(client, "hi", IL_NUMBER, "IL").status_code == 404
    assert client.get(write_url("123456789")).status_code == 404  # not in the register
    assert not QueuedMessage.objects.exists()


def test_words_for_a_nonprofit_are_kept_when_refused_and_the_cap_counts(
    client, monkeypatch, registry, ann
):
    limits(monkeypatch, messages_per_day=1, max_length=10)
    as_member(client, ann)
    assert say(client, "x" * 11).status_code == 200  # too long: refused, kept
    assert Draft.objects.get(author=ann).body == "x" * 11
    assert say(client, "short").status_code == 302
    page = say(client, "again")  # the day's one send is used
    assert page.status_code == 200 and "most messages" in page.content.decode()
    assert Draft.objects.get(author=ann).body == "again"
    assert client.get(write_url()).content.decode().count("again") == 1  # the draft is on the form


def test_a_nonprofit_draft_is_saved_by_the_button(client, on, registry, ann):
    as_member(client, ann)
    say(client, "later", action="draft")
    assert Draft.objects.get(author=ann).target == services.org_target("US", US_NUMBER)
    assert not QueuedMessage.objects.exists()


# --- Releasing the queue --------------------------------------------------------------------


def test_the_queue_is_released_once_on_approval(on, registry, ann, bob):
    from apps.orgs import services as orgs  # noqa: PLC0415

    services.queue_for_nonprofit(ann, "US", US_NUMBER, "Example Food Bank Inc", "one", "US")
    services.queue_for_nonprofit(ann, "US", US_NUMBER, "Example Food Bank Inc", "two", "US")
    org = claim(bob, approve=False)
    assert not Message.objects.exists()  # waiting: nothing released
    orgs.review(org, "approved", bob)
    assert sorted(Message.objects.values_list("body", flat=True)) == ["one", "two"]
    orgs.review(org, "approved", bob)  # approved again: nothing twice
    queue.release(org)
    assert Message.objects.count() == 2
    assert not QueuedMessage.objects.filter(released_at__isnull=True).exists()


def test_a_team_member_who_blocked_the_sender_never_sees_the_release(
    client, on, registry, ann, bob, django_user_model
):
    carl = member(django_user_model, "carl")
    Block.objects.create(blocker=bob, blocked=ann)
    services.queue_for_nonprofit(ann, "US", US_NUMBER, "Example Food Bank Inc", "hello", "US")
    claim(bob)
    assert Message.objects.get().delivered is False
    as_member(client, bob)
    assert "hello" not in client.get(reverse("messaging:inbox")).content.decode()
    assert (
        Message.objects.filter(recipient=carl, delivered=True).count() == 0
    )  # carl is no team member


def test_a_blocked_sender_sees_the_same_after_writing_to_a_nonprofit(
    client, on, registry, ann, bob
):
    """The same replies, redirect and cap count whether or not the team member blocked them."""
    claim(bob)
    as_member(client, ann)
    plain = say(client, "first")
    used_plain = (
        services.SendDay.objects.get(user=ann).count if hasattr(services, "SendDay") else None
    )
    Block.objects.create(blocker=bob, blocked=ann)
    blocked = say(client, "second")
    assert (plain.status_code, plain["Location"]) == (blocked.status_code, blocked["Location"])
    assert SendDay.objects.get(user=ann).count == used_plain + 1
    assert [m.delivered for m in Message.objects.order_by("id")] == [True, False]
