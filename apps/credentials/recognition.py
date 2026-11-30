"""Recognising the other country's credentials (PS1): a member shows a credential signed by the other country; this site checks the signature against that country's public key in data/credentials.json (no network call), that it names this member (a salted hash of their email), that it has not expired and was not shown by another member, and keeps the facts. Enough valid recognised credentials make the visiting tier (a member of one country visiting the other). The claim of benefits by tier is a later slice."""

import hmac
import json
from dataclasses import dataclass

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from . import claims, config, issue, jws, keys
from .models import BADGE, LEVEL, Recognised

SKEW_SECONDS = 300
MAX_LEVEL = 20


class Refused(ValueError):
    """A credential this site will not recognise; the message is one safe sentence for the member."""


@dataclass(frozen=True)
class Visiting:
    unlocked: bool
    level: int  # the fruit level whose benefits the visiting tier stands for; 0 while locked
    held: int  # valid recognised credentials


def _emails(user):
    found = {user.email.strip().lower()}
    try:
        from allauth.account.models import EmailAddress  # noqa: PLC0415

        found |= {
            e.strip().lower()
            for e in EmailAddress.objects.filter(user=user, verified=True).values_list(
                "email", flat=True
            )
        }
    except ImportError:
        pass
    return found


def _issuer_country(text):
    """The other country whose address this text names as issuer, read before the signature is checked (only to choose which key to try)."""
    try:
        _header, payload, _sig = text.strip().split(".")

        named = json.loads(jws.b64d(payload)).get("iss")
    except (ValueError, TypeError, AttributeError):
        raise Refused(_("That is not a credential.")) from None
    for code, entry in config.settings().issuers.items():
        if entry.id == named:
            return code
    raise Refused(_("That credential is from an issuer this site does not know."))


def recognise(user, text):
    """Accept a credential of the other country for `user`: the Recognised row, or Refused."""
    settings = config.settings()
    if not settings.recognition_enabled or not issue.may_hold(user):
        raise Refused(_("Recognising a credential is not available."))
    mine = issue.country_of(user)
    country = _issuer_country(text)
    if country == mine:
        raise Refused(
            _("That credential is from your own country. Only the other country's count.")
        )
    try:
        payload = jws.verify(text, keys.trusted_ring(country))
        issuer = settings.issuers[country].id
        kind, code, name, hashed, salt = claims.achievement_of(payload, issuer)
        until, now = claims.expires(payload), timezone.now()
        jti = payload["jti"]
    except (jws.BadToken, ValueError, KeyError, TypeError, IndexError):
        raise Refused(_("That credential could not be checked.")) from None
    if payload.get("iss") != issuer or not str(jti).startswith(issuer + "/"):
        raise Refused(_("That credential could not be checked."))
    if until <= now or payload.get("nbf", 0) > now.timestamp() + SKEW_SECONDS:
        raise Refused(_("That credential has expired."))
    if kind not in (BADGE, LEVEL) or (
        kind == LEVEL and not (code.isdigit() and 1 <= int(code) <= MAX_LEVEL)
    ):
        raise Refused(_("That credential could not be checked."))
    if not any(hmac.compare_digest(claims.email_hash(e, salt), hashed) for e in _emails(user)):
        raise Refused(_("That credential was issued to someone else."))
    row, _made = Recognised.objects.get_or_create(
        jti=jti,
        defaults={
            "owner": user,
            "issuer_country": country,
            "kind": kind,
            "code": code[:60],
            "name": name[:120],
            "level": int(code) if kind == LEVEL else 0,
            "valid_until": until,
        },
    )
    if row.owner_id != user.pk:
        raise Refused(_("That credential is already used by another member."))
    return row


def visiting(user):
    """The visiting tier of this member: unlocked when recognition is on and enough credentials of the other country are valid today. Never for a member under 18 while the minors switch is off."""
    settings = config.settings()
    if not settings.recognition_enabled or not issue.may_hold(user):
        return Visiting(False, 0, 0)
    mine = issue.country_of(user)
    held = (
        Recognised.objects.filter(owner=user, valid_until__gt=timezone.now())
        .exclude(issuer_country=mine)
        .count()
    )
    ok = held >= settings.visiting_needed
    return Visiting(ok, settings.visiting_level if ok else 0, held)
