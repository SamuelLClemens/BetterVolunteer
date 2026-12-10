"""Waiting-list limits, end to end with made-up addresses on a reserved test domain (BVA-10): sends requests until the set count and shows the next answer is 429. Runs on PostgreSQL in CI. Counts are recorded in docs/OPS.md."""

import pytest

from apps.accounts.tests.e2e_flow import WAITLIST_EMAIL
from apps.waitlist import config
from apps.waitlist.models import Entry

from .conftest import sign_up


@pytest.mark.django_db
def test_one_browser_gets_429_after_its_set_count(client):
    tries = config.settings().client_tries
    assert [sign_up(client, f"e2e.w{n}@example.test").status_code for n in range(tries)] == [
        302
    ] * tries
    blocked = sign_up(client, WAITLIST_EMAIL)
    assert blocked.status_code == 429
    assert not Entry.objects.filter(email=WAITLIST_EMAIL).exists()


@pytest.mark.django_db
def test_one_address_gets_429_after_its_set_count(client):
    tries = config.settings().address_tries
    assert [sign_up(client, WAITLIST_EMAIL).status_code for _ in range(tries)] == [302] * tries
    assert sign_up(client, WAITLIST_EMAIL).status_code == 429
