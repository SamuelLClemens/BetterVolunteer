"""The signing keys. A country's private key is read from the environment (BV_CREDENTIAL_KEY_US, BV_CREDENTIAL_KEY_IL: a PEM, with \\n allowed for line breaks) and is never stored, logged or shown. Only the sandbox, where nothing is real, makes a key of its own for each country and keeps it in a local file that git ignores. The keys other countries are trusted by are the public ones in data/credentials.json."""

import logging
import os
from functools import cache
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings

from . import config, jws

logger = logging.getLogger(__name__)


class NoKey(Exception):
    """No usable private key for this country: nothing is issued."""


def _sandbox():
    return bool(getattr(settings, "BV_SANDBOX", False))


@cache
def _sandbox_key(country):
    """The sandbox's made-up key for a country, kept in a local file that git ignores (sandbox.credkey-<country> beside the sandbox database), so a credential issued before a restart or by another process still checks. Only the sandbox ever reaches this; nothing real is signed with it."""
    path = Path(settings.BASE_DIR) / f"sandbox.credkey-{country}"
    try:
        return serialization.load_pem_private_key(path.read_bytes(), password=None)
    except (OSError, ValueError, TypeError):
        pass
    key = jws.generate_key()
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(pem)
    except OSError:
        logger.warning("the sandbox credential key of %s could not be kept", country)
    return key


def private_key(country):
    pem = os.environ.get(f"BV_CREDENTIAL_KEY_{country}", "").replace("\\n", "\n").strip()
    if pem:
        try:
            key = serialization.load_pem_private_key(pem.encode("ascii"), password=None)
        except (ValueError, TypeError, UnicodeEncodeError):
            logger.warning("the credential key of %s cannot be read", country)  # never the key
            raise NoKey(country) from None
        if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < jws.MIN_BITS:
            raise NoKey(country)
        return key
    if _sandbox():
        return _sandbox_key(country)
    raise NoKey(country)


def public_jwks(country):
    """The public keys this site publishes for its own country ([] when it has none)."""
    try:
        return [jws.jwk(private_key(country).public_key())]
    except NoKey:
        return []


def issuer_id(country):
    entry = config.settings().issuers.get(country)
    return entry.id if entry else ""


def own_ring(country):
    """{kid: public key} of this country's own signing key: the one that checks a credential this site issued."""
    return jws.keyring(public_jwks(country))


def trusted_ring(country):
    """{kid: public key} this site trusts for ANOTHER country: the public keys written in data/credentials.json (the sandbox adds its own)."""
    issuer = config.settings().issuers.get(country)
    entries = list(issuer.keys) if issuer else []
    if _sandbox():
        entries.append(jws.jwk(_sandbox_key(country).public_key()))
    return jws.keyring(entries)
