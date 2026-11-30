"""The Google Wallet pass (D6): a loyalty class and object and the "Save to Google Wallet" JWT (RS256, signed with the service account key from the environment). Only the key's owner can sign; this module never logs or returns the key. Format: Google Wallet API, Loyalty, "Add to Google Wallet" JWT (typ savetowallet)."""

import json
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from apps.credentials import jws

SAVE_URL = "https://pay.google.com/gp/v/save/"
MAX_URL = 1800  # a longer link is refused by some browsers; ours is far shorter


class NoCredentials(Exception):
    """The issuer values or the key are missing or unusable: no pass is made."""


def loyalty_class(issuer, data, suffix, logo_uri):
    return {
        "id": f"{issuer}.{suffix}",
        "issuerName": data.brand,
        "programName": data.program,
        "programLogo": {"sourceUri": {"uri": logo_uri}},
        "hexBackgroundColor": data.colour,
        "reviewStatus": "UNDER_REVIEW",
    }


def loyalty_object(issuer, data, suffix):
    return {
        "id": f"{issuer}.{data.serial}",
        "classId": f"{issuer}.{suffix}",
        "state": "ACTIVE",
        "accountId": data.serial,
        "accountName": data.holder,
        "barcode": {"type": "QR_CODE", "value": data.barcode, "alternateText": data.number},
    }


def claims(creds, data, suffix, logo_uri, origins, now=None):
    issuer, email, _pem = creds
    return {
        "iss": email,
        "aud": "google",
        "typ": "savetowallet",
        "iat": int(now if now is not None else time.time()),
        "origins": list(origins),
        "payload": {
            "loyaltyClasses": [loyalty_class(issuer, data, suffix, logo_uri)],
            "loyaltyObjects": [loyalty_object(issuer, data, suffix)],
        },
    }


def _key(pem):
    try:
        key = serialization.load_pem_private_key(pem.encode("ascii"), password=None)
    except (ValueError, TypeError, UnicodeEncodeError):
        raise NoCredentials from None  # never the key in the message
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < jws.MIN_BITS:
        raise NoCredentials
    return key


def token(creds, data, suffix, logo_uri, origins, now=None):
    """The signed JWT (RS256; Google reads no key id from its header)."""
    if creds is None:
        raise NoCredentials
    key = _key(creds[2])
    parts = [
        jws.b64e(json.dumps({"alg": jws.ALG, "typ": "JWT"}, separators=(",", ":")).encode()),
        jws.b64e(
            json.dumps(
                claims(creds, data, suffix, logo_uri, origins, now),
                separators=(",", ":"),
                sort_keys=True,
            ).encode()
        ),
    ]
    signature = key.sign(".".join(parts).encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    return ".".join([*parts, jws.b64e(signature)])


def save_link(creds, data, suffix, logo_uri, origins, now=None):
    """The address that opens "Add to Google Wallet" for this pass."""
    url = SAVE_URL + token(creds, data, suffix, logo_uri, origins, now)
    if len(url) > MAX_URL:
        raise NoCredentials
    return url
