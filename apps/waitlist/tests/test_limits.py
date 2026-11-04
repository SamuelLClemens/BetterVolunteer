"""Rate limit and honeypot tests, through Django's cache API: one browser, one address and a tripped honeypot are slowed down, the slowed answer is the same for a listed and an unlisted address, and the cache never holds an address or an IP in the clear."""

import pytest
from django.conf import settings
from django.core.cache import cache
from django.db import connection

from apps.waitlist import config, throttle
from apps.waitlist.models import Entry

from .conftest import FORM, JOIN, shape, sign_up

REMOVE = "/en/waitlist/remove/"


def stored_keys():
    """Every key the cache holds, read from the backend: the in-memory map or the cache table."""
    if hasattr(cache, "_cache"):
        return list(cache._cache)
    table = connection.ops.quote_name(settings.CACHES["default"]["LOCATION"])
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT cache_key FROM {table}")  # noqa: S608  (our own setting, quoted by the backend)
        return [row[0] for row in cursor.fetchall()]


@pytest.mark.django_db
def test_one_browser_is_stopped_after_its_tries_and_nothing_more_is_kept(client):
    limit = config.settings().client_tries
    for number in range(limit):
        assert sign_up(client, f"p{number}@example.com").status_code == 302
    blocked = sign_up(client, "one-more@example.com")
    assert blocked.status_code == 429 and b"Too many tries" in blocked.content
    assert not Entry.objects.filter(email="one-more@example.com").exists()
    assert (
        client.post(REMOVE, {"email": "p1@example.com"}).status_code == 302
    )  # removal has its own count


@pytest.mark.django_db
def test_another_browser_is_not_slowed_by_the_first(client):
    for number in range(config.settings().client_tries + 1):
        sign_up(client, f"p{number}@example.com")
    other = client.post(JOIN, {**FORM, "email": "fresh@example.com"}, REMOTE_ADDR="198.51.100.7")
    assert other.status_code == 302


@pytest.mark.django_db
def test_one_address_is_stopped_after_its_tries_and_listed_or_not_looks_alike(client):
    tries = config.settings().address_tries
    sign_up(client, "listed@example.com")
    blocked = {}
    for email in ("listed@example.com", "unlisted@example.com"):
        cache.clear()
        assert all(sign_up(client, email).status_code == 302 for _ in range(tries))
        blocked[email] = sign_up(client, email)
    assert {r.status_code for r in blocked.values()} == {429}
    assert shape(blocked["listed@example.com"]) == shape(blocked["unlisted@example.com"])


@pytest.mark.django_db
def test_a_tripped_honeypot_counts_against_its_browser(client):
    trips = config.settings().client_tries // config.settings().honeypot_weight
    for _ in range(trips):
        assert client.post(JOIN, {**FORM, "wl_extra": "x"}).status_code == 302
    assert sign_up(client, "real@example.com").status_code == 429


def test_the_window_ends(monkeypatch):
    moment = [1_000_000.0]
    monkeypatch.setattr(
        throttle, "_now", lambda: moment[0]
    )  # not time.time: the cache table dates its rows with that
    assert all(throttle.hit("t", "x", 2, 60) for _ in range(2))
    assert not throttle.hit("t", "x", 2, 60)
    moment[0] += 61
    assert throttle.hit("t", "x", 2, 60)


@pytest.mark.django_db
def test_the_cache_holds_neither_an_address_nor_an_ip_in_the_clear(client):
    client.post(JOIN, {**FORM, "email": "secret.person@example.com"}, REMOTE_ADDR="203.0.113.77")
    keys = " ".join(stored_keys())
    assert "waitlist:" in keys
    assert "secret.person" not in keys and "203.0.113.77" not in keys
