"""Private sign-in links for friends who help test: a signed token of the person's key (no table; it works until the secret key changes)."""

from django.core import signing

SALT = "sandbox-sign-in"


def token(key):
    return signing.dumps(key, salt=SALT)


def person_key(value):
    """The person key inside a token, or None when it was not made here."""
    try:
        return signing.loads(value, salt=SALT)
    except signing.BadSignature:
        return None
