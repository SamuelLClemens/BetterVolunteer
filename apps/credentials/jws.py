"""Compact signed tokens (JWS, RFC 7515) with RS256, the signature Open Badges 3.0 asks of a credential carried as a JWT. Built on `cryptography`, which is already locked; the header must say exactly RS256 (never "none" or a shared secret), the key is named by its thumbprint (RFC 7638), and a key under 2048 bits is refused."""

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ALG = "RS256"
MIN_BITS = 2048
MAX_TOKEN = 20_000  # characters; a credential is far smaller


class BadToken(ValueError):
    """The text is not a credential this site signed or trusts. The message never carries the token."""


def b64e(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64d(text):
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (ValueError, TypeError) as exc:
        raise BadToken("not a valid token") from exc


def _int_b64(number):
    return b64e(number.to_bytes((number.bit_length() + 7) // 8, "big"))


def generate_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=MIN_BITS)


def jwk(public_key):
    """The public key as a JWK with its thumbprint as `kid`."""
    numbers = public_key.public_numbers()
    core = {"e": _int_b64(numbers.e), "kty": "RSA", "n": _int_b64(numbers.n)}
    kid = b64e(hashlib.sha256(json.dumps(core, separators=(",", ":")).encode()).digest())
    return {**core, "alg": ALG, "use": "sig", "kid": kid}


def public_from_jwk(entry):
    try:
        if entry["kty"] != "RSA":
            raise BadToken("only RSA keys")
        numbers = rsa.RSAPublicNumbers(
            int.from_bytes(b64d(entry["e"]), "big"), int.from_bytes(b64d(entry["n"]), "big")
        )
        key = numbers.public_key()
    except (KeyError, TypeError, ValueError) as exc:
        raise BadToken("not a usable key") from exc
    if key.key_size < MIN_BITS:
        raise BadToken("key too small")
    return key


def keyring(entries):
    """{kid: public key} from JWKs; a key that cannot be used is left out, not an error."""
    ring = {}
    for entry in entries:
        try:
            key = public_from_jwk(entry)
        except BadToken:
            continue
        ring[jwk(key)["kid"]] = key
    return ring


def sign(payload, private_key):
    header = {"alg": ALG, "typ": "JWT", "kid": jwk(private_key.public_key())["kid"]}
    parts = [
        b64e(json.dumps(header, separators=(",", ":")).encode()),
        b64e(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()),
    ]
    signature = private_key.sign(
        ".".join(parts).encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
    )
    return ".".join([*parts, b64e(signature)])


def verify(token, ring):
    """The payload of `token` if it is signed by one key of `ring` ({kid: public key}); BadToken otherwise."""
    if not isinstance(token, str) or not token or len(token) > MAX_TOKEN:
        raise BadToken("not a valid token")
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise BadToken("not a valid token")
    try:
        header = json.loads(b64d(parts[0]))
        payload = json.loads(b64d(parts[1]))
    except (ValueError, UnicodeDecodeError) as exc:
        raise BadToken("not a valid token") from exc
    if not isinstance(header, dict) or not isinstance(payload, dict) or header.get("alg") != ALG:
        raise BadToken("not a valid token")
    key = ring.get(header.get("kid"))
    if key is None:
        raise BadToken("signed by a key we do not know")
    try:
        key.verify(
            b64d(parts[2]), ".".join(parts[:2]).encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
        )
    except (InvalidSignature, UnicodeEncodeError) as exc:
        raise BadToken("the signature does not match") from exc
    return payload
