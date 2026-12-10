"""Emailed sign-in link tests: one tap signs an existing account in, once, before it expires, and reveals nothing about unknown addresses."""

import re
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.utils import timezone

from apps.accounts import links
from apps.accounts.models import SignInLink, User
from apps.accounts.tests.conftest import BORN

LOGIN, JOIN = "/en/login/", "/en/join/"


def link_in(message):
    match = re.search(r"https?://testserver(/en/accounts/link/[\w-]+/(?:\?\S+)?)", message.body)
    return match.group(1) if match else None


def ask(client, email, next_url=None):
    response = client.post(LOGIN, {"email": email, **({"next": next_url} if next_url else {})})
    assert response.status_code == 302
    return response


def signed_in(client):
    return "_auth_user_id" in client.session


@pytest.mark.django_db
def test_an_existing_user_gets_a_link_and_the_code_as_a_fallback(client, member, code_sent):
    ask(client, member.email)
    assert len(mail.outbox) == 1
    assert link_in(mail.outbox[0]), mail.outbox[0].body
    assert "Your sign-in link" in mail.outbox[0].subject
    assert code_sent()  # the code line is still there for someone who started on this computer


@pytest.mark.django_db
def test_the_link_page_asks_first_and_opening_it_spends_nothing(client, member):
    ask(client, member.email)
    path = link_in(mail.outbox[0])
    page = client.get(path)
    assert page.status_code == 200
    assert member.email in page.content.decode()
    assert "Sign me in" in page.content.decode()
    assert not signed_in(client)
    assert SignInLink.objects.get().used_at is None


@pytest.mark.django_db
def test_one_tap_signs_in_and_the_link_works_once(client, member):
    ask(client, member.email)
    path = link_in(mail.outbox[0])
    response = client.post(path.split("?")[0])
    assert response.status_code == 302
    assert response["Location"] == "/en/home/"
    assert signed_in(client)
    client.post("/en/accounts/logout/")
    assert not signed_in(client)
    again = client.post(path.split("?")[0])
    assert again.status_code == 410
    assert client.get(path).status_code == 410
    assert not signed_in(client)


@pytest.mark.django_db
def test_an_expired_or_made_up_link_is_refused(client, member):
    ask(client, member.email)
    path = link_in(mail.outbox[0]).split("?")[0]
    SignInLink.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert client.get(path).status_code == 410
    assert client.post(path).status_code == 410
    assert client.post("/en/accounts/link/not-a-real-token/").status_code == 410
    assert not signed_in(client)


@pytest.mark.django_db
def test_only_a_hash_of_the_token_is_stored(client, member):
    ask(client, member.email)
    token = link_in(mail.outbox[0]).split("/link/")[1].split("/")[0]
    row = SignInLink.objects.get()
    assert token not in (row.token_hash, row.email, str(row))
    assert len(row.token_hash) == 64
    assert row.expires_at - row.created_at <= links.LIFETIME


@pytest.mark.django_db
def test_an_address_with_no_account_looks_the_same_and_gets_no_link(client, db):
    response = ask(client, "nobody@example.com")
    assert response["Location"] == "/en/accounts/login/code/confirm/"
    assert not SignInLink.objects.exists()
    assert all("/accounts/link/" not in m.body for m in mail.outbox)


@pytest.mark.django_db
def test_join_with_an_existing_address_sends_a_way_in_not_a_missing_code(client, member):
    member_email = member.email
    from apps.accounts.models import Invitation

    Invitation.objects.create(email=member_email)
    response = client.post(
        JOIN, {"email": member_email, "door": "member", "confirm_age": "on", **BORN}
    )
    assert response.status_code == 302
    assert len(mail.outbox) == 1
    path = link_in(mail.outbox[0])
    assert path, mail.outbox[0].body
    assert "already exists" in mail.outbox[0].body
    assert client.post(path.split("?")[0]).status_code == 302
    assert signed_in(client)


@pytest.mark.django_db
def test_the_page_a_person_came_from_is_kept_and_a_foreign_address_is_not(client, member):
    ask(client, member.email, next_url="/en/calendar/")
    path = link_in(mail.outbox[0])
    assert "next=%2Fen%2Fcalendar%2F" in path
    response = client.post(path.split("?")[0], {"next": "/en/calendar/"})
    assert response["Location"] == "/en/calendar/"
    client.post("/en/accounts/logout/")
    mail.outbox.clear()
    ask(client, member.email, next_url="https://evil.example/steal")
    assert "next=" not in link_in(mail.outbox[0])
    response = client.post(link_in(mail.outbox[0]).split("?")[0], {"next": "https://evil.example/"})
    assert response["Location"] == "/en/home/"


@pytest.mark.django_db
def test_spending_one_link_closes_the_others_and_old_ones_are_capped(client, member):
    for _ in range(links.MAX_OPEN + 2):
        links.issue(member, member.email)
    assert SignInLink.objects.count() == links.MAX_OPEN
    token = links.issue(member, member.email)
    assert links.spend(token).user == member
    assert links.spend(token) is None
    assert not SignInLink.objects.filter(used_at__isnull=True).exists()


@pytest.mark.django_db
def test_an_inactive_account_gets_no_link(client, member):
    member.is_active = False
    member.save()
    ask(client, member.email)
    assert not SignInLink.objects.exists()
    assert all("/accounts/link/" not in m.body for m in mail.outbox)


@pytest.mark.django_db
def test_a_user_made_in_the_admin_is_verified_by_the_link(client):
    user = User.objects.create_user("staff@example.com", display_name="Staff")
    assert not EmailAddress.objects.filter(user=user).exists()
    ask(client, user.email)
    response = client.post(link_in(mail.outbox[0]).split("?")[0])
    assert response.status_code == 302
    assert response["Location"] != "/en/accounts/confirm-email/"
    assert signed_in(client)
    assert EmailAddress.objects.get(user=user).verified


@pytest.mark.django_db
def test_the_link_signs_in_a_browser_that_never_asked(client, member):
    """The usual case: asked on a computer, opened on a phone (a different cookie jar)."""
    from django.test import Client

    ask(client, member.email)
    phone = Client()
    response = phone.post(link_in(mail.outbox[0]).split("?")[0])
    assert response.status_code == 302
    assert signed_in(phone)


@pytest.mark.django_db
def test_the_button_works_with_csrf_checks_on(member):
    """The page sets the cookie and the form carries the token, also in a browser that never asked for the link."""
    from django.test import Client

    Client().post(LOGIN, {"email": member.email})
    path = link_in(mail.outbox[0]).split("?")[0]
    phone = Client(enforce_csrf_checks=True)
    assert phone.post(path).status_code == 403  # a post that never saw the page is refused
    page = phone.get(path)
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode()).group(1)
    assert phone.post(path, {"csrfmiddlewaretoken": token}).status_code == 302
    assert signed_in(phone)
