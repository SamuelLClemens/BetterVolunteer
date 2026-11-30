"""Checking a credential this site issued (PS1): the address opens a page that shows whether it is valid, and nothing else. Valid means the stored text still carries this country's signature, it has not expired or been withdrawn, the member's account is open, and the member still holds the achievement (checked again each time it is opened)."""

from dataclasses import dataclass

from django.utils import timezone

from . import issue, jws, keys
from .models import Credential

VALID, EXPIRED, REVOKED, INVALID = "valid", "expired", "revoked", "invalid"


@dataclass(frozen=True)
class Check:
    status: str
    credential: Credential


def find(token):
    """The credential at this address, or None."""
    if not isinstance(token, str) or not 8 <= len(token) <= 32:
        return None
    return Credential.objects.filter(token=token).select_related("owner").first()


def check(credential):
    """Where the credential stands now: valid, expired, revoked or invalid (the signature does not match, the account is closed, or the member no longer holds it)."""
    try:
        jws.verify(credential.jwt, keys.own_ring(credential.issuer_country))
    except (jws.BadToken, keys.NoKey):
        return Check(INVALID, credential)
    if credential.revoked_at is not None:
        return Check(REVOKED, credential)
    if credential.valid_until <= timezone.now():
        return Check(EXPIRED, credential)
    owner = credential.owner
    held = {(o.kind, o.code) for o in issue.offers(owner)}
    if not owner.is_active or (credential.kind, credential.code) not in held:
        return Check(INVALID, credential)
    return Check(VALID, credential)
