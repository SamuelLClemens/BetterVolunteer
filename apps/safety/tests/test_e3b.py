"""E3b acceptance: a posting limit stops new entries, reviews and delivered messages only while the switch is on; the line history is add-only; a member can block from a public profile; the staff queue counts every kind."""

from dataclasses import replace

import pytest
from django.urls import reverse

from apps.memories import config as memories_config
from apps.memories import services as journal
from apps.memories.services import JournalError
from apps.messaging import services as messaging
from apps.messaging.models import Block
from apps.messaging.tests.conftest import as_member, handle
from apps.safety import config, queue, restrictions
from apps.safety.models import RestrictionLine

pytestmark = pytest.mark.django_db


@pytest.fixture
def switch(monkeypatch):
    real = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(real, restrictions_enabled=True))


@pytest.fixture
def sam(django_user_model):
    return django_user_model.objects.create_user("sam@example.com", is_staff=True)


def test_the_switch_ships_off():
    assert config.settings().restrictions_enabled is False


def test_a_line_changes_nothing_while_the_switch_is_off(ann, sam):
    restrictions.set_limit(ann, True, "spam", sam)
    assert restrictions.is_set(ann) is True
    assert restrictions.is_limited(ann) is False


def test_a_limited_member_is_not_delivered_but_sees_no_difference(ann, bob, sam, on, switch):
    restrictions.set_limit(ann, True, "spam", sam)
    sent = messaging.send(ann, handle(bob), "hello", "US")
    assert sent.delivered is False
    assert messaging.inbox(bob, "US").count() == 0
    assert messaging.sent(ann, "US").count() == 1


def test_freeing_lets_new_messages_through(ann, bob, sam, on, switch):
    restrictions.set_limit(ann, True, "spam", sam)
    restrictions.set_limit(ann, False, "mistake", sam)
    assert messaging.send(ann, handle(bob), "hello", "US").delivered is True


def test_a_limited_member_cannot_write_a_journal_entry(ann, sam, switch, monkeypatch):
    monkeypatch.setattr(memories_config, "journal_enabled", lambda: True)
    restrictions.set_limit(ann, True, "spam", sam)
    with pytest.raises(JournalError) as error:
        journal.create(ann, "words")
    assert str(error.value) == restrictions.refusal()


def test_reasons_come_from_the_list_and_repeats_add_nothing(ann, sam):
    with pytest.raises(restrictions.RestrictionError):
        restrictions.set_limit(ann, True, "nonsense", sam)
    with pytest.raises(restrictions.RestrictionError):
        restrictions.set_limit(sam, True, "spam", sam)
    assert restrictions.set_limit(ann, True, "spam", sam) is not None
    assert restrictions.set_limit(ann, True, "spam", sam) is None
    assert RestrictionLine.objects.filter(member=ann).count() == 1


def test_a_member_blocks_from_a_public_profile(client, ann, bob, on):
    as_member(client, ann)
    response = client.post(reverse("messaging:block_profile", kwargs={"handle": handle(bob)}))
    assert response.status_code == 302
    assert Block.objects.filter(blocker=ann, blocked=bob).exists()
    sent = messaging.send(bob, handle(ann), "hi", "US")
    assert sent.delivered is False


def test_blocking_yourself_or_a_missing_handle_is_a_404(client, ann, on):
    as_member(client, ann)
    for name in (handle(ann), "nobody-here"):
        url = reverse("messaging:block_profile", kwargs={"handle": name})
        assert client.post(url).status_code == 404


def test_the_queue_counts_every_kind(ann, sam):
    restrictions.set_limit(ann, True, "spam", sam)
    counts = queue.open_counts()
    assert counts["members with a posting limit"] == 1
    assert len(counts) == 5
