"""Code page tests: Cancel forgets the half-finished sign-in, and a code page with nothing to finish never errors."""

import re

import pytest
from django.core import mail
from django.test import Client

from apps.accounts.tests.conftest import BORN

LOGIN, JOIN = "/en/login/", "/en/join/"
VERIFY = "/en/accounts/confirm-email/"
CANCEL = "/en/accounts/code/cancel/"
STASH, CODE_KEY = "account_login", "account_email_verification_code"


def join(client, email, **extra):
    return client.post(
        JOIN, {"email": email, "door": "member", "confirm_age": "on", **BORN, **extra}
    )


def request_login_code(client, email):
    return client.post(LOGIN, {"email": email})


def nothing_pending(client):
    return STASH not in client.session and CODE_KEY not in client.session


def shows_login(response):
    html = response.content.decode()
    return response.status_code == 200 and "<h1>Log in</h1>" in html and 'name="email"' in html


def shows_join(response):
    html = response.content.decode()
    return (
        response.status_code == 200
        and "<h1>Join Better Volunteer</h1>" in html
        and 'name="email"' in html
    )


@pytest.fixture(params=["existing", "new"])
def joiner(request, member, invited):
    """An address that already has an account, and a new invited one: Join must treat them alike."""
    return member.email if request.param == "existing" else invited


# --- Cancel ---------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_cancel_after_join_forgets_the_code_entry_and_both_pages_show_their_forms(client, joiner):
    join(client, joiner)
    assert CODE_KEY in client.session and STASH in client.session
    response = client.post(CANCEL)
    assert response["Location"] == LOGIN
    assert nothing_pending(client)
    assert shows_login(client.get(LOGIN))
    assert shows_join(client.get(JOIN))


@pytest.mark.django_db
def test_cancel_after_asking_for_a_login_code_does_the_same(client, member):
    request_login_code(client, member.email)
    assert STASH in client.session
    assert client.post(CANCEL)["Location"] == LOGIN
    assert nothing_pending(client)
    assert shows_login(client.get(LOGIN))
    assert shows_join(client.get(JOIN))


@pytest.mark.django_db
def test_the_code_page_cancel_button_posts_to_our_cancel_view(client, joiner):
    html = client.get(join(client, joiner)["Location"]).content.decode()
    assert 'id="cancel-code" method="post" action="/en/accounts/code/cancel/"' in html
    assert 'form="cancel-code"' in html
    assert "logout-from-stage" not in html


@pytest.mark.django_db
def test_the_login_code_page_cancel_button_posts_there_too(client, member):
    html = client.get(request_login_code(client, member.email)["Location"]).content.decode()
    assert 'action="/en/accounts/code/cancel/"' in html


@pytest.mark.django_db
def test_cancel_keeps_a_safe_next_and_drops_an_unsafe_one(client, invited):
    join(client, invited)
    assert client.post(CANCEL, {"next": "/en/opportunities/"})["Location"] == (
        "/en/login/?next=%2Fen%2Fopportunities%2F"
    )
    assert client.post(CANCEL, {"next": "https://evil.example/x"})["Location"] == LOGIN


@pytest.mark.django_db
def test_cancel_is_a_post(client, invited):
    join(client, invited)
    assert client.get(CANCEL).status_code == 405
    assert STASH in client.session  # a link or a prefetch cannot cancel


@pytest.mark.django_db
def test_cancel_without_anything_pending_just_opens_log_in(client):
    assert client.post(CANCEL)["Location"] == LOGIN


@pytest.mark.django_db
def test_the_browser_back_button_after_cancel_does_not_error(client, joiner):
    join(client, joiner)
    client.post(CANCEL)
    for method in (client.get, client.post):  # the old code page, shown again or sent again
        response = method(VERIFY)
        assert response["Location"] == LOGIN


# --- A code page with nothing to finish never errors ------------------------------------------------


@pytest.mark.django_db
def test_a_leftover_code_state_without_a_login_opens_log_in_not_an_error(client):
    client.get("/en/")
    session = client.session
    session[CODE_KEY] = {"at": 1e12, "failed_attempts": 0, "resend_count": 0, "change_count": 0}
    session[CODE_KEY].update(email="x@example.com", code="AAAA-BBBB")
    session.save()
    assert client.get(VERIFY)["Location"] == LOGIN
    assert nothing_pending(client)


@pytest.mark.django_db
def test_the_code_page_is_the_same_for_an_existing_and_a_new_address(member, invited):
    pages = []
    for email in (member.email, invited):
        client = Client()
        response = join(client, email)
        assert response["Location"] == VERIFY
        html = client.get(VERIFY).content.decode()
        html = re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", html)
        pages.append(html.replace(email, "ADDRESS"))
        assert len(mail.outbox) == len(pages)  # one email each way, and nothing else
    assert pages[0] == pages[1]
    assert "Enter Email Verification Code" in pages[0]
