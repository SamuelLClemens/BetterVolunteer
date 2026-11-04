"""Admin sign-in tests: the admin has no password form of its own; staff arrive through the site's sign-in (link, passkey, authenticator app) and anyone else is sent away or refused."""

import secrets
from urllib.parse import parse_qs, urlsplit

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.core import mail

from apps.accounts.models import User
from apps.accounts.tests.test_second_factor import AUTHENTICATE, totp_code
from apps.accounts.tests.test_sign_in_link import ask, link_in, signed_in

ADMIN, ADMIN_LOGIN, LOGIN = "/en/admin/", "/en/admin/login/", "/en/login/"


def made_staff(email="staff@example.com", **extra):
    user = User.objects.create_user(email, display_name="Staff", is_staff=True, **extra)
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user


@pytest.fixture
def staff(db):
    return made_staff()


def goes_to_log_in(response, next_url):
    assert response.status_code == 302
    target = urlsplit(response["Location"])
    assert target.path == LOGIN
    assert parse_qs(target.query) == {"next": [next_url]}


@pytest.mark.django_db
def test_a_visitor_at_the_admin_login_is_sent_to_the_sites_log_in(client):
    goes_to_log_in(client.get(ADMIN_LOGIN), ADMIN_LOGIN)


@pytest.mark.django_db
def test_a_visitor_at_the_admin_ends_on_the_sites_log_in_with_the_way_back(client):
    page = client.get(ADMIN, follow=True)
    assert page.status_code == 200
    assert urlsplit(page.redirect_chain[-1][0]).path == LOGIN
    assert parse_qs(urlsplit(page.redirect_chain[-1][0]).query) == {"next": [ADMIN]}
    assert 'name="email"' in page.content.decode()  # the emailed-link form, not a password form
    assert 'name="password"' not in page.content.decode()


@pytest.mark.django_db
def test_the_admin_takes_no_password_even_the_right_one(client):
    password = secrets.token_urlsafe(16)
    user = made_staff("boss@example.com", password=password)
    response = client.post(
        ADMIN_LOGIN, {"username": user.email, "password": password, "next": ADMIN}
    )
    goes_to_log_in(response, ADMIN)  # the way back the form asked for, nothing else happens
    assert not signed_in(client)
    assert client.get(ADMIN).status_code == 302  # still no way in


@pytest.mark.django_db
def test_a_signed_in_member_who_is_not_staff_is_refused(client, member):
    client.force_login(member)
    assert client.get(ADMIN_LOGIN).status_code == 403
    assert client.get(ADMIN, follow=True).status_code == 403


@pytest.mark.django_db
def test_staff_who_are_signed_in_reach_the_admin(client, staff):
    client.force_login(staff)
    response = client.get(ADMIN_LOGIN)
    assert response.status_code == 302
    assert response["Location"] == ADMIN
    page = client.get(ADMIN)
    assert page.status_code == 200
    assert "Site administration" in page.content.decode()


@pytest.mark.django_db
def test_a_staff_member_with_the_app_needs_its_code_before_the_admin_opens(client, staff):
    secret = generate_totp_secret()
    TOTP.activate(staff, secret)
    RecoveryCodes.activate(staff)
    assert client.get(ADMIN).status_code == 302
    ask(client, staff.email)
    response = client.post(link_in(mail.outbox[-1]).split("?")[0])
    assert response["Location"] == AUTHENTICATE  # the link alone is not enough
    assert client.get(ADMIN).status_code == 302
    assert not signed_in(client)
    client.post(AUTHENTICATE, {"code": totp_code(secret)})
    assert signed_in(client)
    assert client.get(ADMIN).status_code == 200


@pytest.mark.django_db
def test_a_staff_member_without_the_app_signs_in_with_the_link_and_reaches_the_admin(client, staff):
    ask(client, staff.email)
    client.post(link_in(mail.outbox[-1]).split("?")[0])
    assert signed_in(client)
    assert client.get(ADMIN).status_code == 200
