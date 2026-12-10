"""Log in and Join always show their form: old, foreign or broken half-finished state never traps, expired and wrong codes end cleanly."""

import pytest
from django.core import mail

from apps.accounts.models import User
from apps.accounts.tests.conftest import BORN

LOGIN, JOIN = "/en/login/", "/en/join/"
VERIFY = "/en/accounts/confirm-email/"
LOGIN_CODE = "/en/accounts/login/code/confirm/"
STASH, CODE_KEY = "account_login", "account_email_verification_code"
EXPIRED = 601  # the code lives 600 seconds


def join(client, email, **extra):
    return client.post(
        JOIN, {"email": email, "door": "member", "confirm_age": "on", **BORN, **extra}
    )


def request_login_code(client, email):
    return client.post(LOGIN, {"email": email})


def age(client, seconds):
    """Make the half-finished sign-in older (a test client has no clock of its own)."""
    session = client.session
    if STASH in session:
        stages = session[STASH]["state"]["stages"]
        session[STASH]["initiated_at"] -= seconds
        if "at" in stages.get("login_by_code", {}).get("data", {}):
            stages["login_by_code"]["data"]["at"] -= seconds
    if CODE_KEY in session:
        session[CODE_KEY]["at"] -= seconds
    session.save()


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


def signed_in(client):
    return client.get("/en/home/").status_code == 200


@pytest.fixture(params=["existing", "new"])
def joiner(request, member, invited):
    """An address that already has an account, and a new invited one: Join must treat them alike."""
    return member.email if request.param == "existing" else invited


# --- Log in and Join never redirect to a code page ----------------------------------------------------


@pytest.mark.django_db
def test_signup_then_login_in_the_same_browser_shows_the_form_and_a_fresh_login_works(
    client, invited, member, code_sent
):
    join(client, invited)
    response = client.get(LOGIN)  # the join was left half way; this is the other door
    assert shows_login(response)
    assert "waiting for you" not in response.content.decode()
    assert nothing_pending(client)
    assert client.get(VERIFY)["Location"] == LOGIN
    response = request_login_code(client, member.email)
    assert response["Location"] == LOGIN_CODE
    assert client.post(response["Location"], {"code": code_sent()})["Location"] == "/en/home/"
    assert signed_in(client)


@pytest.mark.django_db
def test_login_then_join_in_the_same_browser_shows_the_form_and_a_fresh_join_works(
    client, invited, member, code_sent
):
    request_login_code(client, member.email)
    response = client.get(JOIN)
    assert shows_join(response)
    assert "waiting for you" not in response.content.decode()
    assert nothing_pending(client)
    assert client.get(LOGIN_CODE, follow=True).redirect_chain[-1][0] == LOGIN
    response = join(client, invited)
    assert response["Location"] == VERIFY
    assert client.post(VERIFY, {"code": code_sent()})["Location"] == "/en/home/first-day/"
    assert User.objects.get(email=invited).start == "member"


@pytest.mark.django_db
def test_sending_log_in_while_a_join_waits_starts_clean(client, invited, member, code_sent):
    join(client, invited)
    request_login_code(client, member.email)
    assert CODE_KEY not in client.session  # no emailed-code state of the old join is left behind
    assert client.get(VERIFY)["Location"] == LOGIN
    assert client.post(LOGIN_CODE, {"code": code_sent()})["Location"] == "/en/home/"


@pytest.mark.django_db
def test_a_young_entry_of_the_same_door_stays_with_a_note_and_can_be_finished(
    client, invited, code_sent
):
    join(client, invited)
    response = client.get(JOIN)
    html = response.content.decode()
    assert shows_join(response)
    assert f'<a href="{VERIFY}">Finish entering your code</a>' in html
    assert client.get(VERIFY).status_code == 200  # the link opens the code page
    assert client.post(VERIFY, {"code": code_sent()})["Location"] == "/en/home/first-day/"


@pytest.mark.django_db
def test_a_young_login_code_entry_stays_with_a_note_and_can_be_finished(client, member, code_sent):
    request_login_code(client, member.email)
    response = client.get(LOGIN)
    assert shows_login(response)
    assert f'<a href="{LOGIN_CODE}">Finish entering your code</a>' in response.content.decode()
    assert client.post(LOGIN_CODE, {"code": code_sent()})["Location"] == "/en/home/"


@pytest.mark.django_db
def test_the_note_is_the_same_for_an_existing_and_a_new_address(joiner, client):
    join(client, joiner)
    assert "Finish entering your code" in client.get(JOIN).content.decode()


@pytest.mark.django_db
def test_an_entry_older_than_the_grace_period_is_dropped_on_both_pages(client, joiner):
    join(client, joiner)
    age(client, 181)
    assert shows_join(client.get(JOIN))
    assert nothing_pending(client)
    join(client, joiner)
    age(client, 181)
    response = client.get(LOGIN)
    assert shows_login(response)
    assert "waiting for you" not in response.content.decode()
    assert nothing_pending(client)


@pytest.mark.django_db
def test_an_old_login_code_entry_is_dropped_too(client, member):
    request_login_code(client, member.email)
    age(client, 181)
    assert shows_login(client.get(LOGIN))
    assert nothing_pending(client)


@pytest.mark.django_db
def test_an_unreadable_pending_login_is_dropped(client):
    client.get("/en/")
    session = client.session
    session[STASH] = {"initiated_at": "yesterday"}
    session[CODE_KEY] = "garbage"
    session.save()
    assert shows_login(client.get(LOGIN))
    assert nothing_pending(client)


@pytest.mark.django_db
def test_signed_in_people_are_still_sent_on_from_log_in(client, member):
    client.force_login(member)
    assert client.get(LOGIN)["Location"] == "/en/home/"


# --- Expired and wrong codes -----------------------------------------------------------------------


@pytest.mark.django_db
def test_an_expired_join_code_ends_on_the_form_and_signs_nobody_in(client, joiner, code_sent):
    join(client, joiner)
    code = code_sent() if joiner == "ada@example.com" else "ZZZZ-ZZZZ"
    age(client, EXPIRED)
    response = client.post(VERIFY, {"code": code}, follow=True)
    assert response.redirect_chain[-1][0] == LOGIN
    assert shows_login(response)
    assert nothing_pending(client)
    assert not signed_in(client)
    assert shows_join(client.get(JOIN))


@pytest.mark.django_db
def test_an_expired_login_code_ends_on_the_form_and_signs_nobody_in(client, member, code_sent):
    request_login_code(client, member.email)
    code = code_sent()
    age(client, EXPIRED)
    response = client.post(LOGIN_CODE, {"code": code}, follow=True)
    assert shows_login(response)
    assert nothing_pending(client)
    assert not signed_in(client)


@pytest.mark.django_db
def test_a_wrong_join_code_stays_on_the_page_then_ends_on_the_form(client, joiner):
    join(client, joiner)
    for _ in range(2):
        response = client.post(VERIFY, {"code": "ZZZZ-ZZZZ"})
        assert response.status_code == 200
        assert "Enter Email Verification Code" in response.content.decode()
    response = client.post(VERIFY, {"code": "ZZZZ-ZZZZ"}, follow=True)  # the third wrong code
    assert shows_login(response)
    assert nothing_pending(client)
    assert not signed_in(client)
    assert shows_join(client.get(JOIN))


@pytest.mark.django_db
def test_a_wrong_login_code_stays_on_the_page_then_ends_on_the_form(client, member):
    request_login_code(client, member.email)
    for _ in range(2):
        assert client.post(LOGIN_CODE, {"code": "ZZZZ-ZZZZ"}).status_code == 200
    response = client.post(LOGIN_CODE, {"code": "ZZZZ-ZZZZ"}, follow=True)
    assert shows_login(response)
    assert nothing_pending(client)
    assert not signed_in(client)


@pytest.mark.django_db
def test_a_wrong_code_then_the_other_door_shows_its_form(client, member):
    request_login_code(client, member.email)
    client.post(LOGIN_CODE, {"code": "ZZZZ-ZZZZ"})
    assert shows_join(client.get(JOIN))
    assert nothing_pending(client)


# --- Guarantees that must hold as before -----------------------------------------------------------------


@pytest.mark.django_db
def test_an_uninvited_address_still_gets_no_code_and_no_pending_state(client):
    response = join(client, "stranger@example.com")
    assert response.status_code == 200
    assert mail.outbox == []
    assert nothing_pending(client)


@pytest.mark.django_db
def test_log_in_codes_are_still_rate_limited_per_address(client, member):
    statuses = [request_login_code(client, member.email) for _ in range(4)]
    assert [r.status_code for r in statuses] == [302, 302, 302, 200]
    assert "Too many failed login attempts" in statuses[3].content.decode()
    assert len(mail.outbox) == 3  # three codes an address and minute, no more


@pytest.mark.django_db
def test_join_is_still_rate_limited_per_address_of_the_visitor(client):
    statuses = [client.post(JOIN, {"email": "not-an-address"}).status_code for _ in range(21)]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429


@pytest.mark.django_db
def test_joining_with_a_passkey_still_reaches_the_passkey_step_after_the_code(
    client, invited, code_sent
):
    response = client.post(
        "/en/accounts/signup/passkey/",
        {"email": invited, "door": "member", "confirm_age": "on", **BORN},
    )
    assert response["Location"] == VERIFY
    response = client.post(VERIFY, {"code": code_sent()})
    assert response["Location"] == "/en/accounts/2fa/webauthn/signup/"
    assert client.get(response["Location"]).status_code == 200
