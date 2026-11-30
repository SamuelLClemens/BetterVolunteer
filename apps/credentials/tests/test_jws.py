"""Signed tokens (PS1): a good signature verifies; a changed payload, the wrong key, no signature, a weaker algorithm or a small key does not."""

import json

import pytest

from apps.credentials import jws


@pytest.fixture(scope="module")
def key():
    return jws.generate_key()


def ring_of(key):
    return jws.keyring([jws.jwk(key.public_key())])


def test_round_trip(key):
    token = jws.sign({"a": 1}, key)
    assert jws.verify(token, ring_of(key)) == {"a": 1}


def test_changed_payload_fails(key):
    head, _body, sig = jws.sign({"a": 1}, key).split(".")
    forged = jws.b64e(json.dumps({"a": 2}).encode())
    with pytest.raises(jws.BadToken):
        jws.verify(f"{head}.{forged}.{sig}", ring_of(key))


def test_other_key_fails(key):
    other = jws.generate_key()
    with pytest.raises(jws.BadToken):
        jws.verify(jws.sign({"a": 1}, other), ring_of(key))


@pytest.mark.parametrize("alg", ["none", "HS256", "RS512"])
def test_other_algorithms_fail(key, alg):
    head = jws.b64e(json.dumps({"alg": alg, "kid": jws.jwk(key.public_key())["kid"]}).encode())
    body = jws.b64e(b'{"a":1}')
    with pytest.raises(jws.BadToken):
        jws.verify(f"{head}.{body}.", ring_of(key))


@pytest.mark.parametrize("text", ["", "a.b", "a.b.c.d", "!!.!!.!!", None, "x" * 30_000])
def test_junk_fails(key, text):
    with pytest.raises(jws.BadToken):
        jws.verify(text, ring_of(key))


def test_small_key_is_refused():
    from cryptography.hazmat.primitives.asymmetric import rsa

    small = rsa.generate_private_key(public_exponent=65537, key_size=1024)  # noqa: S505  (a weak key, on purpose)
    numbers = small.public_key().public_numbers()
    entry = {"kty": "RSA", "n": jws._int_b64(numbers.n), "e": jws._int_b64(numbers.e)}
    with pytest.raises(jws.BadToken):
        jws.public_from_jwk(entry)
    assert jws.keyring([entry]) == {}
