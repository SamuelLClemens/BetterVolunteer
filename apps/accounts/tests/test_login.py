"""Log in tests: emailed code, `next` returns to the asking page, passkey button, log out, and the visitor and member shells."""

import pytest
from django.core import mail
from django.test import override_settings

LOGIN = "/en/login/"


def request_code(client, email, **extra):
    return client.post(LOGIN, {"email": email, **extra})


@pytest.mark.django_db
def test_login_page_offers_an_emailed_link_a_passkey_and_join(client):
    html = client.get(LOGIN).content.decode()
    assert 'name="email"' in html
    assert "Email me a sign-in link" in html
    assert 'id="passkey_login"' in html
    assert 'action="/en/accounts/2fa/webauthn/login/"' in html
    # Joining is by invitation while invite_only is on: the log-in page points to the waiting list, not open sign-up.
    assert 'href="/en/waitlist/?as=member"' in html and "Request an invitation" in html


@pytest.mark.django_db
def test_a_member_logs_in_with_a_code_and_lands_on_home(client, member, code_sent):
    response = request_code(client, member.email)
    assert response["Location"].endswith("/accounts/login/code/confirm/")
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/home/"
    assert client.get("/en/home/").status_code == 200


@pytest.mark.django_db
def test_next_returns_the_member_to_the_page_that_asked(client, member, code_sent):
    page = client.get(f"{LOGIN}?next=/en/opportunities/").content.decode()
    assert 'name="next" value="/en/opportunities/"' in page
    response = request_code(client, member.email, next="/en/opportunities/")
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/opportunities/"


@pytest.mark.django_db
def test_an_outside_address_in_next_is_ignored(client, member, code_sent):
    response = request_code(client, member.email, next="https://evil.example/steal")
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/home/"


@pytest.mark.django_db
def test_an_unknown_email_gets_no_code_and_no_hint(client):
    response = request_code(client, "nobody@example.com")
    assert response.status_code == 302  # same answer as for a real account
    # no code, and no "no such account" message either: the daily email quota is shared
    assert mail.outbox == []


@pytest.mark.django_db
def test_a_protected_page_sends_visitors_to_log_in_and_back(client):
    response = client.get("/en/home/")
    assert response["Location"] == "/en/login/?next=/en/home/"


@pytest.mark.django_db
def test_visitors_see_log_in_that_returns_them_to_this_page_and_ask_for_an_invitation(client):
    html = client.get("/en/opportunities/").content.decode()
    assert 'href="/en/login/?next=%2Fen%2Fopportunities%2F"' in html
    assert 'href="/en/waitlist/">Request an invitation</a>' in html  # sign-up is by invitation


@pytest.mark.django_db
@override_settings(INVITE_ONLY=False)
def test_once_sign_up_is_open_join_returns_visitors_to_this_page(client):
    html = client.get("/en/opportunities/").content.decode()
    assert (
        'href="/en/join/?next=%2Fen%2Fopportunities%2F"' in html
        and "Request an invitation" not in html
    )


@pytest.mark.django_db
@override_settings(INVITE_ONLY=False)
def test_the_join_button_on_the_login_page_carries_its_next(client):
    html = client.get(f"{LOGIN}?next=/en/opportunities/").content.decode()
    assert 'href="/en/join/?next=%2Fen%2Fopportunities%2F"' in html


@pytest.mark.django_db
def test_members_see_their_account_menu_and_no_join_button(client, member):
    client.force_login(member)
    html = client.get("/en/opportunities/").content.decode()
    assert 'class="account"' in html
    assert 'href="/en/settings/"' in html
    assert "Log out" in html
    assert 'class="btn btn-primary" href="/en/join/' not in html
    assert "/en/login/" not in html


@pytest.mark.django_db
def test_logging_out_needs_a_post_and_ends_the_session(client, member):
    client.force_login(member)
    assert client.get("/en/home/").status_code == 200
    response = client.post("/en/accounts/logout/")
    assert response["Location"] == "/en/"
    assert client.get("/en/home/").status_code == 302


@pytest.mark.django_db
def test_signed_in_slash_opens_the_start_page(client, member):
    assert client.get("/en/").status_code == 200  # visitors see the landing page
    client.force_login(member)
    assert client.get("/en/")["Location"] == "/en/home/"


@pytest.mark.django_db
def test_allauth_login_and_signup_addresses_lead_to_ours(client):
    assert (
        client.get("/en/accounts/login/?next=/en/home/")["Location"] == "/en/login/?next=/en/home/"
    )
    assert client.get("/en/accounts/signup/")["Location"] == "/en/join/"
