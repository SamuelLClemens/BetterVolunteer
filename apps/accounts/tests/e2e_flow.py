"""Shared steps of the sign-in end-to-end proof (BVA-10): the made-up member, the emailed code read from the test mail backend, and one function per rate limit that sends requests until the set count and returns each answer. The tests and scripts/e2e_signin.py both call these, so what the CI asserts is what the script prints."""

import re

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache

from apps.accounts.models import User

# The seed: one made-up member on a reserved test domain (RFC 6761). Nobody is real; no mail leaves the machine.
MEMBER_EMAIL = "e2e.member@example.test"
MEMBER_NAME = "E2E Member"
WAITLIST_EMAIL = "e2e.waiting@example.test"

LOGIN = "/en/login/"
LOGIN_CODE = "/en/accounts/login/code/confirm/"
PASSKEY_START = "/en/accounts/2fa/webauthn/login/"
HOME = "/en/home/"
CODE_LINE = re.compile(r"^([A-Z0-9]{4}-?[A-Z0-9]{4}|[A-Z0-9]{6})$", re.M)


def seed_member():
    """Create the seed member (idempotent) with a verified address."""
    user, _ = User.objects.get_or_create(email=MEMBER_EMAIL, defaults={"display_name": MEMBER_NAME})
    EmailAddress.objects.get_or_create(
        user=user, email=MEMBER_EMAIL, defaults={"verified": True, "primary": True}
    )
    return user


def reset():
    """Empty the rate-limit counters and the test outbox so each proof starts at zero."""
    cache.clear()
    mail.outbox.clear()


def latest_code():
    """The sign-in code in the newest message of the test mail backend."""
    assert mail.outbox, "no email was sent"
    found = CODE_LINE.search(mail.outbox[-1].body)
    assert found, "no code line in the email"
    return found.group(1)


def sign_in(client, email=MEMBER_EMAIL):
    """Request a code, read it from the test outbox and confirm it. Returns the redirect after the code."""
    asked = client.post(LOGIN, {"email": email})
    assert asked.status_code == 302, asked.status_code
    return client.post(asked["Location"], {"code": latest_code()})


def session_proof(client):
    """The signed-in member's page opens, the session names the seed member, and a POST to log out ends it."""
    page = client.get(HOME)
    signed_in = page.status_code == 200 and client.session.get("_auth_user_id") is not None
    client.post("/en/accounts/logout/")
    after = client.get(HOME)
    return signed_in, after.status_code


def refused(response):
    """A refusal is a 429, or allauth's own 'Too many' form error on a 200."""
    return response.status_code == 429 or b"Too many" in response.content


def code_per_address(client, tries=4):
    """Request codes for one address: [(status, refused)] per try. allauth allows 3 a minute for one address."""
    reset()
    out = []
    for _ in range(tries):
        response = client.post(LOGIN, {"email": MEMBER_EMAIL})
        out.append((response.status_code, refused(response)))
    return out, len(mail.outbox)


def code_per_visitor(client, tries=22):
    """Request codes for a new address each time from one visitor: [(status, refused)]. allauth allows 20 a minute."""
    reset()
    out = []
    for number in range(tries):
        response = client.post(LOGIN, {"email": f"e2e.nobody{number}@example.test"})
        out.append((response.status_code, refused(response)))
    return out


def wrong_codes(client, tries=12):
    """Guess the sign-in code: [(status, refused)] per wrong guess, then whether the right code still signs in."""
    reset()
    asked = client.post(LOGIN, {"email": MEMBER_EMAIL})
    right = latest_code()
    out = []
    for _ in range(tries):
        response = client.post(asked["Location"], {"code": "WRONG-00"})
        out.append((response.status_code, refused(response)))
    final = client.post(asked["Location"], {"code": right})
    return out, final.status_code == 302 and final["Location"] == HOME


def passkey_start(client, tries=40):
    """Ask for passkey login options (what the Log in button does before the browser prompt): the status of each try."""
    reset()
    return [
        client.get(PASSKEY_START, HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code
        for _ in range(tries)
    ]
