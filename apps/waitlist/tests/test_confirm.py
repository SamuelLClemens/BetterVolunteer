"""Confirmation and removal tests: a GET only shows a button, the POST confirms, only a hash of the token is stored, and removal answers the same whether or not the address was listed."""

import hashlib
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.waitlist.models import Entry

from .conftest import confirm_path, shape, sign_up

REMOVE = "/en/waitlist/remove/"


@pytest.mark.django_db
def test_opening_the_link_only_shows_a_button_so_a_mail_scanner_confirms_nothing(client):
    sign_up(client)
    path = confirm_path()
    for _ in range(2):  # a scanner may open it more than once
        page = client.get(path)
        assert page.status_code == 200 and b'type="submit"' in page.content
        assert b"ada@example.com" in page.content
    assert Entry.objects.get().confirmed_at is None


@pytest.mark.django_db
def test_the_button_confirms_once_and_the_page_then_says_so(client):
    sign_up(client)
    path = confirm_path()
    first = client.post(path)
    assert first.status_code == 302 and first["Location"] == path
    stamp = Entry.objects.get().confirmed_at
    assert stamp and client.post(path).status_code == 302
    assert Entry.objects.get().confirmed_at == stamp  # a second tap changes nothing
    page = client.get(path).content.decode()
    main = page.split("<main", 1)[1].split("</main>", 1)[
        0
    ]  # the shell's country switch has buttons
    assert "You are on the list" in page and 'type="submit"' not in main


@pytest.mark.django_db
def test_only_a_hash_of_the_token_is_stored(client):
    sign_up(client)
    token = confirm_path().rstrip("/").rsplit("/", 1)[1]
    entry = Entry.objects.get()
    assert (
        entry.token_hash == hashlib.sha256(token.encode()).hexdigest()
        and token not in entry.token_hash
    )
    assert token not in repr(list(Entry.objects.values()))


@pytest.mark.django_db
def test_an_unknown_or_expired_link_is_one_page(client):
    sign_up(client)
    path = confirm_path()
    unknown = client.get("/en/waitlist/confirm/not-a-token/")
    Entry.objects.update(created_at=timezone.now() - timedelta(days=31))
    expired = client.get(path)
    assert unknown.status_code == expired.status_code == 410
    assert shape(unknown) == shape(expired)
    assert client.post(path).status_code == 410 and Entry.objects.get().confirmed_at is None


@pytest.mark.django_db
def test_removal_deletes_at_once_and_answers_the_same_either_way(client):
    sign_up(client)
    listed = client.post(REMOVE, {"email": "ADA@example.com"})
    unlisted = client.post(REMOVE, {"email": "nobody@example.com"})
    assert not Entry.objects.exists()
    assert (listed.status_code, listed["Location"]) == (unlisted.status_code, unlisted["Location"])
    assert shape(client.get(listed["Location"])) == shape(client.get(unlisted["Location"]))


@pytest.mark.django_db
def test_a_removed_address_can_join_again_and_gets_a_new_link(client):
    sign_up(client)
    old = confirm_path()
    client.post(REMOVE, {"email": "ada@example.com"})
    sign_up(client)
    assert len(mail.outbox) == 2 and confirm_path() != old
    assert client.get(old).status_code == 410


@pytest.mark.django_db
def test_removal_with_a_bad_address_shows_an_error_and_touches_nothing(client):
    sign_up(client)
    response = client.post(REMOVE, {"email": "nope"})
    assert response.status_code == 200 and b"errorlist" in response.content
    assert Entry.objects.count() == 1


@pytest.mark.django_db
def test_removal_touches_only_the_waiting_list(client, member, invited):
    from apps.accounts.models import Invitation, User

    sign_up(client, invited)
    client.post(REMOVE, {"email": invited})
    assert (
        Invitation.objects.filter(email=invited).exists()
        and User.objects.filter(pk=member.pk).exists()
    )
