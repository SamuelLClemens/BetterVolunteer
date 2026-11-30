"""The webhook signature of the provider (slice ID1): one function, so a change of the provider's scheme touches only this file. The scheme here is HMAC-SHA256 over "<timestamp>.<raw body>" in the headers X-Timestamp and X-Signature; Didit's own header names and canonical form are CONFIRMED IN ITS SANDBOX BEFORE ANY SWITCH-ON (legal item 510, apps/identity/NOTES.md)."""

import hashlib
import hmac
import time


def sign(secret, timestamp, body):
    """The hex signature of a body sent at `timestamp` (also used by the tests and the sandbox to make a valid call)."""
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


def verify(secret, headers, body, tolerance, now=None):
    """True only for a body signed with `secret` and sent within `tolerance` seconds; false for anything else, including an empty secret."""
    if not secret:
        return False
    stamp, given = headers.get("X-Timestamp", ""), headers.get("X-Signature", "")
    try:
        sent = int(stamp)
    except ValueError:
        return False
    if abs((time.time() if now is None else now) - sent) > tolerance:
        return False
    return hmac.compare_digest(sign(secret, stamp, body), given)
