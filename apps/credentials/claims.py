"""The text of an Open Badges 3.0 credential as a W3C Verifiable Credential carried in a JWT (PS1). Fields: @context, id, type, issuer (a Profile), validFrom, validUntil, name, credentialSubject (an AchievementSubject with the achievement and a salted hash of the member's email, never the address), and the JWT claims iss, jti, sub, nbf, exp. No claim of conformance is made: docs in apps/credentials/NOTES.md say what was and was not checked."""

import hashlib
from datetime import UTC, datetime

ACHIEVEMENT = "/credentials/achievement/"  # the achievement id is this, then kind and code
CONTEXT = [
    "https://www.w3.org/ns/credentials/v2",
    "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json",
]


def email_hash(email, salt):
    """The Open Badges way to name a person without giving the address: sha256 of the address then the salt."""
    return "sha256$" + hashlib.sha256((email.strip().lower() + salt).encode("utf-8")).hexdigest()


def _iso(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build(
    *,
    issuer,
    issuer_name,
    address,
    kind,
    code,
    name,
    description,
    email,
    salt,
    issued_at,
    valid_until,
):
    """The credential as a dict, ready to sign. `address` is its public address, which is also its id."""
    hashed = email_hash(email, salt)
    return {
        "@context": CONTEXT,
        "id": address,
        "type": ["VerifiableCredential", "OpenBadgeCredential"],
        "issuer": {"id": issuer, "type": ["Profile"], "name": issuer_name, "url": issuer},
        "validFrom": _iso(issued_at),
        "validUntil": _iso(valid_until),
        "name": name,
        "credentialSubject": {
            "type": ["AchievementSubject"],
            "identifier": [
                {
                    "type": "IdentityObject",
                    "hashed": True,
                    "identityType": "emailAddress",
                    "salt": salt,
                    "identityHash": hashed,
                }
            ],
            "achievement": {
                "id": f"{issuer}{ACHIEVEMENT}{kind}/{code}",
                "type": ["Achievement"],
                "achievementType": "Badge",
                "name": name,
                "description": description,
                "criteria": {"narrative": description},
            },
        },
        "iss": issuer,
        "jti": address,
        "sub": hashed,
        "nbf": int(issued_at.timestamp()),
        "exp": int(valid_until.timestamp()),
    }


def achievement_of(payload, issuer):
    """(kind, code, name, hashed identifier, salt) of a payload already checked by its signature; ValueError or KeyError when it is not one of ours."""
    subject = payload["credentialSubject"]
    identity = subject["identifier"][0]
    if identity["identityType"] != "emailAddress" or identity["hashed"] is not True:
        raise ValueError("unsupported identifier")
    achievement = subject["achievement"]
    prefix = issuer + ACHIEVEMENT
    if not achievement["id"].startswith(prefix):
        raise ValueError("not an achievement of this issuer")
    kind, _slash, code = achievement["id"][len(prefix) :].partition("/")
    return kind, code, achievement["name"], identity["identityHash"], identity["salt"]


def expires(payload):
    return datetime.fromtimestamp(payload["exp"], UTC)
