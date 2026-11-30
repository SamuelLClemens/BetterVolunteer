"""The E3b seed (posting limit and block): Nora is limited by Sol, Sam blocked Maya, both held messages are kept but not delivered, a second run adds nothing, and the limit really stops Nora's new messages while the switch is on."""

from dataclasses import replace

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.messaging.models import Block, Message
from apps.safety import config, restrictions
from apps.safety.models import RestrictionLine
from apps.sandbox.people import BY_KEY

pytestmark = pytest.mark.django_db


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def test_the_seed_records_one_limit_one_block_and_two_held_messages(seeded):
    line = RestrictionLine.objects.get(member=person("new"))
    assert line.restricted and line.by == person("staff") and line.reason == "spam"
    assert Block.objects.filter(blocker=person("seasoned"), blocked=person("maya")).exists()
    held = Message.objects.filter(recipient=person("seasoned"), delivered=False)
    assert sorted(m.sender.email for m in held) == sorted(
        [person("new").email, person("maya").email]
    )


def test_a_second_run_adds_nothing(seeded):
    before = (RestrictionLine.objects.count(), Block.objects.count(), Message.objects.count())
    call_command("seed_sandbox", verbosity=0)
    assert before == (
        RestrictionLine.objects.count(),
        Block.objects.count(),
        Message.objects.count(),
    )


def test_the_limit_is_on_for_nora_only(seeded, monkeypatch):
    on = replace(config.settings(), restrictions_enabled=True)
    monkeypatch.setattr(config, "settings", lambda: on)
    assert restrictions.is_limited(person("new"))
    assert not restrictions.is_limited(person("seasoned"))
