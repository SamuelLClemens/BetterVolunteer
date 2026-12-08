"""The sandbox Reset page. Kept in a file of its own: this test is `transaction=True`, which cannot run while the other sandbox tests' shared seeded world is open (conftest.py, `_seeded_world`)."""

import pytest
from django.core.management import call_command

from apps.sandbox.models import SandboxEmail


@pytest.mark.django_db(transaction=True)
def test_reset_needs_the_word_and_rebuilds_the_world(sandbox, web):
    from django.contrib.auth import get_user_model

    call_command("seed_sandbox", verbosity=0)
    model = get_user_model()
    model.objects.filter(email="maya.park@example.com").delete()
    SandboxEmail.objects.create(sender="a", recipients="b", subject="old", body="x")
    web.post("/sandbox/reset/", {"confirm": "no"})
    assert not model.objects.filter(email="maya.park@example.com").exists()
    assert SandboxEmail.objects.exists()
    page = web.post("/sandbox/reset/", {"confirm": "Reset"}).content.decode()
    assert "rebuilt" in page
    assert model.objects.filter(email="maya.park@example.com").exists()
    assert not SandboxEmail.objects.exists()
