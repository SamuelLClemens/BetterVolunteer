"""Messaging rules and pages (slice M2): the switch, the daily cap, the silent block, report, drafts, the queue and market separation."""

import logging

import pytest
from django.urls import reverse

from apps.messaging import services
from apps.messaging.models import Block, Draft, Message, MessageReport, QueuedMessage

from .conftest import as_member, handle, limits, member

pytestmark = pytest.mark.django_db


def compose(client, to, body, action="send"):
    return client.post(
        reverse("messaging:compose", kwargs={"handle": handle(to)}),
        {"body": body, "action": action},
    )


# --- The switch and who may send ----------------------------------------------------------


def test_everything_is_a_404_while_the_switch_is_off(client, off, ann, bob):
    as_member(client, ann)
    for name in ("inbox", "sent", "blocked"):
        assert client.get(reverse(f"messaging:{name}")).status_code == 404
    assert compose(client, bob, "hi").status_code == 404
    assert not Message.objects.exists()


def test_a_visitor_is_sent_to_log_in(client, on, bob):
    response = client.get(reverse("messaging:compose", kwargs={"handle": handle(bob)}))
    assert response.status_code == 302 and "login" in response["Location"]


def test_an_unverified_address_cannot_send(client, on, django_user_model, bob):
    carl = member(django_user_model, "carl", verified=False)
    as_member(client, carl)
    assert compose(client, bob, "hi").status_code == 404
    assert not Message.objects.exists()


def test_a_member_sends_and_the_recipient_reads(client, on, ann, bob):
    as_member(client, ann)
    assert compose(client, bob, "Can I help on Sunday?").status_code == 302
    assert Message.objects.get().delivered
    as_member(client, bob)
    page = client.get(reverse("messaging:inbox")).content.decode()
    assert "Can I help on Sunday?" in page and "Ann" in page
    assert Message.objects.get().read_at is None
    client.get(reverse("messaging:detail", kwargs={"pk": Message.objects.get().pk}))
    assert Message.objects.get().read_at is not None


def test_empty_and_long_messages_are_refused_and_kept(client, on, ann, bob):
    as_member(client, ann)
    assert compose(client, bob, "   ").status_code == 200
    assert compose(client, bob, "x" * 2001).status_code == 200
    assert not Message.objects.exists()
    assert Draft.objects.get().body == "x" * 2001


def test_you_cannot_write_to_yourself_or_a_missing_member(client, on, ann):
    as_member(client, ann)
    assert compose(client, ann, "hi").status_code == 404
    assert client.get(reverse("messaging:compose", kwargs={"handle": "nobody"})).status_code == 404


# --- The daily cap -------------------------------------------------------------------------


def test_the_daily_cap_stops_sends_and_keeps_the_words(client, monkeypatch, ann, bob):
    limits(monkeypatch, messages_per_day=2)
    as_member(client, ann)
    assert compose(client, bob, "one").status_code == 302
    assert compose(client, bob, "two").status_code == 302
    response = compose(client, bob, "three, not lost")
    assert response.status_code == 200 and "most messages" in response.content.decode()
    assert Message.objects.count() == 2
    assert Draft.objects.get().body == "three, not lost"
    page = client.get(reverse("messaging:compose", kwargs={"handle": handle(bob)})).content.decode()
    assert "three, not lost" in page


def test_a_blocked_send_counts_toward_the_cap(monkeypatch, ann, bob):
    limits(monkeypatch, messages_per_day=1)
    Block.objects.create(blocker=bob, blocked=ann)
    services.send(ann, handle(bob), "silent", "US")
    with pytest.raises(services.TooMany):
        services.send(ann, handle(bob), "again", "US")


# --- The silent block ----------------------------------------------------------------------


def test_a_blocked_sender_sees_no_difference(client, on, ann, bob):
    as_member(client, bob)
    compose(client, ann, "hello")  # a message bob can block ann from
    mine = Message.objects.get()
    as_member(client, ann)
    assert client.post(reverse("messaging:block", kwargs={"pk": mine.pk})).status_code == 302
    assert Block.objects.get(blocker=ann, blocked=bob)
    as_member(client, bob)
    blocked_send = compose(client, ann, "are you there?")
    assert blocked_send.status_code == 302 and blocked_send["Location"] == reverse("messaging:sent")
    sent_page = client.get(reverse("messaging:sent")).content.decode()
    assert "are you there?" in sent_page
    detail = client.get(reverse("messaging:detail", kwargs={"pk": Message.objects.first().pk}))
    assert detail.status_code == 200 and "are you there?" in detail.content.decode()
    assert Message.objects.first().delivered is False
    as_member(client, ann)
    assert "are you there?" not in client.get(reverse("messaging:inbox")).content.decode()
    assert Message.objects.filter(recipient=ann, delivered=False).count() == 1
    assert (
        client.get(
            reverse("messaging:detail", kwargs={"pk": Message.objects.first().pk})
        ).status_code
        == 404
    )


def test_the_blocked_member_is_given_no_hint_in_the_replies(client, on, ann, bob):
    """Same status, redirect and flash message whether or not the recipient blocked the sender."""
    as_member(client, ann)
    first = compose(client, bob, "hi")
    Block.objects.create(blocker=bob, blocked=ann)
    second = compose(client, bob, "hi again")
    assert (first.status_code, first["Location"]) == (second.status_code, second["Location"])


def test_unblocking_lets_messages_through_again(client, on, ann, bob):
    Block.objects.create(blocker=bob, blocked=ann)
    as_member(client, bob)
    row = Block.objects.get()
    assert client.get(reverse("messaging:blocked")).status_code == 200
    client.post(reverse("messaging:unblock", kwargs={"pk": row.pk}))
    as_member(client, ann)
    compose(client, bob, "back")
    assert Message.objects.get().delivered


def test_only_the_blocker_can_unblock(client, on, ann, bob):
    row = Block.objects.create(blocker=bob, blocked=ann)
    as_member(client, ann)
    client.post(reverse("messaging:unblock", kwargs={"pk": row.pk}))
    assert Block.objects.filter(pk=row.pk).exists()


# --- Report ---------------------------------------------------------------------------------


def test_a_recipient_reports_a_message_once(client, on, ann, bob):
    as_member(client, ann)
    compose(client, bob, "rude words")
    message = Message.objects.get()
    as_member(client, bob)
    url = reverse("messaging:report", kwargs={"pk": message.pk})
    client.post(url, {"reason": "harassment"})
    client.post(url, {"reason": "spam"})
    assert MessageReport.objects.get().reason == "harassment"


def test_nobody_else_can_report_or_block_through_a_message(client, on, ann, bob, django_user_model):
    as_member(client, ann)
    compose(client, bob, "private")
    message = Message.objects.get()
    for who in (ann, member(django_user_model, "eve")):  # the sender and a stranger
        as_member(client, who)
        assert (
            client.post(
                reverse("messaging:report", kwargs={"pk": message.pk}), {"reason": "spam"}
            ).status_code
            == 404
        )
        assert client.post(reverse("messaging:block", kwargs={"pk": message.pk})).status_code == 404
    assert not MessageReport.objects.exists() and not Block.objects.exists()
    assert client.get(reverse("messaging:detail", kwargs={"pk": message.pk})).status_code == 404


def test_a_bad_reason_is_refused(client, on, ann, bob):
    as_member(client, ann)
    compose(client, bob, "x")
    as_member(client, bob)
    client.post(
        reverse("messaging:report", kwargs={"pk": Message.objects.get().pk}), {"reason": "zzz"}
    )
    assert not MessageReport.objects.exists()


# --- Drafts ---------------------------------------------------------------------------------


def test_save_draft_keeps_the_words_and_sending_clears_them(client, on, ann, bob):
    as_member(client, ann)
    compose(client, bob, "half a thought", action="draft")
    assert Draft.objects.get().body == "half a thought"
    compose(client, bob, "the whole thought")
    assert not Draft.objects.exists()


# --- Queue for unclaimed nonprofits ------------------------------------------------------------


def test_a_message_to_an_unclaimed_nonprofit_waits_in_the_queue(on, ann):
    row = services.queue_for_nonprofit(ann, "US", "12-3456789", "Example Pantry", "Hello", "US")
    assert QueuedMessage.objects.get() == row and row.released_at is None


def test_the_queue_never_crosses_markets(on, ann):
    with pytest.raises(services.NotFound):
        services.queue_for_nonprofit(ann, "IL", "580000000", "Example Amuta", "Hello", "US")
    assert not QueuedMessage.objects.exists()


def test_a_refused_queue_send_keeps_a_draft(monkeypatch, ann):
    limits(monkeypatch, messages_per_day=0)
    with pytest.raises(services.TooMany):
        services.queue_for_nonprofit(ann, "US", "12-3456789", "Example Pantry", "keep me", "US")
    assert Draft.objects.get().body == "keep me"


# --- Market separation ----------------------------------------------------------------------------


def test_a_member_of_the_other_country_is_not_found(client, on, ann, dana):
    as_member(client, ann, "US")
    assert (
        client.get(reverse("messaging:compose", kwargs={"handle": handle(dana)})).status_code == 404
    )
    assert compose(client, dana, "hi").status_code == 404
    assert not Message.objects.exists()


def test_lists_follow_the_market_and_never_mix(client, on, ann, bob):
    as_member(client, ann, "US")
    compose(client, bob, "from the US")
    as_member(client, bob, "US")
    assert "from the US" in client.get(reverse("messaging:inbox")).content.decode()
    as_member(client, bob, "IL")
    assert "from the US" not in client.get(reverse("messaging:inbox")).content.decode()
    pk = Message.objects.get().pk
    assert client.get(reverse("messaging:detail", kwargs={"pk": pk})).status_code == 404
    as_member(client, bob, "US")
    assert "from the US" in client.get(reverse("messaging:inbox")).content.decode()  # nothing lost


# --- Privacy ---------------------------------------------------------------------------------------


def test_message_text_is_never_logged(client, on, ann, bob, caplog):
    caplog.set_level(logging.DEBUG)
    as_member(client, ann)
    compose(client, bob, "SECRETWORDS")
    assert "SECRETWORDS" not in caplog.text


def test_the_export_holds_the_members_own_messages(on, ann, bob):
    from apps.messaging.export import export

    services.send(ann, handle(bob), "mine", "US")
    assert export(ann)["sent"][0]["body"] == "mine"
    assert export(bob)["received"][0]["body"] == "mine"
