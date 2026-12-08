"""The conversation screen (CH3): both directions oldest to newest, a reply, the silent block, the market, escaping and the switch."""

import pytest
from django.urls import reverse

from apps.messaging import services
from apps.messaging.models import Block, Message

from .conftest import as_member, handle, limits, member

pytestmark = pytest.mark.django_db


def url(other):
    return reverse("messaging:conversation", kwargs={"handle": handle(other)})


def test_both_directions_show_oldest_first(client, on, ann, bob):
    services.send(ann, handle(bob), "first from ann", "US")
    services.send(bob, handle(ann), "second from bob", "US")
    services.send(ann, handle(bob), "third from ann", "US")
    as_member(client, ann)
    html = client.get(url(bob)).content.decode()
    assert (
        html.index("first from ann") < html.index("second from bob") < html.index("third from ann")
    )
    assert html.count("msg-mine") == 2 and html.count("msg-theirs") == 1


def test_a_reply_sends_and_redirects_back(client, on, ann, bob):
    as_member(client, ann)
    response = client.post(url(bob), {"body": "See you Sunday"})
    assert response.status_code == 302 and response["Location"] == url(bob)
    message = Message.objects.get()
    assert (message.sender, message.recipient, message.delivered) == (ann, bob, True)


def test_an_empty_reply_shows_the_refusal_and_sends_nothing(client, on, ann, bob):
    as_member(client, ann)
    response = client.post(url(bob), {"body": "  "})
    assert response.status_code == 200 and b"Write a message first." in response.content
    assert not Message.objects.exists()


def test_the_daily_cap_keeps_the_words_as_a_draft(client, monkeypatch, ann, bob):
    limits(monkeypatch, messages_per_day=1)
    as_member(client, ann)
    client.post(url(bob), {"body": "one"})
    response = client.post(url(bob), {"body": "two words kept"})
    assert response.status_code == 200 and b"two words kept" in response.content
    assert Message.objects.count() == 1
    assert b"two words kept" in client.get(url(bob)).content  # the draft fills the box


def test_reading_marks_their_messages_read(client, on, ann, bob):
    services.send(bob, handle(ann), "hello", "US")
    as_member(client, ann)
    client.get(url(bob))
    assert Message.objects.get().read_at is not None


def test_a_blocked_sender_s_words_never_show_to_the_blocker(client, on, ann, bob):
    Block.objects.create(blocker=ann, blocked=bob)
    services.send(bob, handle(ann), "you cannot see this", "US")
    as_member(client, ann)
    response = client.get(url(bob))
    assert b"you cannot see this" not in response.content
    assert b"You blocked this member" in response.content
    assert b"<textarea" not in response.content
    assert client.post(url(bob), {"body": "x"}).status_code == 404


def test_the_blocked_sender_sees_their_own_words_and_cannot_tell(client, on, ann, bob):
    Block.objects.create(blocker=ann, blocked=bob)
    as_member(client, bob)
    assert client.post(url(ann), {"body": "still here"}).status_code == 302
    html = client.get(url(ann)).content.decode()
    assert "still here" in html and "<textarea" in html
    assert not Message.objects.get().delivered


def test_a_stranger_s_thread_never_leaks(client, on, django_user_model, ann, bob):
    services.send(ann, handle(bob), "private between two", "US")
    carl = member(django_user_model, "carl")
    as_member(client, carl)
    assert "private between two" not in client.get(url(ann)).content.decode()
    assert "private between two" not in client.get(url(bob)).content.decode()


def test_the_other_market_and_unknown_handles_are_404(client, on, ann, dana):
    as_member(client, ann)
    assert client.get(url(dana)).status_code == 404
    assert (
        client.get(reverse("messaging:conversation", kwargs={"handle": "nobody"})).status_code
        == 404
    )
    assert client.get(url(ann)).status_code == 404  # yourself


def test_the_words_are_escaped(client, on, ann, bob):
    services.send(bob, handle(ann), "<script>alert(1)</script> & more", "US")
    as_member(client, ann)
    html = client.get(url(bob)).content.decode()
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; more" in html


def test_off_and_signed_out(client, off, ann, bob):
    as_member(client, ann)
    assert client.get(url(bob)).status_code == 404
    client.logout()
    assert client.get(url(bob)).status_code == 302


def test_the_message_page_links_to_the_conversation(client, on, ann, bob):
    message = services.send(bob, handle(ann), "hi", "US")
    as_member(client, ann)
    assert (
        url(bob)
        in client.get(reverse("messaging:detail", kwargs={"pk": message.pk})).content.decode()
    )


def test_the_thread_keeps_only_the_newest_hundred(client, on, ann, bob):
    for i in range(services.THREAD_LIMIT + 3):
        Message.objects.create(sender=bob, recipient=ann, market="US", body=f"m{i}")
    rows = services.thread(ann, bob, "US")
    assert len(rows) == services.THREAD_LIMIT and rows[-1].body == f"m{services.THREAD_LIMIT + 2}"
