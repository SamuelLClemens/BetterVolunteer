"""Login code tests: each code page posts to its own URL, and one correct code signs in a user who has no EmailAddress row."""

import re

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.db import IntegrityError

from apps.accounts.models import User
from apps.accounts.tests.conftest import BORN

LOGIN, JOIN = "/en/login/", "/en/join/"
VERIFY = "/en/accounts/confirm-email/"
LOGIN_CODE = "/en/accounts/login/code/confirm/"
CANCEL = "/en/accounts/code/cancel/"


def request_code(client, email, next_url=None):
    return client.post(LOGIN, {"email": email, **({"next": next_url} if next_url else {})})


def form_targets(response):
    """Every form action on the page, and the form id each outside button is tied to."""
    html = response.content.decode()
    actions = set(re.findall(r'<form[^>]*action="([^"]*)"', html))
    # The shell's country switch (L5a) is on every page and posts nowhere else.
    return actions - {"/market/"}, set(re.findall(r'form="([^"]*)"', html))


@pytest.fixture
def adminmade(db):
    """A user made the way the admin, a shell or get_or_create makes one: no allauth EmailAddress row."""
    user = User.objects.create_user("staff@example.com", display_name="Staff")
    assert not EmailAddress.objects.filter(user=user).exists()
    return user


# --- Each code page posts to its own URL -----------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("next_url", [None, "/en/"])
def test_the_login_code_page_posts_only_to_the_login_code_url_and_cancel(client, member, next_url):
    response = client.get(request_code(client, member.email, next_url)["Location"])
    assert response.status_code == 200
    actions, buttons = form_targets(response)
    assert actions == {LOGIN_CODE, CANCEL}
    assert buttons == {"cancel-code"}
    assert VERIFY not in response.content.decode()


@pytest.mark.django_db
def test_the_email_verification_page_posts_only_to_the_confirm_email_url_and_cancel(
    client, invited
):
    response = client.post(JOIN, {"email": invited, "door": "member", "confirm_age": "on", **BORN})
    page = client.get(response["Location"])
    assert form_targets(page)[0] == {VERIFY, CANCEL}
    assert LOGIN_CODE not in page.content.decode()


@pytest.mark.django_db
def test_a_member_with_a_verified_address_gets_one_code_and_no_second_page(
    client, member, code_sent
):
    response = request_code(client, member.email)
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/home/"
    assert len(mail.outbox) == 1


# --- One code is enough for a user with no EmailAddress row -----------------------------------------


@pytest.mark.django_db
def test_one_login_code_signs_in_a_user_with_no_email_address_row(client, adminmade, code_sent):
    response = request_code(client, adminmade.email, "/en/")
    assert response["Location"] == f"{LOGIN_CODE}?next=%2Fen%2F"
    response = client.post(response["Location"], {"code": code_sent(), "next": "/en/"})
    assert response["Location"] == "/en/"  # no second page: not /accounts/confirm-email/
    assert client.get("/en/home/").status_code == 200  # signed in
    assert len(mail.outbox) == 1  # and no second code was sent
    row = EmailAddress.objects.get(user=adminmade)
    assert (row.email, row.verified, row.primary) == (adminmade.email, True, True)


@pytest.mark.django_db
def test_the_address_may_be_typed_in_capitals(client, adminmade, code_sent):
    response = request_code(client, adminmade.email.upper())
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/home/"
    assert EmailAddress.objects.filter(user=adminmade, verified=True).count() == 1


@pytest.mark.django_db
def test_the_second_login_finds_the_address_verified_and_sends_one_code(
    client, adminmade, code_sent
):
    response = request_code(client, adminmade.email)
    client.post(response["Location"], {"code": code_sent()})
    client.post("/en/accounts/logout/")
    mail.outbox.clear()
    response = request_code(client, adminmade.email)
    assert client.post(response["Location"], {"code": code_sent()})["Location"] == "/en/home/"
    assert len(mail.outbox) == 1
    assert EmailAddress.objects.filter(user=adminmade).count() == 1


@pytest.mark.django_db
def test_an_existing_unverified_row_is_verified_by_the_code(client, adminmade, code_sent):
    EmailAddress.objects.create(user=adminmade, email=adminmade.email, verified=False, primary=True)
    response = request_code(client, adminmade.email)
    assert client.post(response["Location"], {"code": code_sent()})["Location"] == "/en/home/"
    assert EmailAddress.objects.get(user=adminmade).verified is True


@pytest.mark.django_db
def test_a_wrong_code_proves_nothing_and_adds_no_row(client, adminmade):
    response = request_code(client, adminmade.email)
    assert client.post(response["Location"], {"code": "ZZZZ-ZZZZ"}).status_code == 200
    assert not EmailAddress.objects.filter(user=adminmade).exists()
    assert client.get("/en/home/").status_code == 302  # not signed in


@pytest.mark.django_db
def test_an_unknown_address_gets_no_code_and_creates_nothing(client, adminmade):
    response = request_code(client, "nobody@example.com")
    assert response["Location"] == LOGIN_CODE  # the same answer as for a real address
    assert client.post(response["Location"], {"code": "ZZZZ-ZZZZ"}).status_code == 200
    assert EmailAddress.objects.count() == 0
    assert User.objects.count() == 1


@pytest.mark.django_db
def test_cancel_after_the_login_code_page_leaves_no_row_and_no_state(client, adminmade):
    request_code(client, adminmade.email)
    assert client.post(CANCEL)["Location"] == LOGIN
    assert not EmailAddress.objects.filter(user=adminmade).exists()
    assert "account_login" not in client.session


@pytest.mark.django_db
def test_another_account_holding_the_address_keeps_the_normal_second_step(
    client, adminmade, code_sent
):
    other = User.objects.create_user("other@example.com")
    EmailAddress.objects.create(user=other, email=adminmade.email, verified=True)
    response = request_code(client, adminmade.email)
    response = client.post(response["Location"], {"code": code_sent()})
    assert response.status_code == 302  # no crash from the clash, and no shortcut
    assert not EmailAddress.objects.filter(user=adminmade).exists()


@pytest.mark.django_db
def test_a_clash_while_adding_the_row_does_not_break_the_sign_in(
    client, adminmade, code_sent, monkeypatch
):
    def clash(*args, **kwargs):
        raise IntegrityError("duplicate")

    monkeypatch.setattr(EmailAddress.objects, "create", clash)
    response = request_code(client, adminmade.email)
    response = client.post(response["Location"], {"code": code_sent()})
    assert response.status_code == 302  # allauth carries on with its own step; no server error
