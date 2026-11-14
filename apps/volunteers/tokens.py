"""The signed link of the one-tap "I cannot come" page (NP2): it names one person and one day and nobody else, and it stops working after five days."""

from django.core import signing

SALT = "np2.cannot-come"
MAX_AGE = 5 * 24 * 3600  # seconds


def make(user_id, event_id):
    return signing.dumps([user_id, event_id], salt=SALT, compress=True)


def read(token):
    """(user id, event id), or None for a link that was changed or has expired."""
    try:
        user_id, event_id = signing.loads(token, salt=SALT, max_age=MAX_AGE)
        return int(user_id), int(event_id)
    except (signing.BadSignature, ValueError, TypeError):
        return None
