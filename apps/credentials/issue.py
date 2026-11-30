"""What a member can hold as a credential and how it is issued (PS1): the level reached and each badge tier earned (read from apps.profiles, which reads verified hours), signed by the member's own country with the key of the environment. Nobody under 18 gets one while minors_enabled is off."""

import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.core import markets
from apps.profiles import services as profiles
from apps.quests import minors

from . import claims, config, jws, keys
from .models import BADGE, LEVEL, Credential

SALT_BYTES = 12


@dataclass(frozen=True)
class Offer:
    kind: str
    code: str
    name: str  # English, as signed
    description: str
    label: str = ""  # the same name in the reader's language, for the member's own page


def country_of(user):
    """The country that issues for this member: their market, else this deploy's."""
    code = (getattr(user, "country", "") or "").upper()
    return code if code in config.COUNTRIES else markets.default_market()


def may_hold(user):
    """True while issuing is on and, for a member under 18, the minors switch too."""
    settings = config.settings()
    return settings.issue_enabled and (settings.minors_enabled or not minors.is_minor(user))


def offers(user):
    """The credentials this member could hold now: the level reached (from level 1) and each badge at its highest tier."""
    view = profiles.build(profiles.profile_for(user))
    found = []
    level = view.standing.level
    if level.number >= 1:
        found.append(
            Offer(
                LEVEL,
                str(level.number),
                f"{level.fruit} level Better Volunteer",
                f"Reached level {level.number} ({level.fruit}) of Better Volunteer through verified volunteer hours.",
                level.display_name,
            )
        )
    for item in view.earned:
        found.append(
            Offer(
                BADGE,
                f"{item.badge.slug}:{item.tier.name.lower()}",
                f"{item.badge.name}, {item.tier.name}",
                f"Earned the {item.badge.name} badge at {item.tier.name} tier through verified volunteer hours.",
                f"{item.badge.label}, {item.tier.label}",
            )
        )
    return found


def issue(user, kind, code):
    """Issue (or re-issue, with the same address) one credential the member holds the right to. ValueError: not allowed or not earned; keys.NoKey: this country has no signing key."""
    if not may_hold(user):
        raise ValueError("credentials are not available to this member")
    offer = next((o for o in offers(user) if (o.kind, o.code) == (kind, code)), None)
    if offer is None:
        raise ValueError("not an achievement this member has earned")
    country = country_of(user)
    key = keys.private_key(country)
    now = timezone.now()
    until = now + timedelta(days=config.settings().valid_days)
    row = Credential.objects.filter(owner=user, kind=kind, code=code).first() or Credential(
        owner=user, kind=kind, code=code
    )
    salt = jws.b64e(secrets.token_bytes(SALT_BYTES))
    issuer = keys.issuer_id(country)
    address = issuer + reverse("credentials_check", kwargs={"token": row.token})
    payload = claims.build(
        issuer=issuer,
        issuer_name=f"Better Volunteer ({country})",
        address=address,
        kind=kind,
        code=code,
        name=offer.name,
        description=offer.description,
        email=user.email,
        salt=salt,
        issued_at=now,
        valid_until=until,
    )
    row.name, row.issuer_country, row.issued_at, row.valid_until = offer.name, country, now, until
    row.revoked_at = None
    row.jwt = jws.sign(payload, key)
    row.save()
    return row
